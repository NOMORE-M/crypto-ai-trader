# Crypto AI Trader

A local-first cryptocurrency market-intelligence, prediction and paper-trading platform. Development and the first runtime are based in Australia; market analysis is global.

**Operating boundary:** public market data and simulated paper execution only. Live trading is not implemented, cannot be enabled through configuration, and requires a separate owner-approved review.

## 1. Product objective

Build a reliable local application that:

1. Discovers eligible instruments dynamically across supported crypto markets.
2. Collects and stores market history while the application operates.
3. Produces calibrated, multi-horizon upward-surge assessments for LONG / NO TRADE paper decisions.
4. Applies an independent risk gate before simulated execution.
5. Manages paper orders, fills, positions, protective exits and accounting.
6. Records outcomes and trains/evaluates candidate models using point-in-time data.
7. Exposes the actual system state through a local, read-only operator dashboard.

Predictions are probabilistic. The system must account for fees, spread, slippage, liquidity and execution assumptions. No return or accuracy is guaranteed.

### Initial scope

| Area | Decision |
|---|---|
| Operating environment | Local Ubuntu/VMware PC, initially operated from Australia |
| Market coverage | Global cryptocurrency instruments discovered from registered adapters; Australia is not an asset-universe filter |
| Initial execution venue | Binance Australia is the intended account-specific venue, subject to separate product, account and private-API verification |
| Current market-data adapter | Public Binance Spot endpoints; this does not verify Binance Australia private endpoints or order support |
| Quote currency | USDT paper wallet by default; market collection supports a quote list or all discovered quote assets |
| Instrument universe | Dynamically discovered; no permanent hardcoded coin allowlist |
| Runtime | Local-first; extra exchange adapters and feature providers are injectable through the five-module runtime |
| Trading | Paper only; live mode is rejected and unavailable |

Do not use VPNs, proxies or misleading location information to bypass geographic, legal or service restrictions. A configurable endpoint does not establish service availability in a jurisdiction.

## 2. Current delivery status

**Current objective — validate the integrated local paper application after the initial full-universe history bootstrap, then complete a controlled paper soak.** The five production modules are implemented and integrated on `main`. The next release gates are a successful version-3 training run on the owner's data, continued data-quality/reconciliation monitoring and a recorded 72-hour paper soak.

| Capability | Current state |
|---|---|
| Five-module application | Integrated on `main` |
| Public market data | Binance Spot adapter implemented; multi-venue adapter registry and multi-quote discovery supported, additional venue adapters still need to be supplied |
| Historical data | SQLite persistence and progressive, resumable bootstrap; validates UTC candle cadence and distinguishes exchange-verified no-trade intervals from unresolved gaps without fabricating candles |
| Prediction and decisions | Multi-horizon upward-surge forecasts, after-cost LONG-only paper policy and independent risk gate implemented |
| Paper execution | Persistent paper ledger, order/fill lifecycle, fee/slippage assumptions, protective exits, halt and reconciliation implemented |
| Learning | Future-only labels, purged chronological splits, variable named feature schemas, model-family artifact adapters, validation-only calibration, held-out evaluation and gated SQLite registry implemented |
| Runtime and dashboard | Local scheduler, startup factory and loopback-only GET dashboard implemented |
| Owner-PC validation | On 12 December 2026 the local bootstrap completed for all 540 discovered instruments: 526 met the 30,000-candle target, 14 exhausted available history and 0 remained pending; a sustained 72-hour soak is not yet verified |
| Extensible data/model inputs | Source-neutral versioned observations, namespaced feature-provider interfaces and versioned model-family adapters are implemented; no on-chain, funding, sentiment or news feed is connected by default |
| Owner-data model | No model trained and promoted from the owner's complete local history has yet been verified |
| Live execution | Not implemented; remains locked |

