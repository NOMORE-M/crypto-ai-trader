"""Tests for the offline SQLite maintenance and backup utility."""

import sqlite3
from pathlib import Path

import pytest

from crypto_trader.sqlite_maintenance import (
    DATABASE_FILES,
    SQLiteMaintenanceError,
    backup_stores,
    verify_stores,
)


def _create_store_set(directory: Path) -> None:
    directory.mkdir(parents=True)
    for filename in DATABASE_FILES:
        connection = sqlite3.connect(directory / filename)
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                "CREATE TABLE audit_rows (id INTEGER PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT INTO audit_rows (value) VALUES (?)",
                (filename,),
            )
            connection.commit()
        finally:
            connection.close()


def test_backup_and_verify_cover_all_four_sqlite_stores(tmp_path: Path) -> None:
    source = tmp_path / "data"
    destination = tmp_path / "external-backup" / "paper-soak-1"
    _create_store_set(source)

    backup = backup_stores(source, destination)

    assert backup == destination.resolve()
    assert verify_stores(destination, require_manifest=True) == DATABASE_FILES
    assert (destination / "manifest.json").is_file()


def test_backup_verification_detects_checksum_mismatch(tmp_path: Path) -> None:
    source = tmp_path / "data"
    destination = tmp_path / "backup"
    _create_store_set(source)
    backup_stores(source, destination)

    changed = sqlite3.connect(destination / DATABASE_FILES[0])
    try:
        changed.execute(
            "INSERT INTO audit_rows (value) VALUES ('tampered after backup')"
        )
        changed.commit()
    finally:
        changed.close()

    with pytest.raises(SQLiteMaintenanceError, match="checksum does not match"):
        verify_stores(destination, require_manifest=True)


def test_backup_never_overwrites_existing_destination(tmp_path: Path) -> None:
    source = tmp_path / "data"
    destination = tmp_path / "backup"
    _create_store_set(source)
    destination.mkdir()

    with pytest.raises(FileExistsError):
        backup_stores(source, destination)


def test_backup_destination_cannot_be_inside_live_data_directory(tmp_path: Path) -> None:
    source = tmp_path / "data"
    _create_store_set(source)

    with pytest.raises(SQLiteMaintenanceError, match="outside the source"):
        backup_stores(source, source / "backup")
