# Local paper runtime and soak-test runbook

**Purpose:** install and validate the integrated five-module application on the owner's local Ubuntu/VMware PC. This is an operator procedure, not evidence that the current local PC run has already been completed.

**Safety boundary:** this procedure uses public market data and the local paper ledger only. Do not add Binance API credentials. Live trading is not implemented or enabled.

## Paper fee assumption

The default simulator fee is `PAPER_TRADING_FEE_RATE=0.001` (**0.1% of executed notional per fill**). The fee is calculated as `fill quantity × simulated execution price × fee rate`; partial-fill fees are accumulated from each fill. Entry and exit fills are each charged 0.1%, so a completed round trip with similar entry/exit notionals incurs approximately 0.2% in fees, separately from slippage and spread. This is the configured paper assumption, not a verified Binance account fee tier.

Check the local override before starting:

```bash
grep -n '^PAPER_TRADING_FEE_RATE=' .env
```

The process environment takes precedence over `.env`, and `.env` takes precedence over the code default. Check both:

```bash
printf 'process environment: '
printenv PAPER_TRADING_FEE_RATE || echo '(unset)'
grep -n '^PAPER_TRADING_FEE_RATE=' .env || true
```

Set the effective value to `0.001` when the paper assumption should be 0.1%. An existing `.env` is not overwritten by copying `.env.example`; restart the app after changing the rate. If unset in both sources, the code default is also `0.001`.


## Updated paper execution and position limits

The current default `PAPER_TRADING_MAX_OPEN_POSITIONS=5` caps distinct open paper positions. To allow up to 20, set `PAPER_TRADING_MAX_OPEN_POSITIONS=20` in the local `.env` and restart the application. This limit is independent of `APP_MAX_ORDERS_PER_CYCLE=5`, which caps submissions during one scheduler cycle; increase that setting separately only when more same-cycle submissions are operationally appropriate.

A higher position count does not increase available cash or relax the independent risk controls. Their defaults are:

| Environment setting | Default | Enforced meaning |
|---|---:|---|
| `PAPER_TRADING_MAX_ORDER_NOTIONAL` | `1000` | Maximum quote-asset notional for one risk-increasing order |
| `PAPER_TRADING_MAX_INSTRUMENT_EXPOSURE_FRACTION` | `0.25` | Maximum marked exposure in one instrument divided by current equity |
| `PAPER_TRADING_MAX_PORTFOLIO_EXPOSURE_FRACTION` | `0.60` | Maximum combined marked exposure divided by current equity |
| `PAPER_TRADING_MAX_DAILY_LOSS_FRACTION` | `0.05` | Reject new exposure at the configured loss from persisted UTC-day starting equity |
| `PAPER_TRADING_MAX_DRAWDOWN_FRACTION` | `0.15` | Reject new exposure at the configured drawdown from peak equity |

Change the values in `.env` or the dashboard Settings page and restart the app. The independent risk manager validates that each fraction is finite and in `(0, 1]`, and that maximum order notional is finite and positive. These controls cap quote-asset notional/exposure; they are not an absolute base-unit quantity limit. They apply to new risk-increasing orders. Reduce-only exits remain position-bounded and are not blocked by loss thresholds, so protective risk reduction remains possible. The persistent halt/kill switch is separate and cancels outstanding orders.

A new distinct position is rejected once the configured count is reached; adding exposure to an already-open instrument does not consume another position slot. Reduce-only exits remain available subject to their existing position and quantity checks. Keep paper mode and live trading disabled.

## Updated paper exit configuration

The current `main` implementation uses a default protective stop of **6%**. It also persists a trailing-profit stop that activates after a 5% favourable move and follows the best observed price at a 2% distance. Configure these with `APP_STOP_LOSS_FRACTION=0.06`, `APP_TRAILING_ACTIVATION_FRACTION=0.05`, and `APP_TRAILING_DISTANCE_FRACTION=0.02`.

Trailing stops are evaluated by the local paper scheduler against observed ticker prices; they are not exchange-hosted conditional orders. Moves between scheduler observations, spreads, gaps, fees and slippage can make actual paper exits worse than the nominal stop. Existing static-only paper exit plans are upgraded additively when the updated application next runs. Surge-label v4 requires the +5% target to occur before the configured initial stop; a candle touching both is treated conservatively as stop-first. Historical entry is approximated by the next completed candle open. The expected-return target replays the gross LONG exit path using the configured initial stop, trailing activation/distance and horizon expiry. Fees and slippage remain a separate live decision check; five-minute OHLC cannot establish sub-five-minute fill prices or exact intrabar ordering.


## 1. Confirm the safety settings

The initial configuration must remain:

- `TRADING_MODE=paper`
- `LIVE_TRADING_ENABLED=false`
- `APP_DASHBOARD_HOST=127.0.0.1`
- `BINANCE_API_KEY=` and `BINANCE_API_SECRET=` left blank

The dashboard is intentionally bound to loopback. Open it from a browser inside the same Ubuntu environment; do not change the host to `0.0.0.0` to make it remotely accessible.

