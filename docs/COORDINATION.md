# Coordination

Last checked: 22 December 2026 (Sydney). Default branch: `main`.
Main head observed before this update: `4dc7ff0bb18ec1b109e4e7c8ae1f342dffd8e905`.
The repository was fetched/read through the connected GitHub repository API; this session has no local checkout, so no local `git pull --rebase` or test run is claimed.

## Task board

| Task | Owner | Branch | Status |
|---|---|---|---|
| [BOTH] Initial repository inventory: README and linked docs, tracked tree, execution/data paths, branches, PRs, issues and recent commits | BOTH (Worker 1 performed initial pass; Worker 2 audit is in `docs/AUDIT_INVENTORY_2026-12-22.md`) | main | Complete; Worker 2 may amend |
| [WORKER 1] Daily mark-to-market daily-loss gate | Worker 1 | historical `fix/daily-mark-to-market-loss-20261222` | Already integrated on current main: persisted UTC-day opening-equity baseline and unrealised-loss regression tests present. Historical branch diverges and is not being reused/deleted. |
| [WORKER 1] Durable local exchange-state provider for authenticated Spot reconciliation | Worker 1 | `w1/durable-exchange-state` | [Draft PR #290](https://github.com/NOMORE-M/crypto-ai-trader/pull/290) open; current head `3a76c96f98d9f53af355ec7faabeb5eb9d6d1128`; nine tests authored but unrun; Worker 2 money-path review and exact-head VMware suite pending |
| [WORKER 1] Spot-first accumulation / scaled-exit execution contract, constrained by the current evidence boundary | Worker 1 | Not yet claimed | Queued; no cycle-low thresholds or profitability claim without independent out-of-sample evidence |
| [WORKER 1] Exchange adapter / Binance research and implementation | Worker 1; Worker 2 verifies official contracts | main + future task branch | Existing platform-neutral adapter, Binance Spot adapter, paper adapter and mock adapter are present. Runtime wiring and durable local-state source remain unfinished; account permissions remain unverified. |
| [WORKER 2] Code/calculation audit, model evaluation and official-source review | Worker 2 | `docs/2026-12-22-audit-research-inventory` (observed stale, no open PR) | Inventory and research documents are already present on main; no Worker 2 branch/PR ownership inferred from the stale ref |
| [BOTH] README and coordination upkeep; keep main green | BOTH | Per task | Ongoing |

## Handoffs

| From | To | What | Repro |
|---|---|---|---|
| Worker 1 | Worker 2 | Please review draft PR #290: durable SQLite local-state serialization, atomic replacement, duplicate rejection and fail-closed restore. Do not approve/merge until edge cases and test requirements are checked. | Review PR #290 diff and run the full VMware suite after review; command is in PR/README. |

## Open questions for the human

- Account-level Binance Australia Spot/API permissions, permitted products, withdrawal setting and IP allow-list are not known. Do not provide credentials; confirm account eligibility manually before any future authenticated connection.
- Live trading remains disabled and is not authorised. No private account access, testnet account, keys or live order may be used.

## Pending VM test requests

- PR #290: exact head `3a76c96f98d9f53af355ec7faabeb5eb9d6d1128`. Run the full suite on that head after pulling `w1/durable-exchange-state`: `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing`. No VMware run has been supplied or claimed; the connected GitHub session cannot execute it.
