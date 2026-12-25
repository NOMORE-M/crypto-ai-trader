# W1 marketable LIMIT BUY minimum-notional preflight
- Recheck minimum notional at the rounded executable price for marketable LIMIT orders.
- Preserve limit-price minimum checks for resting, non-marketable LIMIT orders.
- Prevent mark/risk updates when the executable order value is below the venue minimum.
- Regression: `test_marketable_limit_buy_preflights_rounded_executable_minimum`.
- Files: `trading_execution.py`, `test_trading_execution.py`, W1 coordination.
- Test-first VMware reproduced the mark mutation: 749 passed, 1 failed, 1 skipped.
- Source fix prefers executable price where available; exact-head VMware rerun pending.
- Synthetic paper only; no W2 files, account data, credentials or live execution.
