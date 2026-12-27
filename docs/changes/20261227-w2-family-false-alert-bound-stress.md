# Change — W2 family false-alert stress (2026-12-27)

- Issue #495: synthetic Monte Carlo harness for EWT-1 / Q_t family rate bounds.
- Reproduces seeded 2,000 full-week bootstrap and Fano/Poisson maximum.
- Adds Poisson, Gamma-Poisson, negative-binomial, Markov and symbol-cluster DGPs.
- Deduplicates physical q_episode_id across all 28 cell-overlap patterns.
- Adds exact-Poisson / moving-block sensitivities; arbitrary dependence is NOT_EVALUABLE.
- Adds 30 tests and a 220-case CLI grid with 2k/10k draw sensitivity.
- Owner final head: targeted Ruff/mypy passed; 36 tests passed; 220 scenarios × 250 replications completed.
- Full grid: 37/220 coverage MC intervals ended below 95%; worst symbol-cluster coverage 50.4%, false pass 48.8%. EWT-1 stays PROVISIONAL.
- No market data, market-rate estimates, threshold selection or production integration.
