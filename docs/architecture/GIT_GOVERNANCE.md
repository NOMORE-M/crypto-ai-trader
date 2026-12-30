# Git governance and AI collaboration

## Intended topology

- `main`: reviewed application code and permanent engineering instructions.
- `ai/team`: shared roster, collaboration policy, global order and read-only resolver.
- `ai/member/<id>`: persistent role, authority, current task pointer and personal handoff.
- `worker/<task>`: new temporary implementation branches. Existing `w1/*` and `w2/*` refs are legacy task branches owned by the sole worker; only one active task/branch/worktree exists.
- `vm-results`: append-only, worker-separated VMware evidence.
- GitHub issues/PRs: task specification, reproduction, acceptance proof, discussion and merge lifecycle.

Identity branches never merge into main. Main does not carry worker-specific diaries or copied task prompts.

## Working-tree isolation

Use one Git worktree for the sole active implementation worker. It has one checked-out task branch; never run two task branches at once or switch the branch underneath active work. Before adding a worktree, inspect `git worktree list --porcelain` and confirm the branch is not already checked out. Use the assigned task branch, not a new branch for each chat. Remove only the completed worker's own worktree after the PR is merged and main is verified. Do not prune or remove unknown worktrees.

The VM validation runner may create temporary detached worktrees for exact-ref tests. These are validation workspaces, not interactive agent worktrees.

## GitHub branch governance

The live repository currently reports no GitHub rulesets. Classic branch protection could not be inspected through the connected GitHub integration because the endpoint returned HTTP 403. No protection change is claimed here.

Recommended owner-admin settings when repository administration access is available:

1. Protect `main`: require PRs; block force pushes and deletion; require current-head checks; dismiss stale approvals when a PR changes.
2. Protect `vm-results` against force-push/deletion. Keep report publication append-only and restrict writers to the publisher/authorised owner workflow.
3. Keep `ai/team` and `ai/member/*` permanent and prevent accidental deletion/force-push. Allow policy changes only through the research-lead/owner process.
4. Require human/maintainer review on material money-path, model-contract, workflow and safety-policy changes, but do not make routine worker merges depend on coordinator review.
5. Audit app permissions and branch access after introducing separate GitHub identities for workers.

## Why CODEOWNERS is not yet used

AI roles are Git branch/workflow identities, not distinct GitHub users or teams. All visible PRs currently use the repository owner account. CODEOWNERS would not provide meaningful role-level enforcement while identities share the same GitHub principal. Add CODEOWNERS only when distinct maintainers/teams or a deliberate human approval policy exist. Use GitHub permissions/rulesets—not branch-name matching—to enforce access boundaries.

## Single-worker execution

- Exactly one implementation worker is active. Its global queue is strictly sequential to eliminate cross-worker waits, lane handoffs and competing worktrees.
- The worker owns all former W1 and W2 implementation areas. Existing branch prefixes are compatibility labels only; both resolve to the same worker.
- The research lead owns the shared queue and policy, not a second coding lane.
- Reviewer is an optional read-only function for high-risk changes; it does not implement fixes or create a parallel queue.
- Shared workflows, root policy and shared configuration have one designated writer.
- Merge only exact tested heads. Revalidate when a branch head or base changes.
- Measure time to first reproduction, first-pass acceptance, queue waiting, rework and owner interruptions. More agents are not an efficiency metric.

## Change-history storage

New PRs own one small record under `docs/changes/`. The legacy `docs/CHANGE_HISTORY.md` is frozen at the cutover and is no longer an ordinary PR write target. The merge workflow fills in each PR record's UTC merge time and merge SHA. This avoids every contributor editing the same large file.