The progressive history bootstrap targets **30,000 completed candles per instrument** by default. Off-boundary timestamps, irregular cadence, duplicates, unfinished candles and unresolved missing intervals prevent a series from being treated as complete. A missing Binance kline range alone does not prove that the market was inactive: the gap-aware bootstrap checks the public aggregate-trades endpoint. Only a successfully verified interval with no aggregate trades is recorded in `market_inactive_intervals`, separately from `market_candles`; no synthetic OHLCV candles are inserted. A positive aggregate-trade result or a verification error leaves the gap unresolved. Fully covered verified-inactivity intervals are reported as the `verified_inactivity` quality warning and counted as `verified_inactive_candles`; unresolved gaps remain blocking. Historical feature lookbacks require contiguous real candles, and outcome windows crossing missing-candle intervals are excluded.

The example scheduled-training batch defaults to 30 instruments per run (`APP_MODEL_TRAINING_MAX_INSTRUMENTS=30`); with the 20% instrument holdout, six are reserved for unseen-asset testing and 24 remain for fitting and calibration. The scheduled splitter withholds 20% of selected instruments from fitting and calibration, and promotion requires at least five training instruments plus one unseen test instrument. Bootstrap completion records whether an instrument met the 30,000-candle target or the exchange exhausted the requested history window; a short available history is not reported as target-met. The dashboard reports the latest audit counts and bootstrap disposition. Normal rolling market collection continues separately from the historical bootstrap.

The outcome-sampling method is now version **3**. It preserves the distinction between unresolved candle gaps and usable contiguous label windows, and the version is part of the training fingerprint and model-compatibility checks. Historical model artifacts using outcome-sampling versions 1 or 2 remain readable for audit but are not eligible for current promotion or routing; the new runtime must produce a fresh version-3 training summary before model readiness can be reconsidered.

The operator surface includes a read-only paper-ledger reconciliation endpoint and dashboard panel, so the consistency audit is visible during runtime.

**Owner-PC checkpoint (12 December 2026, approximately 01:28 UTC).** The local `/api/history-bootstrap` endpoint reported `completed`: 540/540 instruments accounted for, 526 target-met, 14 available-history-exhausted and 0 pending. The `/api/health` snapshot showed the scheduler and protective-exit monitor running, paper mode enabled, live trading disabled and zero protective-monitor errors. Its last persisted cycle showed 50 instruments processed, 400 `NO_TRADE` decisions, no directional decisions, no orders and zero cycle errors. The `/api/training` snapshot was still the earlier run from 00:21–00:41 UTC, with outcome-sampling version 2, six candidates registered and none promoted; it predates the version-3 code and is not evidence of a post-update training result. A new version-3 training result and the 72-hour soak remain to be verified.

### Immediate acceptance sequence

1. Pull the latest `main`, install the project and pass Ruff, mypy and pytest.
2. Start the application locally with the safe paper settings.
3. Confirm market discovery and historical-bootstrap progress; inspect errors and SQLite growth.
4. Confirm the paper-ledger reconciliation endpoint reports `consistent: true` and no issues.
5. Allow local history to accumulate; verify training attempts and per-horizon sample counts.
6. Promote no model unless its upward-surge calibration and held-out quality gates pass. Each horizon becomes eligible for LONG-only paper entries as soon as its own upward-surge model is promoted; other horizons remain NO_TRADE while they train.
7. Complete the sustained paper soak described in the [operator runbook](docs/LOCAL_PAPER_SOAK_RUNBOOK.md).

Market observations and feature providers are extensible: an adapter can persist arbitrary timestamped JSON data, a provider can derive namespaced numeric features, and the model artefact records the exact input feature schema. Model-family adapters let additional inference algorithms be loaded through the same promotion gate. New integrations must still be implemented and validated before they supply real data.

The market universe can be configured with `APP_MARKET_QUOTE_ASSETS=USDT,USDC` or `APP_MARKET_QUOTE_ASSETS=*`; use `APP_EXCHANGE_ID=*` to discover from every registered adapter. The paper wallet itself remains single-quote (`PAPER_TRADING_QUOTE_ASSET`): other quote markets are collected and modelled but cannot submit paper orders into that wallet.

Synthetic examples in automated tests verify the training implementation; they are not owner market data and are not evidence of a profitable or production-ready model.

## 3. Five-module architecture

