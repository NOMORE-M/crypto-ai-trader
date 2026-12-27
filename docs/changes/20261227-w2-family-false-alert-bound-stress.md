# Change — W2 family false-alert bound stress (2026-12-27)

- Issue #495: deterministic known-truth Monte Carlo harness for EWT-1 / Q_t family rate bounds.
- Reproduces the seeded 2,000 full-week bootstrap and Fano/Poisson maximum.
- Adds Poisson, Gamma-Poisson, negative-binomial, Markov-burst and symbol-cohort DGPs.
- Tests unique q_episode_id union across 28-cell overlap patterns.
- Adds moving-block and exact Poisson sensitivities; arbitrary dependence stays NOT_EVALUABLE.
- Adds 29 synthetic test functions, including a regression for sub-ULP Poisson means; VM suite emits a seeded screening report, pending execution.
- No market data, market-rate estimates, threshold selection or production integration.
