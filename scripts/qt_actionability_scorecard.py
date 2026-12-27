#!/usr/bin/env python3
"""Research-only warning/actionability scorecards; never reads market data.

Consumes the already-resolved #489 onset/observability report and the
#482 family-wide false-alert result. It does not label outcomes, inspect
candles, generate forecasts, fit models, or select production thresholds.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
from enum import StrEnum
from types import MappingProxyType
from typing import Literal

from crypto_trader.q_t_onset_observability import (
    QTOnsetDisposition,
    QTOnsetObservabilityReport,
    QTOnsetStratumMetrics,
    QTOnsetSupportStatus,
    QTTargetOnsetType,
)

SCORECARD_ID = "q_t_warning_actionability_scorecard_v1"
FAMILY_FALSE_ALERT_BUDGET = Decimal("0.1")
WARNING_RECALL_NON_INFERIORITY_MARGIN = Decimal("0.02")
_PERCENTILES = (
    ("p50", Decimal("0.50")),
    ("p75", Decimal("0.75")),
    ("p90", Decimal("0.90")),
)


class ScorecardError(ValueError):
    """Raised when scorecard evidence is incomplete or internally inconsistent."""


class SelectionBlocked(RuntimeError):
    """Raised when a selection call lacks the frozen trial/split gate."""


class FamilyBudgetStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    NOT_EVALUABLE = "NOT_EVALUABLE"


class ScorecardSupportStatus(StrEnum):
    EVALUABLE = "EVALUABLE"
    NOT_EVALUABLE = "NOT_EVALUABLE"


class UncertaintyStatus(StrEnum):
    VALIDATED = "VALIDATED"
    PROVISIONAL = "PROVISIONAL"
    NOT_EVALUABLE = "NOT_EVALUABLE"


class SelectionStatus(StrEnum):
    SELECTED = "SELECTED"
    NO_FEASIBLE_CANDIDATE = "NO_FEASIBLE_CANDIDATE"
    NOT_EVALUABLE = "NOT_EVALUABLE"


@dataclass(frozen=True, slots=True)
class FamilyFalseAlertEvidence:
    """One #482 unique-episode family result, never a per-cell budget."""

    unique_false_q_episode_count: int
    per_cell_false_alert_count: int
    duplicate_false_cell_alerts_suppressed: int
    complete_eligible_utc_day_count: int
    false_alert_rate_upper_95: Decimal | None
    uncertainty_status: UncertaintyStatus
    uncertainty_method_id: str | None

    def __post_init__(self) -> None:
        counts = (
            self.unique_false_q_episode_count,
            self.per_cell_false_alert_count,
            self.duplicate_false_cell_alerts_suppressed,
            self.complete_eligible_utc_day_count,
        )
        if any(type(value) is not int or value < 0 for value in counts):
            raise ScorecardError("family_alert_counts_must_be_non_negative_integers")
        if (
            self.per_cell_false_alert_count
            != self.unique_false_q_episode_count
            + self.duplicate_false_cell_alerts_suppressed
        ):
            raise ScorecardError("family_false_alert_union_does_not_reconcile")
        if not isinstance(self.uncertainty_status, UncertaintyStatus):
            raise ScorecardError("family_uncertainty_status_invalid")
        upper = self.false_alert_rate_upper_95
        if upper is not None and (
            not isinstance(upper, Decimal) or not upper.is_finite() or upper < 0
        ):
            raise ScorecardError("family_false_alert_upper_invalid")
        if self.uncertainty_status is UncertaintyStatus.NOT_EVALUABLE:
            if upper is not None:
                raise ScorecardError("not_evaluable_family_bound_must_be_null")
        elif upper is None or self.complete_eligible_utc_day_count <= 0:
            raise ScorecardError("family_bound_requires_complete_days_and_upper")
        if upper is not None and not self.uncertainty_method_id:
            raise ScorecardError("family_bound_method_identity_missing")

    @property
    def point_false_episodes_per_day(self) -> Decimal | None:
        if self.complete_eligible_utc_day_count == 0:
            return None
        return Decimal(self.unique_false_q_episode_count) / Decimal(
            self.complete_eligible_utc_day_count
        )

    @property
    def budget_status(self) -> FamilyBudgetStatus:
        if self.uncertainty_status is not UncertaintyStatus.VALIDATED:
            return FamilyBudgetStatus.NOT_EVALUABLE
        upper = self.false_alert_rate_upper_95
        if upper is None:
            return FamilyBudgetStatus.NOT_EVALUABLE
        return (
            FamilyBudgetStatus.PASS
            if upper <= FAMILY_FALSE_ALERT_BUDGET
            else FamilyBudgetStatus.FAIL
        )


