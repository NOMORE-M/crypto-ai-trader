# W2-3 C6 — remove isolated cross-venue research
- Pre-change main: `5e6ffe3bdf297370d8b67e85d70e6b2af9efc396`.
- Caller search found no production imports outside the isolated identity/cross-venue package; callers were its own modules and four dedicated tests.
- Add a fixed single-venue characterization for surge labels, forecasts and LONG decisions before cleanup.
- Remove `asset_identity.py`, the three `cross_venue_*.py` modules, their four tests and four feature-specific docs.
- Move the local-first architecture and multi-strategy research notes to `docs/archive/`; keep short stubs at their old paths for existing links.
- No production surge, market feature, training, model, risk, execution or stored-data code is changed.
- Exact-head VMware validation: pending.
