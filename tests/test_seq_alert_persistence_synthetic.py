from __future__ import annotations

import importlib.util
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

_MODULE_NAME = "_seq_alert_persistence_synthetic"
_MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "research"
    / "seq_alert_persistence_synthetic.py"
)
_MODULE_SPEC = importlib.util.spec_from_file_location(_MODULE_NAME, _MODULE_PATH)
if _MODULE_SPEC is None or _MODULE_SPEC.loader is None:
    raise ImportError(f"Could not load synthetic alert harness from {_MODULE_PATH}")
_MODULE = importlib.util.module_from_spec(_MODULE_SPEC)
sys.modules[_MODULE_NAME] = _MODULE
_MODULE_SPEC.loader.exec_module(_MODULE)

H_TAU_CELLS = _MODULE.H_TAU_CELLS
POLICY_PERSISTENCE = _MODULE.POLICY_PERSISTENCE
POLICY_SINGLE = _MODULE.POLICY_SINGLE
SYNTHETIC_CROSSING_THRESHOLD = _MODULE.SYNTHETIC_CROSSING_THRESHOLD
BarStatus = _MODULE.BarStatus
EpisodeOutcome = _MODULE.EpisodeOutcome
ScanStatus = _MODULE.ScanStatus
build_synthetic_scenarios = _MODULE.build_synthetic_scenarios
render_report = _MODULE.render_report
run_scenario = _MODULE.run_scenario
scan_episode = _MODULE.scan_episode


def _scenario(scenario_id: str) -> Any:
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


def test_fixed_inventory_has_fourteen_scenarios_and_twenty_one_days() -> None:
    scenarios = build_synthetic_scenarios()
    assert len(scenarios) == 14
    assert all(len(item.complete_eligible_utc_days) == 21 for item in scenarios)
    assert len({item.scenario_id for item in scenarios}) == 14


def test_isolated_spikes_separated_by_two_lows_are_rejected() -> None:
    scenario = _scenario("isolated_spikes_separated")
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
    assert persistence.alert is None
    assert persistence.status is ScanStatus.NO_WARNING


def test_alternating_high_low_high_triggers_on_the_third_bar() -> None:
    scenario = _scenario("alternating_h_l_h")
    episode = scenario.episodes[0]
    result = scan_episode(
        episode.q_episode_id,
        episode.cells,
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_PERSISTENCE,
    )

    assert result.alert is not None
    assert result.alert.bar_index == 2
    assert result.alert.available_at == episode.cells[0].bars[2].forecast_available_at


def test_two_highs_then_low_triggers_on_third_bar_not_second() -> None:
    scenario = _scenario("persistent_early_evidence")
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

    assert result.alert is not None
    assert result.alert.bar_index == 2
    assert result.alert.available_at == traces[0].bars[2].forecast_available_at
    assert result.status is ScanStatus.WARNING


def test_persistent_evidence_is_not_backdated() -> None:
    scenario = _scenario("persistent_early_evidence")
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


def test_first_alert_only_per_cell_and_family_no_within_episode_rearm() -> None:
    scenario = _scenario("alternating_h_l_h")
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


def test_genuine_one_bar_hll_is_missed_by_persistence() -> None:
    report = run_scenario(_scenario("genuine_one_bar_surge"))
    single = report["policies"][POLICY_SINGLE]
    persistence = report["policies"][POLICY_PERSISTENCE]

    assert single["early_warning_episode_count"] == 1
    assert single["event_recall"] == "1.000000"
    assert persistence["early_warning_episode_count"] == 0
    assert persistence["missed_early_event_episode_count"] == 1
    assert persistence["missed_genuine_one_bar_early_events"] == 1


def test_delayed_availability_charges_third_bar_time_and_late_alert() -> None:
    report = run_scenario(_scenario("delayed_forecast_availability"))
    single = report["policies"][POLICY_SINGLE]
    persistence = report["policies"][POLICY_PERSISTENCE]

    assert single["event_recall"] == "0.000000"
    assert persistence["event_recall"] == "0.000000"
    assert single["correct_but_late_episode_count"] == 1
    assert persistence["correct_but_late_episode_count"] == 1
    assert report["comparison"]["persistence_minus_reference_delay_bars_p50"] == 2


def test_missing_stale_gap_and_incomplete_support_are_not_zero_scores() -> None:
    scenario_ids = (
        "missing_forecast_support",
        "gap_invalid_support",
        "stale_score_support",
        "incomplete_bar_support",
    )
    for scenario_id in scenario_ids:
        report = run_scenario(_scenario(scenario_id))
        for policy in (POLICY_SINGLE, POLICY_PERSISTENCE):
            summary = report["policies"][policy]
            assert summary["not_evaluable_episode_count"] == 1
            assert summary["false_unique_physical_episode_count"] == 0
            assert summary["evaluated_no_event_episode_count"] == 0
            assert summary["false_alert_point_rate_support_status"] == "NOT_EVALUABLE"
            assert summary["false_unique_physical_episodes_per_complete_day"] is None
        for cell in report["cell_diagnostics"][POLICY_PERSISTENCE]:
            assert cell["not_evaluable"] == 1
            assert cell["unavailable_bar_observation_count"] == 1


