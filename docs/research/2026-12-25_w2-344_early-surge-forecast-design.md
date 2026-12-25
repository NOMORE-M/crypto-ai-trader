# Early-surge forecast design — Q_t conditional, ordinary crypto Spot

Date: 25 December 2026  
Issue: [#344 — production early-surge forecast design](https://github.com/NOMORE-M/crypto-ai-trader/issues/344)  
Original design baseline: main at d800a0f16c8115626208f23cf45c45e39728dab0.  
Contract-correction baseline: main at 7e39dd8c2aff6b94f1d6e209cc6aa373a05bbd6e (after merged PR #355).  
Cohort dependency: [#347 proposal / PR #352](https://github.com/NOMORE-M/crypto-ai-trader/pull/352), merged at d800a0f16c8115626208f23cf45c45e39728dab0.

## Disposition and scope

This note records the accepted research design for an independently fitted early-event forecast conditional on the quiet-base population Q_t, including the research-lead corrections made after PR #353. It remains a design deliverable only. It does not approve production labels, features, model artifacts, inference, decisions, training, replay, evaluation, threshold changes, promotion or live activity.

The intended first product population is source-backed ordinary crypto-native Binance Spot. The research lead has accepted exclusion of exact-identity bStocks/tokenised securities from this initial population. Unmatched historical symbols remain unknown and excluded, not presumed ordinary crypto. PR #352's current proposal admits zero exact historical symbols under the complete corporate-action source-history standard. Consequently there is presently no approved historical cohort on which to train, calibrate or evaluate this design. A later exact-identity and event-coverage decision, plus the independent issue #94 acceptance, is required before any owner-data or real-data work.

The design keeps three questions separate:

1. **Early event probability:** how likely is a +5% upward target before the configured stop, within a predeclared early window, conditional on Q_t?
2. **Entry eligibility:** is the feature-time state still inside the approved quiet-base / lower-third domain?
3. **Execution feasibility:** can a simulated or paper BUY actually fill at a fresh ask within the all-in per-unit cap after the one permitted application of slippage, tick rounding and fees?

A correct early warning does not imply an executable entry or profitable trade.

## 1. Verified current implementation

The existing production label is an any-time full-horizon outcome. Its entry anchor is the next future candle's open, the target is +5%, and the initial stop is -6%. The first barrier hit wins; a candle touching both stop and target is resolved stop-first. Target time is represented by the close-time upper bound of the first target-touch candle, not an inferred intrabar timestamp. This full-horizon target is deliberately retained as the benchmark. See the current source labeler and outcome construction:
- [learning_application.py — target/stop timing](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/src/crypto_trader/learning_application.py#L501-L522)
- [learning_application.py — forward-window validation and outcome label](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/src/crypto_trader/learning_application.py#L578-L700)
- [model_signal.md — current forecast and decision contract](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/docs/contracts/model_signal.md#L68-L104)

Current production horizons are 15m, 30m, 1h, 4h, 8h, 12h, 18h and 24h. Production schema-v2 exposes surge_probability for the full-horizon event; it does not expose an early probability or time-to-event. Its 0.70 default is the frozen legacy full-horizon threshold, not an observed 70% precision/win-rate claim. Existing production fitting uses a binary surge head and a separate expected-return head; features are normalized on training rows, and the full-horizon surge calibration is fitted on an earlier validation subset and audited on later validation rows. See [learning_application.py — candidate training/calibration](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/src/crypto_trader/learning_application.py#L2063-L2298) and [inference](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/src/crypto_trader/learning_application.py#L1870-L1978).

The existing production lower-third close guard is not a timing forecast. It requires the feature-candle close to remain no higher than L × (1 + 0.05/3), where L is the low of the preceding twelve completed, contiguous 5m candles. The low is passed to the decision engine outside PredictionFeatures. This says whether the current feature close is still eligible; it does not estimate when a +5% event will occur. See [ai_prediction_decision.py — decision eligibility](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/src/crypto_trader/ai_prediction_decision.py#L378-L415) and [feature/decision coordination](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/src/crypto_trader/ai_prediction_decision.py#L461-L502).

The approved synthetic Q_t population is built from the complete feature-candle grid, not forecasts or positive rows. Q_t=1 requires:
- the twelve immediately preceding candles are completed, contiguous 5m bars; the feature candle is excluded;
- their low L is positive and (maximum base high - L) / L is at most 1%;
- the completed feature-candle close is at most L × (1 + 0.05/3).

Every valid Q_t row remains in the population, whether its future outcome is early target, late target, stop-first or no-event. Missing/gapped/unfinished/non-5m/invalid bases, a feature close beyond the frozen bound, and incomplete forward horizons are exclusions with reasons, never synthetic negatives. Q_t and its low are decision context, not learned features. See [model_signal.md — Q_t contract](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/docs/contracts/model_signal.md#L207-L230).

There is already a research-only binary early-surge head in LinearModelTrainer.train_early_surge_research(). It returns metrics only, creates no artifact, does not register a model and does not expose a probability to production inference. There is also a FourStateSurgeProbabilities value object in surge_evaluation.py that validates four probabilities sum to one and derives any-surge probability as early + late. That is an evaluator/data-contract helper, not a trained or calibrated four-state classifier. See [learning_application.py — research-only early head](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/src/crypto_trader/learning_application.py#L2457-L2583) and [surge_evaluation.py — four-state contract](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/src/crypto_trader/surge_evaluation.py#L300-L325).

## 2. Product cohort and eligibility boundary

The design consumes the product boundary from the merged #347 proposal; it does not create a new symbol filter.

- Include only exact-identity ordinary crypto-native Binance Spot instruments after the cohort has a source-backed inclusion decision and interval-specific corporate-action evidence.
- Exclude all exact-identity bStocks/tokenised-security instruments from the first model. This is an approved product-class separation, not a suffix rule.
- Exclude unmatched or ambiguous historical instruments as unknown. Absence from a current bStocks crosswalk is not evidence of ordinary crypto identity.
- Exclude any feature or outcome interval that lacks fresh, complete corporate-action source coverage for its exact identity. An empty event list, current exchangeInfo response, smooth OHLC or zero-result announcement search is not complete no-event coverage.
- Keep the current admitted historical set empty. PR #352 explicitly found no exact historical member meeting the complete source-coverage standard. Do not train on, enumerate, or request owner data for the 542 historical symbols as if they were approved.

This design can describe a future eligible population without asserting that the population is presently available. Issue #94 remains OPEN / NOT ACCEPTED and independently blocks owner-data access, capture, training, replay and real-data/OOS evaluation.

## 3. Early target and four-state outcome

### 3.1 Common outcome anchor

For each valid Q_t feature row and prediction horizon H, use the same future-only anchor as the existing label: the open of the first completed 5m candle after the feature cutoff. Let entry proxy P0 be that open. The target is P0 × 1.05; the stop is P0 × 0.94. Scan forward chronologically to the end of H:
- if the stop is crossed before the target, classify stop_first;
- if the target is reached first, classify early_target or late_target according to the selected time window;
- if the same OHLC candle touches both target and stop, classify stop_first because intrabar ordering is unknowable;
- if neither barrier is touched by H, classify no_event;
- if a candle is missing, the horizon is incomplete/misaligned, or relevant corporate-action coverage is not complete, exclude with a reason. Never convert an incomplete/censored observation into no_event.

The target-touch time is the close-time upper bound of the first target-touch candle. Time-to-target is measured from the first future candle's open. This preserves the existing conservative candle-resolution convention; it does not pretend an OHLC bar reveals an intrabar touch timestamp.

### 3.2 Four mutually exclusive states

For a predeclared early cutoff τ, every complete Q_t row is assigned exactly one of:

1. early_target — +5% reached before -6%, and target-candle close-time upper bound is at or before τ.
2. late_target — +5% reached before -6%, after τ but at or before H.
3. stop_first — -6% occurs before +5%, including a same-candle collision.
4. no_event — neither barrier occurs by H after a complete, contiguous, source-eligible outcome window.

Invalid base/history, incomplete forward horizon, stale/missing corporate-action coverage, or invalid candle alignment is an exclusion state outside the four-class distribution.

The model outputs one shared distribution:
- p_early
- p_late
- p_stop
- p_no_event

They must be finite, each in [0,1], and sum to one. Derive p_any = p_early + p_late. Thus p_early <= p_any by construction; do not fit independent binary early/any heads that can contradict each other. The four-state probabilities are conditional on Q_t. Outside Q_t the early forecast is not-applicable/unavailable, not zero.

### 3.3 H/3 versus actionable fixed windows

The existing synthetic contract uses H/3 as its reference early definition. It is useful for comparability, but its duration becomes eight hours for the 24h horizon and so cannot, by itself, mean "early enough to act".

| Horizon H | H/3 reference | Fixed 5m | Fixed 15m | Fixed 30m |
|---|---:|---:|---:|---:|
| 15m | 5m | distinct | equals full horizon | exceeds horizon |
| 30m | 10m | distinct | distinct | equals full horizon |
| 1h | 20m | distinct | distinct | distinct |
| 4h | 80m | distinct | distinct | distinct |
| 8h | 160m | distinct | distinct | distinct |
| 12h | 240m | distinct | distinct | distinct |
| 18h | 360m | distinct | distinct | distinct |
| 24h | 480m | distinct | distinct | distinct |

A fixed window equal to or longer than H collapses to the full-horizon target and is not a distinct early-timing task. Do not report it as an early success. Where a 5m event target uses a 5m candle, the recorded candle close-time upper bound (not an idealised exact five-minute instant) is compared with τ.

**Research-lead accepted primary validation candidate:** τ_H = min(H/3, 15m). This is accepted for validation comparisons only; it is not a production-frozen target, threshold or decision policy. This retains the current first-third reference as an upper bound while preventing an "early" label from stretching beyond a 15-minute action window. It gives 5m for H=15m, 10m for H=30m, and 15m for H>=1h. This is the accepted validation candidate, not a production-frozen target or decision threshold.

Also evaluate the standalone H/3 reference and fixed 5m, 15m and 30m alternatives. For each distinct (H, τ), fit/calibrate a separate four-state baseline on the same Q_t row IDs and same partition map. Deduplicate identical candidates (for example H/3 and fixed 5m at H=15m) and mark τ>=H candidates as full-horizon-only. Select the primary τ using validation only under the pre-registered false-alert budget described in section 8; never select it by the final temporal test, unseen instruments or economic result.

## 4. Four-state linear baseline and calibration

### 4.1 Proposed baseline

A deterministic multinomial logistic / softmax linear model is the recommended first candidate:
- one set of four class weight vectors and intercepts for each horizon H and early cutoff τ;
- logits z_c = b_c + w_cᵀx for c in {early, late, stop, no_event};
- probabilities p_c = exp(z_c) / sum_j exp(z_j), calculated with numerically stable log-sum-exp;
- deterministic CPU fitting with regularisation and a fixed optimisation/early-stopping policy;
- natural class prevalence retained. Do not oversample positives or apply class weights that distort probability prevalence for the baseline. If class imbalance needs a separate experiment, calibrate and report it as a separate variant.

This is technically supportable as a parsimonious baseline alongside the repository's deterministic linear CPU trainer, and it is simpler to diagnose than a high-capacity tree/sequence model. However, the current production trainer is binary for surge and regression for expected return; a four-class softmax trainer and its artifact/calibration path do not yet exist. The FourStateSurgeProbabilities helper alone does not establish that a fitted model works. Therefore this is a feasible proposed baseline, not a claim of implementation or empirical support.

Train only if every class has sufficient natural examples in the training partition and there is adequate class support in both calibration-fit and calibration-audit partitions. The current admitted cohort is empty, so no data-backed numeric class minimum can be justified here. Any numeric minimum must be predeclared through synthetic support/power checks and research-lead approval before examining a temporal test. If a class is absent or inadequate, return model_status=insufficient_class_support and early probabilities unavailable; do not merge classes, fabricate rows, oversample to manufacture support, or mark the output calibrated.

A discrete-time competing-risk hazard model over successive 5m bins is a possible later architecture if explicit time-to-event probabilities and monotonicity across cutoffs are required. It would have higher data/support requirements and should not replace the simple four-state baseline before it demonstrates a need.

### 4.2 Features

Start with a parsimonious subset of already defined point-in-time feature inputs: returns/momentum, trend, volatility, volume ratio, and existing spread/order-book context where available and valid by feature cutoff. Keep the Q_t base low, base width and eligibility flag outside the learned feature vector; these define the population, not the thing the model is to learn.

After the technical baseline, assess existing spot_flow families one at a time: signed taker flow, quote imbalance/participation, trade intensity/count, absorption and depth/book imbalance. Preserve missingness indicators. Use identical rows and cutoffs for every ablation. Do not add a large indicator set, infer missing quote data, or assume that a feature family transfers across instruments.

### 4.3 Independent fitting and calibration

For each H and τ:
1. Fit feature means/scales and four-state model weights on training rows only.
2. Split the chronological validation partition into an earlier calibration_fit subset and a later validation_audit subset. Purge calibration-fit rows whose full outcome interval reaches the audit start.
3. Fit a new positive multiclass temperature T on calibration_fit logits by minimising multiclass negative log-likelihood/cross-entropy. Apply softmax(z/T) to the later validation_audit logits.
4. Report per-class reliability, one-vs-rest calibration curves, multiclass Brier score, log loss, confusion matrix and support counts on the untouched validation_audit. These metrics are diagnostics; no one score alone proves calibration.
5. Never reuse the existing binary full-horizon surge temperature, weights or calibration residuals for the early model. Never fit calibration or select τ/threshold on final test or unseen-instrument data.

Temperature scaling is a suitable low-parameter multiclass starting point because it preserves a normalized softmax distribution; scikit-learn's calibration documentation describes fitting T by log loss on a held-out calibration set. Calibration still must be checked per state and over time; a good global score can conceal poor reliability for a rare early_target class.

## 5. Event identity, deduplication and earliest warning

Adjacent Q_t rows overlap and may describe the same underlying price move. They must not be counted as independent surge events. Event identity is defined from the quiet-base episode and exact instrument, never from a forecast score.

**Accepted research-lead contract:**

1. Key the completed feature grid by exact exchange, market type, product type, symbol and 5m timeframe. Calculate Q_t over the full grid without forecasts. Consecutive Q_t=1 rows on consecutive completed 5m feature timestamps form one active Q episode. A Q_t=0 row, invalid row or data gap ends that active run but does not itself re-arm the instrument.
2. Define the stable `q_episode_id` as a SHA-256 of the canonical exact-instrument identity + 5m timeframe + episode-start `feature_as_of` timestamp. This identity is independent of horizon H, early window τ and model score.
3. For evaluation, derive a separate `event_evaluation_id = (q_episode_id, H, τ_id)`. Keep results separate by H and τ. Never add or pool counts across horizons/windows as if they were distinct physical market events.
4. A Q episode cannot re-arm at its first or earliest barrier. For every Q_t row in the episode and every configured horizon H, define that row/horizon's outcome-finalisation time as its first target/stop barrier time when a barrier occurs within H; otherwise use the full-H expiry. The episode's re-arm time is the **latest** of those finalisation times across all rows and configured horizons. This makes the Q episode identity/re-arm independent of whichever horizon is later reported.
5. If any required forward interval is incomplete or gapped, it is excluded/censored and is not converted to `no_event`. Do not re-arm on the basis of an unresolved outcome; wait until all required row/horizon outcomes are finalised or leave the episode unrearmed for that evaluation set.
6. Only after the latest finalisation time, require twelve contiguous completed 5m reset candles with open times strictly after that time, a positive low, and combined Q_t-style width `(max(high)-L)/L <= 1%`, where `L=min(low)` across those twelve reset candles. These reset candles must not overlap any prior episode base or any prior outcome-finalisation candle. The following completed feature candle must close at or below the new reset low × (1 + 0.05/3). Only the next valid Q_t row may begin a new `q_episode_id`.
7. For each `event_evaluation_id`, retain all source Q_t row IDs and row-specific outcomes. It is an early event if at least one row in that Q episode reaches the target before the selected τ and before the stop. Count it once for that H/τ variant. Retain the earliest qualifying target-candle close-time upper bound as that event's canonical target time. A late-only episode remains a full-horizon surge but is not an early event.
8. A warning is available only at `forecast.generated_at`, not at the earlier input cutoff. It is valid only when `forecast.generated_at < canonical_target_time` and the event target falls within τ measured from that row's next-future-candle-open anchor. Credit at most one true detection per `event_evaluation_id`: its earliest valid threshold-crossing forecast. Keep later warnings for diagnostics, not additional true positives.
9. A threshold-crossing episode with no early target is one false early-alert episode, classified separately as late-target-only, stop-first or no-event. Count false alarms against fully observed cohort days as defined in Section 8, and also report false alerts per eligible instrument-day and per instrument.

The event segmentation and re-arm rule is part of the target/evaluation contract and must be frozen before implementation or validation. Synthetic cases must prove that adjacent Q rows count once, horizon variants are not pooled, a late-only event is not early, no new episode starts before the latest prior outcome finalisation, twelve reset bars are required, unresolved forward history does not re-arm, and a forecast generated at/after target time cannot detect that event.

### Event metrics

Primary:
- event recall = distinct eligible early `event_evaluation_id` values with at least one valid pre-event forecast / all distinct eligible early `event_evaluation_id` values, reported separately for each H/τ;
- false early-alert episodes per complete eligible-cohort UTC day, with the pre-registered budget B in Section 8;
- false early-alert episodes per eligible instrument-day and per instrument;
- warning lead time = canonical target-candle close-time upper bound minus the earliest valid `forecast.generated_at`, strictly positive;
- first-warning generation timestamp, separate feature-data cutoff, event timestamp, base-low candle/time, H, τ, exact product identity and source row IDs for each N=1/case-level event.

Also report row-level early/late/stop/no-event precision/recall, class confusion matrix, p_early and p_any calibration, multiclass Brier/log loss, per-class reliability, false warnings by UTC time window and instrument, and support/exclusion counts. Preserve exact case-level results for N=1 with an explicit small-sample caveat. Do not impose >=70% observed trade precision, win rate, or an executed-trade count as the primary success criterion.

Keep Entry-low quality, Capture ratio, Exit giveback, MAE and base-low lead-time as separate execution diagnostics. Base-low lead remains the signal feature time relative to the candle containing L; it is not event-warning lead time. Event-warning lead uses `forecast.generated_at` only.

## 6. Splits, purging and leakage controls

Build the eligible candidate grid from every declared feature snapshot for every exact approved instrument before looking at labels or predictions. Assign stable row IDs and Q episode IDs once. For each horizon, derive a single chronological partition map and reuse the same row IDs, episode IDs, cutoffs, held-out instruments and exclusions for H/3, fixed 5m/15m/30m, recommended τ_H and all feature ablations.

Use the current chronological 70% training / 15% validation / 15% temporal-test structure and whole-instrument holdout keyed by full exchange/market/product/symbol provenance. The current training configuration's default instrument holdout is 20%; do not relax the holdout merely because the bounded cohort is small. If there are too few exact approved instruments or timestamps to retain distinct train, calibration-fit, validation-audit, temporal-test and unseen-instrument groups, report insufficient support instead of weakening the split.

Purging must use the **full H outcome-finalisation interval**, not only τ. Even when the early target is defined by 5m/15m/30m, the late_target and no_event states cannot be known until the entire H has elapsed. For each exact instrument/timeframe/horizon, remove overlapping forward outcome windows and require every retained row's outcome_end_time to be strictly before the next partition boundary (including any separately declared embargo). The current additional embargo default is zero; state this explicitly, and any non-zero embargo must be frozen before test inspection.

Fit scaling/model weights only on training; calibration only on an earlier purged validation subset; audit on later validation rows; test/unseen instruments only once after all target/window/model/cutoff choices are frozen. Never choose thresholds on final test or unseen-instrument rows. Never use future candles, future corporate-action knowledge, post-cutoff product membership or future quote events in features.

## 7. Execution feasibility as a separate axis

A forecast event is counted as detected whether or not it can be traded; executable entry is assessed separately. For each earliest valid warning:
- Use `warning_available_at = forecast.generated_at`. Keep `feature_as_of` as the input-data cutoff only.
- Set `order_submitted_at = max(forecast.generated_at, first_future_candle.open_time)`. Never back-date an order to the next-candle open when forecast generation occurs later.
- A quote may fill only when it matches the exact instrument, `quote.received_at >= order_submitted_at`, `quote.received_at <= simulated_fill_at`, and `simulated_fill_at <= order_submitted_at + market_order_max_lifetime`. Enforce the configured quote-age bound at fill (2 seconds in the existing synthetic evaluator). Start the order lifetime at `order_submitted_at`, not at feature cutoff or candle open.
- Use a positive, non-crossed point-in-time ask for BUY and bid for SELL/exit; a BUY consumes ask and that ask already includes displayed spread.
- Enforce tick, lot, minimum quantity/notional and the decision's `maximum_entry_unit_cost`; calculate the cap from Q_t's L × (1 + 0.05/3).
- Apply slippage once, round BUY execution price up and quantity down, add one entry-side fee, and compare the complete all-in per-unit debit with the cap before any fill/accounting mutation; do not add spread twice or double fees.
- Record partial fills, unfilled remainder and expiry/cancellation (the existing synthetic execution contract uses a 2-second order lifetime); never assume the requested quantity fully filled.
- One top-of-book observation may supply its displayed size only once per exact-instrument simulated order. Repeated normalized UTC receive timestamps are duplicate observations even if their simulated fill timestamps differ; the H-007 one-use rule is in merged PR #355.
- Use the existing paper LONG protective path (initial 6% stop, trailing activation +5%, trailing distance 2%, horizon-close fallback), preserving conservative candle ordering. Do not introduce a second matcher.

A forecast can be a correct early detection and still be unfillable because the next ask is stale, unavailable, above the all-in cap or fails an exchange filter. Report separately: (a) event recall, (b) warning lead time, (c) quote/filter coverage, (d) entry fill feasibility, (e) partial/unfilled rates and (f) after-cost outcomes. Withhold aggregate after-cost expectancy if any selected signal lacks complete quote/filter-based execution evidence, as required by the existing contract. These are paper/synthetic estimates, not exchange-fill or live-performance evidence.

See [model_signal.md — execution/cost/metric contract](https://github.com/NOMORE-M/crypto-ai-trader/blob/7e39dd8c2aff6b94f1d6e209cc6aa373a05bbd6e/docs/contracts/model_signal.md#L160-L255), [W1 timestamp review and handoffs PR #354](https://github.com/NOMORE-M/crypto-ai-trader/pull/354), [surge_evaluation.py — quote timing and execution](https://github.com/NOMORE-M/crypto-ai-trader/blob/7e39dd8c2aff6b94f1d6e209cc6aa373a05bbd6e/src/crypto_trader/surge_evaluation.py#L325-L450), and [trading_execution.py — capped paper BUY matching](https://github.com/NOMORE-M/crypto-ai-trader/blob/7e39dd8c2aff6b94f1d6e209cc6aa373a05bbd6e/src/crypto_trader/trading_execution.py#L3405-L3690).

## 8. Validation-only window and probability-cutoff selection

The legacy 0.70 threshold remains attached only to the full-horizon benchmark. It is not copied as an early-probability threshold and is not interpreted as empirical precision.

Before any eligible data is examined, freeze:
- the selected candidate window family (accepted primary validation candidate τ_H = min(H/3, 15m), plus H/3 and distinct fixed 5m/15m/30m challengers);
- **B = 0.1 false early-alert episodes per complete eligible-cohort UTC day**, calculated as total false early-alert episodes divided by the number of complete cohort-days across the untouched validation-audit interval;
- the candidate probability-cutoff grid and tie-breaking rule;
- any later minimum quote/filter coverage floor before the relevant data is examined. No numeric quote-coverage floor is set by this design while the admitted historical cohort is empty.

For each candidate τ, fit and calibrate independently. Evaluate a frozen probability-cutoff grid on the validation-audit partition only. Choose the cutoff with the highest event recall while satisfying B; tie-break by lower false-alert rate, then longer median warning lead, then higher cutoff. Do not optimise observed trade precision/win rate or maximize partial-subset PnL. A complete eligible-cohort UTC day requires the full expected completed 5m feature-scan grid for every instrument in the separately approved eligible cohort; Q_t=0 rows count as observed scans. If the separately approved cohort is empty, there are zero eligible cohort-days and B is not evaluable; do not interpret the empty set as a zero false-alert rate. If any eligible instrument is missing required scan intervals, that cohort-day is incomplete and is excluded from the B denominator, not treated as a zero-alert day. Also report false alerts per eligible instrument-day and per instrument. The budget is a validation constraint, not a measured capability or production guarantee. If no cutoff meets B, report no qualifying cutoff and the recall/false-alert frontier; do not relax B after inspecting results. Then freeze τ and cutoff before one final temporal-test and unseen-instrument report.

This selects a warning policy, not a production trading policy. Any policy that consumes the new probability requires separate research-lead approval, a reviewed production change, its own exact-head VM run, and #94/evidence authorization where applicable.

## 9. Compatibility and versioning proposal

No current version changes are made by this note. If the design is approved and later implemented:

- Create a distinct early-target configuration fingerprint covering: exact cohort/product-class policy, Q_t rules and 5m grid, H, τ definition, +5%/-6% barriers, stop-first collision, next-open anchor, target-candle-close upper-bound time, missing/censored-window exclusions, corporate-action coverage identity/revision, and event episode/re-arm algorithm.
- Version the four-state label contract and its sampling/eligible-row fingerprint independently of the existing full-horizon surge-label fingerprint. Preserve all existing full-horizon v5 labels unchanged.
- Use a separate early model identity/artifact contract. The current model-artifact schema is v2 and forecast schema is v2. If early probabilities are exposed in a future deployment, add a new additive model/forecast schema (proposed v3) or a separately typed EarlySurgeForecast. Do not overload v2 surge_probability. Carry cohort fingerprint, target/window ID, horizon, training cutoff, model ID/version and independent calibration provenance.
- Keep p_early nullable/not-applicable outside Q_t; do not serialize an out-of-domain early probability as zero.
- Version evaluator output for event IDs, episode metrics, window variants and execution coverage. Preserve legacy report fields and readers.
- Do not bump market-feature version unless a learned feature definition actually changes. Do not bump decision-policy version unless a later approved production decision consumes the early probability. The current full-horizon forecast and 0.70 decision behavior remain readable and unchanged.

## 10. Hand-computed synthetic boundary examples

These are acceptance examples for a future synthetic-only implementation, not measured market data.

### Q_t boundaries

Take a twelve-bar completed contiguous 5m base with L=100 and maximum base high=101. Width is (101-100)/100 = 1.00%, so the width boundary is inclusive. The late-entry bound is 100 × (1 + 0.05/3) = 101.666666…. A feature close exactly equal to that Decimal bound is eligible; any value greater by even the smallest representable Decimal is excluded. The feature candle is not included when computing L or base width.

A missing 5m candle, unfinished base candle, non-5m timeframe, L<=0, range just above 1%, or feature close above the bound is an explicit exclusion, not a negative class label.

### H/3 and fixed-window timing

Let H=60m, so H/3=20m. A target touch with a candle-close upper bound at 15m is:
- early for H/3=20m;
- late for fixed 5m;
- early for fixed 15m and fixed 30m.

A target at 20m exactly is early under H/3 because the boundary is inclusive. A target just beyond 20m is late under H/3. Under the recommended τ_H=min(H/3,15m), a target at 15m exactly is early; a target just after 15m is late.

Let H=24h. H/3 is 8h. A target at 45m is early under H/3 but late under fixed 5m, 15m and 30m. This is why H/3 must remain a compatibility benchmark rather than the only operational definition.

For H=15m, fixed 15m and 30m are the full horizon (not distinct early windows). H/3 and fixed 5m are both 5m. Deduplicate those identical targets and do not report the collapsed windows as separate early models.

### Barrier and four-state examples

Let P0=100; target=105 and stop=94.
- A candle high of 105.01 and low of 96 reaches target without stop: target state depends on whether its close-time upper bound is <=τ.
- A candle low of 93.99 occurs before any target: stop_first.
- A single candle with high 106 and low 93 touches both: stop_first because OHLC cannot establish favourable order.
- If neither barrier is touched and the complete H interval is observed, no_event.
- If the final H candle is absent or an interval is missing, exclude; do not label no_event.

A coherent model output such as (p_early, p_late, p_stop, p_no_event) = (0.20, 0.30, 0.10, 0.40) sums to one and implies p_any=0.50. Therefore p_early=0.20 cannot exceed p_any=0.50. These are arithmetic demonstration values, not fitted probabilities.

### Event and execution boundaries

Two qualifying warnings for the same `event_evaluation_id` count as one detection, credited to the earliest forecast actually available before the target. A forecast whose `generated_at` equals or follows the target-touch close-time upper bound is late/missed even if its `feature_as_of` precedes the target. `q_episode_id` remains independent of H/τ, and a separate evaluation ID is used for each H/τ variant. A second surge receives a new episode ID only after the latest outcome finalisation across every prior episode row/horizon and twelve qualifying reset bars.

Multi-horizon re-arm example: one Q episode contains row r0 and a later row r1. For a configured 24h horizon, r0 reaches neither barrier and its outcome finalises only at 24h expiry; r1 reaches the target at 10m. The episode re-arm time is the later 24h expiry, not r1's earlier target time. The twelve reset candles must start strictly after that expiry. If r0's 24h forward interval is missing, the episode remains unresolved/censored for re-arm and must not be treated as no_event.

Alert-budget example: three false early-alert episodes across 30 complete eligible-cohort UTC days produce B=3/30=0.1. A UTC day missing any required eligible-instrument scan is excluded from the denominator rather than counted as a zero-alert day. An empty approved cohort yields no evaluable cohort-days, not B=0.

A correctly predicted early event whose next positive ask is stale, missing, locked or makes the all-in debit exceed L × (1 + 0.05/3) remains a detected forecast but an unfilled/infeasible entry. Its order submission cannot precede `max(forecast.generated_at, first_future_candle.open_time)`; a quote received before that time cannot fill it. It must not be silently counted as a trade or assigned a free fill.

Synthetic delayed-forecast example: the first future candle opens at 10:05:00 and the forecast is generated at 10:06:00. An otherwise valid quote received at 10:05:30 is ineligible; the order may be submitted only at 10:06:00 and a fresh quote received at/after then may fill within the configured two-second lifetime. For event scoring, with a canonical target time of 10:10:00, a forecast generated at 10:09:00 receives one minute of warning lead; the same feature row forecast generated at 10:10:00 or later is late and receives no event credit.

## 11. Research context and what it does not prove

- Pindza (2026), “Microstructure alpha: hierarchical learning and cross-asset transfer in cryptocurrency markets”, uses over 3.4 million minute observations across six crypto assets and Binance Spot/perpetual venues. The paper reports weak predictive content, overfit for flexible gradient boosting under leakage controls, no strategy surviving standard exchange fees, and limited transfer across different cryptocurrencies. This supports a parsimonious baseline and explicit unseen-instrument testing, not profitability or a feature choice for this different +5% target. [Frontiers in Blockchain / DOI 10.3389/fbloc.2026.1811716](https://doi.org/10.3389/fbloc.2026.1811716).
- Kitvanitphasu et al. (published 2026), “Bitcoin wild moves: Evidence from order flow toxicity and price jumps”, reports an association between VPIN and future Bitcoin price jumps in its high-frequency sample. This supports treating order-flow toxicity as a candidate ablation, not as proof it predicts this Spot label or transfers to the proposed cohort. [DOI 10.1016/j.ribaf.2025.103163](https://doi.org/10.1016/j.ribaf.2025.103163).
- Yèche et al. (ICML 2023), “Temporal Label Smoothing for Early Event Prediction”, treats temporal dependencies and event recall at low false-alarm rates as central to early-event prediction. Its tasks are not crypto trading; it supports evaluating event recall and warning timing instead of counting many adjacent rows as independent successes. [PMLR 202:39913–39938](https://proceedings.mlr.press/v202/yeche23a.html).
- scikit-learn's calibration documentation explains that Brier/log-loss scores mix reliability, resolution and uncertainty, and that multiclass temperature scaling uses softmax(z/T) with T fitted by held-out log loss. Use these as calibration methods/diagnostics, not as a substitute for classwise reliability and temporal audit. [Probability calibration, section 1.16](https://scikit-learn.org/stable/modules/calibration.html).

## 12. Synthetic acceptance checklist for a future implementation

Before any model implementation is proposed for production, a separate synthetic-only implementation task should test:

1. Q_t at exact boundaries: twelve bars exactly, width exactly 1%, feature close exactly at the lower-third cap; epsilon-above exclusions; feature candle excluded from base calculation.
2. Incomplete/gapped/unfinished/non-5m/corporate-action-ineligible rows excluded with explicit reasons and never assigned no_event.
3. All eligible Q_t rows included regardless of forecast, event outcome or eventual execution; no positive-only sampling.
4. First future candle target, just-before/at/just-after each τ, H/3 and fixed 5/15/30 boundary mapping, target after H, stop before target, same-candle collision and no-event.
5. Four-state probabilities sum to one, are finite and bounded, and p_early <= p_any by derivation.
6. Missing class support returns insufficient/unavailable and uncalibrated status; no oversampling/fabricated class examples.
7. Independent training normalization, softmax fitting and calibration-fit temperature; no full-horizon weight/temperature reuse; calibration audit and test untouched.
8. Stable horizon-independent q_episode_id, separate event_evaluation_id per H/τ, no cross-horizon pooling, re-arm only after the latest outcome finalisation across every prior row/horizon, twelve non-overlapping reset bars, and no re-arm from incomplete outcomes.
9. Same row IDs, event IDs, instrument holdout and split cutoffs reused across all τ variants; full H outcome windows purged even for short τ.
10. Event recall denominator and numerator hand-computed; false early-alert episodes per complete instrument-day; separate late-only, stop and no-event false-alert causes; explicit N=1 reporting.
11. Point-in-time ask/bid, stale/future/mismatched/locked quote rejects, fee/slippage once, tick/lot and min filters, per-fill all-in cap, partial/unfilled expiry and no ledger mutation after rejected fills.
12. Forecast event recall remains independent of execution feasibility; no missing quote or filter becomes a free fill or a zero-cost return. Warning availability must use forecast.generated_at; order submission must use max(generated_at, first_future_candle.open_time), with a delayed-generation quote regression.
13. Hand-compute B using complete cohort UTC days only; missing scan slots must mark the day incomplete, not create a zero-alert day. Verify both the aggregate B=0.1 constraint and separate per-instrument-day rates.

## 13. Research-lead decisions recorded and remaining gates

1. **Early window accepted for validation:** τ_H=min(H/3,15m) is the primary candidate; retain H/3 and distinct fixed 5m/15m/30m challengers, deduplicating equivalent/full-horizon windows. No production target or threshold is frozen.
2. **Four-state baseline accepted as first candidate:** regularised deterministic multinomial logistic/softmax, only when natural class support is adequate in training, calibration-fit and audit partitions. No class merging, fabricated examples or oversampling to force support; otherwise output remains unavailable/insufficient.
3. **Episode identity/re-arm corrected:** horizon-independent `q_episode_id`; separate `event_evaluation_id` per H/τ; re-arm after the latest outcome-finalisation time across all prior episode rows and configured horizons plus twelve non-overlapping reset bars.
4. **Forecast-availability timing accepted:** warning time and lead time use `forecast.generated_at`; actual order submission is `max(forecast.generated_at, first_future_candle.open_time)`. See W1 H-008/H-009 handoffs in PR #354.
5. **False-alert budget pre-registered:** B=0.1 false early-alert episodes per fully observed eligible-cohort UTC day on the validation-audit interval. No quote-coverage floor is selected yet; any such floor must be fixed before eligible data are examined.
6. **Hard data gate remains:** no early model may be trained or evaluated until a non-empty exact ordinary-crypto cohort and supported source-coverage interval are separately approved and issue #94 is accepted. The current admitted historical exact-symbol set remains empty.

## Safety, limitations and explicit non-actions

- Design/research only. No application code, production labels, features, model artifacts, inference, decision policy or evaluation implementation changed.
- No owner-local manifest, archive, database, WAL/SHM, catalogue, settings, runtime, registry, paper ledger, account history or credentials were accessed or changed.
- No quote capture, training, backfill, replay, out-of-sample evaluation, candidate promotion, private API, testnet or live order was run.
- No historical symbol is admitted; no predictive, execution or economic result is produced.
- Keep APP_MODEL_TRAINING_ENABLED=false, TRADING_MODE=paper, LIVE_TRADING_ENABLED=false, and private exchange credentials blank.
- Issue #94 remains OPEN / NOT ACCEPTED. This design decision does not itself authorize implementation; a separate implementation approval and the #94/evidence gate are required before any owner-data or real-data work.
