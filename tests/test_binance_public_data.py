from __future__ import annotations

import csv
import hashlib
import io
import sqlite3
import zipfile
from datetime import date
from pathlib import Path

import httpx
import pytest

from crypto_trader.binance_public_data import (
    BinancePublicDataError,
    _archive_periods,
    _timestamp_to_milliseconds,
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


def _create_data_directory(tmp_path: Path) -> Path:
    data = tmp_path / "data"
    data.mkdir()
    connection = sqlite3.connect(data / "market_data.sqlite3")
    try:
        connection.execute(CANDLE_TABLE_SQL)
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
                ("other", "crypto", "spot", "OTHER/USDT"),
                ("binance", "crypto", "future", "BTC/USDT"),
            ),
        )
        connection.commit()
    finally:
        connection.close()

    assert stored_spot_symbols(data) == ("BTC/USDT", "ETH/USDT")


def test_stored_spot_symbols_fails_when_database_has_no_spot_universe(
    tmp_path: Path,
) -> None:
    data = _create_data_directory(tmp_path)

    with pytest.raises(BinancePublicDataError, match="No Binance Spot symbols"):
        stored_spot_symbols(data)
