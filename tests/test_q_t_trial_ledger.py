from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from crypto_trader.q_t_trial_ledger import (
    FALSE_ALERT_UNIT,
    FAMILY_FALSE_ALERT_BUDGET_PER_DAY,
    TRIAL_PARTITIONS,
    TrialLedger,
    TrialLedgerError,
    TrialOutcome,
    TrialPartition,
    TrialRegistration,
    freeze_finalist,
    record_holdout_access,
    record_trial_outcome,
    record_validation_audit,
    record_validation_comparison,
    register_trial,
    registration_fingerprint,
    summarize_trial_ledger,
    trial_ledger_fingerprint,
)

PREREGISTERED_AT = datetime(2026, 12, 27, 5, 15, tzinfo=UTC)
OUTCOME_AT = datetime(2026, 12, 28, 1, 0, tzinfo=UTC)
PARTITION_DAYS = tuple(date(2026, 1, 5) + timedelta(days=7 * index) for index in range(6))


def _partitions(
    *,
    manifest_prefix: str = "shared",
    row_suffix: str = "same",
) -> tuple[TrialPartition, ...]:
    result: list[TrialPartition] = []
    for index, name in enumerate(TRIAL_PARTITIONS):
        day = PARTITION_DAYS[index]
        start = datetime.combine(day, time.min, tzinfo=UTC)
        result.append(
            TrialPartition(
                name=name,  # type: ignore[arg-type]
                manifest_id=f"{manifest_prefix}-{name}",
                row_ids=(f"{name}-row-{row_suffix}",),
                episode_ids=(f"{name}-episode-{row_suffix}",),
                utc_days=(day,),
                iso_weeks=((day.isocalendar().year, day.isocalendar().week),),
                start_at=start,
                end_at=start + timedelta(hours=12),
                point_in_time_input_fingerprint=f"input-{name}-{row_suffix}",
            )
        )
    return tuple(result)


def _registration(
    *,
    trial_id: str = "trial-001",
    candidate_id: str = "candidate-a",
    parameterisation_id: str = "candidate-a-v1",
    owner_lane: str = "W2",
    issue_number: int = 495,
    partitions: tuple[TrialPartition, ...] | None = None,
    **overrides: object,
) -> TrialRegistration:
    values: dict[str, object] = {
        "study_id": "qt-early-warning-study-v1",
        "trial_id": trial_id,
        "issue_number": issue_number,
        "issue_url": f"https://github.com/NOMORE-M/crypto-ai-trader/issues/{issue_number}",
        "owner_lane": owner_lane,
        "candidate_id": candidate_id,
        "parameterisation_id": parameterisation_id,
        "trial_kind": "METHODOLOGY",
        "registration_basis": "PROSPECTIVE_PRE_REGISTERED",
        "preregistered_at": PREREGISTERED_AT,
        "candidate_formula_version": "candidate-v1",
        "model_form": "frozen-four-state-model",
        "feature_set": (candidate_id,),
        "horizon_tau_scope": "frozen-28-cell-family",
        "event_population_id": "eligible-q-episode-population-v1",
        "event_population_fingerprint": "eligible-q-episode-population-sha256",
        "horizon_tau_cells": (("1h", "fixed_45m"),),
        "label_version": "q_t_v5",
        "label_config_fingerprint": "label-config-sha256",
        "primary_metric": "family-budget-then-definitely-early-recall",
        "false_alert_budget_per_day": FAMILY_FALSE_ALERT_BUDGET_PER_DAY,
        "false_alert_unit": FALSE_ALERT_UNIT,
        "comparator_ids": ("canonical-15m", "family-union"),
        "intended_subgroups": ("dgp", "utc-week-count", "symbol-concentration"),
        "expected_direction": "maintain-or-improve-family-feasibility",
        "falsification_conditions": (
            "family-false-alert-upper-exceeds-0.1",
            "coverage-is-not-supported-under-declared-assumptions",
        ),
        "selection_rule": "family-budget-first-then-event-recall",
        "entry_gate": "all-in-buy-cap-and-eq-below-one-third",
        "model_artifact_id": "synthetic-frozen-model",
        "model_version": "v1",
        "training_data_cutoff": datetime(2026, 1, 5, 13, 0, tzinfo=UTC),
        "feature_transform_fingerprint": "feature-transform-sha256",
        "calibration_method": "none-or-frozen-scalar-temperature",
        "class_support_policy_id": "four-state-episode-support-v1",
        "report_template_id": "q-t-trial-scorecard-v1",
        "calibrator_artifact_id": "synthetic-calibrator-v1",
        "partitions": partitions or _partitions(),
        "dependence_group_id": "same-q-episode-universe-v1",
    }
    values.update(overrides)
    return TrialRegistration(**values)  # type: ignore[arg-type]


