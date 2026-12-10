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

**CURRENT OBJECTIVE — BUILD THE COMPLETE PLATFORM END-TO-END FIRST.** Finish the five primary modules as one integrated local application that can autonomously collect market data, evaluate predictions, make LONG / SHORT / NO TRADE decisions, apply independent risk controls, execute and manage paper trades, record outcomes, train/evaluate models, and present system status through the application interface. Do not divert into endless indicator research or feature-by-feature optimisation before the complete paper-trading workflow operates.

**Immediate build order:** (1) finish the current AI PREDICTION & DECISION-MAKING baseline contracts without expanding into advanced feature experiments; (2) complete TRADING & EXECUTION with a full paper order/position lifecycle; (3) complete LEARNING & APPLICATION with data/outcome orchestration, model training/evaluation/versioning, API/dashboard and monitoring; (4) integrate all five scripts and verify a continuous end-to-end paper-trading workflow. FOUNDATION and MARKET INTELLIGENCE are already merged into `main`. The current AI module remains on `feature/ai-prediction`.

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
8. Do not invent interfaces independently in a branch. Agree shared contracts in Section 01 / FOUNDATION and record changes here.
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
| 05 LEARNING & APPLICATION | `src/crypto_trader/learning_application.py` | Historical outcome labels, bounded past-only feature snapshots, purged temporal splits and forecast evaluation; training, model registry, orchestration, UI and operational learning remain to be built |

A module may contain multiple classes and internal components. Keep responsibilities separated inside the file and avoid circular imports. Shared contracts belong in FOUNDATION and must remain stable.

## 5. Complete file map

This is the authoritative list of tracked project files. Keep it synchronised with the actual Git tree.

| Exact repository path | Purpose | Owner | Status |
|---|---|---|---|
| `README.md` | Project memory, architecture, current objective, file map, branch handover and integration guide | All sections | Active; mandatory update |
| `docs/DIRECTION_FEATURE_RESEARCH.md` | MAR-001-RSCH-010: deep LONG/SHORT feature-family research, evidence review, model candidates, combination hypotheses, validation, data-source requirements and implementation roadmap | AI PREDICTION & DECISION-MAKING / Sections 07–11 and 15 | Committed research specification; implementation pending |
| `docs/multi_strategy_research_specification.md` | Multi-strategy hypotheses, point-in-time liquidity/universe methodology, execution assumptions, portfolio evaluation and acceptance gates | LEARNING & APPLICATION / research backlog | Draft v0.1; research only; not a blocker for end-to-end integration |
| `.gitignore` | Excludes local secrets, environments, caches and generated files | FOUNDATION | Initial template present; review as needed |
| `.env.example` | Safe example environment variables; contains no real credentials | FOUNDATION | Initial template present |
| `pyproject.toml` | Python package metadata, runtime/development dependencies, pytest, Ruff and mypy settings | FOUNDATION | Includes python-dotenv, httpx, websockets, pytest-asyncio; integration marker and async loop scope configured |
| `src/crypto_trader/__init__.py` | Package initializer and version | FOUNDATION | Initial implementation present |
| `src/crypto_trader/foundation.py` | Primary script 01 | FOUNDATION | Implemented and merged into `main`; CI passed |
| `src/crypto_trader/market_intelligence.py` | Primary script 02 | MARKET INTELLIGENCE | Implemented and merged into `main`; CI passed; 87% module coverage |
| `src/crypto_trader/ai_prediction_decision.py` | Primary script 03 | AI PREDICTION & DECISION-MAKING | Initial inference/decision engine and independent risk gate implemented on `feature/ai-prediction`; no trained model bundled |
| `src/crypto_trader/trading_execution.py` | Primary script 04 | TRADING & EXECUTION | Scaffold only; live trading locked |
| `src/crypto_trader/learning_application.py` | Primary script 05 | LEARNING & APPLICATION | Future-only labels, past-only feature snapshots, purged chronological splits and forecast evaluation implemented; training/registry/UI pending |
| `tests/test_platform.py` | Repository contract and FOUNDATION configuration/domain/safety tests | TESTING / Section 19 | FOUNDATION suite: 34 tests passed on Python 3.11 and 3.12 |
| `tests/test_market_intelligence.py` | MARKET INTELLIGENCE adapter, normalisation, storage, quality, feature, retry and WebSocket tests plus an opt-in live smoke test | TESTING / Sections 04–08, 19 | Unit tests included in passing suite; opt-in live test skipped by default |
| `tests/test_ai_prediction_decision.py` | AI feature validation, forecast validation, horizon/leakage guards, direction policy, cost handling, instrument capabilities and independent risk-gate tests | TESTING / Sections 09–11, 19 | Latest feature-branch CI [48537710516](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48537710516): 133 passed, 1 skipped; Ruff and strict mypy clean on Python 3.11 and 3.12 |
| `tests/test_learning_application.py` | Future-only outcome labels, candle-quality checks, bounded historical feature snapshots, chronological walk-forward splits/purging and forecast evaluation | TESTING / Sections 15, 19 | Regression suite includes leakage, partial-candle and calendar-boundary safeguards |
| `.github/workflows/quality.yml` | GitHub Actions CI: lint, type check and tests on supported Python versions | Section 19 | Passed on Python 3.11 and 3.12 for commit e23c3eab |
| `.github/workflows/binance-public-connectivity.yml` | Manually triggered, read-only public Binance connectivity test; no credentials or order endpoints | Section 19 | Merged into `main`; US GitHub runner received HTTP 451; Australian VMware Ubuntu public Spot smoke test passed 2026-12-09; private trading APIs not tested |

