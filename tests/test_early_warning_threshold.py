from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from crypto_trader.early_warning_threshold import (
    FALSE_ALERT_BUDGET,
    EarlyWarningScoreRow,
    EntryQualityEvidence,
    _poisson_upper_rate,
    _WeekCluster,
    audit_early_warning_threshold,
    select_early_warning_threshold,
)
from crypto_trader.surge_evaluation import FourStateSurgeProbabilities

TAU = timedelta(minutes=15)
PARTITION_MANIFEST_ID = "caller-attested-synthetic-partitions-v1"
SCAN_LEDGER_MANIFEST_ID = "caller-attested-synthetic-scan-ledger-v1"
CALIBRATION_ATTESTATION_ID = "caller-attested-synthetic-calibration-v1"
EARLY_TARGET = "early_target"
NO_EVENT = "no_event"


def complete_days(
    weeks: int = 10,
    start_day: date = date(2026, 1, 5),
) -> tuple[date, ...]:
    return tuple(start_day + timedelta(days=index) for index in range(weeks * 7))


AUDIT_DAYS = complete_days(start_day=date(2026, 3, 16))
TEST_DAYS = complete_days(start_day=date(2026, 5, 25))


def probabilities(
    early: str,
    *,
    late: str = "0.05",
    stop: str = "0.05",
) -> FourStateSurgeProbabilities:
    early_value = Decimal(early)
    late_value = Decimal(late)
    stop_value = Decimal(stop)
    no_event = Decimal("1") - early_value - late_value - stop_value
    return FourStateSurgeProbabilities(
        early_target=early_value,
        late_target=late_value,
        stop_first=stop_value,
        no_event=no_event,
    )


def _row(
    *,
    row_id: str,
    q_episode_id: str,
    partition: str,
    feature_as_of: datetime,
    outcome_state: str | None,
    target_touch_at: datetime | None,
    early_score: str,
    late_score: str = "0.05",
    stop_score: str = "0.05",
    available_offset_minutes: int = 1,
    entry_low_quality: Decimal | None = Decimal("0.20"),
    after_cost_net_return: Decimal | None = Decimal("0.01"),
    cost_complete: bool = True,
    naive_breakout_at: datetime | None = None,
    horizon: str = "15m",
    tau_id: str = "tau-5m",
    target_touch_lower_bound_at: datetime | None = None,
    target_touch_upper_bound_at: datetime | None = None,
) -> EarlyWarningScoreRow:
    outcome_start = feature_as_of + timedelta(milliseconds=1)
    tau_deadline = outcome_start + TAU
    has_forecast = early_score != "missing"
    forecast_available_at = (
        outcome_start + timedelta(minutes=available_offset_minutes)
        if has_forecast
        else None
    )
    score = (
        probabilities(early_score, late=late_score, stop=stop_score)
        if has_forecast
        else None
    )
    if target_touch_lower_bound_at is None and target_touch_upper_bound_at is None:
        if target_touch_at is None:
            target_lower = None
            target_upper = None
        elif outcome_state is None:
            # The censored fixture must straddle the tau deadline explicitly.
            target_lower = tau_deadline - timedelta(milliseconds=1)
            target_upper = tau_deadline + timedelta(milliseconds=1)
        else:
            # Exact synthetic target touches use a zero-width open-through interval.
            target_lower = target_touch_at
            target_upper = target_touch_at
    elif (
        target_touch_lower_bound_at is not None
        and target_touch_upper_bound_at is not None
    ):
        target_lower = target_touch_lower_bound_at
        target_upper = target_touch_upper_bound_at
    else:
        raise ValueError("Synthetic target-touch interval bounds must be paired.")
    fill_available_at = (
        forecast_available_at + timedelta(seconds=1)
        if forecast_available_at is not None
        else None
    )
    return EarlyWarningScoreRow(
        row_id=row_id,
        q_episode_id=q_episode_id,
        horizon=horizon,
        tau_id=tau_id,
        tau=TAU,
        partition=partition,  # type: ignore[arg-type]
        partition_manifest_id=PARTITION_MANIFEST_ID,
        calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
        feature_as_of=feature_as_of,
        feature_available_at=feature_as_of + timedelta(milliseconds=1),
        outcome_start_at=outcome_start,
        outcome_state=outcome_state,  # type: ignore[arg-type]
        target_touch_at=target_upper,
        target_touch_lower_bound_at=target_lower,
        target_touch_upper_bound_at=target_upper,
        outcome_exclusion_reason=(
            "target_touch_time_overlaps_tau_boundary"
            if outcome_state is None
            else None
        ),
        forecast_available_at=forecast_available_at,
        probabilities=score,
        entry_quality_evidence=(
            EntryQualityEvidence(
                q_episode_id=q_episode_id,
                horizon=horizon,
                tau_id=tau_id,
                source_row_id=row_id,
                replay_id=f"synthetic-paper-replay:{row_id}",
                entry_low_quality=entry_low_quality,
                entry_fill_available_at=fill_available_at,
                entry_unit_value=Decimal("100"),
                maximum_entry_unit_cost=Decimal("100"),
                entry_fill_complete=True,
                filled_quantity=Decimal("1"),
                rounded_quantity=Decimal("1"),
                entry_fee_complete=True,
                fee_rounding_provenance_id=f"synthetic-entry-fee-rounding:{row_id}",
            )
            if has_forecast and entry_low_quality is not None
            else None
        ),
        after_cost_net_return=after_cost_net_return,
        cost_complete=cost_complete,
        naive_breakout_at=naive_breakout_at,
    )


