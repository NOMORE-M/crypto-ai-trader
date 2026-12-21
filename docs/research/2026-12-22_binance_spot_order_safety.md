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

## Validation status

The repository cannot be executed in the current GitHub-connected runtime because
there is no local checkout and no access to the owner's VMware environment. The
full VMware command remains:

    ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing

The tests on this branch are authored, not run. Do not treat this branch as accepted
until the exact head passes the full command in VMware. Live mode remains disabled;
the production LocalExchangeState provider and application runtime wiring remain
unfinished.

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
