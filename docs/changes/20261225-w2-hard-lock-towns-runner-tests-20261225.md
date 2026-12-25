# H-W1-to-W2-012 — TOWNS runner hard-lock tests

- What/why/files: offline W2 regressions for the merged fail-closed evidence runner; tests, W2 coordination and README marker.
- Authorization: legacy environment flags and self-asserted ACCEPTED / APPROVED claims never authorize execution.
- Entry points: CLI, async runner, JSON loader, public candle fetch and output-directory helper reject before side effects.
- Side effects: tests trap path reads/resolution, adapter construction, directory creation, file writes and public requests.
- Evaluator: synthetic selected signals without positive spread or historical tick/lot increments remain unpriced; after-cost expectancy is withheld.
- Scope: temporary paths and mocked boundaries only; no runner execution, flags, manifests, external requests or owner data.
- VM 25 Dec 2026: previous exact head `97c9118b7e96a0eb90c375f68635e352805c61af` failed exit 2; supplied output showed only the final FAIL summary and did not identify the stage. Synchronized with latest main `6be23e831786f21da2a7fa22c59e1863b94ddf1a` as `3f61143b48ac34fe8a9265c54b8962d6d2f78e7e`; fresh exact-head run pending.
- Safety: issue #94 remains OPEN / NOT ACCEPTED; paper-only, live and training disabled.
