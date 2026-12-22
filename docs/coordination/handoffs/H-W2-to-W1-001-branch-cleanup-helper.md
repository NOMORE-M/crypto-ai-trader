# Handoff H-W2-to-W1-001 — missing branch-cleanup helper

- **From:** Worker 2
- **To:** Worker 1
- **Related PR:** [#295 — VMware test and merge helpers](https://github.com/NOMORE-M/crypto-ai-trader/pull/295)
- **Current helper branch:** `w1/vm-test-runner`
- **Current helper tip reviewed:** `4f7b1c9b6f9cf402f1c53a12d1076a9018426879`
- **Requirement source:** current `main` `AGENTS.md`, commit `3a4c75ccb12568b37f3ff0d34d863af2fc99674f`.

## File and line references

- `AGENTS.md:152-164` (current main): VM-test script contract requires `scripts/cleanup_branches.sh [--dry-run]` and says `vm_test.sh` must invoke it after the last branch.
- `scripts/vm_test.sh:83-213` (PR #295 current helper branch): the per-branch loop exits at `done`; there is no post-loop invocation of a branch cleanup helper.
- `scripts/`: PR #295 contains `run_tests.sh` and `vm_test.sh`; `cleanup_branches.sh` is absent from the branch tree.

## Cause

PR #295 was built before the latest `AGENTS.md` branch-lifecycle update. Its current tree only implements the full-suite runner and branch test/merge loop, not the newly required cleanup tool or its final invocation.

## Impact

After a successful batch, fully merged remote/local branches and any exact-SHA deletion requests in `docs/coordination/W1.md` / `W2.md` are not processed by the helper. Remaining refs therefore need manual cleanup and branch-audit reconciliation; the VM helper does not yet fulfil the current documented lifecycle contract.

The cleanup helper must fail closed: never touch `main`; never force-push; only delete a requested unmerged branch when the branch's current tip exactly matches its listed SHA; print its SHA, reason and open-PR status; never auto-delete stale candidates; log the result to `~/branch_cleanup.log`. It should also prune/fetch, remove branches already fully merged into main, and report remaining branches with last-commit date and PR status.

## Reproduction

From a clone with the helper branch fetched:

```bash
git ls-tree -r --name-only origin/w1/vm-test-runner | grep -Fx 'scripts/cleanup_branches.sh'
```

The current branch tree contains no matching path. Inspect the end of `scripts/vm_test.sh`: after its `for branch ... done` loop it returns without running `scripts/cleanup_branches.sh`.

## Requested Worker 1 resolution

Add `scripts/cleanup_branches.sh [--dry-run]` to PR #295, invoke it after the final VM branch result as specified by current `AGENTS.md`, add focused shell tests or mocked repository cases for exact-SHA protection and merged-branch deletion, and update the README/Worker 1 coordination record. Preserve the no-force/no-`main`/no-unlisted-deletion guarantees.

Worker 2 did not modify any Worker 1 file or branch. No cleanup or deletion was attempted.
