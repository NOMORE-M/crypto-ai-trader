# No-bid market SELL minimum-notional deferral
- Defer minimum-notional preflight only for reduce-only MARKET SELL when no executable bid exists.
- Keep that order resting; do not mark position/account state from last trade.
- Recheck the original order's notional at the current actual post-slippage execution price when a bid returns, before mark update; preserve qualifying partial fills across later polls.
- Keep a final matcher guard against the original order notional before fee, fill, position and ledger mutations; do not cancel later partial slices solely because each individual slice is below the venue minimum.
- Regression: below-minimum later bid rejects without financial mutation.
- Regression: qualifying later bid fills at the slipped price; existing persisted protective-exit partial-fill/resume coverage is retained.
- Files: trading_execution.py, test_trading_execution.py, W1 coordination.
- Tests not run locally; exact-head VMware validation pending.
- Paper simulator only; no credentials, authenticated exchange or live path.