## 2. Update the runtime checkout

This runbook is for operating and validating the application from the integrated `main` branch, not for developing code. For an existing checkout:

```bash
cd /path/to/crypto-ai-trader
git fetch origin
git switch main
git pull --ff-only origin main
git status --short --branch
```

Keep the owner-operated runtime checkout on `main` so the tested application version is unambiguous. For code changes, use the short-lived development-branch workflow in the README: create a task branch from current `main`, merge verified work, then delete the local and remote branch after the merge.

For a new checkout:

```bash
git clone https://github.com/NOMORE-M/crypto-ai-trader.git
cd crypto-ai-trader
git switch main
```

The repository is private, so GitHub authentication must be configured for the owner's account before cloning.

## 3. Create the Python environment

Python 3.11 or newer is required. Python 3.12 is the preferred first local validation target because it was used for the previously reported Australian VMware test.

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Create the local environment file without overwriting an existing one:

```bash
cp -n .env.example .env
```

The application loads `.env` automatically at startup. Review the safety-related values before launching. `APP_MARKET_QUOTE_ASSETS` controls the collection universe (a comma-separated list or `*` for all quotes); `APP_EXCHANGE_ID=*` scans all registered adapters. The paper wallet remains one quote asset only, so markets quoted in other currencies are collected and analysed but cannot place paper orders. `APP_MODEL_TRAINING_MAX_OBSERVATIONS` bounds how many non-candle data points are read per instrument during a training cycle. Set `APP_TIMEFRAME=5m`, `APP_CANDLE_HISTORY_LIMIT=1000`, `APP_HISTORY_BOOTSTRAP_CANDLES=60000`, `APP_MODEL_TRAINING_HISTORY_CANDLE_LIMIT=60000`, `APP_MODEL_TRAINING_MAXIMUM_LOOKBACK=480`, and `APP_MODEL_TRAINING_MAX_EXAMPLES=30000` to use 5-minute model inputs, up to 40 hours of feature lookback, a 208.3-day history target and a 30,000-fit-row ceiling per horizon. Optional public microstructure capture is disabled by default. To enable a bounded watchlist, explicitly set `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED=true` and `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS=BTC/USDT,ETH/USDT` (up to 10 instruments). The continuous `run_forever` runtime then captures public aggregate trades and best-bid/ask updates for those symbols only; it does not start a stream for the full discovered market universe. Set `APP_MODEL_TRAINING_MAX_OBSERVATIONS=60000` for one capture feed or `120000` when flow and depth are both enabled and you need records across the full 60,000-bar 5m training window. Capture starts from the time it is enabled; it does not backfill historical quotes. The first/reconnected partial candle bucket is excluded from flow features until a complete contiguous window is available. To bound memory before labelling, training creates uniformly spaced per-instrument feature snapshots and then keeps only horizon-spaced outcome windows; the sample quota accounts for the configured fit fraction and instrument holdout. The calibration and held-out partitions are not class-balanced, but they come from this bounded chronological sample rather than every candle in the full history. The default horizons start at 15m so the shortest label spans three future bars rather than one. The 60,000-candle target is roughly double the previous 30,000-candle count and, with 5-minute bars, spans about ten times as much calendar history as that old 1-minute target. Check free disk capacity and take a verified backup before allowing the new series to accumulate in SQLite. Existing `.env` files are not modified by `cp -n`, so check and edit these values explicitly:

```bash
grep -E '^(TRADING_MODE|LIVE_TRADING_ENABLED|APP_DASHBOARD_HOST|BINANCE_API_KEY|BINANCE_API_SECRET)=' .env
```

Expected values are paper mode, live trading disabled, loopback dashboard host, and blank API credentials. Do not paste credentials into logs, terminal transcripts, issues or chat.



For a controlled microstructure capture run, keep the watchlist small (one or two liquid symbols initially), leave the live-trading settings unchanged, and check free disk space before starting. The capture writes aggregated observations into the existing market-data SQLite store; it does not create or require another database. The first bucket after connection and any bucket interrupted by a reconnect are dropped rather than persisted, so they cannot overwrite an earlier complete observation. The flow provider returns missing values until its full rolling bucket window is complete. Depth observations are also withheld until the snapshot has been bridged by sequenced diff events; any gap-spanning bucket is excluded. Do not interpret missing coverage as zero trading pressure.

The flow feed is `@aggTrade` plus `@bookTicker`: it supplies aggressive trade direction, traded notional and current best bid/ask, but it is not a level-two book. The separate level-two feed is enabled with `MARKET_DATA_SPOT_DEPTH_CAPTURE_ENABLED=true`, uses the same explicit watchlist and requests REST snapshots of up to 1,000 levels. It buffers `@depth@100ms` events, requires the first event to bridge the snapshot's next update ID and validates every subsequent `U/u` range. A sequence gap or disconnect invalidates the current bucket and forces a fresh snapshot. Only completed buckets marked `depth_sequence_complete=true` are persisted for depth features. Do not treat displayed depth as guaranteed executable liquidity; it can be cancelled before an order arrives.