def make_partition_rows(
    partition: str,
    prefix: str,
    days: tuple[date, ...],
    *,
    early_count: int = 20,
    false_count: int = 10,
    early_scores: tuple[str, str] = ("0.90", "0.90"),
    false_score: str = "0.40",
    eq_values: tuple[Decimal, Decimal] = (
        Decimal("0.20"),
        Decimal("0.20"),
    ),
    net_returns: tuple[Decimal, Decimal] = (
        Decimal("0.01"),
        Decimal("0.01"),
    ),
    availability_offsets: tuple[int, int] = (1, 2),
    naive: bool = False,
    late_score: str = "0.05",
    stop_score: str = "0.05",
) -> tuple[EarlyWarningScoreRow, ...]:
    rows: list[EarlyWarningScoreRow] = []
    for event_index in range(early_count):
        day_index = (event_index // 2) * 7 + (event_index % 2)
        day = days[day_index]
        q_episode_id = f"{prefix}-early-{event_index:03d}"
        start = datetime.combine(day, time(10, 0), tzinfo=UTC)
        target_time = start + timedelta(minutes=8)
        for row_index in range(2):
            feature_time = start + timedelta(minutes=row_index)
            breakout_time = (
                feature_time + timedelta(minutes=2) if naive else None
            )
            rows.append(
                _row(
                    row_id=f"{q_episode_id}-row-{row_index}",
                    q_episode_id=q_episode_id,
                    partition=partition,
                    feature_as_of=feature_time,
                    outcome_state=EARLY_TARGET,
                    target_touch_at=target_time,
                    early_score=early_scores[row_index],
                    late_score=late_score,
                    stop_score=stop_score,
                    available_offset_minutes=availability_offsets[row_index],
                    entry_low_quality=eq_values[row_index],
                    after_cost_net_return=net_returns[row_index],
                    cost_complete=True,
                    naive_breakout_at=breakout_time,
                )
            )
    for event_index in range(false_count):
        day_index = event_index * 7 + 3
        day = days[day_index]
        q_episode_id = f"{prefix}-false-{event_index:03d}"
        start = datetime.combine(day, time(12, 0), tzinfo=UTC)
        for row_index in range(2):
            feature_time = start + timedelta(minutes=row_index)
            rows.append(
                _row(
                    row_id=f"{q_episode_id}-row-{row_index}",
                    q_episode_id=q_episode_id,
                    partition=partition,
                    feature_as_of=feature_time,
                    outcome_state=NO_EVENT,
                    target_touch_at=None,
                    early_score=false_score,
                    late_score=late_score,
                    stop_score=stop_score,
                    available_offset_minutes=availability_offsets[row_index],
                    entry_low_quality=None,
                    after_cost_net_return=None,
                    cost_complete=False,
                )
            )
    return tuple(rows)


def select(
    fit_rows: tuple[EarlyWarningScoreRow, ...],
    audit_rows: tuple[EarlyWarningScoreRow, ...],
    days: tuple[date, ...],
    thresholds: tuple[Decimal, ...] = (
        Decimal("0.30"),
        Decimal("0.50"),
        Decimal("0.80"),
    ),
    **kwargs: object,
):
    return select_early_warning_threshold(
        fit_rows,
        audit_rows,
        days,
        candidate_thresholds=thresholds,
        complete_validation_days=AUDIT_DAYS,
        complete_temporal_test_days=TEST_DAYS,
        complete_unseen_instrument_test_days=(),
        partition_manifest_id=PARTITION_MANIFEST_ID,
        scan_ledger_manifest_id=SCAN_LEDGER_MANIFEST_ID,
        calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
        **kwargs,  # type: ignore[arg-type]
    )


def test_early_probability_is_the_selected_score_not_any_surge_probability() -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit",
        "fit",
        days,
        early_scores=("0.20", "0.20"),
        late_score="0.70",
        false_count=0,
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(
        fit_rows,
        audit_rows,
        days,
        (Decimal("0.50"),),
    )
    assert result.status == "SELECTED"
    metrics = result.candidate_metrics[0]
    assert metrics.eligible_early_event_count == 20
    assert metrics.detected_event_count == 0
    assert metrics.event_recall == Decimal("0")
    assert metrics.legacy_full_horizon_0_70_detected_early_event_count == 20


def test_threshold_feasibility_uses_episode_budget_and_selects_highest_recall() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(fit_rows, audit_rows, days)
    assert result.status == "SELECTED"
    assert result.selected_threshold == Decimal("0.80")
    low, middle, high = result.candidate_metrics
    assert low.threshold == Decimal("0.30")
    assert low.false_alert_episode_count == 10
    assert low.meets_false_alert_budget is False
    assert middle.threshold == Decimal("0.50")
    assert middle.detected_event_count == 20
    assert middle.meets_false_alert_budget is True
    assert high.detected_event_count == 20
    assert high.false_alert_episode_count == 0
    assert high.false_alert_rate_upper_95 is not None
    assert high.false_alert_rate_upper_95 > Decimal("0")
    assert high.false_alert_budget == FALSE_ALERT_BUDGET


def test_adjacent_rows_count_as_one_physical_episode_and_first_available_warning(
) -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit", "fit", days, naive=True
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(
        fit_rows,
        audit_rows,
        days,
        (Decimal("0.50"),),
    )
    metrics = result.candidate_metrics[0]
    assert metrics.eligible_early_event_count == 20
    assert metrics.detected_event_count == 20
    assert metrics.naive_breakout_episode_count == 20
    assert metrics.false_alert_episode_count == 0
    assert metrics.median_warning_lead_seconds == Decimal("419.999")
    assert metrics.median_entry_low_quality == Decimal("0.20")


def test_threshold_tie_prefers_better_entry_low_quality_before_lead_time() -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit",
        "fit",
        days,
        early_scores=("0.60", "0.90"),
        eq_values=(Decimal("0.30"), Decimal("0.10")),
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(
        fit_rows,
        audit_rows,
        days,
        (Decimal("0.50"), Decimal("0.80")),
    )
    assert result.status == "SELECTED"
    assert result.selected_threshold == Decimal("0.80")
    low, high = result.candidate_metrics
    assert low.event_recall == high.event_recall == Decimal("1")
    assert low.median_entry_low_quality == Decimal("0.30")
    assert high.median_entry_low_quality == Decimal("0.10")
    assert low.median_warning_lead_seconds > high.median_warning_lead_seconds


def test_threshold_tie_prefers_earlier_actual_forecast_availability() -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit",
        "fit",
        days,
        early_scores=("0.60", "0.90"),
        eq_values=(Decimal("0.20"), Decimal("0.20")),
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(
        fit_rows,
        audit_rows,
        days,
        (Decimal("0.50"), Decimal("0.80")),
    )
    assert result.selected_threshold == Decimal("0.50")
    low, high = result.candidate_metrics
    assert low.median_entry_low_quality == high.median_entry_low_quality
    assert low.median_warning_lead_seconds > high.median_warning_lead_seconds


def test_threshold_tie_uses_after_cost_only_when_every_detected_event_is_cost_complete(
) -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit",
        "fit",
        days,
        early_scores=("0.60", "0.90"),
        eq_values=(Decimal("0.20"), Decimal("0.20")),
        availability_offsets=(1, 0),
        net_returns=(Decimal("0.01"), Decimal("0.04")),
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(
        fit_rows,
        audit_rows,
        days,
        (Decimal("0.50"), Decimal("0.80")),
    )
    assert result.selected_threshold == Decimal("0.80")
    low, high = result.candidate_metrics
    assert low.median_warning_lead_seconds == high.median_warning_lead_seconds
    assert low.median_entry_low_quality == high.median_entry_low_quality
    assert low.median_cost_complete_after_cost_return == Decimal("0.01")
    assert high.median_cost_complete_after_cost_return == Decimal("0.04")


def test_partial_execution_costs_cannot_win_the_after_cost_tie_break() -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit",
        "fit",
        days,
        early_scores=("0.60", "0.90"),
        eq_values=(Decimal("0.20"), Decimal("0.20")),
        availability_offsets=(1, 1),
    )
    fit_rows = tuple(
        replace(row, cost_complete=False, after_cost_net_return=None)
        if row.q_episode_id.endswith("000") and row.row_id.endswith("row-1")
        else row
        for row in fit_rows
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(
        fit_rows,
        audit_rows,
        days,
        (Decimal("0.50"), Decimal("0.80")),
    )
    high = result.candidate_metrics[1]
    assert high.cost_complete_detection_count < high.detected_event_count
    assert high.median_cost_complete_after_cost_return is None


def test_no_feasible_threshold_is_reported_without_relaxing_the_budget() -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit",
        "fit",
        days,
        false_score="1.00",
        late_score="0.00",
        stop_score="0.00",
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(
        fit_rows,
        audit_rows,
        days,
        (Decimal("0.50"), Decimal("0.90"), Decimal("1.00")),
    )
    assert result.status == "NO_FEASIBLE_THRESHOLD"
    assert result.selected_threshold is None
    assert all(
        item.meets_false_alert_budget is False
        for item in result.candidate_metrics
    )


def test_insufficient_complete_days_or_event_support_is_not_evaluable() -> None:
    days = complete_days(weeks=4)
    fit_rows = make_partition_rows(
        "calibration_fit",
        "fit",
        days,
        early_count=5,
        false_count=0,
    )
    audit_rows = make_partition_rows(
        "validation_audit",
        "audit",
        AUDIT_DAYS,
        early_count=5,
        false_count=0,
    )
    result = select(
        fit_rows,
        audit_rows,
        days,
        (Decimal("0.50"),),
    )
    assert result.status == "NOT_EVALUABLE"
    metrics = result.candidate_metrics[0]
    assert metrics.meets_false_alert_budget is None
    assert metrics.false_alert_rate_upper_95 is None
    assert "insufficient_complete_utc_days" in metrics.not_evaluable_reasons
    assert "insufficient_distinct_early_event_episodes" in metrics.not_evaluable_reasons
    assert metrics.uncertainty_status == "NOT_EVALUABLE"


def test_episode_crossing_fit_audit_or_test_boundary_is_purged() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    fit_false_ids = {
        row.q_episode_id for row in fit_rows if "-false-" in row.q_episode_id
    }
    duplicate_audit = replace(
        audit_rows[0],
        q_episode_id="fit-false-000",
        entry_quality_evidence=None,
    )
    test_rows = make_partition_rows(
        "temporal_test", "test", TEST_DAYS, early_count=1, false_count=0
    )
    duplicate_test = replace(
        test_rows[0],
        q_episode_id="fit-false-001",
        entry_quality_evidence=None,
    )
    result = select(
        fit_rows,
        (duplicate_audit, *audit_rows[1:]),
        days,
        (Decimal("0.50"),),
        temporal_test_rows=(duplicate_test,),
    )
    assert result.excluded_cross_partition_episode_count == 2
    assert "fit-false-000" in result.excluded_q_episode_ids
    assert "fit-false-001" in result.excluded_q_episode_ids
    assert result.candidate_metrics[0].eligible_early_event_count == 20
    assert fit_false_ids.issuperset(result.excluded_q_episode_ids)


def test_validation_and_test_scores_cannot_change_calibration_fit_selection() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    test_rows = make_partition_rows(
        "temporal_test", "test", TEST_DAYS, early_count=20, false_count=10
    )
    first = select(
        fit_rows,
        audit_rows,
        days,
        (Decimal("0.50"), Decimal("0.80")),
        temporal_test_rows=test_rows,
    )
    extreme_audit = tuple(
        replace(row, probabilities=probabilities("0.95", late="0.00"))
        if row.probabilities is not None
        else row
        for row in audit_rows
    )
    extreme_test = tuple(
        replace(row, probabilities=probabilities("0.95", late="0.00"))
        if row.probabilities is not None
        else row
        for row in test_rows
    )
    second = select(
        fit_rows,
        extreme_audit,
        days,
        (Decimal("0.50"), Decimal("0.80")),
        temporal_test_rows=extreme_test,
    )
    assert first.selected_threshold == second.selected_threshold
    assert first.candidate_metrics == second.candidate_metrics


def test_validation_audit_applies_the_frozen_threshold_without_retuning() -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit", "fit", days,
        early_count=20,
        false_count=0,
        early_scores=("0.60", "0.60"),
    )
    audit_rows = make_partition_rows(
        "validation_audit",
        "audit",
        AUDIT_DAYS,
        early_scores=("0.60", "0.60"),
        false_score="0.90",
    )
    selection = select(
        fit_rows,
        audit_rows,
        days,
        (Decimal("0.50"), Decimal("0.80")),
    )
    assert selection.selected_threshold == Decimal("0.50")
    audit = audit_early_warning_threshold(
        selection,
        audit_rows,
        AUDIT_DAYS,
        partition_manifest_id=PARTITION_MANIFEST_ID,
        scan_ledger_manifest_id=SCAN_LEDGER_MANIFEST_ID,
        calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
    )
    assert audit.selected_threshold == Decimal("0.50")
    assert audit.metrics.false_alert_episode_count == 10
    assert audit.metrics.meets_false_alert_budget is False
    assert audit.early_probability_brier is not None
    assert audit.brier_episode_count == 30