@dataclass(frozen=True, slots=True)
class OnsetScorecardMetrics:
    target_episode_count: int
    definite_early_episode_count: int
    late_target_episode_count: int
    support_status: ScorecardSupportStatus
    first_feature_opportunity_known_count: int
    positive_observable_lead_window_count: int
    no_definite_lead_window_count: int
    opportunity_unknown_count: int
    first_forecast_opportunity_known_count: int
    first_forecast_opportunity_missing_count: int
    forecast_first_available_at_or_after_target_count: int
    definitely_early_warning_count: int
    definitely_early_warning_recall: Decimal | None
    warning_lead_p50_seconds: Decimal | None
    warning_lead_p75_seconds: Decimal | None
    warning_lead_p90_seconds: Decimal | None
    actionable_entry_count: int
    actionable_entry_recall: Decimal | None
    unfilled_warning_count: int
    filled_not_actionable_warning_count: int
    execution_unknown_count: int
    complete_fill_count: int
    cost_complete_fill_coverage_among_warnings: Decimal | None
    complete_fill_eq_p50: Decimal | None
    complete_fill_eq_p75: Decimal | None
    complete_fill_eq_p90: Decimal | None
    decomposition: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class CandidateScorecardMetrics:
    """One candidate's exact-H/tau summary; onset subtypes remain separately visible."""

    support_status: ScorecardSupportStatus
    definite_early_episode_count: int
    definitely_early_warning_count: int
    definitely_early_warning_recall: Decimal | None
    actionable_entry_count: int
    actionable_entry_recall: Decimal | None
    warning_only_episode_count: int
    filled_not_actionable_episode_count: int
    execution_unknown_episode_count: int
    opportunity_unknown_episode_count: int
    no_definite_lead_window_count: int
    definite_lead_no_early_forecast_count: int
    warning_lead_p50_seconds: Decimal | None
    warning_lead_p75_seconds: Decimal | None
    warning_lead_p90_seconds: Decimal | None
    complete_fill_count: int
    complete_fill_eq_p50: Decimal | None
    complete_fill_eq_p75: Decimal | None
    complete_fill_eq_p90: Decimal | None
    cost_complete_fill_coverage_among_warnings: Decimal | None
    after_cost_outcome_count: int
    after_cost_outcome_coverage_among_warnings: Decimal | None
    median_after_cost_net_return: Decimal | None
    late_target_episode_count: int
    onset_support: Mapping[str, ScorecardSupportStatus]
    onset_metrics: Mapping[str, OnsetScorecardMetrics]
    onset_decomposition: Mapping[str, Mapping[str, int]]


@dataclass(frozen=True, slots=True)
class CandidateQualityFrontier:
    candidate_id: str
    horizon_name: str
    tau_id: str
    population_fingerprint: str
    metrics: CandidateScorecardMetrics
    family_false_alert: FamilyFalseAlertEvidence

    @property
    def family_budget_status(self) -> FamilyBudgetStatus:
        return self.family_false_alert.budget_status


@dataclass(frozen=True, slots=True)
class TrialSplitProvenance:
    """Required pre-registration/split gate for every selection routine.

    Stage 1 permits only synthetic fixtures. Stage 2 must bind this contract
    to the merged #484 immutable trial ledger before market selection exists.
    """

    verification_status: Literal["VERIFIED", "UNVERIFIED"]
    evidence_origin: Literal["SYNTHETIC_FIXTURE", "MARKET"]
    trial_ledger_manifest_id: str
    partition_manifest_id: str
    selection_partition: Literal["threshold_fit"]
    population_fingerprint: str
    candidate_trial_ids: tuple[tuple[str, str], ...]
    validation_audit_state: Literal["UNOPENED", "CONSUMED"]
    temporal_test_state: Literal["SEALED", "OPENED"]


@dataclass(frozen=True, slots=True)
class AfterCostOutcome:
    q_episode_id: str
    replay_id: str
    net_return: Decimal
    cost_evidence_id: str
    entry_cost_complete: bool
    exit_cost_complete: bool
    fee_rounding_complete: bool

    def __post_init__(self) -> None:
        identities = (self.q_episode_id, self.replay_id, self.cost_evidence_id)
        if any(not isinstance(value, str) or not value.strip() for value in identities):
            raise ScorecardError("after_cost_outcome_identity_required")
        if not isinstance(self.net_return, Decimal) or not self.net_return.is_finite():
            raise ScorecardError("after_cost_net_return_must_be_finite_decimal")
        completeness = (
            self.entry_cost_complete,
            self.exit_cost_complete,
            self.fee_rounding_complete,
        )
        if any(type(value) is not bool or not value for value in completeness):
            raise ScorecardError("after_cost_outcome_requires_complete_entry_exit_and_fee_costs")


