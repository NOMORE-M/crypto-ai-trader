# Crypto AI Trader

AI-powered cryptocurrency trading platform developed and initially operated from Australia, using global market intelligence and Binance Australia as the initial trading venue.

> **Project memory rule:** This README is the authoritative, version-controlled project handover document. Every code change must update the file map, current objective, implementation status, dependencies, and cross-conversation integration instructions in this file.

## 1. Project overview

Build a modular platform that discovers market opportunities, predicts potential price movements, evaluates LONG / SHORT / NO TRADE decisions, manages risk, executes autonomous paper trades, and improves its models through controlled evaluation.

Initial scope:

- **Operating location:** Australia for initial development and runtime. This is an operating-location decision, not a restriction on which crypto assets or markets may be analysed.
- **Market coverage:** global cryptocurrency assets and markets. Do not filter the market universe to Australian-listed assets or Australian trading venues.
- **Market data:** use suitable global external data sources through replaceable adapters, provided they are accessible from Australia and their service terms and applicable requirements permit the intended use.
- **Initial trading venue:** Binance Australia for the project's initial trade-execution integration. Keep market-data ingestion separate from execution; using global market data does not mean routing orders to those global venues.
- **Future trading venues:** add other execution venues only as a deliberate later expansion.
- **Default quote currency:** USDT, configurable where supported by the source and instrument.
- **Assets:** dynamically discovered and validated; no permanent hardcoded coin allowlist.
- **Runtime:** local VMware Ubuntu / PC initially, operated from Australia.
- **Trading mode:** paper trading first. Live trading remains **disabled and unavailable by default** until the owner explicitly approves a separately reviewed live-trading release.
- **Future direction:** portable deployment and additional execution venues/regions after the initial platform is proven.

Predictions are probabilistic, not guarantees. The system must measure predictive performance after fees, spread, slippage, liquidity and execution assumptions. No profit or prediction accuracy is guaranteed.

### Operating geography, market coverage, and portability

