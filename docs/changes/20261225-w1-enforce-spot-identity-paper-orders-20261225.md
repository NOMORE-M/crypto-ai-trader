# W1 crypto Spot identity on paper orders
- Reject non-`crypto|spot` instruments in the paper executor contract before quote access.
- Cover normal BUY and reduce-only SELL using a seeded positive `crypto|perpetual` position.
- Assert rejection, no quote fetch, no fills and no financial-ledger mutation.
- W2 handoff: add the matching independent risk-gate check and its W2-owned tests.
- Files: `trading_execution.py`, `test_trading_execution.py`, W1 coordination and handoff.
- Tests: not run locally; exact-head owner VMware validation pending.
- Safety: paper-only; no owner data, training, replay, OOS evaluation, promotion or live actions.
