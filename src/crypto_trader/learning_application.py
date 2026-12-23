"""05 — LEARNING & APPLICATION.

Owns historical outcome labelling, temporally safe dataset splitting, forecast
evaluation, model registry, orchestration, and application operations.

This module implements deterministic historical labelling, temporal splitting,
CPU model training and calibration, held-out evaluation, model promotion, and
the local paper-application runtime. Promotion is gated by data provenance and
held-out skill; it is not a profitability guarantee.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import os
import re
import shutil
import sqlite3
import threading
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Protocol
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from .ai_prediction_decision import (
    AIPredictionDecisionModule,
    DecisionPolicy,
    ModelForecast,
    PredictionAssessment,
    PredictionConfig,
    PredictionError,
    PredictionFeatures,
    PredictionHorizon,
    PredictionModel,
    TradeDecision,
)
from .corporate_actions import (
    CorporateActionCatalogue,
    CorporateActionDiagnostics,
    CorporateActionWindowRejected,
    instrument_identity,
)
from .dashboard_settings import DashboardSettingsError, DashboardSettingsStore
from .foundation import (
    APPLICATION_LOG_BUFFER_CAPACITY,
    AppSettings,
    Clock,
    FoundationModule,
    Instrument,
    MarketTicker,
    OrderRequest,
    OrderSide,
    OrderStatus,
    OrderType,
    SystemClock,
    TradeDirection,
    recent_application_logs,
    verify_sqlite_startup_connection,
)
from .foundation import _normalise_timestamp as _aware
from .foundation import _require_finite_decimal as _finite_decimal
from .foundation import _require_probability as _probability
from .foundation import _round_down_to_increment as _application_round_down
from .foundation import _to_milliseconds as _application_milliseconds
from .market_intelligence import (
    Candle,
    CandleBackfillResult,
    DataQualityReport,
    MarketAnalysis,
    MarketContextEngine,
    MarketDataQualityValidator,
    MarketExchangeAdapter,
    MarketFeatureEngine,
    MarketFeatureProvider,
    MarketIntelligenceConfig,
    MarketIntelligenceModule,
    MarketObservation,
    SpotDepthFeatureProvider,
    SpotMicrostructureFeatureProvider,
    _timeframe_duration,
)
from .trading_execution import PaperExecutionConfig, TradingExecutionModule

MODULE_ID = "05"
MODULE_NAME = "LEARNING & APPLICATION"

_ZERO = Decimal("0")
_ONE = Decimal("1")
_DEFAULT_SURGE_THRESHOLD = Decimal("0.05")
_DEFAULT_DIRECTIONAL_DEADBAND = Decimal("0.001")
_DEFAULT_INFERENCE_DELAY = timedelta(seconds=5)
_DEFAULT_PREDICTION_HORIZONS: tuple[PredictionHorizon, ...] = (
    PredictionHorizon("15m", timedelta(minutes=15)),
    PredictionHorizon("30m", timedelta(minutes=30)),
    PredictionHorizon("1h", timedelta(hours=1)),
    PredictionHorizon("4h", timedelta(hours=4)),
    PredictionHorizon("8h", timedelta(hours=8)),
    PredictionHorizon("12h", timedelta(hours=12)),
    PredictionHorizon("18h", timedelta(hours=18)),
    PredictionHorizon("24h", timedelta(hours=24)),
)


def _parse_prediction_horizons(value: str) -> tuple[PredictionHorizon, ...]:
    """Parse comma-separated minute, hour, or day prediction horizons."""
    horizons: list[PredictionHorizon] = []
    for raw_name in value.split(","):
        name = raw_name.strip().lower()
        match = re.fullmatch(r"([1-9][0-9]*)(m|h|d)", name)
        if match is None:
            raise ValueError(
                "APP_PREDICTION_HORIZONS must be comma-separated positive durations "
                "using m, h, or d (for example: 5m,30m,1h)."
            )
        amount = int(match.group(1))
        unit = match.group(2)
        duration = (
            timedelta(minutes=amount)
            if unit == "m"
            else timedelta(hours=amount)
            if unit == "h"
            else timedelta(days=amount)
        )
        horizons.append(PredictionHorizon(name, duration))
    return tuple(horizons)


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
class DirectionalBarrierOutcome:
    """Research-only first-passage label for symmetric directional barriers.

    UPPER_FIRST and LOWER_FIRST mean exactly one barrier was reached first.
    NEITHER means neither barrier was reached within the horizon. AMBIGUOUS
    means one OHLC candle touched both barriers and its intrabar ordering
    cannot be recovered. Ambiguous paths must not be assigned to either side.
    """

    instrument: Instrument
    timeframe: str
    horizon: PredictionHorizon
    feature_as_of: datetime
    outcome_end_time: datetime
    entry_price: Decimal
    upper_barrier_price: Decimal
    lower_barrier_price: Decimal
    upside_fraction: Decimal
    downside_fraction: Decimal
    barrier_class: str
    time_to_upside_seconds: Decimal | None = None
    time_to_downside_seconds: Decimal | None = None

    def __post_init__(self) -> None:
        feature_as_of = _aware(self.feature_as_of, "feature_as_of")
        outcome_end_time = _aware(self.outcome_end_time, "outcome_end_time")
        if outcome_end_time <= feature_as_of:
            raise ValueError("Directional barrier outcome must end after feature time.")
        object.__setattr__(self, "feature_as_of", feature_as_of)
        object.__setattr__(self, "outcome_end_time", outcome_end_time)
        for name in (
            "entry_price",
            "upper_barrier_price",
            "lower_barrier_price",
            "upside_fraction",
            "downside_fraction",
        ):
            _finite_decimal(getattr(self, name), name)
        if (
            self.entry_price <= _ZERO
            or self.lower_barrier_price <= _ZERO
            or self.upper_barrier_price <= self.entry_price
            or self.lower_barrier_price >= self.entry_price
        ):
            raise ValueError("Directional barrier prices are inconsistent.")
        if (
            self.upside_fraction <= _ZERO
            or self.upside_fraction >= _ONE
            or self.downside_fraction <= _ZERO
            or self.downside_fraction >= _ONE
        ):
            raise ValueError("Directional barrier fractions must be in (0, 1).")
        if (
            self.upper_barrier_price != self.entry_price * (_ONE + self.upside_fraction)
            or self.lower_barrier_price != self.entry_price * (_ONE - self.downside_fraction)
        ):
            raise ValueError("Directional barrier prices do not match their fractions.")
        if self.barrier_class not in {
            "UPPER_FIRST", "LOWER_FIRST", "NEITHER", "AMBIGUOUS"
        }:
            raise ValueError("Directional barrier class is unsupported.")
        for name in ("time_to_upside_seconds", "time_to_downside_seconds"):
            value = getattr(self, name)
            if value is not None:
                _finite_decimal(value, name)
                if value < _ZERO:
                    raise ValueError("Directional barrier event times cannot be negative.")
        time_up = self.time_to_upside_seconds
        time_down = self.time_to_downside_seconds
        if self.barrier_class == "UPPER_FIRST" and (
            time_up is None or time_down is not None
        ):
            raise ValueError("UPPER_FIRST requires only an upside event time.")
        if self.barrier_class == "LOWER_FIRST" and (
            time_down is None or time_up is not None
        ):
            raise ValueError("LOWER_FIRST requires only a downside event time.")
        if self.barrier_class == "AMBIGUOUS" and (
            time_up is None or time_down is None or time_up != time_down
        ):
            raise ValueError("AMBIGUOUS requires equal same-candle event times.")
        if self.barrier_class == "NEITHER" and (
            time_up is not None or time_down is not None
        ):
            raise ValueError("NEITHER cannot contain a barrier event time.")

    @property
    def is_upside_first(self) -> bool:
        return self.barrier_class == "UPPER_FIRST"

    @property
    def is_downside_first(self) -> bool:
        return self.barrier_class == "LOWER_FIRST"


@dataclass(frozen=True, slots=True)
class LabelledTrainingExample:
    """A prediction-time feature snapshot paired with future-only outcomes."""

    features: PredictionFeatures
    outcome: OutcomeLabel
    directional_barrier_outcome: DirectionalBarrierOutcome | None = None

    def __post_init__(self) -> None:
        if self.features.instrument != self.outcome.instrument:
            raise ValueError("Feature and outcome instruments do not match.")
        if self.features.timeframe != self.outcome.timeframe:
            raise ValueError("Feature and outcome timeframes do not match.")
        if self.features.as_of != self.outcome.feature_as_of:
            raise ValueError("Feature and outcome timestamps do not match.")
        barrier = self.directional_barrier_outcome
        if barrier is not None and (
            barrier.instrument != self.features.instrument
            or barrier.timeframe != self.features.timeframe
            or barrier.feature_as_of != self.features.as_of
            or barrier.horizon != self.outcome.horizon
            or barrier.outcome_end_time != self.outcome.outcome_end_time
            or barrier.entry_price != self.outcome.entry_price
        ):
            raise ValueError(
                "Directional barrier outcome does not match its feature/entry row."
            )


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

    @staticmethod
    def _validate_directional_barrier_fractions(
        upside_fraction: Decimal,
        downside_fraction: Decimal,
    ) -> None:
        _finite_decimal(upside_fraction, "upside barrier fraction")
        _finite_decimal(downside_fraction, "downside barrier fraction")
        if not (_ZERO < upside_fraction < _ONE):
            raise ValueError("Upside barrier fraction must be in (0, 1).")
        if not (_ZERO < downside_fraction < _ONE):
            raise ValueError("Downside barrier fraction must be in (0, 1).")

    def label_directional_barriers(
        self,
        features: PredictionFeatures,
        candles: Sequence[Candle],
        horizon: PredictionHorizon,
        *,
        upside_fraction: Decimal = Decimal("0.05"),
        downside_fraction: Decimal = Decimal("0.06"),
    ) -> DirectionalBarrierOutcome:
        """Label which of two future price barriers is reached first.

        This target is research-only and does not alter the terminal-return
        direction label or production surge label. Entry is approximated by the
        next candle open. A later candle opening gap through a barrier is
        timestamped at that open relative to entry. If one OHLC candle touches
        both barriers, the result is AMBIGUOUS because candle data cannot
        establish ordering.
        """
        self._validate_directional_barrier_fractions(
            upside_fraction,
            downside_fraction,
        )
        candle_index = self._validate_history(
            features.instrument,
            features.timeframe,
            candles,
        )
        return self._label_directional_barriers_validated(
            features,
            candles,
            candle_index,
            horizon,
            upside_fraction,
            downside_fraction,
        )

    def label_many_directional_barriers(
        self,
        feature_snapshots: Sequence[PredictionFeatures],
        candles: Sequence[Candle],
        horizon: PredictionHorizon,
        *,
        upside_fraction: Decimal = Decimal("0.05"),
        downside_fraction: Decimal = Decimal("0.06"),
    ) -> tuple[DirectionalBarrierOutcome, ...]:
        """Label one instrument's chronological snapshots with one history audit.

        Incomplete trailing horizons are omitted, matching label_many semantics.
        History cadence and point-in-time outcome quality are still checked for
        every emitted example. This avoids revalidating the full candle series
        separately for each feature timestamp.
        """
        if not feature_snapshots:
            return ()
        self._validate_directional_barrier_fractions(
            upside_fraction,
            downside_fraction,
        )
        instrument = feature_snapshots[0].instrument
        timeframe = feature_snapshots[0].timeframe
        candle_index = self._validate_history(instrument, timeframe, candles)
        previous_time: datetime | None = None
        output: list[DirectionalBarrierOutcome] = []
        for features in feature_snapshots:
            if features.instrument != instrument or features.timeframe != timeframe:
                raise InvalidTrainingDataError(
                    "Directional barrier snapshots must use one instrument and timeframe."
                )
            if previous_time is not None and features.as_of <= previous_time:
                raise InvalidTrainingDataError(
                    "Directional barrier snapshots must be unique and chronological."
                )
            previous_time = features.as_of
            try:
                outcome = self._label_directional_barriers_validated(
                    features,
                    candles,
                    candle_index,
                    horizon,
                    upside_fraction,
                    downside_fraction,
                )
            except IncompleteOutcomeWindowError as exc:
                self._record_incomplete_outcome(features, horizon, exc)
                continue
            except CorporateActionWindowRejected:
                continue
            output.append(outcome)
        return tuple(output)

    def _label_directional_barriers_validated(
        self,
        features: PredictionFeatures,
        candles: Sequence[Candle],
        candle_index: dict[object, int],
        horizon: PredictionHorizon,
        upside_fraction: Decimal,
        downside_fraction: Decimal,
    ) -> DirectionalBarrierOutcome:
        validated_outcome = self._label_validated(
            features,
            candles,
            candle_index,
            horizon,
        )
        anchor_index = candle_index[features.as_of]
        exit_index = candle_index[validated_outcome.outcome_end_time]
        future_candles = candles[anchor_index + 1 : exit_index + 1]
        entry_price = future_candles[0].open
        upper_price = entry_price * (_ONE + upside_fraction)
        lower_price = entry_price * (_ONE - downside_fraction)
        entry_time = future_candles[0].open_time
        barrier_class = "NEITHER"
        time_to_upside: Decimal | None = None
        time_to_downside: Decimal | None = None

        def event_time(candle: Candle) -> Decimal:
            return Decimal(str(
                max(0.0, (candle.close_time - entry_time).total_seconds())
            ))

        def gap_event_time(candle: Candle) -> Decimal:
            return Decimal(str(
                max(0.0, (candle.open_time - entry_time).total_seconds())
            ))

        for candle in future_candles:
            # A later open can gap through either barrier after the entry candle.
            if candle.open >= upper_price:
                barrier_class = "UPPER_FIRST"
                time_to_upside = gap_event_time(candle)
                break
            if candle.open <= lower_price:
                barrier_class = "LOWER_FIRST"
                time_to_downside = gap_event_time(candle)
                break

            upside_touched = candle.high >= upper_price
            downside_touched = candle.low <= lower_price
            if upside_touched and downside_touched:
                barrier_class = "AMBIGUOUS"
                time_to_upside = event_time(candle)
                time_to_downside = time_to_upside
                break
            if upside_touched:
                barrier_class = "UPPER_FIRST"
                time_to_upside = event_time(candle)
                break
            if downside_touched:
                barrier_class = "LOWER_FIRST"
                time_to_downside = event_time(candle)
                break

        return DirectionalBarrierOutcome(
            instrument=features.instrument,
            timeframe=features.timeframe,
            horizon=horizon,
            feature_as_of=features.as_of,
            outcome_end_time=validated_outcome.outcome_end_time,
            entry_price=entry_price,
            upper_barrier_price=upper_price,
            lower_barrier_price=lower_price,
            upside_fraction=upside_fraction,
            downside_fraction=downside_fraction,
            barrier_class=barrier_class,
            time_to_upside_seconds=time_to_upside,
            time_to_downside_seconds=time_to_downside,
        )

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


def _instrument_provenance_key(instrument: Instrument) -> str:
    """Canonical venue/product/symbol identity used for group holdouts."""
    return "|".join((
        instrument.exchange_id,
        instrument.market_type,
        instrument.product_type,
        instrument.symbol,
    ))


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
    held_out_instruments: tuple[str, ...] = ()


class TemporalDatasetSplitter:
    """Split point-in-time examples and enforce independent horizon outcomes."""

    @staticmethod
    def purge_overlapping_outcomes(
        examples: Sequence[LabelledTrainingExample],
    ) -> tuple[tuple[LabelledTrainingExample, ...], int]:
        """Keep non-overlapping forward outcome windows per instrument/timeframe.

        Other instruments at the same time remain eligible. Within one market,
        the next feature timestamp must be at or after the previous retained
        outcome end. This prevents the same future price path from being counted
        repeatedly as independent training evidence.
        """
        if not examples:
            return (), 0
        horizons = {example.outcome.horizon for example in examples}
        if len(horizons) != 1:
            raise InvalidTrainingDataError(
                "Non-overlap sampling requires exactly one prediction horizon."
            )

        groups: dict[tuple[str, str], list[LabelledTrainingExample]] = {}
        for example in examples:
            key = (
                _instrument_provenance_key(example.features.instrument),
                example.features.timeframe,
            )
            groups.setdefault(key, []).append(example)

        retained: list[LabelledTrainingExample] = []
        purged_count = 0
        for key in sorted(groups):
            ordered = sorted(groups[key], key=lambda item: item.features.as_of)
            previous_as_of: datetime | None = None
            previous_outcome_end: datetime | None = None
            for example in ordered:
                as_of = example.features.as_of
                if previous_as_of is not None and as_of <= previous_as_of:
                    raise InvalidTrainingDataError(
                        "Duplicate or unordered per-instrument feature timestamps in "
                        "non-overlap sampling."
                    )
                previous_as_of = as_of
                if previous_outcome_end is not None and as_of < previous_outcome_end:
                    purged_count += 1
                    continue
                retained.append(example)
                previous_outcome_end = example.outcome.outcome_end_time

        retained.sort(
            key=lambda item: (
                item.features.as_of,
                _instrument_provenance_key(item.features.instrument),
            )
        )
        return tuple(retained), purged_count

    def split(
        self,
        examples: Sequence[LabelledTrainingExample],
        training_fraction: float = 0.70,
        validation_fraction: float = 0.15,
        embargo: timedelta = timedelta(0),
        instrument_holdout_fraction: float = 0.0,
        minimum_training_instruments: int = 1,
    ) -> WalkForwardSplit:
        """Split pre-sampled rows and purge forward outcomes at time boundaries.

        Dense same-instrument horizon samples must first pass through
        purge_overlapping_outcomes(); this method does not thin rows inside a
        partition.
        """
        if not math.isfinite(training_fraction) or not math.isfinite(validation_fraction):
            raise ValueError("Split fractions must be finite.")
        if training_fraction <= 0 or validation_fraction <= 0:
            raise ValueError("Training and validation fractions must be positive.")
        if training_fraction + validation_fraction >= 1:
            raise ValueError("Training and validation fractions must sum to less than one.")
        if embargo < timedelta(0):
            raise ValueError("Embargo cannot be negative.")
        if (
            not math.isfinite(instrument_holdout_fraction)
            or instrument_holdout_fraction < 0
            or instrument_holdout_fraction >= 1
        ):
            raise ValueError("Instrument holdout fraction must be finite and in [0, 1).")
        if minimum_training_instruments < 1:
            raise ValueError("Minimum training instrument count must be positive.")
        if not examples:
            raise InvalidTrainingDataError("Cannot split an empty training dataset.")

        ordered = tuple(sorted(examples, key=lambda item: item.features.as_of))
        first_horizon = ordered[0].outcome.horizon
        identities: set[tuple[str, str, datetime]] = set()
        for example in ordered:
            if example.outcome.horizon != first_horizon:
                raise InvalidTrainingDataError(
                    "A walk-forward split must contain one prediction horizon."
                )
            identity = (
                _instrument_provenance_key(example.features.instrument),
                example.features.timeframe,
                example.features.as_of,
            )
            if identity in identities:
                raise InvalidTrainingDataError("Duplicate feature timestamp in training dataset.")
            identities.add(identity)

        available_instruments = tuple(sorted({
            _instrument_provenance_key(example.features.instrument)
            for example in ordered
        }))
        held_out_instruments: tuple[str, ...] = ()
        fit_examples = ordered
        if instrument_holdout_fraction > 0:
            holdout_count = max(
                1,
                math.ceil(len(available_instruments) * instrument_holdout_fraction),
            )
            maximum_holdout = len(available_instruments) - minimum_training_instruments
            if maximum_holdout < 1 or holdout_count > maximum_holdout:
                raise InvalidTrainingDataError(
                    "Instrument holdout requires enough distinct markets to retain "
                    f"{minimum_training_instruments} training instruments and at least "
                    "one test instrument."
                )
            holdout_order = sorted(
                available_instruments,
                key=lambda key: hashlib.sha256(key.encode("utf-8")).hexdigest(),
            )
            held_out_instruments = tuple(sorted(holdout_order[:holdout_count]))
            holdout_set = set(held_out_instruments)
            fit_examples = tuple(
                example for example in ordered
                if _instrument_provenance_key(example.features.instrument) not in holdout_set
            )
        timestamps = sorted({example.features.as_of for example in fit_examples})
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
            item for item in fit_examples if item.features.as_of < validation_start
        )
        initial_validation = tuple(
            item for item in fit_examples
            if validation_start <= item.features.as_of < test_start
        )
        test_pool = (
            tuple(
                item for item in ordered
                if _instrument_provenance_key(item.features.instrument)
                in set(held_out_instruments)
            )
            if held_out_instruments
            else fit_examples
        )
        test = tuple(item for item in test_pool if item.features.as_of >= test_start)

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

        training_instruments = {
            _instrument_provenance_key(item.features.instrument) for item in training
        }
        if len(training_instruments) < minimum_training_instruments:
            raise InvalidTrainingDataError(
                "Training partition contains fewer distinct instruments than the "
                "configured minimum."
            )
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
            held_out_instruments=held_out_instruments,
        )

    def split_directional_barrier_walk_forward_folds(
        self,
        examples: Sequence[LabelledTrainingExample],
        *,
        time_fold_count: int = 3,
        instrument_group_count: int = 3,
        initial_training_fraction: float = 0.45,
        validation_fraction: float = 0.15,
        test_fraction: float = 0.10,
        minimum_training_instruments: int = 5,
    ) -> tuple[WalkForwardSplit, ...]:
        """Build expanding time folds crossed with rotating unseen-asset groups.

        Every instrument group is tested in every future time window. Within a
        fold, training/validation markets and test markets are disjoint, while
        the train window expands and test windows move forward without overlap.
        Outcome windows reaching a partition boundary are purged. This is a
        research evidence tool, not a promotion or deployment gate.
        """
        if time_fold_count < 2:
            raise ValueError("At least two chronological walk-forward folds are required.")
        if instrument_group_count < 2:
            raise ValueError("At least two unseen-instrument groups are required.")
        for name, value in (
            ("initial_training_fraction", initial_training_fraction),
            ("validation_fraction", validation_fraction),
            ("test_fraction", test_fraction),
        ):
            if not math.isfinite(value) or value <= 0 or value >= 1:
                raise ValueError(f"{name} must be finite and between zero and one.")
        final_test_fraction = (
            initial_training_fraction
            + ((time_fold_count - 1) * test_fraction)
            + validation_fraction
            + test_fraction
        )
        if final_test_fraction > 1.0:
            raise ValueError(
                "Walk-forward fractions do not leave enough history for every time fold."
            )
        if minimum_training_instruments < 1:
            raise ValueError("Minimum training instrument count must be positive.")
        if not examples:
            raise InvalidTrainingDataError(
                "Cannot create directional barrier folds from an empty dataset."
            )

        retained, _ = self.purge_overlapping_outcomes(examples)
        if not retained:
            raise InvalidTrainingDataError(
                "No examples remain after purging overlapping outcome windows."
            )
        if any(example.directional_barrier_outcome is None for example in retained):
            raise InvalidTrainingDataError(
                "Every walk-forward example must contain a directional barrier outcome."
            )
        if len({example.features.timeframe for example in retained}) != 1:
            raise InvalidTrainingDataError(
                "Directional barrier folds require one timeframe."
            )

        instrument_keys = tuple(sorted({
            _instrument_provenance_key(example.features.instrument)
            for example in retained
        }))
        if instrument_group_count > len(instrument_keys):
            raise InvalidTrainingDataError(
                "Instrument group count cannot exceed the number of instruments."
            )
        # Stable hash ordering avoids provider-order dependence. Round-robin
        # assignment makes groups balanced and covers every market exactly once.
        holdout_order = sorted(
            instrument_keys,
            key=lambda key: hashlib.sha256(key.encode("utf-8")).hexdigest(),
        )
        holdout_groups = tuple(
            tuple(holdout_order[index::instrument_group_count])
            for index in range(instrument_group_count)
        )
        if any(
            len(instrument_keys) - len(group) < minimum_training_instruments
            for group in holdout_groups
        ):
            raise InvalidTrainingDataError(
                "Rotating unseen-instrument groups cannot retain the required "
                "minimum training instrument count."
            )

        timestamps = sorted({
            example.features.as_of for example in retained
        })
        if len(timestamps) < 10:
            raise InvalidTrainingDataError(
                "At least ten unique timestamps are required for walk-forward folds."
            )

        output: list[WalkForwardSplit] = []
        for time_fold_index in range(time_fold_count):
            train_end_fraction = (
                initial_training_fraction + time_fold_index * test_fraction
            )
            validation_end_fraction = train_end_fraction + validation_fraction
            test_end_fraction = validation_end_fraction + test_fraction
            train_end_index = max(1, int(len(timestamps) * train_end_fraction))
            validation_end_index = max(
                train_end_index + 1,
                int(len(timestamps) * validation_end_fraction),
            )
            test_end_index = max(
                validation_end_index + 1,
                int(len(timestamps) * test_end_fraction),
            )
            if test_end_index > len(timestamps):
                raise InvalidTrainingDataError(
                    "Walk-forward fold boundaries exceed the available timestamps."
                )
            validation_start = timestamps[train_end_index]
            test_start = timestamps[validation_end_index]
            test_end = (
                timestamps[test_end_index]
                if test_end_index < len(timestamps)
                else timestamps[-1] + timedelta(microseconds=1)
            )

            for held_out_group in holdout_groups:
                held_out_set = set(held_out_group)
                fit_examples = tuple(
                    example for example in retained
                    if _instrument_provenance_key(example.features.instrument)
                    not in held_out_set
                )
                initial_training = tuple(
                    example for example in fit_examples
                    if example.features.as_of < validation_start
                )
                initial_validation = tuple(
                    example for example in fit_examples
                    if validation_start <= example.features.as_of < test_start
                )
                training = tuple(
                    example for example in initial_training
                    if example.outcome.outcome_end_time < validation_start
                )
                validation = tuple(
                    example for example in initial_validation
                    if example.outcome.outcome_end_time < test_start
                )
                test = tuple(
                    example for example in retained
                    if _instrument_provenance_key(example.features.instrument)
                    in held_out_set
                    and test_start <= example.features.as_of < test_end
                )
                training_instruments = {
                    _instrument_provenance_key(example.features.instrument)
                    for example in training
                }
                validation_instruments = {
                    _instrument_provenance_key(example.features.instrument)
                    for example in validation
                }
                test_instruments = {
                    _instrument_provenance_key(example.features.instrument)
                    for example in test
                }
                if len(training_instruments) < minimum_training_instruments:
                    raise InvalidTrainingDataError(
                        "A directional barrier fold has too few training instruments."
                    )
                if not training or not validation or not test:
                    raise InvalidTrainingDataError(
                        "A directional barrier fold has an empty partition."
                    )
                if (
                    training_instruments & test_instruments
                    or validation_instruments & test_instruments
                    or test_instruments != held_out_set
                ):
                    raise InvalidTrainingDataError(
                        "A directional barrier fold does not preserve unseen-asset isolation."
                    )
                if any(
                    example.outcome.outcome_end_time >= validation_start
                    for example in training
                ) or any(
                    example.outcome.outcome_end_time >= test_start
                    for example in validation
                ):
                    raise InvalidTrainingDataError(
                        "A directional barrier fold contains an unpurged boundary outcome."
                    )
                output.append(
                    WalkForwardSplit(
                        training=training,
                        validation=validation,
                        test=test,
                        purged_training_count=len(initial_training) - len(training),
                        purged_validation_count=len(initial_validation) - len(validation),
                        validation_start=validation_start,
                        test_start=test_start,
                        held_out_instruments=tuple(sorted(held_out_group)),
                    )
                )
        return tuple(output)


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


def _average_precision(
    scores: Sequence[Decimal],
    labels: Sequence[bool],
) -> Decimal | None:
    """Return tie-safe binary average precision, or None without both classes.

    Equal scores are evaluated as one threshold group so input ordering cannot
    influence ranking quality. A one-class test set has no useful ranking
    discrimination evidence and is reported as unavailable.
    """
    if len(scores) != len(labels) or not scores:
        raise ValueError("Average-precision scores and labels must have equal non-zero length.")
    positive_count = sum(labels)
    if positive_count == 0 or positive_count == len(labels):
        return None

    ranked = sorted(
        zip(scores, labels, strict=True),
        key=lambda item: item[0],
        reverse=True,
    )
    cumulative_true = 0
    cumulative_seen = 0
    previous_score: Decimal | None = None
    group_true = 0
    group_size = 0
    average_precision = _ZERO

    for score, label in ranked:
        if previous_score is not None and score != previous_score:
            cumulative_true += group_true
            cumulative_seen += group_size
            if group_true:
                average_precision += (
                    Decimal(group_true) / Decimal(positive_count)
                ) * (Decimal(cumulative_true) / Decimal(cumulative_seen))
            group_true = 0
            group_size = 0
        previous_score = score
        group_true += int(label)
        group_size += 1

    if group_true:
        cumulative_true += group_true
        cumulative_seen += group_size
        average_precision += (
            Decimal(group_true) / Decimal(positive_count)
        ) * (Decimal(cumulative_true) / Decimal(cumulative_seen))
    return average_precision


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
    surge_brier_skill_score: Decimal | None
    surge_log_loss: Decimal
    surge_average_precision: Decimal | None
    surge_positive_count: int
    surge_negative_count: int
    tested_instruments: tuple[str, ...] = ()
    surge_probability_threshold: Decimal = Decimal("0.70")
    strategy_signal_count: int = 0
    strategy_gross_mean_return: Decimal | None = None
    test_rows_with_spread: int = 0
    test_row_spread_coverage: Decimal = _ZERO
    estimated_net_strategy_mean_return: Decimal | None = None
    estimated_net_strategy_positive_rate: Decimal | None = None
    selected_signals_with_spread: int = 0
    selected_signal_spread_coverage: Decimal = _ZERO
    early_surge_positive_count: int = 0
    early_surge_prevalence: Decimal = _ZERO
    early_surge_fraction_of_surges: Decimal | None = None
    median_time_to_surge_seconds: Decimal | None = None
    strategy_early_surge_count: int = 0
    strategy_early_surge_precision: Decimal | None = None


class ForecastEvaluator:
    """Evaluate forecasts only against matching, future-only realised outcomes."""

    def __init__(
        self,
        surge_probability_threshold: Decimal = Decimal("0.70"),
        maximum_inference_delay: timedelta = _DEFAULT_INFERENCE_DELAY,
        round_trip_fee_rate: Decimal = Decimal("0.001"),
        slippage_basis_points: Decimal = Decimal("5"),
    ) -> None:
        _probability(surge_probability_threshold, "surge probability threshold")
        if maximum_inference_delay < timedelta(0):
            raise ValueError("Maximum inference delay cannot be negative.")
        _finite_decimal(round_trip_fee_rate, "round_trip_fee_rate")
        _finite_decimal(slippage_basis_points, "slippage_basis_points")
        if round_trip_fee_rate < _ZERO or round_trip_fee_rate >= Decimal("0.10"):
            raise ValueError("Round-trip fee rate must be in [0, 0.10).")
        if slippage_basis_points < _ZERO or slippage_basis_points >= Decimal("10000"):
            raise ValueError("Slippage basis points must be in [0, 10000).")
        self.surge_probability_threshold = surge_probability_threshold
        self.maximum_inference_delay = maximum_inference_delay
        self.round_trip_fee_rate = round_trip_fee_rate
        self.slippage_basis_points = slippage_basis_points

    def evaluate(
        self,
        examples: Sequence[ForecastEvaluationExample],
        *,
        surge_reference_probability: Decimal | None = None,
    ) -> ForecastEvaluationMetrics:
        """Evaluate forecasts against outcomes and a point-in-time surge prior.

        The scheduled trainer supplies a prior calculated from the training
        partition. Standalone evaluation defaults to batch prevalence for
        descriptive reporting only; that default must not be used for promotion.
        """
        if surge_reference_probability is not None:
            _probability(surge_reference_probability, "surge reference probability")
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
        surge_log_loss = 0.0
        surge_positive_count = 0
        early_surge_positive_count = 0
        time_to_surge_values: list[Decimal] = []
        strategy_early_surge_count = 0
        return_absolute_error = _ZERO
        covered_intervals = 0
        true_positive = 0
        false_positive = 0
        false_negative = 0
        strategy_gross_returns: list[Decimal] = []
        strategy_net_returns: list[Decimal] = []
        test_rows_with_spread = 0
        selected_signals_with_spread = 0
        fixed_round_trip_cost = (
            self.round_trip_fee_rate * Decimal("2")
            + (self.slippage_basis_points / Decimal("10000")) * Decimal("2")
        )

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
            if outcome.is_surge:
                surge_positive_count += 1
                if outcome.time_to_surge_seconds is not None:
                    time_to_surge_values.append(outcome.time_to_surge_seconds)
            if outcome.is_early_surge:
                early_surge_positive_count += 1
            surge_probability = min(
                1.0 - 1e-12,
                max(1e-12, float(forecast.surge_probability)),
            )
            surge_log_loss -= (
                math.log(surge_probability)
                if outcome.is_surge
                else math.log(1.0 - surge_probability)
            )
            return_target = (
                outcome.strategy_realised_return
                if outcome.strategy_realised_return is not None
                else outcome.realised_return
            )
            return_absolute_error += abs(forecast.expected_return - return_target)
            if (
                forecast.lower_return_bound
                <= return_target
                <= forecast.upper_return_bound
            ):
                covered_intervals += 1

            # Inspect spread on every held-out row, not only predictions that
            # cross the strategy threshold. This diagnostic is deliberately
            # separate from selected-signal execution-cost coverage.
            spread_percent = features.spread_percent
            if spread_percent is None:
                spread_percent = features.additional_features.get(
                    "execution.spread_percent"
                )
            if spread_percent is None:
                spread_percent = features.additional_features.get(
                    "spot_flow.spread_percent"
                )
            if spread_percent is not None:
                _finite_decimal(spread_percent, "historical execution spread")
                if spread_percent < _ZERO:
                    raise InvalidEvaluationDataError(
                        "Historical execution spread cannot be negative."
                    )
                # Market-feature v9 requires a strictly positive spread;
                # a locked quote is unavailable, not a zero-cost execution.
                if spread_percent > _ZERO:
                    test_rows_with_spread += 1
                else:
                    spread_percent = None

            predicted_surge = forecast.surge_probability >= self.surge_probability_threshold
            if predicted_surge:
                strategy_gross_returns.append(return_target)
                if outcome.is_early_surge:
                    strategy_early_surge_count += 1
                if spread_percent is not None:
                    # Spread is stored in percent (0.20 means 0.20%, not 20%).
                    spread_cost = spread_percent / Decimal("100")
                    selected_signals_with_spread += 1
                    strategy_net_returns.append(
                        return_target - fixed_round_trip_cost - spread_cost
                    )
            if predicted_surge and outcome.is_surge:
                true_positive += 1
            elif predicted_surge and not outcome.is_surge:
                false_positive += 1
            elif not predicted_surge and outcome.is_surge:
                false_negative += 1

        count = Decimal(len(examples))
        surge_negative_count = len(examples) - surge_positive_count
        surge_average_precision = _average_precision(
            tuple(example.forecast.surge_probability for example in examples),
            tuple(example.outcome.is_surge for example in examples),
        )
        ordered_time_to_surge = sorted(time_to_surge_values)
        middle = len(ordered_time_to_surge) // 2
        median_time_to_surge = (
            (
                ordered_time_to_surge[middle]
                if len(ordered_time_to_surge) % 2
                else (
                    ordered_time_to_surge[middle - 1]
                    + ordered_time_to_surge[middle]
                ) / Decimal("2")
            )
            if ordered_time_to_surge else None
        )
        precision_denominator = true_positive + false_positive
        recall_denominator = true_positive + false_negative
        reference_probability = (
            surge_reference_probability
            if surge_reference_probability is not None
            else Decimal(surge_positive_count) / count
        )
        reference_float = float(reference_probability)
        reference_brier = sum(
            (reference_float - float(example.outcome.is_surge)) ** 2
            for example in examples
        ) / len(examples)
        model_brier = float(surge_brier / count)
        brier_skill_score = (
            Decimal(str(1.0 - (model_brier / reference_brier)))
            if reference_brier > 1e-15
            else None
        )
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
            surge_brier_skill_score=brier_skill_score,
            surge_log_loss=Decimal(str(surge_log_loss / len(examples))),
            surge_average_precision=surge_average_precision,
            surge_positive_count=surge_positive_count,
            surge_negative_count=surge_negative_count,
            tested_instruments=tuple(sorted({
                _instrument_provenance_key(example.features.instrument)
                for example in examples
            })),
            surge_probability_threshold=self.surge_probability_threshold,
            strategy_signal_count=len(strategy_gross_returns),
            test_rows_with_spread=test_rows_with_spread,
            test_row_spread_coverage=Decimal(test_rows_with_spread) / count,
            strategy_gross_mean_return=(
                sum(strategy_gross_returns, start=_ZERO)
                / Decimal(len(strategy_gross_returns))
                if strategy_gross_returns else None
            ),
            estimated_net_strategy_mean_return=(
                sum(strategy_net_returns, start=_ZERO)
                / Decimal(len(strategy_net_returns))
                if strategy_gross_returns
                and selected_signals_with_spread == len(strategy_gross_returns)
                else None
            ),
            estimated_net_strategy_positive_rate=(
                Decimal(sum(value > _ZERO for value in strategy_net_returns))
                / Decimal(len(strategy_net_returns))
                if strategy_gross_returns
                and selected_signals_with_spread == len(strategy_gross_returns)
                else None
            ),
            selected_signals_with_spread=selected_signals_with_spread,
            selected_signal_spread_coverage=(
                Decimal(selected_signals_with_spread)
                / Decimal(len(strategy_gross_returns))
                if strategy_gross_returns else _ZERO
            ),
            early_surge_positive_count=early_surge_positive_count,
            early_surge_prevalence=(
                Decimal(early_surge_positive_count) / count
            ),
            early_surge_fraction_of_surges=(
                Decimal(early_surge_positive_count) / Decimal(surge_positive_count)
                if surge_positive_count else None
            ),
            median_time_to_surge_seconds=median_time_to_surge,
            strategy_early_surge_count=strategy_early_surge_count,
            strategy_early_surge_precision=(
                Decimal(strategy_early_surge_count) / Decimal(len(strategy_gross_returns))
                if strategy_gross_returns else None
            ),
        )


# =============================================================================
# 7. Deterministic baseline model training and versioned artifact registry
# =============================================================================


_LINEAR_FEATURE_NAMES: tuple[str, ...] = (
    "return_1",
    "return_3",
    "sma_5_distance",
    "sma_20_distance",
    "rsi_fraction",
    "atr_fraction",
    "realised_volatility_20",
    "log_volume_ratio_20",
    "spread_fraction",
    "order_book_imbalance",
    "trend_regime",
    "volatility_regime",
    "trend_strength",
    "context_confidence",
    "data_quality_score",
)
_BASE_MISSINGNESS_SOURCE_NAMES: tuple[str, ...] = (
    "return_1",
    "return_3",
    "sma_5_distance",
    "sma_20_distance",
    "rsi_fraction",
    "atr_fraction",
    "realised_volatility_20",
    "log_volume_ratio_20",
    "spread_fraction",
    "order_book_imbalance",
    "trend_regime",
    "volatility_regime",
    "trend_strength",
)
_BASE_MISSINGNESS_FEATURE_NAMES: tuple[str, ...] = tuple(
    f"{name}.is_missing" for name in _BASE_MISSINGNESS_SOURCE_NAMES
)
_FEATURE_SCHEMA_VERSION = 3
_MARKET_FEATURE_DEFINITION_VERSION = 13
_CALIBRATION_METHOD_VERSION = 3
_OUTCOME_SAMPLING_METHOD_VERSION = 6
# Bump when candidate forecast/evaluation behavior changes and prior runs must be retried.
_MODEL_CANDIDATE_EVALUATION_VERSION = 3


def _training_summary_compatibility(
    summary: Mapping[str, object],
) -> dict[str, object]:
    """Describe whether a persisted training summary uses the active evaluation schema.

    This is a read-only schema diagnostic. It does not validate the owner-local
    corporate-action coverage itself and must never trigger a training run.
    """
    expected_versions = {
        "surge_label_version": 5,
        "feature_schema_version": _FEATURE_SCHEMA_VERSION,
        "market_feature_definition_version": _MARKET_FEATURE_DEFINITION_VERSION,
        "calibration_method_version": _CALIBRATION_METHOD_VERSION,
        "outcome_sampling_method_version": _OUTCOME_SAMPLING_METHOD_VERSION,
        "model_candidate_evaluation_version": _MODEL_CANDIDATE_EVALUATION_VERSION,
    }
    stored_versions = {
        field: summary.get(field)
        for field in expected_versions
    }
    missing_version_fields = [
        field for field in expected_versions if field not in summary
    ]
    version_mismatches = [
        {
            "field": field,
            "expected": expected,
            "actual": summary.get(field),
        }
        for field, expected in expected_versions.items()
        if field in summary
        and (type(summary.get(field)) is not int or summary.get(field) != expected)
    ]
    catalogue_provenance_available = isinstance(
        summary.get("corporate_action_catalogue"), dict
    )
    exclusion_diagnostics_available = isinstance(
        summary.get("corporate_action_exclusions"), dict
    )

    reasons = [
        f"{field}_missing"
        for field in missing_version_fields
    ]
    reasons.extend(
        f"{item['field']}_mismatch"
        for item in version_mismatches
    )
    if not catalogue_provenance_available:
        reasons.append("corporate_action_provenance_missing")
    if not exclusion_diagnostics_available:
        reasons.append("corporate_action_exclusion_diagnostics_missing")

    if version_mismatches:
        status = "outdated"
    elif missing_version_fields or not catalogue_provenance_available or not (
        exclusion_diagnostics_available
    ):
        status = "unverified"
    else:
        status = "current"

    return {
        "status": status,
        "compatible": status == "current",
        "expected_versions": expected_versions,
        "stored_versions": stored_versions,
        "missing_version_fields": missing_version_fields,
        "version_mismatches": version_mismatches,
        "corporate_action_provenance_available": catalogue_provenance_available,
        "corporate_action_exclusion_diagnostics_available": (
            exclusion_diagnostics_available
        ),
        "reasons": reasons,
        "note": (
            "Schema compatibility does not certify complete corporate-action "
            "coverage, model promotion, predictive accuracy, or profitability."
        ),
    }


_DIRECTION_ORDER: tuple[TradeDirection, ...] = (
    TradeDirection.LONG,
    TradeDirection.SHORT,
    TradeDirection.NO_TRADE,
)
_DIRECTIONAL_BARRIER_ORDER: tuple[str, ...] = (
    "UPPER_FIRST",
    "LOWER_FIRST",
    "NEITHER",
    "AMBIGUOUS",
)


class ModelTrainingError(LearningApplicationError):
    """Raised when a candidate model cannot be trained safely."""


class ModelPromotionRejectedError(LearningApplicationError):
    """Raised when held-out metrics do not satisfy the promotion policy."""


def _model_feature_vector(
    features: PredictionFeatures,
    feature_names: Sequence[str] = _LINEAR_FEATURE_NAMES,
    *,
    require_additional_features: bool = True,
) -> tuple[float, ...]:
    """Build a named extensible feature vector while preserving legacy base columns."""
    close = float(features.latest_close)
    if not math.isfinite(close) or close <= 0:
        raise ModelTrainingError("Model input latest_close must be finite and positive.")

    def optional(value: Decimal | None) -> float:
        return float(value) if value is not None else 0.0

    volume_ratio = max(0.0, optional(features.volume_ratio_20))
    data_quality = optional(features.data_quality_score)
    if data_quality > 1.0:
        data_quality /= 100.0
    trend_values = {
        "bullish": 1.0, "bearish": -1.0, "sideways": 0.0, "unknown": 0.0,
    }
    volatility_values = {
        "low": -1.0, "normal": 0.0, "high": 1.0, "unknown": 0.0,
    }
    named: dict[str, float] = {
        "return_1": optional(features.return_1),
        "return_3": optional(features.return_3),
        "sma_5_distance": (
            optional(features.sma_5) / close - 1.0
            if features.sma_5 is not None else 0.0
        ),
        "sma_20_distance": (
            optional(features.sma_20) / close - 1.0
            if features.sma_20 is not None else 0.0
        ),
        "rsi_fraction": optional(features.rsi_14) / 100.0,
        "atr_fraction": optional(features.atr_14) / close
        if features.atr_14 is not None else 0.0,
        "realised_volatility_20": optional(features.realised_volatility_20),
        "log_volume_ratio_20": math.log1p(volume_ratio),
        "spread_fraction": optional(features.spread_percent),
        "order_book_imbalance": optional(features.order_book_imbalance),
        "trend_regime": trend_values[features.trend_regime.value],
        "volatility_regime": volatility_values[features.volatility_regime.value],
        "trend_strength": optional(features.trend_strength),
        "context_confidence": float(features.context_confidence),
        "data_quality_score": data_quality,
    }
    missing_flags: dict[str, bool] = {
        "return_1": features.return_1 is None,
        "return_3": features.return_3 is None,
        "sma_5_distance": features.sma_5 is None,
        "sma_20_distance": features.sma_20 is None,
        "rsi_fraction": features.rsi_14 is None,
        "atr_fraction": features.atr_14 is None,
        "realised_volatility_20": features.realised_volatility_20 is None,
        "log_volume_ratio_20": features.volume_ratio_20 is None,
        "spread_fraction": features.spread_percent is None,
        "order_book_imbalance": features.order_book_imbalance is None,
        "trend_regime": features.trend_regime.value == "unknown",
        "volatility_regime": features.volatility_regime.value == "unknown",
        "trend_strength": features.trend_strength is None,
    }
    for name, value in features.additional_features.items():
        if name in named or name.endswith(".is_missing"):
            raise ModelTrainingError(
                f"Additional feature {name!r} conflicts with a reserved model feature name."
            )
        numeric = 0.0 if value is None else float(value)
        if not math.isfinite(numeric):
            raise ModelTrainingError(f"Model input feature {name!r} is non-finite.")
        named[name] = numeric
        missing_flags[name] = value is None

    selected = tuple(feature_names)
    if selected[:len(_LINEAR_FEATURE_NAMES)] != _LINEAR_FEATURE_NAMES:
        raise ModelTrainingError(
            "Model feature schema does not preserve the base feature contract."
        )
    if len(selected) != len(set(selected)):
        raise ModelTrainingError("Model feature schema contains duplicate names.")
    extras = selected[len(_LINEAR_FEATURE_NAMES):]
    missing = tuple(
        name for name in extras
        if not name.endswith(".is_missing") and name not in named
    )
    unrepresented_missing = tuple(
        name for name in missing if f"{name}.is_missing" not in extras
    )
    if unrepresented_missing and require_additional_features:
        raise ModelTrainingError(
            "Required model features are unavailable: "
            + ", ".join(unrepresented_missing[:8])
        )
    for name in missing:
        missing_flags[name] = True
    for name in extras:
        if name.endswith(".is_missing"):
            source_name = name[:-len(".is_missing")]
            named[name] = (
                1.0 if missing_flags.get(source_name, source_name not in named) else 0.0
            )
    values = tuple(named.get(name, 0.0) for name in selected)
    if not all(math.isfinite(value) for value in values):
        raise ModelTrainingError("Model input contains a non-finite or malformed feature.")
    return values


def _normalise_vector(
    values: Sequence[float],
    means: Sequence[float],
    scales: Sequence[float],
) -> tuple[float, ...]:
    if not (len(values) == len(means) == len(scales)):
        raise ModelTrainingError("Model feature vector dimensions do not match its artifact.")
    return tuple(
        (value - mean) / scale
        for value, mean, scale in zip(values, means, scales, strict=True)
    )


def _linear_logits(
    weights: Sequence[Sequence[float]],
    values: Sequence[float],
) -> tuple[float, ...]:
    extended = (1.0, *values)
    return tuple(
        sum(weight * value for weight, value in zip(row, extended, strict=True))
        for row in weights
    )


def _softmax(logits: Sequence[float], temperature: float = 1.0) -> tuple[float, ...]:
    scaled = tuple(value / temperature for value in logits)
    maximum = max(scaled)
    exponentials = tuple(math.exp(max(-60.0, value - maximum)) for value in scaled)
    total = sum(exponentials)
    if not math.isfinite(total) or total <= 0:
        raise ModelTrainingError("Softmax probability normalisation failed.")
    return tuple(value / total for value in exponentials)


def _sigmoid(value: float) -> float:
    bounded = max(-60.0, min(60.0, value))
    if bounded >= 0:
        exponential = math.exp(-bounded)
        return 1.0 / (1.0 + exponential)
    exponential = math.exp(bounded)
    return exponential / (1.0 + exponential)


def _dot(weights: Sequence[float], values: Sequence[float]) -> float:
    return sum(weight * value for weight, value in zip(weights, (1.0, *values), strict=True))


@dataclass(frozen=True, slots=True)
class LinearModelTrainingConfig:
    """Small deterministic CPU training configuration; no external ML runtime."""

    epochs: int = 350
    learning_rate: float = 0.04
    l2_penalty: float = 0.001
    minimum_training_samples: int = 60
    minimum_calibration_samples: int = 20
    minimum_calibration_class_samples: int = 5
    maximum_calibration_ece: float = 0.20
    paper_fee_rate: Decimal = Decimal("0.001")
    paper_slippage_basis_points: Decimal = Decimal("5")

    def __post_init__(self) -> None:
        if self.epochs < 1:
            raise ValueError("Model training epochs must be positive.")
        if not math.isfinite(self.learning_rate) or self.learning_rate <= 0:
            raise ValueError("Model learning rate must be finite and positive.")
        if not math.isfinite(self.l2_penalty) or self.l2_penalty < 0:
            raise ValueError("Model L2 penalty must be finite and non-negative.")
        if self.minimum_training_samples < 10:
            raise ValueError("At least ten training samples are required.")
        if self.minimum_calibration_samples < 10:
            raise ValueError("At least ten calibration samples are required.")
        if self.minimum_calibration_class_samples < 1:
            raise ValueError("At least one calibration sample per class is required.")
        if (
            not math.isfinite(self.maximum_calibration_ece)
            or self.maximum_calibration_ece < 0
            or self.maximum_calibration_ece > 1
        ):
            raise ValueError("Maximum calibration ECE must be between zero and one.")
        _finite_decimal(self.paper_fee_rate, "paper fee rate")
        _finite_decimal(self.paper_slippage_basis_points, "paper slippage basis points")
        if self.paper_fee_rate < _ZERO or self.paper_fee_rate >= Decimal("0.10"):
            raise ValueError("Paper fee rate must be in [0, 0.10).")
        if (
            self.paper_slippage_basis_points < _ZERO
            or self.paper_slippage_basis_points >= Decimal("10000")
        ):
            raise ValueError("Paper slippage basis points must be in [0, 10000).")


@dataclass(frozen=True, slots=True)
class LinearModelArtifact:
    """JSON-serialisable, versioned inference parameters; never a pickle."""

    model_id: str
    model_version: str
    horizon: PredictionHorizon
    training_data_cutoff: datetime
    feature_names: tuple[str, ...]
    feature_means: tuple[float, ...]
    feature_scales: tuple[float, ...]
    direction_weights: tuple[tuple[float, ...], ...]
    surge_weights: tuple[float, ...]
    return_weights: tuple[float, ...]
    direction_temperature: float
    surge_temperature: float
    interval_radius: float
    calibrated: bool
    training_sample_count: int
    calibration_sample_count: int
    feature_schema_version: int = 1
    surge_label_version: int = 5
    training_instruments: tuple[str, ...] = ()
    calibration_expected_calibration_error: float | None = None
    calibration_surge_positive_count: int = 0
    calibration_surge_negative_count: int = 0
    calibration_direction_expected_calibration_error: float | None = None
    calibration_direction_up_count: int = 0
    calibration_direction_down_count: int = 0
    calibration_direction_neutral_count: int = 0
    direction_calibrated: bool = False
    calibration_fit_sample_count: int = 0
    calibration_method_version: int = _CALIBRATION_METHOD_VERSION
    outcome_sampling_method_version: int = _OUTCOME_SAMPLING_METHOD_VERSION
    surge_label_configuration_fingerprint: str = (
        _DEFAULT_SURGE_LABEL_CONFIGURATION_FINGERPRINT
    )
    market_feature_definition_version: int = _MARKET_FEATURE_DEFINITION_VERSION
    # Model weights are tied to the candle interval used during feature construction.
    timeframe: str = "1m"

    def __post_init__(self) -> None:
        timeframe = self.timeframe.strip()
        _timeframe_duration(timeframe)
        object.__setattr__(self, "timeframe", timeframe)
        normalized_instruments = tuple(sorted({
            item.strip() for item in self.training_instruments if item.strip()
        }))
        if len(normalized_instruments) != len(self.training_instruments):
            raise ValueError("Model training instrument provenance contains blanks or duplicates.")
        object.__setattr__(self, "training_instruments", normalized_instruments)
        object.__setattr__(
            self,
            "training_data_cutoff",
            _aware(self.training_data_cutoff, "training_data_cutoff"),
        )
        if not self.model_id.strip() or not self.model_version.strip():
            raise ValueError("Model artifact identity cannot be empty.")
        if self.feature_names[:len(_LINEAR_FEATURE_NAMES)] != _LINEAR_FEATURE_NAMES:
            raise ValueError("Model artifact does not preserve the base feature schema.")
        if len(self.feature_names) != len(set(self.feature_names)):
            raise ValueError("Model artifact feature names must be unique.")
        extra_names = self.feature_names[len(_LINEAR_FEATURE_NAMES):]
        if any(not re.fullmatch(r"[a-z][a-z0-9_.-]{0,127}", name) for name in extra_names):
            raise ValueError("Model artifact contains an invalid additional feature name.")
        has_missingness_columns = any(name.endswith(".is_missing") for name in extra_names)
        expected_feature_schema = (
            _FEATURE_SCHEMA_VERSION
            if has_missingness_columns
            else 2 if extra_names else 1
        )
        if self.feature_schema_version != expected_feature_schema:
            raise ValueError("Model artifact feature_schema_version does not match its fields.")
        if has_missingness_columns and not set(_BASE_MISSINGNESS_FEATURE_NAMES).issubset(
            extra_names
        ):
            raise ValueError("Model artifact is missing required base missingness columns.")
        if self.surge_label_version not in {1, 2, 3, 4, 5}:
            raise ValueError("Model artifact surge_label_version is unsupported.")
        if self.calibration_method_version not in {1, 2, 3}:
            raise ValueError("Model artifact calibration_method_version is unsupported.")
        if self.outcome_sampling_method_version not in {1, 2, 3, 4, 5, 6}:
            raise ValueError("Model artifact outcome_sampling_method_version is unsupported.")
        if self.market_feature_definition_version not in {
            1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13
        }:
            raise ValueError("Model artifact market_feature_definition_version is unsupported.")
        if self.surge_label_configuration_fingerprint and not re.fullmatch(
            r"[a-f0-9]{64}", self.surge_label_configuration_fingerprint
        ):
            raise ValueError("Model artifact surge label configuration fingerprint is invalid.")
        feature_count = len(self.feature_names)
        if len(self.feature_means) != feature_count or len(self.feature_scales) != feature_count:
            raise ValueError("Model artifact normalisation dimensions are invalid.")
        if len(self.direction_weights) != len(_DIRECTION_ORDER):
            raise ValueError("Model artifact must contain three directional classifiers.")
        if any(len(row) != feature_count + 1 for row in self.direction_weights):
            raise ValueError("Directional model weight dimensions are invalid.")
        if len(self.surge_weights) != feature_count + 1:
            raise ValueError("Surge model weight dimensions are invalid.")
        if len(self.return_weights) != feature_count + 1:
            raise ValueError("Expected-return model weight dimensions are invalid.")
        numeric_values = [
            *self.feature_means,
            *self.feature_scales,
            *(value for row in self.direction_weights for value in row),
            *self.surge_weights,
            *self.return_weights,
            self.direction_temperature,
            self.surge_temperature,
            self.interval_radius,
        ]
        if not all(math.isfinite(value) for value in numeric_values):
            raise ValueError("Model artifact contains non-finite numeric values.")
        if any(value <= 0 for value in self.feature_scales):
            raise ValueError("Model feature scales must be positive.")
        if self.direction_temperature <= 0 or self.surge_temperature <= 0:
            raise ValueError("Model calibration temperatures must be positive.")
        if self.interval_radius < 0:
            raise ValueError("Model interval radius cannot be negative.")
        calibration_ece = self.calibration_expected_calibration_error
        if calibration_ece is not None and (
            not math.isfinite(calibration_ece) or calibration_ece < 0 or calibration_ece > 1
        ):
            raise ValueError("Model calibration ECE must be between zero and one.")
        direction_ece = self.calibration_direction_expected_calibration_error
        if direction_ece is not None and (
            not math.isfinite(direction_ece) or direction_ece < 0 or direction_ece > 1
        ):
            raise ValueError("Directional calibration ECE must be between zero and one.")
        if not isinstance(self.direction_calibrated, bool):
            raise ValueError("Directional calibration state must be boolean.")
        if (
            self.calibration_surge_positive_count < 0
            or self.calibration_surge_negative_count < 0
            or self.calibration_direction_up_count < 0
            or self.calibration_direction_down_count < 0
            or self.calibration_direction_neutral_count < 0
            or self.calibration_fit_sample_count < 0
        ):
            raise ValueError("Model calibration counts cannot be negative.")
        if self.training_sample_count < 1 or self.calibration_sample_count < 0:
            raise ValueError("Model artifact sample counts are invalid.")

    def to_json(self) -> str:
        payload: dict[str, object] = {
            "model_id": self.model_id,
            "model_version": self.model_version,
            "horizon_name": self.horizon.name,
            "horizon_seconds": self.horizon.duration.total_seconds(),
            "training_data_cutoff": self.training_data_cutoff.isoformat(),
            "feature_names": list(self.feature_names),
            "feature_schema_version": self.feature_schema_version,
            "surge_label_version": self.surge_label_version,
            "training_instruments": list(self.training_instruments),
            "calibration_expected_calibration_error": (
                self.calibration_expected_calibration_error
            ),
            "calibration_surge_positive_count": self.calibration_surge_positive_count,
            "calibration_surge_negative_count": self.calibration_surge_negative_count,
            "calibration_direction_expected_calibration_error": (
                self.calibration_direction_expected_calibration_error
            ),
            "calibration_direction_up_count": self.calibration_direction_up_count,
            "calibration_direction_down_count": self.calibration_direction_down_count,
            "calibration_direction_neutral_count": self.calibration_direction_neutral_count,
            "direction_calibrated": self.direction_calibrated,
            "calibration_fit_sample_count": self.calibration_fit_sample_count,
            "calibration_method_version": self.calibration_method_version,
            "outcome_sampling_method_version": self.outcome_sampling_method_version,
            "surge_label_configuration_fingerprint": (
                self.surge_label_configuration_fingerprint
            ),
            "market_feature_definition_version": self.market_feature_definition_version,
            "timeframe": self.timeframe,
            "feature_means": list(self.feature_means),
            "feature_scales": list(self.feature_scales),
            "direction_weights": [list(row) for row in self.direction_weights],
            "surge_weights": list(self.surge_weights),
            "return_weights": list(self.return_weights),
            "direction_temperature": self.direction_temperature,
            "surge_temperature": self.surge_temperature,
            "interval_radius": self.interval_radius,
            "calibrated": self.calibrated,
            "training_sample_count": self.training_sample_count,
            "calibration_sample_count": self.calibration_sample_count,
        }
        return json.dumps(payload, separators=(",", ":"), sort_keys=True)

    @classmethod
    def from_json(cls, payload_json: str) -> LinearModelArtifact:
        payload = json.loads(payload_json)
        return cls(
            model_id=str(payload["model_id"]),
            model_version=str(payload["model_version"]),
            horizon=PredictionHorizon(
                str(payload["horizon_name"]),
                timedelta(seconds=float(payload["horizon_seconds"])),
            ),
            training_data_cutoff=datetime.fromisoformat(
                str(payload["training_data_cutoff"])
            ),
            feature_names=tuple(str(item) for item in payload["feature_names"]),
            feature_means=tuple(float(item) for item in payload["feature_means"]),
            feature_scales=tuple(float(item) for item in payload["feature_scales"]),
            direction_weights=tuple(
                tuple(float(item) for item in row)
                for row in payload["direction_weights"]
            ),
            surge_weights=tuple(float(item) for item in payload["surge_weights"]),
            return_weights=tuple(float(item) for item in payload["return_weights"]),
            direction_temperature=float(payload["direction_temperature"]),
            surge_temperature=float(payload["surge_temperature"]),
            interval_radius=float(payload["interval_radius"]),
            calibrated=bool(payload["calibrated"]),
            training_sample_count=int(payload["training_sample_count"]),
            calibration_sample_count=int(payload["calibration_sample_count"]),
            feature_schema_version=int(payload.get("feature_schema_version", 1)),
            # Historical artifacts did not distinguish upward surges from drops.
            surge_label_version=int(payload.get("surge_label_version", 1)),
            training_instruments=tuple(
                str(item) for item in payload.get("training_instruments", ())
            ),
            calibration_expected_calibration_error=(
                float(payload["calibration_expected_calibration_error"])
                if payload.get("calibration_expected_calibration_error") is not None
                else None
            ),
            calibration_surge_positive_count=int(
                payload.get("calibration_surge_positive_count", 0)
            ),
            calibration_surge_negative_count=int(
                payload.get("calibration_surge_negative_count", 0)
            ),
            calibration_direction_expected_calibration_error=(
                float(payload["calibration_direction_expected_calibration_error"])
                if payload.get("calibration_direction_expected_calibration_error") is not None
                else None
            ),
            calibration_direction_up_count=int(
                payload.get("calibration_direction_up_count", 0)
            ),
            calibration_direction_down_count=int(
                payload.get("calibration_direction_down_count", 0)
            ),
            calibration_direction_neutral_count=int(
                payload.get("calibration_direction_neutral_count", 0)
            ),
            direction_calibrated=bool(payload.get("direction_calibrated", False)),
            calibration_fit_sample_count=int(
                payload.get("calibration_fit_sample_count", 0)
            ),
            # Artifacts created before the independent audit are deliberately legacy.
            calibration_method_version=int(payload.get("calibration_method_version", 1)),
            # Older candidates did not purge overlapping forward outcome windows.
            outcome_sampling_method_version=int(
                payload.get("outcome_sampling_method_version", 1)
            ),
            # Pre-existing artefacts cannot prove which stop/deadband generated labels.
            surge_label_configuration_fingerprint=str(
                payload.get("surge_label_configuration_fingerprint", "")
            ),
            # Older artefacts predate quote-notional taker-flow features.
            market_feature_definition_version=int(
                payload.get("market_feature_definition_version", 1)
            ),
            # Older artifacts were trained on the original one-minute configuration.
            timeframe=str(payload.get("timeframe", "1m")),
        )


class LinearPredictionModel:
    """Read-only directional, upward-surge and return inference model."""

    def __init__(self, artifact: LinearModelArtifact) -> None:
        self.artifact = artifact

    @property
    def direction_calibrated(self) -> bool:
        return (
            self.artifact.direction_calibrated
            and self.artifact.calibration_direction_expected_calibration_error is not None
            and self.artifact.calibration_method_version == _CALIBRATION_METHOD_VERSION
        )

    @property
    def calibrated(self) -> bool:
        return (
            self.artifact.calibrated
            and self.artifact.calibration_method_version == _CALIBRATION_METHOD_VERSION
            and self.artifact.outcome_sampling_method_version
            == _OUTCOME_SAMPLING_METHOD_VERSION
            and self.artifact.surge_label_version == 5
            and self.artifact.feature_schema_version == _FEATURE_SCHEMA_VERSION
            and self.artifact.market_feature_definition_version
            == _MARKET_FEATURE_DEFINITION_VERSION
            and bool(self.artifact.surge_label_configuration_fingerprint)
        )

    @property
    def horizon(self) -> PredictionHorizon:
        return self.artifact.horizon

    @property
    def timeframe(self) -> str:
        return self.artifact.timeframe

    @property
    def feature_schema_version(self) -> int:
        return self.artifact.feature_schema_version

    @property
    def surge_label_version(self) -> int:
        return self.artifact.surge_label_version

    @property
    def surge_label_configuration_fingerprint(self) -> str:
        return self.artifact.surge_label_configuration_fingerprint

    @property
    def market_feature_definition_version(self) -> int:
        return self.artifact.market_feature_definition_version

    @property
    def calibration_method_version(self) -> int:
        return self.artifact.calibration_method_version

    @property
    def calibration_fit_sample_count(self) -> int:
        return self.artifact.calibration_fit_sample_count

    @property
    def outcome_sampling_method_version(self) -> int:
        return self.artifact.outcome_sampling_method_version

    @property
    def training_instruments(self) -> tuple[str, ...]:
        return self.artifact.training_instruments

    @property
    def calibration_expected_calibration_error(self) -> float | None:
        return self.artifact.calibration_expected_calibration_error

    @property
    def calibration_surge_positive_count(self) -> int:
        return self.artifact.calibration_surge_positive_count

    @property
    def calibration_surge_negative_count(self) -> int:
        return self.artifact.calibration_surge_negative_count

    def predict(
        self,
        features: PredictionFeatures,
        horizon: PredictionHorizon,
    ) -> ModelForecast:
        if horizon != self.artifact.horizon:
            raise LearningApplicationError(
                "Active linear model does not support the requested prediction horizon."
            )
        if features.timeframe != self.artifact.timeframe:
            raise LearningApplicationError(
                "Active linear model was trained on a different candle timeframe."
            )
        vector = _normalise_vector(
            _model_feature_vector(features, self.artifact.feature_names),
            self.artifact.feature_means,
            self.artifact.feature_scales,
        )
        direction_logits = _linear_logits(self.artifact.direction_weights, vector)
        probabilities = _softmax(
            direction_logits,
            temperature=self.artifact.direction_temperature,
        )
        surge_logit = _dot(self.artifact.surge_weights, vector)
        surge_probability = _sigmoid(surge_logit / self.artifact.surge_temperature)
        expected_return = _dot(self.artifact.return_weights, vector)
        radius = self.artifact.interval_radius

        def decimal_probability(value: float) -> Decimal:
            return Decimal(str(max(0.0, min(1.0, value))))

        probability_up = decimal_probability(probabilities[0])
        # The omitted NO_TRADE class can be effectively zero. In that case,
        # float normalisation may make the other two softmax values sum to
        # 1.0000000000000002. Preserve the LONG probability and cap SHORT to
        # the remaining simplex mass before converting the forecast contract.
        probability_down = min(
            decimal_probability(probabilities[1]),
            _ONE - probability_up,
        )

        return ModelForecast(
            horizon=horizon,
            generated_at=features.as_of,
            training_data_cutoff=self.artifact.training_data_cutoff,
            probability_up=probability_up,
            probability_down=probability_down,
            surge_probability=decimal_probability(surge_probability),
            expected_return=Decimal(str(expected_return)),
            lower_return_bound=Decimal(str(expected_return - radius)),
            upper_return_bound=Decimal(str(expected_return + radius)),
            model_id=self.artifact.model_id,
            model_version=self.artifact.model_version,
            calibrated=self.calibrated,
            direction_calibrated=self.direction_calibrated,
        )


class RegisteredPredictionModel(PredictionModel, Protocol):
    """Runtime contract for an active model loaded by the model registry."""

    @property
    def calibrated(self) -> bool: ...

    @property
    def direction_calibrated(self) -> bool: ...

    @property
    def horizon(self) -> PredictionHorizon: ...

    @property
    def timeframe(self) -> str: ...

    @property
    def feature_schema_version(self) -> int: ...

    @property
    def surge_label_version(self) -> int: ...

    @property
    def surge_label_configuration_fingerprint(self) -> str: ...

    @property
    def market_feature_definition_version(self) -> int: ...

    @property
    def calibration_method_version(self) -> int: ...

    @property
    def calibration_fit_sample_count(self) -> int: ...

    @property
    def outcome_sampling_method_version(self) -> int: ...

    @property
    def training_instruments(self) -> tuple[str, ...]: ...

    @property
    def calibration_expected_calibration_error(self) -> float | None: ...

    @property
    def calibration_surge_positive_count(self) -> int: ...

    @property
    def calibration_surge_negative_count(self) -> int: ...


class ModelArtifactAdapter(Protocol):
    """Portable artifact decoder registered for one model algorithm family."""

    @property
    def family_id(self) -> str: ...

    def load_model(self, artifact_json: str) -> RegisteredPredictionModel: ...


class LinearModelArtifactAdapter:
    """Built-in adapter for the deterministic linear baseline family."""

    @property
    def family_id(self) -> str:
        return "linear"

    def load_model(self, artifact_json: str) -> RegisteredPredictionModel:
        return LinearPredictionModel(LinearModelArtifact.from_json(artifact_json))


@dataclass(frozen=True, slots=True)
class ModelTrainingCandidate:
    """Unpromoted candidate together with untouched test-partition metrics."""

    model: LinearPredictionModel
    test_metrics: ForecastEvaluationMetrics
    training_sample_count: int
    validation_sample_count: int
    test_sample_count: int
    calibration_diagnostics: dict[str, object] | None = None

    @property
    def artifact(self) -> LinearModelArtifact:
        return self.model.artifact


class LinearModelTrainer:
    """Fit deterministic baseline predictors on train; calibrate on validation only."""

    # Search a broad logarithmic range with enough resolution to avoid the
    # coarse nine-point grid missing useful temperature values. Calibration
    # still fits only on the purged validation-fit partition; the later audit
    # partition remains untouched.
    _TEMPERATURES: tuple[float, ...] = tuple(
        10.0 ** (-1.0 + (2.0 * index / 80.0))
        for index in range(81)
    )

    def __init__(self, config: LinearModelTrainingConfig | None = None) -> None:
        self.config = config or LinearModelTrainingConfig()

    def train_candidate(
        self,
        split: WalkForwardSplit,
        *,
        model_id: str,
        model_version: str,
        surge_label_configuration_fingerprint: str = (
            _DEFAULT_SURGE_LABEL_CONFIGURATION_FINGERPRINT
        ),
        market_feature_definition_version: int = _MARKET_FEATURE_DEFINITION_VERSION,
        included_feature_families: Sequence[str] | None = None,
    ) -> ModelTrainingCandidate:
        if market_feature_definition_version != _MARKET_FEATURE_DEFINITION_VERSION:
            raise ModelTrainingError("Market feature definition version is outdated.")
        if not surge_label_configuration_fingerprint or not re.fullmatch(
            r"[a-f0-9]{64}", surge_label_configuration_fingerprint
        ):
            raise ModelTrainingError("Surge label configuration fingerprint is invalid.")
        if not model_id.strip() or not model_version.strip():
            raise ModelTrainingError("Candidate model identity cannot be empty.")
        if len(split.training) < self.config.minimum_training_samples:
            raise ModelTrainingError("Training partition has too few samples.")
        if len(split.validation) < self.config.minimum_calibration_samples:
            raise ModelTrainingError("Validation partition has too few calibration samples.")
        if not split.test:
            raise ModelTrainingError("A held-out test partition is required.")

        all_examples = (*split.training, *split.validation, *split.test)
        horizons = {example.outcome.horizon for example in all_examples}
        if len(horizons) != 1:
            raise ModelTrainingError("A model candidate must use exactly one horizon.")
        horizon = next(iter(horizons))
        timeframes = {example.features.timeframe for example in all_examples}
        if len(timeframes) != 1:
            raise ModelTrainingError("A model candidate must use exactly one candle timeframe.")
        timeframe = next(iter(timeframes))
        if any(example.features.instrument.quote_asset == "" for example in all_examples):
            raise ModelTrainingError("Training data contains an invalid quote asset.")

        training_cutoff = max(
            example.outcome.outcome_end_time for example in split.validation
        )
        first_test_time = min(example.features.as_of for example in split.test)
        if training_cutoff >= first_test_time:
            raise ModelTrainingError(
                "Validation outcomes overlap the held-out test partition."
            )

        raw_extra_feature_names = {
            name
            for example in split.training
            for name, value in example.features.additional_features.items()
            if value is not None
        }
        if any(
            name in _LINEAR_FEATURE_NAMES or name.endswith(".is_missing")
            for name in raw_extra_feature_names
        ):
            raise ModelTrainingError(
                "Additional feature names conflict with the reserved model feature schema."
            )
        available_feature_families = {
            name.partition(".")[0] for name in raw_extra_feature_names
        }
        if included_feature_families is None:
            selected_extra_feature_names = raw_extra_feature_names
        else:
            requested_families = tuple(included_feature_families)
            if (
                len(requested_families) != len(set(requested_families))
                or any(
                    not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", family)
                    for family in requested_families
                )
            ):
                raise ModelTrainingError("Feature-family selection is invalid.")
            unknown_families = set(requested_families) - available_feature_families
            if unknown_families:
                raise ModelTrainingError(
                    "Feature-family selection references unavailable training inputs."
                )
            selected_families = set(requested_families)
            selected_extra_feature_names = {
                name for name in raw_extra_feature_names
                if name.partition(".")[0] in selected_families
            }
        missingness_feature_names = {
            f"{name}.is_missing"
            for name in (*_BASE_MISSINGNESS_SOURCE_NAMES, *selected_extra_feature_names)
        }
        extra_feature_names = tuple(sorted(
            selected_extra_feature_names | missingness_feature_names
        ))
        feature_names = (*_LINEAR_FEATURE_NAMES, *extra_feature_names)
        raw_training = tuple(
            _model_feature_vector(
                example.features,
                feature_names,
                require_additional_features=False,
            )
            for example in split.training
        )
        means = tuple(
            sum(row[column] for row in raw_training) / len(raw_training)
            for column in range(len(feature_names))
        )
        variances = tuple(
            sum((row[column] - means[column]) ** 2 for row in raw_training)
            / len(raw_training)
            for column in range(len(feature_names))
        )
        scales = tuple(
            math.sqrt(value) if value > 1e-12 else 1.0
            for value in variances
        )

        training_vectors = tuple(
            _normalise_vector(row, means, scales) for row in raw_training
        )
        direction_labels = tuple(
            _DIRECTION_ORDER.index(example.outcome.direction)
            for example in split.training
        )
        surge_labels = tuple(int(example.outcome.is_surge) for example in split.training)
        return_labels = tuple(
            float(
                example.outcome.strategy_realised_return
                if example.outcome.strategy_realised_return is not None
                else example.outcome.realised_return
            )
            for example in split.training
        )

        direction_weights = self._fit_softmax(training_vectors, direction_labels)
        surge_weights = self._fit_binary(training_vectors, surge_labels)
        return_weights = self._fit_regression(training_vectors, return_labels)

        validation_vectors = tuple(
            _normalise_vector(
                _model_feature_vector(
                example.features,
                feature_names,
                require_additional_features=False,
            ),
                means, scales
            )
            for example in split.validation
        )
        # Fit calibration on earlier validation rows and assess reliability on
        # later rows. Purge fit labels whose forward outcome windows reach into
        # the audit period so the two partitions do not share outcome candles.
        calibration_split_index = len(split.validation) // 2
        initial_fit_examples = split.validation[:calibration_split_index]
        audit_examples = split.validation[calibration_split_index:]
        audit_start = (
            min(example.features.as_of for example in audit_examples)
            if audit_examples else None
        )
        fit_indices = tuple(
            index
            for index, example in enumerate(initial_fit_examples)
            if audit_start is not None and example.outcome.outcome_end_time < audit_start
        )
        fit_examples = tuple(initial_fit_examples[index] for index in fit_indices)
        fit_vectors = tuple(validation_vectors[index] for index in fit_indices)
        audit_vectors = validation_vectors[calibration_split_index:]

        fit_direction_labels = tuple(
            _DIRECTION_ORDER.index(example.outcome.direction)
            for example in fit_examples
        )
        fit_surge_labels = tuple(int(example.outcome.is_surge) for example in fit_examples)
        audit_surge_labels = tuple(int(example.outcome.is_surge) for example in audit_examples)
        fit_direction_logits = tuple(
            _linear_logits(direction_weights, vector) for vector in fit_vectors
        )
        audit_direction_logits = tuple(
            _linear_logits(direction_weights, vector) for vector in audit_vectors
        )
        audit_direction_labels = tuple(
            _DIRECTION_ORDER.index(example.outcome.direction)
            for example in audit_examples
        )
        fit_surge_logits = tuple(_dot(surge_weights, vector) for vector in fit_vectors)
        audit_surge_logits = tuple(_dot(surge_weights, vector) for vector in audit_vectors)

        direction_temperature = self._calibrate_multiclass(
            fit_direction_logits, fit_direction_labels
        )
        surge_temperature = self._calibrate_binary(fit_surge_logits, fit_surge_labels)

        # Return-interval radius is fitted only on the calibration-fit partition.
        fit_residuals = [
            abs(
                _dot(return_weights, vector)
                - float(
                    example.outcome.strategy_realised_return
                    if example.outcome.strategy_realised_return is not None
                    else example.outcome.realised_return
                )
            )
            for example, vector in zip(fit_examples, fit_vectors, strict=True)
        ]
        interval_radius = self._quantile(fit_residuals, 0.90) if fit_residuals else 0.0

        # ECE and reported calibration class counts use only untouched audit rows.
        calibration_probabilities = tuple(
            _sigmoid(logit / surge_temperature) for logit in audit_surge_logits
        )
        calibration_ece = self._expected_calibration_error(
            calibration_probabilities, audit_surge_labels
        )
        calibration_positive_count = sum(audit_surge_labels)
        calibration_negative_count = len(audit_surge_labels) - calibration_positive_count
        fit_positive_count = sum(fit_surge_labels)
        fit_negative_count = len(fit_surge_labels) - fit_positive_count

        audit_direction_probabilities = tuple(
            _softmax(logits, direction_temperature)
            for logits in audit_direction_logits
        )
        calibration_direction_up_count = audit_direction_labels.count(
            _DIRECTION_ORDER.index(TradeDirection.LONG)
        )
        calibration_direction_down_count = audit_direction_labels.count(
            _DIRECTION_ORDER.index(TradeDirection.SHORT)
        )
        calibration_direction_neutral_count = audit_direction_labels.count(
            _DIRECTION_ORDER.index(TradeDirection.NO_TRADE)
        )
        fit_direction_counts = tuple(
            fit_direction_labels.count(class_index)
            for class_index in range(len(_DIRECTION_ORDER))
        )
        audit_direction_counts = (
            calibration_direction_up_count,
            calibration_direction_down_count,
            calibration_direction_neutral_count,
        )
        direction_class_ece = tuple(
            self._expected_calibration_error(
                tuple(
                    probabilities[class_index]
                    for probabilities in audit_direction_probabilities
                ),
                tuple(
                    int(label == class_index)
                    for label in audit_direction_labels
                ),
            )
            for class_index in range(len(_DIRECTION_ORDER))
        )
        calibration_direction_ece = max(direction_class_ece, default=1.0)
        minimum_class_samples = self.config.minimum_calibration_class_samples
        minimum_partition_samples = self.config.minimum_calibration_samples
        maximum_calibration_ece = self.config.maximum_calibration_ece

        # Measure fit and untouched-audit quality separately. Only fit metrics
        # describe the data used to select temperature; audit metrics never
        # influence temperature selection or the existing pass/fail gates.
        def binary_probability_metrics(
            logits: Sequence[float],
            labels: Sequence[int],
            temperature: float,
        ) -> dict[str, float | None]:
            if not logits or len(logits) != len(labels):
                return {"brier_score": None, "log_loss": None}
            probabilities = tuple(
                min(1.0 - 1e-12, max(1e-12, _sigmoid(logit / temperature)))
                for logit in logits
            )
            brier = sum(
                (probability - float(label)) ** 2
                for probability, label in zip(probabilities, labels, strict=True)
            ) / len(labels)
            log_loss = -sum(
                math.log(probability) if label else math.log(1.0 - probability)
                for probability, label in zip(probabilities, labels, strict=True)
            ) / len(labels)
            return {"brier_score": brier, "log_loss": log_loss}

        def multiclass_probability_metrics(
            logits: Sequence[Sequence[float]],
            labels: Sequence[int],
            temperature: float,
        ) -> dict[str, float | None]:
            if not logits or len(logits) != len(labels):
                return {"brier_score": None, "log_loss": None}
            probabilities = tuple(_softmax(row, temperature) for row in logits)
            brier = sum(
                sum(
                    (probability - float(class_index == label)) ** 2
                    for class_index, probability in enumerate(row)
                )
                for row, label in zip(probabilities, labels, strict=True)
            ) / len(labels)
            log_loss = -sum(
                math.log(max(1e-12, row[label]))
                for row, label in zip(probabilities, labels, strict=True)
            ) / len(labels)
            return {"brier_score": brier, "log_loss": log_loss}

        temperature_minimum = self._TEMPERATURES[0]
        temperature_maximum = self._TEMPERATURES[-1]

        def temperature_search_diagnostics(temperature: float) -> dict[str, object]:
            at_minimum = math.isclose(
                temperature, temperature_minimum, rel_tol=1e-12, abs_tol=1e-15
            )
            at_maximum = math.isclose(
                temperature, temperature_maximum, rel_tol=1e-12, abs_tol=1e-15
            )
            boundary = (
                "minimum" if at_minimum
                else "maximum" if at_maximum
                else None
            )
            return {
                "selected": temperature,
                "search_minimum": temperature_minimum,
                "search_maximum": temperature_maximum,
                "search_candidate_count": len(self._TEMPERATURES),
                "search_boundary": boundary,
                "search_boundary_hit": boundary is not None,
            }

        fit_surge_metrics = binary_probability_metrics(
            fit_surge_logits, fit_surge_labels, surge_temperature
        )
        fit_surge_unit_metrics = binary_probability_metrics(
            fit_surge_logits, fit_surge_labels, 1.0
        )
        audit_surge_metrics = binary_probability_metrics(
            audit_surge_logits, audit_surge_labels, surge_temperature
        )
        fit_direction_metrics = multiclass_probability_metrics(
            fit_direction_logits, fit_direction_labels, direction_temperature
        )
        fit_direction_unit_metrics = multiclass_probability_metrics(
            fit_direction_logits, fit_direction_labels, 1.0
        )
        audit_direction_metrics = multiclass_probability_metrics(
            audit_direction_logits, audit_direction_labels, direction_temperature
        )

        training_positive_count = sum(surge_labels)
        training_negative_count = len(surge_labels) - training_positive_count
        surge_rejection_reasons: list[str] = []
        if training_positive_count < minimum_class_samples:
            surge_rejection_reasons.append("training_positive_class_below_minimum")
        if training_negative_count < minimum_class_samples:
            surge_rejection_reasons.append("training_negative_class_below_minimum")
        if len(fit_examples) < minimum_partition_samples:
            surge_rejection_reasons.append("calibration_fit_partition_below_minimum")
        if len(audit_examples) < minimum_partition_samples:
            surge_rejection_reasons.append("calibration_audit_partition_below_minimum")
        if fit_positive_count < minimum_class_samples:
            surge_rejection_reasons.append("fit_positive_class_below_minimum")
        if fit_negative_count < minimum_class_samples:
            surge_rejection_reasons.append("fit_negative_class_below_minimum")
        if calibration_positive_count < minimum_class_samples:
            surge_rejection_reasons.append("audit_positive_class_below_minimum")
        if calibration_negative_count < minimum_class_samples:
            surge_rejection_reasons.append("audit_negative_class_below_minimum")
        if calibration_ece > maximum_calibration_ece:
            surge_rejection_reasons.append("audit_ece_above_maximum")
        calibrated = not surge_rejection_reasons

        # Direction probabilities have a separate one-vs-rest reliability audit.
        # A good upward-surge model can still be promoted in surge-only mode when
        # direction is sparse or poorly calibrated; directional decisions remain
        # disabled until every class passes its own fit/audit count and ECE gates.
        direction_class_names = ("long", "short", "no_trade")
        training_direction_counts = tuple(
            direction_labels.count(class_index)
            for class_index in range(len(_DIRECTION_ORDER))
        )
        training_direction_count_by_class = dict(
            zip(direction_class_names, training_direction_counts, strict=True)
        )
        fit_direction_count_by_class = dict(
            zip(direction_class_names, fit_direction_counts, strict=True)
        )
        audit_direction_count_by_class = dict(
            zip(direction_class_names, audit_direction_counts, strict=True)
        )
        direction_class_ece_by_class = dict(
            zip(direction_class_names, direction_class_ece, strict=True)
        )
        direction_rejection_reasons: list[str] = []
        if len(fit_examples) < minimum_partition_samples:
            direction_rejection_reasons.append("calibration_fit_partition_below_minimum")
        if len(audit_examples) < minimum_partition_samples:
            direction_rejection_reasons.append("calibration_audit_partition_below_minimum")
        for class_name, count in fit_direction_count_by_class.items():
            if count < minimum_class_samples:
                direction_rejection_reasons.append(
                    f"fit_{class_name}_class_below_minimum"
                )
        for class_name, count in audit_direction_count_by_class.items():
            if count < minimum_class_samples:
                direction_rejection_reasons.append(
                    f"audit_{class_name}_class_below_minimum"
                )
        if calibration_direction_ece > maximum_calibration_ece:
            direction_rejection_reasons.append("audit_one_vs_rest_ece_above_maximum")
        direction_calibrated = not direction_rejection_reasons

        calibration_diagnostics: dict[str, object] = {
            "status": "calibrated" if calibrated else "uncalibrated",
            "calibrated": calibrated,
            "direction_calibrated": direction_calibrated,
            "surge_rejection_reasons": surge_rejection_reasons,
            "direction_rejection_reasons": direction_rejection_reasons,
            "calibration_method_version": _CALIBRATION_METHOD_VERSION,
            "minimum_partition_samples": minimum_partition_samples,
            "minimum_class_samples": minimum_class_samples,
            "maximum_calibration_ece": maximum_calibration_ece,
            "fit_partition_initial_sample_count": len(initial_fit_examples),
            "fit_partition_purged_sample_count": (
                len(initial_fit_examples) - len(fit_examples)
            ),
            "surge": {
                "calibrated": calibrated,
                "training_sample_count": len(surge_labels),
                "training_positive_count": training_positive_count,
                "training_negative_count": training_negative_count,
                "fit_sample_count": len(fit_examples),
                "fit_positive_count": fit_positive_count,
                "fit_negative_count": fit_negative_count,
                "audit_sample_count": len(audit_examples),
                "audit_positive_count": calibration_positive_count,
                "audit_negative_count": calibration_negative_count,
                "audit_expected_calibration_error": calibration_ece,
                "temperature_selection_objective": "brier_score_on_purged_fit_partition",
                "fit_brier_score": fit_surge_metrics["brier_score"],
                "fit_brier_score_at_temperature_one": (
                    fit_surge_unit_metrics["brier_score"]
                ),
                "audit_brier_score": audit_surge_metrics["brier_score"],
                "audit_log_loss": audit_surge_metrics["log_loss"],
                "temperature": temperature_search_diagnostics(surge_temperature),
                "rejection_reasons": surge_rejection_reasons,
            },
            "direction": {
                "calibrated": direction_calibrated,
                "training_sample_count": len(direction_labels),
                "training_class_counts": training_direction_count_by_class,
                "fit_sample_count": len(fit_examples),
                "fit_class_counts": fit_direction_count_by_class,
                "audit_sample_count": len(audit_examples),
                "audit_class_counts": audit_direction_count_by_class,
                "audit_one_vs_rest_ece_by_class": direction_class_ece_by_class,
                "audit_maximum_one_vs_rest_ece": calibration_direction_ece,
                "temperature_selection_objective": "log_loss_on_purged_fit_partition",
                "fit_log_loss": fit_direction_metrics["log_loss"],
                "fit_log_loss_at_temperature_one": (
                    fit_direction_unit_metrics["log_loss"]
                ),
                "audit_brier_score": audit_direction_metrics["brier_score"],
                "audit_log_loss": audit_direction_metrics["log_loss"],
                "temperature": temperature_search_diagnostics(direction_temperature),
                "rejection_reasons": direction_rejection_reasons,
            },
        }
        artifact = LinearModelArtifact(
            model_id=model_id,
            model_version=model_version,
            horizon=horizon,
            training_data_cutoff=training_cutoff,
            feature_names=feature_names,
            feature_means=means,
            feature_scales=scales,
            direction_weights=direction_weights,
            surge_weights=surge_weights,
            return_weights=return_weights,
            direction_temperature=direction_temperature,
            surge_temperature=surge_temperature,
            interval_radius=interval_radius,
            calibrated=calibrated,
            training_sample_count=len(split.training),
            calibration_sample_count=len(audit_examples),
            feature_schema_version=_FEATURE_SCHEMA_VERSION,
            surge_label_version=5,
            calibration_fit_sample_count=len(fit_examples),
            calibration_method_version=_CALIBRATION_METHOD_VERSION,
            outcome_sampling_method_version=_OUTCOME_SAMPLING_METHOD_VERSION,
            surge_label_configuration_fingerprint=(
                surge_label_configuration_fingerprint
            ),
            market_feature_definition_version=market_feature_definition_version,
            timeframe=timeframe,
            training_instruments=tuple(sorted({
                "|".join((
                    example.features.instrument.exchange_id,
                    example.features.instrument.market_type,
                    example.features.instrument.product_type,
                    example.features.instrument.symbol,
                ))
                for example in split.training
            })),
            calibration_expected_calibration_error=calibration_ece,
            calibration_surge_positive_count=calibration_positive_count,
            calibration_surge_negative_count=calibration_negative_count,
            calibration_direction_expected_calibration_error=calibration_direction_ece,
            calibration_direction_up_count=calibration_direction_up_count,
            calibration_direction_down_count=calibration_direction_down_count,
            calibration_direction_neutral_count=calibration_direction_neutral_count,
            direction_calibrated=direction_calibrated,
        )
        model = LinearPredictionModel(artifact)
        test_evaluations = tuple(
            ForecastEvaluationExample(
                features=example.features,
                forecast=model.predict(example.features, horizon),
                outcome=example.outcome,
            )
            for example in split.test
        )
        training_surge_prevalence = Decimal(sum(surge_labels)) / Decimal(len(surge_labels))
        metrics = ForecastEvaluator(
            surge_probability_threshold=Decimal("0.70"),
            round_trip_fee_rate=self.config.paper_fee_rate,
            slippage_basis_points=self.config.paper_slippage_basis_points,
        ).evaluate(
            test_evaluations,
            surge_reference_probability=training_surge_prevalence,
        )
        return ModelTrainingCandidate(
            model=model,
            test_metrics=metrics,
            training_sample_count=len(split.training),
            validation_sample_count=len(split.validation),
            test_sample_count=len(split.test),
            calibration_diagnostics=calibration_diagnostics,
        )

    def train_early_surge_research(
        self,
        split: WalkForwardSplit,
        *,
        included_feature_families: Sequence[str] | None = (),
        probability_threshold: Decimal = Decimal("0.70"),
    ) -> dict[str, object]:
        """Fit a non-deployable early-surge classifier on the existing split.

        The method deliberately returns metrics only. It does not create a model
        artifact, register a candidate, or expose probabilities to production
        inference. Feature scaling is fit on training only; temperature
        calibration uses an earlier purged validation subset; metrics use only
        the untouched test partition.
        """
        _probability(probability_threshold, "early-surge research probability threshold")
        base_result: dict[str, object] = {
            "experiment": "early_surge_research_head",
            "probability_threshold": str(probability_threshold),
            "training_sample_count": len(split.training),
            "validation_sample_count": len(split.validation),
            "test_sample_count": len(split.test),
        }
        if (
            len(split.training) < self.config.minimum_training_samples
            or len(split.validation) < self.config.minimum_calibration_samples
            or not split.test
        ):
            return {
                **base_result,
                "status": "insufficient_partition_samples",
            }

        all_examples = (*split.training, *split.validation, *split.test)
        horizons = {example.outcome.horizon for example in all_examples}
        timeframes = {example.features.timeframe for example in all_examples}
        if len(horizons) != 1 or len(timeframes) != 1:
            raise ModelTrainingError(
                "Early-surge research requires one horizon and one timeframe."
            )
        first_test_time = min(example.features.as_of for example in split.test)
        validation_cutoff = max(
            example.outcome.outcome_end_time for example in split.validation
        )
        if validation_cutoff >= first_test_time:
            raise ModelTrainingError(
                "Early-surge validation outcomes overlap the held-out test partition."
            )

        raw_extra_feature_names = {
            name
            for example in split.training
            for name, value in example.features.additional_features.items()
            if value is not None
        }
        if any(
            name in _LINEAR_FEATURE_NAMES or name.endswith(".is_missing")
            for name in raw_extra_feature_names
        ):
            raise ModelTrainingError(
                "Early-surge additional features conflict with the reserved schema."
            )
        available_families = {
            name.partition(".")[0] for name in raw_extra_feature_names
        }
        if included_feature_families is None:
            selected_families = available_families
            selected_extra_names = raw_extra_feature_names
        else:
            requested = tuple(included_feature_families)
            if (
                len(requested) != len(set(requested))
                or any(
                    not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", family)
                    for family in requested
                )
            ):
                raise ModelTrainingError(
                    "Early-surge feature-family selection is invalid."
                )
            unknown = set(requested) - available_families
            if unknown:
                raise ModelTrainingError(
                    "Early-surge feature-family selection references unavailable inputs."
                )
            selected_families = set(requested)
            selected_extra_names = {
                name for name in raw_extra_feature_names
                if name.partition(".")[0] in selected_families
            }

        missingness_names = {
            f"{name}.is_missing"
            for name in (*_BASE_MISSINGNESS_SOURCE_NAMES, *selected_extra_names)
        }
        feature_names = (
            *_LINEAR_FEATURE_NAMES,
            *tuple(sorted(selected_extra_names | missingness_names)),
        )
        raw_training = tuple(
            _model_feature_vector(
                example.features,
                feature_names,
                require_additional_features=False,
            )
            for example in split.training
        )
        means = tuple(
            sum(row[column] for row in raw_training) / len(raw_training)
            for column in range(len(feature_names))
        )
        variances = tuple(
            sum((row[column] - means[column]) ** 2 for row in raw_training)
            / len(raw_training)
            for column in range(len(feature_names))
        )
        scales = tuple(
            math.sqrt(value) if value > 1e-12 else 1.0
            for value in variances
        )
        training_vectors = tuple(
            _normalise_vector(row, means, scales) for row in raw_training
        )
        training_labels = tuple(
            int(example.outcome.is_early_surge) for example in split.training
        )
        training_positive_count = sum(training_labels)
        training_negative_count = len(training_labels) - training_positive_count
        base_result.update({
            "feature_count": len(feature_names),
            "included_feature_families": sorted(selected_families),
            "training_early_surge_positive_count": training_positive_count,
            "training_early_surge_negative_count": training_negative_count,
        })
        if not training_positive_count or not training_negative_count:
            return {
                **base_result,
                "status": "insufficient_training_class_variation",
                "calibrated": False,
            }

        early_weights = self._fit_binary(training_vectors, training_labels)
        validation_vectors = tuple(
            _normalise_vector(
                _model_feature_vector(
                    example.features,
                    feature_names,
                    require_additional_features=False,
                ),
                means,
                scales,
            )
            for example in split.validation
        )
        calibration_split_index = len(split.validation) // 2
        initial_fit_examples = split.validation[:calibration_split_index]
        audit_examples = split.validation[calibration_split_index:]
        audit_start = (
            min(example.features.as_of for example in audit_examples)
            if audit_examples else None
        )
        fit_indices = tuple(
            index
            for index, example in enumerate(initial_fit_examples)
            if audit_start is not None
            and example.outcome.outcome_end_time < audit_start
        )
        fit_examples = tuple(initial_fit_examples[index] for index in fit_indices)
        fit_vectors = tuple(validation_vectors[index] for index in fit_indices)
        audit_vectors = validation_vectors[calibration_split_index:]
        fit_labels = tuple(
            int(example.outcome.is_early_surge) for example in fit_examples
        )
        audit_labels = tuple(
            int(example.outcome.is_early_surge) for example in audit_examples
        )
        fit_positive_count = sum(fit_labels)
        fit_negative_count = len(fit_labels) - fit_positive_count
        audit_positive_count = sum(audit_labels)
        audit_negative_count = len(audit_labels) - audit_positive_count
        fit_logits = tuple(
            _dot(early_weights, vector) for vector in fit_vectors
        )
        audit_logits = tuple(
            _dot(early_weights, vector) for vector in audit_vectors
        )
        temperature = self._calibrate_binary(fit_logits, fit_labels)
        audit_probabilities = tuple(
            _sigmoid(logit / temperature) for logit in audit_logits
        )
        calibration_ece = self._expected_calibration_error(
            audit_probabilities,
            audit_labels,
        )
        minimum_class_samples = self.config.minimum_calibration_class_samples
        calibrated = (
            len(fit_examples) >= self.config.minimum_calibration_samples
            and len(audit_examples) >= self.config.minimum_calibration_samples
            and fit_positive_count >= minimum_class_samples
            and fit_negative_count >= minimum_class_samples
            and audit_positive_count >= minimum_class_samples
            and audit_negative_count >= minimum_class_samples
            and calibration_ece <= self.config.maximum_calibration_ece
        )

        test_vectors = tuple(
            _normalise_vector(
                _model_feature_vector(
                    example.features,
                    feature_names,
                    require_additional_features=False,
                ),
                means,
                scales,
            )
            for example in split.test
        )
        test_labels = tuple(
            int(example.outcome.is_early_surge) for example in split.test
        )
        test_probabilities = tuple(
            _sigmoid(_dot(early_weights, vector) / temperature)
            for vector in test_vectors
        )
        test_positive_count = sum(test_labels)
        test_negative_count = len(test_labels) - test_positive_count
        test_count = len(test_labels)
        prior = Decimal(training_positive_count) / Decimal(len(training_labels))
        prior_float = float(prior)
        reference_brier = sum(
            (prior_float - float(label)) ** 2 for label in test_labels
        ) / test_count
        test_brier = sum(
            (probability - float(label)) ** 2
            for probability, label in zip(test_probabilities, test_labels, strict=True)
        ) / test_count
        brier_skill = (
            1.0 - test_brier / reference_brier
            if reference_brier > 1e-15 else None
        )
        log_loss = -sum(
            math.log(min(1.0 - 1e-12, max(1e-12, probability)))
            if label else
            math.log(min(1.0 - 1e-12, max(1e-12, 1.0 - probability)))
            for probability, label in zip(test_probabilities, test_labels, strict=True)
        ) / test_count

        selected = tuple(
            index for index, probability in enumerate(test_probabilities)
            if Decimal(str(probability)) >= probability_threshold
        )
        selected_positive = sum(test_labels[index] for index in selected)
        precision = (
            Decimal(selected_positive) / Decimal(len(selected))
            if selected else None
        )
        recall = (
            Decimal(selected_positive) / Decimal(test_positive_count)
            if test_positive_count else None
        )

        average_precision = _average_precision(
            tuple(Decimal(str(value)) for value in test_probabilities),
            tuple(bool(value) for value in test_labels),
        )

        fixed_round_trip_cost = (
            self.config.paper_fee_rate * Decimal("2")
            + self.config.paper_slippage_basis_points / Decimal("10000") * Decimal("2")
        )
        selected_gross_returns: list[Decimal] = []
        selected_net_returns: list[Decimal] = []
        selected_spread_count = 0
        for index in selected:
            example = split.test[index]
            outcome = example.outcome
            gross_return = (
                outcome.strategy_realised_return
                if outcome.strategy_realised_return is not None
                else outcome.realised_return
            )
            selected_gross_returns.append(gross_return)
            spread = example.features.spread_percent
            if spread is None:
                spread = example.features.additional_features.get(
                    "execution.spread_percent"
                )
            if spread is None:
                spread = example.features.additional_features.get(
                    "spot_flow.spread_percent"
                )
            if spread is not None and spread.is_finite() and spread >= _ZERO:
                selected_spread_count += 1
                selected_net_returns.append(
                    gross_return - fixed_round_trip_cost - spread / Decimal("100")
                )

        return {
            **base_result,
            "status": "completed" if calibrated else "uncalibrated_research_only",
            "calibrated": calibrated,
            "calibration_temperature": str(temperature),
            "calibration_expected_calibration_error": str(calibration_ece),
            "calibration_fit_sample_count": len(fit_examples),
            "calibration_fit_early_surge_positive_count": fit_positive_count,
            "calibration_fit_early_surge_negative_count": fit_negative_count,
            "calibration_audit_sample_count": len(audit_examples),
            "calibration_audit_early_surge_positive_count": audit_positive_count,
            "calibration_audit_early_surge_negative_count": audit_negative_count,
            "test_early_surge_positive_count": test_positive_count,
            "test_early_surge_negative_count": test_negative_count,
            "test_early_surge_prevalence": str(
                Decimal(test_positive_count) / Decimal(test_count)
            ),
            "test_brier_score": str(test_brier),
            "test_brier_skill_score": (
                str(brier_skill) if brier_skill is not None else None
            ),
            "test_log_loss": str(log_loss),
            "test_average_precision": (
                str(average_precision) if average_precision is not None else None
            ),
            "test_precision_at_threshold": (
                str(precision) if precision is not None else None
            ),
            "test_recall_at_threshold": (
                str(recall) if recall is not None else None
            ),
            "selected_signal_count": len(selected),
            "selected_early_surge_precision": (
                str(precision) if precision is not None else None
            ),
            "selected_signal_gross_mean_return": (
                str(sum(selected_gross_returns, start=_ZERO) / Decimal(len(selected_gross_returns)))
                if selected_gross_returns else None
            ),
            "selected_signal_estimated_net_mean_return": (
                str(sum(selected_net_returns, start=_ZERO) / Decimal(len(selected_net_returns)))
                if selected_net_returns and selected_spread_count == len(selected_gross_returns)
                else None
            ),
            "selected_signals_with_spread": selected_spread_count,
            "selected_signal_spread_coverage": (
                str(Decimal(selected_spread_count) / Decimal(len(selected)))
                if selected else "0"
            ),
        }

    def train_directional_barrier_research(
        self,
        split: WalkForwardSplit,
        *,
        included_feature_families: Sequence[str] | None = (),
    ) -> dict[str, object]:
        """Fit a metrics-only four-class first-passage research classifier.

        This model is deliberately not serialised, registered, promoted or
        exposed to inference. Features and weights are fit on training rows,
        temperature is selected on an earlier purged validation subset, and
        reliability is audited on later validation rows. All reported
        predictive metrics use only the untouched test partition.
        """
        base_result: dict[str, object] = {
            "experiment": "directional_barrier_research_head",
            "class_order": list(_DIRECTIONAL_BARRIER_ORDER),
            "training_sample_count": len(split.training),
            "validation_sample_count": len(split.validation),
            "test_sample_count": len(split.test),
        }
        if (
            len(split.training) < self.config.minimum_training_samples
            or len(split.validation) < self.config.minimum_calibration_samples
            or not split.test
        ):
            return {
                **base_result,
                "status": "insufficient_partition_samples",
                "calibrated": False,
            }

        all_examples = (*split.training, *split.validation, *split.test)
        missing_barrier_count = sum(
            example.directional_barrier_outcome is None
            for example in all_examples
        )
        if missing_barrier_count:
            return {
                **base_result,
                "status": "missing_directional_barrier_labels",
                "missing_directional_barrier_label_count": missing_barrier_count,
                "calibrated": False,
            }

        def barrier_for(example: LabelledTrainingExample) -> DirectionalBarrierOutcome:
            barrier = example.directional_barrier_outcome
            if barrier is None:
                raise ModelTrainingError(
                    "Directional barrier research row is missing its outcome label."
                )
            return barrier

        horizons = {barrier_for(example).horizon for example in all_examples}
        timeframes = {example.features.timeframe for example in all_examples}
        if len(horizons) != 1 or len(timeframes) != 1:
            raise ModelTrainingError(
                "Directional barrier research requires one horizon and one timeframe."
            )
        first_test_time = min(example.features.as_of for example in split.test)
        validation_cutoff = max(
            barrier_for(example).outcome_end_time for example in split.validation
        )
        if validation_cutoff >= first_test_time:
            raise ModelTrainingError(
                "Directional barrier validation outcomes overlap the held-out test partition."
            )

        raw_extra_feature_names = {
            name
            for example in split.training
            for name, value in example.features.additional_features.items()
            if value is not None
        }
        if any(
            name in _LINEAR_FEATURE_NAMES or name.endswith(".is_missing")
            for name in raw_extra_feature_names
        ):
            raise ModelTrainingError(
                "Directional barrier additional features conflict with the reserved schema."
            )
        available_families = {
            name.partition(".")[0] for name in raw_extra_feature_names
        }
        if included_feature_families is None:
            selected_families = available_families
            selected_extra_names = raw_extra_feature_names
        else:
            requested = tuple(included_feature_families)
            if (
                len(requested) != len(set(requested))
                or any(
                    not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", family)
                    for family in requested
                )
            ):
                raise ModelTrainingError(
                    "Directional barrier feature-family selection is invalid."
                )
            unknown = set(requested) - available_families
            if unknown:
                raise ModelTrainingError(
                    "Directional barrier feature-family selection references unavailable inputs."
                )
            selected_families = set(requested)
            selected_extra_names = {
                name for name in raw_extra_feature_names
                if name.partition(".")[0] in selected_families
            }

        missingness_names = {
            f"{name}.is_missing"
            for name in (*_BASE_MISSINGNESS_SOURCE_NAMES, *selected_extra_names)
        }
        feature_names = (
            *_LINEAR_FEATURE_NAMES,
            *tuple(sorted(selected_extra_names | missingness_names)),
        )
        raw_training = tuple(
            _model_feature_vector(
                example.features,
                feature_names,
                require_additional_features=False,
            )
            for example in split.training
        )
        means = tuple(
            sum(row[column] for row in raw_training) / len(raw_training)
            for column in range(len(feature_names))
        )
        variances = tuple(
            sum((row[column] - means[column]) ** 2 for row in raw_training)
            / len(raw_training)
            for column in range(len(feature_names))
        )
        scales = tuple(
            math.sqrt(value) if value > 1e-12 else 1.0
            for value in variances
        )
        training_vectors = tuple(
            _normalise_vector(row, means, scales) for row in raw_training
        )

        class_indices = {
            class_name: index
            for index, class_name in enumerate(_DIRECTIONAL_BARRIER_ORDER)
        }

        def labels_for(
            examples: Sequence[LabelledTrainingExample],
        ) -> tuple[int, ...]:
            return tuple(
                class_indices[barrier_for(example).barrier_class]
                for example in examples
            )

        training_labels = labels_for(split.training)

        def class_counts(labels: Sequence[int]) -> dict[str, int]:
            return {
                class_name: sum(label == class_index for label in labels)
                for class_index, class_name in enumerate(_DIRECTIONAL_BARRIER_ORDER)
            }

        training_counts = class_counts(training_labels)
        base_result.update({
            "feature_count": len(feature_names),
            "included_feature_families": sorted(selected_families),
            "training_class_counts": training_counts,
        })
        if any(count == 0 for count in training_counts.values()):
            return {
                **base_result,
                "status": "insufficient_training_class_variation",
                "calibrated": False,
            }

        weights = self._fit_softmax_classes(
            training_vectors,
            training_labels,
            class_count=len(_DIRECTIONAL_BARRIER_ORDER),
        )
        validation_vectors = tuple(
            _normalise_vector(
                _model_feature_vector(
                    example.features,
                    feature_names,
                    require_additional_features=False,
                ),
                means,
                scales,
            )
            for example in split.validation
        )
        calibration_split_index = len(split.validation) // 2
        initial_fit_examples = split.validation[:calibration_split_index]
        audit_examples = split.validation[calibration_split_index:]
        audit_start = (
            min(example.features.as_of for example in audit_examples)
            if audit_examples else None
        )
        fit_indices = tuple(
            index
            for index, example in enumerate(initial_fit_examples)
            if audit_start is not None
            and barrier_for(example).outcome_end_time < audit_start
        )
        fit_examples = tuple(initial_fit_examples[index] for index in fit_indices)
        fit_vectors = tuple(validation_vectors[index] for index in fit_indices)
        audit_vectors = validation_vectors[calibration_split_index:]
        fit_labels = labels_for(fit_examples)
        audit_labels = labels_for(audit_examples)
        fit_counts = class_counts(fit_labels)
        audit_counts = class_counts(audit_labels)
        fit_logits = tuple(
            _linear_logits(weights, vector) for vector in fit_vectors
        )
        audit_logits = tuple(
            _linear_logits(weights, vector) for vector in audit_vectors
        )
        temperature = self._calibrate_multiclass(fit_logits, fit_labels)
        audit_probability_rows = tuple(
            _softmax(logits, temperature) for logits in audit_logits
        )
        calibration_ece_by_class = {
            class_name: self._expected_calibration_error(
                tuple(row[class_index] for row in audit_probability_rows),
                tuple(int(label == class_index) for label in audit_labels),
            )
            for class_index, class_name in enumerate(_DIRECTIONAL_BARRIER_ORDER)
        }
        calibration_ece = max(calibration_ece_by_class.values(), default=1.0)
        minimum_class_samples = self.config.minimum_calibration_class_samples
        all_validation_classes_supported = all(
            fit_counts[class_name] >= minimum_class_samples
            and audit_counts[class_name] >= minimum_class_samples
            for class_name in _DIRECTIONAL_BARRIER_ORDER
        )
        calibrated = (
            len(fit_examples) >= self.config.minimum_calibration_samples
            and len(audit_examples) >= self.config.minimum_calibration_samples
            and all_validation_classes_supported
            and calibration_ece <= self.config.maximum_calibration_ece
        )

        test_vectors = tuple(
            _normalise_vector(
                _model_feature_vector(
                    example.features,
                    feature_names,
                    require_additional_features=False,
                ),
                means,
                scales,
            )
            for example in split.test
        )
        test_labels = labels_for(split.test)
        test_probability_rows = tuple(
            _softmax(_linear_logits(weights, vector), temperature)
            for vector in test_vectors
        )
        test_counts = class_counts(test_labels)
        test_sample_count = len(test_labels)
        class_count = len(_DIRECTIONAL_BARRIER_ORDER)
        training_priors = tuple(
            training_counts[class_name] / len(training_labels)
            for class_name in _DIRECTIONAL_BARRIER_ORDER
        )
        model_brier = sum(
            sum(
                (row[class_index] - float(label == class_index)) ** 2
                for class_index in range(class_count)
            )
            for row, label in zip(test_probability_rows, test_labels, strict=True)
        ) / test_sample_count
        reference_brier = sum(
            sum(
                (training_priors[class_index] - float(label == class_index)) ** 2
                for class_index in range(class_count)
            )
            for label in test_labels
        ) / test_sample_count
        brier_skill = (
            1.0 - model_brier / reference_brier
            if reference_brier > 1e-15 else None
        )
        log_loss = -sum(
            math.log(max(1e-12, row[label]))
            for row, label in zip(test_probability_rows, test_labels, strict=True)
        ) / test_sample_count

        confusion = [[0 for _ in range(class_count)] for _ in range(class_count)]
        predicted_labels: list[int] = []
        for row, actual in zip(test_probability_rows, test_labels, strict=True):
            predicted = max(range(class_count), key=lambda index: row[index])
            predicted_labels.append(predicted)
            confusion[actual][predicted] += 1
        accuracy = sum(
            confusion[index][index] for index in range(class_count)
        ) / test_sample_count
        per_class_metrics: dict[str, dict[str, str | None]] = {}
        per_class_average_precision: dict[str, Decimal | None] = {}
        per_class_recalls: list[float] = []
        for class_index, class_name in enumerate(_DIRECTIONAL_BARRIER_ORDER):
            true_positive = confusion[class_index][class_index]
            predicted_count = sum(
                confusion[actual][class_index] for actual in range(class_count)
            )
            actual_count = test_counts[class_name]
            precision = (
                true_positive / predicted_count if predicted_count else None
            )
            recall = true_positive / actual_count if actual_count else None
            if recall is not None:
                per_class_recalls.append(recall)

            binary_labels = tuple(
                int(label == class_index) for label in test_labels
            )
            scores = tuple(
                row[class_index] for row in test_probability_rows
            )
            average_precision = _average_precision(
                tuple(Decimal(str(score)) for score in scores),
                tuple(bool(label) for label in binary_labels),
            )
            per_class_average_precision[class_name] = average_precision
            class_brier = sum(
                (row[class_index] - float(label == class_index)) ** 2
                for row, label in zip(test_probability_rows, test_labels, strict=True)
            ) / test_sample_count
            per_class_metrics[class_name] = {
                "precision": str(precision) if precision is not None else None,
                "recall": str(recall) if recall is not None else None,
                "average_precision": (
                    str(average_precision)
                    if average_precision is not None else None
                ),
                "brier_score": str(class_brier),
                "positive_count": str(actual_count),
            }

        predicted_counts = {
            class_name: predicted_labels.count(class_index)
            for class_index, class_name in enumerate(_DIRECTIONAL_BARRIER_ORDER)
        }
        macro_recall = (
            sum(per_class_recalls) / len(per_class_recalls)
            if per_class_recalls else 0.0
        )
        long_risk_audit = (
            self._summarise_lower_first_long_risk_buckets(
                split.test,
                tuple(
                    row[class_indices["LOWER_FIRST"]]
                    for row in test_probability_rows
                ),
            )
            if calibrated
            else {
                "status": "skipped_uncalibrated_research_only",
                "bucket_method": "fixed 20 percentage-point probability intervals",
                "buckets": [],
            }
        )
        return {
            **base_result,
            "status": "completed" if calibrated else "uncalibrated_research_only",
            "calibrated": calibrated,
            "test_lower_first_long_risk_audit": long_risk_audit,
            "calibration_status": (
                "passed"
                if calibrated
                else (
                    "class_coverage_insufficient"
                    if not all_validation_classes_supported
                    else "reliability_threshold_not_met"
                )
            ),
            "calibration_temperature": str(temperature),
            "calibration_expected_calibration_error": str(calibration_ece),
            "calibration_expected_calibration_error_by_class": {
                class_name: str(value)
                for class_name, value in calibration_ece_by_class.items()
            },
            "calibration_fit_sample_count": len(fit_examples),
            "calibration_fit_class_counts": fit_counts,
            "calibration_audit_sample_count": len(audit_examples),
            "calibration_audit_class_counts": audit_counts,
            "test_class_counts": test_counts,
            "test_predicted_class_counts": predicted_counts,
            "test_confusion_matrix": confusion,
            "test_accuracy": str(accuracy),
            "test_macro_recall": str(macro_recall),
            "test_multiclass_brier_score": str(model_brier),
            "test_multiclass_brier_skill_score": (
                str(brier_skill) if brier_skill is not None else None
            ),
            "test_log_loss": str(log_loss),
            "test_class_metrics": per_class_metrics,
            "test_lower_first_average_precision": (
                str(per_class_average_precision["LOWER_FIRST"])
                if per_class_average_precision["LOWER_FIRST"] is not None else None
            ),
            "test_lower_first_precision": per_class_metrics["LOWER_FIRST"]["precision"],
            "test_lower_first_recall": per_class_metrics["LOWER_FIRST"]["recall"],
            "test_lower_first_probability_mean": str(
                sum(row[class_indices["LOWER_FIRST"]] for row in test_probability_rows)
                / test_sample_count
            ),
        }

    def evaluate_directional_barrier_walk_forward_research(
        self,
        examples: Sequence[LabelledTrainingExample],
        *,
        time_fold_count: int = 3,
        instrument_group_count: int = 3,
        initial_training_fraction: float = 0.45,
        validation_fraction: float = 0.15,
        test_fraction: float = 0.10,
        minimum_training_instruments: int = 5,
        maximum_training_examples_per_fold: int = 4000,
        compare_terminal_direction_baseline: bool = False,
        surge_label_configuration_fingerprint: str = (
            _DEFAULT_SURGE_LABEL_CONFIGURATION_FINGERPRINT
        ),
        included_feature_families: Sequence[str] | None = (),
    ) -> dict[str, object]:
        """Evaluate the barrier head across future windows and unseen assets.

        Each asset group is held out in each non-overlapping test window. Only
        calibrated folds contribute to aggregate metrics; all fold outcomes and
        abstentions remain visible in the returned report. Only training rows
        may be uniformly thinned, separately per instrument; validation and test
        distributions are never sampled or class-balanced.
        """
        if maximum_training_examples_per_fold < self.config.minimum_training_samples:
            raise ValueError(
                "Walk-forward training cap cannot be below the model training minimum."
            )
        try:
            splits = TemporalDatasetSplitter().split_directional_barrier_walk_forward_folds(
                examples,
                time_fold_count=time_fold_count,
                instrument_group_count=instrument_group_count,
                initial_training_fraction=initial_training_fraction,
                validation_fraction=validation_fraction,
                test_fraction=test_fraction,
                minimum_training_instruments=minimum_training_instruments,
            )
        except InvalidTrainingDataError as exc:
            return {
                "experiment": "directional_barrier_walk_forward_research",
                "status": "insufficient_walk_forward_data",
                "calibrated": False,
                "error_type": type(exc).__name__,
                "error": str(exc),
                "time_fold_count": time_fold_count,
                "instrument_group_count": instrument_group_count,
                "compare_terminal_direction_baseline": (
                    compare_terminal_direction_baseline
                ),
                "fold_count": 0,
                "calibrated_fold_count": 0,
                "fold_results": [],
            }

        def cap_training_examples(
            training: Sequence[LabelledTrainingExample],
        ) -> tuple[LabelledTrainingExample, ...]:
            if len(training) <= maximum_training_examples_per_fold:
                return tuple(training)
            grouped: dict[str, list[LabelledTrainingExample]] = {}
            for example in training:
                key = _instrument_provenance_key(example.features.instrument)
                grouped.setdefault(key, []).append(example)
            ordered = {
                key: sorted(items, key=lambda item: item.features.as_of)
                for key, items in sorted(grouped.items())
            }
            if len(ordered) > maximum_training_examples_per_fold:
                raise InvalidTrainingDataError(
                    "Walk-forward training cap is smaller than the training instrument count."
                )
            base_quota, remainder = divmod(
                maximum_training_examples_per_fold,
                len(ordered),
            )
            sampled: list[LabelledTrainingExample] = []
            for group_index, items in enumerate(ordered.values()):
                quota = min(
                    len(items),
                    base_quota + int(group_index < remainder),
                )
                if quota >= len(items):
                    chosen = items
                elif quota == 1:
                    chosen = [items[-1]]
                else:
                    indices = {
                        round(index * (len(items) - 1) / (quota - 1))
                        for index in range(quota)
                    }
                    chosen = [items[index] for index in sorted(indices)]
                sampled.extend(chosen)
            sampled.sort(
                key=lambda item: (
                    item.features.as_of,
                    _instrument_provenance_key(item.features.instrument),
                )
            )
            return tuple(sampled)
        fold_results: list[dict[str, object]] = []
        for fold_index, original_split in enumerate(splits):
            sampled_training = cap_training_examples(original_split.training)
            split = replace(original_split, training=sampled_training)
            first_test_time = min(
                example.features.as_of for example in split.test
            )
            last_test_time = max(
                example.features.as_of for example in split.test
            )
            fold_metadata: dict[str, object] = {
                "training_sample_count_before_cap": len(original_split.training),
                "fold_index": fold_index + 1,
                "time_fold_index": (fold_index // instrument_group_count) + 1,
                "instrument_group_index": (fold_index % instrument_group_count) + 1,
                "held_out_instruments": list(split.held_out_instruments),
                "training_instrument_count": len({
                    _instrument_provenance_key(example.features.instrument)
                    for example in split.training
                }),
                "validation_instrument_count": len({
                    _instrument_provenance_key(example.features.instrument)
                    for example in split.validation
                }),
                "training_sample_count": len(split.training),
                "validation_sample_count": len(split.validation),
                "test_sample_count": len(split.test),
                "purged_training_count": split.purged_training_count,
                "purged_validation_count": split.purged_validation_count,
                "validation_start": split.validation_start.isoformat(),
                "test_start": split.test_start.isoformat(),
                "test_first_feature_time": first_test_time.isoformat(),
                "test_last_feature_time": last_test_time.isoformat(),
            }
            try:
                result = self.train_directional_barrier_research(
                    split,
                    included_feature_families=included_feature_families,
                )
            except Exception as exc:
                fold_results.append({
                    **fold_metadata,
                    "status": "failed",
                    "calibrated": False,
                    "error_type": type(exc).__name__,
                })
            else:
                fold_result: dict[str, object] = {**fold_metadata, **result}
                if compare_terminal_direction_baseline:
                    if result.get("calibrated") is True and result.get("status") == "completed":
                        try:
                            terminal_baseline = (
                                self._evaluate_terminal_direction_lower_first_baseline(
                                    split,
                                    barrier_result=result,
                                    fold_index=fold_index + 1,
                                    surge_label_configuration_fingerprint=(
                                        surge_label_configuration_fingerprint
                                    ),
                                    included_feature_families=(
                                        included_feature_families
                                    ),
                                )
                            )
                        except Exception as exc:
                            terminal_baseline = {
                                "status": "failed",
                                "calibrated": False,
                                "error_type": type(exc).__name__,
                            }
                    else:
                        terminal_baseline = {
                            "status": "skipped_barrier_fold_uncalibrated",
                            "calibrated": False,
                        }
                    fold_result["terminal_direction_baseline"] = terminal_baseline
                fold_results.append(fold_result)

        calibrated_folds = tuple(
            result for result in fold_results
            if result.get("calibrated") is True
            and result.get("status") == "completed"
        )

        def mean_numeric_metric(key: str) -> str | None:
            values: list[float] = []
            for result in calibrated_folds:
                raw = result.get(key)
                if raw is None:
                    continue
                try:
                    value = float(str(raw))
                except ValueError:
                    continue
                if math.isfinite(value):
                    values.append(value)
            return str(sum(values) / len(values)) if values else None

        class_names = _DIRECTIONAL_BARRIER_ORDER
        pooled_confusion = [
            [0 for _ in class_names] for _ in class_names
        ]
        pooled_class_counts = {name: 0 for name in class_names}
        for result in calibrated_folds:
            raw_matrix = result.get("test_confusion_matrix")
            raw_counts = result.get("test_class_counts")
            if (
                isinstance(raw_matrix, list)
                and len(raw_matrix) == len(class_names)
                and isinstance(raw_counts, dict)
            ):
                for actual_index, row in enumerate(raw_matrix):
                    if isinstance(row, list) and len(row) == len(class_names):
                        for predicted_index, value in enumerate(row):
                            if isinstance(value, int) and not isinstance(value, bool):
                                pooled_confusion[actual_index][predicted_index] += value
                for class_name in class_names:
                    raw_count = raw_counts.get(class_name)
                    if isinstance(raw_count, int) and not isinstance(raw_count, bool):
                        pooled_class_counts[class_name] += raw_count

        class_metric_keys = ("precision", "recall", "average_precision", "brier_score")
        mean_class_metrics: dict[str, dict[str, str | None]] = {}
        for class_name in class_names:
            mean_class_metrics[class_name] = {}
            for metric_key in class_metric_keys:
                values: list[float] = []
                for result in calibrated_folds:
                    raw_classes = result.get("test_class_metrics")
                    raw_class = (
                        raw_classes.get(class_name)
                        if isinstance(raw_classes, dict) else None
                    )
                    raw_value = (
                        raw_class.get(metric_key)
                        if isinstance(raw_class, dict) else None
                    )
                    if raw_value is not None:
                        try:
                            value = float(str(raw_value))
                        except ValueError:
                            continue
                        if math.isfinite(value):
                            values.append(value)
                mean_class_metrics[class_name][metric_key] = (
                    str(sum(values) / len(values)) if values else None
                )

        def integer_metric(result: Mapping[str, object], key: str) -> int:
            raw = result.get(key)
            return raw if isinstance(raw, int) and not isinstance(raw, bool) else 0

        terminal_comparator_folds: list[Mapping[str, object]] = []
        paired_fold_records: list[tuple[int, int, float | None, float | None]] = []

        def finite_numeric_metric(
            result: Mapping[str, object],
            key: str,
        ) -> float | None:
            raw = result.get(key)
            if raw is None:
                return None
            try:
                value = float(str(raw))
            except ValueError:
                return None
            return value if math.isfinite(value) else None

        if compare_terminal_direction_baseline:
            for fold in calibrated_folds:
                raw_baseline = fold.get("terminal_direction_baseline")
                if (
                    isinstance(raw_baseline, dict)
                    and raw_baseline.get("status") == "completed"
                    and raw_baseline.get("calibrated") is True
                ):
                    terminal_comparator_folds.append(raw_baseline)
                    paired_fold_records.append((
                        integer_metric(fold, "time_fold_index"),
                        integer_metric(fold, "instrument_group_index"),
                        finite_numeric_metric(
                            raw_baseline,
                            "barrier_minus_terminal_direction_average_precision",
                        ),
                        finite_numeric_metric(
                            raw_baseline,
                            "barrier_minus_terminal_direction_brier_score",
                        ),
                    ))

        def summarise_fold_delta(
            values: Sequence[float],
            *,
            higher_is_better: bool,
        ) -> dict[str, object]:
            ordered_values = sorted(values)
            if not ordered_values:
                median: float | None = None
                mean: float | None = None
                minimum: float | None = None
                maximum: float | None = None
            else:
                count = len(ordered_values)
                median = (
                    ordered_values[count // 2]
                    if count % 2
                    else (
                        ordered_values[(count // 2) - 1]
                        + ordered_values[count // 2]
                    ) / 2.0
                )
                mean = sum(ordered_values) / count
                minimum = ordered_values[0]
                maximum = ordered_values[-1]
            better_count = sum(
                value > 0 if higher_is_better else value < 0
                for value in ordered_values
            )
            worse_count = sum(
                value < 0 if higher_is_better else value > 0
                for value in ordered_values
            )
            return {
                "fold_count": len(ordered_values),
                "mean_delta": str(mean) if mean is not None else None,
                "median_delta": str(median) if median is not None else None,
                "minimum_delta": str(minimum) if minimum is not None else None,
                "maximum_delta": str(maximum) if maximum is not None else None,
                "barrier_better_fold_count": better_count,
                "terminal_direction_better_fold_count": worse_count,
                "tie_fold_count": len(ordered_values) - better_count - worse_count,
                "direction": (
                    "positive_favours_barrier"
                    if higher_is_better else "negative_favours_barrier"
                ),
            }

        def grouped_fold_delta_summary(
            *,
            group_index: int,
        ) -> list[dict[str, object]]:
            grouped: dict[int, list[tuple[float | None, float | None]]] = {}
            for time_index, asset_index, ap_delta, brier_delta in paired_fold_records:
                key = time_index if group_index == 0 else asset_index
                grouped.setdefault(key, []).append((ap_delta, brier_delta))
            output: list[dict[str, object]] = []
            for key, values in sorted(grouped.items()):
                ap_values = tuple(
                    value[0] for value in values if value[0] is not None
                )
                brier_values = tuple(
                    value[1] for value in values if value[1] is not None
                )
                output.append({
                    ("time_fold_index" if group_index == 0 else "instrument_group_index"): key,
                    "paired_fold_count": len(values),
                    "average_precision_delta": summarise_fold_delta(
                        ap_values,
                        higher_is_better=True,
                    ),
                    "brier_score_delta": summarise_fold_delta(
                        brier_values,
                        higher_is_better=False,
                    ),
                })
            return output

        paired_ap_deltas = tuple(
            item[2] for item in paired_fold_records if item[2] is not None
        )
        paired_brier_deltas = tuple(
            item[3] for item in paired_fold_records if item[3] is not None
        )
        paired_comparison_consistency: dict[str, object] = {
            "method": (
                "descriptive fold consistency only; these crossed expanding-window "
                "folds share training history and repeat asset groups across time; "
                "no independent-sample confidence interval or significance test"
            ),
            "paired_fold_count": len(paired_fold_records),
            "average_precision_delta": summarise_fold_delta(
                paired_ap_deltas,
                higher_is_better=True,
            ),
            "brier_score_delta": summarise_fold_delta(
                paired_brier_deltas,
                higher_is_better=False,
            ),
            "by_time_window": grouped_fold_delta_summary(group_index=0),
            "by_instrument_group": grouped_fold_delta_summary(group_index=1),
        }

        pooled_long_risk_audit = self._aggregate_lower_first_long_risk_buckets(
            tuple(
                result.get("test_lower_first_long_risk_audit")
                for result in calibrated_folds
            )
        )

        def grouped_long_risk_audits(
            group_key: str,
        ) -> list[dict[str, object]]:
            grouped_folds: dict[int, list[dict[str, object]]] = {}
            for result in fold_results:
                raw_index = result.get(group_key)
                if isinstance(raw_index, int) and not isinstance(raw_index, bool):
                    grouped_folds.setdefault(raw_index, []).append(result)
            output: list[dict[str, object]] = []
            for group_index, members in sorted(grouped_folds.items()):
                risk_audit = self._aggregate_lower_first_long_risk_buckets(
                    tuple(
                        member.get("test_lower_first_long_risk_audit")
                        for member in members
                    )
                )
                output.append({
                    group_key: group_index,
                    "fold_count": len(members),
                    "risk_audit": risk_audit,
                    "high_vs_low_band": (
                        self._summarise_lower_first_long_risk_band_extremes(
                            risk_audit
                        )
                    ),
                    "band_monotonicity": (
                        self._summarise_lower_first_long_risk_band_monotonicity(
                            risk_audit
                        )
                    ),
                })
            return output

        risk_band_extremes = self._summarise_lower_first_long_risk_band_extremes(
            pooled_long_risk_audit
        )
        risk_band_monotonicity = (
            self._summarise_lower_first_long_risk_band_monotonicity(
                pooled_long_risk_audit
            )
        )
        risk_audit_by_time_window = grouped_long_risk_audits("time_fold_index")
        risk_audit_by_instrument_group = grouped_long_risk_audits(
            "instrument_group_index"
        )

        def mean_comparator_metric(key: str) -> str | None:
            values: list[float] = []
            for result in terminal_comparator_folds:
                raw = result.get(key)
                if raw is None:
                    continue
                try:
                    value = float(str(raw))
                except ValueError:
                    continue
                if math.isfinite(value):
                    values.append(value)
            return str(sum(values) / len(values)) if values else None

        fold_count = len(fold_results)
        calibrated_fold_count = len(calibrated_folds)
        if calibrated_fold_count == fold_count:
            status = "completed"
        elif calibrated_fold_count:
            status = "partially_calibrated_research_only"
        else:
            status = "uncalibrated_research_only"
        return {
            "experiment": "directional_barrier_walk_forward_research",
            "status": status,
            "calibrated": calibrated_fold_count == fold_count,
            "time_fold_count": time_fold_count,
            "instrument_group_count": instrument_group_count,
            "compare_terminal_direction_baseline": compare_terminal_direction_baseline,
            "terminal_direction_comparator_fold_count": len(terminal_comparator_folds),
            "paired_comparison_consistency": paired_comparison_consistency,
            "fold_count": fold_count,
            "calibrated_fold_count": calibrated_fold_count,
            "uncalibrated_or_failed_fold_count": fold_count - calibrated_fold_count,
            "aggregation_method": (
                "unweighted_mean_across_calibrated_folds; pooled_confusion_matrix"
            ),
            "fold_results": fold_results,
            "aggregate_calibrated_fold_metrics": {
                "test_sample_count": sum(
                    integer_metric(result, "test_sample_count")
                    for result in calibrated_folds
                ),
                "test_class_counts": pooled_class_counts,
                "test_confusion_matrix": pooled_confusion,
                "mean_test_accuracy": mean_numeric_metric("test_accuracy"),
                "mean_test_macro_recall": mean_numeric_metric("test_macro_recall"),
                "mean_test_multiclass_brier_score": mean_numeric_metric(
                    "test_multiclass_brier_score"
                ),
                "mean_test_multiclass_brier_skill_score": mean_numeric_metric(
                    "test_multiclass_brier_skill_score"
                ),
                "mean_test_log_loss": mean_numeric_metric("test_log_loss"),
                "mean_test_lower_first_average_precision": (
                    mean_class_metrics["LOWER_FIRST"]["average_precision"]
                ),
                "mean_test_class_metrics": mean_class_metrics,
                "test_lower_first_long_risk_audit": pooled_long_risk_audit,
                "test_lower_first_long_risk_band_extremes": risk_band_extremes,
                "test_lower_first_long_risk_band_monotonicity": (
                    risk_band_monotonicity
                ),
                "test_lower_first_long_risk_audit_by_time_window": (
                    risk_audit_by_time_window
                ),
                "test_lower_first_long_risk_audit_by_instrument_group": (
                    risk_audit_by_instrument_group
                ),
                "mean_terminal_direction_probability_down_average_precision": (
                    mean_comparator_metric("test_average_precision")
                ),
                "mean_terminal_direction_probability_down_brier_score": (
                    mean_comparator_metric("test_brier_score")
                ),
                "mean_terminal_direction_probability_down_brier_skill_score": (
                    mean_comparator_metric("test_brier_skill_score")
                ),
                "mean_terminal_direction_probability_down_log_loss": (
                    mean_comparator_metric("test_log_loss")
                ),
                "mean_barrier_minus_terminal_direction_average_precision": (
                    mean_comparator_metric(
                        "barrier_minus_terminal_direction_average_precision"
                    )
                ),
                "mean_barrier_minus_terminal_direction_brier_score": (
                    mean_comparator_metric(
                        "barrier_minus_terminal_direction_brier_score"
                    )
                ),
            },
        }

    def _evaluate_terminal_direction_lower_first_baseline(
        self,
        split: WalkForwardSplit,
        *,
        barrier_result: Mapping[str, object],
        fold_index: int,
        surge_label_configuration_fingerprint: str,
        included_feature_families: Sequence[str] | None,
    ) -> dict[str, object]:
        """Score calibrated terminal P(down) against the same LOWER_FIRST target."""
        candidate = self.train_candidate(
            split,
            model_id=f"research-terminal-direction-fold-{fold_index}",
            model_version="walk-forward-baseline-v1",
            surge_label_configuration_fingerprint=(
                surge_label_configuration_fingerprint
            ),
            included_feature_families=included_feature_families,
        )
        calibration_ece = (
            candidate.artifact.calibration_direction_expected_calibration_error
        )
        native_directional_brier = candidate.test_metrics.directional_brier_score
        if not candidate.model.direction_calibrated:
            return {
                "status": "uncalibrated_terminal_direction_baseline",
                "calibrated": False,
                "native_directional_brier_score": str(native_directional_brier),
                "direction_calibration_ece": (
                    str(calibration_ece) if calibration_ece is not None else None
                ),
                "calibration_up_count": (
                    candidate.artifact.calibration_direction_up_count
                ),
                "calibration_down_count": (
                    candidate.artifact.calibration_direction_down_count
                ),
                "calibration_neutral_count": (
                    candidate.artifact.calibration_direction_neutral_count
                ),
            }

        test_labels: list[int] = []
        down_probabilities: list[float] = []
        for example in split.test:
            barrier = example.directional_barrier_outcome
            if barrier is None:
                raise ModelTrainingError(
                    "Terminal-direction baseline test row has no barrier outcome."
                )
            forecast = candidate.model.predict(
                example.features,
                barrier.horizon,
            )
            test_labels.append(int(barrier.barrier_class == "LOWER_FIRST"))
            down_probabilities.append(float(forecast.probability_down))


        sample_count = len(test_labels)
        positive_count = sum(test_labels)
        training_barrier_labels = tuple(
            int(
                example.directional_barrier_outcome is not None
                and example.directional_barrier_outcome.barrier_class == "LOWER_FIRST"
            )
            for example in split.training
        )
        training_prior = (
            sum(training_barrier_labels) / len(training_barrier_labels)
            if training_barrier_labels else 0.0
        )
        brier = sum(
            (probability - float(label)) ** 2
            for probability, label in zip(
                down_probabilities,
                test_labels,
                strict=True,
            )
        ) / sample_count
        reference_brier = sum(
            (training_prior - float(label)) ** 2 for label in test_labels
        ) / sample_count
        brier_skill = (
            1.0 - brier / reference_brier
            if reference_brier > 1e-15 else None
        )
        log_loss = -sum(
            math.log(max(1e-12, min(1.0 - 1e-12, probability)))
            if label else
            math.log(max(1e-12, min(1.0 - 1e-12, 1.0 - probability)))
            for probability, label in zip(
                down_probabilities,
                test_labels,
                strict=True,
            )
        ) / sample_count
        baseline_average_precision_value = _average_precision(
            tuple(Decimal(str(value)) for value in down_probabilities),
            tuple(bool(label) for label in test_labels),
        )
        baseline_average_precision = (
            float(baseline_average_precision_value)
            if baseline_average_precision_value is not None else None
        )
        baseline_mean_probability = sum(down_probabilities) / sample_count

        barrier_class_metrics = barrier_result.get("test_class_metrics")
        lower_first_metrics = (
            barrier_class_metrics.get("LOWER_FIRST")
            if isinstance(barrier_class_metrics, dict) else None
        )
        barrier_average_precision_raw = barrier_result.get(
            "test_lower_first_average_precision"
        )
        barrier_brier_raw = (
            lower_first_metrics.get("brier_score")
            if isinstance(lower_first_metrics, dict) else None
        )
        barrier_average_precision = (
            float(str(barrier_average_precision_raw))
            if barrier_average_precision_raw is not None else None
        )
        barrier_brier = (
            float(str(barrier_brier_raw))
            if barrier_brier_raw is not None else None
        )
        return {
            "status": "completed",
            "calibrated": True,
            "comparison_target": "LOWER_FIRST",
            "probability_source": "calibrated_terminal_direction_probability_down",
            "feature_count": len(candidate.artifact.feature_names),
            "included_feature_families": (
                list(included_feature_families)
                if included_feature_families is not None else None
            ),
            "test_sample_count": sample_count,
            "test_lower_first_positive_count": positive_count,
            "test_lower_first_prevalence": str(
                Decimal(positive_count) / Decimal(sample_count)
            ),
            "test_mean_probability_down": str(baseline_mean_probability),
            "test_average_precision": (
                str(baseline_average_precision)
                if baseline_average_precision is not None else None
            ),
            "test_brier_score": str(brier),
            "test_brier_skill_score": (
                str(brier_skill) if brier_skill is not None else None
            ),
            "test_log_loss": str(log_loss),
            "native_directional_brier_score": str(native_directional_brier),
            "direction_calibration_ece": (
                str(calibration_ece) if calibration_ece is not None else None
            ),
            "calibration_up_count": candidate.artifact.calibration_direction_up_count,
            "calibration_down_count": candidate.artifact.calibration_direction_down_count,
            "calibration_neutral_count": (
                candidate.artifact.calibration_direction_neutral_count
            ),
            "barrier_minus_terminal_direction_average_precision": (
                str(barrier_average_precision - baseline_average_precision)
                if barrier_average_precision is not None
                and baseline_average_precision is not None else None
            ),
            "barrier_minus_terminal_direction_brier_score": (
                str(barrier_brier - brier)
                if barrier_brier is not None else None
            ),
        }

    def _summarise_lower_first_long_risk_buckets(
        self,
        examples: Sequence[LabelledTrainingExample],
        lower_first_probabilities: Sequence[float],
    ) -> dict[str, object]:
        """Stratify held-out LONG protective-path outcomes by calibrated downside risk.

        Fixed probability bins are descriptive only; they do not choose a trade
        threshold. After-cost returns are reported only where a point-in-time
        spread observation exists. Rows without a simulated LONG protective
        return remain in target/prevalence counts but not strategy-return means.
        """
        if len(examples) != len(lower_first_probabilities):
            raise ModelTrainingError(
                "LONG risk audit probabilities do not match the test examples."
            )

        bins: tuple[tuple[Decimal, Decimal, str], ...] = (
            (Decimal("0.0"), Decimal("0.2"), "[0.0, 0.2)"),
            (Decimal("0.2"), Decimal("0.4"), "[0.2, 0.4)"),
            (Decimal("0.4"), Decimal("0.6"), "[0.4, 0.6)"),
            (Decimal("0.6"), Decimal("0.8"), "[0.6, 0.8)"),
            (Decimal("0.8"), _ONE, "[0.8, 1.0]"),
        )
        fixed_round_trip_cost = (
            self.config.paper_fee_rate * Decimal("2")
            + self.config.paper_slippage_basis_points / Decimal("10000") * Decimal("2")
        )
        bucket_rows: list[dict[str, object]] = []

        for bin_index, (lower, upper, label) in enumerate(bins):
            selected: list[tuple[LabelledTrainingExample, Decimal]] = []
            for example, raw_probability in zip(
                examples,
                lower_first_probabilities,
                strict=True,
            ):
                probability = Decimal(str(raw_probability))
                _probability(probability, "held-out LOWER_FIRST probability")
                in_bin = (
                    lower <= probability <= upper
                    if bin_index == len(bins) - 1
                    else lower <= probability < upper
                )
                if in_bin:
                    selected.append((example, probability))

            sample_count = len(selected)
            if not selected:
                bucket_rows.append({
                    "probability_bin": label,
                    "sample_count": 0,
                    "mean_predicted_lower_first_probability": None,
                    "observed_lower_first_count": 0,
                    "observed_lower_first_prevalence": None,
                    "strategy_outcome_count": 0,
                    "strategy_gross_mean_return": None,
                    "strategy_gross_positive_rate": None,
                    "mean_maximum_adverse_return": None,
                    "mean_maximum_favourable_return": None,
                    "strategy_exit_reason_counts": {},
                    "selected_signals_with_spread": 0,
                    "spread_coverage": "0",
                    "estimated_net_strategy_mean_return": None,
                    "estimated_net_strategy_positive_rate": None,
                })
                continue

            probabilities = [probability for _, probability in selected]
            lower_first_count = sum(
                example.directional_barrier_outcome is not None
                and example.directional_barrier_outcome.barrier_class == "LOWER_FIRST"
                for example, _ in selected
            )
            strategy_returns = [
                example.outcome.strategy_realised_return
                for example, _ in selected
                if example.outcome.strategy_realised_return is not None
            ]
            strategy_return_count = len(strategy_returns)
            gross_return_sum = sum(strategy_returns, start=_ZERO)
            gross_positive_count = sum(value > _ZERO for value in strategy_returns)
            spread_returns: list[Decimal] = []
            exit_reason_counts: dict[str, int] = {}
            for example, _ in selected:
                if example.outcome.strategy_realised_return is None:
                    continue
                reason = example.outcome.strategy_exit_reason
                exit_reason_counts[reason] = exit_reason_counts.get(reason, 0) + 1
                spread_percent = example.features.spread_percent
                if spread_percent is None:
                    spread_percent = example.features.additional_features.get(
                        "execution.spread_percent"
                    )
                if spread_percent is None:
                    spread_percent = example.features.additional_features.get(
                        "spot_flow.spread_percent"
                    )
                if (
                    spread_percent is None
                    or not spread_percent.is_finite()
                    or spread_percent < _ZERO
                ):
                    continue
                spread_cost = spread_percent / Decimal("100")
                spread_returns.append(
                    example.outcome.strategy_realised_return
                    - fixed_round_trip_cost
                    - spread_cost
                )

            adverse_values = [
                example.outcome.maximum_adverse_return
                for example, _ in selected
            ]
            favourable_values = [
                example.outcome.maximum_favourable_return
                for example, _ in selected
            ]
            spread_count = len(spread_returns)
            bucket_rows.append({
                "probability_bin": label,
                "sample_count": sample_count,
                "mean_predicted_lower_first_probability": str(
                    sum(probabilities, start=_ZERO) / Decimal(sample_count)
                ),
                "observed_lower_first_count": lower_first_count,
                "observed_lower_first_prevalence": str(
                    Decimal(lower_first_count) / Decimal(sample_count)
                ),
                "strategy_outcome_count": strategy_return_count,
                "strategy_gross_mean_return": (
                    str(gross_return_sum / Decimal(strategy_return_count))
                    if strategy_return_count else None
                ),
                "strategy_gross_positive_count": gross_positive_count,
                "strategy_gross_positive_rate": (
                    str(Decimal(gross_positive_count) / Decimal(strategy_return_count))
                    if strategy_return_count else None
                ),
                "mean_maximum_adverse_return": (
                    str(sum(adverse_values, start=_ZERO) / Decimal(sample_count))
                ),
                "mean_maximum_favourable_return": (
                    str(sum(favourable_values, start=_ZERO) / Decimal(sample_count))
                ),
                "strategy_exit_reason_counts": exit_reason_counts,
                "selected_signals_with_spread": spread_count,
                "spread_coverage": (
                    str(Decimal(spread_count) / Decimal(strategy_return_count))
                    if strategy_return_count else "0"
                ),
                "estimated_net_strategy_mean_return": (
                    str(sum(spread_returns, start=_ZERO) / Decimal(spread_count))
                    if spread_count else None
                ),
                "estimated_net_strategy_positive_count": sum(
                    value > _ZERO for value in spread_returns
                ),
                "estimated_net_strategy_positive_rate": (
                    str(
                        Decimal(sum(value > _ZERO for value in spread_returns))
                        / Decimal(spread_count)
                    )
                    if spread_count else None
                ),
            })

        return {
            "status": "completed",
            "bucket_method": (
                "fixed 20 percentage-point LOWER_FIRST probability intervals; "
                "descriptive only and not a trade threshold"
            ),
            "sample_count": len(examples),
            "strategy_outcome_count": sum(
                example.outcome.strategy_realised_return is not None
                for example in examples
            ),
            "buckets": bucket_rows,
            "interpretation_note": (
                "LONG protective-path returns are taken from the existing historical "
                "stop/trailing/horizon simulation. After-cost means include only rows "
                "with point-in-time spread; missing spreads are not imputed."
            ),
        }

    def _summarise_lower_first_long_risk_band_monotonicity(
        self,
        risk_audit: Mapping[str, object],
    ) -> dict[str, object]:
        """Describe ordered risk-band consistency without inferential claims."""
        raw_buckets = risk_audit.get("buckets")
        if not isinstance(raw_buckets, list):
            raw_buckets = []
        labels = (
            "[0.0, 0.2)",
            "[0.2, 0.4)",
            "[0.4, 0.6)",
            "[0.6, 0.8)",
            "[0.8, 1.0]",
        )
        by_label = {
            bucket.get("probability_bin"): bucket
            for bucket in raw_buckets
            if isinstance(bucket, dict)
        }

        def finite_decimal(value: object) -> Decimal | None:
            if value is None:
                return None
            try:
                parsed = Decimal(str(value))
            except (InvalidOperation, ValueError):
                return None
            return parsed if parsed.is_finite() else None

        metrics: tuple[tuple[str, str, str], ...] = (
            (
                "observed_lower_first_prevalence",
                "non_decreasing",
                "higher risk bands should have at least as high observed downside-first prevalence",
            ),
            (
                "strategy_gross_mean_return",
                "non_increasing",
                "higher risk bands should have no higher LONG gross protective-path return",
            ),
            (
                "estimated_net_strategy_mean_return",
                "non_increasing",
                (
                    "higher risk bands should have no higher LONG after-cost return "
                    "where spread is observed"
                ),
            ),
        )
        metric_results: dict[str, dict[str, object]] = {}
        for metric_name, expected_direction, interpretation in metrics:
            points: list[tuple[int, str, int, Decimal]] = []
            for band_index, label in enumerate(labels):
                bucket = by_label.get(label)
                if not isinstance(bucket, dict):
                    continue
                raw_support = bucket.get("sample_count")
                support = (
                    raw_support
                    if isinstance(raw_support, int)
                    and not isinstance(raw_support, bool)
                    and raw_support > 0
                    else 0
                )
                value = finite_decimal(bucket.get(metric_name))
                if support and value is not None:
                    points.append((band_index, label, support, value))

            all_available_pairs = [
                (points[index], points[index + 1])
                for index in range(len(points) - 1)
            ]
            consecutive_pairs = [
                (left, right)
                for left, right in all_available_pairs
                if right[0] - left[0] == 1
            ]

            def agrees(
                left: tuple[int, str, int, Decimal],
                right: tuple[int, str, int, Decimal],
                *,
                direction: str = expected_direction,
            ) -> bool:
                return (
                    right[3] >= left[3]
                    if direction == "non_decreasing"
                    else right[3] <= left[3]
                )

            agreeing_count = sum(
                agrees(left, right) for left, right in all_available_pairs
            )
            consecutive_agreeing_count = sum(
                agrees(left, right) for left, right in consecutive_pairs
            )
            strict_count = 0
            for left, right in consecutive_pairs:
                strict_count += (
                    right[3] > left[3]
                    if expected_direction == "non_decreasing"
                    else right[3] < left[3]
                )

            metric_results[metric_name] = {
                "status": "completed" if len(points) >= 3 else "insufficient_band_support",
                "expected_direction": expected_direction,
                "available_band_count": len(points),
                "available_bands": [
                    {
                        "probability_bin": label,
                        "sample_count": support,
                        "value": str(value),
                    }
                    for _, label, support, value in points
                ],
                "ordered_available_pair_count": len(all_available_pairs),
                "ordered_available_pair_agreement_count": agreeing_count,
                "ordered_available_pair_agreement_rate": (
                    str(Decimal(agreeing_count) / Decimal(len(all_available_pairs)))
                    if all_available_pairs else None
                ),
                "consecutive_band_pair_count": len(consecutive_pairs),
                "consecutive_band_agreement_count": consecutive_agreeing_count,
                "consecutive_band_agreement_rate": (
                    str(
                        Decimal(consecutive_agreeing_count)
                        / Decimal(len(consecutive_pairs))
                    )
                    if consecutive_pairs else None
                ),
                "strictly_ordered_consecutive_pair_count": strict_count,
                "interpretation_note": interpretation,
            }

        complete_metric_count = sum(
            result["status"] == "completed"
            for result in metric_results.values()
        )
        return {
            "status": (
                "completed"
                if complete_metric_count == len(metrics)
                else (
                    "partially_available"
                    if complete_metric_count
                    else "insufficient_band_support"
                )
            ),
            "aggregation_method": (
                "ordered comparisons over available fixed probability bands; "
                "no interpolation, threshold selection or inferential statistics"
            ),
            "metrics": metric_results,
            "interpretation_note": (
                "Descriptive monotonicity diagnostics across the five pre-defined "
                "P(LOWER_FIRST) bands. Pair counts and actual band supports are shown. "
                "Missing bands are not filled; marginal subgroup views reuse the same "
                "crossed held-out observations and are not independent samples."
            ),
        }

    def _summarise_lower_first_long_risk_band_extremes(
        self,
        risk_audit: Mapping[str, object],
    ) -> dict[str, object]:
        """Compare the pre-defined lowest/highest risk bands descriptively."""
        raw_buckets = risk_audit.get("buckets")
        if not isinstance(raw_buckets, list):
            raw_buckets = []
        buckets_by_label = {
            bucket.get("probability_bin"): bucket
            for bucket in raw_buckets
            if isinstance(bucket, dict)
        }
        low = buckets_by_label.get("[0.0, 0.2)")
        high = buckets_by_label.get("[0.8, 1.0]")

        def decimal_metric(
            bucket: object,
            key: str,
        ) -> Decimal | None:
            if not isinstance(bucket, dict):
                return None
            raw_value = bucket.get(key)
            if raw_value is None:
                return None
            try:
                value = Decimal(str(raw_value))
            except (InvalidOperation, ValueError):
                return None
            return value if value.is_finite() else None

        def difference(key: str) -> str | None:
            low_value = decimal_metric(low, key)
            high_value = decimal_metric(high, key)
            if low_value is None or high_value is None:
                return None
            return str(high_value - low_value)

        observed_delta = difference("observed_lower_first_prevalence")
        gross_delta = difference("strategy_gross_mean_return")
        net_delta = difference("estimated_net_strategy_mean_return")
        low_support = (
            low.get("sample_count", 0) if isinstance(low, dict) else 0
        )
        high_support = (
            high.get("sample_count", 0) if isinstance(high, dict) else 0
        )
        has_both_extreme_bands = low_support > 0 and high_support > 0
        if not has_both_extreme_bands:
            status = "insufficient_extreme_band_support"
        elif any(
            value is None for value in (observed_delta, gross_delta, net_delta)
        ):
            status = "partially_available"
        else:
            status = "completed"
        return {
            "status": status,
            "comparison": "fixed_highest_probability_band_minus_lowest_probability_band",
            "low_probability_band": "[0.0, 0.2)",
            "high_probability_band": "[0.8, 1.0]",
            "low_band_test_sample_count": low_support,
            "high_band_test_sample_count": high_support,
            "high_minus_low_observed_lower_first_prevalence": observed_delta,
            "high_band_observed_lower_first_prevalence_higher": (
                Decimal(observed_delta) > _ZERO
                if observed_delta is not None else None
            ),
            "high_minus_low_strategy_gross_mean_return": gross_delta,
            "high_band_strategy_gross_mean_return_lower": (
                Decimal(gross_delta) < _ZERO
                if gross_delta is not None else None
            ),
            "high_minus_low_estimated_net_strategy_mean_return": net_delta,
            "high_band_estimated_net_strategy_mean_return_lower": (
                Decimal(net_delta) < _ZERO
                if net_delta is not None else None
            ),
            "interpretation_note": (
                "Descriptive fixed-band contrast only; missing low/high band support "
                "or spread-covered outcomes remain unavailable. Not a threshold, "
                "significance test, confidence interval or trading rule."
            ),
        }

    def _aggregate_lower_first_long_risk_buckets(
        self,
        fold_audits: Sequence[object],
    ) -> dict[str, object]:
        """Pool calibrated held-out LONG-risk bands using their true supports.

        Probability/prevalence and excursion values use test-row support, gross
        returns use rows with simulated protective-path outcomes, and net returns
        use only rows with observed spread. Missing evidence is never imputed.
        """
        labels = (
            "[0.0, 0.2)",
            "[0.2, 0.4)",
            "[0.4, 0.6)",
            "[0.6, 0.8)",
            "[0.8, 1.0]",
        )
        valid_audits: list[Mapping[str, object]] = []
        for raw_audit in fold_audits:
            if (
                isinstance(raw_audit, dict)
                and raw_audit.get("status") == "completed"
                and isinstance(raw_audit.get("buckets"), list)
            ):
                valid_audits.append(raw_audit)

        def decimal_value(value: object) -> Decimal | None:
            if value is None:
                return None
            try:
                parsed = Decimal(str(value))
            except (InvalidOperation, ValueError):
                return None
            return parsed if parsed.is_finite() else None

        def count_value(value: object) -> int:
            if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                return value
            return 0

        pooled_buckets: list[dict[str, object]] = []
        for label in labels:
            rows: list[Mapping[str, object]] = []
            for audit in valid_audits:
                raw_buckets = audit.get("buckets")
                if not isinstance(raw_buckets, list):
                    continue
                matching = next(
                    (
                        item for item in raw_buckets
                        if isinstance(item, dict)
                        and item.get("probability_bin") == label
                    ),
                    None,
                )
                if matching is not None:
                    rows.append(matching)

            sample_count = sum(count_value(row.get("sample_count")) for row in rows)
            lower_first_count = sum(
                count_value(row.get("observed_lower_first_count")) for row in rows
            )
            strategy_count = sum(
                count_value(row.get("strategy_outcome_count")) for row in rows
            )
            spread_count = sum(
                count_value(row.get("selected_signals_with_spread")) for row in rows
            )

            predicted_probability_sum = _ZERO
            predicted_probability_support = 0
            gross_return_sum = _ZERO
            gross_positive_count = 0
            gross_support = 0
            net_return_sum = _ZERO
            net_positive_count = 0
            net_support = 0
            adverse_sum = _ZERO
            adverse_support = 0
            favourable_sum = _ZERO
            favourable_support = 0
            exit_reason_counts: dict[str, int] = {}

            for row in rows:
                row_sample_count = count_value(row.get("sample_count"))
                row_strategy_count = count_value(row.get("strategy_outcome_count"))
                row_spread_count = count_value(row.get("selected_signals_with_spread"))

                predicted_probability = decimal_value(
                    row.get("mean_predicted_lower_first_probability")
                )
                if predicted_probability is not None and row_sample_count:
                    predicted_probability_sum += predicted_probability * Decimal(
                        row_sample_count
                    )
                    predicted_probability_support += row_sample_count

                adverse = decimal_value(row.get("mean_maximum_adverse_return"))
                if adverse is not None and row_sample_count:
                    adverse_sum += adverse * Decimal(row_sample_count)
                    adverse_support += row_sample_count
                favourable = decimal_value(row.get("mean_maximum_favourable_return"))
                if favourable is not None and row_sample_count:
                    favourable_sum += favourable * Decimal(row_sample_count)
                    favourable_support += row_sample_count

                gross_mean = decimal_value(row.get("strategy_gross_mean_return"))
                if gross_mean is not None and row_strategy_count:
                    gross_return_sum += gross_mean * Decimal(row_strategy_count)
                    gross_support += row_strategy_count
                gross_positive_count += count_value(
                    row.get("strategy_gross_positive_count")
                )

                net_mean = decimal_value(row.get("estimated_net_strategy_mean_return"))
                if net_mean is not None and row_spread_count:
                    net_return_sum += net_mean * Decimal(row_spread_count)
                    net_support += row_spread_count
                net_positive_count += count_value(
                    row.get("estimated_net_strategy_positive_count")
                )

                raw_exit_counts = row.get("strategy_exit_reason_counts")
                if isinstance(raw_exit_counts, dict):
                    for reason, raw_count in raw_exit_counts.items():
                        if isinstance(reason, str):
                            exit_reason_counts[reason] = (
                                exit_reason_counts.get(reason, 0)
                                + count_value(raw_count)
                            )

            pooled_buckets.append({
                "probability_bin": label,
                "fold_count_with_bin_rows": sum(
                    count_value(row.get("sample_count")) > 0 for row in rows
                ),
                "sample_count": sample_count,
                "mean_predicted_lower_first_probability": (
                    str(
                        predicted_probability_sum
                        / Decimal(predicted_probability_support)
                    )
                    if predicted_probability_support else None
                ),
                "observed_lower_first_count": lower_first_count,
                "observed_lower_first_prevalence": (
                    str(Decimal(lower_first_count) / Decimal(sample_count))
                    if sample_count else None
                ),
                "strategy_outcome_count": strategy_count,
                "strategy_gross_mean_return": (
                    str(gross_return_sum / Decimal(gross_support))
                    if gross_support else None
                ),
                "strategy_gross_positive_count": gross_positive_count,
                "strategy_gross_positive_rate": (
                    str(Decimal(gross_positive_count) / Decimal(gross_support))
                    if gross_support else None
                ),
                "mean_maximum_adverse_return": (
                    str(adverse_sum / Decimal(adverse_support))
                    if adverse_support else None
                ),
                "mean_maximum_favourable_return": (
                    str(favourable_sum / Decimal(favourable_support))
                    if favourable_support else None
                ),
                "strategy_exit_reason_counts": exit_reason_counts,
                "selected_signals_with_spread": spread_count,
                "spread_coverage": (
                    str(Decimal(spread_count) / Decimal(strategy_count))
                    if strategy_count else "0"
                ),
                "estimated_net_strategy_mean_return": (
                    str(net_return_sum / Decimal(net_support))
                    if net_support else None
                ),
                "estimated_net_strategy_positive_count": net_positive_count,
                "estimated_net_strategy_positive_rate": (
                    str(Decimal(net_positive_count) / Decimal(net_support))
                    if net_support else None
                ),
                "estimated_net_strategy_coverage_of_test_rows": (
                    str(Decimal(spread_count) / Decimal(sample_count))
                    if sample_count else "0"
                ),
            })

        total_sample_count = sum(
            count_value(audit.get("sample_count")) for audit in valid_audits
        )
        total_strategy_outcome_count = sum(
            count_value(audit.get("strategy_outcome_count"))
            for audit in valid_audits
        )
        return {
            "status": "completed" if valid_audits else "unavailable",
            "aggregation_method": (
                "pooled held-out rows; probability/prevalence/excursion weighted by "
                "test rows, gross LONG returns weighted by rows with strategy outcomes, "
                "after-cost returns weighted by rows with observed spread"
            ),
            "fold_audit_count": len(valid_audits),
            "unavailable_or_uncalibrated_fold_count": (
                len(fold_audits) - len(valid_audits)
            ),
            "sample_count": total_sample_count,
            "strategy_outcome_count": total_strategy_outcome_count,
            "buckets": pooled_buckets if valid_audits else [],
            "interpretation_note": (
                "Pooled descriptive research diagnostic, not a threshold or strategy "
                "selection. After-cost metrics include only spread-covered strategy "
                "outcomes; missing spread and missing strategy returns are not imputed."
            ),
        }

    def _fit_softmax_classes(
        self,
        vectors: Sequence[Sequence[float]],
        labels: Sequence[int],
        *,
        class_count: int,
    ) -> tuple[tuple[float, ...], ...]:
        feature_count = len(vectors[0]) + 1
        weights = [[0.0] * feature_count for _ in range(class_count)]
        sample_count = len(vectors)
        for epoch in range(self.config.epochs):
            gradients = [[0.0] * feature_count for _ in range(class_count)]
            for vector, label in zip(vectors, labels, strict=True):
                extended = (1.0, *vector)
                probabilities = _softmax(_linear_logits(weights, vector))
                for class_index in range(class_count):
                    error = probabilities[class_index] - float(class_index == label)
                    for feature_index, value in enumerate(extended):
                        gradients[class_index][feature_index] += error * value
            rate = self.config.learning_rate / math.sqrt(1.0 + epoch / 100.0)
            for class_index in range(class_count):
                for feature_index in range(feature_count):
                    gradient = gradients[class_index][feature_index] / sample_count
                    if feature_index:
                        gradient += self.config.l2_penalty * weights[class_index][feature_index]
                    weights[class_index][feature_index] -= rate * gradient
        return tuple(tuple(row) for row in weights)

    def _fit_softmax(
        self,
        vectors: Sequence[Sequence[float]],
        labels: Sequence[int],
    ) -> tuple[tuple[float, ...], ...]:
        feature_count = len(vectors[0]) + 1
        weights = [[0.0] * feature_count for _ in _DIRECTION_ORDER]
        sample_count = len(vectors)
        for epoch in range(self.config.epochs):
            gradients = [[0.0] * feature_count for _ in _DIRECTION_ORDER]
            for vector, label in zip(vectors, labels, strict=True):
                extended = (1.0, *vector)
                probabilities = _softmax(_linear_logits(weights, vector))
                for class_index in range(len(_DIRECTION_ORDER)):
                    error = probabilities[class_index] - float(class_index == label)
                    for feature_index, value in enumerate(extended):
                        gradients[class_index][feature_index] += error * value
            rate = self.config.learning_rate / math.sqrt(1.0 + epoch / 100.0)
            for class_index in range(len(_DIRECTION_ORDER)):
                for feature_index in range(feature_count):
                    gradient = gradients[class_index][feature_index] / sample_count
                    if feature_index:
                        gradient += self.config.l2_penalty * weights[class_index][feature_index]
                    weights[class_index][feature_index] -= rate * gradient
        return tuple(tuple(row) for row in weights)

    def _fit_binary(
        self,
        vectors: Sequence[Sequence[float]],
        labels: Sequence[int],
    ) -> tuple[float, ...]:
        feature_count = len(vectors[0]) + 1
        weights = [0.0] * feature_count
        sample_count = len(vectors)
        for epoch in range(self.config.epochs):
            gradients = [0.0] * feature_count
            for vector, label in zip(vectors, labels, strict=True):
                extended = (1.0, *vector)
                error = _sigmoid(_dot(weights, vector)) - float(label)
                for feature_index, value in enumerate(extended):
                    gradients[feature_index] += error * value
            rate = self.config.learning_rate / math.sqrt(1.0 + epoch / 100.0)
            for feature_index in range(feature_count):
                gradient = gradients[feature_index] / sample_count
                if feature_index:
                    gradient += self.config.l2_penalty * weights[feature_index]
                weights[feature_index] -= rate * gradient
        return tuple(weights)

    def _fit_regression(
        self,
        vectors: Sequence[Sequence[float]],
        labels: Sequence[float],
    ) -> tuple[float, ...]:
        feature_count = len(vectors[0]) + 1
        weights = [0.0] * feature_count
        sample_count = len(vectors)
        # The training vectors are standardised, so each non-constant feature
        # contributes at most one unit to the mean squared design-matrix trace.
        # Bounding the step by that trace keeps batch gradient descent stable
        # even when many columns are identical or strongly correlated.
        stability_denominator = feature_count * (
            1.0 + (0.5 * self.config.l2_penalty)
        )
        maximum_stable_rate = 0.75 / stability_denominator
        base_rate = min(self.config.learning_rate, maximum_stable_rate)
        for epoch in range(self.config.epochs):
            gradients = [0.0] * feature_count
            for vector, label in zip(vectors, labels, strict=True):
                extended = (1.0, *vector)
                error = _dot(weights, vector) - label
                for feature_index, value in enumerate(extended):
                    gradients[feature_index] += 2.0 * error * value
            rate = base_rate / math.sqrt(1.0 + epoch / 100.0)
            for feature_index in range(feature_count):
                gradient = gradients[feature_index] / sample_count
                if feature_index:
                    gradient += self.config.l2_penalty * weights[feature_index]
                weights[feature_index] -= rate * gradient
        return tuple(weights)

    def _calibrate_multiclass(
        self,
        logits: Sequence[Sequence[float]],
        labels: Sequence[int],
    ) -> float:
        if len(set(labels)) < 2:
            return 1.0
        best_temperature = 1.0
        best_loss = math.inf
        for temperature in self._TEMPERATURES:
            loss = 0.0
            for row, label in zip(logits, labels, strict=True):
                probability = max(1e-12, _softmax(row, temperature)[label])
                loss -= math.log(probability)
            loss /= len(labels)
            if loss < best_loss:
                best_loss = loss
                best_temperature = temperature
        return best_temperature

    def _calibrate_binary(
        self,
        logits: Sequence[float],
        labels: Sequence[int],
    ) -> float:
        if len(set(labels)) < 2:
            return 1.0
        best_temperature = 1.0
        best_loss = math.inf
        for temperature in self._TEMPERATURES:
            loss = sum(
                (_sigmoid(logit / temperature) - float(label)) ** 2
                for logit, label in zip(logits, labels, strict=True)
            ) / len(labels)
            if loss < best_loss:
                best_loss = loss
                best_temperature = temperature
        return best_temperature

    @staticmethod
    def _expected_calibration_error(
        probabilities: Sequence[float],
        labels: Sequence[int],
        bin_count: int = 10,
    ) -> float:
        """Weighted absolute reliability gap over equal-frequency probability bins."""
        if not probabilities or len(probabilities) != len(labels):
            return 1.0
        if bin_count < 1:
            raise ValueError("Calibration bin count must be positive.")
        ordered = sorted(zip(probabilities, labels, strict=True))
        bucket_size = max(1, math.ceil(len(ordered) / bin_count))
        weighted_error = 0.0
        for start in range(0, len(ordered), bucket_size):
            bucket = ordered[start:start + bucket_size]
            mean_probability = sum(item[0] for item in bucket) / len(bucket)
            observed_frequency = sum(item[1] for item in bucket) / len(bucket)
            weighted_error += (
                len(bucket) / len(ordered)
            ) * abs(mean_probability - observed_frequency)
        return weighted_error

    @staticmethod
    def _quantile(values: Sequence[float], quantile: float) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        index = max(0, min(len(ordered) - 1, math.ceil(quantile * len(ordered)) - 1))
        return ordered[index]


@dataclass(frozen=True, slots=True)
class ModelPromotionPolicy:
    """Conservative held-out quality gate; passing is not a profitability claim."""

    minimum_test_samples: int = 30
    minimum_training_instruments: int = 5
    minimum_test_instruments: int = 1
    require_disjoint_test_instruments: bool = True
    minimum_calibration_class_samples: int = 5
    maximum_calibration_ece: Decimal = Decimal("0.20")
    maximum_directional_brier_score: Decimal = Decimal("0.60")
    maximum_surge_brier_score: Decimal = Decimal("0.25")
    minimum_prediction_interval_coverage: Decimal = Decimal("0.70")
    minimum_surge_brier_skill_score: Decimal = Decimal("0")
    minimum_strategy_signal_count: int = 5
    minimum_selected_signal_spread_coverage: Decimal = Decimal("1")
    minimum_estimated_net_strategy_mean_return: Decimal = _ZERO

    def __post_init__(self) -> None:
        if self.minimum_test_samples < 1:
            raise ValueError("Minimum test sample count must be positive.")
        if self.minimum_training_instruments < 1:
            raise ValueError("Minimum training instrument count must be positive.")
        if self.minimum_test_instruments < 1:
            raise ValueError("Minimum held-out test instrument count must be positive.")
        if self.minimum_strategy_signal_count < 1:
            raise ValueError("Minimum strategy signal count must be positive.")
        _probability(
            self.minimum_selected_signal_spread_coverage,
            "minimum selected-signal spread coverage",
        )
        _finite_decimal(
            self.minimum_estimated_net_strategy_mean_return,
            "minimum estimated net strategy mean return",
        )
        if self.minimum_estimated_net_strategy_mean_return < _ZERO:
            raise ValueError(
                "Minimum estimated net strategy mean return cannot be negative."
            )
        if not isinstance(self.require_disjoint_test_instruments, bool):
            raise ValueError("require_disjoint_test_instruments must be boolean.")
        if self.minimum_calibration_class_samples < 1:
            raise ValueError("Minimum calibration class samples must be positive.")
        _probability(self.maximum_calibration_ece, "maximum_calibration_ece")
        _probability(
            self.minimum_surge_brier_skill_score,
            "minimum_surge_brier_skill_score",
        )
        _finite_decimal(
            self.maximum_directional_brier_score,
            "maximum_directional_brier_score",
        )
        if self.maximum_directional_brier_score < _ZERO or (
            self.maximum_directional_brier_score > Decimal("2")
        ):
            raise ValueError("Maximum directional Brier score must be between zero and two.")
        _probability(self.maximum_surge_brier_score, "maximum_surge_brier_score")
        _probability(
            self.minimum_prediction_interval_coverage,
            "minimum_prediction_interval_coverage",
        )


def _strategy_execution_evidence_rejection_reasons(
    metrics: Mapping[str, object],
    policy: ModelPromotionPolicy,
) -> tuple[str, ...]:
    """Fail closed when selected LONG returns lack complete execution-cost evidence."""
    reasons: list[str] = []
    raw_signal_count = metrics.get("strategy_signal_count", 0)
    raw_spread_count = metrics.get("selected_signals_with_spread", 0)
    if (
        isinstance(raw_signal_count, bool)
        or not isinstance(raw_signal_count, (int, str))
        or isinstance(raw_spread_count, bool)
        or not isinstance(raw_spread_count, (int, str))
    ):
        return ("held_out_strategy_execution_evidence_invalid",)
    try:
        signal_count = int(raw_signal_count)
        spread_count = int(raw_spread_count)
    except (TypeError, ValueError, OverflowError):
        return ("held_out_strategy_execution_evidence_invalid",)
    if signal_count < 0 or spread_count < 0 or spread_count > signal_count:
        return ("held_out_strategy_execution_evidence_invalid",)
    if signal_count < policy.minimum_strategy_signal_count:
        reasons.append("held_out_strategy_signal_count_below_minimum")
    spread_coverage = (
        Decimal(spread_count) / Decimal(signal_count)
        if signal_count else _ZERO
    )
    if spread_coverage < policy.minimum_selected_signal_spread_coverage:
        reasons.append("held_out_strategy_spread_coverage_below_minimum")
    raw_net_mean = metrics.get("estimated_net_strategy_mean_return")
    if raw_net_mean is None:
        reasons.append("held_out_strategy_net_return_unavailable")
    else:
        try:
            net_mean = Decimal(str(raw_net_mean))
        except Exception:
            reasons.append("held_out_strategy_execution_evidence_invalid")
        else:
            if not net_mean.is_finite():
                reasons.append("held_out_strategy_execution_evidence_invalid")
            elif net_mean <= policy.minimum_estimated_net_strategy_mean_return:
                reasons.append("held_out_strategy_net_expectancy_not_positive")
    return tuple(reasons)


def _paper_candidate_fallback_rejection_reasons(
    model: RegisteredPredictionModel,
    metrics: Mapping[str, object],
    policy: ModelPromotionPolicy,
    *,
    horizon: PredictionHorizon,
    timeframe: str,
    surge_label_configuration_fingerprint: str,
) -> tuple[str, ...]:
    """Require every non-execution promotion check before paper-only fallback.

    The fallback deliberately omits only the point-in-time spread-coverage and
    after-cost-return checks. Those measurements are collected prospectively by
    paper execution; their absence never makes a candidate production-ready.
    """
    reasons: list[str] = []
    if model.horizon != horizon:
        reasons.append("candidate_horizon_mismatch")
    if getattr(model, "timeframe", "1m") != timeframe:
        reasons.append("candidate_timeframe_mismatch")
    if not model.calibrated:
        reasons.append("candidate_surge_probabilities_are_not_calibrated")
    if getattr(model, "surge_label_version", 0) != 5:
        reasons.append("candidate_does_not_use_upward_only_surge_labels")
    if getattr(model, "calibration_method_version", 1) != _CALIBRATION_METHOD_VERSION:
        reasons.append("candidate_calibration_method_is_outdated")
    if getattr(model, "outcome_sampling_method_version", 1) != _OUTCOME_SAMPLING_METHOD_VERSION:
        reasons.append("candidate_outcome_sampling_method_is_outdated")
    if getattr(model, "feature_schema_version", 1) != _FEATURE_SCHEMA_VERSION:
        reasons.append("candidate_feature_schema_is_outdated")
    if getattr(model, "market_feature_definition_version", 1) != _MARKET_FEATURE_DEFINITION_VERSION:
        reasons.append("candidate_market_feature_definition_is_outdated")
    if (
        getattr(model, "surge_label_configuration_fingerprint", "")
        != surge_label_configuration_fingerprint
    ):
        reasons.append("candidate_surge_label_configuration_mismatch")

    training_instruments = tuple(
        item for item in getattr(model, "training_instruments", ())
        if isinstance(item, str) and item
    )
    tested_raw = metrics.get("tested_instruments", ())
    tested_instruments = tuple(
        item for item in tested_raw
        if isinstance(item, str) and item
    ) if isinstance(tested_raw, (tuple, list)) else ()
    if len(set(training_instruments)) < policy.minimum_training_instruments:
        reasons.append("training_instrument_count_below_minimum")
    if len(set(tested_instruments)) < policy.minimum_test_instruments:
        reasons.append("held_out_test_instrument_count_below_minimum")
    if (
        policy.require_disjoint_test_instruments
        and set(training_instruments).intersection(tested_instruments)
    ):
        reasons.append("held_out_test_instruments_overlap_training")

    calibration_ece = getattr(model, "calibration_expected_calibration_error", None)
    try:
        ece_value = Decimal(str(calibration_ece)) if calibration_ece is not None else None
    except (ArithmeticError, TypeError, ValueError):
        ece_value = None
    if ece_value is None or not ece_value.is_finite() or ece_value > policy.maximum_calibration_ece:
        reasons.append("candidate_calibration_ece_above_limit")
    if (
        int(getattr(model, "calibration_surge_positive_count", 0))
        < policy.minimum_calibration_class_samples
        or int(getattr(model, "calibration_surge_negative_count", 0))
        < policy.minimum_calibration_class_samples
    ):
        reasons.append("candidate_calibration_class_count_below_minimum")

    def decimal_metric(name: str) -> Decimal | None:
        raw = metrics.get(name)
        if raw is None or isinstance(raw, bool):
            return None
        try:
            value = Decimal(str(raw))
        except (ArithmeticError, TypeError, ValueError):
            return None
        return value if value.is_finite() else None

    def integer_metric(name: str) -> int | None:
        raw = metrics.get(name)
        if raw is None or isinstance(raw, bool):
            return None
        try:
            value = Decimal(str(raw))
        except (ArithmeticError, TypeError, ValueError):
            return None
        if not value.is_finite():
            return None
        integral_value = value.to_integral_value()
        if value != integral_value:
            return None
        return int(integral_value)

    sample_count = integer_metric("sample_count") or 0
    signal_count = integer_metric("strategy_signal_count") or 0
    if sample_count < policy.minimum_test_samples:
        reasons.append("held_out_test_sample_count_below_minimum")
    surge_brier = decimal_metric("surge_brier_score")
    if surge_brier is None or surge_brier > policy.maximum_surge_brier_score:
        reasons.append("held_out_surge_brier_score_above_limit")
    skill_score = decimal_metric("surge_brier_skill_score")
    if skill_score is None or skill_score < policy.minimum_surge_brier_skill_score:
        reasons.append("held_out_surge_brier_skill_below_minimum")
    interval_coverage = decimal_metric("prediction_interval_coverage")
    if (
        interval_coverage is None
        or interval_coverage < policy.minimum_prediction_interval_coverage
    ):
        reasons.append("held_out_interval_coverage_below_minimum")
    if signal_count < policy.minimum_strategy_signal_count:
        reasons.append("held_out_strategy_signal_count_below_minimum")
    return tuple(reasons)


class SQLiteModelRegistry:
    """Persistent JSON model registry with explicit candidate/active states."""

    def __init__(
        self, database_path: str = "data/model_registry.sqlite3",
        artifact_adapters: Sequence[ModelArtifactAdapter] = (),
    ) -> None:
        if not database_path.strip():
            raise ValueError("Model registry database path cannot be empty.")
        if database_path != ":memory:":
            Path(database_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self.database_path = database_path
        self._model_artifact_adapters: dict[str, ModelArtifactAdapter] = {
            "linear": LinearModelArtifactAdapter()
        }
        for adapter in artifact_adapters:
            family = adapter.family_id.strip().lower()
            if not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", family):
                raise ValueError("Model artifact adapter family_id is invalid.")
            if family in self._model_artifact_adapters:
                raise ValueError(f"Model artifact adapter family {family!r} is already registered.")
            self._model_artifact_adapters[family] = adapter
        self._connection = sqlite3.connect(
            database_path,
            check_same_thread=False,
            timeout=10.0,
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        verify_sqlite_startup_connection(self._connection, "model registry")
        self._connection.execute("PRAGMA busy_timeout = 10000")
        if database_path != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS model_versions (
                model_id TEXT NOT NULL,
                model_version TEXT NOT NULL,
                horizon_name TEXT NOT NULL,
                model_family TEXT NOT NULL DEFAULT 'linear',
                status TEXT NOT NULL,
                artifact_json TEXT NOT NULL,
                metrics_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                promoted_at TEXT,
                PRIMARY KEY (model_id, model_version)
            );
            CREATE INDEX IF NOT EXISTS idx_model_versions_horizon_status
                ON model_versions (horizon_name, status, created_at DESC);
            """
        )
        columns = {
            str(row["name"])
            for row in self._connection.execute(
                "PRAGMA table_info(model_versions)"
            ).fetchall()
        }
        if "model_family" not in columns:
            self._connection.execute(
                "ALTER TABLE model_versions ADD COLUMN model_family TEXT NOT NULL DEFAULT 'linear'"
            )
        self._lock = threading.RLock()
        self._closed = False
        self._archive_unproven_active_models()

    def _archive_unproven_active_models(self) -> None:
        """Disable active legacy artefacts that lack immutable training provenance.

        Older registry rows predate training-instrument metadata. They remain in
        history as archived candidates, but must not continue serving predictions
        under a promotion policy that now requires cross-instrument evidence.
        """
        with self._lock, self._connection:
            rows = self._connection.execute(
                """
                SELECT model_id, model_version, model_family, artifact_json, metrics_json
                FROM model_versions
                WHERE status = 'active'
                """
            ).fetchall()
            for row in rows:
                adapter = self._model_artifact_adapters.get(str(row["model_family"]))
                proven_instruments: tuple[str, ...] = ()
                if adapter is not None:
                    try:
                        model = adapter.load_model(str(row["artifact_json"]))
                        provenance = getattr(model, "training_instruments", ())
                        calibration_ece = getattr(
                            model, "calibration_expected_calibration_error", None
                        )
                        calibration_positive = int(
                            getattr(model, "calibration_surge_positive_count", 0)
                        )
                        calibration_negative = int(
                            getattr(model, "calibration_surge_negative_count", 0)
                        )
                        if isinstance(provenance, (tuple, list)):
                            proven_instruments = tuple(
                                item.strip()
                                for item in provenance
                                if isinstance(item, str) and item.strip()
                            )
                        metrics = json.loads(str(row["metrics_json"]))
                        if (
                            _strategy_execution_evidence_rejection_reasons(
                                metrics, ModelPromotionPolicy()
                            )
                            or not model.calibrated
                            or getattr(model, "calibration_method_version", 1)
                            != _CALIBRATION_METHOD_VERSION
                            or getattr(model, "outcome_sampling_method_version", 1)
                            != _OUTCOME_SAMPLING_METHOD_VERSION
                            or getattr(model, "feature_schema_version", 1)
                            != _FEATURE_SCHEMA_VERSION
                            or getattr(model, "market_feature_definition_version", 1)
                            != _MARKET_FEATURE_DEFINITION_VERSION
                            or not getattr(model, "surge_label_configuration_fingerprint", "")
                            or calibration_ece is None
                            or calibration_positive
                            < ModelPromotionPolicy().minimum_calibration_class_samples
                            or calibration_negative
                            < ModelPromotionPolicy().minimum_calibration_class_samples
                        ):
                            proven_instruments = ()
                    except Exception:
                        # An active model that cannot be decoded or audited is not
                        # safe to serve. The archived JSON remains available for review.
                        proven_instruments = ()
                if not proven_instruments:
                    self._connection.execute(
                        """
                        UPDATE model_versions
                        SET status = 'archived'
                        WHERE model_id = ? AND model_version = ? AND status = 'active'
                        """,
                        (str(row["model_id"]), str(row["model_version"])),
                    )

    def register_candidate(self, candidate: ModelTrainingCandidate) -> None:
        artifact = candidate.artifact
        metrics = candidate.test_metrics
        metrics_json = json.dumps(
            {
                "sample_count": metrics.sample_count,
                "directional_accuracy": str(metrics.directional_accuracy),
                "directional_brier_score": str(metrics.directional_brier_score),
                "surge_brier_score": str(metrics.surge_brier_score),
                "surge_brier_skill_score": (
                    str(metrics.surge_brier_skill_score)
                    if metrics.surge_brier_skill_score is not None else None
                ),
                "surge_log_loss": str(metrics.surge_log_loss),
                "surge_average_precision": (
                    str(metrics.surge_average_precision)
                    if metrics.surge_average_precision is not None else None
                ),
                "surge_positive_count": metrics.surge_positive_count,
                "surge_negative_count": metrics.surge_negative_count,
                "tested_instruments": list(metrics.tested_instruments),
                "expected_return_mean_absolute_error": str(
                    metrics.expected_return_mean_absolute_error
                ),
                "prediction_interval_coverage": str(metrics.prediction_interval_coverage),
                "surge_precision": (
                    str(metrics.surge_precision) if metrics.surge_precision is not None else None
                ),
                "surge_recall": (
                    str(metrics.surge_recall) if metrics.surge_recall is not None else None
                ),
                "surge_probability_threshold": str(metrics.surge_probability_threshold),
                "strategy_signal_count": metrics.strategy_signal_count,
                "strategy_gross_mean_return": (
                    str(metrics.strategy_gross_mean_return)
                    if metrics.strategy_gross_mean_return is not None else None
                ),
                "estimated_net_strategy_mean_return": (
                    str(metrics.estimated_net_strategy_mean_return)
                    if metrics.estimated_net_strategy_mean_return is not None else None
                ),
                "estimated_net_strategy_positive_rate": (
                    str(metrics.estimated_net_strategy_positive_rate)
                    if metrics.estimated_net_strategy_positive_rate is not None else None
                ),
                "test_rows_with_spread": metrics.test_rows_with_spread,
                "test_row_spread_coverage": str(metrics.test_row_spread_coverage),
                "selected_signals_with_spread": metrics.selected_signals_with_spread,
                "selected_signal_spread_coverage": str(
                    metrics.selected_signal_spread_coverage
                ),
                "early_surge_positive_count": metrics.early_surge_positive_count,
                "early_surge_prevalence": str(metrics.early_surge_prevalence),
                "early_surge_fraction_of_surges": (
                    str(metrics.early_surge_fraction_of_surges)
                    if metrics.early_surge_fraction_of_surges is not None else None
                ),
                "median_time_to_surge_seconds": (
                    str(metrics.median_time_to_surge_seconds)
                    if metrics.median_time_to_surge_seconds is not None else None
                ),
                "strategy_early_surge_count": metrics.strategy_early_surge_count,
                "strategy_early_surge_precision": (
                    str(metrics.strategy_early_surge_precision)
                    if metrics.strategy_early_surge_precision is not None else None
                ),
                "calibration_diagnostics": (
                    candidate.calibration_diagnostics
                    if candidate.calibration_diagnostics is not None else {}
                ),
            },
            separators=(",", ":"),
            sort_keys=True,
        )
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    self._connection.execute(
                        """
                        INSERT INTO model_versions (
                            model_id, model_version, horizon_name, model_family, status,
                            artifact_json, metrics_json, created_at
                        ) VALUES (?, ?, ?, 'linear', 'candidate', ?, ?, ?)
                        """,
                        (
                            artifact.model_id,
                            artifact.model_version,
                            artifact.horizon.name,
                            artifact.to_json(),
                            metrics_json,
                            datetime.now(UTC).isoformat(),
                        ),
                    )
            except sqlite3.IntegrityError as exc:
                raise LearningApplicationError(
                    "A model with this id and version is already registered."
                ) from exc
            except sqlite3.Error as exc:
                raise LearningApplicationError("Could not register model candidate.") from exc

    def register_external_candidate(
        self, *, model_id: str, model_version: str, horizon_name: str,
        model_family: str, artifact_json: str, test_metrics: ForecastEvaluationMetrics,
    ) -> None:
        """Register a JSON artefact from an injected non-linear model trainer."""
        family = model_family.strip().lower()
        if not model_id.strip() or not model_version.strip() or not horizon_name.strip():
            raise LearningApplicationError("External model identity and horizon cannot be empty.")
        if family not in self._model_artifact_adapters:
            raise LearningApplicationError(
                f"No artifact adapter is registered for model family {family!r}."
            )
        try:
            json.loads(artifact_json)
        except (TypeError, ValueError) as exc:
            raise LearningApplicationError("External model artefact must be valid JSON.") from exc
        metrics_json = json.dumps({
            "sample_count": test_metrics.sample_count,
            "directional_accuracy": str(test_metrics.directional_accuracy),
            "directional_brier_score": str(test_metrics.directional_brier_score),
            "surge_brier_score": str(test_metrics.surge_brier_score),
            "surge_brier_skill_score": (
                str(test_metrics.surge_brier_skill_score)
                if test_metrics.surge_brier_skill_score is not None else None
            ),
            "surge_log_loss": str(test_metrics.surge_log_loss),
            "surge_average_precision": (
                str(test_metrics.surge_average_precision)
                if test_metrics.surge_average_precision is not None else None
            ),
            "surge_positive_count": test_metrics.surge_positive_count,
            "surge_negative_count": test_metrics.surge_negative_count,
            "tested_instruments": list(test_metrics.tested_instruments),
            "expected_return_mean_absolute_error": str(
                test_metrics.expected_return_mean_absolute_error
            ),
            "prediction_interval_coverage": str(test_metrics.prediction_interval_coverage),
            "surge_precision": (
                str(test_metrics.surge_precision)
                if test_metrics.surge_precision is not None else None
            ),
            "surge_recall": (
                str(test_metrics.surge_recall)
                if test_metrics.surge_recall is not None else None
            ),
            "surge_probability_threshold": str(test_metrics.surge_probability_threshold),
            "strategy_signal_count": test_metrics.strategy_signal_count,
            "strategy_gross_mean_return": (
                str(test_metrics.strategy_gross_mean_return)
                if test_metrics.strategy_gross_mean_return is not None else None
            ),
            "estimated_net_strategy_mean_return": (
                str(test_metrics.estimated_net_strategy_mean_return)
                if test_metrics.estimated_net_strategy_mean_return is not None else None
            ),
            "estimated_net_strategy_positive_rate": (
                str(test_metrics.estimated_net_strategy_positive_rate)
                if test_metrics.estimated_net_strategy_positive_rate is not None else None
            ),
            "test_rows_with_spread": test_metrics.test_rows_with_spread,
            "test_row_spread_coverage": str(test_metrics.test_row_spread_coverage),
            "selected_signals_with_spread": test_metrics.selected_signals_with_spread,
            "selected_signal_spread_coverage": str(
                test_metrics.selected_signal_spread_coverage
            ),
            "early_surge_positive_count": test_metrics.early_surge_positive_count,
            "early_surge_prevalence": str(test_metrics.early_surge_prevalence),
            "early_surge_fraction_of_surges": (
                str(test_metrics.early_surge_fraction_of_surges)
                if test_metrics.early_surge_fraction_of_surges is not None else None
            ),
            "median_time_to_surge_seconds": (
                str(test_metrics.median_time_to_surge_seconds)
                if test_metrics.median_time_to_surge_seconds is not None else None
            ),
            "strategy_early_surge_count": test_metrics.strategy_early_surge_count,
            "strategy_early_surge_precision": (
                str(test_metrics.strategy_early_surge_precision)
                if test_metrics.strategy_early_surge_precision is not None else None
            ),
        }, separators=(",", ":"), sort_keys=True)
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    self._connection.execute(
                        """INSERT INTO model_versions (
                            model_id, model_version, horizon_name, model_family, status,
                            artifact_json, metrics_json, created_at
                        ) VALUES (?, ?, ?, ?, 'candidate', ?, ?, ?)""",
                        (model_id, model_version, horizon_name, family, artifact_json,
                         metrics_json, datetime.now(UTC).isoformat()),
                    )
            except sqlite3.IntegrityError as exc:
                raise LearningApplicationError(
                    "A model with this id and version is already registered."
                ) from exc
            except sqlite3.Error as exc:
                raise LearningApplicationError(
                    "Could not register external model candidate."
                ) from exc

    def promote_candidate(
        self,
        model_id: str,
        model_version: str,
        policy: ModelPromotionPolicy | None = None,
    ) -> RegisteredPredictionModel:
        selected_policy = policy or ModelPromotionPolicy()
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                """
                SELECT * FROM model_versions
                WHERE model_id = ? AND model_version = ?
                """,
                (model_id, model_version),
            ).fetchone()
            if row is None:
                raise LearningApplicationError("Model candidate was not found.")
            if str(row["status"]) != "candidate":
                raise LearningApplicationError("Only an unpromoted candidate can be promoted.")
            family = str(row["model_family"])
            adapter = self._model_artifact_adapters.get(family)
            if adapter is None:
                raise LearningApplicationError(
                    f"No artifact adapter is registered for model family {family!r}."
                )
            model = adapter.load_model(str(row["artifact_json"]))
            if model.horizon.name != str(row["horizon_name"]):
                raise LearningApplicationError(
                    "Model artifact horizon does not match its registry record."
                )
            metrics = json.loads(str(row["metrics_json"]))
            rejection_reasons: list[str] = []
            training_instruments = tuple(getattr(model, "training_instruments", ()))
            if len(set(training_instruments)) < selected_policy.minimum_training_instruments:
                rejection_reasons.append("training_instrument_count_below_minimum")
            tested_instruments = tuple(metrics.get("tested_instruments", ()))
            if len(set(tested_instruments)) < selected_policy.minimum_test_instruments:
                rejection_reasons.append("held_out_test_instrument_count_below_minimum")
            if (
                selected_policy.require_disjoint_test_instruments
                and set(training_instruments).intersection(tested_instruments)
            ):
                rejection_reasons.append("held_out_test_instruments_overlap_training")
            if not model.calibrated:
                rejection_reasons.append("candidate_surge_probabilities_are_not_calibrated")
            if (
                getattr(model, "calibration_method_version", 1)
                != _CALIBRATION_METHOD_VERSION
            ):
                rejection_reasons.append("candidate_calibration_method_is_outdated")
            if (
                getattr(model, "outcome_sampling_method_version", 1)
                != _OUTCOME_SAMPLING_METHOD_VERSION
            ):
                rejection_reasons.append("candidate_outcome_sampling_method_is_outdated")
            if getattr(model, "feature_schema_version", 1) != _FEATURE_SCHEMA_VERSION:
                rejection_reasons.append("candidate_feature_schema_is_outdated")
            if (
                getattr(model, "market_feature_definition_version", 1)
                != _MARKET_FEATURE_DEFINITION_VERSION
            ):
                rejection_reasons.append("candidate_market_feature_definition_is_outdated")
            if not getattr(model, "surge_label_configuration_fingerprint", ""):
                rejection_reasons.append("candidate_surge_label_configuration_is_unknown")
            calibration_ece = getattr(
                model, "calibration_expected_calibration_error", None
            )
            if calibration_ece is None or Decimal(str(calibration_ece)) > (
                selected_policy.maximum_calibration_ece
            ):
                rejection_reasons.append("candidate_calibration_ece_above_limit")
            if (
                int(getattr(model, "calibration_surge_positive_count", 0))
                < selected_policy.minimum_calibration_class_samples
                or int(getattr(model, "calibration_surge_negative_count", 0))
                < selected_policy.minimum_calibration_class_samples
            ):
                rejection_reasons.append("candidate_calibration_class_count_below_minimum")
            if getattr(model, "surge_label_version", 0) != 5:
                rejection_reasons.append("candidate_does_not_use_upward_only_surge_labels")
            if int(metrics["sample_count"]) < selected_policy.minimum_test_samples:
                rejection_reasons.append("held_out_test_sample_count_below_minimum")
            # Directional accuracy is not part of the active surge-only strategy.
            if Decimal(str(metrics["surge_brier_score"])) > (
                selected_policy.maximum_surge_brier_score
            ):
                rejection_reasons.append("held_out_surge_brier_score_above_limit")
            skill_score = metrics.get("surge_brier_skill_score")
            if skill_score is None or Decimal(str(skill_score)) < (
                selected_policy.minimum_surge_brier_skill_score
            ):
                rejection_reasons.append("held_out_surge_brier_skill_below_minimum")
            if Decimal(str(metrics["prediction_interval_coverage"])) < (
                selected_policy.minimum_prediction_interval_coverage
            ):
                rejection_reasons.append("held_out_interval_coverage_below_minimum")
            rejection_reasons.extend(
                _strategy_execution_evidence_rejection_reasons(
                    metrics, selected_policy
                )
            )
            if rejection_reasons:
                raise ModelPromotionRejectedError(
                    "Candidate did not pass the promotion gate: "
                    + ", ".join(rejection_reasons)
                )

            promoted_at = datetime.now(UTC).isoformat()
            try:
                with self._connection:
                    self._connection.execute(
                        """
                        UPDATE model_versions
                        SET status = 'archived'
                        WHERE horizon_name = ? AND status = 'active'
                        """,
                        (model.horizon.name,),
                    )
                    self._connection.execute(
                        """
                        UPDATE model_versions
                        SET status = 'active', promoted_at = ?
                        WHERE model_id = ? AND model_version = ? AND status = 'candidate'
                        """,
                        (promoted_at, model_id, model_version),
                    )
            except sqlite3.Error as exc:
                raise LearningApplicationError("Could not promote model candidate.") from exc
            return model

    def get_active_model(self, horizon_name: str) -> RegisteredPredictionModel | None:
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                """
                SELECT artifact_json, model_family, horizon_name, metrics_json
                FROM model_versions
                WHERE horizon_name = ? AND status = 'active'
                ORDER BY promoted_at DESC LIMIT 1
                """,
                (horizon_name,),
            ).fetchone()
        if row is None:
            return None
        family = str(row["model_family"])
        adapter = self._model_artifact_adapters.get(family)
        if adapter is None:
            raise LearningApplicationError(
                f"No artifact adapter is registered for model family {family!r}."
            )
        metrics = json.loads(str(row["metrics_json"]))
        if _strategy_execution_evidence_rejection_reasons(
            metrics, ModelPromotionPolicy()
        ):
            return None
        model = adapter.load_model(str(row["artifact_json"]))
        if model.horizon.name != str(row["horizon_name"]):
            raise LearningApplicationError(
                "Active model artefact horizon does not match its registry record."
            )
        return model

    def get_latest_paper_candidate_model(
        self,
        horizon: PredictionHorizon,
        *,
        timeframe: str,
        surge_label_configuration_fingerprint: str,
        policy: ModelPromotionPolicy | None = None,
    ) -> RegisteredPredictionModel | None:
        """Return the newest candidate that passes all non-execution quality gates.

        Candidate registry state is not mutated. Spread coverage and after-cost
        expectancy remain explicit production-promotion requirements.
        """
        selected_policy = policy or ModelPromotionPolicy()
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                """
                SELECT artifact_json, model_family, horizon_name, metrics_json
                FROM model_versions
                WHERE horizon_name = ? AND status = 'candidate'
                ORDER BY created_at DESC, rowid DESC
                """,
                (horizon.name,),
            ).fetchall()
        for row in rows:
            adapter = self._model_artifact_adapters.get(str(row["model_family"]))
            if adapter is None or str(row["horizon_name"]) != horizon.name:
                continue
            try:
                model = adapter.load_model(str(row["artifact_json"]))
                metrics = json.loads(str(row["metrics_json"]))
                if not isinstance(metrics, dict):
                    continue
                if not _paper_candidate_fallback_rejection_reasons(
                    model,
                    metrics,
                    selected_policy,
                    horizon=horizon,
                    timeframe=timeframe,
                    surge_label_configuration_fingerprint=(
                        surge_label_configuration_fingerprint
                    ),
                ):
                    return model
            except (
                LearningApplicationError,
                KeyError,
                TypeError,
                ValueError,
                json.JSONDecodeError,
            ):
                # A malformed or obsolete newest candidate must not prevent an
                # earlier compatible candidate from serving paper-only inference.
                continue
        return None

    def paper_candidate_fallback_diagnostics(
        self,
        horizon: PredictionHorizon,
        *,
        timeframe: str,
        surge_label_configuration_fingerprint: str,
        policy: ModelPromotionPolicy | None = None,
        recent_limit: int = 3,
    ) -> dict[str, object]:
        """Explain read-only paper-candidate fallback eligibility for one horizon.

        Counts every stored candidate for the horizon, but retains only a small
        newest-candidate sample in the response. This is diagnostic only: it
        does not change candidate status, promotion state or registry contents.
        """
        if (
            isinstance(recent_limit, bool)
            or not isinstance(recent_limit, int)
            or recent_limit < 0
        ):
            raise ValueError(
                "Candidate diagnostic recent_limit must be a non-negative integer."
            )
        selected_policy = policy or ModelPromotionPolicy()
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                """
                SELECT model_id, model_version, model_family, artifact_json,
                    metrics_json, created_at
                FROM model_versions
                WHERE horizon_name = ? AND status = 'candidate'
                ORDER BY created_at DESC, rowid DESC
                """,
                (horizon.name,),
            ).fetchall()

        rejection_counts: Counter[str] = Counter()
        eligible_count = rejected_count = evaluated_count = 0
        recent_candidates: list[dict[str, object]] = []
        for row in rows:
            model_id = str(row["model_id"])
            model_version = str(row["model_version"])
            model_family = str(row["model_family"])
            reasons: tuple[str, ...]
            adapter = self._model_artifact_adapters.get(model_family)
            if adapter is None:
                reasons = ("candidate_artifact_adapter_unavailable",)
            else:
                try:
                    model = adapter.load_model(str(row["artifact_json"]))
                    metrics = json.loads(str(row["metrics_json"]))
                    if not isinstance(metrics, dict):
                        reasons = ("candidate_metrics_invalid",)
                    else:
                        reasons = _paper_candidate_fallback_rejection_reasons(
                            model,
                            metrics,
                            selected_policy,
                            horizon=horizon,
                            timeframe=timeframe,
                            surge_label_configuration_fingerprint=(
                                surge_label_configuration_fingerprint
                            ),
                        )
                except (
                    LearningApplicationError,
                    KeyError,
                    TypeError,
                    ValueError,
                    json.JSONDecodeError,
                ):
                    reasons = ("candidate_artifact_or_metrics_unreadable",)

            evaluated_count += 1
            if reasons:
                rejected_count += 1
                rejection_counts.update(reasons)
            else:
                eligible_count += 1

            if len(recent_candidates) < recent_limit:
                recent_candidates.append(
                    {
                        "model_id": model_id,
                        "model_version": model_version,
                        "model_family": model_family,
                        "created_at": str(row["created_at"]),
                        "eligible_for_paper_fallback": not reasons,
                        "rejection_reasons": list(reasons),
                    }
                )

        return {
            "horizon": horizon.name,
            "timeframe": timeframe,
            "candidate_count": len(rows),
            "evaluated_candidate_count": evaluated_count,
            "eligible_candidate_count": eligible_count,
            "rejected_candidate_count": rejected_count,
            "rejection_reason_counts": dict(sorted(rejection_counts.items())),
            "recent_candidates": recent_candidates,
        }

    def model_versions(self, horizon_name: str | None = None) -> tuple[dict[str, str], ...]:
        with self._lock:
            self._ensure_open()
            if horizon_name is None:
                rows = self._connection.execute(
                    """
                    SELECT model_id, model_version, horizon_name, model_family, status,
                        artifact_json, metrics_json, created_at, promoted_at
                    FROM model_versions ORDER BY created_at DESC
                    """
                ).fetchall()
            else:
                rows = self._connection.execute(
                    """
                    SELECT model_id, model_version, horizon_name, model_family, status,
                        artifact_json, metrics_json, created_at, promoted_at
                    FROM model_versions WHERE horizon_name = ?
                    ORDER BY created_at DESC
                    """,
                    (horizon_name,),
                ).fetchall()
        return tuple(
            {
                "model_id": str(row["model_id"]),
                "model_version": str(row["model_version"]),
                "horizon_name": str(row["horizon_name"]),
                "model_family": str(row["model_family"]),
                "status": str(row["status"]),
                "training_instrument_count": str(
                    len(json.loads(str(row["artifact_json"])).get("training_instruments", ()))
                ),
                "calibration_ece": str(
                    json.loads(str(row["artifact_json"])).get(
                        "calibration_expected_calibration_error"
                    ) or ""
                ),
                "calibration_positive_count": str(
                    json.loads(str(row["artifact_json"])).get(
                        "calibration_surge_positive_count", 0
                    )
                ),
                "calibration_negative_count": str(
                    json.loads(str(row["artifact_json"])).get(
                        "calibration_surge_negative_count", 0
                    )
                ),
                "direction_calibrated": str(
                    json.loads(str(row["artifact_json"])).get("direction_calibrated", False)
                ).lower(),
                "direction_calibration_ece": str(
                    json.loads(str(row["artifact_json"])).get(
                        "calibration_direction_expected_calibration_error"
                    ) or ""
                ),
                "direction_calibration_up_count": str(
                    json.loads(str(row["artifact_json"])).get(
                        "calibration_direction_up_count", 0
                    )
                ),
                "direction_calibration_down_count": str(
                    json.loads(str(row["artifact_json"])).get(
                        "calibration_direction_down_count", 0
                    )
                ),
                "direction_calibration_neutral_count": str(
                    json.loads(str(row["artifact_json"])).get(
                        "calibration_direction_neutral_count", 0
                    )
                ),
                "test_instrument_count": str(
                    len(json.loads(str(row["metrics_json"])).get("tested_instruments", ()))
                ),
                "surge_brier_skill_score": str(
                    json.loads(str(row["metrics_json"])).get("surge_brier_skill_score") or ""
                ),
                "surge_average_precision": (
                    str(json.loads(str(row["metrics_json"])).get("surge_average_precision"))
                    if json.loads(str(row["metrics_json"])).get("surge_average_precision")
                    is not None else ""
                ),
                "surge_probability_threshold": str(
                    json.loads(str(row["metrics_json"])).get("surge_probability_threshold") or ""
                ),
                "strategy_signal_count": str(
                    json.loads(str(row["metrics_json"])).get("strategy_signal_count", 0)
                ),
                "strategy_gross_mean_return": str(
                    json.loads(str(row["metrics_json"])).get("strategy_gross_mean_return") or ""
                ),
                "test_rows_with_spread": str(
                    json.loads(str(row["metrics_json"])).get("test_rows_with_spread", "")
                ),
                "test_row_spread_coverage": str(
                    json.loads(str(row["metrics_json"])).get("test_row_spread_coverage", "")
                ),
                "estimated_net_strategy_mean_return": str(
                    json.loads(str(row["metrics_json"])).get(
                        "estimated_net_strategy_mean_return"
                    ) or ""
                ),
                "estimated_net_strategy_positive_rate": str(
                    json.loads(str(row["metrics_json"])).get(
                        "estimated_net_strategy_positive_rate"
                    ) or ""
                ),
                "selected_signals_with_spread": str(
                    json.loads(str(row["metrics_json"])).get("selected_signals_with_spread", 0)
                ),
                "early_surge_positive_count": str(
                    json.loads(str(row["metrics_json"])).get("early_surge_positive_count", 0)
                ),
                "early_surge_prevalence": str(
                    json.loads(str(row["metrics_json"])).get("early_surge_prevalence") or ""
                ),
                "early_surge_fraction_of_surges": str(
                    json.loads(str(row["metrics_json"])).get("early_surge_fraction_of_surges") or ""
                ),
                "median_time_to_surge_seconds": str(
                    json.loads(str(row["metrics_json"])).get("median_time_to_surge_seconds") or ""
                ),
                "strategy_early_surge_count": str(
                    json.loads(str(row["metrics_json"])).get("strategy_early_surge_count", 0)
                ),
                "strategy_early_surge_precision": str(
                    json.loads(str(row["metrics_json"])).get("strategy_early_surge_precision") or ""
                ),
                "corporate_action_catalogue_version": str(
                    json.loads(str(row["metrics_json"]))
                    .get("calibration_diagnostics", {})
                    .get("corporate_action_catalogue", {})
                    .get("version", "")
                ),
                "corporate_action_catalogue_fingerprint": str(
                    json.loads(str(row["metrics_json"]))
                    .get("calibration_diagnostics", {})
                    .get("corporate_action_catalogue", {})
                    .get("fingerprint", "")
                ),
                "corporate_action_event_count": str(
                    json.loads(str(row["metrics_json"]))
                    .get("calibration_diagnostics", {})
                    .get("corporate_action_catalogue", {})
                    .get("event_count", 0)
                ),
                "corporate_action_coverage_record_count": str(
                    json.loads(str(row["metrics_json"]))
                    .get("calibration_diagnostics", {})
                    .get("corporate_action_catalogue", {})
                    .get("coverage_record_count", 0)
                ),
                "corporate_action_exclusion_count": str(
                    json.loads(str(row["metrics_json"]))
                    .get("calibration_diagnostics", {})
                    .get("corporate_action_exclusions", {})
                    .get("total_exclusions", 0)
                ),
                "corporate_action_exclusion_reasons": json.dumps(
                    json.loads(str(row["metrics_json"]))
                    .get("calibration_diagnostics", {})
                    .get("corporate_action_exclusions", {})
                    .get("totals_by_reason", {}),
                    sort_keys=True,
                ),
                "corporate_action_exclusions": json.dumps(
                    json.loads(str(row["metrics_json"]))
                    .get("calibration_diagnostics", {})
                    .get("corporate_action_exclusions", {})
                    .get("exclusions", []),
                    sort_keys=True,
                ),
                "created_at": str(row["created_at"]),
                "promoted_at": (
                    str(row["promoted_at"]) if row["promoted_at"] is not None else ""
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
            raise LearningApplicationError("Model registry is closed.")


class LearningApplicationModule:
    """Facade for deterministic historical labels, temporal splits and evaluation."""

    def __init__(
        self,
        outcome_labeler: HistoricalOutcomeLabeler | None = None,
        dataset_splitter: TemporalDatasetSplitter | None = None,
        forecast_evaluator: ForecastEvaluator | None = None,
        model_trainer: LinearModelTrainer | None = None,
        feature_engine: MarketFeatureEngine | None = None,
        context_engine: MarketContextEngine | None = None,
        quality_validator: MarketDataQualityValidator | None = None,
        corporate_action_catalogue: CorporateActionCatalogue | None = None,
        corporate_action_diagnostics: CorporateActionDiagnostics | None = None,
    ) -> None:
        if outcome_labeler is None:
            self.corporate_action_catalogue = (
                corporate_action_catalogue or CorporateActionCatalogue.unconfigured()
            )
            self.corporate_action_diagnostics = (
                corporate_action_diagnostics or CorporateActionDiagnostics()
            )
            self.outcome_labeler = HistoricalOutcomeLabeler(
                corporate_action_catalogue=self.corporate_action_catalogue,
                corporate_action_diagnostics=self.corporate_action_diagnostics,
            )
        else:
            self.outcome_labeler = outcome_labeler
            self.corporate_action_catalogue = outcome_labeler.corporate_action_catalogue
            self.corporate_action_diagnostics = outcome_labeler.corporate_action_diagnostics
            if (
                corporate_action_catalogue is not None
                and corporate_action_catalogue.fingerprint
                != self.corporate_action_catalogue.fingerprint
            ):
                raise ValueError(
                    "Learning module and outcome labeler must share one corporate-action catalogue."
                )
        self.dataset_splitter = dataset_splitter or TemporalDatasetSplitter()
        self.forecast_evaluator = forecast_evaluator or ForecastEvaluator()
        self.model_trainer = model_trainer or LinearModelTrainer()
        self.feature_engine = feature_engine or MarketFeatureEngine()
        self.context_engine = context_engine or MarketContextEngine()
        self.quality_validator = quality_validator or MarketDataQualityValidator()

    def build_historical_analysis(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
        minimum_history_candles: int = 21,
        maximum_feature_lookback_candles: int = 480,
        observations: Sequence[MarketObservation] = (),
        maximum_feature_snapshots: int | None = None,
    ) -> tuple[MarketAnalysis, ...]:
        """Create rolling feature snapshots from bounded, past-only candle windows.

        The bounded lookback prevents quadratic work and ensures each snapshot
        contains no observations later than its own feature timestamp. When
        requested, evenly spaced snapshot indices bound memory for large training
        histories without changing the underlying stored candle data.
        """
        if minimum_history_candles < 21:
            raise ValueError("At least 21 warm-up candles are required for current features.")
        if maximum_feature_lookback_candles < minimum_history_candles:
            raise ValueError("Maximum feature lookback cannot be shorter than warm-up history.")
        if maximum_feature_snapshots is not None and maximum_feature_snapshots < 1:
            raise ValueError("Maximum feature snapshot count must be positive.")
        selected_snapshot_indices: set[int] | None = None
        available_snapshot_count = max(0, len(candles) - minimum_history_candles + 1)
        if (
            maximum_feature_snapshots is not None
            and available_snapshot_count > maximum_feature_snapshots
        ):
            if maximum_feature_snapshots == 1:
                selected_snapshot_indices = {
                    minimum_history_candles + (available_snapshot_count - 1) // 2
                }
            else:
                selected_snapshot_indices = {
                    minimum_history_candles + round(
                        slot * (available_snapshot_count - 1)
                        / (maximum_feature_snapshots - 1)
                    )
                    for slot in range(maximum_feature_snapshots)
                }
        report = self.quality_validator.validate_candles(instrument, timeframe, candles)
        invalid_issues = tuple(
            issue for issue in report.issues
            if issue.severity == "error" and issue.code != "missing_intervals"
        )
        if _has_partial_candles(candles, timeframe):
            raise InvalidTrainingDataError(
                "Cannot build historical features from a series containing partial candles."
            )
        if invalid_issues:
            raise InvalidTrainingDataError(
                "Cannot build historical features from an invalid candle series."
            )

        ordered_observations = tuple(
            sorted(observations, key=lambda item: item.observed_at)
        )
        observation_times = tuple(item.observed_at for item in ordered_observations)
        output: list[MarketAnalysis] = []
        for index in range(minimum_history_candles, len(candles) + 1):
            if (
                selected_snapshot_indices is not None
                and index not in selected_snapshot_indices
            ):
                continue
            window_start = max(0, index - maximum_feature_lookback_candles)
            history = candles[window_start:index]
            assessment = self.corporate_action_catalogue.assess_window(
                instrument,
                history[0].open_time,
                history[-1].close_time,
            )
            if not assessment.eligible:
                self.corporate_action_diagnostics.record(
                    stage="feature_lookback",
                    instrument_key=instrument_identity(instrument),
                    horizon="feature_snapshot",
                    reason=assessment.reason or "corporate_action_rejected",
                )
                continue
            quality = self.quality_validator.validate_candles(
                instrument,
                timeframe,
                history,
            )
            # Technical indicators are candle-count based. Do not let a rolling
            # feature window silently span more wall-clock time than its lookback.
            if not quality.is_valid:
                self.corporate_action_diagnostics.record(
                    stage="feature_lookback",
                    instrument_key=instrument_identity(instrument),
                    horizon="feature_snapshot",
                    reason=(
                        "missing_candle_interval"
                        if quality.missing_intervals
                        else "invalid_candle_window"
                    ),
                )
                continue
            # Restrict provider observations to the same bounded candle lookback.
            # The bisect avoids scanning a 60,000-row history for every sampled
            # training snapshot while retaining strict point-in-time ordering.
            observation_start = bisect_left(
                observation_times, history[0].open_time
            )
            observation_end = bisect_right(
                observation_times, history[-1].close_time
            )
            point_in_time_observations = ordered_observations[
                observation_start:observation_end
            ]
            features = self.feature_engine.calculate(
                instrument, timeframe, history, observations=point_in_time_observations
            )
            context = self.context_engine.classify(features)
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
        *,
        include_directional_barrier_outcomes: bool = False,
    ) -> tuple[LabelledTrainingExample, ...]:
        features = tuple(PredictionFeatures.from_analysis(item) for item in analyses)
        examples = self.outcome_labeler.label_many(features, candles, horizon)
        if not include_directional_barrier_outcomes or not examples:
            return examples
        # Only rows with a validated terminal outcome proceed to the optional
        # first-passage labeler. This avoids counting the same rejected window
        # twice in exclusion diagnostics.
        labelled_features = tuple(example.features for example in examples)
        barrier_outcomes = self.outcome_labeler.label_many_directional_barriers(
            labelled_features,
            candles,
            horizon,
        )
        by_feature_time = {
            outcome.feature_as_of: outcome for outcome in barrier_outcomes
        }
        output: list[LabelledTrainingExample] = []
        for example in examples:
            barrier = by_feature_time.get(example.features.as_of)
            if barrier is None:
                raise InvalidTrainingDataError(
                    "Directional barrier labels do not cover the historical training rows."
                )
            output.append(replace(example, directional_barrier_outcome=barrier))
        return tuple(output)

    @staticmethod
    def sample_historical_analyses(
        analyses: Sequence[MarketAnalysis],
        horizon: PredictionHorizon,
        maximum_count: int,
    ) -> tuple[MarketAnalysis, ...]:
        """Bound one horizon's samples while keeping forward outcomes independent.

        The first pass keeps only feature timestamps at or after the previous
        retained outcome boundary, rounded up to the next candle close. The
        optional second pass uniformly thins that chronological set to the
        requested cap without class balancing.
        """
        if maximum_count < 1:
            raise ValueError("Maximum historical analysis count must be positive.")
        if not analyses:
            return ()
        non_overlapping: list[MarketAnalysis] = []
        previous_as_of: datetime | None = None
        timeframe_duration = _timeframe_duration(analyses[0].timeframe)
        horizon_bars = math.ceil(
            horizon.duration.total_seconds() / timeframe_duration.total_seconds()
        )
        minimum_gap = timeframe_duration * horizon_bars
        for analysis in analyses:
            as_of = analysis.features.as_of
            if previous_as_of is None or as_of - previous_as_of >= minimum_gap:
                non_overlapping.append(analysis)
                previous_as_of = as_of
        if len(non_overlapping) <= maximum_count:
            return tuple(non_overlapping)
        if maximum_count == 1:
            return (non_overlapping[len(non_overlapping) // 2],)
        selected_indices = (
            round(index * (len(non_overlapping) - 1) / (maximum_count - 1))
            for index in range(maximum_count)
        )
        return tuple(non_overlapping[index] for index in selected_indices)

    def create_walk_forward_split(
        self,
        examples: Sequence[LabelledTrainingExample],
        training_fraction: float = 0.70,
        validation_fraction: float = 0.15,
        embargo: timedelta = timedelta(0),
        instrument_holdout_fraction: float = 0.0,
        minimum_training_instruments: int = 1,
    ) -> WalkForwardSplit:
        """Split already non-overlapping examples into chronological partitions."""
        return self.dataset_splitter.split(
            examples,
            training_fraction=training_fraction,
            validation_fraction=validation_fraction,
            embargo=embargo,
            instrument_holdout_fraction=instrument_holdout_fraction,
            minimum_training_instruments=minimum_training_instruments,
        )

    def evaluate_forecasts(
        self,
        examples: Sequence[ForecastEvaluationExample],
    ) -> ForecastEvaluationMetrics:
        return self.forecast_evaluator.evaluate(examples)

    def train_candidate(
        self,
        split: WalkForwardSplit,
        *,
        model_id: str,
        model_version: str,
        included_feature_families: Sequence[str] | None = None,
    ) -> ModelTrainingCandidate:
        """Train from fit, calibrate on validation, and score the untouched test."""
        candidate = self.model_trainer.train_candidate(
            split,
            model_id=model_id,
            model_version=model_version,
            surge_label_configuration_fingerprint=(
                self.outcome_labeler.configuration_fingerprint
            ),
            market_feature_definition_version=_MARKET_FEATURE_DEFINITION_VERSION,
            included_feature_families=included_feature_families,
        )
        candidate_diagnostics = dict(candidate.calibration_diagnostics or {})
        candidate_diagnostics["corporate_action_catalogue"] = (
            self.corporate_action_catalogue.provenance_payload()
        )
        candidate_diagnostics["corporate_action_exclusions"] = (
            self.corporate_action_diagnostics.to_payload()
        )
        return replace(candidate, calibration_diagnostics=candidate_diagnostics)

    def run_feature_ablation_study(
        self,
        split: WalkForwardSplit,
        *,
        model_id_prefix: str,
        model_version: str,
    ) -> tuple[dict[str, object], ...]:
        """Compare fixed feature groups on the same purged chronological split.

        These are research-only candidates. They are never registered or promoted,
        and none of their results can alter the production candidate or trade policy.
        """
        if not model_id_prefix.strip() or not model_version.strip():
            raise ValueError("Feature-ablation model identity cannot be empty.")
        available_families = sorted({
            name.partition(".")[0]
            for example in split.training
            for name, value in example.features.additional_features.items()
            if value is not None
        })
        available = set(available_families)
        plan = (
            ("baseline", ()),
            ("price_structure", ("price_structure",)),
            ("spot_flow", ("spot_flow",)),
            ("spot_depth", ("spot_depth",)),
            ("volatility", ("volatility",)),
            (
                "all_market_features",
                ("price_structure", "spot_flow", "spot_depth", "volatility"),
            ),
        )
        results: list[dict[str, object]] = []
        for experiment_name, requested_families in plan:
            selected_families = tuple(
                family for family in requested_families if family in available
            )
            if requested_families and not selected_families:
                results.append({
                    "experiment": experiment_name,
                    "status": "skipped_no_features",
                    "included_feature_families": [],
                })
                continue
            try:
                candidate = self.model_trainer.train_candidate(
                    split,
                    model_id=f"{model_id_prefix}-{experiment_name}",
                    model_version=f"{model_version}-{experiment_name}",
                    surge_label_configuration_fingerprint=(
                        self.outcome_labeler.configuration_fingerprint
                    ),
                    market_feature_definition_version=(
                        _MARKET_FEATURE_DEFINITION_VERSION
                    ),
                    included_feature_families=selected_families,
                )
            except Exception as exc:
                results.append({
                    "experiment": experiment_name,
                    "status": "failed",
                    "included_feature_families": list(selected_families),
                    "error_type": type(exc).__name__,
                })
                continue

            metrics = candidate.test_metrics
            additional_names = tuple(
                name for name in candidate.artifact.feature_names
                if name.partition(".")[0] in selected_families
            )
            results.append({
                "experiment": experiment_name,
                "status": "completed",
                "included_feature_families": list(selected_families),
                "feature_count": len(candidate.artifact.feature_names),
                "additional_feature_count": len(additional_names),
                "additional_feature_names": list(additional_names),
                "training_sample_count": candidate.training_sample_count,
                "validation_sample_count": candidate.validation_sample_count,
                "test_sample_count": candidate.test_sample_count,
                "surge_positive_count": metrics.surge_positive_count,
                "surge_negative_count": metrics.surge_negative_count,
                "surge_probability_threshold": str(
                    metrics.surge_probability_threshold
                ),
                "surge_brier_score": str(metrics.surge_brier_score),
                "surge_brier_skill_score": (
                    str(metrics.surge_brier_skill_score)
                    if metrics.surge_brier_skill_score is not None else None
                ),
                "surge_log_loss": str(metrics.surge_log_loss),
                "surge_average_precision": (
                    str(metrics.surge_average_precision)
                    if metrics.surge_average_precision is not None else None
                ),
                "surge_precision_at_threshold": (
                    str(metrics.surge_precision)
                    if metrics.surge_precision is not None else None
                ),
                "surge_recall_at_threshold": (
                    str(metrics.surge_recall)
                    if metrics.surge_recall is not None else None
                ),
                "strategy_signal_count": metrics.strategy_signal_count,
                "strategy_gross_mean_return": (
                    str(metrics.strategy_gross_mean_return)
                    if metrics.strategy_gross_mean_return is not None else None
                ),
                "estimated_net_strategy_mean_return": (
                    str(metrics.estimated_net_strategy_mean_return)
                    if metrics.estimated_net_strategy_mean_return is not None else None
                ),
                "estimated_net_strategy_positive_rate": (
                    str(metrics.estimated_net_strategy_positive_rate)
                    if metrics.estimated_net_strategy_positive_rate is not None else None
                ),
                "test_rows_with_spread": metrics.test_rows_with_spread,
                "test_row_spread_coverage": str(metrics.test_row_spread_coverage),
                "selected_signals_with_spread": metrics.selected_signals_with_spread,
                "selected_signal_spread_coverage": str(
                    metrics.selected_signal_spread_coverage
                ),
                "early_surge_positive_count": metrics.early_surge_positive_count,
                "early_surge_prevalence": str(metrics.early_surge_prevalence),
                "early_surge_fraction_of_surges": (
                    str(metrics.early_surge_fraction_of_surges)
                    if metrics.early_surge_fraction_of_surges is not None else None
                ),
                "median_time_to_surge_seconds": (
                    str(metrics.median_time_to_surge_seconds)
                    if metrics.median_time_to_surge_seconds is not None else None
                ),
                "strategy_early_surge_count": metrics.strategy_early_surge_count,
                "strategy_early_surge_precision": (
                    str(metrics.strategy_early_surge_precision)
                    if metrics.strategy_early_surge_precision is not None else None
                ),
            })
        early_surge_plan = (
            ("early_surge_research_head", ()),
            ("early_surge_price_structure", ("price_structure",)),
            ("early_surge_spot_flow", ("spot_flow",)),
            ("early_surge_spot_depth", ("spot_depth",)),
            ("early_surge_volatility", ("volatility",)),
            (
                "early_surge_all_market_features",
                ("price_structure", "spot_flow", "spot_depth", "volatility"),
            ),
        )
        for experiment_name, requested_families in early_surge_plan:
            selected_families = tuple(
                family for family in requested_families if family in available
            )
            if requested_families and not selected_families:
                results.append({
                    "experiment": experiment_name,
                    "status": "skipped_no_features",
                    "included_feature_families": [],
                })
                continue
            try:
                early_surge_result = self.model_trainer.train_early_surge_research(
                    split,
                    included_feature_families=selected_families,
                )
            except Exception as exc:
                results.append({
                    "experiment": experiment_name,
                    "status": "failed",
                    "included_feature_families": list(selected_families),
                    "error_type": type(exc).__name__,
                })
            else:
                results.append({
                    **early_surge_result,
                    "experiment": experiment_name,
                    "included_feature_families": list(selected_families),
                })
        try:
            directional_barrier_result = (
                self.model_trainer.train_directional_barrier_research(
                    split,
                    included_feature_families=(),
                )
            )
        except Exception as exc:
            results.append({
                "experiment": "directional_barrier_research_head",
                "status": "failed",
                "error_type": type(exc).__name__,
            })
        else:
            results.append(directional_barrier_result)
        return tuple(results)

    def run_directional_barrier_walk_forward_study(
        self,
        examples: Sequence[LabelledTrainingExample],
        *,
        time_fold_count: int = 3,
        instrument_group_count: int = 3,
        minimum_training_instruments: int = 5,
        maximum_training_examples_per_fold: int = 4000,
        compare_terminal_direction_baseline: bool = False,
    ) -> dict[str, object]:
        """Run the opt-in multi-fold, unseen-instrument barrier research audit."""
        return self.model_trainer.evaluate_directional_barrier_walk_forward_research(
            examples,
            time_fold_count=time_fold_count,
            instrument_group_count=instrument_group_count,
            minimum_training_instruments=minimum_training_instruments,
            maximum_training_examples_per_fold=maximum_training_examples_per_fold,
            compare_terminal_direction_baseline=compare_terminal_direction_baseline,
            surge_label_configuration_fingerprint=(
                self.outcome_labeler.configuration_fingerprint
            ),
        )

    def build_and_train_candidate(
        self,
        instrument: Instrument,
        timeframe: str,
        candles: Sequence[Candle],
        horizon: PredictionHorizon,
        *,
        model_id: str,
        model_version: str,
        minimum_history_candles: int = 21,
        maximum_feature_lookback_candles: int = 100,
        training_fraction: float = 0.70,
        validation_fraction: float = 0.15,
        embargo: timedelta = timedelta(0),
    ) -> ModelTrainingCandidate:
        """Build a candidate after removing overlapping outcomes before splitting."""
        analyses = self.build_historical_analysis(
            instrument,
            timeframe,
            candles,
            minimum_history_candles=minimum_history_candles,
            maximum_feature_lookback_candles=maximum_feature_lookback_candles,
        )
        labelled = self.label_historical_examples(analyses, candles, horizon)
        # Match the scheduled trainer: one market's forward outcome candle path
        # must not be counted repeatedly across fit, calibration or held-out rows.
        non_overlapping, _ = TemporalDatasetSplitter.purge_overlapping_outcomes(
            labelled
        )
        split = self.create_walk_forward_split(
            non_overlapping,
            training_fraction=training_fraction,
            validation_fraction=validation_fraction,
            embargo=embargo,
        )
        return self.train_candidate(
            split,
            model_id=model_id,
            model_version=model_version,
        )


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
    market_quote_assets: tuple[str, ...] | None = None
    market_type: str = "crypto"
    timeframe: str = "5m"
    candle_history_limit: int = 1000
    minimum_history_candles: int = 21
    history_bootstrap_enabled: bool = False
    history_bootstrap_candles: int = 60000
    history_bootstrap_workers: int = 6
    # Retained for compatibility with older configuration files; background bootstrap
    # now drains all pending instruments with the worker limit above.
    history_bootstrap_instruments_per_cycle: int = 1
    maximum_instruments_per_cycle: int = 50
    maximum_orders_per_cycle: int = 5
    order_notional: Decimal = Decimal("50")
    cycle_interval_seconds: float = 60.0
    maximum_ticker_age_seconds: float = 5.0
    protective_exit_check_interval_seconds: float = 5.0
    stop_loss_fraction: Decimal | None = Decimal("0.06")
    take_profit_fraction: Decimal | None = None
    trailing_activation_fraction: Decimal | None = Decimal("0.05")
    trailing_distance_fraction: Decimal | None = Decimal("0.02")
    database_path: str = "data/application.sqlite3"
    prediction_horizons: tuple[PredictionHorizon, ...] = _DEFAULT_PREDICTION_HORIZONS
    exchange_id: str | None = None

    def __post_init__(self) -> None:
        quote = self.quote_asset.strip().upper()
        market = self.market_type.strip().lower()
        timeframe = self.timeframe.strip()
        if not quote:
            raise ValueError("application quote_asset cannot be empty.")
        if self.market_quote_assets is not None:
            quote_assets = tuple(item.strip().upper() for item in self.market_quote_assets)
            if any(not item or not item.isalnum() for item in quote_assets):
                raise ValueError("market_quote_assets must contain alphanumeric quote codes.")
            if len(quote_assets) != len(set(quote_assets)):
                raise ValueError("market_quote_assets cannot contain duplicates.")
            object.__setattr__(self, "market_quote_assets", quote_assets)
        if not market:
            raise ValueError("application market_type cannot be empty.")
        timeframe_duration = _timeframe_duration(timeframe)
        timeframe_seconds = timeframe_duration.total_seconds()
        for horizon in self.prediction_horizons:
            if horizon.duration.total_seconds() % timeframe_seconds != 0:
                raise ValueError(
                    f"Prediction horizon {horizon.name!r} must be an exact "
                    f"multiple of the {timeframe} candle interval."
                )
        if self.minimum_history_candles < 21:
            raise ValueError("application minimum history must be at least 21 candles.")
        if self.candle_history_limit < self.minimum_history_candles:
            raise ValueError("application candle history is shorter than minimum history.")
        if self.history_bootstrap_candles < self.minimum_history_candles:
            raise ValueError("history bootstrap candle target is shorter than minimum history.")
        if not 1 <= self.history_bootstrap_workers <= 32:
            raise ValueError("history bootstrap workers must be between 1 and 32.")
        if self.history_bootstrap_instruments_per_cycle < 1:
            raise ValueError("history bootstrap instruments per cycle must be positive.")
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
        if (
            not math.isfinite(self.protective_exit_check_interval_seconds)
            or not 1.0 <= self.protective_exit_check_interval_seconds <= 60.0
        ):
            raise ValueError(
                "protective_exit_check_interval_seconds must be between 1 and 60."
            )
        for name, value in (
            ("stop_loss_fraction", self.stop_loss_fraction),
            ("take_profit_fraction", self.take_profit_fraction),
            ("trailing_activation_fraction", self.trailing_activation_fraction),
            ("trailing_distance_fraction", self.trailing_distance_fraction),
        ):
            if value is not None:
                _finite_decimal(value, name)
                if value <= _ZERO or value >= _ONE:
                    raise ValueError(f"{name} must be greater than zero and less than one.")
        if (self.trailing_activation_fraction is None) != (
            self.trailing_distance_fraction is None
        ):
            raise ValueError(
                "Trailing activation and trailing distance fractions must be configured together."
            )
        if (
            self.stop_loss_fraction is None
            and self.take_profit_fraction is None
            and self.trailing_activation_fraction is None
        ):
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
        bootstrap_enabled_text = environ.get(
            "APP_HISTORY_BOOTSTRAP_ENABLED",
            "true",
        ).strip().lower()
        if bootstrap_enabled_text not in {"true", "false"}:
            raise ValueError("APP_HISTORY_BOOTSTRAP_ENABLED must be true or false.")
        try:
            order_notional = Decimal(environ.get("APP_PAPER_ORDER_NOTIONAL", "50"))
            cycle_interval = float(environ.get("APP_CYCLE_INTERVAL_SECONDS", "60"))
            ticker_age = float(environ.get("APP_MAX_TICKER_AGE_SECONDS", "5"))
            protective_exit_interval = float(
                environ.get("APP_PROTECTIVE_EXIT_CHECK_INTERVAL_SECONDS", "5")
            )
            stop_text = environ.get("APP_STOP_LOSS_FRACTION", "0.06").strip()
            take_profit_text = environ.get("APP_TAKE_PROFIT_FRACTION", "").strip()
            trailing_activation_text = environ.get(
                "APP_TRAILING_ACTIVATION_FRACTION", "0.05"
            ).strip()
            trailing_distance_text = environ.get(
                "APP_TRAILING_DISTANCE_FRACTION", "0.02"
            ).strip()
            stop_loss_fraction = Decimal(stop_text) if stop_text else None
            take_profit_fraction = Decimal(take_profit_text) if take_profit_text else None
            trailing_activation_fraction = (
                Decimal(trailing_activation_text) if trailing_activation_text else None
            )
            trailing_distance_fraction = (
                Decimal(trailing_distance_text) if trailing_distance_text else None
            )
            history_limit = int(environ.get("APP_CANDLE_HISTORY_LIMIT", "1000"))
            minimum_history = int(environ.get("APP_MINIMUM_HISTORY_CANDLES", "21"))
            instruments_per_cycle = int(environ.get("APP_MAX_INSTRUMENTS_PER_CYCLE", "50"))
            orders_per_cycle = int(environ.get("APP_MAX_ORDERS_PER_CYCLE", "5"))
            bootstrap_candles = int(environ.get("APP_HISTORY_BOOTSTRAP_CANDLES", "60000"))
            bootstrap_workers = int(environ.get("APP_HISTORY_BOOTSTRAP_WORKERS", "6"))
            bootstrap_batch = int(
                environ.get("APP_HISTORY_BOOTSTRAP_INSTRUMENTS_PER_CYCLE", "1")
            )
            quote_filter = environ.get("APP_MARKET_QUOTE_ASSETS", "").strip()
            prediction_horizons_text = environ.get(
                "APP_PREDICTION_HORIZONS", ""
            ).strip()
        except (ValueError, ArithmeticError) as exc:
            message = "Application environment contains an invalid numeric setting."
            raise ValueError(message) from exc

        return cls(
            quote_asset=environ.get("APP_QUOTE_ASSET", "USDT"),
            market_quote_assets=(
                () if quote_filter == "*" else
                tuple(item.strip() for item in quote_filter.split(",") if item.strip())
                if quote_filter else None
            ),
            market_type=environ.get("APP_MARKET_TYPE", "crypto"),
            timeframe=environ.get("APP_TIMEFRAME", "5m"),
            candle_history_limit=history_limit,
            minimum_history_candles=minimum_history,
            history_bootstrap_enabled=bootstrap_enabled_text == "true",
            history_bootstrap_candles=bootstrap_candles,
            history_bootstrap_workers=bootstrap_workers,
            history_bootstrap_instruments_per_cycle=bootstrap_batch,
            maximum_instruments_per_cycle=instruments_per_cycle,
            maximum_orders_per_cycle=orders_per_cycle,
            order_notional=order_notional,
            cycle_interval_seconds=cycle_interval,
            maximum_ticker_age_seconds=ticker_age,
            protective_exit_check_interval_seconds=protective_exit_interval,
            stop_loss_fraction=stop_loss_fraction,
            take_profit_fraction=take_profit_fraction,
            trailing_activation_fraction=trailing_activation_fraction,
            trailing_distance_fraction=trailing_distance_fraction,
            database_path=environ.get(
                "APP_DATABASE_PATH",
                "data/application.sqlite3",
            ),
            prediction_horizons=(
                _parse_prediction_horizons(prediction_horizons_text)
                if prediction_horizons_text
                else _DEFAULT_PREDICTION_HORIZONS
            ),
            exchange_id=environ.get("APP_EXCHANGE_ID") or None,
        )


def _runtime_prediction_config(config: ApplicationRuntimeConfig) -> PredictionConfig:
    """Allow a completed base candle to remain usable until the next cycle."""
    timeframe_seconds = _timeframe_duration(config.timeframe).total_seconds()
    maximum_age = max(120.0, timeframe_seconds + config.cycle_interval_seconds)
    return PredictionConfig(maximum_feature_age_seconds=maximum_age)


@dataclass(frozen=True, slots=True)
class ModelTrainingRuntimeConfig:
    """Resource-bounded, retryable scheduled training configuration."""

    enabled: bool = True
    interval_seconds: float = 86400.0
    retry_interval_seconds: float = 3600.0
    history_candle_limit: int = 60000
    # Zero means every instrument in the current discovered training universe.
    # Positive values opt into a rotating per-run cap for constrained hosts.
    maximum_instruments_per_run: int = 0
    # Bounded parallel data preparation; each worker owns one instrument history.
    maximum_concurrent_instruments: int = 4
    # Target upper bound for final fit rows per horizon. This also determines
    # the baseline pre-split feature-snapshot budget.
    maximum_examples_per_horizon: int = 30000
    # Densify the uniformly spaced pre-split snapshot grid without raising the
    # final fit-row cap. Calibration and test partitions retain natural prevalence.
    historical_snapshot_multiplier: int = 1
    maximum_observations_per_instrument: int = 5000
    minimum_labelled_examples: int = 1000
    instrument_holdout_fraction: float = 0.20
    minimum_feature_history: int = 21
    maximum_feature_lookback: int = 480
    training_fraction: float = 0.70
    validation_fraction: float = 0.15
    embargo_seconds: float = 0.0
    training_epochs: int = 100
    minimum_training_samples: int = 60
    minimum_calibration_samples: int = 20
    promotion_policy: ModelPromotionPolicy = ModelPromotionPolicy()
    feature_ablation_enabled: bool = False
    feature_ablation_max_horizons: int = 1
    directional_barrier_walk_forward_enabled: bool = False
    directional_barrier_walk_forward_time_folds: int = 3
    directional_barrier_walk_forward_instrument_groups: int = 3
    directional_barrier_walk_forward_max_training_examples: int = 4000
    directional_barrier_compare_terminal_direction: bool = False

    def __post_init__(self) -> None:
        for name, value in (
            ("interval_seconds", self.interval_seconds),
            ("retry_interval_seconds", self.retry_interval_seconds),
        ):
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive.")
        if self.history_candle_limit < self.minimum_feature_history:
            raise ValueError("Training candle history is shorter than feature warm-up.")
        if self.maximum_instruments_per_run < 0:
            raise ValueError(
                "Training instrument cap must be zero (all discovered) or positive."
            )
        if not 1 <= self.maximum_concurrent_instruments <= 8:
            raise ValueError("Training workers must be between 1 and 8.")
        if not 1 <= self.maximum_observations_per_instrument <= 200_000:
            raise ValueError("Training observation limit must be between 1 and 200000.")
        if self.maximum_examples_per_horizon < self.minimum_labelled_examples:
            raise ValueError("Maximum training examples cannot be below the minimum label count.")
        if (
            isinstance(self.historical_snapshot_multiplier, bool)
            or not isinstance(self.historical_snapshot_multiplier, int)
            or not 1 <= self.historical_snapshot_multiplier <= 4
        ):
            raise ValueError("Historical snapshot multiplier must be an integer between 1 and 4.")
        if self.minimum_feature_history < 21:
            raise ValueError("Training feature warm-up must be at least 21 candles.")
        if self.maximum_feature_lookback < self.minimum_feature_history:
            raise ValueError("Training feature lookback cannot be below warm-up history.")
        if not 0 < self.training_fraction < 1:
            raise ValueError("Training fraction must be between zero and one.")
        if (
            not math.isfinite(self.instrument_holdout_fraction)
            or self.instrument_holdout_fraction < 0
            or self.instrument_holdout_fraction >= 1
        ):
            raise ValueError("Instrument holdout fraction must be finite and in [0, 1).")
        if not 0 < self.validation_fraction < 1:
            raise ValueError("Validation fraction must be between zero and one.")
        if self.training_fraction + self.validation_fraction >= 1:
            raise ValueError("Training and validation fractions must leave a test partition.")
        if self.minimum_training_samples < 10 or self.minimum_calibration_samples < 10:
            raise ValueError("Training and calibration minima must each be at least ten.")
        remaining_time_fraction = 1.0 - self.training_fraction - self.validation_fraction
        fit_instrument_fraction = 1.0 - self.instrument_holdout_fraction
        test_instrument_fraction = (
            self.instrument_holdout_fraction
            if self.instrument_holdout_fraction > 0
            else 1.0
        )
        minimum_required_examples = max(
            math.ceil(
                self.minimum_training_samples
                / (fit_instrument_fraction * self.training_fraction)
            ),
            math.ceil(
                self.minimum_calibration_samples
                / (fit_instrument_fraction * self.validation_fraction)
            ),
            math.ceil(
                self.promotion_policy.minimum_test_samples
                / (test_instrument_fraction * remaining_time_fraction)
            ),
        )
        if self.minimum_labelled_examples < minimum_required_examples:
            raise ValueError(
                "Minimum labelled examples cannot satisfy the configured split fractions "
                "and promotion sample minimum."
            )
        if not math.isfinite(self.embargo_seconds) or self.embargo_seconds < 0:
            raise ValueError("Training embargo must be finite and non-negative.")
        if self.training_epochs < 1:
            raise ValueError("Training epochs must be positive.")
        if not 1 <= self.feature_ablation_max_horizons <= 8:
            raise ValueError("Feature-ablation horizon limit must be between 1 and 8.")
        if (
            not isinstance(self.directional_barrier_walk_forward_enabled, bool)
            or (self.directional_barrier_walk_forward_enabled
                and not self.feature_ablation_enabled)
        ):
            raise ValueError(
                "Directional barrier walk-forward research requires feature ablation."
            )
        if not 2 <= self.directional_barrier_walk_forward_time_folds <= 5:
            raise ValueError(
                "Directional barrier time folds must be between 2 and 5."
            )
        if not 2 <= self.directional_barrier_walk_forward_instrument_groups <= 5:
            raise ValueError(
                "Directional barrier instrument groups must be between 2 and 5."
            )
        if (
            self.directional_barrier_walk_forward_time_folds
            * self.directional_barrier_walk_forward_instrument_groups > 15
        ):
            raise ValueError(
                "Directional barrier walk-forward study is capped at 15 folds."
            )
        if self.directional_barrier_walk_forward_max_training_examples < (
            self.minimum_training_samples
        ):
            raise ValueError(
                "Directional barrier walk-forward training cap cannot be below "
                "the model training minimum."
            )
        if (
            not isinstance(self.directional_barrier_compare_terminal_direction, bool)
            or (
                self.directional_barrier_compare_terminal_direction
                and not self.directional_barrier_walk_forward_enabled
            )
        ):
            raise ValueError(
                "Terminal-direction comparison requires directional barrier walk-forward research."
            )

    def maximum_feature_snapshots_per_instrument(self, instrument_count: int) -> int:
        """Return the bounded pre-split snapshot budget for each instrument.

        The multiplier increases the density of the common chronological sample
        used by fit, calibration, audit and held-out partitions. It does not
        change the separate post-split fit-row cap or balance any class.
        """
        if instrument_count < 1:
            raise ValueError("At least one instrument is required for a snapshot budget.")
        fit_instrument_fraction = (
            1.0 - self.instrument_holdout_fraction
            if self.instrument_holdout_fraction > 0
            else 1.0
        )
        fit_dataset_fraction = fit_instrument_fraction * self.training_fraction
        return max(
            1,
            math.ceil(
                self.maximum_examples_per_horizon
                * self.historical_snapshot_multiplier
                / (instrument_count * fit_dataset_fraction)
            ),
        )

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> ModelTrainingRuntimeConfig:
        """Build scheduled training controls from environment variables."""
        enabled_text = environ.get("APP_MODEL_TRAINING_ENABLED", "true").strip().lower()
        if enabled_text not in {"true", "false"}:
            raise ValueError("APP_MODEL_TRAINING_ENABLED must be true or false.")
        ablation_enabled_text = environ.get(
            "APP_MODEL_FEATURE_ABLATION_ENABLED", "false"
        ).strip().lower()
        if ablation_enabled_text not in {"true", "false"}:
            raise ValueError(
                "APP_MODEL_FEATURE_ABLATION_ENABLED must be true or false."
            )
        barrier_walk_forward_text = environ.get(
            "APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED", "false"
        ).strip().lower()
        if barrier_walk_forward_text not in {"true", "false"}:
            raise ValueError(
                "APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED must be true or false."
            )
        terminal_compare_text = environ.get(
            "APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION", "false"
        ).strip().lower()
        if terminal_compare_text not in {"true", "false"}:
            raise ValueError(
                "APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION must be true or false."
            )
        try:
            return cls(
                enabled=enabled_text == "true",
                feature_ablation_enabled=ablation_enabled_text == "true",
                feature_ablation_max_horizons=int(
                    environ.get("APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS", "1")
                ),
                directional_barrier_walk_forward_enabled=(
                    barrier_walk_forward_text == "true"
                ),
                directional_barrier_walk_forward_time_folds=int(
                    environ.get("APP_MODEL_DIRECTIONAL_BARRIER_TIME_FOLDS", "3")
                ),
                directional_barrier_walk_forward_instrument_groups=int(
                    environ.get("APP_MODEL_DIRECTIONAL_BARRIER_INSTRUMENT_GROUPS", "3")
                ),
                directional_barrier_walk_forward_max_training_examples=int(
                    environ.get("APP_MODEL_DIRECTIONAL_BARRIER_MAX_TRAINING_EXAMPLES", "4000")
                ),
                directional_barrier_compare_terminal_direction=(
                    terminal_compare_text == "true"
                ),
                interval_seconds=float(
                    environ.get("APP_MODEL_TRAINING_INTERVAL_SECONDS", "86400")
                ),
                retry_interval_seconds=float(
                    environ.get("APP_MODEL_TRAINING_RETRY_SECONDS", "3600")
                ),
                history_candle_limit=int(
                    environ.get("APP_MODEL_TRAINING_HISTORY_CANDLE_LIMIT", "60000")
                ),
                maximum_instruments_per_run=int(
                    environ.get("APP_MODEL_TRAINING_MAX_INSTRUMENTS", "0")
                ),
                maximum_concurrent_instruments=int(
                    environ.get("APP_MODEL_TRAINING_WORKERS", "4")
                ),
                maximum_examples_per_horizon=int(
                    environ.get("APP_MODEL_TRAINING_MAX_EXAMPLES", "30000")
                ),
                historical_snapshot_multiplier=int(
                    environ.get("APP_MODEL_TRAINING_SNAPSHOT_MULTIPLIER", "1")
                ),
                maximum_observations_per_instrument=int(
                    environ.get("APP_MODEL_TRAINING_MAX_OBSERVATIONS", "5000")
                ),
                minimum_labelled_examples=int(
                    environ.get("APP_MODEL_TRAINING_MIN_LABELLED", "1000")
                ),
                instrument_holdout_fraction=float(
                    environ.get("APP_MODEL_INSTRUMENT_HOLDOUT_FRACTION", "0.20")
                ),
                minimum_feature_history=int(
                    environ.get("APP_MODEL_TRAINING_MINIMUM_HISTORY", "21")
                ),
                maximum_feature_lookback=int(
                    environ.get("APP_MODEL_TRAINING_MAXIMUM_LOOKBACK", "480")
                ),
                training_fraction=float(
                    environ.get("APP_MODEL_TRAINING_FRACTION", "0.70")
                ),
                validation_fraction=float(
                    environ.get("APP_MODEL_VALIDATION_FRACTION", "0.15")
                ),
                embargo_seconds=float(
                    environ.get("APP_MODEL_TRAINING_EMBARGO_SECONDS", "0")
                ),
                training_epochs=int(
                    environ.get("APP_MODEL_TRAINING_EPOCHS", "100")
                ),
                minimum_training_samples=int(
                    environ.get("APP_MODEL_MINIMUM_TRAINING_SAMPLES", "60")
                ),
                minimum_calibration_samples=int(
                    environ.get("APP_MODEL_MINIMUM_CALIBRATION_SAMPLES", "20")
                ),
                promotion_policy=ModelPromotionPolicy(
                    minimum_calibration_class_samples=int(
                        environ.get("APP_MODEL_MINIMUM_CALIBRATION_CLASS_SAMPLES", "5")
                    ),
                    maximum_calibration_ece=Decimal(
                        environ.get("APP_MODEL_MAXIMUM_CALIBRATION_ECE", "0.20")
                    ),
                ),
            )
        except (ValueError, ArithmeticError) as exc:
            raise ValueError("Model-training environment has an invalid numeric setting.") from exc


@dataclass(frozen=True, slots=True)
class ModelTrainingCycleSummary:
    """Safe outcome summary for one scheduled training attempt."""

    training_id: str
    status: str
    started_at: datetime
    completed_at: datetime
    instruments_considered: int
    instruments_with_history: int
    labelled_examples_by_horizon: tuple[tuple[str, int], ...]
    candidates_registered: int
    models_promoted: int
    rejections: tuple[str, ...] = ()
    issues: tuple[str, ...] = ()
    non_overlapping_examples_by_horizon: tuple[tuple[str, int], ...] = ()
    overlapping_outcome_windows_purged_by_horizon: tuple[tuple[str, int], ...] = ()
    feature_ablation_enabled: bool = False
    feature_ablation_horizons_run: int = 0
    feature_ablation_results: tuple[dict[str, object], ...] = ()
    calibration_diagnostics_by_horizon: tuple[tuple[str, dict[str, object]], ...] = ()
    corporate_action_catalogue_provenance: dict[str, object] | None = None
    corporate_action_exclusion_diagnostics: dict[str, object] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "started_at", _aware(self.started_at, "training started_at"))
        object.__setattr__(self, "completed_at", _aware(self.completed_at, "training completed_at"))
        if self.completed_at < self.started_at:
            raise ValueError("Training completion cannot precede its start.")
        if self.status not in {
            "promoted",
            "partial_promotion",
            "candidate_rejected",
            "insufficient_history",
            "insufficient_labels",
            "failed",
        }:
            raise ValueError("Scheduled training status is unsupported.")
        for value in (
            self.instruments_considered,
            self.instruments_with_history,
            self.candidates_registered,
            self.models_promoted,
        ):
            if value < 0:
                raise ValueError("Scheduled training counts cannot be negative.")
        if self.models_promoted > self.candidates_registered:
            raise ValueError("Promoted model count cannot exceed registered candidates.")

    def to_payload(self) -> dict[str, object]:
        return {
            "training_id": self.training_id,
            "status": self.status,
            "surge_label_version": 5,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat(),
            "instruments_considered": self.instruments_considered,
            "instruments_with_history": self.instruments_with_history,
            "labelled_examples_by_horizon": {
                name: count for name, count in self.labelled_examples_by_horizon
            },
            "non_overlapping_examples_by_horizon": {
                name: count for name, count in self.non_overlapping_examples_by_horizon
            },
            "overlapping_outcome_windows_purged_by_horizon": {
                name: count
                for name, count in self.overlapping_outcome_windows_purged_by_horizon
            },
            "candidates_registered": self.candidates_registered,
            "models_promoted": self.models_promoted,
            "rejections": list(self.rejections),
            "issues": list(self.issues),
            "feature_ablation_enabled": self.feature_ablation_enabled,
            "feature_ablation_horizons_run": self.feature_ablation_horizons_run,
            "feature_ablation_results": [
                dict(item) for item in self.feature_ablation_results
            ],
            "calibration_diagnostics_by_horizon": {
                name: dict(diagnostics)
                for name, diagnostics in self.calibration_diagnostics_by_horizon
            },
            "corporate_action_catalogue": (
                dict(self.corporate_action_catalogue_provenance)
                if self.corporate_action_catalogue_provenance is not None
                else None
            ),
            "corporate_action_exclusions": (
                dict(self.corporate_action_exclusion_diagnostics)
                if self.corporate_action_exclusion_diagnostics is not None
                else None
            ),
        }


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


def _application_datetime(value: int | None) -> datetime | None:
    return datetime.fromtimestamp(value / 1000, tz=UTC) if value is not None else None


def _estimate_round_trip_cost(
    ticker: MarketTicker,
    fee_rate: Decimal,
    slippage_basis_points: Decimal,
) -> Decimal | None:
    """Estimate observable spread plus two-sided fee and slippage costs.

    A missing, locked or crossed bid/ask produces no estimate and therefore forces the
    AI decision engine to abstain. The cost is a fraction, not a percentage.
    """
    if ticker.bid_price is None or ticker.ask_price is None:
        return None
    if ticker.bid_price <= _ZERO or ticker.ask_price <= ticker.bid_price:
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
    """Real runtime status suitable for the local dashboard/API."""

    scheduler_running: bool
    model_ready: bool
    last_cycle: ApplicationCycleSummary | None
    quote_asset: str
    protective_exit_monitor_running: bool = False
    protective_exit_monitor_interval_seconds: float = 0.0
    protective_exit_monitor_checks: int = 0
    protective_exit_monitor_errors: int = 0
    protective_exit_monitor_last_checked_at: datetime | None = None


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
            self._connection.execute("PRAGMA foreign_keys = ON")
            verify_sqlite_startup_connection(self._connection, "application audit store")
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

    def get_state_value(self, key: str) -> str | None:
        if not key.strip():
            raise ValueError("Application state key cannot be empty.")
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                "SELECT state_value FROM application_state WHERE state_key = ?",
                (key,),
            ).fetchone()
        return str(row["state_value"]) if row is not None else None

    def set_state_value(self, key: str, value: str, updated_at: datetime) -> None:
        if not key.strip():
            raise ValueError("Application state key cannot be empty.")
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
                        (key, value, _application_milliseconds(updated_at, "updated_at")),
                    )
            except sqlite3.Error as exc:
                raise LearningApplicationError("Could not persist application state.") from exc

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

    def decision_diagnostics(self, cycle_id: str) -> dict[str, object]:
        """Summarise every decision from one cycle without truncating to dashboard limits."""
        if not cycle_id.strip():
            raise ValueError("Decision diagnostics cycle ID cannot be empty.")
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                """
                SELECT horizon_name, direction, reasons_json, model_id, model_version
                FROM application_decisions
                WHERE cycle_id = ?
                ORDER BY horizon_name, assessed_at_ms
                """,
                (cycle_id,),
            ).fetchall()

        counts_by_horizon: dict[str, dict[str, int]] = {}
        reasons_by_horizon: dict[str, Counter[str]] = {}
        models_by_horizon: dict[str, dict[str, dict[str, object]]] = {}
        total_no_trade = 0
        total_directional = 0

        for row in rows:
            horizon_name = str(row["horizon_name"])
            direction = str(row["direction"])
            counts = counts_by_horizon.setdefault(
                horizon_name,
                {"decision_count": 0, "no_trade_count": 0, "directional_count": 0},
            )
            counts["decision_count"] += 1

            try:
                parsed_reasons = json.loads(str(row["reasons_json"]))
            except json.JSONDecodeError:
                parsed_reasons = ["invalid_reasons_json"]
            reasons = (
                tuple(item for item in parsed_reasons if isinstance(item, str))
                if isinstance(parsed_reasons, list)
                else ("invalid_reasons_json",)
            )

            if direction == TradeDirection.NO_TRADE.value:
                counts["no_trade_count"] += 1
                total_no_trade += 1
                reason_counts = reasons_by_horizon.setdefault(horizon_name, Counter())
                for reason in reasons:
                    if reason != "paper_experimental_candidate_model":
                        reason_counts[reason] += 1
            else:
                counts["directional_count"] += 1
                total_directional += 1

            model_id = row["model_id"]
            if model_id is not None:
                model_version = (
                    str(row["model_version"]) if row["model_version"] is not None else None
                )
                model_key = f"{model_id}@{model_version or 'unknown'}"
                model_usage = models_by_horizon.setdefault(horizon_name, {})
                model_counts = model_usage.setdefault(
                    model_key,
                    {
                        "model_id": str(model_id),
                        "model_version": model_version,
                        "decision_count": 0,
                        "candidate_decision_count": 0,
                    },
                )
                decision_count = model_counts["decision_count"]
                candidate_decision_count = model_counts["candidate_decision_count"]
                if not isinstance(decision_count, int) or isinstance(decision_count, bool):
                    raise RuntimeError("Decision diagnostic count is not an integer.")
                if (
                    not isinstance(candidate_decision_count, int)
                    or isinstance(candidate_decision_count, bool)
                ):
                    raise RuntimeError("Candidate diagnostic count is not an integer.")
                model_counts["decision_count"] = decision_count + 1
                if "paper_experimental_candidate_model" in reasons:
                    model_counts["candidate_decision_count"] = (
                        candidate_decision_count + 1
                    )

        horizon_payload: dict[str, dict[str, object]] = {}
        for horizon_name, counts in counts_by_horizon.items():
            model_usage = models_by_horizon.get(horizon_name, {})
            horizon_payload[horizon_name] = {
                **counts,
                "no_trade_reasons": dict(sorted(
                    reasons_by_horizon.get(horizon_name, Counter()).items()
                )),
                "model_usage": [
                    model_usage[key]
                    for key in sorted(model_usage)
                ],
            }

        return {
            "cycle_id": cycle_id,
            "decision_count": len(rows),
            "no_trade_count": total_no_trade,
            "directional_count": total_directional,
            "horizons": horizon_payload,
        }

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
        learning_module: LearningApplicationModule | None = None,
        model_registry: SQLiteModelRegistry | None = None,
        model_training_config: ModelTrainingRuntimeConfig | None = None,
    ) -> None:
        self.market = market
        self.trading = trading
        self.prediction = prediction
        self.learning_module = learning_module
        self.model_registry = model_registry
        self.model_training_config = model_training_config
        self._training_lock = asyncio.Lock()
        self._protective_exit_lock = asyncio.Lock()
        self._protective_exit_monitor_task: asyncio.Task[None] | None = None
        self._protective_exit_monitor_checks = 0
        self._protective_exit_monitor_errors = 0
        self._protective_exit_monitor_last_checked_at: datetime | None = None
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
        self._event_loop: asyncio.AbstractEventLoop | None = None
        self._stop_lock = threading.Lock()
        self._stop_requested = False
        self._closed = False
        self._stop_event = asyncio.Event()
        self._history_bootstrap_stop_event = asyncio.Event()
        self._history_bootstrap_task: asyncio.Task[int] | None = None
        self._training_task: asyncio.Task[None] | None = None
        self._last_discovered_instruments: tuple[Instrument, ...] = ()
        self._spot_microstructure_capture_task: asyncio.Task[None] | None = None
        self._spot_quote_snapshot_capture_task: asyncio.Task[None] | None = None
        quote_capture_enabled = bool(getattr(
            getattr(self.market, "config", None),
            "spot_quote_snapshot_capture_enabled",
            False,
        ))
        self._spot_quote_snapshot_capture_status: dict[str, object] = {
            "status": "waiting_for_first_capture" if quote_capture_enabled else "disabled",
            "last_attempt_at": None,
            "last_success_at": None,
            "last_error_type": None,
            "last_result": None,
        }
        self._last_cycle = self.store.latest_cycle()

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def training_task_running(self) -> bool:
        """Whether a training coroutine is actually active in this process."""
        task = self._training_task
        return task is not None and not task.done()

    def request_training_now(self) -> dict[str, object]:
        """Queue a manual training run on the application's existing event loop."""
        loop = self._event_loop
        if not self._running or loop is None or loop.is_closed():
            return {
                "status": "unavailable",
                "message": "The application scheduler is not running.",
            }
        coroutine = self._queue_manual_training()
        try:
            future = asyncio.run_coroutine_threadsafe(coroutine, loop)
        except RuntimeError as exc:
            coroutine.close()
            return {
                "status": "unavailable",
                "message": f"Could not queue manual training ({type(exc).__name__}).",
            }
        try:
            return future.result(timeout=5.0)
        except TimeoutError:
            future.cancel()
            return {
                "status": "unavailable",
                "message": "The application did not accept the training request in time.",
            }
        except Exception as exc:
            self.logger.exception("Could not queue manual model training.")
            return {
                "status": "unavailable",
                "message": f"Could not queue manual training ({type(exc).__name__}).",
            }

    async def _queue_manual_training(self) -> dict[str, object]:
        """Queue one forced training attempt without waiting for the retry interval."""
        if not self._running:
            return {
                "status": "unavailable",
                "message": "The application scheduler is not running.",
            }
        config = self.model_training_config
        if (
            config is None
            or not config.enabled
            or self.learning_module is None
            or self.model_registry is None
        ):
            return {
                "status": "disabled",
                "message": "Model training is not enabled or fully configured.",
            }
        if self.training_task_running:
            return {
                "status": "already_running",
                "message": "A model training task is already active.",
            }

        cycle_id = f"manual-training-{uuid4().hex}"
        self.logger.info(
            "Manual model training requested; starting immediately and bypassing "
            "the scheduled retry interval."
        )
        self._training_task = asyncio.create_task(
            self._run_manual_training_background(cycle_id),
            name="manual-model-training",
        )
        return {
            "status": "started",
            "message": "Manual model training has been queued.",
            "cycle_id": cycle_id,
        }

    @property
    def model_ready(self) -> bool:
        if self.prediction is None:
            return False
        return bool(getattr(self.prediction.model, "calibrated", True))

    def load_active_model(
        self,
        registry: SQLiteModelRegistry,
        horizon_name: str,
        prediction_config: PredictionConfig | None = None,
        decision_policy: DecisionPolicy | None = None,
    ) -> bool:
        """Load a calibrated active registry model for a configured horizon."""
        self._ensure_open()
        if not any(horizon.name == horizon_name for horizon in self.config.prediction_horizons):
            raise ValueError("Active model horizon is not configured for this application.")
        model = registry.get_active_model(horizon_name)
        expected_label_fingerprint = (
            self.learning_module.outcome_labeler.configuration_fingerprint
            if self.learning_module is not None
            else _DEFAULT_SURGE_LABEL_CONFIGURATION_FINGERPRINT
        )
        if (
            model is None
            or not model.calibrated
            or getattr(model, "surge_label_configuration_fingerprint", "")
            != expected_label_fingerprint
            or getattr(model, "surge_label_version", 0) != 5
            or getattr(model, "calibration_method_version", 1)
            != _CALIBRATION_METHOD_VERSION
            or getattr(model, "outcome_sampling_method_version", 1)
            != _OUTCOME_SAMPLING_METHOD_VERSION
            or getattr(model, "feature_schema_version", 1) != _FEATURE_SCHEMA_VERSION
            or getattr(model, "market_feature_definition_version", 1)
            != _MARKET_FEATURE_DEFINITION_VERSION
            or getattr(model, "timeframe", "1m") != self.config.timeframe
        ):
            return False
        self.prediction = AIPredictionDecisionModule(
            model=RegistryPredictionModel(
                registry,
                self.config.prediction_horizons,
                surge_label_configuration_fingerprint=expected_label_fingerprint,
                timeframe=self.config.timeframe,
            ),
            config=prediction_config or _runtime_prediction_config(self.config),
            decision_policy=decision_policy or DecisionPolicy(signal_mode="surge_only"),
            clock=self.clock,
        )
        return self.model_ready

    def _history_bootstrap_marker_key(
        self,
        scope: str,
        instrument: Instrument,
    ) -> str:
        return (
            f"history-bootstrap:complete:{scope}:"
            f"{_application_instrument_key(instrument)}"
        )

    def history_bootstrap_status(self) -> dict[str, object]:
        """Return the persisted dynamic-universe historical bootstrap status."""
        if not self.config.history_bootstrap_enabled:
            return {"status": "disabled"}
        raw = self.store.get_state_value("history-bootstrap:last-summary")
        if raw is None:
            return {"status": "not_started"}
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return {"status": "unknown", "error": "stored_history_bootstrap_state_invalid"}
        return payload if isinstance(payload, dict) else {"status": "unknown"}

    async def _run_history_bootstrap(
        self,
        instruments: Sequence[Instrument],
        cursor_scope: str,
        cycle_id: str,
        as_of: datetime,
    ) -> int:
        """Backfill every pending instrument with a bounded async worker pool.

        Each instrument is marked complete only after its requested closed-candle
        coverage has been persisted and validated. SQLite writes remain serialized
        by the repository lock, while network requests share the adapter's existing
        process-wide concurrency and request-rate limits.
        """
        config = self.config
        if not config.history_bootstrap_enabled or not instruments:
            return 0

        bootstrap_scope = "|".join(
            (
                "historical-bootstrap-coverage-v3",
                cursor_scope,
                config.timeframe,
                str(config.history_bootstrap_candles),
            )
        )
        completed_states = {"target_met", "available_history_exhausted"}

        def marker_counts() -> tuple[int, int]:
            markers = tuple(
                self.store.get_state_value(
                    self._history_bootstrap_marker_key(bootstrap_scope, instrument)
                )
                for instrument in instruments
            )
            return (
                sum(marker == "target_met" for marker in markers),
                sum(marker == "available_history_exhausted" for marker in markers),
            )

        pending = tuple(
            instrument
            for instrument in instruments
            if self.store.get_state_value(
                self._history_bootstrap_marker_key(bootstrap_scope, instrument)
            )
            not in completed_states
        )
        if not pending:
            target_met_count, history_exhausted_count = marker_counts()
            payload = {
                "status": "completed",
                "completed_instruments": target_met_count + history_exhausted_count,
                "target_met_instruments": target_met_count,
                "available_history_exhausted_instruments": history_exhausted_count,
                "pending_instruments": 0,
                "total_instruments": len(instruments),
                "target_candles_per_instrument": config.history_bootstrap_candles,
                "timeframe": config.timeframe,
                "updated_at": as_of.isoformat(),
            }
            self.store.set_state_value(
                "history-bootstrap:last-summary",
                json.dumps(payload, separators=(",", ":")),
                as_of,
            )
            return 0

        ordered = tuple(sorted(pending, key=_application_instrument_key))
        cursor = self.store.get_rotation_cursor(bootstrap_scope)
        start = next(
            (
                index
                for index, instrument in enumerate(ordered)
                if _application_instrument_key(instrument) > cursor
            ),
            0,
        ) if cursor is not None else 0
        selected = ordered[start:] + ordered[:start]
        self.store.set_rotation_cursor(
            bootstrap_scope,
            _application_instrument_key(selected[-1]),
            as_of,
        )

        failures = 0
        last_instrument: str | None = None
        last_request_candles = 0
        last_history_candles = 0
        last_missing_intervals = 0
        last_verified_inactive_candles = 0
        last_quality_score: str | None = None
        last_first_candle: str | None = None
        last_last_candle: str | None = None
        last_disposition = "pending"
        last_error: str | None = None
        progress_lock = asyncio.Lock()
        worker_limit = asyncio.Semaphore(config.history_bootstrap_workers)
        duration = _timeframe_duration(config.timeframe)
        # Fetch one extra interval so an in-progress final candle cannot make
        # the completed-candle target short by one.
        request_candles = config.history_bootstrap_candles + 1
        start_time = as_of - (duration * request_candles)

        def persist_progress() -> None:
            target_met_count, history_exhausted_count = marker_counts()
            completed_count = target_met_count + history_exhausted_count
            pending_count = len(instruments) - completed_count
            stopped = self._history_bootstrap_stop_event.is_set()
            payload = {
                "status": (
                    "completed"
                    if pending_count == 0
                    else "paused"
                    if stopped
                    else "degraded"
                    if failures
                    else "running"
                ),
                "completed_instruments": completed_count,
                "target_met_instruments": target_met_count,
                "available_history_exhausted_instruments": history_exhausted_count,
                "pending_instruments": pending_count,
                "total_instruments": len(instruments),
                "target_candles_per_instrument": config.history_bootstrap_candles,
                "timeframe": config.timeframe,
                "last_instrument": last_instrument,
                "last_backfill_disposition": last_disposition,
                "last_request_candles_received": last_request_candles,
                "last_history_candles": last_history_candles,
                "last_missing_intervals": last_missing_intervals,
                "last_verified_inactive_candles": last_verified_inactive_candles,
                "last_history_quality_score": last_quality_score,
                "last_history_first_candle": last_first_candle,
                "last_history_last_candle": last_last_candle,
                "last_error": last_error,
                "updated_at": self.clock.now_utc().isoformat(),
            }
            self.store.set_state_value(
                "history-bootstrap:last-summary",
                json.dumps(payload, separators=(",", ":")),
                self.clock.now_utc(),
            )

        async with progress_lock:
            persist_progress()

        async def process_instrument(instrument: Instrument) -> int:
            nonlocal failures
            nonlocal last_instrument, last_request_candles, last_history_candles
            nonlocal last_missing_intervals, last_verified_inactive_candles
            nonlocal last_quality_score
            nonlocal last_first_candle, last_last_candle, last_disposition, last_error

            if self._history_bootstrap_stop_event.is_set():
                return 0
            async with worker_limit:
                if self._history_bootstrap_stop_event.is_set():
                    return 0
                instrument_key = _application_instrument_key(instrument)
                request_count = 0
                history_count = 0
                missing_intervals = 0
                verified_inactive_candles = 0
                quality_score: str | None = None
                first_candle: str | None = None
                last_candle: str | None = None
                disposition = "pending"
                error_message: str | None = None
                try:
                    instrument_start_time = start_time
                    previous_history_count = -1
                    backfill_result: CandleBackfillResult | None = None
                    quality: DataQualityReport | None = None
                    for _expansion_attempt in range(5):
                        backfill_result = await self.market.backfill_candles(
                            instrument,
                            config.timeframe,
                            start_time=instrument_start_time,
                            end_time=as_of,
                            max_candles=request_candles,
                            page_size=1000,
                        )
                        if not isinstance(backfill_result, CandleBackfillResult):
                            raise InvalidTrainingDataError(
                                "Historical backfill did not return a coverage report."
                            )
                        request_count += backfill_result.candles_received
                        stored_history = await self.market.repository.get_candles(
                            instrument,
                            config.timeframe,
                            start_time=instrument_start_time,
                            end_time=as_of,
                        )
                        completed_history = tuple(
                            candle for candle in stored_history if candle.close_time <= as_of
                        )
                        history_count = len(completed_history)
                        if not completed_history:
                            raise InvalidTrainingDataError(
                                "Historical bootstrap returned no completed candles for an "
                                "active instrument."
                            )

                        inactive_intervals = await self.market.verify_inactive_candle_gaps(
                            instrument,
                            config.timeframe,
                            completed_history,
                        )
                        quality = self.market.quality_validator.validate_candles(
                            instrument,
                            config.timeframe,
                            completed_history,
                            verified_inactive_intervals=inactive_intervals,
                        )
                        missing_intervals = quality.missing_intervals
                        verified_inactive_candles = quality.verified_inactive_candles
                        quality_score = str(quality.score)
                        first_candle = completed_history[0].open_time.isoformat()
                        last_candle = completed_history[-1].open_time.isoformat()
                        if not quality.is_valid or quality.missing_intervals:
                            raise InvalidTrainingDataError(
                                "Persisted historical candle coverage is incomplete or invalid: "
                                f"{quality.missing_intervals} unresolved missing intervals."
                            )

                        if history_count >= config.history_bootstrap_candles:
                            break
                        if quality.verified_inactive_candles == 0:
                            break
                        if history_count <= previous_history_count:
                            # Extending the requested range added no real candles;
                            # do not mistake a short result for the requested target.
                            backfill_result = CandleBackfillResult(
                                candles_received=backfill_result.candles_received,
                                history_exhausted=True,
                            )
                            break
                        previous_history_count = history_count
                        shortage = max(
                            config.history_bootstrap_candles + 1 - history_count,
                            1,
                        )
                        instrument_start_time -= duration * shortage
                    if backfill_result is None or quality is None:
                        raise InvalidTrainingDataError(
                            "Historical bootstrap did not complete a backfill attempt."
                        )

                    target_met = history_count >= config.history_bootstrap_candles
                    if not target_met and not backfill_result.history_exhausted:
                        raise InvalidTrainingDataError(
                            "Historical bootstrap stopped before the closed-candle target and "
                            "before the requested history window was exhausted."
                        )

                    disposition = (
                        "target_met" if target_met else "available_history_exhausted"
                    )
                    self.store.set_state_value(
                        self._history_bootstrap_marker_key(bootstrap_scope, instrument),
                        disposition,
                        self.clock.now_utc(),
                    )
                except Exception as exc:
                    error_message = f"{type(exc).__name__}: {str(exc)[:240]}"
                    self._record_issue(
                        cycle_id,
                        "historical_bootstrap",
                        exc,
                        instrument_key,
                    )

                async with progress_lock:
                    if error_message is not None:
                        failures += 1
                        last_error = error_message
                    last_instrument = instrument.symbol
                    last_request_candles = request_count
                    last_history_candles = history_count
                    last_missing_intervals = missing_intervals
                    last_verified_inactive_candles = verified_inactive_candles
                    last_quality_score = quality_score
                    last_first_candle = first_candle
                    last_last_candle = last_candle
                    last_disposition = disposition
                    persist_progress()
                return int(error_message is not None)

        results = await asyncio.gather(
            *(process_instrument(instrument) for instrument in selected)
        )
        async with progress_lock:
            persist_progress()
        return sum(results)

    def _schedule_history_bootstrap(
        self,
        instruments: Sequence[Instrument],
        cursor_scope: str,
        cycle_id: str,
        as_of: datetime,
    ) -> None:
        """Start or restart the non-blocking bootstrap task for the current universe."""
        if not self.config.history_bootstrap_enabled or not instruments:
            return
        current = self._history_bootstrap_task
        if current is not None and not current.done():
            return
        self._history_bootstrap_stop_event.clear()
        task = asyncio.create_task(
            self._run_history_bootstrap(instruments, cursor_scope, cycle_id, as_of),
            name="historical-market-data-bootstrap",
        )
        self._history_bootstrap_task = task
        task.add_done_callback(self._history_bootstrap_task_finished)

    def _history_bootstrap_task_finished(self, task: asyncio.Task[int]) -> None:
        """Consume and log unexpected background-task failures."""
        if task.cancelled():
            return
        error = task.exception()
        if error is not None:
            self.logger.error(
                "Historical bootstrap background task failed (%s: %s).",
                type(error).__name__,
                str(error)[:500],
            )

    def training_status(self) -> dict[str, object] | None:
        """Return the persisted last training result for the local dashboard."""
        raw = self.store.get_state_value("model-training:last-summary")
        if raw is None:
            return None
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return {"status": "unknown", "error": "stored_training_state_invalid"}
        return payload if isinstance(payload, dict) else None

    def paper_portfolio_status(
        self,
        *,
        closed_offset: int = 0,
        closed_limit: int = 50,
    ) -> dict[str, object]:
        """Return read-only account P&L and a bounded page of closed positions."""
        snapshot = self.trading.get_dashboard_snapshot(
            closed_positions_offset=closed_offset,
            closed_positions_limit=closed_limit,
        )
        now = _aware(self.clock.now_utc(), "dashboard portfolio time")
        open_positions: list[dict[str, str | None]] = []
        for position in snapshot.open_positions:
            quantity = abs(position.quantity)
            gross_unrealised = (
                (position.mark_price - position.average_entry_price) * position.quantity
                if position.quantity > _ZERO
                else (position.average_entry_price - position.mark_price) * quantity
            )
            entry_notional = position.average_entry_price * quantity
            plan = self.trading.store.get_exit_plan(position.instrument)
            open_positions.append(
                {
                    "symbol": position.instrument.symbol,
                    "model_id": position.model_id,
                    "model_version": position.model_version,
                    "model_registry_status": position.model_registry_status,
                    "side": "LONG" if position.quantity > _ZERO else "SHORT",
                    "quantity": str(quantity),
                    "quote_asset": position.instrument.quote_asset,
                    "average_entry_price": str(position.average_entry_price),
                    "mark_price": str(position.mark_price),
                    "market_value": str(position.notional_exposure),
                    "unrealised_pnl_gross": str(gross_unrealised),
                    "unrealised_return_percent": (
                        str((gross_unrealised / entry_notional) * Decimal("100"))
                        if entry_notional > _ZERO else "0"
                    ),
                    "mark_observed_at": (
                        position.mark_observed_at.isoformat()
                        if position.mark_observed_at is not None else None
                    ),
                    "mark_age_seconds": (
                        str(max(
                            0.0,
                            (now - position.mark_observed_at).total_seconds(),
                        ))
                        if position.mark_observed_at is not None else None
                    ),
                    "stop_loss_price": (
                        str(plan.stop_loss_price) if plan is not None
                        and plan.stop_loss_price is not None else None
                    ),
                    "take_profit_price": (
                        str(plan.take_profit_price) if plan is not None
                        and plan.take_profit_price is not None else None
                    ),
                    "horizon_exit_at": (
                        plan.horizon_exit_at.isoformat()
                        if plan is not None and plan.horizon_exit_at is not None
                        else None
                    ),
                    "protective_exit_status": (
                        "deferred"
                        if plan is not None and plan.deferred_reason is not None
                        else ("active" if plan is not None else "not_configured")
                    ),
                    "protective_exit_deferred_reason": (
                        plan.deferred_reason if plan is not None else None
                    ),
                    "protective_exit_deferred_quantity": (
                        str(plan.quantity)
                        if plan is not None and plan.deferred_reason is not None
                        else None
                    ),
                    "protective_exit_deferred_trigger": (
                        plan.deferred_trigger if plan is not None else None
                    ),
                    "protective_exit_deferred_side": (
                        plan.deferred_side.value
                        if plan is not None and plan.deferred_side is not None
                        else None
                    ),
                    "protective_exit_deferred_price_basis": (
                        plan.deferred_price_basis if plan is not None else None
                    ),
                    "protective_exit_deferred_executable_price": (
                        str(plan.deferred_executable_price)
                        if plan is not None and plan.deferred_executable_price is not None
                        else None
                    ),
                    "protective_exit_deferred_minimum_notional": (
                        str(plan.deferred_min_notional)
                        if plan is not None and plan.deferred_min_notional is not None
                        else None
                    ),
                    "protective_exit_deferred_checked_at": (
                        plan.deferred_checked_at.isoformat()
                        if plan is not None and plan.deferred_checked_at is not None
                        else None
                    ),
                }
            )

        closed_positions = [
            {
                "symbol": item.instrument.symbol,
                "model_id": item.model_id,
                "model_version": item.model_version,
                "model_registry_status": item.model_registry_status,
                "side": item.side,
                "quantity": str(item.quantity),
                "average_entry_price": str(item.average_entry_price),
                "average_exit_price": str(item.average_exit_price),
                "realised_pnl": str(item.realised_pnl),
                "return_percent": str(item.return_fraction * Decimal("100")),
                "fees_paid": str(item.fees_paid),
                "opened_at": item.opened_at.isoformat(),
                "closed_at": item.closed_at.isoformat(),
            }
            for item in snapshot.closed_positions
        ]
        pnl_percent = (
            snapshot.total_pnl / snapshot.initial_cash * Decimal("100")
            if snapshot.initial_cash > _ZERO else _ZERO
        )
        return {
            "status": "available",
            "quote_asset": snapshot.quote_asset,
            "initial_cash": str(snapshot.initial_cash),
            "cash_balance": str(snapshot.cash_balance),
            "equity": str(snapshot.equity),
            "total_pnl": str(snapshot.total_pnl),
            "total_pnl_percent": str(pnl_percent),
            "realised_pnl": str(snapshot.realised_pnl),
            "unrealised_pnl": str(snapshot.unrealised_pnl),
            "fees_paid": str(snapshot.fees_paid),
            "open_positions_count": len(open_positions),
            "open_positions": open_positions,
            "closed_positions": closed_positions,
            "closed_positions_total_count": snapshot.closed_positions_total_count,
            "closed_positions_offset": snapshot.closed_positions_offset,
            "closed_positions_limit": snapshot.closed_positions_limit,
            "closed_positions_has_more": (
                snapshot.closed_positions_offset + len(closed_positions)
                < snapshot.closed_positions_total_count
            ),
            "mark_updated_at": (
                snapshot.mark_updated_at.isoformat()
                if snapshot.mark_updated_at is not None else None
            ),
            "pnl_definitions": {
                "total_pnl": (
                    "Current equity minus original paper-account funding; "
                    "includes all filled fees."
                ),
                "realised_pnl": (
                    "Closed quantity P/L after allocated entry and exit fees."
                ),
                "unrealised_pnl": (
                    "Open-position mark-to-market P/L after entry fees; "
                    "excludes hypothetical future exit costs."
                ),
                "fees_paid": "All simulated fill fees paid to date.",
                "position_mark": (
                    "Most recently persisted mark from the paper runtime; "
                    "not a guaranteed executable fill."
                ),
            },
        }

    def paper_reconciliation_status(self) -> dict[str, object]:
        """Return safe, read-only paper-ledger integrity details for operators."""
        report = self.trading.reconciliation_report()
        return {
            "status": "consistent" if report.consistent else "inconsistent",
            "consistent": report.consistent,
            "issues": list(report.issues),
            "orders_audited": report.orders_audited,
            "fills_audited": report.fills_audited,
            "positions_audited": report.positions_audited,
            "ledger_entries_audited": report.ledger_entries_audited,
            "protective_plans_audited": report.protective_plans_audited,
            "audited_at": report.audited_at.isoformat(),
        }

    def model_versions(self) -> tuple[dict[str, str], ...]:
        if self.model_registry is None:
            return ()
        return self.model_registry.model_versions()

    def decision_diagnostics(self) -> dict[str, object]:
        """Return per-horizon model coverage and complete latest-cycle decision reasons."""
        router = self.prediction.model if self.prediction is not None else None
        diagnostics_method = getattr(router, "horizon_diagnostics", None)
        model_availability: dict[str, dict[str, object]]
        if callable(diagnostics_method):
            model_availability = diagnostics_method()
        else:
            registry_status = "unavailable" if router is None else "unregistered"
            model_availability = {
                horizon.name: {
                    "available": self.model_ready,
                    "registry_status": registry_status,
                    "model_id": None,
                    "model_version": None,
                }
                for horizon in self.config.prediction_horizons
            }

        available_count = sum(
            bool(item.get("available"))
            for item in model_availability.values()
        )
        active_count = sum(
            item.get("registry_status") == "active"
            for item in model_availability.values()
        )
        candidate_count = sum(
            item.get("registry_status") == "candidate"
            for item in model_availability.values()
        )
        latest_cycle = (
            self.store.decision_diagnostics(self._last_cycle.cycle_id)
            if self._last_cycle is not None
            else None
        )
        candidate_fallback_diagnostics: dict[str, object] = {
            "enabled": False,
            "reason": "registry_candidate_diagnostics_unavailable",
            "by_horizon": {},
        }
        candidate_diagnostics_method = getattr(
            router,
            "candidate_fallback_diagnostics",
            None,
        )
        if callable(candidate_diagnostics_method):
            candidate_fallback_diagnostics = candidate_diagnostics_method()

        return {
            "model_ready": self.model_ready,
            "paper_candidate_fallback_diagnostics": candidate_fallback_diagnostics,
            "configured_horizon_count": len(self.config.prediction_horizons),
            "available_horizon_count": available_count,
            "active_horizon_count": active_count,
            "candidate_horizon_count": candidate_count,
            "model_availability_by_horizon": model_availability,
            "latest_cycle": latest_cycle,
        }

    def health_snapshot(self) -> ApplicationHealthSnapshot:
        monitor_task = self._protective_exit_monitor_task
        return ApplicationHealthSnapshot(
            scheduler_running=self._running,
            model_ready=self.model_ready,
            last_cycle=self._last_cycle,
            quote_asset=self.config.quote_asset,
            protective_exit_monitor_running=(
                monitor_task is not None and not monitor_task.done()
            ),
            protective_exit_monitor_interval_seconds=(
                self.config.protective_exit_check_interval_seconds
            ),
            protective_exit_monitor_checks=self._protective_exit_monitor_checks,
            protective_exit_monitor_errors=self._protective_exit_monitor_errors,
            protective_exit_monitor_last_checked_at=(
                self._protective_exit_monitor_last_checked_at
            ),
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
                ",".join(self.config.market_quote_assets)
                if self.config.market_quote_assets else
                "*" if self.config.market_quote_assets == () else self.config.quote_asset,
            )
        )
        last_cursor: str | None = None

        try:
            try:
                async with self._protective_exit_lock:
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
                quote_asset=(
                    None if self.config.market_quote_assets is not None
                    else self.config.quote_asset
                ),
                active_only=True,
                quote_assets=self.config.market_quote_assets,
            )
            discovered = len(instruments)
            self._last_discovered_instruments = tuple(instruments)
            if self._running:
                self._schedule_history_bootstrap(
                    instruments,
                    cursor_scope,
                    cycle_id,
                    started_at,
                )
            else:
                self._history_bootstrap_stop_event.clear()
                errors += await self._run_history_bootstrap(
                    instruments,
                    cursor_scope,
                    cycle_id,
                    started_at,
                )
            selected = self._select_instrument_batch(instruments, cursor_scope)
            selected_count = len(selected)

            for instrument in selected:
                last_cursor = _application_instrument_key(instrument)
                processed += 1
                try:
                    candles = await self.market.get_candles(
                        instrument,
                        self.config.timeframe,
                        limit=self.config.candle_history_limit,
                        persist=True,
                    )
                    # Exchanges may return the currently-forming candle. Its scheduled
                    # close_time is in the future, so it must not anchor live features.
                    analysis_as_of = _aware(
                        self.clock.now_utc(),
                        "live analysis timestamp",
                    )
                    completed_candles = tuple(
                        candle for candle in candles if candle.close_time <= analysis_as_of
                    )
                    # Insufficient closed history is an expected eligibility outcome.
                    # Skip the ticker request as well as prediction work for this market.
                    if len(completed_candles) < self.config.minimum_history_candles:
                        raise InsufficientLiveCandleHistoryError(
                            "Insufficient candles for baseline features "
                            f"({len(completed_candles)} available; "
                            f"{self.config.minimum_history_candles} required)."
                        )
                    # Candle retrieval can involve slow local or remote I/O. Fetch the
                    # ticker afterward so the freshness check measures a recent snapshot.
                    ticker = await self.market.get_ticker(instrument, persist=False)
                    self._validate_live_inputs(instrument, ticker, completed_candles)
                    analysis = await self.market.analyse(
                        instrument,
                        self.config.timeframe,
                        completed_candles,
                        ticker=ticker,
                    )
                except CorporateActionWindowRejected as exc:
                    # A split-straddling or unverified live lookback is an expected
                    # NO_TRADE gate, not a model prediction or an application fault.
                    reason = (
                        f"corporate_action_window_unavailable:"
                        f"{exc.assessment.reason or 'unknown'}"
                    )
                    for horizon in self.config.prediction_horizons:
                        record = self._no_trade_record(
                            cycle_id,
                            instrument,
                            horizon.name,
                            reason,
                            started_at,
                        )
                        self.store.record_decision(record)
                        decisions += 1
                        no_trade += 1
                    continue
                except InsufficientLiveCandleHistoryError:
                    # A newly listed or sparsely traded market may not yet have the
                    # minimum history. Record an explicit NO_TRADE without degrading
                    # an otherwise healthy cycle or counting this as a runtime error.
                    for horizon in self.config.prediction_horizons:
                        record = self._no_trade_record(
                            cycle_id,
                            instrument,
                            horizon.name,
                            "insufficient_candle_history",
                            started_at,
                        )
                        self.store.record_decision(record)
                        decisions += 1
                        no_trade += 1
                    continue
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

                if self.prediction is None or not self.model_ready:
                    for horizon in self.config.prediction_horizons:
                        record = self._no_trade_record(
                            cycle_id,
                            instrument,
                            horizon.name,
                            "calibrated_upward_surge_model_unavailable",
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
                    is_calibrated_for = getattr(
                        self.prediction.model,
                        "is_calibrated_for",
                        None,
                    )
                    if callable(is_calibrated_for) and not is_calibrated_for(horizon):
                        record = self._no_trade_record(
                            cycle_id,
                            instrument,
                            horizon.name,
                            "calibrated_upward_surge_model_not_yet_available_for_horizon",
                            self.clock.now_utc(),
                        )
                        self.store.record_decision(record)
                        decisions += 1
                        no_trade += 1
                        continue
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
                horizon_exit_at = (
                    best.features.as_of + best.decision.horizon.duration
                )
                submission_time = _aware(
                    self.clock.now_utc(),
                    "paper order submission time",
                )
                if horizon_exit_at <= submission_time:
                    skipped += 1
                    self._record_issue(
                        cycle_id,
                        "expired_prediction_horizon",
                        ValueError(
                            "Forecast outcome window expired before paper order submission."
                        ),
                        _application_instrument_key(instrument),
                    )
                    continue
                if submitted >= self.config.maximum_orders_per_cycle:
                    skipped += 1
                    continue

                if instrument.quote_asset != self.trading.config.quote_asset:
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
                        model_registry_status=best.forecast.model_registry_status,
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
                            await self._ensure_protective_plan(
                                instrument,
                                horizon_exit_at=horizon_exit_at,
                            )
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
            if (
                self.model_training_config is not None
                and self.model_training_config.enabled
                and self.learning_module is not None
                and self.model_registry is not None
            ):
                if self._running:
                    if self._training_task is None or self._training_task.done():
                        self._training_task = asyncio.create_task(
                            self._run_training_background(instruments, cycle_id)
                        )
                else:
                    try:
                        await self.run_training_cycle(instruments, cycle_id=cycle_id)
                    except Exception as exc:
                        errors += 1
                        self._record_issue(cycle_id, "scheduled_model_training", exc)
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

    def quote_capture_status(self) -> dict[str, object]:
        """Return in-process quote capture state and filesystem sizes without DB queries."""
        market_config = getattr(self.market, "config", None)
        enabled = bool(getattr(
            market_config,
            "spot_quote_snapshot_capture_enabled",
            False,
        ))
        capture_task = self._spot_quote_snapshot_capture_task
        runtime_status = dict(self._spot_quote_snapshot_capture_status)
        if not enabled:
            runtime_status["status"] = "disabled"

        database_bytes = wal_bytes = shm_bytes = 0
        disk_free_bytes: int | None = None
        disk_total_bytes: int | None = None
        database_name: str | None = None
        storage_available = False
        database_value = getattr(market_config, "sqlite_database_path", None)
        if isinstance(database_value, str) and database_value and database_value != ":memory:":
            database_path = Path(database_value).expanduser()
            database_name = database_path.name
            try:
                if database_path.is_file():
                    database_bytes = database_path.stat().st_size
                wal_path = Path(str(database_path) + "-wal")
                shm_path = Path(str(database_path) + "-shm")
                if wal_path.is_file():
                    wal_bytes = wal_path.stat().st_size
                if shm_path.is_file():
                    shm_bytes = shm_path.stat().st_size
                usage_path = database_path if database_path.exists() else database_path.parent
                usage = shutil.disk_usage(usage_path)
                disk_free_bytes = usage.free
                disk_total_bytes = usage.total
                storage_available = True
            except OSError:
                storage_available = False

        last_success_at = runtime_status.get("last_success_at")
        last_success_age_seconds: float | None = None
        if isinstance(last_success_at, str):
            try:
                success_time = datetime.fromisoformat(last_success_at)
                if success_time.tzinfo is not None:
                    last_success_age_seconds = max(
                        0.0,
                        (datetime.now(UTC) - success_time.astimezone(UTC)).total_seconds(),
                    )
            except ValueError:
                last_success_age_seconds = None

        quote_assets = (
            self.config.market_quote_assets
            if self.config.market_quote_assets is not None
            else (self.config.quote_asset,)
        )
        return {
            "enabled": enabled,
            "task_running": capture_task is not None and not capture_task.done(),
            "status": runtime_status.get("status", "unknown"),
            "timeframe": self.config.timeframe,
            "quote_assets": list(quote_assets),
            "maximum_instruments": getattr(
                market_config, "spot_quote_snapshot_max_instruments", None
            ),
            "last_attempt_at": runtime_status.get("last_attempt_at"),
            "last_success_at": last_success_at,
            "last_success_age_seconds": last_success_age_seconds,
            "last_error_type": runtime_status.get("last_error_type"),
            "last_result": runtime_status.get("last_result"),
            "storage": {
                "available": storage_available,
                "database_name": database_name,
                "database_bytes": database_bytes,
                "wal_bytes": wal_bytes,
                "shm_bytes": shm_bytes,
                "sqlite_bytes": database_bytes + wal_bytes,
                "disk_free_bytes": disk_free_bytes,
                "disk_total_bytes": disk_total_bytes,
            },
        }

    async def _run_spot_microstructure_capture(self) -> None:
        """Keep the configured public Spot observation watchlist connected."""
        while not self._stop_event.is_set():
            try:
                await self.market.capture_spot_microstructure(
                    self._stop_event,
                    timeframe=self.config.timeframe,
                )
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.logger.exception(
                    "Spot microstructure capture failed; retrying without enabling "
                    "model predictions from incomplete observations (%s).",
                    type(exc).__name__,
                )
            if not self._stop_event.is_set():
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=60.0)
                except TimeoutError:
                    continue

    async def _run_spot_quote_snapshot_capture(self) -> None:
        """Capture the configured Spot universe once per base-candle interval."""
        timeframe_ms = int(
            _timeframe_duration(self.config.timeframe).total_seconds() * 1000
        )
        quote_assets = (
            self.config.market_quote_assets
            if self.config.market_quote_assets is not None
            else (self.config.quote_asset,)
        )
        while not self._stop_event.is_set():
            attempt_at = datetime.now(UTC).isoformat()
            previous_status = self._spot_quote_snapshot_capture_status
            self._spot_quote_snapshot_capture_status = {
                **previous_status,
                "status": "capturing",
                "last_attempt_at": attempt_at,
                "last_error_type": None,
            }
            try:
                result = await self.market.capture_spot_quote_snapshots(
                    self.config.timeframe,
                    quote_assets,
                )
                result_status = str(result.get("status", "unknown"))
                result_fields = {
                    key: result.get(key)
                    for key in (
                        "observed_at",
                        "bucket_start_ms",
                        "selected_instruments",
                        "observations_saved",
                        "missing_symbols",
                        "invalid_quotes",
                        "duplicate_symbols",
                    )
                }
                self._spot_quote_snapshot_capture_status = {
                    **self._spot_quote_snapshot_capture_status,
                    "status": result_status,
                    "last_success_at": (
                        result.get("observed_at")
                        if result_status == "captured"
                        else self._spot_quote_snapshot_capture_status.get("last_success_at")
                    ),
                    "last_error_type": None,
                    "last_result": result_fields,
                }
                if result_status != "captured":
                    self.logger.warning(
                        "Broad Spot quote snapshot did not capture quotes: %s",
                        result_status,
                    )
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self._spot_quote_snapshot_capture_status = {
                    **self._spot_quote_snapshot_capture_status,
                    "status": "error",
                    "last_error_type": type(exc).__name__,
                }
                self.logger.exception(
                    "Broad Spot quote snapshot failed; no missing spread will be "
                    "imputed (%s).",
                    type(exc).__name__,
                )

            if self._stop_event.is_set():
                break
            now_ms = int(datetime.now(UTC).timestamp() * 1000)
            next_boundary_ms = ((now_ms // timeframe_ms) + 1) * timeframe_ms
            lead_ms = min(1000, max(100, timeframe_ms // 100))
            target_ms = next_boundary_ms - lead_ms
            if target_ms <= now_ms:
                target_ms += timeframe_ms
            wait_seconds = max(0.0, (target_ms - now_ms) / 1000)
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=wait_seconds,
                )
            except TimeoutError:
                continue

    async def _run_protective_exit_monitor(self) -> None:
        """Poll only open protective plans independently of the normal cycle."""
        interval = self.config.protective_exit_check_interval_seconds
        while not self._stop_event.is_set():
            try:
                if (
                    not self.trading.store.is_halted()
                    and self.trading.store.list_exit_plans()
                ):
                    async with self._protective_exit_lock:
                        if not self._stop_event.is_set():
                            await self.trading.process_protective_exits(
                                advance_open_orders=False
                            )
                self._protective_exit_monitor_checks += 1
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self._protective_exit_monitor_errors += 1
                self.logger.warning(
                    "Protective-exit monitor iteration failed (%s: %s).",
                    type(exc).__name__,
                    str(exc)[:300],
                )
            finally:
                self._protective_exit_monitor_last_checked_at = (
                    _aware(self.clock.now_utc(), "protective monitor check time")
                )
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=interval)
            except TimeoutError:
                continue

    async def run_forever(self) -> None:
        """Run normal cycles and an independent protective-exit monitor."""
        self._ensure_open()
        if self._running:
            raise LearningApplicationError("Application scheduler is already running.")
        with self._stop_lock:
            self._running = True
            self._event_loop = asyncio.get_running_loop()
            self._stop_requested = False
            self._stop_event.clear()
        market_config = getattr(self.market, "config", None)
        if (
            getattr(market_config, "spot_microstructure_capture_enabled", False)
            or getattr(market_config, "spot_depth_capture_enabled", False)
        ):
            self._spot_microstructure_capture_task = asyncio.create_task(
                self._run_spot_microstructure_capture(),
                name="spot-microstructure-capture",
            )
        if getattr(market_config, "spot_quote_snapshot_capture_enabled", False):
            self._spot_quote_snapshot_capture_task = asyncio.create_task(
                self._run_spot_quote_snapshot_capture(),
                name="spot-quote-snapshot-capture",
            )
        monitor_task = asyncio.create_task(
            self._run_protective_exit_monitor(),
            name="paper-protective-exit-monitor",
        )
        self._protective_exit_monitor_task = monitor_task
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
            self._stop_event.set()
            capture_task = self._spot_microstructure_capture_task
            if capture_task is not None:
                try:
                    await capture_task
                except asyncio.CancelledError:
                    pass
                self._spot_microstructure_capture_task = None
            quote_capture_task = self._spot_quote_snapshot_capture_task
            if quote_capture_task is not None:
                try:
                    await quote_capture_task
                except asyncio.CancelledError:
                    pass
                self._spot_quote_snapshot_capture_task = None
            if monitor_task is not None:
                try:
                    await monitor_task
                except asyncio.CancelledError:
                    pass
                self._protective_exit_monitor_task = None
            self._history_bootstrap_stop_event.set()
            bootstrap_task = self._history_bootstrap_task
            if bootstrap_task is not None:
                try:
                    # Let active instrument/page writes finish before the stores close.
                    await bootstrap_task
                except asyncio.CancelledError:
                    pass
                except Exception as exc:
                    self.logger.error(
                        "Historical bootstrap stopped with an error (%s: %s).",
                        type(exc).__name__,
                        str(exc)[:500],
                    )
                self._history_bootstrap_task = None
            training_task = self._training_task
            if training_task is not None:
                try:
                    await training_task
                except asyncio.CancelledError:
                    pass
                self._training_task = None
            with self._stop_lock:
                self._running = False
                self._event_loop = None

    async def _run_manual_training_background(self, cycle_id: str) -> None:
        """Discover the current universe and run training with cooldown bypassed."""
        try:
            instruments = self._last_discovered_instruments
            if not instruments:
                instruments = await self.market.discover_instruments(
                    exchange_id=self.config.exchange_id,
                    market_type=self.config.market_type,
                    quote_asset=(
                        None if self.config.market_quote_assets is not None
                        else self.config.quote_asset
                    ),
                    active_only=True,
                    quote_assets=self.config.market_quote_assets,
                )
            if not instruments:
                raise LearningApplicationError(
                    "Manual model training found no eligible instruments."
                )
            self.logger.info(
                "Manual model training started for %d discovered instruments.",
                len(instruments),
            )
            await self._run_training_background(
                instruments,
                cycle_id,
                force=True,
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self._record_background_training_failure(cycle_id, exc)

    async def _run_training_background(
        self,
        instruments: Sequence[Instrument],
        cycle_id: str,
        *,
        force: bool = False,
    ) -> None:
        """Train in the background so each promoted horizon can trade independently."""
        try:
            await self.run_training_cycle(
                instruments,
                cycle_id=cycle_id,
                force=force,
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self._record_background_training_failure(cycle_id, exc)

    def _record_background_training_failure(
        self,
        cycle_id: str,
        exc: Exception,
    ) -> None:
        """Persist a failed background training attempt for dashboard visibility."""
        self.logger.error(
            "Background model training failed.",
            exc_info=(type(exc), exc, exc.__traceback__),
        )
        self._record_issue(cycle_id, "scheduled_model_training", exc)
        try:
            failed_at = _aware(self.clock.now_utc(), "training failure time")
            failed_payload = self.training_status() or {}
            previous_issues = failed_payload.get("issues", [])
            issues = list(previous_issues) if isinstance(previous_issues, list) else []
            issues.append(f"background_failure:{type(exc).__name__}")
            failed_payload.update({
                "status": "failed",
                "completed_at": failed_at.isoformat(),
                "issues": issues,
                "error": str(exc)[:500],
                "current_instrument": None,
                "current_instruments": [],
            })
            self.store.set_state_value(
                "model-training:last-summary",
                json.dumps(failed_payload, separators=(",", ":")),
                failed_at,
            )
        except Exception:
            self.logger.exception("Could not persist failed model-training status.")

    def request_stop(self) -> str:
        """Request an orderly stop from any thread without touching the event directly."""
        with self._stop_lock:
            if not self._running:
                return "not_running"
            if self._stop_requested:
                return "already_stopping"
            loop = self._event_loop
            if loop is None or loop.is_closed():
                return "unavailable"
            self._stop_requested = True
            try:
                loop.call_soon_threadsafe(self._stop_event.set)
            except RuntimeError:
                self._stop_requested = False
                return "unavailable"
        return "stopping"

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

    async def _ensure_protective_plan(
        self,
        instrument: Instrument,
        *,
        horizon_exit_at: datetime | None = None,
    ) -> None:
        """Attach configured protection and optional forecast-window expiry."""
        position = await self.trading.get_position(instrument)
        if position.quantity == _ZERO:
            return
        current = await self.trading.get_exit_plan(instrument)
        entry_price = position.average_entry_price
        trailing_activation_price: Decimal | None = None
        if self.config.trailing_activation_fraction is not None:
            trailing_activation_price = (
                entry_price * (_ONE + self.config.trailing_activation_fraction)
                if position.quantity > _ZERO
                else entry_price * (_ONE - self.config.trailing_activation_fraction)
            )
        if current is not None:
            # Only model-created positions receive a horizon expiry. Existing
            # manually-opened/legacy positions keep their original no-expiry plan.
            if (
                horizon_exit_at is not None
                and (
                    current.horizon_exit_at is None
                    or horizon_exit_at < current.horizon_exit_at
                )
            ):
                await self.trading.tighten_horizon_exit_at(
                    instrument,
                    horizon_exit_at,
                )
                current = await self.trading.get_exit_plan(instrument)
                assert current is not None
            # Upgrade old stop-only plans without discarding their horizon expiry.
            if trailing_activation_price is not None and current.trailing_activation_price is None:
                await self.trading.set_exit_plan(
                    instrument,
                    quantity=min(current.quantity, abs(position.quantity)),
                    stop_loss_price=current.stop_loss_price,
                    take_profit_price=current.take_profit_price,
                    trailing_activation_price=trailing_activation_price,
                    trailing_distance_fraction=self.config.trailing_distance_fraction,
                    horizon_exit_at=current.horizon_exit_at,
                )
            return

        stop_price: Decimal | None = None
        target_price: Decimal | None = None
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
            trailing_activation_price=trailing_activation_price,
            trailing_distance_fraction=self.config.trailing_distance_fraction,
            horizon_exit_at=horizon_exit_at,
        )

    async def run_training_cycle(
        self,
        instruments: Sequence[Instrument],
        *,
        cycle_id: str | None = None,
        force: bool = False,
    ) -> ModelTrainingCycleSummary | None:
        """Attempt one bounded train/calibrate/test/promote cycle from stored candles.

        Only completed validated candle history is used. Insufficient history
        is retried on a shorter interval; a candidate that fails promotion
        remains stored as a candidate and cannot replace the active model.
        """
        self._ensure_open()
        config = self.model_training_config
        learning_module = self.learning_module
        if (
            config is None
            or not config.enabled
            or learning_module is None
            or self.model_registry is None
        ):
            return None

        async with self._training_lock:
            started_at = _aware(self.clock.now_utc(), "training start")
            previous = self.training_status()
            expected_horizons = {horizon.name for horizon in self.config.prediction_horizons}
            previous_counts = (
                previous.get("labelled_examples_by_horizon")
                if previous is not None
                else None
            )
            previous_horizons = (
                set(previous_counts)
                if isinstance(previous_counts, dict)
                else set()
            )
            surge_label_configuration_fingerprint = (
                learning_module.outcome_labeler.configuration_fingerprint
            )
            surge_label_configuration_changed = (
                previous is not None
                and (
                    previous.get("surge_label_version") != 5
                    or previous.get("surge_label_configuration_fingerprint")
                    != surge_label_configuration_fingerprint
                )
            )
            calibration_method_configuration_changed = (
                previous is not None
                and previous.get("calibration_method_version")
                != _CALIBRATION_METHOD_VERSION
            )
            outcome_sampling_configuration_changed = (
                previous is not None
                and previous.get("outcome_sampling_method_version")
                != _OUTCOME_SAMPLING_METHOD_VERSION
            )
            feature_schema_configuration_changed = (
                previous is not None
                and previous.get("feature_schema_version") != _FEATURE_SCHEMA_VERSION
            )
            market_feature_definition_changed = (
                previous is not None
                and previous.get("market_feature_definition_version")
                != _MARKET_FEATURE_DEFINITION_VERSION
            )
            horizon_configuration_changed = (
                previous is not None
                and (
                    previous_horizons != expected_horizons
                    or surge_label_configuration_changed
                    or calibration_method_configuration_changed
                    or outcome_sampling_configuration_changed
                    or feature_schema_configuration_changed
                    or market_feature_definition_changed
                )
            )
            training_config_payload = {
                "market_feature_definition_version": _MARKET_FEATURE_DEFINITION_VERSION,
                "surge_label_configuration_fingerprint": (
                    surge_label_configuration_fingerprint
                ),
                "feature_schema_version": _FEATURE_SCHEMA_VERSION,
                "calibration_method_version": _CALIBRATION_METHOD_VERSION,
                "outcome_sampling_method_version": _OUTCOME_SAMPLING_METHOD_VERSION,
                "model_candidate_evaluation_version": _MODEL_CANDIDATE_EVALUATION_VERSION,
                "market_feature_provider_namespaces": sorted(
                    getattr(
                        getattr(self.market, "feature_engine", None),
                        "provider_namespaces",
                        (),
                    )
                ),
                "exchange_id": (
                    self.config.exchange_id or self.market.settings.default_exchange
                ),
                "market_type": self.config.market_type,
                "market_quote_assets": (
                    list(self.config.market_quote_assets)
                    if self.config.market_quote_assets is not None
                    else None
                ),
                "timeframe": self.config.timeframe,
                "prediction_horizons": [
                    [horizon.name, horizon.duration.total_seconds()]
                    for horizon in self.config.prediction_horizons
                ],
                "maximum_instruments_per_run": config.maximum_instruments_per_run,
                "maximum_concurrent_instruments": config.maximum_concurrent_instruments,
                "history_candle_limit": config.history_candle_limit,
                "maximum_examples_per_horizon": config.maximum_examples_per_horizon,
                "historical_snapshot_multiplier": config.historical_snapshot_multiplier,
                "paper_fee_rate": str(self.trading.config.fee_rate),
                "paper_slippage_basis_points": str(
                    self.trading.config.slippage_basis_points
                ),
                "maximum_observations_per_instrument": (
                    config.maximum_observations_per_instrument
                ),
                "minimum_labelled_examples": config.minimum_labelled_examples,
                "instrument_holdout_fraction": config.instrument_holdout_fraction,
                "minimum_feature_history": config.minimum_feature_history,
                "maximum_feature_lookback": config.maximum_feature_lookback,
                "training_fraction": config.training_fraction,
                "validation_fraction": config.validation_fraction,
                "embargo_seconds": config.embargo_seconds,
                "training_epochs": config.training_epochs,
                "feature_ablation_enabled": config.feature_ablation_enabled,
                "feature_ablation_max_horizons": (
                    config.feature_ablation_max_horizons
                ),
                "directional_barrier_walk_forward_enabled": (
                    config.directional_barrier_walk_forward_enabled
                ),
                "directional_barrier_walk_forward_time_folds": (
                    config.directional_barrier_walk_forward_time_folds
                ),
                "directional_barrier_walk_forward_instrument_groups": (
                    config.directional_barrier_walk_forward_instrument_groups
                ),
                "directional_barrier_walk_forward_max_training_examples": (
                    config.directional_barrier_walk_forward_max_training_examples
                ),
                "directional_barrier_compare_terminal_direction": (
                    config.directional_barrier_compare_terminal_direction
                ),
                "minimum_training_samples": config.minimum_training_samples,
                "minimum_calibration_samples": config.minimum_calibration_samples,
                "promotion_policy": {
                    "minimum_test_samples": config.promotion_policy.minimum_test_samples,
                    "minimum_training_instruments": (
                        config.promotion_policy.minimum_training_instruments
                    ),
                    "minimum_test_instruments": (
                        config.promotion_policy.minimum_test_instruments
                    ),
                    "require_disjoint_test_instruments": (
                        config.promotion_policy.require_disjoint_test_instruments
                    ),
                    "minimum_calibration_class_samples": (
                        config.promotion_policy.minimum_calibration_class_samples
                    ),
                    "maximum_calibration_ece": str(
                        config.promotion_policy.maximum_calibration_ece
                    ),
                    "maximum_directional_brier_score": str(
                        config.promotion_policy.maximum_directional_brier_score
                    ),
                    "maximum_surge_brier_score": str(
                        config.promotion_policy.maximum_surge_brier_score
                    ),
                    "minimum_prediction_interval_coverage": str(
                        config.promotion_policy.minimum_prediction_interval_coverage
                    ),
                    "minimum_surge_brier_skill_score": str(
                        config.promotion_policy.minimum_surge_brier_skill_score
                    ),
                    "minimum_strategy_signal_count": (
                        config.promotion_policy.minimum_strategy_signal_count
                    ),
                    "minimum_selected_signal_spread_coverage": str(
                        config.promotion_policy.minimum_selected_signal_spread_coverage
                    ),
                    "minimum_estimated_net_strategy_mean_return": str(
                        config.promotion_policy.minimum_estimated_net_strategy_mean_return
                    ),
                },
            }
            training_config_fingerprint = hashlib.sha256(
                json.dumps(
                    training_config_payload,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            training_configuration_changed = (
                previous is not None
                and previous.get("training_config_fingerprint")
                != training_config_fingerprint
            )
            registry_router = RegistryPredictionModel(
                self.model_registry,
                self.config.prediction_horizons,
                surge_label_configuration_fingerprint=(
                    learning_module.outcome_labeler.configuration_fingerprint
                ),
            )
            active_horizon_count = sum(
                registry_router.is_calibrated_for(horizon)
                for horizon in self.config.prediction_horizons
            )
            previously_promoted_models_missing = (
                previous is not None
                and str(previous.get("status", "unknown")) == "promoted"
                and active_horizon_count < len(self.config.prediction_horizons)
            )
            if (
                not force
                and previous is not None
                and not horizon_configuration_changed
                and not training_configuration_changed
                and not previously_promoted_models_missing
            ):
                previous_status = str(previous.get("status", "unknown"))
                completed_text = previous.get("completed_at")
                if isinstance(completed_text, str):
                    try:
                        completed_at = _aware(
                            datetime.fromisoformat(completed_text),
                            "previous training completion",
                        )
                    except ValueError:
                        completed_at = started_at - timedelta(
                            seconds=config.retry_interval_seconds
                        )
                    wait_seconds = (
                        config.interval_seconds
                        if previous_status in {"promoted", "candidate_rejected"}
                        else config.retry_interval_seconds
                    )
                    if (started_at - completed_at).total_seconds() < wait_seconds:
                        return None

            training_id = uuid4().hex
            learning_module.corporate_action_diagnostics.reset()
            training_scope = "|".join(
                (
                    "model-training",
                    self.config.exchange_id or self.market.settings.default_exchange,
                    self.config.market_type,
                    ",".join(self.config.market_quote_assets)
                    if self.config.market_quote_assets else
                    "*" if self.config.market_quote_assets == () else self.config.quote_asset,
                    self.config.timeframe,
                )
            )
            selected = self._select_training_instruments(
                instruments,
                training_scope,
                config.maximum_instruments_per_run,
            )
            if selected:
                self.store.set_rotation_cursor(
                    training_scope,
                    _application_instrument_key(selected[-1]),
                    started_at,
                )
            self.store.set_state_value(
                "model-training:last-summary",
                json.dumps(
                    {
                        "training_id": training_id,
                        "status": "running",
                        "surge_label_version": 5,
                        "surge_label_configuration_fingerprint": (
                            surge_label_configuration_fingerprint
                        ),
                        "corporate_action_catalogue": (
                            learning_module.corporate_action_catalogue.provenance_payload()
                        ),
                        "corporate_action_exclusions": (
                            learning_module.corporate_action_diagnostics.to_payload()
                        ),
                        "feature_schema_version": _FEATURE_SCHEMA_VERSION,
                        "market_feature_definition_version": (
                            _MARKET_FEATURE_DEFINITION_VERSION
                        ),
                        "calibration_method_version": _CALIBRATION_METHOD_VERSION,
                        "outcome_sampling_method_version": _OUTCOME_SAMPLING_METHOD_VERSION,
                        "model_candidate_evaluation_version": _MODEL_CANDIDATE_EVALUATION_VERSION,
                        "training_config_fingerprint": training_config_fingerprint,
                        "started_at": started_at.isoformat(),
                        "completed_at": started_at.isoformat(),
                        "instruments_considered": len(selected),
                        "instruments_with_history": 0,
                        "labelled_examples_by_horizon": {},
                        "non_overlapping_examples_by_horizon": {},
                        "overlapping_outcome_windows_purged_by_horizon": {},
                        "candidates_registered": 0,
                        "models_promoted": 0,
                        "rejections": [],
                        "issues": [],
                        "feature_ablation_enabled": config.feature_ablation_enabled,
                        "feature_ablation_max_horizons": (
                            config.feature_ablation_max_horizons
                        ),
                        "directional_barrier_walk_forward_enabled": (
                            config.directional_barrier_walk_forward_enabled
                        ),
                        "directional_barrier_walk_forward_time_folds": (
                            config.directional_barrier_walk_forward_time_folds
                        ),
                        "directional_barrier_walk_forward_instrument_groups": (
                            config.directional_barrier_walk_forward_instrument_groups
                        ),
                        "directional_barrier_walk_forward_max_training_examples": (
                            config.directional_barrier_walk_forward_max_training_examples
                        ),
                        "directional_barrier_compare_terminal_direction": (
                            config.directional_barrier_compare_terminal_direction
                        ),
                        "feature_ablation_results": [],
                    },
                    separators=(",", ":"),
                ),
                started_at,
            )
            maximum_examples_per_instrument = (
                config.maximum_feature_snapshots_per_instrument(max(len(selected), 1))
            )
            training_progress_payload = self.training_status() or {}
            training_progress_payload.update({
                "instruments_processed": 0,
                "current_instrument": None,
                "current_instruments": [],
                "maximum_examples_per_instrument": maximum_examples_per_instrument,
                "maximum_concurrent_instruments": config.maximum_concurrent_instruments,
                "historical_snapshot_multiplier": config.historical_snapshot_multiplier,
                "progress_fraction": 0.0,
            })
            self.store.set_state_value(
                "model-training:last-summary",
                json.dumps(training_progress_payload, separators=(",", ":")),
                started_at,
            )

            issues: list[str] = []
            rejections: list[str] = []
            calibration_diagnostics_by_horizon: dict[str, dict[str, object]] = {}
            labelled_by_horizon: dict[str, list[LabelledTrainingExample]] = {
                horizon.name: [] for horizon in self.config.prediction_horizons
            }
            raw_labelled_counts = {
                horizon.name: 0 for horizon in self.config.prediction_horizons
            }
            instruments_with_history = 0
            repository = getattr(self.market, "repository", None)
            if repository is None:
                issues.append("historical_market_repository_unavailable")
            else:
                worker_limit = min(
                    config.maximum_concurrent_instruments,
                    max(len(selected), 1),
                )
                worker_semaphore = asyncio.Semaphore(worker_limit)
                progress_lock = asyncio.Lock()
                active_instruments: set[str] = set()
                completed_instruments = 0

                async def process_training_instrument(
                    instrument_index: int,
                    instrument: Instrument,
                ) -> None:
                    nonlocal instruments_with_history, completed_instruments
                    instrument_key = _application_instrument_key(instrument)
                    local_history_ready = False
                    local_examples_by_horizon: dict[
                        str, list[LabelledTrainingExample]
                    ] = {
                        horizon.name: [] for horizon in self.config.prediction_horizons
                    }
                    stored_candles: Sequence[Candle] = ()
                    completed_candles: tuple[Candle, ...] = ()
                    observations: Sequence[MarketObservation] = ()
                    analyses: tuple[MarketAnalysis, ...] = ()
                    horizon_analyses: tuple[MarketAnalysis, ...] = ()
                    async with worker_semaphore:
                        async with progress_lock:
                            active_instruments.add(instrument_key)
                            training_progress_payload.update({
                                "current_instrument": (
                                    next(iter(active_instruments))
                                    if len(active_instruments) == 1
                                    else None
                                ),
                                "current_instruments": sorted(active_instruments),
                            })
                            self.store.set_state_value(
                                "model-training:last-summary",
                                json.dumps(
                                    training_progress_payload,
                                    separators=(",", ":"),
                                ),
                                _aware(self.clock.now_utc(), "training progress time"),
                            )
                        self.logger.info(
                            "Model training starting instrument: %d/%d key=%s "
                            "active_workers=%d/%d",
                            instrument_index,
                            len(selected),
                            instrument_key,
                            len(active_instruments),
                            worker_limit,
                        )
                        try:
                            history_start = started_at - (
                                _timeframe_duration(self.config.timeframe)
                                * config.history_candle_limit
                            )
                            stored_candles = await repository.get_candles(
                                instrument,
                                self.config.timeframe,
                                start_time=history_start,
                                end_time=started_at,
                            )
                            observations = await repository.get_observations(
                                instrument=instrument,
                                start_time=history_start,
                                end_time=started_at,
                                limit=config.maximum_observations_per_instrument,
                            )
                            completed_candles = tuple(
                                sorted(
                                    (
                                        item
                                        for item in stored_candles
                                        if item.close_time <= started_at
                                    ),
                                    key=lambda item: item.open_time,
                                )
                            )
                            if len(completed_candles) >= config.minimum_feature_history:
                                analyses = await asyncio.to_thread(
                                    learning_module.build_historical_analysis,
                                    instrument,
                                    self.config.timeframe,
                                    completed_candles,
                                    minimum_history_candles=config.minimum_feature_history,
                                    maximum_feature_lookback_candles=(
                                        config.maximum_feature_lookback
                                    ),
                                    observations=observations,
                                    maximum_feature_snapshots=(
                                        maximum_examples_per_instrument
                                    ),
                                )
                                local_history_ready = True
                                for horizon in self.config.prediction_horizons:
                                    horizon_analyses = (
                                        learning_module.sample_historical_analyses(
                                            analyses,
                                            horizon,
                                            maximum_examples_per_instrument,
                                        )
                                    )
                                    examples = await asyncio.to_thread(
                                        learning_module.label_historical_examples,
                                        horizon_analyses,
                                        completed_candles,
                                        horizon,
                                        include_directional_barrier_outcomes=(
                                            config.feature_ablation_enabled
                                        ),
                                    )
                                    local_examples_by_horizon[horizon.name].extend(
                                        examples
                                    )
                        except Exception as exc:
                            issue = f"{instrument_key}:{type(exc).__name__}"
                            issues.append(issue)
                            if cycle_id is not None:
                                self._record_issue(
                                    cycle_id,
                                    "scheduled_model_training_data",
                                    exc,
                                    instrument_key,
                                )
                        finally:
                            async with progress_lock:
                                if local_history_ready:
                                    instruments_with_history += 1
                                for horizon_name, instrument_examples in (
                                    local_examples_by_horizon.items()
                                ):
                                    raw_labelled_counts[horizon_name] += len(
                                        instrument_examples
                                    )
                                    labelled_by_horizon[horizon_name].extend(
                                        instrument_examples
                                    )
                                completed_instruments += 1
                                active_instruments.discard(instrument_key)
                                training_progress_payload.update({
                                    "instruments_processed": completed_instruments,
                                    "current_instrument": (
                                        next(iter(active_instruments))
                                        if len(active_instruments) == 1
                                        else None
                                    ),
                                    "current_instruments": sorted(active_instruments),
                                    "instruments_with_history": instruments_with_history,
                                    "labelled_examples_by_horizon": dict(raw_labelled_counts),
                                    "corporate_action_catalogue": (
                                        learning_module.corporate_action_catalogue.provenance_payload()
                                    ),
                                    "corporate_action_exclusions": (
                                        learning_module.corporate_action_diagnostics.to_payload()
                                    ),
                                    "progress_fraction": (
                                        completed_instruments / len(selected)
                                        if selected
                                        else 1.0
                                    ),
                                })
                                self.store.set_state_value(
                                    "model-training:last-summary",
                                    json.dumps(
                                        training_progress_payload,
                                        separators=(",", ":"),
                                    ),
                                    _aware(
                                        self.clock.now_utc(),
                                        "training progress time",
                                    ),
                                )
                                progress_history_ready = instruments_with_history
                                progress_counts = dict(raw_labelled_counts)
                            self.logger.info(
                                "Model training data progress: instrument=%d/%d key=%s "
                                "history_ready=%d examples=%s",
                                completed_instruments,
                                len(selected),
                                instrument_key,
                                progress_history_ready,
                                progress_counts,
                            )

                await asyncio.gather(*(
                    process_training_instrument(index, instrument)
                    for index, instrument in enumerate(selected, start=1)
                ))
                # Concurrent workers finish in nondeterministic order. Restore a stable
                # timestamp/instrument ordering before temporal purging and splitting.
                for horizon_examples in labelled_by_horizon.values():
                    horizon_examples.sort(
                        key=lambda item: (
                            item.features.as_of,
                            _application_instrument_key(item.features.instrument),
                        )
                    )

            registered = 0
            promoted = 0
            feature_ablation_results: list[dict[str, object]] = []
            feature_ablation_horizons_run = 0
            examples_counts = tuple(
                (name, raw_labelled_counts[name])
                for name in labelled_by_horizon
            )
            non_overlapping_by_horizon: dict[
                str, list[LabelledTrainingExample]
            ] = {}
            non_overlapping_counts: list[tuple[str, int]] = []
            overlap_purged_counts: list[tuple[str, int]] = []
            for horizon in self.config.prediction_horizons:
                retained, purged_count = TemporalDatasetSplitter.purge_overlapping_outcomes(
                    labelled_by_horizon[horizon.name]
                )
                non_overlapping_by_horizon[horizon.name] = list(retained)
                non_overlapping_counts.append((horizon.name, len(retained)))
                overlap_purged_counts.append(
                    (
                        horizon.name,
                        purged_count,
                    )
                )
            if instruments_with_history == 0:
                status = "insufficient_history"
            else:
                for horizon in self.config.prediction_horizons:
                    selected_examples = tuple(non_overlapping_by_horizon[horizon.name])
                    if len(selected_examples) < config.minimum_labelled_examples:
                        calibration_diagnostics_by_horizon[horizon.name] = {
                            "status": "not_attempted",
                            "labelled_example_count": len(selected_examples),
                            "minimum_labelled_examples": config.minimum_labelled_examples,
                            "rejection_reasons": ["insufficient_labelled_examples"],
                        }
                        continue
                    try:
                        split = await asyncio.to_thread(
                            learning_module.create_walk_forward_split,
                            selected_examples,
                            training_fraction=config.training_fraction,
                            validation_fraction=config.validation_fraction,
                            embargo=timedelta(seconds=config.embargo_seconds),
                            instrument_holdout_fraction=config.instrument_holdout_fraction,
                            minimum_training_instruments=(
                                config.promotion_policy.minimum_training_instruments
                                if config.instrument_holdout_fraction > 0
                                else 1
                            ),
                        )
                        # Preserve full natural-prevalence validation and held-out
                        # evaluation sets. Bound only the fit partition, after purging
                        # overlapping outcomes and splitting chronologically.
                        split = replace(
                            split,
                            training=self._sample_training_examples(
                                split.training,
                                config.maximum_examples_per_horizon,
                            ),
                        )
                        model_id = (
                            f"linear-upward-surge-{self.config.timeframe}-{horizon.name}"
                        )
                        model_version = started_at.strftime("%Y%m%dT%H%M%S%fZ")
                        if (
                            config.feature_ablation_enabled
                            and feature_ablation_horizons_run
                            < config.feature_ablation_max_horizons
                        ):
                            ablation_rows = await asyncio.to_thread(
                                learning_module.run_feature_ablation_study,
                                split,
                                model_id_prefix=(
                                    f"research-ablation-{self.config.timeframe}-"
                                    f"{horizon.name}"
                                ),
                                model_version=model_version,
                            )
                            feature_ablation_results.extend(
                                {"horizon_name": horizon.name, **item}
                                for item in ablation_rows
                            )
                            if config.directional_barrier_walk_forward_enabled:
                                try:
                                    walk_forward_result = await asyncio.to_thread(
                                        learning_module.run_directional_barrier_walk_forward_study,
                                        selected_examples,
                                        time_fold_count=(
                                            config.directional_barrier_walk_forward_time_folds
                                        ),
                                        instrument_group_count=(
                                            config.directional_barrier_walk_forward_instrument_groups
                                        ),
                                        minimum_training_instruments=(
                                            config.promotion_policy.minimum_training_instruments
                                        ),
                                        maximum_training_examples_per_fold=(
                                            config.directional_barrier_walk_forward_max_training_examples
                                        ),
                                        compare_terminal_direction_baseline=(
                                            config.directional_barrier_compare_terminal_direction
                                        ),
                                    )
                                except Exception as exc:
                                    walk_forward_result = {
                                        "experiment": (
                                            "directional_barrier_walk_forward_research"
                                        ),
                                        "status": "failed",
                                        "calibrated": False,
                                        "error_type": type(exc).__name__,
                                    }
                                feature_ablation_results.append({
                                    "horizon_name": horizon.name,
                                    **walk_forward_result,
                                })
                            feature_ablation_horizons_run += 1
                        candidate = await asyncio.to_thread(
                            learning_module.train_candidate,
                            split,
                            model_id=model_id,
                            model_version=model_version,
                        )
                        calibration_diagnostics_by_horizon[horizon.name] = (
                            dict(candidate.calibration_diagnostics)
                            if candidate.calibration_diagnostics is not None
                            else {
                                "status": "unavailable",
                                "rejection_reasons": ["trainer_did_not_return_diagnostics"],
                            }
                        )
                        self.model_registry.register_candidate(candidate)
                        registered += 1
                        try:
                            self.model_registry.promote_candidate(
                                model_id,
                                model_version,
                                config.promotion_policy,
                            )
                        except ModelPromotionRejectedError as exc:
                            rejections.append(f"{horizon.name}:{str(exc)}")
                        else:
                            promoted += 1
                    except Exception as exc:
                        if horizon.name not in calibration_diagnostics_by_horizon:
                            calibration_diagnostics_by_horizon[horizon.name] = {
                                "status": "unavailable",
                                "rejection_reasons": [
                                    f"candidate_training_error:{type(exc).__name__}"
                                ],
                            }
                        issues.append(f"{horizon.name}:{type(exc).__name__}")
                        if cycle_id is not None:
                            self._record_issue(
                                cycle_id,
                                "scheduled_model_training_candidate",
                                exc,
                                None,
                            )

                active_router = RegistryPredictionModel(
                    self.model_registry,
                    self.config.prediction_horizons,
                    surge_label_configuration_fingerprint=(
                        learning_module.outcome_labeler.configuration_fingerprint
                    ),
                    timeframe=self.config.timeframe,
                )
                active_horizon_count = sum(
                    active_router.is_calibrated_for(horizon)
                    for horizon in self.config.prediction_horizons
                )
                paper_router = RegistryPredictionModel(
                    self.model_registry,
                    self.config.prediction_horizons,
                    surge_label_configuration_fingerprint=(
                        learning_module.outcome_labeler.configuration_fingerprint
                    ),
                    timeframe=self.config.timeframe,
                    allow_candidate_fallback=True,
                )
                paper_ready_horizon_count = sum(
                    paper_router.is_calibrated_for(horizon)
                    for horizon in self.config.prediction_horizons
                )
                if self.prediction is None and paper_ready_horizon_count:
                    self.prediction = AIPredictionDecisionModule(
                        model=paper_router,
                        config=_runtime_prediction_config(self.config),
                        decision_policy=DecisionPolicy(signal_mode="surge_only"),
                        clock=self.clock,
                    )

                if active_horizon_count == len(self.config.prediction_horizons):
                    status = "promoted" if promoted else "candidate_rejected"
                elif active_horizon_count:
                    status = "partial_promotion"
                elif registered or rejections:
                    status = "candidate_rejected"
                else:
                    status = "insufficient_labels"

            completed_at = _aware(self.clock.now_utc(), "training completion")
            summary = ModelTrainingCycleSummary(
                training_id=training_id,
                status=status,
                started_at=started_at,
                completed_at=completed_at,
                instruments_considered=len(selected),
                instruments_with_history=instruments_with_history,
                labelled_examples_by_horizon=examples_counts,
                candidates_registered=registered,
                models_promoted=promoted,
                rejections=tuple(rejections),
                issues=tuple(issues),
                non_overlapping_examples_by_horizon=tuple(non_overlapping_counts),
                overlapping_outcome_windows_purged_by_horizon=tuple(overlap_purged_counts),
                feature_ablation_enabled=config.feature_ablation_enabled,
                feature_ablation_horizons_run=feature_ablation_horizons_run,
                feature_ablation_results=tuple(feature_ablation_results),
                calibration_diagnostics_by_horizon=tuple(
                    (name, calibration_diagnostics_by_horizon[name])
                    for name in sorted(calibration_diagnostics_by_horizon)
                ),
                corporate_action_catalogue_provenance=(
                    learning_module.corporate_action_catalogue.provenance_payload()
                ),
                corporate_action_exclusion_diagnostics=(
                    learning_module.corporate_action_diagnostics.to_payload()
                ),
            )
            summary_payload = summary.to_payload()
            summary_payload["directional_barrier_walk_forward_enabled"] = (
                config.directional_barrier_walk_forward_enabled
            )
            summary_payload["directional_barrier_walk_forward_time_folds"] = (
                config.directional_barrier_walk_forward_time_folds
            )
            summary_payload["directional_barrier_walk_forward_instrument_groups"] = (
                config.directional_barrier_walk_forward_instrument_groups
            )
            summary_payload["directional_barrier_walk_forward_max_training_examples"] = (
                config.directional_barrier_walk_forward_max_training_examples
            )
            summary_payload["directional_barrier_compare_terminal_direction"] = (
                config.directional_barrier_compare_terminal_direction
            )
            summary_payload["training_config_fingerprint"] = (
                training_config_fingerprint
            )
            summary_payload["surge_label_configuration_fingerprint"] = (
                surge_label_configuration_fingerprint
            )
            summary_payload["feature_schema_version"] = _FEATURE_SCHEMA_VERSION
            summary_payload["market_feature_definition_version"] = (
                _MARKET_FEATURE_DEFINITION_VERSION
            )
            summary_payload["calibration_method_version"] = (
                _CALIBRATION_METHOD_VERSION
            )
            summary_payload["model_candidate_evaluation_version"] = (
                _MODEL_CANDIDATE_EVALUATION_VERSION
            )
            summary_payload["outcome_sampling_method_version"] = (
                _OUTCOME_SAMPLING_METHOD_VERSION
            )
            summary_payload["instruments_processed"] = len(selected)
            summary_payload["maximum_concurrent_instruments"] = (
                config.maximum_concurrent_instruments
            )
            summary_payload["current_instrument"] = None
            summary_payload["maximum_examples_per_instrument"] = (
                maximum_examples_per_instrument
            )
            summary_payload["historical_snapshot_multiplier"] = (
                config.historical_snapshot_multiplier
            )
            summary_payload["progress_fraction"] = 1.0
            summary_payload["training_data_sampling"] = (
                "uniform_time_span_with_non_overlapping_horizon_outcomes"
            )
            self.store.set_state_value(
                "model-training:last-summary",
                json.dumps(summary_payload, separators=(",", ":")),
                completed_at,
            )
            self.logger.info(
                "Scheduled model training completed: status=%s candidates=%d promoted=%d",
                summary.status,
                summary.candidates_registered,
                summary.models_promoted,
            )
            return summary

    @staticmethod
    def _sample_training_examples(
        examples: Sequence[LabelledTrainingExample],
        maximum_count: int,
    ) -> tuple[LabelledTrainingExample, ...]:
        """Sample chronological fit rows evenly per instrument, not per timestamp.

        Cross-asset timestamp bucketing can waste most of a small cap on the same
        few timestamps and undersample each instrument's short-lived precursors.
        This sampler first allocates a near-equal quota per instrument, then spreads
        that instrument's selections across its full fit period. Calibration and
        test partitions are never passed through this sampler.
        """
        if maximum_count < 1 or not examples:
            return ()
        groups: dict[str, list[LabelledTrainingExample]] = {}
        for example in examples:
            key = _instrument_provenance_key(example.features.instrument)
            groups.setdefault(key, []).append(example)
        ordered = {
            key: sorted(items, key=lambda item: item.features.as_of)
            for key, items in sorted(groups.items())
        }
        total = sum(len(items) for items in ordered.values())
        if total <= maximum_count:
            return tuple(
                item
                for key in ordered
                for item in ordered[key]
            )
        if maximum_count < len(ordered):
            selected_keys = sorted(
                ordered,
                key=lambda key: (-len(ordered[key]), key),
            )[:maximum_count]
            return tuple(
                ordered[key][-1]
                for key in selected_keys
            )

        # Allocate proportionally to available rows while ensuring that small
        # markets do not consume the whole fit budget.
        quotas = {
            key: min(
                len(items),
                max(1, (maximum_count * len(items)) // total),
            )
            for key, items in ordered.items()
        }
        assigned = sum(quotas.values())
        while assigned > maximum_count:
            candidates = [
                key for key in ordered if quotas[key] > 1
            ]
            if not candidates:
                break
            key = max(candidates, key=lambda item: (quotas[item], item))
            quotas[key] -= 1
            assigned -= 1
        while assigned < maximum_count:
            candidates = [
                key for key in ordered if quotas[key] < len(ordered[key])
            ]
            if not candidates:
                break
            key = max(
                candidates,
                key=lambda item: (len(ordered[item]) - quotas[item], item),
            )
            quotas[key] += 1
            assigned += 1

        selected: list[LabelledTrainingExample] = []
        for key, items in ordered.items():
            quota = quotas[key]
            if quota >= len(items):
                chosen = items
            elif quota == 1:
                chosen = [items[-1]]
            else:
                indices = {
                    round(index * (len(items) - 1) / (quota - 1))
                    for index in range(quota)
                }
                chosen = [items[index] for index in sorted(indices)]
            selected.extend(chosen)
        selected.sort(
            key=lambda item: (
                item.features.as_of,
                _instrument_provenance_key(item.features.instrument),
            )
        )
        return tuple(selected)

    def _rotated_instrument_universe(
        self,
        instruments: Sequence[Instrument],
        scope: str,
    ) -> tuple[Instrument, ...]:
        """Return the full discovered instrument set in persisted rotation order."""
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
        return ordered[start:] + ordered[:start]

    def _select_training_instruments(
        self,
        instruments: Sequence[Instrument],
        scope: str,
        maximum_instruments: int,
    ) -> tuple[Instrument, ...]:
        """Use every discovered training market unless an explicit cap is configured."""
        rotated = self._rotated_instrument_universe(instruments, scope)
        if maximum_instruments == 0:
            return rotated
        return rotated[:maximum_instruments]

    def _select_instrument_batch(
        self,
        instruments: Sequence[Instrument],
        scope: str,
    ) -> tuple[Instrument, ...]:
        """Select the bounded live-inference batch, separately from model training."""
        rotated = self._rotated_instrument_universe(instruments, scope)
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
            raise InsufficientLiveCandleHistoryError(
                "Insufficient candles for baseline features "
                f"({len(candles)} available; "
                f"{self.config.minimum_history_candles} required)."
            )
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
            reasons=(
                (*decision.reasons, "paper_experimental_candidate_model")
                if assessment.forecast.model_registry_status == "candidate"
                else decision.reasons
            ),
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
        *,
        model_registry_status: str = "unregistered",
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
            model_id=decision.model_id,
            model_version=decision.model_version,
            model_registry_status=model_registry_status,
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
        root_cause: BaseException = error
        while root_cause.__cause__ is not None:
            root_cause = root_cause.__cause__
        detail = str(error).strip()
        if root_cause is not error:
            detail = (
                f"{detail} | caused by {type(root_cause).__name__}: "
                f"{str(root_cause).strip()}"
            )
        self.logger.warning(
            "Application cycle %s degraded at %s (%s: %s).",
            cycle_id,
            stage,
            type(error).__name__,
            detail[:500],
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


class RegistryPredictionModel:
    """Route horizons to active models, with an opt-in paper candidate fallback."""

    def __init__(
        self,
        registry: SQLiteModelRegistry,
        horizons: Sequence[PredictionHorizon],
        surge_label_configuration_fingerprint: str = (
            _DEFAULT_SURGE_LABEL_CONFIGURATION_FINGERPRINT
        ),
        timeframe: str = "1m",
        allow_candidate_fallback: bool = False,
        candidate_fallback_policy: ModelPromotionPolicy | None = None,
    ) -> None:
        if not horizons:
            raise ValueError("Registry prediction router requires at least one horizon.")
        if not surge_label_configuration_fingerprint or not re.fullmatch(
            r"[a-f0-9]{64}", surge_label_configuration_fingerprint
        ):
            raise ValueError("Registry router surge label configuration fingerprint is invalid.")
        if not isinstance(allow_candidate_fallback, bool):
            raise ValueError("Candidate fallback setting must be boolean.")
        self.registry = registry
        self.horizons = {horizon.name: horizon for horizon in horizons}
        self.surge_label_configuration_fingerprint = (
            surge_label_configuration_fingerprint
        )
        self.timeframe = timeframe.strip()
        self.allow_candidate_fallback = allow_candidate_fallback
        self.candidate_fallback_policy = candidate_fallback_policy or ModelPromotionPolicy()
        _timeframe_duration(self.timeframe)

    def _compatible_model(
        self,
        model: RegisteredPredictionModel | None,
        horizon: PredictionHorizon,
    ) -> bool:
        return bool(
            model is not None
            and model.horizon == horizon
            and model.calibrated
            and getattr(model, "timeframe", "1m") == self.timeframe
            and getattr(model, "surge_label_version", 0) == 5
            and getattr(model, "calibration_method_version", 1)
            == _CALIBRATION_METHOD_VERSION
            and getattr(model, "outcome_sampling_method_version", 1)
            == _OUTCOME_SAMPLING_METHOD_VERSION
            and getattr(model, "feature_schema_version", 1) == _FEATURE_SCHEMA_VERSION
            and getattr(model, "market_feature_definition_version", 1)
            == _MARKET_FEATURE_DEFINITION_VERSION
            and getattr(model, "surge_label_configuration_fingerprint", "")
            == self.surge_label_configuration_fingerprint
        )

    def _model_for_horizon(
        self,
        horizon: PredictionHorizon,
    ) -> tuple[RegisteredPredictionModel | None, str | None]:
        active = self.registry.get_active_model(horizon.name)
        if self._compatible_model(active, horizon):
            return active, "active"
        if self.allow_candidate_fallback:
            candidate = self.registry.get_latest_paper_candidate_model(
                horizon,
                timeframe=self.timeframe,
                surge_label_configuration_fingerprint=(
                    self.surge_label_configuration_fingerprint
                ),
                policy=self.candidate_fallback_policy,
            )
            if self._compatible_model(candidate, horizon):
                return candidate, "candidate"
        return None, None

    def candidate_fallback_diagnostics(
        self,
        *,
        recent_limit: int = 3,
    ) -> dict[str, object]:
        """Report read-only paper-candidate fallback gate results per horizon."""
        if not self.allow_candidate_fallback:
            return {
                "enabled": False,
                "reason": "paper_candidate_fallback_disabled",
                "by_horizon": {},
            }
        return {
            "enabled": True,
            "by_horizon": {
                name: self.registry.paper_candidate_fallback_diagnostics(
                    horizon,
                    timeframe=self.timeframe,
                    surge_label_configuration_fingerprint=(
                        self.surge_label_configuration_fingerprint
                    ),
                    policy=self.candidate_fallback_policy,
                    recent_limit=recent_limit,
                )
                for name, horizon in self.horizons.items()
            },
        }

    def horizon_diagnostics(self) -> dict[str, dict[str, object]]:
        """Describe active/candidate inference availability independently per horizon."""
        diagnostics: dict[str, dict[str, object]] = {}
        for name, horizon in self.horizons.items():
            model, registry_status = self._model_for_horizon(horizon)
            artifact = getattr(model, "artifact", None)
            diagnostics[name] = {
                "available": model is not None,
                "registry_status": registry_status or "unavailable",
                "model_id": getattr(artifact, "model_id", None),
                "model_version": getattr(artifact, "model_version", None),
            }
        return diagnostics

    @property
    def calibrated(self) -> bool:
        """True when at least one configured horizon has a safe inference model."""
        return any(self.is_calibrated_for(name) for name in self.horizons)

    def is_calibrated_for(self, horizon: PredictionHorizon | str) -> bool:
        """Check active or explicitly enabled paper-candidate coverage per horizon."""
        name = horizon.name if isinstance(horizon, PredictionHorizon) else horizon
        configured = self.horizons.get(name)
        if configured is None:
            return False
        model, _ = self._model_for_horizon(configured)
        return model is not None

    def predict(
        self,
        features: PredictionFeatures,
        horizon: PredictionHorizon,
    ) -> ModelForecast:
        if features.timeframe != self.timeframe:
            raise ModelTrainingError(
                "Registry prediction router requires features from its configured timeframe."
            )
        if horizon.name not in self.horizons or self.horizons[horizon.name] != horizon:
            raise ModelTrainingError("Requested horizon is not configured in the registry router.")
        model, registry_status = self._model_for_horizon(horizon)
        if model is None or registry_status is None:
            raise ModelTrainingError(
                f"No calibrated upward-surge model is registered for horizon {horizon.name}."
            )
        forecast = model.predict(features, horizon)
        return replace(forecast, model_registry_status=registry_status)


class _ExecutionMarketDataSource:
    """Adapt the market-intelligence facade to FOUNDATION's read-only data port."""

    def __init__(self, market: MarketIntelligenceModule) -> None:
        self.market = market

    @property
    def exchange_id(self) -> str:
        return self.market.settings.default_exchange

    async def list_instruments(
        self,
        market_type: str | None = None,
    ) -> Sequence[Instrument]:
        return await self.market.discover_instruments(
            exchange_id=self.exchange_id,
            market_type=market_type or "crypto",
            active_only=True,
        )

    async def get_ticker(self, instrument: Instrument) -> MarketTicker:
        return await self.market.get_ticker(instrument, persist=False)


class LocalApplicationRuntime:
    """Own the module dependencies for a local, paper-only application session."""

    def __init__(
        self,
        *,
        settings: AppSettings,
        foundation: FoundationModule,
        market: MarketIntelligenceModule,
        trading: TradingExecutionModule,
        registry: SQLiteModelRegistry,
        orchestrator: LocalApplicationOrchestrator,
        dashboard: LocalDashboardServer,
        logger: logging.Logger,
    ) -> None:
        self.settings = settings
        self.foundation = foundation
        self.market = market
        self.trading = trading
        self.registry = registry
        self.orchestrator = orchestrator
        self.dashboard = dashboard
        self.logger = logger
        self._closed = False

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        *,
        market_adapters: Sequence[MarketExchangeAdapter] | None = None,
        feature_providers: Sequence[MarketFeatureProvider] = (),
        model_artifact_adapters: Sequence[ModelArtifactAdapter] = (),
    ) -> LocalApplicationRuntime:
        """Create the local paper platform from process variables or a mapping."""
        settings_store: DashboardSettingsStore | None
        if environ is None:
            # Load the operator's .env once, then layer validated local dashboard
            # overrides on top. Secrets remain process/.env-only and are never
            # copied into the settings store.
            AppSettings.from_env()
            settings_base_environment: Mapping[str, str] = dict(os.environ)
            settings_store = DashboardSettingsStore()
            source: Mapping[str, str] = settings_store.merge(settings_base_environment)
            settings = AppSettings.from_env(source)
            foundation = FoundationModule(settings=settings)
        else:
            settings_base_environment = dict(environ)
            source = environ
            settings = AppSettings.from_env(environ)
            foundation = FoundationModule(settings=settings)
            # Explicit mappings are used by tests and tooling; they must not
            # read or mutate the owner's persistent local settings file.
            settings_store = None
        active_settings_environment = dict(source)
        context = foundation.create_context()

        market_config = MarketIntelligenceConfig.from_env(source)
        paper_config = PaperExecutionConfig.from_env(source)
        application_source = dict(source)
        application_source.setdefault("APP_QUOTE_ASSET", paper_config.quote_asset)
        runtime_config = ApplicationRuntimeConfig.from_env(application_source)
        training_runtime_config = ModelTrainingRuntimeConfig.from_env(source)
        corporate_action_catalogue_path = source.get(
            "APP_CORPORATE_ACTION_CATALOGUE_PATH",
            "data/corporate_action_catalogue.json",
        ).strip()
        if not corporate_action_catalogue_path:
            raise ValueError("APP_CORPORATE_ACTION_CATALOGUE_PATH cannot be empty.")
        corporate_action_catalogue = CorporateActionCatalogue.load(
            corporate_action_catalogue_path
        )
        corporate_action_diagnostics = CorporateActionDiagnostics()
        selected_feature_providers = list(feature_providers)
        provider_namespaces = {
            provider.namespace.strip().lower() for provider in selected_feature_providers
        }
        # This provider consumes both watchlist microstructure observations and
        # broad all-symbol quote snapshots. Register it when either source is enabled.
        if (
            (
                market_config.spot_microstructure_capture_enabled
                or market_config.spot_quote_snapshot_capture_enabled
            )
            and "spot_flow" not in provider_namespaces
        ):
            selected_feature_providers.append(SpotMicrostructureFeatureProvider())
            provider_namespaces.add("spot_flow")
        if (
            market_config.spot_depth_capture_enabled
            and "spot_depth" not in provider_namespaces
        ):
            selected_feature_providers.append(SpotDepthFeatureProvider())
        registry_path = source.get(
            "APP_MODEL_REGISTRY_DATABASE_PATH",
            "data/model_registry.sqlite3",
        )
        cls._validate_database_paths(
            {
                "market data": market_config.sqlite_database_path,
                "paper trading": str(paper_config.database_path),
                "application audit": runtime_config.database_path,
                "model registry": registry_path,
            }
        )

        market = MarketIntelligenceModule(
            settings=settings, config=market_config, adapters=market_adapters,
            logger=context.logger, feature_providers=selected_feature_providers,
            corporate_action_catalogue=corporate_action_catalogue,
            corporate_action_diagnostics=CorporateActionDiagnostics(),
        )
        learning_module = LearningApplicationModule(
            outcome_labeler=HistoricalOutcomeLabeler(
                surge_stop_loss_fraction=runtime_config.stop_loss_fraction,
                trailing_activation_fraction=runtime_config.trailing_activation_fraction,
                trailing_distance_fraction=runtime_config.trailing_distance_fraction,
                corporate_action_catalogue=corporate_action_catalogue,
                corporate_action_diagnostics=corporate_action_diagnostics,
            ),
            corporate_action_catalogue=corporate_action_catalogue,
            corporate_action_diagnostics=corporate_action_diagnostics,
            model_trainer=LinearModelTrainer(LinearModelTrainingConfig(
                epochs=training_runtime_config.training_epochs,
                minimum_training_samples=training_runtime_config.minimum_training_samples,
                minimum_calibration_samples=training_runtime_config.minimum_calibration_samples,
                minimum_calibration_class_samples=(
                    training_runtime_config.promotion_policy.minimum_calibration_class_samples
                ),
                maximum_calibration_ece=float(
                    training_runtime_config.promotion_policy.maximum_calibration_ece
                ),
                paper_fee_rate=paper_config.fee_rate,
                paper_slippage_basis_points=paper_config.slippage_basis_points,
            )),
            feature_engine=market.feature_engine,
            context_engine=market.context_engine,
            quality_validator=market.quality_validator,
        )
        execution_source = _ExecutionMarketDataSource(market)
        trading = TradingExecutionModule(
            market_data_source=execution_source,
            config=paper_config,
            clock=context.clock,
        )
        registry = SQLiteModelRegistry(registry_path, artifact_adapters=model_artifact_adapters)
        app_store = ApplicationRunStore(runtime_config.database_path)

        # Keep a live registry router attached even before its first model is
        # promoted. It observes newly promoted horizons independently while the
        # background trainer continues with the remaining horizons.
        model_router = RegistryPredictionModel(
            registry,
            runtime_config.prediction_horizons,
            surge_label_configuration_fingerprint=(
                learning_module.outcome_labeler.configuration_fingerprint
            ),
            timeframe=runtime_config.timeframe,
            # This runtime is backed exclusively by the local paper executor.
            # Production registry promotion remains governed by its full cost gate.
            allow_candidate_fallback=True,
        )
        prediction: AIPredictionDecisionModule | None = AIPredictionDecisionModule(
            model=model_router,
            config=_runtime_prediction_config(runtime_config),
            decision_policy=DecisionPolicy(signal_mode="surge_only"),
            clock=context.clock,
        )

        orchestrator = LocalApplicationOrchestrator(
            market=market,
            trading=trading,
            prediction=prediction,
            config=runtime_config,
            store=app_store,
            clock=context.clock,
            logger=context.logger,
            learning_module=learning_module,
            model_registry=registry,
            model_training_config=training_runtime_config,
        )
        dashboard_host = source.get("APP_DASHBOARD_HOST", "127.0.0.1")
        dashboard_port = int(source.get("APP_DASHBOARD_PORT", "8765"))
        dashboard = LocalDashboardServer(
            orchestrator,
            host=dashboard_host,
            port=dashboard_port,
            settings_store=settings_store,
            settings_base_environment=settings_base_environment,
            active_settings_environment=active_settings_environment,
        )
        return cls(
            settings=settings,
            foundation=foundation,
            market=market,
            trading=trading,
            registry=registry,
            orchestrator=orchestrator,
            dashboard=dashboard,
            logger=context.logger,
        )

    @staticmethod
    def _validate_database_paths(paths: Mapping[str, str]) -> None:
        """Reject accidental sharing between the four local SQLite databases."""
        resolved: dict[str, str] = {}
        for label, path in paths.items():
            if path == ":memory:":
                continue
            canonical = str(Path(path).expanduser().resolve())
            if canonical in resolved:
                raise ValueError(
                    f"The {label} database must be separate from "
                    f"the {resolved[canonical]} database."
                )
            resolved[canonical] = label

    @property
    def dashboard_url(self) -> str:
        return self.dashboard.url

    def start_dashboard(self) -> str:
        """Start the loopback-only dashboard and return its local URL."""
        self._ensure_open()
        return self.dashboard.start()

    async def run_forever(self) -> None:
        """Start the dashboard and scheduled paper cycles until stopped."""
        self._ensure_open()
        try:
            url = self.start_dashboard()
            self.logger.info("Local paper-trading dashboard available at %s", url)
            await self.orchestrator.run_forever()
        finally:
            # Also close every store/client when dashboard binding or startup fails.
            await self.close()

    def request_stop(self) -> str:
        return self.orchestrator.request_stop()

    async def run_cycle(self) -> ApplicationCycleSummary:
        self._ensure_open()
        return await self.orchestrator.run_cycle()

    async def close(self) -> None:
        if self._closed:
            return
        self.dashboard.close()
        self.orchestrator.close()
        await self.trading.close()
        await self.market.close()
        self.registry.close()
        self._closed = True

    def _ensure_open(self) -> None:
        if self._closed:
            raise LearningApplicationError("Local application runtime is closed.")


async def run_local_application(environ: Mapping[str, str] | None = None) -> None:
    """Executable local paper application entry point."""
    runtime = LocalApplicationRuntime.from_env(environ)
    await runtime.run_forever()


def main() -> None:
    """Start the local application from a Python module invocation."""
    asyncio.run(run_local_application())


class _DashboardResponseStream(Protocol):
    def write(self, data: bytes) -> int:
        """Write response bytes to the client socket."""


class _DashboardResponseHandler(Protocol):
    @property
    def wfile(self) -> _DashboardResponseStream: ...

    def send_response(self, code: int, message: str | None = None) -> None: ...
    def send_header(self, keyword: str, value: str) -> None: ...
    def end_headers(self) -> None: ...


def _send_dashboard_http_response(
    handler: _DashboardResponseHandler,
    status: int,
    body: bytes,
    content_type: str,
    *,
    extra_headers: Sequence[tuple[str, str]] = (),
) -> bool:
    """Write a dashboard response, quietly handling clients that disconnect.

    Browsers routinely cancel requests when navigating or refreshing. Only the
    expected socket-disconnect exceptions are suppressed; unrelated I/O errors
    continue to surface through the normal server error path.
    """
    try:
        handler.send_response(status)
        handler.send_header("Content-Type", content_type)
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", "no-store")
        for name, value in extra_headers:
            handler.send_header(name, value)
        handler.end_headers()
        if body:
            handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        return False
    return True


def _validate_dashboard_settings_environment(environ: Mapping[str, str]) -> None:
    """Validate all dependent runtime configuration before saving dashboard changes."""
    AppSettings.from_env(environ)
    market_config = MarketIntelligenceConfig.from_env(environ)
    paper_config = PaperExecutionConfig.from_env(environ)
    application_source = dict(environ)
    application_source.setdefault("APP_QUOTE_ASSET", paper_config.quote_asset)
    runtime_config = ApplicationRuntimeConfig.from_env(application_source)
    ModelTrainingRuntimeConfig.from_env(environ)

    dashboard_host = environ.get("APP_DASHBOARD_HOST", "127.0.0.1")
    dashboard_port = int(environ.get("APP_DASHBOARD_PORT", "8765"))
    if dashboard_host not in {"127.0.0.1", "::1"}:
        raise ValueError("APP_DASHBOARD_HOST must be a loopback address.")
    if not 0 <= dashboard_port <= 65535:
        raise ValueError("APP_DASHBOARD_PORT must be between 0 and 65535.")

    LocalApplicationRuntime._validate_database_paths(
        {
            "market data": market_config.sqlite_database_path,
            "paper trading": str(paper_config.database_path),
            "application audit": runtime_config.database_path,
            "model registry": environ.get(
                "APP_MODEL_REGISTRY_DATABASE_PATH",
                "data/model_registry.sqlite3",
            ),
        }
    )


class LocalDashboardServer:
    """Loopback-only dashboard with local configuration management."""

    def __init__(
        self,
        application: LocalApplicationOrchestrator,
        *,
        host: str = "127.0.0.1",
        port: int = 8765,
        settings_store: DashboardSettingsStore | None = None,
        settings_base_environment: Mapping[str, str] | None = None,
        active_settings_environment: Mapping[str, str] | None = None,
    ) -> None:
        if host not in {"127.0.0.1", "::1"}:
            raise ValueError("The local dashboard may bind only to a loopback address.")
        if not 0 <= port <= 65535:
            raise ValueError("Dashboard port must be between zero and 65535.")
        self.application = application
        self.host = host
        self.settings_store = settings_store
        self.settings_base_environment = dict(settings_base_environment or {})
        self.active_settings_environment = dict(active_settings_environment or {})

        class RequestHandler(BaseHTTPRequestHandler):
            """Local status and manual-training handlers bound to one orchestrator."""

            def do_GET(self) -> None:
                path = urlsplit(self.path).path
                if path == "/":
                    self._send(
                        200,
                        LocalDashboardServer._dashboard_html().encode("utf-8"),
                        "text/html; charset=utf-8",
                    )
                    return
                if path == "/api/health":
                    snapshot = application.health_snapshot()
                    last_cycle = snapshot.last_cycle
                    self._send_json(
                        200,
                        {
                            "scheduler_running": snapshot.scheduler_running,
                            "model_ready": snapshot.model_ready,
                            "quote_asset": snapshot.quote_asset,
                            "protective_exit_monitor_running": (
                                snapshot.protective_exit_monitor_running
                            ),
                            "protective_exit_monitor_interval_seconds": (
                                snapshot.protective_exit_monitor_interval_seconds
                            ),
                            "protective_exit_monitor_checks": (
                                snapshot.protective_exit_monitor_checks
                            ),
                            "protective_exit_monitor_errors": (
                                snapshot.protective_exit_monitor_errors
                            ),
                            "protective_exit_monitor_last_checked_at": (
                                snapshot.protective_exit_monitor_last_checked_at.isoformat()
                                if snapshot.protective_exit_monitor_last_checked_at is not None
                                else None
                            ),
                            "trading_mode": "paper",
                            "live_trading_enabled": False,
                            "last_cycle": (
                                LocalDashboardServer._cycle_payload(last_cycle)
                                if last_cycle is not None
                                else None
                            ),
                        },
                    )
                    return
                if path == "/api/logs":
                    query = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
                    limit_values = query.get("limit", [])
                    if len(limit_values) > 1:
                        self._send_json(
                            400,
                            {
                                "status": "invalid_request",
                                "error": "log_limit_must_appear_once",
                            },
                        )
                        return
                    limit_text = limit_values[0] if limit_values else "250"
                    if not limit_text.isdecimal():
                        self._send_json(
                            400,
                            {
                                "status": "invalid_request",
                                "error": "log_limit_must_be_a_positive_integer",
                            },
                        )
                        return
                    limit = int(limit_text)
                    if not 1 <= limit <= 500:
                        self._send_json(
                            400,
                            {
                                "status": "invalid_request",
                                "error": "log_limit_out_of_range",
                                "minimum": 1,
                                "maximum": 500,
                            },
                        )
                        return
                    entries = recent_application_logs(limit)
                    self._send_json(
                        200,
                        {
                            "entries": entries,
                            "count": len(entries),
                            "limit": limit,
                            "buffer_capacity": APPLICATION_LOG_BUFFER_CAPACITY,
                        },
                    )
                    return
                if path == "/api/cycles":
                    self._send_json(
                        200,
                        [
                            LocalDashboardServer._cycle_payload(item)
                            for item in application.recent_cycles()
                        ],
                    )
                    return
                if path == "/api/decisions":
                    self._send_json(200, application.recent_decisions())
                    return
                if path == "/api/decision-diagnostics":
                    self._send_json(200, application.decision_diagnostics())
                    return
                if path == "/api/training":
                    stored_summary = application.training_status()
                    if stored_summary is None:
                        payload: dict[str, object] = {
                            "status": "not_run",
                            "summary_compatibility": {
                                "status": "not_available",
                                "compatible": False,
                                "reasons": ["no_persisted_training_summary"],
                            },
                        }
                    else:
                        payload = dict(stored_summary)
                        payload["summary_compatibility"] = (
                            _training_summary_compatibility(stored_summary)
                        )
                    payload["runtime_task_running"] = application.training_task_running
                    payload["scheduler_running"] = application.is_running
                    payload["training_enabled"] = (
                        application.model_training_config is not None
                        and application.model_training_config.enabled
                    )
                    self._send_json(200, payload)
                    return
                if path == "/api/models":
                    self._send_json(200, application.model_versions())
                    return
                if path == "/api/portfolio":
                    query = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
                    try:
                        offset_values = query.get("closed_offset", ["0"])
                        limit_values = query.get("closed_limit", ["50"])
                        if len(offset_values) != 1 or len(limit_values) != 1:
                            raise ValueError("Pagination parameters must appear once.")
                        offset_text, limit_text = offset_values[0], limit_values[0]
                        if not offset_text.isdecimal() or not limit_text.isdecimal():
                            raise ValueError("Pagination parameters must be non-negative integers.")
                        payload = application.paper_portfolio_status(
                            closed_offset=int(offset_text),
                            closed_limit=int(limit_text),
                        )
                    except ValueError:
                        self._send_json(
                            400,
                            {
                                "status": "invalid_request",
                                "error": "invalid_closed_position_pagination",
                            },
                        )
                    except Exception:
                        self._send_json(
                            503,
                            {
                                "status": "unavailable",
                                "error": "paper_portfolio_unavailable",
                            },
                        )
                    else:
                        self._send_json(200, payload)
                    return
                if path == "/api/reconciliation":
                    try:
                        payload = application.paper_reconciliation_status()
                    except Exception:
                        self._send_json(
                            503,
                            {
                                "status": "unavailable",
                                "consistent": None,
                                "issues": ["paper_reconciliation_unavailable"],
                            },
                        )
                    else:
                        self._send_json(200, payload)
                    return
                if path == "/api/history-bootstrap":
                    self._send_json(200, application.history_bootstrap_status())
                    return
                if path == "/api/quote-capture":
                    try:
                        self._send_json(200, application.quote_capture_status())
                    except Exception:
                        self._send_json(
                            503,
                            {"status": "unavailable", "error": "quote_capture_status_unavailable"},
                        )
                    return
                if path == "/api/settings":
                    if self.server_settings_store is None:
                        self._send_json(
                            503,
                            {
                                "status": "unavailable",
                                "message": "Settings are unavailable for this runtime.",
                            },
                        )
                    else:
                        try:
                            payload = self.server_settings_store.describe(
                                self.server_settings_base_environment,
                                self.server_active_settings_environment,
                            )
                        except DashboardSettingsError:
                            self._send_json(
                                503,
                                {
                                    "status": "unavailable",
                                    "message": "The local settings file could not be read.",
                                },
                            )
                        else:
                            self._send_json(200, payload)
                    return
                self._send_json(404, {"error": "not_found"})

            server_settings_store: DashboardSettingsStore | None = None
            server_settings_base_environment: Mapping[str, str] = {}
            server_active_settings_environment: Mapping[str, str] = {}

            def do_POST(self) -> None:
                path = urlsplit(self.path).path
                if path not in {
                    "/api/training/run",
                    "/api/runtime/stop",
                    "/api/settings",
                }:
                    _send_dashboard_http_response(
                        self,
                        405,
                        b"",
                        "text/plain; charset=utf-8",
                        extra_headers=(("Allow", "GET, POST"),),
                    )
                    return

                origin = self.headers.get("Origin")
                if origin:
                    origin_netloc = urlsplit(origin).netloc.casefold()
                    request_host = self.headers.get("Host", "").casefold()
                    if not origin_netloc or origin_netloc != request_host:
                        self._send_json(
                            403,
                            {
                                "status": "forbidden",
                                "message": "Dashboard actions must be same-origin.",
                            },
                        )
                        return

                if path == "/api/runtime/stop":
                    stop_status = application.request_stop()
                    if stop_status == "stopping":
                        self._send_json(
                            202,
                            {
                                "status": "stopping",
                                "message": (
                                    "Graceful stop accepted. The active cycle and "
                                    "background tasks will finish before the dashboard closes."
                                ),
                            },
                        )
                    elif stop_status == "already_stopping":
                        self._send_json(
                            202,
                            {
                                "status": "already_stopping",
                                "message": "A graceful application stop is already in progress.",
                            },
                        )
                    elif stop_status == "not_running":
                        self._send_json(
                            409,
                            {
                                "status": "not_running",
                                "message": "The application scheduler is not running.",
                            },
                        )
                    else:
                        self._send_json(
                            503,
                            {
                                "status": "unavailable",
                                "message": "The application event loop is unavailable.",
                            },
                        )
                    return

                if path == "/api/settings":
                    self._save_settings()
                    return

                result = application.request_training_now()
                status_code = (
                    202 if result.get("status") == "started"
                    else 409 if result.get("status") in {"already_running", "disabled"}
                    else 503 if result.get("status") == "unavailable"
                    else 500
                )
                self._send_json(status_code, result)

            def _save_settings(self) -> None:
                store = self.server_settings_store
                if store is None:
                    self._send_json(
                        503,
                        {
                            "status": "unavailable",
                            "message": "Settings are unavailable for this runtime.",
                        },
                    )
                    return
                length_text = self.headers.get("Content-Length", "")
                if not length_text.isdecimal():
                    self._send_json(
                        400,
                        {
                            "status": "invalid_request",
                            "message": "A valid Content-Length is required.",
                        },
                    )
                    return
                content_length = int(length_text)
                if content_length < 1 or content_length > 65536:
                    self._send_json(
                        413,
                        {
                            "status": "invalid_request",
                            "message": "Settings request must be between 1 and 65536 bytes.",
                        },
                    )
                    return
                try:
                    request_payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
                except (UnicodeError, json.JSONDecodeError):
                    self._send_json(
                        400,
                        {
                            "status": "invalid_request",
                            "message": "Request body must be valid UTF-8 JSON.",
                        },
                    )
                    return
                if not isinstance(request_payload, dict) or set(request_payload) != {"values"}:
                    self._send_json(
                        400,
                        {
                            "status": "invalid_request",
                            "message": "Expected a JSON object containing only a values object.",
                        },
                    )
                    return
                values = request_payload.get("values")
                if not isinstance(values, dict):
                    self._send_json(
                        400,
                        {"status": "invalid_request", "message": "values must be an object."},
                    )
                    return
                try:
                    store.save_changes(
                        values,
                        self.server_settings_base_environment,
                        _validate_dashboard_settings_environment,
                    )
                    result = store.describe(
                        self.server_settings_base_environment,
                        self.server_active_settings_environment,
                    )
                except (ValueError, ArithmeticError) as exc:
                    self._send_json(
                        400,
                        {"status": "invalid_settings", "message": str(exc)},
                    )
                    return
                except OSError:
                    self._send_json(
                        500,
                        {
                            "status": "save_failed",
                            "message": "The local settings file could not be saved.",
                        },
                    )
                    return
                self._send_json(200, result)

            def _send_json(self, status: int, payload: object) -> None:
                body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
                self._send(status, body, "application/json; charset=utf-8")

            def _send(self, status: int, body: bytes, content_type: str) -> None:
                _send_dashboard_http_response(self, status, body, content_type)

            def log_message(self, format_string: str, *args: object) -> None:
                return

        RequestHandler.server_settings_store = settings_store
        RequestHandler.server_settings_base_environment = self.settings_base_environment
        RequestHandler.server_active_settings_environment = self.active_settings_environment

        # Defer binding until start() so runtime construction itself does not
        # reserve a port or fail after opening the application's SQLite stores.
        self._server = ThreadingHTTPServer(
            (host, port),
            RequestHandler,
            bind_and_activate=False,
        )
        self._server.daemon_threads = True
        self._thread: threading.Thread | None = None
        self._bound = False
        self._closed = False

    @property
    def url(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        port = int(self._server.server_address[1])
        return f"http://{host}:{port}"

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> str:
        if self._closed:
            raise LearningApplicationError("Dashboard server is closed.")
        if self.is_running:
            raise LearningApplicationError("Dashboard server is already running.")
        if not self._bound:
            self._server.server_bind()
            self._server.server_activate()
            self._bound = True
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            name="crypto-trader-local-dashboard",
            daemon=True,
        )
        self._thread.start()
        return self.url

    def close(self) -> None:
        if self._closed:
            return
        if self.is_running:
            self._server.shutdown()
        self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._closed = True

    @staticmethod
    def _cycle_payload(summary: ApplicationCycleSummary) -> dict[str, object]:
        return {
            "cycle_id": summary.cycle_id,
            "started_at": summary.started_at.isoformat(),
            "completed_at": summary.completed_at.isoformat(),
            "status": summary.status,
            "discovered_instruments": summary.discovered_instruments,
            "selected_instruments": summary.selected_instruments,
            "processed_instruments": summary.processed_instruments,
            "decisions_recorded": summary.decisions_recorded,
            "no_trade_decisions": summary.no_trade_decisions,
            "directional_decisions": summary.directional_decisions,
            "orders_submitted": summary.orders_submitted,
            "orders_filled": summary.orders_filled,
            "orders_rejected": summary.orders_rejected,
            "execution_skips": summary.execution_skips,
            "protective_order_updates": summary.protective_order_updates,
            "error_count": summary.error_count,
        }

    @staticmethod
    def _dashboard_html() -> str:
        """Read the bundled local dashboard document."""
        dashboard_path = Path(__file__).with_name("dashboard.html")
        try:
            return dashboard_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise LearningApplicationError(
                "Bundled dashboard HTML could not be read."
            ) from exc


__all__ = [
    "MODULE_ID",
    "MODULE_NAME",
    "LearningApplicationError",
    "InvalidTrainingDataError",
    "InsufficientLiveCandleHistoryError",
    "IncompleteOutcomeWindowError",
    "InvalidEvaluationDataError",
    "OutcomeLabel",
    "DirectionalBarrierOutcome",
    "LabelledTrainingExample",
    "HistoricalOutcomeLabeler",
    "WalkForwardSplit",
    "TemporalDatasetSplitter",
    "ForecastEvaluationExample",
    "ForecastEvaluationMetrics",
    "ForecastEvaluator",
    "LinearModelTrainingConfig",
    "LinearModelArtifact",
    "LinearPredictionModel",
    "ModelArtifactAdapter",
    "LinearModelArtifactAdapter",
    "RegisteredPredictionModel",
    "ModelTrainingCandidate",
    "LinearModelTrainer",
    "ModelPromotionPolicy",
    "SQLiteModelRegistry",
    "ModelTrainingError",
    "ModelPromotionRejectedError",
    "LearningApplicationModule",
    "ApplicationRuntimeConfig",
    "ModelTrainingRuntimeConfig",
    "ModelTrainingCycleSummary",
    "ApplicationDecisionRecord",
    "ApplicationIssue",
    "ApplicationCycleSummary",
    "ApplicationHealthSnapshot",
    "ApplicationRunStore",
    "LocalApplicationOrchestrator",
    "RegistryPredictionModel",
    "LocalApplicationRuntime",
    "LocalDashboardServer",
    "run_local_application",
    "main",
]


if __name__ == "__main__":
    main()