def test_forecast_available_at_or_after_target_never_receives_early_credit() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    fit_rows = tuple(
        replace(
            row,
            forecast_available_at=row.target_touch_at,
            entry_quality_evidence=None,
        )
        if row.target_touch_at is not None
        else row
        for row in fit_rows
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(
        fit_rows,
        audit_rows,
        days,
        (Decimal("0.50"),),
    )
    metrics = result.candidate_metrics[0]
    assert metrics.eligible_early_event_count == 20
    assert metrics.detected_event_count == 0
    assert metrics.event_recall == Decimal("0")




def test_warning_inside_or_at_target_interval_is_not_definitely_early() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    first_event = [row for row in fit_rows if row.q_episode_id == "fit-early-000"]
    original_lower = first_event[0].target_touch_lower_bound_at
    upper = first_event[0].target_touch_upper_bound_at
    assert original_lower is not None and upper is not None
    # Use a non-zero intrabar interval so availability can be inside it.
    lower = original_lower - timedelta(minutes=1)
    fit_rows = tuple(
        replace(
            row,
            target_touch_at=upper,
            target_touch_lower_bound_at=lower,
            target_touch_upper_bound_at=upper,
        )
        if row.q_episode_id == "fit-early-000"
        else row
        for row in fit_rows
    )
    for available_at, expected in (
        (lower, "AMBIGUOUS"),
        (lower + timedelta(seconds=10), "AMBIGUOUS"),
        (upper, "LATE"),
        (upper + timedelta(seconds=1), "LATE"),
    ):
        changed = tuple(
            replace(
                row,
                forecast_available_at=available_at,
                entry_quality_evidence=None,
            )
            if row.q_episode_id == "fit-early-000"
            else row
            for row in fit_rows
        )
        result = select(
            changed,
            audit_rows,
            days,
            (Decimal("0.50"),),
        )
        metrics = result.candidate_metrics[0]
        assert metrics.detected_event_count == 19
        assert metrics.actionable_entry_count == 19
        if expected == "AMBIGUOUS":
            assert metrics.warning_timing_ambiguous_count >= 1
        else:
            assert metrics.warning_timing_late_count >= 1


def test_actionable_entry_requires_complete_fill_before_target_and_eq_below_one_third(
) -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    first = next(
        row for row in fit_rows
        if row.q_episode_id == "fit-early-000" and row.row_id.endswith("row-0")
    )
    assert first.entry_quality_evidence is not None
    assert first.target_touch_lower_bound_at is not None
    late_fill = replace(
        first.entry_quality_evidence,
        entry_fill_available_at=first.target_touch_lower_bound_at,
    )
    changed = tuple(
        replace(row, entry_quality_evidence=late_fill)
        if row.row_id == first.row_id
        else row
        for row in fit_rows
    )
    result = select(changed, audit_rows, days, (Decimal("0.50"),))
    metrics = result.candidate_metrics[0]
    assert metrics.detected_event_count == 20
    assert metrics.actionable_entry_count == 19
    assert metrics.actionable_entry_recall == Decimal("0.95")
    assert metrics.median_actionable_entry_low_quality == Decimal("0.20")

    changed_eq = tuple(
        replace(
            row,
            entry_quality_evidence=replace(
                row.entry_quality_evidence,
                entry_low_quality=Decimal("0.34"),
            ),
        )
        if row.q_episode_id.startswith("fit-early-")
        and row.row_id.endswith("row-0")
        and row.entry_quality_evidence is not None
        else row
        for row in fit_rows
    )
    eq_result = select(changed_eq, audit_rows, days, (Decimal("0.50"),))
    eq_metrics = eq_result.candidate_metrics[0]
    assert eq_metrics.detected_event_count == 20
    assert eq_metrics.actionable_entry_count == 0
    assert eq_metrics.actionable_entry_recall == Decimal("0")
    assert eq_metrics.median_entry_low_quality == Decimal("0.34")
    assert eq_metrics.median_actionable_entry_low_quality is None


def test_tau_boundary_censored_episode_is_not_counted_as_miss_or_false_alert() -> None:
    days = complete_days()
    fit_rows = list(
        make_partition_rows(
            "calibration_fit", "fit", days, false_score="0.60"
        )
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    episode_rows = [
        row for row in fit_rows if row.q_episode_id == "fit-early-000"
    ]
    last_deadline = episode_rows[-1].outcome_start_at + episode_rows[-1].tau
    lower = last_deadline - timedelta(milliseconds=1)
    upper = last_deadline + timedelta(milliseconds=1)
    first_row, last_row = episode_rows
    fit_rows = [
        replace(
            row,
            outcome_state="late_target",
            target_touch_at=upper,
            target_touch_lower_bound_at=lower,
            target_touch_upper_bound_at=upper,
        )
        if row.row_id == first_row.row_id
        else replace(
            row,
            outcome_state=None,
            outcome_exclusion_reason="target_touch_time_overlaps_tau_boundary",
            target_touch_at=upper,
            target_touch_lower_bound_at=lower,
            target_touch_upper_bound_at=upper,
        )
        if row.row_id == last_row.row_id
        else row
        for row in fit_rows
    ]
    result = select(tuple(fit_rows), audit_rows, days, (Decimal("0.50"),))
    metrics = result.candidate_metrics[0]
    assert metrics.eligible_early_event_count == 19
    assert metrics.detected_event_count == 19
    assert metrics.missed_event_count == 0
    assert metrics.tau_boundary_censored_episode_count == 1
    assert metrics.false_alert_episode_count == 10


def test_entry_quality_evidence_rejects_fill_before_forecast_availability() -> None:
    days = complete_days()
    rows = make_partition_rows("calibration_fit", "fit", days)
    first = rows[0]
    assert first.entry_quality_evidence is not None
    with pytest.raises(ValueError, match="cannot precede the selected forecast"):
        replace(
            first,
            entry_quality_evidence=replace(
                first.entry_quality_evidence,
                entry_fill_available_at=(
                    first.forecast_available_at - timedelta(seconds=1)
                ),
            ),
        )

def test_exact_legacy_cutoff_is_not_admitted_to_the_early_threshold_grid() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    with pytest.raises(ValueError, match="legacy full-horizon comparator"):
        select(
            fit_rows,
            audit_rows,
            days,
            (Decimal("0.70"),),
        )


def test_horizon_and_tau_variants_are_never_pooled() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    mixed = (
        *fit_rows,
        replace(
            fit_rows[0],
            row_id="other-horizon-row",
            horizon="30m",
            entry_quality_evidence=None,
        ),
    )
    with pytest.raises(ValueError, match="one exact"):
        select(
            mixed,
            audit_rows,
            days,
            (Decimal("0.50"),),
        )


def test_utc_day_cannot_be_shared_between_validation_and_test_partitions() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days, false_count=0)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    test_rows = make_partition_rows(
        "temporal_test", "test", AUDIT_DAYS, early_count=1, false_count=0
    )
    with pytest.raises(ValueError, match="multiple partitions"):
        select(
            fit_rows,
            audit_rows,
            days,
            (Decimal("0.50"),),
            temporal_test_rows=test_rows,
        )


def test_forecast_availability_cannot_precede_feature_availability() -> None:
    start = datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
    row = _row(
        row_id="bad-availability",
        q_episode_id="bad-availability-episode",
        partition="calibration_fit",
        feature_as_of=start,
        outcome_state=NO_EVENT,
        target_touch_at=None,
        early_score="0.50",
    )
    with pytest.raises(ValueError, match="cannot precede feature availability"):
        replace(
            row,
            forecast_available_at=row.feature_as_of,
        )


def test_exact_small_sample_poisson_false_alert_upper_bounds() -> None:
    zero_clusters = tuple(
        _WeekCluster(date(2026, 1, 5) + timedelta(days=7 * index), 2, 2, 0)
        for index in range(5)
    )
    zero_at_30 = _poisson_upper_rate(0, 30, zero_clusters)
    zero_at_29 = _poisson_upper_rate(0, 29, zero_clusters)
    assert zero_at_30 * Decimal("30") == Decimal("2.995732273553991")
    assert zero_at_30 < FALSE_ALERT_BUDGET
    assert zero_at_29 > FALSE_ALERT_BUDGET

    one_clusters = (
        _WeekCluster(date(2026, 1, 5), 2, 2, 1),
        *(
            _WeekCluster(
                date(2026, 1, 5) + timedelta(days=7 * index), 2, 2, 0
            )
            for index in range(1, 8)
        ),
    )
    one_at_48 = _poisson_upper_rate(1, 48, one_clusters)
    one_at_47 = _poisson_upper_rate(1, 47, one_clusters)
    assert abs(
        one_at_48 * Decimal("48") - Decimal("4.743864518390577")
    ) <= Decimal("1e-14")
    assert one_at_48 < FALSE_ALERT_BUDGET
    assert one_at_47 > FALSE_ALERT_BUDGET


def test_weekly_overdispersion_reduces_effective_exposure_and_raises_upper_rate(
) -> None:
    weeks = tuple(
        _WeekCluster(date(2026, 1, 5) + timedelta(days=7 * index), 2, 2, 2)
        for index in range(10)
    )
    overdispersed_counts = (10, 10, 0, 0, 0, 0, 0, 0, 0, 0)
    overdispersed = tuple(
        _WeekCluster(
            date(2026, 1, 5) + timedelta(days=7 * index),
            2,
            2,
            count,
        )
        for index, count in enumerate(overdispersed_counts)
    )

    assert sum(cluster.false_alerts for cluster in weeks) == 20
    assert sum(cluster.false_alerts for cluster in overdispersed) == 20
    regular_upper = _poisson_upper_rate(20, 70, weeks)
    overdispersed_upper = _poisson_upper_rate(20, 70, overdispersed)

    assert overdispersed_upper > regular_upper

def test_selection_and_audit_expose_caller_attested_and_provisional_provenance(
) -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days, false_count=0)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    selection = select(fit_rows, audit_rows, days, (Decimal("0.50"),))
    assert selection.partition_provenance == "CALLER_ATTESTED"
    assert selection.exposure_provenance == "CALLER_ATTESTED"
    assert selection.calibration_provenance == "CALLER_ATTESTED"
    assert selection.candidate_metrics[0].exposure_provenance == "CALLER_ATTESTED"
    assert selection.candidate_metrics[0].uncertainty_status == "PROVISIONAL"
    audit = audit_early_warning_threshold(
        selection, audit_rows, AUDIT_DAYS,
        partition_manifest_id=PARTITION_MANIFEST_ID,
        scan_ledger_manifest_id=SCAN_LEDGER_MANIFEST_ID,
        calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
    )
    assert audit.metrics.exposure_provenance == "CALLER_ATTESTED"


