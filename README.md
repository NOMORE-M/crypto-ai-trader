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
| `learning_application.py` | Labels, training/evaluation APIs, model registry, scheduler, and local runtime/dashboard library. The launch command is `scripts/runtime/run_application.py`. |
| `sqlite_maintenance.py` | Importable SQLite integrity, backup and read-only maintenance library; its CLI lives in `scripts/maintenance/sqlite_maintenance.py`. |

The primary production modules live under `src/crypto_trader/`. Research-only evaluators and experiments must remain separate from production routing and promotion.


## Repository layout

| Location | Sole responsibility |
|---|---|
| `src/crypto_trader/` | Importable application and domain libraries. No standalone command dispatchers. |
| `scripts/validation/` | The one full quality runner, exact-ref VMware orchestrator, shared ref helper and append-only VM-results publisher. |
| `scripts/runtime/` | Local paper application launch command; not invoked by validation. |
| `scripts/maintenance/` | Explicit repository cleanup and SQLite maintenance CLI entrypoints. |
| `scripts/evidence/` | Bounded evidence utilities; the TOWNS runner remains hard-locked. |
| `scripts/research/` | Synthetic/research/report command-line tools, separate from production inference and promotion. |
| `tests/` | All Python tests; script-specific tests live in `tests/scripts/`, shell regressions in `tests/shell/`. |
| `.github/workflows/` | GitHub-hosted orchestration only; the owner VMware runner remains the validation authority. |
| `docs/` | Contracts, research and operator runbooks; no executable script source. |

Start with [the script catalogue](scripts/README.md). There is one canonical
quality runner: `bash scripts/validation/run_tests.sh`. The VM orchestrator
calls that same branch-local runner at each exact ref.

## Safety configuration

Retain these effective settings:

- `TRADING_MODE=paper`
- `LIVE_TRADING_ENABLED=false`
- `APP_MODEL_TRAINING_ENABLED=false`
- `APP_HISTORY_BOOTSTRAP_ENABLED=false`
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

Owner VMware is the authoritative environment for repository validation. Hosted GitHub Actions are not an acceptance substitute. Required final checks are `ruff check .`, strict `mypy`, full `pytest --cov=crypto_trader --cov-report=term-missing`, shell syntax checks and the shell regression harnesses, all driven by `bash scripts/validation/run_tests.sh`.

The single VMware orchestrator `scripts/validation/vm_test.sh` checks exact remote branch heads in detached worktrees. Use the exact `--no-merge` command for validation. Do not clean/reset an owner's checkout or remove untracked files to make it appear tidy.

## AI team identity

Roles, authority, current assignments, member queues and handoffs are stored in Git on [`ai/team`](https://github.com/NOMORE-M/crypto-ai-trader/tree/ai/team) and the per-member branches listed there. From an assigned work/identity branch, any AI member can run:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

This resolves the member from the current Git branch and displays its current role/task. From an unassigned branch such as `main`, add `--member <id>` after `whoami`. The resolver is read-only; task work remains on the existing PR branches. `vm-results` stays dedicated to append-only validation reports.

## Project documentation

- [Agent and repository workflow](AGENTS.md)
- [Model signal and surge-evaluation contract](docs/contracts/model_signal.md)
- [Backtest API contract](docs/contracts/backtest_api.md)
- [Change history](docs/CHANGE_HISTORY.md)
- [Quality-repair acceptance rules](docs/coordination/QUALITY_REPAIR.md)
- [Shared team roster and policy](https://github.com/NOMORE-M/crypto-ai-trader/tree/ai/team)
- [Cross-member dependency register](https://github.com/NOMORE-M/crypto-ai-trader/blob/ai/team/QUEUE.md)
- [Sole implementation worker state and handoff](https://github.com/NOMORE-M/crypto-ai-trader/tree/ai/member/worker-1)
- [Corporate-action catalogue contract](docs/CORPORATE_ACTION_CATALOGUE.md)
- [Local paper-soak runbook](docs/LOCAL_PAPER_SOAK_RUNBOOK.md)
- [Archived task-board history](docs/archive/COORDINATION-20261225.md)
- [Archived handover history](docs/archive/NEXT_SESSION_HANDOVER-20261225.md)

## Programme status — current delivery and gates

<!-- PROGRAMME-STATUS -->
- **Worker model:** `worker-1` is the sole implementation worker. Legacy `w1/*` and `w2/*` branches map to that identity; there is one task, branch and worktree at a time. Former `worker-2` is retired.
- **Active implementation:** REPO-LAYOUT-529 is active on the sole worker. Script/test and CLI boundaries are being consolidated; no product/trading behavior change is in scope.
- **Latest completed deliverable:** SEQALERT-454-SYNTHETIC / PR #527 is merged. Its deterministic synthetic comparison passed exact-head owner VMware validation (1,266 passed / 1 skipped); it selected no detector-policy winner or production threshold and makes no market-performance claim.
- **PR and branch hygiene:** seven redundant/superseded task refs were removed, leaving a stable 10-ref baseline (seven permanent refs and three explicitly preserved historical refs). The live inventory is currently 11 because the authorised `worker/repo-layout-cleanup-20270102` task branch is active. Always refresh live PR and branch inventories before acting.
- **Research follow-ups:** #454's synthetic slice is complete; empirical follow-up requires separate authorisation. #486's synthetic formula contract is delivered; empirical incremental value remains NOT_EVALUABLE. Neither is an active worker assignment.
- **Data and governance gates:** #347 admits zero historical exact ordinary-crypto Q_t rows. #94 is OPEN / NOT ACCEPTED (Stage A HOLD; Stage B BLOCKED). #376's code hard-lock and offline regressions are complete, but the runner remains hard-locked pending owner-approved trust root/issuer, rotation/revocation, authoritative attestation location and durable one-shot nonce authority.
- **Repository structure:** the script/test consolidation is active under issue #529. The target layout and one-runner contract are documented above; source-module decomposition remains behavior-preserving and staged.
- **Quality acceptance:** the latest accepted candidate passed repository Ruff, strict mypy, full pytest and fail-closed shell regression. A prior exact-head result is not a substitute for validation of a future changed head.
- **Evidence limit:** synthetic results establish test/evaluator correctness only. Real-market early-warning lift, entry EQ, false-alert performance, calibration and profitability remain NOT_EVALUABLE.
- **Safety:** paper only; `APP_MODEL_TRAINING_ENABLED=false`; `LIVE_TRADING_ENABLED=false`; private credentials blank; TOWNS real-data runner hard-locked.
- **Canonical sources:** [AGENTS.md](AGENTS.md) for mission, engineering and safety rules; [ai/team](https://github.com/NOMORE-M/crypto-ai-trader/tree/ai/team) for shared roster/policy; [worker-1 identity state](https://github.com/NOMORE-M/crypto-ai-trader/tree/ai/member/worker-1) for the sole worker's assignment and handoff; [vm-results](https://github.com/NOMORE-M/crypto-ai-trader/tree/vm-results) for append-only validation evidence.
<!-- /PROGRAMME-STATUS -->
