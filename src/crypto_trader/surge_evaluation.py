"""Research-only sudden-surge event and execution-path evaluation.

This module consumes already-created forecasts and completed candles. It does
not train models, mutate registries, read owner stores, or submit orders.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_CEILING, ROUND_DOWN, Decimal
from types import MappingProxyType
from typing import Literal

from .ai_prediction_decision import ModelForecast, PredictionFeatures
from .foundation import Instrument
from .market_intelligence import Candle, _timeframe_duration

_ZERO = Decimal("0")
_ONE = Decimal("1")
_HUNDRED = Decimal("100")
_DEFAULT_SURGE_TARGET = Decimal("0.05")
_DEFAULT_INITIAL_STOP = Decimal("0.06")
_DEFAULT_TRAIL_ACTIVATION = Decimal("0.05")
_DEFAULT_TRAIL_DISTANCE = Decimal("0.02")
_DEFAULT_LATE_ENTRY_FRACTION = Decimal("1") / Decimal("3")
_DEFAULT_SPREAD_FEE_SIDE = Decimal("0.001")
_DEFAULT_SLIPPAGE_BPS_SIDE = Decimal("5")
_DEFAULT_QUOTE_BUDGET = Decimal("100")
_DEFAULT_ECE_BINS = 10
_DEFAULT_EARLY_EVENT_FALSE_ALERT_BUDGET = Decimal("0.1")
_LEGACY_FULL_HORIZON_EVENT_THRESHOLD = Decimal("0.70")
_DEFAULT_ACTIONABLE_ENTRY_EQ_LIMIT = Decimal("1") / Decimal("3")
QT_EARLY_FORECAST_SCHEMA_ID = "q_t_early_forecast_schema_v1"
QT_EARLY_FORECAST_SCHEMA_VERSION = 1
QT_EVENT_EVALUATION_SCHEMA_ID = "q_t_event_evaluation_schema_v2"
QT_EVENT_EVALUATION_SCHEMA_VERSION = 2


DEFAULT_SURGE_HORIZONS: tuple[tuple[str, timedelta], ...] = (
    ("15m", timedelta(minutes=15)),
    ("30m", timedelta(minutes=30)),
    ("1h", timedelta(hours=1)),
    ("4h", timedelta(hours=4)),
    ("8h", timedelta(hours=8)),
    ("12h", timedelta(hours=12)),
    ("18h", timedelta(hours=18)),
    ("24h", timedelta(hours=24)),
)


@dataclass(frozen=True, slots=True)
class SurgeEvaluationConfig:
    """Frozen research assumptions for the sudden-surge harness."""

    base_lookback_bars: int = 12
    quiet_base_max_range_fraction: Decimal = Decimal("0.01")
    surge_target_fraction: Decimal = _DEFAULT_SURGE_TARGET
    initial_stop_fraction: Decimal = _DEFAULT_INITIAL_STOP
    trailing_activation_fraction: Decimal = _DEFAULT_TRAIL_ACTIVATION
    trailing_distance_fraction: Decimal = _DEFAULT_TRAIL_DISTANCE
    late_entry_fraction_of_target: Decimal = _DEFAULT_LATE_ENTRY_FRACTION
    # Legacy row-level/full-horizon threshold. Never reuse this as an early cutoff.
    surge_probability_threshold: Decimal = Decimal("0.70")
    # No primary early-warning alert is emitted until a research cutoff is supplied.
    early_probability_threshold: Decimal | None = None
    fee_rate_per_side: Decimal = _DEFAULT_SPREAD_FEE_SIDE
    slippage_basis_points_per_side: Decimal = _DEFAULT_SLIPPAGE_BPS_SIDE
    quote_budget: Decimal = _DEFAULT_QUOTE_BUDGET
    execution_quote_max_age: timedelta = timedelta(seconds=2)
    market_order_max_lifetime: timedelta = timedelta(seconds=2)

    def __post_init__(self) -> None:
        if (
            isinstance(self.base_lookback_bars, bool)
            or not isinstance(self.base_lookback_bars, int)
            or self.base_lookback_bars < 1
        ):
            raise ValueError("base_lookback_bars must be a positive integer.")
        for name in (
            "quiet_base_max_range_fraction",
            "surge_target_fraction",
            "initial_stop_fraction",
            "trailing_activation_fraction",
            "trailing_distance_fraction",
            "late_entry_fraction_of_target",
            "surge_probability_threshold",
            "fee_rate_per_side",
            "slippage_basis_points_per_side",
            "quote_budget",
        ):
            value = getattr(self, name)
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ValueError(f"{name} must be a finite Decimal.")
        if not _ZERO < self.quiet_base_max_range_fraction < _ONE:
            raise ValueError("quiet_base_max_range_fraction must be in (0, 1).")
        if not _ZERO < self.surge_target_fraction < _ONE:
            raise ValueError("surge_target_fraction must be in (0, 1).")
        for name in (
            "initial_stop_fraction",
            "trailing_activation_fraction",
            "trailing_distance_fraction",
        ):
            if not _ZERO < getattr(self, name) < _ONE:
                raise ValueError(f"{name} must be in (0, 1).")
        if not _ZERO < self.late_entry_fraction_of_target <= _ONE:
            raise ValueError("late_entry_fraction_of_target must be in (0, 1].")
        if not _ZERO <= self.surge_probability_threshold <= _ONE:
            raise ValueError("surge_probability_threshold must be in [0, 1].")
        if self.early_probability_threshold is not None and (
            not isinstance(self.early_probability_threshold, Decimal)
            or not self.early_probability_threshold.is_finite()
            or self.early_probability_threshold < Decimal("0.01")
            or self.early_probability_threshold > _ONE
            or self.early_probability_threshold == _LEGACY_FULL_HORIZON_EVENT_THRESHOLD
            or self.early_probability_threshold * Decimal("100")
            != (self.early_probability_threshold * Decimal("100")).to_integral_value()
        ):
            raise ValueError(
                "early_probability_threshold must be None or a frozen hundredth-step "
                "Decimal in [0.01, 1], excluding legacy 0.70."
            )
        if not _ZERO <= self.fee_rate_per_side < Decimal("0.10"):
            raise ValueError("fee_rate_per_side must be in [0, 0.10).")
        if not _ZERO <= self.slippage_basis_points_per_side < Decimal("10000"):
            raise ValueError("slippage_basis_points_per_side must be in [0, 10000).")
        if self.quote_budget <= _ZERO:
            raise ValueError("quote_budget must be positive.")
        if (
            not isinstance(self.execution_quote_max_age, timedelta)
            or self.execution_quote_max_age <= timedelta(0)
        ):
            raise ValueError("execution_quote_max_age must be a positive timedelta.")
        if (
            not isinstance(self.market_order_max_lifetime, timedelta)
            or self.market_order_max_lifetime <= timedelta(0)
        ):
            raise ValueError("market_order_max_lifetime must be a positive timedelta.")


@dataclass(frozen=True, slots=True)
class SurgeForecastObservation:
    """One model forecast paired with its exact point-in-time feature vector."""

    features: PredictionFeatures
    forecast: ModelForecast

    def __post_init__(self) -> None:
        if self.features.as_of.tzinfo is None or self.features.as_of.utcoffset() is None:
            raise ValueError("Feature timestamp must be timezone-aware.")
        if self.forecast.generated_at < self.features.as_of:
            raise ValueError("Forecast cannot precede its feature timestamp.")
        if self.forecast.training_data_cutoff >= self.features.as_of:
            raise ValueError("Training cutoff must precede the evaluated feature timestamp.")
        if self.forecast.surge_probability < _ZERO or self.forecast.surge_probability > _ONE:
            raise ValueError("surge_probability must be in [0, 1].")

    @property
    def spread_percent(self) -> Decimal | None:
        """Return only a spread attached to the point-in-time feature row."""
        value = self.features.spread_percent
        if value is None:
            value = self.features.additional_features.get("execution.spread_percent")
        if value is None:
            value = self.features.additional_features.get("spot_flow.spread_percent")
        if value is not None and (
            not isinstance(value, Decimal) or not value.is_finite() or value < _ZERO
        ):
            raise ValueError("feature-time spread must be a finite non-negative Decimal.")
        return value


@dataclass(frozen=True, slots=True)
class SurgeSymbolSeries:
    """Completed candles and already-generated forecasts for one Spot instrument."""

    instrument: Instrument
    timeframe: str
    candles: tuple[Candle, ...]
    forecasts: tuple[SurgeForecastObservation, ...]
    unseen_instrument: bool = False
    early_forecasts: tuple[QTEarlyForecastObservation, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "candles", tuple(self.candles))
        object.__setattr__(self, "forecasts", tuple(self.forecasts))
        object.__setattr__(self, "early_forecasts", tuple(self.early_forecasts))
        if self.instrument.product_type != "spot":
            raise ValueError("The surge evaluation harness accepts Spot instruments only.")
        if not self.instrument.supports_long:
            raise ValueError("The surge evaluation harness requires LONG-capable Spot.")
        if not self.candles:
            raise ValueError("Each symbol series requires completed candles.")
        if any(
            candle.instrument != self.instrument or candle.timeframe != self.timeframe
            for candle in self.candles
        ):
            raise ValueError("Every candle must match its series instrument and timeframe.")
        if any(
            item.features.instrument != self.instrument
            or item.features.timeframe != self.timeframe
            for item in self.forecasts
        ):
            raise ValueError("Every forecast feature must match its series instrument/timeframe.")
        if any(
            not isinstance(point, QTEarlyForecastObservation)
            or point.observation.features.instrument != self.instrument
            or point.observation.features.timeframe != self.timeframe
            for point in self.early_forecasts
        ):
            raise ValueError(
                "Every Q_t early forecast must match its series instrument/timeframe."
            )
        if not isinstance(self.unseen_instrument, bool):
            raise ValueError("unseen_instrument must be boolean.")


@dataclass(frozen=True, slots=True)
class SurgeEvaluationObservation:
    """One eligible forecast row with event, execution and comparator outcomes."""

    instrument_key: str
    symbol: str
    timeframe: str
    horizon: str
    feature_as_of: datetime
    signal_price: Decimal
    base_low_time: datetime
    surge_probability: Decimal
    calibrated: bool
    unseen_instrument: bool
    actual_surge: bool
    early_surge: bool
    model_signal: bool
    naive_breakout: bool
    base_low: Decimal
    base_high: Decimal
    event_high: Decimal
    raw_entry_open: Decimal
    raw_exit_price: Decimal
    effective_entry_price: Decimal | None
    effective_exit_price: Decimal | None
    net_return: Decimal | None
    buy_hold_net_return: Decimal | None
    entry_low_quality: Decimal | None
    capture_ratio: Decimal | None
    exit_giveback: Decimal | None
    maximum_adverse_excursion: Decimal | None
    lead_time_seconds: Decimal | None
    entry_cost_fraction_of_move: Decimal | None
    execution_unavailable_reason: str | None


@dataclass(frozen=True, slots=True)
class SurgeEvaluationMetrics:
    """Aggregate metrics for one horizon, symbol, day or instrument cohort."""

    sample_count: int
    actual_surge_count: int
    early_surge_count: int
    model_signal_count: int
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: Decimal | None
    recall: Decimal | None
    false_alarms_per_full_universe_scan: Decimal | None
    false_alarms_per_symbol_day: Decimal | None
    brier_score: Decimal | None
    expected_calibration_error: Decimal | None
    selected_signal_spread_coverage: Decimal | None
    after_cost_expectancy_per_signal: Decimal | None
    sequential_signal_max_drawdown: Decimal | None
    mean_entry_low_quality: Decimal | None
    mean_capture_ratio: Decimal | None
    mean_exit_giveback: Decimal | None
    mean_maximum_adverse_excursion: Decimal | None
    median_lead_time_seconds: Decimal | None
    mean_entry_cost_fraction_of_move: Decimal | None
    naive_breakout_count: int
    naive_breakout_precision: Decimal | None
    naive_breakout_recall: Decimal | None
    naive_breakout_after_cost_expectancy: Decimal | None
    buy_and_hold_after_cost_mean_return: Decimal | None


@dataclass(frozen=True, slots=True)
class SurgeEvaluationReport:
    """Immutable evaluation report, including horizon and generalisation slices."""

    observations: tuple[SurgeEvaluationObservation, ...]
    overall: SurgeEvaluationMetrics
    by_horizon: Mapping[str, SurgeEvaluationMetrics]
    by_symbol: Mapping[str, SurgeEvaluationMetrics]
    by_utc_day: Mapping[str, SurgeEvaluationMetrics]
    unseen_instruments: SurgeEvaluationMetrics
    complete_scans_by_horizon: Mapping[str, int]
    exclusions: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class _ExecutionResult:
    effective_entry_price: Decimal
    effective_exit_price: Decimal
    net_return: Decimal


@dataclass(frozen=True, slots=True)
class _SurgeWindow:
    feature_time: datetime
    feature_candle: Candle
    future: tuple[Candle, ...]
    horizon_name: str
    base_low: Decimal
    base_high: Decimal
    base_low_time: datetime


@dataclass(frozen=True, slots=True)
class _ExecutionMetrics:
    execution: _ExecutionResult | None
    buy_hold: _ExecutionResult | None
    unavailable_reason: str | None
    entry_low_quality: Decimal | None
    capture_ratio: Decimal | None
    exit_giveback: Decimal | None
    maximum_adverse_excursion: Decimal | None
    lead_time_seconds: Decimal
    entry_cost_fraction_of_move: Decimal | None


@dataclass(frozen=True, slots=True)
class FourStateSurgeProbabilities:
    """One coherent conditional distribution for the four mutually exclusive outcomes."""

    early_target: Decimal
    late_target: Decimal
    stop_first: Decimal
    no_event: Decimal

    def __post_init__(self) -> None:
        values = (
            self.early_target,
            self.late_target,
            self.stop_first,
            self.no_event,
        )
        if any(not isinstance(value, Decimal) or not value.is_finite() for value in values):
            raise ValueError("Four-state probabilities must be finite Decimals.")
        if any(value < _ZERO or value > _ONE for value in values):
            raise ValueError("Four-state probabilities must be in [0, 1].")
        if sum(values, _ZERO) != _ONE:
            raise ValueError("Four-state probabilities must sum exactly to one.")

    @property
    def early_probability(self) -> Decimal:
        return self.early_target

    @property
    def any_surge_probability(self) -> Decimal:
        return self.early_target + self.late_target


def _qt_feature_row_id(
    instrument: Instrument,
    timeframe: str,
    horizon_name: str,
    feature_as_of: datetime,
) -> str:
    instrument_key = "|".join(
        (
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol,
        )
    )
    return "|".join((instrument_key, timeframe, horizon_name, feature_as_of.isoformat()))


@dataclass(frozen=True, slots=True)
class QTEarlyForecastObservation:
    """Versioned research forecast with explicit downstream availability time."""

    observation: SurgeForecastObservation
    feature_row_id: str
    feature_available_at: datetime
    inference_started_at: datetime | None
    inference_completed_at: datetime | None
    forecast_available_at: datetime
    first_future_candle_open_at: datetime
    horizon_name: str
    horizon_duration: timedelta
    tau_id: str
    tau: timedelta
    probabilities: FourStateSurgeProbabilities
    schema_id: str = QT_EARLY_FORECAST_SCHEMA_ID
    schema_version: int = QT_EARLY_FORECAST_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if (
            type(self.schema_version) is not int
            or self.schema_version != QT_EARLY_FORECAST_SCHEMA_VERSION
        ):
            raise ValueError("Unsupported Q_t early-forecast schema version.")
        if self.schema_id != QT_EARLY_FORECAST_SCHEMA_ID:
            raise ValueError("Unsupported Q_t early-forecast schema identity.")
        if not isinstance(self.observation, SurgeForecastObservation):
            raise ValueError("Q_t early forecast requires its immutable source observation.")
        if not isinstance(self.probabilities, FourStateSurgeProbabilities):
            raise ValueError("Q_t early forecast requires four-state probabilities.")

        features = self.observation.features
        forecast = self.observation.forecast
        if self.probabilities.any_surge_probability != forecast.surge_probability:
            raise ValueError(
                "Four-state p(early)+p(late) must match the source full-surge probability."
            )
        if features.timeframe != "5m":
            raise ValueError("Q_t early forecasts require the fixed 5m timeframe.")
        if (
            self.horizon_name != forecast.horizon.name
            or self.horizon_duration != forecast.horizon.duration
        ):
            raise ValueError(
                "Q_t early-forecast horizon identity does not match its source forecast."
            )
        if (self.horizon_name, self.horizon_duration) not in DEFAULT_SURGE_HORIZONS:
            raise ValueError("Q_t early-forecast horizon is outside the frozen horizon set.")
        if (
            not isinstance(self.tau_id, str)
            or not self.tau_id
            or "|" in self.tau_id
            or not isinstance(self.tau, timedelta)
            or self.tau <= timedelta(0)
            or self.tau >= self.horizon_duration
        ):
            raise ValueError("Q_t early-forecast H/tau identity is invalid.")

        if not isinstance(self.feature_available_at, datetime):
            raise ValueError("Feature-row availability must be an explicit timestamp.")
        if not isinstance(self.forecast_available_at, datetime):
            raise ValueError("Forecast availability must be an explicit timestamp.")
        if not isinstance(self.first_future_candle_open_at, datetime):
            raise ValueError("First future candle open must be an explicit timestamp.")
        if self.inference_started_at is not None and not isinstance(
            self.inference_started_at, datetime
        ):
            raise ValueError("Inference start must be a timezone-aware timestamp.")
        if self.inference_completed_at is not None and not isinstance(
            self.inference_completed_at, datetime
        ):
            raise ValueError("Inference completion must be a timezone-aware timestamp.")

        feature_as_of = _aware_utc(features.as_of)
        feature_available_at = _aware_utc(self.feature_available_at)
        first_future_open = _aware_utc(self.first_future_candle_open_at)
        forecast_available_at = _aware_utc(self.forecast_available_at)
        inference_started_at = (
            _aware_utc(self.inference_started_at)
            if self.inference_started_at is not None
            else None
        )
        inference_completed_at = (
            _aware_utc(self.inference_completed_at)
            if self.inference_completed_at is not None
            else None
        )
        object.__setattr__(self, "feature_available_at", feature_available_at)
        object.__setattr__(self, "first_future_candle_open_at", first_future_open)
        object.__setattr__(self, "forecast_available_at", forecast_available_at)
        object.__setattr__(self, "inference_started_at", inference_started_at)
        object.__setattr__(self, "inference_completed_at", inference_completed_at)

        if feature_available_at < feature_as_of:
            raise ValueError("Feature-row availability cannot precede its event-time cutoff.")
        if first_future_open != feature_as_of + timedelta(milliseconds=1):
            raise ValueError("First future candle open must equal feature_as_of + 1 ms.")
        if forecast_available_at < feature_available_at:
            raise ValueError("Forecast availability cannot precede feature-row availability.")
        if forecast_available_at < _aware_utc(forecast.generated_at):
            raise ValueError("Forecast availability cannot precede model forecast event time.")
        for timestamp_name, timestamp_value in (
            ("inference_started_at", inference_started_at),
            ("inference_completed_at", inference_completed_at),
        ):
            if timestamp_value is not None and timestamp_value < feature_available_at:
                raise ValueError(f"{timestamp_name} cannot precede feature-row availability.")
            if timestamp_value is not None and forecast_available_at < timestamp_value:
                raise ValueError(
                    "Forecast availability cannot precede inference lifecycle timestamps."
                )
        if (
            inference_started_at is not None
            and inference_completed_at is not None
            and inference_completed_at < inference_started_at
        ):
            raise ValueError("Inference completion cannot precede inference start.")
        if (
            inference_completed_at is not None
            and _aware_utc(forecast.generated_at) > inference_completed_at
        ):
            raise ValueError("Model forecast event time cannot follow inference completion.")

        if type(self.feature_row_id) is not str or not self.feature_row_id:
            raise ValueError("Q_t early forecast feature_row_id must be a non-empty string.")
        expected_row_id = _qt_feature_row_id(
            features.instrument,
            features.timeframe,
            self.horizon_name,
            feature_as_of,
        )
        if self.feature_row_id != expected_row_id:
            raise ValueError(
                "Q_t early forecast feature_row_id does not match its exact feature row."
            )

    @property
    def features(self) -> PredictionFeatures:
        return self.observation.features

    @property
    def forecast(self) -> ModelForecast:
        return self.observation.forecast

    @property
    def spread_percent(self) -> Decimal | None:
        return self.observation.spread_percent

    @property
    def feature_as_of(self) -> datetime:
        return _aware_utc(self.features.as_of)

    @property
    def instrument_key(self) -> str:
        return _instrument_key(self.features.instrument)

    @property
    def surge_probability(self) -> Decimal:
        """Preserve the current full-surge score as p(early_target) + p(late_target)."""
        return self.probabilities.any_surge_probability


@dataclass(frozen=True, slots=True)
class SurgeExecutionQuoteEvent:
    """A top-of-book observation paired with a synthetic time at which it may fill."""

    instrument: Instrument
    received_at: datetime
    simulated_fill_at: datetime
    bid_price: Decimal
    ask_price: Decimal
    bid_quantity: Decimal
    ask_quantity: Decimal

    def __post_init__(self) -> None:
        for timestamp_name, timestamp_value in (
            ("received_at", self.received_at),
            ("simulated_fill_at", self.simulated_fill_at),
        ):
            if timestamp_value.tzinfo is None or timestamp_value.utcoffset() is None:
                raise ValueError(f"{timestamp_name} must be timezone-aware.")
        for decimal_name, decimal_value in (
            ("bid_price", self.bid_price),
            ("ask_price", self.ask_price),
            ("bid_quantity", self.bid_quantity),
            ("ask_quantity", self.ask_quantity),
        ):
            if not isinstance(decimal_value, Decimal) or not decimal_value.is_finite():
                raise ValueError(f"{decimal_name} must be a finite Decimal.")


@dataclass(frozen=True, slots=True)
class SurgeExecutionFill:
    """One synthetic fill slice; unit_value includes the single side fee."""

    side: Literal["BUY", "SELL"]
    quote_received_at: datetime
    fill_at: datetime
    price: Decimal
    quantity: Decimal
    fee_paid: Decimal
    unit_value: Decimal


@dataclass(frozen=True, slots=True)
class SurgeOrderExecution:
    """Immutable order replay result; remainder is measured from rounded_quantity."""

    side: Literal["BUY", "SELL"]
    order_submitted_at: datetime
    requested_quantity: Decimal
    rounded_quantity: Decimal
    order_expires_at: datetime
    filled_quantity: Decimal
    unfilled_quantity: Decimal
    fills: tuple[SurgeExecutionFill, ...]
    status: Literal["filled", "partial", "unfilled", "rejected"]
    rejection_reason: str | None
    first_executable_quote_received_at: datetime | None
    average_execution_price: Decimal | None
    average_unit_value: Decimal | None
    total_fees: Decimal


@dataclass(frozen=True, slots=True)
class SurgeExecutionReplay:
    """Point-in-time research replay; not an exchange fill or account-PnL record."""

    instrument_key: str
    horizon: str
    outcome_state: Literal["early_target", "late_target", "stop_first", "no_event"]
    feature_as_of: datetime
    forecast_available_at: datetime
    entry_order_submitted_at: datetime
    entry_cap_per_unit: Decimal
    entry_order: SurgeOrderExecution
    exit_trigger_price: Decimal | None
    exit_trigger_at: datetime | None
    exit_trigger_reason: str | None
    exit_order: SurgeOrderExecution | None
    net_return: Decimal | None

    @property
    def costs_complete(self) -> bool:
        return self.net_return is not None


@dataclass(frozen=True, slots=True)
class SurgeCohortRow:
    """One eligible row from the full feature-time grid, whether or not a forecast exists."""

    row_id: str
    instrument_key: str
    symbol: str
    timeframe: str
    horizon: str
    feature_as_of: datetime
    outcome_start_at: datetime
    outcome_end_at: datetime
    base_low: Decimal
    base_low_time: datetime
    outcome_state: Literal["early_target", "late_target", "stop_first", "no_event"] | None
    unseen_instrument: bool
    q_episode_id: str = ""
    target_touch_at: datetime | None = None
    target_touch_lower_bound_at: datetime | None = None
    target_touch_upper_bound_at: datetime | None = None
    outcome_exclusion_reason: str | None = None
    outcome_finalized_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class SurgeQEpisode:
    """One model-independent run of consecutive eligible completed Q_t rows."""

    q_episode_id: str
    instrument_key: str
    symbol: str
    timeframe: str
    start_feature_as_of: datetime
    end_feature_as_of: datetime
    feature_times: tuple[datetime, ...]
    outcome_finalized_at: datetime | None
    censored_reason: str | None
    unseen_instrument: bool


@dataclass(frozen=True, slots=True)
class SurgeCohortBuildResult:
    rows: tuple[SurgeCohortRow, ...]
    exclusions: Mapping[str, int]
    episodes: tuple[SurgeQEpisode, ...] = ()
    horizons: tuple[tuple[str, timedelta], ...] = ()


@dataclass(frozen=True, slots=True)
class SurgeEventEpisodeResult:
    """One Q episode evaluated separately for a horizon and early-window variant."""

    event_evaluation_id: str
    q_episode_id: str
    instrument_key: str
    symbol: str
    horizon: str
    tau_id: str
    tau: timedelta
    source_row_ids: tuple[str, ...]
    is_early_event: bool
    is_censored: bool
    censor_reason: str | None
    target_time: datetime | None
    target_time_lower_bound: datetime | None
    target_time_upper_bound: datetime | None
    warning_timing_certainty: Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"]
    target_touch_interval_width_seconds: Decimal | None
    first_warning_available_at: datetime | None
    first_warning_feature_as_of: datetime | None
    warning_lead_seconds: Decimal | None
    first_alert_available_at: datetime | None
    false_alert_class: Literal["late_target_only", "stop_first", "no_event"] | None
    legacy_full_horizon_first_alert_available_at: datetime | None
    legacy_full_horizon_detected_early_event: bool
    legacy_full_horizon_false_alert: bool


@dataclass(frozen=True, slots=True)
class SurgeEventVariantMetrics:
    """Event-level metrics for one horizon/window, separate from row-level metrics."""

    horizon: str
    tau_id: str
    tau: timedelta
    eligible_early_event_count: int
    detected_event_count: int
    missed_event_count: int
    event_recall: Decimal | None
    false_alert_episode_count: int | None
    late_target_only_false_alerts: int | None
    stop_first_false_alerts: int | None
    no_event_false_alerts: int | None
    complete_eligible_utc_days: tuple[str, ...]
    false_alert_episodes_per_complete_utc_day: Decimal | None
    eligible_instrument_day_count: int
    false_alert_episodes_per_eligible_instrument_day: Decimal | None
    false_alert_episodes_by_instrument: Mapping[str, int]
    false_alert_rate_by_instrument: Mapping[str, Decimal | None]
    censored_episode_count: int
    warning_timing_early_count: int
    warning_timing_ambiguous_count: int
    warning_timing_late_count: int
    warning_timing_missing_count: int
    target_touch_interval_width_seconds: tuple[Decimal, ...]
    tau_boundary_censored_episode_count: int
    false_alert_budget: Decimal
    meets_false_alert_budget: bool | None
    legacy_full_horizon_0_70_alert_episode_count: int
    legacy_full_horizon_0_70_detected_early_event_count: int
    legacy_full_horizon_0_70_false_alert_episode_count: int | None


@dataclass(frozen=True, slots=True)
class SurgeEventEvaluationReport:
    """Q-episode event metrics; legacy row-level evaluator outputs remain unchanged."""

    episodes: tuple[SurgeEventEpisodeResult, ...]
    by_horizon_window: Mapping[str, SurgeEventVariantMetrics]
    exclusions: Mapping[str, int]
    empty_eligible_cohort: bool


@dataclass(frozen=True, slots=True)
class SurgeEventExecutionResult:
    """One first-alert replay record per physical Q episode and H/tau."""

    event_evaluation_id: str
    execution_replay_id: str | None
    q_episode_id: str
    instrument_key: str
    symbol: str
    horizon: str
    tau_id: str
    tau: timedelta
    source_row_ids: tuple[str, ...]
    selected_source_row_id: str | None
    selected_feature_row_id: str | None
    selected_feature_as_of: datetime | None
    first_warning_available_at: datetime | None
    first_warning_feature_as_of: datetime | None
    first_alert_available_at: datetime | None
    execution_signal_available_at: datetime | None
    selected_alert_kind: (
        Literal["early_warning", "ambiguous_timing", "late_timing", "alert_only"] | None
    )
    target_time_lower_bound: datetime | None
    target_time_upper_bound: datetime | None
    warning_timing_certainty: Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"]
    entry_timing_certainty: Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"]
    naive_breakout_timing_certainty: Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"]
    actionable_entry: bool
    actionable_entry_low_quality: Decimal | None
    warning_lead_seconds: Decimal | None
    base_low: Decimal
    base_low_time: datetime
    event_high: Decimal | None
    is_early_event: bool
    is_censored: bool
    unseen_instrument: bool
    false_alert_class: Literal["late_target_only", "stop_first", "no_event"] | None
    naive_breakout_source_row_id: str | None
    naive_breakout_feature_as_of: datetime | None
    naive_breakout_is_early: bool
    replay: SurgeExecutionReplay | None
    replay_exclusion_reason: str | None
    entry_order_status: Literal["filled", "partial", "unfilled", "rejected"] | None
    exit_order_status: Literal["filled", "partial", "unfilled", "rejected"] | None
    entry_fill_coverage: Decimal | None
    exit_fill_coverage: Decimal | None
    cost_complete: bool
    entry_low_quality: Decimal | None
    capture_ratio: Decimal | None
    exit_giveback: Decimal | None
    maximum_adverse_excursion: Decimal | None
    entry_cost_fraction_of_move: Decimal | None
    net_return: Decimal | None


@dataclass(frozen=True, slots=True)
class SurgeEventExecutionMetrics:
    """Event-aligned alert, fill, cost and exit distributions for one H/tau slice."""

    horizon: str
    tau_id: str
    tau: timedelta
    q_episode_count: int
    eligible_early_event_count: int
    detected_early_event_count: int
    event_recall: Decimal | None
    actionable_entry_count: int
    actionable_entry_recall: Decimal | None
    actionable_entry_low_quality_values: tuple[Decimal, ...]
    median_actionable_entry_low_quality: Decimal | None
    warning_timing_early_count: int
    warning_timing_ambiguous_count: int
    warning_timing_late_count: int
    warning_timing_missing_count: int
    target_touch_interval_width_seconds: tuple[Decimal, ...]
    tau_boundary_censored_episode_count: int
    alerted_episode_count: int
    false_alert_episode_count: int
    complete_eligible_utc_days: tuple[str, ...]
    false_alert_episodes_per_complete_utc_day: Decimal | None
    replay_attempt_count: int
    cost_complete_fill_count: int
    cost_complete_fill_coverage: Decimal | None
    lead_time_seconds: tuple[Decimal, ...]
    median_lead_time_seconds: Decimal | None
    entry_low_quality_values: tuple[Decimal, ...]
    mean_entry_low_quality: Decimal | None
    median_entry_low_quality: Decimal | None
    capture_ratio_values: tuple[Decimal, ...]
    mean_capture_ratio: Decimal | None
    exit_giveback_values: tuple[Decimal, ...]
    mean_exit_giveback: Decimal | None
    maximum_adverse_excursion_values: tuple[Decimal, ...]
    mean_maximum_adverse_excursion: Decimal | None
    entry_cost_fraction_of_move_values: tuple[Decimal, ...]
    mean_entry_cost_fraction_of_move: Decimal | None
    after_cost_net_return_values: tuple[Decimal, ...]
    mean_after_cost_net_return: Decimal | None
    median_after_cost_net_return: Decimal | None
    entry_fill_coverage_values: tuple[Decimal, ...]
    exit_fill_coverage_values: tuple[Decimal, ...]
    entry_order_status_counts: Mapping[str, int]
    exit_order_status_counts: Mapping[str, int]
    exit_trigger_reason_counts: Mapping[str, int]
    replay_exclusion_reasons: Mapping[str, int]
    naive_breakout_episode_count: int
    naive_breakout_detected_early_event_count: int
    naive_breakout_event_recall: Decimal | None
    naive_breakout_false_alert_episode_count: int
    naive_breakout_false_alerts_per_complete_utc_day: Decimal | None


@dataclass(frozen=True, slots=True)
class SurgeEventExecutionReport:
    """One event-level paper replay at most per Q episode/H/tau, with separate slices."""

    events: tuple[SurgeEventExecutionResult, ...]
    by_horizon_window: Mapping[str, SurgeEventExecutionMetrics]
    by_horizon_window_and_instrument_cohort: Mapping[str, SurgeEventExecutionMetrics]
    by_horizon_window_and_false_alert_class: Mapping[str, SurgeEventExecutionMetrics]
    exclusions: Mapping[str, int]
    empty_eligible_cohort: bool


@dataclass(frozen=True, slots=True)
class _EventExecutionSlices:
    early_events: tuple[SurgeEventExecutionResult, ...]
    detected: tuple[SurgeEventExecutionResult, ...]
    actionable: tuple[SurgeEventExecutionResult, ...]
    actionable_eq: tuple[Decimal, ...]
    false_alerts: tuple[SurgeEventExecutionResult, ...]
    alerted: tuple[SurgeEventExecutionResult, ...]
    replayed: tuple[SurgeEventExecutionResult, ...]
    cost_complete: tuple[SurgeEventExecutionResult, ...]
    naive_alerts: tuple[SurgeEventExecutionResult, ...]
    naive_detected: tuple[SurgeEventExecutionResult, ...]
    naive_false_alerts: tuple[SurgeEventExecutionResult, ...]
    timing_counts: Mapping[str, int]
    interval_widths: tuple[Decimal, ...]
    censored_count: int


@dataclass(frozen=True, slots=True)
class SurgeCohortSplit:
    """One frozen row-id-to-partition map shared by all target comparisons."""

    assignments: Mapping[str, str]
    exclusions: Mapping[str, int]
    train_cutoffs_by_horizon: Mapping[str, datetime]
    calibration_cutoffs_by_horizon: Mapping[str, datetime]
    validation_cutoffs_by_horizon: Mapping[str, datetime]


def _duration_seconds(value: timedelta) -> Decimal:
    return (
        Decimal(value.days * 86400 + value.seconds)
        + Decimal(value.microseconds) / Decimal("1000000")
    )


def _instrument_key(instrument: Instrument) -> str:
    return "|".join(
        (
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol,
        )
    )


def _round_price_up(value: Decimal, increment: Decimal) -> Decimal:
    return (value / increment).to_integral_value(rounding=ROUND_CEILING) * increment


def _round_price_down(value: Decimal, increment: Decimal) -> Decimal:
    return (value / increment).to_integral_value(rounding=ROUND_DOWN) * increment


def _round_quantity_down(value: Decimal, increment: Decimal) -> Decimal:
    return (value / increment).to_integral_value(rounding=ROUND_DOWN) * increment


def _is_successful_surge(
    future: Sequence[Candle],
    raw_entry: Decimal,
    config: SurgeEvaluationConfig,
) -> tuple[bool, int | None]:
    """Return whether +5% precedes the fixed stop, with same-candle stop first."""
    target = raw_entry * (_ONE + config.surge_target_fraction)
    stop = raw_entry * (_ONE - config.initial_stop_fraction)
    for index, candle in enumerate(future):
        if candle.open <= stop or candle.low <= stop:
            return False, None
        if candle.high >= target:
            return True, index
    return False, None


def _simulate_long_exit(
    future: Sequence[Candle],
    raw_entry: Decimal,
    config: SurgeEvaluationConfig,
) -> Decimal:
    """Mirror the source LONG stop/trailing path without favourable intrabar order."""
    fixed_stop = raw_entry * (_ONE - config.initial_stop_fraction)
    activation = raw_entry * (_ONE + config.trailing_activation_fraction)
    trailing_stop: Decimal | None = None
    for candle in future:
        if candle.open <= fixed_stop:
            return candle.open
        if candle.low <= fixed_stop:
            return fixed_stop
        if trailing_stop is not None:
            if candle.open <= trailing_stop:
                return candle.open
            if candle.low <= trailing_stop:
                return trailing_stop
        if candle.high >= activation:
            raised_stop = candle.high * (_ONE - config.trailing_distance_fraction)
            trailing_stop = (
                raised_stop if trailing_stop is None else max(trailing_stop, raised_stop)
            )
    return future[-1].close


def _execution_result(
    instrument: Instrument,
    raw_entry: Decimal,
    raw_exit: Decimal,
    spread_percent: Decimal | None,
    config: SurgeEvaluationConfig,
) -> tuple[_ExecutionResult | None, str | None]:
    """Apply point-in-time spread, per-side slippage/fees and exchange filters."""
    if spread_percent is None or spread_percent <= _ZERO:
        return None, "positive_feature_time_spread_unavailable"
    if instrument.price_increment is None or instrument.quantity_increment is None:
        return None, "price_or_quantity_increment_unavailable"
    spread_per_side = spread_percent / _HUNDRED / Decimal("2")
    slippage = config.slippage_basis_points_per_side / Decimal("10000")
    entry_fill = _round_price_up(
        raw_entry * (_ONE + spread_per_side + slippage),
        instrument.price_increment,
    )
    exit_fill = _round_price_down(
        raw_exit * (_ONE - spread_per_side - slippage),
        instrument.price_increment,
    )
    if entry_fill <= _ZERO or exit_fill <= _ZERO:
        return None, "non_positive_rounded_fill_price"
    quantity = _round_quantity_down(
        config.quote_budget / entry_fill,
        instrument.quantity_increment,
    )
    if quantity <= _ZERO:
        return None, "rounded_quantity_is_zero"
    if instrument.min_quantity is not None and quantity < instrument.min_quantity:
        return None, "rounded_quantity_below_minimum"
    entry_notional = entry_fill * quantity
    if instrument.min_notional is not None and entry_notional < instrument.min_notional:
        return None, "rounded_notional_below_minimum"
    entry_cost_per_unit = entry_fill * (_ONE + config.fee_rate_per_side)
    exit_proceeds_per_unit = exit_fill * (_ONE - config.fee_rate_per_side)
    if exit_proceeds_per_unit <= _ZERO:
        return None, "non_positive_net_exit_proceeds"
    net_return = (exit_proceeds_per_unit / entry_cost_per_unit) - _ONE
    return (
        _ExecutionResult(
            effective_entry_price=entry_cost_per_unit,
            effective_exit_price=exit_proceeds_per_unit,
            net_return=net_return,
        ),
        None,
    )


def _resolve_surge_window(
    series: SurgeSymbolSeries,
    point: SurgeForecastObservation,
    candle_index: Mapping[datetime, int],
    config: SurgeEvaluationConfig,
) -> tuple[_SurgeWindow | None, str | None]:
    feature_time = point.features.as_of.astimezone(UTC)
    anchor_index = candle_index.get(feature_time)
    if anchor_index is None:
        return None, "feature_time_not_a_completed_candle"
    if anchor_index < config.base_lookback_bars:
        return None, "insufficient_quiet_base_history"
    bar_duration = _timeframe_duration(series.timeframe)
    horizon_duration = point.forecast.horizon.duration
    if horizon_duration == timedelta(minutes=5):
        return None, "one_bar_5m_horizon_excluded_from_primary_evaluation"
    if dict(DEFAULT_SURGE_HORIZONS).get(point.forecast.horizon.name) != horizon_duration:
        return None, "horizon_not_in_frozen_eight"
    horizon_bars = _duration_seconds(horizon_duration) / _duration_seconds(bar_duration)
    if horizon_bars != horizon_bars.to_integral_value() or horizon_bars <= 0:
        return None, "horizon_not_aligned_to_timeframe"
    future_count = int(horizon_bars)
    future = series.candles[anchor_index + 1 : anchor_index + future_count + 1]
    if len(future) != future_count:
        return None, "incomplete_forward_horizon"
    base = series.candles[anchor_index - config.base_lookback_bars : anchor_index]
    feature_candle = series.candles[anchor_index]
    selected_window = (*base, feature_candle, *future)
    expected_candle_duration = bar_duration - timedelta(milliseconds=1)
    for previous, current in zip(selected_window, selected_window[1:], strict=False):
        if current.open_time - previous.open_time != bar_duration:
            return None, "missing_candle_interval"
    if any(
        candle.close_time - candle.open_time != expected_candle_duration
        for candle in selected_window
    ):
        return None, "invalid_candle_duration"
    if feature_candle.close != point.features.latest_close:
        return None, "feature_close_does_not_match_anchor_candle"
    if future[-1].close_time != feature_time + horizon_duration:
        return None, "forward_horizon_endpoint_mismatch"
    base_low_candle = min(base, key=lambda candle: candle.low)
    base_low = base_low_candle.low
    base_high = max(candle.high for candle in base)
    if (base_high - base_low) / base_low > config.quiet_base_max_range_fraction:
        return None, "quiet_base_range_exceeded"
    late_limit = base_low * (
        _ONE + config.surge_target_fraction * config.late_entry_fraction_of_target
    )
    if feature_candle.close > late_limit:
        return None, "late_entry_refused"
    return (
        _SurgeWindow(
            feature_time=feature_time,
            feature_candle=feature_candle,
            future=tuple(future),
            horizon_name=point.forecast.horizon.name,
            base_low=base_low,
            base_high=base_high,
            base_low_time=base_low_candle.close_time,
        ),
        None,
    )


def _replay_surge_outcome(
    window: _SurgeWindow,
    point: SurgeForecastObservation,
    config: SurgeEvaluationConfig,
) -> tuple[Decimal, bool, bool, Decimal, Decimal]:
    raw_entry = window.future[0].open
    actual_surge, target_index = _is_successful_surge(window.future, raw_entry, config)
    is_early = False
    if target_index is not None:
        target_time = window.future[target_index].close_time
        resolution_seconds = max(
            _ZERO,
            _duration_seconds(target_time - window.future[0].open_time),
        )
        is_early = (
            resolution_seconds
            <= _duration_seconds(point.forecast.horizon.duration) / Decimal("3")
        )
    event_high = max(candle.high for candle in window.future)
    raw_exit = _simulate_long_exit(window.future, raw_entry, config)
    return raw_entry, actual_surge, is_early, event_high, raw_exit


def _execution_metrics(
    series: SurgeSymbolSeries,
    point: SurgeForecastObservation,
    window: _SurgeWindow,
    raw_entry: Decimal,
    actual_surge: bool,
    event_high: Decimal,
    raw_exit: Decimal,
    config: SurgeEvaluationConfig,
) -> _ExecutionMetrics:
    execution, unavailable_reason = _execution_result(
        series.instrument, raw_entry, raw_exit, point.spread_percent, config
    )
    buy_hold, buy_hold_reason = _execution_result(
        series.instrument, raw_entry, window.future[-1].close, point.spread_percent, config
    )
    if unavailable_reason is None:
        unavailable_reason = buy_hold_reason
    effective_entry = execution.effective_entry_price if execution else None
    effective_exit = execution.effective_exit_price if execution else None
    entry_low_quality = (
        (effective_entry - window.base_low) / (event_high - window.base_low)
        if (
            execution is not None
            and effective_entry is not None
            and event_high > window.base_low
        )
        else None
    )
    capture_ratio = (
        (effective_exit - effective_entry) / (event_high - effective_entry)
        if actual_surge and execution is not None
        and effective_entry is not None and effective_exit is not None
        and event_high > effective_entry
        else None
    )
    exit_giveback = (
        (event_high - effective_exit) / (event_high - window.base_low)
        if actual_surge and execution is not None
        and effective_exit is not None and event_high > window.base_low
        else None
    )
    adverse_excursion = (
        max(
            _ZERO,
            (effective_entry - min(candle.low for candle in window.future)) / effective_entry,
        )
        if execution is not None and effective_entry is not None
        else None
    )
    lead_time = _duration_seconds(window.feature_time - window.base_low_time)
    entry_cost_fraction = (
        (effective_entry - raw_entry) / (event_high - window.base_low)
        if execution is not None and effective_entry is not None
        and event_high > window.base_low
        else None
    )
    return _ExecutionMetrics(
        execution=execution,
        buy_hold=buy_hold,
        unavailable_reason=unavailable_reason,
        entry_low_quality=entry_low_quality,
        capture_ratio=capture_ratio,
        exit_giveback=exit_giveback,
        maximum_adverse_excursion=adverse_excursion,
        lead_time_seconds=lead_time,
        entry_cost_fraction_of_move=entry_cost_fraction,
    )


def _build_observation(
    series: SurgeSymbolSeries,
    point: SurgeForecastObservation,
    candle_index: Mapping[datetime, int],
    config: SurgeEvaluationConfig,
) -> tuple[SurgeEvaluationObservation | None, str | None]:
    """Build one eligible row; invalid context is excluded with an explicit reason."""
    window, exclusion = _resolve_surge_window(series, point, candle_index, config)
    if window is None:
        return None, exclusion
    raw_entry, actual_surge, is_early, event_high, raw_exit = _replay_surge_outcome(
        window, point, config
    )
    metrics = _execution_metrics(
        series, point, window, raw_entry, actual_surge, event_high, raw_exit, config
    )
    execution = metrics.execution
    return (
        SurgeEvaluationObservation(
            instrument_key=_instrument_key(series.instrument),
            symbol=series.instrument.symbol,
            timeframe=series.timeframe,
            horizon=window.horizon_name,
            feature_as_of=window.feature_time,
            signal_price=window.feature_candle.close,
            base_low_time=window.base_low_time,
            surge_probability=point.forecast.surge_probability,
            calibrated=point.forecast.calibrated,
            unseen_instrument=series.unseen_instrument,
            actual_surge=actual_surge,
            early_surge=is_early,
            model_signal=(
                point.forecast.calibrated
                and point.forecast.surge_probability >= config.surge_probability_threshold
            ),
            naive_breakout=window.feature_candle.close > window.base_high,
            base_low=window.base_low,
            base_high=window.base_high,
            event_high=event_high,
            raw_entry_open=raw_entry,
            raw_exit_price=raw_exit,
            effective_entry_price=(
                execution.effective_entry_price if execution else None
            ),
            effective_exit_price=(
                execution.effective_exit_price if execution else None
            ),
            net_return=execution.net_return if execution else None,
            buy_hold_net_return=(
                metrics.buy_hold.net_return if metrics.buy_hold else None
            ),
            entry_low_quality=metrics.entry_low_quality,
            capture_ratio=metrics.capture_ratio,
            exit_giveback=metrics.exit_giveback,
            maximum_adverse_excursion=metrics.maximum_adverse_excursion,
            lead_time_seconds=(
                metrics.lead_time_seconds if actual_surge else None
            ),
            entry_cost_fraction_of_move=metrics.entry_cost_fraction_of_move,
            execution_unavailable_reason=metrics.unavailable_reason,
        ),
        None,
    )


def _mean(values: Sequence[Decimal]) -> Decimal | None:
    return sum(values, _ZERO) / Decimal(len(values)) if values else None


def _median(values: Sequence[Decimal]) -> Decimal | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / Decimal("2")


def _ece(rows: Sequence[SurgeEvaluationObservation]) -> Decimal | None:
    if not rows:
        return None
    bins: dict[int, list[SurgeEvaluationObservation]] = defaultdict(list)
    for row in rows:
        bin_index = min(int(row.surge_probability * _DEFAULT_ECE_BINS), _DEFAULT_ECE_BINS - 1)
        bins[bin_index].append(row)
    total = Decimal(len(rows))
    error = _ZERO
    for values in bins.values():
        confidence = sum((item.surge_probability for item in values), _ZERO) / Decimal(len(values))
        frequency = Decimal(sum(item.actual_surge for item in values)) / Decimal(len(values))
        error += (Decimal(len(values)) / total) * abs(confidence - frequency)
    return error


def _sequential_drawdown(returns: Sequence[tuple[datetime, str, Decimal]]) -> Decimal | None:
    if not returns:
        return None
    equity = _ONE
    peak = _ONE
    maximum = _ZERO
    for _timestamp, _key, value in sorted(returns, key=lambda item: (item[0], item[1])):
        equity *= _ONE + value
        peak = max(peak, equity)
        if peak > _ZERO:
            maximum = max(maximum, (peak - equity) / peak)
    return maximum


def _empty_metrics() -> SurgeEvaluationMetrics:
    return SurgeEvaluationMetrics(
        sample_count=0,
        actual_surge_count=0,
        early_surge_count=0,
        model_signal_count=0,
        true_positives=0,
        false_positives=0,
        false_negatives=0,
        precision=None,
        recall=None,
        false_alarms_per_full_universe_scan=None,
        false_alarms_per_symbol_day=None,
        brier_score=None,
        expected_calibration_error=None,
        selected_signal_spread_coverage=None,
        after_cost_expectancy_per_signal=None,
        sequential_signal_max_drawdown=None,
        mean_entry_low_quality=None,
        mean_capture_ratio=None,
        mean_exit_giveback=None,
        mean_maximum_adverse_excursion=None,
        median_lead_time_seconds=None,
        mean_entry_cost_fraction_of_move=None,
        naive_breakout_count=0,
        naive_breakout_precision=None,
        naive_breakout_recall=None,
        naive_breakout_after_cost_expectancy=None,
        buy_and_hold_after_cost_mean_return=None,
    )


def _summarise(
    rows: Sequence[SurgeEvaluationObservation],
    complete_scans: int,
) -> SurgeEvaluationMetrics:
    if not rows:
        return _empty_metrics()
    model_signals = [row for row in rows if row.model_signal]
    true_positives = sum(row.actual_surge for row in model_signals)
    false_positives = len(model_signals) - true_positives
    actual_surge_count = sum(row.actual_surge for row in rows)
    false_negatives = actual_surge_count - true_positives
    symbol_days = len({(row.instrument_key, row.feature_as_of.date()) for row in rows})
    net_selected = [row for row in model_signals if row.net_return is not None]
    spread_coverage = (
        Decimal(len(net_selected)) / Decimal(len(model_signals))
        if model_signals
        else None
    )
    net_expectancy = (
        _mean([row.net_return for row in net_selected if row.net_return is not None])
        if model_signals and len(net_selected) == len(model_signals)
        else None
    )
    drawdown = (
        _sequential_drawdown(
            [
                (row.feature_as_of, row.instrument_key, row.net_return)
                for row in net_selected
                if row.net_return is not None
            ]
        )
        if model_signals and len(net_selected) == len(model_signals)
        else None
    )
    true_positive_rows = [row for row in model_signals if row.actual_surge]
    naive = [row for row in rows if row.naive_breakout]
    naive_tp = sum(row.actual_surge for row in naive)
    naive_net = [row.net_return for row in naive if row.net_return is not None]
    naive_expectancy = (
        _mean(naive_net)
        if naive and len(naive_net) == len(naive)
        else None
    )
    buy_hold_values = [
        row.buy_hold_net_return
        for row in rows
        if row.buy_hold_net_return is not None
    ]
    buy_hold_mean = (
        _mean(buy_hold_values)
        if len(buy_hold_values) == len(rows)
        else None
    )
    return SurgeEvaluationMetrics(
        sample_count=len(rows),
        actual_surge_count=actual_surge_count,
        early_surge_count=sum(row.early_surge for row in rows),
        model_signal_count=len(model_signals),
        true_positives=true_positives,
        false_positives=false_positives,
        false_negatives=false_negatives,
        precision=(
            Decimal(true_positives) / Decimal(len(model_signals))
            if model_signals
            else None
        ),
        recall=(
            Decimal(true_positives) / Decimal(actual_surge_count)
            if actual_surge_count
            else None
        ),
        false_alarms_per_full_universe_scan=(
            Decimal(false_positives) / Decimal(complete_scans)
            if complete_scans
            else None
        ),
        false_alarms_per_symbol_day=(
            Decimal(false_positives) / Decimal(symbol_days)
            if symbol_days
            else None
        ),
        brier_score=(
            _mean(
                [
                    (row.surge_probability - (_ONE if row.actual_surge else _ZERO)) ** 2
                    for row in rows
                ]
            )
        ),
        expected_calibration_error=_ece(rows),
        selected_signal_spread_coverage=spread_coverage,
        after_cost_expectancy_per_signal=net_expectancy,
        sequential_signal_max_drawdown=drawdown,
        mean_entry_low_quality=_mean(
            [
                row.entry_low_quality
                for row in true_positive_rows
                if row.entry_low_quality is not None
            ]
        ),
        mean_capture_ratio=_mean(
            [row.capture_ratio for row in true_positive_rows if row.capture_ratio is not None]
        ),
        mean_exit_giveback=_mean(
            [row.exit_giveback for row in true_positive_rows if row.exit_giveback is not None]
        ),
        mean_maximum_adverse_excursion=_mean(
            [
                row.maximum_adverse_excursion
                for row in true_positive_rows
                if row.maximum_adverse_excursion is not None
            ]
        ),
        median_lead_time_seconds=_median(
            [
                row.lead_time_seconds
                for row in true_positive_rows
                if row.lead_time_seconds is not None
            ]
        ),
        mean_entry_cost_fraction_of_move=_mean(
            [
                row.entry_cost_fraction_of_move
                for row in true_positive_rows
                if row.entry_cost_fraction_of_move is not None
            ]
        ),
        naive_breakout_count=len(naive),
        naive_breakout_precision=(
            Decimal(naive_tp) / Decimal(len(naive)) if naive else None
        ),
        naive_breakout_recall=(
            Decimal(naive_tp) / Decimal(actual_surge_count) if actual_surge_count else None
        ),
        naive_breakout_after_cost_expectancy=naive_expectancy,
        buy_and_hold_after_cost_mean_return=buy_hold_mean,
    )


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Execution timestamps must be timezone-aware.")
    return value.astimezone(UTC)


def _build_order_execution(
    side: Literal["BUY", "SELL"],
    submitted_at: datetime,
    requested_quantity: Decimal,
    rounded_quantity: Decimal,
    fills: Sequence[SurgeExecutionFill],
    rejection_reason: str | None,
    first_quote_at: datetime | None,
    order_expires_at: datetime,
) -> SurgeOrderExecution:
    filled_quantity = sum((fill.quantity for fill in fills), _ZERO)
    total_fees = sum((fill.fee_paid for fill in fills), _ZERO)
    average_price = (
        sum((fill.price * fill.quantity for fill in fills), _ZERO) / filled_quantity
        if filled_quantity > _ZERO
        else None
    )
    average_unit_value = (
        sum((fill.unit_value * fill.quantity for fill in fills), _ZERO) / filled_quantity
        if filled_quantity > _ZERO
        else None
    )
    if rounded_quantity > _ZERO and filled_quantity == rounded_quantity:
        status: Literal["filled", "partial", "unfilled", "rejected"] = "filled"
    elif filled_quantity > _ZERO:
        status = "partial"
    elif rejection_reason in {
        "maximum_entry_unit_cost_exceeded",
        "requested_quantity_below_minimum",
        "requested_notional_below_minimum",
    }:
        status = "rejected"
    else:
        status = "unfilled"
    return SurgeOrderExecution(
        side=side,
        order_submitted_at=submitted_at,
        requested_quantity=requested_quantity,
        rounded_quantity=rounded_quantity,
        order_expires_at=order_expires_at,
        filled_quantity=filled_quantity,
        unfilled_quantity=max(_ZERO, rounded_quantity - filled_quantity),
        fills=tuple(fills),
        status=status,
        rejection_reason=rejection_reason,
        first_executable_quote_received_at=first_quote_at,
        average_execution_price=average_price,
        average_unit_value=average_unit_value,
        total_fees=total_fees,
    )


def simulate_surge_market_order(
    instrument: Instrument,
    side: Literal["BUY", "SELL"],
    quantity: Decimal,
    order_submitted_at: datetime,
    quotes: Sequence[SurgeExecutionQuoteEvent],
    *,
    maximum_entry_unit_cost: Decimal | None = None,
    config: SurgeEvaluationConfig | None = None,
) -> SurgeOrderExecution:
    """Replay a marketable order against time-bounded top-of-book snapshots only.

    A quote is eligible only when it matches the exact instrument, was received
    at/after submission, is no later than its simulated fill time, and is fresh.
    BUYs consume asks and enforce the all-in per-unit cap before recording a
    slice. SELLs consume bids. Any unfilled remainder is cancelled at the
    configured order expiry; no account, ledger, matcher or exchange is touched.
    """
    if side not in ("BUY", "SELL"):
        raise ValueError("side must be BUY or SELL.")
    submitted_at = _aware_utc(order_submitted_at)
    if not isinstance(quantity, Decimal) or not quantity.is_finite() or quantity <= _ZERO:
        raise ValueError("quantity must be a positive finite Decimal.")
    if side == "BUY":
        if (
            not isinstance(maximum_entry_unit_cost, Decimal)
            or not maximum_entry_unit_cost.is_finite()
            or maximum_entry_unit_cost <= _ZERO
        ):
            raise ValueError("A BUY requires a positive finite maximum_entry_unit_cost.")
    elif maximum_entry_unit_cost is not None:
        raise ValueError("A SELL must not use maximum_entry_unit_cost.")

    selected_config = config or SurgeEvaluationConfig()
    order_expires_at = submitted_at + selected_config.market_order_max_lifetime
    price_step = instrument.price_increment
    quantity_step = instrument.quantity_increment
    rounded_quantity = (
        _round_quantity_down(quantity, quantity_step)
        if quantity_step is not None and quantity_step > _ZERO
        else _ZERO
    )
    if (
        price_step is None
        or price_step <= _ZERO
        or quantity_step is None
        or quantity_step <= _ZERO
    ):
        return _build_order_execution(
            side, submitted_at, quantity, _ZERO, (), "exchange_filters_unavailable", None,
            order_expires_at,
        )
    if rounded_quantity <= _ZERO:
        return _build_order_execution(
            side, submitted_at, quantity, rounded_quantity, (), "rounded_quantity_is_zero", None,
            order_expires_at,
        )
    if instrument.min_quantity is not None and rounded_quantity < instrument.min_quantity:
        return _build_order_execution(
            side, submitted_at, quantity, rounded_quantity, (),
            "requested_quantity_below_minimum", None, order_expires_at
        )

    quote_receive_times = [
        _aware_utc(quote.received_at)
        for quote in quotes
        if quote.instrument == instrument
    ]
    if len(set(quote_receive_times)) != len(quote_receive_times):
        raise ValueError(
            "Duplicate quote-observation receive timestamps are not allowed "
            "for one instrument order."
        )

    remaining = rounded_quantity
    fills: list[SurgeExecutionFill] = []
    first_quote_at: datetime | None = None
    rejection_reason: str | None = None
    slippage = selected_config.slippage_basis_points_per_side / Decimal("10000")

    ordered_quotes = sorted(
        quotes, key=lambda quote: (quote.simulated_fill_at, quote.received_at)
    )
    for quote in ordered_quotes:
        if quote.instrument != instrument:
            rejection_reason = "quote_instrument_mismatch"
            continue
        received_at = _aware_utc(quote.received_at)
        fill_at = _aware_utc(quote.simulated_fill_at)
        if received_at < submitted_at or fill_at < submitted_at:
            rejection_reason = "quote_before_order_submission"
            continue
        if received_at > fill_at:
            rejection_reason = "quote_received_after_simulated_fill"
            continue
        if fill_at - received_at > selected_config.execution_quote_max_age:
            rejection_reason = "stale_execution_quote"
            continue
        if fill_at > order_expires_at:
            rejection_reason = "market_order_expired"
            break
        if (
            quote.bid_price <= _ZERO
            or quote.ask_price <= _ZERO
            or quote.bid_price >= quote.ask_price
        ):
            rejection_reason = "invalid_or_crossed_bid_ask"
            continue

        reference_price = quote.ask_price if side == "BUY" else quote.bid_price
        displayed_quantity = quote.ask_quantity if side == "BUY" else quote.bid_quantity
        if displayed_quantity <= _ZERO:
            rejection_reason = "no_executable_displayed_quantity"
            continue
        execution_price = (
            _round_price_up(reference_price * (_ONE + slippage), price_step)
            if side == "BUY"
            else _round_price_down(reference_price * (_ONE - slippage), price_step)
        )
        if execution_price <= _ZERO:
            rejection_reason = "non_positive_rounded_execution_price"
            continue
        if (
            not fills
            and instrument.min_notional is not None
            and execution_price * rounded_quantity < instrument.min_notional
        ):
            rejection_reason = "requested_notional_below_minimum"
            break

        if side == "BUY":
            if maximum_entry_unit_cost is None:
                raise ValueError("A BUY requires maximum_entry_unit_cost.")
            unit_value = execution_price * (_ONE + selected_config.fee_rate_per_side)
            if unit_value > maximum_entry_unit_cost:
                rejection_reason = "maximum_entry_unit_cost_exceeded"
                break
        else:
            unit_value = execution_price * (_ONE - selected_config.fee_rate_per_side)
            if unit_value <= _ZERO:
                rejection_reason = "non_positive_net_sell_proceeds"
                continue

        available_quantity = _round_quantity_down(displayed_quantity, quantity_step)
        fill_quantity = min(remaining, available_quantity)
        fill_quantity = _round_quantity_down(fill_quantity, quantity_step)
        if fill_quantity <= _ZERO:
            rejection_reason = "displayed_quantity_below_lot_step"
            continue
        if first_quote_at is None:
            first_quote_at = received_at
        fee_paid = execution_price * fill_quantity * selected_config.fee_rate_per_side
        fills.append(
            SurgeExecutionFill(
                side=side,
                quote_received_at=received_at,
                fill_at=fill_at,
                price=execution_price,
                quantity=fill_quantity,
                fee_paid=fee_paid,
                unit_value=unit_value,
            )
        )
        remaining -= fill_quantity
        rejection_reason = None
        if remaining <= _ZERO:
            break

    return _build_order_execution(
        side,
        submitted_at,
        quantity,
        rounded_quantity,
        fills,
        rejection_reason,
        first_quote_at,
        order_expires_at,
    )


def _conditional_outcome_state(
    future: Sequence[Candle],
    raw_entry: Decimal,
    horizon: timedelta,
    config: SurgeEvaluationConfig,
) -> Literal["early_target", "late_target", "stop_first", "no_event"]:
    target = raw_entry * (_ONE + config.surge_target_fraction)
    stop = raw_entry * (_ONE - config.initial_stop_fraction)
    early_limit = _duration_seconds(horizon) / Decimal("3")
    for candle in future:
        if candle.open <= stop or candle.low <= stop:
            return "stop_first"
        if candle.high >= target:
            elapsed = _duration_seconds(candle.close_time - future[0].open_time)
            return "early_target" if elapsed <= early_limit else "late_target"
    return "no_event"


def _simulate_long_exit_trigger(
    future: Sequence[Candle],
    raw_entry: Decimal,
    config: SurgeEvaluationConfig,
) -> tuple[Decimal, datetime, str]:
    """Return conservative OHLC stop price and its timestamp upper bound."""
    if not future:
        raise ValueError("An exit path requires at least one complete candle.")
    fixed_stop = raw_entry * (_ONE - config.initial_stop_fraction)
    activation = raw_entry * (_ONE + config.trailing_activation_fraction)
    trailing_stop: Decimal | None = None
    for candle in future:
        if candle.open <= fixed_stop:
            return candle.open, candle.open_time, "initial_stop_gap"
        if candle.low <= fixed_stop:
            return fixed_stop, candle.close_time, "initial_stop_touch"
        if trailing_stop is not None:
            if candle.open <= trailing_stop:
                return candle.open, candle.open_time, "trailing_stop_gap"
            if candle.low <= trailing_stop:
                return trailing_stop, candle.close_time, "trailing_stop_touch"
        if candle.high >= activation:
            raised_stop = candle.high * (_ONE - config.trailing_distance_fraction)
            trailing_stop = (
                raised_stop if trailing_stop is None else max(trailing_stop, raised_stop)
            )
    last = future[-1]
    return last.close, last.close_time, "horizon_close"


def _require_conditional_evaluator_config(config: SurgeEvaluationConfig) -> None:
    frozen = (
        config.base_lookback_bars == 12
        and config.quiet_base_max_range_fraction == Decimal("0.01")
        and config.surge_target_fraction == Decimal("0.05")
        and config.initial_stop_fraction == Decimal("0.06")
        and config.trailing_activation_fraction == Decimal("0.05")
        and config.trailing_distance_fraction == Decimal("0.02")
        and config.late_entry_fraction_of_target == Decimal("1") / Decimal("3")
        and config.fee_rate_per_side == Decimal("0.001")
        and config.slippage_basis_points_per_side == Decimal("5")
        and config.market_order_max_lifetime == timedelta(seconds=2)
    )
    if not frozen:
        raise ValueError("The conditional research evaluator uses the frozen #342 assumptions.")


def simulate_surge_execution_path(
    series: SurgeSymbolSeries,
    point: QTEarlyForecastObservation,
    entry_quantity: Decimal,
    entry_quotes: Sequence[SurgeExecutionQuoteEvent],
    exit_quotes: Sequence[SurgeExecutionQuoteEvent],
    config: SurgeEvaluationConfig | None = None,
) -> tuple[SurgeExecutionReplay | None, str | None]:
    """Replay one eligible forecast through timestamped BUY asks and SELL bids."""
    selected_config = config or SurgeEvaluationConfig()
    _require_conditional_evaluator_config(selected_config)
    if series.timeframe != "5m":
        return None, "non_5m_feature_timeframe"
    candle_index = {
        _aware_utc(candle.close_time): index
        for index, candle in enumerate(series.candles)
    }
    if not isinstance(point, QTEarlyForecastObservation):
        raise ValueError("Execution replay requires explicit Q_t forecast availability.")
    if (
        point.observation.features.instrument != series.instrument
        or point.observation.features.timeframe != series.timeframe
    ):
        return None, "forecast_series_identity_mismatch"
    window, exclusion = _resolve_surge_window(
        series, point.observation, candle_index, selected_config
    )
    if window is None:
        return None, exclusion
    if _aware_utc(window.future[0].open_time) != point.first_future_candle_open_at:
        return None, "first_future_candle_open_mismatch"
    raw_entry = window.future[0].open
    outcome_state = _conditional_outcome_state(
        window.future, raw_entry, point.forecast.horizon.duration, selected_config
    )
    forecast_available_at = _aware_utc(point.forecast_available_at)
    entry_submitted_at = max(
        forecast_available_at,
        _aware_utc(point.first_future_candle_open_at),
    )
    entry_cap = window.base_low * (
        _ONE + selected_config.surge_target_fraction * selected_config.late_entry_fraction_of_target
    )
    horizon_end = _aware_utc(window.future[-1].close_time)
    entry_quotes_in_horizon = tuple(
        quote for quote in entry_quotes
        if _aware_utc(quote.simulated_fill_at) <= horizon_end
    )
    entry_order = simulate_surge_market_order(
        series.instrument,
        "BUY",
        entry_quantity,
        entry_submitted_at,
        entry_quotes_in_horizon,
        maximum_entry_unit_cost=entry_cap,
        config=selected_config,
    )

    if entry_order.filled_quantity <= _ZERO or entry_order.average_execution_price is None:
        return (
            SurgeExecutionReplay(
                instrument_key=_instrument_key(series.instrument),
                horizon=window.horizon_name,
                outcome_state=outcome_state,
                feature_as_of=window.feature_time,
                forecast_available_at=forecast_available_at,
                entry_order_submitted_at=entry_submitted_at,
                entry_cap_per_unit=entry_cap,
                entry_order=entry_order,
                exit_trigger_price=None,
                exit_trigger_at=None,
                exit_trigger_reason=None,
                exit_order=None,
                net_return=None,
            ),
            None,
        )

    latest_entry_fill = max(fill.fill_at for fill in entry_order.fills)
    exit_candles = tuple(
        candle for candle in window.future
        if _aware_utc(candle.open_time) >= latest_entry_fill
    )
    if not exit_candles:
        return (
            SurgeExecutionReplay(
                instrument_key=_instrument_key(series.instrument),
                horizon=window.horizon_name,
                outcome_state=outcome_state,
                feature_as_of=window.feature_time,
                forecast_available_at=forecast_available_at,
                entry_order_submitted_at=entry_submitted_at,
                entry_cap_per_unit=entry_cap,
                entry_order=entry_order,
                exit_trigger_price=None,
                exit_trigger_at=None,
                exit_trigger_reason="no_complete_candle_after_entry_fill",
                exit_order=None,
                net_return=None,
            ),
            None,
        )

    trigger_price, trigger_at, trigger_reason = _simulate_long_exit_trigger(
        exit_candles, entry_order.average_execution_price, selected_config
    )
    exit_quotes_in_horizon = tuple(
        quote for quote in exit_quotes
        if _aware_utc(quote.simulated_fill_at) <= horizon_end
    )
    exit_order = simulate_surge_market_order(
        series.instrument,
        "SELL",
        entry_order.filled_quantity,
        trigger_at,
        exit_quotes_in_horizon,
        config=selected_config,
    )
    net_return = None
    if (
        entry_order.status == "filled"
        and exit_order.status == "filled"
        and exit_order.filled_quantity == entry_order.filled_quantity
        and entry_order.average_unit_value is not None
        and exit_order.average_unit_value is not None
        and entry_order.average_unit_value > _ZERO
    ):
        net_return = (exit_order.average_unit_value / entry_order.average_unit_value) - _ONE
    return (
        SurgeExecutionReplay(
            instrument_key=_instrument_key(series.instrument),
            horizon=window.horizon_name,
            outcome_state=outcome_state,
            feature_as_of=window.feature_time,
            forecast_available_at=forecast_available_at,
            entry_order_submitted_at=entry_submitted_at,
            entry_cap_per_unit=entry_cap,
            entry_order=entry_order,
            exit_trigger_price=trigger_price,
            exit_trigger_at=trigger_at,
            exit_trigger_reason=trigger_reason,
            exit_order=exit_order,
            net_return=net_return,
        ),
        None,
    )


def _cohort_base_exclusion(
    base: Sequence[Candle],
    feature_candle: Candle,
    config: SurgeEvaluationConfig,
) -> tuple[Decimal | None, datetime | None, str | None]:
    if len(base) != 12:
        return None, None, "insufficient_quiet_base_history"
    selected = (*base, feature_candle)
    bar_duration = timedelta(minutes=5)
    if any(
        current.open_time - previous.open_time != bar_duration
        for previous, current in zip(selected, selected[1:], strict=False)
    ):
        return None, None, "missing_candle_interval"
    expected_duration = bar_duration - timedelta(milliseconds=1)
    if any(
        candle.close_time - candle.open_time != expected_duration
        for candle in selected
    ):
        return None, None, "invalid_candle_duration"
    base_low_candle = min(base, key=lambda candle: candle.low)
    base_low = base_low_candle.low
    base_high = max(candle.high for candle in base)
    if base_low <= _ZERO:
        return None, None, "invalid_base_low"
    if (base_high - base_low) / base_low > config.quiet_base_max_range_fraction:
        return None, None, "quiet_base_range_exceeded"
    close_limit = base_low * (
        _ONE + config.surge_target_fraction * config.late_entry_fraction_of_target
    )
    if feature_candle.close > close_limit:
        return None, None, "late_entry_refused"
    return base_low, base_low_candle.close_time, None


def _conditional_future_window(
    series: SurgeSymbolSeries,
    feature_index: int,
    horizon_duration: timedelta,
) -> tuple[tuple[Candle, ...] | None, str | None]:
    """Return a complete contiguous future path, or its explicit exclusion reason."""
    bar_duration = timedelta(minutes=5)
    horizon_bars = _duration_seconds(horizon_duration) / _duration_seconds(bar_duration)
    if horizon_bars != horizon_bars.to_integral_value():
        return None, "horizon_not_aligned_to_timeframe"
    future_count = int(horizon_bars)
    future = series.candles[feature_index + 1:feature_index + future_count + 1]
    if len(future) != future_count:
        return None, "incomplete_forward_horizon"
    selected_window = (series.candles[feature_index], *future)
    if any(
        current.open_time - previous.open_time != bar_duration
        for previous, current in zip(selected_window, selected_window[1:], strict=False)
    ):
        return None, "missing_forward_candle_interval"
    expected_duration = bar_duration - timedelta(milliseconds=1)
    if any(
        candle.close_time - candle.open_time != expected_duration
        for candle in future
    ):
        return None, "invalid_forward_candle_duration"
    if _aware_utc(future[-1].close_time) != (
        _aware_utc(series.candles[feature_index].close_time) + horizon_duration
    ):
        return None, "forward_horizon_endpoint_mismatch"
    return tuple(future), None


def _conditional_outcome_details(
    future: Sequence[Candle],
    raw_entry: Decimal,
    horizon: timedelta,
    config: SurgeEvaluationConfig,
) -> tuple[
    Literal["early_target", "late_target", "stop_first", "no_event"] | None,
    datetime | None,
    datetime | None,
    datetime,
    str | None,
]:
    """Return four-state outcome and interval-censored target time, preserving stop-first."""
    if not future:
        raise ValueError("A conditional outcome requires a complete future path.")
    target = raw_entry * (_ONE + config.surge_target_fraction)
    stop = raw_entry * (_ONE - config.initial_stop_fraction)
    tau_deadline = _aware_utc(future[0].open_time) + horizon / 3
    for candle in future:
        opened = _aware_utc(candle.open_time)
        closed = _aware_utc(candle.close_time)
        if candle.open <= stop or candle.low <= stop:
            return "stop_first", None, None, closed, None
        if candle.high >= target:
            lower = opened
            upper = opened if candle.open >= target else closed
            if upper <= tau_deadline:
                return "early_target", lower, upper, closed, None
            if lower > tau_deadline:
                return "late_target", lower, upper, closed, None
            return (
                None,
                lower,
                upper,
                closed,
                "target_touch_time_overlaps_horizon_third_boundary",
            )
    return "no_event", None, None, _aware_utc(future[-1].close_time), None


def _q_episode_identifier(instrument: Instrument, feature_as_of: datetime) -> str:
    """Stable identity from exact instrument provenance, timeframe and episode start."""
    payload = "\x1f".join(
        (
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol,
            "5m",
            _aware_utc(feature_as_of).isoformat(),
        )
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _reset_base_is_valid(
    base: Sequence[Candle],
    *,
    prior_finalized_at: datetime,
    prior_episode_end_as_of: datetime,
    config: SurgeEvaluationConfig,
) -> bool:
    """Require twelve clean 5m reset bars wholly after prior outcomes and episode."""
    if len(base) != 12:
        return False
    bar_duration = timedelta(minutes=5)
    expected_duration = bar_duration - timedelta(milliseconds=1)
    if any(
        current.open_time - previous.open_time != bar_duration
        for previous, current in zip(base, base[1:], strict=False)
    ):
        return False
    if any(
        candle.close_time - candle.open_time != expected_duration
        for candle in base
    ):
        return False
    boundary = max(prior_finalized_at, prior_episode_end_as_of)
    if any(_aware_utc(candle.open_time) <= boundary for candle in base):
        return False
    base_low = min(candle.low for candle in base)
    base_high = max(candle.high for candle in base)
    return (
        base_low > _ZERO
        and (base_high - base_low) / base_low <= config.quiet_base_max_range_fraction
    )


def _collect_q_episodes_for_series(
    series: SurgeSymbolSeries,
    *,
    q_rows: Mapping[int, tuple[Decimal, datetime]],
    horizons: Sequence[tuple[str, timedelta]],
    config: SurgeEvaluationConfig,
) -> tuple[tuple[SurgeQEpisode, ...], Mapping[int, str], Mapping[int, str]]:
    """Segment full-grid Q rows and enforce the all-row/all-horizon re-arm rule."""
    episodes: list[SurgeQEpisode] = []
    episode_by_index: dict[int, str] = {}
    rearm_exclusions: dict[int, str] = {}
    active_indices: list[int] = []

    def finish_active_episode() -> None:
        if not active_indices:
            return
        feature_times = tuple(
            _aware_utc(series.candles[index].close_time) for index in active_indices
        )
        latest_finalisation: datetime | None = None
        censored_reason: str | None = None
        for feature_index in active_indices:
            for _horizon_name, horizon_duration in horizons:
                future, reason = _conditional_future_window(
                    series, feature_index, horizon_duration
                )
                if future is None:
                    censored_reason = reason or "incomplete_forward_horizon"
                    break
                (
                    _state, _target_lower, _target_upper, finalised_at, _exclusion
                ) = _conditional_outcome_details(
                    future, future[0].open, horizon_duration, config
                )
                if latest_finalisation is None or finalised_at > latest_finalisation:
                    latest_finalisation = finalised_at
            if censored_reason is not None:
                break
        episode_id = _q_episode_identifier(
            series.instrument, feature_times[0]
        )
        episode = SurgeQEpisode(
            q_episode_id=episode_id,
            instrument_key=_instrument_key(series.instrument),
            symbol=series.instrument.symbol,
            timeframe="5m",
            start_feature_as_of=feature_times[0],
            end_feature_as_of=feature_times[-1],
            feature_times=feature_times,
            outcome_finalized_at=(
                None if censored_reason is not None else latest_finalisation
            ),
            censored_reason=censored_reason,
            unseen_instrument=series.unseen_instrument,
        )
        episodes.append(episode)
        for index in active_indices:
            episode_by_index[index] = episode_id
        active_indices.clear()

    for feature_index in range(12, len(series.candles)):
        is_q_row = feature_index in q_rows
        if active_indices and (
            not is_q_row or feature_index != active_indices[-1] + 1
        ):
            finish_active_episode()
        if not is_q_row:
            continue
        if active_indices:
            active_indices.append(feature_index)
            continue
        if episodes:
            prior_episode = episodes[-1]
            if prior_episode.outcome_finalized_at is None:
                rearm_exclusions[feature_index] = "prior_episode_outcome_unresolved"
                continue
            reset_base = series.candles[feature_index - 12:feature_index]
            if not _reset_base_is_valid(
                reset_base,
                prior_finalized_at=prior_episode.outcome_finalized_at,
                prior_episode_end_as_of=prior_episode.end_feature_as_of,
                config=config,
            ):
                rearm_exclusions[feature_index] = "rearm_reset_bars_not_satisfied"
                continue
        active_indices.append(feature_index)

    finish_active_episode()
    return (
        tuple(episodes),
        MappingProxyType(episode_by_index),
        MappingProxyType(rearm_exclusions),
    )


def build_surge_conditional_cohort(
    series: Sequence[SurgeSymbolSeries],
    *,
    horizons: Sequence[tuple[str, timedelta]] = DEFAULT_SURGE_HORIZONS,
    config: SurgeEvaluationConfig | None = None,
) -> SurgeCohortBuildResult:
    """Build Q_t rows and stable Q episodes from the full completed 5m feature grid."""
    selected_config = config or SurgeEvaluationConfig()
    _require_conditional_evaluator_config(selected_config)
    if not horizons or any(
        (name, duration) not in DEFAULT_SURGE_HORIZONS
        for name, duration in horizons
    ):
        raise ValueError("Only the frozen eight surge horizons are supported.")
    if len(set(horizons)) != len(horizons):
        raise ValueError("Cohort horizons must be unique.")
    if not series:
        return SurgeCohortBuildResult(
            rows=(),
            exclusions=MappingProxyType({"empty_approved_cohort": 1}),
            episodes=(),
            horizons=tuple(horizons),
        )
    keys = [_instrument_key(item.instrument) for item in series]
    if len(set(keys)) != len(keys):
        raise ValueError("A conditional cohort cannot contain duplicate instruments.")

    rows: list[SurgeCohortRow] = []
    episodes: list[SurgeQEpisode] = []
    exclusions: dict[str, int] = defaultdict(int)
    for item in series:
        if item.timeframe != "5m":
            exclusions["non_5m_feature_timeframe"] += max(1, len(item.candles)) * len(horizons)
            continue
        candle_opens = [candle.open_time for candle in item.candles]
        if any(right <= left for left, right in zip(candle_opens, candle_opens[1:], strict=False)):
            raise ValueError("Candle open timestamps must be strictly increasing.")

        q_rows: dict[int, tuple[Decimal, datetime]] = {}
        q_reasons: dict[int, str] = {}
        for feature_index, feature_candle in enumerate(item.candles):
            if feature_index < 12:
                q_reasons[feature_index] = "insufficient_quiet_base_history"
                continue
            base = item.candles[feature_index - 12:feature_index]
            base_low, base_low_time, reason = _cohort_base_exclusion(
                base, feature_candle, selected_config
            )
            if reason is not None or base_low is None or base_low_time is None:
                q_reasons[feature_index] = reason or "invalid_quiet_base"
                continue
            q_rows[feature_index] = (base_low, base_low_time)

        item_episodes, episode_by_index, rearm_exclusions = _collect_q_episodes_for_series(
            item,
            q_rows=q_rows,
            horizons=horizons,
            config=selected_config,
        )
        episodes.extend(item_episodes)

        for feature_index, feature_candle in enumerate(item.candles):
            if feature_index not in q_rows:
                exclusions[q_reasons.get(feature_index, "invalid_quiet_base")] += len(horizons)
                continue
            q_episode_id = episode_by_index.get(feature_index)
            if q_episode_id is None:
                exclusions[
                    rearm_exclusions.get(feature_index, "rearm_reset_bars_not_satisfied")
                ] += len(horizons)
                continue
            base_low, base_low_time = q_rows[feature_index]
            for horizon_name, horizon_duration in horizons:
                future, reason = _conditional_future_window(
                    item, feature_index, horizon_duration
                )
                if future is None:
                    exclusions[reason or "incomplete_forward_horizon"] += 1
                    continue
                (
                    outcome_state, target_lower, target_upper,
                    finalised_at, outcome_exclusion,
                ) = _conditional_outcome_details(
                    future, future[0].open, horizon_duration, selected_config
                )
                if outcome_exclusion is not None:
                    exclusions[outcome_exclusion] += 1
                feature_time = _aware_utc(feature_candle.close_time)
                outcome_start = _aware_utc(future[0].open_time)
                outcome_end = _aware_utc(future[-1].close_time)
                row_id = "|".join(
                    (
                        _instrument_key(item.instrument),
                        "5m",
                        horizon_name,
                        feature_time.isoformat(),
                    )
                )
                rows.append(
                    SurgeCohortRow(
                        row_id=row_id,
                        instrument_key=_instrument_key(item.instrument),
                        symbol=item.instrument.symbol,
                        timeframe="5m",
                        horizon=horizon_name,
                        feature_as_of=feature_time,
                        outcome_start_at=outcome_start,
                        outcome_end_at=outcome_end,
                        base_low=base_low,
                        base_low_time=_aware_utc(base_low_time),
                        outcome_state=outcome_state,
                        unseen_instrument=item.unseen_instrument,
                        q_episode_id=q_episode_id,
                        target_touch_at=target_upper,
                        target_touch_lower_bound_at=target_lower,
                        target_touch_upper_bound_at=target_upper,
                        outcome_exclusion_reason=outcome_exclusion,
                        outcome_finalized_at=finalised_at,
                    )
                )
    rows.sort(key=lambda row: (row.feature_as_of, row.instrument_key, row.horizon))
    episodes.sort(key=lambda episode: (episode.start_feature_as_of, episode.instrument_key))
    return SurgeCohortBuildResult(
        rows=tuple(rows),
        exclusions=MappingProxyType(dict(exclusions)),
        episodes=tuple(episodes),
        horizons=tuple(horizons),
    )


def default_surge_early_windows(
    horizons: Sequence[tuple[str, timedelta]] = DEFAULT_SURGE_HORIZONS,
) -> Mapping[str, tuple[tuple[str, timedelta], ...]]:
    """Return the accepted primary and distinct H/3 and fixed early-window variants."""
    fixed_windows = (
        ("fixed_5m", timedelta(minutes=5)),
        ("fixed_15m", timedelta(minutes=15)),
        ("fixed_30m", timedelta(minutes=30)),
    )
    variants: dict[str, tuple[tuple[str, timedelta], ...]] = {}
    for horizon_name, horizon_duration in horizons:
        candidates = (
            ("primary_min_h3_15m", min(horizon_duration / 3, timedelta(minutes=15))),
            ("horizon_third", horizon_duration / 3),
            *fixed_windows,
        )
        selected: list[tuple[str, timedelta]] = []
        seen_durations: set[timedelta] = set()
        for tau_id, tau in candidates:
            if tau <= timedelta(0) or tau >= horizon_duration or tau in seen_durations:
                continue
            selected.append((tau_id, tau))
            seen_durations.add(tau)
        variants[horizon_name] = tuple(selected)
    return MappingProxyType(variants)


def _complete_eligible_utc_scan_days(
    series: Sequence[SurgeSymbolSeries],
) -> tuple[str, ...]:
    """Return UTC days with all 288 five-minute scans for every eligible instrument."""
    if not series or any(item.timeframe != "5m" for item in series):
        return ()
    candidate_days = sorted({
        _aware_utc(candle.close_time).date()
        for candle in series[0].candles
    })
    expected_duration = timedelta(minutes=5) - timedelta(milliseconds=1)
    complete_days: list[str] = []
    for day in candidate_days:
        midnight = datetime.combine(day, datetime.min.time(), tzinfo=UTC)
        expected_times = {
            midnight + timedelta(minutes=5 * index) + expected_duration
            for index in range(288)
        }
        day_is_complete = True
        for item in series:
            candle_by_close = {
                _aware_utc(candle.close_time): candle for candle in item.candles
            }
            if not expected_times.issubset(candle_by_close):
                day_is_complete = False
                break
            for feature_time in expected_times:
                candle = candle_by_close[feature_time]
                if (
                    candle.close_time - candle.open_time != expected_duration
                    or _aware_utc(candle.open_time) + expected_duration != feature_time
                ):
                    day_is_complete = False
                    break
            if not day_is_complete:
                break
        if day_is_complete:
            complete_days.append(day.isoformat())
    return tuple(complete_days)


def _normalise_surge_event_windows(
    cohort_horizons: Sequence[tuple[str, timedelta]],
    tau_variants: Mapping[str, Sequence[tuple[str, timedelta]]] | None,
) -> Mapping[str, tuple[tuple[str, timedelta], ...]]:
    """Validate explicit H/τ variants or generate the accepted distinct defaults."""
    available = tuple(cohort_horizons) or tuple(DEFAULT_SURGE_HORIZONS)
    available_durations = dict(available)
    selected = (
        default_surge_early_windows(available)
        if tau_variants is None
        else tau_variants
    )
    windows: dict[str, tuple[tuple[str, timedelta], ...]] = {}
    for horizon_name, variants in selected.items():
        if horizon_name not in available_durations:
            raise ValueError(f"Unsupported cohort horizon: {horizon_name}.")
        horizon_duration = available_durations[horizon_name]
        seen_ids: set[str] = set()
        seen_durations: set[timedelta] = set()
        normalised: list[tuple[str, timedelta]] = []
        for tau_id, tau in variants:
            if (
                not isinstance(tau_id, str)
                or not tau_id
                or "|" in tau_id
                or tau_id in seen_ids
                or not isinstance(tau, timedelta)
                or tau <= timedelta(0)
                or tau >= horizon_duration
                or tau in seen_durations
            ):
                raise ValueError("Each early window must have a unique ID and duration in (0, H).")
            seen_ids.add(tau_id)
            seen_durations.add(tau)
            normalised.append((tau_id, tau))
        if not normalised:
            raise ValueError(f"At least one distinct early window is required for {horizon_name}.")
        windows[horizon_name] = tuple(normalised)
    if not windows:
        raise ValueError("At least one horizon/window evaluation is required.")
    return MappingProxyType(windows)


def _empty_surge_event_report(
    windows_by_horizon: Mapping[str, Sequence[tuple[str, timedelta]]],
) -> SurgeEventEvaluationReport:
    """Represent an empty admitted instrument cohort as not evaluable."""
    metrics: dict[str, SurgeEventVariantMetrics] = {}
    for horizon_name, variants in windows_by_horizon.items():
        for tau_id, tau in variants:
            key = f"{horizon_name}|{tau_id}"
            metrics[key] = SurgeEventVariantMetrics(
                horizon=horizon_name,
                tau_id=tau_id,
                tau=tau,
                eligible_early_event_count=0,
                detected_event_count=0,
                missed_event_count=0,
                event_recall=None,
                false_alert_episode_count=None,
                late_target_only_false_alerts=None,
                stop_first_false_alerts=None,
                no_event_false_alerts=None,
                complete_eligible_utc_days=(),
                false_alert_episodes_per_complete_utc_day=None,
                eligible_instrument_day_count=0,
                false_alert_episodes_per_eligible_instrument_day=None,
                false_alert_episodes_by_instrument=MappingProxyType({}),
                false_alert_rate_by_instrument=MappingProxyType({}),
                censored_episode_count=0,
                warning_timing_early_count=0,
                warning_timing_ambiguous_count=0,
                warning_timing_late_count=0,
                warning_timing_missing_count=0,
                target_touch_interval_width_seconds=(),
                tau_boundary_censored_episode_count=0,
                false_alert_budget=_DEFAULT_EARLY_EVENT_FALSE_ALERT_BUDGET,
                meets_false_alert_budget=None,
                legacy_full_horizon_0_70_alert_episode_count=0,
                legacy_full_horizon_0_70_detected_early_event_count=0,
                legacy_full_horizon_0_70_false_alert_episode_count=None,
            )
    return SurgeEventEvaluationReport(
        episodes=(),
        by_horizon_window=MappingProxyType(metrics),
        exclusions=MappingProxyType({"empty_approved_cohort": 1}),
        empty_eligible_cohort=True,
    )


def _index_surge_event_rows(
    cohort: SurgeCohortBuildResult,
) -> Mapping[tuple[str, str], tuple[SurgeCohortRow, ...]]:
    """Index the preserved row-level outcomes by independent episode and horizon."""
    grouped: dict[tuple[str, str], list[SurgeCohortRow]] = defaultdict(list)
    episode_ids = {episode.q_episode_id for episode in cohort.episodes}
    for row in cohort.rows:
        if not row.q_episode_id or row.q_episode_id not in episode_ids:
            raise ValueError("Cohort rows must reference a known stable q_episode_id.")
        grouped[(row.q_episode_id, row.horizon)].append(row)
    return MappingProxyType({
        key: tuple(sorted(rows, key=lambda row: row.feature_as_of))
        for key, rows in grouped.items()
    })


def _index_surge_event_forecasts(
    series: Sequence[SurgeSymbolSeries],
    windows_by_horizon: Mapping[str, Sequence[tuple[str, timedelta]]],
) -> tuple[
    Mapping[tuple[str, datetime, str, str], QTEarlyForecastObservation],
    Mapping[str, int],
]:
    """Index exact research availability rows by instrument, feature, H and tau."""
    forecasts: dict[tuple[str, datetime, str, str], QTEarlyForecastObservation] = {}
    exclusions: dict[str, int] = defaultdict(int)
    supported = dict(DEFAULT_SURGE_HORIZONS)
    expected_windows = {
        (horizon_name, tau_id): tau
        for horizon_name, variants in windows_by_horizon.items()
        for tau_id, tau in variants
    }
    for item in series:
        instrument_key = _instrument_key(item.instrument)
        indexed_feature_horizons: set[tuple[str, datetime, str]] = set()
        for point in item.early_forecasts:
            expected_horizon = supported.get(point.horizon_name)
            if expected_horizon is None or point.horizon_duration != expected_horizon:
                exclusions["unsupported_or_mismatched_forecast_horizon"] += 1
                continue
            feature_time = _aware_utc(point.features.as_of)
            expected_row_id = _qt_feature_row_id(
                item.instrument,
                item.timeframe,
                point.horizon_name,
                feature_time,
            )
            if point.feature_row_id != expected_row_id:
                exclusions["forecast_feature_row_id_mismatch"] += 1
                continue

            feature_horizon_key = (instrument_key, feature_time, point.horizon_name)
            indexed_feature_horizons.add(feature_horizon_key)
            expected_tau = expected_windows.get((point.horizon_name, point.tau_id))
            if expected_tau is None:
                continue
            if point.tau != expected_tau:
                exclusions["forecast_tau_duration_mismatch"] += 1
                continue
            key = (*feature_horizon_key, point.tau_id)
            if key in forecasts:
                raise ValueError(
                    "Duplicate Q_t early forecast for one instrument feature time, horizon and tau."
                )
            forecasts[key] = point

        # Legacy ModelForecast rows have no wall-clock availability field. They
        # are deliberately not promoted or backfilled from generated_at.
        for legacy in item.forecasts:
            feature_time = _aware_utc(legacy.features.as_of)
            legacy_key = (instrument_key, feature_time, legacy.forecast.horizon.name)
            if legacy_key not in indexed_feature_horizons:
                exclusions["forecast_availability_missing"] += 1
                continue
            for tau_id, _ in windows_by_horizon.get(legacy.forecast.horizon.name, ()):
                if (*legacy_key, tau_id) not in forecasts:
                    exclusions["forecast_tau_availability_missing"] += 1
    return MappingProxyType(forecasts), MappingProxyType(dict(exclusions))

def _surge_target_interval_context(
    episode_rows: Sequence[SurgeCohortRow],
    tau: timedelta,
) -> tuple[bool, bool, datetime | None, datetime | None, bool]:
    """Resolve definite/censored early-event class and its target interval."""
    target_rows = [
        row for row in episode_rows
        if row.outcome_state != "stop_first"
        and row.target_touch_lower_bound_at is not None
        and row.target_touch_upper_bound_at is not None
    ]
    definite_rows = [
        row for row in target_rows
        if (
            row.outcome_start_at is not None
            and row.target_touch_upper_bound_at is not None
            and row.target_touch_upper_bound_at <= row.outcome_start_at + tau
        )
    ]
    ambiguous_rows = [
        row for row in target_rows
        if (
            row.outcome_start_at is not None
            and row.target_touch_lower_bound_at is not None
            and row.target_touch_upper_bound_at is not None
            and row.target_touch_lower_bound_at <= row.outcome_start_at + tau
            < row.target_touch_upper_bound_at
        )
    ]
    is_early_event = bool(definite_rows)
    is_censored = not is_early_event and bool(ambiguous_rows)
    target_row = (
        min(definite_rows, key=lambda row: (row.target_touch_lower_bound_at, row.row_id))
        if definite_rows
        else (
            min(ambiguous_rows, key=lambda row: (row.target_touch_lower_bound_at, row.row_id))
            if ambiguous_rows
            else (
                min(target_rows, key=lambda row: (row.target_touch_lower_bound_at, row.row_id))
                if target_rows else None
            )
        )
    )
    return (
        is_early_event,
        is_censored,
        target_row.target_touch_lower_bound_at if target_row is not None else None,
        target_row.target_touch_upper_bound_at if target_row is not None else None,
        bool(target_rows),
    )


def _score_surge_event_episode(
    episode: SurgeQEpisode,
    episode_rows: Sequence[SurgeCohortRow],
    forecasts: Mapping[tuple[str, datetime, str, str], QTEarlyForecastObservation],
    *,
    horizon_name: str,
    tau_id: str,
    tau: timedelta,
    threshold: Decimal | None,
    legacy_threshold: Decimal,
) -> SurgeEventEpisodeResult:
    """Score one Q episode using target-touch intervals and strict pre-open warnings."""
    (
        is_early_event,
        is_censored,
        target_lower,
        target_upper,
        has_target_rows,
    ) = _surge_target_interval_context(episode_rows, tau)
    first_alert: tuple[datetime, datetime] | None = None
    valid_warnings: list[tuple[datetime, datetime, Decimal]] = []
    legacy_first_alert: tuple[datetime, datetime] | None = None
    legacy_valid_warnings: list[tuple[datetime, datetime]] = []
    for row in episode_rows:
        point = forecasts.get(
            (row.instrument_key, row.feature_as_of, horizon_name, tau_id)
        )
        if point is None:
            continue
        available_at = _aware_utc(point.forecast_available_at)
        candidate_alert = (available_at, row.feature_as_of)
        within_tau = available_at <= row.outcome_start_at + tau
        if threshold is not None and (
            point.probabilities.early_probability >= threshold and within_tau
        ):
            if first_alert is None or candidate_alert < first_alert:
                first_alert = candidate_alert
            if (
                is_early_event
                and target_lower is not None
                and target_upper is not None
                and available_at < target_lower
                and target_upper <= row.outcome_start_at + tau
            ):
                lead = _duration_seconds(target_lower - available_at)
                if lead > _ZERO:
                    valid_warnings.append((available_at, row.feature_as_of, lead))
        if point.probabilities.any_surge_probability >= legacy_threshold and within_tau:
            if legacy_first_alert is None or candidate_alert < legacy_first_alert:
                legacy_first_alert = candidate_alert
            if (
                is_early_event
                and target_lower is not None
                and target_upper is not None
                and available_at < target_lower
                and target_upper <= row.outcome_start_at + tau
            ):
                legacy_valid_warnings.append((available_at, row.feature_as_of))

    first_warning = (
        min(valid_warnings, key=lambda value: (value[0], value[1]))
        if valid_warnings else None
    )
    legacy_first_warning = (
        min(legacy_valid_warnings, key=lambda value: (value[0], value[1]))
        if legacy_valid_warnings else None
    )
    first_alert_row = (
        next(
            (row for row in episode_rows if row.feature_as_of == first_alert[1]),
            None,
        )
        if first_alert is not None else None
    )
    tau_boundary_ambiguous = bool(
        first_alert_row is not None
        and target_lower is not None
        and target_upper is not None
        and target_lower <= first_alert_row.outcome_start_at + tau < target_upper
    )
    if first_warning is not None:
        timing_certainty: Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"] = "EARLY"
    elif first_alert is None or target_lower is None or target_upper is None:
        timing_certainty = "MISSING"
    elif first_alert[0] < target_lower and tau_boundary_ambiguous:
        timing_certainty = "AMBIGUOUS"
    elif first_alert[0] < target_lower:
        timing_certainty = "EARLY"
    elif first_alert[0] < target_upper:
        timing_certainty = "AMBIGUOUS"
    else:
        timing_certainty = "LATE"

    false_alert_class: Literal["late_target_only", "stop_first", "no_event"] | None = None
    if not is_early_event and not is_censored and first_alert is not None:
        states = {row.outcome_state for row in episode_rows}
        if has_target_rows or "early_target" in states or "late_target" in states:
            false_alert_class = "late_target_only"
        elif "stop_first" in states:
            false_alert_class = "stop_first"
        else:
            false_alert_class = "no_event"

    return SurgeEventEpisodeResult(
        event_evaluation_id=f"{episode.q_episode_id}|{horizon_name}|{tau_id}",
        q_episode_id=episode.q_episode_id,
        instrument_key=episode.instrument_key,
        symbol=episode.symbol,
        horizon=horizon_name,
        tau_id=tau_id,
        tau=tau,
        source_row_ids=tuple(row.row_id for row in episode_rows),
        is_early_event=is_early_event,
        is_censored=is_censored,
        censor_reason="target_touch_time_overlaps_tau_boundary" if is_censored else None,
        target_time=target_upper,
        target_time_lower_bound=target_lower,
        target_time_upper_bound=target_upper,
        warning_timing_certainty=timing_certainty,
        target_touch_interval_width_seconds=(
            _duration_seconds(target_upper - target_lower)
            if target_lower is not None and target_upper is not None
            else None
        ),
        first_warning_available_at=(
            first_warning[0] if first_warning is not None else None
        ),
        first_warning_feature_as_of=(
            first_warning[1] if first_warning is not None else None
        ),
        warning_lead_seconds=first_warning[2] if first_warning is not None else None,
        first_alert_available_at=first_alert[0] if first_alert is not None else None,
        false_alert_class=false_alert_class,
        legacy_full_horizon_first_alert_available_at=(
            legacy_first_alert[0] if legacy_first_alert is not None else None
        ),
        legacy_full_horizon_detected_early_event=(
            is_early_event and legacy_first_warning is not None
        ),
        legacy_full_horizon_false_alert=(
            not is_early_event and not is_censored and legacy_first_alert is not None
        ),
    )


def _build_surge_event_variant_metrics(
    *,
    horizon_name: str,
    tau_id: str,
    tau: timedelta,
    eligible_early_events: int,
    detected_events: int,
    false_by_instrument: Mapping[str, int],
    false_by_class: Mapping[str, int],
    legacy_alert_episode_count: int,
    legacy_detected_early_event_count: int,
    legacy_false_alert_episode_count: int,
    complete_days: tuple[str, ...],
    instrument_keys: Sequence[str],
    censored_episodes: int,
    warning_timing_counts: Mapping[str, int],
    target_interval_widths: tuple[Decimal, ...],
    tau_boundary_censored_episodes: int,
) -> SurgeEventVariantMetrics:
    """Aggregate per-event counts and full eligible-day rates for one H/τ."""
    false_alert_count = sum(false_by_instrument.values())
    eligible_instrument_days = len(complete_days) * len(instrument_keys)
    per_day = (
        Decimal(false_alert_count) / Decimal(len(complete_days))
        if complete_days
        else None
    )
    per_instrument_day = (
        Decimal(false_alert_count) / Decimal(eligible_instrument_days)
        if eligible_instrument_days
        else None
    )
    by_instrument = MappingProxyType(dict(false_by_instrument))
    per_instrument = MappingProxyType({
        key: (
            Decimal(false_by_instrument[key]) / Decimal(len(complete_days))
            if complete_days
            else None
        )
        for key in instrument_keys
    })
    return SurgeEventVariantMetrics(
        horizon=horizon_name,
        tau_id=tau_id,
        tau=tau,
        eligible_early_event_count=eligible_early_events,
        detected_event_count=detected_events,
        missed_event_count=eligible_early_events - detected_events,
        event_recall=(
            Decimal(detected_events) / Decimal(eligible_early_events)
            if eligible_early_events
            else None
        ),
        false_alert_episode_count=false_alert_count,
        late_target_only_false_alerts=false_by_class["late_target_only"],
        stop_first_false_alerts=false_by_class["stop_first"],
        no_event_false_alerts=false_by_class["no_event"],
        complete_eligible_utc_days=complete_days,
        false_alert_episodes_per_complete_utc_day=per_day,
        eligible_instrument_day_count=eligible_instrument_days,
        false_alert_episodes_per_eligible_instrument_day=per_instrument_day,
        false_alert_episodes_by_instrument=by_instrument,
        false_alert_rate_by_instrument=per_instrument,
        censored_episode_count=censored_episodes + tau_boundary_censored_episodes,
        warning_timing_early_count=warning_timing_counts["EARLY"],
        warning_timing_ambiguous_count=warning_timing_counts["AMBIGUOUS"],
        warning_timing_late_count=warning_timing_counts["LATE"],
        warning_timing_missing_count=warning_timing_counts["MISSING"],
        target_touch_interval_width_seconds=target_interval_widths,
        tau_boundary_censored_episode_count=tau_boundary_censored_episodes,
        false_alert_budget=_DEFAULT_EARLY_EVENT_FALSE_ALERT_BUDGET,
        meets_false_alert_budget=(
            per_day <= _DEFAULT_EARLY_EVENT_FALSE_ALERT_BUDGET
            if per_day is not None
            else None
        ),
        legacy_full_horizon_0_70_alert_episode_count=legacy_alert_episode_count,
        legacy_full_horizon_0_70_detected_early_event_count=legacy_detected_early_event_count,
        legacy_full_horizon_0_70_false_alert_episode_count=(
            legacy_false_alert_episode_count if complete_days else None
        ),
    )


def _evaluate_surge_event_variant(
    episodes: Sequence[SurgeQEpisode],
    rows_by_episode_horizon: Mapping[tuple[str, str], Sequence[SurgeCohortRow]],
    forecasts: Mapping[tuple[str, datetime, str, str], QTEarlyForecastObservation],
    *,
    horizon_name: str,
    tau_id: str,
    tau: timedelta,
    threshold: Decimal | None,
    legacy_threshold: Decimal,
    complete_days: tuple[str, ...],
    instrument_keys: Sequence[str],
    censored_episodes: int,
) -> tuple[tuple[SurgeEventEpisodeResult, ...], SurgeEventVariantMetrics]:
    """Evaluate one H/τ variant without expanding overlapping Q rows into events."""
    event_results: list[SurgeEventEpisodeResult] = []
    detected_events = 0
    eligible_early_events = 0
    false_by_instrument = {key: 0 for key in instrument_keys}
    false_by_class = {
        "late_target_only": 0,
        "stop_first": 0,
        "no_event": 0,
    }
    legacy_alert_episode_count = 0
    legacy_detected_early_event_count = 0
    legacy_false_alert_episode_count = 0
    warning_timing_counts = {"EARLY": 0, "AMBIGUOUS": 0, "LATE": 0, "MISSING": 0}
    target_interval_widths: list[Decimal] = []
    tau_boundary_censored_episodes = 0
    complete_day_set = set(complete_days)
    for episode in episodes:
        episode_rows = rows_by_episode_horizon[(episode.q_episode_id, horizon_name)]
        result = _score_surge_event_episode(
            episode,
            episode_rows,
            forecasts,
            horizon_name=horizon_name,
            tau_id=tau_id,
            tau=tau,
            threshold=threshold,
            legacy_threshold=legacy_threshold,
        )
        event_results.append(result)
        warning_timing_counts[result.warning_timing_certainty] += 1
        if result.target_touch_interval_width_seconds is not None:
            target_interval_widths.append(result.target_touch_interval_width_seconds)
        if result.is_censored:
            tau_boundary_censored_episodes += 1
        if result.legacy_full_horizon_first_alert_available_at is not None:
            legacy_alert_episode_count += 1
        if result.legacy_full_horizon_detected_early_event:
            legacy_detected_early_event_count += 1
        if (
            result.legacy_full_horizon_false_alert
            and result.legacy_full_horizon_first_alert_available_at is not None
            and result.legacy_full_horizon_first_alert_available_at.date().isoformat()
            in complete_day_set
        ):
            legacy_false_alert_episode_count += 1
        if result.is_early_event:
            eligible_early_events += 1
            if result.first_warning_available_at is not None:
                detected_events += 1
        elif (
            result.false_alert_class is not None
            and result.first_alert_available_at is not None
            and result.first_alert_available_at.date().isoformat() in complete_day_set
        ):
            false_by_instrument[result.instrument_key] += 1
            false_by_class[result.false_alert_class] += 1

    event_results.sort(
        key=lambda result: (
            result.horizon,
            result.tau_id,
            result.instrument_key,
            result.q_episode_id,
        )
    )
    metrics = _build_surge_event_variant_metrics(
        horizon_name=horizon_name,
        tau_id=tau_id,
        tau=tau,
        eligible_early_events=eligible_early_events,
        detected_events=detected_events,
        false_by_instrument=false_by_instrument,
        false_by_class=false_by_class,
        legacy_alert_episode_count=legacy_alert_episode_count,
        legacy_detected_early_event_count=legacy_detected_early_event_count,
        legacy_false_alert_episode_count=legacy_false_alert_episode_count,
        complete_days=complete_days,
        instrument_keys=instrument_keys,
        censored_episodes=censored_episodes,
        warning_timing_counts=warning_timing_counts,
        target_interval_widths=tuple(target_interval_widths),
        tau_boundary_censored_episodes=tau_boundary_censored_episodes,
    )
    return tuple(event_results), metrics


def evaluate_surge_event_episodes(
    series: Sequence[SurgeSymbolSeries],
    cohort: SurgeCohortBuildResult,
    *,
    tau_variants: Mapping[str, Sequence[tuple[str, timedelta]]] | None = None,
    early_probability_threshold: Decimal | None = None,
    config: SurgeEvaluationConfig | None = None,
) -> SurgeEventEvaluationReport:
    """Score Q episodes; early alerts require a separately supplied early-probability cutoff.

    The legacy full-horizon 0.70 score is reported separately and never
    supplies the primary early cutoff.
    """
    selected_config = config or SurgeEvaluationConfig()
    threshold = (
        early_probability_threshold
        if early_probability_threshold is not None
        else selected_config.early_probability_threshold
    )
    if threshold is not None and (
        not isinstance(threshold, Decimal)
        or not threshold.is_finite()
        or threshold < Decimal("0.01")
        or threshold > _ONE
        or threshold == _LEGACY_FULL_HORIZON_EVENT_THRESHOLD
        or threshold * Decimal("100") != (threshold * Decimal("100")).to_integral_value()
    ):
        raise ValueError(
            "early_probability_threshold must be None or a frozen hundredth-step "
            "Decimal in [0.01, 1], excluding legacy 0.70."
        )
    windows_by_horizon = _normalise_surge_event_windows(
        cohort.horizons,
        tau_variants,
    )
    if not series:
        if cohort.rows or cohort.episodes:
            raise ValueError("An empty instrument cohort cannot contain Q episodes or rows.")
        return _empty_surge_event_report(windows_by_horizon)

    instrument_keys = tuple(_instrument_key(item.instrument) for item in series)
    if len(set(instrument_keys)) != len(instrument_keys):
        raise ValueError("An event evaluation universe cannot contain duplicate instruments.")
    instrument_key_set = set(instrument_keys)
    for episode in cohort.episodes:
        if episode.instrument_key not in instrument_key_set:
            raise ValueError("A Q episode instrument is absent from the declared universe.")
    rows_by_episode_horizon = _index_surge_event_rows(cohort)
    forecasts, forecast_exclusions = _index_surge_event_forecasts(
        series, windows_by_horizon
    )
    exclusions: dict[str, int] = defaultdict(int, forecast_exclusions)

    episodes_out: list[SurgeEventEpisodeResult] = []
    metrics_out: dict[str, SurgeEventVariantMetrics] = {}
    for horizon_name, variants in windows_by_horizon.items():
        eligible_episodes: list[SurgeQEpisode] = []
        censored_episodes = 0
        for episode in cohort.episodes:
            episode_rows = rows_by_episode_horizon.get(
                (episode.q_episode_id, horizon_name), ()
            )
            if len(episode_rows) != len(episode.feature_times):
                censored_episodes += 1
            else:
                eligible_episodes.append(episode)
        if censored_episodes:
            exclusions["incomplete_episode_forward_outcome"] += censored_episodes
        complete_days = _complete_eligible_utc_scan_days(series)
        for tau_id, tau in variants:
            results, metrics = _evaluate_surge_event_variant(
                eligible_episodes,
                rows_by_episode_horizon,
                forecasts,
                horizon_name=horizon_name,
                tau_id=tau_id,
                tau=tau,
                threshold=threshold,
                legacy_threshold=_LEGACY_FULL_HORIZON_EVENT_THRESHOLD,
                complete_days=complete_days,
                instrument_keys=instrument_keys,
                censored_episodes=censored_episodes,
            )
            episodes_out.extend(results)
            metrics_out[f"{horizon_name}|{tau_id}"] = metrics

    return SurgeEventEvaluationReport(
        episodes=tuple(episodes_out),
        by_horizon_window=MappingProxyType(metrics_out),
        exclusions=MappingProxyType(dict(exclusions)),
        empty_eligible_cohort=False,
    )


def _select_surge_event_alert(
    event: SurgeEventEpisodeResult,
    episode_rows: Sequence[SurgeCohortRow],
    forecasts: Mapping[tuple[str, datetime, str, str], QTEarlyForecastObservation],
    *,
    threshold: Decimal | None,
) -> tuple[SurgeCohortRow, QTEarlyForecastObservation] | None:
    """Resolve the exact earliest warning row already selected by the Q-episode scorer."""
    selected_time = event.first_warning_available_at or event.first_alert_available_at
    if selected_time is None:
        return None
    if event.first_warning_feature_as_of is not None:
        for row in episode_rows:
            if row.feature_as_of != event.first_warning_feature_as_of:
                continue
            point = forecasts.get(
                (row.instrument_key, row.feature_as_of, event.horizon, event.tau_id)
            )
            if point is not None and point.forecast_available_at == selected_time:
                return row, point

    candidates: list[tuple[datetime, datetime, SurgeCohortRow, QTEarlyForecastObservation]] = []
    for row in episode_rows:
        point = forecasts.get(
            (row.instrument_key, row.feature_as_of, event.horizon, event.tau_id)
        )
        if (
            point is None
            or threshold is None
            or point.probabilities.early_probability < threshold
        ):
            continue
        available_at = _aware_utc(point.forecast_available_at)
        if (
            available_at == selected_time
            and available_at <= row.outcome_start_at + event.tau
        ):
            candidates.append((available_at, row.feature_as_of, row, point))
    if not candidates:
        return None
    _, _, row, point = min(candidates, key=lambda item: (item[0], item[1]))
    return row, point


def _first_naive_breakout_row(
    series: SurgeSymbolSeries,
    episode_rows: Sequence[SurgeCohortRow],
    horizon: timedelta,
    config: SurgeEvaluationConfig,
) -> SurgeCohortRow | None:
    """Find the earliest eligible cohort row crossing its own 12-bar base high."""
    for row in episode_rows:
        window = _event_window_for_row(series, row, horizon, config)
        if window is not None and window.feature_candle.close > window.base_high:
            return row
    return None


def _event_execution_fill_coverage(order: SurgeOrderExecution | None) -> Decimal | None:
    if order is None or order.rounded_quantity <= _ZERO:
        return None
    return order.filled_quantity / order.rounded_quantity


def _event_window_for_row(
    series: SurgeSymbolSeries,
    row: SurgeCohortRow,
    horizon: timedelta,
    config: SurgeEvaluationConfig,
) -> _SurgeWindow | None:
    """Resolve the cohort row's event path without requiring a forecast to exist."""
    candle_index = next(
        (
            index for index, candle in enumerate(series.candles)
            if _aware_utc(candle.close_time) == row.feature_as_of
        ),
        None,
    )
    if candle_index is None or candle_index < config.base_lookback_bars:
        return None
    future, _ = _conditional_future_window(series, candle_index, horizon)
    if future is None:
        return None
    base = series.candles[candle_index - config.base_lookback_bars:candle_index]
    feature_candle = series.candles[candle_index]
    if len(base) != config.base_lookback_bars:
        return None
    return _SurgeWindow(
        feature_time=row.feature_as_of,
        feature_candle=feature_candle,
        future=future,
        horizon_name=row.horizon,
        base_low=row.base_low,
        base_high=max(candle.high for candle in base),
        base_low_time=row.base_low_time,
    )


