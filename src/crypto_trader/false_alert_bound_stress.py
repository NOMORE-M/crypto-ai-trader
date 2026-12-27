"""Synthetic Monte Carlo stress tests for the Q_t family false-alert bound.

No market rows or fitted parameters are consumed. The current EWT-1 estimator
is reproduced literally so finite-sample coverage can be measured against
known synthetic physical-episode rates.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from math import ceil, exp, isfinite, log, sqrt
from random import Random
from statistics import median
from typing import Literal

FALSE_ALERT_BUDGET = 0.1
DEFAULT_SEED = 49520261227
CURRENT_BOOTSTRAP_SEED = 450
DEFAULT_BOOTSTRAP_DRAWS = 2_000
SENSITIVITY_BOOTSTRAP_DRAWS = (2_000, 10_000)
DEFAULT_CELL_COUNT = 28
MIN_COMPLETE_WEEKS = 10
MIN_EARLY_EPISODES = 20
MIN_EARLY_EVENT_WEEKS = 5
Z_975 = 1.959963984540054

DGP = Literal["poisson", "gamma_poisson", "negative_binomial", "burst_markov", "symbol_cluster"]
MULTIPLIER = Literal["gamma", "lognormal"]
CELL_OVERLAP = Literal["perfect_positive", "independent", "negative_association", "disjoint"]
WEEK_ALLOCATION = Literal["stochastic", "balanced", "extreme"]


@dataclass(frozen=True, slots=True)
class StressScenario:
    """One known-rate synthetic data-generating process."""

    dgp: DGP
    week_count: int
    true_rate_per_day: float
    weekly_fano: float = 1.0
    multiplier: MULTIPLIER = "gamma"
    cell_overlap: CELL_OVERLAP = "perfect_positive"
    week_allocation: WEEK_ALLOCATION = "stochastic"
    symbol_count: int = 28
    daily_shared_shock_fraction: float = 0.5
    unavailable_enabled_cell_count: int = 0
    early_episodes_per_active_week: float = 3.0
    early_event_week_probability: float = 0.8

    def __post_init__(self) -> None:
        if self.dgp not in (
            "poisson", "gamma_poisson", "negative_binomial",
            "burst_markov", "symbol_cluster",
        ):
            raise ValueError("Unsupported synthetic false-alert DGP.")
        if isinstance(self.week_count, bool) or not isinstance(self.week_count, int):
            raise ValueError("week_count must be an integer.")
        if self.week_count < 0:
            raise ValueError("week_count cannot be negative.")
        if not isfinite(self.true_rate_per_day) or not 0.0 < self.true_rate_per_day < 10.0:
            raise ValueError("true_rate_per_day must be finite and in (0, 10).")
        if not isfinite(self.weekly_fano) or self.weekly_fano < 1.0:
            raise ValueError("weekly_fano must be finite and at least one.")
        if self.multiplier not in ("gamma", "lognormal"):
            raise ValueError("Unsupported weekly multiplier distribution.")
        if self.cell_overlap not in (
            "perfect_positive", "independent", "negative_association", "disjoint",
        ):
            raise ValueError("Unsupported cross-cell overlap mode.")
        if self.week_allocation not in ("stochastic", "balanced", "extreme"):
            raise ValueError("Unsupported weekly count allocation.")
        if (
            isinstance(self.symbol_count, bool)
            or not isinstance(self.symbol_count, int)
            or self.symbol_count < 1
        ):
            raise ValueError("symbol_count must be a positive integer.")
        if not isfinite(self.daily_shared_shock_fraction) or not (
            0.0 <= self.daily_shared_shock_fraction <= 1.0
        ):
            raise ValueError("daily_shared_shock_fraction must be finite and in [0, 1].")
        if (
            isinstance(self.unavailable_enabled_cell_count, bool)
            or not isinstance(self.unavailable_enabled_cell_count, int)
            or not 0 <= self.unavailable_enabled_cell_count <= DEFAULT_CELL_COUNT
        ):
            raise ValueError("unavailable_enabled_cell_count must be in [0, 28].")
        if (
            not isfinite(self.early_episodes_per_active_week)
            or self.early_episodes_per_active_week < 0.0
        ):
            raise ValueError("early_episodes_per_active_week must be finite and non-negative.")
        if not isfinite(self.early_event_week_probability) or not (
            0.0 <= self.early_event_week_probability <= 1.0
        ):
            raise ValueError("early_event_week_probability must be finite and in [0, 1].")


@dataclass(frozen=True, slots=True)
class CellUnionDiagnostics:
    """Cell marginal counts alongside the correctly deduplicated episode union."""

    cell_count: int
    physical_episode_count: int
    summed_cell_alert_count: int
    duplicate_cell_alert_count: int
    overlap_fraction: float
    per_cell_counts: tuple[int, ...]
    deduplicated_week_counts: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class ProcedureSummary:
    """Monte Carlo operating characteristics for one upper-rate procedure."""

    name: str
    assumption_scope: str
    assumption_matches_dgp: bool
    coverage: float | None
    coverage_ci_95: tuple[float, float] | None
    false_pass_probability: float | None
    false_pass_ci_95: tuple[float, float] | None
    false_reject_probability: float | None
    false_reject_ci_95: tuple[float, float] | None
    mean_bound_width: float | None
    median_bound_width: float | None
    not_evaluable_rate: float
    evaluable_replication_count: int


@dataclass(frozen=True, slots=True)
class MonteCarloReport:
    """Known-truth stress result; values are simulation, never market estimates."""

    scenario: StressScenario
    seed: int
    replication_count: int
    bootstrap_draw_count: int
    complete_day_count: int
    complete_week_count: int
    family_budget_per_day: float
    support_status: Literal["EVALUABLE", "NOT_EVALUABLE", "MIXED"]
    support_reasons: tuple[str, ...]
    not_evaluable_replication_count: int
    evaluable_replication_count: int
    procedures: tuple[ProcedureSummary, ...]
    mean_early_episode_count: float
    median_early_episode_count: float
    mean_early_event_week_count: float
    median_early_event_week_count: float
    mean_sample_weekly_fano: float | None
    median_sample_weekly_fano: float | None
    zero_false_episode_replications: int
    one_false_episode_replications: int
    two_false_episode_replications: int
    multiple_false_episode_replications: int
    mean_naive_cell_inflation: float
    median_naive_cell_inflation: float
    direct_weekly_count_model_status: str
    arbitrary_dependence_bound_status: str


def _poisson_draw(rng: Random, mean: float) -> int:
    """Exact Knuth sampler, split into safe chunks for larger means."""
    if mean < 0.0:
        raise ValueError("Poisson mean cannot be negative.")
    if mean == 0.0:
        return 0
    chunks = max(1, ceil(mean / 20.0))
    chunk_mean = mean / chunks
    total = 0
    for _ in range(chunks):
        # Work in log space: exp(-lambda) rounds to 1.0 for sub-ulp
        # intensities, which otherwise makes the standard sampler return -1.
        log_product = 0.0
        count = 0
        log_limit = -chunk_mean
        while log_product > log_limit:
            count += 1
            uniform = rng.random()
            log_product = (
                float("-inf")
                if uniform == 0.0
                else log_product + log(uniform)
            )
        total += count - 1
    return total


def _week_multiplier(
    rng: Random,
    fano: float,
    distribution: MULTIPLIER,
    mean_count: float,
) -> float:
    """Unit-mean mixing variable targeting count Fano, not multiplier Fano."""
    if fano <= 1.0 or mean_count <= 0.0:
        return 1.0
    multiplier_variance = (fano - 1.0) / mean_count
    if distribution == "gamma":
        shape = 1.0 / multiplier_variance
        return rng.gammavariate(shape, multiplier_variance)
    variance_log = log(1.0 + multiplier_variance)
    return rng.lognormvariate(-variance_log / 2.0, sqrt(variance_log))


def _negative_binomial_week(rng: Random, mean: float, fano: float) -> int:
    if fano <= 1.0:
        return _poisson_draw(rng, mean)
    shape = mean / (fano - 1.0)
    scale = fano - 1.0
    return _poisson_draw(rng, rng.gammavariate(shape, scale))


def _markov_weekly_counts(
    rng: Random,
    week_count: int,
    mean_per_week: float,
) -> tuple[int, ...]:
    """Daily two-state Markov bursts persist across UTC week boundaries."""
    stationary_high = 0.08
    low_multiplier = 0.05
    high_multiplier = (
        1.0 - (1.0 - stationary_high) * low_multiplier
    ) / stationary_high
    probability_low_to_high = 0.02
    probability_high_to_low = 0.23
    daily_mean = mean_per_week / 7.0
    high = rng.random() < stationary_high
    weekly_totals: list[int] = []
    for _week in range(week_count):
        week_total = 0
        for _day in range(7):
            high = (
                rng.random() >= probability_high_to_low
                if high
                else rng.random() < probability_low_to_high
            )
            multiplier = high_multiplier if high else low_multiplier
            week_total += _poisson_draw(rng, daily_mean * multiplier)
        weekly_totals.append(week_total)
    return tuple(weekly_totals)


def _symbol_cluster_weekly_counts(
    rng: Random,
    scenario: StressScenario,
) -> tuple[int, ...]:
    """Shared day shocks spawn co-timed Q episodes across multiple symbols."""
    result: list[int] = []
    cluster_probability = 0.25
    nonempty_probability = 1.0 - (1.0 - cluster_probability) ** scenario.symbol_count
    expected_cluster_size = (
        scenario.symbol_count * cluster_probability / nonempty_probability
    )
    for _ in range(scenario.week_count):
        week_total = 0
        for _day in range(7):
            daily_multiplier = _week_multiplier(
                rng, scenario.weekly_fano, "gamma", scenario.true_rate_per_day
            )
            daily_mean = scenario.true_rate_per_day * daily_multiplier
            common_shock_rate = (
                daily_mean * scenario.daily_shared_shock_fraction
                / expected_cluster_size
            )
            common_shocks = _poisson_draw(rng, common_shock_rate)
            for _shock in range(common_shocks):
                cluster_size = 0
                while cluster_size == 0:
                    cluster_size = sum(
                        rng.random() < cluster_probability
                        for _symbol in range(scenario.symbol_count)
                    )
                week_total += cluster_size
            residual_mean = (
                daily_mean * (1.0 - scenario.daily_shared_shock_fraction)
                / scenario.symbol_count
            )
            for _symbol in range(scenario.symbol_count):
                week_total += _poisson_draw(rng, residual_mean)
        result.append(week_total)
    return tuple(result)


def _allocate_weekly_counts(
    rng: Random,
    weekly_counts: Sequence[int],
    allocation: WEEK_ALLOCATION,
) -> tuple[int, ...]:
    if allocation == "stochastic":
        return tuple(weekly_counts)
    total = sum(weekly_counts)
    week_count = len(weekly_counts)
    if week_count == 0:
        return ()
    if allocation == "extreme":
        result = [0] * week_count
        result[rng.randrange(week_count)] = total
        return tuple(result)
    base, remainder = divmod(total, week_count)
    result = [base] * week_count
    order = list(range(week_count))
    rng.shuffle(order)
    for index in order[:remainder]:
        result[index] += 1
    return tuple(result)


def simulate_weekly_false_episode_counts(
    scenario: StressScenario,
    *,
    seed: int,
) -> tuple[int, ...]:
    """Generate unique physical false Q episode counts for complete UTC weeks."""
    rng = Random(seed)
    mean_week = scenario.true_rate_per_day * 7.0
    if scenario.dgp == "poisson":
        values = tuple(
            _poisson_draw(rng, mean_week) for _ in range(scenario.week_count)
        )
    elif scenario.dgp == "gamma_poisson":
        values = tuple(
            _poisson_draw(
                rng,
                mean_week * _week_multiplier(
                    rng,
                    scenario.weekly_fano,
                    scenario.multiplier,
                    mean_week,
                ),
            )
            for _ in range(scenario.week_count)
        )
    elif scenario.dgp == "negative_binomial":
        values = tuple(
            _negative_binomial_week(rng, mean_week, scenario.weekly_fano)
            for _ in range(scenario.week_count)
        )
    elif scenario.dgp == "burst_markov":
        values = _markov_weekly_counts(rng, scenario.week_count, mean_week)
    else:
        values = _symbol_cluster_weekly_counts(rng, scenario)
    return _allocate_weekly_counts(rng, values, scenario.week_allocation)


def _cell_masks(
    rng: Random,
    episode_index: int,
    cell_count: int,
    overlap: CELL_OVERLAP,
) -> tuple[int, ...]:
    if overlap == "perfect_positive":
        return tuple(range(cell_count))
    if overlap == "negative_association":
        return (rng.randrange(cell_count),)
    if overlap == "disjoint":
        return (episode_index % cell_count,)
    selected = tuple(
        index for index in range(cell_count) if rng.random() < 0.5
    )
    return selected or (rng.randrange(cell_count),)


def deduplicate_cell_episode_union(
    weekly_counts: Sequence[int],
    *,
    cell_count: int = DEFAULT_CELL_COUNT,
    overlap: CELL_OVERLAP = "perfect_positive",
    seed: int = DEFAULT_SEED,
) -> CellUnionDiagnostics:
    """Assign each physical episode to cell masks and count its union exactly once."""
    if isinstance(cell_count, bool) or not isinstance(cell_count, int) or cell_count < 1:
        raise ValueError("cell_count must be a positive integer.")
    if overlap not in (
        "perfect_positive", "independent", "negative_association", "disjoint"
    ):
        raise ValueError("Unsupported cross-cell overlap mode.")
    if any(count < 0 for count in weekly_counts):
        raise ValueError("Weekly physical episode counts cannot be negative.")
    rng = Random(seed)
    per_cell: list[set[str]] = [set() for _ in range(cell_count)]
    week_unions: list[int] = []
    episode_index = 0
    for week_index, count in enumerate(weekly_counts):
        week_ids: set[str] = set()
        for event_index in range(count):
            episode_id = f"week-{week_index}:episode-{event_index}"
            week_ids.add(episode_id)
            mask = _cell_masks(rng, episode_index, cell_count, overlap)
            for cell_index in mask:
                per_cell[cell_index].add(episode_id)
            episode_index += 1
        week_unions.append(len(week_ids))
    union_ids: set[str] = set().union(*per_cell)
    summed = sum(len(values) for values in per_cell)
    unique = len(union_ids)
    return CellUnionDiagnostics(
        cell_count=cell_count,
        physical_episode_count=unique,
        summed_cell_alert_count=summed,
        duplicate_cell_alert_count=summed - unique,
        overlap_fraction=(summed - unique) / summed if summed else 0.0,
        per_cell_counts=tuple(len(values) for values in per_cell),
        deduplicated_week_counts=tuple(week_unions),
    )


def _nearest_rank(values: Sequence[float], probability: float) -> float:
    if not values:
        raise ValueError("A bootstrap quantile requires values.")
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, ceil(probability * len(ordered)) - 1))
    return ordered[index]


def _bootstrap_upper(
    weekly_counts: Sequence[int],
    *,
    draws: int,
    seed: int,
) -> float:
    rng = Random(seed)
    count = len(weekly_counts)
    rates = []
    for _ in range(draws):
        selected = [
            weekly_counts[rng.randrange(count)] for _ in range(count)
        ]
        rates.append(sum(selected) / (7.0 * count))
    return _nearest_rank(rates, 0.95)


def _moving_block_upper(
    weekly_counts: Sequence[int],
    *,
    draws: int,
    block_length: int = 2,
    seed: int = DEFAULT_SEED + 1,
) -> float:
    if block_length < 1:
        raise ValueError("block_length must be positive.")
    rng = Random(seed)
    count = len(weekly_counts)
    rates: list[float] = []
    block_count = ceil(count / block_length)
    for _ in range(draws):
        sample: list[int] = []
        for _block in range(block_count):
            start = rng.randrange(count)
            sample.extend(
                weekly_counts[(start + offset) % count]
                for offset in range(block_length)
            )
        rates.append(sum(sample[:count]) / (7.0 * count))
    return _nearest_rank(rates, 0.95)


def _weekly_fano(weekly_counts: Sequence[int]) -> float:
    if not weekly_counts:
        raise ValueError("Weekly counts are required.")
    mean_value = sum(weekly_counts) / len(weekly_counts)
    if mean_value <= 0.0 or len(weekly_counts) <= 1:
        return 1.0
    variance = sum((value - mean_value) ** 2 for value in weekly_counts) / (
        len(weekly_counts) - 1
    )
    return max(1.0, variance / mean_value)


def _wilson_interval(successes: int, trials: int) -> tuple[float, float] | None:
    if trials <= 0:
        return None
    proportion = successes / trials
    z2 = Z_975 * Z_975
    denominator = 1.0 + z2 / trials
    centre = (proportion + z2 / (2.0 * trials)) / denominator
    margin = (
        Z_975
        * sqrt(
            proportion * (1.0 - proportion) / trials
            + z2 / (4.0 * trials * trials)
        )
        / denominator
    )
    return max(0.0, centre - margin), min(1.0, centre + margin)


def _poisson_cdf(count: int, mean_value: float) -> float:
    if count < 0:
        return 0.0
    if mean_value < 0.0:
        raise ValueError("Poisson mean cannot be negative.")
    term = exp(-mean_value)
    total = term
    for index in range(1, count + 1):
        term *= mean_value / index
        total += term
    return min(1.0, total)


def exact_poisson_upper_count(count: int) -> float:
    """Numerical one-sided 95% Garwood upper count under homogeneous Poisson."""
    if count < 0:
        raise ValueError("count cannot be negative.")
    low = 0.0
    high = max(1.0, count + 10.0 * sqrt(count + 1.0) + 10.0)
    while _poisson_cdf(count, high) > 0.05:
        high *= 2.0
    for _ in range(100):
        middle = (low + high) / 2.0
        if _poisson_cdf(count, middle) > 0.05:
            low = middle
        else:
            high = middle
    return (low + high) / 2.0


def _wilson_hilferty_upper_count(count: int) -> float:
    if count == 0:
        return 2.995732273553991
    if count == 1:
        return 4.743864518390577
    degrees = 2.0 * (count + 1)
    z_95 = 1.6448536269514722
    approximation = (
        1.0
        - 2.0 / (9.0 * degrees)
        + z_95 * sqrt(2.0 / (9.0 * degrees))
    )
    return 0.5 * degrees * approximation ** 3


def current_ewt_upper_rate(
    weekly_counts: Sequence[int],
    *,
    draws: int = DEFAULT_BOOTSTRAP_DRAWS,
) -> float:
    """Reproduce EWT-1's max(week bootstrap, Fano-Poisson, point) diagnostic."""
    if not weekly_counts or draws < 1:
        raise ValueError("Non-empty weekly counts and positive draws are required.")
    if any(count < 0 for count in weekly_counts):
        raise ValueError("Weekly counts cannot be negative.")
    weeks = len(weekly_counts)
    days = 7 * weeks
    total = sum(weekly_counts)
    point_rate = total / days
    bootstrap_upper = _bootstrap_upper(
        weekly_counts, draws=draws, seed=CURRENT_BOOTSTRAP_SEED
    )
    fano = _weekly_fano(weekly_counts)
    effective_days = days / fano
    poisson_upper = _wilson_hilferty_upper_count(total) / effective_days
    return max(bootstrap_upper, poisson_upper, point_rate)


