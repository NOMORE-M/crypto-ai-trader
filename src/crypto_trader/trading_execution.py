"""04 — TRADING & EXECUTION.

Provides a durable, deterministic paper-only order and portfolio engine.
The module deliberately has no live exchange order adapter or private API path.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import os
import sqlite3
import threading
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Protocol

from .ai_prediction_decision import (
    IndependentRiskManager,
    PortfolioRiskSnapshot,
    RiskLimits,
)
from .exchanges.base import HARD_MAXIMUM_ORDER_QUANTITY
from .foundation import (
    AppSettings,
    Clock,
    Instrument,
    MarketDataSource,
    MarketTicker,
    OrderExecutor,
    OrderRequest,
    OrderResult,
    OrderSide,
    OrderStatus,
    OrderType,
    RiskDecisionStatus,
    SystemClock,
    _round_down_to_increment,
    verify_sqlite_startup_connection,
)
from .foundation import _normalise_timestamp as _aware_utc

MODULE_ID = "04"
MODULE_NAME = "TRADING & EXECUTION"

_ZERO = Decimal("0")
_ONE = Decimal("1")
_TEN_THOUSAND = Decimal("10000")
_FUTURE_TOLERANCE = timedelta(seconds=5)
_TRUSTED_PROTECTIVE_EXIT_ORIGIN = object()
_PROTECTIVE_MONITOR_QUOTE_FAILURE_HALT_THRESHOLD = 3
_LOGGER = logging.getLogger(__name__)
_OPEN_STATUSES = (
    OrderStatus.PENDING.value,
    OrderStatus.OPEN.value,
    OrderStatus.PARTIALLY_FILLED.value,
)


class TradingExecutionError(RuntimeError):
    """Base error for the paper execution subsystem."""


class PaperTradingHaltedError(TradingExecutionError):
    """Raised when a new order is submitted while paper trading is halted."""


class DuplicateClientOrderIdError(TradingExecutionError):
    """Raised when an idempotency key is reused for a different order."""


class PaperOrderNotFoundError(TradingExecutionError):
    """Raised when an order lookup uses an unknown client order ID."""


class PaperVenueFilterEvidenceProvider(Protocol):
    """Optional read-only provider for separate venue symbol-filter assessments."""

    async def get_order_filter_evidence(
        self,
        order: OrderRequest,
        ticker: MarketTicker,
    ) -> object:
        """Return a timestamped venue-filter evaluation without changing paper prices."""


class PaperPortfolioError(TradingExecutionError):
    """Raised when the persisted paper portfolio cannot be valued safely."""


@dataclass(frozen=True, slots=True)
class AccumulationTranche:
    """One predeclared limit-buy tranche in a Spot accumulation plan."""

    limit_price: Decimal
    budget_fraction: Decimal

    def __post_init__(self) -> None:
        if (
            not isinstance(self.limit_price, Decimal)
            or not self.limit_price.is_finite()
            or self.limit_price <= _ZERO
        ):
            raise ValueError("Accumulation tranche limit_price must be positive and finite.")
        _validate_plan_fraction(self.budget_fraction, "budget_fraction")


@dataclass(frozen=True, slots=True)
class SpotAccumulationPlan:
    """Operator-frozen Spot DCA schedule; contains no model or cycle-low signal."""

    plan_id: str
    instrument: Instrument
    quote_budget: Decimal
    fee_reserve_fraction: Decimal
    tranches: tuple[AccumulationTranche, ...]

    def __post_init__(self) -> None:
        _validate_plan_id(self.plan_id)
        _require_spot_plan_instrument(self.instrument)
        if (
            not isinstance(self.quote_budget, Decimal)
            or not self.quote_budget.is_finite()
            or self.quote_budget <= _ZERO
        ):
            raise ValueError("Accumulation quote_budget must be positive and finite.")
        _validate_plan_fraction(
            self.fee_reserve_fraction,
            "fee_reserve_fraction",
            allow_zero=True,
            allow_one=False,
        )
        if not self.tranches or len(self.tranches) > 99:
            raise ValueError("An accumulation plan requires between one and 99 tranches.")
        if sum((item.budget_fraction for item in self.tranches), start=_ZERO) > _ONE:
            raise ValueError("Accumulation tranche budget fractions cannot exceed one.")
        prices = [item.limit_price for item in self.tranches]
        if any(left <= right for left, right in zip(prices, prices[1:], strict=False)):
            raise ValueError("Accumulation tranche limit prices must descend strictly.")


@dataclass(frozen=True, slots=True)
class ProfitTakingTranche:
    """One predeclared limit-sell tranche expressed as a position fraction."""

    limit_price: Decimal
    position_fraction: Decimal

    def __post_init__(self) -> None:
        if (
            not isinstance(self.limit_price, Decimal)
            or not self.limit_price.is_finite()
            or self.limit_price <= _ZERO
        ):
            raise ValueError("Profit-taking tranche limit_price must be positive and finite.")
        _validate_plan_fraction(self.position_fraction, "position_fraction")


@dataclass(frozen=True, slots=True)
class SpotProfitTakingPlan:
    """Operator-frozen scale-out ladder plus protection for its unsold remainder."""

    plan_id: str
    instrument: Instrument
    position_quantity: Decimal
    entry_fee_fraction: Decimal
    exit_fee_fraction: Decimal
    tranches: tuple[ProfitTakingTranche, ...]
    stop_loss_price: Decimal | None = None
    trailing_activation_price: Decimal | None = None
    trailing_distance_fraction: Decimal | None = None

    def __post_init__(self) -> None:
        _validate_plan_id(self.plan_id)
        _require_spot_plan_instrument(self.instrument)
        if (
            not isinstance(self.position_quantity, Decimal)
            or not self.position_quantity.is_finite()
            or self.position_quantity <= _ZERO
        ):
            raise ValueError("Profit-taking position_quantity must be positive and finite.")
        _validate_plan_fraction(
            self.entry_fee_fraction,
            "entry_fee_fraction",
            allow_zero=True,
            allow_one=False,
        )
        _validate_plan_fraction(
            self.exit_fee_fraction,
            "exit_fee_fraction",
            allow_zero=True,
            allow_one=False,
        )
        if not self.tranches or len(self.tranches) > 99:
            raise ValueError("A profit-taking plan requires between one and 99 tranches.")
        if sum((item.position_fraction for item in self.tranches), start=_ZERO) > _ONE:
            raise ValueError("Profit-taking position fractions cannot exceed one.")
        prices = [item.limit_price for item in self.tranches]
        if any(left >= right for left, right in zip(prices, prices[1:], strict=False)):
            raise ValueError("Profit-taking limit prices must rise strictly.")
        if (self.trailing_activation_price is None) != (
            self.trailing_distance_fraction is None
        ):
            raise ValueError("Trailing activation and distance must be configured together.")
        if self.stop_loss_price is None and self.trailing_activation_price is None:
            raise ValueError("A profit-taking ladder requires a stop-loss or trailing stop.")
        for name, price in (
            ("stop_loss_price", self.stop_loss_price),
            ("trailing_activation_price", self.trailing_activation_price),
        ):
            if price is not None and (
                not isinstance(price, Decimal)
                or not price.is_finite()
                or price <= _ZERO
            ):
                raise ValueError(f"{name} must be positive and finite.")
        if self.trailing_distance_fraction is not None:
            _validate_plan_fraction(
                self.trailing_distance_fraction,
                "trailing_distance_fraction",
                allow_one=False,
            )


class SpotAccumulationPlanner:
    """Build exchange-neutral, filter-rounded Spot DCA and scale-out orders.

    The caller supplies every price/fraction and must still send each request
    through the normal execution/risk adapter. Nothing in this planner predicts
    lows, submits authenticated requests, or bypasses portfolio limits.
    """

    @staticmethod
    def build_entry_orders(
        plan: SpotAccumulationPlan,
        created_at: datetime,
    ) -> tuple[OrderRequest, ...]:
        instrument = plan.instrument
        price_step, quantity_step = _require_plan_increments(instrument)
        fee_multiplier = _ONE + plan.fee_reserve_fraction
        orders: list[OrderRequest] = []
        previous_limit: Decimal | None = None
        for index, tranche in enumerate(plan.tranches, start=1):
            limit_price = _round_down_to_increment(tranche.limit_price, price_step)
            if limit_price <= _ZERO or (
                previous_limit is not None and limit_price >= previous_limit
            ):
                raise ValueError(
                    "Accumulation tranche prices must remain distinct after tick rounding."
                )
            previous_limit = limit_price
            tranche_budget = plan.quote_budget * tranche.budget_fraction
            quantity = _round_down_to_increment(
                tranche_budget / (limit_price * fee_multiplier),
                quantity_step,
            )
            _validate_planned_order_size(instrument, quantity, limit_price)
            orders.append(
                OrderRequest(
                    instrument=instrument,
                    side=OrderSide.BUY,
                    order_type=OrderType.LIMIT,
                    quantity=quantity,
                    client_order_id=_plan_order_id("acc", plan.plan_id, index),
                    created_at=created_at,
                    limit_price=limit_price,
                )
            )
        return tuple(orders)

    @staticmethod
    def build_profit_taking_orders(
        plan: SpotProfitTakingPlan,
        created_at: datetime,
        average_entry_price: Decimal,
    ) -> tuple[OrderRequest, ...]:
        instrument = plan.instrument
        price_step, quantity_step = _require_plan_increments(instrument)
        if (
            not isinstance(average_entry_price, Decimal)
            or not average_entry_price.is_finite()
            or average_entry_price <= _ZERO
        ):
            raise ValueError("Average entry price must be positive and finite.")
        if (
            plan.stop_loss_price is not None
            and plan.stop_loss_price >= average_entry_price
        ):
            raise ValueError("A Spot stop-loss must be below average entry.")
        if (
            plan.trailing_activation_price is not None
            and plan.trailing_activation_price <= average_entry_price
        ):
            raise ValueError("A Spot trailing stop must activate above average entry.")

        breakeven_price = (
            average_entry_price
            * (_ONE + plan.entry_fee_fraction)
            / (_ONE - plan.exit_fee_fraction)
        )
        orders: list[OrderRequest] = []
        previous_limit: Decimal | None = None
        for index, tranche in enumerate(plan.tranches, start=1):
            limit_price = _round_up_to_increment(tranche.limit_price, price_step)
            if previous_limit is not None and limit_price <= previous_limit:
                raise ValueError(
                    "Profit-taking tranche prices must remain distinct after tick rounding."
                )
            previous_limit = limit_price
            if limit_price <= breakeven_price:
                raise ValueError(
                    "Profit-taking limit must exceed fee-adjusted average entry price."
                )
            quantity = _round_down_to_increment(
                plan.position_quantity * tranche.position_fraction,
                quantity_step,
            )
            _validate_planned_order_size(instrument, quantity, limit_price)
            orders.append(
                OrderRequest(
                    instrument=instrument,
                    side=OrderSide.SELL,
                    order_type=OrderType.LIMIT,
                    quantity=quantity,
                    client_order_id=_plan_order_id("tp", plan.plan_id, index),
                    created_at=created_at,
                    limit_price=limit_price,
                    reduce_only=True,
                )
            )
        if sum((item.quantity for item in orders), start=_ZERO) > plan.position_quantity:
            raise ValueError("Profit-taking orders exceed the planned Spot position.")
        return tuple(orders)

    @staticmethod
    def build_regime_change_exit_order(
        plan_id: str,
        instrument: Instrument,
        quantity: Decimal,
        created_at: datetime,
    ) -> OrderRequest:
        _validate_plan_id(plan_id)
        _require_spot_plan_instrument(instrument)
        if not isinstance(quantity, Decimal) or not quantity.is_finite() or quantity <= _ZERO:
            raise ValueError("Regime exit quantity must be positive and finite.")
        if instrument.quantity_increment is None:
            raise ValueError("Regime exit requires the current quantity increment.")
        if quantity % instrument.quantity_increment != _ZERO:
            raise ValueError("Regime exit quantity violates the instrument increment.")
        if instrument.min_quantity is not None and quantity < instrument.min_quantity:
            raise ValueError("Regime exit quantity is below the instrument minimum.")
        return OrderRequest(
            instrument=instrument,
            side=OrderSide.SELL,
            order_type=OrderType.MARKET,
            quantity=quantity,
            client_order_id=_plan_order_id("reg", plan_id, 1),
            created_at=created_at,
            reduce_only=True,
        )


def _validate_plan_id(value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Plan ID cannot be empty.")


def _require_spot_plan_instrument(instrument: Instrument) -> None:
    if (
        instrument.market_type != "crypto"
        or instrument.product_type != "spot"
        or not instrument.supports_long
        or not instrument.is_active
    ):
        raise ValueError("Accumulation plans require an active long-only crypto Spot instrument.")


def _validate_plan_fraction(
    value: Decimal,
    name: str,
    *,
    allow_zero: bool = False,
    allow_one: bool = True,
) -> None:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError(f"{name} must be a finite Decimal fraction.")
    lower_valid = value >= _ZERO if allow_zero else value > _ZERO
    upper_valid = value <= _ONE if allow_one else value < _ONE
    if not lower_valid or not upper_valid:
        raise ValueError(f"{name} is outside its permitted fraction range.")


def _require_plan_increments(instrument: Instrument) -> tuple[Decimal, Decimal]:
    if instrument.price_increment is None or instrument.quantity_increment is None:
        raise ValueError("Spot plans require current price and quantity increments.")
    return instrument.price_increment, instrument.quantity_increment


def _round_up_to_increment(value: Decimal, increment: Decimal) -> Decimal:
    rounded_down = _round_down_to_increment(value, increment)
    return rounded_down if rounded_down == value else rounded_down + increment


def _validate_planned_order_size(
    instrument: Instrument,
    quantity: Decimal,
    limit_price: Decimal,
) -> None:
    if not limit_price.is_finite() or limit_price <= _ZERO:
        raise ValueError("Planned order limit price must be positive and finite.")
    if quantity <= _ZERO or not quantity.is_finite():
        raise ValueError("Planned order is below one quantity increment.")
    if (
        instrument.quantity_increment is not None
        and quantity % instrument.quantity_increment != _ZERO
    ):
        raise ValueError("Planned order quantity violates the instrument increment.")
    if instrument.min_quantity is not None and quantity < instrument.min_quantity:
        raise ValueError("Planned order is below the instrument minimum quantity.")
    if instrument.min_notional is not None and quantity * limit_price < instrument.min_notional:
        raise ValueError("Planned order is below the instrument minimum notional.")


def _plan_order_id(prefix: str, plan_id: str, tranche_index: int) -> str:
    digest = hashlib.sha256(plan_id.encode("utf-8")).hexdigest()[:12]
    return f"{prefix}-{digest}-{tranche_index:02d}"


@dataclass(frozen=True, slots=True)
class PaperExecutionConfig:
    """Paper execution assumptions and local persistence settings.

    The initial engine supports one quote-currency account (USDT by default).
    Fees and slippage are explicit deterministic assumptions, not exchange
    observations. The paper fee model charges a quote-asset fee on both BUY
    and reduce-only SELL fills. This is a quote-only simulator approximation:
    it does not model Binance's received-asset default or optional third-asset
    fee payment, and it never converts base/third-asset commissions to quote.
    Legacy signed rows remain readable but cannot be created or managed by
    the current paper execution path.
    """

    database_path: str | Path = "data/paper_trading.sqlite3"
    quote_asset: str = "USDT"
    starting_cash: Decimal = Decimal("10000")
    fee_rate: Decimal = Decimal("0.001")
    slippage_basis_points: Decimal = Decimal("5")
    maximum_fill_quantity_per_tick: Decimal | None = None
    maximum_ticker_age_seconds: float = 5.0
    order_expiry_seconds: int = 86400
    maximum_open_positions: int = 5
    # Hard portfolio/order caps, expressed in the configured quote asset.
    maximum_order_notional: Decimal = Decimal("1000")
    maximum_order_quantity: Decimal = HARD_MAXIMUM_ORDER_QUANTITY
    maximum_instrument_exposure_fraction: Decimal = Decimal("0.25")
    maximum_portfolio_exposure_fraction: Decimal = Decimal("0.60")
    maximum_daily_loss_fraction: Decimal = Decimal("0.05")
    maximum_drawdown_fraction: Decimal = Decimal("0.15")
    require_venue_filter_fidelity: bool = False

    def __post_init__(self) -> None:
        quote = self.quote_asset.strip().upper()
        if not quote or not quote.isalnum():
            raise ValueError("Paper quote_asset must be a non-empty alphanumeric code.")
        object.__setattr__(self, "quote_asset", quote)
        path_text = str(self.database_path)
        if not path_text.strip() and path_text != ":memory:":
            raise ValueError("database_path cannot be empty.")
        object.__setattr__(self, "database_path", path_text)
        for name, value in (
            ("starting_cash", self.starting_cash),
            ("fee_rate", self.fee_rate),
            ("slippage_basis_points", self.slippage_basis_points),
        ):
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ValueError(f"{name} must be a finite Decimal.")
        if self.starting_cash <= _ZERO:
            raise ValueError("starting_cash must be positive.")
        if self.fee_rate < _ZERO or self.fee_rate >= Decimal("0.10"):
            raise ValueError("fee_rate must be in the interval [0, 0.10).")
        if (
            self.slippage_basis_points < _ZERO
            or self.slippage_basis_points >= _TEN_THOUSAND
        ):
            raise ValueError("slippage_basis_points must be in [0, 10000).")
        if not isinstance(self.require_venue_filter_fidelity, bool):
            raise ValueError("require_venue_filter_fidelity must be a boolean.")
        if (
            not isinstance(self.maximum_order_quantity, Decimal)
            or not self.maximum_order_quantity.is_finite()
            or self.maximum_order_quantity <= _ZERO
            or self.maximum_order_quantity > HARD_MAXIMUM_ORDER_QUANTITY
        ):
            raise ValueError(
                "maximum_order_quantity must be positive and at most the hard maximum."
            )
        if self.maximum_fill_quantity_per_tick is not None:
            if (
                not isinstance(self.maximum_fill_quantity_per_tick, Decimal)
                or not self.maximum_fill_quantity_per_tick.is_finite()
                or self.maximum_fill_quantity_per_tick <= _ZERO
            ):
                raise ValueError("maximum_fill_quantity_per_tick must be a positive Decimal.")
        if (
            not isinstance(self.maximum_ticker_age_seconds, (float, int))
            or isinstance(self.maximum_ticker_age_seconds, bool)
            or not math.isfinite(self.maximum_ticker_age_seconds)
            or self.maximum_ticker_age_seconds <= 0
        ):
            raise ValueError("maximum_ticker_age_seconds must be a finite positive number.")
        if (
            not isinstance(self.order_expiry_seconds, int)
            or isinstance(self.order_expiry_seconds, bool)
            or self.order_expiry_seconds < 1
        ):
            raise ValueError("order_expiry_seconds must be a positive integer.")
        if (
            not isinstance(self.maximum_open_positions, int)
            or isinstance(self.maximum_open_positions, bool)
            or self.maximum_open_positions < 1
        ):
            raise ValueError("maximum_open_positions must be at least one.")
        # Share the risk manager's strict finite/range validation with config
        # parsing so saved dashboard/env values cannot weaken a hard cap.
        RiskLimits(
            maximum_order_notional=self.maximum_order_notional,
            maximum_instrument_exposure_fraction=self.maximum_instrument_exposure_fraction,
            maximum_portfolio_exposure_fraction=self.maximum_portfolio_exposure_fraction,
            maximum_daily_loss_fraction=self.maximum_daily_loss_fraction,
            maximum_drawdown_fraction=self.maximum_drawdown_fraction,
            maximum_open_positions=self.maximum_open_positions,
            maximum_market_price_age_seconds=self.maximum_ticker_age_seconds,
        )

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
    ) -> PaperExecutionConfig:
        """Build paper settings from the environment or an explicit test mapping."""
        if environ is None:
            AppSettings.from_env()  # Loads .env without overriding the process environment.
            source: Mapping[str, str] = os.environ
        else:
            source = environ

        require_venue_filter_text = source.get(
            "PAPER_TRADING_REQUIRE_VENUE_FILTER_FIDELITY",
            "false",
        ).strip().lower()
        if require_venue_filter_text not in {"true", "false"}:
            raise ValueError(
                "PAPER_TRADING_REQUIRE_VENUE_FILTER_FIDELITY must be true or false."
            )
        require_venue_filter_fidelity = require_venue_filter_text == "true"

        try:
            fill_text = source.get("PAPER_TRADING_MAX_FILL_QUANTITY_PER_TICK", "").strip()
            starting_cash = Decimal(
                source.get("PAPER_TRADING_STARTING_CASH", "10000")
            )
            fee_rate = Decimal(source.get("PAPER_TRADING_FEE_RATE", "0.001"))
            slippage = Decimal(source.get("PAPER_TRADING_SLIPPAGE_BPS", "5"))
            fill_cap = Decimal(fill_text) if fill_text else None
            ticker_age = float(
                source.get("PAPER_TRADING_MAX_TICKER_AGE_SECONDS", "5")
            )
            order_expiry = int(
                source.get("PAPER_TRADING_ORDER_EXPIRY_SECONDS", "86400")
            )
            maximum_open_positions = int(
                source.get("PAPER_TRADING_MAX_OPEN_POSITIONS", "5")
            )
            maximum_order_notional = Decimal(
                source.get("PAPER_TRADING_MAX_ORDER_NOTIONAL", "1000")
            )
            maximum_order_quantity = Decimal(
                source.get(
                    "PAPER_TRADING_MAX_ORDER_QUANTITY",
                    format(HARD_MAXIMUM_ORDER_QUANTITY, "f"),
                )
            )
            maximum_instrument_exposure_fraction = Decimal(
                source.get("PAPER_TRADING_MAX_INSTRUMENT_EXPOSURE_FRACTION", "0.25")
            )
            maximum_portfolio_exposure_fraction = Decimal(
                source.get("PAPER_TRADING_MAX_PORTFOLIO_EXPOSURE_FRACTION", "0.60")
            )
            maximum_daily_loss_fraction = Decimal(
                source.get("PAPER_TRADING_MAX_DAILY_LOSS_FRACTION", "0.05")
            )
            maximum_drawdown_fraction = Decimal(
                source.get("PAPER_TRADING_MAX_DRAWDOWN_FRACTION", "0.15")
            )
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(
                "Paper trading environment contains an invalid numeric setting."
            ) from exc

        # Refuse to initialise a writable paper ledger over the market-history
        # database, even when both paths are configured through the environment.
        paper_database_path = source.get(
            "PAPER_TRADING_DATABASE_PATH",
            "data/paper_trading.sqlite3",
        )
        market_database_path = source.get("MARKET_DATA_DATABASE_PATH")
        if (
            market_database_path
            and paper_database_path != ":memory:"
            and Path(paper_database_path).expanduser().resolve()
            == Path(market_database_path).expanduser().resolve()
        ):
            raise ValueError(
                "PAPER_TRADING_DATABASE_PATH must be separate from "
                "MARKET_DATA_DATABASE_PATH."
            )

        # Validate parsed values outside the parser guard so field-specific
        # range errors (for example NaN ticker age) are preserved for operators.
        return cls(
            database_path=paper_database_path,
            quote_asset=source.get("PAPER_TRADING_QUOTE_ASSET", "USDT"),
            starting_cash=starting_cash,
            fee_rate=fee_rate,
            slippage_basis_points=slippage,
            maximum_fill_quantity_per_tick=fill_cap,
            maximum_ticker_age_seconds=ticker_age,
            order_expiry_seconds=order_expiry,
            maximum_open_positions=maximum_open_positions,
            maximum_order_notional=maximum_order_notional,
            maximum_order_quantity=maximum_order_quantity,
            maximum_instrument_exposure_fraction=maximum_instrument_exposure_fraction,
            maximum_portfolio_exposure_fraction=maximum_portfolio_exposure_fraction,
            maximum_daily_loss_fraction=maximum_daily_loss_fraction,
            maximum_drawdown_fraction=maximum_drawdown_fraction,
            require_venue_filter_fidelity=require_venue_filter_fidelity,
        )


@dataclass(frozen=True, slots=True)
class PaperFill:
    """One simulated execution; fee_amount is always denominated in quote_asset.

    Paper fills use a quote-asset-only fee assumption on both sides, not an
    exchange commission observation or a multi-asset fee conversion.
    """

    fill_id: int
    client_order_id: str
    instrument: Instrument
    side: OrderSide
    quantity: Decimal
    price: Decimal
    fee_amount: Decimal
    fee_currency: str
    realised_pnl: Decimal
    filled_at: datetime | None
    model_id: str | None = None
    model_version: str | None = None
    model_registry_status: str | None = None
    quote_observed_at: datetime | None = None
    quote_bid_price: Decimal | None = None
    quote_ask_price: Decimal | None = None
    quote_last_price: Decimal | None = None
    reference_price: Decimal | None = None
    fee_rate: Decimal | None = None
    slippage_basis_points: Decimal | None = None
    venue_filter_evaluation_id: int | None = None


@dataclass(frozen=True, slots=True)
class PaperPosition:
    """Persisted position view; negative quantities are legacy rows only."""

    instrument: Instrument
    quantity: Decimal
    average_entry_price: Decimal
    reserved_margin: Decimal
    mark_price: Decimal
    mark_observed_at: datetime | None
    realised_pnl: Decimal
    updated_at: datetime
    model_id: str | None = None
    model_version: str | None = None
    model_registry_status: str | None = None

    @property
    def is_open(self) -> bool:
        return self.quantity != _ZERO

    @property
    def market_value(self) -> Decimal:
        return self.quantity * self.mark_price

    @property
    def notional_exposure(self) -> Decimal:
        return abs(self.market_value)


@dataclass(frozen=True, slots=True)
class PaperOrderDetails:
    """Extended paper-order state; rejection reasons and fills supplement OrderResult."""

    request: OrderRequest
    result: OrderResult
    rejection_reasons: tuple[str, ...]
    fills: tuple[PaperFill, ...]
    is_protective_exit: bool = False
    persisted_submitted_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class PaperFillExecutionDiagnostics:
    """Immutable fill diagnostics; residual is modeled slippage/rounding, not impact."""

    fill_id: int
    quantity: Decimal
    quote_observed_at: datetime | None
    quote_selected_before_submission: bool
    submission_to_quote_ms: int | None
    quote_to_fill_ms: int | None
    submission_to_fill_ms: int | None
    midquote_price: Decimal | None
    spread_crossing_cost: Decimal | None
    execution_residual: Decimal | None
    all_in_unit_debit: Decimal | None
    all_in_unit_proceeds: Decimal | None


@dataclass(frozen=True, slots=True)
class PaperLatencySummary:
    """Filled-quantity-weighted latency with explicit slice and quantity coverage."""

    weighted_mean_ms: Decimal | None
    covered_fill_count: int
    unknown_fill_count: int
    covered_quantity: Decimal
    unknown_quantity: Decimal


@dataclass(frozen=True, slots=True)
class PaperOrderExecutionDiagnostics:
    """Read-only execution timing diagnostics derived from one persisted order."""

    client_order_id: str
    instrument: Instrument
    side: OrderSide
    fill_count: int
    total_filled_quantity: Decimal
    first_fill: PaperFillExecutionDiagnostics | None
    fill_slices: tuple[PaperFillExecutionDiagnostics, ...]
    submission_to_quote: PaperLatencySummary
    quote_to_fill: PaperLatencySummary
    submission_to_fill: PaperLatencySummary


@dataclass(frozen=True, slots=True)
class PaperExitPlan:
    """Persistent exit instructions, deferred trigger and monitor failure state."""

    instrument: Instrument
    quantity: Decimal
    stop_loss_price: Decimal | None
    take_profit_price: Decimal | None
    created_at: datetime
    updated_at: datetime
    trailing_activation_price: Decimal | None = None
    trailing_distance_fraction: Decimal | None = None
    trailing_extreme_price: Decimal | None = None
    trailing_stop_price: Decimal | None = None
    horizon_exit_at: datetime | None = None
    deferred_reason: str | None = None
    deferred_trigger: str | None = None
    deferred_side: OrderSide | None = None
    deferred_price_basis: str | None = None
    deferred_executable_price: Decimal | None = None
    deferred_min_notional: Decimal | None = None
    deferred_checked_at: datetime | None = None
    consecutive_quote_unavailable_count: int = 0


@dataclass(frozen=True, slots=True)
class PaperReconciliationReport:
    """Read-only consistency audit across paper orders, fills, positions and ledger."""

    consistent: bool
    issues: tuple[str, ...]
    orders_audited: int
    fills_audited: int
    positions_audited: int
    ledger_entries_audited: int
    protective_plans_audited: int
    audited_at: datetime


@dataclass(frozen=True, slots=True)
class PaperPortfolioSnapshot:
    """Mark-to-market account snapshot in the configured quote currency."""

    quote_asset: str
    cash_balance: Decimal
    reserved_margin: Decimal
    available_cash: Decimal
    equity: Decimal
    peak_equity: Decimal
    total_exposure: Decimal
    daily_realised_pnl: Decimal
    open_positions_count: int
    halted: bool
    positions: tuple[PaperPosition, ...]

@dataclass(frozen=True, slots=True)
class PaperClosedPosition:
    """One closed position cycle with quote-asset-only simulated fees allocated."""

    instrument: Instrument
    side: str
    quantity: Decimal
    average_entry_price: Decimal
    average_exit_price: Decimal
    realised_pnl: Decimal
    return_fraction: Decimal
    fees_paid: Decimal
    opened_at: datetime
    closed_at: datetime
    model_id: str | None = None
    model_version: str | None = None
    model_registry_status: str | None = None


@dataclass(frozen=True, slots=True)
class PaperDashboardSnapshot:
    """Read-only quote-currency dashboard under the quote-only paper fee model.

    fees_paid and after-cost P&L use simulated quote-asset fees on both sides;
    they do not prove Binance base/third-asset commission equivalence.
    """

    quote_asset: str
    initial_cash: Decimal
    cash_balance: Decimal
    equity: Decimal
    total_pnl: Decimal
    realised_pnl: Decimal
    unrealised_pnl: Decimal
    fees_paid: Decimal
    open_positions: tuple[PaperPosition, ...]
    closed_positions: tuple[PaperClosedPosition, ...]
    closed_positions_total_count: int
    closed_positions_offset: int
    closed_positions_limit: int
    mark_updated_at: datetime | None


def _timestamp(value: datetime) -> str:
    return _aware_utc(value, "timestamp").isoformat()


def _parse_timestamp(value: str | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(value).astimezone(UTC)


def _diagnostic_timestamp(value: datetime | None, name: str) -> datetime | None:
    if value is None:
        return None
    try:
        return _aware_utc(value, name)
    except (TypeError, ValueError, OverflowError) as exc:
        raise PaperPortfolioError(f"paper_execution_timestamp_invalid:{name}") from exc


def _diagnostic_latency_ms(
    start: datetime | None,
    end: datetime | None,
    name: str,
) -> int | None:
    if start is None or end is None:
        return None
    delta = end - start
    if delta < timedelta(0):
        raise PaperPortfolioError(f"paper_execution_latency_negative:{name}")
    total_microseconds = (
        delta.days * 86_400_000_000
        + delta.seconds * 1_000_000
        + delta.microseconds
    )
    return total_microseconds // 1_000


def _expected_diagnostic_fill_price(
    order: OrderRequest,
    reference_price: Decimal,
    slippage_basis_points: Decimal,
) -> Decimal:
    slippage = slippage_basis_points / _TEN_THOUSAND
    if order.side is OrderSide.BUY:
        expected = reference_price * (_ONE + slippage)
        if order.order_type is OrderType.LIMIT:
            if order.limit_price is None or reference_price > order.limit_price:
                raise PaperPortfolioError("paper_execution_limit_reference_invalid")
            expected = min(expected, order.limit_price)
        if order.instrument.price_increment is not None:
            expected = _round_up_to_increment(
                expected, order.instrument.price_increment
            )
        if order.order_type is OrderType.LIMIT and order.limit_price is not None:
            if expected > order.limit_price:
                raise PaperPortfolioError("paper_execution_limit_price_invalid")
    else:
        expected = reference_price * (_ONE - slippage)
        if order.order_type is OrderType.LIMIT:
            if order.limit_price is None or reference_price < order.limit_price:
                raise PaperPortfolioError("paper_execution_limit_reference_invalid")
            expected = max(expected, order.limit_price)
        if order.instrument.price_increment is not None:
            expected = _round_down_to_increment(
                expected, order.instrument.price_increment
            )
        if order.order_type is OrderType.LIMIT and order.limit_price is not None:
            if expected < order.limit_price:
                raise PaperPortfolioError("paper_execution_limit_price_invalid")
    if not expected.is_finite() or expected <= _ZERO:
        raise PaperPortfolioError("paper_execution_expected_price_invalid")
    return expected


def _paper_fill_price_decomposition(
    order: OrderRequest,
    fill: PaperFill,
) -> tuple[
    Decimal | None,
    Decimal | None,
    Decimal | None,
    Decimal | None,
    Decimal | None,
]:
    provenance = (
        fill.quote_observed_at,
        fill.quote_bid_price,
        fill.quote_ask_price,
        fill.quote_last_price,
        fill.reference_price,
        fill.fee_rate,
        fill.slippage_basis_points,
    )
    if all(value is None for value in provenance):
        if order.maximum_entry_unit_cost is not None:
            raise PaperPortfolioError(
                f"paper_fill_capped_buy_provenance_missing:{fill.fill_id}"
            )
        return None, None, None, None, None

    required = (
        fill.quote_last_price,
        fill.reference_price,
        fill.fee_rate,
        fill.slippage_basis_points,
    )
    if any(value is None for value in required):
        raise PaperPortfolioError(
            f"paper_fill_execution_provenance_incomplete:{fill.fill_id}"
        )
    if fill.fee_currency.strip().upper() != order.instrument.quote_asset:
        raise PaperPortfolioError(
            f"paper_fill_execution_fee_currency_invalid:{fill.fill_id}"
        )

    bid = fill.quote_bid_price
    ask = fill.quote_ask_price
    for name, value in (("bid", bid), ("ask", ask)):
        if value is not None and (not value.is_finite() or value <= _ZERO):
            raise PaperPortfolioError(
                f"paper_fill_execution_quote_price_invalid:{fill.fill_id}:{name}"
            )
    if bid is not None and ask is not None and bid > ask:
        raise PaperPortfolioError(
            f"paper_fill_execution_quote_crossed:{fill.fill_id}"
        )

    reference = ask if order.side is OrderSide.BUY else bid
    if (
        reference is None
        or not reference.is_finite()
        or reference <= _ZERO
        or fill.reference_price != reference
    ):
        raise PaperPortfolioError(
            f"paper_fill_execution_reference_invalid:{fill.fill_id}"
        )

    fee_rate = fill.fee_rate
    slippage = fill.slippage_basis_points
    if (
        fee_rate is None
        or not fee_rate.is_finite()
        or not _ZERO <= fee_rate < Decimal("0.10")
        or slippage is None
        or not slippage.is_finite()
        or not _ZERO <= slippage < _TEN_THOUSAND
    ):
        raise PaperPortfolioError(
            f"paper_fill_execution_cost_assumptions_invalid:{fill.fill_id}"
        )
    quote_last = fill.quote_last_price
    if (
        quote_last is None
        or not quote_last.is_finite()
        or quote_last <= _ZERO
        or fill.quantity * fill.price * fee_rate != fill.fee_amount
        or not fill.price.is_finite()
        or fill.price <= _ZERO
        or not fill.quantity.is_finite()
        or fill.quantity <= _ZERO
    ):
        raise PaperPortfolioError(
            f"paper_fill_execution_fee_or_amount_invalid:{fill.fill_id}"
        )

    expected_price = _expected_diagnostic_fill_price(order, reference, slippage)
    if fill.price != expected_price:
        raise PaperPortfolioError(
            f"paper_fill_execution_price_provenance_invalid:{fill.fill_id}"
        )
    if order.maximum_entry_unit_cost is not None:
        cap = order.maximum_entry_unit_cost
        if (
            order.side is not OrderSide.BUY
            or order.reduce_only
            or not cap.is_finite()
            or cap <= _ZERO
            or fill.price * (_ONE + fee_rate) > cap
        ):
            raise PaperPortfolioError(
                f"paper_fill_execution_entry_cap_invalid:{fill.fill_id}"
            )

    midquote = None
    spread_crossing = None
    if bid is not None and ask is not None:
        midquote = (bid + ask) / Decimal("2")
        if order.side is OrderSide.BUY:
            spread_crossing = ask - midquote
        else:
            spread_crossing = midquote - bid
    execution_residual = (
        fill.price - reference
        if order.side is OrderSide.BUY
        else reference - fill.price
    )
    all_in_debit = (
        fill.price * (_ONE + fee_rate) if order.side is OrderSide.BUY else None
    )
    all_in_proceeds = (
        fill.price * (_ONE - fee_rate) if order.side is OrderSide.SELL else None
    )
    return (
        midquote,
        spread_crossing,
        execution_residual,
        all_in_debit,
        all_in_proceeds,
    )


def _build_fill_execution_diagnostics(
    details: PaperOrderDetails,
    fill: PaperFill,
    submitted_at: datetime | None,
) -> PaperFillExecutionDiagnostics:
    order = details.request
    if (
        fill.client_order_id != order.client_order_id
        or details.result.client_order_id != order.client_order_id
    ):
        raise PaperPortfolioError(
            f"paper_fill_parent_order_identity_mismatch:{fill.fill_id}"
        )
    if fill.instrument != order.instrument:
        raise PaperPortfolioError(f"paper_fill_instrument_mismatch:{fill.fill_id}")
    if fill.side is not order.side:
        raise PaperPortfolioError(f"paper_fill_side_mismatch:{fill.fill_id}")
    if (
        not fill.quantity.is_finite()
        or fill.quantity <= _ZERO
        or not fill.price.is_finite()
        or fill.price <= _ZERO
        or not fill.fee_amount.is_finite()
        or fill.fee_amount < _ZERO
    ):
        raise PaperPortfolioError(f"paper_fill_amount_invalid:{fill.fill_id}")

    if details.is_protective_exit and not (
        order.side is OrderSide.SELL
        and order.order_type is OrderType.MARKET
        and order.reduce_only
    ):
        raise PaperPortfolioError(
            f"paper_order_protective_exit_provenance_invalid:{order.client_order_id}"
        )

    filled_at = _diagnostic_timestamp(fill.filled_at, "filled_at")
    quote_at = _diagnostic_timestamp(fill.quote_observed_at, "quote_observed_at")
    quote_selected_before_submission = (
        submitted_at is not None
        and quote_at is not None
        and quote_at < submitted_at
    )
    if quote_selected_before_submission and not details.is_protective_exit:
        raise PaperPortfolioError(
            f"paper_fill_quote_before_submission:{fill.fill_id}"
        )
    if quote_at is not None and filled_at is not None and quote_at > filled_at:
        raise PaperPortfolioError(f"paper_fill_quote_after_fill:{fill.fill_id}")
    updated_at = _diagnostic_timestamp(details.result.updated_at, "order_updated_at")
    if (
        filled_at is not None
        and updated_at is not None
        and filled_at > updated_at
    ):
        raise PaperPortfolioError(f"paper_fill_after_order_update:{fill.fill_id}")

    (
        midquote,
        spread_crossing,
        execution_residual,
        all_in_debit,
        all_in_proceeds,
    ) = _paper_fill_price_decomposition(order, fill)
    return PaperFillExecutionDiagnostics(
        fill_id=fill.fill_id,
        quantity=fill.quantity,
        quote_observed_at=quote_at,
        quote_selected_before_submission=quote_selected_before_submission,
        submission_to_quote_ms=(
            None
            if quote_selected_before_submission
            else _diagnostic_latency_ms(
                submitted_at, quote_at, "submission_to_quote"
            )
        ),
        quote_to_fill_ms=_diagnostic_latency_ms(
            quote_at, filled_at, "quote_to_fill"
        ),
        submission_to_fill_ms=_diagnostic_latency_ms(
            submitted_at, filled_at, "submission_to_fill"
        ),
        midquote_price=midquote,
        spread_crossing_cost=spread_crossing,
        execution_residual=execution_residual,
        all_in_unit_debit=all_in_debit,
        all_in_unit_proceeds=all_in_proceeds,
    )


def _summarise_paper_latency(
    fill_slices: tuple[PaperFillExecutionDiagnostics, ...],
    field_name: str,
) -> PaperLatencySummary:
    known = [
        item
        for item in fill_slices
        if getattr(item, field_name) is not None
    ]
    unknown = [
        item
        for item in fill_slices
        if getattr(item, field_name) is None
    ]
    covered_quantity = sum((item.quantity for item in known), start=_ZERO)
    unknown_quantity = sum((item.quantity for item in unknown), start=_ZERO)
    weighted_total = sum(
        (
            Decimal(getattr(item, field_name)) * item.quantity
            for item in known
        ),
        start=_ZERO,
    )
    return PaperLatencySummary(
        weighted_mean_ms=(
            weighted_total / covered_quantity if covered_quantity > _ZERO else None
        ),
        covered_fill_count=len(known),
        unknown_fill_count=len(unknown),
        covered_quantity=covered_quantity,
        unknown_quantity=unknown_quantity,
    )


def build_paper_order_execution_diagnostics(
    details: PaperOrderDetails,
) -> PaperOrderExecutionDiagnostics:
    """Derive per-fill latency and quote-cost diagnostics without touching storage."""
    order = details.request
    if details.result.client_order_id != order.client_order_id:
        raise PaperPortfolioError("paper_order_result_identity_mismatch")
    submitted_at = _diagnostic_timestamp(
        details.persisted_submitted_at, "persisted_submitted_at"
    )
    if submitted_at is not None:
        request_created_at = _diagnostic_timestamp(
            order.created_at, "request_created_at"
        )
        if request_created_at != submitted_at:
            raise PaperPortfolioError("paper_order_submission_timestamp_mismatch")

    if len({fill.fill_id for fill in details.fills}) != len(details.fills):
        raise PaperPortfolioError("paper_order_duplicate_fill_identity")
    fill_slices = tuple(
        _build_fill_execution_diagnostics(details, fill, submitted_at)
        for fill in details.fills
    )
    total_quantity = sum((item.quantity for item in fill_slices), start=_ZERO)
    if (
        total_quantity != details.result.filled_quantity
        or total_quantity > order.quantity
    ):
        raise PaperPortfolioError("paper_order_filled_quantity_mismatch")
    first_fill = None
    first_fill_candidates: list[
        tuple[datetime, int, PaperFillExecutionDiagnostics]
    ] = []
    for fill, diagnostic in zip(details.fills, fill_slices, strict=True):
        timestamp = _diagnostic_timestamp(fill.filled_at, "filled_at")
        if timestamp is None:
            first_fill_candidates = []
            break
        first_fill_candidates.append((timestamp, fill.fill_id, diagnostic))
    if first_fill_candidates:
        first_fill = min(
            first_fill_candidates, key=lambda item: (item[0], item[1])
        )[2]

    return PaperOrderExecutionDiagnostics(
        client_order_id=order.client_order_id,
        instrument=order.instrument,
        side=order.side,
        fill_count=len(fill_slices),
        total_filled_quantity=total_quantity,
        first_fill=first_fill,
        fill_slices=fill_slices,
        submission_to_quote=_summarise_paper_latency(
            fill_slices, "submission_to_quote_ms"
        ),
        quote_to_fill=_summarise_paper_latency(
            fill_slices, "quote_to_fill_ms"
        ),
        submission_to_fill=_summarise_paper_latency(
            fill_slices, "submission_to_fill_ms"
        ),
    )


def _instrument_key(instrument: Instrument) -> str:
    return "\x1f".join(
        (
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol,
        )
    )


def _instrument_values(instrument: Instrument) -> tuple[object, ...]:
    return (
        instrument.exchange_id,
        instrument.market_type,
        instrument.product_type,
        instrument.symbol,
        instrument.base_asset,
        instrument.quote_asset,
        int(instrument.supports_long),
        int(instrument.supports_short),
        int(instrument.is_active),
        str(instrument.min_quantity) if instrument.min_quantity is not None else None,
        str(instrument.min_notional) if instrument.min_notional is not None else None,
        str(instrument.price_increment) if instrument.price_increment is not None else None,
        str(instrument.quantity_increment)
        if instrument.quantity_increment is not None
        else None,
    )


def _instrument_from_row(row: sqlite3.Row) -> Instrument:
    return Instrument(
        exchange_id=str(row["exchange_id"]),
        symbol=str(row["symbol"]),
        base_asset=str(row["base_asset"]),
        quote_asset=str(row["quote_asset"]),
        market_type=str(row["market_type"]),
        product_type=str(row["product_type"]),
        supports_long=bool(row["supports_long"]),
        supports_short=bool(row["supports_short"]),
        is_active=bool(row["is_active"]),
        min_quantity=Decimal(row["min_quantity"]) if row["min_quantity"] else None,
        min_notional=Decimal(row["min_notional"]) if row["min_notional"] else None,
        price_increment=(
            Decimal(row["price_increment"]) if row["price_increment"] else None
        ),
        quantity_increment=(
            Decimal(row["quantity_increment"]) if row["quantity_increment"] else None
        ),
    )


def _same_order_payload(left: OrderRequest, right: OrderRequest) -> bool:
    return (
        left.instrument == right.instrument
        and left.side is right.side
        and left.order_type is right.order_type
        and left.quantity == right.quantity
        and left.limit_price == right.limit_price
        and left.reduce_only is right.reduce_only
        and left.model_id == right.model_id
        and left.model_version == right.model_version
        and left.model_registry_status == right.model_registry_status
        and left.maximum_entry_unit_cost == right.maximum_entry_unit_cost
    )


@dataclass(frozen=True, slots=True)
class _PaperFillAccounting:
    """Calculated state for one atomic paper fill transaction."""

    order_row: sqlite3.Row
    instrument_key: str
    instrument_values: tuple[object, ...]
    new_quantity: Decimal
    new_average: Decimal
    new_position_reserved: Decimal
    position_realised: Decimal
    realised_pnl: Decimal
    cash_delta: Decimal
    daily_delta: Decimal
    base_delta: Decimal
    new_cash: Decimal
    total_reserved: Decimal
    position_model_id: str | None
    position_model_version: str | None
    position_model_status: str | None


class SQLitePaperTradingStore:
    """Standalone SQLite ledger for paper activity; never opens the market-data DB."""

    def __init__(
        self,
        database_path: str | Path,
        quote_asset: str,
        starting_cash: Decimal,
    ) -> None:
        self.database_path = str(database_path)
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(
            self.database_path,
            check_same_thread=False,
            timeout=10.0,
        )
        self._connection.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._closed = False
        self._connection.execute("PRAGMA foreign_keys = ON")
        verify_sqlite_startup_connection(self._connection, "paper-trading ledger")
        self._connection.execute("PRAGMA busy_timeout = 10000")
        if self.database_path != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
        self._create_schema()
        normalized_quote = quote_asset.strip().upper()
        existing_accounts = self._connection.execute(
            "SELECT quote_asset FROM paper_account"
        ).fetchall()
        if any(str(row["quote_asset"]) != normalized_quote for row in existing_accounts):
            self._connection.close()
            self._closed = True
            raise PaperPortfolioError(
                "A paper ledger database can contain only one configured quote asset."
            )
        now = _timestamp(datetime.now(UTC))
        with self._transaction() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO paper_account (
                    quote_asset, cash_balance, reserved_margin, peak_equity,
                    created_at, updated_at
                ) VALUES (?, ?, '0', ?, ?, ?)
                """,
                (normalized_quote, str(starting_cash), str(starting_cash), now, now),
            )
            account_row = connection.execute(
                "SELECT cash_balance FROM paper_account WHERE quote_asset = ?",
                (normalized_quote,),
            ).fetchone()
            baseline_row = connection.execute(
                """
                SELECT initial_cash FROM paper_account_baseline
                WHERE quote_asset = ?
                """,
                (normalized_quote,),
            ).fetchone()
            if baseline_row is None:
                cash_flow_rows = connection.execute(
                    """
                    SELECT amount FROM paper_ledger
                    WHERE asset = ? AND entry_type = 'quote_cash_flow'
                    """,
                    (normalized_quote,),
                ).fetchall()
                net_cash_flow = sum(
                    (Decimal(row["amount"]) for row in cash_flow_rows),
                    start=_ZERO,
                )
                inferred_initial_cash = (
                    Decimal(account_row["cash_balance"]) - net_cash_flow
                )
                connection.execute(
                    """
                    INSERT INTO paper_account_baseline (quote_asset, initial_cash)
                    VALUES (?, ?)
                    """,
                    (normalized_quote, str(inferred_initial_cash)),
                )
            connection.execute(
                """
                INSERT OR IGNORE INTO paper_state (state_key, state_value)
                VALUES ('halted', 'false')
                """
            )

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield self._connection
                self._connection.commit()
            except BaseException:
                # A COMMIT can fail too (for example SQLITE_FULL). Roll back
                # that still-open transaction before the next ledger operation.
                try:
                    self._connection.rollback()
                except sqlite3.Error:
                    pass
                raise

    def _create_account_and_order_schema(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS paper_account (
                quote_asset TEXT PRIMARY KEY,
                cash_balance TEXT NOT NULL,
                reserved_margin TEXT NOT NULL,
                peak_equity TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS paper_account_baseline (
                quote_asset TEXT PRIMARY KEY,
                initial_cash TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS paper_orders (
                client_order_id TEXT PRIMARY KEY,
                instrument_key TEXT NOT NULL,
                exchange_id TEXT NOT NULL,
                market_type TEXT NOT NULL,
                product_type TEXT NOT NULL,
                symbol TEXT NOT NULL,
                base_asset TEXT NOT NULL,
                quote_asset TEXT NOT NULL,
                supports_long INTEGER NOT NULL,
                supports_short INTEGER NOT NULL,
                is_active INTEGER NOT NULL,
                min_quantity TEXT,
                min_notional TEXT,
                price_increment TEXT,
                quantity_increment TEXT,
                side TEXT NOT NULL,
                order_type TEXT NOT NULL,
                quantity TEXT NOT NULL,
                limit_price TEXT,
                reduce_only INTEGER NOT NULL,
                status TEXT NOT NULL,
                filled_quantity TEXT NOT NULL,
                average_fill_price TEXT,
                fee_amount TEXT NOT NULL,
                fee_currency TEXT,
                rejection_reasons TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                model_id TEXT,
                model_version TEXT,
                model_registry_status TEXT,
                maximum_entry_unit_cost TEXT,
                is_protective_exit INTEGER NOT NULL DEFAULT 0
            );

            CREATE INDEX IF NOT EXISTS idx_paper_orders_status
                ON paper_orders (status, created_at);
            """
        )

    def _create_filter_evidence_schema(self) -> None:
        """Create append-only public filter snapshots and order evaluations."""
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS paper_filter_snapshots (
                snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_hash TEXT NOT NULL,
                instrument_key TEXT NOT NULL,
                exchange_id TEXT NOT NULL,
                symbol TEXT NOT NULL,
                venue_symbol TEXT NOT NULL,
                base_asset TEXT NOT NULL,
                quote_asset TEXT NOT NULL,
                market_type TEXT NOT NULL,
                product_type TEXT NOT NULL,
                source TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                parser_schema_version TEXT NOT NULL,
                raw_filters_json TEXT NOT NULL,
                filter_types_json TEXT NOT NULL,
                unknown_filter_types_json TEXT NOT NULL,
                duplicate_filter_types_json TEXT NOT NULL,
                completeness_state TEXT NOT NULL,
                completeness_reasons_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS paper_order_filter_evaluations (
                evaluation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_order_id TEXT NOT NULL REFERENCES paper_orders(client_order_id),
                evaluated_at TEXT NOT NULL,
                snapshot_id INTEGER REFERENCES paper_filter_snapshots(snapshot_id),
                paper_constraint_mode TEXT NOT NULL,
                fidelity_state TEXT NOT NULL,
                symbol_filter_result TEXT NOT NULL,
                reason_codes_json TEXT NOT NULL,
                percent_price_reference_json TEXT,
                market_notional_reference_json TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_paper_filter_evaluations_order
                ON paper_order_filter_evaluations (client_order_id, evaluation_id);
            """
        )

    def _create_schema(self) -> None:
        self._create_account_and_order_schema()
        self._create_filter_evidence_schema()
        self._connection.executescript(
            """

            CREATE TABLE IF NOT EXISTS paper_positions (
                instrument_key TEXT PRIMARY KEY,
                exchange_id TEXT NOT NULL,
                market_type TEXT NOT NULL,
                product_type TEXT NOT NULL,
                symbol TEXT NOT NULL,
                base_asset TEXT NOT NULL,
                quote_asset TEXT NOT NULL,
                supports_long INTEGER NOT NULL,
                supports_short INTEGER NOT NULL,
                is_active INTEGER NOT NULL,
                min_quantity TEXT,
                min_notional TEXT,
                price_increment TEXT,
                quantity_increment TEXT,
                quantity TEXT NOT NULL,
                average_entry_price TEXT NOT NULL,
                reserved_margin TEXT NOT NULL,
                mark_price TEXT NOT NULL,
                mark_observed_at TEXT,
                realised_pnl TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                model_id TEXT,
                model_version TEXT,
                model_registry_status TEXT
            );

            CREATE TABLE IF NOT EXISTS paper_fills (
                fill_id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_order_id TEXT NOT NULL REFERENCES paper_orders(client_order_id),
                instrument_key TEXT NOT NULL,
                side TEXT NOT NULL,
                quantity TEXT NOT NULL,
                price TEXT NOT NULL,
                fee_amount TEXT NOT NULL,
                fee_currency TEXT NOT NULL,
                realised_pnl TEXT NOT NULL,
                filled_at TEXT NOT NULL,
                quote_observed_at TEXT,
                quote_bid_price TEXT,
                quote_ask_price TEXT,
                quote_last_price TEXT,
                reference_price TEXT,
                fee_rate TEXT,
                slippage_basis_points TEXT,
                venue_filter_evaluation_id INTEGER
                    REFERENCES paper_order_filter_evaluations(evaluation_id)
            );

            CREATE INDEX IF NOT EXISTS idx_paper_fills_order
                ON paper_fills (client_order_id, fill_id);

            CREATE TABLE IF NOT EXISTS paper_daily_pnl (
                quote_asset TEXT NOT NULL,
                utc_date TEXT NOT NULL,
                realised_pnl TEXT NOT NULL,
                PRIMARY KEY (quote_asset, utc_date)
            );

            CREATE TABLE IF NOT EXISTS paper_daily_equity (
                quote_asset TEXT NOT NULL,
                utc_date TEXT NOT NULL,
                starting_equity TEXT NOT NULL,
                captured_at TEXT NOT NULL,
                PRIMARY KEY (quote_asset, utc_date)
            );

            CREATE TABLE IF NOT EXISTS paper_ledger (
                entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_order_id TEXT NOT NULL,
                instrument_key TEXT NOT NULL,
                asset TEXT NOT NULL,
                amount TEXT NOT NULL,
                entry_type TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS paper_state (
                state_key TEXT PRIMARY KEY,
                state_value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS paper_exit_plans (
                instrument_key TEXT PRIMARY KEY,
                exchange_id TEXT NOT NULL,
                market_type TEXT NOT NULL,
                product_type TEXT NOT NULL,
                symbol TEXT NOT NULL,
                base_asset TEXT NOT NULL,
                quote_asset TEXT NOT NULL,
                supports_long INTEGER NOT NULL,
                supports_short INTEGER NOT NULL,
                is_active INTEGER NOT NULL,
                min_quantity TEXT,
                min_notional TEXT,
                price_increment TEXT,
                quantity_increment TEXT,
                quantity TEXT NOT NULL,
                stop_loss_price TEXT,
                take_profit_price TEXT,
                trailing_activation_price TEXT,
                trailing_distance_fraction TEXT,
                trailing_extreme_price TEXT,
                trailing_stop_price TEXT,
                horizon_exit_at TEXT,
                deferred_reason TEXT,
                deferred_trigger TEXT,
                deferred_side TEXT,
                deferred_price_basis TEXT,
                deferred_executable_price TEXT,
                deferred_min_notional TEXT,
                deferred_checked_at TEXT,
                consecutive_quote_unavailable_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        self._ensure_exit_plan_trailing_columns()
        self._ensure_model_attribution_columns()
        self._ensure_maximum_entry_unit_cost_column()
        self._ensure_protective_exit_provenance_column()
        self._ensure_fill_quote_provenance_columns()
        self._ensure_venue_filter_evidence_columns()

    def _ensure_fill_quote_provenance_columns(self) -> None:
        """Add nullable quote provenance fields; legacy fills remain unknown."""
        columns = {
            str(row["name"])
            for row in self._connection.execute("PRAGMA table_info(paper_fills)")
        }
        for name in (
            "quote_observed_at",
            "quote_bid_price",
            "quote_ask_price",
            "quote_last_price",
            "reference_price",
            "fee_rate",
            "slippage_basis_points",
        ):
            if name not in columns:
                self._connection.execute(f"ALTER TABLE paper_fills ADD COLUMN {name} TEXT")

    def _ensure_venue_filter_evidence_columns(self) -> None:
        """Add a nullable per-fill venue-filter evaluation reference for legacy rows."""
        columns = {
            str(row["name"])
            for row in self._connection.execute("PRAGMA table_info(paper_fills)")
        }
        if "venue_filter_evaluation_id" not in columns:
            self._connection.execute(
                "ALTER TABLE paper_fills ADD COLUMN venue_filter_evaluation_id INTEGER"
            )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_paper_fills_filter_evaluation "
            "ON paper_fills (venue_filter_evaluation_id)"
        )

    def _ensure_model_attribution_columns(self) -> None:
        """Add nullable model provenance columns without disturbing existing ledger rows."""
        for table in ("paper_orders", "paper_positions"):
            columns = {
                str(row["name"])
                for row in self._connection.execute(f"PRAGMA table_info({table})")
            }
            for name in ("model_id", "model_version", "model_registry_status"):
                if name not in columns:
                    self._connection.execute(
                        f"ALTER TABLE {table} ADD COLUMN {name} TEXT"
                    )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_paper_orders_model "
            "ON paper_orders (model_id, model_version)"
        )

    def _ensure_maximum_entry_unit_cost_column(self) -> None:
        """Add the nullable Decimal-text cap without rewriting legacy paper orders."""
        columns = {
            str(row["name"])
            for row in self._connection.execute("PRAGMA table_info(paper_orders)")
        }
        if "maximum_entry_unit_cost" not in columns:
            self._connection.execute(
                "ALTER TABLE paper_orders ADD COLUMN maximum_entry_unit_cost TEXT"
            )

    def _ensure_protective_exit_provenance_column(self) -> None:
        """Add a fail-closed persisted origin marker to legacy paper orders."""
        columns = {
            str(row["name"])
            for row in self._connection.execute("PRAGMA table_info(paper_orders)")
        }
        if "is_protective_exit" not in columns:
            self._connection.execute(
                "ALTER TABLE paper_orders ADD COLUMN "
                "is_protective_exit INTEGER NOT NULL DEFAULT 0"
            )

    def _ensure_exit_plan_trailing_columns(self) -> None:
        """Add trailing, deferred and monitor state without dropping existing plans."""
        columns = {
            str(row["name"])
            for row in self._connection.execute("PRAGMA table_info(paper_exit_plans)")
        }
        for name in (
            "trailing_activation_price",
            "trailing_distance_fraction",
            "trailing_extreme_price",
            "trailing_stop_price",
            "horizon_exit_at",
            "deferred_reason",
            "deferred_trigger",
            "deferred_side",
            "deferred_price_basis",
            "deferred_executable_price",
            "deferred_min_notional",
            "deferred_checked_at",
        ):
            if name not in columns:
                self._connection.execute(
                    f"ALTER TABLE paper_exit_plans ADD COLUMN {name} TEXT"
                )
        if "consecutive_quote_unavailable_count" not in columns:
            self._connection.execute(
                "ALTER TABLE paper_exit_plans ADD COLUMN "
                "consecutive_quote_unavailable_count INTEGER NOT NULL DEFAULT 0"
            )

    @staticmethod
    def _row_to_request(row: sqlite3.Row) -> OrderRequest:
        return OrderRequest(
            instrument=_instrument_from_row(row),
            side=OrderSide(str(row["side"])),
            order_type=OrderType(str(row["order_type"])),
            quantity=Decimal(row["quantity"]),
            client_order_id=str(row["client_order_id"]),
            created_at=_parse_timestamp(str(row["created_at"])) or datetime.now(UTC),
            limit_price=Decimal(row["limit_price"]) if row["limit_price"] else None,
            reduce_only=bool(row["reduce_only"]),
            model_id=str(row["model_id"]) if row["model_id"] is not None else None,
            model_version=(
                str(row["model_version"]) if row["model_version"] is not None else None
            ),
            model_registry_status=(
                str(row["model_registry_status"])
                if row["model_registry_status"] is not None else None
            ),
            maximum_entry_unit_cost=(
                Decimal(row["maximum_entry_unit_cost"])
                if row["maximum_entry_unit_cost"] is not None else None
            ),
        )

    @staticmethod
    def _row_to_result(row: sqlite3.Row) -> OrderResult:
        fee_amount = Decimal(row["fee_amount"])
        return OrderResult(
            client_order_id=str(row["client_order_id"]),
            status=OrderStatus(str(row["status"])),
            updated_at=_parse_timestamp(str(row["updated_at"])) or datetime.now(UTC),
            exchange_order_id=f"paper:{row['client_order_id']}",
            filled_quantity=Decimal(row["filled_quantity"]),
            average_fill_price=(
                Decimal(row["average_fill_price"])
                if row["average_fill_price"] is not None
                else None
            ),
            fee_amount=fee_amount,
            fee_currency=str(row["fee_currency"]) if row["fee_currency"] else None,
        )

    def create_order(
        self,
        order: OrderRequest,
        now: datetime,
        *,
        _origin_token: object | None = None,
    ) -> bool:
        """Persist an order with provenance supplied only by the internal origin token."""
        is_protective_exit = (
            _origin_token is _TRUSTED_PROTECTIVE_EXIT_ORIGIN
        )
        if _origin_token is not None and not is_protective_exit:
            raise PaperPortfolioError("Protective-exit origin token is invalid.")
        if is_protective_exit and not (
            order.side is OrderSide.SELL
            and order.order_type is OrderType.MARKET
            and order.reduce_only
        ):
            raise PaperPortfolioError(
                "Protective-exit provenance requires a reduce-only MARKET SELL."
            )
        instrument = order.instrument
        instrument_key = _instrument_key(instrument)
        values = _instrument_values(instrument)
        with self._transaction() as connection:
            existing = connection.execute(
                "SELECT * FROM paper_orders WHERE client_order_id = ?",
                (order.client_order_id,),
            ).fetchone()
            if existing is not None:
                stored = self._row_to_request(existing)
                if (
                    not _same_order_payload(stored, order)
                    or bool(existing["is_protective_exit"]) != is_protective_exit
                ):
                    raise DuplicateClientOrderIdError(
                        "client_order_id already belongs to a different order request."
                    )
                return False

            connection.execute(
                """
                INSERT INTO paper_orders (
                    client_order_id, instrument_key, exchange_id, market_type,
                    product_type, symbol, base_asset, quote_asset, supports_long,
                    supports_short, is_active, min_quantity, min_notional,
                    price_increment, quantity_increment, side, order_type, quantity,
                    limit_price, reduce_only, status, filled_quantity,
                    average_fill_price, fee_amount, fee_currency, rejection_reasons,
                    created_at, updated_at, model_id, model_version, model_registry_status,
                    maximum_entry_unit_cost, is_protective_exit
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, '0', NULL, '0', NULL, '[]', ?, ?, ?, ?, ?, ?, ?
                )
                """,
                (
                    order.client_order_id,
                    instrument_key,
                    *values,
                    order.side.value,
                    order.order_type.value,
                    str(order.quantity),
                    str(order.limit_price) if order.limit_price is not None else None,
                    int(order.reduce_only),
                    OrderStatus.PENDING.value,
                    _timestamp(now),
                    _timestamp(now),
                    order.model_id,
                    order.model_version,
                    order.model_registry_status,
                    (
                        str(order.maximum_entry_unit_cost)
                        if order.maximum_entry_unit_cost is not None else None
                    ),
                    int(is_protective_exit),
                ),
            )
            return True

    def get_order_details(self, client_order_id: str) -> PaperOrderDetails | None:
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            row = self._connection.execute(
                "SELECT * FROM paper_orders WHERE client_order_id = ?",
                (client_order_id,),
            ).fetchone()
            if row is None:
                return None
            fills = self._connection.execute(
                "SELECT * FROM paper_fills WHERE client_order_id = ? ORDER BY fill_id",
                (client_order_id,),
            ).fetchall()
            return PaperOrderDetails(
                request=self._row_to_request(row),
                result=self._row_to_result(row),
                rejection_reasons=tuple(json.loads(str(row["rejection_reasons"]))),
                is_protective_exit=bool(row["is_protective_exit"]),
                persisted_submitted_at=(
                    _parse_timestamp(row["created_at"])
                    if row["created_at"] is not None else None
                ),
                fills=tuple(
                    PaperFill(
                        fill_id=int(fill["fill_id"]),
                        client_order_id=str(fill["client_order_id"]),
                        instrument=_instrument_from_row(
                            self._connection.execute(
                                """
                                SELECT * FROM paper_orders WHERE client_order_id = ?
                                """,
                                (client_order_id,),
                            ).fetchone()
                        ),
                        side=OrderSide(str(fill["side"])),
                        quantity=Decimal(fill["quantity"]),
                        price=Decimal(fill["price"]),
                        fee_amount=Decimal(fill["fee_amount"]),
                        fee_currency=str(fill["fee_currency"]),
                        realised_pnl=Decimal(fill["realised_pnl"]),
                        filled_at=_parse_timestamp(fill["filled_at"]),
                        model_id=(
                            str(row["model_id"]) if row["model_id"] is not None else None
                        ),
                        model_version=(
                            str(row["model_version"])
                            if row["model_version"] is not None else None
                        ),
                        model_registry_status=(
                            str(row["model_registry_status"])
                            if row["model_registry_status"] is not None else None
                        ),
                        quote_observed_at=_parse_timestamp(fill["quote_observed_at"]),
                        quote_bid_price=(
                            Decimal(fill["quote_bid_price"])
                            if fill["quote_bid_price"] is not None else None
                        ),
                        quote_ask_price=(
                            Decimal(fill["quote_ask_price"])
                            if fill["quote_ask_price"] is not None else None
                        ),
                        quote_last_price=(
                            Decimal(fill["quote_last_price"])
                            if fill["quote_last_price"] is not None else None
                        ),
                        reference_price=(
                            Decimal(fill["reference_price"])
                            if fill["reference_price"] is not None else None
                        ),
                        fee_rate=(
                            Decimal(fill["fee_rate"])
                            if fill["fee_rate"] is not None else None
                        ),
                        slippage_basis_points=(
                            Decimal(fill["slippage_basis_points"])
                            if fill["slippage_basis_points"] is not None else None
                        ),
                        venue_filter_evaluation_id=(
                            int(fill["venue_filter_evaluation_id"])
                            if fill["venue_filter_evaluation_id"] is not None else None
                        ),
                    )
                    for fill in fills
                ),
            )

    @staticmethod
    def _venue_filter_reference_json(reference: object | None) -> str | None:
        if reference is None:
            return None
        price = getattr(reference, "price", None)
        basis = getattr(reference, "basis", None)
        source = getattr(reference, "source", None)
        observed_at = getattr(reference, "observed_at", None)
        source_as_of = getattr(reference, "source_as_of", None)
        avg_price_minutes = getattr(reference, "avg_price_minutes", None)
        if (
            not isinstance(price, Decimal)
            or not price.is_finite()
            or price <= _ZERO
            or basis not in {"symbol_reference", "last_trade", "vwap"}
            or not isinstance(source, str)
            or not source
            or not isinstance(observed_at, datetime)
            or not isinstance(source_as_of, datetime)
            or source_as_of > observed_at
            or (
                basis == "symbol_reference"
                and avg_price_minutes is not None
            )
            or (
                basis == "last_trade"
                and avg_price_minutes != 0
            )
            or (
                basis == "vwap"
                and avg_price_minutes != 5
            )
        ):
            raise ValueError("Venue filter reference evidence is malformed.")
        return json.dumps(
            {
                "price": str(price),
                "basis": basis,
                "source": source,
                "observed_at": _timestamp(observed_at),
                "source_as_of": (
                    _timestamp(source_as_of)
                    if isinstance(source_as_of, datetime) else None
                ),
                "avg_price_minutes": avg_price_minutes,
            },
            sort_keys=True,
            separators=(",", ":"),
        )

    def _prepare_venue_filter_evidence(
        self,
        order: OrderRequest,
        evaluated: datetime,
        evidence: object | None,
        fallback_reason_codes: Sequence[str],
    ) -> tuple[
        tuple[object, ...] | None,
        str,
        str,
        tuple[str, ...],
        str | None,
        str | None,
    ]:
        snapshot = getattr(evidence, "snapshot", None) if evidence is not None else None
        fidelity_state = (
            str(getattr(evidence, "fidelity_state", "unknown"))
            if evidence is not None else "unknown"
        )
        symbol_result = (
            str(getattr(evidence, "symbol_filter_result", "unknown"))
            if evidence is not None else "unknown"
        )
        reasons = tuple(
            str(item) for item in (
                getattr(evidence, "reason_codes", ())
                if evidence is not None else fallback_reason_codes
            )
        )
        snapshot_values: tuple[object, ...] | None = None
        percent_json: str | None = None
        market_json: str | None = None
        try:
            if fidelity_state not in {"complete", "unknown"}:
                raise ValueError("Venue filter fidelity state is invalid.")
            if symbol_result not in {"pass", "fail", "unknown"}:
                raise ValueError("Venue filter result is invalid.")
            if fidelity_state == "complete" and symbol_result == "unknown":
                raise ValueError("Complete venue fidelity cannot have an unknown result.")
            if fidelity_state == "complete" and snapshot is None:
                raise ValueError("Complete venue fidelity requires a filter snapshot.")
            if fidelity_state == "unknown":
                symbol_result = "unknown"
            if snapshot is not None:
                snapshot_values = self._venue_filter_snapshot_values(
                    order,
                    evaluated,
                    snapshot,
                )
                completeness_state = str(getattr(snapshot, "completeness_state", "unknown"))
                if completeness_state != "complete":
                    fidelity_state = "unknown"
                    symbol_result = "unknown"
                    reasons = tuple(
                        dict.fromkeys(
                            (*reasons, *tuple(
                                str(item) for item in getattr(snapshot, "completeness_reasons", ())
                            ))
                        )
                    )
            percent_json = self._venue_filter_reference_json(
                getattr(evidence, "percent_price_reference", None)
                if evidence is not None else None
            )
            market_json = self._venue_filter_reference_json(
                getattr(evidence, "market_notional_reference", None)
                if evidence is not None else None
            )
        except (AttributeError, InvalidOperation, TypeError, ValueError) as exc:
            snapshot_values = None
            fidelity_state = "unknown"
            symbol_result = "unknown"
            reasons = tuple(
                dict.fromkeys(
                    (*reasons, f"venue_filter_evidence_invalid:{type(exc).__name__}")
                )
            )
            percent_json = None
            market_json = None
        if fidelity_state == "unknown":
            symbol_result = "unknown"
        return (
            snapshot_values,
            fidelity_state,
            symbol_result,
            reasons,
            percent_json,
            market_json,
        )

    @staticmethod
    def _venue_filter_snapshot_values(
        order: OrderRequest,
        evaluated: datetime,
        snapshot: object,
    ) -> tuple[object, ...]:
        snapshot_instrument = getattr(snapshot, "instrument", None)
        raw_filters_json = getattr(snapshot, "raw_filters_json", None)
        raw_hash = getattr(snapshot, "raw_filter_sha256", None)
        observed_at = getattr(snapshot, "observed_at", None)
        source = getattr(snapshot, "source", None)
        parser_version = getattr(snapshot, "parser_schema_version", None)
        venue_symbol = getattr(snapshot, "venue_symbol", None)
        if (
            snapshot_instrument != order.instrument
            or not isinstance(raw_filters_json, str)
            or not isinstance(raw_hash, str)
            or not isinstance(observed_at, datetime)
            or not isinstance(source, str)
            or not source
            or not isinstance(parser_version, str)
            or not parser_version
            or venue_symbol != f"{order.instrument.base_asset}{order.instrument.quote_asset}"
        ):
            raise ValueError("Venue filter snapshot identity or payload is malformed.")
        observed = _aware_utc(observed_at, "venue filter snapshot time")
        actual_hash = hashlib.sha256(raw_filters_json.encode("utf-8")).hexdigest()
        if actual_hash != raw_hash:
            raise ValueError("Venue filter snapshot hash does not match its payload.")
        if observed > evaluated:
            raise ValueError("Venue filter snapshot is after its evaluation time.")
        completeness_state = str(getattr(snapshot, "completeness_state", "unknown"))
        if completeness_state not in {"complete", "unknown"}:
            raise ValueError("Venue filter snapshot completeness state is invalid.")
        snapshot_types = tuple(str(item) for item in getattr(snapshot, "filter_types", ()))
        unknown_types = tuple(
            str(item) for item in getattr(snapshot, "unknown_filter_types", ())
        )
        duplicate_types = tuple(
            str(item) for item in getattr(snapshot, "duplicate_filter_types", ())
        )
        completeness_reasons = tuple(
            str(item) for item in getattr(snapshot, "completeness_reasons", ())
        )
        if completeness_state == "complete" and (
            unknown_types or duplicate_types or completeness_reasons
        ):
            raise ValueError("Complete venue filter snapshot contains unknown metadata.")
        return (
            raw_hash,
            _instrument_key(order.instrument),
            order.instrument.exchange_id,
            order.instrument.symbol,
            str(venue_symbol),
            order.instrument.base_asset,
            order.instrument.quote_asset,
            order.instrument.market_type,
            order.instrument.product_type,
            source,
            _timestamp(observed),
            parser_version,
            raw_filters_json,
            json.dumps(snapshot_types),
            json.dumps(unknown_types),
            json.dumps(duplicate_types),
            completeness_state,
            json.dumps(completeness_reasons),
        )

    def record_venue_filter_evaluation(
        self,
        order: OrderRequest,
        *,
        evaluated_at: datetime,
        evidence: object | None,
        fallback_reason_codes: Sequence[str] = (),
        require_venue_filter_fidelity: bool = False,
    ) -> tuple[int, str, str, tuple[str, ...]]:
        """Atomically persist an immutable filter snapshot and append-only evaluation."""
        evaluated = _aware_utc(evaluated_at, "venue filter evaluation time")
        (
            snapshot_values,
            fidelity_state,
            symbol_result,
            reason_codes,
            percent_json,
            market_json,
        ) = self._prepare_venue_filter_evidence(
            order,
            evaluated,
            evidence,
            fallback_reason_codes,
        )
        with self._transaction() as connection:
            order_row = connection.execute(
                "SELECT client_order_id FROM paper_orders WHERE client_order_id = ?",
                (order.client_order_id,),
            ).fetchone()
            if order_row is None:
                raise PaperOrderNotFoundError("Paper order does not exist.")
            snapshot_id: int | None = None
            if snapshot_values is not None:
                snapshot_cursor = connection.execute(
                    """
                    INSERT INTO paper_filter_snapshots (
                        snapshot_hash, instrument_key, exchange_id, symbol, venue_symbol,
                        base_asset, quote_asset, market_type, product_type,
                        source, observed_at, parser_schema_version, raw_filters_json,
                        filter_types_json, unknown_filter_types_json,
                        duplicate_filter_types_json, completeness_state,
                        completeness_reasons_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    snapshot_values,
                )
                snapshot_lastrowid = snapshot_cursor.lastrowid
                if snapshot_lastrowid is None:
                    raise TradingExecutionError(
                        "Venue filter snapshot insert did not return a row ID."
                    )
                snapshot_id = snapshot_lastrowid
            evaluation_cursor = connection.execute(
                """
                INSERT INTO paper_order_filter_evaluations (
                    client_order_id, evaluated_at, snapshot_id,
                    paper_constraint_mode, fidelity_state, symbol_filter_result,
                    reason_codes_json, percent_price_reference_json,
                    market_notional_reference_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order.client_order_id,
                    _timestamp(evaluated),
                    snapshot_id,
                    (
                        "venue_filter_fidelity_required"
                        if require_venue_filter_fidelity
                        else "generic_minimum_only"
                    ),
                    fidelity_state,
                    symbol_result,
                    json.dumps(reason_codes),
                    percent_json,
                    market_json,
                ),
            )
            evaluation_lastrowid = evaluation_cursor.lastrowid
            if evaluation_lastrowid is None:
                raise TradingExecutionError(
                    "Venue filter evaluation insert did not return a row ID."
                )
            evaluation_id = evaluation_lastrowid
        return evaluation_id, fidelity_state, symbol_result, reason_codes

    def list_orders(self, limit: int = 100) -> tuple[PaperOrderDetails, ...]:
        if limit < 1 or limit > 10000:
            raise ValueError("Order history limit must be between 1 and 10000.")
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            rows = self._connection.execute(
                "SELECT client_order_id FROM paper_orders ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return tuple(
            details
            for row in rows
            if (details := self.get_order_details(str(row["client_order_id"]))) is not None
        )

    def list_open_orders(self) -> tuple[PaperOrderDetails, ...]:
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            rows = self._connection.execute(
                """
                SELECT client_order_id FROM paper_orders
                WHERE status IN (?, ?, ?)
                ORDER BY created_at, client_order_id
                """,
                _OPEN_STATUSES,
            ).fetchall()
        return tuple(
            details
            for row in rows
            if (details := self.get_order_details(str(row["client_order_id"]))) is not None
        )

    def set_order_state(
        self,
        client_order_id: str,
        status: OrderStatus,
        now: datetime,
        rejection_reasons: Sequence[str] = (),
    ) -> None:
        with self._transaction() as connection:
            cursor = connection.execute(
                """
                UPDATE paper_orders
                SET status = ?, rejection_reasons = ?, updated_at = ?
                WHERE client_order_id = ?
                """,
                (
                    status.value,
                    json.dumps(tuple(rejection_reasons)),
                    _timestamp(now),
                    client_order_id,
                ),
            )
            if cursor.rowcount != 1:
                raise PaperOrderNotFoundError("Paper order does not exist.")

    def get_position(self, instrument: Instrument) -> PaperPosition:
        key = _instrument_key(instrument)
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            row = self._connection.execute(
                "SELECT * FROM paper_positions WHERE instrument_key = ?",
                (key,),
            ).fetchone()
        if row is None:
            return PaperPosition(
                instrument=instrument,
                quantity=_ZERO,
                average_entry_price=_ZERO,
                reserved_margin=_ZERO,
                mark_price=_ZERO,
                mark_observed_at=None,
                realised_pnl=_ZERO,
                updated_at=datetime.now(UTC),
            )
        return self._row_to_position(row)

    @staticmethod
    def _row_to_position(row: sqlite3.Row) -> PaperPosition:
        return PaperPosition(
            instrument=_instrument_from_row(row),
            quantity=Decimal(row["quantity"]),
            average_entry_price=Decimal(row["average_entry_price"]),
            reserved_margin=Decimal(row["reserved_margin"]),
            mark_price=Decimal(row["mark_price"]),
            mark_observed_at=_parse_timestamp(row["mark_observed_at"]),
            realised_pnl=Decimal(row["realised_pnl"]),
            updated_at=_parse_timestamp(str(row["updated_at"])) or datetime.now(UTC),
            model_id=str(row["model_id"]) if row["model_id"] is not None else None,
            model_version=(
                str(row["model_version"]) if row["model_version"] is not None else None
            ),
            model_registry_status=(
                str(row["model_registry_status"])
                if row["model_registry_status"] is not None else None
            ),
        )

    def list_positions(self, quote_asset: str) -> tuple[PaperPosition, ...]:
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            rows = self._connection.execute(
                """
                SELECT * FROM paper_positions
                WHERE quote_asset = ?
                ORDER BY instrument_key
                """,
                (quote_asset,),
            ).fetchall()
        return tuple(
            position
            for row in rows
            if (position := self._row_to_position(row)).quantity != _ZERO
        )

    def initial_cash(self, quote_asset: str) -> Decimal:
        """Return the original paper-account funding baseline."""
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            row = self._connection.execute(
                "SELECT initial_cash FROM paper_account_baseline WHERE quote_asset = ?",
                (quote_asset.strip().upper(),),
            ).fetchone()
        if row is None:
            raise PaperPortfolioError("Paper account baseline does not exist.")
        return Decimal(row["initial_cash"])

    def list_fills(self, quote_asset: str) -> tuple[PaperFill, ...]:
        """Return all quote-account fills in execution order for P&L attribution."""
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            rows = self._connection.execute(
                """
                SELECT
                    f.fill_id AS fill_id,
                    f.client_order_id AS fill_client_order_id,
                    f.side AS fill_side,
                    f.quantity AS fill_quantity,
                    f.price AS fill_price,
                    f.fee_amount AS fill_fee_amount,
                    f.fee_currency AS fill_fee_currency,
                    f.realised_pnl AS fill_realised_pnl,
                    f.filled_at AS fill_filled_at,
                    f.quote_observed_at AS fill_quote_observed_at,
                    f.quote_bid_price AS fill_quote_bid_price,
                    f.quote_ask_price AS fill_quote_ask_price,
                    f.quote_last_price AS fill_quote_last_price,
                    f.reference_price AS fill_reference_price,
                    f.fee_rate AS fill_fee_rate,
                    f.slippage_basis_points AS fill_slippage_basis_points,
                    f.venue_filter_evaluation_id AS fill_venue_filter_evaluation_id,
                    o.*
                FROM paper_fills AS f
                JOIN paper_orders AS o ON o.client_order_id = f.client_order_id
                WHERE o.quote_asset = ?
                ORDER BY f.fill_id ASC
                """,
                (quote_asset.strip().upper(),),
            ).fetchall()
        return tuple(
            PaperFill(
                fill_id=int(row["fill_id"]),
                client_order_id=str(row["fill_client_order_id"]),
                instrument=_instrument_from_row(row),
                side=OrderSide(str(row["fill_side"])),
                quantity=Decimal(row["fill_quantity"]),
                price=Decimal(row["fill_price"]),
                fee_amount=Decimal(row["fill_fee_amount"]),
                fee_currency=str(row["fill_fee_currency"]),
                realised_pnl=Decimal(row["fill_realised_pnl"]),
                filled_at=_parse_timestamp(row["fill_filled_at"]),
                model_id=str(row["model_id"]) if row["model_id"] is not None else None,
                model_version=(
                    str(row["model_version"]) if row["model_version"] is not None else None
                ),
                model_registry_status=(
                    str(row["model_registry_status"])
                    if row["model_registry_status"] is not None else None
                ),
                quote_observed_at=_parse_timestamp(row["fill_quote_observed_at"]),
                quote_bid_price=(
                    Decimal(row["fill_quote_bid_price"])
                    if row["fill_quote_bid_price"] is not None else None
                ),
                quote_ask_price=(
                    Decimal(row["fill_quote_ask_price"])
                    if row["fill_quote_ask_price"] is not None else None
                ),
                quote_last_price=(
                    Decimal(row["fill_quote_last_price"])
                    if row["fill_quote_last_price"] is not None else None
                ),
                reference_price=(
                    Decimal(row["fill_reference_price"])
                    if row["fill_reference_price"] is not None else None
                ),
                fee_rate=(
                    Decimal(row["fill_fee_rate"])
                    if row["fill_fee_rate"] is not None else None
                ),
                slippage_basis_points=(
                    Decimal(row["fill_slippage_basis_points"])
                    if row["fill_slippage_basis_points"] is not None else None
                ),
                venue_filter_evaluation_id=(
                    int(row["fill_venue_filter_evaluation_id"])
                    if row["fill_venue_filter_evaluation_id"] is not None else None
                ),
            )
            for row in rows
        )

    @staticmethod
    def _build_closed_position_record(
        fill: PaperFill,
        state: Mapping[str, object],
    ) -> PaperClosedPosition:
        closed_quantity = Decimal(str(state["closed_quantity"]))
        entry_notional = Decimal(str(state["entry_notional_closed"]))
        exit_notional = Decimal(str(state["exit_notional"]))
        realised = Decimal(str(state["realised"]))
        opened_at = state["opened_at"]
        closed_at = state["last_closed_at"]
        if not isinstance(opened_at, datetime) or not isinstance(closed_at, datetime):
            raise TradingExecutionError("Paper fill history contains invalid timestamps.")
        return PaperClosedPosition(
            instrument=fill.instrument,
            side=str(state["side"]),
            quantity=closed_quantity,
            average_entry_price=(
                entry_notional / closed_quantity
                if closed_quantity > _ZERO else _ZERO
            ),
            average_exit_price=(
                exit_notional / closed_quantity
                if closed_quantity > _ZERO else _ZERO
            ),
            realised_pnl=realised,
            return_fraction=(
                realised / entry_notional if entry_notional > _ZERO else _ZERO
            ),
            fees_paid=Decimal(str(state["fees_closed"])),
            opened_at=opened_at,
            closed_at=closed_at,
            model_id=(
                str(state["model_id"])
                if state.get("model_id") is not None else None
            ),
            model_version=(
                str(state["model_version"])
                if state.get("model_version") is not None else None
            ),
            model_registry_status=(
                str(state["model_registry_status"])
                if state.get("model_registry_status") is not None else None
            ),
        )

    @staticmethod
    def _closed_position_history(
        fills: Sequence[PaperFill],
    ) -> tuple[tuple[PaperClosedPosition, ...], Decimal, Decimal]:
        """Rebuild fill history, including legacy signed cycles, without trading them."""
        states: dict[str, dict[str, object]] = {}
        completed: list[PaperClosedPosition] = []
        realised_total = _ZERO
        open_entry_fees = _ZERO

        for fill in fills:
            if fill.filled_at is None:
                raise PaperPortfolioError("paper_fill_filled_at_unknown")
            fill_time = _aware_utc(fill.filled_at, "paper fill filled_at")
            if fill.fee_currency.strip().upper() != fill.instrument.quote_asset:
                raise PaperPortfolioError("paper_fill_fee_currency_not_quote_asset")
            key = _instrument_key(fill.instrument)
            state = states.get(key)
            signed_fill_quantity = (
                fill.quantity if fill.side is OrderSide.BUY else -fill.quantity
            )
            fee_remaining = fill.fee_amount

            if state is None or Decimal(str(state["quantity"])) == _ZERO:
                states[key] = {
                    "instrument": fill.instrument,
                    "quantity": signed_fill_quantity,
                    "average_entry": fill.price,
                    "entry_fees": fee_remaining,
                    "opened_at": fill_time,
                    "side": "LONG" if signed_fill_quantity > _ZERO else "SHORT",
                    "model_id": fill.model_id,
                    "model_version": fill.model_version,
                    "model_registry_status": fill.model_registry_status,
                    "realised": _ZERO,
                    "closed_quantity": _ZERO,
                    "entry_notional_closed": _ZERO,
                    "exit_notional": _ZERO,
                    "fees_closed": _ZERO,
                    "last_closed_at": fill_time,
                }
                continue

            quantity = Decimal(str(state["quantity"]))
            average_entry = Decimal(str(state["average_entry"]))
            entry_fees = Decimal(str(state["entry_fees"]))

            if quantity * signed_fill_quantity > _ZERO:
                old_abs = abs(quantity)
                new_abs = old_abs + abs(signed_fill_quantity)
                state["average_entry"] = (
                    (old_abs * average_entry + abs(signed_fill_quantity) * fill.price)
                    / new_abs
                )
                state["quantity"] = quantity + signed_fill_quantity
                state["entry_fees"] = entry_fees + fee_remaining
                continue

            close_quantity = min(abs(quantity), abs(signed_fill_quantity))
            entry_fee_allocated = (
                entry_fees * close_quantity / abs(quantity)
            )
            exit_fee_allocated = (
                fee_remaining * close_quantity / abs(signed_fill_quantity)
            )
            gross_realised = (
                (fill.price - average_entry) * close_quantity
                if quantity > _ZERO
                else (average_entry - fill.price) * close_quantity
            )
            net_realised = gross_realised - entry_fee_allocated - exit_fee_allocated
            realised_total += net_realised
            state["realised"] = Decimal(str(state["realised"])) + net_realised
            state["closed_quantity"] = (
                Decimal(str(state["closed_quantity"])) + close_quantity
            )
            state["entry_notional_closed"] = (
                Decimal(str(state["entry_notional_closed"]))
                + average_entry * close_quantity
            )
            state["exit_notional"] = (
                Decimal(str(state["exit_notional"])) + fill.price * close_quantity
            )
            state["fees_closed"] = (
                Decimal(str(state["fees_closed"]))
                + entry_fee_allocated
                + exit_fee_allocated
            )
            state["last_closed_at"] = fill_time

            remaining_quantity = abs(quantity) - close_quantity
            remaining_entry_fees = entry_fees - entry_fee_allocated
            fill_left = abs(signed_fill_quantity) - close_quantity
            fee_remaining -= exit_fee_allocated
            if remaining_quantity == _ZERO:
                completed.append(
                    SQLitePaperTradingStore._build_closed_position_record(fill, state)
                )
                if fill_left > _ZERO:
                    opposite_quantity = (
                        fill_left if signed_fill_quantity > _ZERO else -fill_left
                    )
                    states[key] = {
                        "instrument": fill.instrument,
                        "quantity": opposite_quantity,
                        "average_entry": fill.price,
                        "entry_fees": fee_remaining,
                        "opened_at": fill_time,
                        "side": "LONG" if opposite_quantity > _ZERO else "SHORT",
                        "realised": _ZERO,
                        "closed_quantity": _ZERO,
                        "entry_notional_closed": _ZERO,
                        "exit_notional": _ZERO,
                        "fees_closed": _ZERO,
                        "last_closed_at": fill_time,
                    }
                else:
                    state["quantity"] = _ZERO
                    state["entry_fees"] = _ZERO
            else:
                state["quantity"] = (
                    remaining_quantity if quantity > _ZERO else -remaining_quantity
                )
                state["entry_fees"] = remaining_entry_fees

        open_entry_fees = sum(
            (
                Decimal(str(state["entry_fees"]))
                for state in states.values()
                if Decimal(str(state["quantity"])) != _ZERO
            ),
            start=_ZERO,
        )
        ordered_completed = tuple(
            sorted(completed, key=lambda item: item.closed_at, reverse=True)
        )
        return ordered_completed, realised_total, open_entry_fees

    def dashboard_snapshot(
        self,
        quote_asset: str,
        now: datetime,
        *,
        closed_positions_offset: int = 0,
        closed_positions_limit: int = 50,
    ) -> PaperDashboardSnapshot:
        """Build an account snapshot and one bounded page of closed positions."""
        if (
            isinstance(closed_positions_offset, bool)
            or not isinstance(closed_positions_offset, int)
            or closed_positions_offset < 0
        ):
            raise ValueError("Closed-position offset must be a non-negative integer.")
        if (
            isinstance(closed_positions_limit, bool)
            or not isinstance(closed_positions_limit, int)
            or not 1 <= closed_positions_limit <= 200
        ):
            raise ValueError("Closed-position page size must be between 1 and 200.")
        quote = quote_asset.strip().upper()
        positions = self.list_positions(quote)
        account = self.account_values(quote, now)
        initial_cash = self.initial_cash(quote)
        fills = self.list_fills(quote)
        closed, realised_pnl, open_entry_fees = self._closed_position_history(fills)
        fees_paid = sum((fill.fee_amount for fill in fills), start=_ZERO)
        unrealised_gross = sum(
            (
                (position.mark_price - position.average_entry_price) * position.quantity
                if position.quantity > _ZERO
                else (position.average_entry_price - position.mark_price) * abs(position.quantity)
                for position in positions
            ),
            start=_ZERO,
        )
        unrealised_net = unrealised_gross - open_entry_fees
        equity = account["cash_balance"] + sum(
            (position.market_value for position in positions),
            start=_ZERO,
        )
        mark_times = [
            position.mark_observed_at
            for position in positions
            if position.mark_observed_at is not None
        ]
        latest_mark = max(mark_times) if mark_times else None
        return PaperDashboardSnapshot(
            quote_asset=quote,
            initial_cash=initial_cash,
            cash_balance=account["cash_balance"],
            equity=equity,
            total_pnl=equity - initial_cash,
            realised_pnl=realised_pnl,
            unrealised_pnl=unrealised_net,
            fees_paid=fees_paid,
            open_positions=positions,
            closed_positions=closed[
                closed_positions_offset:closed_positions_offset + closed_positions_limit
            ],
            closed_positions_total_count=len(closed),
            closed_positions_offset=closed_positions_offset,
            closed_positions_limit=closed_positions_limit,
            mark_updated_at=latest_mark,
        )

    def update_mark(self, instrument: Instrument, price: Decimal, observed_at: datetime) -> None:
        key = _instrument_key(instrument)
        now = _timestamp(observed_at)
        values = _instrument_values(instrument)
        with self._transaction() as connection:
            connection.execute(
                """
                INSERT INTO paper_positions (
                    instrument_key, exchange_id, market_type, product_type, symbol,
                    base_asset, quote_asset, supports_long, supports_short, is_active,
                    min_quantity, min_notional, price_increment, quantity_increment,
                    quantity, average_entry_price, reserved_margin, mark_price,
                    mark_observed_at, realised_pnl, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '0', '0', '0', ?, ?, '0', ?)
                ON CONFLICT(instrument_key) DO UPDATE SET
                    mark_price = excluded.mark_price,
                    mark_observed_at = excluded.mark_observed_at,
                    updated_at = excluded.updated_at
                """,
                (key, *values, str(price), now, now),
            )

    def set_halted(self, halted: bool) -> None:
        with self._transaction() as connection:
            connection.execute(
                """
                INSERT INTO paper_state (state_key, state_value)
                VALUES ('halted', ?)
                ON CONFLICT(state_key) DO UPDATE SET state_value = excluded.state_value
                """,
                ("true" if halted else "false",),
            )

    def is_halted(self) -> bool:
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            row = self._connection.execute(
                "SELECT state_value FROM paper_state WHERE state_key = 'halted'"
            ).fetchone()
        return row is not None and str(row["state_value"]) == "true"

    def account_values(
        self,
        quote_asset: str,
        now: datetime,
    ) -> dict[str, Decimal]:
        quote = quote_asset.strip().upper()
        day = _aware_utc(now, "now").date().isoformat()
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            account = self._connection.execute(
                "SELECT * FROM paper_account WHERE quote_asset = ?",
                (quote,),
            ).fetchone()
            if account is None:
                raise PaperPortfolioError(
                    f"Paper account for {quote} has not been initialised."
                )
            daily = self._connection.execute(
                """
                SELECT realised_pnl FROM paper_daily_pnl
                WHERE quote_asset = ? AND utc_date = ?
                """,
                (quote, day),
            ).fetchone()
        return {
            "cash_balance": Decimal(account["cash_balance"]),
            "reserved_margin": Decimal(account["reserved_margin"]),
            "peak_equity": Decimal(account["peak_equity"]),
            "daily_realised_pnl": Decimal(daily["realised_pnl"]) if daily else _ZERO,
        }

    def ensure_daily_equity_baseline(self, quote_asset: str, now: datetime) -> Decimal:
        """Persist the first pre-refresh mark-to-market equity for each UTC day.

        Called before live marks are refreshed, so a new day's baseline uses the
        last persisted marks from before that refresh. The baseline survives
        process restarts and is not overwritten by later snapshots in that day.
        """
        quote = quote_asset.strip().upper()
        now_utc = _aware_utc(now, "now")
        utc_date = now_utc.date().isoformat()
        with self._transaction() as connection:
            existing = connection.execute(
                """
                SELECT starting_equity FROM paper_daily_equity
                WHERE quote_asset = ? AND utc_date = ?
                """,
                (quote, utc_date),
            ).fetchone()
            if existing is not None:
                return Decimal(existing["starting_equity"])

            account = connection.execute(
                "SELECT cash_balance FROM paper_account WHERE quote_asset = ?",
                (quote,),
            ).fetchone()
            if account is None:
                raise PaperPortfolioError(
                    f"Paper account for {quote} has not been initialised."
                )
            position_rows = connection.execute(
                """
                SELECT quantity, mark_price FROM paper_positions
                WHERE quote_asset = ?
                """,
                (quote,),
            ).fetchall()
            starting_equity = Decimal(account["cash_balance"]) + sum(
                (
                    Decimal(row["quantity"]) * Decimal(row["mark_price"])
                    for row in position_rows
                ),
                start=_ZERO,
            )
            if starting_equity <= _ZERO:
                raise PaperPortfolioError(
                    "Cannot establish a positive daily starting-equity baseline."
                )
            connection.execute(
                """
                INSERT INTO paper_daily_equity (
                    quote_asset, utc_date, starting_equity, captured_at
                ) VALUES (?, ?, ?, ?)
                """,
                (quote, utc_date, str(starting_equity), _timestamp(now_utc)),
            )
            return starting_equity

    def build_risk_snapshot(self, instrument: Instrument, now: datetime) -> PortfolioRiskSnapshot:
        now_utc = _aware_utc(now, "now")
        # A direct store caller also gets a baseline. The live module calls this
        # before refreshing marks so day rollover does not lose the prior mark.
        daily_starting_equity = self.ensure_daily_equity_baseline(
            instrument.quote_asset,
            now_utc,
        )
        positions = self.list_positions(instrument.quote_asset)
        account = self.account_values(instrument.quote_asset, now_utc)
        total_exposure = sum(
            (position.notional_exposure for position in positions),
            start=_ZERO,
        )
        equity = account["cash_balance"] + sum(
            (position.market_value for position in positions),
            start=_ZERO,
        )
        peak_equity = max(account["peak_equity"], equity)
        instrument_position = next(
            (position for position in positions if position.instrument == instrument),
            None,
        )
        instrument_exposure = (
            instrument_position.notional_exposure if instrument_position else _ZERO
        )
        self._update_peak_equity(peak_equity, now_utc)
        if equity <= _ZERO:
            raise PaperPortfolioError(
                "Paper portfolio equity is non-positive; risk gate fails closed."
            )
        return PortfolioRiskSnapshot(
            quote_asset=instrument.quote_asset,
            equity=equity,
            peak_equity=peak_equity,
            total_exposure=total_exposure,
            instrument_exposure=instrument_exposure,
            daily_realised_pnl=account["daily_realised_pnl"],
            daily_starting_equity=daily_starting_equity,
            open_positions_count=len(positions),
            instrument_position_quantity=(
                instrument_position.quantity if instrument_position else _ZERO
            ),
        )

    def _update_peak_equity(self, peak_equity: Decimal, now: datetime) -> None:
        with self._transaction() as connection:
            connection.execute(
                """
                UPDATE paper_account SET peak_equity = ?, updated_at = ?
                """,
                (str(peak_equity), _timestamp(now)),
            )

    @staticmethod
    def _update_protective_plan_after_fill(
        connection: sqlite3.Connection,
        order: OrderRequest,
        is_protective_exit: bool,
        instrument_key: str,
        filled_quantity: Decimal,
        remaining_position_quantity: Decimal,
        now: datetime,
    ) -> None:
        """Keep a protective plan bounded to its remaining protected inventory."""
        plan_row = connection.execute(
            "SELECT quantity FROM paper_exit_plans WHERE instrument_key = ?",
            (instrument_key,),
        ).fetchone()
        if plan_row is None:
            return
        stored_plan_quantity = Decimal(plan_row["quantity"])
        if is_protective_exit:
            # A trusted protective order owns only the plan's protected tranche.
            # Consume each fill atomically, including later fills when an
            # already-open partial order is advanced by the monitor.
            adjusted_plan_quantity = max(
                _ZERO,
                stored_plan_quantity - filled_quantity,
            )
        else:
            # Manual partial closes and non-protective fills retain the
            # remaining plan, bounded by the net position.
            adjusted_plan_quantity = stored_plan_quantity
        adjusted_plan_quantity = min(
            adjusted_plan_quantity,
            abs(remaining_position_quantity),
        )
        if adjusted_plan_quantity <= _ZERO:
            connection.execute(
                "DELETE FROM paper_exit_plans WHERE instrument_key = ?",
                (instrument_key,),
            )
        else:
            connection.execute(
                """
                UPDATE paper_exit_plans
                SET quantity = ?, updated_at = ?
                WHERE instrument_key = ?
                """,
                (str(adjusted_plan_quantity), _timestamp(now), instrument_key),
            )

    def _calculate_fill_accounting(
        self,
        connection: sqlite3.Connection,
        order: OrderRequest,
        quantity: Decimal,
        price: Decimal,
        fee: Decimal,
        key: str,
    ) -> _PaperFillAccounting:
        order_row = connection.execute(
            "SELECT * FROM paper_orders WHERE client_order_id = ?",
            (order.client_order_id,),
        ).fetchone()
        if order_row is None:
            raise PaperOrderNotFoundError("Paper order does not exist.")
        status = OrderStatus(str(order_row["status"]))
        if status not in (OrderStatus.PENDING, OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise TradingExecutionError("Only an open paper order can receive a fill.")

        position = connection.execute(
            "SELECT * FROM paper_positions WHERE instrument_key = ?",
            (key,),
        ).fetchone()
        old_quantity = Decimal(position["quantity"]) if position else _ZERO
        average_entry = (
            Decimal(position["average_entry_price"]) if position else _ZERO
        )
        position_reserved = (
            Decimal(position["reserved_margin"]) if position else _ZERO
        )
        position_realised = (
            Decimal(position["realised_pnl"]) if position else _ZERO
        )
        account = connection.execute(
            "SELECT * FROM paper_account WHERE quote_asset = ?",
            (order.instrument.quote_asset,),
        ).fetchone()
        if account is None:
            raise PaperPortfolioError("No paper account exists for this quote asset.")
        cash = Decimal(account["cash_balance"])
        total_reserved = Decimal(account["reserved_margin"])
        notional = quantity * price
        new_quantity = old_quantity
        new_average = average_entry
        new_position_reserved = position_reserved
        realised_pnl = _ZERO
        cash_delta = _ZERO
        daily_delta = _ZERO
        base_delta = _ZERO

        if order.reduce_only:
            if order.side is not OrderSide.SELL:
                raise TradingExecutionError("paper_short_covers_not_supported")
            if old_quantity <= _ZERO or quantity > old_quantity:
                raise TradingExecutionError(
                    "Reduce-only SELL must not exceed an existing long position."
                )
            realised_pnl = (price - average_entry) * quantity - fee
            new_quantity = old_quantity - quantity
            cash_delta = notional - fee
            daily_delta = (price - average_entry) * quantity - fee
            base_delta = -quantity
        elif order.side is OrderSide.BUY:
            if old_quantity < _ZERO:
                raise TradingExecutionError(
                    "A legacy negative paper position is read-only."
                )
            cost = notional + fee
            if cash - total_reserved < cost:
                raise TradingExecutionError("Insufficient available paper quote balance.")
            new_quantity = old_quantity + quantity
            new_average = (
                (old_quantity * average_entry + quantity * price) / new_quantity
            )
            cash_delta = -cost
            daily_delta = -fee
            base_delta = quantity
        else:
            raise TradingExecutionError("paper_short_entries_not_supported")

        new_cash = cash + cash_delta
        if new_cash < total_reserved:
            raise TradingExecutionError(
                "Paper cash cannot fall below reserved balances."
            )
        if new_quantity == _ZERO:
            new_average = _ZERO
            new_position_reserved = _ZERO

        opens_new_position = old_quantity == _ZERO and new_quantity != _ZERO
        if opens_new_position:
            position_model_id = order.model_id
            position_model_version = order.model_version
            position_model_status = order.model_registry_status
        elif position is not None:
            position_model_id = (
                str(position["model_id"])
                if position["model_id"] is not None else None
            )
            position_model_version = (
                str(position["model_version"])
                if position["model_version"] is not None else None
            )
            position_model_status = (
                str(position["model_registry_status"])
                if position["model_registry_status"] is not None else None
            )
        else:
            position_model_id = None
            position_model_version = None
            position_model_status = None

        return _PaperFillAccounting(
            order_row=order_row,
            instrument_key=key,
            instrument_values=_instrument_values(order.instrument),
            new_quantity=new_quantity,
            new_average=new_average,
            new_position_reserved=new_position_reserved,
            position_realised=position_realised,
            realised_pnl=realised_pnl,
            cash_delta=cash_delta,
            daily_delta=daily_delta,
            base_delta=base_delta,
            new_cash=new_cash,
            total_reserved=total_reserved,
            position_model_id=position_model_id,
            position_model_version=position_model_version,
            position_model_status=position_model_status,
        )

    def _persist_fill_position_and_account(
        self,
        connection: sqlite3.Connection,
        order: OrderRequest,
        accounting: _PaperFillAccounting,
        quantity: Decimal,
        mark_price: Decimal,
        now: datetime,
    ) -> None:
        connection.execute(
            """
            INSERT INTO paper_positions (
                instrument_key, exchange_id, market_type, product_type, symbol,
                base_asset, quote_asset, supports_long, supports_short, is_active,
                min_quantity, min_notional, price_increment, quantity_increment,
                quantity, average_entry_price, reserved_margin, mark_price,
                mark_observed_at, realised_pnl, updated_at,
                model_id, model_version, model_registry_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(instrument_key) DO UPDATE SET
                quantity = excluded.quantity,
                average_entry_price = excluded.average_entry_price,
                reserved_margin = excluded.reserved_margin,
                mark_price = excluded.mark_price,
                mark_observed_at = excluded.mark_observed_at,
                realised_pnl = excluded.realised_pnl,
                updated_at = excluded.updated_at,
                model_id = excluded.model_id,
                model_version = excluded.model_version,
                model_registry_status = excluded.model_registry_status
            """,
            (
                accounting.instrument_key,
                *accounting.instrument_values,
                str(accounting.new_quantity),
                str(accounting.new_average),
                str(accounting.new_position_reserved),
                str(mark_price),
                _timestamp(now),
                str(accounting.position_realised + accounting.realised_pnl),
                _timestamp(now),
                accounting.position_model_id,
                accounting.position_model_version,
                accounting.position_model_status,
            ),
        )
        connection.execute(
            """
            UPDATE paper_account
            SET cash_balance = ?, reserved_margin = ?, updated_at = ?
            WHERE quote_asset = ?
            """,
            (
                str(accounting.new_cash),
                str(accounting.total_reserved),
                _timestamp(now),
                order.instrument.quote_asset,
            ),
        )
        self._update_protective_plan_after_fill(
            connection,
            order,
            bool(accounting.order_row["is_protective_exit"]),
            accounting.instrument_key,
            quantity,
            accounting.new_quantity,
            now,
        )

    def _persist_fill_order_and_ledger(
        self,
        connection: sqlite3.Connection,
        order: OrderRequest,
        accounting: _PaperFillAccounting,
        quantity: Decimal,
        price: Decimal,
        fee: Decimal,
        now: datetime,
        ticker: MarketTicker,
        fee_rate: Decimal,
        slippage_basis_points: Decimal,
        venue_filter_evaluation_id: int | None,
    ) -> None:
        utc_day = now.date().isoformat()
        daily_row = connection.execute(
            """
            SELECT realised_pnl FROM paper_daily_pnl
            WHERE quote_asset = ? AND utc_date = ?
            """,
            (order.instrument.quote_asset, utc_day),
        ).fetchone()
        daily_total = (
            Decimal(daily_row["realised_pnl"]) + accounting.daily_delta
            if daily_row is not None
            else accounting.daily_delta
        )
        connection.execute(
            """
            INSERT INTO paper_daily_pnl (quote_asset, utc_date, realised_pnl)
            VALUES (?, ?, ?)
            ON CONFLICT(quote_asset, utc_date) DO UPDATE SET
                realised_pnl = excluded.realised_pnl
            """,
            (order.instrument.quote_asset, utc_day, str(daily_total)),
        )
        connection.execute(
            """
            INSERT INTO paper_fills (
                client_order_id, instrument_key, side, quantity, price,
                fee_amount, fee_currency, realised_pnl, filled_at,
                quote_observed_at, quote_bid_price, quote_ask_price,
                quote_last_price, reference_price, fee_rate, slippage_basis_points,
                venue_filter_evaluation_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order.client_order_id,
                accounting.instrument_key,
                order.side.value,
                str(quantity),
                str(price),
                str(fee),
                order.instrument.quote_asset,
                str(accounting.realised_pnl),
                _timestamp(now),
                _timestamp(ticker.observed_at),
                str(ticker.bid_price) if ticker.bid_price is not None else None,
                str(ticker.ask_price) if ticker.ask_price is not None else None,
                str(ticker.last_price),
                str(ticker.ask_price if order.side is OrderSide.BUY else ticker.bid_price),
                str(fee_rate),
                str(slippage_basis_points),
                venue_filter_evaluation_id,
            ),
        )
        for asset, amount, entry_type in (
            (
                order.instrument.quote_asset,
                accounting.cash_delta,
                "quote_cash_flow",
            ),
            (
                order.instrument.base_asset,
                accounting.base_delta,
                "base_position_flow",
            ),
        ):
            if amount != _ZERO:
                connection.execute(
                    """
                    INSERT INTO paper_ledger (
                        client_order_id, instrument_key, asset, amount,
                        entry_type, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order.client_order_id,
                        accounting.instrument_key,
                        asset,
                        str(amount),
                        entry_type,
                        _timestamp(now),
                    ),
                )
        previous_filled = Decimal(accounting.order_row["filled_quantity"])
        previous_fill_rows = connection.execute(
            """
            SELECT price, quantity FROM paper_fills
            WHERE client_order_id = ?
            ORDER BY fill_id
            """,
            (order.client_order_id,),
        ).fetchall()
        previous_quote_total = sum(
            (
                Decimal(row["price"]) * Decimal(row["quantity"])
                for row in previous_fill_rows
            ),
            start=_ZERO,
        )
        total_filled = previous_filled + quantity
        average_fill = previous_quote_total / total_filled
        total_fee = Decimal(accounting.order_row["fee_amount"]) + fee
        new_status = (
            OrderStatus.FILLED
            if total_filled >= Decimal(accounting.order_row["quantity"])
            else OrderStatus.PARTIALLY_FILLED
        )
        connection.execute(
            """
            UPDATE paper_orders
            SET status = ?, filled_quantity = ?, average_fill_price = ?,
                fee_amount = ?, fee_currency = ?, updated_at = ?
            WHERE client_order_id = ?
            """,
            (
                new_status.value,
                str(total_filled),
                str(average_fill),
                str(total_fee),
                order.instrument.quote_asset,
                _timestamp(now),
                order.client_order_id,
            ),
        )

    def _validate_persisted_fill_boundary(
        self,
        connection: sqlite3.Connection,
        order: OrderRequest,
        accounting: _PaperFillAccounting,
        price: Decimal,
        fee_rate: Decimal,
        observed_at: datetime,
        now: datetime,
        venue_filter_evaluation_id: int | None,
    ) -> None:
        persisted_order = accounting.order_row
        if venue_filter_evaluation_id is not None:
            evaluation = connection.execute(
                """
                SELECT client_order_id, evaluated_at
                FROM paper_order_filter_evaluations
                WHERE evaluation_id = ?
                """,
                (venue_filter_evaluation_id,),
            ).fetchone()
            evaluation_at = (
                _parse_timestamp(str(evaluation["evaluated_at"]))
                if evaluation is not None else None
            )
            if (
                evaluation is None
                or str(evaluation["client_order_id"]) != order.client_order_id
                or evaluation_at is None
                or evaluation_at < observed_at
                or evaluation_at > now
            ):
                raise PaperPortfolioError(
                    "Fill venue-filter evaluation is missing, mismatched or future-dated."
                )
        persisted_submitted_at = _parse_timestamp(str(persisted_order["created_at"]))
        persisted_limit = (
            Decimal(persisted_order["limit_price"])
            if persisted_order["limit_price"] is not None else None
        )
        if (
            _instrument_from_row(persisted_order) != order.instrument
            or str(persisted_order["side"]) != order.side.value
            or str(persisted_order["order_type"]) != order.order_type.value
            or Decimal(persisted_order["quantity"]) != order.quantity
            or persisted_limit != order.limit_price
            or bool(persisted_order["reduce_only"]) != order.reduce_only
        ):
            raise PaperPortfolioError("Fill request does not match the persisted paper order.")
        is_protective_exit = bool(persisted_order["is_protective_exit"])
        if is_protective_exit and not (
            order.side is OrderSide.SELL
            and order.order_type is OrderType.MARKET
            and order.reduce_only
        ):
            raise PaperPortfolioError(
                "Persisted protective-exit provenance is invalid."
            )
        if (
            persisted_submitted_at is None
            or (
                observed_at < persisted_submitted_at
                and not is_protective_exit
            )
            or observed_at > now
        ):
            raise PaperPortfolioError(
                "Fill quote timestamp is outside order submission/fill time."
            )
        cap_value = persisted_order["maximum_entry_unit_cost"]
        if cap_value is not None:
            cap = Decimal(str(cap_value))
            if not cap.is_finite() or cap <= _ZERO:
                raise PaperPortfolioError("maximum_entry_unit_cost_invalid")
            if order.side is not OrderSide.BUY or order.reduce_only:
                raise PaperPortfolioError("maximum_entry_unit_cost_order_invalid")
            all_in_unit_cost = price * (_ONE + fee_rate)
            if (
                not all_in_unit_cost.is_finite()
                or all_in_unit_cost > cap
            ):
                raise PaperPortfolioError("maximum_entry_unit_cost_exceeded")
            return

    def apply_fill(
        self,
        order: OrderRequest,
        quantity: Decimal,
        price: Decimal,
        fee: Decimal,
        mark_price: Decimal,
        filled_at: datetime,
        ticker: MarketTicker,
        fee_rate: Decimal,
        slippage_basis_points: Decimal,
        venue_filter_evaluation_id: int | None = None,
    ) -> PaperOrderDetails:
        """Atomically persist fill accounting and its exact quote snapshot."""
        if (
            not quantity.is_finite()
            or not price.is_finite()
            or not fee.is_finite()
            or quantity <= _ZERO
            or price <= _ZERO
            or fee < _ZERO
        ):
            raise ValueError(
                "Fill quantity/price must be finite and positive and fee non-negative."
            )
        now = _aware_utc(filled_at, "filled_at")
        observed_at = _aware_utc(ticker.observed_at, "quote observed_at")
        reference_price = ticker.ask_price if order.side is OrderSide.BUY else ticker.bid_price
        if ticker.instrument != order.instrument:
            raise PaperPortfolioError("Fill quote instrument does not match the order.")
        if observed_at > now:
            raise PaperPortfolioError("Fill quote timestamp is outside order submission/fill time.")
        for name, value in (("last", ticker.last_price), ("reference", reference_price)):
            if value is None or not value.is_finite() or value <= _ZERO:
                raise PaperPortfolioError(f"Fill quote {name} price is invalid.")
        for name, value in (("bid", ticker.bid_price), ("ask", ticker.ask_price)):
            if value is not None and (not value.is_finite() or value <= _ZERO):
                raise PaperPortfolioError(f"Fill quote {name} price is invalid.")
        if (
            ticker.bid_price is not None
            and ticker.ask_price is not None
            and ticker.bid_price > ticker.ask_price
        ):
            raise PaperPortfolioError("Fill quote bid exceeds ask.")
        if (
            not fee_rate.is_finite()
            or fee_rate < _ZERO
            or fee_rate >= Decimal("0.10")
            or not slippage_basis_points.is_finite()
            or slippage_basis_points < _ZERO
            or slippage_basis_points >= _TEN_THOUSAND
        ):
            raise PaperPortfolioError("Fill fee/slippage assumptions are invalid.")
        expected_fee = quantity * price * fee_rate
        if fee != expected_fee:
            raise PaperPortfolioError("Fill fee does not match the supplied fee rate.")
        key = _instrument_key(order.instrument)

        with self._transaction() as connection:
            accounting = self._calculate_fill_accounting(
                connection,
                order,
                quantity,
                price,
                fee,
                key,
            )
            self._validate_persisted_fill_boundary(
                connection,
                order,
                accounting,
                price,
                fee_rate,
                observed_at,
                now,
                venue_filter_evaluation_id,
            )
            self._persist_fill_position_and_account(
                connection,
                order,
                accounting,
                quantity,
                mark_price,
                now,
            )
            self._persist_fill_order_and_ledger(
                connection,
                order,
                accounting,
                quantity,
                price,
                fee,
                now,
                ticker,
                fee_rate,
                slippage_basis_points,
                venue_filter_evaluation_id,
            )

        details = self.get_order_details(order.client_order_id)
        if details is None:
            raise PaperOrderNotFoundError("Paper order disappeared after a fill.")
        return details

    def available_cash(self, quote_asset: str) -> tuple[Decimal, Decimal, Decimal]:
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            row = self._connection.execute(
                "SELECT cash_balance, reserved_margin FROM paper_account WHERE quote_asset = ?",
                (quote_asset,),
            ).fetchone()
        if row is None:
            raise PaperPortfolioError("Paper account does not exist.")
        cash = Decimal(row["cash_balance"])
        reserved = Decimal(row["reserved_margin"])
        return cash, reserved, cash - reserved

    def get_order_rows_for_shutdown(self) -> tuple[str, ...]:
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            rows = self._connection.execute(
                """
                SELECT client_order_id FROM paper_orders
                WHERE status IN (?, ?, ?)
                """,
                _OPEN_STATUSES,
            ).fetchall()
        return tuple(str(row["client_order_id"]) for row in rows)


    def set_exit_plan(
        self,
        instrument: Instrument,
        quantity: Decimal,
        stop_loss_price: Decimal | None,
        take_profit_price: Decimal | None,
        now: datetime,
        *,
        trailing_activation_price: Decimal | None = None,
        trailing_distance_fraction: Decimal | None = None,
        horizon_exit_at: datetime | None = None,
    ) -> PaperExitPlan:
        key = _instrument_key(instrument)
        values = _instrument_values(instrument)
        with self._transaction() as connection:
            connection.execute(
                """
                INSERT INTO paper_exit_plans (
                    instrument_key, exchange_id, market_type, product_type, symbol,
                    base_asset, quote_asset, supports_long, supports_short, is_active,
                    min_quantity, min_notional, price_increment, quantity_increment,
                    quantity, stop_loss_price, take_profit_price,
                    trailing_activation_price, trailing_distance_fraction,
                    trailing_extreme_price, trailing_stop_price, horizon_exit_at,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(instrument_key) DO UPDATE SET
                    quantity = excluded.quantity,
                    stop_loss_price = excluded.stop_loss_price,
                    take_profit_price = excluded.take_profit_price,
                    trailing_activation_price = excluded.trailing_activation_price,
                    trailing_distance_fraction = excluded.trailing_distance_fraction,
                    trailing_extreme_price = COALESCE(
                        paper_exit_plans.trailing_extreme_price,
                        excluded.trailing_extreme_price
                    ),
                    trailing_stop_price = COALESCE(
                        paper_exit_plans.trailing_stop_price,
                        excluded.trailing_stop_price
                    ),
                    horizon_exit_at = COALESCE(
                        paper_exit_plans.horizon_exit_at,
                        excluded.horizon_exit_at
                    ),
                    updated_at = excluded.updated_at
                """,
                (
                    key,
                    *values,
                    str(quantity),
                    str(stop_loss_price) if stop_loss_price is not None else None,
                    str(take_profit_price) if take_profit_price is not None else None,
                    (
                        str(trailing_activation_price)
                        if trailing_activation_price is not None else None
                    ),
                    (
                        str(trailing_distance_fraction)
                        if trailing_distance_fraction is not None else None
                    ),
                    None,
                    None,
                    _timestamp(horizon_exit_at) if horizon_exit_at is not None else None,
                    _timestamp(now),
                    _timestamp(now),
                ),
            )
            row = connection.execute(
                "SELECT * FROM paper_exit_plans WHERE instrument_key = ?",
                (key,),
            ).fetchone()
        if row is None:
            raise PaperPortfolioError("Could not persist the protective exit plan.")
        return self._row_to_exit_plan(row)

    @staticmethod
    def _row_to_exit_plan(row: sqlite3.Row) -> PaperExitPlan:
        return PaperExitPlan(
            instrument=_instrument_from_row(row),
            quantity=Decimal(row["quantity"]),
            stop_loss_price=(
                Decimal(row["stop_loss_price"])
                if row["stop_loss_price"] is not None
                else None
            ),
            take_profit_price=(
                Decimal(row["take_profit_price"])
                if row["take_profit_price"] is not None
                else None
            ),
            trailing_activation_price=(
                Decimal(row["trailing_activation_price"])
                if row["trailing_activation_price"] is not None else None
            ),
            trailing_distance_fraction=(
                Decimal(row["trailing_distance_fraction"])
                if row["trailing_distance_fraction"] is not None else None
            ),
            trailing_extreme_price=(
                Decimal(row["trailing_extreme_price"])
                if row["trailing_extreme_price"] is not None else None
            ),
            trailing_stop_price=(
                Decimal(row["trailing_stop_price"])
                if row["trailing_stop_price"] is not None else None
            ),
            horizon_exit_at=_parse_timestamp(row["horizon_exit_at"]),
            deferred_reason=(
                str(row["deferred_reason"])
                if row["deferred_reason"] is not None else None
            ),
            deferred_trigger=(
                str(row["deferred_trigger"])
                if row["deferred_trigger"] is not None else None
            ),
            deferred_side=(
                OrderSide(str(row["deferred_side"]))
                if row["deferred_side"] is not None else None
            ),
            deferred_price_basis=(
                str(row["deferred_price_basis"])
                if row["deferred_price_basis"] is not None else None
            ),
            deferred_executable_price=(
                Decimal(row["deferred_executable_price"])
                if row["deferred_executable_price"] is not None else None
            ),
            deferred_min_notional=(
                Decimal(row["deferred_min_notional"])
                if row["deferred_min_notional"] is not None else None
            ),
            deferred_checked_at=_parse_timestamp(row["deferred_checked_at"]),
            consecutive_quote_unavailable_count=int(
                row["consecutive_quote_unavailable_count"]
            ),
            created_at=_parse_timestamp(str(row["created_at"])) or datetime.now(UTC),
            updated_at=_parse_timestamp(str(row["updated_at"])) or datetime.now(UTC),
        )

    def tighten_horizon_exit_at(
        self,
        instrument: Instrument,
        horizon_exit_at: datetime,
        now: datetime,
    ) -> None:
        """Set a missing horizon expiry or move it earlier; never extend a plan."""
        normalised_expiry = _aware_utc(horizon_exit_at, "horizon_exit_at")
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT horizon_exit_at FROM paper_exit_plans WHERE instrument_key = ?",
                (_instrument_key(instrument),),
            ).fetchone()
            if row is None:
                return
            current_expiry = _parse_timestamp(row["horizon_exit_at"])
            if current_expiry is None or normalised_expiry < current_expiry:
                connection.execute(
                    """
                    UPDATE paper_exit_plans
                    SET horizon_exit_at = ?, updated_at = ?
                    WHERE instrument_key = ?
                    """,
                    (
                        _timestamp(normalised_expiry),
                        _timestamp(now),
                        _instrument_key(instrument),
                    ),
                )

    def get_exit_plan(self, instrument: Instrument) -> PaperExitPlan | None:
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            row = self._connection.execute(
                "SELECT * FROM paper_exit_plans WHERE instrument_key = ?",
                (_instrument_key(instrument),),
            ).fetchone()
        return self._row_to_exit_plan(row) if row is not None else None

    def list_exit_plans(self) -> tuple[PaperExitPlan, ...]:
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            rows = self._connection.execute(
                "SELECT * FROM paper_exit_plans ORDER BY instrument_key"
            ).fetchall()
        return tuple(self._row_to_exit_plan(row) for row in rows)

    def record_protective_quote_unavailable(
        self,
        instrument: Instrument,
        now: datetime,
    ) -> int | None:
        """Atomically increment one plan's consecutive unavailable-quote count."""
        checked_at = _aware_utc(now, "protective quote check time")
        with self._transaction() as connection:
            cursor = connection.execute(
                """
                UPDATE paper_exit_plans
                SET consecutive_quote_unavailable_count =
                        consecutive_quote_unavailable_count + 1,
                    updated_at = ?
                WHERE instrument_key = ?
                """,
                (_timestamp(checked_at), _instrument_key(instrument)),
            )
            if cursor.rowcount != 1:
                return None
            row = connection.execute(
                """
                SELECT consecutive_quote_unavailable_count
                FROM paper_exit_plans WHERE instrument_key = ?
                """,
                (_instrument_key(instrument),),
            ).fetchone()
        if row is None:
            return None
        return int(row["consecutive_quote_unavailable_count"])

    def reset_protective_quote_unavailable(
        self,
        instrument: Instrument,
        now: datetime,
    ) -> None:
        """Reset the per-plan failure streak after a fresh, valid quote."""
        checked_at = _aware_utc(now, "protective quote recovery time")
        with self._transaction() as connection:
            connection.execute(
                """
                UPDATE paper_exit_plans
                SET consecutive_quote_unavailable_count = 0, updated_at = ?
                WHERE instrument_key = ?
                  AND consecutive_quote_unavailable_count <> 0
                """,
                (_timestamp(checked_at), _instrument_key(instrument)),
            )

    def protective_monitor_entries_halted(self, threshold: int) -> bool:
        """Return whether any plan has reached the new-entry safety threshold."""
        if not isinstance(threshold, int) or isinstance(threshold, bool) or threshold < 1:
            raise ValueError("Protective monitor halt threshold must be a positive integer.")
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            row = self._connection.execute(
                """
                SELECT 1 FROM paper_exit_plans
                WHERE consecutive_quote_unavailable_count >= ?
                LIMIT 1
                """,
                (threshold,),
            ).fetchone()
        return row is not None

    def defer_exit_plan(
        self,
        instrument: Instrument,
        *,
        reason: str,
        trigger: str,
        side: OrderSide,
        price_basis: str,
        executable_price: Decimal | None,
        minimum_notional: Decimal | None,
        checked_at: datetime,
    ) -> None:
        """Persist a latched protective trigger while its exit cannot be placed."""
        if not reason.strip() or not trigger.strip() or not price_basis.strip():
            raise ValueError("Deferred protective-exit metadata must be non-empty.")
        if executable_price is not None and (
            not executable_price.is_finite() or executable_price <= _ZERO
        ):
            raise ValueError("Deferred executable price must be positive and finite.")
        if minimum_notional is not None and (
            not minimum_notional.is_finite() or minimum_notional <= _ZERO
        ):
            raise ValueError("Deferred minimum notional must be positive and finite.")
        now = _aware_utc(checked_at, "deferred exit check time")
        with self._transaction() as connection:
            cursor = connection.execute(
                """
                UPDATE paper_exit_plans
                SET deferred_reason = ?, deferred_trigger = ?, deferred_side = ?,
                    deferred_price_basis = ?, deferred_executable_price = ?,
                    deferred_min_notional = ?, deferred_checked_at = ?, updated_at = ?
                WHERE instrument_key = ?
                """,
                (
                    reason,
                    trigger,
                    side.value,
                    price_basis,
                    str(executable_price) if executable_price is not None else None,
                    str(minimum_notional) if minimum_notional is not None else None,
                    _timestamp(now),
                    _timestamp(now),
                    _instrument_key(instrument),
                ),
            )
            if cursor.rowcount != 1:
                raise PaperPortfolioError("Cannot defer a missing protective exit plan.")

    def clear_deferred_exit_plan(
        self,
        instrument: Instrument,
        now: datetime,
    ) -> None:
        """Clear a deferred trigger when its exit becomes executable again."""
        with self._transaction() as connection:
            connection.execute(
                """
                UPDATE paper_exit_plans
                SET deferred_reason = NULL, deferred_trigger = NULL,
                    deferred_side = NULL, deferred_price_basis = NULL,
                    deferred_executable_price = NULL, deferred_min_notional = NULL,
                    deferred_checked_at = NULL, updated_at = ?
                WHERE instrument_key = ?
                """,
                (_timestamp(now), _instrument_key(instrument)),
            )

    def update_exit_plan_quantity(
        self,
        instrument: Instrument,
        quantity: Decimal,
        now: datetime,
    ) -> None:
        with self._transaction() as connection:
            if quantity <= _ZERO:
                connection.execute(
                    "DELETE FROM paper_exit_plans WHERE instrument_key = ?",
                    (_instrument_key(instrument),),
                )
            else:
                connection.execute(
                    """
                    UPDATE paper_exit_plans
                    SET quantity = ?, updated_at = ?
                    WHERE instrument_key = ?
                    """,
                    (str(quantity), _timestamp(now), _instrument_key(instrument)),
                )

    def update_trailing_state(
        self,
        instrument: Instrument,
        extreme_price: Decimal,
        stop_price: Decimal,
        now: datetime,
    ) -> None:
        """Persist a trailing watermark and prevent the stop from widening."""
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT trailing_stop_price FROM paper_exit_plans WHERE instrument_key = ?",
                (_instrument_key(instrument),),
            ).fetchone()
            position = connection.execute(
                "SELECT quantity FROM paper_positions WHERE instrument_key = ?",
                (_instrument_key(instrument),),
            ).fetchone()
            if row is None or position is None:
                raise PaperPortfolioError("Cannot update a missing trailing position or plan.")
            is_long = Decimal(position["quantity"]) > _ZERO
            previous_stop = (
                Decimal(row["trailing_stop_price"])
                if row["trailing_stop_price"] is not None else None
            )
            if previous_stop is not None:
                stop_price = (
                    max(previous_stop, stop_price)
                    if is_long
                    else min(previous_stop, stop_price)
                )
            connection.execute(
                """
                UPDATE paper_exit_plans
                SET trailing_extreme_price = ?, trailing_stop_price = ?, updated_at = ?
                WHERE instrument_key = ?
                """,
                (
                    str(extreme_price),
                    str(stop_price),
                    _timestamp(now),
                    _instrument_key(instrument),
                ),
            )

    def delete_exit_plan(self, instrument: Instrument) -> None:
        with self._transaction() as connection:
            connection.execute(
                "DELETE FROM paper_exit_plans WHERE instrument_key = ?",
                (_instrument_key(instrument),),
            )


    @staticmethod
    def _audit_order_fill_consistency(
        order_rows: Sequence[sqlite3.Row],
        fill_rows: Sequence[sqlite3.Row],
        issues: list[str],
    ) -> tuple[dict[str, Decimal], dict[str, Decimal]]:
        """Audit persisted order totals against their fills and return fill-derived PnL."""
        fills_by_order: dict[str, list[sqlite3.Row]] = {}
        for fill in fill_rows:
            fills_by_order.setdefault(str(fill["client_order_id"]), []).append(fill)

        order_ids = {str(row["client_order_id"]) for row in order_rows}
        order_by_id = {str(row["client_order_id"]): row for row in order_rows}
        daily_pnl_from_fills: dict[str, Decimal] = {}
        realised_pnl_from_fills: dict[str, Decimal] = {}
        for fill in fill_rows:
            order_id = str(fill["client_order_id"])
            if order_id not in order_ids:
                issues.append(f"fill_without_order:{order_id}")
                continue
            order = order_by_id[order_id]
            fee_currency = str(fill["fee_currency"] or "").strip().upper()
            order_quote_asset = str(order["quote_asset"]).strip().upper()
            if fee_currency != order_quote_asset:
                issues.append(f"fill_fee_currency_not_quote_asset:{fill['fill_id']}")
            if str(fill["side"]) != str(order["side"]):
                issues.append(f"fill_side_order_side_mismatch:{fill['fill_id']}")
            filled_at = _parse_timestamp(str(fill["filled_at"]))
            day = (filled_at or datetime.now(UTC)).date().isoformat()
            daily_delta = (
                Decimal(fill["realised_pnl"])
                if bool(order["reduce_only"])
                else -Decimal(fill["fee_amount"])
            )
            daily_pnl_from_fills[day] = (
                daily_pnl_from_fills.get(day, _ZERO) + daily_delta
            )
            instrument_key = str(fill["instrument_key"])
            realised_pnl_from_fills[instrument_key] = (
                realised_pnl_from_fills.get(instrument_key, _ZERO)
                + Decimal(fill["realised_pnl"])
            )

        for order in order_rows:
            client_order_id = str(order["client_order_id"])
            requested = Decimal(order["quantity"])
            stored_filled = Decimal(order["filled_quantity"])
            stored_fee = Decimal(order["fee_amount"])
            fills = fills_by_order.get(client_order_id, [])
            fill_quantity = sum(
                (Decimal(row["quantity"]) for row in fills),
                start=_ZERO,
            )
            fill_fees = sum(
                (Decimal(row["fee_amount"]) for row in fills),
                start=_ZERO,
            )
            if requested <= _ZERO:
                issues.append(f"invalid_requested_quantity:{client_order_id}")
            if stored_filled < _ZERO or stored_filled > requested:
                issues.append(f"filled_quantity_out_of_bounds:{client_order_id}")
            if fill_quantity != stored_filled:
                issues.append(f"fill_quantity_mismatch:{client_order_id}")
            if fill_fees != stored_fee:
                issues.append(f"fill_fee_mismatch:{client_order_id}")
            status = OrderStatus(str(order["status"]))
            if status is OrderStatus.FILLED and stored_filled != requested:
                issues.append(f"filled_status_quantity_mismatch:{client_order_id}")
            if status is OrderStatus.PARTIALLY_FILLED and not (
                _ZERO < stored_filled < requested
            ):
                issues.append(f"partial_status_quantity_mismatch:{client_order_id}")
            if stored_filled == _ZERO:
                if order["average_fill_price"] is not None:
                    issues.append(f"unfilled_order_has_average_price:{client_order_id}")
            elif order["average_fill_price"] is None:
                issues.append(f"filled_order_missing_average_price:{client_order_id}")
            else:
                expected_average = sum(
                    (
                        Decimal(row["price"]) * Decimal(row["quantity"])
                        for row in fills
                    ),
                    start=_ZERO,
                ) / stored_filled
                stored_average = Decimal(order["average_fill_price"])
                if stored_average != expected_average:
                    issues.append(f"average_fill_price_mismatch:{client_order_id}")

        return daily_pnl_from_fills, realised_pnl_from_fills

    @staticmethod
    def _audit_fill_quote_provenance(
        order_rows: Sequence[sqlite3.Row],
        fill_rows: Sequence[sqlite3.Row],
        issues: list[str],
    ) -> None:
        """Validate new quote snapshots while allowing wholly unknown legacy rows."""
        orders = {str(row["client_order_id"]): row for row in order_rows}
        fields = (
            "quote_observed_at",
            "quote_bid_price",
            "quote_ask_price",
            "quote_last_price",
            "reference_price",
            "fee_rate",
            "slippage_basis_points",
        )
        for fill in fill_rows:
            fid = str(fill["fill_id"])
            order = orders.get(str(fill["client_order_id"]))
            if order is None:
                continue
            capped_buy = (
                order["maximum_entry_unit_cost"] is not None
                and str(order["side"]) == OrderSide.BUY.value
                and not bool(order["reduce_only"])
            )
            if all(fill[name] is None for name in fields):
                if capped_buy:
                    issues.append(
                        f"fill_quote_provenance_missing_for_capped_order:{fid}"
                    )
                continue
            required = (
                "quote_observed_at",
                "quote_last_price",
                "reference_price",
                "fee_rate",
                "slippage_basis_points",
            )
            if any(fill[name] is None for name in required):
                issues.append(f"fill_quote_provenance_incomplete:{fid}")
                continue
            try:
                observed = _parse_timestamp(str(fill["quote_observed_at"]))
                submitted = _parse_timestamp(str(order["created_at"]))
                filled = _parse_timestamp(str(fill["filled_at"]))
                last = Decimal(fill["quote_last_price"])
                reference = Decimal(fill["reference_price"])
                fee_rate = Decimal(fill["fee_rate"])
                slippage = Decimal(fill["slippage_basis_points"])
                bid = (
                    Decimal(fill["quote_bid_price"])
                    if fill["quote_bid_price"] is not None else None
                )
                ask = (
                    Decimal(fill["quote_ask_price"])
                    if fill["quote_ask_price"] is not None else None
                )
                side = OrderSide(str(fill["side"]))
                order_type = OrderType(str(order["order_type"]))
                expected = ask if side is OrderSide.BUY else bid
                fill_quantity = Decimal(fill["quantity"])
                fill_price = Decimal(fill["price"])
                fill_fee = Decimal(fill["fee_amount"])
                expected_fee = fill_quantity * fill_price * fee_rate
                limit_price = (
                    Decimal(order["limit_price"])
                    if order["limit_price"] is not None else None
                )
                price_increment = (
                    Decimal(order["price_increment"])
                    if order["price_increment"] is not None else None
                )
                expected_execution_price: Decimal | None = None
                if expected is not None:
                    slippage_fraction = slippage / _TEN_THOUSAND
                    if side is OrderSide.BUY:
                        expected_execution_price = expected * (_ONE + slippage_fraction)
                        if order_type is OrderType.LIMIT:
                            if limit_price is None or expected > limit_price:
                                expected_execution_price = None
                            elif expected_execution_price is not None:
                                expected_execution_price = min(
                                    expected_execution_price, limit_price
                                )
                        if expected_execution_price is not None and price_increment is not None:
                            expected_execution_price = _round_up_to_increment(
                                expected_execution_price, price_increment
                            )
                        if (
                            order_type is OrderType.LIMIT
                            and limit_price is not None
                            and expected_execution_price is not None
                            and expected_execution_price > limit_price
                        ):
                            expected_execution_price = None
                    else:
                        expected_execution_price = expected * (_ONE - slippage_fraction)
                        if order_type is OrderType.LIMIT:
                            if limit_price is None or expected < limit_price:
                                expected_execution_price = None
                            elif expected_execution_price is not None:
                                expected_execution_price = max(
                                    expected_execution_price, limit_price
                                )
                        if expected_execution_price is not None and price_increment is not None:
                            expected_execution_price = _round_down_to_increment(
                                expected_execution_price, price_increment
                            )
                        if (
                            order_type is OrderType.LIMIT
                            and limit_price is not None
                            and expected_execution_price is not None
                            and expected_execution_price < limit_price
                        ):
                            expected_execution_price = None
                valid = (
                    observed is not None
                    and submitted is not None
                    and filled is not None
                    and submitted <= observed <= filled
                    and last.is_finite()
                    and last > _ZERO
                    and reference.is_finite()
                    and reference > _ZERO
                    and (bid is None or (bid.is_finite() and bid > _ZERO))
                    and (ask is None or (ask.is_finite() and ask > _ZERO))
                    and (bid is None or ask is None or bid <= ask)
                    and fee_rate.is_finite()
                    and _ZERO <= fee_rate < Decimal("0.10")
                    and slippage.is_finite()
                    and _ZERO <= slippage < _TEN_THOUSAND
                    and expected is not None
                    and reference == expected
                    and expected_execution_price is not None
                    and fill_price == expected_execution_price
                    and fill_quantity.is_finite()
                    and fill_quantity > _ZERO
                    and fill_price.is_finite()
                    and fill_price > _ZERO
                    and fill_fee.is_finite()
                    and fill_fee == expected_fee
                )
                if not valid:
                    issues.append(f"fill_quote_provenance_invalid:{fid}")
                    continue
                cap_value = order["maximum_entry_unit_cost"]
                if cap_value is not None:
                    cap = Decimal(str(cap_value))
                    order_side = OrderSide(str(order["side"]))
                    if not cap.is_finite() or cap <= _ZERO:
                        issues.append(
                            f"maximum_entry_unit_cost_invalid:{order['client_order_id']}"
                        )
                    elif order_side is not OrderSide.BUY or bool(order["reduce_only"]):
                        issues.append(
                            f"maximum_entry_unit_cost_order_invalid:{order['client_order_id']}"
                        )
                    elif fill_price * (_ONE + fee_rate) > cap:
                        issues.append(f"maximum_entry_unit_cost_exceeded:{fid}")
            except (InvalidOperation, TypeError, ValueError):
                issues.append(f"fill_quote_provenance_invalid:{fid}")

    @staticmethod
    def _audit_venue_filter_snapshots(
        snapshot_rows: Sequence[sqlite3.Row],
        issues: list[str],
    ) -> dict[int, sqlite3.Row]:
        snapshots = {int(row["snapshot_id"]): row for row in snapshot_rows}
        for snapshot in snapshot_rows:
            snapshot_id = int(snapshot["snapshot_id"])
            try:
                raw_filters = str(snapshot["raw_filters_json"])
                expected_hash = hashlib.sha256(raw_filters.encode("utf-8")).hexdigest()
                observed = _parse_timestamp(str(snapshot["observed_at"]))
                instrument_key = "\x1f".join(
                    (
                        str(snapshot["exchange_id"]),
                        str(snapshot["market_type"]),
                        str(snapshot["product_type"]),
                        str(snapshot["symbol"]),
                    )
                )
                raw_rows = json.loads(raw_filters)
                raw_types = (
                    tuple(
                        str(item["filterType"])
                        for item in raw_rows
                        if isinstance(item, dict)
                        and isinstance(item.get("filterType"), str)
                        and item["filterType"]
                    )
                    if isinstance(raw_rows, list) else ()
                )
                expected_types = tuple(sorted(set(raw_types)))
                known_filter_types = {
                    "PRICE_FILTER",
                    "LOT_SIZE",
                    "MARKET_LOT_SIZE",
                    "MIN_NOTIONAL",
                    "NOTIONAL",
                    "PERCENT_PRICE",
                    "PERCENT_PRICE_BY_SIDE",
                    "MAX_NUM_ORDERS",
                    "EXCHANGE_MAX_NUM_ORDERS",
                    "MAX_POSITION",
                    "ICEBERG_PARTS",
                    "MAX_NUM_ALGO_ORDERS",
                    "MAX_NUM_ICEBERG_ORDERS",
                    "TRAILING_DELTA",
                }
                expected_unknown_types = tuple(
                    sorted(set(expected_types) - known_filter_types)
                )
                expected_duplicates = tuple(
                    sorted(
                        filter_type for filter_type in set(raw_types)
                        if raw_types.count(filter_type) > 1
                    )
                )
                filter_types = tuple(json.loads(str(snapshot["filter_types_json"])))
                unknown_types = tuple(
                    json.loads(str(snapshot["unknown_filter_types_json"]))
                )
                duplicate_types = tuple(
                    json.loads(str(snapshot["duplicate_filter_types_json"]))
                )
                completeness_reasons = tuple(
                    json.loads(str(snapshot["completeness_reasons_json"]))
                )
                valid = (
                    expected_hash == str(snapshot["snapshot_hash"])
                    and observed is not None
                    and instrument_key == str(snapshot["instrument_key"])
                    and bool(str(snapshot["source"]))
                    and bool(str(snapshot["parser_schema_version"]))
                    and str(snapshot["venue_symbol"])
                    == f"{snapshot['base_asset']}{snapshot['quote_asset']}"
                    and filter_types == expected_types
                    and duplicate_types == expected_duplicates
                    and unknown_types == expected_unknown_types
                    and len(filter_types) == len(set(filter_types))
                    and all(isinstance(item, str) and item for item in filter_types)
                    and all(isinstance(item, str) and item for item in unknown_types)
                    and all(isinstance(item, str) and item for item in duplicate_types)
                    and all(isinstance(item, str) and item for item in completeness_reasons)
                )
                if str(snapshot["completeness_state"]) == "complete" and (
                    unknown_types or duplicate_types or completeness_reasons
                ):
                    valid = False
                if str(snapshot["completeness_state"]) not in {"complete", "unknown"}:
                    valid = False
                if not valid:
                    issues.append(f"venue_filter_snapshot_invalid:{snapshot_id}")
            except (InvalidOperation, TypeError, ValueError, json.JSONDecodeError):
                issues.append(f"venue_filter_snapshot_invalid:{snapshot_id}")
        return snapshots

    @staticmethod
    def _validate_venue_filter_reference(
        raw_value: object,
        evaluation_at: datetime,
    ) -> bool:
        if raw_value is None:
            return True
        try:
            payload = json.loads(str(raw_value))
            price = Decimal(str(payload["price"]))
            observed = _parse_timestamp(str(payload["observed_at"]))
            source_as_of = (
                _parse_timestamp(str(payload["source_as_of"]))
                if payload.get("source_as_of") is not None else None
            )
            basis = payload.get("basis")
            minutes = payload.get("avg_price_minutes")
            return (
                price.is_finite()
                and price > _ZERO
                and basis in {"symbol_reference", "last_trade", "vwap"}
                and isinstance(payload.get("source"), str)
                and bool(payload["source"])
                and (
                    minutes is None
                    or (
                        isinstance(minutes, int)
                        and not isinstance(minutes, bool)
                        and minutes >= 0
                    )
                )
                and observed is not None
                and observed <= evaluation_at
                and source_as_of is not None
                and source_as_of <= observed
                and (basis != "symbol_reference" or minutes is None)
                and (basis != "vwap" or minutes == 5)
                and (basis != "last_trade" or minutes == 0)
            )
        except (KeyError, InvalidOperation, TypeError, ValueError, json.JSONDecodeError):
            return False

    @staticmethod
    def _audit_venue_filter_evaluations(
        snapshot_by_id: dict[int, sqlite3.Row],
        evaluation_rows: Sequence[sqlite3.Row],
        orders: dict[str, sqlite3.Row],
        issues: list[str],
    ) -> dict[int, sqlite3.Row]:
        evaluations = {
            int(row["evaluation_id"]): row for row in evaluation_rows
        }
        for evaluation in evaluation_rows:
            evaluation_id = int(evaluation["evaluation_id"])
            order_id = str(evaluation["client_order_id"])
            order = orders.get(order_id)
            evaluated_at = _parse_timestamp(str(evaluation["evaluated_at"]))
            snapshot_value = evaluation["snapshot_id"]
            snapshot = (
                snapshot_by_id.get(int(snapshot_value))
                if snapshot_value is not None else None
            )
            fidelity = str(evaluation["fidelity_state"])
            result = str(evaluation["symbol_filter_result"])
            reasons: list[str] = []
            if order is None:
                reasons.append("order_missing")
            if evaluated_at is None:
                reasons.append("evaluation_timestamp_invalid")
            elif order is not None:
                submitted = _parse_timestamp(str(order["created_at"]))
                if submitted is None or evaluated_at < submitted:
                    reasons.append("evaluation_precedes_order_submission")
            if snapshot_value is not None and snapshot is None:
                reasons.append("snapshot_missing")
            if snapshot is not None and order is not None:
                snapshot_key = "\x1f".join(
                    (
                        str(snapshot["exchange_id"]),
                        str(snapshot["market_type"]),
                        str(snapshot["product_type"]),
                        str(snapshot["symbol"]),
                    )
                )
                if snapshot_key != str(order["instrument_key"]):
                    reasons.append("snapshot_order_identity_mismatch")
                snapshot_at = _parse_timestamp(str(snapshot["observed_at"]))
                if (
                    evaluated_at is None
                    or snapshot_at is None
                    or snapshot_at > evaluated_at
                ):
                    reasons.append("snapshot_after_evaluation")
            if fidelity not in {"complete", "unknown"}:
                reasons.append("fidelity_state_invalid")
            if result not in {"pass", "fail", "unknown"}:
                reasons.append("symbol_filter_result_invalid")
            if fidelity == "unknown" and result != "unknown":
                reasons.append("unknown_fidelity_claims_result")
            if fidelity == "complete" and (
                result not in {"pass", "fail"}
                or snapshot is None
                or str(snapshot["completeness_state"]) != "complete"
            ):
                reasons.append("complete_fidelity_missing_complete_snapshot")
            mode = str(evaluation["paper_constraint_mode"])
            if mode not in {"generic_minimum_only", "venue_filter_fidelity_required"}:
                reasons.append("paper_constraint_mode_invalid")
            elif (
                mode == "venue_filter_fidelity_required"
                and (fidelity != "complete" or result != "pass")
                and order is not None
                and str(order["status"]) not in {
                    OrderStatus.REJECTED.value,
                    OrderStatus.CANCELLED.value,
                }
            ):
                reasons.append("required_venue_filter_gate_not_applied")
            if evaluated_at is not None:
                if not SQLitePaperTradingStore._validate_venue_filter_reference(
                    evaluation["percent_price_reference_json"], evaluated_at
                ):
                    reasons.append("percent_reference_invalid")
                if not SQLitePaperTradingStore._validate_venue_filter_reference(
                    evaluation["market_notional_reference_json"], evaluated_at
                ):
                    reasons.append("market_notional_reference_invalid")
            elif (
                evaluation["percent_price_reference_json"] is not None
                or evaluation["market_notional_reference_json"] is not None
            ):
                reasons.append("reference_without_valid_evaluation_time")
            if reasons:
                issues.append(
                    f"venue_filter_evaluation_invalid:{evaluation_id}:{','.join(reasons)}"
                )
        return evaluations

    @staticmethod
    def _audit_fill_venue_filter_links(
        evaluations: dict[int, sqlite3.Row],
        fill_rows: Sequence[sqlite3.Row],
        issues: list[str],
    ) -> None:
        for fill in fill_rows:
            evaluation_value = fill["venue_filter_evaluation_id"]
            if evaluation_value is None:
                continue
            evaluation_id = int(evaluation_value)
            evaluation = evaluations.get(evaluation_id)
            fill_id = int(fill["fill_id"])
            if evaluation is None:
                issues.append(f"fill_venue_filter_evaluation_missing:{fill_id}")
                continue
            if str(evaluation["client_order_id"]) != str(fill["client_order_id"]):
                issues.append(f"fill_venue_filter_evaluation_order_mismatch:{fill_id}")
                continue
            evaluated_at = _parse_timestamp(str(evaluation["evaluated_at"]))
            filled_at = _parse_timestamp(str(fill["filled_at"]))
            quote_at = (
                _parse_timestamp(str(fill["quote_observed_at"]))
                if fill["quote_observed_at"] is not None else None
            )
            if (
                evaluated_at is None
                or filled_at is None
                or evaluated_at > filled_at
                or (quote_at is not None and evaluated_at < quote_at)
            ):
                issues.append(f"fill_venue_filter_evaluation_time_mismatch:{fill_id}")
            if (
                str(evaluation["paper_constraint_mode"]) == "venue_filter_fidelity_required"
                and (
                    str(evaluation["fidelity_state"]) != "complete"
                    or str(evaluation["symbol_filter_result"]) != "pass"
                )
            ):
                issues.append(f"fill_venue_filter_gate_bypassed:{fill_id}")

    @staticmethod
    def _audit_venue_filter_evidence(
        snapshot_rows: Sequence[sqlite3.Row],
        evaluation_rows: Sequence[sqlite3.Row],
        order_rows: Sequence[sqlite3.Row],
        fill_rows: Sequence[sqlite3.Row],
        issues: list[str],
    ) -> None:
        """Validate immutable venue snapshots and their evaluation/fill links."""
        orders = {str(row["client_order_id"]): row for row in order_rows}
        snapshot_by_id = SQLitePaperTradingStore._audit_venue_filter_snapshots(
            snapshot_rows,
            issues,
        )
        evaluations = SQLitePaperTradingStore._audit_venue_filter_evaluations(
            snapshot_by_id,
            evaluation_rows,
            orders,
            issues,
        )
        SQLitePaperTradingStore._audit_fill_venue_filter_links(
            evaluations,
            fill_rows,
            issues,
        )

    @staticmethod
    def _protective_exit_obligation_issue(
        order: OrderRequest,
        filled_quantity: Decimal,
        plan_row: sqlite3.Row | None,
        position_row: sqlite3.Row | None,
    ) -> str | None:
        """Require a trusted residual SELL to exactly match live protected LONG inventory."""
        if not (
            order.side is OrderSide.SELL
            and order.order_type is OrderType.MARKET
            and order.reduce_only
            and order.instrument.product_type.strip().lower() == "spot"
            and order.instrument.supports_long
        ):
            return "order_shape_invalid"
        if (
            not order.quantity.is_finite()
            or order.quantity <= _ZERO
            or not filled_quantity.is_finite()
            or filled_quantity < _ZERO
            or filled_quantity >= order.quantity
        ):
            return "remaining_quantity_invalid"
        remaining_quantity = order.quantity - filled_quantity
        if plan_row is None:
            return "exit_plan_missing"
        try:
            plan_instrument = _instrument_from_row(plan_row)
        except (InvalidOperation, TypeError, ValueError):
            return "exit_plan_instrument_invalid"
        if _instrument_key(plan_instrument) != _instrument_key(order.instrument):
            return "exit_plan_instrument_mismatch"
        if all(
            plan_row[name] is None
            for name in (
                "stop_loss_price",
                "take_profit_price",
                "trailing_activation_price",
                "trailing_stop_price",
                "horizon_exit_at",
            )
        ):
            return "exit_plan_without_exit_instruction"
        if position_row is None:
            return "position_missing"
        try:
            position_instrument = _instrument_from_row(position_row)
        except (InvalidOperation, TypeError, ValueError):
            return "position_instrument_invalid"
        if _instrument_key(position_instrument) != _instrument_key(order.instrument):
            return "position_instrument_mismatch"
        try:
            position_quantity = Decimal(position_row["quantity"])
        except (InvalidOperation, TypeError, ValueError):
            return "position_quantity_invalid"
        if not position_quantity.is_finite() or position_quantity <= _ZERO:
            return "position_not_positive"
        try:
            plan_quantity = Decimal(plan_row["quantity"])
        except (InvalidOperation, TypeError, ValueError):
            return "exit_plan_quantity_invalid"
        if not plan_quantity.is_finite() or plan_quantity <= _ZERO:
            return "exit_plan_quantity_invalid"
        if plan_quantity > position_quantity:
            return "exit_plan_exceeds_position"
        if remaining_quantity > position_quantity:
            return "remaining_quantity_exceeds_position"
        if plan_quantity != remaining_quantity:
            return "plan_remaining_quantity_mismatch"
        return None

    def protective_exit_obligation_issue(
        self,
        details: PaperOrderDetails,
    ) -> str | None:
        """Return why a persisted trusted exit is no longer backed by its plan."""
        if not details.is_protective_exit:
            return None
        instrument = details.request.instrument
        key = _instrument_key(instrument)
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            plan_row = self._connection.execute(
                "SELECT * FROM paper_exit_plans WHERE instrument_key = ?",
                (key,),
            ).fetchone()
            position_row = self._connection.execute(
                "SELECT * FROM paper_positions WHERE instrument_key = ?",
                (key,),
            ).fetchone()
        return self._protective_exit_obligation_issue(
            details.request,
            details.result.filled_quantity,
            plan_row,
            position_row,
        )

    @staticmethod
    def _audit_trusted_protective_orders(
        order_rows: Sequence[sqlite3.Row],
        plan_rows: Sequence[sqlite3.Row],
        position_by_key: dict[str, sqlite3.Row],
        issues: list[str],
    ) -> None:
        """Require every open trusted protective order to retain its exact plan tranche."""
        plans_by_key = {
            str(row["instrument_key"]): row
            for row in plan_rows
        }
        for order_row in order_rows:
            if (
                not bool(order_row["is_protective_exit"])
                or str(order_row["status"]) not in _OPEN_STATUSES
            ):
                continue
            order = SQLitePaperTradingStore._row_to_request(order_row)
            key = str(order_row["instrument_key"])
            issue = SQLitePaperTradingStore._protective_exit_obligation_issue(
                order,
                Decimal(order_row["filled_quantity"]),
                plans_by_key.get(key),
                position_by_key.get(key),
            )
            if issue is not None:
                issues.append(
                    "protective_exit_order_obligation_invalid:"
                    f"{order.client_order_id}:{issue}"
                )

    @staticmethod
    def _audit_protective_plan_consistency(
        plan_rows: Sequence[sqlite3.Row],
        position_by_key: dict[str, sqlite3.Row],
        issues: list[str],
    ) -> None:
        for plan in plan_rows:
            key = str(plan["instrument_key"])
            quantity = Decimal(plan["quantity"])
            position = position_by_key.get(key)
            if quantity <= _ZERO:
                issues.append(f"invalid_protective_plan_quantity:{key}")
            elif position is None or quantity > abs(Decimal(position["quantity"])):
                issues.append(f"protective_plan_exceeds_position:{key}")

            deferred_reason = plan["deferred_reason"]
            deferred_metadata = (
                plan["deferred_trigger"],
                plan["deferred_side"],
                plan["deferred_price_basis"],
                plan["deferred_checked_at"],
            )
            if deferred_reason is None:
                if any(value is not None for value in deferred_metadata) or any(
                    plan[name] is not None
                    for name in ("deferred_executable_price", "deferred_min_notional")
                ):
                    issues.append(f"protective_plan_deferred_metadata_without_reason:{key}")
                continue
            if (
                position is None
                or Decimal(position["quantity"]) == _ZERO
                or any(value is None for value in deferred_metadata)
            ):
                issues.append(f"protective_plan_deferred_metadata_incomplete:{key}")
                continue
            expected_side = (
                OrderSide.SELL.value
                if Decimal(position["quantity"]) > _ZERO
                else OrderSide.BUY.value
            )
            if str(plan["deferred_side"]) != expected_side:
                issues.append(f"protective_plan_deferred_side_mismatch:{key}")
            if str(plan["deferred_trigger"]) not in {
                "stop-loss", "trailing-stop", "take-profit", "horizon-expiry"
            }:
                issues.append(f"protective_plan_deferred_trigger_invalid:{key}")
            if str(plan["deferred_price_basis"]) not in {
                "best_bid_after_slippage",
                "best_ask_after_slippage",
                "last_trade_after_slippage",
            }:
                issues.append(f"protective_plan_deferred_price_basis_invalid:{key}")
            if str(deferred_reason) == "minimum_order_notional_not_met":
                executable_price = (
                    Decimal(plan["deferred_executable_price"])
                    if plan["deferred_executable_price"] is not None else _ZERO
                )
                minimum_notional = (
                    Decimal(plan["deferred_min_notional"])
                    if plan["deferred_min_notional"] is not None else _ZERO
                )
                if (
                    executable_price <= _ZERO
                    or minimum_notional <= _ZERO
                    or quantity * executable_price >= minimum_notional
                ):
                    issues.append(f"protective_plan_deferred_notional_invalid:{key}")
            elif str(deferred_reason) == "protective_exit_executable_price_unavailable":
                if plan["deferred_executable_price"] is not None:
                    issues.append(f"protective_plan_deferred_price_unexpected:{key}")
            else:
                issues.append(f"protective_plan_deferred_reason_invalid:{key}")


    def reconcile(self, quote_asset: str) -> PaperReconciliationReport:
        """Audit internal paper-ledger consistency without modifying any rows."""
        quote = quote_asset.strip().upper()
        issues: list[str] = []
        with self._lock:
            if self._closed:
                raise TradingExecutionError("Paper trading store is closed.")
            account = self._connection.execute(
                "SELECT * FROM paper_account WHERE quote_asset = ?",
                (quote,),
            ).fetchone()
            if account is None:
                raise PaperPortfolioError("Paper account does not exist.")
            baseline = self._connection.execute(
                """
                SELECT initial_cash FROM paper_account_baseline
                WHERE quote_asset = ?
                """,
                (quote,),
            ).fetchone()

            order_rows = self._connection.execute(
                "SELECT * FROM paper_orders ORDER BY client_order_id"
            ).fetchall()
            fill_rows = self._connection.execute(
                "SELECT * FROM paper_fills ORDER BY fill_id"
            ).fetchall()
            filter_snapshot_rows = self._connection.execute(
                "SELECT * FROM paper_filter_snapshots ORDER BY snapshot_id"
            ).fetchall()
            filter_evaluation_rows = self._connection.execute(
                "SELECT * FROM paper_order_filter_evaluations ORDER BY evaluation_id"
            ).fetchall()
            position_rows = self._connection.execute(
                "SELECT * FROM paper_positions WHERE quote_asset = ? ORDER BY instrument_key",
                (quote,),
            ).fetchall()
            ledger_rows = self._connection.execute(
                "SELECT * FROM paper_ledger ORDER BY entry_id"
            ).fetchall()
            plan_rows = self._connection.execute(
                "SELECT * FROM paper_exit_plans WHERE quote_asset = ? ORDER BY instrument_key",
                (quote,),
            ).fetchall()
            halt_row = self._connection.execute(
                "SELECT state_value FROM paper_state WHERE state_key = 'halted'"
            ).fetchone()
            daily_rows = self._connection.execute(
                """
                SELECT utc_date, realised_pnl FROM paper_daily_pnl
                WHERE quote_asset = ?
                """,
                (quote,),
            ).fetchall()
            open_order_count = self._connection.execute(
                "SELECT COUNT(*) FROM paper_orders WHERE status IN (?, ?, ?)",
                _OPEN_STATUSES,
            ).fetchone()[0]

        daily_pnl_from_fills, realised_pnl_from_fills = (
            self._audit_order_fill_consistency(order_rows, fill_rows, issues)
        )
        self._audit_fill_quote_provenance(order_rows, fill_rows, issues)
        self._audit_venue_filter_evidence(
            filter_snapshot_rows,
            filter_evaluation_rows,
            order_rows,
            fill_rows,
            issues,
        )

        base_flows: dict[str, Decimal] = {}
        collateral_flows: dict[str, Decimal] = {}
        quote_cash_flows = _ZERO
        for ledger in ledger_rows:
            entry_type = str(ledger["entry_type"])
            asset = str(ledger["asset"])
            amount = Decimal(ledger["amount"])
            key = str(ledger["instrument_key"])
            if entry_type == "base_position_flow":
                base_flows[key] = base_flows.get(key, _ZERO) + amount
            elif entry_type == "quote_cash_flow" and asset == quote:
                quote_cash_flows += amount
            elif entry_type == "short_collateral_reservation" and asset == quote:
                collateral_flows[quote] = collateral_flows.get(quote, _ZERO) + amount

        position_by_key: dict[str, sqlite3.Row] = {}
        position_reserved = _ZERO
        for position in position_rows:
            key = str(position["instrument_key"])
            position_by_key[key] = position
            quantity = Decimal(position["quantity"])
            average = Decimal(position["average_entry_price"])
            reserved = Decimal(position["reserved_margin"])
            position_reserved += reserved
            if quantity > _ZERO and reserved != _ZERO:
                issues.append(f"long_position_has_reserved_collateral:{key}")
            if quantity < _ZERO and reserved <= _ZERO:
                issues.append(f"short_position_missing_collateral:{key}")
            if quantity == _ZERO and (average != _ZERO or reserved != _ZERO):
                issues.append(f"closed_position_has_residual_state:{key}")
            if quantity != _ZERO and average <= _ZERO:
                issues.append(f"open_position_missing_average_entry:{key}")
        for key in set(base_flows) | set(position_by_key):
            row = position_by_key.get(key)
            stored_quantity = Decimal(row["quantity"]) if row is not None else _ZERO
            ledger_quantity = base_flows.get(key, _ZERO)
            if stored_quantity != ledger_quantity:
                issues.append(f"position_quantity_ledger_mismatch:{key}")
        for key in set(realised_pnl_from_fills) | set(position_by_key):
            row = position_by_key.get(key)
            stored_realised = (
                Decimal(row["realised_pnl"]) if row is not None else _ZERO
            )
            fill_realised = realised_pnl_from_fills.get(key, _ZERO)
            if stored_realised != fill_realised:
                issues.append(f"position_realised_pnl_fill_mismatch:{key}")

        account_reserved = Decimal(account["reserved_margin"])
        if account_reserved != position_reserved:
            issues.append("account_reserved_margin_position_mismatch")
        if account_reserved != collateral_flows.get(quote, _ZERO):
            issues.append("account_reserved_margin_ledger_mismatch")
        if baseline is None:
            issues.append("account_initial_cash_baseline_missing")
        elif Decimal(account["cash_balance"]) != (
            Decimal(baseline["initial_cash"]) + quote_cash_flows
        ):
            issues.append("cash_balance_ledger_mismatch")
        if Decimal(account["cash_balance"]) < account_reserved:
            issues.append("cash_below_reserved_collateral")

        if halt_row is not None and str(halt_row["state_value"]) == "true":
            if int(open_order_count) > 0:
                issues.append("halted_account_has_open_orders")

        stored_daily_pnl = {
            str(row["utc_date"]): Decimal(row["realised_pnl"])
            for row in daily_rows
        }
        for day in set(daily_pnl_from_fills) | set(stored_daily_pnl):
            if daily_pnl_from_fills.get(day, _ZERO) != stored_daily_pnl.get(day, _ZERO):
                issues.append(f"daily_pnl_fill_mismatch:{day}")

        self._audit_protective_plan_consistency(plan_rows, position_by_key, issues)
        self._audit_trusted_protective_orders(
            order_rows,
            plan_rows,
            position_by_key,
            issues,
        )

        return PaperReconciliationReport(
            consistent=not issues,
            issues=tuple(issues),
            orders_audited=len(order_rows),
            fills_audited=len(fill_rows),
            positions_audited=len(position_rows),
            ledger_entries_audited=len(ledger_rows),
            protective_plans_audited=len(plan_rows),
            audited_at=datetime.now(UTC),
        )

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True


class TradingExecutionModule(OrderExecutor):
    """Paper-only order executor, portfolio ledger and independent risk provider.

    No live order API is accepted or called. A caller supplies a read-only market
    data source and the same independent risk limits used by AI PREDICTION.
    """

    def __init__(
        self,
        market_data_source: MarketDataSource,
        risk_limits: RiskLimits | None = None,
        config: PaperExecutionConfig | None = None,
        clock: Clock | None = None,
        venue_filter_evidence_provider: PaperVenueFilterEvidenceProvider | None = None,
    ) -> None:
        self.config = config or PaperExecutionConfig.from_env()
        self.market_data_source = market_data_source
        self.clock = clock or SystemClock()
        self.venue_filter_evidence_provider = venue_filter_evidence_provider
        self.store = SQLitePaperTradingStore(
            self.config.database_path,
            self.config.quote_asset,
            self.config.starting_cash,
        )
        limits = risk_limits or RiskLimits(
            maximum_order_notional=self.config.maximum_order_notional,
            maximum_instrument_exposure_fraction=self.config.maximum_instrument_exposure_fraction,
            maximum_portfolio_exposure_fraction=self.config.maximum_portfolio_exposure_fraction,
            maximum_daily_loss_fraction=self.config.maximum_daily_loss_fraction,
            maximum_drawdown_fraction=self.config.maximum_drawdown_fraction,
            maximum_open_positions=self.config.maximum_open_positions,
            maximum_market_price_age_seconds=self.config.maximum_ticker_age_seconds,
        )
        self.risk_manager = IndependentRiskManager(
            limits=limits,
            portfolio_provider=self,
            market_data_source=market_data_source,
            clock=self.clock,
            market_slippage_basis_points=self.config.slippage_basis_points,
        )
        self._order_lock = asyncio.Lock()
        self._risk_ticker_override: MarketTicker | None = None
        self._closed = False

    async def get_snapshot(self, instrument: Instrument) -> PortfolioRiskSnapshot:
        """PortfolioRiskProvider contract used by the independent risk manager."""
        self._ensure_open()
        if instrument.quote_asset != self.config.quote_asset:
            raise PaperPortfolioError(
                f"Paper account is configured for {self.config.quote_asset}, "
                f"not {instrument.quote_asset}."
            )
        now = _aware_utc(self.clock.now_utc(), "clock time")
        # Capture the day's opening equity from the previous persisted marks
        # before current quotes are written into the paper ledger.
        self.store.ensure_daily_equity_baseline(self.config.quote_asset, now)
        positions = self.store.list_positions(self.config.quote_asset)
        for position in positions:
            override = self._risk_ticker_override
            if (
                override is not None
                and position.instrument == instrument
                and position.mark_price == override.last_price
                and position.mark_observed_at == override.observed_at
            ):
                # Reuse the mark only when it already reflects this exact quote.
                continue
            ticker = await self._get_valid_ticker(position.instrument)
            self.store.update_mark(position.instrument, ticker.last_price, ticker.observed_at)
        snapshot = self.store.build_risk_snapshot(instrument, now)
        return snapshot

    async def _record_venue_filter_evaluation(
        self,
        order: OrderRequest,
        ticker: MarketTicker,
    ) -> tuple[int, str | None]:
        """Record separate venue evidence; generic paper fills remain the default."""
        evidence: object | None = None
        fallback_reasons: tuple[str, ...] = ()
        provider = self.venue_filter_evidence_provider
        if provider is None:
            fallback_reasons = ("venue_filter_evidence_provider_unavailable",)
        else:
            try:
                evidence = await provider.get_order_filter_evidence(order, ticker)
            except Exception as exc:
                # Evidence failure never changes generic paper economics unless the
                # operator explicitly selects the venue-fidelity gate below.
                fallback_reasons = (
                    f"venue_filter_evidence_error:{type(exc).__name__}",
                )
                _LOGGER.warning(
                    "Venue filter evidence unavailable for paper order %s: %s",
                    order.client_order_id,
                    type(exc).__name__,
                )
        evaluation_id, fidelity_state, symbol_result, reason_codes = (
            self.store.record_venue_filter_evaluation(
                order,
                evaluated_at=self.clock.now_utc(),
                evidence=evidence,
                fallback_reason_codes=fallback_reasons,
                require_venue_filter_fidelity=self.config.require_venue_filter_fidelity,
            )
        )
        if (
            self.config.require_venue_filter_fidelity
            and (fidelity_state != "complete" or symbol_result != "pass")
        ):
            if fidelity_state != "complete":
                reason = "venue_filter_fidelity_unknown"
            else:
                reason = "venue_symbol_filter_rejected"
            if reason_codes:
                reason = f"{reason}:{','.join(reason_codes)}"
            return evaluation_id, reason
        return evaluation_id, None

    async def submit_order(
        self,
        order: OrderRequest,
        *,
        _ticker_override: MarketTicker | None = None,
        _origin_token: object | None = None,
    ) -> OrderResult:
        """Submit an idempotent paper order through risk checks and simulated matching.

        Internal protective-exit callers may provide the already validated quote
        used for their side-specific minimum-notional preflight. This keeps that
        check and the simulated fill on one consistent market snapshot.
        """
        self._ensure_open()
        async with self._order_lock:
            now = _aware_utc(self.clock.now_utc(), "clock time")
            is_protective_exit = (
                _origin_token is _TRUSTED_PROTECTIVE_EXIT_ORIGIN
            )
            if _origin_token is not None and not is_protective_exit:
                raise PaperPortfolioError("Protective-exit origin token is invalid.")
            if is_protective_exit and not (
                order.side is OrderSide.SELL
                and order.order_type is OrderType.MARKET
                and order.reduce_only
            ):
                raise PaperPortfolioError(
                    "Protective-exit provenance requires a reduce-only MARKET SELL."
                )
            created = self.store.create_order(
                order,
                now,
                _origin_token=_origin_token,
            )
            if not created:
                details = self.store.get_order_details(order.client_order_id)
                if details is None:
                    raise PaperOrderNotFoundError("Idempotent order lookup failed.")
                return details.result

            if self.store.is_halted():
                self.store.set_order_state(
                    order.client_order_id,
                    OrderStatus.REJECTED,
                    now,
                    ("paper_trading_halted",),
                )
                return self._require_result(order.client_order_id)

            if (
                not order.reduce_only
                and self.store.protective_monitor_entries_halted(
                    _PROTECTIVE_MONITOR_QUOTE_FAILURE_HALT_THRESHOLD
                )
            ):
                self.store.set_order_state(
                    order.client_order_id,
                    OrderStatus.REJECTED,
                    now,
                    ("protective_monitor_quote_unavailable_halt",),
                )
                return self._require_result(order.client_order_id)

            reason = self._validate_order_contract(order)
            if reason is not None:
                self.store.set_order_state(
                    order.client_order_id, OrderStatus.REJECTED, now, (reason,)
                )
                return self._require_result(order.client_order_id)

            if order.side is OrderSide.SELL and not order.reduce_only:
                self.store.set_order_state(
                    order.client_order_id,
                    OrderStatus.REJECTED,
                    now,
                    ("paper_short_entries_not_supported",),
                )
                return self._require_result(order.client_order_id)
            if order.side is OrderSide.BUY and order.reduce_only:
                self.store.set_order_state(
                    order.client_order_id,
                    OrderStatus.REJECTED,
                    now,
                    ("paper_short_covers_not_supported",),
                )
                return self._require_result(order.client_order_id)
            if order.quantity > self.config.maximum_order_quantity:
                self.store.set_order_state(
                    order.client_order_id,
                    OrderStatus.REJECTED,
                    now,
                    ("maximum_order_quantity_exceeded",),
                )
                return self._require_result(order.client_order_id)

            if _ticker_override is None:
                try:
                    ticker = await self._get_valid_ticker(order.instrument)
                except Exception as exc:
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.REJECTED,
                        now,
                        (f"market_ticker_unavailable:{type(exc).__name__}",),
                    )
                    return self._require_result(order.client_order_id)
            else:
                ticker = _ticker_override
                try:
                    self._validate_market_ticker(order.instrument, ticker)
                except PaperPortfolioError as exc:
                    age_seconds = (
                        _aware_utc(self.clock.now_utc(), "clock time")
                        - ticker.observed_at
                    ).total_seconds()
                    if ticker.instrument != order.instrument:
                        reason = "market_ticker_instrument_mismatch"
                    elif age_seconds < -_FUTURE_TOLERANCE.total_seconds():
                        reason = "market_ticker_unavailable:future_quote"
                    elif age_seconds > self.config.maximum_ticker_age_seconds:
                        reason = "market_ticker_unavailable:stale_quote"
                    else:
                        reason = f"market_ticker_unavailable:{type(exc).__name__}"
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.REJECTED,
                        now,
                        (reason,),
                    )
                    return self._require_result(order.client_order_id)

            cap_rejection = self._maximum_entry_unit_cost_rejection_reason(
                order,
                ticker,
            )
            if cap_rejection is not None:
                self.store.set_order_state(
                    order.client_order_id,
                    OrderStatus.REJECTED,
                    now,
                    (cap_rejection,),
                )
                return self._require_result(order.client_order_id)

            venue_filter_evaluation_id, venue_filter_rejection = (
                await self._record_venue_filter_evaluation(order, ticker)
            )
            if venue_filter_rejection is not None:
                self.store.set_order_state(
                    order.client_order_id,
                    OrderStatus.REJECTED,
                    now,
                    (venue_filter_rejection,),
                )
                return self._require_result(order.client_order_id)

            defer_market_buy_without_ask = (
                order.side is OrderSide.BUY
                and order.order_type is OrderType.MARKET
                and ticker.ask_price is None
            )
            defer_market_sell_without_bid = (
                order.side is OrderSide.SELL
                and order.reduce_only
                and order.order_type is OrderType.MARKET
                and ticker.bid_price is None
            )
            execution_price = self._execution_price(order, ticker)
            minimum_notional_price = (
                order.limit_price
                if order.order_type is OrderType.LIMIT
                else execution_price
            )
            if (
                not defer_market_buy_without_ask
                and not defer_market_sell_without_bid
                and order.instrument.min_notional is not None
                and (
                    minimum_notional_price is None
                    or order.quantity * minimum_notional_price < order.instrument.min_notional
                )
            ):
                self.store.set_order_state(
                    order.client_order_id,
                    OrderStatus.REJECTED,
                    now,
                    ("minimum_order_notional_not_met",),
                )
                return self._require_result(order.client_order_id)

            # A MARKET BUY without an ask stays resting. LIMIT BUYs have
            # already been validated against their submitted order price.
            if order.side is OrderSide.BUY and ticker.ask_price is None:
                return await self._match_order(
                    order,
                    ticker,
                    venue_filter_evaluation_id=venue_filter_evaluation_id,
                )

            # Do not persist a last-trade mark or run a risk snapshot for a SELL
            # that has no executable bid. Leave it resting for the next quote.
            if order.side is OrderSide.SELL and ticker.bid_price is None:
                return await self._match_order(
                    order,
                    ticker,
                    venue_filter_evaluation_id=venue_filter_evaluation_id,
                )

            # A valid quote can update the mark only after execution preflight succeeds.
            self.store.update_mark(
                order.instrument, ticker.last_price, ticker.observed_at
            )
            self._risk_ticker_override = ticker
            try:
                risk = await self.risk_manager.evaluate(
                    order,
                    ticker_override=ticker,
                )
            finally:
                self._risk_ticker_override = None
            if risk.status is RiskDecisionStatus.REJECTED:
                self.store.set_order_state(
                    order.client_order_id,
                    OrderStatus.REJECTED,
                    now,
                    risk.reasons,
                )
                return self._require_result(order.client_order_id)

            return await self._match_order(
                order,
                ticker,
                venue_filter_evaluation_id=venue_filter_evaluation_id,
            )

    def _validate_order_contract(self, order: OrderRequest) -> str | None:
        instrument = order.instrument
        if instrument.market_type != "crypto" or instrument.product_type != "spot":
            return "instrument_not_crypto_spot"
        if instrument.quote_asset != self.config.quote_asset:
            return "paper_quote_asset_not_supported"
        if not instrument.is_active:
            return "instrument_inactive"
        if order.quantity <= _ZERO or not order.quantity.is_finite():
            return "order_quantity_invalid"
        if (
            instrument.min_quantity is not None
            and order.quantity < instrument.min_quantity
        ):
            return "minimum_order_quantity_not_met"
        if (
            instrument.quantity_increment is not None
            and order.quantity % instrument.quantity_increment != _ZERO
        ):
            return "order_quantity_increment_invalid"
        if order.order_type is OrderType.LIMIT and order.limit_price is None:
            return "limit_price_required"
        return None

    @staticmethod
    def _is_positive_finite_price(price: Decimal | None) -> bool:
        return (
            isinstance(price, Decimal)
            and price.is_finite()
            and price > _ZERO
        )

    def _validate_market_ticker(
        self,
        instrument: Instrument,
        ticker: MarketTicker,
    ) -> None:
        if ticker.instrument != instrument:
            raise PaperPortfolioError("Market ticker instrument does not match the request.")
        if not self._is_positive_finite_price(ticker.last_price):
            raise PaperPortfolioError("Market ticker last price is invalid.")
        for name, value in (
            ("bid", ticker.bid_price),
            ("ask", ticker.ask_price),
        ):
            if value is not None and not self._is_positive_finite_price(value):
                raise PaperPortfolioError(f"Market ticker {name} price is invalid.")
        if (
            ticker.bid_price is not None
            and ticker.ask_price is not None
            and ticker.bid_price > ticker.ask_price
        ):
            raise PaperPortfolioError("Market ticker bid price cannot exceed ask price.")
        now = _aware_utc(self.clock.now_utc(), "clock time")
        age = (now - ticker.observed_at).total_seconds()
        if age < -_FUTURE_TOLERANCE.total_seconds():
            raise PaperPortfolioError("Market ticker is dated in the future.")
        if age > self.config.maximum_ticker_age_seconds:
            raise PaperPortfolioError("Market ticker is stale.")

    async def _get_valid_ticker(self, instrument: Instrument) -> MarketTicker:
        ticker = await self.market_data_source.get_ticker(instrument)
        self._validate_market_ticker(instrument, ticker)
        return ticker

    async def _record_protective_quote_unavailable(
        self,
        instrument: Instrument,
        error: Exception,
    ) -> None:
        """Persist a quote failure while serializing against risk-increasing entries."""
        async with self._order_lock:
            failures = self.store.record_protective_quote_unavailable(
                instrument,
                self.clock.now_utc(),
            )
            if failures == _PROTECTIVE_MONITOR_QUOTE_FAILURE_HALT_THRESHOLD:
                now = _aware_utc(self.clock.now_utc(), "clock time")
                for details in self.store.list_open_orders():
                    if details.request.reduce_only:
                        continue
                    self.store.set_order_state(
                        details.request.client_order_id,
                        OrderStatus.CANCELLED,
                        now,
                        ("protective_monitor_quote_unavailable_halt",),
                    )
        if failures == 1:
            _LOGGER.warning(
                "Protective quote outage started for %s; consecutive failures=%d (%s)",
                instrument.symbol,
                failures,
                type(error).__name__,
            )
        elif failures == _PROTECTIVE_MONITOR_QUOTE_FAILURE_HALT_THRESHOLD:
            _LOGGER.error(
                "Protective monitor reached %d consecutive quote failures for %s; "
                "new risk-increasing entries are halted",
                _PROTECTIVE_MONITOR_QUOTE_FAILURE_HALT_THRESHOLD,
                instrument.symbol,
            )

    async def _reset_protective_quote_unavailable(self, instrument: Instrument) -> None:
        """Clear a plan's failure streak after a fresh, executable protective quote."""
        async with self._order_lock:
            plan = self.store.get_exit_plan(instrument)
            previous_failures = (
                plan.consecutive_quote_unavailable_count if plan is not None else 0
            )
            self.store.reset_protective_quote_unavailable(
                instrument,
                self.clock.now_utc(),
            )
        if previous_failures > 0:
            _LOGGER.info(
                "Protective quote recovered for %s after %d consecutive failures",
                instrument.symbol,
                previous_failures,
            )

    def _maximum_entry_unit_cost_rejection_reason(
        self,
        order: OrderRequest,
        ticker: MarketTicker,
    ) -> str | None:
        """Return a fail-closed reason before a capped BUY can mutate the ledger."""
        cap = order.maximum_entry_unit_cost
        if cap is None:
            return None
        if order.side is not OrderSide.BUY or order.reduce_only:
            return "maximum_entry_unit_cost_order_invalid"
        if ticker.instrument != order.instrument:
            return "market_ticker_instrument_mismatch"
        now = _aware_utc(self.clock.now_utc(), "clock time")
        age_seconds = (now - ticker.observed_at).total_seconds()
        if age_seconds < -_FUTURE_TOLERANCE.total_seconds():
            return "market_ticker_unavailable:future_quote"
        if age_seconds > self.config.maximum_ticker_age_seconds:
            return "market_ticker_unavailable:stale_quote"
        if ticker.ask_price is None:
            return "paper_buy_ask_unavailable"
        execution_price = self._execution_price(order, ticker)
        if execution_price is None:
            return None
        all_in_unit_cost = execution_price * (_ONE + self.config.fee_rate)
        if all_in_unit_cost > cap:
            return "maximum_entry_unit_cost_exceeded"
        return None

    def _execution_price(
        self,
        order: OrderRequest,
        ticker: MarketTicker,
    ) -> Decimal | None:
        if not self._is_positive_finite_price(ticker.last_price):
            return None
        for quote_price in (ticker.bid_price, ticker.ask_price):
            if quote_price is not None and not self._is_positive_finite_price(
                quote_price
            ):
                return None
        if (
            ticker.bid_price is not None
            and ticker.ask_price is not None
            and ticker.bid_price > ticker.ask_price
        ):
            return None
        if order.side is OrderSide.BUY and order.maximum_entry_unit_cost is not None:
            base_price = ticker.ask_price
            if base_price is None:
                return None
        elif order.side is OrderSide.BUY:
            base_price = ticker.ask_price
            if base_price is None:
                return None
        else:
            base_price = ticker.bid_price
            if base_price is None or not self._is_positive_finite_price(base_price):
                return None
        slippage = self.config.slippage_basis_points / _TEN_THOUSAND
        if order.side is OrderSide.BUY:
            slipped = base_price * (_ONE + slippage)
            if order.order_type is OrderType.LIMIT:
                limit_price = order.limit_price
                if limit_price is None:
                    raise PaperPortfolioError("Limit execution requires a limit price.")
                if base_price > limit_price:
                    return None
                slipped = min(slipped, limit_price)
        else:
            slipped = base_price * (_ONE - slippage)
            if order.order_type is OrderType.LIMIT:
                limit_price = order.limit_price
                if limit_price is None:
                    raise PaperPortfolioError("Limit execution requires a limit price.")
                if base_price < limit_price:
                    return None
                slipped = max(slipped, limit_price)

        increment = order.instrument.price_increment
        if increment is not None:
            slipped = (
                _round_up_to_increment(slipped, increment)
                if order.side is OrderSide.BUY
                else _round_down_to_increment(slipped, increment)
            )
        if order.order_type is OrderType.LIMIT and order.limit_price is not None:
            if order.side is OrderSide.BUY and slipped > order.limit_price:
                return None
            if order.side is OrderSide.SELL and slipped < order.limit_price:
                return None
        return slipped if slipped > _ZERO else None

    def _affordable_fill_quantity(
        self,
        order: OrderRequest,
        requested_quantity: Decimal,
        price: Decimal,
    ) -> Decimal:
        if order.side is not OrderSide.BUY:
            return requested_quantity
        _cash, _reserved, free_cash = self.store.available_cash(order.instrument.quote_asset)
        fee_multiplier = _ONE + self.config.fee_rate
        affordable = max(_ZERO, free_cash) / (price * fee_multiplier)
        return min(requested_quantity, affordable)

    async def _match_order(
        self,
        order: OrderRequest,
        ticker: MarketTicker,
        *,
        venue_filter_evaluation_id: int | None = None,
    ) -> OrderResult:
        details = self.store.get_order_details(order.client_order_id)
        if details is None:
            raise PaperOrderNotFoundError("Paper order does not exist.")
        remaining = order.quantity - details.result.filled_quantity
        if remaining <= _ZERO:
            return details.result
        cap_rejection = self._maximum_entry_unit_cost_rejection_reason(order, ticker)
        if cap_rejection is not None:
            status = (
                OrderStatus.REJECTED
                if details.result.filled_quantity == _ZERO
                else OrderStatus.CANCELLED
            )
            self.store.set_order_state(
                order.client_order_id,
                status,
                self.clock.now_utc(),
                (cap_rejection,),
            )
            return self._require_result(order.client_order_id)
        execution_price = self._execution_price(order, ticker)
        if execution_price is None:
            resting_status = (
                OrderStatus.PARTIALLY_FILLED
                if details.result.filled_quantity > _ZERO
                else OrderStatus.OPEN
            )
            self.store.set_order_state(
                order.client_order_id,
                resting_status,
                self.clock.now_utc(),
            )
            return self._require_result(order.client_order_id)

        if (
            order.order_type is OrderType.MARKET
            and order.instrument.min_notional is not None
            and order.quantity * execution_price < order.instrument.min_notional
        ):
            status = (
                OrderStatus.REJECTED
                if details.result.filled_quantity == _ZERO
                else OrderStatus.CANCELLED
            )
            self.store.set_order_state(
                order.client_order_id,
                status,
                self.clock.now_utc(),
                ("minimum_order_notional_not_met",),
            )
            return self._require_result(order.client_order_id)

        fill_quantity = remaining
        if self.config.maximum_fill_quantity_per_tick is not None:
            fill_quantity = min(fill_quantity, self.config.maximum_fill_quantity_per_tick)
        fill_quantity = _round_down_to_increment(
            fill_quantity,
            order.instrument.quantity_increment,
        )
        fill_quantity = self._affordable_fill_quantity(order, fill_quantity, execution_price)
        fill_quantity = _round_down_to_increment(
            fill_quantity,
            order.instrument.quantity_increment,
        )
        if fill_quantity <= _ZERO:
            current = details.result
            status = (
                OrderStatus.REJECTED
                if current.filled_quantity == _ZERO
                else OrderStatus.CANCELLED
            )
            self.store.set_order_state(
                order.client_order_id,
                status,
                self.clock.now_utc(),
                ("insufficient_available_paper_balance",),
            )
            return self._require_result(order.client_order_id)

        notional = fill_quantity * execution_price
        fee = notional * self.config.fee_rate
        try:
            updated = self.store.apply_fill(
                order,
                fill_quantity,
                execution_price,
                fee,
                ticker.last_price,
                self.clock.now_utc(),
                ticker,
                self.config.fee_rate,
                self.config.slippage_basis_points,
                venue_filter_evaluation_id=venue_filter_evaluation_id,
            )
        except TradingExecutionError as exc:
            self.store.set_order_state(
                order.client_order_id,
                OrderStatus.REJECTED
                if details.result.filled_quantity == _ZERO
                else OrderStatus.CANCELLED,
                self.clock.now_utc(),
                (str(exc),),
            )
            return self._require_result(order.client_order_id)
        return updated.result

    async def process_open_orders(
        self,
        *,
        instruments: set[Instrument] | None = None,
        reduce_only_only: bool = False,
    ) -> tuple[OrderResult, ...]:
        """Refresh pending orders, optionally restricting them to protected exits."""
        self._ensure_open()
        if self.store.is_halted():
            return tuple()
        results: list[OrderResult] = []
        async with self._order_lock:
            open_orders = self.store.list_open_orders()
            for details in open_orders:
                if not details.is_protective_exit:
                    continue
                obligation_issue = self.store.protective_exit_obligation_issue(details)
                if obligation_issue is not None:
                    # Do not cancel or expire the trusted exit: halt all paper
                    # matching and retain the order, plan and fill history for
                    # explicit reconciliation and repair.
                    self.store.set_halted(True)
                    _LOGGER.error(
                        "Paper trading halted: trusted protective exit %s has "
                        "invalid obligation linkage: %s",
                        details.request.client_order_id,
                        obligation_issue,
                    )
                    return tuple()

            for details in open_orders:
                order = details.request
                contract_reason = self._validate_order_contract(order)
                if contract_reason is not None:
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.CANCELLED,
                        self.clock.now_utc(),
                        (contract_reason,),
                    )
                    results.append(self._require_result(order.client_order_id))
                    continue

                if order.side is OrderSide.SELL and not order.reduce_only:
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.CANCELLED,
                        self.clock.now_utc(),
                        ("paper_short_entries_not_supported",),
                    )
                    results.append(self._require_result(order.client_order_id))
                    continue
                if order.side is OrderSide.BUY and order.reduce_only:
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.CANCELLED,
                        self.clock.now_utc(),
                        ("paper_short_covers_not_supported",),
                    )
                    results.append(self._require_result(order.client_order_id))
                    continue
                if order.quantity > self.config.maximum_order_quantity:
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.CANCELLED,
                        self.clock.now_utc(),
                        ("maximum_order_quantity_exceeded",),
                    )
                    results.append(self._require_result(order.client_order_id))
                    continue
                if (
                    not order.reduce_only
                    and self.store.protective_monitor_entries_halted(
                        _PROTECTIVE_MONITOR_QUOTE_FAILURE_HALT_THRESHOLD
                    )
                ):
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.CANCELLED,
                        self.clock.now_utc(),
                        ("protective_monitor_quote_unavailable_halt",),
                    )
                    results.append(self._require_result(order.client_order_id))
                    continue
                if instruments is not None and order.instrument not in instruments:
                    continue
                if reduce_only_only and not order.reduce_only:
                    continue
                now = _aware_utc(self.clock.now_utc(), "clock time")
                if (
                    not details.is_protective_exit
                    and (now - order.created_at).total_seconds()
                    >= self.config.order_expiry_seconds
                ):
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.EXPIRED,
                        now,
                        ("paper_order_expired",),
                    )
                    results.append(self._require_result(order.client_order_id))
                    continue
                remaining = order.quantity - details.result.filled_quantity
                try:
                    ticker = await self._get_valid_ticker(order.instrument)
                except Exception as exc:
                    if (
                        details.is_protective_exit
                        and order.side is OrderSide.SELL
                        and order.reduce_only
                        and order.order_type is OrderType.MARKET
                    ):
                        # Only the persisted internal origin marker can preserve
                        # a triggered protective exit across an invalid quote.
                        # Caller-controlled order IDs confer no special treatment.
                        results.append(self._require_result(order.client_order_id))
                        continue
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.CANCELLED,
                        now,
                        (f"market_ticker_unavailable:{type(exc).__name__}",),
                    )
                    results.append(self._require_result(order.client_order_id))
                    continue
                venue_filter_evaluation_id, venue_filter_rejection = (
                    await self._record_venue_filter_evaluation(order, ticker)
                )
                if venue_filter_rejection is not None:
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.CANCELLED,
                        now,
                        (venue_filter_rejection,),
                    )
                    results.append(self._require_result(order.client_order_id))
                    continue
                cap_rejection = self._maximum_entry_unit_cost_rejection_reason(
                    order,
                    ticker,
                )
                if cap_rejection is not None:
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.CANCELLED,
                        now,
                        (cap_rejection,),
                    )
                    results.append(self._require_result(order.client_order_id))
                    continue
                if order.side is OrderSide.BUY and ticker.ask_price is None:
                    # Keep an uncapped legacy BUY resting until a real ask exists.
                    # Do not mark positions from last_price on this no-fill path.
                    results.append(
                        await self._match_order(
                            order,
                            ticker,
                            venue_filter_evaluation_id=venue_filter_evaluation_id,
                        )
                    )
                    continue
                if order.side is OrderSide.SELL and ticker.bid_price is None:
                    # Keep a reduce-only SELL resting until a real bid exists.
                    # Do not mark positions from last_price on this no-fill path.
                    results.append(
                        await self._match_order(
                            order,
                            ticker,
                            venue_filter_evaluation_id=venue_filter_evaluation_id,
                        )
                    )
                    continue
                execution_price = self._execution_price(order, ticker)
                if (
                    order.order_type is OrderType.MARKET
                    and execution_price is not None
                    and order.instrument.min_notional is not None
                    and order.quantity * execution_price < order.instrument.min_notional
                ):
                    status = (
                        OrderStatus.REJECTED
                        if details.result.filled_quantity == _ZERO
                        else OrderStatus.CANCELLED
                    )
                    self.store.set_order_state(
                        order.client_order_id,
                        status,
                        now,
                        ("minimum_order_notional_not_met",),
                    )
                    results.append(self._require_result(order.client_order_id))
                    continue
                # Let the risk snapshot refresh the position mark. It can
                # reuse an identical persisted mark or fetch a distinct snapshot.
                risk_order = OrderRequest(
                    instrument=order.instrument,
                    side=order.side,
                    order_type=order.order_type,
                    quantity=remaining,
                    client_order_id=order.client_order_id,
                    created_at=order.created_at,
                    limit_price=order.limit_price,
                    reduce_only=order.reduce_only,
                    maximum_entry_unit_cost=order.maximum_entry_unit_cost,
                )
                self._risk_ticker_override = ticker
                try:
                    risk = await self.risk_manager.evaluate(
                        risk_order,
                        ticker_override=ticker,
                    )
                finally:
                    self._risk_ticker_override = None
                if risk.status is RiskDecisionStatus.REJECTED:
                    self.store.set_order_state(
                        order.client_order_id,
                        OrderStatus.CANCELLED,
                        now,
                        risk.reasons,
                    )
                    results.append(self._require_result(order.client_order_id))
                    continue
                results.append(
                    await self._match_order(
                        order,
                        ticker,
                        venue_filter_evaluation_id=venue_filter_evaluation_id,
                    )
                )
        return tuple(results)

    async def submit_accumulation_plan(
        self,
        plan: SpotAccumulationPlan,
    ) -> tuple[OrderResult, ...]:
        """Submit each predeclared DCA limit through the ordinary paper risk gate.

        Client IDs are stable per plan/tranche, so retries return stored order
        results rather than creating duplicate accumulation orders.
        """
        self._ensure_open()
        if plan.instrument.quote_asset != self.config.quote_asset:
            raise PaperPortfolioError(
                "Accumulation plan quote asset does not match the paper account."
            )
        if plan.fee_reserve_fraction < self.config.fee_rate:
            raise PaperPortfolioError(
                "Accumulation fee reserve is below the configured paper fee rate."
            )
        requests = SpotAccumulationPlanner.build_entry_orders(
            plan,
            _aware_utc(self.clock.now_utc(), "clock time"),
        )
        results: list[OrderResult] = []
        for request in requests:
            results.append(await self.submit_order(request))
        return tuple(results)

    async def submit_profit_taking_plan(
        self,
        plan: SpotProfitTakingPlan,
    ) -> tuple[OrderResult, ...]:
        """Install stop/trailing protection and submit a reduce-only limit ladder.

        Any quantity left after the configured take-profit fractions remains
        covered by the persisted stop/trailing exit plan.
        """
        self._ensure_open()
        if plan.instrument.quote_asset != self.config.quote_asset:
            raise PaperPortfolioError(
                "Profit-taking plan quote asset does not match the paper account."
            )
        position = self.store.get_position(plan.instrument)
        if position.quantity <= _ZERO:
            raise PaperPortfolioError("A Spot profit-taking plan requires an open long position.")
        if plan.position_quantity < position.quantity:
            raise PaperPortfolioError(
                "Profit-taking plan quantity cannot be below the open position."
            )
        if (
            plan.entry_fee_fraction < self.config.fee_rate
            or plan.exit_fee_fraction < self.config.fee_rate
        ):
            raise PaperPortfolioError(
                "Profit-taking fee assumptions are below the configured paper fee rate."
            )
        orders = SpotAccumulationPlanner.build_profit_taking_orders(
            plan,
            _aware_utc(self.clock.now_utc(), "clock time"),
            position.average_entry_price,
        )
        existing_orders = [
            self.store.get_order_details(order.client_order_id) for order in orders
        ]
        if position.quantity < plan.position_quantity and any(
            item is None for item in existing_orders
        ):
            raise PaperPortfolioError(
                "A reduced position can only resume an already-created profit-taking ladder."
            )
        has_existing_plan_orders = any(item is not None for item in existing_orders)
        for expected_order, stored_order in zip(orders, existing_orders, strict=True):
            if stored_order is None:
                continue
            if not _same_order_payload(stored_order.request, expected_order):
                raise DuplicateClientOrderIdError(
                    "Profit-taking plan ID was reused for different order details."
                )
        if has_existing_plan_orders:
            previous_protection = self.store.get_exit_plan(plan.instrument)
            if (
                previous_protection is None
                or previous_protection.stop_loss_price != plan.stop_loss_price
                or previous_protection.trailing_activation_price
                != plan.trailing_activation_price
                or previous_protection.trailing_distance_fraction
                != plan.trailing_distance_fraction
            ):
                raise DuplicateClientOrderIdError(
                    "Profit-taking plan ID was reused with different protective settings."
                )
        await self._cancel_open_orders_for_instrument(
            plan.instrument,
            "profit_taking_plan_activated",
            include_reduce_only=False,
        )
        expected_client_ids = {order.client_order_id for order in orders}
        # Cancel old reduce-only ladders from different plans, but preserve
        # the current plan's stable order IDs when this call is a retry.
        for open_order in self.store.list_open_orders():
            if (
                open_order.request.instrument == plan.instrument
                and open_order.request.reduce_only
                and open_order.request.client_order_id not in expected_client_ids
            ):
                await self.cancel_order(open_order.request.client_order_id)
        await self.set_exit_plan(
            plan.instrument,
            stop_loss_price=plan.stop_loss_price,
            quantity=position.quantity,
            trailing_activation_price=plan.trailing_activation_price,
            trailing_distance_fraction=plan.trailing_distance_fraction,
        )
        results: list[OrderResult] = []
        for order in orders:
            results.append(await self.submit_order(order))
        return tuple(results)

    async def submit_regime_change_exit(
        self,
        plan_id: str,
        instrument: Instrument,
        quantity: Decimal | None = None,
    ) -> OrderResult:
        """Cancel resting orders and submit an idempotent reduce-only Spot exit.

        The caller must decide that a regime invalidation occurred; this method
        only provides the execution path and does not infer market regime.
        """
        self._ensure_open()
        _validate_plan_id(plan_id)
        _require_spot_plan_instrument(instrument)
        client_order_id = _plan_order_id("reg", plan_id, 1)
        existing = self.store.get_order_details(client_order_id)
        if existing is not None:
            request = existing.request
            if (
                request.instrument != instrument
                or request.side is not OrderSide.SELL
                or not request.reduce_only
            ):
                raise DuplicateClientOrderIdError(
                    "Regime-exit plan ID was reused for different order details."
                )
            if quantity is not None and quantity != request.quantity:
                raise DuplicateClientOrderIdError(
                    "Regime-exit plan ID was reused with a different quantity."
                )
            return existing.result

        position = self.store.get_position(instrument)
        if position.quantity <= _ZERO:
            raise PaperPortfolioError("A regime-change exit requires an open Spot long position.")
        exit_quantity = position.quantity if quantity is None else quantity
        if (
            not isinstance(exit_quantity, Decimal)
            or not exit_quantity.is_finite()
            or exit_quantity <= _ZERO
            or exit_quantity > position.quantity
        ):
            raise ValueError("Regime-change exit quantity must be within the open Spot position.")
        if instrument.quantity_increment is not None and (
            exit_quantity % instrument.quantity_increment != _ZERO
        ):
            raise ValueError("Regime-change exit quantity violates the instrument increment.")
        await self._cancel_open_orders_for_instrument(
            instrument,
            "regime_change_exit_requested",
        )
        order = SpotAccumulationPlanner.build_regime_change_exit_order(
            plan_id,
            instrument,
            exit_quantity,
            _aware_utc(self.clock.now_utc(), "clock time"),
        )
        return await self.submit_order(order)

    async def get_order(self, client_order_id: str) -> OrderResult | None:
        self._ensure_open()
        details = self.store.get_order_details(client_order_id)
        return details.result if details is not None else None

    async def get_order_details(self, client_order_id: str) -> PaperOrderDetails | None:
        self._ensure_open()
        return self.store.get_order_details(client_order_id)

    async def get_order_execution_diagnostics(
        self,
        client_order_id: str,
    ) -> PaperOrderExecutionDiagnostics | None:
        """Return immutable timing diagnostics for persisted paper fills, if present."""
        self._ensure_open()
        details = self.store.get_order_details(client_order_id)
        if details is None:
            return None
        return build_paper_order_execution_diagnostics(details)

    async def _cancel_open_orders_for_instrument(
        self,
        instrument: Instrument,
        reason: str,
        *,
        include_reduce_only: bool = True,
    ) -> tuple[OrderResult, ...]:
        """Cancel resting orders for an instrument before a position exit."""
        cancelled: list[OrderResult] = []
        async with self._order_lock:
            now = _aware_utc(self.clock.now_utc(), "clock time")
            for details in self.store.list_open_orders():
                if details.request.instrument != instrument:
                    continue
                if details.request.reduce_only and not include_reduce_only:
                    continue
                self.store.set_order_state(
                    details.request.client_order_id,
                    OrderStatus.CANCELLED,
                    now,
                    (reason,),
                )
                cancelled.append(
                    self._require_result(details.request.client_order_id)
                )
        return tuple(cancelled)

    async def cancel_order(self, client_order_id: str) -> OrderResult:
        self._ensure_open()
        async with self._order_lock:
            details = self.store.get_order_details(client_order_id)
            if details is None:
                raise PaperOrderNotFoundError("Paper order does not exist.")
            if details.result.status in (
                OrderStatus.PENDING,
                OrderStatus.OPEN,
                OrderStatus.PARTIALLY_FILLED,
            ):
                self.store.set_order_state(
                    client_order_id,
                    OrderStatus.CANCELLED,
                    self.clock.now_utc(),
                    ("cancelled_by_operator",),
                )
            return self._require_result(client_order_id)


    async def set_exit_plan(
        self,
        instrument: Instrument,
        *,
        stop_loss_price: Decimal | None = None,
        take_profit_price: Decimal | None = None,
        quantity: Decimal | None = None,
        trailing_activation_price: Decimal | None = None,
        trailing_distance_fraction: Decimal | None = None,
        horizon_exit_at: datetime | None = None,
    ) -> PaperExitPlan:
        """Persist long-Spot protection and an optional forecast-horizon exit.

        A long trail activates above entry and follows the highest observed
        price. The trail may tighten but never widen. Execution remains paper-only.
        Legacy negative position rows are not managed by this method.
        """
        self._ensure_open()
        if instrument.quote_asset != self.config.quote_asset:
            raise PaperPortfolioError("Protective exits require the configured paper quote asset.")
        if (trailing_activation_price is None) != (trailing_distance_fraction is None):
            raise ValueError("Trailing activation and distance must be configured together.")
        if (
            stop_loss_price is None
            and take_profit_price is None
            and trailing_activation_price is None
            and horizon_exit_at is None
        ):
            raise ValueError("At least one protective exit instruction is required.")
        for name, value in (
            ("stop_loss_price", stop_loss_price),
            ("take_profit_price", take_profit_price),
            ("trailing_activation_price", trailing_activation_price),
        ):
            if value is not None and (
                not isinstance(value, Decimal)
                or not value.is_finite()
                or value <= _ZERO
            ):
                raise ValueError(f"{name} must be a positive finite Decimal.")

        if trailing_distance_fraction is not None and (
            not isinstance(trailing_distance_fraction, Decimal)
            or not trailing_distance_fraction.is_finite()
            or trailing_distance_fraction <= _ZERO
            or trailing_distance_fraction >= _ONE
        ):
            raise ValueError("trailing_distance_fraction must be between zero and one.")
        position = self.store.get_position(instrument)
        if position.quantity <= _ZERO:
            raise PaperPortfolioError("A protective exit requires an open long Spot position.")
        protected_quantity = position.quantity if quantity is None else quantity
        if (
            not isinstance(protected_quantity, Decimal)
            or not protected_quantity.is_finite()
            or protected_quantity <= _ZERO
            or protected_quantity > position.quantity
        ):
            raise ValueError(
                "Protective exit quantity must be positive and within the open position."
            )

        if (
            instrument.min_quantity is not None
            and protected_quantity < instrument.min_quantity
        ):
            raise ValueError("Protective exit quantity is below the instrument minimum.")
        if (
            instrument.quantity_increment is not None
            and protected_quantity % instrument.quantity_increment != _ZERO
        ):
            raise ValueError("Protective exit quantity violates the instrument increment.")
        if (
            instrument.min_notional is not None
            and protected_quantity * position.average_entry_price < instrument.min_notional
        ):
            raise ValueError("Protective exit notional is below the instrument minimum.")

        if (
            trailing_activation_price is not None
            and trailing_activation_price <= position.average_entry_price
        ):
            raise ValueError("A long trailing stop must activate above average entry.")
        if stop_loss_price is not None and stop_loss_price >= position.average_entry_price:
            raise ValueError("A long-position stop-loss must be below average entry.")
        if take_profit_price is not None and take_profit_price <= position.average_entry_price:
            raise ValueError("A long-position take-profit must be above average entry.")

        now = _aware_utc(self.clock.now_utc(), "clock time")
        normalised_horizon_exit_at = (
            _aware_utc(horizon_exit_at, "horizon_exit_at")
            if horizon_exit_at is not None else None
        )
        return self.store.set_exit_plan(
            instrument,
            protected_quantity,
            stop_loss_price,
            take_profit_price,
            now,
            trailing_activation_price=trailing_activation_price,
            trailing_distance_fraction=trailing_distance_fraction,
            horizon_exit_at=normalised_horizon_exit_at,
        )

    async def tighten_horizon_exit_at(
        self,
        instrument: Instrument,
        horizon_exit_at: datetime,
    ) -> None:
        """Set a missing expiry or tighten it without resetting trailing state."""
        self._ensure_open()
        normalised_expiry = _aware_utc(horizon_exit_at, "horizon_exit_at")
        if self.store.get_exit_plan(instrument) is None:
            raise PaperPortfolioError("A horizon exit requires an existing protective plan.")
        self.store.tighten_horizon_exit_at(
            instrument,
            normalised_expiry,
            _aware_utc(self.clock.now_utc(), "clock time"),
        )

    async def get_exit_plan(self, instrument: Instrument) -> PaperExitPlan | None:
        self._ensure_open()
        return self.store.get_exit_plan(instrument)

    async def clear_exit_plan(self, instrument: Instrument) -> None:
        self._ensure_open()
        self.store.delete_exit_plan(instrument)

    async def _execute_triggered_protective_exit(
        self,
        plan: PaperExitPlan,
        trigger: str,
        exit_side: OrderSide,
    ) -> OrderResult | None:
        """Revalidate, preflight and submit an already-triggered protective exit."""
        await self._cancel_open_orders_for_instrument(
            plan.instrument,
            "protective_exit_triggered",
        )
        position = self.store.get_position(plan.instrument)
        if position.quantity == _ZERO:
            self.store.delete_exit_plan(plan.instrument)
            return None
        plan_quantity = min(plan.quantity, abs(position.quantity))
        if plan_quantity <= _ZERO:
            self.store.delete_exit_plan(plan.instrument)
            return None
        # Revalidate after order cancellation. The same quote snapshot is
        # then used for both the minimum-notional preflight and the fill.
        now = _aware_utc(self.clock.now_utc(), "clock time")
        try:
            ticker = await self._get_valid_ticker(plan.instrument)
        except Exception as exc:
            # The trigger has already fired; preserve it without guessing a price.
            await self._record_protective_quote_unavailable(plan.instrument, exc)
            self.store.defer_exit_plan(
                plan.instrument,
                reason="protective_exit_executable_price_unavailable",
                trigger=trigger,
                side=exit_side,
                price_basis="executable_quote_unavailable",
                executable_price=None,
                minimum_notional=plan.instrument.min_notional,
                checked_at=now,
            )
            return None
        digest = hashlib.sha256(
            _instrument_key(plan.instrument).encode("utf-8")
        ).hexdigest()[:16]
        quantity_token = format(plan_quantity.normalize(), "f")
        quantity_hash = hashlib.sha256(
            quantity_token.encode("ascii")
        ).hexdigest()[:8]
        client_order_id = (
            f"protect-{digest}-{quantity_hash}-"
            f"{int(now.timestamp() * 1000)}-{trigger}"
        )
        exit_order = OrderRequest(
            instrument=plan.instrument,
            side=exit_side,
            order_type=OrderType.MARKET,
            quantity=plan_quantity,
            client_order_id=client_order_id,
            created_at=now,
            reduce_only=True,
        )
        execution_price = self._execution_price(exit_order, ticker)
        price_basis = (
            "best_bid_after_slippage"
            if self._is_positive_finite_price(ticker.bid_price)
            else "executable_quote_unavailable"
        )
        minimum_notional = plan.instrument.min_notional
        if execution_price is None:
            await self._record_protective_quote_unavailable(
                plan.instrument,
                PaperPortfolioError(
                    "Protective SELL requires a positive executable best bid."
                ),
            )
            self.store.defer_exit_plan(
                plan.instrument,
                reason="protective_exit_executable_price_unavailable",
                trigger=trigger,
                side=exit_side,
                price_basis=price_basis,
                executable_price=None,
                minimum_notional=minimum_notional,
                checked_at=now,
            )
            return None
        await self._reset_protective_quote_unavailable(plan.instrument)
        self.store.update_mark(
            plan.instrument, ticker.last_price, ticker.observed_at
        )
        if (
            minimum_notional is not None
            and plan_quantity * execution_price < minimum_notional
        ):
            self.store.defer_exit_plan(
                plan.instrument,
                reason="minimum_order_notional_not_met",
                trigger=trigger,
                side=exit_side,
                price_basis=price_basis,
                executable_price=execution_price,
                minimum_notional=minimum_notional,
                checked_at=now,
            )
            return None

        if plan.deferred_reason is not None:
            self.store.clear_deferred_exit_plan(plan.instrument, now)
        result = await self.submit_order(
            exit_order,
            _ticker_override=ticker,
            _origin_token=_TRUSTED_PROTECTIVE_EXIT_ORIGIN,
        )
        return result


    async def process_protective_exits(
        self,
        *,
        advance_open_orders: bool = True,
    ) -> tuple[OrderResult, ...]:
        """Evaluate protective plans and optionally advance other open orders.

        The normal application cycle keeps the default order-processing behaviour.
        A dedicated protective monitor passes False to avoid advancing unrelated
        pending orders on its shorter polling interval.
        """
        self._ensure_open()
        if self.store.is_halted():
            return tuple()
        # A protected position must not receive a resting entry fill on the same
        # scheduler tick that evaluates its stop/target. Reduce-only take-profit
        # limits may remain open, but must never suppress stop/trailing checks;
        # a triggered protective exit cancels the remaining ladder before closing.
        for plan in self.store.list_exit_plans():
            await self._cancel_open_orders_for_instrument(
                plan.instrument,
                "entry_order_cancelled_while_protective_plan_active",
                include_reduce_only=False,
            )
        results: list[OrderResult] = []
        if advance_open_orders:
            results.extend(await self.process_open_orders())
        else:
            protected_instruments = {
                plan.instrument for plan in self.store.list_exit_plans()
            }
            if protected_instruments:
                # Continue partial reduce-only exits for protected positions, but
                # do not advance unrelated entry orders or other instruments.
                results.extend(
                    await self.process_open_orders(
                        instruments=protected_instruments,
                        reduce_only_only=True,
                    )
                )
        if self.store.is_halted():
            return tuple(results)
        for plan in self.store.list_exit_plans():
            position = self.store.get_position(plan.instrument)
            if position.quantity == _ZERO:
                self.store.delete_exit_plan(plan.instrument)
                continue
            if position.quantity < _ZERO:
                # Preserve old signed rows for read-only inspection; never
                # generate short-side protection from a legacy paper position.
                continue
            plan_quantity = min(plan.quantity, position.quantity)
            if plan_quantity <= _ZERO:
                self.store.delete_exit_plan(plan.instrument)
                continue
            try:
                ticker = await self._get_valid_ticker(plan.instrument)
            except Exception as exc:
                # A stale/unavailable quote must never trigger a guessed exit price.
                await self._record_protective_quote_unavailable(plan.instrument, exc)
                continue
            trailing_triggered = False
            trailing_extreme = plan.trailing_extreme_price
            trailing_stop = plan.trailing_stop_price
            if (
                plan.trailing_activation_price is not None
                and plan.trailing_distance_fraction is not None
            ):
                distance = plan.trailing_distance_fraction
                if trailing_extreme is None:
                    if ticker.last_price >= plan.trailing_activation_price:
                        trailing_extreme = ticker.last_price
                        trailing_stop = ticker.last_price * (_ONE - distance)
                elif ticker.last_price > trailing_extreme:
                    trailing_extreme = ticker.last_price
                    candidate = trailing_extreme * (_ONE - distance)
                    trailing_stop = (
                        candidate if trailing_stop is None else max(trailing_stop, candidate)
                    )
                trailing_triggered = (
                    trailing_stop is not None and ticker.last_price <= trailing_stop
                )
                if (
                    trailing_extreme != plan.trailing_extreme_price
                    or trailing_stop != plan.trailing_stop_price
                ):
                    if trailing_extreme is None or trailing_stop is None:
                        raise PaperPortfolioError(
                            "Trailing-stop state is incomplete after a quote update."
                        )
                    self.store.update_trailing_state(
                        plan.instrument,
                        trailing_extreme,
                        trailing_stop,
                        self.clock.now_utc(),
                    )

            trigger: str | None = None
            if (
                plan.stop_loss_price is not None
                and ticker.last_price <= plan.stop_loss_price
            ):
                trigger = "stop-loss"
            elif trailing_triggered:
                trigger = "trailing-stop"
            elif (
                plan.take_profit_price is not None
                and ticker.last_price >= plan.take_profit_price
            ):
                trigger = "take-profit"
            elif (
                plan.horizon_exit_at is not None
                and _aware_utc(self.clock.now_utc(), "clock time")
                >= plan.horizon_exit_at
            ):
                trigger = "horizon-expiry"
            exit_side = OrderSide.SELL
            # Once a trigger is latched as deferred, a temporary price rebound
            # must not silently cancel the protective instruction. The exit
            # side is always SELL in the long-only Spot execution model.
            if plan.deferred_trigger is not None:
                trigger = plan.deferred_trigger
            if trigger is None:
                self.store.update_mark(
                    plan.instrument, ticker.last_price, ticker.observed_at
                )
                await self._reset_protective_quote_unavailable(plan.instrument)
                if plan_quantity != plan.quantity:
                    self.store.update_exit_plan_quantity(
                        plan.instrument, plan_quantity, self.clock.now_utc()
                    )
                continue

            result = await self._execute_triggered_protective_exit(
                plan,
                trigger,
                exit_side,
            )
            if result is not None:
                results.append(result)
        return tuple(results)

    async def close_position(
        self,
        instrument: Instrument,
        client_order_id: str,
    ) -> OrderResult:
        """Submit a market reduce-only SELL for an open long Spot position."""
        self._ensure_open()
        position = self.store.get_position(instrument)
        if position.quantity == _ZERO:
            raise PaperPortfolioError("No open paper position exists for this instrument.")
        if position.quantity < _ZERO:
            raise PaperPortfolioError(
                "Legacy negative paper positions are read-only and cannot be traded."
            )
        await self._cancel_open_orders_for_instrument(
            instrument,
            "cancelled_before_manual_position_exit",
        )
        return await self.submit_order(
            OrderRequest(
                instrument=instrument,
                side=OrderSide.SELL,
                order_type=OrderType.MARKET,
                quantity=position.quantity,
                client_order_id=client_order_id,
                created_at=self.clock.now_utc(),
                reduce_only=True,
            )
        )

    async def get_position(self, instrument: Instrument) -> PaperPosition:
        self._ensure_open()
        return self.store.get_position(instrument)

    def reconciliation_report(self) -> PaperReconciliationReport:
        """Return a synchronous, read-only consistency audit of the paper account."""
        self._ensure_open()
        return self.store.reconcile(self.config.quote_asset)

    async def reconcile(self) -> PaperReconciliationReport:
        """Return a read-only consistency audit of the configured paper account."""
        return self.reconciliation_report()

    def get_dashboard_snapshot(
        self,
        *,
        closed_positions_offset: int = 0,
        closed_positions_limit: int = 50,
    ) -> PaperDashboardSnapshot:
        """Return persisted paper P&L and one page of closed-position history."""
        self._ensure_open()
        return self.store.dashboard_snapshot(
            self.config.quote_asset,
            self.clock.now_utc(),
            closed_positions_offset=closed_positions_offset,
            closed_positions_limit=closed_positions_limit,
        )

    async def get_portfolio_snapshot(self) -> PaperPortfolioSnapshot:
        self._ensure_open()
        positions = self.store.list_positions(self.config.quote_asset)
        for position in positions:
            ticker = await self._get_valid_ticker(position.instrument)
            self.store.update_mark(
                position.instrument, ticker.last_price, ticker.observed_at
            )
        values = self.store.account_values(
            self.config.quote_asset,
            self.clock.now_utc(),
        )
        refreshed = self.store.list_positions(self.config.quote_asset)
        equity = values["cash_balance"] + sum(
            (position.market_value for position in refreshed),
            start=_ZERO,
        )
        peak = max(values["peak_equity"], equity)
        self.store._update_peak_equity(peak, self.clock.now_utc())
        return PaperPortfolioSnapshot(
            quote_asset=self.config.quote_asset,
            cash_balance=values["cash_balance"],
            reserved_margin=values["reserved_margin"],
            available_cash=values["cash_balance"] - values["reserved_margin"],
            equity=equity,
            peak_equity=peak,
            total_exposure=sum(
                (position.notional_exposure for position in refreshed),
                start=_ZERO,
            ),
            daily_realised_pnl=values["daily_realised_pnl"],
            open_positions_count=len(refreshed),
            halted=self.store.is_halted(),
            positions=refreshed,
        )

    async def halt(self) -> tuple[OrderResult, ...]:
        """Persist an emergency paper halt and cancel every outstanding order."""
        self._ensure_open()
        async with self._order_lock:
            self.store.set_halted(True)
            now = self.clock.now_utc()
            cancelled: list[OrderResult] = []
            for client_order_id in self.store.get_order_rows_for_shutdown():
                self.store.set_order_state(
                    client_order_id,
                    OrderStatus.CANCELLED,
                    now,
                    ("paper_trading_emergency_halt",),
                )
                cancelled.append(self._require_result(client_order_id))
            return tuple(cancelled)

    async def resume(self) -> None:
        """Clear a paper halt only after trusted protective obligations reconcile."""
        self._ensure_open()
        async with self._order_lock:
            for details in self.store.list_open_orders():
                if not details.is_protective_exit:
                    continue
                obligation_issue = self.store.protective_exit_obligation_issue(details)
                if obligation_issue is not None:
                    self.store.set_halted(True)
                    _LOGGER.error(
                        "Paper trading resume refused: trusted protective exit %s "
                        "has invalid obligation linkage: %s",
                        details.request.client_order_id,
                        obligation_issue,
                    )
                    raise PaperPortfolioError(
                        "Cannot resume paper trading while a trusted protective "
                        f"exit has invalid obligation linkage: {obligation_issue}"
                    )
            self.store.set_halted(False)

    def _require_result(self, client_order_id: str) -> OrderResult:
        details = self.store.get_order_details(client_order_id)
        if details is None:
            raise PaperOrderNotFoundError("Paper order does not exist.")
        return details.result

    def _ensure_open(self) -> None:
        if self._closed:
            raise TradingExecutionError("Trading execution module is closed.")

    async def close(self) -> None:
        if not self._closed:
            self.store.close()
            self._closed = True


__all__ = [
    "MODULE_ID",
    "MODULE_NAME",
    "TradingExecutionError",
    "PaperTradingHaltedError",
    "DuplicateClientOrderIdError",
    "PaperOrderNotFoundError",
    "PaperPortfolioError",
    "AccumulationTranche",
    "SpotAccumulationPlan",
    "ProfitTakingTranche",
    "SpotProfitTakingPlan",
    "SpotAccumulationPlanner",
    "PaperExecutionConfig",
    "PaperFill",
    "PaperPosition",
    "PaperOrderDetails",
    "PaperExitPlan",
    "PaperReconciliationReport",
    "PaperPortfolioSnapshot",
    "PaperClosedPosition",
    "PaperDashboardSnapshot",
    "SQLitePaperTradingStore",
    "TradingExecutionModule",
]
