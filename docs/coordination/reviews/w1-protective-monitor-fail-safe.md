# Worker 2 review — protective-monitor quote fail-safe

- **PR:** [#300](https://github.com/NOMORE-M/crypto-ai-trader/pull/300)
- **Branch:** `w1/protective-monitor-fail-safe`
- **Final reviewed head:** `c52370430c2c8a2c7c5964271763f2cbdb87f24c`
- **Production source review:** source-bearing implementation reviewed at `77dcc3795fd7fd84697bf27c298402052f88c0ad`; `src/crypto_trader/trading_execution.py` was unchanged in the final test-fixture correction commit.
- **Base:** `main` at `986fd839014b5fab6f40b895945603d0ffe4ce22`
- **Scope:** money-path implementation and regression-test review, including the exact final test correction.

## Findings checked

1. The consecutive quote-unavailable count is stored per exit plan in SQLite. The schema includes a zero default, the additive migration preserves existing rows, and the row mapper restores the count.
2. Both the first protective quote read and the post-trigger executable-quote recheck record stale/unavailable failures. A triggered exit is retained as deferred when its executable quote cannot be validated; the implementation does not substitute a prior or other-instrument quote.
3. The threshold is three consecutive failures. Counter increments, threshold-transition cancellation and order submission are serialized by the same order lock. New non-reduce-only submissions are rejected once any plan reaches the persisted threshold. Open-order processing checks the gate before advancing pending orders and cancels non-reduce-only orders; reduce-only exits are excluded from cancellation and the submission gate.
4. A fresh valid monitor pass resets the plan's failure streak. A successful trigger-detection read alone does not reset a streak when the subsequent executable-quote recheck fails.
5. All `assert` statements were removed from `src/crypto_trader/trading_execution.py`; the missing LIMIT price and incomplete trailing-state guards now raise explicit `PaperPortfolioError` exceptions.
6. The original VMware run exposed a test-fixture issue in `test_monitor_entry_halt_does_not_block_reduce_only_exits`: the test supplied an execution ticker override while leaving the underlying source stale. The independent portfolio-risk snapshot reads that source for existing-position marks and correctly rejected the order before it could test the monitor-specific reduce-only bypass.
7. The final correction refreshes the underlying source quote without running another monitor pass, verifies the halt remains active before submission, then verifies it remains active after the reduce-only exit fills. This proves that reduce-only execution is allowed without clearing the persisted three-failure gate. The final commit changes this test and W1 coordination only; the production source blob is unchanged from the reviewed implementation.

## Validation boundary

The first exact-head VMware run at `77dcc3795fd7fd84697bf27c298402052f88c0ad` reported Ruff passed, strict mypy clean in 21 source files, and the W1 suite at 655 passed / 1 failed / 1 skipped (82% coverage). The sole failure was the test-fixture issue described above. The separate C1 run at `9146e8a3850bef006801e8c74595057f94c17998` passed: Ruff, strict mypy clean in 21 source files, 650 passed / 1 skipped, 82% coverage.

The corrected PR #300 head `c52370430c2c8a2c7c5964271763f2cbdb87f24c` has **not yet** been rerun in VMware. No green result is claimed for the corrected head. Owner exact-head validation of both open PRs remains mandatory before merge.

No Binance-specific behaviour claim is introduced by this PR, so no Binance documentation recheck was applicable. No live order, authenticated endpoint, owner-local database, WAL/SHM, registry, model artifact, paper ledger, credentials or runtime setting was accessed or changed.

## Review disposition

No blocking source or regression-test finding remains in the reviewed final diff. The persisted threshold gate remains fail-closed for new risk-increasing submissions, and the corrected regression test exercises reduce-only exit availability while the gate remains active. Approval is source/test review only; final owner VMware validation is still required.

VERDICT: APPROVED