def _register_all(*registrations: TrialRegistration) -> TrialLedger:
    ledger = TrialLedger()
    for registration in registrations:
        ledger = register_trial(ledger, registration)
    return ledger


def _complete_outcomes(ledger: TrialLedger) -> TrialLedger:
    result = ledger
    for index, registration in enumerate(result.registrations):
        result = record_trial_outcome(
            result,
            TrialOutcome(
                trial_id=registration.trial_id,
                disposition="COMPLETED",
                recorded_at=OUTCOME_AT + timedelta(seconds=index),
                summary="Synthetic fixture completed; no market outcome.",
                evidence_ref=f"synthetic-result-{registration.trial_id}",
                result_manifest_id=f"result-{registration.trial_id}",
                metric_summary_fingerprint=f"metric-sha-{registration.trial_id}",
            ),
        )
    return result


def _freeze(ledger: TrialLedger, trial_id: str = "trial-001") -> TrialLedger:
    return freeze_finalist(
        ledger,
        trial_id=trial_id,
        frozen_at=datetime(2026, 12, 28, 2, 0, tzinfo=UTC),
        model_policy_fingerprint="model-policy-sha",
        feature_set_fingerprint="feature-set-sha",
        alert_family_policy_fingerprint="family-policy-sha",
        threshold_fingerprint="threshold-sha",
        entry_gate_fingerprint="entry-gate-sha",
        report_template_id="q-t-trial-scorecard-v1",
    )


def test_registration_is_frozen_and_fingerprint_is_stable() -> None:
    registration = _registration()
    assert registration_fingerprint(registration) == registration_fingerprint(registration)
    with pytest.raises(FrozenInstanceError):
        registration.candidate_id = "rewritten-after-registration"  # type: ignore[misc]


@pytest.mark.parametrize("budget", [Decimal("0"), Decimal("0.05"), Decimal("0.11"), Decimal("1")])
def test_family_false_alert_budget_cannot_be_relaxed_or_replaced(budget: Decimal) -> None:
    with pytest.raises(TrialLedgerError, match="frozen at 0.1"):
        _registration(false_alert_budget_per_day=budget)


def test_partition_names_and_order_are_fixed() -> None:
    with pytest.raises(TrialLedgerError, match="All six partitions"):
        _registration(partitions=tuple(reversed(_partitions())))


def test_duplicate_row_episode_day_and_week_across_partitions_are_rejected() -> None:
    partitions = list(_partitions())
    partitions[1] = replace(
        partitions[1],
        row_ids=partitions[0].row_ids,
    )
    with pytest.raises(TrialLedgerError, match="row_ids cannot overlap"):
        _registration(partitions=tuple(partitions))


def test_shared_episode_across_probability_calibration_and_threshold_is_rejected() -> None:
    partitions = list(_partitions())
    partitions[1] = replace(
        partitions[1],
        episode_ids=partitions[0].episode_ids,
    )
    with pytest.raises(TrialLedgerError, match="episode_ids cannot overlap"):
        _registration(partitions=tuple(partitions))


