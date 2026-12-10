"""05 — LEARNING & APPLICATION.

Owns historical outcome labelling, temporally safe dataset splitting, forecast
evaluation, model registry, orchestration, and application operations.

This initial implementation contains deterministic dataset/evaluation tooling.
It does not train, calibrate, or promote a production model.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import sqlite3
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_DOWN, Decimal
from pathlib import Path
from uuid import uuid4

from .ai_prediction_decision import (
    AIPredictionDecisionModule,
    ModelForecast,
    PredictionAssessment,
    PredictionError,
    PredictionFeatures,
    PredictionHorizon,
    TradeDecision,
)
from .foundation import (
    Clock,
    Instrument,
    MarketTicker,
    OrderRequest,
    OrderSide,
    OrderStatus,
    OrderType,
    SystemClock,
    TradeDirection,
)
from .market_intelligence import (
    Candle,
    MarketAnalysis,
    MarketContextEngine,
    MarketDataQualityValidator,
    MarketFeatureEngine,
    MarketIntelligenceModule,
    _timeframe_duration,
)
from .trading_execution import TradingExecutionModule

MODULE_ID = "05"
MODULE_NAME = "LEARNING & APPLICATION"

_ZERO = Decimal("0")
_ONE = Decimal("1")
_DEFAULT_SURGE_THRESHOLD = Decimal("0.05")
_DEFAULT_DIRECTIONAL_DEADBAND = Decimal("0.001")
_DEFAULT_INFERENCE_DELAY = timedelta(seconds=5)


def _has_partial_candles(candles: Sequence[Candle], timeframe: str) -> bool:
    """Reject misaligned or shortened candles without depending on newer report fields."""
    duration = _timeframe_duration(timeframe)
    amount = int(timeframe[:-1])
    unit = timeframe[-1]
    epoch_monday = datetime(1970, 1, 5, tzinfo=UTC)

    for candle in candles:
        opened = candle.open_time.astimezone(UTC)
        # Candle boundaries must be exact, including calendar week/month opens.
        if opened.microsecond != 0:
            return True

        if unit == "M":
            month_index = (opened.year * 12) + (opened.month - 1)
            aligned = (
                opened.day == 1
                and opened.hour == 0
                and opened.minute == 0
                and opened.second == 0
                and month_index % amount == 0
            )
            if not aligned:
                return True
            next_month_index = month_index + amount
            next_open = datetime(
                next_month_index // 12,
                (next_month_index % 12) + 1,
                1,
                tzinfo=UTC,
            )
        elif unit == "w":
            weeks = (opened - epoch_monday).days // 7
            aligned = (
                opened.weekday() == 0
                and opened.hour == 0
                and opened.minute == 0
                and opened.second == 0
                and weeks % amount == 0
            )
            if not aligned:
                return True
            next_open = opened + duration
        else:
            duration_ms = int(duration.total_seconds() * 1000)
            opened_ms = int(opened.timestamp() * 1000)
            if opened_ms % duration_ms != 0:
                return True
            next_open = opened + duration

        if candle.close_time != next_open - timedelta(milliseconds=1):
            return True

    return False


class LearningApplicationError(RuntimeError):
    """Base error for historical labelling and evaluation."""


class InvalidTrainingDataError(LearningApplicationError):
    """Raised when historical observations cannot safely be labelled."""


class IncompleteOutcomeWindowError(LearningApplicationError):
    """Raised when the requested forward horizon is not fully present."""


class InvalidEvaluationDataError(LearningApplicationError):
    """Raised when forecasts and outcomes cannot be compared safely."""


def _aware(value: datetime, name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware.")
    return value.astimezone(UTC)


def _finite_decimal(value: Decimal, name: str) -> None:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError(f"{name} must be a finite Decimal.")


def _probability(value: Decimal, name: str) -> None:
    _finite_decimal(value, name)
    if value < _ZERO or value > _ONE:
        raise ValueError(f"{name} must be between zero and one.")


@dataclass(frozen=True, slots=True)
class OutcomeLabel:
    """Observed forward return and excursion for one instrument/horizon.

    Returns are signed decimal fractions. A 0.05 value represents +5%; no
    arbitrary upper ceiling is imposed. Maximum favourable excursion is
    non-negative, while maximum adverse excursion is non-positive. A SHORT
    label means the market price moved down; it does not assert that the
    instrument or venue supports opening a short position.
    """

    instrument: Instrument
    timeframe: str
    horizon: PredictionHorizon
    feature_as_of: datetime
    outcome_end_time: datetime
    entry_price: Decimal
    exit_price: Decimal
    realised_return: Decimal
    maximum_favourable_return: Decimal
    maximum_adverse_return: Decimal
    direction: TradeDirection
    is_surge: bool

    def __post_init__(self) -> None:
        feature_as_of = _aware(self.feature_as_of, "feature_as_of")
        outcome_end_time = _aware(self.outcome_end_time, "outcome_end_time")
        if outcome_end_time <= feature_as_of:
            raise ValueError("Outcome end time must be later than feature time.")
        object.__setattr__(self, "feature_as_of", feature_as_of)
        object.__setattr__(self, "outcome_end_time", outcome_end_time)
        for name in (
            "entry_price",
            "exit_price",
            "realised_return",
            "maximum_favourable_return",
            "maximum_adverse_return",
        ):
            _finite_decimal(getattr(self, name), name)
        if self.entry_price <= _ZERO or self.exit_price <= _ZERO:
            raise ValueError("Outcome prices must be positive.")
        if self.maximum_favourable_return < _ZERO:
            raise ValueError("Maximum favourable return cannot be negative.")
        if self.maximum_adverse_return > _ZERO:
            raise ValueError("Maximum adverse return cannot be positive.")


@dataclass(frozen=True, slots=True)
class LabelledTrainingExample:
    """A prediction-time feature snapshot paired with a future-only outcome."""

    features: PredictionFeatures
    outcome: OutcomeLabel

    def __post_init__(self) -> None:
        if self.features.instrument != self.outcome.instrument:
            raise ValueError("Feature and outcome instruments do not match.")
        if self.features.timeframe != self.outcome.timeframe:
            raise ValueError("Feature and outcome timeframes do not match.")
        if self.features.as_of != self.outcome.feature_as_of:
            raise ValueError("Feature and outcome timestamps do not match.")


class HistoricalOutcomeLabeler:
    """Create forward labels from complete, normalised candle history."""

    def __init__(
        self,
        surge_excursion_threshold: Decimal = _DEFAULT_SURGE_THRESHOLD,
        directional_deadband: Decimal = _DEFAULT_DIRECTIONAL_DEADBAND,
        quality_validator: MarketDataQualityValidator | None = None,
    ) -> None:
        _finite_decimal(surge_excursion_threshold, "surge excursion threshold")
        _finite_decimal(directional_deadband, "directional deadband")
        if surge_excursion_threshold <= _ZERO:
            raise ValueError("Surge excursion threshold must be positive.")
        if directional_deadband < _ZERO or directional_deadband >= _ONE:
            raise ValueError("Directional deadband must be in [0, 1).")
        self.surge_excursion_threshold = surge_excursion_threshold
        self.directional_deadband = directional_deadband
        self.quality_validator = quality_validator or MarketDataQualityValidator()

    def label(
        self,
        features: PredictionFeatures,
        candles: Sequence[Candle],
        horizon: PredictionHorizon,
    ) -> OutcomeLabel:
        """Label one feature snapshot using candles strictly after its timestamp."""
        candle_index = self._validate_history(features.instrument, features.timeframe, candles)
        return self._label_validated(features, candles, candle_index, horizon)

    def label_many(
        self,
        feature_snapshots: Sequence[PredictionFeatures],
        candles: Sequence[Candle],
        horizon: PredictionHorizon,
    ) -> tuple[LabelledTrainingExample, ...]:
        """Label chronological snapshots; incomplete trailing horizons are omitted."""
        if not feature_snapshots:
            return ()
        instrument = feature_snapshots[0].instrument
        timeframe = feature_snapshots[0].timeframe
        candle_index = self._validate_history(instrument, timeframe, candles)

        previous_time = None
        for features in feature_snapshots:
            if features.instrument != instrument or features.timeframe != timeframe:
                raise InvalidTrainingDataError(
                    "Feature snapshots must use one instrument and timeframe per batch."
                )
            if previous_time is not None and features.as_of <= previous_time:
                raise InvalidTrainingDataError(
                    "Feature snapshots must be unique and strictly chronological."
                )
            previous_time = features.as_of

        output: list[LabelledTrainingExample] = []
        for features in feature_snapshots:
            try:
                outcome = self._label_validated(features, candles, candle_index, horizon)
            except IncompleteOutcomeWindowError:
                # The only silently omitted rows are snapshots near the end of the series
                # for which the requested future horizon has not yet elapsed.
                continue
            output.append(LabelledTrainingExample(features=features, outcome=outcome))
        return tuple(output)

    def _validate_history(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
    ) -> dict[object, int]:
        if not candles:
            raise InvalidTrainingDataError("Historical candle series is empty.")
        report = self.quality_validator.validate_candles(instrument, timeframe, candles)
        if not report.is_valid:
            raise InvalidTrainingDataError(
                "Historical candle series contains invalid, duplicate, or unordered rows."
            )
        if report.missing_intervals:
            raise InvalidTrainingDataError(
                "Historical candle series has missing intervals and cannot be safely labelled."
            )
        if _has_partial_candles(candles, timeframe):
            raise InvalidTrainingDataError(
                "Historical candle series contains partial candles and cannot be safely labelled."
            )
        return {candle.close_time: index for index, candle in enumerate(candles)}

    def _label_validated(
        self,
        features: PredictionFeatures,
        candles: Sequence[Candle],
        candle_index: dict[object, int],
        horizon: PredictionHorizon,
    ) -> OutcomeLabel:
        anchor_index = candle_index.get(features.as_of)
        if anchor_index is None:
            raise InvalidTrainingDataError(
                "Feature timestamp must equal the close time of a stored candle."
            )
        anchor = candles[anchor_index]
        if anchor.close != features.latest_close:
            raise InvalidTrainingDataError(
                "Feature close price does not match the anchor candle."
            )

        target_time = features.as_of + horizon.duration
        exit_index = next(
            (
                index
                for index in range(anchor_index + 1, len(candles))
                if candles[index].close_time >= target_time
            ),
            None,
        )
        if exit_index is None:
            raise IncompleteOutcomeWindowError(
                "Historical series does not cover the requested forward horizon."
            )

        future_candles = candles[anchor_index + 1 : exit_index + 1]
        if not future_candles:
            raise IncompleteOutcomeWindowError("No candles occur after the feature timestamp.")

        entry_price = anchor.close
        exit_price = future_candles[-1].close
        realised_return = (exit_price / entry_price) - _ONE
        max_high = max(candle.high for candle in future_candles)
        min_low = min(candle.low for candle in future_candles)
        favourable = max(_ZERO, (max_high / entry_price) - _ONE)
        adverse = min(_ZERO, (min_low / entry_price) - _ONE)

        if realised_return > self.directional_deadband:
            direction = TradeDirection.LONG
        elif realised_return < -self.directional_deadband:
            direction = TradeDirection.SHORT
        else:
            direction = TradeDirection.NO_TRADE

        surge_magnitude = max(favourable, abs(adverse), abs(realised_return))
        return OutcomeLabel(
            instrument=features.instrument,
            timeframe=features.timeframe,
            horizon=horizon,
            feature_as_of=features.as_of,
            outcome_end_time=future_candles[-1].close_time,
            entry_price=entry_price,
            exit_price=exit_price,
            realised_return=realised_return,
            maximum_favourable_return=favourable,
            maximum_adverse_return=adverse,
            direction=direction,
            is_surge=surge_magnitude >= self.surge_excursion_threshold,
        )


@dataclass(frozen=True, slots=True)
class WalkForwardSplit:
    """Chronological train/validation/test partitions after overlap purging."""

    training: tuple[LabelledTrainingExample, ...]
    validation: tuple[LabelledTrainingExample, ...]
    test: tuple[LabelledTrainingExample, ...]
    purged_training_count: int
    purged_validation_count: int
    validation_start: datetime
    test_start: datetime


class TemporalDatasetSplitter:
    """Split by unique timestamps and purge labels crossing partition boundaries."""

    def split(
        self,
        examples: Sequence[LabelledTrainingExample],
        training_fraction: float = 0.70,
        validation_fraction: float = 0.15,
        embargo: timedelta = timedelta(0),
    ) -> WalkForwardSplit:
        if not math.isfinite(training_fraction) or not math.isfinite(validation_fraction):
            raise ValueError("Split fractions must be finite.")
        if training_fraction <= 0 or validation_fraction <= 0:
            raise ValueError("Training and validation fractions must be positive.")
        if training_fraction + validation_fraction >= 1:
            raise ValueError("Training and validation fractions must sum to less than one.")
        if embargo < timedelta(0):
            raise ValueError("Embargo cannot be negative.")
        if not examples:
            raise InvalidTrainingDataError("Cannot split an empty training dataset.")

        ordered = tuple(sorted(examples, key=lambda item: item.features.as_of))
        first_horizon = ordered[0].outcome.horizon
        identities: set[tuple[str, str, str, object]] = set()
        for example in ordered:
            if example.outcome.horizon != first_horizon:
                raise InvalidTrainingDataError(
                    "A walk-forward split must contain one prediction horizon."
                )
            identity = (
                example.features.instrument.exchange_id,
                example.features.instrument.symbol,
                example.features.timeframe,
                example.features.as_of,
            )
            if identity in identities:
                raise InvalidTrainingDataError("Duplicate feature timestamp in training dataset.")
            identities.add(identity)

        timestamps = sorted({example.features.as_of for example in ordered})
        if len(timestamps) < 4:
            raise InvalidTrainingDataError(
                "At least four unique timestamps are required for train/validation/test splits."
            )
        validation_index = max(1, int(len(timestamps) * training_fraction))
        test_index = max(
            validation_index + 1,
            int(len(timestamps) * (training_fraction + validation_fraction)),
        )
        if test_index >= len(timestamps):
            raise InvalidTrainingDataError(
                "Split fractions leave an empty validation or test partition."
            )

        validation_start = timestamps[validation_index]
        test_start = timestamps[test_index]
        initial_training = tuple(
            item for item in ordered if item.features.as_of < validation_start
        )
        initial_validation = tuple(
            item for item in ordered if validation_start <= item.features.as_of < test_start
        )
        test = tuple(item for item in ordered if item.features.as_of >= test_start)

        training = tuple(
            item
            for item in initial_training
            if item.outcome.outcome_end_time < validation_start - embargo
        )
        validation = tuple(
            item
            for item in initial_validation
            if item.outcome.outcome_end_time < test_start - embargo
        )
        purged_training = len(initial_training) - len(training)
        purged_validation = len(initial_validation) - len(validation)

        if not training or not validation or not test:
            raise InvalidTrainingDataError(
                "Purging removed an entire partition; collect more history or revise split ratios."
            )
        return WalkForwardSplit(
            training=training,
            validation=validation,
            test=test,
            purged_training_count=purged_training,
            purged_validation_count=purged_validation,
            validation_start=validation_start,
            test_start=test_start,
        )


@dataclass(frozen=True, slots=True)
class ForecastEvaluationExample:
    """An out-of-sample forecast paired with its realised future outcome."""

    features: PredictionFeatures
    forecast: ModelForecast
    outcome: OutcomeLabel

    def __post_init__(self) -> None:
        if self.features.instrument != self.outcome.instrument:
            raise InvalidEvaluationDataError("Feature and outcome instruments do not match.")
        if self.features.timeframe != self.outcome.timeframe:
            raise InvalidEvaluationDataError("Feature and outcome timeframes do not match.")
        if self.features.as_of != self.outcome.feature_as_of:
            raise InvalidEvaluationDataError("Feature and outcome timestamps do not match.")
        if self.forecast.horizon != self.outcome.horizon:
            raise InvalidEvaluationDataError("Forecast and outcome horizons do not match.")
        if self.forecast.training_data_cutoff >= self.features.as_of:
            raise InvalidEvaluationDataError(
                "Forecast training cutoff must precede its evaluation feature time."
            )
        if self.forecast.generated_at < self.features.as_of:
            raise InvalidEvaluationDataError(
                "Forecast generation cannot precede its feature timestamp."
            )


@dataclass(frozen=True, slots=True)
class ForecastEvaluationMetrics:
    """Aggregate probability, direction, return and interval metrics."""

    sample_count: int
    directional_accuracy: Decimal
    directional_brier_score: Decimal
    surge_brier_score: Decimal
    expected_return_mean_absolute_error: Decimal
    prediction_interval_coverage: Decimal
    surge_precision: Decimal | None
    surge_recall: Decimal | None


class ForecastEvaluator:
    """Evaluate forecasts only against matching, future-only realised outcomes."""

    def __init__(
        self,
        surge_probability_threshold: Decimal = Decimal("0.50"),
        maximum_inference_delay: timedelta = _DEFAULT_INFERENCE_DELAY,
    ) -> None:
        _probability(surge_probability_threshold, "surge probability threshold")
        if maximum_inference_delay < timedelta(0):
            raise ValueError("Maximum inference delay cannot be negative.")
        self.surge_probability_threshold = surge_probability_threshold
        self.maximum_inference_delay = maximum_inference_delay

    def evaluate(
        self,
        examples: Sequence[ForecastEvaluationExample],
    ) -> ForecastEvaluationMetrics:
        if not examples:
            raise InvalidEvaluationDataError("Cannot evaluate an empty forecast dataset.")
        horizons = {example.forecast.horizon for example in examples}
        if len(horizons) != 1:
            raise InvalidEvaluationDataError(
                "An evaluation batch must contain exactly one prediction horizon."
            )

        correct_directions = 0
        directional_brier = _ZERO
        surge_brier = _ZERO
        return_absolute_error = _ZERO
        covered_intervals = 0
        true_positive = 0
        false_positive = 0
        false_negative = 0

        for example in examples:
            forecast = example.forecast
            features = example.features
            outcome = example.outcome
            if forecast.generated_at > features.as_of + self.maximum_inference_delay:
                raise InvalidEvaluationDataError(
                    "Forecast was generated too late for the historical feature timestamp."
                )

            neutral_probability = _ONE - forecast.probability_up - forecast.probability_down
            if (
                forecast.probability_up > forecast.probability_down
                and forecast.probability_up > neutral_probability
            ):
                predicted_direction = TradeDirection.LONG
            elif (
                forecast.probability_down > forecast.probability_up
                and forecast.probability_down > neutral_probability
            ):
                predicted_direction = TradeDirection.SHORT
            else:
                # Ties and a dominant neutral class are treated conservatively.
                predicted_direction = TradeDirection.NO_TRADE
            if predicted_direction is outcome.direction:
                correct_directions += 1

            actual_direction = outcome.direction
            for direction, probability in (
                (TradeDirection.LONG, forecast.probability_up),
                (TradeDirection.SHORT, forecast.probability_down),
                (TradeDirection.NO_TRADE, neutral_probability),
            ):
                target = _ONE if direction is actual_direction else _ZERO
                directional_brier += (probability - target) ** 2

            actual_surge = _ONE if outcome.is_surge else _ZERO
            surge_brier += (forecast.surge_probability - actual_surge) ** 2
            return_absolute_error += abs(forecast.expected_return - outcome.realised_return)
            if (
                forecast.lower_return_bound
                <= outcome.realised_return
                <= forecast.upper_return_bound
            ):
                covered_intervals += 1

            predicted_surge = forecast.surge_probability >= self.surge_probability_threshold
            if predicted_surge and outcome.is_surge:
                true_positive += 1
            elif predicted_surge and not outcome.is_surge:
                false_positive += 1
            elif not predicted_surge and outcome.is_surge:
                false_negative += 1

        count = Decimal(len(examples))
        precision_denominator = true_positive + false_positive
        recall_denominator = true_positive + false_negative
        return ForecastEvaluationMetrics(
            sample_count=len(examples),
            directional_accuracy=Decimal(correct_directions) / count,
            directional_brier_score=directional_brier / count,
            surge_brier_score=surge_brier / count,
            expected_return_mean_absolute_error=return_absolute_error / count,
            prediction_interval_coverage=Decimal(covered_intervals) / count,
            surge_precision=(
                Decimal(true_positive) / Decimal(precision_denominator)
                if precision_denominator
                else None
            ),
            surge_recall=(
                Decimal(true_positive) / Decimal(recall_denominator)
                if recall_denominator
                else None
            ),
        )


class LearningApplicationModule:
    """Facade for deterministic historical labels, temporal splits and evaluation."""

    def __init__(
        self,
        outcome_labeler: HistoricalOutcomeLabeler | None = None,
        dataset_splitter: TemporalDatasetSplitter | None = None,
        forecast_evaluator: ForecastEvaluator | None = None,
    ) -> None:
        self.outcome_labeler = outcome_labeler or HistoricalOutcomeLabeler()
        self.dataset_splitter = dataset_splitter or TemporalDatasetSplitter()
        self.forecast_evaluator = forecast_evaluator or ForecastEvaluator()
        self.feature_engine = MarketFeatureEngine()
        self.context_engine = MarketContextEngine()
        self.quality_validator = MarketDataQualityValidator()

    def build_historical_analysis(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
        minimum_history_candles: int = 21,
        maximum_feature_lookback_candles: int = 100,
    ) -> tuple[MarketAnalysis, ...]:
        """Create rolling feature snapshots from bounded, past-only candle windows.

        The bounded lookback prevents quadratic work and ensures each snapshot
        contains no observations later than its own feature timestamp.
        """
        if minimum_history_candles < 21:
            raise ValueError("At least 21 warm-up candles are required for current features.")
        if maximum_feature_lookback_candles < minimum_history_candles:
            raise ValueError("Maximum feature lookback cannot be shorter than warm-up history.")
        report = self.quality_validator.validate_candles(instrument, timeframe, candles)
        if not report.is_valid or report.missing_intervals:
            raise InvalidTrainingDataError(
                "Cannot build historical features from an invalid or incomplete candle series."
            )
        if _has_partial_candles(candles, timeframe):
            raise InvalidTrainingDataError(
                "Cannot build historical features from a series containing partial candles."
            )

        output: list[MarketAnalysis] = []
        for index in range(minimum_history_candles, len(candles) + 1):
            window_start = max(0, index - maximum_feature_lookback_candles)
            history = candles[window_start:index]
            features = self.feature_engine.calculate(instrument, timeframe, history)
            context = self.context_engine.classify(features)
            quality = self.quality_validator.validate_candles(
                instrument,
                timeframe,
                history,
            )
            output.append(
                MarketAnalysis(
                    instrument=instrument,
                    timeframe=timeframe,
                    quality=quality,
                    features=features,
                    context=context,
                )
            )
        return tuple(output)

    def label_historical_examples(
        self,
        analyses: Sequence[MarketAnalysis],
        candles: Sequence[Candle],
        horizon: PredictionHorizon,
    ) -> tuple[LabelledTrainingExample, ...]:
        features = tuple(PredictionFeatures.from_analysis(item) for item in analyses)
        return self.outcome_labeler.label_many(features, candles, horizon)

    def create_walk_forward_split(
        self,
        examples: Sequence[LabelledTrainingExample],
        training_fraction: float = 0.70,
        validation_fraction: float = 0.15,
        embargo: timedelta = timedelta(0),
    ) -> WalkForwardSplit:
        return self.dataset_splitter.split(
            examples,
            training_fraction=training_fraction,
            validation_fraction=validation_fraction,
            embargo=embargo,
        )

    def evaluate_forecasts(
        self,
        examples: Sequence[ForecastEvaluationExample],
    ) -> ForecastEvaluationMetrics:
        return self.forecast_evaluator.evaluate(examples)


# =============================================================================
# 8. Local paper-application runtime and orchestration
# =============================================================================


@dataclass(frozen=True, slots=True)
class ApplicationRuntimeConfig:
    """Resource-aware local orchestration settings.

    The universe is discovered dynamically on every cycle. The per-cycle
    instrument count is a rotating work batch, not a permanent symbol allowlist.
    """

    quote_asset: str = "USDT"
    market_type: str = "crypto"
    timeframe: str = "1m"
    candle_history_limit: int = 100
    minimum_history_candles: int = 21
    maximum_instruments_per_cycle: int = 50
    maximum_orders_per_cycle: int = 5
    order_notional: Decimal = Decimal("50")
    cycle_interval_seconds: float = 60.0
    maximum_ticker_age_seconds: float = 5.0
    stop_loss_fraction: Decimal | None = Decimal("0.03")
    take_profit_fraction: Decimal | None = None
    database_path: str = "data/application.sqlite3"
    prediction_horizons: tuple[PredictionHorizon, ...] = (
        PredictionHorizon("1h", timedelta(hours=1)),
        PredictionHorizon("4h", timedelta(hours=4)),
        PredictionHorizon("24h", timedelta(hours=24)),
    )
    exchange_id: str | None = None

    def __post_init__(self) -> None:
        quote = self.quote_asset.strip().upper()
        market = self.market_type.strip().lower()
        timeframe = self.timeframe.strip()
        if not quote:
            raise ValueError("application quote_asset cannot be empty.")
        if not market:
            raise ValueError("application market_type cannot be empty.")
        _timeframe_duration(timeframe)
        if self.minimum_history_candles < 21:
            raise ValueError("application minimum history must be at least 21 candles.")
        if self.candle_history_limit < self.minimum_history_candles:
            raise ValueError("application candle history is shorter than minimum history.")
        if self.maximum_instruments_per_cycle < 1:
            raise ValueError("maximum_instruments_per_cycle must be positive.")
        if self.maximum_orders_per_cycle < 1:
            raise ValueError("maximum_orders_per_cycle must be positive.")
        _finite_decimal(self.order_notional, "application order_notional")
        if self.order_notional < _ZERO:
            raise ValueError("application order_notional cannot be negative.")
        if not math.isfinite(self.cycle_interval_seconds) or self.cycle_interval_seconds <= 0:
            raise ValueError("cycle_interval_seconds must be finite and positive.")
        if (
            not math.isfinite(self.maximum_ticker_age_seconds)
            or self.maximum_ticker_age_seconds <= 0
        ):
            raise ValueError("maximum_ticker_age_seconds must be finite and positive.")
        for name, value in (
            ("stop_loss_fraction", self.stop_loss_fraction),
            ("take_profit_fraction", self.take_profit_fraction),
        ):
            if value is not None:
                _finite_decimal(value, name)
                if value <= _ZERO or value >= _ONE:
                    raise ValueError(f"{name} must be greater than zero and less than one.")
        if self.stop_loss_fraction is None and self.take_profit_fraction is None:
            raise ValueError("At least one protective-exit fraction must be configured.")
        if not self.database_path.strip():
            raise ValueError("application database_path cannot be empty.")
        if not self.prediction_horizons:
            raise ValueError("At least one prediction horizon is required.")
        horizon_names = [horizon.name for horizon in self.prediction_horizons]
        if len(horizon_names) != len(set(horizon_names)):
            raise ValueError("Prediction horizon names must be unique.")
        object.__setattr__(self, "quote_asset", quote)
        object.__setattr__(self, "market_type", market)
        object.__setattr__(self, "timeframe", timeframe)
        if self.exchange_id is not None:
            exchange = self.exchange_id.strip().lower()
            if not exchange:
                raise ValueError("exchange_id cannot be empty when supplied.")
            object.__setattr__(self, "exchange_id", exchange)

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> ApplicationRuntimeConfig:
        """Build explicit runtime settings from an environment mapping."""
        try:
            order_notional = Decimal(environ.get("APP_PAPER_ORDER_NOTIONAL", "50"))
            cycle_interval = float(environ.get("APP_CYCLE_INTERVAL_SECONDS", "60"))
            ticker_age = float(environ.get("APP_MAX_TICKER_AGE_SECONDS", "5"))
            stop_text = environ.get("APP_STOP_LOSS_FRACTION", "0.03").strip()
            take_profit_text = environ.get("APP_TAKE_PROFIT_FRACTION", "").strip()
            stop_loss_fraction = Decimal(stop_text) if stop_text else None
            take_profit_fraction = Decimal(take_profit_text) if take_profit_text else None
            history_limit = int(environ.get("APP_CANDLE_HISTORY_LIMIT", "100"))
            minimum_history = int(environ.get("APP_MINIMUM_HISTORY_CANDLES", "21"))
            instruments_per_cycle = int(environ.get("APP_MAX_INSTRUMENTS_PER_CYCLE", "50"))
            orders_per_cycle = int(environ.get("APP_MAX_ORDERS_PER_CYCLE", "5"))
        except (ValueError, ArithmeticError) as exc:
            message = "Application environment contains an invalid numeric setting."
            raise ValueError(message) from exc

        return cls(
            quote_asset=environ.get("APP_QUOTE_ASSET", "USDT"),
            market_type=environ.get("APP_MARKET_TYPE", "crypto"),
            timeframe=environ.get("APP_TIMEFRAME", "1m"),
            candle_history_limit=history_limit,
            minimum_history_candles=minimum_history,
            maximum_instruments_per_cycle=instruments_per_cycle,
            maximum_orders_per_cycle=orders_per_cycle,
            order_notional=order_notional,
            cycle_interval_seconds=cycle_interval,
            maximum_ticker_age_seconds=ticker_age,
            stop_loss_fraction=stop_loss_fraction,
            take_profit_fraction=take_profit_fraction,
            database_path=environ.get(
                "APP_DATABASE_PATH",
                "data/application.sqlite3",
            ),
            exchange_id=environ.get("APP_EXCHANGE_ID") or None,
        )


def _application_instrument_key(instrument: Instrument) -> str:
    """Canonical identity used for rotation and decision idempotency."""
    return "|".join(
        (
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol,
        )
    )


def _application_milliseconds(value: datetime, name: str) -> int:
    return int(_aware(value, name).timestamp() * 1000)


def _application_datetime(value: int | None) -> datetime | None:
    return datetime.fromtimestamp(value / 1000, tz=UTC) if value is not None else None


def _estimate_round_trip_cost(
    ticker: MarketTicker,
    fee_rate: Decimal,
    slippage_basis_points: Decimal,
) -> Decimal | None:
    """Estimate observable spread plus two-sided fee and slippage costs.

    A missing or crossed bid/ask produces no estimate and therefore forces the
    AI decision engine to abstain. The cost is a fraction, not a percentage.
    """
    if ticker.bid_price is None or ticker.ask_price is None:
        return None
    if ticker.bid_price <= _ZERO or ticker.ask_price < ticker.bid_price:
        return None
    midpoint = (ticker.bid_price + ticker.ask_price) / Decimal("2")
    if midpoint <= _ZERO:
        return None
    spread_fraction = (ticker.ask_price - ticker.bid_price) / midpoint
    two_sided_fees = fee_rate * Decimal("2")
    two_sided_slippage = (
        slippage_basis_points / Decimal("10000")
    ) * Decimal("2")
    return spread_fraction + two_sided_fees + two_sided_slippage


def _application_round_down(quantity: Decimal, increment: Decimal | None) -> Decimal:
    """Respect provider quantity precision without inventing a precision rule."""
    if increment is None:
        return quantity
    steps = (quantity / increment).to_integral_value(rounding=ROUND_DOWN)
    return steps * increment


@dataclass(frozen=True, slots=True)
class ApplicationDecisionRecord:
    """Auditable model decision or explicit system NO_TRADE abstention."""

    decision_id: str
    cycle_id: str
    instrument: Instrument
    horizon_name: str
    direction: TradeDirection
    assessed_at: datetime
    reasons: tuple[str, ...]
    confidence: Decimal | None = None
    expected_return: Decimal | None = None
    probability_up: Decimal | None = None
    probability_down: Decimal | None = None
    surge_probability: Decimal | None = None
    estimated_round_trip_cost: Decimal | None = None
    model_id: str | None = None
    model_version: str | None = None
    client_order_id: str | None = None
    order_status: OrderStatus | None = None

    def __post_init__(self) -> None:
        if not self.decision_id.strip() or not self.cycle_id.strip():
            raise ValueError("Application decision and cycle IDs cannot be empty.")
        if not self.horizon_name.strip():
            raise ValueError("Application decision horizon cannot be empty.")
        object.__setattr__(self, "assessed_at", _aware(self.assessed_at, "assessed_at"))
        if not self.reasons:
            raise ValueError("Every application decision requires at least one reason.")
        for name in (
            "confidence",
            "probability_up",
            "probability_down",
            "surge_probability",
        ):
            value = getattr(self, name)
            if value is not None:
                _probability(value, name)
        for name in ("expected_return", "estimated_round_trip_cost"):
            value = getattr(self, name)
            if value is not None:
                _finite_decimal(value, name)
        if self.estimated_round_trip_cost is not None and self.estimated_round_trip_cost < _ZERO:
            raise ValueError("Estimated round-trip cost cannot be negative.")


@dataclass(frozen=True, slots=True)
class ApplicationIssue:
    """Sanitised operational issue; exception messages/secrets are not persisted."""

    cycle_id: str
    stage: str
    exception_type: str
    occurred_at: datetime
    instrument_key: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "occurred_at", _aware(self.occurred_at, "occurred_at"))
        if not self.cycle_id or not self.stage or not self.exception_type:
            raise ValueError("Application issue identity fields cannot be empty.")


@dataclass(frozen=True, slots=True)
class ApplicationCycleSummary:
    """Immutable result of one application orchestration cycle."""

    cycle_id: str
    started_at: datetime
    completed_at: datetime
    status: str
    discovered_instruments: int
    selected_instruments: int
    processed_instruments: int
    decisions_recorded: int
    no_trade_decisions: int
    directional_decisions: int
    orders_submitted: int
    orders_filled: int
    orders_rejected: int
    execution_skips: int
    protective_order_updates: int
    error_count: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "started_at", _aware(self.started_at, "started_at"))
        object.__setattr__(self, "completed_at", _aware(self.completed_at, "completed_at"))
        if self.completed_at < self.started_at:
            raise ValueError("Application cycle completion precedes its start.")
        if self.status not in {"completed", "degraded", "failed"}:
            raise ValueError("Application cycle status is unsupported.")
        for name in (
            "discovered_instruments",
            "selected_instruments",
            "processed_instruments",
            "decisions_recorded",
            "no_trade_decisions",
            "directional_decisions",
            "orders_submitted",
            "orders_filled",
            "orders_rejected",
            "execution_skips",
            "protective_order_updates",
            "error_count",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative.")


@dataclass(frozen=True, slots=True)
class ApplicationHealthSnapshot:
    """Real runtime status suitable for a future local dashboard/API."""

    scheduler_running: bool
    model_ready: bool
    last_cycle: ApplicationCycleSummary | None
    quote_asset: str


class ApplicationRunStore:
    """Separate local audit store for cycles, decisions, issues and rotation state."""

    def __init__(self, database_path: str = "data/application.sqlite3") -> None:
        if not database_path.strip():
            raise ValueError("Application database path cannot be empty.")
        self.database_path = database_path
        if database_path != ":memory:":
            Path(database_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        try:
            self._connection = sqlite3.connect(
                database_path,
                check_same_thread=False,
                timeout=10.0,
            )
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA busy_timeout = 10000")
            if database_path != ":memory:":
                self._connection.execute("PRAGMA journal_mode = WAL")
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS application_cycles (
                    cycle_id TEXT PRIMARY KEY,
                    started_at_ms INTEGER NOT NULL,
                    completed_at_ms INTEGER,
                    status TEXT NOT NULL,
                    discovered_instruments INTEGER NOT NULL DEFAULT 0,
                    selected_instruments INTEGER NOT NULL DEFAULT 0,
                    processed_instruments INTEGER NOT NULL DEFAULT 0,
                    decisions_recorded INTEGER NOT NULL DEFAULT 0,
                    no_trade_decisions INTEGER NOT NULL DEFAULT 0,
                    directional_decisions INTEGER NOT NULL DEFAULT 0,
                    orders_submitted INTEGER NOT NULL DEFAULT 0,
                    orders_filled INTEGER NOT NULL DEFAULT 0,
                    orders_rejected INTEGER NOT NULL DEFAULT 0,
                    execution_skips INTEGER NOT NULL DEFAULT 0,
                    protective_order_updates INTEGER NOT NULL DEFAULT 0,
                    error_count INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS application_decisions (
                    decision_id TEXT PRIMARY KEY,
                    cycle_id TEXT NOT NULL REFERENCES application_cycles(cycle_id),
                    exchange_id TEXT NOT NULL,
                    market_type TEXT NOT NULL,
                    product_type TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    base_asset TEXT NOT NULL,
                    quote_asset TEXT NOT NULL,
                    horizon_name TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    assessed_at_ms INTEGER NOT NULL,
                    reasons_json TEXT NOT NULL,
                    confidence TEXT,
                    expected_return TEXT,
                    probability_up TEXT,
                    probability_down TEXT,
                    surge_probability TEXT,
                    estimated_round_trip_cost TEXT,
                    model_id TEXT,
                    model_version TEXT,
                    client_order_id TEXT,
                    order_status TEXT,
                    UNIQUE(cycle_id, exchange_id, market_type, product_type, symbol, horizon_name)
                );

                CREATE TABLE IF NOT EXISTS application_issues (
                    issue_id TEXT PRIMARY KEY,
                    cycle_id TEXT NOT NULL REFERENCES application_cycles(cycle_id),
                    stage TEXT NOT NULL,
                    exception_type TEXT NOT NULL,
                    occurred_at_ms INTEGER NOT NULL,
                    instrument_key TEXT
                );

                CREATE TABLE IF NOT EXISTS application_state (
                    state_key TEXT PRIMARY KEY,
                    state_value TEXT NOT NULL,
                    updated_at_ms INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_application_cycles_started
                    ON application_cycles (started_at_ms DESC);
                CREATE INDEX IF NOT EXISTS idx_application_decisions_cycle
                    ON application_decisions (cycle_id, assessed_at_ms);
                CREATE INDEX IF NOT EXISTS idx_application_issues_cycle
                    ON application_issues (cycle_id, occurred_at_ms);
                """
            )
        except sqlite3.Error as exc:
            message = "Could not initialise the application audit store."
            raise LearningApplicationError(message) from exc
        self._lock = threading.RLock()
        self._closed = False

    def start_cycle(self, cycle_id: str, started_at: datetime) -> None:
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    self._connection.execute(
                        """
                        INSERT INTO application_cycles (cycle_id, started_at_ms, status)
                        VALUES (?, ?, 'running')
                        """,
                        (cycle_id, _application_milliseconds(started_at, "started_at")),
                    )
            except sqlite3.Error as exc:
                message = "Could not persist application cycle start."
                raise LearningApplicationError(message) from exc

    def record_decision(self, record: ApplicationDecisionRecord) -> None:
        instrument = record.instrument
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    self._connection.execute(
                        """
                        INSERT OR REPLACE INTO application_decisions (
                            decision_id, cycle_id, exchange_id, market_type,
                            product_type, symbol, base_asset, quote_asset,
                            horizon_name, direction, assessed_at_ms, reasons_json,
                            confidence, expected_return, probability_up,
                            probability_down, surge_probability,
                            estimated_round_trip_cost, model_id, model_version,
                            client_order_id, order_status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            record.decision_id,
                            record.cycle_id,
                            instrument.exchange_id,
                            instrument.market_type,
                            instrument.product_type,
                            instrument.symbol,
                            instrument.base_asset,
                            instrument.quote_asset,
                            record.horizon_name,
                            record.direction.value,
                            _application_milliseconds(record.assessed_at, "assessed_at"),
                            json.dumps(record.reasons, separators=(",", ":")),
                            str(record.confidence) if record.confidence is not None else None,
                            str(record.expected_return)
                            if record.expected_return is not None
                            else None,
                            (
                                str(record.probability_up)
                                if record.probability_up is not None
                                else None
                            ),
                            str(record.probability_down)
                            if record.probability_down is not None
                            else None,
                            str(record.surge_probability)
                            if record.surge_probability is not None
                            else None,
                            str(record.estimated_round_trip_cost)
                            if record.estimated_round_trip_cost is not None
                            else None,
                            record.model_id,
                            record.model_version,
                            record.client_order_id,
                            record.order_status.value if record.order_status is not None else None,
                        ),
                    )
            except sqlite3.Error as exc:
                raise LearningApplicationError("Could not persist application decision.") from exc

    def record_issue(self, issue: ApplicationIssue) -> None:
        issue_id = uuid4().hex
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    self._connection.execute(
                        """
                        INSERT INTO application_issues (
                            issue_id, cycle_id, stage, exception_type,
                            occurred_at_ms, instrument_key
                        ) VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            issue_id,
                            issue.cycle_id,
                            issue.stage,
                            issue.exception_type,
                            _application_milliseconds(issue.occurred_at, "occurred_at"),
                            issue.instrument_key,
                        ),
                    )
            except sqlite3.Error as exc:
                raise LearningApplicationError("Could not persist application issue.") from exc

    def finish_cycle(self, summary: ApplicationCycleSummary) -> None:
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    self._connection.execute(
                        """
                        UPDATE application_cycles SET
                            completed_at_ms = ?, status = ?,
                            discovered_instruments = ?, selected_instruments = ?,
                            processed_instruments = ?, decisions_recorded = ?,
                            no_trade_decisions = ?, directional_decisions = ?,
                            orders_submitted = ?, orders_filled = ?, orders_rejected = ?,
                            execution_skips = ?, protective_order_updates = ?, error_count = ?
                        WHERE cycle_id = ?
                        """,
                        (
                            _application_milliseconds(summary.completed_at, "completed_at"),
                            summary.status,
                            summary.discovered_instruments,
                            summary.selected_instruments,
                            summary.processed_instruments,
                            summary.decisions_recorded,
                            summary.no_trade_decisions,
                            summary.directional_decisions,
                            summary.orders_submitted,
                            summary.orders_filled,
                            summary.orders_rejected,
                            summary.execution_skips,
                            summary.protective_order_updates,
                            summary.error_count,
                            summary.cycle_id,
                        ),
                    )
            except sqlite3.Error as exc:
                message = "Could not persist application cycle result."
                raise LearningApplicationError(message) from exc

    def get_rotation_cursor(self, scope: str) -> str | None:
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                "SELECT state_value FROM application_state WHERE state_key = ?",
                (f"rotation:{scope}",),
            ).fetchone()
            return str(row["state_value"]) if row is not None else None

    def set_rotation_cursor(self, scope: str, instrument_key: str, updated_at: datetime) -> None:
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    self._connection.execute(
                        """
                        INSERT INTO application_state (state_key, state_value, updated_at_ms)
                        VALUES (?, ?, ?)
                        ON CONFLICT(state_key) DO UPDATE SET
                            state_value = excluded.state_value,
                            updated_at_ms = excluded.updated_at_ms
                        """,
                        (
                            f"rotation:{scope}",
                            instrument_key,
                            _application_milliseconds(updated_at, "cursor updated_at"),
                        ),
                    )
            except sqlite3.Error as exc:
                raise LearningApplicationError("Could not persist market-universe cursor.") from exc

    def latest_cycle(self) -> ApplicationCycleSummary | None:
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                "SELECT * FROM application_cycles WHERE completed_at_ms IS NOT NULL "
                "ORDER BY started_at_ms DESC LIMIT 1"
            ).fetchone()
        if row is None:
            return None
        return self._summary_from_row(row)

    def recent_cycles(self, limit: int = 50) -> tuple[ApplicationCycleSummary, ...]:
        if limit < 1:
            raise ValueError("Cycle history limit must be positive.")
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                "SELECT * FROM application_cycles WHERE completed_at_ms IS NOT NULL "
                "ORDER BY started_at_ms DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return tuple(self._summary_from_row(row) for row in rows)

    def recent_decisions(self, limit: int = 100) -> tuple[dict[str, str | None], ...]:
        """Return safe dashboard fields; no secrets or raw payloads are stored here."""
        if limit < 1:
            raise ValueError("Decision history limit must be positive.")
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                """
                SELECT cycle_id, exchange_id, market_type, product_type,
                    symbol, quote_asset, horizon_name, direction, assessed_at_ms,
                    reasons_json, confidence, expected_return, surge_probability,
                    model_id, model_version, client_order_id, order_status
                FROM application_decisions
                ORDER BY assessed_at_ms DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return tuple(
            {
                "cycle_id": str(row["cycle_id"]),
                "exchange_id": str(row["exchange_id"]),
                "market_type": str(row["market_type"]),
                "product_type": str(row["product_type"]),
                "symbol": str(row["symbol"]),
                "quote_asset": str(row["quote_asset"]),
                "horizon_name": str(row["horizon_name"]),
                "direction": str(row["direction"]),
                "assessed_at": (
                    datetime.fromtimestamp(
                        int(row["assessed_at_ms"]) / 1000,
                        tz=UTC,
                    ).isoformat()
                    if row["assessed_at_ms"] is not None
                    else None
                ),
                "reasons_json": str(row["reasons_json"]),
                "confidence": str(row["confidence"]) if row["confidence"] is not None else None,
                "expected_return": (
                    str(row["expected_return"]) if row["expected_return"] is not None else None
                ),
                "surge_probability": (
                    str(row["surge_probability"])
                    if row["surge_probability"] is not None
                    else None
                ),
                "model_id": str(row["model_id"]) if row["model_id"] is not None else None,
                "model_version": (
                    str(row["model_version"]) if row["model_version"] is not None else None
                ),
                "client_order_id": (
                    str(row["client_order_id"])
                    if row["client_order_id"] is not None
                    else None
                ),
                "order_status": (
                    str(row["order_status"]) if row["order_status"] is not None else None
                ),
            }
            for row in rows
        )

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True

    def _ensure_open(self) -> None:
        if self._closed:
            raise LearningApplicationError("Application run store is closed.")

    @staticmethod
    def _summary_from_row(row: sqlite3.Row) -> ApplicationCycleSummary:
        started_at = _application_datetime(int(row["started_at_ms"]))
        completed_at = _application_datetime(int(row["completed_at_ms"]))
        if started_at is None or completed_at is None:
            raise LearningApplicationError("Stored application cycle timestamps are incomplete.")
        return ApplicationCycleSummary(
            cycle_id=str(row["cycle_id"]),
            started_at=started_at,
            completed_at=completed_at,
            status=str(row["status"]),
            discovered_instruments=int(row["discovered_instruments"]),
            selected_instruments=int(row["selected_instruments"]),
            processed_instruments=int(row["processed_instruments"]),
            decisions_recorded=int(row["decisions_recorded"]),
            no_trade_decisions=int(row["no_trade_decisions"]),
            directional_decisions=int(row["directional_decisions"]),
            orders_submitted=int(row["orders_submitted"]),
            orders_filled=int(row["orders_filled"]),
            orders_rejected=int(row["orders_rejected"]),
            execution_skips=int(row["execution_skips"]),
            protective_order_updates=int(row["protective_order_updates"]),
            error_count=int(row["error_count"]),
        )


class LocalApplicationOrchestrator:
    """Supervise data collection, inference, independent risk and paper execution.

    All network and model work is delegated to the existing module ports.
    Without a supplied prediction module, data capture and paper maintenance
    continue while every candidate explicitly abstains with NO_TRADE.
    """

    def __init__(
        self,
        market: MarketIntelligenceModule,
        trading: TradingExecutionModule,
        prediction: AIPredictionDecisionModule | None = None,
        config: ApplicationRuntimeConfig | None = None,
        store: ApplicationRunStore | None = None,
        clock: Clock | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.market = market
        self.trading = trading
        self.prediction = prediction
        self.config = config or ApplicationRuntimeConfig(
            quote_asset=trading.config.quote_asset,
            maximum_ticker_age_seconds=trading.config.maximum_ticker_age_seconds,
        )
        if self.config.quote_asset != trading.config.quote_asset:
            raise ValueError(
                "Application quote asset must match the paper account quote asset."
            )
        self.store = store or ApplicationRunStore(self.config.database_path)
        self.clock = clock or SystemClock()
        self.logger = logger or logging.getLogger("crypto_trader.application")
        self._running = False
        self._closed = False
        self._stop_event = asyncio.Event()
        self._last_cycle = self.store.latest_cycle()

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def model_ready(self) -> bool:
        return self.prediction is not None

    def health_snapshot(self) -> ApplicationHealthSnapshot:
        return ApplicationHealthSnapshot(
            scheduler_running=self._running,
            model_ready=self.model_ready,
            last_cycle=self._last_cycle,
            quote_asset=self.config.quote_asset,
        )

    async def run_cycle(self) -> ApplicationCycleSummary:
        """Run one bounded market-analysis and paper-management cycle."""
        self._ensure_open()
        started_at = _aware(self.clock.now_utc(), "cycle start")
        cycle_id = uuid4().hex
        self.store.start_cycle(cycle_id, started_at)
        discovered = selected_count = processed = decisions = no_trade = directional = 0
        submitted = filled = rejected = skipped = protective_updates = errors = 0
        cursor_scope = "|".join(
            (
                self.config.exchange_id or self.market.settings.default_exchange,
                self.config.market_type,
                self.config.quote_asset,
            )
        )
        last_cursor: str | None = None

        try:
            try:
                protective_results = await self.trading.process_protective_exits()
                protective_updates = len(protective_results)
                portfolio = await self.trading.get_portfolio_snapshot()
                if not portfolio.halted:
                    for position in portfolio.positions:
                        await self._ensure_protective_plan(position.instrument)
            except Exception as exc:
                errors += 1
                self._record_issue(cycle_id, "paper_position_maintenance", exc)

            instruments = await self.market.discover_instruments(
                exchange_id=self.config.exchange_id,
                market_type=self.config.market_type,
                quote_asset=self.config.quote_asset,
                active_only=True,
            )
            discovered = len(instruments)
            selected = self._select_instrument_batch(instruments, cursor_scope)
            selected_count = len(selected)

            for instrument in selected:
                last_cursor = _application_instrument_key(instrument)
                processed += 1
                try:
                    ticker = await self.market.get_ticker(instrument, persist=True)
                    candles = await self.market.get_candles(
                        instrument,
                        self.config.timeframe,
                        limit=self.config.candle_history_limit,
                        persist=True,
                    )
                    self._validate_live_inputs(instrument, ticker, candles)
                    analysis = await self.market.analyse(
                        instrument,
                        self.config.timeframe,
                        candles,
                        ticker=ticker,
                    )
                except Exception as exc:
                    errors += 1
                    self._record_issue(
                        cycle_id,
                        "market_analysis",
                        exc,
                        _application_instrument_key(instrument),
                    )
                    for horizon in self.config.prediction_horizons:
                        record = self._no_trade_record(
                            cycle_id,
                            instrument,
                            horizon.name,
                            "market_analysis_unavailable",
                            started_at,
                        )
                        self.store.record_decision(record)
                        decisions += 1
                        no_trade += 1
                    continue

                if self.prediction is None:
                    for horizon in self.config.prediction_horizons:
                        record = self._no_trade_record(
                            cycle_id,
                            instrument,
                            horizon.name,
                            "validated_prediction_model_unavailable",
                            started_at,
                        )
                        self.store.record_decision(record)
                        decisions += 1
                        no_trade += 1
                    continue

                cost = _estimate_round_trip_cost(
                    ticker,
                    self.trading.config.fee_rate,
                    self.trading.config.slippage_basis_points,
                )
                assessments: list[PredictionAssessment] = []
                for horizon in self.config.prediction_horizons:
                    try:
                        assessment = self.prediction.predict(analysis, horizon, cost)
                    except PredictionError as exc:
                        errors += 1
                        self._record_issue(
                            cycle_id,
                            "prediction",
                            exc,
                            _application_instrument_key(instrument),
                        )
                        record = self._no_trade_record(
                            cycle_id,
                            instrument,
                            horizon.name,
                            f"prediction_rejected:{type(exc).__name__}",
                            self.clock.now_utc(),
                        )
                        self.store.record_decision(record)
                        decisions += 1
                        no_trade += 1
                        continue
                    except Exception as exc:
                        errors += 1
                        self._record_issue(
                            cycle_id,
                            "prediction",
                            exc,
                            _application_instrument_key(instrument),
                        )
                        record = self._no_trade_record(
                            cycle_id,
                            instrument,
                            horizon.name,
                            f"prediction_error:{type(exc).__name__}",
                            self.clock.now_utc(),
                        )
                        self.store.record_decision(record)
                        decisions += 1
                        no_trade += 1
                        continue

                    assessments.append(assessment)
                    record = self._assessment_record(cycle_id, assessment, cost)
                    self.store.record_decision(record)
                    decisions += 1
                    if assessment.decision.direction is TradeDirection.NO_TRADE:
                        no_trade += 1
                    else:
                        directional += 1

                directional_assessments = [
                    item
                    for item in assessments
                    if item.decision.direction is not TradeDirection.NO_TRADE
                ]
                if not directional_assessments:
                    continue

                directions = {item.decision.direction for item in directional_assessments}
                if len(directions) != 1:
                    skipped += 1
                    self._record_issue(
                        cycle_id,
                        "multi_horizon_consensus",
                        ValueError("Prediction horizons disagree on trade direction."),
                        _application_instrument_key(instrument),
                    )
                    continue

                best = max(
                    directional_assessments,
                    key=lambda item: (
                        abs(item.decision.expected_return)
                        - (item.decision.estimated_round_trip_cost or _ZERO),
                        item.decision.horizon.duration.total_seconds(),
                    ),
                )
                if submitted >= self.config.maximum_orders_per_cycle:
                    skipped += 1
                    continue

                try:
                    position = await self.trading.get_position(instrument)
                    if position.quantity != _ZERO:
                        skipped += 1
                        continue
                    order = self._build_market_order(
                        cycle_id,
                        instrument,
                        ticker,
                        best.decision,
                    )
                    if order is None:
                        skipped += 1
                        continue
                    self._update_decision_order_link(
                        cycle_id,
                        best,
                        order.client_order_id,
                        None,
                    )
                    result = await self.trading.submit_order(order)
                    self._update_decision_order_link(
                        cycle_id,
                        best,
                        order.client_order_id,
                        result.status,
                    )
                    submitted += 1
                    if result.status is OrderStatus.FILLED:
                        filled += 1
                    elif result.status is OrderStatus.REJECTED:
                        rejected += 1
                    if result.filled_quantity > _ZERO:
                        try:
                            await self._ensure_protective_plan(instrument)
                        except Exception as exc:
                            errors += 1
                            self._record_issue(
                                cycle_id,
                                "protective_plan",
                                exc,
                                _application_instrument_key(instrument),
                            )
                except Exception as exc:
                    errors += 1
                    self._record_issue(
                        cycle_id,
                        "paper_order_submission",
                        exc,
                        _application_instrument_key(instrument),
                    )

            if last_cursor is not None:
                self.store.set_rotation_cursor(cursor_scope, last_cursor, self.clock.now_utc())
            completed_at = _aware(self.clock.now_utc(), "cycle completion")
            status = "degraded" if errors else "completed"
            summary = ApplicationCycleSummary(
                cycle_id=cycle_id,
                started_at=started_at,
                completed_at=completed_at,
                status=status,
                discovered_instruments=discovered,
                selected_instruments=selected_count,
                processed_instruments=processed,
                decisions_recorded=decisions,
                no_trade_decisions=no_trade,
                directional_decisions=directional,
                orders_submitted=submitted,
                orders_filled=filled,
                orders_rejected=rejected,
                execution_skips=skipped,
                protective_order_updates=protective_updates,
                error_count=errors,
            )
            self.store.finish_cycle(summary)
            self._last_cycle = summary
            return summary
        except Exception as exc:
            errors += 1
            self._record_issue(cycle_id, "application_cycle", exc)
            completed_at = _aware(self.clock.now_utc(), "cycle failure")
            summary = ApplicationCycleSummary(
                cycle_id=cycle_id,
                started_at=started_at,
                completed_at=max(started_at, completed_at),
                status="failed",
                discovered_instruments=discovered,
                selected_instruments=selected_count,
                processed_instruments=processed,
                decisions_recorded=decisions,
                no_trade_decisions=no_trade,
                directional_decisions=directional,
                orders_submitted=submitted,
                orders_filled=filled,
                orders_rejected=rejected,
                execution_skips=skipped,
                protective_order_updates=protective_updates,
                error_count=errors,
            )
            self.store.finish_cycle(summary)
            self._last_cycle = summary
            return summary

    async def run_forever(self) -> None:
        """Run cycles on a local schedule until request_stop() or cancellation."""
        self._ensure_open()
        if self._running:
            raise LearningApplicationError("Application scheduler is already running.")
        self._running = True
        self._stop_event.clear()
        try:
            while not self._stop_event.is_set():
                await self.run_cycle()
                if self._stop_event.is_set():
                    break
                try:
                    await asyncio.wait_for(
                        self._stop_event.wait(),
                        timeout=self.config.cycle_interval_seconds,
                    )
                except TimeoutError:
                    continue
        finally:
            self._running = False

    def request_stop(self) -> None:
        """Ask the scheduler to stop after the active cycle completes."""
        self._stop_event.set()

    def recent_cycles(self, limit: int = 50) -> tuple[ApplicationCycleSummary, ...]:
        self._ensure_open()
        return self.store.recent_cycles(limit)

    def recent_decisions(self, limit: int = 100) -> tuple[dict[str, str | None], ...]:
        self._ensure_open()
        return self.store.recent_decisions(limit)

    def close(self) -> None:
        if not self._closed:
            self.request_stop()
            self.store.close()
            self._closed = True

    async def _ensure_protective_plan(self, instrument: Instrument) -> None:
        """Attach configured protection to any open paper position lacking a plan."""
        position = await self.trading.get_position(instrument)
        if position.quantity == _ZERO:
            return
        current = await self.trading.get_exit_plan(instrument)
        if current is not None:
            return

        stop_price: Decimal | None = None
        target_price: Decimal | None = None
        entry_price = position.average_entry_price
        if position.quantity > _ZERO:
            if self.config.stop_loss_fraction is not None:
                stop_price = entry_price * (_ONE - self.config.stop_loss_fraction)
            if self.config.take_profit_fraction is not None:
                target_price = entry_price * (_ONE + self.config.take_profit_fraction)
        else:
            if self.config.stop_loss_fraction is not None:
                stop_price = entry_price * (_ONE + self.config.stop_loss_fraction)
            if self.config.take_profit_fraction is not None:
                target_price = entry_price * (_ONE - self.config.take_profit_fraction)

        if stop_price is None and target_price is None:
            return
        await self.trading.set_exit_plan(
            instrument,
            quantity=abs(position.quantity),
            stop_loss_price=stop_price,
            take_profit_price=target_price,
        )

    def _select_instrument_batch(
        self,
        instruments: Sequence[Instrument],
        scope: str,
    ) -> tuple[Instrument, ...]:
        ordered = tuple(sorted(instruments, key=_application_instrument_key))
        if not ordered:
            return ()
        cursor = self.store.get_rotation_cursor(scope)
        if cursor is None:
            start = 0
        else:
            start = next(
                (
                    index
                    for index, instrument in enumerate(ordered)
                    if _application_instrument_key(instrument) > cursor
                ),
                0,
            )
        rotated = ordered[start:] + ordered[:start]
        return rotated[: self.config.maximum_instruments_per_cycle]

    def _validate_live_inputs(
        self,
        instrument: Instrument,
        ticker: MarketTicker,
        candles: Sequence[Candle],
    ) -> None:
        if ticker.instrument != instrument:
            raise InvalidTrainingDataError(
                "Ticker instrument does not match the discovered market."
            )
        now = _aware(self.clock.now_utc(), "application clock")
        ticker_age = (now - ticker.observed_at).total_seconds()
        if ticker_age < -5:
            raise InvalidTrainingDataError("Ticker timestamp is in the future.")
        if ticker_age > self.config.maximum_ticker_age_seconds:
            raise InvalidTrainingDataError("Ticker timestamp is stale.")
        if len(candles) < self.config.minimum_history_candles:
            raise InvalidTrainingDataError("Insufficient candles for baseline features.")
        if not candles or any(item.instrument != instrument for item in candles):
            raise InvalidTrainingDataError(
                "Candle instrument does not match the discovered market."
            )
        if candles[-1].close_time < now - timedelta(seconds=(
            self.config.maximum_ticker_age_seconds
            + _timeframe_duration(self.config.timeframe).total_seconds()
        )):
            raise InvalidTrainingDataError("Latest candle is stale.")

    def _no_trade_record(
        self,
        cycle_id: str,
        instrument: Instrument,
        horizon_name: str,
        reason: str,
        assessed_at: datetime,
    ) -> ApplicationDecisionRecord:
        digest = hashlib.sha256(
            f"{cycle_id}|{_application_instrument_key(instrument)}|{horizon_name}".encode()
        ).hexdigest()
        return ApplicationDecisionRecord(
            decision_id=digest,
            cycle_id=cycle_id,
            instrument=instrument,
            horizon_name=horizon_name,
            direction=TradeDirection.NO_TRADE,
            assessed_at=_aware(assessed_at, "assessed_at"),
            reasons=(reason,),
        )

    def _assessment_record(
        self,
        cycle_id: str,
        assessment: PredictionAssessment,
        cost: Decimal | None,
    ) -> ApplicationDecisionRecord:
        decision = assessment.decision
        digest = hashlib.sha256(
            (
                f"{cycle_id}|{_application_instrument_key(decision.instrument)}|"
                f"{decision.horizon.name}"
            ).encode()
        ).hexdigest()
        return ApplicationDecisionRecord(
            decision_id=digest,
            cycle_id=cycle_id,
            instrument=decision.instrument,
            horizon_name=decision.horizon.name,
            direction=decision.direction,
            assessed_at=decision.assessed_at,
            reasons=decision.reasons,
            confidence=decision.confidence,
            expected_return=decision.expected_return,
            probability_up=decision.probability_up,
            probability_down=decision.probability_down,
            surge_probability=decision.surge_probability,
            estimated_round_trip_cost=cost,
            model_id=decision.model_id,
            model_version=decision.model_version,
        )

    def _build_market_order(
        self,
        cycle_id: str,
        instrument: Instrument,
        ticker: MarketTicker,
        decision: TradeDecision,
    ) -> OrderRequest | None:
        if self.config.order_notional <= _ZERO:
            return None
        if decision.direction is TradeDirection.LONG:
            side = OrderSide.BUY
            reference_price = ticker.ask_price or ticker.last_price
        elif decision.direction is TradeDirection.SHORT:
            side = OrderSide.SELL
            reference_price = ticker.bid_price or ticker.last_price
        else:
            return None
        if reference_price <= _ZERO:
            return None
        quantity = _application_round_down(
            self.config.order_notional / reference_price,
            instrument.quantity_increment,
        )
        if quantity <= _ZERO:
            return None
        if instrument.min_quantity is not None and quantity < instrument.min_quantity:
            return None
        if (
            instrument.min_notional is not None
            and quantity * reference_price < instrument.min_notional
        ):
            return None
        identity = (
            f"{cycle_id}|{_application_instrument_key(instrument)}|"
            f"{decision.horizon.name}|{decision.direction.value}"
        )
        client_order_id = "app-" + hashlib.sha256(identity.encode()).hexdigest()[:28]
        return OrderRequest(
            instrument=instrument,
            side=side,
            order_type=OrderType.MARKET,
            quantity=quantity,
            client_order_id=client_order_id,
            created_at=_aware(self.clock.now_utc(), "order creation"),
        )

    def _update_decision_order_link(
        self,
        cycle_id: str,
        assessment: PredictionAssessment,
        client_order_id: str,
        status: OrderStatus | None,
    ) -> None:
        record = self._assessment_record(
            cycle_id,
            assessment,
            assessment.decision.estimated_round_trip_cost,
        )
        self.store.record_decision(
            ApplicationDecisionRecord(
                decision_id=record.decision_id,
                cycle_id=record.cycle_id,
                instrument=record.instrument,
                horizon_name=record.horizon_name,
                direction=record.direction,
                assessed_at=record.assessed_at,
                reasons=record.reasons,
                confidence=record.confidence,
                expected_return=record.expected_return,
                probability_up=record.probability_up,
                probability_down=record.probability_down,
                surge_probability=record.surge_probability,
                estimated_round_trip_cost=record.estimated_round_trip_cost,
                model_id=record.model_id,
                model_version=record.model_version,
                client_order_id=client_order_id,
                order_status=status,
            )
        )

    def _record_issue(
        self,
        cycle_id: str,
        stage: str,
        error: Exception,
        instrument_key: str | None = None,
    ) -> None:
        self.logger.warning(
            "Application cycle %s degraded at %s (%s).",
            cycle_id,
            stage,
            type(error).__name__,
        )
        self.store.record_issue(
            ApplicationIssue(
                cycle_id=cycle_id,
                stage=stage,
                exception_type=type(error).__name__,
                occurred_at=self.clock.now_utc(),
                instrument_key=instrument_key,
            )
        )

    def _ensure_open(self) -> None:
        if self._closed:
            raise LearningApplicationError("Application orchestrator is closed.")




__all__ = [
    "MODULE_ID",
    "MODULE_NAME",
    "LearningApplicationError",
    "InvalidTrainingDataError",
    "IncompleteOutcomeWindowError",
    "InvalidEvaluationDataError",
    "OutcomeLabel",
    "LabelledTrainingExample",
    "HistoricalOutcomeLabeler",
    "WalkForwardSplit",
    "TemporalDatasetSplitter",
    "ForecastEvaluationExample",
    "ForecastEvaluationMetrics",
    "ForecastEvaluator",
    "LearningApplicationModule",
    "ApplicationRuntimeConfig",
    "ApplicationDecisionRecord",
    "ApplicationIssue",
    "ApplicationCycleSummary",
    "ApplicationHealthSnapshot",
    "ApplicationRunStore",
    "LocalApplicationOrchestrator",
]
