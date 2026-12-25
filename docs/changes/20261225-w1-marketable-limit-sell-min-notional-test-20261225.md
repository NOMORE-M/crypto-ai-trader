# W1 marketable LIMIT SELL minimum-notional regression
- Add the mirrored reduce-only LIMIT SELL case for issue #394.
- Protect the side-specific executable-bid preflight from regression.
- Limit price 100 is below the 100.075 minimum; post-slippage bid rounds down to 100.10.
- Test: `test_marketable_limit_sell_preflights_rounded_executable_minimum`.
- Assert fill price, complete exit and reconciliation.
- Files: `tests/test_trading_execution.py`, W1 coordination and this change note.
- Validation: owner VMware exact-head no-merge run pending; no local tests run.
- Synthetic paper only; no W2 paths, accounts, credentials or live execution.