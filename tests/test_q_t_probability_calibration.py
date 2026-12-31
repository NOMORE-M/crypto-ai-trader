from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from crypto_trader.early_warning_threshold import EarlyWarningScoreRow
from crypto_trader.q_t_alert_family import DEFAULT_ENABLED_CELLS
from crypto_trader.q_t_probability_calibration import (
    CLASSES,
    QTProbabilityCalibrationObservation,
    QTProbabilityCalibrationResult,
    QTProbabilityCalibrationSplitManifest,
    _softmax,
    prepare_qt_probability_calibration,
    qt_probability_calibration_diagnostics,
    select_q_t_alert_family_policy_after_calibration,
)


RAW_ATTESTATION = "synthetic-raw-model-output-v1"
PARTITIONS = (
    "probability_calibration_fit",
    "threshold_fit",
    "validation_audit",
    "temporal_test",
    "unseen_instrument_test",
)
CELL_HORIZON, CELL_TAU_ID, CELL_TAU = DEFAULT_ENABLED_CELLS[0]
CAL_DAYS = tuple(date(2026, 1, 5) + timedelta(days=index) for index in range(7))
THRESHOLD_DAYS = tuple(date(2026, 1, 12) + timedelta(days=index) for index in range(7))
AUDIT_DAYS = tuple(date(2026, 1, 26) + timedelta(days=index) for index in range(7))
TEMPORAL_DAYS = tuple(date(2026, 2, 9) + timedelta(days=index) for index in range(7))
UNSEEN_DAYS = tuple(date(2026, 2, 23) + timedelta(days=index) for index in range(7))


def _manifest(
    *,
    minimum_per_class: int = 2,
) -> QTProbabilityCalibrationSplitManifest:
    return QTProbabilityCalibrationSplitManifest(
        model_artifact_id="synthetic-four-state-model",
        model_version="v1",
        model_output_attestation_id=RAW_ATTESTATION,
        training_data_cutoff=datetime(2025, 12, 31, tzinfo=UTC),
        label_config_fingerprint="synthetic-label-config-v1",
        horizon=CELL_HORIZON,
        tau_id=CELL_TAU_ID,
        partition_manifest_ids={name: f"manifest-{name}" for name in PARTITIONS},
        scan_ledger_manifest_id="synthetic-scan-ledger-v1",
        calibration_support_policy_id="synthetic-support-policy-v1",
        minimum_episodes_per_class={name: minimum_per_class for name in CLASSES},
    )


def _logits(label_index: int, repeat: int) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    values = [Decimal("0")] * 4
    if repeat < 2:
        values[label_index] = Decimal("1.0") + Decimal(repeat) / Decimal("10")
    else:
        values[(label_index + 1) % 4] = Decimal("1.0")
    return tuple(values)  # type: ignore[return-value]


def _observation(
    partition: str,
    *,
    q_episode_id: str,
    row_id: str,
    day: date,
    state: str,
    logits: tuple[Decimal, Decimal, Decimal, Decimal],
    at: time = time(12, 0),
    manifest_id: str | None = None,
) -> QTProbabilityCalibrationObservation:
    feature_at = datetime.combine(day, at, tzinfo=UTC)
    outcome_start = feature_at + timedelta(milliseconds=1)
    lower = None
    upper = None
    exclusion = None
    if state == "early_target":
        lower = outcome_start + timedelta(minutes=2)
        upper = lower
    elif state == "late_target":
        lower = outcome_start + CELL_TAU + timedelta(minutes=2)
        upper = lower
    elif state is None:
        deadline = outcome_start + CELL_TAU
        lower = deadline - timedelta(seconds=30)
        upper = deadline + timedelta(seconds=30)
        exclusion = "target_touch_time_overlaps_tau_boundary"
    row = EarlyWarningScoreRow(
        row_id=row_id,
        q_episode_id=q_episode_id,
        horizon=CELL_HORIZON,
        tau_id=CELL_TAU_ID,
        tau=CELL_TAU,
        partition=partition,  # type: ignore[arg-type]
        partition_manifest_id=manifest_id or f"manifest-{partition}",
        calibration_attestation_id=RAW_ATTESTATION,
        feature_as_of=feature_at,
        feature_available_at=feature_at + timedelta(milliseconds=1),
        outcome_start_at=outcome_start,
        outcome_state=state,  # type: ignore[arg-type]
        target_touch_at=upper,
        target_touch_lower_bound_at=lower,
        target_touch_upper_bound_at=upper,
        outcome_exclusion_reason=exclusion,
    )
    availability = (
        None
        if partition == "probability_calibration_fit"
        else outcome_start + timedelta(seconds=30)
    )
    return QTProbabilityCalibrationObservation(
        row=row,
        logits=logits,
        forecast_available_at=availability,
    )


