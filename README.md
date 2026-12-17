# Crypto AI Trader

**Current project snapshot: 17 December 2026 (UTC).** This README describes the current implementation and the latest confirmed owner-PC state. The dated record of merged work is maintained separately in [docs/CHANGE_HISTORY.md](docs/CHANGE_HISTORY.md).

## Purpose

A local-first cryptocurrency market-intelligence, upward-surge forecasting and paper-trading platform. It collects public market data, stores it locally, evaluates forecasts and manages a simulated portfolio.

**Operating boundary:** paper trading only. Live order execution is not implemented. Keep live trading disabled; no prediction or model-training result can change that boundary.

## Current status

| Area | Current state |
|---|---|
| Application | Five primary production modules integrated on **main** |
| Market data | Binance Spot public REST/WebSocket adapter; dynamic discovery; optional ten-symbol aggTrade/depth watchlist and broad opt-in all-symbol bookTicker snapshots |
| Market coverage | Configurable quote-asset universe; Binance Spot is the only shipped exchange adapter |
| Historical data | Resumable 60,000-closed-5m-candle bootstrap target; UTC cadence and gap validation |
| Gap handling | Exchange-verified no-trade intervals stored separately; no synthetic candles |
| Forecasting | Eight independently evaluated upward-surge horizons |
| Decisions | LONG-only paper entries; otherwise NO_TRADE |
| Risk and execution | Independent risk gate, persistent paper ledger, 0.1% fee per executed fill, separate slippage, protective exits and reconciliation |
| Learning | Future-only labels, purged chronological evaluation, calibration, strict held-out promotion gates and opt-in research; paper-only candidate fallback is available without changing production promotion gates |
| Dashboard | Local, read-only, loopback-only HTTP dashboard with quote-capture freshness, latest-batch coverage and SQLite/filesystem storage visibility |
| Live trading | Not implemented; remains locked |

### Latest owner-PC and merged-code checkpoint — 17 December 2026

