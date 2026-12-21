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
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from crypto_trader.binance_public_data import (
    DEFAULT_MAX_AGGTRADE_ARCHIVE_BYTES,
    import_spot_aggtrades,
    import_spot_klines,
    stored_spot_symbols,
)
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


_REQUIRED_TABLES: dict[str, tuple[str, ...]] = {
    "market_data.sqlite3": (
        "market_tickers",
        "market_candles",
        "market_observations",
        "market_inactive_intervals",
    ),
    "paper_trading.sqlite3": (
        "paper_account",
        "paper_account_baseline",
        "paper_orders",
        "paper_positions",
        "paper_fills",
        "paper_daily_pnl",
        "paper_ledger",
        "paper_state",
        "paper_exit_plans",
    ),
    "application.sqlite3": (
        "application_cycles",
        "application_decisions",
        "application_issues",
        "application_state",
    ),
    "model_registry.sqlite3": ("model_versions",),
}

# (index name, owning table, ordered (column, descending) pairs, partial index)
_REQUIRED_INDEXES: dict[
    str, tuple[tuple[str, str, tuple[tuple[str, bool], ...], bool], ...]
] = {
    "market_data.sqlite3": (
        ("idx_tickers_latest", "market_tickers",
         (("exchange_id", False), ("market_type", False), ("product_type", False),
          ("symbol", False), ("observed_at_ms", True)), False),
        ("idx_candles_range", "market_candles",
         (("exchange_id", False), ("market_type", False), ("product_type", False),
          ("symbol", False), ("timeframe", False), ("open_time_ms", False)), False),
        ("idx_observations_scope_time", "market_observations",
         (("source_id", False), ("dataset", False), ("exchange_id", False),
          ("symbol", False), ("observed_at_ms", False)), False),
        ("idx_observations_dataset_time", "market_observations",
         (("dataset", False), ("observed_at_ms", False)), False),
        ("idx_observations_instrument_time", "market_observations",
         (("exchange_id", False), ("symbol", False), ("observed_at_ms", False)), False),
        ("idx_observations_global_time", "market_observations",
         (("observed_at_ms", False),), True),
        ("idx_inactive_intervals_range", "market_inactive_intervals",
         (("exchange_id", False), ("market_type", False), ("product_type", False),
          ("symbol", False), ("timeframe", False), ("start_time_ms", False),
          ("end_time_ms", False)), False),
    ),
    "paper_trading.sqlite3": (
        ("idx_paper_orders_status", "paper_orders",
         (("status", False), ("created_at", False)), False),
        ("idx_paper_fills_order", "paper_fills",
         (("client_order_id", False), ("fill_id", False)), False),
        ("idx_paper_orders_model", "paper_orders",
         (("model_id", False), ("model_version", False)), False),
    ),
    "application.sqlite3": (
        ("idx_application_cycles_started", "application_cycles",
         (("started_at_ms", True),), False),
        ("idx_application_decisions_cycle", "application_decisions",
         (("cycle_id", False), ("assessed_at_ms", False)), False),
        ("idx_application_issues_cycle", "application_issues",
         (("cycle_id", False), ("occurred_at_ms", False)), False),
    ),
    "model_registry.sqlite3": (
        ("idx_model_versions_horizon_status", "model_versions",
         (("horizon_name", False), ("status", False), ("created_at", True)), False),
    ),
}


def audit_sqlite_schema(directory: Path) -> dict[str, object]:
    """Audit required tables and application indexes using read-only connections.

    The audit reads SQLite schema metadata only. It does not scan table rows,
    create or repair indexes, run migrations, checkpoint WAL files, or modify
    any of the four stores.
    """
    root = directory.expanduser().resolve()
    if not root.is_dir():
        raise SQLiteMaintenanceError(f"Database directory does not exist: {root}")

    generated_at = datetime.now(UTC).isoformat()
    store_reports: list[dict[str, object]] = []
    missing_table_count = 0
    checked_index_count = 0
    failed_index_count = 0
    for filename in DATABASE_FILES:
        database_path = root / filename
        if not database_path.is_file():
            raise SQLiteMaintenanceError(
                f"Required database is missing: {database_path}"
            )

        uri = f"file:{quote(database_path.as_posix(), safe='/:')}?mode=ro"
        try:
            connection = sqlite3.connect(uri, uri=True, timeout=10.0)
            connection.row_factory = sqlite3.Row
            try:
                connection.execute("PRAGMA query_only = ON")
                actual_tables = {
                    str(row["name"])
                    for row in connection.execute(
                        "SELECT name FROM sqlite_schema "
                        "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
                    ).fetchall()
                }
                required_tables = _REQUIRED_TABLES[filename]
                missing_tables = sorted(set(required_tables) - actual_tables)
                missing_table_count += len(missing_tables)

                index_reports: list[dict[str, object]] = []
                for index_name, expected_table, expected_columns, expected_partial in (
                    _REQUIRED_INDEXES[filename]
                ):
                    index_metadata = connection.execute(
                        "SELECT tbl_name, sql FROM sqlite_schema "
                        "WHERE type = 'index' AND name = ?",
                        (index_name,),
                    ).fetchone()
                    actual_table = (
                        str(index_metadata["tbl_name"])
                        if index_metadata is not None else None
                    )
                    actual_columns: list[dict[str, object]] | None = None
                    actual_partial: bool | None = None
                    actual_unique: bool | None = None
                    actual_where_clause: str | None = None

                    if index_metadata is not None and index_metadata["sql"] is not None:
                        sql_text = str(index_metadata["sql"])
                        where_position = sql_text.upper().find("WHERE")
                        if where_position >= 0:
                            actual_where_clause = " ".join(
                                sql_text[where_position + len("WHERE"):].split()
                            ).casefold()

                    if actual_table is not None:
                        quoted_table = '"' + actual_table.replace('"', '""') + '"'
                        index_list = connection.execute(
                            f"PRAGMA index_list({quoted_table})"
                        ).fetchall()
                        listed_index = next(
                            (row for row in index_list if str(row["name"]) == index_name),
                            None,
                        )
                        if listed_index is not None:
                            actual_partial = bool(listed_index["partial"])
                            actual_unique = bool(listed_index["unique"])
                            quoted_index = '"' + index_name.replace('"', '""') + '"'
                            index_info = connection.execute(
                                f"PRAGMA index_xinfo({quoted_index})"
                            ).fetchall()
                            actual_columns = [
                                {
                                    "name": row["name"],
                                    "descending": bool(row["desc"]),
                                    "collation": str(row["coll"]),
                                }
                                for row in index_info
                                if bool(row["key"]) and int(row["cid"]) >= 0
                            ]

                    expected_where_clause = (
                        "instrument_json is null" if expected_partial else None
                    )
                    expected_column_report = [
                        {
                            "name": name,
                            "descending": descending,
                            "collation": "BINARY",
                        }
                        for name, descending in expected_columns
                    ]
                    if index_metadata is None:
                        index_status = "missing"
                    elif (
                        actual_table != expected_table
                        or actual_columns != expected_column_report
                        or actual_partial != expected_partial
                        or actual_unique is not False
                        or actual_where_clause != expected_where_clause
                    ):
                        index_status = "mismatch"
                    else:
                        index_status = "ok"

                    checked_index_count += 1
                    if index_status != "ok":
                        failed_index_count += 1
                    index_reports.append({
                        "name": index_name,
                        "table": expected_table,
                        "actual_table": actual_table,
                        "status": index_status,
                        "expected_columns": expected_column_report,
                        "actual_columns": actual_columns,
                        "expected_partial": expected_partial,
                        "actual_partial": actual_partial,
                        "expected_unique": False,
                        "actual_unique": actual_unique,
                        "expected_where_clause": expected_where_clause,
                        "actual_where_clause": actual_where_clause,
                    })

                store_status = (
                    "ok"
                    if not missing_tables
                    and all(item["status"] == "ok" for item in index_reports)
                    else "needs_attention"
                )
                store_reports.append({
                    "database": filename,
                    "path": str(database_path),
                    "status": store_status,
                    "required_tables": len(required_tables),
                    "missing_tables": missing_tables,
                    "indexes_checked": len(index_reports),
                    "indexes": index_reports,
                })
            finally:
                connection.close()
        except sqlite3.Error as exc:
            raise SQLiteMaintenanceError(
                f"Could not read schema metadata from {filename}."
            ) from exc

    return {
        "report_version": 1,
        "generated_at_utc": generated_at,
        "data_directory": str(root),
        "read_only": True,
        "status": (
            "ok" if missing_table_count == 0 and failed_index_count == 0
            else "needs_attention"
        ),
        "stores_checked": len(store_reports),
        "required_tables_missing": missing_table_count,
        "indexes_checked": checked_index_count,
        "indexes_missing_or_mismatched": failed_index_count,
        "stores": store_reports,
        "scope_note": (
            "Checks required application tables and the 14 explicitly declared "
            "operational indexes, including indexed column order, DESC flags, "
            "collations, uniqueness and the partial-index predicate. Reads schema metadata "
            "only; it does not inspect "
            "all table columns, row contents, query plans, data quality, or WAL health. "
            "No schema changes or repairs are made."
        ),
    }



