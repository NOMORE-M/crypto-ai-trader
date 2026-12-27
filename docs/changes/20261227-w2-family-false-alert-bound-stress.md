# Change — W2 family false-alert bound stress (2026-12-27)

- Issue #495: deterministic known-truth Monte Carlo harness for EWT-1 / Q_t family rate bounds.
- Reproduces the seeded 2,000 full-week bootstrap and Fano/Poisson maximum.
- Adds Poisson, Gamma-Poisson, negative-binomial, Markov-burst and symbol-cohort DGPs.
- Tests unique q_episode_id union across 28-cell overlap patterns.
- Adds moving-block and exact Poisson sensitivities; arbitrary dependence stays NOT_EVALUABLE.
- Adds 30 synthetic test functions and a CLI runner for the 220-case required grid plus paired 2k/10k draw sensitivity.
- Owner targeted Ruff/mypy passed and pytest reported 35 passed on the earlier 29-test-function head.
- Eight-scenario screen: EWT-1 coverage was 85.2% for Markov bursts and 83.2% for symbol clustering; family bound remains PROVISIONAL pending the full scenario grid.
- No market data, market-rate estimates, threshold selection or production integration.
