# W1 #468 — protective quote monitor hardening
- Count fresh-but-bidless triggered SELL observations as unavailable quote failures.
- Preserve deferred protective triggers and reset only on a fresh positive executable bid.
- Retain the persisted three-observation halt; exclude reduce-only exits.
- Log outage, threshold and recovery transitions once per failure streak.
- Synthetic restart, no-mutation, halt and recovery regression added.
- Source matrix: docs/coordination/W1-468-protective-quote-monitor-audit.md
