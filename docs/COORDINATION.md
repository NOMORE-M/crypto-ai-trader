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
| [WORKER 2] Code/calculation audit of Worker 2-owned code, model/data/backtest path; research-note verification; handoffs for Worker 1-owned defects | Worker 2 | `w2/code-model-audit-20261222` | [PR #291](https://github.com/NOMORE-M/crypto-ai-trader/pull/291) open. The corrected source-bearing head `5f4087fd7b2d4168502c4652d2532b9d25d02868` passed Ruff, mypy and pytest in owner VMware (625 passed, 1 skipped, 0 failed; 82% coverage). A documentation-only change-history formatting commit moved PR head to `395941863b8ba3c31598293b4ee0cefb38434f91`; exact-current-head acceptance is pending before merge. |
| [WORKER 2] Independent baseline / long-cycle accumulation strategy evaluation | Worker 2 | `w2/code-model-audit-20261222` | Source paths and paper evaluation gates reviewed. No new OOS/backtest metrics; issue #94 owner-data gates still block fresh training/evaluation. Continue only once complete spread/corporate-action evidence is available. |
| [BOTH] README and coordination upkeep; keep main green | BOTH | Per task | Ongoing |

## Handoffs

| From | To | What | Repro |
|---|---|---|---|
| None | — | No W1-owned code defect confirmed in this pass; all four fixes are within W2-owned modules. | — |

## Open questions for the human

- Account-level Binance Australia Spot/API permissions, permitted products, withdrawal setting and IP allow-list are not known. Do not provide credentials; confirm account eligibility manually before any future authenticated connection.
- Live trading remains disabled and is not authorised. No private account access, testnet account, keys or live order may be used.

## Pending VM test requests

- W2 branch `w2/code-model-audit-20261222`: the owner-supplied exact source-bearing head `5f4087fd7b2d4168502c4652d2532b9d25d02868` passed Ruff and mypy, with pytest **625 passed, 1 skipped, 0 failed in 56.75s** and 82% total coverage. A later documentation-only correction to the PR change-history pending-field punctuation moved the head to `395941863b8ba3c31598293b4ee0cefb38434f91`. Run `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing` on this latest exact head before merge.
- PR #290 remains a role-confusion artifact created before correction; current W2 session is not its independent reviewer. Keep it open/unmerged until Worker 1 confirms ownership and a separate review is performed.


### Worker 2 VMware validation and repair checkpoint — 22 December 2026

The first exact-head run was supplied by the owner from Python 3.12.3 at `20c460636f88173c36d5c183ad6ca451eb9fd831`. Ruff: pass. Mypy: pass (20 source files). Pytest: 2 failed, 623 passed, 1 skipped in 51.13s. The optional skip was the read-only Binance integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. The two failures were isolated and corrected on the Worker 2 branch: (1) the trailing-stop regression fixture used an impossible low/high/open combination and now has a valid low; (2) missing-candle continuity was checked after horizon endpoint alignment and therefore received the wrong diagnostic reason. Continuity is now checked first. The corrected branch requires a fresh full exact-head run; no merge is authorised by the initial partial pass.

The same VMware terminal output showed four untracked local files: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`. Preserve them; this task made no local cleanup or changes to them. Live trading remains disabled.


### Worker 2 VMware acceptance — 22 December 2026

The owner supplied a successful full validation for source-bearing SHA `5f4087fd7b2d4168502c4652d2532b9d25d02868`: Python 3.12.3; Ruff passed; mypy passed on 20 source files; pytest 625 passed, 1 skipped, 0 failed in 56.75s; total coverage 82%. The sole skip is the optional read-only Binance public integration test. Following this pass, a documentation-only adjustment removed terminal periods from the two pending change-history metadata lines so they exactly match the hosted validator. Latest PR head: `395941863b8ba3c31598293b4ee0cefb38434f91`. Repeat exact-head acceptance before merge. GitHub Actions showed three failed jobs with zero recorded steps and no available job logs on the prior head; runner startup could not be diagnosed from the exposed job records. The owner VM suite is the acceptance evidence; do not misreport the hosted run as a test failure or pass.