@dataclass(frozen=True, slots=True)
class SelectionResult:
    policy_id: str
    status: SelectionStatus
    selected_candidate_id: str | None
    eligible_candidate_ids: tuple[str, ...]
    reason: str


def _nearest_rank(values: Sequence[Decimal], percentile: Decimal) -> Decimal | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = int((percentile * Decimal(len(ordered))).to_integral_value(
        rounding=ROUND_CEILING
    ))
    return ordered[max(0, rank - 1)]


def _validate_stratum(
    stratum: QTOnsetStratumMetrics,
    horizon_name: str,
    tau_id: str,
) -> None:
    if stratum.horizon_name != horizon_name or stratum.tau_id != tau_id:
        raise ScorecardError("onset_report_must_contain_one_exact_horizon_tau")
    if not isinstance(stratum.support_status, QTOnsetSupportStatus):
        raise ScorecardError("onset_support_status_invalid")
    counts = (
        stratum.definite_early_event_count,
        stratum.definitely_early_warning_count,
        stratum.actionable_entry_count,
        stratum.unfilled_warning_count,
        stratum.filled_not_actionable_warning_count,
        stratum.execution_unknown_count,
        stratum.complete_fill_count,
        stratum.late_target_event_count,
    )
    if any(type(value) is not int or value < 0 for value in counts):
        raise ScorecardError("onset_counts_must_be_non_negative_integers")
    if (
        sum(stratum.decomposition.values())
        != stratum.definite_early_event_count
    ):
        raise ScorecardError("early_event_decomposition_does_not_reconcile")
    if (
        stratum.actionable_entry_count > stratum.definitely_early_warning_count
        or stratum.definitely_early_warning_count > stratum.definite_early_event_count
        or stratum.complete_fill_count > stratum.definitely_early_warning_count
    ):
        raise ScorecardError("onset_warning_or_fill_counts_exceed_denominator")
    if (
        stratum.unfilled_warning_count
        + stratum.filled_not_actionable_warning_count
        + stratum.execution_unknown_count
        + stratum.actionable_entry_count
        != stratum.definitely_early_warning_count
    ):
        raise ScorecardError("warning_execution_outcomes_do_not_reconcile")
    if any(
        not isinstance(value, Decimal) or not value.is_finite() or value <= 0
        for value in stratum.warning_lead_seconds
    ):
        raise ScorecardError("warning_lead_values_invalid")
    if any(
        not isinstance(value, Decimal)
        or not value.is_finite()
        or value < 0
        or value > 1
        for value in stratum.complete_fill_eq_values
    ):
        raise ScorecardError("complete_fill_eq_values_invalid")
    if (
        stratum.support_status is QTOnsetSupportStatus.EVALUABLE
        and len(stratum.complete_fill_eq_values) != stratum.complete_fill_count
    ):
        raise ScorecardError("complete_fill_eq_values_do_not_match_fill_count")
    if (
        stratum.support_status is QTOnsetSupportStatus.NOT_EVALUABLE
        and stratum.complete_fill_eq_values
    ):
        raise ScorecardError("not_evaluable_onset_must_hide_eq_distribution")


