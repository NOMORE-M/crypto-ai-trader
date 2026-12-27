# W2 research note — finite-sample stress test for the Q_t family false-alert upper

**Date:** 27 December 2026  
**Issue:** #495 (P1)  
**Implementation:** \`src/crypto_trader/false_alert_bound_stress.py\`  
**Status:** full synthetic grid and draw sensitivity executed on the owner VM; undercoverage demonstrated in plausible clustered DGPs; EWT-1 remains PROVISIONAL and issue #495 remains open  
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

The CLI defaults to seed 49520261227, 250 outer replications and 2,000 bootstrap resamples. The ordinary VMware test suite also emits a compact, deterministic eight-scenario screening report (250 outer replications and 1,000 resamples per scenario) on a line prefixed `PASS: W2-495-MC-REPORT`; this is a screening slice, not the full grid. The helper \`required_scenario_grid()\` produces the broader design grid; \`required_cell_overlap_scenarios()\` and \`required_symbol_cluster_scenarios()\` expose the specific family-union and concentration sensitivities. \`run_bootstrap_draw_sensitivity()\` reruns the same outer seeds at 2,000 and 10,000 bootstrap draws. More bootstrap draws only reduce Monte Carlo error in the estimated bootstrap quantile; they do not create more independent weeks.

## 6. Results status and decision boundary

### 6.1 Owner-VM screening result (28 December 2026, Sydney time)

The exact tested W2 head was `5d1e0edbb300c88d6067a5824933e047e9bdfe07`, based on main `ed2d8a6f24de59d37f209592296f1c359167b9ca`. The owner ran targeted Ruff on the two W2 files (pass), mypy on `false_alert_bound_stress.py` (no issues), and the full W2 stress test module (**35 passed in 17.14s**). The emitted screening report used 250 outer replications per scenario, 1,000 bootstrap draws, base seed 49520261227 and scenario seeds offset by 10,000. This is a selected eight-scenario screen, not the complete required grid.

Coverage and false-decision percentages below are conditional on support-evaluable replications. Monte Carlo uncertainty is shown as two-sided 95% Wilson intervals. `N/E` is the replication fraction rejected by the existing support gates. False pass is reported only for true rates above B; false reject is reported only for rates at or below B.

| Synthetic scenario | N/E | Current EWT-1 coverage (95% MC interval) | Decision error (95% MC interval) | Mean / median width |
|---|---:|---:|---:|---:|
| Poisson, 10 weeks, 0.08/day | 21.6% | 98.0% (94.9–99.2%) | False reject 92.3% (87.8–95.3%) | 0.104 / 0.088 |
| Poisson, 10 weeks, 0.12/day | 29.2% | 96.6% (92.8–98.4%) | False pass 2.3% (0.9–5.7%) | 0.129 / 0.103 |
| Poisson, 20 weeks, 0.10/day | 0% | 97.6% (94.9–98.9%) | False reject 97.6% (94.9–98.9%) | 0.077 / 0.062 |
| Gamma-Poisson, Fano 2, 20 weeks, 0.12/day | 0% | 95.2% (91.8–97.2%) | False pass 1.6% (0.6–4.0%) | 0.238 / 0.184 |
| Negative binomial, Fano 4, 20 weeks, 0.12/day | 0% | 96.0% (92.8–97.8%) | False pass 3.6% (1.9–6.7%) | 0.583 / 0.391 |
| Burst/Markov, 20 weeks, 0.08/day | 0% | **85.2% (80.3–89.1%)** | False reject 77.2% (71.6–82.0%) | 0.462 / 0.328 |
| Symbol/cohort cluster, 20 weeks, 0.12/day | 0% | **83.2% (78.1–87.3%)** | **False pass 12.8% (9.2–17.5%)** | 0.839 / 0.589 |
| Poisson, extreme one-week concentration, 20 weeks, 0.12/day | 0% | 100.0% (98.5–100.0%) | False pass 0.0% (0.0–1.5%) | 3.019 / 2.975 |

The eight-scenario output also reports mean/median observed weekly Fano: 1.15/1.00 for 10-week Poisson at 0.08; 1.15/1.00 for 10-week Poisson at 0.12; 1.14/1.00 for 20-week Poisson at 0.10; 1.88/1.66 for Gamma-Poisson Fano 2; 3.43/2.96 for negative-binomial Fano 4; 3.40/3.27 for Markov bursts; 4.32/3.99 for symbol clustering; and 16.68/17.00 for extreme weekly concentration.

**Interpretation and limits:**

- In this screen, current EWT-1 had coverage near or above nominal under the selected homogeneous Poisson, Gamma-Poisson and negative-binomial cases. These are scenario-specific results, not a general guarantee.
- The selected burst/Markov and symbol/cohort cases materially undercovered: the upper endpoints of their Monte Carlo coverage intervals are below 95%. The symbol/cohort case also produced a 12.8% false-pass point estimate for a true rate above budget; its Monte Carlo interval is wide and overlaps 10%, so the exact excess over a 10% target is not settled by 250 replications.
- Exact homogeneous-Poisson Garwood sensitivity was more fragile under misspecification: coverage was 92.4% for the Gamma-Poisson case, 82.4% for negative-binomial Fano 4, 68.0% for Markov bursts and 73.6% for symbol clustering. It must not be used as a dependence-robust substitute.
- The two-week moving-block sensitivity did not materially change the reported screen relative to current EWT-1. It did not repair the Markov or symbol-cluster undercoverage.
- At the exact boundary \(\lambda=B=0.10\), the defined false-reject event \(U_{95}>B\) is 97.6%; that is expected to be conservative at the boundary and is not, by itself, a coverage failure. The 0.08/day Markov case is more concerning because it undercovers while still rejecting 77.2% of evaluable replications.
- The 10-week cases had 21.6% and 29.2% NOT_EVALUABLE replications, respectively, despite meeting the 70-day/10-week exposure floors. The tested 20-week cases happened to have 0% N/E under the independent early-support fixture, but the Markov and symbol-cluster procedures still undercovered. Thus 20 weeks cannot yet be recommended as a sufficient floor.

This evidence is a warning that the current method cannot yet be treated as a nominal 95% upper bound across the issue's plausible dependence envelope. Do not choose a weaker procedure or relax B. Keep the family budget PROVISIONAL and return NOT_EVALUABLE / require more independent exposure where support or the dependence envelope is not validated. The earlier screen was a diagnostic subset only. The full 220-scenario grid, four overlap modes, symbol-count/shared-shock variants and six paired 2,000-vs-10,000-draw sensitivities have since been executed on the final code/test head; results are recorded below.

### 6.2 Full-grid result — owner VM, final code/test head

The owner ran the final branch head `6077daac218324c02b41f00948ab3b9e64c7841d` (base `ed2d8a6f24de59d37f209592296f1c359167b9ca`). Targeted Ruff passed on both W2 files, module mypy reported no issues, and the stress-test module completed **36 passed in 18.54s**. The CLI completed with `PASS: W2-495-FULL-GRID`, `W2_495_FINAL_STATUS=0`, 220 scenarios, 250 replications per scenario, 2,000 bootstrap draws, and six draw-sensitivity pairs. The emitted JSON was 822,245 bytes with SHA-256 `0207614e3a69dcba441f6485018db4f13a99144cba96ebf35a30eebcde96ccb7`. Seed: 49520261227; scenario seeds are deterministically offset by 10,000.

Across the 220 scenarios there were 55,000 outer replications: **52,885 support-evaluable** and **2,115 NOT_EVALUABLE**. The descriptive pooled EWT-1 coverage was 95.04% (50,262 / 52,885), but this average conceals substantial scenario-specific undercoverage. Among the 220 scenario-specific two-sided 95% Wilson Monte Carlo intervals, **37 have an upper endpoint below 95%**, 68 have a lower endpoint at or above 95%, and 115 overlap 95%. The observed scenario coverage range is 50.4%–100.0%. Undercoverage intervals comprise 13 Gamma-Poisson, five negative-binomial, six burst/Markov and 13 symbol-cluster scenarios; none of the 46 homogeneous/allocated Poisson scenarios has an upper endpoint below 95%.

The following matrix summarizes every DGP/week grouping. Each cell is **replication-weighted coverage / minimum scenario coverage / number of scenarios with 95% MC interval upper endpoint below 95% / NOT_EVALUABLE replication count**. Coverage is conditional on passing that replication's support gate. The pooled cells are descriptive over heterogeneous rates, Fano settings and multipliers, not a single operating-characteristic estimate.

| DGP | 10 weeks (70d) | 15 weeks (105d) | 20 weeks (140d) | 30 weeks (210d) | 50 weeks (350d) | 100 weeks (700d) |
|---|---|---|---|---|---|---|
| Poisson | 97.4% / 95.4% / 0 / 424 | 98.3% / 97.6% / 0 / 16 | 97.6% / 96.4% / 0 / 0 | 97.6% / 95.2% / 0 / 0 | 96.5% / 93.2% / 0 / 0 | 97.9% / 95.6% / 0 / 0 |
| Gamma-Poisson | 92.4% / 77.9% / 7 / 924 | 93.6% / 86.0% / 5 / 36 | 95.7% / 92.8% / 0 / 2 | 96.4% / 92.0% / 1 / 0 | 97.2% / 94.8% / 0 / 0 | 98.6% / 96.8% / 0 / 0 |
| Negative binomial | 93.2% / 86.4% / 3 / 460 | 93.9% / 89.1% / 2 / 24 | 96.4% / 93.6% / 0 / 1 | 97.2% / 93.2% / 0 / 0 | 98.2% / 95.2% / 0 / 0 | 98.5% / 94.4% / 0 / 0 |
| Burst/Markov | 69.1% / 69.1% / 2 / 102 | 75.8% / 71.4% / 2 / 5 | 86.6% / 86.4% / 2 / 0 | 93.4% / 92.4% / 0 / 0 | 98.0% / 97.6% / 0 / 0 | 99.4% / 99.2% / 0 / 0 |
| Symbol/cohort cluster | 82.4% / 80.9% / 2 / 113 | 82.7% / 80.4% / 2 / 8 | 83.0% / 50.4% / 6 / 0 | 84.6% / 82.4% / 2 / 0 | 92.8% / 87.2% / 1 / 0 | 99.4% / 99.2% / 0 / 0 |

For context, the grid contains seven Poisson scenarios in most week groups and 11 at 20 weeks; 16 Gamma-Poisson scenarios, eight negative-binomial scenarios and two burst/Markov scenarios per week count; symbol-cluster groups have two scenarios except the eight 20-week concentration variants. This matrix therefore summarizes the declared 220-case design rather than a complete Cartesian product of every factor.

**False decisions and severe boundary cases:**

- Across the above-budget design rows, pooled false-pass was 727 / 25,556 evaluable replications (**2.84%**). Ten scenario point estimates exceeded 10%; in four scenarios the lower endpoint of the 95% Wilson interval also exceeded 10%.
- The worst case was symbol/cohort clustering at 0.12/day, 20 weeks, 100 symbols and a 0.75 daily shared-shock fraction: coverage **50.4% (44.2–56.5%)**, false pass **48.8% (42.7–55.0%)**, and 0 / 250 NOT_EVALUABLE. Its mean sample weekly Fano was 10.51.
- Burst/Markov at 0.12/day had false pass **30.9% (24.8–37.8%)** at 10 weeks (59 / 250 NOT_EVALUABLE) and **22.2% (17.5–27.8%)** at 15 weeks (2 / 250 NOT_EVALUABLE). For symbol clustering at 0.12/day, 28 symbols and 0.75 shared shock, false pass was **14.0% (10.2–18.8%)** at 20 weeks.
- Across at/under-budget design rows, pooled false-reject was 23,412 / 27,329 (**85.67%**). This is strongly affected by the exact-boundary λ=0.10 rows and the deliberately conservative upper-bound rule; it is a descriptive grid mixture, not a rate for a deployed population.
- The 220 reports separately account for 339 zero-event, 479 one-event, 775 two-event and 53,407 multiple-event replications. The scenario mean of mean-bound-width ranged from 0.0195 to 8.626 episodes/day (median 0.1586); scenario median-width medians ranged from 0.0174 to 8.326 (median 0.1100). Widths must be read with each row's support and DGP.
- The support gate rejected 2,023 / 8,750 replications at 10 weeks (23.12%), 89 / 8,750 at 15 weeks (1.02%), three / 11,250 at 20 weeks (0.027%), and none at 30/50/100 weeks. This is the synthetic early-support fixture, sampled independently of the false-alert DGP. Passing the 70-day/10-week exposure floor does not guarantee the 20-episode/five-event-week support floor.
- The four explicit 28-cell overlap rows reported mean naive cell-sum inflation of 27.83× for perfect positive overlap (median 28×), 13.97× for independent membership, and 1.00× for negative-association and disjoint allocation. The family denominator remains the unique physical `q_episode_id` union; the factors show why summing cell marginals is invalid.

### 6.3 Resampling and comparison sensitivities

The two-week circular moving-block sensitivity did not repair the undercoverage. Across 220 scenarios it changed no false-pass or false-reject point estimates; maximum absolute coverage change was 0.4 percentage points, and maximum mean-bound-width change was 0.000047 episodes/day.

For each of the six paired sensitivity cases (homogeneous Poisson, Gamma-Poisson, negative binomial, burst/Markov, symbol cluster and extreme-week allocation), the 2,000- and 10,000-draw EWT-1 outputs were identical for coverage, false-pass/false-reject, and mean/median width at the reported precision. More resamples did not add independent weeks or correct the adverse dependence cases. These six pairs are a sensitivity result, not a proof that all bootstrap quantiles are invariant.

The exact Garwood sensitivity's assumptions were marked as matching in 34 homogeneous-Poisson rows. Weighted coverage there was 96.3% (one row's MC interval upper endpoint was below 95%). For the 186 deliberately misspecified rows, weighted coverage was 87.9% and 101 rows had a 95% MC interval upper endpoint below 95%. It is not a dependence-robust substitute. The direct negative-binomial weekly-count interval remains NOT_IMPLEMENTED because no predeclared dispersion procedure with demonstrated small-sample coverage is available. Arbitrary-dependence remains NOT_EVALUABLE for all 220 scenarios.

### 6.4 Decision boundary

The full grid rejects the inference that the present 10-week support floor makes EWT-1 a nominal 95% family upper under plausible dependence. Twenty weeks still materially undercovers Markov and symbol-cluster cases; 30–50 weeks improve some burst and overdispersed settings but leave symbol-cluster failures, including a high-shock 50-week case. The 100-week cases in this finite grid did not show a scenario whose coverage interval upper endpoint was below 95%, but this does not establish a universal minimum because the tested DGP envelope is finite and arbitrary dependence remains unidentifiable.

**Decision:** keep the current EWT-1/Fano upper PROVISIONAL; keep arbitrary-dependence and unsupported cohorts NOT_EVALUABLE; do not relax B=0.1/day, select a weaker interval, or infer a deployment minimum from this synthetic grid. No direct negative-binomial replacement is justified. More independent exposure helps some declared DGPs but is not a distribution-free guarantee. The full-grid report is reproducible from the command below and the seed/scenario design recorded above.

`python -m crypto_trader.false_alert_bound_stress --full-grid --replications 250 --bootstrap-draws 2000 --draw-sensitivity`

No market data, owner cohort data, market-rate fitting, calibration, threshold selection, validation-set selection, production inference/decision integration, testnet or live activity was used.

## 7. References and transfer limits

1. MacKinnon, J. G. and Webb, M. D. (2016), “Wild Bootstrap Inference for Wildly Different Cluster Sizes,” *Journal of Applied Econometrics*, 32(2), 233–254. https://doi.org/10.1002/jae.2508. Regression cluster inference; not a false-event rate interval.
2. MacKinnon, J. G., Nielsen, M. Ø. and Webb, M. D. (2023), “Fast and Reliable Jackknife and Bootstrap Methods for Cluster-Robust Inference.” https://arxiv.org/abs/2301.04527. Regression CRVE/bootstrap simulations; no automatic transfer to a Poisson-style event budget.
3. Gafarov, B. and Ura, T. (2026), “Refined Cluster Robust Inference.” https://arxiv.org/abs/2603.24786. Higher-order regression cluster inference; motivates few-cluster caution, not a ready-made rate bound.
4. Wicklin, R. (2021), “The moving block bootstrap for time series,” The DO Loop. https://blogs.sas.com/content/iml/2021/01/13/moving-block-bootstrap-sas.html. Explains limitations of few blocks and the overlapping-block sensitivity.
