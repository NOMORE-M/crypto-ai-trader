# Deep Feature and Model Analysis — Upward Surge First

**Research cut-off:** 22 December 2026 (Sydney)  
**Scope:** Current `main` source, merged research implementations, documented owner-PC training evidence, and next evidence-led work for early LONG surges with secondary downside-risk detection.

**Implementation status (current `main`, 22 December 2026):** The production system is a paper-only, 5-minute Binance Spot platform with eight independent horizons (15m, 30m, 1h, 4h, 8h, 12h, 18h and 24h). Current compatibility versions are surge-label policy v5, feature schema v3, market-feature definition v13, calibration method v3, outcome sampling v5 and candidate-evaluation v3. PR #275 merged the authoritative local receive-time rule for broad REST snapshots and rejection of WebSocket quote/observation timestamp inconsistencies. PR #276 merged Binance Spot per-process startup reconciliation and locally bounded reduce-only Spot SELL handling. PR #277 refreshed the audit/validation handover. Main is now `8a82a083faa128093d1e37d2f5b24842838b401f`. The owner VMware suite on the combined source/test tree passed: Python 3.12.3; Ruff passed; strict mypy clean in 20 files; pytest 599 passed, 1 skipped in 51.01s; 82% coverage. The optional skip is a read-only public Binance integration. The production learner remains the regularised linear model family; early-surge and first-passage heads are research-only. PR #157's versioned fail-closed corporate-action safeguards remain active; PR #145 connects broad point-in-time bookTicker snapshots to the Spot feature provider. The owner-local corporate-action catalogue remains unverified and the checked-in example is intentionally empty. No current-main owner-data evaluation, valid selected-signal spread result, positive after-cost LONG expectancy or promoted current-main model has been supplied. Therefore no model-accuracy improvement can be claimed; source-suite success and collector continuity are not accuracy or profitability results.


## Issuer-verified bStocks split evidence — 21 December 2026

Three positive bStocks split adjustments now have individual BTech Services Limited disclosures in the ADGM public-disclosure register. Each report supplies the split ratio, multiplier before/after adjustment and issuer-reported `Adjustment Date & Time` (GST, UTC+4):

| Instrument | Underlying action | Multiplier before → after | Issuer adjustment time (GST → UTC) | Pre-action → post-action price factor | Binance Spot resumption (UTC) |
|---|---|---:|---|---:|---|
| `SNDKB/USDT` | 8-for-1 forward split | 1 → 8 | 20 Nov 2026 06:59 → **02:59 UTC** | 0.125 | 20 Nov 2026 14:30 |
| `SNXXB/USDT` | 1-for-8 reverse split | 1 → 0.125 | 8 Dec 2026 13:23 → **09:23 UTC** | 8 | 8 Dec 2026 14:30 |
| `CYPHB/USDT` | 1-for-10 reverse split | 1 → 0.1 | 11 Dec 2026 08:29 → **04:29 UTC** | 10 | 11 Dec 2026 14:30 |

The corresponding BTech/ADGM PDF files and Binance announcements are linked in `docs/CORPORATE_ACTION_CATALOGUE.md`. Binance's 14:30 UTC trading restart is separate from the issuer-reported adjustment time. The price factor is the pre-action-to-post-action OHLC basis reference only; it does not authorise stored-candle rewriting. The review did not retrieve an on-chain transaction or event log.

This establishes three positive corporate-action records, not complete no-event coverage for the wider bStocks or ordinary Spot universe. The owner-local production catalogue has not been populated, training remains disabled, and there is still no post-PR #157 owner-data evaluation, promoted model, measured early-entry improvement or positive after-cost LONG expectancy. Finding corporate-action records improves data provenance; it is not evidence of higher model accuracy. Preserve the objective of an early, affordable LONG entry before upward expansion and an exit into strength. A current-main multiplier-1 evaluation remains deferred until the owner-local event/coverage evidence and point-in-time selected-signal spread gates are defensible.

## Current continuation addendum — 20 December 2026 (Sydney)

This addendum records the latest GitHub and owner-runtime evidence through PR #211 and current `main`, including the owner-run Binance bStocks type-3 crosswalk and three unsuccessful read-only BNB event-probe attempts. PRs #180–#211 are documentation-only; the latest code-bearing merge remains PR #177's read-only archive-scope inventory. PR #211 merged at 2026-12-20 06:09:49 UTC as `303e416051a484911d756672a64811c6243b2b41`. The owner has fast-forwarded VMware from `56455e1c4d7ac4b6a3cc5fa77852336bc03b39ae` to `9ac6bfe3d6543212945e09dfdff0c93e95754941` (PR #208); the pre-pull status listed four untracked files, and the pull changed documentation only. No post-PR #211 owner pull or post-pull status has been supplied. PublicNode's archive-token 403, SolidRPC's earlier public per-IP 429 and the keyless 25-block `eth_getLogs` range rejection returned no event logs. No multiplier event, effective timestamp, catalogue coverage or model-accuracy improvement has been demonstrated. No post-PR #157 owner-data retraining or promoted model has been supplied.

### No-external-login policy update — 20 December 2026

The owner has confirmed that the current research/development phase must not require external logins, RPC accounts, API keys or personal tokens. Any older historical paragraphs that proposed setting `BSC_RPC_URL` are superseded and must not be followed. Continue with public Binance Spot market-data endpoints and local read-only diagnostics; use public explorer pages only when accessible without registration. Private Binance order/account authentication is deferred until a separate, explicitly authorised live-execution phase.

### Current model-quality assessment and the actual early-LONG objective

The objective is an early, executable LONG entry while price is still attractive, followed by an exit into strength. The production target remains an upward move of +5% before an initial -6% stop at any time inside a horizon. That event definition does not require a low entry or an early arrival; a model can score the eventual event correctly yet generate a signal after much of the move has already occurred. The first-third-of-horizon target is currently research-only and uses a completed-candle timing bound. At 5-minute resolution it is coarse, especially for the 15m and 30m horizons, and does not identify an intrabar low or guarantee an executable entry.

The regularised linear model is the production benchmark. A more complex learner is not currently justified: the owner has not supplied a post-PR #157, current-main owner-data evaluation, valid selected-signal spread coverage, net LONG expectancy or promoted current model. The last supplied runtime sample showed 223 legacy candidate-status records with zero eligible fallbacks and 400 `NO_TRADE` decisions blocked by missing corporate-action coverage. Those records and the previously saved training summary are historical owner evidence, not a fresh current-main model evaluation. The 542/542 quote-capture count is collector/instrument coverage, not proof of signal-time quote alignment.

The correct sequence is therefore data integrity first, then a single multiplier-1 current-main evaluation, then modelling research. On the evaluation, report event ranking (AP with positive/negative counts), Brier skill against a training-partition-only prior, log loss and calibration ECE; measure entry timing with first-third support, time-to-surge and next-candle-open path outcomes; and calculate economic returns only with complete point-in-time spread for every selected test signal, two-sided 0.1% per-fill paper fees, configured slippage and the same protective-exit path used by the paper ledger. Preserve conservative stop-first handling when candle data cannot resolve same-bar order. A production horizon still needs at least five selected held-out signals, passing calibration/support gates, complete selected-signal spread coverage and positive mean after-cost LONG protective-path return, repeated on later time windows and unseen instruments. Do not tune against the held-out test repeatedly, choose entries from future lows, weaken gates, or add model/feature complexity before these results exist.

### BNB Chain event probe — include BSC BEP-677 pending-schedule overwrites

