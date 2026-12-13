from __future__ import annotations

import csv
import hashlib
import io
import sqlite3
import zipfile
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Sequence
from urllib.parse import quote

import httpx

from crypto_trader.foundation import Instrument
from crypto_trader.market_intelligence import Candle

BINANCE_PUBLIC_DATA_BASE_URL = "https://data.binance.vision"
SPOT_KLINE_INTERVAL = "5m"
SPOT_KLINE_INTERVAL_MS = 5 * 60 * 1000
SPOT_MICROSECOND_TIMESTAMP_START = date(2025, 1, 1)
DEFAULT_MAX_ARCHIVES_PER_RUN = 24
DEFAULT_MAX_ARCHIVE_BYTES = 50 * 1024 * 1024


class BinancePublicDataError(ValueError):
    """Raised when a Binance public archive cannot be safely validated/imported."""


@dataclass(frozen=True, slots=True)
class ArchivePeriod:
    """One daily or monthly archive period."""

    frequency: str
    start_date: date
    end_date: date

    @property
    def tag(self) -> str:
        if self.frequency == "monthly":
            return self.start_date.strftime("%Y-%m")
        return self.start_date.isoformat()


def _archive_periods(start_date: date, end_date: date) -> tuple[ArchivePeriod, ...]:
    if start_date > end_date:
        raise BinancePublicDataError("start_date must be on or before end_date.")

    periods: list[ArchivePeriod] = []
    current = start_date
    while current <= end_date:
        month_start = current.replace(day=1)
        next_month = (
            date(current.year + 1, 1, 1)
            if current.month == 12
            else date(current.year, current.month + 1, 1)
        )
        month_end = next_month - timedelta(days=1)
        if current == month_start and end_date >= month_end:
            periods.append(ArchivePeriod("monthly", month_start, month_end))
            current = next_month
        else:
            periods.append(ArchivePeriod("daily", current, current))
            current += timedelta(days=1)
    return tuple(periods)


def _normalise_symbol(symbol: str) -> tuple[str, Instrument]:
    selected = symbol.strip().upper()
    parts = selected.split("/")
    if len(parts) != 2:
        raise BinancePublicDataError(
            f"Invalid Spot symbol {symbol!r}; expected BASE/QUOTE, for example BTC/USDT."
        )
    base_asset, quote_asset = (part.strip() for part in parts)
    if (
        not base_asset
        or not quote_asset
        or not base_asset.isalnum()
        or not quote_asset.isalnum()
    ):
        raise BinancePublicDataError(f"Invalid Spot symbol {symbol!r}.")
    instrument = Instrument(
        exchange_id="binance",
        symbol=f"{base_asset}/{quote_asset}",
        base_asset=base_asset,
        quote_asset=quote_asset,
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
        is_active=True,
    )
    return f"{base_asset}{quote_asset}", instrument


def stored_spot_symbols(data_directory: Path) -> tuple[str, ...]:
    """Return the union of symbols ever stored in the local Binance Spot tables."""
    database_path = data_directory.expanduser().resolve() / "market_data.sqlite3"
    if not database_path.is_file():
        raise BinancePublicDataError(
            f"Market-data database does not exist: {database_path}"
        )
    uri = f"file:{quote(database_path.as_posix(), safe='/:')}?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=30.0)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA query_only = ON")
            tables = {
                str(row["name"])
                for row in connection.execute(
                    "SELECT name FROM sqlite_schema WHERE type='table'"
                )
            }
            if "market_candles" not in tables:
                raise BinancePublicDataError(
                    "Market-data database does not contain a market_candles table."
                )
            sources = ["market_candles"]
            if "market_tickers" in tables:
                ticker_columns = {
                    str(row["name"])
                    for row in connection.execute("PRAGMA table_info(market_tickers)")
                }
                if not {"exchange_id", "market_type", "product_type", "symbol"} <= ticker_columns:
                    raise BinancePublicDataError(
                        "Market ticker table is missing instrument identity columns."
                    )
                sources.append("market_tickers")

            symbols: set[str] = set()
            for table_name in sources:
                rows = connection.execute(
                    f"SELECT DISTINCT symbol FROM {table_name} "
                    "WHERE exchange_id = ? AND market_type = ? AND product_type = ? "
                    "ORDER BY symbol",
                    ("binance", "crypto", "spot"),
                ).fetchall()
                for row in rows:
                    _, instrument = _normalise_symbol(str(row["symbol"]))
                    symbols.add(instrument.symbol)
            if not symbols:
                raise BinancePublicDataError(
                    "No Binance Spot symbols were found in the local ticker/candle tables."
                )
            return tuple(sorted(symbols))
        finally:
            connection.close()
    except BinancePublicDataError:
        raise
    except (OSError, sqlite3.Error) as exc:
        raise BinancePublicDataError(
            "Could not read stored Binance Spot symbol identities in read-only mode."
        ) from exc


