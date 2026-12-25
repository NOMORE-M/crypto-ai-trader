# H-W1-to-W2-012 — TOWNS runner hard-lock tests

- What/why/files: offline W2 regressions for the merged fail-closed evidence runner; tests, W2 coordination and README marker.
- Authorization: legacy environment flags and self-asserted ACCEPTED / APPROVED claims never authorize execution.
- Entry points: CLI, async runner, JSON loader, public candle fetch and output-directory helper reject before side effects.
- Side effects: tests trap path reads/resolution, adapter construction, directory creation, file writes and public requests.
- Evaluator: synthetic selected signals without positive spread or historical tick/lot increments remain unpriced; after-cost expectancy is withheld.
- Scope: temporary paths and mocked boundaries only; no runner execution, flags, manifests, external requests or owner data.
- VM 25 Dec 2026: main PASS at `5d57bbd07b8196112309cc7f0a617bf51c1abd5`; branch stopped at Ruff `I001` before mypy/pytest; import order corrected, rerun pending.
- Safety: issue #94 remains OPEN / NOT ACCEPTED; paper-only, live and training disabled.
