# Early-surge forecast design — Q_t conditional, ordinary crypto Spot

Date: 25 December 2026  
Issue: [#344 — production early-surge forecast design](https://github.com/NOMORE-M/crypto-ai-trader/issues/344)  
Design baseline: main at d800a0f16c8115626208f23cf45c45e39728dab0.  
Cohort dependency: [#347 proposal / PR #352](https://github.com/NOMORE-M/crypto-ai-trader/pull/352), merged at d800a0f16c8115626208f23cf45c45e39728dab0.

## Disposition and scope

This note proposes an independently fitted early-event forecast conditional on the quiet-base population Q_t. It is a design deliverable only. It does not approve production labels, features, model artifacts, inference, decisions, training, replay, evaluation, threshold changes, promotion or live activity.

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

**Recommended candidate primary cutoff:** τ_H = min(H/3, 15m). This retains the current first-third reference as an upper bound while preventing an "early" label from stretching beyond a 15-minute action window. It gives 5m for H=15m, 10m for H=30m, and 15m for H>=1h. This is a design recommendation for research-lead approval, not a frozen production threshold.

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

Row-level Q_t labels overlap: adjacent feature times can describe the same underlying upward move. Counting each successful row as a separate event inflates the recall denominator and gives repeated warnings credit for one price excursion. The model score must not define the event identity.

**Proposed deterministic episode definition for research-lead approval:**

1. Key data by exact exchange, market type, product type, symbol and 5m timeframe. Walk the full completed feature-time grid chronologically and calculate Q_t without forecasts.
2. A Q episode begins at the first Q_t=1 row after a re-arm. Consecutive Q_t=1 rows on consecutive 5m feature timestamps remain in the same episode. A gap, invalid row or Q_t=0 ends the active run.
3. A Q_t=0 row or data gap ends the active run but does not by itself permit a new event. For re-arm, first wait for the episode's canonical terminal time: the earliest stop/target barrier time among its rows, or the full H expiry when no row has a barrier event. Then require twelve contiguous completed 5m candles whose open times are strictly after that terminal candle/expiry, whose combined range is <=1%, and whose low is positive; the following completed feature candle must close <= the new low × (1 + 0.05/3). Those twelve reset candles cannot overlap the prior episode's terminal candle or its earlier base. Only the next valid Q_t row can start the next episode. If no such reset occurs, do not create another event.
4. The stable episode key is the exact instrument identity + timeframe + horizon + episode-start feature_as_of timestamp. The persisted/reporting event_id is a SHA-256 of that canonical key. The rule is deterministic, uses no model output and must be fixed before any evaluation.
5. For each episode, collect all valid Q_t rows and their first-target/stop outcome times. An episode is an early event if at least one row in that episode has an early_target under the chosen τ. Count it once. Retain the earliest canonical target-touch close-time upper bound as the event time and retain all source row IDs for audit. A late-only episode remains a full-horizon surge but is not an early event.
6. A warning is valid only when its Q_t feature_as_of is strictly before the canonical event target time and the event target lies within τ from that row's next-candle-open anchor. For each event, count at most one true detection: the earliest valid threshold-crossing warning. Keep later alerts for diagnostics, not extra true positives.
7. A threshold-crossing episode with no early_target is one false early-alert episode, classified separately as late_target-only, stop_first or no_event. Count false alarms per complete eligible instrument-day and report the denominator of complete scan days; a day with missing scans must not dilute the rate.

The event episode/re-arm algorithm is itself a target contract and needs research-lead review before implementation. Synthetic cases must prove: repeated Q_t alarms for one surge count once; a late-only event is not early; an event after a valid re-arm gets a new event_id; overlapping horizon rows do not double count one event; and a warning at or after target touch cannot capture that event.

### Event metrics

Primary:
- event recall = distinct eligible early-event episodes with at least one valid pre-event warning / all distinct eligible early-event episodes;
- false early-alert episodes per complete eligible instrument-day;
- warning lead time = canonical target-candle close-time upper bound minus earliest valid warning feature_as_of, strictly positive;
- first-warning timestamp, event timestamp, base-low candle/time, horizon H, cutoff τ and exact product identity for each N=1/case-level event.

Also report row-level early/late/stop/no-event precision/recall, class confusion matrix, p_early and p_any calibration, multiclass Brier/log loss, per-class reliability, false warnings by UTC time window and instrument, and support/exclusion counts.

Keep the existing Entry-low quality / Capture ratio / Exit giveback / MAE / base-low lead-time metrics as separate execution diagnostics. The existing contract defines base-low lead as signal feature time relative to the candle containing L; do not silently relabel it as event-warning lead time. Preserve exact case-level results for N=1 with an explicit small-sample caveat. Do not impose >=70% observed trade precision, win rate, or an executed-trade count as the primary success criterion.

## 6. Splits, purging and leakage controls

Build the eligible candidate grid from every declared feature snapshot for every exact approved instrument before looking at labels or predictions. Assign stable row IDs and Q episode IDs once. For each horizon, derive a single chronological partition map and reuse the same row IDs, episode IDs, cutoffs, held-out instruments and exclusions for H/3, fixed 5m/15m/30m, recommended τ_H and all feature ablations.

Use the current chronological 70% training / 15% validation / 15% temporal-test structure and whole-instrument holdout keyed by full exchange/market/product/symbol provenance. The current training configuration's default instrument holdout is 20%; do not relax the holdout merely because the bounded cohort is small. If there are too few exact approved instruments or timestamps to retain distinct train, calibration-fit, validation-audit, temporal-test and unseen-instrument groups, report insufficient support instead of weakening the split.

Purging must use the **full H outcome-finalisation interval**, not only τ. Even when the early target is defined by 5m/15m/30m, the late_target and no_event states cannot be known until the entire H has elapsed. For each exact instrument/timeframe/horizon, remove overlapping forward outcome windows and require every retained row's outcome_end_time to be strictly before the next partition boundary (including any separately declared embargo). The current additional embargo default is zero; state this explicitly, and any non-zero embargo must be frozen before test inspection.

Fit scaling/model weights only on training; calibration only on an earlier purged validation subset; audit on later validation rows; test/unseen instruments only once after all target/window/model/cutoff choices are frozen. Never choose thresholds on final test or unseen-instrument rows. Never use future candles, future corporate-action knowledge, post-cutoff product membership or future quote events in features.

## 7. Execution feasibility as a separate axis

A forecast event is counted as detected whether or not it can be traded; executable entry is then assessed separately. For each earliest valid warning, evaluate a new paper-only order attempt with the matching instrument and time:
- use a positive, non-crossed point-in-time ask for BUY and bid for SELL/exit; a BUY consumes ask and that ask already includes displayed spread;
- quote receive time must be at/after order submission and no later than simulated fill time; enforce the existing maximum quote age (2 seconds in the synthetic evaluator); never use a future, stale, mismatched or locked quote;
- enforce tick, lot, minimum quantity/notional and the decision's maximum_entry_unit_cost; calculate the cap from Q_t's L × (1 + 0.05/3);
- apply slippage once, round BUY execution price up and quantity down, add one entry-side fee, and compare the complete all-in per-unit debit with the cap before any fill/accounting mutation; do not add spread twice or double fees;
- record partial fills, unfilled remainder and expiry/cancellation (the existing synthetic execution contract uses a 2-second order lifetime); never assume the requested quantity fully filled;
- use the existing paper LONG protective path (initial 6% stop, trailing activation +5%, trailing distance 2%, horizon-close fallback), preserving conservative candle ordering. Do not introduce a second matcher.

Report (a) event recall, (b) warning lead time, (c) quote/filter coverage, (d) entry fill feasibility, (e) partial/unfilled rates, and (f) after-cost outcomes separately. A forecast can be correct and still be unfillable because the next ask is stale, unavailable, above the all-in cap or fails a filter. Withhold aggregate after-cost expectancy if any selected signal lacks complete quote/filter-based execution evidence, as required by the existing contract. These are paper/synthetic estimates, not exchange-fill or live-performance evidence.

See [model_signal.md — execution/cost/metric contract](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/docs/contracts/model_signal.md#L160-L230), [surge_evaluation.py — quote timing and execution](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/src/crypto_trader/surge_evaluation.py#L325-L450), and [trading_execution.py — capped paper BUY matching](https://github.com/NOMORE-M/crypto-ai-trader/blob/d800a0f16c8115626208f23cf45c45e39728dab0/src/crypto_trader/trading_execution.py#L3405-L3690).

## 8. Validation-only window and probability-cutoff selection

The legacy 0.70 threshold remains attached only to the full-horizon benchmark. It is not copied as an early-probability threshold and is not interpreted as empirical precision.

Before any eligible data is examined, the research lead must pre-register:
- the selected candidate window family (recommended τ_H, plus H/3 and fixed-window challengers);
- the maximum acceptable false early-alert episode budget B per complete eligible instrument-day;
- any minimum quote/filter coverage requirement for reporting executable outcomes;
- the candidate probability-cutoff grid and tie-breaking rule.

For each candidate τ, fit and calibrate independently. Evaluate a frozen probability-cutoff grid on the validation-audit partition only. Choose the cutoff with the highest event recall while satisfying the pre-registered false-alert budget B; tie-break by lower false-alert rate, then longer median warning lead, then higher cutoff. Do not optimise observed trade precision/win rate or maximize partial-subset PnL. If no cutoff meets B, return no approved decision threshold and report the validation frontier. If B has not been specified, report the recall/false-alert frontier and do not choose a production cutoff. Then freeze τ and cutoff before one final temporal-test and unseen-instrument report.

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

Two qualifying warnings for the same Q episode and one target episode count as one detected event; only the earliest valid warning is credited. A warning whose feature_as_of equals or follows the target-touch close-time upper bound is not a pre-event detection. A second surge after the defined 12-bar quiet-base re-arm receives a new event ID.

A correctly predicted early event whose next positive ask is stale, missing, locked or makes the all-in debit exceed L × (1 + 0.05/3) remains a detected forecast but an unfilled/infeasible entry. It must not be silently counted as a trade or assigned a free fill.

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
8. Stable Q episode IDs and re-arm; adjacent warnings count once; a new quiet-base reset produces a new event; earliest warning must be strictly before target.
9. Same row IDs, event IDs, instrument holdout and split cutoffs reused across all τ variants; full H outcome windows purged even for short τ.
10. Event recall denominator and numerator hand-computed; false early-alert episodes per complete instrument-day; separate late-only, stop and no-event false-alert causes; explicit N=1 reporting.
11. Point-in-time ask/bid, stale/future/mismatched/locked quote rejects, fee/slippage once, tick/lot and min filters, per-fill all-in cap, partial/unfilled expiry and no ledger mutation after rejected fills.
12. Forecast event recall remains independent of execution feasibility; no missing quote or filter becomes a free fill or a zero-cost return.

## 13. Research-lead decisions requested

1. Approve or revise the recommended early cutoff τ_H=min(H/3,15m), while retaining H/3 and fixed 5m/15m/30m challengers.
2. Approve the deterministic Q-episode/event ID and 12-bar quiet-base re-arm definition, or supply a replacement event segmentation rule before implementation.
3. Approve the four-state deterministic softmax baseline as the first architecture, conditional on synthetic correctness and adequate natural class support; retain competing-risk hazard as a later option.
4. Pre-register the false-alert episode budget B and any execution-coverage floor before validation-based probability cutoff selection.
5. Confirm that no early model can be trained/evaluated until a non-empty exact ordinary-crypto cohort and source-coverage interval are separately approved; current admitted symbol set remains empty.

## Safety, limitations and explicit non-actions

- Design/research only. No application code, production labels, features, model artifacts, inference, decision policy or evaluation implementation changed.
- No owner-local manifest, archive, database, WAL/SHM, catalogue, settings, runtime, registry, paper ledger, account history or credentials were accessed or changed.
- No quote capture, training, backfill, replay, out-of-sample evaluation, candidate promotion, private API, testnet or live order was run.
- No historical symbol is admitted; no predictive, execution or economic result is produced.
- Keep APP_MODEL_TRAINING_ENABLED=false, TRADING_MODE=paper, LIVE_TRADING_ENABLED=false, and private exchange credentials blank.
- Issue #94 remains OPEN / NOT ACCEPTED. Explicit research-lead design approval is required before implementation; separate evidence authorization is required before any owner-data or real-data work.
