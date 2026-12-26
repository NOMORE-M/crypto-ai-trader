# W1 #444 — quote-equivalent commission attribution
- **Model:** paper fees are a deterministic quote-asset-only assumption on BUY and SELL, not Binance commission parity.
- **SUPPORTED:** raw commissions remain grouped by native asset; quote-equivalent totals are available only when the full observed fee set is already quote-denominated.
- **APPROXIMATION:** Binance Spot normally charges the received asset (base on BUY, quote on SELL); optional BNB payment is account-dependent.
- **UNKNOWN:** base/third/mixed/empty-trade quote equivalents and missing commission amounts are never converted or silently set to zero.
- **Guards:** non-quote paper fill currencies fail reconciliation and dashboard P&L; incomplete payloads do not yield partial fee summaries.
- **Persistence:** quote-only simulated fee currency survives partial-fill SQLite restart; reconciliation audits tampering.
- **Tests:** synthetic Decimal fixtures cover quote/base/BNB, mixed/missing fees, partial payloads, BUY/SELL, restart and non-quote mutation detection.
- **Sources:** Binance Spot glossary and fee/BNB FAQs are linked in `docs/coordination/W1.md`.
- **Validation:** owner VM PASS on main `8f4f5fcf37d74b63c304e1b3b31d591d6fdd6b00` + W1 head `f52ee2c08ab7a66918e648748c9202c756337b78`; `ALL_BRANCHES=PASS`; merged `260348b3d5338f743e934062e9be22512d8d4fb6`. Hosted CI failures were pre-existing W2 Ruff errors and a history-check/AGENTS.md conflict; no local test/tool totals claimed.