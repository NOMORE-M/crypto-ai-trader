"""Research-only early-target threshold selection and audit contract.

This module consumes already calibrated four-state probabilities. It does not
fit a model, fit calibration, change forecasts, or expose a production decision.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from math import ceil, sqrt
from random import Random
from statistics import median
from types import MappingProxyType
from typing import Literal, Mapping, Sequence

from crypto_trader.surge_evaluation import FourStateSurgeProbabilities


FALSE_ALERT_BUDGET = Decimal("0.1")
LEGACY_FULL_HORIZON_THRESHOLD = Decimal("0.70")
MIN_COMPLETE_UTC_DAYS = 70
MIN_COMPLETE_CALENDAR_WEEKS = 10
MIN_EARLY_EVENT_EPISODES = 20
MIN_EARLY_EVENT_WEEKS = 5
BOOTSTRAP_REPLICATES = 2_000
_BOOTSTRAP_SEED = 450
_ZERO = Decimal("0")
_ONE = Decimal("1")

Partition = Literal[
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
class EarlyWarningScoreRow:
    """One completed Q_t feature row with its actual forecast availability."""

    row_id: str
    q_episode_id: str
    horizon: str
    tau_id: str
    tau: timedelta
    partition: Partition
    feature_as_of: datetime
    feature_available_at: datetime
    outcome_start_at: datetime
    outcome_state: OutcomeState
    target_touch_at: datetime | None
    forecast_available_at: datetime | None
    probabilities: FourStateSurgeProbabilities | None
    entry_low_quality: Decimal | None = None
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
        if self.partition not in (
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
        ):
            raise ValueError("Unsupported four-state outcome.")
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
        if self.target_touch_at is not None:
            target_time = _aware_utc(self.target_touch_at, "target_touch_at")
            if target_time < self.outcome_start_at:
                raise ValueError("target_touch_at cannot precede outcome_start_at.")
            object.__setattr__(self, "target_touch_at", target_time)
        if (self.forecast_available_at is None) != (self.probabilities is None):
            raise ValueError(
                "forecast_available_at and four-state probabilities must be supplied together."
            )
        if self.probabilities is not None and not isinstance(
            self.probabilities, FourStateSurgeProbabilities
        ):
            raise ValueError("Forecast probabilities must use the four-state contract.")
        if self.outcome_state == "early_target":
            if (
                self.target_touch_at is None
                or not (
                    timedelta(0)
                    <= self.target_touch_at - outcome_start_at
                    <= self.tau
                )
            ):
                raise ValueError(
                    "early_target outcome must have a tau-qualified target-touch time."
                )
        if (
            self.target_touch_at is not None
            and timedelta(0) <= self.target_touch_at - outcome_start_at <= self.tau
            and self.outcome_state != "early_target"
        ):
            raise ValueError(
                "A tau-qualified target touch must retain the early_target outcome state."
            )
        if self.outcome_state == "late_target" and (
            self.target_touch_at is None
            or self.target_touch_at - outcome_start_at <= self.tau
        ):
            raise ValueError(
                "late_target outcome must retain a target touch outside tau."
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
            object.__setattr__(
                self, "naive_breakout_at", _aware_utc(self.naive_breakout_at, "naive_breakout_at")
            )
        for name in ("entry_low_quality", "after_cost_net_return"):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, Decimal) or not value.is_finite()
            ):
                raise ValueError(f"{name} must be a finite Decimal when supplied.")
        if self.cost_complete and self.after_cost_net_return is None:
            raise ValueError("A cost-complete row requires its after-cost net return.")
        if not self.cost_complete and self.after_cost_net_return is not None:
            raise ValueError("Partial-cost rows cannot publish after-cost net return.")


@dataclass(frozen=True, slots=True)
class ThresholdMetrics:
    """One cutoff's event-level operating point and uncertainty diagnostics."""

    threshold: Decimal
    status: Literal["EVALUABLE", "NOT_EVALUABLE"]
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
    median_warning_lead_seconds: Decimal | None
    median_cost_complete_after_cost_return: Decimal | None
    cost_complete_detection_count: int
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
    detected: bool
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


