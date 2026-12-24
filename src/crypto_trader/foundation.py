"""01 — FOUNDATION.

Shared configuration, domain contracts, application context, logging, and
cross-module interfaces for the Crypto AI Trader application.

This is one of the five primary production modules. Keep feature-specific
business logic in its assigned primary module; place only genuinely shared
contracts and primitives here.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import sys
import tempfile
import threading
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import ROUND_DOWN, Decimal
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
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


class SQLiteIntegrityError(FoundationError, sqlite3.DatabaseError):
    """Raised when a local SQLite database fails structural or foreign-key checks."""


def verify_sqlite_startup_connection(
    connection: sqlite3.Connection,
    database_label: str = "local store",
) -> None:
    """Perform bounded SQLite header/schema checks without scanning every data page.

    This detects an unreadable database header or schema and confirms that
    foreign-key enforcement is enabled on the connection. It is intentionally
    not a whole-database integrity audit: use verify_sqlite_connection during
    offline maintenance and backup verification for exhaustive page and
    foreign-key checks.
    """
    label = database_label.strip() or "local store"
    try:
        schema_version = connection.execute("PRAGMA schema_version").fetchone()
        user_version = connection.execute("PRAGMA user_version").fetchone()
        # The sqlite_schema root page is small; LIMIT 1 avoids walking user tables.
        connection.execute(
            "SELECT type, name FROM sqlite_schema LIMIT 1"
        ).fetchone()
        foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()
    except sqlite3.Error as exc:
        raise SQLiteIntegrityError(
            f"SQLite startup verification could not read {label}."
        ) from exc

    if schema_version is None or user_version is None or foreign_keys is None:
        raise SQLiteIntegrityError(
            f"SQLite startup verification failed for {label}: "
            "unexpected database metadata response."
        )
    if not foreign_keys or int(foreign_keys[0]) != 1:
        raise SQLiteIntegrityError(
            f"SQLite startup verification failed for {label}: "
            "foreign-key enforcement is disabled."
        )


def verify_sqlite_connection(
    connection: sqlite3.Connection,
    database_label: str = "local store",
) -> None:
    """Run exhaustive SQLite page and foreign-key checks on an open connection.

    This scans the database rather than only its header/schema. Keep it for
    explicit offline maintenance and backup verification, not routine startup.
    It does not repair a damaged database.
    """
    label = database_label.strip() or "local store"
    try:
        quick_check = connection.execute("PRAGMA quick_check").fetchall()
        foreign_key_errors = connection.execute("PRAGMA foreign_key_check").fetchall()
    except sqlite3.Error as exc:
        raise SQLiteIntegrityError(
            f"SQLite integrity verification could not read {label}."
        ) from exc

    quick_errors = tuple(
        str(row[0]) for row in quick_check if len(row) == 0 or str(row[0]).lower() != "ok"
    )
    if len(quick_check) != 1 or quick_errors:
        detail = "; ".join(quick_errors[:3]) or "unexpected quick_check response"
        raise SQLiteIntegrityError(
            f"SQLite integrity verification failed for {label}: {detail}."
        )
    if foreign_key_errors:
        raise SQLiteIntegrityError(
            f"SQLite foreign-key verification failed for {label} "
            f"({len(foreign_key_errors)} violation(s))."
        )


def backup_sqlite_database(
    source_path: str,
    destination_path: str,
) -> str:
    """Create and verify a consistent SQLite backup using the backup API.

    The destination must not already exist. A temporary database is fully
    backed up and checked before it is atomically moved into place. The SQLite
    backup API includes committed WAL content in a consistent snapshot.
    """
    source = Path(source_path).expanduser().resolve()
    destination = Path(destination_path).expanduser().resolve()
    if source == destination:
        raise ValueError("SQLite backup source and destination must be different.")
    if not source.is_file():
        raise FileNotFoundError(f"SQLite backup source does not exist: {source}")
    if destination.exists():
        raise FileExistsError(f"SQLite backup destination already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.",
        suffix=".tmp",
        dir=destination.parent,
    )
    os.close(file_descriptor)
    temporary = Path(temporary_name)
    source_connection: sqlite3.Connection | None = None
    destination_connection: sqlite3.Connection | None = None
    try:
        source_connection = sqlite3.connect(str(source), timeout=10.0)
        destination_connection = sqlite3.connect(str(temporary), timeout=10.0)
        source_connection.backup(destination_connection, pages=256, sleep=0.05)
        verify_sqlite_connection(destination_connection, destination.name)
        destination_connection.close()
        destination_connection = None
        os.replace(temporary, destination)
        return str(destination)
    except (OSError, sqlite3.Error, SQLiteIntegrityError):
        raise
    finally:
        if destination_connection is not None:
            destination_connection.close()
        if source_connection is not None:
            source_connection.close()
        temporary.unlink(missing_ok=True)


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


def _require_finite_decimal(value: Decimal, name: str) -> None:
    """Validate a finite Decimal used by prediction and learning contracts."""
    if not isinstance(value, Decimal) or not value.is_finite():
        raise DomainValidationError(f"{name} must be a finite Decimal.")


def _require_probability(value: Decimal, name: str) -> None:
    """Validate a Decimal probability in the inclusive [0, 1] interval."""
    _require_finite_decimal(value, name)
    if value < Decimal("0") or value > Decimal("1"):
        raise DomainValidationError(f"{name} must be between zero and one.")


def _normalise_timestamp(value: datetime, name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise DomainValidationError(f"{name} must be timezone-aware.")
    return value.astimezone(UTC)


def _to_milliseconds(value: datetime, name: str) -> int:
    """Convert a timezone-aware UTC timestamp to Unix epoch milliseconds."""
    return int(_normalise_timestamp(value, name).timestamp() * 1000)


def _round_down_to_increment(
    value: Decimal,
    increment: Decimal | None,
) -> Decimal:
    """Round a quantity toward zero to a provider-defined positive increment."""
    if increment is None:
        return value
    steps = (value / increment).to_integral_value(rounding=ROUND_DOWN)
    return steps * increment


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
class MarketObservation:
    """Versioned point-in-time data from any source; payloads remain portable JSON."""

    source_id: str
    dataset: str
    observed_at: datetime
    payload: Mapping[str, object]
    instrument: Instrument | None = None
    schema_version: int = 1
    external_id: str | None = None

    def __post_init__(self) -> None:
        source, dataset = self.source_id.strip().lower(), self.dataset.strip().lower()
        pattern = r"[a-z0-9][a-z0-9_.-]{0,63}"
        if not re.fullmatch(pattern, source) or not re.fullmatch(pattern, dataset):
            raise DomainValidationError(
                "Observation source_id and dataset must be valid identifiers."
            )
        if self.schema_version < 1:
            raise DomainValidationError("Observation schema_version must be positive.")
        if not isinstance(self.payload, Mapping) or not self.payload:
            raise DomainValidationError("Observation payload must be a non-empty mapping.")
        try:
            encoded = json.dumps(
                dict(self.payload),
                allow_nan=False,
                sort_keys=True,
                separators=(",", ":"),
            )
        except (TypeError, ValueError) as exc:
            raise DomainValidationError(
                "Observation payload must contain finite JSON-compatible values."
            ) from exc
        if len(encoded.encode("utf-8")) > 1_000_000:
            raise DomainValidationError("Observation payload exceeds the 1 MB limit.")
        external_id = self.external_id.strip() if self.external_id is not None else None
        object.__setattr__(self, "source_id", source)
        object.__setattr__(self, "dataset", dataset)
        object.__setattr__(
            self,
            "observed_at",
            _normalise_timestamp(self.observed_at, "observation observed_at"),
        )
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))
        object.__setattr__(self, "external_id", external_id or None)


@dataclass(frozen=True, slots=True)
class OrderRequest:
    """Exchange-independent order request.

    client_order_id is the idempotency key used to protect against duplicate
    submissions when retrying after timeouts or network interruptions.
    maximum_entry_unit_cost is an optional quote-currency debit ceiling per
    base unit; legacy/manual requests may omit it.
    """

    instrument: Instrument
    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    client_order_id: str
    created_at: datetime
    limit_price: Decimal | None = None
    reduce_only: bool = False
    model_id: str | None = None
    model_version: str | None = None
    model_registry_status: str | None = None
    maximum_entry_unit_cost: Decimal | None = None

    def __post_init__(self) -> None:
        _require_positive_decimal("quantity", self.quantity)
        if self.maximum_entry_unit_cost is not None:
            _require_positive_decimal(
                "maximum_entry_unit_cost",
                self.maximum_entry_unit_cost,
            )
            if self.side is not OrderSide.BUY or self.reduce_only:
                raise DomainValidationError(
                    "maximum_entry_unit_cost only applies to non-reduce-only BUY orders."
                )
        attribution = (self.model_id, self.model_version, self.model_registry_status)
        if any(value is not None for value in attribution):
            if not self.model_id or not self.model_id.strip():
                raise DomainValidationError("Model-attributed orders require a model_id.")
            if not self.model_version or not self.model_version.strip():
                raise DomainValidationError("Model-attributed orders require a model_version.")
            if self.model_registry_status not in {"active", "candidate", "unregistered"}:
                raise DomainValidationError(
                    "Model-attributed orders require active, candidate or unregistered source."
                )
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


APPLICATION_LOG_BUFFER_CAPACITY = 2_000
_APPLICATION_LOG_MESSAGE_LIMIT = 4_000


class ApplicationLogBufferHandler(logging.Handler):
    """Keep a bounded, thread-safe tail of application log records in memory."""

    def __init__(
        self,
        *,
        capacity: int = APPLICATION_LOG_BUFFER_CAPACITY,
        message_limit: int = _APPLICATION_LOG_MESSAGE_LIMIT,
    ) -> None:
        super().__init__()
        if capacity < 1:
            raise ValueError("Log buffer capacity must be positive.")
        if message_limit < 16:
            raise ValueError("Log message limit must be at least 16 characters.")
        self.capacity = capacity
        self.message_limit = message_limit
        self._records: deque[dict[str, str]] = deque(maxlen=capacity)
        self._records_lock = threading.Lock()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = record.getMessage()
            if record.exc_info:
                formatter = self.formatter or logging.Formatter()
                message = f"{message}\n{formatter.formatException(record.exc_info)}"
            if len(message) > self.message_limit:
                marker = "… [truncated]"
                message = message[: self.message_limit - len(marker)] + marker
            entry = {
                "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(
                    timespec="milliseconds"
                ),
                "level": record.levelname,
                "logger": record.name[:200],
                "message": message,
            }
            with self._records_lock:
                self._records.append(entry)
        except Exception:
            self.handleError(record)

    def tail(self, limit: int = 250) -> list[dict[str, str]]:
        """Return the newest records in chronological order."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Log tail limit must be a positive integer.")
        with self._records_lock:
            return [dict(item) for item in list(self._records)[-limit:]]


