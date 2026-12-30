# AI Team Control Plane

Repository: `NOMORE-M/crypto-ai-trader`  
Control branch: `ai/team`  
Status: ACTIVE

## Purpose

This branch is the shared index for member roles, collaboration policy, global task ordering and the read-only identity/task resolver. Do not copy full task prompts or private worker reports here.

## Git layout and write ownership

| Ref | Purpose | Write owner |
|---|---|---|
| `main` | Application code, permanent project rules and contracts | Assigned PR owner |
| `ai/team` | Shared roster, common policy, global queue, resolver | Research lead |
| `ai/repo-efficiency-*` | Research lead's task-scoped implementation/repository-work branches | Research lead |
| `ai/member/owner` | Owner authority and decisions | Owner |
| `ai/member/research-lead` | Lead role, tasks and handoffs | Research lead |
| `ai/member/worker-1` | Worker 1 role, state and handoff | Worker 1 |
| `ai/member/worker-2` | Worker 2 role, state and handoff | Worker 2 |
| `ai/member/reviewer` | On-demand read-only review role and assignment | Research lead / assigned reviewer |
| `w1/*`, `w2/*` | Temporary implementation branches | Assigned worker |
| `vm-results` | Append-only VMware reports, separated by worker | Existing report publisher |

Identity branches are permanent role records. Never merge them into main or use them for implementation code. Implementation branches are task-scoped and are removed only after a verified merge. Each concurrent writer uses a separate Git worktree.

**Ownership is a workflow convention, not an access-control boundary.** Branch matching does not authenticate an AI model/session or prevent writes to another branch. Enforce actual isolation with GitHub permissions/rulesets and distinct identities when available.

## One-command resolver

From an assigned task/identity checkout:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

On `main` or another unassigned branch, pass `--member owner|research-lead|worker-1|worker-2|reviewer` after `whoami`.

Commands:
- `whoami`: compact startup identity, active task/PR/branch, state and live SHAs. Default; it does not dump all team documents.
- `task`: full selected member state, role profile and latest handoff.
- `handoff`: only the selected member's latest resume note.
- `policy`: shared team contract, policy and global queue.
- `team`: full roster and all member states.
- `validate`: current main VMware-validation and quality-repair procedures.

The resolver fetches current refs and is read-only. It does not change the worktree or push commits. It requires Git, Bash 4+, Python 3 and access to the configured Git remote. `tools/test-ai-team.sh` builds a local bare-remote fixture that exercises identity, task, policy, team, handoff, validate and member override; the main PR workflow runs this fixture against the live resolver.

## Source-of-truth precedence

1. Owner's latest explicit product/risk/authorisation decision.
2. `main:AGENTS.md` for permanent mission, engineering and safety rules.
3. This branch's `TEAM.md`, `TEAM.json`, `POLICY.md` and `QUEUE.md`.
4. Selected member branch's `MEMBER.md`, `STATE.json` and `HANDOFF.md`.
5. Active issue/PR for technical task and acceptance.
6. Frozen contracts in main.
7. `vm-results` for exact-SHA evidence; each worker reads only its own report.
8. Historical files/comments are context only.

If sources conflict, do not create a second copy. Record the conflict in your own handoff and ask the research lead only when it changes scope, ownership or risk.

## Operating contract

- One active implementation task, branch and worktree per worker.
- Separate W1/W2 code ownership. Whole-project diagnostics do not grant cross-lane edit permission.
- Tasks move through `QUEUED → ACTIVE → VALIDATING → DONE` or `BLOCKED` with exact evidence.
- DONE requires acceptance, exact final code SHA, required validation evidence and merged or explicitly retired PR disposition.
- Workers own routine engineering and clean exact-head PR merges. Escalate product/label/risk semantics, money behaviour, shared contract/config conflicts, destructive actions, private data or live authorisation.
- Reviewer is read-only and on demand for high-risk changes; it is not a blanket approval bottleneck.
- `NO_REGRESSION` is not `GREEN`. Missing, stale or wrong-SHA evidence is not PASS.
- Never force-push, blindly cherry-pick, merge stale heads or delete another member's branch.
- `vm-results` is report-only and append-only; never use it as a task queue.

## State update rules

The research lead updates this branch only for roster, common policy, resolver or global ordering. Each member updates only its own identity branch at task start, meaningful milestone, blocker and completion. Do not create per-commit diaries. PRs carry technical discussion; VM reports carry raw evidence; member handoffs carry a short actionable resume note.
