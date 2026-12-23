# C2 — remove off-mission directional research

Why: keep research aligned with the LONG upward-surge mission.
What: removed bespoke first-passage/barrier labels, splitter, trainer/evaluator, scheduled hooks and 21 barrier-only tests.
Preserved: production surge labels, early-surge research and legacy forecast/artifact compatibility.
Files: learning application, dashboard/env settings, related tests and feature/backtest documentation.
Baseline: pre-deletion VMware run passed (656 passed, 1 skipped; 82% coverage) on the characterization head recorded in PR #302.
Post-deletion: first VMware attempt stopped at Ruff F401 for an unused import; the single import was removed.
VM result: post-fix exact-head Ruff, strict mypy and pytest validation pending.
