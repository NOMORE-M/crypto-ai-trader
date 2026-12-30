---
name: merge-cleanup
description: Merge a completed crypto-ai-trader implementation PR and safely clean up only the worker's finished branch/worktree.
---

# Exact-head merge and cleanup

1. Confirm applicable VMware gates and current report refer to the exact current PR head.
2. Confirm PR targets `main`, is open, ready (not draft), mergeable and within the worker's lane.
3. If branch head or base moved after testing, stop and revalidate.
4. Squash merge pinned to the tested SHA. Never force-push.
5. Verify the merge commit is present on refreshed `origin/main`.
6. Delete only the completed worker's implementation branch and remove only its known worktree. Preserve identity branches, main, vm-results, other workers' branches and open-PR branches.
7. Update only the worker's own `STATE.json` and `HANDOFF.md`; research lead updates the global queue after verified disposition.