**File map maintenance:** Before adding any file, decide whether it is truly necessary and whether its contents belong inside one of the five primary scripts. If a supporting file is needed, add it to this table in the same pull request. Never leave unlisted project files.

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

All later branches must consume these shared definitions rather than creating conflicting duplicates:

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

### LEARNING & APPLICATION shared contract surface

- **Historical labels:** `HistoricalOutcomeLabeler` pairs feature timestamps to a candle close and labels only strictly future candles, recording realised return, maximum favourable/adverse excursion, direction, and surge outcome.
- **Completeness:** candle series with duplicates, out-of-order records, instrument/timeframe mismatch, missing intervals or partial candles are rejected for training labels. Incomplete trailing horizons are omitted by `label_many()`.
- **Feature snapshots:** `LearningApplicationModule.build_historical_analysis()` uses bounded rolling lookback windows and only candles available up to each snapshot timestamp.
- **Walk-forward split:** `TemporalDatasetSplitter` partitions by unique timestamps, keeps instruments at a shared timestamp in one partition, and purges training/validation rows whose outcome windows overlap the next partition. It handles one prediction horizon per split.
- **Evaluation:** `ForecastEvaluator` reports directional accuracy and Brier score, surge Brier score/precision/recall, expected-return MAE, and prediction-interval coverage. Each evaluation batch must contain exactly one prediction horizon; it rejects mixed horizons and forecasts generated after the configured inference-delay allowance.
- **Spot label semantics:** a `SHORT` outcome label means that the market price moved down. It is a movement label, not a claim that the instrument or venue supports opening a short trade.
- **Safety boundary:** this module labels/evaluates data; it does not train or promote a model, make a live trading decision, or submit orders.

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

## 7. Cross-conversation development and integration protocol

Each architecture section may be developed in a separate ChatGPT conversation. The GitHub repository—not conversation memory—is the source of truth.

### Before starting a branch conversation

1. Open the latest `main` branch README.
2. Copy the current **Current objective**, relevant architecture section, exact file path, dependency contracts, and file map into the new conversation.
3. State the assigned module number and exact primary script.
4. Confirm the branch is based on the latest `main`.
5. Do not rely on an older prompt or an earlier README version.

### Branch assignments

| Git branch | Assigned primary script |
|---|---|
| `feature/foundation` | `foundation.py` |
| `feature/market-intelligence` | `market_intelligence.py` |
| `feature/ai-prediction` | `ai_prediction_decision.py` |
| `feature/trading-execution` | `trading_execution.py` |
| `feature/learning-application` | `learning_application.py` (dependent on AI PREDICTION head `e7eae2c77984aac4d65291439fb7c6e607dd98e7`) |

