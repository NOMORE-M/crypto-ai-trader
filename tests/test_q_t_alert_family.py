from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from crypto_trader.early_warning_threshold import EarlyWarningScoreRow, EntryQualityEvidence
from crypto_trader.q_t_alert_family import (
    FamilyThresholdMetrics,
    CANONICAL_CELL,
    DEFAULT_CELL_PRIORITY,
    QTEarlyAlertFamilyAudit,
    DEFAULT_ENABLED_CELLS,
    QTEarlyAlertFamilySelection,
    audit_q_t_alert_family_policy,
    select_q_t_alert_family_policy,
)
from crypto_trader.surge_evaluation import FourStateSurgeProbabilities


PARTITION_MANIFEST_ID = "synthetic-family-partitions-v1"
SCAN_LEDGER_MANIFEST_ID = "synthetic-family-complete-scan-ledger-v1"
CALIBRATION_ATTESTATION_ID = "synthetic-family-calibration-v1"
FIT_DAYS = tuple(date(2026, 1, 5) + timedelta(days=i) for i in range(70))
AUDIT_DAYS = tuple(date(2026, 3, 23) + timedelta(days=i) for i in range(70))
TEST_DAYS = tuple(date(2026, 6, 1) + timedelta(days=i) for i in range(70))
THRESHOLD = Decimal("0.50")


def _probabilities(score: Decimal) -> FourStateSurgeProbabilities:
    return FourStateSurgeProbabilities(
        early_target=score,
        late_target=Decimal("0"),
        stop_first=Decimal("0"),
        no_event=Decimal("1") - score,
    )


def _one_row(
    *,
    partition: str,
    q_episode_id: str,
    cell_index: int,
    feature_time: datetime,
    is_early: bool,
    score: Decimal,
    row_suffix: str,
    missing_forecast: bool = False,
    boundary: bool = False,
    availability_seconds: int = 60,
) -> EarlyWarningScoreRow:
    horizon, tau_id, tau = DEFAULT_ENABLED_CELLS[cell_index]
    feature_time = feature_time.astimezone(UTC)
    feature_available = feature_time + timedelta(milliseconds=1)
    outcome_start = feature_time + timedelta(milliseconds=1)
    forecast_available = (
        None
        if missing_forecast
        else outcome_start + timedelta(seconds=availability_seconds)
    )
    lower = None
    upper = None
    outcome_state = "early_target" if is_early else "no_event"
    exclusion = None
    if is_early:
        lower = outcome_start + timedelta(minutes=3)
        upper = lower
    elif boundary:
        deadline = outcome_start + tau
        lower = deadline - timedelta(seconds=30)
        upper = deadline + timedelta(seconds=30)
        outcome_state = None
        exclusion = "target_touch_time_overlaps_tau_boundary"
    evidence = None
    cost_complete = False
    return_value = None
    if is_early and forecast_available is not None:
        evidence = EntryQualityEvidence(
            q_episode_id=q_episode_id,
            horizon=horizon,
            tau_id=tau_id,
            source_row_id=f"{q_episode_id}-{horizon}-{tau_id}-{row_suffix}",
            replay_id=f"synthetic-replay-{q_episode_id}-{cell_index}-{row_suffix}",
            entry_low_quality=Decimal("0.20"),
            entry_fill_available_at=forecast_available + timedelta(seconds=2),
            entry_unit_value=Decimal("100"),
            maximum_entry_unit_cost=Decimal("100"),
            entry_fill_complete=True,
            filled_quantity=Decimal("1"),
            rounded_quantity=Decimal("1"),
            entry_fee_complete=True,
            fee_rounding_provenance_id=f"synthetic-fee-rounding-{q_episode_id}-{cell_index}",
        )
        cost_complete = True
        return_value = Decimal("0.02")
    row_id = f"{q_episode_id}-{horizon}-{tau_id}-{row_suffix}"
    if evidence is not None and evidence.source_row_id != row_id:
        evidence = replace(evidence, source_row_id=row_id)
    return EarlyWarningScoreRow(
        row_id=row_id,
        q_episode_id=q_episode_id,
        horizon=horizon,
        tau_id=tau_id,
        tau=tau,
        partition=partition,  # type: ignore[arg-type]
        partition_manifest_id=PARTITION_MANIFEST_ID,
        calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
        feature_as_of=feature_time,
        feature_available_at=feature_available,
        outcome_start_at=outcome_start,
        outcome_state=outcome_state,  # type: ignore[arg-type]
        target_touch_at=upper,
        target_touch_lower_bound_at=lower,
        target_touch_upper_bound_at=upper,
        outcome_exclusion_reason=exclusion,
        forecast_available_at=forecast_available,
        probabilities=None if missing_forecast else _probabilities(score),
        entry_quality_evidence=evidence,
        after_cost_net_return=return_value,
        cost_complete=cost_complete,
    )