def test_shared_utc_week_across_partitions_is_rejected() -> None:
    partitions = list(_partitions())
    partitions[1] = replace(
        partitions[1],
        utc_days=partitions[0].utc_days,
        iso_weeks=partitions[0].iso_weeks,
    )
    with pytest.raises(TrialLedgerError, match="utc_days cannot overlap"):
        _registration(partitions=tuple(partitions))


def test_partition_windows_must_be_chronological_and_non_overlapping() -> None:
    partitions = list(_partitions())
    partitions[1] = replace(
        partitions[1],
        start_at=partitions[0].start_at + timedelta(hours=6),
        end_at=partitions[0].end_at + timedelta(days=1),
    )
    with pytest.raises(TrialLedgerError, match="chronological and disjoint"):
        _registration(partitions=tuple(partitions))


def test_partition_week_manifest_must_match_complete_utc_days() -> None:
    with pytest.raises(TrialLedgerError, match="iso_weeks must exactly describe"):
        replace(_partitions()[0], iso_weeks=((2026, 3),))



def test_partition_windows_and_input_fingerprints_are_frozen_before_registration() -> None:
    partitions = list(_partitions())
    partitions[4] = replace(partitions[4], start_at=None, end_at=None)
    with pytest.raises(TrialLedgerError, match="frozen start_at and end_at"):
        _registration(partitions=tuple(partitions))


def test_probability_calibration_must_follow_model_training_cutoff() -> None:
    with pytest.raises(TrialLedgerError, match="follow the frozen model training cutoff"):
        _registration(
            training_data_cutoff=datetime(2026, 1, 12, tzinfo=UTC),
        )

def test_duplicate_trial_id_is_rejected() -> None:
    registration = _registration()
    ledger = register_trial(TrialLedger(), registration)
    with pytest.raises(TrialLedgerError, match="trial_id already exists"):
        register_trial(ledger, registration)


def test_one_study_id_per_ledger() -> None:
    first = _registration()
    second = _registration(trial_id="trial-002", candidate_id="candidate-b")
    second = replace(second, study_id="different-study")
    ledger = register_trial(TrialLedger(), first)
    with pytest.raises(TrialLedgerError, match="only one study_id"):
        register_trial(ledger, second)


def test_trial_cannot_be_added_after_any_outcome_was_recorded() -> None:
    registration = _registration()
    ledger = _register_all(registration)
    ledger = record_trial_outcome(
        ledger,
        TrialOutcome(
            trial_id=registration.trial_id,
            disposition="NULL",
            recorded_at=OUTCOME_AT,
            summary="Null synthetic result.",
        ),
    )
    with pytest.raises(TrialLedgerError, match="complete trial set before"):
        register_trial(ledger, _registration(trial_id="trial-002", candidate_id="candidate-b"))


def test_outcome_must_reference_registered_trial_and_follow_preregistration() -> None:
    ledger = _register_all(_registration())
    with pytest.raises(TrialLedgerError, match="registered trial"):
        record_trial_outcome(
            ledger,
            TrialOutcome("missing", "COMPLETED", OUTCOME_AT, "missing trial"),
        )
    with pytest.raises(TrialLedgerError, match="predate preregistration"):
        record_trial_outcome(
            ledger,
            TrialOutcome(
                "trial-001",
                "COMPLETED",
                datetime(2026, 12, 26, tzinfo=UTC),
                "too early",
            ),
        )


def test_each_attempt_has_one_final_disposition() -> None:
    ledger = _register_all(_registration())
    ledger = record_trial_outcome(
        ledger,
        TrialOutcome("trial-001", "FAILED", OUTCOME_AT, "first attempt failed"),
    )
    with pytest.raises(TrialLedgerError, match="one immutable final disposition"):
        record_trial_outcome(
            ledger,
            TrialOutcome("trial-001", "COMPLETED", OUTCOME_AT + timedelta(minutes=1), "retry"),
        )


