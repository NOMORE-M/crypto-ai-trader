# W2 Q_t labeler API restoration — 28 Dec 2026
- Why: full pytest collection lost the public label-builder API after PR #471.
- Restore `build_qt_outcome_labels` with evaluator-supplied episode identity.
- Restore `default_qt_tau_variants` as a tau mapping; delegate each horizon.
- Add Decimal `_ONE` for target/stop barrier arithmetic.
- Preserve target-touch intervals, tau-overlap censoring and stop-first handling.
- Files: `q_t_labels.py`, `test_q_t_labels.py`, this change record.
- Tests: existing `test_q_t_labels.py` imports and exercises both public functions.
- VM: targeted Ruff/mypy pass; 35 Q_t tests pass; full suite pending runner integration.
- Scope: synthetic research only; no production inference/training/execution.
