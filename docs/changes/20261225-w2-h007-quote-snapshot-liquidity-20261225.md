# W2 H-007 quote-snapshot liquidity fix

- Finding: one receive-time quote snapshot could be counted more than once when simulated fill times differed.
- Cause: duplicate detection used both `received_at` and `simulated_fill_at`.
- Fix: reject repeated normalized UTC receive timestamps for the exact instrument/order.
- Regression: one 0.5-unit ask against a 1.0-unit BUY remains partial; the repeated observation at another fill time is rejected.
- Contract: document one-use-per-observation identity in the synthetic replay.
- Files: `surge_evaluation.py`, `test_surge_evaluation.py`, `model_signal.md`, W2 coordination and README.
- Validation: owner VMware no-merge run pending; no local test totals claimed.
- Safety: synthetic evaluator only; no production matcher, owner data, training or market replay changed.
