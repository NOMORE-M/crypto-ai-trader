# W2 surge evaluation harness
- **What:** add a deterministic, research-only sudden-surge evaluator with per-horizon, per-symbol, per-UTC-day and unseen-instrument summaries.
- **Why:** freeze the LOW-to-surge acceptance rules and measure entry timing, capture, giveback, adverse excursion, alert burden and costs without changing production decisions.
- **Files:** `src/crypto_trader/surge_evaluation.py`, `tests/test_surge_evaluation.py`, `docs/contracts/model_signal.md`.
- **Frozen protocol:** 12-bar quiet base, 1% maximum range, +5% event before -6% stop, one-third late-entry guard, eight production horizons, next-open entry and paper LONG protective exit.
- **Cost model:** Decimal price/lot rounding, feature-time positive spread, 5 bps slippage per side and 0.10% fee per side; missing spread or filters withhold net metrics.
- **Regression cases:** one winner/multiple quiet symbols, entry quality/capture/giveback, late refusal, same-candle collision, trailing sequencing, missing spread/filters, incomplete scans and horizons.
- **VMware validation:** 23 Dec 2026, `bash scripts/vm_test.sh --no-merge main w2/surge-evaluation-harness-20261223`: main passed (Ruff/mypy; 636 passed, 1 skipped, 82%). #306 head `878c295` passed Ruff and strict mypy (22 files), then had 639 passed / 9 failed / 1 skipped, 82%; all nine shared one impossible synthetic candle (open 104, low 104.5). Corrected fixture low to 103.5 in commit `2bc90bf`; exact-head retest pending.
- **Evidence:** no training, backfill, real-data replay, backtest or OOS metrics produced; issue #94 remains blocking.
- **Handoff:** W1 owns `scripts/evidence_run.sh towns-case`; see `H-W2-to-W1-005-towns-case-evidence-runner.md`.