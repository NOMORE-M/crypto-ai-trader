# No-bid market SELL minimum-notional deferral
- Defer minimum-notional preflight only for reduce-only MARKET SELL when no executable bid exists.
- Keep that order resting; do not mark position/account state from last trade.
- Recheck the original order's notional at the current actual post-slippage execution price when a bid returns, before mark update; preserve qualifying partial fills across later polls.
- Keep a final matcher guard against the original order notional before fee, fill, position and ledger mutations; do not cancel later partial slices solely because each individual slice is below the venue minimum.
- Regression: below-minimum later bid rejects without financial mutation.
- Regression: qualifying later bid fills at the slipped price; existing persisted protective-exit partial-fill/resume coverage is retained.
- Files: trading_execution.py, test_trading_execution.py, W1 coordination.
- No local tests/Ruff/mypy were run in the connector workspace. Owner VMware passed main `b222aec79e38bf722ae9e1736f35c350d38ee5c6` and exact corrected head `a001cfe07a8ebad74dfc247f85f933f887274f30`; output reported `ALL_BRANCHES=PASS` (no suite totals or Ruff/mypy stage results supplied). Squash-merged pinned to that head as `89bd0372fb0d5fb0100c9c1111f16e36d624432e`; GitHub confirmed the PR merged and the source branch deleted.
- Paper simulator only; no credentials, authenticated exchange or live path.