def _surge_event_execution_price_metrics(
    event: SurgeEventEpisodeResult,
    source_row: SurgeCohortRow,
    selected_window: _SurgeWindow | None,
    event_high: Decimal | None,
    raw_entry: Decimal | None,
    entry_value: Decimal | None,
    exit_value: Decimal | None,
    cost_complete: bool,
) -> tuple[Decimal | None, Decimal | None, Decimal | None, Decimal | None, Decimal | None]:
    """Compute entry EQ only from a complete fee-inclusive fill definitely before target."""
    low = source_row.base_low
    entry_low_quality = (
        (entry_value - low) / (event_high - low)
        if (
            event.is_early_event and event.warning_timing_certainty == "EARLY"
            and entry_value is not None and event_high is not None and event_high > low
        ) else None
    )
    capture_ratio = (
        (exit_value - entry_value) / (event_high - entry_value)
        if (
            event.is_early_event and cost_complete
            and entry_value is not None and exit_value is not None
            and event_high is not None and event_high > entry_value
        ) else None
    )
    exit_giveback = (
        (event_high - exit_value) / (event_high - low)
        if (
            event.is_early_event and cost_complete
            and exit_value is not None and event_high is not None
            and event_high > low
        ) else None
    )
    future_lows = (
        tuple(candle.low for candle in selected_window.future)
        if selected_window is not None else ()
    )
    adverse_excursion = (
        max(_ZERO, (entry_value - min(future_lows)) / entry_value)
        if entry_value is not None and future_lows else None
    )
    entry_cost_fraction = (
        (entry_value - raw_entry) / (event_high - low)
        if (
            entry_value is not None and raw_entry is not None
            and event_high is not None and event_high > low
        ) else None
    )
    return (
        entry_low_quality,
        capture_ratio,
        exit_giveback,
        adverse_excursion,
        entry_cost_fraction,
    )


