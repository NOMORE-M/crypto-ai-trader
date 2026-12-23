# W1-10 — extract paper order/fill reconciliation

- Extract order and fill consistency diagnostics from `SQLitePaperTradingStore.reconcile`.
- Preserve issue order, fill-derived daily PnL and realised-PnL accumulation.
- Add a characterization test pinning the exact diagnostic tuple for a corrupt order row.
- Extraction remains behaviour-preserving; no schema or ledger writes change.
- VMware exact-head validation: pending.
