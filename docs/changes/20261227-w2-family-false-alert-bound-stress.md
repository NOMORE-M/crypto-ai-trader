# Change — W2 family false-alert stress (2026-12-27)

- Issue #495: synthetic Monte Carlo harness for EWT-1 / Q_t family rate bounds.
- Reproduces seeded 2,000 full-week bootstrap and Fano/Poisson maximum.
- Adds Poisson, Gamma-Poisson, negative-binomial, Markov and symbol-cluster DGPs.
- Deduplicates physical q_episode_id across all 28 cell-overlap patterns.
- Adds exact-Poisson / moving-block sensitivities; arbitrary dependence is NOT_EVALUABLE.
- Adds 30 tests and a 220-case CLI grid with 2k/10k draw sensitivity.
- Owner early screen: 35 passed; Markov coverage 85.2%, symbol-cluster 83.2%.
- No market data, market-rate estimates, threshold selection or production integration.
