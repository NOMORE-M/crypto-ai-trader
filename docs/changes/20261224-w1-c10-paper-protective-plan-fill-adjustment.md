# C10: paper protective-plan fill adjustment extraction

- Branch: w1/c10-paper-protective-plan-fill-adjustment-20261224.
- Extracts the attached exit-plan quantity adjustment from apply_fill().
- Keeps the SQLite connection inside the fill transaction.
- Preserves protective-tranche decrement and remaining-position bound behavior.
- Characterization test pins a partial protective fill and ledger consistency.
- Exact-head VMware validation is pending; Worker 1 has not run local tests.
