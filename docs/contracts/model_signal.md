# Model signal contract

**Status:** source-derived interface contract; descriptive, not an approval to trade.  
**Owner:** Worker 2 (model/data contract); Worker 1 owns execution and risk integration.  
**Source checked:** `src/crypto_trader/ai_prediction_decision.py`, `market_intelligence.py`, `learning_application.py`, and `trading_execution.py` on main `f60df830e893a925465cc83efbfd14c55b8aca73` (26 December 2026); issue #405 adds the paper forecast-to-order timestamp gate.

This document records the current surge-only interface, the merged W2-2b decision eligibility rule, and the W2 P0 maximum-entry-unit-cost extension. The cost cap is decision/order metadata, not a learned model feature, training change or authorisation for live trading.

## 1. Boundary and call sequence

The current prediction path is:

1. Market intelligence creates a `MarketAnalysis` containing an exact instrument, timeframe, quality report, feature set and context.
2. `PredictionFeatures.from_analysis(analysis)` rejects invalid or mismatched analysis and builds the version-neutral prediction input.
3. `PredictionModel.predict(features, horizon)` returns one `ModelForecast` for that horizon. The model call is inference-only; it must not train or mutate model state.
4. `TradeDecisionEngine.decide(...)` converts forecast probabilities, capabilities and an estimated round-trip cost into a `TradeDecision`.
5. `AIPredictionDecisionModule.predict(...)` coordinates freshness, model-time and data-quality checks, samples runtime inference completion from its injected clock, then returns a `PredictionAssessment`.

A `TradeDecision` is a model-derived proposal, not an order, position size, exchange-filter approval or independent risk approval. Every non-`NO_TRADE` decision retains `requires_risk_approval=True`.

## 2. Input contract

### PredictionHorizon

`PredictionHorizon(name, duration)` requires a non-empty name and positive duration. Runtime configuration separately requires requested forecast horizons to align with the configured candle timeframe; a target ending inside an OHLC candle is not a valid realised outcome.

### PredictionFeatures

`PredictionFeatures` carries:

- Exact `Instrument` identity and timeframe.
- Time-aware `as_of` timestamp, normalised to UTC.
- Positive `latest_close`.
- Past-derived return, SMA, RSI, ATR, realised-volatility and volume-ratio values.
- Optional `spread_percent` and `order_book_imbalance`.
- Trend/volatility regimes, trend strength, context confidence and normalised data-quality score.
- Optional named `additional_features`, where values are finite `Decimal` or `None`.

The constructor does not turn missing data into a measured zero. Missing values remain `None`; additional-feature names must match `[a-z][a-z0-9_.-]{0,127}`. The mapping is made immutable.

`surge.quiet_base_low_12_bars` is decision-only metadata. Market intelligence emits it only for a complete, contiguous 12-candle 5m quiet base (maximum `(base_high - base_low) / base_low` of 1%), using the twelve candles immediately before the feature candle. The feature candle is excluded. A runtime using a non-5m feature timeframe cannot supply this context from its feature series, so version 2 fails closed with `NO_TRADE` rather than inferring a differently sized window. `PredictionFeatures.from_analysis` removes this key from `PredictionFeatures.additional_features` before the model receives its input; `AIPredictionDecisionModule` extracts it separately from `MarketAnalysis.features` and passes it only to the decision engine.

`PredictionFeatures.from_analysis` requires:

- A valid quality report for the same instrument and timeframe.
- Feature and context instrument/timeframe identity to match the analysis.
- Feature and context `as_of` timestamps to match exactly.
- A positive latest close and finite optional numeric feature values.
- Quality score in [0, 100], converted to a fraction in [0, 1].

**Units:** returns and return targets use signed decimal fractions (0.01 means +1%). In contrast, `spread_percent` is stored in percentage points (0.20 means 0.20%, or 0.002 as a return fraction). Do not treat the spread value as a fraction or as a fee rate. Use only completed-candle features available at the feature cutoff; a quote received after that cutoff is not a valid input for that row.

### Model interface

The model port is:

```python
class PredictionModel(Protocol):
    def predict(
        self,
        features: PredictionFeatures,
        horizon: PredictionHorizon,
    ) -> ModelForecast: ...
```

The method is synchronous and inference-only. A model implementation must not fit, calibrate, register or otherwise mutate itself during prediction.

## 3. Forecast output contract

`ModelForecast` is one model output for one instrument/horizon, with:

- `generated_at` and `training_data_cutoff`, both time-aware and normalised to UTC.
- `surge_probability`, the upward-surge probability in [0, 1].
- `forecast_schema_version=2`, identifying the surge-only forecast contract.
- Signed decimal `expected_return`, `lower_return_bound` and `upper_return_bound`; lower cannot exceed upper.
- Non-empty model ID/version plus surge-calibration and registry-state metadata.

Schema-v2 forecasts expose no upward/downward directional probabilities or directional-calibration flag. The remaining probability mass is not a model output and must not be inferred as a neutral direction.

The expected return and interval are documented as gross returns from the configured LONG protective-exit path, before the evaluator deducts its estimated fees, slippage and spread. They are not a promise of executable fill price or realised account PnL.

Temporal invariants:

- `training_data_cutoff <= generated_at` is enforced by `ModelForecast`.
- The prediction coordinator requires `training_data_cutoff < features.as_of`.
- Forecast generation cannot precede the input feature timestamp and must be no later than the injected clock sampled immediately after inference (equality is allowed). The model-supplied `generated_at` field remains unchanged.
- `PredictionAssessment.inference_completed_at` is a separate runtime-only timestamp sampled from the injected clock immediately after the synchronous model call returns. `PredictionConfig.maximum_inference_delay` (default five seconds; equality allowed) is enforced against the measured synchronous call duration: the difference between the injected-clock samples taken immediately before and after `predict()`; input-feature age is checked separately by `maximum_feature_age_seconds`. There is no `generated_at - features.as_of` bound using `maximum_inference_delay`; `generated_at` remains event-time and must only satisfy its feature-ordering and not-future checks.
- Feature freshness is checked again after inference; an inference that makes the input too old is rejected.
- The coordinator rejects stale/future-dated features and quality scores below the configured minimum.
- The forecast horizon must equal the requested horizon.

### Paper order submission boundary (W2 issue #405)

The paper application keeps five moments separate: `features.as_of` is the completed feature-candle cutoff; `forecast.generated_at` is supplied by the model and is never rewritten; `training_data_cutoff` remains the model's training boundary; `inference_completed_at` is the runtime-only injected-clock sample immediately after synchronous inference; and `order_submitted_at` is the application clock sampled after the flat-position check. The application requires `order_submitted_at >= inference_completed_at`, `order_submitted_at >= forecast.generated_at` and `order_submitted_at >= first_future_candle_open`. The first future candle open is the last complete candle's inclusive `close_time + 1 ms`. A forecast that is not yet available, a candle that has not opened, or an expired horizon fails closed without submitting an order. The validated submission instant is copied to `OrderRequest.created_at`; `inference_completed_at` is an assessment/runtime field, not a `ModelForecast` schema-v2 field or persisted forecast rewrite.

**Model timestamp semantics:** `LinearPredictionModel.predict()` continues to set `generated_at=features.as_of` (`learning_application.py:1968`). That is historical/event-time stamping, not wall-clock inference completion, and it remains unchanged for forecast schema v2 and deterministic historical evaluation. The runtime coordinator now records `PredictionAssessment.inference_completed_at` from its injected clock after the synchronous model call and enforces the configured delay against that sample. The application also requires `order_submitted_at >= inference_completed_at`. Do not reinterpret `generated_at` as wall-clock proof; historical `ForecastEvaluationExample` and `ForecastEvaluator` continue to consume the original model-supplied event-time field.

For an ordinary application entry, `TradingExecutionModule.submit_order()` records the order before fetching its execution quote. The ordinary path does not pass the private prevalidated ticker override. The execution adapter therefore obtains a fresh quote after the submission call; `MarketTicker.observed_at` is the local quote-receive timestamp, distinct from the earlier analysis ticker. A source that returns a cached pre-submission observation would need to be rejected by the execution layer; W2 does not alter the W1-owned matcher in this change. Synthetic regression coverage asserts that execution quote receive times are not earlier than the submitted request timestamp.

## 4. Decision semantics

Decision-policy version 3 has one decision path: calibrated upward-surge proposals for LONG Spot. The defaults remain an upward-surge probability threshold of 0.70 and zero additional edge above estimated round-trip costs. These are policy defaults, not empirical evidence that the values are profitable. A proposal must also have the decision-only quiet-base low `L` from twelve completed, contiguous 5m candles, and the feature-candle close must satisfy `latest_close <= L * (1 + 0.05 / 3)`. A wider-than-1% base, incomplete/gapped 5m window or unavailable base low yields no usable context and therefore `NO_TRADE`.

A proposal is considered only when the instrument is active, the forecast is surge-calibrated, a finite non-negative round-trip cost estimate is available, the surge probability reaches the threshold, the instrument supports LONG, and expected return exceeds estimated costs plus the configured minimum edge. The forecast and decision contracts contain no directional-probability or directional-calibration fields; they cannot select or veto a surge proposal.