- **GitHub main / latest code-bearing merge:** PR #114 was squash-merged at `4d06a3e694e42f1a47984cb8449e3aae81a8573f` on 17 December 2026 at 01:21:33 UTC. It adds read-only SQLite query-plan diagnostics for the current latest-ticker and bounded candle-range SELECTs, including table primary-key layout. PR #112 previously added the four-store schema/index auditor; PR #113 fixed its Ruff import-order finding. These tools are report-only and do not modify the four stores.
- **Merged quote validation fix:** PR #111 now requires `best_bid < best_ask` for stored broad snapshots and point-in-time spread features. Locked and crossed observations are unavailable rather than counted as zero-spread evidence. Market-feature definition v9 makes v1–v8 artifacts audit-only and unavailable for routing until retrained.
- **Latest merged runtime/dashboard work:** PR #105 (`901a5b275f7720899005270a6c94adde9a503d1a`) turns insufficient completed-candle history into a normal per-horizon `NO_TRADE` eligibility outcome and avoids a ticker request for that market. PR #106 (`fe99cbbcd55d30537f7fa342bf8051622b0e7f82`) adds read-only quote-capture, SQLite/WAL/SHM size and filesystem-free-space diagnostics. PR #107 (`96bcd7d408398884e09201ef7e8fb7e09b79c77d`) exposes per-horizon model availability and `NO_TRADE` reasons, and adds bounded pagination for complete closed-position history.
- **Hosted test status:** the latest main quality run (#49816853274) and PR #107 quality run (#49816686635) completed with `runner_id=0` and empty job step lists. These are runner-provisioning failures; no Ruff, mypy or pytest steps ran. Do not describe them as Python test failures or passes. Local VMware validation is the project acceptance path; commands are documented under Quality checks below.
- **First owner VMware validation — base commit `356b058`, 17 December:** Python 3.12.3 and editable installation succeeded. The initial `ruff check .` reported four findings in the owner's untracked `resume-jun2026-nov2026.py` plus two tracked line-length findings in `sqlite_maintenance.py`; the personal helper is preserved and repository Ruff scope was narrowed to `src tests`. Initial mypy reported five errors across `market_intelligence.py`, `learning_application.py` and `sqlite_maintenance.py`. Pytest reported 492 passed, one optional Binance integration test skipped and one failed quote-capture timestamp assertion; the test also exposed an un-awaited asynchronous store-close warning.
- **Post-fix owner VMware validation — PR #109 head `adad53aa7938006cdaccc202f73866b0c7e5c4a2`, 17 December:** Python 3.12.3; `ruff check src tests` reported **All checks passed**; mypy reported **Success: no issues found in 12 source files**; pytest reported **493 passed, 1 skipped** in 29.42 seconds with **82% total coverage**. The sole skip was the optional read-only Binance public integration test (`BINANCE_PUBLIC_INTEGRATION=1`); no un-awaited-coroutine warning appeared. These local results were recorded on PR #109 before its merge. They validate repository code quality and tests, not model accuracy, historical quote coverage or trading profitability.
- **Post-PR #114 VMware verification (17 December):** on Python 3.12.3 the owner fast-forwarded local `main` to `5afad93`, with Ruff clean, mypy clean across 12 source files, pytest **503 passed / 1 optional integration skip**, and **83% total coverage**. The read-only query-plan report shows the candle-range query using `idx_candles_range` across its full market/product/symbol/timeframe/range predicates. The latest-ticker query only uses `exchange_id` from `idx_tickers_latest` and needs a temporary sort; the table primary key also includes `market_type` and `product_type`, which the application lookup omits. The earlier index-audit mismatches are stale source DDL expectations: the local indexes contain those market/product scope keys. Follow-up PR #115 scopes ticker reads to the requested instrument and aligns the DDL/audit expectations. All reports were read-only; no database/index changes or backups were performed.
- **Post-PR #115 VMware verification (17 December 2026):** after fast-forwarding `main` to `ba45597`, Ruff passed and mypy passed across 12 source files. Pytest reported **502 passed, 2 failed, 1 optional Binance integration skip**, with **83% coverage**. The two failures exposed: (1) the scope-aware candle index was created before legacy `market_candles` tables received their additive `market_type` and `product_type` columns; (2) the synthetic query-plan test required SQLite to choose the named secondary index even though an equivalent primary-key index can satisfy the same lookup without a temporary sort. The read-only schema audit passed with **14/14 indexes matching**. The real ticker plan now uses all four equality predicates and no temporary B-tree; the candle-range plan remains aligned and indexed. PR #116 moves candle-index creation after the additive column migration and makes the planner test assert query semantics rather than one physical index choice. No live database contents were changed. PR #116 was merged on 17 December 2026 at 05:28 UTC as `fd103647f4f66fd55fdc7679d9b2ddf1d53a8001`. The owner must rerun the full suite on the merged commit; the previous 502-pass/two-fail result predates this correction. No live database contents, indexes, WAL/SHM files or settings were changed by the code review.
- **Owner checkout and preserved files:** on 17 December the owner fast-forwarded from `0507163` to `d32b71b` and completed the PR #111 validation. `git status --short` before and after the pull showed only the same four untracked files: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`. All remained untouched. Keep the checkout on `main`; never check out a remote task branch or edit tracked files locally. Broad quote capture is enabled in the owner's local configuration and was reported running before the PR #118 process restart was confirmed. The owner has supplied a 17 December continuity report, but selected-signal feature-cutoff spread coverage and after-cost expectancy remain unproven.
- **Historical market data:** the owner reports that the two-year 5-minute import completed for **540 USDT instruments**, with a read-only inventory exceeding **82 million candle rows**. These are owner-reported HDD/database results, not independently verified in GitHub. Do not reimport, rebuild, move, delete or substitute the existing four SQLite stores during a routine code update.
- **Latest documented model evidence:** the 15 December run remains the latest owner-supplied training report: eight horizon candidates were registered and none promoted. Calibration passed for 30m, 4h, 8h, 12h and 24h; 15m lacked fit positive support, 1h failed its direction ECE gate, and 18h failed surge and direction calibration. Selected held-out signals had no point-in-time spread coverage, so after-cost expectancy remained unavailable. No post-PR #105–#107 owner-data training report has been supplied.
- **Long-surge objective:** the production surge head still predicts the general +5%-before-initial-stop event over each configured horizon. The first-third-of-horizon early-surge classifier exists only in the opt-in research/ablation path; it is not registered, routed or used for production entries. This is a material distinction: a forecast can correctly predict a later surge while still entering too late. Preserve the linear model as benchmark, evaluate early-entry quality on owner data and untouched time/unseen-instrument splits, and do not change production routing from research metrics alone.
- **Quote evidence:** broad all-symbol Binance Spot `bookTicker` snapshots are implemented (PR #97) but remain opt-in and forward-only. PRs #98–#103 provide observation indexes and read-only coverage diagnostics. PR #103's universe comparison is only an inventory/coverage proxy; it does not prove fresh bid/ask values at every feature cutoff or selected-signal spread coverage. Issue #94 is therefore an operator-evidence task, not a missing collector implementation. PR #106 adds process-local capture and storage health visibility; its capture counters reset on restart.
- **Paper safety:** keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false` and `APP_DASHBOARD_HOST=127.0.0.1`. Keep the 0.1% per-fill paper fee assumption (`PAPER_TRADING_FEE_RATE=0.001`) unless the owner deliberately reviews and versions a different assumption. Candidate fallback remains experimental paper inference, never production promotion.
- A formal 72-hour soak is optional release/stability evidence, not a prerequisite for engineering or incremental paper validation.


- **Latest code-bearing quote-capture merge:** PR #118 was squash-merged on 17 December 2026 at 11:25:09 UTC as `a3adf1c1b4f79ac0aa668d6ca7effc6de7124572`. It makes repeated broad Spot snapshots idempotent within an instrument/timeframe/bucket and calculates quote/ticker age from report completion. PR #119 recorded the merge metadata and owner validation; its documentation merge advanced `main` to `4eb727ef805b24d476f07c7ccd27cb061cf45eed`.
- **Latest owner VMware validation:** on Python 3.12.3, after pulling PR #118, the owner reports `ruff check src tests` clean, mypy clean across 12 source files, and pytest **504 passed / 1 optional Binance public integration test skipped**, with **83% total coverage** in 35.97 seconds. The optional test requires `BINANCE_PUBLIC_INTEGRATION=1`. GitHub Actions jobs had runner-provisioning failures with empty step lists; they ran no test steps and are not used as acceptance evidence.
- **Owner quote-capture evidence:** the owner reported the local capture setting enabled and the collector task running, with a 542/542 instrument batch and zero missing/invalid/duplicate symbols. The read-only 5m report recorded 82,593,589 candles, 193,028 market observations and 543 quote series; the stale local inventory proxy showed 540/540 instruments with at least one aligned bucket. A representative series had 296/360 distinct buckets (82.22%), 60 historical duplicate rows and 64 missing buckets; its latest quote was about 29.5 seconds old at report completion. This is continuity evidence, not selected-signal spread coverage. The owner has not explicitly confirmed a restart of the long-running process onto PR #118, so do not claim the new idempotent write path has yet been verified in subsequent live buckets.
- **Current model evidence remains unchanged:** the latest owner-data training payload is still from 15 December: eight horizon candidates and zero promotions. Selected held-out signals had no point-in-time spread coverage, so net after-cost expectancy remained unavailable. No post-PR #118 owner-data training payload has been supplied.
- **Immediate continuation:** confirm a normal restart onto merged `main`, then compare read-only quote-continuity reports after new 5-minute buckets. Inspect actual selected-signal spread coverage in `/api/training` and `/api/models`. Only after representative feature-cutoff coverage is present should a fresh training run test `APP_MODEL_TRAINING_SNAPSHOT_MULTIPLIER=2` (default 1; bounded 1–4), preserving natural prevalence, chronological purging, the 30,000-row per-horizon fit cap and every existing calibration/economic gate. This is an experiment, not a promised accuracy gain.

The active local data path remains owner-configured (previously reported as `/mnt/archive/crypto-ai-trader/data`). Do not move, delete, rebuild, reimport or substitute the four SQLite stores during a routine code update. Keep the existing untracked backups and helper files.

## Architecture

The five primary production modules are:

| Module | File | Responsibility |
|---|---|---|
| 01 Foundation | src/crypto_trader/foundation.py | Settings, shared models/contracts, clocks, logging and validation |
| 02 Market intelligence | src/crypto_trader/market_intelligence.py | Exchange adapters, discovery, market storage, candle quality, features and context |
| 03 AI prediction and decision | src/crypto_trader/ai_prediction_decision.py | Forecast contracts, horizon policies, opportunity assessment and independent risk gate |
| 04 Trading and execution | src/crypto_trader/trading_execution.py | Paper orders, fills, portfolio, protective exits, halt and reconciliation |
| 05 Learning and application | src/crypto_trader/learning_application.py | Labels, training, evaluation, model registry, scheduler, runtime and dashboard |

Supporting SQLite integrity/backup maintenance is in src/crypto_trader/sqlite_maintenance.py. Tests, documentation and workflows do not add production trading modules.

## Data integrity and model compatibility

The current example uses **5-minute candles**. The 60,000-closed-candle bootstrap target therefore represents about **208.3 days** per instrument; the 1,000-candle live window represents about 3.47 days. At the full 540-instrument target this is up to 32.4 million stored candles, so check local disk capacity and verified backups before starting. The earlier owner checkpoint is a 1-minute series and does not count toward the 5-minute target. Candle rows and bootstrap completion markers are timeframe-scoped: switching to 5m creates a separate series and does not delete, convert or overwrite the existing 1m data. Check free disk space and back up before allowing the new series to accumulate. It distinguishes:

- **Target met:** the requested count of completed real candles is present and valid.
- **Available history exhausted:** the exchange has no more history in the requested window, but the target count was not reached.
- **Pending:** unresolved gaps, request failures or incomplete retrieval still require retry.

An empty Binance kline response alone does not prove market inactivity. The application checks Binance aggregate trades for an aligned missing interval. Only a successful zero-trade verification is stored in market_inactive_intervals, separate from OHLCV candles in market_candles. No synthetic candle is created. A positive trade result or verification error leaves the interval unresolved. Feature lookbacks use contiguous real-candle windows, and outcome windows crossing unresolved candle gaps are excluded.

Current compatibility versions:

| Contract | Current version |
|---|---:|
| Surge label | 4 |
| Feature schema | 3 |
| Market feature definition | 9 |
| Calibration method | 3 |
| Outcome sampling method | 5 |

Outcome-sampling versions 1–4, market-feature definitions 1–8 and surge-label versions 1–3 remain readable for audit, but are not eligible for current model promotion or routing. A fresh training summary must report outcome-sampling version 5, market-feature definition version 9 and surge-label version 4 before current model readiness can be reassessed.

The current feature definition adds causal multi-window price structure, prior-resistance breakout distance, candle range/wick shape, quote-flow acceleration/persistence, quote-volume participation and realised-volatility context over 5/15/30/60/240/480 bars. Market-feature definition v5 added optional Binance Spot microstructure features from timeframe-bucketed aggregate trades and best-bid/ask updates: aggressive buy/sell quote-notional imbalance, observed trade count, spread and top-of-book quantity imbalance. Definition v6 adds opt-in level-2 depth imbalance from a locally reconstructed Binance Spot book; it is usable only after a REST snapshot has been bridged by a contiguous WebSocket diff sequence, and every update gap invalidates the in-progress bucket and triggers resynchronisation. These observations are available only after capture is enabled and the selected market has completed full buckets; partial buckets, missing intervals, stale quotes and unsynchronised depth remain unavailable rather than being filled with zero. Definition v7 adds a Spot-flow sell-absorption candidate over 3/5/15/60-bar windows: it combines net aggressive sell quote-notional pressure with the downside price movement over the exact same completed, time-aligned candle window. High values mean net aggressive selling was observed with relatively little downside price response; the value is bounded by the net sell-pressure fraction. Incomplete flow buckets or a missing/non-contiguous candle window produce `None`, not zero. This is a research feature, not evidence of hidden buyers or a guaranteed reversal. On the 5-minute base timeframe the windows span 25 minutes to 40 hours; live analysis retains up to 1,000 completed 5-minute candles and training uses up to 480 bars. The default forecast horizons begin at 15 minutes (three future 5-minute bars), followed by 30m, 1h, 4h, 8h, 12h, 18h and 24h. A 5m horizon can still be explicitly configured, but is only a one-bar outcome and is especially exposed to conservative same-bar stop/target collision handling. These are model inputs, not approved standalone signals. Model artifacts now record their training timeframe; the 5m router will not serve a 1m-trained artifact. The timeframe and feature definition are part of the scheduled-training fingerprint, so the 5m dataset is retrained separately. Market-feature definition v8 made historical Spot flow observations match instruments by stable exchange/market/product/symbol identity, not mutable listing filters or active status. Market-feature definition v9 now requires a strictly positive spread (`best_bid < best_ask`) for all persisted top-of-book spread features. Locked (`best_bid == best_ask`) and crossed (`best_bid > best_ask`) quotes remain unavailable rather than being interpreted as zero-cost spread. The current feature definition version is 9; artifacts from versions 1–8 remain readable for audit but are ineligible for routing or promotion and must be retrained.

Surge-label v4 approximates entry at the next completed candle open (rather than the already-completed feature close) and records the gross outcome of the configured paper LONG protective path: initial stop, +5% trailing activation, 2% trailing distance and horizon expiry. Ambiguous intrabar stop ordering is resolved conservatively. The expected-return head now predicts that gross strategy-path return; the live decision still subtracts a fresh fee/slippage estimate. Direction probabilities have an independent reliability audit and are not approved unless their own per-class counts and one-vs-rest calibration pass.

By default, scheduled training includes every currently discovered eligible instrument for the configured exchange, market and quote-asset scope (`APP_MODEL_TRAINING_MAX_INSTRUMENTS=0`). A positive value opts into a rotating per-run cap for resource-constrained hosts; this is independent of `APP_MAX_INSTRUMENTS_PER_CYCLE` (live inference) and the optional ten-symbol microstructure watchlist. The per-instrument snapshot quota is recomputed across the full selected universe. Up to four instruments are prepared concurrently by default; configure APP_MODEL_TRAINING_WORKERS from 1 to 8 to tune throughput against available CPU and RAM. The worker pool is bounded: each worker loads and processes one instrument, with no unbounded fan-out. The post-split training cap remains 30,000 **fit rows per horizon**. To bound peak memory before labels are allocated, training now builds uniformly spaced feature snapshots per instrument, then keeps horizon-spaced outcome windows before accumulating examples. The cap is scaled for the configured chronological fit fraction and instrument holdout, so the intended fit-row ceiling remains available; calibration and held-out partitions are not class-balanced, but they are drawn from the same bounded time sample rather than every candle in the full history. The optional `APP_MODEL_TRAINING_SNAPSHOT_MULTIPLIER` (integer 1–4, default 1) increases the density of that uniformly spaced pre-split sample while leaving the post-split fit-row ceiling unchanged. It is intended for rare-event calibration support: start at 2, then 3 if needed, and inspect memory/runtime plus the separate fit/audit/test class counts. It never balances, duplicates or fabricates positive labels. Training observation records are capped per instrument and sliced to each 480-bar feature lookback before provider evaluation. For five-minute capture, 5,000 observations cover about 17.4 days for one feed. Use `APP_MODEL_TRAINING_MAX_OBSERVATIONS=60000` for one feed, `120000` for two feeds, or `180000` for quote snapshots plus flow and depth across a full 60,000-candle (~208-day) history; the query cap is 200,000. Check local RAM and HDD capacity before raising the default. Training history preparation uses the bounded worker pool above, while each worker releases its per-instrument intermediate histories after producing labelled examples. The live history window remains 1,000 completed candles and the training feature lookback remains 480 candles. Existing local `.env` files are not overwritten by `cp -n`; update `APP_MODEL_TRAINING_MAX_EXAMPLES=30000` explicitly after updating the checkout.

The 20% unseen-instrument holdout remains applied across the selected training universe. Model promotion additionally requires at least five held-out predicted-surge signals, point-in-time spread coverage for every selected signal, and a strictly positive held-out mean return after two-sided fees, slippage and spread. Missing historical spread is treated as unavailable, never as zero; a candidate without complete spread coverage cannot be promoted. Spread may come from the canonical point-in-time execution field or the spot_flow.spread_percent provider field. The built-in candle-only backfill does not reconstruct historical bid/ask spread. The optional broad quote-snapshot capture described below supplies forward-only spread evidence across the configured active Spot quote universe; it does not backfill historical quotes. Do not weaken these gates to make a model appear ready. Each horizon is evaluated independently; a horizon without a compatible, calibrated, promoted model remains NO_TRADE.

## Optional Binance Spot microstructure capture

Capture is disabled by default and requires an explicit watchlist of at most 10 active Binance Spot symbols. Set `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED=true` and list symbols in `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS` (for example `BTC/USDT,ETH/USDT`). The runtime subscribes only to those symbols' public `@aggTrade` and `@bookTicker` streams. Each symbol is aggregated in memory into one record per configured candle interval and batch-persisted to the existing market-observation store. It does not store every trade or quote tick.

The flow side follows Binance's maker flag: `m=false` contributes aggressive buyer volume; `m=true` contributes aggressive seller volume. The quote side stores best bid/ask and displayed top-level quantities. Features include windowed quote-notional imbalance, buyer fraction, trade count, spread and top-of-book imbalance. Only complete buckets and contiguous windows produce flow values; capture gaps and partial reconnect buckets remain missing. The first bucket after connection and any bucket interrupted by a reconnect are dropped rather than persisted, so they cannot overwrite an earlier complete observation. Stored observation timestamps are used for point-in-time filtering.

The aggTrade/bookTicker stream remains **top-of-book** and provides best bid/ask, not a depth ladder. It is independent of the separate level-2 depth capture described below. The capture is forward-only; it does not backfill historical trades or quotes.

## Optional Binance Spot level-2 depth capture

Depth capture is disabled by default. To enable it for the same explicit watchlist, set `MARKET_DATA_SPOT_DEPTH_CAPTURE_ENABLED=true` and configure `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS` (for example, start with `BTC/USDT` only). `MARKET_DATA_SPOT_DEPTH_SNAPSHOT_LIMIT` controls the REST snapshot size from 5 to 1,000 levels; the default is 1,000 so the local book has a reasonable buffer behind the top 20 levels. The adapter opens the public `@depth@100ms` stream first, buffers diff events, obtains a REST `/api/v3/depth` snapshot, discards events already represented by the snapshot and requires the first remaining event to bridge the next update ID. Later events must continue contiguously; a sequence gap, malformed/crossed book or disconnect prevents affected buckets from being used and starts a new snapshot synchronisation.

Only completed timeframe buckets whose full interval had a synchronised depth book are persisted. Each record contains snapshot/current update IDs, event timestamp and top-5/top-10/top-20 bid/ask quote notionals. Derived features include multi-window quote-notional depth imbalance and sequence-coverage ratios over 1/3/5/15/60/240/480 bars. Depth feature windows require every constituent bucket to be complete and sequence-valid; no partial or gap-spanning feature is filled with zero. This is a bounded local reconstruction from the 1,000-level REST snapshot and diff stream, not a full historical book replay; resynchronisation after any gap is mandatory.

Depth capture uses a separate public WebSocket connection and bounded REST snapshots per watched symbol. Start with one or two symbols, check request-weight usage, RAM, reconnect quality and SQLite growth over routine monitored sessions, then widen only in measured increments when those checks remain healthy. A fixed 72-hour soak is not required to progress staged development. Capture is forward-only and has no historical depth backfill. The model feature definition advances to v7, so v6 and earlier artifacts must be retrained. Capture remains disabled by default and live trading is unchanged.

When using flow or depth features for training, set `APP_MODEL_TRAINING_MAX_OBSERVATIONS` high enough to span the desired captured history. The broader quote snapshot feed is independent of the ten-symbol flow/depth watchlist.

## Optional broad Binance Spot quote snapshots

This separate capture is **disabled by default** and is intended to provide real point-in-time spread observations for the broader training and unseen-instrument universe, without subscribing to hundreds of WebSocket streams. Enable it with `MARKET_DATA_SPOT_QUOTE_SNAPSHOT_CAPTURE_ENABLED=true`. It uses one public `GET /api/v3/ticker/bookTicker` request without a symbol parameter per configured base-candle interval. Binance documents that an unfiltered request returns the best bid/ask book ticker for all symbols, with request weight 4; the returned rows are then filtered locally to active instruments in the application's configured quote-asset scope. See the [official Binance Spot REST documentation](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#symbol-order-book-ticker).

The default universe bound is 1,000 instruments (`MARKET_DATA_SPOT_QUOTE_SNAPSHOT_MAX_INSTRUMENTS`, allowed range 1–5,000). If the discovered active universe exceeds the configured bound, capture stops with an explicit error; it does not silently rotate, sample or claim full coverage. Each valid instrument quote is stored as an instrument-scoped `spot_quote_snapshot_<timeframe>` observation in the existing market-observation database. The snapshot records a single local receive timestamp and interval bucket. Binance's REST book-ticker response does not provide a per-row event timestamp, so the application does **not** invent one: a quote is usable only when the local receive time is no later than the candle feature timestamp and the quote is no more than two base-candle intervals old.

Missing symbols, malformed/crossed quotes and duplicate symbol rows remain unavailable. A locked but non-crossed quote (bid equal to ask) is retained with zero observed spread; zero displayed size does not invalidate the price spread, but top-book imbalance is unavailable when total size is zero. The snapshot never manufactures a quote for a missing instrument and never backfills historical spreads.

At the reported 540-instrument, five-minute universe, one row per instrument per 5m interval means up to 155,520 quote observations per day and about 32.4 million over a 60,000-candle (~208-day) history. This is material SQLite/HDD growth. Keep the feature disabled until disk capacity and the owner's database/backup policy have been checked. The default training observation limit remains 5,000; it does not change automatically when capture is enabled.

For training history at five-minute cadence, set `APP_MODEL_TRAINING_MAX_OBSERVATIONS=60000` for one quote/flow/depth feed, `120000` for two feeds, or `180000` when quote snapshots, flow and depth are all retained for the same instrument. The repository and training configuration both enforce a 200,000-row maximum. Increase the local value only after reviewing RAM, HDD growth, and representative observation coverage. Never change a local `.env` automatically as part of a code update.

## Storage

The application uses four distinct SQLite stores:

| Store | Contents |
|---|---|
| Market data | Instruments, tickers, candles, verified inactive intervals and observations |
| Paper trading | Simulated account, orders, fills, positions, protective plans and ledger |
| Application | Cycles, decisions, issues, bootstrap and training status |
| Model registry | Model artifacts, versions, candidates, active state and promotion history |

The default paths are shown in .env.example; the owner's local .env may point to other local disks. Keep all four stores separate. The active database paths are owner configuration: do not move, delete, rebuild or substitute the databases as part of routine code updates. Make and verify a consistent backup before any planned storage maintenance.

The market-observation store also maintains instrument/time and global/time indexes for bounded per-instrument observation reads. These are created automatically when the store opens. On a database that predates these indexes, the first startup builds them by scanning the current observation table and adds index storage; allow for one-time startup work proportional to the existing observation row count. This matters before enabling broad quote capture: without the instrument/time index, a training read for one symbol can degrade to a full scan as quote snapshots accumulate. Keep quote capture disabled until the index build is complete and local disk capacity has been checked. The index adds no synthetic or modified observation rows.

For a read-only inventory of stored historical candles across every symbol and timeframe, run `crypto-ai-trader-sqlite coverage --data-dir /path/to/data`. Add `--timeframe 5m` to filter the report. It prints JSON with per-market candle counts, earliest open/latest close timestamps, date-span and verified-inactive-interval counts. It never writes to the database and deliberately does not claim that the rows form a gap-free series; run it before planning an archive backfill or increasing historical retention. Add `--include-observations` to also group persisted `market_observations` by source, dataset, schema version and symbol, with stored counts, distinct external IDs and first/last observation timestamps. This separate read-only aggregation is opt-in because the table may be large. Add `--include-quote-continuity` to audit only `spot_quote_snapshot_<timeframe>` datasets. It reports per-symbol stored rows, valid/distinct interval buckets, duplicate and invalid rows, unobserved intervals between the first and last observed bucket, interval coverage rate and age of the latest snapshot. It implies `--include-observations` and uses SQLite JSON functions. It also adds version-2 universe coverage: expected instruments are based on the latest locally recorded active Binance crypto Spot ticker row per symbol, with oldest/newest ticker age, valid timeframe-aligned bucket coverage and a list of instruments with no aligned quote bucket. If the ticker table does not exist, it uses the historical Binance crypto Spot candle inventory as a clearly labelled fallback. The local ticker inventory is a proxy, not proof of current exchange status or the exact rotating training batch. An aligned bucket timestamp does not validate bid/ask payload values, feature-cutoff freshness or an executable spread. Unobserved intervals do not prove missing trades or an exchange outage, and leading/trailing intervals outside the first/last observed buckets are excluded. Use `/api/training` and `/api/models` to verify actual selected-signal point-in-time spread coverage and after-cost evidence; do not infer those from universe coverage.

For a read-only explanation of the current latest-ticker and bounded candle-range SQLite access paths, run `crypto-ai-trader-sqlite audit-query-plans --data-dir /path/to/data`. It uses `EXPLAIN QUERY PLAN` against a read-only connection and reports the selected plan details plus each table's primary-key columns; it does not execute the SELECTs, fetch market rows, benchmark, or modify the database.

For broader historical Binance Spot 5-minute candles, use the bounded public-archive importer. The simplest broad-universe invocation uses the union of symbols recorded in the local Binance Spot ticker and candle tables, including inactive historical symbols. You can also supply any number of extra symbols in a UTF-8 file (one `BASE/QUOTE` per line); neither method is limited to the ten-symbol live microstructure watchlist. The first invocation is a **dry run** and downloads/checksums archives without writing:

```bash
crypto-ai-trader-sqlite import-binance-spot-klines \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --all-stored-spot-symbols \
  --start-date 2024-01-01 --end-date 2024-01-31
```

Add `--symbols-file /path/to/additional-symbols.txt` or repeat `--symbol BASE/QUOTE` to supplement the persisted symbol set. The symbols-file and the local database symbol selection can also be used without one another.

The importer chooses monthly archives for complete months and daily archives for partial month edges, verifies each `.CHECKSUM`, normalises pre-2025 millisecond and 2025-onward microsecond Spot timestamps, and refuses conflicting rows. It defaults to at most 24 archive files and 50 MiB per compressed archive; change those bounds deliberately for larger batches. A 404 is reported as unavailable, not converted into synthetic candles. Exact existing rows are skipped, so a completed archive may be safely retried.

**Applying writes is deliberately guarded.** Stop the application first, create and verify a coordinated four-store backup on a separate destination, then provide that verified backup directory:

```bash
crypto-ai-trader-sqlite backup \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --destination /mnt/backup/crypto-ai-trader-before-archive-import
crypto-ai-trader-sqlite verify-backup \
  --backup-dir /mnt/backup/crypto-ai-trader-before-archive-import
# After stopping crypto-ai-trader:
crypto-ai-trader-sqlite import-binance-spot-klines \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --backup-dir /mnt/backup/crypto-ai-trader-before-archive-import \
  --all-stored-spot-symbols \
  --start-date 2024-01-01 --end-date 2024-01-31 --apply \
  --confirm-application-stopped
```

The CLI verifies the backup manifest and checksums again before writing. Writes commit one archive at a time, not as one global batch; if a later archive fails, earlier completed archives remain committed and may be safely retried. Keep the runtime stopped throughout an applying run.

Historical Binance Spot aggregate trades can also be imported into the existing flow-observation schema. This command is separate from candle import and does not create quotes or spread:

```bash
crypto-ai-trader-sqlite import-binance-spot-aggtrades \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --all-stored-spot-symbols \
  --start-date 2024-01-01 --end-date 2024-01-01
```

The aggTrade command is dry-run by default. It verifies each daily ZIP and SHA-256 checksum, validates the eight-column aggregate-trade CSV, uses millisecond timestamps before 1 January 2025 and microseconds from that date onward, and aggregates each verified full-day file into 288 five-minute buckets. It applies Binance's taker-side convention: `isBuyerMaker=true` contributes seller-aggressive flow; `false` contributes buyer-aggressive flow. Both aggregate-event count and underlying raw trade count are recorded. Empty five-minute buckets are explicit zero-flow observations only when the full-day archive is present and checksum-valid; a 404 archive is unavailable and creates no buckets. The importer accepts completed UTC days only; the current and future UTC day are rejected so partial-day data cannot be labelled complete.

The importer writes `spot_microstructure_5m` schema-version-1 observations compatible with the current feature provider. Historical rows contain no bookTicker values: bid, ask, sizes and `quote_observed_at_ms` stay null. **They improve historical buy/sell flow features but do not improve spread coverage.**

The default limits are 24 daily archive files per run, 256 MiB compressed per archive and 2 GiB uncompressed per CSV. These are per-run resource bounds, not a limit on the number of symbols in the overall research universe. Use dry-run batches and inspect actual storage before increasing them. The archive-count check is `unique symbols × requested days`; a broad universe will need multiple batches or an explicitly reviewed `--max-archives` value. A successful archive writes 288 observations per symbol-day. Exact existing observations are skipped; conflicting rows fail closed. If a different live observation already owns the same 5-minute bucket (matched by the stored `bucket_start_ms` even when its receive timestamp is earlier than bucket close), the archive bucket is skipped and counted in `existing_bucket_rows_skipped`; this preserves any captured live bookTicker quotes and prevents duplicate time buckets. Applying requires `--apply`, `--confirm-application-stopped` and a separately verified four-store `--backup-dir`, just like the kline import. Keep the application stopped while applying. Use the same `backup` and `verify-backup` workflow described above; each symbol-day file commits independently and is retryable.

The current `APP_MODEL_TRAINING_MAX_OBSERVATIONS=5000` captures about 17.4 days at one five-minute observation per instrument, even though candle history can span about 208 days. A full 208-day quote-snapshot history adds roughly 32.4 million observations for 540 instruments; the capture is opt-in and the storage growth must be budgeted explicitly. Do not change local `.env` or assume the capture task raises the training window.

Historical OHLCV/aggregate-trade archives do **not** reconstruct historical best-bid/ask or satisfy point-in-time spread evidence.

## Safety configuration

Review the local .env and retain these settings:

- TRADING_MODE=paper
- LIVE_TRADING_ENABLED=false
- APP_DASHBOARD_HOST=127.0.0.1
- Public market-data credentials are not required; leave Binance private API credentials blank unless a separately reviewed feature explicitly requires them.
- `PAPER_TRADING_MAX_OPEN_POSITIONS=5` controls the maximum number of distinct open paper positions. It is configurable; increase it deliberately (for example, to `20`) only after reviewing available paper equity and exposure limits.
- `APP_MAX_ORDERS_PER_CYCLE=5` is a separate throughput cap on order submissions in one scheduler cycle. Raising it does not raise the open-position cap.

The open-position cap is enforced by the independent risk manager for new instruments. Existing instrument exposure, order notional, per-instrument exposure, total portfolio exposure, daily loss and drawdown checks remain independently enforced. Reduce-only exits remain governed by their position/quantity checks.

## Paper execution fee assumption

The default paper fee is `PAPER_TRADING_FEE_RATE=0.001`, which is **0.1% of executed notional value per fill**. For each fill the simulator calculates:

```
fee = filled_quantity × simulated_execution_price × 0.001
```

Partial-fill fees are summed across the actual fills. Both the entry fill and the exit fill incur their own 0.1% fee; for equal entry/exit notionals that is approximately 0.2% round-trip fees, before the separately configured slippage and any observed spread. This is a simulator assumption, not a claim about the user's Binance fee tier or actual exchange commissions.

The process environment takes precedence over the local `.env`, and `.env` takes precedence over the code default. Check both before starting the app:

```bash
printf 'process environment: '
printenv PAPER_TRADING_FEE_RATE || echo '(unset)'
grep -n '^PAPER_TRADING_FEE_RATE=' .env || true
```

Set the effective value to `0.001` and restart the application if either source specifies another rate. If it is absent from both, the code default is `0.001`. Changing this value changes training cost assumptions and the runtime training fingerprint; scheduled training will be due again after the configuration change.


Market collection is read-only. Binance Spot public-data connectivity does not verify private account APIs, Binance Australia product availability or order placement. No live execution gateway is present.

## Install and run

Python 3.11 or newer is required. Python 3.12 is the preferred validation target.

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp -n .env.example .env
~~~

Review .env before starting, especially the database paths and paper-only settings.

Start the application from the repository root:

~~~bash
crypto-ai-trader
~~~

Open the dashboard from the same machine at [http://127.0.0.1:8765](http://127.0.0.1:8765).

## Operator endpoints

Status endpoints are read-only GET requests. The manual training endpoint is a loopback-only POST action; it queues work in the already-running application and does not enable live trading.

| Endpoint | Purpose |
|---|---|
| /api/health | Scheduler, model readiness, paper/live mode and protective-exit monitor |
| /api/cycles | Recent cycle results and errors |
| /api/decisions | Recent decisions and execution outcomes |
| /api/decision-diagnostics | Active/candidate model availability by horizon and complete latest-cycle `NO_TRADE` reason counts |
| /api/history-bootstrap | Discovered instruments, bootstrap dispositions and latest gap/inactivity diagnostics |
| /api/training | Latest training summary, versions, per-horizon calibration fit/audit counts, purged rows, ECE, Brier/log-loss, selected temperature, explicit calibration rejection reasons and actual in-process task state |
| POST /api/training/run | Queue one immediate training attempt on the running scheduler; bypasses only retry cooldown and rejects duplicate/disabled requests |
| /api/models | Model registry versions, surge/direction calibration, held-out skill and selected-signal gross/estimated after-fee-slippage diagnostics, including historical spread coverage |
| /api/reconciliation | Paper-ledger consistency and audit results |
| /api/portfolio | Paper equity, cash, P&L, fees and position history |

## Quality checks — local VMware is authoritative

**GitHub-only repository editing policy:** all tracked source, test, documentation and repository-configuration changes are made remotely on GitHub, using disposable task branches and pull requests. Never ask the owner to edit tracked files, create commits, push changes, cherry-pick, or check out a task branch in VMware. The owner's local checkout stays on `main`; the local workflow is limited to fetching/fast-forwarding `origin/main`, running the requested checks, and sharing the output. After a PR is merged, the owner pulls `main` and runs the checks when requested. If a check fails, the owner posts the full output; the fix is made on GitHub in a new PR, then the owner pulls and reruns. Local `.env`, credentials, databases, model artifacts and personal untracked files remain owner-controlled and must never be edited or replaced as part of a repository patch.

Hosted GitHub Actions are **not a required validation dependency** for this project. Recent GitHub jobs could not provision a runner (`runner_id=0`, no steps), so their red status is not evidence that Python tests failed. The owner keeps VMware on `main`, pulls merged changes, and runs the requested local checks after the pull. Record the actual commit, Python version and command results in the pull request or handover; never claim a pass from an empty hosted job.

From a cleanly synced repository root, on Python 3.12 (Python 3.11 may also be checked when installed):

~~~bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python --version
ruff check src tests
mypy
pytest --cov=crypto_trader --cov-report=term-missing
~~~

Run the commands after fetching and fast-forwarding the latest `origin/main` and checking `git status --short`. Ruff is scoped to the repository-owned `src` and `tests` trees so personal, untracked root-level helpers are neither linted nor modified. Do not clean/reset untracked files to make the checkout look tidy. In particular, preserve the owner's existing backup/helper files. Keep tests isolated from the owner's active four SQLite stores and local paper ledger; do not point a test run at production data. If a command fails, capture its full output and report it. The fix is made remotely on GitHub in a new disposable branch/PR; after merge, pull `main` and rerun the complete sequence. Do not patch the local checkout. Record skipped optional integration tests separately from failures. A documentation-only PR does not require Python behavior tests, but must still be reviewed for valid paths, commands, commit IDs and consistency with the live repository. After a code-bearing PR is merged, request the owner's VMware run when it provides useful acceptance evidence; if any command fails, fix the issue remotely in a new PR and ask the owner to pull/retest.

The workflow files under `.github/workflows/` may remain as optional automation if hosted runners become available again, but do not use their current empty-run results as merge evidence. The local VMware output is the required quality record.

## Roadmap position and next acceptance gates

The project is at **Stage 6 — Paper validation and iterative improvement**. The application, dashboard, paper ledger and model lifecycle are integrated on `main`. The 72-hour soak is optional release/stability evidence, not a prerequisite for engineering work. No production horizon passed all promotion gates in the latest owner-data training report, and no newer owner-data training result has been supplied.

**Primary objective — enter before the long surge, not after it.** A useful forecast must identify a move early enough that the next-candle entry is still attractive, the expected LONG protective-path return can cover fees/spread/slippage, and the independent risk gate approves. The production surge label v4 still asks whether +5% is reached before the initial -6% stop at any point in the configured horizon. It does not require the target to arrive early. The first-third-of-horizon early-surge classifier and first-passage downside model are research-only; neither routes production entries. A late correct surge prediction is not a good entry signal.

**Current bottleneck — selected-signal economics, not a missing collector.** PR #97 and PRs #98–#103 implemented broad forward-only Spot quote capture, observation indexes and read-only coverage reporting; PR #118 made repeated same-bucket snapshots idempotent and corrected report-age timing. The owner reports local capture enabled and a 542/542 collector batch, plus 540/540 instruments with at least one aligned bucket in the inventory proxy. That proxy is not proof of a fresh bid/ask at each model feature cutoff. Selected-signal spread coverage and after-cost expectancy remain unproven. Historical duplicate rows are intentionally not deleted by PR #118, and the owner has not explicitly confirmed that the running application was restarted onto the updated code.

**Next work, in order:**

1. **Restart and verify the merged runtime.** The owner reports that local `main` is current and that Python 3.12.3 validation passed (Ruff clean, mypy clean across 12 source files, pytest 504 passed / 1 optional integration skip, 83% coverage). Restart the existing process normally onto the pulled `main`; do not create a second process or alter the local `.env`, paper ledger or four SQLite stores. Verify `/api/health`, `/api/reconciliation`, paper/live mode, scheduler and protective-exit health.
2. **Verify post-PR #118 quote idempotency and continuity.** Allow fresh 5-minute capture buckets after restart, then run the read-only `crypto-ai-trader-sqlite coverage --timeframe 5m --include-quote-continuity` report at two separate checkpoints. Distinguish historical duplicate rows from any increase caused by new captures. Check observation ages, missing intervals, invalid/unaligned rows, instrument coverage, WAL/database growth and disk headroom. Do not delete historical rows or reimport candles.
3. **Measure actual selected-signal spreads.** Inspect `/api/training` and `/api/models` for per-horizon selected-signal counts, spread-covered counts/ratios, feature-cutoff freshness and after-cost LONG protective-path return. The universe continuity report is only a coverage proxy. Missing spread stays unavailable; do not replace it with zero or loosen the complete-spread and strictly-positive-after-cost gates.
4. **Improve training support without changing labels or thresholds.** Once fresh quote data is representative, run one owner-data training experiment with `APP_MODEL_TRAINING_SNAPSHOT_MULTIPLIER=2` (the setting is bounded 1–4 and defaults to 1). Keep the existing post-split 30,000 fit-row ceiling, 20% unseen-instrument holdout, natural class prevalence, chronological validation/audit/test separation and overlap purging. Compare fit/audit/test sample and positive/negative counts per horizon, especially 15m. Increase to 3 only if RAM, runtime and disk remain acceptable; never oversample audit/test positives or relax minimum class support.
5. **Judge whether it finds the surge early enough.** Review the first-third-of-horizon early-surge research output alongside the general surge and LONG protective-path outputs. At 5m base resolution, the first-third rule means the first future 5m candle for a 15m horizon. Compare held-out average precision, Brier skill, log loss, calibration support/ECE, selected early-surge precision, recall at the fixed threshold, median time-to-surge, selected-signal count and spread coverage. A better early-surge score is useful only if entry timing and after-cost LONG outcomes also improve.
6. **Run grouped feature/downside ablations only on the same evidence base.** Preserve identical purged chronological splits, unseen-asset holdouts, natural prevalence and an untouched test set. Compare baseline, price structure, Spot flow, depth, volatility and combined families; run the heavier repeated first-passage walk-forward study separately and only when resources permit. Treat subgroup/risk-band outputs as descriptive, not confidence intervals or trading rules. Keep all research flags false after the run.
7. **Keep production conservative.** Retain the regularised linear model as benchmark. Do not route the research early-surge or first-passage heads, change production weights, or compare a nonlinear challenger until representative quote data and repeatable held-out entry-quality lift are demonstrated across future windows and unseen instruments. Keep failed horizons at `NO_TRADE`; candidate fallback remains experimental paper inference.
8. **Maintain paper-only operation.** Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, `APP_DASHBOARD_HOST=127.0.0.1` and the existing 0.1% per-fill paper fee assumption. Never enable live execution.

To run the fixed-split ablation, temporarily set `APP_MODEL_FEATURE_ABLATION_ENABLED=true` in the local `.env`; the default remains `false`, and `APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS=1` bounds the first run. To additionally run the heavier repeated barrier validation, also set `APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED=true`; it requires feature ablation, uses the configured 3 time folds × 3 asset groups by default, caps each fold's training set at 4,000 rows and adds nine fits per selected horizon. To compare with the existing terminal-direction baseline, additionally set `APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION=true`; this requires walk-forward above and adds another nine terminal-direction candidate fits per selected horizon. The paired report scores calibrated terminal `P(down)` and barrier `P(LOWER_FIRST)` against the exact same held-out observations using AP, Brier, Brier skill and log loss. Each calibrated barrier fold also stratifies the held-out observations into fixed `P(LOWER_FIRST)` bands and reports observed downside-first prevalence, simulated LONG protective-path returns/exit reasons, adverse excursion, and after-cost return only where spread is actually available. The nine-fold report also pools those bands across calibrated test folds with support-weighted means, exact positive counts, contributing-fold counts and explicit spread coverage; individual fold bands remain available for regime/asset inspection. It also reports the same pooled bands separately for each expanding time window and held-out asset group, with fixed high-versus-low band contrasts for observed LOWER_FIRST prevalence and LONG gross/after-cost returns; missing extreme bands remain unavailable rather than guessed. These are descriptive subgroup diagnostics, not confidence intervals or trading rules. The report also counts ordered and consecutive-band agreements for observed LOWER_FIRST prevalence (expected non-decreasing) and LONG gross/after-cost returns (expected non-increasing); unsupported metrics remain marked as insufficient rather than interpolated. It also reports descriptive per-fold consistency: mean/median/range and better/worse/tie counts, grouped by time window and held-out asset group. Because folds share expanding training history and reuse asset groups across time, this is not an independent-sample confidence interval or significance test. The fixed-split study now performs 13 fits per selected horizon (six general-surge feature comparisons, six early-surge feature comparisons and one first-passage head). With the optional nine barrier walk-forward folds and nine matched terminal-direction baselines, the full opt-in workload can reach 31 fits per selected horizon. Keep the two walk-forward settings `false` for normal operation and restore all three research switches to `false` after recording the payload. A candidate rejection is an evaluation result, not a runtime failure. Do not lower existing promotion gates or interpret simulated orders, ablation metrics or paper P&L as evidence of future profitability.

## Project documentation

- [Local paper runtime operations and optional stability runbook](docs/LOCAL_PAPER_SOAK_RUNBOOK.md) — installation, safety, monitoring, bootstrap, training, backups and optional prolonged observation.
- [Operator historical Spot data handoff](docs/OPERATOR_HANDOFF_2026-12-15.md) — owner-PC import/freshness audit evidence and strict no-reimport/no-new-backup constraints.
- [Local-first architecture research](docs/LOCAL_FIRST_ARCHITECTURE_RESEARCH.md) — storage, deployment and integration constraints.
- [Upward-surge feature research](docs/UPWARD_SURGE_FEATURE_RESEARCH.md) — evidence and feature research for the current forecasting target.
- [Direction feature research](docs/DIRECTION_FEATURE_RESEARCH.md) — further point-in-time feature/data research.
- [Deep feature and model analysis](docs/FEATURE_MODEL_DEEP_ANALYSIS.md) — source-code audit, long-surge hypotheses, model gaps and the empirical experiment roadmap.
- [Multi-strategy research specification](docs/multi_strategy_research_specification.md) — research specification, not an approved strategy implementation.
- [Change history](docs/CHANGE_HISTORY.md) — dated record of merged changes.
- [Next-session handover](docs/NEXT_SESSION_HANDOVER.md) — current branch/PR state, safety boundaries, owner-PC evidence gaps and exact continuation steps.

## Development and merge policy

`main` is the only permanent integration branch. Every task uses one short-lived feature/fix/docs branch and one pull request targeting `main`. A branch is a disposable workspace, not a long-lived development line. The repository's `delete_branch_on_merge=true` setting automatically deletes the PR head after merge; do not recreate or preserve merged task branches. The live branch inventory was checked on 17 December 2026 and contained only `main`.

Every pull request must add its own dated/pending entry to `docs/CHANGE_HISTORY.md` in the same PR. Because hosted Actions are not relied upon and the merge-history runner currently cannot provision, the PR author must manually record the confirmed UTC merge time and exact merge commit SHA after merge in a follow-up documentation update. Never guess those values. Keep this README, `docs/NEXT_SESSION_HANDOVER.md` and the change history current whenever implementation, setup, safety, validation or owner-operator instructions change. README updates are part of the same relevant PR, not an informal future task.

Before merging code, run Ruff, strict mypy and pytest locally in VMware using the commands above and attach the real output/commit/Python version to the PR. Do not treat an empty Actions job as a test result. Documentation-only PRs need document/link/content review and an accurate change-history entry; do not claim Python tests ran when they did not.

Do not add live trading, hosted databases or hosted AI dependencies as part of routine feature work. Live execution remains unimplemented and requires a separate owner-approved design and review.
