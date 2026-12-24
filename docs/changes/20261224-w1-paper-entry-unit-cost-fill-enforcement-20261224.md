# W1 paper entry unit-cost enforcement
- Consume W2's merged `OrderRequest.maximum_entry_unit_cost` contract without changing its derivation or domain semantics.
- Persist the nullable cap as Decimal text and include it in order idempotency and restart restoration.
- Gate each capped BUY fill on the fresh ask, one slippage application, upward tick rounding and one quote fee.
- Reject over-cap or unavailable-ask fills before mark or paper-ledger mutation; preserve valid earlier partial fills.
- Keep cap-less legacy/manual BUY behavior and reduce-only SELL exits unchanged.
- Files: `trading_execution.py` and `test_trading_execution.py`.
- Regressions: boundaries, missing/stale/future/mismatched ask, legacy fallback, partial/restart/idempotency and SELL exemption.
- Owner VMware exact-head validation pending; no local tests, Ruff or mypy are claimed.
