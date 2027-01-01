# Change — W2 false-alert stress (2026-12-27)
- #495: deterministic EWT-1 bootstrap/Fano harness (2,000 draws).
- Synthetic Poisson, overdispersed, Markov and symbol/cohort-clustered DGPs.
- Deduplicates unique physical `q_episode_id` across 28 overlapping cells.
- Exact-Poisson and moving-block sensitivities; arbitrary dependence NOT_EVALUABLE.
- 36 tests; 220 × 250 scenario grid; six paired 2k/10k sensitivities.
- Owner code/test head: Ruff/mypy passed; 36 tests; full grid completed.
- 95.04% pooled coverage; 37/220 scenario intervals under-cover.
- Worst cluster: 50.4% coverage, 48.8% false pass; EWT-1 PROVISIONAL.
- Exact final-head VM run pending; no market data, threshold selection or promotion.