There are exactly five primary production Python implementation files. Keep new trading-engine functionality inside the assigned file; do not add one-off production scripts for features, indicators, strategies, adapters or dashboard components.

| Module | Primary file | Responsibility |
|---|---|---|
| 01 FOUNDATION | `src/crypto_trader/foundation.py` | Settings, secret handling, shared domain models, protocols, clocks, logging and shared validation helpers |
| 02 MARKET INTELLIGENCE | `src/crypto_trader/market_intelligence.py` | Exchange adapters, dynamic instrument discovery, observations, historical storage, UTC candle-boundary/cadence and gap validation, features and context |
| 03 AI PREDICTION & DECISION-MAKING | `src/crypto_trader/ai_prediction_decision.py` | Forecast validation, horizons, direction policy, opportunity assessment and independent risk gate |
| 04 TRADING & EXECUTION | `src/crypto_trader/trading_execution.py` | Paper orders, matching, fills, portfolio, positions, protective exits, halt and ledger reconciliation |
| 05 LEARNING & APPLICATION | `src/crypto_trader/learning_application.py` | Labels, temporal splits, training/evaluation, model registry, orchestration, local runtime and read-only dashboard |

### Runtime flow

```text
FOUNDATION
  ↓ shared settings, contracts and domain types
MARKET INTELLIGENCE
  ↓ discovered instruments, validated observations and stored history
AI PREDICTION & DECISION-MAKING
  ↓ calibrated forecast and cost-aware trade proposal
INDEPENDENT RISK GATE
  ↓ approve or reject the proposed paper order
TRADING & EXECUTION
  ↓ persistent simulated fills, positions, P&L and protective exits
LEARNING & APPLICATION
  ↓ orchestration, future outcome labels, model evaluation and monitoring
```

A prediction is not an order or a risk approval. The production paper policy uses upward-only surge probability and an after-cost positive expected-return check; it never opens SHORT positions. Every order must pass the independent risk gate. Each horizon abstains with NO_TRADE until that horizon has a calibrated, promoted upward-surge model. The other horizons do not block it.

## 4. Architecture and safety rules

1. Keep the five primary production modules as listed above. Supporting configuration, documentation, tests and workflows are allowed.
2. Shared interfaces and common domain primitives belong in FOUNDATION. Preserve clear ownership and avoid circular imports.
3. Use `Decimal` for monetary quantities and timezone-aware UTC timestamps at module boundaries.
4. Validate instrument capabilities before proposing or executing a direction. Binance Spot does not support short positions.
5. Upward-surge paper entries require a current upward-only calibrated model for that horizon, fresh quality-checked inputs, a surge probability above threshold, positive expected return after estimated round-trip costs and independent risk approval.
6. Risk approval is independent from prediction. Risk limits cannot be changed or bypassed by the model.
7. Use idempotent `client_order_id` values for order submission and reconciliation.
8. Use future-only labels, chronological validation, purging of overlapping outcome windows, validation-only calibration and untouched held-out testing.
9. Promote models only through the configured evidence gates. Model training cannot enable live trading.
10. Never commit secrets, API credentials, local databases, research exports or private trading data.
11. Keep local databases separate: market history, paper ledger, application audit and model registry.
12. Do not claim a feature, external service or test works unless the relevant check has actually passed. Record limitations as well as successes.

## 5. Shared module contracts

- **FOUNDATION:** `AppSettings`, `SecretValue`, `Instrument`, `MarketTicker`, `TradeDirection`, order/risk dataclasses and the `MarketDataSource`, `MarketDataRepository`, `RiskGate` and `OrderExecutor` protocols.
- **MARKET INTELLIGENCE:** `MarketIntelligenceModule`, `MarketExchangeAdapter`, `ExchangeAdapterRegistry`, `BinanceSpotAdapter`, `HistoricalMarketDataRepository`, `MarketDataQualityValidator`, `DataQualityReport`, `MarketAnalysis` and the SQLite market store.
- **AI PREDICTION:** `AIPredictionDecisionModule`, `PredictionFeatures`, `PredictionModel`, `ModelForecast`, `TradeDecisionEngine` and `IndependentRiskManager`.
- **TRADING & EXECUTION:** `TradingExecutionModule` implements the shared order executor. The paper module includes a read-only reconciliation API for local ledger checks.
- **LEARNING & APPLICATION:** `HistoricalOutcomeLabeler`, `TemporalDatasetSplitter`, `LinearModelTrainer`, `ForecastEvaluator`, `SQLiteModelRegistry`, `LocalApplicationOrchestrator`, `LocalApplicationRuntime` and `LocalDashboardServer`.