The capture only runs under the continuous `run_forever` scheduler. After enabling it, verify that rows appear before expecting the optional feature family to enter training. To inspect coverage:
 
```bash
sqlite3 /mnt/archive/crypto-ai-trader/data/market_data.sqlite3 "SELECT dataset, COUNT(*) AS observations, datetime(MIN(observed_at_ms)/1000,'unixepoch') AS first_seen_utc, datetime(MAX(observed_at_ms)/1000,'unixepoch') AS last_seen_utc FROM market_observations WHERE dataset LIKE 'spot_%' GROUP BY dataset;"
```

## 4. Run the local quality checks

From the repository root with the virtual environment active:

```bash
python -m pytest -q
ruff check src tests
mypy src
```

All three commands must pass before starting the continuous runtime.

The optional public Binance check can be run separately from the intended Australian runtime:

```bash
BINANCE_PUBLIC_INTEGRATION=1 python -m pytest -q -m integration tests/test_market_intelligence.py
```

This test uses read-only public market-data endpoints and requires no credentials. If it fails, preserve the exact error and environment details. Do not try to bypass geographic, network or service restrictions with a VPN, proxy or alternate routing.

## 5. Start the paper application

Keep the virtual environment active and run one of the supported entry points:

```bash
crypto-ai-trader
```

or:

```bash
python -m crypto_trader.learning_application
```

Leave this terminal running. The application logs the local dashboard URL after startup. Stop it with Ctrl+C when the test session is complete.

The first launch creates four separate local SQLite stores under `data/`:

- `market_data.sqlite3` — market observations and candles
- `paper_trading.sqlite3` — simulated account, orders, fills and positions
- `application.sqlite3` — cycle history, decisions and runtime issues
- `model_registry.sqlite3` — model candidates and active model versions

Each store performs a bounded startup validation before application writes begin: SQLite must open the database, read its schema metadata, access the schema root page, and have foreign-key enforcement enabled on the connection. This is deliberately not a full scan of every database page, so startup time does not grow linearly with the size of the market-history database. It detects an unreadable database/header/schema but does not certify every table or index page.

The exhaustive `PRAGMA quick_check` and `PRAGMA foreign_key_check` scans remain available through the maintenance command. Run them while the application is stopped, after an unclean shutdown or storage incident, and periodically as an offline health audit:

```bash
python -m crypto_trader.sqlite_maintenance check --data-dir /path/to/actual/runtime/data
```

The backup command and `verify-backup` also perform exhaustive checks on the copied databases. A passing startup check is not a substitute for a full integrity audit; a deeper damaged page may only be detected when read or during the offline audit.

These paths must remain separate. The `data/` directory is git-ignored and must not be committed or deleted during a run.

## 6. Monitor the local dashboard

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) from the same Ubuntu environment. The read-only dashboard refreshes periodically.

The corresponding GET-only status endpoints are:

```bash
curl --show-error --fail --silent --max-time 5 http://127.0.0.1:8765/api/health | python -m json.tool
curl --show-error --fail --silent --max-time 5 http://127.0.0.1:8765/api/cycles | python -m json.tool
curl --show-error --fail --silent --max-time 5 http://127.0.0.1:8765/api/decisions | python -m json.tool
curl --show-error --fail --silent --max-time 5 http://127.0.0.1:8765/api/history-bootstrap | python -m json.tool
curl --show-error --fail --silent --max-time 5 http://127.0.0.1:8765/api/training | python -m json.tool
curl --show-error --fail --silent --max-time 5 http://127.0.0.1:8765/api/models | python -m json.tool
curl --show-error --fail --silent --max-time 5 http://127.0.0.1:8765/api/reconciliation | python -m json.tool
```

Check that:

- `scheduler_running` is `true` while the application is running.
- `trading_mode` is `paper` and `live_trading_enabled` is `false`.
- Cycle timestamps continue advancing.
- The cycle `error_count` is understood and not persistently increasing.
- Historical-bootstrap progress is advancing across the currently active quote-asset universe; failures remain pending for retry.
- Market-data candles are being stored for the selected instruments.
- Training progress is visible through `instruments_processed`, `current_instrument`, `progress_fraction` and per-horizon label counts in `/api/training`.
- Model versions show their real registry states; do not treat a candidate as an active model.
- Paper-ledger reconciliation should report `consistent: true` and an empty `issues` list. Stop the runtime and investigate if it becomes inconsistent or unavailable, regardless of whether an extended soak is underway.

## 7. Understand the expected cold-start behaviour

