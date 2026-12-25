"""03 — AI PREDICTION & DECISION-MAKING.

This module defines the inference contract, validates market-analysis inputs,
converts calibrated model forecasts into capability-aware trade decisions,
and provides an independent order risk gate. Model training and promotion
belong to LEARNING & APPLICATION; this module never trains or promotes models.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from types import MappingProxyType
from typing import Protocol

from .exchanges.base import HARD_MAXIMUM_ORDER_QUANTITY
from .foundation import (
    Clock,
    Instrument,
    MarketDataSource,
    MarketTicker,
    OrderRequest,
    OrderSide,
    RiskDecision,
    RiskDecisionStatus,
    SystemClock,
    TradeDirection,
)
from .foundation import _normalise_timestamp as _aware_utc
from .foundation import _require_finite_decimal as _finite_decimal
from .foundation import _require_probability as _probability
from .market_intelligence import MarketAnalysis, TrendRegime, VolatilityRegime

MODULE_ID = "03"
MODULE_NAME = "AI PREDICTION & DECISION-MAKING"

# Version 3 carries an absolute all-in quote-unit entry cap on eligible LONG proposals.
# Versions 1 and 2 remain readable when their legacy payloads have no cap.
DECISION_POLICY_VERSION = 3
_SURGE_TARGET_RETURN = Decimal("0.05")
_SURGE_ENTRY_LIMIT_FRACTION = _SURGE_TARGET_RETURN / Decimal("3")

_ZERO = Decimal("0")
_ONE = Decimal("1")
_DEFAULT_FUTURE_TOLERANCE = timedelta(seconds=5)
# Keep aligned with ForecastEvaluator's default point-in-time inference limit.
_DEFAULT_MAXIMUM_INFERENCE_DELAY = timedelta(seconds=5)


class PredictionError(RuntimeError):
    """Base error for prediction and decision failures."""


class PredictionInputError(PredictionError):
    """Raised when market-analysis input is invalid or unsuitable."""


class ModelForecastError(PredictionError):
    """Raised when a model returns an invalid or temporally unsafe forecast."""


@dataclass(frozen=True, slots=True)
class PredictionHorizon:
    """A configurable forward-looking prediction horizon."""

    name: str
    duration: timedelta

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("Prediction horizon name cannot be empty.")
        if self.duration.total_seconds() <= 0:
            raise ValueError("Prediction horizon duration must be positive.")
        object.__setattr__(self, "name", self.name.strip())


@dataclass(frozen=True, slots=True)
class PredictionFeatures:
    """Version-neutral feature vector built from validated market analysis.

    Returns are decimal fractions: 0.01 means a one-percent return. No upper
    bound is applied to return or surge magnitude.
    """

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
    spread_percent: Decimal | None
    order_book_imbalance: Decimal | None
    trend_regime: TrendRegime
    volatility_regime: VolatilityRegime
    trend_strength: Decimal | None
    context_confidence: Decimal
    data_quality_score: Decimal
    additional_features: Mapping[str, Decimal | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        values: dict[str, Decimal | None] = {}
        for name, value in self.additional_features.items():
            if not re.fullmatch(r"[a-z][a-z0-9_.-]{0,127}", name):
                raise PredictionInputError(f"Additional feature name is invalid: {name!r}.")
            if value is not None and (not isinstance(value, Decimal) or not value.is_finite()):
                raise PredictionInputError(
                    f"Additional feature {name!r} must be a finite Decimal or None."
                )
            values[name] = value
        object.__setattr__(self, "additional_features", MappingProxyType(values))

    @classmethod
    def from_analysis(cls, analysis: MarketAnalysis) -> PredictionFeatures:
        """Create a model input only when the analysis contracts agree."""
        features = analysis.features
        context = analysis.context
        quality = analysis.quality

        if not quality.is_valid:
            raise PredictionInputError("Market data quality report is invalid.")
        if quality.instrument != analysis.instrument or quality.timeframe != analysis.timeframe:
            raise PredictionInputError("Data-quality report does not match the market analysis.")
        if features.instrument != analysis.instrument or features.timeframe != analysis.timeframe:
            raise PredictionInputError("Feature set does not match the market analysis.")
        if context.instrument != analysis.instrument or context.timeframe != analysis.timeframe:
            raise PredictionInputError("Market context does not match the market analysis.")

        feature_time = _aware_utc(features.as_of, "feature as_of")
        context_time = _aware_utc(context.as_of, "context as_of")
        if feature_time != context_time:
            raise PredictionInputError("Feature and context timestamps do not match.")

        _probability(context.confidence, "context confidence")
        _finite_decimal(quality.score, "data quality score")
        if quality.score < _ZERO or quality.score > Decimal("100"):
            raise PredictionInputError("Data quality score must be between zero and one hundred.")
        normalised_quality_score = quality.score / Decimal("100")
        _finite_decimal(features.latest_close, "latest close")
        if features.latest_close <= _ZERO:
            raise PredictionInputError("Latest close must be positive.")

        quiet_base_low = features.additional_features.get(
            "surge.quiet_base_low_12_bars"
        )
        if quiet_base_low is not None:
            if analysis.timeframe.strip().lower() != "5m":
                raise PredictionInputError(
                    "Quiet base low decision context requires a 5m feature timeframe."
                )
            if (
                not isinstance(quiet_base_low, Decimal)
                or not quiet_base_low.is_finite()
                or quiet_base_low <= _ZERO
            ):
                raise PredictionInputError("Quiet base low must be positive and finite.")

        optional_values = (
            ("return_1", features.return_1),
            ("return_3", features.return_3),
            ("sma_5", features.sma_5),
            ("sma_20", features.sma_20),
            ("rsi_14", features.rsi_14),
            ("atr_14", features.atr_14),
            ("realised_volatility_20", features.realised_volatility_20),
            ("volume_ratio_20", features.volume_ratio_20),
            ("spread_percent", features.latest_spread_percent),
            ("order_book_imbalance", features.order_book_imbalance),
            ("trend_strength", context.trend_strength),
        )
        for name, value in optional_values:
            if value is not None:
                _finite_decimal(value, name)

        return cls(
            instrument=analysis.instrument,
            timeframe=analysis.timeframe,
            as_of=feature_time,
            latest_close=features.latest_close,
            return_1=features.return_1,
            return_3=features.return_3,
            sma_5=features.sma_5,
            sma_20=features.sma_20,
            rsi_14=features.rsi_14,
            atr_14=features.atr_14,
            realised_volatility_20=features.realised_volatility_20,
            volume_ratio_20=features.volume_ratio_20,
            spread_percent=features.latest_spread_percent,
            order_book_imbalance=features.order_book_imbalance,
            trend_regime=context.trend_regime,
            volatility_regime=context.volatility_regime,
            trend_strength=context.trend_strength,
            context_confidence=context.confidence,
            data_quality_score=normalised_quality_score,
            additional_features={
                name: value
                for name, value in features.additional_features.items()
                if name != "surge.quiet_base_low_12_bars"
            },
        )


@dataclass(frozen=True, slots=True)
class ModelForecast:
    """One model's forecast for one instrument and forward horizon.

    The upward-only surge probability is independent from expected return.
    Downward moves are not a prediction head and never contribute to a trade
    proposal. Return bounds describe the configured LONG protective-exit path.
    """

    horizon: PredictionHorizon
    generated_at: datetime
    training_data_cutoff: datetime
    surge_probability: Decimal
    expected_return: Decimal
    lower_return_bound: Decimal
    upper_return_bound: Decimal
    model_id: str
    model_version: str
    calibrated: bool
    model_registry_status: str = "unregistered"
    forecast_schema_version: int = 2

    def __post_init__(self) -> None:
        generated_at = _aware_utc(self.generated_at, "generated_at")
        training_cutoff = _aware_utc(self.training_data_cutoff, "training_data_cutoff")
        object.__setattr__(self, "generated_at", generated_at)
        object.__setattr__(self, "training_data_cutoff", training_cutoff)

        _probability(self.surge_probability, "surge_probability")
        if not isinstance(self.calibrated, bool):
            raise ValueError("Forecast calibration flag must be boolean.")
        if (
            isinstance(self.forecast_schema_version, bool)
            or not isinstance(self.forecast_schema_version, int)
            or self.forecast_schema_version != 2
        ):
            raise ValueError("Forecast schema version is unsupported.")
        if self.model_registry_status not in {"unregistered", "active", "candidate"}:
            raise ValueError("Forecast model registry status is unsupported.")

        _finite_decimal(self.expected_return, "expected_return")
        _finite_decimal(self.lower_return_bound, "lower_return_bound")
        _finite_decimal(self.upper_return_bound, "upper_return_bound")
        if self.lower_return_bound > self.upper_return_bound:
            raise ValueError("Lower return bound cannot exceed upper return bound.")
        if not self.model_id.strip() or not self.model_version.strip():
            raise ValueError("Model id and version cannot be empty.")
        if training_cutoff > generated_at:
            raise ValueError("Training data cutoff cannot be later than forecast generation.")


class PredictionModel(Protocol):
    """Inference port implemented by a model supplied by LEARNING & APPLICATION."""

    def predict(
        self,
        features: PredictionFeatures,
        horizon: PredictionHorizon,
    ) -> ModelForecast:
        """Return a forecast; this method must not train or mutate the model."""


@dataclass(frozen=True, slots=True)
class PredictionConfig:
    """Input acceptance rules for live or backtest inference."""

    minimum_data_quality_score: Decimal = Decimal("0.90")
    maximum_feature_age_seconds: float = 120.0
    maximum_inference_delay: timedelta = _DEFAULT_MAXIMUM_INFERENCE_DELAY

    def __post_init__(self) -> None:
        _probability(self.minimum_data_quality_score, "minimum data quality score")
        if not math.isfinite(self.maximum_feature_age_seconds):
            raise ValueError("Maximum feature age must be finite.")
        if self.maximum_feature_age_seconds <= 0:
            raise ValueError("Maximum feature age must be positive.")
        if not isinstance(self.maximum_inference_delay, timedelta):
            raise ValueError("Maximum inference delay must be a timedelta.")
        if self.maximum_inference_delay < timedelta(0):
            raise ValueError("Maximum inference delay cannot be negative.")


@dataclass(frozen=True, slots=True)
class DecisionPolicy:
    """Configure the versioned upward-surge probability and after-cost edge policy."""

    surge_probability_threshold: Decimal = Decimal("0.70")
    minimum_edge_after_costs: Decimal = _ZERO

    def __post_init__(self) -> None:
        _probability(self.surge_probability_threshold, "surge probability threshold")
        _finite_decimal(self.minimum_edge_after_costs, "minimum edge after costs")
        if self.minimum_edge_after_costs < _ZERO:
            raise ValueError("Minimum edge after costs cannot be negative.")


@dataclass(frozen=True, slots=True)
class TradeDecision:
    """A model-derived proposal; it is not an order or risk approval."""

    instrument: Instrument
    horizon: PredictionHorizon
    direction: TradeDirection
    confidence: Decimal
    expected_return: Decimal
    surge_probability: Decimal
    is_surge: bool
    estimated_round_trip_cost: Decimal | None
    assessed_at: datetime
    model_id: str
    model_version: str
    reasons: tuple[str, ...]
    requires_risk_approval: bool = True
    decision_policy_version: int = 1
    maximum_entry_unit_cost: Decimal | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "assessed_at", _aware_utc(self.assessed_at, "assessed_at"))
        if (
            isinstance(self.decision_policy_version, bool)
            or not isinstance(self.decision_policy_version, int)
            or self.decision_policy_version <= 0
        ):
            raise ValueError("Decision policy version must be a positive integer.")
        _probability(self.confidence, "decision confidence")
        _probability(self.surge_probability, "surge_probability")
        _finite_decimal(self.expected_return, "expected_return")
        if self.estimated_round_trip_cost is not None:
            _finite_decimal(self.estimated_round_trip_cost, "estimated round-trip cost")
            if self.estimated_round_trip_cost < _ZERO:
                raise ValueError("Estimated round-trip cost cannot be negative.")
        if self.maximum_entry_unit_cost is not None:
            _finite_decimal(self.maximum_entry_unit_cost, "maximum entry unit cost")
            if self.maximum_entry_unit_cost <= _ZERO:
                raise ValueError("Maximum entry unit cost must be positive.")
            if self.direction is not TradeDirection.LONG:
                raise ValueError(
                    "Maximum entry unit cost only applies to LONG trade decisions."
                )
        elif (
            self.direction is TradeDirection.LONG
            and self.decision_policy_version >= 3
        ):
            raise ValueError(
                "Version 3 LONG decisions require a maximum entry unit cost."
            )
        if not self.reasons:
            raise ValueError("A decision must include at least one reason.")
        if self.direction is not TradeDirection.NO_TRADE and not self.requires_risk_approval:
            raise ValueError("Trade proposals must require independent risk approval.")


class TradeDecisionEngine:
    """Convert calibrated upward-surge forecasts into LONG-only proposals."""

    def __init__(self, policy: DecisionPolicy | None = None) -> None:
        self.policy = policy or DecisionPolicy()

    def decide(
        self,
        instrument: Instrument,
        forecast: ModelForecast,
        estimated_round_trip_cost: Decimal | None,
        assessed_at: datetime,
        *,
        latest_close: Decimal | None = None,
        quiet_base_low_12_bars: Decimal | None = None,
    ) -> TradeDecision:
        if estimated_round_trip_cost is not None:
            _finite_decimal(estimated_round_trip_cost, "estimated round-trip cost")
            if estimated_round_trip_cost < _ZERO:
                raise ValueError("Estimated round-trip cost cannot be negative.")

        is_surge = forecast.surge_probability >= self.policy.surge_probability_threshold
        direction = TradeDirection.NO_TRADE
        reasons: list[str] = []
        confidence = forecast.surge_probability
        maximum_entry_unit_cost: Decimal | None = None

        if not instrument.is_active:
            reasons.append("instrument_inactive")
        elif not forecast.calibrated:
            reasons.append("model_not_calibrated")
        elif estimated_round_trip_cost is None:
            reasons.append("round_trip_cost_estimate_unavailable")
        else:
            required_edge = estimated_round_trip_cost + self.policy.minimum_edge_after_costs
            if not is_surge:
                reasons.append("upward_surge_probability_below_threshold")
            elif latest_close is None or quiet_base_low_12_bars is None:
                reasons.append("quiet_base_low_12_bars_unavailable")
            else:
                _finite_decimal(latest_close, "latest close for late-entry guard")
                _finite_decimal(quiet_base_low_12_bars, "quiet base low for late-entry guard")
                if latest_close <= _ZERO or quiet_base_low_12_bars <= _ZERO:
                    raise PredictionInputError(
                        "Late-entry guard prices must be positive."
                    )
                maximum_entry_price = quiet_base_low_12_bars * (
                    _ONE + _SURGE_ENTRY_LIMIT_FRACTION
                )
                if latest_close > maximum_entry_price:
                    reasons.append("late_entry_guard_exceeded")
                elif not instrument.supports_long:
                    reasons.append("long_not_supported_by_instrument")
                elif forecast.expected_return <= required_edge:
                    reasons.append("upward_surge_expected_return_does_not_cover_costs")
                else:
                    direction = TradeDirection.LONG
                    maximum_entry_unit_cost = maximum_entry_price
                    reasons.append("calibrated_upward_surge_and_after_cost_edge_met")

        if is_surge:
            reasons.append("upward_surge_probability_threshold_met")
        return TradeDecision(
            instrument=instrument,
            horizon=forecast.horizon,
            direction=direction,
            confidence=confidence,
            expected_return=forecast.expected_return,
            surge_probability=forecast.surge_probability,
            is_surge=is_surge,
            estimated_round_trip_cost=estimated_round_trip_cost,
            assessed_at=assessed_at,
            model_id=forecast.model_id,
            model_version=forecast.model_version,
            reasons=tuple(reasons),
            decision_policy_version=DECISION_POLICY_VERSION,
            maximum_entry_unit_cost=maximum_entry_unit_cost,
        )


@dataclass(frozen=True, slots=True)
class PredictionAssessment:
    """Validated forecast, runtime inference time, and separate trade decision.

    inference_completed_at is runtime-only availability metadata sampled from
    the injected clock after synchronous model inference. It is not part of
    ModelForecast schema v2 and does not rewrite historical forecasts.
    """

    features: PredictionFeatures
    forecast: ModelForecast
    decision: TradeDecision
    inference_completed_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "inference_completed_at",
            _aware_utc(self.inference_completed_at, "inference completion time"),
        )


class AIPredictionDecisionModule:
    """Coordinates validated market features, model inference and decision policy."""

    def __init__(
        self,
        model: PredictionModel,
        config: PredictionConfig | None = None,
        decision_policy: DecisionPolicy | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.model = model
        self.config = config or PredictionConfig()
        self.clock = clock or SystemClock()
        self.decision_engine = TradeDecisionEngine(decision_policy)

    def predict(
        self,
        analysis: MarketAnalysis,
        horizon: PredictionHorizon,
        estimated_round_trip_cost: Decimal | None,
    ) -> PredictionAssessment:
        """Predict only from valid, fresh analysis and a temporally safe model."""
        features = PredictionFeatures.from_analysis(analysis)
        # This input is consumed only by the decision engine. It is excluded
        # from PredictionFeatures before the model sees that object.
        quiet_base_low = analysis.features.additional_features.get(
            "surge.quiet_base_low_12_bars"
        )
        now = _aware_utc(self.clock.now_utc(), "clock time")
        age_seconds = (now - features.as_of).total_seconds()
        if age_seconds < -_DEFAULT_FUTURE_TOLERANCE.total_seconds():
            raise PredictionInputError("Market features are dated in the future.")
        if age_seconds > self.config.maximum_feature_age_seconds:
            raise PredictionInputError("Market features are too old for prediction.")
        if features.data_quality_score < self.config.minimum_data_quality_score:
            raise PredictionInputError("Market data quality is below the configured threshold.")

        # Measure the synchronous call duration, not the age of the input data.
        # ModelForecast.generated_at remains the model's schema-v2/event-time field.
        inference_started_at = _aware_utc(
            self.clock.now_utc(),
            "inference start clock time",
        )
        forecast = self.model.predict(features, horizon)
        inference_completed_at = _aware_utc(
            self.clock.now_utc(),
            "inference completion clock time",
        )
        inference_duration = inference_completed_at - inference_started_at
        if inference_duration < timedelta(0):
            raise ModelForecastError("Inference completion clock precedes inference start.")
        forecast_checked_at = inference_completed_at
        latest_feature_age_seconds = (forecast_checked_at - features.as_of).total_seconds()
        if latest_feature_age_seconds < -_DEFAULT_FUTURE_TOLERANCE.total_seconds():
            raise PredictionInputError("Market features are dated in the future.")
        if latest_feature_age_seconds > self.config.maximum_feature_age_seconds:
            raise PredictionInputError("Market features became too old during inference.")
        if forecast.horizon != horizon:
            raise ModelForecastError("Model forecast horizon does not match the request.")
        if forecast.generated_at < features.as_of:
            raise ModelForecastError("Forecast generation time precedes its input features.")
        if forecast.generated_at > forecast_checked_at:
            raise ModelForecastError(
                "Forecast generation time is later than the current clock time."
            )
        if inference_duration > self.config.maximum_inference_delay:
            raise ModelForecastError(
                "Measured inference duration exceeds the maximum inference delay."
            )
        if (
            forecast.generated_at
            > features.as_of + self.config.maximum_inference_delay
        ):
            raise ModelForecastError(
                "Forecast generation time exceeds the maximum inference delay."
            )
        if forecast.training_data_cutoff >= features.as_of:
            raise ModelForecastError(
                "Model training data must end strictly before the prediction input time."
            )

        decision = self.decision_engine.decide(
            instrument=features.instrument,
            forecast=forecast,
            estimated_round_trip_cost=estimated_round_trip_cost,
            assessed_at=forecast_checked_at,
            latest_close=features.latest_close,
            quiet_base_low_12_bars=quiet_base_low,
        )
        return PredictionAssessment(
            features=features,
            forecast=forecast,
            decision=decision,
            inference_completed_at=inference_completed_at,
        )


@dataclass(frozen=True, slots=True)
class RiskLimits:
    """Required portfolio and order limits, expressed in the snapshot quote asset."""

    maximum_order_notional: Decimal
    maximum_instrument_exposure_fraction: Decimal
    maximum_portfolio_exposure_fraction: Decimal
    maximum_daily_loss_fraction: Decimal
    maximum_drawdown_fraction: Decimal
    maximum_open_positions: int
    maximum_market_price_age_seconds: float = 5.0
    maximum_order_quantity: Decimal = HARD_MAXIMUM_ORDER_QUANTITY

    def __post_init__(self) -> None:
        _finite_decimal(self.maximum_order_notional, "maximum order notional")
        if self.maximum_order_notional <= _ZERO:
            raise ValueError("Maximum order notional must be positive.")
        _finite_decimal(self.maximum_order_quantity, "maximum order quantity")
        if self.maximum_order_quantity <= _ZERO:
            raise ValueError("Maximum order quantity must be positive.")
        if self.maximum_order_quantity > HARD_MAXIMUM_ORDER_QUANTITY:
            raise ValueError(
                "Maximum order quantity cannot exceed the shared hard maximum order quantity."
            )
        for name, value in (
            ("maximum instrument exposure fraction", self.maximum_instrument_exposure_fraction),
            ("maximum portfolio exposure fraction", self.maximum_portfolio_exposure_fraction),
            ("maximum daily loss fraction", self.maximum_daily_loss_fraction),
            ("maximum drawdown fraction", self.maximum_drawdown_fraction),
        ):
            _finite_decimal(value, name)
            if value <= _ZERO or value > _ONE:
                raise ValueError(f"{name.capitalize()} must be in the interval (0, 1].")
        if (
            not isinstance(self.maximum_open_positions, int)
            or isinstance(self.maximum_open_positions, bool)
            or self.maximum_open_positions < 1
        ):
            raise ValueError("Maximum open positions must be a positive integer.")
        if (
            not isinstance(self.maximum_market_price_age_seconds, (int, float))
            or isinstance(self.maximum_market_price_age_seconds, bool)
            or not math.isfinite(self.maximum_market_price_age_seconds)
            or self.maximum_market_price_age_seconds <= 0
        ):
            raise ValueError("Maximum market-price age must be finite and positive.")


@dataclass(frozen=True, slots=True)
class PortfolioRiskSnapshot:
    """Consistent portfolio state in one quote currency."""

    quote_asset: str
    equity: Decimal
    peak_equity: Decimal
    total_exposure: Decimal
    instrument_exposure: Decimal
    daily_realised_pnl: Decimal
    daily_starting_equity: Decimal
    open_positions_count: int
    # Signed base-asset quantity: positive for long, negative for short.
    # A zero default deliberately makes reduce-only validation fail closed
    # until the portfolio provider supplies an authoritative position quantity.
    instrument_position_quantity: Decimal = _ZERO

    def __post_init__(self) -> None:
        if not self.quote_asset or not self.quote_asset.strip():
            raise ValueError("Risk snapshot quote asset cannot be empty.")
        object.__setattr__(self, "quote_asset", self.quote_asset.strip().upper())
        for name in (
            "equity",
            "peak_equity",
            "total_exposure",
            "instrument_exposure",
            "daily_realised_pnl",
            "daily_starting_equity",
            "instrument_position_quantity",
        ):
            _finite_decimal(getattr(self, name), name)
        if self.equity <= _ZERO or self.peak_equity < self.equity:
            raise ValueError("Portfolio equity must be positive and cannot exceed peak equity.")
        if self.daily_starting_equity <= _ZERO:
            raise ValueError("Daily starting equity must be positive.")
        if self.total_exposure < _ZERO or self.instrument_exposure < _ZERO:
            raise ValueError("Portfolio exposure values cannot be negative.")
        if self.instrument_exposure > self.total_exposure:
            raise ValueError("Instrument exposure cannot exceed total portfolio exposure.")
        if self.open_positions_count < 0:
            raise ValueError("Open position count cannot be negative.")


class PortfolioRiskProvider(Protocol):
    """Port supplying an atomic portfolio-risk snapshot for an instrument."""

    async def get_snapshot(self, instrument: Instrument) -> PortfolioRiskSnapshot:
        """Return exposure, equity and loss state in the instrument quote asset."""


class IndependentRiskManager:
    """Fail-closed order risk gate, independent of model forecasts and decisions."""

    def __init__(
        self,
        limits: RiskLimits,
        portfolio_provider: PortfolioRiskProvider,
        market_data_source: MarketDataSource,
        clock: Clock | None = None,
        market_slippage_basis_points: Decimal = _ZERO,
    ) -> None:
        if (
            not isinstance(market_slippage_basis_points, Decimal)
            or not market_slippage_basis_points.is_finite()
            or market_slippage_basis_points < _ZERO
            or market_slippage_basis_points >= Decimal("10000")
        ):
            raise ValueError(
                "market_slippage_basis_points must be a finite Decimal in [0, 10000)."
            )
        self.limits = limits
        self.portfolio_provider = portfolio_provider
        self.market_data_source = market_data_source
        self.clock = clock or SystemClock()
        self.market_slippage_basis_points = market_slippage_basis_points

    async def evaluate(
        self,
        order: OrderRequest,
        *,
        ticker_override: MarketTicker | None = None,
    ) -> RiskDecision:
        """Return a risk approval/rejection; never submits or modifies an order.

        Callers that already validated the quote used for matching can pass it
        here so notional limits are evaluated against that exact snapshot.
        """
        assessed_at = _aware_utc(self.clock.now_utc(), "clock time")
        # Apply the shared base-quantity ceiling before the reduce-only path;
        # an oversized close must not bypass the independent risk boundary.
        if order.quantity > self.limits.maximum_order_quantity:
            return self._rejected(assessed_at, "maximum_order_quantity_exceeded")

        # The independent gate only authorizes active crypto Spot instruments.
        # Apply identity before portfolio or quote access for both entries and
        # reduce-only exits; legacy capability metadata remains readable.
        if (
            order.instrument.market_type != "crypto"
            or order.instrument.product_type != "spot"
        ):
            return self._rejected(assessed_at, "instrument_not_crypto_spot")
        if not order.instrument.is_active:
            return self._rejected(assessed_at, "instrument_inactive")

        if not order.reduce_only:
            if order.side is OrderSide.BUY and not order.instrument.supports_long:
                return self._rejected(
                    assessed_at,
                    "long_orders_not_supported_by_instrument",
                )
            if order.side is OrderSide.SELL:
                return self._rejected(
                    assessed_at,
                    "short_orders_not_supported_by_strategy",
                )
        try:
            snapshot = await self.portfolio_provider.get_snapshot(order.instrument)
        except Exception:
            return self._rejected(assessed_at, "portfolio_risk_snapshot_unavailable")

        if snapshot.quote_asset != order.instrument.quote_asset:
            return self._rejected(assessed_at, "portfolio_quote_asset_mismatch")

        reference_price = order.limit_price
        if reference_price is None:
            try:
                ticker = (
                    ticker_override
                    if ticker_override is not None
                    else await self.market_data_source.get_ticker(order.instrument)
                )
            except Exception:
                return self._rejected(assessed_at, "market_price_unavailable")
            if ticker.instrument != order.instrument:
                return self._rejected(assessed_at, "market_price_instrument_mismatch")
            # Apply the risk gate's own freshness limit to fetched and supplied
            # quotes alike; an executor's more permissive age setting must not
            # weaken the independent risk policy.
            age_seconds = (assessed_at - ticker.observed_at).total_seconds()
            if age_seconds < -_DEFAULT_FUTURE_TOLERANCE.total_seconds():
                return self._rejected(assessed_at, "market_price_is_dated_in_the_future")
            if age_seconds > self.limits.maximum_market_price_age_seconds:
                return self._rejected(assessed_at, "market_price_is_stale")
            # Market exposure is incurred at the executable side of the book,
            # not necessarily at the last traded price. Use the conservative
            # side quote when present and retain last_price for quote-less feeds.
            side_quote = (
                ticker.ask_price
                if order.side is OrderSide.BUY
                else ticker.bid_price
            )
            executable_side_price = (
                side_quote if side_quote is not None else ticker.last_price
            )
            # Add a positive slippage reserve to either side's quote so risk
            # limits are not understated relative to the configured paper fill
            # assumption. The matcher applies adverse-direction slippage to the
            # actual simulated fill price; this is a conservative notional cap.
            slippage_reserve = (
                self.market_slippage_basis_points / Decimal("10000")
            )
            reference_price = executable_side_price * (_ONE + slippage_reserve)

        if reference_price is None or not reference_price.is_finite() or reference_price <= _ZERO:
            return self._rejected(assessed_at, "order_reference_price_invalid")

        order_notional = order.quantity * reference_price
        if order.reduce_only:
            position_quantity = snapshot.instrument_position_quantity
            if position_quantity == _ZERO or snapshot.instrument_exposure <= _ZERO:
                return self._rejected(
                    assessed_at,
                    "reduce_only_order_without_existing_position",
                )

            if position_quantity > _ZERO:
                # A long position can only be reduced by selling its base asset.
                if order.side is not OrderSide.SELL:
                    return self._rejected(
                        assessed_at,
                        "reduce_only_order_does_not_reduce_position",
                    )
            else:
                # Negative signed quantities are legacy short positions.
                # They remain readable, but this LONG-only risk gate never
                # approves new management or BUY-to-cover orders for them.
                return self._rejected(
                    assessed_at,
                    "short_positions_not_supported_by_strategy",
                )

            if order.quantity > abs(position_quantity):
                return self._rejected(
                    assessed_at,
                    "reduce_only_order_exceeds_existing_position_quantity",
                )
            # A reduce-only order cannot increase base exposure once its side
            # and quantity are bounded by the signed position above. Do not
            # compare its executable bid/ask notional with the portfolio's
            # last-marked exposure: a normal spread can make a valid close
            # appear larger than that mark and incorrectly reject protection.
            return RiskDecision(
                status=RiskDecisionStatus.APPROVED,
                assessed_at=assessed_at,
                reasons=("reduce_only_order_within_existing_position",),
            )

        reasons: list[str] = []
        if order_notional > self.limits.maximum_order_notional:
            reasons.append("maximum_order_notional_exceeded")
        daily_equity_pnl = snapshot.equity - snapshot.daily_starting_equity
        if daily_equity_pnl <= (
            -snapshot.daily_starting_equity * self.limits.maximum_daily_loss_fraction
        ):
            reasons.append("maximum_daily_loss_reached")
        drawdown_fraction = (snapshot.peak_equity - snapshot.equity) / snapshot.peak_equity
        if drawdown_fraction >= self.limits.maximum_drawdown_fraction:
            reasons.append("maximum_drawdown_reached")
        if snapshot.instrument_exposure == _ZERO and (
            snapshot.open_positions_count >= self.limits.maximum_open_positions
        ):
            reasons.append("maximum_open_positions_reached")
        if (
            snapshot.instrument_exposure + order_notional
            > snapshot.equity * self.limits.maximum_instrument_exposure_fraction
        ):
            reasons.append("maximum_instrument_exposure_exceeded")
        if (
            snapshot.total_exposure + order_notional
            > snapshot.equity * self.limits.maximum_portfolio_exposure_fraction
        ):
            reasons.append("maximum_portfolio_exposure_exceeded")

        if reasons:
            return RiskDecision(
                status=RiskDecisionStatus.REJECTED,
                assessed_at=assessed_at,
                reasons=tuple(reasons),
            )
        return RiskDecision(
            status=RiskDecisionStatus.APPROVED,
            assessed_at=assessed_at,
            reasons=("risk_limits_satisfied",),
        )

    @staticmethod
    def _rejected(assessed_at: datetime, reason: str) -> RiskDecision:
        return RiskDecision(
            status=RiskDecisionStatus.REJECTED,
            assessed_at=assessed_at,
            reasons=(reason,),
        )


__all__ = [
    "MODULE_ID",
    "MODULE_NAME",
    "DECISION_POLICY_VERSION",
    "PredictionError",
    "PredictionInputError",
    "ModelForecastError",
    "PredictionHorizon",
    "PredictionFeatures",
    "ModelForecast",
    "PredictionModel",
    "PredictionConfig",
    "DecisionPolicy",
    "TradeDecision",
    "TradeDecisionEngine",
    "PredictionAssessment",
    "AIPredictionDecisionModule",
    "RiskLimits",
    "PortfolioRiskSnapshot",
    "PortfolioRiskProvider",
    "IndependentRiskManager",
]
