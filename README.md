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
ruff check .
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

## Programme status — single implementation worker

<!-- PROGRAMME-STATUS -->
- **Worker topology:** exactly one implementation worker, with one identity branch: `ai/member/worker-1`. The role owns all former W1/W2 implementation work and operates one active task/branch/worktree at a time. The optional reviewer remains read-only and is not an implementation worker.
- **Retired identity:** former `worker-2` has been removed from the active roster. Its audit record is preserved in [the worker identity consolidation record](archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md). Its old remote identity ref `ai/member/worker-2` is slated for deletion; do not recreate it. Legacy `w2/*` task refs are not worker identities and remain preserved for existing PRs.
- **Active task:** #521 / `w1/early-warning-actionability-scorecard-20261228` is OPEN / DRAFT / NOT ACCEPTED. Current head recorded by worker-1 is `3219f831efa66befcaf997abad60db3bcfb2e9b2`; the available VM report tested an older SHA and is stale. Sync safely with current main and obtain exact-head VMware evidence before acceptance.
- **Next serial task:** #519 / `w2/qt-evaluator-post-collection-fixes-20261228` is queued behind #521. It is owned by worker-1, not by a separate W2 worker.
- **Further work:** #327 disposition follows the control-plane PR #523; #335 and #359 remain deferred; #510 remains parked unless explicitly released under the queue's rules.
- **Acceptance:** repository-wide `ruff check .`, strict `mypy`, full `pytest --cov=crypto_trader --cov-report=term-missing`, shell regressions and exact-head VMware evidence remain required. Hosted CI is not an acceptance substitute.
- **Evidence limit:** #347 has zero admitted exact historical ordinary-crypto Q_t rows. Real-market early-warning lift, entry EQ, false-alert performance, calibration and profitability remain NOT_EVALUABLE. Synthetic tests do not establish market improvement.
- **Safety:** paper only; live trading and training disabled; #94 OPEN / NOT ACCEPTED; Stage A HOLD; Stage B BLOCKED; TOWNS locked.
- **Canonical coordination:** [TEAM.md](TEAM.md), [TEAM.json](TEAM.json), [POLICY.md](POLICY.md), [QUEUE.md](QUEUE.md), [AGENTS.md](AGENTS.md), and [VM validation](docs/coordination/VM_VALIDATION.md).
<!-- /PROGRAMME-STATUS -->
