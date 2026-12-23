# W2 surge evaluation harness
- **What:** add a deterministic, research-only sudden-surge evaluator with per-horizon, per-symbol, per-UTC-day and unseen-instrument summaries.
- **Why:** freeze the LOW-to-surge acceptance rules and measure entry timing, capture, giveback, adverse excursion, alert burden and costs without changing production decisions.
- **Files:** `src/crypto_trader/surge_evaluation.py`, `tests/test_surge_evaluation.py`, `docs/contracts/model_signal.md`.
- **Frozen protocol:** 12-bar quiet base, 1% maximum range, +5% event before -6% stop, one-third late-entry guard, eight production horizons, next-open entry and paper LONG protective exit.
- **Cost model:** Decimal price/lot rounding, feature-time positive spread, 5 bps slippage per side and 0.10% fee per side; missing spread or filters withhold net metrics.
- **Regression cases:** one winner/multiple quiet symbols, entry quality/capture/giveback, late refusal, same-candle collision, trailing sequencing, missing spread/filters, incomplete scans and horizons.
- **VMware validation:** first current-head run (head `5c484f37c2bb9aff3f1473513b5076c0483fe4f4`) passed Ruff but strict mypy found a nullable-entry subtraction; pytest was not reached. The explicit `effective_entry` guard is fixed in commit `12acd17836b432a0e597e17c127b330aef8be4c8`; exact-head retest pending.
- **Evidence:** no training, backfill, real-data replay, backtest or OOS metrics produced; issue #94 remains blocking.
- **Handoff:** W1 owns `scripts/evidence_run.sh towns-case`; see `H-W2-to-W1-005-towns-case-evidence-runner.md`.