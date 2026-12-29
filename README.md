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
- **Live refs:** main `b94895bd18df51c4ed620aa02b4fdc9062c90d91`; W1 publisher-harness repair head `9b2e7236c204b82351dd9e3dae63657cc5333d65`; latest W2 ref fetched by the prior owner command `73f49ba6e1c20229715ce48628cdb3749d17e9c4`. PR #521 remains OPEN / DRAFT / NOT ACCEPTED.
- **Latest W1 Result 1:** run `20261229T125952Z-1731437` (12:59:52 UTC), report blob `fadfec30e800dde342701018b8f870c3c2d46abe`. Publisher harness precheck failed with `CASE:bootstrap:LINE:0`; all other listed syntax/fail-closed/W2-scoped prechecks passed. VM exit 126; `BRANCH=RUN_NOT_STARTED`; no W1 project stage or baseline comparison ran. This owner run predates the rebuilt harness below.
- **Publisher harness rebuilt in commit `9b2e7236c204b82351dd9e3dae63657cc5333d65`:** investigation found an earlier edit had malformed the first marker regex line and appended helper tests after the final success marker, duplicating part of the script. The harness was restored from the last intact publisher-harness version (`333a774d...`) and its marker/reporting changes reapplied without shell-text interpolation. The rebuilt file has one fixture/helper set, one final PASS marker and direct/helper/ERR/EXIT marker self-tests before the publisher fixtures.
- **Validation boundary:** GitHub read-back confirms a single 1,276-line harness, no malformed marker-regex line, exactly one `tree_names`, `fetch_reports` and final PASS definition, and all four marker-path tests before integration fixtures. These are source-integrity checks only; no assistant-side `bash -n` or publisher integration harness execution is claimed. VMware remains not started.
- **Last historical project-gate evidence:** run `20261229T081039Z-1682703` tested `0d6b6e7b2d468c6a187457bd0a4717818552ed1b` (threshold 42/42, scorecard 42/42, quote-pilot 19/19, same-run W1 baseline 53 / 0 new). It is not evidence for current publisher changes. The then-recorded repository Ruff 15 findings, mypy 34 errors, and full pytest 1,174 collected / 1,145 passed / 28 failed / 1 skipped remain unwaived; four main-only W1 mypy signatures remain `NEEDS_REVIEW` pending source-level resolution.
- **Next gate:** rerun the current `AGENTS.md` Section 5 block. All syntax/harness prechecks, especially the rebuilt publisher harness, must pass before the combined `--no-merge` VMware batch starts. Then consume W1 Result 1 only and require the exact current W1 SHA and all #487 project acceptance evidence. Do not inspect Result 2 or W2 source.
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