def _build_split(
    *,
    cal_days: tuple[date, ...] = CAL_DAYS,
    threshold_days: tuple[date, ...] = THRESHOLD_DAYS,
    audit_days: tuple[date, ...] = AUDIT_DAYS,
    include_overlap: bool = False,
) -> tuple[
    dict[str, tuple[QTProbabilityCalibrationObservation, ...]],
    dict[str, tuple[date, ...]],
    QTProbabilityCalibrationSplitManifest,
]:
    observations: dict[str, list[QTProbabilityCalibrationObservation]] = {
        name: [] for name in PARTITIONS
    }
    for class_index, state in enumerate(CLASSES):
        for repeat in range(3):
            day = cal_days[(class_index * 3 + repeat) % len(cal_days)]
            observations["probability_calibration_fit"].append(
                _observation(
                    "probability_calibration_fit",
                    q_episode_id=f"cal-{state}-{repeat}",
                    row_id=f"cal-row-{state}-{repeat}",
                    day=day,
                    state=state,
                    logits=_logits(class_index, repeat),
                )
            )
    if include_overlap:
        observations["probability_calibration_fit"].append(
            _observation(
                "probability_calibration_fit",
                q_episode_id="cal-overlap-at-block-boundary",
                row_id="cal-overlap-row",
                day=cal_days[-1],
                state="no_event",
                logits=(Decimal("0"), Decimal("0"), Decimal("0"), Decimal("1")),
                at=time(23, 59, 50),
            )
        )
    holdout_specs = (
        ("threshold_fit", threshold_days, "threshold"),
        ("validation_audit", audit_days, "audit"),
        ("temporal_test", TEMPORAL_DAYS, "temporal"),
        ("unseen_instrument_test", UNSEEN_DAYS, "unseen"),
    )
    for partition, days, prefix in holdout_specs:
        if partition in PARTITIONS[3:]:
            continue
        for index, state in enumerate(("early_target", "no_event")):
            at = time(0, 1) if partition == "threshold_fit" and index == 0 else time(12, 0)
            observations[partition].append(
                _observation(
                    partition,
                    q_episode_id=f"{prefix}-{index}",
                    row_id=f"{prefix}-row-{index}",
                    day=days[index],
                    state=state,
                    logits=(Decimal("0.1"), Decimal("0.2"), Decimal("0.3"), Decimal("0.4")),
                    at=at,
                )
            )
    day_map = {
        "probability_calibration_fit": cal_days,
        "threshold_fit": threshold_days,
        "validation_audit": audit_days,
        "temporal_test": TEMPORAL_DAYS,
        "unseen_instrument_test": UNSEEN_DAYS,
    }
    frozen = {name: tuple(values) for name, values in observations.items()}
    return frozen, day_map, _manifest()


def _prepare(
    *,
    cal_days: tuple[date, ...] = CAL_DAYS,
    threshold_days: tuple[date, ...] = THRESHOLD_DAYS,
    audit_days: tuple[date, ...] = AUDIT_DAYS,
    include_overlap: bool = False,
) -> QTProbabilityCalibrationResult:
    observations, days, manifest = _build_split(
        cal_days=cal_days,
        threshold_days=threshold_days,
        audit_days=audit_days,
        include_overlap=include_overlap,
    )
    return prepare_qt_probability_calibration(observations, days, manifest)


def test_temperature_fit_is_finite_positive_and_preserves_four_state_simplex() -> None:
    result = _prepare()
    assert result.status == "CALIBRATED"
    assert result.temperature is not None
    assert result.temperature.is_finite() and result.temperature > 0
    assert result.calibration_attestation_id
    assert result.threshold_fit_rows
    assert result.validation_audit_rows
    for row in (*result.threshold_fit_rows, *result.validation_audit_rows):
        assert row.probabilities is not None
        assert sum(
            (
                row.probabilities.early_target,
                row.probabilities.late_target,
                row.probabilities.stop_first,
                row.probabilities.no_event,
            ),
            Decimal("0"),
        ) == Decimal("1")