Important behaviour:

- `AppSettings.from_env()` loads local `.env` values without overriding process environment variables; passing an explicit mapping makes tests deterministic.
- `AppSettings.safe_summary()` is the supported safe configuration summary. Never serialize raw settings or secret values.
- Market-data ingestion is read-only and separate from order execution.
- The paper ledger is separate from market history and is reconciled read-only.
- The dashboard binds only to `127.0.0.1` or `::1`, accepts GET requests only, and exposes no order or live-mode controls.
- Each configured horizon is evaluated independently. A promoted upward-surge model may trade LONG in paper mode while the remaining horizons continue training; missing horizons remain NO_TRADE.

## 6. Complete tracked file map

The following table matches the tracked files on `main`. Update it in the same commit whenever a tracked file is added, removed or moved.

| Path | Purpose |
|---|---|
| `README.md` | Current objective, architecture, safety boundaries, file map and handover |
| `.env.example` | Safe runtime configuration example; contains no real credentials |
| `.gitignore` | Excludes environments, secrets, caches and all local `data/` artefacts |
| `pyproject.toml` | Package metadata, runtime/dev dependencies, CLI entry point, pytest, Ruff and mypy configuration |
| `src/crypto_trader/__init__.py` | Package initializer and version |
| `src/crypto_trader/foundation.py` | Primary module 01 |
| `src/crypto_trader/market_intelligence.py` | Primary module 02 |
| `src/crypto_trader/ai_prediction_decision.py` | Primary module 03 |
| `src/crypto_trader/trading_execution.py` | Primary module 04 |
| `src/crypto_trader/learning_application.py` | Primary module 05 |
| `src/crypto_trader/sqlite_maintenance.py` | Supporting offline SQLite integrity, backup and backup-verification CLI; not a sixth primary module |
| `tests/test_platform.py` | Cross-module contracts, FOUNDATION configuration, domain and safety tests |
| `tests/test_market_intelligence.py` | Market adapter, storage, quality, features, WebSocket and opt-in connectivity tests |
| `tests/test_ai_prediction_decision.py` | Forecast validation, decisions, costs, capabilities and independent risk-gate tests |
| `tests/test_trading_execution.py` | Paper order lifecycle, accounting, protective exits, halt and reconciliation tests |
| `tests/test_learning_application.py` | Labels, temporal validation, training, registry, orchestration, runtime and dashboard tests |
| `tests/test_sqlite_maintenance.py` | Offline SQLite store verification, backup manifests and CLI tests |
| `tests/test_sqlite_startup_integrity.py` | Bounded SQLite startup verification and database-integrity failure tests |
| `docs/LOCAL_FIRST_ARCHITECTURE_RESEARCH.md` | Local-first architecture, integration constraints, data/model storage and phased acceptance research |
| `docs/LOCAL_PAPER_SOAK_RUNBOOK.md` | Local installation, paper-mode checks, monitoring, bootstrap and soak procedure |
| `docs/DIRECTION_FEATURE_RESEARCH.md` | Post-integration feature/data/model research backlog; not a current release blocker |
| `docs/UPWARD_SURGE_FEATURE_RESEARCH.md` | Evidence review and prioritised feature programme for the current upward-only surge target |
| `docs/multi_strategy_research_specification.md` | Draft multi-strategy research specification; not an approved strategy implementation |
| `.github/workflows/quality.yml` | Main-only CI matrix: Ruff, strict mypy and pytest on Python 3.11/3.12 |
| `.github/workflows/binance-public-connectivity.yml` | Manually triggered, credential-free, read-only public Binance smoke test |

