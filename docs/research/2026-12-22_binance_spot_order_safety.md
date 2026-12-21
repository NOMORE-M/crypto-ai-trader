# Binance Spot order-safety audit — 22 December 2026

## Findings from the executable order path

The paper strategy's protective exit path builds OrderRequest(reduce_only=True) in
src/crypto_trader/trading_execution.py (around line 3330). The shared
IndependentRiskManager permits a reducing SELL only when the signed local position
is positive and the requested quantity does not exceed it
(src/crypto_trader/ai_prediction_decision.py, around lines 678–721).

The original BinanceSpotAdapter._submit_order_locked rejected every
reduce_only=True order because Binance Spot does not expose a reduceOnly wire
parameter. That made the common paper/risk contract incompatible with a future Spot
adapter exit path. The order builder had no alternate mapping for a Spot SELL.

A second safety gap was that submit_order checked the account's Spot permission but
did not require reconcile() to have succeeded in the current adapter process. The
LocalExchangeState argument was optional, and the public reconcile() correctly
returned durable_local_state_provider_not_configured when it was absent, but that
report was not a gate on the first POST. A caller that enabled allow_trading and
supplied valid credentials could therefore reach order placement without the
required local-vs-remote check.

## Change on branch fix/binance-spot-startup-reconciliation-20261222

- Every new adapter process starts with reconciliation readiness false.
- Before its first new order, the adapter compares durable local balances, tracked
  positions and open orders against the authenticated Spot account. Missing state,
  account errors or any mismatch leave the adapter blocked. Read-only lookups and
  emergency cancellation remain available.
- A Spot SELL must be marked reduce_only=True; a reduce-only BUY is rejected
  because this adapter is long-only Spot.
- A reducing SELL is allowed only when a durable local snapshot contains a positive
  quantity for that instrument and the order quantity is no greater than that local
  position. Existing free-base-balance, tick/lot/notional and fee checks still apply.
- No reduceOnly parameter is sent to Binance. The order is a normal Spot SELL,
  bounded locally by the reconciled position and the exchange's free base balance.
- Regression coverage is added with httpx.MockTransport; no real account, keys,
  testnet or order is used.

## Validation status — owner VMware result recorded 22 December 2026

The adapter change and the companion point-in-time spread corrections were tested together by the owner in VMware on Python 3.12.3. The original combined commit was `3c192a18073cf09f0eb61c015de0d97207676c8f`, with Git tree `e5da3d910dd1b061002778d9c1a104a98f63118c`.

- Ruff: all checks passed.
- Mypy: no issues found in 20 source files.
- Pytest: 599 passed, 1 skipped in 51.01s.
- Total coverage: 82% (12,529 statements; 2,314 missed).
- All three exit statuses were 0; the owner reported `FULL_SUITE=PASS`.

The one skipped test is the optional read-only Binance integration in `tests/test_market_intelligence.py`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. It was not run. No private account, credentials, testnet or order was used.

After PR #275 merged, the PR #276 branch was rebased onto merge commit `aec6cb9ae31fef1793163c42690b20d123ee5166` while preserving the identical tested Git tree. A later docs-only checkpoint compared all 37 Python source/test blobs and confirmed none changed. PR #276 merged into `main` as `27412c9db6a9513c0450901837ccd8470f00f362`.

The production `LocalExchangeState` provider and application runtime wiring remain unfinished; live mode remains disabled.

## Official contract reviewed

- Binance Spot REST general information:
  https://developers.binance.com/en/docs/products/spot/rest-api
  Read 22 December 2026. Confirms order mutations can time out with unknown execution
  state and callers must query order status rather than assume failure.
- Binance Spot filters:
  https://github.com/binance/binance-spot-api-docs/blob/master/filters.md
  Read 22 December 2026. Confirms symbol PRICE_FILTER, LOT_SIZE,
  MIN_NOTIONAL / NOTIONAL rules and their market-order applicability.
- Binance Spot trade REST reference:
  https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md
  Read 22 December 2026. Confirms the Spot new-order request contract; no
  reduceOnly field is part of the Spot new-order parameters.

The official references define API behavior; they do not prove this account's region,
permissions, fee tier or trading eligibility. No account was accessed.
