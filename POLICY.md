# Shared Working Agreement — Single Implementation Worker

## Task packet

The active GitHub issue/PR is the technical task source. Every task defines:
- Desired outcome and mission relevance.
- Reproduction/evidence and observed behaviour.
- Relevant files/modules and protected contracts.
- Observable acceptance criteria and exact validation commands.
- Dependencies and next action.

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

## Single-worker ownership

- There is one implementation worker total. It owns the former W1 and W2 code, tests, scripts, documentation and research/evaluation lanes, subject to owner safety boundaries and shared workflow ownership.
- Legacy `w1/*` and `w2/*` branch prefixes both resolve to `worker-1`. New tasks should use `worker/<task>`.
- Only one implementation task, task branch and interactive worktree may be active. Do not create a second writer or ask another worker to repair the neighbouring lane.
- The worker may fix cross-area failures directly. Product/label/risk semantics and live authorisation remain owner-controlled.
- Shared control-plane policy remains research-lead-owned; the active worker cannot edit `ai/team` or other member records.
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
- Sole worker squash-merges its own PR pinned to tested SHA, verifies main contains it, then removes only its own completed implementation branch/worktree.
- Revalidate whenever head or base changes. Never force-push.

## Escalation boundary

Escalate product/forecast/label semantics, money/risk behaviour outside frozen contracts, data correctness uncertainty, security/privacy, destructive actions, private owner data or live-trading authorisation. Routine implementation decisions within approved contracts are worker-owned.
