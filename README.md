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
- **W1 #487 ACTIVE / PR #521 OPEN-DRAFT / NOT ACCEPTED.** Main/PR base is `3de94755c0a3a64038a2a8a507d84f04809083a4`; W1 head is `a242bdba00cba45700785762ada6387d4b9b4ebb` (316 ahead / 0 behind; merge base equals main).
- Latest W1 Result 1 is `20261229T170143Z-1808961`, tested SHA `8e4b471ff2d7034d3d3c0012d93be346acac149d`, not current-head evidence. It reported threshold 42/42 PASS, scorecard Ruff 1 finding FAIL, scorecard mypy 2 optional-datetime errors FAIL, scorecard pytest 86/87 FAIL, quote-pilot 19/19 PASS, same-run W1 baseline 53 existing / 0 new PASS. Global Ruff (15), mypy (34) and full pytest (28 failed / 1 skipped) remain FAIL.
- The paired-lead helper fix and NO_WARNING test-fixture correction are committed but not executed. #486's research-only buy-pressure decomposition/tests remain committed, pending exact focused validation; #454's sequential stopping-rule design is DONE / DESIGN ONLY. Empirical metrics remain NOT_EVALUABLE because #347 admits zero exact historical Q_t rows.
- W1-owned W2 scoped validation now includes the fifth `W2_FOCUSED_QT_LABELS` stage, Result 2 module counts, W2-only diagnostic ownership and fail-closed runner/publisher regression assertions. No W2 source/test files were changed.
- Section 5's linked-worktree sync fix fetches `refs/remotes/origin/main` without switching local `main`; head commits `586e83c`, `65dee5a`. The current code/test gate is `a242bdba...`.
- GitHub read-back only: this runtime has no worker checkout, so no candidate shell syntax/harness, Ruff, mypy, pytest or VMware PASS is claimed. Next gate is local candidate prechecks, then exact-head Section 5 `--no-merge` validation. Keep #521 OPEN / DRAFT; no market data, selection/fitting, new features, production integration, training, promotion, testnet or live activity.
- **Disposition:** #487 ACTIVE; PR #521 NOT ACCEPTED.
<!-- W2-STATUS --><!-- W2-STATUS --><!-- W2-STATUS -->
- **W2 #445–#500 DONE:** prior surge-evaluation, Q_t research, timing-contract, family-alert and calibration-firewall work is merged. Synthetic evaluator results remain correctness evidence, not market-performance evidence.
- **W1 validation infrastructure integrated:** [PR #509](https://github.com/NOMORE-M/crypto-ai-trader/pull/509) is merged with the narrow `INFRA_ACCEPTED_WITH_KNOWN_BASELINE` status. Its fail-closed runner preserves all Ruff/mypy/pytest failures; this is not a repository-green result.
- **W2 #512 ACTIVE:** [PR #512](https://github.com/NOMORE-M/crypto-ai-trader/pull/512) restores the missing Q_t labeler public API and full-suite collection. The focused labeler checks pass; post-integration exact-head validation using the integrated fail-closed runner is the remaining acceptance step. The repository still has mapped residual W1/W2 test and static failures; no full-suite pass is claimed.
- **W2 #514 NEXT:** after #512 is accepted and merged, repair the 21 W2-owned Q_t evaluator/surge test failures and static findings. Keep strict forecast availability, interval-censoring and episode identity.
- **W2 #510 / #507:** [PR #510](https://github.com/NOMORE-M/crypto-ai-trader/pull/510) remains draft; its focused learning-application validation passed and the combined #510/#512 compatibility run introduced no additional failing test names. Revisit it after the #495 audit, as sequenced by the research lead.
- **W2 #495 audit → #507/#510 → #484:** PR #502's synthetic method study is merged but issue #495 remains open for post-merge audit. After #514, complete that audit; then revisit #507/#510 and activate the immutable trial ledger/firewall in #484.
- **Research limits:** EWT/Fano remains PROVISIONAL, arbitrary dependence NOT EVALUABLE and family false-alert budget B=0.1/day unchanged. #347 has zero admitted exact historical ordinary-crypto Q_t rows; empirical onset, warning/actionable recall, lead and EQ remain NOT EVALUABLE.
- **Safety:** paper/synthetic and read-only diagnostics only. No owner data/runtime/store, public market-data capture, replay, training, calibration fitting, threshold selection, OOS/economic evaluation, promotion, testnet or live activity. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; TOWNS runner hard-locked.
<!-- /W2-STATUS -->
