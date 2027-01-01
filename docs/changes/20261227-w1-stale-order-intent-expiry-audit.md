# W1 stale BUY intent-expiry audit
- Corrects the source hypothesis: paper execution already has a configurable 24-hour generic order-age expiry.
- Confirms no warning-linked absolute expiry or separate intent-creation timestamp is persisted.
- Adds a fake-clock partial-fill characterization of a residual BUY filling after a synthetic opportunity deadline.
- Records the generic expiry's effect on trusted reduce-only protective SELL orders.
- Adds W1-to-W2 handoff H-W1-to-W2-018 for immutable forecast/intent/deadline provenance.
- No execution behavior, schema, settings, TIF or W2-owned files changed.
- No local Python, Ruff or mypy run is claimed; exact-head owner VMware validation remains required.
