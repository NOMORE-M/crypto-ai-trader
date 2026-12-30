---
name: worker-worktree
description: Create, inspect or remove an isolated Git worktree for an AI implementation worker. Use when multiple workers share one VMware clone or when starting/finishing a task workspace.
---

# Isolated worker worktree

1. Run `git fetch origin` and inspect `git worktree list --porcelain`.
2. Confirm the task branch exists on origin, is assigned to this member and is not checked out in any worktree.
3. Add a dedicated sibling worktree for that assigned branch. Check the repository's branch-tracking state before choosing a local branch/ref; never create a competing branch with the same name.
4. Keep exactly one active implementation branch in this worker worktree. Do not switch it under an active task.
5. Never share a writable worktree. Do not work in a detached validation worktree.
6. Before cleanup, verify the PR is merged, main contains the merge, the source branch is no longer active and the path belongs to this worker.
7. Remove only that known completed worktree. Do not use `--force`, `git worktree prune`, broad recursive deletion or cleanup on unknown paths.
