# W1 post-merge review — W2 inference-completion and paper-submission gate

**Original change:** [W2 PR #415](https://github.com/NOMORE-M/crypto-ai-trader/pull/415), merged as `ba51da2ea38dbc9e571a7e52c98abba74cedce0e`.
**Correction:** [W2 PR #426](https://github.com/NOMORE-M/crypto-ai-trader/pull/426), exact tested head `e1921cdace25c234fa32aefa03b8a938e02dfee9`, merged as `d997f44e9bf64b8961c248bb6c7b56570a76d739`.
**Reviewed source baseline:** main `b1d594b88d2e052344667f5a60a5c812a7448b1f` (after W2 PR #430).
**Review method:** current-main source, tests and contract inspection. W1 did not run Python tests, Ruff, mypy or VMware validation for this review.

## Review findings

- `src/crypto_trader/ai_prediction_decision.py:444-463`: **SAFE.** `PredictionAssessment.inference_completed_at` is a runtime-only, aware-UTC assessment field. It is not added to `ModelForecast` or its persisted schema-v2 event-time contract.
- `src/crypto_trader/ai_prediction_decision.py:494-501, 503-522`: **SAFE.** Feature freshness is checked before inference and independently rechecked against the post-call completion sample. The injected clock is sampled immediately before and after synchronous `model.predict()`; a negative interval fails closed.
- `src/crypto_trader/ai_prediction_decision.py:523-538`: **SAFE.** Horizon identity is checked; `forecast.generated_at` cannot precede `features.as_of` or exceed the post-inference clock; the measured call duration alone is compared with `maximum_inference_delay`. The former `generated_at - features.as_of` comparison against that duration limit is absent.
- `tests/test_ai_prediction_decision.py:709-785`: **SAFE coverage.** Exact five-second duration is accepted; a call one millisecond over the configured limit and a backwards clock are rejected; negative configuration is rejected; and `test_event_time_offset_can_exceed_inference_delay_when_call_is_fast` accepts a six-second event-time offset with a ten-second-old (still eligible) feature and a zero-duration call. The regression also confirms the model-supplied event time is preserved.
- `tests/test_ai_prediction_decision.py:646-657`: stale input features are rejected before inference. The independent post-call freshness guard is present in source at lines 517-522; I did not locate a dedicated test that deliberately ages an otherwise-fresh feature past its configured maximum during the model call. This is a coverage note, not a remaining source defect.
- `src/crypto_trader/learning_application.py:6803-6860`: **SAFE.** The paper application skips submission unless its sampled submission time is at or after inference completion, `forecast.generated_at`, and the first future candle open (`last completed close_time + 1 ms`). That validated instant is passed into order construction as `order_submitted_at`.
- `tests/test_learning_application.py:2009-2152`: **SAFE coverage.** Tests prove the application waits for the first future candle, skips when submission time precedes inference completion, and on the normal path submits no earlier than inference completion and first-future-candle open.
- `src/crypto_trader/ai_prediction_decision.py:243-248`, `src/crypto_trader/learning_application.py:962-965, 1966-1978`, and `docs/contracts/model_signal.md:84-98`: **SAFE.** Forecast schema v2 remains enforced; the linear model still stamps `generated_at=features.as_of`; historical evaluation retains its event-time ordering; runtime completion remains separate metadata.

## Resolution

H-W1-to-W2-014 is resolved by W2 PR #426. The corrective change removes only the duplicate event-time-offset comparison and replaces the false-rejection expectation with the fast-call acceptance regression. The independent measured-duration, feature-freshness, forecast event-time, and paper submission-time gates remain intact. No further source-level defect was found in the requested review scope.

## Scope and limitations

This is an independent source/test review of inference availability and paper submission ordering. W1 changed no W2 source or tests and ran no tests or tooling for this review. The existing post-call freshness guard was source-verified; the test-coverage note above is non-blocking.

No live/authenticated execution, testnet, owner runtime/data, credentials, capture, training, replay, archive/backfill, OOS/economic evaluation or promotion was performed. Issue #94 remains HOLD / NOT ACCEPTED; TOWNS remains hard-locked.

VERDICT: APPROVED
