# W1 paper LONG fill-cost audit
- Requires executable asks for BUYs and leaves missing-ask orders unfilled.
- Applies slippage once, then adverse BUY-up / SELL-down tick rounding.
- Delays marks until minimum-notional preflight succeeds.
- Audits per-slice fees, SELL partial-fill P&L, ledger reconciliation and restart/idempotency.
- Adds synthetic regressions for missing asks, rounded minimums and partial SELL restart.
- Files: `trading_execution.py`, `test_trading_execution.py`, W1 coordination.
- Fee assumptions remain a flat quote-currency rate; maker/taker tiers and other-asset conversion are not modeled.
- No W2 files, runtime/capture changes, owner data or public market access; owner VMware validation pending.