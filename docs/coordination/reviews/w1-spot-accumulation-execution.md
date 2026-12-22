# Worker 2 review — operator-defined Spot accumulation and scaled exits

- **PR:** [#294](https://github.com/NOMORE-M/crypto-ai-trader/pull/294)
- **Branch:** `w1/spot-accumulation-execution`
- **Reviewed current PR head:** `8e85a8d70ef349e79e83d0407ff49bb0f3f95d3d` (Worker 2 approval review `6463667984`; README-only descendant of the tested source/test tree)
- **Owner VMware full-suite tested branch head:** `0c6d8696aef4b57ee18cfbd115b63a06c21b9227` (current `trading_execution.py` blob `bf0bb4bdc9a35c271adb45d6e1f9d4844a7bb042`; current `test_spot_accumulation.py` blob `2837fad619ac5e9eee55edf5e0428c6e5eb62394`)
- **Underlying source/test commit before docs-only tip updates:** `166b1045613c0bfa969402373806b425be2ac663`
- **Exact-head relationship:** current `src/crypto_trader/trading_execution.py` and `tests/test_spot_accumulation.py` blobs on PR head `0c6d869...` are unchanged from the owner-tested source/test head. The later successor commits are documentation-only.

## Findings checked

1. Resting reduce-only take-profit limits no longer suppress static stop, trailing-stop or horizon protection checks.
2. A triggered protective exit cancels outstanding orders for the instrument, re-reads the current position, sizes the exit to the remaining residual, and uses a fresh executable quote. Missing executable quote is recorded as deferred with `executable_price=None`, not a guessed price from a stale or other-instrument quote.
3. The partial-fill regression covers a target filling 0.2 of 0.4 before a stop trigger. The residual position is 0.8; outstanding target orders are cancelled; the protective exit closes exactly the residual over repeated partial fills; the final position is zero and paper reconciliation is consistent.
4. The DCA/scale-out planner consumes caller-specified limit levels and fractions, rounds through instrument increments and enforces basic plan bounds. It does not infer a cycle low or establish profitability.

## Evidence and scope

The owner VMware full suite ran on Python 3.12.3 at exact branch head `0c6d8696aef4b57ee18cfbd115b63a06c21b9227`: Ruff passed; mypy passed in 20 source files; pytest 639 passed, 1 skipped; coverage 82%; command exit code 0. The current PR tip `8e85a8d70ef349e79e83d0407ff49bb0f3f95d3d` and its intermediate successors are README-only status updates. This is owner-supplied evidence, not a test run performed in this review session.

This is an operator-defined paper Spot execution contract. It is not a validated cycle-low detector, model-derived accumulation strategy, multi-cycle backtest or profitability claim. The owner merge-mode helper must still retest the exact current PR tip `8e85a8d70ef349e79e83d0407ff49bb0f3f95d3d` before merging. Hosted Actions jobs have failed with zero recorded steps and unavailable logs; the cause is not known. No live-readiness or live-trading approval is given.

VERDICT: APPROVED
