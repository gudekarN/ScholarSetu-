"""Tests for the source packaging script.

These tests verify that the packaging process excludes sensitive files while
retaining required project source files.
"""

import os
import sys
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

# Ensure the project root and scripts/ are importable for the tests.
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import package_source  # noqa: E402


def _create_sample_project(project_dir: Path) -> None:
    """Create a sample project tree with both source and sensitive files."""
    # Required source files
    (project_dir / "run.py").write_text("app = object\n")
    (project_dir / "config.py").write_text("class Config:\n    pass\n")
    (project_dir / "requirements.txt").write_text("flask\n")
    (project_dir / ".env.example").write_text("SECRET_KEY=placeholder\n")

    # Application source
    app_dir = project_dir / "app"
    app_dir.mkdir()
    (app_dir / "__init__.py").write_text("def create_app():\n    return object()\n")
    (app_dir / "routes.py").write_text("# routes\n")
    (app_dir / "__pycache__").mkdir()
    (app_dir / "__pycache__" / "routes.cpython-310.pyc").write_text("fake pyc")

    # Migrations (untracked but should be preserved)
    migrations_dir = project_dir / "migrations"
    migrations_dir.mkdir()
    (migrations_dir / "alembic.ini").write_text("[alembic]\n")
    versions_dir = migrations_dir / "versions"
    versions_dir.mkdir()
    (versions_dir / "001_initial.py").write_text("# migration\n")

    # Secrets and runtime files that must be excluded
    (project_dir / ".env").write_text("SECRET_KEY=supersecret\n")
    (project_dir / ".env.local").write_text("LOCAL=1\n")
    (project_dir / "credentials.json").write_text('{"client_id": "x"}\n')
    (project_dir / "token.json").write_text('{"token": "abc123"}\n')
    (project_dir / "google_service_account.json").write_text("{}\n")
    (project_dir / "scholarsetu.db").write_bytes(b"sqlite data")
    (project_dir / "app.db-journal").write_bytes(b"journal")
    (project_dir / "instance").mkdir()
    (project_dir / "instance" / "app.sqlite").write_bytes(b"data")
    (project_dir / "debug.log").write_text("error\n")

    # Virtual environment
    venv_dir = project_dir / "venv"
    venv_dir.mkdir()
    (venv_dir / "activate").write_text("#!/bin/sh\n")

    # Git metadata
    git_dir = project_dir / ".git"
    git_dir.mkdir()
    (git_dir / "config").write_text("[core]\n")

    # Output archive directory
    (project_dir / "dist").mkdir()


def test_package_excludes_sensitive_files() -> None:
    """The archive must omit secrets, DBs, venv, instance, and Git metadata."""
    with TemporaryDirectory() as tmp:
        project_dir = Path(tmp) / "ScholarSetu"
        project_dir.mkdir()
        _create_sample_project(project_dir)

        output_path = project_dir / "dist" / "ScholarSetu-test.zip"
        created, added = package_source.create_source_archive(
            project_dir, output_path
        )

        assert created == output_path
        assert output_path.exists()

        # These must NOT be present in the archive.
        excluded = {
            ".env",
            ".env.local",
            "credentials.json",
            "token.json",
            "google_service_account.json",
            "scholarsetu.db",
            "app.db-journal",
            "instance/app.sqlite",
            "venv/activate",
            ".git/config",
            "debug.log",
            "app/__pycache__/routes.cpython-310.pyc",
        }

        with zipfile.ZipFile(output_path, "r") as archive:
            names = set(archive.namelist())

        for path in excluded:
            assert path not in names, f"{path} should be excluded"



def test_package_includes_required_files() -> None:
    """The archive must include required project source files."""
    with TemporaryDirectory() as tmp:
        project_dir = Path(tmp) / "ScholarSetu"
        project_dir.mkdir()
        _create_sample_project(project_dir)

        output_path = project_dir / "dist" / "ScholarSetu-test.zip"
        package_source.create_source_archive(project_dir, output_path)

        required = {
            ".env.example",
            "run.py",
            "config.py",
            "requirements.txt",
            "app/__init__.py",
            "app/routes.py",
            "migrations/alembic.ini",
            "migrations/versions/001_initial.py",
        }

        with zipfile.ZipFile(output_path, "r") as archive:
            names = set(archive.namelist())

        for path in required:
            assert path in names, f"{path} should be included"


def test_env_example_is_kept_despite_env_pattern() -> None:
    """.env.example is a required source file and must not be excluded."""
    with TemporaryDirectory() as tmp:
        project_dir = Path(tmp) / "ScholarSetu"
        project_dir.mkdir()
        _create_sample_project(project_dir)

        output_path = project_dir / "dist" / "ScholarSetu-test.zip"
        package_source.create_source_archive(project_dir, output_path)

        with zipfile.ZipFile(output_path, "r") as archive:
            assert ".env.example" in archive.namelist()


def test_dry_run_does_not_create_archive() -> None:
    """A dry run should report included files without writing an archive."""
    with TemporaryDirectory() as tmp:
        project_dir = Path(tmp) / "ScholarSetu"
        project_dir.mkdir()
        _create_sample_project(project_dir)

        output_path = project_dir / "dist" / "ScholarSetu-dryrun.zip"
        _, added = package_source.create_source_archive(
            project_dir, output_path, dry_run=True
        )

        assert not output_path.exists()
        assert ".env.example" in added
        assert ".env" not in added


if __name__ == "__main__":
    test_package_excludes_sensitive_files()
    test_package_includes_required_files()
    test_env_example_is_kept_despite_env_pattern()
    test_dry_run_does_not_create_archive()
    print("All packaging tests passed.")
