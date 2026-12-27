# W2 Q_t labeler API restoration — 28 December 2026
- Why: full pytest could not collect tests after PR #471 moved the labeler body into the tau-variant function.
- Restore the public `build_qt_outcome_labels` entry point and its evaluator-supplied episode identity contract.
- Restore `default_qt_tau_variants` as a mapping builder; delegate each horizon to the interval-aware helper.
- Add the missing Decimal `_ONE` constant used by target/stop barrier arithmetic.
- Preserve target-touch interval bounds, tau-overlap censoring and stop-first same-candle handling.
- Files: `src/crypto_trader/q_t_labels.py` and this change record.
- Tests: existing `tests/test_q_t_labels.py` imports/exercises both public functions; no test edits.
- VM: targeted Ruff, mypy and Q_t label tests pending; no local execution claimed.
- Scope: isolated synthetic research helper only; no production inference, training or execution changes.
