# Handoff H-W1-to-W2-011 — enforce crypto Spot identity in the independent risk gate

Date: 25 December 2026 (Sydney)
Source: W1 follow-up to H-W2-to-W1-007; W1 executor guard is in `trading_execution.py:3348-3355` on branch `w1/enforce-spot-identity-paper-orders-20261225`.

## Finding

- `src/crypto_trader/ai_prediction_decision.py:634-680`, `IndependentRiskManager.evaluate()`, has no `market_type == "crypto"` / `product_type == "spot"` requirement.
- Its active-instrument and `supports_long` checks are inside `if not order.reduce_only`; reduce-only SELLs bypass even the active check.
- A `crypto|perpetual` instrument with `supports_long=True` can therefore pass the risk gate for an ordinary BUY, and a reduce-only SELL can be approved when the supplied portfolio snapshot has positive position quantity and exposure. This is a source-path inference; W1 did not execute it.
- W1 has added the executor-contract gate in `src/crypto_trader/trading_execution.py:3348-3355`. It rejects non-Spot instruments with `instrument_not_crypto_spot` before quote matching. The matching W1 regression is in `tests/test_trading_execution.py`.

## Requested W2 action

1. In `IndependentRiskManager.evaluate()`, require an active `market_type == "crypto"`, `product_type == "spot"` instrument before retrieving the portfolio snapshot, for both normal BUY entries and reduce-only SELL exits. Return `instrument_not_crypto_spot` for market/product mismatch and retain `instrument_inactive` for inactive instruments.
2. Add W2-owned regressions in `tests/test_ai_prediction_decision.py` for a `crypto|perpetual` instrument with `supports_long=True`: (a) ordinary BUY is rejected; (b) reduce-only SELL is rejected even when a synthetic snapshot supplies positive position quantity and positive instrument exposure. Supply a fresh matching quote and prove the identity check happens before snapshot/quote access.
3. Keep `supports_short` and legacy signed-position readers unchanged. Do not migrate or delete persisted non-Spot / negative rows; they remain inspectable. Do not change W1 executor code or its regression.

W1 is continuing its own lane independently. No W2 source or test files were edited in the W1 branch.
