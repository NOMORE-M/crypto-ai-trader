# Continue — compatibility entry point

Current role, task, queue and handoff state is not maintained here. The Git-native AI Team Control Plane is authoritative.

Run from an assigned checkout:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

Resolver modes: `whoami` (compact startup), `task` (full assignment), `policy` (shared rules), `team` (all members/queue), `handoff` (personal resume), and `validate` (VM/quality runbooks). From `main`, add `--member <id>` after `whoami`.

Active member IDs: `owner`, `research-lead`, `worker-1` (sole implementation worker) and `reviewer` (read-only, on demand). The old `worker-2` identity is RETIRED. Both legacy `w1/*` and `w2/*` task branches resolve to `worker-1`.

Sources: `main:AGENTS.md`; `ai/team:TEAM.md/POLICY.md/QUEUE.md`; `ai/member/worker-1:MEMBER.md/STATE.json/HANDOFF.md`; the active issue/PR; `docs/contracts/`; and both legacy report files on `vm-results` (one worker evidence set). Do not load retired W1/W2 ledgers or dated handovers.

Mission/safety remain unchanged: early LONG Spot surge prediction from the base; paper/backtest only; training and live disabled; #94 not accepted; TOWNS locked. Only the owner's exact "enable live trading" instruction unlocks the live gate.
