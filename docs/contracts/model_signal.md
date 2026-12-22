# Model signal contract

**Status:** source-derived interface contract; descriptive, not an approval to trade.  
**Owner:** Worker 2 (model/data contract); Worker 1 owns execution and risk integration.  
**Source checked:** `src/crypto_trader/ai_prediction_decision.py`, `market_intelligence.py`, and `learning_application.py` on main `c38e03ee49f5629169b7cf8c5b201f8133889269` (23 December 2026).

This document records the existing interface. It does not add a second model API, change production features, enable training, or authorise live trading.

## 1. Boundary and call sequence

The current prediction path is:

1. Market intelligence creates a `MarketAnalysis` containing an exact instrument, timeframe, quality report, feature set and context.
2. `PredictionFeatures.from_analysis(analysis)` rejects invalid or mismatched analysis and builds the version-neutral prediction input.
3. `PredictionModel.predict(features, horizon)` returns one `ModelForecast` for that horizon. The model call is inference-only; it must not train or mutate model state.
4. `TradeDecisionEngine.decide(...)` converts forecast probabilities, capabilities and an estimated round-trip cost into a `TradeDecision`.
5. `AIPredictionDecisionModule.predict(...)` coordinates freshness, model-time and data-quality checks, then returns a `PredictionAssessment`.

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
- `probability_up`, `probability_down`, and `surge_probability`, each in [0, 1].
- `probability_up + probability_down <= 1`; the remaining mass is neutral/NO_TRADE probability.
- Signed decimal `expected_return`, `lower_return_bound` and `upper_return_bound`; lower cannot exceed upper.
- Non-empty model ID/version plus calibration and registry-state metadata.

The expected return and interval are documented as gross returns from the configured LONG protective-exit path, before the evaluator deducts its estimated fees, slippage and spread. They are not a promise of executable fill price or realised account PnL.

Temporal invariants:

- `training_data_cutoff <= generated_at` is enforced by `ModelForecast`.
- The prediction coordinator requires `training_data_cutoff < features.as_of`.
- Forecast generation cannot precede the input feature timestamp and cannot be in the future beyond the configured tolerance.
- The coordinator rejects stale/future-dated features and quality scores below the configured minimum.
- The forecast horizon must equal the requested horizon.

## 4. Decision semantics

`DecisionPolicy` currently supports `directional` and `surge_only` modes. The defaults are minimum directional probability 0.65, upward-surge threshold 0.70 and zero additional edge above estimated costs. Thresholds are policy configuration, not empirical evidence that those values are profitable.

A directional decision is considered only when the instrument is active, the forecast is calibrated, directional calibration is independently valid, and a finite non-negative round-trip cost estimate is available. A LONG proposal additionally requires long capability, sufficient upward probability and expected return greater than estimated costs plus the configured minimum edge. SHORT requires short capability and a sufficiently negative expected return. If the instrument does not support that side, the engine returns `NO_TRADE`.

In `surge_only` mode, an upward-surge probability at/above threshold is not sufficient by itself: the instrument must support LONG and forecast expected return must exceed the required after-cost edge. The mode never converts a downward move into an upward-surge signal.

Inactive instrument, uncalibrated forecast, missing cost, unsupported side, insufficient probability and insufficient after-cost edge are explicit abstention reasons. A surge-threshold reason may also be recorded independently of the ultimate direction.

## 5. Model feature and compatibility semantics

The current deterministic linear baseline is the benchmark. It uses training-partition means/scales for normalisation and fits directional, surge and return heads; calibration parameters are fitted on validation data, while the held-out test partition is used for evaluation only.

Current source constants on the checked main head:

| Contract | Current version |
|---|---:|
| Feature schema | 3 |
| Market-feature definition | 13 |
| Surge-label policy | 5 |
| Outcome-sampling method | 6 |
| Calibration method | 3 |
| Candidate evaluation | 3 |

Artifacts with incompatible feature/label/sampling/calibration definitions must not be silently routed or promoted. The registry and runtime compatibility gates are authoritative; do not infer compatibility from a model name or a successful JSON decode.

Missing-feature semantics are part of the feature contract. The linear baseline records missingness indicators for base and selected additional features; a missing feature must not be fabricated as a numeric zero. Feature-family selection is based on training-available inputs and must not use test outcomes to select the family.

## 6. Evaluation and safety limits

The model signal contract does not establish profitable entry/exit timing. Forecast calibration, directional accuracy, surge discrimination, gross protective-path returns, and after-cost execution evidence are separate results.

The current evaluator estimates spread from the feature-time quote joined to the feature row. It does not reconstruct bid/ask at each later fill or exit time, market depth, queue priority, market impact, partial-fill sequencing or actual historical exchange fees. A non-null feature-time spread must be strictly positive; locked or missing quotes are unavailable, not zero-cost fills. After-cost metrics remain unavailable unless every selected signal has a valid spread.

Keep the regularised linear model as the measured benchmark. No accuracy, profitability, cycle-low detection, long-term accumulation success or live readiness claim follows from this interface definition.

## 7. Source and regression map

- `src/crypto_trader/ai_prediction_decision.py`: `PredictionHorizon`, `PredictionFeatures`, `ModelForecast`, `PredictionModel`, `DecisionPolicy`, `TradeDecision`, `TradeDecisionEngine`, `AIPredictionDecisionModule`.
- `src/crypto_trader/market_intelligence.py`: `MarketAnalysis`, `MarketFeatureSet`, `MarketContext`, validated candle/quote feature sources.
- `src/crypto_trader/learning_application.py`: `LinearModelArtifact`, `LinearPredictionModel`, `LinearModelTrainer`, `ForecastEvaluator`, compatibility gates.
- `tests/test_ai_prediction_decision.py` and `tests/test_learning_application.py`: input/output validation, temporal checks, abstention and model compatibility regressions.

No application source or tests were changed for this contract publication.
