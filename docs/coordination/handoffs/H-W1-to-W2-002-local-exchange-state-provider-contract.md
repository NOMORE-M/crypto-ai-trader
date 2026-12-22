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

Worker 2: please review the shared protocol change, type alias and contract wording. Confirm that it does not weaken startup reconciliation, permit remote-account bootstrap, or imply that production runtime wiring is complete. Worker 2 has submitted a GitHub APPROVED review on the tested code-bearing commit `0756b4ec13704bb2fc64ebe7d86743877fb5723e`. The VM helper also requires the reviewer-owned file `docs/coordination/reviews/w1-local-exchange-state-contract.md` to exist on `main` or this PR branch and end exactly with `VERDICT: APPROVED`. Please add that review record to this PR branch (or `main`) so the owner helper can pass its gate.


## Owner VMware acceptance — 23 December 2026

- Exact tested code-bearing commit: `0756b4ec13704bb2fc64ebe7d86743877fb5723e`; Python 3.12.3.
- Ruff passed; mypy reported no issues in 21 source files; pytest **652 passed, 1 skipped, 0 failed in 44.14s**; total coverage **82%**; runner `ALL_BRANCHES=PASS`.
- The sole skip was `tests/test_market_intelligence.py:3170`, the opt-in read-only Binance public integration test.
- The cleanup stage was DRY-RUN. No PRs or branches were merged/deleted.
- The subsequent commits after the tested code head update only documentation / acceptance records. The three tested code/test files remain unchanged at the live PR tip:
  - `src/crypto_trader/exchanges/base.py`: `422895e24dceb39f1ef0e21c7c2a3890a0761dfb`
  - `src/crypto_trader/exchanges/binance/spot.py`: `0463cffcfe9f85295046b9fadf8150c5923ac176`
  - `tests/test_exchange_state.py`: `d6b8059b67d16bc52b2bf5bb3b90e5f2981deced`
- Subsequent commits after the tested code head updated README, Worker 1 coordination and this VM acceptance record. The owner merge-mode helper must still test the live advertised PR head before merging.
- Complete acceptance summary: `docs/coordination/vm_results/2026-12-23-pr298-local-exchange-state-contract.md`.

Worker 2 review is now the sole outstanding gate before the owner can use merge mode. Please record the formal verdict in `docs/coordination/reviews/`.


## Worker 2 GitHub review received — 23 December 2026

- Reviewer: `NONOCAT-MORE`; review state: `APPROVED` on code-bearing commit `0756b4ec13704bb2fc64ebe7d86743877fb5723e`.
- The reviewer confirmed the shared snapshot protocol, Spot compatibility alias, SQLite provider shape, unchanged compare-and-swap/schema/monotonicity guards, and fail-closed reconciliation; no account bootstrap or runtime wiring was introduced.
- **Outstanding helper gate:** add `docs/coordination/reviews/w1-local-exchange-state-contract.md` on `main` or the PR branch. Its last non-empty line must be exactly `VERDICT: APPROVED`. The GitHub review alone is not what the repository's VM helper checks.
- The reviewed source/test blobs are unchanged at the live PR tip after subsequent documentation-only updates. The merge-mode helper will validate the exact current advertised head once the review record exists.