**Conversation handover — objective protection:** every new conversation must first read the latest `main` README and the relevant feature branch README. Repeat the exact permanent product objective, current objective, build pass, assigned MAR-001 section, dependencies and current file status before changing code. Do not substitute a new research agenda or feature list for the current build objective. If an idea does not help finish the end-to-end paper-trading platform or satisfy a safety/reliability requirement, record it as a future backlog item and continue the assigned work.

**AI prediction handover:** use `docs/DIRECTION_FEATURE_RESEARCH.md` as a reference and post-integration improvement backlog for Sections 09–10. Do not implement all researched feature families before end-to-end platform completion. Keep all Section 10 production code inside `src/crypto_trader/ai_prediction_decision.py`; do not create separate scripts for experts or feature families. Section 07 owns reusable causal feature calculation, Section 08 owns regime/context estimation, Section 09 owns surge-event forecasts, Section 10 owns calibrated direction/action inference, Section 11 owns independent risk controls, and Section 15 owns training, walk-forward evaluation, calibration, model registry and promotion. Any shared-contract change must be agreed and recorded before implementation.

All branches must target the same repository and use the latest shared contracts. If an upstream module's PR is still open, base dependent work on that PR's latest head commit (or wait for the owner to merge it); record the exact base SHA in this README and in the PR description. Never build a dependent module on an outdated `main` snapshot.

### Required branch handover package

Every completed branch must provide:

- The complete updated assigned primary script at its exact path.
- Updated root README, including current objective, file map, status, dependencies and integration notes.
- Tests for the assigned work and actual test command/results.
- Public classes, typed interfaces, inputs/outputs, events and error behaviour.
- Dependency additions and reasons.
- Security, performance and failure-mode notes.
- Known limitations and unfinished work.
- A concise merge/integration checklist.

Do not create a competing application or duplicate another primary script. Do not silently change shared contracts. If an upstream interface is missing or unsuitable, propose the change and update the master README as part of the agreed integration.

### Merge policy

- `main` is the stable integrated application.
- Work occurs on the assigned feature branch.
- Open a pull request into `main`.
- Review the diff and README file map.
- Run CI and relevant integration tests.
- Resolve interface conflicts before merging.
- Merge only after the section is compatible with the other modules.
- After merge, update the master README and start later work from the new `main`.

Never overwrite a newer `main` README with an older branch copy. Reconcile documentation changes during the pull request.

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

**Latest verification — PASS:** GitHub Actions run [48235448107](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48235448107) completed successfully for commit `e23c3eab641853588dd223781dace93d4d82d3a3`. Python 3.11 and 3.12 both passed Ruff, strict mypy, and pytest. Each job reported 98 tests passed, 1 opt-in integration test skipped, and 89% overall source coverage.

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
| Five-module architecture | Defined |
| Five primary Python files | Created; FOUNDATION and MARKET INTELLIGENCE implemented and merged into `main` |
| Root README project memory | Established |
| FOUNDATION configuration and safety policy | Implemented and merged; CI passed |
| FOUNDATION shared domain models and ports | Implemented and merged; CI passed |
| FOUNDATION logging and application context | Implemented and merged; CI passed |
| python-dotenv dependency | Added |
| FOUNDATION tests | 34 passing; FOUNDATION module coverage 93% |
| Remaining two primary modules (TRADING & EXECUTION and LEARNING & APPLICATION) | Scaffold only; AI PREDICTION implementation is under review on its feature branch |
| Binance Spot adapter and exchange registry | Implemented; CI passed |
| Retry, malformed-response and WebSocket failure paths | Regression tested; CI passed |
| Local SQLite history and query edge cases | Implemented and tested |
| Feature-engineering symbol validation | Hardened and tested |
| MARKET INTELLIGENCE test coverage | 87% module coverage |
| Manual read-only live Binance connectivity workflow | Public Binance Spot smoke test passed from Australian VMware Ubuntu on 2026-12-09; Binance Australia private trading APIs not tested |
| AI prediction and decision engine | Initial inference contracts, decision policy and independent risk gate implemented on `feature/ai-prediction`; PR #4 remains draft/unmerged; no trained production model |
| Learning and application | Historical feature snapshots, future labels, temporal splits and forecast evaluation are implemented on `feature/learning-application`; PR #5 remains draft/unmerged and does not yet constitute the complete application/training system |
| Trading and execution | Paper execution engine not yet implemented |
| End-to-end paper-trading application | Not complete; primary product delivery target across all five modules |
| Direction feature research | `docs/DIRECTION_FEATURE_RESEARCH.md` committed as post-integration improvement reference; advanced candidate features are not current build blockers |
| Paper trading | Pending |
| Automated model training | Pending |
| Dashboard/application | Pending |
| Live trading | Locked; owner approval required |

