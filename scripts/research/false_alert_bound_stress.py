#!/usr/bin/env python3
"""CLI for the reproducible synthetic false-alert-bound stress study."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict

from crypto_trader.research.false_alert_bound_stress import (
    DEFAULT_SEED,
    MonteCarloReport,
    _reference_scenarios,
    bootstrap_draw_sensitivity_scenarios,
    required_scenario_grid,
    run_bootstrap_draw_sensitivity,
    run_monte_carlo,
)


def main(argv: Sequence[str] | None = None) -> None:
    """Run the reference slice or the complete reproducible issue-495 grid."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full-grid",
        action="store_true",
        help="run all required DGP, rate, week, Fano and overlap scenarios",
    )
    parser.add_argument("--replications", type=int, default=250)
    parser.add_argument("--bootstrap-draws", type=int, default=2_000)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--draw-sensitivity",
        action="store_true",
        help="also compare 2,000 vs 10,000 draws on six predeclared scenarios",
    )
    args = parser.parse_args(argv)
    scenarios = (
        required_scenario_grid() if args.full_grid else _reference_scenarios()
    )
    reports: list[MonteCarloReport] = []
    for index, scenario in enumerate(scenarios):
        print(
            f"W2-495 scenario {index + 1}/{len(scenarios)}: "
            f"{scenario.dgp}, {scenario.week_count} weeks, "
            f"rate={scenario.true_rate_per_day}",
            file=sys.stderr,
            flush=True,
        )
        report = run_monte_carlo(
            scenario,
            replications=args.replications,
            bootstrap_draws=args.bootstrap_draws,
            seed=args.seed + 10_000 * index,
        )
        reports.append(report)
    result: dict[str, object] = {
        "seed": args.seed,
        "replications": args.replications,
        "bootstrap_draws": args.bootstrap_draws,
        "full_grid": args.full_grid,
        "scenario_count": len(scenarios),
        "reports": [asdict(report) for report in reports],
    }
    if args.draw_sensitivity:
        sensitivity: list[dict[str, object]] = []
        selected = bootstrap_draw_sensitivity_scenarios()
        for index, scenario in enumerate(selected):
            print(
                f"W2-495 draw sensitivity {index + 1}/{len(selected)}: "
                f"{scenario.dgp}, {scenario.week_count} weeks",
                file=sys.stderr,
                flush=True,
            )
            low, high = run_bootstrap_draw_sensitivity(
                scenario,
                replications=args.replications,
                seed=args.seed + 1_000_000 + 10_000 * index,
            )
            sensitivity.append(
                {
                    "scenario": asdict(scenario),
                    "draws_2000": asdict(low),
                    "draws_10000": asdict(high),
                }
            )
        result["draw_sensitivity"] = sensitivity
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
