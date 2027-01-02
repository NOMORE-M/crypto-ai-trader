from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from crypto_trader.q_t_labels import QTOutcomeState
from crypto_trader.q_t_onset_observability import (
    QTOnsetEpisode,
    QTOnsetExecutionStatus,
    QTOnsetSupportStatus,
    QTTargetOnsetType,
    summarize_qt_onset_observability,
)
from crypto_trader.q_t_trial_ledger import (
    TRIAL_PARTITIONS,
    HoldoutAccess,
    TrialLedger,
    TrialLedgerError,
    TrialOutcome,
    TrialPartition,
    TrialRegistration,
    ValidationAccess,
    record_trial_outcome,
    register_trial,
    registration_fingerprint,
)
from crypto_trader.research.buy_pressure_response_diagnostic import (
    BuyPressureResponseEvidence,
    BuyPressureStatus,
    calculate_buy_pressure_response,
)
from crypto_trader.research.qt_actionability_scorecard import (
    AfterCostOutcome,
    CandidateQualityFrontier,
    CompleteFillIntentEvidence,
    FamilyBudgetStatus,
    FamilyFalseAlertEvidence,
    FirstWarningEvidence,
    FirstWarningState,
    IntentEvidenceStatus,
    PairedLeadEpisodeEvidence,
    PairedLeadStatus,
    ScorecardError,
    ScorecardSupportStatus,
    SelectionBlocked,
    SelectionStatus,
    TrialSplitProvenance,
    UncertaintyStatus,
    bind_candidate_frontier_to_trial,
    build_candidate_quality_frontier,
    dominates_quality_frontier,
    identify_paired_minimum_lead_cohort,
    paired_minimum_lead_identification,
    select_mission_constrained_candidate,
    select_warning_first_candidate,
)

BASE_DAY = date(2026, 3, 16)
COMPLETE_DAYS = tuple(BASE_DAY + timedelta(days=index) for index in range(70))
POPULATION = "synthetic-shared-physical-q-population-v1"
EQ_LOWER_THIRD = Decimal(1) / Decimal(3)
TRIAL_PREREGISTERED_AT = datetime(2026, 1, 1, tzinfo=UTC)
TRIAL_OUTCOME_AT = datetime(2026, 12, 28, 1, tzinfo=UTC)
TRIAL_PARTITION_DAYS = tuple(
    date(2026, 1, 5) + timedelta(days=7 * index) for index in range(6)
)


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
    fill_at = (
        target_lower + timedelta(seconds=1)
        if late_fill
        else start + timedelta(minutes=8)
    )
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



def _intent_evidence(
    episodes: tuple[QTOnsetEpisode, ...],
    *,
    unknown_episode_ids: frozenset[str] = frozenset(),
    expired_episode_ids: frozenset[str] = frozenset(),
    late_slice_episode_ids: frozenset[str] = frozenset(),
) -> tuple[CompleteFillIntentEvidence, ...]:
    """Build fully synthetic order-intent records for every complete fill."""
    records: list[CompleteFillIntentEvidence] = []
    for episode in episodes:
        if episode.execution_status is not QTOnsetExecutionStatus.COMPLETE_FILLED:
            continue
        assert episode.entry_fill_available_at is not None
        assert episode.first_forecast_available_at is not None
        assert episode.first_definitely_early_warning_available_at is not None
        assert episode.target_touch_lower_bound_at is not None
        assert episode.target_touch_upper_bound_at is not None
        assert episode.entry_low_quality is not None
        assert episode.entry_unit_value is not None
        assert episode.maximum_entry_unit_cost is not None
        assert episode.filled_quantity is not None
        assert episode.rounded_quantity is not None
        assert episode.fee_rounding_provenance_id is not None
        assert episode.entry_source_row_id is not None
        assert episode.entry_replay_id is not None

        fill_slices = (episode.entry_fill_available_at,)
        if episode.q_episode_id in late_slice_episode_ids:
            fill_slices = (
                episode.entry_fill_available_at,
                episode.target_touch_lower_bound_at + timedelta(seconds=1),
            )
        is_unknown = episode.q_episode_id in unknown_episode_ids
        is_expired = episode.q_episode_id in expired_episode_ids
        intent_created = (
            None
            if is_unknown
            else episode.first_definitely_early_warning_available_at
            + timedelta(seconds=1)
        )
        submitted = None
        if not is_unknown:
            assert intent_created is not None
            submitted = intent_created + timedelta(seconds=1)
        expires = (
            None
            if is_unknown
            else (
                episode.entry_fill_available_at - timedelta(seconds=1)
                if is_expired
                else max(fill_slices) + timedelta(minutes=1)
            )
        )
        records.append(
            CompleteFillIntentEvidence(
                q_episode_id=episode.q_episode_id,
                horizon_name=episode.horizon_name,
                tau_id=episode.tau_id,
                onset_type=(
                    QTTargetOnsetType.OPEN_THROUGH_TARGET
                    if episode.target_touch_upper_bound_at
                    == episode.target_touch_lower_bound_at
                    else QTTargetOnsetType.INTRABAR_TARGET_TOUCH
                ),
                intent_evidence_status=(
                    IntentEvidenceStatus.UNKNOWN
                    if is_unknown
                    else IntentEvidenceStatus.VERIFIED
                ),
                warning_id=None if is_unknown else f"warning-{episode.q_episode_id}",
                forecast_available_at=episode.first_forecast_available_at,
                warning_available_at=(
                    episode.first_definitely_early_warning_available_at
                ),
                intent_created_at=intent_created,
                intent_expires_at=expires,
                order_submitted_at=submitted,
                target_touch_lower_bound_at=episode.target_touch_lower_bound_at,
                target_touch_upper_bound_at=episode.target_touch_upper_bound_at,
                fill_slice_available_at=fill_slices,
                entry_low_quality=episode.entry_low_quality,
                entry_unit_value=episode.entry_unit_value,
                maximum_entry_unit_cost=episode.maximum_entry_unit_cost,
                filled_quantity=episode.filled_quantity,
                rounded_quantity=episode.rounded_quantity,
                entry_fill_complete=episode.entry_fill_complete is True,
                entry_fee_complete=episode.entry_fee_complete is True,
                entry_order_side=episode.entry_order_side or "",
                fee_rounding_provenance_id=episode.fee_rounding_provenance_id,
                source_row_id=episode.entry_source_row_id,
                replay_id=episode.entry_replay_id,
            )
        )
    return tuple(records)

def _scorecard_trial_partitions(
    *,
    row_suffix: str = "shared",
    manifest_suffix: str = "shared",
) -> tuple[TrialPartition, ...]:
    partitions: list[TrialPartition] = []
    for index, name in enumerate(TRIAL_PARTITIONS):
        day = TRIAL_PARTITION_DAYS[index]
        start = datetime.combine(day, time.min, tzinfo=UTC)
        partitions.append(
            TrialPartition(
                name=name,  # type: ignore[arg-type]
                manifest_id=f"scorecard-{manifest_suffix}-{name}",
                row_ids=(f"scorecard-{name}-row-{row_suffix}",),
                episode_ids=(f"scorecard-{name}-episode-{row_suffix}",),
                utc_days=(day,),
                iso_weeks=((day.isocalendar().year, day.isocalendar().week),),
                start_at=start,
                end_at=start + timedelta(hours=12),
                point_in_time_input_fingerprint=f"scorecard-input-{name}-{row_suffix}",
            )
        )
    return tuple(partitions)


