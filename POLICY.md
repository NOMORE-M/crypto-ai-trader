# Shared Working Agreement — Single Implementation Worker

## Task packet

The active GitHub issue/PR is the technical task source. Every task defines its outcome, mission relevance, evidence/reproduction, protected files/contracts, acceptance criteria, validation and dependencies in the canonical issue/PR. The assignee's member branch tracks assignment and handoff. `ai/team:QUEUE.md` is reserved for dependencies that cross member/role boundaries; it must not duplicate a member's task queue or per-task status.

Avoid open-ended prompts. Work one reproducible root cause at a time.

## Startup and work loop

1. Run `whoami`; refresh current main, the active branch and PR head.
2. Read current `AGENTS.md`, the sole worker's state and active issue/PR. Load only relevant source, tests, contracts and skills.
3. Reproduce and trace the root cause before editing.
4. Add/retain regression or characterisation coverage and make the smallest complete fix.
5. Run focused checks, then required exact-ref VMware validation at the acceptance checkpoint.
6. Inspect the full diff; update only `ai/member/worker-1` at meaningful milestones.
7. Publish validation evidence and merge only under exact-head gates.
8. Once the task is DONE or explicitly retired, advance to the next queue item without another prompt.

## Issue families and pull-request lifecycle

Issues track requirements and acceptance; pull requests deliver cohesive, reviewable change sets. They are not one-to-one. A PR may complete multiple related issues, and an issue may contain several checklist items. Never create a PR merely because the worker has moved from one related issue number to another.

### Before creating or extending a PR

1. Search the existing open PRs and issues, then read the relevant queue entries and links.
2. Identify the canonical issue for the deliverable. Prefer an existing parent/umbrella issue when one already tracks the workstream; otherwise use the existing primary issue. Do not create a duplicate issue just to give a PR something to link to.
3. Decide whether the new requirement is part of the same cohesive deliverable, or a genuinely separate change with its own acceptance and release boundary.
4. Record the decision in the existing PR and queue. The worker's active task remains one branch and one PR at a time.

### Keep related work together

- If the existing PR is still open and the follow-on issue is within the same outcome, code path, contract and acceptance boundary, add the implementation, tests and documentation to that same branch and PR. Reference the additional issue in the PR body and update its checklist/acceptance criteria. One PR can close multiple issues.
- Use `Closes #N` / `Fixes #N` only when that issue is fully satisfied by the PR. Use `Related to #N` / `Refs #N` when it is context or a dependency but is not being completed.
- Do not create a second PR that only says it is related to the first PR, duplicates its diff, or carries a small follow-on that belongs in the still-open PR.
- Do not merge an open PR while known same-deliverable acceptance items remain unfinished. Either complete them in that PR, or explicitly record why they are outside scope and queue them as a separate deliverable before merging.

### When a separate PR is justified

A separate PR is appropriate only when at least one is true:
- The earlier PR is already merged (merged PRs are permanent audit records and must never be reopened or amended); the new code change therefore needs a new PR.
- The new work has a materially different acceptance boundary, owner/risk decision, release timing or rollback strategy.
- Keeping the changes together would make review, validation or rollback materially less safe.

When a separate PR is needed, link it to the canonical parent/workstream issue and the specific child issue(s), not merely to the earlier PR. Record the follow-up in the owning member's `STATE.json` and canonical issue. Add it to `ai/team:QUEUE.md` only when it depends on another role/member or changes shared programme ordering. Never duplicate an individual member's task row in the shared register.

### Completion and orphan prevention

Before declaring a task complete or merging:
- Check all issues referenced by the PR and all related checklist items in the canonical issue.
- Mark only genuinely completed issues closed; keep unfinished related items open and visibly queued.
- Update the canonical issue with the merged PR link, completed checklist items, remaining work and next action.
- Update the owning member's `STATE.json` / `HANDOFF.md` and canonical issue so every open follow-up has an owner, order, existing PR/branch (if one exists), and an activation condition. Update the shared register only where another role/member is a real dependency.
- Do not start the next task until the previous task's PR, linked issue state and member-owned queue disposition agree.

The acceptance unit is the cohesive deliverable, not the number of issue IDs. A PR is not DONE merely because it merged if its linked follow-up obligations were left untracked.

## Single-worker ownership

- There is one implementation worker total. It owns the former W1 and W2 code, tests, scripts, documentation and research/evaluation lanes, subject to owner safety boundaries and shared workflow ownership.
- Legacy `w1/*` and `w2/*` branch prefixes both resolve to `worker-1`. New tasks should use `worker/<task>`.
- Only one implementation task, task branch and interactive worktree may be active. Do not create a second writer or ask another worker to repair the neighbouring lane.
- The worker may fix cross-area failures directly. Product/label/risk semantics and live authorisation remain owner-controlled.
- Shared control-plane policy remains research-lead-owned; the active worker cannot edit `ai/team` or other member records. `ai/team` coordinates cross-member work but is not a parallel task-status ledger.
- Shared GitHub workflows and governance files are coordinated with the research lead.

## Reviewer

Reviewer is an optional on-demand, read-only function, not an implementation worker. It never edits code, owns a task branch or blocks routine work. Use it only for high-risk money-path, exchange, security or frozen-contract reviews.

## Communication

- No duplicate queues, repeated READ-FIRST comments, per-commit narration or inter-worker handoffs.
- The active PR contains technical discussion and acceptance proof. The sole worker's `HANDOFF.md` contains a short resume note.
- Escalations contain the exact question, evidence, options, recommendation and safe independent work.
- Do not ask the owner to relay messages or run commands that the worker can execute directly.
- Never report speculative progress as complete.

## Validation vocabulary

- `FOCUSED_PASS`: changed-component tests/static checks pass.
- `NO_REGRESSION`: exact-main comparison adds no new/unexplained failures; baseline may still be red.
- `GREEN`: all required checks pass on exact candidate SHA.
- `NOT_RUN`, `UNAVAILABLE`, `FAIL` and missing evidence are distinct. Missing is never PASS.

## Merge and cleanup

- PR targets main, is open, ready (not draft) and GitHub reports mergeable.
- Current PR head equals the exact SHA covered by required VMware report.
- No unexplained new diagnostics/test failures; staged exceptions must be explicitly permitted by current quality policy.
- Sole worker squash-merges its own PR pinned to tested SHA, verifies main contains it, then removes only its own completed task branch/worktree. Delete a task branch only when its PR is merged or it is explicitly retired, it has no open PR, and any unique unmerged work has been archived or intentionally discarded. Keep all member identity refs, `ai/team`, `main` and append-only `vm-results`.
- Revalidate whenever head or base changes. Never force-push.

## Escalation boundary

Escalate product/forecast/label semantics, money/risk behaviour outside frozen contracts, data correctness uncertainty, security/privacy, destructive actions, private owner data or live-trading authorisation. Routine implementation decisions within approved contracts are worker-owned.
