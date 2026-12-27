# Change — W1 VMware runner fail-closed repair (2026-12-28)
- #508 P0: independently record environment preflight, Ruff, mypy and full pytest.
- Continue later stages after any earlier non-zero status; aggregate all failures.
- Missing required tooling is FAIL, never SKIP.
- Optional quote-pilot Ruff/pytest each report PASS, FAIL or explicit SKIP.
- Run each detached branch's own fail-closed runner; require its ALL_STAGES=PASS summary.
- Add seven stubbed shell regression scenarios for status propagation.
- Local bash -n checks passed for both scripts.
- Local regression harness passed all seven scenarios.
- Full repository Ruff/mypy/pytest and owner VMware validation remain pending.
