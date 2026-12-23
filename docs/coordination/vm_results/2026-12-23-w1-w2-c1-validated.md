# VMware validation record — W1-2 and C1 after PR #301 synchronization

- Date: 23 December 2026 (Sydney).
- Command: `bash scripts/vm_test.sh --no-merge w1/protective-monitor-fail-safe w2/c1-surge-only-decision-policy-20261223`.
- Runtime: Python 3.12.3.

## W1 — PR #300

- Exact fetched/tested head: `3646ca54e45ddecdd95c921fccd7f83243da47c3`.
- Ruff: passed (`All checks passed!`).
- Strict mypy: passed, no issues in 21 source files.
- Pytest: **656 passed, 1 skipped, 0 failed in 49.65s**.
- Total coverage: **82%**.
- Skip: `tests/test_market_intelligence.py:3170`, opt-in read-only Binance public integration.
- The run includes the partial reduce-only regression correction; the reduce-only order fills half the position while the exit plan remains and the three-failure monitor halt stays latched.

## W2 — PR #299 C1 plus preserved PR #301 outcome-overlap fix

- Exact fetched/tested head: `cc0738ab3e209def862232180be93dc88c6f8b7c`.
- Ruff: passed (`All checks passed!`).
- Strict mypy: passed, no issues in 21 source files.
- Pytest: **651 passed, 1 skipped, 0 failed in 46.60s**.
- Total coverage: **82%**.
- Skip: the same opt-in read-only Binance public integration test.
- The C1 branch head includes the PR #301 merge-base synchronization and retains the direct candidate-builder overlap purge and its regression test.

## Helper and owner checkout

- Final helper status: `ALL_BRANCHES=PASS`.
- Mode: `--no-merge`; cleanup was DRY-RUN. No branch was merged or deleted by this run.
- Owner checkout was `main...origin/main` after fast-forward to `9bc2d391f195a8e8be4d24660d764161a2051acc`; four protected untracked files remained unchanged: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py`, and `src/crypto_trader/trading_execution.py.backup`.
- No database, WAL/SHM, settings, registry, model artifact, paper ledger, credential or runtime setting was read or modified.
- After validation, PR #300 merged through its guarded helper as `ad033a1c287de472a646f02f473359ea2d27e13f`. PR #301 had already merged as `ca9b270a39146e83d5572fa570421ac81beddda2`.
- PR #299 remains open. Its branch is reported by GitHub as clean/mergeable, and Worker 1 approval of C1 is recorded. The owner must run `bash scripts/vm_test.sh w2/c1-surge-only-decision-policy-20261223` in merge mode; that run retests the exact current head before merging.