def test_audit_rejects_missing_and_mutated_validation_rows() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days, false_count=0)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    selection = select(fit_rows, audit_rows, days, (Decimal("0.50"),))
    common = dict(
        partition_manifest_id=PARTITION_MANIFEST_ID,
        scan_ledger_manifest_id=SCAN_LEDGER_MANIFEST_ID,
        calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
    )
    with pytest.raises(ValueError, match="row IDs"):
        audit_early_warning_threshold(selection, audit_rows[:-1], AUDIT_DAYS, **common)
    changed = (
        replace(audit_rows[0], probabilities=probabilities("0.30")),
        *audit_rows[1:],
    )
    with pytest.raises(ValueError, match="contents differ"):
        audit_early_warning_threshold(selection, changed, AUDIT_DAYS, **common)


def test_audit_rejects_changed_manifest_ids_and_complete_day_set() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days, false_count=0)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    selection = select(fit_rows, audit_rows, days, (Decimal("0.50"),))
    common = dict(
        partition_manifest_id=PARTITION_MANIFEST_ID,
        scan_ledger_manifest_id=SCAN_LEDGER_MANIFEST_ID,
        calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
    )
    with pytest.raises(ValueError, match="manifest"):
        audit_early_warning_threshold(
            selection, audit_rows, AUDIT_DAYS,
            **(common | {"scan_ledger_manifest_id": "different-ledger"}),
        )
    with pytest.raises(ValueError, match="exposure"):
        audit_early_warning_threshold(
            selection, audit_rows, complete_days(start_day=date(2026, 3, 17)), **common
        )


