# Change — Q_t evaluator closeout (2027-01-01)
- Why: reconcile #514 evaluator regressions against the merged current main.
- Fixes: onset reporting/support, partition fixtures, duplicate IDs, validation casing and surge timing fixtures.
- Labels: retain nested-horizon/τ and STOP_FIRST synthetic property coverage.
- Contracts: preserve physical episode identity, strict availability, interval censoring and UNKNOWN/NO_WARNING.
- Files: Q_t evaluator source/tests plus this single change record; no runtime or signal expansion.
- Focused: 212 tests passed; changed-path Ruff and five-root scoped mypy passed at parent c9e72e8.
- Prior VMware: main and #519 at c9e72e8 passed all stages; this docs-only commit requires a fresh exact-head run.
- Safety: synthetic/paper only; no market data, owner data, training, recalibration, promotion or live activity.