def make_family_rows(
    partition: str,
    prefix: str,
    days: tuple[date, ...],
    *,
    early_count: int = 20,
    false_count: int = 10,
    early_score: Decimal = Decimal("0.90"),
    false_score: Decimal = Decimal("0.10"),
    score_overrides: dict[tuple[int, int], Decimal] | None = None,
    availability_overrides: dict[tuple[int, int], int] | None = None,
    missing_forecasts: frozenset[tuple[int, int]] = frozenset(),
    boundary_cells: dict[int, frozenset[int]] | None = None,
    absent_cells: frozenset[int] = frozenset(),
    spanning_episode_index: int | None = None,
    overlapping_episode_index: int | None = None,
) -> tuple[EarlyWarningScoreRow, ...]:
    score_overrides = score_overrides or {}
    availability_overrides = availability_overrides or {}
    boundary_cells = boundary_cells or {}
    rows: list[EarlyWarningScoreRow] = []
    event_count = early_count + false_count
    for event_index in range(event_count):
        is_early = event_index < early_count
        if is_early:
            day_index = (event_index // 2) * 7 + (event_index % 2)
            hour = 10
        else:
            false_index = event_index - early_count
            day_index = false_index * 7 + 3
            hour = 12
        start_day = days[day_index]
        feature_time = datetime.combine(
            start_day, time(hour, 0), tzinfo=UTC
        )
        q_episode_id = f"{prefix}-episode-{event_index:03d}"
        for cell_index in range(len(DEFAULT_ENABLED_CELLS)):
            if cell_index in absent_cells:
                continue
            score = score_overrides.get(
                (event_index, cell_index),
                early_score if is_early else false_score,
            )
            rows.append(
                _one_row(
                    partition=partition,
                    q_episode_id=q_episode_id,
                    cell_index=cell_index,
                    feature_time=feature_time,
                    is_early=is_early,
                    score=score,
                    row_suffix="base",
                    missing_forecast=(event_index, cell_index) in missing_forecasts,
                    boundary=cell_index in boundary_cells.get(event_index, frozenset()),
                    availability_seconds=availability_overrides.get(
                        (event_index, cell_index), 60
                    ),
                )
            )
        if event_index == spanning_episode_index:
            # An extra row after the admitted cohort interval is ignored; the
            # physical episode remains anchored to its complete start day.
            extra_time = datetime.combine(
            days[-1] + timedelta(days=1), time(0, 5), tzinfo=UTC
        )
            rows.append(
                _one_row(
                    partition=partition,
                    q_episode_id=q_episode_id,
                    cell_index=0,
                    feature_time=extra_time,
                    is_early=is_early,
                    score=score_overrides.get(
                        (event_index, 0), early_score if is_early else false_score
                    ),
                    row_suffix="outside-complete-days",
                )
            )
        if event_index == overlapping_episode_index:
            # A distinct physical Q episode can have an overlapping time
            # window; it must not be deduplicated by timestamp or horizon.
            overlap_id = f"{prefix}-overlap-{event_index:03d}"
            for cell_index in range(len(DEFAULT_ENABLED_CELLS)):
                if cell_index in absent_cells:
                    continue
                rows.append(
                    _one_row(
                        partition=partition,
                        q_episode_id=overlap_id,
                        cell_index=cell_index,
                        feature_time=feature_time,
                        is_early=True,
                        score=early_score,
                        row_suffix="overlap",
                    )
                )
    return tuple(rows)


def select_family(
    fit_rows: tuple[EarlyWarningScoreRow, ...],
    audit_rows: tuple[EarlyWarningScoreRow, ...],
    *,
    thresholds: tuple[Decimal, ...] = (THRESHOLD,),
    test_rows: tuple[EarlyWarningScoreRow, ...] = (),
) -> QTEarlyAlertFamilySelection:
    return select_q_t_alert_family_policy(
        fit_rows,
        audit_rows,
        FIT_DAYS,
        complete_validation_days=AUDIT_DAYS,
        complete_temporal_test_days=TEST_DAYS,
        complete_unseen_instrument_test_days=(),
        partition_manifest_id=PARTITION_MANIFEST_ID,
        scan_ledger_manifest_id=SCAN_LEDGER_MANIFEST_ID,
        calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
        candidate_thresholds=thresholds,
        temporal_test_rows=test_rows,
    )


def audit_family(
    selection: QTEarlyAlertFamilySelection,
    rows: tuple[EarlyWarningScoreRow, ...],
    days: tuple[date, ...],
) -> QTEarlyAlertFamilyAudit:
    return audit_q_t_alert_family_policy(
        selection,
        rows,
        days,
        partition_manifest_id=PARTITION_MANIFEST_ID,
        scan_ledger_manifest_id=SCAN_LEDGER_MANIFEST_ID,
        calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
    )


def _candidate(
    selection: QTEarlyAlertFamilySelection, mode: str
) -> FamilyThresholdMetrics:
    selected = (
        selection.canonical_selection
        if mode == "canonical"
        else selection.union_selection
    )
    return selected.candidate_metrics[0]


def test_frozen_default_family_contains_28_cells_and_canonical_is_predeclared() -> None:
    assert len(DEFAULT_ENABLED_CELLS) == 28
    assert len(set(DEFAULT_CELL_PRIORITY)) == 28
    assert CANONICAL_CELL == ("15m", "primary_min_h3_15m")
    assert CANONICAL_CELL == DEFAULT_CELL_PRIORITY[0]


def test_28_cell_union_counts_one_false_episode_and_suppresses_duplicate_channel_alerts() -> None:
    fit = make_family_rows(
        "calibration_fit", "fit", FIT_DAYS, false_score=Decimal("0.90")
    )
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)
    selection = select_family(fit, audit)
    metrics = _candidate(selection, "union")

    assert metrics.status == "EVALUABLE"
    assert metrics.eligible_early_episode_count == 20
    assert metrics.detected_early_episode_count == 20
    assert metrics.physical_q_episode_count == 30
    assert metrics.unique_false_alert_episode_count == 10
    assert metrics.false_alert_episodes_per_complete_utc_day == Decimal(10) / Decimal(70)
    assert metrics.operational_first_alert_episode_count == 30
    assert metrics.duplicate_alerts_suppressed == 30 * 27
    assert len(metrics.per_cell) == 28
    assert {item.first_alert_episode_count for item in metrics.per_cell} == {30}
    assert {item.false_alert_episode_count for item in metrics.per_cell} == {10}
    assert metrics.meets_false_alert_budget is False


