# W2 review — W1 PR #336 paper fill accounting extraction

**Scope:** bounded post-merge review requested in the research-lead assignment. Reviewed the original PR patch, its characterization test, and current main `99f2758300325f13455979d3a2521593cd53901b`.

## Findings

- **Transaction boundary preserved.** `SQLitePaperTradingStore._transaction()` at `src/crypto_trader/trading_execution.py:956-971` still holds the store lock, issues `BEGIN IMMEDIATE`, yields one connection, commits after the body, and rolls back on `BaseException`, including commit failure. `apply_fill()` at `:2318-2363` calls the calculation and both persistence helpers with that same connection, inside the same transaction.
- **Statement order and formulas preserved.** `_calculate_fill_accounting()` at `:1997-2126` performs the original reads, validations and Decimal calculations. `_persist_fill_position_and_account()` at `:2128-2194` upserts the position, updates account cash and adjusts the protective plan. `_persist_fill_order_and_ledger()` at `:2196-2316` updates daily P&L, inserts the fill, appends quote/base ledger rows, then updates cumulative filled quantity, average price, fees and order status. The PR patch preserves the same ordering, formulas, connection and transaction; no split transaction or out-of-order ledger write was introduced.
- **Partial-fill characterization is adequate for this extraction.** `tests/test_trading_execution.py::test_apply_fill_preserves_partial_fill_accounting_and_ledger_records` at `:484-585` applies two 0.5 BUY slices at prices 100 and 110 with fees 0.05 and 0.055. It pins PARTIALLY_FILLED status, total filled quantity 1, weighted average 105, total fee 0.105, position quantity/average/mark, cash 9894.895, daily P&L -0.105, both fill rows and ordered quote/base ledger rows.
- This is an accounting refactor characterization, not a restart or concurrent-writer test. It does not validate W1 #331 cap rejection/persistence; those remain separately owned acceptance cases.

Owner VMware provenance is recorded in [PR #336 comment #8015261040](https://github.com/NOMORE-M/crypto-ai-trader/pull/336#issuecomment-8015261040): exact base `e3b9d9dd7d21b3a68b5ca8c043a36aa0726df23c`, branch head `3cb5786d2729b7ab95d2f66e51c5d649e9b98f78`, `ALL_BRANCHES=PASS`. The pasted output did not include suite totals. This review is non-blocking and must not delay W1 issue #331.

VERDICT: APPROVED
