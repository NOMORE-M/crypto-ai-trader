# H-W1-to-W2-013 — linear model inference-completion timestamp

**Origin:** W1 review for issue #406 / W2 PR #409.  
**Affected owner:** Worker 2. **Priority:** follow-up; does not block the narrow PR #409 correction.

## Cause

`src/crypto_trader/learning_application.py:1975-1987` in `LinearPredictionModel.predict()` returns `ModelForecast(generated_at=features.as_of, ...)`. `features.as_of` is the completed-candle feature cutoff, not the wall-clock instant when synchronous inference completed.

W2 PR #409 correctly rejects a forecast timestamp later than the post-inference clock and requires application submission no earlier than that timestamp and the next future candle open. However, for the current linear model, `generated_at` equals the older feature cutoff. The five-second comparison against `features.as_of` therefore does not measure actual inference duration for this model.

## Impact

The synchronous call sequence still prevents the application from submitting before `predict()` returns. The limitation is timestamp semantics and observability: `generated_at` cannot independently prove forecast availability time or enforce a measured inference-completion delay. Do not interpret it as a wall-clock timestamp, and do not rewrite historical feature timestamps to make it appear so.

## Reproduction

Use a fixed feature cutoff `T` and a deliberately delayed synchronous model call. The current linear model output still reports `generated_at=T`, even though the inference call returns later. Compare that value with an injected clock sampled immediately after model return. The returned forecast's event-time field remains unchanged while a distinct inference-completion instant records the runtime availability.

## Requested follow-up

In W2's prediction/model boundary, retain `features.as_of` as feature event-time and add a distinct injected-clock inference-completion timestamp (or an equivalent runtime-only availability field). Enforce and test the configured inference-delay bound against that measured completion time. Preserve compatibility for historical forecast schema v2 and previously persisted rows; do not backdate or reinterpret existing records.

Deterministic tests should cover immediate inference, delayed inference beyond the configured bound, future-dated model output, equality at the bound, and historical/event-time round-trip compatibility. Keep this follow-up paper/synthetic only; no training, owner data, replay, promotion, testnet or live activity.
