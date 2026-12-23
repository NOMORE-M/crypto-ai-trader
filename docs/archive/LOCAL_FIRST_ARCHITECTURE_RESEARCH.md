# Local-first architecture research and integration plan

**Research date:** 11 December 2026  
**Repository reviewed:** main at 5c2aa99d8fe49ccb3e17eb14f5cd656a9d8118ba  
**Purpose:** define a connected, self-hosted design for the paper-trading system without paid data vendors, hosted databases, cloud model APIs or mandatory third-party AI services.

## 1. Executive decision

Build a local-first system in which the owner's machine performs storage, data validation, feature engineering, model training and inference, paper execution, model evaluation, monitoring and the dashboard.

The only unavoidable runtime network dependency for a market-following system is the exchange market feed. The current Binance public Spot adapter obtains public market data directly from Binance; it does not require a paid market-data intermediary or private account credentials. A later live execution gateway would necessarily communicate with the selected exchange, but it remains out of scope and locked.

Do not make a hosted AI API, hosted database, paid data vendor, cloud scheduler, remote dashboard, or LLM a required runtime dependency. Download software and model weights when installing/updating; once installed, local computation and persisted data should work without those services. Public exchange collection still requires internet access.

## 2. Current implementation audit

### Already local and connected

- Four separate SQLite databases persist market history, paper execution, application audit/state, and model registry data under the local git-ignored data directory.
- SQLite repositories are embedded in the process; no database server or DATABASE_URL service is required by the runtime.
- The Binance Spot adapter obtains exchange metadata, tickers and OHLCV directly from public REST endpoints, and supports public WebSocket ticker updates.
- Generic observations are stored with source, dataset, schema version, instrument scope, timestamp and JSON payload.
- MarketFeatureEngine combines built-in candle/ticker/order-book features with registered namespaced feature providers.
- The normal market-analysis path can load observations from the local repository. Scheduled training reads the same local observations and uses the same feature engine/context engine for historical feature construction. This is a good shared online/offline foundation.
- The paper execution engine stores simulated orders, fills, positions, protective plans and ledger entries locally. It has no live order adapter or private exchange order path.
- The dashboard binds to loopback and exposes read-only GET endpoints.

### Gaps that must be closed

1. **Default provider registration is empty.** LocalApplicationRuntime.from_env accepts feature_providers, but defaults to an empty sequence. There are no built-in extra feature providers registered by the default runtime. The extension interface exists, but it does not by itself add new features.
2. **Only one concrete market venue ships.** ExchangeAdapterRegistry supports additional adapters, but Binance Spot is the only built-in implementation. A wildcard setting cannot discover venues that have not been implemented and registered.
3. **Only one paper quote wallet exists.** Other quote markets can be collected and analysed, but the paper account and execution configuration use one quote asset. This is intentional isolation, not multi-currency paper accounting.
4. **Only one runtime timeframe is configured.** The sample runtime uses one selected timeframe. A proper multi-timeframe feature pipeline needs explicit candle coverage, alignment, freshness and as-of rules for each timeframe.
5. **Only the deterministic linear trainer is connected to scheduled training.** The model-family artifact adapter and registry interfaces are extension points, not completed trainers for tree, neural or sequence models.
6. **No external observation collectors are supplied.** There are no default on-chain, funding, open-interest, news or sentiment collectors. Generic observation persistence does not fetch or calculate those datasets.
7. **Historical observations need stronger lineage and freshness policy.** Each feature needs source/schema identity, observed time, availability time, staleness rules and missingness semantics so historical training cannot use information that was not available at the prediction timestamp.
8. **The generic database URL setting is not part of the local runtime.** Keep the application explicitly local; remove or deprecate unused remote-database configuration rather than implying a hosted database is supported or required.

## 3. Target deployment: one owner's machine

### Required local components

- Python application process and scheduler.
- Local SQLite databases for transactional/runtime records.
- Local filesystem for immutable model artifacts, snapshots, exports and optional Parquet archives.
- CPU inference and training as the guaranteed baseline.
- Optional locally installed GPU acceleration only when hardware supports it.
- Local loopback dashboard.
- Local backups to a separate disk or owner-controlled storage.

