# Next-session handover — compatibility pointer

This file is retained for existing bookmarks only. The 25 December 2026 checkpoint below has been superseded and is not a current task/status record.

## Current source of truth

- Permanent mission, engineering and safety rules: `main:AGENTS.md`.
- Shared roster, policy, resolver and cross-member dependencies: branch `ai/team` (`TEAM.md`, `TEAM.json`, `POLICY.md`, `QUEUE.md`).
- Sole implementation worker's current assignment, serial queue and handoff: branch `ai/member/worker-1` (`MEMBER.md`, `STATE.json`, `HANDOFF.md`).
- Research-lead task and handoff: branch `ai/member/research-lead` (`STATE.json`, `HANDOFF.md`).
- Exact-head VMware evidence: append-only branch `vm-results`.
- Current canonical task requirements and acceptance: live GitHub issue/PR. Refresh their current state before acting.

## Resume procedure

From the assigned checkout, run:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

Do not resume a branch, issue, PR or task because it appears in this file's former checkpoint or another historical ledger. Use Git history and the archived 25 December handover only for historical context.

Safety reminder: paper/backtest only; training and live trading disabled; issue #94 Stage A HOLD / Stage B BLOCKED; TOWNS real-data runner hard-locked pending owner-approved governance. Only the owner's exact instruction `enable live trading` can unlock the live gate.
