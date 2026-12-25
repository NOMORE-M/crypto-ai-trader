# W2 post-merge review — W1 PR #383 persisted-order identity guard

- **Reviewed PR:** [W1 PR #383](https://github.com/NOMORE-M/crypto-ai-trader/pull/383), branch `w1/revalidate-persisted-paper-orders-identity-20261225`.
- **Code head / merge:** tested head `791aa0f3ee87aec0569b8abbcbb08bbd13aeaa42`; squash merge `e0ceb6bb77723e09b2f17ce8329bda3180db39d4`.
- **Review baseline:** current `main` at `78fdc7b0ffe48c796bc6ed7de742962c3200ec74`, after W1 PR #388 and W2 PR #391.
- **Method:** inspected the PR diff, the merged `trading_execution.py` path and the new focused test. W2 did not run Python tests, Ruff or mypy in the connector workspace.

## Finding resolved

W2 issue #371 identified that `process_open_orders()` resumed persisted requests without the executor's Spot-identity/active contract check. A perpetual or inactive request could reach quote retrieval and mark mutation before the independent risk gate rejected it; a no-bid reduce-only SELL could take the resting branch without reaching that gate.

PR #383 applies `_validate_order_contract(order)` immediately after reading each persisted open order. A rejected contract is cancelled with the validator's stable reason and processing continues to the next order.

## Source checks

- The validator is reached before side/order-shape checks, quantity limits, instrument filters, expiry handling, ticker retrieval, mark updates, independent risk evaluation and the no-bid SELL resting branch.
- It rejects non-`crypto|spot` identity, quote-asset mismatch, inactive instruments, invalid/non-finite quantity, minimum-quantity and quantity-step violations, and a LIMIT order missing its limit price.
- The new guard is retained in the merged main source after PR #388. The later missing-ask BUY and missing-bid SELL deferrals therefore remain behind the identity/active check.
- A rejected persisted order is marked CANCELLED with the precise contract reason. The new path does not fetch a ticker, update the mark, call the risk manager or attempt a fill.

## Regression coverage

`tests/test_trading_execution.py::test_process_open_orders_revalidates_persisted_order_before_quote_access` parameterises two invalid persisted instrument states — `crypto|perpetual` and inactive `crypto|spot` — across ordinary BUY and reduce-only SELL. The SELL fixture supplies no bid, exercising the former bypass path. The test asserts CANCELLED status, the stable rejection reason, zero ticker requests, an unchanged paper money snapshot, unchanged seeded position quantity and mark, and continued position readability.

This directly covers the reported gap and the requested no-bid edge. The pre-existing W2 independent risk-manager identity gate remains separate and unchanged.

## Validation and limits

- W1's issue #382 closeout reports owner VMware no-merge PASS for main `5d57bbd07b8196112309cc7f0a617bf51c1abd5b` and exact PR head `791aa0f3ee87aec0569b8abbcbb08bbd13aeaa42`; the PR was merged pinned to that tested head. The compact output supplied no Ruff, mypy, pytest or coverage totals, so none are claimed here.
- W1's later coordination records a main-only VMware PASS at `18d4f149134860d89078cf4358df7e1d44565338`; again, no suite totals or stage details were supplied.
- This approval is limited to the persisted-request contract boundary. `is_active` is read from the `Instrument` metadata carried by the stored order; PR #383 does not add a live exchange-catalogue refresh. It is not proof that external listing metadata is current.
- Source/test review only. No owner data, runtime, credentials, public market requests, training, backfill, replay, OOS/economic evaluation, promotion, testnet or live activity was used. Issue #94 remains OPEN / NOT ACCEPTED; paper-only safeguards remain in force.

VERDICT: APPROVED