def _scorecard_trial_registration(
    candidate_id: str,
    *,
    trial_id: str | None = None,
    **overrides: object,
) -> TrialRegistration:
    values: dict[str, object] = {
        "study_id": "synthetic-scorecard-ledger-v1",
        "trial_id": trial_id or f"trial-{candidate_id}",
        "issue_number": 487,
        "issue_url": "https://github.com/NOMORE-M/crypto-ai-trader/issues/487",
        "owner_lane": "W1",
        "candidate_id": candidate_id,
        "parameterisation_id": f"{candidate_id}-v1",
        "trial_kind": "ABLATION",
        "registration_basis": "PROSPECTIVE_PRE_REGISTERED",
        "preregistered_at": TRIAL_PREREGISTERED_AT,
        "candidate_formula_version": "synthetic-scorecard-v1",
        "model_form": "synthetic-four-state-model",
        "feature_set": ("synthetic-scorecard-fixture",),
        "horizon_tau_scope": "exact-1h-fixed-45m",
        "horizon_tau_cells": (("1h", "fixed_45m"),),
        "event_population_id": "synthetic-eligible-physical-q-population-v1",
        "event_population_fingerprint": POPULATION,
        "label_version": "synthetic-q-t-label-v1",
        "label_config_fingerprint": "synthetic-label-contract-sha256",
        "primary_metric": "family-budget-then-warning-and-actionability",
        "false_alert_budget_per_day": Decimal("0.1"),
        "false_alert_unit": "unique_q_episode_id_per_complete_eligible_cohort_utc_day",
        "comparator_ids": ("synthetic-baseline",),
        "intended_subgroups": ("synthetic-horizon", "synthetic-tau"),
        "expected_direction": "preserve-warning-recall-and-improve-actionability",
        "falsification_conditions": ("synthetic-contract-regression",),
        "selection_rule": "mission-constrained-warning-recall-noninferiority-v1",
        "entry_gate": "frozen-eq-and-all-in-buy-cap",
        "model_artifact_id": None,
        "model_version": None,
        "training_data_cutoff": None,
        "feature_transform_fingerprint": "synthetic-feature-transform-sha256",
        "calibration_method": "none",
        "class_support_policy_id": "synthetic-support-contract-v1",
        "report_template_id": "q-t-trial-scorecard-v1",
        "calibrator_artifact_id": None,
        "partitions": _scorecard_trial_partitions(),
        "dependence_group_id": "synthetic-shared-q-episode-family-v1",
    }
    values.update(overrides)
    return TrialRegistration(**values)  # type: ignore[arg-type]


