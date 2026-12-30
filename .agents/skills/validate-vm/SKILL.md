---
name: validate-vm
description: Run or prepare authoritative VMware validation for a crypto-ai-trader branch. Use for exact-main baseline comparisons, acceptance and publishing validation evidence.
---

# VMware validation

1. Read `docs/coordination/VM_VALIDATION.md` and, during project-wide repair, `docs/coordination/QUALITY_REPAIR.md`.
2. Refresh exact `main`, candidate branch and PR head SHAs. Evidence applies only to the tested SHA.
3. Run `ruff check .`, strict `mypy`, full `pytest --cov=crypto_trader --cov-report=term-missing`, fail-closed shell regressions and required runner stages.
4. Preserve full output and each stage's independent exit code. Use the documented `--no-merge` exact-ref runner.
5. Compare candidate diagnostics and pytest failure names with a fresh exact-main baseline.
6. Publish only your own report to `vm-results`. Never read/write another worker's report.
7. Report `FOCUSED_PASS`, `NO_REGRESSION`, `GREEN`, `FAIL`, `NOT_RUN` or `UNAVAILABLE` truthfully. Publisher success is not test success. A baseline-red candidate is not GREEN.