A new installation with no compatible model remains in safe `NO_TRADE` mode while market collection and paper-position maintenance continue. In the merged PR #91 paper runtime, promoted active models remain first choice; when a horizon has no active model, an eligible calibrated candidate may be used for **experimental paper inference only** after passing the non-execution quality gates. Such a row remains `candidate`, and candidate-backed decisions are audit-tagged. This fallback does not promote the model or change production promotion requirements. Active-model production promotion still requires at least five held-out selected surge signals, 100% point-in-time spread coverage for those signals, and positive mean return after two-sided fees, slippage and spread. The candle-only historical backfill and historical aggTrades do not themselves provide historical bid/ask spread, so production candidates can remain unpromoted until a verified point-in-time spread provider supplies `execution.spread_percent`. Missing spread is unavailable evidence, not a zero-cost assumption. This is a safety feature, not a startup failure.

### Read-only quote data-readiness audit

After the observation indexes are confirmed and the owner has explicitly enabled broad quote capture following disk/backup review, run the following read-only audit against the active market-data directory:

```bash
crypto-ai-trader-sqlite coverage \\
  --data-dir /mnt/archive/crypto-ai-trader/data \\
  --timeframe 5m --include-quote-continuity --include-quote-batch-cadence
```

The quote-universe section uses the latest locally recorded active Binance crypto Spot ticker rows when `market_tickers` exists and reports inventory age, expected instruments, instruments with at least one aligned bucket timestamp and symbols with no aligned bucket. An older database without that table falls back to its historical Spot candle inventory. This local universe is a proxy, not the exact rotating training batch; check ticker age and compare the symbols with the configured quote scope. A numeric aligned bucket timestamp does not validate bid/ask values or prove a quote was available by a selected feature cutoff. Confirm selected-signal spread coverage separately in `/api/training` and `/api/models`. No quote capture is enabled by this command, and it performs no SQLite writes.

The optional `--include-quote-batch-cadence` flag adds a cross-symbol view of broad snapshot batches: stored row counts and distinct instrument counts per `bucket_start_ms`, daily batch totals and batch-size distributions, receive-time spread within each batch, duplicate instrument rows and gaps between successive buckets. It is intended for diagnosing whether missed sampled feature cutoffs coincide with collector interruptions or partial/overfull batches. It remains read-only and does not backfill quotes. Only JSON-integer `bucket_start_ms` values are treated as valid epoch-millisecond bucket keys; fractional or other JSON types remain visible in the invalid-bucket counts rather than being coerced to integers. This matches the collector and feature-provider timestamp contract. The current active-ticker inventory is reported only as a cardinality reference; it is not assumed to be the exact historical universe for every bucket. Batch completeness does not establish quote validity at each model feature cutoff or selected-signal spread coverage.

The runtime progressively backfills the dynamically discovered active universe (including the configured quote set and registered exchanges). The sample `.env.example` now targets 60,000 **closed** five-minute candles per instrument (~208.3 days) and uses six bounded background workers that share the exchange adapter's request pacer. At the full 540-instrument target, that is up to 32.4 million stored candles and about 32,940 1,000-candle kline page requests (61 pages per instrument), before retries and aggregate-trade gap checks; the shared five-request-per-second limit gives a theoretical request-pacing floor of roughly 110 minutes. Actual completion may be longer, and some instruments may exhaust available history below the target. This is a new timeframe-scoped series; existing 1-minute candles and their bootstrap state remain untouched. It requests one extra interval so an in-progress final candle cannot make the closed-candle target short. Existing `.env` files are not overwritten: explicitly set both `APP_TIMEFRAME=5m` and `APP_PREDICTION_HORIZONS=15m,30m,1h,4h,8h,12h,18h,24h` before restarting. The old 1-minute models will not route against 5-minute features, and the timeframe change triggers a new training fingerprint.

Completion has two evidence-based dispositions:

- `target_met`: at least 60,000 completed candles are present in the local database for the requested window, with no missing intervals, duplicates, ordering errors or partial candles.
- `available_history_exhausted`: the public endpoint returned all candles available in the requested history window, but fewer than the target exist. The sequence must still be complete and valid; a short available history is not equivalent to meeting the target and may not provide enough data for training.

A missing candle interval must be classified using exchange evidence; an empty `/api/v3/klines` response by itself does **not** prove that no trading occurred. For Binance Spot, the bootstrap checks the public `/api/v3/aggTrades` endpoint over each aligned missing interval. Only a successful check showing no aggregate trades is accepted as verified inactivity and persisted in the separate `market_inactive_intervals` table. It is not converted into a synthetic OHLCV candle.

When a verified inactive interval fully covers a missing range, the quality report can classify it as the `verified_inactivity` warning and report the corresponding `verified_inactive_candles` count. If aggregate trades are present, or the verification request fails, the gap remains unresolved and blocks completion. Historical feature lookbacks use contiguous real-candle windows; outcome examples whose own forward window crosses a candle gap are excluded, while a gap elsewhere in the instrument's history does not automatically invalidate every otherwise-complete outcome window.