def test_duplicate_and_superseded_dispositions_need_explicit_links() -> None:
    ledger = _register_all(_registration())
    with pytest.raises(TrialLedgerError, match="DUPLICATE disposition requires"):
        record_trial_outcome(
            ledger,
            TrialOutcome("trial-001", "DUPLICATE", OUTCOME_AT, "duplicate"),
        )
    with pytest.raises(TrialLedgerError, match="SUPERSEDED disposition requires"):
        record_trial_outcome(
            ledger,
            TrialOutcome("trial-001", "SUPERSEDED", OUTCOME_AT, "superseded"),
        )


def test_null_rejected_failed_and_abandoned_outcomes_are_counted() -> None:
    rows = (
        _registration(trial_id="trial-001", candidate_id="candidate-a"),
        _registration(
            trial_id="trial-002",
            candidate_id="candidate-b",
            parameterisation_id="candidate-b-v2",
        ),
        _registration(
            trial_id="trial-003",
            candidate_id="candidate-c",
            parameterisation_id="candidate-c-v1",
        ),
        _registration(
            trial_id="trial-004",
            candidate_id="candidate-d",
            parameterisation_id="candidate-d-v1",
        ),
    )
    ledger = _register_all(*rows)
    dispositions = ("NULL", "REJECTED", "FAILED", "ABANDONED")
    for index, (registration, disposition) in enumerate(zip(rows, dispositions, strict=True)):
        ledger = record_trial_outcome(
            ledger,
            TrialOutcome(
                registration.trial_id,
                disposition,  # type: ignore[arg-type]
                OUTCOME_AT + timedelta(seconds=index),
                f"{disposition.lower()} result",
            ),
        )
    summary = summarize_trial_ledger(ledger)
    assert summary.registered_trial_count == 4
    assert summary.attempted_trial_count == 4
    assert summary.null_count == 1
    assert summary.rejected_count == 1
    assert summary.failed_count == 1
    assert summary.abandoned_count == 1
    assert summary.unresolved_registered_trial_count == 0


def test_summary_reports_unique_candidates_parameterisations_and_dependence_groups() -> None:
    first = _registration(
        trial_id="trial-001",
        candidate_id="candidate-a",
        parameterisation_id="candidate-a-v1",
    )
    second = _registration(
        trial_id="trial-002",
        candidate_id="candidate-a",
        parameterisation_id="candidate-a-v2",
    )
    third = _registration(
        trial_id="trial-003",
        candidate_id="candidate-b",
        parameterisation_id="candidate-b-v1",
    )
    ledger = _register_all(first, second, third)
    summary = summarize_trial_ledger(ledger)
    assert summary.registered_trial_count == 3
    assert summary.unique_candidate_count == 2
    assert summary.parameterisation_count == 3
    assert summary.unresolved_registered_trial_count == 3
    assert summary.dependence_group_count == 1
    assert summary.groups_with_multiple_trials == 1


def test_comparison_requires_at_least_two_trials_and_all_outcomes() -> None:
    registration = _registration()
    ledger = _register_all(registration)
    with pytest.raises(TrialLedgerError, match="at least two"):
        record_validation_comparison(
            ledger,
            ("trial-001",),
            "shared-validation",
            OUTCOME_AT,
            "validation-output",
        )
    second = _registration(trial_id="trial-002", candidate_id="candidate-b")
    ledger = _register_all(registration, second)
    with pytest.raises(TrialLedgerError, match="no recorded outcome"):
        record_validation_comparison(
            ledger,
            ("trial-001", "trial-002"),
            "shared-validation",
            OUTCOME_AT,
            "validation-output",
        )



