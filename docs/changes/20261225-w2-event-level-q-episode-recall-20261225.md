# W2-11 event-level Q-episode recall

- What/why/files: group overlapping Q_t rows into physical events; evaluator, tests and contract only.
- Identity: SHA-256 q_episode_id is horizon/window independent; event_evaluation_id keys q_episode_id, H and tau_id.
- Re-arm: wait for all prior row/horizon outcomes, then twelve clean reset bars; unresolved paths block re-entry.
- Timing: credit only the earliest forecast.generated_at strictly before the canonical target and within τ.
- Denominator: B=0.1 false episodes per fully scanned eligible UTC day; empty cohort has no evaluable day.
- Tests: synthetic episode, re-arm, warning timing, τ boundary, full-scan and empty-cohort regressions.
- Scope: no production path, owner data, training, replay, OOS, promotion or live work.
- VM: `bec99d75fd48b58ac3cb1eb2d7df4fbf35e5062e` Ruff/mypy passed; pytest 705 passed / 3 failed / 1 skipped, 83%; expectations corrected; rerun pending.