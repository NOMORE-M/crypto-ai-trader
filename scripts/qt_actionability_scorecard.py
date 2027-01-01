#!/usr/bin/env python3
"""Research-only warning/actionability scorecards; never reads market data.

Consumes the already-resolved #489 onset/observability report and the
#482 family-wide false-alert result. It does not label outcomes, inspect
candles, generate forecasts, fit models, or select production thresholds.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_CEILING, Decimal
from enum import StrEnum
from types import MappingProxyType
from typing import Literal

from crypto_trader.q_t_labels import QTOutcomeState
from crypto_trader.q_t_trial_ledger import (
    TRIAL_PARTITIONS,
    TrialLedger,
    TrialOutcome,
    TrialPartition,
    TrialRegistration,
    registration_fingerprint,
)
from crypto_trader.q_t_onset_observability import (
    QTOnsetDisposition,
    QTOnsetEpisode,
    QTOnsetExecutionStatus,
    QTOnsetObservabilityReport,
    QTOnsetStratumMetrics,
    QTOnsetSupportStatus,
    QTTargetOnsetType,
    classify_qt_target_onset,
)

SCORECARD_ID = "q_t_warning_actionability_scorecard_v1"
FAMILY_FALSE_ALERT_BUDGET = Decimal("0.1")
MINIMUM_LEAD_MINUTES = (0, 5, 10, 15, 30)
_INTRABAR_TARGET_WIDTH = timedelta(minutes=5) - timedelta(milliseconds=1)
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


class IntentEvidenceStatus(StrEnum):
    VERIFIED = "VERIFIED"
    UNKNOWN = "UNKNOWN"


class FirstWarningState(StrEnum):
    """Distinguish a real no-alert policy result from unavailable evidence."""

    WARNING = "WARNING"
    NO_WARNING = "NO_WARNING"
    UNKNOWN = "UNKNOWN"


class PairedLeadStatus(StrEnum):
    EVALUABLE = "EVALUABLE"
    NOT_EVALUABLE = "NOT_EVALUABLE"


@dataclass(frozen=True, slots=True)
class FirstWarningEvidence:
    state: FirstWarningState
    available_at: datetime | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.state, FirstWarningState):
            raise ScorecardError("paired_lead_warning_state_invalid")
        if self.state is not FirstWarningState.WARNING and self.available_at is not None:
            raise ScorecardError("non_warning_state_cannot_have_availability_time")


@dataclass(frozen=True, slots=True)
class PairedLeadEpisodeEvidence:
    """Paired policy evidence for one physical Q episode and one exact H/tau."""

    q_episode_id: str
    horizon_name: str
    tau_id: str
    target_touch_lower_bound_at: datetime | None
    target_touch_upper_bound_at: datetime | None
    reference_warning: FirstWarningEvidence
    challenger_warning: FirstWarningEvidence
    minimum_lead: timedelta
    horizon_complete: bool = True
    tau_overlap: bool = False
    outcome_resolved: bool = True

    def __post_init__(self) -> None:
        identities = (self.q_episode_id, self.horizon_name, self.tau_id)
        if any(not isinstance(value, str) or not value.strip() for value in identities):
            raise ScorecardError("paired_lead_episode_identity_required")
        if not isinstance(self.reference_warning, FirstWarningEvidence):
            raise ScorecardError("paired_lead_reference_warning_invalid")
        if not isinstance(self.challenger_warning, FirstWarningEvidence):
            raise ScorecardError("paired_lead_challenger_warning_invalid")
        if not isinstance(self.minimum_lead, timedelta) or self.minimum_lead < timedelta(0):
            raise ScorecardError("paired_lead_minimum_must_be_nonnegative")


@dataclass(frozen=True, slots=True)
class PairedLeadIdentificationResult:
    q_episode_id: str
    horizon_name: str
    tau_id: str
    status: PairedLeadStatus
    lower_bound: int | None
    upper_bound: int | None
    reason: str | None = None


def paired_minimum_lead_identification(
    evidence: PairedLeadEpisodeEvidence,
) -> PairedLeadIdentificationResult:
    """Return sharp paired lead-difference bounds for one physical Q episode.

    The difference is challenger minus reference. A value of +1 means only
    the challenger qualifies at a feasible onset; -1 means only reference
    qualifies. The strict rule is T > warning_available_at + minimum_lead.
    """
    def not_evaluable(reason: str) -> PairedLeadIdentificationResult:
        return PairedLeadIdentificationResult(
            evidence.q_episode_id,
            evidence.horizon_name,
            evidence.tau_id,
            PairedLeadStatus.NOT_EVALUABLE,
            None,
            None,
            reason,
        )

    if not evidence.horizon_complete:
        return not_evaluable("incomplete_horizon")
    if evidence.tau_overlap:
        return not_evaluable("tau_overlap")
    if not evidence.outcome_resolved:
        return not_evaluable("unresolved_outcome")

    lower = evidence.target_touch_lower_bound_at
    upper = evidence.target_touch_upper_bound_at
    if not isinstance(lower, datetime) or not isinstance(upper, datetime):
        return not_evaluable("target_touch_interval_missing")
    if (
        lower.tzinfo is None
        or lower.utcoffset() is None
        or upper.tzinfo is None
        or upper.utcoffset() is None
        or upper < lower
    ):
        return not_evaluable("target_touch_interval_invalid")

    reference = evidence.reference_warning
    challenger = evidence.challenger_warning
    if (
        reference.state is FirstWarningState.UNKNOWN
        or challenger.state is FirstWarningState.UNKNOWN
    ):
        return not_evaluable("warning_evidence_unknown")
    for warning in (reference, challenger):
        if warning.state is FirstWarningState.WARNING:
            available = warning.available_at
            if (
                not isinstance(available, datetime)
                or available.tzinfo is None
                or available.utcoffset() is None
            ):
                return not_evaluable("warning_availability_missing_or_naive")

    reference_available = reference.available_at
    challenger_available = challenger.available_at
    reference_cutoff = (
        reference_available + evidence.minimum_lead
        if (
            reference.state is FirstWarningState.WARNING
            and reference_available is not None
        )
        else None
    )
    challenger_cutoff = (
        challenger_available + evidence.minimum_lead
        if (
            challenger.state is FirstWarningState.WARNING
            and challenger_available is not None
        )
        else None
    )

    if reference_cutoff is None:
        if challenger_cutoff is None:
            bounds = (0, 0)
        elif lower > challenger_cutoff:
            bounds = (1, 1)
        elif upper <= challenger_cutoff:
            bounds = (0, 0)
        else:
            bounds = (0, 1)
    elif challenger_cutoff is None:
        if lower > reference_cutoff:
            bounds = (-1, -1)
        elif upper <= reference_cutoff:
            bounds = (0, 0)
        else:
            bounds = (-1, 0)
    elif reference_cutoff == challenger_cutoff:
        bounds = (0, 0)
    elif challenger_cutoff < reference_cutoff:
        if lower > challenger_cutoff and upper <= reference_cutoff:
            bounds = (1, 1)
        elif upper <= challenger_cutoff or lower > reference_cutoff:
            bounds = (0, 0)
        else:
            bounds = (0, 1)
    else:
        if lower > reference_cutoff and upper <= challenger_cutoff:
            bounds = (-1, -1)
        elif upper <= reference_cutoff or lower > challenger_cutoff:
            bounds = (0, 0)
        else:
            bounds = (-1, 0)

    return PairedLeadIdentificationResult(
        evidence.q_episode_id,
        evidence.horizon_name,
        evidence.tau_id,
        PairedLeadStatus.EVALUABLE,
        bounds[0],
        bounds[1],
    )


def identify_paired_minimum_lead_cohort(
    episodes: Sequence[PairedLeadEpisodeEvidence],
) -> tuple[PairedLeadIdentificationResult, ...]:
    """Evaluate one exact H/tau cohort without counting cells as episodes."""
    if not episodes:
        return ()
    horizon = episodes[0].horizon_name
    tau = episodes[0].tau_id
    minimum_lead = episodes[0].minimum_lead
    seen: set[str] = set()
    results: list[PairedLeadIdentificationResult] = []
    for episode in episodes:
        if episode.q_episode_id in seen:
            raise ScorecardError("paired_lead_duplicate_physical_episode")
        if episode.horizon_name != horizon or episode.tau_id != tau:
            raise ScorecardError("paired_lead_cohort_mixes_horizon_or_tau")
        if episode.minimum_lead != minimum_lead:
            raise ScorecardError("paired_lead_cohort_mixes_minimum_lead")
        seen.add(episode.q_episode_id)
        results.append(paired_minimum_lead_identification(episode))
    return tuple(results)


@dataclass(frozen=True, slots=True)
class CompleteFillIntentEvidence:
    """Typed warning-linked intent and complete timestamp sequence for a filled BUY."""

    q_episode_id: str
    horizon_name: str
    tau_id: str
    onset_type: QTTargetOnsetType
    intent_evidence_status: IntentEvidenceStatus
    warning_id: str | None
    forecast_available_at: datetime | None
    warning_available_at: datetime | None
    intent_created_at: datetime | None
    intent_expires_at: datetime | None
    order_submitted_at: datetime | None
    target_touch_lower_bound_at: datetime
    target_touch_upper_bound_at: datetime
    fill_slice_available_at: tuple[datetime, ...]
    entry_low_quality: Decimal
    entry_unit_value: Decimal
    maximum_entry_unit_cost: Decimal
    filled_quantity: Decimal
    rounded_quantity: Decimal
    entry_fill_complete: bool
    entry_fee_complete: bool
    entry_order_side: str
    fee_rounding_provenance_id: str
    source_row_id: str
    replay_id: str

    def __post_init__(self) -> None:
        identities = (
            self.q_episode_id, self.horizon_name, self.tau_id,
            self.fee_rounding_provenance_id, self.source_row_id, self.replay_id,
        )
        if any(not isinstance(value, str) or not value.strip() for value in identities):
            raise ScorecardError("complete_fill_identity_and_cost_provenance_required")
        if not isinstance(self.onset_type, QTTargetOnsetType):
            raise ScorecardError("complete_fill_onset_type_invalid")
        if not isinstance(self.intent_evidence_status, IntentEvidenceStatus):
            raise ScorecardError("complete_fill_intent_status_invalid")
        if (
            self.entry_fill_complete is not True
            or self.entry_fee_complete is not True
            or self.entry_order_side != "BUY"
        ):
            raise ScorecardError("complete_fill_requires_fee_complete_spot_buy")
        if (
            not isinstance(self.entry_low_quality, Decimal)
            or not self.entry_low_quality.is_finite()
            or not Decimal("0") <= self.entry_low_quality <= Decimal("1")
        ):
            raise ScorecardError("complete_fill_entry_eq_invalid")
        for name in ("entry_unit_value", "maximum_entry_unit_cost",
                     "filled_quantity", "rounded_quantity"):
            value = getattr(self, name)
            if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
                raise ScorecardError(f"complete_fill_{name}_invalid")
        if self.filled_quantity != self.rounded_quantity:
            raise ScorecardError("complete_fill_quantity_rounding_mismatch")

        def utc(value: datetime, name: str) -> datetime:
            if value.tzinfo is None or value.utcoffset() is None:
                raise ScorecardError(f"{name}_must_be_timezone_aware")
            return value.astimezone(UTC)

        lower = utc(self.target_touch_lower_bound_at, "target_touch_lower_bound_at")
        upper = utc(self.target_touch_upper_bound_at, "target_touch_upper_bound_at")
        if upper < lower:
            raise ScorecardError("complete_fill_target_interval_invalid")
        expected_width = (
            timedelta(0)
            if self.onset_type is QTTargetOnsetType.OPEN_THROUGH_TARGET
            else _INTRABAR_TARGET_WIDTH
        )
        if upper - lower != expected_width:
            raise ScorecardError("complete_fill_target_interval_onset_mismatch")
        object.__setattr__(self, "target_touch_lower_bound_at", lower)
        object.__setattr__(self, "target_touch_upper_bound_at", upper)
        if not self.fill_slice_available_at:
            raise ScorecardError("complete_fill_requires_every_fill_slice_timestamp")
        fills = tuple(
            utc(value, "fill_slice_available_at")
            for value in self.fill_slice_available_at
        )
        if tuple(sorted(fills)) != fills:
            raise ScorecardError("fill_slice_timestamps_must_be_ordered")
        object.__setattr__(self, "fill_slice_available_at", fills)

        optional_times = (
            ("forecast_available_at", self.forecast_available_at),
            ("warning_available_at", self.warning_available_at),
            ("intent_created_at", self.intent_created_at),
            ("intent_expires_at", self.intent_expires_at),
            ("order_submitted_at", self.order_submitted_at),
        )
        for name, value in optional_times:
            if value is not None:
                object.__setattr__(self, name, utc(value, name))
        if (
            self.forecast_available_at is None
            or self.warning_available_at is None
            or not (
                self.forecast_available_at <= self.warning_available_at < lower
            )
            or any(value < self.warning_available_at for value in fills)
        ):
            raise ScorecardError("complete_fill_warning_timing_not_definitely_early")
        if self.intent_evidence_status is IntentEvidenceStatus.VERIFIED:
            required_times = (
                self.intent_created_at, self.intent_expires_at,
                self.order_submitted_at,
            )
            if (
                not isinstance(self.warning_id, str)
                or not self.warning_id.strip()
                or any(value is None for value in required_times)
            ):
                raise ScorecardError(
                    "verified_intent_requires_warning_and_order_timestamps"
                )
            assert self.intent_created_at is not None
            assert self.order_submitted_at is not None
            if (
                self.intent_created_at < self.warning_available_at
                or self.order_submitted_at < self.intent_created_at
                or any(value < self.order_submitted_at for value in fills)
            ):
                raise ScorecardError("warning_intent_fill_timeline_invalid")
        # Partial timestamps are retained as evidence but never make an UNKNOWN
        # intent valid or actionable. The caller must not impute missing times.

    @property
    def source_actionable(self) -> bool:
        return (
            self.fill_slice_available_at[0] < self.target_touch_lower_bound_at
            and self.entry_unit_value <= self.maximum_entry_unit_cost
            and self.entry_low_quality < Decimal(1) / Decimal(3)
        )

    @property
    def intent_is_valid(self) -> bool:
        if self.intent_evidence_status is not IntentEvidenceStatus.VERIFIED:
            return False
        assert self.intent_expires_at is not None
        assert self.order_submitted_at is not None
        return (
            self.intent_expires_at > self.order_submitted_at
            and all(
                value < self.intent_expires_at
                for value in self.fill_slice_available_at
            )
        )

    @property
    def actionable(self) -> bool:
        return (
            self.source_actionable
            and self.intent_is_valid
            and all(
                value < self.target_touch_lower_bound_at
                for value in self.fill_slice_available_at
            )
        )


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
    warning_recall_by_minimum_lead: Mapping[str, Decimal | None]
    actionable_entry_count: int
    actionable_entry_recall: Decimal | None
    unfilled_warning_count: int
    filled_not_actionable_warning_count: int
    execution_unknown_count: int
    complete_fill_count: int
    intent_unknown_fill_count: int
    intent_expired_fill_count: int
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
    warning_recall_by_minimum_lead: Mapping[str, Decimal | None]
    complete_fill_count: int
    intent_unknown_fill_count: int
    intent_expired_fill_count: int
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
    trial_id: str | None = None
    registration_fingerprint: str | None = None

    @property
    def family_budget_status(self) -> FamilyBudgetStatus:
        return self.family_false_alert.budget_status


@dataclass(frozen=True, slots=True)
class TrialSplitProvenance:
    """Ledger-backed selection context; caller status strings are not evidence."""

    ledger: TrialLedger
    frozen_baseline_candidate_id: str
    selection_partition: Literal["threshold_fit"] = "threshold_fit"


def bind_candidate_frontier_to_trial(
    frontier: CandidateQualityFrontier,
    ledger: TrialLedger,
    trial_id: str,
) -> CandidateQualityFrontier:
    """Bind a scorecard frontier to one actual immutable registration identity."""
    if not isinstance(ledger, TrialLedger):
        raise SelectionBlocked("typed_immutable_trial_ledger_required")
    if not isinstance(trial_id, str) or not trial_id.strip():
        raise SelectionBlocked("candidate_trial_id_required")
    matches = tuple(item for item in ledger.registrations if item.trial_id == trial_id)
    if len(matches) != 1:
        raise SelectionBlocked("candidate_trial_id_must_resolve_to_one_registration")
    registration = matches[0]
    if registration.candidate_id != frontier.candidate_id:
        raise SelectionBlocked("candidate_id_does_not_match_registered_trial")
    return replace(
        frontier,
        trial_id=trial_id,
        registration_fingerprint=registration_fingerprint(registration),
    )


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
            raise ScorecardError(
                "after_cost_outcome_requires_complete_entry_exit_and_fee_costs"
            )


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


def _warning_recall_curve(
    warning_leads: Sequence[Decimal],
    denominator: int,
    *,
    evaluable: bool,
) -> Mapping[str, Decimal | None]:
    """R(m): fraction of all early targets with a warning at least m minutes early."""
    return MappingProxyType(
        {
            f"{minutes}m": (
                Decimal(
                    sum(value >= Decimal(minutes * 60) for value in warning_leads)
                ) / Decimal(denominator)
                if evaluable and denominator > 0
                else None
            )
            for minutes in MINIMUM_LEAD_MINUTES
        }
    )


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
    if stratum.support_status is QTOnsetSupportStatus.EVALUABLE:
        if len(stratum.warning_lead_seconds) != stratum.definitely_early_warning_count:
            raise ScorecardError("warning_lead_samples_do_not_match_warning_count")
        if any(
            not isinstance(value, Decimal) or not value.is_finite() or value <= 0
            for value in stratum.warning_lead_seconds
        ):
            raise ScorecardError("warning_lead_values_invalid")
    elif (
        stratum.warning_lead_seconds
        or stratum.warning_lead_p50_seconds is not None
        or stratum.warning_lead_p75_seconds is not None
        or stratum.warning_lead_p90_seconds is not None
    ):
        raise ScorecardError("not_evaluable_onset_must_hide_warning_lead_distribution")
    if stratum.support_status is QTOnsetSupportStatus.NOT_EVALUABLE and (
        stratum.definitely_early_warning_recall is not None
        or stratum.actionable_entry_recall is not None
    ):
        raise ScorecardError("not_evaluable_onset_must_hide_recall_metrics")
    if stratum.support_status is QTOnsetSupportStatus.NOT_EVALUABLE and (
        stratum.complete_fill_eq_p50 is not None
        or stratum.complete_fill_eq_p75 is not None
        or stratum.complete_fill_eq_p90 is not None
        or stratum.cost_complete_coverage_among_warnings is not None
    ):
        raise ScorecardError("not_evaluable_onset_must_hide_eq_and_fill_coverage")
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
    *,
    actionable_count: int,
    expired_actionable_count: int,
    unknown_actionable_count: int,
    intent_unknown_fill_count: int,
    intent_expired_fill_count: int,
) -> OnsetScorecardMetrics:
    adjusted_decomposition = {
        key.value: value for key, value in stratum.decomposition.items()
    }
    adjusted_decomposition[QTOnsetDisposition.ACTIONABLE_ENTRY.value] -= (
        expired_actionable_count + unknown_actionable_count
    )
    adjusted_decomposition[QTOnsetDisposition.EARLY_WARNING_NOT_ACTIONABLE.value] += (
        expired_actionable_count
    )
    adjusted_decomposition[QTOnsetDisposition.EXECUTION_UNKNOWN.value] += (
        unknown_actionable_count
    )
    if any(value < 0 for value in adjusted_decomposition.values()):
        raise ScorecardError("onset_intent_decomposition_adjustment_invalid")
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
        warning_recall_by_minimum_lead=_warning_recall_curve(
            stratum.warning_lead_seconds,
            stratum.definite_early_event_count,
            evaluable=stratum.support_status is QTOnsetSupportStatus.EVALUABLE,
        ),
        actionable_entry_count=actionable_count,
        actionable_entry_recall=(
            Decimal(actionable_count) / Decimal(stratum.definite_early_event_count)
            if stratum.support_status is QTOnsetSupportStatus.EVALUABLE
            and stratum.definite_early_event_count
            else None
        ),
        unfilled_warning_count=stratum.unfilled_warning_count,
        filled_not_actionable_warning_count=(
            stratum.filled_not_actionable_warning_count + expired_actionable_count
        ),
        execution_unknown_count=(
            stratum.execution_unknown_count + unknown_actionable_count
        ),
        complete_fill_count=stratum.complete_fill_count,
        intent_unknown_fill_count=intent_unknown_fill_count,
        intent_expired_fill_count=intent_expired_fill_count,
        cost_complete_fill_coverage_among_warnings=(
            stratum.cost_complete_coverage_among_warnings
        ),
        complete_fill_eq_p50=stratum.complete_fill_eq_p50,
        complete_fill_eq_p75=stratum.complete_fill_eq_p75,
        complete_fill_eq_p90=stratum.complete_fill_eq_p90,
        decomposition=MappingProxyType(adjusted_decomposition),
    )


def _validate_frontier_inputs(
    candidate_id: str,
    population_fingerprint: str,
    onset_report: QTOnsetObservabilityReport,
    onset_episodes: Sequence[QTOnsetEpisode],
    complete_eligible_utc_days: Sequence[date],
    family_false_alert: FamilyFalseAlertEvidence,
    after_cost_outcomes: Sequence[AfterCostOutcome],
    complete_fill_intent_evidence: Sequence[CompleteFillIntentEvidence],
) -> tuple[str, str, Mapping[QTTargetOnsetType, QTOnsetStratumMetrics]]:
    if not isinstance(candidate_id, str) or not candidate_id.strip():
        raise ScorecardError("candidate_id_required")
    if (
        not isinstance(population_fingerprint, str)
        or not population_fingerprint.strip()
    ):
        raise ScorecardError("population_fingerprint_required")
    if not isinstance(onset_report, QTOnsetObservabilityReport):
        raise ScorecardError("onset_report_must_use_qt_onset_observability_contract")
    if not isinstance(onset_episodes, Sequence) or any(
        not isinstance(value, QTOnsetEpisode) for value in onset_episodes
    ):
        raise ScorecardError("onset_episodes_must_use_qt_onset_episode_records")
    if not isinstance(complete_eligible_utc_days, Sequence) or any(
        not isinstance(day, date) or isinstance(day, datetime)
        for day in complete_eligible_utc_days
    ):
        raise ScorecardError("complete_eligible_utc_days_invalid")
    eligible_days = frozenset(complete_eligible_utc_days)
    if len(eligible_days) != len(complete_eligible_utc_days):
        raise ScorecardError("complete_eligible_utc_days_must_be_unique")
    if len(onset_episodes) != onset_report.input_episode_count:
        raise ScorecardError("onset_episode_input_count_must_match_report")
    if not isinstance(family_false_alert, FamilyFalseAlertEvidence):
        raise ScorecardError("family_false_alert_evidence_required")
    if any(not isinstance(value, AfterCostOutcome) for value in after_cost_outcomes):
        raise ScorecardError("after_cost_outcomes_must_use_typed_evidence")
    if any(
        not isinstance(value, CompleteFillIntentEvidence)
        for value in complete_fill_intent_evidence
    ):
        raise ScorecardError("complete_fill_intent_evidence_must_be_typed")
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
    if (
        len(set(episode_ids)) != len(episode_ids)
        or len(set(replay_ids)) != len(replay_ids)
    ):
        raise ScorecardError("after_cost_outcomes_must_be_unique_by_episode_and_replay")
    day_counts = {item.complete_eligible_utc_day_count for item in onset_report.strata}
    week_counts = {item.complete_utc_week_count for item in onset_report.strata}
    if len(day_counts) != 1 or len(week_counts) != 1:
        raise ScorecardError("onset_strata_must_share_complete_day_and_week_support")
    if family_false_alert.complete_eligible_utc_day_count != next(iter(day_counts)):
        raise ScorecardError("family_false_alert_days_must_match_onset_cohort_days")
    if len(eligible_days) != next(iter(day_counts)):
        raise ScorecardError("complete_eligible_utc_days_must_match_onset_report")
    for stratum in onset_report.strata:
        _validate_stratum(stratum, horizon_name, tau_id)

    # Bind the aggregate #489 report and every intent sidecar to the same
    # immutable row-level episode inputs. Aggregate counts alone cannot prove
    # that source-row/replay identities or fill timestamps belong to an episode.
    source_by_key: dict[tuple[str, str, str], QTOnsetEpisode] = {}
    for source_episode in onset_episodes:
        key = (
            source_episode.q_episode_id,
            source_episode.horizon_name,
            source_episode.tau_id,
        )
        if key in source_by_key:
            raise ScorecardError("onset_episode_records_must_be_unique")
        source_by_key[key] = source_episode

    expected_variants = {(horizon_name, tau_id)}
    source_variants = {
        (item.horizon_name, item.tau_id) for item in onset_episodes
    }
    if source_variants != expected_variants:
        raise ScorecardError("onset_episode_source_must_match_one_exact_h_tau")

    source_targets: dict[QTTargetOnsetType, list[QTOnsetEpisode]] = {
        onset: [] for onset in (
            QTTargetOnsetType.OPEN_THROUGH_TARGET,
            QTTargetOnsetType.INTRABAR_TARGET_TOUCH,
        )
    }
    for source_episode in onset_episodes:
        if (
            source_episode.episode_start_feature_as_of.date() not in eligible_days
            or source_episode.horizon_name != horizon_name
            or source_episode.tau_id != tau_id
            or source_episode.outcome_state not in (
                QTOutcomeState.EARLY_TARGET,
                QTOutcomeState.LATE_TARGET,
            )
        ):
            continue
        onset = classify_qt_target_onset(
            source_episode.outcome_state,
            source_episode.target_touch_lower_bound_at,
            source_episode.target_touch_upper_bound_at,
        )
        if onset is not None:
            source_targets[onset].append(source_episode)

    expected_complete_fill_keys: set[tuple[str, str, str]] = set()
    for onset, stratum in by_onset.items():
        target_rows = source_targets[onset]
        if len(target_rows) != stratum.target_episode_count:
            raise ScorecardError("onset_episode_target_count_does_not_match_report")
        early_rows = [
            row for row in target_rows
            if row.outcome_state is QTOutcomeState.EARLY_TARGET
        ]
        late_rows = [
            row for row in target_rows
            if row.outcome_state is QTOutcomeState.LATE_TARGET
        ]
        if (
            len(early_rows) != stratum.definite_early_event_count
            or len(late_rows) != stratum.late_target_event_count
        ):
            raise ScorecardError("onset_episode_outcome_counts_do_not_match_report")
        if sum(
            row.first_definitely_early_warning_available_at is not None
            for row in early_rows
        ) != stratum.definitely_early_warning_count:
            raise ScorecardError("onset_episode_warning_count_does_not_match_report")
        complete_rows = [
            row for row in early_rows
            if row.execution_status is QTOnsetExecutionStatus.COMPLETE_FILLED
        ]
        if len(complete_rows) != stratum.complete_fill_count:
            raise ScorecardError("onset_episode_fill_count_does_not_match_report")
        expected_complete_fill_keys.update(
            (row.q_episode_id, row.horizon_name, row.tau_id)
            for row in complete_rows
        )

    intent_ids = [item.q_episode_id for item in complete_fill_intent_evidence]
    warning_ids = [
        item.warning_id for item in complete_fill_intent_evidence
        if item.warning_id is not None
    ]
    replay_identity_ids = [item.replay_id for item in complete_fill_intent_evidence]
    row_identity_ids = [item.source_row_id for item in complete_fill_intent_evidence]
    if (
        len(set(intent_ids)) != len(intent_ids)
        or len(set(warning_ids)) != len(warning_ids)
        or len(set(replay_identity_ids)) != len(replay_identity_ids)
        or len(set(row_identity_ids)) != len(row_identity_ids)
    ):
        raise ScorecardError("complete_fill_intent_ids_must_be_unique")
    sidecar_keys = {
        (item.q_episode_id, item.horizon_name, item.tau_id)
        for item in complete_fill_intent_evidence
    }
    if sidecar_keys - expected_complete_fill_keys:
        raise ScorecardError("complete_fill_intent_not_bound_to_onset_episode")
    if expected_complete_fill_keys - sidecar_keys:
        raise ScorecardError("one_intent_record_required_for_every_complete_fill")
    for intent in complete_fill_intent_evidence:
        key = (intent.q_episode_id, intent.horizon_name, intent.tau_id)
        matching_episode = source_by_key.get(key)
        if (
            matching_episode is None
            or matching_episode.execution_status is not QTOnsetExecutionStatus.COMPLETE_FILLED
        ):
            raise ScorecardError("complete_fill_intent_not_bound_to_onset_episode")
        expected_onset = classify_qt_target_onset(
            matching_episode.outcome_state,
            matching_episode.target_touch_lower_bound_at,
            matching_episode.target_touch_upper_bound_at,
        )
        if (
            expected_onset is not intent.onset_type
            or intent.source_row_id != matching_episode.entry_source_row_id
            or intent.replay_id != matching_episode.entry_replay_id
            or intent.forecast_available_at != matching_episode.first_forecast_available_at
            or (
                intent.warning_available_at
                != matching_episode.first_definitely_early_warning_available_at
            )
            or intent.target_touch_lower_bound_at != matching_episode.target_touch_lower_bound_at
            or intent.target_touch_upper_bound_at != matching_episode.target_touch_upper_bound_at
            or intent.fill_slice_available_at[0] != matching_episode.entry_fill_available_at
            or intent.entry_low_quality != matching_episode.entry_low_quality
            or intent.entry_unit_value != matching_episode.entry_unit_value
            or intent.maximum_entry_unit_cost != matching_episode.maximum_entry_unit_cost
            or intent.filled_quantity != matching_episode.filled_quantity
            or intent.rounded_quantity != matching_episode.rounded_quantity
            or intent.entry_fill_complete is not matching_episode.entry_fill_complete
            or intent.entry_fee_complete is not matching_episode.entry_fee_complete
            or intent.entry_order_side != matching_episode.entry_order_side
            or intent.fee_rounding_provenance_id != matching_episode.fee_rounding_provenance_id
        ):
            raise ScorecardError("complete_fill_intent_not_bound_to_onset_episode")
    for onset, stratum in by_onset.items():
        evidence = tuple(
            item for item in complete_fill_intent_evidence if item.onset_type is onset
        )
        if len(evidence) != stratum.complete_fill_count:
            raise ScorecardError("one_intent_record_required_for_every_complete_fill")
        if any(
            item.horizon_name != horizon_name or item.tau_id != tau_id
            for item in evidence
        ):
            raise ScorecardError("complete_fill_intent_horizon_tau_mismatch")
        if (
            stratum.support_status is QTOnsetSupportStatus.EVALUABLE
            and sorted(item.entry_low_quality for item in evidence)
            != sorted(stratum.complete_fill_eq_values)
        ):
            raise ScorecardError("complete_fill_intent_eq_values_do_not_reconcile")
        if (
            sum(item.source_actionable for item in evidence)
            != stratum.actionable_entry_count
        ):
            raise ScorecardError(
                "intent_evidence_does_not_reconcile_upstream_actionability"
            )
    by_intent_id = {item.q_episode_id: item for item in complete_fill_intent_evidence}
    for outcome in after_cost_outcomes:
        intent_evidence = by_intent_id.get(outcome.q_episode_id)
        if intent_evidence is None:
            raise ScorecardError("after_cost_outcome_missing_intent_evidence")
        if (
            not intent_evidence.intent_is_valid
            or outcome.replay_id != intent_evidence.replay_id
        ):
            raise ScorecardError("after_cost_outcome_has_expired_or_unverified_intent")
    return horizon_name, tau_id, MappingProxyType(by_onset)


def build_candidate_quality_frontier(
    *,
    candidate_id: str,
    population_fingerprint: str,
    onset_report: QTOnsetObservabilityReport,
    onset_episodes: Sequence[QTOnsetEpisode],
    complete_eligible_utc_days: Sequence[date],
    family_false_alert: FamilyFalseAlertEvidence,
    complete_fill_intent_evidence: Sequence[CompleteFillIntentEvidence] = (),
    after_cost_outcomes: Sequence[AfterCostOutcome] = (),
) -> CandidateQualityFrontier:
    """Build one exact-H/tau frontier bound to the authoritative #489 episode rows."""
    horizon_name, tau_id, by_onset = _validate_frontier_inputs(
        candidate_id,
        population_fingerprint,
        onset_report,
        onset_episodes,
        complete_eligible_utc_days,
        family_false_alert,
        after_cost_outcomes,
        complete_fill_intent_evidence,
    )
    required_onsets = (
        QTTargetOnsetType.OPEN_THROUGH_TARGET,
        QTTargetOnsetType.INTRABAR_TARGET_TOUCH,
    )

    definite_events = sum(
        item.definite_early_event_count for item in onset_report.strata
    )
    warnings = sum(item.definitely_early_warning_count for item in onset_report.strata)
    intent_by_onset = {
        onset: tuple(
            item for item in complete_fill_intent_evidence if item.onset_type is onset
        )
        for onset in (
            QTTargetOnsetType.OPEN_THROUGH_TARGET,
            QTTargetOnsetType.INTRABAR_TARGET_TOUCH,
        )
    }
    expired_actionable_by_onset = {
        onset: sum(
            item.source_actionable
            and item.intent_evidence_status is IntentEvidenceStatus.VERIFIED
            and not item.actionable
            for item in evidence
        )
        for onset, evidence in intent_by_onset.items()
    }
    unknown_actionable_by_onset = {
        onset: sum(item.source_actionable and
                   item.intent_evidence_status is IntentEvidenceStatus.UNKNOWN
                   for item in evidence)
        for onset, evidence in intent_by_onset.items()
    }
    expired_fill_count = sum(
        item.intent_evidence_status is IntentEvidenceStatus.VERIFIED
        and not item.intent_is_valid
        for item in complete_fill_intent_evidence
    )
    unknown_fill_count = sum(
        item.intent_evidence_status is IntentEvidenceStatus.UNKNOWN
        for item in complete_fill_intent_evidence
    )
    strict_actionable_by_onset = {
        onset: by_onset[onset].actionable_entry_count
        - expired_actionable_by_onset[onset]
        - unknown_actionable_by_onset[onset]
        for onset in intent_by_onset
    }
    actionable = sum(strict_actionable_by_onset.values())
    complete_fills = sum(item.complete_fill_count for item in onset_report.strata)
    unfilled = sum(item.unfilled_warning_count for item in onset_report.strata)
    filled_not_actionable = sum(
        item.filled_not_actionable_warning_count
        + expired_actionable_by_onset[item.onset_type]
        for item in onset_report.strata
    )
    execution_unknown = sum(
        item.execution_unknown_count
        + unknown_actionable_by_onset[item.onset_type]
        for item in onset_report.strata
    )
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
    for onset in strict_actionable_by_onset:
        expired = expired_actionable_by_onset[onset]
        unknown = unknown_actionable_by_onset[onset]
        decomposition[QTOnsetDisposition.ACTIONABLE_ENTRY] -= expired + unknown
        decomposition[QTOnsetDisposition.EARLY_WARNING_NOT_ACTIONABLE] += expired
        decomposition[QTOnsetDisposition.EXECUTION_UNKNOWN] += unknown
    if any(value < 0 for value in decomposition.values()):
        raise ScorecardError("intent_adjustment_breaks_disposition_decomposition")
    if sum(decomposition.values()) != definite_events:
        raise ScorecardError("intent_adjusted_decomposition_does_not_reconcile")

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
    lead_recall_curve = _warning_recall_curve(
        leads, definite_events, evaluable=recalls_available
    )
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
            onset.value: _onset_scorecard_metrics(
                by_onset[onset],
                actionable_count=strict_actionable_by_onset[onset],
                expired_actionable_count=expired_actionable_by_onset[onset],
                unknown_actionable_count=unknown_actionable_by_onset[onset],
                intent_unknown_fill_count=sum(
                    item.intent_evidence_status is IntentEvidenceStatus.UNKNOWN
                    for item in intent_by_onset[onset]
                ),
                intent_expired_fill_count=sum(
                    item.intent_evidence_status is IntentEvidenceStatus.VERIFIED
                    and not item.intent_is_valid
                    for item in intent_by_onset[onset]
                ),
            )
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
        warning_recall_by_minimum_lead=lead_recall_curve,
        complete_fill_count=complete_fills,
        intent_unknown_fill_count=unknown_fill_count,
        intent_expired_fill_count=expired_fill_count,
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


