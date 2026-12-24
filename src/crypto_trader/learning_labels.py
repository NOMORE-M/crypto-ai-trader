"""Historical outcome labels and their validation contracts.

This module owns deterministic forward-outcome labelling, conservative LONG
exit simulation, and the compatibility types shared by learning workflows.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from .ai_prediction_decision import PredictionFeatures, PredictionHorizon
from .corporate_actions import (
    CorporateActionCatalogue,
    CorporateActionDiagnostics,
    CorporateActionWindowRejected,
    instrument_identity,
)
from .foundation import (
    Instrument,
    TradeDirection,
)
from .foundation import _normalise_timestamp as _aware
from .foundation import _require_finite_decimal as _finite_decimal
from .market_intelligence import (
    Candle,
    MarketDataQualityValidator,
)
from .market_intelligence import _timeframe_duration

_ZERO = Decimal("0")
_ONE = Decimal("1")
_DEFAULT_SURGE_THRESHOLD = Decimal("0.05")
_DEFAULT_DIRECTIONAL_DEADBAND = Decimal("0.001")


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
    """Raised when observations cannot safely support a training or live forecast."""


class InsufficientLiveCandleHistoryError(InvalidTrainingDataError):
    """Raised when a live market has too few closed candles for baseline features."""


class IncompleteOutcomeWindowError(LearningApplicationError):
    """Raised when the requested forward horizon is not fully present."""


class InvalidEvaluationDataError(LearningApplicationError):
    """Raised when forecasts and outcomes cannot be compared safely."""


@dataclass(frozen=True, slots=True)
class OutcomeLabel:
    """Observed forward return and excursion for one instrument/horizon.

    Returns are signed decimal fractions. A 0.05 value represents +5%; no
    arbitrary upper ceiling is imposed. Maximum favourable excursion is
    non-negative, while maximum adverse excursion is non-positive. The surge
    flag means a future candle high rose by the configured threshold from
    entry. Large downward moves are explicitly not surges.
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
    strategy_realised_return: Decimal | None = None
    strategy_exit_reason: str = "horizon-expiry"
    time_to_surge_seconds: Decimal | None = None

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
        if self.strategy_realised_return is not None:
            _finite_decimal(self.strategy_realised_return, "strategy_realised_return")
        if self.time_to_surge_seconds is not None:
            _finite_decimal(self.time_to_surge_seconds, "time_to_surge_seconds")
            if self.time_to_surge_seconds < _ZERO:
                raise ValueError("Time to surge cannot be negative.")
        if self.strategy_exit_reason not in {
            "stop-loss", "trailing-stop", "horizon-expiry"
        }:
            raise ValueError("Strategy exit reason is unsupported.")
        if self.entry_price <= _ZERO or self.exit_price <= _ZERO:
            raise ValueError("Outcome prices must be positive.")
        if self.maximum_favourable_return < _ZERO:
            raise ValueError("Maximum favourable return cannot be negative.")
        if self.maximum_adverse_return > _ZERO:
            raise ValueError("Maximum adverse return cannot be positive.")

    @property
    def is_early_surge(self) -> bool:
        """Whether a successful upward barrier was reached in the first third of the horizon.

        This is a research-only timing label derived from the existing conservative
        candle-resolution time-to-surge upper bound. It does not alter the production
        surge label, model inputs, or trading decision policy.
        """
        if not self.is_surge or self.time_to_surge_seconds is None:
            return False
        early_window_seconds = (
            Decimal(str(self.horizon.duration.total_seconds())) / Decimal("3")
        )
        return self.time_to_surge_seconds <= early_window_seconds


