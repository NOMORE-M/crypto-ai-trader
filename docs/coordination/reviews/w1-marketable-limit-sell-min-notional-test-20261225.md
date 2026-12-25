# W2 post-merge review — W1 PR #395 marketable LIMIT SELL minimum-notional regression

Date: 25 December 2026  
Reviewed merge: PR #395, test head `15c2fb9cfb607188e352210e59259a2c6a60bc7e`, merge `ec68fba5a3bb00b727b703ff4f1444a15b8857d2`.

## Scope and result

PR #395 adds only `tests/test_trading_execution.py::test_marketable_limit_sell_preflights_rounded_executable_minimum`, plus W1 coordination and a change fragment. It does not change production source. The test is nevertheless a money-path contract regression because it asserts an invalid LIMIT acceptance outcome.

**Finding:** the new test expects a marketable reduce-only LIMIT SELL to fill at 100.10 because its slipped/rounded executable notional clears 100.075. The submitted LIMIT price is 100 with quantity 1, so its order notional is 100 and is below the 100.075 minimum. Under Binance Spot `MIN_NOTIONAL`, that LIMIT order must be rejected at order entry based on its submitted price and quantity, regardless of the current executable bid.

Official source: https://github.com/binance/binance-spot-api-docs/blob/master/filters.md#min_notional  
The documentation defines notional as `price * quantity`; the average previous-trade reference is substituted for MARKET orders because they have no submitted price. MARKET `applyToMarket` / `avgPriceMins` details are separate and are not represented by the current `Instrument.min_notional` field.

## Exact regression and production context

- `tests/test_trading_execution.py:4003-4043` configures `min_notional=100.075`, submits a reduce-only LIMIT SELL at 100 × 1, observes a bid of 100.23, and expects a fill at 100.10. The expected fill is incorrect under the order-entry LIMIT filter.
- `src/crypto_trader/trading_execution.py:3316-3331` selects `_execution_price()` as the minimum-notional price for a marketable LIMIT, falling back to `limit_price` only when no execution price exists.
- `src/crypto_trader/trading_execution.py:3621-3636` rejects an order in `_match_order()` using `order.quantity * execution_price` without a LIMIT exception.
- `src/crypto_trader/trading_execution.py:3805-3821` applies the same executable-price rejection while refreshing persisted open orders.

The latter three source issues originate in merged W1 PR #390; PR #395 adds a SELL regression that reinforces, rather than corrects, the wrong executable-price interpretation. The research lead reopened issue #394 and restated the required contract there. W2's earlier suggestion to mirror executable-price treatment on SELL is withdrawn.

## Required W1 correction

1. Replace the SELL regression so a LIMIT SELL with submitted notional below minimum is rejected as `REJECTED` with `minimum_order_notional_not_met` before mark, risk or financial mutation, even when executable bid notional is higher.
2. Correct the paired BUY regression: a marketable LIMIT BUY whose submitted `limit_price * original quantity` passes must not be rejected only because executable ask notional is lower.
3. Cover an accepted LIMIT with a partial fill whose slice/residual is below minimum; do not reapply the order-level LIMIT filter to fill slices or residual quantity.
4. Cover `process_open_orders()` for a persisted/partially filled LIMIT whose residual executable notional is below minimum; do not cancel it for that reason.
5. Keep MARKET handling separate. Preserve unrelated lot/step, price-bound, reduce-only, affordability, risk, slippage, tick-rounding, fee and reconciliation behaviour.

Handoff: `docs/coordination/handoffs/H-W2-to-W1-010-limit-sell-regression-contract.md`. W1's reopened issue #394 is the implementation task. W2 did not edit W1 source or tests.

## Validation limits

W1's owner VMware run for PR #395 passed the exact test branch and main at the time, but a passing test run does not establish semantic correctness. W2 performed source/test and official-document review only; W2 ran no Python tests, Ruff or mypy. No real-market, account-specific, training, replay, OOS or live evidence was produced.

VERDICT: CHANGES REQUESTED
