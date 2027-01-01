# W2 post-merge review — W1 PR #390 LIMIT minimum-notional contract

- **Reviewed PR:** [W1 PR #390](https://github.com/NOMORE-M/crypto-ai-trader/pull/390), branch `w1/limit-buy-executable-min-notional-20261225`.
- **Reviewed code head / merge:** exact tested head `72357685365080cc47d15bde8d65fa7e71b01e3c`; squash merge `259af2a9d5e580163278dc17cc37ffbf20af3810`.
- **Review baseline:** `main` at `4903c41017346815e2313781fda918bca8fe46d9`, which contains PR #390 and W2 PR #393.
- **Method:** source/test inspection of the merged call paths and comparison against Binance's official Spot filter contract. W2 did not run local Python tests, Ruff or mypy.

## Positive finding

PR #390 correctly identifies that the initial preflight must happen before mark/risk mutation, and computes the side-specific rounded executable price once. W1's final VMware run passed exact main `78fdc7b0ffe48c796bc6ed7de742962c3200ec74` and exact branch `72357685365080cc47d15bde8d65fa7e71b01e3c`; the PR records Ruff and mypy clean (18 files), pytest 750 passed / 1 skipped on main and 751 passed / 1 skipped on the branch, and quote-pilot report 19 passed on both. The supplied VM excerpt also confirms both exact SHAs PASS and `ALL_BRANCHES=PASS`.

## Finding — LIMIT min-notional is incorrectly evaluated at executable quote price

**Verdict: CHANGES REQUESTED.**

The research-lead correction on issue #389 superseded the earlier instruction to use executable quote price for marketable LIMIT orders. Binance's official Spot `MIN_NOTIONAL` definition states that an order's notional is `price * quantity`; the average previous-trade reference is used only when the filter is applied to MARKET orders, because MARKET orders have no submitted price. See [Binance Spot API filters — MIN_NOTIONAL](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md#min_notional).

The merged source still applies executable-price min-notional checks to LIMIT orders:

- `src/crypto_trader/trading_execution.py:3316-3330`, `submit_order()`: a marketable LIMIT uses `_execution_price()` as `minimum_notional_price`, falling back to `limit_price` only when there is no executable price.
- `src/crypto_trader/trading_execution.py:3622-3623`, `_match_order()`: all order types are checked using `order.quantity * execution_price`.
- `src/crypto_trader/trading_execution.py:3805-3809`, `process_open_orders()`: persisted orders are rejected/cancelled using executable-price notional before risk/matching.

The new `tests/test_trading_execution.py:909-928` case explicitly expects rejection for a marketable LIMIT BUY with submitted limit 101, quantity 1 and `min_notional=100.075`, because the ask-side rounded executable price is 100.05. Under the documented LIMIT filter, order notional is 101 and meets the threshold. The order is being rejected based on a different price from the filter's specified `price`.

The same inconsistency applies to reduce-only LIMIT SELLs and to persisted LIMIT orders on quote refresh. The current implementation can reject a compliant LIMIT order when executable bid/ask after slippage and tick rounding is below the submitted limit price's notional threshold, despite the limit order price itself satisfying the venue filter.

## Required W1 follow-up

Handoff [H-W2-to-W1-009](../handoffs/H-W2-to-W1-009-limit-order-min-notional-filter-contract.md) records the source paths and request:

1. For LIMIT orders, evaluate `min_notional` from `limit_price * original order quantity` before any mark/risk mutation, consistently across submission, matcher and persisted-order refresh.
2. Keep MARKET handling separate. Binance's MARKET filter uses an average previous-trade reference subject to `applyToMarket` / `avgPriceMins`; the current `Instrument.min_notional` field does not represent those options, so no new assumptions should be inferred in this W1 correction.
3. Add BUY and reduce-only SELL regressions where the submitted LIMIT notional is below/above the threshold independently of the current executable quote, and preserve resting, limit-bound and partial-fill behaviour.

W2's earlier post-merge review of PR #388 recommended an executable-price SELL mirror; that recommendation is withdrawn because the research-lead correction establishes order-price semantics for LIMIT filters.

## Validation and safety boundary

- PR #390's exact code head passed owner VMware, but a green run does not make a source contract mismatch correct. W2 did not repeat the tests; all findings here are source/docs analysis.
- No owner stores, credentials, runtime, public market requests, training, backfill, replay, OOS/economic evaluation, promotion, testnet or live action were used.
- This is a paper-simulator contract correction, not evidence of live readiness or profitability. Issue #94 remains OPEN / NOT ACCEPTED.

VERDICT: CHANGES REQUESTED