The model feature timestamp is the close time of the latest completed 5-minute candle. The runtime permits a feature age of at most one base candle plus the configured cycle interval (six minutes with the sample 60-second cycle); paper execution and protective exits still require a fresh live ticker under the unchanged five-second gate. Ticker and order-book snapshots observed after that timestamp are excluded from predictive features to preserve point-in-time parity with historical training. The separately fetched live ticker remains available to execution and risk checks for freshness and transaction-cost estimates; it is not silently attached to an earlier model-feature timestamp. The continuous runtime fetches those live decision/execution ticker snapshots with persistence disabled, so SQLite history-page writes cannot delay the quote before the freshness gate; callers that explicitly need a stored ticker can still use the market-data facade's `persist=True` option.

The dashboard's **Historical bootstrap** section and `/api/history-bootstrap` endpoint report the number of instruments in each disposition, the actual closed-candle count for the latest instrument, the first/last candle times, missing intervals and the most recent verified-inactivity count (`last_verified_inactive_candles`, when present). For the new 5m series, 60,000 candles represent about 208 days; 1,000 live candles represent about 3.47 days. Instruments with request failures, unresolved gaps or incomplete pagination remain pending and retry on later cycles. New instruments discovered later are added automatically. Historical pages are committed immediately; after a restart, a quality-valid completed prefix is reused and only its missing tail is fetched. If the stored prefix has unresolved gaps or invalid cadence, the backfill falls back to the original window and the normal quality checks still apply. A versioned audit marker intentionally re-audits instruments previously marked complete by older code; it does not delete or rewrite existing candles. Normal live analysis continues separately with up to 50 instruments per application cycle and up to 1,000 completed candles in the live request window.

The bootstrap remains intentionally paced over many cycles to bound local request load. The owner-reported initial 1-minute bootstrap completed on 12 December 2026: all 540 discovered instruments were accounted for, 526 met the earlier 30,000-candle target, 14 were classified as `available_history_exhausted`, and 0 remained pending. This historical 1-minute completion does not count as 5-minute coverage. The new 5-minute timeframe starts its own bootstrap progress from the instruments' existing 5-minute series, with the 60,000-candle target still to be demonstrated locally. Review the actual closed-candle counts for the 14 short-history instruments and continue monitoring new discoveries and subsequent data quality.

Scheduled training defaults to a 24-hour interval, with a one-hour retry after insufficient history, insufficient labels, training errors or incomplete promotion. In the continuous runtime, training runs in the background and does not block normal market and paper cycles. Each horizon's candidate is calibrated and evaluated independently; a promoted horizon becomes available to the paper cycle immediately, even while remaining horizons are still being trained. Candidates must pass held-out sample-size, prediction-interval, surge Brier and positive Brier-skill gates against a prior measured only on training data. The scheduled split reserves 20% of selected instruments as an unseen-asset test group and excludes them from fitting and calibration; promotion requires at least five training instruments and one unseen test instrument. Probability calibration is measured on the chronological validation partition using equal-frequency-bin expected calibration error; it requires at least five positive and five negative labels and has a default maximum ECE of 0.20. Configure the minimum class count and maximum ECE with `APP_MODEL_MINIMUM_CALIBRATION_CLASS_SAMPLES` and `APP_MODEL_MAXIMUM_CALIBRATION_ECE`. The dashboard exposes training/test instrument counts, calibration ECE and held-out Brier skill. Promotion also requires a minimum of five selected LONG signals with complete point-in-time spread observations and positive estimated net expectancy. Previously active models without the current execution-cost evidence are archived for retraining. On registry startup, any previously active model that lacks instrument provenance or cannot be decoded for audit is automatically archived and must be retrained before it can be used again.

The example scheduled-training batch is 30 instruments per run (`APP_MODEL_TRAINING_MAX_INSTRUMENTS=30`). With the default 20% instrument holdout, this reserves six instruments for unseen-asset testing and leaves 24 for fitting and calibration. This is a broader test sample than a two-instrument holdout, but it is still a limited market sample. Building historical features and labels across 30 instruments and all configured horizons is CPU-intensive on a local PC. The trainer caps feature snapshots and labelled examples before accumulation, records progress after each instrument, and releases per-instrument intermediates before loading the next history. The training task runs in the background. While `/api/training` reports `status: running`, check `instruments_processed`, `current_instrument` and the per-horizon counts to verify that it is advancing; these fields now update during the run rather than remaining at their initial zero values. An uncaught background exception is reported as `status: failed`.



### Start a training run immediately

The normal scheduler observes the configured training interval and retry cooldown. After an interrupted run, the GET /api/training endpoint may still contain a saved status: running summary even though no training coroutine is alive. On the updated runtime, inspect runtime_task_running in that endpoint to distinguish an active task from a stale saved summary.

To start a run without waiting for the retry cooldown, open the dashboard's **Learning** page and select **Run training now**, or run this from the same machine:

```bash
curl --show-error --silent -X POST http://127.0.0.1:8765/api/training/run | python -m json.tool
```

The application scheduler must already be running and APP_MODEL_TRAINING_ENABLED must be true. The endpoint queues work inside that existing application process; do not launch a second app or training process. It returns 202 when queued, 409 if training is already active or disabled, and 503 when the scheduler is unavailable. A manual run bypasses only the time-based training cooldown. It does not bypass historical-data validation, temporal splits, calibration, point-in-time spread coverage, after-cost expectancy or any model-promotion gate. Live trading remains disabled.

