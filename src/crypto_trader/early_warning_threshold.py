"""Research-only early-target threshold selection and audit contract.

This module consumes already calibrated four-state probabilities. It does not
fit a model, fit calibration, change forecasts, or expose a production decision.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from math import ceil, sqrt
from random import Random
from statistics import median
from types import MappingProxyType
from typing import Literal

from crypto_trader.surge_evaluation import FourStateSurgeProbabilities


FALSE_ALERT_BUDGET = Decimal("0.1")
LEGACY_FULL_HORIZON_THRESHOLD = Decimal("0.70")
ACTIONABLE_ENTRY_EQ_LIMIT = Decimal("1") / Decimal("3")
MIN_COMPLETE_UTC_DAYS = 70
MIN_COMPLETE_CALENDAR_WEEKS = 10
MIN_EARLY_EVENT_EPISODES = 20
MIN_EARLY_EVENT_WEEKS = 5
BOOTSTRAP_REPLICATES = 2_000
_BOOTSTRAP_SEED = 450
_ZERO = Decimal("0")
_ONE = Decimal("1")


def _duration_seconds(value: timedelta) -> Decimal:
    """Convert a timedelta to exact Decimal seconds without a float round-trip."""
    return (
        Decimal(value.days * 86_400 + value.seconds)
        + Decimal(value.microseconds) / Decimal(1_000_000)
    )


Partition = Literal[
    "probability_calibration_fit",
    "threshold_fit",
    "calibration_fit",
    "validation_audit",
    "temporal_test",
    "unseen_instrument_test",
]
OutcomeState = Literal["early_target", "late_target", "stop_first", "no_event"]

DEFAULT_EARLY_THRESHOLD_GRID: tuple[Decimal, ...] = tuple(
    Decimal(value) / Decimal("100")
    for value in range(1, 101)
    if value != 70
)


@dataclass(frozen=True, slots=True)
class EntryQualityEvidence:
    """Caller-attested provenance for a fully filled, fee-complete paper entry."""

    q_episode_id: str
    horizon: str
    tau_id: str
    source_row_id: str
    replay_id: str
    entry_low_quality: Decimal
    entry_fill_available_at: datetime
    entry_unit_value: Decimal
    maximum_entry_unit_cost: Decimal
    entry_fill_complete: bool
    filled_quantity: Decimal
    rounded_quantity: Decimal
    entry_fee_complete: bool
    fee_rounding_provenance_id: str

    def __post_init__(self) -> None:
        for name in (
            "q_episode_id",
            "horizon",
            "tau_id",
            "source_row_id",
            "replay_id",
            "fee_rounding_provenance_id",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty entry-evidence identifier.")
        if (
            not isinstance(self.entry_low_quality, Decimal)
            or not self.entry_low_quality.is_finite()
            or not _ZERO <= self.entry_low_quality <= _ONE
        ):
            raise ValueError("Entry EQ must be a finite Decimal in [0, 1].")
        for name in ("filled_quantity", "rounded_quantity"):
            value = getattr(self, name)
            if not isinstance(value, Decimal) or not value.is_finite() or value <= _ZERO:
                raise ValueError(f"{name} must be a finite positive Decimal.")
        fill_available_at = _aware_utc(self.entry_fill_available_at, "entry_fill_available_at")
        object.__setattr__(self, "entry_fill_available_at", fill_available_at)
        for name in ("entry_unit_value", "maximum_entry_unit_cost"):
            value = getattr(self, name)
            if not isinstance(value, Decimal) or not value.is_finite() or value <= _ZERO:
                raise ValueError(f"{name} must be a finite positive Decimal.")
        if self.entry_unit_value > self.maximum_entry_unit_cost:
            raise ValueError("All-in BUY unit value must respect the persisted entry cap.")
        if self.entry_fill_complete is not True or self.entry_fee_complete is not True:
            raise ValueError("EQ evidence requires a complete entry fill and complete entry fee.")
        if self.filled_quantity != self.rounded_quantity:
            raise ValueError("EQ evidence requires filled quantity equal to rounded quantity.")


@dataclass(frozen=True, slots=True)
class EarlyWarningScoreRow:
    """One completed Q_t feature row with its actual forecast availability."""

    row_id: str
    q_episode_id: str
    horizon: str
    tau_id: str
    tau: timedelta
    partition: Partition
    partition_manifest_id: str
    calibration_attestation_id: str
    feature_as_of: datetime
    feature_available_at: datetime
    outcome_start_at: datetime
    outcome_state: OutcomeState | None
    target_touch_at: datetime | None
    target_touch_lower_bound_at: datetime | None = None
    target_touch_upper_bound_at: datetime | None = None
    outcome_exclusion_reason: str | None = None
    forecast_available_at: datetime | None = None
    probabilities: FourStateSurgeProbabilities | None = None
    entry_quality_evidence: EntryQualityEvidence | None = None
    after_cost_net_return: Decimal | None = None
    cost_complete: bool = False
    naive_breakout_at: datetime | None = None

    def __post_init__(self) -> None:
        for name in ("row_id", "q_episode_id", "horizon", "tau_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")
        if not isinstance(self.tau, timedelta) or self.tau <= timedelta(0):
            raise ValueError("tau must be a positive timedelta.")
        for name in ("partition_manifest_id", "calibration_attestation_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty caller-attestation identifier.")
        if self.partition not in (
            "probability_calibration_fit",
            "threshold_fit",
            "calibration_fit",
            "validation_audit",
            "temporal_test",
            "unseen_instrument_test",
        ):
            raise ValueError("Unsupported threshold-protocol partition.")
        if self.outcome_state not in (
            "early_target",
            "late_target",
            "stop_first",
            "no_event",
            None,
        ):
            raise ValueError("Unsupported four-state outcome.")
        if (
            self.outcome_state is None
            and self.outcome_exclusion_reason
            != "target_touch_time_overlaps_tau_boundary"
        ):
            raise ValueError(
                "A missing four-state value requires an explicit tau-boundary exclusion."
            )
        if (
            self.outcome_state is not None
            and self.outcome_exclusion_reason is not None
        ):
            raise ValueError("Labelled four-state rows cannot carry an outcome exclusion reason.")
        feature_as_of = _aware_utc(self.feature_as_of, "feature_as_of")
        feature_available_at = _aware_utc(
            self.feature_available_at, "feature_available_at"
        )
        outcome_start_at = _aware_utc(self.outcome_start_at, "outcome_start_at")
        object.__setattr__(self, "feature_as_of", feature_as_of)
        object.__setattr__(self, "feature_available_at", feature_available_at)
        object.__setattr__(self, "outcome_start_at", outcome_start_at)
        if feature_available_at < feature_as_of:
            raise ValueError("Feature availability cannot precede its event-time cutoff.")
        if outcome_start_at != feature_as_of + timedelta(milliseconds=1):
            raise ValueError(
                "Outcome window must anchor at feature_as_of + 1 ms."
            )
        if (self.target_touch_lower_bound_at is None) != (self.target_touch_upper_bound_at is None):
            raise ValueError("Both target-touch interval bounds must be supplied together.")
        lower_value = self.target_touch_lower_bound_at
        upper_value = self.target_touch_upper_bound_at
        if lower_value is None:
            if self.target_touch_at is not None:
                raise ValueError(
                    "target_touch_at cannot stand in for a missing interval lower bound."
                )
        else:
            if upper_value is None:
                raise ValueError(
                    "Both target-touch interval bounds must be supplied together."
                )
            lower = _aware_utc(lower_value, "target_touch_lower_bound_at")
            upper = _aware_utc(upper_value, "target_touch_upper_bound_at")
            if lower < self.outcome_start_at or lower > upper:
                raise ValueError(
                    "Target-touch interval must be ordered and after outcome_start_at."
                )
            if (
                self.target_touch_at is not None
                and _aware_utc(self.target_touch_at, "target_touch_at") != upper
            ):
                raise ValueError(
                    "target_touch_at is the backward-compatible upper-bound alias."
                )
            object.__setattr__(self, "target_touch_lower_bound_at", lower)
            object.__setattr__(self, "target_touch_upper_bound_at", upper)
            object.__setattr__(self, "target_touch_at", upper)
        if (self.forecast_available_at is None) != (self.probabilities is None):
            raise ValueError(
                "forecast_available_at and four-state probabilities must be supplied together."
            )
        if self.probabilities is not None and not isinstance(
            self.probabilities, FourStateSurgeProbabilities
        ):
            raise ValueError("Forecast probabilities must use the four-state contract.")
        tau_deadline = outcome_start_at + self.tau
        if self.outcome_state == "early_target" and (
            self.target_touch_lower_bound_at is None
            or self.target_touch_upper_bound_at is None
            or self.target_touch_upper_bound_at > tau_deadline
        ):
            raise ValueError("early_target requires a target interval definitely inside tau.")
        if self.outcome_state == "late_target" and (
            self.target_touch_lower_bound_at is None
            or self.target_touch_lower_bound_at <= tau_deadline
        ):
            raise ValueError("late_target requires a target interval definitely outside tau.")
        if self.outcome_state == "no_event" and self.target_touch_at is not None:
            raise ValueError("no_event outcome cannot contain a target-touch interval.")
        if self.outcome_state is None and (
            self.target_touch_lower_bound_at is None
            or self.target_touch_upper_bound_at is None
            or not (
                self.target_touch_lower_bound_at <= tau_deadline
                < self.target_touch_upper_bound_at
            )
        ):
            raise ValueError(
                "Tau-boundary exclusions must contain a straddling target-touch interval."
            )
        if self.forecast_available_at is not None:
            forecast_available_at = _aware_utc(
                self.forecast_available_at, "forecast_available_at"
            )
            object.__setattr__(
                self, "forecast_available_at", forecast_available_at
            )
            if forecast_available_at < feature_available_at:
                raise ValueError(
                    "Forecast availability cannot precede feature availability."
                )
        if self.naive_breakout_at is not None:
            naive_available_at = _aware_utc(
                self.naive_breakout_at, "naive_breakout_at"
            )
            object.__setattr__(self, "naive_breakout_at", naive_available_at)
            if naive_available_at < feature_available_at:
                raise ValueError(
                    "Naive breakout availability cannot precede feature availability."
                )
        evidence = self.entry_quality_evidence
        if evidence is not None:
            if not isinstance(evidence, EntryQualityEvidence):
                raise ValueError("entry_quality_evidence must use the typed evidence contract.")
            if (
                evidence.q_episode_id != self.q_episode_id
                or evidence.horizon != self.horizon
                or evidence.tau_id != self.tau_id
                or evidence.source_row_id != self.row_id
            ):
                raise ValueError(
                    "Entry EQ evidence must match this exact Q episode, H, tau and source row."
                )
            if (
                self.forecast_available_at is None
                or evidence.entry_fill_available_at < self.forecast_available_at
            ):
                raise ValueError(
                    "Entry fill availability cannot precede the selected forecast availability."
                )
        for name in ("after_cost_net_return",):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, Decimal) or not value.is_finite()
            ):
                raise ValueError(f"{name} must be a finite Decimal when supplied.")
        if type(self.cost_complete) is not bool:
            raise ValueError("cost_complete must be a boolean attestation.")
        if self.cost_complete and self.after_cost_net_return is None:
            raise ValueError("A cost-complete row requires its after-cost net return.")
        if not self.cost_complete and self.after_cost_net_return is not None:
            raise ValueError("Partial-cost rows cannot publish after-cost net return.")


@dataclass(frozen=True, slots=True)
class ThresholdMetrics:
    """One cutoff's warning/actionability metrics and timing-certainty diagnostics."""

    threshold: Decimal
    partition_provenance: Literal["CALLER_ATTESTED"]
    exposure_provenance: Literal["CALLER_ATTESTED"]
    calibration_provenance: Literal["CALLER_ATTESTED"]
    status: Literal["EVALUABLE", "NOT_EVALUABLE"]
    uncertainty_status: Literal["PROVISIONAL", "NOT_EVALUABLE"]
    not_evaluable_reasons: tuple[str, ...]
    eligible_early_event_count: int
    detected_event_count: int
    missed_event_count: int
    event_recall: Decimal | None
    event_recall_ci_95: tuple[Decimal, Decimal] | None
    false_alert_episode_count: int
    false_alert_episodes_per_complete_utc_day: Decimal | None
    false_alert_rate_upper_95: Decimal | None
    false_alert_budget: Decimal
    meets_false_alert_budget: bool | None
    complete_eligible_utc_day_count: int
    complete_calendar_week_cluster_count: int
    early_event_week_cluster_count: int
    late_target_only_false_alerts: int
    stop_first_false_alerts: int
    no_event_false_alerts: int
    median_entry_low_quality: Decimal | None
    actionable_entry_count: int
    actionable_entry_recall: Decimal | None
    median_actionable_entry_low_quality: Decimal | None
    warning_timing_early_count: int
    warning_timing_ambiguous_count: int
    warning_timing_late_count: int
    warning_timing_missing_count: int
    target_touch_interval_width_seconds: tuple[Decimal, ...]
    tau_boundary_censored_episode_count: int
    median_warning_lead_seconds: Decimal | None
    median_cost_complete_after_cost_return: Decimal | None
    cost_complete_detection_count: int
    naive_breakout_episode_count: int
    naive_breakout_detected_early_event_count: int
    naive_breakout_false_alert_episode_count: int
    legacy_full_horizon_0_70_detected_early_event_count: int
    legacy_full_horizon_0_70_false_alert_episode_count: int


