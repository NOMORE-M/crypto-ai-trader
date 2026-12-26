"""Synthetic-only Q_t target-onset and 5m observability diagnostics.

This sidecar consumes already-resolved event, feature-availability, forecast-
availability and execution evidence. It does not inspect candles, train a
model, set thresholds or alter the shared false-alert budget.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, ROUND_CEILING
from enum import StrEnum
from types import MappingProxyType
from typing import Mapping

from .q_t_labels import QTOutcomeState

_ZERO = Decimal("0")
_ONE = Decimal("1")
_ACTIONABLE_EQ_LIMIT = Decimal(1) / Decimal(3)
_FIVE_MINUTES = timedelta(minutes=5)
_INTRABAR_WIDTH = _FIVE_MINUTES - timedelta(milliseconds=1)
_MIN_COMPLETE_DAYS = 70
_MIN_COMPLETE_WEEKS = 10
_MIN_EARLY_EVENTS = 20
_MIN_EARLY_EVENT_WEEKS = 5


class QTOnsetValidationError(ValueError):
    """Raised when episode, timing or execution evidence is inconsistent."""


class QTTargetOnsetType(StrEnum):
    """Retrospective target-candle subtype; never a predictor feature."""

    OPEN_THROUGH_TARGET = "open_through_target"
    INTRABAR_TARGET_TOUCH = "intrabar_target_touch"


class QTOnsetExecutionStatus(StrEnum):
    """Known result for the selected definitely-early warning's entry."""

    COMPLETE_FILLED = "complete_filled"
    UNFILLED = "unfilled"
    UNKNOWN = "unknown"


class QTOnsetDisposition(StrEnum):
    """Mutually exclusive accounting category for a definite early target."""

    OPPORTUNITY_UNKNOWN = "opportunity_unknown"
    NO_DEFINITE_LEAD_WINDOW = "no_definite_lead_window"
    DEFINITE_LEAD_NO_EARLY_FORECAST = "definite_lead_no_early_forecast"
    EXECUTION_UNKNOWN = "execution_unknown"
    EARLY_WARNING_NOT_ACTIONABLE = "early_warning_not_actionable"
    ACTIONABLE_ENTRY = "actionable_entry"


class QTOnsetSupportStatus(StrEnum):
    """Whether the frozen per-stratum support floor is met."""

    EVALUABLE = "evaluable"
    NOT_EVALUABLE = "not_evaluable"