def moving_block_ewt_sensitivity_upper_rate(
    weekly_counts: Sequence[int],
    *,
    draws: int = DEFAULT_BOOTSTRAP_DRAWS,
) -> float:
    """Two-week circular block sensitivity, with the same Fano-Poisson max."""
    if not weekly_counts or draws < 1:
        raise ValueError("Non-empty weekly counts and positive draws are required.")
    days = 7 * len(weekly_counts)
    total = sum(weekly_counts)
    point_rate = total / days
    bootstrap_upper = _moving_block_upper(weekly_counts, draws=draws)
    fano = _weekly_fano(weekly_counts)
    poisson_upper = _wilson_hilferty_upper_count(total) / (days / fano)
    return max(bootstrap_upper, poisson_upper, point_rate)


def exact_poisson_upper_rate(
    weekly_counts: Sequence[int],
) -> float:
    """Exact homogeneous-Poisson sensitivity; not valid under general clustering."""
    if not weekly_counts:
        raise ValueError("Non-empty weekly counts are required.")
    return exact_poisson_upper_count(sum(weekly_counts)) / (7.0 * len(weekly_counts))


def _simulate_early_support(
    rng: Random,
    scenario: StressScenario,
) -> tuple[int, int]:
    episode_count = 0
    active_weeks = 0
    for _week in range(scenario.week_count):
        if rng.random() >= scenario.early_event_week_probability:
            continue
        weekly_episodes = _poisson_draw(
            rng, scenario.early_episodes_per_active_week
        )
        episode_count += weekly_episodes
        active_weeks += weekly_episodes > 0
    return episode_count, active_weeks


