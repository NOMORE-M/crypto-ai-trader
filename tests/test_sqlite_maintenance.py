"""Tests for the offline SQLite maintenance and backup utility."""

import importlib.util
import json
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

import crypto_trader.sqlite_maintenance as sqlite_maintenance_module
from crypto_trader.sqlite_maintenance import main as legacy_main
from crypto_trader.sqlite_maintenance import (
    _REQUIRED_INDEXES,
    _REQUIRED_TABLES,
    DATABASE_FILES,
    SQLiteMaintenanceError,
    audit_market_query_plans,
    audit_sqlite_schema,
    backup_stores,
    market_data_coverage,
    verify_stores,
)


def _load_sqlite_maintenance_cli():
    cli_path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "maintenance"
        / "sqlite_maintenance.py"
    )
    spec = importlib.util.spec_from_file_location("_sqlite_maintenance_cli", cli_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load SQLite maintenance CLI from {cli_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_sqlite_cli = _load_sqlite_maintenance_cli()
_build_parser = _sqlite_cli._build_parser
main = _sqlite_cli.main


def test_legacy_main_api_delegates_to_canonical_cli() -> None:
    assert callable(legacy_main)



def test_legacy_main_api_retains_cli_help() -> None:
    with pytest.raises(SystemExit) as exc_info:
        legacy_main(["--help"])
    assert exc_info.value.code == 0


def _create_store_set(directory: Path) -> None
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


def _create_market_data_store(path: Path) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE market_candles (
                exchange_id TEXT NOT NULL,
                market_type TEXT NOT NULL,
                product_type TEXT NOT NULL,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                open_time_ms INTEGER NOT NULL,
                close_time_ms INTEGER NOT NULL,
                PRIMARY KEY (
                    exchange_id, market_type, product_type, symbol, timeframe, open_time_ms
                )
            );
            CREATE TABLE market_inactive_intervals (
                exchange_id TEXT NOT NULL,
                market_type TEXT NOT NULL,
                product_type TEXT NOT NULL,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                start_time_ms INTEGER NOT NULL,
                end_time_ms INTEGER NOT NULL
            );
            """
        )
        connection.executemany(
            "INSERT INTO market_candles VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                (
                    "binance", "crypto", "spot", "BTC/USDT", "5m",
                    1_700_000_000_000, 1_700_000_299_999,
                ),
                (
                    "binance", "crypto", "spot", "BTC/USDT", "5m",
                    1_700_000_300_000, 1_700_000_599_999,
                ),
                (
                    "binance", "crypto", "spot", "ETH/USDT", "1h",
                    1_700_000_000_000, 1_700_003_599_999,
                ),
            ),
        )
        connection.execute(
            "INSERT INTO market_inactive_intervals VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                "binance", "crypto", "spot", "BTC/USDT", "5m",
                1_700_000_600_000, 1_700_000_899_999,
            ),
        )
        connection.commit()
    finally:
        connection.close()


def test_market_data_coverage_reports_all_symbols_and_timeframes_read_only(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    database = data / "market_data.sqlite3"
    _create_market_data_store(database)

    report = market_data_coverage(data)

    assert report["report_version"] == 1
    assert report["market_symbol_timeframe_groups"] == 2
    assert report["total_stored_candles"] == 3
    assert report["timeframes"] == ["1h", "5m"]
    markets = report["markets"]
    assert isinstance(markets, list)
    btc = next(item for item in markets if item["symbol"] == "BTC/USDT")
    assert btc["timeframe"] == "5m"
    assert btc["stored_candles"] == 2
    assert btc["verified_inactive_interval_count"] == 1
    assert "T" in btc["first_open_time_utc"]
    assert "T" in btc["last_close_time_utc"]
    assert "does not assert uninterrupted cadence" in report["coverage_note"]

    # Opening the same database in read-only mode after the report succeeds.
    uri = f"file:{database.resolve().as_posix()}?mode=ro"
    readonly = sqlite3.connect(uri, uri=True)
    try:
        assert readonly.execute("SELECT COUNT(*) FROM market_candles").fetchone()[0] == 3
    finally:
        readonly.close()


def test_market_data_coverage_can_filter_one_timeframe(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    _create_market_data_store(data / "market_data.sqlite3")

    report = market_data_coverage(data, timeframe="5m")

    assert report["timeframe_filter"] == "5m"
    assert report["market_symbol_timeframe_groups"] == 1
    assert report["total_stored_candles"] == 2
    assert [item["symbol"] for item in report["markets"]] == ["BTC/USDT"]


def test_market_data_coverage_reports_read_only_training_window_scope(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    database = data / "market_data.sqlite3"
    _create_market_data_store(database)

    interval_ms = 5 * 60 * 1000
    as_of_ms = int(datetime.now(UTC).timestamp() * 1000)
    first_open_ms = as_of_ms - (310 * interval_ms)
    connection = sqlite3.connect(database)
    try:
        for symbol in ("BTC/USDT", "BTC/USDC"):
            connection.executemany(
                "INSERT INTO market_candles VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    (
                        "binance",
                        "crypto",
                        "spot",
                        symbol,
                        "5m",
                        first_open_ms + index * interval_ms,
                        first_open_ms + (index + 1) * interval_ms - 1,
                    )
                    for index in range(310)
                ),
            )
        connection.commit()
    finally:
        connection.close()

    before = (database.stat().st_size, database.stat().st_mtime_ns, database.read_bytes())

    report = market_data_coverage(
        data,
        timeframe="5m",
        include_training_window_scope=True,
        training_history_candle_limit=400,
        training_quote_asset="USDT",
        training_minimum_feature_history=21,
        training_maximum_feature_lookback=480,
        training_maximum_horizon="24h",
    )

    scope = report["training_window_scope"]
    assert report["training_window_scope_included"] is True
    assert report["report_version"] == 3
    assert isinstance(scope, dict)
    assert scope["read_only"] is True
    assert scope["scope_kind"] == "archive_backed_candidate_universe"
    assert scope["timeframe"] == "5m"
    assert scope["quote_asset_filter"] == "USDT"
    assert scope["history_candle_limit"] == 400
    assert scope["minimum_feature_history_candles"] == 21
    assert scope["maximum_feature_lookback_candles"] == 480
    assert scope["maximum_outcome_horizon"] == "24h"
    requested_history_start = datetime.fromisoformat(
        str(scope["requested_history_start_utc"])
    )
    requested_history_end = datetime.fromisoformat(
        str(scope["requested_history_end_utc"])
    )
    assert (
        requested_history_end - requested_history_start
    ).total_seconds() == 400 * 5 * 60
    assert scope["candidate_market_count"] == 1
    assert scope["markets_with_candidate_review_envelopes"] == 1
    assert scope["markets_with_insufficient_history"] == 0

    market = scope["markets"][0]
    assert market["symbol"] == "BTC/USDT"
    assert market["quote_asset"] == "USDT"
    assert market["training_window_completed_candle_count"] == 310
    assert market["scope_status"] == "candidate_review_envelope"
    assert market["candidate_source_review_start_utc"] == datetime.fromtimestamp(
        first_open_ms / 1000,
        tz=UTC,
    ).isoformat()
    assert market["candidate_source_review_end_utc"] == datetime.fromtimestamp(
        as_of_ms / 1000 - 0.001,
        tz=UTC,
    ).isoformat()
    assert "not the exact live-discovered" in str(scope["scope_note"])
    assert "No corporate-action coverage is asserted" in str(scope["scope_note"])

    after = (database.stat().st_size, database.stat().st_mtime_ns, database.read_bytes())
    assert after == before


def test_market_data_coverage_training_scope_requires_fixed_timeframe(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    _create_market_data_store(data / "market_data.sqlite3")

    with pytest.raises(SQLiteMaintenanceError, match="requires an exact --timeframe"):
        market_data_coverage(data, include_training_window_scope=True)

    with pytest.raises(SQLiteMaintenanceError, match="fixed candle timeframe"):
        market_data_coverage(
            data,
            timeframe="1M",
            include_training_window_scope=True,
        )


def test_market_data_coverage_can_include_observation_datasets_read_only(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    database = data / "market_data.sqlite3"
    _create_market_data_store(database)
    connection = sqlite3.connect(database)
    try:
        connection.execute(
            """
            CREATE TABLE market_observations (
                observation_id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                dataset TEXT NOT NULL,
                schema_version INTEGER NOT NULL,
                exchange_id TEXT,
                symbol TEXT,
                instrument_json TEXT,
                observed_at_ms INTEGER NOT NULL,
                external_id TEXT,
                payload_json TEXT NOT NULL
            )
            """
        )
        connection.executemany(
            "INSERT INTO market_observations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                (
                    "id-1", "binance-spot", "spot_microstructure_5m", 1,
                    "binance", "BTC/USDT", None, 1_700_000_000_000,
                    "BTCUSDT:1700000000000", "{}",
                ),
                (
                    "id-2", "binance-spot", "spot_microstructure_5m", 1,
                    "binance", "BTC/USDT", None, 1_700_000_300_000,
                    "BTCUSDT:1700000300000", "{}",
                ),
                (
                    "id-3", "binance-spot", "spot_depth_5m", 1,
                    "binance", "ETH/USDT", None, 1_700_000_000_000,
                    "ETHUSDT:1700000000000", "{}",
                ),
            ),
        )
        connection.commit()
    finally:
        connection.close()

    report = market_data_coverage(data, include_observations=True)

    assert report["observations_included"] is True
    assert report["market_observation_groups"] == 2
    assert report["total_stored_observations"] == 3
    assert report["observation_datasets"] == [
        "spot_depth_5m",
        "spot_microstructure_5m",
    ]
    observations = report["observations"]
    assert isinstance(observations, list)
    btc = next(item for item in observations if item["symbol"] == "BTC/USDT")
    assert btc["dataset"] == "spot_microstructure_5m"
    assert btc["stored_observations"] == 2
    assert btc["distinct_external_ids"] == 2
    assert "T" in btc["first_observed_time_utc"]
    assert "T" in btc["last_observed_time_utc"]
    assert "does not validate per-bucket completeness" in (
        report["observation_coverage_note"]
    )

    readonly = sqlite3.connect(f"file:{database.resolve().as_posix()}?mode=ro", uri=True)
    try:
        assert readonly.execute(
            "SELECT COUNT(*) FROM market_observations"
        ).fetchone()[0] == 3
    finally:
        readonly.close()


def test_market_data_coverage_reports_quote_snapshot_interval_continuity_read_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    database = data / "market_data.sqlite3"
    _create_market_data_store(database)
    bucket_ms = (1_700_000_000_000 // 300_000) * 300_000
    connection = sqlite3.connect(database)
    try:
        connection.execute(
            """
            CREATE TABLE market_observations (
                observation_id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                dataset TEXT NOT NULL,
                schema_version INTEGER NOT NULL,
                exchange_id TEXT,
                symbol TEXT,
                instrument_json TEXT,
                observed_at_ms INTEGER NOT NULL,
                external_id TEXT,
                payload_json TEXT NOT NULL
            )
            """
        )
        observations = (
            ("quote-1", bucket_ms, bucket_ms + 297_000),
            ("quote-2", bucket_ms + 300_000, bucket_ms + 597_000),
            ("quote-2-duplicate", bucket_ms + 300_000, bucket_ms + 598_000),
            ("quote-4", bucket_ms + 900_000, bucket_ms + 1_197_000),
        )
        rows = [
            (
                identifier,
                "binance-spot",
                "spot_quote_snapshot_5m",
                1,
                "binance",
                "BTC/USDT",
                None,
                observed_at_ms,
                f"BTCUSDT:5m:{selected_bucket}:{observed_at_ms}",
                json.dumps({
                    "bucket_start_ms": selected_bucket,
                    "timeframe": "5m",
                    "quote_observed_at_ms": observed_at_ms,
                    "best_bid": "99",
                    "best_ask": "101",
                    "bid_quantity": "2",
                    "ask_quantity": "3",
                }),
            )
            for identifier, selected_bucket, observed_at_ms in observations
        ]
        rows.append((
            "quote-invalid",
            "binance-spot",
            "spot_quote_snapshot_5m",
            1,
            "binance",
            "BTC/USDT",
            None,
            bucket_ms + 1_497_000,
            f"BTCUSDT:5m:invalid:{bucket_ms + 1_497_000}",
            json.dumps({"timeframe": "5m", "best_bid": "99"}),
        ))
        connection.executemany(
            "INSERT INTO market_observations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
        connection.commit()
    finally:
        connection.close()

    last_observed_ms = bucket_ms + 1_497_000
    report_started_at = datetime.fromtimestamp((last_observed_ms + 1_000) / 1000, tz=UTC)
    report_finished_at = datetime.fromtimestamp((last_observed_ms + 10_000) / 1000, tz=UTC)
    report_times = iter((report_started_at, report_finished_at))

    class SequencedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            value = next(report_times)
            return value if tz is None else value.astimezone(tz)

    monkeypatch.setattr(sqlite_maintenance_module, "datetime", SequencedDateTime)
    report = market_data_coverage(data, include_quote_continuity=True)

    assert report["observations_included"] is True
    assert report["quote_snapshot_continuity_included"] is True
    assert report["quote_snapshot_series"] == 1
    continuity = report["quote_snapshot_continuity"]
    assert isinstance(continuity, list)
    btc = continuity[0]
    assert btc["symbol"] == "BTC/USDT"
    assert btc["timeframe"] == "5m"
    assert btc["stored_observations"] == 5
    assert btc["valid_bucket_rows"] == 4
    assert btc["distinct_snapshot_buckets"] == 3
    assert btc["duplicate_interval_rows"] == 1
    assert btc["invalid_bucket_rows"] == 1
    assert btc["unaligned_bucket_rows"] == 0
    assert btc["expected_buckets_between_first_and_last"] == 4
    assert btc["unobserved_snapshot_intervals"] == 1
    assert btc["interval_coverage_rate"] == 0.75
    assert btc["seconds_since_last_observation"] == 10.0
    assert report["generated_at_utc"] == report_finished_at.isoformat()
    assert "does not prove missing trades" in report["quote_snapshot_continuity_note"]

    universe = report["quote_snapshot_universe_coverage"]
    assert isinstance(universe, list)
    five_minute = next(item for item in universe if item["timeframe"] == "5m")
    hourly = next(item for item in universe if item["timeframe"] == "1h")
    assert five_minute["universe_source"] == "historical_spot_candle_inventory_fallback"
    assert five_minute["expected_instruments"] == 1
    assert five_minute["instruments_with_aligned_bucket_observations"] == 1
    assert btc["bucket_alignment_supported"] is True
    assert five_minute["instrument_coverage_rate"] == 1.0
    assert hourly["expected_instruments"] == 1
    assert hourly["instruments_with_aligned_bucket_observations"] == 0
    assert hourly["symbols_without_aligned_quote_buckets"] == [
        {"exchange_id": "binance", "symbol": "ETH/USDT"}
    ]

    readonly = sqlite3.connect(f"file:{database.resolve().as_posix()}?mode=ro", uri=True)
    try:
        assert readonly.execute(
            "SELECT COUNT(*) FROM market_observations"
        ).fetchone()[0] == 5
    finally:
        readonly.close()



def test_market_data_coverage_reports_quote_batch_cadence_read_only(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    database = data / "market_data.sqlite3"
    _create_market_data_store(database)
    bucket_ms = (1_700_000_000_000 // 300_000) * 300_000
    observations = [
        ("batch-0-btc", "BTC/USDT", bucket_ms, bucket_ms + 1_000),
        ("batch-0-eth", "ETH/USDT", bucket_ms, bucket_ms + 1_000),
        ("batch-0-bnb", "BNB/USDT", bucket_ms, bucket_ms + 1_000),
        ("batch-1-btc", "BTC/USDT", bucket_ms + 300_000, bucket_ms + 301_000),
        ("batch-1-btc-duplicate", "BTC/USDT", bucket_ms + 300_000, bucket_ms + 301_001),
        ("batch-1-eth", "ETH/USDT", bucket_ms + 300_000, bucket_ms + 301_000),
        ("batch-4-eth", "ETH/USDT", bucket_ms + 1_200_000, bucket_ms + 1_201_000),
        ("batch-4-bnb", "BNB/USDT", bucket_ms + 1_200_000, bucket_ms + 1_201_000),
    ]
    connection = sqlite3.connect(database)
    try:
        connection.execute(
            """
            CREATE TABLE market_observations (
                observation_id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                dataset TEXT NOT NULL,
                schema_version INTEGER NOT NULL,
                exchange_id TEXT,
                symbol TEXT,
                instrument_json TEXT,
                observed_at_ms INTEGER NOT NULL,
                external_id TEXT,
                payload_json TEXT NOT NULL
            )
            """
        )
        rows = [
            (
                identifier,
                "binance-spot",
                "spot_quote_snapshot_5m",
                1,
                "binance",
                symbol,
                None,
                received_ms,
                f"{symbol}:{bucket}:{received_ms}",
                json.dumps({"bucket_start_ms": bucket, "timeframe": "5m"}),
            )
            for identifier, symbol, bucket, received_ms in observations
        ]
        rows.append((
            "invalid-bucket",
            "binance-spot",
            "spot_quote_snapshot_5m",
            1,
            "binance",
            "BTC/USDT",
            None,
            bucket_ms + 1_501_000,
            "invalid-bucket",
            json.dumps({"timeframe": "5m"}),
        ))
        rows.append((
            "fractional-bucket",
            "binance-spot",
            "spot_quote_snapshot_5m",
            1,
            "binance",
            "BTC/USDT",
            None,
            bucket_ms + 301_002,
            "fractional-bucket",
            json.dumps({"bucket_start_ms": bucket_ms + 300_000.5, "timeframe": "5m"}),
        ))
        rows.append((
            "invalid-only-series",
            "legacy-source",
            "spot_quote_snapshot_5m",
            2,
            "binance",
            "XRP/USDT",
            None,
            bucket_ms + 1_601_000,
            "invalid-only-series",
            json.dumps({"timeframe": "5m"}),
        ))
        connection.executemany(
            "INSERT INTO market_observations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
        connection.commit()
    finally:
        connection.close()

    before = (database.stat().st_size, database.stat().st_mtime_ns, database.read_bytes())
    report = market_data_coverage(
        data,
        timeframe="5m",
        include_quote_batch_cadence=True,
    )
    after = (database.stat().st_size, database.stat().st_mtime_ns, database.read_bytes())

    assert before == after
    assert report["quote_snapshot_batch_cadence_included"] is True
    assert report["quote_snapshot_continuity_included"] is True
    assert report["observations_included"] is True
    assert report["report_version"] == 4
    cadence = report["quote_snapshot_batch_cadence"]
    assert isinstance(cadence, dict)
    assert cadence["read_only"] is True
    assert cadence["total_batches"] == 3
    assert cadence["total_invalid_bucket_observation_rows"] == 3
    assert report["quote_snapshot_continuity_included"] is True
    btc_continuity = next(
        item for item in report["quote_snapshot_continuity"]
        if item["source_id"] == "binance-spot" and item["symbol"] == "BTC/USDT"
    )
    assert btc_continuity["invalid_bucket_rows"] == 2
    assert btc_continuity["valid_bucket_rows"] == 3
    series = cadence["series"]
    assert isinstance(series, list) and len(series) == 2
    invalid_only = next(item for item in series if item["source_id"] == "legacy-source")
    assert invalid_only["batch_count"] == 0
    assert invalid_only["invalid_bucket_observation_rows"] == 1
    assert invalid_only["batches"] == []
    five_minute = next(item for item in series if item["source_id"] == "binance-spot")
    assert five_minute["invalid_bucket_observation_rows"] == 2
    assert five_minute["batch_count"] == 3
    assert five_minute["aligned_batch_count"] == 3
    assert five_minute["expected_bucket_slots_between_aligned_endpoints"] == 5
    assert five_minute["missing_bucket_slots_between_aligned_endpoints"] == 2
    assert five_minute["gap_interval_count"] == 1
    assert five_minute["longest_gap_minutes"] == 15.0
    assert five_minute["observation_row_count_summary"]["minimum"] == 2
    assert five_minute["observation_row_count_summary"]["median"] == 3
    assert five_minute["observation_row_count_summary"]["maximum"] == 3
    assert five_minute["distinct_instrument_count_distribution"] == {"2": 2, "3": 1}
    batches = five_minute["batches"]
    assert [item["observation_rows"] for item in batches] == [3, 3, 2]
    assert [item["distinct_instruments"] for item in batches] == [3, 2, 2]
    assert [item["duplicate_instrument_rows"] for item in batches] == [0, 1, 0]
    assert [item["missing_instrument_identity_rows"] for item in batches] == [0, 0, 0]
    assert all(item["distinct_receive_timestamps"] in {1, 2} for item in batches)
    daily = five_minute["daily_batches"]
    assert len(daily) == 1
    day = next(iter(daily.values()))
    assert day["batch_count"] == 3
    assert day["total_observation_rows"] == 8
    assert day["observation_row_count_distribution"] == {"2": 1, "3": 2}


def test_quote_universe_coverage_uses_latest_active_tickers_and_valid_buckets(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    database = data / "market_data.sqlite3"
    _create_market_data_store(database)
    now_ms = int(datetime.now(UTC).timestamp() * 1000)
    bucket_ms = (now_ms // 300_000) * 300_000
    connection = sqlite3.connect(database)
    try:
        connection.execute(
            """
            CREATE TABLE market_tickers (
                exchange_id TEXT NOT NULL,
                symbol TEXT NOT NULL,
                base_asset TEXT NOT NULL,
                quote_asset TEXT NOT NULL,
                market_type TEXT NOT NULL,
                product_type TEXT NOT NULL,
                supports_long INTEGER NOT NULL,
                supports_short INTEGER NOT NULL,
                is_active INTEGER NOT NULL,
                observed_at_ms INTEGER NOT NULL,
                last_price TEXT NOT NULL,
                bid_price TEXT,
                ask_price TEXT,
                base_volume_24h TEXT,
                quote_volume_24h TEXT,
                PRIMARY KEY (
                    exchange_id, market_type, product_type, symbol, observed_at_ms
                )
            )
            """
        )
        ticker_rows = [
            ("BTC/USDT", "BTC", "USDT", 1, now_ms - 1_000),
            ("ETH/USDT", "ETH", "USDT", 1, now_ms - 5_000),
            ("DOGE/USDT", "DOGE", "USDT", 1, now_ms - 10_000),
            ("DOGE/USDT", "DOGE", "USDT", 0, now_ms - 2_000),
        ]
        connection.executemany(
            "INSERT INTO market_tickers VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    "binance", symbol, base, quote, "crypto", "spot",
                    1, 0, active, observed_at_ms, "1", "0.99", "1.01", "100", "100",
                )
                for symbol, base, quote, active, observed_at_ms in ticker_rows
            ],
        )
        connection.execute(
            """
            CREATE TABLE market_observations (
                observation_id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                dataset TEXT NOT NULL,
                schema_version INTEGER NOT NULL,
                exchange_id TEXT,
                symbol TEXT,
                instrument_json TEXT,
                observed_at_ms INTEGER NOT NULL,
                external_id TEXT,
                payload_json TEXT NOT NULL
            )
            """
        )
        observation_rows = [
            (
                "btc-quote", "binance-spot", "spot_quote_snapshot_5m", 1,
                "binance", "BTC/USDT", None, bucket_ms + 299_000,
                f"BTCUSDT:5m:{bucket_ms}",
                json.dumps({
                    "bucket_start_ms": bucket_ms,
                    "timeframe": "5m",
                    "best_bid": "99",
                    "best_ask": "101",
                }),
            ),
            (
                "eth-invalid", "binance-spot", "spot_quote_snapshot_5m", 1,
                "binance", "ETH/USDT", None, bucket_ms + 299_000,
                "ETHUSDT:5m:invalid",
                json.dumps({"timeframe": "5m", "best_bid": "99"}),
            ),
        ]
        connection.executemany(
            "INSERT INTO market_observations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            observation_rows,
        )
        connection.commit()
    finally:
        connection.close()

    report = market_data_coverage(
        data,
        timeframe="5m",
        include_quote_continuity=True,
    )

    universe = report["quote_snapshot_universe_coverage"]
    assert isinstance(universe, list)
    assert len(universe) == 1
    five_minute = universe[0]
    assert five_minute["universe_source"] == "latest_active_market_tickers"
    assert five_minute["expected_instruments"] == 2
    assert five_minute["instruments_with_aligned_bucket_observations"] == 1
    assert five_minute["instruments_without_aligned_bucket_observations"] == 1
    assert five_minute["instrument_coverage_rate"] == 0.5
    assert five_minute["symbols_without_aligned_quote_buckets"] == [
        {"exchange_id": "binance", "symbol": "ETH/USDT"}
    ]
    assert 0 <= five_minute["newest_universe_ticker_age_seconds"] <= 10
    assert 0 <= five_minute["oldest_universe_ticker_age_seconds"] <= 10

    # The newest inactive DOGE ticker is excluded from the expected universe.
    assert all(
        item["symbol"] != "DOGE/USDT"
        for item in five_minute["symbols_without_aligned_quote_buckets"]
    )

    readonly = sqlite3.connect(f"file:{database.resolve().as_posix()}?mode=ro", uri=True)
    try:
        assert readonly.execute("SELECT COUNT(*) FROM market_tickers").fetchone()[0] == 4
        assert readonly.execute("SELECT COUNT(*) FROM market_observations").fetchone()[0] == 2
    finally:
        readonly.close()


def test_market_data_coverage_handles_absent_observation_table(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    _create_market_data_store(data / "market_data.sqlite3")

    report = market_data_coverage(data, include_quote_continuity=True)

    assert report["observations_included"] is True
    assert report["market_observation_groups"] == 0
    assert report["total_stored_observations"] == 0
    assert report["observations"] == []
    assert report["quote_snapshot_continuity_included"] is True
    assert report["quote_snapshot_series"] == 0
    assert report["quote_snapshot_continuity"] == []
    universe = report["quote_snapshot_universe_coverage"]
    assert isinstance(universe, list)
    five_minute = next(item for item in universe if item["timeframe"] == "5m")
    assert five_minute["expected_instruments"] == 1
    assert five_minute["instruments_with_aligned_bucket_observations"] == 0
    assert five_minute["instrument_coverage_rate"] == 0.0
    assert five_minute["symbols_without_aligned_quote_buckets"] == [
        {"exchange_id": "binance", "symbol": "BTC/USDT"}
    ]
    assert "historical Binance crypto Spot candle series" in (
        report["quote_snapshot_universe_coverage_note"]
    )


def test_coverage_cli_observation_aggregation_is_opt_in() -> None:
    parser = _build_parser()
    default = parser.parse_args(["coverage", "--data-dir", "data"])
    enabled = parser.parse_args(
        ["coverage", "--data-dir", "data", "--include-observations"]
    )
    quote_enabled = parser.parse_args(
        ["coverage", "--data-dir", "data", "--include-quote-continuity"]
    )
    batch_cadence = parser.parse_args(
        ["coverage", "--data-dir", "data", "--include-quote-batch-cadence"]
    )
    training_scope = parser.parse_args(
        [
            "coverage",
            "--data-dir",
            "/mnt/archive/crypto-ai-trader/data",
            "--timeframe",
            "5m",
            "--include-training-window-scope",
        ]
    )

    assert default.include_observations is False
    assert default.include_quote_continuity is False
    assert default.include_quote_batch_cadence is False
    assert enabled.include_observations is True
    assert enabled.include_quote_continuity is False
    assert quote_enabled.include_quote_continuity is True
    assert batch_cadence.include_quote_batch_cadence is True
    assert training_scope.include_training_window_scope is True
    assert training_scope.training_history_candle_limit == 60_000
    assert training_scope.training_quote_asset == "USDT"
    assert training_scope.training_minimum_feature_history == 21
    assert training_scope.training_maximum_feature_lookback == 480
    assert training_scope.training_maximum_horizon == "24h"


def test_market_data_coverage_rejects_missing_database_or_table(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    with pytest.raises(SQLiteMaintenanceError, match="database is missing"):
        market_data_coverage(data)

    database = data / "market_data.sqlite3"
    connection = sqlite3.connect(database)
    connection.execute("CREATE TABLE unrelated (value TEXT)")
    connection.close()

    with pytest.raises(SQLiteMaintenanceError, match="no market_candles table"):
        market_data_coverage(data)


def test_binance_archive_import_cli_defaults_to_dry_run() -> None:
    parser = _build_parser()
    arguments = parser.parse_args(
        [
            "import-binance-spot-klines",
            "--data-dir",
            "data",
            "--symbol",
            "BTC/USDT",
            "--symbol",
            "ETH/USDT",
            "--start-date",
            "2024-12-01",
            "--end-date",
            "2024-12-31",
        ]
    )

    assert arguments.command == "import-binance-spot-klines"
    assert arguments.symbol == ["BTC/USDT", "ETH/USDT"]
    assert arguments.apply is False
    assert arguments.all_stored_spot_symbols is False
    assert arguments.backup_dir is None
    assert arguments.max_archives == 24
    assert arguments.max_archive_mb == 50


def test_binance_archive_import_cli_requires_explicit_apply_and_backup_path() -> None:
    parser = _build_parser()
    arguments = parser.parse_args(
        [
            "import-binance-spot-klines",
            "--symbol",
            "BTC/USDT",
            "--start-date",
            "2024-12-01",
            "--end-date",
            "2024-12-31",
            "--apply",
            "--confirm-application-stopped",
            "--backup-dir",
            "/mnt/backup/verified",
        ]
    )

    assert arguments.apply is True
    assert arguments.backup_dir == Path("/mnt/backup/verified")


def test_binance_archive_import_cli_accepts_all_persisted_spot_symbols() -> None:
    arguments = _build_parser().parse_args(
        [
            "import-binance-spot-klines",
            "--all-stored-spot-symbols",
            "--start-date",
            "2024-12-01",
            "--end-date",
            "2024-12-31",
        ]
    )

    assert arguments.all_stored_spot_symbols is True
    assert arguments.stored_quote_asset == "USDT"
    assert arguments.apply is False


def test_archive_import_cli_quote_asset_defaults_and_overrides_are_explicit() -> None:
    parser = _build_parser()
    common = [
        "--all-stored-spot-symbols",
        "--start-date",
        "2024-12-01",
        "--end-date",
        "2024-12-02",
    ]

    kline_default = parser.parse_args(["import-binance-spot-klines", *common])
    kline_usdc = parser.parse_args([
        "import-binance-spot-klines", *common, "--stored-quote-asset", "USDC"
    ])
    kline_all = parser.parse_args([
        "import-binance-spot-klines", *common, "--stored-quote-asset", "*"
    ])
    aggtrade_default = parser.parse_args([
        "import-binance-spot-aggtrades", *common
    ])
    aggtrade_usdc = parser.parse_args([
        "import-binance-spot-aggtrades", *common, "--stored-quote-asset", "USDC"
    ])

    assert kline_default.stored_quote_asset == "USDT"
    assert kline_usdc.stored_quote_asset == "USDC"
    assert kline_all.stored_quote_asset == "*"
    assert aggtrade_default.stored_quote_asset == "USDT"
    assert aggtrade_usdc.stored_quote_asset == "USDC"


def test_binance_archive_apply_requires_stopped_application_acknowledgement(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    result = main(
        [
            "import-binance-spot-klines",
            "--data-dir",
            str(tmp_path / "data"),
            "--symbol",
            "BTC/USDT",
            "--start-date",
            "2024-12-01",
            "--end-date",
            "2024-12-31",
            "--apply",
            "--backup-dir",
            str(tmp_path / "not-a-backup"),
        ]
    )

    assert result == 1
    assert "--confirm-application-stopped is required with --apply" in (
        capsys.readouterr().err
    )


def test_binance_archive_apply_fails_closed_without_verified_backup(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    result = main(
        [
            "import-binance-spot-klines",
            "--data-dir",
            str(tmp_path / "data"),
            "--symbol",
            "BTC/USDT",
            "--start-date",
            "2024-12-01",
            "--end-date",
            "2024-12-31",
            "--apply",
            "--confirm-application-stopped",
        ]
    )

    assert result == 1
    assert "--backup-dir is required with --apply" in capsys.readouterr().err


def test_aggtrade_archive_cli_defaults_to_dry_run_and_broad_symbols() -> None:
    arguments = _build_parser().parse_args(
        [
            "import-binance-spot-aggtrades",
            "--all-stored-spot-symbols",
            "--start-date",
            "2024-12-01",
            "--end-date",
            "2024-12-02",
        ]
    )

    assert arguments.command == "import-binance-spot-aggtrades"
    assert arguments.all_stored_spot_symbols is True
    assert arguments.stored_quote_asset == "USDT"
    assert arguments.apply is False
    assert arguments.backup_dir is None
    assert arguments.max_archives == 24
    assert arguments.max_archive_mb == 256
    assert arguments.max_uncompressed_gb == 2


def test_aggtrade_archive_cli_fails_closed_without_stopped_app_confirmation(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    result = main(
        [
            "import-binance-spot-aggtrades",
            "--data-dir",
            str(tmp_path / "data"),
            "--symbol",
            "BTC/USDT",
            "--start-date",
            "2024-12-31",
            "--end-date",
            "2024-12-31",
            "--apply",
            "--backup-dir",
            str(tmp_path / "backup"),
        ]
    )

    assert result == 1
    assert "--confirm-application-stopped is required with --apply" in (
        capsys.readouterr().err
    )


def _create_schema_audit_stores(directory: Path) -> None:
    directory.mkdir(parents=True)
    for filename in DATABASE_FILES:
        connection = sqlite3.connect(directory / filename)
        try:
            table_columns: dict[str, set[str]] = {
                table: set() for table in _REQUIRED_TABLES[filename]
            }
            for _, table, columns, _ in _REQUIRED_INDEXES[filename]:
                table_columns.setdefault(table, set()).update(
                    name for name, _ in columns
                )
            primary_keys = {
                "market_tickers": (
                    "exchange_id", "market_type", "product_type", "symbol", "observed_at_ms"
                ),
                "market_candles": (
                    "exchange_id",
                    "market_type",
                    "product_type",
                    "symbol",
                    "timeframe",
                    "open_time_ms",
                ),
            }
            if filename == "market_data.sqlite3":
                table_columns["market_observations"].add("instrument_json")
                table_columns["market_candles"].update(
                    {"market_type", "product_type"}
                )
            for table, columns in table_columns.items():
                if not columns:
                    columns.add("audit_placeholder")
                definitions = ", ".join(
                    f'"{column}" TEXT' for column in sorted(columns)
                )
                primary_key = primary_keys.get(table)
                if primary_key is not None:
                    definitions += ", PRIMARY KEY (" + ", ".join(
                        f'"{column}"' for column in primary_key
                    ) + ")"
                connection.execute(
                    f'CREATE TABLE "{table}" ({definitions})'
                )
            for name, table, columns, partial in _REQUIRED_INDEXES[filename]:
                ordered_columns = ", ".join(
                    f'"{column}"' + (" DESC" if descending else "")
                    for column, descending in columns
                )
                where_clause = (
                    " WHERE instrument_json IS NULL"
                    if partial else ""
                )
                connection.execute(
                    f'CREATE INDEX "{name}" ON "{table}" '
                    f'({ordered_columns}){where_clause}'
                )
            connection.commit()
        finally:
            connection.close()


def test_schema_audit_checks_four_stores_read_only(tmp_path: Path) -> None:
    data = tmp_path / "data"
    _create_schema_audit_stores(data)
    before = {
        path.name: (path.stat().st_size, path.stat().st_mtime_ns, path.read_bytes())
        for path in data.glob("*.sqlite3")
    }

    report = audit_sqlite_schema(data)

    assert report["report_version"] == 1
    assert report["status"] == "ok"
    assert report["read_only"] is True
    assert report["stores_checked"] == 4
    assert report["required_tables_missing"] == 0
    assert report["indexes_checked"] == 14
    assert report["indexes_missing_or_mismatched"] == 0
    after = {
        path.name: (path.stat().st_size, path.stat().st_mtime_ns, path.read_bytes())
        for path in data.glob("*.sqlite3")
    }
    assert after == before


def test_schema_audit_reports_missing_or_mismatched_indexes(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    _create_schema_audit_stores(data)
    connection = sqlite3.connect(data / "market_data.sqlite3")
    try:
        connection.execute("DROP INDEX idx_observations_instrument_time")
        connection.execute(
            "CREATE INDEX idx_observations_instrument_time "
            "ON market_observations (symbol, exchange_id, observed_at_ms)"
        )
        connection.commit()
    finally:
        connection.close()

    report = audit_sqlite_schema(data)
    market_store = next(
        item for item in report["stores"]
        if item["database"] == "market_data.sqlite3"
    )
    instrument_index = next(
        item for item in market_store["indexes"]
        if item["name"] == "idx_observations_instrument_time"
    )

    assert report["status"] == "needs_attention"
    assert report["indexes_missing_or_mismatched"] == 1
    assert instrument_index["status"] == "mismatch"
    assert instrument_index["actual_columns"][0]["name"] == "symbol"


def test_schema_audit_detects_wrong_partial_index_predicate(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    _create_schema_audit_stores(data)
    connection = sqlite3.connect(data / "market_data.sqlite3")
    try:
        connection.execute("DROP INDEX idx_observations_global_time")
        connection.execute(
            "CREATE INDEX idx_observations_global_time "
            "ON market_observations (observed_at_ms) "
            "WHERE instrument_json IS NOT NULL"
        )
        connection.commit()
    finally:
        connection.close()

    report = audit_sqlite_schema(data)
    market_store = next(
        item for item in report["stores"]
        if item["database"] == "market_data.sqlite3"
    )
    global_index = next(
        item for item in market_store["indexes"]
        if item["name"] == "idx_observations_global_time"
    )

    assert report["status"] == "needs_attention"
    assert global_index["status"] == "mismatch"
    assert global_index["actual_where_clause"] == "instrument_json is not null"


def test_schema_audit_detects_unexpected_unique_index(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    _create_schema_audit_stores(data)
    connection = sqlite3.connect(data / "market_data.sqlite3")
    try:
        connection.execute("DROP INDEX idx_tickers_latest")
        connection.execute(
            "CREATE UNIQUE INDEX idx_tickers_latest "
            "ON market_tickers (exchange_id, symbol, observed_at_ms DESC)"
        )
        connection.commit()
    finally:
        connection.close()

    report = audit_sqlite_schema(data)
    market_store = next(
        item for item in report["stores"]
        if item["database"] == "market_data.sqlite3"
    )
    ticker_index = next(
        item for item in market_store["indexes"]
        if item["name"] == "idx_tickers_latest"
    )

    assert report["status"] == "needs_attention"
    assert ticker_index["status"] == "mismatch"
    assert ticker_index["actual_unique"] is True


def test_schema_audit_detects_non_binary_index_collation(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    _create_schema_audit_stores(data)
    connection = sqlite3.connect(data / "market_data.sqlite3")
    try:
        connection.execute("DROP INDEX idx_observations_dataset_time")
        connection.execute(
            "CREATE INDEX idx_observations_dataset_time "
            "ON market_observations (dataset COLLATE NOCASE, observed_at_ms)"
        )
        connection.commit()
    finally:
        connection.close()

    report = audit_sqlite_schema(data)
    market_store = next(
        item for item in report["stores"]
        if item["database"] == "market_data.sqlite3"
    )
    dataset_index = next(
        item for item in market_store["indexes"]
        if item["name"] == "idx_observations_dataset_time"
    )

    assert report["status"] == "needs_attention"
    assert dataset_index["status"] == "mismatch"
    assert dataset_index["actual_columns"][0]["collation"] == "NOCASE"


def test_schema_audit_cli_returns_nonzero_for_missing_tables(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    data = tmp_path / "data"
    _create_store_set(data)

    result = main(["audit-schema", "--data-dir", str(data)])

    assert result == 1
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "needs_attention"
    assert report["required_tables_missing"] > 0


def test_schema_audit_requires_existing_data_directory(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"

    with pytest.raises(SQLiteMaintenanceError, match="does not exist"):
        audit_sqlite_schema(missing)

    assert not missing.exists()


def test_market_query_plan_audit_is_read_only_and_reports_primary_keys(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    _create_schema_audit_stores(data)
    before = {
        path.name: (path.stat().st_size, path.stat().st_mtime_ns, path.read_bytes())
        for path in data.glob("*.sqlite3")
    }

    report = audit_market_query_plans(data)

    assert report["report_version"] == 1
    assert report["read_only"] is True
    plans = report["query_plans"]
    assert set(plans) == {"latest_ticker", "candle_range"}
    assert plans["latest_ticker"]["table"] == "market_tickers"
    assert plans["candle_range"]["table"] == "market_candles"
    assert plans["latest_ticker"]["primary_key_columns"] == [
        "exchange_id", "market_type", "product_type", "symbol", "observed_at_ms"
    ]
    latest_ticker_plan = " ".join(plans["latest_ticker"]["plan_details"])
    assert "SEARCH market_tickers" in latest_ticker_plan
    for predicate in ("exchange_id=?", "market_type=?", "product_type=?", "symbol=?"):
        assert predicate in latest_ticker_plan
    assert "TEMP B-TREE" not in latest_ticker_plan
    assert plans["candle_range"]["primary_key_columns"] == [
        "exchange_id", "market_type", "product_type",
        "symbol", "timeframe", "open_time_ms"
    ]
    assert plans["latest_ticker"]["plan_details"]
    assert plans["candle_range"]["plan_details"]
    after = {
        path.name: (path.stat().st_size, path.stat().st_mtime_ns, path.read_bytes())
        for path in data.glob("*.sqlite3")
    }
    assert after == before


def test_market_query_plan_audit_cli_emits_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    data = tmp_path / "data"
    _create_schema_audit_stores(data)

    result = main(["audit-query-plans", "--data-dir", str(data)])

    assert result == 0
    report = json.loads(capsys.readouterr().out)
    assert report["read_only"] is True
    assert set(report["query_plans"]) == {"latest_ticker", "candle_range"}


def test_market_query_plan_audit_requires_existing_directory(
    tmp_path: Path,
) -> None:
    with pytest.raises(SQLiteMaintenanceError, match="does not exist"):
        audit_market_query_plans(tmp_path / "missing")