@dataclass(frozen=True, slots=True)
class EarlyWarningThresholdSelection:
    """Calibration-fit-only operating point; validation/test rows never tune it."""

    status: Literal["SELECTED", "NOT_EVALUABLE", "NO_FEASIBLE_THRESHOLD"]
    horizon: str
    tau_id: str
    tau: timedelta
    selected_threshold: Decimal | None
    candidate_metrics: tuple[ThresholdMetrics, ...]
    excluded_cross_partition_episode_count: int
    excluded_q_episode_ids: frozenset[str]
    complete_calibration_days: tuple[date, ...]
    complete_validation_days: tuple[date, ...]
    complete_temporal_test_days: tuple[date, ...]
    complete_unseen_instrument_test_days: tuple[date, ...]
    partition_manifest_id: str
    scan_ledger_manifest_id: str
    calibration_attestation_id: str
    validation_row_ids: frozenset[str]
    validation_rows_fingerprint: str
    partition_provenance: Literal["CALLER_ATTESTED"]
    exposure_provenance: Literal["CALLER_ATTESTED"]
    calibration_provenance: Literal["CALLER_ATTESTED"]


@dataclass(frozen=True, slots=True)
class EarlyWarningThresholdAudit:
    """One-shot validation-audit report for the frozen calibration-fit cutoff."""

    selected_threshold: Decimal
    metrics: ThresholdMetrics
    early_probability_brier: Decimal | None
    brier_row_count: int
    brier_episode_count: int
    excluded_cross_partition_episode_count: int


