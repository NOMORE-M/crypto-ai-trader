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
- **W2 #512 DONE:** PR #512 is merged under collection-repair acceptance with known baseline; repository-wide quality remains non-green.
- **W2 #514 ACTIVE / PR #519 OPEN-DRAFT:** main `fb37eff0c017508676502c1c6c44c3d25cef3bbf`; owner-tested W2 code head `06a34827db7cc3b71599158d3f39f63b1444d307`; current W2 branch tip is a documentation-only descendant of that tested code head. W1 publisher branch `20fb297c62cffab28660cedccd3a1a90de8f3fa1` (253 ahead / 0 behind).
- **Latest W2 owner evidence:** Result 2 run `20261229T081108Z-1697102` tested the W2 head exactly (`EXPECTED_SHA=ACTUAL_SHA=06a348...`). Prechecks and publisher/fail-closed/W2-runner harnesses PASS.
- **Passed W2 gates:** scoped Ruff on nine Python paths; four focused modules separately (20/20, 26/26, 21/21, 103/103 = 170/170); same-run full-pytest baseline comparison (21 baseline / 0 new).
- **Mypy ownership result:** five-source W2 scoped mypy still exits 1 with four diagnostics. Publisher records `COLLECTED=4`, `ERRORS=4`: total 4, W2-owned 0, SHARED 0, UNKNOWN 0, OTHER_WORKER 4. Foreign paths/messages remain withheld from Result 2. A read-only import map is now committed at `docs/research/w2_514_mypy_import_provenance.md`: the graph reaches W1-owned `early_warning_threshold.py` and `exchanges/base.py`; exact per-error assignment remains unavailable to W2. The `--follow-imports=silent` option follows imports but suppresses their errors; a five-root use could hide W2 transitive errors too. The note proposes a supplemental W2-closure command with all 12 W2-owned roots explicit, but it is not executed or an accepted gate. The original mypy command remains FAIL; no W2 source fix is inferred.
- **Repository state:** repository Ruff (18 findings), global mypy (31 errors) and full pytest (1,174 collected / 1,120 passed / 53 failed / 1 skipped) remain FAIL. No repository-green claim.
- **Baseline inventory:** `docs/research/w2_514_baseline_failure_inventory.md` records the 21-name historical W2 failure inventory; the live same-run comparator reports aggregate counts (21 / 0). The mypy import/dependency map is `docs/research/w2_514_mypy_import_provenance.md`; formal W1 handoff is `docs/coordination/handoffs/H-W2-to-W1-025-mypy-import-provenance.md`.
- **Latest combined owner invocation:** W2-only Result 2 run `20261229T105844Z-1724212` (10:58:44 UTC), report blob `f95bee018868611df6c2d7ab09096255615db3b2`, invocation main `fb37eff0c017508676502c1c6c44c3d25cef3bbf`. PRECHECK_STATUS=FAIL; the candidate publisher regression harness alone failed (exit 1); all other listed prechecks passed. VM invocation exit 126; W2 BRANCH=RUN_NOT_STARTED; expected/actual SHA not reported. No W2 Ruff/mypy/pytest/baseline stage ran; those results are NOT_AVAILABLE for this attempt.
- **W1-owned precheck blocker:** PR #521 is OPEN/DRAFT at `20fb297c62cffab28660cedccd3a1a90de8f3fa1` (253 ahead / 0 behind main). Its latest commit changes only `docs/coordination/W1.md`; publisher blob `4a6bf793b0df48280f8c0a732e6ce10ee7c1c3f2` and harness blob `74e8aa100ce9fc08ae63eec0415d87f49da8a289` remain unchanged. W1's static Section 5 text audit is not a shell/harness execution and does not identify the failing fixture. W1 must inspect the owner-local `/tmp/vm_publisher_precheck.details.log` before the next combined batch. Formal W2 handoff: `docs/coordination/handoffs/H-W2-to-W1-027-latest-publisher-harness-precheck-blocked.md`.
- **Scope and safety:** no W1 scripts/source edits by W2; no indicators, schema expansion, market data, owner data, model training, calibration fitting, threshold selection, promotion, testnet or live activity. #495/#507/#510/#484 remain parked.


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