The engine never proposes SHORT. An inactive instrument, uncalibrated forecast, missing cost, below-threshold surge probability, missing base context, late feature close, unsupported LONG side or insufficient after-cost edge produces `NO_TRADE`. The surge-threshold-met reason is also recorded independently when the probability reaches threshold. The entry guard is evaluated against the completed feature-candle close; it does not assume an intrabar fill or change the next-candle-open execution rule in section 8.

New `TradeDecision` values carry `decision_policy_version=3`. Version 2 added the frozen one-third-of-target close guard; version 3 adds `maximum_entry_unit_cost`, an absolute positive `Decimal` in quote-currency units per one base-asset unit. For an eligible LONG proposal, the value is exactly `L * (1 + 0.05 / 3)`, where L is the low from the validated twelve-candle quiet base. The cap is present only on eligible LONG decisions; a v3 LONG without a positive cap is invalid. Versions 1 and 2 remain readable without a cap.

The application copies this cap to the new model-generated BUY `OrderRequest` and refuses to build a LONG BUY when the cap is missing. The field is deliberately not a learned feature and does not change the feature/model-artifact schemas. Legacy/manual `OrderRequest` values may still have a null cap so old persisted rows remain readable. W1 issue #331 / PR #341 is merged; the current paper matcher persists and restores the nullable Decimal cap and checks each capped BUY fill slice against a fresh positive ask before accounting mutation. This is paper-simulator enforcement only, not live-exchange fill evidence.

**Unit and cost basis:** the cap is a maximum all-in entry debit per base unit, not a return fraction or a round-trip cost. At the paper fill, use the actual BUY ask (the ask already includes the displayed spread), apply configured BUY slippage once, round the resulting execution price upward to `price_increment` when that increment is present, and add the single entry-side quote fee equivalent. With the current paper quote-fee model, all-in unit cost is `rounded_execution_price * (1 + fee_rate)`; compare it directly with the cap using `Decimal`. Do not add a second spread amount or double the two-sided fee/slippage estimate. If tick metadata is absent, do not invent an increment; compare the exact Decimal execution price the paper matcher uses. Reduce-only SELL orders never carry or use this entry cap. This contract describes paper simulation only; non-quote fee conversion and live execution are not established.

The dataclass default for a payload/constructor that omits `decision_policy_version` is version 1, preserving the readable legacy decision shape. The quiet-base value stays outside the learned feature mapping; feature schema and market-feature definition versions do not change.

## 5. Model feature and compatibility semantics

The current deterministic linear baseline is the benchmark. It uses training-partition means/scales for normalisation and fits only upward-surge and expected-return heads. Surge calibration parameters are fitted on validation data, while the held-out test partition is used for evaluation only.

Current model-artifact source constants on the checked main head:

| Contract | Current version |
|---|---:|
| Model-artifact schema | 2 |
| Forecast schema | 2 |
| Feature schema | 3 |
| Market-feature definition | 13 |
| Surge-label policy | 5 |
| Outcome-sampling method | 6 |
| Calibration method | 3 |
| Candidate evaluation | 3 |

W2-2b introduced decision-policy version 2 in PR #310; version 3 adds the maximum entry unit-cost cap described above. Decision-policy versions are runtime metadata, not model-artifact compatibility versions. Model-artifact schema 2 and forecast schema 2 are the surge-only contracts introduced by C4. The explicit legacy reader treats registry JSON without `model_schema_version` as schema 1, ignores the old directional weights/calibration fields, and keeps the row listable and decodable. A schema-v1 artifact is not calibrated for current inference, candidate fallback or promotion. Reading it does not rewrite the registry row, mutate the saved JSON or migrate/drop SQLite columns. Artifacts with incompatible feature/label/sampling/calibration definitions must not be silently routed or promoted. The registry and runtime compatibility gates are authoritative; do not infer compatibility from a model name or a successful JSON decode.

The application-decision SQLite table retains its historical `probability_up` and `probability_down` columns so existing rows remain readable. New schema-v2 decisions leave those legacy columns NULL; the columns are not dropped or backfilled.

Missing-feature semantics are part of the feature contract. The linear baseline records missingness indicators for base and selected additional features; a missing feature must not be fabricated as a numeric zero. Feature-family selection is based on training-available inputs and must not use test outcomes to select the family.

## 6. Evaluation and safety limits

The model signal contract does not establish profitable entry/exit timing. Surge calibration, surge discrimination, gross protective-path returns, and after-cost execution evidence are separate results.

