# W2 #418 — synthetic-only Q_t four-state outcome labeler

**Status:** isolated implementation complete; exact owner VMware validation pending.  
**Authority:** research-lead issue [#418](https://github.com/NOMORE-M/crypto-ai-trader/issues/418).  
**Base:** `b1d594b88d2e052344667f5a60a5c812a7448b1f`, after #413 merged.  
**Scope:** pure deterministic label construction from an eligible Q_t v1 feature row and completed 5m candles. This is not a production label, model, training or inference integration.

## Frozen identity and timing

The feature candle is the signal cutoff and is not part of the forward outcome path. Its inclusive `feature_as_of` timestamp is the candle close boundary. The entry anchor is exactly `feature_as_of + 1 ms`, the next 5m candle open. The anchor candle's open is the unadjusted Decimal entry price.

For each accepted horizon, the target barrier is `entry * 1.05` and the protective stop is `entry * 0.94`. The configured default horizons are `15m`, `30m`, `1h`, `4h`, `8h`, `12h`, `18h`, and `24h`; the 5m horizon is not part of this primary design.

## Outcome states and tau variants

For each horizon H, the primary tau is `min(H / 3, 15m)`. Keep H/3, fixed 5m, fixed 15m and fixed 30m challengers as separately named variants, omitting non-positive or `tau >= H` durations and de-duplicating equal durations in candidate order.

- `early_target`: target is touched before stop and its touch-candle `close_time` upper bound minus the entry anchor is <= tau.
- `late_target`: target is touched before stop, after tau, and within the complete H window.
- `stop_first`: stop is touched before target. A candle touching both is always stop-first; OHLC does not establish intrabar order.
- `no_event`: the entire H path is complete and neither barrier is touched.

The target and stop touch timestamps are the respective touch-candle `close_time` upper bounds. The outcome finalisation timestamp is the first barrier-touch upper bound, or the final complete candle close for `no_event`. A target after an earlier stop does not change the state.

## Completeness and censoring

A label state is emitted only after the entire H path has been verified. The expected candle count is H / 5m, beginning at the exact entry anchor and ending at `anchor + H - 1 ms`. Every candle must have the exact identity, 5m timeframe, UTC-aligned open, exact close boundary, ordered unique contiguous timestamps, complete availability and positive internally consistent OHLC prices. An unaligned H endpoint is excluded.

Missing anchor, gaps, duplicates, reordering, identity/timeframe mismatch, malformed timestamps or OHLC, unavailable/incomplete H history and invalid endpoints produce an `EXCLUDED` record with an explicit reason and no outcome state. A barrier touched in a partial path does not bypass the full-H completeness requirement and is not converted into `no_event`.

## IDs and interface

`q_episode_id` is SHA-256 over the unit-separator-joined exact `exchange_id`, `market_type`, `product_type`, `symbol`, literal `5m`, and UTC episode-start feature `feature_as_of.isoformat()`. It does not include H, tau or model score. The caller may pass `episode_start_feature_as_of` for an observation already belonging to a prior-started Q episode; when omitted, the single feature row is treated as the episode start.

Each `event_evaluation_id` is `{q_episode_id}|{horizon_name}|{tau_id}`. Each feature row/H/tau has a separate label ID. No label counts are pooled across horizons or tau variants.

Implementation: `src/crypto_trader/q_t_labels.py`. Synthetic regressions: `tests/test_q_t_labels.py`. The module imports only the shared Candle contract and the Q_t feature-row DTO; it is not imported by production prediction, training, calibration, decision, dashboard or execution paths.

## Evidence and limits

Tests cover target/stop/no-event states, tau boundaries and de-duplication, H boundaries, stop-first collisions, prior stop precedence, Decimal arithmetic, anchor and feature-candle exclusion, invalid forward paths, incomplete-horizon censoring and stable IDs. The tests are authored but **not yet run** in the owner VMware environment; exact-head `--no-merge` validation is pending.

Passing synthetic tests establishes deterministic contract behavior only. It does not establish #347 cohort admission (which remains empty), predictive value, market performance or profitability. No owner data, public archives, capture, backfill, replay, training, calibration, OOS/economic evaluation, promotion, testnet or live activity is authorized or performed. #94 remains OPEN / NOT ACCEPTED; Stage A remains HOLD / NOT STARTED; TOWNS remains hard-locked.
