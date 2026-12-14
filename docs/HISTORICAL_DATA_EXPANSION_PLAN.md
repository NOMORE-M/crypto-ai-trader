# Broad-universe historical data and spread-coverage plan

**Status:** Research plan; no runtime configuration changes authorised by this document.  
**Owner clarification:** The intended research/training universe is the broad eligible Binance Spot market universe, not a fixed ten-symbol watchlist.

## Scope and principles

The ten-symbol limit belongs to the current optional live Spot microstructure capture path. It is not a limit on dynamic market discovery, historical candle bootstrap, historical trade downloads, or the intended training universe. Preserve rotating/broad instrument selection unless a separately evaluated design proves otherwise.

The project already has bounded, restart-safe historical candle bootstrap and a 60,000 closed five-minute-candle target. Extend the existing pipeline rather than creating an unrelated downloader or bypassing its data-quality, gap, inactivity, persistence and request-pacing contracts.

## Data sources must remain distinct

1. **OHLCV candles:** Backfill every eligible symbol as far back as the exchange archive/API actually provides, bounded by symbol listing date and available history. Record per-symbol first/last timestamps, expected/observed bars, gaps, verified inactive intervals, and completion disposition. Do not fabricate candles.
2. **Aggregate trades:** Investigate historical archive/API availability independently. If used for flow features, preserve event-time alignment, completeness checks and explicit missingness.
3. **Best bid/ask quotes:** These are required for point-in-time spread evidence. Candle or aggregate-trade history does not reconstruct the historical best bid/ask. The current bookTicker capture is forward-only unless a verifiable historical quote dataset/source is identified. Missing spread remains unavailable; never impute zero or infer it from OHLCV.

## Confirmed public historical archive

Binance's official [Binance Public Data repository](https://github.com/binance/binance-public-data) documents the public `data.binance.vision` archive. Spot klines are published as daily and monthly files, and the repository's helper scripts support historical Spot kline, trade and aggTrade downloads for symbols and date ranges. The archive documentation states that Spot timestamps switch to microseconds from **1 January 2025**; the importer must normalize those timestamps to the application's millisecond UTC representation without losing precision. Archive files are accompanied by SHA-256 checksum files; verify them before parsing or importing.

The archive contains candles and trade datasets, not a historical top-of-book quote replay. It therefore broadens OHLCV/flow research but does not solve historical spread coverage. Prefer complete monthly archives for closed months and daily files for the current month, and deduplicate overlapping files by the existing candle primary key only after checking that duplicate rows agree.

