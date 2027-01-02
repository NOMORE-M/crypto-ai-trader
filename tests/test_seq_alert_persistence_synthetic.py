from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

from scripts.seq_alert_persistence_synthetic import (
    H_TAU_CELLS,
    POLICY_PERSISTENCE,
    POLICY_SINGLE,
    SYNTHETIC_CROSSING_THRESHOLD,
    BarStatus,
    EpisodeOutcome,
    ScanStatus,
    SyntheticScenario,
    build_synthetic_scenarios,
    render_report,
    run_scenario,
    scan_episode,
)



def _scenario(scenario_id: str) -> SyntheticScenario:
    return next(
        scenario
        for scenario in build_synthetic_scenarios()
        if scenario.scenario_id == scenario_id
    )



def test_frozen_family_has_exactly_twenty_eight_distinct_views() -> None:
    assert len(H_TAU_CELLS) == 28
    assert len(set(H_TAU_CELLS)) == 28
    assert H_TAU_CELLS[0].label() == "15m/primary_min_h3_15m"
    assert H_TAU_CELLS[-1].label() == "24h/fixed_30m"



def test_isolated_spike_is_rejected_by_two_of_three() -> None:
    report = run_scenario(_scenario("isolated_spike"))
    single = report["policies"][POLICY_SINGLE]
    persistence = report["policies"][POLICY_PERSISTENCE]

    assert single["false_unique_physical_episode_count"] == 1
    assert persistence["false_unique_physical_episode_count"] == 0
    assert persistence["complete_eligible_utc_day_denominator"] == 30
    assert persistence["budget_disposition"] == "NOT_EVALUABLE_SYNTHETIC_ONLY"



def test_alternating_high_low_noise_can_still_trigger_two_of_three() -> None:
    scenario = _scenario("alternating_noise")
    episode = scenario.episodes[0]
    single = scan_episode(
        episode.q_episode_id,
        episode.cells,
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_SINGLE,
    )
    persistence = scan_episode(
        episode.q_episode_id,
        episode.cells,
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_PERSISTENCE,
    )

    assert single.alert is not None
    assert single.alert.bar_index == 0
    assert persistence.alert is not None
    assert persistence.alert.bar_index == 2
    first_cell = persistence.cell_scans[0][1]
    assert first_cell.alert is not None
    assert (
        first_cell.alert.available_at
        == episode.cells[0].bars[2].forecast_available_at
    )



def test_actual_second_qualifying_bar_availability_is_not_backdated() -> None:
    scenario = _scenario("persistent_evidence")
    episode = scenario.episodes[0]
    reference = scan_episode(
        episode.q_episode_id,
        episode.cells,
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_SINGLE,
    )
    persistence = scan_episode(
        episode.q_episode_id,
        episode.cells,
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_PERSISTENCE,
    )

    assert reference.alert is not None
    assert persistence.alert is not None
    assert reference.alert.bar_index == 1
    assert persistence.alert.bar_index == 2
    assert (
        persistence.alert.available_at
        == episode.cells[0].bars[2].forecast_available_at
    )
    assert persistence.alert.available_at > reference.alert.available_at




def test_two_consecutive_qualifying_bars_wait_for_complete_three_bar_window() -> None:
    scenario = _scenario("persistent_evidence")
    episode = scenario.episodes[0]
    traces = tuple(
        replace(
            trace,
            bars=(
                replace(trace.bars[0], score=Decimal("0.91")),
                replace(trace.bars[1], score=Decimal("0.92")),
                replace(trace.bars[2], score=Decimal("0.10")),
                *trace.bars[3:],
            ),
        )
        for trace in episode.cells
    )
    result = scan_episode(
        episode.q_episode_id,
        traces,
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_PERSISTENCE,
    )

    two_bar_traces = tuple(
        replace(trace, bars=trace.bars[:2]) for trace in traces
    )
    incomplete = scan_episode(
        episode.q_episode_id,
        two_bar_traces,
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_PERSISTENCE,
    )
    assert incomplete.status is ScanStatus.NOT_EVALUABLE
    assert incomplete.alert is None

    assert result.alert is not None
    assert result.alert.bar_index == 2
    assert result.alert.available_at == traces[0].bars[2].forecast_available_at
    assert result.status is ScanStatus.WARNING
    assert result.observed_cell_alert_count == 28