The surge-label method is version **5** and the bounded outcome-sampling method is version **5**. Sampling versions 1–4 and surge-label versions 1–4 remain readable for audit, but are incompatible with current model promotion and routing. The v5 labeler uses the next completed candle open as the entry proxy, simulates the gross LONG protective-exit path, records time-to-surge at candle resolution and applies the fail-closed corporate-action window guard. Sampling v5 selects evenly spaced per-instrument feature snapshots, then spaces examples at the horizon rounded up to the next candle close before the chronological split. Direction calibration is recorded separately from surge calibration; do not enable directional mode unless the direction audit passes. Verify a fresh training result explicitly reports `surge_label_version: 5` and `outcome_sampling_method_version: 5`.

The current `main` market-feature definition is version **13**, merged in PR #275. REST snapshot freshness uses the persisted `MarketObservation.observed_at` receive-time envelope, and WebSocket quote timestamps later than their containing observation envelope are rejected. Market-feature definitions v1–v12 remain audit-readable but are ineligible for routing/promotion. The combined source/test tree passed owner VMware validation (599 passed, 1 skipped; 82% coverage). Version 8 introduced stable exchange/market/product/symbol identity matching for historical Spot flow observations, so changed listing filters or inactive listings do not erase otherwise valid point-in-time instrument matches.

Optional Binance Spot depth features were added in version 6 and are captured from `@depth@100ms` diff events and REST snapshots. Depth is feature-eligible only after the first buffered event bridges the snapshot update ID and subsequent `U/u` ranges remain contiguous. A gap or disconnect invalidates the affected timeframe bucket and forces a fresh snapshot before capture resumes. Enable it only with `MARKET_DATA_SPOT_DEPTH_CAPTURE_ENABLED=true` and an explicit small Spot watchlist; it is disabled by default. Verify that `spot_depth` observations have `bucket_complete=true` and `depth_sequence_complete=true`, and keep `APP_MODEL_TRAINING_MAX_OBSERVATIONS` aligned to the history being evaluated (60,000 records for one feed or 120,000 when both flow and depth are enabled across 60,000 bars).

For the next research milestone, the runtime also has an **opt-in grouped feature-ablation study**. It evaluates a baseline with no extra market-feature families, then price structure, Spot flow, Spot depth, volatility and all four groups together. Every trial reuses the same purged chronological fit/validation/test split and reports the 70% threshold, held-out Brier/skill, precision/recall, sample counts and selected-signal gross/estimated after-cost results. These trials are research-only: they are not written to the model registry, cannot be promoted and do not alter paper decisions.

To enable one controlled run, set `APP_MODEL_FEATURE_ABLATION_ENABLED=true` in the local `.env` and leave `APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS=1` initially. This adds up to five extra linear fits for the first eligible horizon in a training cycle, so use it when the PC has sufficient CPU headroom. Restart the application; the changed training fingerprint triggers a new training attempt. Read the completed report from the GET-only `/api/training` endpoint in the `feature_ablation_results` field. Record the horizon, split counts, positive/negative prevalence, metrics and missing spread coverage. Then set the flag back to `false` and restart. The default is disabled. Do not treat a higher metric in a single held-out window as proof of a robust or profitable signal; repeat across horizons, time periods, instruments and regimes before accepting a feature group.

The default configured horizons are 15 minutes, 30 minutes, 1 hour, 4 hours, 8 hours, 12 hours, 18 hours and 24 hours. Fifteen minutes spans three future 5-minute bars; explicitly configuring a 5-minute horizon is possible but labels only one future bar. A one-bar target/stop collision is particularly coarse: the v4 labeler resolves an ambiguous same-candle collision stop-first, so inspect per-horizon positive counts and calibration before assuming the shortest horizon will be promotable. Override them with `APP_PREDICTION_HORIZONS` as a comma-separated list using `m`, `h` or `d` units. The strategy trains an upward-only surge label: a surge is a future candle high at least 5% above the entry price within the horizon. Large downward moves do not count as surges. The current runtime only proposes LONG paper entries when the horizon's calibrated surge probability clears its threshold and expected return covers estimated round-trip costs. Each horizon is promoted independently, and paper trading can begin as soon as one horizon passes calibration and held-out promotion; the other horizons continue training in the background and remain NO_TRADE until ready. The shortest default horizon is 15 minutes and remains sensitive to spread, fees and slippage; it is subject to the same calibration and promotion gates as every longer horizon. Older model artifacts using the bidirectional surge label remain incompatible with the current upward-only strategy. Separately, artifacts using outcome-sampling versions 1–4 remain readable for audit but cannot be promoted or routed under sampling version 5. Do not lower data, calibration, sample-size or risk thresholds just to make the dashboard show a ready model.

