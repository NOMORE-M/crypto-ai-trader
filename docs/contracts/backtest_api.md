# Backtest and evaluation API contract

**Status:** source-derived research/evaluation contract; not a strategy approval.  
**Owner:** Worker 2. Worker 1 owns execution and risk implementation.  
**Source checked:** `market_intelligence.py`, `ai_prediction_decision.py`, and `learning_application.py` on main `986fd839014b5fab6f40b895945603d0ffe4ce22` (23 December 2026); the direct-builder overlap correction is in Worker 2 PR #301.

This describes the implemented historical labelling, walk-forward splitting, candidate training and forecast-evaluation interfaces. It does not authorise training against owner data, lower promotion gates or claim that a historical candle simulation reproduces exchange execution.

## 1. Core records

- `Candle`: exact instrument, timeframe, UTC open/close time, OHLC, base/quote volume, trade count and optional taker-buy volumes. OHLC values must be positive finite Decimals; high/low must contain open and close; volumes/counts cannot be negative; taker-buy volume cannot exceed total volume.
- `OutcomeLabel`: one future-only realised path for a feature timestamp and one horizon. Return values are signed decimal fractions; maximum favourable return is non-negative and maximum adverse return is non-positive.
- `LabelledTrainingExample`: pairs `PredictionFeatures` with an outcome. Instrument, timeframe and feature timestamp must match. An attached directional barrier outcome must also match horizon, entry and outcome end.
- `ForecastEvaluationExample`: pairs features, forecast and outcome. All must share exact instrument/timeframe/horizon/timestamp identity; the forecast training cutoff must precede the feature time; forecast generation cannot precede the feature timestamp.
- `WalkForwardSplit`: training, validation and test examples plus purging counts, chronological boundaries and held-out-instrument identities.
- `ForecastEvaluationMetrics`: held-out probability, return, spread-coverage and selected-strategy metrics.

## 2. Historical outcome labelling

`HistoricalOutcomeLabeler` labels a feature snapshot only from candles strictly after its feature timestamp. The feature candle is the anchor, not part of the forward outcome path. Entry is the next completed candle's open under the current policy; the target horizon is measured from the feature timestamp and must align with the candle grid. If the target time lies inside an OHLC candle, its high/low/close cannot be treated as though it were known at the target instant; the labeler rejects that window. Incomplete trailing horizons are omitted from batched output rather than filled with a later price.

The labeler also requires valid chronological candle history and uses the configured market-quality and corporate-action checks. Corporate-action coverage is fail-closed: a missing/unconfigured, incomplete, stale or invalid source assertion does not imply no action. Feature and outcome windows crossing a verified boundary are rejected. Do not infer coverage from an empty checked-in example or from the absence of an OHLC jump.

The configured surge event is a future upside excursion, not a generic large absolute move. The production label records the configured protective-path outcome and whether the configured upside barrier was reached under the conservative candle-resolution policy. A newly raised trailing stop is not allowed to use the same ambiguous candle's earlier high to claim an exit; the corrected policy defers the newly raised stop to the next candle. Where stop and target are both touched in one OHLC candle and ordering cannot be observed, the label uses the conservative adverse-first stop treatment rather than optimistic target-first resolution.

### Research-only directional first-passage labels

`label_directional_barriers` produces `UPPER_FIRST`, `LOWER_FIRST`, `NEITHER` or `AMBIGUOUS`. A later candle opening beyond a barrier is treated as a gap event at that open. If one candle touches both barriers and OHLC cannot reveal their order, it is labelled `AMBIGUOUS`; it is not assigned to either direction. These labels and the expanding multi-fold unseen-instrument study are research-only and do not change the production surge label or permit a short trade.

## 3. TemporalDatasetSplitter

The standard split accepts one horizon and unique feature-time rows. Its duplicate key is the complete provenance identity (exchange, market type, product type, symbol), timeframe and feature timestamp. Spot and Margin/derivative instruments sharing a symbol and time are distinct; duplicate rows for the same full identity are rejected.

Defaults are 70% training, 15% validation and the remaining 15% test by unique chronological feature timestamps. Optional instrument holdout is deterministic: full provenance keys are SHA-256 ordered and the chosen holdout markets are excluded from fitting and reserved for the later test partition. When no holdout fraction is configured, the test partition is the later chronological partition for the fitted instruments.

Forward outcomes are purged across boundaries: training outcomes must end strictly before validation start minus embargo; validation outcomes must end strictly before test start minus embargo. Dense same-instrument horizon rows must also be made non-overlapping before the chronological split: `purge_overlapping_outcomes()` groups by full instrument provenance and timeframe and retains a next feature only when it does not overlap the previous retained outcome interval. It requires one horizon and rejects duplicate/unordered feature times inside a group. `TemporalDatasetSplitter.split()` and `create_walk_forward_split()` apply boundary purging but assume this per-instrument non-overlap preprocessing has already happened. The convenience `build_and_train_candidate()` applies the non-overlap purge automatically.

