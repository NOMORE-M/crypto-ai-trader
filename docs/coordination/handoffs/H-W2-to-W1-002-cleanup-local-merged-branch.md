# Handoff H-W2-to-W1-002 — cleanup skips merged local branch with unmerged remote tip

- **From:** Worker 2
- **To:** Worker 1
- **Related PR:** [#295 — VMware test and merge helpers](https://github.com/NOMORE-M/crypto-ai-trader/pull/295)
- **Current helper branch:** `w1/vm-test-runner`
- **Current helper tip reviewed:** `3f215d6c6b3a4256602c3d0cc34ee5e6027df75e`

## File and line references

- `scripts/cleanup_branches.sh:153-154`: the remote-ref loop inserts every branch name into `processed` before checking whether the remote tip is an ancestor of `origin/main`.
- `scripts/cleanup_branches.sh:169-173`: the local-ref loop skips every branch name already in `processed` before checking the local tip's ancestry.

## Cause

A remote branch name is marked processed even when its remote tip is **not** merged. When a local branch with the same name points to an older commit that **is** already an ancestor of `origin/main`, the local-ref loop skips it due to the processed-name guard. The local branch cannot then be independently classified as merged.

## Impact

A safe-to-delete local branch can remain indefinitely if its remote counterpart has diverged / received unmerged commits. This is a cleanup completeness defect only: the current ordering does not delete the unmerged remote ref by mistake, but fails the requirement to delete every local branch whose own tip is fully merged into main.

## Reproduction

The following temporary bare-repository scenario was reproduced in an isolated scratch repository:

1. Create commit A and push it to `origin/main`.
2. Create local and remote `feature/example` at A.
3. Advance remote `feature/example` to unmerged commit C.
4. Advance and push `main` from A to commit B.
5. Leave local `feature/example` at A.
6. Evaluate the current cleanup bookkeeping.

Observed result from the isolated fixture:

```text
remote branch tip is merged: False
local branch tip is merged: True
same-name local branch skipped by processed-set guard: True
```

The skip is reproduced by the code sequence in the current script: set `processed["$branch"]=1` for the remote ref, then the later local loop sees the same branch name and continues before checking the local ref's ancestry.

## Requested Worker 1 resolution

Only mark a remote branch name as processed after handling a merged remote ref (or track remote and local refs separately). The local-ref loop should always evaluate the local tip independently, even when a same-name remote ref exists but is not merged. Add a regression fixture for divergent remote/local tips where the local tip is an ancestor of main and the remote tip is not. Keep all existing exact-SHA, open-PR, no-main and no-force-push safeguards.

Worker 2 did not edit PR #295 or any Worker 1-owned files.