def test_scalar_temperature_preserves_argmax_and_does_not_add_class_specific_offsets() -> None:
    logits = (Decimal("2"), Decimal("1"), Decimal("0"), Decimal("-1"))
    cold = _softmax(logits, Decimal("4"))
    warm = _softmax(logits, Decimal("0.25"))
    assert max(range(4), key=lambda index: cold[index]) == 0
    assert max(range(4), key=lambda index: warm[index]) == 0
    assert cold[0] > cold[1] and warm[0] > warm[1]
    assert sum(cold, Decimal("0")) == Decimal("1")
    assert sum(warm, Decimal("0")) == Decimal("1")


def test_extreme_logits_are_stable_and_remain_finite() -> None:
    values = _softmax(
        (Decimal("1000000"), Decimal("-1000000"), Decimal("0"), Decimal("5")),
        Decimal("100"),
    )
    assert all(value.is_finite() and Decimal("0") <= value <= Decimal("1") for value in values)
    assert sum(values, Decimal("0")) == Decimal("1")


def test_threshold_and_validation_labels_cannot_change_fitted_temperature() -> None:
    observations, days, manifest = _build_split()
    baseline = prepare_qt_probability_calibration(observations, days, manifest)
    mutated = {name: list(rows) for name, rows in observations.items()}
    for partition in ("threshold_fit", "validation_audit"):
        first = mutated[partition][1]
        mutated[partition][1] = replace(
            first,
            row=replace(first.row, outcome_state="stop_first"),
        )
    changed = prepare_qt_probability_calibration(
        {name: tuple(rows) for name, rows in mutated.items()},
        days,
        manifest,
    )
    assert baseline.temperature == changed.temperature
    assert baseline.probability_calibration_row_ids == changed.probability_calibration_row_ids


def test_duplicate_row_ids_across_blocks_are_rejected() -> None:
    observations, days, manifest = _build_split()
    mutated = {name: list(rows) for name, rows in observations.items()}
    first = mutated["threshold_fit"][0]
    duplicate = replace(first, row=replace(first.row, q_episode_id="different-event"))
    mutated["validation_audit"].append(
        replace(
            duplicate,
            row=replace(
                duplicate.row,
                row_id=mutated["validation_audit"][0].row.row_id,
                partition="validation_audit",
                partition_manifest_id=manifest.partition_manifest_ids["validation_audit"],
            ),
        )
    )
    with pytest.raises(ValueError, match="globally unique"):
        prepare_qt_probability_calibration(
            {name: tuple(rows) for name, rows in mutated.items()}, days, manifest
        )


def test_physical_episode_cannot_cross_calibration_and_threshold_splits() -> None:
    observations, days, manifest = _build_split()
    mutated = {name: list(rows) for name, rows in observations.items()}
    first = mutated["probability_calibration_fit"][0]
    copied = _observation(
        "threshold_fit",
        q_episode_id=first.row.q_episode_id,
        row_id="same-physical-event-threshold-row",
        day=THRESHOLD_DAYS[0],
        state="early_target",
        logits=first.logits,
    )
    mutated["threshold_fit"].append(copied)
    with pytest.raises(ValueError, match="physical Q episode cannot cross"):
        prepare_qt_probability_calibration(
            {name: tuple(rows) for name, rows in mutated.items()}, days, manifest
        )


def test_full_horizon_outcome_reaching_next_block_is_purged_by_episode() -> None:
    result = _prepare(include_overlap=True)
    assert result.status == "CALIBRATED"
    assert result.purged_probability_calibration_episode_ids == (
        "cal-overlap-at-block-boundary",
    )
    assert "cal-overlap-row" not in result.probability_calibration_row_ids


def test_shared_utc_week_is_rejected_even_when_calendar_dates_differ() -> None:
    cal_days = tuple(date(2026, 1, 5) + timedelta(days=index) for index in range(3))
    threshold_days = tuple(date(2026, 1, 8) + timedelta(days=index) for index in range(7))
    observations, days, manifest = _build_split(
        cal_days=cal_days,
        threshold_days=threshold_days,
    )
    with pytest.raises(ValueError, match="week cannot be shared"):
        prepare_qt_probability_calibration(observations, days, manifest)


