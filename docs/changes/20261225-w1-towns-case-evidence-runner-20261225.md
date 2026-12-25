# TOWNS reference-case runner
- Add a gated, read-only runner for a reviewed Binance Spot cohort; selected signals without executable spread/filter support suppress all performance metrics.
- Require EVIDENCE and issue #94 acceptance flags plus reviewed cohort/forecast manifests.
- Reuse the frozen surge evaluator; no training, model fitting, registry access or live path.
- Write public candles and summaries only under ignored data/research/towns-case/.
- Hand off offline tests to W2 because new test files outside W1's named test lane belong to W2.
- Files: scripts/evidence_run.sh, scripts/evidence_run.py, scripts/EVIDENCE_RUNNER.md, W1 coordination and one W1-to-W2 test handoff.
- Tests: not run locally in connector workspace; W2 offline test handoff pending; exact-head owner VMware validation required.
- Real-data replay not run; issue #94 remains OPEN / NOT ACCEPTED.
- Safety: no public request without both authorization flags.