def test_paired_validation_comparison_allows_retained_disposition() -> None:
    first = _registration(trial_id="trial-001", candidate_id="candidate-a")
    second = _registration(trial_id="trial-002", candidate_id="candidate-b")
    ledger = _register_all(first, second)
    ledger = record_trial_outcome(
        ledger,
        TrialOutcome("trial-001", "COMPLETED", OUTCOME_AT, "completed candidate"),
    )
    ledger = record_trial_outcome(
        ledger,
        TrialOutcome(
            "trial-002",
            "RETAINED",
            OUTCOME_AT + timedelta(seconds=1),
            "retained candidate",
        ),
    )

    compared = record_validation_comparison(
        ledger,
        ("trial-001", "trial-002"),
        "shared-validation_audit",
        OUTCOME_AT + timedelta(minutes=1),
        "completed-and-retained-comparison",
    )

    assert compared.validation_state == "CONSUMED_AS_DEVELOPMENT"
    assert summarize_trial_ledger(compared).completed_count == 2


@pytest.mark.parametrize(
    ("disposition", "summary_field"),
    [
        ("FAILED", "failed_count"),
        ("NULL", "null_count"),
        ("REJECTED", "rejected_count"),
        ("ABANDONED", "abandoned_count"),
        ("SYNTHETIC_ONLY", "synthetic_only_count"),
        ("NOT_EVALUABLE", "not_evaluable_count"),
        ("DUPLICATE", "duplicate_count"),
        ("SUPERSEDED", "superseded_count"),
    ],
)
def test_validation_comparison_rejects_noncomparable_dispositions_without_consuming_validation(
    disposition: str,
    summary_field: str,
) -> None:
    first = _registration(trial_id="trial-001", candidate_id="candidate-a")
    second = _registration(trial_id="trial-002", candidate_id="candidate-b")

    if disposition == "DUPLICATE":
        second = replace(
            second,
            candidate_id=first.candidate_id,
            parameterisation_id=first.parameterisation_id,
            duplicate_of_trial_id=first.trial_id,
        )
    elif disposition == "SUPERSEDED":
        second = replace(second, supersedes_trial_id=first.trial_id)

    ledger = _register_all(first, second)
    ledger = record_trial_outcome(
        ledger,
        TrialOutcome("trial-001", "COMPLETED", OUTCOME_AT, "completed comparator"),
    )
    ledger = record_trial_outcome(
        ledger,
        TrialOutcome(
            "trial-002",
            disposition,  # type: ignore[arg-type]
            OUTCOME_AT + timedelta(seconds=1),
            f"{disposition.lower()} candidate outcome",
        ),
    )

    with pytest.raises(TrialLedgerError, match="Only COMPLETED or RETAINED"):
        record_validation_comparison(
            ledger,
            ("trial-001", "trial-002"),
            "shared-validation_audit",
            OUTCOME_AT + timedelta(minutes=1),
            "must-not-consume-validation",
        )

    assert ledger.validation_state == "SEALED"
    assert ledger.validation_accesses == ()
    summary = summarize_trial_ledger(ledger)
    assert summary.attempted_trial_count == 2
    assert getattr(summary, summary_field) == 1
    assert summary.validation_access_count == 0
    assert summary.validation_comparison_access_count == 0


def test_paired_validation_comparison_requires_exact_same_split_population() -> None:
    first = _registration(trial_id="trial-001", candidate_id="candidate-a")
    second = _registration(trial_id="trial-002", candidate_id="candidate-b")
    ledger = _complete_outcomes(_register_all(first, second))
    ledger = record_validation_comparison(
        ledger,
        ("trial-001", "trial-002"),
        "shared-validation_audit",
        datetime(2026, 12, 28, 1, 30, tzinfo=UTC),
        "validation-comparison-result",
    )
    assert ledger.validation_state == "CONSUMED_AS_DEVELOPMENT"
    summary = summarize_trial_ledger(ledger)
    assert summary.validation_comparison_access_count == 1


