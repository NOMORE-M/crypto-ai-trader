# W1 paper LONG fill-cost audit

- Fixes paper BUY fills to require executable asks; missing asks remain unfilled without marking from last trade.
- Applies adverse slippage once, then BUY-up / SELL-down tick rounding to capped and uncapped orders.
- Defers mark updates until a valid order passes minimum-notional preflight.
- Audits per-slice quote fees, partial SELL cash/P&L/ledger reconciliation and restart/idempotent resume.
- Adds deterministic regressions for missing asks, below-minimum rounded SELLs and partial SELL restart.
- Files: `trading_execution.py`, `test_trading_execution.py`, W1 coordination.
- Fee model remains a flat configured quote-currency rate; maker/taker and non-quote fee conversion are not modeled.
- No W2 files, runtime/capture changes, owner data or public market access.
- Owner VMware exact-head validation pending; no local tests were run.
