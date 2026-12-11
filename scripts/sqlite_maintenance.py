#!/usr/bin/env python3
"""Verify or back up the four local SQLite stores used by Crypto AI Trader.

Run after installing the project in the active virtual environment:
    python scripts/sqlite_maintenance.py check --data-dir data
    python scripts/sqlite_maintenance.py backup --data-dir data --destination /path/to/backups/run
    python scripts/sqlite_maintenance.py verify-backup --backup-dir /path/to/backups/run
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from crypto_trader.foundation import (
    SQLiteIntegrityError,
    backup_sqlite_database,
    verify_sqlite_connection,
)

DATABASE_FILES = (
    "market_data.sqlite3",
    "paper_trading.sqlite3",
    "application.sqlite3",
    "model_registry.sqlite3",
)
MANIFEST_NAME = "manifest.json"


class SQLiteMaintenanceError(RuntimeError):
    """Raised when a local database set cannot be safely verified or backed up."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _verify_file(path: Path) -> None:
    uri = f"file:{quote(path.resolve().as_posix(), safe='/:')}?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=10.0)
        try:
            verify_sqlite_connection(connection, path.name)
        finally:
            connection.close()
    except (OSError, sqlite3.Error, SQLiteIntegrityError) as exc:
        raise SQLiteMaintenanceError(f"Integrity check failed for {path.name}.") from exc


def verify_stores(directory: Path, *, require_manifest: bool = False) -> tuple[str, ...]:
    """Verify every expected database and, when present, the backup manifest."""
    root = directory.expanduser().resolve()
    if not root.is_dir():
        raise SQLiteMaintenanceError(f"Database directory does not exist: {root}")

    manifest_path = root / MANIFEST_NAME
    manifest: dict[str, object] | None = None
    if manifest_path.exists():
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict) or loaded.get("format_version") != 1:
                raise ValueError("Unsupported backup manifest.")
            manifest = loaded
        except (OSError, ValueError, TypeError) as exc:
            raise SQLiteMaintenanceError("Backup manifest is missing or invalid.") from exc
    elif require_manifest:
        raise SQLiteMaintenanceError("Backup manifest is required but was not found.")

    manifest_files: dict[str, dict[str, object]] = {}
    if manifest is not None:
        files = manifest.get("files")
        if not isinstance(files, list):
            raise SQLiteMaintenanceError("Backup manifest file list is invalid.")
        for item in files:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                raise SQLiteMaintenanceError("Backup manifest contains an invalid file entry.")
            manifest_files[str(item["name"])] = item

    verified: list[str] = []
    for name in DATABASE_FILES:
        database_path = root / name
        if not database_path.is_file():
            raise SQLiteMaintenanceError(f"Required database is missing: {name}")
        _verify_file(database_path)
        if manifest is not None:
            entry = manifest_files.get(name)
            if entry is None:
                raise SQLiteMaintenanceError(f"Backup manifest does not list {name}.")
            if entry.get("sha256") != _sha256(database_path):
                raise SQLiteMaintenanceError(f"Backup checksum does not match: {name}")
            if entry.get("size_bytes") != database_path.stat().st_size:
                raise SQLiteMaintenanceError(f"Backup size does not match: {name}")
        verified.append(name)
    return tuple(verified)


def backup_stores(source_directory: Path, destination_directory: Path) -> Path:
    """Create a verified four-database backup; never overwrite an existing folder."""
    source = source_directory.expanduser().resolve()
    destination = destination_directory.expanduser().resolve()
    if source == destination or source in destination.parents:
        raise SQLiteMaintenanceError(
            "Backup destination must be outside the source data directory."
        )
    if destination.exists():
        raise FileExistsError(f"Backup destination already exists: {destination}")
    if not source.is_dir():
        raise SQLiteMaintenanceError(f"Database directory does not exist: {source}")

    destination.mkdir(parents=True)
    try:
        entries: list[dict[str, object]] = []
        for name in DATABASE_FILES:
            source_path = source / name
            if not source_path.is_file():
                raise SQLiteMaintenanceError(f"Required database is missing: {name}")
            backup_path = destination / name
            backup_sqlite_database(str(source_path), str(backup_path))
            entries.append({
                "name": name,
                "size_bytes": backup_path.stat().st_size,
                "sha256": _sha256(backup_path),
            })

        manifest = {
            "format_version": 1,
            "created_at_utc": datetime.now(UTC).isoformat(),
            "files": entries,
        }
        manifest_temporary = destination / f".{MANIFEST_NAME}.tmp"
        manifest_temporary.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        manifest_temporary.replace(destination / MANIFEST_NAME)
        verify_stores(destination, require_manifest=True)
        return destination
    except Exception:
        shutil.rmtree(destination, ignore_errors=True)
        raise


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify or back up the local Crypto AI Trader SQLite stores."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="Run SQLite quick_check and foreign_key_check.")
    check.add_argument("--data-dir", type=Path, default=Path("data"))

    backup = commands.add_parser("backup", help="Create a verified, checksummed backup set.")
    backup.add_argument("--data-dir", type=Path, default=Path("data"))
    backup.add_argument("--destination", type=Path, required=True)

    verify = commands.add_parser("verify-backup", help="Verify a backup set and its checksums.")
    verify.add_argument("--backup-dir", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = _build_parser().parse_args(argv)
    try:
        if arguments.command == "check":
            verified = verify_stores(arguments.data_dir)
            print("SQLite integrity checks passed:")
            for name in verified:
                print(f"  OK  {name}")
        elif arguments.command == "backup":
            destination = backup_stores(arguments.data_dir, arguments.destination)
            print(f"Verified backup created: {destination}")
            for name in DATABASE_FILES:
                print(f"  OK  {name}")
            print(f"  OK  {MANIFEST_NAME}")
        else:
            verified = verify_stores(arguments.backup_dir, require_manifest=True)
            print("Backup integrity and checksum checks passed:")
            for name in verified:
                print(f"  OK  {name}")
            print(f"  OK  {MANIFEST_NAME}")
        return 0
    except (FileExistsError, FileNotFoundError, SQLiteMaintenanceError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
