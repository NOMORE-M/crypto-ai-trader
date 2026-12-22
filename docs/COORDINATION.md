# Coordination

Last checked: 22 December 2026 (Sydney). Default branch: `main`.
Main head observed before this update: `970b27486b966182b1a725ba2009b1b2bca69e9c`.
The repository was fetched/read through the connected GitHub repository API; this session has no local checkout, so no local `git pull --rebase` or test run is claimed.

## Task board

| Task | Owner | Branch | Status |
|---|---|---|---|
| [BOTH] Initial repository inventory: README and linked docs, tracked tree, execution/data paths, branches, PRs, issues and recent commits | BOTH (Worker 1 performed initial pass; Worker 2 audit is in `docs/AUDIT_INVENTORY_2026-12-22.md`) | main | Complete; Worker 2 may amend |
| [WORKER 1] Daily mark-to-market daily-loss gate | Worker 1 | historical `fix/daily-mark-to-market-loss-20261222` | Already integrated on current main: persisted UTC-day opening-equity baseline and unrealised-loss regression tests present. Historical branch diverges and is not being reused/deleted. |
| [WORKER 1] Durable local exchange-state provider: resolve Worker 2 review findings (schema downgrade and stale write) | Worker 1 | `w1/durable-exchange-state-hardening` | [PR #293](https://github.com/NOMORE-M/crypto-ai-trader/pull/293) is open from current main; head `8145c448c4964c54be5257dd51e0c383b3ec7c93`. Transactional schema-version guard, required revision CAS and monotonic timestamp checks are implemented. PR #290 is closed as superseded. Worker 2 re-review requested; awaiting exact-head VMware suite. |
| [WORKER 1] Spot-first accumulation / scaled-exit execution contract, constrained by the current evidence boundary | Worker 1 | `w1/spot-accumulation-execution` | Implemented operator-defined DCA limit tranches, scaled reduce-only take-profit orders, residual stop/trailing protection and idempotent regime-exit hook; PR #294 open, no signal thresholds or OOS profitability claim. Worker 2 found that resting target orders suppressed protection evaluation; fix and regression are now on the branch, pending exact-head VMware suite and Worker 2 re-review. |
| [WORKER 1] Exchange adapter / Binance research and implementation | Worker 1; Worker 2 verifies official contracts | main + future task branch | Platform-neutral adapter, Binance Spot, paper and mock implementations are present. Durable provider implementation is in pending PR #293; application runtime wiring, authoritative ledger source and account permissions remain unverified. |
| [WORKER 2] Code/calculation audit of Worker 2-owned code, model/data/backtest path; research-note verification; handoffs for Worker 1-owned defects | Worker 2 | `w2/code-model-audit-20261222` (merged; deleted) | [PR #291](https://github.com/NOMORE-M/crypto-ai-trader/pull/291) merged 22 December 2026 at 05:00:16 UTC as `7e282c29e2ad59ca761f1a00995c4bc1fe2b63c3`. Exact PR head `8d91a03a7f079fa33e5616f81447cdb293cb49b8` passed owner VMware: Ruff and mypy passed; pytest 625 passed, 1 skipped, 0 failed; coverage 82%. Post-merge GitHub Python jobs failed without recorded steps/logs; cause unknown. |
| [WORKER 2] Independent baseline / long-cycle accumulation strategy evaluation | Worker 2 | `w2/code-model-audit-20261222` | Source paths and paper evaluation gates reviewed. No new OOS/backtest metrics; issue #94 owner-data gates still block fresh training/evaluation. Continue only once complete spread/corporate-action evidence is available. |
| [BOTH] README and coordination upkeep; keep main green | BOTH | Per task | Ongoing |

## Handoffs

| From | To | What | Repro |
|---|---|---|---|
| Worker 2 | Worker 1 | PR #290 review comments 5012130846 and 5012130854: `replace_snapshot` could downgrade an unsupported schema and a delayed writer could regress newer state. Fixed on `w1/durable-exchange-state-hardening` with transaction schema validation, revision compare-and-swap and timestamp checks; regressions `test_unsupported_schema_cannot_be_overwritten_by_replacement`, `test_stale_snapshot_cannot_regress_newer_account_state`, and `test_stale_revision_cannot_overwrite_after_another_writer_commits`. Worker 2 re-review requested on PR #293. |

## Open questions for the human

- Account-level Binance Australia Spot/API permissions, permitted products, withdrawal setting and IP allow-list are not known. Do not provide credentials; confirm account eligibility manually before any future authenticated connection.
- Live trading remains disabled and is not authorised. No private account access, testnet account, keys or live order may be used.

## Pending VM test requests

- Worker 1 branch `w1/durable-exchange-state-hardening` / PR #293: source fixes include line-length correction `b4a5487268cad3810158fd766601c87d124c070b` and final test-import ordering `d1eec7e1289d2b41cabc72a11a48537d6e4a76ef`. Attempt at `49f4e138812fbed3c52544b480d3761cf109d348` still stopped at Ruff; mypy/pytest were not reached. Run the full quality suite on the current PR head; Worker 2 re-review remains required.
- Worker 1 branch `w1/spot-accumulation-execution` / PR #294: owner rerun on exact head `a77c215cc9b7a38c88294d50eeb6d355d5ad8479` stopped at Ruff I001 in `tests/test_spot_accumulation.py`; mypy/pytest were not reached. Latest import-block adjustment is `2807c27e347b349d2ee24658f18d37756e610d12`, but it has not yet been tested. Worker 2 also requested a partial-fill variant; regression `test_partial_take_profit_fill_then_stop_closes_only_residual_quantity` now covers a TP partial fill, target cancellation and subsequent residual protective fills. Worker 2's original protection-suppression finding remains fixed with the stop-loss regression. Run `ruff check --diff tests/test_spot_accumulation.py` to obtain the exact import transformation, then rerun the full suite on the final PR head and obtain Worker 2 re-review.
- W2 branch `w2/code-model-audit-20261222`: complete. PR #291 merged as `7e282c29e2ad59ca761f1a00995c4bc1fe2b63c3` after exact-head owner VMware acceptance on `8d91a03a7f079fa33e5616f81447cdb293cb49b8`: Ruff passed, mypy passed on 20 source files, pytest **625 passed, 1 skipped, 0 failed in 44.56s**, 82% total coverage. The optional read-only Binance integration test was skipped. The Worker 2 branch was automatically deleted.
- PR #290 is closed as superseded by replacement PR #293 after Worker 2 review found two write-safety defects. PR #293 still requires exact-head VMware acceptance and Worker 2 re-review.


### Worker 2 VMware validation and repair checkpoint — 22 December 2026

The first exact-head run was supplied by the owner from Python 3.12.3 at `20c460636f88173c36d5c183ad6ca451eb9fd831`. Ruff: pass. Mypy: pass (20 source files). Pytest: 2 failed, 623 passed, 1 skipped in 51.13s. The optional skip was the read-only Binance integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. The two failures were isolated and corrected on the Worker 2 branch: (1) the trailing-stop regression fixture used an impossible low/high/open combination and now has a valid low; (2) missing-candle continuity was checked after horizon endpoint alignment and therefore received the wrong diagnostic reason. Continuity is now checked first. The corrected branch requires a fresh full exact-head run; no merge is authorised by the initial partial pass.

The same VMware terminal output showed four untracked local files: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`. Preserve them; this task made no local cleanup or changes to them. Live trading remains disabled.


### Worker 2 VMware acceptance — 22 December 2026

The owner supplied a successful full validation for source-bearing SHA `5f4087fd7b2d4168502c4652d2532b9d25d02868`: Python 3.12.3; Ruff passed; mypy passed on 20 source files; pytest 625 passed, 1 skipped, 0 failed in 56.75s; total coverage 82%. The sole skip is the optional read-only Binance public integration test. Following this pass, a documentation-only adjustment removed terminal periods from the two pending change-history metadata lines so they exactly match the hosted validator. Latest PR head: `395941863b8ba3c31598293b4ee0cefb38434f91`. Repeat exact-head acceptance before merge. GitHub Actions showed three failed jobs with zero recorded steps and no available job logs on the prior head; runner startup could not be diagnosed from the exposed job records. The owner VM suite is the acceptance evidence; do not misreport the hosted run as a test failure or pass.


### Worker 2 PR #291 merged — 22 December 2026

PR [#291](https://github.com/NOMORE-M/crypto-ai-trader/pull/291) merged at 2026-12-22 05:00:16 UTC as `7e282c29e2ad59ca761f1a00995c4bc1fe2b63c3`. The exact pre-merge head `8d91a03a7f079fa33e5616f81447cdb293cb49b8` passed owner VMware on Python 3.12.3: Ruff passed; mypy passed on 20 source files; pytest 625 passed, 1 skipped, 0 failed in 44.56s; total coverage 82%; all three exit codes were zero. The optional Binance public integration test was skipped. GitHub post-merge Python 3.11/3.12 jobs failed with no recorded steps; step fetch was empty and job-log retrieval returned 404, so the infrastructure cause is unknown. Do not describe the hosted pipeline as green or treat those zero-step jobs as failing Python assertions. The PR change-history entry was manually completed because the merge-history workflow did not update its pending fields. Main remains paper-only with live trading disabled; issue #94 data gates still block fresh training/evaluation. No local databases, WAL/SHM files, settings, model artifacts or untracked files were altered.
