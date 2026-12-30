---
name: worker-worktree
description: Create, inspect or remove the single implementation worker's isolated Git worktree in crypto-ai-trader.
---

# Sole implementation worktree

There is exactly one implementation worker. Maintain one interactive worktree and one active task branch for it.

1. Run `git fetch origin` and inspect `git worktree list --porcelain`.
2. Confirm the next task is ACTIVE in `ai/team:QUEUE.md` / `ai/member/worker-1:STATE.json`, the branch exists on origin and is not checked out elsewhere.
3. Use the assigned task branch. Existing `w1/*` and `w2/*` branches both belong to worker-1; new branches should use `worker/*`.
4. Do not create a second implementation worktree or work concurrently on a queued branch.
5. Do not work in detached validation worktrees or switch the active worktree under an open task.
6. Before cleanup, verify the PR is merged, main contains the merge, and the source branch is no longer active.
7. Remove only the known completed worker worktree. Do not use `--force`, `git worktree prune`, broad recursive deletion or cleanup on unknown paths.
