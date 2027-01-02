# AI team control-plane alignment

- What: reconciles repository instructions and landing-page status with the single-worker Git control plane.
- Why: removes retired worker-2, split-lane and stale LABEL-335 instructions from current paths.
- Files: AGENTS.md, README.md, docs/coordination/W1.md, W2.md, CONTINUE.md, VM_VALIDATION.md, docs/COORDINATION.md, scripts/vm_test.sh.
- Effect: W1/W2 ledgers become compatibility pointers; history remains in Git.
- Tests: one-line `vm_test.sh` usage text only; no shell behavior, Python behavior or runtime behavior changed. The generic exact-branch VMware command replaces a wrapper pinned to retired #521.
- VM: exact-head owner no-merge validation pending; do not merge until current AGENTS.md acceptance requirements are met.