def _onset_scorecard_metrics(
    stratum: QTOnsetStratumMetrics,
) -> OnsetScorecardMetrics:
    return OnsetScorecardMetrics(
        target_episode_count=stratum.target_episode_count,
        definite_early_episode_count=stratum.definite_early_event_count,
        late_target_episode_count=stratum.late_target_event_count,
        support_status=(
            ScorecardSupportStatus.EVALUABLE
            if stratum.support_status is QTOnsetSupportStatus.EVALUABLE
            else ScorecardSupportStatus.NOT_EVALUABLE
        ),
        first_feature_opportunity_known_count=(
            stratum.first_feature_opportunity_known_count
        ),
        positive_observable_lead_window_count=(
            stratum.positive_observable_lead_window_count
        ),
        no_definite_lead_window_count=stratum.no_definite_lead_window_count,
        opportunity_unknown_count=stratum.opportunity_unknown_count,
        first_forecast_opportunity_known_count=(
            stratum.first_forecast_opportunity_known_count
        ),
        first_forecast_opportunity_missing_count=(
            stratum.first_forecast_opportunity_missing_count
        ),
        forecast_first_available_at_or_after_target_count=(
            stratum.forecast_first_available_at_or_after_target_count
        ),
        definitely_early_warning_count=stratum.definitely_early_warning_count,
        definitely_early_warning_recall=stratum.definitely_early_warning_recall,
        warning_lead_p50_seconds=stratum.warning_lead_p50_seconds,
        warning_lead_p75_seconds=stratum.warning_lead_p75_seconds,
        warning_lead_p90_seconds=stratum.warning_lead_p90_seconds,
        actionable_entry_count=stratum.actionable_entry_count,
        actionable_entry_recall=stratum.actionable_entry_recall,
        unfilled_warning_count=stratum.unfilled_warning_count,
        filled_not_actionable_warning_count=(
            stratum.filled_not_actionable_warning_count
        ),
        execution_unknown_count=stratum.execution_unknown_count,
        complete_fill_count=stratum.complete_fill_count,
        cost_complete_fill_coverage_among_warnings=(
            stratum.cost_complete_coverage_among_warnings
        ),
        complete_fill_eq_p50=stratum.complete_fill_eq_p50,
        complete_fill_eq_p75=stratum.complete_fill_eq_p75,
        complete_fill_eq_p90=stratum.complete_fill_eq_p90,
        decomposition=MappingProxyType(
            {key.value: value for key, value in stratum.decomposition.items()}
        ),
    )


def _validate_frontier_inputs(
    candidate_id: str,
    population_fingerprint: str,
    onset_report: QTOnsetObservabilityReport,
    family_false_alert: FamilyFalseAlertEvidence,
    after_cost_outcomes: Sequence[AfterCostOutcome],
) -> tuple[str, str, Mapping[QTTargetOnsetType, QTOnsetStratumMetrics]]:
    if not isinstance(candidate_id, str) or not candidate_id.strip():
        raise ScorecardError("candidate_id_required")
    if not isinstance(population_fingerprint, str) or not population_fingerprint.strip():
        raise ScorecardError("population_fingerprint_required")
    if not isinstance(onset_report, QTOnsetObservabilityReport):
        raise ScorecardError("onset_report_must_use_qt_onset_observability_contract")
    if not isinstance(family_false_alert, FamilyFalseAlertEvidence):
        raise ScorecardError("family_false_alert_evidence_required")
    if any(not isinstance(value, AfterCostOutcome) for value in after_cost_outcomes):
        raise ScorecardError("after_cost_outcomes_must_use_typed_evidence")
    variants = {(item.horizon_name, item.tau_id) for item in onset_report.strata}
    if len(variants) != 1 or len(onset_report.strata) != 2:
        raise ScorecardError("scorecard_requires_both_onset_types_for_one_exact_h_tau")
    horizon_name, tau_id = next(iter(variants))
    by_onset = {item.onset_type: item for item in onset_report.strata}
    required_onsets = {
        QTTargetOnsetType.OPEN_THROUGH_TARGET,
        QTTargetOnsetType.INTRABAR_TARGET_TOUCH,
    }
    if set(by_onset) != required_onsets:
        raise ScorecardError("scorecard_requires_open_through_and_intrabar_strata")
    episode_ids = [value.q_episode_id for value in after_cost_outcomes]
    replay_ids = [value.replay_id for value in after_cost_outcomes]
    if len(set(episode_ids)) != len(episode_ids) or len(set(replay_ids)) != len(replay_ids):
        raise ScorecardError("after_cost_outcomes_must_be_unique_by_episode_and_replay")
    day_counts = {item.complete_eligible_utc_day_count for item in onset_report.strata}
    week_counts = {item.complete_utc_week_count for item in onset_report.strata}
    if len(day_counts) != 1 or len(week_counts) != 1:
        raise ScorecardError("onset_strata_must_share_complete_day_and_week_support")
    if family_false_alert.complete_eligible_utc_day_count != next(iter(day_counts)):
        raise ScorecardError("family_false_alert_days_must_match_onset_cohort_days")
    for item in onset_report.strata:
        _validate_stratum(item, horizon_name, tau_id)
    return horizon_name, tau_id, MappingProxyType(by_onset)


