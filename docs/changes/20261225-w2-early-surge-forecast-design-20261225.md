# W2 early-surge forecast design

- What: propose a Q_t-conditional four-state early-event model, fixed-window comparison, event-level metrics, calibration, purging and execution-feasibility boundary for issue #344.
- Why: full-horizon surge probability does not estimate when a surge occurs; bStocks are excluded and the current admitted historical cohort is empty.
- Files: `docs/research/2026-12-25_w2-344_early-surge-forecast-design.md`, README W2 status block, `docs/coordination/W2.md`.
- Tests: design-only; no Python behavior tests run or claimed.
- Safety: no owner data, code, labels, features, model artifacts, training, capture, replay, OOS or live activity.
- VM: pending exact-head owner no-merge validation.
