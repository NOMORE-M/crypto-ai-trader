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

## Programme status — cleanup freeze

<!-- PROGRAMME-STATUS -->
- **Owner directive:** bounded closeout only for existing PRs #521 (W1) and #519 (W2); PR #510 stays parked until #519 is decided. No unrelated new work. Workers own their PR lifecycle: reopen their own closed-but-unmerged PR only while the task is released, restore its deleted branch at the exact recorded SHA if needed, and delete their source branch remotely/locally after a verified merge. The GitHub PR record remains permanent history.
- **W1 #487 / PR #521:** OPEN / DRAFT / NOT ACCEPTED / bounded closeout active; worker may self-merge only after exact-head section 6 PASS. Current PR head at last register: `4c01e8121a238043e698bdc23310b196b291907a` (base `3de94755...`, compare to audit-baseline main `f7454ab...`: 318 ahead / 18 behind). Latest owner Result 1 `20261229T170143Z-1808961` tested `8e4b471...`, not the later implementation/test head. Threshold 42/42 and quote-pilot 19/19 passed; scorecard Ruff and mypy failed; scorecard tests 86/87. Repository Ruff/mypy/full pytest remain FAIL.
- **W2 #514 / PR #519:** OPEN / DRAFT / NOT ACCEPTED / bounded closeout active; worker may self-merge only after exact-head section 6 PASS. Current PR head at last register: `5bb512482f8bb248858e8bba11a7c82076308d7a` (documentation-only merge of prior ledger; compare to audit-baseline main `f7454ab...`: 172 ahead / 17 behind; no new test evidence). Latest owner Result 2 `20261229T170213Z-1823028` tested `fc35aa7...`. W2 scoped Ruff and four focused modules 170/170 passed; baseline 21 existing / 0 new passed; normal scoped mypy failed with four OTHER_WORKER diagnostics. The three Q_t label properties did not have a separately reported focused stage. Repository-wide checks remain FAIL.
- **Other PRs:** #510 remains OPEN / DRAFT / parked with its branch preserved. #359, #335 and #327 are CLOSED as deferred/parked/superseded; their unmerged branches remain preserved and were not deleted.
- **Cleanup inventory:** 3 open draft PRs (#521, #519, #510); W1 and W2 are limited to closing out #521/#519; #510 is parked. 11 open non-PR issue records remain; 19 queued/deferred issues were closed as `not_planned` for this cycle. The audit currently lists 17 remote refs (1 W1, 12 W2, 2 legacy docs, `main`, `vm-results`). Full branch heads and dispositions are recorded in [CONTINUE.md](docs/coordination/CONTINUE.md). After a worker's merge is verified on main, its source branch is removed; `vm-results` and its reports are preserved.
- **Mapping correction:** merged PR #502 used `w2/false-alert-bound-stress-20261227`, not the distinct unmerged `w2/family-false-alert-bound-stress-20261227` branch.
- **Evidence limit:** #347 has zero admitted exact historical ordinary-crypto Q_t rows. Real-market early-warning lift, entry EQ, false-alert performance, calibration and profitability remain NOT_EVALUABLE. Synthetic tests do not establish market improvement.
- **Safety:** paper only; live trading and training disabled; #94 OPEN / NOT ACCEPTED; Stage A HOLD; Stage B BLOCKED; TOWNS locked.
- **Canonical coordination:** [AGENTS.md](AGENTS.md), [CONTINUE.md](docs/coordination/CONTINUE.md), [Worker read-first protocol](docs/coordination/WORKER_READ_FIRST.md), [Mission board #334](https://github.com/NOMORE-M/crypto-ai-trader/issues/334).
<!-- /PROGRAMME-STATUS -->
