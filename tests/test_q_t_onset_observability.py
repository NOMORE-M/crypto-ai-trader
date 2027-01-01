from __future__ import annotations

from dataclasses import fields, replace
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from crypto_trader.foundation import Instrument
from crypto_trader.market_intelligence import Candle
from crypto_trader.q_t_features import build_qt_feature_row
from crypto_trader.q_t_labels import QTOutcomeState
from crypto_trader.q_t_onset_observability import (
    QTOnsetDisposition,
    QTOnsetEpisode,
    QTOnsetExecutionStatus,
    QTOnsetSupportStatus,
    QTOnsetValidationError,
    QTTargetOnsetType,
    classify_qt_target_onset,
    summarize_qt_onset_observability,
)

BASE = datetime(2026, 3, 16, 0, 0, tzinfo=UTC)
TARGET_OPEN = BASE + timedelta(minutes=20)
TARGET_CLOSE = TARGET_OPEN + timedelta(minutes=5) - timedelta(milliseconds=1)
DEADLINE = BASE + timedelta(minutes=35)
ONE = Decimal("1")


def make_episode(
    episode_id: str = "episode-1",
    *,
    state: QTOutcomeState | None = QTOutcomeState.EARLY_TARGET,
    onset: QTTargetOnsetType = QTTargetOnsetType.OPEN_THROUGH_TARGET,
    first_feature: datetime | None = BASE + timedelta(minutes=5),
    first_forecast: datetime | None = BASE + timedelta(minutes=6),
    warning: datetime | None = BASE + timedelta(minutes=7),
    execution: QTOnsetExecutionStatus | None = QTOnsetExecutionStatus.UNFILLED,
    eq: Decimal | None = None,
    fill_at: datetime | None = None,
    unit_value: Decimal = Decimal("100"),
    max_unit_cost: Decimal = Decimal("101"),
    start: datetime = BASE,
    horizon: str = "1h",
    tau_id: str = "fixed_15m",
    deadline: datetime = DEADLINE,
) -> QTOnsetEpisode:
    offset = start - BASE
    lower = TARGET_OPEN + offset
    upper = (
        lower
        if onset is QTTargetOnsetType.OPEN_THROUGH_TARGET
        else TARGET_CLOSE + offset
    )
    if state is QTOutcomeState.NO_EVENT:
        lower = None
        upper = None
    first_feature = (
        first_feature + offset
        if first_feature == BASE + timedelta(minutes=5)
        else first_feature
    )
    first_forecast = (
        first_forecast + offset
        if first_forecast == BASE + timedelta(minutes=6)
        else first_forecast
    )
    warning = (
        warning + offset
        if warning == BASE + timedelta(minutes=7)
        else warning
    )
    deadline = deadline + offset if deadline == DEADLINE else deadline
    if execution is QTOnsetExecutionStatus.COMPLETE_FILLED:
        if eq is None:
            eq = Decimal("0.20")
        if fill_at is None:
            fill_at = start + timedelta(minutes=8)
    return QTOnsetEpisode(
        q_episode_id=episode_id,
        horizon_name=horizon,
        tau_id=tau_id,
        episode_start_feature_as_of=start,
        outcome_state=state,
        target_touch_lower_bound_at=lower,
        target_touch_upper_bound_at=upper,
        target_window_deadline_at=deadline,
        first_feature_available_at=first_feature,
        first_forecast_available_at=first_forecast,
        first_definitely_early_warning_available_at=warning,
        execution_status=execution,
        entry_fill_available_at=fill_at,
        entry_low_quality=eq,
        entry_unit_value=unit_value if eq is not None else None,
        maximum_entry_unit_cost=max_unit_cost if eq is not None else None,
        filled_quantity=ONE if eq is not None else None,
        rounded_quantity=ONE if eq is not None else None,
        fee_rounding_provenance_id="fee-rounding-evidence" if eq is not None else None,
        entry_evidence_q_episode_id=episode_id if eq is not None else None,
        entry_evidence_horizon_name=horizon if eq is not None else None,
        entry_evidence_tau_id=tau_id if eq is not None else None,
        entry_source_row_id=f"{episode_id}-source-row" if eq is not None else None,
        entry_replay_id=f"{episode_id}-replay" if eq is not None else None,
        entry_order_side="BUY" if eq is not None else None,
        entry_fill_complete=True if eq is not None else None,
        entry_fee_complete=True if eq is not None else None,
    )