### Explicitly not required

- Cloud database or hosted data warehouse.
- Paid market-data vendor.
- Paid news, sentiment or on-chain API.
- OpenAI/Anthropic or another hosted model API.
- Hosted model registry or experiment tracker.
- Docker, Kubernetes or a remote server.
- Freqtrade/FreqUI.
- Cloud scheduler, queue or dashboard hosting.

The system may use open-source Python packages installed locally. Installing/updating packages and downloading optional model weights requires an internet connection, but runtime processing must not call a hosted AI or database service.

## 4. Data-source boundary: what can and cannot be local

### Exchange market data

Use the selected exchange's official public endpoints and public WebSocket streams directly. Binance documents unauthenticated market-data-only REST and WebSocket endpoints for public market data. This is direct exchange connectivity, not a paid data vendor. Persist every accepted record locally and continue safely when the exchange is unavailable.

Official reference: https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md

### Locally derived market intelligence

These datasets can be derived from candles, trades, ticker and order-book data collected directly from the exchange:

- Multi-window returns, volatility, trend, momentum and range.
- Volume and trade-activity features.
- Candle structure, gaps, breakouts and reversals.
- Spread, depth and order-book imbalance where source data is available.
- Cross-pair relative strength, market breadth and correlation.
- Multi-timeframe trend alignment.
- Liquidity, volatility and market-regime classifications.
- Strategy-specific features and rolling statistical baselines.

These should be the first feature expansion because they need no new data vendor.

### Data that requires an upstream source

- Funding rates, open interest, liquidations and futures basis require a derivatives venue's public data.
- On-chain transactions and network state require a node or an RPC source. A fully self-hosted chain node is possible but has substantial storage, bandwidth, synchronisation and maintenance costs.
- News and social sentiment require collecting public content from source websites/platforms or maintaining local archives. Public access can be rate-limited, incomplete or restricted by terms.
- Macro and economic data require public releases or local source files.

The design can avoid paid aggregators, but it cannot guarantee comprehensive on-chain/news/social data without either upstream public sources or self-hosted infrastructure. Each dataset must be optional, locally persisted and clearly marked by provenance and coverage. Never silently substitute a paid API.

## 5. Local storage strategy

### Keep SQLite for operational state

SQLite is a strong fit for this single-machine application: embedded, simple to back up, no separate server, and already integrated. The existing four-database separation should remain while paper trading is being validated:

| Store | Responsibility |
|---|---|
| market_data.sqlite3 | Instruments, tickers, candles and generic observations |
| paper_trading.sqlite3 | Paper account, orders, fills, positions, protective plans and ledger |
| application.sqlite3 | Scheduler cycles, decisions, issues, bootstrap and training status |
| model_registry.sqlite3 | Model metadata, versions, candidate/active status and promotion history |

Keep paper ledger writes isolated from ingestion and model-training writes. Add schema migrations, integrity checks, disk-space monitoring, backup/restore tests and documented retention before increasing data volume.

SQLite WAL allows readers and a writer to proceed concurrently, but it still permits only one writer at a time and its WAL mode is intended for processes on the same host, not a network filesystem. Keep the active databases on local disk, use short transactions, avoid long-lived readers, and checkpoint/backup deliberately.

Official reference: https://www.sqlite.org/wal.html

### Add analytical files only when justified

Do not migrate operational databases to a server. If candle/trade history grows beyond practical SQLite query and backup limits, add partitioned local Parquet archives and use embedded DuckDB for local analytical scans. DuckDB persists to a local file and can query Parquet directly. This should be an analytics/archive layer, not a second source of truth for paper orders.

References:
- https://duckdb.org/faq
- https://duckdb.org/docs/stable/data/parquet/overview

## 6. Local model strategy

### Keep deterministic baseline as the fallback

