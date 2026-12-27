from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from crypto_trader.q_t_labels import QTOutcomeState
from crypto_trader.q_t_onset_observability import (
    QTOnsetEpisode,
    QTOnsetExecutionStatus,
    QTTargetOnsetType,
    summarize_qt_onset_observability,
)
from scripts.qt_actionability_scorecard import (
    AfterCostOutcome,
    CandidateQualityFrontier,
    FamilyBudgetStatus,
    FamilyFalseAlertEvidence,
    ScorecardError,
    ScorecardSupportStatus,
    SelectionBlocked,
    SelectionStatus,
    TrialSplitProvenance,
    UncertaintyStatus,
    build_candidate_quality_frontier,
    dominates_quality_frontier,
    select_mission_constrained_candidate,
    select_warning_first_candidate,
)

BASE_DAY = date(2026, 3, 16)
COMPLETE_DAYS = tuple(BASE_DAY + timedelta(days=index) for index in range(70))
POPULATION = "synthetic-shared-physical-q-population-v1"
EQ_LOWER_THIRD = Decimal(1) / Decimal(3)


def _family_evidence(
    *,
    status: UncertaintyStatus = UncertaintyStatus.VALIDATED,
) -> FamilyFalseAlertEvidence:
    upper = None if status is UncertaintyStatus.NOT_EVALUABLE else Decimal("0.09")
    return FamilyFalseAlertEvidence(
        unique_false_q_episode_count=1,
        per_cell_false_alert_count=28,
        duplicate_false_cell_alerts_suppressed=27,
        complete_eligible_utc_day_count=70,
        false_alert_rate_upper_95=upper,
        uncertainty_status=status,
        uncertainty_method_id=None if upper is None else "synthetic-validated-bound-v1",
    )


def _episode(
    episode_id: str,
    day_index: int,
    onset: QTTargetOnsetType,
    *,
    warning: bool,
    execution: QTOnsetExecutionStatus | None = None,
    feature_state: str = "early",
    eq: Decimal = Decimal("0.20"),
    entry_unit_value: Decimal = Decimal("100"),
    max_unit_cost: Decimal = Decimal("100"),
    late_fill: bool = False,
    horizon: str = "1h",
    tau_id: str = "fixed_45m",
) -> QTOnsetEpisode:
    start = datetime.combine(COMPLETE_DAYS[day_index], time.min, tzinfo=UTC)
    target_lower = start + timedelta(minutes=20)
    target_upper = (
        target_lower
        if onset is QTTargetOnsetType.OPEN_THROUGH_TARGET
        else target_lower + timedelta(minutes=5) - timedelta(milliseconds=1)
    )
    deadline = start + timedelta(minutes=40)
    feature_at = start + timedelta(minutes=5)
    forecast_at = start + timedelta(minutes=6)
    if feature_state == "unknown":
        feature_at = None
        forecast_at = None
    elif feature_state == "no_lead":
        feature_at = target_lower
        forecast_at = target_lower + timedelta(seconds=1)
    elif feature_state == "no_early_forecast":
        forecast_at = target_lower + timedelta(seconds=1)
    fill_at = target_lower + timedelta(seconds=1) if late_fill else start + timedelta(minutes=8)
    fill_values: dict[str, object] = {}
    if warning and execution is QTOnsetExecutionStatus.COMPLETE_FILLED:
        fill_values = {
            "entry_fill_available_at": fill_at,
            "entry_low_quality": eq,
            "entry_unit_value": entry_unit_value,
            "maximum_entry_unit_cost": max_unit_cost,
            "filled_quantity": Decimal("1"),
            "rounded_quantity": Decimal("1"),
            "fee_rounding_provenance_id": f"fee-round-{episode_id}",
            "entry_evidence_q_episode_id": episode_id,
            "entry_evidence_horizon_name": horizon,
            "entry_evidence_tau_id": tau_id,
            "entry_source_row_id": f"row-{episode_id}",
            "entry_replay_id": f"replay-{episode_id}",
            "entry_order_side": "BUY",
            "entry_fill_complete": True,
            "entry_fee_complete": True,
        }
    return QTOnsetEpisode(
        q_episode_id=episode_id,
        horizon_name=horizon,
        tau_id=tau_id,
        episode_start_feature_as_of=start,
        outcome_state=QTOutcomeState.EARLY_TARGET,
        target_touch_lower_bound_at=target_lower,
        target_touch_upper_bound_at=target_upper,
        target_window_deadline_at=deadline,
        first_feature_available_at=feature_at,
        first_forecast_available_at=forecast_at,
        first_definitely_early_warning_available_at=(
            start + timedelta(minutes=7) if warning else None
        ),
        execution_status=execution if warning else None,
        **fill_values,
    )