def _assess_event_execution_fill(
    event: SurgeEventEpisodeResult,
    replay: SurgeExecutionReplay | None,
) -> tuple[
    SurgeOrderExecution | None,
    SurgeOrderExecution | None,
    bool,
    bool,
    Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"],
    bool,
    Decimal | None,
    Decimal | None,
]:
    """Resolve complete-fill, target timing, persisted cap and fee-inclusive values."""
    entry = replay.entry_order if replay is not None else None
    exit_order = replay.exit_order if replay is not None else None
    entry_complete = bool(
        entry is not None and entry.status == "filled"
        and entry.filled_quantity == entry.rounded_quantity and entry.fills
    )
    exit_complete = bool(exit_order is not None and exit_order.status == "filled")
    cost_complete = bool(
        replay is not None and replay.net_return is not None
        and entry_complete and exit_complete
    )
    latest_fill_at = (
        max(_aware_utc(fill.fill_at) for fill in entry.fills)
        if entry is not None and entry.fills else None
    )
    lower = event.target_time_lower_bound
    upper = event.target_time_upper_bound
    if latest_fill_at is None or lower is None or upper is None:
        timing: Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"] = "MISSING"
    elif latest_fill_at < lower:
        timing = "EARLY"
    elif latest_fill_at < upper:
        timing = "AMBIGUOUS"
    else:
        timing = "LATE"
    cap_respected = bool(
        replay is not None and entry is not None and entry.average_unit_value is not None
        and entry.average_unit_value <= replay.entry_cap_per_unit
    )
    entry_value = (
        entry.average_unit_value
        if (
            entry is not None and entry.average_unit_value is not None
            and entry_complete and timing == "EARLY"
            and event.first_warning_available_at is not None
            and event.warning_timing_certainty == "EARLY" and cap_respected
        )
        else None
    )
    exit_value = (
        exit_order.average_unit_value
        if exit_complete and exit_order is not None else None
    )
    return (
        entry, exit_order, entry_complete, cost_complete, timing,
        cap_respected, entry_value, exit_value
    )


