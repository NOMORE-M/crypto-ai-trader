# Coordination

Last checked: 22 December 2026 (Sydney). Default branch: `main`.
Main head observed before this update: `4dc7ff0bb18ec1b109e4e7c8ae1f342dffd8e905`.
The repository was fetched/read through the connected GitHub repository API; this session has no local checkout, so no local `git pull --rebase` or test run is claimed.

## Task board

| Task | Owner | Branch | Status |
|---|---|---|---|
| [BOTH] Initial repository inventory: README and linked docs, tracked tree, execution/data paths, branches, PRs, issues and recent commits | BOTH (Worker 1 performed initial pass; Worker 2 audit is in `docs/AUDIT_INVENTORY_2026-12-22.md`) | main | Complete; Worker 2 may amend |
| [WORKER 1] Daily mark-to-market daily-loss gate | Worker 1 | historical `fix/daily-mark-to-market-loss-20261222` | Already integrated on current main: persisted UTC-day opening-equity baseline and unrealised-loss regression tests present. Historical branch diverges and is not being reused/deleted. |
| [WORKER 1] Durable local exchange-state provider for authenticated Spot reconciliation | Worker 1 | `w1/durable-exchange-state` | [PR #290](https://github.com/NOMORE-M/crypto-ai-trader/pull/290) was created before the session role correction; current session must not claim independent review. Leave open/unmerged until Worker 1 confirms ownership and a separate reviewer assesses it. |
| [WORKER 1] Spot-first accumulation / scaled-exit execution contract, constrained by the current evidence boundary | Worker 1 | Not yet claimed | Queued; no cycle-low thresholds or profitability claim without independent out-of-sample evidence |
| [WORKER 1] Exchange adapter / Binance research and implementation | Worker 1; Worker 2 verifies official contracts | main + future task branch | Existing platform-neutral adapter, Binance Spot adapter, paper adapter and mock adapter are present. Runtime wiring and durable local-state source remain unfinished; account permissions remain unverified. |
| [WORKER 2] Code/calculation audit of Worker 2-owned code, model/data/backtest path; research-note verification; handoffs for Worker 1-owned defects | Worker 2 | `w2/code-model-audit-20261222` | Claimed and in progress. Review existing inventory, trace model/data/backtest paths, reproduce owned-area defects, independently verify the key research claims, and document limits. |
| [WORKER 2] Independent baseline / long-cycle accumulation strategy evaluation | Worker 2 | `w2/code-model-audit-20261222` | Claimed; existing owner-local data gates prevent fresh outcome claims until human VM checks / data acceptance. Start with reproducible code-level audit and test contract. |
| [BOTH] README and coordination upkeep; keep main green | BOTH | Per task | Ongoing |

## Handoffs

| From | To | What | Repro |
|---|---|---|---|
| None recorded | — | No incoming Worker 1 handoff was present in the inspected main/docs state. | — |

## Open questions for the human

- Account-level Binance Australia Spot/API permissions, permitted products, withdrawal setting and IP allow-list are not known. Do not provide credentials; confirm account eligibility manually before any future authenticated connection.
- Live trading remains disabled and is not authorised. No private account access, testnet account, keys or live order may be used.

## Pending VM test requests

- None currently. The connected GitHub session cannot execute the repository's VMware-only suite. Add one batched request here only after implementation branches and PRs are complete, and record the exact commit(s) requiring the full command.
