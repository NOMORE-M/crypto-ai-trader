# W2 change — Q_t point-in-time feature readiness audit

- Added a source-backed readiness table and ordered first-baseline candle-only candidate vector for issue #392.
- Identified conditional quote/flow/depth inputs, missingness rules, feature/forecast time separation, spread unit mismatch and current dynamic feature-family discovery.
- Recorded the 480/481-candle lookback boundary and live/historical partial-candle validation gap for the #397 interface freeze.
- Files: `docs/research/20261226-w2-392-point-in-time-feature-readiness.md`, `docs/coordination/W2.md`, `README.md`.
- Scope: documentation-only source/test review; existing tests inspected but not executed. No code, training, capture, replay, OOS, owner-local data or live actions.