def _support_reasons(
    scenario: StressScenario,
    early_episode_count: int,
    early_event_week_count: int,
) -> tuple[str, ...]:
    reasons: list[str] = []
    if scenario.week_count * 7 < 70:
        reasons.append("insufficient_complete_utc_days")
    if scenario.week_count < MIN_COMPLETE_WEEKS:
        reasons.append("insufficient_complete_calendar_week_clusters")
    if scenario.unavailable_enabled_cell_count:
        reasons.append("required_enabled_cell_unavailable")
    if early_episode_count < MIN_EARLY_EPISODES:
        reasons.append("insufficient_distinct_early_event_episodes")
    if early_event_week_count < MIN_EARLY_EVENT_WEEKS:
        reasons.append("insufficient_early_event_week_clusters")
    return tuple(reasons)


def _procedure_summary(
    name: str,
    assumption_scope: str,
    assumption_matches_dgp: bool,
    bounds: Sequence[float | None],
    truths: Sequence[float],
    point_rates: Sequence[float],
    budget: float,
) -> ProcedureSummary:
    valid = [
        (upper, truth, point)
        for upper, truth, point in zip(bounds, truths, point_rates, strict=True)
        if upper is not None
    ]
    not_evaluable_rate = (
        sum(upper is None for upper in bounds) / len(bounds) if bounds else 1.0
    )
    if not valid:
        return ProcedureSummary(
            name, assumption_scope, assumption_matches_dgp,
            None, None, None, None, None, None,
            None, None, not_evaluable_rate, 0,
        )
    covered = sum(upper >= truth for upper, truth, _point in valid)
    above = [(upper, truth) for upper, truth, _point in valid if truth > budget]
    below = [(upper, truth) for upper, truth, _point in valid if truth <= budget]
    false_pass = sum(upper <= budget for upper, _truth in above)
    false_reject = sum(upper > budget for upper, _truth in below)
    widths = [max(0.0, upper - point) for upper, _truth, point in valid]
    return ProcedureSummary(
        name=name,
        assumption_scope=assumption_scope,
        assumption_matches_dgp=assumption_matches_dgp,
        coverage=covered / len(valid),
        coverage_ci_95=_wilson_interval(covered, len(valid)),
        false_pass_probability=(
            false_pass / len(above) if above else None
        ),
        false_pass_ci_95=_wilson_interval(false_pass, len(above)),
        false_reject_probability=(
            false_reject / len(below) if below else None
        ),
        false_reject_ci_95=_wilson_interval(false_reject, len(below)),
        mean_bound_width=sum(widths) / len(widths),
        median_bound_width=median(widths),
        not_evaluable_rate=not_evaluable_rate,
        evaluable_replication_count=len(valid),
    )