def complete_days() -> tuple[date, ...]:
    first_monday = date(2026, 3, 16)
    return tuple(first_monday + timedelta(days=index) for index in range(70))


def full_support_events(
    onset: QTTargetOnsetType = QTTargetOnsetType.OPEN_THROUGH_TARGET,
) -> tuple[QTOnsetEpisode, ...]:
    rows: list[QTOnsetEpisode] = []
    for index in range(20):
        week = index // 4
        day_offset = week * 7 + index % 4
        start = datetime.combine(
            complete_days()[day_offset], datetime.min.time(), tzinfo=UTC
        )
        lower = start + timedelta(minutes=20)
        upper = (
            lower
            if onset is QTTargetOnsetType.OPEN_THROUGH_TARGET
            else lower + timedelta(minutes=5) - timedelta(milliseconds=1)
        )
        rows.append(
            QTOnsetEpisode(
                q_episode_id=f"full-support-{index:02d}",
                horizon_name="1h",
                tau_id="fixed_15m",
                episode_start_feature_as_of=start,
                outcome_state=QTOutcomeState.EARLY_TARGET,
                target_touch_lower_bound_at=lower,
                target_touch_upper_bound_at=upper,
                target_window_deadline_at=upper,
                first_feature_available_at=start + timedelta(minutes=5),
                first_forecast_available_at=start + timedelta(minutes=6),
                first_definitely_early_warning_available_at=start + timedelta(minutes=7),
                execution_status=QTOnsetExecutionStatus.COMPLETE_FILLED,
                entry_fill_available_at=start + timedelta(minutes=8),
                entry_low_quality=Decimal("0.20") + Decimal(index) / Decimal("100"),
                entry_unit_value=Decimal("100"),
                maximum_entry_unit_cost=Decimal("101"),
                filled_quantity=ONE,
                rounded_quantity=ONE,
                fee_rounding_provenance_id="fee-rounding-evidence",
                entry_evidence_q_episode_id=f"full-support-{index:02d}",
                entry_evidence_horizon_name="1h",
                entry_evidence_tau_id="fixed_15m",
                entry_source_row_id=f"source-{index:02d}",
                entry_replay_id=f"replay-{index:02d}",
                entry_order_side="BUY",
                entry_fill_complete=True,
                entry_fee_complete=True,
            )
        )
    return tuple(rows)


def full_support_unfilled_events() -> tuple[QTOnsetEpisode, ...]:
    """Supply the frozen support floor without adding complete-fill EQ samples."""
    rows: list[QTOnsetEpisode] = []
    for index in range(20):
        week = index // 4
        day_offset = week * 7 + index % 4
        start = datetime.combine(
            complete_days()[day_offset], datetime.min.time(), tzinfo=UTC
        )
        rows.append(
            make_episode(
                f"support-unfilled-{index:02d}",
                execution=QTOnsetExecutionStatus.UNFILLED,
                start=start,
            )
        )
    return tuple(rows)


def get_stratum(
    report,
    onset: QTTargetOnsetType = QTTargetOnsetType.OPEN_THROUGH_TARGET,
):
    return next(
        row
        for row in report.strata
        if row.horizon_name == "1h"
        and row.tau_id == "fixed_15m"
        and row.onset_type is onset
    )


def test_open_through_and_intrabar_target_onsets_use_label_interval_shape() -> None:
    open_episode = make_episode()
    intrabar_episode = make_episode(
        "intrabar",
        onset=QTTargetOnsetType.INTRABAR_TARGET_TOUCH,
    )

    assert classify_qt_target_onset(
        open_episode.outcome_state,
        open_episode.target_touch_lower_bound_at,
        open_episode.target_touch_upper_bound_at,
    ) is QTTargetOnsetType.OPEN_THROUGH_TARGET
    assert classify_qt_target_onset(
        intrabar_episode.outcome_state,
        intrabar_episode.target_touch_lower_bound_at,
        intrabar_episode.target_touch_upper_bound_at,
    ) is QTTargetOnsetType.INTRABAR_TARGET_TOUCH


