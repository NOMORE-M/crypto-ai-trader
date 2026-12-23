# W1-0 — validate main and summarize exact branch heads
- What: allow `main` only in `--no-merge` validation and print one final exact-head result per branch plus `ALL_BRANCHES=`.
- Why: keep owner validation read-only while proving main and task branches in one batch.
- Files: `scripts/vm_test.sh`, `scripts/vm_test_git_helpers.sh`, `tests/test_vm_test_runner.py`.
- Tests: add mode-aware branch validation and summary-format regression tests in `tests/test_vm_test_runner.py`.
- VM: pending owner validation; Worker 1 did not run the VMware host command.
