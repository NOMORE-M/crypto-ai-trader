# W2 forecast-to-order availability gate

- Reject forecasts dated after the post-inference clock or more than five seconds after the feature cutoff.
- Recheck feature freshness after inference.
- Gate paper submission on forecast availability and the next candle open; persist the sampled submission time on the order request.
- Add synthetic future/equal/stale/inference and candle/quote timing regressions.
- Paper-only; no W1 matcher, training, calibration, owner data, replay, OOS or live changes.
