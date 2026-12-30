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

Owner VMware is the authoritative environment for repository validation. Hosted GitHub Actions are not an acceptance substitute. Required final checks are repository-wide `ruff check .`, strict `mypy`, full `pytest --cov=crypto_trader --cov-report=term-missing`, and fail-closed shell regressions.

The guarded owner helper `scripts/vm_test.sh` checks exact remote branch heads in detached worktrees. Use the exact `--no-merge` command for validation. Do not clean/reset an owner's checkout or remove untracked files to make it appear tidy.

## AI team identity

For a fresh chat without a local checkout, start with [START_HERE.md](START_HERE.md). Live GitHub control-plane records are the current source of identity, assignment and handoff; dated chat handovers are not authoritative.

There is one implementation worker, `worker-1`, covering both legacy W1 and W2 code areas. Roles, authority, current assignments, the single serial queue and handoffs are stored on [`ai/team`](https://github.com/NOMORE-M/crypto-ai-trader/tree/ai/team) and the active member branches listed there. From an assigned work/identity branch, any AI member can run:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

This resolves the member from the current Git branch and displays its current role/task. From an unassigned branch such as `main`, add `--member <id>` after `whoami`. The resolver is read-only; both `w1/*` and `w2/*` task branches resolve to the sole worker. `vm-results` stays dedicated to append-only validation reports; the sole worker reads both legacy report files.

## Project documentation

- [Agent and repository workflow](AGENTS.md)
- [Model signal and surge-evaluation contract](docs/contracts/model_signal.md)
- [Backtest API contract](docs/contracts/backtest_api.md)
- [Change-history pointer](docs/CHANGE_HISTORY.md) · [Pre-cutover audit archive](docs/archive/CHANGE_HISTORY_PRE_CUTOVER_20261230.md)
- [Per-PR change records](docs/changes/)
- [Current handover](docs/NEXT_SESSION_HANDOVER.md)
- [AI team and repository entry point](START_HERE.md)
- [Git governance and collaboration model](docs/architecture/GIT_GOVERNANCE.md)
- [Repo agent skills](.agents/skills/)
- [Corporate-action catalogue contract](docs/CORPORATE_ACTION_CATALOGUE.md)
- [Local paper-soak runbook](docs/LOCAL_PAPER_SOAK_RUNBOOK.md)
- [Archived task-board history](docs/archive/COORDINATION-20261225.md)
- [Archived handover history](docs/archive/NEXT_SESSION_HANDOVER-20261225.md)

## Programme status — project-wide quality repair

<!-- PROGRAMME-STATUS -->
- **Owner directive:** one implementation worker owns the complete project code/test surface and works through one serial queue using the connected VMware host. Legacy W1/W2 branch prefixes no longer imply separate worker identities. Current role, authority, queue and handoff live on the [Git AI team control plane](https://github.com/NOMORE-M/crypto-ai-trader/tree/ai/team).
- **Active PR:** sole worker #521. Next: #519, then #327 disposition, #335 and #359. #510 remains parked. Only one implementation branch is active at a time; all PRs require current-main sync/rebase and exact-head VMware validation.
- **Open PR count:** 6 (#521, #519, #327, #335, #359, #510). Reopening is not merge approval. Preserve each branch's history.
- **Open non-PR issues:** 11 after housekeeping. Nineteen queued/deferred issues were closed as `not_planned` for that cycle, not marked completed.
- **Quality acceptance:** repository-wide `ruff check .`, strict `mypy`, full `pytest --cov=crypto_trader --cov-report=term-missing`, and fail-closed shell regressions must all pass on final main. During staged repair, no new/unexplained failures are allowed and a final fully-green main is mandatory.
- **Evidence limit:** #347 has zero admitted exact historical ordinary-crypto Q_t rows. Real-market early-warning lift, entry EQ, false-alert performance, calibration and profitability remain NOT_EVALUABLE. Synthetic tests do not establish market improvement.
- **Safety:** paper only; live trading and training disabled; #94 OPEN / NOT ACCEPTED; Stage A HOLD; Stage B BLOCKED; TOWNS locked.
- **Canonical sources:** [AGENTS.md](AGENTS.md) for permanent rules; [ai/team](https://github.com/NOMORE-M/crypto-ai-trader/tree/ai/team) for role/queue; per-member branches for personal task state; [vm-results](https://github.com/NOMORE-M/crypto-ai-trader/tree/vm-results) for validation reports.
<!-- /PROGRAMME-STATUS -->
