# Project-wide Quality Repair — Current Acceptance Contract

This document supports `AGENTS.md` §13. It is a validation and acceptance reference, not a member task queue or a second status ledger.

## Ownership and task routing

- There is exactly one implementation worker: `worker-1` on `ai/member/worker-1`. It owns the full code, test, script and task-scoped documentation surface, including both former W1/W2 areas.
- Only one implementation task, task branch and interactive worktree may be active. New task branches use `worker/<task-slug>`; legacy `w1/*` and `w2/*` refs map to the same worker for compatibility.
- The research lead owns shared roster, resolver, policy and cross-member coordination on `ai/team`. The shared `QUEUE.md` records cross-member dependencies only; the worker's `STATE.json` is the sole source for its task queue and status.
- The reviewer is an optional read-only role for independent high-risk review. It is not a second implementation worker or a parallel coding queue.
- Former W1/W2 coordination ledgers and split-lane failure plans are historical. Their previous contents remain in Git history; do not resume assignments from them.

## Required validation

- The owner's VMware environment is authoritative. Hosted GitHub Actions are not acceptance evidence.
- Validate exact current `main` and exact task-branch heads in isolated worktrees with `VM_MAIN_RUNNER_OVERRIDE=scripts/validation/run_tests.sh bash scripts/validation/vm_test.sh --no-merge main <branch>`. The output must identify exact expected and actual SHAs and must not merge or delete branches.
- Required project checks are repository-wide `ruff check .`, strict `mypy`, full `pytest --cov=crypto_trader --cov-report=term-missing`, and the fail-closed shell regression suite. Run focused checks first, then all required checks on the final exact head.
- Preserve independent exit statuses and complete output. Do not skip or suppress failed stages, weaken tests, relax thresholds or label an incomplete run as PASS.
- A result is valid only for the exact branch head it tested. Any subsequent commit or base change requires a new validation run.
- The `vm-results` branch is append-only. New records are written only to `VM Results W1.txt`; `VM Results W2.txt` remains unchanged historical evidence. The sole worker may read both files when reconciling legacy results.

## Acceptance vocabulary and merge

- `FOCUSED_PASS` means changed-component checks pass.
- `NO_REGRESSION` means exact-main comparison identifies no new or unexplained failures; it is not `GREEN`.
- `GREEN` requires every applicable required stage to pass on the exact candidate SHA with zero unexplained failures.
- Merge only when the PR targets `main`, is ready (not draft), GitHub reports it mergeable, and the exact PR head matches accepted VMware evidence. Pin the merge to that exact SHA, verify `main` contains it, and remove only the worker's completed task branch.
- Never force-push, merge an untested head, or delete an identity, shared control or explicitly preserved historical branch.

## Safety and programme gates

- Paper/backtest only. Keep `APP_MODEL_TRAINING_ENABLED=false`, `LIVE_TRADING_ENABLED=false`, and private credentials blank.
- Issue #94 remains OPEN / NOT ACCEPTED: Stage A HOLD; Stage B BLOCKED. This does not authorise quote capture, owner-data diagnostics, replay, training or economic evaluation.
- Issue #376's code hard-lock and offline regressions are complete, but TOWNS real-data execution remains hard-locked pending explicit owner governance approval.
- Synthetic tests establish implementation/evaluator correctness only. They do not establish market performance, calibration validity, executable economics or profitability.

## Current task source

Refresh live GitHub state before acting. The active task, serial queue and handoff live only in `ai/member/worker-1`; shared roles and policy live in `ai/team`; permanent engineering and safety rules live in `main:AGENTS.md`. No task is active merely because a historical issue, PR or branch name remains visible.
