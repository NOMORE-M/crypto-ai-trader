# SEQALERT-454-SYNTHETIC — synthetic persistence falsification
- Purpose: deterministic synthetic comparison only; no market or owner data.
- Reference: frozen first crossing vs two-of-three using a complete three-bar eligible window.
- Fixture cutoff 0.80 is synthetic-only, not a production or selected operating threshold.
- 28 H/tau diagnostic views deduplicate to one first alert per physical `q_episode_id`.
- Regressions cover spikes, alternating/persistent evidence, one-bar events, delayed availability, invalid support, censoring, re-arm, sparse/dense and clustered days.
- Reports retain 30 complete UTC days, full episode denominators, lead/delay, false counts/rates and NOT_EVALUABLE support.
- B=0.1/day remains unchanged; synthetic budget disposition is NOT_EVALUABLE.
- No policy winner, CUSUM/e-process, threshold/calibration fit, production change or market-performance claim.
- Focused tests, Ruff, mypy, full pytest and exact-head VMware validation: NOT RUN; pending owner VM.
