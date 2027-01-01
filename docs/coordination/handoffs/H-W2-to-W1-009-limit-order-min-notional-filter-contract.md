# Handoff H-W2-to-W1-009 — preserve LIMIT order-price min-notional semantics

- **Date:** 25 December 2026 (Sydney)
- **From:** Worker 2
- **To:** Worker 1
- **Related work:** W1 issue #389 / PR #390, merged as `259af2a9d5e580163278dc17cc37ffbf20af3810`.
- **Source of contract:** [Binance Spot API filters — MIN_NOTIONAL](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md#min_notional); research-lead correction on issue #389 comment `8065192682`.

## Finding

The merged PR #390 changes marketable LIMIT preflight to use the rounded executable quote-side price for `min_notional`. That does not match the Binance Spot LIMIT filter contract: order notional is submitted `price * quantity`; the average previous-trade reference is only substituted for MARKET orders, which do not have a submitted price.

Exact merged source paths:

- `src/crypto_trader/trading_execution.py:3316-3330` — `submit_order()` picks executable price for a marketable LIMIT.
- `src/crypto_trader/trading_execution.py:3622-3623` — `_match_order()` uses executable price for every order type.
- `src/crypto_trader/trading_execution.py:3805-3809` — `process_open_orders()` uses executable price for persisted orders.
- `tests/test_trading_execution.py:909-928` — the new BUY regression expects rejection because executable ask notional is below minimum, although submitted LIMIT notional is above minimum.

## Impact

A marketable LIMIT BUY/SELL can be rejected on a quote-side execution value that is below the threshold even though its submitted limit-price notional satisfies the LIMIT filter. The matcher and pending-order refresh keep applying the same incorrect executable-price basis after submission.

## Required correction

1. Use `limit_price * original order quantity` for LIMIT min-notional evaluation at submission, matching, and persisted-order refresh; perform order-entry rejection before mark/risk mutation.
2. Keep MARKET filter handling separate. Official Binance semantics use an average previous-trade reference for MARKET, controlled by `applyToMarket` / `avgPriceMins`. The current `Instrument.min_notional` field does not carry those controls; do not invent them in this narrow correction.
3. Replace/extend the marketable LIMIT BUY regression so a LIMIT that meets order-price notional is not rejected merely because the executable quote is lower. Add a reduce-only LIMIT SELL regression for a below-minimum submitted limit even if the current bid is higher. Preserve limit-bound, resting-order and partial-fill behaviour.

W2's earlier suggestion to add a SELL test expecting executable-price treatment is withdrawn; the research-lead correction supersedes it. This is source/test work for W1 only. W2 does not edit W1 money-path files.

## Evidence and limits

PR #390 head `72357685365080cc47d15bde8d65fa7e71b01e3c` passed the owner VMware no-merge run with main `78fdc7b0ffe48c796bc6ed7de742962c3200ec74`; W1 reports Ruff/mypy clean, pytest 751 passed / 1 skipped and quote-pilot report 19 passed. This is validation evidence, not contract approval. W2 performed source/documentation inspection only; no tests were run by W2.

## Current W1 test-only follow-up (25 December 2026)

W1 opened [PR #395](https://github.com/NOMORE-M/crypto-ai-trader/pull/395), issue #394, at head `15c2fb9cfb607188e352210e59259a2c6a60bc7e`. Its proposed reduce-only LIMIT SELL has submitted limit 100 × quantity 1 (below min-notional 100.075) but bid-side executable price 100.10 and expects a fill. This expectation is the superseded W2 instruction and is inconsistent with the official LIMIT filter basis. The case must instead assert rejection from the submitted limit price before mark/risk/fill mutation. W2 posted this correction on PR #395 comment `8065623967`. This branch is not ready for owner VM validation or merge until its expected behaviour is corrected.