Paper account amounts are simulated values only. The sample configuration starts with 10,000 USDT of paper cash and proposes 50 USDT paper orders when all decision and risk gates approve. These values do not represent real funds or expected results.

## 8. Optional extended operational stability observation

A continuous 72-hour observation window is an optional release/stability exercise, not a prerequisite for continued engineering or incremental paper validation. Development, testing and controlled improvements may proceed while the paper runtime continues operating. Use this procedure when prolonged stability evidence is useful for a release or operational review; do not wait for it before addressing model, data-quality or cost-evidence gaps.

At the start and at regular intervals, record:

- UTC timestamp and the current `main` commit (`git rev-parse --short HEAD`)
- whether the scheduler is running
- latest cycle time, status, instruments processed and error count
- the current training status and labelled sample counts for each horizon
- active/candidate model versions
- whether the market database continues to gain completed candles

If the SQLite command-line utility is installed, this query provides a quick candle-coverage snapshot:

```bash
sqlite3 /mnt/archive/crypto-ai-trader/data/market_data.sqlite3 "
SELECT exchange_id, symbol, timeframe, COUNT(*) AS candles,
       datetime(MIN(open_time_ms)/1000, 'unixepoch') AS first_candle_utc,
       datetime(MAX(open_time_ms)/1000, 'unixepoch') AS last_candle_utc
FROM market_candles
GROUP BY exchange_id, symbol, timeframe
ORDER BY candles DESC
LIMIT 20;
"
```

For an initial pass, the important evidence is continuous cycle operation, steadily accumulating valid market history, understandable error handling, intact SQLite stores and accurate paper-only status. Review both bootstrap dispositions: a high `available_history_exhausted` count means the endpoint has no more candles in the requested period, not that every instrument has the 30,000-candle target. Review actual candle counts and missing-interval counts before treating a market as training-eligible. A model promotion is a separate data-quality and evaluation outcome, not a prerequisite for proving that the collector is running.

Do not interpret the number of simulated orders, paper P&L or one successful training run as evidence of future profitability.

## 9. Stop, verify, back up and report

Stop the process with Ctrl+C and wait for the application to exit before creating a coordinated four-store backup. The backup utility uses SQLite's backup API (so WAL content is included), verifies every copied database, and writes a SHA-256 manifest. The destination must be a new directory outside `data/`; use a separate disk or owner-controlled backup location.

Run the checks before and after the backup:

```bash
python -m crypto_trader.sqlite_maintenance check --data-dir /mnt/archive/crypto-ai-trader/data
python -m crypto_trader.sqlite_maintenance backup \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --destination /path/to/separate-disk/crypto-ai-trader-backup-YYYYMMDD-HHMM
python -m crypto_trader.sqlite_maintenance verify-backup \
  --backup-dir /path/to/separate-disk/crypto-ai-trader-backup-YYYYMMDD-HHMM
```

The backup command refuses to overwrite an existing destination. Keep the four databases and `manifest.json` together; they are separate stores and must not be merged or selectively mixed between backup generations. The SQLite backup API gives each database a consistent snapshot, but the four databases are not a single cross-database transaction, which is why the application must be stopped during the coordinated backup.

**Restore procedure:** stop the application; move the current `data/` directory aside rather than deleting it; copy the complete verified backup directory to a new `data/`; run `python -m crypto_trader.sqlite_maintenance check --data-dir /mnt/archive/crypto-ai-trader/data`; only then restart the app. Keep the previous directory until the restored application has been checked. Do not merge databases from different backups.

For a diagnostic handover, provide the UTC time window, commit SHA, Python version, the dashboard endpoint outputs, the SQLite check results, the backup manifest and the candle-coverage query output. Redact machine usernames, tokens, passwords and any private information. Do not upload the database files unless specifically needed and reviewed.

## 10. Current owner-PC validation checkpoint — 16 December 2026

This section supersedes the older 13 December owner-PC snapshot below in prior handover material. Values below are owner-reported or provided in the current project conversation; GitHub cannot inspect the local HDD databases or runtime.

- Git: the owner fast-forwarded `~/GitHubTraderBot` to `main` at `936f71d` after PR #91 merged. Existing untracked files remain preserved: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`.
- Historical data: the owner reports a two-year 5-minute history import complete for 540 USDT instruments, with a read-only inventory exceeding 82 million candle rows. Do not reimport this history as part of routine code updates.
- Last runtime snapshot shared before the PR #91 runtime restart: scheduler running, paper mode, live trading disabled; 50/50 instruments processed per cycle, 400 `NO_TRADE` decisions and zero cycle errors. No post-merge startup, health or reconciliation output has yet been supplied.
- Latest reported training (15 December): `candidate_rejected`, eight horizon candidates registered and zero promoted. Surge/direction calibration passed for 30m, 4h, 8h, 12h and 24h; 15m lacked positive fit support, 1h failed direction ECE and 18h failed surge/direction calibration. 4h/8h/12h/24h had at least five held-out signals, but selected signals had no point-in-time spread coverage and after-cost expectancy was unavailable.
- PR #91 added paper-only fallback to eligible calibrated candidates while preserving active-model priority and production promotion gates. It also records model ID/version/registry status on entry orders and open/closed positions. The additive schema migration runs when the updated application opens the paper ledger; older positions without original provenance remain “Not recorded”.
- Paper fee: the code and sample configuration default to `PAPER_TRADING_FEE_RATE=0.001`, or 0.1% of executed notional per fill. The process environment and local `.env` can override the default; confirm the effective value before launch.
- A 72-hour paper soak has not been reported as started or completed. It is optional and does not block Stage 6 engineering work; the immediate priority is verified post-merge runtime health followed by improved point-in-time spread coverage.