def audit_market_query_plans(directory: Path) -> dict[str, object]:
    """Report SQLite plans for the application's latest-ticker and candle-range reads.

    Uses EXPLAIN QUERY PLAN against a read-only connection. The SELECT statements
    are compiled for planning only; no market rows are fetched or modified.
    """
    root = directory.expanduser().resolve()
    if not root.is_dir():
        raise SQLiteMaintenanceError(f"Database directory does not exist: {root}")

    database_path = root / "market_data.sqlite3"
    if not database_path.is_file():
        raise SQLiteMaintenanceError(
            f"Market-data database is missing: {database_path.name}"
        )

    queries: dict[str, tuple[str, tuple[object, ...], str]] = {
        "latest_ticker": (
            """
            SELECT * FROM market_tickers
            WHERE exchange_id = ?
              AND market_type = ?
              AND product_type = ?
              AND symbol = ?
            ORDER BY observed_at_ms DESC LIMIT 1
            """,
            ("binance", "crypto", "spot", "BTC/USDT"),
            "SQLiteMarketDataStore._get_latest_ticker_sync",
        ),
        "candle_range": (
            """
            SELECT * FROM market_candles
            WHERE exchange_id = ?
              AND market_type = ?
              AND product_type = ?
              AND symbol = ?
              AND timeframe = ?
              AND open_time_ms >= ?
              AND open_time_ms <= ?
            ORDER BY open_time_ms ASC
            LIMIT ?
            """,
            (
                "binance",
                "crypto",
                "spot",
                "BTC/USDT",
                "5m",
                0,
                2**63 - 1,
                100,
            ),
            "SQLiteMarketDataStore._get_candles_sync (bounded range)",
        ),
    }

    uri = f"file:{quote(database_path.as_posix(), safe='/:')}?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=10.0)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA query_only = ON")
            report: dict[str, object] = {}
            for key, (statement, parameters, source_method) in queries.items():
                table_name = (
                    "market_tickers" if key == "latest_ticker" else "market_candles"
                )
                table_exists = connection.execute(
                    "SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?",
                    (table_name,),
                ).fetchone()
                if table_exists is None:
                    raise SQLiteMaintenanceError(
                        f"Market-data database has no {table_name} table."
                    )

                table_info = connection.execute(
                    f'PRAGMA table_info("{table_name}")'
                ).fetchall()
                primary_key = [
                    str(row["name"])
                    for row in sorted(
                        (row for row in table_info if int(row["pk"]) > 0),
                        key=lambda item: int(item["pk"]),
                    )
                ]
                plans = connection.execute(
                    "EXPLAIN QUERY PLAN " + statement,
                    parameters,
                ).fetchall()
                report[key] = {
                    "source_method": source_method,
                    "table": table_name,
                    "primary_key_columns": primary_key,
                    "plan_details": [str(row["detail"]) for row in plans],
                }
        finally:
            connection.close()
    except sqlite3.Error as exc:
        raise SQLiteMaintenanceError(
            "Could not generate read-only market query plans."
        ) from exc

    return {
        "report_version": 1,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "data_directory": str(root),
        "database": str(database_path),
        "read_only": True,
        "query_plans": report,
        "scope_note": (
            "EXPLAIN QUERY PLAN prepares the two current application SELECT shapes "
            "without executing them or reading result rows. The report shows the "
            "primary-key columns and SQLite's chosen plan details. It does not "
            "benchmark latency, estimate row counts, inspect table contents, or "
            "change schema/data/WAL state."
        ),
    }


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


def _fixed_interval_ms(timeframe: str) -> int | None:
    """Return a fixed interval duration, or None for malformed/calendar intervals."""
    if len(timeframe) < 2 or not timeframe[:-1].isdigit():
        return None
    amount = int(timeframe[:-1])
    if amount < 1:
        return None
    unit_ms = {
        "s": 1_000,
        "m": 60_000,
        "h": 3_600_000,
        "d": 86_400_000,
        "w": 604_800_000,
    }.get(timeframe[-1])
    return amount * unit_ms if unit_ms is not None else None


def _quote_snapshot_interval_ms(dataset: str) -> int | None:
    """Return a fixed quote-snapshot bucket duration, or None for calendar intervals."""
    prefix = "spot_quote_snapshot_"
    if not dataset.startswith(prefix):
        return None
    return _fixed_interval_ms(dataset[len(prefix):])



