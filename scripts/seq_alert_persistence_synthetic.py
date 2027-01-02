#!/usr/bin/env python3
"""Deterministic synthetic falsification of two frozen Q_t alert policies.

This utility consumes only constructed synthetic completed-bar streams. It
never reads market data or imports production forecast/decision code.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_CEILING, Decimal
from enum import StrEnum
from random import Random
from typing import Any

SEED = 45420270102
SYNTHETIC_CROSSING_THRESHOLD = Decimal("0.80")
FALSE_EPISODE_BUDGET = Decimal("0.1")
BAR_INTERVAL = timedelta(minutes=5)
POLICY_SINGLE = "single_bar_first_crossing"
POLICY_PERSISTENCE = "two_of_three_persistence"


@dataclass(frozen=True, slots=True)
class CellKey:
    horizon: str
    tau_id: str

    def label(self) -> str:
        return f"{self.horizon}/{self.tau_id}"


# Frozen order and membership from docs/contracts/qt_alert_family_policy.md.
H_TAU_CELLS: tuple[CellKey, ...] = (
    CellKey("15m", "primary_min_h3_15m"),
    CellKey("30m", "primary_min_h3_15m"),
    CellKey("30m", "fixed_5m"),
    CellKey("30m", "fixed_15m"),
    CellKey("1h", "primary_min_h3_15m"),
    CellKey("1h", "horizon_third"),
    CellKey("1h", "fixed_5m"),
    CellKey("1h", "fixed_30m"),
    CellKey("4h", "primary_min_h3_15m"),
    CellKey("4h", "horizon_third"),
    CellKey("4h", "fixed_5m"),
    CellKey("4h", "fixed_30m"),
    CellKey("8h", "primary_min_h3_15m"),
    CellKey("8h", "horizon_third"),
    CellKey("8h", "fixed_5m"),
    CellKey("8h", "fixed_30m"),
    CellKey("12h", "primary_min_h3_15m"),
    CellKey("12h", "horizon_third"),
    CellKey("12h", "fixed_5m"),
    CellKey("12h", "fixed_30m"),
    CellKey("18h", "primary_min_h3_15m"),
    CellKey("18h", "horizon_third"),
    CellKey("18h", "fixed_5m"),
    CellKey("18h", "fixed_30m"),
    CellKey("24h", "primary_min_h3_15m"),
    CellKey("24h", "horizon_third"),
    CellKey("24h", "fixed_5m"),
    CellKey("24h", "fixed_30m"),
)
_CELL_PRIORITY = {cell: index for index, cell in enumerate(H_TAU_CELLS)}


class BarStatus(StrEnum):
    ELIGIBLE = "ELIGIBLE"
    MISSING = "MISSING"
    STALE = "STALE"
    GAP_INVALID = "GAP_INVALID"
    INCOMPLETE = "INCOMPLETE"
    POST_CENSOR = "POST_CENSOR"


class EpisodeOutcome(StrEnum):
    EARLY_EVENT = "EARLY_EVENT"
    NO_EVENT = "NO_EVENT"
    CENSORED = "CENSORED"


class ScanStatus(StrEnum):
    WARNING = "WARNING"
    NO_WARNING = "NO_WARNING"
    NOT_EVALUABLE = "NOT_EVALUABLE"


@dataclass(frozen=True, slots=True)
class CellBar:
    bar_index: int
    completed_at: datetime
    status: BarStatus
    score: Decimal | None = None
    forecast_available_at: datetime | None = None

    def __post_init__(self) -> None:
        _require_utc(self.completed_at, "completed_at")
        if self.bar_index < 0:
            raise ValueError("bar_index_must_be_nonnegative")
        if self.status is BarStatus.ELIGIBLE:
            if not isinstance(self.score, Decimal) or not self.score.is_finite():
                raise ValueError("eligible_bar_requires_finite_decimal_score")
            if not Decimal("0") <= self.score <= Decimal("1"):
                raise ValueError("eligible_bar_score_outside_probability_range")
            if self.forecast_available_at is None:
                raise ValueError("eligible_bar_requires_forecast_availability")
            _require_utc(self.forecast_available_at, "forecast_available_at")
            if self.forecast_available_at < self.completed_at:
                raise ValueError("forecast_cannot_be_available_before_bar_completion")
        elif self.score is not None or self.forecast_available_at is not None:
            raise ValueError("unavailable_bar_must_not_carry_score_or_availability")


@dataclass(frozen=True, slots=True)
class CellTrace:
    cell: CellKey
    bars: tuple[CellBar, ...]

    def __post_init__(self) -> None:
        for expected_index, bar in enumerate(self.bars):
            if bar.bar_index != expected_index:
                raise ValueError("bar_indexes_must_be_complete_and_zero_based")
            if expected_index:
                previous = self.bars[expected_index - 1]
                if bar.completed_at - previous.completed_at != BAR_INTERVAL:
                    raise ValueError("completed_bars_must_follow_five_minute_grid")


@dataclass(frozen=True, slots=True)
class EpisodeTrace:
    q_episode_id: str
    symbol_id: str
    scan_day: date
    outcome: EpisodeOutcome
    cells: tuple[CellTrace, ...]
    target_touch_lower_bound_at: datetime | None = None

    def __post_init__(self) -> None:
        if not self.q_episode_id.strip() or not self.symbol_id.strip():
            raise ValueError("physical_episode_and_symbol_identity_required")
        if self.outcome is EpisodeOutcome.EARLY_EVENT:
            if self.target_touch_lower_bound_at is None:
                raise ValueError("early_event_requires_target_touch_lower_bound")
            _require_utc(
                self.target_touch_lower_bound_at,
                "target_touch_lower_bound_at",
            )
        elif self.target_touch_lower_bound_at is not None:
            raise ValueError("non_early_outcome_cannot_supply_target_lower_bound")
        keys = [trace.cell for trace in self.cells]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate_h_tau_cell_trace")


@dataclass(frozen=True, slots=True)
class SyntheticScenario:
    scenario_id: str
    complete_eligible_utc_days: tuple[date, ...]
    episodes: tuple[EpisodeTrace, ...]

    def __post_init__(self) -> None:
        if not self.scenario_id.strip():
            raise ValueError("scenario_id_required")
        if not self.complete_eligible_utc_days:
            raise ValueError("complete_day_manifest_required")
        if (
            tuple(sorted(set(self.complete_eligible_utc_days)))
            != self.complete_eligible_utc_days
        ):
            raise ValueError("complete_day_manifest_must_be_unique_and_sorted")
        complete_days = set(self.complete_eligible_utc_days)
        episode_ids: set[str] = set()
        for episode in self.episodes:
            if episode.q_episode_id in episode_ids:
                raise ValueError("q_episode_id_must_be_unique_per_physical_episode")
            episode_ids.add(episode.q_episode_id)
            if episode.scan_day not in complete_days:
                raise ValueError("episode_scan_day_missing_from_complete_day_manifest")


@dataclass(frozen=True, slots=True)
class Alert:
    q_episode_id: str
    cell: CellKey
    bar_index: int
    completed_at: datetime
    available_at: datetime
    score: Decimal


@dataclass(frozen=True, slots=True)
class CellScan:
    status: ScanStatus
    alert: Alert | None
    eligible_bar_count: int
    unavailable_bar_count: int
    availability_order_invalid: bool = False


@dataclass(frozen=True, slots=True)
class EpisodeScan:
    q_episode_id: str
    status: ScanStatus
    alert: Alert | None
    cell_scans: tuple[tuple[CellKey, CellScan], ...]
    observed_cell_alert_count: int
    duplicate_cell_alerts_suppressed: int


def _require_utc(value: datetime, field_name: str) -> None:
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError(f"{field_name}_must_be_timezone_aware_utc")


def _scan_cell(
    q_episode_id: str,
    trace: CellTrace | None,
    *,
    threshold: Decimal,
    policy: str,
) -> CellScan:
    if trace is None or not trace.bars:
        return CellScan(ScanStatus.NOT_EVALUABLE, None, 0, 0)

    eligible_window: list[CellBar] = []
    eligible_count = 0
    unavailable_count = 0
    unavailable_before_candidate = False
    previous_availability: datetime | None = None

    for bar in trace.bars:
        if bar.status is not BarStatus.ELIGIBLE:
            unavailable_count += 1
            unavailable_before_candidate = True
            eligible_window.clear()
            continue

        eligible_count += 1
        score = bar.score
        available_at = bar.forecast_available_at
        if score is None or available_at is None:
            raise ValueError("eligible_bar_validation_invariant_failed")
        if (
            previous_availability is not None
            and available_at < previous_availability
        ):
            return CellScan(
                ScanStatus.NOT_EVALUABLE,
                None,
                eligible_count,
                unavailable_count,
                availability_order_invalid=True,
            )
        previous_availability = available_at

        eligible_window.append(bar)
        if len(eligible_window) > 3:
            eligible_window.pop(0)

        if policy == POLICY_SINGLE:
            triggered = score >= threshold
        elif policy == POLICY_PERSISTENCE:
            triggered = len(eligible_window) == 3 and sum(
                item.score is not None and item.score >= threshold
                for item in eligible_window
            ) >= 2
        else:
            raise ValueError(f"unknown_policy:{policy}")

        if triggered:
            alert = Alert(
                q_episode_id=q_episode_id,
                cell=trace.cell,
                bar_index=bar.bar_index,
                completed_at=bar.completed_at,
                available_at=available_at,
                score=score,
            )
            status = (
                ScanStatus.NOT_EVALUABLE
                if unavailable_before_candidate
                else ScanStatus.WARNING
            )
            return CellScan(status, alert, eligible_count, unavailable_count)

    if policy == POLICY_PERSISTENCE:
        support_complete = len(eligible_window) == 3
    else:
        support_complete = eligible_count >= 1
    if unavailable_count or not support_complete:
        return CellScan(
            ScanStatus.NOT_EVALUABLE,
            None,
            eligible_count,
            unavailable_count,
        )
    return CellScan(
        ScanStatus.NO_WARNING,
        None,
        eligible_count,
        unavailable_count,
    )


def _family_alert(alerts: Sequence[Alert]) -> Alert | None:
    if not alerts:
        return None
    return min(
        alerts,
        key=lambda alert: (
            alert.available_at,
            -alert.score,
            _CELL_PRIORITY[alert.cell],
            alert.completed_at,
            alert.q_episode_id,
        ),
    )


def scan_episode(
    q_episode_id: str,
    cell_traces: Sequence[CellTrace],
    *,
    threshold: Decimal,
    policy: str,
) -> EpisodeScan:
    """Scan only score/time evidence; outcome and target times are not inputs."""
    if (
        not isinstance(threshold, Decimal)
        or not threshold.is_finite()
        or not Decimal("0") < threshold <= Decimal("1")
    ):
        raise ValueError("threshold_must_be_a_finite_probability_in_(0,1]")
    if policy not in (POLICY_SINGLE, POLICY_PERSISTENCE):
        raise ValueError(f"unknown_policy:{policy}")
    traces = {trace.cell: trace for trace in cell_traces}
    if len(traces) != len(cell_traces):
        raise ValueError("duplicate_h_tau_cell_trace")
    if any(cell not in _CELL_PRIORITY for cell in traces):
        raise ValueError("cell_trace_outside_frozen_family")
    results: list[tuple[CellKey, CellScan]] = []
    for cell in H_TAU_CELLS:
        result = _scan_cell(
            q_episode_id,
            traces.get(cell),
            threshold=threshold,
            policy=policy,
        )
        results.append((cell, result))

    observed = [
        result.alert for _, result in results if result.alert is not None
    ]
    family_alert = _family_alert(observed)
    has_unknown_cell = any(
        result.status is ScanStatus.NOT_EVALUABLE for _, result in results
    )
    if has_unknown_cell:
        family_status = ScanStatus.NOT_EVALUABLE
    elif family_alert is not None:
        family_status = ScanStatus.WARNING
    else:
        family_status = ScanStatus.NO_WARNING
    return EpisodeScan(
        q_episode_id=q_episode_id,
        status=family_status,
        alert=family_alert,
        cell_scans=tuple(results),
        observed_cell_alert_count=len(observed),
        duplicate_cell_alerts_suppressed=max(0, len(observed) - 1),
    )


def _nearest_rank(values: Sequence[int], percentile: Decimal) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = int(
        (Decimal(len(ordered)) * percentile).to_integral_value(
            rounding=ROUND_CEILING
        )
    )
    return ordered[max(0, rank - 1)]


def _decimal_rate(numerator: int, denominator: int) -> str | None:
    if denominator <= 0:
        return None
    rate = Decimal(numerator) / Decimal(denominator)
    return format(rate.quantize(Decimal("0.000001")), "f")


def _minutes_between(later: datetime, earlier: datetime) -> Decimal:
    seconds = Decimal(str((later - earlier).total_seconds()))
    return seconds / Decimal("60")


def _nearest_rank_decimal(
    values: Sequence[Decimal], percentile: Decimal
) -> str | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = int(
        (Decimal(len(ordered)) * percentile).to_integral_value(
            rounding=ROUND_CEILING
        )
    )
    return format(ordered[max(0, rank - 1)].quantize(Decimal("0.001")), "f")


def _cell_diagnostics(scans: Sequence[EpisodeScan]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for cell in H_TAU_CELLS:
        matching = [
            result
            for scan in scans
            for key, result in scan.cell_scans
            if key == cell
        ]
        rows.append(
            {
                "cell": cell.label(),
                "eligible_completed_bar_observation_count": sum(
                    item.eligible_bar_count for item in matching
                ),
                "unavailable_bar_observation_count": sum(
                    item.unavailable_bar_count for item in matching
                ),
                "out_of_order_forecast_availability_count": sum(
                    item.availability_order_invalid for item in matching
                ),
                "warning": sum(item.status is ScanStatus.WARNING for item in matching),
                "no_warning": sum(
                    item.status is ScanStatus.NO_WARNING for item in matching
                ),
                "not_evaluable": sum(
                    item.status is ScanStatus.NOT_EVALUABLE for item in matching
                ),
                "observed_alerts_in_not_evaluable": sum(
                    item.alert is not None
                    and item.status is ScanStatus.NOT_EVALUABLE
                    for item in matching
                ),
            }
        )
    return rows


def _policy_summary(
    scenario: SyntheticScenario,
    scans: Sequence[EpisodeScan],
) -> dict[str, Any]:
    by_id = {scan.q_episode_id: scan for scan in scans}
    censored = 0
    not_evaluable = 0
    not_evaluable_early_events = 0
    not_evaluable_no_event_episodes = 0
    observed_alerts_in_not_evaluable = 0
    early_events = 0
    evaluated_early_events = 0
    early_warnings = 0
    missed_early_events = 0
    correct_but_late = 0
    no_event_episodes = 0
    evaluated_no_event_episodes = 0
    false_episodes: set[str] = set()
    false_counts_by_day = {
        day: 0 for day in scenario.complete_eligible_utc_days
    }
    lead_minutes: list[Decimal] = []
    observed_family_alerts = 0
    duplicate_alerts_suppressed = 0

    for episode in scenario.episodes:
        scan = by_id[episode.q_episode_id]
        observed_family_alerts += scan.alert is not None
        duplicate_alerts_suppressed += scan.duplicate_cell_alerts_suppressed

        if episode.outcome is EpisodeOutcome.CENSORED:
            censored += 1
            continue
        if episode.outcome is EpisodeOutcome.EARLY_EVENT:
            early_events += 1
        else:
            no_event_episodes += 1

        if scan.status is ScanStatus.NOT_EVALUABLE:
            not_evaluable += 1
            observed_alerts_in_not_evaluable += scan.alert is not None
            if episode.outcome is EpisodeOutcome.EARLY_EVENT:
                not_evaluable_early_events += 1
            else:
                not_evaluable_no_event_episodes += 1
            continue

        if episode.outcome is EpisodeOutcome.EARLY_EVENT:
            evaluated_early_events += 1
            if scan.alert is None:
                missed_early_events += 1
            elif (
                episode.target_touch_lower_bound_at is not None
                and scan.alert.available_at < episode.target_touch_lower_bound_at
            ):
                early_warnings += 1
                lead_minutes.append(
                    _minutes_between(
                        episode.target_touch_lower_bound_at,
                        scan.alert.available_at,
                    )
                )
            else:
                correct_but_late += 1
                missed_early_events += 1
        else:
            evaluated_no_event_episodes += 1
            if scan.alert is not None:
                false_episodes.add(episode.q_episode_id)
                false_counts_by_day[episode.scan_day] += 1

    evaluated_episodes = evaluated_early_events + evaluated_no_event_episodes
    complete_days = len(scenario.complete_eligible_utc_days)
    recall_evaluable = early_events > 0 and not_evaluable_early_events == 0
    recall = (
        format(
            (Decimal(early_warnings) / Decimal(early_events)).quantize(
                Decimal("0.000001")
            ),
            "f",
        )
        if recall_evaluable
        else None
    )
    return {
        "complete_eligible_utc_day_denominator": complete_days,
        "physical_episode_input_count": len(scenario.episodes),
        "evaluated_episode_count": evaluated_episodes,
        "not_evaluable_episode_count": not_evaluable,
        "not_evaluable_early_event_episode_count": not_evaluable_early_events,
        "not_evaluable_no_event_episode_count": not_evaluable_no_event_episodes,
        "censored_episode_count": censored,
        "early_event_episode_count_total": early_events,
        "evaluated_early_event_episode_count": evaluated_early_events,
        "early_warning_episode_count": early_warnings,
        "event_recall_denominator": early_events,
        "event_recall_status": "EVALUABLE" if recall_evaluable else "NOT_EVALUABLE",
        "event_recall": recall,
        "missed_early_event_episode_count": missed_early_events,
        "correct_but_late_episode_count": correct_but_late,
        "no_event_episode_count_total": no_event_episodes,
        "evaluated_no_event_episode_count": evaluated_no_event_episodes,
        "false_unique_physical_episode_count": len(false_episodes),
        "false_unique_physical_episodes_per_complete_day": (
            _decimal_rate(len(false_episodes), complete_days)
            if not_evaluable_no_event_episodes == 0
            else None
        ),
        "false_unique_physical_episodes_by_utc_day": [
            {
                "utc_day": day.isoformat(),
                "false_unique_physical_episode_count": false_counts_by_day[day],
            }
            for day in scenario.complete_eligible_utc_days
        ],
        "false_alert_point_rate_support_status": (
            "EVALUABLE" if not_evaluable_no_event_episodes == 0 else "NOT_EVALUABLE"
        ),
        "false_alert_budget_per_complete_day": format(FALSE_EPISODE_BUDGET, "f"),
        "budget_disposition": "NOT_EVALUABLE_SYNTHETIC_ONLY",
        "observed_family_alert_episode_count_including_censored_or_unknown": (
            observed_family_alerts
        ),
        "observed_alerts_in_not_evaluable_episode_count": (
            observed_alerts_in_not_evaluable
        ),
        "duplicate_cell_alerts_suppressed": duplicate_alerts_suppressed,
        "conservative_lead_minutes_p50": _nearest_rank_decimal(
            lead_minutes, Decimal("0.50")
        ),
        "conservative_lead_minutes_p75": _nearest_rank_decimal(
            lead_minutes, Decimal("0.75")
        ),
        "conservative_lead_minutes_p90": _nearest_rank_decimal(
            lead_minutes, Decimal("0.90")
        ),
    }


def _paired_comparison(
    single_scans: Sequence[EpisodeScan],
    persistence_scans: Sequence[EpisodeScan],
    scenario: SyntheticScenario,
) -> dict[str, Any]:
    single_by_id = {scan.q_episode_id: scan for scan in single_scans}
    persist_by_id = {scan.q_episode_id: scan for scan in persistence_scans}
    delay_bars: list[int] = []
    delay_minutes: list[Decimal] = []
    missed_one_bar = 0
    both_alerts = 0
    for episode in scenario.episodes:
        if episode.outcome is EpisodeOutcome.CENSORED:
            continue
        single = single_by_id[episode.q_episode_id]
        persistence = persist_by_id[episode.q_episode_id]
        if (
            single.status is ScanStatus.NOT_EVALUABLE
            or persistence.status is ScanStatus.NOT_EVALUABLE
        ):
            continue
        if single.alert is not None and persistence.alert is not None:
            both_alerts += 1
            delay_bars.append(persistence.alert.bar_index - single.alert.bar_index)
            delay_minutes.append(
                _minutes_between(
                    persistence.alert.available_at,
                    single.alert.available_at,
                )
            )
        if episode.outcome is EpisodeOutcome.EARLY_EVENT:
            primary = next(
                (
                    trace
                    for trace in episode.cells
                    if trace.cell == H_TAU_CELLS[0]
                ),
                None,
            )
            qualifying_bars = (
                sum(
                    bar.status is BarStatus.ELIGIBLE
                    and bar.score is not None
                    and bar.score >= SYNTHETIC_CROSSING_THRESHOLD
                    for bar in primary.bars
                )
                if primary is not None
                else 0
            )
            lower = episode.target_touch_lower_bound_at
            if (
                qualifying_bars == 1
                and lower is not None
                and single.alert is not None
                and single.alert.available_at < lower
                and (
                    persistence.alert is None
                    or persistence.alert.available_at >= lower
                )
            ):
                missed_one_bar += 1
    return {
        "episodes_with_both_policy_alerts": both_alerts,
        "persistence_minus_reference_delay_bars_p50": _nearest_rank(
            delay_bars, Decimal("0.50")
        ),
        "persistence_minus_reference_delay_bars_p90": _nearest_rank(
            delay_bars, Decimal("0.90")
        ),
        "persistence_minus_reference_delay_minutes_p50": _nearest_rank_decimal(
            delay_minutes, Decimal("0.50")
        ),
        "persistence_minus_reference_delay_minutes_p90": _nearest_rank_decimal(
            delay_minutes, Decimal("0.90")
        ),
        "missed_genuine_one_bar_early_events": missed_one_bar,
        "delay_denominator": len(delay_bars),
    }


def _start_of_day(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


def _make_episode(
    q_episode_id: str,
    symbol_id: str,
    day: date,
    outcome: EpisodeOutcome,
    scores: Sequence[Decimal | None],
    *,
    target_offset_minutes: int | None = None,
    availability_delays_seconds: Sequence[int] | None = None,
    status_by_index: dict[int, BarStatus] | None = None,
) -> EpisodeTrace:
    start = _start_of_day(day)
    delays = availability_delays_seconds or tuple(2 for _ in scores)
    if len(delays) != len(scores):
        raise ValueError("availability_delay_count_must_match_score_count")
    statuses = status_by_index or {}
    cells: list[CellTrace] = []
    for cell in H_TAU_CELLS:
        bars: list[CellBar] = []
        for index, score in enumerate(scores):
            completed = start + BAR_INTERVAL * (index + 1)
            status = statuses.get(
                index,
                BarStatus.MISSING if score is None else BarStatus.ELIGIBLE,
            )
            if status is BarStatus.ELIGIBLE:
                if score is None:
                    raise ValueError("eligible_synthetic_bar_requires_score")
                available = completed + timedelta(seconds=delays[index])
                bars.append(
                    CellBar(index, completed, status, score, available)
                )
            else:
                bars.append(CellBar(index, completed, status))
        cells.append(CellTrace(cell, tuple(bars)))
    target_lower = (
        start + timedelta(minutes=target_offset_minutes)
        if target_offset_minutes is not None
        else None
    )
    return EpisodeTrace(
        q_episode_id=q_episode_id,
        symbol_id=symbol_id,
        scan_day=day,
        outcome=outcome,
        cells=tuple(cells),
        target_touch_lower_bound_at=target_lower,
    )


def _complete_days() -> tuple[date, ...]:
    first = date(2026, 1, 1)
    return tuple(first + timedelta(days=index) for index in range(21))


def _build_first_four_scenarios(
    days: tuple[date, ...],
) -> tuple[SyntheticScenario, ...]:
    return (
        SyntheticScenario(
            "isolated_spikes_separated",
            days,
            (_make_episode(
                "isolated-false-001",
                "SYN-001",
                days[0],
                EpisodeOutcome.NO_EVENT,
                tuple(map(Decimal, ("0.95", "0.10", "0.10", "0.94", "0.10", "0.10"))),
            ),),
        ),
        SyntheticScenario(
            "alternating_h_l_h",
            days,
            (_make_episode(
                "alternating-false-001",
                "SYN-002",
                days[1],
                EpisodeOutcome.NO_EVENT,
                tuple(map(Decimal, ("0.85", "0.10", "0.85"))),
            ),),
        ),
        SyntheticScenario(
            "persistent_early_evidence",
            days,
            (_make_episode(
                "persistent-early-001",
                "SYN-003",
                days[2],
                EpisodeOutcome.EARLY_EVENT,
                tuple(map(Decimal, ("0.20", "0.82", "0.84", "0.86", "0.10"))),
                target_offset_minutes=45,
            ),),
        ),
        SyntheticScenario(
            "genuine_one_bar_surge",
            days,
            (_make_episode(
                "one-bar-early-001",
                "SYN-004",
                days[3],
                EpisodeOutcome.EARLY_EVENT,
                tuple(map(Decimal, ("0.94", "0.12", "0.10"))),
                target_offset_minutes=35,
            ),),
        ),
    )


def _build_delayed_scenario(days: tuple[date, ...]) -> SyntheticScenario:
    episode = _make_episode(
        "delayed-early-001",
        "SYN-005",
        days[4],
        EpisodeOutcome.EARLY_EVENT,
        tuple(map(Decimal, ("0.91", "0.90", "0.10", "0.10"))),
        target_offset_minutes=8,
        availability_delays_seconds=(180, 181, 182, 183),
    )
    return SyntheticScenario("delayed_forecast_availability", days, (episode,))


def _build_support_scenario(
    scenario_id: str,
    q_episode_id: str,
    symbol_id: str,
    day: date,
    status: BarStatus,
) -> SyntheticScenario:
    episode = _make_episode(
        q_episode_id,
        symbol_id,
        day,
        EpisodeOutcome.NO_EVENT,
        (Decimal("0.10"), Decimal("0.10"), Decimal("0.10"), Decimal("0.10")),
        status_by_index={1: status},
    )
    return SyntheticScenario(scenario_id, _complete_days(), (episode,))


def _build_censored_scenario(days: tuple[date, ...]) -> SyntheticScenario:
    episode = _make_episode(
        "tau-boundary-censored-001",
        "SYN-010",
        days[9],
        EpisodeOutcome.CENSORED,
        tuple(map(Decimal, ("0.10", "0.10", "0.95", "0.96"))),
        status_by_index={
            2: BarStatus.POST_CENSOR,
            3: BarStatus.POST_CENSOR,
        },
    )
    return SyntheticScenario("tau_boundary_censored", days, (episode,))


def _build_rearm_scenario(days: tuple[date, ...]) -> SyntheticScenario:
    episodes = (
        _make_episode(
            "rearm-episode-a",
            "SYN-011",
            days[10],
            EpisodeOutcome.NO_EVENT,
            tuple(map(Decimal, ("0.90", "0.88", "0.10", "0.10"))),
        ),
        _make_episode(
            "rearm-episode-b",
            "SYN-011",
            days[11],
            EpisodeOutcome.NO_EVENT,
            tuple(map(Decimal, ("0.91", "0.87", "0.10", "0.10"))),
        ),
    )
    return SyntheticScenario("valid_new_episode_rearm", days, episodes)


def _override_cell_scores(
    episode: EpisodeTrace,
    score_overrides: dict[CellKey, tuple[Decimal, ...]],
) -> EpisodeTrace:
    changed_cells: list[CellTrace] = []
    for trace in episode.cells:
        values = score_overrides.get(trace.cell)
        if values is None:
            changed_cells.append(trace)
            continue
        if len(values) != len(trace.bars):
            raise ValueError("cell_score_override_length_mismatch")
        bars = tuple(
            replace(bar, score=value)
            if bar.status is BarStatus.ELIGIBLE
            else bar
            for bar, value in zip(trace.bars, values, strict=True)
        )
        changed_cells.append(replace(trace, bars=bars))
    return replace(episode, cells=tuple(changed_cells))


def _build_sparse_dense_cell_scenario(
    days: tuple[date, ...],
) -> SyntheticScenario:
    low = tuple(map(Decimal, ("0.10", "0.10", "0.10", "0.10", "0.10")))
    high = tuple(map(Decimal, ("0.10", "0.86", "0.84", "0.10", "0.10")))
    sparse_base = _make_episode(
        "sparse-one-cell-episode",
        "SYN-012",
        days[12],
        EpisodeOutcome.EARLY_EVENT,
        low,
        target_offset_minutes=50,
    )
    sparse = _override_cell_scores(
        sparse_base,
        {H_TAU_CELLS[0]: high},
    )
    dense_base = _make_episode(
        "dense-28-cell-episode",
        "SYN-013",
        days[12],
        EpisodeOutcome.EARLY_EVENT,
        low,
        target_offset_minutes=50,
    )
    dense = _override_cell_scores(
        dense_base,
        {cell: high for cell in H_TAU_CELLS},
    )
    return SyntheticScenario("sparse_vs_dense_cell_crossing", days, (sparse, dense))


def _build_dense_common_shock(
    days: tuple[date, ...], rng: Random
) -> SyntheticScenario:
    symbols = [f"SYN-{number:03d}" for number in range(200, 228)]
    rng.shuffle(symbols)
    episodes = tuple(
        _make_episode(
            f"dense-common-shock-{index:02d}",
            symbol,
            days[13],
            EpisodeOutcome.EARLY_EVENT,
            tuple(map(Decimal, ("0.15", "0.90", "0.88", "0.84", "0.10"))),
            target_offset_minutes=60,
        )
        for index, symbol in enumerate(symbols, start=1)
    )
    return SyntheticScenario("dense_common_shock_28_instruments", days, episodes)


def _build_weekly_clustered_no_event(
    days: tuple[date, ...], rng: Random
) -> SyntheticScenario:
    symbols = [f"SYN-{number:03d}" for number in range(300, 315)]
    rng.shuffle(symbols)
    episode_days = (*range(0, 5), *range(7, 12), *range(14, 19))
    episodes = tuple(
        _make_episode(
            f"clustered-no-event-{index + 1:02d}",
            symbol,
            days[day_index],
            EpisodeOutcome.NO_EVENT,
            tuple(map(Decimal, ("0.86", "0.10", "0.85"))),
        )
        for index, (symbol, day_index) in enumerate(zip(symbols, episode_days, strict=True))
    )
    return SyntheticScenario("weekly_clustered_no_event_days", days, episodes)


def build_synthetic_scenarios(seed: int = SEED) -> tuple[SyntheticScenario, ...]:
    """Return the fixed 14-scenario inventory over 21 synthetic complete days."""
    days = _complete_days()
    rng = Random(seed)
    return (
        *_build_first_four_scenarios(days),
        _build_delayed_scenario(days),
        _build_support_scenario(
            "missing_forecast_support", "missing-forecast-001", "SYN-006",
            days[5], BarStatus.MISSING,
        ),
        _build_support_scenario(
            "gap_invalid_support", "gap-invalid-001", "SYN-007",
            days[6], BarStatus.GAP_INVALID,
        ),
        _build_support_scenario(
            "stale_score_support", "stale-score-001", "SYN-008",
            days[7], BarStatus.STALE,
        ),
        _build_support_scenario(
            "incomplete_bar_support", "incomplete-bar-001", "SYN-009",
            days[8], BarStatus.INCOMPLETE,
        ),
        _build_censored_scenario(days),
        _build_rearm_scenario(days),
        _build_sparse_dense_cell_scenario(days),
        _build_dense_common_shock(days, rng),
        _build_weekly_clustered_no_event(days, rng),
    )


def run_scenario(scenario: SyntheticScenario) -> dict[str, Any]:
    single_scans = tuple(
        scan_episode(
            episode.q_episode_id,
            episode.cells,
            threshold=SYNTHETIC_CROSSING_THRESHOLD,
            policy=POLICY_SINGLE,
        )
        for episode in scenario.episodes
    )
    persistence_scans = tuple(
        scan_episode(
            episode.q_episode_id,
            episode.cells,
            threshold=SYNTHETIC_CROSSING_THRESHOLD,
            policy=POLICY_PERSISTENCE,
        )
        for episode in scenario.episodes
    )
    single_summary = _policy_summary(scenario, single_scans)
    single_summary["policy"] = POLICY_SINGLE
    persistence_summary = _policy_summary(scenario, persistence_scans)
    persistence_summary["policy"] = POLICY_PERSISTENCE
    persistence_summary["missed_genuine_one_bar_early_events"] = (
        _paired_comparison(single_scans, persistence_scans, scenario)[
            "missed_genuine_one_bar_early_events"
        ]
    )
    return {
        "scenario_id": scenario.scenario_id,
        "complete_eligible_utc_days": [
            day.isoformat() for day in scenario.complete_eligible_utc_days
        ],
        "input_physical_episode_count": len(scenario.episodes),
        "comparison": _paired_comparison(single_scans, persistence_scans, scenario),
        "policies": {
            POLICY_SINGLE: single_summary,
            POLICY_PERSISTENCE: persistence_summary,
        },
        "cell_diagnostics": {
            POLICY_SINGLE: _cell_diagnostics(single_scans),
            POLICY_PERSISTENCE: _cell_diagnostics(persistence_scans),
        },
    }


def render_report(seed: int = SEED) -> str:
    scenarios = build_synthetic_scenarios(seed)
    report = {
        "report_id": "seq_alert_persistence_synthetic_falsification_v1",
        "evidence_class": "SYNTHETIC_ONLY_NOT_MARKET_EVIDENCE",
        "seed": seed,
        "configuration": {
            "crossing_threshold": format(SYNTHETIC_CROSSING_THRESHOLD, "f"),
            "crossing_threshold_role": (
                "fixed synthetic fixture only; not a production or "
                "selected operating threshold"
            ),
            "false_episode_budget_per_complete_day": format(FALSE_EPISODE_BUDGET, "f"),
            "budget_interpretation": (
                "report point numerator and full denominator; "
                "statistical budget status remains NOT_EVALUABLE"
            ),
            "bar_interval_minutes": BAR_INTERVAL // timedelta(minutes=1),
            "two_of_three_window": 3,
            "policy_count": 2,
            "h_tau_cell_count": len(H_TAU_CELLS),
            "h_tau_cells": [cell.label() for cell in H_TAU_CELLS],
            "policy_selection": "NONE",
            "cusum_or_e_process": "EXCLUDED",
            "monte_carlo": "NONE",
            "confidence_intervals": "NOT_ESTIMATED",
            "uncertainty_status": "NOT_ESTIMATED_FIXED_FIXTURE_MATRIX",
        },
        "scenarios": [run_scenario(scenario) for scenario in scenarios],
    }
    return json.dumps(report, sort_keys=True, indent=2, separators=(",", ": ")) + "\n"


def main() -> None:
    print(render_report(), end="")


if __name__ == "__main__":
    main()
