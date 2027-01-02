#!/usr/bin/env python3
"""Command-line interface for the reusable SQLite maintenance library."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

from crypto_trader.binance_public_data import (
    DEFAULT_MAX_AGGTRADE_ARCHIVE_BYTES,
    import_spot_aggtrades,
    import_spot_klines,
    stored_spot_symbols,
)
from crypto_trader.sqlite_maintenance import (
    DATABASE_FILES,
    MANIFEST_NAME,
    SQLiteMaintenanceError,
    audit_market_query_plans,
    audit_sqlite_schema,
    backup_stores,
    market_data_coverage,
    verify_stores,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify or back up the local Crypto AI Trader SQLite stores."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="Run SQLite quick_check and foreign_key_check.")
    check.add_argument("--data-dir", type=Path, default=Path("data"))

    schema_audit = commands.add_parser(
        "audit-schema",
        help="Read required tables and application indexes without changing SQLite stores.",
    )
    schema_audit.add_argument("--data-dir", type=Path, default=Path("data"))

    query_plan_audit = commands.add_parser(
        "audit-query-plans",
        help="Explain current ticker and candle query plans without reading result rows.",
    )
    query_plan_audit.add_argument("--data-dir", type=Path, default=Path("data"))

    coverage = commands.add_parser(
        "coverage",
        help="Report per-symbol historical candle coverage without changing the database.",
    )
    coverage.add_argument("--data-dir", type=Path, default=Path("data"))
    coverage.add_argument(
        "--timeframe",
        default=None,
        help="Optional exact candle timeframe filter such as 5m or 1h.",
    )
    coverage.add_argument(
        "--include-observations",
        action="store_true",
        help=(
            "Also group market_observations by source, dataset, schema and symbol. "
            "This performs an additional read-only aggregation query."
        ),
    )
    coverage.add_argument(
        "--include-quote-continuity",
        action="store_true",
        help=(
            "Also report distinct bookTicker snapshot buckets, duplicate rows and "
            "unobserved intervals between first/last snapshots. Implies "
            "--include-observations and performs a read-only aggregation over quote rows."
        ),
    )
    coverage.add_argument(
        "--include-quote-batch-cadence",
        action="store_true",
        help=(
            "Also report per-bucket broad quote batch sizes, daily batch counts and "
            "inter-batch gaps. Implies --include-quote-continuity and remains read-only."
        ),
    )
    coverage.add_argument(
        "--include-training-window-scope",
        action="store_true",
        help=(
            "Also report conservative per-market corporate-action source-review envelopes "
            "for a rolling scheduled-training candle window. Requires --timeframe. "
            "Read-only; does not create catalogue assertions."
        ),
    )
    coverage.add_argument(
        "--training-history-candle-limit",
        type=int,
        default=60_000,
        help="Scheduled-training candle history limit for the scope report (default: 60000).",
    )
    coverage.add_argument(
        "--training-quote-asset",
        default="USDT",
        help="Spot quote-asset suffix to include in the scope report (default: USDT).",
    )
    coverage.add_argument(
        "--training-minimum-feature-history",
        type=int,
        default=21,
        help=(
            "Minimum warm-up candles used to count a market as having feature "
            "history (default: 21)."
        ),
    )
    coverage.add_argument(
        "--training-maximum-feature-lookback",
        type=int,
        default=480,
        help="Maximum feature lookback in candles, recorded as scope metadata (default: 480).",
    )
    coverage.add_argument(
        "--training-maximum-horizon",
        default="24h",
        help=(
            "Maximum configured forward outcome horizon, recorded as scope metadata "
            "(default: 24h)."
        ),
    )

    archive_import = commands.add_parser(
        "import-binance-spot-klines",
        help=(
            "Download and checksum-verify bounded Binance Spot 5m archives; "
            "dry-run unless --apply is supplied."
        ),
        description=(
            "Historical archive import for any supplied Spot symbols. "
            "Before --apply, stop the application and create/verify a coordinated "
            "four-store backup. Each archive uses an independent SQLite transaction."
        ),
    )
    archive_import.add_argument("--data-dir", type=Path, default=Path("data"))
    archive_import.add_argument(
        "--backup-dir",
        type=Path,
        help=(
            "Verified four-store backup directory required with --apply; the directory "
            "must contain the backup manifest and all four SQLite stores."
        ),
    )
    archive_import.add_argument(
        "--symbol",
        action="append",
        default=[],
        help="Spot symbol in BASE/QUOTE form. Repeat for multiple symbols.",
    )
    archive_import.add_argument(
        "--symbols-file",
        type=Path,
        help=(
            "Optional UTF-8 file with one BASE/QUOTE symbol per line; "
            "blank lines and # comments are ignored."
        ),
    )
    archive_import.add_argument(
        "--all-stored-spot-symbols",
        action="store_true",
        help=(
            "Include stored Binance Spot symbols for --stored-quote-asset "
            "(USDT by default), including inactive historical symbols."
        ),
    )
    archive_import.add_argument(
        "--stored-quote-asset",
        default="USDT",
        help=(
            "Quote asset used only for --all-stored-spot-symbols; default: USDT. "
            "Use '*' to explicitly include every stored Spot quote asset. "
            "Explicit --symbol and --symbols-file entries are unchanged."
        ),
    )
    archive_import.add_argument(
        "--start-date",
        required=True,
        help="Inclusive UTC archive start date in YYYY-MM-DD format.",
    )
    archive_import.add_argument(
        "--end-date",
        required=True,
        help="Inclusive UTC archive end date in YYYY-MM-DD format.",
    )
    archive_import.add_argument(
        "--max-archives",
        type=int,
        default=24,
        help="Maximum archive files per run (default: 24).",
    )
    archive_import.add_argument(
        "--max-archive-mb",
        type=int,
        default=50,
        help="Maximum compressed archive size in MiB (default: 50).",
    )
    archive_import.add_argument(
        "--apply",
        action="store_true",
        help=(
            "Write newly validated candles. Stop the trading application and "
            "verify a coordinated four-store backup before using this flag."
        ),
    )
    archive_import.add_argument(
        "--confirm-application-stopped",
        action="store_true",
        help=(
            "Explicitly confirm crypto-ai-trader has been stopped before "
            "applying archive writes."
        ),
    )

    aggtrade_import = commands.add_parser(
        "import-binance-spot-aggtrades",
        help=(
            "Download checksum-verified daily Spot aggTrade archives into complete "
            "5m flow observations; dry-run unless --apply is supplied."
        ),
        description=(
            "Aggregate historical Binance Spot aggTrades into the existing "
            "spot_microstructure_5m observation schema. Archived trades do not "
            "provide bookTicker quotes or historical spread."
        ),
    )
    aggtrade_import.add_argument("--data-dir", type=Path, default=Path("data"))
    aggtrade_import.add_argument(
        "--backup-dir",
        type=Path,
        help="Separate verified four-store backup directory required with --apply.",
    )
    aggtrade_import.add_argument(
        "--symbol",
        action="append",
        default=[],
        help="Spot symbol in BASE/QUOTE form. Repeat for multiple symbols.",
    )
    aggtrade_import.add_argument(
        "--symbols-file",
        type=Path,
        help=(
            "Optional UTF-8 file with one BASE/QUOTE symbol per line; "
            "blank lines and # comments are ignored."
        ),
    )
    aggtrade_import.add_argument(
        "--all-stored-spot-symbols",
        action="store_true",
        help=(
            "Include stored Binance Spot symbols for --stored-quote-asset "
            "(USDT by default), including inactive historical symbols."
        ),
    )
    aggtrade_import.add_argument(
        "--stored-quote-asset",
        default="USDT",
        help=(
            "Quote asset used only for --all-stored-spot-symbols; default: USDT. "
            "Use '*' to explicitly include every stored Spot quote asset. "
            "Explicit --symbol and --symbols-file entries are unchanged."
        ),
    )
    aggtrade_import.add_argument(
        "--start-date",
        required=True,
        help="Inclusive UTC day in YYYY-MM-DD format.",
    )
    aggtrade_import.add_argument(
        "--end-date",
        required=True,
        help="Inclusive UTC day in YYYY-MM-DD format.",
    )
    aggtrade_import.add_argument(
        "--max-archives",
        type=int,
        default=24,
        help="Maximum daily archive files per run (default: 24).",
    )
    aggtrade_import.add_argument(
        "--max-archive-mb",
        type=int,
        default=DEFAULT_MAX_AGGTRADE_ARCHIVE_BYTES // (1024 * 1024),
        help="Maximum compressed daily archive size in MiB (default: 256).",
    )
    aggtrade_import.add_argument(
        "--max-uncompressed-gb",
        type=int,
        default=2,
        help="Maximum uncompressed daily CSV size in GiB (default: 2).",
    )
    aggtrade_import.add_argument(
        "--apply",
        action="store_true",
        help=(
            "Write validated flow buckets; requires a verified backup and "
            "stopped-app confirmation."
        ),
    )
    aggtrade_import.add_argument(
        "--confirm-application-stopped",
        action="store_true",
        help="Explicitly confirm crypto-ai-trader has been stopped before applying writes.",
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
        elif arguments.command == "audit-schema":
            report = audit_sqlite_schema(arguments.data_dir)
            print(json.dumps(report, indent=2, sort_keys=True))
            if report["status"] != "ok":
                return 1
        elif arguments.command == "audit-query-plans":
            report = audit_market_query_plans(arguments.data_dir)
            print(json.dumps(report, indent=2, sort_keys=True))
        elif arguments.command == "coverage":
            report = market_data_coverage(
                arguments.data_dir,
                timeframe=arguments.timeframe,
                include_observations=arguments.include_observations,
                include_quote_continuity=arguments.include_quote_continuity,
                include_quote_batch_cadence=arguments.include_quote_batch_cadence,
                include_training_window_scope=arguments.include_training_window_scope,
                training_history_candle_limit=arguments.training_history_candle_limit,
                training_quote_asset=arguments.training_quote_asset,
                training_minimum_feature_history=arguments.training_minimum_feature_history,
                training_maximum_feature_lookback=arguments.training_maximum_feature_lookback,
                training_maximum_horizon=arguments.training_maximum_horizon,
            )
            print(json.dumps(report, indent=2, sort_keys=True))
        elif arguments.command == "import-binance-spot-aggtrades":
            symbols = list(arguments.symbol)
            if arguments.all_stored_spot_symbols:
                symbols.extend(
                    stored_spot_symbols(
                        arguments.data_dir,
                        quote_asset=(
                            None if arguments.stored_quote_asset == "*"
                            else arguments.stored_quote_asset
                        ),
                    )
                )
            if arguments.symbols_file is not None:
                symbols_path = arguments.symbols_file.expanduser()
                try:
                    file_symbols = [
                        line.strip()
                        for line in symbols_path.read_text(encoding="utf-8").splitlines()
                        if line.strip() and not line.lstrip().startswith("#")
                    ]
                except OSError as exc:
                    raise SQLiteMaintenanceError(
                        f"Could not read symbols file: {symbols_path}"
                    ) from exc
                symbols.extend(file_symbols)

            try:
                start_date = date.fromisoformat(arguments.start_date)
                end_date = date.fromisoformat(arguments.end_date)
            except ValueError as exc:
                raise SQLiteMaintenanceError(
                    "Archive dates must use the YYYY-MM-DD format."
                ) from exc

            if not symbols:
                raise SQLiteMaintenanceError(
                    "Supply at least one --symbol, --symbols-file or "
                    "--all-stored-spot-symbols."
                )
            if arguments.max_archive_mb < 1 or arguments.max_uncompressed_gb < 1:
                raise SQLiteMaintenanceError(
                    "--max-archive-mb and --max-uncompressed-gb must be positive."
                )

            backup_verified = False
            application_stopped = False
            if arguments.apply:
                if not arguments.confirm_application_stopped:
                    raise SQLiteMaintenanceError(
                        "--confirm-application-stopped is required with --apply."
                    )
                if arguments.backup_dir is None:
                    raise SQLiteMaintenanceError(
                        "--backup-dir is required with --apply; verify a coordinated "
                        "four-store backup before importing observations."
                    )
                data_directory = arguments.data_dir.expanduser().resolve()
                backup_directory = arguments.backup_dir.expanduser().resolve()
                if (
                    backup_directory == data_directory
                    or backup_directory in data_directory.parents
                    or data_directory in backup_directory.parents
                ):
                    raise SQLiteMaintenanceError(
                        "--backup-dir must be separate from and outside the live data directory."
                    )
                verified_backup = verify_stores(
                    backup_directory,
                    require_manifest=True,
                )
                print(
                    "Verified pre-import backup: " + ", ".join(verified_backup),
                    file=sys.stderr,
                )
                backup_verified = True
                application_stopped = True

            report = import_spot_aggtrades(
                arguments.data_dir,
                symbols,
                start_date,
                end_date,
                apply=arguments.apply,
                backup_verified=backup_verified,
                application_stopped=application_stopped,
                max_archives=arguments.max_archives,
                max_archive_bytes=arguments.max_archive_mb * 1024 * 1024,
                max_uncompressed_bytes=arguments.max_uncompressed_gb * 1024 * 1024 * 1024,
            )
            print(json.dumps(report, indent=2, sort_keys=True))
            if not arguments.apply:
                print(
                    "DRY RUN ONLY: no flow observations were written. Review the report, "
                    "stop the application, and verify a coordinated four-store backup "
                    "before rerunning with --apply.",
                    file=sys.stderr,
                )
        elif arguments.command == "import-binance-spot-klines":
            symbols = list(arguments.symbol)
            if arguments.all_stored_spot_symbols:
                symbols.extend(
                    stored_spot_symbols(
                        arguments.data_dir,
                        quote_asset=(
                            None if arguments.stored_quote_asset == "*"
                            else arguments.stored_quote_asset
                        ),
                    )
                )
            if arguments.symbols_file is not None:
                symbols_path = arguments.symbols_file.expanduser()
                try:
                    file_symbols = [
                        line.strip()
                        for line in symbols_path.read_text(encoding="utf-8").splitlines()
                        if line.strip() and not line.lstrip().startswith("#")
                    ]
                except OSError as exc:
                    raise SQLiteMaintenanceError(
                        f"Could not read symbols file: {symbols_path}"
                    ) from exc
                symbols.extend(file_symbols)

            try:
                start_date = date.fromisoformat(arguments.start_date)
                end_date = date.fromisoformat(arguments.end_date)
            except ValueError as exc:
                raise SQLiteMaintenanceError(
                    "Archive dates must use the YYYY-MM-DD format."
                ) from exc

            if not symbols:
                raise SQLiteMaintenanceError(
                    "Supply at least one --symbol or a non-empty --symbols-file."
                )
            if arguments.max_archive_mb < 1:
                raise SQLiteMaintenanceError("--max-archive-mb must be positive.")

            backup_verified = False
            application_stopped = False
            if arguments.apply:
                if not arguments.confirm_application_stopped:
                    raise SQLiteMaintenanceError(
                        "--confirm-application-stopped is required with --apply."
                    )
                if arguments.backup_dir is None:
                    raise SQLiteMaintenanceError(
                        "--backup-dir is required with --apply; verify a coordinated "
                        "four-store backup before importing data."
                    )
                data_directory = arguments.data_dir.expanduser().resolve()
                backup_directory = arguments.backup_dir.expanduser().resolve()
                if (
                    backup_directory == data_directory
                    or backup_directory in data_directory.parents
                    or data_directory in backup_directory.parents
                ):
                    raise SQLiteMaintenanceError(
                        "--backup-dir must be separate from and outside the live data directory."
                    )
                verified_backup = verify_stores(
                    backup_directory,
                    require_manifest=True,
                )
                print(
                    "Verified pre-import backup: " + ", ".join(verified_backup),
                    file=sys.stderr,
                )
                backup_verified = True
                application_stopped = True

            report = import_spot_klines(
                arguments.data_dir,
                symbols,
                start_date,
                end_date,
                apply=arguments.apply,
                backup_verified=backup_verified,
                application_stopped=application_stopped,
                max_archives=arguments.max_archives,
                max_archive_bytes=arguments.max_archive_mb * 1024 * 1024,
            )
            print(json.dumps(report, indent=2, sort_keys=True))
            if not arguments.apply:
                print(
                    "DRY RUN ONLY: no candles were written. Review the report, "
                    "stop the application, and verify a coordinated four-store "
                    "backup before rerunning with --apply.",
                    file=sys.stderr,
                )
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