@pytest.mark.parametrize(
    "state",
    (QTOutcomeState.STOP_FIRST, QTOutcomeState.NO_EVENT, None),
)
def test_stop_first_no_event_and_censored_outcomes_never_enter_target_strata(
    state: QTOutcomeState | None,
) -> None:
    episode = make_episode("other", state=state, warning=None, execution=None)
    if state is QTOutcomeState.NO_EVENT:
        episode = replace(
            episode,
            target_touch_lower_bound_at=None,
            target_touch_upper_bound_at=None,
        )
    report = summarize_qt_onset_observability(
        (episode,), complete_eligible_utc_days=(BASE.date(),)
    )

    assert len(report.strata) == 2
    assert all(row.target_episode_count == 0 for row in report.strata)
    assert report.non_target_or_censored_episode_count_by_variant == {
        ("1h", "fixed_15m"): 1
    }


def test_censored_tau_boundary_with_target_bounds_is_not_a_target_subtype() -> None:
    lower = BASE + timedelta(minutes=10)
    upper = lower + timedelta(minutes=5) - timedelta(milliseconds=1)
    episode = replace(
        make_episode("tau-censored", state=None, warning=None, execution=None),
        target_touch_lower_bound_at=lower,
        target_touch_upper_bound_at=upper,
        target_window_deadline_at=BASE + timedelta(minutes=12),
    )
    report = summarize_qt_onset_observability(
        (episode,), complete_eligible_utc_days=(BASE.date(),)
    )

    assert report.strata[0].target_episode_count == 0
    assert report.non_target_or_censored_episode_count_by_variant[
        ("1h", "fixed_15m")
    ] == 1


def test_late_target_candle_is_in_onset_count_but_not_early_warning_denominator() -> None:
    late = make_episode(
        "late-target",
        state=QTOutcomeState.LATE_TARGET,
        warning=None,
        execution=None,
        deadline=TARGET_OPEN - timedelta(milliseconds=1),
    )
    report = summarize_qt_onset_observability(
        (late,), complete_eligible_utc_days=(BASE.date(),)
    )
    metrics = get_stratum(report)

    assert metrics.target_episode_count == 1
    assert metrics.late_target_event_count == 1
    assert metrics.definite_early_event_count == 0
    assert metrics.definitely_early_warning_recall is None


def test_first_feature_at_or_after_target_is_structurally_unobservable() -> None:
    episode = make_episode(
        "no-lead",
        first_feature=TARGET_OPEN,
        first_forecast=TARGET_OPEN + timedelta(seconds=1),
        warning=None,
        execution=None,
    )
    report = summarize_qt_onset_observability(
        (episode,), complete_eligible_utc_days=(BASE.date(),)
    )
    metrics = get_stratum(report)

    assert metrics.no_definite_lead_window_count == 1
    assert metrics.positive_observable_lead_window_count == 0
    assert metrics.definitely_early_warning_count == 0
    assert metrics.decomposition[QTOnsetDisposition.NO_DEFINITE_LEAD_WINDOW] == 1
    assert metrics.definitely_early_warning_recall is None


def test_missing_first_feature_opportunity_is_unknown_not_unobservable() -> None:
    episode = make_episode(
        "unknown-opportunity",
        first_feature=None,
        first_forecast=None,
        warning=None,
        execution=None,
    )
    report = summarize_qt_onset_observability(
        (episode,), complete_eligible_utc_days=(BASE.date(),)
    )
    metrics = get_stratum(report)

    assert metrics.opportunity_unknown_count == 1
    assert metrics.no_definite_lead_window_count == 0
    assert metrics.decomposition[QTOnsetDisposition.OPPORTUNITY_UNKNOWN] == 1


