# W1 change — paper LIMIT minimum-notional contract

- Corrected the paper order filter to use submitted `limit_price * original quantity` for LIMIT orders.
- Kept the existing MARKET executable-price path separate; no unsupported MARKET reference-price semantics were inferred.
- Removed execution-price minimum-notional rejection during LIMIT matching and persisted-order refresh, including partial-fill residuals.
- Replaced the incorrect BUY regression; added invalid reduce-only SELL and persisted below-minimum partial-slice/resume coverage; removed a stale duplicate PR #395 SELL-fill expectation exposed by the first VM run.
- Files: `src/crypto_trader/trading_execution.py`, `tests/test_trading_execution.py`, `docs/coordination/W1.md`.
- Tests: synthetic pytest regressions added; owner VMware `scripts/vm_test.sh --no-merge` pending (no local test result claimed).
- Safety: paper-only; no runtime, credentials, owner stores, capture, training, replay, promotion or live execution.
