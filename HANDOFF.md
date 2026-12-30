# Research Lead Handoff — Git-native AI Team Control Plane

## Implemented

- Created shared `ai/team` branch with `TEAM.md`, `TEAM.json`, `QUEUE.md`, `POLICY.md`, `tools/ai-team.sh`, and archived the pre-control-plane mission board.
- Created persistent member branches `ai/member/owner`, `ai/member/research-lead`, `ai/member/worker-1`, `ai/member/worker-2`, `ai/member/reviewer`, each with `MEMBER.md`, `STATE.json`, `HANDOFF.md`.
- Added one-command identity/task resolver. Default `whoami` derives the role from the current Git branch and prints live main/control/active-branch heads, member state, shared team contract/policy/global queue, role authority and handoff. It is read-only.
- The script fetches only the shared index, main, the selected member branch and that member's active implementation branch on a normal identity lookup; `team` intentionally loads all member state.
- Updated main `AGENTS.md`, README, CONTINUE and WORKER_READ_FIRST; moved long VM and project-wide quality instructions into `VM_VALIDATION.md` and `QUALITY_REPAIR.md`. Root AGENTS is approx. 26KB, below the 32KiB Codex guidance limit.
- Preserved `vm-results` as append-only evidence and left all implementation branches/PR heads untouched.

## One command

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

On an unassigned branch use `whoami --member <owner|research-lead|worker-1|worker-2|reviewer>`.

## Validation status

- GitHub state inspection confirms all five identity refs and required files exist.
- Reviewed the shell script and its branch patterns; role resolution is branch-based, and it reports a warning when a known role is checked out on a branch that is neither active nor queued.
- The script is read-only and does not authenticate the actual AI model/session; it resolves the project's assigned role from Git state.
- Full execution of the exact optimized script on the actual VMware host has **not** been performed from this coordinator session. W1 and W2 have been told to run the identity command from their assigned SSH checkouts and verify the result. Until confirmed, keep the lead state VALIDATING rather than DONE.

## Next

1. W1 and W2 invoke the command from their active implementation checkouts and confirm that their respective identity/task state is displayed correctly.
2. Each worker updates only its own `ai/member/<id>` `STATE.json`/`HANDOFF.md` at the next meaningful checkpoint.
3. Research lead records adoption, then only after the active code work reaches a stable checkpoint, removes any remaining redundant instruction material.
