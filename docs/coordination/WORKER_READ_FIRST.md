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

- One active implementation task, branch and isolated worktree per worker.
- Never share a writable worktree; keep code/test ownership disjoint.
- Update only your own member state/handoff. Research lead maintains `ai/team`.
- Use GitHub PRs for technical acceptance and discussion; do not create parallel task diaries.
- Read only your own `vm-results` report.
- `NO_REGRESSION` is not `GREEN`; missing/stale exact-SHA evidence is not PASS.
- Preserve paper-only, training-disabled, live-disabled and owner-data restrictions.
- `docs/coordination/W1.md` and `W2.md` are retired aliases, not live status.