def _quote_snapshot_batch_cadence_report(
    connection: sqlite3.Connection,
    datasets: set[str],
    reference_universes: dict[str, set[tuple[str, str]]],
    universe_source: str,
) -> dict[str, object]:
    """Summarise broad quote-snapshot batches, daily cadence and inter-batch gaps.

    The query is run on the caller's read-only connection. The current ticker or
    historical-candle inventory is included only as a cardinality reference; it
    is not treated as a proven historical universe for each stored batch.
    """

    def stored_int(value: object) -> int:
        return value if isinstance(value, int) else 0

    def value_summary(values: list[int]) -> dict[str, int | float | None]:
        ordered = sorted(values)
        if not ordered:
            return {"minimum": None, "median": None, "p90": None, "maximum": None}
        middle = len(ordered) // 2
        median = (
            (ordered[middle - 1] + ordered[middle]) / 2
            if len(ordered) % 2 == 0 else ordered[middle]
        )
        p90_index = max(0, min(len(ordered) - 1, (9 * len(ordered) + 9) // 10 - 1))
        return {
            "minimum": ordered[0],
            "median": median,
            "p90": ordered[p90_index],
            "maximum": ordered[-1],
        }

    output_series: list[dict[str, object]] = []
    total_batches = 0
    total_invalid_bucket_rows = 0
    for dataset in sorted(datasets):
        interval_ms = _quote_snapshot_interval_ms(dataset)
        bucket_value = (
            "CASE WHEN json_type(payload_json, '$.bucket_start_ms') "
            "IN ('integer', 'real') THEN "
            "CAST(json_extract(payload_json, '$.bucket_start_ms') AS INTEGER) "
            "END"
        )
        alignment_divisor = interval_ms or 0
        rows = connection.execute(
            "SELECT source_id, schema_version, "
            f"{bucket_value} AS bucket_start_ms, "
            "COUNT(*) AS observation_rows, "
            "COUNT(DISTINCT CASE WHEN exchange_id IS NOT NULL AND TRIM(exchange_id) != '' "
            "AND symbol IS NOT NULL AND TRIM(symbol) != '' "
            "THEN exchange_id || char(31) || symbol END) AS distinct_instruments, "
            "COUNT(DISTINCT symbol) AS distinct_symbols, "
            "SUM(CASE WHEN exchange_id IS NULL OR TRIM(exchange_id) = '' "
            "OR symbol IS NULL OR TRIM(symbol) = '' THEN 1 ELSE 0 END) "
            "AS missing_identity_rows, "
            "COUNT(DISTINCT observed_at_ms) AS distinct_receive_timestamps, "
            "MIN(observed_at_ms) AS first_receive_ms, "
            "MAX(observed_at_ms) AS last_receive_ms, "
            f"SUM(CASE WHEN {bucket_value} IS NOT NULL AND (? > 0) "
            f"AND ({bucket_value} % ?) != 0 THEN 1 ELSE 0 END) AS unaligned_rows "
            "FROM market_observations WHERE dataset = ? "
            f"GROUP BY source_id, schema_version, {bucket_value} "
            "ORDER BY source_id, schema_version, bucket_start_ms",
            (alignment_divisor, alignment_divisor, dataset),
        ).fetchall()

        series_rows: dict[tuple[str, int], list[dict[str, object]]] = {}
        series_invalid_rows: Counter[tuple[str, int]] = Counter()
        series_unaligned_rows: Counter[tuple[str, int]] = Counter()
        for row in rows:
            series_key = (str(row["source_id"]), int(row["schema_version"]))
            bucket_raw = row["bucket_start_ms"]
            if bucket_raw is None:
                series_invalid_rows[series_key] += int(row["observation_rows"])
                continue
            bucket_ms = int(bucket_raw)
            unaligned_rows = int(row["unaligned_rows"] or 0)
            series_unaligned_rows[series_key] += unaligned_rows
            try:
                bucket_time = datetime.fromtimestamp(bucket_ms / 1000, tz=UTC)
                first_receive_ms = int(row["first_receive_ms"])
                last_receive_ms = int(row["last_receive_ms"])
                first_receive_time = datetime.fromtimestamp(
                    first_receive_ms / 1000, tz=UTC
                )
                last_receive_time = datetime.fromtimestamp(
                    last_receive_ms / 1000, tz=UTC
                )
            except (OverflowError, OSError, ValueError) as exc:
                raise SQLiteMaintenanceError(
                    "Market-data database contains an invalid quote-batch timestamp."
                ) from exc
            series_rows.setdefault(series_key, []).append(
                {
                    "bucket_start_ms": bucket_ms,
                    "bucket_start_utc": bucket_time.isoformat(),
                    "utc_date": bucket_time.date().isoformat(),
                    "bucket_aligned": (
                        bucket_ms % interval_ms == 0
                        if interval_ms is not None else None
                    ),
                    "observation_rows": int(row["observation_rows"]),
                    "distinct_instruments": int(row["distinct_instruments"]),
                    "distinct_symbols": int(row["distinct_symbols"]),
                    "missing_instrument_identity_rows": int(row["missing_identity_rows"]),
                    "duplicate_instrument_rows": max(
                        0,
                        int(row["observation_rows"])
                        - int(row["distinct_instruments"])
                        - int(row["missing_identity_rows"]),
                    ),
                    "distinct_receive_timestamps": int(row["distinct_receive_timestamps"]),
                    "receive_time_span_ms": max(0, last_receive_ms - first_receive_ms),
                    "first_receive_utc": first_receive_time.isoformat(),
                    "last_receive_utc": last_receive_time.isoformat(),
                    "receive_offset_min_ms": first_receive_ms - bucket_ms,
                    "receive_offset_max_ms": last_receive_ms - bucket_ms,
                }
            )

        all_series_keys = sorted(
            set(series_rows) | set(series_invalid_rows) | set(series_unaligned_rows)
        )
        for source_id, schema_version in all_series_keys:
            batches = series_rows.get((source_id, schema_version), [])
            row_sizes = [stored_stored_int(item["observation_rows"]) for item in batches]
            instrument_sizes = [stored_stored_int(item["distinct_instruments"]) for item in batches]
            symbol_sizes = [stored_int(item["distinct_symbols"]) for item in batches]
            aligned = sorted(
                stored_int(item["bucket_start_ms"])
                for item in batches
                if item["bucket_aligned"] is True
            )
            gap_intervals: list[dict[str, object]] = []
            missing_slots = 0
            longest_gap_ms = 0
            for previous_ms, current_ms in zip(aligned, aligned[1:]):
                delta_ms = current_ms - previous_ms
                if interval_ms is not None and delta_ms > interval_ms:
                    absent = max(0, (delta_ms // interval_ms) - 1)
                    missing_slots += absent
                    longest_gap_ms = max(longest_gap_ms, delta_ms)
                    gap_intervals.append(
                        {
                            "previous_bucket_utc": datetime.fromtimestamp(
                                previous_ms / 1000, tz=UTC
                            ).isoformat(),
                            "next_bucket_utc": datetime.fromtimestamp(
                                current_ms / 1000, tz=UTC
                            ).isoformat(),
                            "gap_minutes": round(delta_ms / 60_000, 3),
                            "missing_bucket_slots": absent,
                        }
                    )
            expected_slots = (
                ((aligned[-1] - aligned[0]) // interval_ms) + 1
                if interval_ms is not None and len(aligned) >= 2 else
                (1 if interval_ms is not None and len(aligned) == 1 else None)
            )
            reference_count = len(
                reference_universes.get(dataset.removeprefix("spot_quote_snapshot_"), set())
            )
            daily: dict[str, dict[str, object]] = {}
            for item in batches:
                day = str(item["utc_date"])
                aggregate = daily.setdefault(
                    day,
                    {
                        "batch_count": 0,
                        "total_observation_rows": 0,
                        "distinct_instrument_counts": [],
                        "observation_row_counts": Counter(),
                        "buckets_matching_reference_count": 0,
                        "buckets_below_reference_count": 0,
                        "buckets_above_reference_count": 0,
                    },
                )
                aggregate["batch_count"] = stored_int(aggregate["batch_count"]) + 1
                aggregate["total_observation_rows"] = (
                    stored_int(aggregate["total_observation_rows"])
                    + stored_int(item["observation_rows"])
                )
                cast_counts = aggregate["distinct_instrument_counts"]
                assert isinstance(cast_counts, list)
                cast_counts.append(stored_int(item["distinct_instruments"]))
                row_distribution = aggregate["observation_row_counts"]
                assert isinstance(row_distribution, Counter)
                row_distribution[stored_int(item["observation_rows"])] += 1
                if reference_count > 0:
                    field = (
                        "buckets_matching_reference_count"
                        if stored_int(item["distinct_instruments"]) == reference_count
                        else (
                            "buckets_below_reference_count"
                            if stored_int(item["distinct_instruments"]) < reference_count
                            else "buckets_above_reference_count"
                        )
                    )
                    aggregate[field] = stored_int(aggregate[field]) + 1

            daily_output: dict[str, dict[str, object]] = {}
            for day, aggregate in sorted(daily.items()):
                counts = aggregate["distinct_instrument_counts"]
                row_distribution = aggregate["observation_row_counts"]
                assert isinstance(counts, list) and isinstance(row_distribution, Counter)
                daily_output[day] = {
                    "batch_count": aggregate["batch_count"],
                    "total_observation_rows": aggregate["total_observation_rows"],
                    "distinct_instrument_count_summary": value_summary(counts),
                    "observation_row_count_distribution": {
                        str(size): count for size, count in sorted(row_distribution.items())
                    },
                    "buckets_matching_reference_count": (
                        aggregate["buckets_matching_reference_count"]
                    ),
                    "buckets_below_reference_count": aggregate["buckets_below_reference_count"],
                    "buckets_above_reference_count": aggregate["buckets_above_reference_count"],
                }

            aligned_set = set(aligned)
            total_batches += len(batches)
            invalid_rows = int(series_invalid_rows[(source_id, schema_version)])
            unaligned_rows = int(series_unaligned_rows[(source_id, schema_version)])
            total_invalid_bucket_rows += invalid_rows
            output_series.append(
                {
                    "dataset": dataset,
                    "source_id": source_id,
                    "schema_version": schema_version,
                    "timeframe": dataset.removeprefix("spot_quote_snapshot_"),
                    "bucket_interval_ms": interval_ms,
                    "reference_universe_source": universe_source,
                    "reference_instrument_count": reference_count or None,
                    "reference_note": (
                        "Reference count is the latest local active-ticker inventory or "
                        "labelled historical-candle fallback. It is a cardinality comparator, "
                        "not proof of the historical instrument set for each batch."
                    ),
                    "batch_count": len(batches),
                    "aligned_batch_count": len(aligned_set),
                    "unaligned_batch_count": sum(
                        1 for item in batches if item["bucket_aligned"] is False
                    ),
                    "unsupported_bucket_alignment_batch_count": sum(
                        1 for item in batches if item["bucket_aligned"] is None
                    ),
                    "unaligned_observation_rows": unaligned_rows,
                    "invalid_bucket_observation_rows": invalid_rows,
                    "first_bucket_utc": batches[0]["bucket_start_utc"] if batches else None,
                    "last_bucket_utc": batches[-1]["bucket_start_utc"] if batches else None,
                    "expected_bucket_slots_between_aligned_endpoints": expected_slots,
                    "missing_bucket_slots_between_aligned_endpoints": (
                        missing_slots if expected_slots is not None else None
                    ),
                    "gap_interval_count": len(gap_intervals),
                    "longest_gap_minutes": (
                        round(longest_gap_ms / 60_000, 3) if longest_gap_ms else 0
                    ),
                    "gap_intervals": gap_intervals,
                    "observation_row_count_summary": value_summary(row_sizes),
                    "distinct_instrument_count_summary": value_summary(instrument_sizes),
                    "distinct_symbol_count_summary": value_summary(symbol_sizes),
                    "observation_row_count_distribution": {
                        str(size): count
                        for size, count in sorted(Counter(row_sizes).items())
                    },
                    "distinct_instrument_count_distribution": {
                        str(size): count
                        for size, count in sorted(Counter(instrument_sizes).items())
                    },
                    "buckets_matching_reference_count": (
                        sum(1 for item in batches
                            if reference_count > 0
                            and stored_int(item["distinct_instruments"]) == reference_count)
                    ),
                    "buckets_below_reference_count": (
                        sum(1 for item in batches
                            if reference_count > 0
                            and stored_int(item["distinct_instruments"]) < reference_count)
                    ),
                    "buckets_above_reference_count": (
                        sum(1 for item in batches
                            if reference_count > 0
                            and stored_int(item["distinct_instruments"]) > reference_count)
                    ),
                    "daily_batches": daily_output,
                    "batches": batches,
                }
            )

    return {
        "read_only": True,
        "dataset_count": len(datasets),
        "series_count": len(output_series),
        "total_batches": total_batches,
        "total_invalid_bucket_observation_rows": total_invalid_bucket_rows,
        "series": output_series,
        "scope_note": (
            "Each group is identified by dataset, source_id and schema_version. Batch sizes "
            "count stored rows and distinct exchange/symbol identities; duplicate identities "
            "remain visible. Daily counts and gaps are based on numeric bucket_start_ms values. "
            "No missing quote is backfilled, no quote payload is interpreted as executable, and "
            "this diagnostic does not establish selected-signal spread coverage."
        ),
    }


def market_data_coverage(
    directory: Path,
    *,
    timeframe: str | None = None,
    include_observations: bool = False,
    include_quote_continuity: bool = False,
    include_quote_batch_cadence: bool = False,
    include_training_window_scope: bool = False,
    training_history_candle_limit: int = 60_000,
    training_quote_asset: str = "USDT",
    training_minimum_feature_history: int = 21,
    training_maximum_feature_lookback: int = 480,
    training_maximum_horizon: str = "24h",
) -> dict[str, object]:
    """Return read-only candle, observation, quote and optional training-scope inventory.

    The opt-in training scope clips archived candles to the same rolling time
    window used by scheduled training and emits a conservative per-market
    envelope covering possible feature and complete outcome windows. It is an
    archive-backed candidate scope, not the exact live-discovered batch and
    not evidence that corporate-action source coverage is complete.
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
    include_quote_continuity = include_quote_continuity or include_quote_batch_cadence
    include_observations = include_observations or include_quote_continuity
    generated_at = datetime.now(UTC)
    generated_at_ms = int(generated_at.timestamp() * 1000)
    training_scope_start_ms: int | None = None
    training_scope_end_ms: int | None = None
    training_scope_timeframe_ms: int | None = None
    training_scope_horizon_ms: int | None = None
    normalized_training_quote_asset = (
        training_quote_asset.strip().upper()
        if isinstance(training_quote_asset, str)
        else ""
    )
    if include_training_window_scope:
        if timeframe is None:
            raise SQLiteMaintenanceError(
                "--include-training-window-scope requires an exact --timeframe filter."
            )
        training_scope_timeframe_ms = _fixed_interval_ms(timeframe)
        training_scope_horizon_ms = _fixed_interval_ms(training_maximum_horizon)
        if training_scope_timeframe_ms is None:
            raise SQLiteMaintenanceError(
                "Training window scope requires a fixed candle timeframe such as 5m."
            )
        if training_scope_horizon_ms is None:
            raise SQLiteMaintenanceError(
                "Training maximum horizon must be a fixed interval such as 24h."
            )
        if (
            isinstance(training_minimum_feature_history, bool)
            or not isinstance(training_minimum_feature_history, int)
            or training_minimum_feature_history < 21
        ):
            raise SQLiteMaintenanceError(
                "Training minimum feature history must be an integer of at least 21 candles."
            )
        if (
            isinstance(training_history_candle_limit, bool)
            or not isinstance(training_history_candle_limit, int)
            or training_history_candle_limit < training_minimum_feature_history
        ):
            raise SQLiteMaintenanceError(
                "Training history candle limit must be an integer at least the minimum "
                "feature history."
            )
        if (
            isinstance(training_maximum_feature_lookback, bool)
            or not isinstance(training_maximum_feature_lookback, int)
            or training_maximum_feature_lookback < training_minimum_feature_history
        ):
            raise SQLiteMaintenanceError(
                "Training maximum feature lookback must be an integer at least the "
                "minimum feature history."
            )
        if not normalized_training_quote_asset:
            raise SQLiteMaintenanceError("Training quote asset cannot be empty.")
        training_scope_end_ms = generated_at_ms
        training_scope_start_ms = (
            training_scope_end_ms
            - training_scope_timeframe_ms * training_history_candle_limit
        )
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
            select_training_window = ""
            select_training_parameters: tuple[object, ...] = ()
            if include_training_window_scope:
                assert training_scope_start_ms is not None
                assert training_scope_end_ms is not None
                select_training_window = (
                    ", SUM(CASE WHEN open_time_ms >= ? AND close_time_ms <= ? "
                    "THEN 1 ELSE 0 END) AS training_window_candle_count "
                    ", MIN(CASE WHEN open_time_ms >= ? AND close_time_ms <= ? "
                    "THEN open_time_ms END) AS training_window_first_open_ms "
                    ", MAX(CASE WHEN open_time_ms >= ? AND close_time_ms <= ? "
                    "THEN close_time_ms END) AS training_window_last_close_ms "
                )
                select_training_parameters = (
                    training_scope_start_ms,
                    training_scope_end_ms,
                    training_scope_start_ms,
                    training_scope_end_ms,
                    training_scope_start_ms,
                    training_scope_end_ms,
                )
            rows = connection.execute(
                "SELECT exchange_id, market_type, product_type, symbol, timeframe, "
                "COUNT(*) AS stored_candles, MIN(open_time_ms) AS first_open_ms, "
                "MAX(close_time_ms) AS last_close_ms"
                + select_training_window
                + " FROM market_candles"
                + where
                + " GROUP BY exchange_id, market_type, product_type, symbol, timeframe "
                "ORDER BY exchange_id, market_type, product_type, symbol, timeframe",
                (*select_training_parameters, *parameters),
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
            training_scope_markets: list[dict[str, object]] = []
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
                if include_training_window_scope:
                    assert training_scope_timeframe_ms is not None
                    assert training_scope_horizon_ms is not None
                    symbol_parts = key[3].rsplit("/", 1)
                    if (
                        key[0] == "binance"
                        and key[1] == "crypto"
                        and key[2] == "spot"
                        and len(symbol_parts) == 2
                        and symbol_parts[1].upper() == normalized_training_quote_asset
                    ):
                        window_count = int(row["training_window_candle_count"] or 0)
                        first_window_ms = row["training_window_first_open_ms"]
                        last_window_ms = row["training_window_last_close_ms"]
                        has_feature_history = (
                            window_count >= training_minimum_feature_history
                            and first_window_ms is not None
                            and last_window_ms is not None
                        )
                        review_start: str | None = None
                        review_end: str | None = None
                        if has_feature_history:
                            review_start = datetime.fromtimestamp(
                                int(first_window_ms) / 1000,
                                tz=UTC,
                            ).isoformat()
                            review_end = datetime.fromtimestamp(
                                int(last_window_ms) / 1000,
                                tz=UTC,
                            ).isoformat()
                            required_span_ms = (
                                training_minimum_feature_history
                                * training_scope_timeframe_ms
                                + training_scope_horizon_ms
                            )
                            available_span_ms = int(last_window_ms) - int(first_window_ms)
                            scope_status = (
                                "candidate_review_envelope"
                                if available_span_ms >= required_span_ms
                                else "maximum_horizon_span_not_available"
                            )
                        else:
                            scope_status = "insufficient_completed_candles"
                        training_scope_markets.append(
                            {
                                "exchange_id": key[0],
                                "market_type": key[1],
                                "product_type": key[2],
                                "symbol": key[3],
                                "timeframe": key[4],
                                "quote_asset": normalized_training_quote_asset,
                                "training_window_completed_candle_count": window_count,
                                "first_completed_candle_open_utc": (
                                    review_start
                                ),
                                "last_completed_candle_close_utc": (
                                    review_end
                                ),
                                "candidate_source_review_start_utc": review_start,
                                "candidate_source_review_end_utc": review_end,
                                "scope_status": scope_status,
                            }
                        )

            observation_groups: list[dict[str, object]] = []
            total_observations = 0
            observation_datasets: list[str] = []
            quote_snapshot_continuity: list[dict[str, object]] = []
            quote_snapshot_batch_cadence: dict[str, object] | None = None
            quote_dataset_names: set[str] = set()
            quote_snapshot_universe_coverage: list[dict[str, object]] = []
            quote_universe_source = "not_assessed"
            quote_universe_by_timeframe: dict[str, set[tuple[str, str]]] = {}
            quote_universe_ticker_times: list[int] = []
            if include_quote_continuity:
                ticker_table = connection.execute(
                    "SELECT 1 FROM sqlite_schema WHERE type='table' "
                    "AND name='market_tickers'"
                ).fetchone()
                if ticker_table is not None:
                    ticker_columns = {
                        str(row["name"])
                        for row in connection.execute("PRAGMA table_info(market_tickers)")
                    }
                    ticker_required = {
                        "exchange_id",
                        "symbol",
                        "market_type",
                        "product_type",
                        "is_active",
                        "observed_at_ms",
                        "quote_asset",
                    }
                    if ticker_required - ticker_columns:
                        raise SQLiteMaintenanceError(
                            "Market ticker schema is missing required instrument columns: "
                            + ", ".join(sorted(ticker_required - ticker_columns))
                        )
                    latest_tickers = connection.execute(
                        "SELECT ticker.exchange_id, ticker.symbol, ticker.observed_at_ms "
                        "FROM market_tickers AS ticker "
                        "JOIN ("
                        "SELECT exchange_id, symbol, MAX(observed_at_ms) AS latest_ms "
                        "FROM market_tickers WHERE exchange_id = 'binance' "
                        "AND market_type = 'crypto' AND product_type = 'spot' "
                        "GROUP BY exchange_id, symbol"
                        ") AS latest "
                        "ON ticker.exchange_id = latest.exchange_id "
                        "AND ticker.symbol = latest.symbol "
                        "AND ticker.observed_at_ms = latest.latest_ms "
                        "WHERE ticker.exchange_id = 'binance' "
                        "AND ticker.market_type = 'crypto' "
                        "AND ticker.product_type = 'spot' AND ticker.is_active = 1 "
                        "ORDER BY ticker.symbol"
                    ).fetchall()
                    quote_universe_source = "latest_active_market_tickers"
                    ticker_universe = {
                        (str(row["exchange_id"]), str(row["symbol"]))
                        for row in latest_tickers
                    }
                    quote_universe_ticker_times = [
                        int(row["observed_at_ms"]) for row in latest_tickers
                    ]
                    quote_timeframes = (
                        [timeframe]
                        if timeframe is not None
                        else sorted({str(row["timeframe"]) for row in rows})
                    )
                    for selected_timeframe in quote_timeframes:
                        quote_universe_by_timeframe[selected_timeframe] = set(
                            ticker_universe
                        )
                else:
                    quote_universe_source = "historical_spot_candle_inventory_fallback"
                    for instrument in instruments:
                        if (
                            instrument["exchange_id"] != "binance"
                            or instrument["market_type"] != "crypto"
                            or instrument["product_type"] != "spot"
                        ):
                            continue
                        selected_timeframe = str(instrument["timeframe"])
                        if timeframe is not None and selected_timeframe != timeframe:
                            continue
                        quote_universe_by_timeframe.setdefault(
                            selected_timeframe, set()
                        ).add((
                            str(instrument["exchange_id"]),
                            str(instrument["symbol"]),
                        ))
                    if timeframe is not None and timeframe not in quote_universe_by_timeframe:
                        quote_universe_by_timeframe[timeframe] = set()

            if include_observations:
                observation_table = connection.execute(
                    "SELECT 1 FROM sqlite_schema WHERE type='table' "
                    "AND name='market_observations'"
                ).fetchone()
                if observation_table is not None:
                    observation_columns = {
                        str(row["name"])
                        for row in connection.execute(
                            "PRAGMA table_info(market_observations)"
                        )
                    }
                    observation_required = {
                        "source_id",
                        "dataset",
                        "schema_version",
                        "exchange_id",
                        "symbol",
                        "observed_at_ms",
                        "external_id",
                    }
                    if observation_required - observation_columns:
                        raise SQLiteMaintenanceError(
                            "Market-data observation schema is missing required columns: "
                            + ", ".join(sorted(observation_required - observation_columns))
                        )
                    grouped_observations = connection.execute(
                        "SELECT source_id, dataset, schema_version, exchange_id, symbol, "
                        "COUNT(*) AS stored_observations, "
                        "COUNT(DISTINCT external_id) AS distinct_external_ids, "
                        "MIN(observed_at_ms) AS first_observed_ms, "
                        "MAX(observed_at_ms) AS last_observed_ms "
                        "FROM market_observations "
                        "GROUP BY source_id, dataset, schema_version, exchange_id, symbol "
                        "ORDER BY source_id, dataset, schema_version, exchange_id, symbol"
                    ).fetchall()
                    for row in grouped_observations:
                        first_ms = int(row["first_observed_ms"])
                        last_ms = int(row["last_observed_ms"])
                        try:
                            first_time = (
                                datetime(1970, 1, 1, tzinfo=UTC)
                                + timedelta(milliseconds=first_ms)
                            )
                            last_time = (
                                datetime(1970, 1, 1, tzinfo=UTC)
                                + timedelta(milliseconds=last_ms)
                            )
                        except (OverflowError, ValueError) as exc:
                            raise SQLiteMaintenanceError(
                                "Market-data database contains an invalid observation timestamp."
                            ) from exc
                        count = int(row["stored_observations"])
                        total_observations += count
                        dataset = str(row["dataset"])
                        observation_datasets.append(dataset)
                        observation_groups.append(
                            {
                                "source_id": str(row["source_id"]),
                                "dataset": dataset,
                                "schema_version": int(row["schema_version"]),
                                "exchange_id": (
                                    str(row["exchange_id"])
                                    if row["exchange_id"] is not None
                                    else None
                                ),
                                "symbol": (
                                    str(row["symbol"]) if row["symbol"] is not None else None
                                ),
                                "stored_observations": count,
                                "distinct_external_ids": int(row["distinct_external_ids"]),
                                "first_observed_time_utc": first_time.isoformat(),
                                "last_observed_time_utc": last_time.isoformat(),
                                "date_span_days": round(
                                    (last_time - first_time).total_seconds() / 86_400,
                                    3,
                                ),
                            }
                        )

                    if include_quote_continuity:
                        # Use the dataset index's lexical prefix range so this opt-in
                        # audit only enumerates bookTicker snapshot datasets, not all
                        # flow/depth rows in a potentially very large observation DB.
                        quote_prefix = "spot_quote_snapshot_"
                        quote_upper = quote_prefix + "\uffff"
                        quote_dataset_clauses = ["dataset >= ?", "dataset < ?"]
                        quote_dataset_values: list[object] = [
                            quote_prefix,
                            quote_upper,
                        ]
                        if timeframe is not None:
                            quote_dataset_clauses.append("dataset = ?")
                            quote_dataset_values.append(quote_prefix + timeframe)
                        try:
                            json_probe = connection.execute(
                                "SELECT json_type('{\"bucket_start_ms\":1}', '$.bucket_start_ms')"
                            ).fetchone()
                        except sqlite3.Error as exc:
                            raise SQLiteMaintenanceError(
                                "Quote continuity reporting requires SQLite JSON functions."
                            ) from exc
                        if json_probe is None or str(json_probe[0]) != "integer":
                            raise SQLiteMaintenanceError(
                                "SQLite JSON functions are unavailable for quote continuity "
                                "reporting."
                            )

                        observed_quote_datasets = connection.execute(
                            "SELECT DISTINCT dataset FROM market_observations WHERE "
                            + " AND ".join(quote_dataset_clauses)
                            + " ORDER BY dataset",
                            quote_dataset_values,
                        ).fetchall()
                        quote_dataset_names = {
                            str(row["dataset"]) for row in observed_quote_datasets
                        }
                        quote_dataset_names.update(
                            "spot_quote_snapshot_" + selected_timeframe
                            for selected_timeframe in quote_universe_by_timeframe
                        )
                        bucket_value = (
                            "CASE WHEN json_type(payload_json, '$.bucket_start_ms') "
                            "IN ('integer', 'real') THEN "
                            "CAST(json_extract(payload_json, '$.bucket_start_ms') AS INTEGER) "
                            "END"
                        )
                        for dataset in sorted(quote_dataset_names):
                            interval_ms = _quote_snapshot_interval_ms(dataset)
                            alignment_divisor = interval_ms or 0
                            # One query per timeframe keeps the modulo check exact;
                            # the duration is derived from this dataset's suffix.
                            quote_rows = connection.execute(
                                "SELECT source_id, dataset, schema_version, exchange_id, symbol, "
                                "COUNT(*) AS stored_observations, "
                                f"COUNT({bucket_value}) AS valid_bucket_rows, "
                                f"COUNT(DISTINCT {bucket_value}) AS distinct_bucket_count, "
                                f"SUM(CASE WHEN {bucket_value} IS NULL THEN 1 ELSE 0 END) "
                                "AS invalid_bucket_rows, "
                                f"MIN({bucket_value}) AS first_bucket_ms, "
                                f"MAX({bucket_value}) AS last_bucket_ms, "
                                f"SUM(CASE WHEN {bucket_value} IS NOT NULL AND "
                                f"(? > 0) AND ({bucket_value} % ?) != 0 "
                                "THEN 1 ELSE 0 END) AS unaligned_bucket_rows, "
                                "MIN(observed_at_ms) AS first_observed_ms, "
                                "MAX(observed_at_ms) AS last_observed_ms "
                                "FROM market_observations WHERE dataset = ? "
                                "GROUP BY source_id, dataset, schema_version, exchange_id, symbol "
                                "ORDER BY exchange_id, symbol",
                                (alignment_divisor, alignment_divisor, dataset),
                            ).fetchall()
                            for row in quote_rows:
                                first_bucket = (
                                    int(row["first_bucket_ms"])
                                    if row["first_bucket_ms"] is not None else None
                                )
                                last_bucket = (
                                    int(row["last_bucket_ms"])
                                    if row["last_bucket_ms"] is not None else None
                                )
                                valid_rows = int(row["valid_bucket_rows"])
                                distinct_buckets = int(row["distinct_bucket_count"])
                                invalid_rows = int(row["invalid_bucket_rows"])
                                unaligned_rows = int(row["unaligned_bucket_rows"])
                                expected_buckets: int | None = None
                                unobserved_intervals: int | None = None
                                coverage_rate: float | None = None
                                if (
                                    interval_ms is not None
                                    and first_bucket is not None
                                    and last_bucket is not None
                                    and unaligned_rows == 0
                                    and last_bucket >= first_bucket
                                    and (last_bucket - first_bucket) % interval_ms == 0
                                ):
                                    expected_buckets = (
                                        (last_bucket - first_bucket) // interval_ms
                                    ) + 1
                                    unobserved_intervals = max(
                                        0,
                                        expected_buckets - distinct_buckets,
                                    )
                                    coverage_rate = round(
                                        distinct_buckets / expected_buckets,
                                        6,
                                    )
                                last_observed_ms = int(row["last_observed_ms"])
                                try:
                                    first_bucket_time = (
                                        datetime.fromtimestamp(first_bucket / 1000, tz=UTC)
                                        if first_bucket is not None else None
                                    )
                                    last_bucket_time = (
                                        datetime.fromtimestamp(last_bucket / 1000, tz=UTC)
                                        if last_bucket is not None else None
                                    )
                                    first_observed_time = datetime.fromtimestamp(
                                        int(row["first_observed_ms"]) / 1000,
                                        tz=UTC,
                                    )
                                    last_observed_time = datetime.fromtimestamp(
                                        last_observed_ms / 1000,
                                        tz=UTC,
                                    )
                                except (OverflowError, OSError, ValueError) as exc:
                                    raise SQLiteMaintenanceError(
                                        "Market-data database contains an invalid quote-snapshot "
                                        "timestamp."
                                    ) from exc
                                quote_snapshot_continuity.append(
                                    {
                                        "source_id": str(row["source_id"]),
                                        "dataset": dataset,
                                        "timeframe": dataset[len(quote_prefix):],
                                        "bucket_alignment_supported": interval_ms is not None,
                                        "schema_version": int(row["schema_version"]),
                                        "exchange_id": (
                                            str(row["exchange_id"])
                                            if row["exchange_id"] is not None else None
                                        ),
                                        "symbol": (
                                            str(row["symbol"])
                                            if row["symbol"] is not None else None
                                        ),
                                        "stored_observations": int(row["stored_observations"]),
                                        "valid_bucket_rows": valid_rows,
                                        "distinct_snapshot_buckets": distinct_buckets,
                                        "duplicate_interval_rows": max(
                                            0,
                                            valid_rows - distinct_buckets,
                                        ),
                                        "invalid_bucket_rows": invalid_rows,
                                        "unaligned_bucket_rows": unaligned_rows,
                                        "first_bucket_start_utc": (
                                            first_bucket_time.isoformat()
                                            if first_bucket_time is not None else None
                                        ),
                                        "last_bucket_start_utc": (
                                            last_bucket_time.isoformat()
                                            if last_bucket_time is not None else None
                                        ),
                                        "expected_buckets_between_first_and_last": expected_buckets,
                                        "unobserved_snapshot_intervals": unobserved_intervals,
                                        "interval_coverage_rate": coverage_rate,
                                        "first_observed_time_utc": first_observed_time.isoformat(),
                                        "last_observed_time_utc": last_observed_time.isoformat(),
                                        "seconds_since_last_observation": round(
                                            (generated_at_ms - last_observed_ms) / 1000,
                                            3,
                                        ),
                                    }
                                )

            if include_quote_continuity:
                observed_symbols_by_dataset: dict[str, set[tuple[str, str]]] = {}
                for item in quote_snapshot_continuity:
                    dataset = str(item["dataset"])
                    exchange_id = item["exchange_id"]
                    symbol = item["symbol"]
                    coverage_valid_rows = item["valid_bucket_rows"]
                    coverage_unaligned_rows = item["unaligned_bucket_rows"]
                    alignment_supported = item["bucket_alignment_supported"]
                    if (
                        isinstance(exchange_id, str)
                        and isinstance(symbol, str)
                        and isinstance(coverage_valid_rows, int)
                        and isinstance(coverage_unaligned_rows, int)
                        and alignment_supported is True
                        and coverage_valid_rows > coverage_unaligned_rows
                    ):
                        observed_symbols_by_dataset.setdefault(dataset, set()).add(
                            (exchange_id, symbol)
                        )

                quote_dataset_names = {
                    str(item["dataset"]) for item in quote_snapshot_continuity
                }
                quote_dataset_names.update(
                    "spot_quote_snapshot_" + selected_timeframe
                    for selected_timeframe in quote_universe_by_timeframe
                )
                for dataset in sorted(quote_dataset_names):
                    selected_timeframe = dataset.removeprefix("spot_quote_snapshot_")
                    expected = quote_universe_by_timeframe.get(selected_timeframe, set())
                    observed = observed_symbols_by_dataset.get(dataset, set())
                    covered = expected & observed
                    missing = sorted(expected - observed)
                    inventory_ages: list[float] = []
                    if (
                        quote_universe_source == "latest_active_market_tickers"
                        and quote_universe_ticker_times
                    ):
                        inventory_ages = [
                            round((generated_at_ms - observed_at_ms) / 1000, 3)
                            for observed_at_ms in quote_universe_ticker_times
                        ]
                    quote_snapshot_universe_coverage.append(
                        {
                            "dataset": dataset,
                            "timeframe": selected_timeframe,
                            "universe_source": quote_universe_source,
                            "expected_instruments": len(expected),
                            "instruments_with_aligned_bucket_observations": len(covered),
                            "instruments_without_aligned_bucket_observations": len(missing),
                            "instrument_coverage_rate": (
                                round(len(covered) / len(expected), 6)
                                if expected else None
                            ),
                            "symbols_without_aligned_quote_buckets": [
                                {"exchange_id": exchange_id, "symbol": symbol}
                                for exchange_id, symbol in missing
                            ],
                            "oldest_universe_ticker_age_seconds": (
                                max(inventory_ages) if inventory_ages else None
                            ),
                            "newest_universe_ticker_age_seconds": (
                                min(inventory_ages) if inventory_ages else None
                            ),
                        }
                    )

            if include_quote_batch_cadence:
                quote_snapshot_batch_cadence = _quote_snapshot_batch_cadence_report(
                    connection,
                    quote_dataset_names,
                    quote_universe_by_timeframe,
                    quote_universe_source,
                )

            # The candle inventory query can take long enough for the live collector to
            # write newer quote rows while this read-only report is running. Re-anchor
            # all ages and the report timestamp after the reads to avoid reporting those
            # newly committed observations as future-dated.
            generated_at = datetime.now(UTC)
            generated_at_ms = int(generated_at.timestamp() * 1000)
            for item in quote_snapshot_continuity:
                last_observed_at = datetime.fromisoformat(
                    str(item["last_observed_time_utc"])
                )
                item["seconds_since_last_observation"] = round(
                    (generated_at_ms - int(last_observed_at.timestamp() * 1000)) / 1000,
                    3,
                )
            if quote_snapshot_universe_coverage and quote_universe_ticker_times:
                inventory_ages = [
                    round((generated_at_ms - observed_at_ms) / 1000, 3)
                    for observed_at_ms in quote_universe_ticker_times
                ]
                for item in quote_snapshot_universe_coverage:
                    if item["universe_source"] == "latest_active_market_tickers":
                        item["oldest_universe_ticker_age_seconds"] = max(inventory_ages)
                        item["newest_universe_ticker_age_seconds"] = min(inventory_ages)

            training_window_scope: dict[str, object] | None = None
            if include_training_window_scope:
                assert training_scope_start_ms is not None
                assert training_scope_end_ms is not None
                assert training_scope_timeframe_ms is not None
                assert training_scope_horizon_ms is not None
                history_start = datetime.fromtimestamp(
                    training_scope_start_ms / 1000,
                    tz=UTC,
                )
                statuses = Counter(
                    str(item["scope_status"]) for item in training_scope_markets
                )
                training_window_scope = {
                    "read_only": True,
                    "scope_kind": "archive_backed_candidate_universe",
                    "timeframe": timeframe,
                    "quote_asset_filter": normalized_training_quote_asset,
                    "history_candle_limit": training_history_candle_limit,
                    "requested_history_start_utc": history_start.isoformat(),
                    "requested_history_end_utc": datetime.fromtimestamp(
                        training_scope_end_ms / 1000,
                        tz=UTC,
                    ).isoformat(),
                    "minimum_feature_history_candles": training_minimum_feature_history,
                    "maximum_feature_lookback_candles": training_maximum_feature_lookback,
                    "maximum_outcome_horizon": training_maximum_horizon,
                    "maximum_outcome_horizon_milliseconds": training_scope_horizon_ms,
                    "candidate_market_count": len(training_scope_markets),
                    "markets_with_candidate_review_envelopes": (
                        statuses.get("candidate_review_envelope", 0)
                    ),
                    "markets_with_feature_history_but_short_maximum_horizon_span": (
                        statuses.get("maximum_horizon_span_not_available", 0)
                    ),
                    "markets_with_insufficient_history": (
                        statuses.get("insufficient_completed_candles", 0)
                    ),
                    "markets": training_scope_markets,
                    "scope_note": (
                        "This is a conservative archive-backed candidate scope, not the exact "
                        "live-discovered or rotating training batch. It includes Binance crypto "
                        "Spot candle series matching the quote-asset suffix and the requested "
                        "timeframe. The per-market review envelope spans the first through last "
                        "completed stored candles in the rolling history window. This is a "
                        "superset of possible feature lookbacks and complete forward outcomes "
                        "that can be built from those candles; it is not a list of exact sampled "
                        "windows and does not imply the data-quality validator accepts every "
                        "window. The maximum horizon is metadata; incomplete trailing outcomes "
                        "are omitted by training. No corporate-action coverage is asserted, and "
                        "no catalogue rows are created or changed."
                    ),
                }

            return {
                "report_version": (
                    4 if include_quote_batch_cadence
                    else 3 if include_training_window_scope
                    else 2 if include_quote_continuity
                    else 1
                ),
                "database": str(database_path),
                "generated_at_utc": generated_at.isoformat(),
                "timeframe_filter": timeframe,
                "market_symbol_timeframe_groups": len(instruments),
                "total_stored_candles": total_candles,
                "timeframes": sorted({str(row["timeframe"]) for row in rows}),
                "coverage_note": (
                    "Counts and first/last timestamps only; this report does not "
                    "assert uninterrupted cadence or infer missing candles."
                ),
                "markets": instruments,
                "training_window_scope_included": include_training_window_scope,
                "training_window_scope": training_window_scope,
                "observations_included": include_observations,
                "market_observation_groups": (
                    len(observation_groups) if include_observations else None
                ),
                "total_stored_observations": (
                    total_observations if include_observations else None
                ),
                "observation_datasets": sorted(set(observation_datasets)),
                "observation_coverage_note": (
                    "Counts and first/last timestamps only; this report does not "
                    "validate per-bucket completeness or infer missing observations."
                    if include_observations
                    else "Observation aggregation was not requested; pass "
                    "--include-observations to inspect stored observation history."
                ),
                "observations": observation_groups,
                "quote_snapshot_continuity_included": include_quote_continuity,
                "quote_snapshot_series": (
                    len(quote_snapshot_continuity) if include_quote_continuity else None
                ),
                "quote_snapshot_continuity": quote_snapshot_continuity,
                "quote_snapshot_continuity_note": (
                    "Distinct snapshot bucket starts are compared only between the "
                    "first and last observed buckets. Unobserved intervals mean no "
                    "valid quote row was stored for that interval; they may reflect "
                    "capture interruption, invalid/duplicate data or no valid two-sided "
                    "quote. This does not prove missing trades or an exchange outage, "
                    "and leading/trailing intervals outside the observed span are excluded."
                    if include_quote_continuity
                    else "Quote snapshot continuity was not requested; pass "
                    "--include-quote-continuity for a read-only per-symbol bucket audit."
                ),
                "quote_snapshot_universe_coverage": (
                    quote_snapshot_universe_coverage if include_quote_continuity else None
                ),
                "quote_snapshot_universe_coverage_note": (
                    "Expected instruments come from the latest locally recorded active "
                    "Binance crypto Spot ticker row per symbol when market_tickers exists; "
                    "otherwise the report falls back to historical Binance crypto Spot "
                    "candle series. Ticker age is reported, not interpreted as proof of "
                    "current exchange status. This inventory is a universe-level proxy, "
                    "not the exact rotating training batch. An aligned bucket timestamp "
                    "does not validate bid/ask payload values, feature-cutoff freshness "
                    "or an execution spread. Check the training/model diagnostics for "
                    "selected-signal spread coverage and after-cost evidence."
                    if include_quote_continuity
                    else "Not assessed; quote continuity was not requested."
                ),
                "quote_snapshot_batch_cadence_included": include_quote_batch_cadence,
                "quote_snapshot_batch_cadence": quote_snapshot_batch_cadence,
                "quote_snapshot_batch_cadence_note": (
                    "Read-only per-bucket receive-time batch counts, daily distribution and "
                    "inter-batch gap calculations. Current ticker inventory is a cardinality "
                    "reference only and may differ from the historical universe."
                    if include_quote_batch_cadence
                    else "Not assessed; pass --include-quote-batch-cadence."
                ),
                "quote_snapshot_universe_completeness": (
                    "Universe-level zero-observation coverage is reported separately "
                    "against the local active-ticker inventory or labelled historical "
                    "candle fallback. This does not establish point-in-time spread "
                    "coverage for selected model signals."
                    if include_quote_continuity
                    else "Not assessed; quote continuity was not requested."
                ),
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
