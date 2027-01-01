"""Immutable research-trial registration and one-shot validation firewall.

The registry is a pure, caller-attested governance helper. It records a frozen
hypothesis before outcome access, keeps probability calibration separate from
threshold fitting, and makes validation/holdout access explicit. It does not
load data, verify external manifests, fit models, select thresholds or return
market outcomes.
"""
from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
from typing import Literal

TRIAL_PARTITIONS = (
    "train",
    "probability_calibration_fit",
    "threshold_fit",
    "validation_audit",
    "temporal_test",
    "unseen_instrument_test",
)
FALSE_ALERT_UNIT = "unique_q_episode_id_per_complete_eligible_cohort_utc_day"
FAMILY_FALSE_ALERT_BUDGET_PER_DAY = Decimal("0.1")

PartitionName = Literal[
    "train",
    "probability_calibration_fit",
    "threshold_fit",
    "validation_audit",
    "temporal_test",
    "unseen_instrument_test",
]
OwnerLane = Literal["W1", "W2", "SHARED"]
TrialKind = Literal[
    "METHODOLOGY",
    "MODEL_FORM",
    "FEATURE",
    "CALIBRATION",
    "ALERT_POLICY",
    "SCALING",
    "ABLATION",
    "DIAGNOSTIC",
]
RegistrationBasis = Literal[
    "ISSUE_TEXT_PRE_REGISTERED",
    "PROSPECTIVE_PRE_REGISTERED",
    "RETROSPECTIVE_IMPORT",
]
TrialDisposition = Literal[
    "COMPLETED",
    "RETAINED",
    "NULL",
    "REJECTED",
    "FAILED",
    "ABANDONED",
    "DUPLICATE",
    "SYNTHETIC_ONLY",
    "SUPERSEDED",
    "NOT_EVALUABLE",
]
ValidationState = Literal[
    "SEALED",
    "AUDITED_ONCE",
    "CONSUMED_AS_DEVELOPMENT",
]
ValidationMode = Literal["SINGLE_FINALIST_AUDIT", "COMPARATIVE_DEVELOPMENT"]
EvidenceOrigin = Literal["UNKNOWN", "SYNTHETIC_FIXTURE", "MARKET"]


class TrialLedgerError(ValueError):
    """Raised when a ledger mutation violates the frozen research protocol."""


