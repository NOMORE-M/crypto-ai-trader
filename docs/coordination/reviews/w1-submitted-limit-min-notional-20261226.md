# W2 post-merge review — W1 PR #400 submitted-price LIMIT minimum-notional correction

- **Reviewed PR:** [W1 PR #400](https://github.com/NOMORE-M/crypto-ai-trader/pull/400), which closes issue #394 and resolves H-W2-to-W1-011.
- **Reviewed code head / merge:** W1 head `3b6e9164b793800c9fe3cf8f770586cf4a551c08`; squash merge `5020ad61744cc95f9b5bb1b326bdf2ed455db3cd`.
- **Review baseline:** post-PR-409 main `c2e3acdc562471134a4528f26ad494d5818b8aac`; code inspected on the current main tree after W1 PR #408 and W2 PR #409.
- **Method:** source/test-path review and comparison with Binance's official Spot filter documentation. W2 did not run local Python tests, Ruff or mypy.

## Contract source

Binance Spot documents an order's notional as `price * quantity`. For LIMIT orders, the submitted limit price is the order price. The average-previous-trade reference is the separate MARKET-order case because MARKET orders have no submitted price, subject to the filter's `applyToMarket` setting and `avgPriceMins`. See [Binance Spot API filters — MIN_NOTIONAL](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md#min_notional).

## Call-path review

1. **Initial submission:** `src/crypto_trader/trading_execution.py:3379-3399` selects `order.limit_price` for LIMIT and checks `order.quantity * minimum_notional_price`. This check occurs before the BUY/missing-ask deferral at lines 3401-3404, the SELL/missing-bid deferral, `update_mark()` and risk evaluation. An under-minimum LIMIT is rejected before mark, position, cash, fill, fee or P&L mutation.
2. **Matching:** `src/crypto_trader/trading_execution.py:3686-3702` restricts the executable-price minimum check to MARKET orders. A LIMIT order accepted at entry is not re-rejected because the current quote, individual fill slice or residual quantity is below the order-level threshold.
3. **Persisted-order refresh:** `src/crypto_trader/trading_execution.py:3884-3892` likewise gates the executable-price check to MARKET orders in `process_open_orders()`. A previously accepted LIMIT can resume and complete without applying its original order-level filter to each remaining slice.
4. **Earlier W2 finding resolved:** the entry preflight now precedes the BUY/no-ask return. The missing-ask bypass reported in [H-W2-to-W1-011](../handoffs/H-W2-to-W1-011-limit-buy-no-ask-preflight.md) is closed by this ordering.

## Regression coverage reviewed

- `tests/test_trading_execution.py:1070-1113`: marketable LIMIT BUY passes from submitted notional (101) despite a lower rounded ask fill price (100.05).
- `tests/test_trading_execution.py:1115-1170`: reduce-only marketable LIMIT SELL below the submitted-price minimum rejects before mark/financial mutation, although the executable bid would be above the threshold.
- `tests/test_trading_execution.py:1171-1258`: a persisted LIMIT order remains valid through multiple partial fills where each slice and the residual are below the order-level minimum.
- `tests/test_trading_execution.py:1578-1623` and `1624-1685`: an under-minimum LIMIT BUY with no ask rejects without mutation; a valid LIMIT BUY waits for an ask and then fills.

The inspected implementation and regressions satisfy issue #394's submitted-price LIMIT contract. No additional finding is raised against PR #400.

## Scope limitations and validation

- The current `Instrument.min_notional` abstraction does not represent Binance's `applyToMarket`, `avgPriceMins`, or the separate `NOTIONAL` filter's min/max settings. This review approves the LIMIT order-price semantics only; it does not claim that the paper simulator's MARKET filter is an exact live Binance filter implementation.
- PR #400's description records owner VMware `PASS` for exact main `6c6e49e108e51b332cbb74dc4e9dc327d5bba115` and exact W1 head `3b6e9164b793800c9fe3cf8f770586cf4a551c08`, with `ALL_BRANCHES=PASS`. The later 26 December owner run also passed main `7981e37d499d353c2b946af2532bce1f7ac4bfc4` and the exact W2 PR #409 branch; the pasted output supplied no suite totals.
- No W2 local tests, Ruff or mypy were run for this source review.
- Synthetic paper contract only. This is not a live-readiness or profitability approval. No owner data, runtime, credentials, quote capture, training, replay, OOS/economic evaluation, promotion, testnet or live activity was used. Issue #94 remains OPEN / NOT ACCEPTED.

VERDICT: APPROVED
