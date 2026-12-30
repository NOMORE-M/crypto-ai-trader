# Project-wide Quality Repair — Single Worker Acceptance Rules

This procedure is authoritative for the project's repository-wide quality programme. The role/state/serial task queue lives on `ai/team` and `ai/member/worker-1`. There is exactly one implementation worker; it owns all former W1 and W2 code/test areas and fixes them sequentially.

## VMware is the acceptance environment

- Run Ruff, strict mypy, full pytest and shell-regression checks on the owner's connected VMware VM. The worker should use the available SSH connection directly. If direct invocation or permissions are unavailable, request one exact, bounded owner command with repo path, branch, SHA, commands, expected output and stop condition.
- GitHub Actions are an additional automation signal, not VMware acceptance and not a reason to wait before continuing useful work.
- Establish a fresh baseline on exact current `origin/main`. Record SHA, Python/tool versions, commands, complete stage outputs, failure names and counts.
- Required checks: `ruff check .`, strict `mypy`, full `pytest --cov=crypto_trader --cov-report=term-missing`, `bash scripts/test_run_tests_fail_closed.sh`, and the required full branch-local runner/`bash scripts/vm_test.sh --no-merge ...` stages.
- Preserve each command's independent exit code and full log. Never skip or suppress a required stage after an earlier stage fails.
- For each defect: reproduce, trace root cause, add/retain regression coverage, fix the smallest complete surface, run focused checks and then rerun the full applicable suite. Final main must be repository-wide GREEN.

## Single implementation owner

- The sole worker is `worker-1`, recorded on `ai/member/worker-1`. It owns all source, tests, scripts and task-scoped engineering docs from both historic W1 and W2 lanes. There are no cross-lane edit restrictions or W1-to-W2/W2-to-W1 implementation handoffs.
- The worker has one active task/branch/worktree. It may inspect the whole repository and fix issues in either former lane, but it must complete the current task before activating the next task.
- The serial order is maintained in `ai/team:QUEUE.md`: #521 ACTIVE; #519 next; #327 disposition after #523 is integrated; #335; #359. PR #510 remains PARKED and requires explicit owner release.
- Existing PRs and branches retain their original names/history. A `w2/*` branch is no longer a second worker; it is a legacy implementation ref owned by worker-1.
- Shared team policy/roster and root-level workflows remain coordinated with the research lead. The worker updates only its own member `STATE.json` and `HANDOFF.md`.
- The worker may read both legacy W1/W2 files on `vm-results`; those file names reflect old branch prefixes, not private reports of different current workers.

## Repair discipline

- Do not silence failures: no blanket Ruff ignores, broad `type: ignore`, disabled checks, skipped tests, widened xfails, weakened assertions, relaxed thresholds or test deletion merely to obtain green.
- Preserve frozen Q_t schema, event labels, episode identity, strict availability, interval censoring, warning/no-warning/unknown distinctions, fixed H/tau support and B=0.1 alert budget. Synthetic correctness evidence is not market-lift or profitability evidence.
- Keep one deduplicated diagnostic ledger in the active worker's task/PR discussion or the programme record; do not spawn issues per failure. Record diagnostic/test name, file:line, exact command, reproducer, owning component, first failing SHA, status, proving test and final disposition.
- Do not use staged `NO_REGRESSION` merges to unblock parallel lanes; there are no parallel implementation lanes now. For normal implementation PRs, all required stages must pass on the exact current head before merge.
- A merge exception, if any, must be explicitly authorised by the owner for a narrowly scoped validation-infrastructure-only change; never apply it to model, labels, calibration, execution or exchange behaviour.

## Final acceptance

A normal implementation PR is mergeable only when:
1. It targets main, is open, ready (not draft) and GitHub reports it mergeable.
2. The exact PR head SHA matches the VMware-tested SHA and current remote head.
3. Repository-wide Ruff, strict mypy, full pytest and required shell regressions all actually PASS on that SHA.
4. Changed-component focused tests pass and coverage is not improperly reduced.
5. No new/unexplained failures remain; the final main also passes all required checks.
6. The PR's per-change record is present; the diff respects permanent safety and frozen contracts.

The worker squashes its own PR pinned to the tested SHA, verifies the merge on main, then removes only its own completed branch/worktree. A changed head or base invalidates previous exact-head evidence.

## Hard boundaries remain

No owner data access, market-data/backfill, real-data replay, model training, calibration fitting, candidate selection/promotion, testnet or live trading while owner gates remain closed. Keep paper-only and training/live disabled. #94 remains NOT ACCEPTED and TOWNS remains locked.
