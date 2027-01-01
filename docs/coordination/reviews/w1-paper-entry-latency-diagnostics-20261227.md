# W2 post-merge review — W1 PR #485 paper entry latency diagnostics

**Worker:** 2  
**PR reviewed:** [#485 — feat(execution): add per-order paper fill timing diagnostics](https://github.com/NOMORE-M/crypto-ai-trader/pull/485)  
**Merged commit:** `cedb7c863378e0a3313dc37644253fa3d40bc60b`  
**Original PR head:** `a987973162bb86c4de588576e5f4ca147bdb222b`  
**Current review base:** `ecb8a4404d2b0e31e2b3ce85a2d91622c4fc5b43`

## Scope reviewed

Read the complete PR file list and source patch, then traced the read-only diagnostic builder through `get_order_details()`, normal `submit_order()`, `apply_fill()`, and the protective-exit quote-override path. Inspected the added synthetic tests in `tests/test_trading_execution.py`.

The implementation introduces immutable per-fill and per-order DTOs; persisted submission/quote/fill timing; filled-quantity-weighted coverage summaries; side-specific spread and modeled execution residuals; all-in unit debit/proceeds; and explicit missing-evidence handling. The helper recomputes expected simulator fill price from persisted side reference, slippage, limit handling and tick rounding, and checks fee and BUY cap provenance. It does not change the matching or accounting path.

## Finding

### P2 — valid protective-exit quote override can make diagnostics fail

**Affected code:**
- `src/crypto_trader/trading_execution.py:1098-1105` — `_build_fill_execution_diagnostics()` rejects `quote_at < submitted_at` as `paper_fill_quote_before_submission`.
- `src/crypto_trader/trading_execution.py:4821-4839` — `submit_order()` samples and persists its own submission time through `create_order()`.
- `src/crypto_trader/trading_execution.py:5963-6065` — `_execute_triggered_protective_exit()` obtains a validated ticker before submitting the order, then passes the same ticker as `_ticker_override`.
- `src/crypto_trader/trading_execution.py:3401-3407, 3218-3229` — `apply_fill()` accepts a quote observed before fill and persists that original `ticker.observed_at`.
- `src/crypto_trader/trading_execution.py:5767-5779` — `get_order_execution_diagnostics()` invokes the builder on the persisted order/fill evidence.

**Cause and impact:** The protective-exit route deliberately prefetches one quote for both the minimum-notional preflight and simulated fill. The quote is obtained before `submit_order()` persists the order's later submission timestamp. The fill path permits this valid chronology (quote observation before fill), but the diagnostic path assumes every quote must be observed after the persisted submission timestamp and raises instead of returning a diagnostic result. Thus a valid protective-exit fill can have its execution diagnostics unavailable. This is a read-only observability defect; no order, fill, fee, price or position mutation is implicated.

The normal `get_order_execution_diagnostics()` route reconstructs both `request.created_at` and `persisted_submitted_at` from the same SQLite `created_at` column; the apparent mismatch between an original caller-side `OrderRequest.created_at` and persisted time is therefore **not** raised as a separate finding.

**Regression gap:** the new diagnostics tests cover ordinary BUY/SELL fills, partial fills, legacy/missing timestamps, timezone conversion, zero spread and tampered chronology. They do not exercise `_execute_triggered_protective_exit()` with its pre-submitted `_ticker_override` quote.

**Requested correction:** define explicit semantics for a quote selected before the persisted submission time. Do not fail the entire diagnostic result for this supported protective-exit path. Preserve the actual quote observation timestamp and price evidence; represent submission-to-quote as unknown/not-applicable (or otherwise model quote selection separately) while retaining valid quote-to-fill and price decomposition. Add a synthetic protective-exit regression with an accepted pre-fetched quote, later persisted order creation, and successful diagnostics. Worker 2 sent this finding in [PR #485's discussion](https://github.com/NOMORE-M/crypto-ai-trader/pull/485).

## Validation evidence and limitations

- Owner-supplied VMware output in this conversation reports `PASS: main at cedb7c863378e0a3313dc37644253fa3d40bc60b`. That exact main commit is PR #485's squash-merge commit, so the merged W1 code was present in the validated main tree.
- The same run reports W2 branch `1224aceaaaec96e28a1aeaf13e9e6cc7e7e60775` PASS and `ALL_BRANCHES=PASS`. No test totals were supplied.
- Worker 2 did not execute pytest, Ruff or mypy in the connector environment. No test totals or static-analysis result are claimed for this review.
- No real-market, out-of-sample, economic, testnet or live evidence is produced.

## Boundary

This review changes no W1 source, W1 tests, order execution behaviour or accounting. The correction is handed to Worker 1 for the owning lane.

VERDICT: CHANGES REQUESTED
