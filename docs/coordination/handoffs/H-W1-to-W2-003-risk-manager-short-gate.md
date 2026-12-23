# Handoff H-W1-to-W2-003 — remove risk-manager short permission branches

Date: 23 December 2026 (Sydney)
Source baseline: `fc62ce9b8cde760c2cb23a9d9daa1b9dcb0d23e5`

## Finding

C3 removes executable SHORT support from Worker 1's paper execution and Binance Spot adapter paths. The independent risk manager remains a cross-lane dependency in `src/crypto_trader/ai_prediction_decision.py`:

- The SELL assessment branch around lines 582–590 rejects only when `supports_short` is false. A legacy `supports_short=True` value therefore still bypasses this gate.
- The reduce-only negative-position branch around lines 655–671 permits BUY-to-cover when the same field is true.
- C1 established upward-surge LONG-only proposals, but these order-risk branches still contain a separate short-capable path. They are not touched by the Worker 1 C3 PR because that module and its tests are Worker 2-owned.

## Requested Worker 2 action

Remove the `supports_short` permission branches from the risk manager. Explicitly reject non-reduce-only SELL orders and prevent new management of legacy negative positions, without removing the `Instrument.supports_short` compatibility field or changing stored-row readers. Add Worker 2 tests showing that setting the legacy flag to true cannot authorize a new SELL or BUY-to-cover order. Keep the LONG Spot reduce-only SELL path unchanged.

## Safety / ownership

Worker 1 leaves `ai_prediction_decision.py`, `foundation.py` and Worker 2 tests untouched. This handoff identifies a cross-lane dependency; it does not authorize edits to Worker 2 files.