def build_candidate_quality_frontier(
    *,
    candidate_id: str,
    population_fingerprint: str,
    onset_report: QTOnsetObservabilityReport,
    family_false_alert: FamilyFalseAlertEvidence,
    after_cost_outcomes: Sequence[AfterCostOutcome] = (),
) -> CandidateQualityFrontier:
    """Build one exact-H/tau frontier from the authoritative #489 sidecar output."""
    horizon_name, tau_id, by_onset = _validate_frontier_inputs(
        candidate_id,
        population_fingerprint,
        onset_report,
        family_false_alert,
        after_cost_outcomes,
    )

    definite_events = sum(item.definite_early_event_count for item in onset_report.strata)
    warnings = sum(item.definitely_early_warning_count for item in onset_report.strata)
    actionable = sum(item.actionable_entry_count for item in onset_report.strata)
    complete_fills = sum(item.complete_fill_count for item in onset_report.strata)
    unfilled = sum(item.unfilled_warning_count for item in onset_report.strata)
    filled_not_actionable = sum(
        item.filled_not_actionable_warning_count for item in onset_report.strata
    )
    execution_unknown = sum(item.execution_unknown_count for item in onset_report.strata)
    decomposition = {
        disposition: sum(
            item.decomposition.get(disposition, 0)
            for item in onset_report.strata
        )
        for disposition in QTOnsetDisposition
    }
    if sum(decomposition.values()) != definite_events:
        raise ScorecardError("combined_early_event_decomposition_does_not_reconcile")
    if len(after_cost_outcomes) > complete_fills:
        raise ScorecardError("after_cost_outcomes_exceed_complete_fills")

    support_ok = (
        definite_events > 0
        and all(
            item.support_status is QTOnsetSupportStatus.EVALUABLE
            for item in onset_report.strata
        )
    )
    support = (
        ScorecardSupportStatus.EVALUABLE
        if support_ok
        else ScorecardSupportStatus.NOT_EVALUABLE
    )
    leads = tuple(
        value for item in onset_report.strata for value in item.warning_lead_seconds
    )
    eq_values = tuple(
        value for item in onset_report.strata for value in item.complete_fill_eq_values
    )
    recalls_available = support is ScorecardSupportStatus.EVALUABLE
    warning_recall = (
        Decimal(warnings) / Decimal(definite_events)
        if recalls_available and definite_events
        else None
    )
    actionable_recall = (
        Decimal(actionable) / Decimal(definite_events)
        if recalls_available and definite_events
        else None
    )
    lead_percentiles = {
        name: _nearest_rank(leads, percentile) if recalls_available else None
        for name, percentile in _PERCENTILES
    }
    eq_percentiles = {
        name: _nearest_rank(eq_values, percentile) if recalls_available else None
        for name, percentile in _PERCENTILES
    }
    after_cost_values = tuple(item.net_return for item in after_cost_outcomes)
    onset_support = MappingProxyType(
        {
            item.onset_type.value: (
                ScorecardSupportStatus.EVALUABLE
                if item.support_status is QTOnsetSupportStatus.EVALUABLE
                else ScorecardSupportStatus.NOT_EVALUABLE
            )
            for item in onset_report.strata
        }
    )
    onset_metrics = MappingProxyType(
        {
            onset.value: _onset_scorecard_metrics(by_onset[onset])
            for onset in required_onsets
        }
    )
    onset_decomposition = MappingProxyType(
        {
            onset.value: onset_metrics[onset.value].decomposition
            for onset in required_onsets
        }
    )
    metrics = CandidateScorecardMetrics(
        support_status=support,
        definite_early_episode_count=definite_events,
        definitely_early_warning_count=warnings,
        definitely_early_warning_recall=warning_recall,
        actionable_entry_count=actionable,
        actionable_entry_recall=actionable_recall,
        warning_only_episode_count=unfilled,
        filled_not_actionable_episode_count=filled_not_actionable,
        execution_unknown_episode_count=execution_unknown,
        opportunity_unknown_episode_count=decomposition[
            QTOnsetDisposition.OPPORTUNITY_UNKNOWN
        ],
        no_definite_lead_window_count=decomposition[
            QTOnsetDisposition.NO_DEFINITE_LEAD_WINDOW
        ],
        definite_lead_no_early_forecast_count=decomposition[
            QTOnsetDisposition.DEFINITE_LEAD_NO_EARLY_FORECAST
        ],
        warning_lead_p50_seconds=lead_percentiles["p50"],
        warning_lead_p75_seconds=lead_percentiles["p75"],
        warning_lead_p90_seconds=lead_percentiles["p90"],
        complete_fill_count=complete_fills,
        complete_fill_eq_p50=eq_percentiles["p50"],
        complete_fill_eq_p75=eq_percentiles["p75"],
        complete_fill_eq_p90=eq_percentiles["p90"],
        cost_complete_fill_coverage_among_warnings=(
            Decimal(complete_fills) / Decimal(warnings) if warnings else None
        ),
        after_cost_outcome_count=len(after_cost_values),
        after_cost_outcome_coverage_among_warnings=(
            Decimal(len(after_cost_values)) / Decimal(warnings) if warnings else None
        ),
        median_after_cost_net_return=_nearest_rank(after_cost_values, Decimal("0.5")),
        late_target_episode_count=sum(
            item.late_target_event_count for item in onset_report.strata
        ),
        onset_support=onset_support,
        onset_metrics=onset_metrics,
        onset_decomposition=onset_decomposition,
    )
    return CandidateQualityFrontier(
        candidate_id=candidate_id,
        horizon_name=horizon_name,
        tau_id=tau_id,
        population_fingerprint=population_fingerprint,
        metrics=metrics,
        family_false_alert=family_false_alert,
    )


