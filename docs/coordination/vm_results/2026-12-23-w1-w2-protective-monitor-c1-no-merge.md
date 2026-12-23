# VMware validation record — W1-2 protective monitor and W2 C1

- Date: 23 December 2026 (Sydney).
- Command: `bash scripts/vm_test.sh --no-merge w1/protective-monitor-fail-safe w2/c1-surge-only-decision-policy-20261223`.
- Runtime: Python 3.12.3.

## W1 — `w1/protective-monitor-fail-safe`

- Exact tested code/test head: `235bfd2ae54568ce41714130b768d7341c74dd03`.
- Ruff: passed (`All checks passed!`).
- Strict mypy: passed, no issues in 21 source files.
- Pytest: **656 passed, 1 skipped, 0 failed in 50.23s**.
- Total coverage: **82%**.
- Skip: `tests/test_market_intelligence.py:3170`, opt-in read-only Binance public integration (`BINANCE_PUBLIC_INTEGRATION=1`).
- This run includes the partial reduce-only regression correction: the half-size reduce-only order fills while the position/exit plan remain at 0.5 and the three-failure monitor halt remains latched.

## W2 — `w2/c1-surge-only-decision-policy-20261223`

- Exact tested head: `9146e8a3850bef006801e8c74595057f94c17998`.
- Ruff: passed (`All checks passed!`).
- Strict mypy: passed, no issues in 21 source files.
- Pytest: **650 passed, 1 skipped, 0 failed in 47.10s**.
- Total coverage: **82%**.
- Same optional read-only Binance public integration skip.

## Helper and cleanup

- Final status: `ALL_BRANCHES=PASS`.
- Cleanup mode: DRY-RUN. No branches deleted.
- Owner checkout remained on `main`; four protected untracked files remained unchanged: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py`, and `src/crypto_trader/trading_execution.py.backup`.
- No local databases, WAL/SHM files, settings, registry, model artifact or paper ledger were modified. No additional backup was created.

## Post-run merge gates

- After the run, Git fetch observed W1 remote tip `10fa4b50fe4c3e7e2fb73527010f12095f9d94f4`; that commit changes only the Worker 2 approval record, not W1 production source or tests. The current W1 tip remains review-approved and is GitHub-mergeable. The merge-mode helper must retest the exact current branch head before it merges.
- PR #299 is still open and GitHub currently reports `mergeable: false` because current main has changed files also touched by that PR. Worker 1 notified Worker 2; it is not included in the W1 merge command.
