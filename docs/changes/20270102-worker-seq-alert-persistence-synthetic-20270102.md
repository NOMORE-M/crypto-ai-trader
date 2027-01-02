# SEQALERT-454-SYNTHETIC — synthetic persistence falsification

- Purpose: deterministic synthetic comparison only; no market or owner data.
- Reference: frozen single-bar first crossing; comparator: two-of-three of the latest three eligible completed bars.
- Both policies use the fixed synthetic fixture cutoff 0.80; it is not a production threshold or selected operating point.
- Exposure is one physical `q_episode_id` across the frozen 28 H/tau diagnostic views.
- Regressions cover isolated/alternating/persistent evidence, one-bar events, delayed availability, missing/stale/gap/censoring, re-arm, sparse/dense and clustered no-event days.
- Report retains full 30-day complete-scan denominator, false-episode counts/rates, event recall, missed/late events, conservative lead and paired delay.
- B=0.1/day is reported unchanged; statistical budget disposition remains NOT_EVALUABLE for synthetic-only evidence.
- No policy winner, threshold/calibration fit, CUSUM/e-process, production change or market-performance claim.
- Focused tests, Ruff, mypy, full pytest and exact-head VMware validation: NOT RUN; owner VM validation remains required.
