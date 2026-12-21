#!/usr/bin/env python3
"""Create a clean, distributable source archive for ScholarSetu.

This script packages the current working tree (tracked files *and* untracked
working files such as the local ``migrations/`` directory) while excluding
secrets, runtime files, virtual environments, Git metadata, and the archive
itself.

Usage:
    python scripts/package_source.py
    python scripts/package_source.py --output ScholarSetu-source.zip
    python scripts/package_source.py --dry-run
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path


# Top-level directories names that should never be included in a source archive.
_EXCLUDED_DIRS = frozenset(
    {
        ".git",
        ".env",
        "venv",
        ".venv",
        "env",
        "ENV",
        "instance",
        "node_modules",
        ".commandcode",
        "__pycache__",
    }
)

# File-name patterns that should never be included in a source archive.
_EXCLUDED_FILE_PATTERNS = frozenset(
    {
        ".env",
        ".env.*",
        ".env.local",
        "credentials.json",
        "token.json",
        "google_service_account.json",
        "*.db",
        "*.sqlite",
        "*.sqlite3",
        "*.db-journal",
        "*.db-wal",
        "*.db-shm",
        "*.pyc",
        "*.pyo",
        "*.log",
        "*.zip",
        "*.tar.gz",
        "*.tar.bz2",
        "*.backup",
        "*.bak",
        ".DS_Store",
        "Thumbs.db",
    }
)

# Files that are required project source and must be kept even if their names
# look like a secret or environment file.
_REQUIRED_SOURCE_FILES = frozenset({".env.example"})


def _should_exclude_file(rel_path: Path, output_path: Path | None) -> bool:
    """Return True if *rel_path* should be omitted from the archive."""
    path_str = rel_path.as_posix()
    name = rel_path.name

    # Never package the archive we are currently producing.
    if output_path is not None and Path(path_str) == output_path:
        return True

    # Required source files are always kept.
    if name in _REQUIRED_SOURCE_FILES:
        return False

    # Match against filename patterns.
    for pattern in _EXCLUDED_FILE_PATTERNS:
        if fnmatch.fnmatch(name, pattern):
            return True

    # Catch .env variants that live under subdirectories.
    if name.startswith(".env"):
        return True

    return False


def _should_exclude_dir(dir_path: Path, rel_dir: Path) -> bool:
    """Return True if the whole directory tree should be skipped."""
    if dir_path.name in _EXCLUDED_DIRS:
        return True
    return False


def create_source_archive(
    root_dir: Path,
    output_path: Path,
    *,
    dry_run: bool = False,
) -> tuple[Path, list[str]]:
    """Create a source ZIP of *root_dir* at *output_path*.

    Returns the output path and a list of the relative paths that were (or would
    be) added to the archive.
    """
    root_dir = root_dir.resolve()
    output_path = output_path.resolve()
    added: list[str] = []

    if not dry_run:
        output_path.parent.mkdir(parents=True, exist_ok=True)

    def _walk() -> None:
        for current_dir, dirnames, filenames in os.walk(root_dir):
            current_path = Path(current_dir)
            rel_current = current_path.relative_to(root_dir)

            # Prune excluded directories while walking.
            dirnames[:] = [
                d
                for d in dirnames
                if not _should_exclude_dir(current_path / d, rel_current / d)
            ]

            for filename in filenames:
                file_path = current_path / filename
                rel_path = file_path.relative_to(root_dir)

                if _should_exclude_file(rel_path, output_path if not dry_run else None):
                    continue

                added.append(rel_path.as_posix())

    _walk()

    if dry_run:
        return output_path, added

    # Exclude the archive if it happens to be inside the project tree (common
    # when output is written to root_dir/dist/*.zip).
    output_rel = None
    try:
        output_rel = output_path.relative_to(root_dir)
    except ValueError:
        pass

    with zipfile.ZipFile(
        output_path, "w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for rel_path_str in added:
            rel_path = Path(rel_path_str)
            if output_rel is not None and rel_path == output_rel:
                continue
            archive.write(root_dir / rel_path, arcname=rel_path_str)

    return output_path, added


def _default_output_path(root_dir: Path) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return root_dir / "dist" / f"ScholarSetu-source-{timestamp}.zip"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Create a clean source ZIP for ScholarSetu."
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        help="Path for the generated ZIP. Defaults to dist/ScholarSetu-source-<timestamp>.zip",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List files that would be included without creating the archive.",
    )
    args = parser.parse_args(argv)

    root_dir = Path(__file__).resolve().parent.parent
    output_path = args.output or _default_output_path(root_dir)

    _, added = create_source_archive(root_dir, output_path, dry_run=args.dry_run)

    if args.dry_run:
        print(f"Would include {len(added)} files in {output_path}:")
        for path in sorted(added):
            print(f"  {path}")
    else:
        print(f"Created source archive: {output_path}")
        print(f"Included {len(added)} files.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
