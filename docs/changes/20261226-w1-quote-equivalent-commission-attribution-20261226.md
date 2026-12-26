# W1 #444 — quote-equivalent commission attribution
- **Model:** paper fees are a deterministic quote-asset-only assumption on BUY and SELL, not Binance commission parity.
- **SUPPORTED:** raw commissions remain grouped by native asset; quote-equivalent totals are available only when the full observed fee set is already quote-denominated.
- **APPROXIMATION:** Binance Spot normally charges the received asset (base on BUY, quote on SELL); optional BNB payment is account-dependent.
- **UNKNOWN:** base/third/mixed/empty-trade quote equivalents and missing commission amounts are never converted or silently set to zero.
- **Guards:** non-quote paper fill currencies fail reconciliation and dashboard P&L; incomplete payloads do not yield partial fee summaries.
- **Persistence:** quote-only simulated fee currency survives partial-fill SQLite restart; reconciliation audits tampering.
- **Tests:** synthetic Decimal fixtures cover quote/base/BNB, mixed/missing fees, partial payloads, BUY/SELL, restart and non-quote mutation detection.
- **Sources:** Binance Spot glossary and fee/BNB FAQs are linked in `docs/coordination/W1.md`.
- **Validation:** authored only; exact-head owner VMware no-merge gate pending; no local pytest/Ruff/mypy result claimed.