# Persisted paper-order resume identity guard

- What: revalidate every persisted open order with the executor order-contract guard before resume processing.
- Why: prevent invalid/inactive orders from fetching quotes, mutating marks or bypassing the independent gate on no-bid SELLs.
- Files: `trading_execution.py`, `test_trading_execution.py`, W1 coordination.
- Coverage: perpetual/inactive Spot BUY and reduce-only SELL; missing-bid SELL; no ticker or financial-state mutation.
- Tests: authored, not run in the connector workspace.
- Validation: 25 Dec 2026 owner `bash scripts/vm_test.sh --no-merge main w1/revalidate-persisted-paper-orders-identity-20261225 w2/hard-lock-towns-runner-tests-20261225`; exact main `5d57bbd07b8196112309cc7f0a617bf51c1abd5b` and W1 head `791aa0f3ee87aec0569b8abbcbb08bbd13aeaa42` PASS. Compact output omitted suite totals, Ruff, mypy and coverage; no such results are claimed. PR #383 squash-merged as `e0ceb6bb77723e09b2f17ce8329bda3180db39d4`.
- Safety: paper simulator only; issue #94 remains OPEN / NOT ACCEPTED.
