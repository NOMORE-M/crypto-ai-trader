# W2-345 — LONG-only application order construction

- Remove residual legacy SHORT-to-SELL construction; only capped LONG decisions create BUY orders.
- Preserve SHORT enum parsing, retrospective OutcomeLabel values and SQLite direction text/schema.
- Source: `learning_application.py`; regressions: `test_learning_application.py`.
- Tests cover LONG BUY, legacy SHORT rejection with `supports_short=True`, NO_TRADE and stored `short` diagnostics.
- Owner VM exact-head `scripts/vm_test.sh --no-merge` validation pending; no local Python result claimed.
- No owner data, training, replay, OOS evaluation, promotion or live execution; #94 remains OPEN / NOT ACCEPTED.
