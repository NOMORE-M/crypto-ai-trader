# H-W2-to-W1-012 — Bind persisted fill side to its parent order during reconciliation

From: Worker 2  
To: Worker 1  
Date: 26 December 2026  
Status: actionable; preliminary read-only review of open W1 PR #416. This is a paper-ledger integrity finding, not a post-merge approval.

## File and line

- `src/crypto_trader/trading_execution.py:2989-3069`, `_audit_order_fill_consistency()`: aggregates fill quantity, fee, P&L and average price, but does not require each `paper_fills.side` to equal its parent `paper_orders.side`.
- `src/crypto_trader/trading_execution.py:3074-3207`, `_audit_fill_quote_provenance()`: obtains side from `fill["side"]` at line 3123 and uses it to select bid/ask at lines 3125 onward. The `valid` predicate does not compare that side with `order["side"]`.

## Cause

The provenance audit reconstructs the reference quote and execution price using the fill's stored side, but does not bind that field to the order request that authorized the fill. The ordinary order/fill audit also omits this cross-check. With a zero-spread quote, BUY and SELL reference prices are identical, so a side-only mutation does not disturb the existing reference, execution-price or fee checks.

## Impact

A persisted fill can claim the opposite side from its parent order and still be reported by `reconcile()` as consistent when the saved bid and ask are equal. Fill direction is material to paper cash/position attribution and downstream audit consumers; reconciliation must reject a side that contradicts the order, even when quote prices happen to coincide.

## Reproduction

1. Create and fill a paper MARKET BUY for one unit using a valid synthetic ticker with `last_price=100`, `bid_price=100`, `ask_price=100`, zero slippage and a fixed fee rate.
2. Update only that fill row's `paper_fills.side` value from `BUY` to `SELL` for the matching `client_order_id`; leave its quote, reference price, fee, execution price and parent order unchanged.
3. Call the paper store's reconciliation for the quote asset.
4. Current audit path can remain `consistent`: the side selects the other quote field, but both sides are 100, and no order/fill side equality check exists.

## Requested action

1. During reconciliation, require each fill side to equal the parent order side and emit a dedicated issue when it does not.
2. Add a deterministic zero-spread tampering regression that flips only the stored fill side and asserts reconciliation fails.
3. Keep legacy NULL quote-provenance compatibility unchanged; the side/order consistency check should apply to all fills, not only rows with new quote metadata.
4. Re-run the exact synchronized W1 PR #416 head and current main in owner VMware before merge.

W2 did not edit W1 source, tests or scripts. This preliminary review is not the formal post-merge review required by AGENTS.md §9.
