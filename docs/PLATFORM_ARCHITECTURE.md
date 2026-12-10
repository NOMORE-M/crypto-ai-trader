# Platform Architecture Research & Integration Design

**Document:** MAR-001-ARCH-020  
**Version:** 1.0  
**Research date:** 2026-12-10  
**Status:** Adopted direction; implementation proceeds incrementally  
**Primary code constraint:** exactly five production Python modules

## 1. Executive decision

Build a **local-first modular monolith with typed adapter/port boundaries and an append-only raw market-observation lane**. Keep the five existing primary scripts as the only production Python modules. Use asynchronous tasks and bounded in-process queues at first; do not introduce microservices, Kafka, Kubernetes, Redis, a remote feature store or a multi-node database until measured throughput, reliability or deployment requirements justify them.

This is deliberately not a “small forever” architecture. Stable contracts, source and instrument identity, explicit timestamp semantics, idempotent writes, replayable raw inputs, schema versions and replaceable repositories make later additions possible without forcing today's local app to depend on a distributed platform.

The current implementation baseline is Binance Spot public market data and local SQLite. It is **not** multi-exchange, multi-product or full-universe coverage. New adapters and data domains must be added behind the established ports and verified from the Australian runtime and under their own service terms.

## 2. Design goals and non-goals

### Goals

1. A single local application can run on the owner's Ubuntu/PC environment with a clear startup/shutdown lifecycle.
2. Ingestion, analysis, prediction, risk, execution, learning and presentation depend on contracts, not on each other's concrete exchange implementations.
3. A new provider or venue can be introduced without rewriting features, models, the paper engine or the UI.
4. Every captured observation can be traced to a source, venue, product, instrument, schema and adapter version.
5. Event time and application-availability time are separate, allowing historically correct replay and training.
6. Network retries/reconnects do not silently create duplicate history; gaps and unverified intervals remain visible.
7. Raw source observations survive changes to normalisers and features, subject to storage limits, provider terms and retention policy.
8. The model-training path can reproduce the exact data/features and model version available at a past decision time.
9. Live trading remains impossible in the first release and cannot be switched on by model output or ordinary configuration.
10. Each new infrastructure component earns its place through measured evidence.

### Non-goals for the first integrated release

- No distributed services or cross-host event bus.
- No guarantee of lossless full-depth capture until sequence-aware depth streams are specifically implemented and soak-tested.
- No claim that historical trade/order-book events can be reconstructed when collection started later.
- No all-asset historical backfill without a measured availability, quality, rate-limit and market-eligibility plan.
- No production model or profitable strategy implied by architecture completion.
- No live exchange order gateway.

## 3. System context and module wiring

```mermaid
flowchart TD
  CFG[FOUNDATION: settings, contracts, clock, logging]
  SRC[External data sources]
  ADP[MARKET INTELLIGENCE: provider adapters and instrument registry]
  RAW[(Append-only raw observations)]
  NORM[Normalisation and provenance]
  Q[Quality, freshness, gap and capability checks]
  HIST[(Historical market data)]
  FEAT[Baseline features and market context]
  AI[AI PREDICTION: forecasts and LONG / SHORT / NO TRADE]
  RISK[Independent fail-closed risk gate]
  PAPER[TRADING EXECUTION: paper orders, fills, positions and P&L]
  LEARN[LEARNING: outcomes, training, evaluation and model registry]
  APP[APPLICATION: orchestration, API, dashboard and monitoring]
  CFG --> ADP
  SRC --> ADP
  ADP --> RAW
  ADP --> NORM --> Q --> HIST
  Q --> FEAT --> AI --> RISK --> PAPER
  HIST --> LEARN
  PAPER --> LEARN
  LEARN --> AI
  CFG --> AI
  CFG --> RISK
  CFG --> PAPER
  CFG --> LEARN
  APP --> ADP
  APP --> AI
  APP --> PAPER
  APP --> LEARN
  APP --> CFG
```

The drawing expresses ownership and data flow, not one large synchronous call chain. The running app should coordinate modules through explicit service methods and typed ports. Keep the initial process boundary inside one Python application. If it later splits into processes, the same event/provenance contracts can cross an IPC or message-broker boundary.