def run_monte_carlo(
    scenario: StressScenario,
    *,
    replications: int = 500,
    bootstrap_draws: int = DEFAULT_BOOTSTRAP_DRAWS,
    seed: int = DEFAULT_SEED,
    budget: float = FALSE_ALERT_BUDGET,
    cell_count: int = DEFAULT_CELL_COUNT,
) -> MonteCarloReport:
    """Measure finite-sample coverage, budget errors and family-union deduplication."""
    if replications < 1 or bootstrap_draws < 1:
        raise ValueError("replications and bootstrap_draws must be positive.")
    if not isfinite(budget) or not 0.0 < budget < 1.0:
        raise ValueError("budget must be finite and in (0, 1).")
    if isinstance(cell_count, bool) or not isinstance(cell_count, int) or cell_count < 1:
        raise ValueError("cell_count must be a positive integer.")
    baseline_reasons = tuple(
        reason for reason, failed in (
            ("insufficient_complete_utc_days", scenario.week_count * 7 < 70),
            (
                "insufficient_complete_calendar_week_clusters",
                scenario.week_count < MIN_COMPLETE_WEEKS,
            ),
        )
        if failed
    )
    current_bounds: list[float | None] = []
    moving_bounds: list[float | None] = []
    poisson_bounds: list[float | None] = []
    arbitrary_bounds: list[float | None] = []
    truths: list[float] = []
    naive_inflations: list[float] = []
    total_counts: list[int] = []
    point_rates: list[float] = []
    sampled_early_counts: list[int] = []
    sampled_early_weeks: list[int] = []
    sample_fanos: list[float] = []
    support_failure_reasons: set[str] = set(baseline_reasons)
    not_evaluable_replications = 0
    evaluable_replications = 0
    for replicate in range(replications):
        counts = simulate_weekly_false_episode_counts(
            scenario, seed=seed + replicate
        )
        early_rng = Random(seed + replicate + 31_337)
        early_count, early_weeks = _simulate_early_support(early_rng, scenario)
        sampled_early_counts.append(early_count)
        sampled_early_weeks.append(early_weeks)
        reasons = _support_reasons(scenario, early_count, early_weeks)
        support_failure_reasons.update(reasons)
        support_evaluable = not reasons
        if support_evaluable:
            evaluable_replications += 1
        else:
            not_evaluable_replications += 1
        cell_view = deduplicate_cell_episode_union(
            counts,
            cell_count=cell_count,
            overlap=scenario.cell_overlap,
            seed=seed + replicate + 17,
        )
        if cell_view.deduplicated_week_counts != counts:
            raise RuntimeError("Cell union changed physical weekly episode counts.")
        total = sum(counts)
        total_counts.append(total)
        if counts:
            sample_fanos.append(_weekly_fano(counts))
        point_rates.append(
            total / (7.0 * scenario.week_count)
            if scenario.week_count else 0.0
        )
        naive_inflations.append(
            cell_view.summed_cell_alert_count / total if total else 1.0
        )
        truth = scenario.true_rate_per_day
        truths.append(truth)
        if support_evaluable:
            current_bounds.append(
                current_ewt_upper_rate(counts, draws=bootstrap_draws)
            )
            moving_bounds.append(
                moving_block_ewt_sensitivity_upper_rate(
                    counts, draws=bootstrap_draws
                )
            )
            poisson_bounds.append(exact_poisson_upper_rate(counts))
            arbitrary_bounds.append(None)
        else:
            current_bounds.append(None)
            moving_bounds.append(None)
            poisson_bounds.append(None)
            arbitrary_bounds.append(None)
    dgp_matches_poisson = (
        scenario.dgp == "poisson"
        and scenario.week_allocation == "stochastic"
    )
    procedures = (
        _procedure_summary(
            "current_ewt1_week_bootstrap_plus_fano_poisson",
            "PROVISIONAL; observed-week Fano adjustment; full-week non-overlap bootstrap",
            False,
            current_bounds, truths, point_rates, budget,
        ),
        _procedure_summary(
            "two_week_circular_moving_block_sensitivity",
            "PROVISIONAL; circular two-week moving-block bootstrap plus same Fano-Poisson term",
            False,
            moving_bounds, truths, point_rates, budget,
        ),
        _procedure_summary(
            "exact_homogeneous_poisson_garwood_sensitivity",
            "Exact one-sided 95% only under homogeneous independent Poisson episode counts",
            dgp_matches_poisson,
            poisson_bounds, truths, point_rates, budget,
        ),
        _procedure_summary(
            "arbitrary_dependence_distribution_free",
            "No non-trivial finite upper bound from finite exposure without further assumptions",
            False,
            arbitrary_bounds, truths, point_rates, budget,
        ),
    )
    frequencies = {
        "zero": sum(count == 0 for count in total_counts),
        "one": sum(count == 1 for count in total_counts),
        "two": sum(count == 2 for count in total_counts),
        "multiple": sum(count >= 3 for count in total_counts),
    }
    return MonteCarloReport(
        scenario=scenario,
        seed=seed,
        replication_count=replications,
        bootstrap_draw_count=bootstrap_draws,
        complete_day_count=7 * scenario.week_count,
        complete_week_count=scenario.week_count,
        family_budget_per_day=budget,
        support_status=(
            "EVALUABLE" if not_evaluable_replications == 0
            else "NOT_EVALUABLE" if evaluable_replications == 0
            else "MIXED"
        ),
        support_reasons=tuple(sorted(support_failure_reasons)),
        not_evaluable_replication_count=not_evaluable_replications,
        evaluable_replication_count=evaluable_replications,
        procedures=procedures,
        zero_false_episode_replications=frequencies["zero"],
        one_false_episode_replications=frequencies["one"],
        two_false_episode_replications=frequencies["two"],
        multiple_false_episode_replications=frequencies["multiple"],
        mean_early_episode_count=(
            sum(sampled_early_counts) / len(sampled_early_counts)
        ),
        median_early_episode_count=median(sampled_early_counts),
        mean_early_event_week_count=(
            sum(sampled_early_weeks) / len(sampled_early_weeks)
        ),
        median_early_event_week_count=median(sampled_early_weeks),
        mean_sample_weekly_fano=(
            sum(sample_fanos) / len(sample_fanos) if sample_fanos else None
        ),
        median_sample_weekly_fano=median(sample_fanos) if sample_fanos else None,
        mean_naive_cell_inflation=(
            sum(naive_inflations) / len(naive_inflations)
        ),
        median_naive_cell_inflation=median(naive_inflations),
        direct_weekly_count_model_status=(
            "NOT_IMPLEMENTED: no predeclared dispersion prior with demonstrated "
            "small-sample coverage; do not substitute an unvalidated fit."
        ),
        arbitrary_dependence_bound_status=(
            "NOT_EVALUABLE: no finite distribution-free rate upper bound is "
            "identified by complete-day exposure and finite observed counts alone."
        ),
    )


