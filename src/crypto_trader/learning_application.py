"""05 — LEARNING & APPLICATION.

Owns historical outcome labelling, temporally safe dataset splitting, forecast
evaluation, model registry, orchestration, and application operations.

This initial implementation contains deterministic dataset/evaluation tooling.
It does not train, calibrate, or promote a production model.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from .ai_prediction_decision import ModelForecast, PredictionFeatures, PredictionHorizon
from .foundation import Instrument, TradeDirection
from .market_intelligence import (
    Candle,
    MarketAnalysis,
    MarketContextEngine,
    MarketDataQualityValidator,
    MarketFeatureEngine,
    _timeframe_duration,
)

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
]