The research-only directional-barrier fold builder adds expanding chronological windows crossed with rotating, hash-stable unseen-instrument groups. It checks instrument disjointness and purges outcomes at every train/validation/test boundary. It is an analysis tool, not an automatic promotion gate.

## 4. Training and calibration boundaries

`LinearModelTrainer.train_candidate` accepts one horizon and one timeframe per candidate. It requires non-empty train, validation and held-out test partitions, checks that validation outcomes end before the first test feature, and builds model normalisation means/scales from the training partition only. The baseline fit is deterministic and local; no external ML runtime is required.

Calibration is fitted on the validation partition, not on the held-out test partition. Test forecasts are generated after the candidate has been fitted/calibrated; the test outcomes are then used only for reporting the held-out metrics. Do not use test outcomes to select features, thresholds, model family, calibration or risk bands and then report the same test set as independent confirmation.

The current baseline has directional, upward-surge and return heads. Its feature, label, outcome-sampling, calibration and candidate-evaluation versions are fingerprinted/validated; version incompatibility makes an old artifact ineligible for current promotion even if it remains parseable for audit.

## 5. ForecastEvaluator metrics and units

`ForecastEvaluator.evaluate` accepts one non-empty horizon per batch. It validates feature/forecast/outcome identity and maximum inference delay. It reports:

- Three-class directional accuracy and directional Brier score (sum of squared errors across LONG, SHORT and NO_TRADE class probabilities for each sample, averaged over samples).
- Upward-surge Brier score, log loss and tie-safe average precision; precision/recall at the configured surge threshold.
- Expected-return mean absolute error and prediction-interval coverage against `strategy_realised_return` when available, otherwise the raw realised return.
- All-test-row spread count/coverage, independent of whether a row is a selected signal.
- Surge-threshold selected-signal count, gross protective-path mean return, selected-signal spread count/coverage and after-cost mean/positive rate when complete data exists.
- Research-only early-surge timing diagnostics.

The reference surge probability for Brier skill should be the training-partition prevalence supplied by the scheduled trainer. If a standalone evaluator is called without that reference, it falls back to the evaluated batch's prevalence for descriptive reporting only; do not use that fallback as an independent promotion baseline.

### Cost model and naming caveat

For a selected signal with positive feature-time spread, the current evaluator calculates:

```text
fixed_round_trip_cost = 2 * fee_rate_per_side
                      + 2 * slippage_bps_per_side / 10,000
spread_cost = spread_percent / 100
net_return = strategy_realised_return_or_fallback
             - fixed_round_trip_cost
             - spread_cost
```

The current public constructor parameter is historically named `round_trip_fee_rate`, but the trainer passes `LinearModelTrainingConfig.paper_fee_rate` (a **per-side** fee rate) and the evaluator multiplies it by two. For example, 0.001 means 0.1% per side and 0.2% round-trip fees. The slippage basis points are likewise interpreted per side and doubled. Do not pass an already doubled round-trip fee into that parameter; that would double-count. This is a naming/documentation defect, not evidence that the existing tested calculation is wrong.

Spread is stored in percentage points: 0.20 means 0.20%, converted to 0.002 for the cost subtraction. Zero/locked spreads are unavailable, not free execution. Negative spread is invalid. When any selected signal lacks a valid spread, the evaluator deliberately leaves net mean and positive-rate metrics unavailable; it does not silently compute a partial-sample mean.

**Important realism boundary:** the spread comes from the feature-time quote associated with the prediction row. This is not a reconstructed exit-time spread or a full order-fill simulation. The evaluator does not establish queue priority, depth/market impact, future quote evolution, actual per-fill commissions, partial-fill sequencing or a guaranteed fill. Results must be described as estimated after-cost protective-path returns under stated assumptions, not actual exchange PnL.

## 6. Promotion/economic interpretation

The test metrics are necessary diagnostics, not sufficient proof of strategy value. Existing registry policy requires calibration/compatibility, adequate training/validation/test support, disjoint unseen-instrument evidence where configured, complete selected-signal spread coverage, minimum selected-signal support and positive after-cost LONG protective-path expectancy. Keep the current gates unchanged.

A high Brier skill, precision, surge count or gross mean does not by itself establish a tradable entry. Report the test period, sample counts, instruments, horizon, calibration, cost assumptions, max drawdown/time-underwater where portfolio paths are available, and comparison with naive/buy-and-hold baselines. A one-off split or repeated tuning against an already examined holdout is not confirmatory out-of-sample evidence.

No new model run, backtest or promotion was performed for this contract publication.