def _frontier(
    candidate_id: str,
    *,
    dropped_warnings: int = 0,
    fill_eq: Decimal = Decimal("0.20"),
    mixed_execution: bool = False,
    edge_cases: bool = False,
    extra_variant: bool = False,
    family: FamilyFalseAlertEvidence | None = None,
    unknown_intent_ids: frozenset[str] = frozenset(),
    expired_intent_ids: frozenset[str] = frozenset(),
    late_slice_ids: frozenset[str] = frozenset(),
    registration_overrides: dict[str, object] | None = None,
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
    intent_evidence = _intent_evidence(
        episodes,
        unknown_episode_ids=unknown_intent_ids,
        expired_episode_ids=expired_intent_ids,
        late_slice_episode_ids=late_slice_ids,
    )
    intent_by_episode = {
        value.q_episode_id: value for value in intent_evidence
    }
    after_cost = tuple(
        AfterCostOutcome(
            item.q_episode_id,
            intent_by_episode[item.q_episode_id].replay_id,
            Decimal("0.02"),
            f"cost-proof-{item.q_episode_id}",
            entry_cost_complete=True,
            exit_cost_complete=True,
            fee_rounding_complete=True,
        )
        for item in complete_events
        if intent_by_episode[item.q_episode_id].intent_is_valid
    )
    frontier = build_candidate_quality_frontier(
        candidate_id=candidate_id,
        population_fingerprint=POPULATION,
        onset_report=report,
        onset_episodes=episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
        family_false_alert=family or _family_evidence(),
        complete_fill_intent_evidence=intent_evidence,
        after_cost_outcomes=after_cost,
    )
    registration = _scorecard_trial_registration(
        candidate_id, **(registration_overrides or {})
    )
    return bind_candidate_frontier_to_trial(
        frontier,
        TrialLedger(study_id=registration.study_id, registrations=(registration,)),
        registration.trial_id,
    )


def _provenance(
    *candidate_ids: str,
    dispositions: dict[str, str] | None = None,
    evidence_origins: dict[str, str] | None = None,
    registration_overrides: dict[str, dict[str, object]] | None = None,
    omitted_outcomes: frozenset[str] = frozenset(),
    ledger_overrides: dict[str, object] | None = None,
) -> TrialSplitProvenance:
    ledger = TrialLedger()
    registrations: list[TrialRegistration] = []
    for candidate_id in candidate_ids:
        overrides = (registration_overrides or {}).get(candidate_id, {})
        registration = _scorecard_trial_registration(candidate_id, **overrides)
        registrations.append(registration)
        ledger = register_trial(ledger, registration)
    for index, registration in enumerate(registrations):
        if registration.candidate_id in omitted_outcomes:
            continue
        disposition = (dispositions or {}).get(registration.candidate_id, "COMPLETED")
        ledger = record_trial_outcome(
            ledger,
            TrialOutcome(
                trial_id=registration.trial_id,
                disposition=disposition,  # type: ignore[arg-type]
                recorded_at=TRIAL_OUTCOME_AT + timedelta(seconds=index),
                summary="Synthetic ledger fixture only; not market evidence.",
                evidence_ref=f"synthetic-result-{registration.trial_id}",
                result_manifest_id=f"synthetic-result-manifest-{registration.trial_id}",
                metric_summary_fingerprint=f"synthetic-metric-fingerprint-{registration.trial_id}",
                evidence_origin=(evidence_origins or {}).get(
                    registration.candidate_id, "SYNTHETIC_FIXTURE"
                ),  # type: ignore[arg-type]
            ),
        )
    if ledger_overrides:
        ledger = replace(ledger, **ledger_overrides)
    return TrialSplitProvenance(
        ledger=ledger,
        frozen_baseline_candidate_id=candidate_ids[0],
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


def test_mission_policy_rejects_any_warning_recall_loss_vs_frozen_baseline() -> None:
    baseline = _frontier("frozen-baseline", fill_eq=Decimal("0.40"))
    higher_actionability = _frontier("lower-warning-recall", dropped_warnings=1)
    provenance = _provenance("frozen-baseline", "lower-warning-recall")

    assert baseline.metrics.definitely_early_warning_recall == Decimal("1")
    assert (
        higher_actionability.metrics.definitely_early_warning_recall
        == Decimal("0.98")
    )
    assert higher_actionability.metrics.actionable_entry_recall == Decimal("0.98")

    result = select_mission_constrained_candidate(
        (baseline, higher_actionability),
        provenance=provenance,
    )
    assert result.status is SelectionStatus.SELECTED
    assert result.selected_candidate_id == "frozen-baseline"
    assert result.eligible_candidate_ids == ("frozen-baseline",)


def test_mission_policy_maximizes_actionability_without_losing_baseline_warning_recall(
) -> None:
    baseline = _frontier("frozen-baseline", fill_eq=Decimal("0.40"))
    equal_warning_recall = _frontier("equal-warning-better-entry")
    provenance = _provenance("frozen-baseline", "equal-warning-better-entry")

    result = select_mission_constrained_candidate(
        (baseline, equal_warning_recall),
        provenance=provenance,
    )
    assert equal_warning_recall.metrics.definitely_early_warning_recall == Decimal("1")
    assert result.selected_candidate_id == "equal-warning-better-entry"
    assert set(result.eligible_candidate_ids) == {
        "frozen-baseline",
        "equal-warning-better-entry",
    }



def test_mission_policy_uses_minimum_lead_curve_after_equal_primary_metrics() -> None:
    worse_curve = _frontier("a-worse-lead-curve")
    better_curve = _frontier("z-better-lead-curve")
    worse_metrics = replace(
        worse_curve.metrics,
        warning_recall_by_minimum_lead={
            "0m": Decimal("1.00"),
            "5m": Decimal("0.80"),
            "10m": Decimal("0.70"),
            "15m": Decimal("0.60"),
            "30m": Decimal("0.50"),
        },
    )
    better_metrics = replace(
        better_curve.metrics,
        warning_recall_by_minimum_lead={
            "0m": Decimal("1.00"),
            "5m": Decimal("0.90"),
            "10m": Decimal("0.80"),
            "15m": Decimal("0.70"),
            "30m": Decimal("0.60"),
        },
    )
    candidates = (
        replace(worse_curve, metrics=worse_metrics),
        replace(better_curve, metrics=better_metrics),
    )

    result = select_mission_constrained_candidate(
        candidates,
        provenance=_provenance("a-worse-lead-curve", "z-better-lead-curve"),
    )

    assert result.status is SelectionStatus.SELECTED
    assert result.selected_candidate_id == "z-better-lead-curve"


def test_warning_first_sensitivity_prefers_warning_recall_over_actionability() -> None:
    lower_recall_baseline = _frontier(
        "frozen-baseline", dropped_warnings=1
    )
    higher_warning_lower_actionability = _frontier(
        "warning-first", fill_eq=Decimal("0.40")
    )
    provenance = _provenance(
        "frozen-baseline", "warning-first"
    )

    mission = select_mission_constrained_candidate(
        (lower_recall_baseline, higher_warning_lower_actionability),
        provenance=provenance,
    )
    warning_first = select_warning_first_candidate(
        (lower_recall_baseline, higher_warning_lower_actionability),
        provenance=provenance,
    )

    assert mission.selected_candidate_id == "frozen-baseline"
    assert warning_first.selected_candidate_id == "warning-first"


def test_frozen_baseline_id_must_name_a_candidate_in_the_trial_set() -> None:
    candidate = _frontier("only-candidate")
    provenance = replace(
        _provenance("only-candidate"),
        frozen_baseline_candidate_id="missing-candidate",
    )
    with pytest.raises(
        SelectionBlocked,
        match="frozen_baseline_candidate_must_be_in_trial_comparison",
    ):
        select_mission_constrained_candidate((candidate,), provenance=provenance)


def test_warning_recall_curve_uses_conservative_lead_lower_bound() -> None:
    candidate = _frontier("lead-curve")

    expected = {
        "0m": Decimal("1"),
        "5m": Decimal("1"),
        "10m": Decimal("1"),
        "15m": Decimal("0"),
        "30m": Decimal("0"),
    }
    assert candidate.metrics.warning_recall_by_minimum_lead == expected
    assert all(
        item.warning_recall_by_minimum_lead == expected
        for item in candidate.metrics.onset_metrics.values()
    )


def test_missing_intent_provenance_remains_execution_unknown() -> None:
    candidate = _frontier(
        "unknown-intent",
        unknown_intent_ids=frozenset({
            "unknown-intent-open_through_target-000",
        }),
    )
    assert candidate.metrics.intent_unknown_fill_count == 1
    assert candidate.metrics.execution_unknown_episode_count == 1
    assert candidate.metrics.actionable_entry_count == 99
    assert candidate.metrics.onset_decomposition["open_through_target"][
        "execution_unknown"
    ] == 1


def test_partial_intent_timestamps_remain_execution_unknown() -> None:
    candidate_id = "partial-intent"
    episode_id = f"{candidate_id}-open_through_target-000"
    episodes = _candidate_episodes(candidate_id)
    report = summarize_qt_onset_observability(
        episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
    )
    evidence = list(
        _intent_evidence(
            episodes,
            unknown_episode_ids=frozenset({episode_id}),
        )
    )
    unknown_index = next(
        index for index, item in enumerate(evidence)
        if item.q_episode_id == episode_id
    )
    unknown_record = evidence[unknown_index]
    assert unknown_record.warning_available_at is not None
    evidence[unknown_index] = replace(
        unknown_record,
        intent_created_at=unknown_record.warning_available_at + timedelta(seconds=1),
    )

    candidate = build_candidate_quality_frontier(
        candidate_id=candidate_id,
        population_fingerprint=POPULATION,
        onset_report=report,
        onset_episodes=episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
        family_false_alert=_family_evidence(),
        complete_fill_intent_evidence=tuple(evidence),
    )

    assert candidate.metrics.intent_unknown_fill_count == 1
    assert candidate.metrics.execution_unknown_episode_count == 1
    assert candidate.metrics.actionable_entry_count == 99


def test_expired_intent_and_late_residual_fill_are_not_actionable() -> None:
    expired_id = "expired-intent-open_through_target-000"
    late_slice_id = "expired-intent-intrabar_target_touch-000"
    candidate = _frontier(
        "expired-intent",
        expired_intent_ids=frozenset({expired_id}),
        late_slice_ids=frozenset({late_slice_id}),
    )
    assert candidate.metrics.actionable_entry_count == 98
    assert candidate.metrics.filled_not_actionable_episode_count == 2
    assert candidate.metrics.intent_expired_fill_count == 1
    assert candidate.metrics.onset_decomposition["open_through_target"][
        "early_warning_not_actionable"
    ] == 1
    assert candidate.metrics.onset_decomposition["intrabar_target_touch"][
        "early_warning_not_actionable"
    ] == 1


def test_complete_fill_requires_order_intent_evidence_for_every_fill() -> None:
    episodes = _candidate_episodes("missing-intent")
    report = summarize_qt_onset_observability(
        episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
    )
    with pytest.raises(ScorecardError, match="one_intent_record_required"):
        build_candidate_quality_frontier(
            candidate_id="missing-intent",
            population_fingerprint=POPULATION,
            onset_report=report,
            onset_episodes=episodes,
            complete_eligible_utc_days=COMPLETE_DAYS,
            family_false_alert=_family_evidence(),
        )


@pytest.mark.parametrize(
    ("field", "mutate"),
    [
        ("source_row_id", lambda item: "foreign-source-row"),
        ("replay_id", lambda item: "foreign-replay"),
        (
            "fill_slice_available_at",
            lambda item: (item.fill_slice_available_at[0] + timedelta(seconds=1),),
        ),
        (
            "forecast_available_at",
            lambda item: item.forecast_available_at + timedelta(seconds=1),
        ),
        (
            "warning_available_at",
            lambda item: item.warning_available_at + timedelta(seconds=1),
        ),
        (
            "maximum_entry_unit_cost",
            lambda item: item.maximum_entry_unit_cost + Decimal("1"),
        ),
        (
            "fee_rounding_provenance_id",
            lambda item: "foreign-fee-rounding-proof",
        ),
    ],
)
def test_complete_fill_intent_sidecar_must_match_source_episode(
    field: str,
    mutate,
) -> None:
    candidate_id = f"sidecar-mismatch-{field}"
    episodes = _candidate_episodes(candidate_id)
    report = summarize_qt_onset_observability(
        episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
    )
    evidence = list(_intent_evidence(episodes))
    evidence[0] = replace(evidence[0], **{field: mutate(evidence[0])})

    with pytest.raises(
        ScorecardError,
        match="complete_fill_intent_not_bound_to_onset_episode",
    ):
        build_candidate_quality_frontier(
            candidate_id=candidate_id,
            population_fingerprint=POPULATION,
            onset_report=report,
            onset_episodes=episodes,
            complete_eligible_utc_days=COMPLETE_DAYS,
            family_false_alert=_family_evidence(),
            complete_fill_intent_evidence=tuple(evidence),
        )


def test_pareto_dominance_requires_no_worse_metrics_and_one_strict_improvement(
) -> None:
    weaker = _frontier("weaker", fill_eq=Decimal("0.40"))
    stronger = _frontier("stronger", fill_eq=Decimal("0.20"))
    provenance = _provenance("weaker", "stronger")

    assert dominates_quality_frontier(
        stronger, weaker, provenance=provenance
    )
    assert not dominates_quality_frontier(
        weaker, stronger, provenance=provenance
    )
    equivalent = _frontier("equivalent", fill_eq=Decimal("0.20"))
    equivalent_provenance = _provenance("stronger", "equivalent")
    assert not dominates_quality_frontier(
        stronger, equivalent, provenance=equivalent_provenance
    )


@pytest.mark.parametrize(
    ("provenance", "reason"),
    [
        (None, "ledger_backed_trial_split_provenance_required"),
        (
            TrialSplitProvenance(
                ledger=TrialLedger(),
                frozen_baseline_candidate_id="one",
            ),
            "registered_trial_records_required",
        ),
    ],
)
def test_selection_refuses_missing_or_unresolved_ledger_provenance(
    provenance: TrialSplitProvenance | None,
    reason: str,
) -> None:
    candidate = _frontier("one")
    with pytest.raises(SelectionBlocked, match=reason):
        select_mission_constrained_candidate((candidate,), provenance=provenance)


def test_selection_rejects_consumed_validation_and_opened_holdouts_from_ledger_state() -> None:
    candidate = _frontier("one")
    base = _provenance("one")
    consumed = replace(
        base,
        ledger=replace(base.ledger, validation_state="CONSUMED_AS_DEVELOPMENT"),
    )
    opened_temporal = replace(
        base,
        ledger=replace(
            base.ledger,
            holdout_accesses=(
                HoldoutAccess(
                    partition="temporal_test",
                    manifest_id="scorecard-shared-temporal_test",
                    accessed_at=TRIAL_OUTCOME_AT + timedelta(hours=1),
                    evidence_ref="synthetic-opened-holdout",
                ),
            ),
        ),
    )
    opened_unseen = replace(
        base,
        ledger=replace(
            base.ledger,
            holdout_accesses=(
                HoldoutAccess(
                    partition="unseen_instrument_test",
                    manifest_id="scorecard-shared-unseen_instrument_test",
                    accessed_at=TRIAL_OUTCOME_AT + timedelta(hours=1),
                    evidence_ref="synthetic-opened-holdout",
                ),
            ),
        ),
    )
    for blocked in (consumed, opened_temporal, opened_unseen):
        with pytest.raises(SelectionBlocked):
            select_warning_first_candidate((candidate,), provenance=blocked)


def test_validation_access_record_blocks_selection_even_if_state_is_misreported_sealed() -> None:
    candidate = _frontier("one")
    base = _provenance("one")
    access = replace(
        base.ledger,
        validation_accesses=(
            ValidationAccess(
                mode="SINGLE_FINALIST_AUDIT",
                trial_ids=("trial-one",),
                manifest_id="scorecard-shared-validation_audit",
                accessed_at=TRIAL_OUTCOME_AT + timedelta(hours=1),
                evidence_ref="synthetic-validation-access",
            ),
        ),
    )
    with pytest.raises(SelectionBlocked, match="validation_audit_must_remain_sealed"):
        select_warning_first_candidate(
            (candidate,), provenance=replace(base, ledger=access)
        )


def test_probability_calibration_fit_is_not_the_threshold_selection_partition() -> None:
    candidate = _frontier("one")
    provenance = replace(
        _provenance("one"),
        selection_partition="probability_calibration_fit",  # type: ignore[arg-type]
    )
    with pytest.raises(SelectionBlocked, match="threshold_fit"):
        select_mission_constrained_candidate((candidate,), provenance=provenance)


def test_candidate_frontier_requires_a_resolved_and_matching_ledger_trial() -> None:
    candidate = _frontier("one")
    provenance = _provenance("one", "two")

    for missing in (
        replace(candidate, trial_id=None),
        replace(candidate, trial_id="unknown-trial"),
    ):
        with pytest.raises(SelectionBlocked):
            select_mission_constrained_candidate((missing,), provenance=provenance)

    other_registration = _scorecard_trial_registration("two")
    mismatched = replace(
        candidate,
        trial_id=other_registration.trial_id,
        registration_fingerprint=registration_fingerprint(other_registration),
    )
    with pytest.raises(SelectionBlocked, match="candidate_id_does_not_match_registered_trial"):
        select_mission_constrained_candidate((mismatched,), provenance=provenance)


def test_candidate_frontier_rejects_missing_or_altered_registration_fingerprint() -> None:
    candidate = _frontier("one")
    provenance = _provenance("one")
    for altered in (
        replace(candidate, registration_fingerprint=None),
        replace(candidate, registration_fingerprint="0" * 64),
    ):
        with pytest.raises(
            SelectionBlocked,
            match="candidate_registration_fingerprint_missing_or_mismatched",
        ):
            select_mission_constrained_candidate((altered,), provenance=provenance)


def test_selection_rejects_incomplete_partition_manifest_contents() -> None:
    partitions = list(_scorecard_trial_partitions())
    partitions[0] = replace(partitions[0], row_ids=())
    incomplete_partitions = tuple(partitions)
    candidate = _frontier(
        "one", registration_overrides={"partitions": incomplete_partitions}
    )
    provenance = _provenance(
        "one",
        registration_overrides={"one": {"partitions": incomplete_partitions}},
    )
    with pytest.raises(SelectionBlocked, match="each_partition_requires_rows_episodes"):
        select_mission_constrained_candidate((candidate,), provenance=provenance)


def test_trial_ledger_rejects_overlapping_partition_rows_before_selection() -> None:
    partitions = list(_scorecard_trial_partitions())
    partitions[1] = replace(partitions[1], row_ids=partitions[0].row_ids)
    with pytest.raises(TrialLedgerError, match="row_ids cannot overlap"):
        _scorecard_trial_registration("one", partitions=tuple(partitions))


def test_candidates_must_share_all_six_exact_manifests_and_input_fingerprints() -> None:
    changed = list(_scorecard_trial_partitions())
    changed[2] = replace(
        changed[2],
        manifest_id="altered-threshold-fit-manifest",
        point_in_time_input_fingerprint="altered-threshold-fit-input-sha256",
    )
    changed_partitions = tuple(changed)
    first = _frontier("first")
    second = _frontier(
        "second", registration_overrides={"partitions": changed_partitions}
    )
    provenance = _provenance(
        "first",
        "second",
        registration_overrides={
            "second": {"partitions": changed_partitions},
        },
    )
    with pytest.raises(
        SelectionBlocked,
        match="candidates_must_share_all_six_exact_partition_manifests",
    ):
        select_mission_constrained_candidate((first, second), provenance=provenance)


def test_candidate_registration_must_match_shared_population_and_label_contract() -> None:
    candidate = _frontier(
        "one", registration_overrides={"event_population_fingerprint": "altered-population"}
    )
    provenance = _provenance(
        "one",
        registration_overrides={
            "one": {"event_population_fingerprint": "altered-population"},
        },
    )
    with pytest.raises(
        SelectionBlocked,
        match="registered_population_fingerprint_or_exact_h_tau_scope_mismatch",
    ):
        select_mission_constrained_candidate((candidate,), provenance=provenance)

    first = _frontier("first")
    second = _frontier(
        "second", registration_overrides={"label_config_fingerprint": "altered-label"}
    )
    paired = _provenance(
        "first",
        "second",
        registration_overrides={
            "second": {"label_config_fingerprint": "altered-label"},
        },
    )
    with pytest.raises(
        SelectionBlocked,
        match="candidates_must_share_population_label_h_tau",
    ):
        select_mission_constrained_candidate((first, second), provenance=paired)


@pytest.mark.parametrize(
    "disposition",
    [
        "SYNTHETIC_ONLY",
        "FAILED",
        "NULL",
        "REJECTED",
        "ABANDONED",
        "DUPLICATE",
        "SUPERSEDED",
        "NOT_EVALUABLE",
    ],
)
def test_selection_rejects_every_ineligible_ledger_disposition(disposition: str) -> None:
    baseline = _frontier("baseline")
    candidate = _frontier("candidate")
    registration_overrides: dict[str, dict[str, object]] = {}
    if disposition == "DUPLICATE":
        registration_overrides["candidate"] = {
            "duplicate_of_trial_id": "trial-baseline",
        }
    elif disposition == "SUPERSEDED":
        registration_overrides["candidate"] = {
            "supersedes_trial_id": "trial-baseline",
        }
    provenance = _provenance(
        "baseline",
        "candidate",
        dispositions={"candidate": disposition},
        registration_overrides=registration_overrides,
    )
    with pytest.raises(
        SelectionBlocked,
        match="candidate_trial_outcome_must_be_completed_or_retained",
    ):
        select_mission_constrained_candidate(
            (baseline, candidate), provenance=provenance
        )


def test_retained_synthetic_ledger_outcome_remains_selection_eligible() -> None:
    candidate = _frontier("retained")
    provenance = _provenance("retained", dispositions={"retained": "RETAINED"})
    result = select_mission_constrained_candidate((candidate,), provenance=provenance)
    assert result.status is SelectionStatus.SELECTED
    assert result.selected_candidate_id == "retained"


def test_selection_remains_locked_to_synthetic_fixture_outcomes() -> None:
    candidate = _frontier("one")
    for origin in ("MARKET", "UNKNOWN"):
        provenance = _provenance("one", evidence_origins={"one": origin})
        with pytest.raises(
            SelectionBlocked,
            match="market_and_unknown_evidence_are_locked_until_separate_authorisation",
        ):
            select_mission_constrained_candidate((candidate,), provenance=provenance)


def test_selection_rejects_duplicate_registration_ids_and_duplicate_outcomes() -> None:
    candidate = _frontier("one")
    provenance = _provenance("one")
    registration = provenance.ledger.registrations[0]
    outcome = provenance.ledger.outcomes[0]

    duplicate_registration_ledger = replace(
        provenance.ledger,
        registrations=(registration, registration),
    )
    with pytest.raises(SelectionBlocked, match="duplicate_registered_trial_ids"):
        select_mission_constrained_candidate(
            (candidate,),
            provenance=replace(provenance, ledger=duplicate_registration_ledger),
        )

    duplicate_outcome_ledger = replace(
        provenance.ledger,
        outcomes=(outcome, outcome),
    )
    with pytest.raises(SelectionBlocked, match="duplicate_trial_outcomes"):
        select_mission_constrained_candidate(
            (candidate,),
            provenance=replace(provenance, ledger=duplicate_outcome_ledger),
        )


def test_selection_rejects_ledger_study_id_mismatch() -> None:
    candidate = _frontier("one")
    provenance = _provenance("one")
    wrong_study = replace(provenance.ledger, study_id="different-study")
    with pytest.raises(SelectionBlocked, match="ledger_study_id_must_match"):
        select_mission_constrained_candidate(
            (candidate,), provenance=replace(provenance, ledger=wrong_study)
        )


def test_selection_rejects_missing_outcome_and_wrong_issue_or_owner() -> None:
    candidate = _frontier("one")
    missing = _provenance("one", omitted_outcomes=frozenset({"one"}))
    with pytest.raises(
        SelectionBlocked,
        match="every_registered_trial_requires_exactly_one_recorded_outcome",
    ):
        select_mission_constrained_candidate((candidate,), provenance=missing)

    for overrides in (
        {
            "issue_number": 486,
            "issue_url": "https://github.com/NOMORE-M/crypto-ai-trader/issues/486",
        },
        {"owner_lane": "W2"},
    ):
        provenance = _provenance(
            "one", registration_overrides={"one": overrides}
        )
        with pytest.raises(
            SelectionBlocked,
            match="registered_trial_issue_or_owner_does_not_match_scorecard_487",
        ):
            select_mission_constrained_candidate((candidate,), provenance=provenance)


def test_provisional_family_upper_remains_not_evaluable_even_when_numeric_bound_exists(
) -> None:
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
    episodes = _candidate_episodes("multi-cell", extra_variant=True)
    report = summarize_qt_onset_observability(
        episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
    )
    with pytest.raises(ScorecardError, match="one_exact_h_tau"):
        build_candidate_quality_frontier(
            candidate_id="multi-cell",
            population_fingerprint=POPULATION,
            onset_report=report,
            onset_episodes=episodes,
            complete_eligible_utc_days=COMPLETE_DAYS,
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
    episodes = _candidate_episodes("duplicate")
    with pytest.raises(ScorecardError, match="unique_by_episode"):
        build_candidate_quality_frontier(
            candidate_id="duplicate",
            population_fingerprint=POPULATION,
            onset_report=summarize_qt_onset_observability(
                episodes,
                complete_eligible_utc_days=COMPLETE_DAYS,
            ),
            onset_episodes=episodes,
            complete_eligible_utc_days=COMPLETE_DAYS,
            family_false_alert=_family_evidence(),
            complete_fill_intent_evidence=_intent_evidence(episodes),
            after_cost_outcomes=duplicate,
        )



def test_after_cost_outcome_must_match_verified_intent_replay_id() -> None:
    episodes = _candidate_episodes("replay-mismatch")
    intent_evidence = _intent_evidence(episodes)
    first_intent = intent_evidence[0]
    after_cost = (
        AfterCostOutcome(
            first_intent.q_episode_id,
            "wrong-replay-id",
            Decimal("0.02"),
            "cost-proof",
            entry_cost_complete=True,
            exit_cost_complete=True,
            fee_rounding_complete=True,
        ),
    )
    with pytest.raises(
        ScorecardError,
        match="after_cost_outcome_has_expired_or_unverified_intent",
    ):
        build_candidate_quality_frontier(
            candidate_id="replay-mismatch",
            population_fingerprint=POPULATION,
            onset_report=summarize_qt_onset_observability(
                episodes,
                complete_eligible_utc_days=COMPLETE_DAYS,
            ),
            onset_episodes=episodes,
            complete_eligible_utc_days=COMPLETE_DAYS,
            family_false_alert=_family_evidence(),
            complete_fill_intent_evidence=intent_evidence,
            after_cost_outcomes=after_cost,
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
            onset_episodes=episodes,
            complete_eligible_utc_days=COMPLETE_DAYS,
            family_false_alert=mismatched_family,
            complete_fill_intent_evidence=_intent_evidence(episodes),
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
    with pytest.raises(
        SelectionBlocked,
        match="candidates_must_share_one_exact_population_and_h_tau",
    ):
        select_mission_constrained_candidate(
            (first, second),
            provenance=_provenance("first", "second"),
        )



def test_trial_ids_must_be_distinct_across_candidate_frontiers() -> None:
    first = _frontier("first")
    second = _frontier("second")
    duplicate_id = replace(second, trial_id=first.trial_id)
    with pytest.raises(SelectionBlocked, match="candidate_trial_ids_must_be_distinct"):
        select_mission_constrained_candidate(
            (first, duplicate_id), provenance=_provenance("first", "second")
        )


def test_insufficient_onset_support_is_not_recovered_by_combining_onset_types() -> None:
    all_episodes = _candidate_episodes("under-supported")
    # Retain both required onset types, but keep each stratum below its
    # independent support floor. A single-stratum report is invalid input,
    # not evidence of insufficient support across the onset decomposition.
    episodes = all_episodes[:5] + all_episodes[50:55]
    report = summarize_qt_onset_observability(
        episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
    )
    candidate = build_candidate_quality_frontier(
        candidate_id="under-supported",
        population_fingerprint=POPULATION,
        onset_report=report,
        onset_episodes=episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
        family_false_alert=_family_evidence(),
        complete_fill_intent_evidence=_intent_evidence(episodes),
    )

    assert all(
        not stratum.warning_lead_seconds
        and stratum.warning_lead_p50_seconds is None
        and stratum.warning_lead_p75_seconds is None
        and stratum.warning_lead_p90_seconds is None
        for stratum in report.strata
    )
    assert candidate.metrics.support_status is ScorecardSupportStatus.NOT_EVALUABLE
    assert candidate.metrics.definitely_early_warning_recall is None
    assert candidate.metrics.warning_lead_p50_seconds is None
    assert all(
        value is None
        for value in candidate.metrics.warning_recall_by_minimum_lead.values()
    )
    assert set(candidate.metrics.onset_support.values()) == {
        ScorecardSupportStatus.NOT_EVALUABLE
    }


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        (
            "definitely_early_warning_recall",
            Decimal("0.5"),
            "not_evaluable_onset_must_hide_recall_metrics",
        ),
        (
            "actionable_entry_recall",
            Decimal("0.5"),
            "not_evaluable_onset_must_hide_recall_metrics",
        ),
        (
            "complete_fill_eq_p50",
            Decimal("0.2"),
            "not_evaluable_onset_must_hide_eq_and_fill_coverage",
        ),
        (
            "complete_fill_eq_p75",
            Decimal("0.2"),
            "not_evaluable_onset_must_hide_eq_and_fill_coverage",
        ),
        (
            "complete_fill_eq_p90",
            Decimal("0.2"),
            "not_evaluable_onset_must_hide_eq_and_fill_coverage",
        ),
        (
            "cost_complete_coverage_among_warnings",
            Decimal("0.5"),
            "not_evaluable_onset_must_hide_eq_and_fill_coverage",
        ),
    ],
)
def test_not_evaluable_onset_cannot_expose_recall_or_eq_metrics(
    field: str,
    value: Decimal,
    reason: str,
) -> None:
    all_episodes = _candidate_episodes("withheld-metric")
    episodes = all_episodes[:5] + all_episodes[50:55]
    report = summarize_qt_onset_observability(
        episodes,
        complete_eligible_utc_days=COMPLETE_DAYS,
    )
    assert all(
        stratum.support_status is QTOnsetSupportStatus.NOT_EVALUABLE
        for stratum in report.strata
    )
    forged_stratum = replace(report.strata[0], **{field: value})
    forged_report = replace(
        report,
        strata=(forged_stratum, report.strata[1]),
    )

    with pytest.raises(ScorecardError, match=reason):
        build_candidate_quality_frontier(
            candidate_id="withheld-metric",
            population_fingerprint=POPULATION,
            onset_report=forged_report,
            onset_episodes=episodes,
            complete_eligible_utc_days=COMPLETE_DAYS,
            family_false_alert=_family_evidence(),
            complete_fill_intent_evidence=_intent_evidence(episodes),
        )



PAIR_BASE = datetime(2026, 3, 16, tzinfo=UTC)


def _paired_lead_episode(
    *,
    episode_id: str = "physical-q-1",
    lower_minute: int | None = 22,
    upper_minute: int | None = 28,
    reference_minute: int | None = 25,
    challenger_minute: int | None = 15,
    reference_state: FirstWarningState = FirstWarningState.WARNING,
    challenger_state: FirstWarningState = FirstWarningState.WARNING,
    minimum_lead: timedelta = timedelta(minutes=5),
    horizon_complete: bool = True,
    tau_overlap: bool = False,
    outcome_resolved: bool = True,
) -> PairedLeadEpisodeEvidence:
    def warning(
        state: FirstWarningState,
        minute: int | None,
    ) -> FirstWarningEvidence:
        available = (
            None if minute is None else PAIR_BASE + timedelta(minutes=minute)
        )
        return FirstWarningEvidence(state=state, available_at=available)

    return PairedLeadEpisodeEvidence(
        q_episode_id=episode_id,
        horizon_name="1h",
        tau_id="fixed_45m",
        target_touch_lower_bound_at=(
            None
            if lower_minute is None
            else PAIR_BASE + timedelta(minutes=lower_minute)
        ),
        target_touch_upper_bound_at=(
            None
            if upper_minute is None
            else PAIR_BASE + timedelta(minutes=upper_minute)
        ),
        reference_warning=warning(reference_state, reference_minute),
        challenger_warning=warning(challenger_state, challenger_minute),
        minimum_lead=minimum_lead,
        horizon_complete=horizon_complete,
        tau_overlap=tau_overlap,
        outcome_resolved=outcome_resolved,
    )


def test_paired_minimum_lead_bounds_for_earlier_later_and_equal_warnings() -> None:
    earlier = paired_minimum_lead_identification(_paired_lead_episode())
    later = paired_minimum_lead_identification(
        _paired_lead_episode(reference_minute=15, challenger_minute=25)
    )
    equal = paired_minimum_lead_identification(
        _paired_lead_episode(reference_minute=15, challenger_minute=15)
    )

    assert (earlier.status, earlier.lower_bound, earlier.upper_bound) == (
        PairedLeadStatus.EVALUABLE,
        1,
        1,
    )
    assert (later.status, later.lower_bound, later.upper_bound) == (
        PairedLeadStatus.EVALUABLE,
        -1,
        -1,
    )
    assert (equal.lower_bound, equal.upper_bound) == (0, 0)


def test_paired_minimum_lead_strict_boundary_at_challenger_cutoff() -> None:
    result = paired_minimum_lead_identification(
        _paired_lead_episode(lower_minute=10, upper_minute=20)
    )

    assert result.status is PairedLeadStatus.EVALUABLE
    assert (result.lower_bound, result.upper_bound) == (0, 0)


def test_paired_minimum_lead_allows_reference_cutoff_at_interval_lower_bound() -> None:
    result = paired_minimum_lead_identification(
        _paired_lead_episode(lower_minute=30, upper_minute=35)
    )

    assert (result.lower_bound, result.upper_bound) == (0, 1)


def test_paired_minimum_lead_later_challenger_strict_boundaries() -> None:
    upper_at_reference = paired_minimum_lead_identification(
        _paired_lead_episode(
            lower_minute=10,
            upper_minute=20,
            reference_minute=15,
            challenger_minute=25,
        )
    )
    lower_at_challenger = paired_minimum_lead_identification(
        _paired_lead_episode(
            lower_minute=30,
            upper_minute=35,
            reference_minute=15,
            challenger_minute=25,
        )
    )

    assert (upper_at_reference.lower_bound, upper_at_reference.upper_bound) == (
        0,
        0,
    )
    assert (lower_at_challenger.lower_bound, lower_at_challenger.upper_bound) == (
        -1,
        0,
    )


def test_paired_minimum_lead_interval_before_or_after_both_cutoffs_is_zero() -> None:
    before = paired_minimum_lead_identification(
        _paired_lead_episode(lower_minute=5, upper_minute=10)
    )
    after = paired_minimum_lead_identification(
        _paired_lead_episode(lower_minute=31, upper_minute=35)
    )

    assert (before.lower_bound, before.upper_bound) == (0, 0)
    assert (after.lower_bound, after.upper_bound) == (0, 0)


def test_paired_minimum_lead_genuine_no_warning_is_not_unknown() -> None:
    reference_only = paired_minimum_lead_identification(
        _paired_lead_episode(
            reference_state=FirstWarningState.WARNING,
            challenger_state=FirstWarningState.NO_WARNING,
            lower_minute=18,
            upper_minute=28,
            reference_minute=15,
            challenger_minute=None,
        )
    )
    challenger_only = paired_minimum_lead_identification(
        _paired_lead_episode(
            reference_state=FirstWarningState.NO_WARNING,
            challenger_state=FirstWarningState.WARNING,
            lower_minute=18,
            upper_minute=28,
            reference_minute=None,
            challenger_minute=15,
        )
    )
    neither = paired_minimum_lead_identification(
        _paired_lead_episode(
            reference_state=FirstWarningState.NO_WARNING,
            challenger_state=FirstWarningState.NO_WARNING,
            reference_minute=None,
            challenger_minute=None,
        )
    )

    assert (reference_only.lower_bound, reference_only.upper_bound) == (-1, 0)
    assert (challenger_only.lower_bound, challenger_only.upper_bound) == (0, 1)
    assert (neither.lower_bound, neither.upper_bound) == (0, 0)


def test_paired_minimum_lead_no_warning_boundary_is_strict() -> None:
    result = paired_minimum_lead_identification(
        _paired_lead_episode(
            lower_minute=5,
            upper_minute=20,
            reference_state=FirstWarningState.WARNING,
            challenger_state=FirstWarningState.NO_WARNING,
            reference_minute=15,
            challenger_minute=None,
        )
    )

    assert result.status is PairedLeadStatus.EVALUABLE
    assert (result.lower_bound, result.upper_bound) == (0, 0)


def test_paired_minimum_lead_unknown_warning_returns_not_evaluable() -> None:
    result = paired_minimum_lead_identification(
        _paired_lead_episode(
            challenger_state=FirstWarningState.UNKNOWN,
            challenger_minute=None,
        )
    )

    assert result.status is PairedLeadStatus.NOT_EVALUABLE
    assert result.lower_bound is None
    assert result.upper_bound is None
    assert result.reason == "warning_evidence_unknown"


def test_paired_minimum_lead_missing_warning_timestamp_is_not_evaluable() -> None:
    result = paired_minimum_lead_identification(
        _paired_lead_episode(
            challenger_state=FirstWarningState.WARNING,
            challenger_minute=None,
        )
    )

    assert result.status is PairedLeadStatus.NOT_EVALUABLE
    assert result.reason == "warning_availability_missing_or_naive"


@pytest.mark.parametrize(
    ("evidence", "reason"),
    (
        (_paired_lead_episode(horizon_complete=False), "incomplete_horizon"),
        (_paired_lead_episode(tau_overlap=True), "tau_overlap"),
        (_paired_lead_episode(outcome_resolved=False), "unresolved_outcome"),
        (_paired_lead_episode(lower_minute=None), "target_touch_interval_missing"),
        (_paired_lead_episode(upper_minute=None), "target_touch_interval_missing"),
    ),
)
def test_paired_minimum_lead_incomplete_or_censored_support_is_not_evaluable(
    evidence: PairedLeadEpisodeEvidence,
    reason: str,
) -> None:
    result = paired_minimum_lead_identification(evidence)

    assert result.status is PairedLeadStatus.NOT_EVALUABLE
    assert result.lower_bound is None
    assert result.upper_bound is None
    assert result.reason == reason


def test_paired_minimum_lead_naive_interval_is_not_evaluable() -> None:
    evidence = _paired_lead_episode()
    result = paired_minimum_lead_identification(
        replace(
            evidence,
            target_touch_lower_bound_at=datetime(2026, 3, 16, 0, 22),
        )
    )

    assert result.status is PairedLeadStatus.NOT_EVALUABLE
    assert result.reason == "target_touch_interval_invalid"


def test_paired_minimum_lead_result_preserves_physical_episode_identity() -> None:
    result = paired_minimum_lead_identification(
        _paired_lead_episode(episode_id="physical-episode-identity")
    )

    assert result.q_episode_id == "physical-episode-identity"
    assert (result.horizon_name, result.tau_id) == ("1h", "fixed_45m")


def test_paired_minimum_lead_cohort_keeps_one_row_per_physical_episode() -> None:
    episodes = (
        _paired_lead_episode(episode_id="q-1"),
        _paired_lead_episode(episode_id="q-2"),
    )
    results = identify_paired_minimum_lead_cohort(episodes)

    assert tuple(item.q_episode_id for item in results) == ("q-1", "q-2")
    assert all(item.status is PairedLeadStatus.EVALUABLE for item in results)


def test_paired_minimum_lead_cohort_rejects_duplicate_cell_episode_rows() -> None:
    episode = _paired_lead_episode(episode_id="same-physical-q")
    duplicate_cell = replace(episode, tau_id="another_tau")

    with pytest.raises(ScorecardError, match="paired_lead_duplicate_physical_episode"):
        identify_paired_minimum_lead_cohort((episode, duplicate_cell))


def test_paired_minimum_lead_cohort_rejects_mixed_minimum_lead() -> None:
    episode = _paired_lead_episode(episode_id="q-1")
    other_minimum = replace(
        episode,
        q_episode_id="q-2",
        minimum_lead=timedelta(minutes=10),
    )

    with pytest.raises(ScorecardError, match="paired_lead_cohort_mixes_minimum_lead"):
        identify_paired_minimum_lead_cohort((episode, other_minimum))


def test_paired_minimum_lead_cohort_rejects_mixed_horizon_or_tau() -> None:
    episode = _paired_lead_episode(episode_id="q-1")
    other_cell = replace(episode, q_episode_id="q-2", tau_id="another_tau")

    with pytest.raises(ScorecardError, match="paired_lead_cohort_mixes_horizon_or_tau"):
        identify_paired_minimum_lead_cohort((episode, other_cell))


def test_paired_minimum_lead_fully_contained_earlier_challenger_interval_is_one() -> None:
    result = paired_minimum_lead_identification(
        _paired_lead_episode(lower_minute=21, upper_minute=29)
    )

    assert (result.lower_bound, result.upper_bound) == (1, 1)


def test_paired_minimum_lead_fully_contained_later_challenger_interval_is_minus_one() -> None:
    result = paired_minimum_lead_identification(
        _paired_lead_episode(
            lower_minute=21,
            upper_minute=29,
            reference_minute=15,
            challenger_minute=25,
        )
    )

    assert (result.lower_bound, result.upper_bound) == (-1, -1)


def test_paired_minimum_lead_no_warning_one_sided_full_interval_is_sharp() -> None:
    challenger_only = paired_minimum_lead_identification(
        _paired_lead_episode(
            lower_minute=21,
            upper_minute=29,
            reference_state=FirstWarningState.NO_WARNING,
            reference_minute=None,
            challenger_minute=15,
        )
    )
    reference_only = paired_minimum_lead_identification(
        _paired_lead_episode(
            lower_minute=21,
            upper_minute=29,
            reference_minute=15,
            challenger_state=FirstWarningState.NO_WARNING,
            challenger_minute=None,
        )
    )

    assert (challenger_only.lower_bound, challenger_only.upper_bound) == (1, 1)
    assert (reference_only.lower_bound, reference_only.upper_bound) == (-1, -1)


def test_paired_minimum_lead_reversed_target_interval_is_not_evaluable() -> None:
    evidence = _paired_lead_episode(lower_minute=29, upper_minute=21)
    result = paired_minimum_lead_identification(evidence)

    assert result.status is PairedLeadStatus.NOT_EVALUABLE
    assert result.reason == "target_touch_interval_invalid"


def _buy_pressure_evidence(
    *,
    instrument_id: str = "SYNTHETIC-USD",
    feature_row_id: str = "feature-row-1",
    previous_close_row_id: str = "feature-row-0",
    previous_close_instrument_id: str = "SYNTHETIC-USD",
    candle_open_at: datetime | None = datetime(2026, 3, 16, 10, 0, tzinfo=UTC),
    candle_close_at: datetime | None = datetime(2026, 3, 16, 10, 5, tzinfo=UTC),
    previous_close_candle_close_at: datetime | None = datetime(
        2026, 3, 16, 9, 55, tzinfo=UTC
    ),
    previous_close_available_at: datetime | None = datetime(
        2026, 3, 16, 9, 59, tzinfo=UTC
    ),
    feature_available_at: datetime | None = datetime(
        2026, 3, 16, 10, 5, 1, tzinfo=UTC
    ),
    feature_row_as_of: datetime | None = datetime(
        2026, 3, 16, 10, 6, tzinfo=UTC
    ),
    open_price: Decimal | None = Decimal("100"),
    high_price: Decimal | None = Decimal("101"),
    low_price: Decimal | None = Decimal("99"),
    close_price: Decimal | None = Decimal("100"),
    previous_close: Decimal | None = Decimal("100"),
    quote_volume: Decimal | None = Decimal("100"),
    taker_buy_quote_volume: Decimal | None = Decimal("75"),
) -> BuyPressureResponseEvidence:
    return BuyPressureResponseEvidence(
        instrument_id=instrument_id,
        feature_row_id=feature_row_id,
        previous_close_row_id=previous_close_row_id,
        previous_close_instrument_id=previous_close_instrument_id,
        candle_open_at=candle_open_at,
        candle_close_at=candle_close_at,
        previous_close_candle_close_at=previous_close_candle_close_at,
        previous_close_available_at=previous_close_available_at,
        feature_available_at=feature_available_at,
        feature_row_as_of=feature_row_as_of,
        open_price=open_price,
        high_price=high_price,
        low_price=low_price,
        close_price=close_price,
        previous_close=previous_close,
        quote_volume=quote_volume,
        taker_buy_quote_volume=taker_buy_quote_volume,
    )


def test_buy_pressure_flat_price_response_is_unrewarded_primary() -> None:
    result = calculate_buy_pressure_response(_buy_pressure_evidence())

    assert result.status is BuyPressureStatus.EVALUABLE
    assert result.signed_buy_imbalance == Decimal("0.5")
    assert result.close_to_close_return == Decimal(0)
    assert result.accepted_component == Decimal(0)
    assert result.unrewarded_component == Decimal("0.5")
    assert (
        result.accepted_component + result.unrewarded_component
        == max(result.signed_buy_imbalance, Decimal(0))
    )


def test_buy_pressure_positive_close_response_decomposes_near_true_range() -> None:
    result = calculate_buy_pressure_response(
        _buy_pressure_evidence(
            high_price=Decimal("110"),
            low_price=Decimal("100"),
            close_price=Decimal("110"),
            open_price=Decimal("100"),
        )
    )
    expected_fraction = Decimal("1.1").ln() / Decimal("0.1")

    assert result.status is BuyPressureStatus.EVALUABLE
    assert result.normalized_true_range == Decimal("0.1")
    assert result.response_fraction == expected_fraction
    assert result.accepted_component == Decimal("0.5") * expected_fraction
    assert result.unrewarded_component == Decimal("0.5") - result.accepted_component
    assert Decimal(0) < result.response_fraction < Decimal(1)


def test_buy_pressure_negative_return_with_positive_imbalance_is_unrewarded() -> None:
    result = calculate_buy_pressure_response(
        _buy_pressure_evidence(
            open_price=Decimal("100"),
            high_price=Decimal("100"),
            low_price=Decimal("94"),
            close_price=Decimal("95"),
        )
    )

    assert result.status is BuyPressureStatus.EVALUABLE
    assert result.close_to_close_return < Decimal(0)
    assert result.accepted_component == Decimal(0)
    assert result.unrewarded_component == Decimal("0.5")


def test_buy_pressure_nonpositive_imbalance_has_no_positive_components() -> None:
    result = calculate_buy_pressure_response(
        _buy_pressure_evidence(taker_buy_quote_volume=Decimal("40"))
    )

    assert result.status is BuyPressureStatus.EVALUABLE
    assert result.signed_buy_imbalance == Decimal("-0.2")
    assert result.accepted_component == Decimal(0)
    assert result.unrewarded_component == Decimal(0)


def test_buy_pressure_true_range_includes_previous_close_gap() -> None:
    result = calculate_buy_pressure_response(
        _buy_pressure_evidence(
            open_price=Decimal("110"),
            high_price=Decimal("112"),
            low_price=Decimal("109"),
            close_price=Decimal("111"),
            previous_close=Decimal("100"),
        )
    )

    assert result.status is BuyPressureStatus.EVALUABLE
    assert result.normalized_true_range == Decimal("0.12")


def test_buy_pressure_zero_true_range_is_not_evaluable() -> None:
    result = calculate_buy_pressure_response(
        _buy_pressure_evidence(
            open_price=Decimal("100"),
            high_price=Decimal("100"),
            low_price=Decimal("100"),
            close_price=Decimal("100"),
        )
    )

    assert result.status is BuyPressureStatus.NOT_EVALUABLE
    assert result.reason == "zero_true_range"
    assert result.accepted_component is None
    assert result.unrewarded_component is None


@pytest.mark.parametrize(
    ("evidence", "reason"),
    (
        (
            _buy_pressure_evidence(quote_volume=Decimal(0)),
            "quote_volume_domain_invalid",
        ),
        (
            _buy_pressure_evidence(taker_buy_quote_volume=Decimal("-1")),
            "quote_volume_domain_invalid",
        ),
        (
            _buy_pressure_evidence(taker_buy_quote_volume=Decimal("101")),
            "taker_buy_quote_volume_exceeds_quote_volume",
        ),
        (
            _buy_pressure_evidence(taker_buy_quote_volume=None),
            "quote_volume_evidence_missing_or_non_finite",
        ),
        (
            _buy_pressure_evidence(high_price=None),
            "ohlc_or_previous_close_missing_or_non_finite",
        ),
        (
            _buy_pressure_evidence(close_price=Decimal("102")),
            "ohlc_geometry_invalid",
        ),
    ),
)
def test_buy_pressure_missing_or_invalid_inputs_fail_closed(
    evidence: BuyPressureResponseEvidence,
    reason: str,
) -> None:
    result = calculate_buy_pressure_response(evidence)

    assert result.status is BuyPressureStatus.NOT_EVALUABLE
    assert result.reason == reason
    assert result.accepted_component is None
    assert result.unrewarded_component is None


@pytest.mark.parametrize(
    ("evidence", "reason"),
    (
        (
            _buy_pressure_evidence(feature_available_at=None),
            "point_in_time_availability_missing_or_naive",
        ),
        (
            _buy_pressure_evidence(
                feature_row_as_of=datetime(2026, 3, 16, 10, 5, tzinfo=UTC)
            ),
            "point_in_time_availability_order_invalid",
        ),
        (
            _buy_pressure_evidence(
                previous_close_available_at=datetime(
                    2026, 3, 16, 10, 1, tzinfo=UTC
                )
            ),
            "point_in_time_availability_order_invalid",
        ),
        (
            _buy_pressure_evidence(instrument_id=""),
            "row_or_instrument_identity_missing",
        ),
        (
            _buy_pressure_evidence(feature_row_id=""),
            "row_or_instrument_identity_missing",
        ),
    ),
)
def test_buy_pressure_past_only_timing_and_row_identity_fail_closed(
    evidence: BuyPressureResponseEvidence,
    reason: str,
) -> None:
    result = calculate_buy_pressure_response(evidence)

    assert result.status is BuyPressureStatus.NOT_EVALUABLE
    assert result.reason == reason


@pytest.mark.parametrize(
    ("evidence", "reason"),
    (
        (
            _buy_pressure_evidence(previous_close_instrument_id="OTHER-USD"),
            "previous_close_row_identity_mismatch",
        ),
        (
            _buy_pressure_evidence(previous_close_row_id="feature-row-1"),
            "previous_close_row_identity_mismatch",
        ),
        (
            _buy_pressure_evidence(
                previous_close_candle_close_at=datetime(
                    2026, 3, 16, 10, 1, tzinfo=UTC
                )
            ),
            "point_in_time_availability_order_invalid",
        ),
    ),
)
def test_buy_pressure_previous_close_row_identity_and_timestamp_must_match(
    evidence: BuyPressureResponseEvidence,
    reason: str,
) -> None:
    result = calculate_buy_pressure_response(evidence)

    assert result.status is BuyPressureStatus.NOT_EVALUABLE
    assert result.reason == reason


def test_buy_pressure_future_candle_append_does_not_change_feature_row_result() -> None:
    feature = _buy_pressure_evidence()
    future_candle = _buy_pressure_evidence(
        feature_row_id="future-feature-row",
        previous_close_row_id="feature-row-1",
        candle_open_at=datetime(2026, 3, 16, 10, 5, tzinfo=UTC),
        candle_close_at=datetime(2026, 3, 16, 10, 10, tzinfo=UTC),
        previous_close_available_at=datetime(2026, 3, 16, 10, 5, tzinfo=UTC),
        feature_available_at=datetime(2026, 3, 16, 10, 10, 1, tzinfo=UTC),
        feature_row_as_of=datetime(2026, 3, 16, 10, 11, tzinfo=UTC),
        previous_close=Decimal("100"),
        open_price=Decimal("101"),
        high_price=Decimal("103"),
        low_price=Decimal("100"),
        close_price=Decimal("102"),
    )
    original_result = calculate_buy_pressure_response(feature)
    appended_rows = (feature, future_candle)

    assert calculate_buy_pressure_response(appended_rows[0]) == original_result
