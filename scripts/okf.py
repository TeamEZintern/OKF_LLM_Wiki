"""Shared, dependency-light helpers for reading local OKF documents."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

INDEX_NAME = "index.md"
LOG_NAME = "log.md"
RESERVED_FILENAMES = {INDEX_NAME, LOG_NAME}


class OKFDocumentError(ValueError):
    """Raised when a Markdown file cannot be read as an OKF document."""


@dataclass(frozen=True)
class OKFDocument:
    """A parsed Markdown file with optional YAML frontmatter."""

    path: Path
    frontmatter: dict[str, Any]
    body: str
    has_frontmatter: bool


def parse_document(path: Path) -> OKFDocument:
    """Parse UTF-8 Markdown frontmatter with PyYAML's safe loader."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return OKFDocument(path=path, frontmatter={}, body=text, has_frontmatter=False)

    end_index = next(
        (
            index
            for index, line in enumerate(lines[1:], start=1)
            if line.strip() == "---"
        ),
        None,
    )
    if end_index is None:
        raise OKFDocumentError("unterminated YAML frontmatter")

    try:
        frontmatter = yaml.safe_load("\n".join(lines[1:end_index])) or {}
    except yaml.YAMLError as error:
        raise OKFDocumentError(f"invalid YAML frontmatter: {error}") from error
    if not isinstance(frontmatter, dict):
        raise OKFDocumentError("frontmatter must be a YAML mapping")

    return OKFDocument(
        path=path,
        frontmatter=frontmatter,
        body="\n".join(lines[end_index + 1 :]).lstrip("\n"),
        has_frontmatter=True,
    )


def concept_paths(bundle_root: Path) -> list[Path]:
    """Return all non-reserved Markdown concept paths in deterministic order."""
    return sorted(
        path
        for path in bundle_root.rglob("*.md")
        if path.name not in RESERVED_FILENAMES
    )
