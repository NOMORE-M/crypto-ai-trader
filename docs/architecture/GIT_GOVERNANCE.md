# Git governance and AI collaboration

## Intended topology

- `main`: reviewed application code and permanent engineering instructions.
- `ai/team`: shared roster, collaboration policy, global order and read-only resolver.
- `ai/member/<id>`: persistent role, authority, current task pointer and personal handoff.
- `w1/<task>`, `w2/<task>`: temporary implementation branches; one active task per worker.
- `vm-results`: append-only, worker-separated VMware evidence.
- GitHub issues/PRs: task specification, reproduction, acceptance proof, discussion and merge lifecycle.

Identity branches never merge into main. Main does not carry worker-specific diaries or copied task prompts.

## Working-tree isolation

Use one Git worktree per concurrent writer. Each worktree has one checked-out implementation branch; never share a worktree or switch its branch as a coordination mechanism. Before adding a worktree, inspect `git worktree list --porcelain` and confirm the branch is not already checked out. Use the assigned task branch, not a new branch for each chat. Remove only the completed worker's own worktree after the PR is merged and main is verified. Do not prune or remove unknown worktrees.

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

AI roles are Git branch/workflow identities, not distinct GitHub users or teams. All visible PRs currently use the repository owner account. A CODEOWNERS entry naming that same account would not provide real Worker 1 / Worker 2 isolation and may create an approval bottleneck. Add CODEOWNERS only when distinct maintainers/teams or a deliberate human approval policy exist. Use GitHub permissions/rulesets—not branch-name matching—to enforce access boundaries.

## Parallel-work rules

- Two active implementation workers are the default. Add more writers only when tasks are genuinely independent and file ownership is disjoint.
- Allocate file/test ownership in the member profile and task packet before parallel execution.
- Shared configuration, workflow files and high-contention docs have one designated writer.
- Reviewers inspect read-only and return path/line, severity, reproduction, impact and recommended correction. They do not patch implementation branches.
- Merge only exact tested heads. Revalidate when a branch head or base changes.
- Measure startup context, time to first reproduction, first-pass acceptance, rework, cross-worker conflicts and owner interruptions. More agents are not an efficiency metric.

## Change-history storage

New PRs own one small record under `docs/changes/`. The legacy `docs/CHANGE_HISTORY.md` is frozen at the cutover and is no longer an ordinary PR write target. The merge workflow fills in each PR record's UTC merge time and merge SHA. This avoids every contributor editing the same large file.
