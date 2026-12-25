# Persisted paper-order resume identity guard

- What: revalidate every persisted open order with the executor order-contract guard before resume processing.
- Why: prevent invalid/inactive orders from fetching quotes, mutating marks or bypassing the independent gate on no-bid SELLs.
- Files: `trading_execution.py`, `test_trading_execution.py`, W1 coordination.
- Coverage: perpetual/inactive Spot BUY and reduce-only SELL; missing-bid SELL; no ticker or financial-state mutation.
- Tests: authored, not run in the connector workspace.
- Validation: exact-head owner VMware `--no-merge` pending.
- Safety: paper simulator only; issue #94 remains OPEN / NOT ACCEPTED.
