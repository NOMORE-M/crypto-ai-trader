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
HARD_MAXIMUM_ORDER_QUANTITY = Decimal("1000000")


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
class AssetLimit:
    """Account-specific maximum value for one asset in one Spot order."""

    asset: str
    limit: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.asset, str):
            raise ValueError("Asset filter code must be a string.")
        asset = self.asset.strip().upper()
        if not asset:
            raise ValueError("Asset filter code cannot be empty.")
        if (
            not isinstance(self.limit, Decimal)
            or not self.limit.is_finite()
            or self.limit <= _ZERO
        ):
            raise ValueError("Asset filter limit must be a positive finite Decimal.")
        object.__setattr__(self, "asset", asset)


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
    minimum_notional_avg_minutes: int | None = None
    maximum_notional_avg_minutes: int | None = None
    percent_price_multiplier_up: Decimal | None = None
    percent_price_multiplier_down: Decimal | None = None
    percent_price_avg_minutes: int | None = None
    percent_price_bid_multiplier_up: Decimal | None = None
    percent_price_bid_multiplier_down: Decimal | None = None
    percent_price_ask_multiplier_up: Decimal | None = None
    percent_price_ask_multiplier_down: Decimal | None = None
    percent_price_by_side_avg_minutes: int | None = None
    maximum_open_orders: int | None = None
    maximum_exchange_open_orders: int | None = None
    maximum_position: Decimal | None = None
    asset_limits: tuple[AssetLimit, ...] = ()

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
            "percent_price_multiplier_up",
            "percent_price_multiplier_down",
            "percent_price_bid_multiplier_up",
            "percent_price_bid_multiplier_down",
            "percent_price_ask_multiplier_up",
            "percent_price_ask_multiplier_down",
            "maximum_position",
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
        for name in (
            "percent_price_avg_minutes",
            "percent_price_by_side_avg_minutes",
            "minimum_notional_avg_minutes",
            "maximum_notional_avg_minutes",
        ):
            value = getattr(self, name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ValueError(f"{name} must be a non-negative integer.")
        if self.maximum_open_orders is not None and (
            isinstance(self.maximum_open_orders, bool)
            or not isinstance(self.maximum_open_orders, int)
            or self.maximum_open_orders < 1
        ):
            raise ValueError("maximum_open_orders must be a positive integer.")
        if self.maximum_exchange_open_orders is not None and (
            isinstance(self.maximum_exchange_open_orders, bool)
            or not isinstance(self.maximum_exchange_open_orders, int)
            or self.maximum_exchange_open_orders < 1
        ):
            raise ValueError("maximum_exchange_open_orders must be a positive integer.")
        if (self.percent_price_multiplier_up is None) != (
            self.percent_price_multiplier_down is None
        ):
            raise ValueError("PERCENT_PRICE upper and lower multipliers must be supplied together.")
        if (
            self.percent_price_multiplier_up is not None
            and self.percent_price_multiplier_down is not None
            and self.percent_price_multiplier_down > self.percent_price_multiplier_up
        ):
            raise ValueError("PERCENT_PRICE lower multiplier cannot exceed upper multiplier.")
        for label, upper, lower in (
            ("bid", self.percent_price_bid_multiplier_up, self.percent_price_bid_multiplier_down),
            ("ask", self.percent_price_ask_multiplier_up, self.percent_price_ask_multiplier_down),
        ):
            if (upper is None) != (lower is None):
                raise ValueError(
                    f"PERCENT_PRICE_BY_SIDE {label} multipliers must be supplied together."
                )
            if upper is not None and lower is not None and lower > upper:
                raise ValueError(f"PERCENT_PRICE_BY_SIDE {label} lower multiplier exceeds upper.")
        if (self.percent_price_bid_multiplier_up is None) != (
            self.percent_price_ask_multiplier_up is None
        ):
            raise ValueError("PERCENT_PRICE_BY_SIDE bid and ask multipliers must both be supplied.")
        if (
            self.percent_price_by_side_avg_minutes is not None
            and self.percent_price_bid_multiplier_up is None
        ):
            raise ValueError("PERCENT_PRICE_BY_SIDE minutes require its multiplier fields.")
        if (
            self.percent_price_avg_minutes is not None
            and self.percent_price_multiplier_up is None
        ):
            raise ValueError("PERCENT_PRICE minutes require its multiplier fields.")
        if any(not isinstance(item, AssetLimit) for item in self.asset_limits):
            raise ValueError("asset_limits must contain AssetLimit values.")

    def validate_order(
        self,
        order: OrderRequest,
        *,
        reference_price: Decimal | None,
        percent_price_reference: Decimal | None = None,
        open_order_count: int | None = None,
        base_position_quantity: Decimal | None = None,
        exchange_open_order_count: int | None = None,
    ) -> tuple[str, ...]:
        """Return all filter violations; never rounds an order silently."""
        if order.instrument != self.instrument:
            return ("symbol_rules_instrument_mismatch",)
        is_market = order.order_type.value == "market"
        price = order.limit_price if order.limit_price is not None else reference_price
        reasons: list[str] = []
        reasons.extend(self._quantity_filter_violations(order, is_market=is_market))
        reasons.extend(
            self._price_and_notional_violations(
                order, price, is_market=is_market
            )
        )
        reasons.extend(self._asset_limit_violations(order, price, is_market=is_market))
        reasons.extend(
            self._percent_price_violations(order, percent_price_reference)
        )
        reasons.extend(
            self._order_capacity_violations(
                order,
                open_order_count=open_order_count,
                base_position_quantity=base_position_quantity,
                exchange_open_order_count=exchange_open_order_count,
            )
        )
        return tuple(reasons)

    def _quantity_filter_violations(
        self,
        order: OrderRequest,
        *,
        is_market: bool,
    ) -> tuple[str, ...]:
        reasons: list[str] = []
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
        return tuple(reasons)

    def _price_and_notional_violations(
        self,
        order: OrderRequest,
        price: Decimal | None,
        *,
        is_market: bool,
    ) -> tuple[str, ...]:
        reasons: list[str] = []
        if order.limit_price is not None:
            if self.price_tick is not None and order.limit_price % self.price_tick != _ZERO:
                reasons.append("price_tick_mismatch")
            if self.minimum_price is not None and order.limit_price < self.minimum_price:
                reasons.append("minimum_price_not_met")
            if self.maximum_price is not None and order.limit_price > self.maximum_price:
                reasons.append("maximum_price_exceeded")
        notional_check_applies = (
            (
                self.minimum_notional is not None
                and (not is_market or self.minimum_notional_applies_to_market)
            )
            or (
                self.maximum_notional is not None
                and (not is_market or self.maximum_notional_applies_to_market)
            )
        )
        if price is None:
            if notional_check_applies:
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

    def _asset_limit_violations(
        self,
        order: OrderRequest,
        price: Decimal | None,
        *,
        is_market: bool,
    ) -> tuple[str, ...]:
        reasons: list[str] = []
        for asset_limit in self.asset_limits:
            if asset_limit.asset == self.instrument.base_asset.upper():
                asset_amount = order.quantity
            elif asset_limit.asset == self.instrument.quote_asset.upper():
                if is_market:
                    reasons.append("max_asset_market_order_notional_unbounded")
                    continue
                if price is None:
                    reasons.append("max_asset_notional_reference_unavailable")
                    continue
                asset_amount = order.quantity * price
            else:
                continue
            if asset_amount > asset_limit.limit:
                reasons.append(f"max_asset_exceeded:{asset_limit.asset}")
        return tuple(reasons)

    def _percent_price_violations(
        self,
        order: OrderRequest,
        percent_price_reference: Decimal | None,
    ) -> tuple[str, ...]:
        if order.limit_price is None:
            return ()
        reasons: list[str] = []
        price_bands: list[tuple[str, Decimal, Decimal]] = []
        if (
            self.percent_price_multiplier_up is not None
            and self.percent_price_multiplier_down is not None
        ):
            price_bands.append((
                "percent_price",
                self.percent_price_multiplier_down,
                self.percent_price_multiplier_up,
            ))
        if order.side is OrderSide.BUY:
            side_lower = self.percent_price_bid_multiplier_down
            side_upper = self.percent_price_bid_multiplier_up
        else:
            side_lower = self.percent_price_ask_multiplier_down
            side_upper = self.percent_price_ask_multiplier_up
        if side_lower is not None and side_upper is not None:
            price_bands.append(("percent_price_by_side", side_lower, side_upper))
        if price_bands:
            if (
                percent_price_reference is None
                or not isinstance(percent_price_reference, Decimal)
                or not percent_price_reference.is_finite()
                or percent_price_reference <= _ZERO
            ):
                reasons.append("percent_price_reference_unavailable")
            else:
                for label, lower, upper in price_bands:
                    if order.limit_price < percent_price_reference * lower:
                        reasons.append(f"{label}_below_lower_bound")
                    if order.limit_price > percent_price_reference * upper:
                        reasons.append(f"{label}_above_upper_bound")
        return tuple(reasons)

    def _order_capacity_violations(
        self,
        order: OrderRequest,
        *,
        open_order_count: int | None,
        base_position_quantity: Decimal | None,
        exchange_open_order_count: int | None,
    ) -> tuple[str, ...]:
        reasons: list[str] = []
        if self.maximum_open_orders is not None:
            if open_order_count is None:
                reasons.append("open_order_count_unavailable")
            elif open_order_count >= self.maximum_open_orders:
                reasons.append("maximum_open_orders_exceeded")
        if self.maximum_exchange_open_orders is not None:
            if exchange_open_order_count is None:
                reasons.append("exchange_open_order_count_unavailable")
            elif exchange_open_order_count >= self.maximum_exchange_open_orders:
                reasons.append("exchange_maximum_open_orders_exceeded")
        if self.maximum_position is not None and order.side is OrderSide.BUY:
            if base_position_quantity is None:
                reasons.append("base_position_quantity_unavailable")
            elif base_position_quantity + order.quantity > self.maximum_position:
                reasons.append("maximum_position_exceeded")
        return tuple(reasons)


@dataclass(frozen=True, slots=True)
class FeeSchedule:
    """Per-symbol commission fractions, not percentage points.

    Maker/taker describe liquidity; buyer/seller are additive side components.
    Gross rates remain the default. Binance's optional BNB estimate discounts
    only its standard component and is never a promise about the asset charged
    when an order actually fills.
    """

    instrument: Instrument
    maker_fraction: Decimal
    taker_fraction: Decimal
    observed_at: datetime
    source: str
    buyer_fraction: Decimal = _ZERO
    seller_fraction: Decimal = _ZERO
    standard_maker_fraction: Decimal | None = None
    standard_taker_fraction: Decimal | None = None
    standard_buyer_fraction: Decimal | None = None
    standard_seller_fraction: Decimal | None = None
    discount_asset: str | None = None
    discount_enabled_for_account: bool = False
    discount_enabled_for_symbol: bool = False
    standard_discount_multiplier: Decimal | None = None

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
        for name in (
            "standard_maker_fraction",
            "standard_taker_fraction",
            "standard_buyer_fraction",
            "standard_seller_fraction",
        ):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, Decimal) or not value.is_finite() or value < _ZERO
            ):
                raise ValueError(f"{name} must be a finite non-negative Decimal or None.")
        if not isinstance(self.discount_enabled_for_account, bool):
            raise ValueError("discount_enabled_for_account must be a boolean.")
        if not isinstance(self.discount_enabled_for_symbol, bool):
            raise ValueError("discount_enabled_for_symbol must be a boolean.")
        if self.discount_asset is not None:
            if not isinstance(self.discount_asset, str) or not self.discount_asset.strip():
                raise ValueError("discount_asset must be a non-empty string or None.")
            object.__setattr__(self, "discount_asset", self.discount_asset.strip().upper())
        if self.standard_discount_multiplier is not None and (
            not isinstance(self.standard_discount_multiplier, Decimal)
            or not self.standard_discount_multiplier.is_finite()
            or not _ZERO <= self.standard_discount_multiplier <= Decimal("1")
        ):
            raise ValueError("standard_discount_multiplier must be a Decimal in [0, 1].")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("Fee schedule timestamp must be timezone-aware.")
        if not self.source.strip():
            raise ValueError("Fee schedule source cannot be empty.")
        object.__setattr__(self, "observed_at", self.observed_at.astimezone(UTC))

    def _apply_bnb_discount(
        self,
        gross_fraction: Decimal,
        standard_fraction: Decimal | None,
        *,
        apply_bnb_discount: bool,
    ) -> Decimal:
        if (
            not apply_bnb_discount
            or self.discount_asset != "BNB"
            or not self.discount_enabled_for_account
            or not self.discount_enabled_for_symbol
            or self.standard_discount_multiplier is None
            or standard_fraction is None
        ):
            return gross_fraction
        return (
            gross_fraction
            - standard_fraction
            + standard_fraction * self.standard_discount_multiplier
        )

    def maker_fraction_for(
        self,
        side: OrderSide,
        *,
        apply_bnb_discount: bool = False,
    ) -> Decimal:
        """Return the gross maker rate, or an explicitly requested BNB estimate.

        The BNB estimate discounts only standard commission. Tax and special
        components remain at their gross rates. It does not verify BNB balance;
        actual per-fill commission attribution is authoritative.
        """
        side_fraction = self.buyer_fraction if side is OrderSide.BUY else self.seller_fraction
        standard_liquidity = self.standard_maker_fraction
        standard_side = (
            self.standard_buyer_fraction
            if side is OrderSide.BUY
            else self.standard_seller_fraction
        )
        standard_fraction = (
            standard_liquidity + standard_side
            if standard_liquidity is not None and standard_side is not None
            else None
        )
        return self._apply_bnb_discount(
            self.maker_fraction + side_fraction,
            standard_fraction,
            apply_bnb_discount=apply_bnb_discount,
        )

    def taker_fraction_for(
        self,
        side: OrderSide,
        *,
        apply_bnb_discount: bool = False,
    ) -> Decimal:
        """Return the gross taker rate, or an explicitly requested BNB estimate."""
        side_fraction = self.buyer_fraction if side is OrderSide.BUY else self.seller_fraction
        standard_liquidity = self.standard_taker_fraction
        standard_side = (
            self.standard_buyer_fraction
            if side is OrderSide.BUY
            else self.standard_seller_fraction
        )
        standard_fraction = (
            standard_liquidity + standard_side
            if standard_liquidity is not None and standard_side is not None
            else None
        )
        return self._apply_bnb_discount(
            self.taker_fraction + side_fraction,
            standard_fraction,
            apply_bnb_discount=apply_bnb_discount,
        )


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