### Module ownership

| Module | Owns | Must not own |
|---|---|---|
| FOUNDATION (01) | Settings, secrets, canonical domain values, shared ports, clocks, provenance and raw-event contracts | Exchange-specific endpoint logic, strategies, order lifecycle |
| MARKET INTELLIGENCE (02) | Public/private-independent data-source adapters, instrument discovery, collection, normalisation, quality, historical storage, features and context | Trade execution, model promotion, portfolio decisions |
| AI PREDICTION & DECISION (03) | Forecast interfaces, horizons, opportunity classification, cost-aware decisions and independent risk gate | Provider credentials, raw ingestion, placing orders, training/promotion |
| TRADING & EXECUTION (04) | Paper account, cash/positions, order/ fill lifecycle, fees/slippage, reconciliation and hard live lock | Market discovery, training, changing AI policy |
| LEARNING & APPLICATION (05) | Point-in-time dataset creation, labels, training/evaluation/calibration/registry, orchestration, API/UI, monitoring and recovery | Bypassing risk, submitting real orders, self-approving live mode |

Avoid circular imports. FOUNDATION is the shared bottom layer. MARKET INTELLIGENCE depends on FOUNDATION. AI depends on FOUNDATION and MARKET INTELLIGENCE's stable analysis contracts. TRADING depends on FOUNDATION and consumes proposals/risk decisions from AI. LEARNING & APPLICATION integrates the services but should not be imported by lower layers.

## 4. Provider and venue integration

### Two independent adapter families

**Market-data adapters** are read-only data connectors. They expose supported capabilities per venue and product: instrument catalog, ticker, public trades, order-book snapshot/deltas, OHLCV, funding/open interest/liquidations/options where applicable, and historical endpoints.

**Account/execution adapters** are a separate future family. They expose account balances, orders, fills, positions, product-specific rules and execution status. A data connection does not imply that the same provider/account can execute trades. API credentials, hostnames, permissions, regional eligibility and account products must be checked independently.

