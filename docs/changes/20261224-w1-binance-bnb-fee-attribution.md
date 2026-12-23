# W1-8 — Binance BNB discounts and fee attribution

- Preserve standard, tax and special fee components plus Binance discount metadata.
- Keep gross fee estimates as default; expose explicit standard-only BNB multiplier estimates.
- Add per-order commission aggregation by unique trade ID and commission asset.
- Keep different asset amounts separate; clear the legacy single-asset summary for mixed-asset fills.
- Update exchange contract and record official Binance commission semantics.
- Tests: Binance Spot adapter mock-HTTP regression coverage.
- VMware exact-head validation: pending.
