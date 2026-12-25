# W2 early-surge design-contract corrections

- What: revise the merged Q_t early-surge design to the accepted research-lead contract.
- Why: prevent horizon-dependent event identity, premature episode re-arm and credit for forecasts unavailable before the event.
- Contract: τ_H=min(H/3,15m); natural-support four-state softmax; horizon-independent q_episode_id; latest-outcome-finalisation re-arm plus twelve reset bars.
- Timing: warning/lead uses forecast.generated_at; order submission is max(generated_at, next-future-candle open); pre-submission quotes cannot fill.
- Validation: pre-register B=0.1 false early-alert episodes per complete eligible-cohort UTC day; no quote-coverage floor selected.
- Files: early-surge design note, W2 coordination and README W2 status block.
- Tests: documentation-only; no Python behavior tests run or claimed.
- VM: pending exact-head owner no-merge validation.
- Safety: no production code, owner data, training, capture, replay, OOS evaluation, promotion or live work.
