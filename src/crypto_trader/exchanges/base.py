"""Platform-neutral spot exchange contracts and normalized account types.

Exchange-specific wire formats belong in `exchanges/<venue>/`. Strategy and
risk code should depend on these normalized contracts or the narrower
MarketDataSource / OrderExecutor ports from foundation.py.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from ..foundation import (
    Instrument,
    OrderExecutor,
    OrderRequest,
    OrderResult,
    OrderSide,
)
from ..market_intelligence import MarketExchangeAdapter

_ZERO = Decimal("0")


class ExchangeErrorCode(StrEnum):
    """Normalized failure categories independent of venue-specific codes."""

    NETWORK = "network"
    TIMEOUT_UNKNOWN = "timeout_unknown"
    RATE_LIMIT = "rate_limit"
    IP_RESTRICTION = "ip_restriction"
    AUTHENTICATION = "authentication"
    PERMISSION = "permission"
    INVALID_SYMBOL = "invalid_symbol"
    INVALID_ORDER = "invalid_order"
    INSUFFICIENT_BALANCE = "insufficient_balance"
    DUPLICATE_ORDER_ID = "duplicate_order_id"
    EXCHANGE_HALTED = "exchange_halted"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


class ExchangeAdapterError(RuntimeError):
    """Normalized exchange failure with safe, non-secret diagnostic context."""

    def __init__(
        self,
        code: ExchangeErrorCode,
        message: str,
        *,
        retryable: bool = False,
        retry_after: float | None = None,
        outcome_unknown: bool = False,
        venue_code: str | None = None,
    ) -> None:
        safe_message = message.strip() or "Exchange operation failed."
        if retry_after is not None and (not retry_after >= 0 or retry_after == float("inf")):
            raise ValueError("retry_after must be a finite non-negative number.")
        self.code = code
        self.retryable = retryable
        self.retry_after = retry_after
        self.outcome_unknown = outcome_unknown
        self.venue_code = venue_code
        super().__init__(safe_message)


@dataclass(frozen=True, slots=True)
class ExchangeBalance:
    """One asset balance; free and locked are kept distinct."""

    asset: str
    free: Decimal
    locked: Decimal = _ZERO

    def __post_init__(self) -> None:
        asset = self.asset.strip().upper()
        if not asset:
            raise ValueError("Balance asset cannot be empty.")
        for name, value in (("free", self.free), ("locked", self.locked)):
            if not isinstance(value, Decimal) or not value.is_finite() or value < _ZERO:
                raise ValueError(f"Balance {name} must be a finite non-negative Decimal.")
        object.__setattr__(self, "asset", asset)

    @property
    def total(self) -> Decimal:
        return self.free + self.locked


@dataclass(frozen=True, slots=True)
class ExchangePosition:
    """Normalized Spot holding or venue-reported position for one instrument."""

    instrument: Instrument
    quantity: Decimal
    observed_at: datetime
    average_entry_price: Decimal | None = None
    mark_price: Decimal | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.quantity, Decimal) or not self.quantity.is_finite():
            raise ValueError("Position quantity must be a finite Decimal.")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("Position timestamp must be timezone-aware.")
        object.__setattr__(self, "observed_at", self.observed_at.astimezone(UTC))
        for name in ("average_entry_price", "mark_price"):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, Decimal) or not value.is_finite() or value <= _ZERO
            ):
                raise ValueError(f"Position {name} must be a positive finite Decimal.")

    @property
    def notional(self) -> Decimal | None:
        if self.mark_price is None:
            return None
        return abs(self.quantity) * self.mark_price


@dataclass(frozen=True, slots=True)
class SymbolRules:
    """Runtime exchange filters; values are sourced from current symbol metadata."""

    instrument: Instrument
    price_tick: Decimal | None
    quantity_step: Decimal | None
    minimum_quantity: Decimal | None
    maximum_quantity: Decimal | None
    minimum_notional: Decimal | None
    maximum_notional: Decimal | None = None
    minimum_price: Decimal | None = None
    maximum_price: Decimal | None = None
    market_quantity_step: Decimal | None = None
    market_lot_size_present: bool = False
    market_minimum_quantity: Decimal | None = None
    market_maximum_quantity: Decimal | None = None
    minimum_notional_applies_to_market: bool = True
    maximum_notional_applies_to_market: bool = True

    def __post_init__(self) -> None:
        for name in (
            "price_tick",
            "quantity_step",
            "minimum_quantity",
            "maximum_quantity",
            "minimum_notional",
            "maximum_notional",
            "minimum_price",
            "maximum_price",
            "market_quantity_step",
            "market_minimum_quantity",
            "market_maximum_quantity",
        ):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, Decimal) or not value.is_finite() or value <= _ZERO
            ):
                raise ValueError(f"Symbol rule {name} must be a positive finite Decimal.")
        if (
            self.minimum_quantity is not None
            and self.maximum_quantity is not None
            and self.minimum_quantity > self.maximum_quantity
        ):
            raise ValueError("Minimum quantity cannot exceed maximum quantity.")
        if (
            self.market_minimum_quantity is not None
            and self.market_maximum_quantity is not None
            and self.market_minimum_quantity > self.market_maximum_quantity
        ):
            raise ValueError("Market minimum quantity cannot exceed market maximum quantity.")
        if (
            self.minimum_notional is not None
            and self.maximum_notional is not None
            and self.minimum_notional > self.maximum_notional
        ):
            raise ValueError("Minimum notional cannot exceed maximum notional.")
        if (
            self.minimum_price is not None
            and self.maximum_price is not None
            and self.minimum_price > self.maximum_price
        ):
            raise ValueError("Minimum price cannot exceed maximum price.")

    def validate_order(
        self,
        order: OrderRequest,
        *,
        reference_price: Decimal | None,
    ) -> tuple[str, ...]:
        """Return all filter violations; never rounds an order silently."""
        reasons: list[str] = []
        if order.instrument != self.instrument:
            return ("symbol_rules_instrument_mismatch",)
        is_market = order.order_type.value == "market"
        step = (
            self.market_quantity_step
            if is_market and self.market_lot_size_present
            else self.market_quantity_step
            if is_market and self.market_quantity_step is not None
            else self.quantity_step
        )
        minimum = (
            self.market_minimum_quantity
            if is_market and self.market_lot_size_present
            else self.market_minimum_quantity
            if is_market and self.market_minimum_quantity is not None
            else self.minimum_quantity
        )
        maximum = (
            self.market_maximum_quantity
            if is_market and self.market_lot_size_present
            else self.market_maximum_quantity
            if is_market and self.market_maximum_quantity is not None
            else self.maximum_quantity
        )
        if minimum is not None and order.quantity < minimum:
            reasons.append("minimum_quantity_not_met")
        if maximum is not None and order.quantity > maximum:
            reasons.append("maximum_quantity_exceeded")
        if step is not None and order.quantity % step != _ZERO:
            reasons.append("quantity_step_mismatch")
        price = order.limit_price if order.limit_price is not None else reference_price
        if order.limit_price is not None:
            if self.price_tick is not None and order.limit_price % self.price_tick != _ZERO:
                reasons.append("price_tick_mismatch")
            if self.minimum_price is not None and order.limit_price < self.minimum_price:
                reasons.append("minimum_price_not_met")
            if self.maximum_price is not None and order.limit_price > self.maximum_price:
                reasons.append("maximum_price_exceeded")
        if price is None:
            if self.minimum_notional is not None or self.maximum_notional is not None:
                reasons.append("notional_reference_price_unavailable")
        else:
            notional = order.quantity * price
            if (
                self.minimum_notional is not None
                and (not is_market or self.minimum_notional_applies_to_market)
                and notional < self.minimum_notional
            ):
                reasons.append("minimum_notional_not_met")
            if (
                self.maximum_notional is not None
                and (not is_market or self.maximum_notional_applies_to_market)
                and notional > self.maximum_notional
            ):
                reasons.append("maximum_notional_exceeded")
        return tuple(reasons)


@dataclass(frozen=True, slots=True)
class FeeSchedule:
    """Per-symbol commission fractions, not percentage points.

    Maker/taker describe liquidity; buyer/seller are additive side components.
    Venue-specific discounts are not silently assumed by this normalized model.
    """

    instrument: Instrument
    maker_fraction: Decimal
    taker_fraction: Decimal
    observed_at: datetime
    source: str
    buyer_fraction: Decimal = _ZERO
    seller_fraction: Decimal = _ZERO

    def __post_init__(self) -> None:
        for name in (
            "maker_fraction",
            "taker_fraction",
            "buyer_fraction",
            "seller_fraction",
        ):
            value = getattr(self, name)
            if not isinstance(value, Decimal) or not value.is_finite() or value < _ZERO:
                raise ValueError(f"{name} must be a finite non-negative Decimal.")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("Fee schedule timestamp must be timezone-aware.")
        if not self.source.strip():
            raise ValueError("Fee schedule source cannot be empty.")
        object.__setattr__(self, "observed_at", self.observed_at.astimezone(UTC))

    def maker_fraction_for(self, side: OrderSide) -> Decimal:
        """Return maker liquidity rate plus the applicable buyer/seller rate."""
        side_fraction = self.buyer_fraction if side is OrderSide.BUY else self.seller_fraction
        return self.maker_fraction + side_fraction

    def taker_fraction_for(self, side: OrderSide) -> Decimal:
        """Return taker liquidity rate plus the applicable buyer/seller rate."""
        side_fraction = self.buyer_fraction if side is OrderSide.BUY else self.seller_fraction
        return self.taker_fraction + side_fraction


@dataclass(frozen=True, slots=True)
class RateLimit:
    """One venue-published rate-limit rule."""

    limit_type: str
    interval: str
    interval_count: int
    capacity: int
    used: int | None = None

    def __post_init__(self) -> None:
        if not self.limit_type.strip() or not self.interval.strip():
            raise ValueError("Rate-limit type and interval cannot be empty.")
        if self.interval_count < 1 or self.capacity < 1:
            raise ValueError("Rate-limit interval and capacity must be positive.")
        if self.used is not None and not 0 <= self.used <= self.capacity:
            raise ValueError("Rate-limit used count must be within its capacity.")


@dataclass(frozen=True, slots=True)
class ExchangeAccountSnapshot:
    """Consistent normalized snapshot of account balances, positions and open orders."""

    balances: tuple[ExchangeBalance, ...]
    positions: tuple[ExchangePosition, ...]
    open_orders: tuple[OrderResult, ...]
    observed_at: datetime

    def __post_init__(self) -> None:
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("Account snapshot timestamp must be timezone-aware.")
        object.__setattr__(self, "observed_at", self.observed_at.astimezone(UTC))


@dataclass(frozen=True, slots=True)
class LocalOrderState:
    """Persisted local request/result pair supplied during exchange reconciliation."""

    request: OrderRequest
    result: OrderResult

    def __post_init__(self) -> None:
        if self.request.client_order_id != self.result.client_order_id:
            raise ValueError("Local order request and result IDs must match.")


class LocalExchangeStateProvider(Protocol):
    """Read-only bridge from an application ledger into exchange reconciliation."""

    async def list_local_orders(self) -> Sequence[LocalOrderState]:
        """Return persisted local order requests and their latest normalized states."""

    async def list_local_positions(self) -> Sequence[ExchangePosition]:
        """Return persisted local positions with quantities for the Spot universe."""


@dataclass(frozen=True, slots=True)
class ExchangeReconciliationReport:
    """Result of comparing durable local state with normalized exchange state."""

    consistent: bool
    issues: tuple[str, ...]
    checked_at: datetime

    def __post_init__(self) -> None:
        if self.checked_at.tzinfo is None or self.checked_at.utcoffset() is None:
            raise ValueError("Reconciliation timestamp must be timezone-aware.")
        object.__setattr__(self, "checked_at", self.checked_at.astimezone(UTC))
        if self.consistent and self.issues:
            raise ValueError("A consistent reconciliation report cannot contain issues.")


class ExchangeAdapter(MarketExchangeAdapter, OrderExecutor, Protocol):
    """Complete exchange boundary shared by strategy, risk, paper and live adapters.

    Implementations are selected outside strategy code. Spot implementations
    expose balances as well as normalized holdings; they must not infer cost
    basis when the venue does not report it.
    """

    async def get_account_snapshot(self) -> ExchangeAccountSnapshot:
        """Read balances, holdings and open orders for the authenticated account."""

    async def get_balances(self) -> Sequence[ExchangeBalance]:
        """Return free and locked amounts for each asset."""

    async def get_positions(self) -> Sequence[ExchangePosition]:
        """Return normalized holdings/positions for the configured universe."""

    async def list_open_orders(
        self,
        instrument: Instrument | None = None,
    ) -> Sequence[OrderResult]:
        """Return open and partially-filled orders."""

    async def cancel_all_orders(
        self,
        instrument: Instrument | None = None,
    ) -> Sequence[OrderResult]:
        """Cancel all open orders, then return their confirmed terminal states."""

    async def get_symbol_rules(self, instrument: Instrument) -> SymbolRules:
        """Return current price, quantity and notional filters for an instrument."""

    async def get_fee_schedule(self, instrument: Instrument) -> FeeSchedule:
        """Return the account-specific commission schedule for an instrument."""

    async def get_rate_limits(self) -> Sequence[RateLimit]:
        """Return venue-published request/order rate-limit capacities."""

    async def synchronize_clock(self) -> timedelta:
        """Return server-minus-local UTC offset for signed request timestamps."""

    async def reconcile(self) -> ExchangeReconciliationReport:
        """Reconcile durable local order/position state with the exchange account."""

    async def halt(self) -> Sequence[OrderResult]:
        """Persist a kill switch and attempt cancellation of all open orders."""

    async def resume(self) -> None:
        """Clear a persisted halt after an explicit operator action."""


__all__ = [
    "ExchangeAccountSnapshot",
    "ExchangeAdapter",
    "ExchangeAdapterError",
    "ExchangeBalance",
    "ExchangeErrorCode",
    "ExchangePosition",
    "ExchangeReconciliationReport",
    "FeeSchedule",
    "LocalExchangeStateProvider",
    "LocalOrderState",
    "RateLimit",
    "SymbolRules",
]