def test_paired_validation_comparison_rejects_different_event_rows() -> None:
    first = _registration(trial_id="trial-001", candidate_id="candidate-a")
    changed = list(_partitions())
    changed[2] = replace(changed[2], row_ids=("different-threshold-row",))
    second = _registration(
        trial_id="trial-002",
        candidate_id="candidate-b",
        partitions=tuple(changed),
    )
    ledger = _complete_outcomes(_register_all(first, second))
    with pytest.raises(TrialLedgerError, match="exact threshold_fit row"):
        record_validation_comparison(
            ledger,
            ("trial-001", "trial-002"),
            "shared-validation_audit",
            OUTCOME_AT + timedelta(minutes=1),
            "comparison-result",
        )


def test_paired_validation_comparison_rejects_different_label_or_event_population() -> None:
    first = _registration(trial_id="trial-001", candidate_id="candidate-a")
    second = _registration(
        trial_id="trial-002",
        candidate_id="candidate-b",
        label_config_fingerprint="different-label-config",
    )
    ledger = _complete_outcomes(_register_all(first, second))
    with pytest.raises(TrialLedgerError, match="same event, label"):
        record_validation_comparison(
            ledger,
            ("trial-001", "trial-002"),
            "shared-validation_audit",
            OUTCOME_AT + timedelta(minutes=1),
            "comparison-result",
        )


def test_comparison_consumes_validation_and_prevents_a_later_audit() -> None:
    first = _registration(trial_id="trial-001", candidate_id="candidate-a")
    second = _registration(trial_id="trial-002", candidate_id="candidate-b")
    ledger = _complete_outcomes(_register_all(first, second))
    ledger = record_validation_comparison(
        ledger,
        ("trial-001", "trial-002"),
        "shared-validation_audit",
        OUTCOME_AT + timedelta(minutes=1),
        "validation-ranking",
    )
    with pytest.raises(TrialLedgerError, match="not available for another comparison"):
        record_validation_comparison(
            ledger,
            ("trial-001", "trial-002"),
            "shared-validation_audit",
            OUTCOME_AT + timedelta(minutes=2),
            "second-ranking",
        )
    frozen = _freeze(ledger)
    with pytest.raises(TrialLedgerError, match="already audited or consumed"):
        record_validation_audit(
            frozen,
            "trial-001",
            "shared-validation_audit",
            datetime(2026, 12, 28, 3, 0, tzinfo=UTC),
            "forbidden-audit",
        )


def test_freeze_requires_every_registered_trial_to_have_an_outcome() -> None:
    first = _registration(trial_id="trial-001", candidate_id="candidate-a")
    second = _registration(trial_id="trial-002", candidate_id="candidate-b")
    ledger = _register_all(first, second)
    ledger = record_trial_outcome(
        ledger,
        TrialOutcome("trial-001", "COMPLETED", OUTCOME_AT, "completed"),
    )
    with pytest.raises(TrialLedgerError, match="Every registered trial"):
        _freeze(ledger)


def test_freeze_requires_eligible_completed_finalist_and_registered_report_template() -> None:
    null_ledger = _register_all(_registration())
    null_ledger = record_trial_outcome(
        null_ledger,
        TrialOutcome("trial-001", "NULL", OUTCOME_AT, "null"),
    )
    with pytest.raises(TrialLedgerError, match="eligible completed/retained"):
        _freeze(null_ledger)

    ledger = _complete_outcomes(_register_all(_registration()))
    with pytest.raises(TrialLedgerError, match="Report template differs"):
        freeze_finalist(
            ledger,
            "trial-001",
            datetime(2026, 12, 28, 2, 0, tzinfo=UTC),
            model_policy_fingerprint="model-policy-sha",
            feature_set_fingerprint="feature-set-sha",
            alert_family_policy_fingerprint="family-policy-sha",
            threshold_fingerprint="threshold-sha",
            entry_gate_fingerprint="entry-gate-sha",
            report_template_id="unregistered-template",
        )


