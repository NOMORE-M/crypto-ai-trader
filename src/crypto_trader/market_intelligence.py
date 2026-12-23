"""02 — MARKET INTELLIGENCE.

Exchange integration, instrument discovery, normalised market data, historical
storage, data-quality checks, feature engineering, and market-regime context.

This is one of the five primary production modules. Exchange-specific behaviour
stays behind adapter contracts; prediction and order-execution logic do not
belong in this module.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import re
import sqlite3
import threading
from collections.abc import AsyncIterator, Iterable, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from itertools import pairwise
from pathlib import Path
from types import MappingProxyType
from typing import Any, Protocol
from urllib.parse import quote

import httpx
import websockets

from .corporate_actions import (
    CorporateActionCatalogue,
    CorporateActionDiagnostics,
    CorporateActionWindowRejected,
    instrument_identity,
)
from .foundation import (
    AppSettings,
    DomainValidationError,
    Instrument,
    MarketDataRepository,
    MarketDataSource,
    MarketObservation,
    MarketTicker,
    _to_milliseconds,
    verify_sqlite_startup_connection,
)

MODULE_ID = "02"
MODULE_NAME = "MARKET INTELLIGENCE"
_BINANCE_INTERVAL_PATTERN = re.compile(r"^[1-9][0-9]*(?:s|m|h|d|w|M)$")
_TRANSIENT_HTTP_STATUSES = frozenset({500, 502, 503, 504})
_ZERO = Decimal("0")
_ONE = Decimal("1")
_HUNDRED = Decimal("100")


def _is_valid_binance_symbol(value: str) -> bool:
    """Accept Unicode letters and digits used by Binance Spot asset symbols."""
    return 1 <= len(value) <= 30 and value.isalnum()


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


def _timeframe_duration(timeframe: str) -> timedelta:
    """Return the fixed duration used for non-calendar Binance intervals.

    Month intervals are calendar-based and must use the candle timestamps
    rather than an approximate 30-day duration.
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


