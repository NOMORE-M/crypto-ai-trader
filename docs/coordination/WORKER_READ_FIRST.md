# Worker read-first — AI Team Control Plane

This file is a short compatibility entry point. It does not maintain role definitions, task queues or duplicate worker prompts.

## First command — every session/task continuation

From the repository checkout:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

The resolver fetches the shared roster and all member state branches, identifies the member from the current identity/task branch, and prints its role, authority, active task, exact assigned branch/live head, queue and last handoff.

If the current branch is unassigned (for example `main`), supply the identity explicitly:

```bash
git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami --member worker-1
```

Valid member IDs: `owner`, `research-lead`, `worker-1`, `worker-2`, `reviewer`.

## What to read after identification

1. Current `AGENTS.md` for permanent engineering rules, product contracts and safety.
2. The task's current issue/PR body and newest material lead decision for exact implementation acceptance.
3. Your own member branch's `MEMBER.md`, `STATE.json` and `HANDOFF.md` (the command prints them); never read another worker's private `vm-results` report.
4. The shared `ai/team:TEAM.md`, `POLICY.md` and `QUEUE.md` when you need workflow/queue context.

No repeated READ-FIRST comments are required. The Git state is the handoff. Do not ask the owner to repeat prompts or forward instructions between workers.

## Work and communication rules

- One active implementation task and one active implementation branch per worker.
- Workers own routine engineering choices and their own PR lifecycle. Exact-head VMware validation and current-main mergeability remain mandatory.
- Fix only defects in your assigned code lane. Report cross-lane findings with exact path, diagnostic and reproduction; continue independent work.
- Update only your own member branch for task status and handoff. The research lead updates `ai/team` for shared policy/order changes.
- Use the connected VMware host over SSH for Ruff, strict mypy, full pytest and shell regressions. Request an owner-run command only when direct access/permissions are unavailable.
- `NO_REGRESSION` is not `GREEN`; never hide or suppress baseline failures, new findings or missing evidence.
- Do not use this workflow to authorize market-data/backfill, training, calibration fitting, promotion, testnet or live trading. Preserve all mission and safety gates in `AGENTS.md`.