def _naive_breakout_timing(
    event: SurgeEventEpisodeResult,
    naive_row: SurgeCohortRow | None,
) -> tuple[Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"], bool]:
    """Classify one naive breakout against the same target interval and tau."""
    lower = event.target_time_lower_bound
    upper = event.target_time_upper_bound
    if naive_row is None or lower is None or upper is None:
        return "MISSING", False
    if naive_row.feature_as_of < lower:
        certainty: Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"] = "EARLY"
    elif naive_row.feature_as_of < upper:
        certainty = "AMBIGUOUS"
    else:
        certainty = "LATE"
    definitely_early = bool(
        certainty == "EARLY" and upper <= naive_row.outcome_start_at + event.tau
    )
    return certainty, definitely_early


def _build_surge_event_execution_result(
    event: SurgeEventEpisodeResult,
    episode_rows: Sequence[SurgeCohortRow],
    series: SurgeSymbolSeries,
    selected_alert: tuple[SurgeCohortRow, QTEarlyForecastObservation] | None,
    naive_row: SurgeCohortRow | None,
    entry_quotes: Sequence[SurgeExecutionQuoteEvent],
    exit_quotes: Sequence[SurgeExecutionQuoteEvent],
    entry_quantity: Decimal,
    config: SurgeEvaluationConfig,
    horizon_duration: timedelta,
) -> SurgeEventExecutionResult:
    selected_row, point = selected_alert or (None, None)
    source_row = selected_row if selected_row is not None else episode_rows[0]
    target_lower_bound = event.target_time_lower_bound
    target_upper_bound = event.target_time_upper_bound
    selected_window = _event_window_for_row(series, source_row, horizon_duration, config)
    event_high = (
        max(candle.high for candle in selected_window.future)
        if selected_window is not None else None
    )
    raw_entry = selected_window.future[0].open if selected_window is not None else None
    first_alert_at = event.first_alert_available_at
    execution_signal_at = (
        point.forecast_available_at if point is not None else None
    )
    alert_kind: Literal[
        "early_warning", "ambiguous_timing", "late_timing", "alert_only"
    ] | None = None
    if point is not None:
        if event.first_warning_available_at is not None:
            alert_kind = "early_warning"
        else:
            alert_kind_by_certainty: dict[
                Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"],
                Literal["alert_only", "ambiguous_timing", "late_timing"],
            ] = {
                "EARLY": "alert_only",
                "AMBIGUOUS": "ambiguous_timing",
                "LATE": "late_timing",
                "MISSING": "alert_only",
            }
            alert_kind = alert_kind_by_certainty[event.warning_timing_certainty]

    replay_id: str | None = None
    replay: SurgeExecutionReplay | None = None
    exclusion: str | None = None
    if first_alert_at is not None:
        if selected_row is None or point is None:
            exclusion = "first_alert_forecast_not_indexed"
        else:
            replay_id = f"{event.event_evaluation_id}|{selected_row.row_id}"
            replay, exclusion = simulate_surge_execution_path(
                series, point, entry_quantity, entry_quotes, exit_quotes, config=config
            )

    (
        entry,
        exit_order,
        entry_complete,
        cost_complete,
        entry_timing,
        entry_cap_respected,
        entry_value,
        exit_value,
    ) = _assess_event_execution_fill(event, replay)
    low = source_row.base_low

    naive_timing, naive_is_early = _naive_breakout_timing(event, naive_row)
    (
        entry_low_quality,
        capture_ratio,
        exit_giveback,
        adverse_excursion,
        entry_cost_fraction,
    ) = _surge_event_execution_price_metrics(
        event,
        source_row,
        selected_window,
        event_high,
        raw_entry,
        entry_value,
        exit_value,
        cost_complete,
    )
    actionable_entry = bool(
        event.is_early_event
        and event.first_warning_available_at is not None
        and event.warning_timing_certainty == "EARLY"
        and entry_timing == "EARLY"
        and entry_complete
        and entry_cap_respected
        and entry_low_quality is not None
        and entry_low_quality < _DEFAULT_ACTIONABLE_ENTRY_EQ_LIMIT
    )
    return SurgeEventExecutionResult(
        event_evaluation_id=event.event_evaluation_id,
        execution_replay_id=replay_id,
        q_episode_id=event.q_episode_id,
        instrument_key=event.instrument_key,
        symbol=event.symbol,
        horizon=event.horizon,
        tau_id=event.tau_id,
        tau=event.tau,
        source_row_ids=event.source_row_ids,
        selected_source_row_id=selected_row.row_id if selected_row is not None else None,
        selected_feature_row_id=point.feature_row_id if point is not None else None,
        selected_feature_as_of=(
            selected_row.feature_as_of if selected_row is not None else None
        ),
        first_warning_available_at=event.first_warning_available_at,
        first_warning_feature_as_of=event.first_warning_feature_as_of,
        first_alert_available_at=first_alert_at,
        execution_signal_available_at=execution_signal_at,
        selected_alert_kind=alert_kind,
        target_time_lower_bound=target_lower_bound,
        target_time_upper_bound=target_upper_bound,
        warning_timing_certainty=event.warning_timing_certainty,
        entry_timing_certainty=entry_timing,
        naive_breakout_timing_certainty=naive_timing,
        actionable_entry=actionable_entry,
        actionable_entry_low_quality=entry_low_quality if actionable_entry else None,
        warning_lead_seconds=event.warning_lead_seconds,
        base_low=low,
        base_low_time=source_row.base_low_time,
        event_high=event_high,
        is_early_event=event.is_early_event,
        is_censored=event.is_censored,
        unseen_instrument=series.unseen_instrument,
        false_alert_class=event.false_alert_class,
        naive_breakout_source_row_id=naive_row.row_id if naive_row is not None else None,
        naive_breakout_feature_as_of=naive_row.feature_as_of if naive_row is not None else None,
        naive_breakout_is_early=naive_is_early,
        replay=replay,
        replay_exclusion_reason=exclusion,
        entry_order_status=entry.status if entry is not None else None,
        exit_order_status=exit_order.status if exit_order is not None else None,
        entry_fill_coverage=_event_execution_fill_coverage(entry),
        exit_fill_coverage=_event_execution_fill_coverage(exit_order),
        cost_complete=cost_complete,
        entry_low_quality=entry_low_quality,
        capture_ratio=capture_ratio,
        exit_giveback=exit_giveback,
        maximum_adverse_excursion=adverse_excursion,
        entry_cost_fraction_of_move=entry_cost_fraction,
        net_return=replay.net_return if cost_complete and replay is not None else None,
    )



def _surge_event_order_status_counts(
    events: Sequence[SurgeEventExecutionResult],
    field_name: Literal["entry_order_status", "exit_order_status"],
) -> Mapping[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for event in events:
        value = (
            event.entry_order_status if field_name == "entry_order_status"
            else event.exit_order_status
        )
        if value is not None:
            counts[value] += 1
    return MappingProxyType(dict(counts))


def _surge_event_execution_slices(
    events: Sequence[SurgeEventExecutionResult],
    complete_day_set: set[str],
) -> _EventExecutionSlices:
    """Partition one H/tau result set into warning, entry and false-alert groups."""
    early_events = tuple(event for event in events if event.is_early_event)
    detected = tuple(
        event for event in early_events
        if event.first_warning_available_at is not None
        and event.warning_lead_seconds is not None
    )
    actionable = tuple(event for event in early_events if event.actionable_entry)
    actionable_eq = tuple(
        event.actionable_entry_low_quality for event in actionable
        if event.actionable_entry_low_quality is not None
    )
    false_alerts = tuple(
        event for event in events
        if (
            not event.is_early_event and not event.is_censored
            and event.false_alert_class is not None
            and event.first_alert_available_at is not None
            and event.first_alert_available_at.date().isoformat() in complete_day_set
        )
    )
    alerted = tuple(event for event in events if event.first_alert_available_at is not None)
    replayed = tuple(event for event in events if event.execution_replay_id is not None)
    cost_complete = tuple(
        event for event in replayed if event.cost_complete and event.net_return is not None
    )
    naive_alerts = tuple(
        event for event in events if event.naive_breakout_feature_as_of is not None
    )
    naive_detected = tuple(
        event for event in early_events if event.naive_breakout_is_early
    )
    naive_false_alerts = tuple(
        event for event in events
        if (
            not event.is_early_event and not event.is_censored
            and event.naive_breakout_feature_as_of is not None
            and event.naive_breakout_feature_as_of.date().isoformat() in complete_day_set
        )
    )
    timing_counts = MappingProxyType({
        certainty: sum(event.warning_timing_certainty == certainty for event in events)
        for certainty in ("EARLY", "AMBIGUOUS", "LATE", "MISSING")
    })
    interval_widths = tuple(
        _duration_seconds(event.target_time_upper_bound - event.target_time_lower_bound)
        for event in events
        if event.target_time_lower_bound is not None and event.target_time_upper_bound is not None
    )
    return _EventExecutionSlices(
        early_events=early_events,
        detected=detected,
        actionable=actionable,
        actionable_eq=actionable_eq,
        false_alerts=false_alerts,
        alerted=alerted,
        replayed=replayed,
        cost_complete=cost_complete,
        naive_alerts=naive_alerts,
        naive_detected=naive_detected,
        naive_false_alerts=naive_false_alerts,
        timing_counts=timing_counts,
        interval_widths=interval_widths,
        censored_count=sum(event.is_censored for event in events),
    )


def _summarise_surge_event_executions(
    events: Sequence[SurgeEventExecutionResult],
    *,
    horizon: str,
    tau_id: str,
    tau: timedelta,
    complete_days: tuple[str, ...],
) -> SurgeEventExecutionMetrics:
    """Summarise warning, timing certainty, actionable fills and execution costs."""
    slices = _surge_event_execution_slices(events, set(complete_days))
    early_events = slices.early_events
    detected = slices.detected
    actionable = slices.actionable
    actionable_eq = slices.actionable_eq
    false_alerts = slices.false_alerts
    alerted = slices.alerted
    replayed = slices.replayed
    cost_complete = slices.cost_complete
    naive_alerts = slices.naive_alerts
    naive_detected = slices.naive_detected
    naive_false_alerts = slices.naive_false_alerts
    timing_counts = slices.timing_counts
    interval_widths = slices.interval_widths
    censored_count = slices.censored_count

    lead_values = tuple(
        event.warning_lead_seconds for event in detected
        if event.warning_lead_seconds is not None
    )
    eq_values = tuple(
        event.entry_low_quality for event in early_events
        if event.entry_low_quality is not None
    )
    cr_values = tuple(
        event.capture_ratio for event in early_events if event.capture_ratio is not None
    )
    gb_values = tuple(
        event.exit_giveback for event in early_events if event.exit_giveback is not None
    )
    mae_values = tuple(
        event.maximum_adverse_excursion for event in events
        if event.maximum_adverse_excursion is not None
    )
    entry_cost_values = tuple(
        event.entry_cost_fraction_of_move for event in events
        if event.entry_cost_fraction_of_move is not None
    )
    return_values = tuple(
        event.net_return for event in cost_complete if event.net_return is not None
    )
    entry_coverage = tuple(
        event.entry_fill_coverage for event in replayed
        if event.entry_fill_coverage is not None
    )
    exit_coverage = tuple(
        event.exit_fill_coverage for event in replayed
        if event.exit_fill_coverage is not None
    )
    exit_reasons: dict[str, int] = defaultdict(int)
    replay_exclusions: dict[str, int] = defaultdict(int)
    for event in events:
        if event.replay is not None and event.replay.exit_trigger_reason is not None:
            exit_reasons[event.replay.exit_trigger_reason] += 1
        if event.replay_exclusion_reason is not None:
            replay_exclusions[event.replay_exclusion_reason] += 1

    return SurgeEventExecutionMetrics(
        horizon=horizon,
        tau_id=tau_id,
        tau=tau,
        q_episode_count=len(events),
        eligible_early_event_count=len(early_events),
        detected_early_event_count=len(detected),
        event_recall=(
            Decimal(len(detected)) / Decimal(len(early_events)) if early_events else None
        ),
        actionable_entry_count=len(actionable),
        actionable_entry_recall=(
            Decimal(len(actionable)) / Decimal(len(early_events)) if early_events else None
        ),
        actionable_entry_low_quality_values=actionable_eq,
        median_actionable_entry_low_quality=_median(actionable_eq),
        warning_timing_early_count=timing_counts["EARLY"],
        warning_timing_ambiguous_count=timing_counts["AMBIGUOUS"],
        warning_timing_late_count=timing_counts["LATE"],
        warning_timing_missing_count=timing_counts["MISSING"],
        target_touch_interval_width_seconds=interval_widths,
        tau_boundary_censored_episode_count=censored_count,
        alerted_episode_count=len(alerted),
        false_alert_episode_count=len(false_alerts),
        complete_eligible_utc_days=complete_days,
        false_alert_episodes_per_complete_utc_day=(
            Decimal(len(false_alerts)) / Decimal(len(complete_days))
            if complete_days else None
        ),
        replay_attempt_count=len(replayed),
        cost_complete_fill_count=len(cost_complete),
        cost_complete_fill_coverage=(
            Decimal(len(cost_complete)) / Decimal(len(replayed)) if replayed else None
        ),
        lead_time_seconds=lead_values,
        median_lead_time_seconds=_median(lead_values),
        entry_low_quality_values=eq_values,
        mean_entry_low_quality=_mean(eq_values),
        median_entry_low_quality=_median(eq_values),
        capture_ratio_values=cr_values,
        mean_capture_ratio=_mean(cr_values),
        exit_giveback_values=gb_values,
        mean_exit_giveback=_mean(gb_values),
        maximum_adverse_excursion_values=mae_values,
        mean_maximum_adverse_excursion=_mean(mae_values),
        entry_cost_fraction_of_move_values=entry_cost_values,
        mean_entry_cost_fraction_of_move=_mean(entry_cost_values),
        after_cost_net_return_values=return_values,
        mean_after_cost_net_return=_mean(return_values),
        median_after_cost_net_return=_median(return_values),
        entry_fill_coverage_values=entry_coverage,
        exit_fill_coverage_values=exit_coverage,
        entry_order_status_counts=_surge_event_order_status_counts(events, "entry_order_status"),
        exit_order_status_counts=_surge_event_order_status_counts(events, "exit_order_status"),
        exit_trigger_reason_counts=MappingProxyType(dict(exit_reasons)),
        replay_exclusion_reasons=MappingProxyType(dict(replay_exclusions)),
        naive_breakout_episode_count=len(naive_alerts),
        naive_breakout_detected_early_event_count=len(naive_detected),
        naive_breakout_event_recall=(
            Decimal(len(naive_detected)) / Decimal(len(early_events))
            if early_events else None
        ),
        naive_breakout_false_alert_episode_count=len(naive_false_alerts),
        naive_breakout_false_alerts_per_complete_utc_day=(
            Decimal(len(naive_false_alerts)) / Decimal(len(complete_days))
            if complete_days else None
        ),
    )



def evaluate_surge_event_execution(
    series: Sequence[SurgeSymbolSeries],
    cohort: SurgeCohortBuildResult,
    entry_quotes_by_instrument: Mapping[str, Sequence[SurgeExecutionQuoteEvent]],
    exit_quotes_by_instrument: Mapping[str, Sequence[SurgeExecutionQuoteEvent]],
    *,
    entry_quantity: Decimal = Decimal("1"),
    tau_variants: Mapping[str, Sequence[tuple[str, timedelta]]] | None = None,
    early_probability_threshold: Decimal | None = None,
    config: SurgeEvaluationConfig | None = None,
) -> SurgeEventExecutionReport:
    """Join each Q episode's first alert to at most one point-in-time execution replay."""
    selected_config = config or SurgeEvaluationConfig()
    _require_conditional_evaluator_config(selected_config)
    if (
        not isinstance(entry_quantity, Decimal)
        or not entry_quantity.is_finite()
        or entry_quantity <= _ZERO
    ):
        raise ValueError("entry_quantity must be a finite positive Decimal.")
    for quote_map in (entry_quotes_by_instrument, exit_quotes_by_instrument):
        if not isinstance(quote_map, Mapping):
            raise ValueError("Execution quote inputs must be instrument-keyed mappings.")
        if any(
            not isinstance(quotes, Sequence)
            or any(not isinstance(quote, SurgeExecutionQuoteEvent) for quote in quotes)
            for quotes in quote_map.values()
        ):
            raise ValueError("Each instrument quote entry must be a sequence of quote events.")

    event_report = evaluate_surge_event_episodes(
        series,
        cohort,
        tau_variants=tau_variants,
        early_probability_threshold=early_probability_threshold,
        config=selected_config,
    )
    windows_by_horizon = _normalise_surge_event_windows(cohort.horizons, tau_variants)
    forecasts, _forecast_exclusions = _index_surge_event_forecasts(series, windows_by_horizon)
    rows_by_episode_horizon = _index_surge_event_rows(cohort) if cohort.episodes else {}
    series_by_instrument = {_instrument_key(item.instrument): item for item in series}
    execution_events: list[SurgeEventExecutionResult] = []
    execution_exclusions: dict[str, int] = defaultdict(int)
    threshold = (
        early_probability_threshold
        if early_probability_threshold is not None
        else selected_config.early_probability_threshold
    )
    horizon_durations = dict(cohort.horizons)
    for event in event_report.episodes:
        event_rows = rows_by_episode_horizon[(event.q_episode_id, event.horizon)]
        item = series_by_instrument[event.instrument_key]
        selected_alert = _select_surge_event_alert(
            event, event_rows, forecasts, threshold=threshold
        )
        naive_row = _first_naive_breakout_row(
            item, event_rows, horizon_durations[event.horizon], selected_config
        )
        result = _build_surge_event_execution_result(
            event, event_rows, item, selected_alert, naive_row,
            entry_quotes_by_instrument.get(event.instrument_key, ()),
            exit_quotes_by_instrument.get(event.instrument_key, ()),
            entry_quantity, selected_config, horizon_durations[event.horizon],
        )
        execution_events.append(result)
        if result.replay_exclusion_reason is not None:
            execution_exclusions[result.replay_exclusion_reason] += 1

    complete_days = _complete_eligible_utc_scan_days(series)
    overall_metrics: dict[str, SurgeEventExecutionMetrics] = {}
    cohort_metrics: dict[str, SurgeEventExecutionMetrics] = {}
    false_class_metrics: dict[str, SurgeEventExecutionMetrics] = {}
    for key, source_metrics in event_report.by_horizon_window.items():
        variant_events = [
            event for event in execution_events
            if event.horizon == source_metrics.horizon and event.tau_id == source_metrics.tau_id
        ]
        overall_metrics[key] = _summarise_surge_event_executions(
            variant_events, horizon=source_metrics.horizon,
            tau_id=source_metrics.tau_id, tau=source_metrics.tau,
            complete_days=complete_days,
        )
        for cohort_name, unseen in (("fitted", False), ("unseen", True)):
            selected_events = [
                event for event in variant_events if event.unseen_instrument is unseen
            ]
            cohort_series = tuple(
                item for item in series if item.unseen_instrument is unseen
            )
            cohort_complete_days = _complete_eligible_utc_scan_days(cohort_series)
            cohort_metrics[f"{key}|{cohort_name}"] = _summarise_surge_event_executions(
                selected_events, horizon=source_metrics.horizon,
                tau_id=source_metrics.tau_id, tau=source_metrics.tau,
                complete_days=cohort_complete_days,
            )
        for false_class in ("late_target_only", "stop_first", "no_event"):
            selected_events = [
                event for event in variant_events if event.false_alert_class == false_class
            ]
            false_class_metrics[f"{key}|{false_class}"] = _summarise_surge_event_executions(
                selected_events, horizon=source_metrics.horizon,
                tau_id=source_metrics.tau_id, tau=source_metrics.tau,
                complete_days=complete_days,
            )

    exclusions: dict[str, int] = defaultdict(int, event_report.exclusions)
    for reason, count in execution_exclusions.items():
        exclusions[reason] += count
    return SurgeEventExecutionReport(
        events=tuple(execution_events),
        by_horizon_window=MappingProxyType(overall_metrics),
        by_horizon_window_and_instrument_cohort=MappingProxyType(cohort_metrics),
        by_horizon_window_and_false_alert_class=MappingProxyType(false_class_metrics),
        exclusions=MappingProxyType(dict(exclusions)),
        empty_eligible_cohort=event_report.empty_eligible_cohort,
    )


def split_surge_conditional_cohort(
    rows: Sequence[SurgeCohortRow],
    *,
    train_fraction: Decimal = Decimal("0.70"),
    validation_fraction: Decimal = Decimal("0.15"),
    additional_embargo: timedelta = timedelta(0),
) -> SurgeCohortSplit:
    """Assign one stable split map; purge complete outcome windows by instrument/horizon."""
    if (
        not isinstance(train_fraction, Decimal)
        or not isinstance(validation_fraction, Decimal)
        or not train_fraction.is_finite()
        or not validation_fraction.is_finite()
        or train_fraction <= _ZERO
        or validation_fraction <= _ZERO
        or train_fraction + validation_fraction >= _ONE
    ):
        raise ValueError("Train/validation fractions must be positive Decimals summing below one.")
    if train_fraction != Decimal("0.70") or validation_fraction != Decimal("0.15"):
        raise ValueError("Temporal split fractions are frozen at 70/15/15.")
    if not isinstance(additional_embargo, timedelta) or additional_embargo < timedelta(0):
        raise ValueError("additional_embargo must be a non-negative timedelta.")
    row_ids = [row.row_id for row in rows]
    if len(set(row_ids)) != len(row_ids):
        raise ValueError("Cohort row IDs must be unique.")

    assignments: dict[str, str] = {}
    exclusions: dict[str, int] = defaultdict(int)
    train_cutoffs: dict[str, datetime] = {}
    calibration_cutoffs: dict[str, datetime] = {}
    validation_cutoffs: dict[str, datetime] = {}
    candidates: dict[tuple[str, str, str, str], list[SurgeCohortRow]] = defaultdict(list)
    rows_by_horizon: dict[str, list[SurgeCohortRow]] = defaultdict(list)
    for row in rows:
        rows_by_horizon[row.horizon].append(row)

    for horizon, horizon_rows in rows_by_horizon.items():
        seen_times = sorted(
            {row.feature_as_of for row in horizon_rows if not row.unseen_instrument}
        )
        if len(seen_times) < 12:
            for row in horizon_rows:
                if row.unseen_instrument:
                    candidates[
                        (row.instrument_key, row.timeframe, horizon, "unseen_instrument_test")
                    ].append(row)
                else:
                    assignments[row.row_id] = "insufficient_temporal_support"
                    exclusions["insufficient_temporal_support"] += 1
            continue

        train_index = max(
            2,
            min(
                len(seen_times) - 3,
                int(Decimal(len(seen_times)) * train_fraction + Decimal("0.5")),
            ),
        )
        validation_count = max(
            2, int(Decimal(len(seen_times)) * validation_fraction + Decimal("0.5"))
        )
        validation_count = min(validation_count, len(seen_times) - train_index - 1)
        validation_index = train_index + validation_count
        calibration_index = train_index + max(1, validation_count // 2)
        train_cutoff = seen_times[train_index]
        calibration_cutoff = seen_times[calibration_index]
        validation_cutoff = seen_times[validation_index]
        train_cutoffs[horizon] = train_cutoff
        calibration_cutoffs[horizon] = calibration_cutoff
        validation_cutoffs[horizon] = validation_cutoff

        for row in horizon_rows:
            if row.unseen_instrument:
                partition = "unseen_instrument_test"
                boundary = None
            elif row.feature_as_of < train_cutoff:
                partition = "train"
                boundary = train_cutoff
            elif row.feature_as_of < calibration_cutoff:
                partition = "calibration_fit"
                boundary = calibration_cutoff
            elif row.feature_as_of < validation_cutoff:
                partition = "validation_audit"
                boundary = validation_cutoff
            else:
                partition = "temporal_test"
                boundary = None
            if boundary is not None and row.outcome_end_at + additional_embargo >= boundary:
                assignments[row.row_id] = "outcome_crosses_partition_boundary"
                exclusions["outcome_crosses_partition_boundary"] += 1
                continue
            candidates[(row.instrument_key, row.timeframe, horizon, partition)].append(row)

    for (_instrument, _timeframe, _horizon, partition), grouped_rows in candidates.items():
        previous_end: datetime | None = None
        for row in sorted(grouped_rows, key=lambda value: (value.outcome_start_at, value.row_id)):
            if previous_end is not None and row.outcome_start_at <= previous_end:
                assignments[row.row_id] = "overlapping_outcome_window"
                exclusions["overlapping_outcome_window"] += 1
                continue
            assignments[row.row_id] = partition
            previous_end = row.outcome_end_at

    if set(assignments) != set(row_ids):
        raise ValueError("Every eligible row must have exactly one split or exclusion assignment.")
    return SurgeCohortSplit(
        assignments=MappingProxyType(assignments),
        exclusions=MappingProxyType(dict(exclusions)),
        train_cutoffs_by_horizon=MappingProxyType(train_cutoffs),
        calibration_cutoffs_by_horizon=MappingProxyType(calibration_cutoffs),
        validation_cutoffs_by_horizon=MappingProxyType(validation_cutoffs),
    )


def evaluate_surge_universe(
    series: Sequence[SurgeSymbolSeries],
    config: SurgeEvaluationConfig | None = None,
) -> SurgeEvaluationReport:
    """Evaluate frozen model/naive/buy-hold rules over a declared Spot universe.

    Complete-scan denominators require a forecast from every declared symbol
    at the same feature timestamp for the same horizon. Invalid, late, missing
    or incomplete rows are never coerced to negative outcomes.
    """
    if not series:
        raise ValueError("At least one symbol series is required.")
    selected_config = config or SurgeEvaluationConfig()
    instruments = [_instrument_key(item.instrument) for item in series]
    if len(set(instruments)) != len(instruments):
        raise ValueError("An evaluation universe cannot contain duplicate instruments.")
    timeframes = {item.timeframe for item in series}
    if len(timeframes) != 1:
        raise ValueError("All symbol series in a universe must use one timeframe.")

    observations: list[SurgeEvaluationObservation] = []
    exclusions: dict[str, int] = defaultdict(int)
    scan_times_by_horizon: dict[str, list[set[datetime]]] = defaultdict(list)
    frozen_horizons = dict(DEFAULT_SURGE_HORIZONS)
    universe_horizons = {
        point.forecast.horizon.name
        for item in series
        for point in item.forecasts
        if frozen_horizons.get(point.forecast.horizon.name) == point.forecast.horizon.duration
    }
    for item in series:
        candle_index: dict[datetime, int] = {}
        previous_open_time: datetime | None = None
        for candle in item.candles:
            if previous_open_time is not None and candle.open_time <= previous_open_time:
                raise ValueError("Candle open timestamps must be strictly increasing.")
            previous_open_time = candle.open_time
        for index, candle in enumerate(item.candles):
            if candle.close_time in candle_index:
                raise ValueError("Candle close timestamps must be unique.")
            candle_index[candle.close_time] = index
        point_keys: set[tuple[datetime, str]] = set()
        times_by_horizon: dict[str, set[datetime]] = defaultdict(set)
        for point in item.forecasts:
            key = (point.features.as_of, point.forecast.horizon.name)
            if key in point_keys:
                raise ValueError("A symbol cannot have duplicate forecasts for one time/horizon.")
            point_keys.add(key)
            times_by_horizon[point.forecast.horizon.name].add(point.features.as_of)
            row, exclusion = _build_observation(
                item,
                point,
                candle_index,
                selected_config,
            )
            if row is None:
                exclusions[exclusion or "ineligible"] += 1
            else:
                observations.append(row)
        for horizon_name in universe_horizons:
            scan_times_by_horizon[horizon_name].append(times_by_horizon.get(horizon_name, set()))

    complete_scan_times = {
        name: set.intersection(*scan_times_by_horizon.get(name, []))
        if scan_times_by_horizon.get(name)
        else set()
        for name, _duration in DEFAULT_SURGE_HORIZONS
    }
    complete_scans = {
        name: len(times) for name, times in complete_scan_times.items()
    }
    all_complete_scans = sum(complete_scans.values())
    by_horizon_rows: dict[str, list[SurgeEvaluationObservation]] = defaultdict(list)
    by_symbol_rows: dict[str, list[SurgeEvaluationObservation]] = defaultdict(list)
    by_day_rows: dict[str, list[SurgeEvaluationObservation]] = defaultdict(list)
    for row in observations:
        by_horizon_rows[row.horizon].append(row)
        by_symbol_rows[row.instrument_key].append(row)
        by_day_rows[row.feature_as_of.date().isoformat()].append(row)
    by_horizon = {
        name: _summarise(by_horizon_rows.get(name, ()), complete_scans.get(name, 0))
        for name, _duration in DEFAULT_SURGE_HORIZONS
    }
    by_symbol = {
        name: _summarise(rows, all_complete_scans)
        for name, rows in by_symbol_rows.items()
    }
    by_utc_day: dict[str, SurgeEvaluationMetrics] = {}
    for day, rows in by_day_rows.items():
        day_scans = sum(
            1
            for timestamps in complete_scan_times.values()
            for timestamp in timestamps
            if timestamp.date().isoformat() == day
        )
        by_utc_day[day] = _summarise(rows, day_scans)
    unseen_rows = [row for row in observations if row.unseen_instrument]
    report = SurgeEvaluationReport(
        observations=tuple(observations),
        overall=_summarise(observations, all_complete_scans),
        by_horizon=MappingProxyType(by_horizon),
        by_symbol=MappingProxyType(by_symbol),
        by_utc_day=MappingProxyType(by_utc_day),
        unseen_instruments=_summarise(unseen_rows, all_complete_scans),
        complete_scans_by_horizon=MappingProxyType(complete_scans),
        exclusions=MappingProxyType(dict(exclusions)),
    )
    return report
