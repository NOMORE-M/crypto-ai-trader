# Worker read-first — compact AI team entry point

## First action on every task/continuation

Run from the assigned task or identity branch:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

Default output is compact: member, checkout classification, active task, PR/branch, state and live SHAs. It does not dump every team document into every session.

## Load only what is needed

- `task`: full personal assignment and handoff.
- `policy`: shared rules and global queue.
- `team`: full roster and member state.
- `handoff`: latest personal resume note.
- `validate`: VMware and quality-repair procedures.

Then read current `AGENTS.md`, active issue/PR and relevant contracts/source/tests. Use the matching on-demand skill under `.agents/skills/`.

## Coordination rules

- Exactly one implementation worker, one active task/branch/worktree, owning both former W1 and W2 code areas.
- No cross-worker waiting or W1/W2 implementation handoffs. Complete the active task before activating the next queued branch.
- The sole worker updates only `ai/member/worker-1`; research lead maintains `ai/team`.
- Use GitHub PRs for technical acceptance and discussion; do not create parallel task diaries.
- Read both legacy W1/W2 VM report files as one evidence set.
- `NO_REGRESSION` is not `GREEN`; missing/stale exact-SHA evidence is not PASS.
- Preserve paper-only, training-disabled, live-disabled and owner-data restrictions.
- `docs/coordination/W1.md` and `W2.md` are retired aliases, not live status.
