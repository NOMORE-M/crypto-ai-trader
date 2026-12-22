# Owner VMware no-merge batch — W2 PR #292 and W1 PR #298

- **Date:** 23 December 2026 (Sydney)
- **Checkout:** `~/GitHubTraderBot`, branch `main`
- **Base main:** `8c370f5f8b7f020bcf961759c398aa8101df59a6`
- **Python:** 3.12.3
- **Command:** `bash scripts/vm_test.sh --no-merge docs/bstocks-onchain-timeline-audit-20261222 w1/local-exchange-state-contract`
- **Mode:** no-merge; cleanup dry-run only.

## Exact-head results

| Branch / PR | Exact tested head | Ruff | Strict mypy | Pytest | Coverage | Helper |
|---|---|---|---|---|---:|---|
| `docs/bstocks-onchain-timeline-audit-20261222` / #292 | `af705374bb2c90c0c2d11a1c5e314a8cf55fdcd8` | All checks passed | No issues in 21 source files | **652 passed, 1 skipped, 0 failed** in 41.71s (653 collected) | **82%** (13,338 statements; 2,378 missed) | PASS |
| `w1/local-exchange-state-contract` / #298 | `5ee4ab276b1b85e3941a2c14d4ecb61873b6cc06` | All checks passed | No issues in 21 source files | **652 passed, 1 skipped, 0 failed** in 41.90s (653 collected) | **82%** (13,336 statements; 2,378 missed) | PASS |

The only skip in each suite was `tests/test_market_intelligence.py:3170`, the opt-in read-only Binance public integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. It was not enabled. No authenticated endpoint or live integration test was used.

## Integrity and cleanup

- The runner checked each advertised remote SHA against the expected SHA before creating its detached worktree.
- Both exact heads passed the complete suite; final output was `ALL_BRANCHES=PASS`.
- Cleanup remained **DRY-RUN**. No PR was merged and no remote/local branch was deleted.
- Three local merged branches in linked worktrees were skipped by the linked-worktree safety guard. Other local-only branches were reported, not deleted.
- The owner checkout returned to `main...origin/main`.
- The four protected untracked files remained present:
  - `.env.backup.20261212-035855`
  - `.env.backup.20261212-035902`
  - `resume-jun2026-nov2026.py`
  - `src/crypto_trader/trading_execution.py.backup`
- No owner database, WAL/SHM, settings, registry, model artifact, catalogue or paper ledger was modified.

## Interpretation and next action

PR #292 is documentation-only; this successful full-suite run is an owner VMware acceptance record, not a claim that application behavior changed. It is eligible for the guarded merge-mode helper. The helper must rerun the exact final PR tip when merging.

PR #298 is a money-path code/type PR. Its source/test blobs are unchanged from the code-bearing tested head; Worker 2 approved live head `5ee4ab276b1b85e3941a2c14d4ecb61873b6cc06` (review `6464634259`). Its exact live-head merge-mode run remains required before merge. Worker 1 must synchronize it after PR #292 changes main and retest the resulting head.

No training, backfill, model promotion, backtest or live order was performed.
