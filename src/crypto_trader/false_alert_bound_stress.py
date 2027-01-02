"""Compatibility exports for the research-only false-alert stress library.

The canonical implementation lives in :mod:`crypto_trader.research.false_alert_bound_stress`.
The command-line entrypoint lives in `scripts/research/false_alert_bound_stress.py`.
"""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Sequence
from pathlib import Path

from .research.false_alert_bound_stress import (
    DEFAULT_CELL_COUNT,
    DEFAULT_SEED,
    SENSITIVITY_BOOTSTRAP_DRAWS,
    MonteCarloReport,
    StressScenario,
    _allocate_weekly_counts,
    _poisson_draw,
    _reference_scenarios,
    _weekly_fano,
    bootstrap_draw_sensitivity_scenarios,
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

__all__ = [
    "DEFAULT_CELL_COUNT",
    "DEFAULT_SEED",
    "SENSITIVITY_BOOTSTRAP_DRAWS",
    "MonteCarloReport",
    "StressScenario",
    "_allocate_weekly_counts",
    "_poisson_draw",
    "_reference_scenarios",
    "_weekly_fano",
    "bootstrap_draw_sensitivity_scenarios",
    "current_ewt_upper_rate",
    "deduplicate_cell_episode_union",
    "exact_poisson_upper_count",
    "exact_poisson_upper_rate",
    "monte_carlo_report_json",
    "moving_block_ewt_sensitivity_upper_rate",
    "required_cell_overlap_scenarios",
    "required_scenario_grid",
    "required_symbol_cluster_scenarios",
    "run_bootstrap_draw_sensitivity",
    "run_monte_carlo",
    "run_monte_carlo_grid",
    "simulate_weekly_false_episode_counts",
    "main",
]

def main(argv: Sequence[str] | None = None) -> None:
    """Compatibility entrypoint; use scripts/research/false_alert_bound_stress.py."""
    cli_path = (
        Path(__file__).resolve().parents[2]
        / "scripts"
        / "research"
        / "false_alert_bound_stress.py"
    )
    spec = importlib.util.spec_from_file_location(
        "_false_alert_stress_cli_compat", cli_path
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"False-alert stress CLI is unavailable at {cli_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    cli_main = getattr(module, "main", None)
    if not callable(cli_main):
        raise RuntimeError("False-alert stress CLI has no callable main entrypoint")
    cli_main(argv)