def test_positive_feature_window_without_a_definitely_early_forecast_is_separate() -> None:
    episode = make_episode(
        "late-forecast",
        first_forecast=TARGET_OPEN + timedelta(seconds=1),
        warning=None,
        execution=None,
    )
    report = summarize_qt_onset_observability(
        (episode,), complete_eligible_utc_days=(BASE.date(),)
    )
    metrics = get_stratum(report)

    assert metrics.positive_observable_lead_window_count == 1
    assert metrics.forecast_first_available_at_or_after_target_count == 1
    assert metrics.first_forecast_opportunity_missing_count == 0
    assert metrics.definitely_early_warning_count == 0
    assert metrics.decomposition[
        QTOnsetDisposition.DEFINITE_LEAD_NO_EARLY_FORECAST
    ] == 1


def test_missing_forecast_availability_is_not_reconstructed_from_feature_time() -> None:
    episode = make_episode(
        "missing-forecast",
        first_forecast=None,
        warning=None,
        execution=None,
    )
    report = summarize_qt_onset_observability(
        (episode,), complete_eligible_utc_days=(BASE.date(),)
    )
    metrics = get_stratum(report)

    assert metrics.positive_observable_lead_window_count == 1
    assert metrics.first_forecast_opportunity_missing_count == 1
    assert metrics.definitely_early_warning_count == 0
    assert metrics.decomposition[
        QTOnsetDisposition.DEFINITE_LEAD_NO_EARLY_FORECAST
    ] == 1


def test_intrabar_forecast_inside_target_interval_cannot_be_credited_early() -> None:
    intrabar = make_episode(
        "intrabar-ambiguous",
        onset=QTTargetOnsetType.INTRABAR_TARGET_TOUCH,
        warning=None,
        execution=None,
    )
    with pytest.raises(
        QTOnsetValidationError,
        match="credited_warning_is_not_definitely_early",
    ):
        replace(
            intrabar,
            first_definitely_early_warning_available_at=(
                TARGET_OPEN + timedelta(seconds=10)
            ),
            execution_status=QTOnsetExecutionStatus.UNFILLED,
        )


def test_open_through_target_warning_must_precede_exact_open_timestamp() -> None:
    episode = make_episode(
        "open-through",
        warning=None,
        execution=None,
    )
    with pytest.raises(
        QTOnsetValidationError,
        match="credited_warning_is_not_definitely_early",
    ):
        replace(
            episode,
            first_definitely_early_warning_available_at=TARGET_OPEN,
            execution_status=QTOnsetExecutionStatus.UNFILLED,
        )


def test_execution_unknown_and_unfilled_remain_distinct_from_false_alerts() -> None:
    rows = (
        make_episode(
            "unknown-execution",
            execution=QTOnsetExecutionStatus.UNKNOWN,
        ),
        make_episode("unfilled", execution=QTOnsetExecutionStatus.UNFILLED),
    )
    report = summarize_qt_onset_observability(
        rows, complete_eligible_utc_days=(BASE.date(),)
    )
    metrics = get_stratum(report)

    assert metrics.execution_unknown_count == 1
    assert metrics.unfilled_warning_count == 1
    assert metrics.definitely_early_warning_count == 2
    assert metrics.decomposition[QTOnsetDisposition.EXECUTION_UNKNOWN] == 1
    assert metrics.decomposition[
        QTOnsetDisposition.EARLY_WARNING_NOT_ACTIONABLE
    ] == 1
    assert report.non_target_or_censored_episode_count_by_variant.get(
        ("1h", "fixed_15m"), 0
    ) == 0


def test_complete_fill_with_eq_at_or_above_one_third_is_not_actionable() -> None:
    episode = make_episode(
        "high-eq",
        execution=QTOnsetExecutionStatus.COMPLETE_FILLED,
        eq=Decimal("0.34"),
    )
    report = summarize_qt_onset_observability(
        (episode, *full_support_unfilled_events()),
        complete_eligible_utc_days=complete_days(),
    )
    metrics = get_stratum(report)

    assert metrics.complete_fill_count == 1
    assert metrics.actionable_entry_count == 0
    assert metrics.filled_not_actionable_warning_count == 1
    assert metrics.unfilled_warning_count == 20
    assert metrics.complete_fill_eq_values == (Decimal("0.34"),)
    # One high-EQ complete fill plus twenty unfilled support episodes share
    # the same mutually exclusive disposition.
    assert metrics.decomposition[
        QTOnsetDisposition.EARLY_WARNING_NOT_ACTIONABLE
    ] == 21


