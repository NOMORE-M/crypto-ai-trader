# W1-4 — live journal and hard order quantity
- Require an absolute, persistent journal file when Binance trading is explicitly enabled; read-only/test mode retains in-memory journals.
- Enforce a shared 1,000,000 base-unit per-order ceiling in paper execution and Binance Spot; callers may choose stricter caps only.
- Add `PAPER_TRADING_MAX_ORDER_QUANTITY` to environment and dashboard settings with validation.
- Cancel persisted oversized paper orders before market-data lookup or matching.
- Regression tests cover invalid live journal paths and oversized paper/adapter orders.
- Handoff H-W1-to-W2-004 requests the same cap in the independent risk manager before its reduce-only early return.
- VM: pending owner VMware validation; no local tests or live exchange calls were run by W1.