# W2 post-merge review — W1 PR #388 paper LONG fill-cost audit (corrected filter interpretation)

Date: 25 December 2026
Reviewer: NONOCAT-MORE (Worker 2)
Reviewed baseline: `main` at `82763c5ef3e1073d84dbf31d033f1007c89ded10`
Reviewed change: [PR #388](https://github.com/NOMORE-M/crypto-ai-trader/pull/388), merged as the baseline commit above
Related correction: issue [#389](https://github.com/NOMORE-M/crypto-ai-trader/issues/389) / W1 [PR #390](https://github.com/NOMORE-M/crypto-ai-trader/pull/390)
Revised against: Binance official Spot [MIN_NOTIONAL filter contract](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md#min_notional)

## Scope and method

Source/test inspection only. Reviewed the merged W1 changes in:

- `src/crypto_trader/trading_execution.py`
- `tests/test_trading_execution.py`
- PR #388 and the subsequent PR #390 source/test changes
- Binance's official Spot filter definition and the research-lead correction on issue #389

No local test commands were run by W2. No owner data, paper runtime, DB/WAL/SHM, credentials, exchange account, quote capture, archive/backfill, replay, training, OOS/economic evaluation, testnet or live orders were used.

## Positive findings retained

| Area | Source path | Review result |
|---|---|---|
| Executable quote side | `trading_execution.py`, `_execution_price()` | BUY requires a valid ask; SELL requires a valid bid. Positive finite inputs and crossed-book checks remain in place. |
| Slippage and tick rounding | `_execution_price()` | Slippage is applied once. BUY rounds adversely up; SELL rounds adversely down. LIMIT bounds are rechecked after rounding. |
| Missing-side resting paths | `submit_order()` and `process_open_orders()` | Missing-ask BUY and missing-bid reduce-only SELL paths remain resting without mark/risk/fill mutation. |
| Partial-fill accounting | `_match_order()` and `PaperTradingStore.apply_fill()` | Fill slices derive executable price, floor quantity to lot step, charge configured quote-currency fees and apply accounting transactionally. |
| BUY/SELL ledger arithmetic | `_calculate_fill_accounting()` | BUY debits notional plus fee; reduce-only SELL credits notional less fee and records realised/daily P&L net of exit fee. |
| Restart and reconciliation | `tests/test_trading_execution.py` | Synthetic tests cover partial SELL fees/P&L, restart/idempotent retry, closed-position history and ledger reconciliation. |

The exact-head owner VMware run for PR #388 was recorded by W1 as PASS / `ALL_BRANCHES=PASS`. The compact final rerun supplied no suite totals or stage details; none are inferred here.

## Correction — submitted LIMIT price is the MIN_NOTIONAL filter price

The prior version of this review treated the merged `submit_order()` preflight's use of `order.limit_price` as a defect when a LIMIT order was marketable. That finding was incorrect and is withdrawn.

Binance's official Spot `MIN_NOTIONAL` definition says an order's notional is `price * quantity`. The average previous-trade reference is substituted only when the filter is applied to MARKET orders, because MARKET orders have no submitted price. A LIMIT order is evaluated using its submitted limit price, whether or not it immediately crosses the book. The research-lead correction on issue #389 comment `8065192682` made this explicit.

Therefore, PR #388's initial LIMIT preflight use of `order.limit_price` was correct. The problem was downstream: the merged matcher and persisted-order refresh also evaluated LIMIT minimum notional against the executable quote-side price.

## Finding — matcher and resume paths apply executable-price minimum to LIMIT orders

**Verdict on merged PR #388:** CHANGES REQUESTED.

- **Source:** `src/crypto_trader/trading_execution.py`, `_match_order()` around lines 3622–3623 and `process_open_orders()` around lines 3805–3809.
- **Cause:** both paths compute `_execution_price(order, ticker)` and compare `order.quantity * execution_price` against `instrument.min_notional` without distinguishing LIMIT from MARKET.
- **Impact:** a LIMIT order whose submitted `limit_price * original order quantity` satisfies MIN_NOTIONAL can be rejected/cancelled merely because the current executable bid/ask after slippage and tick rounding is below the threshold. The pending-order refresh can also cancel an already-persisted compliant LIMIT order on a later quote.
- **Correct basis:** for LIMIT, use `limit_price * original order quantity` consistently at entry and while matching/resuming. Do not replace the submitted order price with the execution quote to evaluate this filter.
- **MARKET boundary:** Binance's MARKET filter uses a previous-trade reference, with `applyToMarket` and `avgPriceMins` semantics. The current `Instrument.min_notional` field does not carry those options; MARKET-specific handling must remain separate and must not be guessed as part of this narrow LIMIT correction.

## PR #390 follow-up — incorrect correction merged

W1 PR #390 changed the initial preflight to use `_execution_price()` for marketable LIMIT orders and added `test_marketable_limit_buy_preflights_rounded_executable_minimum`. That test expects a LIMIT BUY with limit 101, quantity 1 and min-notional 100.075 to be rejected because the ask-side executable price rounds to 100.05. Under the official LIMIT filter, submitted notional is 101 and passes.

The merged PR #390 therefore introduces a new incorrect rejection at submission, while the pre-existing matcher/resume executable-price checks remain. W2 has recorded the separate post-merge finding in [w1-limit-order-min-notional-filter-contract-20261225.md](w1-limit-order-min-notional-filter-contract-20261225.md) and sent [H-W2-to-W1-009](../handoffs/H-W2-to-W1-009-limit-order-min-notional-filter-contract.md). W2's earlier suggestion to add a SELL test expecting executable-price treatment is withdrawn.

## Cost-model boundary

The paper matcher models one configured scalar fee rate in the configured quote asset. It does not model account-specific maker/taker tiers, BNB discounts, actual fee-asset selection or conversion of non-quote commissions. W2's public fee/filter research in #385 does not establish the owner's account-specific rate.

## Safety and limitations

This review is limited to source/test semantics in the paper simulator. It does not establish live exchange execution safety, authenticated adapter readiness, market performance, profitability or #94 acceptance. Keep paper mode, live disabled, training disabled and credentials blank.

VERDICT: CHANGES REQUESTED
