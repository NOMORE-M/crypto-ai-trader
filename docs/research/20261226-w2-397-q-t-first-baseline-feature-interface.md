# W2-397 — Q_t first-baseline feature/data interface

**Status:** accepted design/specification plus a separately authorised isolated Q_t feature-row implementation under issue #413; not a production implementation approval.  
**Source baseline:** current main `dad53938799333e6978dea93b269affb9ed3a264` (W2 PR #402 merged).  
**Depends on:** accepted design #344/#353/#356, synthetic evaluator #362/#358, and the point-in-time source audit in #392.  
**Scope:** exact input/forecast/evaluator interface plus a synthetic-only test plan. The base #397 change is documentation-only; issue #413 separately authorises the isolated feature-row builder and synthetic tests, with no production model, label, inference, decision or execution behavior changes.

## 1. Contract decision

Freeze a **Q_t-specific research feature schema v1** containing seven candle-derived signal values and seven explicit missingness bits. It is deliberately separate from the current production feature/model/forecast schemas and from the existing full-horizon `surge_probability` output.

**Ordered continuous values:**

1. `return_1`
2. `return_3`
3. `trend_strength`
4. `rsi_fraction`
5. `atr_fraction`
6. `realised_volatility_20`
7. `log_volume_ratio_20`

Append one binary `<key>.is_missing` value for each continuous key, in the same order. The fixed v1 vector is therefore 14 columns: all seven continuous values first, then all seven missingness flags. The row's instrument, timeframe, feature cutoff, Q_t eligibility context, horizon and timestamps are metadata/labels—not vector columns.

Use only a source-backed ordinary-crypto Binance Spot identity admitted by a later cohort decision, fixed `5m` timeframe, and 21 consecutive, completed, aligned candles ending at the feature candle. The 12-bar Q_t base sits immediately before the feature candle. All seven values are derived from the same candle series; no ticker, book, provider observation or spread is in v1.

This shortlist is an interface proposal. No historical exact ordinary-crypto identity is currently admitted under #347's source-completeness standard; bStocks/tokenised securities remain excluded and unknown historical symbols remain excluded. Synthetic fixtures are the only population available to plan against.

## 2. Exact feature definitions

All source values below are finite `Decimal`s from completed Binance Spot 5m klines. Returns and price-normalised indicators are **dimensionless decimal fractions** (0.01 means 1%); realised volatility is the standard deviation of 5m simple returns per bar, not annualised. `rsi_fraction` is in [0, 1]. `log_volume_ratio_20` is a dimensionless natural-log ratio.

| Vector key | Source and exact transform | Lookback / unit | Missingness and zero semantics |
|---|---|---|---|
| `return_1` | `MarketFeatureEngine._return(closes, 1)` = `C[t] / C[t-1] - 1`. | Two completed closes; signed decimal return. | Required for an eligible row. A measured flat return is `0`, not missing. |
| `return_3` | `MarketFeatureEngine._return(closes, 3)` = `C[t] / C[t-3] - 1`. | Four completed closes; signed decimal return over three 5m bars. | Required for an eligible row. A measured flat return is `0`. |
| `trend_strength` | Existing `MarketContextEngine.classify()` value = `SMA5 / SMA20 - 1`, where each SMA is a simple arithmetic mean of completed closes. Do not also encode the thresholded `trend_regime` or two redundant SMA-distance columns. | 20 completed closes; signed decimal fraction. | Required for an eligible row. A flat trend is `0`. |
| `rsi_fraction` | `rsi_14 / 100` on exactly the final 15 closes: 14 close changes and one arithmetic 14-change seed; no older recursive state or updates beyond this fixed window (#413). Flat sequence returns RSI 50; positive gain with zero loss returns 100. | 15 completed closes; [0, 1]. | Required for an eligible row. RSI 50 on a flat sequence is `0.5`, not missing. |
| `atr_fraction` | `atr_14 / C[t]`. ATR uses true range `max(high-low, abs(high-prev_close), abs(low-prev_close))` on exactly the final 15 candles: 14 true ranges and one arithmetic 14-range seed; no older recursive state or updates beyond this fixed window (#413). | 15 completed candles; non-negative price fraction. | Required for an eligible row. A zero-range series can validly produce `0`. |
| `realised_volatility_20` | Population standard deviation of the 20 simple close-to-close returns across `C[t-20] ... C[t]`: `sqrt(sum((r[i]-mean(r))^2)/20)`. No annualisation and no log-return substitution. | 21 completed closes; non-negative per-5m-bar fraction. | Required for an eligible row. A flat series validly produces `0`. |
| `log_volume_ratio_20` | `ln(1 + V[t] / mean(V[t-20:t]))`, using **base volume**; the baseline is the previous 20 bars and excludes the feature bar. In the current numerical adapter use `math.log1p(volume_ratio_20)` after finite non-negative validation, matching the existing encoder transform. | 21 completed bars; natural-log of a dimensionless ratio. | If the previous-20 mean volume is zero, retain raw value `None` and set its missing bit to `1`. If the baseline is positive and current volume is zero, the value is valid `0` with missing bit `0`. |

### Fixed missingness and numeric encoding

- All seven raw values are persisted as finite numeric values or `None`; never overwrite a missing source value with a measured zero.
- For a valid 21-candle row, the first six keys above are required. If any is unexpectedly `None`, non-finite or outside its mathematical domain, fail closed and exclude the row with a reason. Do not conceal a broken indicator with imputation.
- `log_volume_ratio_20` is the one expected optional value: its previous-20 base-volume denominator may be zero. Encode its missing bit as `1`; when present, encode it as `0`.
- For the model matrix only, fit the mean/scale of each continuous key using **non-missing training-partition values only**. A missing optional value is imputed to that training-only mean, which maps to zero after normalisation. The missingness bit is exactly `1.0` or `0.0` and is not z-score normalised. Persist the raw `None` separately.
- A real numeric zero always has its corresponding missing bit `0`. No NaN/Infinity, forward fill, cross-instrument fill, test-set mean, or future value is allowed.

## 3. Source, row identity and feature cutoff

| Interface element | Frozen contract | Current source evidence / limitation |
|---|---|---|
| Instrument | Exact Binance Spot identity tuple `(exchange_id, market_type, product_type, symbol)`; expected ordinary crypto Spot, `timeframe='5m'`. Keep base/quote/filter metadata attached to the instrument row but do not learn from identifiers. | Binance `Instrument` and `Candle` identity; `SurgeSymbolSeries` rejects non-Spot and mismatched series. #347 remains the admission authority, not a suffix or symbol heuristic. |
| Candle source | Binance Spot `/api/v3/klines`; `Candle.open_time` is exchange kline open and `Candle.close_time` is exchange kline close. OHLC and base volume are read from the same kline. | `market_intelligence.py:1405-1459`; `Candle` validates positive OHLC, consistent high/low and non-negative base volume (`market_intelligence.py:504-568`). |
| Feature row key | Deterministic `feature_row_id = SHA256(exact instrument identity || '5m' || UTC feature_as_of)`. One row per exact instrument and completed feature-candle close. | Metadata key only; not a learned feature and not the Q-episode ID. |
| Feature cutoff | `feature_as_of = feature_candle.close_time` (UTC). All seven values use at most the feature candle and earlier candles. No future candle, quote or order-book event is an input. | `MarketFeatureEngine.calculate()` sets `as_of` from the last candle close (`market_intelligence.py:3660-3799`). `PredictionFeatures` requires time-aware identity-consistent input (`ai_prediction_decision.py:80-207`). |
| Candle completeness | Each of the 21 candles is exactly one 5m bar: UTC-aligned open, `close_time = open_time + 5m - 1ms`, unique and strictly increasing, with each open exactly 5m after the previous. Any gap, duplicate, wrong timeframe, wrong identity, shortened or unfinished candle excludes the row. | Historical training rejects partial bars (`learning_application.py:139-192,4001-4100`); quality validator checks order, cadence, alignment and gaps (`market_intelligence.py:3044-3207`). Live path currently filters future scheduled closes but does not independently enforce exact close duration; this remains an implementation blocker/test requirement. |
| Minimum history | 21 contiguous completed 5m candles, including the feature candle. This satisfies the longest selected indicator (20 prior returns/volumes) and the 12 preceding Q_t base candles. | Training currently sets a 21-candle minimum and 480-candle feature lookback (`learning_application.py:4001-4100,4700-4755`); live runtime uses a configurable minimum/history cap (`learning_application.py:4458-4518,6583-6615`). |

The exchange `close_time` is an **event-time cutoff**, not proof that the application received the completed kline at that exact instant. A prospective inference path may run only after the completed candle response is actually received and the seven values are computed. `forecast.generated_at` records the actual UTC time at which the forecast becomes available; never backdate it to `feature_as_of`. Historical reconstructed features support training/evaluation labels, but do not by themselves prove a real-time warning was available at the candle close.

## 4. Q_t population context is not a learned input

For feature candle `t`, compute the Q_t eligibility context from the **twelve immediately preceding** completed 5m candles only:

- `L = min(base.low)` and `base_high = max(base.high)`; require `L > 0`.
- `base_width = (base_high - L) / L`; require `base_width <= 0.01`.
- Require `feature_candle.close <= L * (1 + 0.05/3)`.
- The feature candle's high/low cannot change its own base membership or `L`.
- Incomplete history, a gap, invalid low, too-wide base or late feature close is an explicit Q_t exclusion, never a no-event negative.

`Q_t`, `L`, base high/width, the low-candle time, and `surge.quiet_base_low_12_bars` are **population/decision context only**. They are not among the 14 vector columns. `PredictionFeatures.from_analysis()` already strips the quiet-base key from model-facing `additional_features` and the decision coordinator reads it separately (`ai_prediction_decision.py:80-207,467-510`; `market_intelligence.py:3660-3799`). Do not re-add it through automatic additional-feature discovery.

All eligible Q_t rows enter the cohort independent of whether a forecast exists or what the future label is. A forecast absence is not a no-event class. A valid Q_t row with no +5% target and no -6% stop by H is `no_event`; a malformed/incomplete forward path is excluded.

## 5. Forecast, outcome and evaluator interface

### Horizons and τ variants

Retain the accepted eight 5m-base horizons: `15m`, `30m`, `1h`, `4h`, `8h`, `12h`, `18h`, `24h`. The one-bar 5m horizon is not part of the primary evaluation. The **primary validation candidate** remains `τ_H = min(H/3, 15m)`. Preserve `H/3`, `fixed_5m`, `fixed_15m`, and `fixed_30m` as separate challenger variants; deduplicate equal durations and omit any τ that is non-positive or greater than/equal to H. The selected τ is a validation-only decision, not a production threshold.

For each `(H, τ_id)`, retain four mutually exclusive outcomes from the same next-future-candle-open anchor:

- `early_target`: first +5% target barrier occurs before the -6% stop and the target candle close-time upper bound is within τ from the first future candle open.
- `late_target`: target occurs after τ, before stop, and no later than H.
- `stop_first`: the -6% stop occurs before the target; a candle touching both barriers is always stop-first because OHLC cannot establish intrabar order.
- `no_event`: neither barrier occurs by the complete H expiry.

An incomplete/gapped forward horizon or invalid endpoint is `EXCLUDED`, not `no_event`. The four probabilities are one coherent natural-support multinomial distribution: `p_early`, `p_late`, `p_stop`, `p_no_event`, each finite Decimal in [0,1] and summing **exactly** to 1. Derive `p_any = p_early + p_late`; do not fit it as a fifth head. This guarantees `p_early <= p_any`.

### Research-only forecast DTO proposal

Do not extend or repurpose production `ModelForecast.surge_probability` (schema v2). A future implementation should expose a separately versioned Q_t early forecast with the following immutable identity/provenance fields:

| Field | Contract |
|---|---|
| `q_t_feature_schema_version` | `1` for this proposed 14-column interface; research-contract identifier only until implementation is separately approved. |
| `forecast_schema_version` | Separate Q_t early forecast schema `1`; never label it as production forecast schema v2. |
| `instrument_identity`, `timeframe` | Exact four-part identity and `5m`. |
| `feature_row_id`, `feature_as_of` | Exact feature row key and UTC completed-candle close cutoff. |
| `horizon`, `tau_id`, `tau_duration` | One configured H and one distinct τ variant; do not pool across them. |
| `generated_at` | Actual UTC forecast availability timestamp; must be `>= feature_as_of` and cannot be backdated. |
| `training_data_cutoff` | Latest training/label outcome boundary; must be **strictly less than** `feature_as_of`. |
| `p_early`, `p_late`, `p_stop`, `p_no_event` | Exact-sum four-state Decimal distribution; calibrated flag and model ID/version travel with the forecast. |

`p_any` is derived as `p_early + p_late`. For a non-Q_t row the early forecast is not applicable, not zero. For a Q_t row with no forecast or a late forecast, preserve the eligible row and mark the forecast status as missing/late; do not change its actual outcome class.

The production surge-only v2 forecast, its legacy `surge_probability`, and the existing 0.70 benchmark threshold remain unchanged. Never reinterpret the legacy full-horizon probability as early-event probability. The early model has independent weights and independent multiclass calibration; do not reuse production binary surge weights or its calibration temperature. Use natural class prevalence. If any of train, calibration-fit or calibration-audit partitions lacks adequate support for one of the four classes, mark the early model unavailable/insufficient; no class merging, synthetic oversampling or fabricated labels.

### Warning and order time

- `feature_as_of` is the data cutoff; it is not warning availability.
- `warning_available_at = forecast.generated_at`.
- A warning is valid for an event only when `forecast.generated_at < canonical_target_time` and the canonical target upper bound is within that row's selected τ from its next-future-candle-open anchor. Lead time is `canonical_target_time - forecast.generated_at` and must be strictly positive. The canonical target time is the target-touch candle close-time upper bound, not an invented intrabar timestamp.
- `order_submitted_at = max(forecast.generated_at, first_future_candle.open_time)`. A quote received before that submission time cannot fill. Execution quote receive time must be at or after submission; quote/ask validity, age, quantity, tick/lot, fee/slippage and `maximum_entry_unit_cost` remain separate execution-feasibility checks, not learned features.
- A high early probability can be a valid detection even if a later gap makes entry infeasible. Report event detection and execution feasibility separately.

### Q-episode and event-evaluation IDs

- Build the cohort from the full completed 5m feature grid, independent of forecasts, alerts and scores.
- `q_episode_id` follows the existing `_q_episode_identifier()` serialization: SHA-256 of the UTF-8 payload formed by joining, with the unit-separator byte `\x1f`, the instrument's exact `exchange_id`, `market_type`, `product_type`, `symbol`, literal `5m`, and UTC episode-start `feature_as_of.isoformat()` (`surge_evaluation.py:1624-1639`). It is independent of horizon, τ and model score.
- `event_evaluation_id = f"{q_episode_id}|{horizon_name}|{tau_id}"`, matching the existing evaluator contract (`surge_evaluation.py:2148`). Report each H/τ separately; never sum horizon/window event IDs as different physical market events.
- Adjacent Q_t=1 rows remain one active episode. Q_t=0, an invalid row or a gap ends that active run but does not itself re-arm.
- Re-arm only after the **latest outcome-finalisation time across every Q row in the prior episode and every configured H**. For each row, finalisation is its first target/stop barrier candle close-time upper bound, or full-H expiry for no-event. Any incomplete forward outcome censors re-arm. Then require twelve contiguous reset bars opening strictly after that boundary, positive low, combined width <=1%, and no overlap with the prior episode base/finalisation candle; the following feature row must satisfy the ordinary Q_t close bound.
- Earliest qualifying target upper bound is canonical for event timing. Keep all row IDs and row-level outcomes even though each physical event is counted once per `event_evaluation_id`.

Event recall is distinct detected early event IDs divided by distinct eligible early event IDs. Credit at most the earliest valid pre-event warning per event ID. The false-alert budget is `B=0.1` false early-alert episodes per complete eligible-cohort UTC day, averaged over the complete validation-audit interval; also report false alerts per instrument-day and per instrument. A cohort-day is complete only with 288 completed 5m scans for every eligible instrument; Q_t=0 scans count, forecast absence does not create a candle gap, and missing candle slots invalidate the day. An empty admitted cohort has zero evaluable days and an unavailable false-alert rate, not zero false alerts.

## 6. Splits, fitting, calibration and cutoff selection

- Keep the accepted chronological 70% train / 15% validation / 15% final-test structure, plus whole-instrument holdout for unseen-instrument reporting. Do not split an instrument's overlapping rows randomly.
- Purge overlapping full-H outcome intervals per exact instrument/timeframe before partition boundaries; require each training/validation outcome to finish before the next partition and apply any predeclared embargo. Re-arm and outcome finalisation are separate from the training purge.
- Reuse identical eligible Q_t `feature_row_id`s and split boundaries for each H/τ and each feature ablation. H and τ results are separate outputs.
- Fit feature means/scales on training only. Fit the early four-state calibration independently on an earlier purged validation calibration-fit portion and assess it on a later disjoint validation audit portion. The test partition and unseen instruments are report-only, not for feature selection, calibration, threshold choice or τ choice.
- Select an early alert cutoff on validation only, subject to `B=0.1`. The legacy 0.70 full-horizon threshold is not a candidate early threshold. If no cutoff satisfies B, report no qualifying cutoff and the validation frontier; do not relax B or inspect the test to choose a value.
- Require adequate natural support for all four states in training, calibration-fit and calibration-audit. Preserve observed prevalence; do not oversample or merge classes to force eligibility.

## 7. Compatibility and version boundary

Current production constants on the source head remain `model_schema_version=2`, `forecast_schema_version=2`, `feature_schema_version=3`, `market_feature_definition_version=13`, `surge_label_version=5`, `outcome_sampling_method_version=6`, `calibration_method_version=3`, and `model_candidate_evaluation_version=3` (`learning_application.py:1313-1351`; `docs/contracts/model_signal.md`, Model feature and compatibility semantics). This task changes none of them.

For a separately approved implementation, use the new Q_t feature/forecast schema identifiers above plus a Q_t population/label fingerprint that includes the exact source cohort, timeframe, Q_t definition, horizon/τ, outcome rules and feature contract. Bump the relevant model-artifact/candidate-evaluation compatibility version when the new schema is introduced. Preserve legacy v1/v2 readers and old registry rows; never route an old full-horizon v2 artifact into the new early forecast, silently relabel its probability, or migrate/overwrite its saved JSON. Bump market-feature definition only if the source feature definitions themselves change; bump production decision policy only if a future approved decision actually consumes the new early probability.

## 8. Synthetic-only test plan and implementation boundary

| Test group | Required fixture / assertion |
|---|---|
| Exact transforms | Hand-computed candle sequences prove each formula, lookback and unit. For example, closes 100 then 101 yield `return_1=0.01`; a three-bar close of 103 from 100 yields `return_3=0.03`; RSI 60 yields `rsi_fraction=0.60`; ATR 2 over close 100 yields `atr_fraction=0.02`. Verify Wilder seed/smoothing, population (not sample) volatility and `log1p` base-volume ratio. |
| Warm-up boundary | 20 candles cannot emit the full vector; 21 exact contiguous 5m candles can. A 480-candle series computes the seven features without requiring any 481-bar optional family. |
| Zero versus missing | Flat closes/zero returns, zero ATR, zero volatility and zero current volume with positive previous-volume baseline are valid zeros with missing bit 0. Previous-20 base-volume mean zero produces raw `None`, model imputation from training mean and missing bit 1. |
| Cutoff / future leakage | Modify, append or reorder any candle after feature_as_of; the feature row/vector must remain identical. A future/unfinished/shortened feature candle, wrong close boundary, future observation or `as_of` mismatch must fail closed. |
| Identity / timeframe | Same values under another exchange, market type, product type, symbol or timeframe cannot join the row or share a feature/episode ID. Wrong instrument in any of the 21 candles, mixed timeframe, duplicate, out-of-order or missing 5m slot excludes the row. |
| Q_t boundary | 12 prior bars: positive L; width exactly 1% accepted, just above excluded; feature close exactly at `L*(1+0.05/3)` accepted, just above excluded. Change feature-candle high/low without changing close: Q_t membership and L stay unchanged. |
| Context isolation | Vary `surge.quiet_base_low_12_bars`, Q_t flag/base width and instrument/time metadata while holding the seven numeric values fixed; the 14-column model vector must not change. The metadata remains in the Q_t/evaluator row. |
| Forecast timestamps | Reject `generated_at < feature_as_of`, `training_data_cutoff >= feature_as_of`, wrong instrument/timeframe/H/τ and non-finite probabilities. Generation exactly at canonical target is late; only strictly earlier generation is warning-eligible. Order time equals `max(generated_at, first_future_open)`. |
| Four-state consistency | Probabilities are finite Decimal [0,1], sum exactly to one, and `p_any=p_early+p_late>=p_early`. Test exact τ boundary, target just outside τ, target before stop, stop-first and same-candle collision, no-event at H, and incomplete-H exclusion. |
| Evaluator integration | Forecast rows join only by exact feature_row_id and H/τ. Adjacent Q rows count one physical episode per H/τ; same q_episode_id persists across H/τ while event_evaluation_id differs. Missing/late forecast does not turn an actual early event into no_event. Earliest strict pre-event warning only; no cross-horizon pooling. |
| Re-arm / denominators | Re-arm waits for maximum finalisation over all rows/horizons and twelve post-boundary reset bars; incomplete outcomes censor. Missing scan slots exclude a UTC day; missing forecasts do not; an empty cohort has no evaluable days. |

The feature-row portion of this plan is implemented separately under #413 in `src/crypto_trader/q_t_features.py` with synthetic tests in `tests/test_q_t_features.py`. The remaining `tests/test_learning_application.py` and `tests/test_surge_evaluation.py` items cover future, separately scoped four-state forecast/evaluator integration; they are not part of #413.

## 9. Blockers before implementation or evidence

1. **Cohort admission:** #347 currently admits zero exact historical ordinary-crypto Binance Spot identities under its complete source-coverage standard. bStocks are excluded; unmatched symbols remain unknown/excluded. Research-lead review and new primary-source evidence are required before a historical cohort can be admitted.
2. **Owner-data gate:** #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED and Stage B blocked. No owner store, manifest, database/WAL/SHM, account/runtime, capture, public archive scan, backfill, replay, OOS/economic evaluation or training is permitted by this contract.
3. **Live candle integrity:** before production inference, enforce the same exact 5m close-duration/alignment/contiguity rules in the live path as the historical builder. The current live filter drops future-scheduled closes but does not independently reject a shortened candle whose close_time is already <= now.
4. **Dedicated model interface:** current `_LINEAR_FEATURE_NAMES` fixes 15 legacy base columns and `_model_feature_vector` discovers extra feature names from training rows when no explicit family allow-list is supplied. It cannot be assumed to implement this 14-column v1 vector. A separately versioned exact whitelist, normalizer, missingness mapping and compatibility path are required.
5. **Natural class support and calibration:** all four outcome states must have enough natural examples in each required partition; no historical population exists to establish that today. If support or calibration is insufficient, stop and report unavailable.
6. **Execution evidence:** no feature-time spread is included in v1. Any future entry-feasibility evidence requires separate positive, exact-instrument, point-in-time bid/ask/depth and receive-after-submission checks, declared filters, fee/slippage treatment and all-in cost-cap enforcement. No numeric quote-coverage floor is selected here.
7. **Validation selection:** `τ_H` is a primary validation candidate and challenger set, not a final production choice. Early probability cutoffs are not selected; B is a pre-registered validation constraint only.

## 10. Source and accepted-contract map

- Candle source and transforms: `src/crypto_trader/market_intelligence.py:1405-1459,3660-3799,4066-4153,4161-4229`.
- Candle quality and training/live windows: `src/crypto_trader/market_intelligence.py:3044-3207`; `src/crypto_trader/learning_application.py:139-192,4001-4100,4458-4518,6583-6615,8349-8378`.
- Prediction feature/forecast invariants: `src/crypto_trader/ai_prediction_decision.py:80-260,467-510`.
- Current incompatible linear vector and auto-discovery: `src/crypto_trader/learning_application.py:1313-1351,1447-1555,2078-2176`.
- Four-state evaluator contract: `src/crypto_trader/surge_evaluation.py:303-332,1331-1415,1768-1915,2310-2385`.
- Accepted event, timing, Q episode and false-alert rules: `docs/contracts/model_signal.md`, sections 8-9; #344 research-lead decision comment `8053931181`; #356 corrections; #362 implementation contract.
- Historical population boundary: issue #347 and merged cohort proposal PR #352; admitted exact historical cohort remains empty.

## Safety and evidence status

The #397 deliverable is the design contract. The separate #413 branch adds only the isolated Q_t feature-row module and synthetic tests. No production prediction vector, forecast, label, inference, decision or execution path changes; no model fitting, calibration, training, artefacts, registry access, threshold selection, owner data, market-data capture, public archive download, backfill, replay, OOS/economic evaluation, promotion, TOWNS runner, testnet or live activity. No tests are claimed as run until owner VMware exact-head validation. No market/OOS result is claimed. Issue #94 remains OPEN / NOT ACCEPTED; training remains disabled and the TOWNS runner hard-locked.

**Proposed interface:** `q_t_feature_schema_v1` + `q_t_early_forecast_schema_v1` (documentation-only identifiers; no source constants or runtime DTOs added).  
**Next gate:** owner VMware exact-head validation of the isolated #413 feature-row implementation before its merge. The independently queued #418 synthetic four-state labeler starts only after #413 completes and merges. Historical Q_t cohort admission and owner-data evidence remain separately gated.


## Addendum — exact-suffix implementation contract (#413, 26 December 2026)

Issue #413 authorises a pure, synthetic-only implementation of the Q_t feature row described above. This addendum freezes the exact suffix semantics for that implementation; it does not authorise production inference, training, calibration, model artefacts, labels, cohort admission or execution integration.

### Input and row boundary

- A row uses **exactly the final 21 candles at or before the requested feature cutoff**, regardless of how much older history the caller supplies. The final selected candle must have `close_time == feature_as_of`; candles after the cutoff are ignored and cannot affect the result.
- Every selected candle must share the exact four-field identity `(exchange_id, market_type, product_type, symbol)`, be Binance ordinary-crypto Spot, and use `timeframe="5m"`.
- Each selected `open_time` is UTC-aligned to a five-minute boundary; each `close_time` is exactly `open_time + 5 minutes - 1 millisecond`. Opens are strictly increasing and exactly five minutes apart; duplicate, reordered, missing, shortened, unfinished, mismatched-identity and mismatched-timeframe candles fail closed.
- The caller supplies the actual `available_at` timestamp. It must be timezone-aware and no earlier than `feature_as_of`; this timestamp is metadata, not a learned feature. A candle row is not evidence that its symbol has been admitted by #347.

### Frozen feature windows and arithmetic

All inputs and outputs are finite `Decimal` values. The order below is fixed; there is no recursive indicator state carried from candles older than the stated suffix.

| Feature | Exact calculation window |
|---|---|
| `return_1` | `C[t] / C[t-1] - 1`, final 2 closes. |
| `return_3` | `C[t] / C[t-3] - 1`, final 4 closes. |
| `trend_strength` | `SMA(final 5 closes) / SMA(final 20 closes) - 1`. |
| `rsi_fraction` | Exactly final 15 closes: 14 close changes, positive/negative changes, arithmetic 14-change Wilder seed, no older recursive updates, RSI divided by 100. Flat changes produce 0.5; positive gains with no losses produce 1. |
| `atr_fraction` | Exactly final 15 candles: 14 true ranges `max(high-low, abs(high-previous_close), abs(low-previous_close))`, arithmetic 14-range seed, divided by final close. No older recursive updates. |
| `realised_volatility_20` | Population standard deviation (`/20`) of the 20 simple close returns from the final 21 closes. No annualisation. |
| `log_volume_ratio_20` | `ln(1 + V[t] / mean(V[t-20:t]))`; base volume from the final 21 candles, with the previous-20 denominator excluding the feature candle. A zero denominator yields raw `None`. |

The 14-column vector remains the seven continuous values in this order followed by the seven matching `.is_missing` bits. Only `log_volume_ratio_20` may be missing on an otherwise valid row. A valid numeric zero has missing bit 0; a zero previous-20 base-volume mean has raw `None` and missing bit 1. No imputation, scaling, clipping, NaN/Infinity conversion or feature discovery is part of #413.

### Q_t context and row identity

- Compute the quiet base from the 12 candles immediately before the feature candle, not from the feature candle: `L=min(low)`, `base_high=max(high)`, `base_width=(base_high-L)/L`. Require `L>0` and `base_width<=0.01` (inclusive).
- Require `feature_candle.close <= L * (1 + 0.05/3)` (inclusive). The feature candle high/low never changes its own base low/high or width.
- Preserve eligibility, base low/high/width, base boundaries and low-candle timestamp as row metadata. None of those values, exact instrument identity, timeframe or timestamps are columns in the learned vector.
- `feature_row_id` is SHA-256 of UTF-8 fields joined by the unit-separator byte `\x1f`: exact `exchange_id`, `market_type`, `product_type`, `symbol`, literal `5m`, and UTC `feature_as_of.isoformat()`.

### Implementation boundary

The isolated implementation is `src/crypto_trader/q_t_features.py`, with synthetic tests in `tests/test_q_t_features.py`. It imports only the shared `Instrument` and `Candle` domain contracts and is not imported by production prediction, training, dashboard or execution paths. Its structural Q_t eligibility result does not establish historical source coverage or #347 admission. The production 15-column vector, existing feature/model/forecast/label versions and all production behavior remain unchanged.

All validation for this implementation is synthetic-only. Passing the tests establishes transform and row-validation correctness only; it is not predictive, market, OOS, economic, cohort-admission or live-readiness evidence.
