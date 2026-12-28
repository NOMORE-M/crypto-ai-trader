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
- **W2 #512 DONE:** [PR #512](https://github.com/NOMORE-M/crypto-ai-trader/pull/512) merged as `85225f5c329b9e60bb18c034e93dafe89ce1bc88` under `COLLECTION_REPAIR_ACCEPTED_WITH_KNOWN_BASELINE`. Q_t labeler API and test collection are restored; repository-wide quality remains non-green.
- **W2 #514 ACTIVE:** [PR #519](https://github.com/NOMORE-M/crypto-ai-trader/pull/519), repairing the 21 W2-owned alert-family, onset-observability, probability-calibration and surge-evaluation regressions plus changed-file static findings. The current branch is synced to main; no W1 implementation files are in its diff.
- **Latest owner evidence:** run `20261228T131539Z-1142582` tested W2 head `1f5e0a24...`: scoped mypy and all four focused pytest modules PASS; Ruff found two test-file I001 spacing issues. The supplied raw VM log records baseline capture PASS and two selected-worker full-pytest comparison PASS markers with zero W2 baseline failures, although the published Result 2 summary said NOT_AVAILABLE. W2 full pytest still failed on inherited repository failures. The spacing fixes are committed; current W2 head is `2c5cbd94...` and requires fresh exact-head owner validation.
- **Report integrity:** W1's current publisher filters diagnostics and full-pytest node IDs by worker-owned path; the byte-identical onset source is marked shared and omitted. The integration harness covers cross-lane exclusion, FAIL retention and one-file/counterpart guarantees; W1 reported harness PASS. Result 2 now contains W2-owned diagnostics only.
- **Latest hosted Actions diagnostic:** run `52303414553` on W2 head `2c5cbd94...` reports 18 Ruff findings only in `src/crypto_trader/early_warning_threshold.py`, `tests/test_early_warning_threshold.py`, and `tests/test_binance_spot_adapter.py`; neither repaired W2 test file appears. The PR change-history job passes. Type-check and pytest are skipped after lint failure. Hosted Actions is diagnostic only, not owner acceptance evidence; W2 scoped exact-head owner stages remain required.
- **Publisher precheck repair:** W1 corrected the missing main `RUN_STAGE=FULL_PYTEST` marker in the synthetic scope-filter fixture in commit `e404661f14e4a820a3275c2459f102ce395d0907`. The candidate publisher harness passed in the 12:37 and 12:46 owner invocations. The 12:54 invocation did not start because its W1 SHA guard was stale; the current active W1 head is `ba37719dd388734cceaa5fd18c0c5fece86d8893`.
- **W1 residual failures:** threshold and execution defects remain assigned to W1 #487/#517. Repository is not green and no full-suite pass is claimed.
- **Queue after #514:** complete #495 post-merge audit, then revisit #507/#510 partial-entry protection, then #484 immutable trial-ledger / validation firewall. No next W2 task is active.
- **Research limits:** EWT/Fano remains PROVISIONAL, arbitrary dependence NOT EVALUABLE, B=0.1/day unchanged. #347 has zero admitted exact historical ordinary-crypto Q_t rows; empirical onset, warning/actionable recall, lead and EQ remain NOT EVALUABLE.
- **Safety:** paper/synthetic and read-only diagnostics only. No owner data/runtime/store, credentials, market-data capture, replay, training, calibration fitting, threshold selection, OOS/economic evaluation, promotion, testnet or live activity. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; TOWNS runner hard-locked.
<!-- /W2-STATUS -->
