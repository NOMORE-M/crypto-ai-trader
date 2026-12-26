# W1 #469 — paper order lifecycle and reconciliation
- Add open BUY restart/resume and terminal fill replay/read-only reconciliation tests.
- Exercise inclusive submit/fill and ticker freshness/future-time boundaries.
- Exercise Binance timeout/503 query recovery and bounded transient read retry.
- Recheck Binance ticker freshness after multi-read preflight, before journal/POST.
- Audit: docs/coordination/W1-469-paper-order-lifecycle-audit.md
- W2 timestamp handoff: H-W1-to-W2-018-order-result-time-provenance.md