def test_complete_fill_after_target_or_over_cap_is_not_actionable() -> None:
    late_fill = make_episode(
        "late-fill",
        execution=QTOnsetExecutionStatus.COMPLETE_FILLED,
        fill_at=TARGET_OPEN,
    )
    over_cap = make_episode(
        "over-cap",
        execution=QTOnsetExecutionStatus.COMPLETE_FILLED,
        unit_value=Decimal("102"),
        max_unit_cost=Decimal("101"),
    )
    report = summarize_qt_onset_observability(
        (late_fill, over_cap, *full_support_unfilled_events()),
        complete_eligible_utc_days=complete_days(),
    )
    metrics = get_stratum(report)

    assert metrics.complete_fill_count == 2
    assert metrics.actionable_entry_count == 0
    assert metrics.filled_not_actionable_warning_count == 2
    assert metrics.complete_fill_eq_values == (
        Decimal("0.20"),
        Decimal("0.20"),
    )


def test_all_early_event_categories_reconcile_without_merging_unknowns() -> None:
    rows = (
        make_episode(
            "unknown-feature",
            first_feature=None,
            first_forecast=None,
            warning=None,
            execution=None,
        ),
        make_episode(
            "no-lead",
            first_feature=TARGET_OPEN,
            first_forecast=TARGET_OPEN + timedelta(seconds=1),
            warning=None,
            execution=None,
        ),
        make_episode(
            "no-warning",
            warning=None,
            execution=None,
        ),
        make_episode(
            "unknown-execution",
            execution=QTOnsetExecutionStatus.UNKNOWN,
        ),
        make_episode("unfilled", execution=QTOnsetExecutionStatus.UNFILLED),
        make_episode(
            "complete-non-actionable",
            execution=QTOnsetExecutionStatus.COMPLETE_FILLED,
            eq=Decimal("0.50"),
        ),
        make_episode(
            "actionable",
            execution=QTOnsetExecutionStatus.COMPLETE_FILLED,
            eq=Decimal("0.20"),
        ),
    )
    report = summarize_qt_onset_observability(
        rows, complete_eligible_utc_days=(BASE.date(),)
    )
    metrics = get_stratum(report)

    assert sum(metrics.decomposition.values()) == metrics.definite_early_event_count
    assert metrics.definite_early_event_count == 7
    assert metrics.opportunity_unknown_count == 1
    assert metrics.no_definite_lead_window_count == 1
    assert metrics.definitely_early_warning_count == 4
    assert metrics.execution_unknown_count == 1
    assert metrics.unfilled_warning_count == 1
    assert metrics.filled_not_actionable_warning_count == 1
    assert metrics.actionable_entry_count == 1


def test_strata_and_exact_h_tau_variants_are_never_pooled() -> None:
    first = make_episode("first")
    other_horizon = make_episode("second", horizon="4h")
    other_tau = make_episode("third", tau_id="fixed_30m")
    other_onset = make_episode(
        "fourth", onset=QTTargetOnsetType.INTRABAR_TARGET_TOUCH
    )
    report = summarize_qt_onset_observability(
        (first, other_horizon, other_tau, other_onset),
        complete_eligible_utc_days=(BASE.date(),),
    )

    assert len(report.strata) == 6
    expected_counts = {
        ("1h", "fixed_15m", QTTargetOnsetType.OPEN_THROUGH_TARGET): 1,
        ("1h", "fixed_15m", QTTargetOnsetType.INTRABAR_TARGET_TOUCH): 1,
        ("4h", "fixed_15m", QTTargetOnsetType.OPEN_THROUGH_TARGET): 1,
        ("4h", "fixed_15m", QTTargetOnsetType.INTRABAR_TARGET_TOUCH): 0,
        ("1h", "fixed_30m", QTTargetOnsetType.OPEN_THROUGH_TARGET): 1,
        ("1h", "fixed_30m", QTTargetOnsetType.INTRABAR_TARGET_TOUCH): 0,
    }
    assert {
        (row.horizon_name, row.tau_id, row.onset_type): row.target_episode_count
        for row in report.strata
    } == expected_counts
    assert {
        (row.horizon_name, row.tau_id, row.onset_type)
        for row in report.strata
    } == {
        (horizon, tau, onset)
        for horizon, tau in (
            ("1h", "fixed_15m"),
            ("4h", "fixed_15m"),
            ("1h", "fixed_30m"),
        )
        for onset in QTTargetOnsetType
    }