## 13. Change history

- **MAR-001 v1.1 — Initial repository baseline:** established five primary implementation scripts, mandatory README project memory, cross-conversation integration protocol, local-first development, private GitHub workflow, typed code/testing expectations, and paper-only safety defaults.
- **FOUNDATION implementation — PR #1 merged:** added validated application settings, redacted secret wrapper, immutable market/order/risk domain models, typed async integration ports, UTC clock, logging setup, application context, dotenv support, and automated tests. GitHub Actions passed on Python 3.11 and 3.12: Ruff clean, strict mypy clean, 34 tests passing, 93% coverage. Merge commit: `5b5ebee36aba1167c8db2ef29043b9c6d28dd859`.
- **MARKET INTELLIGENCE implementation — PR #2 merged:** based on FOUNDATION head `4b7bb2dff107e138bf592448643de4f5c794a87a`; added Binance Spot read-only market adapter, exchange capability registry, throttled/retrying HTTP requests, OHLCV history pagination, ticker WebSocket stream, SQLite market data storage, data quality checks, technical features, and market regime classification. Added `httpx`, `websockets`, and `pytest-asyncio`. Follow-up hardening added a historical repository protocol, finite-config validation, symbol consistency checks, clean WebSocket reconnect handling, expanded failure-path tests, and a manual public connectivity workflow. CI run [48235630566](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48235630566) passed on Python 3.11 and 3.12: Ruff clean, strict mypy clean, 98 passed, 1 opt-in test skipped, 89% total coverage and 87% module coverage. Merge commit: `7fd93d1f17d4cb5dc60199ef71c9127d95682ee8`. Live connectivity run [#1](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48237620227) failed with HTTP 451 from the `westus2` GitHub-hosted runner at the first `exchangeInfo` request; ticker/candle access was not verified. The owner's Australian VMware Ubuntu runtime subsequently passed the read-only public Binance Spot integration test on 2026-12-09: 1 integration test passed, the full suite reported 99 passed, Ruff passed, and mypy reported no issues in 6 source files. This confirms only the current public market-data smoke test; Binance Australia private account and order APIs remain untested.
- **AI PREDICTION & DECISION-MAKING — initial implementation on `feature/ai-prediction`:** added a model-inference protocol and validated feature/forecast contracts, configurable horizons, calibrated-probability and after-cost decision gates, global-capability-aware LONG/SHORT/NO TRADE handling, and a separate fail-closed `RiskGate` implementation with quote-asset, market-price freshness, daily-loss, drawdown, order-size, instrument-exposure, portfolio-exposure, open-position and bounded reduce-only checks. No trained production model or ML dependency is included; training, calibration, walk-forward evaluation and promotion remain in LEARNING & APPLICATION. Added `tests/test_ai_prediction_decision.py`. GitHub Actions run [48244990656](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48244990656) passed on Python 3.11 and 3.12: Ruff passed, mypy reported no issues in 6 source files, and pytest reported 123 passed, 1 skipped, with 89% total source coverage. The one skip is the existing opt-in external Binance test, disabled in CI.