def _timestamp_to_milliseconds(value: str, field: str) -> tuple[int, str]:
    try:
        raw = int(value)
    except (TypeError, ValueError) as exc:
        raise BinancePublicDataError(f"Archive {field} is not an integer timestamp.") from exc

    if raw >= 100_000_000_000_000:
        return raw // 1000, "microseconds"
    if raw >= 1_000_000_000_000:
        return raw, "milliseconds"
    raise BinancePublicDataError(f"Archive {field} timestamp is out of range.")


def _datetime_to_milliseconds(value: datetime) -> int:
    """Convert an aware UTC datetime to epoch milliseconds without float rounding."""
    utc_value = value.astimezone(UTC)
    delta = utc_value - datetime(1970, 1, 1, tzinfo=UTC)
    return delta.days * 86_400_000 + delta.seconds * 1000 + delta.microseconds // 1000


def _timestamp_datetime(timestamp_ms: int, field: str) -> datetime:
    try:
        return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=timestamp_ms)
    except (OverflowError, ValueError) as exc:
        raise BinancePublicDataError(f"Archive {field} timestamp is out of range.") from exc


def _decimal(value: str, field: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise BinancePublicDataError(f"Archive {field} is not a decimal value.") from exc
    if not parsed.is_finite():
        raise BinancePublicDataError(f"Archive {field} must be finite.")
    return parsed


def _archive_url(native_symbol: str, period: ArchivePeriod) -> tuple[str, str]:
    symbol_path = quote(native_symbol, safe="")
    frequency_path = "monthly" if period.frequency == "monthly" else "daily"
    filename = f"{native_symbol}-{SPOT_KLINE_INTERVAL}-{period.tag}.zip"
    path = (
        f"data/spot/{frequency_path}/klines/{symbol_path}/"
        f"{SPOT_KLINE_INTERVAL}/{quote(filename, safe='-._')}"
    )
    return f"{BINANCE_PUBLIC_DATA_BASE_URL}/{path}", filename


def _download_archive(
    client: httpx.Client,
    url: str,
    filename: str,
    *,
    max_archive_bytes: int,
) -> bytes | None:
    try:
        with client.stream("GET", url) as response:
            if response.status_code == 404:
                return None
            response.raise_for_status()
            declared_length = response.headers.get("content-length")
            if declared_length is not None:
                try:
                    content_length = int(declared_length)
                except ValueError as exc:
                    raise BinancePublicDataError(
                        f"Archive {filename} has an invalid Content-Length header."
                    ) from exc
                if content_length > max_archive_bytes:
                    raise BinancePublicDataError(
                        f"Archive {filename} exceeds the {max_archive_bytes}-byte download limit."
                    )

            payload = bytearray()
            for chunk in response.iter_bytes():
                payload.extend(chunk)
                if len(payload) > max_archive_bytes:
                    raise BinancePublicDataError(
                        f"Archive {filename} exceeds the {max_archive_bytes}-byte download limit."
                    )
            return bytes(payload)
    except httpx.HTTPError as exc:
        raise BinancePublicDataError(f"Could not download Binance archive {filename}.") from exc


def _verify_checksum(
    client: httpx.Client,
    checksum_url: str,
    filename: str,
    archive_bytes: bytes,
) -> None:
    try:
        response = client.get(checksum_url)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise BinancePublicDataError(
            f"Could not download the checksum for {filename}."
        ) from exc

    fields = response.text.strip().split()
    if not fields or len(fields[0]) != 64:
        raise BinancePublicDataError(f"Checksum file for {filename} is malformed.")
    if len(fields) > 1 and Path(fields[-1].lstrip("*")).name != filename:
        raise BinancePublicDataError(
            f"Checksum file names a different archive than {filename}."
        )
    expected = fields[0].lower()
    actual = hashlib.sha256(archive_bytes).hexdigest()
    if actual != expected:
        raise BinancePublicDataError(f"SHA-256 checksum mismatch for {filename}.")


def _parse_archive(
    archive_bytes: bytes,
    *,
    filename: str,
    native_symbol: str,
    instrument: Instrument,
    period: ArchivePeriod,
    max_uncompressed_bytes: int,
) -> tuple[Candle, ...]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
    except (OSError, zipfile.BadZipFile) as exc:
        raise BinancePublicDataError(f"Archive {filename} is not a valid ZIP file.") from exc

    with archive:
        members = [item for item in archive.infolist() if not item.is_dir()]
        expected_csv = f"{native_symbol}-{SPOT_KLINE_INTERVAL}-{period.tag}.csv"
        if len(members) != 1 or Path(members[0].filename).name != expected_csv:
            raise BinancePublicDataError(
                f"Archive {filename} must contain only {expected_csv}."
            )
        member = members[0]
        if member.file_size > max_uncompressed_bytes:
            raise BinancePublicDataError(
                f"Archive {filename} expands beyond the {max_uncompressed_bytes}-byte limit."
            )
        # Reading the single CSV member to EOF below performs zipfile's CRC
        # validation without a second decompression pass over the archive.
        expected_unit = (
            "microseconds"
            if period.start_date >= SPOT_MICROSECOND_TIMESTAMP_START
            else "milliseconds"
        )
        epoch = datetime(1970, 1, 1, tzinfo=UTC)
        period_start = datetime(
            period.start_date.year, period.start_date.month, period.start_date.day, tzinfo=UTC
        )
        period_end_exclusive = datetime(
            period.end_date.year, period.end_date.month, period.end_date.day, tzinfo=UTC
        ) + timedelta(days=1)

        candles: list[Candle] = []
        previous_open_ms: int | None = None
        try:
            with archive.open(member) as binary_source:
                with io.TextIOWrapper(binary_source, encoding="utf-8", newline="") as text_source:
                    reader = csv.reader(text_source)
                    for row_number, row in enumerate(reader, start=1):
                        if not row:
                            continue
                        if len(row) != 12:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} has {len(row)} columns; "
                                "expected 12."
                            )

                        open_ms, open_unit = _timestamp_to_milliseconds(
                            row[0], "kline open time"
                        )
                        close_ms, close_unit = _timestamp_to_milliseconds(
                            row[6], "kline close time"
                        )
                        if open_unit != close_unit or open_unit != expected_unit:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} uses an "
                                "unexpected timestamp unit."
                            )
                        if open_ms % SPOT_KLINE_INTERVAL_MS != 0:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} is not "
                                "aligned to a 5m boundary."
                            )
                        if close_ms != open_ms + SPOT_KLINE_INTERVAL_MS - 1:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} has an "
                                "invalid 5m close timestamp."
                            )
                        if previous_open_ms is not None and open_ms <= previous_open_ms:
                            raise BinancePublicDataError(
                                f"Archive {filename} contains duplicate or "
                                "unordered candle timestamps."
                            )
                        previous_open_ms = open_ms

                        open_time = _timestamp_datetime(open_ms, "kline open")
                        if not period_start <= open_time < period_end_exclusive:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} falls "
                                "outside its declared period."
                            )

                        try:
                            trade_count = int(row[8])
                        except ValueError as exc:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} has an invalid trade count."
                            ) from exc

                        candles.append(
                            Candle(
                                instrument=instrument,
                                timeframe=SPOT_KLINE_INTERVAL,
                                open_time=open_time,
                                close_time=_timestamp_datetime(close_ms, "kline close"),
                                open=_decimal(row[1], "open"),
                                high=_decimal(row[2], "high"),
                                low=_decimal(row[3], "low"),
                                close=_decimal(row[4], "close"),
                                base_volume=_decimal(row[5], "base volume"),
                                quote_volume=_decimal(row[7], "quote volume"),
                                trade_count=trade_count,
                                taker_buy_base_volume=_decimal(row[9], "taker buy base volume"),
                                taker_buy_quote_volume=_decimal(row[10], "taker buy quote volume"),
                            )
                        )
        except (OSError, UnicodeError, csv.Error, zipfile.BadZipFile) as exc:
            raise BinancePublicDataError(f"Could not parse archive {filename}.") from exc

    if not candles:
        raise BinancePublicDataError(f"Archive {filename} contains no candle rows.")
    return tuple(candles)


