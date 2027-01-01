# W2 #489 — Q_t target-onset heterogeneity and 5m observability

**Status:** isolated synthetic calculator and regressions authored; empirical analysis **NOT EVALUABLE**.  
**Authority:** research-lead issue [#489](https://github.com/NOMORE-M/crypto-ai-trader/issues/489).  
**Base:** `14ae7e4a71a13a66ecdb87adfc384a53d0aaa8ce`, after W2 PR #492.  
**Scope:** retrospective outcome-only onset strata and actual-availability timing summaries. No new feature, model, threshold, or production integration.

## Decision and empirical boundary

Keep the existing 5m feature schema, frozen v1/v2 model forms, target/stop labels, actual forecast-availability contract and entry-quality definition unchanged. Do not infer an exogenous cause, add an onset feature, or use target-candle information to change a feature or forecast.

The repository's #347 admission gate still has **zero exact historical ordinary-crypto Q_t rows**. Therefore no onset frequencies, observability rates, warning recalls, lead distributions, EQ percentiles, entry conversions, or economic results are populated from market data. The new calculator establishes how those quantities will be counted and tested synthetically; every empirical conclusion remains NOT EVALUABLE.

## Pre-registered hypotheses and falsification

These hypotheses are frozen before any eligible market-outcome inspection:

1. **Open-through observability:** when the first eligible post-base feature row is not actually available before the exact target-candle open, the event has no definitely-early warning window under the 5m contract. A model cannot recover lead time that precedes its first available input.
2. **Intrabar interval conservatism:** an intrabar target touch is only definitely known to have occurred after the candle opened and no later than its close. A forecast available in `[open, close)` is timing-ambiguous, not definitely early; only availability strictly before the lower bound (the open) can receive early credit.
3. **Onset heterogeneity:** the two target-onset subtypes may differ in structural observability, definitely-early warning recall, conservative lead and actionable-entry conversion. No direction or size of a difference is assumed.
4. **Warning-to-entry separation:** warning recall and actionable-entry recall can diverge because a timely warning may be unfilled, execution-unknown, over the persisted all-in cap, late-filled, or fail the frozen EQ gate.

The first two are consequences of the frozen interval/availability contract, not empirical discoveries. Hypotheses 3–4 are falsified or left unresolved by same-population, per-cell results once support exists. Do not infer an endogenous/exogenous or news/no-news cause from the two timestamp shapes.

## Outcome-only onset classification

For each exact physical `(q_episode_id, H, tau_id)` evaluation:

- **`open_through_target`:** the target candle's open is already at or above the barrier. The existing label has `target_touch_lower_bound_at == target_touch_upper_bound_at == candle.open_time`.
- **`intrabar_target_touch`:** the candle opens below the barrier but its high reaches the target. The existing label interval is `[candle.open_time, candle.close_time]` (inclusive close bound).
- **`stop_first_or_other_censored`:** STOP_FIRST, NO_EVENT, tau-boundary-censored and other incomplete/ambiguous outcomes remain outside both target-onset denominators. Same-candle target/stop collisions retain the existing stop-first rule.

The first two subtypes include both EARLY_TARGET and LATE_TARGET outcomes. The definitely-early warning recall denominator includes only definite EARLY_TARGET episodes; LATE_TARGET episodes are counted separately and are not silently converted into early misses. No state is changed and no censored episode becomes NO_EVENT.

## Separate the 5m sampling ceiling from forecast delay

For each target episode (e), the caller supplies three timestamps already established by the frozen contracts:

- (A_e): earliest actual `available_at` of a valid post-base Q_t feature row in the physical episode;
- (F_e): earliest actual `forecast_available_at` among matching forecast observations, or missing when no forecast was published;
- (W_e): earliest already-validated definitely-early threshold-crossing warning, or missing.

Use the canonical target lower bound (L_e), never the upper bound, to calculate conservative lead.

**Structural 5m observability:**

- A positive feature opportunity exists only when (A_e < L_e).
- No definite lead window exists when (A_e ge L_e). Equality is unobservable because warning availability must be strictly before the target lower bound.
- Missing (A_e) is UNKNOWN, not an inferred zero or a structural miss.
- The sampling ceiling is reported as
  [
  rac{#{e: A_e ge L_e}}{#{e: A_e	ext{ is known}}}
  ]
  within the supported exact onset/H/tau stratum. The positive-window count and unknown-opportunity count remain visible.

**Downstream forecast availability is separate:**

- Among episodes with (A_e < L_e), report missing (F_e) separately.
- Where (F_e) is known, report the fraction with (F_e ge L_e). This is a forecast-publication/inference opportunity loss, not the structural 5m sampling ceiling.
- A credited warning must use actual (W_e), with (W_e ge F_e), (W_e < L_e), and the canonical target upper bound no later than the row's frozen tau deadline. The evaluator does not reconstruct availability from `generated_at`, `feature_as_of`, or the next-candle anchor.
- Conservative lead is (L_e - W_e), strictly positive.

For intrabar targets, availability inside ([open, close)) cannot be definitely early because the touch may already have occurred. For open-through targets, the interval is a single point, so equality at the open is late. The sidecar accepts no future candle OHLC or feature covariate; target intervals enter only as retrospectively resolved labels.

## Warning, actionability and unknown-evidence accounting

Each definite EARLY_TARGET episode is assigned exactly one category:

1. `opportunity_unknown`: no first post-base feature availability timestamp is known.
2. `no_definite_lead_window`: first feature availability is at or after the target lower bound.
3. `definite_lead_no_early_forecast`: a positive feature window exists but no definitely-early warning is credited. This includes missing forecast availability, late forecast publication, or no threshold crossing; the separate forecast-availability counts prevent these causes from being conflated.
4. `execution_unknown`: a definitely-early warning exists but fill/cost/provenance is unknown.
5. `early_warning_not_actionable`: warning exists but is unfilled, or a complete fill fails the entry-time, EQ or persisted-cap rule.
6. `actionable_entry`: warning exists and a complete, fee-complete rounded BUY is available strictly before (L_e), its all-in unit value is at or below the persisted maximum-entry-unit-cost cap, and EQ is strictly below (1/3).

Complete-fill evidence must identify the same `q_episode_id`, `horizon_name` and `tau_id`, retain source-row and replay IDs, declare BUY side, complete fill and fee evidence, equal filled/rounded quantities, fee-rounding provenance, all-in unit value and persisted cap. A complete fill that is late, over cap or EQ >= 1/3 remains a complete fill for cost-coverage/EQ reporting but is not an actionable entry. An incomplete record remains UNKNOWN; it is never turned into UNFILLED or success.

Report, per onset/H/tau: definitely-early warning count and recall, conservative warning-lead distribution, positive-window and no-window counts, first-forecast missing/late counts, actionable-entry count and recall, unfilled-warning count, filled-but-not-actionable count, execution-unknown count, complete-cost coverage among warned episodes, and nearest-rank EQ p50/p75/p90 among complete fills. Warning and actionability recalls share the definite EARLY_TARGET denominator. The event decomposition must sum exactly to that denominator.

## Support floors and alert-budget boundary

Do not pool onset types or H/tau variants. The support floor is applied independently to every exact onset × H × tau stratum, using the existing early-warning contract floors: at least 70 complete eligible UTC cohort days, 10 complete UTC weeks, 20 definite early-target episodes represented in those full weeks, and events in at least 5 of those weeks. Below any floor, mark recalls, sampling fractions, lead distributions and EQ quantiles NOT_EVALUABLE; retain only coverage and raw accounting counts for audit. These floors are support screens, not guarantees of statistical power.

No onset-specific false-alert budget is created, and no alert threshold is selected. False-alert exposure continues to use the same complete eligible-cohort days; the existing budget is not relaxed or split into looser subgroups. The cross-cell operational union and its family-wide control remain assigned to #482. This note does not count target subtype strata as a new alert family.

## Synthetic regression contract

`tests/test_q_t_onset_observability.py` covers:

- exact-open versus full-candle interval classification;
- STOP_FIRST, NO_EVENT, tau-boundary-censored and other non-target rows excluded from target subtype denominators;
- first feature availability at/after target as structurally unobservable, not a false alert;
- missing feature/forecast/entry timestamps retained as UNKNOWN;
- forecast availability delayed past target separated from absent threshold crossing;
- an intrabar forecast within the target interval and an open-through forecast at equality never credited as definitely early;
- warning lead and actionability counted separately;
- complete BUY fill identity, side, fee/rounding, fill-time, EQ and persisted-cap checks;
- unfilled, execution-unknown, complete-but-not-actionable and actionable outcomes reconciling to all definite early episodes;
- exact H/tau and onset cells kept separate, including empty/incomplete strata;
- 70-day / 10-week / 20-event / 5-event-week floors enforced independently;
- changed future target-candle OHLC leaving the pre-cutoff Q_t feature row unchanged; the sidecar API receives no candle or model-feature payload and cannot modify a previously supplied forecast.

The existing upstream regression `test_appending_future_candles_after_feature_cutoff_does_not_leak` in `tests/test_q_t_features.py` remains the Q_t feature-cutoff guard. Existing `QTEarlyForecastObservation` availability validation remains authoritative; this sidecar neither creates nor republishes forecasts.

## Literature and transfer limits

- Garcia Seuma (2026), *Where does the criticality live? Early-warning signals are event-heterogeneous across seven crypto-perpetual liquidation cascades*, arXiv:2607.27070 ([preprint](https://arxiv.org/abs/2607.27070), first posted 29 July 2026). It analyses seven BTC perpetual-futures downside liquidation cascades with minute price and 5m leverage/order-flow observations and reports that no variance/autocorrelation precursor is event-invariant. This motivates checking event heterogeneity, but it is not evidence about ordinary Spot upward surges, this target definition, or a transferable endogenous/exogenous label.
- Shynkevich (2026), *Trading Periodicity and Algorithmic Divide in Cryptocurrency Markets*, *Journal of Futures Markets* 46(5), 904–930 ([DOI](https://doi.org/10.1002/fut.70089), first published 18 February 2026). The study concerns subsecond BTC/ETH Spot and perpetual-futures activity; it reports periodic activity bursts with higher volatility/transaction costs but no significant adverse price impact. It cautions against treating activity periodicity as directional pressure; it does not establish 5m observability or predictability for other Spot assets.

Neither source supplies this task's empirical event population, 5m observability ceiling or model performance. They change only the pre-registered caution against universal event-invariant signals and the prohibition on causal/exogenous inference.

## Limits and safety

This is a retrospective, outcome-only evaluation sidecar. It does not add a feature, train or calibrate a model, select a threshold, change the early-warning contract, change the false-alert budget, integrate with production inference/decision/execution, or run any real-data replay. No owner data/runtime/store, market-data capture, archives/backfill, public quote/API calls, OOS/economic evaluation, promotion, testnet or live activity was used. LONG-only Spot remains unchanged.

#347 still has zero admitted exact historical ordinary-crypto Q_t rows, so all empirical strata remain NOT EVALUABLE. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; TOWNS remains hard-locked.