def _candidate_episodes(
    candidate_id: str,
    *,
    dropped_warnings: int = 0,
    fill_eq: Decimal = Decimal("0.20"),
    mixed_execution: bool = False,
    edge_cases: bool = False,
    extra_variant: bool = False,
) -> tuple[QTOnsetEpisode, ...]:
    episodes: list[QTOnsetEpisode] = []
    onset_types = (
        QTTargetOnsetType.OPEN_THROUGH_TARGET,
        QTTargetOnsetType.INTRABAR_TARGET_TOUCH,
    )
    for onset in onset_types:
        onset_drop_count = dropped_warnings
        if (
            candidate_id == "onset-heterogeneity"
            and onset is QTTargetOnsetType.INTRABAR_TARGET_TOUCH
        ):
            onset_drop_count += 10
        for index in range(50):
            event_id = f"{candidate_id}-{onset.value}-{index:03d}"
            warning = index >= onset_drop_count
            execution = QTOnsetExecutionStatus.COMPLETE_FILLED if warning else None
            feature_state = "early"
            eq = fill_eq
            entry_unit_value = Decimal("100")
            max_unit_cost = Decimal("100")
            late_fill = False
            if mixed_execution:
                if index == 0:
                    warning, execution, feature_state = False, None, "unknown"
                elif index == 1:
                    warning, execution, feature_state = False, None, "no_lead"
                elif index == 2:
                    warning, execution, feature_state = False, None, "no_early_forecast"
                elif index == 3:
                    execution = QTOnsetExecutionStatus.UNKNOWN
                elif index == 4:
                    execution = QTOnsetExecutionStatus.UNFILLED
                elif index == 5:
                    eq = Decimal("0.40")
                elif index == 6:
                    execution = QTOnsetExecutionStatus.UNFILLED
                elif index >= 7:
                    warning, execution = False, None
            if edge_cases:
                if index == 0:
                    eq = EQ_LOWER_THIRD
                elif index == 1:
                    entry_unit_value = Decimal("100.01")
                elif index == 2:
                    late_fill = True
            episodes.append(
                _episode(
                    event_id,
                    index,
                    onset,
                    warning=warning,
                    execution=execution,
                    feature_state=feature_state,
                    eq=eq,
                    entry_unit_value=entry_unit_value,
                    max_unit_cost=max_unit_cost,
                    late_fill=late_fill,
                )
            )
            if extra_variant:
                variant_id = f"{candidate_id}-{onset.value}-{index:03d}"
                episodes.append(
                    _episode(
                        variant_id,
                        index,
                        onset,
                        warning=warning,
                        execution=execution,
                        feature_state=feature_state,
                        eq=eq,
                        entry_unit_value=entry_unit_value,
                        max_unit_cost=max_unit_cost,
                        late_fill=late_fill,
                        horizon="4h",
                        tau_id="fixed_30m",
                    )
                )
    return tuple(episodes)


def _frontier(
    candidate_id: str,
    *,
    dropped_warnings: int = 0,
    fill_eq: Decimal = Decimal("0.20"),
    mixed_execution: bool = False,
    edge_cases: bool = False,
    extra_variant: bool = False,
    family: FamilyFalseAlertEvidence | None = None,
) -> CandidateQualityFrontier:
    episodes = _candidate_episodes(
        candidate_id,
        dropped_warnings=dropped_warnings,
        fill_eq=fill_eq,
        mixed_execution=mixed_execution,
        edge_cases=edge_cases,
        extra_variant=extra_variant,
    )
    report = summarize_qt_onset_observability(
        episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
    )
    complete_events = [
        item
        for item in episodes
        if item.execution_status is QTOnsetExecutionStatus.COMPLETE_FILLED
    ]
    after_cost = tuple(
        AfterCostOutcome(
            item.q_episode_id,
            f"after-cost-{item.q_episode_id}",
            Decimal("0.02"),
            f"cost-proof-{item.q_episode_id}",
            entry_cost_complete=True,
            exit_cost_complete=True,
            fee_rounding_complete=True,
        )
        for item in complete_events
    )
    return build_candidate_quality_frontier(
        candidate_id=candidate_id,
        population_fingerprint=POPULATION,
        onset_report=report,
        family_false_alert=family or _family_evidence(),
        after_cost_outcomes=after_cost,
    )


