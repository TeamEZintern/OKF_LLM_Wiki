"""Behavioral tests for the local OKF LLM Wiki harness."""

from __future__ import annotations

import shutil
import subprocess  # nosec B404: a fixed Git executable verifies ignore behavior.
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts.bootstrap_local_wiki import bootstrap_bundle
from scripts.lint_wiki import lint_bundle
from scripts.okf import OKFDocumentError, parse_document
from scripts.rebuild_indexes import rebuild_indexes

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = REPOSITORY_ROOT / "templates"


def write_concept(path: Path, frontmatter: dict[str, object], body: str) -> None:
    """Write a UTF-8 OKF concept document for a test fixture."""
    path.parent.mkdir(parents=True, exist_ok=True)
    yaml_text = yaml.safe_dump(
        frontmatter, allow_unicode=True, sort_keys=False
    ).rstrip()
    path.write_text(f"---\n{yaml_text}\n---\n\n{body.rstrip()}\n", encoding="utf-8")


def run_git(root: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    """Run the locally resolved Git executable with a short test-only timeout."""
    executable = shutil.which("git")
    if executable is None:
        raise RuntimeError("Git is required to test the repository ignore boundary.")
    return subprocess.run(
        [executable, *arguments],
        check=False,
        cwd=root,
        timeout=5,
    )  # nosec B603: arguments are fixed test literals, never user input.


class WikiHarnessTests(unittest.TestCase):
    """Exercise the wiki lifecycle without touching local user knowledge."""

    def setUp(self) -> None:
        """Create an isolated bundle for each test."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.bundle = Path(self.temp_dir.name) / "research"

    def tearDown(self) -> None:
        """Remove the isolated bundle."""
        self.temp_dir.cleanup()

    def test_bootstrap_creates_bundle_without_overwriting_existing_content(
        self,
    ) -> None:
        """Bootstrap provides the local skeleton and preserves prior index edits."""
        created = bootstrap_bundle(self.bundle, TEMPLATES_DIR)

        self.assertIn(self.bundle / "index.md", created)
        self.assertTrue((self.bundle / "log.md").is_file())
        for directory in ("topics", "entities", "decisions", "syntheses", "references"):
            self.assertTrue((self.bundle / directory).is_dir())

        index_path = self.bundle / "index.md"
        index_path.write_text("local index\n", encoding="utf-8")
        bootstrap_bundle(self.bundle, TEMPLATES_DIR)
        self.assertEqual(index_path.read_text(encoding="utf-8"), "local index\n")

    def test_bootstrap_rejects_a_file_as_the_bundle_path(self) -> None:
        """Bootstrap reports a clear error when the target is not a directory."""
        target = self.bundle.parent / "not-a-bundle"
        target.write_text("not a directory\n", encoding="utf-8")

        with self.assertRaises(NotADirectoryError):
            bootstrap_bundle(target, TEMPLATES_DIR)

    def test_parse_document_handles_valid_and_invalid_frontmatter(self) -> None:
        """The foundational parser must reject malformed YAML without guessing."""
        self.bundle.mkdir()
        plain = self.bundle / "plain.md"
        plain.write_text("# Plain\n", encoding="utf-8")
        self.assertFalse(parse_document(plain).has_frontmatter)

        malformed_cases = {
            "unterminated.md": "---\ntype: Topic\n",
            "invalid-yaml.md": "---\ntype: [\n---\n",
            "list-frontmatter.md": "---\n- Topic\n---\n",
        }
        for name, content in malformed_cases.items():
            with self.subTest(name=name):
                path = self.bundle / name
                path.write_text(content, encoding="utf-8")
                with self.assertRaises(OKFDocumentError):
                    parse_document(path)

    def test_rebuild_indexes_uses_frontmatter_and_preserves_root_version(self) -> None:
        """Indexes provide progressive disclosure from entry descriptions."""
        bootstrap_bundle(self.bundle, TEMPLATES_DIR)
        write_concept(
            self.bundle / "topics" / "self-attention.md",
            {
                "type": "Topic",
                "title": "Self-attention",
                "description": "A mechanism that weighs token relationships in a sequence.",
                "tags": ["transformer"],
                "sources": [
                    {
                        "id": "attention-paper",
                        "resource": "../../raw/processed/attention-is-all-you-need.pdf",
                        "title": "Attention Is All You Need",
                    }
                ],
                "generated": {"by": "agent/test", "at": "2026-07-30T00:00:00Z"},
                "status": "draft",
            },
            "# Summary\n\nSelf-attention lets every token attend to other tokens.[^attention-paper]\n\n[^attention-paper]: Attention Is All You Need",
        )

        written = rebuild_indexes(self.bundle)

        self.assertIn(self.bundle / "index.md", written)
        topics_index = (self.bundle / "topics" / "index.md").read_text(encoding="utf-8")
        self.assertIn("# Topic", topics_index)
        self.assertIn("[Self-attention](self-attention.md)", topics_index)
        root_index = (self.bundle / "index.md").read_text(encoding="utf-8")
        self.assertIn('okf_version: "0.2"', root_index)
        self.assertIn(
            "<!-- Generated by scripts.rebuild_indexes. Do not edit manually. -->",
            root_index,
        )
        self.assertIn("[Topics](topics/index.md)", root_index)
        self.assertIn("[Bundle Update Log](log.md)", root_index)

    def test_rebuild_indexes_handles_nested_concepts_and_refuses_manual_indexes(
        self,
    ) -> None:
        """Nested indexes are complete and manually maintained indexes are protected."""
        bootstrap_bundle(self.bundle, TEMPLATES_DIR)
        write_concept(
            self.bundle / "topics" / "attention" / "self-attention.md",
            {
                "type": "Topic",
                "title": "Self-attention",
                "description": "A token relationship mechanism.",
            },
            "# Summary\n\nA concept.",
        )

        rebuild_indexes(self.bundle)
        topics_index = (self.bundle / "topics" / "index.md").read_text(encoding="utf-8")
        nested_index = (self.bundle / "topics" / "attention" / "index.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("[Attention](attention/index.md)", topics_index)
        self.assertIn("[Self-attention](self-attention.md)", nested_index)
        self.assertFalse((self.bundle / "entities" / "index.md").exists())

        (self.bundle / "topics" / "index.md").write_text(
            "manual navigation\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "unmarked index"):
            rebuild_indexes(self.bundle)

    def test_rebuild_indexes_rejects_malformed_concepts_before_writing(self) -> None:
        """Invalid concepts cannot yield a silently incomplete generated index."""
        bootstrap_bundle(self.bundle, TEMPLATES_DIR)
        original_index = (self.bundle / "index.md").read_text(encoding="utf-8")
        broken = self.bundle / "topics" / "broken.md"
        broken.write_text("---\ntype: [\n---\n", encoding="utf-8")

        with self.assertRaisesRegex(OKFDocumentError, "broken.md"):
            rebuild_indexes(self.bundle)
        self.assertEqual(
            (self.bundle / "index.md").read_text(encoding="utf-8"), original_index
        )

    def test_linter_reports_invalid_concepts_and_health_warnings(self) -> None:
        """The linter distinguishes conformance errors from maintainability warnings."""
        bootstrap_bundle(self.bundle, TEMPLATES_DIR)
        write_concept(
            self.bundle / "topics" / "stale.md",
            {
                "type": "Topic",
                "title": "Stale topic",
                "description": "A topic needing review.",
                "sources": [{"id": "source", "resource": "https://example.com"}],
                "generated": {"by": "agent/test", "at": "2026-07-30T00:00:00Z"},
                "stale_after": "2000-01-01",
            },
            "# Summary\n\nSee [missing](missing.md).",
        )
        write_concept(
            self.bundle / "topics" / "invalid.md",
            {"title": "Invalid topic", "sources": [{"id": "broken"}]},
            "# Summary\n\nMissing required metadata.",
        )
        write_concept(
            self.bundle / "topics" / "invalid-stale-date.md",
            {
                "type": "Topic",
                "title": "Invalid stale date",
                "description": "A topic with a nonconformant review date.",
                "stale_after": "2026-07-30T00:00:00Z",
            },
            "# Summary\n\nReview dates are dates, not timestamps.",
        )

        report = lint_bundle(self.bundle)

        self.assertTrue(
            any("invalid.md" in error and "type" in error for error in report.errors)
        )
        self.assertTrue(any("stale_after" in warning for warning in report.warnings))
        self.assertTrue(
            any(
                "invalid-stale-date.md" in error and "stale_after" in error
                for error in report.errors
            )
        )
        self.assertTrue(
            any("broken internal link" in warning for warning in report.warnings)
        )

    def test_linter_validates_typed_okf_fields_and_source_ids(self) -> None:
        """Optional metadata is checked when present, while valid review lists work."""
        bootstrap_bundle(self.bundle, TEMPLATES_DIR)
        write_concept(
            self.bundle / "topics" / "verified.md",
            {
                "type": "Topic",
                "title": "Verified topic",
                "description": "A correctly reviewed topic.",
                "tags": ["reviewed"],
                "verified": [
                    {"by": "process:test", "at": "2026-07-30T00:00:00Z"},
                    {"by": "human:reviewer", "at": "2026-07-30T01:00:00Z"},
                ],
            },
            "# Summary\n\nA valid review history.",
        )
        write_concept(
            self.bundle / "topics" / "invalid-metadata.md",
            {
                "type": ["Topic"],
                "title": "Invalid metadata",
                "description": "A malformed topic.",
                "tags": "not-a-list",
                "sources": [
                    {"id": "duplicate", "resource": True},
                    {"id": "duplicate", "resource": "https://example.com"},
                ],
            },
            "# Summary\n\nA malformed topic.",
        )

        report = lint_bundle(self.bundle)

        self.assertTrue(
            any(
                "invalid-metadata.md" in error and "type" in error
                for error in report.errors
            )
        )
        self.assertTrue(
            any(
                "invalid-metadata.md" in error and "tags" in error
                for error in report.errors
            )
        )
        self.assertTrue(
            any(
                "invalid-metadata.md" in error and "resource" in error
                for error in report.errors
            )
        )
        self.assertTrue(
            any(
                "invalid-metadata.md" in error and "duplicate source" in error
                for error in report.errors
            )
        )
        self.assertFalse(any("verified.md" in error for error in report.errors))

        missing_bundle = lint_bundle(self.bundle.parent / "missing")
        self.assertFalse(missing_bundle.ok)

    def test_gitignore_excludes_entries_but_tracks_bundle_markers(self) -> None:
        """The repository stores only the harness, never local knowledge content."""
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            shutil.copy(REPOSITORY_ROOT / ".gitignore", root / ".gitignore")
            for marker in (
                "bundles/.gitkeep",
                "bundles/research/.gitkeep",
                "bundles/applications/.gitkeep",
            ):
                path = root / marker
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()

            ignored_entry = root / "bundles/research/topics/attention.md"
            ignored_entry.parent.mkdir(parents=True, exist_ok=True)
            ignored_entry.touch()
            ignored_source = root / "raw/unprocessed/attention-is-all-you-need.pdf"
            ignored_source.parent.mkdir(parents=True, exist_ok=True)
            ignored_source.touch()

            self.assertEqual(run_git(root, "init", "-q").returncode, 0)
            self.assertEqual(
                run_git(
                    root, "check-ignore", "-q", "--", str(ignored_entry)
                ).returncode,
                0,
            )
            self.assertEqual(
                run_git(
                    root, "check-ignore", "-q", "--", str(ignored_source)
                ).returncode,
                0,
            )
            self.assertNotEqual(
                run_git(
                    root, "check-ignore", "-q", "--", "bundles/research/.gitkeep"
                ).returncode,
                0,
            )


if __name__ == "__main__":
    unittest.main()
