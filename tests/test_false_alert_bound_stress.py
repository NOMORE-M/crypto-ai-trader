from __future__ import annotations

import json
from random import Random

import pytest

from crypto_trader.false_alert_bound_stress import main as legacy_main
from crypto_trader.research.false_alert_bound_stress import (
    DEFAULT_CELL_COUNT,
    DEFAULT_SEED,
    SENSITIVITY_BOOTSTRAP_DRAWS,
    StressScenario,
    _allocate_weekly_counts,
    _poisson_draw,
    _weekly_fano,
    current_ewt_upper_rate,
    deduplicate_cell_episode_union,
    exact_poisson_upper_count,
    exact_poisson_upper_rate,
    monte_carlo_report_json,
    moving_block_ewt_sensitivity_upper_rate,
    required_cell_overlap_scenarios,
    required_scenario_grid,
    required_symbol_cluster_scenarios,
    run_bootstrap_draw_sensitivity,
    run_monte_carlo,
    run_monte_carlo_grid,
    simulate_weekly_false_episode_counts,
)


def test_legacy_main_api_retains_cli_help() -> None:
    with pytest.raises(SystemExit) as exc_info:
        legacy_main(["--help"])
    assert exc_info.value.code == 0


def test_poisson_sampler_handles_sub_ulp_means_without_negative_counts() -> None:
    assert _poisson_draw(Random(0), 1e-18) == 0
    scenario = StressScenario(
        "symbol_cluster", 20, 0.12, weekly_fano=2.0
    )
    counts = simulate_weekly_false_episode_counts(
        scenario, seed=DEFAULT_SEED + 60_000
    )
    assert len(counts) == 20
    assert all(count >= 0 for count in counts)


def test_poisson_weekly_counts_are_seed_deterministic() -> None:
    scenario = StressScenario("poisson", 25, 0.08)
    first = simulate_weekly_false_episode_counts(scenario, seed=DEFAULT_SEED)
    second = simulate_weekly_false_episode_counts(scenario, seed=DEFAULT_SEED)
    assert first == second
    assert len(first) == 25
    assert all(type(count) is int and count >= 0 for count in first)


@pytest.mark.parametrize("fano", [1.0, 1.5, 2.0, 4.0])
def test_required_gamma_poisson_and_negative_binomial_fano_design_points(
    fano: float,
) -> None:
    gamma = StressScenario(
        "gamma_poisson", 15_000, 0.20, weekly_fano=fano
    )
    negative_binomial = StressScenario(
        "negative_binomial", 15_000, 0.20, weekly_fano=fano
    )
    gamma_counts = simulate_weekly_false_episode_counts(gamma, seed=19)
    nb_counts = simulate_weekly_false_episode_counts(negative_binomial, seed=19)
    gamma_observed = _weekly_fano(gamma_counts)
    nb_observed = _weekly_fano(nb_counts)
    tolerance = max(0.05, fano * 0.12)
    assert abs(gamma_observed - fano) <= tolerance
    assert abs(nb_observed - fano) <= tolerance


def test_lognormal_gamma_poisson_multiplier_is_deterministic_and_nonnegative() -> None:
    scenario = StressScenario(
        "gamma_poisson", 100, 0.12, weekly_fano=2.0, multiplier="lognormal"
    )
    first = simulate_weekly_false_episode_counts(scenario, seed=77)
    second = simulate_weekly_false_episode_counts(scenario, seed=77)
    assert first == second
    assert len(first) == 100
    assert all(count >= 0 for count in first)


def test_markov_burst_generator_is_deterministic_and_has_full_week_exposure() -> None:
    scenario = StressScenario("burst_markov", 100, 0.12)
    first = simulate_weekly_false_episode_counts(scenario, seed=123)
    second = simulate_weekly_false_episode_counts(scenario, seed=123)
    assert first == second
    assert len(first) == 100
    assert all(count >= 0 for count in first)
    assert max(first) >= min(first)


def test_symbol_cluster_generator_is_deterministic_and_preserves_episode_rate_order() -> None:
    scenario = StressScenario(
        "symbol_cluster", 2_000, 0.12, weekly_fano=1.5, symbol_count=28
    )
    first = simulate_weekly_false_episode_counts(scenario, seed=991)
    second = simulate_weekly_false_episode_counts(scenario, seed=991)
    assert first == second
    assert len(first) == 2_000
    observed_daily_rate = sum(first) / (7 * len(first))
    assert 0.09 < observed_daily_rate < 0.15