def _validate_selection_provenance(
    candidates: Sequence[CandidateQualityFrontier],
    provenance: TrialSplitProvenance | None,
) -> None:
    if provenance is None or provenance.verification_status != "VERIFIED":
        raise SelectionBlocked("verified_trial_split_provenance_required")
    if (
        not provenance.trial_ledger_manifest_id
        or not provenance.partition_manifest_id
        or not provenance.population_fingerprint
    ):
        raise SelectionBlocked("trial_ledger_and_partition_manifest_ids_required")
    if provenance.selection_partition != "threshold_fit":
        raise SelectionBlocked("selection_must_use_threshold_fit_partition")
    if provenance.validation_audit_state != "UNOPENED":
        raise SelectionBlocked("validation_audit_must_remain_unopened_during_selection")
    if provenance.temporal_test_state != "SEALED":
        raise SelectionBlocked("temporal_test_must_remain_sealed")
    if provenance.evidence_origin != "SYNTHETIC_FIXTURE":
        raise SelectionBlocked("market_selection_locked_until_issue_484_stage_2")
    candidate_ids = tuple(item.candidate_id for item in candidates)
    if not candidates or len(set(candidate_ids)) != len(candidate_ids):
        raise SelectionBlocked("unique_candidate_frontiers_required")
    first = candidates[0]
    for item in candidates:
        if (
            item.population_fingerprint != provenance.population_fingerprint
            or item.population_fingerprint != first.population_fingerprint
            or (item.horizon_name, item.tau_id) != (first.horizon_name, first.tau_id)
        ):
            raise SelectionBlocked("candidates_must_share_one_exact_population_and_h_tau")
    trial_ids = dict(provenance.candidate_trial_ids)
    trial_values = tuple(trial_ids.values())
    if len(trial_ids) != len(provenance.candidate_trial_ids):
        raise SelectionBlocked("candidate_trial_ids_must_be_unique")
    if len(set(trial_values)) != len(trial_values):
        raise SelectionBlocked("candidate_trial_ids_must_be_distinct")
    if set(trial_ids) != set(candidate_ids) or any(
        not isinstance(value, str) or not value.strip() for value in trial_values
    ):
        raise SelectionBlocked("every_candidate_requires_a_preregistered_trial_id")


def _selection_candidates(
    candidates: Sequence[CandidateQualityFrontier],
) -> tuple[CandidateQualityFrontier, ...] | SelectionResult:
    if any(
        item.metrics.support_status is ScorecardSupportStatus.NOT_EVALUABLE
        or item.family_budget_status is FamilyBudgetStatus.NOT_EVALUABLE
        for item in candidates
    ):
        return SelectionResult(
            SCORECARD_ID,
            SelectionStatus.NOT_EVALUABLE,
            None,
            (),
            "candidate_support_or_family_uncertainty_is_not_evaluable",
        )
    feasible = tuple(
        item for item in candidates
        if item.family_budget_status is FamilyBudgetStatus.PASS
    )
    if not feasible:
        return SelectionResult(
            SCORECARD_ID,
            SelectionStatus.NO_FEASIBLE_CANDIDATE,
            None,
            (),
            "no_candidate_meets_the_validated_family_false_alert_budget",
        )
    if any(
        item.metrics.definitely_early_warning_recall is None
        or item.metrics.actionable_entry_recall is None
        or item.metrics.warning_lead_p50_seconds is None
        or item.metrics.warning_lead_p75_seconds is None
        or item.metrics.warning_lead_p90_seconds is None
        or item.metrics.complete_fill_eq_p50 is None
        or item.metrics.complete_fill_eq_p75 is None
        or item.metrics.complete_fill_eq_p90 is None
        or item.metrics.cost_complete_fill_coverage_among_warnings is None
        or item.metrics.after_cost_outcome_coverage_among_warnings is None
        or item.metrics.median_after_cost_net_return is None
        for item in feasible
    ):
        return SelectionResult(
            SCORECARD_ID,
            SelectionStatus.NOT_EVALUABLE,
            None,
            (),
            "warning_and_actionability_recalls_are_unavailable",
        )
    return feasible