def test_family_union_exceeds_budget_while_each_cell_remains_below_its_own_point_budget() -> None:
    overrides = {
        (20 + false_index, false_index): Decimal("0.90")
        for false_index in range(10)
    }
    fit = make_family_rows(
        "calibration_fit",
        "fit",
        FIT_DAYS,
        early_score=Decimal("0.10"),
        score_overrides=overrides,
    )
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)
    selection = select_family(fit, audit)
    metrics = _candidate(selection, "union")

    assert metrics.unique_false_alert_episode_count == 10
    assert metrics.false_alert_episodes_per_complete_utc_day > Decimal("0.1")
    assert all(
        item.false_alerts_per_complete_utc_day is not None
        and item.false_alerts_per_complete_utc_day < Decimal("0.1")
        for item in metrics.per_cell
    )
    assert metrics.meets_false_alert_budget is False
    assert selection.union_selection.status == "NO_FEASIBLE_THRESHOLD"
    assert selection.canonical_selection.status == "SELECTED"


def test_distinct_false_episodes_on_different_cells_are_not_deduplicated_by_time() -> None:
    overrides = {
        (20 + false_index, false_index): Decimal("0.90")
        for false_index in range(10)
    }
    fit = make_family_rows(
        "calibration_fit", "fit", FIT_DAYS,
        early_score=Decimal("0.10"), score_overrides=overrides,
    )
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)
    selection = select_family(fit, audit)
    metrics = _candidate(selection, "union")

    assert metrics.unique_false_alert_episode_count == 10
    assert metrics.duplicate_alerts_suppressed == 0
    assert sum(item.false_alert_episode_count for item in metrics.per_cell) == 10
    assert metrics.cross_cell_disagreement_episode_count >= 10