def _partition_manifest_signature(
    partitions: Sequence[TrialPartition],
) -> tuple[tuple[object, ...], ...]:
    return tuple(
        (
            partition.name,
            partition.manifest_id,
            partition.row_ids,
            partition.episode_ids,
            partition.utc_days,
            partition.iso_weeks,
            partition.start_at,
            partition.end_at,
            partition.point_in_time_input_fingerprint,
        )
        for partition in partitions
    )


def _validate_complete_trial_partitions(registration: TrialRegistration) -> None:
    partitions = registration.partitions
    if any(not isinstance(partition, TrialPartition) for partition in partitions):
        raise SelectionBlocked("typed_trial_partition_required")
    if tuple(partition.name for partition in partitions) != TRIAL_PARTITIONS:
        raise SelectionBlocked("all_six_frozen_trial_partitions_are_required_in_order")
    if len({partition.manifest_id for partition in partitions}) != len(TRIAL_PARTITIONS):
        raise SelectionBlocked("six_partition_manifest_ids_must_be_distinct")

    seen_rows: set[str] = set()
    seen_episodes: set[str] = set()
    seen_days: set[date] = set()
    seen_weeks: set[tuple[int, int]] = set()
    previous_end: datetime | None = None
    for partition in partitions:
        if (
            not partition.row_ids
            or not partition.episode_ids
            or not partition.utc_days
            or not partition.iso_weeks
            or not partition.manifest_id.strip()
            or not partition.point_in_time_input_fingerprint.strip()
            or partition.start_at is None
            or partition.end_at is None
        ):
            raise SelectionBlocked(
                "each_partition_requires_rows_episodes_days_weeks_window_and_input_fingerprint"
            )
        if partition.start_at.tzinfo is None or partition.end_at.tzinfo is None:
            raise SelectionBlocked("partition_windows_must_be_timezone_aware")
        if partition.start_at >= partition.end_at or (
            previous_end is not None and previous_end > partition.start_at
        ):
            raise SelectionBlocked("partition_time_windows_must_be_chronological_and_disjoint")
        if (
            seen_rows.intersection(partition.row_ids)
            or seen_episodes.intersection(partition.episode_ids)
            or seen_days.intersection(partition.utc_days)
            or seen_weeks.intersection(partition.iso_weeks)
        ):
            raise SelectionBlocked("partition_rows_episodes_days_and_weeks_must_not_overlap")
        seen_rows.update(partition.row_ids)
        seen_episodes.update(partition.episode_ids)
        seen_days.update(partition.utc_days)
        seen_weeks.update(partition.iso_weeks)
        previous_end = partition.end_at


