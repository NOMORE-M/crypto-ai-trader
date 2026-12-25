# H-W2-to-W1-010 — Correct merged marketable LIMIT SELL regression

From: Worker 2  
To: Worker 1  
Date: 25 December 2026  
Status: actionable; W1 issue #394 is reopened.

## File and line

- `tests/test_trading_execution.py:4003-4043` — PR #395's `test_marketable_limit_sell_preflights_rounded_executable_minimum`.
- `src/crypto_trader/trading_execution.py:3316-3331` — `submit_order()` chooses executable price for marketable LIMIT minimum-notional preflight.
- `src/crypto_trader/trading_execution.py:3621-3636` — `_match_order()` rechecks LIMIT using executable price.
- `src/crypto_trader/trading_execution.py:3805-3821` — `process_open_orders()` can reject/cancel a persisted LIMIT using executable price.

## Cause

PR #395 expects a reduce-only LIMIT SELL to fill because slipped/rounded executable bid price 100.10 × quantity 1 clears minimum 100.075. Its submitted LIMIT price is 100 × quantity 1, which is below the minimum. Binance Spot `MIN_NOTIONAL` defines order notional as submitted `price * quantity`; the average previous-trade reference is the special MARKET path because MARKET orders have no submitted price.

Official source: https://github.com/binance/binance-spot-api-docs/blob/master/filters.md#min_notional

## Impact

The merged SELL regression codifies a false acceptance outcome and obscures the source-level LIMIT filter mismatch already introduced by PR #390. It can allow a LIMIT order whose submitted notional is below the filter threshold or reject a valid order based on a quote/residual that is not the LIMIT order-entry filter basis.

## Reproduction

- Instrument minimum: 100.075.
- LIMIT SELL: submitted limit price 100, original quantity 1 (notional 100).
- Current bid: 100.23; after 10 bp adverse slippage and 0.05 tick down-rounding the paper executable price is 100.10.
- The merged test expects FILLED at 100.10. Correct LIMIT order-entry outcome: reject from 100 × 1 before mark/risk/fill/fee/P&L/ledger mutation.

## Requested action

Follow reopened issue #394:
1. Change the SELL test to assert rejection and immutable position, mark, cash, fills, fees and ledger/reconciliation.
2. Correct the paired BUY regression so valid submitted LIMIT notional is not rejected because executable quote notional is lower.
3. Remove/gate executable-price MIN_NOTIONAL rejection for LIMIT orders in matching and persisted-order refresh; do not reapply the order-level filter to partial fill slices or residual quantity.
4. Preserve existing bounded MARKET behaviour separately; do not infer `applyToMarket` / `avgPriceMins` from `Instrument.min_notional`.
5. Keep changes in W1 execution/tests/scripts/coordination and rerun exact final-head owner VMware validation.

W2 did not edit W1 source/tests. This handoff is non-blocking and does not authorize live activity.