def test_zero_week_exposure_is_allowed_as_an_explicit_not_evaluable_case() -> None:
    scenario = StressScenario("poisson", 0, 0.10)
    assert simulate_weekly_false_episode_counts(scenario, seed=2) == ()
    report = run_monte_carlo(scenario, replications=5, bootstrap_draws=10)
    assert report.complete_day_count == 0
    assert report.complete_week_count == 0
    assert report.support_status == "NOT_EVALUABLE"
    assert report.not_evaluable_replication_count == 5
    assert report.evaluable_replication_count == 0
    assert all(item.coverage is None for item in report.procedures)
    assert all(item.not_evaluable_rate == 1.0 for item in report.procedures)


def test_zero_early_cohort_never_becomes_zero_false_alert_rate() -> None:
    scenario = StressScenario(
        "poisson",
        20,
        0.00001,
        early_episodes_per_active_week=0.0,
        early_event_week_probability=0.0,
    )
    report = run_monte_carlo(scenario, replications=5, bootstrap_draws=10)
    assert report.support_status == "NOT_EVALUABLE"
    assert report.not_evaluable_replication_count == 5
    assert "insufficient_distinct_early_event_episodes" in report.support_reasons
    assert "insufficient_early_event_week_clusters" in report.support_reasons
    assert report.zero_false_episode_replications == 5
    assert all(item.not_evaluable_rate == 1.0 for item in report.procedures)


def test_missing_required_family_cell_makes_all_policy_bound_metrics_not_evaluable() -> None:
    scenario = StressScenario(
        "poisson",
        20,
        0.12,
        early_episodes_per_active_week=20.0,
        early_event_week_probability=1.0,
        unavailable_enabled_cell_count=1,
    )
    report = run_monte_carlo(scenario, replications=3, bootstrap_draws=10)
    assert report.support_status == "NOT_EVALUABLE"
    assert "required_enabled_cell_unavailable" in report.support_reasons
    assert all(item.coverage is None for item in report.procedures)


def test_deduplicated_union_never_adds_the_same_physical_episode_per_cell() -> None:
    counts = (2, 0, 3, 1)
    result = deduplicate_cell_episode_union(
        counts, cell_count=DEFAULT_CELL_COUNT, overlap="perfect_positive"
    )
    assert result.physical_episode_count == sum(counts)
    assert result.deduplicated_week_counts == counts
    assert result.summed_cell_alert_count == DEFAULT_CELL_COUNT * sum(counts)
    assert result.duplicate_cell_alert_count == (
        (DEFAULT_CELL_COUNT - 1) * sum(counts)
    )
    assert result.overlap_fraction > 0.9


@pytest.mark.parametrize(
    "overlap",
    ["perfect_positive", "independent", "negative_association", "disjoint"],
)
def test_all_28_cell_overlap_modes_preserve_the_unique_physical_episode_union(
    overlap: str,
) -> None:
    counts = (5, 0, 3, 2)
    result = deduplicate_cell_episode_union(
        counts,
        cell_count=28,
        overlap=overlap,  # type: ignore[arg-type]
        seed=12,
    )
    assert result.physical_episode_count == 10
    assert result.deduplicated_week_counts == counts
    assert sum(result.per_cell_counts) == result.summed_cell_alert_count
    assert result.duplicate_cell_alert_count == (
        result.summed_cell_alert_count - 10
    )
    if overlap in ("negative_association", "disjoint"):
        assert result.summed_cell_alert_count == 10
    if overlap == "perfect_positive":
        assert result.summed_cell_alert_count == 280


def test_independent_channel_masks_produce_partial_overlap_not_cell_count_addition() -> None:
    result = deduplicate_cell_episode_union(
        (100,),
        cell_count=28,
        overlap="independent",
        seed=31,
    )
    assert result.physical_episode_count == 100
    assert result.summed_cell_alert_count > 100
    assert result.summed_cell_alert_count < 2_800
    assert result.duplicate_cell_alert_count > 0