- **Direction feature research — MAR-001-RSCH-010:** added `docs/DIRECTION_FEATURE_RESEARCH.md` on `feature/ai-prediction`. Covers 12 candidate feature families, published evidence and limitations, eight logical expert groups, feature-interaction hypotheses, statistical/tree/regime/deep-learning model candidates, multi-horizon targets, cost-aware LONG/SHORT/NO TRADE semantics, point-in-time data integrity, purged walk-forward validation, multiple-testing controls, Binance/public-data source documentation, PC resource tiering, acceptance criteria and staged implementation priorities. This is research only: no feature family or model is claimed to be implemented, trained, profitable or production-approved. Research commit: `118f4e3779b3832f3598af3159659fa2dcd34096`.
- **LEARNING & APPLICATION — initial evaluation foundation:** added future-only OHLCV outcome labels, bounded past-only historical feature snapshots, chronological walk-forward train/validation/test splits with label-window purging, and deterministic forecast metrics. No ML library, model training, calibration, registry or promotion logic is included.
- **Multi-strategy research specification — draft v0.1 (2026-12-10):** added `docs/multi_strategy_research_specification.md` as future research backlog. It defines trend-following, momentum, breakout, mean-reversion, volatility-adaptive risk and cross-asset hypotheses, point-in-time liquidity cohorts, conservative execution costs and portfolio acceptance gates. It does not authorise a strategy or delay the current end-to-end paper-trading build.

Update this history when architecture, contracts, file layout, or project status materially changes.
- **MAR-001 v1.2 — End-to-end-first build strategy (owner decision, 2026-12-10):** supersedes the previous plan to implement and optimise feature families one by one before completing the application. The next delivery target is one complete local, integrated autonomous paper-trading application across the five primary scripts. Complete the AI baseline, paper execution, learning/application operations, then end-to-end integration. Use the current baseline feature set and abstain with NO TRADE when data/model readiness is insufficient. Begin accumulating available baseline data as soon as collectors are operational; defer advanced feature/source expansion, expert ensembles and model optimisation until the complete paper workflow is functional. The direction research document remains a future improvement reference. Live trading remains locked.


## Reduce-only risk-gate hardening (2026-12-10)

The independent risk manager now requires an authoritative signed base-asset position quantity in `PortfolioRiskSnapshot.instrument_position_quantity` (positive = long, negative = short). The field defaults to zero for compatibility, but that default intentionally fails closed for reduce-only orders. A reduce-only SELL is permitted only against an existing long position; a reduce-only BUY is permitted only against an existing short position on an instrument whose capabilities support shorting. The requested quantity must not exceed the absolute open position quantity, and its reference-price notional must not exceed the reported instrument exposure. Missing position quantity, wrong-side requests, unsupported short positions, excess quantity and excess notional are rejected. The risk manager still does not submit or modify orders.

Regression tests replace the previous unsafe BUY-against-long approval expectation and cover valid long reductions, wrong-side orders, absent signed position state, excess quantity, excess notional, valid short reductions and unsupported short positions. These changes are part of PR #4. GitHub Actions run [48534237287](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48534237287) passed on Python 3.11 and 3.12: **130 passed, 1 skipped**, Ruff clean, strict mypy clean with no issues in six source files. Any portfolio provider integrated later must supply signed position quantity atomically with its exposure snapshot.


## Owner-side real-data verification — 180-day labels and temporal splits (2026-12-09)

The owner ran the learning implementation on the locally stored 180-day, 1h Binance Spot history for the ten selected USDT pairs (BTC, ETH, BNB, SOL, XRP, DOGE, ADA, TRX, LINK and LTC). Window: 2026-06-12 08:00 UTC through 2026-12-09 08:00 UTC. Each series contained 4,320 candles and produced 4,300 historical analyses after warm-up.

| Horizon | Labels | LONG | NO TRADE | SHORT | Surge |
|---|---:|---:|---:|---:|---:|
| 1h | 42,990 | 15,999 (37.2%) | 10,884 (25.3%) | 16,107 (37.5%) | 113 (0.26%) |
| 4h | 42,960 | 18,470 (43.0%) | 5,621 (13.1%) | 18,869 (43.9%) | 893 (2.08%) |
| 24h | 42,760 | 19,552 (45.7%) | 2,058 (4.8%) | 21,150 (49.5%) | 8,505 (19.89%) |

