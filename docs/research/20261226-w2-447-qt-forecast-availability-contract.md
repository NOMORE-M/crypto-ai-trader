# W2 #447 — Q_t forecast availability contract

## Decision

Keep production \`ModelForecast\` schema v2 unchanged. Its \`generated_at\` remains event-time (the current linear model uses \`features.as_of\`); it is not proof that a completed forecast was available to a downstream warning consumer. The research-only Q_t observation adds a separately versioned \`q_t_early_forecast_schema_v1\` envelope carrying that availability explicitly.

## DTO identity

\`QTEarlyForecastObservation\` wraps the exact immutable \`SurgeForecastObservation\` and adds:

- \`feature_row_id\`: the evaluator's exact instrument / timeframe / horizon / feature-time row identity.
- \`feature_available_at\`: receipt/availability of the completed feature row.
- Optional \`inference_started_at\` and \`inference_completed_at\` when the caller can supply the injected-clock lifecycle samples.
- \`forecast_available_at\`: publication/hand-off time when inference, validation and packaging are complete and the forecast is first consumable.
- \`first_future_candle_open_at\`: the event-time boundary \`feature_as_of + 1 ms\`, separate from wall-clock availability.
- Exact horizon name/duration, \`tau_id\` / duration and four-state probabilities.

The DTO is frozen and UTC-normalises every supplied timestamp. It verifies schema ID/version, exact row identity, 5m timeframe, frozen H membership, valid H/tau, availability not before feature receipt or the source forecast event time, optional inference start/completion not before feature receipt, forecast availability not before either inference timestamp, completion not before start, and source \`generated_at\` not after supplied inference completion. When four-state probabilities are included, \`p(early_target)+p(late_target)\` must equal the wrapped production full-surge probability. ModelForecast schema v2 is not rewritten or extended.

## Event scoring and replay semantics

The Q-episode scorer now indexes explicit observations by exact \`(instrument, feature_row_id/time, H, tau_id)\`. No forecast is created from a legacy \`SurgeForecastObservation\` alone; missing availability is counted as an explicit exclusion. It never falls back to \`generated_at\`.

For each Q episode and H/tau, the earliest valid threshold-crossing warning is selected using \`forecast_available_at\`. A warning is early only when:

\[
\text{forecast\_available\_at} < \text{canonical target time}
\]

and the target remains within the existing \(\tau\) window from the row's next-future-candle-open anchor. Lead time is canonical target time minus actual forecast availability. Equality at the target is late, not early. Full-surge threshold semantics (\(p(early)+p(late)\)) are preserved here; queued #450 owns any future early-target-only score change.

Execution replay also requires the explicit Q_t envelope. Its paper/research order-submission timestamp is no earlier than either \`forecast_available_at\` or \`first_future_candle_open_at\`; the first future candle must match the actual next candle in the supplied series. Replay output records the availability timestamp, not a reinterpretation of production \`generated_at\`.

Cohort episode construction, row outcomes, H/tau identifiers, one-event-per-Q-episode counting, censoring and twelve-post-boundary re-arm logic are unchanged.

## Synthetic regression scope

The synthetic suite covers delayed inference and later packaging, lead time from actual availability, availability after target, exact target-time equality as late, legacy missing-availability no-fallback, timezone-offset normalization, event-time future-open separation, invalid timestamp order/schema/tau and replay submission after delayed availability. It also asserts the research envelope remains schema v1 while wrapped production forecast remains schema v2.

No model is trained, no calibration is fitted and no predictive-performance, event-recall or economic result is produced. #347 remains at zero admitted historical exact ordinary-crypto Q_t rows. This is timestamp-contract correctness only; no owner data, runtime, replay on owner data, capture, backfill, OOS/economic evaluation, threshold selection, promotion, testnet or live activity occurred.