The current custom linear model is small, inspectable, CPU-only and serialised as validated JSON rather than Python pickle. Keep it as a baseline and fail-safe. A new model must not be promoted merely because it is more complex.

### Add local classical ML first

The next practical model families should be local CPU models that can be trained on tabular point-in-time features. Candidate families include regularised linear/logistic models, random forests and gradient-boosted trees. Compare them using identical chronological splits, costs, horizons and feature snapshots. Avoid adding every algorithm at once.

A local scikit-learn installation is a reasonable first optional ML dependency. Model persistence must record the training code/version, dependency versions, feature schema, training cutoff and immutable dataset identity. Do not load untrusted pickle/joblib artifacts: those formats can execute code. Prefer validated native JSON for simple custom models and a safer inspected format or ONNX for supported estimators.

References:
- https://scikit-learn.org/stable/model_persistence
- https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html

### Add neural models only after the local baseline is proven

PyTorch supports local CPU installation and optional GPU builds. It can be used without a cloud platform. A neural model should be introduced only after enough clean, diverse history exists and resource profiling on the owner's machine shows it is practical. It must compete against the same held-out baseline and remain optional.

Official reference: https://docs.pytorch.org/get-started/locally/

### Do not make an LLM the trading brain

An LLM is not required for numeric price prediction, risk approval or order generation. It adds resource use and does not replace calibrated forecasts or out-of-sample evaluation. If a local LLM is later useful for summarising locally archived news or explaining system diagnostics, run it through a local runtime such as llama.cpp/Ollama, bind it to localhost, and make it optional. The trading loop must work when it is stopped or not installed.

References:
- https://github.com/ggml-org/llama.cpp
- https://github.com/ollama/ollama

## 7. End-to-end data and model contract

Every dataset and feature should follow one auditable path:

1. **Collect:** direct public source or local calculation; record source, dataset, schema version, instrument, event/observation time and ingestion time.
2. **Validate:** validate types, ranges, duplicates, timestamp order, gaps, stale values and source health.
3. **Persist:** commit accepted raw/normalised data locally before downstream processing.
4. **Build features:** use the same deterministic feature-provider registry and code for live analysis and historical training.
5. **Snapshot:** record the exact feature names, schema version, as-of time, source observations and missingness used for every prediction.
6. **Train:** label only with future outcomes; split chronologically with horizon-aware embargo/purge; fit transforms only on training data.
7. **Evaluate:** report per-horizon, per-instrument and regime performance after fees, spread, slippage and realistic fill assumptions.
8. **Register:** save immutable artifact, schema, dataset lineage, code/dependency versions, calibration and evaluation metrics.
9. **Promote:** only after predeclared validation and untouched test gates; retain rollback to the previous version.
10. **Infer:** require exact feature schema, freshness and calibration compatibility; missing required inputs mean NO_TRADE, not zero-filled fabricated information.
11. **Paper execute:** pass the independent risk gate, apply quote-account and instrument constraints, then write to the local paper ledger.
12. **Monitor:** compare realised paper outcomes with forecasts, detect drift and data outages, and preserve all decisions and reasons.

The live and historical paths must be tested for feature parity. A feature calculated differently during backtest/training than in the live loop invalidates the evaluation.

## 8. Multi-pair and multi-quote design

Separate market coverage from portfolio accounting.

- Discovery may collect every supported active Spot pair and quote asset allowed by the exchange's current metadata.
- Every instrument retains exchange, market type, base asset, quote asset, precision, minimum quantity/notional and trading status.
- The initial paper wallet remains USDT until multi-currency accounting is implemented.
- Before allowing other quote assets to trade, create isolated quote-currency subaccounts or a properly valued multi-currency ledger. Never add USDC/BNB/etc. notionals directly to a USDT balance without conversion and explicit valuation.
- Portfolio risk must aggregate exposures in a declared reporting currency using timestamped conversion prices. Missing/stale conversion prices block new risk.
- Cross-exchange duplicate assets must not be treated as independent portfolio risk.

## 9. Reliability and offline behaviour

