"""Create a local OKF bundle without replacing existing knowledge."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

DEFAULT_DIRECTORIES = ("topics", "entities", "decisions", "syntheses", "references")
DEFAULT_TEMPLATES_DIR = Path(__file__).resolve().parents[1] / "templates"


def bootstrap_bundle(
    bundle_root: Path, templates_dir: Path = DEFAULT_TEMPLATES_DIR
) -> list[Path]:
    """Create a bundle skeleton and copy root files only when they are absent."""
    bundle_root = Path(bundle_root)
    templates_dir = Path(templates_dir)
    if bundle_root.exists() and not bundle_root.is_dir():
        raise NotADirectoryError(f"Bundle path is not a directory: {bundle_root}")
    bundle_root.mkdir(parents=True, exist_ok=True)
    for directory in DEFAULT_DIRECTORIES:
        (bundle_root / directory).mkdir(exist_ok=True)

    created: list[Path] = []
    for source_name, destination_name in (
        ("bundle-index.md", "index.md"),
        ("log.md", "log.md"),
    ):
        destination = bundle_root / destination_name
        if not destination.exists():
            shutil.copyfile(templates_dir / source_name, destination)
            created.append(destination)
    return created


def main() -> int:
    """Bootstrap a bundle selected on the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="Path to the local OKF bundle.")
    args = parser.parse_args()
    created = bootstrap_bundle(args.bundle)
    print(f"Initialized {args.bundle} ({len(created)} root file(s) created).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