The legacy evaluate_surge_universe() benchmark estimates spread from the feature-time quote joined to the feature row. It does not reconstruct bid/ask at each later fill or exit time, market depth, queue priority, market impact, partial-fill sequencing or actual historical exchange fees. A non-null feature-time spread must be strictly positive; locked or missing quotes are unavailable, not zero-cost fills. After-cost metrics remain unavailable unless every selected signal has a valid spread. The additional conditional evaluator and timestamped top-of-book replay are specified in §9; they do not reinterpret or replace this legacy benchmark.

Keep the regularised linear model as the measured benchmark. No accuracy, profitability, cycle-low detection, long-term accumulation success or live readiness claim follows from this interface definition.

## 7. Source and regression map

- `src/crypto_trader/ai_prediction_decision.py`: `PredictionHorizon`, `PredictionFeatures`, `ModelForecast`, `PredictionModel`, `DecisionPolicy`, `TradeDecision`, `TradeDecisionEngine`, `AIPredictionDecisionModule`.
- `src/crypto_trader/market_intelligence.py`: `MarketAnalysis`, `MarketFeatureSet`, `MarketContext`, validated candle/quote feature sources.
- `src/crypto_trader/learning_application.py`: `LinearModelArtifact`, `LinearPredictionModel`, `LinearModelTrainer`, `ForecastEvaluator`, compatibility gates.
- `tests/test_ai_prediction_decision.py`, `tests/test_market_intelligence.py` and `tests/test_learning_application.py`: input/output validation, temporal checks, quiet-base construction, abstention and model compatibility regressions.

W2-2b's separate implementation and regressions are proposed in PR #310; those changes affect decision eligibility only and do not alter the learned model feature schema or execution code.

## 8. Frozen sudden-surge evaluation protocol (W2-2)

**Status:** frozen before any new out-of-sample inspection. These are research-harness definitions, not a production decision-policy change or approval to trade. No owner-data result is implied.

### Horizons and scan observations

Use the eight configured 5-minute-base forecast horizons: **15m, 30m, 1h, 4h, 8h, 12h, 18h and 24h**. The one-bar 5m horizon remains research-only and is not included in the primary evaluation. A scan observation is one completed feature candle at a UTC timestamp, per exact instrument provenance key, with a forecast generated from information available no later than that feature cutoff. An instrument/horizon row with a missing or late forecast is not silently treated as a negative prediction.

### Quiet base, event and timing labels

A research candidate requires 12 contiguous, completed 5-minute candles immediately before the feature candle. This is a 60-minute quiet-base window. Let **L** be the minimum low in that window and **base-high** its maximum high. The window is quiet only when:

`(base\_high - L) / L <= 0.01`

This 1% width and 12-bar lookback are fixed starting assumptions for the harness; neither was selected from held-out results. The feature candle is the first candle after the base and is used only as a point-in-time signal observation. It is not included in the base or outcome path.

Entry is the next completed candle's open. A surge event occurs when a future candle high reaches **entry x 1.05** within the forecast horizon before any future candle touches **entry x 0.94**. A candle whose low touches the stop is treated as stop-first even when its high also reaches the target; OHLC cannot reveal intrabar order. A missing candle, incomplete horizon, non-aligned endpoint or invalid candle cadence makes that sample ineligible, not a negative event. **H** is the maximum high across the complete forward horizon. The production full-horizon binary surge-label remains v5; this separately versioned research-only Q_t four-state label contract is v2.

A completed 5m candle proves that a target was reached sometime within
[target-candle open, target-candle close], not at its close. If the candle
opens already at/above the target barrier, the touch is exact at open and
both bounds equal open. For the Q_t early label, the target is definitely
within tau only when the upper bound is <= outcome_start_at + tau; it is
definitely late only when the lower bound is > that deadline. An interval
straddling the tau deadline is excluded with
target_touch_time_overlaps_tau_boundary; if no row is definitely early and
a possible row is boundary-ambiguous, the physical Q episode is censored for
that H/tau rather than being labelled a miss, no_event or false alert.
Same-candle target/stop collision remains stop-first.

Keep outcome class separate from warning timing certainty. A warning is
definitely EARLY only when actual forecast_available_at is strictly before
target_touch_lower_bound_at; availability in [lower, upper) is AMBIGUOUS,
and availability at/after upper is LATE. Conservative lead is
target_touch_lower_bound_at - forecast_available_at; upper-bound lead is
descriptive only. Report EARLY / AMBIGUOUS / LATE / MISSING timing counts
and target interval width so the share of ambiguous candle-resolution
evidence remains visible.

