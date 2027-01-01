# H-W2-to-W1-008 — defer no-bid market SELL while preserving min-notional enforcement

**Source:** `src/crypto_trader/trading_execution.py:3311-3331`; regression gap at `tests/test_trading_execution.py:208-255`.

**Cause:** `submit_order()` runs the minimum-notional preflight before the no-bid SELL resting branch. For a MARKET reduce-only SELL with `instrument.min_notional` configured and `ticker.bid_price is None`, `_execution_price()` returns `None`; the preflight rejects with `minimum_order_notional_not_met` before the documented OPEN/resting branch.

**Impact:** the no-bid defer behaviour covered by the new regression only works when the instrument has no minimum notional configured. A real Spot instrument with an exchange minimum can reject a market SELL instead of leaving it pending.

**Reproduction:** construct `make_instrument(min_notional=Decimal("100"))`, open a positive position, set a fresh ticker with `last_price=95`, `bid_price=None`, and `ask_price=96`, then submit a MARKET reduce-only SELL. This conclusion is inferred from the current source ordering; W2 did not execute the reproduction.

**Required behaviour / regression:** no bid must leave the SELL pending without marks, fills, fees or ledger mutation. When a positive executable bid later returns, enforce `min_notional` against the actual post-slippage execution notional before filling. Add tests for both below-minimum and qualifying bids. Do not move or bypass the early preflight without adding the later fill-time check: `process_open_orders()` reaches `_match_order()`, which currently has no independent min-notional guard.

W1 owns the matcher and its tests. Related formal review: `docs/coordination/reviews/w1-361-fail-closed-sell-bid-20261225.md`.
