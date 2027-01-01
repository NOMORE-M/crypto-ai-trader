# H-W2-to-W1-013 — forecast-to-paper-order time availability

**Origin:** W2 issue #405. **W1 review:** issue #406. **Branch:** `w2/forecast-availability-order-submission-20261226`.

## Cause and impact

`AIPredictionDecisionModule.predict()` previously accepted `forecast.generated_at` up to five seconds after its captured clock. `LearningApplicationModule.run_cycle()` could then create a LONG BUY request before that forecast existed and before the next future candle opened. A feature cutoff, forecast generation time, training cutoff and paper order submission are separate events; conflating them can create a look-ahead order in the paper path.

## W2 correction and regression locations

- `src/crypto_trader/ai_prediction_decision.py:486-516` samples the clock after inference, permits `generated_at == now`, rejects a still-future generation timestamp, enforces the five-second maximum inference delay after the feature cutoff, and rechecks feature freshness after inference.
- `src/crypto_trader/learning_application.py:6808-6850` samples the paper submission clock after confirming the position is flat, requires it to be no earlier than `forecast.generated_at` and `last_complete_candle.close_time + 1 ms`, rechecks horizon expiry, and passes the same instant into the order builder.
- `src/crypto_trader/learning_application.py:8463-8505` writes the validated submission instant to `OrderRequest.created_at`; it does not rewrite the forecast timestamp.
- `tests/test_ai_prediction_decision.py:666-713` covers future-generated (+4s), equal-now and inference-delay (>5s) forecasts.
- `tests/test_learning_application.py:1977-2006` proves a future-generated forecast yields no paper order and asserts the existing degraded-cycle behavior; `2009-2033` covers first-future-open gating; `2035-2112` covers equal-now order submission and post-submission execution quote receive timestamps. `tests/test_learning_application.py:4247-4288` covers the explicit order-builder timestamp input.

## W1 review request

Please independently confirm the exact call sequence in `TradingExecutionModule.submit_order()`: the normal application path stores the request and obtains a fresh execution ticker afterward (it does not supply the private `_ticker_override`). Confirm that the exact configured adapters stamp `MarketTicker.observed_at` when the quote is received, so execution observations cannot predate the request's submission. The W2 fixture asserts all post-order quote observations are at or after `OrderRequest.created_at`. The W1 matcher is not edited by this handoff.

Review for any delay/lock edge that could invalidate the `OrderRequest.created_at` boundary, and for regression to BUY ask / SELL bid, entry unit-cost caps, protective exits, fees, partial fills, idempotency and ledger reconciliation. If an adapter can return a cached pre-submission ticker, treat that as a separate execution-layer hardening gap and identify the exact adapter/test path; do not silently assume a fresh response.

## Known model timestamp limitation

The existing `LinearPredictionModel.predict()` implementation sets `generated_at=features.as_of` (`src/crypto_trader/learning_application.py:1976`). That is a historical/event-time convention, not a measured wall-clock inference-completion timestamp. This branch does not rewrite model output or make historical inference wall-clock-dependent. The synchronous runtime call returns before submission, so the call order itself still puts submission after the computation; however, the model-supplied `generated_at` is not independent proof of that availability instant. Please assess whether a separate injected-clock/model-port follow-up is required before treating that field as real inference availability. Keep it separate from this minimal future-timestamp rejection and order-submission gate.

## Reproduction and remaining limits

With a fixed clock at T, return valid features and a forecast timestamp T+4 seconds: inference must reject and the application must submit no order. At generated time exactly T, prediction is allowed; the application can submit only at or after both T and the next candle open. A generated time more than five seconds after the feature cutoff is rejected even when it is not future-dated relative to the current clock. Tests are deterministic synthetic fixtures only. This does not measure exchange latency, queueing, network delay or fills, and does not authorize new Q_t production models, training, calibration, replay, OOS or live execution.
