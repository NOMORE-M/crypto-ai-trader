#!/usr/bin/env python3
"""Installed SQLite integrity and backup helper for the five-module application.

This is an operational utility, not an additional trading or prediction module.
It coordinates the shared FOUNDATION SQLite primitives and the four local stores.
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

from crypto_trader.foundation import backup_sqlite_database, verify_sqlite_connection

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
    except (OSError, sqlite3.Error) as exc:
        raise SQLiteMaintenanceError(f"Integrity check failed for {path.name}.") from exc



def market_data_coverage(
    directory: Path,
    *,
    timeframe: str | None = None,
) -> dict[str, object]:
    """Return a read-only per-market/timeframe candle coverage inventory.

    Counts and date ranges are descriptive only: this report does not claim
    candle continuity, fill gaps, or modify any of the SQLite stores.
    """
    root = directory.expanduser().resolve()
    if not root.is_dir():
        raise SQLiteMaintenanceError(f"Database directory does not exist: {root}")
    database_path = root / "market_data.sqlite3"
    if not database_path.is_file():
        raise SQLiteMaintenanceError(
            f"Market-data database is missing: {database_path.name}"
        )

    uri = f"file:{quote(database_path.as_posix(), safe='/:')}?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=10.0)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA query_only = ON")
            table = connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='market_candles'"
            ).fetchone()
            if table is None:
                raise SQLiteMaintenanceError(
                    "Market-data database has no market_candles table."
                )

            columns = {
                str(row["name"])
                for row in connection.execute("PRAGMA table_info(market_candles)")
            }
            required_columns = {
                "exchange_id",
                "market_type",
                "product_type",
                "symbol",
                "timeframe",
                "open_time_ms",
                "close_time_ms",
            }
            missing_columns = required_columns - columns
            if missing_columns:
                raise SQLiteMaintenanceError(
                    "Market-data candle schema is missing required columns: "
                    + ", ".join(sorted(missing_columns))
                )

            where = " WHERE timeframe = ?" if timeframe else ""
            parameters: tuple[object, ...] = (timeframe,) if timeframe else ()
            rows = connection.execute(
                "SELECT exchange_id, market_type, product_type, symbol, timeframe, "
                "COUNT(*) AS stored_candles, MIN(open_time_ms) AS first_open_ms, "
                "MAX(close_time_ms) AS last_close_ms "
                "FROM market_candles"
                + where
                + " GROUP BY exchange_id, market_type, product_type, symbol, timeframe "
                "ORDER BY exchange_id, market_type, product_type, quote_asset, symbol, timeframe"
                if "quote_asset" in columns
                else "SELECT exchange_id, market_type, product_type, symbol, timeframe, "
                "COUNT(*) AS stored_candles, MIN(open_time_ms) AS first_open_ms, "
                "MAX(close_time_ms) AS last_close_ms FROM market_candles"
                + where
                + " GROUP BY exchange_id, market_type, product_type, symbol, timeframe "
                "ORDER BY exchange_id, market_type, product_type, symbol, timeframe",
                parameters,
            ).fetchall()

            inactive_counts: dict[tuple[str, str, str, str, str], int] = {}
            inactive_table = connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE type='table' "
                "AND name='market_inactive_intervals'"
            ).fetchone()
            if inactive_table is not None:
                inactive_rows = connection.execute(
                    "SELECT exchange_id, market_type, product_type, symbol, timeframe, "
                    "COUNT(*) AS interval_count FROM market_inactive_intervals "
                    "GROUP BY exchange_id, market_type, product_type, symbol, timeframe"
                ).fetchall()
                inactive_counts = {
                    (
                        str(row["exchange_id"]),
                        str(row["market_type"]),
                        str(row["product_type"]),
                        str(row["symbol"]),
                        str(row["timeframe"]),
                    ): int(row["interval_count"])
                    for row in inactive_rows
                }

            instruments: list[dict[str, object]] = []
            total_candles = 0
            for row in rows:
                first_ms = int(row["first_open_ms"])
                last_ms = int(row["last_close_ms"])
                try:
                    first_time = datetime.fromtimestamp(first_ms / 1000, tz=UTC)
                    last_time = datetime.fromtimestamp(last_ms / 1000, tz=UTC)
                except (OverflowError, OSError, ValueError) as exc:
                    raise SQLiteMaintenanceError(
                        "Market-data database contains an invalid candle timestamp."
                    ) from exc
                count = int(row["stored_candles"])
                total_candles += count
                key = (
                    str(row["exchange_id"]),
                    str(row["market_type"]),
                    str(row["product_type"]),
                    str(row["symbol"]),
                    str(row["timeframe"]),
                )
                instruments.append(
                    {
                        "exchange_id": key[0],
                        "market_type": key[1],
                        "product_type": key[2],
                        "symbol": key[3],
                        "timeframe": key[4],
                        "stored_candles": count,
                        "first_open_time_utc": first_time.isoformat(),
                        "last_close_time_utc": last_time.isoformat(),
                        "date_span_days": round(
                            (last_time - first_time).total_seconds() / 86_400,
                            3,
                        ),
                        "verified_inactive_interval_count": inactive_counts.get(key, 0),
                    }
                )

            return {
                "report_version": 1,
                "database": str(database_path),
                "generated_at_utc": datetime.now(UTC).isoformat(),
                "timeframe_filter": timeframe,
                "market_symbol_timeframe_groups": len(instruments),
                "total_stored_candles": total_candles,
                "timeframes": sorted({item["timeframe"] for item in instruments}),
                "coverage_note": (
                    "Counts and first/last timestamps only; this report does not "
                    "assert uninterrupted cadence or infer missing candles."
                ),
                "markets": instruments,
            }
        finally:
            connection.close()
    except SQLiteMaintenanceError:
        raise
    except (OSError, sqlite3.Error) as exc:
        raise SQLiteMaintenanceError(
            "Could not read the market-data SQLite database in read-only mode."
        ) from exc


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

    coverage = commands.add_parser(
        "coverage",
        help="Report per-symbol historical candle coverage without changing the database.",
    )
    coverage.add_argument("--data-dir", type=Path, default=Path("data"))
    coverage.add_argument(
        "--timeframe",
        default=None,
        help="Optional exact timeframe filter such as 5m or 1h.",
    )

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
        elif arguments.command == "coverage":
            report = market_data_coverage(
                arguments.data_dir,
                timeframe=arguments.timeframe,
            )
            print(json.dumps(report, indent=2, sort_keys=True))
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
    except (SQLiteMaintenanceError, OSError, sqlite3.Error, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