- **Initial operating location: Australia.** Development and the initial runtime are based in Australia. External data-source and exchange access must be evaluated from this runtime.
- **Global market intelligence:** the bot may discover and analyse global crypto assets and markets. Australia is not an asset, quote-currency, or market-universe filter. A market can be analysed without being eligible for execution through the initial trading account.
- **External data-source selection:** prefer reliable global sources that can be accessed from Australia and whose terms and applicable requirements permit the intended use. Preserve source, venue, product, instrument, quote currency, and event/receipt timestamps so observations from different venues are not conflated.
- **Initial execution venue:** Binance Australia is the intended initial venue for account-specific trading integration. The current MARKET INTELLIGENCE adapter uses public Binance Spot market-data endpoints; this does not establish that Binance Australia private account endpoints, order APIs, or every product are available. Validate those separately before any execution integration.
- **Future portability:** do not hardcode Australia, the United States, or another deployment country into exchange logic. Keep exchange REST and WebSocket base URLs configurable, as they already are through `BINANCE_REST_BASE_URL` and `BINANCE_WS_BASE_URL` in `.env.example`.
- A future country move must trigger a fresh review of local requirements, account eligibility, available exchange entity/services, supported products, and network reachability. A configurable endpoint is not permission to use a service in a jurisdiction where it is unavailable.
- Do not use VPNs, proxies, alternate routing, or misleading location data to bypass geographic or legal restrictions.
- **Connectivity evidence is location-specific.** GitHub Actions run [#1](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48237620227) ran from GitHub-hosted region `westus2` (US West) and received HTTP 451 on the first public `exchangeInfo` request. The response body was not captured, so the exact reason is unconfirmed. The owner's Australian VMware Ubuntu runtime subsequently passed the read-only public Binance Spot integration test; see the verification record below.


## 2. Current objective

**CURRENT OBJECTIVE — VALIDATE THE INTEGRATED LOCAL PAPER APPLICATION.** All five primary modules are implemented and integrated on `main`. The focus is now reproducible owner-PC installation, continuous accumulation of real market history, training/evaluation on the owner's persisted data, all-horizon model readiness, reliable paper execution and a sustained paper-soak. Do not divert into broad indicator optimisation or live-execution work before this end-to-end local validation is complete.

**Current integration state (2026-12-11):** all five primary modules are implemented and merged into `main` in dependency order. FOUNDATION PR #1, MARKET INTELLIGENCE PR #2, AI PREDICTION PR #4, TRADING & EXECUTION PR #8, and LEARNING & APPLICATION PR #5 are merged. The [local paper runtime and soak-test runbook](docs/LOCAL_PAPER_SOAK_RUNBOOK.md) now covers the owner-PC install and validation procedure. A progressive, resumable historical bootstrap is implemented: it rotates through the dynamically discovered active instrument universe, targets a configurable history window per instrument, persists completion markers and retries failures without discarding already saved pages. The default target is 30,000 one-minute candles and one instrument per application cycle. Owner-PC execution and full-universe completion are not yet verified. PR #7 (optional raw-event/history extension) was closed and deferred on 2026-12-11 to keep the project on one active branch. Its commits and diff remain available in the closed PR for future reference; they are not part of the integrated `main` baseline.

**After end-to-end completion:** expand historical/live datasets, implement and validate the broader feature universe in `docs/DIRECTION_FEATURE_RESEARCH.md`, discover useful feature interactions, compare stronger models, improve calibration and optimise net performance. The research document is a reference and future improvement backlog, **not** a requirement to implement every feature before completing the platform.

**Do not postpone time-sensitive data capture:** as soon as the existing collection pipeline is operational, continue storing available baseline data and preserve raw event timestamps. Historical order-book updates, trades, cancellations and some derivatives observations cannot be reconstructed later. Advanced data-source expansion and feature optimisation can follow the first complete paper-trading workflow.

**Permanent product objective:** a crypto-first, local-PC platform; global crypto market intelligence; Binance Australia as the intended initial execution venue subject to separate product/account/API verification; USDT default where supported; dynamic asset discovery; unrestricted surge-magnitude estimation without a hardcoded upper cap; multiple distinct opportunities in rolling 24–72 hour periods; independent LONG / SHORT / NO TRADE decisions; autonomous paper buying/selling; automated but controlled model improvement; and a future path to additional exchanges, markets and a standalone application. Predictions remain probabilistic. Live trading is locked until the owner explicitly approves a separate, reviewed release.

FOUNDATION PR [#1](https://github.com/NOMORE-M/crypto-ai-trader/pull/1) and MARKET INTELLIGENCE PR [#2](https://github.com/NOMORE-M/crypto-ai-trader/pull/2) have both been merged into `main` as merge commits, in dependency order. FOUNDATION merge commit: `5b5ebee36aba1167c8db2ef29043b9c6d28dd859`. MARKET INTELLIGENCE merge commit: `7fd93d1f17d4cb5dc60199ef71c9127d95682ee8`. The MARKET INTELLIGENCE implementation was based on FOUNDATION head `4b7bb2dff107e138bf592448643de4f5c794a87a`, preserving the shared-contract dependency.

MARKET INTELLIGENCE contains a read-only Binance Spot adapter, dynamic exchange/instrument registry, request pacing/retries, normalised ticker/order-book/OHLCV data, paginated historical retrieval, optional per-symbol WebSocket ticker streams, local SQLite history, candle quality validation, deterministic technical features, and market-regime context. Binance Spot is correctly marked as not supporting short positions. USDT remains the default quote asset; the discovered instrument universe is dynamic. Historical persistence is exposed through `HistoricalMarketDataRepository`, with SQLite as the initial local implementation.

**CI verified:** GitHub Actions run [48235630566](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48235630566) passed on Python 3.11 and 3.12 for the final MARKET INTELLIGENCE branch head `92584f2774e9ddb6e4ec2cb553187c7f11196b4f`. Ruff and strict mypy passed; the full suite reports 98 passed and 1 opt-in integration test skipped. Overall source coverage is 89%, and MARKET INTELLIGENCE coverage is 87%. A separate push-triggered quality run started after the merge.

The skipped test is an opt-in real Binance public-data smoke test. The manual workflow `.github/workflows/binance-public-connectivity.yml` is merged into `main`. The first manual run, [#1](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48237620227), failed on 2026-12-09 at `GET /api/v3/exchangeInfo` with HTTP 451 from GitHub-hosted region `westus2` (US West); the workflow did not reach ticker or candle checks. The response body was not captured, so the precise cause is unconfirmed. This result applies to that runner and is not evidence about the Australian runtime.

**Australian VMware Ubuntu verification — PASS (2026-12-09, reported by the owner):** Python 3.12.3 in `/home/b/GitHubTraderBot/.venv`. With `BINANCE_PUBLIC_INTEGRATION=1`, `python -m pytest -q -m integration tests/test_market_intelligence.py` reported `1 passed, 64 deselected`; the subsequent full `python -m pytest -q` reported `99 passed`. `ruff check src tests` and `mypy src` also passed. This verifies the current read-only public Binance Spot integration check from the Australian VMware runtime. It does **not** verify Binance Australia private account endpoints, order placement, live trading, long-duration WebSocket reliability, or any additional external data provider.

The workflow and local smoke test use public market-data endpoints only; they need no credentials and cannot place, amend, or cancel orders. Do not bypass regional restrictions with proxies or alternate routing. MARKET INTELLIGENCE remains a data-ingestion and analysis module; prediction, order execution, model training, and live trading belong to their separately assigned modules.

## 3. Non-negotiable architecture rules

1. There are exactly **five primary production Python implementation modules**:
   - `foundation.py`
   - `market_intelligence.py`
   - `ai_prediction_decision.py`
   - `trading_execution.py`
   - `learning_application.py`
2. Do not create a separate production Python script for each subsection or feature. Use classes, functions, clearly labelled internal sections, typed interfaces, and tests within the five primary modules.
3. Supporting repository files are permitted and required: README, package initializer, project configuration, environment example, CI configuration, and automated tests. These are not extra trading-engine scripts.
4. Do not split a primary module into additional production Python modules without explicit owner approval.
5. Every repository file must be listed in the **Complete file map** below with its exact path, purpose, owning section, and status. Update this map whenever files are added, moved, renamed, or deleted.
6. Update this README in the same change/PR as every code or architecture change. The README must always state the current objective and how separately developed sections integrate.
7. Use classes where they clarify responsibilities, explicit type annotations, static type checking, linting, and automated tests.
8. Do not invent interfaces independently across modules. Agree shared contracts in Section 01 / FOUNDATION and record changes here.
9. Never claim a feature or test works unless it has actually been implemented and verified. Record commands and results.
10. No hardcoded secrets, exchange credentials, permanent asset allowlists, or unsupported market assumptions.
11. The AI cannot enable live trading, change critical risk limits, or approve its own live-trading release.
12. Prefer a simple modular monolith initially. Add processes, queues, services, or infrastructure only when requirements and measured performance justify them.

13. **End-to-end delivery takes priority over feature expansion.** Complete and integrate all five primary modules into a usable local paper-trading application before pursuing advanced indicator expansion, expert-model proliferation, or strategy optimisation.
14. **Do not mistake scaffolding for a complete system.** Every module must implement its real responsibilities and integrate with upstream/downstream modules. Stubs, fake signals, synthetic success responses, and placeholder trading are not acceptable production completion.
15. **Use a minimum viable but honest predictive baseline.** The platform may use the existing basic feature set while its end-to-end workflow is built. If there is insufficient data or no validated model, the prediction system must explicitly abstain/return NO TRADE; never invent predictions to make the demo look functional.
16. **Capture data while building.** Basic historical/live data collection and persistence must run as soon as the pipeline is available. Do not defer time-sensitive raw trade/order-book capture until after the application is complete. Advanced providers, extra feature families and optimisation remain post-integration improvements.
17. **Keep the objective fixed across conversations.** Before every task, read this README's Current objective, build order, assigned module, file map and status. Every change must map to a numbered MAR-001 responsibility and the permanent product objective. Unrelated ideas go into a proposed backlog; they do not replace the current objective without owner approval.
18. The research document `docs/DIRECTION_FEATURE_RESEARCH.md` is a reference and post-integration improvement backlog. Its feature families, expert groups and candidate algorithms are not a precondition for completing the first end-to-end paper-trading platform.

## 4. Master architecture — MAR-001

Architecture identifiers are stable. Keep the original section numbering even though implementation is grouped into five primary scripts.

| ID | Architecture section | Primary script |
|---|---|---|
| 00 | Product Constitution & Requirements | FOUNDATION |
| 01 | Repository & Engineering Foundation | FOUNDATION |
| 02 | Configuration & Secrets Management | FOUNDATION |
| 03 | Shared Domain Models & Interfaces | FOUNDATION |
| 04 | Exchange Integration & Capability Registry | MARKET INTELLIGENCE |
| 05 | Market Data Collection & Normalisation | MARKET INTELLIGENCE |
| 06 | Historical Data & Database | MARKET INTELLIGENCE |
| 07 | Data Quality & Feature Engineering | MARKET INTELLIGENCE |
| 08 | Market Regime & Context Engine | MARKET INTELLIGENCE |
| 09 | Surge Prediction Engine | AI PREDICTION & DECISION-MAKING |
| 10 | LONG / SHORT Decision Engine | AI PREDICTION & DECISION-MAKING |
| 11 | Independent Risk Management Engine | AI PREDICTION & DECISION-MAKING |
| 12 | Portfolio, Orders & Position Management | TRADING & EXECUTION |
| 13 | Paper Trading Engine | TRADING & EXECUTION |
| 14 | Live Trading Gateway (locked) | TRADING & EXECUTION |
| 15 | AI Training & Model Registry | LEARNING & APPLICATION |
| 16 | Orchestration & Scheduling | LEARNING & APPLICATION |
| 17 | API & Trading Dashboard | LEARNING & APPLICATION |
| 18 | Security, Monitoring & Recovery | LEARNING & APPLICATION |
| 19 | Integration Testing & Release Management | LEARNING & APPLICATION |

### Five primary modules

| Module | Exact path | Responsibilities |
|---|---|---|
| 01 FOUNDATION | `src/crypto_trader/foundation.py` | Configuration, shared contracts, domain primitives, application setup, logging, environment validation |
| 02 MARKET INTELLIGENCE | `src/crypto_trader/market_intelligence.py` | Exchange adapters, instrument discovery, market data, historical data access, quality, features, market context |
| 03 AI PREDICTION & DECISION-MAKING | `src/crypto_trader/ai_prediction_decision.py` | Surge probabilities, time horizons, direction decisions, opportunity scoring, risk-validation interface |
| 04 TRADING & EXECUTION | `src/crypto_trader/trading_execution.py` | Portfolio, orders, positions, paper execution, and isolated live gateway |
| 05 LEARNING & APPLICATION | `src/crypto_trader/learning_application.py` | Training/evaluation, model registry, orchestration, API/dashboard integration, monitoring and release coordination |

A module may contain multiple classes and internal components. Keep responsibilities separated inside the file and avoid circular imports. Shared contracts belong in FOUNDATION and must remain stable.

## 5. Complete file map

This is the authoritative list of tracked project files. Keep it synchronised with the actual Git tree.

| Exact repository path | Purpose | Owner | Status |
|---|---|---|---|
| `README.md` | Project memory, architecture, current objective, file map and main-only handover guide | All sections | Active; mandatory update |
| `docs/DIRECTION_FEATURE_RESEARCH.md` | MAR-001-RSCH-010: deep LONG/SHORT feature-family research, evidence review, model candidates, combination hypotheses, validation, data-source requirements and implementation roadmap | AI PREDICTION & DECISION-MAKING / Sections 07–11 and 15 | Committed research specification; implementation pending |
| `docs/multi_strategy_research_specification.md` | MAR-001-RESEARCH-001: multi-strategy hypotheses, portfolio diversification questions, historical evidence, realistic cost-aware evaluation and strategy acceptance gates | LEARNING & APPLICATION / Section 15 | Draft research specification only; does not approve strategies or change the five-module architecture |
| `docs/LOCAL_PAPER_SOAK_RUNBOOK.md` | Owner-PC Ubuntu/VMware installation, paper-mode preflight, progressive historical bootstrap monitoring, runtime startup and sustained paper-soak procedure | LEARNING & APPLICATION / Section 15 | Operator runbook committed; PC execution and soak evidence pending |
| `.gitignore` | Excludes local secrets, environments, caches and generated files | FOUNDATION | Ignores the entire owner-local `/data/` directory, including SQLite files, historical datasets and research exports; local artefacts are never committed |
| `.env.example` | Safe example environment variables; contains no real credentials | FOUNDATION / MARKET INTELLIGENCE / TRADING & EXECUTION / LEARNING & APPLICATION | Includes market-data, paper account, scheduler, progressive historical bootstrap, protective-stop, model-registry and loopback-dashboard settings |
| `pyproject.toml` | Python package metadata, local crypto-ai-trader command, dependencies, pytest, Ruff and mypy settings | FOUNDATION / LEARNING & APPLICATION | Includes the installed application entry point, runtime/dev dependencies and quality/test configuration |
| `src/crypto_trader/__init__.py` | Package initializer and version | FOUNDATION | Initial implementation present |
| `src/crypto_trader/foundation.py` | Primary script 01 | FOUNDATION | Implemented and merged into `main`; CI passed |
| `src/crypto_trader/market_intelligence.py` | Primary script 02 | MARKET INTELLIGENCE | Implemented and merged into `main`; paged historical candle backfill and SQLite persistence integrated; CI passed |
| `src/crypto_trader/ai_prediction_decision.py` | Primary script 03 | AI PREDICTION & DECISION-MAKING | Implemented and merged via PR #4; inference contracts, multi-horizon forecasts, direction decisions and independent risk gate; no production model bundled |
| `src/crypto_trader/trading_execution.py` | Primary script 04 | TRADING & EXECUTION | Paper-only order, position, portfolio, protective-exit, emergency halt and reconciliation engine implemented and merged via PR #8; no live order adapter |
| `src/crypto_trader/learning_application.py` | Primary script 05 | LEARNING & APPLICATION | Historical labels, purged walk-forward splits, candidate training/calibration/evaluation, gated SQLite model registry, bounded scheduled retraining, resumable rotating universe bootstrap, local paper orchestrator/runtime and GET-only loopback dashboard implemented and merged via PR #5; owner-PC bootstrap completion, drift/rollback and owner-history model promotion remain pending |
| `tests/test_platform.py` | Repository contract and FOUNDATION configuration/domain/safety tests | TESTING / Section 19 | FOUNDATION suite: 34 tests passed on Python 3.11 and 3.12 |
| `tests/test_market_intelligence.py` | MARKET INTELLIGENCE adapter, normalisation, storage, quality, feature, retry and WebSocket tests plus an opt-in live smoke test | TESTING / Sections 04–08, 19 | Unit tests cover adapter paging, module backfill persistence and query boundaries; opt-in live test skipped by default |
| `tests/test_ai_prediction_decision.py` | AI feature validation, forecast validation, horizon/leakage guards, direction policy, cost handling, instrument capabilities and independent risk-gate tests | TESTING / Sections 09–11, 19 | PR #4 merged; CI passed on Python 3.11 and 3.12; latest pre-merge AI run [48538696032](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48538696032) |
| `tests/test_learning_application.py` | Future-only labels, partial-candle checks, purged splits, model training/calibration/registry gate, stored-history scheduled training, retry/promotion status, application orchestration, runtime factory, startup cleanup and loopback dashboard tests | TESTING / Sections 15, 19 | PR #5 merged; includes bootstrap progress/retry, full paper orchestration, runtime-to-dashboard smoke checks and cleanup after dashboard bind failure |
| `tests/test_trading_execution.py` | Paper orders, limit/partial fills, accounting, position lifecycle, protective exits, halt/recovery, persistence and ledger reconciliation | TESTING / Sections 12–13, 19 | PR #8 merged; pre-merge CI [48551393003](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48551393003) passed on Python 3.11 and 3.12 |
| `.github/workflows/quality.yml` | GitHub Actions CI: lint, strict type check and tests on supported Python versions | Section 19 | Pushes to `main` only; Python 3.11 and 3.12 matrix; latest verified run [48567928876](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48567928876) passed |
| `.github/workflows/binance-public-connectivity.yml` | Manually triggered, read-only public Binance connectivity test; no credentials or order endpoints | Section 19 | Merged into `main`; US GitHub runner received HTTP 451; Australian VMware Ubuntu public Spot smoke test passed 2026-12-09; private trading APIs not tested |

**File map maintenance:** Before adding any file, decide whether it is truly necessary and whether its contents belong inside one of the five primary scripts. If a supporting file is needed, add it to this table in the same main-branch change. Never leave unlisted project files.

## 6. How the five modules combine

The intended high-level flow is:

```text
FOUNDATION
  └── provides settings, shared models, interfaces, logging and application context
        ↓
MARKET INTELLIGENCE
  └── implements MarketDataSource and persists normalised market observations
        ↓
AI PREDICTION & DECISION-MAKING
  └── consumes market intelligence and returns direction/opportunity assessments
        ↓
TRADING & EXECUTION
  └── creates OrderRequest values, asks RiskGate, then uses OrderExecutor
        ↓
LEARNING & APPLICATION
  └── orchestrates modules, evaluates outcomes, manages models and exposes UI/API
        ↺ validated model updates feed back to prediction
```

The independent risk manager must validate every proposed order before execution. Risk controls cannot be bypassed by a prediction model or strategy.

The market-data and prediction systems must support repeated, distinct opportunities over rolling time windows. Surge magnitude must not have a hardcoded upper ceiling: model outputs should represent calibrated probabilities/return distributions and disclose uncertainty, data limits, and horizon. A detected movement is not automatically a trade.


### End-to-end-first delivery strategy (MAR-001 v1.2)

The first major release is a complete working application, not a maximally sophisticated prediction model.

**Pass A — complete the product workflow**

1. **FOUNDATION — complete and integrated.** Preserve its shared settings, domain types, safety rules and interfaces.
2. **MARKET INTELLIGENCE — baseline complete and integrated.** Preserve working exchange discovery, public data ingestion, historical storage, data quality, baseline features and market context. Add only the minimum missing collection/persistence required by the end-to-end workflow. Start accumulating available data early.
3. **AI PREDICTION & DECISION-MAKING — complete the baseline module.** Use the existing inference contracts and baseline market features. Support multiple configurable horizons, unbounded return-distribution representation, calibrated forecast validation, costs, instrument capabilities, LONG/SHORT/NO TRADE and independent risk gating. Do not build every advanced feature expert before integration. Never emit a fabricated signal; insufficient data/model readiness means NO TRADE.
4. **TRADING & EXECUTION — complete paper trading.** Implement simulated order submission, idempotency, partial fills where modelled, position/portfolio accounting, fees/slippage/funding assumptions, stop/exit lifecycle, reconciliation, persistence and emergency paper shutdown. Keep live gateway unavailable.
5. **LEARNING & APPLICATION — complete operational learning and application.** Implement data/outcome orchestration, training/evaluation pipeline, time-series validation, calibration, model registry/versioning/rollback, scheduled tasks, API/dashboard, logs/health/resource monitoring and configuration UI. Model promotion must be evidence-based and must not enable live trading.
6. **END-TO-END INTEGRATION — make the entire local workflow run.** Verify market discovery → data collection/storage → analysis/features → surge/direction forecast → cost-aware decision → independent risk gate → paper order → position/P&L → outcome recording → model evaluation → dashboard/monitoring. Run long-duration paper tests and failure/recovery tests.

**Pass B — improve data and intelligence after the complete workflow works**

Use `docs/DIRECTION_FEATURE_RESEARCH.md` to expand the data and feature universe in evidence-led increments. Add advanced order flow, historical order-book events, deeper derivatives, cross-market, on-chain, options, news, tokenomics and other sources as justified. Test candidate interactions and model classes using point-in-time data, purged walk-forward validation, calibration, ablation, regime/asset breakdowns and realistic execution costs. Promote only features/models that demonstrate incremental out-of-sample and economic value.

**Parallel data-capture rule:** Pass B's advanced enrichment is deferred, but the existing collectors must begin storing the baseline data they can collect during Pass A. Where raw event capture is implemented, preserve event time and receipt time, source/venue, instrument, sequence/quality state and normalised representation. Do not claim historical event data exists if collection began later.

**Completion gate for Pass A:** The application starts locally; all five primary modules are implemented and integrated; no placeholder signal or fake execution is used; an available validated model can drive paper decisions; when no validated model/data is available the system safely returns NO TRADE; simulated orders and positions reconcile; costs and risk are accounted for; model outcomes are retained; the dashboard reports the real system state; quality checks pass; live trading remains locked.

### FOUNDATION shared contract surface

All later modules must consume these shared definitions rather than creating conflicting duplicates:

- **Configuration:** `AppSettings`, `AppEnvironment`, `TradingMode`, `SecretValue`, `ConfigurationError`, `LiveTradingNotApprovedError`.
- **Market domain:** `Instrument`, `MarketTicker`, `TradeDirection`.
- **Order domain:** `OrderRequest`, `OrderResult`, `OrderSide`, `OrderType`, `OrderStatus`.
- **Risk domain:** `RiskDecision`, `RiskDecisionStatus`.
- **Ports:** `MarketDataSource`, `MarketDataRepository`, `RiskGate`, `OrderExecutor`.
- **Application services:** `Clock`, `SystemClock`, `ApplicationContext`, `FoundationModule`, `configure_logging()`.

### MARKET INTELLIGENCE shared contract surface

- **Exchange adapters:** `MarketExchangeAdapter`, `ExchangeCapabilities`, `ExchangeAdapterRegistry`, `BinanceSpotAdapter`.
- **Market observations:** `Candle`, `OrderBookLevel`, `OrderBookSnapshot`, and FOUNDATION's `MarketTicker` / `Instrument`.
- **Historical persistence:** `HistoricalMarketDataRepository`; SQLite is its initial implementation.
- **Analysis:** `DataQualityReport`, `MarketFeatureSet`, `MarketContext`, `MarketAnalysis`, `MarketFeatureEngine`, `MarketContextEngine`.
- **Safety boundary:** this module retrieves/analyses market data only. It does not create or submit orders.

### AI PREDICTION & DECISION-MAKING shared contract surface

- **Inference input:** `PredictionFeatures.from_analysis()` converts a quality-checked `MarketAnalysis` into a version-neutral feature vector.
- **Model port/output:** `PredictionModel` supplies `ModelForecast` for a configurable `PredictionHorizon`; the module does not train, tune, or promote models.
- **Prediction coordinator:** `AIPredictionDecisionModule.predict()` checks analysis consistency, data freshness, quality score, horizon agreement, and a strictly earlier model-training cutoff to prevent temporal leakage.
- **Decision policy:** `TradeDecisionEngine` requires a calibrated forecast, a supplied round-trip cost estimate, the configured probability/edge thresholds, and instrument capability metadata. Missing cost estimates and unsupported directions resolve to `NO_TRADE`.
- **Risk gate:** `IndependentRiskManager` implements the shared `RiskGate` shape, obtains a quote-currency-matched `PortfolioRiskSnapshot`, checks fresh market prices and explicit `RiskLimits`, and fails closed if portfolio or market data is unavailable.
- **Safety boundary:** a `TradeDecision` is a proposal, not an order or risk approval. Every directional proposal still requires the independent risk gate. This module never submits or cancels orders.

### TRADING & EXECUTION shared contract surface

- **Entry point:** `TradingExecutionModule` implements FOUNDATION's `OrderExecutor` port and also provides the `PortfolioRiskProvider` contract used by the independent AI risk manager.
- **Paper configuration:** `PaperExecutionConfig.from_env()` loads dedicated `PAPER_TRADING_*` values; the default ledger is `data/paper_trading.sqlite3`, separate from `MARKET_DATA_DATABASE_PATH`. Identical market-history/paper-ledger paths are rejected, and one ledger cannot be reused for a second quote currency. The `.env.example` records the supported values.
- **Order lifecycle:** idempotent `client_order_id`, market/limit matching against fresh `MarketTicker` quotes, configurable fee/slippage assumptions, optional fill-per-tick cap, partial-fill polling, cancellation and expiry. Fills use bid/ask and a configurable adverse slippage adjustment; limit fills are capped at the submitted limit.
- **Portfolio/ledger:** one configured quote-currency paper account, net signed position per instrument, cash/equity/exposure and realised P&L, short-sale collateral reservation, append-only quote/base/collateral ledger rows, and persistent SQLite order/fill/position state.
- **Independent risk:** every new order and every subsequent open-order fill is checked through `IndependentRiskManager`. The paper portfolio supplies the signed base position quantity required by reduce-only validation. Spot short orders are rejected by the instrument capability gate.
- **Protective exits:** persistent stop-loss/take-profit plans are validated against long/short entry direction, triggered using a fresh ticker, and executed as market reduce-only orders. Before advancing orders, the protective scheduler cancels resting non-reduce-only entries on instruments with active plans; manual position closes cancel all resting orders for that instrument. The application scheduler must call `process_protective_exits()`; no background scheduler is implemented inside this module.
- **Operational controls:** `halt()` persists the emergency paper halt and cancels open orders; `resume()` only resumes paper operation. `reconcile()` performs a read-only audit of orders, fills and weighted average prices, signed position quantities, per-position realised P&L, reserved collateral, daily P&L, cash balance against an initial-cash baseline plus recorded quote cash flows, and protective-plan bounds. The baseline is recorded on new accounts and inferred from existing account cash plus historical quote-flow ledger rows when opening an older paper ledger for the first time.
- **Safety boundary:** the module has no live exchange order API, no private trading endpoint and no route to enable live trading. Its SQLite ledger is not the MARKET INTELLIGENCE database.

Current limitations (not claims of complete production execution): single quote-currency account and one net position per instrument; no exchange order-book depth or queue-priority simulation; funding/borrow costs are not yet modelled for derivatives; protective exits and open-order refresh require an external scheduler; no brokerage/account reconciliation with Binance Australia has been implemented or verified. This remains simulated paper execution only.

### LEARNING & APPLICATION shared contract surface

- Historical data: LearningApplicationModule.build_historical_analysis() creates bounded point-in-time feature snapshots. HistoricalOutcomeLabeler labels only future completed candles and rejects partial, misaligned or incomplete histories.
- Temporal validation: TemporalDatasetSplitter splits by shared timestamps and purges training/validation outcome windows that overlap later partitions; one split contains one prediction horizon.
- Baseline trainer: LinearModelTrainer fits a three-class LONG / SHORT / NO TRADE head, a surge-probability head and an expected-return head using training rows only. Feature normalisation is fitted only on training data.
- Calibration and test isolation: directional/surge temperature calibration and interval residual calibration use the validation partition only. Candidate evaluation uses the untouched held-out test partition; the stored training cutoff must precede every forecast feature timestamp.
- Model registry: SQLiteModelRegistry stores JSON artifacts (not pickles), candidate/active/archived state and held-out metrics. ModelPromotionPolicy rejects uncalibrated or under-sampled candidates and candidates outside configured Brier/interval gates. Promotion is separate from runtime activation.
- Runtime orchestration: LocalApplicationOrchestrator rotates over a dynamically discovered market universe, collects market inputs, applies the AI decision engine, submits paper orders only through TradingExecutionModule, supervises protective exits, and persists cycle/decision/issue history. Directional execution is enabled only when every configured horizon has an active calibrated registry model; absent or partial coverage records NO_TRADE for all horizons while data collection and paper maintenance continue.
- Protective exits: the local application default attaches a 3% stop-loss to opened paper positions; the fraction and optional take-profit are configurable. This is a configurable simulation default, not an optimised trading parameter.
- Local operator surface: LocalApplicationRuntime.from_env() composes the modules from .env; the crypto-ai-trader command or python -m crypto_trader.learning_application starts the scheduler. The dashboard is loopback-only and GET-only (/, /api/health, /api/cycles, /api/decisions); it exposes no order, risk-setting or live-mode controls.
- Scheduled learning: a configurable interval-based trainer reads completed candles from the local market SQLite repository, rotates through a bounded dynamic-universe batch, builds past-only snapshots/future labels, and trains/calibrates/evaluates each configured horizon. Its retry schedule and last result persist in the application audit DB; insufficient history retries sooner. Candidate promotion is gated separately for every horizon, and partial promotion keeps all trading at NO_TRADE until full horizon coverage is ready.
- Training resource/split controls: environment settings bound candle history, instruments, examples and epochs. Minimum sample checks account for train/validation/test fractions and the promotion test minimum. Default cadence is daily with a one-hour retry for incomplete/partial attempts.
- Outstanding learning work: full-universe historical bootstrap from the owner's complete local dataset, drift monitoring/rollback policy, owner-PC installation and long-duration paper-soak verification remain unfinished. CI training examples are synthetic fixtures used to test the pipeline; they are not a trained or promoted owner-data model.

Important contract rules:

- Monetary quantities and prices use `Decimal`, never binary floating point.
- Timestamps crossing module boundaries must be timezone-aware and are normalised to UTC.
- `client_order_id` is the idempotency key for order submission/reconciliation.
- Market and product type identifiers are extensible strings, not closed enums, so new markets/products do not require changing FOUNDATION.
- Exchange adapters must validate instrument capabilities before attempting a trade.
- Credentials are wrapped in `SecretValue`; use `reveal()` only at the trusted integration boundary and never log the returned value.
- `AppSettings.from_env()` loads a local `.env` file without overriding process environment variables. Passing an explicit mapping disables file loading for deterministic tests.
- `AppSettings.safe_summary()` is the supported safe settings summary; never serialize raw settings or secrets to the dashboard/logs.
- Live mode and `LIVE_TRADING_ENABLED=true` are rejected by FOUNDATION. A future approved live release requires a separately reviewed design; editing environment variables is not sufficient.
- Prediction outputs are signed return fractions and probabilities; no fixed upper cap is applied to surge magnitude.
- A directional decision requires a calibrated model and an explicit round-trip cost estimate. A surge probability alone never triggers a trade.
- Binance Spot instruments do not support short-selling; the decision engine checks each instrument's `supports_long` / `supports_short` capabilities.
- The initial risk gate uses unleveraged exposure fractions in (0, 1]. Derivatives, margin, leverage and venue-specific liquidation rules require a separate reviewed extension.

## 7. Single-branch main-only development and cross-conversation protocol

**Owner decision (2026-12-11): `main` is the only active development branch.** The five primary Python scripts already separate the system responsibilities, so feature branches and pull requests are no longer the default workflow.

### Main-only rules

1. Always fetch the latest `main` before starting work. The repository README and the code currently on `main` are the source of truth.
2. Develop directly on `main`. Do not create feature branches, branch-per-module workflows, or dependent pull requests.
3. A conversation may focus on one module at a time, but its changes go into that module's existing primary script and are committed directly to `main`.
4. Keep the five primary production scripts as the only module-level implementation files:
   - `src/crypto_trader/foundation.py`
   - `src/crypto_trader/market_intelligence.py`
   - `src/crypto_trader/ai_prediction_decision.py`
   - `src/crypto_trader/trading_execution.py`
   - `src/crypto_trader/learning_application.py`
5. Do not create duplicate scripts for indicators, experts, strategies, exchange adapters, models, schedulers or UI components. Use classes and clear internal sections inside the assigned primary script. Supporting files are permitted only when technically necessary and must be recorded in the file map.
6. Before a change, inspect the exact current interfaces and tests on `main`. Preserve existing contracts unless a justified change is necessary; update all affected callers and tests in the same main-branch work.
7. Run Ruff, strict mypy and the relevant pytest suite before committing. After committing, verify the GitHub Actions run for the new `main` commit.
8. Update this README in the same change whenever the objective, file map, architecture, contracts, test status, safety boundaries or unfinished work changes.
9. Keep changes small and coherent. If a change fails CI, fix it directly on `main` with a corrective commit or revert the faulty commit; do not create a parallel branch to hide the failure.

### Cross-conversation handover

Every new conversation must first read the current `main` README and inspect the relevant primary script and tests. Then state the current objective, assigned MAR-001 section, dependencies, exact files to change and current verified status before editing. Conversation boundaries do not create Git branches.

A conversation that focuses on MARKET INTELLIGENCE must still use the existing `market_intelligence.py`; a conversation that focuses on AI must use `ai_prediction_decision.py`, and so on. Shared contracts belong in FOUNDATION. Model training and promotion belong in LEARNING & APPLICATION. Risk approval remains independent of prediction. Live trading remains locked.

### Legacy branch audit and cleanup disposition (2026-12-11)

Compared every non-`main` branch against current `main` (HEAD at audit: `3c6dd36a6eb8926ba0e3237429b6fc3ce2a03a2f`). All six legacy refs are unprotected.

**Redundant refs — deletion complete:**

| Branch | Ahead of main | Behind main | Audit |
|---|---:|---:|---|
| `feature/ai-prediction` | 0 | 156 | All branch commits are already contained in `main`; deleted remotely |
| `feature/foundation` | 0 | 212 | All branch commits are already contained in `main`; deleted remotely |
| `feature/learning-application` | 0 | 27 | All branch commits are already contained in `main`; deleted remotely |
| `feature/platform-architecture` | 0 | 128 | All branch commits are already contained in `main`; deleted remotely |
| `feature/trading-execution` | 0 | 107 | All branch commits are already contained in `main`; deleted remotely |

**Local branch cleanup:** the owner deleted the five redundant local copies. A later local-only `feature/historical-data-backfill` branch was compared against `origin/feature/market-intelligence`: the remote archive was 37 commits ahead and the local branch had zero unique commits, so the local branch was safely deleted. The local `feature/market-intelligence` copy was also 18 commits behind the remote with zero unique commits and was deleted. Local development now uses `main` only.

**Preserve as inactive archive:**

- `feature/market-intelligence` — diverged (78 commits ahead, 175 behind); closed PR [#7](https://github.com/NOMORE-M/crypto-ai-trader/pull/7) retains a six-file unique diff (+3,674/-59). It contains append-only raw-market-event/provenance capture, bounded replay, historical coverage/gap audit and restart-safe incremental history sync. These are plausible data-quality improvements not yet in `main`, so retain this ref for reference only. PR #7 remains closed and unmerged; do not resume development or merge it without a separate owner decision and interface/SQLite migration review.

Core module PRs #1, #2, #4, #8 and #5 are merged. The main-only rule remains in force: `main` is the sole active development branch, and no work is to be committed to the retained archive.

**Deletion execution status — complete:** the owner deleted the five redundant remote refs using `git push origin --delete`. The verified remote feature-ref list contains only `feature/market-intelligence`, retained as an inactive archive; the local branch list contains only `main`. No new work is to be committed to the archive.
## 8. Development environment and quality gates

- Python: 3.11+ (CI currently checks 3.11 and 3.12).
- Package/build configuration: `pyproject.toml`.
- Runtime libraries: python-dotenv, httpx (async REST), websockets (streaming).
- Test async support: pytest-asyncio.
- External smoke test: manually triggered GitHub Actions workflow on `main`; no API credentials and no trade/order requests.
- Local `.env` loading: python-dotenv.
- Tests: pytest.
- Lint/import sorting: Ruff.
- Static typing: mypy in strict mode.
- CI: GitHub Actions workflow at `.github/workflows/quality.yml`.
- CI trigger policy: push to `main` only; feature-branch and pull-request CI triggers are removed to match the owner-approved single-branch workflow.

A complete Ubuntu/VMware installation, safety preflight, startup, monitoring, cold-start expectations and paper-soak checklist are maintained in [`docs/LOCAL_PAPER_SOAK_RUNBOOK.md`](docs/LOCAL_PAPER_SOAK_RUNBOOK.md).

Suggested local setup (from repository root):

```bash
python -m venv .venv

# Windows PowerShell:
.venv\\Scripts\\Activate.ps1

# macOS/Linux:
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
pytest
ruff check .
mypy
```

A section is not complete because code exists. It is complete when tests pass, typing/lint checks pass, errors are handled, documentation is updated, integration is verified, and limitations are disclosed.

**Latest verified main code/test quality run — PASS:** GitHub Actions run [48595269921](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48595269921) completed successfully for commit `95d49eb9fb65fc565a87cfe0081e23fac1a082af`. Python 3.11 and 3.12 both passed Ruff and strict mypy; each pytest job reported **220 passed, 1 skipped**. This run includes the shared FOUNDATION validation, timestamp and quantity helpers used by the AI, market, execution and learning modules. The skipped test is the opt-in public Binance connectivity check; it is not part of normal CI.

### Manual read-only Binance connectivity check

The live smoke test is intentionally excluded from normal CI. The workflow is available on the repository's default branch:

1. Open the repository's **Actions** tab.
2. Select **Binance public connectivity**.
3. Click **Run workflow** and select `main` as the branch.
4. Enable `confirm_read_only_check` and run the workflow.
5. Inspect the run output for public `exchangeInfo`, 24-hour ticker, and recent OHLCV responses.

**US GitHub-runner result:** manual run [#1](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48237620227) on 2026-12-09 failed on the first `exchangeInfo` request with HTTP 451 from `westus2` (US West). No ticker or candle response was verified; the response body was not captured, so the precise cause is unconfirmed.

**Australian VMware Ubuntu result — PASS:** the owner ran the opt-in integration test from the intended Australian runtime:

```bash
source .venv/bin/activate
export BINANCE_PUBLIC_INTEGRATION=1
python -m pytest -q -m integration tests/test_market_intelligence.py
# 1 passed, 64 deselected
python -m pytest -q
# 99 passed
ruff check src tests
# All checks passed!
mypy src
# Success: no issues found in 6 source files
```

This verifies the current public read-only Binance Spot connectivity smoke test from that environment. It does not verify Binance Australia private account/trading APIs, order placement, live trading, sustained streaming, or other data providers. Run external checks only from a location where the endpoint and service are permitted; do not attempt to bypass geographic restrictions.

This check uses public Binance Spot endpoints only. It needs no API key, does not sign requests, and cannot place, amend, or cancel orders. A failed check may indicate network/geographic restrictions, an exchange outage, rate limiting, or an adapter incompatibility; record the actual error before deciding the integration is unavailable.

## 9. Trading safety and live-trading boundary

Initial operation is paper trading only.

- `TRADING_MODE=paper` is the default.
- `LIVE_TRADING_ENABLED=false` is the default and any true value is rejected.
- Public market-data access should be used where possible before private credentials are needed.
- Never commit `.env`, API keys, secrets, account identifiers, or private trading data.
- Exchange keys, if later needed, must use least privilege and must not have withdrawal permission.
- Live trading must be isolated behind a separate gateway and remain unavailable until the owner explicitly approves a separately reviewed release.
- AI training, strategy code, and orchestration cannot grant that approval or override critical risk limits.
- Paper trading must model fees, spread, slippage, funding/borrowing costs where relevant, partial fills, and exchange constraints as realistically as practical.

## 10. Key design constraints

- **Surge detection:** no fixed maximum percentage; use probability distributions, multiple horizons, event de-duplication and calibrated uncertainty.
- **Repeated events:** detect multiple distinct opportunities in rolling 24–72 hour windows without counting one continuous event repeatedly.
- **Direction:** LONG, SHORT, or NO TRADE; account for whether the actual product/exchange supports the position type.
- **Assets:** dynamically discover and validate supported instruments; do not assume every asset is tradable.
- **Exchanges:** Binance first; additional compatible adapters later behind common contracts.
- **Quote currency:** USDT by default, configurable by exchange/instrument capability.
- **Resource use:** local-first, selective market subscriptions, bounded concurrency, measured CPU/RAM/storage and incremental processing.
- **Learning:** automated data collection and candidate training, but validate out-of-sample and walk-forward before promoting a model. Prevent look-ahead leakage and overfitting.
- **Risk:** independent of prediction; enforce configurable exposure, loss, drawdown, leverage and emergency-stop limits.

## 11. Technology decisions and status

Initial choices are provisional and must be validated against current official documentation before implementation.

| Area | Initial direction | Status |
|---|---|---|
| Language | Python | Selected |
| Architecture | Modular monolith with five primary modules | Selected |
| Exchange | Binance first; evaluate CCXT and native adapter needs | Pending implementation research |
| API | FastAPI candidate | Provisional |
| Database | PostgreSQL candidate | Provisional |
| Historical files | Parquet candidate | Provisional |
| ML | XGBoost and PyTorch candidates | Provisional |
| UI | React candidate | Provisional |
| Configuration | Dataclass settings + python-dotenv | Implemented in FOUNDATION |
| Shared contracts | Typed dataclasses, StrEnum, Protocol ports | Implemented in FOUNDATION; CI passed |
| Testing | pytest | 98 passed, 1 opt-in integration test skipped on Python 3.11 and 3.12 |
| Linting | Ruff | Passed on Python 3.11 and 3.12 |
| Type checking | mypy strict | Passed on Python 3.11 and 3.12 |
| CI | GitHub Actions | Passed for MARKET INTELLIGENCE commit e23c3eab |

Record material decisions, alternatives, evidence, and migration impact in this README or a future explicitly approved supporting document. If a new document is added, list its exact path in the file map.

## 12. Current development status

| Area | Status |
|---|---|
| Private GitHub repository | Created |
| Five-module architecture | Defined; all five modules are implemented and merged into `main` |
| Five primary Python files | All five implemented and integrated on `main`; these remain the only primary production scripts |
| Root README project memory | Established |
| FOUNDATION configuration and safety policy | Implemented and merged; CI passed |
| FOUNDATION shared domain models and ports | Implemented and merged; CI passed |
| FOUNDATION logging and application context | Implemented and merged; CI passed |
| python-dotenv dependency | Added |
| FOUNDATION tests | 34 passing; FOUNDATION module coverage 93% |
| TRADING & EXECUTION and LEARNING & APPLICATION | Paper execution, application orchestration, local launch factory, candidate training, SQLite model registry and read-only dashboard are implemented and merged into `main`; owner-PC soak and owner-data model validation remain pending |
| Binance Spot adapter and exchange registry | Implemented; CI passed |
| Retry, malformed-response and WebSocket failure paths | Regression tested; CI passed |
| Local SQLite history and query edge cases | Implemented and tested |
| Feature-engineering symbol validation | Hardened and tested |
| MARKET INTELLIGENCE test coverage | 87% module coverage |
| Manual read-only live Binance connectivity workflow | Public Binance Spot smoke test passed from Australian VMware Ubuntu on 2026-12-09; Binance Australia private trading APIs not tested |
| AI prediction and decision engine | Implemented and merged via PR #4; probabilistic multi-horizon forecasts, LONG/SHORT/NO TRADE decisions and independent risk gate; no trained production model is bundled |
| Learning and application | Implemented and merged via PR #5; future-only labels, purged walk-forward splits, candidate training, validation-only calibration, held-out evaluation, gated SQLite registry, persisted scheduled retraining, all-horizon readiness gate, paper-exit supervision, local runtime and GET-only dashboard; no owner-history model has yet been promoted |
| Trading and execution | Implemented and merged via PR #8; paper-only orders, positions, portfolio, protective exits, emergency halt and ledger reconciliation; no live execution API |
| End-to-end paper-trading application | All five modules are integrated in `main`; local startup and sustained paper-soak remain to be verified |
| Historical candle bootstrap | Progressive dynamic-universe backfill implemented in MARKET INTELLIGENCE and LEARNING & APPLICATION; page persistence, per-instrument completion/resume markers and dashboard progress are integrated; owner-PC completion remains pending |
| Local paper runtime and soak runbook | `docs/LOCAL_PAPER_SOAK_RUNBOOK.md` added and updated for progressive bootstrap; owner-PC execution and soak results remain pending |
| Direction feature research | `docs/DIRECTION_FEATURE_RESEARCH.md` committed as post-integration improvement reference; advanced candidate features are not current build blockers |
| Paper trading | LocalApplicationOrchestrator drives paper orders, positions, protective exits and reconciliation in integrated `main`; owner-PC continuous soak remains pending |
| Automated model training | Scheduled, resource-bounded candidate training from persisted completed candles is wired into the application cycle; daily default cadence, one-hour retry, train/validation/test sample checks, per-horizon promotion gate and stored training status are implemented. Full-universe bootstrap, drift detection and rollback remain pending |
| Dashboard/application | Local scheduler/runtime factory and read-only loopback dashboard/API integrated in `main`; no remote order-control endpoint; owner-PC installation/soak test pending |
| Git development workflow | `main` only; no new feature branches or PR-based module handovers |
| Legacy feature branches | Cleanup complete: five redundant remote refs and redundant local copies deleted; local development is `main` only; remote `feature/market-intelligence` remains as an inactive archive for PR #7's unique raw-event/provenance and history-audit work |
| Optional raw-event/backfill PR #7 | Closed and deferred; changes were not merged into the baseline |
| Live trading | Locked; owner approval required |

## 13. Change history

- **MAR-001 v1.1 — Initial repository baseline:** established five primary implementation scripts, mandatory README project memory, cross-conversation integration protocol, local-first development, private GitHub workflow, typed code/testing expectations, and paper-only safety defaults.
- **FOUNDATION implementation — PR #1 merged:** added validated application settings, redacted secret wrapper, immutable market/order/risk domain models, typed async integration ports, UTC clock, logging setup, application context, dotenv support, and automated tests. GitHub Actions passed on Python 3.11 and 3.12: Ruff clean, strict mypy clean, 34 tests passing, 93% coverage. Merge commit: `5b5ebee36aba1167c8db2ef29043b9c6d28dd859`.
- **MARKET INTELLIGENCE implementation — PR #2 merged:** based on FOUNDATION head `4b7bb2dff107e138bf592448643de4f5c794a87a`; added Binance Spot read-only market adapter, exchange capability registry, throttled/retrying HTTP requests, OHLCV history pagination, ticker WebSocket stream, SQLite market data storage, data quality checks, technical features, and market regime classification. Added `httpx`, `websockets`, and `pytest-asyncio`. Follow-up hardening added a historical repository protocol, finite-config validation, symbol consistency checks, clean WebSocket reconnect handling, expanded failure-path tests, and a manual public connectivity workflow. CI run [48235630566](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48235630566) passed on Python 3.11 and 3.12: Ruff clean, strict mypy clean, 98 passed, 1 opt-in test skipped, 89% total coverage and 87% module coverage. Merge commit: `7fd93d1f17d4cb5dc60199ef71c9127d95682ee8`. Live connectivity run [#1](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48237620227) failed with HTTP 451 from the `westus2` GitHub-hosted runner at the first `exchangeInfo` request; ticker/candle access was not verified. The owner's Australian VMware Ubuntu runtime subsequently passed the read-only public Binance Spot integration test on 2026-12-09: 1 integration test passed, the full suite reported 99 passed, Ruff passed, and mypy reported no issues in 6 source files. This confirms only the current public market-data smoke test; Binance Australia private account and order APIs remain untested.
- **AI PREDICTION & DECISION-MAKING — initial implementation on `feature/ai-prediction`:** added a model-inference protocol and validated feature/forecast contracts, configurable horizons, calibrated-probability and after-cost decision gates, global-capability-aware LONG/SHORT/NO TRADE handling, and a separate fail-closed `RiskGate` implementation with quote-asset, market-price freshness, daily-loss, drawdown, order-size, instrument-exposure, portfolio-exposure, open-position and bounded reduce-only checks. No trained production model or ML dependency is included; training, calibration, walk-forward evaluation and promotion remain in LEARNING & APPLICATION. Added `tests/test_ai_prediction_decision.py`. GitHub Actions run [48244990656](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48244990656) passed on Python 3.11 and 3.12: Ruff passed, mypy reported no issues in 6 source files, and pytest reported 123 passed, 1 skipped, with 89% total source coverage. The one skip is the existing opt-in external Binance test, disabled in CI.

- **Direction feature research — MAR-001-RSCH-010:** added `docs/DIRECTION_FEATURE_RESEARCH.md` on `feature/ai-prediction`. Covers 12 candidate feature families, published evidence and limitations, eight logical expert groups, feature-interaction hypotheses, statistical/tree/regime/deep-learning model candidates, multi-horizon targets, cost-aware LONG/SHORT/NO TRADE semantics, point-in-time data integrity, purged walk-forward validation, multiple-testing controls, Binance/public-data source documentation, PC resource tiering, acceptance criteria and staged implementation priorities. This is research only: no feature family or model is claimed to be implemented, trained, profitable or production-approved. Research commit: `118f4e3779b3832f3598af3159659fa2dcd34096`.

Update this history when architecture, contracts, file layout, or project status materially changes.
- **MAR-001 v1.2 — End-to-end-first build strategy (owner decision, 2026-12-10):** supersedes the previous plan to implement and optimise feature families one by one before completing the application. The next delivery target is one complete local, integrated autonomous paper-trading application across the five primary scripts. Complete the AI baseline, paper execution, learning/application operations, then end-to-end integration. Use the current baseline feature set and abstain with NO TRADE when data/model readiness is insufficient. Begin accumulating available baseline data as soon as collectors are operational; defer advanced feature/source expansion, expert ensembles and model optimisation until the complete paper workflow is functional. The direction research document remains a future improvement reference. Live trading remains locked.


## LEARNING & APPLICATION end-to-end runtime baseline (2026-12-11)

PR #5 is a draft child of feature/trading-execution, preserving the Trading engine as the upstream execution dependency. The branch extends the original point-in-time labels and walk-forward evaluation with the following in the fifth primary script, src/crypto_trader/learning_application.py:

- A deterministic CPU baseline trainer with three-class direction, surge-probability and expected-return heads. Train-only feature normalisation, validation-only temperature/residual calibration, and untouched chronological test evaluation are enforced.
- Versioned JSON model artifacts and a SQLite candidate/active/archived registry. A promotion policy checks calibration, held-out sample size, directional/surge Brier scores and prediction-interval coverage. Training a candidate does not activate it.
- A multi-horizon registry model router. Each configured horizon uses its own active calibrated artifact; missing horizon models resolve to NO_TRADE rather than using a different horizon.
- A local application orchestrator that discovers instruments dynamically, rotates its work batch between cycles, collects market inputs, estimates spread/fee/slippage costs, requires a consistent direction across available horizons, and submits paper orders only through the independent risk gate. Without an active model, it continues market collection and paper-position maintenance while recording NO_TRADE.
- Configurable 3% default paper stop-loss and optional take-profit, attached to new paper positions and maintained across scheduler cycles.
- A local runtime factory, four-store path separation (market, paper, application audit and model registry), a command-line entry point (crypto-ai-trader), and a loopback-only read-only dashboard/API. HTTP POST requests are rejected; there is no HTTP order or live-mode control.

Launch: install the project and runtime dependencies and copy .env.example to .env, then run crypto-ai-trader (or python -m crypto_trader.learning_application in a source checkout). The default dashboard address is http://127.0.0.1:8765. Leave APP_DASHBOARD_HOST=127.0.0.1; non-loopback binds are rejected. The runtime starts in paper mode only.

Model readiness: a fresh installation has no active model, so it will collect data, maintain any paper positions and record NO_TRADE. The trainer/registry tooling is implemented, but no candidate trained from the owner's complete historical dataset has been approved or promoted. Periodic training, initial full-history backfill, drift monitoring and automated rollback remain follow-up work.

GitHub Actions run [48557041951](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48557041951) on merged Trading + Learning head e095ef613e41caf5dab6873c1d28c03bed6a9fd7 passed on Python 3.11 and 3.12: 209 passed, 1 skipped, Ruff clean and strict mypy clean with no issues in six source files. The single skip is the opt-in read-only public Binance smoke test. This verification does not claim live brokerage integration or profitability.

PR #5 remains draft/unmerged against feature/trading-execution. Its head is a two-parent merge with the latest Trading branch as first parent and all prior Learning work as second parent. It is not merged into main. PR #8 and PR #7 remain separate draft dependencies; perform the agreed upstream integration sequence before merging the dependent Learning work.



## Scheduled-learning and horizon-readiness hardening (2026-12-11)

The local paper runtime now attempts scheduled model training from completed candles persisted by MARKET INTELLIGENCE. Configuration is exposed in .env.example under APP_MODEL_TRAINING_*; the default cadence is 24 hours with a one-hour retry for insufficient history, insufficient labels, runtime errors or partial promotion. Training rotates across a bounded batch from the current dynamic market universe and caps per-horizon examples and epochs for local-PC resource control. The scheduler persists its rotation cursor and last training summary in the application SQLite store.

For every configured horizon, the application builds past-only feature snapshots, labels future completed candle windows, fits train-only normalisation and model weights, calibrates on validation only, evaluates on the untouched test partition, and registers a JSON artifact. The sample minimum is calculated against the configured train/validation/test fractions and promotion test minimum, rather than using a simple sum that could leave validation/test partitions undersized.

The registry model router is fail-closed across the whole configured horizon set: every horizon must have an active calibrated model before any directional order can be proposed. A partial set of successful promotions leaves the orchestrator in NO_TRADE for all configured horizons and triggers the shorter retry interval; it never trades on only one available horizon while the others are missing. A partial active-model set also keeps the shorter retry interval when a later candidate is rejected, rather than deferring the missing horizon until the next daily run. The dashboard shows last training status and model registry versions.

The latest verified Learning + Trading code/test head is ceb9988b7a19677c39028c5ca89d0fba160c1ef3. GitHub Actions run [48560605441](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48560605441) passed on Python 3.11 and 3.12: **216 passed, 1 skipped**, Ruff clean and strict mypy clean with no issues in six source files. The skipped test is the opt-in read-only Binance public connectivity test. PR #5 remains draft/unmerged, targets feature/trading-execution, and GitHub reports it mergeable with no commits behind its base.



## Reduce-only risk-gate hardening (2026-12-10)

The independent risk manager now requires an authoritative signed base-asset position quantity in `PortfolioRiskSnapshot.instrument_position_quantity` (positive = long, negative = short). The field defaults to zero for compatibility, but that default intentionally fails closed for reduce-only orders. A reduce-only SELL is permitted only against an existing long position; a reduce-only BUY is permitted only against an existing short position on an instrument whose capabilities support shorting. The requested quantity must not exceed the absolute open position quantity, and its reference-price notional must not exceed the reported instrument exposure. Missing position quantity, wrong-side requests, unsupported short positions, excess quantity and excess notional are rejected. The risk manager still does not submit or modify orders.

Regression tests replace the previous unsafe BUY-against-long approval expectation and cover valid long reductions, wrong-side orders, absent signed position state, excess quantity, excess notional, valid short reductions and unsupported short positions. These changes are part of PR #4. GitHub Actions run [48534237287](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48534237287) passed on Python 3.11 and 3.12: **130 passed, 1 skipped**, Ruff clean, strict mypy clean with no issues in six source files. Any portfolio provider integrated later must supply signed position quantity atomically with its exposure snapshot.


## TRADING & EXECUTION paper-only baseline (2026-12-10)

The branch `feature/trading-execution` is based on the AI PREDICTION dependency head `e7eae2c77984aac4d65291439fb7c6e607dd98e7`. It implements `TradingExecutionModule` in the required primary file `src/crypto_trader/trading_execution.py` and adds focused coverage in `tests/test_trading_execution.py`.

Implemented baseline: a dedicated durable SQLite paper ledger; idempotent market/limit order requests; fresh ticker checks; bid/ask matching with configurable fees/slippage; limit-price bounds; optional per-tick partial fills; order refresh/cancel/expiry; signed long/short position accounting; quote cash, collateral, exposure, equity and daily realised P&L; reduce-only position closing; persisted stop-loss/take-profit plans; emergency halt/resume; and a read-only ledger reconciliation report. The paper account reads separate `PAPER_TRADING_*` settings. `.env.example` contains safe defaults, and `.gitignore` excludes local `data/*.sqlite3*` runtime files.

The engine calls the AI independent risk manager before order submission and before each subsequent open-order fill. Its portfolio provider returns signed position quantity so reduce-only decisions can be validated against the actual paper position. Instrument capability metadata controls short availability; Binance Spot short orders are rejected. No private exchange trading client, live order submission, account authentication, or live gateway implementation is present.

Additional hardening validates protective-exit quantities against instrument minimums and increments, prevents partial manual closes from expanding a smaller attached protective plan, and reconciles persisted average fill prices against the weighted source fill records. Missing average-fill data is reported as an audit issue without crashing reconciliation. The average-fill summary is derived from the fill records already written in the current fill transaction, avoiding double-counting the new fill.

The paper-ledger startup refuses to reuse an existing single-quote account database with a different configured quote asset, preventing mixed USDT/USDC accounting in one ledger. Unmarketable partial limit orders retain `PARTIALLY_FILLED` status. Manual and protective exits cancel resting entry orders for the instrument before closing a position. The protective-exit scheduler also cancels resting entry orders before advancing open orders whenever a protection plan is active, preventing a marketable entry from increasing exposure on the same scheduler tick as a stop/target trigger; already-open reduce-only exits are retained.

GitHub Actions run [48550986699](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48550986699) on current code/test head `ec7c6adcc7b7117c19e7def0e1a54577439fd695` passed on Python 3.11 and 3.12: **171 passed, 1 skipped**, Ruff clean, strict mypy clean with no issues in six source files. The single skip is the opt-in read-only Binance public integration test. The regression suite now also proves cash-balance drift and cumulative position realised-P&L drift are detected by the read-only reconciliation audit. This verifies the current unit/integration test matrix only; it does not validate paper execution against real order books, venue fills or private exchange APIs. Draft PR #8 targets `feature/ai-prediction`, not `main`; it must be resynced after PR #7 and the AI branch are integrated.



### Cash and realised-P&L audit hardening (2026-12-10)

The paper store now persists an initial quote-cash baseline separately from the moving account balance. On first opening an older account without a baseline row, it derives the historical starting balance from the current account cash less the complete recorded quote-cash-flow ledger, then persists that baseline. Reconciliation verifies current cash exactly equals baseline plus quote cash-flow entries, and verifies each instrument's stored cumulative realised P&L against its fill records. The expanded suite deliberately corrupts cash and position realised P&L to prove both discrepancies are detected. GitHub Actions [48550986699](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48550986699) passed on Python 3.11 and 3.12: **171 passed, 1 skipped**, Ruff and strict mypy clean.

- **Main-only development decision (owner, 2026-12-11):** all future changes are to be made directly on `main`. The five primary scripts are the module boundaries; separate ChatGPT conversations may work on one module at a time but do not need Git feature branches. Replaced the former feature-branch, dependent-PR and merge-order workflow in Section 7. Closed optional PR #7 without merging; its raw-event/backfill diff remains archived for possible future reconsideration. The old feature refs are inactive and must not receive further development. The available GitHub connection cannot delete refs, so physical branch cleanup remains a manual GitHub action.
- **Local paper runtime and soak-test runbook (2026-12-11):** added a reproducible Ubuntu/VMware setup, paper-mode preflight, startup and dashboard checks, API/SQLite monitoring, cold-start NO_TRADE expectations, scheduled-training guidance, soak-record checklist and explicit unresolved limitations. The runbook is an operator procedure; the owner's PC execution and sustained soak have not yet been reported.
- **Progressive historical candle bootstrap (2026-12-11):** exposed page-by-page historical candle retrieval and persistence through MARKET INTELLIGENCE; added a rotating, per-instrument resumable bootstrap to the local runtime; exposed progress through the read-only dashboard/API; changed bounded SQLite candle reads to return the latest chronological window for scheduled training; added tests and operator documentation. Defaults target 30,000 one-minute candles, processing one instrument per scheduler cycle. Owner-PC full-universe execution remains pending.
- **Main-only CI trigger policy (2026-12-11):** changed the quality workflow to run on pushes to `main` only. Removed feature-branch and pull-request triggers so automation follows the owner's single-branch development decision.
- **Legacy branch audit and cleanup (2026-12-11):** compared all legacy refs against `main`; five remote feature branches were redundant and subsequently deleted by the owner. The local `feature/historical-data-backfill` copy had zero unique commits against the remote market-intelligence archive and was deleted; the local `feature/market-intelligence` copy was 18 commits behind that archive with zero unique commits and was also deleted. Only `main` remains locally active; remote `feature/market-intelligence` is preserved as a read-only archive for the unmerged PR #7 work.
- **Runtime startup and local-data isolation hardening (2026-12-11):** defer dashboard socket binding until runtime startup, make the runtime close all stores and clients even when dashboard startup fails, add a port-conflict regression test, and ignore the entire owner-local `data/` directory so research exports and SQLite files cannot accidentally enter Git. GitHub Actions run [48580834008](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48580834008) passed on Python 3.11 and 3.12: Ruff and strict mypy clean; **220 passed, 1 opt-in integration test skipped** on each version.
- **Shared FOUNDATION helper consolidation (2026-12-11):** centralised timezone-aware UTC normalisation, finite Decimal and probability validation, epoch-millisecond conversion, and provider-increment quantity rounding. Removed duplicate implementations from AI PREDICTION, MARKET INTELLIGENCE, TRADING & EXECUTION and LEARNING & APPLICATION while preserving module-level call names and persisted instrument-key formats. GitHub Actions run [48595269921](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48595269921) passed on Python 3.11 and 3.12: Ruff and strict mypy clean; **220 passed, 1 opt-in test skipped** on each version.
