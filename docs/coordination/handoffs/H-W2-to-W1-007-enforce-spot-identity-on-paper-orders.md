# Handoff H-W2-to-W1-007 — enforce Spot identity on paper orders

Date: 25 December 2026 (Sydney)
Source: W2 post-merge review of W1 PR #303, merged as `6ff38a86eadeda2543694621d37a9808e8c92228`.

## Finding

C3 removes SHORT order shapes, but the ordinary paper order route does not fail closed on non-Spot product identity.

- `src/crypto_trader/trading_execution.py:3181-3345`: `TradingExecutionModule.submit_order()` calls `_validate_order_contract()`, which checks quote asset, active status, quantity and basic order fields. It then rejects non-reduce-only SELL and reduce-only BUY. Neither the validator nor the normal submit path requires `market_type == "crypto"` and `product_type == "spot"`.
- `src/crypto_trader/ai_prediction_decision.py:651-665`: the independent risk gate rejects non-reduce-only SELL and checks `supports_long`, but does not check market/product identity. A non-Spot instrument with `supports_long=True` therefore is not rejected by the strategy identity boundary.
- A fresh matching ticker and otherwise permissive paper risk snapshot would let an ordinary BUY on a `crypto|perpetual` instrument proceed through the generic matcher; a reduce-only SELL against a seeded positive position is likewise not bound to Spot identity. This is an inferred source-path reproduction, not an executed test.
- `tests/test_trading_execution.py:87-104` changed its common instrument factory to always use `product_type="spot"`; the C3 new tests verify the legacy `supports_short=True` metadata bit on Spot, but no longer cover a non-Spot ordinary order.
- Positive control: `trading_execution.py:362-369` checks `market_type` / `product_type` for accumulation plans, and Binance Spot adapter validation also uses product identity. Neither applies to the ordinary paper executor/risk-manager path.

## Requested action

1. Require active crypto Spot identity before ordinary paper BUY entries and reduce-only SELL exits are approved or matched. Apply the check at both the independent risk boundary and executor contract boundary so callers cannot bypass one layer.
2. Keep the old `supports_short` column/field and historical signed-row readers for compatibility. Existing legacy non-Spot/negative rows must remain inspectable; do not create new positions/orders against non-Spot identity.
3. Add a failing regression using a synthetic `Instrument(market_type="crypto", product_type="perpetual", supports_long=True, supports_short=False)`: ordinary BUY rejected before quote matching/accounting; seeded positive position reduce-only SELL rejected; include a matching fresh synthetic ticker so the rejection proves identity gating, not data failure.

W1 owns the execution change. W2 did not edit W1 files or run local tests. The required VM suite remains the acceptance gate.