# CONTINUE.md — compatibility entry point

**Current role/task state is no longer maintained in this file.** The Git-native AI Team Control Plane is authoritative.

## One command

Run this from the repository checkout:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

It resolves the member from the current identity/task branch and prints the latest role, authority, task, branch/PR, queue and handoff. From an unassigned branch such as `main`, add `--member <id>` after `whoami`.

## Canonical Git state

- Shared team contract, roster and resolver: [`ai/team`](https://github.com/NOMORE-M/crypto-ai-trader/tree/ai/team)
- Global work order: [`ai/team:QUEUE.md`](https://github.com/NOMORE-M/crypto-ai-trader/blob/ai/team/QUEUE.md)
- Member identity/task branches: `ai/member/owner`, `ai/member/research-lead`, `ai/member/worker-1`, `ai/member/reviewer` (`worker-2` is retired and its identity ref is deleted)
- Validation records: `vm-results` (append-only; worker-1 reads both legacy files; new records append only to `VM Results W1.txt`, while `VM Results W2.txt` remains historical)
- Engineering rules and safety: [`AGENTS.md`](https://github.com/NOMORE-M/crypto-ai-trader/blob/main/AGENTS.md)
- Task-specific acceptance and technical discussion: the active GitHub issue/PR.

## Permanent safety and mission reminder

The mission remains early identification of sudden upward LONG Spot surges from a quiet base, with better entry quality and fewer false alerts—not more signals or indicators. Preserve all frozen Q_t contracts and data-integrity requirements. Paper-only. Training, testnet and live trading remain disabled; #94 remains NOT ACCEPTED; TOWNS remains locked. Only the owner's explicit "enable live trading" instruction can unlock the live gate.

## Update rule

Do not add worker queues, role descriptions or task packets here. Update the member's own identity branch for its task/state/handoff. Update `ai/team` only for shared roster, common policy or global ordering. This file is a pointer so existing tools and bookmarks continue to work; use Git history for the previous ledger snapshots.
