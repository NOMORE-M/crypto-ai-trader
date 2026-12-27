# Crypto AI Trader

A local-first cryptocurrency market-intelligence, upward-surge forecasting and paper-trading platform. The active mission is to identify sudden upward LONG surges from a quiet base before most of the move has occurred.

**Operating boundary:** paper trading only. Live order execution is not enabled or approved. Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, and `APP_MODEL_TRAINING_ENABLED=false`; leave private exchange credentials blank.

## Current status

| Area | Status |
|---|---|
| Market data | Binance Spot public market data; primary model timeframe is completed 5-minute candles. |
| Forecasting | Upward-surge LONG forecasting across configured horizons; otherwise `NO_TRADE`. |
| Execution | Paper simulator and independent risk controls only; no production live-order route. |
| Evaluation | Synthetic research evaluator for point-in-time surge execution is merged. Synthetic fixtures are correctness evidence, not market evidence. |
| Data readiness | Issue [#94](https://github.com/NOMORE-M/crypto-ai-trader/issues/94) remains OPEN / NOT ACCEPTED and blocks owner-data diagnostics, training, backfill, real-data replay, held-out economic evaluation and promotion. |
| Live readiness | Blocked. Runtime exchange-adapter wiring, durable exchange state, full readiness review and explicit owner authorisation are absent. |

Missing, stale, incomplete or non-contiguous market observations are unavailable rather than being fabricated as zero or synthetic candles. Historical candle continuity, point-in-time spread and exact-instrument corporate-action eligibility remain distinct data gates.

## Architecture

| Component | Responsibility |
|---|---|
| `foundation.py` | Settings, shared models/contracts, clocks, logging and validation. |
| `market_intelligence.py` | Exchange adapters, market discovery/storage, candle quality, features and market context. |
| `ai_prediction_decision.py` | Forecast contracts, horizon policies, opportunity assessment and independent risk gate. |
| `trading_execution.py` | Paper orders, fills, portfolio, protective exits, halt and reconciliation. |
| `learning_application.py` | Labels, training/evaluation code, model registry, scheduler, runtime and dashboard. |
| `sqlite_maintenance.py` | SQLite integrity, backup and read-only maintenance operations. |

The primary production modules live under `src/crypto_trader/`. Research-only evaluators and experiments must remain separate from production routing and promotion.

## Safety configuration

Retain these effective settings:

- `TRADING_MODE=paper`
- `LIVE_TRADING_ENABLED=false`
- `APP_MODEL_TRAINING_ENABLED=false`
- Binance private API credentials blank

Do not enable training, start a real-data replay, backfill or promote a model while issue #94 remains OPEN / NOT ACCEPTED. Do not place live orders. Never commit secrets or modify owner-local databases, SQLite WAL/SHM files, model artifacts, paper ledger, local settings or backup files as part of a repository change.

The default paper fee is a simulator assumption of 0.1% per executed fill, separately from slippage and observed spread. It is not a statement about an exchange account's actual fee tier.

## Install and run

Python 3.11 or newer is required; Python 3.12 is the preferred validation target.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp -n .env.example .env
```

Review `.env` before starting. Keep paper/live/training safeguards as above and leave private credentials blank.

Start from the repository root:

```bash
crypto-ai-trader
```

Open the dashboard locally at [http://127.0.0.1:8765](http://127.0.0.1:8765). It is loopback-only. Saved dashboard overrides are local, non-secret settings and take effect after restart.

## Quality checks

Owner VMware is the authoritative environment for repository validation. Hosted GitHub Actions are not an acceptance substitute. Follow [AGENTS.md](AGENTS.md) for the worker lanes, exact-head merge gate and owner command.

The standard local quality stages are:

```bash
ruff check src tests
mypy
pytest --cov=crypto_trader --cov-report=term-missing
```

The guarded owner helper `scripts/vm_test.sh` checks exact remote branch heads in detached worktrees. Use the exact `--no-merge` command supplied for the current task. Do not clean/reset an owner's checkout or remove untracked files to make it appear tidy.

## Project documentation

- [Agent and repository workflow](AGENTS.md)
- [Model signal and surge-evaluation contract](docs/contracts/model_signal.md)
- [Backtest API contract](docs/contracts/backtest_api.md)
- [Change history](docs/CHANGE_HISTORY.md)
- [Current handover](docs/NEXT_SESSION_HANDOVER.md)
- [Worker 1 coordination](docs/coordination/W1.md)
- [Worker 2 coordination](docs/coordination/W2.md)
- [Corporate-action catalogue contract](docs/CORPORATE_ACTION_CATALOGUE.md)
- [Local paper-soak runbook](docs/LOCAL_PAPER_SOAK_RUNBOOK.md)
- [Archived task-board history](docs/archive/COORDINATION-20261225.md)
- [Archived handover history](docs/archive/NEXT_SESSION_HANDOVER-20261225.md)

## Worker 2 status — surge timing and point-in-time evaluation

<!-- W2-STATUS -->
### Worker 2 status — current

- **W2 #445 DONE:** [PR #451](https://github.com/NOMORE-M/crypto-ai-trader/pull/451) merged after exact-head owner VMware validation.
- **W2 #446 DONE:** [PR #453](https://github.com/NOMORE-M/crypto-ai-trader/pull/453) merged; separate Q_t v1/v2 Decimal train-only scaling.
- **W2 #447 DONE:** [PR #458](https://github.com/NOMORE-M/crypto-ai-trader/pull/458) merged; research forecast scoring and replay use explicit actual availability.
- **W2 #448 DONE:** [PR #461](https://github.com/NOMORE-M/crypto-ai-trader/pull/461) merged after exact-head owner VMware validation; event-level first-alert entry quality and after-cost replay.
- **W2 #449 DONE:** [PR #466](https://github.com/NOMORE-M/crypto-ai-trader/pull/466) merged; source-backed Q_t precursor research, no feature implementation or promotion.
- **W2 #450 / P1 #473 DONE:** [PR #471](https://github.com/NOMORE-M/crypto-ai-trader/pull/471) squash-merged as `ecb8a4404d2b0e31e2b3ce85a2d91622c4fc5b43`, pinned to exact owner-VM-passed head `1224aceaaaec96e28a1aeaf13e9e6cc7e7e60775`. Both issues are closed as completed.
- **W2 review of W1 PR #485 DONE:** [W2 PR #488](https://github.com/NOMORE-M/crypto-ai-trader/pull/488) merged as `618622dd627db1a03254a5711b450236b12f0a2d`, pinned to exact owner-VM-passed review head `7e4fc689bbfd7f50f059b3265be36628ee35a3e3`. The P2 diagnostics finding was handed to W1 in [issue #490](https://github.com/NOMORE-M/crypto-ai-trader/issues/490); W1 owns that source correction. W2 made no W1 source/test changes.
- **W2 #479 DONE:** [PR #492](https://github.com/NOMORE-M/crypto-ai-trader/pull/492) squash-merged as `14ae7e4a71a13a66ecdb87adfc384a53d0aaa8ce`. Owner VMware exact-head validation passed main `618622dd627db1a03254a5711b450236b12f0a2d` and branch `fc10388697ed206635aca95628a31e88075716f3`; `ALL_BRANCHES=PASS`. No pytest/Ruff/mypy totals were supplied.
- **W2 #479 result:** the isolated Decimal cause-specific hazard/CIF sidecar shows that aggregate four-state probabilities do not identify interval hazards. It remains unfitted, uncalibrated, research-only; predictive gain is not evaluable.
- **W2 #489 DONE:** [PR #493](https://github.com/NOMORE-M/crypto-ai-trader/pull/493) squash-merged as `e572049e632669d64688f4fde6292b6ac355387f`. Owner VMware exact-head validation passed main `843f476b75bbaf817c8de2c945bfa21cfaaa1868` and W2 branch `6595d205db67788ff93f475dce427d68ff479a27`; `ALL_BRANCHES=PASS`. Issue [#489](https://github.com/NOMORE-M/crypto-ai-trader/issues/489) is closed as completed. No pytest/Ruff/mypy totals were supplied.
- **W2 #489 result and evidence limit:** retrospective open-through/intrabar onset strata and a synthetic observability calculator separate the structural 5m no-lead ceiling from downstream feature/forecast availability and warning-to-actionable-entry conversion. STOP_FIRST/NO_EVENT/tau-boundary/other censored states stay out of target-onset denominators; LATE_TARGET stays out of early-warning recall. Support floors remain per exact onset × H × tau, with no pooling. #347 still admits zero exact historical ordinary-crypto Q_t rows, so all empirical onset, observability, warning/actionable recall, lead and EQ conclusions remain NOT EVALUABLE.
- **W2 #482 DONE:** [PR #497](https://github.com/NOMORE-M/crypto-ai-trader/pull/497) squash-merged as `fa3a433b5c6cb5adfbe5241de787ac685ebe4508`, pinned to owner-VM-passed head `4dff4352d94ed1e529ce9e1d2a26ac827a62a186` against main `2c61785faac67a2dc0dd11862685e4e1c2d185e1`; user supplied `ALL_BRANCHES=PASS`. Issue [#482](https://github.com/NOMORE-M/crypto-ai-trader/issues/482) is closed. The 20 synthetic family tests were authored but not run in the connector session; the uncertainty upper remains PROVISIONAL and empirical performance remains NOT EVALUABLE.
- **W2 #494 DONE:** [PR #500](https://github.com/NOMORE-M/crypto-ai-trader/pull/500) squash-merged as `89eb08585d5316e859bd879a80c10f0f646c09ad`, pinned to exact owner-VM-passed head `8699d687d05789ab9326c37cb3992cb3d62df375` against main `531b8760bc61768b40fdb661b13b655d806af935`; VM output confirmed both refs and `ALL_BRANCHES=PASS`. Issue #494 is closed as completed. Twenty-one synthetic tests are authored; the supplied VM output did not expose individual pytest/Ruff/mypy totals. Real-data calibration remains NOT EVALUABLE.
- **Target-time contract:** Q_t target-touch intervals retain candle-open/close bounds (exact open when already through); tau-straddling labels/episodes remain censored; warning credit requires actual availability strictly before the lower bound. Warning recall stays separate from complete filled BUY actionable-entry recall (fee-inclusive, cap-respecting EQ < 1/3). Production surge-label v5 and forecast schema remain unchanged.
- **W2 #495 MERGED / POST-MERGE AUDIT OPEN:** [PR #502](https://github.com/NOMORE-M/crypto-ai-trader/pull/502) is merged, but the later repository-wide VM output was a false green: repository Ruff failed and full mypy/full pytest were skipped. Issue [#495](https://github.com/NOMORE-M/crypto-ai-trader/issues/495) remains open for an honest audit. EWT/Fano remains PROVISIONAL; arbitrary dependence NOT_EVALUABLE; B=0.1/day unchanged.
- **W2 P1 #507 ACTIVE:** [PR #510](https://github.com/NOMORE-M/crypto-ai-trader/pull/510) implements partial-LONG-BUY protection recovery. Exact-head targeted Ruff/mypy and all 178 `tests/test_learning_application.py` tests passed. Its own head fails Q_t API collection, but the exact Q_t source/test overlay gets past collection: **74 failed, 1,114 passed, 1 skipped**, with the same 74 failing test names as #512-only and 15 additional passing tests. No new test failures were observed from #510 in that compatibility run. Repository Ruff/mypy still fail (35/39). PR #510 remains draft; no full-repository pass is claimed.
- **W2 Q_t labeler collection repair — targeted PASS, full suite FAIL:** [PR #512](https://github.com/NOMORE-M/crypto-ai-trader/pull/512) restores `build_qt_outcome_labels`, the tau mapping and Decimal `_ONE`, preserving interval censoring. Exact code/test head `2d5668116a7220549dfa2e047841874afe4378be` passed targeted Ruff/mypy and all 35 Q_t tests. Full pytest on the exact branch head reported **74 failed, 1,099 passed, 1 skipped**; full mypy errors fell from 54 to 39 and Ruff findings from 51 to 35. The exact #510+#512 overlay retains the same 74 failing test names and reports **74 failed, 1,114 passed, 1 skipped** (15 additional passes, no new failures); full checks remain non-green and both PRs remain draft.
- **W2 source review / #495 audit:** #510's recovery-before-refresh sequence was re-reviewed; no new defect found in the reviewed flow. PR #502's seven-file merged diff remains research-only; #495 remains open pending fail-closed repository validation.
- **W1 runner integration:** [H-W2-to-W1-023](docs/coordination/handoffs/H-W2-to-W1-023-candidate-runner-override-for-worker-branches.md) was implemented by W1 as `VM_BRANCH_RUNNER_OVERRIDE`. Exact pinned owner VM validation exercised the main and branch overrides; W1's fail-closed harness passed, but main, #512, #510 and W1 all correctly reported `ALL_STAGES=FAIL`. Ruff/mypy and full pytest diagnostics are recorded in W2 coordination. W2 made no changes to W1-owned `scripts/**`.
- **W2 P2 #484 QUEUED:** [issue #484](https://github.com/NOMORE-M/crypto-ai-trader/issues/484) remains after the #495 post-merge audit and #507. The unsubmitted branch remains parked; no PR or validation claim is made before prerequisites are resolved.
- **Safety:** synthetic/research and read-only diagnostics only. No owner data/runtime/store, capture, archive/backfill, public market-data calls, replay, training, calibration fitting, real-data threshold selection, OOS/economic evaluation, promotion, testnet or live activity. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; TOWNS runner hard-locked.
- **W2 #510 + #512 compatibility:** exact #510 worktree plus exact #512 Q_t source/test overlay reported **74 failed, 1,114 passed, 1 skipped**; the same 74 failing test names occur on #512-only (74 failed / 1,099 passed / 1 skipped). The combined run adds 15 passes and no new failing test names. Ruff/mypy remain 35/39; no full-suite pass.
- **W2 follow-up [#514](https://github.com/NOMORE-M/crypto-ai-trader/issues/514):** records W2-owned Q_t onset, family metric/test, probability-calibration fixture and interval-censoring test fixes exposed after collection recovery. Assigned to W2; implementation is parked until the active #512 branch is completed.
- **W1 handoffs:** W1 #487 was notified of 29 stale `EntryQualityEvidence` test-constructor failures; W1 #490 was notified of the protective-exit REJECTED-vs-FILLED failure and venue-filter reconciliation/timestamp failures. W2 made no W1 source/test edits.
<!-- /W2-STATUS -->