@dataclass(frozen=True, slots=True)
class _EpisodeScore:
    q_episode_id: str
    start_day: date
    is_early_event: bool
    is_censored: bool
    detected: bool
    actionable_entry: bool
    actionable_entry_low_quality: Decimal | None
    warning_timing_certainty: Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"]
    target_touch_interval_width_seconds: Decimal | None
    false_alert: bool
    false_alert_class: str | None
    target_time: datetime | None
    first_warning_available_at: datetime | None
    warning_lead_seconds: Decimal | None
    entry_low_quality: Decimal | None
    after_cost_net_return: Decimal | None
    cost_complete: bool
    naive_detected: bool
    naive_false_alert: bool
    legacy_detected: bool
    legacy_false_alert: bool


@dataclass(frozen=True, slots=True)
class _WeekCluster:
    week_start: date
    eligible_early_events: int
    detected_early_events: int
    false_alerts: int


@dataclass(frozen=True, slots=True)
class _ThresholdSupport:
    complete_weeks: tuple[_WeekCluster, ...]
    event_weeks: int
    false_by_class: Mapping[str, int]
    reasons: tuple[str, ...]
    point_false_rate: Decimal | None
    recall: Decimal | None
    recall_ci: tuple[Decimal, Decimal] | None
    upper_bound: Decimal | None


def _aware_utc(value: datetime, name: str) -> datetime:
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise ValueError(f"{name} must be timezone-aware.")
    return value.astimezone(UTC)


def _validate_rows(
    rows: Sequence[EarlyWarningScoreRow],
    expected_partition: Partition,
    *,
    allow_empty: bool = False,
) -> tuple[str, str, timedelta]:
    if not rows:
        if allow_empty:
            return "", "", timedelta(0)
        raise ValueError(f"{expected_partition} rows are required.")
    if any(not isinstance(row, EarlyWarningScoreRow) for row in rows):
        raise ValueError("All threshold inputs must be EarlyWarningScoreRow values.")
    if any(row.partition != expected_partition for row in rows):
        raise ValueError(f"Expected only {expected_partition} rows.")
    if len({row.row_id for row in rows}) != len(rows):
        raise ValueError("Feature row IDs must be unique within a partition.")
    variants = {(row.horizon, row.tau_id, row.tau) for row in rows}
    if len(variants) != 1:
        raise ValueError("Threshold metrics must be evaluated for one exact (H, tau_id).")
    horizon, tau_id, tau = next(iter(variants))
    return horizon, tau_id, tau


def _validate_complete_days(days: Sequence[date]) -> tuple[date, ...]:
    if any(type(day) is not date for day in days):
        raise ValueError("Complete eligible-cohort days must be date values.")
    if len(set(days)) != len(days):
        raise ValueError("Complete eligible-cohort days must be unique.")
    return tuple(sorted(days))


def _cross_partition_episode_ids(
    calibration_rows: Sequence[EarlyWarningScoreRow],
    audit_rows: Sequence[EarlyWarningScoreRow],
    test_rows: Sequence[EarlyWarningScoreRow],
) -> frozenset[str]:
    calibration_ids = {row.q_episode_id for row in calibration_rows}
    audit_ids = {row.q_episode_id for row in audit_rows}
    test_ids = {row.q_episode_id for row in test_rows}
    return frozenset(
        (calibration_ids & audit_ids)
        | (calibration_ids & test_ids)
        | (audit_ids & test_ids)
    )


def _episode_groups(
    rows: Sequence[EarlyWarningScoreRow],
) -> Mapping[str, tuple[EarlyWarningScoreRow, ...]]:
    grouped: dict[str, list[EarlyWarningScoreRow]] = defaultdict(list)
    for row in rows:
        grouped[row.q_episode_id].append(row)
    return MappingProxyType(
        {
            q_episode_id: tuple(
                sorted(items, key=lambda item: (item.feature_as_of, item.row_id))
            )
            for q_episode_id, items in grouped.items()
        }
    )


def _first_score_crossing(
    rows: Sequence[EarlyWarningScoreRow],
    threshold: Decimal,
    target_lower_bound: datetime | None,
    target_upper_bound: datetime | None,
    *,
    early_event: bool,
    use_full_horizon_score: bool = False,
) -> EarlyWarningScoreRow | None:
    """Return the first crossing; early credit requires availability before the lower bound."""
    candidates: list[EarlyWarningScoreRow] = []
    for row in rows:
        if row.forecast_available_at is None or row.probabilities is None:
            continue
        probability = (
            row.probabilities.any_surge_probability
            if use_full_horizon_score
            else row.probabilities.early_probability
        )
        if probability < threshold:
            continue
        deadline = row.outcome_start_at + row.tau
        if row.forecast_available_at > deadline:
            continue
        if early_event and (
            target_lower_bound is None
            or target_upper_bound is None
            or target_upper_bound > deadline
            or row.forecast_available_at >= target_lower_bound
        ):
            continue
        candidates.append(row)
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda row: (row.forecast_available_at, row.feature_as_of, row.row_id),
    )


def _first_naive_breakout(
    rows: Sequence[EarlyWarningScoreRow],
    target_lower_bound: datetime | None,
    target_upper_bound: datetime | None,
    *,
    early_event: bool,
) -> EarlyWarningScoreRow | None:
    """Return the first actual breakout availability that is definitely pre-target."""
    candidates: list[EarlyWarningScoreRow] = []
    for row in rows:
        breakout_at = row.naive_breakout_at
        if breakout_at is None:
            continue
        deadline = row.outcome_start_at + row.tau
        if breakout_at > deadline:
            continue
        if early_event and (
            target_lower_bound is None
            or target_upper_bound is None
            or target_upper_bound > deadline
            or breakout_at >= target_lower_bound
        ):
            continue
        candidates.append(row)
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda row: (row.naive_breakout_at, row.feature_as_of, row.row_id),
    )


