# W1 marketable LIMIT BUY minimum-notional preflight
- Recheck minimum notional at the rounded executable price for marketable LIMIT orders.
- Preserve limit-price minimum checks for resting, non-marketable LIMIT orders.
- Prevent mark/risk updates when the executable order value is below the venue minimum.
- Regression: `test_marketable_limit_buy_preflights_rounded_executable_minimum`.
- Files: `trading_execution.py`, `test_trading_execution.py`, W1 coordination.
- Test-first VMware reproduced the mark mutation: 749 passed, 1 failed, 1 skipped.
- Owner VMware no-merge PASS at main 82763c5ef3e1073d84dbf31d033f1007c89ded10 and branch 91867291046540a408fa95ad94c058b50ffe2835; ALL_BRANCHES=PASS. The documentation-only status refresh requires one final exact-head rerun before merge.
- Synthetic paper only; no W2 files, account data, credentials or live execution.