def test_future_to_past_partition_order_is_rejected() -> None:
    observations, days, manifest = _build_split(
        cal_days=tuple(date(2026, 1, 12) + timedelta(days=index) for index in range(7)),
        threshold_days=tuple(date(2026, 1, 5) + timedelta(days=index) for index in range(7)),
    )
    with pytest.raises(ValueError, match="strictly chronological"):
        prepare_qt_probability_calibration(observations, days, manifest)


def test_inadequate_four_state_support_is_not_evaluable_and_blocks_threshold_selection() -> None:
    observations, days, _ = _build_split()
    manifest = _manifest(minimum_per_class=10)
    result = prepare_qt_probability_calibration(observations, days, manifest)
    assert result.status == "NOT_EVALUABLE"
    assert result.temperature is None
    assert "insufficient_early_target_episode_support" in result.not_evaluable_reasons
    assert result.threshold_fit_rows == ()
    with pytest.raises(ValueError, match="threshold selection is blocked"):
        select_q_t_alert_family_policy_after_calibration(result)


def test_family_selector_receives_threshold_fit_not_legacy_calibration_fit() -> None:
    result = _prepare()
    selection = select_q_t_alert_family_policy_after_calibration(
        result, candidate_thresholds=(Decimal("0.50"),)
    )
    assert selection.fit_partition == "threshold_fit"
    assert selection.complete_threshold_fit_days == result.complete_threshold_fit_days


def test_validation_diagnostics_are_separate_and_report_all_four_classes() -> None:
    result = _prepare()
    diagnostics = qt_probability_calibration_diagnostics(result.validation_audit_rows)
    assert diagnostics.multiclass_log_loss is not None
    assert diagnostics.multiclass_brier is not None
    assert set(diagnostics.class_episode_support) == set(CLASSES)
    assert len(diagnostics.early_target_reliability_bins) == 10
    assert diagnostics.reliability_bins


def test_tau_boundary_censored_calibration_rows_are_excluded_from_class_support() -> None:
    observations, days, manifest = _build_split()
    changed = {name: list(rows) for name, rows in observations.items()}
    original = changed["probability_calibration_fit"][0]
    changed["probability_calibration_fit"][0] = _observation(
        "probability_calibration_fit",
        q_episode_id=original.row.q_episode_id,
        row_id=original.row.row_id,
        day=original.row.feature_as_of.date(),
        state=None,
        logits=original.logits,
        at=original.row.feature_as_of.timetz().replace(tzinfo=None),
    )
    result = prepare_qt_probability_calibration(
        {name: tuple(rows) for name, rows in changed.items()}, days, manifest
    )
    assert result.status == "CALIBRATED"
    assert result.class_episode_support["early_target"] == 2
    assert "cal-early_target-0" in result.probability_calibration_episode_ids
    assert (
        "cal-early_target-0"
        not in result.labelled_probability_calibration_episode_ids
    )


def test_partition_manifest_and_raw_model_attestation_are_enforced() -> None:
    observations, days, manifest = _build_split()
    changed = {name: list(rows) for name, rows in observations.items()}
    item = changed["threshold_fit"][0]
    changed["threshold_fit"][0] = replace(
        item,
        row=replace(item.row, calibration_attestation_id="unrecognized-model-output"),
    )
    with pytest.raises(ValueError, match="raw logits do not match"):
        prepare_qt_probability_calibration(
            {name: tuple(rows) for name, rows in changed.items()}, days, manifest
        )


def test_no_unapproved_class_merge_or_fabrication_on_rare_state() -> None:
    observations, days, _ = _build_split()
    changed = {name: tuple(rows) for name, rows in observations.items()}
    # One rare state is deliberately below the externally supplied floor.
    manifest = _manifest(minimum_per_class=3)
    fewer = {
        name: list(rows)
        for name, rows in changed.items()
    }
    fewer["probability_calibration_fit"] = [
        item for item in fewer["probability_calibration_fit"]
        if item.row.outcome_state != "no_event" or item.row.q_episode_id.endswith("-0")
    ]
    result = prepare_qt_probability_calibration(
        {name: tuple(rows) for name, rows in fewer.items()}, days, manifest
    )
    assert result.status == "NOT_EVALUABLE"
    assert "insufficient_no_event_episode_support" in result.not_evaluable_reasons


def test_calibration_replay_is_bit_for_bit_deterministic() -> None:
    first = _prepare()
    second = _prepare()
    assert first.temperature == second.temperature
    assert first.calibration_attestation_id == second.calibration_attestation_id
    assert first.threshold_fit_rows == second.threshold_fit_rows
    assert first.validation_audit_rows == second.validation_audit_rows