def _false_alert_class(rows: Sequence[EarlyWarningScoreRow]) -> str:
    if any(row.outcome_state == "late_target" for row in rows):
        return "late_target_only"
    if any(row.outcome_state == "stop_first" for row in rows):
        return "stop_first"
    return "no_event"


def _episode_target_interval(
    episode_rows: Sequence[EarlyWarningScoreRow],
    tau: timedelta,
) -> tuple[bool, bool, datetime | None, datetime | None]:
    """Resolve definite early-event versus tau-censored episode timing."""
    definite_targets = [
        row for row in episode_rows
        if row.outcome_state != "stop_first"
        and row.target_touch_lower_bound_at is not None
        and row.target_touch_upper_bound_at is not None
        and row.target_touch_upper_bound_at <= row.outcome_start_at + tau
    ]
    boundary_targets = [
        row for row in episode_rows
        if row.outcome_exclusion_reason == "target_touch_time_overlaps_tau_boundary"
        or (
            row.outcome_state != "stop_first"
            and row.target_touch_lower_bound_at is not None
            and row.target_touch_upper_bound_at is not None
            and row.target_touch_lower_bound_at <= row.outcome_start_at + tau
            < row.target_touch_upper_bound_at
        )
    ]
    target_rows = [
        row for row in episode_rows
        if row.outcome_state != "stop_first"
        and row.target_touch_lower_bound_at is not None
        and row.target_touch_upper_bound_at is not None
    ]
    is_early_event = bool(definite_targets)
    is_censored = not is_early_event and bool(boundary_targets)
    selected = (
        min(definite_targets, key=lambda row: (row.target_touch_lower_bound_at, row.row_id))
        if definite_targets
        else (
            min(boundary_targets, key=lambda row: (row.target_touch_lower_bound_at, row.row_id))
            if boundary_targets
            else (
                min(target_rows, key=lambda row: (row.target_touch_lower_bound_at, row.row_id))
                if target_rows else None
            )
        )
    )
    return (
        is_early_event,
        is_censored,
        selected.target_touch_lower_bound_at if selected is not None else None,
        selected.target_touch_upper_bound_at if selected is not None else None,
    )


def _score_one_episode(
    q_episode_id: str,
    start_day: date,
    episode_rows: Sequence[EarlyWarningScoreRow],
    threshold: Decimal,
) -> _EpisodeScore:
    """Score a single physical Q episode once for warning and entry outcomes."""
    tau = episode_rows[0].tau
    is_early_event, is_censored, target_lower, target_upper = _episode_target_interval(
        episode_rows, tau
    )
    first_alert = _first_score_crossing(
        episode_rows, threshold, target_lower, target_upper, early_event=False
    )
    first_warning = (
        _first_score_crossing(
            episode_rows, threshold, target_lower, target_upper, early_event=True
        )
        if is_early_event else None
    )
    tau_boundary_ambiguous = bool(
        first_alert is not None
        and target_lower is not None
        and target_upper is not None
        and target_lower <= first_alert.outcome_start_at + tau < target_upper
    )
    if first_warning is not None:
        timing_certainty: Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"] = "EARLY"
    elif first_alert is None or target_lower is None or target_upper is None:
        timing_certainty = "MISSING"
    elif first_alert.forecast_available_at is None:
        timing_certainty = "MISSING"
    elif first_alert.forecast_available_at < target_lower and tau_boundary_ambiguous:
        timing_certainty = "AMBIGUOUS"
    elif first_alert.forecast_available_at < target_lower:
        timing_certainty = "EARLY"
    elif first_alert.forecast_available_at < target_upper:
        timing_certainty = "AMBIGUOUS"
    else:
        timing_certainty = "LATE"

    detected = is_early_event and first_warning is not None
    evidence = first_warning.entry_quality_evidence if first_warning is not None else None
    entry_evidence_complete = bool(
        detected
        and target_lower is not None
        and evidence is not None
        and evidence.entry_fill_available_at < target_lower
        and evidence.entry_unit_value <= evidence.maximum_entry_unit_cost
    )
    entry_eq = (
        evidence.entry_low_quality
        if entry_evidence_complete and evidence is not None
        else None
    )
    actionable = bool(entry_eq is not None and entry_eq < ACTIONABLE_ENTRY_EQ_LIMIT)
    cost_complete = bool(first_warning is not None and first_warning.cost_complete)
    net_return = (
        first_warning.after_cost_net_return
        if first_warning is not None and cost_complete
        else None
    )
    naive = _first_naive_breakout(
        episode_rows, target_lower, target_upper, early_event=is_early_event
    )
    legacy_first_alert = _first_score_crossing(
        episode_rows,
        LEGACY_FULL_HORIZON_THRESHOLD,
        target_lower,
        target_upper,
        early_event=False,
        use_full_horizon_score=True,
    )
    legacy_first_warning = (
        _first_score_crossing(
            episode_rows,
            LEGACY_FULL_HORIZON_THRESHOLD,
            target_lower,
            target_upper,
            early_event=True,
            use_full_horizon_score=True,
        )
        if is_early_event else None
    )
    width = (
        _duration_seconds(target_upper - target_lower)
        if target_lower is not None and target_upper is not None
        else None
    )
    lead = (
        _duration_seconds(target_lower - first_warning.forecast_available_at)
        if target_lower is not None and first_warning is not None
        and first_warning.forecast_available_at is not None
        else None
    )
    has_false_alert = not is_early_event and not is_censored and first_alert is not None
    return _EpisodeScore(
        q_episode_id=q_episode_id,
        start_day=start_day,
        is_early_event=is_early_event,
        is_censored=is_censored,
        detected=detected,
        actionable_entry=actionable,
        actionable_entry_low_quality=entry_eq if actionable else None,
        warning_timing_certainty=timing_certainty,
        target_touch_interval_width_seconds=width,
        false_alert=has_false_alert,
        false_alert_class=_false_alert_class(episode_rows) if has_false_alert else None,
        target_time=target_lower,
        first_warning_available_at=(
            first_warning.forecast_available_at if first_warning is not None else None
        ),
        warning_lead_seconds=lead,
        entry_low_quality=entry_eq,
        after_cost_net_return=net_return,
        cost_complete=cost_complete,
        naive_detected=is_early_event and naive is not None,
        naive_false_alert=not is_early_event and not is_censored and naive is not None,
        legacy_detected=is_early_event and legacy_first_warning is not None,
        legacy_false_alert=(
            not is_early_event and not is_censored and legacy_first_alert is not None
        ),
    )


def _score_episodes(
    rows: Sequence[EarlyWarningScoreRow],
    threshold: Decimal,
    complete_days: frozenset[date],
) -> tuple[_EpisodeScore, ...]:
    scores: list[_EpisodeScore] = []
    for q_episode_id, all_episode_rows in _episode_groups(rows).items():
        start_day = min(row.feature_as_of.date() for row in all_episode_rows)
        if start_day not in complete_days:
            continue
        episode_rows = tuple(
            row for row in all_episode_rows if row.feature_as_of.date() in complete_days
        )
        if episode_rows:
            scores.append(
                _score_one_episode(q_episode_id, start_day, episode_rows, threshold)
            )
    return tuple(scores)


