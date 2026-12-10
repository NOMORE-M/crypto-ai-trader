"""02 — MARKET INTELLIGENCE.

Exchange integration, instrument discovery, normalised market data, historical
storage, data-quality checks, feature engineering, and market-regime context.

This is one of the five primary production modules. Exchange-specific behaviour
stays behind adapter contracts; prediction and order-execution logic do not
belong in this module.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import sqlite3
import threading
from collections.abc import AsyncIterator, Iterable, Iterator, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

import httpx
import websockets

from .foundation import (
    AppSettings,
    DomainValidationError,
    Instrument,
    MarketDataProvenance,
    MarketDataRepository,
    MarketDataSource,
    MarketTicker,
    RawMarketDataEvent,
    RawMarketDataRepository,
)

MODULE_ID = "02"
MODULE_NAME = "MARKET INTELLIGENCE"
_BINANCE_INTERVAL_PATTERN = re.compile(r"^[1-9][0-9]*(?:s|m|h|d|w|M)$")
_TRANSIENT_HTTP_STATUSES = frozenset({500, 502, 503, 504})
_ZERO = Decimal("0")
_ONE = Decimal("1")
_HUNDRED = Decimal("100")


# =============================================================================
# 1. Exceptions and normalisation helpers
# =============================================================================


class MarketIntelligenceError(Exception):
    """Base exception for the market-intelligence subsystem."""


class ExchangeAdapterError(MarketIntelligenceError):
    """Raised when an exchange request or response cannot be used safely."""


class ExchangeRateLimitError(ExchangeAdapterError):
    """Raised when the exchange rejects requests due to rate limiting."""


class UnsupportedInstrumentError(ExchangeAdapterError):
    """Raised when an instrument does not belong to the selected adapter."""


class MarketDataNormalizationError(MarketIntelligenceError, ValueError):
    """Raised when provider data cannot be normalised into the domain model."""


class MarketDataStoreError(MarketIntelligenceError):
    """Raised when local market-data persistence fails."""


class InsufficientMarketDataError(MarketIntelligenceError):
    """Raised when there is not enough valid data for a requested analysis."""


def _decimal(value: object, field_name: str) -> Decimal:
    """Convert a provider value to Decimal without using binary floats."""
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise MarketDataNormalizationError(
            f"Exchange returned an invalid decimal for {field_name}."
        ) from exc
    if not result.is_finite():
        raise MarketDataNormalizationError(
            f"Exchange returned a non-finite decimal for {field_name}."
        )
    return result


def _optional_positive_decimal(value: object, field_name: str) -> Decimal | None:
    parsed = _decimal(value, field_name)
    return parsed if parsed > _ZERO else None


def _utc_from_milliseconds(value: object, field_name: str) -> datetime:
    try:
        milliseconds = int(str(value))
        return datetime.fromtimestamp(milliseconds / 1000, tz=UTC)
    except (TypeError, ValueError, OverflowError, OSError) as exc:
        raise MarketDataNormalizationError(
            f"Exchange returned an invalid timestamp for {field_name}."
        ) from exc


def _to_milliseconds(value: datetime, field_name: str) -> int:
    if value.tzinfo is None or value.utcoffset() is None:
        raise DomainValidationError(f"{field_name} must be timezone-aware.")
    return int(value.astimezone(UTC).timestamp() * 1000)


def _timeframe_duration(timeframe: str) -> timedelta:
    """Convert a Binance candle interval into an approximate duration.

    Month intervals use 30 days for gap scoring only. The exchange's returned
    candle timestamps remain authoritative for persistence and pagination.
    """
    if not _BINANCE_INTERVAL_PATTERN.fullmatch(timeframe):
        raise DomainValidationError(f"Unsupported candle timeframe: {timeframe!r}.")
    amount = int(timeframe[:-1])
    unit = timeframe[-1]
    factors = {
        "s": 1,
        "m": 60,
        "h": 60 * 60,
        "d": 24 * 60 * 60,
        "w": 7 * 24 * 60 * 60,
        "M": 30 * 24 * 60 * 60,
    }
    return timedelta(seconds=amount * factors[unit])


def _next_candle_open(open_time: datetime, timeframe: str) -> datetime:
    """Return the next UTC candle boundary, including calendar month intervals."""
    _timeframe_duration(timeframe)
    amount = int(timeframe[:-1])
    unit = timeframe[-1]
    value = open_time.astimezone(UTC)
    if unit == "M":
        month_index = (value.year * 12) + (value.month - 1) + amount
        return datetime(
            month_index // 12,
            (month_index % 12) + 1,
            1,
            tzinfo=UTC,
        )
    return value + _timeframe_duration(timeframe)


def _is_aligned_candle_open(open_time: datetime, timeframe: str) -> bool:
    """Check whether a timestamp is a valid UTC opening boundary for an interval."""
    _timeframe_duration(timeframe)
    value = open_time.astimezone(UTC)
    amount = int(timeframe[:-1])
    unit = timeframe[-1]
    # Binance candle opens are exact UTC boundaries; accepting a millisecond
    # offset here would incorrectly admit malformed weekly/monthly candles.
    if value.microsecond != 0:
        return False
    if unit == "M":
        month_index = (value.year * 12) + (value.month - 1)
        return (
            value.day == 1
            and value.hour == 0
            and value.minute == 0
            and value.second == 0
            and month_index % amount == 0
        )
    if unit == "w":
        epoch_monday = datetime(1970, 1, 5, tzinfo=UTC)
        weeks = (value - epoch_monday).days // 7
        return (
            value.weekday() == 0
            and value.hour == 0
            and value.minute == 0
            and value.second == 0
            and weeks % amount == 0
        )
    duration_ms = int(_timeframe_duration(timeframe).total_seconds() * 1000)
    return _to_milliseconds(value, "candle boundary") % duration_ms == 0



def _missing_candle_intervals(
    previous_open: datetime,
    current_open: datetime,
    timeframe: str,
) -> int:
    """Count expected candle openings strictly between two observations."""
    if current_open <= previous_open:
        return 0

    amount = int(timeframe[:-1])
    unit = timeframe[-1]
    if unit == "M":
        previous_value = previous_open.astimezone(UTC)
        current_value = current_open.astimezone(UTC)
        previous_month = previous_value.year * 12 + previous_value.month - 1
        current_month = current_value.year * 12 + current_value.month - 1
        month_delta = current_month - previous_month
        interval_count = (month_delta + amount - 1) // amount
        return max(interval_count - 1, 0)

    duration_ms = int(_timeframe_duration(timeframe).total_seconds() * 1000)
    elapsed_ms = (
        _to_milliseconds(current_open, "current candle open")
        - _to_milliseconds(previous_open, "previous candle open")
    )
    interval_count = (elapsed_ms + duration_ms - 1) // duration_ms
    return max(interval_count - 1, 0)


def _iter_expected_candle_opens(
    start_time: datetime,
    end_time: datetime,
    timeframe: str,
) -> Iterator[datetime]:
    """Yield fully closed candle opens in an aligned inclusive UTC range."""
    if not _is_aligned_candle_open(start_time, timeframe):
        raise DomainValidationError(
            "Coverage start_time must align to a UTC candle boundary."
        )
    cursor = start_time.astimezone(UTC)
    end_utc = end_time.astimezone(UTC)
    while True:
        next_open = _next_candle_open(cursor, timeframe)
        close_time = next_open - timedelta(milliseconds=1)
        if close_time > end_utc:
            return
        yield cursor
        cursor = next_open


def _binance_symbol(instrument: Instrument) -> str:
    if instrument.exchange_id != "binance":
        raise UnsupportedInstrumentError(
            f"Instrument belongs to {instrument.exchange_id!r}, not Binance."
        )
    if instrument.product_type != "spot":
        raise UnsupportedInstrumentError(
            f"Binance Spot adapter cannot query product type {instrument.product_type!r}."
        )
    symbol = f"{instrument.base_asset}{instrument.quote_asset}".upper()
    if not 2 <= len(symbol) <= 30 or not symbol.isalnum():
        raise UnsupportedInstrumentError("Instrument symbol is not a valid Binance Spot symbol.")
    return symbol


# =============================================================================
# 2. Configuration and exchange capability contracts
# =============================================================================


@dataclass(frozen=True, slots=True)
class MarketIntelligenceConfig:
    """Local, resource-aware market-data settings.

    Values are configurable through the environment. The asset universe is
    always discovered from the exchange; no coin list or asset-count limit is
    embedded in this configuration.
    """

    rest_base_url: str = "https://api.binance.com"
    websocket_base_url: str = "wss://stream.binance.com:9443"
    request_timeout_seconds: float = 12.0
    max_retries: int = 3
    retry_backoff_seconds: float = 0.5
    max_concurrent_requests: int = 5
    requests_per_second: float = 5.0
    websocket_reconnect_seconds: float = 1.0
    sqlite_database_path: str = "data/market_data.sqlite3"

    def __post_init__(self) -> None:
        if not self.rest_base_url.startswith(("https://", "http://")):
            raise DomainValidationError("REST base URL must use HTTP or HTTPS.")
        if not self.websocket_base_url.startswith(("wss://", "ws://")):
            raise DomainValidationError("WebSocket base URL must use WS or WSS.")
        if not math.isfinite(self.request_timeout_seconds) or self.request_timeout_seconds <= 0:
            raise DomainValidationError("Request timeout must be finite and greater than zero.")
        if self.max_retries < 0:
            raise DomainValidationError("Maximum retries cannot be negative.")
        if not math.isfinite(self.retry_backoff_seconds) or self.retry_backoff_seconds < 0:
            raise DomainValidationError("Retry backoff must be finite and non-negative.")
        if self.max_concurrent_requests < 1:
            raise DomainValidationError("At least one concurrent request slot is required.")
        if not math.isfinite(self.requests_per_second) or self.requests_per_second <= 0:
            raise DomainValidationError("Requests per second must be finite and greater than zero.")
        if (
            not math.isfinite(self.websocket_reconnect_seconds)
            or self.websocket_reconnect_seconds <= 0
        ):
            raise DomainValidationError(
                "WebSocket reconnect delay must be finite and greater than zero."
            )
        if not self.sqlite_database_path.strip():
            raise DomainValidationError("SQLite database path cannot be empty.")

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> MarketIntelligenceConfig:
        """Create market-data configuration from an explicit environment map."""
        try:
            return cls(
                rest_base_url=environ.get(
                    "BINANCE_REST_BASE_URL", "https://api.binance.com"
                ),
                websocket_base_url=environ.get(
                    "BINANCE_WS_BASE_URL", "wss://stream.binance.com:9443"
                ),
                request_timeout_seconds=float(environ.get("MARKET_DATA_TIMEOUT_SECONDS", "12")),
                max_retries=int(environ.get("MARKET_DATA_MAX_RETRIES", "3")),
                retry_backoff_seconds=float(
                    environ.get("MARKET_DATA_RETRY_BACKOFF_SECONDS", "0.5")
                ),
                max_concurrent_requests=int(
                    environ.get("MARKET_DATA_MAX_CONCURRENCY", "5")
                ),
                requests_per_second=float(
                    environ.get("MARKET_DATA_REQUESTS_PER_SECOND", "5")
                ),
                websocket_reconnect_seconds=float(
                    environ.get("MARKET_DATA_WS_RECONNECT_SECONDS", "1")
                ),
                sqlite_database_path=environ.get(
                    "MARKET_DATA_DATABASE_PATH", "data/market_data.sqlite3"
                ),
            )
        except ValueError as exc:
            raise DomainValidationError(
                "Market-data environment contains an invalid numeric setting."
            ) from exc


@dataclass(frozen=True, slots=True)
class ExchangeCapabilities:
    """Describes the market products and data facilities an adapter supports."""

    exchange_id: str
    market_types: tuple[str, ...]
    product_types: tuple[str, ...]
    public_tickers: bool
    historical_ohlcv: bool
    order_book: bool
    websocket_tickers: bool
    authenticated_data: bool = False

    def __post_init__(self) -> None:
        if not self.exchange_id.strip():
            raise DomainValidationError("Exchange capability identifier cannot be empty.")
        if not self.market_types:
            raise DomainValidationError("Exchange must declare at least one market type.")
        if not self.product_types:
            raise DomainValidationError("Exchange must declare at least one product type.")


class MarketExchangeAdapter(MarketDataSource, Protocol):
    """Extended market-data adapter contract used by this subsystem."""

    @property
    def capabilities(self) -> ExchangeCapabilities:
        """Capabilities exposed by the adapter."""

    async def list_instruments(
        self,
        market_type: str | None = None,
        *,
        capture_raw: bool = True,
    ) -> Sequence[Instrument]:
        """Discover instruments and optionally archive the source catalogue."""

    async def get_ticker(
        self,
        instrument: Instrument,
        *,
        capture_raw: bool = True,
    ) -> MarketTicker:
        """Retrieve a ticker and optionally archive the raw provider response."""

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
        *,
        capture_raw: bool = True,
    ) -> Sequence[Candle]:
        """Return normalised OHLCV candles."""

    async def get_order_book(
        self,
        instrument: Instrument,
        limit: int = 20,
        *,
        capture_raw: bool = True,
    ) -> OrderBookSnapshot:
        """Return a normalised level-two order-book snapshot."""

    async def fetch_historical_candles(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime,
        end_time: datetime | None = None,
        max_candles: int | None = None,
        page_size: int = 1000,
        *,
        capture_raw: bool = True,
    ) -> tuple[Candle, ...]:
        """Fetch a bounded historical candle range using provider pagination."""

    async def close(self) -> None:
        """Release adapter resources."""


# =============================================================================
# 3. Market-data domain models
# =============================================================================


@dataclass(frozen=True, slots=True)
class Candle:
    """Normalised OHLCV candle. Price and volume values use Decimal."""

    instrument: Instrument
    timeframe: str
    open_time: datetime
    close_time: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    base_volume: Decimal
    quote_volume: Decimal | None = None
    trade_count: int | None = None
    taker_buy_base_volume: Decimal | None = None

    def __post_init__(self) -> None:
        _timeframe_duration(self.timeframe)
        if self.open_time.tzinfo is None or self.open_time.utcoffset() is None:
            raise DomainValidationError("Candle open_time must be timezone-aware.")
        if self.close_time.tzinfo is None or self.close_time.utcoffset() is None:
            raise DomainValidationError("Candle close_time must be timezone-aware.")
        open_time = self.open_time.astimezone(UTC)
        close_time = self.close_time.astimezone(UTC)
        if close_time < open_time:
            raise DomainValidationError("Candle close_time cannot precede open_time.")
        object.__setattr__(self, "open_time", open_time)
        object.__setattr__(self, "close_time", close_time)

        for name in ("open", "high", "low", "close"):
            value = getattr(self, name)
            if not isinstance(value, Decimal) or not value.is_finite() or value <= _ZERO:
                raise DomainValidationError(f"Candle {name} must be a positive Decimal.")
        if self.high < max(self.open, self.close, self.low):
            raise DomainValidationError("Candle high is inconsistent with OHLC values.")
        if self.low > min(self.open, self.close, self.high):
            raise DomainValidationError("Candle low is inconsistent with OHLC values.")
        if not self.base_volume.is_finite() or self.base_volume < _ZERO:
            raise DomainValidationError("Candle base_volume must be non-negative.")
        if self.quote_volume is not None:
            if not self.quote_volume.is_finite() or self.quote_volume < _ZERO:
                raise DomainValidationError("Candle quote_volume must be non-negative.")
        if self.trade_count is not None and self.trade_count < 0:
            raise DomainValidationError("Candle trade_count cannot be negative.")
        if self.taker_buy_base_volume is not None:
            if (
                not self.taker_buy_base_volume.is_finite()
                or self.taker_buy_base_volume < _ZERO
            ):
                raise DomainValidationError(
                    "Candle taker_buy_base_volume must be non-negative."
                )


@dataclass(frozen=True, slots=True)
class OrderBookLevel:
    price: Decimal
    quantity: Decimal

    def __post_init__(self) -> None:
        if not self.price.is_finite() or self.price <= _ZERO:
            raise DomainValidationError("Order-book price must be positive.")
        if not self.quantity.is_finite() or self.quantity < _ZERO:
            raise DomainValidationError("Order-book quantity must be non-negative.")


@dataclass(frozen=True, slots=True)
class OrderBookSnapshot:
    instrument: Instrument
    observed_at: datetime
    bids: tuple[OrderBookLevel, ...]
    asks: tuple[OrderBookLevel, ...]

    def __post_init__(self) -> None:
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise DomainValidationError("Order-book timestamp must be timezone-aware.")
        object.__setattr__(self, "observed_at", self.observed_at.astimezone(UTC))
        if not self.bids or not self.asks:
            raise DomainValidationError("Order book must contain at least one bid and ask.")
        if self.best_bid >= self.best_ask:
            raise DomainValidationError("Order-book best bid must be below best ask.")

    @property
    def best_bid(self) -> Decimal:
        return max(level.price for level in self.bids)

    @property
    def best_ask(self) -> Decimal:
        return min(level.price for level in self.asks)

    @property
    def spread_percent(self) -> Decimal:
        midpoint = (self.best_bid + self.best_ask) / Decimal("2")
        return ((self.best_ask - self.best_bid) / midpoint) * _HUNDRED

    @property
    def quantity_imbalance(self) -> Decimal:
        bid_quantity = sum((level.quantity for level in self.bids), start=_ZERO)
        ask_quantity = sum((level.quantity for level in self.asks), start=_ZERO)
        total = bid_quantity + ask_quantity
        if total == _ZERO:
            return _ZERO
        return (bid_quantity - ask_quantity) / total


@dataclass(frozen=True, slots=True)
class DataQualityIssue:
    code: str
    message: str
    severity: str = "warning"


@dataclass(frozen=True, slots=True)
class DataQualityReport:
    instrument: Instrument
    timeframe: str
    record_count: int
    missing_intervals: int
    duplicate_timestamps: int
    out_of_order_records: int
    score: Decimal
    is_valid: bool
    issues: tuple[DataQualityIssue, ...]
    partial_candles: int = 0


@dataclass(frozen=True, slots=True)
class HistoricalBackfillSeriesResult:
    """Outcome of one instrument/timeframe historical backfill request."""

    instrument: Instrument
    timeframe: str
    requested_start_time: datetime
    requested_end_time: datetime
    received_count: int
    persisted_count: int
    data_quality: DataQualityReport | None
    first_candle_open_time: datetime | None
    last_candle_close_time: datetime | None
    truncated_by_limit: bool
    error: str | None = None

    @property
    def request_succeeded(self) -> bool:
        """Whether retrieval and persistence completed without an exception."""
        return self.error is None

    @property
    def is_usable(self) -> bool:
        """Whether the stored series is non-empty, ordered and gap-free."""
        return (
            self.request_succeeded
            and self.data_quality is not None
            and self.data_quality.is_valid
            and self.data_quality.record_count > 0
            and self.data_quality.missing_intervals == 0
            and self.data_quality.partial_candles == 0
        )


@dataclass(frozen=True, slots=True)
class HistoricalBackfillReport:
    """Aggregate result for a bounded multi-instrument historical collection run."""

    exchange_id: str
    requested_start_time: datetime
    requested_end_time: datetime
    timeframes: tuple[str, ...]
    results: tuple[HistoricalBackfillSeriesResult, ...]
    started_at: datetime
    completed_at: datetime

    @property
    def series_count(self) -> int:
        return len(self.results)

    @property
    def successful_series(self) -> int:
        return sum(result.request_succeeded for result in self.results)

    @property
    def failed_series(self) -> int:
        return sum(not result.request_succeeded for result in self.results)

    @property
    def usable_series(self) -> int:
        return sum(result.is_usable for result in self.results)

    @property
    def received_candles(self) -> int:
        return sum(result.received_count for result in self.results)

    @property
    def persisted_candles(self) -> int:
        return sum(result.persisted_count for result in self.results)


@dataclass(frozen=True, slots=True)
class HistoricalCoverageGap:
    """A contiguous run of expected candle openings absent from local storage."""

    start_open_time: datetime
    end_open_time: datetime
    missing_candle_count: int


@dataclass(frozen=True, slots=True)
class HistoricalCoverageReport:
    """Expected-versus-stored coverage for one instrument and timeframe."""

    instrument: Instrument
    timeframe: str
    requested_start_time: datetime
    requested_end_time: datetime
    expected_candle_count: int
    stored_candle_count: int
    missing_candle_count: int
    unexpected_candle_count: int
    coverage_percent: Decimal
    first_expected_open_time: datetime
    last_expected_open_time: datetime
    first_stored_open_time: datetime | None
    last_stored_open_time: datetime | None
    missing_ranges: tuple[HistoricalCoverageGap, ...]
    data_quality: DataQualityReport

    @property
    def is_complete(self) -> bool:
        """Whether every expected candle is stored and the returned series is sound."""
        return (
            self.expected_candle_count > 0
            and self.missing_candle_count == 0
            and self.unexpected_candle_count == 0
            and self.data_quality.is_valid
            and self.data_quality.missing_intervals == 0
            and self.data_quality.partial_candles == 0
            and self.data_quality.duplicate_timestamps == 0
            and self.data_quality.out_of_order_records == 0
        )


@dataclass(frozen=True, slots=True)
class HistoricalSyncSeriesResult:
    """Resume-safe synchronization result for one instrument/timeframe."""

    instrument: Instrument
    timeframe: str
    coverage_before: HistoricalCoverageReport
    coverage_after: HistoricalCoverageReport
    received_count: int
    persisted_count: int
    pages_persisted: int
    truncated_by_limit: bool
    error: str | None = None

    @property
    def is_complete(self) -> bool:
        return self.error is None and self.coverage_after.is_complete


@dataclass(frozen=True, slots=True)
class HistoricalSyncReport:
    """Aggregate result for a bounded multi-series incremental synchronization."""

    exchange_id: str
    requested_start_time: datetime
    requested_end_time: datetime
    timeframes: tuple[str, ...]
    results: tuple[HistoricalSyncSeriesResult, ...]
    started_at: datetime
    completed_at: datetime

    @property
    def series_count(self) -> int:
        return len(self.results)

    @property
    def complete_series(self) -> int:
        return sum(result.is_complete for result in self.results)

    @property
    def failed_series(self) -> int:
        return sum(result.error is not None for result in self.results)

    @property
    def incomplete_series(self) -> int:
        return sum(not result.is_complete for result in self.results)

    @property
    def received_candles(self) -> int:
        return sum(result.received_count for result in self.results)

    @property
    def persisted_candles(self) -> int:
        return sum(result.persisted_count for result in self.results)

    @property
    def persisted_pages(self) -> int:
        return sum(result.pages_persisted for result in self.results)


class TrendRegime(StrEnum):
    """Stable string values for trend classification."""

    BULLISH = "bullish"
    BEARISH = "bearish"
    SIDEWAYS = "sideways"
    UNKNOWN = "unknown"


class VolatilityRegime(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class MarketFeatureSet:
    instrument: Instrument
    timeframe: str
    as_of: datetime
    latest_close: Decimal
    return_1: Decimal | None
    return_3: Decimal | None
    sma_5: Decimal | None
    sma_20: Decimal | None
    rsi_14: Decimal | None
    atr_14: Decimal | None
    realised_volatility_20: Decimal | None
    volume_ratio_20: Decimal | None
    latest_spread_percent: Decimal | None = None
    order_book_imbalance: Decimal | None = None


@dataclass(frozen=True, slots=True)
class MarketContext:
    instrument: Instrument
    timeframe: str
    as_of: datetime
    trend_regime: TrendRegime
    volatility_regime: VolatilityRegime
    trend_strength: Decimal | None
    confidence: Decimal


@dataclass(frozen=True, slots=True)
class MarketAnalysis:
    instrument: Instrument
    timeframe: str
    quality: DataQualityReport
    features: MarketFeatureSet
    context: MarketContext


# =============================================================================
# 4. Request pacing and Binance Spot adapter
# =============================================================================


class AsyncRequestPacer:
    """Bounds concurrent HTTP calls and spaces request starts."""

    def __init__(self, max_concurrent_requests: int, requests_per_second: float) -> None:
        if max_concurrent_requests < 1 or requests_per_second <= 0:
            raise DomainValidationError("Invalid request pacing configuration.")
        self._semaphore = asyncio.Semaphore(max_concurrent_requests)
        self._minimum_interval = 1.0 / requests_per_second
        self._lock = asyncio.Lock()
        self._last_request_started = 0.0

    @asynccontextmanager
    async def request_slot(self) -> AsyncIterator[None]:
        async with self._semaphore:
            async with self._lock:
                loop = asyncio.get_running_loop()
                now = loop.time()
                wait_seconds = self._minimum_interval - (now - self._last_request_started)
                if wait_seconds > 0:
                    await asyncio.sleep(wait_seconds)
                self._last_request_started = loop.time()
            yield


class BinanceSpotAdapter:
    """Read-only Binance Spot adapter for public market information.

    No trading endpoint is exposed by this adapter. Spot instruments advertise
    long/buy capability but not short-selling capability. Private API keys are
    not required for these public market-data endpoints.
    """

    exchange_id = "binance"

    def __init__(
        self,
        config: MarketIntelligenceConfig | None = None,
        client: httpx.AsyncClient | None = None,
        logger: logging.Logger | None = None,
        raw_event_repository: RawMarketDataRepository | None = None,
    ) -> None:
        self._config = config or MarketIntelligenceConfig()
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            base_url=self._config.rest_base_url.rstrip("/"),
            timeout=httpx.Timeout(self._config.request_timeout_seconds),
            headers={"User-Agent": "crypto-ai-trader/0.1"},
        )
        self._pacer = AsyncRequestPacer(
            self._config.max_concurrent_requests,
            self._config.requests_per_second,
        )
        self._logger = logger or logging.getLogger("crypto_trader.market.binance")
        self._raw_event_repository = raw_event_repository
        self._closed = False

    @property
    def capabilities(self) -> ExchangeCapabilities:
        return ExchangeCapabilities(
            exchange_id=self.exchange_id,
            market_types=("crypto",),
            product_types=("spot",),
            public_tickers=True,
            historical_ohlcv=True,
            order_book=True,
            websocket_tickers=True,
            authenticated_data=False,
        )

    async def __aenter__(self) -> BinanceSpotAdapter:
        return self

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> None:
        await self.close()

    async def close(self) -> None:
        if not self._closed and self._owns_client:
            await self._client.aclose()
        self._closed = True

    async def _request_json(
        self,
        endpoint: str,
        params: Mapping[str, str | int] | None = None,
        *,
        event_type: str | None = None,
        instrument: Instrument | None = None,
        capture_raw: bool = True,
    ) -> Any:
        if self._closed:
            raise ExchangeAdapterError("Binance adapter is closed.")

        request_event_id = uuid4().hex
        last_error: Exception | None = None
        for attempt in range(self._config.max_retries + 1):
            try:
                async with self._pacer.request_slot():
                    response = await self._client.get(endpoint, params=params)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                if attempt >= self._config.max_retries:
                    break
                await asyncio.sleep(self._config.retry_backoff_seconds * (2**attempt))
                continue

            if response.status_code in {418, 429}:
                retry_after = response.headers.get("Retry-After")
                delay = self._config.retry_backoff_seconds * (2**attempt)
                if retry_after is not None:
                    try:
                        delay = max(delay, float(retry_after))
                    except ValueError:
                        pass
                if attempt >= self._config.max_retries:
                    raise ExchangeRateLimitError(
                        f"Binance rate-limited a public data request (HTTP {response.status_code})."
                    )
                await asyncio.sleep(min(delay, 30.0))
                continue

            if response.status_code in _TRANSIENT_HTTP_STATUSES:
                if attempt >= self._config.max_retries:
                    raise ExchangeAdapterError(
                        f"Binance temporary server error (HTTP {response.status_code})."
                    )
                await asyncio.sleep(self._config.retry_backoff_seconds * (2**attempt))
                continue

            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise ExchangeAdapterError(
                    f"Binance rejected a public data request (HTTP {response.status_code})."
                ) from exc

            try:
                payload = response.json()
            except ValueError as exc:
                raise MarketDataNormalizationError(
                    "Binance returned a response that was not valid JSON."
                ) from exc

            if isinstance(payload, dict) and "code" in payload and "msg" in payload:
                raise ExchangeAdapterError(
                    f"Binance API error {payload.get('code')}: {payload.get('msg')}"
                )

            if (
                capture_raw
                and event_type is not None
                and self._raw_event_repository is not None
            ):
                event_time_value: object | None = None
                sequence_value: object | None = None
                if isinstance(payload, dict):
                    for key in ("E", "eventTime", "closeTime", "serverTime"):
                        if payload.get(key) is not None:
                            event_time_value = payload[key]
                            break
                    for key in ("u", "lastUpdateId"):
                        if payload.get(key) is not None:
                            sequence_value = payload[key]
                            break
                event_time = (
                    _utc_from_milliseconds(event_time_value, "provider event time")
                    if event_time_value is not None
                    else None
                )
                if sequence_value is None:
                    source_sequence = None
                elif isinstance(sequence_value, (int, str)) and not isinstance(
                    sequence_value, bool
                ):
                    try:
                        source_sequence = int(sequence_value)
                    except ValueError as exc:
                        raise MarketDataNormalizationError(
                            "Binance returned an invalid source sequence."
                        ) from exc
                else:
                    raise MarketDataNormalizationError(
                        "Binance returned an invalid source sequence."
                    )
                await self._raw_event_repository.append_event(
                    RawMarketDataEvent(
                        event_type=event_type,
                        raw_payload=response.content,
                        provenance=MarketDataProvenance(
                            source_id="binance.spot.rest",
                            adapter_version="binance-spot-public/1",
                            schema_version=1,
                            received_at=datetime.now(UTC),
                            event_time=event_time,
                            source_event_id=request_event_id,
                            source_sequence=source_sequence,
                            venue_id="binance",
                            native_instrument_id=(
                                _binance_symbol(instrument) if instrument is not None else None
                            ),
                        ),
                        instrument=instrument,
                    )
                )
            return payload

        raise ExchangeAdapterError("Binance request failed after retry attempts.") from last_error

    async def list_instruments(
        self,
        market_type: str | None = None,
        *,
        capture_raw: bool = True,
    ) -> Sequence[Instrument]:
        if market_type is not None and market_type.lower() != "crypto":
            return ()
        payload = await self._request_json(
            "/api/v3/exchangeInfo",
            event_type="instrument_catalog_snapshot",
            capture_raw=capture_raw,
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("symbols"), list):
            raise MarketDataNormalizationError("Binance exchangeInfo response is malformed.")

        instruments: list[Instrument] = []
        for item in payload["symbols"]:
            if not isinstance(item, dict):
                continue
            if not item.get("isSpotTradingAllowed", True):
                continue
            base_asset = str(item.get("baseAsset", "")).upper()
            quote_asset = str(item.get("quoteAsset", "")).upper()
            exchange_symbol = str(item.get("symbol", "")).upper()
            if not base_asset or not quote_asset or not exchange_symbol:
                continue

            filters = {
                str(exchange_filter.get("filterType")): exchange_filter
                for exchange_filter in item.get("filters", [])
                if isinstance(exchange_filter, dict)
            }
            lot_filter = filters.get("LOT_SIZE", {})
            price_filter = filters.get("PRICE_FILTER", {})
            notional_filter = filters.get("NOTIONAL", filters.get("MIN_NOTIONAL", {}))
            min_quantity = _optional_positive_decimal(
                lot_filter.get("minQty", "0"), "minQty"
            )
            min_notional = _optional_positive_decimal(
                notional_filter.get("minNotional", "0"), "minNotional"
            )
            quantity_increment = _optional_positive_decimal(
                lot_filter.get("stepSize", "0"), "stepSize"
            )
            price_increment = _optional_positive_decimal(
                price_filter.get("tickSize", "0"), "tickSize"
            )

            instruments.append(
                Instrument(
                    exchange_id=self.exchange_id,
                    symbol=f"{base_asset}/{quote_asset}",
                    base_asset=base_asset,
                    quote_asset=quote_asset,
                    market_type="crypto",
                    product_type="spot",
                    supports_long=True,
                    supports_short=False,
                    is_active=str(item.get("status", "")).upper() == "TRADING",
                    min_quantity=min_quantity,
                    min_notional=min_notional,
                    price_increment=price_increment,
                    quantity_increment=quantity_increment,
                )
            )
        return tuple(instruments)

    async def get_ticker(
        self,
        instrument: Instrument,
        *,
        capture_raw: bool = True,
    ) -> MarketTicker:
        symbol = _binance_symbol(instrument)
        payload = await self._request_json(
            "/api/v3/ticker/24hr",
            {"symbol": symbol},
            event_type="ticker_24h_snapshot",
            instrument=instrument,
            capture_raw=capture_raw,
        )
        if not isinstance(payload, dict):
            raise MarketDataNormalizationError("Binance ticker response is malformed.")
        observed_value = payload.get("closeTime", payload.get("E"))
        if observed_value is None:
            raise MarketDataNormalizationError("Binance ticker response has no timestamp.")
        return MarketTicker(
            instrument=instrument,
            observed_at=_utc_from_milliseconds(observed_value, "ticker time"),
            last_price=_decimal(payload.get("lastPrice"), "lastPrice"),
            bid_price=_optional_positive_decimal(payload.get("bidPrice", "0"), "bidPrice"),
            ask_price=_optional_positive_decimal(payload.get("askPrice", "0"), "askPrice"),
            base_volume_24h=_decimal(payload.get("volume", "0"), "volume"),
            quote_volume_24h=_decimal(payload.get("quoteVolume", "0"), "quoteVolume"),
        )

    async def get_order_book(
        self,
        instrument: Instrument,
        limit: int = 20,
        *,
        capture_raw: bool = True,
    ) -> OrderBookSnapshot:
        if limit < 5 or limit > 5000:
            raise DomainValidationError("Order-book limit must be between 5 and 5000.")
        payload = await self._request_json(
            "/api/v3/depth",
            {"symbol": _binance_symbol(instrument), "limit": limit},
            event_type="order_book_snapshot",
            instrument=instrument,
            capture_raw=capture_raw,
        )
        if not isinstance(payload, dict):
            raise MarketDataNormalizationError("Binance depth response is malformed.")
        bids = payload.get("bids")
        asks = payload.get("asks")
        if not isinstance(bids, list) or not isinstance(asks, list):
            raise MarketDataNormalizationError("Binance depth response has invalid levels.")

        bid_levels = tuple(
            OrderBookLevel(_decimal(level[0], "bid price"), _decimal(level[1], "bid quantity"))
            for level in bids
            if isinstance(level, list) and len(level) >= 2
        )
        ask_levels = tuple(
            OrderBookLevel(_decimal(level[0], "ask price"), _decimal(level[1], "ask quantity"))
            for level in asks
            if isinstance(level, list) and len(level) >= 2
        )
        return OrderBookSnapshot(
            instrument=instrument,
            observed_at=datetime.now(UTC),
            bids=bid_levels,
            asks=ask_levels,
        )

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
        *,
        capture_raw: bool = True,
    ) -> Sequence[Candle]:
        _timeframe_duration(timeframe)
        if limit < 1 or limit > 1000:
            raise DomainValidationError("A single Binance kline request must use limit 1–1000.")
        if start_time is not None and end_time is not None:
            if _to_milliseconds(start_time, "start_time") >= _to_milliseconds(
                end_time, "end_time"
            ):
                raise DomainValidationError("start_time must be earlier than end_time.")

        params: dict[str, str | int] = {
            "symbol": _binance_symbol(instrument),
            "interval": timeframe,
            "limit": limit,
        }
        if start_time is not None:
            params["startTime"] = _to_milliseconds(start_time, "start_time")
        if end_time is not None:
            params["endTime"] = _to_milliseconds(end_time, "end_time")

        payload = await self._request_json(
            "/api/v3/klines",
            params,
            event_type="historical_candle_page",
            instrument=instrument,
            capture_raw=capture_raw,
        )
        if not isinstance(payload, list):
            raise MarketDataNormalizationError("Binance kline response is malformed.")

        candles: list[Candle] = []
        for item in payload:
            if not isinstance(item, list) or len(item) < 11:
                raise MarketDataNormalizationError("Binance returned a malformed kline row.")
            candles.append(
                Candle(
                    instrument=instrument,
                    timeframe=timeframe,
                    open_time=_utc_from_milliseconds(item[0], "kline open time"),
                    close_time=_utc_from_milliseconds(item[6], "kline close time"),
                    open=_decimal(item[1], "open"),
                    high=_decimal(item[2], "high"),
                    low=_decimal(item[3], "low"),
                    close=_decimal(item[4], "close"),
                    base_volume=_decimal(item[5], "base volume"),
                    quote_volume=_decimal(item[7], "quote volume"),
                    trade_count=int(item[8]),
                    taker_buy_base_volume=_decimal(item[9], "taker buy base volume"),
                )
            )
        return tuple(candles)

    async def fetch_historical_candles(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime,
        end_time: datetime | None = None,
        max_candles: int | None = None,
        page_size: int = 1000,
        *,
        capture_raw: bool = True,
    ) -> tuple[Candle, ...]:
        """Page through historical candles without imposing an asset limit."""
        _timeframe_duration(timeframe)
        cursor = _to_milliseconds(start_time, "start_time")
        end_ms = _to_milliseconds(end_time, "end_time") if end_time else None
        if end_ms is not None and cursor >= end_ms:
            raise DomainValidationError("start_time must be earlier than end_time.")
        if max_candles is not None and max_candles < 1:
            raise DomainValidationError("max_candles must be positive when supplied.")
        if page_size < 1 or page_size > 1000:
            raise DomainValidationError("page_size must be between 1 and 1000.")

        output: list[Candle] = []
        while True:
            page = await self.get_ohlcv(
                instrument,
                timeframe,
                start_time=datetime.fromtimestamp(cursor / 1000, tz=UTC),
                end_time=end_time,
                limit=page_size,
            )
            if not page:
                break
            output.extend(
                candle
                for candle in page
                if candle.open_time.timestamp() * 1000 >= cursor
            )
            if max_candles is not None and len(output) >= max_candles:
                output = output[:max_candles]
                break
            next_cursor = int(page[-1].close_time.timestamp() * 1000) + 1
            if next_cursor <= cursor:
                raise MarketDataNormalizationError(
                    "Historical pagination did not advance; refusing an infinite loop."
                )
            cursor = next_cursor
            if len(page) < page_size:
                break
            if end_ms is not None and cursor >= end_ms:
                break
        return tuple(output)

    async def stream_ticker(
        self,
        instrument: Instrument,
        reconnect: bool = True,
        *,
        capture_raw: bool = True,
    ) -> AsyncIterator[MarketTicker]:
        """Stream one instrument's 24-hour ticker, reconnecting when requested.

        The caller controls how many instrument streams are active. This avoids
        silently subscribing the local PC to every discovered market at once.
        """
        symbol = _binance_symbol(instrument).lower()
        endpoint = f"{self._config.websocket_base_url.rstrip('/')}/ws/{symbol}@ticker"
        while True:
            try:
                async with websockets.connect(
                    endpoint,
                    ping_interval=20,
                    ping_timeout=20,
                    close_timeout=5,
                    max_queue=32,
                ) as connection:
                    async for raw_message in connection:
                        try:
                            payload = json.loads(raw_message)
                        except (json.JSONDecodeError, TypeError) as exc:
                            raise MarketDataNormalizationError(
                                "Binance WebSocket sent invalid JSON."
                            ) from exc
                        if not isinstance(payload, dict):
                            continue
                        event_time = payload.get("E")
                        if event_time is None:
                            continue
                        event_timestamp = _utc_from_milliseconds(
                            event_time, "WebSocket event time"
                        )
                        if capture_raw and self._raw_event_repository is not None:
                            await self._raw_event_repository.append_event(
                                RawMarketDataEvent(
                                    event_type="ticker_24h_stream",
                                    raw_payload=(
                                        raw_message.encode("utf-8")
                                        if isinstance(raw_message, str)
                                        else bytes(raw_message)
                                    ),
                                    provenance=MarketDataProvenance(
                                        source_id="binance.spot.websocket",
                                        adapter_version="binance-spot-public/1",
                                        schema_version=1,
                                        received_at=datetime.now(UTC),
                                        event_time=event_timestamp,
                                        venue_id="binance",
                                        native_instrument_id=_binance_symbol(instrument),
                                    ),
                                    instrument=instrument,
                                )
                            )
                        yield MarketTicker(
                            instrument=instrument,
                            observed_at=event_timestamp,
                            last_price=_decimal(payload.get("c"), "last price"),
                            bid_price=_optional_positive_decimal(payload.get("b", "0"), "bid"),
                            ask_price=_optional_positive_decimal(payload.get("a", "0"), "ask"),
                            base_volume_24h=_decimal(payload.get("v", "0"), "base volume"),
                            quote_volume_24h=_decimal(payload.get("q", "0"), "quote volume"),
                        )
                if not reconnect:
                    raise ExchangeAdapterError("Binance ticker stream closed cleanly.")
                self._logger.warning(
                    "Binance ticker stream ended for %s; reconnecting.",
                    instrument.symbol,
                )
                await asyncio.sleep(self._config.websocket_reconnect_seconds)
            except asyncio.CancelledError:
                raise
            except (
                OSError,
                TimeoutError,
                websockets.exceptions.ConnectionClosed,
            ) as exc:
                if not reconnect:
                    raise ExchangeAdapterError(
                        "Binance WebSocket connection closed."
                    ) from exc
                self._logger.warning(
                    "Binance ticker stream disconnected for %s; reconnecting.", instrument.symbol
                )
                await asyncio.sleep(self._config.websocket_reconnect_seconds)


# =============================================================================
# 5. Exchange registry and adapter selection
# =============================================================================


class ExchangeAdapterRegistry:
    """Registry for compatible market-data adapters.

    The first release registers Binance Spot. Additional exchanges can be
    installed later without changing feature or storage code.
    """

    def __init__(self) -> None:
        self._adapters: dict[str, MarketExchangeAdapter] = {}

    def register(self, adapter: MarketExchangeAdapter) -> None:
        exchange_id = adapter.exchange_id.strip().lower()
        if not exchange_id:
            raise DomainValidationError("Adapter exchange_id cannot be empty.")
        if adapter.capabilities.exchange_id.lower() != exchange_id:
            raise DomainValidationError("Adapter ID and capability ID must match.")
        self._adapters[exchange_id] = adapter

    def get(self, exchange_id: str) -> MarketExchangeAdapter:
        key = exchange_id.strip().lower()
        try:
            return self._adapters[key]
        except KeyError as exc:
            raise ExchangeAdapterError(f"No market-data adapter registered for {key!r}.") from exc

    def select(
        self,
        market_type: str = "crypto",
        preferred_exchange: str | None = None,
        require_historical_ohlcv: bool = False,
    ) -> MarketExchangeAdapter:
        """Select a registered adapter by capability, preferring the configured exchange."""
        candidates = list(self._adapters.values())
        if preferred_exchange:
            preferred = preferred_exchange.strip().lower()
            candidates.sort(key=lambda item: item.exchange_id != preferred)
        for adapter in candidates:
            capabilities = adapter.capabilities
            if market_type not in capabilities.market_types:
                continue
            if require_historical_ohlcv and not capabilities.historical_ohlcv:
                continue
            return adapter
        raise ExchangeAdapterError(
            f"No registered adapter supports market type {market_type!r} "
            "with the requested capabilities."
        )

    @property
    def exchange_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._adapters))


# =============================================================================
# 6. Local historical market-data repository
# =============================================================================


class HistoricalMarketDataRepository(MarketDataRepository, RawMarketDataRepository, Protocol):
    """Extended persistence port for ticker and historical candle storage."""

    async def save_candles(self, candles: Sequence[Candle]) -> None:
        """Persist a sequence of normalised candles."""

    async def get_candles(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int | None = None,
    ) -> tuple[Candle, ...]:
        """Read a time-bounded sequence of normalised candles."""

    async def close(self) -> None:
        """Release repository resources."""


class SQLiteMarketDataStore(HistoricalMarketDataRepository):
    """Lightweight local ticker and OHLCV persistence.

    SQLite is used for the initial PC-first release to avoid requiring a
    database server. The class keeps a repository-shaped API so a future
    PostgreSQL implementation can replace it without changing callers.
    """

    def __init__(self, database_path: str | Path = "data/market_data.sqlite3") -> None:
        self._database_path = str(database_path)
        if self._database_path != ":memory:":
            Path(self._database_path).parent.mkdir(parents=True, exist_ok=True)
        try:
            self._connection = sqlite3.connect(
                self._database_path,
                check_same_thread=False,
                timeout=10.0,
            )
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA busy_timeout = 10000")
            if self._database_path != ":memory:":
                self._connection.execute("PRAGMA journal_mode = WAL")
            self._create_schema()
        except sqlite3.Error as exc:
            raise MarketDataStoreError(
                "Could not initialise the local market-data database."
            ) from exc
        self._lock = threading.RLock()
        self._closed = False

    def _create_schema(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS market_tickers (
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
            );

            CREATE TABLE IF NOT EXISTS market_candles (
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
                PRIMARY KEY (
                    exchange_id, market_type, product_type, symbol,
                    timeframe, open_time_ms
                )
            );

            CREATE TABLE IF NOT EXISTS market_data_events (
                event_id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                venue_id TEXT,
                event_time_ms INTEGER,
                received_at_ms INTEGER NOT NULL,
                source_event_id TEXT,
                source_sequence INTEGER,
                schema_version INTEGER NOT NULL,
                adapter_version TEXT NOT NULL,
                native_instrument_id TEXT,
                exchange_id TEXT,
                market_type TEXT,
                product_type TEXT,
                symbol TEXT,
                base_asset TEXT,
                quote_asset TEXT,
                supports_long INTEGER,
                supports_short INTEGER,
                is_active INTEGER,
                content_type TEXT NOT NULL,
                payload_sha256 TEXT NOT NULL,
                raw_payload BLOB NOT NULL,
                persisted_at_ms INTEGER NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_market_events_source_time
                ON market_data_events (source_id, received_at_ms, event_id);
            CREATE INDEX IF NOT EXISTS idx_market_events_instrument_time
                ON market_data_events (
                    exchange_id, market_type, product_type, symbol,
                    received_at_ms
                );
            """
        )

        ticker_info = self._connection.execute(
            "PRAGMA table_info(market_tickers)"
        ).fetchall()
        ticker_primary_key = {
            str(row["name"]) for row in ticker_info if int(row["pk"]) > 0
        }
        required_ticker_key = {
            "exchange_id",
            "market_type",
            "product_type",
            "symbol",
            "observed_at_ms",
        }
        if not required_ticker_key.issubset(ticker_primary_key):
            with self._connection:
                self._connection.execute("DROP INDEX IF EXISTS idx_tickers_latest")
                self._connection.execute(
                    "ALTER TABLE market_tickers RENAME TO market_tickers_legacy"
                )
                self._connection.execute(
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
                            exchange_id, market_type, product_type, symbol,
                            observed_at_ms
                        )
                    )
                    """
                )
                self._connection.execute(
                    """
                    INSERT INTO market_tickers (
                        exchange_id, symbol, base_asset, quote_asset, market_type,
                        product_type, supports_long, supports_short, is_active,
                        observed_at_ms, last_price, bid_price, ask_price,
                        base_volume_24h, quote_volume_24h
                    )
                    SELECT
                        exchange_id, symbol, base_asset, quote_asset, market_type,
                        product_type, supports_long, supports_short, is_active,
                        observed_at_ms, last_price, bid_price, ask_price,
                        base_volume_24h, quote_volume_24h
                    FROM market_tickers_legacy
                    """
                )
                self._connection.execute("DROP TABLE market_tickers_legacy")

        candle_info = self._connection.execute(
            "PRAGMA table_info(market_candles)"
        ).fetchall()
        candle_primary_key = {
            str(row["name"]) for row in candle_info if int(row["pk"]) > 0
        }
        required_candle_key = {
            "exchange_id",
            "market_type",
            "product_type",
            "symbol",
            "timeframe",
            "open_time_ms",
        }
        if not required_candle_key.issubset(candle_primary_key):
            with self._connection:
                self._connection.execute("DROP INDEX IF EXISTS idx_candles_range")
                self._connection.execute(
                    "ALTER TABLE market_candles RENAME TO market_candles_legacy"
                )
                self._connection.execute(
                    """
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
                        PRIMARY KEY (
                            exchange_id, market_type, product_type, symbol,
                            timeframe, open_time_ms
                        )
                    )
                    """
                )
                self._connection.execute(
                    """
                    INSERT INTO market_candles (
                        exchange_id, market_type, product_type, symbol, timeframe,
                        open_time_ms, close_time_ms, open, high, low, close,
                        base_volume, quote_volume, trade_count, taker_buy_base_volume
                    )
                    SELECT
                        exchange_id, 'crypto', 'spot', symbol, timeframe,
                        open_time_ms, close_time_ms, open, high, low, close,
                        base_volume, quote_volume, trade_count, taker_buy_base_volume
                    FROM market_candles_legacy
                    """
                )
                self._connection.execute("DROP TABLE market_candles_legacy")

        self._connection.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_tickers_latest
                ON market_tickers (
                    exchange_id, market_type, product_type, symbol, observed_at_ms DESC
                );
            CREATE INDEX IF NOT EXISTS idx_candles_range
                ON market_candles (
                    exchange_id, market_type, product_type, symbol, timeframe, open_time_ms
                );
            """
        )

    def _ensure_open(self) -> None:
        if self._closed:
            raise MarketDataStoreError("Market-data store is closed.")

    async def save_ticker(self, ticker: MarketTicker) -> None:
        await asyncio.to_thread(self._save_ticker_sync, ticker)

    def _save_ticker_sync(self, ticker: MarketTicker) -> None:
        with self._lock:
            self._ensure_open()
            instrument = ticker.instrument
            try:
                with self._connection:
                    self._connection.execute(
                        """
                        INSERT OR REPLACE INTO market_tickers (
                            exchange_id, symbol, base_asset, quote_asset, market_type,
                            product_type, supports_long, supports_short, is_active,
                            observed_at_ms, last_price, bid_price, ask_price,
                            base_volume_24h, quote_volume_24h
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            instrument.exchange_id,
                            instrument.symbol,
                            instrument.base_asset,
                            instrument.quote_asset,
                            instrument.market_type,
                            instrument.product_type,
                            int(instrument.supports_long),
                            int(instrument.supports_short),
                            int(instrument.is_active),
                            _to_milliseconds(ticker.observed_at, "ticker observed_at"),
                            str(ticker.last_price),
                            str(ticker.bid_price) if ticker.bid_price is not None else None,
                            str(ticker.ask_price) if ticker.ask_price is not None else None,
                            str(ticker.base_volume_24h)
                            if ticker.base_volume_24h is not None
                            else None,
                            str(ticker.quote_volume_24h)
                            if ticker.quote_volume_24h is not None
                            else None,
                        ),
                    )
            except sqlite3.Error as exc:
                raise MarketDataStoreError("Could not save market ticker.") from exc

    async def get_latest_ticker(self, instrument: Instrument) -> MarketTicker | None:
        return await asyncio.to_thread(self._get_latest_ticker_sync, instrument)

    def _get_latest_ticker_sync(self, instrument: Instrument) -> MarketTicker | None:
        with self._lock:
            self._ensure_open()
            try:
                row = self._connection.execute(
                    """
                    SELECT * FROM market_tickers
                    WHERE exchange_id = ?
                      AND market_type = ?
                      AND product_type = ?
                      AND symbol = ?
                    ORDER BY observed_at_ms DESC LIMIT 1
                    """,
                    (
                        instrument.exchange_id,
                        instrument.market_type,
                        instrument.product_type,
                        instrument.symbol,
                    ),
                ).fetchone()
            except sqlite3.Error as exc:
                raise MarketDataStoreError("Could not read latest market ticker.") from exc
            if row is None:
                return None
            stored_instrument = Instrument(
                exchange_id=str(row["exchange_id"]),
                symbol=str(row["symbol"]),
                base_asset=str(row["base_asset"]),
                quote_asset=str(row["quote_asset"]),
                market_type=str(row["market_type"]),
                product_type=str(row["product_type"]),
                supports_long=bool(row["supports_long"]),
                supports_short=bool(row["supports_short"]),
                is_active=bool(row["is_active"]),
            )
            return MarketTicker(
                instrument=stored_instrument,
                observed_at=_utc_from_milliseconds(row["observed_at_ms"], "stored ticker time"),
                last_price=Decimal(row["last_price"]),
                bid_price=Decimal(row["bid_price"]) if row["bid_price"] is not None else None,
                ask_price=Decimal(row["ask_price"]) if row["ask_price"] is not None else None,
                base_volume_24h=(
                    Decimal(row["base_volume_24h"])
                    if row["base_volume_24h"] is not None
                    else None
                ),
                quote_volume_24h=(
                    Decimal(row["quote_volume_24h"])
                    if row["quote_volume_24h"] is not None
                    else None
                ),
            )

    async def save_candles(self, candles: Sequence[Candle]) -> None:
        await asyncio.to_thread(self._save_candles_sync, tuple(candles))

    def _save_candles_sync(self, candles: tuple[Candle, ...]) -> None:
        if not candles:
            return
        with self._lock:
            self._ensure_open()
            rows = [
                (
                    candle.instrument.exchange_id,
                    candle.instrument.market_type,
                    candle.instrument.product_type,
                    candle.instrument.symbol,
                    candle.timeframe,
                    _to_milliseconds(candle.open_time, "candle open_time"),
                    _to_milliseconds(candle.close_time, "candle close_time"),
                    str(candle.open),
                    str(candle.high),
                    str(candle.low),
                    str(candle.close),
                    str(candle.base_volume),
                    str(candle.quote_volume) if candle.quote_volume is not None else None,
                    candle.trade_count,
                    str(candle.taker_buy_base_volume)
                    if candle.taker_buy_base_volume is not None
                    else None,
                )
                for candle in candles
            ]
            try:
                with self._connection:
                    self._connection.executemany(
                        """
                        INSERT OR REPLACE INTO market_candles (
                            exchange_id, market_type, product_type, symbol, timeframe,
                            open_time_ms, close_time_ms, open, high, low, close,
                            base_volume, quote_volume, trade_count, taker_buy_base_volume
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        rows,
                    )
            except sqlite3.Error as exc:
                raise MarketDataStoreError("Could not save historical candles.") from exc

    async def get_candles(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int | None = None,
    ) -> tuple[Candle, ...]:
        return await asyncio.to_thread(
            self._get_candles_sync,
            instrument,
            timeframe,
            start_time,
            end_time,
            limit,
        )

    def _get_candles_sync(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None,
        end_time: datetime | None,
        limit: int | None,
    ) -> tuple[Candle, ...]:
        _timeframe_duration(timeframe)
        if limit is not None and limit < 1:
            raise DomainValidationError("Candle query limit must be positive.")
        clauses = [
            "exchange_id = ?",
            "market_type = ?",
            "product_type = ?",
            "symbol = ?",
            "timeframe = ?",
        ]
        values: list[object] = [
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol,
            timeframe,
        ]
        if start_time is not None:
            clauses.append("open_time_ms >= ?")
            values.append(_to_milliseconds(start_time, "start_time"))
        if end_time is not None:
            clauses.append("open_time_ms <= ?")
            values.append(_to_milliseconds(end_time, "end_time"))
        limit_clause = " LIMIT ?" if limit is not None else ""
        if limit is not None:
            values.append(limit)

        with self._lock:
            self._ensure_open()
            try:
                rows = self._connection.execute(
                    "SELECT * FROM market_candles WHERE "
                    + " AND ".join(clauses)
                    + " ORDER BY open_time_ms ASC"
                    + limit_clause,
                    values,
                ).fetchall()
            except sqlite3.Error as exc:
                raise MarketDataStoreError("Could not read historical candles.") from exc

        return tuple(
            Candle(
                instrument=instrument,
                timeframe=timeframe,
                open_time=_utc_from_milliseconds(row["open_time_ms"], "stored candle open"),
                close_time=_utc_from_milliseconds(row["close_time_ms"], "stored candle close"),
                open=Decimal(row["open"]),
                high=Decimal(row["high"]),
                low=Decimal(row["low"]),
                close=Decimal(row["close"]),
                base_volume=Decimal(row["base_volume"]),
                quote_volume=(
                    Decimal(row["quote_volume"]) if row["quote_volume"] is not None else None
                ),
                trade_count=row["trade_count"],
                taker_buy_base_volume=(
                    Decimal(row["taker_buy_base_volume"])
                    if row["taker_buy_base_volume"] is not None
                    else None
                ),
            )
            for row in rows
        )

    async def append_event(self, event: RawMarketDataEvent) -> bool:
        """Append one immutable provider event; duplicates are harmless no-ops."""
        return await asyncio.to_thread(self._append_event_sync, event)

    def _append_event_sync(self, event: RawMarketDataEvent) -> bool:
        instrument = event.instrument
        provenance = event.provenance
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    cursor = self._connection.execute(
                        """
                        INSERT OR IGNORE INTO market_data_events (
                            event_id, source_id, event_type, venue_id,
                            event_time_ms, received_at_ms, source_event_id,
                            source_sequence, schema_version, adapter_version,
                            native_instrument_id, exchange_id, market_type,
                            product_type, symbol, base_asset, quote_asset,
                            supports_long, supports_short, is_active,
                            content_type, payload_sha256, raw_payload,
                            persisted_at_ms
                        ) VALUES (
                            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                            ?, ?, ?, ?, ?, ?, ?
                        )
                        """,
                        (
                            event.event_id,
                            provenance.source_id,
                            event.event_type,
                            provenance.venue_id,
                            (
                                _to_milliseconds(provenance.event_time, "event_time")
                                if provenance.event_time is not None
                                else None
                            ),
                            _to_milliseconds(provenance.received_at, "received_at"),
                            provenance.source_event_id,
                            provenance.source_sequence,
                            provenance.schema_version,
                            provenance.adapter_version,
                            provenance.native_instrument_id,
                            instrument.exchange_id if instrument else None,
                            instrument.market_type if instrument else None,
                            instrument.product_type if instrument else None,
                            instrument.symbol if instrument else None,
                            instrument.base_asset if instrument else None,
                            instrument.quote_asset if instrument else None,
                            int(instrument.supports_long) if instrument else None,
                            int(instrument.supports_short) if instrument else None,
                            int(instrument.is_active) if instrument else None,
                            event.content_type,
                            event.payload_sha256,
                            sqlite3.Binary(event.raw_payload),
                            _to_milliseconds(datetime.now(UTC), "persisted_at"),
                        ),
                    )
                    return cursor.rowcount == 1
            except sqlite3.Error as exc:
                raise MarketDataStoreError("Could not append raw market-data event.") from exc

    async def get_events(
        self,
        source_id: str,
        event_type: str | None = None,
        instrument: Instrument | None = None,
        received_from: datetime | None = None,
        received_to: datetime | None = None,
        limit: int = 1000,
    ) -> tuple[RawMarketDataEvent, ...]:
        """Read immutable raw events in deterministic receive-time order."""
        return await asyncio.to_thread(
            self._get_events_sync,
            source_id,
            event_type,
            instrument,
            received_from,
            received_to,
            limit,
        )

    def _get_events_sync(
        self,
        source_id: str,
        event_type: str | None,
        instrument: Instrument | None,
        received_from: datetime | None,
        received_to: datetime | None,
        limit: int,
    ) -> tuple[RawMarketDataEvent, ...]:
        source_key = source_id.strip().lower()
        if not source_key:
            raise DomainValidationError("source_id cannot be empty.")
        if limit < 1:
            raise DomainValidationError("Raw event query limit must be positive.")
        clauses = ["source_id = ?"]
        values: list[object] = [source_key]
        if event_type is not None:
            selected_type = event_type.strip().lower()
            if not selected_type:
                raise DomainValidationError("event_type cannot be empty when supplied.")
            clauses.append("event_type = ?")
            values.append(selected_type)
        if instrument is not None:
            clauses.extend(
                (
                    "exchange_id = ?",
                    "market_type = ?",
                    "product_type = ?",
                    "symbol = ?",
                )
            )
            values.extend(
                (
                    instrument.exchange_id,
                    instrument.market_type,
                    instrument.product_type,
                    instrument.symbol,
                )
            )
        if received_from is not None:
            clauses.append("received_at_ms >= ?")
            values.append(_to_milliseconds(received_from, "received_from"))
        if received_to is not None:
            clauses.append("received_at_ms <= ?")
            values.append(_to_milliseconds(received_to, "received_to"))
        if received_from is not None and received_to is not None:
            if _to_milliseconds(received_from, "received_from") > _to_milliseconds(
                received_to, "received_to"
            ):
                raise DomainValidationError(
                    "received_from cannot be later than received_to."
                )
        values.append(limit)

        with self._lock:
            self._ensure_open()
            try:
                rows = self._connection.execute(
                    "SELECT * FROM market_data_events WHERE "
                    + " AND ".join(clauses)
                    + " ORDER BY received_at_ms ASC, event_id ASC LIMIT ?",
                    values,
                ).fetchall()
            except sqlite3.Error as exc:
                raise MarketDataStoreError("Could not read raw market-data events.") from exc

        events: list[RawMarketDataEvent] = []
        for row in rows:
            stored_instrument: Instrument | None = None
            if row["exchange_id"] is not None:
                stored_instrument = Instrument(
                    exchange_id=str(row["exchange_id"]),
                    symbol=str(row["symbol"]),
                    base_asset=str(row["base_asset"]),
                    quote_asset=str(row["quote_asset"]),
                    market_type=str(row["market_type"]),
                    product_type=str(row["product_type"]),
                    supports_long=bool(row["supports_long"]),
                    supports_short=bool(row["supports_short"]),
                    is_active=bool(row["is_active"]),
                )
            provenance = MarketDataProvenance(
                source_id=str(row["source_id"]),
                adapter_version=str(row["adapter_version"]),
                schema_version=int(row["schema_version"]),
                received_at=_utc_from_milliseconds(
                    row["received_at_ms"], "stored event received_at"
                ),
                event_time=(
                    _utc_from_milliseconds(row["event_time_ms"], "stored event event_time")
                    if row["event_time_ms"] is not None
                    else None
                ),
                source_event_id=(
                    str(row["source_event_id"])
                    if row["source_event_id"] is not None
                    else None
                ),
                source_sequence=(
                    int(row["source_sequence"])
                    if row["source_sequence"] is not None
                    else None
                ),
                venue_id=str(row["venue_id"]) if row["venue_id"] is not None else None,
                native_instrument_id=(
                    str(row["native_instrument_id"])
                    if row["native_instrument_id"] is not None
                    else None
                ),
            )
            events.append(
                RawMarketDataEvent(
                    event_type=str(row["event_type"]),
                    raw_payload=bytes(row["raw_payload"]),
                    provenance=provenance,
                    instrument=stored_instrument,
                    content_type=str(row["content_type"]),
                    event_id=str(row["event_id"]),
                    payload_sha256=str(row["payload_sha256"]),
                )
            )
        return tuple(events)

    async def close(self) -> None:
        await asyncio.to_thread(self._close_sync)

    def _close_sync(self) -> None:
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True


# =============================================================================
# 7. Data quality validation
# =============================================================================


class MarketDataQualityValidator:
    """Checks candle ordering, repeated timestamps, gaps and empty datasets."""

    def validate_candles(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
    ) -> DataQualityReport:
        _timeframe_duration(timeframe)
        issues: list[DataQualityIssue] = []
        if not candles:
            issues.append(
                DataQualityIssue("empty_dataset", "No candles were supplied.", "error")
            )
            return DataQualityReport(
                instrument=instrument,
                timeframe=timeframe,
                record_count=0,
                missing_intervals=0,
                duplicate_timestamps=0,
                out_of_order_records=0,
                score=_ZERO,
                is_valid=False,
                issues=tuple(issues),
            )

        seen: set[datetime] = set()
        duplicates = 0
        out_of_order = 0
        missing_intervals = 0
        partial_candles = 0
        previous: Candle | None = None

        for candle in candles:
            if candle.instrument != instrument or candle.timeframe != timeframe:
                issues.append(
                    DataQualityIssue(
                        "series_mismatch",
                        "Candle instrument or timeframe does not match the requested series.",
                        "error",
                    )
                )
            if candle.open_time in seen:
                duplicates += 1
            seen.add(candle.open_time)

            expected_close = (
                _next_candle_open(candle.open_time, timeframe)
                - timedelta(milliseconds=1)
            )
            if (
                not _is_aligned_candle_open(candle.open_time, timeframe)
                or candle.close_time != expected_close
            ):
                partial_candles += 1

            if previous is not None:
                if candle.open_time <= previous.open_time:
                    out_of_order += 1
                else:
                    missing_intervals += _missing_candle_intervals(
                        previous.open_time,
                        candle.open_time,
                        timeframe,
                    )
            previous = candle

        if duplicates:
            issues.append(
                DataQualityIssue(
                    "duplicate_timestamps",
                    f"Found {duplicates} duplicate candle open timestamps.",
                    "error",
                )
            )
        if out_of_order:
            issues.append(
                DataQualityIssue(
                    "out_of_order",
                    f"Found {out_of_order} candles that are not strictly chronological.",
                    "error",
                )
            )
        if missing_intervals:
            issues.append(
                DataQualityIssue(
                    "missing_intervals",
                    f"Found {missing_intervals} missing candle intervals.",
                    "warning",
                )
            )
        if partial_candles:
            issues.append(
                DataQualityIssue(
                    "partial_candles",
                    (
                        f"Found {partial_candles} candles whose open boundary or "
                        "close time does not cover the full requested timeframe."
                    ),
                    "warning",
                )
            )

        score = max(
            _ZERO,
            _HUNDRED
            - Decimal(duplicates * 25)
            - Decimal(out_of_order * 25)
            - Decimal(missing_intervals * 2)
            - Decimal(partial_candles * 5),
        )
        is_valid = duplicates == 0 and out_of_order == 0 and not any(
            issue.severity == "error" for issue in issues
        )
        return DataQualityReport(
            instrument=instrument,
            timeframe=timeframe,
            record_count=len(candles),
            missing_intervals=missing_intervals,
            duplicate_timestamps=duplicates,
            out_of_order_records=out_of_order,
            score=score,
            is_valid=is_valid,
            issues=tuple(issues),
            partial_candles=partial_candles,
        )


# =============================================================================
# 8. Feature engineering
# =============================================================================


def _mean(values: Sequence[Decimal]) -> Decimal | None:
    if not values:
        return None
    return sum(values, start=_ZERO) / Decimal(len(values))


class MarketFeatureEngine:
    """Calculate deterministic, explainable features from validated OHLCV."""

    def calculate(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
        ticker: MarketTicker | None = None,
        order_book: OrderBookSnapshot | None = None,
    ) -> MarketFeatureSet:
        if not candles:
            raise InsufficientMarketDataError("At least one candle is required.")
        if any(candle.instrument != instrument for candle in candles):
            raise DomainValidationError("Feature series contains a different instrument.")
        if any(candle.timeframe != timeframe for candle in candles):
            raise DomainValidationError("Feature series contains a different timeframe.")
        if any(
            candles[index].open_time >= candles[index + 1].open_time
            for index in range(len(candles) - 1)
        ):
            raise DomainValidationError("Feature candles must be unique and chronological.")

        if ticker is not None and ticker.instrument != instrument:
            raise DomainValidationError("Ticker instrument does not match the feature instrument.")
        if order_book is not None and order_book.instrument != instrument:
            raise DomainValidationError(
                "Order-book instrument does not match the feature instrument."
            )

        # Indicators must never bridge a missing interval or use a shortened
        # provider candle. Retain only the latest fully formed contiguous run.
        contiguous_start = 0
        for index, current in enumerate(candles):
            if index > 0:
                previous = candles[index - 1]
                if current.open_time != _next_candle_open(
                    previous.open_time, timeframe
                ):
                    contiguous_start = index

            expected_close = (
                _next_candle_open(current.open_time, timeframe)
                - timedelta(milliseconds=1)
            )
            if (
                not _is_aligned_candle_open(current.open_time, timeframe)
                or current.close_time != expected_close
            ):
                # A partial candle must be excluded even when it is also the
                # first observation after a gap; this assignment takes priority.
                contiguous_start = index + 1

        contiguous_candles = tuple(candles[contiguous_start:])
        if not contiguous_candles:
            raise InsufficientMarketDataError(
                "No fully formed contiguous candles remain for feature calculation."
            )

        closes = [candle.close for candle in contiguous_candles]
        volumes = [candle.base_volume for candle in contiguous_candles]
        latest = contiguous_candles[-1]

        return_1 = self._return(closes, 1)
        return_3 = self._return(closes, 3)
        sma_5 = _mean(closes[-5:]) if len(closes) >= 5 else None
        sma_20 = _mean(closes[-20:]) if len(closes) >= 20 else None
        rsi_14 = self._rsi(closes, 14)
        atr_14 = self._atr(contiguous_candles, 14)
        volatility_20 = self._realised_volatility(closes, 20)
        volume_ratio_20 = self._volume_ratio(volumes, 20)
        spread = order_book.spread_percent if order_book else None
        if spread is None and ticker is not None:
            if ticker.bid_price is not None and ticker.ask_price is not None:
                midpoint = (ticker.bid_price + ticker.ask_price) / Decimal("2")
                if midpoint > _ZERO:
                    spread = ((ticker.ask_price - ticker.bid_price) / midpoint) * _HUNDRED

        return MarketFeatureSet(
            instrument=instrument,
            timeframe=timeframe,
            as_of=latest.close_time,
            latest_close=latest.close,
            return_1=return_1,
            return_3=return_3,
            sma_5=sma_5,
            sma_20=sma_20,
            rsi_14=rsi_14,
            atr_14=atr_14,
            realised_volatility_20=volatility_20,
            volume_ratio_20=volume_ratio_20,
            latest_spread_percent=spread,
            order_book_imbalance=order_book.quantity_imbalance if order_book else None,
        )

    @staticmethod
    def _return(closes: Sequence[Decimal], periods: int) -> Decimal | None:
        if len(closes) <= periods:
            return None
        previous = closes[-periods - 1]
        if previous == _ZERO:
            return None
        return (closes[-1] / previous) - _ONE

    @staticmethod
    def _rsi(closes: Sequence[Decimal], period: int) -> Decimal | None:
        if len(closes) <= period:
            return None
        changes = [
            closes[index] - closes[index - 1]
            for index in range(len(closes) - period, len(closes))
        ]
        gains = [change if change > _ZERO else _ZERO for change in changes]
        losses = [-change if change < _ZERO else _ZERO for change in changes]
        average_gain = sum(gains, start=_ZERO) / Decimal(period)
        average_loss = sum(losses, start=_ZERO) / Decimal(period)
        if average_loss == _ZERO:
            return _HUNDRED if average_gain > _ZERO else Decimal("50")
        relative_strength = average_gain / average_loss
        return _HUNDRED - (_HUNDRED / (_ONE + relative_strength))

    @staticmethod
    def _atr(candles: Sequence[Candle], period: int) -> Decimal | None:
        if len(candles) < period:
            return None
        true_ranges: list[Decimal] = []
        start_index = len(candles) - period
        for index in range(start_index, len(candles)):
            candle = candles[index]
            previous_close = candles[index - 1].close if index > 0 else candle.close
            true_range = max(
                candle.high - candle.low,
                abs(candle.high - previous_close),
                abs(candle.low - previous_close),
            )
            true_ranges.append(true_range)
        return _mean(true_ranges)

    @staticmethod
    def _realised_volatility(
        closes: Sequence[Decimal],
        periods: int,
    ) -> Decimal | None:
        if len(closes) <= periods:
            return None
        selected = closes[-(periods + 1) :]
        returns = [
            (selected[index] / selected[index - 1]) - _ONE
            for index in range(1, len(selected))
            if selected[index - 1] > _ZERO
        ]
        if len(returns) < periods:
            return None
        mean_return = sum(returns, start=_ZERO) / Decimal(len(returns))
        variance = sum(
            ((value - mean_return) ** 2 for value in returns),
            start=_ZERO,
        ) / Decimal(len(returns))
        return variance.sqrt()

    @staticmethod
    def _volume_ratio(volumes: Sequence[Decimal], periods: int) -> Decimal | None:
        if len(volumes) <= periods:
            return None
        baseline = _mean(volumes[-(periods + 1) : -1])
        if baseline is None or baseline == _ZERO:
            return None
        return volumes[-1] / baseline


# =============================================================================
# 9. Market-regime and context engine
# =============================================================================


class MarketContextEngine:
    """Classify broad trend and volatility context from feature values."""

    def __init__(
        self,
        sideways_threshold: Decimal = Decimal("0.005"),
        high_volatility_threshold: Decimal = Decimal("0.03"),
        low_volatility_threshold: Decimal = Decimal("0.005"),
    ) -> None:
        if sideways_threshold < _ZERO:
            raise DomainValidationError("Sideways threshold cannot be negative.")
        if low_volatility_threshold < _ZERO:
            raise DomainValidationError("Low volatility threshold cannot be negative.")
        if high_volatility_threshold <= low_volatility_threshold:
            raise DomainValidationError(
                "High volatility threshold must exceed low volatility threshold."
            )
        self._sideways_threshold = sideways_threshold
        self._high_volatility_threshold = high_volatility_threshold
        self._low_volatility_threshold = low_volatility_threshold

    def classify(self, features: MarketFeatureSet) -> MarketContext:
        trend = TrendRegime.UNKNOWN
        trend_strength: Decimal | None = None
        if features.sma_5 is not None and features.sma_20 is not None:
            if features.sma_20 > _ZERO:
                trend_strength = (features.sma_5 / features.sma_20) - _ONE
                if trend_strength > self._sideways_threshold:
                    trend = TrendRegime.BULLISH
                elif trend_strength < -self._sideways_threshold:
                    trend = TrendRegime.BEARISH
                else:
                    trend = TrendRegime.SIDEWAYS

        volatility = VolatilityRegime.UNKNOWN
        if features.realised_volatility_20 is not None:
            if features.realised_volatility_20 >= self._high_volatility_threshold:
                volatility = VolatilityRegime.HIGH
            elif features.realised_volatility_20 <= self._low_volatility_threshold:
                volatility = VolatilityRegime.LOW
            else:
                volatility = VolatilityRegime.NORMAL

        populated = sum(
            value is not None
            for value in (
                features.return_1,
                features.return_3,
                features.sma_5,
                features.sma_20,
                features.rsi_14,
                features.atr_14,
                features.realised_volatility_20,
                features.volume_ratio_20,
            )
        )
        confidence = Decimal(populated) / Decimal("8")
        if trend is TrendRegime.UNKNOWN:
            confidence = min(confidence, Decimal("0.5"))

        return MarketContext(
            instrument=features.instrument,
            timeframe=features.timeframe,
            as_of=features.as_of,
            trend_regime=trend,
            volatility_regime=volatility,
            trend_strength=trend_strength,
            confidence=confidence,
        )


# =============================================================================
# 10. Orchestration facade for this primary module
# =============================================================================


class MarketIntelligenceModule:
    """Facade that coordinates exchange discovery, market data and analytics."""

    def __init__(
        self,
        settings: AppSettings | None = None,
        config: MarketIntelligenceConfig | None = None,
        adapters: Iterable[MarketExchangeAdapter] | None = None,
        repository: HistoricalMarketDataRepository | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.settings = settings or AppSettings.from_env({})
        self.config = config or MarketIntelligenceConfig()
        self.logger = logger or logging.getLogger("crypto_trader.market")
        self.registry = ExchangeAdapterRegistry()
        self.repository = repository or SQLiteMarketDataStore(
            self.config.sqlite_database_path
        )
        self.quality_validator = MarketDataQualityValidator()
        self.feature_engine = MarketFeatureEngine()
        self.context_engine = MarketContextEngine()

        if adapters is None:
            self.registry.register(
                BinanceSpotAdapter(
                    config=self.config,
                    logger=self.logger,
                    raw_event_repository=self.repository,
                )
            )
        else:
            for adapter in adapters:
                self.registry.register(adapter)

    async def close(self) -> None:
        for exchange_id in self.registry.exchange_ids:
            await self.registry.get(exchange_id).close()
        await self.repository.close()

    def select_adapter(
        self,
        exchange_id: str | None = None,
        market_type: str = "crypto",
        require_historical_ohlcv: bool = False,
    ) -> MarketExchangeAdapter:
        return self.registry.select(
            market_type=market_type,
            preferred_exchange=exchange_id or self.settings.default_exchange,
            require_historical_ohlcv=require_historical_ohlcv,
        )

    async def discover_instruments(
        self,
        exchange_id: str | None = None,
        market_type: str = "crypto",
        quote_asset: str | None = None,
        active_only: bool = True,
        all_quote_assets: bool = False,
        require_historical_ohlcv: bool = False,
        capture_raw: bool = True,
    ) -> tuple[Instrument, ...]:
        """Discover instruments, optionally including every supported quote asset.

        The configured default quote asset remains the default for existing
        callers. Set all_quote_assets=True to opt into the complete discovered
        quote-currency universe; each instrument stays separately identified.
        """
        if all_quote_assets and quote_asset is not None:
            raise DomainValidationError(
                "quote_asset cannot be combined with all_quote_assets=True."
            )
        adapter = self.select_adapter(
            exchange_id,
            market_type,
            require_historical_ohlcv=require_historical_ohlcv,
        )
        instruments = await adapter.list_instruments(
            market_type=market_type,
            capture_raw=capture_raw,
        )
        selected_quote = (
            None
            if all_quote_assets
            else (quote_asset or self.settings.default_quote_currency)
        )
        return tuple(
            sorted(
                (
                    instrument
                    for instrument in instruments
                    if (not active_only or instrument.is_active)
                    and (
                        selected_quote is None
                        or instrument.quote_asset == selected_quote.upper()
                    )
                ),
                key=lambda instrument: instrument.symbol,
            )
        )

    async def get_ticker(
        self,
        instrument: Instrument,
        persist: bool = True,
        capture_raw: bool | None = None,
    ) -> MarketTicker:
        adapter = self.select_adapter(instrument.exchange_id, instrument.market_type)
        ticker = await adapter.get_ticker(
            instrument,
            capture_raw=(persist if capture_raw is None else capture_raw),
        )
        if persist:
            await self.repository.save_ticker(ticker)
        return ticker

    async def get_candles(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
        persist: bool = True,
        capture_raw: bool | None = None,
    ) -> tuple[Candle, ...]:
        adapter = self.select_adapter(
            instrument.exchange_id,
            instrument.market_type,
            require_historical_ohlcv=True,
        )
        candles = tuple(
            await adapter.get_ohlcv(
                instrument,
                timeframe,
                start_time=start_time,
                end_time=end_time,
                limit=limit,
                capture_raw=(persist if capture_raw is None else capture_raw),
            )
        )
        if persist and candles:
            await self.repository.save_candles(candles)
        return candles


    async def audit_historical_coverage(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime,
        end_time: datetime,
    ) -> HistoricalCoverageReport:
        """Compare every expected, fully closed candle with local SQLite history.

        The requested start must be aligned to the timeframe's UTC opening
        boundary. Partial trailing candles are excluded from both expected and
        observed counts. Internal gaps and missing first/last candles are
        reported separately through the expected grid and missing ranges.
        """
        _to_milliseconds(start_time, "start_time")
        _to_milliseconds(end_time, "end_time")
        start_utc = start_time.astimezone(UTC)
        end_utc = end_time.astimezone(UTC)
        if start_utc >= end_utc:
            raise DomainValidationError("start_time must be earlier than end_time.")
        _timeframe_duration(timeframe)
        if not _is_aligned_candle_open(start_utc, timeframe):
            raise DomainValidationError(
                "Coverage start_time must align to a UTC candle boundary."
            )

        stored = await self.repository.get_candles(
            instrument,
            timeframe,
            start_time=start_utc,
            end_time=end_utc,
            limit=None,
        )
        completed = tuple(candle for candle in stored if candle.close_time <= end_utc)
        aligned = tuple(
            candle
            for candle in completed
            if _is_aligned_candle_open(candle.open_time, timeframe)
        )
        unexpected_count = len(completed) - len(aligned)
        # A row with a valid open but shortened/extended close is not coverage.
        # Keep it in the quality report, but treat its open as missing so sync
        # will request and replace it with a complete provider candle.
        stored_opens = {
            candle.open_time
            for candle in aligned
            if candle.close_time
            == _next_candle_open(candle.open_time, timeframe)
            - timedelta(milliseconds=1)
        }
        quality = self.quality_validator.validate_candles(
            instrument,
            timeframe,
            aligned,
        )

        expected_count = 0
        first_expected: datetime | None = None
        last_expected: datetime | None = None
        first_stored: datetime | None = None
        last_stored: datetime | None = None
        missing_ranges: list[HistoricalCoverageGap] = []
        gap_start: datetime | None = None
        gap_end: datetime | None = None
        gap_count = 0

        for expected_open in _iter_expected_candle_opens(
            start_utc,
            end_utc,
            timeframe,
        ):
            expected_count += 1
            if expected_count > 2_000_000:
                raise DomainValidationError(
                    "Coverage range exceeds the two-million-candle audit limit."
                )
            if first_expected is None:
                first_expected = expected_open
            last_expected = expected_open

            if expected_open in stored_opens:
                if first_stored is None:
                    first_stored = expected_open
                last_stored = expected_open
                if gap_start is not None and gap_end is not None:
                    missing_ranges.append(
                        HistoricalCoverageGap(
                            start_open_time=gap_start,
                            end_open_time=gap_end,
                            missing_candle_count=gap_count,
                        )
                    )
                    gap_start = None
                    gap_end = None
                    gap_count = 0
            else:
                if gap_start is None:
                    gap_start = expected_open
                gap_end = expected_open
                gap_count += 1

        if gap_start is not None and gap_end is not None:
            missing_ranges.append(
                HistoricalCoverageGap(
                    start_open_time=gap_start,
                    end_open_time=gap_end,
                    missing_candle_count=gap_count,
                )
            )
        if expected_count == 0 or first_expected is None or last_expected is None:
            raise DomainValidationError(
                "Requested range contains no fully closed candles for this timeframe."
            )

        stored_count = len(stored_opens)
        missing_count = expected_count - stored_count
        coverage_percent = (
            Decimal(stored_count) / Decimal(expected_count) * _HUNDRED
        )
        return HistoricalCoverageReport(
            instrument=instrument,
            timeframe=timeframe,
            requested_start_time=start_utc,
            requested_end_time=end_utc,
            expected_candle_count=expected_count,
            stored_candle_count=stored_count,
            missing_candle_count=missing_count,
            unexpected_candle_count=unexpected_count,
            coverage_percent=coverage_percent,
            first_expected_open_time=first_expected,
            last_expected_open_time=last_expected,
            first_stored_open_time=first_stored,
            last_stored_open_time=last_stored,
            missing_ranges=tuple(missing_ranges),
            data_quality=quality,
        )

    async def sync_historical_data(
        self,
        instruments: Sequence[Instrument],
        start_time: datetime,
        end_time: datetime,
        timeframes: Sequence[str],
        page_size: int = 500,
        max_new_candles_per_series: int | None = None,
        max_concurrent_series: int = 2,
    ) -> HistoricalSyncReport:
        """Fill only missing expected ranges, committing each page for safe resume.

        Existing candles are the durable progress record: a restarted call
        audits storage and requests only gaps. Each returned page is persisted
        before the next request, so a later page failure does not discard
        earlier progress. SQLite's series/time primary key keeps retries
        idempotent.
        """
        _to_milliseconds(start_time, "start_time")
        _to_milliseconds(end_time, "end_time")
        start_utc = start_time.astimezone(UTC)
        end_utc = end_time.astimezone(UTC)
        if start_utc >= end_utc:
            raise DomainValidationError("start_time must be earlier than end_time.")
        if isinstance(instruments, (str, bytes)) or not instruments:
            raise DomainValidationError("At least one instrument is required.")
        selected_instruments = tuple(instruments)
        if len(set(selected_instruments)) != len(selected_instruments):
            raise DomainValidationError("Instrument selection must not contain duplicates.")
        exchange_ids = {item.exchange_id for item in selected_instruments}
        if len(exchange_ids) != 1:
            raise DomainValidationError(
                "A sync run must target instruments from exactly one exchange."
            )
        if isinstance(timeframes, (str, bytes)) or not timeframes:
            raise DomainValidationError("At least one candle timeframe is required.")
        normalised_timeframes = tuple(item.strip() for item in timeframes)
        if any(not item for item in normalised_timeframes):
            raise DomainValidationError("Candle timeframes cannot be empty.")
        if len(set(normalised_timeframes)) != len(normalised_timeframes):
            raise DomainValidationError("Candle timeframes must be unique.")
        for timeframe in normalised_timeframes:
            _timeframe_duration(timeframe)
            if not _is_aligned_candle_open(start_utc, timeframe):
                raise DomainValidationError(
                    "Coverage start_time must align to a UTC candle boundary."
                )
        if page_size < 1 or page_size > 1000:
            raise DomainValidationError("page_size must be between 1 and 1000.")
        if (
            max_new_candles_per_series is not None
            and max_new_candles_per_series < 1
        ):
            raise DomainValidationError(
                "max_new_candles_per_series must be positive when supplied."
            )
        if max_concurrent_series < 1:
            raise DomainValidationError("max_concurrent_series must be positive.")
        if max_concurrent_series > self.config.max_concurrent_requests:
            raise DomainValidationError(
                "max_concurrent_series cannot exceed configured request concurrency."
            )
        for selected in selected_instruments:
            self.select_adapter(
                selected.exchange_id,
                selected.market_type,
                require_historical_ohlcv=True,
            )

        started_at = datetime.now(UTC)
        semaphore = asyncio.Semaphore(max_concurrent_series)

        async def sync_series(
            selected: Instrument,
            timeframe: str,
        ) -> HistoricalSyncSeriesResult:
            before = await self.audit_historical_coverage(
                selected,
                timeframe,
                start_utc,
                end_utc,
            )
            after = before
            received_count = 0
            persisted_count = 0
            pages_persisted = 0
            truncated = False
            error: str | None = None

            if before.is_complete:
                return HistoricalSyncSeriesResult(
                    instrument=selected,
                    timeframe=timeframe,
                    coverage_before=before,
                    coverage_after=before,
                    received_count=0,
                    persisted_count=0,
                    pages_persisted=0,
                    truncated_by_limit=False,
                )

            async with semaphore:
                try:
                    adapter = self.select_adapter(
                        selected.exchange_id,
                        selected.market_type,
                        require_historical_ohlcv=True,
                    )
                    known_opens = {
                        candle.open_time
                        for candle in await self.repository.get_candles(
                            selected,
                            timeframe,
                            start_time=start_utc,
                            end_time=end_utc,
                            limit=None,
                        )
                        if (
                            candle.close_time <= end_utc
                            and _is_aligned_candle_open(candle.open_time, timeframe)
                            and candle.close_time
                            == _next_candle_open(candle.open_time, timeframe)
                            - timedelta(milliseconds=1)
                        )
                    }
                    stop_series = False
                    for gap in before.missing_ranges:
                        cursor = gap.start_open_time
                        while cursor <= gap.end_open_time:
                            if (
                                max_new_candles_per_series is not None
                                and persisted_count >= max_new_candles_per_series
                            ):
                                truncated = True
                                stop_series = True
                                break

                            request_limit = page_size
                            if max_new_candles_per_series is not None:
                                request_limit = min(
                                    request_limit,
                                    max_new_candles_per_series - persisted_count,
                                )
                            page = tuple(
                                await adapter.fetch_historical_candles(
                                    selected,
                                    timeframe,
                                    start_time=cursor,
                                    end_time=(
                                        _next_candle_open(gap.end_open_time, timeframe)
                                        - timedelta(milliseconds=1)
                                    ),
                                    max_candles=request_limit,
                                    page_size=request_limit,
                                )
                            )
                            received_count += len(page)
                            if not page:
                                raise ExchangeAdapterError(
                                    "Provider returned no candles for an expected missing range "
                                    f"starting at {cursor.isoformat()}."
                                )
                            if any(
                                candle.instrument != selected
                                or candle.timeframe != timeframe
                                or candle.open_time < cursor
                                or candle.open_time > gap.end_open_time
                                or candle.close_time > end_utc
                                or not _is_aligned_candle_open(candle.open_time, timeframe)
                                or candle.close_time
                                != _next_candle_open(candle.open_time, timeframe)
                                - timedelta(milliseconds=1)
                                for candle in page
                            ):
                                raise MarketDataNormalizationError(
                                    "Historical sync provider returned a candle outside the "
                                    "requested instrument, timeframe or missing range."
                                )
                            if any(
                                current.open_time <= previous.open_time
                                for previous, current in zip(page, page[1:], strict=False)
                            ):
                                raise MarketDataNormalizationError(
                                    "Historical sync page is not strictly chronological."
                                )
                            if page[0].open_time != cursor:
                                raise MarketDataNormalizationError(
                                    "Historical sync page omitted the first expected candle "
                                    f"at {cursor.isoformat()}."
                                )
                            if any(
                                _next_candle_open(previous.open_time, timeframe)
                                != current.open_time
                                for previous, current in zip(page, page[1:], strict=False)
                            ):
                                raise MarketDataNormalizationError(
                                    "Historical sync page contains an internal candle gap."
                                )
                            accepted = tuple(
                                candle for candle in page if candle.close_time <= end_utc
                            )
                            if not accepted:
                                raise ExchangeAdapterError(
                                    "Provider returned no fully closed candles for a missing range."
                                )
                            new_candles = tuple(
                                candle
                                for candle in accepted
                                if candle.open_time not in known_opens
                            )
                            if new_candles:
                                await self.repository.save_candles(new_candles)
                                known_opens.update(
                                    candle.open_time for candle in new_candles
                                )
                                persisted_count += len(new_candles)
                                pages_persisted += 1

                            next_cursor = _next_candle_open(
                                page[-1].open_time,
                                timeframe,
                            )
                            if next_cursor <= cursor:
                                raise MarketDataNormalizationError(
                                    "Historical sync pagination did not advance."
                                )
                            cursor = next_cursor

                        if stop_series:
                            break
                except Exception as exc:
                    error = f"{type(exc).__name__}: {exc}"

            after = await self.audit_historical_coverage(
                selected,
                timeframe,
                start_utc,
                end_utc,
            )
            truncated = truncated or (
                max_new_candles_per_series is not None
                and persisted_count >= max_new_candles_per_series
                and not after.is_complete
            )
            return HistoricalSyncSeriesResult(
                instrument=selected,
                timeframe=timeframe,
                coverage_before=before,
                coverage_after=after,
                received_count=received_count,
                persisted_count=persisted_count,
                pages_persisted=pages_persisted,
                truncated_by_limit=truncated,
                error=error,
            )

        results = await asyncio.gather(
            *(
                sync_series(selected, timeframe)
                for selected in selected_instruments
                for timeframe in normalised_timeframes
            )
        )
        return HistoricalSyncReport(
            exchange_id=next(iter(exchange_ids)),
            requested_start_time=start_utc,
            requested_end_time=end_utc,
            timeframes=normalised_timeframes,
            results=tuple(results),
            started_at=started_at,
            completed_at=datetime.now(UTC),
        )

    async def backfill_historical_data(
        self,
        start_time: datetime,
        end_time: datetime,
        timeframes: Sequence[str],
        exchange_id: str | None = None,
        quote_asset: str | None = None,
        all_quote_assets: bool = False,
        active_only: bool = True,
        max_instruments: int | None = None,
        max_candles_per_series: int | None = None,
        max_concurrent_series: int = 2,
        symbols: Sequence[str] | None = None,
    ) -> HistoricalBackfillReport:
        """Discover and persist a bounded historical dataset.

        Data collection is independent of any future execution venue. The
        exchange/instrument identity, product, quote asset, timeframe and
        candle timestamps remain attached to every stored series. By default
        the configured quote asset is used; all_quote_assets=True explicitly
        expands the collection to every quote asset supported by the adapter.

        The concurrency and optional instrument/candle limits make pilot runs
        resource-bounded. Supply symbols to select an exact list of discovered
        instrument symbols, for example ("BTC/USDT", "ETH/USDT"). Requested
        symbols that are not discovered are rejected rather than silently
        omitted. A failed series is reported without discarding successful
        series. In-progress candles whose close time exceeds end_time are not
        persisted.
        """
        _to_milliseconds(start_time, "start_time")
        _to_milliseconds(end_time, "end_time")
        start_utc = start_time.astimezone(UTC)
        end_utc = end_time.astimezone(UTC)
        if start_utc >= end_utc:
            raise DomainValidationError("start_time must be earlier than end_time.")
        if isinstance(timeframes, (str, bytes)) or not timeframes:
            raise DomainValidationError("At least one candle timeframe is required.")
        normalised_timeframes = tuple(item.strip() for item in timeframes)
        if any(not item for item in normalised_timeframes):
            raise DomainValidationError("Candle timeframes cannot be empty.")
        if len(set(normalised_timeframes)) != len(normalised_timeframes):
            raise DomainValidationError("Candle timeframes must be unique.")
        for timeframe in normalised_timeframes:
            _timeframe_duration(timeframe)
        if max_instruments is not None and max_instruments < 1:
            raise DomainValidationError("max_instruments must be positive when supplied.")
        requested_symbols: tuple[str, ...] | None = None
        if symbols is not None:
            if isinstance(symbols, (str, bytes)) or not symbols:
                raise DomainValidationError(
                    "symbols must be a non-empty sequence of instrument symbols."
                )
            requested_symbols = tuple(item.strip().upper() for item in symbols)
            if any(not item for item in requested_symbols):
                raise DomainValidationError("Instrument symbols cannot be empty.")
            if len(set(requested_symbols)) != len(requested_symbols):
                raise DomainValidationError("Instrument symbols must be unique.")
            if (
                max_instruments is not None
                and len(requested_symbols) > max_instruments
            ):
                raise DomainValidationError(
                    "max_instruments cannot be smaller than the explicit symbol list."
                )
        if (
            max_candles_per_series is not None
            and max_candles_per_series < 1
        ):
            raise DomainValidationError(
                "max_candles_per_series must be positive when supplied."
            )
        if max_concurrent_series < 1:
            raise DomainValidationError("max_concurrent_series must be positive.")
        if max_concurrent_series > self.config.max_concurrent_requests:
            raise DomainValidationError(
                "max_concurrent_series cannot exceed configured request concurrency."
            )

        started_at = datetime.now(UTC)
        instruments = await self.discover_instruments(
            exchange_id=exchange_id,
            market_type="crypto",
            quote_asset=quote_asset,
            active_only=active_only,
            all_quote_assets=all_quote_assets,
            require_historical_ohlcv=True,
        )
        if requested_symbols is not None:
            discovered_by_symbol = {
                item.symbol.upper(): item for item in instruments
            }
            missing_symbols = tuple(
                item for item in requested_symbols if item not in discovered_by_symbol
            )
            if missing_symbols:
                raise ExchangeAdapterError(
                    "Requested instruments were not discovered: "
                    + ", ".join(missing_symbols)
                )
            instruments = tuple(
                discovered_by_symbol[item] for item in requested_symbols
            )
        elif max_instruments is not None:
            instruments = instruments[:max_instruments]

        semaphore = asyncio.Semaphore(max_concurrent_series)

        async def collect_series(
            instrument: Instrument,
            timeframe: str,
        ) -> HistoricalBackfillSeriesResult:
            received: tuple[Candle, ...] = ()
            accepted: tuple[Candle, ...] = ()
            quality: DataQualityReport | None = None
            async with semaphore:
                try:
                    adapter = self.select_adapter(
                        instrument.exchange_id,
                        instrument.market_type,
                        require_historical_ohlcv=True,
                    )
                    received = tuple(
                        await adapter.fetch_historical_candles(
                            instrument,
                            timeframe,
                            start_time=start_utc,
                            end_time=end_utc,
                            max_candles=max_candles_per_series,
                        )
                    )
                    if any(
                        candle.instrument != instrument
                        or candle.timeframe != timeframe
                        for candle in received
                    ):
                        raise MarketDataNormalizationError(
                            "Historical provider returned a mismatched instrument or timeframe."
                        )
                    if any(
                        candle.open_time < start_utc
                        for candle in received
                    ):
                        raise MarketDataNormalizationError(
                            "Historical provider returned a candle before the requested range."
                        )
                    accepted = tuple(
                        candle for candle in received if candle.close_time <= end_utc
                    )
                    quality = self.quality_validator.validate_candles(
                        instrument,
                        timeframe,
                        accepted,
                    )
                    if accepted:
                        await self.repository.save_candles(accepted)
                    truncated = (
                        max_candles_per_series is not None
                        and len(received) >= max_candles_per_series
                        and bool(received)
                        and max(candle.close_time for candle in received) < end_utc
                    )
                    return HistoricalBackfillSeriesResult(
                        instrument=instrument,
                        timeframe=timeframe,
                        requested_start_time=start_utc,
                        requested_end_time=end_utc,
                        received_count=len(received),
                        persisted_count=len(accepted),
                        data_quality=quality,
                        first_candle_open_time=(
                            accepted[0].open_time if accepted else None
                        ),
                        last_candle_close_time=(
                            accepted[-1].close_time if accepted else None
                        ),
                        truncated_by_limit=truncated,
                    )
                except Exception as exc:
                    self.logger.exception(
                        "Historical backfill failed for %s %s %s",
                        instrument.exchange_id,
                        instrument.symbol,
                        timeframe,
                    )
                    return HistoricalBackfillSeriesResult(
                        instrument=instrument,
                        timeframe=timeframe,
                        requested_start_time=start_utc,
                        requested_end_time=end_utc,
                        received_count=len(received),
                        persisted_count=0,
                        data_quality=quality,
                        first_candle_open_time=(
                            accepted[0].open_time if accepted else None
                        ),
                        last_candle_close_time=(
                            accepted[-1].close_time if accepted else None
                        ),
                        truncated_by_limit=False,
                        error=f"{type(exc).__name__}: {exc}",
                    )

        results = await asyncio.gather(
            *(
                collect_series(instrument, timeframe)
                for instrument in instruments
                for timeframe in normalised_timeframes
            )
        )
        resolved_exchange_id = (
            instruments[0].exchange_id
            if instruments
            else (exchange_id or self.settings.default_exchange).lower()
        )
        return HistoricalBackfillReport(
            exchange_id=resolved_exchange_id,
            requested_start_time=start_utc,
            requested_end_time=end_utc,
            timeframes=normalised_timeframes,
            results=tuple(results),
            started_at=started_at,
            completed_at=datetime.now(UTC),
        )

    async def analyse(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
        ticker: MarketTicker | None = None,
        order_book: OrderBookSnapshot | None = None,
    ) -> MarketAnalysis:
        quality = self.quality_validator.validate_candles(
            instrument,
            timeframe,
            candles,
        )
        if not quality.is_valid:
            raise InsufficientMarketDataError(
                "Candle series failed data-quality validation; see the report before analysis."
            )
        features = self.feature_engine.calculate(
            instrument,
            timeframe,
            candles,
            ticker=ticker,
            order_book=order_book,
        )
        context = self.context_engine.classify(features)
        return MarketAnalysis(
            instrument=instrument,
            timeframe=timeframe,
            quality=quality,
            features=features,
            context=context,
        )


__all__ = [
    "MODULE_ID",
    "MODULE_NAME",
    "MarketIntelligenceError",
    "ExchangeAdapterError",
    "ExchangeRateLimitError",
    "UnsupportedInstrumentError",
    "MarketDataNormalizationError",
    "MarketDataStoreError",
    "InsufficientMarketDataError",
    "MarketIntelligenceConfig",
    "ExchangeCapabilities",
    "MarketExchangeAdapter",
    "Candle",
    "OrderBookLevel",
    "OrderBookSnapshot",
    "DataQualityIssue",
    "DataQualityReport",
    "HistoricalBackfillSeriesResult",
    "HistoricalBackfillReport",
    "HistoricalCoverageGap",
    "HistoricalCoverageReport",
    "HistoricalSyncSeriesResult",
    "HistoricalSyncReport",
    "TrendRegime",
    "VolatilityRegime",
    "MarketFeatureSet",
    "MarketContext",
    "MarketAnalysis",
    "AsyncRequestPacer",
    "BinanceSpotAdapter",
    "ExchangeAdapterRegistry",
    "HistoricalMarketDataRepository",
    "SQLiteMarketDataStore",
    "MarketDataQualityValidator",
    "MarketFeatureEngine",
    "MarketContextEngine",
    "MarketIntelligenceModule",
]
