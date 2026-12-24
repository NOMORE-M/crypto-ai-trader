# C10: paper fill accounting extraction

- Branch: `w1/c10-paper-fill-ledger-extraction-20261224`.
- Characterization test added before the source extraction, covering two partial BUY slices and persisted order, fill, position, cash, daily P&L and ledger values.
- Split the existing fill transaction into accounting calculation, position/account persistence and order/ledger persistence helpers.
- Keep every operation on the same SQLite connection inside the existing transaction; preserve statement order and formulas.
- Reduce `SQLitePaperTradingStore.apply_fill()` from 288 lines to 47; extracted helpers are 131, 68 and 122 lines.
- No intended trading, fee, P&L, lifecycle, persistence or transaction semantics change.
- Worker 1 has not run local Ruff, mypy or pytest. Exact-head VMware validation is pending.
