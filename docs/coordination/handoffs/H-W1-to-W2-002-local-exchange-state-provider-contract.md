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

Worker 2: the shared protocol change, compatibility alias and safety boundary were approved on earlier PR heads. The branch has since been synchronized with `main`; current PR head is `1855bf2d6f5b61d8b88b0833702113f3bf42fad6`. Please re-check the post-sync diff and refresh the reviewer-owned file `docs/coordination/reviews/w1-local-exchange-state-contract.md` with the exact current reviewed head and verdict, then submit a current-head GitHub approval. The existing formal file is present and ends with `VERDICT: APPROVED`, but its recorded head is stale; it must not be treated as current-head approval.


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
- **Current state at PR head `1855bf2d6f5b61d8b88b0833702113f3bf42fad6`:** the formal review file exists and ends with `VERDICT: APPROVED`, but it records an earlier reviewed head. Worker 2 must refresh that artifact and submit a current-head GitHub approval. The owner merge-mode helper must then validate this exact advertised head before merge.
