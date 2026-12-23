# Worker 2 review — protective-monitor quote fail-safe

- **PR:** [#300](https://github.com/NOMORE-M/crypto-ai-trader/pull/300)
- **Branch:** `w1/protective-monitor-fail-safe`
- **Reviewed code/test head:** `df43c3c0e5a862025f58d4f5c7bf3d6a51ac3b90`
- **Production source review:** the implementation in `src/crypto_trader/trading_execution.py` is unchanged from the previously reviewed source-bearing commit `77dcc3795fd7fd84697bf27c298402052f88c0ad`.
- **Base:** `986fd839014b5fab6f40b895945603d0ffe4ce22`
- **Scope:** money-path implementation and regression-test review, including the two VMware-exposed fixture corrections.

## Findings checked

1. The consecutive quote-unavailable count is stored per exit plan in SQLite. The schema includes a zero default, the additive migration preserves existing rows, and the row mapper restores the count.
2. Both the first protective quote read and the post-trigger executable-quote recheck record stale/unavailable failures. A triggered exit is retained as deferred when its executable quote cannot be validated; the implementation does not substitute a prior or other-instrument quote.
3. The threshold is three consecutive failures. Counter increments, threshold-transition cancellation and order submission are serialized by the same order lock. New non-reduce-only submissions are rejected once any plan reaches the persisted threshold. Open-order processing checks the gate before advancing pending orders and cancels non-reduce-only orders; reduce-only exits are excluded from cancellation and the submission gate.
4. A fresh valid monitor pass resets the plan's failure streak. A successful trigger-detection read alone does not reset a streak when the subsequent executable-quote recheck fails.
5. All `assert` statements were removed from `src/crypto_trader/trading_execution.py`; the missing LIMIT price and incomplete trailing-state guards now raise explicit `PaperPortfolioError` exceptions.
6. The original VMware run found that the reduce-only test supplied an execution ticker override while leaving the underlying source stale. Worker 1 corrected this by refreshing the underlying source, and the next run confirmed the reduce-only order filled.
7. The latest VMware run then exposed a remaining assertion defect in that same test: its reduce-only order closes the entire one-unit position. `apply_fill` deletes a paper exit plan when the remaining position quantity is zero. Consequently, `protective_monitor_entries_halted(3)`, which queries persisted exit plans, correctly returns false after a full close. This is a test expectation problem, not evidence that the entry gate blocks reduce-only orders.

## Required regression-test correction

Change the test's manual reduce-only order to a partial close (for example, `quantity="0.5"`). Then assert:
- the reduce-only order fills the requested half quantity;
- the position and attached exit plan both remain at 0.5;
- `protective_monitor_entries_halted(3)` remains true after the fill.

This preserves an exit plan for the halt query to inspect and verifies that a reduce-only exit can execute while the monitor-specific halt remains latched. A separate full-close test already verifies that the exit plan is deleted when the position is fully closed.

## Validation boundary

The corrected PR #300 head `df43c3c0e5a862025f58d4f5c7bf3d6a51ac3b90` was run in owner VMware on Python 3.12.3. Ruff passed and strict mypy reported no issues in 21 source files. Pytest reported **655 passed, 1 failed, 1 skipped**, 82% total coverage. The sole failure was `test_monitor_entry_halt_does_not_block_reduce_only_exits` at its final post-fill halt assertion, for the reason described above. Therefore PR #300 is **not green** and must not be merged yet.

PR #299 at exact head `9146e8a3850bef006801e8c74595057f94c17998` passed its independent run: Ruff passed, strict mypy clean in 21 source files, **650 passed, 1 skipped, 0 failed**, 82% coverage. The optional skip was the read-only Binance public integration test.

No Binance-specific behaviour claim is introduced by this PR, so no Binance documentation recheck was applicable. No live order, authenticated endpoint, owner-local database, WAL/SHM, registry, model artifact, paper ledger, credentials or runtime setting was accessed or changed.

## Review disposition

The source implementation remains approved at source level, but the PR's required regression suite is not yet green. Changes are requested solely for the reduce-only test's post-fill expectation; the production source does not need to be changed for this finding. Re-run the exact final PR #300 head in VMware after the fixture correction.

VERDICT: CHANGES REQUESTED