def test_balanced_and_extreme_week_profiles_preserve_the_same_total() -> None:
    original = (1, 2, 3, 4, 5, 6)
    balanced = _allocate_weekly_counts(
        Random(2), original, "balanced"
    )
    extreme = _allocate_weekly_counts(
        Random(2), original, "extreme"
    )
    assert sum(balanced) == sum(original)
    assert max(balanced) - min(balanced) <= 1
    assert sum(extreme) == sum(original)
    assert sum(value > 0 for value in extreme) == 1
    assert max(extreme) == sum(original)


def test_exact_poisson_upper_count_matches_known_zero_and_one_event_limits() -> None:
    assert exact_poisson_upper_count(0) == pytest.approx(2.995732273553991, abs=1e-12)
    assert exact_poisson_upper_count(1) == pytest.approx(4.743864518390577, abs=1e-12)
    assert exact_poisson_upper_count(2) > exact_poisson_upper_count(1)


def test_exact_poisson_rate_is_positive_for_zero_observed_events() -> None:
    upper = exact_poisson_upper_rate((0,) * 10)
    assert upper == pytest.approx(2.995732273553991 / 70.0)
    assert upper > 0.0


def test_current_ewt_bootstrap_reproduces_deterministic_seeded_upper() -> None:
    counts = (0, 1, 0, 2, 0, 1, 0, 0, 1, 0)
    first = current_ewt_upper_rate(counts, draws=250)
    second = current_ewt_upper_rate(counts, draws=250)
    assert first == second
    assert first >= sum(counts) / 70.0


def test_moving_block_sensitivity_is_deterministic_and_not_lower_than_point_rate() -> None:
    counts = (0, 4, 0, 0, 3, 0, 0, 2, 0, 0, 0, 1)
    first = moving_block_ewt_sensitivity_upper_rate(counts, draws=300)
    second = moving_block_ewt_sensitivity_upper_rate(counts, draws=300)
    assert first == second
    assert first >= sum(counts) / (7.0 * len(counts))


def test_monte_carlo_reports_coverage_false_pass_reject_and_mc_intervals() -> None:
    scenario = StressScenario(
        "poisson",
        20,
        0.12,
        early_episodes_per_active_week=20.0,
        early_event_week_probability=1.0,
    )
    report = run_monte_carlo(
        scenario, replications=20, bootstrap_draws=30, seed=8
    )
    assert report.support_status == "EVALUABLE"
    assert report.not_evaluable_replication_count == 0
    assert report.evaluable_replication_count == 20
    assert report.complete_day_count == 140
    assert report.complete_week_count == 20
    assert report.family_budget_per_day == 0.1
    assert report.mean_sample_weekly_fano is not None
    assert report.median_sample_weekly_fano is not None
    assert report.zero_false_episode_replications + report.one_false_episode_replications + (
        report.two_false_episode_replications
    ) + report.multiple_false_episode_replications == 20
    assert len(report.procedures) == 4
    for procedure in report.procedures[:3]:
        assert procedure.coverage is not None
        assert procedure.coverage_ci_95 is not None
        assert procedure.mean_bound_width is not None
        assert procedure.median_bound_width is not None
        assert procedure.not_evaluable_rate == 0.0
    assert report.procedures[2].assumption_matches_dgp
    assert report.procedures[3].coverage is None
    assert report.procedures[3].not_evaluable_rate == 1.0
    assert report.direct_weekly_count_model_status.startswith("NOT_IMPLEMENTED")
    assert report.arbitrary_dependence_bound_status.startswith("NOT_EVALUABLE")


def test_poisson_bound_assumption_is_not_claimed_for_overdispersed_data() -> None:
    scenario = StressScenario(
        "gamma_poisson",
        20,
        0.12,
        weekly_fano=2.0,
        early_episodes_per_active_week=20.0,
        early_event_week_probability=1.0,
    )
    report = run_monte_carlo(scenario, replications=4, bootstrap_draws=10)
    assert not report.procedures[2].assumption_matches_dgp
    assert "homogeneous independent Poisson" in report.procedures[2].assumption_scope