def _candle_database_row(candle: Candle) -> tuple[object, ...]:
    return (
        candle.instrument.exchange_id,
        candle.instrument.market_type,
        candle.instrument.product_type,
        candle.instrument.symbol,
        candle.timeframe,
        _datetime_to_milliseconds(candle.open_time),
        _datetime_to_milliseconds(candle.close_time),
        str(candle.open),
        str(candle.high),
        str(candle.low),
        str(candle.close),
        str(candle.base_volume),
        str(candle.quote_volume) if candle.quote_volume is not None else None,
        candle.trade_count,
        (
            str(candle.taker_buy_base_volume)
            if candle.taker_buy_base_volume is not None
            else None
        ),
        (
            str(candle.taker_buy_quote_volume)
            if candle.taker_buy_quote_volume is not None
            else None
        ),
    )


def _existing_signature(row: sqlite3.Row) -> tuple[object, ...]:
    signature: list[object] = [int(row["close_time_ms"])]
    for field in (
        "open",
        "high",
        "low",
        "close",
        "base_volume",
        "quote_volume",
    ):
        value = row[field]
        signature.append(Decimal(str(value)) if value is not None else None)
    signature.append(int(row["trade_count"]) if row["trade_count"] is not None else None)
    for field in ("taker_buy_base_volume", "taker_buy_quote_volume"):
        value = row[field]
        signature.append(Decimal(str(value)) if value is not None else None)
    return tuple(signature)