def test_first_alert_only_per_cell_and_family_no_within_episode_rearm() -> None:
    scenario = _scenario("alternating_noise")
    episode = scenario.episodes[0]
    result = scan_episode(
        episode.q_episode_id,
        episode.cells,
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_PERSISTENCE,
    )

    assert result.status is ScanStatus.WARNING
    assert result.observed_cell_alert_count == 28
    assert result.duplicate_cell_alerts_suppressed == 27
    assert all(
        cell_scan.alert is not None and cell_scan.alert.bar_index == 2
        for _, cell_scan in result.cell_scans
    )



def test_single_bar_surge_is_counted_as_a_persistence_miss() -> None:
    report = run_scenario(_scenario("genuine_one_bar_surge"))
    single = report["policies"][POLICY_SINGLE]
    persistence = report["policies"][POLICY_PERSISTENCE]

    assert single["early_warning_episode_count"] == 1
    assert single["event_recall"] == "1.000000"
    assert persistence["early_warning_episode_count"] == 0
    assert persistence["missed_early_event_episode_count"] == 1
    assert persistence["missed_genuine_one_bar_early_events"] == 1



def test_delayed_forecast_uses_actual_availability_and_counts_late_alert() -> None:
    report = run_scenario(_scenario("delayed_forecast_availability"))
    single = report["policies"][POLICY_SINGLE]
    persistence = report["policies"][POLICY_PERSISTENCE]

    assert single["event_recall"] == "0.000000"
    assert persistence["event_recall"] == "0.000000"
    assert single["correct_but_late_episode_count"] == 1
    assert persistence["correct_but_late_episode_count"] == 1
    assert report["comparison"]["persistence_minus_reference_delay_bars_p50"] == 1



def test_missing_stale_and_gap_invalid_support_is_not_filled_with_zero() -> None:
    report = run_scenario(_scenario("missing_stale_gap_invalid_support"))
    for policy in (POLICY_SINGLE, POLICY_PERSISTENCE):
        summary = report["policies"][policy]
        assert summary["not_evaluable_episode_count"] == 1
        assert summary["false_unique_physical_episode_count"] == 0
        assert summary["evaluated_no_event_episode_count"] == 0
        assert summary["false_unique_physical_episodes_per_complete_day"] is None
        assert summary["false_alert_point_rate_support_status"] == "NOT_EVALUABLE"
    persistence_cells = report["cell_diagnostics"][POLICY_PERSISTENCE]
    assert all(cell["not_evaluable"] == 1 for cell in persistence_cells)



def test_missing_enabled_cell_makes_family_comparison_not_evaluable() -> None:
    scenario = _scenario("isolated_spike")
    episode = scenario.episodes[0]
    incomplete_episode = replace(episode, cells=episode.cells[:-1])
    result = scan_episode(
        incomplete_episode.q_episode_id,
        incomplete_episode.cells,
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_SINGLE,
    )

    assert result.status is ScanStatus.NOT_EVALUABLE
    assert result.alert is not None



def test_censored_episode_is_not_fabricated_as_false_or_early() -> None:
    report = run_scenario(_scenario("censored_episode"))
    for policy in (POLICY_SINGLE, POLICY_PERSISTENCE):
        summary = report["policies"][policy]
        assert summary["censored_episode_count"] == 1
        assert summary["early_event_episode_count_total"] == 0
        assert summary["false_unique_physical_episode_count"] == 0
        assert summary["evaluated_episode_count"] == 0





def test_post_censor_high_scores_cannot_trigger_either_policy() -> None:
    scenario = _scenario("censored_episode")
    episode = scenario.episodes[0]
    assert episode.cells[0].bars[2].status is BarStatus.POST_CENSOR
    assert episode.cells[0].bars[3].status is BarStatus.POST_CENSOR

    for policy in (POLICY_SINGLE, POLICY_PERSISTENCE):
        result = scan_episode(
            episode.q_episode_id,
            episode.cells,
            threshold=SYNTHETIC_CROSSING_THRESHOLD,
            policy=policy,
        )
        assert result.status is ScanStatus.NOT_EVALUABLE
        assert result.alert is None
        cell_result = result.cell_scans[0][1]
        assert cell_result.eligible_bar_count == 2
        assert cell_result.unavailable_bar_count == 2