def _validate_selection_provenance(
    candidates: Sequence[CandidateQualityFrontier],
    provenance: TrialSplitProvenance | None,
) -> None:
    if not isinstance(provenance, TrialSplitProvenance):
        raise SelectionBlocked("ledger_backed_trial_split_provenance_required")
    ledger = provenance.ledger
    if not isinstance(ledger, TrialLedger):
        raise SelectionBlocked("typed_immutable_trial_ledger_required")
    if provenance.selection_partition != "threshold_fit":
        raise SelectionBlocked("selection_must_use_threshold_fit_partition")
    if ledger.finalist_freeze is not None:
        raise SelectionBlocked("selection_registry_is_already_frozen")
    if ledger.validation_state != "SEALED" or ledger.validation_accesses:
        raise SelectionBlocked("validation_audit_must_remain_sealed_and_unopened_during_selection")
    if ledger.holdout_accesses:
        raise SelectionBlocked(
            "temporal_and_unseen_instrument_tests_must_remain_sealed_without_access_records"
        )

    registrations = ledger.registrations
    outcomes = ledger.outcomes
    if not registrations or any(not isinstance(item, TrialRegistration) for item in registrations):
        raise SelectionBlocked("registered_trial_records_required")
    if any(not isinstance(item, TrialOutcome) for item in outcomes):
        raise SelectionBlocked("typed_recorded_trial_outcomes_required")
    registration_ids = tuple(item.trial_id for item in registrations)
    outcome_ids = tuple(item.trial_id for item in outcomes)
    if len(set(registration_ids)) != len(registration_ids):
        raise SelectionBlocked("duplicate_registered_trial_ids_are_not_allowed")
    if len(set(outcome_ids)) != len(outcome_ids):
        raise SelectionBlocked("duplicate_trial_outcomes_are_not_allowed")
    if set(outcome_ids) != set(registration_ids):
        raise SelectionBlocked("every_registered_trial_requires_exactly_one_recorded_outcome")
    if ledger.study_id is None or any(
        registration.study_id != ledger.study_id for registration in registrations
    ):
        raise SelectionBlocked("ledger_study_id_must_match_every_registered_trial")

    candidate_ids = tuple(item.candidate_id for item in candidates)
    if not candidates or len(set(candidate_ids)) != len(candidate_ids):
        raise SelectionBlocked("unique_candidate_frontiers_required")
    trial_ids = tuple(item.trial_id for item in candidates)
    if any(not isinstance(value, str) or not value.strip() for value in trial_ids):
        raise SelectionBlocked("every_candidate_frontier_requires_a_registered_trial_id")
    if len(set(trial_ids)) != len(trial_ids):
        raise SelectionBlocked("candidate_trial_ids_must_be_distinct")
    if (
        not isinstance(provenance.frozen_baseline_candidate_id, str)
        or provenance.frozen_baseline_candidate_id not in candidate_ids
    ):
        raise SelectionBlocked("frozen_baseline_candidate_must_be_in_trial_comparison")

    registrations_by_id = {item.trial_id: item for item in registrations}
    outcomes_by_id = {item.trial_id: item for item in outcomes}
    paired_registrations: list[TrialRegistration] = []
    first = candidates[0]
    first_registration: TrialRegistration | None = None
    for item in candidates:
        if (
            item.population_fingerprint != first.population_fingerprint
            or (item.horizon_name, item.tau_id) != (first.horizon_name, first.tau_id)
        ):
            raise SelectionBlocked("candidates_must_share_one_exact_population_and_h_tau")
        registration = registrations_by_id.get(item.trial_id or "")
        if registration is None:
            raise SelectionBlocked("candidate_trial_id_does_not_resolve_to_registered_trial")
        outcome = outcomes_by_id.get(item.trial_id or "")
        if outcome is None:
            raise SelectionBlocked("candidate_trial_outcome_missing")
        if outcome.disposition not in {"COMPLETED", "RETAINED"}:
            raise SelectionBlocked("candidate_trial_outcome_must_be_completed_or_retained")
        if outcome.evidence_origin != "SYNTHETIC_FIXTURE":
            raise SelectionBlocked(
                "market_and_unknown_evidence_are_locked_until_separate_authorisation"
            )
        if not registration.finalist_eligible:
            raise SelectionBlocked("registered_trial_is_not_finalist_eligible")
        if (
            registration.issue_number != 487
            or registration.issue_url != "https://github.com/NOMORE-M/crypto-ai-trader/issues/487"
            or registration.owner_lane != "W1"
        ):
            raise SelectionBlocked("registered_trial_issue_or_owner_does_not_match_scorecard_487")
        if registration.candidate_id != item.candidate_id:
            raise SelectionBlocked("candidate_id_does_not_match_registered_trial")
        if (
            registration.event_population_fingerprint != item.population_fingerprint
            or not registration.event_population_id
            or not registration.event_population_fingerprint
            or registration.horizon_tau_cells != ((item.horizon_name, item.tau_id),)
        ):
            raise SelectionBlocked(
                "registered_population_fingerprint_or_exact_h_tau_scope_mismatch"
            )
        if (
            not item.registration_fingerprint
            or item.registration_fingerprint != registration_fingerprint(registration)
        ):
            raise SelectionBlocked("candidate_registration_fingerprint_missing_or_mismatched")
        _validate_complete_trial_partitions(registration)
        paired_registrations.append(registration)
        if first_registration is None:
            first_registration = registration

    assert first_registration is not None
    first_signature = _partition_manifest_signature(first_registration.partitions)
    for registration in paired_registrations[1:]:
        scalar_fields = (
            "study_id",
            "event_population_id",
            "event_population_fingerprint",
            "label_version",
            "label_config_fingerprint",
            "horizon_tau_scope",
            "horizon_tau_cells",
            "primary_metric",
            "false_alert_budget_per_day",
            "false_alert_unit",
            "selection_rule",
        )
        if any(
            getattr(registration, name) != getattr(first_registration, name)
            for name in scalar_fields
        ):
            raise SelectionBlocked(
                "candidates_must_share_population_label_h_tau_and_selection_contracts"
            )
        if _partition_manifest_signature(registration.partitions) != first_signature:
            raise SelectionBlocked(
                "candidates_must_share_all_six_exact_partition_manifests_and_input_fingerprints"
            )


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
        or any(
            value is None
            for value in item.metrics.warning_recall_by_minimum_lead.values()
        )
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
    lead_curve = tuple(
        -_required_metric(
            metrics.warning_recall_by_minimum_lead[f"{minutes}m"],
            f"warning_recall_{minutes}m",
        )
        for minutes in MINIMUM_LEAD_MINUTES
    )
    return (
        -actionable,
        eq_p50,
        eq_p75,
        eq_p90,
        -lead_p50,
        -lead_p75,
        -lead_p90,
        *lead_curve,
        -cost_coverage,
        -after_cost_coverage,
        -median_after_cost,
        point_false_rate,
        item.candidate_id,
    )


