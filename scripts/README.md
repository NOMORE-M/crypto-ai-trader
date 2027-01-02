# Script and command catalogue

This is the only catalogue for executable repository scripts. Executable code
has one owner and one canonical path. Python tests live under `tests/`;
shell regression harnesses live under `tests/shell/`. No tests or operating
documentation belong inside `scripts/`.

## Runtime

- Local paper application: `python scripts/runtime/run_application.py`. This starts the local application and is not part of the validation runner. Do not invoke it during repository-only validation or while the owner has not explicitly requested an application start.

## Validation — one runner

- Full local quality suite: `bash scripts/validation/run_tests.sh`.
- Exact-ref VMware validation: `VM_MAIN_RUNNER_OVERRIDE=scripts/validation/run_tests.sh bash scripts/validation/vm_test.sh --no-merge main <exact-task-branch>`.
- VM-results append-only publisher: `bash scripts/validation/publish_vm_results.sh --help`.
- Exact Git ref helpers: `scripts/validation/vm_test_git_helpers.sh` (sourced only by
  `vm_test.sh`, not invoked directly).

`run_tests.sh` independently records environment preflight, repository Ruff,
strict mypy, full pytest, shell syntax and each shell regression harness. The
scorecard, quote-pilot and all other Python tests are discovered once by
pytest under `tests/`; they are not separate runner stages. The VM orchestrator calls this same canonical runner for the pre-migration
base and the task branch in exact detached worktrees; the base override is
only a temporary source-path bridge until the runner lands on main.

New validation records append only to `vm-results:VM Results W1.txt`.
`VM Results W2.txt` is read-only historical evidence and is never rewritten.

## Maintenance

- SQLite maintenance CLI: `python scripts/maintenance/sqlite_maintenance.py --help`.
  Library functionality lives in `src/crypto_trader/sqlite_maintenance.py`.
  Any `--apply` archive-import path retains its stopped-application and verified
  four-store backup safeguards.
- Git branch maintenance: `bash scripts/maintenance/cleanup_branches.sh`.
  This defaults to dry-run. `--apply` is explicit, requires the checkout to
  be on main and exactly synchronized with origin/main, checks GitHub for open
  PRs, and deletes only merged, unprotected refs using exact-SHA leases.
  Identity/control refs, the active `worker/*` namespace and explicitly
  preserved historical branches are protected.

Branch cleanup is never run automatically by the VMware validation command.

## Evidence

- TOWNS reference-case runner: `scripts/evidence/evidence_run.sh` and
  `scripts/evidence/evidence_run.py`. Its real-data path is unconditionally
  hard-locked under issue #376; do not invoke it, set bypass flags, create
  manifests or attempt a run.
- Evidence-runner contract: `docs/runbooks/EVIDENCE_RUNNER.md`.

## Research utilities

- Research-only library modules: `crypto_trader.research.buy_pressure_response_diagnostic`
  and `crypto_trader.research.qt_actionability_scorecard` are imported by the
  scorecard test suite; they are not standalone CLIs.
- Read-only quote coverage report:
  `python scripts/research/quote_pilot_report.py --help`.
- Synthetic persistence comparison:
  `python scripts/research/seq_alert_persistence_synthetic.py --help`.
- Synthetic false-alert-bound stress:
  `python scripts/research/false_alert_bound_stress.py --help`; the reusable
  research/statistics module is `src/crypto_trader/research/false_alert_bound_stress.py`;
  the old root import remains as a compatibility re-export.

These tools are not production inference modules and do not independently
authorise owner data, market capture, training, calibration, evaluation,
promotion or trading.

## Placement rules

1. Reusable application/domain logic belongs in `src/crypto_trader/`.
2. User-invoked operational or research commands belong in the matching
   `scripts/<purpose>/` directory.
3. Python tests belong in `tests/` (script-facing cases under
   `tests/scripts/`); shell harnesses belong in `tests/shell/`.
4. Workflow YAML under `.github/workflows/` is orchestration only.
5. Runbooks and contracts belong under `docs/`, never under `scripts/`.
6. Do not add another test runner, worker-scoped runner, owner-branch-pinned
   validation wrapper or duplicate CLI implementation.
