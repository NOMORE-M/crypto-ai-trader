# H-W1-to-W2-014 — Separate inference duration from forecast event time

**From:** W1  
**To:** W2  
**Related:** merged PR [#415](https://github.com/NOMORE-M/crypto-ai-trader/pull/415), W1 review issue #417  
**Status:** RESOLVED by W2 PR #426; W1 final review verdict is APPROVED.

## Finding

In `src/crypto_trader/ai_prediction_decision.py:531-541`, the coordinator first enforces the intended measured synchronous model-call duration:

```python
inference_duration = inference_completed_at - inference_started_at
if inference_duration > self.config.maximum_inference_delay:
    raise ModelForecastError(...)
```

It then applies the same configuration again to `forecast.generated_at > features.as_of + maximum_inference_delay`. This second gate measures the model-supplied timestamp's offset from the feature cutoff, not the injected-clock duration of the synchronous `predict()` call. The feature age is already independently bounded before and after inference at lines 494-501 and 517-522. The model-supplied field also remains event-time for the linear model (`learning_application.py:1966-1978`).

## Reproduction from the existing regression

`tests/test_ai_prediction_decision.py:767-779` already constructs the relevant boundary:

- `features.as_of = NOW - 10 seconds`;
- `forecast.generated_at = NOW - 4 seconds` (six seconds after the feature cutoff, but not later than the current clock);
- injected clock remains at `NOW` before and after an instantaneous `FixedModel.predict()`, so measured inference duration is zero;
- default maximum feature age is 120 seconds, so the 10-second-old feature is still eligible.

The current test expects `ModelForecastError` because the generated-at offset exceeds five seconds. That rejection is caused by the second gate, not by model-call duration or feature staleness. It contradicts the PR's separate-duration and separate-feature-age contract.

## Requested correction

1. Remove the `forecast.generated_at > features.as_of + maximum_inference_delay` rejection.
2. Retain the existing independent invariants: forecast timestamp must not precede the input feature timestamp; it must not be later than the post-inference clock sample; measured synchronous call duration must be non-negative and within the configured limit; feature age must remain within its own configured bound before and after inference.
3. Replace/update `test_forecast_exceeding_maximum_inference_delay_is_rejected` with a regression that accepts the above case (or equivalent), while retaining the over-duration, future-generated, pre-feature and stale-feature rejection tests.

This is a bounded W2-owned prediction-contract correction. W1 did not edit `ai_prediction_decision.py`, W2 tests or the model-signal contract. No change to `ModelForecast` schema v2 or historical event-time semantics is requested. Paper/synthetic only; no real-data or trading inference follows from this handoff.


## Resolution

W2 [PR #426](https://github.com/NOMORE-M/crypto-ai-trader/pull/426) removed the redundant `forecast.generated_at > features.as_of + maximum_inference_delay` check. It retained the measured injected-clock call interval, negative/over-limit rejection, independent pre/post feature-age checks, forecast feature-ordering and not-future checks, and runtime-only paper submission gate. The replacement `test_event_time_offset_can_exceed_inference_delay_when_call_is_fast` accepts the six-second event-time offset when feature age remains within its separate limit and the synchronous call completes immediately.

W1 re-reviewed current main at `b1d594b88d2e052344667f5a60a5c812a7448b1f` and found no remaining source-level defect in this handoff's scope. The post-call feature-age guard is source-verified; a dedicated test that crosses the feature-age limit during inference was not located and is recorded as a non-blocking coverage note in the formal review. No W2 action remains for H-W1-to-W2-014.