### Point-in-time signal and late-entry rule

The model signal is a calibrated surge probability **at least 0.70** at the feature cutoff. As a research-only low-entry eligibility guard, the feature-candle close must be no greater than:

`L x (1 + 0.05 / 3)`

This caps the pre-entry move from the observed base low at one third of the +5% target (1.6667%); later candidates are counted as late-entry refusals, not successes. This cutoff is fixed for synthetic reference cases and later validation; it must not be adjusted after viewing held-out results. The lower-third eligibility guard is implemented in the production decision path (W2-2b / PR #310); it is an entry-eligibility check, not an early-event probability.

The naive breakout comparator signals when the feature-candle close is strictly above the maximum high of the same quiet-base window. It uses the same late-entry eligibility, next-candle entry, protective exit and costs. This comparator represents “enter on any base breakout”; it is not trained or calibrated. The buy-and-hold comparator enters at the same next-candle open and exits at the final close of the same horizon, using the same cost and filter assumptions.

### Executable entry, exit and costs

All prices, quantities and costs are `Decimal`. The reference quote budget is **100 quote units per signal**, solely to exercise exchange tick/lot/minimum filters; it is not a live sizing recommendation. Require a positive instrument price tick, quantity step and any supplied minimum quantity/notional to be met. Round BUY entry price **up** to the price tick and quantity **down** to the quantity step. If filter metadata is absent or the rounded order is below a minimum, mark the simulation unfillable; do not invent increments or round up size.

Use only a strictly positive, point-in-time full spread in percentage points, available no later than the feature cutoff. A spread of 0.20 means 0.20% and is divided by 100 once. Apply half the observed full spread on each side, plus **5 bps slippage per side**. Round SELL exit price **down** to the price tick. Charge **0.10% fees per side**. For one base unit, **E** is the rounded entry price plus its entry-side costs and fee (all-in unit cost); **X** is the rounded exit proceeds after its exit-side spread, slippage and fee (net unit proceeds). A missing, zero/locked or invalid spread does not become a free fill: after-cost selected-signal metrics are unavailable unless every selected signal has valid spread and filter metadata.

The exit is the existing paper LONG protective path: an initial **6% stop**, trailing activation at **+5%**, trailing distance **2%**, and horizon-close exit. A gap through an already active stop exits at the candle open; a stop touched intrabar exits at the stop price. A trailing watermark first observed in one candle becomes active only from the next candle; do not assume a favourable high-before-low order within that candle. The evaluator does not invent depth, queue priority, partial fills or an exit-time quote. It reports an OHLC/feature-time-spread estimate, not actual PnL.

### Success and evaluation metrics

For each confirmed surge, with **L** the quiet-base low, **H** the maximum forward high, **E** the all-in entry unit cost and **X** the net exit unit proceeds:

- **Warning recall:** count one episode when a forecast is definitely available before the target lower bound and the target interval is definitely within that row's tau.
- **Actionable-entry recall:** report separately from warning recall. Count one episode only when a definitely early warning is followed by a complete filled BUY whose actual fill is before the target lower bound, whose rounded fee-inclusive all-in unit value respects the persisted maximum-entry-unit-cost cap, and whose EQ is strictly below the frozen 1/3 limit. An unavailable/unfilled/late entry remains a warning but is not actionable.
- **Entry-low quality (EQ):** `(E - L) / (H - L)`. Zero means entry at the low; one means entry at the high. Lower is better. Include the actionable-entry EQ distribution.
- **Capture ratio (CR):** `(X - E) / (H - E)`, after fees. Higher is better.
- **Exit giveback (GB):** `(H - X) / (H - L)`. Lower is better.
- **Maximum adverse excursion (MAE):** `max(0, (E - minimum forward low) / E)`, a positive fraction measuring the deepest move below the cost-adjusted entry.
- **Lead time:** first-signal feature timestamp minus the close time of the base candle containing L. This is candle-resolution, not an intrabar low timestamp.
- **Entry cost versus move:** `(E - raw next-open) / (H - L)`, reported only when E and H are known.
- **Alert budget:** false positives per complete full-universe scan and per eligible symbol-day. A complete scan timestamp requires a forecast row for every instrument in the declared evaluation universe for that horizon.

Report precision and recall at 0.70, sample/event/selected-signal counts, false alarms, Brier score and 10-bin expected calibration error, EQ/CR/GB/MAE/lead-time distributions, entry-cost fraction, after-cost expectancy per selected signal, selected-signal spread/filter coverage, and drawdown. The drawdown diagnostic compounds the chronological selected-signal net returns in deterministic time/provenance order; it is a signal-sequence diagnostic, **not** a concurrently funded account portfolio drawdown. If any selected signal lacks a valid spread/filter-based execution, withhold the aggregate after-cost expectancy rather than averaging a partial subset.

Report each horizon separately, by UTC time window and by instrument. Entire instruments, keyed by exchange/market/product/symbol provenance, must be held out for unseen-instrument reporting. Within the fitted-instrument sample use chronological 70% training / 15% validation / 15% final test boundaries, purge overlapping outcome intervals per instrument/timeframe before splitting, and require forward outcomes to finish before the next partition (including the configured embargo). Fit/select/calibrate only on training/validation; do not tune the frozen rules on the final test or unseen-instrument set.

### Reference cases, tests and evidence boundary

First test the detector with a synthetic universe containing one quiet-base-then-surge symbol and at least five quiet symbols; only the surge symbol should produce a true event. The synthetic winner's entry-low quality must be below the frozen lower-third limit (EQ < 1/3), and the report must expose the base-low time/price and first-signal time/price. Hand-calculated cases must also cover a late candidate refused by the one-third guard, stop/target collisions, missing candle intervals, trailing activation only on the next candle, tick/lot rounding, missing/locked spread, minimum filters and incomplete scans/horizons. Compare model alerts with the naive breakout and buy-and-hold baselines.

The TOWNS/USDT reference case is an acceptance example, not a source of prices, timestamps or thresholds. Its replay uses public no-key Binance klines, a broad contemporaneous symbol sample, excludes TOWNS/USDT from any fitting and writes only to a dedicated gitignored directory. Do not run that real-data replay, model training, backfill or OOS evaluation until issue #94 is accepted and the task prompt explicitly contains `EVIDENCE: ON`. Until then, real-data/OOS results are **none produced**.


## 9. Quiet-base-conditional cohort and point-in-time execution replay (W2-3)

**Status:** approved for synthetic-only research-harness implementation. This section does not authorize a production early-surge model, production label/feature/forecast/decision-schema changes, training, promotion, or real-data replay. Issue #94 remains the separate owner-data gate.

### Conditional population Q_t

Build the cohort from the full completed feature-candle grid for each declared 5m Spot instrument, not from forecast alerts, positive events, or available model signals. For a feature cutoff t, Q_t=1 only when all of the following hold:

- The twelve immediately preceding bars are completed, contiguous 5m candles. The feature candle is excluded from the base.
- Let L be the minimum low across those twelve base candles. Require L>0 and (max(base high)-L)/L <= 1%.
- The completed feature-candle close is no greater than L * (1 + 0.05/3).

Every eligible Q_t=1 row is included whether or not a forecast exists and whether the future outcome is early, late, stop-first, or no-event. A valid quiet base with no event is a no_event negative. Insufficient history, non-5m data, unfinished bars, missing intervals, invalid low, excessive width, a feature close above the frozen limit, or an incomplete/gapped forward horizon is excluded with a reason; it is never silently converted to a negative. The feature candle's high/low cannot change base membership or L.

### Four mutually exclusive outcomes

For each configured horizon, anchor the future path at the next candle's open using the frozen +5% target and -6% stop. The first barrier event wins. If one OHLC candle touches both target and stop, classify stop_first; OHLC does not reveal a favourable intrabar order. A target is early_target when the close-time upper bound of its first target-touch candle, measured from the first future candle's open, is less than or equal to H/3. A later target before stop and within H is late_target. If neither target nor stop occurs by H, classify no_event. Incomplete forward history is excluded rather than labelled.

FourStateSurgeProbabilities represents one coherent distribution over early_target, late_target, stop_first, and no_event; its values must sum exactly to one. The conditional values are derived from that shared distribution:

- P(early|Q_t) = P(early target)
- P(any surge|Q_t) = P(early target) + P(late target)

Therefore the early probability cannot exceed the any-surge probability. This is a research data-contract helper, not a fitted or calibrated production model. The existing full-universe production surge_probability and is_surge semantics remain unchanged.

### Q-episode identity, re-arm and event-level warning metrics (W2-11)

The synthetic cohort builder scans the full completed 5m feature grid independently of forecasts. Consecutive eligible Q_t=1 rows on contiguous feature timestamps form one Q episode. Q_t=0, an invalid row or a gap ends the active run but does not itself re-arm the instrument. The SHA-256 `q_episode_id` is derived only from exact exchange/market/product/symbol identity, 5m timeframe and the episode-start `feature_as_of`; it is independent of horizon, early window and forecast score. Each evaluation variant has a separate `event_evaluation_id=(q_episode_id,H,tau_id)`, and metrics are never pooled across H or τ.

A later Q episode is admitted only after every row in the prior Q episode has a complete outcome for every configured horizon. For each row/horizon, finalisation is the first target/stop barrier candle-close upper bound, or the full-H expiry when no barrier occurs. The re-arm boundary is the latest such timestamp across the entire prior episode. Any missing/gapped/incomplete forward path censors re-arm. The following Q row must have twelve contiguous completed reset bars with opens strictly after that boundary, positive L and combined width no greater than 1%; those bars cannot overlap the prior episode base or finalisation candle. That feature candle must also satisfy the ordinary Q_t close bound. Earlier Q_t rows encountered before re-arm remain excluded and do not create a second ID.

For each H/τ, an episode is an early event when at least one of its completed Q rows reaches +5% before the -6% stop and the target-candle close-time upper bound is within τ of that row's next-future-candle-open anchor. The earliest qualifying target upper bound is canonical. An event is counted once per `event_evaluation_id`; all row-specific outcomes and source row IDs remain available. Event recall is distinct detected early event IDs divided by distinct eligible early event IDs. A late-only, stop-first or no-event episode is one false early-alert episode when any row crosses the configured alert threshold no later than τ after that row's next-future-candle-open anchor; threshold crossings generated after the early-warning window are late alerts and are not charged to the early false-alert budget.

A warning is available at `QTEarlyForecastObservation.forecast_available_at`, not `ModelForecast.generated_at` or `feature_as_of`; the explicit availability DTO is required and must never be reconstructed from either timestamp. It is valid only when actual downstream availability is strictly before the canonical target time and that target is within τ from the warning row's next-future-candle-open anchor. At most the earliest valid threshold-crossing warning is credited per event ID; lead time is target upper bound minus actual forecast availability and must be positive. The Q-episode event evaluator's primary alert/false-alert budget and execution-row resolver use only `point.probabilities.early_probability`. No primary early cutoff is supplied by default; callers must explicitly provide a frozen `early_probability_threshold`. The separately reported legacy comparator thresholds `point.probabilities.any_surge_probability` at the frozen 0.70 full-horizon setting; this is independent of the configurable row-level `surge_probability_threshold`. The row-level `evaluate_surge_universe()` full-horizon `surge_probability`/ `model_signal` semantics remain unchanged. Early-target probability semantics, calibration-fit-only cutoff selection and frozen validation-audit procedure are versioned in [early_warning_threshold.md](early_warning_threshold.md).

False-alert-per-day denominators use only UTC days with the full expected 288 completed 5m feature scans for every declared eligible instrument. Q_t=0 feature scans count; absence of a model forecast at a completed scan is not itself a scan gap. A missing candle/scan slot makes that cohort-day incomplete and excludes it. An empty approved instrument cohort has zero evaluable days and an unavailable false-alert count/rate, not a zero false-alert result. The frozen validation budget is B=0.1 false early-alert episodes per complete eligible-cohort UTC day; also report per eligible instrument-day and per instrument. No qualifying days means the budget is not evaluable. Incomplete episode outcomes are censored, never assigned to no_event or counted as false alerts.

The new event-level report is separate from the existing row-level `evaluate_surge_universe()` report. It is deterministic synthetic evaluator code only: no production model, feature, label, forecast, decision, training, calibration fitting, cutoff selection, market/OOS evaluation, promotion or live behaviour is changed or authorized. These metrics are a correctness contract, not an estimate of market performance.

### Shared temporal and instrument partitions

build_surge_conditional_cohort() produces stable row IDs independent of the outcome state and does not require a forecast. split_surge_conditional_cohort() creates one row-ID-to-partition map to reuse for every target comparison. Per horizon, fitted instruments use chronological 70% training / 15% validation / 15% temporal test boundaries. The validation interval is divided chronologically into an earlier calibration_fit subset and a later validation_audit subset. Entire instruments marked as held out are assigned only to unseen_instrument_test.

Split cutoffs are derived from the sorted unique `feature_as_of` timestamps across fitted instruments for each horizon; multiple eligible instruments at one feature time count once. A minimum of 12 distinct feature timestamps is required (not merely 12 rows); otherwise fitted-instrument rows are excluded as `insufficient_temporal_support`. The approved fractions are frozen at 70% train / 15% combined validation / 15% temporal test. Whole-timestamp rounding is deterministic; validation contains at least two distinct times and is divided chronologically into earlier calibration_fit and later validation_audit subsets. The split helper rejects attempts to override the 70/15/15 fractions. Entire held-out instruments remain assigned only to unseen_instrument_test.

The split helper assigns rows only; it does not fit normalization, train a model, or fit calibration. A future approved model implementation must fit normalization/model parameters on training rows only, fit calibration on the earlier purged validation subset, audit calibration on the later validation subset, and reserve temporal/unseen-instrument rows for untouched evaluation. The default additional embargo is zero, but every row's complete forward outcome window must end strictly before the next partition boundary. Overlapping outcome windows are purged per instrument provenance, timeframe, horizon and partition. All target comparisons must reuse the same eligible row IDs, cutoffs, held-out instruments and assignments. Any non-zero embargo must be declared and frozen before evaluation.

### Timestamped top-of-book execution replay

SurgeExecutionQuoteEvent carries the instrument, quote receive timestamp, simulated fill timestamp, bid/ask prices and displayed bid/ask quantities. Keep these moments separate from the feature cutoff, signal generation, order submission, exit trigger and every individual fill. simulated_fill_at is a synthetic test input and must not be represented as a real exchange timestamp.

An execution quote is eligible only for the exact instrument, when it was received at or after the order submission time, no later than its simulated fill time, and no more than the configured quote-age limit old at fill time (default 2 seconds). The bid and ask must be positive and non-crossed, and the side's displayed quantity must be positive. Otherwise the event is ignored with an explicit reason; no quote or a stale/future/mismatched quote never becomes a free fill. Within one simulated order, repeated normalized UTC receive timestamps for the exact instrument are rejected even when their simulated fill timestamps differ: one top-of-book observation cannot supply its displayed size more than once.

Each simulated market order has a frozen two-second time-in-force, inclusive through `order_submitted_at + 2 seconds`. At that expiry, any unfilled remainder is cancelled; quote events after expiry cannot fill it. Partial fills before expiry remain recorded, and any later attempt must be represented by a separately submitted order. The result exposes `order_expires_at`, raw `requested_quantity`, lot-rounded `rounded_quantity`, filled quantity and remainder; `unfilled_quantity` is measured against `rounded_quantity`.

- BUY consumes the ask; SELL consumes the bid. The displayed ask/bid already includes the spread, so do not add a second spread adjustment.
- Apply adverse slippage once per side (the frozen harness default is 5 bps), round BUY execution price up and SELL execution price down to the instrument price tick, and round quantity down to the lot step. Missing or invalid tick/lot metadata makes the order unfillable; do not invent filters.
- Charge one 0.10% fee per filled side/slice in this frozen harness. The BUY all-in unit debit is rounded_buy_price * (1 + fee_rate).
- For a conditional BUY, enforce the maximum all-in unit debit L * (1 + 0.05/3) before recording each fill slice. A later over-cap quote rejects only that slice; any earlier partial fill remains visible and the unfilled rounded remainder is retained. SELL orders do not use the entry cap.
- Each fill records the quote receive time, simulated fill time, side, rounded price, quantity and fee. The order result preserves filled and unfilled quantity, status, rejection reason and first executable quote receive time.

The exit trigger follows the frozen conservative OHLC protective path: 6% initial stop, trailing activation at +5%, 2% trail, with a watermark raised inside one candle active only from the next candle. A gap through an active stop uses the candle open; an intrabar stop touch uses the stop price and candle-close timestamp as its upper bound; otherwise the horizon close is the trigger. Only SELL bid quotes received at/after the trigger and within the horizon can fill the exit. If the entry fills after a future candle has opened, that candle's pre-fill OHLC path is not reused; evaluation starts from a complete candle opening at/after the latest entry fill.

A net return is reported only when both entry and exit orders are fully filled and all unit costs are known. Missing quotes, invalid filters, partial orders, unfilled remainder, over-cap rejection, or unavailable exit fills leave net return unavailable rather than treating a simulated position as free. The legacy feature-time-spread benchmark remains separate.

### Evidence and limitations

This is a deterministic, top-of-book-only synthetic replay. Displayed size is only a synthetic upper bound on each slice. It does not model full order-book depth, queue priority, network delay, partial-fill market impact, intrabar tick paths, historical fee tiers, actual exchange fills, or a concurrently funded portfolio. Quote-event simulated_fill_at values must be explicitly supplied by the synthetic fixture. The result is an execution-path diagnostic, not real PnL, market performance, OOS evidence, or a live-readiness claim.

No owner database/store, .env, credentials, archived history, corporate-action catalogue, paper ledger or model artifact may be read for this task. No training, backfill, real-data replay or OOS evaluation is permitted while issue #94 is open and absent an explicit EVIDENCE: ON authorization.
