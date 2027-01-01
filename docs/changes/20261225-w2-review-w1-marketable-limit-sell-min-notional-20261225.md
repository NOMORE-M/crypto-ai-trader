# W2 review of W1 marketable LIMIT SELL minimum-notional regression
- Review merged W1 PR #395, which adds a SELL test expecting executable-price rather than submitted-LIMIT-price filtering.
- Finding: limit 100 × quantity 1 is below minimum 100.075; executable 100.10 does not make the LIMIT order valid.
- Confirmed remaining source paths in `submit_order()`, `_match_order()` and `process_open_orders()`.
- Binance official filter documentation and reopened issue #394 establish submitted LIMIT price × original quantity.
- Formal review: `docs/coordination/reviews/w1-marketable-limit-sell-min-notional-test-20261225.md`.
- Handoff: `docs/coordination/handoffs/H-W2-to-W1-010-limit-sell-regression-contract.md`.
- Files: W2 review, handoff, coordination, README W2 block and this change fragment.
- Validation: docs/source review only; no W2 Python tests, Ruff or mypy. Prior owner command passed main `ec68fba5a3bb00b727b703ff4f1444a15b8857d2` and PR #396 head `afb52c55d69ed523c2b38c745a02fab773a92896` on 25 Dec 2026 with `ALL_BRANCHES=PASS`; no suite totals were supplied.
- Synthetic paper-only review; no accounts, owner stores, market capture, training, replay, OOS or live activity.
