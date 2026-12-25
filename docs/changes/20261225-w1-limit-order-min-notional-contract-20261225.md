# W1 change — paper LIMIT minimum-notional contract

- Corrected the paper order filter to use submitted `limit_price * original quantity` for LIMIT orders.
- Kept the existing MARKET executable-price path separate; no unsupported MARKET reference-price semantics were inferred.
- Removed execution-price minimum-notional rejection during LIMIT matching and persisted-order refresh, including partial-fill residuals.
- Corrected BUY and reduce-only SELL order-price regressions; added persisted partial-fill/resume and missing-ask LIMIT BUY reject/defer/fill coverage; removed the stale duplicate PR #395 SELL-fill test.
- Files: `src/crypto_trader/trading_execution.py`, `tests/test_trading_execution.py`, `docs/coordination/W1.md`.
- Tests: synthetic regressions added; prior head `d983abba8d2dab7c162bc0bdbae8dc1d07a9bfea` passed against main `30e789e4ac8753d31ea59ba7dfe44d0c0b8afb3f`; newer missing-ask fix awaits owner VMware exact-head validation.
- Safety: paper-only; no runtime, credentials, owner stores, capture, training, replay, promotion or live execution.