This separation matches the common exchange API split between public market data and private account/trading operations described by CCXT. CCXT can be evaluated as a future adapter implementation aid, not adopted as the architecture itself; native adapters may still be needed for exchange-specific streaming, sequences or features. See [CCXT manual — public/private API and unified markets](https://docs.ccxt.com/docs/manual).

### Adapter contract requirements

Every adapter must:

- Have a stable lower-case `source_id` and `exchange_id`; these are not interchangeable. For example, `binance.spot.rest` and `binance.spot.websocket` are separate feeds on the same venue.
- Declare market/product coverage and capabilities rather than claiming a universal API.
- Translate provider formats to canonical typed domain objects without losing native symbol, sequence, trade ID or product identifiers.
- Preserve raw payload bytes before normalisation where capture is enabled.
- Record provider event time when supplied and application receive time independently.
- Enforce per-venue request weights, pacing, bounded concurrency, retries, backoff, reconnect and cancellation.
- Surface unsupported endpoints/products, stale feeds, gaps, rate limits and partial payloads distinctly; never fabricate missing prices/bars.
- Support deterministic adapter contract tests with captured fixtures and simulated HTTP/WebSocket transports.
- Be independently selectable for data and for execution.

The registry must discover available instruments dynamically and expose the full identity key. Do not key only on `BTC/USDT`: the same display symbol can exist on multiple venues, market types, product types or contract definitions. The current FOUNDATION identity is `exchange_id + market_type + product_type + symbol`; future derivatives/options adapters should add native market ID, settlement asset, contract multiplier/type, expiry, strike, option right and underlying as structured attributes before those products are enabled.

USDT is the default quote preference, not a global filter. Keep other quote assets available in the inventory and make collection/analysis eligibility a separately reason-coded, revisitable decision.

## 5. Canonical data envelope and time semantics

The initial implementation adds `MarketDataProvenance`, `RawMarketDataEvent` and `RawMarketDataRepository` to FOUNDATION. The raw envelope records:

- source/feed ID, venue, native instrument ID and adapter version;
- event type and schema version;
- provider event time (when supplied), application receive time and optional provider event ID/sequence;
- canonical instrument identity where known;
- original payload bytes, content type and SHA-256 digest.

The conceptual mapping is close to the vendor-neutral [CloudEvents 1.0 event envelope](https://github.com/cloudevents/spec/blob/ce%40stable/cloudevents/spec.md): event identity, source, type, time and payload are explicit. This project adds exchange/instrument/provenance fields needed for market-data replay.

### Distinguish these clocks

| Timestamp | Meaning | Used for |
|---|---|---|
| `event_time` | Provider's time for the underlying trade/update/candle | Exchange chronology, sequence analysis |
| `received_at` | Time the local process received the message | What the collector could observe; lag calculation |
| `persisted_at` | Time the local store committed the raw event | Storage/recovery diagnostics |
| `available_at` | Earliest time a normalised record/feature was actually usable by the application | Point-in-time training and replay |
| `decision_at` | Time forecast/decision logic evaluated its inputs | Prediction audit and outcome anchoring |
| `outcome_end_time` | End of forward-only label horizon | Purging and leakage-safe validation |

Do not treat these values as synonyms. The raw-event store currently carries event and receive time; database commit time is separately recorded. The learning implementation must add/retain `available_at` for each derived feature or snapshot. If a value is corrected or backfilled after an old decision, it must not appear in that decision's historical feature set.

Feast's point-in-time retrieval documentation distinguishes feature event timestamps and created/availability timestamps; filtering availability time is necessary to prevent future backfills/corrections leaking into historical rows. Apply the same principle even if no feature-store product is used: [Feast point-in-time joins](https://github.com/feast-dev/feast/blob/master/docs/getting-started/concepts/point-in-time-joins.md).

### Event identity and duplicate handling

- Preserve a provider-native ID or sequence when present.
- Otherwise derive a deterministic ID from source, event type, full instrument identity, event time and payload digest; a request-level capture may use a stable request ID.
- Use a database uniqueness constraint and idempotent insert. A repeated delivery is an expected operational condition, not an exceptional state.
- Preserve a corrected payload with a different digest as another raw fact; do not silently overwrite the earlier bytes.
- Keep original sequence values so gaps/reordering can be detected later.
- Expose replay/query by source, event type, instrument and receive-time range.

CloudEvents specifies source-scoped event IDs and permits the same ID when a duplicate is redelivered. This project uses that as a design guide, while provider IDs and data-specific keys remain authoritative where available: [CloudEvents core attributes](https://github.com/cloudevents/spec/blob/ce%40stable/cloudevents/spec.md).

Do not implement event sourcing for every part of the application. Raw market observations are append-only because they are external evidence. For orders, fills, position changes, risk decisions and model promotions, keep an auditable lifecycle/history appropriate to the trading domain, but ordinary current-state tables/projections are fine. Full event sourcing adds complexity and should be chosen only if audit/replay requirements justify it.

## 6. Collection and recovery model

### Initial local pipeline

Use a small number of asynchronous collection tasks and bounded queues. Give each source a configurable subscription set and collection profile. Do not open a WebSocket for every discovered instrument by default; select markets via explicit resource and eligibility policy.

For each series maintain a checkpoint containing source, venue, market/product, instrument, data type, timeframe/sequence, last successfully persisted boundary, last success time, and known gaps. The checkpoint advances only after the corresponding data page/event is durably written. Historical sync is paged, bounded, restartable and idempotent.

A REST backfill and a live stream must reconcile through the same canonical identity and quality checks. Do not assume one can repair the other for all event types: trades and order-book updates are often not reconstructible from later OHLCV.

### Order-book handling is special

A snapshot plus deltas is a stateful sequence, not a set of independent snapshots. For Binance Spot, the official procedure is to start buffering diff-depth events, fetch a REST snapshot, align the first buffered update with the snapshot update ID, apply deltas in order, and rebuild if the update sequence has a gap. Store the original deltas and sequence fields if later order-flow features or forensic replay are required: [Binance WebSocket streams — local order book procedure](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md).

**Current implementation limitation:** the first capture slice records the currently implemented successful REST JSON response types (instrument catalog, ticker, order-book snapshot, historical candle page) and per-symbol ticker WebSocket events. It does not yet collect public trade streams or incremental diff-depth streams, nor does it build a sequence-reconciled local order book. Those are explicit future MARKET INTELLIGENCE tasks, not features to assume are already running.

### Failure policy

- A raw event write failure must fail the corresponding captured data operation when capture is enabled; do not proceed while claiming archival capture succeeded.
- On rate limit, follow provider retry hints and reduce pressure; never loop aggressively.
- On reconnect, tolerate duplicate deliveries through event IDs and preserve reordering evidence.
- On sequence gap, mark the affected stream/book invalid and rebuild from a fresh snapshot; never use a stale reconstructed book as current.
- On storage exhaustion, disk errors or checkpoint corruption, pause affected collection and surface unhealthy status.
- Use cancellation-safe graceful shutdown: stop new subscriptions, drain bounded queues within a limit, persist checkpoints, close connections and stores.
- Never interpolate, forward-fill or invent missing source candles unless a specific downstream transformation is explicitly labelled and the original gap remains visible.

Google Dataflow's delivery-semantics documentation is a useful warning: at-least-once input can duplicate records, and exactly-once processing does not imply every external side effect is magically deduplicated. Treat idempotency at the store/consumer boundary as a core requirement: [Dataflow exactly-once processing](https://cloud.google.com/dataflow/docs/concepts/exactly-once).

## 7. Storage architecture and upgrade path

### Stage 1 — local operational store (now)

Keep the existing SQLite database and repository API. The new raw-event table is additive and independent of the current candle/ticker tables. Do not drop, rebuild, rewrite or automatically migrate the existing market history as part of this change.

SQLite WAL is reasonable for a same-host local app: readers and a writer can proceed concurrently in common cases. Its WAL index uses shared memory and WAL does not work across hosts on a network filesystem. Therefore keep the active SQLite file on local disk, not an SMB/NFS/network-mounted path: [SQLite WAL](https://www.sqlite.org/wal.html).

Operational guidance:
- one application-owned write path, short transactions and indexed time-range reads;
- bounded replay queries with explicit time/series predicates;
- periodic backup and integrity/quick checks with a documented restore test;
- monitor database size, WAL size, disk free space, write latency, lock waits and query latency;
- do not run destructive schema changes automatically at startup;
- version future schema migrations and back up before migration.

### Stage 2 — local analytical sidecar (only when measurements justify it)

For larger research/training scans, export immutable raw partitions and/or canonical bars to Parquet. Query them locally with DuckDB for broad analytical scans while SQLite remains the live operational source of truth. Partition by a coarse date/source/product dimension first; avoid creating a tiny file per symbol or over-partitioning. Preserve UTC, instrument identity, schema version and source lineage in every file/manifest.

Parquet is a columnar storage format designed for efficient analytical access. DuckDB can query Parquet directly, making it a practical local PC path before adding a database server. Adopt this only after measurements show SQLite analytical scans are limiting training or feature jobs.

### Stage 3 — multi-process / larger historical platform (later)

When measured limits require it, evaluate:
- PostgreSQL (or PostgreSQL with a time-series extension) for concurrent operational/application transactions and remote clients;
- object storage plus Apache Iceberg (or another governed table format) for large historical raw/normalised datasets, schema evolution, partition evolution and reproducible snapshots;
- a real message broker only when independent processes, multiple machines, replay consumers or sustained stream throughput demand it.

Apache Iceberg is explicitly designed for large analytical tables and supports schema/partition evolution and snapshot/time-travel capabilities. It is a future lakehouse option, not a requirement for this local first release: [Apache Iceberg documentation](https://iceberg.apache.org/docs/latest/).

Do not make an automatic “SQLite to PostgreSQL” switch based only on row count. Benchmark read/write workload, concurrency, retention, backup/recovery and deployment requirements first. Keep the repository protocol as the seam.

## 8. Feature, prediction and learning data lineage

All derived records should identify:
- canonical instrument and product identity;
- source event IDs or exact input candle range;
- event-time cutoff and actual available-at cutoff;
- quality/freshness/gap status;
- feature schema/version and calculation implementation version;
- timeframe, lookback and horizon;
- model artifact/version and training-data cutoff;
- calibration version, decision-policy version and supplied cost assumptions.

A prediction audit record should be sufficient to reconstruct: input event range → normalised observations → feature snapshot → forecast distribution/probabilities → decision (LONG/SHORT/NO TRADE) → risk decision → paper order/fill → position/P&L → eventual forward outcome.

Learning rules:
1. No future data in input snapshots. Enforce `available_at <= decision_at`, not only `event_time <= decision_at`.
2. Keep feature creation time and backfill/correction time.
3. Split by time, keep correlated instruments at one timestamp in one partition, purge overlapping outcome windows and retain a genuinely untouched test interval.
4. Do not tune thresholds on the test partition.
5. Store model, features, training cut-off, metrics, calibration and promotion decisions as immutable versioned artifacts/records.
6. A new data provider or feature family must undergo quality, availability-lag, missingness and out-of-sample incremental-value tests before it affects decisions.
7. A model not calibrated/validated for an instrument/product/horizon must abstain rather than borrow an unsupported confidence estimate.

A feature-store framework such as Feast may be evaluated when multiple model-serving processes need shared offline/online feature retrieval; the current application can implement the required point-in-time repository semantics without operating another service.

## 9. Operational application, tracing and resource control

The local application owns one supervisor/orchestrator and clean lifecycle. Start in dependency order (settings/health → repositories → adapters → collectors → feature/inference services → paper executor → learning scheduler → API/UI); stop in reverse order. Each subsystem reports a structured health state.

At minimum monitor:
- adapter connectivity, last success, request latency, rate-limit count, reconnect count and stream lag;
- instrument count and registry changes;
- per-series latest event/receive/available times, gaps, duplicates, quality and failure reason;
- raw-event write count/bytes, rejected/duplicate count and queue depth;
- feature computation latency and stale-input abstentions;
- forecast/decision counts, NO TRADE reasons, model version and calibration freshness;
- risk rejections, paper order/fill/position reconciliation, cash and P&L;
- learning-job status, data cutoffs, model artifact status, disk/memory/CPU use and database health.

Carry a correlation/run ID from a collector batch through features, prediction, decision, risk, simulated order, outcome and UI. OpenTelemetry context propagation is a useful later standard for correlating traces, metrics and logs if the app becomes multi-process; do not require it before basic structured logging/metrics exist: [OpenTelemetry context propagation](https://opentelemetry.io/docs/concepts/context-propagation/).

Use bounded queues and explicit backpressure. Limit the number of concurrent WebSockets, historical requests, symbols under active analysis, concurrent model jobs and training windows based on local RAM/CPU/network measurements. Prioritise the data required by active paper positions and candidate signals; keep broad historical backfills lower priority and resumable.

## 10. Security and trading separation

- Public data collection uses no trading credentials.
- Public-data credentials, if later needed for higher rate limits, must be read-only and separate from trading credentials.
- Account/execution keys must be isolated from market-data adapters, redacted in logs/repr/UI, permission-minimised, and never granted withdrawal permissions.
- No secrets in repository, raw data, traces or event payloads.
- Live gateway remains unimplemented/locked; paper executor must be a separate implementation of the shared executor port.
- Risk approval is independent from prediction; execution must require the current approved risk decision and enforce the same instrument capabilities.
- Model promotion cannot edit risk limits or unlock live mode.
- Venue/product/geography/account availability is an external constraint that must be verified for the actual Australian runtime and account before future execution integration.

## 11. Delivery plan and build order

### Pass A — finish the complete paper platform

1. **FOUNDATION:** complete provenance/raw-event contracts and integration tests; keep shared contracts stable.
2. **MARKET INTELLIGENCE:** raw persistence and current-feed capture are the first slice. Preserve PR #7 historical sync/gap-handling work. Then add proper trade-event and diff-depth collection, sequence reconciliation, collection checkpoints, health metrics and broader source adapter contract tests as integrated workflow needs them.
3. **AI PREDICTION:** complete baseline inference/abstention and audit records; no advanced feature detour.
4. **TRADING & EXECUTION:** implement a genuine paper order/position/fill lifecycle, cost accounting, idempotency, reconciliation and safe shutdown. No real order API.
5. **LEARNING & APPLICATION:** complete training/evaluation/calibration/registry, orchestration, API/dashboard and health/monitoring.
6. **Integration:** run continuously on the local PC; inject outages, duplicate/reordered data, stale feeds, disk errors, partial fills, restarts and model-not-ready conditions. Verify paper-state reconciliation.

### Pass B — expand data and intelligence

After Pass A works, add data sources based on demonstrated signal value and achievable terms/access: public trades, sequence-safe order-book updates, derivatives funding/open interest/liquidations, cross-venue prices/volume, options, on-chain/tokenomics/news only when reliable timestamps and point-in-time historical coverage are available.

For each expansion, record source rights/retention limits, data schema, clock/latency quality, coverage, rate limit, storage cost, missingness, mapping to existing contracts, incremental model value and impact on local resources. Do not treat every available API field as useful intelligence.

### Acceptance gates for architecture expansion

A new source/provider/product is not “integrated” until it has:
- a capability descriptor and stable source ID;
- a canonical identity mapping and raw/normalised fixture tests;
- explicit event/receive/availability time handling;
- idempotent persistence/replay and gap/reconnect tests;
- rate-limit/backoff and safe shutdown behaviour;
- quality/health indicators and source-specific coverage reports;
- no coupling to execution or model-specific feature names;
- README/file-map/contract/handover updates;
- clean unit/CI tests and owner-side connectivity evidence where required.

## 12. Research references

All references accessed 2026-12-10. These inform the architecture; they do not imply the referenced products must be deployed.

1. [CloudEvents 1.0 core specification](https://github.com/cloudevents/spec/blob/ce%40stable/cloudevents/spec.md) — vendor-neutral event identity, source, type, time and payload envelope.
2. [Binance Spot WebSocket streams](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md) — event-time, update-ID and correct snapshot/diff-depth reconciliation procedure.
3. [CCXT manual](https://docs.ccxt.com/docs/manual) — unified markets/data APIs and clear public-versus-private API split.
4. [Feast point-in-time joins](https://github.com/feast-dev/feast/blob/master/docs/getting-started/concepts/point-in-time-joins.md) — event time versus created/available time and leakage control.
5. [Google Cloud Dataflow exactly-once concepts](https://cloud.google.com/dataflow/docs/concepts/exactly-once) — delivery duplication and why idempotency/side-effect handling still matter.
6. [SQLite WAL](https://www.sqlite.org/wal.html) — local concurrency benefits and same-host/network-filesystem limitation.
7. [Apache Parquet](https://parquet.apache.org/docs/) and [DuckDB Parquet support](https://duckdb.org/docs/stable/data/parquet/overview) — future local analytical sidecar.
8. [Apache Iceberg documentation](https://iceberg.apache.org/docs/latest/) — future schema/partition evolution and time-travel for larger analytical datasets.
9. [OpenTelemetry context propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — correlating operational signals across future process boundaries.

## 13. Implementation status

- **Implemented in this architecture slice:** shared market-data provenance/raw-event contracts; an additive SQLite append-only raw event table with idempotent append and bounded time/source/instrument replay; capture hooks for current Binance Spot REST catalogue/ticker/order-book/klines responses and per-instrument ticker WebSocket events; tests for raw storage, replay, duplicate handling and REST capture.
- **Not implemented:** public trade streams, diff-depth sequence reconstruction, feature `available_at` lineage, durable collector checkpoints/supervisor, richer metrics/dashboard, Parquet/DuckDB export, alternate providers, account/execution adapters.
- **Verification:** GitHub Actions run [48542914991](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/48542914991) passed on Python 3.11 and 3.12: 139 passed and 1 opt-in live Binance public integration test skipped on each version; Ruff clean and strict mypy clean.
- **Safety:** raw capture only receives successful public market-data payloads. It never uses account credentials or places orders. Live trading remains locked.
