# H-W1-to-W2-012 — TOWNS runner hard-lock tests

- What/why/files: offline W2 regressions for the merged fail-closed evidence runner; tests, W2 coordination and README marker.
- Authorization: legacy environment flags and self-asserted ACCEPTED / APPROVED claims never authorize execution.
- Entry points: CLI, async runner, JSON loader, public candle fetch and output-directory helper reject before side effects.
- Side effects: tests trap path reads/resolution, adapter construction, directory creation, file writes and public requests.
- Evaluator: synthetic selected signals without positive spread or historical tick/lot increments remain unpriced; after-cost expectancy is withheld.
- Scope: temporary paths and mocked boundaries only; no runner execution, flags, manifests, external requests or owner data.
- VM 25 Dec 2026: previous exact head `07da0b70025d57d9becddde4543fbef3b2935353` failed exit 2; supplied log excerpt did not identify the failing stage. Synchronized with main `18d4f149134860d89078cf4358df7e1d44565338` as `2172692c472e6d0f3920d802ef63bee6942ba362`; fresh exact-head run pending.
- Safety: issue #94 remains OPEN / NOT ACCEPTED; paper-only, live and training disabled.
