# W2-11 event-level Q-episode recall

- What: add stable full-grid Q episodes, per-H/τ event scoring and complete-day false-alert metrics.
- Why: overlapping Q_t rows describe one physical episode and must not inflate recall or alert counts.
- Identity: SHA-256 q_episode_id is horizon/window independent; event_evaluation_id is keyed by q_episode_id, H and tau_id.
- Re-arm: require latest finalisation across all prior rows/horizons, then twelve clean contiguous reset bars; unresolved outcomes block re-entry.
- Timing: credit only the earliest forecast.generated_at strictly before canonical target time and within τ.
- Denominator: B=0.1 false episodes per fully scanned eligible UTC day; empty cohort has no evaluable day.
- Tests: synthetic Q episode, re-arm, timing, window boundary, full-scan and empty-cohort regressions.
- Scope: evaluator/tests/contracts only; no production path, owner data, training, replay, OOS, promotion or live work.
- VM: pending exact-head owner no-merge validation.