def _warning_first_sort_key(item: CandidateQualityFrontier) -> tuple[object, ...]:
    metrics = item.metrics
    early_recall = _required_metric(
        metrics.definitely_early_warning_recall, "early_recall"
    )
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
    """Require zero warning-recall loss versus baseline, then maximize actionability."""
    _validate_selection_provenance(candidates, provenance)
    eligible = _selection_candidates(candidates)
    if isinstance(eligible, SelectionResult):
        return eligible
    assert provenance is not None
    baseline = next(
        item for item in candidates
        if item.candidate_id == provenance.frozen_baseline_candidate_id
    )
    if baseline not in eligible:
        return SelectionResult(
            SCORECARD_ID,
            SelectionStatus.NOT_EVALUABLE,
            None,
            (),
            "frozen_baseline_does_not_meet_validated_family_budget",
        )
    baseline_recall = _required_metric(
        baseline.metrics.definitely_early_warning_recall,
        "frozen_baseline_warning_recall",
    )
    non_inferior = tuple(
        item for item in eligible
        if _required_metric(
            item.metrics.definitely_early_warning_recall,
            "candidate_warning_recall",
        ) >= baseline_recall
    )
    selected = min(non_inferior, key=_mission_sort_key)
    return SelectionResult(
        SCORECARD_ID,
        SelectionStatus.SELECTED,
        selected.candidate_id,
        tuple(item.candidate_id for item in non_inferior),
        "family_budget_pass; zero_warning_recall_loss_vs_frozen_baseline; "
        "actionability_then_eq_lead_and_cost",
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
        set(lm.warning_recall_by_minimum_lead)
        != set(rm.warning_recall_by_minimum_lead)
        or any(
            lm.warning_recall_by_minimum_lead[key] is None
            or rm.warning_recall_by_minimum_lead[key] is None
            for key in lm.warning_recall_by_minimum_lead
        )
    ):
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
        _required_metric(
            lm.definitely_early_warning_recall, "left_warning_recall"
        )
        >= _required_metric(
            rm.definitely_early_warning_recall, "right_warning_recall"
        )
        and all(
            _required_metric(
                lm.warning_recall_by_minimum_lead[key], f"left_warning_recall_{key}"
            )
            >= _required_metric(
                rm.warning_recall_by_minimum_lead[key], f"right_warning_recall_{key}"
            )
            for key in lm.warning_recall_by_minimum_lead
        )
        and _required_metric(lm.actionable_entry_recall, "left_actionable_recall")
        >= _required_metric(rm.actionable_entry_recall, "right_actionable_recall")
        and _required_metric(lm.warning_lead_p50_seconds, "left_lead_p50")
        >= _required_metric(rm.warning_lead_p50_seconds, "right_lead_p50")
        and _required_metric(lm.warning_lead_p75_seconds, "left_lead_p75")
        >= _required_metric(rm.warning_lead_p75_seconds, "right_lead_p75")
        and _required_metric(lm.warning_lead_p90_seconds, "left_lead_p90")
        >= _required_metric(rm.warning_lead_p90_seconds, "right_lead_p90")
        and _required_metric(lm.complete_fill_eq_p50, "left_eq_p50")
        <= _required_metric(rm.complete_fill_eq_p50, "right_eq_p50")
        and _required_metric(lm.complete_fill_eq_p75, "left_eq_p75")
        <= _required_metric(rm.complete_fill_eq_p75, "right_eq_p75")
        and _required_metric(lm.complete_fill_eq_p90, "left_eq_p90")
        <= _required_metric(rm.complete_fill_eq_p90, "right_eq_p90")
        and _required_metric(
            lm.cost_complete_fill_coverage_among_warnings, "left_fill_coverage"
        )
        >= _required_metric(
            rm.cost_complete_fill_coverage_among_warnings, "right_fill_coverage"
        )
        and _required_metric(
            lm.after_cost_outcome_coverage_among_warnings, "left_after_cost_coverage"
        )
        >= _required_metric(
            rm.after_cost_outcome_coverage_among_warnings, "right_after_cost_coverage"
        )
        and _required_metric(
            lm.median_after_cost_net_return, "left_after_cost_return"
        )
        >= _required_metric(
            rm.median_after_cost_net_return, "right_after_cost_return"
        )
    )
    if not no_worse:
        return False
    strict = (
        left.family_budget_status is FamilyBudgetStatus.PASS
        and right.family_budget_status is FamilyBudgetStatus.FAIL
    ) or any(
        left_value > right_value
        for left_value, right_value in (
            (
                _required_metric(
                    lm.definitely_early_warning_recall, "left_warning_recall"
                ),
                _required_metric(
                    rm.definitely_early_warning_recall, "right_warning_recall"
                ),
            ),
            *(
                (
                    _required_metric(
                        lm.warning_recall_by_minimum_lead[key],
                        f"left_warning_recall_{key}",
                    ),
                    _required_metric(
                        rm.warning_recall_by_minimum_lead[key],
                        f"right_warning_recall_{key}",
                    ),
                )
                for key in lm.warning_recall_by_minimum_lead
            ),
            (
                _required_metric(lm.actionable_entry_recall, "left_actionable_recall"),
                _required_metric(rm.actionable_entry_recall, "right_actionable_recall"),
            ),
            (
                _required_metric(lm.warning_lead_p50_seconds, "left_lead_p50"),
                _required_metric(rm.warning_lead_p50_seconds, "right_lead_p50"),
            ),
            (
                _required_metric(lm.warning_lead_p75_seconds, "left_lead_p75"),
                _required_metric(rm.warning_lead_p75_seconds, "right_lead_p75"),
            ),
            (
                _required_metric(lm.warning_lead_p90_seconds, "left_lead_p90"),
                _required_metric(rm.warning_lead_p90_seconds, "right_lead_p90"),
            ),
            (
                _required_metric(rm.complete_fill_eq_p50, "right_eq_p50"),
                _required_metric(lm.complete_fill_eq_p50, "left_eq_p50"),
            ),
            (
                _required_metric(rm.complete_fill_eq_p75, "right_eq_p75"),
                _required_metric(lm.complete_fill_eq_p75, "left_eq_p75"),
            ),
            (
                _required_metric(rm.complete_fill_eq_p90, "right_eq_p90"),
                _required_metric(lm.complete_fill_eq_p90, "left_eq_p90"),
            ),
            (
                _required_metric(
                    lm.cost_complete_fill_coverage_among_warnings, "left_fill_coverage"
                ),
                _required_metric(
                    rm.cost_complete_fill_coverage_among_warnings, "right_fill_coverage"
                ),
            ),
            (
                _required_metric(
                    lm.after_cost_outcome_coverage_among_warnings,
                    "left_after_cost_coverage",
                ),
                _required_metric(
                    rm.after_cost_outcome_coverage_among_warnings,
                    "right_after_cost_coverage",
                ),
            ),
            (
                _required_metric(
                    lm.median_after_cost_net_return, "left_after_cost_return"
                ),
                _required_metric(
                    rm.median_after_cost_net_return, "right_after_cost_return"
                ),
            ),
        )
    )
    return strict
