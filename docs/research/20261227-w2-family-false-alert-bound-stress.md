# W2 research note — finite-sample stress test for the Q_t family false-alert upper

**Date:** 27 December 2026  
**Issue:** #495 (P1)  
**Implementation:** \`src/crypto_trader/false_alert_bound_stress.py\`  
**Status:** synthetic harness and regression tests authored; Monte Carlo execution/results pending  
**Scope:** known-truth simulation only; no market, owner or fitted parameters

## 1. Question and existing procedure

The family policy has a budget \(B=0.1\) unique false physical Q episodes per complete eligible-cohort UTC day. The #450/#482 diagnostic is the maximum of (a) a 95th-percentile non-overlapping full-week cluster bootstrap with 2,000 resamples, (b) a Poisson-style upper count divided by Fano-reduced effective days, and (c) the observed point rate. Its weekly Fano is the unbiased sample variance of week counts divided by their sample mean, floored at one. For zero and one observed alert the implementation uses the exact one-sided Poisson upper counts; for two or more it uses the Wilson–Hilferty approximation. It is explicitly labelled PROVISIONAL.

The key question is not whether 2,000 resamples make the bootstrap numerically smooth. It is whether resampling 10–20 observed weekly clusters, then estimating a dependence adjustment from those same clusters, has acceptable finite-sample coverage and controls false-feasible decisions under plausible data-generating processes.

Related cluster-inference research motivates testing rather than transferring a rule of thumb. MacKinnon and Webb report that conventional cluster-robust methods and wild-bootstrap procedures can fail with few clusters, with sensitivity to cluster imbalance; their setting is regression inference, not this event-rate bound. MacKinnon, Nielsen and Webb compare jackknife/bootstrap variants and report more reliable inference in some small/unequal-cluster regression settings; their procedures do not automatically provide a valid interval for our Q-episode rate. Gafarov and Ura study higher-order cluster-robust regression inference and show that refinement can matter around ten clusters; this is also not a direct result for our method. The moving-block bootstrap reference explains why few total blocks can fail to capture enough time-series variation and why overlapping blocks are a useful sensitivity. These sources justify the synthetic stress design only; the actual Q-family coverage must be measured here.

## 2. Reproduced current method and comparisons

The harness reproduces the current EWT-1 weekly bootstrap sampling rule: \`Random(450)\`, repeated \`randrange(number_of_weeks)\` selection of exactly that many full-week clusters, rate denominator \(7W\), and the same nearest-rank 95th percentile. It reproduces the sample Fano adjustment, effective exposure, zero/one-event constants, Wilson–Hilferty approximation and maximum with the point rate.

The same synthetic event stream is passed to three sensitivities:

1. **Current EWT-1:** non-overlapping weekly bootstrap + observed-week Fano/Poisson term + point rate. This remains PROVISIONAL.
2. **Two-week circular moving-block:** a two-week circular moving-block bootstrap upper is substituted for the non-overlapping bootstrap term; the current Fano/Poisson and point-rate maximum is retained. This is a sensitivity, not a pre-validated replacement.
3. **Exact homogeneous-Poisson Garwood:** numerically solves the one-sided 95% Poisson tail and divides by full-day exposure. It is exact only for homogeneous independent Poisson physical-episode counts; results under other DGPs are deliberate misspecification comparisons.
4. **Arbitrary dependence:** no non-trivial finite distribution-free upper rate is returned from finite exposure and observed counts alone. The result is NOT_EVALUABLE rather than a fabricated worst-case bound.

A direct negative-binomial/Gamma-Poisson confidence procedure is deliberately not implemented. No dispersion prior/estimator has yet demonstrated small-sample coverage for this family decision. It must not be selected merely because a negative-binomial distribution generated the data.

## 3. Deterministic DGPs

The primary false-event truth is always the mean number of distinct physical Q episodes per complete cohort UTC day. All simulations use only standard-library random generators and fixed seeds. The Poisson sampler uses the Knuth product-of-uniforms construction in log space (`sum(log(U))` compared with `-lambda`) so very small positive Gamma-Poisson intensities cannot round `exp(-lambda)` to 1.0 and produce an invalid negative count.

- **Homogeneous Poisson:** independent weekly counts with mean \(7\lambda\); the only DGP where the exact Poisson sensitivity has its stated assumptions.
- **Week-varying Gamma-Poisson:** an independent unit-mean Gamma or lognormal weekly intensity multiplier; the multiplier variance is parameterized so the resulting weekly count Fano target is 1, 1.5, 2 or 4.
- **Negative-binomial weekly counts:** Gamma-Poisson construction with count mean \(7\lambda\) and the same predeclared weekly Fano targets 1, 1.5, 2 and 4.
- **Burst/Markov:** a daily two-state Markov intensity with persistent high/low regimes that can cross UTC week boundaries. The high regime is rare and intense; adjacent-day and clustered-week counts are preserved when aggregated.
- **Symbol/cohort shocks:** common daily shocks create co-timed Q episodes across sampled symbols; instrument-specific residual events remain separate. The expected unique episode rate is held fixed while symbol count and the common-shock fraction vary.

True-rate design points are 0.05, 0.08, 0.10, 0.12 and 0.20 per day. Weekly exposure counts are 10, 15, 20, 30, 50 and 100 (70, 105, 140, 210, 350 and 700 complete days). A Poisson total is also allocated in balanced and extreme one-week-concentrated profiles to compare weekly cluster imbalance with the same total event count. These are simulation choices, not estimated crypto event rates.

## 4. The 28-cell physical-episode union

Every simulated false event has one unique physical \`q_episode_id\`. Cell masks are varied without changing that underlying event stream:

- **Perfect positive:** the same episode alerts in all 28 cells.
- **Independent cell membership:** each episode is independently assigned to cells with a fixed probability, conditional on at least one cell alerting.
- **Negative association:** each physical episode is assigned to exactly one randomly selected cell.
- **Disjoint allocation:** episodes are allocated round-robin, producing disjoint, balanced cell sets.

The family weekly count is always the deduplicated union of physical episode IDs. The report also exposes the naive sum of cell alerts and duplicate inflation. Coverage of the family bound must not be evaluated using a sum of per-cell marginal alerts. With the physical event stream fixed, changing channel masks must not change the correctly deduplicated family count; any apparent family-rate increase from summing marginals is a counting error.

## 5. Support and finite-simulation uncertainty

Each Monte Carlo replication separately simulates early-event support. The production floors are applied unchanged: at least 70 complete UTC days, 10 complete weeks, 20 distinct early episodes in complete weeks, and five early-event weeks. A missing required enabled cell also makes the policy NOT_EVALUABLE. An empty cohort or zero complete-day exposure is unavailable, never a zero false-alert rate.

The early-event support generator is independent from the false-alert DGP and is only a support-gate stress fixture. The report contains evaluable and NOT_EVALUABLE replication counts/rates, mean/median sampled early episodes and active event weeks, and mean/median observed sample weekly Fano so the dependence adjustment's estimation noise is directly visible. Coverage is calculated among evaluable replications; its denominator and NOT_EVALUABLE rate are both reported.

For coverage, false-pass and false-reject proportions, the report includes two-sided 95% Wilson Monte Carlo intervals. False pass is \(P(U_{95}\leq B\mid\lambda>B)\). False reject is \(P(U_{95}>B\mid\lambda\leq B)\). Bound width is \(U_{95}\) minus the observed point rate. Zero, one, two and multiple false-episode replication counts are separate.

The module's full reference runner uses seed 49520261227, 500 outer replications per selected scenario and 2,000 bootstrap resamples. The ordinary VMware test suite also emits a compact, deterministic eight-scenario screening report (250 outer replications and 1,000 resamples per scenario) on a line prefixed `PASS: W2-495-MC-REPORT`; this is a screening slice, not the full grid. The helper \`required_scenario_grid()\` produces the broader design grid; \`required_cell_overlap_scenarios()\` and \`required_symbol_cluster_scenarios()\` expose the specific family-union and concentration sensitivities. \`run_bootstrap_draw_sensitivity()\` reruns the same outer seeds at 2,000 and 10,000 bootstrap draws. More bootstrap draws only reduce Monte Carlo error in the estimated bootstrap quantile; they do not create more independent weeks.

## 6. Results status and decision boundary

**No coverage percentages, false-pass rates or confidence intervals are claimed in this initial implementation checkpoint.** The harness and tests are authored but have not been executed in the repository VMware suite. The seeded screening report will be captured from the VM output and recorded here; the full scenario grid remains additional research work. A passing unit-test run alone is not evidence of coverage.

The current method remains PROVISIONAL until measured coverage is adequate in a stated DGP envelope. If it undercovers or false-passes too often near \(B=0.1\), the policy must remain NOT_EVALUABLE / require more independent exposure; do not relax \(B\), tune on validation, or choose a weaker bound. If the simple support floor is inadequate, increase independent-week requirements only when the simulation supports the proposed floor. No finite distribution-free guarantee is claimed under arbitrary cross-cell, serial or cohort dependence.

## 7. References and transfer limits

1. MacKinnon, J. G. and Webb, M. D. (2016), “Wild Bootstrap Inference for Wildly Different Cluster Sizes,” *Journal of Applied Econometrics*, 32(2), 233–254. https://doi.org/10.1002/jae.2508. Regression cluster inference; not a false-event rate interval.
2. MacKinnon, J. G., Nielsen, M. Ø. and Webb, M. D. (2023), “Fast and Reliable Jackknife and Bootstrap Methods for Cluster-Robust Inference.” https://arxiv.org/abs/2301.04527. Regression CRVE/bootstrap simulations; no automatic transfer to a Poisson-style event budget.
3. Gafarov, B. and Ura, T. (2026), “Refined Cluster Robust Inference.” https://arxiv.org/abs/2603.24786. Higher-order regression cluster inference; motivates few-cluster caution, not a ready-made rate bound.
4. Wicklin, R. (2021), “The moving block bootstrap for time series,” The DO Loop. https://blogs.sas.com/content/iml/2021/01/13/moving-block-bootstrap-sas.html. Explains limitations of few blocks and the overlapping-block sensitivity.