def _required_text(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TrialLedgerError(f"{field_name} must be non-empty.")
    return value.strip()


def _unique_text(values: Sequence[str], field_name: str) -> tuple[str, ...]:
    result = tuple(values)
    if any(not isinstance(value, str) or not value.strip() for value in result):
        raise TrialLedgerError(f"{field_name} entries must be non-empty strings.")
    if len(set(result)) != len(result):
        raise TrialLedgerError(f"{field_name} entries must be unique.")
    return result


def _utc(value: datetime, field_name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise TrialLedgerError(f"{field_name} must be timezone-aware.")
    return value.astimezone(UTC)


def _optional_utc(value: datetime | None, field_name: str) -> datetime | None:
    return None if value is None else _utc(value, field_name)


@dataclass(frozen=True, slots=True)
class TrialPartition:
    """Caller-attested partition identity and row/event/time provenance."""

    name: PartitionName
    manifest_id: str
    point_in_time_input_fingerprint: str
    row_ids: tuple[str, ...] = ()
    episode_ids: tuple[str, ...] = ()
    utc_days: tuple[date, ...] = ()
    iso_weeks: tuple[tuple[int, int], ...] = ()
    start_at: datetime | None = None
    end_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.name not in TRIAL_PARTITIONS:
            raise TrialLedgerError("Unknown partition name.")
        object.__setattr__(self, "manifest_id", _required_text(self.manifest_id, "manifest_id"))
        object.__setattr__(self, "row_ids", _unique_text(self.row_ids, "row_ids"))
        object.__setattr__(self, "episode_ids", _unique_text(self.episode_ids, "episode_ids"))

        days = tuple(self.utc_days)
        if any(not isinstance(day, date) or isinstance(day, datetime) for day in days):
            raise TrialLedgerError("utc_days must contain date values.")
        if len(set(days)) != len(days):
            raise TrialLedgerError("utc_days must be unique.")
        if tuple(sorted(days)) != days:
            raise TrialLedgerError("utc_days must be in ascending order.")
        object.__setattr__(self, "utc_days", days)

        weeks = tuple(self.iso_weeks)
        if any(
            not isinstance(week, tuple)
            or len(week) != 2
            or isinstance(week[0], bool)
            or isinstance(week[1], bool)
            or not isinstance(week[0], int)
            or not isinstance(week[1], int)
            or not 1 <= week[0] <= 9999
            or not 1 <= week[1] <= 53
            for week in weeks
        ):
            raise TrialLedgerError("iso_weeks must contain (ISO year, ISO week) pairs.")
        if len(set(weeks)) != len(weeks):
            raise TrialLedgerError("iso_weeks must be unique.")
        if tuple(sorted(weeks)) != weeks:
            raise TrialLedgerError("iso_weeks must be in ascending order.")
        if bool(days) != bool(weeks):
            raise TrialLedgerError(
                "utc_days and iso_weeks must both be empty or both be populated."
            )
        if days and weeks:
            expected = {(day.isocalendar().year, day.isocalendar().week) for day in days}
            if expected != set(weeks):
                raise TrialLedgerError("iso_weeks must exactly describe the supplied utc_days.")
        object.__setattr__(self, "iso_weeks", weeks)

        start = _optional_utc(self.start_at, "start_at")
        end = _optional_utc(self.end_at, "end_at")
        if (start is None) != (end is None):
            raise TrialLedgerError("start_at and end_at must be supplied together.")
        if start is not None and end is not None and start >= end:
            raise TrialLedgerError("Partition start_at must precede end_at.")
        object.__setattr__(self, "start_at", start)
        object.__setattr__(self, "end_at", end)
        object.__setattr__(
            self,
            "point_in_time_input_fingerprint",
            _required_text(
                self.point_in_time_input_fingerprint,
                "point_in_time_input_fingerprint",
            ),
        )


@dataclass(frozen=True, slots=True)
class TrialRegistration:
    """Complete hypothesis specification frozen before outcome inspection."""

    study_id: str
    trial_id: str
    issue_number: int
    issue_url: str
    owner_lane: OwnerLane
    candidate_id: str
    parameterisation_id: str
    trial_kind: TrialKind
    registration_basis: RegistrationBasis
    preregistered_at: datetime
    candidate_formula_version: str
    model_form: str
    feature_set: tuple[str, ...]
    horizon_tau_scope: str
    event_population_id: str
    label_version: str
    label_config_fingerprint: str
    primary_metric: str
    false_alert_budget_per_day: Decimal
    false_alert_unit: str
    comparator_ids: tuple[str, ...]
    intended_subgroups: tuple[str, ...]
    expected_direction: str
    falsification_conditions: tuple[str, ...]
    selection_rule: str
    entry_gate: str
    model_artifact_id: str | None
    model_version: str | None
    training_data_cutoff: datetime | None
    feature_transform_fingerprint: str | None
    calibration_method: str
    class_support_policy_id: str
    report_template_id: str
    calibrator_artifact_id: str | None
    partitions: tuple[TrialPartition, ...]
    dependence_group_id: str
    event_population_fingerprint: str
    horizon_tau_cells: tuple[tuple[str, str], ...]
    finalist_eligible: bool = True
    duplicate_of_trial_id: str | None = None
    supersedes_trial_id: str | None = None

    def __post_init__(self) -> None:
        text_fields = (
            "study_id",
            "trial_id",
            "issue_url",
            "candidate_id",
            "parameterisation_id",
            "candidate_formula_version",
            "model_form",
            "horizon_tau_scope",
            "event_population_id",
            "event_population_fingerprint",
            "label_version",
            "label_config_fingerprint",
            "primary_metric",
            "false_alert_unit",
            "expected_direction",
            "selection_rule",
            "entry_gate",
            "calibration_method",
            "class_support_policy_id",
            "report_template_id",
            "dependence_group_id",
        )
        for field_name in text_fields:
            object.__setattr__(
                self,
                field_name,
                _required_text(getattr(self, field_name), field_name),
            )
        if (
            isinstance(self.issue_number, bool)
            or not isinstance(self.issue_number, int)
            or self.issue_number < 1
        ):
            raise TrialLedgerError("issue_number must be a positive integer.")
        if self.owner_lane not in {"W1", "W2", "SHARED"}:
            raise TrialLedgerError("owner_lane must be W1, W2 or SHARED.")
        if (
            not self.issue_url.startswith("https://")
            or f"/issues/{self.issue_number}" not in self.issue_url
        ):
            raise TrialLedgerError("issue_url must identify the registered HTTPS issue.")
        if not isinstance(self.finalist_eligible, bool):
            raise TrialLedgerError("finalist_eligible must be a boolean.")
        if self.trial_kind not in {
            "METHODOLOGY", "MODEL_FORM", "FEATURE", "CALIBRATION",
            "ALERT_POLICY", "SCALING", "ABLATION", "DIAGNOSTIC",
        }:
            raise TrialLedgerError("Unknown trial_kind.")
        if self.registration_basis not in {
            "ISSUE_TEXT_PRE_REGISTERED",
            "PROSPECTIVE_PRE_REGISTERED",
            "RETROSPECTIVE_IMPORT",
        }:
            raise TrialLedgerError("Unknown registration_basis.")
        if self.false_alert_unit != FALSE_ALERT_UNIT:
            raise TrialLedgerError("False-alert rate must use unique physical Q episodes per day.")
        budget = self.false_alert_budget_per_day
        if not isinstance(budget, Decimal) or not budget.is_finite():
            raise TrialLedgerError("false_alert_budget_per_day must be a finite Decimal.")
        if budget != FAMILY_FALSE_ALERT_BUDGET_PER_DAY:
            raise TrialLedgerError(
                "The family false-alert budget is frozen at 0.1 unique episodes/day."
            )
        object.__setattr__(
            self,
            "preregistered_at",
            _utc(self.preregistered_at, "preregistered_at"),
        )
        cutoff = _optional_utc(self.training_data_cutoff, "training_data_cutoff")
        object.__setattr__(self, "training_data_cutoff", cutoff)
        if (self.model_artifact_id is None) != (self.model_version is None):
            raise TrialLedgerError("Model artifact ID and version must both be present or absent.")
        artifact = self.model_artifact_id
        version = self.model_version
        if artifact is not None:
            object.__setattr__(
                self, "model_artifact_id", _required_text(artifact, "model_artifact_id")
            )
            object.__setattr__(
                self, "model_version", _required_text(version or "", "model_version")
            )
            if cutoff is None:
                raise TrialLedgerError("A model artifact requires a training_data_cutoff.")
        if self.calibrator_artifact_id is not None:
            object.__setattr__(
                self,
                "calibrator_artifact_id",
                _required_text(self.calibrator_artifact_id, "calibrator_artifact_id"),
            )
        if self.feature_transform_fingerprint is not None:
            object.__setattr__(
                self,
                "feature_transform_fingerprint",
                _required_text(self.feature_transform_fingerprint, "feature_transform_fingerprint"),
            )

        cells = tuple(self.horizon_tau_cells)
        normalized_cells: list[tuple[str, str]] = []
        for cell in cells:
            if not isinstance(cell, tuple) or len(cell) != 2:
                raise TrialLedgerError("horizon_tau_cells must contain exact (H, tau_id) pairs.")
            normalized_cells.append((
                _required_text(cell[0], "horizon_name"),
                _required_text(cell[1], "tau_id"),
            ))
        if not normalized_cells or len(set(normalized_cells)) != len(normalized_cells):
            raise TrialLedgerError("horizon_tau_cells must be non-empty and unique.")
        object.__setattr__(self, "horizon_tau_cells", tuple(normalized_cells))

        object.__setattr__(self, "feature_set", _unique_text(self.feature_set, "feature_set"))
        object.__setattr__(
            self,
            "comparator_ids",
            _unique_text(self.comparator_ids, "comparator_ids"),
        )
        object.__setattr__(
            self,
            "intended_subgroups",
            _unique_text(self.intended_subgroups, "intended_subgroups"),
        )
        object.__setattr__(
            self,
            "falsification_conditions",
            _unique_text(self.falsification_conditions, "falsification_conditions"),
        )
        if (
            not self.comparator_ids
            or not self.intended_subgroups
            or not self.falsification_conditions
        ):
            raise TrialLedgerError(
                "Comparators, subgroups and falsification conditions are required."
            )

        partitions = tuple(self.partitions)
        names = tuple(partition.name for partition in partitions)
        if names != TRIAL_PARTITIONS:
            raise TrialLedgerError("All six partitions are required in the frozen order.")
        manifests = tuple(partition.manifest_id for partition in partitions)
        if len(set(manifests)) != len(manifests):
            raise TrialLedgerError("Each partition must have a distinct manifest ID.")
        if any(part.start_at is None or part.end_at is None for part in partitions):
            raise TrialLedgerError("Every partition needs a frozen start_at and end_at window.")
        _validate_partition_disjointness(partitions)
        if cutoff is not None:
            train_end = partitions[0].end_at
            probability_calibration_start = partitions[1].start_at
            if train_end is None or probability_calibration_start is None:
                raise TrialLedgerError("TRAIN and probability-calibration windows are required.")
            if train_end > cutoff:
                raise TrialLedgerError(
                    "Model training cutoff cannot precede the TRAIN partition end."
                )
            if probability_calibration_start <= cutoff:
                raise TrialLedgerError(
                    "Probability-calibration rows must follow the frozen model training cutoff."
                )
        object.__setattr__(self, "partitions", partitions)

        if self.duplicate_of_trial_id is not None:
            object.__setattr__(
                self,
                "duplicate_of_trial_id",
                _required_text(self.duplicate_of_trial_id, "duplicate_of_trial_id"),
            )
            if self.duplicate_of_trial_id == self.trial_id:
                raise TrialLedgerError("A trial cannot be a duplicate of itself.")
        if self.supersedes_trial_id is not None:
            object.__setattr__(
                self,
                "supersedes_trial_id",
                _required_text(self.supersedes_trial_id, "supersedes_trial_id"),
            )
            if self.supersedes_trial_id == self.trial_id:
                raise TrialLedgerError("A trial cannot supersede itself.")


def _validate_partition_disjointness(partitions: Sequence[TrialPartition]) -> None:
    previous_end: datetime | None = None
    for partition in partitions:
        if partition.start_at is not None and partition.end_at is not None:
            if previous_end is not None and previous_end > partition.start_at:
                raise TrialLedgerError(
                    "Partition windows must be strictly chronological and disjoint."
                )
            previous_end = partition.end_at

    for attribute in ("row_ids", "episode_ids", "utc_days", "iso_weeks"):
        seen: set[object] = set()
        for partition in partitions:
            values = getattr(partition, attribute)
            current = set(values)
            if seen.intersection(current):
                raise TrialLedgerError(f"{attribute} cannot overlap across partitions.")
            seen.update(current)


@dataclass(frozen=True, slots=True)
class TrialOutcome:
    """One final recorded disposition for a pre-registered trial attempt."""

    trial_id: str
    disposition: TrialDisposition
    recorded_at: datetime
    summary: str
    evidence_ref: str | None = None
    result_manifest_id: str | None = None
    metric_summary_fingerprint: str | None = None
    evidence_origin: EvidenceOrigin = "UNKNOWN"

    def __post_init__(self) -> None:
        object.__setattr__(self, "trial_id", _required_text(self.trial_id, "trial_id"))
        if self.disposition not in {
            "COMPLETED", "RETAINED", "NULL", "REJECTED", "FAILED", "ABANDONED",
            "DUPLICATE", "SYNTHETIC_ONLY", "SUPERSEDED", "NOT_EVALUABLE",
        }:
            raise TrialLedgerError("Unknown trial disposition.")
        if self.evidence_origin not in {"UNKNOWN", "SYNTHETIC_FIXTURE", "MARKET"}:
            raise TrialLedgerError("Unknown trial outcome evidence origin.")
        object.__setattr__(self, "recorded_at", _utc(self.recorded_at, "recorded_at"))
        object.__setattr__(self, "summary", _required_text(self.summary, "summary"))
        if self.evidence_ref is not None:
            object.__setattr__(
                self,
                "evidence_ref",
                _required_text(self.evidence_ref, "evidence_ref"),
            )
        if self.result_manifest_id is not None:
            object.__setattr__(
                self,
                "result_manifest_id",
                _required_text(self.result_manifest_id, "result_manifest_id"),
            )
        if self.metric_summary_fingerprint is not None:
            object.__setattr__(
                self,
                "metric_summary_fingerprint",
                _required_text(self.metric_summary_fingerprint, "metric_summary_fingerprint"),
            )


@dataclass(frozen=True, slots=True)
class FinalistFreeze:
    """The immutable trial set and policy/report artifacts frozen before audit."""

    trial_id: str
    frozen_at: datetime
    registry_fingerprint: str
    registered_trial_count: int
    model_policy_fingerprint: str
    feature_set_fingerprint: str
    alert_family_policy_fingerprint: str
    threshold_fingerprint: str
    entry_gate_fingerprint: str
    report_template_id: str
    train_manifest_id: str
    probability_calibration_manifest_id: str
    threshold_fit_manifest_id: str
    validation_manifest_id: str
    temporal_test_manifest_id: str
    unseen_test_manifest_id: str


@dataclass(frozen=True, slots=True)
class ValidationAccess:
    mode: ValidationMode
    trial_ids: tuple[str, ...]
    manifest_id: str
    accessed_at: datetime
    evidence_ref: str


@dataclass(frozen=True, slots=True)
class HoldoutAccess:
    partition: Literal["temporal_test", "unseen_instrument_test"]
    manifest_id: str
    accessed_at: datetime
    evidence_ref: str


@dataclass(frozen=True, slots=True)
class TrialLedger:
    """Immutable ledger state; each helper returns a new value."""

    study_id: str | None = None
    registrations: tuple[TrialRegistration, ...] = ()
    outcomes: tuple[TrialOutcome, ...] = ()
    finalist_freeze: FinalistFreeze | None = None
    validation_state: ValidationState = "SEALED"
    validation_accesses: tuple[ValidationAccess, ...] = ()
    holdout_accesses: tuple[HoldoutAccess, ...] = ()


@dataclass(frozen=True, slots=True)
class TrialLedgerSummary:
    registered_trial_count: int
    unique_candidate_count: int
    parameterisation_count: int
    attempted_trial_count: int
    unresolved_registered_trial_count: int
    completed_count: int
    null_count: int
    rejected_count: int
    failed_count: int
    abandoned_count: int
    duplicate_count: int
    synthetic_only_count: int
    superseded_count: int
    not_evaluable_count: int
    dependence_group_count: int
    groups_with_multiple_trials: int
    validation_access_count: int
    validation_comparison_access_count: int
    validation_state: ValidationState
    temporal_test_access_count: int
    unseen_test_access_count: int


def registration_fingerprint(registration: TrialRegistration) -> str:
    """Return a stable SHA-256 fingerprint of the complete immutable registration."""

    payload = json.dumps(
        asdict(registration),
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return sha256(payload.encode("utf-8")).hexdigest()


def trial_ledger_fingerprint(ledger: TrialLedger) -> str:
    """Return a stable SHA-256 fingerprint of the complete immutable ledger state."""

    if not isinstance(ledger, TrialLedger):
        raise TrialLedgerError("A typed TrialLedger is required for ledger fingerprinting.")
    payload = json.dumps(
        asdict(ledger),
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return sha256(payload.encode("utf-8")).hexdigest()


def _registry_fingerprint(registrations: Sequence[TrialRegistration]) -> str:
    rows = [
        (registration.trial_id, registration_fingerprint(registration))
        for registration in sorted(registrations, key=lambda item: item.trial_id)
    ]
    payload = json.dumps(rows, separators=(",", ":"))
    return sha256(payload.encode("utf-8")).hexdigest()


def register_trial(ledger: TrialLedger, registration: TrialRegistration) -> TrialLedger:
    """Append one frozen registration; edits require a new trial ID."""

    if (
        ledger.finalist_freeze is not None
        or ledger.validation_accesses
        or ledger.holdout_accesses
        or ledger.outcomes
    ):
        raise TrialLedgerError(
            "Register the complete trial set before recording any outcome or exposure."
        )
    if any(item.trial_id == registration.trial_id for item in ledger.registrations):
        raise TrialLedgerError("trial_id already exists; register a new attempt with a new ID.")
    if ledger.study_id is not None and ledger.study_id != registration.study_id:
        raise TrialLedgerError("One ledger can contain only one study_id.")
    known_ids = {item.trial_id for item in ledger.registrations}
    for reference in (registration.duplicate_of_trial_id, registration.supersedes_trial_id):
        if reference is not None and reference not in known_ids:
            raise TrialLedgerError("Duplicate/superseded references must name an earlier trial.")
    return replace(
        ledger,
        study_id=registration.study_id,
        registrations=ledger.registrations + (registration,),
    )


def record_trial_outcome(ledger: TrialLedger, outcome: TrialOutcome) -> TrialLedger:
    """Record one final outcome, including null, rejected, failed or abandoned trials."""

    if ledger.finalist_freeze is not None or ledger.validation_accesses or ledger.holdout_accesses:
        raise TrialLedgerError("Trial outcomes are frozen after selection or validation exposure.")
    registration = next(
        (item for item in ledger.registrations if item.trial_id == outcome.trial_id),
        None,
    )
    if registration is None:
        raise TrialLedgerError("Outcome must reference a registered trial.")
    if any(item.trial_id == outcome.trial_id for item in ledger.outcomes):
        raise TrialLedgerError(
            "A trial has one immutable final disposition; use a new trial ID to retry."
        )
    if outcome.recorded_at < registration.preregistered_at:
        raise TrialLedgerError("Outcome cannot predate preregistration.")
    if any(
        part.point_in_time_input_fingerprint == ""
        or part.start_at is None
        or part.end_at is None
        for part in registration.partitions
    ):
        raise TrialLedgerError("Outcome requires frozen input fingerprints and time windows.")
    if outcome.disposition == "DUPLICATE" and registration.duplicate_of_trial_id is None:
        raise TrialLedgerError("A DUPLICATE disposition requires duplicate_of_trial_id.")
    if outcome.disposition == "SUPERSEDED" and registration.supersedes_trial_id is None:
        raise TrialLedgerError("A SUPERSEDED disposition requires supersedes_trial_id.")
    return replace(ledger, outcomes=ledger.outcomes + (outcome,))


def _registration_for(ledger: TrialLedger, trial_id: str) -> TrialRegistration:
    registration = next(
        (item for item in ledger.registrations if item.trial_id == trial_id),
        None,
    )
    if registration is None:
        raise TrialLedgerError(f"Unknown trial_id: {trial_id}")
    return registration


def _outcome_for(ledger: TrialLedger, trial_id: str) -> TrialOutcome:
    outcome = next((item for item in ledger.outcomes if item.trial_id == trial_id), None)
    if outcome is None:
        raise TrialLedgerError(f"Trial {trial_id} has no recorded outcome.")
    return outcome


def _assert_paired_registration_population(
    registrations: Sequence[TrialRegistration],
) -> None:
    """Require identical row, episode and time manifests across candidate trials."""

    if len(registrations) < 2:
        raise TrialLedgerError("Paired comparison requires at least two registrations.")
    reference = registrations[0]
    for candidate in registrations[1:]:
        scalar_fields = (
            "study_id",
            "event_population_id",
            "event_population_fingerprint",
            "horizon_tau_cells",
            "label_version",
            "label_config_fingerprint",
            "horizon_tau_scope",
            "primary_metric",
            "false_alert_budget_per_day",
            "false_alert_unit",
            "selection_rule",
        )
        if any(getattr(candidate, name) != getattr(reference, name) for name in scalar_fields):
            raise TrialLedgerError(
                "Paired trials must share the same event, label, H/tau and objective contract."
            )
        for left, right in zip(reference.partitions, candidate.partitions, strict=True):
            left_identity = (
                left.name, left.manifest_id, left.row_ids, left.episode_ids,
                left.utc_days, left.iso_weeks, left.start_at, left.end_at,
                left.point_in_time_input_fingerprint,
            )
            right_identity = (
                right.name, right.manifest_id, right.row_ids, right.episode_ids,
                right.utc_days, right.iso_weeks, right.start_at, right.end_at,
                right.point_in_time_input_fingerprint,
            )
            if left_identity != right_identity:
                raise TrialLedgerError(
                    f"Paired trials must share exact {left.name} row/episode/time/input manifests."
                )


def record_validation_comparison(
    ledger: TrialLedger,
    trial_ids: Sequence[str],
    manifest_id: str,
    accessed_at: datetime,
    evidence_ref: str,
) -> TrialLedger:
    """Consume validation only for completed/retained paired candidate comparisons."""

    if ledger.finalist_freeze is not None or ledger.validation_state != "SEALED":
        raise TrialLedgerError("Validation is not available for another comparison.")
    selected_ids = _unique_text(trial_ids, "trial_ids")
    if len(selected_ids) < 2:
        raise TrialLedgerError("Comparative validation access requires at least two trials.")
    manifest = _required_text(manifest_id, "manifest_id")
    evidence = _required_text(evidence_ref, "evidence_ref")
    access_time = _utc(accessed_at, "accessed_at")
    known: list[TrialRegistration] = []
    for trial_id in selected_ids:
        registration = _registration_for(ledger, trial_id)
        outcome = _outcome_for(ledger, trial_id)
        if outcome.disposition not in {"COMPLETED", "RETAINED"}:
            raise TrialLedgerError(
                "Only COMPLETED or RETAINED outcomes are eligible for validation comparison; "
                f"trial {trial_id} has {outcome.disposition}."
            )
        if access_time < registration.preregistered_at:
            raise TrialLedgerError("Validation access cannot predate preregistration.")
        if access_time < outcome.recorded_at:
            raise TrialLedgerError("Validation comparison cannot predate candidate-fit results.")
        known.append(registration)
    _assert_paired_registration_population(known)
    manifests = {
        next(part.manifest_id for part in item.partitions if part.name == "validation_audit")
        for item in known
    }
    if manifests != {manifest}:
        raise TrialLedgerError("Compared candidates must use the same frozen validation manifest.")
    event = ValidationAccess(
        mode="COMPARATIVE_DEVELOPMENT",
        trial_ids=selected_ids,
        manifest_id=manifest,
        accessed_at=access_time,
        evidence_ref=evidence,
    )
    return replace(
        ledger,
        validation_state="CONSUMED_AS_DEVELOPMENT",
        validation_accesses=ledger.validation_accesses + (event,),
    )


def freeze_finalist(
    ledger: TrialLedger,
    trial_id: str,
    frozen_at: datetime,
    *,
    model_policy_fingerprint: str,
    feature_set_fingerprint: str,
    alert_family_policy_fingerprint: str,
    threshold_fingerprint: str,
    entry_gate_fingerprint: str,
    report_template_id: str,
) -> TrialLedger:
    """Freeze the complete candidate set, one finalist and all report/decision contracts."""

    if ledger.finalist_freeze is not None or not ledger.registrations:
        raise TrialLedgerError("A non-empty, unfrozen registry is required.")
    if len(ledger.outcomes) != len(ledger.registrations):
        raise TrialLedgerError("Every registered trial needs a recorded disposition before freeze.")
    registration = _registration_for(ledger, trial_id)
    outcome = _outcome_for(ledger, trial_id)
    if not registration.finalist_eligible or outcome.disposition not in {"COMPLETED", "RETAINED"}:
        raise TrialLedgerError("Only an eligible completed/retained trial can be the finalist.")
    if registration.report_template_id != report_template_id:
        raise TrialLedgerError("Report template differs from its pre-registered identity.")
    if (
        outcome.evidence_ref is None
        or outcome.result_manifest_id is None
        or outcome.metric_summary_fingerprint is None
    ):
        raise TrialLedgerError(
            "A finalist requires result evidence, a result manifest and a metric fingerprint."
        )
    freeze_time = _utc(frozen_at, "frozen_at")
    if freeze_time < outcome.recorded_at:
        raise TrialLedgerError("Finalist freeze cannot predate its recorded outcome.")
    partitions = {item.name: item for item in registration.partitions}
    freeze = FinalistFreeze(
        trial_id=trial_id,
        frozen_at=freeze_time,
        registry_fingerprint=_registry_fingerprint(ledger.registrations),
        registered_trial_count=len(ledger.registrations),
        model_policy_fingerprint=_required_text(
            model_policy_fingerprint, "model_policy_fingerprint"
        ),
        feature_set_fingerprint=_required_text(
            feature_set_fingerprint, "feature_set_fingerprint"
        ),
        alert_family_policy_fingerprint=_required_text(
            alert_family_policy_fingerprint, "alert_family_policy_fingerprint"
        ),
        threshold_fingerprint=_required_text(threshold_fingerprint, "threshold_fingerprint"),
        entry_gate_fingerprint=_required_text(entry_gate_fingerprint, "entry_gate_fingerprint"),
        report_template_id=_required_text(report_template_id, "report_template_id"),
        train_manifest_id=partitions["train"].manifest_id,
        probability_calibration_manifest_id=partitions[
            "probability_calibration_fit"
        ].manifest_id,
        threshold_fit_manifest_id=partitions["threshold_fit"].manifest_id,
        validation_manifest_id=partitions["validation_audit"].manifest_id,
        temporal_test_manifest_id=partitions["temporal_test"].manifest_id,
        unseen_test_manifest_id=partitions["unseen_instrument_test"].manifest_id,
    )
    return replace(ledger, finalist_freeze=freeze)


def record_validation_audit(
    ledger: TrialLedger,
    trial_id: str,
    manifest_id: str,
    accessed_at: datetime,
    evidence_ref: str,
) -> TrialLedger:
    """Record the single allowed validation audit of the frozen finalist."""

    freeze = ledger.finalist_freeze
    if freeze is None:
        raise TrialLedgerError("Freeze one finalist and its report contract before validation.")
    if ledger.validation_state != "SEALED":
        raise TrialLedgerError("Validation is already audited or consumed as development data.")
    if trial_id != freeze.trial_id:
        raise TrialLedgerError("Only the single frozen finalist may use validation_audit.")
    manifest = _required_text(manifest_id, "manifest_id")
    if manifest != freeze.validation_manifest_id:
        raise TrialLedgerError("Validation manifest differs from the preregistered manifest.")
    access_time = _utc(accessed_at, "accessed_at")
    if access_time < freeze.frozen_at:
        raise TrialLedgerError("Validation audit must follow the finalist freeze.")
    event = ValidationAccess(
        mode="SINGLE_FINALIST_AUDIT",
        trial_ids=(trial_id,),
        manifest_id=manifest,
        accessed_at=access_time,
        evidence_ref=_required_text(evidence_ref, "evidence_ref"),
    )
    return replace(
        ledger,
        validation_state="AUDITED_ONCE",
        validation_accesses=ledger.validation_accesses + (event,),
    )


def record_holdout_access(
    ledger: TrialLedger,
    partition: Literal["temporal_test", "unseen_instrument_test"],
    manifest_id: str,
    accessed_at: datetime,
    evidence_ref: str,
) -> TrialLedger:
    """Record one post-freeze access to a sealed temporal or unseen-instrument test."""

    freeze = ledger.finalist_freeze
    if freeze is None:
        raise TrialLedgerError(
            "Freeze the finalist and complete report template before test access."
        )
    if ledger.validation_state == "SEALED":
        raise TrialLedgerError("Validation must be audited once or explicitly marked consumed.")
    if partition not in {"temporal_test", "unseen_instrument_test"}:
        raise TrialLedgerError("Only a frozen temporal or unseen-instrument test can be opened.")
    expected = (
        freeze.temporal_test_manifest_id
        if partition == "temporal_test"
        else freeze.unseen_test_manifest_id
    )
    manifest = _required_text(manifest_id, "manifest_id")
    if manifest != expected:
        raise TrialLedgerError("Holdout manifest differs from the frozen partition manifest.")
    if any(item.partition == partition for item in ledger.holdout_accesses):
        raise TrialLedgerError("Each sealed holdout partition can be accessed only once.")
    access_time = _utc(accessed_at, "accessed_at")
    if access_time < freeze.frozen_at:
        raise TrialLedgerError("Holdout access must follow the final freeze.")
    if ledger.validation_accesses and access_time < ledger.validation_accesses[-1].accessed_at:
        raise TrialLedgerError("Holdout access cannot predate the validation access.")
    if ledger.holdout_accesses and access_time < ledger.holdout_accesses[-1].accessed_at:
        raise TrialLedgerError("Holdout accesses must follow the previously opened test partition.")
    access = HoldoutAccess(
        partition=partition,
        manifest_id=manifest,
        accessed_at=access_time,
        evidence_ref=_required_text(evidence_ref, "evidence_ref"),
    )
    return replace(ledger, holdout_accesses=ledger.holdout_accesses + (access,))


def summarize_trial_ledger(ledger: TrialLedger) -> TrialLedgerSummary:
    """Count attempts and dependence groups without implying independent trials."""

    dispositions = {item.trial_id: item.disposition for item in ledger.outcomes}
    counts: dict[str, int] = {}
    for disposition in dispositions.values():
        counts[disposition] = counts.get(disposition, 0) + 1
    groups: dict[str, int] = {}
    for registration in ledger.registrations:
        groups[registration.dependence_group_id] = (
            groups.get(registration.dependence_group_id, 0) + 1
        )
    return TrialLedgerSummary(
        registered_trial_count=len(ledger.registrations),
        unique_candidate_count=len({item.candidate_id for item in ledger.registrations}),
        parameterisation_count=len({
            (item.candidate_id, item.parameterisation_id) for item in ledger.registrations
        }),
        attempted_trial_count=len(ledger.outcomes),
        unresolved_registered_trial_count=len(ledger.registrations) - len(ledger.outcomes),
        completed_count=counts.get("COMPLETED", 0) + counts.get("RETAINED", 0),
        null_count=counts.get("NULL", 0),
        rejected_count=counts.get("REJECTED", 0),
        failed_count=counts.get("FAILED", 0),
        abandoned_count=counts.get("ABANDONED", 0),
        duplicate_count=counts.get("DUPLICATE", 0),
        synthetic_only_count=counts.get("SYNTHETIC_ONLY", 0),
        superseded_count=counts.get("SUPERSEDED", 0),
        not_evaluable_count=counts.get("NOT_EVALUABLE", 0),
        dependence_group_count=len(groups),
        groups_with_multiple_trials=sum(1 for count in groups.values() if count > 1),
        validation_access_count=len(ledger.validation_accesses),
        validation_comparison_access_count=sum(
            1
            for access in ledger.validation_accesses
            if access.mode == "COMPARATIVE_DEVELOPMENT"
        ),
        validation_state=ledger.validation_state,
        temporal_test_access_count=sum(
            1 for access in ledger.holdout_accesses if access.partition == "temporal_test"
        ),
        unseen_test_access_count=sum(
            1
            for access in ledger.holdout_accesses
            if access.partition == "unseen_instrument_test"
        ),
    )