def required_scenario_grid() -> tuple[StressScenario, ...]:
    """Required design points, including every issue-mandated week/rate/Fano grid."""
    scenarios: list[StressScenario] = []
    week_counts = (10, 15, 20, 30, 50, 100)
    rates = (0.05, 0.08, 0.10, 0.12, 0.20)
    clustered_rates = (0.08, 0.12)
    for weeks in week_counts:
        for rate in rates:
            scenarios.append(StressScenario("poisson", weeks, rate))
    dgp_values: tuple[DGP, ...] = ("gamma_poisson", "negative_binomial")
    for dgp in dgp_values:
        for fano in (1.0, 1.5, 2.0, 4.0):
            for weeks in week_counts:
                for rate in clustered_rates:
                    scenarios.append(
                        StressScenario(dgp, weeks, rate, weekly_fano=fano)
                    )
                    if dgp == "gamma_poisson":
                        scenarios.append(
                            StressScenario(
                                dgp, weeks, rate,
                                weekly_fano=fano, multiplier="lognormal",
                            )
                        )
    for weeks in week_counts:
        for rate in clustered_rates:
            scenarios.append(StressScenario("burst_markov", weeks, rate))
            scenarios.append(StressScenario("symbol_cluster", weeks, rate))
    allocations: tuple[WEEK_ALLOCATION, ...] = ("balanced", "extreme")
    for weeks in week_counts:
        for allocation in allocations:
            scenarios.append(
                StressScenario("poisson", weeks, 0.10, week_allocation=allocation)
            )
    scenarios.extend(required_cell_overlap_scenarios())
    scenarios.extend(required_symbol_cluster_scenarios())
    return tuple(scenarios)