@dataclass(frozen=True, slots=True)
class QTOnsetEpisode:
    """One resolved physical Q episode / exact H / exact tau evaluation."""

    q_episode_id: str
    horizon_name: str
    tau_id: str
    episode_start_feature_as_of: datetime
    outcome_state: QTOutcomeState | None
    target_touch_lower_bound_at: datetime | None
    target_touch_upper_bound_at: datetime | None
    target_window_deadline_at: datetime
    first_feature_available_at: datetime | None
    first_forecast_available_at: datetime | None
    first_definitely_early_warning_available_at: datetime | None
    execution_status: QTOnsetExecutionStatus | None = None
    entry_fill_available_at: datetime | None = None
    entry_low_quality: Decimal | None = None
    entry_unit_value: Decimal | None = None
    maximum_entry_unit_cost: Decimal | None = None
    filled_quantity: Decimal | None = None
    rounded_quantity: Decimal | None = None
    fee_rounding_provenance_id: str | None = None

    def __post_init__(self) -> None:
        for name in ("q_episode_id", "horizon_name", "tau_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip() or "|" in value:
                raise QTOnsetValidationError(f"{name}_invalid")

        episode_start = _aware_utc(
            self.episode_start_feature_as_of, "episode_start_feature_as_of"
        )
        deadline = _aware_utc(
            self.target_window_deadline_at, "target_window_deadline_at"
        )
        object.__setattr__(self, "episode_start_feature_as_of", episode_start)
        object.__setattr__(self, "target_window_deadline_at", deadline)
        if deadline <= episode_start:
            raise QTOnsetValidationError("target_window_deadline_not_after_episode_start")

        if (self.target_touch_lower_bound_at is None) != (
            self.target_touch_upper_bound_at is None
        ):
            raise QTOnsetValidationError("target_touch_interval_incomplete")
        lower = self.target_touch_lower_bound_at
        upper = self.target_touch_upper_bound_at
        if lower is not None and upper is not None:
            lower = _aware_utc(lower, "target_touch_lower_bound_at")
            upper = _aware_utc(upper, "target_touch_upper_bound_at")
            if lower < episode_start or upper < lower:
                raise QTOnsetValidationError("target_touch_interval_invalid")
            width = upper - lower
            if width not in (timedelta(0), _INTRABAR_WIDTH):
                raise QTOnsetValidationError("target_touch_interval_not_a_complete_5m_candle")
            if lower.second or lower.microsecond or lower.minute % 5:
                raise QTOnsetValidationError("target_touch_open_not_5m_aligned")
            object.__setattr__(self, "target_touch_lower_bound_at", lower)
            object.__setattr__(self, "target_touch_upper_bound_at", upper)

        if self.outcome_state in (
            QTOutcomeState.EARLY_TARGET,
            QTOutcomeState.LATE_TARGET,
        ):
            if lower is None or upper is None:
                raise QTOnsetValidationError("target_outcome_missing_touch_interval")
            if self.outcome_state is QTOutcomeState.EARLY_TARGET:
                if upper > deadline:
                    raise QTOnsetValidationError("early_target_not_wholly_within_tau")
            elif lower <= deadline:
                raise QTOnsetValidationError("late_target_not_wholly_after_tau")
        elif self.outcome_state is QTOutcomeState.NO_EVENT:
            if lower is not None:
                raise QTOnsetValidationError("no_event_carries_target_touch")
        elif self.outcome_state not in (
            QTOutcomeState.STOP_FIRST,
            None,
        ):
            raise QTOnsetValidationError("unsupported_outcome_state")

        feature_available = self.first_feature_available_at
        forecast_available = self.first_forecast_available_at
        warning_available = self.first_definitely_early_warning_available_at
        fill_available = self.entry_fill_available_at
        if feature_available is not None:
            feature_available = _aware_utc(
                feature_available, "first_feature_available_at"
            )
            if feature_available < episode_start:
                raise QTOnsetValidationError("feature_available_before_episode_start")
            object.__setattr__(self, "first_feature_available_at", feature_available)
        if forecast_available is not None:
            forecast_available = _aware_utc(
                forecast_available, "first_forecast_available_at"
            )
            if feature_available is None or forecast_available < feature_available:
                raise QTOnsetValidationError("forecast_available_before_feature_opportunity")
            object.__setattr__(self, "first_forecast_available_at", forecast_available)
        if warning_available is not None:
            warning_available = _aware_utc(
                warning_available, "first_definitely_early_warning_available_at"
            )
            if (
                self.outcome_state is not QTOutcomeState.EARLY_TARGET
                or lower is None
                or upper is None
                or upper > deadline
                or feature_available is None
                or forecast_available is None
                or warning_available < forecast_available
                or warning_available >= lower
                or warning_available > deadline
            ):
                raise QTOnsetValidationError("credited_warning_is_not_definitely_early")
            object.__setattr__(
                self,
                "first_definitely_early_warning_available_at",
                warning_available,
            )

        evidence = (
            self.entry_fill_available_at,
            self.entry_low_quality,
            self.entry_unit_value,
            self.maximum_entry_unit_cost,
            self.filled_quantity,
            self.rounded_quantity,
            self.fee_rounding_provenance_id,
        )
        if warning_available is None:
            if self.execution_status is not None or any(value is not None for value in evidence):
                raise QTOnsetValidationError("execution_evidence_without_early_warning")
            return
        if not isinstance(self.execution_status, QTOnsetExecutionStatus):
            raise QTOnsetValidationError("early_warning_execution_status_missing")
        if self.execution_status is not QTOnsetExecutionStatus.COMPLETE_FILLED:
            if any(value is not None for value in evidence):
                raise QTOnsetValidationError("partial_execution_evidence_must_remain_unknown")
            return

        if any(value is None for value in evidence):
            raise QTOnsetValidationError("complete_fill_evidence_incomplete")
        if fill_available is None:
            raise QTOnsetValidationError("complete_fill_timestamp_missing")
        fill_available = _aware_utc(fill_available, "entry_fill_available_at")
        if fill_available < warning_available:
            raise QTOnsetValidationError("entry_fill_before_early_warning")
        object.__setattr__(self, "entry_fill_available_at", fill_available)
        _validate_fraction(self.entry_low_quality, "entry_low_quality")
        _validate_positive(self.entry_unit_value, "entry_unit_value")
        _validate_positive(self.maximum_entry_unit_cost, "maximum_entry_unit_cost")
        _validate_positive(self.filled_quantity, "filled_quantity")
        _validate_positive(self.rounded_quantity, "rounded_quantity")
        if self.filled_quantity != self.rounded_quantity:
            raise QTOnsetValidationError("filled_quantity_not_equal_to_rounded_quantity")
        if (
            not isinstance(self.fee_rounding_provenance_id, str)
            or not self.fee_rounding_provenance_id.strip()
        ):
            raise QTOnsetValidationError("fee_rounding_provenance_missing")


@dataclass(frozen=True, slots=True)
class QTOnsetStratumMetrics:
    """Support-gated summary for one onset type and exact H/tau only."""

    horizon_name: str
    tau_id: str
    onset_type: QTTargetOnsetType
    target_episode_count: int
    definite_early_event_count: int
    late_target_event_count: int
    complete_eligible_utc_day_count: int
    complete_utc_week_count: int
    early_events_in_complete_weeks: int
    early_event_week_count: int
    support_status: QTOnsetSupportStatus
    first_feature_opportunity_known_count: int
    positive_observable_lead_window_count: int
    no_definite_lead_window_count: int
    opportunity_unknown_count: int
    first_forecast_opportunity_known_count: int
    first_forecast_opportunity_missing_count: int
    forecast_first_available_at_or_after_target_count: int
    sampling_no_lead_fraction_among_known: Decimal | None
    forecast_late_availability_fraction_among_known: Decimal | None
    definitely_early_warning_count: int
    definitely_early_warning_recall: Decimal | None
    warning_lead_seconds: tuple[Decimal, ...]
    warning_lead_p50_seconds: Decimal | None
    warning_lead_p75_seconds: Decimal | None
    warning_lead_p90_seconds: Decimal | None
    actionable_entry_count: int
    actionable_entry_recall: Decimal | None
    unfilled_warning_count: int
    filled_not_actionable_warning_count: int
    execution_unknown_count: int
    complete_fill_count: int
    cost_complete_coverage_among_warnings: Decimal | None
    complete_fill_eq_values: tuple[Decimal, ...]
    complete_fill_eq_p50: Decimal | None
    complete_fill_eq_p75: Decimal | None
    complete_fill_eq_p90: Decimal | None
    decomposition: Mapping[QTOnsetDisposition, int]


@dataclass(frozen=True, slots=True)
class QTOnsetObservabilityReport:
    """All target-onset strata plus explicit non-target/censored exclusions."""

    strata: tuple[QTOnsetStratumMetrics, ...]
    input_episode_count: int
    incomplete_cohort_day_episode_count: int
    non_target_or_censored_episode_count_by_variant: Mapping[tuple[str, str], int]


def classify_qt_target_onset(
    outcome_state: QTOutcomeState | None,
    target_touch_lower_bound_at: datetime | None,
    target_touch_upper_bound_at: datetime | None,
) -> QTTargetOnsetType | None:
    """Classify only completed early/late targets using the frozen touch interval."""
    if outcome_state not in (
        QTOutcomeState.EARLY_TARGET,
        QTOutcomeState.LATE_TARGET,
    ):
        return None
    if target_touch_lower_bound_at is None or target_touch_upper_bound_at is None:
        raise QTOnsetValidationError("target_outcome_missing_touch_interval")
    lower = _aware_utc(target_touch_lower_bound_at, "target_touch_lower_bound_at")
    upper = _aware_utc(target_touch_upper_bound_at, "target_touch_upper_bound_at")
    if upper == lower:
        return QTTargetOnsetType.OPEN_THROUGH_TARGET
    if upper - lower == _INTRABAR_WIDTH:
        return QTTargetOnsetType.INTRABAR_TARGET_TOUCH
    raise QTOnsetValidationError("target_touch_interval_not_a_complete_5m_candle")


def summarize_qt_onset_observability(
    episodes: Sequence[QTOnsetEpisode],
    *,
    complete_eligible_utc_days: Sequence[date],
) -> QTOnsetObservabilityReport:
    """Summarize the onset/observability decomposition without pooling H/tau.

    Estimates are exposed only when the existing EWT support floors pass for
    that exact H/tau/onset stratum: 70 complete UTC days, 10 complete weeks,
    20 early-target episodes in those weeks and at least 5 event-bearing weeks.
    """
    if not isinstance(episodes, Sequence):
        raise QTOnsetValidationError("episodes_must_be_a_sequence")
    if not isinstance(complete_eligible_utc_days, Sequence):
        raise QTOnsetValidationError("complete_days_must_be_a_sequence")
    if any(type(day) is not date for day in complete_eligible_utc_days):
        raise QTOnsetValidationError("complete_day_invalid")
    complete_days = frozenset(complete_eligible_utc_days)
    if len(complete_days) != len(complete_eligible_utc_days):
        raise QTOnsetValidationError("duplicate_complete_utc_day")

    full_week_starts = _full_week_starts(complete_days)
    unique: dict[tuple[str, str, str], QTOnsetEpisode] = {}
    variants: dict[tuple[str, str], list[QTOnsetEpisode]] = defaultdict(list)
    incomplete_day_count = 0
    non_target_counts: dict[tuple[str, str], int] = defaultdict(int)
    groups: dict[
        tuple[str, str, QTTargetOnsetType], list[QTOnsetEpisode]
    ] = defaultdict(list)

    for episode in episodes:
        if not isinstance(episode, QTOnsetEpisode):
            raise QTOnsetValidationError("invalid_episode_record")
        key = (episode.q_episode_id, episode.horizon_name, episode.tau_id)
        if key in unique:
            raise QTOnsetValidationError("duplicate_physical_episode_horizon_tau")
        unique[key] = episode
        variant = (episode.horizon_name, episode.tau_id)
        variants.setdefault(variant, [])
        start_day = episode.episode_start_feature_as_of.date()
        if start_day not in complete_days:
            incomplete_day_count += 1
            continue
        variants[variant].append(episode)
        onset_type = classify_qt_target_onset(
            episode.outcome_state,
            episode.target_touch_lower_bound_at,
            episode.target_touch_upper_bound_at,
        )
        if onset_type is None:
            non_target_counts[variant] += 1
            continue
        groups[(*variant, onset_type)].append(episode)

    output: list[QTOnsetStratumMetrics] = []
    for horizon_name, tau_id in sorted(variants):
        for onset_type in QTTargetOnsetType:
            group = groups.get((horizon_name, tau_id, onset_type), [])
            output.append(
                _summarize_stratum(
                    horizon_name,
                    tau_id,
                    onset_type,
                    group,
                    complete_days,
                    full_week_starts,
                )
            )
    return QTOnsetObservabilityReport(
        strata=tuple(output),
        input_episode_count=len(episodes),
        incomplete_cohort_day_episode_count=incomplete_day_count,
        non_target_or_censored_episode_count_by_variant=MappingProxyType(
            dict(non_target_counts)
        ),
    )


def _summarize_stratum(
    horizon_name: str,
    tau_id: str,
    onset_type: QTTargetOnsetType,
    episodes: Sequence[QTOnsetEpisode],
    complete_days: frozenset[date],
    full_week_starts: frozenset[date],
) -> QTOnsetStratumMetrics:
    early = tuple(
        item for item in episodes if item.outcome_state is QTOutcomeState.EARLY_TARGET
    )
    late_count = len(episodes) - len(early)
    event_weeks = {
        _week_start(item.episode_start_feature_as_of.date())
        for item in early
        if _week_start(item.episode_start_feature_as_of.date()) in full_week_starts
    }
    early_in_full_weeks = sum(
        _week_start(item.episode_start_feature_as_of.date()) in full_week_starts
        for item in early
    )
    support = (
        len(complete_days) >= _MIN_COMPLETE_DAYS
        and len(full_week_starts) >= _MIN_COMPLETE_WEEKS
        and early_in_full_weeks >= _MIN_EARLY_EVENTS
        and len(event_weeks) >= _MIN_EARLY_EVENT_WEEKS
    )

    decomposition: dict[QTOnsetDisposition, int] = {
        disposition: 0 for disposition in QTOnsetDisposition
    }
    leads: list[Decimal] = []
    eq_values: list[Decimal] = []
    feature_known = 0
    no_lead = 0
    positive_lead = 0
    forecast_known = 0
    forecast_missing = 0
    forecast_no_window = 0
    warning_count = 0
    actionable_count = 0
    unfilled_count = 0
    filled_not_actionable_count = 0
    unknown_count = 0
    complete_fill_count = 0

    for item in early:
        lower = item.target_touch_lower_bound_at
        feature_at = item.first_feature_available_at
        if lower is None:
            raise QTOnsetValidationError("early_target_missing_lower_bound")
        if feature_at is None:
            decomposition[QTOnsetDisposition.OPPORTUNITY_UNKNOWN] += 1
            continue
        feature_known += 1
        if feature_at >= lower:
            no_lead += 1
            decomposition[QTOnsetDisposition.NO_DEFINITE_LEAD_WINDOW] += 1
            continue
        positive_lead += 1

        forecast_at = item.first_forecast_available_at
        if forecast_at is None:
            forecast_missing += 1
        else:
            forecast_known += 1
            if forecast_at >= lower:
                forecast_no_window += 1
        warning_at = item.first_definitely_early_warning_available_at
        if warning_at is None:
            decomposition[QTOnsetDisposition.DEFINITE_LEAD_NO_EARLY_FORECAST] += 1
            continue

        warning_count += 1
        leads.append(_seconds(lower - warning_at))
        status = item.execution_status
        if status is QTOnsetExecutionStatus.UNKNOWN:
            unknown_count += 1
            decomposition[QTOnsetDisposition.EXECUTION_UNKNOWN] += 1
            continue
        if status is QTOnsetExecutionStatus.UNFILLED:
            unfilled_count += 1
            decomposition[QTOnsetDisposition.EARLY_WARNING_NOT_ACTIONABLE] += 1
            continue
        if status is not QTOnsetExecutionStatus.COMPLETE_FILLED:
            raise QTOnsetValidationError("early_warning_execution_status_missing")

        complete_fill_count += 1
        eq = item.entry_low_quality
        if eq is None:
            raise QTOnsetValidationError("complete_fill_eq_missing")
        eq_values.append(eq)
        actionable = bool(
            item.entry_fill_available_at is not None
            and item.entry_fill_available_at < lower
            and item.entry_unit_value is not None
            and item.maximum_entry_unit_cost is not None
            and item.entry_unit_value <= item.maximum_entry_unit_cost
            and eq < _ACTIONABLE_EQ_LIMIT
        )
        if actionable:
            actionable_count += 1
            decomposition[QTOnsetDisposition.ACTIONABLE_ENTRY] += 1
        else:
            filled_not_actionable_count += 1
            decomposition[QTOnsetDisposition.EARLY_WARNING_NOT_ACTIONABLE] += 1

    if sum(decomposition.values()) != len(early):
        raise QTOnsetValidationError("early_event_decomposition_does_not_reconcile")

    support_status = (
        QTOnsetSupportStatus.EVALUABLE
        if support
        else QTOnsetSupportStatus.NOT_EVALUABLE
    )
    if not support:
        leads = []
        eq_values = []
    ordered_leads = tuple(sorted(leads))
    ordered_eq = tuple(sorted(eq_values))
    recall = _ratio(warning_count, len(early)) if support else None
    actionable_recall = _ratio(actionable_count, len(early)) if support else None
    cost_coverage = (
        _ratio(complete_fill_count, warning_count)
        if support and warning_count
        else None
    )
    sampling_ceiling = (
        _ratio(no_lead, feature_known) if support and feature_known else None
    )
    forecast_delay_fraction = (
        _ratio(forecast_no_window, forecast_known)
        if support and forecast_known
        else None
    )
    return QTOnsetStratumMetrics(
        horizon_name=horizon_name,
        tau_id=tau_id,
        onset_type=onset_type,
        target_episode_count=len(episodes),
        definite_early_event_count=len(early),
        late_target_event_count=late_count,
        complete_eligible_utc_day_count=len(complete_days),
        complete_utc_week_count=len(full_week_starts),
        early_events_in_complete_weeks=early_in_full_weeks,
        early_event_week_count=len(event_weeks),
        support_status=support_status,
        first_feature_opportunity_known_count=feature_known,
        positive_observable_lead_window_count=positive_lead,
        no_definite_lead_window_count=no_lead,
        opportunity_unknown_count=decomposition[QTOnsetDisposition.OPPORTUNITY_UNKNOWN],
        first_forecast_opportunity_known_count=forecast_known,
        first_forecast_opportunity_missing_count=forecast_missing,
        forecast_first_available_at_or_after_target_count=forecast_no_window,
        sampling_no_lead_fraction_among_known=sampling_ceiling,
        forecast_late_availability_fraction_among_known=forecast_delay_fraction,
        definitely_early_warning_count=warning_count,
        definitely_early_warning_recall=recall,
        warning_lead_seconds=ordered_leads,
        warning_lead_p50_seconds=_quantile(ordered_leads, Decimal("0.50")),
        warning_lead_p75_seconds=_quantile(ordered_leads, Decimal("0.75")),
        warning_lead_p90_seconds=_quantile(ordered_leads, Decimal("0.90")),
        actionable_entry_count=actionable_count,
        actionable_entry_recall=actionable_recall,
        unfilled_warning_count=unfilled_count,
        filled_not_actionable_warning_count=filled_not_actionable_count,
        execution_unknown_count=unknown_count,
        complete_fill_count=complete_fill_count,
        cost_complete_coverage_among_warnings=cost_coverage,
        complete_fill_eq_values=ordered_eq,
        complete_fill_eq_p50=_quantile(ordered_eq, Decimal("0.50")),
        complete_fill_eq_p75=_quantile(ordered_eq, Decimal("0.75")),
        complete_fill_eq_p90=_quantile(ordered_eq, Decimal("0.90")),
        decomposition=MappingProxyType(dict(decomposition)),
    )


def _full_week_starts(days: frozenset[date]) -> frozenset[date]:
    starts = {_week_start(day) for day in days}
    return frozenset(
        start
        for start in starts
        if all(start + timedelta(days=offset) in days for offset in range(7))
    )


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _aware_utc(value: datetime, name: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise QTOnsetValidationError(f"{name}_must_be_timezone_aware")
    return value.astimezone(UTC)


def _validate_fraction(value: Decimal | None, name: str) -> None:
    if (
        not isinstance(value, Decimal)
        or not value.is_finite()
        or value < _ZERO
        or value > _ONE
    ):
        raise QTOnsetValidationError(f"{name}_must_be_a_decimal_fraction")


def _validate_positive(value: Decimal | None, name: str) -> None:
    if not isinstance(value, Decimal) or not value.is_finite() or value <= _ZERO:
        raise QTOnsetValidationError(f"{name}_must_be_a_positive_decimal")


def _seconds(value: timedelta) -> Decimal:
    return (
        Decimal(value.days * 86_400 + value.seconds)
        + Decimal(value.microseconds) / Decimal(1_000_000)
    )


def _ratio(numerator: int, denominator: int) -> Decimal:
    if denominator <= 0:
        raise QTOnsetValidationError("ratio_denominator_must_be_positive")
    return Decimal(numerator) / Decimal(denominator)


def _quantile(values: Sequence[Decimal], probability: Decimal) -> Decimal | None:
    if not values:
        return None
    position = int(
        (probability * Decimal(len(values))).to_integral_value(rounding=ROUND_CEILING)
    )
    return values[max(position - 1, 0)]