def _aware_utc(value: datetime, name: str) -> datetime:
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise ValueError(f"{name} must be timezone-aware.")
    return value.astimezone(timezone.utc)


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
    target_time: datetime | None,
    *,
    early_event: bool,
    use_full_horizon_score: bool = False,
) -> EarlyWarningScoreRow | None:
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
            target_time is None
            or target_time < row.outcome_start_at
            or target_time > deadline
            or row.forecast_available_at >= target_time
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
    target_time: datetime | None,
    *,
    early_event: bool,
) -> EarlyWarningScoreRow | None:
    candidates: list[EarlyWarningScoreRow] = []
    for row in rows:
        if row.naive_breakout_at is None:
            continue
        deadline = row.outcome_start_at + row.tau
        if row.naive_breakout_at > deadline:
            continue
        if early_event and (
            target_time is None
            or target_time < row.outcome_start_at
            or target_time > deadline
            or row.naive_breakout_at >= target_time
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


def _score_episodes(
    rows: Sequence[EarlyWarningScoreRow],
    threshold: Decimal,
    complete_days: frozenset[date],
) -> tuple[_EpisodeScore, ...]:
    scores: list[_EpisodeScore] = []
    for q_episode_id, episode_rows in _episode_groups(rows).items():
        start_day = min(row.feature_as_of.date() for row in episode_rows)
        if start_day not in complete_days:
            continue
        tau = episode_rows[0].tau
        early_targets = [
            row.target_touch_at
            for row in episode_rows
            if row.outcome_state == "early_target"
            and row.target_touch_at is not None
            and timedelta(0) <= row.target_touch_at - row.outcome_start_at <= tau
        ]
        is_early_event = bool(early_targets)
        target_time = min(early_targets) if early_targets else None
        first_warning = _first_score_crossing(
            episode_rows,
            threshold,
            target_time,
            early_event=is_early_event,
        )
        first_alert = (
            first_warning
            if is_early_event
            else _first_score_crossing(
                episode_rows,
                threshold,
                None,
                early_event=False,
            )
        )
        detected = is_early_event and first_warning is not None
        false_alert = not is_early_event and first_alert is not None
        false_class = _false_alert_class(episode_rows) if false_alert else None
        lead = (
            Decimal(str((target_time - first_warning.forecast_available_at).total_seconds()))
            if target_time is not None and first_warning is not None
            and first_warning.forecast_available_at is not None
            else None
        )
        eq = first_warning.entry_low_quality if first_warning is not None else None
        cost_complete = bool(first_warning is not None and first_warning.cost_complete)
        net_return = (
            first_warning.after_cost_net_return
            if first_warning is not None and cost_complete
            else None
        )

        naive = _first_naive_breakout(
            episode_rows, target_time, early_event=is_early_event
        )
        naive_detected = is_early_event and naive is not None
        naive_false = not is_early_event and naive is not None
        legacy = _first_score_crossing(
            episode_rows,
            LEGACY_FULL_HORIZON_THRESHOLD,
            target_time,
            early_event=is_early_event,
            use_full_horizon_score=True,
        )
        legacy_detected = is_early_event and legacy is not None
        legacy_false = (
            not is_early_event
            and _first_score_crossing(
                episode_rows,
                LEGACY_FULL_HORIZON_THRESHOLD,
                None,
                early_event=False,
                use_full_horizon_score=True,
            ) is not None
        )
        scores.append(
            _EpisodeScore(
                q_episode_id=q_episode_id,
                start_day=start_day,
                is_early_event=is_early_event,
                detected=detected,
                false_alert=false_alert,
                false_alert_class=false_class,
                target_time=target_time,
                first_warning_available_at=(
                    first_warning.forecast_available_at
                    if first_warning is not None
                    else None
                ),
                warning_lead_seconds=lead,
                entry_low_quality=eq,
                after_cost_net_return=net_return,
                cost_complete=cost_complete,
                naive_detected=naive_detected,
                naive_false_alert=naive_false,
                legacy_detected=legacy_detected,
                legacy_false_alert=legacy_false,
            )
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
    """One-sided 95% Garwood-style bound, with weekly overdispersion inflation.

    The Wilson-Hilferty approximation avoids an optional statistics dependency.
    All symbols and episodes are first aggregated into calendar-week clusters.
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


def _threshold_metrics(
    rows: Sequence[EarlyWarningScoreRow],
    threshold: Decimal,
    complete_days: tuple[date, ...],
) -> ThresholdMetrics:
    day_set = frozenset(complete_days)
    episodes = _score_episodes(rows, threshold, day_set)
    early_events = [event for event in episodes if event.is_early_event]
    detected_events = [event for event in early_events if event.detected]
    false_alerts = [event for event in episodes if event.false_alert]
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
        if complete_days
        else None
    )
    recall = (
        Decimal(detected_count) / Decimal(eligible_count)
        if eligible_count
        else None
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

    detected_eq = [event.entry_low_quality for event in detected_events]
    complete_eq = (
        [value for value in detected_eq if value is not None]
        if all(value is not None for value in detected_eq)
        else []
    )
    leads = [event.warning_lead_seconds for event in detected_events]
    complete_leads = (
        [value for value in leads if value is not None]
        if all(value is not None for value in leads)
        else []
    )
    cost_complete_count = sum(event.cost_complete for event in detected_events)
    complete_returns = (
        [event.after_cost_net_return for event in detected_events]
        if detected_events and cost_complete_count == len(detected_events)
        else []
    )
    status: Literal["EVALUABLE", "NOT_EVALUABLE"] = (
        "NOT_EVALUABLE" if reasons else "EVALUABLE"
    )
    meets_budget = (
        upper_bound <= FALSE_ALERT_BUDGET
        if upper_bound is not None
        else None
    )
    return ThresholdMetrics(
        threshold=threshold,
        status=status,
        not_evaluable_reasons=tuple(reasons),
        eligible_early_event_count=eligible_count,
        detected_event_count=detected_count,
        missed_event_count=eligible_count - detected_count,
        event_recall=recall,
        event_recall_ci_95=recall_ci,
        false_alert_episode_count=len(false_alerts),
        false_alert_episodes_per_complete_utc_day=point_false_rate,
        false_alert_rate_upper_95=upper_bound,
        false_alert_budget=FALSE_ALERT_BUDGET,
        meets_false_alert_budget=meets_budget,
        complete_eligible_utc_day_count=len(complete_days),
        complete_calendar_week_cluster_count=len(complete_weeks),
        early_event_week_cluster_count=event_weeks,
        late_target_only_false_alerts=false_by_class["late_target_only"],
        stop_first_false_alerts=false_by_class["stop_first"],
        no_event_false_alerts=false_by_class["no_event"],
        median_entry_low_quality=(
            Decimal(str(median(complete_eq))) if complete_eq else None
        ),
        median_warning_lead_seconds=(
            Decimal(str(median(complete_leads))) if complete_leads else None
        ),
        median_cost_complete_after_cost_return=(
            Decimal(str(median(complete_returns))) if complete_returns else None
        ),
        cost_complete_detection_count=cost_complete_count,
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


def select_early_warning_threshold(
    calibration_fit_rows: Sequence[EarlyWarningScoreRow],
    validation_audit_rows: Sequence[EarlyWarningScoreRow],
    complete_calibration_days: Sequence[date],
    *,
    candidate_thresholds: Sequence[Decimal] = DEFAULT_EARLY_THRESHOLD_GRID,
    temporal_test_rows: Sequence[EarlyWarningScoreRow] = (),
    unseen_instrument_test_rows: Sequence[EarlyWarningScoreRow] = (),
) -> EarlyWarningThresholdSelection:
    """Choose a cutoff on calibration_fit only; other partitions are leakage guards."""
    horizon, tau_id, tau = _validate_rows(calibration_fit_rows, "calibration_fit")
    audit_variant = _validate_rows(
        validation_audit_rows, "validation_audit", allow_empty=True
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
    thresholds = _validate_threshold_grid(candidate_thresholds)
    days = _validate_complete_days(complete_calibration_days)
    calibration_day_set = set(days)
    protected_rows = (
        *validation_audit_rows,
        *temporal_test_rows,
        *unseen_instrument_test_rows,
    )
    if any(
        row.feature_as_of.date() in calibration_day_set
        for row in protected_rows
    ):
        raise ValueError("A complete UTC day cannot be shared across data partitions.")
    audit_day_set = {
        row.feature_as_of.date() for row in validation_audit_rows
    }
    test_day_set = {
        row.feature_as_of.date()
        for row in (*temporal_test_rows, *unseen_instrument_test_rows)
    }
    if audit_day_set & test_day_set:
        raise ValueError("A UTC day cannot cross validation and test partitions.")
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
        label = (
            _ONE
            if row.target_touch_at is not None
            and timedelta(0) <= row.target_touch_at - row.outcome_start_at <= row.tau
            else _ZERO
        )
        if label == _ONE and row.forecast_available_at >= row.target_touch_at:
            continue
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
    temporal_test_rows: Sequence[EarlyWarningScoreRow] = (),
    unseen_instrument_test_rows: Sequence[EarlyWarningScoreRow] = (),
) -> EarlyWarningThresholdAudit:
    """Audit one frozen cutoff on validation_audit; this function cannot retune."""
    if selection.status != "SELECTED" or selection.selected_threshold is None:
        raise ValueError("Only a selected calibration_fit cutoff can be audited.")
    variant = _validate_rows(
        validation_audit_rows, "validation_audit", allow_empty=True
    )
    expected_variant = (selection.horizon, selection.tau_id, selection.tau)
    if variant[0] and variant != expected_variant:
        raise ValueError("Validation audit rows do not match the frozen H/tau variant.")
    temporal_variant = _validate_rows(
        temporal_test_rows, "temporal_test", allow_empty=True
    )
    unseen_variant = _validate_rows(
        unseen_instrument_test_rows, "unseen_instrument_test", allow_empty=True
    )
    for test_variant in (temporal_variant, unseen_variant):
        if test_variant[0] and test_variant != expected_variant:
            raise ValueError("Audit and test inputs must retain the exact same (H, tau_id).")
    test_ids = {
        row.q_episode_id for row in (*temporal_test_rows, *unseen_instrument_test_rows)
    }
    excluded = set(selection.excluded_q_episode_ids)
    excluded.update(
        row.q_episode_id for row in validation_audit_rows if row.q_episode_id in test_ids
    )
    audit_rows = tuple(row for row in validation_audit_rows if row.q_episode_id not in excluded)
    days = _validate_complete_days(complete_validation_days)
    calibration_days = set(selection.complete_calibration_days)
    validation_days = set(days)
    if validation_days & calibration_days:
        raise ValueError("Calibration-fit and validation-audit UTC days must be disjoint.")
    test_rows = (*temporal_test_rows, *unseen_instrument_test_rows)
    if any(
        row.feature_as_of.date() in validation_days
        or row.feature_as_of.date() in calibration_days
        for row in test_rows
    ):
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
