# Shared Working Agreement

## Task packet

The active GitHub issue/PR is the technical task source. Every active task must define:
- Desired outcome and why it matters to the mission.
- Reproduction/evidence and current observed behaviour.
- In-scope files/modules and their owner.
- Protected behaviours/contracts.
- Observable acceptance criteria and exact validation commands.
- Dependencies, branch and next action.

Avoid open-ended prompts. Project-wide repair is a programme; workers fix one reproduced root cause at a time within their lane.

## Startup and work loop

1. Run `whoami` and refresh current main, assigned branch and PR heads.
2. Read current `AGENTS.md`, your member state and the active issue/PR. Load only relevant contracts, source, tests and skills.
3. Reproduce one root cause. Trace it before patching.
4. Add/retain a regression or characterisation test and make the smallest complete lane-owned fix.
5. Run focused checks, then required exact-ref VMware validation at the acceptance checkpoint.
6. Inspect the diff; update only your member state/handoff at meaningful milestones.
7. Publish only your own VM report. Merge your own PR only under the exact-head gates in `AGENTS.md` / `QUALITY_REPAIR.md`.
8. Once DONE or explicitly retired, advance to the next task in your member queue.

## Isolation and ownership

- One active task/implementation branch/worktree per worker.
- Use separate Git worktrees for simultaneous writers; never share a checkout or switch a branch under another agent.
- Workers may inspect whole-project diagnostics but edit only their allocated lane.
- Shared files, configuration and workflows have one designated writer. Coordinate before touching them.
- Reviewer work is read-only. It reports path/line, severity, reproduction, impact and recommended correction.
- Identity branch patterns are workflow hints, not security controls.

## Communication

- No repeated READ-FIRST comments, per-commit narration or duplicate task boards.
- PR threads contain technical findings/decisions and final acceptance evidence.
- Member `HANDOFF.md` is a compact resume note: what changed, exact SHA, checks actually run, blocker/decision and next step.
- Escalations include the exact question, evidence, options, recommendation and independent work that can continue.
- Do not ask the owner to relay messages between agents or run commands available to the worker. If owner action is unavoidable, give one exact bounded, SHA-pinned command with expected output and stop condition.
- Do not report speculative progress as completed work.

## Validation vocabulary

- `FOCUSED_PASS`: changed-component tests/static checks pass.
- `NO_REGRESSION`: exact-main comparison adds no new/unexplained failures while baseline may remain red. This is not GREEN.
- `GREEN`: all required checks pass on the exact candidate SHA.
- `NOT_RUN`, `UNAVAILABLE`, `FAIL` and missing evidence are distinct; missing is never PASS.

## Merge and cleanup

- PR targets main, is open, ready (not draft) and GitHub reports mergeable.
- Current PR head equals the exact SHA covered by the required VMware report.
- No unexplained new diagnostics/test failures; staged exceptions must be explicitly permitted by current quality policy.
- Worker squash-merges its own PR pinned to the tested SHA, verifies main contains it, then removes only its own completed source branch/worktree. Keep the PR record permanently.
- If main or PR head moves, rebase normally and revalidate. Never force-push.

## Escalation boundary

Escalate product/forecast/label semantics, money/risk behaviour outside frozen contracts, shared architecture/config conflicts, data correctness uncertainty, security/privacy, destructive actions, private owner data or live-trading authorisation. Routine implementation decisions within accepted contracts are worker-owned.
