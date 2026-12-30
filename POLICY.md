# Shared Working Agreement

## Task packet quality

Every active task must state:
- Outcome / bug to fix.
- Evidence and reproduction.
- Why it matters to the mission.
- Explicit in-scope files/modules and owner.
- Protected behavior/invariants.
- Acceptance criteria with observable proof.
- Exact validation command(s).
- Dependencies and next action.

Avoid prompts such as "improve the project" without a bounded first milestone. Project-wide quality repair is a programme; workers execute one reproducible root-cause defect at a time within their lane.

## Worker loop

1. Identify self with `tools/ai-team.sh whoami`.
2. Read current `AGENTS.md` and the task PR's current body/lead comment; do not reread archives by default.
3. Sync main and own task branch safely; verify exact SHAs and PR base.
4. Reproduce one defect with a focused test/check.
5. Trace root cause and change the smallest complete surface.
6. Run focused tests and changed-path static checks.
7. Run integration/full VM validation at the required checkpoint.
8. Inspect own diff, update own state/handoff and PR evidence.
9. Self-merge only after exact-head requirements pass; verify main and remove completed work branch.
10. Continue to next queued task without another prompt when task is DONE.

## Communication

- No repetitive READ-FIRST comments or per-commit narration.
- Send one meaningful handoff when work changes ownership or a task reaches final disposition.
- Escalations must contain exact question, evidence, options, recommendation and independent work that continues.
- Don't ask the owner to relay prompts between AI workers. Use PR threads and Git state.
- Don't ask the owner to run a command if the worker can use VM SSH directly. If owner action is unavoidable, supply one exact bounded command and expected output.
- Do not present speculative progress as completed work.

## Validation definitions

- `FOCUSED_PASS`: changed-component tests and static checks pass.
- `NO_REGRESSION`: full required checks were run on exact main baseline and candidate; candidate has no new/unexplained failures, but baseline remains failing. This is not green.
- `GREEN`: all required checks pass on exact candidate/main SHA.
- `NOT_RUN`, `UNAVAILABLE`, `FAIL` are distinct states; missing evidence never counts as PASS.

## Merge conditions

- PR targets main, is open, ready (not draft), and GitHub says mergeable.
- Exact current PR head equals exact tested SHA.
- Current-head VMware report and required stages are complete.
- No new/unexplained diagnostic or test failures. Staged no-regression merges are allowed only under current AGENTS.md Section 13.
- Worker may merge own PR without separate lead approval when all gates pass.
- After confirmed merge: verify the merge commit is on main; delete only the worker's source branch locally/remotely and remove its own completed worktree. Keep the PR record.

## Escalation boundary

Escalate product/forecast/label semantics, changes to money/risk behavior, shared architecture/config conflicts, uncertainty about data correctness, scope/ownership conflict, destructive operations, private owner data and all live-trading authorization. Routine engineering and implementation choices within the accepted contract are worker-owned.
