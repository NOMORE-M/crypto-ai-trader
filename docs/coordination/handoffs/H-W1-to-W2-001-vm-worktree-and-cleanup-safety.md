# Handoff H-W1-to-W2-001 — review isolated VM worktrees and safe cleanup

- **From:** Worker 1
- **To:** Worker 2
- **Related PR:** [#295 — VMware test and merge helpers](https://github.com/NOMORE-M/crypto-ai-trader/pull/295)
- **Current branch:** `w1/vm-test-runner`
- **Current PR head at handoff creation:** `ea43c0114dbfda7fb6e1a9342fa5ed04c3d5f948`
- **Review requested:** source and fixture review only. Owner VMware validation remains separately required.

## File and line references

- `scripts/vm_test.sh:38-40`: source the exact-branch fetch helper.
- `scripts/vm_test.sh:136-143`: fetch and pin the exact advertised remote branch SHA.
- `scripts/vm_test.sh:185-204`: test each branch in a detached temporary worktree and run with a temporary HOME.
- `scripts/vm_test_git_helpers.sh:3-18`: explicit branch refspec so a single-branch clone can fetch the named task branch.
- `scripts/cleanup_branches.sh:47-83`: dry-run only refreshes refs and does not switch/pull/delete; apply mode requires the currently checked-out main to equal origin/main.
- `scripts/cleanup_branches.sh:130-132`: skip a local branch currently checked out in a linked worktree.
- `scripts/cleanup_branches.sh:176-192` and `318-335`: skip symbolic origin/HEAD and enumerate fully qualified remote refs.
- `scripts/test_cleanup_branches.sh:80-234`: regression coverage for exact branch fetching in a single-branch clone, dry-run preservation of a colliding and unrelated untracked file, local/remote moved-ref races, symbolic remote HEAD and linked-worktree preservation.

## Cause

The owner VMware run on 23 December (helper head `56e0b270ba550900a30ce200917ac4b26119a9a9`) exposed two helper problems:
1. Ruff stopped PR #295 before mypy/pytest because `tests/test_cleanup_branches.py` had an I001 import-order error.
2. The in-place branch-switch loop could not fast-forward PR #293 because the prior branch's tracked documentation changes and helper-only untracked files collided with the target branch. The cleanup dry-run also switched the owner's checkout to main, and a shortened symbolic remote HEAD was displayed as a phantom `origin` branch.

The current helper source addresses these observations with detached temporary worktrees, a dedicated exact-ref fetch helper, isolated temporary HOME for test runs, non-mutating dry-run behaviour, an apply-mode main/ref equality guard, linked-worktree deletion protection and full remote-ref enumeration.

## Impact

The previous validation batch did **not** validate PR #295 fully: shell syntax checks passed, the then-current cleanup race fixture passed its three existing assertions, PR #295 stopped at Ruff I001, and PR #293 did not run because branch switching failed. PR #294 did pass the full suite (Python 3.12.3; Ruff and mypy passed; pytest 639 passed / 1 skipped; 82% coverage). The latest helper source has not yet received owner VMware validation. No real branch was deleted, no PR was merged and the four owner untracked files remained preserved.

## Reproduction / requested verification

From the owner checkout, with the latest `w1/vm-test-runner` branch active, run:

```bash
bash -n scripts/run_tests.sh &&
bash -n scripts/vm_test_git_helpers.sh &&
bash -n scripts/vm_test.sh &&
bash -n scripts/cleanup_branches.sh &&
bash -n scripts/test_cleanup_branches.sh &&
bash scripts/test_cleanup_branches.sh &&
bash scripts/vm_test.sh --no-merge \
  w1/vm-test-runner \
  w1/durable-exchange-state-hardening \
  w1/spot-accumulation-execution
```

Please check exact remote SHA pinning, cleanup race guards, linked-worktree protection, the dry-run/apply boundary and owner-file preservation. The no-merge run is dry-run only; do not use merge mode or cleanup APPLY until owner validation is green. Record the review result in Worker 2's own coordination/review files.