def _provenance(*candidate_ids: str) -> TrialSplitProvenance:
    return TrialSplitProvenance(
        verification_status="VERIFIED",
        evidence_origin="SYNTHETIC_FIXTURE",
        trial_ledger_manifest_id="synthetic-trial-ledger-v1",
        partition_manifest_id="synthetic-three-way-split-v1",
        selection_partition="threshold_fit",
        population_fingerprint=POPULATION,
        candidate_trial_ids=tuple(
            (candidate_id, f"trial-{candidate_id}") for candidate_id in candidate_ids
        ),
        validation_audit_state="UNOPENED",
        temporal_test_state="SEALED",
    )


def test_warning_and_actionability_are_distinct_and_frontier_counts_reconcile() -> None:
    frontier = _frontier("mixed", mixed_execution=True)
    metrics = frontier.metrics

    assert metrics.definite_early_episode_count == 100
    assert metrics.opportunity_unknown_episode_count == 2
    assert metrics.no_definite_lead_window_count == 2
    assert metrics.definite_lead_no_early_forecast_count == 88
    assert metrics.execution_unknown_episode_count == 2
    assert metrics.warning_only_episode_count == 4
    assert metrics.filled_not_actionable_episode_count == 2
    assert metrics.actionable_entry_count == 0
    assert metrics.definitely_early_warning_count == 8
    assert metrics.definitely_early_warning_count == (
        metrics.execution_unknown_episode_count
        + metrics.warning_only_episode_count
        + metrics.filled_not_actionable_episode_count
        + metrics.actionable_entry_count
    )
    assert sum(
        sum(counts.values()) for counts in metrics.onset_decomposition.values()
    ) == metrics.definite_early_episode_count



def test_onset_strata_keep_distinct_warning_actionability_and_eq_metrics() -> None:
    frontier = _frontier("onset-heterogeneity")
    open_through = frontier.metrics.onset_metrics["open_through_target"]
    intrabar = frontier.metrics.onset_metrics["intrabar_target_touch"]

    assert open_through.target_episode_count == intrabar.target_episode_count == 50
    assert open_through.definitely_early_warning_recall == Decimal("1")
    assert intrabar.definitely_early_warning_recall == Decimal("0.8")
    assert open_through.actionable_entry_recall == Decimal("1")
    assert intrabar.actionable_entry_recall == Decimal("0.8")
    assert open_through.complete_fill_eq_p50 == intrabar.complete_fill_eq_p50
    assert frontier.metrics.definitely_early_warning_recall == Decimal("0.9")


def test_two_point_non_inferiority_selects_actionability_but_warning_first_selects_recall() -> None:
    high_recall = _frontier("high-recall", fill_eq=Decimal("0.40"))
    near_recall = _frontier("near-recall", dropped_warnings=1)
    provenance = _provenance("high-recall", "near-recall")

    assert high_recall.metrics.definitely_early_warning_recall == Decimal("1")
    assert near_recall.metrics.definitely_early_warning_recall == Decimal("0.98")
    assert high_recall.metrics.actionable_entry_recall == Decimal("0")
    assert near_recall.metrics.actionable_entry_recall == Decimal("0.98")

    mission = select_mission_constrained_candidate(
        (high_recall, near_recall),
        provenance=provenance,
    )
    warning_first = select_warning_first_candidate(
        (high_recall, near_recall),
        provenance=provenance,
    )

    assert mission.status is SelectionStatus.SELECTED
    assert mission.selected_candidate_id == "near-recall"
    assert set(mission.eligible_candidate_ids) == {"high-recall", "near-recall"}
    assert warning_first.selected_candidate_id == "high-recall"


def test_warning_recall_drop_beyond_two_percentage_points_is_not_non_inferior() -> None:
    high_recall = _frontier("high-recall", fill_eq=Decimal("0.40"))
    outside_margin = _frontier("outside-margin", dropped_warnings=2)
    provenance = _provenance("high-recall", "outside-margin")

    assert outside_margin.metrics.definitely_early_warning_recall == Decimal("0.96")
    result = select_mission_constrained_candidate(
        (high_recall, outside_margin),
        provenance=provenance,
    )

    assert result.selected_candidate_id == "high-recall"
    assert result.eligible_candidate_ids == ("high-recall",)