def required_cell_overlap_scenarios(
    *,
    week_count: int = 20,
    true_rate_per_day: float = 0.12,
) -> tuple[StressScenario, ...]:
    """Hold the physical episode process fixed while varying 28-cell overlap."""
    overlap_modes: tuple[CELL_OVERLAP, ...] = (
        "perfect_positive",
        "independent",
        "negative_association",
        "disjoint",
    )
    return tuple(
        StressScenario(
            "poisson",
            week_count,
            true_rate_per_day,
            cell_overlap=mode,
        )
        for mode in overlap_modes
    )


def required_symbol_cluster_scenarios() -> tuple[StressScenario, ...]:
    """Vary symbol count and same-day shock concentration at fixed family rate."""
    return tuple(
        StressScenario(
            "symbol_cluster",
            20,
            0.12,
            symbol_count=symbol_count,
            daily_shared_shock_fraction=shared_fraction,
            weekly_fano=2.0,
        )
        for symbol_count in (5, 28, 100)
        for shared_fraction in (0.25, 0.75)
    )


def run_bootstrap_draw_sensitivity(
    scenario: StressScenario,
    *,
    replications: int = 250,
    seed: int = DEFAULT_SEED,
) -> tuple[MonteCarloReport, MonteCarloReport]:
    """Compare 2,000 and 10,000 resamples on identical outer simulation seeds."""
    two_thousand = run_monte_carlo(
        scenario, replications=replications, bootstrap_draws=2_000, seed=seed
    )
    ten_thousand = run_monte_carlo(
        scenario, replications=replications, bootstrap_draws=10_000, seed=seed
    )
    return two_thousand, ten_thousand