def _incoming_signature(candle: Candle) -> tuple[object, ...]:
    return (
        _datetime_to_milliseconds(candle.close_time),
        candle.open,
        candle.high,
        candle.low,
        candle.close,
        candle.base_volume,
        candle.quote_volume,
        candle.trade_count,
        candle.taker_buy_base_volume,
        candle.taker_buy_quote_volume,
    )


def _compare_and_store(
    database_path: Path,
    candles: Sequence[Candle],
    *,
    apply: bool,
) -> tuple[int, int]:
    if not candles:
        return 0, 0
    if not database_path.is_file():
        raise BinancePublicDataError(
            f"Market-data database does not exist: {database_path}"
        )

    first_open_ms = _datetime_to_milliseconds(candles[0].open_time)
    last_open_ms = _datetime_to_milliseconds(candles[-1].open_time)
    instrument = candles[0].instrument
    uri = f"file:{quote(database_path.resolve().as_posix(), safe='/:')}?mode=ro"
    try:
        connection = (
            sqlite3.connect(database_path, timeout=30.0)
            if apply
            else sqlite3.connect(uri, uri=True, timeout=30.0)
        )
        connection.row_factory = sqlite3.Row
        try:
            if apply:
                connection.execute("BEGIN IMMEDIATE")
            else:
                connection.execute("PRAGMA query_only = ON")

            table = connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='market_candles'"
            ).fetchone()
            if table is None:
                raise BinancePublicDataError(
                    "Market-data database does not contain a market_candles table."
                )
            columns = {
                str(row["name"])
                for row in connection.execute("PRAGMA table_info(market_candles)")
            }
            required = {
                "exchange_id",
                "market_type",
                "product_type",
                "symbol",
                "timeframe",
                "open_time_ms",
                "close_time_ms",
                "open",
                "high",
                "low",
                "close",
                "base_volume",
                "quote_volume",
                "trade_count",
                "taker_buy_base_volume",
                "taker_buy_quote_volume",
            }
            if required - columns:
                raise BinancePublicDataError(
                    "Market-data database schema is missing required candle columns."
                )

            existing_rows = connection.execute(
                """
                SELECT open_time_ms, close_time_ms, open, high, low, close, base_volume,
                       quote_volume, trade_count, taker_buy_base_volume, taker_buy_quote_volume
                FROM market_candles
                WHERE exchange_id = ? AND market_type = ? AND product_type = ?
                  AND symbol = ? AND timeframe = ?
                  AND open_time_ms >= ? AND open_time_ms <= ?
                """,
                (
                    instrument.exchange_id,
                    instrument.market_type,
                    instrument.product_type,
                    instrument.symbol,
                    SPOT_KLINE_INTERVAL,
                    first_open_ms,
                    last_open_ms,
                ),
            ).fetchall()
            existing = {
                int(row["open_time_ms"]): _existing_signature(row) for row in existing_rows
            }

            insert_rows: list[tuple[object, ...]] = []
            already_present = 0
            for candle in candles:
                open_ms = _datetime_to_milliseconds(candle.open_time)
                signature = _incoming_signature(candle)
                current = existing.get(open_ms)
                if current is not None:
                    if current != signature:
                        raise BinancePublicDataError(
                            "Archive candle conflicts with an existing database row at "
                            f"{candle.open_time.isoformat()} for {instrument.symbol}."
                        )
                    already_present += 1
                    continue
                insert_rows.append(_candle_database_row(candle))

            if apply and insert_rows:
                connection.executemany(
                    """
                    INSERT INTO market_candles (
                        exchange_id, market_type, product_type, symbol, timeframe,
                        open_time_ms, close_time_ms, open, high, low, close,
                        base_volume, quote_volume, trade_count, taker_buy_base_volume,
                        taker_buy_quote_volume
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    insert_rows,
                )
            if apply:
                connection.commit()
            return len(insert_rows), already_present
        except Exception:
            if apply:
                connection.rollback()
            raise
        finally:
            connection.close()
    except BinancePublicDataError:
        raise
    except (OSError, sqlite3.Error) as exc:
        raise BinancePublicDataError(
            "Could not safely compare or store Binance archive candles."
        ) from exc


def import_spot_klines(
    data_directory: Path,
    symbols: Sequence[str],
    start_date: date,
    end_date: date,
    *,
    apply: bool = False,
    backup_verified: bool = False,
    application_stopped: bool = False,
    max_archives: int = DEFAULT_MAX_ARCHIVES_PER_RUN,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
    client: httpx.Client | None = None,
) -> dict[str, object]:
    """Validate and optionally import bounded Binance Spot 5m kline archives.

    Dry-run is the default. Applying imports uses a per-archive SQLite write
    transaction and refuses to overwrite any non-identical existing candle.
    """
    if apply and not application_stopped:
        raise BinancePublicDataError(
            "Applying archive candles requires explicit confirmation that "
            "the application is stopped."
        )
    if apply and not backup_verified:
        raise BinancePublicDataError(
            "Applying archive candles requires a separately verified four-store backup."
        )
    if not symbols:
        raise BinancePublicDataError("At least one BASE/QUOTE symbol is required.")
    if max_archives < 1:
        raise BinancePublicDataError("max_archives must be a positive integer.")
    if max_archive_bytes < 1:
        raise BinancePublicDataError("max_archive_bytes must be a positive integer.")
    periods = _archive_periods(start_date, end_date)

    unique_symbols: dict[str, tuple[str, Instrument]] = {}
    for symbol in symbols:
        native_symbol, instrument = _normalise_symbol(symbol)
        unique_symbols[instrument.symbol] = (native_symbol, instrument)

    total_archives = len(unique_symbols) * len(periods)
    if total_archives > max_archives:
        raise BinancePublicDataError(
            f"Requested {total_archives} archive files, exceeding max_archives={max_archives}. "
            "Narrow the date range or explicitly raise --max-archives for a larger batch."
        )

    database_path = data_directory.expanduser().resolve() / "market_data.sqlite3"
    if not database_path.is_file():
        raise BinancePublicDataError(
            f"Market-data database does not exist: {database_path}"
        )

    owned_client = client is None
    http_client = client or httpx.Client(
        timeout=httpx.Timeout(30.0, connect=10.0),
        follow_redirects=True,
    )
    archives: list[dict[str, object]] = []
    total_source_candles = 0
    total_new_candles = 0
    total_existing_candles = 0
    unavailable_archives = 0

    try:
        for _, (native_symbol, instrument) in sorted(unique_symbols.items()):
            for period in periods:
                archive_url, filename = _archive_url(native_symbol, period)
                archive_bytes = _download_archive(
                    http_client,
                    archive_url,
                    filename,
                    max_archive_bytes=max_archive_bytes,
                )
                if archive_bytes is None:
                    unavailable_archives += 1
                    archives.append(
                        {
                            "symbol": instrument.symbol,
                            "archive": filename,
                            "status": "unavailable",
                            "source_candles": 0,
                            "new_candles": 0,
                            "already_present": 0,
                        }
                    )
                    continue

                _verify_checksum(
                    http_client,
                    f"{archive_url}.CHECKSUM",
                    filename,
                    archive_bytes,
                )
                candles = _parse_archive(
                    archive_bytes,
                    filename=filename,
                    native_symbol=native_symbol,
                    instrument=instrument,
                    period=period,
                    max_uncompressed_bytes=max_archive_bytes * 10,
                )
                new_count, existing_count = _compare_and_store(
                    database_path,
                    candles,
                    apply=apply,
                )
                total_source_candles += len(candles)
                total_new_candles += new_count
                total_existing_candles += existing_count
                archives.append(
                    {
                        "symbol": instrument.symbol,
                        "archive": filename,
                        "status": "applied" if apply else "validated",
                        "source_candles": len(candles),
                        "new_candles": new_count,
                        "already_present": existing_count,
                    }
                )
    finally:
        if owned_client:
            http_client.close()

    return {
        "report_version": 1,
        "data_directory": str(database_path.parent),
        "interval": SPOT_KLINE_INTERVAL,
        "start_date_inclusive": start_date.isoformat(),
        "end_date_inclusive": end_date.isoformat(),
        "symbol_count": len(unique_symbols),
        "archive_count_requested": total_archives,
        "archive_count_unavailable": unavailable_archives,
        "archive_count_validated": total_archives - unavailable_archives,
        "source_candles": total_source_candles,
        "new_candles": total_new_candles,
        "already_present": total_existing_candles,
        "applied": apply,
        "spread_note": (
            "Historical candles do not contain historical best-bid/ask quotes and "
            "do not create point-in-time spread evidence."
        ),
        "archives": archives,
    }
