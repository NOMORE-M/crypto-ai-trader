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

## Worker 1 status — synthetic warning/actionability scorecard

<!-- W1-STATUS -->
- **W1 #487 ACTIVE / PR #521 OPEN-DRAFT / NOT ACCEPTED.** The active work is the synthetic warning/actionability scorecard and a W1-only publisher diagnostic transport repair. No threshold/candidate selection, market-row inspection, validation/test use, new indicators, model fitting/training, promotion, testnet or live activity is authorised.
- **Live refs:** main `b94895bd18df51c4ed620aa02b4fdc9062c90d91`; W1's current-main sync commit before this status-only update is `f046c4e1057f1c5592670f0a182cfef78035e2cd` (contains main as a merge parent). Publisher transport implementation commits: `333a774d6f19f6e2ce6151ce8a2b3e13fd065425`, `9ad6e76c666daf6c4c9ecb00d6499986258c0497`, `53ef561c5da46414f48528842d5b0abe5d26cffc`.
- **Latest W1 Result 1 remains historical to this code:** run `20261229T105839Z-1724153` (2026-12-29 10:58:39 UTC), report blob `9c29c66b0981d48607a6784e21e66ca67062dace`. It failed at `PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1`; VM invocation exit 126; `BRANCH=RUN_NOT_STARTED`; expected/actual SHA not reported. No W1 project-code stage ran. It predates the publisher transport commits above.
- **Implemented, not yet executed:** a failed publisher-harness run now emits a stable fixture slug and harness source line; Section 5 extracts only the strict `CASE:<slug>:LINE:<n>` form (otherwise `NOT_AVAILABLE`) and adds a dedicated W1 marker to the precheck-stopped VM log. The publisher includes that field in Result 1 only. Result 2 retains generic precheck status, without the W1 marker or assertion data. Raw stdout/stderr, temp paths, environment values and credentials stay local.
- **Regression cases added, not yet run:** harness self-test for failure case/line markers; W1 Result 1 includes the bounded field; W2 Result 2 excludes it and retains generic precheck status; missing/unsafe marker falls back to `NOT_AVAILABLE`; detail length, one-file commit paths and unchanged counterpart blob are asserted. Source read-back/static inspection is not a Bash syntax or harness pass.
- **Last historical project-gate evidence:** run `20261229T081039Z-1682703` tested `0d6b6e7b2d468c6a187457bd0a4717818552ed1b` (threshold 42/42, scorecard 42/42, quote-pilot 19/19, same-run W1 baseline 53 / 0 new). It is not evidence for current publisher changes. The then-recorded repository Ruff 15 findings, mypy 34 errors, and full pytest 1,174 collected / 1,145 passed / 28 failed / 1 skipped remain unwaived; four main-only W1 mypy signatures remain `NEEDS_REVIEW` pending source-level resolution.
- **Next gate:** run the current `AGENTS.md` Section 5 owner block at exact live main/W1/W2 refs. Its candidate syntax and publisher harness prechecks run before VMware; if any precheck fails, VMware remains not started and Result 1 should now provide the safe fixture identity. Repair only that demonstrated assertion, rerun the candidate shell/harness prechecks, then perform the single combined `--no-merge` run. Consume only Result 1 for W1.
- **Disposition:** #521 stays OPEN / DRAFT / NOT ACCEPTED. #486/#517/#522 remain queued. No merge into main, branch cleanup, W2/shared source work, owner data, market rows or model/trading activity.

## Worker 2 status — surge timing and point-in-time evaluation

<!-- W2-STATUS -->
- **W2 #445–#500 DONE:** prior surge-evaluation, Q_t research, timing-contract, family-alert and calibration-firewall work is merged. Synthetic evaluator results remain correctness evidence, not market-performance evidence.
- **W1 validation infrastructure integrated:** [PR #509](https://github.com/NOMORE-M/crypto-ai-trader/pull/509) is merged with the narrow `INFRA_ACCEPTED_WITH_KNOWN_BASELINE` status. Its fail-closed runner preserves all Ruff/mypy/pytest failures; this is not a repository-green result.
- **W2 #512 ACTIVE:** [PR #512](https://github.com/NOMORE-M/crypto-ai-trader/pull/512) restores the missing Q_t labeler public API and full-suite collection. The focused labeler checks pass; post-integration exact-head validation using the integrated fail-closed runner is the remaining acceptance step. The repository still has mapped residual W1/W2 test and static failures; no full-suite pass is claimed.
- **W2 #514 NEXT:** after #512 is accepted and merged, repair the 21 W2-owned Q_t evaluator/surge test failures and static findings. Keep strict forecast availability, interval-censoring and episode identity.
- **W2 #510 / #507:** [PR #510](https://github.com/NOMORE-M/crypto-ai-trader/pull/510) remains draft; its focused learning-application validation passed and the combined #510/#512 compatibility run introduced no additional failing test names. Revisit it after the #495 audit, as sequenced by the research lead.
- **W2 #495 audit → #507/#510 → #484:** PR #502's synthetic method study is merged but issue #495 remains open for post-merge audit. After #514, complete that audit; then revisit #507/#510 and activate the immutable trial ledger/firewall in #484.
- **Research limits:** EWT/Fano remains PROVISIONAL, arbitrary dependence NOT EVALUABLE and family false-alert budget B=0.1/day unchanged. #347 has zero admitted exact historical ordinary-crypto Q_t rows; empirical onset, warning/actionable recall, lead and EQ remain NOT EVALUABLE.
- **Safety:** paper/synthetic and read-only diagnostics only. No owner data/runtime/store, public market-data capture, replay, training, calibration fitting, threshold selection, OOS/economic evaluation, promotion, testnet or live activity. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; TOWNS runner hard-locked.
<!-- /W2-STATUS -->