The currently published BNB Chain BEP-677 draft adds `UIMultiplierChangeOverwritten(uint256,uint256,uint256,uint256)` to the upstream ERC-8056 multiplier-event trail. It records the superseded multiplier/effective time and the replacement multiplier/effective time. The previous owner handover probe filtered both `UIMultiplierUpdated` variants and the optional ERC-8056 cancellation event, but did not include this BSC-specific overwrite topic. That omission could hide an overwritten pending multiplier schedule and make the log timeline appear incomplete. The runbook now includes and decodes the four-argument overwrite event alongside the update and cancellation topics. BEP-677 is explicitly marked Draft, so not every token contract can be assumed to emit it; lack of this topic is not proof of no overwrite or complete source coverage. The overwrite event itself is not an effective market boundary: follow the replacement schedule and use its verified effective timestamp only after reconciling the full event history. See [BEP-677](https://github.com/bnb-chain/BEPs/blob/master/BEPs/BEP-677.md) and [ERC-8056](https://eips.ethereum.org/EIPS/eip-8056).

### BNB Chain split-event probe — provider access failure, no event conclusion

The owner fast-forwarded VMware to current `main` `2bcb2704ef2f6dd701fa125f399d9a8748f3dd1b` and ran the bounded read-only log probe for SNDKB, SNXXB and CYPHB. PublicNode returned HTTP 403 with JSON-RPC error `-32602` stating that archive requests require a personal token. The process stopped before returning any event logs. This is an endpoint authorization failure, **not** evidence of zero events; no multiplier event, effective timestamp or historical contract state has yet been verified by this probe.

PublicNode's BNB RPC documentation now explicitly requires a token for historical mainnet requests. The owner subsequently tried the documented public no-key SolidRPC endpoint `https://rpc.solidrpc.io/public/evm/56`, whose operator documentation describes BNB Chain full/archive routing and a 30,000-block `eth_getLogs` range limit. The probe uses 25,000-block chunks, but the first historical timestamp-to-block lookup was throttled before any log query. This endpoint has therefore been reached, but its historical event-log path remains unverified by the owner run. The provider/range failure remains inconclusive; do not turn an empty or failed result into catalogue coverage.

The attempt did not touch owner SQLite/WAL/SHM, corporate-action catalogue, settings, model artifacts or local files, and did not run training or tests. It has no bearing on the current model's predictive accuracy or promotion status.

### Second BNB Chain event-probe attempt — SolidRPC per-IP rate limit

The owner fast-forwarded VMware to `04f94cf3820f27d5e8dc1fa7ed511b4c3760ee0d` and reran the bounded read-only probe. SolidRPC accepted the BNB Chain endpoint and initial network/head calls, then returned HTTP 429 / JSON-RPC `-32005` with `retryAfterSeconds: 10` on `eth_getBlockByNumber` during timestamp-to-block mapping. No `eth_getLogs` query ran and no event logs were returned. The failure is a transient rate limit, **not** a zero-event result.

The probe helper's previous four-attempt retry schedule waited 1.5 + 3.0 + 4.5 seconds and ignored the provider's 10-second retry instruction. The revised handover helper now paces every JSON-RPC call at a minimum 1.1-second interval, parses the HTTP `Retry-After` header and JSON-RPC `error.data.retryAfterSeconds`, retries transient `-32005` responses with exponential backoff and jitter, and avoids recursively subdividing a log query when the error is a rate-limit/capacity response. SolidRPC's published public-route limit is 10 requests per 10 seconds per IP, followed by a 10-second mitigation period; it says to honour retry hints and use backoff. The keyless route is for lightweight requests, not sustained indexing/backfills. A further failure should use an owner-controlled authenticated endpoint through the existing `BSC_RPC_URL` override, without placing the credential in tracked files or chat.

No event, effective timestamp, or corporate-action catalogue record can be inferred from this attempt. It did not modify owner files, SQLite/WAL/SHM, catalogue, settings or model artifacts and did not run tests or training.
### Third BNB Chain event-probe attempt — keyless public log range is 25 blocks

The owner fast-forwarded VMware to `e00ad0b54948f9f7365d6e5e83eac38174f407fa`; the four known untracked files remained present. The rate-aware read-only probe reached `eth_getLogs`, but SolidRPC's no-key BNB Chain endpoint rejected the 25,000-block query with JSON-RPC `-32602`, explicitly stating that **filtered queries on this chain are limited to 25 blocks**. Recursive halving reduced the final failed range to 782 blocks; no valid log page was returned and no event was decoded. This is a provider range-limit failure, not evidence of an empty event history.

The discrepancy is now resolved from SolidRPC's current operator documentation: its public policy table gives BNB Chain a 25-block ceiling whether the log query is filtered or unfiltered; API-key calls instead use the network-specific limit. The authenticated BNB Chain endpoint page specifies up to 30,000 blocks per `eth_getLogs` call. The earlier probe's 25,000-block chunk size is appropriate only on that authenticated route, not the keyless URL. The next owner command therefore requires `BSC_RPC_URL` and obtains it through hidden terminal input when absent. Keep credentials out of shell history, tracked files and chat.

The attempt did not modify local files, SQLite/WAL/SHM, catalogue, settings, model artifacts or training state, and did not run tests or training. No event, effective timestamp, no-event interval or corporate-action coverage assertion follows from this failed request. [SolidRPC public RPC policy](https://solidrpc.io/docs/public-rpc); [BNB Chain RPC details](https://solidrpc.io/docs/chains/bnb-smart-chain).
### Persisted summary compatibility is distinct from live runtime state

After restarting the current main checkout, the owner confirmed the local training override is active false and no training task is running. The `/api/training` endpoint still returns the last persisted training summary, which is from an earlier compatibility generation: surge-label v4, market-feature v9 and candidate-evaluation v2, versus current v5/v10/v3. It also lacks the corporate-action provenance and exclusion payloads now written by completed current-main summaries. Its `candidate_rejected` value must therefore not be presented as the result of a fresh current-main evaluation.

The API and dashboard compatibility diagnostic compares only schema/evaluation versions and the presence of provenance payloads. Outdated or unverified summaries receive a visible warning in the Learning pipeline card. A `current` compatibility result means the record uses the current report schema; it does **not** mean that the owner catalogue is complete, model promotion succeeded, or the model is accurate/profitable. The catalogue's verified coverage remains a separate hard data gate.

### Runtime state: candidate rejection is not a runtime failure

The owner’s `/api/training` response is:

```json
{
  "status": "candidate_rejected",
  "runtime_task_running": false,
  "scheduler_running": true,
  "training_enabled": false
}
```

The application maps the persisted last training summary into `status`, then independently adds the current task, scheduler and enabled flags. Consequently, this response means that the last completed training attempt ended without promotion, no training task is currently running, the scheduler remains alive, and model training is disabled. It does not identify a newly failing training process. Training is intentionally disabled through the local dashboard override while the corporate-action catalogue is absent/unverified; current-main fingerprint changes may otherwise trigger a resource-intensive full-universe run. Do not start a manual run or switch the setting on until that catalogue gate is genuinely resolved.

The owner had confirmed VMware checkout HEAD `4a246e01327e1a2b3c6372fc763224142f3f1264` immediately before supplying the full check output; no intervening pull is shown, although the pasted test log itself does not repeat the SHA assertion. On Python 3.12.3, `ruff check src tests` passed, strict mypy reported no issues in 14 source files, and pytest reported **554 passed, 1 skipped, 0 failed** (555 collected) in 46.96 seconds, with **82% total coverage**. The skip is the optional read-only Binance integration test requiring `BINANCE_PUBLIC_INTEGRATION=1`. This is source-integrity/regression-suite evidence for the current checkout, not a new measured claim about predictive accuracy, long-surge entry timing, or profitability.

### PR #166 archive selection correction

The historical Binance Spot archive importer now scopes the database-derived `--all-stored-spot-symbols` universe to USDT by default. An explicit `--stored-quote-asset USDC` selects USDC, and `--stored-quote-asset '*'` opts into every stored Spot quote asset. Explicit symbols and symbols files remain unfiltered. This is an import-scope integrity improvement; it does not alter live universe discovery, model features, quote capture, training labels or promotion policy.

### Re-state the actual objective: early entry, not merely eventual surge classification

The target is to enter while the price is still attractive and before the principal upward expansion, then exit into strength. The current production event remains `+5% before an initial -6% stop` at any point within a horizon. That target asks whether a favourable path eventually occurred; it does not require the model to identify the beginning of that path. A model may rank eventual surge events well while still entering after most of the move has already happened.

The first-third-of-horizon research label adds an early-arrival condition, but it remains a completed-candle upper bound. At a 5-minute base timeframe, it is especially coarse at 15m and 30m horizons and cannot reveal the true intrabar sequence. It should therefore be treated as a timing diagnostic, not as proof of a fill at a local low. The next research should keep the following questions separate:

- **Can the model recognise a surge-prone state?** Evaluate untouched held-out AP (including support and positive/negative counts), fixed-threshold precision/recall, Brier skill against a prior computed from training rows only, log loss, and calibration ECE. AP is useful for imbalanced event ranking but a small number of positives makes it unstable; report counts and repeat over future windows.
- **Does the signal arrive early enough to matter?** Report first-third event support/precision, median and distribution of time-to-surge, bars from entry to target, and the share of the eventual favourable move already spent at next-candle entry. Keep all timing calculations strictly in the outcome partition; do not use future extrema as features or select the entry retrospectively.
- **Could the paper entry actually be executed economically?** Use the next eligible candle open for the entry path, point-in-time positive spread at the actual selected row, configured paper fee and slippage assumptions, and the same stop/trailing/horizon exit logic used by the paper ledger. Ambiguous same-candle stop/target ordering remains conservatively stop-first. Require complete selected-signal spread evidence before publishing after-cost expectancy.
- **Does the edge generalise?** Repeat across chronological future windows and held-out instruments. Preserve natural prevalence, purge overlapping outcome windows, prevent feature/label look-ahead, and record the number of feature/model/threshold trials. Do not repeatedly tune against the same held-out test set.

"Low" must be defined from information available at the signal cutoff, not from knowledge of the eventual low. Candidate causal inputs include completed rolling-range position, distance to prior resistance, compression/expansion state, multi-window realised volatility, candle structure, taker-flow response/absorption, contemporaneous spread and verified depth/liquidity. The current feature families already cover several of these. Add a family only when a same-split ablation demonstrates incremental value over the regularised linear baseline and the improvement survives calibration, costs and unseen-asset/future-window checks.

### Model improvement order: solve observability before complexity

The evidence order remains:

1. Keep the owner-local corporate-action catalogue fail-closed and verify coverage provenance before training. No model metric is interpretable if feature or forward-outcome windows are built on uncertain corporate-action history.
2. Keep training disabled until the source catalogue and runtime are safe. Then allow one multiplier-1 current-main evaluation; do not use a manual run to bypass the scheduler or the retry interval.
3. Measure both `test_row_spread_coverage` and `selected_signal_spread_coverage`. Broad capture counts, 543-instrument inventory coverage or a fresh batch do not prove a valid quote exists at a historical model signal timestamp. A post-cutoff quote must never be backdated; stale, locked, crossed and malformed quotes remain unavailable.
4. If there are zero all-row spreads, diagnose the point-in-time join first using metadata-only reason codes (no observation, future/post-cutoff, stale, malformed, locked, crossed). If all-row coverage is present but selected-signal coverage is poor, inspect the timestamp distribution and sampling design before changing snapshot density.
5. Only after representative signal-time quote coverage exists, compare grouped feature-family ablations on identical purged splits and unseen-instrument holdouts. Keep the regularised linear model as the benchmark; do not assume boosted trees or a more complex architecture will improve rare-surge accuracy or net returns.
6. Keep every existing calibration, Brier-skill, minimum-support, complete-spread and positive-after-cost gate unchanged. A production horizon still needs at least five selected held-out signals, valid spreads for all of them, passing calibration/Brier requirements and strictly positive mean after-cost LONG protective-path return, with repeatability across time and assets.

A successful collector is a necessary observability condition, not predictive evidence. Better AP alone is not enough; better gross return alone is not enough; a candidate being registered is not promotion. A useful model must identify an early state and deliver an executable, robust after-cost path.

### Latest repository state

PR [#190](https://github.com/NOMORE-M/crypto-ai-trader/pull/190) merged as `2c5c2232dc8abf46c8dca5b208911be60763011e` (2026-12-20 04:08:26 UTC), recording the owner's read-only Binance `type=3` crosswalk and the next bounded event probe. PR #189 finalized PR #188 as `54a8a1205de49e53986dbcb1598813356e72401d`; PR #188 finalized PR #187 as `2c90e09d94a3b640a5e718c4739fe1854eb132c3`. The latest code-bearing change remains PR [#177](https://github.com/NOMORE-M/crypto-ai-trader/pull/177), merged as `3aabb719a1908712118762c14a9db28aec6bda5e`; its exact tested head `53a579576a961e0190699da36d4090778e3aee56` passed owner VMware Ruff, strict mypy and pytest (561 passed, 1 optional integration skip; 82% coverage). PRs #180–#190 are documentation-only. The live branch inventory after #190 contains only `main`, with no open PRs. The owner checkout is confirmed through `54a8a1205de49e53986dbcb1598813356e72401d`, one documentation-only PR behind current main. The read-only crosswalk matched 128 current bStocks contracts to archived markets among 543 Binance Spot USDT 5m symbols; all matched rows had chain ID 56 and an address, while 415 archived symbols without a current type-3 match remain unresolved rather than proven non-bStocks. Next is the bounded BNB Chain probe for SNDKB, SNXXB and CYPHB; it checks the four-argument and three-argument `UIMultiplierUpdated` signatures and optional `UIMultiplierUpdateCancelled` logs, but does not establish historical continuity or complete corporate-action coverage. No catalogue events or completeness assertions follow from it alone. Issue [#94](https://github.com/NOMORE-M/crypto-ai-trader/issues/94) remains open for point-in-time quote and long-surge economic acceptance. There is still no post-PR #157 owner-data retraining or promoted model, so no new empirical claim about current model accuracy or profitability is justified. Hosted Actions are not the validation gate; VMware remains authoritative.

## Current-main continuation analysis — 19 December 2026 (Sydney)

This addendum supersedes the implementation-version and next-action statements in the historical sections below where they conflict. The numerical owner-data tables remain historical evidence from 17–18 December; none is a post-PR #157 training result.

### Current code and validation boundary

- Main source compatibility is now surge-label policy v5, feature schema v3, market-feature definition v10, calibration v3 and outcome sampling v5.
- PR #157's exact tested source head is 7b84aa39fc857fa777dc7440058258df002b79b5; its owner VMware run on Python 3.12.3 passed Ruff, strict mypy (14 source files) and pytest (**549 passed, 1 skipped, 0 failed**, 82% coverage). The skip was the optional read-only Binance public integration test. The code merge is 9843a2f070336a14dc2719ee4cc0e82078d0b1f8; docs PR #158 records the result. At the time this analysis checkpoint was first recorded, only main existed and no PR was open; the current disposable evaluation branch and PR #162 are tracked in the current handover.
- No owner-data training run or promotion is recorded after PR #157. The 18 December training ID 06323c56f9b24544a5c88fd587df7628 preceded both snapshot-only provider wiring (PR #145) and corporate-action guards (PR #157). Its zero spread coverage is a valid historical diagnostic of that older runtime, not a result for current main.

### Production surge ranking metric — PR #162

The production `ForecastEvaluator` previously reported precision and recall only at the fixed 0.70 surge threshold. This measured one operating point, not how well the model ranks rare upward-surge opportunities across possible cutoffs. PR #162 adds `surge_average_precision` to the held-out production evaluation, candidate registry JSON, `/api/models` and fixed-split feature-ablation output.

The shared calculation sorts held-out probabilities from high to low and computes the area under the stepwise precision-recall curve as average precision. Equal probability scores are grouped into one threshold bucket before updating precision/recall, so arbitrary row order cannot change the result for ties; negative-only score buckets still count toward the precision denominator for later positive buckets. The same helper now serves production surge evaluation, the early-surge research head, and the first-passage/terminal-direction comparisons, avoiding three subtly different ranking implementations. The metric is `null` when the held-out partition contains only positives or only negatives, because one-class test data cannot establish useful ranking discrimination. It is computed solely from the untouched test predictions and labels; it does not tune the threshold or touch calibration.

**Regression validation:** PR #164 added mixed-score tie-order coverage: a positive and negative with equal scores are placed between a higher-scoring positive and lower-scoring negative, and swapping the two tied examples produces exactly the same AP. The rational 5/6 expectation uses an explicit Decimal tolerance to avoid a last-digit context-rounding mismatch. An all-negative held-out partition is also explicitly checked as unavailable. Exact tested head `e5b0d99fcedebc783cf51719994c1e196b818e37` passed VMware Ruff, strict mypy and pytest (549 passed, 1 skipped, 0 failed; 82% coverage) on Python 3.12.3. PR #164 is merged as `4dcd2f5093f40055c71e01aa6fe9da8178832cf9`. This validates the ranking helper's regression cases, not economic performance or the owner-data gates.

The change increments only `MODEL_CANDIDATE_EVALUATION_VERSION` from 2 to 3. Because this value is part of the training configuration fingerprint, the change makes a fresh scheduled candidate-generation/evaluation cycle due after the owner has verified the corporate-action catalogue and runtime prerequisites. It does not alter the fitting algorithm or model inputs. Feature schema v3, surge-label policy v5, market-feature definition v10, calibration v3, outcome sampling v5, label generation, split construction, threshold and promotion criteria are unchanged. Average precision is a descriptive diagnostic, not an additional promotion gate. A high value on a tiny test set is still not reliable; interpret it with positive/negative counts, future-window and unseen-asset support, Brier skill, log loss, calibration, selected-signal coverage and after-cost LONG results.

**Exact-head validation and merge record:** source head `faa89931522eb573aace17f4cda2e3757df76ca8` passed owner VMware validation on Python 3.12.3: Ruff passed, strict mypy reported no issues in 14 source files, and pytest reported **549 passed, 1 skipped, 0 failed** with 82% total coverage. The single skip was the optional read-only Binance integration test. PR #162 was squash-merged as `cfd5857ec7c3430a3500754056e416164c259c6c`; the disposable branch was auto-deleted. This validates the code change, not the owner-local corporate-action catalogue, post-merge training data, spread coverage or profitability.

### Point-in-time quote join: what the current code guarantees

The source audit of SpotMicrostructureFeatureProvider and MarketFeatureEngine confirms the following constraints:

1. The market feature engine passes only observations received no later than the completed candle's close and matching the requested instrument identity.
2. The Spot provider accepts only the spot_quote_snapshot_<timeframe> or matching Spot microstructure dataset/schema, requires the quote bucket not to be later than the feature candle, and checks the embedded local receive timestamp against the feature cutoff.
3. A quote is eligible only when its age is between zero and two timeframe bars, bid is finite and strictly positive, ask is strictly greater than bid, and both top-level quantities are finite and non-negative.
4. A locked book (bid == ask), crossed book, stale quote, absent quote or post-cutoff observation yields missing spread rather than a zero-cost fill. The evaluator independently treats zero spread as unavailable and requires complete selected-signal coverage before it calculates net strategy expectancy.
5. The provider's observation scan is bounded to the previous 480 bars: 40 hours at the 5-minute base timeframe. The owner-reported quote inventory covered roughly 47 hours as of 18 December, while the feature sampler could space a small number of per-instrument snapshots about 51 hours apart on a full 60,000-candle history. The overlap therefore must be measured; broad instrument coverage or row count is not sufficient.

The evaluator already distinguishes test_rows_with_spread / test_row_spread_coverage from selected_signals_with_spread / selected_signal_spread_coverage. These are separate questions: are quotes present across held-out examples, and are they present on the examples the model actually selects? The existing metrics do not yet provide a complete reason-coded count of every rejected quote candidate (no observation, post-cutoff, stale, malformed, locked or crossed). Such diagnostics may be a justified follow-up if the fresh run still shows zero all-row spread coverage. They must remain metadata only, never model inputs; the common feature engine currently filters post-cutoff observations before providers see them, so a reason-code implementation must deliberately inspect raw observations without weakening the feature cutoff.

### What “low entry, sell high” must mean in evaluation

The business objective is an early, economically viable LONG entry, not a high score for a late eventual-move classifier. The current production surge event is +5% before an initial -6% stop at any point in the horizon; it does not specify that the move arrives early. The research early-surge label adds a first-third-of-horizon timing condition based on a completed-candle upper bound. On 5-minute candles this is coarse, particularly for 15m/30m horizons; it cannot establish the exact intrabar entry or target time.

For this objective, keep three evaluation layers separate:

- **Event prediction:** held-out average precision / precision-recall, Brier skill versus a prior computed only from the training partition, log loss, calibrated ECE, fit/audit class counts, and fixed-threshold precision/recall. Rare-event precision without support is not actionable.
- **Entry timing and path quality:** early-surge support and precision, median time-to-surge, entry-to-target elapsed bars, and the existing simulated LONG protective-path return/exit reason using the next future candle open. OHLC same-bar collisions remain conservatively stop-first. Do not use future lows/highs to construct features or choose the entry after the fact.
- **Economics and robustness:** complete valid point-in-time spread on all selected test signals, configured two-sided fees/slippage, positive mean net protective-path return, positive-rate/support, and repeatability across later windows and unseen instruments. Gross mean, eventual +5% label, or after-cost estimates based on a subset with missing spreads are not substitutes.

“Low” should be represented by information available at the decision timestamp (for example, position within a completed rolling range, distance to prior resistance, compression, realised volatility, taker-flow response and verified top-of-book context) and then judged by future execution-path outcomes. A future local minimum is an outcome diagnostic, not an input or an entry-selection oracle. Existing price-structure and flow families already provide hypotheses; test their incremental value by ablation before adding more indicators.

### Current evidence interpretation

The 17 December owner-data run had 63 strategy-selected rows across the eight horizons and zero selected-signal spread coverage. The 18 December run 06323c56f9b24544a5c88fd587df7628 had zero spread coverage on all held-out rows and selected rows, but was produced before the snapshot-only provider wiring fix. That run's calibration/skill outcomes (including negative Brier skill on some horizons) remain useful historical warnings, not current candidate results. The 4h candidate had only two selected rows; the 8h and 12h candidates had nine and twelve respectively, too small to treat positive gross means as stable economic evidence. The 18h gross mean was negative and its Brier skill was negative in the documented run. Do not rank horizons by small gross-only samples.

The corporate-action catalogue is now another upstream data gate. The checked-in example is intentionally empty. PR #157 makes missing or incomplete coverage fail closed for feature and forward-outcome windows and for live inference. Before any current-main training, the owner must review official sources for the intended Binance Spot universe and exact historical period and curate the local catalogue. No account-level asset history, partial announcements or OHLC jump heuristic may be treated as exhaustive universe-wide coverage. If an interval cannot be verified, leave it incomplete and accept the resulting exclusion.

### Ordered next experiment

1. Pull/fast-forward main in VMware only after checking git status --short; preserve every untracked file, local setting, SQLite store, WAL/SHM file, backup and model artifact. Do not create or check out a task branch locally.
2. Complete the owner-local corporate-action catalogue review using CORPORATE_ACTION_CATALOGUE.md. Confirm the configured path and that every claimed complete range has source evidence; the tracked empty template is not operational coverage.
3. Confirm paper runtime, broad quote snapshot capture, last-success time, latest quote age, archive/WAL size and disk headroom through the existing loopback endpoints. Do not repeat the expensive full archive scan for each 5-minute interval.
4. After the catalogue is reviewed and the current app is restarted on main, allow a single scheduled multiplier-1 training run. Check /api/training first; queue a manual run only if training is idle and no scheduled task is running.
5. Inspect only the eight newest /api/models records. Compare all-test-row spread coverage with selected-signal coverage; preserve per-horizon support, calibration, Brier skill, log loss, early-surge metrics, gross and net protective-path fields, catalogue fingerprint and exclusion counts.
6. If all-row coverage is still zero, investigate the quote join and sample timestamps. A read-only reason-coded diagnostic for absent/post-cutoff/stale/invalid/locked/crossed observations may then be the next code PR. Keep it out of model features. If all-row coverage exists but selected-signal coverage is weak, investigate the distribution of signal timestamps before changing any sampler or threshold.
7. Keep multiplier 1 until representative coverage is demonstrated. Any later multiplier-2 comparison must use identical purged splits and unchanged class prevalence, calibration, held-out rows and promotion gates.
8. Run fixed feature-family ablation and first-passage walk-forward research on the same eligible dataset; compare against the regularised linear baseline. Only consider a GAM/shallow-tree challenger after stable, repeated out-of-sample lift. Keep all research flags off in normal operation and after the experiment.

The minimum production acceptance remains at least five held-out selected signals, complete point-in-time spread coverage across every selected signal, passing calibration and Brier-skill gates, and strictly positive mean LONG protective-path return after realistic costs. All other horizons remain NO_TRADE. Paper-only/live-disabled operation is unchanged.

### Latest owner-PC evidence — 17 December 2026, 13:01 UTC

The owner supplied a fresh, read-only audit against the actual archive at `/mnt/archive/crypto-ai-trader/data/market_data.sqlite3`. A previous report that returned zero candles used the CLI default `./data`, not this archive; the explicit `--data-dir` argument is required for all future owner audits.

**Archive/capture observations:** the 12:55:40 UTC report counted 82,600,962 5m candles, 200,074 market observations, 543 quote series and 167,542 distinct snapshot buckets. It found 32,532 duplicate rows, 35,783 unobserved intervals, no invalid bucket rows and no unaligned bucket rows; median per-series interval coverage was 82.4%. Freshest and stalest quote ages were 40 seconds and about 24.9 hours. The local active-ticker inventory proxy reported 540/540 instruments with at least one aligned bucket, but its ticker timestamps were about 5.35–5.40 days old. The live dashboard then reported broad capture enabled/running, most recent success at 13:00 UTC and no capture error. The application scheduler/model router were running, paper mode was active, live execution was disabled, protective-exit monitor errors were zero, and paper reconciliation was consistent (2,166 orders, 423 fills, 114 positions audited).

These are promising collector/runtime signals, not yet model-signal execution evidence. PR #118 preserves old duplicate rows; the 32,532 count is a baseline to compare at a later checkpoint, not proof of either continued duplication or duplicate-free new writes. A later coverage report must compare observation rows, distinct buckets and duplicates after additional complete 5m intervals.

**Latest completed training run:** started 05:44:39 UTC and completed 06:49:50 UTC on 17 December, before the 13:00 capture success. It processed 542/542 instruments with history, used snapshot multiplier 1, registered eight candidates and promoted zero. Per-horizon labelled counts were 49,430–53,037, and reported non-overlapping counts matched.

The newest eight model-registry records correspond to those eight candidates. They contain 63 selected strategy signals overall, and zero signals with point-in-time spread. The first eight are:

| Horizon | Surge ECE | Direction ECE | Brier skill | Selected signals | Early-surge precision |
|---|---:|---:|---:|---:|---:|
| 24h | 0.0673 | 0.1342 | 0.0687 | 21 | 0.381 |
| 18h | 0.0663 | 0.1284 | -0.0163 | 19 | 0.263 |
| 12h | 0.0341 | 0.1877 | 0.1116 | 12 | 0.417 |
| 8h | 0.0293 | 0.1555 | 0.1085 | 9 | 0.333 |
| 4h | 0.0221 | 0.0323 | 0.2083 | 2 | 1.000 |
| 1h | 0.0134 | 0.1288 | 0.1741 | 0 | — |
| 30m | 0.0089 | 0.1378 | 0.0706 | 0 | — |
| 15m | 0.0031 | 0.0777 | 0.0146 | 0 | — |

Seven of eight Brier skill values are positive, but that does not imply promotion eligibility or economic value. The 18h score is slightly negative. Four-hour early-surge precision of 1.0 is only two signals; the other nonzero early-precision values likewise have small supports. All eight report zero selected signals with spread, so their after-cost strategy means are unavailable. No candidate is promoted. `/api/models` returns the full registry history ordered newest-first; it is not one row per horizon. Older candidate/archived versions must not be pooled with this newest eight-model group.

**Research conclusion:** forecasting metrics show some possible ranking skill, but usable entry quality remains unverified because point-in-time spread coverage is zero on every newest candidate's selected signals. The quote store's broad inventory coverage does not prove that the particular historical test timestamps used by strategy signals have contemporaneous valid quotes. Do not infer profitability from gross returns or older registry rows, and do not run the multiplier-2 density experiment until signal-level coverage is representative. Preserve current promotion gates and paper-only execution.

### Latest owner-PC quote-capture runtime evidence — 17 December 2026 UTC

The owner restarted the application after pulling the PR #118 bucket-idempotency change. At startup the broad Spot collector logged clean 542/542 batches with zero missing, invalid or duplicate symbols. The read-only `/api/quote-capture` endpoint then reported the task enabled/running, status `captured`, 542 observations saved, zero missing/invalid/duplicate symbols and no capture error.

The filtered tails showed per-series examples, so their individual `60` duplicate-row values were not archive totals. The owner subsequently compared the full saved JSON reports by stable series identity. Across all **543 common series**, the archive-wide sum of `duplicate_interval_rows` remained **32,532** before and after; zero series increased or decreased its duplicate count. Meanwhile quote rows increased from **204,952 to 207,662 (+2,710)**, with no new or missing series. This is strong bounded evidence that the post-restart PR #118 capture interval stored additional quote observations without increasing duplicate interval rows. It is not an exhaustive concurrency/restart proof. Historical duplicate rows remain untouched. The later report also showed 82,610,188 candles; 207,662 is the aggregate quote-observation row count obtained by summing the quote-series entries.

The full `coverage --include-quote-continuity` audit is expensive because the current CLI aggregates the selected candle timeframe and stored observations without a recent-window filter, then checks quote bucket JSON. Do not run it at every capture interval. Use the read-only `/api/quote-capture` endpoint for routine capture checks and `/api/health` plus `/api/reconciliation` for runtime/ledger checks; reserve another complete archive audit for a later milestone. The latest universe-level coverage proxy does not establish held-out selected-signal spread coverage. Representative selected-signal spread coverage and positive after-cost held-out evidence remain required; keep multiplier 1 and all promotion gates unchanged.

### Follow-up application health and reconciliation — 17 December 2026 UTC

The owner supplied post-restart `/api/health` at 14:29:48 UTC and `/api/reconciliation` at 14:30:07 UTC.

- **Runtime:** scheduler running; `model_ready=true`; protective-exit monitor running at a 5-second interval, 167 checks and zero errors. Trading mode remained `paper`; live trading remained disabled.
- **Latest completed cycle:** cycle `f061e73f97b646738bc1913f90a200b2`, completed at 14:28:39.561 UTC with status `completed`, zero runtime errors. It discovered 542 instruments, selected and processed 50, recorded 400 decisions, all 400 `NO_TRADE`; zero directional decisions, submitted orders, fills, rejects or execution skips. This is a healthy completed cycle, not evidence of a buy signal or model profitability.
- **Paper reconciliation:** `status=consistent`, `consistent=true`, no issues. Audited 2,226 orders, 434 fills, 115 positions, 868 ledger entries and 32 protective plans.
- **Interpretation:** runtime safety and paper-ledger consistency are now verified after the PR #118 restart. The 400 `NO_TRADE` decisions are consistent with conservative per-horizon gates. The earlier training evidence still showed zero selected-signal point-in-time spread coverage; no new selected-signal spread or held-out after-cost evidence was supplied by these endpoints. Keep multiplier 1 and all model-promotion gates unchanged.

## 1. Executive conclusion

The primary objective is not simply to predict that an asset will rise. It is to identify an opportunity while the price is still relatively low, estimate whether an upward excursion is likely to occur soon, and enter only when the expected LONG protective-path return can cover realistic costs and an independent risk gate approves. A late breakout detector can have good surge recall while still buying too late to capture the move.

The project has a meaningful research foundation: causal price structure, candle taker flow, optional event-level Spot flow, optional sequence-validated depth, an early-surge label/classifier, a four-class first-passage downside model, repeated time/unseen-asset evaluation and explicit held-out cost diagnostics. But **no production horizon has yet been promoted from the latest documented owner-data run**. The current implementation is therefore a research-capable paper platform, not a validated profitable early-surge detector.

The main constraints now are data representativeness and model evidence, not a shortage of indicators:

1. **The long history is not the same as dense independent training evidence.** The 60,000 completed 5m candle target spans about 208.3 days. Training purges overlapping outcome windows, holds out 20% of instruments and caps each horizon's fit rows at 30,000. The pre-split snapshot multiplier (1–4, default 1) can increase natural-prevalence snapshot density, but it does not create positive events or balance calibration/test rows.
2. **The current model family is narrow.** Production uses a custom regularised linear learner. The early-surge and first-passage classifiers are research-only; neither is registered, promoted or consumed by live decision routing. A constrained nonlinear challenger is justified only after the data-coverage and baseline experiments are credible.
3. **The 17 December owner-data training result remains candidate-rejected.** Eight candidates were registered and zero promoted. Seven of the newest eight Brier-skill values were positive and 18h was slightly negative, but selected-signal counts were sparse on shorter horizons and all eight had zero point-in-time spread coverage. The 15 December calibration failures remain a historical baseline; the new run's full calibration support/rejection details still need review rather than assuming ECE alone proves calibration.
4. **The common economic blocker was missing spread evidence.** All eight horizons had zero point-in-time spread coverage among selected held-out signals, so after-cost expectancy was unavailable. The promotion policy now requires at least five selected held-out signals, complete spread coverage and strictly positive held-out mean return after costs. The gates must not be weakened.
5. **Quote collection is implemented and post-restart idempotency has encouraging owner-data evidence, but its economics remain unproven.** The broad Spot bookTicker snapshot path is opt-in by default; the owner reports a local enabled setting and a running collector. After restarting onto PR #118, the owner observed clean 542/542 capture batches and compared all 543 series across two saved reports: 2,710 additional quote rows with the archive-wide duplicate interval-row total unchanged at 32,532 and no per-series duplicate increases. The later `/api/health` and `/api/reconciliation` checks were also healthy/consistent. This establishes bounded collector/runtime and paper-ledger health, not selected-signal feature-cutoff spread coverage or after-cost profitability. The 540/540 inventory report remains a universe proxy. At 540 instruments and 5m cadence, 60,000 snapshots per instrument would create about 32.4 million additional rows. Keep monitoring SQLite/WAL growth and do not clean historical duplicates as part of this code update.
6. **Some apparently useful features are not universally populated.** Candle taker-flow can exist in historical klines; aggregate-trade, top-of-book and depth features depend on actual retained observations and time coverage. Missing, stale, partial or sequence-invalid features must remain unavailable, not be filled with zero.

**Main recommendation:** preserve the linear model as the benchmark, get real point-in-time quote coverage into the training/held-out universe, then run the existing purged grouped ablations and first-passage studies on the owner's actual data. Only after that should a GAM or shallow boosted-tree challenger be compared on exactly the same splits, labels, calibration and cost assumptions. Do not deploy a more complex model merely because it fits the training set better.

### Earlier 15 December model-evidence baseline (superseded by the 17 December checkpoint above)

The following table is retained as a historical comparison from the 15 December training diagnostics. The 17 December run and current owner-PC evidence are recorded above.

| Horizon | Surge calibration | Terminal-direction calibration | Other documented held-out issue |
|---|---|---|---|
| 15m | Failed: only 2 positive fit labels (minimum 5) | Passed | Minimum selected-signal count also failed |
| 30m | Passed | Passed | Brier skill and minimum selected-signal count failed |
| 1h | Passed | Failed direction ECE | Minimum selected-signal count failed |
| 4h | Passed | Passed | Brier skill below minimum; at least 5 selected signals |
| 8h | Passed | Passed | Brier skill below minimum; at least 5 selected signals |
| 12h | Passed | Passed | Brier skill and minimum selected-signal count failed |
| 18h | Failed | Failed | Brier skill and minimum selected-signal count failed |
| 24h | Passed | Passed | Brier skill below minimum; at least 5 selected signals |

All eight had zero selected-signal spread coverage, so none could demonstrate after-cost expectancy. A calibration pass alone is not promotion, and a candidate used for experimental paper inference is not an approved production model. Keep failing horizons at `NO_TRADE`.

This document distinguishes source-code facts, owner-reported runtime/training evidence, research hypotheses and conclusions that still require a controlled local-data experiment.

## 2. What the current system actually models

### 2.1 Primary long-surge target

Surge-label v4 is positive when a future candle high reaches 5% above the simulated entry before the configured initial stop is reached, within the selected horizon. Historical entry is approximated by the first future completed candle open, not the already-completed feature candle close. Large downward moves are not surges. Where a single OHLC candle touches both the upper target and stop, the implementation resolves the ambiguity conservatively as stop-first.

The default horizons are 15m, 30m, 1h, 4h, 8h, 12h, 18h and 24h. Each horizon has its own candidate, calibration and promotion outcome.

The surge event is not itself a complete profit forecast. The expected-return head separately predicts gross return along the configured LONG paper protective-exit path (initial stop, trailing activation/distance and horizon expiry). Fees, spread and slippage are then accounted for at decision/evaluation time. Five-minute OHLC replay remains an approximation of intrabar execution and cannot reconstruct exact fills or ordering where a candle touches multiple levels.

**Research-only early-entry timing target:** a successful surge is additionally classified as *early* when its candle-resolution upper bound for time-to-surge is no greater than one third of the forecast horizon. This makes “get in before the move” measurable rather than treating every eventual +5% excursion equally. On a 15m horizon with 5m candles, a target hit in the first future 5m candle qualifies. The observed candle close is an upper bound, not an exact intrabar hit time. The early-surge classifier and feature-family comparisons remain research-only and do not change production routing or promotion.

### 2.2 Production and research prediction heads

The current production linear artifact has three outputs from a shared feature vector:

- A three-class softmax for terminal LONG / SHORT / NO_TRADE direction, based on horizon-end close return relative to a deadband.
- A binary probability for the upward +5%-before-stop event.
- A regression estimate of gross return along the configured LONG paper protective-exit path.

The production router independently selects a compatible model for each horizon. Surge calibration and terminal-direction calibration are audited separately; directional outputs must not be treated as reliable merely because the surge head is calibrated.

The research system adds two distinct questions without conflating them with production outputs:

- **Early surge:** among events that eventually meet the surge label, does a calibrated classifier identify the subset reached in the first third of the horizon?
- **First passage:** does the downside barrier occur before the upside barrier? The research classes are `UPPER_FIRST`, `LOWER_FIRST`, `NEITHER` and `AMBIGUOUS`. The last class is retained separately when OHLC data cannot establish intrabar ordering. The model is research-only; `P(LOWER_FIRST)` is a candidate LONG-risk warning, not an approved short signal.

### 2.3 Features already present — market-feature definition v9

The base feature vector includes 1/3-candle returns, SMA(5/20) distances, RSI(14), ATR(14), realised volatility, volume/trade-count ratios, spread/order-book context where available, trend/volatility regimes, confidence, data-quality and explicit missingness indicators.

The causal candle feature families include:

- Multi-window price returns, range position/compression, prior-resistance distance, candle body/wick/close-location structure and realised volatility over 5/15/30/60/240/480 bars.
- Binance kline taker-buy base and quote-notional imbalance, with availability flags, plus quote-volume participation, trade count and flow acceleration/persistence.
- A candidate Spot-flow sell-absorption score over 3/5/15/60 bars. It measures aggressive sell notional relative to the observed downside price response over the exact same completed candle window. It is a proxy, not proof of passive buyer identity or a coming reversal.
- Optional persisted `spot_flow` features from Binance aggTrade/bookTicker observations: aggressive buy/sell quote flow, trade counts, window coverage, fresh spread and top-of-book imbalance. These require completed, aligned buckets and point-in-time timestamps.
- Optional `spot_depth` features from a local Binance Spot book reconstructed using a REST snapshot and contiguous depth-diff update IDs. The feature provider reports top-5/top-10/top-20 bid/ask quote-notional imbalance and sequence coverage only for complete, sequence-valid buckets.
- Optional broad `spot_quote_snapshot_<timeframe>` observations from PR #97. These provide best bid/ask spread for the configured active Spot quote universe using one all-symbol REST snapshot per interval. They are forward-only; they do not reconstruct historical quotes. The capture is disabled by default.

Market-feature definition v8 matches historical Spot-flow observations to candles by stable exchange/market/product/symbol identity, rather than mutable listing filters or active status. Market-feature definition v9 also requires strictly positive top-of-book spread (`best_bid < best_ask`); locked and crossed observations are unavailable, never zero-spread evidence. Artifacts trained on definitions v1–v8 remain readable for audit but are not eligible for current routing and require retraining.

### 2.4 Important distinction: implemented, collected and actually used

A feature being defined does not mean it is populated for every instrument or every training timestamp.

The historical feature builder loads persisted, instrument-scoped market observations inside the configured training window and passes point-in-time observations to the Spot flow/depth providers. Those providers require completed time buckets, exact candle alignment, stable instrument identity and timestamps no later than the feature candle close. The live path reads a bounded observation window (up to 2,000 rows) and applies the same feature-time/freshness semantics.

Availability still depends on what was actually captured or imported:

- Binance kline taker-flow fields can be present historically wherever the archived candle rows contain them.
- Historical aggTrade observations depend on archive-import coverage and may have incomplete symbols/periods.
- The ten-symbol live flow/depth watchlist is forward-only; the L2 depth feed is sequence-validated but not historical depth replay.
- PR #97's broad quote snapshots are also forward-only and remain disabled until the owner checks the first index build, HDD capacity and backup policy.
- Missing, stale, partial, future-dated or sequence-invalid observations remain missing. They are not neutral-zero values.

The SQLite store now has instrument/time and global/time indexes to avoid scanning the entire observation table for each per-instrument training read. The first startup on an older local database builds these indexes and requires additional disk space and one-time initialization work. Keep broad quote capture disabled until the index build has completed and local capacity has been reviewed.

## 3. Highest-priority implementation and research findings

### Finding A — multi-hour context is improved but still incomplete for 12–24h forecasts

The previous 1-minute configuration's 100-candle lookback represented about 100 minutes. The current 480-candle training lookback and 240/480-bar features are timeframe-relative: at 5m they represent 40h and 20h/40h. Live inference retains up to 1,000 completed 5-minute candles (about 3.47 days), within the Binance per-request kline limit. The 60,000-candle bootstrap/training target represents about 208.3 days.

This is materially better context for 4h–8h moves and supplies a longer sample history for 18h–24h labels. It still does not give the longest horizons a full 24h or multi-day feature context; a 24h outcome horizon is not automatically a 24h input window.

**Remaining change:** add slower 12h/24h context via efficient causal resampling or higher-timeframe candle series, and benchmark the CPU/storage cost before enabling it for every instrument.

### Finding B — the 5m-to-1h training rows are being sampled much too sparsely

The prior implementation divided a 5,000-example-per-horizon cap by the selected instrument count, sampled each instrument before the non-overlap purge, and then could not recover discarded short-horizon precursor rows.

**Merged correction:** labels are now built from the full valid candle history, overlapping outcomes are purged, and chronological plus instrument partitions are created before any sample cap is applied. Only the fit partition is capped (30,000 rows by default), with a proportional per-instrument quota and even time coverage within each instrument. Validation, calibration audit and held-out test rows are not passed through this sampler, so their class prevalence remains natural.

This removes the specific early-sampling bug and increases fit coverage substantially. It does not prove the 30,000 cap is optimal: with a large cross-asset batch it can still leave multi-minute gaps between fit observations. The actual retained cadence and class counts must be inspected by horizon on local data.

**Remaining work:** compare several fit caps and sampling cadences using identical temporal partitions, and consider event-aware fit weighting only with a calibration method that can correct for any sampling-induced prior shift. Never balance calibration or test data or report metrics from an artificially balanced test set as live probabilities.

### Finding C — long-horizon examples are bounded by history, purging and the unseen-asset split

The current training target is 60,000 closed 5-minute candles, about 208.3 days. Scheduled training defaults to every currently discovered eligible instrument in the configured exchange/market/quote-asset scope (`APP_MODEL_TRAINING_MAX_INSTRUMENTS=0`). A positive value is an explicit rotating per-run resource cap; it is not the production default. Historical feature preparation uses a bounded worker pool (four workers by default), and each horizon has a 30,000-row post-split fit ceiling.

Before gaps, label validity, instrument eligibility, the 20% unseen-instrument holdout and the final chronological partitions, the rough upper bound on non-overlapping samples per continuously trading instrument is:

| Horizon | Approximate non-overlapping windows per instrument |
|---|---:|
| 15m | 20,000 |
| 30m | 10,000 |
| 1h | 5,000 |
| 4h | 1,250 |
| 8h | 625 |
| 12h | 416 |
| 18h | 277 |
| 24h | 208 |

These are arithmetic ceilings, not achieved labelled counts. Incomplete trailing outcomes, unresolved gaps, verified inactivity, label class prevalence, per-horizon outcome spacing, instrument holdout, temporal test fractions and any further sampling all reduce the real count. The 30,000-row fit cap applies after chronological purging and does not increase the number of positive labels available for calibration.

The owner reports a 540-instrument USDT Spot universe and more than 82 million stored 5m candles, but that inventory is not proof that all 540 instruments have 60,000 valid, continuous candles or were all eligible in the most recent model run. The exact per-horizon fit/audit/test counts must come from the fresh local `/api/training` report. The oldest 24h horizon is particularly sensitive to listing age, gaps, class support and the 20% held-out asset group.

**Remaining work:** keep the full discovered universe as the default where local resources allow, measure actual per-instrument continuous history and per-horizon natural-prevalence class counts, and use the snapshot multiplier only to densify the pre-split time sample. More instruments and longer history can improve support, but they cannot justify synthetic labels, calibration balancing or relaxed promotion thresholds.

### Finding D — the surge label and expected-return output are now aligned to the paper exit path

The surge head predicts whether +5% was touched before the initial stop at any time during the horizon.

The return head now predicts gross return under the configured paper LONG protective-exit path, not only the final close-to-close return at the horizon boundary. A move that reaches the target early and later retraces is evaluated using the simulated stop/trailing exit rather than its final close alone.

**Working-branch correction:** the labeler now uses the first future candle open as its entry proxy, records a candle-resolution time-to-surge upper bound, and simulates gross LONG return under the current paper stop/trailing/horizon exit path. The regression head and interval residuals train against that strategy-aligned return. Current estimated fees and slippage are deducted separately by the decision engine, avoiding double-counting costs. The same-candle path is intentionally conservative: initial stops are checked before targets, and a new trailing stop can be hit in the same candle under an adverse high-then-low assumption.

On a 5-minute base timeframe this is a coarser OHLC approximation. Same-bar target/stop collisions are resolved stop-first, which is deliberately conservative but can discard genuine surges whose intrabar ordering is unknown. It cannot establish the exact five-second runtime fill, intrabar sequencing, spread crossing, partial fills or gap slippage. Those require tick/trade replay or dedicated paper-fill calibration. The gross-return label is therefore more aligned than horizon-end close regression, but not a claim of exact realised profitability.

### Finding E — terminal direction and first-passage downside are different targets

The production terminal-direction head has a separate later-audit one-vs-rest ECE and per-class fit/audit counts. Directional decisions abstain unless each class has adequate support and its independent reliability audit passes. Surge-only LONG mode is independent of terminal-direction calibration.

The research code now also labels and fits a four-class first-passage head (`UPPER_FIRST`, `LOWER_FIRST`, `NEITHER`, `AMBIGUOUS`). It is compared with the terminal-direction baseline on matched future-time/unseen-asset folds and includes fixed-band LONG protective-path audits. This answers a more relevant LONG-risk question than terminal direction alone, but it remains research-only.

**Remaining work:** inspect the paired walk-forward results on the owner's real data. A useful `P(LOWER_FIRST)` score should be calibrated and consistently associated with worse LONG protective-path outcomes across later periods and held-out instruments. It must not be turned into an automatic SHORT decision.

### Finding F — economic promotion gates exist, but the current data does not satisfy them

The evaluator records metrics at the live 70% surge threshold: selected-signal count, gross LONG protective-path return, selected-signal spread coverage and estimated return after two-sided fees, configured slippage and observed spread. Missing spread is unavailable, never zero.

The current promotion policy requires at least five held-out selected signals, complete point-in-time spread coverage across those selected signals, and strictly positive mean return after costs. The latest documented owner-data run had zero spread coverage for every horizon, so estimated after-cost expectancy was unavailable and no horizon was promoted. This is now an evidence-collection blocker, not a missing promotion rule.

**Remaining change:** collect representative forward-only quotes across the actual training and unseen-instrument universe, then retrain and audit the selected signals. Also report per-instrument/regime net outcomes and robustness to worse fills. Never substitute a candle-range spread proxy or weaken the economic gate.

### Finding G — flow features exist at several resolutions, but coverage is conditional

The current candle feature definition includes base/quote imbalance over 1/3/5/15/60/240/480 bars, flow changes between adjacent windows, positive-flow persistence, quote-volume ratios, trade-count ratios and the sell-absorption candidate. The optional aggTrade provider adds event-derived buyer/seller quote notionals and trade counts when complete aligned observation buckets exist. The historical aggTrade importer adds archive-derived flow observations; its actual symbol/date coverage still needs to be audited on the owner database.

**Remaining change:** run the same grouped ablation with and without `spot_flow` on actual retained data. CVD slope/acceleration, trade-size distribution, large-trade share, seasonal relative-volume baselines and price response per unit of signed flow remain candidates. Accept them only if incremental early-surge and after-cost LONG results repeat across future windows and unseen instruments.

### Finding H — depth capture is safer, but historical coverage and deeper OFI remain open

The optional Binance Spot depth capture now opens the diff stream, buffers events, obtains a REST snapshot, requires an update-ID bridge and applies only contiguous diff ranges. A sequence gap, disconnect or malformed/crossed book invalidates the affected bucket and triggers resynchronisation. The provider exposes top-5/top-10/top-20 quote-notional depth imbalance and sequence-coverage ratios only for complete, sequence-valid buckets. This is stronger than a one-off REST depth snapshot.

The limitation is coverage: depth capture remains an explicit, maximum-ten-symbol, forward-only watchlist. It does not provide broad historical L2 replay. PR #97's all-symbol bookTicker snapshot is best-bid/ask only, not a depth ladder, and is disabled by default.

**Remaining change:** first audit actual depth observation coverage and resynchronisation rates. Then test OFI, microprice, depth slope/depletion/replenishment and order-size impact using sequence-valid history. Do not interpret displayed depth as guaranteed executable liquidity.

## 4. What might actually precede an upward surge?

There is no single indicator that reliably says “a surge is about to happen”. The strongest candidates are conditional combinations. The following are testable hypotheses, not approved trading rules.

### 4.1 Early accumulation / pre-breakout watch state

Potential evidence to investigate:

- Price has spent time in a relatively compressed range and is not already far above its recent value.
- Downside attempts stop making progress; lows are held or reclaimed.
- Aggressive sell flow weakens or price stops falling despite persistent selling, suggesting that sell pressure may be getting absorbed.
- Taker-buy quote imbalance then turns positive and strengthens across short windows, rather than flashing positive for one candle.
- Participation begins increasing relative to that instrument's own time-of-day baseline.
- The instrument starts outperforming BTC/ETH or the broader tracked universe.

This is the phase most relevant to entering before a visible breakout. It is also the phase with the most ambiguous evidence: compressed price action can resolve either way, and apparent absorption can persist for a long time. The model must measure whether these states actually precede target hits more often than comparable control periods.

### 4.2 Confirmed breakout / continuation state

A more confirmed, but potentially later, signal is a combination of:

- A close above a rolling local resistance/high, with the break large enough relative to recent volatility to be meaningful.
- Positive taker-buy quote imbalance persisting across several windows.
- Relative quote-volume and trade-count expansion.
- A candle closing toward the top of its range, with limited upper-wick rejection.
- Price responding positively to signed buy flow rather than repeatedly stalling.
- A tight, usable spread and sufficient ask-side depth/liquidity for the intended paper order.
- Supportive BTC/ETH context and broad participation, or demonstrable relative strength when the wider market is flat.

The important confirmation is not “the candle is green”. It is that price is moving through a meaningful structure level with real executed participation and acceptable liquidity.

### 4.3 Exhaustion / late-entry warning

Avoid interpreting these as bullish confirmation by themselves:

- Price has already travelled a large distance relative to its ATR or recent range.
- Buy imbalance remains high but price stops making progress, closes with repeated upper wicks or fails several resistance tests.
- Quote volume rises while price impact per unit of buying falls.
- Volatility and spread expand together.
- The instrument underperforms the market while its price is still rising.
- Derivatives positioning becomes crowded in the same direction.

Strong taker-buy flow with no upside price response can indicate passive supply absorbing aggressive buyers. It is not automatically accumulation. Conversely, heavy selling with little further downside and improving bid support can indicate sell-pressure absorption. These relationships need the price response and subsequent path, not just the signed-flow value.

### 4.4 Downside / bearish-risk state

A plausible bearish-risk combination is:

- Persistent negative taker-buy imbalance (net aggressive selling) and a falling CVD slope.
- A support/range-low break that closes near the candle low.
- Increasing downside semivariance or range expansion.
- Rising spread, declining bid depth or negative OFI when a valid local book is available.
- Weak relative performance versus BTC/ETH and deteriorating market breadth.
- A price decline confirmed by spot flow rather than being only a derivatives mark/basis dislocation.

This should first inform a downside-risk estimate and help avoid poor LONG entries. A true SHORT model requires an independently defined downside-event target, independently calibrated direction probabilities and a venue/product that explicitly supports short exposure. No short execution is part of this research phase.

### 4.5 Short squeeze is an upward-surge scenario, not a short signal

Crowded short positioning can contribute to an upward squeeze only when combined with evidence of upward spot demand, price reversal/breakout and liquidity conditions that can force short covering. Negative funding or open-interest growth alone is not a reliable upward signal. Open interest always has both long and short sides.

## 5. Feature programme — ranked by value and data readiness

### Priority 0 — improve use of existing candle data

| Family | Candidate features | Why it matters | Current status |
|---|---|---|---|
| Multi-window price structure | Returns, range position, prior-resistance distance, compression, candle body/wick/close location and 5/15/30/60/240/480-bar volatility/price context | Distinguishes early strength, confirmed breakout and exhaustion | Implemented by market-feature definition v8 and retained in v9; predictive lift remains to be demonstrated |
| Executed flow | Kline taker base/quote imbalance, optional aggTrade buyer/seller quote flow, acceleration/persistence and sell-absorption proxy | Measures who crosses the spread and whether pressure moves price | Implemented in candle and optional Spot-flow providers; actual history coverage varies by instrument/time |
| Liquidity and depth | Best-bid/ask spread, top-of-book imbalance, top-5/10/20 depth notionals and sequence coverage | Discounts expensive/thin entries and measures displayed liquidity | Optional forward-only bookTicker/depth observations; broad quote snapshots are disabled by default; no historical quote/depth reconstruction |
| Participation shock | Quote-volume participation, trade-count ratio, trade-size distribution and time-of-day relative volume | Separates meaningful participation from a thin wick or ordinary activity | Quote-volume/trade-count basics exist; robust seasonal baseline and trade-size distributions remain open |
| Volatility state | Multi-window realised volatility and compression/expansion context | Measures move potential and risk without pretending volatility alone predicts direction | Implemented through 480 bars; semivariance, percentiles and jump scores remain open |
| Cross-asset context | BTC/ETH lagged returns, breadth, relative strength and residual return after market beta | Tests whether a coin moves on idiosyncratic demand or simply follows the market | Not yet a built-in production feature family; cross-venue research features remain offline/research-only |

These can be derived from the stored candles without introducing a new external data provider. The key work is correct causal definitions, feature versioning and an ablation report—not simply adding a large indicator library.

### Priority 1 — improve coverage and the information extracted from captured flow/depth

The collectors now exist but are optional and their actual data coverage is not established by source code alone:

- Measure instrument-by-time quote coverage from the broad bookTicker snapshots; keep capture disabled until the index build, disk and backup review are complete.
- Measure sequence-valid depth coverage, snapshot resynchronisation and gaps for the explicit ten-symbol watchlist.
- Then test depth-weighted OFI, microprice deviation, add/cancel/trade rates, depth depletion/replenishment and order-size impact where the event history supports them.
- Add CVD acceleration, trade-size distribution and flow price-impact only where complete timestamped aggTrade history exists.
- Treat spread/depth as market-quality and cost evidence as well as candidate predictors; do not confuse displayed depth with executable liquidity.

### Priority 2 — derivatives positioning as context

Only after the Spot baseline is measured, investigate public futures context such as open-interest change, funding, spot-perpetual basis, taker imbalance and liquidation bursts. Preserve exact contract, source and event-time semantics. These are not standalone LONG/SHORT signals, and they do not authorise futures execution.

### Priority 3 — slower or external context

On-chain, options, news, social, token unlock and macro features should come later. They are more useful for selected longer horizons and event context than for an unproven 5-minute entry edge. Each provider requires historical point-in-time values, first-seen timestamps, revision history, reliability checks and a measured incremental improvement before it is accepted.

## 6. Model architecture — what to test next

### Keep the current linear model as the benchmark

The current custom regularised linear model is valuable because it is deterministic, CPU-light and relatively interpretable. It should remain the baseline that every challenger must beat.

### Add challengers one at a time

1. A stronger regularised statistical baseline (for example Elastic Net / logistic and a generalised additive model) to capture stable nonlinear feature effects without a large model.
2. One tightly constrained tree-based challenger, such as a shallow boosted-tree model, only after the baseline dataset and validation are sound.
3. Regime-conditioned models or expert groups only if grouped ablations show that different market states genuinely need different relationships.
4. Sequence/deep models only if archived event-level data is available and simpler models establish a meaningful ceiling.

A model family is not better because it is more complex. A 2026 Binance-minute study used more than 3.4 million observations across six major coins and found that microstructure variables contained weak information, but its boosted model overfit under purged walk-forward evaluation and tested strategies did not survive realistic exchange fees. It also found limited transfer between different cryptoassets. Its target was a five-minute forward return, not this system's +5%-before-stop event, so treat it as a cautionary comparison rather than a direct performance estimate: https://doi.org/10.3389/fbloc.2026.1811716

### Separate the output heads and their acceptance evidence

Recommended model outputs per instrument/horizon:

- Upward +5%-before-stop probability.
- Downside barrier/event probability.
- Positive / neutral / negative terminal direction probabilities.
- Expected net return under the actual LONG paper exit policy.
- Expected MFE and MAE or their calibrated quantiles.
- Time-to-target / probability of target being reached within sub-windows.
- Uncertainty and data-quality/feature-availability state.

Each head needs its own calibration and held-out diagnostics. An upward-surge model can be ready while directional or downside outputs remain experimental. Do not expose one shared calibrated flag as proof that every output is calibrated.

A SHORT research model should have a clear downside barrier/exit definition. Until independently promoted, use it only as a bearish-risk warning that can veto or reduce LONG conviction.

### Meta-models need honest out-of-fold inputs

If specialist models for price, flow, volatility, cross-market context or order-book state are later combined, the meta-model must train only on time-ordered out-of-fold forecasts from experts that did not see the same target rows. In-sample expert predictions would make a stacked model look better than it is.

## 7. Required experiment design: prove which features matter

The next meaningful output should be a repeatable experiment report, per horizon. It should not be a dashboard of feature weights alone.

### 7.1 Baseline and ablations

For every configured horizon, train and evaluate the same temporal partitions for:

1. Current base features only.
2. Base + existing base/quote flow features.
3. Base + multi-window price structure.
4. Base + participation and seasonality features.
5. Base + multi-window volatility features.
6. Base + cross-asset context.
7. The best supported combinations and selected interactions.

A feature family is accepted only when it adds incremental out-of-sample value beyond the base model, not because it has a large coefficient or SHAP value in one fitted model.

### 7.2 Validation splits

Maintain purged chronological validation. Improve the evaluation design so two distinct questions are measured separately:

- **Future-time generalisation:** later unseen time periods on instruments that were available during training.
- **Unseen-instrument generalisation:** instruments excluded from fitting and calibration.

Then report their joint performance as an additional stress test. Also break results down by instrument, liquidity tier, quote asset, volatility regime and broad market direction.

Use several rolling walk-forward windows spanning different market states and preserve a final untouched period. Maintain an experiment registry of every attempted family, parameter set and model. Use selection-bias controls such as Probability of Backtest Overfitting / combinatorially symmetric cross-validation and Deflated Sharpe Ratio where strategy selection is performed.

### 7.3 Predictive and calibration metrics

At minimum report:

- Positive surge prevalence and positive/negative counts.
- Early-surge prevalence, share of successful surges reached within the first third of the horizon, and median time-to-surge.
- PR-AUC, precision, recall and false-positive rate.
- Precision/recall and coverage at the actual 0.70 surge-entry threshold, plus a threshold curve.
- Brier score, Brier skill versus a prior calculated on training data, log loss and calibration reliability bins.
- Top-probability bucket hit rate and realised outcomes.
- Metrics by horizon, instrument, regime and liquidity tier.
- Confidence intervals or uncertainty around the estimates.

Do not use an artificially balanced calibration/test set. The live universe has the natural event prevalence, and calibrated probabilities must represent that prevalence.

### 7.4 Economic and entry-timing metrics

Replay the exact paper policy, using historically plausible entry timing and costs:

- Net expectancy per entry and distribution of net returns.
- Share of entries that reach the +5% target before stop.
- MFE, MAE and time-to-target.
- Return captured after the entry (not movement that happened before it).
- Profit factor, drawdown, turnover and holding time.
- Fees, bid/ask spread, slippage, latency and price impact.
- Sensitivity to worse fills and missed/partial entries.
- Results for the pre-breakout watch state versus confirmed-breakout entries.

This directly tests “get in with low and sell high”. Optimising only surge recall could create many late or uneconomic entries. The held-out diagnostics now also report the fraction of selected surge-threshold signals whose realised outcome was an early surge. This is a diagnostic of the existing signal, not an early-surge model precision score. The next modelling step should predict the early target directly and compare its incremental value on identical purged chronological partitions.

### 7.5 Feature diagnostics

For each feature and family:

- Report missingness, data coverage, distribution and staleness.
- Check redundancy/correlation with existing features.
- Run grouped ablation and held-out permutation tests.
- Track sign/importance stability across time windows and assets.
- Check monotonic or conditional relationships only where justified by data.
- Record the exact feature definition/version, units, source and prediction-time availability.

SHAP and fitted coefficients are diagnostics—not causal proof and not sufficient for feature acceptance.

## 8. Changes required before trusting a SHORT probability

The production terminal-direction label still measures the horizon-end close relative to a deadband; it does not directly measure a material downside move occurring before a recovery. The research system now has the more relevant four-class first-passage target: `UPPER_FIRST`, `LOWER_FIRST`, `NEITHER` and `AMBIGUOUS`. It has a research classifier, repeated future-time/unseen-asset folds, a matched terminal-direction comparator and held-out LONG protective-path risk-band diagnostics.

The next requirement is empirical, not another label: demonstrate that calibrated `P(LOWER_FIRST)` is reliable and that higher score bands consistently correspond to worse LONG protective-path returns on future periods and instruments not used for fitting/calibration. Inspect the paired barrier-vs-terminal metrics and the fixed-band gross/after-cost results. Insufficient class or spread support is a valid research outcome. The head remains metrics-only and cannot be used for routing.

On Binance Spot, actual short selling is unsupported. A downside estimate may eventually warn against a LONG; it does not authorise a SHORT order. Any later short strategy would require a separate supported product/venue, explicit borrow/funding/fees, a short-specific protective path and a separately reviewed paper implementation.

## 9. Recommended implementation sequence

| Stage | Work | Acceptance evidence |
|---|---|---|
| 0 — Local data and storage readiness | Fast-forward main, let the observation indexes build, verify index/query readiness and audit existing candle/flow/quote coverage without reimporting history | Read-only per-symbol/timeframe coverage and successful runtime/reconciliation check; no local database replacement |
| 1 — Representative quote evidence | After HDD/backup review, enable the opt-in broad bookTicker snapshots and accumulate point-in-time quotes across fit and held-out instruments | Complete selected-signal spread coverage on genuinely later observations; missing quotes remain missing |
| 2 — Re-establish baseline model evidence | Train with surge label v4, feature schema v3, market-feature definition v9, calibration v3 and outcome sampling v5; inspect per-horizon natural-prevalence fit/audit/test support | Reproducible candidate summary with calibration, Brier skill, selected-signal count, complete spread coverage and positive after-cost return |
| 3 — Explain weak horizons | Use the per-horizon diagnostics and existing grouped ablations to isolate rare-event support, direction calibration and feature-family weaknesses | Identical purged partitions, rolling future windows, unseen-instrument groups and untouched final test |
| 4 — Constrained nonlinear challenger | Compare a regularised GAM/Elastic-Net challenger first, then at most one shallow tree-based challenger against the linear baseline | Better calibrated early-surge ranking and after-cost LONG outcomes on identical folds, not just higher in-sample accuracy |
| 5 — Downside-risk validation | Evaluate the first-passage `P(LOWER_FIRST)` head against terminal `P(down)`, including ordered risk bands | Repeatable held-out improvement across future windows and asset groups; remains a LONG-risk warning only |
| 6 — Paper validation and iterative improvement | Monitor the live paper runtime while improving data coverage, model evidence and provenance | Reconciliation and risk health; unchanged promotion gates; a 72-hour soak is optional release evidence, not a development gate |

At every stage, keep the five-primary-module architecture. Feature collection/definitions belong in MARKET INTELLIGENCE; inference and proposal logic in AI PREDICTION & DECISION-MAKING; training, calibration and promotion in LEARNING & APPLICATION. Do not create separate production scripts per feature expert.

**Current roadmap position (17 December 2026): Stage 6 — Paper validation and iterative improvement, in progress.** PR #111 corrects locked/crossed quote validity and versions the market feature contract as v9; this protects future spread-coverage and after-cost evidence from zero-spread locked-book records. PR #90 preserved the owner-PC data audit, PR #96 added per-horizon decision diagnostics, PR #97 added disabled-by-default broad quote snapshots, and PR #98 added indexed observation reads. The last documented owner-data training run registered eight candidates and promoted none; candidate fallback is experimental paper inference and does not satisfy production promotion. The 72-hour soak is optional. The immediate engineering sequence is to verify the owner's local index build, paper runtime and reconciliation; review HDD capacity/backup policy; then decide whether to enable forward-only quote capture. After representative quote coverage accumulates, retrain and run the existing early-surge/feature-family and first-passage studies. PRs #97/#98 did not receive an automated test run because GitHub Actions could not assign runners (runner_id=0, zero steps); no CI pass is claimed.

## 10. What this audit cannot yet conclude

The source audit can establish feature definitions, time cutoffs, labels, splits, calibration and promotion gates, but it cannot establish empirical predictive value without the owner's local observations and a fresh training run.

The owner's four SQLite stores are on an HDD and were not opened in this session. The 15 December training status is the latest documented owner report; no later model report or post-merge runtime/API snapshot has been supplied. No new per-feature ablation, barrier walk-forward, quote-coverage audit or paper-fill replay was run here. GitHub cannot provide the private local observation values or the runtime's `.env`.

The next empirical step is a **read-only local data audit** after syncing main and allowing the additive observation indexes to build. Do not move, delete, rebuild, reimport or overwrite the four SQLite stores. Keep TRADING_MODE=paper, LIVE_TRADING_ENABLED=false and the loopback dashboard setting unchanged. Review storage before enabling quote snapshots. The ablation and barrier research flags remain disabled by default; enable them only for a bounded controlled run and restore them to false afterwards.

## 11. Research references

1. Pindza (2026), *Microstructure alpha: hierarchical learning and cross-asset transfer in cryptocurrency markets*, Frontiers in Blockchain. https://doi.org/10.3389/fbloc.2026.1811716
2. Xue and Zhou (November 2026), *Diagnostic expectations and cryptocurrency returns*, Journal of Economic Dynamics and Control. Their study of 319 Binance USDT pairs reports short-horizon negative return predictability: past one-hour returns forecast subsequent one- to four-hour returns negatively for most coins, including BTC and ETH. This is important evidence against assuming that positive recent momentum always continues. The target and identification strategy differ from this project's +5%-before-stop event. https://doi.org/10.1016/j.jedc.2026.105416
3. Wen, Bouri, Xu and Zhao (2022), *Intraday return predictability in the cryptocurrency markets: Momentum, reversal, or both*, The North American Journal of Economics and Finance. https://doi.org/10.1016/j.najef.2022.101733
4. Binance Spot WebSocket Streams — kline/trade/depth event definitions and local order-book reconstruction requirements. https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md
5. Bailey et al. (2017), *The Probability of Backtest Overfitting*. https://doi.org/10.21314/JCF.2016.322
6. Bailey and López de Prado (2014), *The Deflated Sharpe Ratio*. https://doi.org/10.3905/jpm.2014.40.5.094

**Important interpretation:** these papers inform hypotheses and evaluation design. They do not establish a profitable signal, an expected return, or a guarantee that any feature will work in this system.


## 12. Next milestone — run grouped feature ablations on owner history

The current opt-in runner compares feature families on identical purged chronological partitions. The fixed-split study includes six general-surge comparisons (baseline, price structure, Spot flow, Spot depth, volatility and all supported families), six matching early-surge comparisons, and one four-class first-passage head: up to 13 fits per selected horizon.

A separate repeated barrier walk-forward adds nine fits (three future-time windows crossed with three unseen-instrument groups). The matched terminal-direction comparator adds nine more fits on the same folds. The full opt-in workload can therefore reach 31 fits per selected horizon. These studies are metrics-only; no research model is registered, promoted, routed into production inference or used to create paper orders.

For a bounded local experiment, temporarily set `APP_MODEL_FEATURE_ABLATION_ENABLED=true` and `APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS=1`. Keep `APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED=false` and `APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION=false` for the first fixed-split run. The more expensive switches require feature ablation and add nine plus nine fits respectively. Capture the complete `feature_ablation_results` payload with code commit, training ID, horizon, feature availability, sample counts, natural prevalence, calibration diagnostics, held-out metrics and spread coverage. Restore every research switch to `false` after collecting the report.

A feature family should advance only if its improvement is repeatable across rolling future-time folds, unseen instruments and regimes, and is supported by sufficient after-cost opportunity count and spread/fill coverage. A research result is not a promotion decision or profitability claim.

## 13. Five-minute base-timeframe transition

The active development configuration selects `APP_TIMEFRAME=5m` rather than 1m. The default shortest forecast horizon changes from 5m to 15m so the event outcome includes three future bars. This avoids making the shortest production head depend on only one OHLC candle; a same-bar +5% target / -6% initial stop collision still resolves conservatively stop-first. A 5m forecast horizon remains available for explicitly configured research, but it is not the default.

The 60,000-bar target now spans about 208.3 calendar days, while 1,000 live bars span about 3.47 days. The 480-bar feature lookback spans 40 hours; the 240/480-bar families span 20/40 hours. These are bar-based features, so their wall-clock meanings change with the configured timeframe. The scheduled-training fingerprint and model artifact now include the timeframe. A model trained on 1m cannot be loaded or routed for 5m features; every horizon must be trained and promoted independently on the 5m series.

The old 1m database rows are retained as a separate timeframe series. No candle conversion or deletion is performed. A 5m bootstrap progress marker is new and starts independently; the historical owner-PC report of 6/540 progress on the 1m bootstrap is not progress against the 5m target. The public 5m series must be downloaded, checked for gaps/inactivity and trained before the surge router can become ready.

For execution, do not wait for the next 5m close to protect an open paper position. The existing fresh live ticker checks, five-second protective-exit monitor and independent risk gate remain the execution layer. A future research milestone can test a separate 1m/tick confirmation layer for entry timing, but it must be archived and evaluated point-in-time rather than mixed into a model trained on 5m-only inputs.


## 14. Early-entry target and first held-out diagnostics

The merged early-entry research implementation adds an early-surge outcome as a derived property of the existing `OutcomeLabel`. A successful surge is early when `time_to_surge_seconds <= horizon_seconds / 3`. The existing `time_to_surge_seconds` is deliberately a conservative candle-resolution upper bound, not an invented intrabar timestamp. For a 15-minute horizon on 5-minute candles, a target reached in the first completed future candle counts as early; reaching it in the second or third does not.

The held-out evaluator now reports:

- `early_surge_positive_count` and `early_surge_prevalence` across all test examples.
- `early_surge_fraction_of_surges`, the fraction of successful surge labels that were early.
- `median_time_to_surge_seconds` across successful surge outcomes.
- `strategy_early_surge_count` and `strategy_early_surge_precision` for forecasts selected by the existing surge-probability threshold. This is the share of selected signals whose realised outcome was early; it is not precision from a separately trained early-surge head.

These diagnostics are persisted in model candidate metrics, exposed by the model registry endpoint and included in grouped feature-ablation results. They are descriptive only and do not affect model routing, order proposals, promotion gates or paper execution.

Tests cover early first-third hits, late hits, stop-before-target paths and the held-out diagnostic calculations. The next research increment is to run this measurement on the owner's 5-minute data, then decide whether a separately calibrated early-surge prediction head is justified. Do not train or promote a second head solely because the new label exists.


## 15. Research-only early-surge classifier and feature-family ablations

The early-surge research head is a small regularised linear classifier for the derived first-third-of-horizon target. It runs only inside the existing opt-in grouped feature-ablation study, using the exact same purged chronological train/validation/test split as the general upward-surge feature comparisons. The initial baseline experiment is retained as `early_surge_research_head`; the runner now adds separate early-target comparisons for `price_structure`, `spot_flow`, `spot_depth`, `volatility`, and all supported market-feature families together.

Each experiment follows the same temporal discipline:

- Feature normalisation and binary classifier weights are fitted on training rows only.
- Training, calibration-fit, calibration-audit and test rows retain their natural event prevalence; there is no class balancing or resampling.
- Probability temperature is selected on the earlier, purged validation-fit subset.
- Calibration reliability is audited on the later, untouched validation rows.
- Brier score/skill, log loss, average precision, precision/recall at 0.70 and selected-signal gross/estimated after-cost diagnostics are calculated only on the untouched test partition.
- Each report identifies its included feature families and partition counts. A requested family with no available training inputs is explicitly reported as `skipped_no_features`, not substituted with another feature set.

The result entries appear separately in `feature_ablation_results` as `early_surge_research_head`, `early_surge_price_structure`, `early_surge_spot_flow`, `early_surge_spot_depth`, `early_surge_volatility` and `early_surge_all_market_features`. These are metrics-only experiments: they create no artifact, are not registered or promoted, do not modify the production forecast contract and are never read by the router or decision engine. A low, missing or uncalibrated result is useful evidence; do not relax sample or calibration requirements to force a pass.

The fixed-split grouped study now contains 13 fits per selected horizon: six general upward-surge feature comparisons, six early-surge feature comparisons, and one four-class first-passage research head. The optional repeated barrier study adds nine fits, and its optional matched terminal-direction baseline adds another nine; the full controlled workload therefore reaches at most 31 fits per selected horizon. The runner remains disabled by default and is bounded by `APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS`.

The next evidence gate remains a fresh owner-PC run on the actual 5-minute dataset. Compare early-target fit/audit/test class counts, calibration status and ECE, held-out AP/Brier skill/log loss, selected early-signal count, spread coverage and after-cost return together. Retain a feature family only when it improves held-out early-entry quality consistently across future periods and unseen instruments, not because its coefficients or a single split appear promising. No variant becomes a production candidate without additional multi-fold evidence and all existing independent promotion gates.


## 16. Independent downside-before-upside research label

The present three-class direction head is trained from the terminal close return. A negative terminal return does not establish that a tradable downside move occurred before a rebound; likewise, an eventual positive close does not show whether a downside barrier was hit first. Its LONG-strategy expected-return head must not be reused as SHORT-strategy expectancy.

The merged first-passage research implementation adds a research-only label with four states: `UPPER_FIRST`, `LOWER_FIRST`, `NEITHER` and `AMBIGUOUS`. It uses next-candle-open entry, configurable +5% / -6% default barriers, timestamps a subsequent candle gap at that candle open relative to entry, and explicitly marks one-candle touches of both barriers as ambiguous. The batch labeler is chronological, validates data gaps and omits only incomplete trailing horizons.

This is label infrastructure only. It does not change production direction outputs, surge-label v4, model routing, SHORT decisions or execution. It is not a model-performance result. The next step is a research-only calibrated model and held-out comparison against terminal-return direction, with separate treatment for neutral/no-barrier and ambiguous paths. Use downside probability as a Spot LONG-risk warning until an independently costed and supported short strategy exists.


## 17. Four-class first-passage research classifier

The merged research implementation builds a four-output regularised softmax classifier over the first-passage outcomes added in PR #49. It runs only inside the existing opt-in feature-ablation study and returns metrics only.

The experiment:
- Attaches the barrier outcome to each historical example only when the feature-ablation flag is enabled; ordinary model training does not compute or carry the extra label.
- Uses the existing purged chronological train/validation/test partition.
- Fits feature scaling and model weights on training rows only, preserving the natural class distribution.
- Chooses one softmax temperature on an earlier validation subset after purging outcomes that extend into the later validation audit.
- Audits one-vs-rest reliability independently for all four classes on later validation rows. Calibration is marked failed when any class is below the configured minimum sample count or any class ECE exceeds the configured limit.
- Reports untouched-test multiclass Brier score/skill, log loss, accuracy, macro recall, confusion matrix, and class-wise Brier, precision, recall and average precision. `LOWER_FIRST` precision/recall/AP are made explicit for downside-risk analysis.

If any training class is absent, the experiment returns `insufficient_training_class_variation`. If any class is absent from the calibration fit or audit, the result remains `uncalibrated_research_only`. It does not merge `NEITHER` or `AMBIGUOUS` into either direction and it does not infer an intrabar order.

The result is appended as `directional_barrier_research_head` in `feature_ablation_results`. It creates no artifact, registry row, production forecast, SHORT proposal or decision-engine input. A `LOWER_FIRST` probability may eventually be investigated as a Spot LONG-risk warning, but this implementation does not create a SHORT strategy or prove profitable downside trades.

The opt-in workflow now runs six general-surge feature comparisons, six early-surge feature comparisons and one four-class directional barrier head: up to 13 small linear fits per selected horizon. It remains disabled by default and is bounded by `APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS`.


## 18. Expanding-window and unseen-instrument validation

The merged research evaluator crosses three expanding chronological test windows with three deterministic, balanced instrument groups. Every instrument group is held out in every future test window, so each market is evaluated on later observations while excluded from that fold's training and validation sets. The result is nine fits per selected horizon.

Each fold:
- Uses only non-held-out instruments for fit and validation, and only its held-out group for test.
- Expands the training window by one test-window interval for each later time fold.
- Uses chronological validation and test windows that advance without overlap.
- Purges training outcomes ending at or beyond validation start, and validation outcomes ending at or beyond test start.
- Reports held-out instrument identities, counts, boundaries and purged rows.
- Fits feature scaling/weights on training only, selects temperature on an earlier purged validation slice, and requires class coverage/reliability in the later validation audit.

Only calibrated folds contribute to aggregate metrics. The report retains all fold-level failures/abstentions, provides a pooled confusion matrix and class counts, and reports unweighted means across calibrated folds for multiclass Brier/skill, log loss, accuracy, macro recall and class-wise precision/recall/AP/Brier. LOWER_FIRST average precision is included explicitly. The per-fold training set is evenly thinned per instrument to a maximum of 4,000 rows by default; validation and test rows are not sampled or class-balanced.

The scheduled application exposes this as a separate opt-in setting, APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED=true, and it requires APP_MODEL_FEATURE_ABLATION_ENABLED=true. It is disabled by default. Three time folds × three instrument groups adds nine additional linear fits per selected horizon; the 13 fixed-split fits plus those nine folds can therefore reach 22 fits per horizon. Begin with one horizon and the default 3×3 setting. Insufficient asset count, missing class coverage or failed calibration must remain visible as an uncalibrated result rather than being fixed by lowering thresholds.

This is evidence infrastructure, not a production strategy. It does not register a model, promote an artifact, feed inference, authorize a SHORT, or establish profitability. A LOWER_FIRST probability may be evaluated later as a Spot LONG-risk warning, after multi-period and multi-asset results are stable.

## 19. Matched first-passage vs terminal-direction baseline

The merged research evaluator adds a paired terminal-direction baseline inside each calibrated first-passage walk-forward fold. It trains the existing regularised terminal-direction model on the same capped training rows and scores its calibrated P(down) against the exact same held-out LOWER_FIRST labels used by the four-class barrier head.

The comparison is evaluated only when the barrier fold is calibrated and the existing terminal-direction artifact independently passes its own direction calibration checks. A failed direction audit is reported as uncalibrated_terminal_direction_baseline and is excluded from the paired aggregate; it is not silently filled with a raw/uncalibrated probability.

Each completed paired fold reports baseline LOWER_FIRST average precision, Brier score, Brier skill against the training-fold LOWER_FIRST prior, log loss, mean P(down), and native three-class directional Brier/calibration audit counts. It also reports barrier-minus-baseline AP and Brier deltas on identical observations. Positive AP delta and negative Brier delta favour the first-passage head; neither metric is a strategy return.

The walk-forward aggregate separately reports the number of successfully calibrated paired folds and means for the terminal baseline metrics and paired deltas. Fold-level calibration failures remain visible. This distinguishes three questions: whether terminal close direction predicts a downside-first path at all, whether the explicit barrier target improves ranking/calibration of that path, and whether either probability has usable value as a LONG-risk warning after later cost-sensitive strategy testing.

The matched comparison is gated by APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION=true. It requires APP_MODEL_FEATURE_ABLATION_ENABLED=true and APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED=true. It adds nine terminal-direction candidate fits on top of the nine barrier fits; with the 13 fixed-split fits, the opt-in maximum becomes 31 fits per horizon. It creates no model registry entry or deployed artifact and never enters production inference or decision policy. The default remains disabled.

## 20. Paired comparator consistency across time and asset groups

The merged research implementation adds a descriptive stability layer to the matched `P(LOWER_FIRST)` vs terminal `P(down)` comparison. For the successfully calibrated paired folds it reports mean, median, minimum and maximum of the AP and Brier deltas, plus counts of folds where the barrier model is better, terminal direction is better, or they tie. It also provides marginal summaries by expanding time window and by held-out instrument group.

Interpretation remains descriptive. The nine crossed folds are not independent draws: expanding training windows share historical rows, and the same asset groups recur in later time windows. The report therefore does not compute a naive standard error, bootstrap confidence interval or p-value from the nine cells. Use the per-window/per-group consistency to spot unstable effects; do not convert it into an inferential claim. A future inferential design must explicitly account for repeated instruments, overlapping training histories and time/regime blocks.

When the comparator is disabled, `paired_comparison_consistency.paired_fold_count` is zero and the descriptive delta groups are empty. When enabled, only folds where both classifiers independently calibrate contribute. Fold-level abstentions and raw metrics remain visible.

## 21. Held-out LONG protective-path audit by first-passage downside probability

The `directional_barrier_research_head` now reports a second, strategy-oriented diagnostic on the untouched test partition, but only when the four-class head passes validation calibration. It sorts no thresholds and creates no trading rule. Instead, it assigns calibrated `P(LOWER_FIRST)` to fixed 20-percentage-point bands: [0.0,0.2), [0.2,0.4), [0.4,0.6), [0.6,0.8), and [0.8,1.0].

Within each band it reports sample count, mean predicted probability, observed LOWER_FIRST count/prevalence, and outcomes from the existing simulated LONG protective path (`stop-loss`, `trailing-stop`, `horizon-expiry`). Strategy gross mean/positive rate, mean maximum adverse/favourable excursion and exit-reason counts show whether a high downside-first score aligns with weaker LONG outcomes. Rows without a strategy return stay in probability/prevalence counts but are excluded from strategy return means.

After-cost mean/positive rate subtracts the configured round-trip fees and slippage plus point-in-time spread. It is calculated only for rows whose spread is present, finite and non-negative; missing spread is not imputed. Each band reports spread coverage so a small cost-covered sample cannot be mistaken for the whole test population. These are per-fold held-out diagnostics and should be examined across all nine folds, time windows and asset groups.

This audit directly addresses whether `P(LOWER_FIRST)` can help avoid poor LONG entries. It does not assume that the downside-first target is a short opportunity, does not select an exclusion threshold, and does not modify the production LONG decision policy. A useful signal must show consistent deterioration in LONG protective-path outcomes in higher-risk bands across real 5-minute data, assets and regimes, with adequate spread coverage and cost-adjusted returns.

## 22. Pooled LONG-risk bands across calibrated walk-forward folds

The walk-forward aggregate now includes `aggregate_calibrated_fold_metrics.test_lower_first_long_risk_audit` in addition to retaining the per-fold `test_lower_first_long_risk_audit`. It pools the five fixed score bands over all folds whose barrier head passed calibration and whose band audit completed. It reports total test support, the number of contributing fold audits, and fold contribution for each band.

Aggregation uses the denominator matching each statistic: mean predicted probability, observed LOWER_FIRST prevalence and maximum adverse/favourable excursion are weighted by test-row count; gross LONG protective-path mean and positive rate use rows with a simulated strategy outcome; after-cost mean and positive rate use only strategy outcomes with an observed spread. Exact positive counts are carried from each fold rather than reconstructed from rounded rates. Exit-reason counts are summed. Spread coverage is shown relative to both strategy-outcome rows and all held-out test rows.

Uncalibrated/missing fold audits are excluded and counted explicitly. Missing strategy returns and missing spreads are not imputed. The pooled report is a descriptive roll-up of the same held-out observations already used in the nine folds; it is not a new independent test, does not justify a threshold, and does not replace inspecting each time window and asset group separately.

## 23. LONG-risk band stability by future window and held-out asset group

The walk-forward aggregate now retains the pooled five-band `P(LOWER_FIRST)` LONG protective-path audit at three levels: across all calibrated folds, separately for each expanding future-time window, and separately for each held-out instrument group. The time-window and asset-group views are marginal breakdowns of the same nine-fold test observations; they are not independent datasets and should not be added together.

Each subgroup reports its contributing fold count and support-aware five-band audit. It also compares the pre-defined lowest band ([0.0,0.2)) with the highest band ([0.8,1.0]) by reporting high-minus-low observed LOWER_FIRST prevalence, LONG gross protective-path mean return, and estimated after-cost mean return. A positive prevalence delta means the high score band contains more downside-first events; a negative return delta means its LONG protective-path outcome is worse.

If either extreme band has no rows, or if strategy/spread observations are unavailable, the corresponding contrast remains `null` and the subgroup reports insufficient support. No score threshold is selected, no missing spread/return is imputed, and no confidence interval or significance claim is produced. These grouped summaries are intended to reveal whether a pooled relationship is concentrated in a single future window or a handful of asset groups before any further modelling or policy discussion.


## 24. Ordered risk-band consistency across the five fixed bins

The walk-forward risk audit now reports whether the relationship is directionally consistent across all five fixed `P(LOWER_FIRST)` probability bands, not just between the lowest and highest bands. It evaluates three metrics separately:

- Observed LOWER_FIRST prevalence should be non-decreasing as the predicted-risk band rises.
- Mean LONG protective-path gross return should be non-increasing.
- Mean after-cost LONG protective-path return should be non-increasing, using only spread-covered strategy outcomes.

For each metric the report includes available band values and sample support, all ordered comparisons between available bands, adjacent-band comparisons (only when bins are consecutive), agreement counts/rates and strict monotonic comparison counts. If fewer than three bands contain the metric, that metric is marked `insufficient_band_support`; if some metrics are available and others are not, the overall result is `partially_available`. Missing bands are not interpolated.

The same diagnostic is included in the overall pooled report and each marginal time-window/held-out-asset report. These are descriptive shape checks over the existing crossed folds, not independent samples, statistical tests, confidence intervals or proof that a score threshold improves trading. A monotonic pattern should be examined alongside class calibration, per-band support, spread coverage, time-window consistency and the LONG protective-path results.


## 25. Spot flow sell-absorption candidate (introduced in v7; retained in v8)

PR #58 adds a point-in-time `spot_flow.microstructure_sell_absorption_score_{3,5,15,60}_bars` to the existing `SpotMicrostructureFeatureProvider`. It uses data already captured by the Binance Spot `aggTrade` stream; it does not require a new feed or live-trading path.

For each completed window, let `sell_pressure` be the positive part of seller quote notional minus buyer quote notional, divided by total aggressive quote notional. Let `downside_move` be the positive part of first-candle open minus last-candle close, divided by first-candle open. The bounded score is `sell_pressure² / (sell_pressure + downside_move)`, or zero if the denominator is zero. It is therefore larger when net aggressive selling is substantial relative to the measured downside price response.

The score is intentionally conservative about missing evidence. All flow buckets must be complete; buyer and seller notionals must be present, finite and non-negative; and the candle open timestamps must exactly match the same expected flow buckets. If any constituent candle, bucket or notional is missing or misaligned, the feature is `None`. It is not filled with zero and does not use future observations.

This is only a *candidate absorption proxy*. It cannot identify the passive counterparty, distinguish absorption from hidden liquidity replenishment, prove accumulation or guarantee an upward move. The same sell pressure can occur during a downtrend. Use the existing `spot_flow` feature-family ablation to compare the prior flow inputs with and without incremental value from this feature on identical purged splits. Require repeatable improvement in early-surge prediction and net LONG protective-path outcomes after costs, across future windows and unseen instruments. Spot flow is forward-only; older historical candles cannot reconstruct these observations.

## 26. Calibration method v3 and per-horizon failure diagnostics

PR #65 updates the production calibration-method contract to version 3. Binary surge and multiclass direction temperature scaling now search 81 logarithmically spaced temperatures from 0.1 to 10, rather than the earlier coarse nine-value grid. Binary temperature is selected by Brier score; multiclass temperature is selected by log loss.

The data separation remains unchanged: model weights are fitted on the training partition, temperature is selected on the earlier validation-fit partition after purging outcomes that overlap the later audit period, and the later validation audit is not used to choose temperature. The held-out test partition remains untouched for promotion metrics. The artifact validator accepts method versions 1–3, while runtime routing and promotion still require the current method version.

A denser search only reduces discretisation error in the temperature choice. It cannot fix weak ranking, a missing class, a small calibration partition, non-stationarity or poor held-out skill. In particular, the owner's historical 15-minute candidate failed calibration and class-support checks, while all eight horizons also lacked selected-signal spread evidence. These are separate failure classes.

Merged PR #66 adds `calibration_diagnostics_by_horizon` to the persisted `/api/training` summary. For each horizon it reports:

- Training, earlier-fit and later-audit sample counts, positive/negative surge support, and the number of earlier validation rows purged because their outcome windows overlap the later audit.
- Binary surge audit ECE, Brier score and log loss, plus fit Brier before and after temperature selection.
- Selected temperature, search bounds, candidate count and whether the selected value hit the minimum or maximum search boundary.
- Separate LONG/SHORT/NO_TRADE support and one-vs-rest ECE for the terminal-direction head, including its selected temperature and audit scoring metrics.
- Explicit machine-readable rejection reasons for partition size, training/fit/audit class support and audit ECE failures.

These diagnostics explain why the existing calibration gates fail; they do not relax or replace them. The fit partition is the only partition used to choose temperature. Later-audit metrics are descriptive and cannot be fed back into temperature selection or model tuning. A selected temperature on a search boundary is a reason to investigate the search range and the raw logit distribution, not an automatic permission to widen the grid.

After a fresh owner-PC training run using method v3, inspect all horizons separately. Compare audit ECE with Brier and log loss, check whether the selected temperature hits a boundary, and distinguish calibration rejection from held-out Brier-skill, selected-signal count, spread-coverage and after-cost rejection. Do not change ECE limits, minimum class counts, spread requirements or positive expectancy requirements simply to obtain a promoted model.

Further alternatives such as Platt scaling, beta calibration and isotonic regression should remain offline candidates. Compare them on identical time-purged data with an untouched later reliability audit, adequate per-class support and natural class prevalence. Do not choose the method by audit ECE alone or by the best result across many unreported experiments.


## 27. Calibration support: bounded snapshot-density experiment

The 13 December calibration-v3 run had one remaining calibration failure: the 15m upward-surge head had 987 earlier-fit rows before overlap purging, 966 afterward, and only two positive labels. Its later audit contained five positives. The selected temperature did not hit a search boundary and the audit ECE was low; the explicit failure was insufficient positive support in the fit partition. The more recent 15 December owner-data run still reported inadequate 15m fit support, alongside additional 1h/18h calibration failures documented in the current checkpoint above.

The training cycle derives a per-instrument feature-snapshot budget from the desired fit-row cap, instrument holdout and chronological training fraction. That budget is used before splitting, both when building feature snapshots and when selecting horizon-spaced outcomes. Consequently, it limits the density of the common dataset available to calibration-fit, calibration-audit and held-out partitions too. A separate sampler applies the configured fit-row ceiling after the split, so the pre-split grid can be made denser without raising that final fit ceiling.



**Earlier owner evidence checkpoint:** the pre-13:00 report recorded 82,593,589 candles and 193,028 observations. It has been superseded by the later 12:55:40 UTC archive report recorded at the beginning of this document. The new report's 32,532 duplicate rows are the current lifetime baseline; no rows are to be deleted.

**Current next evidence sequence — no external logins:** keep the existing public Binance bookTicker collector; do not create another. If the loopback paper runtime is already running, collect read-only `GET /api/health`, `/api/quote-capture` and `/api/training` responses, then review runtime safety, quote freshness/storage, and all-row versus selected-signal spread coverage in the newest saved model records. Binance's official `data-api.binance.vision` REST and `data-stream.binance.vision` public market-data endpoints require no API key; authenticated order/account endpoints are deferred until a separately authorised live-execution phase. The previous BNB chain probe attempts returned no logs and are discontinued: do not request or set `BSC_RPC_URL`, create a provider account or use a token. Use public explorer pages and official notices only if accessible without registration; otherwise keep the corporate-action evidence gap unresolved. Do not call `/api/training/run`, enable training, change multipliers or promote candidates. The dashboard health response does not expose a source commit SHA; do not infer the running process's exact code generation solely from its health status. Continue to preserve all local data and configuration.

The new `APP_MODEL_TRAINING_SNAPSHOT_MULTIPLIER` is bounded to integers 1–4 and defaults to 1. Values 2 or 3 increase the uniform pre-split snapshot budget while preserving chronological ordering, overlap purging, natural class prevalence, the post-split training cap, the untouched audit/test partitions, and all existing thresholds. It does not resample positives, duplicate observations, fabricate labels, or tune on the later audit. The setting is included in the training fingerprint and the effective multiplier/budget is exposed in `/api/training`.

For the next owner-PC run, keep multiplier 1 until selected-signal quote coverage is representative across the evaluation interval. Only then test multiplier 2; increase to 3 only if resource use remains acceptable. Compare positive/negative counts and sample totals in the fit, audit and held-out partitions for every horizon, especially 15m. Also compare calibration ECE, Brier/log loss, temperature boundary status, held-out Brier skill, selected-signal count, complete spread coverage and after-cost return. A larger sample can still fail if the underlying event prevalence is too low or unstable across time. If support remains inadequate, preserve the failure and investigate data coverage or the target/horizon design. Do not lower minimum class counts, oversample calibration/test positives, or relax economic promotion gates.

## Latest implementation and validation note — PR #169 (20 December 2026, Sydney)

PR [#169](https://github.com/NOMORE-M/crypto-ai-trader/pull/169) is merged to `main` as `35557b04b50dd4ad65d4f51e6ddfad1dfe3ff291`. It exposes a read-only `summary_compatibility` diagnostic on `GET /api/training` and a visible Learning pipeline warning for outdated or unverified persisted summaries. The diagnostic checks six compatibility/version fields and the presence of corporate-action provenance and exclusion-diagnostics payloads. It does not inspect whether the catalogue contents are factually exhaustive, rewrite historical summaries, start training, promote a model, or establish predictive or economic performance.

The owner’s saved summary `43a04657a8af49eead2d640df9e2ab9d` predates the current compatibility generation (recorded v4 surge labels, v9 market features and v2 candidate evaluation against current v5/v10/v3). On the post-merge application it should be explicitly identified as outdated, rather than mistaken for a current evaluation. Its historical rejection counts are not evidence of current model skill or current executable LONG economics.

Exact tested PR head `033b663e047da29d32fc067e8084d6437d97a690` passed owner VMware validation on Python 3.12.3: Ruff passed, strict mypy had no issues in 14 source files, pytest reported 557 passed and 1 optional skip (558 collected) in 38.69 seconds, and total coverage was 82%. The skip is the optional read-only Binance integration check. No owner data, training, model artifact or trading configuration was changed by these tests.

**Research boundary unchanged:** early/low LONG entry quality still requires point-in-time signals, adequate executable quote/spread coverage, fee/slippage-aware protective-path outcomes, positive held-out after-cost expectancy, temporal repeatability and unseen-instrument robustness. Schema compatibility is not a substitute for these tests. Keep scheduled/manual training disabled until the owner-local corporate-action catalogue has been reviewed and complete coverage can be defended for the exact instrument universe and history. Paper-only and live-trading-disabled boundaries remain in force. The owner has since fast-forwarded the VMware primary checkout and the post-merge API response is recorded below; an explicit process restart is not established by the supplied transcript.

## Owner post-merge runtime evidence — 20 December 2026 (Sydney)

After the primary VMware checkout fast-forwarded to documentation merge `57d4df1ec849f5ff10dd189910eb991fedd5e162`, the owner queried `GET /api/training` and received the merged `summary_compatibility` diagnostic. The persisted report `43a04657a8af49eead2d640df9e2ab9d` was classified `outdated` (`compatible=false`). Stored/expected versions were surge-label 4/5, feature schema 3/3, market-feature 9/10, calibration 3/3, outcome sampling 5/5 and candidate evaluation 2/3. No version fields were missing. Corporate-action provenance and exclusion-diagnostics payloads were both unavailable.

The same response showed `training_enabled=false`, `runtime_task_running=false` and `scheduler_running=true`. This is a read-only compatibility result, not a fresh training evaluation, and it does not certify catalogue completeness or profitability. The terminal transcript proves the new API handler was serving; it does not establish whether the app process was explicitly restarted or hot-reloaded. A visual browser confirmation of the Learning-card warning remains unreported.

The owner fast-forward preserved all four known untracked files and no local cleanup was performed. Continue to keep training disabled until the owner-local corporate-action catalogue has defensible complete coverage for the intended universe and interval. No changes to fees, spread, labels, promotion thresholds, model training or live execution are justified by this compatibility check.

## Latest owner inference availability and fail-closed decision evidence — 20 December 2026 (Sydney)

The owner supplied post-PR #172 read-only diagnostics after pulling main at `f0fafaa4e505962b94354d71f1799fcddf234e46`. Eight horizons are configured; zero have a compatible calibrated active model or paper-candidate fallback. The new endpoint counted **223 status=candidate records** across those horizons (15m 25, 30m 35, 1h 35, 4h 27, 8h 21, 12h 24, 18h 25, 24h 31); all 223 were evaluated and rejected, zero eligible. This candidate-only count is distinct from the prior `/api/models` result of 296 total registry entries.

Every one of the 223 candidates failed the same four current compatibility checks: upward-only surge-label semantics, market-feature definition, label-configuration fingerprint and calibrated surge probabilities. Every candidate also failed the minimum held-out strategy-signal count. Other overlapping rejection totals were: calibration method outdated 130; held-out Brier skill below minimum 150; feature schema outdated 52; outcome-sampling method outdated 59; calibration class count below minimum 46; calibration ECE above limit 20; timeframe mismatch 57; insufficient held-out test instruments 8; insufficient training instruments 8; held-out surge Brier score above limit 4; and prediction interval coverage below minimum 1. These reason counts overlap; they are not additive candidate totals. The evidence identifies persisted artefacts that are incompatible with current policy and lack the required held-out signal support. It does not justify weakening compatibility or evidence thresholds.

The latest completed application cycle recorded 400 NO_TRADE decisions (50 per horizon), all with `corporate_action_window_unavailable:coverage_missing`. This is the direct current decision blocker: the owner-local corporate-action catalogue remains unconfigured and the point-in-time feature/outcome gate fails closed. Even a compatible paper candidate would not justify bypassing the catalogue requirement.

Forward quote capture remains operational: 542/542 USDT Spot instruments were saved in the latest batch with zero missing, invalid or duplicate symbols; last success was about 172.1 seconds old at query time and no error was reported. Runtime health showed scheduler running, paper mode, live trading disabled, model_ready=false, 400 NO_TRADE decisions and zero cycle errors. The owner confirmed `APP_MODEL_TRAINING_ENABLED=false` remained active with no restart pending. Keep this state.

PR [#172](https://github.com/NOMORE-M/crypto-ai-trader/pull/172), merged as `aa861222465e0eccc10ee4712193533398e21e45`, provides the read-only candidate-rejection reasons. Its addition did not change candidate eligibility, promotion thresholds, spread/after-cost requirements, candidate registry status or trading behavior.

Keep training disabled until the owner-local catalogue can be verified complete for the intended universe and interval. Preserve paper-only mode, live-disabled controls, and existing calibration, support, point-in-time spread and positive after-cost promotion gates.

## Official corporate-action source audit — 20 December 2026

The source review does not support switching on catalogue coverage for the broader 542-instrument Binance crypto Spot universe.

Binance's official [delisting FAQ](https://www.binance.com/en/support/faq/detail/2068a768949b4ccab0cd7ac962465ddd) documents positive-event announcements for token and pair removals and announcements for swaps, rebranding and redenomination. It does not describe an exhaustive machine-enumerable no-event history. The documented public Spot API and current exchange metadata are not a corporate-action history service. The equity/bStocks action-history endpoints are account-scoped USER_DATA and cannot establish exchange-wide no-event coverage.

A narrower source exists for bStocks: Binance documents the tokenised-security multiplier mechanism, and the official BNB Chain [ERC-8056 documentation](https://docs.bnbchain.org/developer-kit/scaled-ui-amount/) defines `UIMultiplierUpdated(oldMultiplier,newMultiplier,setAtTimestamp,effectiveAtTimestamp)`. The event may be emitted when a future multiplier is scheduled, while the old value remains active until the effective timestamp. Therefore the exact `effectiveAtTimestamp` is the relevant market boundary. This can support verified positive events only for mapped contracts that implement the standard, over a fully reviewed on-chain block range. It does not prove all possible actions use the multiplier or that an ordinary Binance crypto Spot asset has no actions.

Binance's bStocks FAQ lists multiple possible action types and says advance notice is provided where practicable rather than guaranteed in all circumstances. This reinforces that a limited announcement or log source cannot be silently generalized into a full no-event assertion.

The catalogue guide now specifies an owner-local evidence manifest for each proposed complete interval: full instrument/symbol/contract mapping, exact UTC interval, official source categories, queries/filters/date ranges/pagination, reviewed record counts, contract deployment and block ranges/hashes for on-chain sources, retrieval and verification times, exceptions and reviewer sign-off. The JSON catalogue's single `source_url` and verification timestamps preserve provenance fields but do not independently prove exhaustiveness.

**Outcome:** retain the fail-closed gate. No complete public universe-wide Binance crypto Spot no-event source was found in this audit. Continue to add only individually verified event facts and leave coverage absent/incomplete wherever the source review cannot establish full interval coverage. No catalogue file or owner data was changed; training stays disabled.

## Read-only archive-backed source-review scope

The training loop requests up to `history_candle_limit` candles per instrument, bounded by `started_at - timeframe_duration * history_candle_limit`, and keeps only candles whose close time is complete by `started_at`. Historical feature generation uses a minimum 21-candle warm-up and a maximum lookback of 480 candles; the eight current outcome horizons extend through 24h. The per-instrument source-review superset can therefore be bounded by the first completed candle in that requested history through the last completed candle stored in the same history window. The exact sampled feature/outcome windows are a subset and are separately affected by data-quality/gap and incomplete-forward-horizon rejection.

The new opt-in `coverage --include-training-window-scope` report in `sqlite_maintenance.py` computes this **conservative archive candidate envelope** without invoking training. It opens the market-data DB in SQLite `mode=ro` with `PRAGMA query_only=ON`, uses caller-specified training history/quote/warm-up/lookback/max-horizon parameters, and emits per-market candle counts/ranges for the selected quote suffix. It does not read `.env`, query the app's live-discovered instrument batch, validate every candle, or write catalogue assertions. It may include archived instruments that are no longer active and omit newly discovered markets with no archived candles. The output is a research worklist only, never a coverage certificate.





## Audit addendum — Wilder indicators and market-order risk pricing (21 December 2026)

The code audit found that `rsi_14` and `atr_14` used simple rolling means rather than Wilder's recursive smoothing. RSI and ATR now seed from the first 14 observations and recursively update using (previous average × 13 + current value) / 14. ATR true ranges require the prior candle close, so ATR(14) requires 15 candles. Deterministic reference tests check the smoothed values and warm-up boundary. Because these are changed model inputs, market-feature definition compatibility advanced from v11 to v12; older artifacts remain inspectable but are not eligible for current routing or promotion.

The independent risk gate previously valued market orders at last traded price. It now uses ask for BUY and bid for SELL when the executable side quote is available, with last price only as a fallback; limit orders continue to use their specified limit price. VMware validation of the first version exposed a protective short BUY-to-cover rejection: ask notional exceeded the short's last-marked exposure even though the signed base quantity was exactly the position size. The merged follow-up keeps the positive-exposure, signed-side and maximum-base-quantity checks, while removing that redundant quote-notional-versus-mark comparison for reduce-only orders. A normal bid/ask spread therefore no longer blocks a valid quantity-bounded protective close.

Owner VMware validated exact source head `e4fb77fdb0c30605b1dd63db058835aca5494f09` on Python 3.12.3: Ruff passed; strict mypy had no issues in 14 source files; pytest reported **570 passed, 1 skipped, 0 failed** in 42.08 seconds; total coverage was **82%** (11,206 statements). The single skip is the optional read-only Binance public integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. PR #249 merged as `02087ab17e03b9bfcb2f9291ac28de7b36bffd03`.

These are formula, risk-gate and regression-suite improvements only. No strategy/backtest, out-of-sample predictive accuracy, early-entry timing, calibration, PnL, drawdown or profitability improvement is claimed. Keep training disabled until corporate-action coverage and point-in-time selected-signal spread evidence are verified.


## Merged fix — market-cost and execution price consistency (PR #252, 21 December 2026)

A current-main source review identified three price-basis inconsistencies, addressed by PR [#252](https://github.com/NOMORE-M/crypto-ai-trader/pull/252). PR #251 was superseded after its owner VMware run found a Ruff import-order issue; the chained command stopped there, so mypy and pytest were not run on PR #251.

1. `_estimate_round_trip_cost` rejected absent and crossed bid/ask but admitted a locked book (`bid == ask`) and consequently treated its observable spread as zero. It now returns unavailable for locked books, consistent with the provider's strict `best_bid < best_ask` acceptance rule.
2. The independent order risk gate valued a market order at the executable side quote but did not include configured paper slippage basis points, even though the paper matcher adds adverse-direction slippage to its fill. The risk gate now receives the execution configuration and applies a positive conservative reserve to market-order notional before order and exposure caps. Limit orders remain based on the submitted limit price; reduce-only orders continue to be validated by signed side and base quantity.
3. The paper execution engine's `min_notional` precheck used `last_price` for market orders, while order construction and simulated matching use ask for BUY / bid for SELL plus configured slippage. The check now uses the same simulated market execution price; limit orders use their specified limit price.

Regression tests cover the locked-book condition, a BUY risk-limit breach caused by configured slippage, and BUY/SELL minimum-notional decisions where the last trade and executable fill price sit on opposite sides of the threshold.

**Merge and exact-head VMware validation:** PR #252 merged at 2026-12-21 03:43:52 UTC as `762bf6f61c635be1443a2ed3c9ed1128819baa71`. Owner VMware tested exact PR head `99d7fbf4cac358b3f562c532643409c00838497c` on Python 3.12.3: Ruff **All checks passed**; strict mypy **no issues in 14 source files**; pytest **574 passed, 1 skipped, 0 failed** in 54.60 seconds; coverage **83%** (11,211 statements; 1,960 missed). The one skip is the optional read-only Binance public integration test at `tests/test_market_intelligence.py:3105`, gated by `BINANCE_PUBLIC_INTEGRATION=1`.

These are quote-eligibility, order-risk and simulated minimum-notional consistency fixes, not model feature changes; no market-feature compatibility bump was made. No strategy/backtest, out-of-sample predictive accuracy, early-entry timing, calibration, PnL, drawdown or profitability improvement is claimed. Keep training disabled until corporate-action coverage and point-in-time selected-signal spread evidence are verified.

## Protective-exit minimum-notional edge — issue #255 / PR #260 (21 December 2026)

A static source review identified an execution edge distinct from the PR #252 minimum-notional correction. `set_exit_plan` validates protected quantity against `average_entry_price`; a triggered market order is later checked using the current side-specific executable price including configured slippage. A plan can therefore pass creation-time validation but become temporarily untradeable when its current executable notional is below `Instrument.min_notional`.

PR #260 implements a persisted, fail-closed deferred state on branch `fix/protective-min-notional-deferred-20261221`:

- The existing `paper_exit_plans` table gains nullable deferred reason, original trigger, reduce-only side, price basis, executable price, minimum notional and last-check timestamp fields. Existing paper databases are migrated additively; plans and ledger rows are retained.
- Once the protective trigger fires, the code refreshes the ticker after cancellation and computes the same side-specific simulated price (including slippage) used by the matcher. If the executable price is unavailable or `protected_quantity × executable_price < min_notional`, it records the deferred state and does **not** submit or persist an order. Repeated monitor checks update the one plan row instead of creating rejected-order records.
- The original stop-loss, trailing-stop, take-profit or horizon-expiry trigger and its reduce-only side remain latched across price rebound and process restart. When executable notional becomes valid, the deferred fields are cleared and the order is submitted with that exact validated ticker snapshot, preventing a second market-data read from invalidating the preflight/fill price match. Each fill of a protective order decrements the protected plan quantity inside the same fill transaction, so later partial fills consume the tranche exactly once; manual partial closes preserve the remaining plan.
- The read-only `paper_portfolio_status` response includes deferred status, reason, protected quantity, trigger, side, price basis, executable price, minimum notional and last-check time. Reconciliation validates the deferred-state metadata and confirms the recorded executable notional is below the stored minimum.

Regression tests added cover LONG SELL with configured slippage, SHORT BUY take-profit, partial protected quantity across sequential protective fills, repeated polls without order creation, restart persistence, retry after price rebound, additive migration from an older exit-plan schema, reconciliation, and portfolio API visibility.

**Owner VMware exact-head acceptance:** tested PR head `695fb014ba50c9c8a2d9665e76c71efd01c52ee7` on Python 3.12.3. Ruff `ruff check src tests` passed; strict mypy reported no issues in 14 source files; full pytest reported **577 passed, 1 skipped, 0 failed** (578 collected) in 55.91 seconds; total coverage was **82%** (11,286 statements; 1,977 missed). The single skip was the optional read-only Binance integration test at `tests/test_market_intelligence.py:3105`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. GitHub confirmed the tested SHA was the final PR head before merge. PR #260 was squash-merged at 2026-12-21 04:08:17 UTC as `3b5ae671c4bafd786e65d641e041760791ae3523`.

Preserve fail-closed venue minimums, signed reduce-only quantity bounds and existing position sizing. Do not fabricate a fill or automatically enlarge an exit to make it marketable. A blocked/dust position remains open and visible; this is not a claim that an exchange-valid exit is always possible below minimum notional. No owner-data change, training, backtest or live trading was performed.


## Audit addendum — market quote consistency between risk and simulated fill (21 December 2026)

The market-order path previously performed two independent ticker reads. `TradingExecutionModule.submit_order` obtained and freshness-validated a quote, used it for minimum-notional preflight and passed it to `_match_order`; however, `IndependentRiskManager.evaluate` fetched a second quote to calculate market notional and exposure. The resumed-open-order path had the same mismatch between its ticker used by `_match_order` and the risk manager's second read. A falling second quote could understate the notional of an order that the matcher would fill at the higher first quote, weakening the configured order/instrument/portfolio caps.

The fix adds an optional `ticker_override` argument to the risk manager. It still checks that the quote belongs to the requested instrument and is fresh/not future-dated. If no override is supplied, standalone risk-manager use continues to fetch its own quote. The paper executor now supplies the already-validated execution ticker in both new-order and resumed-open-order checks, making the risk notional and simulated fill use the same book snapshot (with the existing configured slippage reserve).

Three regression tests were added: (1) immediate BUY order with a high execution ask and a lower second quote available; (2) a partially filled order resumed with the same adverse quote divergence; and (3) a supplied quote that is older than the risk manager's own stricter maximum-age limit. They assert that the remaining order is rejected/cancelled before another fill, the lower quote cannot be substituted for the execution quote, and the independent freshness policy still applies.

**Owner VMware exact-head validation:** PR head `9b5a3ce5d4ca00ec1b734812a103c07259040805` was tested on Python 3.12.3 and exactly matched the final PR head. Ruff reported **All checks passed**; strict mypy reported **no issues in 14 source files**; pytest reported **580 passed, 1 skipped, 0 failed** (581 collected) in 41.68 seconds; total coverage was **83%** (11,286 statements; 1,974 missed). The one skip is the optional read-only Binance integration test at `tests/test_market_intelligence.py:3105`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. PR #264 was squash-merged at 2026-12-21 04:44:13 UTC as `dbd66bae46e3942873b6c686c944fa8ac5dbbe56`. Hosted Actions had no runner/steps for its quality and history jobs and are not the acceptance evidence.

This is a paper execution risk-control correction, not a strategy/model change. No training, backtest, walk-forward evaluation, accuracy, PnL, drawdown or profitability result is claimed. Owner-local settings/data/catalogue/SQLite/model artefacts were not accessed or changed; no live orders were enabled or placed.


### PR #264 first VMware lint failure and correction (21 December 2026)

The first owner run pulled PR head `d813ad1f0ec815fba053e9bcf5aed99132441579` on Python 3.12.3 and stopped at Ruff with `F821 Undefined name MarketTicker` in the new `IndependentRiskManager.evaluate(..., ticker_override: MarketTicker | None)` annotation. The type was available from `foundation.py` but was missing from the module's import block. Added the explicit `MarketTicker` import. Corrected PR head: `7b9d92914bd9e78552ca8e375044a14a722e595e`. This failure occurred before mypy or pytest, so neither has run on the failed nor corrected head. No test pass is claimed.


### F821 diagnostic — missing risk ticker import (21 December 2026)

The owner supplied an initial `pytest --cov=crypto_trader --cov-report=term-missing` transcript containing the Ruff-style `F821 Undefined name MarketTicker` diagnostic at the new risk-manager annotation, with no pytest summary. The missing type was added to the `.foundation` imports in source commit `7b9d92914bd9e78552ca8e375044a14a722e595e`. This paragraph records that initial failed attempt only; the corrected final-head VMware validation and PR #264 merge are recorded in the immediately preceding owner-validation addendum.


## Current-main audit addendum — 22 December 2026 (post-merge)

- PR #275 merged as `aec6cb9ae31fef1793163c42690b20d123ee5166`; PR #276 merged as `27412c9db6a9513c0450901837ccd8470f00f362`; documentation checkpoint PR #277 merged as `8a82a083faa128093d1e37d2f5b24842838b401f`.
- Owner VMware acceptance for the combined Python source/test tree: Ruff passed; mypy no issues in 20 files; pytest 599 passed, 1 skipped in 51.01s; coverage 82%. The skipped test is the opt-in read-only public Binance integration test.
- The v13 timestamp change is a point-in-time data-integrity correction only. It does not add historical quote observations, prove capture continuity, or establish full spread coverage on selected test signals.
- The Spot adapter reconciliation/exit semantics are tested at the adapter boundary but do not make the adapter production-wired. A durable full-account `LocalExchangeState` implementation and application runtime integration remain absent.
- Issue #94 remains the immediate evidence gate. Keep training disabled until exact-instrument corporate-action coverage and the point-in-time quote data needed for every selected held-out signal are verified. Do not retrain on the previously inspected holdout or relax minimum signal/calibration/cost gates.
- No new walk-forward accuracy, confidence calibration, after-cost PnL, drawdown/time-underwater or multiple-cycle accumulation results were obtained in this audit.
