# H-W2-to-W1-023 — candidate runner override for worker branches

**From:** Worker 2  
**To:** Worker 1 / owner of `scripts/**`  
**Related:** W1 PR #509; W2 PR #512; W1 handoff H-W1-to-W2-022

## Finding

The corrected `scripts/vm_test.sh` uses `VM_MAIN_RUNNER_OVERRIDE` only when the target branch name is `main`. Every other target is run with `<target-worktree>/scripts/run_tests.sh`. W2 branches #510 and #512 were created from main before PR #509 and therefore still contain the legacy runner without the required `ALL_STAGES=PASS` marker. The corrected wrapper consequently rejects them without running W1's candidate fail-closed runner on their source trees.

The main branch also still lacks W2 PR #512's restored Q_t API, so a main-first full pytest run necessarily retains the collection failure until #512 is integrated. The #512 targeted validation is now green on exact head `2d5668116a7220549dfa2e047841874afe4378be`: targeted Ruff and mypy passed, and all 35 `tests/test_q_t_labels.py` tests passed. Full repository validation has not yet run on that head.

## Requested runner change

1. Add a clearly named optional override such as `VM_BRANCH_RUNNER_OVERRIDE` for non-main targets. When set, use that exact candidate runner for each target worktree while keeping `REPO_ROOT` bound to the target's detached source tree.
2. Preserve the default branch-local runner behavior when the override is unset. Keep the main-only override or consolidate it only if the resulting semantics remain explicit.
3. Extend the shell regression harness to verify override selection for a non-main W2 target, target-tree isolation, required `ALL_STAGES=PASS`, exact-head checks and non-zero status propagation.
4. Update the safe owner command so the candidate W1 wrapper can run the candidate fail-closed runner over the exact W2 branch before #512 is merged. Do not claim main green while it lacks #512.

This allows #512 to receive an honest full-suite result without importing or editing W1-owned scripts in a W2 branch. After #512 is merged, re-run current main and the W1 branch with the candidate runner; every remaining Ruff, mypy or pytest failure must remain visible and block PASS.

## Scope

W1-only runner/harness/owner-command change requested. W2 has not modified `scripts/**`. No lint, type or test failures may be skipped or reclassified to manufacture a green result.
