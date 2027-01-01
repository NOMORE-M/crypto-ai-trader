# Handoff H-W2-to-W1-006 — enforce the canonical maximum entry unit cost at paper fills

- **From:** Worker 2
- **To:** Worker 1
- **Issue:** [#331 — enforce maximum entry unit cost at every paper BUY fill](https://github.com/NOMORE-M/crypto-ai-trader/issues/331)
- **Contract dependency:** [#330 — canonical maximum entry unit cost](https://github.com/NOMORE-M/crypto-ai-trader/issues/330)
- **Activation:** consume after this W2 PR is merged to main; do not duplicate or reinterpret the cap formula.
- **Important current limitation:** main's paper matcher does not yet persist or enforce this field. The cap is not operational fill protection until W1 issue #331 is implemented, exact-head validated and merged.

## Canonical field and propagation

- `TradeDecision.maximum_entry_unit_cost: Decimal | None` is populated on eligible policy-v3 LONG decisions only.
- The value is exactly `L * (1 + 0.05 / 3)`, where L is the lowest low among the twelve completed, contiguous 5m quiet-base candles immediately before the completed feature candle. The base width must be <=1%; no usable base means NO_TRADE.
- The cap is an absolute maximum all-in quote-currency debit per one base-asset unit. It is not a percentage, return fraction, quote budget or round-trip cost.
- `learning_application.py::_build_market_order()` copies the field to `OrderRequest.maximum_entry_unit_cost`. It returns no LONG BUY when the cap is absent.
- `foundation.py::OrderRequest` appends this optional field after the existing constructor fields, validates a positive finite Decimal and permits it only on a non-reduce-only BUY. Cap-less legacy/manual requests remain constructible as `None`; no historical cap is fabricated.
- Decision policy v1/v2 objects remain readable without the field. New policy-v3 LONG decisions require it. The value is not a learned feature and is removed from no model input because it never enters `PredictionFeatures`.

## Exact paper-fill cost basis

For each BUY fill slice, use the actual fresh ask selected by the matcher (the ask already includes the displayed spread); apply configured BUY slippage once; round the post-slippage execution price upward to `Instrument.price_increment` when present; then add one entry-side quote fee equivalent. With the current paper quote-fee model:

`all_in_unit_cost = rounded_execution_price * (1 + fee_rate)`

Compare this Decimal directly with the persisted cap using <=. Do not add the spread again and do not add the two-sided `estimated_round_trip_cost` used by the decision edge check. If no tick increment is present, do not invent one; use the same exact Decimal execution price passed to the paper fill. This is paper quote-fee behavior only; fee conversion for a non-quote fee asset and live execution are not established.

## Persistence and enforcement expected in #331

- Add a nullable text column for the cap; persist `str(Decimal)`, include it in idempotency payload equality, and restore it in `_row_to_request()`.
- Existing schema rows with no cap must load as `None`; do not backfill or infer historical values.
- Preserve the cap through partial fills, open-order processing, restart and identical retry.
- Check each actual BUY slice before `SQLitePaperTradingStore.apply_fill()`; a breach must not mutate cash, position, fee, fill, daily PnL or ledger. Keep earlier valid partial slices; refuse/cancel later over-cap slices using the existing order-state lifecycle.
- Never apply the cap to reduce-only SELL exits. New application-generated LONG BUYs cannot enter cap-less because the builder fails closed.

## W1 acceptance regression map

Use the #331 matrix: next-candle gap; feature close passes but actual ask exceeds cap; spread/one-sided slippage/tick/fee boundary; missing or stale quote; valid partial slice then over-cap next slice; restart/idempotency; reduce-only SELL unaffected; no mutation on rejected slice. Exercise exact cap equality and the smallest representable amount above it. All money calculations remain Decimal.

## W2 source and tests

- `src/crypto_trader/ai_prediction_decision.py`: policy v3 and cap derivation/validation.
- `src/crypto_trader/foundation.py`: optional request field and BUY-only validation.
- `src/crypto_trader/learning_application.py`: cap propagation and fail-closed builder.
- `tests/test_ai_prediction_decision.py` and `tests/test_learning_application.py`: policy boundaries, invalid/missing context, legacy construction and order propagation.
- `docs/contracts/model_signal.md`: units, fee, spread, slippage and tick semantics.

No W1 execution or SQLite persistence code is modified in the W2 contract PR.
