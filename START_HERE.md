# Start here — AI team and repository

## Fresh AI chat with no checkout

Use the connected GitHub repository tools to read these live sources from `NOMORE-M/crypto-ai-trader`:

1. `main:AGENTS.md` — permanent mission, engineering and safety rules.
2. `ai/team:TEAM.md`, `TEAM.json`, `POLICY.md`, `QUEUE.md` — shared team system.
3. The assigned `ai/member/<id>` branch: `MEMBER.md`, `STATE.json`, `HANDOFF.md`.
4. The active GitHub issue/PR and its current head/base SHAs.
5. Only task-relevant contracts, source and validation references.

Do not rely on old chats, archived ledgers or stale handovers. Do not claim a command ran unless it actually ran. If GitHub access is unavailable, say so and request an enabled GitHub connection or checkout rather than guessing.

Bootstrap prompt:

> Bootstrap my role in NOMORE-M/crypto-ai-trader from the live GitHub repository. Read main:AGENTS.md, ai/team's TEAM.md/TEAM.json/POLICY.md/QUEUE.md, and my assigned ai/member/<id> MEMBER.md/STATE.json/HANDOFF.md. Refresh the current issue/PR and exact branch SHAs. Report my role, active task, authority, next action and blockers. Do not rely on chat history or stale coordination files. Do not claim validation you have not run.

## Local checkout

Run from the assigned identity/task branch:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

From an unassigned branch such as `main`, add `--member <owner|research-lead|worker-1|reviewer>` after `whoami`.

## Resolver commands

- `whoami`: compact startup identity and assignment.
- `task`: full personal assignment and handoff.
- `policy`: shared rules and global queue.
- `team`: full roster and member state.
- `handoff`: latest personal resume note.
- `validate`: VMware and quality-repair procedures.

The one-line fetch/show command above is the supported wrapper. The commands above are arguments passed to the resolver script when it is already available locally.

## Canonical sources

| Concern | Source |
|---|---|
| Permanent rules | `main:AGENTS.md` |
| Team roster/resolver | `ai/team` |
| Global order | `ai/team:QUEUE.md` |
| Member role/state/handoff | `ai/member/<id>` |
| Task and acceptance | Active GitHub issue/PR |
| Model/API contract | `docs/contracts/` |
| VMware procedure | `docs/coordination/VM_VALIDATION.md` |
| Quality acceptance | `docs/coordination/QUALITY_REPAIR.md` |
| Validation evidence | `vm-results` (own report only) |
| Historical audit | Git history and `docs/archive/` |

One implementation worker owns both legacy W1/W2 code areas and works through one serial queue in one task branch/worktree. The research lead maintains the shared queue; an on-demand reviewer may inspect high-risk work read-only. Keep main and identity branches permanent; implementation branches are task-scoped. Paper-only, training-disabled, live-disabled.
