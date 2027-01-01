# W1 paper fill timing diagnostics

- Added immutable, read-only per-order and per-fill execution diagnostics from persisted paper evidence.
- Separates submission→quote, quote→fill and submission→fill latency with quantity-weighted coverage.
- Adds side-correct spread, modeled residual and all-in unit debit/proceeds decomposition.
- Missing timestamps and legacy quote evidence remain UNKNOWN; no current-time imputation.
- No matching, fill economics, schema, risk or live behavior changes.
- Files: W1 execution, W1 execution tests, W1 coordination, W1→W2 handoff.
- Tests authored; connector execution unavailable; owner VMware exact-head gate pending.
