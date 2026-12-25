# W2 H-W1-to-W2-014 correction
- Remove the redundant `generated_at - features.as_of` bound on `maximum_inference_delay`.
- Keep measured injected-clock call duration, backward-clock, future-generated and separate feature-age checks.
- Keep runtime `inference_completed_at`, paper submission ordering and ModelForecast schema v2/event-time semantics.
- Replace false rejection with a regression: event-time offset 6s, feature age 10s, zero-duration call, default inference limit 5s.
- Files: W2 prediction source/test, model signal contract, W2 README/coordination.
- Validation: owner VMware exact-head `--no-merge` pending; no local pytest/Ruff/mypy claimed.
- Paper/synthetic only; no training, owner data, replay, OOS, testnet or live activity.