def test_support_floor_is_applied_separately_to_each_onset_type() -> None:
    rows = full_support_events()
    report = summarize_qt_onset_observability(
        rows, complete_eligible_utc_days=complete_days()
    )
    open_metrics = get_stratum(report)
    intrabar_metrics = get_stratum(
        report, QTTargetOnsetType.INTRABAR_TARGET_TOUCH
    )

    assert open_metrics.support_status is QTOnsetSupportStatus.EVALUABLE
    assert open_metrics.definite_early_event_count == 20
    assert open_metrics.definitely_early_warning_recall == ONE
    assert open_metrics.actionable_entry_recall == Decimal("0.70")
    assert open_metrics.cost_complete_coverage_among_warnings == ONE
    assert open_metrics.sampling_no_lead_fraction_among_known == Decimal("0")
    assert open_metrics.forecast_late_availability_fraction_among_known == Decimal("0")
    assert open_metrics.first_forecast_opportunity_missing_count == 0
    assert open_metrics.complete_fill_eq_p50 == Decimal("0.29")
    assert open_metrics.complete_fill_eq_p75 == Decimal("0.34")
    assert open_metrics.complete_fill_eq_p90 == Decimal("0.37")
    assert len(open_metrics.warning_lead_seconds) == 20
    assert intrabar_metrics.support_status is QTOnsetSupportStatus.NOT_EVALUABLE
    assert intrabar_metrics.definitely_early_warning_recall is None


def test_incomplete_cohort_day_events_are_excluded_from_each_subtype_denominator() -> None:
    incomplete_start = BASE + timedelta(days=90)
    base_episode = make_episode("incomplete-day")
    episode = replace(
        base_episode,
        episode_start_feature_as_of=incomplete_start,
        target_touch_lower_bound_at=incomplete_start + timedelta(minutes=20),
        target_touch_upper_bound_at=incomplete_start + timedelta(minutes=20),
        target_window_deadline_at=incomplete_start + timedelta(minutes=35),
        first_feature_available_at=incomplete_start + timedelta(minutes=5),
        first_forecast_available_at=incomplete_start + timedelta(minutes=6),
        first_definitely_early_warning_available_at=incomplete_start + timedelta(minutes=7),
    )
    report = summarize_qt_onset_observability(
        (episode,), complete_eligible_utc_days=complete_days()
    )
    metrics = get_stratum(report)

    assert report.incomplete_cohort_day_episode_count == 1
    assert metrics.target_episode_count == 0
    assert metrics.support_status is QTOnsetSupportStatus.NOT_EVALUABLE


def test_duplicate_physical_episode_horizon_tau_is_rejected() -> None:
    episode = make_episode()
    with pytest.raises(
        QTOnsetValidationError,
        match="duplicate_physical_episode_horizon_tau",
    ):
        summarize_qt_onset_observability(
            (episode, episode), complete_eligible_utc_days=(BASE.date(),)
        )


def test_timezone_offsets_are_normalized_without_changing_lead_semantics() -> None:
    local_zone = timezone(timedelta(hours=10))
    episode = make_episode(
        "offset",
        start=BASE.astimezone(local_zone),
        first_feature=BASE.astimezone(local_zone) + timedelta(minutes=5),
        first_forecast=BASE.astimezone(local_zone) + timedelta(minutes=6),
        warning=BASE.astimezone(local_zone) + timedelta(minutes=7),
    )
    assert episode.episode_start_feature_as_of == BASE
    assert episode.first_feature_available_at == BASE + timedelta(minutes=5)


