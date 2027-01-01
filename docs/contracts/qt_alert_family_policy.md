# Q_t alert-family policy contract

**Policy:** \`q_t_alert_family_policy_v1\`  
**Version:** 1  
**Status:** research-only; no production alert or order integration  
**Owner:** Worker 2  
**Scope:** the frozen 28-cell early-warning family across the eight Q_t horizons

## 1. Purpose and non-goals

The existing per-cell early-warning protocol remains authoritative for independent (H, tau_id) diagnostics and calibration. This contract adds a separate event-level operating layer: all enabled cells compete to produce at most one operational first warning for one physical \`q_episode_id\`.

The family false-alert budget is **B = 0.1 unique false physical Q episodes per complete eligible-cohort UTC day**. It is not B per cell. Cell-level rates remain secondary diagnostics and are never summed to create the family count.

This version is a pure evaluator over caller-attested, already-calibrated \`EarlyWarningScoreRow\` values. It does not fit or recalibrate probabilities, fetch market data, write a live or paper alert, alter model/label/feature schemas, choose a deployed market threshold, or call production inference/decision code.

## 2. Frozen family definition

The family is derived from \`DEFAULT_SURGE_HORIZONS\` and \`default_surge_early_windows()\`:

| Horizon | Enabled tau variants | Cells |
|---|---|---:|
| 15m | primary_min_h3_15m | 1 |
| 30m | primary_min_h3_15m, fixed_5m, fixed_15m | 3 |
| 1h | primary_min_h3_15m, horizon_third, fixed_5m, fixed_30m | 4 |
| 4h | primary_min_h3_15m, horizon_third, fixed_5m, fixed_30m | 4 |
| 8h | primary_min_h3_15m, horizon_third, fixed_5m, fixed_30m | 4 |
| 12h | primary_min_h3_15m, horizon_third, fixed_5m, fixed_30m | 4 |
| 18h | primary_min_h3_15m, horizon_third, fixed_5m, fixed_30m | 4 |
| 24h | primary_min_h3_15m, horizon_third, fixed_5m, fixed_30m | 4 |
| **Total** | | **28** |

The exact durations are derived from the existing default-window function; the table identifies the enabled tau IDs, not a replacement duration definition. The code checks that 28 distinct keys exist and freezes their order in \`DEFAULT_CELL_PRIORITY\`. Changing this set or its order requires a policy-version bump and a new pre-outcome research note.

The single-channel comparator is fixed before outcome inspection as \`("15m", "primary_min_h3_15m")\`. It is not selected by results. Its membership and first-priority position are checked at runtime.

## 3. Inputs and provenance

Each row is an existing \`EarlyWarningScoreRow\`. Its key is \`(horizon, tau_id, row_id)\`; the physical exposure and de-duplication key is \`q_episode_id\`. A row must use an exact enabled cell and that cell's configured tau duration. The row's partition must be the expected one.

Every row must match one caller-attested partition-manifest ID and calibration-attestation ID. The scan-ledger manifest ID is also required and retained in the frozen selection. These identifiers are caller attestations: this pure helper does not open or independently verify a scan ledger, the source market data, or the calibration artifact.

Only \`probabilities.early_probability\` is the family score. A crossing is inclusive (\`score >= threshold\`) and uses actual \`forecast_available_at\`, not feature cutoff, generation time or inference completion time. A candidate is inside the row's own early-window deadline only when actual forecast availability is no later than \`outcome_start_at + tau\`. A definitely-early warning additionally requires availability strictly before the conservative target-touch lower bound.

Entry-quality evidence is reused without relaxation. An entry can contribute EQ/actionability only when the existing typed evidence matches the exact episode, cell and source row, fill/fees are complete, rounded and filled quantities match, the all-in BUY unit value is within the persisted cap, and the fill is available strictly before the target lower bound. Actionable means EQ < 1/3.

## 4. Partition isolation and row identity

The selector requires non-empty \`calibration_fit\` and \`validation_audit\` populations. Temporal-test and unseen-instrument-test rows may be supplied for leakage checks. Row keys cannot be reused across partitions. UTC row dates and complete-day manifests must be disjoint across partitions; validation days follow calibration-fit days, and temporal-test days follow validation-audit days.

Any physical \`q_episode_id\` appearing in more than one partition is purged from calibration-fit before candidate scoring. Validation and test scores/outcomes do not contribute to candidate metrics or policy choice. They are used only for identity/leakage validation and, for validation, to freeze the one-shot audit fingerprint. The temporal and unseen-instrument test partitions remain sealed and are never audited to choose a threshold, mode, priority or enabled set.

An exact duplicate row with the same (H, tau_id, row_id) and identical contents is collapsed and counted. A conflicting duplicate under that key is rejected. After that collapse, every remaining row_id must be globally unique across cells and partitions; reuse in another cell or another partition is rejected. A Q episode intentionally repeats across cells and is grouped once by \`q_episode_id\`.

## 5. One operational alert per physical episode

For each Q episode and each cell with rows:

1. Find that cell's first threshold crossing from actual availability timestamps. The per-cell candidate order is availability ascending, early probability descending, feature cutoff ascending, then row ID ascending.
2. In canonical mode, only the predeclared canonical cell can produce the operational alert. In union mode, every one of the 28 enabled cells can compete.
3. Select one family winner by the deterministic tuple: actual \`forecast_available_at\` ascending; \`early_probability\` descending; frozen cell-priority index ascending; \`feature_as_of\` ascending; \`row_id\` lexicographically ascending.

The winner's event report carries the winning cell, row ID, actual forecast availability, winning early probability, selected family threshold, target-touch lower and upper bounds, and conservative lead. A later crossing cannot create a second operational alert for that Q episode. The number of other cell first-alerts is reported as duplicates suppressed; this is diagnostic only and does not erase distinct Q episodes.

No part of the tie-break reads eventual target time, target peak, EQ, execution outcome, validation/test score or any future value. The score/priority tie-break is applied only after actual availability time.

## 6. Episode outcome, timing and missingness semantics

The evaluator joins all present enabled-cell rows on \`q_episode_id\` and anchors the physical episode to its earliest feature UTC day.

- **Definitely early:** at least one present cell has a definite early-target interval wholly within that cell's tau deadline. The physical episode enters the family early-event denominator once, not once per cell.
- **Tau-boundary censored:** no cell establishes a definite early target, but at least one cell has the explicit interval-straddles-tau-boundary exclusion. The episode is not counted as definitely early or false. If a definite early target exists in another cell, the physical episode remains early; the boundary-only cell does not cancel it.
- **Missing enabled-cell row:** a missing active cell for that episode is recorded in \`missing_enabled_cell_count\`. If no other cell establishes a definite early event, the episode is unresolved/censored and cannot be counted false. Missing cells are policy-specific: canonical mode requires the canonical cell only; union mode requires all 28. A whole enabled cell with no available forecast anywhere in calibration-fit makes that mode NOT_EVALUABLE.
- **Missing forecast on an existing row:** it is not a crossing and cannot win. It is counted in missing-forecast coverage. It does not, by itself, make a present cell unavailable.
- **Late target / stop first / no event:** when a winner exists, no cell establishes a definite early event, and there is no tau-boundary or missing-active-cell ambiguity, the Q episode is one false physical alert. Its diagnostic class is \`late_target_only\`, \`stop_first\` or \`no_event\` using the fixed class precedence in the helper.
- **Overlapping windows:** wall-clock overlap is not a de-duplication key. Different \`q_episode_id\` values remain distinct exposures and can each contribute an alert, even at the same timestamp. The same Q ID across horizons/tau is one exposure.
- **Incomplete day:** if the physical episode's earliest feature UTC date is not in the caller-attested complete-day manifest, the entire episode is excluded. Rows on dates outside the complete-day manifest do not supply alerts or cell metrics. The family denominator is the exact supplied complete eligible-cohort day set, including complete days with zero false alerts.

For a definite early episode, early-warning credit requires the single operational winner to come from a cell that itself has a definite early target and for its actual availability to be strictly before both that cell's target lower bound and the family episode's conservative target lower bound. A different cell's later warning cannot rescue an earlier non-early operational alert. Conservative lead is family target lower bound minus winner availability. Ambiguous interval-censored timing is never an early success or false alert.

## 7. Calibration-fit policy comparison and selection

The selector evaluates two predeclared modes over the same candidate early-probability grid:

- \`canonical\`: only the frozen canonical cell participates.
- \`union\`: all 28 enabled cells compete for the one family alert.

For each mode and threshold, the family metric is computed over distinct Q episodes and the exact calibration-fit complete-day set. The family false count is the number of unique false Q episodes after operational de-duplication. The point rate is:

\[
\text{family false episodes/day}
=
\frac{\text{unique false physical Q episodes}}
{\text{complete eligible-cohort UTC days}}.
\]

The default candidate grid is the existing 0.01–1.00 Decimal hundredth grid with legacy 0.70 excluded (99 candidates). One threshold is selected for each policy mode from calibration-fit only. A threshold is feasible only when the mode is evaluable and its family one-sided upper-rate diagnostic is no greater than 0.1/day. No budget relaxation occurs: a mode with evaluable candidates but no feasible candidate is \`NO_FEASIBLE_THRESHOLD\`; a mode with insufficient support or unavailable required cells is \`NOT_EVALUABLE\`.

Among feasible thresholds, selection is lexicographic: distinct definitely-early Q-episode recall; actionable-entry recall; lower complete EQ; longer conservative lead; higher complete after-cost return; lower point false rate; then higher threshold. Incomplete EQ, lead or after-cost evidence is not used to win a tie. The canonical-vs-union comparison uses the same ordered metrics; exact metric ties retain canonical first. The selected mode and its single common family threshold are frozen in the result. This helper never chooses a separate threshold per cell.

The existing independent per-cell threshold selections/audits are not overwritten by this helper. Its \`per_cell\` table reports cell-level counts/rates at the family candidate threshold for diagnosis only; it is not a replacement for the independently selected per-cell EWT result.

## 8. Uncertainty and NOT_EVALUABLE

Family support floors are applied without pooling cells: at least 70 complete eligible UTC days, at least 10 complete Monday–Sunday week clusters, at least 20 distinct early-event episodes represented in complete weeks, and at least 5 early-event weeks. A required enabled cell with no available calibration-fit forecast also makes its mode NOT_EVALUABLE. Missing support returns no upper bound and \`meets_false_alert_budget=None\`.

The family uncertainty diagnostic reuses the existing EWT method: a deterministic 2,000-replicate bootstrap of full-week clusters for the one-sided 95th-percentile false-rate estimate, plus a Poisson/Garwood-style upper-rate approximation whose effective exposure is reduced by weekly Fano overdispersion. The reported upper is the maximum of the bootstrap estimate, the adjusted Poisson-style estimate and the all-complete-day point rate. This is explicitly marked \`PROVISIONAL\`.

**It is not a distribution-free confidence guarantee under arbitrary cross-cell, serial or episode dependence.** The Fano adjustment is a diagnostic, not proof that all residual dependence is captured. Passing the provisional diagnostic is not a claim that the family budget has been formally statistically verified. Do not describe a candidate as statistically guaranteed or deploy it from this output. A stronger guarantee would require a separately specified and assumption-checked sequential/dependence model; this helper does not implement an e-process/e-detector.

## 9. One-shot validation audit and reporting

A successful calibration-fit selection freezes the exact validation row-key set, full-row fingerprint, duplicate-row count, validation complete-day set, partition manifest and calibration attestation. \`audit_q_t_alert_family_policy\` rejects a changed row population, changed values, changed duplicate multiplicity or changed complete-day manifest. It applies the already-selected mode and threshold once; it cannot retune.

Report, at minimum:

- family mode, threshold, status and provisional uncertainty status/bound, plus validation IDs excluded for cross-partition overlap;
- unique false physical episodes, point false episodes/day, complete-day denominator, false class counts;
- definite-early physical episodes, detected/missed counts, recall and week-bootstrap interval;
- total physical Q episodes, one operational first alert count, duplicate cell alerts suppressed and cross-cell disagreement episodes;
- winning cell counts and per-episode winning cell, row, actual availability, early probability, threshold, target interval, conservative lead and timing certainty;
- tau-boundary-censored episodes, missing active-cell episodes, missing forecast observations and per-cell row/forecast/alert/false counts and rates;
- actionable entries/recall, complete EQ, cost-complete detections and after-cost return only when evidence is complete.

## 10. Versioning and scope fence

Any change to enabled cells, priority, canonical cell, scoring field, tie-break, false-event/censoring rule, denominator, support floor, uncertainty method, objective order or audit fingerprint changes this contract and requires a policy-version bump plus new synthetic fixtures.

This is W2 research/evaluator/tests/docs only. No production inference or decision integration, model fitting, calibration fitting, threshold deployment, feature/label/schema promotion, owner data/runtime/store/credentials, public market-data capture/archive/backfill/replay, OOS/economic evaluation, testnet or live activity. With #347 admitting zero historical exact ordinary-crypto Q_t rows, all empirical family performance remains NOT_EVALUABLE.


## 11. Three-way calibration entry point

The selector retains its legacy default fit partition, calibration_fit, for backwards compatibility. New four-state temperature-calibrated callers must use the separate contract in [Q_t probability calibration split v1](qt_probability_calibration.md) and call the selector with fit_partition="threshold_fit". The calibration-fit block is then used only to fit the probability temperature; threshold_fit alone selects the family mode/cutoff; validation_audit is frozen for the one-shot audit. The returned selection records fit_partition and exposes complete_threshold_fit_days. Do not pass the same rows as both probability-calibration inputs and threshold inputs.

This additive entry point does not alter the family objective, cell set, priority, event-level denominator, support floors or provisional uncertainty method. The EWT-1 legacy selector remains available but does not satisfy the new three-way calibration separation by itself.
