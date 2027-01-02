# SEQALERT-454-SYNTHETIC — synthetic persistence falsification

- Purpose: deterministic synthetic comparison only; no market or owner data.
- Reference: frozen single-bar first crossing; comparator: two of the latest three eligible completed bars.
- Both policies share the fixed fixture cutoff 0.80; this is not a production threshold or selected operating point.
- Family exposure is unique physical `q_episode_id` across the frozen 28 H/tau diagnostic views.
- Regressions cover spikes, alternating/persistent evidence, one-bar events, delayed availability, missing/gap/censoring, re-arm, sparse/dense events and clustered no-event days.
- Report includes per-scenario complete-day denominators, false-episode counts/rates, event recall, missed/late events, lead and paired detection delay.
- B=0.1/day is reported unchanged; statistical budget disposition remains NOT_EVALUABLE for synthetic-only evidence.
- No policy winner, threshold fit, calibration fit, CUSUM/e-process, production change or market-performance claim.
- Focused tests, Ruff, mypy, full pytest and exact-head VMware validation: pending owner checkout/VM run.
