"""Validate local OKF concepts and report actionable wiki health warnings."""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from scripts.okf import (
    OKFDocument,
    OKFDocumentError,
    concept_paths,
    parse_document,
)

ALLOWED_STATUSES = {"draft", "stable", "deprecated"}
LINK_PATTERN = re.compile(r"\]\(([^)\s]+)(?:#[^)\s]*)?\)")
FOOTNOTE_PATTERN = re.compile(r"\[\^([^\]\s]+)\]")


@dataclass
class LintReport:
    """Conformance failures and non-blocking maintenance observations."""

    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Whether the bundle has no conformance failures."""
        return not self.errors


def _relative(bundle_root: Path, path: Path) -> str:
    """Return a portable path for a diagnostic message."""
    return path.relative_to(bundle_root).as_posix()


def _is_datetime(value: Any) -> bool:
    """Accept parsed dates or ISO 8601 strings for lifecycle timestamps."""
    if isinstance(value, (date, datetime)):
        return True
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(
            value.removesuffix("Z") + ("+00:00" if value.endswith("Z") else "")
        )
    except ValueError:
        return False
    return True


def _parse_stale_date(value: Any) -> date | None:
    """Parse the date-only `stale_after` field required by OKF v0.2."""
    if isinstance(value, datetime):
        return None
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _is_stale(stale_date: date) -> bool:
    """Return whether an absolute `stale_after` date has passed."""
    return datetime.now(UTC).date() >= stale_date


def _validate_actor_event(
    value: Any, label: str, location: str, report: LintReport
) -> None:
    """Check the `{ by, at }` shape used by generated and verified fields."""
    if not isinstance(value, dict):
        report.errors.append(
            f"{location}: `{label}` must be a mapping with `by` and `at`."
        )
        return
    if not value.get("by") or not _is_datetime(value.get("at")):
        report.errors.append(
            f"{location}: `{label}` requires a non-empty `by` and ISO 8601 `at`."
        )


def _validate_frontmatter(
    document: OKFDocument, bundle_root: Path, report: LintReport
) -> None:
    """Validate required and adopted OKF frontmatter conventions."""
    location = _relative(bundle_root, document.path)
    frontmatter = document.frontmatter
    if not document.has_frontmatter:
        report.errors.append(f"{location}: concept is missing YAML frontmatter.")
        return
    concept_type = frontmatter.get("type")
    if not isinstance(concept_type, str) or not concept_type.strip():
        report.errors.append(f"{location}: concept requires a non-empty `type`.")
    if not frontmatter.get("description"):
        report.warnings.append(
            f"{location}: add a one-sentence `description` for index quality."
        )
    tags = frontmatter.get("tags")
    if tags is not None and (
        not isinstance(tags, list)
        or any(not isinstance(tag, str) or not tag.strip() for tag in tags)
    ):
        report.errors.append(f"{location}: `tags` must be a list of non-empty strings.")

    status = frontmatter.get("status")
    if status is not None and status not in ALLOWED_STATUSES:
        report.errors.append(
            f"{location}: `status` must be one of {sorted(ALLOWED_STATUSES)}."
        )
    if "generated" in frontmatter:
        _validate_actor_event(frontmatter["generated"], "generated", location, report)
    if "verified" in frontmatter:
        events = frontmatter["verified"]
        if isinstance(events, dict):
            events = [events]
        if not isinstance(events, list):
            report.errors.append(
                f"{location}: `verified` must be an event mapping or list."
            )
        else:
            for event in events:
                _validate_actor_event(event, "verified", location, report)
    if "stale_after" in frontmatter:
        stale_after = frontmatter["stale_after"]
        stale_date = _parse_stale_date(stale_after)
        if stale_date is None:
            report.errors.append(f"{location}: `stale_after` must be an ISO 8601 date.")
        elif _is_stale(stale_date):
            report.warnings.append(
                f"{location}: `stale_after` has passed; review this concept."
            )

    sources = frontmatter.get("sources")
    if sources is None:
        return
    if not isinstance(sources, list):
        report.errors.append(f"{location}: `sources` must be a list of mappings.")
        return
    source_ids: set[str] = set()
    for source in sources:
        if not isinstance(source, dict):
            report.errors.append(
                f"{location}: every `sources` entry requires string `id` and `resource`."
            )
            continue
        source_id = source.get("id")
        resource = source.get("resource")
        if not isinstance(source_id, str) or not source_id.strip():
            report.errors.append(
                f"{location}: every `sources` entry requires string `id` and `resource`."
            )
            continue
        if source_id in source_ids:
            report.errors.append(f"{location}: duplicate source id `{source_id}`.")
        source_ids.add(source_id)
        if not isinstance(resource, str) or not resource.strip():
            report.errors.append(
                f"{location}: every `sources` entry requires string `id` and `resource`."
            )
    for footnote_id in set(FOOTNOTE_PATTERN.findall(document.body)):
        if footnote_id not in source_ids:
            report.warnings.append(
                f"{location}: footnote `^{footnote_id}` has no matching `sources[].id`."
            )


def _internal_links(document: OKFDocument, bundle_root: Path) -> set[Path]:
    """Resolve local Markdown concept links from a document body."""
    targets: set[Path] = set()
    for raw_target in LINK_PATTERN.findall(document.body):
        target = raw_target.split("#", 1)[0]
        if not target.endswith(".md") or urlparse(target).scheme:
            continue
        candidate = (
            bundle_root / target.lstrip("/")
            if target.startswith("/")
            else document.path.parent / target
        )
        targets.add(candidate.resolve())
    return targets


def lint_bundle(bundle_root: Path) -> LintReport:
    """Lint a bundle, retaining OKF's permissive treatment of broken links."""
    bundle_root = Path(bundle_root)
    report = LintReport()
    if not bundle_root.is_dir():
        report.errors.append(f"Bundle directory not found: {bundle_root}")
        return report

    documents: list[OKFDocument] = []
    for path in concept_paths(bundle_root):
        try:
            document = parse_document(path)
        except OKFDocumentError as error:
            report.errors.append(f"{_relative(bundle_root, path)}: {error}.")
            continue
        documents.append(document)
        _validate_frontmatter(document, bundle_root, report)

    concept_by_path = {document.path.resolve(): document for document in documents}
    inbound: dict[Path, int] = {path: 0 for path in concept_by_path}
    for document in documents:
        for target in _internal_links(document, bundle_root):
            if target not in concept_by_path:
                report.warnings.append(
                    f"{_relative(bundle_root, document.path)}: broken internal link to {target}."
                )
                continue
            inbound[target] += 1
    for path, count in inbound.items():
        if count == 0:
            report.warnings.append(
                f"{_relative(bundle_root, path)}: orphan concept with no inbound links."
            )
    return report


def main() -> int:
    """Lint a bundle selected on the command line and print diagnostics."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="Path to the local OKF bundle.")
    args = parser.parse_args()
    report = lint_bundle(args.bundle)
    for error in report.errors:
        print(f"ERROR: {error}")
    for warning in report.warnings:
        print(f"WARNING: {warning}")
    print(f"{len(report.errors)} error(s), {len(report.warnings)} warning(s).")
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
