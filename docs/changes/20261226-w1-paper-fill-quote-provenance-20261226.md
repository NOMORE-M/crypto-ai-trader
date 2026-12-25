# W1 change — paper fill quote provenance

- Added nullable per-fill quote snapshot fields and additive SQLite migration; historical fills remain NULL.
- Atomic fill writes now persist the exact matcher ticker, BUY ask / SELL bid reference, fee rate and slippage basis points.
- Reject quote timestamps outside order submission through fill time before accounting mutation.
- Reads and reconciliation validate quote/reference consistency, timestamp ordering and saved cost assumptions.
- Synthetic regressions cover side-specific quotes, changing partial-fill snapshots, restart, legacy migration, both invalid timestamp boundaries and quote/fee provenance tampering.
- Paper/synthetic only; no owner-local ledger or runtime data accessed.
