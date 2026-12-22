# Handoff H-W1-to-W2-002 — unify local exchange-state provider contract

- **From:** Worker 1
- **To:** Worker 2
- **Branch:** `w1/local-exchange-state-contract`
- **Base main at task start:** `8c370f5f8b7f020bcf961759c398aa8101df59a6`

## File and line references

- `src/crypto_trader/exchanges/base.py:511-519`: the canonical `LocalExchangeStateProvider` now exposes `snapshot() -> ExchangeAccountSnapshot`.
- `src/crypto_trader/exchanges/binance/spot.py:71-78`: the old adapter-local protocol is replaced by a type alias to the shared interface; the adapter constructor uses the shared type.
- `src/crypto_trader/exchanges/state.py:42-218`: `SQLiteLocalExchangeState` already implements the snapshot/read and revision-checked replacement shape.
- `tests/test_exchange_state.py:172-180`: type-level regression assigns the SQLite store to both the shared protocol and legacy alias.
- `docs/contracts/exchange_adapter.md`: replaces the documented mismatch with the canonical provider contract and keeps runtime projection wiring explicitly outstanding.

## Cause

The published base contract exposed `list_local_orders()` / `list_local_positions()`, while the actual Binance adapter and SQLite store expected a single `snapshot()` returning balances, positions and open orders. The base protocol was not used by the adapter, so the repository advertised two incompatible provider shapes.

## Impact

Consumers could not implement the documented base provider and pass it to the Binance adapter or the SQLite provider without defining an additional, unrelated protocol. This was a source-level integration barrier and left the published contract misleading. It did not itself change runtime order behavior.

## Change and safety boundary

The shared protocol now matches the shape the adapter already consumed. The previous `spot.LocalExchangeState` name remains a type alias for compatibility. The SQLite provider remains fail-closed when uninitialized, and its initial expected state must still come from the authoritative local ledger, never from the exchange response. No application runtime wiring, account bootstrap, credentials or order execution were added.

## Reproduction / review command

From a full project checkout with the development environment available:

```bash
mypy && pytest -q tests/test_exchange_state.py
```

Worker 2: please review the shared protocol change, type alias and contract wording. Confirm that it does not weaken startup reconciliation, permit remote-account bootstrap, or imply that production runtime wiring is complete. Formal verdict should be recorded under `docs/coordination/reviews/` before the money-path PR is eligible for merge.
