# AI Team Control Plane

Repository: `NOMORE-M/crypto-ai-trader`  
Control branch: `ai/team`  
Status: ACTIVE

## Purpose

This branch is the single shared index for the AI team. It defines the member roster, the common operating contract, the identity command and where each member's authoritative role/task state lives.

**Do not copy full role instructions or task descriptions into this branch.** Each member's identity branch is authoritative for that member's identity, permissions, current task, queue and latest handoff.

## Git layout

| Ref | Purpose | Write owner |
|---|---|---|
| `ai/team` | Shared roster, team contract, global task order, identity CLI | Research lead |
| `ai/member/owner` | Owner role, approval boundaries and owner decisions | Owner / research lead records decisions |
| `ai/member/research-lead` | Lead identity, delegated authority, active lead work and handoffs | Research lead |
| `ai/member/worker-1` | W1 identity, lane, active task, queue and handoff | Worker 1 |
| `ai/member/worker-2` | W2 identity, lane, active task, queue and handoff | Worker 2 |
| `ai/member/reviewer` | On-demand independent review role and assignment | Reviewer / research lead assigns |
| `vm-results` | Append-only VMware validation reports only | Existing report publisher |

Implementation branches such as `w1/*` and `w2/*` remain the branches used for code and PRs. Identity branches are persistent role records. Never merge a member identity branch into `main`; never put implementation code on it.

**Ownership is a workflow convention, not an access-control boundary.** The resolver does not authenticate the AI model or prevent a member from writing another branch. If strict write isolation is required later, enforce it with GitHub branch protection/rulesets and repository permissions; do not mistake the member manifest for a security boundary.

## One-command identity

From any repository checkout, run:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

The command reads the current branch, matches it to a member's identity/current/queued work branch, fetches that member's identity branch, then prints the member's role, authority, task, queue and current state.

If the current checkout is `main` or otherwise cannot identify a member, use the same command with an explicit member, for example:

```bash
git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami --member research-lead
```

Supported commands: `whoami`, `task`, `team`. The tool is read-only; it does not change the working tree or push commits.

**Identity limitation:** the command identifies the assigned project role from Git branch/state. It does not cryptographically authenticate the underlying model, chat session or human. An AI session must use its assigned member branch or explicit member ID and must not impersonate another member.

## Source-of-truth precedence

1. Owner's latest explicit decision for product scope, risk or authorization.
2. `AGENTS.md` on current `main` for permanent engineering, model-contract and safety rules.
3. `docs/coordination/QUALITY_REPAIR.md` on current `main` for shared acceptance rules while project-wide quality repair is active.
4. This branch's `TEAM.md`, `POLICY.md` and `QUEUE.md` for shared roster, workflow and ordering.
5. The selected member's identity branch (`MEMBER.md`, `STATE.json`, `HANDOFF.md`) for that member's current role, authority, task and queue.
6. The active task issue/PR for code-level requirements and acceptance criteria.
7. `vm-results` for validation evidence; only consume the report assigned to that worker.
8. Historical documents/comments are context only and never override newer canonical state.

If two files disagree, do not create another copy or improvise. Follow the precedence above, record the exact conflict in the member handoff, and ask the research lead only when the conflict changes behavior, ownership or risk.

## Team operating contract

- One active implementation task and one active implementation branch per worker.
- Separate W1/W2 code ownership; whole-project test visibility does not grant cross-lane edit authority.
- Tasks move through `QUEUED → ACTIVE → VALIDATING → DONE` or `BLOCKED` with an exact technical reason.
- A task is DONE only when its acceptance criteria are satisfied, its final code SHA is recorded, required VM evidence is present and its PR is merged or explicitly retired.
- Workers make routine engineering decisions within their lane; escalate product semantics, money/risk behavior, shared contract changes, unclear ownership, destructive operations and authorization.
- A worker owns its own PR lifecycle. Exact-head tests and current-main mergeability are mandatory. No extra lead approval is required for a clean, fully passing exact-head merge.
- High-risk money-path/model-contract changes receive independent read-only review. Review is evidence-led and must not become a blanket approval bottleneck for routine work.
- Never claim green when the baseline is red. Distinguish `NO_REGRESSION` from `GREEN`.
- No blind cherry-picks, force-pushes, stale PR merges, bulk branch deletions or duplicated task/status documents.
- Keep `vm-results` append-only and separate from identity/task state.

## State update rules

- The research lead owns updates to this branch: roster, shared contract, global order and CLI.
- Each worker owns updates to its own identity branch: `STATE.json` and `HANDOFF.md` when task/branch/status changes. Do not update another member's branch.
- Update state at task start, when blocked, after significant milestone/validation, and at task completion. Do not write per-commit diary entries.
- A handoff should be compact and actionable: what changed, exact SHA, checks run, findings, next step, unresolved decision.
- The member branch is the durable personal context. PR threads contain the technical task and code discussion. `vm-results` contains raw validation evidence. Do not duplicate those in `TEAM.md`.

## Current member branches

See `TEAM.json` for stable IDs and branch paths. See `QUEUE.md` for the global task order. Use `tools/ai-team.sh team` for the roster and live member state.