def _full_week_clusters(
    complete_days: tuple[date, ...],
    episodes: Sequence[_EpisodeScore],
) -> tuple[_WeekCluster, ...]:
    days_by_week: dict[date, set[date]] = defaultdict(set)
    for day in complete_days:
        monday = day - timedelta(days=day.weekday())
        days_by_week[monday].add(day)
    full_weeks = {
        monday
        for monday, days in days_by_week.items()
        if len(days) == 7
        and all(monday + timedelta(days=offset) in days for offset in range(7))
    }
    event_counts: dict[date, list[int]] = {
        monday: [0, 0, 0] for monday in full_weeks
    }
    for event in episodes:
        monday = event.start_day - timedelta(days=event.start_day.weekday())
        if monday not in full_weeks:
            continue
        counts = event_counts[monday]
        if event.is_early_event:
            counts[0] += 1
            if event.detected:
                counts[1] += 1
        if event.false_alert:
            counts[2] += 1
    return tuple(
        _WeekCluster(monday, *event_counts[monday])
        for monday in sorted(full_weeks)
    )


def _quantile(values: Sequence[Decimal], probability: float) -> Decimal:
    if not values:
        raise ValueError("A quantile requires at least one value.")
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, ceil(probability * len(ordered)) - 1))
    return ordered[index]


def _bootstrap_intervals(
    clusters: Sequence[_WeekCluster],
) -> tuple[tuple[Decimal, Decimal], Decimal]:
    rng = Random(_BOOTSTRAP_SEED)
    recall_samples: list[Decimal] = []
    false_rate_samples: list[Decimal] = []
    count = len(clusters)
    for _ in range(BOOTSTRAP_REPLICATES):
        selected = [clusters[rng.randrange(count)] for _ in range(count)]
        eligible = sum(item.eligible_early_events for item in selected)
        detected = sum(item.detected_early_events for item in selected)
        false_alerts = sum(item.false_alerts for item in selected)
        recall_samples.append(
            Decimal(detected) / Decimal(eligible) if eligible else _ZERO
        )
        false_rate_samples.append(
            Decimal(false_alerts) / Decimal(7 * count)
        )
    return (
        (_quantile(recall_samples, 0.025), _quantile(recall_samples, 0.975)),
        _quantile(false_rate_samples, 0.95),
    )


def _poisson_upper_rate(
    false_alert_count: int,
    complete_day_count: int,
    clusters: Sequence[_WeekCluster],
) -> Decimal:
    """Provisional one-sided Poisson-style diagnostic with reduced effective exposure.

    The Wilson-Hilferty approximation avoids an optional statistics dependency.
    Weekly Fano overdispersion reduces effective days; the result is not an exact
    confidence bound under arbitrary dependence or overdispersion.
    """
    weekly_counts = [cluster.false_alerts for cluster in clusters]
    mean_weekly = sum(weekly_counts) / len(weekly_counts)
    if mean_weekly > 0 and len(weekly_counts) > 1:
        variance = sum((value - mean_weekly) ** 2 for value in weekly_counts) / (
            len(weekly_counts) - 1
        )
        design_effect = max(1.0, variance / mean_weekly)
    else:
        design_effect = 1.0
    effective_days = complete_day_count / design_effect
    if false_alert_count == 0:
        # Exact one-sided 95% Poisson upper count: -ln(0.05).
        upper_count = 2.995732273553991
    elif false_alert_count == 1:
        # Exact one-sided 95% Poisson upper count for one observed event.
        upper_count = 4.743864518390577
    else:
        degrees_freedom = 2.0 * (false_alert_count + 1)
        z_95 = 1.6448536269514722
        wilson_hilferty = (
            1.0
            - 2.0 / (9.0 * degrees_freedom)
            + z_95 * sqrt(2.0 / (9.0 * degrees_freedom))
        )
        upper_count = 0.5 * degrees_freedom * wilson_hilferty**3
    return Decimal(str(upper_count / effective_days))


def _threshold_support_statistics(
    complete_days: tuple[date, ...],
    episodes: Sequence[_EpisodeScore],
    early_events: Sequence[_EpisodeScore],
    detected_events: Sequence[_EpisodeScore],
    false_alerts: Sequence[_EpisodeScore],
) -> _ThresholdSupport:
    """Compute complete-week support, event recall and false-alert uncertainty."""
    complete_weeks = _full_week_clusters(complete_days, episodes)
    event_weeks = sum(
        1 for cluster in complete_weeks if cluster.eligible_early_events > 0
    )
    false_by_class = {
        "late_target_only": sum(
            event.false_alert_class == "late_target_only" for event in false_alerts
        ),
        "stop_first": sum(
            event.false_alert_class == "stop_first" for event in false_alerts
        ),
        "no_event": sum(
            event.false_alert_class == "no_event" for event in false_alerts
        ),
    }
    reasons: list[str] = []
    if len(complete_days) < MIN_COMPLETE_UTC_DAYS:
        reasons.append("insufficient_complete_utc_days")
    if len(complete_weeks) < MIN_COMPLETE_CALENDAR_WEEKS:
        reasons.append("insufficient_complete_calendar_week_clusters")
    clustered_early_events = sum(
        cluster.eligible_early_events for cluster in complete_weeks
    )
    if clustered_early_events < MIN_EARLY_EVENT_EPISODES:
        reasons.append("insufficient_distinct_early_event_episodes")
    if event_weeks < MIN_EARLY_EVENT_WEEKS:
        reasons.append("insufficient_early_event_week_clusters")
    eligible_count = len(early_events)
    detected_count = len(detected_events)
    point_false_rate = (
        Decimal(len(false_alerts)) / Decimal(len(complete_days))
        if complete_days else None
    )
    recall = (
        Decimal(detected_count) / Decimal(eligible_count)
        if eligible_count else None
    )
    recall_ci: tuple[Decimal, Decimal] | None = None
    upper_bound: Decimal | None = None
    if not reasons:
        recall_ci, bootstrap_false_upper = _bootstrap_intervals(complete_weeks)
        clustered_false_alerts = sum(
            cluster.false_alerts for cluster in complete_weeks
        )
        clustered_complete_days = 7 * len(complete_weeks)
        garwood_upper = _poisson_upper_rate(
            clustered_false_alerts, clustered_complete_days, complete_weeks
        )
        upper_bound = max(bootstrap_false_upper, garwood_upper)
    return _ThresholdSupport(
        complete_weeks=complete_weeks,
        event_weeks=event_weeks,
        false_by_class=MappingProxyType(false_by_class),
        reasons=tuple(reasons),
        point_false_rate=point_false_rate,
        recall=recall,
        recall_ci=recall_ci,
        upper_bound=upper_bound,
    )