def test_scenario_grid_covers_all_required_week_counts_rates_and_fano_values() -> None:
    scenarios = required_scenario_grid()
    assert len(scenarios) == 220
    assert {item.week_count for item in scenarios if item.dgp == "poisson"} == {
        10, 15, 20, 30, 50, 100
    }
    assert {item.true_rate_per_day for item in scenarios if item.dgp == "poisson"} == {
        0.05, 0.08, 0.10, 0.12, 0.20
    }
    for dgp in ("gamma_poisson", "negative_binomial"):
        assert {item.weekly_fano for item in scenarios if item.dgp == dgp} == {
            1.0, 1.5, 2.0, 4.0
        }
        assert {item.week_count for item in scenarios if item.dgp == dgp} == {
            10, 15, 20, 30, 50, 100
        }
    assert {
        item.week_count for item in scenarios if item.dgp == "burst_markov"
    } == {10, 15, 20, 30, 50, 100}
    assert {
        item.week_count for item in scenarios if item.dgp == "symbol_cluster"
    } == {10, 15, 20, 30, 50, 100}
    assert any(
        item.dgp == "gamma_poisson" and item.multiplier == "lognormal"
        for item in scenarios
    )
    assert any(item.week_allocation == "balanced" for item in scenarios)
    assert any(item.week_allocation == "extreme" for item in scenarios)


def test_monte_carlo_grid_uses_reproducible_distinct_scenario_seeds() -> None:
    scenarios = (
        StressScenario("poisson", 10, 0.08),
        StressScenario("gamma_poisson", 10, 0.12, weekly_fano=2.0),
    )
    first = run_monte_carlo_grid(
        scenarios, replications=2, bootstrap_draws=5, seed=31
    )
    second = run_monte_carlo_grid(
        scenarios, replications=2, bootstrap_draws=5, seed=31
    )
    assert first == second
    assert [item.seed for item in first] == [31, 10_031]


def test_required_overlap_scenarios_cover_positive_independent_negative_and_disjoint() -> None:
    scenarios = required_cell_overlap_scenarios()
    assert {item.cell_overlap for item in scenarios} == {
        "perfect_positive", "independent", "negative_association", "disjoint"
    }
    assert all(item.week_count == 20 and item.true_rate_per_day == 0.12 for item in scenarios)


def test_bootstrap_draw_sensitivity_uses_identical_outer_seeds() -> None:
    scenario = StressScenario(
        "poisson",
        10,
        0.12,
        early_episodes_per_active_week=20.0,
        early_event_week_probability=1.0,
    )
    low, high = run_bootstrap_draw_sensitivity(
        scenario, replications=2, seed=21
    )
    assert (low.bootstrap_draw_count, high.bootstrap_draw_count) == SENSITIVITY_BOOTSTRAP_DRAWS
    assert low.seed == high.seed == 21
    assert low.replication_count == high.replication_count == 2


def test_json_report_is_stable_and_serializable() -> None:
    report = run_monte_carlo(
        StressScenario("poisson", 0, 0.10),
        replications=2,
        bootstrap_draws=5,
    )
    encoded = monte_carlo_report_json(report)
    payload = json.loads(encoded)
    assert payload["support_status"] == "NOT_EVALUABLE"
    assert payload["complete_day_count"] == 0
    assert payload["mean_sample_weekly_fano"] is None


def test_stress_scenario_rejects_nonfinite_and_invalid_parameters() -> None:
    with pytest.raises(ValueError, match="true_rate"):
        StressScenario("poisson", 10, float("nan"))
    with pytest.raises(ValueError, match="weekly_fano"):
        StressScenario("negative_binomial", 10, 0.1, weekly_fano=float("inf"))
    with pytest.raises(ValueError, match="week_count"):
        StressScenario("poisson", -1, 0.1)
    with pytest.raises(ValueError, match="symbol_count"):
        StressScenario("symbol_cluster", 10, 0.1, symbol_count=1.5)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="overlap"):
        StressScenario("poisson", 10, 0.1, cell_overlap="unknown")  # type: ignore[arg-type]


def test_early_event_support_is_sampled_per_replication_and_reported() -> None:
    scenario = StressScenario(
        "poisson",
        10,
        0.10,
        early_episodes_per_active_week=2.5,
        early_event_week_probability=0.8,
    )
    report = run_monte_carlo(
        scenario, replications=40, bootstrap_draws=5, seed=495
    )
    assert report.not_evaluable_replication_count + report.evaluable_replication_count == 40
    assert report.mean_early_episode_count >= 0.0
    assert report.median_early_episode_count >= 0.0
    assert 0.0 <= report.mean_early_event_week_count <= 10.0
    expected_rate = report.not_evaluable_replication_count / 40
    assert report.procedures[0].not_evaluable_rate == expected_rate