class SpotProtectiveOrderLeg(StrEnum):
    """The two mutually exclusive legs of a long Spot protective OCO list."""

    TAKE_PROFIT = "take_profit"
    STOP_LOSS = "stop_loss"


class SpotProtectiveOrderListStatus(StrEnum):
    """Normalized lifecycle of a protective order list."""

    OPEN = "open"
    FILLED = "filled"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class SpotProtectiveOcoRequest:
    """Long Spot protection request; both SELL legs cover the same inventory."""

    instrument: Instrument
    quantity: Decimal
    client_order_list_id: str
    take_profit_price: Decimal
    stop_loss_trigger_price: Decimal
    stop_loss_limit_price: Decimal
    created_at: datetime

    def __post_init__(self) -> None:
        if (
            not isinstance(self.quantity, Decimal)
            or not self.quantity.is_finite()
            or self.quantity <= _ZERO
        ):
            raise ValueError("Protective quantity must be a positive finite Decimal.")
        for name in ("take_profit_price", "stop_loss_trigger_price", "stop_loss_limit_price"):
            value = getattr(self, name)
            if not isinstance(value, Decimal) or not value.is_finite() or value <= _ZERO:
                raise ValueError(f"{name} must be a positive finite Decimal.")
        if self.stop_loss_limit_price > self.stop_loss_trigger_price:
            raise ValueError("A SELL stop-limit price cannot exceed its stop trigger.")
        safe_id_chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._:/-"
        if (
            not self.client_order_list_id
            or len(self.client_order_list_id) > 32
            or any(character not in safe_id_chars for character in self.client_order_list_id)
        ):
            raise ValueError("Protective list ID must be 1-32 safe ASCII characters.")
        if self.created_at.tzinfo is None or self.created_at.utcoffset() is None:
            raise ValueError("Protective request timestamp must be timezone-aware.")
        object.__setattr__(self, "created_at", self.created_at.astimezone(UTC))