def _threshold_metrics(
    rows: Sequence[EarlyWarningScoreRow],
    threshold: Decimal,
    complete_days: tuple[date, ...],
) -> ThresholdMetrics:
    day_set = frozenset(complete_days)
    episodes = _score_episodes(rows, threshold, day_set)
    early_events = [event for event in episodes if event.is_early_event]
    detected_events = [event for event in early_events if event.detected]
    actionable_events = [event for event in early_events if event.actionable_entry]
    false_alerts = [event for event in episodes if event.false_alert]
    timing_counts = {
        certainty: sum(event.warning_timing_certainty == certainty for event in episodes)
        for certainty in ("EARLY", "AMBIGUOUS", "LATE", "MISSING")
    }
    interval_widths = tuple(
        event.target_touch_interval_width_seconds for event in episodes
        if event.target_touch_interval_width_seconds is not None
    )
    censored_episode_count = sum(event.is_censored for event in episodes)
    support = _threshold_support_statistics(
        complete_days, episodes, early_events, detected_events, false_alerts
    )
    eligible_count = len(early_events)
    detected_count = len(detected_events)

    detected_eq = [event.entry_low_quality for event in detected_events]
    complete_eq = (
        [value for value in detected_eq if value is not None]
        if all(value is not None for value in detected_eq)
        else []
    )
    detected_actionable_eq = [
        event.actionable_entry_low_quality for event in detected_events
    ]
    complete_actionable_eq = [
        value for value in detected_actionable_eq if value is not None
    ]
    leads = [event.warning_lead_seconds for event in detected_events]
    complete_leads = (
        [value for value in leads if value is not None]
        if all(value is not None for value in leads)
        else []
    )
    cost_complete_count = sum(event.cost_complete for event in detected_events)
    complete_returns = (
        [
            event.after_cost_net_return
            for event in detected_events
            if event.after_cost_net_return is not None
        ]
        if detected_events and cost_complete_count == len(detected_events)
        else []
    )
    status: Literal["EVALUABLE", "NOT_EVALUABLE"] = (
        "NOT_EVALUABLE" if support.reasons else "EVALUABLE"
    )
    uncertainty_status: Literal["PROVISIONAL", "NOT_EVALUABLE"] = (
        "NOT_EVALUABLE" if support.reasons else "PROVISIONAL"
    )
    meets_budget = (
        support.upper_bound <= FALSE_ALERT_BUDGET
        if support.upper_bound is not None
        else None
    )
    return ThresholdMetrics(
        threshold=threshold,
        partition_provenance="CALLER_ATTESTED",
        exposure_provenance="CALLER_ATTESTED",
        calibration_provenance="CALLER_ATTESTED",
        status=status,
        uncertainty_status=uncertainty_status,
        not_evaluable_reasons=support.reasons,
        eligible_early_event_count=eligible_count,
        detected_event_count=detected_count,
        missed_event_count=eligible_count - detected_count,
        event_recall=support.recall,
        event_recall_ci_95=support.recall_ci,
        false_alert_episode_count=len(false_alerts),
        false_alert_episodes_per_complete_utc_day=support.point_false_rate,
        false_alert_rate_upper_95=support.upper_bound,
        false_alert_budget=FALSE_ALERT_BUDGET,
        meets_false_alert_budget=meets_budget,
        complete_eligible_utc_day_count=len(complete_days),
        complete_calendar_week_cluster_count=len(support.complete_weeks),
        early_event_week_cluster_count=support.event_weeks,
        late_target_only_false_alerts=support.false_by_class["late_target_only"],
        stop_first_false_alerts=support.false_by_class["stop_first"],
        no_event_false_alerts=support.false_by_class["no_event"],
        median_entry_low_quality=(
            Decimal(str(median(complete_eq))) if complete_eq else None
        ),
        actionable_entry_count=len(actionable_events),
        actionable_entry_recall=(
            Decimal(len(actionable_events)) / Decimal(eligible_count) if eligible_count else None
        ),
        median_actionable_entry_low_quality=(
            Decimal(str(median(complete_actionable_eq))) if complete_actionable_eq else None
        ),
        warning_timing_early_count=timing_counts["EARLY"],
        warning_timing_ambiguous_count=timing_counts["AMBIGUOUS"],
        warning_timing_late_count=timing_counts["LATE"],
        warning_timing_missing_count=timing_counts["MISSING"],
        target_touch_interval_width_seconds=interval_widths,
        tau_boundary_censored_episode_count=censored_episode_count,
        median_warning_lead_seconds=(
            Decimal(str(median(complete_leads))) if complete_leads else None
        ),
        median_cost_complete_after_cost_return=(
            Decimal(str(median(complete_returns))) if complete_returns else None
        ),
        cost_complete_detection_count=cost_complete_count,
        naive_breakout_episode_count=(
            sum(event.naive_detected for event in early_events)
            + sum(event.naive_false_alert for event in episodes)
        ),
        naive_breakout_detected_early_event_count=sum(
            event.naive_detected for event in early_events
        ),
        naive_breakout_false_alert_episode_count=sum(
            event.naive_false_alert for event in episodes
        ),
        legacy_full_horizon_0_70_detected_early_event_count=sum(
            event.legacy_detected for event in early_events
        ),
        legacy_full_horizon_0_70_false_alert_episode_count=sum(
            event.legacy_false_alert for event in episodes
        ),
    )


def _validate_threshold_grid(
    thresholds: Sequence[Decimal],
) -> tuple[Decimal, ...]:
    if not thresholds:
        raise ValueError("At least one early-probability cutoff is required.")
    normalized: list[Decimal] = []
    for threshold in thresholds:
        if (
            not isinstance(threshold, Decimal)
            or not threshold.is_finite()
            or threshold <= _ZERO
            or threshold > _ONE
        ):
            raise ValueError("Early-probability cutoffs must be finite Decimals in (0, 1].")
        if threshold == LEGACY_FULL_HORIZON_THRESHOLD:
            raise ValueError("0.70 is reserved for the labelled legacy full-horizon comparator.")
        if threshold not in DEFAULT_EARLY_THRESHOLD_GRID:
            raise ValueError("Cutoffs must come from the frozen 0.01–1.00 grid excluding 0.70.")
        if threshold in normalized:
            raise ValueError("Early-probability cutoff grid values must be unique.")
        normalized.append(threshold)
    return tuple(sorted(normalized))


