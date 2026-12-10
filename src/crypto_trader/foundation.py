"""01 — FOUNDATION.

Shared configuration, domain contracts, application context, logging, and
cross-module interfaces for the Crypto AI Trader application.

This is one of the five primary production modules. Keep feature-specific
business logic in its assigned primary module; place only genuinely shared
contracts and primitives here.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from dotenv import load_dotenv

MODULE_ID = "01"
MODULE_NAME = "FOUNDATION"
SUPPORTED_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})
_SECRET_REDACTION = "[REDACTED]"


# =============================================================================
# 1. Exceptions
# =============================================================================


class FoundationError(Exception):
    """Base exception for shared foundation failures."""


class ConfigurationError(FoundationError, ValueError):
    """Raised when application configuration is invalid or unsafe."""


class LiveTradingNotApprovedError(ConfigurationError):
    """Raised whenever configuration attempts to enable live trading."""


class DomainValidationError(FoundationError, ValueError):
    """Raised when a shared domain object contains invalid data."""


# =============================================================================
# 2. Enums and primitive value types
# =============================================================================


class AppEnvironment(StrEnum):
    """Runtime environment; values are intentionally small and explicit."""

    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class TradingMode(StrEnum):
    """Execution mode available to the initial application."""

    PAPER = "paper"
    LIVE = "live"


class TradeDirection(StrEnum):
    """Directional intent returned by the decision engine."""

    LONG = "long"
    SHORT = "short"
    NO_TRADE = "no_trade"


class OrderSide(StrEnum):
    """Exchange order side."""

    BUY = "buy"
    SELL = "sell"


class OrderType(StrEnum):
    """Common order types; adapters must confirm exchange support."""

    MARKET = "market"
    LIMIT = "limit"


class OrderStatus(StrEnum):
    """Normalised order lifecycle status."""

    PENDING = "pending"
    OPEN = "open"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    EXPIRED = "expired"
    UNKNOWN = "unknown"


class RiskDecisionStatus(StrEnum):
    """Outcome of an independent risk gate."""

    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class SecretValue:
    """Secret wrapper that redacts values from repr() and str() output.

    Call reveal() only at the point where a credential must be passed to a
    trusted integration. Never log the returned value.
    """

    _value: str = field(repr=False)

    def __post_init__(self) -> None:
        if not self._value or not self._value.strip():
            raise ConfigurationError("Secret values cannot be empty.")

    def reveal(self) -> str:
        """Return the underlying secret for an explicitly trusted caller."""
        return self._value

    def __str__(self) -> str:
        return _SECRET_REDACTION

    def __repr__(self) -> str:
        return "SecretValue([REDACTED])"


# =============================================================================
# 3. Configuration and safety policy
# =============================================================================


def _parse_bool(name: str, value: str) -> bool:
    """Parse a boolean environment value without permissive truthiness rules."""
    normalised = value.strip().lower()
    if normalised in {"1", "true", "yes", "on"}:
        return True
    if normalised in {"0", "false", "no", "off"}:
        return False
    raise ConfigurationError(
        f"{name} must be one of true/false, 1/0, yes/no, or on/off."
    )


def _optional_secret(value: str | None) -> SecretValue | None:
    """Convert a non-empty environment value into a redacted secret."""
    if value is None or not value.strip():
        return None
    return SecretValue(value)


def _validate_log_level(value: str) -> str:
    """Return a normalised supported Python logging level."""
    normalised = value.strip().upper()
    if normalised not in SUPPORTED_LOG_LEVELS:
        supported = ", ".join(sorted(SUPPORTED_LOG_LEVELS))
        raise ConfigurationError(f"LOG_LEVEL must be one of: {supported}.")
    return normalised


@dataclass(frozen=True, slots=True)
class AppSettings:
    """Validated application settings shared by all five primary modules.

    Environment variables are read by from_env(). Explicit mappings can be
    supplied in tests and tooling to avoid dependence on the host environment.
    Live trading is intentionally rejected at this foundation boundary.
    """

    environment: AppEnvironment = AppEnvironment.DEVELOPMENT
    log_level: str = "INFO"
    default_exchange: str = "binance"
    default_quote_currency: str = "USDT"
    trading_mode: TradingMode = TradingMode.PAPER
    live_trading_enabled: bool = False
    database_url: SecretValue | None = field(default=None, repr=False)
    binance_api_key: SecretValue | None = field(default=None, repr=False)
    binance_api_secret: SecretValue | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        exchange = self.default_exchange.strip().lower()
        quote = self.default_quote_currency.strip().upper()
        log_level = _validate_log_level(self.log_level)

        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", exchange):
            raise ConfigurationError("EXCHANGE_DEFAULT contains an invalid exchange identifier.")
        if not re.fullmatch(r"[A-Z0-9]{2,20}", quote):
            raise ConfigurationError("DEFAULT_QUOTE_CURRENCY must be 2–20 letters or digits.")
        if self.trading_mode is TradingMode.LIVE or self.live_trading_enabled:
            raise LiveTradingNotApprovedError(
                "Live trading is locked. The owner must approve a separate live-trading "
                "implementation and release; configuration alone cannot enable it."
            )
        if self.binance_api_key is None and self.binance_api_secret is not None:
            raise ConfigurationError(
                "BINANCE_API_KEY and BINANCE_API_SECRET must be supplied together."
            )
        if self.binance_api_key is not None and self.binance_api_secret is None:
            raise ConfigurationError(
                "BINANCE_API_KEY and BINANCE_API_SECRET must be supplied together."
            )

        object.__setattr__(self, "default_exchange", exchange)
        object.__setattr__(self, "default_quote_currency", quote)
        object.__setattr__(self, "log_level", log_level)

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> AppSettings:
        """Build validated settings from process variables or an explicit map.

        When environ is omitted, a local .env file is loaded without overriding
        variables already set in the process. Supplying a mapping disables
        .env loading, which makes tests deterministic.
        """
        if environ is None:
            load_dotenv(override=False)
            source: Mapping[str, str] = os.environ
        else:
            source = environ

        environment_text = source.get("APP_ENV", AppEnvironment.DEVELOPMENT.value).strip().lower()
        try:
            environment = AppEnvironment(environment_text)
        except ValueError as exc:
            supported = ", ".join(item.value for item in AppEnvironment)
            raise ConfigurationError(f"APP_ENV must be one of: {supported}.") from exc

        trading_mode_text = source.get("TRADING_MODE", TradingMode.PAPER.value).strip().lower()
        try:
            trading_mode = TradingMode(trading_mode_text)
        except ValueError as exc:
            raise ConfigurationError("TRADING_MODE must be 'paper'.") from exc

        live_enabled = _parse_bool(
            "LIVE_TRADING_ENABLED",
            source.get("LIVE_TRADING_ENABLED", "false"),
        )

        api_key = _optional_secret(source.get("BINANCE_API_KEY"))
        api_secret = _optional_secret(source.get("BINANCE_API_SECRET"))

        return cls(
            environment=environment,
            log_level=source.get("LOG_LEVEL", "INFO"),
            default_exchange=source.get("EXCHANGE_DEFAULT", "binance"),
            default_quote_currency=source.get("DEFAULT_QUOTE_CURRENCY", "USDT"),
            trading_mode=trading_mode,
            live_trading_enabled=live_enabled,
            database_url=_optional_secret(source.get("DATABASE_URL")),
            binance_api_key=api_key,
            binance_api_secret=api_secret,
        )

    def safe_summary(self) -> dict[str, str | bool]:
        """Return display-safe settings that never include credentials."""
        return {
            "environment": self.environment.value,
            "log_level": self.log_level,
            "default_exchange": self.default_exchange,
            "default_quote_currency": self.default_quote_currency,
            "trading_mode": self.trading_mode.value,
            "live_trading_enabled": self.live_trading_enabled,
            "database_configured": self.database_url is not None,
            "binance_credentials_configured": (
                self.binance_api_key is not None and self.binance_api_secret is not None
            ),
        }


# =============================================================================
# 4. Shared domain validation helpers
# =============================================================================


def _require_non_empty(name: str, value: str) -> None:
    if not value or not value.strip():
        raise DomainValidationError(f"{name} cannot be empty.")


def _require_positive_decimal(name: str, value: Decimal) -> None:
    if not isinstance(value, Decimal) or not value.is_finite() or value <= Decimal("0"):
        raise DomainValidationError(f"{name} must be a finite Decimal greater than zero.")


def _require_non_negative_decimal(name: str, value: Decimal) -> None:
    if not isinstance(value, Decimal) or not value.is_finite() or value < Decimal("0"):
        raise DomainValidationError(f"{name} must be a finite non-negative Decimal.")


def _normalise_timestamp(value: datetime, name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise DomainValidationError(f"{name} must be timezone-aware.")
    return value.astimezone(UTC)


# =============================================================================
# 5. Shared market and order models
# =============================================================================


@dataclass(frozen=True, slots=True)
class Instrument:
    """Normalised tradable instrument discovered from a market adapter.

    market_type and product_type are strings rather than closed enums so new
    asset classes and exchange product types can be added without changing the
    shared contract every time.
    """

    exchange_id: str
    symbol: str
    base_asset: str
    quote_asset: str
    market_type: str = "crypto"
    product_type: str = "spot"
    supports_long: bool = True
    supports_short: bool = False
    is_active: bool = True
    min_quantity: Decimal | None = None
    min_notional: Decimal | None = None
    price_increment: Decimal | None = None
    quantity_increment: Decimal | None = None

    def __post_init__(self) -> None:
        _require_non_empty("exchange_id", self.exchange_id)
        _require_non_empty("symbol", self.symbol)
        _require_non_empty("base_asset", self.base_asset)
        _require_non_empty("quote_asset", self.quote_asset)
        _require_non_empty("market_type", self.market_type)
        _require_non_empty("product_type", self.product_type)

        object.__setattr__(self, "exchange_id", self.exchange_id.strip().lower())
        object.__setattr__(self, "base_asset", self.base_asset.strip().upper())
        object.__setattr__(self, "quote_asset", self.quote_asset.strip().upper())
        object.__setattr__(self, "market_type", self.market_type.strip().lower())
        object.__setattr__(self, "product_type", self.product_type.strip().lower())

        for name in ("min_quantity", "min_notional", "price_increment", "quantity_increment"):
            value = getattr(self, name)
            if value is not None:
                _require_positive_decimal(name, value)


@dataclass(frozen=True, slots=True)
class MarketTicker:
    """Normalised point-in-time market quote for one instrument."""

    instrument: Instrument
    observed_at: datetime
    last_price: Decimal
    bid_price: Decimal | None = None
    ask_price: Decimal | None = None
    base_volume_24h: Decimal | None = None
    quote_volume_24h: Decimal | None = None

    def __post_init__(self) -> None:
        _normalise_timestamp(self.observed_at, "observed_at")
        object.__setattr__(
            self,
            "observed_at",
            self.observed_at.astimezone(UTC),
        )
        _require_positive_decimal("last_price", self.last_price)

        for name in ("bid_price", "ask_price"):
            value = getattr(self, name)
            if value is not None:
                _require_positive_decimal(name, value)

        if self.bid_price is not None and self.ask_price is not None:
            if self.bid_price > self.ask_price:
                raise DomainValidationError("bid_price cannot be greater than ask_price.")

        for name in ("base_volume_24h", "quote_volume_24h"):
            value = getattr(self, name)
            if value is not None:
                _require_non_negative_decimal(name, value)


@dataclass(frozen=True, slots=True)
class MarketDataProvenance:
    """Point-in-time provenance shared by raw and normalised market observations.

    received_at records when this application received the provider message;
    event_time is the provider's own event/observation time when available.
    source_id identifies the feed/connector, while venue_id and native
    instrument IDs preserve the provider's own market identity.
    """

    source_id: str
    adapter_version: str
    schema_version: int
    received_at: datetime
    event_time: datetime | None = None
    source_event_id: str | None = None
    source_sequence: int | None = None
    venue_id: str | None = None
    native_instrument_id: str | None = None

    def __post_init__(self) -> None:
        _require_non_empty("source_id", self.source_id)
        _require_non_empty("adapter_version", self.adapter_version)
        if self.schema_version < 1:
            raise DomainValidationError("schema_version must be positive.")
        object.__setattr__(self, "source_id", self.source_id.strip().lower())
        object.__setattr__(self, "adapter_version", self.adapter_version.strip())
        object.__setattr__(
            self, "received_at", _normalise_timestamp(self.received_at, "received_at")
        )
        if self.event_time is not None:
            object.__setattr__(
                self, "event_time", _normalise_timestamp(self.event_time, "event_time")
            )
        if self.source_event_id is not None:
            source_event_id = self.source_event_id.strip()
            if not source_event_id:
                raise DomainValidationError("source_event_id cannot be empty when supplied.")
            object.__setattr__(self, "source_event_id", source_event_id)
        if self.source_sequence is not None and self.source_sequence < 0:
            raise DomainValidationError("source_sequence cannot be negative.")
        if self.venue_id is not None:
            venue_id = self.venue_id.strip().lower()
            if not venue_id:
                raise DomainValidationError("venue_id cannot be empty when supplied.")
            object.__setattr__(self, "venue_id", venue_id)
        if self.native_instrument_id is not None:
            native_id = self.native_instrument_id.strip()
            if not native_id:
                raise DomainValidationError(
                    "native_instrument_id cannot be empty when supplied."
                )
            object.__setattr__(self, "native_instrument_id", native_id)


@dataclass(frozen=True, slots=True)
class RawMarketDataEvent:
    """Immutable raw provider observation with stable replay/deduplication identity.

    The payload stores the exact received bytes. event_id is derived from the
    source, event type, instrument identity, provider event key and payload
    digest, so retrying the same observation is idempotent while a corrected
    payload remains a separately preserved record.
    """

    event_type: str
    raw_payload: bytes
    provenance: MarketDataProvenance
    instrument: Instrument | None = None
    content_type: str = "application/json"
    event_id: str = ""
    payload_sha256: str = ""

    def __post_init__(self) -> None:
        _require_non_empty("event_type", self.event_type)
        _require_non_empty("content_type", self.content_type)
        if not isinstance(self.raw_payload, bytes) or not self.raw_payload:
            raise DomainValidationError("raw_payload must contain non-empty bytes.")
        event_type = self.event_type.strip().lower()
        object.__setattr__(self, "event_type", event_type)
        object.__setattr__(self, "content_type", self.content_type.strip().lower())

        actual_digest = hashlib.sha256(self.raw_payload).hexdigest()
        if self.payload_sha256:
            supplied_digest = self.payload_sha256.strip().lower()
            if supplied_digest != actual_digest:
                raise DomainValidationError("payload_sha256 does not match raw_payload.")
        object.__setattr__(self, "payload_sha256", actual_digest)

        event_id = self.event_id.strip()
        if not event_id:
            if self.provenance.source_event_id is not None:
                source_key = f"id:{self.provenance.source_event_id}"
            elif self.provenance.source_sequence is not None:
                source_key = f"sequence:{self.provenance.source_sequence}"
            elif self.provenance.event_time is not None:
                source_key = f"time:{self.provenance.event_time.isoformat()}"
            else:
                raise DomainValidationError(
                    "A raw event requires event_time, source_event_id, or source_sequence."
                )

            if self.instrument is None:
                instrument_key = self.provenance.native_instrument_id or "market-wide"
            else:
                instrument_key = ":".join(
                    (
                        self.instrument.exchange_id,
                        self.instrument.market_type,
                        self.instrument.product_type,
                        self.instrument.symbol,
                    )
                )
            identity = "\\x1f".join(
                (
                    self.provenance.source_id,
                    event_type,
                    instrument_key,
                    source_key,
                    actual_digest,
                )
            )
            event_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        elif not event_id:
            raise DomainValidationError("event_id cannot be empty.")
        object.__setattr__(self, "event_id", event_id)




@dataclass(frozen=True, slots=True)
class OrderRequest:
    """Exchange-independent order request.

    client_order_id is the idempotency key used to protect against duplicate
    submissions when retrying after timeouts or network interruptions.
    """

    instrument: Instrument
    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    client_order_id: str
    created_at: datetime
    limit_price: Decimal | None = None
    reduce_only: bool = False

    def __post_init__(self) -> None:
        _require_positive_decimal("quantity", self.quantity)
        _require_non_empty("client_order_id", self.client_order_id)
        object.__setattr__(
            self,
            "created_at",
            _normalise_timestamp(self.created_at, "created_at"),
        )

        if self.order_type is OrderType.LIMIT:
            if self.limit_price is None:
                raise DomainValidationError("LIMIT orders require limit_price.")
            _require_positive_decimal("limit_price", self.limit_price)
        elif self.limit_price is not None:
            raise DomainValidationError("limit_price is only valid for LIMIT orders.")


@dataclass(frozen=True, slots=True)
class OrderResult:
    """Normalised exchange or paper-engine order state."""

    client_order_id: str
    status: OrderStatus
    updated_at: datetime
    exchange_order_id: str | None = None
    filled_quantity: Decimal = Decimal("0")
    average_fill_price: Decimal | None = None
    fee_amount: Decimal | None = None
    fee_currency: str | None = None

    def __post_init__(self) -> None:
        _require_non_empty("client_order_id", self.client_order_id)
        object.__setattr__(
            self,
            "updated_at",
            _normalise_timestamp(self.updated_at, "updated_at"),
        )
        _require_non_negative_decimal("filled_quantity", self.filled_quantity)
        if self.average_fill_price is not None:
            _require_positive_decimal("average_fill_price", self.average_fill_price)
        if self.fee_amount is not None:
            _require_non_negative_decimal("fee_amount", self.fee_amount)
        if self.fee_currency is not None:
            _require_non_empty("fee_currency", self.fee_currency)


@dataclass(frozen=True, slots=True)
class RiskDecision:
    """Result from the independent risk gate."""

    status: RiskDecisionStatus
    assessed_at: datetime
    reasons: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "assessed_at",
            _normalise_timestamp(self.assessed_at, "assessed_at"),
        )
        if self.status is RiskDecisionStatus.REJECTED and not self.reasons:
            raise DomainValidationError(
                "A rejected risk decision must include at least one reason."
            )
        for reason in self.reasons:
            _require_non_empty("risk decision reason", reason)


# =============================================================================
# 6. Shared interfaces (ports) for later modules
# =============================================================================


class Clock(Protocol):
    """Clock interface for deterministic time handling and tests."""

    def now_utc(self) -> datetime:
        """Return the current timezone-aware UTC time."""


class SystemClock:
    """Production clock implementation."""

    def now_utc(self) -> datetime:
        return datetime.now(UTC)


class MarketDataSource(Protocol):
    """Read-only market-data interface implemented by exchange adapters."""

    @property
    def exchange_id(self) -> str:
        """Stable exchange identifier, for example 'binance'."""

    async def list_instruments(self, market_type: str | None = None) -> Sequence[Instrument]:
        """Return currently available instruments supported by this adapter."""

    async def get_ticker(self, instrument: Instrument) -> MarketTicker:
        """Return a normalised ticker for an instrument."""


class MarketDataRepository(Protocol):
    """Persistence interface for normalised market observations."""

    async def save_ticker(self, ticker: MarketTicker) -> None:
        """Persist a market ticker."""

    async def get_latest_ticker(self, instrument: Instrument) -> MarketTicker | None:
        """Return the most recent persisted ticker, if one exists."""


class RawMarketDataRepository(Protocol):
    """Append-only port for raw source events and deterministic replay."""

    async def append_event(self, event: RawMarketDataEvent) -> bool:
        """Append an event; return False when its stable event_id already exists."""

    async def get_events(
        self,
        source_id: str,
        event_type: str | None = None,
        instrument: Instrument | None = None,
        received_from: datetime | None = None,
        received_to: datetime | None = None,
        limit: int = 1000,
    ) -> Sequence[RawMarketDataEvent]:
        """Read raw events in receive-time order for replay or historical research."""


class RiskGate(Protocol):
    """Independent pre-trade risk validation interface."""

    async def evaluate(self, order: OrderRequest) -> RiskDecision:
        """Approve or reject an order independently of prediction logic."""


class OrderExecutor(Protocol):
    """Execution interface shared by paper and future live adapters."""

    async def submit_order(self, order: OrderRequest) -> OrderResult:
        """Submit an order using client_order_id as an idempotency key."""

    async def get_order(self, client_order_id: str) -> OrderResult | None:
        """Retrieve current order state by its idempotency key."""

    async def cancel_order(self, client_order_id: str) -> OrderResult:
        """Request cancellation and return the confirmed normalised state."""


# =============================================================================
# 7. Logging and application context
# =============================================================================


def configure_logging(level: str | int = "INFO") -> logging.Logger:
    """Configure a console logger without duplicating stream handlers.

    Existing host-application handlers are preserved. Secret values must never
    be passed to log methods; SecretValue is redacted when formatted.
    """
    if isinstance(level, str):
        level_name = _validate_log_level(level)
        numeric_level = getattr(logging, level_name)
    elif isinstance(level, int) and level in {
        logging.DEBUG,
        logging.INFO,
        logging.WARNING,
        logging.ERROR,
        logging.CRITICAL,
    }:
        numeric_level = level
    else:
        raise ConfigurationError("Logging level must be a supported name or logging constant.")

    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    has_stream_handler = any(
        isinstance(handler, logging.StreamHandler) for handler in root_logger.handlers
    )
    if not has_stream_handler:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S",
            )
        )
        root_logger.addHandler(handler)

    return logging.getLogger("crypto_trader")


@dataclass(frozen=True, slots=True)
class ApplicationContext:
    """Small dependency container shared during application startup."""

    settings: AppSettings
    logger: logging.Logger
    clock: Clock


class FoundationModule:
    """Entry point for configuration and shared application infrastructure."""

    def __init__(
        self,
        settings: AppSettings | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._settings = settings if settings is not None else AppSettings.from_env()
        self._clock = clock if clock is not None else SystemClock()
        self._logger = configure_logging(self._settings.log_level)

    @property
    def settings(self) -> AppSettings:
        """Validated application settings."""
        return self._settings

    def create_context(self) -> ApplicationContext:
        """Create the shared context consumed by the other primary modules."""
        return ApplicationContext(
            settings=self._settings,
            logger=self._logger,
            clock=self._clock,
        )
