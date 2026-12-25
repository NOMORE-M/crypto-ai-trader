# W1 handoff: quote snapshot liquidity reuse

- What: document the confirmed duplicate-snapshot liquidity issue in merged synthetic replay PR #343.
- Why: one `received_at` observation can be counted twice when simulated fill times differ.
- Files: W1→W2 handoff, W1 coordination status, this change note.
- Tests: not run; documentation and source-review only.
- VM result: pending owner no-merge validation for this docs-only branch.
