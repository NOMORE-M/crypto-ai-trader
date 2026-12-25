# W1 post-merge review — W2 inference-completion and paper-submission gate

**PR:** [#415](https://github.com/NOMORE-M/crypto-ai-trader/pull/415)  
**Merged commit:** `ba51da2ea38dbc9e571a7e52c98abba74cedce0e` (tested W2 head `8664c538930b9ddc5f0638d9b144d17d0d48d978`; tested base `f60df830e893a925465cc83efbfd14c55b8aca73`).  
**Reviewed source:** current `main` after W1 PR #416 merge `e13f511f7907d381c9fd8b53960c23593b0583f8`.  
**Validation evidence:** the PR records owner VMware exact-head `ALL_BRANCHES=PASS` for its tested base/head. W1 did not rerun the VM or local tests, Ruff or mypy for this source-only review.

## Review

- `src/crypto_trader/ai_prediction_decision.py:444-463`: **SAFE.** `PredictionAssessment.inference_completed_at` is a runtime-only assessment field, normalised as aware UTC, and is explicitly not a `ModelForecast` schema-v2 field.
- `src/crypto_trader/ai_prediction_decision.py:503-516`: **SAFE.** The injected clock is sampled immediately before and after synchronous `model.predict()`; the duration is the post-call minus pre-call sample. A backwards interval fails closed.
- `src/crypto_trader/ai_prediction_decision.py:531-541`: **CHANGES REQUESTED.** The implementation correctly checks measured call duration against `maximum_inference_delay` at lines 531-534, but then reuses that same bound at lines 535-541 to reject `forecast.generated_at - features.as_of`. That second condition is not a measurement of the model-call interval and couples the inference-delay setting back to feature/event time. Feature age already has its own before/after checks at lines 494-501 and 517-522.
- `tests/test_ai_prediction_decision.py:709-765`: **SAFE coverage present.** Tests cover exact delay-boundary acceptance, over-bound call rejection, invalid negative configuration and backwards-clock rejection.
- `tests/test_ai_prediction_decision.py:767-779`: **GAP / incorrect expectation.** The retained test named `test_forecast_exceeding_maximum_inference_delay_is_rejected` uses features aged 10 seconds (within the 120-second default feature-age limit), an instantaneous `FixedModel` call and a `generated_at` six seconds after the feature cutoff. It expects rejection solely because the second generated-at bound at lines 535-541 fires. Under the new contract, the call duration is zero and the feature remains within its independently configured age limit; the inference-duration gate should not reject it.
- `src/crypto_trader/learning_application.py:6811-6860`: **SAFE.** Before order construction the application requires submission time to be at or after `inference_completed_at`, model-supplied `forecast.generated_at`, and the first future candle open. The validated `submission_time` is passed to `_build_market_order(order_submitted_at=...)`.
- `src/crypto_trader/learning_application.py:1966-1978`: **SAFE.** `LinearPredictionModel.predict()` still sets `generated_at=features.as_of` and emits forecast schema v2; the runtime completion timestamp does not rewrite historical model event time.
- `tests/test_learning_application.py:2038-2180` (including the completion-before-submission and normal-submission cases): **SAFE coverage present.** The application has a synthetic regression that skips a request when its submission-clock sample precedes inference completion, and a normal-path assertion that the submitted order time is at or after completion and the first future candle open.

## Scope and limitations

This is a source/test review of runtime inference availability and paper order-submission ordering only. The main timing path, runtime-only field, backward-clock rejection, application ordering and schema-v2 compatibility are aligned. One remaining generated-at-versus-feature-cutoff check undermines the explicit separation between measured model-call duration and feature age. The finding is assigned to W2 in [H-W1-to-W2-014](../handoffs/H-W1-to-W2-014-inference-duration-vs-generated-time.md).

No W2 source or tests were edited. No live/authenticated execution, testnet, owner runtime/data, credentials, capture, training, replay, archive/backfill, OOS/economic evaluation or promotion was performed. Issue #94 remains HOLD / NOT ACCEPTED; TOWNS remains hard-locked.

VERDICT: CHANGES REQUESTED