References:
- [Binance Public Data format and timestamp notes](https://github.com/binance/binance-public-data/blob/master/README.md)
- [Official Python download helper documentation](https://github.com/binance/binance-public-data/tree/master/python)

## Bounded archive importers — merged PRs #72 and #76

PR #76 merged as `555fa56c158f28de3764ec2c054161d9a9300fa0` and integrated the daily aggTrade flow importer alongside the Spot 5m kline importer into `main`; both commands are exposed through the existing maintenance CLI:

```bash
crypto-ai-trader-sqlite import-binance-spot-klines \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --symbols-file /path/to/binance-spot-symbols.txt \
  --start-date 2024-01-01 --end-date 2024-01-31
```

One `BASE/QUOTE` Spot symbol per line is accepted; blank lines and lines beginning with `#` are ignored. The supplied symbol count is not capped at ten. Instead, total archive files per run are bounded (default 24) and each compressed archive is bounded (default 50 MiB); raise those limits only after estimating disk, memory and duration. Complete months use monthly ZIPs and partial month edges use daily ZIPs.

Use `--all-stored-spot-symbols` to select the union of distinct Binance Spot symbols present in the local `market_candles` and (when present) `market_tickers` tables. It deliberately includes symbols with historical ticker/candle rows even when their most recent stored state is inactive, so delisted symbols with archive history are not silently discarded. An optional symbols file or repeated `--symbol` values can add to that set. This is the local persisted discovery set, not a promise that it contains every symbol currently listed by Binance; reconcile it with the current exchange discovery snapshot when completeness matters.

The importer verifies the official SHA-256 checksum, ZIP CRC, expected CSV member and 12-column kline format. It normalizes pre-2025 Spot timestamps as milliseconds and timestamps from 1 January 2025 onward as microseconds, then converts them to the app's integer UTC epoch milliseconds. Each row must align exactly to a 5-minute boundary and have close time open+299,999ms. Each accepted row is passed through the shared `Candle` domain contract before any database operation.

Dry-run is the default: archives are downloaded, verified, parsed and compared against the existing database through a read-only SQLite connection. It reports source rows, would-be inserts and exact existing rows. Applying requires explicit `--apply`, `--confirm-application-stopped` and `--backup-dir`; the CLI verifies a manifest and checksums for all four stores, and rejects a backup path overlapping the live data directory. The underlying import function also refuses writes unless it receives both explicit safety acknowledgements. Stop the application and create the backup on a separate destination before applying. Every archive is its own SQLite transaction: earlier archives remain committed if a later archive fails. Reruns are safe because identical existing rows are skipped and conflicting existing rows fail closed rather than being overwritten.

The kline importer only supplies OHLCV/trade-count/taker-volume candle fields. It does not itself import aggTrades, historical best-bid/ask quotes, infer spread, fill gaps, or create synthetic candles. A 404 kline archive is reported as unavailable. PR #72 is merged; no archive has been imported into the owner's live local SQLite stores by this work.

**Importing older rows does not automatically widen the scheduled model-training window.** The current `APP_MODEL_TRAINING_HISTORY_CANDLE_LIMIT` defaults to 60,000 5-minute candles, and the owner reported that same effective value locally. Training reads only the configured trailing window ending at the training timestamp, so candles imported older than that window remain stored/auditable but are not used by the current scheduled training fit. After the coverage audit and resource measurement, decide whether to increase that environment setting and review `APP_MODEL_TRAINING_MAX_EXAMPLES`, memory and runtime cost; do not silently change the local `.env` or assume archive import alone expands model samples.

## Observation-retention inventory

The existing read-only coverage command has an opt-in `--include-observations` flag. It groups market_observations by source ID, dataset, schema version, exchange, and symbol, and reports row count, distinct external IDs, first/last observed timestamps and date span. This reveals whether a symbol has existing spot_microstructure_5m / spot_depth_5m history and how far it extends before deciding on further imports.

The option is deliberately opt-in because the observations table can be large and the aggregate query scans the table. It remains SQLite read-only, does not parse every JSON payload, does not assess the bucket_complete flag, and does not guarantee gap-free 5-minute coverage. Pair this inventory with the configured APP_MODEL_TRAINING_MAX_OBSERVATIONS value: a larger stored observation history is not consumed by training if the repository query is capped below the required range.

## First local coverage tool

PR #71 adds a read-only coverage inventory to the SQLite maintenance utility:

```bash
crypto-ai-trader-sqlite coverage --data-dir /mnt/archive/crypto-ai-trader/data --timeframe 5m
```

Omit `--timeframe` to include every stored timeframe. The JSON report includes every stored exchange/market/product/symbol/timeframe group, candle count, first open/last close, date span and count of recorded verified-inactive intervals. It scans the actual market-data database without changing it. The report is an inventory, not a guarantee of contiguous coverage; use the existing candle-quality and inactivity validation before training or importing new data.

## Coverage and training alignment

- Keep dynamic discovery and the broad eligible universe. Do not hard-code the current ten capture symbols as the training universe.
- Scheduled model training must select every currently discovered instrument in the configured exchange/market/quote scope by default. `APP_MODEL_TRAINING_MAX_INSTRUMENTS=0` means all; positive values are opt-in rotating caps only. Training must rotate the full universe independently of the live inference per-cycle batch. Keep the common pre-split snapshot budget and post-split fit cap bounded across all selected instruments. Use a bounded, configurable concurrent worker pool (APP_MODEL_TRAINING_WORKERS, default 4, range 1–8), rather than serial processing or unbounded fan-out; process one instrument per worker and aggregate results in deterministic order.
- Measure historical coverage by symbol, timeframe, feature family and date range before selecting a backfill expansion.
- Track training fit, calibration, validation and held-out test coverage separately. A feature available only on test assets or only in later periods can create availability shift; report that explicitly.
- Because training batches rotate, any bounded forward capture design must coordinate with batch selection or use a scalable rotation/sampling schedule. A fixed watchlist cannot be assumed to cover future fit and held-out instruments.
- Preserve natural class prevalence, purged chronological splits, point-in-time feature availability and all existing model-promotion gates.

## Historical aggTrade flow import — merged PR #76

The merged main branch includes `crypto-ai-trader-sqlite import-binance-spot-aggtrades` for daily Binance Spot aggTrade archives. The importer writes into the existing observation table and does not create a new raw-trade table. It imports event-time flow into the existing `spot_microstructure_5m` observation schema, using a unique `archive-aggTrades:` external-ID prefix so archived rows do not overwrite live observations.

The importer is intentionally daily-only because monthly aggregate-trade ZIPs can become large. It supports broad local symbol selection via `--all-stored-spot-symbols`, plus supplemental symbols via `--symbols-file` or repeated `--symbol`. Limits are per run (24 archive files by default), per compressed archive (256 MiB) and per uncompressed CSV (2 GiB). A full-day archive is streamed row-by-row into at most 288 in-memory bucket accumulators; raw trade rows are not retained in memory. Each archive is checksum/ZIP/CSV validated before observations are compared with the database.

The flow convention matches the live stream:
- `isBuyerMaker=true` means the buyer was maker, so the trade contributes seller-aggressive base/quote volume.
- `isBuyerMaker=false` contributes buyer-aggressive volume.
- `aggregate_trade_count` counts aggregate-trade CSV rows.
- `trade_count` sums `lastTradeId - firstTradeId + 1` for the underlying trades.
- The last aggregate trade ID, price and event timestamp are retained.
- Only completed UTC days are accepted; the current and future UTC day are rejected. Every checksum-verified full-day file emits 288 `bucket_complete=true` five-minute observations. Buckets with no trade rows are confirmed zero-flow buckets. A missing 404 file is unavailable and emits no observations.

Archive observations use `source_id=binance-spot`, `dataset=spot_microstructure_5m`, schema version 1, and current v8 provider identity matching. Quote fields (`best_bid`, `best_ask`, quote sizes and `quote_observed_at_ms`) are always null; this data cannot satisfy spread coverage. Historical flow buckets are stamped at their own five-minute close and the feature provider retains the point-in-time observation cutoff.

As with kline import, dry-run is the default. Writes require explicit `--apply`, `--confirm-application-stopped`, a separate `--backup-dir`, and successful manifest/checksum verification of all four stores. Each day/symbol archive is its own transaction; identical observations are skipped, conflicts fail closed, and the operation is safely retryable. Keep the application stopped during all applying batches. If a different existing live observation already owns the same five-minute bucket, the archive observation is skipped by `bucket_start_ms` even when the live receive timestamp precedes the bucket close; this preserves the live observation's best-bid/ask fields and prevents duplicate same-time rows. The report exposes this count as `existing_bucket_rows_skipped`.

The archive import adds history to SQLite, not automatically to the training window. The owner-reported observation limit is 5,000 records per instrument (about 17.4 days at 5m). Review per-dataset `--include-observations` coverage and actual disk/RAM/training runtime before increasing `APP_MODEL_TRAINING_MAX_OBSERVATIONS`; do not change local `.env` blindly.

## Resource and operational controls

Before changing observation retention, capture breadth, worker count or backfill concurrency, inspect actual database/WAL size, free disk, memory, request pacing/weight and restart/recovery behaviour. The current owner-reported settings include `APP_MODEL_TRAINING_MAX_OBSERVATIONS=5000`, `APP_MODEL_TRAINING_MAX_INSTRUMENTS=30` and a 60,000-candle history limit. These are observations, not a recommendation to raise them blindly.

Build an audit/report first. It should estimate storage and elapsed collection time from measured row sizes and actual capture rates, expose per-symbol coverage and retention, and show which historical periods have usable candles, flow and spreads. Any expanded backfill should be bounded, resumable, idempotent and use the existing shared exchange request pacing.

## Current evidence checkpoint

The post-fix calibration-v3 run `25f470097f0c49d7a925795c695a8b3d` evaluated 30 instruments and registered eight candidates; none promoted. Seven horizons passed both calibration heads, while 15m surge fit support remained below its minimum. All eight candidates lacked adequate selected-signal spread coverage and had unavailable after-cost net return.

The owner's follow-up diagnostic confirmed local `mypy` passes. The API query returned one qualifying 24h model row: seven selected strategy signals, zero with spread, gross mean return approximately -1.93%, Brier skill approximately -0.1172 and no estimated net return. Effective environment values showed microstructure capture settings unset (defaults apply), observation cap 5,000, training instrument cap 30 and history candle limit 60,000.

These results justify better coverage and more evidence, not weakened calibration, sample, spread, Brier-skill, signal-count, risk or positive-after-cost promotion requirements.

## Next engineering sequence

1. Run the read-only `crypto-ai-trader-sqlite coverage` inventory, including `--include-observations`, and reconcile per-symbol candle/flow/depth date ranges with bootstrap dispositions across the discovered eligible Spot universe.
2. The bounded Binance Spot 5m kline importer (PR #72) and daily aggTrade importer (PR #76) are already merged and passed both Python-version CI matrices. Do not repeat their implementation review; dry-run archive availability across the broad stored-symbol universe and record unavailable dates, file counts, inserts/skips and per-symbol coverage. No archive import into the owner's local SQLite stores has been confirmed.
3. Use the already-merged PR #72 kline importer and PR #76 daily aggTrade importer for controlled broad-universe history only after separate dry-runs, an application stop and a verified four-store backup on a separate destination. Compare resulting candle/flow coverage and the effective training history/observation windows; imports do not create historical bid/ask spread.
4. Separately investigate whether a trustworthy historical best-bid/ask source exists. If not, plan prospective quote capture with broad-universe rotation and explicit fit/test availability accounting.
5. Estimate storage, RAM, network/request weight and completion time before changing retention or capture settings.
6. Implement in small reviewed PRs with tests and updated operator documentation. Keep paper-only/live-disabled settings and all promotion gates unchanged.

No local `.env`, databases, runtime settings or trading policy should be changed merely by adopting this plan.
