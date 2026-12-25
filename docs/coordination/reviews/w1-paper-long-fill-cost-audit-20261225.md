# W2 post-merge review — W1 PR #388 paper LONG fill-cost audit

Date: 25 December 2026
Reviewer: NONOCAT-MORE (Worker 2)
Reviewed baseline: `main` at `82763c5ef3e1073d84dbf31d033f1007c89ded10`
Reviewed change: [PR #388](https://github.com/NOMORE-M/crypto-ai-trader/pull/388), merged as the baseline commit above
Follow-up: [issue #389](https://github.com/NOMORE-M/crypto-ai-trader/issues/389) / [PR #390](https://github.com/NOMORE-M/crypto-ai-trader/pull/390)

## Scope and method

Source/test inspection only. Reviewed the merged W1 changes in:

- `src/crypto_trader/trading_execution.py`
- `tests/test_trading_execution.py`
- PR #388 body and its exact-head VMware result

No local test commands were run by W2. No owner data, paper runtime, DB/WAL/SHM, credentials, exchange account, quote capture, archive/backfill, replay, training, OOS/economic evaluation, testnet or live orders were used.

## Positive findings

| Area | Source path | Review result |
|---|---|---|
| Executable quote side | `trading_execution.py`, `_execution_price()` around lines 3521–3563 | BUY requires a valid ask; SELL requires a valid bid. The old last-trade fallback for BUY is removed. Both sides validate positive finite price inputs and reject crossed bid/ask. |
| Slippage and tick rounding | `_execution_price()` around lines 3521–3563 | Slippage is applied once. BUY rounds adversely up; SELL rounds adversely down. LIMIT bounds are rechecked after rounding. |
| Missing-side resting paths | `submit_order()` around lines 3313–3356 and `process_open_orders()` around lines 3770–3838 | Missing-ask BUY and missing-bid reduce-only SELL paths remain resting without mark/risk/fill mutation; normal matching resumes when an executable side quote returns. |
| Partial-fill accounting | `_match_order()` and `PaperTradingStore.apply_fill()` | Each fill slice derives its executable price, rounds quantity to the lot step, charges one configured quote-currency fee on that slice, and applies accounting transactionally. |
| BUY/SELL ledger arithmetic | `_calculate_fill_accounting()` around lines 2020–2150 | BUY debits quote cash by notional plus fee. Reduce-only SELL credits notional less fee and records realised/daily P&L net of exit fee. |
| Restart and reconciliation | `tests/test_trading_execution.py` partial SELL/restart coverage | Synthetic tests pin partial SELL fees/P&L, restart/idempotent retry, closed-position history and ledger reconciliation. |

The PR records an exact-head owner VMware PASS before merge. The final merge-candidate run reported main `199bfd1cfe465370624442cdd73a202dc475b21e` PASS, W1 branch `229be688739c3d07f6a652d5b657e5139906385e` PASS and `ALL_BRANCHES=PASS`. The compact final rerun did not include stage totals, so this review does not infer additional totals from it.

## Finding — marketable LIMIT minimum-notional preflight used the limit price instead of executable price

**Verdict on the merged code:** CHANGES REQUESTED.

- **Source:** `src/crypto_trader/trading_execution.py`, `TradingExecutionModule.submit_order()`, approximately lines 3313–3356.
- **Triggering order:** marketable LIMIT BUY whose limit price is above the current ask, where the limit-price notional clears `instrument.min_notional` but the ask-side execution price after adverse slippage and tick rounding does not.
- **Failure mechanism:** the merged preflight selected `order.limit_price` for every LIMIT order. It then updated the paper mark and called the independent risk manager. `_match_order()` independently calculated the rounded executable ask and checked minimum notional again. A below-minimum marketable order could therefore mutate the mark before the matcher rejected it. Cash, position quantity, fills and fees were not applied, but the preflight no-mutation invariant was still violated.
- **Deterministic reproduction:** limit price 101, ask 100.02, tick 0.05, quantity 1, minimum notional 100.075. The executable BUY rounds up to 100.05, so executable notional is below the minimum even though the submitted limit-price notional is above it.
- **Consequence:** rejected BUY can update the mark and run risk work before rejection. This is an observable state mutation on a path intended to fail before marking.
- **Minimal regression:** open a paper LONG, submit the marketable LIMIT BUY above, and assert rejection with no mark, cash, position, fill, fee, daily-P&L or ledger mutation.

W1 reproduced this failure test-first on VMware in issue #389: main `82763c5ef3e1073d84dbf31d033f1007c89ded10` passed; test-only head `9c58f011fe6f555edc1e59bd937b509bd11d2c4a` failed the no-mutation assertion with 749 passed / 1 failed / 1 skipped. W1 then applied the smallest preflight correction in PR #390: calculate `_execution_price(order, ticker)` once and use it for minimum notional whenever an executable price exists; for a resting LIMIT with no executable price, retain the submitted limit as its notional basis.

PR #390's current head at the time of this review is `72357685365080cc47d15bde8d65fa7e71b01e3c`. A prior head `91867291046540a408fa95ad94c058b50ffe2835` passed the owner VMware command, but the documentation-only refresh advanced the PR head; exact-head validation is still required before W1 merges. This review does not claim that the refreshed head has passed.

### Additional coverage recommendation for PR #390

The source correction is side-symmetric, but the new regression currently exercises the BUY case. Add a marketable LIMIT SELL counterpart if convenient: choose a submitted limit price whose notional is below the minimum while the bid-side, slipped and adversely tick-rounded executable price is above the minimum. The old code would reject prematurely using the lower limit; the corrected code should preflight using executable price and allow matching. This is a coverage recommendation, not a finding that the current PR #390 source fix is incorrect.

## Cost-model boundary

The paper matcher still models one configured scalar fee rate in the configured quote asset. It does not model account-specific maker/taker tiers, BNB discounts, actual fee-asset selection or conversion of non-quote commissions. W2's public Binance fee/filter research is separately documented in #385 and does not establish this owner's actual rate. Do not describe the paper fee scalar as realised exchange commission or use this PR as market-economics evidence.

## Safety and limitations

This review is limited to source/test semantics in the paper simulator. It does not establish live exchange execution safety, authenticated adapter readiness, market performance, profitability or #94 acceptance. Keep paper mode, live disabled, training disabled and credentials blank.

VERDICT: CHANGES REQUESTED
