"""Research-only sudden-surge event and execution-path evaluation.

This module consumes already-created forecasts and completed candles. It does
not train models, mutate registries, read owner stores, or submit orders.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_CEILING, ROUND_DOWN, Decimal
from types import MappingProxyType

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
    surge_probability_threshold: Decimal = Decimal("0.70")
    fee_rate_per_side: Decimal = _DEFAULT_SPREAD_FEE_SIDE
    slippage_basis_points_per_side: Decimal = _DEFAULT_SLIPPAGE_BPS_SIDE
    quote_budget: Decimal = _DEFAULT_QUOTE_BUDGET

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
        if not _ZERO <= self.fee_rate_per_side < Decimal("0.10"):
            raise ValueError("fee_rate_per_side must be in [0, 0.10).")
        if not _ZERO <= self.slippage_basis_points_per_side < Decimal("10000"):
            raise ValueError("slippage_basis_points_per_side must be in [0, 10000).")
        if self.quote_budget <= _ZERO:
            raise ValueError("quote_budget must be positive.")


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

    def __post_init__(self) -> None:
        object.__setattr__(self, "candles", tuple(self.candles))
        object.__setattr__(self, "forecasts", tuple(self.forecasts))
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
