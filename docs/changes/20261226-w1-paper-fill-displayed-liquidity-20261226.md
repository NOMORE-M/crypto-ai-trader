# W1 paper fill displayed-liquidity audit
- **What:** Characterize paper matching against point-in-time top-of-book size.
- **Why:** Price-only `MarketTicker` has no bid/ask quantity or snapshot identity.
- **Finding:** Per-invocation fill caps are not a displayed-liquidity budget.
- **Reproduction:** Synthetic test reuses one cached quote across partial-fill refreshes.
- **Handoff:** H-W1-to-W2-016 proposes the shared immutable quote-liquidity contract.
- **Files:** W1 test, coordination/handoff, this change fragment.
- **Tests:** Added only; not run in the connector environment.
- **VM:** Exact current-main/final-head owner VMware `--no-merge` validation pending.