def test_valid_new_physical_episode_rearms_but_same_episode_does_not() -> None:
    report = run_scenario(_scenario("valid_new_episode_rearm"))
    persistence = report["policies"][POLICY_PERSISTENCE]

    assert persistence["false_unique_physical_episode_count"] == 2
    assert (
        persistence["observed_family_alert_episode_count_including_censored_or_unknown"]
        == 2
    )
    assert persistence["duplicate_cell_alerts_suppressed"] == 54



def test_dense_common_shock_counts_physical_episodes_not_twenty_eight_cells() -> None:
    report = run_scenario(_scenario("dense_common_shock"))
    persistence = report["policies"][POLICY_PERSISTENCE]

    assert report["input_physical_episode_count"] == 8
    assert persistence["evaluated_early_event_episode_count"] == 8
    assert persistence["early_warning_episode_count"] == 8
    assert persistence["false_unique_physical_episode_count"] == 0
    assert persistence["duplicate_cell_alerts_suppressed"] == 8 * 27
    assert all(
        cell["warning"] == 8
        for cell in report["cell_diagnostics"][POLICY_PERSISTENCE]
    )



def test_clustered_no_event_days_keep_complete_day_denominator() -> None:
    report = run_scenario(_scenario("clustered_no_event_days"))
    persistence = report["policies"][POLICY_PERSISTENCE]

    assert persistence["false_unique_physical_episode_count"] == 15
    assert persistence["complete_eligible_utc_day_denominator"] == 30
    assert persistence["false_unique_physical_episodes_per_complete_day"] == "0.500000"
    assert persistence["budget_disposition"] == "NOT_EVALUABLE_SYNTHETIC_ONLY"



def test_sparse_events_preserve_full_day_denominator_and_event_recall() -> None:
    report = run_scenario(_scenario("sparse_one_few_symbol_events"))
    persistence = report["policies"][POLICY_PERSISTENCE]

    assert persistence["complete_eligible_utc_day_denominator"] == 30
    assert persistence["evaluated_early_event_episode_count"] == 3
    assert persistence["early_warning_episode_count"] == 3
    assert persistence["event_recall"] == "1.000000"




def test_missing_early_episode_keeps_full_denominator_but_recall_not_evaluable(
) -> None:
    scenario = _scenario("missing_stale_gap_invalid_support")
    episode = scenario.episodes[0]
    early_episode = replace(
        episode,
        outcome=EpisodeOutcome.EARLY_EVENT,
        target_touch_lower_bound_at=datetime(2026, 1, 6, 0, 30, tzinfo=UTC),
    )
    early_scenario = SyntheticScenario(
        scenario.scenario_id,
        scenario.complete_eligible_utc_days,
        (early_episode,),
    )
    summary = run_scenario(early_scenario)["policies"][POLICY_PERSISTENCE]

    assert summary["early_event_episode_count_total"] == 1
    assert summary["evaluated_early_event_episode_count"] == 0
    assert summary["event_recall_denominator"] == 1
    assert summary["event_recall_status"] == "NOT_EVALUABLE"
    assert summary["event_recall"] is None



def test_complete_report_is_byte_identical_for_same_fixed_seed() -> None:
    first = render_report()
    second = render_report()

    assert first.encode("utf-8") == second.encode("utf-8")
    assert '"policy_selection": "NONE"' in first
    assert '"cusum_or_e_process": "EXCLUDED"' in first
    assert '"h_tau_cell_count": 28' in first
    assert '"budget_disposition": "NOT_EVALUABLE_SYNTHETIC_ONLY"' in first



def test_episode_outcome_is_metadata_not_an_input_to_the_scanner() -> None:
    scenario = _scenario("persistent_evidence")
    episode = scenario.episodes[0]
    original = scan_episode(
        episode.q_episode_id,
        episode.cells,
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_PERSISTENCE,
    )
    altered_outcome = replace(
        episode,
        outcome=EpisodeOutcome.NO_EVENT,
        target_touch_lower_bound_at=None,
    )
    repeated = scan_episode(
        altered_outcome.q_episode_id,
        altered_outcome.cells,
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_PERSISTENCE,
    )

    assert original == repeated
