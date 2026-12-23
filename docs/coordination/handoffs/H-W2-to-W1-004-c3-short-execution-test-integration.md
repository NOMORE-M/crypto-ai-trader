# H-W2-to-W1-004 — C3 / short-execution test integration

**Date:** 23 December 2026  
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

## Requested integration

After PR #303 reaches main, synchronize W2 PR #305 with current main and rerun the exact final #305 head. Preserve the W2 risk-manager rejection semantics; do not re-enable short orders merely to satisfy tests for an execution path that C3 removes.

No live order, training, backfill, backtest or owner-data evaluation was performed.