def test_finalist_freeze_records_registry_count_and_all_policy_fingerprints() -> None:
    registrations = (
        _registration(trial_id="trial-001", candidate_id="candidate-a"),
        _registration(trial_id="trial-002", candidate_id="candidate-b"),
    )
    ledger = _complete_outcomes(_register_all(*registrations))
    frozen = _freeze(ledger)
    assert frozen.finalist_freeze is not None
    assert frozen.finalist_freeze.trial_id == "trial-001"
    assert frozen.finalist_freeze.registered_trial_count == 2
    assert frozen.finalist_freeze.registry_fingerprint
    assert frozen.finalist_freeze.alert_family_policy_fingerprint == "family-policy-sha"
    assert frozen.finalist_freeze.threshold_fingerprint == "threshold-sha"
    assert frozen.finalist_freeze.entry_gate_fingerprint == "entry-gate-sha"


def test_validation_audit_is_one_shot_for_one_frozen_finalist() -> None:
    ledger = _complete_outcomes(_register_all(_registration()))
    frozen = _freeze(ledger)
    with pytest.raises(TrialLedgerError, match="single frozen finalist"):
        record_validation_audit(
            frozen,
            "different-trial",
            "shared-validation_audit",
            datetime(2026, 12, 28, 3, 0, tzinfo=UTC),
            "wrong-trial",
        )
    audited = record_validation_audit(
        frozen,
        "trial-001",
        "shared-validation_audit",
        datetime(2026, 12, 28, 3, 0, tzinfo=UTC),
        "validation-audit-result",
    )
    assert audited.validation_state == "AUDITED_ONCE"
    with pytest.raises(TrialLedgerError, match="already audited"):
        record_validation_audit(
            audited,
            "trial-001",
            "shared-validation_audit",
            datetime(2026, 12, 28, 3, 1, tzinfo=UTC),
            "second-validation-audit",
        )


def test_validation_cannot_be_audited_before_finalist_freeze() -> None:
    ledger = _complete_outcomes(_register_all(_registration()))
    with pytest.raises(TrialLedgerError, match="Freeze one finalist"):
        record_validation_audit(
            ledger,
            "trial-001",
            "shared-validation_audit",
            datetime(2026, 12, 28, 3, 0, tzinfo=UTC),
            "premature-audit",
        )


def test_temporal_and_unseen_tests_remain_sealed_until_validation_resolution() -> None:
    ledger = _complete_outcomes(_register_all(_registration()))
    frozen = _freeze(ledger)
    with pytest.raises(TrialLedgerError, match="Validation must be audited"):
        record_holdout_access(
            frozen,
            "temporal_test",
            "shared-temporal_test",
            datetime(2026, 12, 28, 3, 0, tzinfo=UTC),
            "premature-test",
        )


def test_holdout_manifest_must_match_frozen_partition_and_is_one_shot() -> None:
    ledger = _complete_outcomes(_register_all(_registration()))
    frozen = _freeze(ledger)
    audited = record_validation_audit(
        frozen,
        "trial-001",
        "shared-validation_audit",
        datetime(2026, 12, 28, 3, 0, tzinfo=UTC),
        "validation-result",
    )
    with pytest.raises(TrialLedgerError, match="differs from the frozen"):
        record_holdout_access(
            audited,
            "temporal_test",
            "wrong-manifest",
            datetime(2026, 12, 28, 4, 0, tzinfo=UTC),
            "wrong-test",
        )
    opened = record_holdout_access(
        audited,
        "temporal_test",
        "shared-temporal_test",
        datetime(2026, 12, 28, 4, 0, tzinfo=UTC),
        "temporal-test-result",
    )
    opened = record_holdout_access(
        opened,
        "unseen_instrument_test",
        "shared-unseen_instrument_test",
        datetime(2026, 12, 28, 5, 0, tzinfo=UTC),
        "unseen-test-result",
    )
    summary = summarize_trial_ledger(opened)
    assert summary.temporal_test_access_count == 1
    assert summary.unseen_test_access_count == 1
    with pytest.raises(TrialLedgerError, match="only once"):
        record_holdout_access(
            opened,
            "temporal_test",
            "shared-temporal_test",
            datetime(2026, 12, 28, 6, 0, tzinfo=UTC),
            "second-temporal-test",
        )


