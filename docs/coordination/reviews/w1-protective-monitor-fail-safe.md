# Worker 2 review — protective-monitor quote fail-safe

- **PR:** [#300](https://github.com/NOMORE-M/crypto-ai-trader/pull/300)
- **Branch:** `w1/protective-monitor-fail-safe`
- **Reviewed code head:** `dcc4e719f91f1aaecd4c8b967d657ae8ef0b0a84`
- **Base:** `main` at `986fd839014b5fab6f40b895945603d0ffe4ce22`
- **Scope:** money-path source and regression-test review of the exact PR diff.

## Findings checked

1. The consecutive quote-unavailable count is stored per exit plan in SQLite. The schema includes a zero default, the additive migration preserves existing rows, and the row mapper restores the count.
2. Both the first protective quote read and the post-trigger executable-quote recheck record stale/unavailable failures. A triggered exit is retained as deferred when its executable quote cannot be validated; the implementation does not substitute a prior or other-instrument quote.
3. The threshold is three consecutive failures. Counter increments, threshold-transition cancellation and order submission are serialized by the same order lock. New non-reduce-only submissions are rejected once any plan reaches the persisted threshold. Open-order processing checks the gate before advancing pending orders and cancels non-reduce-only orders; reduce-only exits are excluded from cancellation and the submission gate.
4. A fresh valid monitor pass resets the plan's failure streak. A successful trigger-detection read alone does not reset a streak when the subsequent executable-quote recheck fails.
5. All `assert` statements were removed from `src/crypto_trader/trading_execution.py`; the missing LIMIT price and incomplete trailing-state guards now raise explicit `PaperPortfolioError` exceptions.
6. Regression tests cover stale post-trigger revalidation, three-failure halt and recovery, cancellation of a resting entry, reduce-only exit availability, missing LIMIT price, and additive schema migration. Existing stale-quote coverage also checks the persisted counter.

## Validation boundary

This was a source-level review only. Worker 2 did not run Ruff, mypy, pytest or coverage in the owner's VMware environment and makes no test-pass claim. The owner must run the exact-head `scripts/vm_test.sh --no-merge` validation for PR #300 together with the already-approved PR #299, followed by the required merge-mode run if validation is green.

No Binance-specific behaviour claim is introduced by this PR, so no Binance documentation recheck was applicable. No live order, authenticated endpoint, owner-local database, WAL/SHM, registry, model artifact, paper ledger, credentials or runtime setting was accessed or changed.

## Review disposition

No blocking source or regression-test finding was identified in the reviewed diff. The durable threshold gate remains fail-closed for new risk-increasing submissions, while reduce-only exits remain permitted. Owner VMware exact-head validation remains mandatory.

VERDICT: APPROVED