<!-- W2-STATUS -->- **Latest combined owner invocation:** W2-only Result 2 run `20261229T105844Z-1724212` (10:58:44 UTC), report blob `f95bee018868611df6c2d7ab09096255615db3b2`, invocation main `fb37eff0c017508676502c1c6c44c3d25cef3bbf`. PRECHECK_STATUS=FAIL; the candidate publisher regression harness alone failed (exit 1); all other listed prechecks passed. VM invocation exit 126; W2 BRANCH=RUN_NOT_STARTED; expected/actual SHA not reported. No W2 Ruff/mypy/pytest/baseline stage ran; those results are NOT_AVAILABLE for this attempt.
- **W1-owned precheck blocker:** PR #521 is OPEN/DRAFT at `20fb297c62cffab28660cedccd3a1a90de8f3fa1` (253 ahead / 0 behind main). Its latest commit changes only `docs/coordination/W1.md`; publisher blob `4a6bf793b0df48280f8c0a732e6ce10ee7c1c3f2` and harness blob `74e8aa100ce9fc08ae63eec0415d87f49da8a289` remain unchanged. W1's static Section 5 text audit is not a shell/harness execution and does not identify the failing fixture. W1 must inspect the owner-local `/tmp/vm_publisher_precheck.details.log` before the next combined batch. Formal W2 handoff: `docs/coordination/handoffs/H-W2-to-W1-027-latest-publisher-harness-precheck-blocked.md`.

- **W2 #512 DONE:** PR #512 is merged under collection-repair acceptance with known baseline; repository-wide quality remains non-green.
- **W2 #514 ACTIVE / PR #519 OPEN-DRAFT:** main `fb37eff0c017508676502c1c6c44c3d25cef3bbf`; owner-tested W2 code head `06a34827db7cc3b71599158d3f39f63b1444d307`; current W2 branch tip is a documentation-only descendant of that tested code head. W1 publisher branch `20fb297c62cffab28660cedccd3a1a90de8f3fa1` (253 ahead / 0 behind).
- **Latest W2 owner evidence:** Result 2 run `20261229T081108Z-1697102` tested the W2 head exactly (`EXPECTED_SHA=ACTUAL_SHA=06a348...`). Prechecks and publisher/fail-closed/W2-runner harnesses PASS.
- **Passed W2 gates:** scoped Ruff on nine Python paths; four focused modules separately (20/20, 26/26, 21/21, 103/103 = 170/170); same-run full-pytest baseline comparison (21 baseline / 0 new).
- **Mypy ownership result:** five-source W2 scoped mypy still exits 1 with four diagnostics. Publisher records `COLLECTED=4`, `ERRORS=4`: total 4, W2-owned 0, SHARED 0, UNKNOWN 0, OTHER_WORKER 4. Foreign paths/messages remain withheld from Result 2. A read-only import map is now committed at `docs/research/w2_514_mypy_import_provenance.md`: the graph reaches W1-owned `early_warning_threshold.py` and `exchanges/base.py`; exact per-error assignment remains unavailable to W2. The `--follow-imports=silent` option follows imports but suppresses their errors; a five-root use could hide W2 transitive errors too. The note proposes a supplemental W2-closure command with all 12 W2-owned roots explicit, but it is not executed or an accepted gate. The original mypy command remains FAIL; no W2 source fix is inferred.
- **Repository state:** repository Ruff (18 findings), global mypy (31 errors) and full pytest (1,174 collected / 1,120 passed / 53 failed / 1 skipped) remain FAIL. No repository-green claim.
- **Baseline inventory:** `docs/research/w2_514_baseline_failure_inventory.md` records the 21-name historical W2 failure inventory; the live same-run comparator reports aggregate counts (21 / 0). The mypy import/dependency map is `docs/research/w2_514_mypy_import_provenance.md`.
- **Scope and safety:** no W1 scripts/source edits by W2; no indicators, schema expansion, market data, owner data, model training, calibration fitting, threshold selection, promotion, testnet or live activity. #495/#507/#510/#484 remain parked.