- If the exchange connection fails, stop creating new market-derived decisions; continue local reconciliation and safe position/ledger maintenance.
- A missing/stale required feature or an unverified data source must lead to NO_TRADE.
- Training should run in bounded background windows and must not starve the market collector or paper ledger.
- Bound per-cycle instrument count, request concurrency, observation reads, training examples, memory and disk growth.
- Resume historical backfills idempotently after restarts; record coverage gaps instead of claiming a bootstrap is complete when it is not.
- Keep database files on local storage, not a network share. Back up with SQLite-aware consistent snapshots and verify restoration.
- Dashboard remains loopback-only by default; no cloud tunnel or public bind.
- Maintain a clean shutdown path and startup integrity check for all four stores.

## 10. Delivery sequence

### Phase A — prove local-only baseline
- Remove or explicitly deprecate unused hosted-database settings.
- Add a startup local-dependency/network audit and clear health status.
- Verify all four database paths are local, distinct, writable and backed up.
- Test offline startup, offline dashboard, and graceful NO_TRADE when market data is unavailable.

### Phase B — complete the shared feature pipeline
- Register built-in local feature providers by default.
- Add multi-timeframe candles with point-in-time alignment and freshness checks.
- Add local trade/order-book-derived and cross-pair features where the exchange feed supports them.
- Persist feature snapshots and schema versions used for every training example and prediction.
- Add live-vs-historical feature parity tests.

### Phase C — complete portfolio coverage
- Keep collection broad but paper execution restricted to USDT initially.
- Add isolated paper subaccounts for additional quote assets, then aggregate portfolio risk with conversion prices.
- Test delistings, quote changes, precision changes and instrument metadata updates.

### Phase D — add local model families
- Implement local classical ML trainers and artifact adapters first.
- Add reproducible training manifests and safe artifact loading.
- Add optional PyTorch sequence models only after baseline comparisons and hardware profiling.
- Do not add local LLM inference to the trading decision path.

### Phase E — optional self-hosted datasets
- Add public derivatives feeds directly from venues where permitted.
- Add self-hosted chain nodes only if the owner accepts the storage and maintenance burden.
- Add locally archived news/sentiment ingestion only from sources whose access terms permit it.
- Keep every optional dataset independently switchable and non-blocking.

### Phase F — operator readiness
- Finish the dashboard data-coverage, feature freshness, training lineage, model comparison, portfolio and risk views.
- Run restart, network-outage, disk-full, database-integrity and backup-restore tests.
- Complete the full-universe bootstrap and a sustained paper soak before considering any later live-trading design.

## 11. Acceptance criteria

The local-first objective is met only when:

- A clean install runs the application and dashboard without any cloud database or paid provider credentials.
- Market collection uses only the configured exchange's official public feeds.
- Disconnecting the internet stops fresh collection but does not break local dashboard, database inspection, model registry, reconciliation or safe shutdown.
- The default runtime registers and uses its built-in local feature providers.
- Historical training and live inference produce the same feature vector for the same as-of input.
- Every prediction is traceable to exact data, feature schema and model version.
- Models train and infer on the owner's machine with CPU as the minimum supported compute.
- Multi-quote instruments cannot accidentally spend another quote asset's paper balance.
- The paper ledger reconciles after restart and after simulated faults.
- No live order path, cloud AI API or hosted database is introduced by these phases.

## Research references

- Binance public market-data-only REST/WebSocket endpoints: https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md
- SQLite WAL concurrency and same-host constraints: https://www.sqlite.org/wal.html
- DuckDB embedded storage and Parquet analytics: https://duckdb.org/faq and https://duckdb.org/docs/stable/data/parquet/overview
- scikit-learn model persistence security and reproducibility: https://scikit-learn.org/stable/model_persistence
- scikit-learn chronological time-series validation: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html
- PyTorch local CPU/GPU installation: https://docs.pytorch.org/get-started/locally/
- llama.cpp local CPU/GPU inference: https://github.com/ggml-org/llama.cpp
- Ollama local model runtime: https://github.com/ollama/ollama
