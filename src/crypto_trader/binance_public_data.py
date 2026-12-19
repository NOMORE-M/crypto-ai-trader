from __future__ import annotations

import csv
import hashlib
import io
import json
import sqlite3
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import quote

import httpx

from crypto_trader.foundation import Instrument, MarketObservation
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


@dataclass(frozen=True, slots=True)
class ParsedKlineArchive:
    """Validated unique candles and exact duplicate rows skipped from one archive."""

    candles: tuple[Candle, ...]
    duplicate_rows_skipped: int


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


def stored_spot_symbols(
    data_directory: Path,
    *,
    quote_asset: str | None = "USDT",
) -> tuple[str, ...]:
    """Return stored Binance Spot symbols for one quote asset (USDT by default).

    Pass quote_asset=None only when an explicitly all-quote inventory is required.
    """
    selected_quote = None
    if quote_asset is not None:
        if not isinstance(quote_asset, str):
            raise BinancePublicDataError("quote_asset must be an alphanumeric code or None.")
        selected_quote = quote_asset.strip().upper()
        if not selected_quote or not selected_quote.isalnum():
            raise BinancePublicDataError("quote_asset must be an alphanumeric code or None.")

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
                    if selected_quote is not None and instrument.quote_asset != selected_quote:
                        continue
                    symbols.add(instrument.symbol)
            if not symbols:
                raise BinancePublicDataError(
                    (
                        "No Binance Spot symbols were found in the local ticker/candle tables"
                        + (
                            f" for quote asset {selected_quote!r}."
                            if selected_quote is not None else "."
                        )
                    )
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
) -> ParsedKlineArchive:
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
        period_start = datetime(
            period.start_date.year, period.start_date.month, period.start_date.day, tzinfo=UTC
        )
        period_end_exclusive = datetime(
            period.end_date.year, period.end_date.month, period.end_date.day, tzinfo=UTC
        ) + timedelta(days=1)

        candles: list[Candle] = []
        previous_open_ms: int | None = None
        seen_rows: dict[int, tuple[str, ...]] = {}
        duplicate_rows_skipped = 0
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
                        open_time = _timestamp_datetime(open_ms, "kline open")
                        if not period_start <= open_time < period_end_exclusive:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} falls "
                                "outside its declared period."
                            )

                        row_signature = tuple(row)
                        previous_row = seen_rows.get(open_ms)
                        if previous_row is not None:
                            if row_signature == previous_row:
                                duplicate_rows_skipped += 1
                                continue
                            raise BinancePublicDataError(
                                f"Archive {filename} contains a conflicting "
                                "duplicate candle timestamp."
                            )
                        if previous_open_ms is not None and open_ms < previous_open_ms:
                            raise BinancePublicDataError(
                                f"Archive {filename} contains unordered candle timestamps."
                            )
                        previous_open_ms = open_ms
                        seen_rows[open_ms] = row_signature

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
    return ParsedKlineArchive(
        candles=tuple(candles),
        duplicate_rows_skipped=duplicate_rows_skipped,
    )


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
    total_duplicate_rows_skipped = 0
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
                            "existing_bucket_rows_skipped": 0,
                            "duplicate_rows_skipped": 0,
                        }
                    )
                    continue

                _verify_checksum(
                    http_client,
                    f"{archive_url}.CHECKSUM",
                    filename,
                    archive_bytes,
                )
                parsed_archive = _parse_archive(
                    archive_bytes,
                    filename=filename,
                    native_symbol=native_symbol,
                    instrument=instrument,
                    period=period,
                    max_uncompressed_bytes=max_archive_bytes * 10,
                )
                candles = parsed_archive.candles
                new_count, existing_count = _compare_and_store(
                    database_path,
                    candles,
                    apply=apply,
                )
                total_source_candles += len(candles)
                total_new_candles += new_count
                total_existing_candles += existing_count
                total_duplicate_rows_skipped += parsed_archive.duplicate_rows_skipped
                archives.append(
                    {
                        "symbol": instrument.symbol,
                        "archive": filename,
                        "status": "applied" if apply else "validated",
                        "source_candles": len(candles),
                        "new_candles": new_count,
                        "already_present": existing_count,
                        "duplicate_rows_skipped": parsed_archive.duplicate_rows_skipped,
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
        "duplicate_rows_skipped": total_duplicate_rows_skipped,
        "applied": apply,
        "spread_note": (
            "Historical candles do not contain historical best-bid/ask quotes and "
            "do not create point-in-time spread evidence."
        ),
        "archives": archives,
    }


DEFAULT_MAX_AGGTRADE_ARCHIVES_PER_RUN = 24
DEFAULT_MAX_AGGTRADE_ARCHIVE_BYTES = 256 * 1024 * 1024
DEFAULT_MAX_AGGTRADE_UNCOMPRESSED_BYTES = 2 * 1024 * 1024 * 1024
SPOT_MICROSTRUCTURE_DATASET = "spot_microstructure_5m"
SPOT_MICROSTRUCTURE_SOURCE_ID = "binance-spot"


@dataclass(slots=True)
class _AggTradeBucket:
    """Aggregated historical aggTrade values for one complete five-minute bucket."""

    bucket_start_ms: int
    buyer_base_volume: Decimal = Decimal("0")
    seller_base_volume: Decimal = Decimal("0")
    buyer_quote_volume: Decimal = Decimal("0")
    seller_quote_volume: Decimal = Decimal("0")
    aggregate_trade_count: int = 0
    trade_count: int = 0
    last_price: Decimal | None = None
    last_aggregate_trade_id: int | None = None
    last_trade_time_ms: int | None = None


def _daily_archive_periods(start_date: date, end_date: date) -> tuple[ArchivePeriod, ...]:
    if start_date > end_date:
        raise BinancePublicDataError("start_date must be on or before end_date.")
    days = (end_date - start_date).days + 1
    return tuple(
        ArchivePeriod(
            "daily",
            start_date + timedelta(days=offset),
            start_date + timedelta(days=offset),
        )
        for offset in range(days)
    )


def _aggtrade_archive_url(native_symbol: str, period: ArchivePeriod) -> tuple[str, str]:
    if period.frequency != "daily" or period.start_date != period.end_date:
        raise BinancePublicDataError("Spot aggTrades archives are requested one UTC day at a time.")
    symbol_path = quote(native_symbol, safe="")
    filename = f"{native_symbol}-aggTrades-{period.tag}.zip"
    path = (
        f"data/spot/daily/aggTrades/{symbol_path}/"
        f"{quote(filename, safe='-._')}"
    )
    return f"{BINANCE_PUBLIC_DATA_BASE_URL}/{path}", filename


def _parse_boolean(value: str, field: str) -> bool:
    selected = value.strip().casefold()
    if selected == "true":
        return True
    if selected == "false":
        return False
    raise BinancePublicDataError(f"Archive field {field} must be true or false.")


def _parse_aggtrade_archive(
    archive_bytes: bytes,
    *,
    filename: str,
    native_symbol: str,
    instrument: Instrument,
    period: ArchivePeriod,
    max_uncompressed_bytes: int,
) -> tuple[tuple[MarketObservation, ...], int]:
    """Stream one complete daily aggTrades CSV into 288 full 5m observations."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
    except (OSError, zipfile.BadZipFile) as exc:
        raise BinancePublicDataError(f"Archive {filename} is not a valid ZIP file.") from exc

    day_start = datetime(
        period.start_date.year,
        period.start_date.month,
        period.start_date.day,
        tzinfo=UTC,
    )
    day_start_ms = _datetime_to_milliseconds(day_start)
    day_end_ms = day_start_ms + 86_400_000
    expected_unit = (
        "microseconds"
        if period.start_date >= SPOT_MICROSECOND_TIMESTAMP_START
        else "milliseconds"
    )
    buckets = {
        day_start_ms + offset * SPOT_KLINE_INTERVAL_MS: _AggTradeBucket(
            bucket_start_ms=day_start_ms + offset * SPOT_KLINE_INTERVAL_MS
        )
        for offset in range(86_400_000 // SPOT_KLINE_INTERVAL_MS)
    }
    trade_rows = 0
    previous_aggregate_trade_id: int | None = None
    previous_last_trade_id: int | None = None
    previous_timestamp_ms: int | None = None

    with archive:
        members = [item for item in archive.infolist() if not item.is_dir()]
        expected_csv = f"{native_symbol}-aggTrades-{period.tag}.csv"
        if len(members) != 1 or Path(members[0].filename).name != expected_csv:
            raise BinancePublicDataError(
                f"Archive {filename} must contain only {expected_csv}."
            )
        member = members[0]
        if member.file_size > max_uncompressed_bytes:
            raise BinancePublicDataError(
                f"Archive {filename} expands beyond the "
                f"{max_uncompressed_bytes}-byte limit."
            )

        try:
            with archive.open(member) as binary_source:
                with io.TextIOWrapper(binary_source, encoding="utf-8", newline="") as text_source:
                    reader = csv.reader(text_source)
                    for row_number, row in enumerate(reader, start=1):
                        if not row:
                            continue
                        if len(row) != 8:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} has {len(row)} "
                                "columns; expected 8."
                            )
                        try:
                            aggregate_trade_id = int(row[0])
                            first_trade_id = int(row[3])
                            last_trade_id = int(row[4])
                        except (TypeError, ValueError) as exc:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} has invalid trade IDs."
                            ) from exc
                        if (
                            aggregate_trade_id < 0
                            or first_trade_id < 0
                            or last_trade_id < first_trade_id
                        ):
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} has invalid trade ID bounds."
                            )
                        if (
                            previous_aggregate_trade_id is not None
                            and aggregate_trade_id <= previous_aggregate_trade_id
                        ):
                            raise BinancePublicDataError(
                                f"Archive {filename} has duplicate or unordered "
                                "aggregate trade IDs."
                            )
                        if (
                            previous_last_trade_id is not None
                            and first_trade_id <= previous_last_trade_id
                        ):
                            raise BinancePublicDataError(
                                f"Archive {filename} has overlapping raw trade ID ranges."
                            )

                        trade_time_ms, timestamp_unit = _timestamp_to_milliseconds(
                            row[5],
                            "aggregate trade timestamp",
                        )
                        if timestamp_unit != expected_unit:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} uses an "
                                "unexpected timestamp unit."
                            )
                        if not day_start_ms <= trade_time_ms < day_end_ms:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} falls outside its UTC day."
                            )
                        if (
                            previous_timestamp_ms is not None
                            and trade_time_ms < previous_timestamp_ms
                        ):
                            raise BinancePublicDataError(
                                f"Archive {filename} contains out-of-order trade timestamps."
                            )
                        price = _decimal(row[1], "aggregate trade price")
                        quantity = _decimal(row[2], "aggregate trade quantity")
                        if price <= 0 or quantity <= 0:
                            raise BinancePublicDataError(
                                f"Archive {filename} row {row_number} has non-positive "
                                "price or quantity."
                            )
                        buyer_is_maker = _parse_boolean(row[6], "isBuyerMaker")
                        _parse_boolean(row[7], "isBestMatch")

                        bucket_start_ms = (
                            (trade_time_ms - day_start_ms) // SPOT_KLINE_INTERVAL_MS
                        ) * SPOT_KLINE_INTERVAL_MS + day_start_ms
                        bucket = buckets[bucket_start_ms]
                        quote_quantity = price * quantity
                        if buyer_is_maker:
                            bucket.seller_base_volume += quantity
                            bucket.seller_quote_volume += quote_quantity
                        else:
                            bucket.buyer_base_volume += quantity
                            bucket.buyer_quote_volume += quote_quantity
                        bucket.aggregate_trade_count += 1
                        bucket.trade_count += last_trade_id - first_trade_id + 1
                        bucket.last_price = price
                        bucket.last_aggregate_trade_id = aggregate_trade_id
                        bucket.last_trade_time_ms = trade_time_ms

                        previous_aggregate_trade_id = aggregate_trade_id
                        previous_last_trade_id = last_trade_id
                        previous_timestamp_ms = trade_time_ms
                        trade_rows += 1
        except BinancePublicDataError:
            raise
        except (OSError, UnicodeError, csv.Error, zipfile.BadZipFile) as exc:
            raise BinancePublicDataError(f"Could not parse archive {filename}.") from exc

    observations: list[MarketObservation] = []
    for bucket in buckets.values():
        bucket_close_ms = bucket.bucket_start_ms + SPOT_KLINE_INTERVAL_MS - 1
        observations.append(
            MarketObservation(
                source_id=SPOT_MICROSTRUCTURE_SOURCE_ID,
                dataset=SPOT_MICROSTRUCTURE_DATASET,
                observed_at=_timestamp_datetime(bucket_close_ms, "microstructure bucket close"),
                payload={
                    "bucket_start_ms": bucket.bucket_start_ms,
                    "timeframe": "5m",
                    "bucket_complete": True,
                    "buyer_base_volume": str(bucket.buyer_base_volume),
                    "seller_base_volume": str(bucket.seller_base_volume),
                    "buyer_quote_volume": str(bucket.buyer_quote_volume),
                    "seller_quote_volume": str(bucket.seller_quote_volume),
                    "aggregate_trade_count": bucket.aggregate_trade_count,
                    "trade_count": bucket.trade_count,
                    "last_price": str(bucket.last_price) if bucket.last_price is not None else None,
                    "last_aggregate_trade_id": bucket.last_aggregate_trade_id,
                    "last_trade_time_ms": bucket.last_trade_time_ms,
                    "book_update_id": None,
                    "best_bid": None,
                    "best_ask": None,
                    "bid_quantity": None,
                    "ask_quantity": None,
                    "quote_observed_at_ms": None,
                },
                instrument=instrument,
                schema_version=1,
                external_id=(
                    "archive-aggTrades:"
                    + native_symbol
                    + ":"
                    + str(bucket.bucket_start_ms)
                ),
            )
        )
    return tuple(observations), trade_rows


def _observation_database_row(observation: MarketObservation) -> tuple[object, ...]:
    instrument = observation.instrument
    exchange_id = instrument.exchange_id if instrument is not None else None
    symbol = instrument.symbol if instrument is not None else None
    instrument_key = (
        f"{exchange_id}|{symbol}" if instrument is not None else "global"
    )
    instrument_data = None
    if instrument is not None:
        instrument_data = {
            "exchange_id": instrument.exchange_id,
            "symbol": instrument.symbol,
            "base_asset": instrument.base_asset,
            "quote_asset": instrument.quote_asset,
            "market_type": instrument.market_type,
            "product_type": instrument.product_type,
            "supports_long": instrument.supports_long,
            "supports_short": instrument.supports_short,
            "is_active": instrument.is_active,
            "min_quantity": (
                str(instrument.min_quantity) if instrument.min_quantity is not None else None
            ),
            "min_notional": (
                str(instrument.min_notional) if instrument.min_notional is not None else None
            ),
            "price_increment": (
                str(instrument.price_increment) if instrument.price_increment is not None else None
            ),
            "quantity_increment": (
                str(instrument.quantity_increment)
                if instrument.quantity_increment is not None
                else None
            ),
        }
    identity = "|".join(
        (
            observation.source_id,
            observation.dataset,
            str(observation.schema_version),
            instrument_key,
            observation.external_id or observation.observed_at.isoformat(),
        )
    )
    return (
        hashlib.sha256(identity.encode()).hexdigest(),
        observation.source_id,
        observation.dataset,
        observation.schema_version,
        exchange_id,
        symbol,
        (
            json.dumps(instrument_data, separators=(",", ":"), sort_keys=True)
            if instrument_data is not None
            else None
        ),
        _datetime_to_milliseconds(observation.observed_at),
        observation.external_id,
        json.dumps(
            dict(observation.payload),
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        ),
    )


def _compare_and_store_observations(
    database_path: Path,
    observations: Sequence[MarketObservation],
    *,
    apply: bool,
    backup_verified: bool,
    application_stopped: bool,
) -> tuple[int, int, int]:
    if apply and not application_stopped:
        raise BinancePublicDataError(
            "Applying historical observations requires explicit confirmation that "
            "the application is stopped."
        )
    if apply and not backup_verified:
        raise BinancePublicDataError(
            "Applying historical observations requires a separately verified four-store backup."
        )
    if not observations:
        return 0, 0, 0
    if not database_path.is_file():
        raise BinancePublicDataError(
            f"Market-data database does not exist: {database_path}"
        )

    expected_rows = tuple(_observation_database_row(item) for item in observations)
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
                "SELECT 1 FROM sqlite_schema WHERE type='table' "
                "AND name='market_observations'"
            ).fetchone()
            if table is None:
                raise BinancePublicDataError(
                    "Market-data database does not contain a market_observations table."
                )
            columns = {
                str(row["name"])
                for row in connection.execute("PRAGMA table_info(market_observations)")
            }
            required = {
                "observation_id",
                "source_id",
                "dataset",
                "schema_version",
                "exchange_id",
                "symbol",
                "instrument_json",
                "observed_at_ms",
                "external_id",
                "payload_json",
            }
            missing = required - columns
            if missing:
                raise BinancePublicDataError(
                    "Market observation schema is missing required columns: "
                    + ", ".join(sorted(missing))
                )

            expected_observed_times_ms = tuple(
                int(str(row[7])) for row in expected_rows
            )
            first_observed_ms = (
                min(expected_observed_times_ms) - SPOT_KLINE_INTERVAL_MS + 1
            )
            last_observed_ms = max(expected_observed_times_ms)
            scope_row = expected_rows[0]
            existing_rows = connection.execute(
                """
                SELECT observation_id, source_id, dataset, schema_version,
                       exchange_id, symbol, instrument_json, observed_at_ms,
                       external_id, payload_json
                FROM market_observations
                WHERE source_id = ? AND dataset = ? AND schema_version = ?
                  AND exchange_id = ? AND symbol = ?
                  AND observed_at_ms BETWEEN ? AND ?
                """,
                (
                    scope_row[1],
                    scope_row[2],
                    scope_row[3],
                    scope_row[4],
                    scope_row[5],
                    first_observed_ms,
                    last_observed_ms,
                ),
            ).fetchall()
            existing_by_id = {
                str(row["observation_id"]): row for row in existing_rows
            }
            expected_observation_ids = {
                str(row[0]) for row in expected_rows
            }
            existing_by_bucket: dict[int, list[sqlite3.Row]] = {}
            for row in existing_rows:
                if str(row["observation_id"]) in expected_observation_ids:
                    # Exact archive IDs are validated against their expected
                    # payload below; a malformed or changed payload must be
                    # reported as a conflict, not as a bucket-lookup failure.
                    continue
                try:
                    stored_payload = json.loads(str(row["payload_json"]))
                except (TypeError, ValueError) as exc:
                    raise BinancePublicDataError(
                        "An existing Spot flow observation has invalid JSON payload."
                    ) from exc
                if not isinstance(stored_payload, dict):
                    raise BinancePublicDataError(
                        "An existing Spot flow observation payload is not an object."
                    )
                bucket_value = stored_payload.get("bucket_start_ms")
                if isinstance(bucket_value, bool) or not isinstance(
                    bucket_value, (int, str)
                ):
                    raise BinancePublicDataError(
                        "An existing Spot flow observation has an invalid bucket timestamp."
                    )
                try:
                    bucket_start_ms = int(bucket_value)
                except (TypeError, ValueError, OverflowError) as exc:
                    raise BinancePublicDataError(
                        "An existing Spot flow observation has an invalid bucket timestamp."
                    ) from exc
                existing_by_bucket.setdefault(bucket_start_ms, []).append(row)

            insert_rows: list[tuple[object, ...]] = []
            existing_count = 0
            existing_bucket_skipped = 0
            for expected, expected_observed_ms in zip(
                expected_rows,
                expected_observed_times_ms,
                strict=True,
            ):
                existing = existing_by_id.get(str(expected[0]))
                if existing is None:
                    # A live bookTicker/aggTrade observation can already own
                    # this symbol's completed bucket while using its live
                    # external_id. Never add a second record for the same
                    # point-in-time bucket: that could make the provider pick
                    # an arbitrary flow payload and discard valuable quotes.
                    expected_bucket_start_ms = (
                        expected_observed_ms - SPOT_KLINE_INTERVAL_MS + 1
                    )
                    bucket_rows = existing_by_bucket.get(
                        expected_bucket_start_ms,
                        [],
                    )
                    if bucket_rows:
                        existing_bucket_skipped += 1
                        continue
                    insert_rows.append(expected)
                    continue
                # instrument_json contains mutable exchange trading filters
                # (listing state, lot size and price increments). PR #75 moved
                # observation matching to stable exchange/market/symbol identity;
                # do not treat a refreshed instrument contract as changed flow data.
                current = tuple(existing[key] for key in (
                    "observation_id",
                    "source_id",
                    "dataset",
                    "schema_version",
                    "exchange_id",
                    "symbol",
                    "observed_at_ms",
                    "external_id",
                    "payload_json",
                ))
                expected_identity_and_payload = (
                    expected[0],
                    expected[1],
                    expected[2],
                    expected[3],
                    expected[4],
                    expected[5],
                    expected[7],
                    expected[8],
                    expected[9],
                )
                if current != expected_identity_and_payload:
                    raise BinancePublicDataError(
                        "Historical aggTrade bucket conflicts with an existing "
                        "market observation at "
                        f"{expected[8]}."
                    )
                existing_count += 1

            if apply and insert_rows:
                connection.executemany(
                    """
                    INSERT INTO market_observations (
                        observation_id, source_id, dataset, schema_version,
                        exchange_id, symbol, instrument_json, observed_at_ms,
                        external_id, payload_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    insert_rows,
                )
            if apply:
                connection.commit()
            return len(insert_rows), existing_count, existing_bucket_skipped
        except Exception:
            if apply:
                connection.rollback()
            raise
        finally:
            connection.close()
    except BinancePublicDataError:
        raise
    except (OSError, sqlite3.Error, TypeError, ValueError) as exc:
        raise BinancePublicDataError(
            "Could not safely compare or store historical aggTrade observations."
        ) from exc


def import_spot_aggtrades(
    data_directory: Path,
    symbols: Sequence[str],
    start_date: date,
    end_date: date,
    *,
    apply: bool = False,
    backup_verified: bool = False,
    application_stopped: bool = False,
    max_archives: int = DEFAULT_MAX_AGGTRADE_ARCHIVES_PER_RUN,
    max_archive_bytes: int = DEFAULT_MAX_AGGTRADE_ARCHIVE_BYTES,
    max_uncompressed_bytes: int = DEFAULT_MAX_AGGTRADE_UNCOMPRESSED_BYTES,
    client: httpx.Client | None = None,
) -> dict[str, object]:
    """Validate daily Binance Spot aggTrade archives and create complete 5m flow buckets.

    The default is dry-run. Each verified archive creates 288 5-minute
    observations, including explicitly complete zero-trade buckets. Archive
    observations have no bookTicker fields and never create spread evidence.
    """
    if apply and not application_stopped:
        raise BinancePublicDataError(
            "Applying historical observations requires explicit confirmation that "
            "the application is stopped."
        )
    if apply and not backup_verified:
        raise BinancePublicDataError(
            "Applying historical observations requires a separately verified four-store backup."
        )
    if not symbols:
        raise BinancePublicDataError("At least one BASE/QUOTE symbol is required.")
    if max_archives < 1 or max_archive_bytes < 1 or max_uncompressed_bytes < 1:
        raise BinancePublicDataError("All archive size and count limits must be positive.")

    if start_date > end_date:
        raise BinancePublicDataError("start_date must be on or before end_date.")
    if end_date >= datetime.now(UTC).date():
        raise BinancePublicDataError(
            "end_date must be before the current UTC date; only completed UTC-day "
            "archives can create complete five-minute observations."
        )
    days_requested = (end_date - start_date).days + 1
    unique_symbols: dict[str, tuple[str, Instrument]] = {}
    for symbol in symbols:
        native_symbol, instrument = _normalise_symbol(symbol)
        unique_symbols[instrument.symbol] = (native_symbol, instrument)

    total_archives = len(unique_symbols) * days_requested
    if total_archives > max_archives:
        raise BinancePublicDataError(
            f"Requested {total_archives} daily aggTrade archives, exceeding "
            f"max_archives={max_archives}. Narrow the date range or explicitly "
            "raise --max-archives for a larger batch."
        )
    # Allocate the day list only after the symbol × day bound has passed.
    periods = _daily_archive_periods(start_date, end_date)

    database_path = data_directory.expanduser().resolve() / "market_data.sqlite3"
    if not database_path.is_file():
        raise BinancePublicDataError(
            f"Market-data database does not exist: {database_path}"
        )

    owned_client = client is None
    http_client = client or httpx.Client(
        timeout=httpx.Timeout(60.0, connect=15.0),
        follow_redirects=True,
    )
    archives: list[dict[str, object]] = []
    total_trades = 0
    total_new_observations = 0
    total_existing_observations = 0
    total_existing_bucket_rows_skipped = 0
    unavailable_archives = 0
    try:
        for _, (native_symbol, instrument) in sorted(unique_symbols.items()):
            for period in periods:
                archive_url, filename = _aggtrade_archive_url(native_symbol, period)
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
                            "source_aggtrade_rows": 0,
                            "observations": 0,
                            "new_observations": 0,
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
                observations, trade_rows = _parse_aggtrade_archive(
                    archive_bytes,
                    filename=filename,
                    native_symbol=native_symbol,
                    instrument=instrument,
                    period=period,
                    max_uncompressed_bytes=max_uncompressed_bytes,
                )
                (
                    new_count,
                    existing_count,
                    bucket_skipped_count,
                ) = _compare_and_store_observations(
                    database_path,
                    observations,
                    apply=apply,
                    backup_verified=backup_verified,
                    application_stopped=application_stopped,
                )
                total_trades += trade_rows
                total_new_observations += new_count
                total_existing_observations += existing_count
                total_existing_bucket_rows_skipped += bucket_skipped_count
                archives.append(
                    {
                        "symbol": instrument.symbol,
                        "archive": filename,
                        "status": "applied" if apply else "validated",
                        "source_aggtrade_rows": trade_rows,
                        "observations": len(observations),
                        "new_observations": new_count,
                        "already_present": existing_count,
                        "existing_bucket_rows_skipped": bucket_skipped_count,
                    }
                )
    finally:
        if owned_client:
            http_client.close()

    return {
        "report_version": 1,
        "data_directory": str(database_path.parent),
        "dataset": SPOT_MICROSTRUCTURE_DATASET,
        "interval": "5m",
        "start_date_inclusive": start_date.isoformat(),
        "end_date_inclusive": end_date.isoformat(),
        "symbol_count": len(unique_symbols),
        "archive_count_requested": total_archives,
        "archive_count_unavailable": unavailable_archives,
        "archive_count_validated": total_archives - unavailable_archives,
        "source_aggtrade_rows": total_trades,
        "observations": (
            total_new_observations
            + total_existing_observations
            + total_existing_bucket_rows_skipped
        ),
        "new_observations": total_new_observations,
        "already_present": total_existing_observations,
        "existing_bucket_rows_skipped": total_existing_bucket_rows_skipped,
        "applied": apply,
        "spread_note": (
            "Historical aggTrades provide event-time aggressive buy/sell flow only. "
            "They contain no best-bid/ask quotes and do not create spread evidence."
        ),
        "completeness_note": (
            "Each checksum-verified full-day archive produces all 288 complete 5m "
            "buckets, including zero-trade buckets. A missing 404 archive produces "
            "no buckets and is reported unavailable."
        ),
        "archives": archives,
    }
