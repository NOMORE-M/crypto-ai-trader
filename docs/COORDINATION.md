# Coordination

Last checked: 23 December 2026 (Sydney). Default branch: `main`.
Main head observed: `3a4c75ccb12568b37f3ff0d34d863af2fc99674f` (latest `AGENTS.md` branch-lifecycle update).
Worker 2 per-writer task board and assumptions are in [docs/coordination/W2.md](coordination/W2.md); review verdicts are in `docs/coordination/reviews/`. This is a repository-side documentation update; no local VMware test is claimed.

## Task board

| Task | Owner | Branch | Status |
|---|---|---|---|
| [BOTH] Initial repository inventory: README and linked docs, tracked tree, execution/data paths, branches, PRs, issues and recent commits | BOTH (Worker 1 performed initial pass; Worker 2 audit is in `docs/AUDIT_INVENTORY_2026-12-22.md`) | main | Complete; Worker 2 may amend |
| [WORKER 1] Daily mark-to-market daily-loss gate | Worker 1 | historical `fix/daily-mark-to-market-loss-20261222` | Already integrated on current main: persisted UTC-day opening-equity baseline and unrealised-loss regression tests present. Historical branch diverges and is not being reused/deleted. |
| [WORKER 1] Durable local exchange-state provider | Worker 1 | `w1/durable-exchange-state-hardening`, [PR #293](https://github.com/NOMORE-M/crypto-ai-trader/pull/293) | Worker 2 APPROVED current head `6d8d0c9ef487ec5120bb610d4774aaab70f9c578` (review `6463448758`); newer commits are docs-only `docs/CHANGE_HISTORY.md` updates. Owner VMware passed tested code/test tree `9d95cac4033158d6cd9281344f672d3c9c061edc` (Ruff, mypy 21 files, 637 passed / 1 skipped, 82%); merge mode must test current exact head. |
| [WORKER 1] Spot-first accumulation / scaled-exit execution contract | Worker 1 | `w1/spot-accumulation-execution`, [PR #294](https://github.com/NOMORE-M/crypto-ai-trader/pull/294) | Worker 2 APPROVED current head `e015e680704ac62ce938fc426bdd0bb136a529a6` (review `6463449292`); newer commits are docs-only `docs/CHANGE_HISTORY.md` updates. Owner VMware passed tested code/test tree `0c6d8696aef4b57ee18cfbd115b63a06c21b9227` (Ruff, mypy 20 files, 639 passed / 1 skipped, 82%); merge mode must test current exact head. No cycle-low or profitability claim. |
| [WORKER 1] Exchange adapter / Binance research and implementation | Worker 1; Worker 2 verifies official contracts | main + future task branch | Existing platform-neutral adapter, Binance Spot adapter, paper adapter and mock adapter are present. Runtime wiring and durable local-state source remain unfinished; account permissions remain unverified. |
| [WORKER 2] Model/backtest contracts, code/calculation audit and money-path reviews | Worker 2 | `w2/worker2-audit-reviews-coordination-20261223`, [PR #296](https://github.com/NOMORE-M/crypto-ai-trader/pull/296) | Contracts and formal review verdicts for PR #293/#294 are published. PR #291 is merged; issue #94 owner-data gates still block new training/backtest metrics. |
| [WORKER 2] bStocks timeline evidence | Worker 2 | `docs/bstocks-onchain-timeline-audit-20261222`, [PR #292](https://github.com/NOMORE-M/crypto-ai-trader/pull/292) | First resumed 5m candles verified at 14:30 UTC for all three reviewed pairs; production catalogue untouched. |
| [WORKER 1] Exchange adapter / strategy API contracts | Worker 1 | `w1/exchange-strategy-contracts`, [PR #297](https://github.com/NOMORE-M/crypto-ai-trader/pull/297) | Worker 2 APPROVED current docs-only head `9a5cdcb08ceedc0358a72caf524b1734573e7b45` (review `6463449817`); latest change is `docs/CHANGE_HISTORY.md`, with contract files unchanged from reviewed head `90f781c27d5efa1dfdd36fa6b3c53c1ca15c2730`. |
| [WORKER 2] Independent baseline / long-cycle accumulation strategy evaluation | Worker 2 | Future evaluation branch | Research and source paths reviewed; no new OOS/backtest metrics. Issue #94 owner data still blocks evaluation; continue only after quote/corporate-action evidence is accepted. |
| [WORKER 1] VMware test/merge/cleanup helper | Worker 1 | `w1/vm-test-runner`, [PR #295](https://github.com/NOMORE-M/crypto-ai-trader/pull/295) | Worker 2 APPROVED current PR head `d27f5df39822f0fd552284627b543b6423affb91` (review `6463450374`). Owner VMware validated code/test tree `799b27c5cce918f9b9c85ed46890386660c61f17`: Ruff, strict mypy (20 files), pytest 626 passed / 1 skipped, 82% coverage; REPO_ROOT isolation and all seven cleanup-fixture assertions passed. Newer commit is docs-only `docs/CHANGE_HISTORY.md`; merge mode must re-test exact current SHA. Cleanup was dry-run. |
| [BOTH] README and coordination upkeep; keep main green | BOTH | Per task | Ongoing |

## Handoffs

| From | To | What | Repro |
|---|---|---|---|
| Worker 2 | Worker 1 | All three W2→W1 cleanup handoffs are resolved in PR #295 source. Exact-SHA remote leases, expected-OID local deletion, and a move-after-check regression fixture protect both remote and local refs. | Isolated bare-repository fixture asserts both newly advanced refs survive the conditional deletes. |

## Open questions for the human

- Account-level Binance Australia Spot/API permissions, permitted products, withdrawal setting and IP allow-list are not known. Do not provide credentials; confirm account eligibility manually before any future authenticated connection.
- Live trading remains disabled and is not authorised. No private account access, testnet account, keys or live order may be used.

## Pending VM test requests

- PR #291 is complete and merged as `7e282c29e2ad59ca761f1a00995c4bc1fe2b63c3`; exact tested head `8d91a03a7f079fa33e5616f81447cdb293cb49b8` passed Ruff/mypy and pytest **625 passed, 1 skipped**, 82% coverage.
- Owner VMware exact-head batch (23 Dec 2026) is green: #295 code/test tree `799b27c5cce918f9b9c85ed46890386660c61f17` (626 passed / 1 skipped; current docs-only PR tip `d27f5df39822f0fd552284627b543b6423affb91`), #293 tested code/test tree `9d95cac4033158d6cd9281344f672d3c9c061edc` (637 / 1 skipped; current docs-only PR tip `6d8d0c9ef487ec5120bb610d4774aaab70f9c578`) and #294 tested code/test tree `0c6d8696aef4b57ee18cfbd115b63a06c21b9227` (639 / 1 skipped; current docs-only PR tip `e015e680704ac62ce938fc426bdd0bb136a529a6`), each at 82% coverage with Ruff/mypy passing. Worker 2 approved current tips #295/#293/#294/#297 (reviews `6463450374`, `6463448758`, `6463449292`, `6463449817`). Newer commits are documentation-only `docs/CHANGE_HISTORY.md` updates; merge-mode exact-head tests remain required. Full record: `docs/coordination/vm_results/2026-12-23-pr295-exact-head-batch.md`. Next dependency: merge PR #296 first to publish the formal #293/#294 Worker 2 review files, then merge #295, #293, #294 and #297 via the owner VMware helper in that order. No new strategy profitability or live-trading claim.


### Worker 2 VMware validation and repair checkpoint — 22 December 2026

The first exact-head run was supplied by the owner from Python 3.12.3 at `20c460636f88173c36d5c183ad6ca451eb9fd831`. Ruff: pass. Mypy: pass (20 source files). Pytest: 2 failed, 623 passed, 1 skipped in 51.13s. The optional skip was the read-only Binance integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. The two failures were isolated and corrected on the Worker 2 branch: (1) the trailing-stop regression fixture used an impossible low/high/open combination and now has a valid low; (2) missing-candle continuity was checked after horizon endpoint alignment and therefore received the wrong diagnostic reason. Continuity is now checked first. The corrected branch requires a fresh full exact-head run; no merge is authorised by the initial partial pass.

The same VMware terminal output showed four untracked local files: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`. Preserve them; this task made no local cleanup or changes to them. Live trading remains disabled.


### Worker 2 VMware acceptance — 22 December 2026

The owner supplied a successful full validation for source-bearing SHA `5f4087fd7b2d4168502c4652d2532b9d25d02868`: Python 3.12.3; Ruff passed; mypy passed on 20 source files; pytest 625 passed, 1 skipped, 0 failed in 56.75s; total coverage 82%. The sole skip is the optional read-only Binance public integration test. Following this pass, a documentation-only adjustment removed terminal periods from the two pending change-history metadata lines so they exactly match the hosted validator. Latest PR head: `395941863b8ba3c31598293b4ee0cefb38434f91`. Repeat exact-head acceptance before merge. GitHub Actions showed three failed jobs with zero recorded steps and no available job logs on the prior head; runner startup could not be diagnosed from the exposed job records. The owner VM suite is the acceptance evidence; do not misreport the hosted run as a test failure or pass.


### Worker 2 PR #291 merged — 22 December 2026

PR [#291](https://github.com/NOMORE-M/crypto-ai-trader/pull/291) merged at 2026-12-22 05:00:16 UTC as `7e282c29e2ad59ca761f1a00995c4bc1fe2b63c3`. The exact pre-merge head `8d91a03a7f079fa33e5616f81447cdb293cb49b8` passed owner VMware on Python 3.12.3: Ruff passed; mypy passed on 20 source files; pytest 625 passed, 1 skipped, 0 failed in 44.56s; total coverage 82%; all three exit codes were zero. The optional Binance public integration test was skipped. GitHub post-merge Python 3.11/3.12 jobs failed with no recorded steps; step fetch was empty and job-log retrieval returned 404, so the infrastructure cause is unknown. Do not describe the hosted pipeline as green or treat those zero-step jobs as failing Python assertions. The PR change-history entry was manually completed because the merge-history workflow did not update its pending fields. Main remains paper-only with live trading disabled; issue #94 data gates still block fresh training/evaluation. No local databases, WAL/SHM files, settings, model artifacts or untracked files were altered.