def _is_valid_candle_open_time(open_time: datetime, timeframe: str) -> bool:
    """Check that a candle opens on the UTC boundary for its timeframe."""
    amount = int(timeframe[:-1])
    unit = timeframe[-1]
    value = open_time.astimezone(UTC)
    midnight = (
        value.hour == 0
        and value.minute == 0
        and value.second == 0
        and value.microsecond == 0
    )
    epoch = datetime(1970, 1, 1, tzinfo=UTC)
    if unit == "s":
        elapsed_seconds = (value - epoch) // timedelta(seconds=1)
        return value.microsecond == 0 and elapsed_seconds % amount == 0
    if unit == "m":
        elapsed_minutes = (value - epoch) // timedelta(minutes=1)
        return (
            value.second == 0
            and value.microsecond == 0
            and elapsed_minutes % amount == 0
        )
    if unit == "h":
        elapsed_hours = (value - epoch) // timedelta(hours=1)
        return (
            value.minute == 0
            and value.second == 0
            and value.microsecond == 0
            and elapsed_hours % amount == 0
        )
    if unit == "d":
        epoch_date = datetime(1970, 1, 1, tzinfo=UTC).date()
        return midnight and (value.date() - epoch_date).days % amount == 0
    if unit == "w":
        epoch_monday = datetime(1970, 1, 5, tzinfo=UTC).date()
        elapsed_days = (value.date() - epoch_monday).days
        return (
            midnight
            and value.weekday() == 0
            and elapsed_days >= 0
            and (elapsed_days // 7) % amount == 0
        )
    month_index = value.year * 12 + value.month - 1
    epoch_month_index = 1970 * 12
    return (
        midnight
        and value.day == 1
        and (month_index - epoch_month_index) % amount == 0
    )


def _advance_candle_open_time(open_time: datetime, timeframe: str) -> datetime:
    """Advance one candle interval, using calendar arithmetic for months."""
    amount = int(timeframe[:-1])
    if timeframe[-1] != "M":
        return open_time + _timeframe_duration(timeframe)
    month_index = open_time.year * 12 + open_time.month - 1 + amount
    year, month_zero = divmod(month_index, 12)
    return datetime(year, month_zero + 1, 1, tzinfo=UTC)


def _candle_interval_gap(
    previous_open: datetime,
    current_open: datetime,
    timeframe: str,
) -> tuple[int, bool]:
    """Return missing expected opens and whether the current open is off-cadence."""
    amount = int(timeframe[:-1])
    if timeframe[-1] == "M":
        previous_month = previous_open.year * 12 + previous_open.month - 1
        current_month = current_open.year * 12 + current_open.month - 1
        month_delta = current_month - previous_month
        steps, _ = divmod(month_delta, amount)
        expected_open = _advance_candle_open_time(
            previous_open.replace(day=1, hour=0, minute=0, second=0, microsecond=0),
            f"{amount}M",
        )
        if steps > 1:
            expected_open = _advance_candle_open_time(
                previous_open.replace(day=1, hour=0, minute=0, second=0, microsecond=0),
                f"{steps * amount}M",
            )
        aligned = (
            month_delta >= 0
            and month_delta % amount == 0
            and current_open == expected_open
        )
        missing = max(steps - 1, 0) if aligned else max(steps, 0)
        return missing, not aligned

    delta = current_open - previous_open
    steps, remainder = divmod(delta, _timeframe_duration(timeframe))
    if remainder == timedelta(0):
        return max(steps - 1, 0), False
    return max(steps, 0), True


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
    if not _is_valid_binance_symbol(symbol):
        raise UnsupportedInstrumentError("Instrument symbol is not a valid Binance Spot symbol.")
    return symbol


# =============================================================================
# 2. Configuration and exchange capability contracts
# =============================================================================


@dataclass(frozen=True, slots=True)
class MarketIntelligenceConfig:
    """Local, resource-aware market-data settings.

    Values are configurable through the environment. The asset universe is
    discovered from the exchange rather than an embedded allowlist. The broad
    quote-snapshot capture has a separate explicit resource ceiling.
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
    spot_microstructure_capture_enabled: bool = False
    spot_microstructure_capture_symbols: tuple[str, ...] = ()
    spot_microstructure_capture_batch_size: int = 250
    spot_depth_capture_enabled: bool = False
    spot_depth_snapshot_limit: int = 1000
    spot_quote_snapshot_capture_enabled: bool = False
    spot_quote_snapshot_max_instruments: int = 1000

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
        if not isinstance(self.spot_microstructure_capture_enabled, bool):
            raise DomainValidationError("Spot microstructure capture flag must be boolean.")
        if not isinstance(self.spot_depth_capture_enabled, bool):
            raise DomainValidationError("Spot depth capture flag must be boolean.")
        if not isinstance(self.spot_quote_snapshot_capture_enabled, bool):
            raise DomainValidationError("Spot quote snapshot capture flag must be boolean.")
        if (
            isinstance(self.spot_quote_snapshot_max_instruments, bool)
            or not isinstance(self.spot_quote_snapshot_max_instruments, int)
            or not 1 <= self.spot_quote_snapshot_max_instruments <= 5000
        ):
            raise DomainValidationError(
                "Spot quote snapshot instrument limit must be between 1 and 5000."
            )
        if self.spot_microstructure_capture_batch_size < 1:
            raise DomainValidationError("Spot microstructure capture batch size must be positive.")
        if not 5 <= self.spot_depth_snapshot_limit <= 1000:
            raise DomainValidationError(
                "Spot depth snapshot limit must be between 5 and 1000 levels."
            )
        symbols = tuple(item.strip().upper() for item in self.spot_microstructure_capture_symbols)
        if len(symbols) > 10:
            raise DomainValidationError("Spot market capture is limited to 10 instruments.")
        if len(set(symbols)) != len(symbols):
            raise DomainValidationError("Spot market capture symbols must be unique.")
        for symbol in symbols:
            parts = symbol.split("/")
            if len(parts) != 2 or not all(_is_valid_binance_symbol(part) for part in parts):
                raise DomainValidationError(
                    f"Spot market capture symbol {symbol!r} must use BASE/QUOTE format."
                )
        if (
            self.spot_microstructure_capture_enabled or self.spot_depth_capture_enabled
        ) and not symbols:
            raise DomainValidationError(
                "Spot market capture requires an explicit symbol watchlist."
            )
        object.__setattr__(self, "spot_microstructure_capture_symbols", symbols)

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> MarketIntelligenceConfig:
        """Create market-data configuration from an explicit environment map."""
        capture_enabled_text = environ.get(
            "MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED", "false"
        ).strip().lower()
        if capture_enabled_text not in {"true", "false", "1", "0", "yes", "no"}:
            raise DomainValidationError(
                "Spot microstructure capture flag must be true or false."
            )
        capture_symbols = tuple(
            item.strip().upper()
            for item in environ.get(
                "MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS", ""
            ).split(",")
            if item.strip()
        )
        depth_enabled_text = environ.get(
            "MARKET_DATA_SPOT_DEPTH_CAPTURE_ENABLED", "false"
        ).strip().lower()
        if depth_enabled_text not in {"true", "false", "1", "0", "yes", "no"}:
            raise DomainValidationError("Spot depth capture flag must be true or false.")
        quote_snapshot_enabled_text = environ.get(
            "MARKET_DATA_SPOT_QUOTE_SNAPSHOT_CAPTURE_ENABLED", "false"
        ).strip().lower()
        if quote_snapshot_enabled_text not in {"true", "false", "1", "0", "yes", "no"}:
            raise DomainValidationError(
                "Spot quote snapshot capture flag must be true or false."
            )
        try:
            return cls(
                spot_microstructure_capture_enabled=(
                    capture_enabled_text in {"true", "1", "yes"}
                ),
                spot_microstructure_capture_symbols=capture_symbols,
                spot_microstructure_capture_batch_size=int(
                    environ.get("MARKET_DATA_SPOT_MICROSTRUCTURE_BATCH_SIZE", "250")
                ),
                spot_depth_capture_enabled=(
                    depth_enabled_text in {"true", "1", "yes"}
                ),
                spot_depth_snapshot_limit=int(
                    environ.get("MARKET_DATA_SPOT_DEPTH_SNAPSHOT_LIMIT", "1000")
                ),
                spot_quote_snapshot_capture_enabled=(
                    quote_snapshot_enabled_text in {"true", "1", "yes"}
                ),
                spot_quote_snapshot_max_instruments=int(
                    environ.get("MARKET_DATA_SPOT_QUOTE_SNAPSHOT_MAX_INSTRUMENTS", "1000")
                ),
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
        except DomainValidationError:
            raise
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

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        """Return normalised OHLCV candles."""

    async def has_aggregate_trades(
        self,
        instrument: Instrument,
        start_time: datetime,
        end_time: datetime,
    ) -> bool:
        """Return whether any aggregate trade exists in [start_time, end_time)."""

    async def get_order_book(
        self,
        instrument: Instrument,
        limit: int = 20,
    ) -> OrderBookSnapshot:
        """Return a normalised level-two order-book snapshot."""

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
    taker_buy_quote_volume: Decimal | None = None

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
                or self.taker_buy_base_volume > self.base_volume
            ):
                raise DomainValidationError(
                    "Candle taker_buy_base_volume must be between zero and base_volume."
                )
        if self.taker_buy_quote_volume is not None:
            if (
                not self.taker_buy_quote_volume.is_finite()
                or self.taker_buy_quote_volume < _ZERO
                or (
                    self.quote_volume is not None
                    and self.taker_buy_quote_volume > self.quote_volume
                )
            ):
                raise DomainValidationError(
                    "Candle taker_buy_quote_volume must be non-negative and no greater "
                    "than quote_volume when quote_volume is available."
                )


@dataclass(frozen=True, slots=True)
class MarketInactivityInterval:
    """Exchange-verified interval in which no aggregate trades occurred.

    The interval uses a half-open UTC range [start_time, end_time). It records
    evidence only; it never creates synthetic OHLCV candles.
    """

    instrument: Instrument
    timeframe: str
    start_time: datetime
    end_time: datetime
    verified_at: datetime
    verification_source: str = "binance_aggTrades"

    def __post_init__(self) -> None:
        _timeframe_duration(self.timeframe)
        for name in ("start_time", "end_time", "verified_at"):
            value = getattr(self, name)
            if value.tzinfo is None or value.utcoffset() is None:
                raise DomainValidationError(f"Inactivity {name} must be timezone-aware.")
            object.__setattr__(self, name, value.astimezone(UTC))
        if self.end_time <= self.start_time:
            raise DomainValidationError("Inactivity interval end must follow its start.")
        if not self.verification_source.strip():
            raise DomainValidationError("Inactivity verification source cannot be empty.")


@dataclass(frozen=True, slots=True)
class CandleBackfillResult:
    """Evidence returned by a bounded historical-candle backfill."""

    candles_received: int
    history_exhausted: bool

    def __post_init__(self) -> None:
        if self.candles_received < 0:
            raise DomainValidationError("Backfill candle count cannot be negative.")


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
    irregular_intervals: int = 0
    misaligned_timestamps: int = 0
    verified_inactive_candles: int = 0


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
    additional_features: Mapping[str, Decimal | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        values: dict[str, Decimal | None] = {}
        for name, value in self.additional_features.items():
            if not re.fullmatch(r"[a-z][a-z0-9_.-]{0,127}", name):
                raise DomainValidationError(f"Additional feature name is invalid: {name!r}.")
            if value is not None and (not isinstance(value, Decimal) or not value.is_finite()):
                raise DomainValidationError(
                    f"Additional feature {name!r} must be a finite Decimal or None."
                )
            values[name] = value
        object.__setattr__(self, "additional_features", MappingProxyType(values))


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
    """Bounds concurrent HTTP calls, spaces starts and shares server cooldowns."""

    def __init__(self, max_concurrent_requests: int, requests_per_second: float) -> None:
        if max_concurrent_requests < 1 or requests_per_second <= 0:
            raise DomainValidationError("Invalid request pacing configuration.")
        self._semaphore = asyncio.Semaphore(max_concurrent_requests)
        self._minimum_interval = 1.0 / requests_per_second
        self._lock = asyncio.Lock()
        self._last_request_started = 0.0
        self._not_before = 0.0

    async def defer_for(self, delay_seconds: float) -> None:
        """Pause every future request slot for at least the supplied duration."""
        if not math.isfinite(delay_seconds) or delay_seconds < 0:
            raise DomainValidationError("Request cooldown must be finite and non-negative.")
        if delay_seconds == 0:
            return
        loop = asyncio.get_running_loop()
        async with self._lock:
            self._not_before = max(self._not_before, loop.time() + delay_seconds)

    @asynccontextmanager
    async def request_slot(self) -> AsyncIterator[None]:
        async with self._semaphore:
            loop = asyncio.get_running_loop()
            while True:
                async with self._lock:
                    now = loop.time()
                    next_allowed = max(
                        self._not_before,
                        self._last_request_started + self._minimum_interval,
                    )
                    wait_seconds = next_allowed - now
                    if wait_seconds <= 0:
                        self._last_request_started = now
                        break
                # Release the lock while waiting. A new 429/418 can extend the
                # shared deadline, which every waiter re-checks before starting.
                await asyncio.sleep(wait_seconds)
            yield


@dataclass(slots=True)
class _SpotMicrostructureBucket:
    """In-memory accumulator for one instrument/timeframe observation bucket."""

    instrument: Instrument
    timeframe: str
    bucket_start_ms: int
    observed_at: datetime
    complete: bool
    buyer_base_volume: Decimal = _ZERO
    seller_base_volume: Decimal = _ZERO
    buyer_quote_volume: Decimal = _ZERO
    seller_quote_volume: Decimal = _ZERO
    aggregate_trade_count: int = 0
    trade_count: int = 0
    last_price: Decimal | None = None
    last_aggregate_trade_id: int | None = None
    last_trade_time_ms: int | None = None
    book_update_id: int | None = None
    best_bid: Decimal | None = None
    best_ask: Decimal | None = None
    bid_quantity: Decimal | None = None
    ask_quantity: Decimal | None = None
    quote_observed_at_ms: int | None = None

    def to_observation(self, *, bucket_complete: bool) -> MarketObservation:
        """Convert the completed in-memory bucket to a portable stored observation."""
        return MarketObservation(
            source_id="binance-spot",
            dataset="spot_microstructure_" + self.timeframe,
            observed_at=self.observed_at,
            payload={
                "bucket_start_ms": self.bucket_start_ms,
                "timeframe": self.timeframe,
                "bucket_complete": bucket_complete,
                "buyer_base_volume": str(self.buyer_base_volume),
                "seller_base_volume": str(self.seller_base_volume),
                "buyer_quote_volume": str(self.buyer_quote_volume),
                "seller_quote_volume": str(self.seller_quote_volume),
                "aggregate_trade_count": self.aggregate_trade_count,
                "trade_count": self.trade_count,
                "last_price": str(self.last_price) if self.last_price is not None else None,
                "last_aggregate_trade_id": self.last_aggregate_trade_id,
                "last_trade_time_ms": self.last_trade_time_ms,
                "book_update_id": self.book_update_id,
                "best_bid": str(self.best_bid) if self.best_bid is not None else None,
                "best_ask": str(self.best_ask) if self.best_ask is not None else None,
                "bid_quantity": (
                    str(self.bid_quantity) if self.bid_quantity is not None else None
                ),
                "ask_quantity": (
                    str(self.ask_quantity) if self.ask_quantity is not None else None
                ),
                "quote_observed_at_ms": self.quote_observed_at_ms,
            },
            instrument=self.instrument,
            schema_version=1,
            external_id=(
                _binance_symbol(self.instrument) + ":" + str(self.bucket_start_ms)
            ),
        )


@dataclass(slots=True)
class _SequenceValidatedDepthBook:
    """Bounded local order book updated only by contiguous Binance Spot diff events."""

    instrument: Instrument
    snapshot_update_id: int
    last_update_id: int
    max_levels: int
    bids: dict[Decimal, Decimal]
    asks: dict[Decimal, Decimal]
    event_time_ms: int

    @staticmethod
    def _read_levels(
        raw_levels: object, side_name: str
    ) -> dict[Decimal, Decimal]:
        if not isinstance(raw_levels, list):
            raise MarketDataNormalizationError(
                f"Binance depth {side_name} levels are malformed."
            )
        levels: dict[Decimal, Decimal] = {}
        for raw_level in raw_levels:
            if not isinstance(raw_level, list) or len(raw_level) < 2:
                raise MarketDataNormalizationError(
                    f"Binance depth {side_name} level is malformed."
                )
            price = _decimal(raw_level[0], side_name + " price")
            quantity = _decimal(raw_level[1], side_name + " quantity")
            if price <= _ZERO or quantity < _ZERO:
                raise MarketDataNormalizationError(
                    f"Binance depth {side_name} level is outside valid bounds."
                )
            if quantity > _ZERO:
                levels[price] = quantity
        return levels

    @staticmethod
    def _integer(payload: Mapping[str, object], key: str) -> int:
        value = payload.get(key)
        if isinstance(value, bool):
            raise MarketDataNormalizationError(
                f"Binance depth update field {key!r} is malformed."
            )
        try:
            selected = int(str(value))
        except (TypeError, ValueError, OverflowError) as exc:
            raise MarketDataNormalizationError(
                f"Binance depth update field {key!r} is malformed."
            ) from exc
        if selected < 0:
            raise MarketDataNormalizationError(
                f"Binance depth update field {key!r} cannot be negative."
            )
        return selected

    @classmethod
    def from_snapshot(
        cls,
        instrument: Instrument,
        payload: Mapping[str, object],
        max_levels: int,
        observed_at_ms: int,
    ) -> _SequenceValidatedDepthBook:
        update_id = cls._integer(payload, "lastUpdateId")
        bids = cls._read_levels(payload.get("bids"), "bid")
        asks = cls._read_levels(payload.get("asks"), "ask")
        if not bids or not asks:
            raise MarketDataNormalizationError(
                "Binance depth snapshot must contain both sides of the book."
            )
        book = cls(
            instrument=instrument,
            snapshot_update_id=update_id,
            last_update_id=update_id,
            max_levels=max_levels,
            bids=bids,
            asks=asks,
            event_time_ms=observed_at_ms,
        )
        book._trim_levels()
        book._validate_uncrossed()
        return book

    def clone(self) -> _SequenceValidatedDepthBook:
        """Return an independent point-in-time copy of the local book state."""
        return _SequenceValidatedDepthBook(
            instrument=self.instrument,
            snapshot_update_id=self.snapshot_update_id,
            last_update_id=self.last_update_id,
            max_levels=self.max_levels,
            bids=dict(self.bids),
            asks=dict(self.asks),
            event_time_ms=self.event_time_ms,
        )

    def _trim_levels(self) -> None:
        if len(self.bids) > self.max_levels:
            kept_bids = sorted(self.bids, reverse=True)[: self.max_levels]
            self.bids = {price: self.bids[price] for price in kept_bids}
        if len(self.asks) > self.max_levels:
            kept_asks = sorted(self.asks)[: self.max_levels]
            self.asks = {price: self.asks[price] for price in kept_asks}

    def _validate_uncrossed(self) -> None:
        if not self.bids or not self.asks:
            raise MarketDataNormalizationError(
                "Binance depth book has an empty side after an update."
            )
        if max(self.bids) >= min(self.asks):
            raise MarketDataNormalizationError(
                "Binance depth book became crossed after an update."
            )

    def apply_update(self, payload: Mapping[str, object]) -> str:
        """Apply one diff event; return applied, stale or gap without guessing."""
        first_update_id = self._integer(payload, "U")
        final_update_id = self._integer(payload, "u")
        if final_update_id < first_update_id:
            raise MarketDataNormalizationError(
                "Binance depth update ID range is reversed."
            )
        if final_update_id <= self.last_update_id:
            return "stale"
        expected_update_id = self.last_update_id + 1
        if first_update_id > expected_update_id:
            return "gap"

        bid_updates = self._read_levels_with_zero(payload.get("b"), "bid")
        ask_updates = self._read_levels_with_zero(payload.get("a"), "ask")
        for price, quantity in bid_updates:
            if quantity == _ZERO:
                self.bids.pop(price, None)
            else:
                self.bids[price] = quantity
        for price, quantity in ask_updates:
            if quantity == _ZERO:
                self.asks.pop(price, None)
            else:
                self.asks[price] = quantity
        self._trim_levels()
        self._validate_uncrossed()
        self.last_update_id = final_update_id
        event_time = self._integer(payload, "E")
        self.event_time_ms = max(self.event_time_ms, event_time)
        return "applied"

    @staticmethod
    def _read_levels_with_zero(
        raw_levels: object, side_name: str
    ) -> tuple[tuple[Decimal, Decimal], ...]:
        if not isinstance(raw_levels, list):
            raise MarketDataNormalizationError(
                f"Binance depth {side_name} update levels are malformed."
            )
        updates: list[tuple[Decimal, Decimal]] = []
        for raw_level in raw_levels:
            if not isinstance(raw_level, list) or len(raw_level) < 2:
                raise MarketDataNormalizationError(
                    f"Binance depth {side_name} update level is malformed."
                )
            price = _decimal(raw_level[0], side_name + " price")
            quantity = _decimal(raw_level[1], side_name + " quantity")
            if price <= _ZERO or quantity < _ZERO:
                raise MarketDataNormalizationError(
                    f"Binance depth {side_name} update level is outside valid bounds."
                )
            updates.append((price, quantity))
        return tuple(updates)

    def quote_notional(self, side: str, levels: int) -> Decimal:
        selected = sorted(self.bids, reverse=True) if side == "bid" else sorted(self.asks)
        return sum(
            (price * self.bids[price] if side == "bid" else price * self.asks[price]
             for price in selected[:levels]),
            start=_ZERO,
        )

    def to_payload(self) -> dict[str, object]:
        result: dict[str, object] = {
            "depth_snapshot_update_id": self.snapshot_update_id,
            "depth_last_update_id": self.last_update_id,
            "depth_event_time_ms": self.event_time_ms,
            "depth_bid_level_count": len(self.bids),
            "depth_ask_level_count": len(self.asks),
        }
        for levels in (5, 10, 20):
            result[f"depth_top_{levels}_bid_quote_notional"] = str(
                self.quote_notional("bid", levels)
            )
            result[f"depth_top_{levels}_ask_quote_notional"] = str(
                self.quote_notional("ask", levels)
            )
        return result


@dataclass(slots=True)
class _SpotDepthBucket:
    """One candle-sized point-in-time snapshot of a validated local depth book."""

    instrument: Instrument
    timeframe: str
    bucket_start_ms: int
    bucket_complete: bool
    depth_sequence_complete: bool
    book: _SequenceValidatedDepthBook
    depth_update_count: int = 0

    def to_observation(self, *, force_incomplete: bool = False) -> MarketObservation:
        duration_ms = int(_timeframe_duration(self.timeframe).total_seconds() * 1000)
        bucket_close_ms = self.bucket_start_ms + duration_ms - 1
        payload: dict[str, object] = {
            "bucket_start_ms": self.bucket_start_ms,
            "timeframe": self.timeframe,
            "bucket_complete": self.bucket_complete and not force_incomplete,
            "depth_sequence_complete": self.depth_sequence_complete and not force_incomplete,
            "depth_update_count": self.depth_update_count,
            **self.book.to_payload(),
        }
        return MarketObservation(
            source_id="binance-spot",
            dataset="spot_depth_" + self.timeframe,
            observed_at=datetime.fromtimestamp(bucket_close_ms / 1000, tz=UTC),
            payload=payload,
            instrument=self.instrument,
            schema_version=1,
            external_id=(
                _binance_symbol(self.instrument) + ":" + str(self.bucket_start_ms)
            ),
        )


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
    ) -> Any:
        if self._closed:
            raise ExchangeAdapterError("Binance adapter is closed.")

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
                # Binance request-weight limits are shared across all concurrent
                # calls from this adapter. Extend one common deadline instead of
                # sleeping only this coroutine while sibling calls keep polling.
                await self._pacer.defer_for(max(0.0, delay))
                if attempt >= self._config.max_retries:
                    raise ExchangeRateLimitError(
                        f"Binance rate-limited a public data request (HTTP {response.status_code})."
                    )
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
            return payload

        raise ExchangeAdapterError("Binance request failed after retry attempts.") from last_error

    async def list_instruments(
        self,
        market_type: str | None = None,
    ) -> Sequence[Instrument]:
        if market_type is not None and market_type.lower() != "crypto":
            return ()
        payload = await self._request_json("/api/v3/exchangeInfo")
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
            # exchangeInfo is the source of truth for the Spot universe. Reject
            # malformed provider metadata here rather than allowing an invalid
            # Instrument to reach ticker, candle, or bootstrap requests.
            expected_symbol = f"{base_asset}{quote_asset}"
            if (
                not _is_valid_binance_symbol(base_asset)
                or not _is_valid_binance_symbol(quote_asset)
                or not _is_valid_binance_symbol(exchange_symbol)
                or exchange_symbol != expected_symbol
            ):
                self._logger.warning(
                    "Skipping Binance Spot exchangeInfo entry with invalid symbol "
                    "metadata (base=%r, quote=%r, symbol=%r).",
                    base_asset,
                    quote_asset,
                    exchange_symbol,
                )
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

    async def get_ticker(self, instrument: Instrument) -> MarketTicker:
        symbol = _binance_symbol(instrument)
        payload = await self._request_json("/api/v3/ticker/24hr", {"symbol": symbol})
        if not isinstance(payload, dict):
            raise MarketDataNormalizationError("Binance ticker response is malformed.")
        # Binance closeTime is the end of the 24-hour statistics window, not
        # the time this snapshot was received. Record local receipt time here;
        # candle timestamps are validated separately for underlying market activity.
        return MarketTicker(
            instrument=instrument,
            observed_at=datetime.now(UTC),
            last_price=_decimal(payload.get("lastPrice"), "lastPrice"),
            bid_price=_optional_positive_decimal(payload.get("bidPrice", "0"), "bidPrice"),
            ask_price=_optional_positive_decimal(payload.get("askPrice", "0"), "askPrice"),
            base_volume_24h=_decimal(payload.get("volume", "0"), "volume"),
            quote_volume_24h=_decimal(payload.get("quoteVolume", "0"), "quoteVolume"),
        )

    async def get_all_spot_book_tickers(self) -> tuple[Mapping[str, Any], ...]:
        """Fetch one public best-bid/ask snapshot for all Binance Spot symbols."""
        payload = await self._request_json("/api/v3/ticker/bookTicker")
        if not isinstance(payload, list):
            raise MarketDataNormalizationError(
                "Binance all-symbol book-ticker response must be a list."
            )
        if any(not isinstance(item, dict) for item in payload):
            raise MarketDataNormalizationError(
                "Binance all-symbol book-ticker response contains a malformed row."
            )
        return tuple(dict(item) for item in payload)

    async def get_order_book(
        self,
        instrument: Instrument,
        limit: int = 20,
    ) -> OrderBookSnapshot:
        if limit < 5 or limit > 5000:
            raise DomainValidationError("Order-book limit must be between 5 and 5000.")
        payload = await self._request_json(
            "/api/v3/depth",
            {"symbol": _binance_symbol(instrument), "limit": limit},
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

    async def has_aggregate_trades(
        self,
        instrument: Instrument,
        start_time: datetime,
        end_time: datetime,
    ) -> bool:
        """Check a bounded public aggTrades window without downloading trade history."""
        start_ms = _to_milliseconds(start_time, "aggregate-trade start_time")
        end_ms = _to_milliseconds(end_time, "aggregate-trade end_time")
        if start_ms >= end_ms:
            raise DomainValidationError("Aggregate-trade end_time must follow start_time.")

        payload = await self._request_json(
            "/api/v3/aggTrades",
            {
                "symbol": _binance_symbol(instrument),
                "startTime": start_ms,
                "endTime": end_ms - 1,
                "limit": 1,
            },
        )
        if not isinstance(payload, list):
            raise MarketDataNormalizationError(
                "Binance aggregate-trade response is malformed."
            )
        if not payload:
            return False
        trade = payload[0]
        if not isinstance(trade, dict):
            raise MarketDataNormalizationError(
                "Binance returned a malformed aggregate-trade row."
            )
        trade_time = _utc_from_milliseconds(
            trade.get("T"), "aggregate-trade time"
        )
        if not start_time.astimezone(UTC) <= trade_time < end_time.astimezone(UTC):
            raise MarketDataNormalizationError(
                "Binance aggregate-trade response falls outside the requested interval."
            )
        return True

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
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

        payload = await self._request_json("/api/v3/klines", params)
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
                    taker_buy_quote_volume=_decimal(
                        item[10], "taker buy quote volume"
                    ),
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
    ) -> AsyncIterator[MarketTicker]:
        """Stream one instrument's 24-hour ticker, reconnecting when requested.

        The caller controls how many instrument streams are active. This avoids
        silently subscribing the local PC to every discovered market at once.
        """
        symbol = quote(_binance_symbol(instrument).lower(), safe="")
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
                        yield MarketTicker(
                            instrument=instrument,
                            observed_at=_utc_from_milliseconds(event_time, "WebSocket event time"),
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


    async def stream_spot_microstructure(
        self,
        instruments: Sequence[Instrument],
        timeframe: str,
        reconnect: bool = True,
    ) -> AsyncIterator[MarketObservation]:
        """Capture Binance Spot aggregate trades and top-of-book updates.

        Each persisted observation aggregates one exchange-timeframe-sized
        bucket. The trade side follows Binance's m flag: buyer-is-maker means
        the seller was the aggressor. Best-bid/ask is top-of-book only; this
        stream does not claim to reconstruct a sequence-correct depth book.
        """
        if not instruments:
            raise DomainValidationError(
                "Spot microstructure stream requires at least one instrument."
            )
        duration = _timeframe_duration(timeframe)
        duration_ms = int(duration.total_seconds() * 1000)
        instrument_by_symbol: dict[str, Instrument] = {}
        for selected_instrument in instruments:
            if (
                selected_instrument.exchange_id != self.exchange_id
                or selected_instrument.product_type != "spot"
                or selected_instrument.market_type != "crypto"
            ):
                raise UnsupportedInstrumentError(
                    "Spot microstructure capture accepts Binance Spot instruments only."
                )
            symbol = _binance_symbol(selected_instrument).upper()
            if symbol in instrument_by_symbol:
                raise DomainValidationError(
                    "Spot microstructure stream contains duplicate instruments."
                )
            instrument_by_symbol[symbol] = selected_instrument
        if len(instrument_by_symbol) > 10:
            raise DomainValidationError(
                "Spot microstructure stream is limited to 10 instruments per connection."
            )

        stream_names = [
            symbol.lower() + "@" + stream
            for symbol in instrument_by_symbol
            for stream in ("aggTrade", "bookTicker")
        ]
        endpoint = (
            self._config.websocket_base_url.rstrip("/")
            + "/stream?streams="
            + quote("/".join(stream_names), safe="/@")
        )
        last_trade_ids: dict[str, int] = {}
        latest_quotes: dict[
            str, tuple[Decimal, Decimal, Decimal, Decimal, int, int]
        ] = {}

        while True:
            buckets: dict[str, _SpotMicrostructureBucket] = {}
            try:
                async with websockets.connect(
                    endpoint,
                    ping_interval=20,
                    ping_timeout=20,
                    close_timeout=5,
                    max_queue=1024,
                ) as connection:
                    connection_started_at = datetime.now(UTC)
                    first_bucket_ms = (
                        int(connection_started_at.timestamp() * 1000)
                        // duration_ms
                    ) * duration_ms
                    async for raw_message in connection:
                        try:
                            envelope = json.loads(raw_message)
                        except (json.JSONDecodeError, TypeError) as exc:
                            raise MarketDataNormalizationError(
                                "Binance microstructure WebSocket sent invalid JSON."
                            ) from exc
                        if not isinstance(envelope, dict):
                            continue
                        payload = envelope.get("data", envelope)
                        if not isinstance(payload, dict):
                            continue
                        stream_name = str(envelope.get("stream", "")).lower()
                        symbol = str(payload.get("s", "")).upper()
                        instrument = instrument_by_symbol.get(symbol)
                        if instrument is None:
                            continue

                        event_type = str(payload.get("e", "")).lower()
                        if event_type == "aggtrade" or stream_name.endswith("@aggtrade"):
                            selected_event = "aggtrade"
                        elif event_type == "bookticker" or stream_name.endswith("@bookticker"):
                            selected_event = "bookticker"
                        else:
                            continue

                        received_at = datetime.now(UTC)
                        received_ms = int(received_at.timestamp() * 1000)
                        bucket_start_ms = (received_ms // duration_ms) * duration_ms
                        bucket = buckets.get(symbol)
                        if bucket is not None and bucket_start_ms < bucket.bucket_start_ms:
                            # A delayed/out-of-order packet must never rewrite a later bucket.
                            continue
                        if bucket is not None and bucket_start_ms > bucket.bucket_start_ms:
                            yield bucket.to_observation(bucket_complete=bucket.complete)
                            buckets.pop(symbol, None)
                            bucket = None
                        if bucket is None:
                            bucket = _SpotMicrostructureBucket(
                                instrument=instrument,
                                timeframe=timeframe,
                                bucket_start_ms=bucket_start_ms,
                                observed_at=received_at,
                                complete=bucket_start_ms > first_bucket_ms,
                            )
                            previous_quote = latest_quotes.get(symbol)
                            if previous_quote is not None:
                                (
                                    bucket.best_bid,
                                    bucket.bid_quantity,
                                    bucket.best_ask,
                                    bucket.ask_quantity,
                                    bucket.quote_observed_at_ms,
                                    bucket.book_update_id,
                                ) = previous_quote
                            buckets[symbol] = bucket
                        if received_at > bucket.observed_at:
                            bucket.observed_at = received_at

                        if selected_event == "aggtrade":
                            try:
                                trade_id = int(str(payload.get("a")))
                                trade_time_ms = int(str(payload.get("T")))
                            except (TypeError, ValueError) as exc:
                                raise MarketDataNormalizationError(
                                    "Binance aggregate-trade identifier/time is malformed."
                                ) from exc
                            if trade_id <= last_trade_ids.get(symbol, -1):
                                continue
                            last_trade_ids[symbol] = trade_id
                            price = _decimal(payload.get("p"), "aggregate-trade price")
                            quantity = _decimal(payload.get("q"), "aggregate-trade quantity")
                            if price <= _ZERO or quantity <= _ZERO:
                                raise MarketDataNormalizationError(
                                    "Binance aggregate trade must have positive price and quantity."
                                )
                            buyer_is_maker = payload.get("m")
                            if not isinstance(buyer_is_maker, bool):
                                raise MarketDataNormalizationError(
                                    "Binance aggregate-trade maker flag is malformed."
                                )
                            try:
                                first_trade_id = int(str(payload.get("f", trade_id)))
                                final_trade_id = int(str(payload.get("l", trade_id)))
                            except (TypeError, ValueError) as exc:
                                raise MarketDataNormalizationError(
                                    "Binance aggregate-trade range is malformed."
                                ) from exc
                            underlying_count = final_trade_id - first_trade_id + 1
                            if underlying_count < 1:
                                raise MarketDataNormalizationError(
                                    "Binance aggregate-trade range is invalid."
                                )
                            quote_quantity = price * quantity
                            if buyer_is_maker:
                                bucket.seller_base_volume += quantity
                                bucket.seller_quote_volume += quote_quantity
                            else:
                                bucket.buyer_base_volume += quantity
                                bucket.buyer_quote_volume += quote_quantity
                            bucket.aggregate_trade_count += 1
                            bucket.trade_count += underlying_count
                            bucket.last_price = price
                            bucket.last_aggregate_trade_id = trade_id
                            bucket.last_trade_time_ms = trade_time_ms
                        else:
                            bid = _decimal(payload.get("b"), "book-ticker bid")
                            ask = _decimal(payload.get("a"), "book-ticker ask")
                            bid_quantity = _decimal(payload.get("B"), "book-ticker bid quantity")
                            ask_quantity = _decimal(payload.get("A"), "book-ticker ask quantity")
                            if (
                                bid <= _ZERO
                                or ask <= bid
                                or bid_quantity < _ZERO
                                or ask_quantity < _ZERO
                            ):
                                raise MarketDataNormalizationError(
                                    "Binance book-ticker quote is locked, crossed or invalid."
                                )
                            try:
                                update_id = int(str(payload.get("u")))
                            except (TypeError, ValueError) as exc:
                                raise MarketDataNormalizationError(
                                    "Binance book-ticker update identifier is malformed."
                                ) from exc
                            quote_state = (
                                bid, bid_quantity, ask, ask_quantity, received_ms, update_id
                            )
                            latest_quotes[symbol] = quote_state
                            (
                                bucket.best_bid,
                                bucket.bid_quantity,
                                bucket.best_ask,
                                bucket.ask_quantity,
                                bucket.quote_observed_at_ms,
                                bucket.book_update_id,
                            ) = quote_state
                for bucket in tuple(buckets.values()):
                    yield bucket.to_observation(bucket_complete=False)
            except asyncio.CancelledError:
                raise
            except (
                OSError,
                TimeoutError,
                websockets.exceptions.ConnectionClosed,
            ) as exc:
                for bucket in tuple(buckets.values()):
                    yield bucket.to_observation(bucket_complete=False)
                if not reconnect:
                    raise ExchangeAdapterError(
                        "Binance microstructure WebSocket connection closed."
                    ) from exc
                self._logger.warning(
                    "Binance microstructure stream disconnected; reconnecting (%s).",
                    type(exc).__name__,
                )
                await asyncio.sleep(self._config.websocket_reconnect_seconds)
                continue

            if not reconnect:
                raise ExchangeAdapterError(
                    "Binance microstructure WebSocket stream closed cleanly."
                )
            self._logger.warning(
                "Binance microstructure stream ended; reconnecting."
            )
            await asyncio.sleep(self._config.websocket_reconnect_seconds)


    async def stream_spot_depth(
        self,
        instruments: Sequence[Instrument],
        timeframe: str,
        reconnect: bool = True,
    ) -> AsyncIterator[MarketObservation]:
        """Capture candle-bucketed depth only while the Binance Spot book is in sync.

        The socket is opened before REST snapshots are requested. Diff events are
        buffered per symbol, the first event must overlap the snapshot update ID,
        and every later event must cover the next expected update ID. A gap drops
        the local book and starts a new snapshot cycle; no depth features are
        emitted for a bar that overlaps an unsynchronised interval.
        """
        if not instruments:
            raise DomainValidationError("Spot depth stream requires at least one instrument.")
        duration_ms = int(_timeframe_duration(timeframe).total_seconds() * 1000)
        instrument_by_symbol: dict[str, Instrument] = {}
        for selected_instrument in instruments:
            if (
                selected_instrument.exchange_id != self.exchange_id
                or selected_instrument.product_type != "spot"
                or selected_instrument.market_type != "crypto"
            ):
                raise UnsupportedInstrumentError(
                    "Spot depth capture accepts Binance Spot instruments only."
                )
            symbol = _binance_symbol(selected_instrument).upper()
            if symbol in instrument_by_symbol:
                raise DomainValidationError("Spot depth stream contains duplicate instruments.")
            instrument_by_symbol[symbol] = selected_instrument
        if len(instrument_by_symbol) > 10:
            raise DomainValidationError(
                "Spot depth stream is limited to 10 instruments per connection."
            )

        stream_names = [
            symbol.lower() + "@depth@100ms" for symbol in instrument_by_symbol
        ]
        endpoint = (
            self._config.websocket_base_url.rstrip("/")
            + "/stream?streams="
            + quote("/".join(stream_names), safe="/@")
        )
        max_buffered_events = max(1000, self._config.spot_depth_snapshot_limit * 2)

        async def fetch_snapshot(selected_instrument: Instrument) -> Mapping[str, object]:
            response = await self._request_json(
                "/api/v3/depth",
                {
                    "symbol": _binance_symbol(selected_instrument),
                    "limit": self._config.spot_depth_snapshot_limit,
                },
            )
            if not isinstance(response, dict):
                raise MarketDataNormalizationError(
                    "Binance depth snapshot response is malformed."
                )
            return response

        while True:
            books: dict[str, _SequenceValidatedDepthBook | None] = {
                symbol: None for symbol in instrument_by_symbol
            }
            buffers: dict[str, list[Mapping[str, object]]] = {
                symbol: [] for symbol in instrument_by_symbol
            }
            snapshot_tasks: dict[str, asyncio.Task[Mapping[str, object]] | None] = {
                symbol: None for symbol in instrument_by_symbol
            }
            snapshot_payloads: dict[str, Mapping[str, object] | None] = {
                symbol: None for symbol in instrument_by_symbol
            }
            ready_since_ms: dict[str, int | None] = {
                symbol: None for symbol in instrument_by_symbol
            }
            buckets: dict[str, _SpotDepthBucket | None] = {
                symbol: None for symbol in instrument_by_symbol
            }
            connection_started_ms = int(datetime.now(UTC).timestamp() * 1000)
            first_bucket_ms = (connection_started_ms // duration_ms) * duration_ms
            connection_error: Exception | None = None

            def new_bucket(
                symbol: str,
                bucket_start_ms: int,
                *,
                books: dict[str, _SequenceValidatedDepthBook | None] = books,
                ready_since_ms: dict[str, int | None] = ready_since_ms,
                first_bucket_ms: int = first_bucket_ms,
            ) -> _SpotDepthBucket | None:
                book = books[symbol]
                if book is None:
                    return None
                ready_ms = ready_since_ms[symbol]
                bucket_complete = bucket_start_ms > first_bucket_ms
                sequence_complete = (
                    bucket_complete and ready_ms is not None and ready_ms <= bucket_start_ms
                )
                return _SpotDepthBucket(
                    instrument=instrument_by_symbol[symbol],
                    timeframe=timeframe,
                    bucket_start_ms=bucket_start_ms,
                    bucket_complete=bucket_complete,
                    depth_sequence_complete=sequence_complete,
                    book=book.clone(),
                )

            def advance_buckets(
                now_ms: int,
                *,
                books: dict[str, _SequenceValidatedDepthBook | None] = books,
                buckets: dict[str, _SpotDepthBucket | None] = buckets,
                new_bucket: Any = new_bucket,
            ) -> list[MarketObservation]:
                completed: list[MarketObservation] = []
                for symbol in instrument_by_symbol:
                    book = books[symbol]
                    if book is None:
                        continue
                    bucket = buckets[symbol]
                    if bucket is None:
                        bucket_start = (now_ms // duration_ms) * duration_ms
                        buckets[symbol] = new_bucket(symbol, bucket_start)
                        continue
                    while now_ms >= bucket.bucket_start_ms + duration_ms:
                        completed.append(bucket.to_observation())
                        next_start = bucket.bucket_start_ms + duration_ms
                        buckets[symbol] = new_bucket(symbol, next_start)
                        bucket = buckets[symbol]
                        if bucket is None:
                            break
                return completed

            def mark_depth_update(
                symbol: str,
                book: _SequenceValidatedDepthBook,
                update_count: int,
                now_ms: int,
                *,
                buckets: dict[str, _SpotDepthBucket | None] = buckets,
                new_bucket: Any = new_bucket,
            ) -> None:
                bucket = buckets[symbol]
                if bucket is None:
                    bucket_start = (now_ms // duration_ms) * duration_ms
                    bucket = new_bucket(symbol, bucket_start)
                    buckets[symbol] = bucket
                if bucket is not None:
                    bucket.book = book.clone()
                    bucket.depth_update_count += update_count

            def attempt_snapshot_sync(
                symbol: str,
                now_ms: int,
                *,
                snapshot_tasks: dict[
                    str, asyncio.Task[Mapping[str, object]] | None
                ] = snapshot_tasks,
                snapshot_payloads: dict[str, Mapping[str, object] | None] = snapshot_payloads,
                buffers: dict[str, list[Mapping[str, object]]] = buffers,
                books: dict[str, _SequenceValidatedDepthBook | None] = books,
                ready_since_ms: dict[str, int | None] = ready_since_ms,
                buckets: dict[str, _SpotDepthBucket | None] = buckets,
                new_bucket: Any = new_bucket,
                mark_depth_update: Any = mark_depth_update,
            ) -> None:
                task = snapshot_tasks[symbol]
                if task is not None and task.done():
                    snapshot_payloads[symbol] = task.result()
                    snapshot_tasks[symbol] = None
                snapshot_payload = snapshot_payloads[symbol]
                if snapshot_payload is None or not buffers[symbol]:
                    return
                candidate = _SequenceValidatedDepthBook.from_snapshot(
                    instrument_by_symbol[symbol],
                    snapshot_payload,
                    self._config.spot_depth_snapshot_limit,
                    now_ms,
                )
                fresh_events = [
                    event for event in buffers[symbol]
                    if _SequenceValidatedDepthBook._integer(event, "u")
                    > candidate.last_update_id
                ]
                applied_count = 0
                for index, buffered_event in enumerate(fresh_events):
                    first_update = _SequenceValidatedDepthBook._integer(
                        buffered_event, "U"
                    )
                    final_update = _SequenceValidatedDepthBook._integer(
                        buffered_event, "u"
                    )
                    expected_update = candidate.last_update_id + 1
                    if index == 0 and not (
                        first_update <= expected_update <= final_update
                    ):
                        # The REST snapshot is behind the first buffered event.
                        # Fetch a newer snapshot instead of assuming a complete book.
                        buffers[symbol] = fresh_events
                        snapshot_payloads[symbol] = None
                        snapshot_tasks[symbol] = asyncio.create_task(
                            fetch_snapshot(instrument_by_symbol[symbol])
                        )
                        return
                    status = candidate.apply_update(buffered_event)
                    if status == "gap":
                        buffers[symbol] = fresh_events[index:]
                        snapshot_payloads[symbol] = None
                        snapshot_tasks[symbol] = asyncio.create_task(
                            fetch_snapshot(instrument_by_symbol[symbol])
                        )
                        return
                    if status == "applied":
                        applied_count += 1
                buffers[symbol] = []
                if not applied_count:
                    # A snapshot is not sequence-synchronised until a diff event
                    # bridges its next update ID. Keep the snapshot for the next event.
                    return
                snapshot_payloads[symbol] = None
                books[symbol] = candidate
                ready_since_ms[symbol] = now_ms
                if buckets[symbol] is None:
                    bucket_start = (now_ms // duration_ms) * duration_ms
                    buckets[symbol] = new_bucket(symbol, bucket_start)
                mark_depth_update(symbol, candidate, applied_count, now_ms)

            def restart_symbol_sync(
                symbol: str,
                *,
                current_buckets: dict[str, _SpotDepthBucket | None] = buckets,
                current_books: dict[str, _SequenceValidatedDepthBook | None] = books,
                current_ready_since_ms: dict[str, int | None] = ready_since_ms,
                current_buffers: dict[str, list[Mapping[str, object]]] = buffers,
                current_snapshot_payloads: dict[
                    str, Mapping[str, object] | None
                ] = snapshot_payloads,
                current_snapshot_tasks: dict[
                    str, asyncio.Task[Mapping[str, object]] | None
                ] = snapshot_tasks,
            ) -> None:
                """Invalidate this symbol's current bucket and obtain a fresh snapshot."""
                current_bucket = current_buckets[symbol]
                if current_bucket is not None:
                    current_bucket.depth_sequence_complete = False
                current_books[symbol] = None
                current_ready_since_ms[symbol] = None
                current_buffers[symbol] = []
                current_snapshot_payloads[symbol] = None
                previous_task = current_snapshot_tasks[symbol]
                if previous_task is not None and not previous_task.done():
                    previous_task.cancel()
                current_snapshot_tasks[symbol] = asyncio.create_task(
                    fetch_snapshot(instrument_by_symbol[symbol])
                )

            try:
                async with websockets.connect(
                    endpoint,
                    ping_interval=20,
                    ping_timeout=20,
                    close_timeout=5,
                    max_queue=4096,
                ) as connection:
                    for symbol, selected_instrument in instrument_by_symbol.items():
                        snapshot_tasks[symbol] = asyncio.create_task(
                            fetch_snapshot(selected_instrument)
                        )
                        snapshot_payloads[symbol] = None
                    await asyncio.sleep(0)
                    iterator = connection.__aiter__()
                    while True:
                        now_ms = int(datetime.now(UTC).timestamp() * 1000)
                        for symbol in instrument_by_symbol:
                            if books[symbol] is None:
                                try:
                                    attempt_snapshot_sync(symbol, now_ms)
                                except MarketDataNormalizationError as exc:
                                    self._logger.warning(
                                        "Invalid Binance depth snapshot/update for %s; "
                                        "discarding the local book and resynchronising (%s).",
                                        symbol,
                                        type(exc).__name__,
                                    )
                                    restart_symbol_sync(symbol)
                        for observation in advance_buckets(now_ms):
                            yield observation
                        try:
                            raw_message = await asyncio.wait_for(
                                anext(iterator), timeout=0.25
                            )
                        except TimeoutError:
                            continue
                        except StopAsyncIteration:
                            break

                        try:
                            envelope = json.loads(raw_message)
                        except (json.JSONDecodeError, TypeError) as exc:
                            raise MarketDataNormalizationError(
                                "Binance depth WebSocket sent invalid JSON."
                            ) from exc
                        if not isinstance(envelope, dict):
                            continue
                        payload = envelope.get("data", envelope)
                        if not isinstance(payload, dict):
                            continue
                        stream_name = str(envelope.get("stream", "")).lower()
                        if (
                            str(payload.get("e", "")).lower() != "depthupdate"
                            and not stream_name.endswith("@depth@100ms")
                            and not stream_name.endswith("@depth")
                        ):
                            continue
                        symbol = str(payload.get("s", "")).upper()
                        if symbol not in instrument_by_symbol:
                            continue
                        received_ms = int(datetime.now(UTC).timestamp() * 1000)
                        # Finalise any bar that ended while this socket read was
                        # pending before applying the newly received update.
                        for observation in advance_buckets(received_ms):
                            yield observation

                        if books[symbol] is None:
                            if len(buffers[symbol]) >= max_buffered_events:
                                buffers[symbol].clear()
                                previous_task = snapshot_tasks[symbol]
                                if previous_task is not None and not previous_task.done():
                                    previous_task.cancel()
                                snapshot_payloads[symbol] = None
                                snapshot_tasks[symbol] = asyncio.create_task(
                                    fetch_snapshot(instrument_by_symbol[symbol])
                                )
                            buffers[symbol].append(payload)
                            try:
                                attempt_snapshot_sync(symbol, received_ms)
                            except MarketDataNormalizationError as exc:
                                self._logger.warning(
                                    "Invalid buffered Binance depth for %s; "
                                    "discarding the local book and resynchronising (%s).",
                                    symbol,
                                    type(exc).__name__,
                                )
                                restart_symbol_sync(symbol)
                            continue

                        book = books[symbol]
                        if book is None:
                            continue
                        try:
                            status = book.apply_update(payload)
                        except MarketDataNormalizationError as exc:
                            self._logger.warning(
                                "Invalid Binance depth update for %s; "
                                "discarding the local book and resynchronising (%s).",
                                symbol,
                                type(exc).__name__,
                            )
                            restart_symbol_sync(symbol)
                            continue
                        if status == "stale":
                            continue
                        if status == "gap":
                            current_bucket = buckets[symbol]
                            if current_bucket is not None:
                                current_bucket.depth_sequence_complete = False
                            books[symbol] = None
                            ready_since_ms[symbol] = None
                            buffers[symbol] = [payload]
                            snapshot_payloads[symbol] = None
                            snapshot_tasks[symbol] = asyncio.create_task(
                                fetch_snapshot(instrument_by_symbol[symbol])
                            )
                            continue
                        mark_depth_update(symbol, book, 1, received_ms)
            except asyncio.CancelledError:
                for task in snapshot_tasks.values():
                    if task is not None and not task.done():
                        task.cancel()
                raise
            except (
                OSError,
                TimeoutError,
                MarketDataNormalizationError,
                websockets.exceptions.ConnectionClosed,
            ) as exc:
                connection_error = exc
            finally:
                for task in snapshot_tasks.values():
                    if task is not None and not task.done():
                        task.cancel()

            for bucket in tuple(buckets.values()):
                if bucket is not None:
                    yield bucket.to_observation(force_incomplete=True)

            if connection_error is not None:
                if not reconnect:
                    raise ExchangeAdapterError(
                        "Binance Spot depth WebSocket connection closed."
                    ) from connection_error
                self._logger.warning(
                    "Binance Spot depth stream disconnected; resynchronising snapshots (%s).",
                    type(connection_error).__name__,
                )
                await asyncio.sleep(self._config.websocket_reconnect_seconds)
                continue
            if not reconnect:
                raise ExchangeAdapterError(
                    "Binance Spot depth WebSocket stream closed cleanly."
                )
            self._logger.warning(
                "Binance Spot depth stream ended; reconnecting with fresh snapshots."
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


class HistoricalMarketDataRepository(MarketDataRepository, Protocol):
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

    async def save_inactive_interval(self, interval: MarketInactivityInterval) -> None:
        """Persist independently verified zero-trade coverage."""

    async def get_inactive_intervals(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> tuple[MarketInactivityInterval, ...]:
        """Read verified zero-trade intervals overlapping the requested range."""

    async def save_observations(self, observations: Sequence[MarketObservation]) -> None:
        """Persist generic, point-in-time source data."""

    async def get_observations(
        self, instrument: Instrument | None = None,
        datasets: Sequence[str] | None = None,
        start_time: datetime | None = None, end_time: datetime | None = None,
        limit: int = 1000,
    ) -> tuple[MarketObservation, ...]:
        """Read global and/or instrument-scoped observations in time order."""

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
            self._connection.execute("PRAGMA foreign_keys = ON")
            verify_sqlite_startup_connection(self._connection, "market-data store")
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
            CREATE INDEX IF NOT EXISTS idx_tickers_latest
                ON market_tickers (
                    exchange_id, market_type, product_type, symbol, observed_at_ms DESC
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
                taker_buy_quote_volume TEXT,
                PRIMARY KEY (
                    exchange_id, market_type, product_type, symbol, timeframe, open_time_ms
                )
            );
            CREATE TABLE IF NOT EXISTS market_observations (
                observation_id TEXT PRIMARY KEY, source_id TEXT NOT NULL,
                dataset TEXT NOT NULL, schema_version INTEGER NOT NULL,
                exchange_id TEXT, symbol TEXT, instrument_json TEXT,
                observed_at_ms INTEGER NOT NULL, external_id TEXT, payload_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_observations_scope_time
                ON market_observations (source_id, dataset, exchange_id, symbol, observed_at_ms);
            CREATE INDEX IF NOT EXISTS idx_observations_dataset_time
                ON market_observations (dataset, observed_at_ms);
            -- Instrument-scoped training queries do not constrain source_id or dataset.
            -- These indexes prevent one full observation-table scan per instrument once
            -- broad quote snapshots increase the table by tens of millions of rows.
            CREATE INDEX IF NOT EXISTS idx_observations_instrument_time
                ON market_observations (exchange_id, symbol, observed_at_ms);
            CREATE INDEX IF NOT EXISTS idx_observations_global_time
                ON market_observations (observed_at_ms)
                WHERE instrument_json IS NULL;

            CREATE TABLE IF NOT EXISTS market_inactive_intervals (
                exchange_id TEXT NOT NULL,
                market_type TEXT NOT NULL,
                product_type TEXT NOT NULL,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                start_time_ms INTEGER NOT NULL,
                end_time_ms INTEGER NOT NULL,
                verified_at_ms INTEGER NOT NULL,
                verification_source TEXT NOT NULL,
                PRIMARY KEY (
                    exchange_id, market_type, product_type, symbol, timeframe,
                    start_time_ms, end_time_ms
                )
            );
            CREATE INDEX IF NOT EXISTS idx_inactive_intervals_range
                ON market_inactive_intervals (
                    exchange_id, market_type, product_type, symbol, timeframe,
                    start_time_ms, end_time_ms
                );
            """
        )
        # Existing databases may have a legacy candle table without the scope
        # columns. Add those columns before creating the scope-aware index.
        self._ensure_candle_scope_columns()
        self._connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_candles_range
            ON market_candles (
                exchange_id, market_type, product_type, symbol, timeframe, open_time_ms
            )
            """
        )

    def _ensure_candle_scope_columns(self) -> None:
        """Add scope and taker-quote columns to databases from earlier schemas.

        Older local databases stored only one market/product per symbol and did
        not retain taker-buy quote volume. Scope defaults preserve old rows;
        the newly-added quote-flow column remains NULL until refreshed candles
        supply the actual exchange value.
        """
        columns = {
            str(row["name"])
            for row in self._connection.execute("PRAGMA table_info(market_candles)")
        }
        if "market_type" not in columns:
            self._connection.execute(
                "ALTER TABLE market_candles "
                "ADD COLUMN market_type TEXT NOT NULL DEFAULT 'crypto'"
            )
        if "product_type" not in columns:
            self._connection.execute(
                "ALTER TABLE market_candles "
                "ADD COLUMN product_type TEXT NOT NULL DEFAULT 'spot'"
            )
        if "taker_buy_quote_volume" not in columns:
            self._connection.execute(
                "ALTER TABLE market_candles ADD COLUMN taker_buy_quote_volume TEXT"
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
                    str(candle.taker_buy_quote_volume)
                    if candle.taker_buy_quote_volume is not None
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
                            base_volume, quote_volume, trade_count, taker_buy_base_volume,
                            taker_buy_quote_volume
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                taker_buy_quote_volume=(
                    Decimal(row["taker_buy_quote_volume"])
                    if row["taker_buy_quote_volume"] is not None
                    else None
                ),
            )
            for row in rows
        )

    async def save_inactive_interval(self, interval: MarketInactivityInterval) -> None:
        await asyncio.to_thread(self._save_inactive_interval_sync, interval)

    def _save_inactive_interval_sync(self, interval: MarketInactivityInterval) -> None:
        instrument = interval.instrument
        row = (
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol,
            interval.timeframe,
            _to_milliseconds(interval.start_time, "inactivity start_time"),
            _to_milliseconds(interval.end_time, "inactivity end_time"),
            _to_milliseconds(interval.verified_at, "inactivity verified_at"),
            interval.verification_source,
        )
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    self._connection.execute(
                        """
                        INSERT OR REPLACE INTO market_inactive_intervals (
                            exchange_id, market_type, product_type, symbol, timeframe,
                            start_time_ms, end_time_ms, verified_at_ms, verification_source
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        row,
                    )
            except sqlite3.Error as exc:
                raise MarketDataStoreError(
                    "Could not save verified market-inactivity interval."
                ) from exc

    async def get_inactive_intervals(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> tuple[MarketInactivityInterval, ...]:
        return await asyncio.to_thread(
            self._get_inactive_intervals_sync,
            instrument,
            timeframe,
            start_time,
            end_time,
        )

    def _get_inactive_intervals_sync(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None,
        end_time: datetime | None,
    ) -> tuple[MarketInactivityInterval, ...]:
        _timeframe_duration(timeframe)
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
            clauses.append("end_time_ms > ?")
            values.append(_to_milliseconds(start_time, "inactivity query start_time"))
        if end_time is not None:
            clauses.append("start_time_ms < ?")
            values.append(_to_milliseconds(end_time, "inactivity query end_time"))
        with self._lock:
            self._ensure_open()
            try:
                rows = self._connection.execute(
                    "SELECT * FROM market_inactive_intervals WHERE "
                    + " AND ".join(clauses)
                    + " ORDER BY start_time_ms ASC",
                    values,
                ).fetchall()
            except sqlite3.Error as exc:
                raise MarketDataStoreError(
                    "Could not read verified market-inactivity intervals."
                ) from exc
        return tuple(
            MarketInactivityInterval(
                instrument=instrument,
                timeframe=timeframe,
                start_time=_utc_from_milliseconds(
                    row["start_time_ms"], "inactivity start_time"
                ),
                end_time=_utc_from_milliseconds(
                    row["end_time_ms"], "inactivity end_time"
                ),
                verified_at=_utc_from_milliseconds(
                    row["verified_at_ms"], "inactivity verified_at"
                ),
                verification_source=str(row["verification_source"]),
            )
            for row in rows
        )

    async def save_observations(self, observations: Sequence[MarketObservation]) -> None:
        await asyncio.to_thread(self._save_observations_sync, tuple(observations))

    def _save_observations_sync(self, observations: tuple[MarketObservation, ...]) -> None:
        rows: list[tuple[object, ...]] = []
        for item in observations:
            inst = item.instrument
            data = None
            exchange_id = symbol = None
            instrument_key = "global"
            if inst is not None:
                exchange_id, symbol = inst.exchange_id, inst.symbol
                # Product identity is part of the instrument key: one venue can
                # expose the same symbol in Spot, Margin and derivatives markets.
                instrument_key = "|".join((
                    inst.exchange_id,
                    inst.market_type,
                    inst.product_type,
                    inst.symbol,
                ))
                data = {
                    "exchange_id": inst.exchange_id, "symbol": inst.symbol,
                    "base_asset": inst.base_asset, "quote_asset": inst.quote_asset,
                    "market_type": inst.market_type, "product_type": inst.product_type,
                    "supports_long": inst.supports_long,
                    "supports_short": inst.supports_short,
                    "is_active": inst.is_active,
                    "min_quantity": (
                        str(inst.min_quantity) if inst.min_quantity is not None else None
                    ),
                    "min_notional": (
                        str(inst.min_notional) if inst.min_notional is not None else None
                    ),
                    "price_increment": (
                        str(inst.price_increment) if inst.price_increment is not None else None
                    ),
                    "quantity_increment": (
                        str(inst.quantity_increment)
                        if inst.quantity_increment is not None else None
                    ),
                }
            identity = "|".join((
                item.source_id,
                item.dataset,
                str(item.schema_version),
                instrument_key,
                item.external_id or item.observed_at.isoformat(),
            ))
            rows.append((
                hashlib.sha256(identity.encode()).hexdigest(), item.source_id, item.dataset,
                item.schema_version, exchange_id, symbol,
                (
                    json.dumps(data, separators=(",", ":"), sort_keys=True)
                    if data is not None else None
                ),
                _to_milliseconds(item.observed_at, "observation observed_at"),
                item.external_id,
                json.dumps(
                    dict(item.payload),
                    allow_nan=False,
                    separators=(",", ":"),
                    sort_keys=True,
                ),
            ))
        if not rows:
            return
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    self._connection.executemany(
                        """INSERT OR REPLACE INTO market_observations
                        (observation_id,source_id,dataset,schema_version,exchange_id,symbol,
                         instrument_json,observed_at_ms,external_id,payload_json)
                        VALUES (?,?,?,?,?,?,?,?,?,?)""", rows,
                    )
            except (sqlite3.Error, TypeError, ValueError) as exc:
                raise MarketDataStoreError("Could not save market observations.") from exc

    async def get_observations(
        self, instrument: Instrument | None = None,
        datasets: Sequence[str] | None = None,
        start_time: datetime | None = None, end_time: datetime | None = None,
        limit: int = 1000,
    ) -> tuple[MarketObservation, ...]:
        return await asyncio.to_thread(
            self._get_observations_sync,
            instrument,
            tuple(datasets) if datasets is not None else None,
            start_time,
            end_time,
            limit,
        )

    def _get_observations_sync(
        self, instrument: Instrument | None, datasets: tuple[str, ...] | None,
        start_time: datetime | None, end_time: datetime | None, limit: int,
    ) -> tuple[MarketObservation, ...]:
        if not 1 <= limit <= 200_000:
            raise DomainValidationError("Observation query limit must be between 1 and 200000.")
        clauses: list[str] = []
        values: list[object] = []
        if instrument is None:
            clauses.append("instrument_json IS NULL")
        else:
            clauses.append(
                "(instrument_json IS NULL OR (exchange_id=? AND symbol=? "
                "AND json_extract(instrument_json, '$.market_type')=? "
                "AND json_extract(instrument_json, '$.product_type')=?))"
            )
            values.extend((
                instrument.exchange_id,
                instrument.symbol,
                instrument.market_type,
                instrument.product_type,
            ))
        if datasets is not None:
            if not datasets:
                return ()
            clauses.append("dataset IN (" + ",".join("?" for _ in datasets) + ")")
            values.extend(item.strip().lower() for item in datasets)
        if start_time is not None:
            clauses.append("observed_at_ms>=?")
            values.append(_to_milliseconds(start_time, "observation start_time"))
        if end_time is not None:
            clauses.append("observed_at_ms<=?")
            values.append(_to_milliseconds(end_time, "observation end_time"))
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                "SELECT * FROM market_observations WHERE " + (" AND ".join(clauses) or "1=1")
                + " ORDER BY observed_at_ms DESC LIMIT ?", (*values, limit),
            ).fetchall()
        result: list[MarketObservation] = []
        for row in reversed(rows):
            raw = json.loads(str(row["instrument_json"])) if row["instrument_json"] else None
            stored_instrument = None
            if raw is not None:
                stored_instrument = Instrument(
                    exchange_id=str(raw["exchange_id"]), symbol=str(raw["symbol"]),
                    base_asset=str(raw["base_asset"]),
                    quote_asset=str(raw["quote_asset"]),
                    market_type=str(raw["market_type"]),
                    product_type=str(raw["product_type"]),
                    supports_long=bool(raw["supports_long"]),
                    supports_short=bool(raw["supports_short"]),
                    is_active=bool(raw["is_active"]),
                    min_quantity=(
                        Decimal(str(raw["min_quantity"]))
                        if raw["min_quantity"] is not None else None
                    ),
                    min_notional=(
                        Decimal(str(raw["min_notional"]))
                        if raw["min_notional"] is not None else None
                    ),
                    price_increment=(
                        Decimal(str(raw["price_increment"]))
                        if raw["price_increment"] is not None else None
                    ),
                    quantity_increment=(
                        Decimal(str(raw["quantity_increment"]))
                        if raw["quantity_increment"] is not None else None
                    ),
                )
            result.append(MarketObservation(
                source_id=str(row["source_id"]), dataset=str(row["dataset"]),
                observed_at=_utc_from_milliseconds(row["observed_at_ms"], "observation timestamp"),
                payload=json.loads(str(row["payload_json"])), instrument=stored_instrument,
                schema_version=int(row["schema_version"]),
                external_id=str(row["external_id"]) if row["external_id"] is not None else None,
            ))
        return tuple(result)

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
    """Checks candle ordering, alignment, cadence, gaps and empty datasets."""

    def validate_candles(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
        verified_inactive_intervals: Sequence[MarketInactivityInterval] = (),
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
        verified_inactive_candles = 0
        irregular_intervals = 0
        misaligned_timestamps = 0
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
            if not _is_valid_candle_open_time(candle.open_time, timeframe):
                misaligned_timestamps += 1
            if candle.open_time in seen:
                duplicates += 1
            seen.add(candle.open_time)

            if previous is not None:
                if candle.open_time <= previous.open_time:
                    out_of_order += 1
                else:
                    missing, irregular = _candle_interval_gap(
                        previous.open_time, candle.open_time, timeframe
                    )
                    if missing and not irregular:
                        gap_start = previous.close_time + timedelta(milliseconds=1)
                        gap_end = candle.open_time
                        if _verified_inactive_gap_is_covered(
                            instrument,
                            timeframe,
                            gap_start,
                            gap_end,
                            verified_inactive_intervals,
                        ):
                            verified_inactive_candles += missing
                        else:
                            missing_intervals += missing
                    irregular_intervals += int(irregular)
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
                    f"Found {missing_intervals} unresolved missing candle intervals.",
                    "error",
                )
            )
        if verified_inactive_candles:
            issues.append(
                DataQualityIssue(
                    "verified_inactivity",
                    (
                        f"Found {verified_inactive_candles} candle intervals with no "
                        "aggregate trades, verified against the exchange."
                    ),
                    "warning",
                )
            )
        if irregular_intervals:
            issues.append(
                DataQualityIssue(
                    "irregular_intervals",
                    (
                        f"Found {irregular_intervals} candle transitions off the expected "
                        "timeframe cadence."
                    ),
                    "error",
                )
            )
        if misaligned_timestamps:
            issues.append(
                DataQualityIssue(
                    "misaligned_timestamps",
                    (
                        f"Found {misaligned_timestamps} candle opens outside their UTC "
                        "timeframe boundary."
                    ),
                    "error",
                )
            )

        score = max(
            _ZERO,
            _HUNDRED
            - Decimal(duplicates * 25)
            - Decimal(out_of_order * 25)
            - Decimal(missing_intervals * 2)
            - Decimal(irregular_intervals * 25)
            - Decimal(misaligned_timestamps * 25),
        )
        is_valid = (
            duplicates == 0
            and out_of_order == 0
            and missing_intervals == 0
            and irregular_intervals == 0
            and misaligned_timestamps == 0
            and not any(issue.severity == "error" for issue in issues)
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
            irregular_intervals=irregular_intervals,
            misaligned_timestamps=misaligned_timestamps,
            verified_inactive_candles=verified_inactive_candles,
        )


# =============================================================================
# 8. Feature engineering
# =============================================================================


def _verified_inactive_gap_is_covered(
    instrument: Instrument,
    timeframe: str,
    gap_start: datetime,
    gap_end: datetime,
    intervals: Sequence[MarketInactivityInterval],
) -> bool:
    """Return true only when matching verified intervals cover the entire gap."""
    matching = sorted(
        (
            item for item in intervals
            if item.instrument == instrument and item.timeframe == timeframe
            and item.start_time < gap_end and item.end_time > gap_start
        ),
        key=lambda item: item.start_time,
    )
    cursor = gap_start
    for item in matching:
        if item.start_time > cursor:
            return False
        cursor = max(cursor, item.end_time)
        if cursor >= gap_end:
            return True
    return False


def _same_instrument_identity(
    left: Instrument | None,
    right: Instrument,
) -> bool:
    """Compare stable exchange identity, ignoring mutable listing/trading filters."""
    return (
        left is not None
        and left.exchange_id == right.exchange_id
        and left.market_type == right.market_type
        and left.product_type == right.product_type
        and left.symbol == right.symbol
    )


def _mean(values: Sequence[Decimal]) -> Decimal | None:
    if not values:
        return None
    return sum(values, start=_ZERO) / Decimal(len(values))


class MarketFeatureProvider(Protocol):
    """Plug-in that maps source observations to namespaced numeric features."""

    @property
    def namespace(self) -> str: ...

    def calculate(
        self, instrument: Instrument, timeframe: str, candles: Sequence[Candle],
        ticker: MarketTicker | None, order_book: OrderBookSnapshot | None,
        observations: Sequence[MarketObservation],
    ) -> Mapping[str, Decimal | None]: ...


class SpotMicrostructureFeatureProvider:
    """Point-in-time features from persisted Binance Spot aggTrade/bookTicker buckets."""

    namespace = "spot_flow"

    @staticmethod
    def _decimal(payload: Mapping[str, object], key: str) -> Decimal | None:
        value = payload.get(key)
        if value is None:
            return None
        try:
            selected = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError):
            return None
        return selected if selected.is_finite() else None

    @staticmethod
    def _integer(payload: Mapping[str, object], key: str) -> int | None:
        value = payload.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            return None
        try:
            return int(value)
        except (TypeError, ValueError, OverflowError):
            return None

    def calculate(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
        ticker: MarketTicker | None,
        order_book: OrderBookSnapshot | None,
        observations: Sequence[MarketObservation],
    ) -> Mapping[str, Decimal | None]:
        """Return bar-window flow plus a fresh top-of-book spread/imbalance."""
        if not candles:
            return {}
        duration_ms = int(_timeframe_duration(timeframe).total_seconds() * 1000)
        latest = candles[-1]
        latest_start_ms = _to_milliseconds(latest.open_time, "latest candle open_time")
        latest_close_ms = _to_milliseconds(latest.close_time, "latest candle close_time")
        flow_dataset = "spot_microstructure_" + timeframe
        quote_dataset = "spot_quote_snapshot_" + timeframe
        buckets: dict[int, Mapping[str, object]] = {}
        quote_candidates: list[tuple[int, Mapping[str, object]]] = []
        oldest_required_ms = latest_start_ms - (480 * duration_ms)
        # Repository and training callers already supply chronological observations.
        # Keep the provider deterministic for other callers too, without sorting the
        # normal path or scanning beyond the bounded 480-bar feature window.
        ordered_observations = observations
        if any(
            observations[index].observed_at > observations[index + 1].observed_at
            for index in range(len(observations) - 1)
        ):
            ordered_observations = tuple(
                sorted(observations, key=lambda item: item.observed_at)
            )
        # Only the trailing 480-bar feature window can contribute to flow, while
        # spread only uses a quote no older than two bars. Walking backwards avoids
        # scanning tens of thousands of retained quote snapshots for every feature row.
        for observation in reversed(ordered_observations):
            observation_ms = _to_milliseconds(
                observation.observed_at,
                "Spot feature observation timestamp",
            )
            if observation_ms < oldest_required_ms:
                break
            if (
                not _same_instrument_identity(observation.instrument, instrument)
                or observation.dataset not in {flow_dataset, quote_dataset}
                or observation.schema_version != 1
                or observation.observed_at > latest.close_time
            ):
                continue
            payload = observation.payload
            bucket_start = self._integer(payload, "bucket_start_ms")
            if bucket_start is None or bucket_start > latest_start_ms:
                continue
            if observation.dataset == flow_dataset:
                buckets[bucket_start] = payload
            quote_time = self._integer(payload, "quote_observed_at_ms")
            if observation.dataset == quote_dataset:
                # All-symbol REST snapshots have no exchange event timestamp. The
                # observation envelope records the authoritative local receive time;
                # never let a mismatched payload copy backdate or refresh that quote.
                quote_time = observation_ms
            elif quote_time is not None and quote_time > observation_ms:
                # In a WebSocket bucket, the quote's local receive time cannot be
                # later than the last event receive time stored on the observation.
                continue
            if quote_time is not None and quote_time <= latest_close_ms:
                quote_candidates.append((quote_time, payload))

        output: dict[str, Decimal | None] = {}
        for window in (1, 3, 5, 15, 60, 240, 480):
            expected = tuple(
                latest_start_ms - offset * duration_ms
                for offset in reversed(range(window))
            )
            selected = tuple(buckets.get(bucket_start) for bucket_start in expected)
            complete = (
                len(selected) == window
                and all(
                    payload is not None and payload.get("bucket_complete") is True
                    for payload in selected
                )
            )
            output["microstructure_coverage_" + str(window) + "_bars"] = (
                Decimal(sum(
                    payload is not None and payload.get("bucket_complete") is True
                    for payload in selected
                )) / Decimal(window)
            )
            if not complete:
                output["microstructure_quote_imbalance_" + str(window) + "_bars"] = None
                output["microstructure_buyer_quote_fraction_" + str(window) + "_bars"] = None
                output["microstructure_trade_count_" + str(window) + "_bars"] = None
                if window in (3, 5, 15, 60):
                    output[
                        "microstructure_sell_absorption_score_" + str(window) + "_bars"
                    ] = None
                continue
            valid_payloads = tuple(
                payload for payload in selected if payload is not None
            )
            buyer_quote: Decimal = _ZERO
            seller_quote: Decimal = _ZERO
            flow_notional_complete = True
            trade_count = 0
            flow_trade_count_complete = True
            for payload in valid_payloads:
                buyer_value = self._decimal(payload, "buyer_quote_volume")
                seller_value = self._decimal(payload, "seller_quote_volume")
                if (
                    buyer_value is None
                    or seller_value is None
                    or buyer_value < _ZERO
                    or seller_value < _ZERO
                ):
                    flow_notional_complete = False
                else:
                    buyer_quote += buyer_value
                    seller_quote += seller_value

                trade_count_value = self._integer(payload, "trade_count")
                if trade_count_value is None or trade_count_value < 0:
                    flow_trade_count_complete = False
                else:
                    trade_count += trade_count_value

            total_quote = buyer_quote + seller_quote
            output["microstructure_quote_imbalance_" + str(window) + "_bars"] = (
                (buyer_quote - seller_quote) / total_quote
                if flow_notional_complete and total_quote > _ZERO else None
            )
            output["microstructure_buyer_quote_fraction_" + str(window) + "_bars"] = (
                buyer_quote / total_quote
                if flow_notional_complete and total_quote > _ZERO else None
            )
            output["microstructure_trade_count_" + str(window) + "_bars"] = (
                Decimal(trade_count) if flow_trade_count_complete else None
            )

            if window in (3, 5, 15, 60):
                price_window = candles[-window:] if len(candles) >= window else ()
                price_window_starts = tuple(
                    _to_milliseconds(item.open_time, "flow feature candle open_time")
                    for item in price_window
                )
                price_window_complete = (
                    len(price_window) == window
                    and price_window_starts == expected
                )
                absorption_feature = (
                    "microstructure_sell_absorption_score_" + str(window) + "_bars"
                )
                if (
                    not price_window_complete
                    or not flow_notional_complete
                    or total_quote <= _ZERO
                ):
                    output[absorption_feature] = None
                else:
                    first_open = price_window[0].open
                    last_close = price_window[-1].close
                    net_sell_pressure = max(
                        _ZERO,
                        (seller_quote - buyer_quote) / total_quote,
                    )
                    downside_move = max(
                        _ZERO,
                        (first_open - last_close) / first_open,
                    )
                    pressure_and_impact = net_sell_pressure + downside_move
                    output[absorption_feature] = (
                        net_sell_pressure * net_sell_pressure / pressure_and_impact
                        if pressure_and_impact > _ZERO else _ZERO
                    )

        if quote_candidates:
            quote_time, quote_payload = max(quote_candidates, key=lambda item: item[0])
            quote_age_ms = latest_close_ms - quote_time
            if 0 <= quote_age_ms <= duration_ms * 2:
                bid = self._decimal(quote_payload, "best_bid")
                ask = self._decimal(quote_payload, "best_ask")
                bid_quantity = self._decimal(quote_payload, "bid_quantity")
                ask_quantity = self._decimal(quote_payload, "ask_quantity")
                if (
                    bid is not None and ask is not None
                    and bid > _ZERO and ask > bid
                    and bid_quantity is not None and bid_quantity >= _ZERO
                    and ask_quantity is not None and ask_quantity >= _ZERO
                ):
                    midpoint = (bid + ask) / Decimal("2")
                    output["spread_percent"] = ((ask - bid) / midpoint) * _HUNDRED
                    total_depth = bid_quantity + ask_quantity
                    output["top_book_imbalance"] = (
                        (bid_quantity - ask_quantity) / total_depth
                        if total_depth > _ZERO else None
                    )
                    output["quote_age_bars"] = (
                        Decimal(quote_age_ms) / Decimal(duration_ms)
                    )
        output.setdefault("spread_percent", None)
        output.setdefault("top_book_imbalance", None)
        output.setdefault("quote_age_bars", None)
        return output


class SpotDepthFeatureProvider:
    """Point-in-time top-level depth imbalance from sequence-valid Spot depth buckets."""

    namespace = "spot_depth"

    @staticmethod
    def _decimal(payload: Mapping[str, object], key: str) -> Decimal | None:
        value = payload.get(key)
        if value is None:
            return None
        try:
            selected = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError):
            return None
        return selected if selected.is_finite() and selected >= _ZERO else None

    @staticmethod
    def _integer(payload: Mapping[str, object], key: str) -> int | None:
        value = payload.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            return None
        try:
            return int(value)
        except (TypeError, ValueError, OverflowError):
            return None

    def calculate(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
        ticker: MarketTicker | None,
        order_book: OrderBookSnapshot | None,
        observations: Sequence[MarketObservation],
    ) -> Mapping[str, Decimal | None]:
        """Return depth imbalance only for fully covered, point-in-time windows."""
        if not candles:
            return {}
        duration_ms = int(_timeframe_duration(timeframe).total_seconds() * 1000)
        latest = candles[-1]
        latest_start_ms = _to_milliseconds(latest.open_time, "latest candle open_time")
        latest_close_ms = _to_milliseconds(latest.close_time, "latest candle close_time")
        dataset = "spot_depth_" + timeframe
        buckets: dict[int, Mapping[str, object]] = {}
        for observation in observations:
            if (
                observation.instrument != instrument
                or observation.dataset != dataset
                or observation.schema_version != 1
                or observation.observed_at > latest.close_time
            ):
                continue
            payload = observation.payload
            bucket_start = self._integer(payload, "bucket_start_ms")
            if bucket_start is None or bucket_start > latest_start_ms:
                continue
            buckets[bucket_start] = payload

        output: dict[str, Decimal | None] = {}
        for window in (1, 3, 5, 15, 60, 240, 480):
            expected = tuple(
                latest_start_ms - offset * duration_ms
                for offset in reversed(range(window))
            )
            selected = tuple(buckets.get(bucket_start) for bucket_start in expected)
            valid = (
                len(selected) == window
                and all(
                    payload is not None
                    and payload.get("bucket_complete") is True
                    and payload.get("depth_sequence_complete") is True
                    for payload in selected
                )
            )
            coverage = sum(
                payload is not None
                and payload.get("bucket_complete") is True
                and payload.get("depth_sequence_complete") is True
                for payload in selected
            )
            output[f"sequence_coverage_{window}_bars"] = (
                Decimal(coverage) / Decimal(window)
            )
            valid_payloads = tuple(
                payload for payload in selected if payload is not None
            )
            for levels in (5, 10, 20):
                feature_name = f"quote_imbalance_{levels}_levels_{window}_bars"
                if not valid:
                    output[feature_name] = None
                    continue
                bid_total = _ZERO
                ask_total = _ZERO
                complete_values = True
                previous_update_id: int | None = None
                for payload in valid_payloads:
                    event_time_ms = self._integer(payload, "depth_event_time_ms")
                    bucket_start_ms = self._integer(payload, "bucket_start_ms")
                    bid_count = self._integer(payload, "depth_bid_level_count")
                    ask_count = self._integer(payload, "depth_ask_level_count")
                    update_id = self._integer(payload, "depth_last_update_id")
                    bid_value = self._decimal(
                        payload, f"depth_top_{levels}_bid_quote_notional"
                    )
                    ask_value = self._decimal(
                        payload, f"depth_top_{levels}_ask_quote_notional"
                    )
                    if (
                        event_time_ms is None
                        or bucket_start_ms is None
                        or event_time_ms > bucket_start_ms + duration_ms - 1
                        or event_time_ms > latest_close_ms
                        or bid_count is None
                        or bid_count < levels
                        or ask_count is None
                        or ask_count < levels
                        or update_id is None
                        or (previous_update_id is not None and update_id < previous_update_id)
                        or bid_value is None
                        or ask_value is None
                    ):
                        complete_values = False
                        break
                    previous_update_id = update_id
                    bid_total += bid_value
                    ask_total += ask_value
                total = bid_total + ask_total
                output[feature_name] = (
                    (bid_total - ask_total) / total
                    if complete_values and total > _ZERO else None
                )

        latest_payload = buckets.get(latest_start_ms)
        latest_event_ms = (
            self._integer(latest_payload, "depth_event_time_ms")
            if latest_payload is not None else None
        )
        depth_is_fresh = (
            latest_event_ms is not None
            and 0 <= latest_close_ms - latest_event_ms <= duration_ms * 2
        )
        if depth_is_fresh and latest_event_ms is not None:
            output["depth_event_age_bars"] = (
                Decimal(latest_close_ms - latest_event_ms) / Decimal(duration_ms)
            )
        else:
            output["depth_event_age_bars"] = None
            # A sequence-valid but stale book is not a current liquidity signal.
            # Keep sequence-coverage diagnostics, but fail closed for every
            # quote-imbalance feature that could otherwise survive the age limit.
            for feature_name in tuple(output):
                if feature_name.startswith("quote_imbalance_"):
                    output[feature_name] = None
        return output


class MarketFeatureEngine:
    """Calculate built-in features plus registered namespaced feature providers."""

    def __init__(self, providers: Iterable[MarketFeatureProvider] = ()) -> None:
        self._providers: dict[str, MarketFeatureProvider] = {}
        for provider in providers:
            self.register_provider(provider)

    def register_provider(self, provider: MarketFeatureProvider) -> None:
        namespace = provider.namespace.strip().lower()
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", namespace):
            raise DomainValidationError("Feature provider namespace is invalid.")
        if namespace in self._providers:
            raise DomainValidationError(f"Feature provider namespace {namespace!r} is duplicated.")
        self._providers[namespace] = provider

    @property
    def provider_namespaces(self) -> tuple[str, ...]:
        return tuple(sorted(self._providers))

    def calculate(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
        ticker: MarketTicker | None = None,
        order_book: OrderBookSnapshot | None = None,
        observations: Sequence[MarketObservation] = (),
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

        closes = [candle.close for candle in candles]
        volumes = [candle.base_volume for candle in candles]
        latest = candles[-1]
        # Keep live inference point-in-time consistent with historical feature building.
        # A fresh ticker may still be used separately by execution/risk cost checks,
        # but it cannot be attached to an older completed-candle feature timestamp.
        if ticker is not None and ticker.observed_at > latest.close_time:
            ticker = None
        if order_book is not None and order_book.observed_at > latest.close_time:
            order_book = None

        return_1 = self._return(closes, 1)
        return_3 = self._return(closes, 3)
        sma_5 = _mean(closes[-5:]) if len(closes) >= 5 else None
        sma_20 = _mean(closes[-20:]) if len(closes) >= 20 else None
        rsi_14 = self._rsi(closes, 14)
        atr_14 = self._atr(candles, 14)
        volatility_20 = self._realised_volatility(closes, 20)
        volume_ratio_20 = self._volume_ratio(volumes, 20)
        spread = order_book.spread_percent if order_book else None
        if spread is None and ticker is not None:
            if ticker.bid_price is not None and ticker.ask_price is not None:
                midpoint = (ticker.bid_price + ticker.ask_price) / Decimal("2")
                if midpoint > _ZERO:
                    spread = ((ticker.ask_price - ticker.bid_price) / midpoint) * _HUNDRED

        available_observations = tuple(
            item for item in observations
            if item.observed_at <= latest.close_time
            and (
                item.instrument is None
                or _same_instrument_identity(item.instrument, instrument)
            )
        )
        extra: dict[str, Decimal | None] = {}

        # The production late-entry guard uses the frozen W2-2 protocol:
        # twelve contiguous completed 5m candles immediately before the feature
        # candle, with a maximum 1% base width. Keep this as decision-only
        # metadata; PredictionFeatures strips it from the learned feature map.
        quiet_base_low: Decimal | None = None
        if timeframe.strip().lower() == "5m" and len(candles) >= 13:
            base_and_feature = candles[-13:]
            contiguous = all(
                current.open_time - previous.open_time == timedelta(minutes=5)
                and previous.close_time < current.open_time
                and previous.close_time
                == previous.open_time + timedelta(minutes=5) - timedelta(milliseconds=1)
                for previous, current in pairwise(base_and_feature)
            ) and (
                base_and_feature[-1].close_time
                == base_and_feature[-1].open_time
                + timedelta(minutes=5)
                - timedelta(milliseconds=1)
            )
            if contiguous:
                quiet_base = base_and_feature[:-1]
                candidate_low = min(item.low for item in quiet_base)
                candidate_high = max(item.high for item in quiet_base)
                if (
                    candidate_low > _ZERO
                    and (candidate_high - candidate_low) / candidate_low
                    <= Decimal("0.01")
                ):
                    quiet_base_low = candidate_low
        extra["surge.quiet_base_low_12_bars"] = quiet_base_low

        # Binance Spot klines contain taker-buy base and quote volumes plus
        # trade count. Derive signed aggressive flow locally; availability flags
        # keep missing legacy data distinct from observed neutral flow.
        quote_imbalance_by_window: dict[int, Decimal | None] = {}
        for window in (1, 3, 5, 15, 60, 240, 480):
            window_candles = candles[-window:]
            base_imbalance: Decimal | None = None
            if len(window_candles) == window and all(
                item.taker_buy_base_volume is not None
                and item.taker_buy_base_volume <= item.base_volume
                for item in window_candles
            ):
                total_base_volume = sum(
                    (item.base_volume for item in window_candles), start=_ZERO
                )
                if total_base_volume > _ZERO:
                    taker_buy_base = sum(
                        (item.taker_buy_base_volume or _ZERO for item in window_candles),
                        start=_ZERO,
                    )
                    base_imbalance = (
                        Decimal("2") * taker_buy_base - total_base_volume
                    ) / total_base_volume
            extra[f"spot_flow.imbalance_{window}_bars"] = base_imbalance
            extra[f"spot_flow.imbalance_{window}_bars_available"] = (
                _ONE if base_imbalance is not None else _ZERO
            )

            # Quote-notional imbalance weights aggressive buying by traded value
            # rather than base quantity. It remains unavailable for legacy rows
            # or partially missing windows; never substitute a guessed price.
            quote_imbalance: Decimal | None = None
            if len(window_candles) == window and all(
                item.quote_volume is not None
                and item.taker_buy_quote_volume is not None
                and item.taker_buy_quote_volume <= item.quote_volume
                for item in window_candles
            ):
                total_quote_volume = sum(
                    (item.quote_volume or _ZERO for item in window_candles),
                    start=_ZERO,
                )
                if total_quote_volume > _ZERO:
                    taker_buy_quote = sum(
                        (
                            item.taker_buy_quote_volume or _ZERO
                            for item in window_candles
                        ),
                        start=_ZERO,
                    )
                    quote_imbalance = (
                        Decimal("2") * taker_buy_quote - total_quote_volume
                    ) / total_quote_volume
            extra[f"spot_flow.quote_imbalance_{window}_bars"] = quote_imbalance
            extra[f"spot_flow.quote_imbalance_{window}_bars_available"] = (
                _ONE if quote_imbalance is not None else _ZERO
            )
            quote_imbalance_by_window[window] = quote_imbalance

        trade_count_ratio: Decimal | None = None
        if len(candles) >= 21 and all(item.trade_count is not None for item in candles[-21:]):
            baseline = sum(
                (Decimal(item.trade_count or 0) for item in candles[-21:-1]),
                start=_ZERO,
            ) / Decimal("20")
            if baseline > _ZERO:
                trade_count_ratio = Decimal(candles[-1].trade_count or 0) / baseline
        extra["spot_flow.trade_count_ratio_20"] = trade_count_ratio
        extra["spot_flow.trade_count_ratio_20_available"] = (
            _ONE if trade_count_ratio is not None else _ZERO
        )

        # Multi-scale candle structure. The windows are deliberately bounded by
        # the live 100-candle input contract and use completed candles only.
        for window in (5, 15, 30, 60, 240, 480):
            extra[f"price_structure.return_{window}_bars"] = self._return(
                closes, window
            )
            window_candles = candles[-window:]
            if len(window_candles) == window:
                highest = max(item.high for item in window_candles)
                lowest = min(item.low for item in window_candles)
                span = highest - lowest
                range_fraction = span / latest.close
                range_position = (
                    (latest.close - lowest) / span if span > _ZERO else None
                )
            else:
                span = _ZERO
                range_fraction = None
                range_position = None
            extra[f"price_structure.range_fraction_{window}_bars"] = range_fraction
            extra[f"price_structure.range_position_{window}_bars"] = range_position

            # Compare the latest close with resistance formed strictly before
            # this candle, so the current bar cannot raise its own breakout level.
            prior_candles = candles[-(window + 1):-1]
            prior_high = (
                max(item.high for item in prior_candles)
                if len(prior_candles) == window else None
            )
            extra[f"price_structure.breakout_distance_{window}_bars"] = (
                latest.close / prior_high - _ONE
                if prior_high is not None and prior_high > _ZERO else None
            )

        range_15 = extra["price_structure.range_fraction_15_bars"]
        range_60 = extra["price_structure.range_fraction_60_bars"]
        extra["price_structure.range_compression_15_vs_60"] = (
            range_15 / range_60
            if range_15 is not None and range_60 is not None and range_60 > _ZERO
            else None
        )
        for short_window, long_window in ((60, 240), (240, 480)):
            short_range = extra[f"price_structure.range_fraction_{short_window}_bars"]
            long_range = extra[f"price_structure.range_fraction_{long_window}_bars"]
            extra[
                f"price_structure.range_compression_{short_window}_vs_{long_window}"
            ] = (
                short_range / long_range
                if short_range is not None
                and long_range is not None
                and long_range > _ZERO
                else None
            )

        latest_range = latest.high - latest.low
        if latest_range > _ZERO:
            extra["price_structure.close_location_1_bar"] = (
                latest.close - latest.low
            ) / latest_range
            extra["price_structure.body_fraction_1_bar"] = (
                abs(latest.close - latest.open) / latest_range
            )
            extra["price_structure.upper_wick_fraction_1_bar"] = (
                latest.high - max(latest.open, latest.close)
            ) / latest_range
            extra["price_structure.lower_wick_fraction_1_bar"] = (
                min(latest.open, latest.close) - latest.low
            ) / latest_range
        else:
            for name in (
                "close_location_1_bar",
                "body_fraction_1_bar",
                "upper_wick_fraction_1_bar",
                "lower_wick_fraction_1_bar",
            ):
                extra[f"price_structure.{name}"] = None

        # Flow acceleration and persistence are useful context, but not
        # standalone directional rules. Missing source fields remain missing.
        for short_window, long_window in (
            (1, 5), (3, 15), (15, 60), (60, 240), (240, 480)
        ):
            short_flow = quote_imbalance_by_window[short_window]
            long_flow = quote_imbalance_by_window[long_window]
            extra[
                f"spot_flow.quote_imbalance_change_{short_window}v{long_window}"
            ] = (
                short_flow - long_flow
                if short_flow is not None and long_flow is not None else None
            )

        recent_flow_candles = candles[-5:]
        positive_flow_fraction: Decimal | None = None
        if len(recent_flow_candles) == 5 and all(
            item.quote_volume is not None
            and item.quote_volume > _ZERO
            and item.taker_buy_quote_volume is not None
            and item.taker_buy_quote_volume <= item.quote_volume
            for item in recent_flow_candles
        ):
            positive_bars = sum(
                (
                    (item.taker_buy_quote_volume or _ZERO) * Decimal("2")
                    > (item.quote_volume or _ZERO)
                )
                for item in recent_flow_candles
            )
            positive_flow_fraction = Decimal(positive_bars) / Decimal("5")
        extra["spot_flow.positive_quote_flow_bar_fraction_5"] = positive_flow_fraction

        quote_volume_ratio: Decimal | None = None
        if len(candles) >= 21 and all(
            item.quote_volume is not None for item in candles[-21:]
        ):
            quote_baseline = _mean(
                tuple(
                    item.quote_volume
                    for item in candles[-21:-1]
                    if item.quote_volume is not None
                )
            )
            if quote_baseline is not None and quote_baseline > _ZERO:
                quote_volume_ratio = (latest.quote_volume or _ZERO) / quote_baseline
        extra["spot_flow.quote_volume_ratio_20"] = quote_volume_ratio
        for window in (240, 480):
            quote_ratio: Decimal | None = None
            if len(candles) >= window + 1 and all(
                item.quote_volume is not None for item in candles[-(window + 1):]
            ):
                quote_window_baseline = _mean(
                    tuple(
                        item.quote_volume
                        for item in candles[-(window + 1):-1]
                        if item.quote_volume is not None
                    )
                )
                if (
                    quote_window_baseline is not None
                    and quote_window_baseline > _ZERO
                ):
                    quote_ratio = (
                        latest.quote_volume or _ZERO
                    ) / quote_window_baseline
            extra[f"spot_flow.quote_volume_ratio_{window}"] = quote_ratio

        flow_15 = quote_imbalance_by_window[15]
        return_15 = self._return(closes, 15)
        extra["spot_flow.sell_pressure_absorption_candidate_15"] = (
            max(_ZERO, -flow_15) * max(_ZERO, return_15)
            if flow_15 is not None and return_15 is not None else None
        )
        extra["spot_flow.buy_pressure_absorption_candidate_15"] = (
            max(_ZERO, flow_15) * max(_ZERO, -return_15)
            if flow_15 is not None and return_15 is not None else None
        )

        realised_volatility_by_window: dict[int, Decimal | None] = {}
        for window in (5, 15, 60, 240, 480):
            realised = self._realised_volatility(closes, window)
            realised_volatility_by_window[window] = realised
            extra[f"volatility.realised_{window}_bars"] = realised
        volatility_5 = realised_volatility_by_window[5]
        extra["volatility.compression_5_vs_20"] = (
            volatility_5 / volatility_20
            if volatility_5 is not None and volatility_20 is not None and volatility_20 > _ZERO
            else None
        )
        for short_window, long_window in ((20, 60), (60, 240), (240, 480)):
            short_volatility = (
                volatility_20
                if short_window == 20
                else realised_volatility_by_window[short_window]
            )
            long_volatility = realised_volatility_by_window[long_window]
            extra[
                f"volatility.compression_{short_window}_vs_{long_window}"
            ] = (
                short_volatility / long_volatility
                if short_volatility is not None
                and long_volatility is not None
                and long_volatility > _ZERO
                else None
            )

        for namespace, provider in self._providers.items():
            for key, value in provider.calculate(
                instrument, timeframe, candles, ticker, order_book, available_observations
            ).items():
                if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", key):
                    raise DomainValidationError(
                        f"Feature provider {namespace!r} returned an invalid key."
                    )
                name = f"{namespace}.{key}"
                if name in extra or (value is not None and (
                    not isinstance(value, Decimal) or not value.is_finite()
                )):
                    raise DomainValidationError(
                        f"Feature provider returned invalid or duplicate value for {name!r}."
                    )
                extra[name] = value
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
            additional_features=extra,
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
        """Return Wilder's RSI using the first-period seed and recursive smoothing."""
        changes = [
            closes[index] - closes[index - 1]
            for index in range(1, len(closes))
        ]
        if len(changes) < period:
            return None
        gains = [change if change > _ZERO else _ZERO for change in changes]
        losses = [-change if change < _ZERO else _ZERO for change in changes]
        divisor = Decimal(period)
        average_gain = sum(gains[:period], start=_ZERO) / divisor
        average_loss = sum(losses[:period], start=_ZERO) / divisor
        for gain, loss in zip(gains[period:], losses[period:], strict=True):
            average_gain = (
                average_gain * Decimal(period - 1) + gain
            ) / divisor
            average_loss = (
                average_loss * Decimal(period - 1) + loss
            ) / divisor
        if average_loss == _ZERO:
            return _HUNDRED if average_gain > _ZERO else Decimal("50")
        relative_strength = average_gain / average_loss
        return _HUNDRED - (_HUNDRED / (_ONE + relative_strength))

    @staticmethod
    def _atr(candles: Sequence[Candle], period: int) -> Decimal | None:
        """Return Wilder's ATR; every true range requires a prior candle close."""
        if len(candles) <= period:
            return None
        true_ranges: list[Decimal] = []
        for index in range(1, len(candles)):
            candle = candles[index]
            previous_close = candles[index - 1].close
            true_ranges.append(max(
                candle.high - candle.low,
                abs(candle.high - previous_close),
                abs(candle.low - previous_close),
            ))
        if len(true_ranges) < period:
            return None
        divisor = Decimal(period)
        average_atr = sum(true_ranges[:period], start=_ZERO) / divisor
        for true_range in true_ranges[period:]:
            average_atr = (
                average_atr * Decimal(period - 1) + true_range
            ) / divisor
        return average_atr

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
        feature_providers: Iterable[MarketFeatureProvider] = (),
        corporate_action_catalogue: CorporateActionCatalogue | None = None,
        corporate_action_diagnostics: CorporateActionDiagnostics | None = None,
    ) -> None:
        self.settings = settings or AppSettings.from_env({})
        self.config = config or MarketIntelligenceConfig()
        self.logger = logger or logging.getLogger("crypto_trader.market")
        self.registry = ExchangeAdapterRegistry()
        self.repository = repository or SQLiteMarketDataStore(
            self.config.sqlite_database_path
        )
        self.quality_validator = MarketDataQualityValidator()
        self.feature_engine = MarketFeatureEngine(feature_providers)
        self.context_engine = MarketContextEngine()
        # Missing configuration is never evidence of an event-free history.
        # Standalone callers receive the same fail-closed gate as the runtime.
        self.corporate_action_catalogue = (
            corporate_action_catalogue or CorporateActionCatalogue.unconfigured()
        )
        self.corporate_action_diagnostics = (
            corporate_action_diagnostics or CorporateActionDiagnostics()
        )

        if adapters is None:
            self.registry.register(
                BinanceSpotAdapter(config=self.config, logger=self.logger)
            )
        else:
            for adapter in adapters:
                self.registry.register(adapter)

    async def close(self) -> None:
        for exchange_id in self.registry.exchange_ids:
            await self.registry.get(exchange_id).close()
        await self.repository.close()

    async def capture_spot_quote_snapshots(
        self,
        timeframe: str,
        quote_assets: Sequence[str],
    ) -> dict[str, object]:
        """Persist at most one idempotent best-bid/ask snapshot per instrument and bucket."""
        if not self.config.spot_quote_snapshot_capture_enabled:
            return {"status": "disabled"}

        duration = _timeframe_duration(timeframe)
        selected = await self.discover_instruments(
            exchange_id="binance",
            market_type="crypto",
            quote_assets=quote_assets,
            active_only=True,
        )
        if len(selected) > self.config.spot_quote_snapshot_max_instruments:
            raise DomainValidationError(
                "Discovered Spot quote universe exceeds "
                "MARKET_DATA_SPOT_QUOTE_SNAPSHOT_MAX_INSTRUMENTS; narrow quote assets "
                "or raise the explicit bound after reviewing storage capacity."
            )
        if not selected:
            return {
                "status": "empty_universe",
                "selected_instruments": 0,
                "observations_saved": 0,
            }

        adapter = self.select_adapter("binance", "crypto")
        snapshot_method = getattr(adapter, "get_all_spot_book_tickers", None)
        if not callable(snapshot_method):
            raise UnsupportedInstrumentError(
                "Selected Binance adapter does not support all-symbol Spot book tickers."
            )
        rows = await snapshot_method()
        received_at = datetime.now(UTC)
        received_ms = _to_milliseconds(received_at, "Spot quote snapshot receive time")
        # SQLite stores observation timestamps as integer milliseconds. Use the
        # same canonical instant in the summary and in-memory observation so the
        # operator-visible capture time cannot disagree with persisted evidence.
        received_at = _utc_from_milliseconds(
            received_ms,
            "Spot quote snapshot receive time",
        )
        duration_ms = int(duration.total_seconds() * 1000)
        bucket_start_ms = (received_ms // duration_ms) * duration_ms

        selected_by_symbol = {
            _binance_symbol(item).upper(): item
            for item in selected
        }
        quotes_by_symbol: dict[str, Mapping[str, Any]] = {}
        duplicate_symbols: set[str] = set()
        for row in rows:
            raw_symbol = row.get("symbol")
            if not isinstance(raw_symbol, str) or not raw_symbol.strip():
                continue
            symbol = raw_symbol.strip().upper()
            if symbol not in selected_by_symbol:
                continue
            if symbol in quotes_by_symbol:
                duplicate_symbols.add(symbol)
                quotes_by_symbol.pop(symbol, None)
                continue
            if symbol not in duplicate_symbols:
                quotes_by_symbol[symbol] = row

        observations: list[MarketObservation] = []
        missing_count = 0
        invalid_count = 0
        for symbol, instrument in selected_by_symbol.items():
            if symbol in duplicate_symbols:
                continue
            row = quotes_by_symbol.get(symbol)
            if row is None:
                missing_count += 1
                continue
            try:
                bid = Decimal(str(row.get("bidPrice")))
                ask = Decimal(str(row.get("askPrice")))
                bid_quantity = Decimal(str(row.get("bidQty")))
                ask_quantity = Decimal(str(row.get("askQty")))
            except (InvalidOperation, TypeError, ValueError):
                invalid_count += 1
                continue
            if (
                not all(value.is_finite() for value in (bid, ask, bid_quantity, ask_quantity))
                or bid <= _ZERO
                or ask <= bid
                or bid_quantity < _ZERO
                or ask_quantity < _ZERO
            ):
                invalid_count += 1
                continue

            observations.append(
                MarketObservation(
                    source_id="binance-spot",
                    dataset="spot_quote_snapshot_" + timeframe,
                    observed_at=received_at,
                    payload={
                        "bucket_start_ms": bucket_start_ms,
                        "timeframe": timeframe,
                        "quote_observed_at_ms": received_ms,
                        "best_bid": str(bid),
                        "best_ask": str(ask),
                        "bid_quantity": str(bid_quantity),
                        "ask_quantity": str(ask_quantity),
                    },
                    instrument=instrument,
                    schema_version=1,
                    external_id=f"{symbol}:{timeframe}:{bucket_start_ms}",
                )
            )

        if observations:
            await self.repository.save_observations(tuple(observations))
        result: dict[str, object] = {
            "status": "captured" if observations else "no_valid_quotes",
            "observed_at": received_at.isoformat(),
            "bucket_start_ms": bucket_start_ms,
            "selected_instruments": len(selected_by_symbol),
            "observations_saved": len(observations),
            "missing_symbols": missing_count,
            "invalid_quotes": invalid_count,
            "duplicate_symbols": len(duplicate_symbols),
        }
        log_level = (
            logging.WARNING
            if missing_count or invalid_count or duplicate_symbols
            else logging.DEBUG
        )
        self.logger.log(
            log_level,
            "Captured broad Spot quote snapshot: %d/%d symbols, %d missing, "
            "%d invalid, %d duplicate.",
            len(observations),
            len(selected_by_symbol),
            missing_count,
            invalid_count,
            len(duplicate_symbols),
        )
        return result

    async def capture_spot_microstructure(
        self,
        stop_event: asyncio.Event,
        timeframe: str,
    ) -> None:
        """Persist opt-in flow and sequence-validated depth from a bounded watchlist."""
        if not (
            self.config.spot_microstructure_capture_enabled
            or self.config.spot_depth_capture_enabled
        ):
            return
        discovered = await self.discover_instruments(
            exchange_id="binance",
            quote_assets=(),
            active_only=True,
        )
        requested = set(self.config.spot_microstructure_capture_symbols)
        selected = tuple(
            item for item in discovered if item.symbol.upper() in requested
        )
        missing = sorted(requested - {item.symbol.upper() for item in selected})
        if missing:
            raise UnsupportedInstrumentError(
                "Configured Spot market-data symbols were not discovered as active Binance "
                "Spot markets: " + ", ".join(missing)
            )
        adapter = self.select_adapter("binance", "crypto")
        streams: list[tuple[AsyncIterator[MarketObservation], bool]] = []
        if self.config.spot_microstructure_capture_enabled:
            flow_factory = getattr(adapter, "stream_spot_microstructure", None)
            if not callable(flow_factory):
                raise UnsupportedInstrumentError(
                    "Selected Binance adapter does not support Spot microstructure streams."
                )
            streams.append((flow_factory(selected, timeframe, reconnect=True), False))
        if self.config.spot_depth_capture_enabled:
            depth_factory = getattr(adapter, "stream_spot_depth", None)
            if not callable(depth_factory):
                raise UnsupportedInstrumentError(
                    "Selected Binance adapter does not support sequence-validated Spot depth."
                )
            streams.append((depth_factory(selected, timeframe, reconnect=True), True))

        async def persist_stream(
            stream: AsyncIterator[MarketObservation],
            *,
            require_depth_sequence: bool,
        ) -> None:
            async def read_next() -> MarketObservation:
                return await anext(stream)

            pending: list[MarketObservation] = []
            next_observation: asyncio.Task[MarketObservation] | None = None
            loop = asyncio.get_running_loop()
            last_flush = loop.time()
            try:
                while not stop_event.is_set():
                    if next_observation is None:
                        next_observation = asyncio.create_task(read_next())
                    done, _ = await asyncio.wait(
                        {next_observation},
                        timeout=0.5,
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    if next_observation in done:
                        try:
                            observation = next_observation.result()
                        except StopAsyncIteration:
                            break
                        complete = observation.payload.get("bucket_complete") is True
                        if require_depth_sequence:
                            complete = (
                                complete
                                and observation.payload.get("depth_sequence_complete") is True
                            )
                        if complete:
                            pending.append(observation)
                        next_observation = None
                    now = loop.time()
                    if pending and (
                        len(pending) >= self.config.spot_microstructure_capture_batch_size
                        or now - last_flush >= 1.0
                    ):
                        await self.repository.save_observations(tuple(pending))
                        pending.clear()
                        last_flush = now
            finally:
                if next_observation is not None:
                    next_observation.cancel()
                    try:
                        await next_observation
                    except (asyncio.CancelledError, StopAsyncIteration):
                        pass
                close_stream = getattr(stream, "aclose", None)
                if callable(close_stream):
                    await close_stream()
                if pending:
                    await self.repository.save_observations(tuple(pending))

        workers = [
            asyncio.create_task(
                persist_stream(stream, require_depth_sequence=require_depth_sequence)
            )
            for stream, require_depth_sequence in streams
        ]
        try:
            if workers:
                await asyncio.gather(*workers)
        finally:
            for worker in workers:
                if not worker.done():
                    worker.cancel()
            if workers:
                await asyncio.gather(*workers, return_exceptions=True)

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
        self, exchange_id: str | None = None, market_type: str = "crypto",
        quote_asset: str | None = None, active_only: bool = True,
        quote_assets: Sequence[str] | None = None,
    ) -> tuple[Instrument, ...]:
        """Discover one venue or all registered venues; empty quote_assets means all quotes."""
        selected_quotes = (
            {(quote_asset or self.settings.default_quote_currency).upper()}
            if quote_assets is None else {item.strip().upper() for item in quote_assets}
        )
        if any(not item or not item.isalnum() for item in selected_quotes):
            raise DomainValidationError("Quote-asset filters must be alphanumeric codes.")
        exchange_ids = self.registry.exchange_ids if exchange_id == "*" else (
            self.select_adapter(exchange_id, market_type).exchange_id,
        )
        found: list[Instrument] = []
        for venue in exchange_ids:
            adapter = self.registry.get(venue)
            if market_type not in adapter.capabilities.market_types:
                continue
            found.extend(
                item for item in await adapter.list_instruments(market_type=market_type)
                if (not active_only or item.is_active)
                and (not selected_quotes or item.quote_asset in selected_quotes)
            )
        return tuple(sorted(found, key=lambda item: (item.exchange_id, item.symbol)))

    async def get_ticker(
        self,
        instrument: Instrument,
        persist: bool = True,
    ) -> MarketTicker:
        adapter = self.select_adapter(instrument.exchange_id, instrument.market_type)
        ticker = await adapter.get_ticker(instrument)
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
            )
        )
        if persist and candles:
            await self.repository.save_candles(candles)
        return candles

    async def verify_inactive_candle_gaps(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
    ) -> tuple[MarketInactivityInterval, ...]:
        """Verify and persist zero-trade evidence for aligned gaps in a candle series.

        A positive trade result leaves the gap unresolved. Request errors propagate,
        so an API failure can never be mistaken for an inactive market.
        """
        if not candles:
            return ()
        _timeframe_duration(timeframe)
        existing = list(
            await self.repository.get_inactive_intervals(
                instrument,
                timeframe,
                start_time=candles[0].open_time,
                end_time=candles[-1].close_time + timedelta(milliseconds=1),
            )
        )
        adapter = self.select_adapter(
            instrument.exchange_id,
            instrument.market_type,
            require_historical_ohlcv=True,
        )
        max_query_span = timedelta(days=1)
        for previous, current in zip(candles, candles[1:], strict=False):
            if current.open_time <= previous.open_time:
                continue
            missing, irregular = _candle_interval_gap(
                previous.open_time, current.open_time, timeframe
            )
            if missing <= 0 or irregular:
                continue
            gap_start = previous.close_time + timedelta(milliseconds=1)
            gap_end = current.open_time
            if _verified_inactive_gap_is_covered(
                instrument, timeframe, gap_start, gap_end, existing
            ):
                continue

            cursor = gap_start
            has_trades = False
            while cursor < gap_end:
                chunk_end = min(cursor + max_query_span, gap_end)
                if await adapter.has_aggregate_trades(instrument, cursor, chunk_end):
                    has_trades = True
                    break
                cursor = chunk_end

            if not has_trades:
                interval = MarketInactivityInterval(
                    instrument=instrument,
                    timeframe=timeframe,
                    start_time=gap_start,
                    end_time=gap_end,
                    verified_at=datetime.now(UTC),
                )
                await self.repository.save_inactive_interval(interval)
                existing.append(interval)
        return tuple(existing)

    async def backfill_candles(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime,
        end_time: datetime | None = None,
        max_candles: int | None = None,
        page_size: int = 1000,
    ) -> CandleBackfillResult:
        """Fetch historical candles page by page and report why pagination ended.

        Each successful page is persisted immediately. A restart reuses an
        already-stored, quality-valid completed-candle prefix and fetches only
        the remaining tail. If the stored prefix contains unresolved gaps or
        invalid ordering, the request falls back to the original start time so
        data quality cannot be bypassed. The history_exhausted flag distinguishes
        a short, fully queried history window from a run that stopped at its cap.
        candles_received counts rows fetched in this call, not rows already stored.
        """
        timeframe_duration = _timeframe_duration(timeframe)
        timeframe_ms = int(timeframe_duration.total_seconds() * 1000)
        cursor = _to_milliseconds(start_time, "start_time")
        requested_start_ms = cursor
        end_ms = _to_milliseconds(end_time, "end_time") if end_time is not None else None
        if end_ms is not None and cursor >= end_ms:
            raise DomainValidationError("start_time must be earlier than end_time.")
        if max_candles is not None and max_candles < 1:
            raise DomainValidationError("max_candles must be positive when supplied.")
        if page_size < 1 or page_size > 1000:
            raise DomainValidationError("page_size must be between 1 and 1000.")

        adapter = self.select_adapter(
            instrument.exchange_id,
            instrument.market_type,
            require_historical_ohlcv=True,
        )

        # A process can stop after one or more pages have been committed. Reuse
        # only a valid completed-candle prefix; otherwise retain the original
        # full-window fetch so an unresolved gap is never silently skipped.
        stored_count = 0
        first_available_open_ms: int | None = None
        if max_candles is not None or end_time is not None:
            existing_candles = tuple(
                await self.repository.get_candles(
                    instrument,
                    timeframe,
                    start_time=start_time,
                    end_time=end_time,
                )
            )
            completed_existing = tuple(
                item for item in existing_candles
                if end_time is None or item.close_time <= end_time
            )
            if completed_existing:
                inactive_intervals = await self.repository.get_inactive_intervals(
                    instrument,
                    timeframe,
                    start_time=completed_existing[0].open_time,
                    end_time=completed_existing[-1].close_time + timedelta(milliseconds=1),
                )
                existing_quality = self.quality_validator.validate_candles(
                    instrument,
                    timeframe,
                    completed_existing,
                    verified_inactive_intervals=inactive_intervals,
                )
                leading_offset = (
                    completed_existing[0].open_time - start_time
                ).total_seconds()
                if (
                    existing_quality.is_valid
                    and leading_offset < _timeframe_duration(timeframe).total_seconds()
                ):
                    stored_count = len(completed_existing)
                    first_available_open_ms = _to_milliseconds(
                        completed_existing[0].open_time,
                        "first stored candle open_time",
                    )
                    cursor = (
                        _to_milliseconds(
                            completed_existing[-1].close_time,
                            "stored candle close_time",
                        )
                        + 1
                    )

        fetched_count = 0
        history_exhausted = False
        while max_candles is None or stored_count < max_candles:
            request_limit = (
                page_size
                if max_candles is None
                else min(page_size, max_candles - stored_count)
            )
            page = tuple(
                await adapter.get_ohlcv(
                    instrument,
                    timeframe,
                    start_time=datetime.fromtimestamp(cursor / 1000, tz=UTC),
                    end_time=end_time,
                    limit=request_limit,
                )
            )
            if not page:
                history_exhausted = True
                break

            valid_page: list[Candle] = []
            previous_open_ms = cursor - 1
            for item in page:
                opened_ms = _to_milliseconds(item.open_time, "candle open_time")
                if opened_ms < cursor or (end_ms is not None and opened_ms > end_ms):
                    continue
                if item.instrument != instrument or item.timeframe != timeframe:
                    raise MarketDataNormalizationError(
                        "Historical page contains a candle for another instrument or timeframe."
                    )
                if opened_ms <= previous_open_ms:
                    raise MarketDataNormalizationError(
                        "Historical page is not strictly ordered by candle open time."
                    )
                valid_page.append(item)
                previous_open_ms = opened_ms

            if not valid_page:
                history_exhausted = True
                break
            if first_available_open_ms is None:
                first_available_open_ms = _to_milliseconds(
                    valid_page[0].open_time,
                    "first available candle open_time",
                )
            await self.repository.save_candles(valid_page)
            stored_count += len(valid_page)
            fetched_count += len(valid_page)

            next_cursor = _to_milliseconds(valid_page[-1].close_time, "candle close_time") + 1
            if next_cursor <= cursor:
                raise MarketDataNormalizationError(
                    "Historical pagination did not advance; refusing an infinite loop."
                )
            cursor = next_cursor

            # The exchange may return the currently-forming final candle when
            # end_time falls inside its interval. Persist it for idempotent
            # refresh, but do not count it toward the closed-candle target; it
            # becomes eligible only after its close_time is reached.
            contains_incomplete_candle = (
                end_ms is not None
                and any(
                    _to_milliseconds(item.close_time, "candle close_time") > end_ms
                    for item in valid_page
                )
            )
            if contains_incomplete_candle:
                # A short final page proves exhaustion directly. A full page can
                # also be the final page for a newly listed instrument when its
                # first available candle begins after the requested history start.
                # Preserve the forming candle in either case.
                history_begins_after_request = (
                    first_available_open_ms is not None
                    and first_available_open_ms - requested_start_ms >= timeframe_ms
                )
                history_exhausted = (
                    len(page) < request_limit or history_begins_after_request
                )
                break
            if len(page) < request_limit:
                history_exhausted = True
                break
            if end_ms is not None and cursor > end_ms:
                history_exhausted = True
                break
        return CandleBackfillResult(
            candles_received=fetched_count,
            history_exhausted=history_exhausted,
        )

    async def save_observations(self, observations: Sequence[MarketObservation]) -> None:
        await self.repository.save_observations(observations)

    async def get_observations(
        self, instrument: Instrument | None = None, datasets: Sequence[str] | None = None,
        start_time: datetime | None = None, end_time: datetime | None = None, limit: int = 1000,
    ) -> tuple[MarketObservation, ...]:
        return await self.repository.get_observations(
            instrument=instrument, datasets=datasets, start_time=start_time,
            end_time=end_time, limit=limit,
        )

    async def analyse(
        self, instrument: Instrument, timeframe: str, candles: Sequence[Candle],
        ticker: MarketTicker | None = None, order_book: OrderBookSnapshot | None = None,
        observations: Sequence[MarketObservation] | None = None,
    ) -> MarketAnalysis:
        verified_inactive_intervals: tuple[MarketInactivityInterval, ...] = ()
        if candles:
            verified_inactive_intervals = await self.repository.get_inactive_intervals(
                instrument,
                timeframe,
                start_time=min(item.open_time for item in candles),
                end_time=(
                    max(item.close_time for item in candles)
                    + timedelta(milliseconds=1)
                ),
            )
        quality = self.quality_validator.validate_candles(
            instrument,
            timeframe,
            candles,
            verified_inactive_intervals=verified_inactive_intervals,
        )
        if not quality.is_valid:
            raise InsufficientMarketDataError(
                "Candle series failed data-quality validation; see the report before analysis."
            )
        assessment = self.corporate_action_catalogue.assess_window(
            instrument,
            candles[0].open_time,
            candles[-1].close_time,
        )
        if not assessment.eligible:
            self.corporate_action_diagnostics.record(
                stage="live_feature_lookback",
                instrument_key=instrument_identity(instrument),
                horizon="live_feature",
                reason=assessment.reason or "corporate_action_rejected",
            )
            raise CorporateActionWindowRejected(assessment)
        selected_observations = (
            tuple(observations) if observations is not None
            else await self.repository.get_observations(
                instrument=instrument, start_time=candles[0].open_time,
                end_time=candles[-1].close_time, limit=2000,
            )
        )
        features = self.feature_engine.calculate(
            instrument, timeframe, candles, ticker=ticker,
            order_book=order_book, observations=selected_observations,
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
    "CandleBackfillResult",
    "MarketInactivityInterval",
    "MarketObservation",
    "OrderBookLevel",
    "OrderBookSnapshot",
    "DataQualityIssue",
    "DataQualityReport",
    "TrendRegime",
    "VolatilityRegime",
    "MarketFeatureSet",
    "MarketFeatureProvider",
    "SpotMicrostructureFeatureProvider",
    "SpotDepthFeatureProvider",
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