_APPLICATION_LOG_BUFFER_HANDLER: ApplicationLogBufferHandler | None = None
_APPLICATION_LOG_BUFFER_SETUP_LOCK = threading.Lock()


def recent_application_logs(limit: int = 250) -> list[dict[str, str]]:
    """Return recent in-process application log records, newest records last."""
    handler = _APPLICATION_LOG_BUFFER_HANDLER
    if handler is None:
        return []
    return handler.tail(limit)


def configure_logging(level: str | int = "INFO") -> logging.Logger:
    """Configure console output and a bounded in-memory application log tail.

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

    # HTTPX logs every successful request at INFO, which overwhelms the
    # operator console during market collection. Keep warnings and errors.
    for library_logger in ("httpx", "httpcore"):
        logging.getLogger(library_logger).setLevel(logging.WARNING)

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

    application_logger = logging.getLogger("crypto_trader")
    global _APPLICATION_LOG_BUFFER_HANDLER
    with _APPLICATION_LOG_BUFFER_SETUP_LOCK:
        if _APPLICATION_LOG_BUFFER_HANDLER is None:
            _APPLICATION_LOG_BUFFER_HANDLER = ApplicationLogBufferHandler()
            application_logger.addHandler(_APPLICATION_LOG_BUFFER_HANDLER)

    return application_logger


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