def test_required_symbol_cluster_scenarios_vary_cohort_concentration() -> None:
    scenarios = required_symbol_cluster_scenarios()
    assert {item.symbol_count for item in scenarios} == {5, 28, 100}
    assert {item.daily_shared_shock_fraction for item in scenarios} == {0.25, 0.75}
    assert all(item.dgp == "symbol_cluster" for item in scenarios)
    assert all(item.true_rate_per_day == 0.12 for item in scenarios)


def test_full_required_grid_contains_all_cell_overlap_patterns() -> None:
    scenarios = required_scenario_grid()
    overlap_designs = [
        item for item in scenarios
        if item.week_count == 20
        and item.true_rate_per_day == 0.12
        and item.dgp == "poisson"
        and item.cell_overlap != "perfect_positive"
    ]
    assert {
        "independent", "negative_association", "disjoint"
    }.issubset({item.cell_overlap for item in overlap_designs})


def test_support_gate_stays_not_evaluable_when_one_required_cell_is_missing() -> None:
    scenario = StressScenario(
        "poisson",
        30,
        0.08,
        unavailable_enabled_cell_count=1,
        early_episodes_per_active_week=20.0,
        early_event_week_probability=1.0,
    )
    report = run_monte_carlo(scenario, replications=3, bootstrap_draws=5)
    assert report.support_status == "NOT_EVALUABLE"
    assert report.not_evaluable_replication_count == 3
    assert "required_enabled_cell_unavailable" in report.support_reasons


def test_seeded_monte_carlo_reference_report_is_emitted_for_vm_checkpoint(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Expose a reproducible screening table in the owner's PASS-line output."""
    scenarios = (
        StressScenario("poisson", 10, 0.08),
        StressScenario("poisson", 10, 0.12),
        StressScenario("poisson", 20, 0.10),
        StressScenario("gamma_poisson", 20, 0.12, weekly_fano=2.0),
        StressScenario("negative_binomial", 20, 0.12, weekly_fano=4.0),
        StressScenario("burst_markov", 20, 0.08),
        StressScenario("symbol_cluster", 20, 0.12, weekly_fano=2.0),
        StressScenario("poisson", 20, 0.12, week_allocation="extreme"),
    )
    report_rows: list[dict[str, object]] = []
    for index, scenario in enumerate(scenarios):
        report = run_monte_carlo(
            scenario,
            replications=250,
            bootstrap_draws=1_000,
            seed=DEFAULT_SEED + 10_000 * index,
        )
        report_rows.append(
            {
                "dgp": scenario.dgp,
                "weeks": scenario.week_count,
                "days": report.complete_day_count,
                "true_rate": scenario.true_rate_per_day,
                "fano_parameter": scenario.weekly_fano,
                "allocation": scenario.week_allocation,
                "support_status": report.support_status,
                "not_evaluable_rate": (
                    report.not_evaluable_replication_count / report.replication_count
                ),
                "mean_sample_fano": report.mean_sample_weekly_fano,
                "median_sample_fano": report.median_sample_weekly_fano,
                "procedures": [
                    {
                        "name": item.name,
                        "coverage": item.coverage,
                        "coverage_ci_95": item.coverage_ci_95,
                        "false_pass": item.false_pass_probability,
                        "false_pass_ci_95": item.false_pass_ci_95,
                        "false_reject": item.false_reject_probability,
                        "false_reject_ci_95": item.false_reject_ci_95,
                        "mean_bound_width": item.mean_bound_width,
                        "median_bound_width": item.median_bound_width,
                        "not_evaluable_rate": item.not_evaluable_rate,
                    }
                    for item in report.procedures
                ],
            }
        )
    summary: dict[str, object] = {
        "seed": DEFAULT_SEED,
        "replications": 250,
        "bootstrap_draws": 1_000,
        "family_budget_per_day": 0.1,
        "scenarios": report_rows,
        "scope": "synthetic reference slice, not full required_scenario_grid",
    }
    with capsys.disabled():
        print(
            "PASS: W2-495-MC-REPORT "
            + json.dumps(summary, sort_keys=True, separators=(",", ":")),
            flush=True,
        )