@dataclass(frozen=True, slots=True)
class SpotProtectiveOcoResult:
    """Normalized OCO list plus its take-profit and stop-loss child orders."""

    client_order_list_id: str
    instrument: Instrument
    quantity: Decimal
    status: SpotProtectiveOrderListStatus
    take_profit_order: OrderResult
    stop_loss_order: OrderResult
    updated_at: datetime

    def __post_init__(self) -> None:
        if self.take_profit_order.client_order_id == self.stop_loss_order.client_order_id:
            raise ValueError("Protective OCO legs must have distinct client order IDs.")
        if self.updated_at.tzinfo is None or self.updated_at.utcoffset() is None:
            raise ValueError("Protective result timestamp must be timezone-aware.")
        object.__setattr__(self, "updated_at", self.updated_at.astimezone(UTC))


class SpotProtectionAdapter(Protocol):
    """Optional capability for exchange-side LONG Spot OCO protection.

    Implementations reserve the long inventory once for both SELL legs,
    preserve list/leg identity, and cancel the sibling when either leg executes.
    """

    async def place_spot_protective_oco(
        self,
        request: SpotProtectiveOcoRequest,
    ) -> SpotProtectiveOcoResult:
        """Place the paired take-profit and stop-loss orders."""

    async def get_spot_protective_oco(
        self,
        client_order_list_id: str,
    ) -> SpotProtectiveOcoResult | None:
        """Retrieve one protective list by its stable local ID."""

    async def cancel_spot_protective_oco(
        self,
        client_order_list_id: str,
    ) -> SpotProtectiveOcoResult:
        """Cancel both legs as one operation and release the reserved inventory."""


@dataclass(frozen=True, slots=True)
class LocalOrderState:
    """Persisted local request/result pair supplied during exchange reconciliation."""

    request: OrderRequest
    result: OrderResult

    def __post_init__(self) -> None:
        if self.request.client_order_id != self.result.client_order_id:
            raise ValueError("Local order request and result IDs must match.")


class LocalExchangeStateProvider(Protocol):
    """Read-only source of the application's expected normalized account snapshot.

    Implementations must read from the application's own durable ledger. They
    must not initialize expected state from a remote exchange account response.
    """

    async def snapshot(self) -> ExchangeAccountSnapshot:
        """Return expected balances, positions and open orders from the local ledger."""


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
    "AssetLimit",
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
    "SpotProtectionAdapter",
    "SpotProtectiveOcoRequest",
    "SpotProtectiveOcoResult",
    "SpotProtectiveOrderLeg",
    "SpotProtectiveOrderListStatus",
    "SymbolRules",
]