def monte_carlo_report_json(report: MonteCarloReport) -> str:
    """Stable JSON representation for a research appendix or CSV/JSON export."""
    return json.dumps(asdict(report), sort_keys=True, indent=2)


def run_monte_carlo_grid(
    scenarios: Sequence[StressScenario],
    *,
    replications: int,
    bootstrap_draws: int,
    seed: int = DEFAULT_SEED,
) -> tuple[MonteCarloReport, ...]:
    """Run a deterministic grid with distinct, reproducible outer seeds."""
    return tuple(
        run_monte_carlo(
            scenario,
            replications=replications,
            bootstrap_draws=bootstrap_draws,
            seed=seed + 10_000 * index,
        )
        for index, scenario in enumerate(scenarios)
    )


def bootstrap_draw_sensitivity_scenarios() -> tuple[StressScenario, ...]:
    """Predeclared cases for 2,000 vs 10,000 bootstrap draw sensitivity."""
    return (
        StressScenario("poisson", 20, 0.10),
        StressScenario("gamma_poisson", 20, 0.12, weekly_fano=2.0),
        StressScenario("negative_binomial", 20, 0.12, weekly_fano=4.0),
        StressScenario("burst_markov", 20, 0.08),
        StressScenario("symbol_cluster", 20, 0.12, weekly_fano=2.0),
        StressScenario("poisson", 20, 0.12, week_allocation="extreme"),
    )


def _reference_scenarios() -> tuple[StressScenario, ...]:
    return (
        StressScenario("poisson", 10, 0.08),
        StressScenario("poisson", 20, 0.12),
        StressScenario("gamma_poisson", 10, 0.12, weekly_fano=2.0),
        StressScenario(
            "gamma_poisson", 20, 0.08,
            weekly_fano=4.0, multiplier="lognormal",
        ),
        StressScenario("negative_binomial", 10, 0.12, weekly_fano=4.0),
        StressScenario("burst_markov", 20, 0.08),
        StressScenario("symbol_cluster", 20, 0.12, weekly_fano=2.0),
        StressScenario("poisson", 20, 0.12, week_allocation="extreme"),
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