| Horizon | Train | Validation | Test | Purged train / validation |
|---|---:|---:|---:|---:|
| 1h | 30,080 | 6,440 | 6,450 | 10 / 10 |
| 4h | 30,030 | 6,400 | 6,450 | 40 / 40 |
| 24h | 29,690 | 6,170 | 6,420 | 240 / 240 |

Train / validation / test surge prevalence was 0.20% / 0.20% / 0.64% (1h), 1.53% / 1.63% / 5.13% (4h), and 17.41% / 16.08% / 35.81% (24h). The 24h test rate is more than twice the training rate, indicating substantial temporal event-rate drift. The 1h surge target remains rare, with only 41 test positives. These are target-label distributions, not forecast metrics or evidence of trading skill. Preserve the test partition without threshold or parameter fitting. Asset returns and adjacent time observations are correlated, so panel row counts are not independent sample counts.

**Universe scope clarification:** these ten instruments are a deliberately selected validation cohort only. They are not the target universe, an implementation cap, or a permanent allowlist. Market intelligence must remain globally scoped and dynamically discover eligible instruments from the supported data sources. The present verified local history is limited to these ten Binance Spot pairs; complete-universe coverage has not yet been measured, and Binance Spot is the current implemented adapter rather than proof of multi-venue coverage.

**Next step:** dynamically enumerate the full eligible instrument universe supported by current adapters, measure historical coverage, and backfill missing series in bounded/resumable batches. Then repeat the label/split and prior-baseline evaluation on that expanded data. A pilot-only train-prior baseline may be used to validate evaluation mechanics, but must not be presented as a full-market benchmark.


## Owner-side dynamic global instrument discovery — Binance Spot (2026-12-09)

The owner ran read-only dynamic instrument discovery from the Australian VMware Ubuntu runtime against the current Binance Spot adapter using active instruments, all quote assets, and the historical-OHLCV-capable adapter selection. Result:

- **1,390 active instruments**
- **539 distinct base assets**
- **26 quote assets**
- **1,390 Spot instruments**; the current adapter exposed no other product type in this discovery.
- No fixed symbol list or ten-instrument cap was supplied.
- No candles were downloaded and no historical coverage was measured in this run.

Instrument counts by quote asset:

| Quote asset | Instruments | Quote asset | Instruments |
|---|---:|---|---:|
| USDT | 538 | TRY | 307 |
| USDC | 256 | U | 48 |
| USD1 | 31 | EUR | 29 |
| FDUSD | 29 | IDR | 29 |
| JPY | 27 | BTC | 26 |
| BRL | 18 | ETH | 12 |
| THB | 9 | USD | 7 |
| BNB | 5 | MXN | 5 |
| ARS | 4 | USDS | 2 |
| AED | 1 | COP | 1 |
| EURI | 1 | KZT | 1 |
| RLUSD | 1 | SOL | 1 |
| XRP | 1 | ZAR | 1 |

The 10-pair 180-day dataset remains a validation cohort only. The dynamic discovery result demonstrates that the currently available Binance Spot adapter exposes a much broader eligible set; it does **not** establish that every discovered instrument has 180 days of history, is liquid, is suitable for trading, or is supported by another venue. Retain full instrument identity including exchange, market/product type, base and quote assets.

**Next step:** run a read-only 180-day SQLite coverage audit over all 1,390 discovered instruments before any broad backfill. Report full/partial/zero coverage and per-series quality. Backfill only eligible missing ranges in bounded, restartable batches, prioritising a deliberate data-quality/market-eligibility process rather than a permanent ten-pair limit. The current verified adapter is Binance Spot only; global multi-venue coverage requires additional adapters.


## Owner-side full-universe local 180-day coverage audit — Binance Spot (2026-12-09)

The owner ran a read-only SQLite coverage audit for every active instrument returned by dynamic Binance Spot discovery with all quote assets and historical-OHLCV capability selected. Window: 2026-06-12 08:00 UTC through 2026-12-09 08:00 UTC; timeframe: 1h; expected grid: 4,320 candle opens per discovered instrument.

