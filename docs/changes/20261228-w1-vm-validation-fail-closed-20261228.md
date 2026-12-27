# Change — W1 VMware runner fail-closed repair (2026-12-28)
- #508 P0: independently record environment preflight, Ruff, mypy and full pytest.
- Run all required stages, preserve failures, aggregate non-zero; missing tools FAIL.
- Optional quote-pilot/scorecard suites report PASS, FAIL or explicit SKIP.
- Run each branch's own runner; candidate override tests pinned main and W1.
- Add seven fail-closed shell scenarios plus detached branch-runner wrapper guards.
- Research-lead exception is limited to this validation-only PR: INFRA_ACCEPTED_WITH_KNOWN_BASELINE.
- Main baseline is pinned: Ruff 51; mypy 54/7 files; pytest Q_t API collection failure.
- Prior exact-head W1 harness passed; the amended current PR head needs a fresh owner VM rerun. Pin its exact SHA from PR metadata at invocation.
- No repository-green claim; full stages stay FAIL/non-zero and no PASS branch is emitted.
