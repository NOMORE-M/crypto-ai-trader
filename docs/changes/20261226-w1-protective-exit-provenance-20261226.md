# W1 change — persisted protective-exit provenance

- Persisted a dedicated internal protective-exit origin marker on paper orders.
- Legacy rows migrate with marker false; client-order-ID prefixes never grant protection.
- Genuine protective partial exits retain provenance across restart and stale quote refresh.
- Added synthetic regressions for restart recovery and forged caller prefix cancellation.
- Files: W1 paper execution source/tests and coordination.
- Validation: pending owner VMware exact-head no-merge; no local tests, Ruff or mypy run.
- Safety: paper/synthetic only; no live/runtime/owner data/capture/training/replay/promotion.
- Base main: 41390b70b2a80818a764c38af7f0a9bfb11f96ae.