## 7. Local setup and quality checks

Python 3.11 or newer is required. Python 3.12 is the preferred local validation target.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp -n .env.example .env
```

Review the safe settings before startup. Keep:

- `TRADING_MODE=paper`
- `LIVE_TRADING_ENABLED=false`
- `APP_DASHBOARD_HOST=127.0.0.1`
- Binance API credentials blank

Run from the repository root:

```bash
ruff check .
mypy src
python -m pytest -q
```

The opt-in public connectivity test is separate from the normal suite:

```bash
BINANCE_PUBLIC_INTEGRATION=1 python -m pytest -q -m integration tests/test_market_intelligence.py
```

It uses public market-data endpoints only. It requires no credentials and cannot place, amend or cancel orders.

## 8. Local operation and monitoring

Use the full [local paper runtime and soak-test runbook](docs/LOCAL_PAPER_SOAK_RUNBOOK.md) for installation, startup, monitoring, restart and soak procedures.

Start the application with either:

```bash
crypto-ai-trader
# or
python -m crypto_trader.learning_application
```

The runtime uses separate local SQLite stores under the git-ignored `data/` directory:

| Database | Purpose |
|---|---|
| `data/market_data.sqlite3` | Tickers and historical candles |
| `data/paper_trading.sqlite3` | Simulated account, orders, fills, positions and ledger |
| `data/application.sqlite3` | Cycles, decisions, issues and runtime state |
| `data/model_registry.sqlite3` | Model candidates, active models and version history |

Open the local dashboard at [http://127.0.0.1:8765](http://127.0.0.1:8765). Its GET-only endpoints are:

- `/api/health` — scheduler, model readiness and paper/live mode.
- `/api/cycles` — recent application cycles and error counts.
- `/api/decisions` — recorded decisions and order outcomes.
- `/api/history-bootstrap` — discovered/completed/pending history bootstrap state.
- `/api/training` — last training attempt and per-horizon sample counts.
- `/api/models` — registered model versions and states.
- `/api/reconciliation` — read-only paper-ledger consistency and audit counts.
- `/api/portfolio` — paper-account equity, cash, total/realised/unrealised P&L, fees, open positions and recent closed positions.

**Cold start:** no current upward-only surge model is expected on a new installation. The application keeps collecting history and running its paper cycle. Each horizon remains NO_TRADE until its own model is calibrated and passes held-out promotion; the first promoted horizon can begin LONG-only paper trading without waiting for the others. Legacy artifacts used the older bidirectional surge label and are not eligible for the current strategy. Do not weaken sample, calibration, risk or promotion gates to make a model appear ready.

**Paper soak:** target a continuous 72-hour observation period after initial bootstrap is progressing reliably. Record the current commit, scheduler state, cycle progression, errors, bootstrap progress, training status, per-horizon active model versions and ledger reconciliation. The first promoted upward-surge horizon may enter paper trading while other horizons continue training. A model promotion is not a prerequisite for demonstrating stable data collection and paper-mode operation.

## 9. Verification and external connectivity

GitHub Actions runs the quality workflow on every push to `main`, on Python 3.11 and 3.12. The workflow runs Ruff, strict mypy and pytest with coverage. Use the [main quality workflow](https://github.com/NOMORE-M/crypto-ai-trader/actions/workflows/quality.yml) for the authoritative result for the latest commit; do not treat a previous green run as verification of later changes.

The latest code-only baseline, [`5997353`](https://github.com/NOMORE-M/crypto-ai-trader/commit/59973533ba2fecd1591905f219894495b7165d24), passed Actions run [48912831692](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48912831692) on Python 3.11 and 3.12. Ruff, strict mypy and pytest all passed in both jobs. This run verified the gap-aware outcome-sampling version change merged in [PR #31](https://github.com/NOMORE-M/crypto-ai-trader/pull/31); the related verified-market-inactivity/bootstrap work was merged in [PR #30](https://github.com/NOMORE-M/crypto-ai-trader/pull/30). The README and operator-runbook update in [PR #32](https://github.com/NOMORE-M/crypto-ai-trader/pull/32) passed its pull-request quality matrix and the post-merge `main` quality workflow (runs [48914029921](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48914029921) and [48914124077](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48914124077), respectively).

**Connectivity evidence (location-specific):** the Australian VMware Ubuntu public Spot check was reported as passing on 9 December 2026 (`1 passed, 64 deselected`). A separate GitHub-hosted US West run received HTTP 451 on its first `exchangeInfo` request; its response body was not captured, so the precise reason is unknown. Neither result verifies Binance Australia private account APIs, private order placement, sustained WebSocket reliability or additional providers.

## 10. Short-lived development branches and handover

`main` is the permanent integration branch. Development branches are temporary workspaces: create them when a task benefits from isolation, merge completed and verified work into `main`, then delete the branch. Do not keep merged or inactive development branches around.

1. Fetch and fast-forward `main` before starting a task.
2. For isolated work, create a short-lived `feature/<task>` or `fix/<task>` branch from the updated `main`. Small, low-risk documentation changes may be committed directly to `main` when appropriate.
3. Inspect the relevant production module and tests before editing. Preserve shared contracts and the five-module boundary.
4. Run Ruff, strict mypy and pytest. Review the diff and verify the GitHub Actions result before merging.
5. Merge the completed branch into `main` (prefer a reviewed pull request when practical).
6. After the merge succeeds, switch back to `main`, pull the merged result, then delete both the remote branch and the local branch. Never reuse a completed branch for another task.
7. Update this README and the operator runbook when their instructions or status change. Repair or revert failed work; do not leave abandoned branches as a substitute for resolving it.

`main` should be the only permanent remote branch. Use an annotated tag only when a specific historical snapshot is worth preserving; tags are not development workspaces and do not replace branch deletion.

The closed, unmerged PR #7 snapshot is preserved by the annotated tag `archive/market-intelligence-pr-7` at commit `6c715a4744ee874cfec6979cc81c9ae3395f84f1`; its former `feature/market-intelligence` branch has been deleted. The archived work includes versioned market-data provenance/raw-event contracts, append-only SQLite event storage, bounded replay and raw Binance REST/ticker-stream capture. Do not merge the snapshot wholesale or reset `main` to it. Any reuse must be a separately reviewed selective port, including backup and migration review for the additive SQLite event table. Keep the tag only as long as this historical work remains useful to recover or inspect.

## 11. Local-first architecture research

The self-hosted design, current integration gaps, local data/model strategy and phased acceptance criteria are documented in [Local-first architecture research and integration plan](docs/LOCAL_FIRST_ARCHITECTURE_RESEARCH.md). The application is designed to avoid paid data vendors, hosted databases and hosted AI APIs. Public exchange market data still requires a network connection to the exchange itself.

## 12. Remaining work

**Required before the first sustained paper test**

- Confirm a new training run reports `outcome_sampling_method_version: 3`; review labelled and non-overlapping examples, calibration class counts, ECE, held-out Brier skill and the per-horizon promotion decisions.
- Investigate any `candidate_rejected` result from its recorded gates; do not lower calibration, class-balance, held-out or risk thresholds to force readiness.
- Review the 14 `available_history_exhausted` instruments' actual closed-candle counts before relying on them for training; continue monitoring for newly discovered instruments and retryable request failures.
- Confirm paper-ledger reconciliation remains `consistent: true` with no issues during normal cycles.
- Verify safe recovery from restart, transient network failure and unavailable market data; preserve and verify backups of all four SQLite stores.
- Complete and record the continuous 72-hour paper soak.

**Later improvements, only after the end-to-end baseline is stable**

- Drift monitoring and an evidence-based model rollback policy.
- Expanded point-in-time feature and data families from `docs/DIRECTION_FEATURE_RESEARCH.md`.
- Strategy diversification research from `docs/multi_strategy_research_specification.md`.
- Additional market-data and execution venues after separate adapter, service-availability and compliance review.

Do not begin live trading as part of these tasks. Live execution remains outside the current implementation and requires a separately reviewed owner-approved release.