- Instruments discovered and audited: **1,390**, across **539 base assets** and **26 quote assets**.
- Complete 180-day local series: **10** (all ten existing USDT pilot pairs).
- Partial local series: **0**.
- Zero stored candles in the requested window: **1,380**.
- Quality-issue series: **0**; audit errors: **0**.
- Within USDT: 10/538 complete, 528/538 zero stored.
- No candle downloads occurred; the existing SQLite database was not modified.

Only 0.72% of discovered instruments currently have complete local 180-day coverage; 99.28% have no local candles in the audited window. This is a statement about local storage, **not** proof that the 1,380 instruments lack exchange history. Active exchange status does not establish when a market was listed, when its first candle exists, current liquidity, or trading suitability. A fixed 4,320-candle expected grid for every active instrument overstates the missing history for markets listed after the audit start.

**Required next step before broad backfill:** probe the public historical endpoint with a single non-persisting 1h kline request per discovered instrument, starting at the audit-window boundary. Record the first returned candle timestamp (or no returned candle), then calculate each market's actually available interval and eligible expected candle count. Use bounded request pacing and persist the probe inventory as a report. Do not treat zero local coverage as a data-fetch failure, and do not launch a blind 1,380-instrument/180-day backfill. After establishing each series' first available candle, apply explicit data/market eligibility and liquidity rules, then sync actual missing intervals in resumable batches. Preserve all discovered instruments in the universe inventory; any collection or modelling exclusions must be explicit, reason-coded and revisitable.

The audit is structural coverage evidence only. It does not establish liquidity, forecast skill, investment suitability, or complete global multi-venue coverage; Binance Spot is the only currently implemented public historical adapter.


## Owner-side 180-day first-kline availability probe — full Binance Spot universe (2026-12-09)

The owner issued one public 1h kline request per each of the 1,390 dynamically discovered active Binance Spot instruments, using the 180-day window start (2026-06-12 08:00 UTC), end (2026-12-09 08:00 UTC), request limit 1, and `persist=False`. No candles were downloaded into SQLite and the local database was not modified.

- First returned candle exactly at the window start: **1,218 instruments** (87.63% of all discovered).
- First returned candle after the window start: **166 instruments** (11.94% of all discovered).
- No kline returned in the requested window: **0 instruments**.
- Probe errors: **6 instruments** (0.43%); these remain unresolved and must not be classified as unavailable.
- Successful first-candle response: **1,384 / 1,390 (99.57%)**.

The first returned kline establishes an observed candle boundary within the requested window, not necessarily an official listing date or continuous hourly history. For the 166 later-starting instruments, use the exact timestamp in `binance_spot_180d_first_candle_probe.csv` to derive a per-instrument provisional expected start. Some hourly bars may be absent when there were no trades; the continuous-hour coverage validator can flag those as gaps and this must be distinguished from a request/persistence failure or genuinely unavailable history.

**Next steps:** inspect the six exact errors from the probe CSV; retain them as unresolved records until retried/classified. Summarise first-candle timestamps for the 166 later-starting instruments. Then run bounded incremental sync only for returned historical ranges, starting at each instrument's observed first candle (or the window boundary for 1,218 series), and report page failures, persisted counts and post-sync quality separately. Do not use discovery status or a single first candle as a liquidity/trading eligibility criterion; add an explicit volume/spread/liquidity screening stage before modelling or paper-trading universe selection. The present probe covers Binance Spot only.


## Owner-side Unicode-symbol adapter verification and quality checks (2026-12-09)

After merging the Unicode-aware symbol-validation change into the local `feature/historical-data-backfill` checkout, the owner ran the actual `MarketIntelligenceModule.get_candles(..., persist=False)` path for all six previously rejected symbols. All six returned a 1h candle:

| Instrument | First returned candle (UTC) | Adapter result |
|---|---|---|
| `币安人生/U` | 2026-06-12 08:00 | PASS |
| `币安人生/USD1` | 2026-06-12 08:00 | PASS |
| `币安人生/USDC` | 2026-06-12 08:00 | PASS |
| `币安人生/USDT` | 2026-06-12 08:00 | PASS |
| `牛来/USDC` | 2026-09-09 14:00 | PASS |
| `牛来/USDT` | 2026-09-09 14:00 | PASS |

