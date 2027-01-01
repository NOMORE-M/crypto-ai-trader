# W2 review — missing-ask BUY LIMIT min-notional bypass
- Review W1 PR #400's submitted-price LIMIT correction.
- Finding: the BUY/no-ask early return in `submit_order()` bypasses the new LIMIT order-notional preflight.
- Since matcher/resume min-notional checks now apply only to MARKET, an invalid LIMIT BUY can rest and later fill.
- Add under-minimum and valid deferred LIMIT BUY cases with `ask_price=None`.
- Formal handoff: `docs/coordination/handoffs/H-W2-to-W1-011-limit-buy-no-ask-preflight.md`.
- Review comment posted on PR #400 (review id `6507767789`); W2 did not edit W1 code/tests.
- Validation: source/test review only; no W2 tests, Ruff or mypy. Owner VM PR #400 result remains pending.
- Paper-only; no owner data, training, replay, testnet or live activity.
