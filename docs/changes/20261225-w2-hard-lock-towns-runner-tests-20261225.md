# H-W1-to-W2-012 — TOWNS runner hard-lock tests

- What/why/files: offline W2 regressions for the merged fail-closed evidence runner; tests, W2 coordination and README marker.
- Authorization: legacy environment flags and self-asserted ACCEPTED / APPROVED claims never authorize execution.
- Entry points: CLI, async runner, JSON loader, public candle fetch and output-directory helper reject before side effects.
- Side effects: tests trap path reads/resolution, adapter construction, directory creation, file writes and public requests.
- Evaluator: synthetic selected signals without positive spread or historical tick/lot increments remain unpriced; after-cost expectancy is withheld.
- Scope: temporary paths and mocked boundaries only; no runner execution, flags, manifests, external requests or owner data.
- VM 25 Dec 2026: corrected code/test head `7de6c02a432ca800f137fe6ff43bb6ce36bab4c3` passed Ruff, strict mypy (18 source files), and pytest 747 passed / 1 skipped / 0 failed; 83% coverage. Main `36207d053e64428b5b7ceb6306723e707e8d9e33` passed Ruff, strict mypy (18 source files), and pytest 738 passed / 1 skipped / 0 failed; 83% coverage. Earlier head `37f9bc3f0df04c415a5d72ea85137f2bfd8d9cc0` had a pytest collection error (`ModuleNotFoundError: No module named 'scripts'`); fixed with repository-relative `importlib.util` loading. This docs-only closeout is committed after the tested code/test head and requires an exact-head rerun before merge.
- Safety: issue #94 remains OPEN / NOT ACCEPTED; paper-only, live and training disabled.