def _select_tied_operating_point(
    feasible: Sequence[ThresholdMetrics],
) -> ThresholdMetrics:
    max_recall = max(item.event_recall or _ZERO for item in feasible)
    tied = [item for item in feasible if item.event_recall == max_recall]
    if len(tied) == 1:
        return tied[0]
    if all(item.actionable_entry_recall is not None for item in tied):
        best_actionable_recall = max(
            item.actionable_entry_recall
            for item in tied
            if item.actionable_entry_recall is not None
        )
        tied = [item for item in tied if item.actionable_entry_recall == best_actionable_recall]
    if len(tied) == 1:
        return tied[0]
    if all(item.median_entry_low_quality is not None for item in tied):
        best_eq = min(
            item.median_entry_low_quality
            for item in tied
            if item.median_entry_low_quality is not None
        )
        tied = [item for item in tied if item.median_entry_low_quality == best_eq]
    if len(tied) == 1:
        return tied[0]
    if all(item.median_warning_lead_seconds is not None for item in tied):
        best_lead = max(
            item.median_warning_lead_seconds
            for item in tied
            if item.median_warning_lead_seconds is not None
        )
        tied = [item for item in tied if item.median_warning_lead_seconds == best_lead]
    if len(tied) == 1:
        return tied[0]
    if all(item.median_cost_complete_after_cost_return is not None for item in tied):
        best_return = max(
            item.median_cost_complete_after_cost_return
            for item in tied
            if item.median_cost_complete_after_cost_return is not None
        )
        tied = [
            item for item in tied
            if item.median_cost_complete_after_cost_return == best_return
        ]
    if len(tied) == 1:
        return tied[0]
    best_point_rate = min(
        item.false_alert_episodes_per_complete_utc_day or _ZERO for item in tied
    )
    tied = [
        item
        for item in tied
        if (item.false_alert_episodes_per_complete_utc_day or _ZERO) == best_point_rate
    ]
    return max(tied, key=lambda item: item.threshold)


def _rows_fingerprint(rows: Sequence[EarlyWarningScoreRow]) -> str:
    """Stable digest binds exact validation row values, labels and provenance inputs."""
    records: list[str] = []
    for row in sorted(rows, key=lambda item: item.row_id):
        probabilities = row.probabilities
        probability_values = (
            (
                str(probabilities.early_target),
                str(probabilities.late_target),
                str(probabilities.stop_first),
                str(probabilities.no_event),
            )
            if probabilities is not None
            else None
        )
        evidence = row.entry_quality_evidence
        evidence_values = (
            (
                evidence.q_episode_id,
                evidence.horizon,
                evidence.tau_id,
                evidence.source_row_id,
                evidence.replay_id,
                str(evidence.entry_low_quality),
                evidence.entry_fill_available_at.isoformat(),
                str(evidence.entry_unit_value),
                str(evidence.maximum_entry_unit_cost),
                str(evidence.entry_fill_complete),
                str(evidence.filled_quantity),
                str(evidence.rounded_quantity),
                str(evidence.entry_fee_complete),
                evidence.fee_rounding_provenance_id,
            )
            if evidence is not None
            else None
        )
        values = (
            row.row_id, row.q_episode_id, row.horizon, row.tau_id,
            str(row.tau.total_seconds()), row.partition,
            row.partition_manifest_id, row.calibration_attestation_id,
            row.feature_as_of.isoformat(), row.feature_available_at.isoformat(),
            row.outcome_start_at.isoformat(), row.outcome_state,
            row.target_touch_at.isoformat() if row.target_touch_at else None,
            (
                row.target_touch_lower_bound_at.isoformat()
                if row.target_touch_lower_bound_at
                else None
            ),
            (
                row.target_touch_upper_bound_at.isoformat()
                if row.target_touch_upper_bound_at
                else None
            ),
            row.outcome_exclusion_reason,
            row.forecast_available_at.isoformat() if row.forecast_available_at else None,
            probability_values, evidence_values,
            str(row.after_cost_net_return) if row.after_cost_net_return is not None else None,
            str(row.cost_complete),
            row.naive_breakout_at.isoformat() if row.naive_breakout_at else None,
        )
        records.append(repr(values))
    return sha256("\n".join(records).encode("utf-8")).hexdigest()


