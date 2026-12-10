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

**CURRENT OBJECTIVE — Complete review and safe integration of bounded, restart-safe historical data collection for dynamically discovered Binance Spot instruments. The read-only local 180-day 1h coverage audit across 1,390 active instruments found 10 complete local series and 1,380 with no locally stored candles; this was a storage finding, not evidence that exchange history was unavailable. The subsequent first-kline availability probe is now reconciled for all 1,390 instruments: 1,222 returned a first candle at the 2026-06-12 08:00 UTC window boundary and 168 returned a later first candle; after retrying six Unicode symbols, there are zero unresolved probe errors and zero no-data results. A first returned candle does not prove continuous history, official listing date, liquidity or trading eligibility. PR #6 extends the canonical MARKET INTELLIGENCE module with bounded backfill, point-in-time coverage audit and restart-safe gap-only sync. The sync now requests through the final missing candle's close time, including one-candle gaps. No broad 1,390-instrument bulk backfill has been performed; any collection must remain explicitly bounded, quality-checked and reason-coded. The SQLite schema migration adds exchange/market/product-aware keys and copies legacy data, so preserve a verified backup and reconcile row counts before first use against the large existing local database. Binance Spot remains the only verified public historical adapter; no multi-venue coverage is implied. No model training, calibration, promotion or live trading is authorised.**