def test_same_time_union_tie_uses_score_then_frozen_cell_priority() -> None:
    overrides = {
        (event_index, cell_index): Decimal("0.10")
        for event_index in (0, 1)
        for cell_index in range(len(DEFAULT_ENABLED_CELLS))
    }
    overrides[(0, 1)] = Decimal("0.80")
    overrides[(0, 2)] = Decimal("0.90")
    overrides[(1, 1)] = Decimal("0.90")
    overrides[(1, 2)] = Decimal("0.90")
    fit = make_family_rows(
        "calibration_fit", "fit", FIT_DAYS, score_overrides=overrides
    )
    audit = make_family_rows(
        "validation_audit", "audit", AUDIT_DAYS, score_overrides=overrides
    )
    selection = select_family(fit, audit)
    audit_report = audit_family(selection, audit, AUDIT_DAYS)
    higher_score = next(
        item for item in audit_report.episodes
        if item.q_episode_id == "audit-episode-000"
    )
    equal_score = next(
        item for item in audit_report.episodes
        if item.q_episode_id == "audit-episode-001"
    )

    assert higher_score.winner_cell == DEFAULT_CELL_PRIORITY[2]
    assert higher_score.winning_early_probability == Decimal("0.90")
    assert equal_score.winner_cell == DEFAULT_CELL_PRIORITY[1]
    assert equal_score.winning_early_probability == Decimal("0.90")
    assert higher_score.winning_threshold == THRESHOLD
    assert equal_score.winning_threshold == THRESHOLD
    assert higher_score.duplicate_alerts_suppressed == 1
    assert equal_score.duplicate_alerts_suppressed == 1


def test_earlier_actual_availability_wins_before_later_higher_score() -> None:
    scores = {
        (0, 1): Decimal("0.90"),
        (0, 2): Decimal("0.70"),
        (0, 0): Decimal("0.10"),
    }
    availability = {
        (0, 1): 60,
        (0, 2): 30,
    }
    fit = make_family_rows(
        "calibration_fit", "fit", FIT_DAYS,
        score_overrides=scores, availability_overrides=availability,
    )
    audit = make_family_rows(
        "validation_audit", "audit", AUDIT_DAYS,
        score_overrides=scores, availability_overrides=availability,
    )
    selection = select_family(fit, audit)
    audit_report = audit_family(selection, audit, AUDIT_DAYS)
    episode = next(
        item for item in audit_report.episodes
        if item.q_episode_id == "audit-episode-000"
    )

    assert episode.winner_cell == DEFAULT_CELL_PRIORITY[2]
    assert episode.forecast_available_at is not None
    assert episode.winning_early_probability == Decimal("0.70")


def test_union_policy_beats_canonical_when_only_other_cells_find_early_warnings() -> None:
    overrides = {
        (event_index, 0): Decimal("0.10")
        for event_index in range(20)
    }
    fit = make_family_rows("calibration_fit", "fit", FIT_DAYS, score_overrides=overrides)
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS, score_overrides=overrides)
    selection = select_family(fit, audit)

    assert selection.status == "SELECTED"
    assert selection.canonical_cell == CANONICAL_CELL
    assert selection.canonical_selection.status == "SELECTED"
    assert selection.union_selection.status == "SELECTED"
    assert _candidate(selection, "canonical").detected_early_episode_count == 0
    assert _candidate(selection, "union").detected_early_episode_count == 20
    assert selection.selected_mode == "union"


def test_missing_forecast_is_not_an_alert_and_tau_ambiguous_episode_is_not_false() -> None:
    missing = frozenset({(20, 0)})
    boundary = {21: frozenset({1})}
    scores = {(21, 0): Decimal("0.90")}
    fit = make_family_rows(
        "calibration_fit", "fit", FIT_DAYS,
        missing_forecasts=missing, boundary_cells=boundary,
        score_overrides=scores,
    )
    audit = make_family_rows(
        "validation_audit", "audit", AUDIT_DAYS,
        missing_forecasts=missing, boundary_cells=boundary,
        score_overrides=scores,
    )
    selection = select_family(fit, audit)
    report = audit_family(selection, audit, AUDIT_DAYS)
    missing_episode = next(
        item for item in report.episodes
        if item.q_episode_id == "audit-episode-020"
    )
    ambiguous_episode = next(
        item for item in report.episodes
        if item.q_episode_id == "audit-episode-021"
    )

    assert missing_episode.winner_cell is None
    assert missing_episode.false_alert is False
    assert ambiguous_episode.is_censored is True
    assert ambiguous_episode.is_tau_boundary_censored is True
    assert ambiguous_episode.warning_timing_certainty == "AMBIGUOUS"
    assert ambiguous_episode.false_alert is False
    assert report.metrics.tau_boundary_censored_episode_count == 1
    assert report.metrics.missing_forecast_observation_count == 1


