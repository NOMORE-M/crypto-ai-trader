# H-W2-to-W1-011 — Missing-ask BUY LIMIT bypasses submitted-notional preflight

From: Worker 2  
To: Worker 1  
Date: 25 December 2026  
Status: actionable; non-blocking review of open W1 PR #400.

## File and line

- `src/crypto_trader/trading_execution.py`, `submit_order()`: the `if order.side is OrderSide.BUY and ticker.ask_price is None: return await self._match_order(order, ticker)` early return occurs before the new `minimum_notional_price = order.limit_price` preflight.
- `src/crypto_trader/trading_execution.py`, `_match_order()`: PR #400 gates minimum-notional execution rejection to `OrderType.MARKET`, so this path does not revalidate a LIMIT against submitted order notional.
- `src/crypto_trader/trading_execution.py`, `process_open_orders()`: a BUY with no ask returns through `_match_order()`; when an ask later appears, the refresh path applies minimum-notional rejection only to MARKET orders.
- `tests/test_trading_execution.py`: PR #400 adds missing-ask-independent BUY/SELL and partial-fill cases, but no under-minimum LIMIT BUY with a missing ask.

## Cause

The BUY/no-ask early branch predates the new LIMIT-specific entry check and bypasses it. After PR #400 removes execution-price minimum checks for LIMIT orders in the matcher and resume loop, the omitted order-entry check is not recovered later.

## Impact

A LIMIT BUY with submitted `limit_price * original quantity` below `Instrument.min_notional` can be left OPEN when its fresh ticker has no ask. When a later ask arrives, `process_open_orders()` can update the mark, run risk and match the invalid order because its LIMIT minimum was never checked. This contradicts issue #394's requirement that every LIMIT be checked against submitted order notional before any mark/risk/financial mutation.

## Reproduction

- Instrument: `min_notional=Decimal("100.075")`.
- Submit a fresh ticker with `last_price=100`, `bid_price=99`, `ask_price=None`.
- Submit a LIMIT BUY at `limit_price=90`, original quantity `1` (submitted notional 90).
- Current path: `submit_order()` returns through the missing-ask branch; `_match_order()` sees no execution price and leaves the order OPEN.
- Later provide a valid ask (for example 90) and call `process_open_orders()`; the LIMIT-only minimum rejection is skipped and the order can proceed to fill.

## Requested action

1. Apply the submitted-price LIMIT preflight before the missing-ask BUY early return.
2. Preserve existing MARKET BUY missing-ask deferral; do not require an executable quote to check a LIMIT's submitted notional.
3. Add a regression proving the invalid LIMIT BUY is rejected with `minimum_order_notional_not_met` while the ask is missing, with no mark/risk/position/cash/fill/fee/ledger mutation.
4. Add/retain the positive counterpart: an order-notional-valid LIMIT BUY may remain OPEN while ask is missing and fill once a valid ask arrives.
5. Re-run the exact final W1 PR head and current main in owner VMware before merge.

W2 posted a non-blocking PR #400 review comment (review id `6507767789`) and has not edited W1 source, tests or scripts.
