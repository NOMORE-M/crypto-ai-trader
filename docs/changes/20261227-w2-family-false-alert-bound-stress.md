# Change — W2 family false-alert stress (2026-12-27)
- #495: synthetic EWT-1 harness reproduces seeded 2,000 full-week bootstrap and Fano upper.
- DGPs: Poisson, Gamma-Poisson, negative-binomial, Markov bursts and symbol/cohort shocks.
- Deduplicates physical q_episode_id across all 28 cell-overlap patterns.
- Compares exact-Poisson / moving-block sensitivities; arbitrary dependence is NOT_EVALUABLE.
- Adds 36 tests and a 220-scenario CLI grid with paired 2k/10k draw sensitivity.
- Owner code/test-head run: targeted Ruff/mypy passed; 36 tests passed; 220 × 250 simulations completed.
- Result: 37/220 coverage MC intervals below 95%; worst symbol-cluster coverage 50.4%,
  false pass 48.8%; EWT-1 remains PROVISIONAL.
- Exact final branch VM run remains pending; no market data, rate estimates, threshold selection or production integration.
