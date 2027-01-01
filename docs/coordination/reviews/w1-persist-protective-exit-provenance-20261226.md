# W2 post-merge review — W1 persisted protective-exit provenance

**PR:** [#408](https://github.com/NOMORE-M/crypto-ai-trader/pull/408)
**Branch:** w1/persist-protective-exit-provenance-20261226
**Reviewed source:** merge commit 7981e37d499d353c2b946af7f0a9bfb11f96ae (PR head b509fa7e97aa9defe88c4b31da9c5abd879d947b).
**Owner VM evidence:** W1 coordination records exact-head --no-merge PASS for base 41390b70b2a80818a764c38af7f0a9bfb11f96ae and PR head b509fa7e97aa9defe88c4b31da9c5abd879d947b, ALL_BRANCHES=PASS. No suite totals were supplied. W2 did not rerun tests.

## Review

- src/crypto_trader/trading_execution.py:56 defines a module-local identity token. The paper-order store and submit_order() both check token identity and constrain marked requests to reduce-only MARKET SELLs (lines 1266-1290 and 3223-3255). The sole production callsite in this change supplies it from _execute_triggered_protective_exit() (line 4395).
- The new paper_orders.is_protective_exit column is additive and NOT NULL DEFAULT 0; the migration leaves legacy rows untrusted rather than inferring provenance from caller-controlled IDs (lines 1181-1191). get_order_details() hydrates the persisted value (line 1364).
- Fill accounting now consumes a protective-plan tranche only when the persisted marker is true (lines 2013-2040 and 2254). Open-order quote-failure recovery also consults the persisted marker and retains the reduce-only MARKET SELL shape check (lines 3841-3850). The reviewed paths no longer trust the client-order-ID prefix for protective provenance.
- The idempotency check compares provenance as well as the order payload, preventing the same client order ID from being retried with different protective provenance (lines 1290-1300).
- Regressions cover restart durability of a genuine partial protective exit, cancellation of a caller-created protect-prefixed SELL on stale quote, and no protective-plan tranche consumption for that forged prefix (tests/test_trading_execution.py:463-638). Existing additive migration coverage includes the new column.

## Scope and limitations

The review is limited to the paper execution ledger and synthetic regressions. Legacy rows intentionally migrate with is_protective_exit=false; the code does not infer whether an old prefix-named order was genuinely created by the monitor. The module-local object token is an in-process capability convention, not a security boundary against arbitrary Python code already executing inside the process. This approval does not establish authenticated exchange integration, live readiness, or authorization.

**Findings:** none requiring correction.

VERDICT: APPROVED