@dataclass(frozen=True, slots=True)
class LabelledTrainingExample:
    """A prediction-time feature snapshot paired with future-only outcomes."""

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
    """Label completed price paths, requiring the upside target to beat the stop."""

    def __init__(
        self,
        surge_excursion_threshold: Decimal = _DEFAULT_SURGE_THRESHOLD,
        directional_deadband: Decimal = _DEFAULT_DIRECTIONAL_DEADBAND,
        quality_validator: MarketDataQualityValidator | None = None,
        surge_stop_loss_fraction: Decimal | None = Decimal("0.06"),
        trailing_activation_fraction: Decimal | None = Decimal("0.05"),
        trailing_distance_fraction: Decimal | None = Decimal("0.02"),
        corporate_action_catalogue: CorporateActionCatalogue | None = None,
        corporate_action_diagnostics: CorporateActionDiagnostics | None = None,
    ) -> None:
        _finite_decimal(surge_excursion_threshold, "surge excursion threshold")
        _finite_decimal(directional_deadband, "directional deadband")
        if surge_stop_loss_fraction is not None:
            _finite_decimal(surge_stop_loss_fraction, "surge stop-loss fraction")
            if surge_stop_loss_fraction <= _ZERO or surge_stop_loss_fraction >= _ONE:
                raise ValueError("Surge stop-loss fraction must be in (0, 1).")
        if surge_excursion_threshold <= _ZERO:
            raise ValueError("Surge excursion threshold must be positive.")
        if directional_deadband < _ZERO or directional_deadband >= _ONE:
            raise ValueError("Directional deadband must be in [0, 1).")
        if (trailing_activation_fraction is None) != (
            trailing_distance_fraction is None
        ):
            raise ValueError("Trailing activation and distance must both be set or both disabled.")
        if trailing_activation_fraction is not None:
            _finite_decimal(trailing_activation_fraction, "trailing activation fraction")
            if trailing_activation_fraction <= _ZERO or trailing_activation_fraction >= _ONE:
                raise ValueError("Trailing activation fraction must be in (0, 1).")
        if trailing_distance_fraction is not None:
            _finite_decimal(trailing_distance_fraction, "trailing distance fraction")
            if trailing_distance_fraction <= _ZERO or trailing_distance_fraction >= _ONE:
                raise ValueError("Trailing distance fraction must be in (0, 1).")
        self.surge_excursion_threshold = surge_excursion_threshold
        self.directional_deadband = directional_deadband
        self.surge_stop_loss_fraction = surge_stop_loss_fraction
        self.trailing_activation_fraction = trailing_activation_fraction
        self.trailing_distance_fraction = trailing_distance_fraction
        self.quality_validator = quality_validator or MarketDataQualityValidator()
        # An absent catalogue is not evidence that an instrument had no
        # corporate actions. Runtime loading returns an unconfigured catalogue
        # with no coverage, which rejects all affected training windows.
        self.corporate_action_catalogue = (
            corporate_action_catalogue or CorporateActionCatalogue.unconfigured()
        )
        self.corporate_action_diagnostics = (
            corporate_action_diagnostics or CorporateActionDiagnostics()
        )

    @property
    def configuration_fingerprint(self) -> str:
        """Fingerprint every parameter that defines the historical surge event."""
        payload = {
            "surge_label_version": 5,
            "corporate_action_policy_version": 1,
            "corporate_action_catalogue_fingerprint": (
                self.corporate_action_catalogue.fingerprint
            ),
            "surge_excursion_threshold": str(self.surge_excursion_threshold),
            "directional_deadband": str(self.directional_deadband),
            "surge_stop_loss_fraction": (
                str(self.surge_stop_loss_fraction)
                if self.surge_stop_loss_fraction is not None else None
            ),
            "trailing_activation_fraction": (
                str(self.trailing_activation_fraction)
                if self.trailing_activation_fraction is not None else None
            ),
            "trailing_distance_fraction": (
                str(self.trailing_distance_fraction)
                if self.trailing_distance_fraction is not None else None
            ),
            "entry_price_policy": "next_completed_candle_open",
            "same_candle_collision_policy": "adverse_first_for_stops",
        }
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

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
            except IncompleteOutcomeWindowError as exc:
                self._record_incomplete_outcome(features, horizon, exc)
                continue
            except CorporateActionWindowRejected:
                continue
            output.append(LabelledTrainingExample(features=features, outcome=outcome))
        return tuple(output)

    def _record_incomplete_outcome(
        self,
        features: PredictionFeatures,
        horizon: PredictionHorizon,
        error: IncompleteOutcomeWindowError,
    ) -> None:
        """Keep ordinary missing-candle gaps distinct from trailing horizons."""
        detail = str(error).lower()
        reason = (
            "missing_candle_interval"
            if "missing candle interval" in detail or "missing intervals" in detail
            else "incomplete_forward_horizon"
        )
        self.corporate_action_diagnostics.record(
            stage="outcome_window",
            instrument_key=instrument_identity(features.instrument),
            horizon=horizon.name,
            reason=reason,
        )

    def _validate_history(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
    ) -> dict[object, int]:
        if not candles:
            raise InvalidTrainingDataError("Historical candle series is empty.")
        report = self.quality_validator.validate_candles(instrument, timeframe, candles)
        if report.duplicate_timestamps or report.out_of_order_records:
            raise InvalidTrainingDataError(
                "Historical candle series contains invalid, duplicate, or unordered rows."
            )
        if _has_partial_candles(candles, timeframe):
            raise InvalidTrainingDataError(
                "Historical candle series contains partial candles and cannot be safely labelled."
            )
        invalid_issues = tuple(
            issue for issue in report.issues
            if issue.severity == "error" and issue.code != "missing_intervals"
        )
        if invalid_issues:
            raise InvalidTrainingDataError(
                "Historical candle series contains invalid, duplicate, or unordered rows, "
                "or rows outside the expected timeframe cadence."
            )
        return {candle.close_time: index for index, candle in enumerate(candles)}

    def _surge_reached_before_stop(
        self,
        future_candles: Sequence[Candle],
        entry_price: Decimal,
    ) -> bool:
        target_price = entry_price * (_ONE + self.surge_excursion_threshold)
        stop_price = (
            entry_price * (_ONE - self.surge_stop_loss_fraction)
            if self.surge_stop_loss_fraction is not None else None
        )
        for candle in future_candles:
            # OHLC cannot reveal intrabar sequencing. A same-candle collision
            # is resolved against the strategy to avoid optimistic target labels.
            if stop_price is not None and candle.low <= stop_price:
                return False
            if candle.high >= target_price:
                return True
        return False

    def _time_to_surge_before_stop(
        self,
        future_candles: Sequence[Candle],
        entry_price: Decimal,
    ) -> Decimal | None:
        """Return a candle-resolution upper bound for the first target time."""
        target_price = entry_price * (_ONE + self.surge_excursion_threshold)
        stop_price = (
            entry_price * (_ONE - self.surge_stop_loss_fraction)
            if self.surge_stop_loss_fraction is not None else None
        )
        entry_time = future_candles[0].open_time
        for candle in future_candles:
            if stop_price is not None and (
                candle.open <= stop_price or candle.low <= stop_price
            ):
                return None
            if candle.high >= target_price:
                return Decimal(str(
                    max(0.0, (candle.close_time - entry_time).total_seconds())
                ))
        return None

    def _simulate_long_exit(
        self,
        future_candles: Sequence[Candle],
        entry_price: Decimal,
    ) -> tuple[Decimal, str]:
        """Replay the paper LONG protection path with conservative OHLC ordering.

        Entry is approximated by the first future candle open. Stops that
        were active before a candle are checked against that candle's open/low.
        A watermark reached inside the current candle updates the trailing stop
        only after that candle has completed; its low is not used to trigger a
        stop that may not have been active yet. This deliberately avoids
        assuming a favourable high-before-low path that OHLC data cannot prove.
        """
        stop_price = (
            entry_price * (_ONE - self.surge_stop_loss_fraction)
            if self.surge_stop_loss_fraction is not None else None
        )
        activation_price = (
            entry_price * (_ONE + self.trailing_activation_fraction)
            if self.trailing_activation_fraction is not None else None
        )
        trailing_stop: Decimal | None = None

        for candle in future_candles:
            if stop_price is not None:
                if candle.open <= stop_price:
                    return candle.open, "stop-loss"
                if candle.low <= stop_price:
                    return stop_price, "stop-loss"

            if trailing_stop is not None:
                if candle.open <= trailing_stop:
                    return candle.open, "trailing-stop"
                if candle.low <= trailing_stop:
                    return trailing_stop, "trailing-stop"

            if (
                activation_price is not None
                and self.trailing_distance_fraction is not None
                and candle.high >= activation_price
            ):
                candidate_stop = candle.high * (
                    _ONE - self.trailing_distance_fraction
                )
                if trailing_stop is not None:
                    candidate_stop = max(trailing_stop, candidate_stop)
                # The new watermark is known only after this candle closes.
                # Test the raised stop from the next candle onward, not against
                # this candle's low whose ordering relative to the high is unknown.
                trailing_stop = candidate_stop

        return future_candles[-1].close, "horizon-expiry"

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

        # Check continuity before classifying a non-aligned endpoint. If an
        # expected candle is missing, report the data gap rather than masking
        # it as a horizon that merely ends inside a candle.
        outcome_quality = self.quality_validator.validate_candles(
            features.instrument,
            features.timeframe,
            (anchor, *future_candles),
        )
        if outcome_quality.missing_intervals:
            raise IncompleteOutcomeWindowError(
                "Forward outcome window crosses one or more missing candle intervals."
            )
        if candles[exit_index].close_time != target_time:
            raise IncompleteOutcomeWindowError(
                "Requested forward horizon ends inside a candle; "
                "OHLC history cannot resolve that partial interval."
            )

        outcome_end_time = future_candles[-1].close_time
        assessment = self.corporate_action_catalogue.assess_window(
            features.instrument,
            features.as_of,
            outcome_end_time,
        )
        if not assessment.eligible:
            self.corporate_action_diagnostics.record(
                stage="outcome_window",
                instrument_key=instrument_identity(features.instrument),
                horizon=horizon.name,
                reason=assessment.reason or "corporate_action_rejected",
            )
            raise CorporateActionWindowRejected(assessment)

        invalid_outcome_issues = tuple(
            issue for issue in outcome_quality.issues
            if issue.severity == "error" and issue.code != "missing_intervals"
        )
        if invalid_outcome_issues:
            raise InvalidTrainingDataError(
                "Forward outcome window contains invalid or misaligned candles."
            )

        # Do not award the model a fill at the already-completed feature close.
        # The next candle open is the best conservative entry proxy available
        # from one-minute OHLC history; sub-minute fill replay needs tick data.
        entry_price = future_candles[0].open
        exit_price = future_candles[-1].close
        realised_return = (exit_price / entry_price) - _ONE
        strategy_exit_price, strategy_exit_reason = self._simulate_long_exit(
            future_candles,
            entry_price,
        )
        strategy_realised_return = (
            strategy_exit_price / entry_price
        ) - _ONE
        time_to_surge_seconds = self._time_to_surge_before_stop(
            future_candles,
            entry_price,
        )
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
            is_surge=time_to_surge_seconds is not None,
            strategy_realised_return=strategy_realised_return,
            strategy_exit_reason=strategy_exit_reason,
            time_to_surge_seconds=time_to_surge_seconds,
        )


_DEFAULT_SURGE_LABEL_CONFIGURATION_FINGERPRINT = (
    HistoricalOutcomeLabeler().configuration_fingerprint
)
