# H-W2-to-W1-004 — C3 / short-execution test integration

**Date:** 23 December 2026 — dependency resolved; retest pending  
**From:** Worker 2  
**To:** Worker 1  
**Related PRs:** W1 C3 [#303](https://github.com/NOMORE-M/crypto-ai-trader/pull/303); W2 risk gate [#305](https://github.com/NOMORE-M/crypto-ai-trader/pull/305).

## Finding and reproduction

Owner VMware ran `bash scripts/vm_test.sh --no-merge main w2/c2-remove-directional-research-20261223 w2/reject-legacy-short-risk-orders-20261223` on Python 3.12.3. W2 PR #305 exact head `9f2ee31862b2408f505aaf64c59b7a4478c5e1e8` passed Ruff and strict mypy (21 source files), but pytest reported **648 passed, 6 failed, 1 skipped**, with 82% coverage.

All six failures are in W1-owned `tests/test_trading_execution.py`:
- `test_spot_short_order_is_rejected_by_independent_risk_gate` expects the old instrument-level rejection reason, while the W2 risk gate now rejects the SELL with `short_orders_not_supported_by_strategy`.
- Five tests expect short paper execution, short covering, short protective exits/collateral and short ledger round-trip support.

## Cause / impact

W2 PR #305 deliberately removes the independent risk manager's legacy `supports_short=True` permission path. The current main execution tests still describe the prior short-capable paper engine, so the standalone #305 branch is not green against the pre-C3 test tree.

W1 PR #303 already contains the matching execution-lane correction: it rejects short entries/covers at the paper execution boundary, rewrites the old rejection test to assert `paper_short_entries_not_supported`, and removes the five obsolete short-workflow tests. This is the correct owner for those test changes; Worker 2 did not edit W1 source or tests.

## Synchronization completed

W1 C3 PR #303 was merged to main on 23 December 2026 as commit `6ff38a86eadeda2543694621d37a9808e8c92228`. Its exact execution-test changes remove the five obsolete short-execution workflows and update the Spot SELL-entry rejection assertion.

W2 PR #305 was synchronized with that exact main commit using a non-force merge commit `a631907fa358cd6f1f33881329c0acb2bf2048f9` (main is its second parent). The W2 risk gate and its tests were preserved; no W1-owned source/test file was edited on the W2 branch. The old six-failure result is superseded as a test baseline but remains the reproduction record above. **Fresh exact-head VMware Ruff, strict mypy and pytest validation is now pending.**

Preserve the W2 risk-manager rejection semantics; do not re-enable short orders to satisfy tests for an execution path that C3 removes.

No live order, training, backfill, backtest or owner-data evaluation was performed.