def test_row_ids_must_be_globally_unique_across_partitions() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    duplicate = replace(
        audit_rows[0], row_id=fit_rows[0].row_id, entry_quality_evidence=None
    )
    with pytest.raises(ValueError, match="globally unique"):
        select(fit_rows, (duplicate, *audit_rows[1:]), days, (Decimal("0.50"),))


def test_calibration_attestation_identifier_cannot_be_empty() -> None:
    start = datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
    row = _row(
        row_id="attestation-row", q_episode_id="attestation-q",
        partition="calibration_fit", feature_as_of=start,
        outcome_state=NO_EVENT, target_touch_at=None, early_score="0.50",
    )
    with pytest.raises(ValueError, match="calibration_attestation_id"):
        replace(row, calibration_attestation_id="")


def test_entry_eq_requires_complete_typed_fill_fee_and_matching_replay_evidence(
) -> None:
    valid_fill_at = datetime(2026, 1, 5, 10, 2, tzinfo=UTC)
    with pytest.raises(ValueError, match="complete entry fill"):
        EntryQualityEvidence(
            q_episode_id="q", horizon="15m", tau_id="tau-5m",
            source_row_id="row", replay_id="replay",
            entry_low_quality=Decimal("0.2"),
            entry_fill_available_at=valid_fill_at,
            entry_unit_value=Decimal("100"),
            maximum_entry_unit_cost=Decimal("100"),
            entry_fill_complete=False,
            filled_quantity=Decimal("1"), rounded_quantity=Decimal("1"),
            entry_fee_complete=True, fee_rounding_provenance_id="fee-proof",
        )
    with pytest.raises(ValueError, match="filled quantity equal"):
        EntryQualityEvidence(
            q_episode_id="q", horizon="15m", tau_id="tau-5m",
            source_row_id="row", replay_id="replay",
            entry_low_quality=Decimal("0.2"),
            entry_fill_available_at=valid_fill_at,
            entry_unit_value=Decimal("100"),
            maximum_entry_unit_cost=Decimal("100"),
            entry_fill_complete=True,
            filled_quantity=Decimal("0.9"), rounded_quantity=Decimal("1"),
            entry_fee_complete=True, fee_rounding_provenance_id="fee-proof",
        )
    start = datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
    row = _row(
        row_id="entry-row", q_episode_id="entry-q", partition="calibration_fit",
        feature_as_of=start, outcome_state=NO_EVENT, target_touch_at=None,
        early_score="0.50",
    )
    wrong = EntryQualityEvidence(
        q_episode_id="another-q", horizon="15m", tau_id="tau-5m",
        source_row_id=row.row_id, replay_id="paper-replay",
        entry_low_quality=Decimal("0.2"),
        entry_fill_available_at=row.forecast_available_at + timedelta(seconds=1),
        entry_unit_value=Decimal("100"),
        maximum_entry_unit_cost=Decimal("100"),
        entry_fill_complete=True,
        filled_quantity=Decimal("1"), rounded_quantity=Decimal("1"),
        entry_fee_complete=True, fee_rounding_provenance_id="fee-proof",
    )
    with pytest.raises(ValueError, match="exact Q episode"):
        replace(row, entry_quality_evidence=wrong)


