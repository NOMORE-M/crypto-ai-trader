---
name: implement-fix
description: Reproduce and fix a code, test, typing, lint, shell or behavioural defect in the assigned crypto-ai-trader lane. Use for implementation and behaviour-preserving refactors.
---

# Implement one root cause at a time

1. Confirm active task, lane, exact branch and current main base.
2. Reproduce the defect with the smallest command or focused test. Capture the real diagnostic.
3. Trace the production call path and identify the root cause before editing.
4. Add or retain a regression test. For refactors, add characterisation coverage first.
5. Make the smallest complete fix in your lane. Do not patch another worker's files or shared config without coordination.
6. Run focused tests and changed-path Ruff/mypy, then the applicable integration/full validation gate.
7. Inspect `git diff --check`, status and full diff. Update only your member state/handoff at meaningful milestones.
8. Do not suppress diagnostics, weaken assertions, relax thresholds or claim an unrun test passed.

Money-path prices, quantities, fees and PnL use Decimal. Preserve frozen model/data contracts and all paper-only safeguards.
