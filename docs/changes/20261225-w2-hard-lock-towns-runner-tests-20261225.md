# H-W1-to-W2-012 — TOWNS runner hard-lock tests

- What/why/files: offline W2 regressions for the merged fail-closed evidence runner; tests, W2 coordination and README marker.
- Authorization: legacy environment flags and self-asserted ACCEPTED / APPROVED claims never authorize execution.
- Entry points: CLI, async runner, JSON loader, public candle fetch and output-directory helper reject before side effects.
- Side effects: tests trap path reads/resolution, adapter construction, directory creation, file writes and public requests.
- Evaluator: synthetic selected signals without positive spread or historical tick/lot increments remain unpriced; after-cost expectancy is withheld.
- Scope: temporary paths and mocked boundaries only; no runner execution, flags, manifests, external requests or owner data.
- VM 25 Dec 2026: exact pre-sync head `044fd5acc7a77ea3da81f321fabf689e850048ea` passed Ruff, strict mypy (18 source files), and pytest 747 passed / 1 skipped / 0 failed; 83% coverage. Main `3fdb981176bbb632244a8cf196e34c6a8083121f` passed Ruff, strict mypy (18 files), and pytest 738 passed / 1 skipped; 83% coverage. The earlier `37f9bc3f0df04c415a5d72ea85137f2bfd8d9cc0` collection error (`ModuleNotFoundError: No module named 'scripts'`) was fixed with repository-relative `importlib.util` loading. Branch sync commit `d363907dcc9857d79f390899f23ee864541e201e` brings in current main `535830fe4b82daf197a1416c8abcacc314a39b91` (five intervening W1-coordination-only commits); exact post-sync validation remains the merge gate.
- Safety: issue #94 remains OPEN / NOT ACCEPTED; paper-only, live and training disabled.
