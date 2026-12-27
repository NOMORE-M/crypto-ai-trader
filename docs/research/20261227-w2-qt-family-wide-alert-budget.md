# W2 research note — Q_t family-wide false-alert budget

**Date:** 27 December 2026  
**Issue:** [#482](https://github.com/NOMORE-M/crypto-ai-trader/issues/482)  
**Policy:** \`q_t_alert_family_policy_v1\`  
**Implementation:** \`src/crypto_trader/q_t_alert_family.py\`  
**Tests:** \`tests/test_q_t_alert_family.py\`  
**Status:** synthetic design/evaluator only; no market-data results

## Executive finding

A per-cell false-alert budget does not control the alert stream users see when many (H, tau_id) channels can independently warn. The default Q_t early-window construction yields 28 distinct cells across the eight configured horizons. A family-level rate must count distinct false physical \`q_episode_id\` values after the operational one-alert-per-episode rule. Counting or summing cell crossings would overstate duplicates; deduplicating only after different cells have alerted on different false Q episodes would still fail to control the union.

This note freezes two predeclared alternatives: one canonical cell chosen before outcome inspection, and a union policy with one common threshold across all 28 cells. The threshold and mode are selected only on calibration_fit. The result is then audited once on validation_audit. Temporal and unseen-instrument test partitions are never used for selection.

No empirical result is available. Issue #347 currently admits zero historical exact ordinary-crypto Q_t rows. Every historical family rate, recall, lead, EQ and actionability result therefore remains NOT_EVALUABLE.

## Frozen family and operating policy

The 8 horizons are 15m, 30m, 1h, 4h, 8h, 12h, 18h and 24h. The default tau IDs yield 1, 3, then 4 cells for each of the remaining six horizons: 28 in total. The canonical comparator is fixed to \`("15m", "primary_min_h3_15m")\`; the union includes all 28 exact cells in the frozen default ordering.

The primary family budget is B=0.1 unique false physical Q episodes per complete eligible-cohort UTC day. For mode \(m\) and threshold \(c\):

\[
\widehat{\lambda}_{m,c}
=
\frac{\#\{\text{distinct false }q\_episode\_id
\text{ with one operational family alert}\}}
{\#\{\text{complete eligible-cohort UTC days}\}}.
\]

The family policy emits one winner per \`q_episode_id\`. It does not emit one alert per cell. The winning row is chosen by actual forecast availability ascending, early probability descending, frozen cell priority ascending, feature cutoff ascending and row ID ascending. The first three dimensions are the primary online ordering; later dimensions are deterministic final ties. No eventual target, peak, EQ, fill or test outcome influences the winner.

The union threshold is a single family-wide threshold, not a vector of 28 cutoffs. Existing independently selected per-cell EWT cutoffs, labels, calibration and diagnostics remain unchanged. The helper's per-cell table is a secondary diagnostic at the common family threshold and is not a replacement for the independently selected per-cell audit.

## Selection objective and leakage controls

For each mode, candidate thresholds come from the existing early-probability Decimal grid (0.01–1.00, excluding legacy full-horizon 0.70): 99 default candidates. Thus the default invocation evaluates up to 198 (mode, threshold) candidates. The grid is frozen and the selection procedure records both mode results. No extra parameter sweep or market-informed adjustment is authorised.

A threshold is considered feasible only when the mode is evaluable and its provisional one-sided family upper-rate diagnostic is <=0.1/day. Among feasible candidates, the lexicographic order is: family budget feasibility first; maximize distinct physical definitely-early event recall; improve actionable-entry recall; lower complete EQ; longer conservative lead; higher after-cost return only when all detections are cost-complete; lower point false rate; then higher threshold. Missing EQ/lead/return evidence does not win a tie. A mode with no feasible threshold is \`NO_FEASIBLE_THRESHOLD\`; insufficient support or a globally unavailable required cell is \`NOT_EVALUABLE\`.

Canonical and union are selected independently on the same calibration_fit rows. The best feasible operating point from each is compared using the same ordered metrics; exact metric ties prefer canonical. This makes the simpler one-channel comparator the predeclared fallback, not a result-chosen cell.

Rows are required to carry partition-manifest and calibration-attestation IDs; the scan-ledger manifest ID is a caller attestation supplied at selection and re-supplied exactly for validation audit. UTC row dates and complete-day manifests are kept disjoint, and calibration, validation, temporal-test and unseen-test day manifests are frozen in the selection. A Q episode appearing in multiple partitions is purged from calibration-fit and excluded from validation-audit metric output when it overlaps another partition. The full supplied validation population remains fingerprinted and excluded validation IDs are returned. Validation and test probabilities/outcomes are not scored during selection; validation rows are fingerprinted to freeze the later audit. Test data remains sealed. Exact duplicate same-cell row IDs are collapsed and counted; conflicting duplicates and any row-ID reuse across cells or partitions are rejected. The audit API has no persistent state to prevent a second identical call; operational discipline is to archive the first audit output and never use repeat calls as a tuning loop.

## One-alert and outcome semantics

Same physical Q episodes are grouped by \`q_episode_id\`, not by timestamp or cell. Two different Q IDs remain separate exposures even when their windows overlap or alerts occur simultaneously. A same-Q episode crossing multiple channels yields one winner and reports the remaining first cell crossings as duplicates suppressed.

The physical early-event denominator counts each Q episode once if at least one present cell has a target interval definitely within that cell's tau deadline. A definite early warning is credited only when the operational winner belongs to a cell with a definite early target and its actual availability is strictly before both that cell's and the family's conservative target lower bounds. Lead is computed from the family target lower bound, never the interval midpoint or upper edge.

A tau-boundary-only episode is ambiguous/censored, never early or false. A missing row in a required active cell is reported; if no other cell proves a definite early event, the episode is censored rather than treated as a negative. Missing forecast on a present row is a non-crossing and is included in missing-forecast coverage. If an enabled cell has no available calibration-fit forecast anywhere, the mode is NOT_EVALUABLE. These rules avoid turning unavailable evidence into false certainty.

For a non-early, non-censored episode, a winning alert counts as one false physical Q episode. False class diagnostics retain late-target-only, stop-first and no-event categories. A missing/censored cell never silently becomes a no-event label.

## Uncertainty: useful diagnostic, not a formal guarantee

The implementation preserves existing EWT support floors: 70 complete eligible UTC days, 10 full UTC week clusters, 20 early physical episodes represented in complete weeks, and 5 early-event weeks. It reuses the fixed-seed 2,000-replicate bootstrap over complete-week clusters and the EWT Poisson/Garwood-style upper-rate approximation adjusted by weekly Fano overdispersion. It takes the maximum of bootstrap upper, adjusted Poisson-style upper and point false rate over all complete days. Insufficient support or unavailable active cells returns NOT_EVALUABLE with no upper bound.

The bound is marked PROVISIONAL. The weekly Fano design-effect adjustment cannot establish that all arbitrary cross-cell, serial or overlapping-episode dependence has been captured. The existing Poisson-style approximation is not an exact confidence bound under arbitrary overdispersion; the block bootstrap is also a finite-sample diagnostic, not a universal guarantee. A candidate meeting this provisional upper-rate diagnostic must not be described as formally statistically verified or deployed from this helper.

### Literature and what it changes

1. Jaehyeok Shin, Aaditya Ramdas and Alessandro Rinaldo, “E-detectors: A Nonparametric Framework for Sequential Change Detection,” *The New England Journal of Statistics in Data Science*, 2(2), 229–260 (2024), [DOI: 10.51387/23-NEJSDS51](https://doi.org/10.51387/23-NEJSDS51). The paper develops sequential e-detectors with nonasymptotic average-run-length false-alarm bounds under its stated nonparametric process assumptions. It motivates a family-level sequential perspective, but this implementation does not construct e-processes and does not inherit those bounds. See the [journal article](https://nejsds.nestat.org/journal/NEJSDS/article/59/read).
2. David H. Bailey and Marcos López de Prado, “The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality,” *The Journal of Portfolio Management*, 40(5), 94–107 (2014), [SSRN](https://ssrn.com/abstract=2460551). This is about selection bias in performance statistics and non-normal returns, not a false-alert-rate bound. It supports explicit disclosure of the candidate search, not a claim that the family budget has been controlled.
3. David H. Bailey, Jonathan M. Borwein, Marcos López de Prado and Qiji Jim Zhu, “The Probability of Backtest Overfitting,” *Journal of Computational Finance* (2017), [DOI: 10.21314/JCF.2016.322](https://doi.org/10.21314/JCF.2016.322). The CSCV/PBO work motivates careful separation of selection and evaluation and disclosure of trial count. It does not estimate this Q_t family’s false-alert rate and is not implemented here.

These references justify the discipline around multiple variants and selection isolation; none identifies the best Q_t operating policy or substitutes for a dependence model of this alert family.

## Synthetic acceptance matrix

The test module contains 20 synthetic tests covering:

| Requirement | Fixture / expected invariant |
|---|---|
| Frozen family | Exactly 28 distinct cells; canonical is predeclared and first priority |
| All 28 cells fire | 30 physical Q episodes yield 30 operational first alerts, not 840; 27 duplicate channel crossings per episode are suppressed |
| Different false episodes | Ten false Q IDs on ten different cells remain ten family false episodes |
| Union over budget / cells below B | Ten distinct false episodes in 70 complete days produce family point rate 10/70 > 0.1/day while each affected cell is 1/70 < 0.1/day |
| Same-time tie, score | Higher early score wins when availability ties |
| Same-time tie, priority | Equal score and availability falls back to frozen cell priority |
| Earlier/later availability | Earlier actual forecast availability wins even when a later channel has a higher score |
| Canonical vs union | Union can improve distinct early-episode recall without changing canonical cell definition |
| Missing forecast | Missing probability/availability cannot create a crossing |
| Tau ambiguity | Boundary-only episode is censored and neither early nor false |
| Globally unavailable cell | Union is NOT_EVALUABLE when a required cell never has an available fit forecast; canonical remains independently evaluable |
| Episode spanning dates | Rows on an adjacent incomplete date do not add another episode or cell row to the complete-day metrics |
| Overlapping windows | Different Q IDs at the same time remain distinct physical exposures |
| Duplicate IDs | Exact duplicate same-cell duplicate is collapsed/counted; conflicting duplicates and row-ID reuse across cells or partitions are rejected |
| Split isolation | Changing validation/test scores cannot change calibration-fit selection; overlapping validation/test Q IDs are removed from audit metrics |

| One-shot audit | Changing validation values, duplicate multiplicity or complete-day manifest is rejected |
| One alert per episode | Every Q ID has no more than one winner; later channel crossings only increment duplicate-suppression diagnostics |

These are authored fixtures, not test results. No pytest, Ruff or mypy execution is claimed from the connector session.

## Evidence and limits

- #347 currently admits zero historical exact ordinary-crypto Q_t rows. There is no empirical family false rate, false-alert upper, definite-early recall, lead, EQ, actionability or after-cost result.
- The complete UTC day set and provenance IDs are caller-attested inputs; the helper does not open or independently validate the 288-scan ledger. It also trusts the supplied stable `q_episode_id` and does not recompute its instrument/timeframe/start-time hash because the score-row DTO does not carry the full identity tuple.
- Forecast calibration identity, partition attestation and market-label quality are not independently verified by this helper.
- Per-cell EWT results remain separate. The new per-cell table reports rates under the common family candidate threshold only.
- No real-data tuning, threshold deployment, model fitting/calibration, production integration, owner data access, archive/backfill, public market-data replay, testnet or live activity is in scope.
- #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; TOWNS remains hard-locked.