def select_early_warning_threshold(
    calibration_fit_rows: Sequence[EarlyWarningScoreRow],
    validation_audit_rows: Sequence[EarlyWarningScoreRow],
    complete_calibration_days: Sequence[date],
    *,
    complete_validation_days: Sequence[date],
    complete_temporal_test_days: Sequence[date],
    complete_unseen_instrument_test_days: Sequence[date],
    partition_manifest_id: str,
    scan_ledger_manifest_id: str,
    calibration_attestation_id: str,
    candidate_thresholds: Sequence[Decimal] = DEFAULT_EARLY_THRESHOLD_GRID,
    temporal_test_rows: Sequence[EarlyWarningScoreRow] = (),
    unseen_instrument_test_rows: Sequence[EarlyWarningScoreRow] = (),
) -> EarlyWarningThresholdSelection:
    """Choose a cutoff from caller-attested partitions/exposure; no provenance is verified."""
    for name, value in (
        ("partition_manifest_id", partition_manifest_id),
        ("scan_ledger_manifest_id", scan_ledger_manifest_id),
        ("calibration_attestation_id", calibration_attestation_id),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty caller-attestation identifier.")
    horizon, tau_id, tau = _validate_rows(calibration_fit_rows, "calibration_fit")
    audit_variant = _validate_rows(
        validation_audit_rows, "validation_audit"
    )
    temporal_variant = _validate_rows(
        temporal_test_rows, "temporal_test", allow_empty=True
    )
    unseen_variant = _validate_rows(
        unseen_instrument_test_rows, "unseen_instrument_test", allow_empty=True
    )
    for variant in (audit_variant, temporal_variant, unseen_variant):
        if variant[0] and variant != (horizon, tau_id, tau):
            raise ValueError("All partitions must retain the exact same (H, tau_id).")
    all_rows = (
        *calibration_fit_rows,
        *validation_audit_rows,
        *temporal_test_rows,
        *unseen_instrument_test_rows,
    )
    if len({row.row_id for row in all_rows}) != len(all_rows):
        raise ValueError("Feature row IDs must be globally unique across all partitions.")
    if any(row.partition_manifest_id != partition_manifest_id for row in all_rows):
        raise ValueError("Every row must match the caller-attested partition manifest.")
    if any(row.calibration_attestation_id != calibration_attestation_id for row in all_rows):
        raise ValueError(
            "Every probability row must match the caller-attested calibration identity."
        )
    thresholds = _validate_threshold_grid(candidate_thresholds)
    days = _validate_complete_days(complete_calibration_days)
    validation_days = _validate_complete_days(complete_validation_days)
    temporal_days = _validate_complete_days(complete_temporal_test_days)
    unseen_days = _validate_complete_days(complete_unseen_instrument_test_days)
    partition_day_sets = (
        set(days),
        set(validation_days),
        set(temporal_days),
        set(unseen_days),
    )
    for index, day_set in enumerate(partition_day_sets):
        if any(day_set & other for other in partition_day_sets[index + 1:]):
            raise ValueError("Complete UTC cohort days must be disjoint across all partitions.")
    if days and validation_days and max(days) >= min(validation_days):
        raise ValueError(
            "Validation-audit complete days must be strictly later than calibration-fit days."
        )
    row_day_sets = (
        {row.feature_as_of.date() for row in calibration_fit_rows},
        {row.feature_as_of.date() for row in validation_audit_rows},
        {row.feature_as_of.date() for row in temporal_test_rows},
        {row.feature_as_of.date() for row in unseen_instrument_test_rows},
    )
    for index, row_days in enumerate(row_day_sets):
        if any(row_days & other for other in row_day_sets[index + 1:]):
            raise ValueError("A UTC cohort day cannot contain rows from multiple partitions.")
    for manifest_index, manifest_days in enumerate(partition_day_sets):
        for row_index, row_days in enumerate(row_day_sets):
            if manifest_index != row_index and manifest_days & row_days:
                raise ValueError(
                    "A complete UTC day manifest cannot overlap another partition's rows."
                )
    excluded = _cross_partition_episode_ids(
        calibration_fit_rows,
        validation_audit_rows,
        (*temporal_test_rows, *unseen_instrument_test_rows),
    )
    fit_rows = tuple(row for row in calibration_fit_rows if row.q_episode_id not in excluded)
    metrics = tuple(
        _threshold_metrics(fit_rows, threshold, days)
        for threshold in thresholds
    )
    evaluable = [item for item in metrics if item.status == "EVALUABLE"]
    feasible = [item for item in evaluable if item.meets_false_alert_budget is True]
    if feasible:
        winner = _select_tied_operating_point(feasible)
        status: Literal["SELECTED", "NOT_EVALUABLE", "NO_FEASIBLE_THRESHOLD"] = "SELECTED"
        selected_threshold = winner.threshold
    elif not evaluable:
        status = "NOT_EVALUABLE"
        selected_threshold = None
    else:
        status = "NO_FEASIBLE_THRESHOLD"
        selected_threshold = None
    return EarlyWarningThresholdSelection(
        status=status,
        horizon=horizon,
        tau_id=tau_id,
        tau=tau,
        selected_threshold=selected_threshold,
        candidate_metrics=metrics,
        excluded_cross_partition_episode_count=len(excluded),
        excluded_q_episode_ids=excluded,
        complete_calibration_days=days,
        complete_validation_days=validation_days,
        complete_temporal_test_days=temporal_days,
        complete_unseen_instrument_test_days=unseen_days,
        partition_manifest_id=partition_manifest_id,
        scan_ledger_manifest_id=scan_ledger_manifest_id,
        calibration_attestation_id=calibration_attestation_id,
        validation_row_ids=frozenset(row.row_id for row in validation_audit_rows),
        validation_rows_fingerprint=_rows_fingerprint(validation_audit_rows),
        partition_provenance="CALLER_ATTESTED",
        exposure_provenance="CALLER_ATTESTED",
        calibration_provenance="CALLER_ATTESTED",
    )


def _early_probability_brier(
    rows: Sequence[EarlyWarningScoreRow],
    complete_days: frozenset[date],
) -> tuple[Decimal | None, int, int]:
    by_episode: dict[str, list[Decimal]] = defaultdict(list)
    row_count = 0
    for row in rows:
        if (
            row.feature_as_of.date() not in complete_days
            or row.forecast_available_at is None
            or row.probabilities is None
        ):
            continue
        tau_deadline = row.outcome_start_at + row.tau
        if row.forecast_available_at > tau_deadline:
            continue
        target_lower = row.target_touch_lower_bound_at
        target_upper = row.target_touch_upper_bound_at
        if row.outcome_exclusion_reason is not None:
            continue
        is_early_target = (
            row.outcome_state == "early_target"
            and target_lower is not None
            and target_upper is not None
            and target_upper <= tau_deadline
        )
        if is_early_target:
            if target_lower is None or row.forecast_available_at >= target_lower:
                continue
            label = _ONE
        else:
            label = _ZERO
        error = row.probabilities.early_probability - label
        by_episode[row.q_episode_id].append(error * error)
        row_count += 1
    if not by_episode:
        return None, 0, 0
    episode_scores = [
        sum(values, _ZERO) / Decimal(len(values))
        for values in by_episode.values()
    ]
    brier = sum(episode_scores, _ZERO) / Decimal(len(episode_scores))
    return brier, row_count, len(by_episode)


def audit_early_warning_threshold(
    selection: EarlyWarningThresholdSelection,
    validation_audit_rows: Sequence[EarlyWarningScoreRow],
    complete_validation_days: Sequence[date],
    *,
    partition_manifest_id: str,
    scan_ledger_manifest_id: str,
    calibration_attestation_id: str,
) -> EarlyWarningThresholdAudit:
    """Audit one frozen cutoff against exact caller-attested rows, manifests and days."""
    if selection.status != "SELECTED" or selection.selected_threshold is None:
        raise ValueError("Only a selected calibration_fit cutoff can be audited.")
    for name, value, expected in (
        ("partition_manifest_id", partition_manifest_id, selection.partition_manifest_id),
        ("scan_ledger_manifest_id", scan_ledger_manifest_id, selection.scan_ledger_manifest_id),
        (
            "calibration_attestation_id",
            calibration_attestation_id,
            selection.calibration_attestation_id,
        ),
    ):
        if not isinstance(value, str) or value != expected:
            raise ValueError(f"{name} differs from the frozen selection manifest.")
    variant = _validate_rows(
        validation_audit_rows, "validation_audit"
    )
    if any(
        row.partition_manifest_id != selection.partition_manifest_id
        or row.calibration_attestation_id != selection.calibration_attestation_id
        for row in validation_audit_rows
    ):
        raise ValueError("Audit rows differ from the frozen caller-attested manifests.")
    if frozenset(row.row_id for row in validation_audit_rows) != selection.validation_row_ids:
        raise ValueError("Validation audit row IDs differ from the frozen selection population.")
    if _rows_fingerprint(validation_audit_rows) != selection.validation_rows_fingerprint:
        raise ValueError(
            "Validation audit row contents differ from the frozen selection fingerprint."
        )
    expected_variant = (selection.horizon, selection.tau_id, selection.tau)
    if variant[0] and variant != expected_variant:
        raise ValueError("Validation audit rows do not match the frozen H/tau variant.")
    excluded = selection.excluded_q_episode_ids
    audit_rows = tuple(
        row for row in validation_audit_rows if row.q_episode_id not in excluded
    )
    days = _validate_complete_days(complete_validation_days)
    if days != selection.complete_validation_days:
        raise ValueError("Complete validation days differ from the frozen selection exposure.")
    calibration_days = set(selection.complete_calibration_days)
    validation_days = set(days)
    if validation_days & calibration_days:
        raise ValueError("Calibration-fit and validation-audit UTC days must be disjoint.")
    test_days = (
        set(selection.complete_temporal_test_days)
        | set(selection.complete_unseen_instrument_test_days)
    )
    if test_days & (validation_days | calibration_days):
        raise ValueError("A complete UTC day cannot be shared by validation and test.")
    metrics = _threshold_metrics(audit_rows, selection.selected_threshold, days)
    brier, brier_rows, brier_episodes = _early_probability_brier(
        audit_rows, frozenset(days)
    )
    return EarlyWarningThresholdAudit(
        selected_threshold=selection.selected_threshold,
        metrics=metrics,
        early_probability_brier=brier,
        brier_row_count=brier_rows,
        brier_episode_count=brier_episodes,
        excluded_cross_partition_episode_count=len(excluded),
    )
