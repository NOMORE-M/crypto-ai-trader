from __future__ import annotations

import csv
import hashlib
import io
import json
import sqlite3
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import pytest

from crypto_trader.binance_public_data import (
    BinancePublicDataError,
    _archive_periods,
    _timestamp_to_milliseconds,
    import_spot_aggtrades,
    import_spot_klines,
    stored_spot_symbols,
)

CANDLE_TABLE_SQL = """
CREATE TABLE market_candles (
    exchange_id TEXT NOT NULL,
    market_type TEXT NOT NULL,
    product_type TEXT NOT NULL,
    symbol TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    open_time_ms INTEGER NOT NULL,
    close_time_ms INTEGER NOT NULL,
    open TEXT NOT NULL,
    high TEXT NOT NULL,
    low TEXT NOT NULL,
    close TEXT NOT NULL,
    base_volume TEXT NOT NULL,
    quote_volume TEXT,
    trade_count INTEGER,
    taker_buy_base_volume TEXT,
    taker_buy_quote_volume TEXT,
    PRIMARY KEY (
        exchange_id, market_type, product_type, symbol, timeframe, open_time_ms
    )
)
"""


OBSERVATION_TABLE_SQL = """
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


def _make_archive(
    filename: str,
    *,
    open_timestamp: int,
    close_timestamp: int,
    close_price: str = "100.5",
) -> bytes:
    row = [
        str(open_timestamp),
        "100",
        "101",
        "99",
        close_price,
        "2",
        str(close_timestamp),
        "200.5",
        "3",
        "1",
        "100",
        "0",
    ]
    csv_buffer = io.StringIO(newline="")
    csv.writer(csv_buffer, lineterminator="\n").writerow(row)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(filename, csv_buffer.getvalue())
    return output.getvalue()


def _make_archive_rows(filename: str, rows: list[list[str]]) -> bytes:
    csv_buffer = io.StringIO(newline="")
    writer = csv.writer(csv_buffer, lineterminator="\n")
    writer.writerows(rows)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(filename, csv_buffer.getvalue())
    return output.getvalue()


def _create_data_directory(tmp_path: Path) -> Path:
    data = tmp_path / "data"
    data.mkdir()
    connection = sqlite3.connect(data / "market_data.sqlite3")
    try:
        connection.execute(CANDLE_TABLE_SQL)
        connection.execute(OBSERVATION_TABLE_SQL)
        connection.commit()
    finally:
        connection.close()
    return data


def _mock_archive_client(
    filename: str,
    archive_bytes: bytes,
    *,
    checksum: str | None = None,
    missing: bool = False,
) -> httpx.Client:
    digest = checksum or hashlib.sha256(archive_bytes).hexdigest()

    checksum_filename = Path(filename).with_suffix(".zip").name

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith(".CHECKSUM"):
            return httpx.Response(
                200,
                text=f"{digest}  {checksum_filename}\n",
                request=request,
            )
        if missing:
            return httpx.Response(404, request=request)
        return httpx.Response(
            200,
            content=archive_bytes,
            headers={"content-length": str(len(archive_bytes))},
            request=request,
        )

    return httpx.Client(transport=httpx.MockTransport(handler))


def _candle_count(data: Path) -> int:
    connection = sqlite3.connect(data / "market_data.sqlite3")
    try:
        return int(connection.execute("SELECT COUNT(*) FROM market_candles").fetchone()[0])
    finally:
        connection.close()


def test_archive_periods_use_monthly_files_for_complete_months() -> None:
    periods = _archive_periods(date(2024, 11, 15), date(2025, 1, 10))

    assert [(item.frequency, item.tag) for item in periods] == [
        *(("daily", f"2024-11-{day:02d}") for day in range(15, 31)),
        ("monthly", "2024-12"),
        *(("daily", f"2025-01-{day:02d}") for day in range(1, 11)),
    ]


def test_timestamp_normalisation_handles_milliseconds_and_microseconds() -> None:
    assert _timestamp_to_milliseconds("1735603200000", "open") == (
        1735603200000,
        "milliseconds",
    )
    assert _timestamp_to_milliseconds("1735689600000000", "open") == (
        1735689600000,
        "microseconds",
    )


def test_import_is_dry_run_by_default_then_idempotently_applies(tmp_path: Path) -> None:
    data = _create_data_directory(tmp_path)
    filename = "BTCUSDT-5m-2024-12.csv"
    open_ms = 1733011200000
    close_ms = open_ms + 299_999
    payload = _make_archive(
        filename,
        open_timestamp=open_ms,
        close_timestamp=close_ms,
    )
    client = _mock_archive_client(filename, payload)

    try:
        dry_run = import_spot_klines(
            data,
            ["BTC/USDT"],
            date(2024, 12, 1),
            date(2024, 12, 31),
            client=client,
        )
        assert dry_run["applied"] is False
        assert dry_run["new_candles"] == 1
        assert dry_run["already_present"] == 0
        assert _candle_count(data) == 0

        applied = import_spot_klines(
            data,
            ["BTC/USDT"],
            date(2024, 12, 1),
            date(2024, 12, 31),
            apply=True,
            backup_verified=True,
            application_stopped=True,
            client=client,
        )
        assert applied["applied"] is True
        assert applied["new_candles"] == 1
        assert _candle_count(data) == 1

        repeated = import_spot_klines(
            data,
            ["BTC/USDT"],
            date(2024, 12, 1),
            date(2024, 12, 31),
            apply=True,
            backup_verified=True,
            application_stopped=True,
            client=client,
        )
        assert repeated["new_candles"] == 0
        assert repeated["already_present"] == 1
        assert _candle_count(data) == 1
    finally:
        client.close()


def test_import_uses_microsecond_timestamps_for_2025_spot_archives(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    filename = "BTCUSDT-5m-2025-01.csv"
    open_us = 1735689600000000
    close_us = open_us + 299_999_999
    payload = _make_archive(
        filename,
        open_timestamp=open_us,
        close_timestamp=close_us,
    )
    client = _mock_archive_client(filename, payload)

    try:
        report = import_spot_klines(
            data,
            ["BTC/USDT"],
            date(2025, 1, 1),
            date(2025, 1, 31),
            apply=True,
            backup_verified=True,
            application_stopped=True,
            client=client,
        )
        assert report["new_candles"] == 1
        connection = sqlite3.connect(data / "market_data.sqlite3")
        try:
            stored = connection.execute(
                "SELECT open_time_ms, close_time_ms FROM market_candles"
            ).fetchone()
        finally:
            connection.close()
        assert stored == (1735689600000, 1735689899999)
    finally:
        client.close()


def test_import_skips_exact_duplicate_kline_rows_and_reports_count(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    filename = "CGPTUSDT-5m-2026-04.csv"
    first_open_us = 1777161600000000

    def row(open_us: int) -> list[str]:
        return [
            str(open_us),
            "100",
            "101",
            "99",
            "100.5",
            "2",
            str(open_us + 299_999_999),
            "200.5",
            "3",
            "1",
            "100",
            "0",
        ]

    first_block = [row(first_open_us + offset * 300_000_000) for offset in range(15)]
    rows = [
        *first_block,
        *first_block,
        *(row(first_open_us + offset * 300_000_000) for offset in range(15, 18)),
    ]
    client = _mock_archive_client(filename, _make_archive_rows(filename, rows))

    try:
        report = import_spot_klines(
            data,
            ["CGPT/USDT"],
            date(2026, 4, 1),
            date(2026, 4, 30),
            client=client,
        )

        assert report["source_candles"] == 18
        assert report["duplicate_rows_skipped"] == 15
        assert report["archives"][0]["duplicate_rows_skipped"] == 15
        assert report["new_candles"] == 18
        assert report["applied"] is False
        assert _candle_count(data) == 0
    finally:
        client.close()


def test_import_rejects_conflicting_duplicate_kline_row(tmp_path: Path) -> None:
    data = _create_data_directory(tmp_path)
    filename = "CGPTUSDT-5m-2026-04.csv"
    first_open_us = 1777161600000000

    def row(open_us: int, close_price: str = "100.5") -> list[str]:
        return [
            str(open_us),
            "100",
            "101",
            "99",
            close_price,
            "2",
            str(open_us + 299_999_999),
            "200.5",
            "3",
            "1",
            "100",
            "0",
        ]

    rows = [
        row(first_open_us),
        row(first_open_us + 300_000_000),
        row(first_open_us, close_price="100.6"),
    ]
    client = _mock_archive_client(filename, _make_archive_rows(filename, rows))

    try:
        with pytest.raises(BinancePublicDataError, match="conflicting duplicate"):
            import_spot_klines(
                data,
                ["CGPT/USDT"],
                date(2026, 4, 1),
                date(2026, 4, 30),
                client=client,
            )
        assert _candle_count(data) == 0
    finally:
        client.close()


def test_import_rejects_out_of_order_unique_kline_timestamp(tmp_path: Path) -> None:
    data = _create_data_directory(tmp_path)
    filename = "CGPTUSDT-5m-2026-04.csv"
    first_open_us = 1777161600000000

    def row(open_us: int) -> list[str]:
        return [
            str(open_us),
            "100",
            "101",
            "99",
            "100.5",
            "2",
            str(open_us + 299_999_999),
            "200.5",
            "3",
            "1",
            "100",
            "0",
        ]

    rows = [
        row(first_open_us),
        row(first_open_us + 600_000_000),
        row(first_open_us + 300_000_000),
    ]
    client = _mock_archive_client(filename, _make_archive_rows(filename, rows))

    try:
        with pytest.raises(BinancePublicDataError, match="unordered candle timestamps"):
            import_spot_klines(
                data,
                ["CGPT/USDT"],
                date(2026, 4, 1),
                date(2026, 4, 30),
                client=client,
            )
        assert _candle_count(data) == 0
    finally:
        client.close()


def test_import_refuses_conflicting_existing_candle_without_overwrite(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    filename = "BTCUSDT-5m-2024-12.csv"
    open_ms = 1733011200000
    payload = _make_archive(
        filename,
        open_timestamp=open_ms,
        close_timestamp=open_ms + 299_999,
    )
    client = _mock_archive_client(filename, payload)

    try:
        import_spot_klines(
            data,
            ["BTC/USDT"],
            date(2024, 12, 1),
            date(2024, 12, 31),
            apply=True,
            backup_verified=True,
            application_stopped=True,
            client=client,
        )
        connection = sqlite3.connect(data / "market_data.sqlite3")
        try:
            connection.execute(
                "UPDATE market_candles SET close = '100.6' WHERE symbol = 'BTC/USDT'"
            )
            connection.commit()
        finally:
            connection.close()

        with pytest.raises(BinancePublicDataError, match="conflicts"):
            import_spot_klines(
                data,
                ["BTC/USDT"],
                date(2024, 12, 1),
                date(2024, 12, 31),
                apply=True,
                backup_verified=True,
                application_stopped=True,
                client=client,
            )
        assert _candle_count(data) == 1
        connection = sqlite3.connect(data / "market_data.sqlite3")
        try:
            close_price = connection.execute(
                "SELECT close FROM market_candles"
            ).fetchone()[0]
        finally:
            connection.close()
        assert close_price == "100.6"
    finally:
        client.close()


def test_import_rejects_checksum_mismatch(tmp_path: Path) -> None:
    data = _create_data_directory(tmp_path)
    filename = "BTCUSDT-5m-2024-12.csv"
    open_ms = 1733011200000
    payload = _make_archive(
        filename,
        open_timestamp=open_ms,
        close_timestamp=open_ms + 299_999,
    )
    client = _mock_archive_client(filename, payload, checksum="0" * 64)

    try:
        with pytest.raises(BinancePublicDataError, match="SHA-256 checksum mismatch"):
            import_spot_klines(
                data,
                ["BTC/USDT"],
                date(2024, 12, 1),
                date(2024, 12, 31),
                client=client,
            )
        assert _candle_count(data) == 0
    finally:
        client.close()


def test_import_reports_missing_archive_without_inventing_candles(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    filename = "BTCUSDT-5m-2024-12.csv"
    payload = _make_archive(
        filename,
        open_timestamp=1733011200000,
        close_timestamp=1733011499999,
    )
    client = _mock_archive_client(filename, payload, missing=True)

    try:
        report = import_spot_klines(
            data,
            ["BTC/USDT"],
            date(2024, 12, 1),
            date(2024, 12, 31),
            client=client,
        )
        assert report["archive_count_unavailable"] == 1
        assert report["source_candles"] == 0
        assert report["new_candles"] == 0
        assert report["archives"][0]["status"] == "unavailable"
        assert _candle_count(data) == 0
    finally:
        client.close()


def test_import_bounds_archive_count_before_network_requests(tmp_path: Path) -> None:
    data = _create_data_directory(tmp_path)
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: pytest.fail("No request should occur beyond the archive bound.")
        )
    )

    try:
        with pytest.raises(BinancePublicDataError, match="max_archives"):
            import_spot_klines(
                data,
                ["BTC/USDT", "ETH/USDT"],
                date(2024, 12, 1),
                date(2024, 12, 31),
                max_archives=1,
                client=client,
            )
    finally:
        client.close()


def test_archive_apply_requires_explicit_safety_preconditions(tmp_path: Path) -> None:
    data = _create_data_directory(tmp_path)

    with pytest.raises(BinancePublicDataError, match="application is stopped"):
        import_spot_klines(
            data,
            ["BTC/USDT"],
            date(2024, 12, 1),
            date(2024, 12, 31),
            apply=True,
        )

    with pytest.raises(BinancePublicDataError, match="verified four-store backup"):
        import_spot_klines(
            data,
            ["BTC/USDT"],
            date(2024, 12, 1),
            date(2024, 12, 31),
            apply=True,
            application_stopped=True,
        )


def test_stored_spot_symbols_uses_union_of_ticker_and_candle_history(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    connection = sqlite3.connect(data / "market_data.sqlite3")
    try:
        connection.execute(
            "INSERT INTO market_candles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "binance", "crypto", "spot", "BTC/USDT", "5m",
                1733011200000, 1733011499999,
                "100", "101", "99", "100.5", "2", "200.5", 3, "1", "100",
            ),
        )
        connection.execute(
            "INSERT INTO market_candles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "binance", "crypto", "spot", "BTC/USDC", "5m",
                1733011200000, 1733011499999,
                "100", "101", "99", "100.5", "2", "200.5", 3, "1", "100",
            ),
        )
        connection.execute(
            """
            CREATE TABLE market_tickers (
                exchange_id TEXT NOT NULL,
                market_type TEXT NOT NULL,
                product_type TEXT NOT NULL,
                symbol TEXT NOT NULL
            )
            """
        )
        connection.executemany(
            "INSERT INTO market_tickers VALUES (?, ?, ?, ?)",
            (
                ("binance", "crypto", "spot", "ETH/USDT"),
                ("binance", "crypto", "spot", "BTC/USDT"),
                ("binance", "crypto", "spot", "SOL/USDC"),
                ("other", "crypto", "spot", "OTHER/USDT"),
                ("binance", "crypto", "future", "BTC/USDT"),
            ),
        )
        connection.commit()
    finally:
        connection.close()

    # The default broad-import inventory is the owner's USDT-only universe.
    assert stored_spot_symbols(data) == ("BTC/USDT", "ETH/USDT")
    assert stored_spot_symbols(data, quote_asset="USDC") == ("BTC/USDC", "SOL/USDC")
    assert stored_spot_symbols(data, quote_asset=None) == (
        "BTC/USDC", "BTC/USDT", "ETH/USDT", "SOL/USDC"
    )


@pytest.mark.parametrize(
    "quote_asset",
    ["", "USDT/USDC", "US DT"],
)
def test_stored_spot_symbols_rejects_invalid_quote_asset(
    tmp_path: Path,
    quote_asset: str,
) -> None:
    data = _create_data_directory(tmp_path)

    with pytest.raises(BinancePublicDataError, match="quote_asset must be an alphanumeric"):
        stored_spot_symbols(data, quote_asset=quote_asset)


def test_stored_spot_symbols_normalises_quote_asset_case(tmp_path: Path) -> None:
    data = _create_data_directory(tmp_path)
    connection = sqlite3.connect(data / "market_data.sqlite3")
    try:
        connection.execute(
            "INSERT INTO market_candles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "binance", "crypto", "spot", "BTC/USDT", "5m",
                1733011200000, 1733011499999,
                "100", "101", "99", "100.5", "2", "200.5", 3, "1", "100",
            ),
        )
        connection.commit()
    finally:
        connection.close()

    assert stored_spot_symbols(data, quote_asset="usdt") == ("BTC/USDT",)


def test_stored_spot_symbols_fails_when_database_has_no_spot_universe(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)

    with pytest.raises(BinancePublicDataError, match="No Binance Spot symbols"):
        stored_spot_symbols(data)


def _make_aggtrade_archive(
    csv_filename: str,
    rows: list[list[str]],
) -> bytes:
    csv_buffer = io.StringIO(newline="")
    writer = csv.writer(csv_buffer, lineterminator="\n")
    writer.writerows(rows)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(csv_filename, csv_buffer.getvalue())
    return output.getvalue()


def _observation_count(data: Path) -> int:
    connection = sqlite3.connect(data / "market_data.sqlite3")
    try:
        return int(
            connection.execute(
                "SELECT COUNT(*) FROM market_observations"
            ).fetchone()[0]
        )
    finally:
        connection.close()


def test_aggtrade_archive_import_builds_complete_five_minute_flow_buckets(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    date_value = date(2024, 12, 31)
    archive_filename = "BTCUSDT-aggTrades-2024-12-31.zip"
    csv_filename = "BTCUSDT-aggTrades-2024-12-31.csv"
    bucket_start_ms = 1735689300000
    archive_rows = [
        [
            "5", "100", "2", "1000", "1001",
            str(bucket_start_ms + 60_000), "true", "true",
        ],
        [
            "6", "101", "1", "1002", "1004",
            str(bucket_start_ms + 120_000), "false", "true",
        ],
    ]
    payload = _make_aggtrade_archive(csv_filename, archive_rows)
    client = _mock_archive_client(archive_filename, payload)

    try:
        dry_run = import_spot_aggtrades(
            data,
            ["BTC/USDT"],
            date_value,
            date_value,
            client=client,
        )
        assert dry_run["applied"] is False
        assert dry_run["source_aggtrade_rows"] == 2
        assert dry_run["observations"] == 288
        assert dry_run["new_observations"] == 288
        assert _observation_count(data) == 0

        applied = import_spot_aggtrades(
            data,
            ["BTC/USDT"],
            date_value,
            date_value,
            apply=True,
            backup_verified=True,
            application_stopped=True,
            client=client,
        )
        assert applied["applied"] is True
        assert applied["new_observations"] == 288
        assert _observation_count(data) == 288

        connection = sqlite3.connect(data / "market_data.sqlite3")
        try:
            row = connection.execute(
                """
                SELECT observed_at_ms, payload_json
                FROM market_observations
                WHERE external_id = ?
                """,
                (f"archive-aggTrades:BTCUSDT:{bucket_start_ms}",),
            ).fetchone()
            empty_row = connection.execute(
                """
                SELECT payload_json FROM market_observations
                WHERE external_id = ?
                """,
                ("archive-aggTrades:BTCUSDT:1735603200000",),
            ).fetchone()
        finally:
            connection.close()

        assert row is not None
        assert row[0] == bucket_start_ms + 299_999
        flow = json.loads(row[1])
        assert flow["bucket_complete"] is True
        assert flow["aggregate_trade_count"] == 2
        assert flow["trade_count"] == 5
        assert flow["buyer_base_volume"] == "1"
        assert flow["seller_base_volume"] == "2"
        assert flow["buyer_quote_volume"] == "101"
        assert flow["seller_quote_volume"] == "200"
        assert flow["last_price"] == "101"
        assert flow["last_aggregate_trade_id"] == 6
        assert flow["last_trade_time_ms"] == bucket_start_ms + 120_000
        assert flow["best_bid"] is None
        assert flow["best_ask"] is None
        assert flow["quote_observed_at_ms"] is None

        assert empty_row is not None
        empty = json.loads(empty_row[0])
        assert empty["bucket_complete"] is True
        assert empty["aggregate_trade_count"] == 0
        assert empty["trade_count"] == 0
        assert empty["buyer_quote_volume"] == "0"
        assert empty["seller_quote_volume"] == "0"

        connection = sqlite3.connect(data / "market_data.sqlite3")
        try:
            metadata_row = connection.execute(
                "SELECT instrument_json FROM market_observations WHERE external_id = ?",
                (f"archive-aggTrades:BTCUSDT:{bucket_start_ms}",),
            ).fetchone()
            assert metadata_row is not None
            instrument_metadata = json.loads(metadata_row[0])
            instrument_metadata["is_active"] = False
            connection.execute(
                "UPDATE market_observations SET instrument_json = ? WHERE external_id = ?",
                (
                    json.dumps(instrument_metadata, separators=(",", ":"), sort_keys=True),
                    f"archive-aggTrades:BTCUSDT:{bucket_start_ms}",
                ),
            )
            connection.commit()
        finally:
            connection.close()

        # The current exchange listing contract may differ from the historical
        # snapshot stored with an observation. Stable identity/payload remain equal.
        connection = sqlite3.connect(data / "market_data.sqlite3")
        try:
            connection.execute(
                "UPDATE market_observations SET instrument_json = ?",
                ('{"historical_filter_snapshot":"old"}',),
            )
            connection.commit()
        finally:
            connection.close()

        repeated = import_spot_aggtrades(
            data,
            ["BTC/USDT"],
            date_value,
            date_value,
            apply=True,
            backup_verified=True,
            application_stopped=True,
            client=client,
        )
        assert repeated["new_observations"] == 0
        assert repeated["already_present"] == 288
        assert _observation_count(data) == 288
    finally:
        client.close()


def test_aggtrade_import_preserves_existing_live_bucket_and_quotes(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    day = date(2024, 12, 31)
    archive_filename = "BTCUSDT-aggTrades-2024-12-31.zip"
    csv_filename = "BTCUSDT-aggTrades-2024-12-31.csv"
    bucket_start_ms = 1735689300000
    bucket_close_ms = bucket_start_ms + 299_999
    payload = _make_aggtrade_archive(
        csv_filename,
        [[
            "5", "100", "2", "1000", "1001",
            str(bucket_start_ms + 60_000), "true", "true",
        ]],
    )
    client = _mock_archive_client(archive_filename, payload)
    live_payload = {
        "bucket_start_ms": bucket_start_ms,
        "timeframe": "5m",
        "bucket_complete": True,
        "buyer_base_volume": "0",
        "seller_base_volume": "2",
        "buyer_quote_volume": "0",
        "seller_quote_volume": "200",
        "aggregate_trade_count": 1,
        "trade_count": 2,
        "last_price": "100",
        "last_aggregate_trade_id": 5,
        "last_trade_time_ms": bucket_start_ms + 60_000,
        "book_update_id": 123,
        "best_bid": "99",
        "best_ask": "101",
        "bid_quantity": "3",
        "ask_quantity": "4",
        "quote_observed_at_ms": bucket_close_ms,
    }
    connection = sqlite3.connect(data / "market_data.sqlite3")
    try:
        connection.execute(
            "INSERT INTO market_observations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "existing-live-observation",
                "binance-spot",
                "spot_microstructure_5m",
                1,
                "binance",
                "BTC/USDT",
                "{}",
                bucket_start_ms + 60_000,
                f"BTCUSDT:{bucket_start_ms}",
                json.dumps(live_payload, separators=(",", ":"), sort_keys=True),
            ),
        )
        connection.commit()
    finally:
        connection.close()

    try:
        dry_run = import_spot_aggtrades(
            data,
            ["BTC/USDT"],
            day,
            day,
            client=client,
        )
        assert dry_run["observations"] == 288
        assert dry_run["new_observations"] == 287
        assert dry_run["already_present"] == 0
        assert dry_run["existing_bucket_rows_skipped"] == 1
        assert _observation_count(data) == 1

        applied = import_spot_aggtrades(
            data,
            ["BTC/USDT"],
            day,
            day,
            apply=True,
            backup_verified=True,
            application_stopped=True,
            client=client,
        )
        assert applied["new_observations"] == 287
        assert applied["existing_bucket_rows_skipped"] == 1
        assert _observation_count(data) == 288

        connection = sqlite3.connect(data / "market_data.sqlite3")
        try:
            row = connection.execute(
                "SELECT observed_at_ms, external_id, payload_json "
                "FROM market_observations WHERE external_id = ?",
                (f"BTCUSDT:{bucket_start_ms}",),
            ).fetchone()
            bucket_row_count = connection.execute(
                """
                SELECT COUNT(*) FROM market_observations
                WHERE source_id = 'binance-spot'
                  AND dataset = 'spot_microstructure_5m'
                  AND exchange_id = 'binance'
                  AND symbol = 'BTC/USDT'
                  AND observed_at_ms BETWEEN ? AND ?
                """,
                (bucket_start_ms, bucket_close_ms),
            ).fetchone()[0]
        finally:
            connection.close()

        assert row is not None
        assert row[0] == bucket_start_ms + 60_000
        assert row[1] == f"BTCUSDT:{bucket_start_ms}"
        assert bucket_row_count == 1
        stored_live_payload = json.loads(row[2])
        assert stored_live_payload["best_bid"] == "99"
        assert stored_live_payload["best_ask"] == "101"
        assert stored_live_payload["quote_observed_at_ms"] == bucket_close_ms
    finally:
        client.close()


def test_aggtrade_import_normalises_2025_microsecond_timestamps(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    archive_filename = "BTCUSDT-aggTrades-2025-01-01.zip"
    csv_filename = "BTCUSDT-aggTrades-2025-01-01.csv"
    bucket_start_ms = 1735689600000
    archive_rows = [
        [
            "50", "10", "0.5", "500", "500",
            str((bucket_start_ms + 30_000) * 1000), "false", "true",
        ],
    ]
    payload = _make_aggtrade_archive(csv_filename, archive_rows)
    client = _mock_archive_client(archive_filename, payload)

    try:
        report = import_spot_aggtrades(
            data,
            ["BTC/USDT"],
            date(2025, 1, 1),
            date(2025, 1, 1),
            apply=True,
            backup_verified=True,
            application_stopped=True,
            client=client,
        )
        assert report["new_observations"] == 288
        connection = sqlite3.connect(data / "market_data.sqlite3")
        try:
            row = connection.execute(
                "SELECT observed_at_ms, payload_json FROM market_observations "
                "WHERE external_id = ?",
                (f"archive-aggTrades:BTCUSDT:{bucket_start_ms}",),
            ).fetchone()
        finally:
            connection.close()
        assert row is not None
        payload = json.loads(row[1])
        assert payload["last_trade_time_ms"] == bucket_start_ms + 30_000
        assert row[0] == bucket_start_ms + 299_999
    finally:
        client.close()


def test_aggtrade_import_refuses_conflicting_observation_without_overwrite(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    day = date(2024, 12, 31)
    archive_filename = "BTCUSDT-aggTrades-2024-12-31.zip"
    csv_filename = "BTCUSDT-aggTrades-2024-12-31.csv"
    bucket_start_ms = 1735689300000
    payload = _make_aggtrade_archive(
        csv_filename,
        [[
            "5", "100", "2", "1000", "1001",
            str(bucket_start_ms + 60_000), "true", "true",
        ]],
    )
    client = _mock_archive_client(archive_filename, payload)

    try:
        import_spot_aggtrades(
            data,
            ["BTC/USDT"],
            day,
            day,
            apply=True,
            backup_verified=True,
            application_stopped=True,
            client=client,
        )
        connection = sqlite3.connect(data / "market_data.sqlite3")
        try:
            connection.execute(
                """
                UPDATE market_observations
                SET payload_json = '{}'
                WHERE external_id = ?
                """,
                (f"archive-aggTrades:BTCUSDT:{bucket_start_ms}",),
            )
            connection.commit()
        finally:
            connection.close()

        with pytest.raises(BinancePublicDataError, match="conflicts"):
            import_spot_aggtrades(
                data,
                ["BTC/USDT"],
                day,
                day,
                apply=True,
                backup_verified=True,
                application_stopped=True,
                client=client,
            )
        assert _observation_count(data) == 288
        connection = sqlite3.connect(data / "market_data.sqlite3")
        try:
            payload_json = connection.execute(
                "SELECT payload_json FROM market_observations WHERE external_id = ?",
                (f"archive-aggTrades:BTCUSDT:{bucket_start_ms}",),
            ).fetchone()[0]
        finally:
            connection.close()
        assert payload_json == "{}"
    finally:
        client.close()


def test_aggtrade_import_rejects_current_or_future_utc_days_before_download(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    current_utc_day = datetime.now(UTC).date()
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: pytest.fail("No incomplete current/future day should be downloaded.")
        )
    )
    try:
        with pytest.raises(BinancePublicDataError, match="before the current UTC date"):
            import_spot_aggtrades(
                data,
                ["BTC/USDT"],
                current_utc_day,
                current_utc_day,
                client=client,
            )
        future_day = date.max
        with pytest.raises(BinancePublicDataError, match="before the current UTC date"):
            import_spot_aggtrades(
                data,
                ["BTC/USDT"],
                future_day,
                future_day,
                client=client,
            )
    finally:
        client.close()


def test_aggtrade_import_requires_apply_preconditions_and_bounds_daily_archives(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    with pytest.raises(BinancePublicDataError, match="application is stopped"):
        import_spot_aggtrades(
            data,
            ["BTC/USDT"],
            date(2024, 12, 31),
            date(2024, 12, 31),
            apply=True,
        )

    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: pytest.fail("No request should occur above the archive bound.")
        )
    )
    try:
        with pytest.raises(BinancePublicDataError, match="max_archives"):
            import_spot_aggtrades(
                data,
                ["BTC/USDT", "ETH/USDT"],
                date(2024, 12, 31),
                date(2025, 1, 1),
                max_archives=3,
                client=client,
            )
    finally:
        client.close()


def test_aggtrade_import_bounds_extreme_date_range_before_day_allocation(
    tmp_path: Path,
) -> None:
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: pytest.fail("No request should occur above the archive bound.")
        )
    )
    try:
        with pytest.raises(BinancePublicDataError, match="max_archives"):
            import_spot_aggtrades(
                tmp_path,
                ["BTC/USDT"],
                date.min,
                date(2020, 1, 1),
                max_archives=24,
                client=client,
            )
    finally:
        client.close()


def test_aggtrade_import_rejects_current_or_future_utc_day(
    tmp_path: Path,
) -> None:
    current_utc_day = datetime.now(UTC).date()

    with pytest.raises(BinancePublicDataError, match="completed UTC-day archives"):
        import_spot_aggtrades(
            tmp_path,
            ["BTC/USDT"],
            current_utc_day,
            current_utc_day,
        )

    with pytest.raises(BinancePublicDataError, match="completed UTC-day archives"):
        import_spot_aggtrades(
            tmp_path,
            ["BTC/USDT"],
            current_utc_day,
            date.max,
        )


def test_aggtrade_import_reports_missing_archive_without_complete_buckets(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)
    archive_filename = "BTCUSDT-aggTrades-2024-12-31.zip"
    payload = _make_aggtrade_archive(
        "BTCUSDT-aggTrades-2024-12-31.csv",
        [],
    )
    client = _mock_archive_client(archive_filename, payload, missing=True)

    try:
        report = import_spot_aggtrades(
            data,
            ["BTC/USDT"],
            date(2024, 12, 31),
            date(2024, 12, 31),
            client=client,
        )
        assert report["archive_count_unavailable"] == 1
        assert report["observations"] == 0
        assert report["new_observations"] == 0
        assert _observation_count(data) == 0
    finally:
        client.close()
