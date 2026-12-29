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
- **W1 #487 ACTIVE / PR #521 OPEN-DRAFT / NOT ACCEPTED:** synthetic-only warning/actionability scorecard and threshold repairs. No market-row inspection, indicator changes, fitting, candidate/threshold selection, validation/test use, model promotion, trading, testnet or live activity.
- **Main:** `fb37eff0c017508676502c1c6c44c3d25cef3bbf`. **W1 harness fixture correction:** commit `b4d2c280880a592f5a2f40430e7778900818ea38`; harness blob `74e8aa100ce9fc08ae63eec0415d87f49da8a289`.
- **Latest fresh harness attempt:** exact pre-fix harness blob `fb3994857b81df86a8e05fc9c9b7023c171f94f4` exited 1 at the local-log assertion for “SHARED onset mypy detail”. The two fixture diagnostics now use that marker; explicit W1/W2 report-negative assertions remain. GitHub read-back verifies the correction; no post-fix shell execution is claimed.
- **Local execution limitation:** this runtime has no repository checkout and `git ls-remote https://github.com/NOMORE-M/crypto-ai-trader.git HEAD` exited 128 because github.com could not be resolved. Candidate `bash -n` and publisher harness commands are therefore NOT_RUN here.
- **Latest W1 owner report:** `20261229T095113Z-1715344` in `vm-results:VM Result 1.txt` is PRECHECK FAIL / VM exit 126 / `BRANCH=RUN_NOT_STARTED`; expected/actual SHA are not reported and no project branch stages ran. Reject this as acceptance evidence.
- **Previous W1 project-code evidence:** run `20261229T081039Z-1682703` tested `0d6b6e7b2d468c6a187457bd0a4717818552ed1b` (threshold 42/42, scorecard 42/42, quote-pilot 19/19, same-run 53 baseline / 0 new W1 failures). Historical only; it does not test the current head.
- **Repository-wide status remains FAIL:** Ruff 15 findings, mypy 34 errors, full pytest 1,174 collected / 1,145 passed / 28 failed / 1 skipped. No repository-green claim.
- **Next gate:** execute candidate publisher / fail-closed prechecks on the corrected exact harness; only after PASS, run one combined Section 5 `--no-merge` batch at exact current refs and consume only Result 1. #486 and #517 remain queued behind #487 acceptance.
- **Disposition:** keep #521 OPEN / DRAFT / NOT ACCEPTED. No merge, cleanup, W2/shared source edit or downstream work.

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