FOUNDATION PR [#1](https://github.com/NOMORE-M/crypto-ai-trader/pull/1) and MARKET INTELLIGENCE PR [#2](https://github.com/NOMORE-M/crypto-ai-trader/pull/2) have both been merged into `main` as merge commits, in dependency order. FOUNDATION merge commit: `5b5ebee36aba1167c8db2ef29043b9c6d28dd859`. MARKET INTELLIGENCE merge commit: `7fd93d1f17d4cb5dc60199ef71c9127d95682ee8`. The MARKET INTELLIGENCE implementation was based on FOUNDATION head `4b7bb2dff107e138bf592448643de4f5c794a87a`, preserving the shared-contract dependency.

MARKET INTELLIGENCE contains a read-only Binance Spot adapter, dynamic exchange/instrument registry, request pacing/retries, normalised ticker/order-book/OHLCV data, paginated historical retrieval, optional per-symbol WebSocket ticker streams, local SQLite history, candle quality validation, deterministic technical features, and market-regime context. Binance Spot is correctly marked as not supporting short positions. USDT remains the default quote asset, with an explicit all-quote-assets discovery option for global data analysis. Historical persistence is exposed through `HistoricalMarketDataRepository`, with SQLite as the initial local implementation.

The canonical `feature/market-intelligence` branch carries the follow-on work in PR [#6](https://github.com/NOMORE-M/crypto-ai-trader/pull/6) and adds bounded multi-instrument/timeframe backfill orchestration, explicit all-quote-asset discovery, exact discovered-symbol allow-listing, per-series quality/failure summaries, optional instrument/candle/concurrency limits, and filtering of unclosed trailing candles. SQLite keys include exchange, market and product type for both candles and tickers; legacy rows migrate as crypto Spot. Local databases and SQLite journal files are excluded from Git. **Owner-side read-only SQLite schema/integrity audit (2026-12-10, Australian Ubuntu VMware):** `data/market_data.sqlite3` contains 5,709,886 candle rows and zero ticker rows. `PRAGMA quick_check` returned `ok`. The candle primary key already includes `(exchange_id, market_type, product_type, symbol, timeframe, open_time_ms)` and the ticker primary key includes `(exchange_id, market_type, product_type, symbol, observed_at_ms)`. The existing `idx_candles_range` and `idx_tickers_latest` definitions also match the current application schema. Therefore this existing database does not require the legacy-key table migration; the current code's primary-key compatibility check will not rebuild either table. This audit used a read-only SQLite connection and did not modify the database. It now also exposes `audit_historical_coverage()` (expected versus stored completed-candle opens, first/last boundaries, missing contiguous ranges and coverage percentage) and `sync_historical_data()` (requests only missing ranges, commits pages immediately, and resumes from stored candles on the next run). A one-candle missing-range defect was found during final review and fixed by setting each request end to the final missing candle's close time; a Binance-adapter regression test now covers that case. Existing candle rows are the durable progress record; there is no separate job/checkpoint table or scheduler. Sync requires an aligned UTC start boundary, is limited to one exchange per call, accepts pages up to 1,000 candles and caps a coverage audit at two million expected candles. Latest CI on corrected head `8dcfc2e301925cd5958d49ad82270ba44615bc49`, run [48525469336](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48525469336), passed on Python 3.11 and 3.12: Ruff, strict mypy and tests all passed. Tests cover boundary/internal gaps, missing-range-only fetches, no-fetch repeat runs, page-level persistence and simulated failure/resume. **Owner-side Australian VMware verification of the real SQLite dataset — PASS (2026-12-09):** the audit reported 1,440/1,440 expected 1m candles (100.00%, complete) for each of the ten previously tested pairs over 2026-12-08 07:40 to 2026-12-09 07:40 UTC. Incremental sync then reported 10/10 complete, 0 failed, 0 candles received, 0 persisted, 0 pages committed; the immediate repeat sync also received and persisted zero candles. This confirms real-database coverage accounting and the no-gap/no-op idempotency path from the owner's runtime. The earlier no-gap audit did not exercise missing-range retrieval. Subsequent seven-day and 30-day Australian VMware pilots did exercise live missing-range HTTP retrieval and durable page commits against Binance public Spot endpoints; deterministic CI tests additionally cover simulated page failure and resume. No deliberate live interruption test has been performed. The two Australian VMware public Binance Spot 1m pilots remain recorded: BTC/USDT and ETH/USDT over two hours (240 completed candles persisted/read back, both 100/100); then ten selected USDT pairs over 24 hours (14,410 returned in aggregate, 14,400 fully closed candles persisted/read back, ten of ten coverage checks passed with exact boundaries and 100/100 quality). Those 1m pilots do not establish global market coverage, other venues/products, longer-history completeness or trading performance. **Seven-day live incremental-sync pilot — PASS (2026-12-09, Australian VMware Ubuntu):** for BTC, ETH, BNB, SOL, XRP, DOGE, ADA, TRX, LINK and LTC, timeframe 1h, UTC window 2026-12-02 08:00 through 2026-12-09 08:00, initial coverage was 0/168 for each series. Sync fetched 1,680 candles and persisted 1,680 across 20 committed pages, with 10/10 series complete, 0 failures and 100.00% coverage (168/168 each). The immediate repeat sync was 10/10 complete with 0 received and 0 persisted. This verifies real missing-range requests to the public Binance Spot API, page persistence and no-op idempotency for this exact sample. The pilot does not establish other venues/products, global universe completeness, predictive performance or profitability; simulated interruption/resume remains covered by CI rather than a live forced-interruption test. No private account or order endpoints were used. **Thirty-day stored-data quality audit — PASS (2026-12-09, Australian VMware Ubuntu):** read-only validation checked 7,200 candles across the same ten symbols. Every pair had 720 candles, 100.00% coverage and quality score 100; missing intervals, duplicate timestamps, out-of-order records, unexpected timestamps and checked OHLCV anomalies were all zero. This supports structural completeness and plausibility for the tested fields in this sample, not broader market representativeness or predictive value. **Thirty-day incremental extension — PASS (2026-12-09, Australian VMware Ubuntu):** same ten symbols, 1h, 2026-11-09 08:00 to 2026-12-09 08:00 UTC. Each series initially contained 168/720 candles (23.33%); sync fetched and persisted exactly 552 missing older candles per pair, 5,520 total, across 60 pages. All ten reached 720/720 (100%), with zero failures; repeat sync received and persisted zero. This demonstrates that sync extends existing series by fetching only missing older ranges while retaining the recent seven-day segment. This remains a selected Binance Spot sample, not evidence of global universe completeness, performance or profitability.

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
| `README.md` | Project memory, architecture, current objective, file map, branch handover and integration guide | All sections | Active; mandatory update |
| `.gitignore` | Excludes local secrets, environments, caches, generated files and local SQLite market-data stores/journals | FOUNDATION | Updated for the local market-data database |
| `.env.example` | Safe example environment variables; contains no real credentials | FOUNDATION | Initial template present |
| `pyproject.toml` | Python package metadata, runtime/development dependencies, pytest, Ruff and mypy settings | FOUNDATION | Includes python-dotenv, httpx, websockets, pytest-asyncio; integration marker and async loop scope configured |
| `src/crypto_trader/__init__.py` | Package initializer and version | FOUNDATION | Initial implementation present |
| `src/crypto_trader/foundation.py` | Primary script 01 | FOUNDATION | Implemented and merged into `main`; CI passed |
| `src/crypto_trader/market_intelligence.py` | Primary script 02 | MARKET INTELLIGENCE | Core adapter/storage/analysis merged into `main`; bounded backfill, coverage audit and resume-safe incremental sync on PR #6; CI passed |
| `src/crypto_trader/ai_prediction_decision.py` | Primary script 03 | AI PREDICTION & DECISION-MAKING | Scaffold only |
| `src/crypto_trader/trading_execution.py` | Primary script 04 | TRADING & EXECUTION | Scaffold only; live trading locked |
| `src/crypto_trader/learning_application.py` | Primary script 05 | LEARNING & APPLICATION | Scaffold only |
| `tests/test_platform.py` | Repository contract and FOUNDATION configuration/domain/safety tests | TESTING / Section 19 | FOUNDATION suite: 34 tests passed on Python 3.11 and 3.12 |
| `tests/test_market_intelligence.py` | MARKET INTELLIGENCE adapter, normalisation, storage, quality, feature, retry, WebSocket, backfill, coverage audit, incremental sync/resume, SQLite migration and opt-in live smoke tests | TESTING / Sections 04–08, 19 | Latest branch CI: 113 passed, 1 opt-in integration test skipped; Ruff and strict mypy passed on Python 3.11 and 3.12 |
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
- **Historical persistence, coverage and collection:** `HistoricalMarketDataRepository`, `SQLiteMarketDataStore`, `HistoricalBackfillSeriesResult`, `HistoricalBackfillReport`, `HistoricalCoverageGap`, `HistoricalCoverageReport`, `HistoricalSyncSeriesResult`, and `HistoricalSyncReport`; bounded backfill, coverage audit and incremental sync are orchestrated by `MarketIntelligenceModule`.
- **Analysis:** `DataQualityReport`, `MarketFeatureSet`, `MarketContext`, `MarketAnalysis`, `MarketFeatureEngine`, `MarketContextEngine`.
- **Safety boundary:** this module retrieves/analyses market data only. It does not create or submit orders.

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
| `feature/learning-application` | `learning_application.py` |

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
| Testing | pytest | Latest coverage/sync branch CI: 113 passed, 1 opt-in integration test skipped on Python 3.11 and 3.12 |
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
| Remaining three primary modules | Scaffold only |
| Binance Spot adapter and exchange registry | Implemented; CI passed |
| Retry, malformed-response and WebSocket failure paths | Regression tested; CI passed |
| Local SQLite history and query edge cases | Implemented and tested |
| Historical backfill, coverage and quality audit | CI: 113 passed, 1 skipped, 90% coverage; Australian VMware: ten pairs × 180 days × 1h = 43,200 candles, all 4,320/4,320 and 100%; all ten quality scores 100; zero missing/duplicate/out-of-order/unexpected rows and zero checked OHLCV anomalies; 36,000 candles fetched across 40 pages; repeat sync no-op |
| Feature-engineering symbol validation | Hardened and tested |
| MARKET INTELLIGENCE test coverage | 87% module coverage |
| Manual read-only live Binance connectivity workflow | Public Binance Spot smoke test passed from Australian VMware Ubuntu on 2026-12-09; Binance Australia private trading APIs not tested |
| AI prediction and decision engine | Pending |
| Paper trading | Pending |
| Automated model training | Pending |
| Dashboard/application | Pending |
| Live trading | Locked; owner approval required |

## 13. Change history

- **MAR-001 v1.1 — Initial repository baseline:** established five primary implementation scripts, mandatory README project memory, cross-conversation integration protocol, local-first development, private GitHub workflow, typed code/testing expectations, and paper-only safety defaults.
- **FOUNDATION implementation — PR #1 merged:** added validated application settings, redacted secret wrapper, immutable market/order/risk domain models, typed async integration ports, UTC clock, logging setup, application context, dotenv support, and automated tests. GitHub Actions passed on Python 3.11 and 3.12: Ruff clean, strict mypy clean, 34 tests passing, 93% coverage. Merge commit: `5b5ebee36aba1167c8db2ef29043b9c6d28dd859`.
- **MARKET INTELLIGENCE implementation — PR #2 merged:** based on FOUNDATION head `4b7bb2dff107e138bf592448643de4f5c794a87a`; added Binance Spot read-only market adapter, exchange capability registry, throttled/retrying HTTP requests, OHLCV history pagination, ticker WebSocket stream, SQLite market data storage, data quality checks, technical features, and market regime classification. Added `httpx`, `websockets`, and `pytest-asyncio`. Follow-up hardening added a historical repository protocol, finite-config validation, symbol consistency checks, clean WebSocket reconnect handling, expanded failure-path tests, and a manual public connectivity workflow. CI run [48235630566](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48235630566) passed on Python 3.11 and 3.12: Ruff clean, strict mypy clean, 98 passed, 1 opt-in test skipped, 89% total coverage and 87% module coverage. Merge commit: `7fd93d1f17d4cb5dc60199ef71c9127d95682ee8`. Live connectivity run [#1](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48237620227) failed with HTTP 451 from the `westus2` GitHub-hosted runner at the first `exchangeInfo` request; ticker/candle access was not verified. The owner's Australian VMware Ubuntu runtime subsequently passed the read-only public Binance Spot integration test on 2026-12-09: 1 integration test passed, the full suite reported 99 passed, Ruff passed, and mypy reported no issues in 6 source files. This confirms only the current public market-data smoke test; Binance Australia private account and order APIs remain untested.
- **Historical market-data backfill, coverage audit and incremental sync — PR #6 draft:** the canonical `feature/market-intelligence` branch implements bounded historical backfill plus `MarketIntelligenceModule.audit_historical_coverage()` and `sync_historical_data()`. The audit calculates expected fully closed candle opens from aligned UTC bounds, reports stored/missing/unexpected counts, coverage percentage, first/last expected and stored opens, contiguous missing ranges, and standard data-quality metrics. Incremental sync fetches only those gaps, persists each page immediately, and recomputes coverage after the run. The existing SQLite candle rows plus their unique series/time primary key are the restart-safe progress record; repeated complete syncs make no exchange candle requests, and interrupted syncs resume from the earliest missing open. This is not a separate checkpoint/job-state table or background scheduler. Sync targets a single exchange per call, requires a timeframe-aligned UTC start, allows page sizes 1–1,000, and coverage audit is capped at two million expected candle opens per series. Tests cover edge/internal gaps, exact range selection, idempotent no-op reruns, per-page persistence, simulated interruption/resume, and per-series caps. CI run [48255582843](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48255582843) passed on Python 3.11 and 3.12: Ruff and strict mypy clean; 113 passed, 1 opt-in integration test skipped, 90% total coverage. **Owner-side Australian VMware verification (2026-12-09):** against the real SQLite DB, all ten tested 1m pairs reported 1,440/1,440 expected candles and 100.00% coverage. Sync and immediate repeat sync each reported 10/10 complete, no failures, 0 candles received and 0 persisted. This validates live discovery plus local coverage audit/no-gap idempotency. The initial no-gap audit did not exercise missing-range retrieval. Subsequent seven-day and 30-day Australian VMware pilots verified live missing-range HTTP retrieval and page commits; CI additionally covers simulated interruption and resume. No deliberate live interruption test has been performed. Earlier public Binance Spot pilots were: BTC/USDT and ETH/USDT over a 2-hour 1m window (240 completed candles persisted/read back, both quality 100/100); ten selected USDT pairs over a 24-hour 1m window (14,410 rows returned in aggregate, 14,400 fully closed candles persisted/read back, all ten passed exact boundary and internal coverage checks). The next step is a bounded, per-instrument/horizon historical-label and walk-forward evaluation pilot using PR #5 after respecting its PR #4 dependency; no model training or promotion is authorised by this data-quality result. These samples do not prove broader market coverage, other venues/products, profitability or predictive performance. Binance Australia private account/order APIs and live trading remain untested.
- **Australian VMware 180-day incremental extension — PASS (2026-12-09):** same ten selected Binance Spot USDT pairs, timeframe 1h, UTC 2026-06-12 08:00 through 2026-12-09 08:00. Initial coverage was 720/4,320 (16.67%) per pair. Incremental sync received and persisted exactly 3,600 missing older candles per pair, 36,000 total, across 40 committed pages; 10/10 series complete, zero failures and final coverage 4,320/4,320 (100%) each. Immediate repeat sync: 10/10 complete, zero received and zero persisted. This validates live older-range extension on the selected symbols; 180-day quality audit and learning-label regeneration remain pending.
- **Australian VMware 180-day data-quality audit — PASS (2026-12-09):** read-only audit of the same ten selected Binance Spot USDT series over 2026-06-12 08:00 to 2026-12-09 08:00 UTC. Every series contained 4,320 candles with 100.00% coverage and quality score 100; missing intervals, duplicate timestamps, out-of-order records, unexpected timestamps and checked OHLCV anomalies were all zero. Total audited rows: 43,200. This confirms structural completeness/plausibility for the inspected fields in this sample, not market-wide representativeness or strategy performance. The next step is to repeat historical labels and purged temporal splits on the learning branch.
- **Downstream LEARNING & APPLICATION real-data label/split pilot (2026-12-09):** the owner ran PR #5's future-only labeller and purged chronological splitter on the verified 30-day ten-pair 1h dataset. It generated 6,990 1h, 6,960 4h and 6,760 24h labels. The fixed 5% surge threshold yielded prevalence 0.59%, 4.76% and 34.41% respectively. All horizons produced non-empty 70/15/15 partitions; purged training/validation counts were 10/10 (1h), 40/40 (4h), and 240/240 (24h). The test surge prevalence rose to 1.71% (1h), 11.14% (4h), and 56.76% (24h), compared with training prevalence 0.27%, 2.90% and 29.44%. The 1h test set contained only 18 surge positives; the 24h test period has a significant event-rate shift. These are labels and split diagnostics, not forecast results. Rows across ten crypto assets and adjacent times are correlated, not independent. No model was trained. Next step is to extend history to at least 180 days and evaluate a train-only prior baseline over chronological holdouts without tuning on the test partition.

Update this history when architecture, contracts, file layout, or project status materially changes.


## Downstream 180-day learning verification and market-universe scope (2026-12-09)

The owner completed the dependent learning-branch pilot using the verified 180-day, 1h source history for the same ten selected Binance Spot USDT pairs (BTC, ETH, BNB, SOL, XRP, DOGE, ADA, TRX, LINK and LTC), covering 2026-06-12 08:00 through 2026-12-09 08:00 UTC. All three label horizons and purged chronological splits passed:

| Horizon | Labels | Train / validation / test | Purged train / validation |
|---|---:|---:|---:|
| 1h | 42,990 | 30,080 / 6,440 / 6,450 | 10 / 10 |
| 4h | 42,960 | 30,030 / 6,400 / 6,450 | 40 / 40 |
| 24h | 42,760 | 29,690 / 6,170 / 6,420 | 240 / 240 |

Train / validation / test surge prevalence was 0.20% / 0.20% / 0.64% (1h), 1.53% / 1.63% / 5.13% (4h), and 17.41% / 16.08% / 35.81% (24h). This is downstream label/split evidence, not a forecast-skill result. The 24h test surge rate is substantially higher than train/validation, and the 1h test set contains only 41 surge positives. Do not fit thresholds or parameters on test data.

**Critical scope clarification:** the ten pairs are only a selected pilot cohort used to validate backfill, audit, labelling and temporal-split mechanics. They are not a target-universe restriction or permanent symbol allowlist. The product requirement remains dynamic discovery and analysis of all eligible global instruments supported by the data adapters, independently of the initial Binance Australia execution venue. This PR currently implements Binance Spot historical collection; additional global venues/products need their own adapters and verification. The present 180-day quality evidence must not be interpreted as complete global-universe coverage.

**Next validation:** use dynamic discovery to inventory all eligible supported instruments and quote assets, report history coverage, and backfill missing ranges in bounded, resumable batches. Keep collection limits operational (rate, page, concurrency, runtime) rather than imposing a ten-instrument product cap. Re-run the downstream learning checks on the expanded universe after the relevant data-quality audits.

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
## Unicode Binance Spot symbol compatibility fix (2026-12-09)

The owner verified all six instruments previously rejected by the local ASCII-only symbol validator with direct public Binance `/api/v3/klines` requests. All six returned HTTP 200 and one candle:

- `币安人生/U`, `币安人生/USD1`, `币安人生/USDC`, `币安人生/USDT` returned the same first candle open timestamp, 2026-06-12 08:00 UTC (`1781251200000`).
- `牛来/USDC`, `牛来/USDT` returned first candle open timestamp 2026-09-09 14:00 UTC (`1788962400000`).

The adapter's previous `^[A-Z0-9]{2,30}$` guard rejected these valid Unicode alphanumeric symbols before making a request. The source change removes the ASCII-only regular expression and retains the 2–30 character bound while using Python Unicode-aware `str.isalnum()`. New unit tests cover all six confirmed symbols and continue to reject punctuation, underscores, spaces and overlength symbols.

The direct endpoint requests did not persist candles. Adapter support is now covered by source-level regression tests; CI is the remaining automated verification for this change. The instruments remain included in the dynamic universe; no market-universe filter is added.


## Owner-side Unicode-symbol adapter verification and quality checks (2026-12-09)

After merging the Unicode-aware symbol-validation change into the canonical `feature/market-intelligence` checkout, the owner ran the actual `MarketIntelligenceModule.get_candles(..., persist=False)` path for all six previously rejected symbols. All six returned a 1h candle:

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


## Owner-side 1h source-gap and candle-boundary verification — Binance Spot (2026-12-10)

A read-only SQLite audit of the full 1h dataset found 5,695,486 candles across 1,390 instruments. Timestamp alignment, OHLC plausibility and non-negative volume checks passed; 1,388 series had no internal hourly gap. Two series contained 27 missing hourly intervals in total, and one stored 1h row had a 30-minute close duration.

The owner then queried Binance's public kline endpoint through `BinanceSpotAdapter.fetch_historical_candles(...)` for the exact affected windows at both 1h and 30m, without persisting the responses:

- **SNXXB/USDT:** Binance returned no 1h candles for the 14-hour interval between the stored 2026-12-07 23:00 UTC candle and the next 2026-12-08 14:00 UTC candle. The 30m response likewise contained no bars spanning the corresponding inactive interval; it resumed at 2026-12-08 14:30 UTC. The 1h candles surrounding the interval matched the locally stored rows.
- **SNDKB/USDT:** Binance's 1h response returned the 2026-11-20 00:00 UTC record with close time 00:29:59 UTC, a 30-minute duration. The same OHLCV observation was returned as the 00:00 UTC 30m candle. Binance returned no intervening hourly or half-hourly bars before the next activity shown in the queried window. The later 1h 14:00 candle's OHLCV also matched the 14:30 30m response, consistent with no trades represented in the first half-hour of that hourly interval.

These checks show that the two observed gaps are not explained by missing local page persistence: the current public kline endpoint also returns no bars for those intervals. They do **not** establish why the exchange has no bars there (for example, no trades, a trading interruption, market status or source-history behaviour); do not infer a cause without separate evidence. The shortened SNDKB candle is provider-returned and was preserved as returned. The local database was not modified.

**Data-handling decision:** do not fabricate zero-volume candles, stretch a partial candle to the full timeframe, or silently bridge these intervals. Preserve the original observations and flag the 27 missing hourly intervals plus the shortened SNDKB candle in data-quality metadata. Downstream rolling features, labels and evaluation windows must not cross unhandled gaps; any policy for shortened source candles must be explicit and tested. These two symbols account for the only internal hourly gap events found in this audit, not proof that all other data is complete or source-authoritative beyond the checks performed.


## Gap-aware feature calculation and partial-candle handling (2026-12-10)

Following the source comparison above, MARKET INTELLIGENCE now applies these explicit rules:

- `MarketDataQualityValidator` counts and reports candles whose open boundary or close time does not cover the full requested timeframe as `partial_candles` warnings. The raw provider observation remains unchanged.
- `HistoricalBackfillSeriesResult.is_usable` and `HistoricalCoverageReport.is_complete` both require zero partial candles, in addition to the existing zero-gap/quality conditions.
- `MarketFeatureEngine.calculate()` selects only the latest contiguous run of fully formed candles. It resets the feature warm-up after a missing interval or shortened/misaligned candle, so returns, moving averages, RSI, ATR, realised volatility and volume ratios do not silently cross the break.
- If no fully formed contiguous candle remains, feature calculation raises `InsufficientMarketDataError` rather than using a partial provider bar.
- Regression tests cover a missing interval, a shortened candle followed by later complete candles, a shortened trailing candle, and the rule that a partial series is not reported as usable or complete.

CI on the exact PR #7 head `6b60d32f2a0e0e729dc4d622fe7be7ab44606a92` passed on Python 3.11 and 3.12: **128 passed, 1 opt-in live integration test skipped**, Ruff passed, strict mypy passed with no issues in six source files, and total coverage was 91%. GitHub Actions push run [48529424238](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48529424238) and pull-request run [48529434712](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48529434712) both passed. These source and test changes do not alter the owner's existing SQLite rows.


**Additional combined gap/partial regression (2026-12-10):** final review found the case where the shortened provider candle is itself the first observation after a missing interval. Feature-window selection now gives the partial-candle exclusion precedence over the gap boundary, so that shortened row cannot be reintroduced into the trailing contiguous window. A regression test covers a trailing shortened candle immediately after a gap and confirms feature calculation fails closed when no complete contiguous candle remains. CI on exact code head `0314b1701c1e7b4c1dbe984b4aaa8cc99258d79f` passed on Python 3.11 and 3.12: **129 passed, 1 opt-in integration test skipped**, Ruff and strict mypy passed, 91% total coverage. Push run [48530106613](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48530106613) and PR run [48530119594](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48530119594) both passed.


## Owner-side 1m-to-1h candle reconciliation — Binance Spot (2026-12-10)

The owner ran a read-only audit of the local 1m pilot for ten instruments: ADA/USDT, BNB/USDT, BTC/USDT, DOGE/USDT, ETH/USDT, LINK/USDT, LTC/USDT, SOL/USDT, TRX/USDT and XRP/USDT. Each had 1,440 aligned, contiguous 1m rows covering 2026-12-08 07:40 UTC through 2026-12-09 07:39 UTC; the prior 1m quality audit found no partial candles, OHLC anomalies or negative volumes.

The owner independently aggregated the 1m rows into hourly OHLCV and trade-count observations, then compared them with the stored 1h candles:

- **230 complete hourly groups** were available and all 230 had a matching stored 1h candle.
- **Zero field mismatches** were found for open, high, low, close, base volume, quote volume, trade count and taker-buy base volume. Decimal volume/price fields were compared with a tight relative/absolute tolerance; integer trade counts matched exactly.
- **20 incomplete edge groups** were excluded: for each symbol, the first hour contained 20 minutes and the final hour contained 40 minutes, because the 1m collection began and ended part-way through an hour. These are expected boundary groups, not internal missing-minute gaps.
- No source rows were modified; both audits used the existing SQLite data read-only.

This is a successful cross-timeframe consistency check for the ten-symbol, one-day 1m pilot. It does not establish long-term 1m reliability, execution quality, liquidity suitability or readiness to expand 1m collection across the full 1,390-symbol universe.


## Owner-side 1m feature-engine runtime verification — Binance Spot (2026-12-10)

The owner loaded the existing 1,440-minute series for each of the same ten pilot instruments from SQLite using a read-only connection, reconstructed the domain Candle objects, and invoked the production `MarketFeatureEngine.calculate()` directly. **All 10 of 10 calculations succeeded** with no missing feature results or insufficient-data errors. All feature sets use the latest fully closed candle, timestamped 2026-12-09 07:39:59.999 UTC. The run produced the configured return (1/3), SMA (5/20), RSI (14), ATR (14), realised-volatility (20) and volume-ratio (20) values for each symbol. No ticker/order-book inputs or trading decisions were introduced, and no SQLite rows were modified.

This verifies that the feature engine can consume this one-day, ten-symbol 1m sample. It is a runtime/compatibility check only; the indicator values are not validated forecasts, trading signals, strategy results or evidence of profitability. The next validation layer is the full `MarketIntelligenceModule` analysis facade, including its data-quality report and market-context classification.
