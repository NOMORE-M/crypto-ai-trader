# W2 change — Q_t first-baseline feature/data interface

- Froze a documentation-only 14-column proposal: seven ordered candle-derived values plus seven explicit missingness bits.
- Specified source, units, deterministic transforms/lookbacks, 21-bar contiguous 5m history, exact feature cutoff and actual forecast availability.
- Kept Q_t base/eligibility context outside learned inputs and kept four-state early forecasts separate from production full-horizon schema v2.
- Recorded H/τ identity, forecast/order timing, re-arm, split/calibration, false-alert budget and synthetic-only boundary cases.
- Named blockers: empty admitted historical cohort under #347, #94 evidence gate, live partial-candle validation, legacy 15-column/dynamic feature encoder, natural four-class support and separate quote/execution evidence.
- Files: `docs/research/20261226-w2-397-q-t-first-baseline-feature-interface.md`, `docs/coordination/W2.md`, `README.md`.
- Scope: design/specification and test planning only. No source/tests or behavior changed; existing code/tests were inspected, not run. No training, capture, backfill, replay, OOS, owner data or live activity.