def test_pareto_dominance_requires_no_worse_metrics_and_one_strict_improvement() -> None:
    weaker = _frontier("weaker", fill_eq=Decimal("0.40"))
    stronger = _frontier("stronger", fill_eq=Decimal("0.20"))
    provenance = _provenance("weaker", "stronger")

    assert dominates_quality_frontier(
        stronger, weaker, provenance=provenance
    )
    assert not dominates_quality_frontier(
        weaker, stronger, provenance=provenance
    )
    assert not dominates_quality_frontier(
        stronger, stronger, provenance=provenance
    )


@pytest.mark.parametrize(
    ("provenance", "reason"),
    [
        (None, "verified_trial_split_provenance_required"),
        (
            TrialSplitProvenance(
                verification_status="UNVERIFIED",
                evidence_origin="SYNTHETIC_FIXTURE",
                trial_ledger_manifest_id="ledger",
                partition_manifest_id="split",
                selection_partition="threshold_fit",
                population_fingerprint=POPULATION,
                candidate_trial_ids=(("one", "trial-one"),),
                validation_audit_state="UNOPENED",
                temporal_test_state="SEALED",
            ),
            "verified_trial_split_provenance_required",
        ),
    ],
)
def test_selection_refuses_missing_or_unverified_trial_provenance(
    provenance: TrialSplitProvenance | None,
    reason: str,
) -> None:
    candidate = _frontier("one")
    with pytest.raises(SelectionBlocked, match=reason):
        select_mission_constrained_candidate((candidate,), provenance=provenance)


def test_selection_rejects_market_origin_and_validation_or_test_exposure() -> None:
    candidate = _frontier("one")
    base = _provenance("one")
    for blocked in (
        replace(base, evidence_origin="MARKET"),
        replace(base, validation_audit_state="CONSUMED"),
        replace(base, temporal_test_state="OPENED"),
    ):
        with pytest.raises(SelectionBlocked):
            select_warning_first_candidate((candidate,), provenance=blocked)


def test_calibration_fit_is_not_accepted_as_the_threshold_selection_partition() -> None:
    candidate = _frontier("one")
    provenance = replace(_provenance("one"), selection_partition="calibration_fit")
    with pytest.raises(SelectionBlocked, match="threshold_fit"):
        select_mission_constrained_candidate((candidate,), provenance=provenance)


def test_provisional_family_upper_remains_not_evaluable_even_when_numeric_bound_exists() -> None:
    provisional = _family_evidence(status=UncertaintyStatus.PROVISIONAL)
    candidate = _frontier("provisional", family=provisional)

    assert candidate.family_budget_status is FamilyBudgetStatus.NOT_EVALUABLE
    result = select_mission_constrained_candidate(
        (candidate,),
        provenance=_provenance("provisional"),
    )
    assert result.status is SelectionStatus.NOT_EVALUABLE
    assert result.selected_candidate_id is None


def test_over_budget_validated_family_bound_produces_no_feasible_candidate() -> None:
    over_budget = replace(
        _family_evidence(),
        false_alert_rate_upper_95=Decimal("0.11"),
    )
    candidate = _frontier("over-budget", family=over_budget)

    assert candidate.family_budget_status is FamilyBudgetStatus.FAIL
    result = select_warning_first_candidate(
        (candidate,),
        provenance=_provenance("over-budget"),
    )
    assert result.status is SelectionStatus.NO_FEASIBLE_CANDIDATE


def test_false_alert_rate_uses_unique_family_episode_union_not_cell_sum() -> None:
    evidence = _family_evidence()

    assert evidence.unique_false_q_episode_count == 1
    assert evidence.per_cell_false_alert_count == 28
    assert evidence.duplicate_false_cell_alerts_suppressed == 27
    assert evidence.point_false_episodes_per_day == Decimal(1) / Decimal(70)
    assert evidence.budget_status is FamilyBudgetStatus.PASS


