# Q_t warning and actionable-entry scorecard — v1

**Status:** research-only metric and synthetic scorecard contract; no market selection or performance result.
**Owner:** Worker 1.
**Issue:** [#487](https://github.com/NOMORE-M/crypto-ai-trader/issues/487), Stage 1 metric contract and Stage 2 ledger-backed provenance integration.
**Implementation:** `scripts/qt_actionability_scorecard.py`.
**Synthetic regressions:** `scripts/test_qt_actionability_scorecard.py`.

## 1. Purpose and boundary

A successful early warning and a successful executable entry are different outcomes. The scorecard reports both against the same definite early-target physical Q-episode denominator. An unfilled, late, over-cap or poor-EQ BUY does not become a false prediction alert; missing execution evidence remains UNKNOWN.

This scorecard is a pure reporting/selection utility over already-resolved evidence. It does not build labels, inspect candles, produce forecasts, train or calibrate a model, collect quotes, simulate fills, access an owner store, or integrate into production inference/decision/execution.

Stage 1 delivered the research-only metric contract and synthetic arithmetic regressions. Stage 2 integrates its provenance gate with the now-merged #484 immutable trial ledger. Both stages remain synthetic/interface-only: no outcome-bearing market rows, empirical candidate rankings, threshold comparisons, validation inspection or model/feature decisions are authorised.

## 2. Authoritative input contracts

The scorecard consumes:

1. The outcome-only onset/observability result from [W2 #489](../research/20261227-w2-qt-onset-observability-20261227.md), produced by `summarize_qt_onset_observability()`. It does not make a second target-onset classifier or alter #473's interval-censored labels.
2. One exact-horizon / exact-tau family result from [W2 #482](qt_alert_family_policy.md), using its unique physical `q_episode_id` alert union and the matching complete eligible-cohort UTC-day denominator.
3. Complete after-cost replay outcomes, each bound to one physical `q_episode_id`, one replay ID and an explicit complete entry/exit/fee-rounding cost-evidence identity.
4. The exact `QTOnsetEpisode` sequence and `complete_eligible_utc_days` used to produce the onset report. The builder reconciles input counts, exact H/tau, eligible-day membership, per-onset target/early/late/warning/fill counts, and unique physical-episode keys against the aggregate report.
5. A common immutable candidate population fingerprint. All candidates compared together must use the same fingerprint and exact H/tau.

Every `CompleteFillIntentEvidence` record must bind back to its matching complete-fill #489 episode row, not merely to the report's aggregate totals. The builder checks onset interval/type; forecast and warning availability; source row and replay IDs; the first fill-slice timestamp; EQ; all-in entry value and persisted cap; filled/rounded quantities; BUY side; fee-rounding provenance; and fill/fee completion flags. A missing, extra or mismatched sidecar is rejected. The sidecar's additional warning-linked intent lifecycle (creation, expiry and submission) remains separately validated; the builder does not infer or manufacture those timestamps.

The onset/observability input contract preserves the two distinct times: actual `forecast_available_at` and the conservative target-touch lower bound. It never substitutes `generated_at`, feature event-time, quote receipt time or order submission for actual warning availability.

## 3. Primary outcome definitions

For one exact (H, tau) and one candidate:

**Definitely-early warning recall**

`definitely_early_warning_count / definite_early_target_episode_count`.

The numerator is the distinct physical Q episodes with a first validated warning available strictly before the canonical target-touch lower bound. The denominator includes all definite EARLY_TARGET episodes for that exact H/tau. The target lower bound, not its upper bound or midpoint, determines conservative lead.

**Actionable-entry recall**

`actionable_entry_count / definite_early_target_episode_count`.

An episode is actionable only when it has (a) a definitely-early first warning, and (b) a complete filled Spot BUY whose every fill-slice availability timestamp is strictly before the target-touch lower bound, whose fee/rounding and order/replay provenance are complete, whose rounded and filled quantities reconcile, whose all-in entry-unit value does not exceed the persisted maximum-entry-unit-cost cap, and whose EQ is strictly below 1/3. The first fill time is not sufficient when residual slices exist.

Stage 1 also requires a typed `CompleteFillIntentEvidence` record for every complete fill, bound to the same Q episode, exact H/tau, onset type, source row and replay. It carries a stable warning ID, actual forecast and warning availability, `intent_created_at`, the explicit persisted `intent_expires_at`, order submission time, and every fill-slice availability time. The temporal order is forecast ≤ warning < target lower bound; intent creation is at/after warning; submission is at/after creation; every fill slice is at/after submission and strictly before both intent expiry and target lower bound. Intent expiry is consumed as evidence; W1 does not invent a fixed TTL. An expired intent or any residual fill at/after expiry/target is not actionable. Missing/partial intent timestamps or warning linkage remain execution-UNKNOWN and cannot be credited as actionable. This adds a scorecard-sidecar evidence gate; it does not alter #489's outcome classifier or weaken its completion contract.

**Warning-to-entry conversion**

Report the actionable-entry count alongside the definitely-early warning count. Do not replace either recall denominator with the subset of episodes that happened to be filled.

**Entry-quality distribution**

For all complete filled entries, including fills that are not actionable due to late fill, cap violation or EQ at/above 1/3, report nearest-rank EQ p50, p75 and p90 (lower is better). Do not calculate the headline EQ distribution only over successful/actionable entries; that would hide complete fills that failed the gate. The #489 onset helper withholds EQ quantiles when its exact onset/H/tau support floor is not met.

**Conservative lead distribution**

For each credited first warning, `target_touch_lower_bound_at - first_definitely_early_warning_available_at`. The interval lower bound is used for both open-through and intrabar target touches. Report p50, p75 and p90; lead must be positive.

Also report the minimum-lead warning recall curve `R(m)` for `m ∈ {0, 5, 10, 15, 30}` minutes:
`R(m) = count(definite EARLY_TARGET episodes with a credited warning at least m minutes before target lower bound) / count(definite EARLY_TARGET episodes)`.
Its denominator remains all definite early-target physical Q episodes for the exact H/tau, not only warning or filled episodes. Each onset subtype has its own curve; the combined curve is available only when both onset support floors pass.

**Execution evidence coverage**

- Warning-only/unfilled episodes.
- Filled-but-not-actionable episodes.
- Execution-UNKNOWN episodes, including missing/partial warning-linked intent evidence.
- Expired-intent fills and fills with any residual slice at/after the target lower bound.
- Complete filled-entry count and complete-fill coverage among early warnings.
- Complete after-cost outcome count and after-cost coverage among early warnings.
- Median complete after-cost net return where the scorecard has evaluable support.

Incomplete fills, missing fees, missing rounding/cap evidence, mismatched Q/H/tau identity and unknown provenance do not become success or failure; they remain UNKNOWN or fail the upstream #489 evidence contract.

## 4. Mutually exclusive event accounting

For definite EARLY_TARGET episodes, reuse the six #489 dispositions. They must sum exactly to the definite early-target episode denominator:

1. `opportunity_unknown`: no first valid post-base feature-availability timestamp is known.
2. `no_definite_lead_window`: first valid feature availability is at or after target lower bound; strict inequality is required for a possible early warning.
3. `definite_lead_no_early_forecast`: a positive feature lead window exists but no definitely-early warning is credited. #489 also reports whether first forecast availability was missing or at/after target.
4. `execution_unknown`: definitely-early warning exists, but execution/fill/cost evidence is unknown.
5. `early_warning_not_actionable`: definitely-early warning exists but no completed fill exists, or a complete fill fails the strict time, EQ, persisted-cap, explicit-intent-expiry or all-fill-slices-before-target rules. The scorecard keeps unfilled and filled-not-actionable subcounts separately.
6. `actionable_entry`: complete fee/rounding/provenance BUY with valid warning-linked intent evidence meets every rule above.

The scorecard-sidecar gate reclassifies an upstream #489 actionable disposition to `execution_unknown` when required intent evidence is unavailable, or to `early_warning_not_actionable` when the intent is expired or any residual fill is late. The six-way denominator still reconciles exactly; upstream #489 labels are not rewritten.

For each onset type, retain raw target-episode count, definite-early and late-target counts, support status, feature-opportunity counts, forecast-availability counts, warning recall/lead, actionable recall, execution subcounts, complete-fill/EQ metrics and the full disposition breakdown. The combined scorecard must reconcile to the sum of the two onset strata; the per-onset rows must remain visible rather than being replaced by an aggregate-only result.

## 5. Target-onset strata and support

Use the existing outcome-only #489 classification:

- `open_through_target`: target candle open is already at/above the barrier; lower and upper touch bounds are that exact open.
- `intrabar_target_touch`: target candle opens below the barrier but reaches the barrier within the candle; touch interval is candle open through inclusive candle close.
- STOP_FIRST, NO_EVENT, tau-boundary-censored and other ambiguous/incomplete outcomes remain outside both target-onset denominators and retain their existing competing/censored state.

Do not infer an exogenous shock, cause, news event or additional predictor from the onset class. Target-candle OHLC remains retrospective outcome information only.

The #489 support floors apply independently to every onset × exact-H × exact-tau stratum: at least 70 complete eligible UTC days, at least 10 complete Monday–Sunday weeks, at least 20 definite early-target episodes in complete weeks and at least 5 event-bearing weeks. Do not pool onset types or H/tau cells to reach a floor. If either required onset stratum is NOT_EVALUABLE, the combined recall, lead and EQ distribution remains NOT_EVALUABLE; preserve only raw counts and coverage diagnostics. The two onset strata and family false-alert evidence must carry the same complete-day denominator.

## 6. Family false-alert feasibility

Use the operational family union from #482, not the sum of 28 cell marginals:

`unique false physical q_episode_id count / complete eligible-cohort UTC day count`.

The input records unique false Q episodes, the aggregate per-cell false alert count, duplicate cell alerts suppressed, complete eligible UTC days, the one-sided upper-95 value, uncertainty status and method identity. The aggregate cell count must reconcile as `unique family episodes + duplicate cell alerts suppressed`.

The family budget remains B = 0.1 unique false physical episodes per complete eligible-cohort UTC day. No onset-specific or per-cell replacement budget is introduced. Family feasibility is PASS only when uncertainty status is VALIDATED and the one-sided upper-95 bound is no greater than B; it is FAIL when a VALIDATED bound exceeds B; otherwise it is NOT_EVALUABLE.

W2 #495's synthetic stress audit found material under-coverage in clustered/Markov settings, so the current EWT/Fano upper remains PROVISIONAL, not a guaranteed 95% bound under arbitrary dependence. A numeric PROVISIONAL upper must therefore return NOT_EVALUABLE for selection. Do not promote it to VALIDATED, relax B, recommend a support floor or infer empirical family performance from those simulations. Arbitrary dependence remains NOT_EVALUABLE.

## 7. Quality frontier and dominance

A frontier is tied to one candidate, one exact H/tau and one immutable population fingerprint. Paired comparisons require exactly the same physical Q-episode population, same target labels and same coverage basis.

Candidate A dominates B only when both have evaluable support and comparable metrics, A is no worse on:
- family false-alert feasibility;
- definitely-early warning recall;
- the complete minimum-lead warning recall curve `R(m)` at every declared m (higher is better);
- actionable-entry recall;
- conservative lead p50/p75/p90 (higher is better);
- complete-fill EQ p50/p75/p90 (lower is better);
- cost-complete fill coverage and after-cost outcome coverage;

and A is strictly better on at least one of those measures. This is an exact-zero-tolerance rule in v1. Missing metrics, inadequate support, provisional family uncertainty or mismatched population/H/tau make the pair incomparable; UNKNOWN is never imputed as zero or treated as a tie-break win.

## 8. Predeclared selection-policy comparison — design only

These are synthetic-only objective definitions, not a current market selection authorisation.

**Mission-constrained policy:** first require a VALIDATED family-budget PASS. The trial provenance must identify one frozen baseline candidate. A candidate is warning-recall non-inferior only when its definitely-early warning recall is **no lower than the frozen baseline**; the absolute margin is zero. Among those candidates, maximise actionable-entry recall; then prefer lower EQ p50/p75/p90, higher conservative lead p50/p75/p90 and minimum-lead warning recall curve, higher cost-complete coverage, higher after-cost outcome coverage, better median after-cost net return, lower point family false-alert rate and finally stable candidate ID. Any candidate with lower warning recall than the frozen baseline is excluded regardless of its actionable-entry improvement.

**Warning-first comparator:** require the same family-budget PASS, then maximise definitely-early warning recall first, followed by actionable-entry recall, better EQ, conservative lead and stable candidate ID.

The zero-loss constraint is a lead-approved design rule for the synthetic contract stage, not a market-derived result. The frozen baseline ID and every candidate's distinct trial ID must be present in provenance. Revisit only through a preregistered trial after the #484 firewall is available and before market outcomes are inspected.

## 9. Trial/split gate and staged availability

Every selection function now requires a `TrialSplitProvenance` wrapping an actual immutable `TrialLedger`, plus one ledger-bound frontier per candidate. Call `bind_candidate_frontier_to_trial()` with the registered trial ID; it derives the registration fingerprint from the actual `TrialRegistration`. Selection re-resolves each ID, checks the candidate/issue/owner identity and recorded `TrialOutcome`, and requires `COMPLETED` or `RETAINED`. Caller-supplied status strings and the issue-spec JSON are not executable ledger evidence. This matches [Q_t four-state probability calibration split v1](qt_probability_calibration.md): `probability_calibration_fit` fits a calibrator only if separately authorised; `threshold_fit` is the only policy-selection partition; `validation_audit` is a one-shot audit; temporal and unseen-instrument tests remain sealed.

Stage 2 is interface/provenance and synthetic-test integration only. The ledger must contain unique registrations and exactly one recorded outcome per registration; every frontier ID must resolve uniquely, match its registered candidate, and carry the current registration fingerprint. The executable registration must be for issue #487 / owner lane W1, freeze the exact candidate H/tau cell, the shared eligible physical-Q population fingerprint and label contract, and contain all six complete, pairwise non-overlapping partitions. Compared candidates must match every partition's manifest ID, row IDs, episode IDs, UTC days/weeks, time window and point-in-time input fingerprint.

Selection is fixed to `threshold_fit`; `probability_calibration_fit` remains a distinct potential calibrator-fit partition and is not used for policy selection. The actual ledger must remain validation `SEALED` with no validation access records, no finalist freeze, and no temporal/unseen holdout access records. Only `COMPLETED`/`RETAINED` dispositions with caller-attested `SYNTHETIC_FIXTURE` origin can pass this integration gate. `SYNTHETIC_ONLY`, `FAILED`, `NULL`, `REJECTED`, `ABANDONED`, `DUPLICATE`, `SUPERSEDED`, `NOT_EVALUABLE`, `MARKET` and `UNKNOWN` origins are blocked. The ledger remains caller-attested, not a security boundary or external data authentication.

No market rows, candidate selection/comparison, model or calibrator fitting, threshold tuning, validation inspection or holdout access is authorised by Stage 2. #347 still admits zero eligible exact-identity Q_t rows; any future market evaluation needs a separate release. Keep B=0.1/day, family-union semantics, EQ < 1/3, all-in BUY cap and UNKNOWN handling unchanged.

## 10. Empirical boundary and safety

The repository's #347 admission gate still has zero admitted exact historical ordinary-crypto Q_t rows. Therefore this contract produces no empirical onset frequencies, early-warning/actionability recall, EQ/lead distribution, family false-alert performance, after-cost return or OOS result. Synthetic fixtures prove only calculator behavior.

No model training, fitting, calibration, production inference/decision/execution changes, market-data access/capture, public archive/backfill, real-data replay, OOS/economic evaluation, threshold/feature promotion, owner data/runtime/store access, credentials, testnet or live activity is permitted. Keep LONG-only Spot, paper-only mode, #94 OPEN / NOT ACCEPTED, Stage A HOLD / NOT STARTED, Stage B BLOCKED / NOT RE-SCOPED and TOWNS hard-locked.


## 11. Recommended primary ordering and falsification conditions

### Primary recommendation — mission-constrained, warning-recall non-inferiority first

For Stage 1 design and synthetic comparison, recommend the **mission-constrained policy** in Section 8 as the primary ordering. Use the warning-first policy as a required sensitivity comparator, not as a second co-equal primary objective.

The ordering is:

1. Require a **VALIDATED** family false-alert upper-95 bound no greater than the frozen B = 0.1 unique false physical Q episodes per complete eligible-cohort UTC day. PROVISIONAL EWT/Fano uncertainty remains NOT_EVALUABLE and cannot pass this gate.
2. Require the candidate's definitely-early warning recall to be no lower than the explicitly frozen baseline on the exact same physical-episode population, H/tau and coverage basis. The v1 non-inferiority margin is zero absolute recall loss.
3. Among candidates satisfying both gates, maximise actionable-entry recall on the full definite early-target denominator.
4. Resolve remaining ties using the frozen ordering: lower complete-fill EQ p50/p75/p90; higher conservative lead p50/p75/p90; higher minimum-lead warning recall R(m); higher cost-complete fill and after-cost coverage; then complete after-cost outcome quality; lower point family false-alert rate; stable candidate ID.

This is the best match to the two-layer mission: preserve the ability to detect a physical upward-surge event early, then improve the proportion of those same events that become good, fully evidenced and timely executable BUY entries. Execution does not become a learned target or a reason to erase a valid early warning. Missing quote/fill/fee evidence remains UNKNOWN, not success and not a false prediction.

The trade-off is deliberately conservative. A candidate with higher actionable-entry recall but even a small warning-recall loss is ineligible under the zero-loss rule. This may return NO_FEASIBLE_CANDIDATE even when a looser trade-off would produce a numerical winner. That is preferable to silently exchanging earlier detection for better fills. The warning-first comparator makes the alternative visible: it prioritises warning recall before actionability and is used to expose how the two orderings differ, not to change the primary policy after outcomes are seen.

This recommendation is a preregistered design choice for the synthetic Stage 1 contract only. It is not a market-performance conclusion, threshold choice, candidate ranking or permission to inspect validation/test outcomes. Any change to the zero-loss margin or ordering must be declared before the relevant market outcomes are opened under the #484 trial/split firewall.

### Falsification and contract-regression conditions

The primary policy or its implementation is falsified by any of the following synthetic counterexamples:

- **False-alert gate bypass:** a candidate is ranked when the family uncertainty is PROVISIONAL/NOT_EVALUABLE, its VALIDATED upper-95 bound exceeds B, or the one-alert-per-physical-Q union/day denominator does not reconcile.
- **Warning-recall trade-off silently admitted:** a candidate below the frozen baseline's definitely-early warning recall is selected because its actionable-entry recall or EQ is better. The zero-loss constraint must reject it.
- **Actionability credited without execution evidence:** missing/partial intent, quote, fill-slice, replay, fee, rounding or persisted-cap evidence increases actionable-entry count. Such evidence must remain UNKNOWN or fail the upstream evidence contract.
- **Late or poor entry counted as actionable:** a warning at/after the target lower bound, intent-expired fill, any residual fill at/after expiry/target, all-in value above the persisted cap, or EQ greater than or equal to 1/3 receives actionable credit.
- **Denominator or event identity changes:** warning/actionable recall uses only filled or warned events as its denominator; duplicate rows/cell alerts inflate physical-event counts; the six mutually exclusive dispositions or onset-stratum totals do not reconcile.
- **Invalid candidate comparison:** dominance or selection proceeds across different physical episode populations, H/tau cells, coverage bases, trial IDs or unverified split provenance. Such pairs must be incomparable or blocked.
- **False dominance under a worse metric:** A is declared to dominate B while A is worse on any required family-feasibility, warning-recall/R(m), actionable-recall, conservative-lead, complete-fill EQ or cost-coverage dimension.
- **Unknown support presented as a result:** insufficient onset support or unvalidated family uncertainty produces a numeric recall/EQ/lead winner instead of NOT_EVALUABLE.

The warning-first sensitivity should also preserve the same family feasibility, population, warning/actionability denominators and evidence gates. It may prefer a higher-warning-recall candidate with lower actionable-entry recall; the report must show that trade-off rather than hide it in a composite score. No synthetic regression can establish that either ordering is empirically superior.




## 12. Paired minimum-lead identification envelope — synthetic, research-only

The official definitely-early warning recall remains unchanged: a warning receives credit only when actual availability is strictly before the canonical target-touch lower bound. The paired envelope below is an additional identification-uncertainty diagnostic; it is not a new label, warning type, threshold or production signal.

For one physical `q_episode_id`, one exact H/tau cell, a shared feasible target-touch interval `[L,U]`, first-warning availability `a`, and minimum lead `m >= 0`:

`g(a,T;m) = 1[T > a + m]`.

For reference and challenger warning availabilities `a_R` and `a_C`, the paired difference is:

`d(T) = g(a_C,T;m) - g(a_R,T;m)`.

Let `k_R = a_R + m` and `k_C = a_C + m`. When both policies have warnings:
- If `a_C = a_R`, the sharp interval is `[0,0]`.
- If the challenger is earlier (`a_C < a_R`), its only possible advantage is on `T in (k_C,k_R]`. Return `[0,0]` if `U <= k_C` or `L > k_R`; return `[1,1]` if `L > k_C` and `U <= k_R`; otherwise return `[0,1]`.
- If the challenger is later (`a_C > a_R`), its only possible disadvantage is on `T in (k_R,k_C]`. Return `[0,0]` if `U <= k_R` or `L > k_C`; return `[-1,-1]` if `L > k_R` and `U <= k_C`; otherwise return `[-1,0]`.

A genuine `NO_WARNING` is a valid policy outcome and has `g=0` for every feasible `T`. For a challenger-only warning, return `[0,0]` if `U <= k_C`, `[1,1]` if `L > k_C`, and `[0,1]` if the interval straddles the cutoff. For a reference-only warning, return `[0,0]` if `U <= k_R`, `[-1,-1]` if `L > k_R`, and `[-1,0]` if the interval straddles the cutoff. If both have no warning, return `[0,0]`. This must not be confused with UNKNOWN/missing warning evidence.

Missing warning availability, UNKNOWN warning state, missing or invalid target interval, incomplete horizon, tau overlap or unresolved outcome returns a typed `NOT_EVALUABLE` result with no numeric bounds. No onset midpoint, imputed touch time or substitute timestamp is allowed. The helper binds reference and challenger to the same `q_episode_id`, target interval, exact H/tau and minimum lead. Cohort evaluation rejects duplicate physical episode IDs and mixed H/tau inputs; evaluate the 28 cells separately and never use them as 28 independent episodes. Sampling uncertainty, if later authorised, must be clustered at physical episode/week/instrument support.

The bounds are sharp for the closed feasible interval and strict availability inequality. When the entire feasible interval lies inside a non-zero region, the sharp result collapses to `[1,1]` or `[-1,-1]`; if it overlaps a non-zero region and also includes zero-difference onsets, it is `[0,1]` or `[-1,0]`. In particular, `U = k_C` cannot create a challenger-earlier +1 bound and `U = k_R` cannot create a later-challenger -1 bound; `L = k_R` and `L = k_C` may attain the non-zero boundary outcomes. Allowed intervals are subsets of `{-1,0,1}` and have the paired-policy forms `[-1,-1]`, `[-1,0]`, `[0,0]`, `[0,1]` or `[1,1]`.

Stage 1 tests are synthetic calculation checks only. This envelope does not change the frozen labels, event denominators, operational alert union, 14-column schema, official definite-early score, family budget B=0.1, threshold policy or production behavior. All market comparisons remain blocked by #484 and the #347 admission gate.