def test_invalid_timestamp_order_and_partial_execution_evidence_fail_closed() -> None:
    with pytest.raises(
        QTOnsetValidationError,
        match="forecast_available_before_feature_opportunity",
    ):
        make_episode(
            "forecast-before-feature",
            first_feature=BASE + timedelta(minutes=8),
            first_forecast=BASE + timedelta(minutes=7),
            warning=None,
            execution=None,
        )

    episode = make_episode("unknown", execution=QTOnsetExecutionStatus.UNKNOWN)
    with pytest.raises(
        QTOnsetValidationError,
        match="partial_execution_evidence_must_remain_unknown",
    ):
        replace(
            episode,
            entry_low_quality=Decimal("0.20"),
        )


def test_complete_fill_requires_fee_rounding_and_rounded_quantity_evidence() -> None:
    episode = make_episode(
        "complete",
        execution=QTOnsetExecutionStatus.COMPLETE_FILLED,
    )
    with pytest.raises(
        QTOnsetValidationError,
        match="filled_quantity_not_equal_to_rounded_quantity",
    ):
        replace(episode, rounded_quantity=Decimal("0.9"))
    with pytest.raises(
        QTOnsetValidationError,
        match="fee_rounding_provenance_missing",
    ):
        replace(episode, fee_rounding_provenance_id=" ")


def make_feature_candles(count: int) -> tuple[Candle, ...]:
    instrument = Instrument(
        exchange_id="binance",
        symbol="TEST/USDT",
        base_asset="TEST",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
    )
    candles = []
    for index in range(count):
        opened = BASE + timedelta(minutes=5 * index)
        close = Decimal("100") + Decimal(index) / Decimal("100")
        candles.append(
            Candle(
                instrument=instrument,
                timeframe="5m",
                open_time=opened,
                close_time=opened + timedelta(minutes=5) - timedelta(milliseconds=1),
                open=close,
                high=Decimal("101"),
                low=Decimal("100"),
                close=close,
                base_volume=Decimal("100"),
            )
        )
    return tuple(candles)


def test_complete_fill_evidence_must_match_episode_h_tau_and_buy_side() -> None:
    episode = make_episode(
        "identity-match",
        execution=QTOnsetExecutionStatus.COMPLETE_FILLED,
    )
    with pytest.raises(
        QTOnsetValidationError,
        match="entry_evidence_identity_mismatch",
    ):
        replace(episode, entry_evidence_q_episode_id="other-episode")
    with pytest.raises(
        QTOnsetValidationError,
        match="entry_evidence_not_a_buy",
    ):
        replace(episode, entry_order_side="SELL")


def test_target_future_candle_values_cannot_change_pre_cutoff_features_or_diagnostics() -> None:
    base_candles = make_feature_candles(21)
    cutoff = base_candles[-1].close_time
    feature = build_qt_feature_row(
        base_candles,
        feature_as_of=cutoff,
        available_at=cutoff,
    )
    ordinary_future = make_feature_candles(22)[-1]
    target_candle = replace(
        ordinary_future,
        open=Decimal("105"),
        high=Decimal("110"),
        low=Decimal("90"),
        close=Decimal("108"),
    )
    changed_future = (*base_candles, target_candle)
    changed_feature = build_qt_feature_row(
        changed_future,
        feature_as_of=cutoff,
        available_at=cutoff,
    )

    assert changed_feature == feature
    assert changed_feature.ordered_vector == feature.ordered_vector
    assert "target_candle" not in {field.name for field in fields(QTOnsetEpisode)}
    assert "candles" not in summarize_qt_onset_observability.__annotations__


def test_insufficient_support_keeps_rates_and_distribution_not_evaluable() -> None:
    rows = tuple(
        make_episode(
            f"small-{index}",
            execution=QTOnsetExecutionStatus.COMPLETE_FILLED,
        )
        for index in range(3)
    )
    report = summarize_qt_onset_observability(
        rows, complete_eligible_utc_days=complete_days()
    )
    metrics = get_stratum(report)

    assert metrics.support_status is QTOnsetSupportStatus.NOT_EVALUABLE
    assert metrics.definitely_early_warning_recall is None
    assert metrics.actionable_entry_recall is None
    assert metrics.warning_lead_seconds == ()
    assert metrics.complete_fill_eq_values == ()
