"""Isolated synthetic-only discrete competing-risk calculations for Q_t.

This sidecar accepts already-specified interval hazards. It does not fit
probabilities, inspect future covariates, train a model, or alter Q_t labels.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

_ZERO = Decimal("0")
_ONE = Decimal("1")
_MASS_TOLERANCE = Decimal("1e-24")
_FIVE_MINUTES = timedelta(minutes=5)
_ONE_MILLISECOND = timedelta(milliseconds=1)
_CANDLE_CLOSE_OFFSET = _ONE_MILLISECOND


class QTCompetingRiskError(ValueError):
    """Raised when a discrete competing-risk forecast violates its contract."""


def _aware_utc(value: datetime, name: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise QTCompetingRiskError(f"{name}_must_be_timezone_aware")
    return value.astimezone(UTC)


def _is_five_minute_boundary(value: datetime) -> bool:
    return (
        value.minute % 5 == 0
        and value.second == 0
        and value.microsecond == 0
    )


@dataclass(frozen=True, slots=True)
class QTHazardInterval:
    """Conditional first-event hazards for one completed 5m candle interval.

    interval_index is absolute within the physical Q episode, not relative
    to each new forecast row. interval_end_at is the inclusive candle close.
    """

    interval_index: int
    interval_start_at: datetime
    interval_end_at: datetime
    target_hazard: Decimal
    stop_hazard: Decimal

    def __post_init__(self) -> None:
        if (
            isinstance(self.interval_index, bool)
            or not isinstance(self.interval_index, int)
            or self.interval_index < 1
        ):
            raise QTCompetingRiskError("hazard_interval_index_invalid")
        start = _aware_utc(self.interval_start_at, "interval_start_at")
        end = _aware_utc(self.interval_end_at, "interval_end_at")
        if end - start != _FIVE_MINUTES - _CANDLE_CLOSE_OFFSET:
            raise QTCompetingRiskError("hazard_interval_must_be_complete_5m_candle")
        for name, value in (
            ("target_hazard", self.target_hazard),
            ("stop_hazard", self.stop_hazard),
        ):
            if (
                not isinstance(value, Decimal)
                or not value.is_finite()
                or value < _ZERO
                or value > _ONE
            ):
                raise QTCompetingRiskError(f"{name}_must_be_finite_probability")
        if self.target_hazard + self.stop_hazard > _ONE:
            raise QTCompetingRiskError("competing_hazards_sum_exceeds_one")
        object.__setattr__(self, "interval_start_at", start)
        object.__setattr__(self, "interval_end_at", end)

    @property
    def no_event_hazard(self) -> Decimal:
        """Conditional probability of neither absorbing event in this interval."""
        return _ONE - self.target_hazard - self.stop_hazard


@dataclass(frozen=True, slots=True)
class QTCumulativeIncidence:
    """Target CIF, stop CIF and event-free survival through an interval prefix."""

    target_cif: Decimal
    stop_cif: Decimal
    survival: Decimal
    interval_count: int
    through_interval_index: int | None

    def __post_init__(self) -> None:
        values = (self.target_cif, self.stop_cif, self.survival)
        if any(not isinstance(value, Decimal) or not value.is_finite() for value in values):
            raise QTCompetingRiskError("cumulative_incidence_values_must_be_finite_decimals")
        if any(value < _ZERO or value > _ONE for value in values):
            raise QTCompetingRiskError("cumulative_incidence_value_out_of_range")
        if abs(sum(values, _ZERO) - _ONE) > _MASS_TOLERANCE:
            raise QTCompetingRiskError("cumulative_incidence_mass_not_conserved")
        if (
            isinstance(self.interval_count, bool)
            or not isinstance(self.interval_count, int)
            or self.interval_count < 0
        ):
            raise QTCompetingRiskError("cumulative_incidence_interval_count_invalid")
        if (self.interval_count == 0) != (self.through_interval_index is None):
            raise QTCompetingRiskError("cumulative_incidence_last_interval_invalid")


@dataclass(frozen=True, slots=True)
class QTHazardStep:
    """Cumulative competing-risk state after one conditional interval hazard."""

    interval_index: int
    target_cif: Decimal
    stop_cif: Decimal
    survival: Decimal


@dataclass(frozen=True, slots=True)
class QTCompetingRiskFourState:
    """Four-state aggregate derived only when tau/full-H attribution is identifiable."""

    early_target: Decimal
    late_target: Decimal
    stop_first: Decimal
    no_event: Decimal

    def __post_init__(self) -> None:
        values = (self.early_target, self.late_target, self.stop_first, self.no_event)
        if any(not isinstance(value, Decimal) or not value.is_finite() for value in values):
            raise QTCompetingRiskError("four_state_values_must_be_finite_decimals")
        if any(value < _ZERO or value > _ONE for value in values):
            raise QTCompetingRiskError("four_state_value_out_of_range")
        if abs(sum(values, _ZERO) - _ONE) > _MASS_TOLERANCE:
            raise QTCompetingRiskError("four_state_mass_not_conserved")


@dataclass(frozen=True, slots=True)
class QTCompetingRiskEvaluation:
    """Conditional landmark risk curve, with tau and full-horizon coverage metadata."""

    episode_origin_at: datetime
    forecast_anchor_at: datetime
    forecast_available_at: datetime
    tau_deadline_at: datetime
    horizon_deadline_at: datetime
    tau: QTCumulativeIncidence
    horizon: QTCumulativeIncidence
    steps: tuple[QTHazardStep, ...]
    tau_path_complete: bool
    horizon_path_complete: bool
    tau_boundary_excluded: bool
    tau_boundary_target_hazard: Decimal | None

    @property
    def tau_score_evaluable(self) -> bool:
        """Whether complete tau bins are available and no target mass straddles tau."""
        return (
            self.tau_path_complete
            and (self.tau_boundary_target_hazard in (None, _ZERO))
        )

    def as_four_state_probabilities(self) -> QTCompetingRiskFourState:
        """Map a complete, identifiable curve to early/late/stop/no-event totals."""
        if not self.tau_path_complete or not self.horizon_path_complete:
            raise QTCompetingRiskError("four_state_mapping_requires_complete_paths")
        if not self.tau_score_evaluable:
            raise QTCompetingRiskError("four_state_mapping_tau_boundary_not_identifiable")
        late_target = self.horizon.target_cif - self.tau.target_cif
        if late_target < _ZERO:
            raise QTCompetingRiskError("late_target_probability_negative")
        return QTCompetingRiskFourState(
            early_target=self.tau.target_cif,
            late_target=late_target,
            stop_first=self.horizon.stop_cif,
            no_event=self.horizon.survival,
        )


def _validate_path(
    intervals: tuple[QTHazardInterval, ...],
    *,
    episode_origin_at: datetime,
    forecast_anchor_at: datetime,
    horizon_duration: timedelta,
) -> tuple[int, int]:
    if not intervals:
        raise QTCompetingRiskError("hazard_path_empty")
    if horizon_duration <= timedelta(0) or horizon_duration % _FIVE_MINUTES:
        raise QTCompetingRiskError("hazard_horizon_must_be_positive_5m_multiple")
    elapsed = forecast_anchor_at - episode_origin_at
    if elapsed < timedelta(0) or elapsed % _FIVE_MINUTES:
        raise QTCompetingRiskError("forecast_anchor_not_on_episode_5m_grid")
    if not _is_five_minute_boundary(episode_origin_at):
        raise QTCompetingRiskError("episode_origin_not_5m_aligned")
    first_index = int(elapsed // _FIVE_MINUTES) + 1
    expected_count = int(horizon_duration // _FIVE_MINUTES)
    if len(intervals) > expected_count:
        raise QTCompetingRiskError("hazard_path_exceeds_horizon")
    previous: QTHazardInterval | None = None
    for offset, interval in enumerate(intervals):
        expected_index = first_index + offset
        expected_start = episode_origin_at + _FIVE_MINUTES * (expected_index - 1)
        if interval.interval_index != expected_index:
            raise QTCompetingRiskError("hazard_interval_index_gap_or_reset")
        if interval.interval_start_at != expected_start:
            raise QTCompetingRiskError("hazard_interval_timestamp_mismatch")
        if previous is not None and interval.interval_start_at != (
            previous.interval_start_at + _FIVE_MINUTES
        ):
            raise QTCompetingRiskError("hazard_interval_sequence_not_contiguous")
        previous = interval
    return first_index, expected_count


def _empty_snapshot() -> QTCumulativeIncidence:
    return QTCumulativeIncidence(
        target_cif=_ZERO,
        stop_cif=_ZERO,
        survival=_ONE,
        interval_count=0,
        through_interval_index=None,
    )


def evaluate_qt_competing_risk_hazards(
    intervals: tuple[QTHazardInterval, ...],
    *,
    episode_origin_at: datetime,
    forecast_anchor_at: datetime,
    forecast_available_at: datetime,
    horizon_duration: timedelta,
    tau_duration: timedelta,
) -> QTCompetingRiskEvaluation:
    """Evaluate cause-specific interval hazards without fitting or future covariates.

    A later Q-row forecast starts at its absolute episode interval and is
    conditional on observed event-free survival to that landmark. It is not
    multiplied by, or treated as independent of, the prior row's forecast.
    """
    if not isinstance(intervals, tuple) or any(
        not isinstance(item, QTHazardInterval) for item in intervals
    ):
        raise QTCompetingRiskError("hazard_intervals_must_be_immutable_tuple")
    origin = _aware_utc(episode_origin_at, "episode_origin_at")
    anchor = _aware_utc(forecast_anchor_at, "forecast_anchor_at")
    available = _aware_utc(forecast_available_at, "forecast_available_at")
    if not isinstance(horizon_duration, timedelta) or not isinstance(
        tau_duration, timedelta
    ):
        raise QTCompetingRiskError("hazard_durations_must_be_timedeltas")
    if (
        horizon_duration <= timedelta(0)
        or tau_duration <= timedelta(0)
        or tau_duration >= horizon_duration
    ):
        raise QTCompetingRiskError("hazard_tau_must_be_positive_and_below_horizon")
    if available > anchor:
        raise QTCompetingRiskError("forecast_available_after_first_future_interval")
    _, expected_horizon_count = _validate_path(
        intervals,
        episode_origin_at=origin,
        forecast_anchor_at=anchor,
        horizon_duration=horizon_duration,
    )

    tau_deadline = anchor + tau_duration
    horizon_deadline = anchor + horizon_duration
    boundary_interval: QTHazardInterval | None = None
    for interval in intervals:
        if interval.interval_start_at <= tau_deadline < interval.interval_end_at:
            boundary_interval = interval
            break
    tau_boundary_excluded = boundary_interval is not None
    tau_boundary_target_hazard = (
        boundary_interval.target_hazard if boundary_interval is not None else None
    )
    required_tau_count = int(tau_duration // _FIVE_MINUTES) + 1
    tau_path_complete = len(intervals) >= required_tau_count
    horizon_path_complete = len(intervals) == expected_horizon_count

    target_cif = _ZERO
    stop_cif = _ZERO
    survival = _ONE
    tau_snapshot = _empty_snapshot()
    steps: list[QTHazardStep] = []
    tau_count = 0
    for interval in intervals:
        prior_survival = survival
        target_cif += prior_survival * interval.target_hazard
        stop_cif += prior_survival * interval.stop_hazard
        survival = prior_survival * interval.no_event_hazard
        steps.append(
            QTHazardStep(
                interval_index=interval.interval_index,
                target_cif=target_cif,
                stop_cif=stop_cif,
                survival=survival,
            )
        )
        if interval.interval_end_at <= tau_deadline:
            tau_count += 1
            tau_snapshot = QTCumulativeIncidence(
                target_cif=target_cif,
                stop_cif=stop_cif,
                survival=survival,
                interval_count=tau_count,
                through_interval_index=interval.interval_index,
            )

    horizon_snapshot = QTCumulativeIncidence(
        target_cif=target_cif,
        stop_cif=stop_cif,
        survival=survival,
        interval_count=len(intervals),
        through_interval_index=(intervals[-1].interval_index if intervals else None),
    )
    return QTCompetingRiskEvaluation(
        episode_origin_at=origin,
        forecast_anchor_at=anchor,
        forecast_available_at=available,
        tau_deadline_at=tau_deadline,
        horizon_deadline_at=horizon_deadline,
        tau=tau_snapshot,
        horizon=horizon_snapshot,
        steps=tuple(steps),
        tau_path_complete=tau_path_complete,
        horizon_path_complete=horizon_path_complete,
        tau_boundary_excluded=tau_boundary_excluded,
        tau_boundary_target_hazard=tau_boundary_target_hazard,
    )