def test_complete_fill_boundary_keeps_all_fills_but_requires_strict_gates() -> None:
    candidate = _frontier("edges", edge_cases=True)
    metrics = candidate.metrics

    assert metrics.definite_early_episode_count == 100
    assert metrics.definitely_early_warning_count == 100
    assert metrics.complete_fill_count == 100
    assert metrics.actionable_entry_count == 94
    assert set(metrics.onset_metrics) == {
        "open_through_target", "intrabar_target_touch"
    }
    assert all(
        item.target_episode_count == 50
        and item.definite_early_episode_count == 50
        and item.definitely_early_warning_recall == Decimal("1")
        and item.complete_fill_count == 50
        for item in metrics.onset_metrics.values()
    )
    assert metrics.actionable_entry_recall == Decimal("0.94")
    assert metrics.cost_complete_fill_coverage_among_warnings == Decimal("1")


def test_scorecard_refuses_to_pool_distinct_horizon_tau_cells() -> None:
    report = summarize_qt_onset_observability(
        _candidate_episodes("multi-cell", extra_variant=True),
        complete_eligible_utc_days=COMPLETE_DAYS,
    )
    with pytest.raises(ScorecardError, match="one_exact_h_tau"):
        build_candidate_quality_frontier(
            candidate_id="multi-cell",
            population_fingerprint=POPULATION,
            onset_report=report,
            family_false_alert=_family_evidence(),
        )


def test_after_cost_evidence_rejects_duplicate_physical_episode_or_replay_ids() -> None:
    duplicate = (
        AfterCostOutcome(
            "episode", "replay-a", Decimal("0.01"), "cost-a", True, True, True
        ),
        AfterCostOutcome(
            "episode", "replay-b", Decimal("0.02"), "cost-b", True, True, True
        ),
    )
    with pytest.raises(ScorecardError, match="unique_by_episode"):
        build_candidate_quality_frontier(
            candidate_id="duplicate",
            population_fingerprint=POPULATION,
            onset_report=summarize_qt_onset_observability(
                _candidate_episodes("duplicate"),
                complete_eligible_utc_days=COMPLETE_DAYS,
            ),
            family_false_alert=_family_evidence(),
            after_cost_outcomes=duplicate,
        )



def test_family_day_denominator_must_match_the_exact_onset_cohort_days() -> None:
    episodes = _candidate_episodes("day-mismatch")
    report = summarize_qt_onset_observability(
        episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
    )
    mismatched_family = replace(
        _family_evidence(),
        complete_eligible_utc_day_count=69,
    )
    with pytest.raises(ScorecardError, match="days_must_match"):
        build_candidate_quality_frontier(
            candidate_id="day-mismatch",
            population_fingerprint=POPULATION,
            onset_report=report,
            family_false_alert=mismatched_family,
        )


def test_after_cost_outcome_rejects_incomplete_fee_or_exit_cost_evidence() -> None:
    with pytest.raises(ScorecardError, match="complete_entry_exit_and_fee"):
        AfterCostOutcome(
            "episode",
            "replay",
            Decimal("0.01"),
            "cost-proof",
            entry_cost_complete=True,
            exit_cost_complete=False,
            fee_rounding_complete=True,
        )


def test_candidate_frontiers_must_share_the_exact_population_fingerprint() -> None:
    first = _frontier("first")
    second = replace(
        _frontier("second"),
        population_fingerprint="different-population",
    )
    with pytest.raises(SelectionBlocked, match="same_exact_population"):
        select_mission_constrained_candidate(
            (first, second),
            provenance=_provenance("first", "second"),
        )



def test_trial_ids_must_be_distinct_across_candidates() -> None:
    first = _frontier("first")
    second = _frontier("second")
    provenance = replace(
        _provenance("first", "second"),
        candidate_trial_ids=(
            ("first", "same-trial"),
            ("second", "same-trial"),
        ),
    )
    with pytest.raises(SelectionBlocked, match="candidate_trial_ids_must_be_distinct"):
        select_mission_constrained_candidate((first, second), provenance=provenance)


def test_insufficient_onset_support_is_not_recovered_by_combining_onset_types() -> None:
    episodes = _candidate_episodes("under-supported")[:10]
    report = summarize_qt_onset_observability(
        episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
    )
    candidate = build_candidate_quality_frontier(
        candidate_id="under-supported",
        population_fingerprint=POPULATION,
        onset_report=report,
        family_false_alert=_family_evidence(),
    )

    assert candidate.metrics.support_status is ScorecardSupportStatus.NOT_EVALUABLE
    assert candidate.metrics.definitely_early_warning_recall is None
    assert set(candidate.metrics.onset_support.values()) == {
        ScorecardSupportStatus.NOT_EVALUABLE
    }
