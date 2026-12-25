# H-W1-to-W2-012 — TOWNS runner hard-lock tests

- What/why/files: offline W2 regressions for the merged fail-closed evidence runner; tests, W2 coordination and README marker.
- Authorization: legacy environment flags and self-asserted ACCEPTED / APPROVED claims never authorize execution.
- Entry points: CLI, async runner, JSON loader, public candle fetch and output-directory helper reject before side effects.
- Side effects: tests trap path reads/resolution, adapter construction, directory creation, file writes and public requests.
- Evaluator: synthetic selected signals without positive spread or historical tick/lot increments remain unpriced; after-cost expectancy is withheld.
- Scope: temporary paths and mocked boundaries only; no runner execution, flags, manifests, external requests or owner data.
- VM 25 Dec 2026: previous exact head `37f9bc3f0df04c415a5d72ea85137f2bfd8d9cc0` passed Ruff and strict mypy; pytest collection failed (`ModuleNotFoundError: No module named 'scripts'`), so no tests ran. Fixed via repository-relative `importlib.util` loading and synchronized current main `c3f47fc6953b1ff5017780b2c40f0b5721d96ed0` as `ab62bc8a4135ef3e1b8d3e7a034040370a77f3f2`; exact-head rerun pending.
- Safety: issue #94 remains OPEN / NOT ACCEPTED; paper-only, live and training disabled.
