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
- **W2 #489 ACTIVE:** [PR #493](https://github.com/NOMORE-M/crypto-ai-trader/pull/493), branch `w2/qt-onset-observability-20261227`, synchronized with current main `843f476b75bbaf817c8de2c945bfa21cfaaa1868` by two-parent merge commit `ade6fc600f422133ac88d553783948abf0efd1c5` (original task base `14ae7e4a71a13a66ecdb87adfc384a53d0aaa8ce`). The PR diff remains W2-only. Adds outcome-only open-through/intrabar onset strata and a synthetic observability calculator; it separates the structural 5m no-lead ceiling from downstream forecast-availability delay and warning-to-actionable-entry conversion. Existing labels, v1/v2 features, model forms, family-wide false-alert budget and production paths remain unchanged.
- **W2 #489 validation status:** GitHub static audit only; source and tests are 684 / 718 lines at the audited head, maximum line lengths 94 / 96, all functions below 150 lines. No pytest, Ruff or mypy was run or claimed. Exact-current-main and exact-final-head owner VMware `--no-merge` validation is pending.
- **W2 #489 evidence limit:** #347 still has zero admitted exact historical ordinary-crypto Q_t rows. No empirical onset frequencies, observability rates, warning/actionable recall, lead or EQ conclusions are available; all strata remain NOT EVALUABLE pending admitted data and support.
- **Target-time contract:** Q_t target-touch intervals retain candle-open/close bounds (exact open when already through); tau-straddling labels/episodes remain censored; warning credit requires actual availability strictly before the lower bound. Warning recall stays separate from complete filled BUY actionable-entry recall (fee-inclusive, cap-respecting EQ < 1/3). Production surge-label v5 and forecast schema remain unchanged.
- **Safety:** synthetic/research and read-only diagnostics only. No owner data/runtime/store, capture, archive/backfill, public market-data calls, replay, training, calibration fitting, real-data threshold selection, OOS/economic evaluation, promotion, testnet or live activity. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; TOWNS runner hard-locked.
<!-- /W2-STATUS -->
