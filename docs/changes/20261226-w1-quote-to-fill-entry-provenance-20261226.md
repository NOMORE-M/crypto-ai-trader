# W1 quote-to-fill entry provenance
- **Finding:** Per-fill paper quote/price/fee evidence is supported; signal/order and native trade joins remain incomplete.
- **Fix:** Fail closed on Binance MARKET BUY preflight without an executable ask; LIMIT uses submitted price.
- **Tests:** Add Decimal three-slice BUY VWAP/fee characterization and missing-ask adapter regression.
- **Handoff:** H-W1-to-W2-017 aligns W2 forecast availability and quote/fill identity semantics.
- **Files:** Binance adapter, W1 tests, coordination/handoff and this fragment.
- **Validation:** Owner exact-head VMware --no-merge pending; no local test/lint pass claimed.