def test_missing_enabled_cell_makes_union_not_evaluable_instead_of_a_zero_alert_channel() -> None:
    fit = make_family_rows(
        "calibration_fit", "fit", FIT_DAYS, absent_cells=frozenset({27})
    )
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)
    selection = select_family(fit, audit)

    assert selection.union_selection.status == "NOT_EVALUABLE"
    assert "enabled_cell_unavailable" in " ".join(
        selection.union_selection.candidate_metrics[0].not_evaluable_reasons
    )
    assert selection.union_selection.candidate_metrics[0].missing_cell_episode_count == 30
    assert selection.canonical_selection.status == "SELECTED"
    assert selection.canonical_selection.candidate_metrics[0].missing_cell_episode_count == 0


def test_q_episode_spanning_complete_and_incomplete_dates_is_counted_once() -> None:
    fit = make_family_rows(
        "calibration_fit", "fit", FIT_DAYS,
        spanning_episode_index=0, false_count=0,
    )
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)
    selection = select_family(fit, audit)
    metrics = _candidate(selection, "union")

    assert metrics.eligible_early_episode_count == 20
    cell_zero = next(
        item for item in metrics.per_cell
        if (item.horizon, item.tau_id) == DEFAULT_CELL_PRIORITY[0]
    )
    assert cell_zero.q_episode_count == 20
    assert cell_zero.row_count == 20


def test_overlapping_time_windows_with_distinct_q_episode_ids_remain_distinct() -> None:
    fit = make_family_rows(
        "calibration_fit", "fit", FIT_DAYS, overlapping_episode_index=0
    )
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)
    selection = select_family(fit, audit)
    metrics = _candidate(selection, "union")

    assert metrics.eligible_early_episode_count == 21
    assert metrics.detected_early_episode_count == 21


def test_exact_duplicate_cell_row_is_suppressed_but_conflicting_duplicate_is_rejected() -> None:
    fit = make_family_rows("calibration_fit", "fit", FIT_DAYS)
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)
    duplicate_selection = select_family((*fit, fit[0]), audit)

    assert duplicate_selection.duplicate_calibration_row_count == 1

    conflicting = replace(
        fit[0],
        probabilities=_probabilities(Decimal("0.80")),
    )
    with pytest.raises(ValueError, match="Conflicting duplicate row IDs"):
        select_family((*fit, conflicting), audit)


def test_validation_and_test_scores_do_not_change_calibration_fit_policy_selection() -> None:
    fit = make_family_rows("calibration_fit", "fit", FIT_DAYS)
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS, early_score=Decimal("0.10"))
    test = make_family_rows("temporal_test", "test", TEST_DAYS, early_score=Decimal("0.99"))
    first = select_family(fit, audit, test_rows=test)

    extreme_audit = tuple(
        replace(row, probabilities=_probabilities(Decimal("0.99")))
        if row.probabilities is not None else row
        for row in audit
    )
    extreme_test = tuple(
        replace(row, probabilities=_probabilities(Decimal("0.01")))
        if row.probabilities is not None else row
        for row in test
    )
    second = select_family(fit, extreme_audit, test_rows=extreme_test)

    assert first.complete_temporal_test_days == TEST_DAYS
    assert first.complete_unseen_instrument_test_days == ()
    assert first.selected_mode == second.selected_mode
    assert first.selected_threshold == second.selected_threshold
    assert (
        first.canonical_selection.selected_threshold
        == second.canonical_selection.selected_threshold
    )
    assert first.union_selection.selected_threshold == second.union_selection.selected_threshold


def test_validation_audit_rejects_changed_rows_after_selection() -> None:
    fit = make_family_rows("calibration_fit", "fit", FIT_DAYS)
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)
    selection = select_family(fit, audit)
    changed = tuple(
        replace(row, probabilities=_probabilities(Decimal("0.10")))
        if row.probabilities is not None else row
        for row in audit
    )

    with pytest.raises(ValueError, match="Validation-audit rows changed"):
        audit_family(selection, changed, AUDIT_DAYS)

    duplicated = (*audit, audit[0])
    with pytest.raises(ValueError, match="duplicate-row count changed"):
        audit_family(selection, duplicated, AUDIT_DAYS)

    with pytest.raises(ValueError, match="scan_ledger_manifest_id"):
        audit_q_t_alert_family_policy(
            selection,
            audit,
            AUDIT_DAYS,
            partition_manifest_id=PARTITION_MANIFEST_ID,
            scan_ledger_manifest_id="changed-scan-ledger",
            calibration_attestation_id=CALIBRATION_ATTESTATION_ID,
        )


