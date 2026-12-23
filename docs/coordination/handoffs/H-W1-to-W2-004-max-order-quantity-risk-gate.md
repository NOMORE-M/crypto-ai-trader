# Handoff H-W1-to-W2-004 — enforce the hard order quantity in the independent risk gate

Date: 23 December 2026 (Sydney)
Source: W1-4 branch `w1/live-journal-max-quantity-20261223`

## Finding

The W1 paper executor and Binance Spot adapter enforce a shared code ceiling of `HARD_MAXIMUM_ORDER_QUANTITY = Decimal("1000000")` base units per order, with optional caller-supplied stricter limits. The W2-owned independent risk boundary still has no equivalent quantity limit:

- `src/crypto_trader/ai_prediction_decision.py:447-475` — `RiskLimits` validates notional, portfolio exposure and position count, but has no maximum base quantity field.
- `src/crypto_trader/ai_prediction_decision.py:562+` — `IndependentRiskManager.evaluate()` computes order notional; reduce-only orders return APPROVED early after signed-position checks. There is no shared quantity-ceiling check before that early return.

## Requested Worker 2 action

Add `maximum_order_quantity: Decimal` to `RiskLimits`, defaulting to the same `HARD_MAXIMUM_ORDER_QUANTITY` from `crypto_trader.exchanges.base`. Validate it as finite, positive and no greater than the hard ceiling. In `IndependentRiskManager.evaluate()`, reject `order.quantity > limits.maximum_order_quantity` with `maximum_order_quantity_exceeded` **before** the reduce-only branch and before any APPROVED early return.

Add independent-risk tests covering an oversized normal BUY and an oversized reduce-only SELL (and ensure ordinary in-limit long BUY and reduce-only SELL remain approved). Keep Decimal arithmetic. Do not make the cap configurable above the code ceiling.

## W1 implementation boundary

W1 does not edit `ai_prediction_decision.py` or W2 tests. This handoff is the cross-lane dependency only; it does not block W1's own paper-executor and adapter protections. W1 paper config may set a lower limit, while its maximum remains fixed at the shared ceiling. The Binance adapter independently rejects an oversized request before journaling or exchange I/O.