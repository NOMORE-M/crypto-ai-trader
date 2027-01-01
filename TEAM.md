# AI Team Control Plane

Repository: `NOMORE-M/crypto-ai-trader`  
Control branch: `ai/team`  
Implementation workers: **1 (sole worker)**  
Status: ACTIVE

## Purpose

This branch is the shared index for member roles, collaboration policy, one serial implementation queue and the read-only identity/task resolver. Do not copy full task prompts or private validation evidence here.

## Git layout and write ownership

| Ref | Purpose | Write owner |
|---|---|---|
| `main` | Application code, permanent project rules and contracts | Sole implementation worker via PR |
| `ai/team` | Shared roster, common policy, global queue, resolver | Research lead |
| `ai/repo-efficiency-*` | Research lead's task-scoped repository-work branches | Research lead |
| `ai/member/owner` | Owner authority and decisions | Owner |
| `ai/member/research-lead` | Lead role, tasks and handoffs | Research lead |
| `ai/member/worker-1` | Sole implementation worker's role, state and handoff | Sole implementation worker |
| `ai/member/reviewer` | On-demand read-only review role and assignment | Research lead / assigned reviewer |
| `worker/*` | New task-scoped implementation branches | Sole implementation worker |
| `w1/*`, `w2/*` | Existing legacy task branches; both belong to the sole worker | Sole implementation worker |
| `vm-results` | Append-only validation evidence; legacy W1/W2 files remain | Sole implementation worker / report publisher |

There is exactly one implementation worker identity branch: `ai/member/worker-1`. Its role is the combined W1+W2 implementation role. Both old `w1/*` and `w2/*` task branches resolve to this same identity. Former `worker-2` is retired, removed from the active roster, and its historical identity details are preserved in [`archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md`](archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md). The retired `ai/member/worker-2` remote ref was deleted by the owner on 1 January 2027 and independently verified absent from the remote branch listing. Its retirement evidence is preserved in [`archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md`](archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md); no legacy `w2/*` task branches were deleted. The identity ref must not be recreated or used.

The worker has one active task, one active implementation branch and one interactive worktree. It completes the current task before switching to the next queued branch. Do not run W1 and W2 implementation tasks in parallel, and do not wait for another worker to fix a neighbouring code lane.

**The reviewer is not an implementation worker.** It is optional, read-only and only engaged for high-risk independent review. It cannot own a coding queue or block normal implementation.

Active identity branches represent current roles; a retired identity branch is deleted after its audit record is preserved. Never merge identity branches into main or use them for implementation code. Implementation branches are task-scoped and removed only after verified merge. The sole worker uses one interactive worktree.

**Ownership is a workflow convention, not an access-control boundary.** Branch matching does not authenticate an AI model/session or prevent writes to another branch. Actual access isolation requires GitHub permissions/rulesets and distinct identities.

## One-command resolver

From the sole worker's assigned checkout:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

On `main` or another unassigned branch, pass `--member owner|research-lead|worker-1|reviewer` after `whoami`.

Commands:
- `whoami`: compact startup identity, active task/PR/branch and live SHAs.
- `task`: full selected member state, role profile and latest handoff.
- `handoff`: only the selected member's latest resume note.
- `policy`: shared team contract, policy and global queue.
- `team`: full roster and all member states.
- `validate`: current main VMware-validation and quality-repair procedures.

The resolver is read-only. It requires Git, Bash 4+, Python 3 and access to the configured remote. `tools/test-ai-team.sh` runs a local bare-remote integration fixture and checks that all W1 and W2 legacy branch prefixes resolve to the one active worker.

## Source-of-truth precedence

1. Owner's latest explicit product/risk/authorisation decision.
2. `main:AGENTS.md` for permanent mission, engineering and safety rules.
3. This branch's `TEAM.md`, `TEAM.json`, `POLICY.md` and `QUEUE.md`.
4. Selected member branch's `MEMBER.md`, `STATE.json` and `HANDOFF.md`.
5. Active GitHub issue/PR for exact task and acceptance.
6. Frozen contracts in main.
7. `vm-results` for exact-SHA evidence. The sole worker may read both legacy W1 and W2 report files because both branch families are now its own.
8. Historical files/comments are context only.

## Operating contract

- One implementation worker, one active task, branch and worktree.
- The worker owns the entire W1+W2 source/test surface; no artificial code-lane handoffs.
- Global tasks are strictly serial. A queued task starts only when its predecessor is DONE or explicitly retired with evidence.
- The worker fixes one reproduced root cause at a time and may continue independent defects across the former W1/W2 areas without waiting for another agent.
- The worker owns routine engineering and clean exact-head PR merges. Escalate only product/label/risk semantics, money behaviour outside frozen contracts, shared architecture/config conflicts, destructive actions, private data or live authorisation.
- Issues and PRs are not one-to-one: keep same-deliverable follow-on issues in the existing open PR; split only for materially separate acceptance/risk/release boundaries or after the prior PR has merged. Apply `POLICY.md` and keep every separate follow-up visible in `QUEUE.md`.
- Reorganise `src/crypto_trader/`, `tests/` and `scripts/` only after all current active, queued, deferred and parked tasks are DONE or explicitly retired; see the post-queue milestone in `QUEUE.md`.
- Reviewer is read-only and on demand; it is not counted as a worker and does not create a parallel coding queue.
- `NO_REGRESSION` is not `GREEN`. Missing, stale or wrong-SHA evidence is not PASS.
- Never force-push, merge stale heads or delete a branch with an open PR.
- `vm-results` is report-only and append-only; legacy report file names reflect old lanes, not separate current workers.

## State update rules

The research lead updates this branch only for roster, common policy, resolver or global ordering. The sole worker updates only `ai/member/worker-1` at task start, meaningful milestone, blocker and completion. Former worker-2 audit details live in `archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md`; no second worker identity branch or member state is part of the active control plane. PRs carry technical discussion; VM reports carry evidence; the one active worker handoff carries the resume note.