The previously reported live database directory is `/mnt/archive/crypto-ai-trader/data`. Do not move, delete, rebuild or substitute any of the four databases. No historical import should be run again without a separately reviewed data-coverage need.

## 11. Current limitations this runbook does not resolve

- No post-merge `/api/health`, `/api/reconciliation` or model-attribution migration verification has yet been provided for the PR #91 runtime. Confirm those before recording a soak start.
- The latest owner-data training run produced candidates but promoted none. PR #91's candidate fallback is experimental paper inference, not production promotion or evidence of tradable profitability.
- The historical OHLCV and aggTrade history does not provide historical best-bid/ask. Selected paper-candidate signals still lack point-in-time spread coverage, and production promotion must remain blocked until the full spread and positive after-cost evidence gates pass.
- A continuous, separately timestamped 72-hour paper soak has not been reported as started or completed. This is an optional stability exercise, not a blocker for parallel software/data improvements; continue routine runtime and reconciliation monitoring.
- Paper fills use simulator fee/slippage assumptions. They do not establish actual exchange queue position, fill quality or venue execution. The documented 0.1% rate is the configured paper assumption, not a verified Binance account fee tier.
- Binance Spot public market-data connectivity does not validate Binance Australia private account, product availability or order APIs. No live execution gateway is present.

**Live trading remains locked.** No step in this runbook authorises private exchange access, real order placement or a live-mode release.


## Independent protective-exit monitoring

While the scheduler is running, the paper runtime evaluates open protective plans on a separate interval, defaulting to 5 seconds. Set `APP_PROTECTIVE_EXIT_CHECK_INTERVAL_SECONDS` between 1 and 60 to tune the polling frequency. The monitor queries only instruments with open protective plans, shares a lock with the normal application cycle, and does not advance unrelated pending orders. The GET-only `/api/health` endpoint reports whether the monitor is running, its interval, check/error counts and last check time.

This reduces (but does not eliminate) the delay between a price crossing a simulated stop and the paper engine observing it. The monitor still depends on public ticker polling, exchange request limits, network availability and simulated market fills; it is not a venue-hosted stop or a guarantee that the crossed level is the execution price.

Model-opened paper positions also persist a horizon exit at the selected forecast's feature timestamp plus its prediction duration. At expiry, the runtime submits a reduce-only simulated market exit. Existing stop-loss, trailing-stop and take-profit triggers take precedence. Legacy/manual positions without a recorded forecast horizon are not assigned an inferred expiry.


## Corporate-action catalogue readiness — required before historical model training

Issue #149 adds a hard data-quality gate before historical feature generation, live feature generation and outcome labeling. Direct market-module use also defaults to an unconfigured catalogue and fails closed. The default file is `data/corporate_action_catalogue.json`; override it with `APP_CORPORATE_ACTION_CATALOGUE_PATH`.

Read `docs/CORPORATE_ACTION_CATALOGUE.md` and inspect the tracked `docs/corporate_action_catalogue.example.json`. The example is deliberately empty. A missing file or empty coverage set results in fail-closed exclusion, not a clean/no-action assumption.

Before a production owner-data training run:

1. Curate the exact exchange, market type, product type and symbol identities in scope.
2. Record every verified official action with its post-action effective market boundary in UTC, distinct announcement/retrieval/verification timestamps and source URL.
3. Add explicit coverage records only where the relevant official source history is complete for the whole stated interval; keep incomplete or uncertain ranges marked incomplete or absent.
4. Ensure source retrieval/verification times precede catalogue generated_at, valid_until is still in the future, and Binance source URLs use official Binance-owned domains.
5. Review the resulting exclusion summary by instrument, horizon and reason. A high exclusion count or zero eligible examples is a data-quality outcome; do not relax the gate to manufacture a candidate.

Do not infer actions from OHLC price jumps, apply guessed adjustment factors, rewrite candle rows, import data, modify SQLite stores, change model thresholds or use a missing catalogue as implicit approval. This implementation excludes affected windows; it does not adjust prices. Catalogue parsing does not mutate owner data.

Issue #149's corporate-action safeguards are merged. The owner-local production catalogue is still unverified; do not start owner-data retraining until its exact instrument/time coverage has been curated and reviewed from authoritative sources. Keep training disabled, paper mode active and live trading disabled.