def test_actionability_breaks_warning_recall_tie_before_entry_eq_quality() -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit", "fit", days, early_scores=("0.60", "0.90"),
        eq_values=(None, Decimal("0.10")), availability_offsets=(0, 2),
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(fit_rows, audit_rows, days, (Decimal("0.50"), Decimal("0.80")))
    low, high = result.candidate_metrics
    assert low.median_entry_low_quality is None
    assert high.median_entry_low_quality == Decimal("0.10")
    assert low.actionable_entry_recall == Decimal("0")
    assert high.actionable_entry_recall == Decimal("1")
    # Warning recall ties, so the higher actionable-entry recall is preferred.
    # Entry EQ remains a later quality tie-break and does not override that order.
    assert result.selected_threshold == Decimal("0.80")


def test_naive_breakout_before_feature_availability_is_rejected() -> None:
    start = datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
    row = _row(
        row_id="naive-row", q_episode_id="naive-q", partition="calibration_fit",
        feature_as_of=start, outcome_state=NO_EVENT, target_touch_at=None,
        early_score="0.50",
    )
    with pytest.raises(ValueError, match="cannot precede feature availability"):
        replace(
            row,
            naive_breakout_at=row.feature_available_at - timedelta(milliseconds=1),
        )


def test_naive_breakout_is_descriptive_not_an_early_timing_claim() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days, false_count=0)
    later_breakouts = tuple(
        replace(
            row, naive_breakout_at=row.target_touch_at + timedelta(minutes=1)
        ) if row.target_touch_at is not None else row
        for row in fit_rows
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(later_breakouts, audit_rows, days, (Decimal("0.50"),))
    assert result.candidate_metrics[0].naive_breakout_detected_early_event_count == 0
    assert result.candidate_metrics[0].naive_breakout_false_alert_episode_count == 0
    assert result.candidate_metrics[0].detected_event_count == 20


def test_naive_breakout_uses_the_same_strict_pre_target_tau_window() -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit", "fit", days, false_count=0, naive=True
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(fit_rows, audit_rows, days, (Decimal("0.50"),))
    metrics = result.candidate_metrics[0]
    assert metrics.naive_breakout_detected_early_event_count == 20
    assert metrics.naive_breakout_false_alert_episode_count == 0


def test_cutoff_grid_rejects_values_outside_frozen_hundredth_steps() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    with pytest.raises(ValueError, match="frozen"):
        select(fit_rows, audit_rows, days, (Decimal("0.505"),))


def test_no_event_cannot_carry_a_late_target_touch() -> None:
    start = datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
    with pytest.raises(ValueError, match="no_event outcome"):
        _row(
            row_id="no-event-target",
            q_episode_id="no-event-target",
            partition="calibration_fit",
            feature_as_of=start,
            outcome_state=NO_EVENT,
            target_touch_at=start + timedelta(minutes=20),
            early_score="0.50",
        )


def test_rows_on_incomplete_days_cannot_supply_alerts_or_naive_comparator() -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit", "fit", days, false_count=0
    )
    first = fit_rows[0]
    incomplete_day = date(2026, 4, 1)
    late_row = replace(
        first,
        row_id="fit-early-000-incomplete-day",
        feature_as_of=datetime.combine(incomplete_day, time(10, 0), tzinfo=UTC),
        feature_available_at=datetime.combine(
            incomplete_day, time(10, 0), tzinfo=UTC
        ) + timedelta(milliseconds=1),
        outcome_start_at=datetime.combine(
            incomplete_day, time(10, 0), tzinfo=UTC
        ) + timedelta(milliseconds=1),
        target_touch_at=datetime.combine(
            incomplete_day, time(10, 0), tzinfo=UTC
        ) + timedelta(minutes=8),
        target_touch_lower_bound_at=datetime.combine(
            incomplete_day, time(10, 0), tzinfo=UTC
        ) + timedelta(minutes=8),
        target_touch_upper_bound_at=datetime.combine(
            incomplete_day, time(10, 0), tzinfo=UTC
        ) + timedelta(minutes=8),
        forecast_available_at=datetime.combine(
            incomplete_day, time(10, 0), tzinfo=UTC
        ) + timedelta(minutes=1),
        entry_quality_evidence=None,
        naive_breakout_at=datetime.combine(
            incomplete_day, time(10, 0), tzinfo=UTC
        ) + timedelta(minutes=2),
    )
    # This later row cannot replace or supplement the complete-day episode rows.
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(
        (*fit_rows, late_row),
        audit_rows,
        days,
        (Decimal("0.50"),),
    )
    assert result.candidate_metrics[0].detected_event_count == 20
    assert result.candidate_metrics[0].naive_breakout_detected_early_event_count == 0