def test_out_of_order_availability_is_not_evaluable_or_reordered() -> None:
    episode = _scenario("persistent_early_evidence").episodes[0]
    trace = episode.cells[0]
    first, second = trace.bars[:2]
    later = replace(
        first,
        forecast_available_at=second.forecast_available_at + timedelta(seconds=1),
    )
    earlier = replace(
        second,
        forecast_available_at=second.forecast_available_at,
    )
    out_of_order_trace = replace(
        trace,
        bars=(later, earlier, *trace.bars[2:]),
    )
    result = scan_episode(
        episode.q_episode_id,
        (out_of_order_trace,),
        threshold=SYNTHETIC_CROSSING_THRESHOLD,
        policy=POLICY_SINGLE,
    )

    cell_result = result.cell_scans[0][1]
    assert result.status is ScanStatus.NOT_EVALUABLE
    assert cell_result.status is ScanStatus.NOT_EVALUABLE
    assert cell_result.alert is None
    assert cell_result.availability_order_invalid is True


def test_censored_tau_boundary_is_not_a_false_or_early_episode() -> None:
    report = run_scenario(_scenario("tau_boundary_censored"))
    for policy in (POLICY_SINGLE, POLICY_PERSISTENCE):
        summary = report["policies"][policy]
        assert summary["censored_episode_count"] == 1
        assert summary["early_event_episode_count_total"] == 0
        assert summary["false_unique_physical_episode_count"] == 0
        assert summary["evaluated_episode_count"] == 0


def test_post_censor_high_scores_cannot_trigger_either_policy() -> None:
    scenario = _scenario("tau_boundary_censored")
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


def test_sparse_and_dense_views_are_one_exposure_each() -> None:
    report = run_scenario(_scenario("sparse_vs_dense_cell_crossing"))
    persistence = report["policies"][POLICY_PERSISTENCE]

    assert report["input_physical_episode_count"] == 2
    assert persistence["evaluated_early_event_episode_count"] == 2
    assert persistence["early_warning_episode_count"] == 2
    assert persistence["duplicate_cell_alerts_suppressed"] == 27
    cells = report["cell_diagnostics"][POLICY_PERSISTENCE]
    assert cells[0]["warning"] == 2
    assert all(cell["warning"] == 1 for cell in cells[1:])


def test_dense_common_shock_counts_twenty_eight_distinct_physical_episodes() -> None:
    report = run_scenario(_scenario("dense_common_shock_28_instruments"))
    persistence = report["policies"][POLICY_PERSISTENCE]

    assert report["input_physical_episode_count"] == 28
    assert persistence["evaluated_early_event_episode_count"] == 28
    assert persistence["early_warning_episode_count"] == 28
    assert persistence["false_unique_physical_episode_count"] == 0
    assert persistence["duplicate_cell_alerts_suppressed"] == 28 * 27
    assert all(
        cell["warning"] == 28
        for cell in report["cell_diagnostics"][POLICY_PERSISTENCE]
    )


def test_weekly_clustered_no_event_days_report_every_day_and_full_denominator() -> None:
    report = run_scenario(_scenario("weekly_clustered_no_event_days"))
    persistence = report["policies"][POLICY_PERSISTENCE]
    daily = persistence["false_unique_physical_episodes_by_utc_day"]

    assert persistence["false_unique_physical_episode_count"] == 15
    assert persistence["complete_eligible_utc_day_denominator"] == 21
    assert persistence["false_unique_physical_episodes_per_complete_day"] == "0.714286"
    assert len(daily) == 21
    assert [
        item["false_unique_physical_episode_count"] for item in daily[:5]
    ] == [1] * 5
    assert [
        item["false_unique_physical_episode_count"] for item in daily[5:7]
    ] == [0, 0]
    assert [
        item["false_unique_physical_episode_count"] for item in daily[7:12]
    ] == [1] * 5
    assert [
        item["false_unique_physical_episode_count"] for item in daily[12:14]
    ] == [0, 0]
    assert [
        item["false_unique_physical_episode_count"] for item in daily[14:19]
    ] == [1] * 5
    assert [
        item["false_unique_physical_episode_count"] for item in daily[19:]
    ] == [0, 0]


def test_missing_early_episode_keeps_full_denominator_but_recall_is_unknown() -> None:
    scenario = _scenario("missing_forecast_support")
    episode = scenario.episodes[0]
    early_episode = replace(
        episode,
        outcome=EpisodeOutcome.EARLY_EVENT,
        target_touch_lower_bound_at=datetime(2026, 1, 6, 0, 30, tzinfo=UTC),
    )
    early_scenario = _MODULE.SyntheticScenario(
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


def test_report_is_deterministic_and_marks_fixture_uncertainty() -> None:
    first = render_report()
    second = render_report()

    assert first.encode("utf-8") == second.encode("utf-8")
    assert '"policy_selection": "NONE"' in first
    assert '"cusum_or_e_process": "EXCLUDED"' in first
    assert '"h_tau_cell_count": 28' in first
    assert '"uncertainty_status": "NOT_ESTIMATED_FIXED_FIXTURE_MATRIX"' in first
    assert '"monte_carlo": "NONE"' in first
    assert '"budget_disposition": "NOT_EVALUABLE_SYNTHETIC_ONLY"' in first


def test_episode_outcome_is_metadata_not_an_input_to_the_scanner() -> None:
    scenario = _scenario("persistent_early_evidence")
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
