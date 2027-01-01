# W1 early-surge design review handoff

- What: record a non-blocking W1 timestamp-contract clarification for W2 PR #353.
- Why: ensure event recall/lead time use forecast availability rather than the earlier feature cutoff, and prevent an order from being back-dated when forecast generation occurs after the next-candle open.
- Files: W1→W2 handoffs #008 (order submission) and #009 (forecast availability), W1 coordination status, this change note.
- Tests: not run; source/document review only.
- VM result: pending owner no-merge validation for this docs-only branch.