def _required_metric(value: Decimal | None, name: str) -> Decimal:
    if value is None:
        raise ScorecardError(f"selection_metric_not_evaluable:{name}")
    return value


def _mission_sort_key(item: CandidateQualityFrontier) -> tuple[object, ...]:
    metrics = item.metrics
    actionable = _required_metric(metrics.actionable_entry_recall, "actionable_recall")
    eq_p50 = _required_metric(metrics.complete_fill_eq_p50, "eq_p50")
    eq_p75 = _required_metric(metrics.complete_fill_eq_p75, "eq_p75")
    eq_p90 = _required_metric(metrics.complete_fill_eq_p90, "eq_p90")
    lead_p50 = _required_metric(metrics.warning_lead_p50_seconds, "lead_p50")
    lead_p75 = _required_metric(metrics.warning_lead_p75_seconds, "lead_p75")
    lead_p90 = _required_metric(metrics.warning_lead_p90_seconds, "lead_p90")
    cost_coverage = _required_metric(
        metrics.cost_complete_fill_coverage_among_warnings, "cost_complete_coverage"
    )
    after_cost_coverage = _required_metric(
        metrics.after_cost_outcome_coverage_among_warnings, "after_cost_coverage"
    )
    median_after_cost = _required_metric(
        metrics.median_after_cost_net_return, "median_after_cost_return"
    )
    point_false_rate = item.family_false_alert.point_false_episodes_per_day
    if point_false_rate is None:
        raise ScorecardError("family_point_false_rate_not_evaluable")
    return (
        -actionable,
        eq_p50,
        eq_p75,
        eq_p90,
        -lead_p50,
        -lead_p75,
        -lead_p90,
        -cost_coverage,
        -after_cost_coverage,
        -median_after_cost,
        point_false_rate,
        item.candidate_id,
    )


def _warning_first_sort_key(item: CandidateQualityFrontier) -> tuple[object, ...]:
    metrics = item.metrics
    early_recall = _required_metric(metrics.definitely_early_warning_recall, "early_recall")
    actionable = _required_metric(metrics.actionable_entry_recall, "actionable_recall")
    lead_p50 = _required_metric(metrics.warning_lead_p50_seconds, "lead_p50")
    eq_p50 = _required_metric(metrics.complete_fill_eq_p50, "eq_p50")
    return (
        -early_recall,
        -actionable,
        eq_p50,
        -lead_p50,
        item.candidate_id,
    )


def select_mission_constrained_candidate(
    candidates: Sequence[CandidateQualityFrontier],
    *,
    provenance: TrialSplitProvenance | None,
) -> SelectionResult:
    """Budget first, then actionability subject to a 2pp warning-recall margin."""
    _validate_selection_provenance(candidates, provenance)
    eligible = _selection_candidates(candidates)
    if isinstance(eligible, SelectionResult):
        return eligible
    best_warning_recall = max(
        item.metrics.definitely_early_warning_recall
        for item in eligible
        if item.metrics.definitely_early_warning_recall is not None
    )
    within_margin = tuple(
        item for item in eligible
        if item.metrics.definitely_early_warning_recall is not None
        and item.metrics.definitely_early_warning_recall
        >= best_warning_recall - WARNING_RECALL_NON_INFERIORITY_MARGIN
    )
    selected = min(within_margin, key=_mission_sort_key)
    return SelectionResult(
        SCORECARD_ID,
        SelectionStatus.SELECTED,
        selected.candidate_id,
        tuple(item.candidate_id for item in within_margin),
        "family_budget_pass; actionability_maximized_within_2pp_warning_recall_margin",
    )


def select_warning_first_candidate(
    candidates: Sequence[CandidateQualityFrontier],
    *,
    provenance: TrialSplitProvenance | None,
) -> SelectionResult:
    """Comparator policy: maximize definitely-early warning recall first."""
    _validate_selection_provenance(candidates, provenance)
    eligible = _selection_candidates(candidates)
    if isinstance(eligible, SelectionResult):
        return eligible
    selected = min(eligible, key=_warning_first_sort_key)
    return SelectionResult(
        SCORECARD_ID,
        SelectionStatus.SELECTED,
        selected.candidate_id,
        tuple(item.candidate_id for item in eligible),
        "family_budget_pass; definitely_early_warning_recall_then_actionability",
    )