def test_episode_starting_on_incomplete_day_is_excluded_even_if_later_rows_are_complete(
) -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit", "fit", days, false_count=0
    )
    q_episode_id = "incomplete-start-episode"
    incomplete_start = datetime(2026, 1, 4, 10, 0, tzinfo=UTC)
    complete_later = datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
    extra = (
        _row(
            row_id="incomplete-start-row",
            q_episode_id=q_episode_id,
            partition="calibration_fit",
            feature_as_of=incomplete_start,
            outcome_state=NO_EVENT,
            target_touch_at=None,
            early_score="0.90",
        ),
        _row(
            row_id="complete-later-row",
            q_episode_id=q_episode_id,
            partition="calibration_fit",
            feature_as_of=complete_later,
            outcome_state=NO_EVENT,
            target_touch_at=None,
            early_score="0.90",
        ),
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(
        (*fit_rows, *extra),
        audit_rows,
        days,
        (Decimal("0.50"),),
    )
    assert result.candidate_metrics[0].eligible_early_event_count == 20
    assert result.candidate_metrics[0].false_alert_episode_count == 0


def test_selection_requires_a_validation_audit_population() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    with pytest.raises(ValueError, match="validation_audit rows are required"):
        select_early_warning_threshold(
            fit_rows,
            (),
            days,
            complete_validation_days=AUDIT_DAYS,
            complete_temporal_test_days=TEST_DAYS,
            complete_unseen_instrument_test_days=(),
            partition_manifest_id=PARTITION_MANIFEST_ID,
            scan_ledger_manifest_id=SCAN_LEDGER_MANIFEST_ID,
            calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
            candidate_thresholds=(Decimal("0.50"),),
        )


def test_complete_temporal_and_unseen_day_manifests_must_be_disjoint() -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit", "fit", days, false_count=0
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    with pytest.raises(ValueError, match="Complete UTC cohort days"):
        select_early_warning_threshold(
            fit_rows,
            audit_rows,
            days,
            complete_validation_days=AUDIT_DAYS,
            complete_temporal_test_days=(date(2026, 3, 16),),
            complete_unseen_instrument_test_days=(),
            partition_manifest_id=PARTITION_MANIFEST_ID,
            scan_ledger_manifest_id=SCAN_LEDGER_MANIFEST_ID,
            calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
            candidate_thresholds=(Decimal("0.50"),),
        )


def test_incomplete_row_days_cannot_be_shared_across_partitions() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    duplicate_day_row = _row(
        row_id="test-shared-incomplete-day",
        q_episode_id="test-shared-incomplete-day",
        partition="temporal_test",
        feature_as_of=datetime(2026, 4, 1, 10, 0, tzinfo=UTC),
        outcome_state=NO_EVENT,
        target_touch_at=None,
        early_score="0.50",
    )
    incomplete_calibration_row = _row(
        row_id="fit-shared-incomplete-day",
        q_episode_id="fit-shared-incomplete-day",
        partition="calibration_fit",
        feature_as_of=datetime(2026, 4, 1, 11, 0, tzinfo=UTC),
        outcome_state=NO_EVENT,
        target_touch_at=None,
        early_score="0.50",
    )
    with pytest.raises(ValueError, match="multiple partitions"):
        select(
            (*fit_rows, incomplete_calibration_row),
            audit_rows,
            days,
            (Decimal("0.50"),),
            temporal_test_rows=(duplicate_day_row,),
        )


def test_validation_complete_days_must_follow_calibration_fit_days() -> None:
    days = complete_days()
    fit_rows = make_partition_rows("calibration_fit", "fit", days)
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    with pytest.raises(ValueError, match="strictly later"):
        select_early_warning_threshold(
            fit_rows,
            audit_rows,
            days,
            complete_validation_days=complete_days(start_day=date(2025, 10, 27)),
            complete_temporal_test_days=TEST_DAYS,
            complete_unseen_instrument_test_days=(),
            partition_manifest_id=PARTITION_MANIFEST_ID,
            scan_ledger_manifest_id=SCAN_LEDGER_MANIFEST_ID,
            calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
            candidate_thresholds=(Decimal("0.50"),),
        )


def test_naive_breakout_counts_false_episodes_once_within_tau() -> None:
    days = complete_days()
    fit_rows = make_partition_rows(
        "calibration_fit", "fit", days, false_count=10
    )
    updated = tuple(
        replace(
            row,
            naive_breakout_at=row.feature_available_at + timedelta(minutes=2),
        )
        if "-false-" in row.q_episode_id
        else row
        for row in fit_rows
    )
    audit_rows = make_partition_rows("validation_audit", "audit", AUDIT_DAYS)
    result = select(updated, audit_rows, days, (Decimal("0.50"),))
    metrics = result.candidate_metrics[0]
    assert metrics.naive_breakout_detected_early_event_count == 0
    assert metrics.naive_breakout_false_alert_episode_count == 10