All calls used `persist=False`; the local SQLite database was not modified by this symbol verification. The owner then ran the full local quality checks on the updated branch:

- `python -m pytest -q`: **123 passed, 1 skipped** (the opt-in live public Binance integration test).
- `ruff check src tests`: passed.
- `mypy src`: passed, no issues in 6 source files.

The Unicode-aware implementation uses Python's `str.isalnum()` and retains the 2–30 character validation and Binance exchange/product checks. Regression tests cover all six confirmed symbols and invalid punctuation/whitespace/length cases. The previous six probe errors are now resolved as adapter-validation defects, not unavailable instruments. After retrying the six Unicode symbols through the corrected adapter, the reconciled first-candle totals are **1,222 at the window start, 168 later starts, zero no-data results and zero unresolved probe errors (1,390/1,390 verified)**. The original first-kline CSV still contains the six initial error rows until refreshed locally.

The existing first-kline CSV still contains the original six `probe_error` rows until the owner refreshes those rows; the direct adapter test output is the current verification evidence. No historical bulk backfill has yet been performed for the expanded universe.



## Partial-candle protection in historical learning (2026-12-10)

The LEARNING & APPLICATION history validator now independently checks candle opening alignment and expected close boundaries before accepting historical inputs. Both `HistoricalOutcomeLabeler` and `LearningApplicationModule.build_historical_analysis()` reject shortened or misaligned candles even when the existing upstream quality-report schema does not expose a partial-candle counter. Where the newer MARKET INTELLIGENCE report is available, its partial-candle count is consistent with this boundary check. This prevents shortened provider candles from entering training features or forward-outcome anchors merely because older quality reports classify them only as valid records.

The boundary check uses the shared timeframe-duration contract and handles calendar-month and week boundaries. Two regression tests cover a partial candle in an otherwise gap-free sequence: one verifies future-outcome labeling is rejected, and the other verifies historical feature-snapshot construction is rejected. The policy is deliberately strict for learning inputs; MARKET INTELLIGENCE live feature calculation retains its separate latest-complete-contiguous-window behaviour.



## Independent instrument-capability checks in the AI risk gate (2026-12-10)

Non-reduce-only BUY orders now require long capability; non-reduce-only SELL orders require short capability. Inactive instruments are rejected before the portfolio provider is called. Explicit reduce-only exits remain on the signed-position direction and quantity validation path. Regression tests cover unsupported Spot short orders, unsupported long orders and inactive instruments. GitHub Actions run [48537710516](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48537710516) passed on Python 3.11 and 3.12: 133 passed, 1 skipped; Ruff and strict mypy clean.

## Exact weekly/monthly calendar-boundary validation in historical Learning (2026-12-10)

Learning's independent historical-series validator now requires weekly/monthly candle openings to have zero microseconds and fall exactly on the UTC calendar boundary. It rejects a one-millisecond offset rather than treating it as a complete candle. Regression coverage tests both 1w and 1M intervals. The integrated branch CI result is pending.


## Integrated AI + Learning dependency sync and verification (2026-12-10)

The Learning branch's current integration commit is `9c5f723ee8dc501e8f6a8093f6d236500d52f195`, with AI PREDICTION head `e7eae2c77984aac4d65291439fb7c6e607dd98e7` as its first parent and the prior Learning branch history as its second parent. The Learning pull request remains based on `feature/ai-prediction`; the PR diff is limited to `README.md`, `docs/multi_strategy_research_specification.md`, `src/crypto_trader/learning_application.py`, and `tests/test_learning_application.py`.

GitHub Actions run [48538962332](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48538962332) passed on Python 3.11 and 3.12: **161 passed, 1 skipped**, Ruff clean, strict mypy clean with no issues in six source files. The only skip is the opt-in read-only Binance public integration test. PR #5 remains draft and unmerged. This validates the current code/tests, not model training, production calibration, paper execution or live trading.