def dominates_quality_frontier(
    left: CandidateQualityFrontier,
    right: CandidateQualityFrontier,
    *,
    provenance: TrialSplitProvenance | None,
) -> bool:
    """Exact-tolerance Pareto diagnostic; unknown metrics are not comparable."""
    _validate_selection_provenance((left, right), provenance)
    if (
        left.metrics.support_status is not ScorecardSupportStatus.EVALUABLE
        or right.metrics.support_status is not ScorecardSupportStatus.EVALUABLE
        or left.family_budget_status is FamilyBudgetStatus.NOT_EVALUABLE
        or right.family_budget_status is FamilyBudgetStatus.NOT_EVALUABLE
    ):
        return False
    lm, rm = left.metrics, right.metrics
    left_values = (
        lm.definitely_early_warning_recall,
        lm.actionable_entry_recall,
        lm.warning_lead_p50_seconds,
        lm.warning_lead_p75_seconds,
        lm.warning_lead_p90_seconds,
        lm.complete_fill_eq_p50,
        lm.complete_fill_eq_p75,
        lm.complete_fill_eq_p90,
        lm.cost_complete_fill_coverage_among_warnings,
        lm.after_cost_outcome_coverage_among_warnings,
        lm.median_after_cost_net_return,
    )
    right_values = (
        rm.definitely_early_warning_recall,
        rm.actionable_entry_recall,
        rm.warning_lead_p50_seconds,
        rm.warning_lead_p75_seconds,
        rm.warning_lead_p90_seconds,
        rm.complete_fill_eq_p50,
        rm.complete_fill_eq_p75,
        rm.complete_fill_eq_p90,
        rm.cost_complete_fill_coverage_among_warnings,
        rm.after_cost_outcome_coverage_among_warnings,
        rm.median_after_cost_net_return,
    )
    if any(value is None for value in (*left_values, *right_values)):
        return False
    if (
        left.family_budget_status is FamilyBudgetStatus.FAIL
        and right.family_budget_status is FamilyBudgetStatus.PASS
    ):
        return False
    no_worse = (
        left.family_budget_status is FamilyBudgetStatus.PASS
        or right.family_budget_status is FamilyBudgetStatus.FAIL
    ) and (
        lm.definitely_early_warning_recall >= rm.definitely_early_warning_recall
        and lm.actionable_entry_recall >= rm.actionable_entry_recall
        and lm.warning_lead_p50_seconds >= rm.warning_lead_p50_seconds
        and lm.warning_lead_p75_seconds >= rm.warning_lead_p75_seconds
        and lm.warning_lead_p90_seconds >= rm.warning_lead_p90_seconds
        and lm.complete_fill_eq_p50 <= rm.complete_fill_eq_p50
        and lm.complete_fill_eq_p75 <= rm.complete_fill_eq_p75
        and lm.complete_fill_eq_p90 <= rm.complete_fill_eq_p90
        and lm.cost_complete_fill_coverage_among_warnings
        >= rm.cost_complete_fill_coverage_among_warnings
        and lm.after_cost_outcome_coverage_among_warnings
        >= rm.after_cost_outcome_coverage_among_warnings
        and lm.median_after_cost_net_return >= rm.median_after_cost_net_return
    )
    if not no_worse:
        return False
    strict = (
        left.family_budget_status is FamilyBudgetStatus.PASS
        and right.family_budget_status is FamilyBudgetStatus.FAIL
    ) or any(a > b for a, b in (
        (lm.definitely_early_warning_recall, rm.definitely_early_warning_recall),
        (lm.actionable_entry_recall, rm.actionable_entry_recall),
        (lm.warning_lead_p50_seconds, rm.warning_lead_p50_seconds),
        (lm.warning_lead_p75_seconds, rm.warning_lead_p75_seconds),
        (lm.warning_lead_p90_seconds, rm.warning_lead_p90_seconds),
        (rm.complete_fill_eq_p50, lm.complete_fill_eq_p50),
        (rm.complete_fill_eq_p75, lm.complete_fill_eq_p75),
        (rm.complete_fill_eq_p90, lm.complete_fill_eq_p90),
        (
            lm.cost_complete_fill_coverage_among_warnings,
            rm.cost_complete_fill_coverage_among_warnings,
        ),
        (
            lm.after_cost_outcome_coverage_among_warnings,
            rm.after_cost_outcome_coverage_among_warnings,
        ),
        (lm.median_after_cost_net_return, rm.median_after_cost_net_return),
    ))
    return strict