def test_summary_counts_synthetic_null_and_unresolved_trials_without_independence_claim() -> None:
    first = _registration(trial_id="trial-001", candidate_id="candidate-a")
    second = _registration(trial_id="trial-002", candidate_id="candidate-b")
    ledger = _register_all(first, second)
    ledger = record_trial_outcome(
        ledger,
        TrialOutcome("trial-001", "SYNTHETIC_ONLY", OUTCOME_AT, "Synthetic-only result."),
    )
    summary = summarize_trial_ledger(ledger)
    assert summary.registered_trial_count == 2
    assert summary.attempted_trial_count == 1
    assert summary.synthetic_only_count == 1
    assert summary.unresolved_registered_trial_count == 1
    assert summary.groups_with_multiple_trials == 1


def test_exact_h_tau_cells_and_population_fingerprint_are_required() -> None:
    with pytest.raises(TrialLedgerError, match="event_population_fingerprint must be non-empty"):
        _registration(event_population_fingerprint="")
    with pytest.raises(TrialLedgerError, match="horizon_tau_cells must be non-empty and unique"):
        _registration(horizon_tau_cells=())
    with pytest.raises(TrialLedgerError, match="horizon_tau_cells must be non-empty and unique"):
        _registration(horizon_tau_cells=(("1h", "fixed_45m"), ("1h", "fixed_45m")))


def test_paired_trials_require_exact_population_fingerprint_and_h_tau_cells() -> None:
    first = _registration(trial_id="trial-001", candidate_id="candidate-a")
    changed_population = _registration(
        trial_id="trial-002",
        candidate_id="candidate-b",
        event_population_fingerprint="different-population-fingerprint",
    )
    ledger = _complete_outcomes(_register_all(first, changed_population))
    with pytest.raises(TrialLedgerError, match="same event, label, H/tau"):
        record_validation_comparison(
            ledger,
            ("trial-001", "trial-002"),
            "shared-validation_audit",
            OUTCOME_AT + timedelta(minutes=1),
            "different-population-fingerprint",
        )

    changed_scope = _registration(
        trial_id="trial-003",
        candidate_id="candidate-c",
        horizon_tau_cells=(("4h", "fixed_45m"),),
    )
    ledger = _complete_outcomes(_register_all(first, changed_scope))
    with pytest.raises(TrialLedgerError, match="same event, label, H/tau"):
        record_validation_comparison(
            ledger,
            ("trial-001", "trial-003"),
            "shared-validation_audit",
            OUTCOME_AT + timedelta(minutes=1),
            "different-h-tau-scope",
        )


def test_trial_outcome_evidence_origin_is_explicit_and_validated() -> None:
    with pytest.raises(TrialLedgerError, match="Unknown trial outcome evidence origin"):
        TrialOutcome(
            "trial-001",
            "COMPLETED",
            OUTCOME_AT,
            "invalid origin fixture",
            evidence_origin="UNVERIFIED",  # type: ignore[arg-type]
        )
    assert TrialOutcome(
        "trial-001",
        "COMPLETED",
        OUTCOME_AT,
        "unknown origin remains explicit",
    ).evidence_origin == "UNKNOWN"


def test_complete_ledger_fingerprint_is_stable_and_tracks_immutable_state() -> None:
    registration = _registration()
    ledger = _register_all(registration)
    initial = trial_ledger_fingerprint(ledger)
    assert initial == trial_ledger_fingerprint(ledger)
    completed = record_trial_outcome(
        ledger,
        TrialOutcome(
            registration.trial_id,
            "COMPLETED",
            OUTCOME_AT,
            "Synthetic fixture only.",
        ),
    )
    assert trial_ledger_fingerprint(completed) != initial