def test_temporal_and_unseen_holdouts_do_not_change_temperature_or_leave_the_split() -> None:
    observations, days, manifest = _build_split()
    baseline = prepare_qt_probability_calibration(observations, days, manifest)
    changed = {name: list(rows) for name, rows in observations.items()}
    changed["temporal_test"].append(
        _observation(
            "temporal_test",
            q_episode_id="sealed-temporal-event",
            row_id="sealed-temporal-row",
            day=TEMPORAL_DAYS[0],
            state="stop_first",
            logits=(Decimal("900"), Decimal("-900"), Decimal("20"), Decimal("0")),
        )
    )
    changed["unseen_instrument_test"].append(
        _observation(
            "unseen_instrument_test",
            q_episode_id="sealed-unseen-event",
            row_id="sealed-unseen-row",
            day=UNSEEN_DAYS[0],
            state="late_target",
            logits=(Decimal("-800"), Decimal("800"), Decimal("0"), Decimal("1")),
        )
    )
    replay = prepare_qt_probability_calibration(
        {name: tuple(rows) for name, rows in changed.items()}, days, manifest
    )
    assert baseline.temperature == replay.temperature
    assert baseline.calibration_attestation_id == replay.calibration_attestation_id
    output_ids = {
        row.row_id for row in (*replay.threshold_fit_rows, *replay.validation_audit_rows)
    }
    assert "sealed-temporal-row" not in output_ids
    assert "sealed-unseen-row" not in output_ids


def test_shared_utc_day_is_rejected_across_partition_manifests() -> None:
    observations, days, manifest = _build_split(threshold_days=CAL_DAYS)
    with pytest.raises(ValueError, match="UTC days must be disjoint"):
        prepare_qt_probability_calibration(observations, days, manifest)


def test_perfectly_ranked_calibration_scores_have_no_finite_positive_temperature_minimum() -> None:
    observations, days, manifest = _build_split()
    changed = {name: list(rows) for name, rows in observations.items()}
    for index, item in enumerate(changed["probability_calibration_fit"]):
        assert item.row.outcome_state is not None
        state_index = CLASSES.index(item.row.outcome_state)
        logits = [Decimal("0")] * 4
        logits[state_index] = Decimal("2")
        changed["probability_calibration_fit"][index] = replace(
            item,
            logits=tuple(logits),  # type: ignore[arg-type]
        )
    result = prepare_qt_probability_calibration(
        {name: tuple(rows) for name, rows in changed.items()}, days, manifest
    )
    assert result.status == "NOT_EVALUABLE"
    assert result.temperature is None
    assert result.not_evaluable_reasons == ("no_finite_positive_temperature_minimiser",)


def test_validation_outcome_changes_cannot_reselect_the_operating_cutoff() -> None:
    result = _prepare()
    baseline = select_q_t_alert_family_policy_after_calibration(
        result, candidate_thresholds=(Decimal("0.50"),)
    )
    audit_rows = list(result.validation_audit_rows)
    audit_rows[1] = replace(audit_rows[1], outcome_state="stop_first")
    mutated = replace(result, validation_audit_rows=tuple(audit_rows))
    changed = select_q_t_alert_family_policy_after_calibration(
        mutated, candidate_thresholds=(Decimal("0.50"),)
    )
    assert baseline.selected_mode == changed.selected_mode
    assert baseline.selected_threshold == changed.selected_threshold
    assert baseline.canonical_selection.candidate_metrics == (
        changed.canonical_selection.candidate_metrics
    )
    assert baseline.union_selection.candidate_metrics == (
        changed.union_selection.candidate_metrics
    )


def test_split_rejects_a_tau_duration_that_differs_from_the_frozen_cell() -> None:
    observations, days, manifest = _build_split()
    changed = {name: list(rows) for name, rows in observations.items()}
    first = changed["probability_calibration_fit"][0]
    changed["probability_calibration_fit"][0] = replace(
        first,
        row=replace(first.row, tau=first.row.tau + timedelta(minutes=1)),
    )
    with pytest.raises(ValueError, match="frozen"):
        prepare_qt_probability_calibration(
            {name: tuple(rows) for name, rows in changed.items()},
            days,
            manifest,
        )