def test_family_recall_threshold_is_selected_on_calibration_fit_and_audited_once() -> None:
    fit = make_family_rows("calibration_fit", "fit", FIT_DAYS)
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)
    selection = select_family(fit, audit)

    assert selection.status == "SELECTED"
    assert selection.selected_threshold == THRESHOLD
    report = audit_family(selection, audit, AUDIT_DAYS)
    assert report.mode == selection.selected_mode
    assert report.threshold == selection.selected_threshold
    assert report.metrics.uncertainty_status == "PROVISIONAL"
    assert report.metrics.meets_false_alert_budget is True
    assert report.metrics.event_recall == Decimal("1")


def test_same_physical_episode_crossing_multiple_cells_emits_one_operational_alert() -> None:
    overrides = {
        (event_index, 0): Decimal("0.10")
        for event_index in range(20)
    }
    fit = make_family_rows(
        "calibration_fit", "fit", FIT_DAYS, score_overrides=overrides
    )
    audit = make_family_rows(
        "validation_audit", "audit", AUDIT_DAYS, score_overrides=overrides
    )
    selection = select_family(fit, audit)
    report = audit_family(selection, audit, AUDIT_DAYS)

    for episode in report.episodes:
        if episode.is_early_event:
            assert episode.winner_cell is not None
            assert episode.winner_row_id is not None
    assert selection.selected_mode == "union"
    assert len({episode.q_episode_id for episode in report.episodes}) == len(report.episodes)
    assert report.metrics.operational_first_alert_episode_count == 20
    assert report.metrics.duplicate_alerts_suppressed == 20 * 26


def test_validation_episode_shared_with_sealed_test_is_excluded_from_audit_metrics() -> None:
    fit = make_family_rows("calibration_fit", "fit", FIT_DAYS)
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)
    test_rows = make_family_rows("temporal_test", "test", TEST_DAYS)
    shared = replace(
        test_rows[0],
        q_episode_id="audit-episode-000",
        row_id="sealed-test-overlap-row",
        entry_quality_evidence=None,
    )
    selection = select_family(fit, audit, test_rows=(shared,))
    report = audit_family(selection, audit, AUDIT_DAYS)

    assert "audit-episode-000" in selection.excluded_cross_partition_q_episode_ids
    assert "audit-episode-000" in report.excluded_validation_q_episode_ids
    assert all(
        episode.q_episode_id != "audit-episode-000"
        for episode in report.episodes
    )


def test_row_ids_are_globally_unique_across_cells_and_partitions() -> None:
    fit = make_family_rows("calibration_fit", "fit", FIT_DAYS)
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)

    cross_cell_duplicate = replace(
        fit[1],
        row_id=fit[0].row_id,
        entry_quality_evidence=None,
    )
    with pytest.raises(ValueError, match="globally unique"):
        select_family((fit[0], cross_cell_duplicate, *fit[2:]), audit)

    cross_partition_duplicate = replace(
        audit[0],
        row_id=fit[0].row_id,
        entry_quality_evidence=None,
    )
    with pytest.raises(ValueError, match="globally unique"):
        select_family(fit, (cross_partition_duplicate, *audit[1:]))


def test_family_support_floor_requires_twenty_distinct_early_episodes() -> None:
    fit = make_family_rows(
        "calibration_fit", "fit", FIT_DAYS, early_count=10, false_count=0
    )
    audit = make_family_rows(
        "validation_audit", "audit", AUDIT_DAYS, early_count=10, false_count=0
    )
    selection = select_family(fit, audit)
    metrics = _candidate(selection, "union")

    assert selection.status == "NOT_EVALUABLE"
    assert metrics.status == "NOT_EVALUABLE"
    assert metrics.false_alert_rate_upper_95 is None
    assert "insufficient_distinct_early_event_episodes" in metrics.not_evaluable_reasons


def test_family_candidate_threshold_grid_rejects_legacy_full_horizon_cutoff() -> None:
    fit = make_family_rows("calibration_fit", "fit", FIT_DAYS)
    audit = make_family_rows("validation_audit", "audit", AUDIT_DAYS)
    with pytest.raises(ValueError, match="hundredth grid excluding 0.70"):
        select_family(fit, audit, thresholds=(Decimal("0.70"),))
