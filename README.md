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
- **W2 #512 DONE:** PR #512 merged under collection-repair acceptance with known baseline.
- **W2 #514 ACTIVE / PR #519 OPEN-DRAFT:** main `b983fd6d910f807a2597c0ccebe420fd0c6d393f`; W1 #521 `2377cbe09c4b5cb461d6f96b019bd10605ad7fa2`; W2 #519 head refreshed from PR metadata. W2 branch includes current main through a two-parent docs-only sync; canonical `CONTINUE.md` is preserved.
- **Latest owner Result 2:** `20261229T140808Z-1780349` tested W2 SHA `73f49ba6e1c20229715ce48628cdb3749d17e9c4` exactly against invocation main `b94895bd18df51c4ed620aa02b4fdc9062c90d91`; prechecks and publisher harness PASS.
- **Scoped W2 PASS:** Ruff on nine paths; focused modules 20/20, 26/26, 21/21 and 103/103 (170 total); same-run baseline 21 existing / 0 new.
- **Scoped mypy FAIL:** normal five-root command returns four diagnostics; owner inventory W2=0, SHARED=0, UNKNOWN=0, OTHER_WORKER=4. Corrected closure is 11 W2-owned roots + 1 SHARED root; W1 imported boundaries are `early_warning_threshold.py` and `exchanges/base.py`. Proposed 12-root silent command is unexecuted and not an acceptance substitute.
- **New test additions pending validation:** three nested-τ/nested-horizon tests were added to `tests/test_q_t_labels.py`; no source logic changed. Result 2 predates those tests, so its 170 focused-test count does not include them.
- **Research notes:** `docs/research/w2_514_four_state_contract_gap_audit.md` identifies the missing paired-reference multiclass Brier/log-loss comparison as GAP. `docs/research/w2_495_post_merge_closeout_packet.md` prepares #495 closeout after #514.
- **Repository-wide stages remain FAIL:** Ruff 18; mypy 31; pytest 1,174 collected / 1,120 passed / 53 failed / 1 skipped. #514 NOT ACCEPTED; #495/#507/#510/#484 remain in sequence.
- **Safety:** synthetic-only; no market/owner data, calibration refit, threshold selection, feature/schema changes, testnet or live activity.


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
- **W2 #512 DONE:** PR #512 merged under collection-repair acceptance with known baseline.
- **W2 #514 ACTIVE / PR #519 OPEN-DRAFT:** main `b983fd6d910f807a2597c0ccebe420fd0c6d393f`; W1 #521 `2377cbe09c4b5cb461d6f96b019bd10605ad7fa2`; W2 #519 head refreshed from PR metadata. W2 branch includes current main through a two-parent docs-only sync; canonical `CONTINUE.md` is preserved.
- **Latest owner Result 2:** `20261229T140808Z-1780349` tested W2 SHA `73f49ba6e1c20229715ce48628cdb3749d17e9c4` exactly against invocation main `b94895bd18df51c4ed620aa02b4fdc9062c90d91`; prechecks and publisher harness PASS.
- **Scoped W2 PASS:** Ruff on nine paths; focused modules 20/20, 26/26, 21/21 and 103/103 (170 total); same-run baseline 21 existing / 0 new.
- **Scoped mypy FAIL:** normal five-root command returns four diagnostics; owner inventory W2=0, SHARED=0, UNKNOWN=0, OTHER_WORKER=4. Corrected closure is 11 W2-owned roots + 1 SHARED root; W1 imported boundaries are `early_warning_threshold.py` and `exchanges/base.py`. Proposed 12-root silent command is unexecuted and not an acceptance substitute.
- **New test additions pending validation:** three nested-τ/nested-horizon tests were added to `tests/test_q_t_labels.py`; no source logic changed. Result 2 predates those tests, so its 170 focused-test count does not include them.
- **Research notes:** `docs/research/w2_514_four_state_contract_gap_audit.md` identifies the missing paired-reference multiclass Brier/log-loss comparison as GAP. `docs/research/w2_495_post_merge_closeout_packet.md` prepares #495 closeout after #514.
- **Repository-wide stages remain FAIL:** Ruff 18; mypy 31; pytest 1,174 collected / 1,120 passed / 53 failed / 1 skipped. #514 NOT ACCEPTED; #495/#507/#510/#484 remain in sequence.
- **Safety:** synthetic-only; no market/owner data, calibration refit, threshold selection, feature/schema changes, testnet or live activity.
