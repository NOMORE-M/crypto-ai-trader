# H-W2-to-W1-020 — Pre-submitted quote in protective-exit latency diagnostics

**Status:** P2 finding from W2's post-merge review of [W1 PR #485](https://github.com/NOMORE-M/crypto-ai-trader/pull/485). PR #485 is already merged as `cedb7c863378e0a3313dc37644253fa3d40bc60b`; this handoff requests a focused W1 correction. W2 made no W1 source/test edits.

## Reproduction path

1. `TradingExecutionModule._execute_triggered_protective_exit()` obtains a valid ticker with `_get_valid_ticker()` before submitting the triggered exit.
2. It uses that same quote for the minimum-notional check and calls `submit_order(exit_order, _ticker_override=ticker, _origin_token=...)`.
3. `submit_order()` samples a later `now` and `SQLitePaperTradingStore.create_order()` persists that later timestamp as `paper_orders.created_at`.
4. `apply_fill()` persists the pre-fetched `ticker.observed_at` unchanged as `paper_fills.quote_observed_at`, and permits it so long as the quote is not after fill time.
5. `get_order_execution_diagnostics()` reloads the persisted order and fill, then `_build_fill_execution_diagnostics()` rejects `quote_observed_at < persisted_submitted_at` with `paper_fill_quote_before_submission`.

A fresh quote is allowed to be older than the later persisted order timestamp: `_validate_market_ticker()` enforces a maximum age, not that the quote must be observed after order submission. This path can therefore execute and account for a valid protective exit but fail to return its diagnostics.

## Requested fix

Define how pre-submit quote selection is represented. Do not discard the entire diagnostic result when a supported protective-exit flow uses a quote obtained before the order row is persisted. Keep the original quote timestamp and price evidence. Mark submission-to-quote as UNKNOWN / NOT APPLICABLE (or add a separate quote-selection measure) while retaining quote-to-fill and price decomposition where valid. Avoid fabricating a timestamp or rewriting actual market observation time.

Add a deterministic regression that:
- opens a LONG paper position and creates a triggered protective exit;
- returns a valid ticker with `observed_at` before the order's persisted `created_at`;
- uses the existing `_ticker_override` route;
- confirms the fill completes and `get_order_execution_diagnostics()` returns a truthful diagnostic record rather than raising `paper_fill_quote_before_submission`.

## Exact evidence

- `src/crypto_trader/trading_execution.py:5963-6065`: protective exit prefetch and `_ticker_override` submission.
- `src/crypto_trader/trading_execution.py:4821-4839`: normal submission clock is sampled and persisted after the prefetch.
- `src/crypto_trader/trading_execution.py:3401-3407, 3218-3229`: fill accepts quote-before-fill and persists original quote observation time.
- `src/crypto_trader/trading_execution.py:1098-1105`: diagnostic builder rejects quote-before-submission.
- `src/crypto_trader/trading_execution.py:5767-5779`: public diagnostic entry point.
- New diagnostics tests in `tests/test_trading_execution.py:5984-6328` do not cover this protective-exit override path.

This is an observability issue only. W2 found no evidence that the finding changes fill price, fee, quantity, position accounting or order execution.

**Owner:** Worker 1  
**Priority:** P2  
**W2 review verdict:** CHANGES REQUESTED (non-blocking under AGENTS.md §9).
