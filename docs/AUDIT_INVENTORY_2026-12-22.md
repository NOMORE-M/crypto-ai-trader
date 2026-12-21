# Repository audit inventory — 22 December 2026

**Initial audited source:** `main` at `525e886b0dcd073f1e4b9399e8afab8f5e2cb9af` (21 December 2026 UTC; historical 53-file snapshot).
**Current main refresh:** `main` at `460b6e31aa71e90b41cc4e074623be19ea30d3a3` (22 December 2026 UTC; 63 tracked files).
**Scope:** the historical complete tree plus the current README and local document references, open GitHub issue/PR state, production call paths, associated tests, and same-day primary-source research.
**Execution boundary:** source and public docs were read, but no repository checkout or VMware runtime was available in this session. No exchange account or credentials were accessed; no order was sent; owner-local databases and the active paper runtime were not read. Regression tests on PRs #275 and #276 are authored but not executed.

## 1. Repository structure and executable path

The historical audited commit contained 53 tracked files: its source/test inventory is preserved in this document. The current `main` tree contains 63 tracked files (20 production Python files, 16 test modules, one dashboard HTML file, and 26 documentation/configuration/workflow files).

| Path | Role and executed responsibility | Audit status / unfinished work |
|---|---|---|
| `src/crypto_trader/foundation.py` | Shared domain types, protocols, configuration, secrets, clocks, logging, SQLite startup/integrity helpers. | Live approval is deliberately locked. No authenticated exchange secret consumer exists yet. |
| `src/crypto_trader/market_intelligence.py` | Market-source contracts/adapter, instrument discovery, public Binance Spot REST/WebSocket data, candle/ticker/book normalization, storage, validation, features and regime context. | Shipped venue is Binance public Spot only. The adapter is read-only; it is not a portable account/order adapter. |
| `src/crypto_trader/ai_prediction_decision.py` | Feature-to-prediction contract, model inference, decision policy, and independent risk gate. | Daily loss gate receives realised P&L only (see risk finding below). No independent authenticated exchange reconciliation exists. |
| `src/crypto_trader/trading_execution.py` | Persistent SQLite paper ledger, idempotent paper orders, fills, accounting, fees/slippage, risk checks, protective exit plans, restart reconciliation and paper halt. | Paper-only. No live gateway, exchange symbol-filter adapter, or DCA portfolio execution controller. |
| `src/crypto_trader/learning_application.py` | Historical feature building/labeling, temporal splits, model training/calibration/evaluation/registry, local orchestration and dashboard HTTP server. | Training/promotion is gated on owner-local corporate-action coverage and complete selected-signal spread evidence. No current valid OOS economic result. |
| `src/crypto_trader/binance_public_data.py` | Public Binance market-data collection helpers. | Public data only; does not implement signed account/trade endpoints. |
| `src/crypto_trader/corporate_actions.py` | Versioned point-in-time corporate-action records and fail-closed coverage assessment. | Checked-in example is intentionally empty. Owner-local production catalogue remains unverified. |
| `src/crypto_trader/dashboard_settings.py` | Validated, non-secret dashboard settings persistence. | Does not provide live exchange authentication. |
| `src/crypto_trader/sqlite_maintenance.py` | SQLite maintenance, backup and integrity operations. | Owner-data maintenance remains deliberately outside this remote audit. |
| `src/crypto_trader/asset_identity.py` | Canonical instrument identity and provenance helpers. | Additional exchange adapters need to preserve complete venue/market/product identity. |
| `src/crypto_trader/cross_venue_features.py` | Cross-venue feature calculations. | Cross-venue research code is not a production execution adapter. |
| `src/crypto_trader/cross_venue_history.py` | Cross-venue historical observations and transformations. | Point-in-time coverage must be demonstrated before any production use. |
| `src/crypto_trader/cross_venue_research.py` | Cross-venue research/analysis. | Research-only; no validated strategy promotion evidence. |
| `src/crypto_trader/dashboard.html` | Local loopback dashboard interface. | Separate open PR #270 adds a Logs view; awaiting the owner's exact-head VMware suite. |
| `tests/` | 14 test modules cover domain, prediction/risk, data/adapter, learning, paper execution, SQLite and research components. | Full suite must be run on exact current PR heads in the owner's VMware environment. |
| `pyproject.toml`, `.env.example`, `.gitignore` | Dependencies, lint/type/test configuration, environment variable examples and secret/data exclusions. | No real API keys are present or required for this work. |
| `.github/workflows/` | Optional quality, public connectivity and merge-history workflows. | Hosted Actions are not a validation source for this repository; README designates VMware as authoritative. |

### Main call/data path

1. `LocalApplicationRuntime` in `learning_application.py` wires the configured market module, feature/model pipeline, paper execution module, SQLite stores, scheduler and loopback dashboard.
2. `BinanceSpotAdapter` in `market_intelligence.py` fetches public Spot instruments, candles, tickers and books; the adapter exposes no authenticated order endpoint.
3. Market data is normalized into common domain objects and persisted locally. Candle quality validation checks series identity, timestamps, ordering, cadence and gaps.
4. `MarketFeatureEngine.calculate` builds point-in-time features at the last candle close. Ticker/book observations newer than that close and observations after that time are excluded from the feature snapshot.
5. `PredictionFeatures.from_analysis` checks analysis/feature/context/quality identity and timestamp consistency before inference. `TradeDecisionEngine` proposes LONG or NO_TRADE for the current Spot path.
6. `IndependentRiskManager.evaluate` checks instrument capability, a fresh executable-side quote for market orders, slippage reserve, notional and exposure limits, daily realised-loss threshold, drawdown and open-position count.
7. `TradingExecutionModule.submit_order` is paper-only: it persists client-order identity, checks the persistent halt, runs the independent risk gate, applies simulated fills/fees/slippage and reconciles the paper ledger. Protective exits are persisted and monitored separately.
8. Learning builds labels from the next candle open (not the already-completed feature close), future-only OHLC paths, and explicit corporate-action coverage. It uses chronological purged splits and a train-only scaler; model calibration uses a validation partition and final metrics use the separate held-out test partition.

## 2. README-linked documentation read

The complete README was read. All local Markdown/document references in it were fetched and inspected: `docs/CHANGE_HISTORY.md`, `docs/CORPORATE_ACTION_CATALOGUE.md`, `docs/LOCAL_PAPER_SOAK_RUNBOOK.md`, `docs/OPERATOR_HANDOFF_2026-12-15.md`, `docs/LOCAL_FIRST_ARCHITECTURE_RESEARCH.md`, `docs/UPWARD_SURGE_FEATURE_RESEARCH.md`, `docs/DIRECTION_FEATURE_RESEARCH.md`, `docs/FEATURE_MODEL_DEEP_ANALYSIS.md`, `docs/multi_strategy_research_specification.md`, and `docs/NEXT_SESSION_HANDOVER.md`. Their current state is summarized below; the linked files remain the detailed operational records.

## 3. Open work and repository direction

- **Open PR #270** — [Add a dedicated dashboard Logs tab](https://github.com/NOMORE-M/crypto-ai-trader/pull/270), branch `feat/dashboard-log-tab-20261222`. The patch adds a bounded in-memory log buffer, read-only `GET /api/logs`, a dashboard severity filter/rendering path using text nodes, and tests. It remains draft/open for exact-head owner VMware validation. This audit did not amend that branch or claim its tests passed.
- **Open issue #94** — [Point-in-time Binance Spot spread snapshots](https://github.com/NOMORE-M/crypto-ai-trader/issues/94). The collector work is present; remaining acceptance depends on owner-local forward continuity/freshness and selected-signal spread coverage, corporate-action catalogue evidence and one later multiplier-1 owner-data evaluation.
- **Latest main code direction:** recent PRs focused on strict market-data and corporate-action eligibility, paper fill/risk quote consistency, persisted protective exits/minimum-notional deferral, restart/ledger reconciliation and graceful dashboard shutdown. The latest merged code change at the audited main SHA was PR #268; PR #270 is an independent UI addition awaiting local validation.
- **No source TODO/FIXME/NotImplemented markers were found in the inspected production paths.** The principal unfinished work is acceptance/data/account capability rather than unimplemented `pass` stubs. Exception classes and guarded exception-handling `pass` statements are not feature stubs.

## 4. Calculation and decision-path audit

### Findings supported by source

| Path | Source evidence | Result |
|---|---|---|
| Candle close / historical feature cutoff | `learning_application.py` filters stored candles to `close_time <= started_at`; `_has_partial_candles` checks exact UTC open alignment and close boundary; market features discard ticker/book/observations later than the last completed candle close. | The inspected live/historical feature path is bounded by completed candles. This is a code-path finding, not proof that every owner database row is valid. |
| Forward labels | `HistoricalOutcomeLabeler._label_validated` requires the feature timestamp to equal a stored candle close, matches anchor close, enters at the next future candle open, checks the forward outcome window and rejects missing/gapped or corporate-action-ineligible windows. | No fill at the just-completed feature close. Intrabar sequence remains unknowable from OHLC; implementation uses adverse-first stop handling. |
| Overlap / split isolation | `TemporalDatasetSplitter.purge_overlapping_outcomes` purges per instrument/timeframe; chronological split applies outcome-end cutoffs/embargo; model trainer asserts validation outcome windows end before first test time. | No random split and no observed train/test forward-label overlap in the inspected path. Multi-fold research also holds out instruments. |
| Scaling / calibration | `LinearModelTrainer.train_candidate` calculates feature means/scales from training rows only; validation/test are transformed by those training statistics. Calibration-fit rows are separated from later validation-audit rows and test rows are separate. | No full-dataset scaler fit observed. This does not eliminate repeated research/model-selection overfit. |
| RSI / ATR | `market_intelligence.py` uses the initial-period mean and Wilder recursive smoothing; ATR true range includes previous close and needs period+1 candles. | Formula structure matches Wilder RSI/ATR definitions. No independent numeric reference-library parity run was performed in this remote audit. |
| Volatility / volume ratio | Realised volatility is population standard deviation of simple close-to-close returns over the prior window; the current volume is compared with a baseline that excludes the current candle. | No look-ahead in these reviewed calculations; these definitions are not evidence of predictive value. |
| Paper fills / P&L | Paper store applies fills atomically; long realised P&L is based on entry/exit prices net of allocated fees; configured fee and slippage are applied separately by the paper matcher. | Paper accounting path exists and is unit-tested in the repository; no exchange production fill realism or full-cycle result is claimed. |

### Daily mark-to-market loss defect and pending fix

- On audited `main`, `src/crypto_trader/ai_prediction_decision.py:722-725` compared the configured daily-loss threshold with `PortfolioRiskSnapshot.daily_realised_pnl` only. The paper store already calculated mark-to-market equity at `trading_execution.py:1387-1423` and refreshed marks in `get_snapshot`, but it did not provide a daily opening-equity baseline.
- This allowed an open position's intraday unrealised loss to reduce total equity without consuming the configured daily-loss budget. The independent all-time drawdown limit was not equivalent to a UTC-day stop.
- **Proposed fix in PR #272, pending exact-head VMware validation:** add a persistent `paper_daily_equity` row keyed by quote asset and UTC date; capture the baseline once from persisted marks before the first new-day ticker refresh; keep it unchanged across subsequent snapshots and restarts; compare current equity minus baseline with the configured daily-loss fraction of that baseline. Missing/non-positive baseline conditions fail closed. Reduce-only exits continue to bypass the opening-risk threshold so positions can be reduced.
- Added tests: `test_independent_risk_manager_rejects_unrealised_daily_loss` reproduces the zero-realised-P&L loss condition; `test_daily_equity_loss_baseline_rolls_over_and_survives_restart` exercises day rollover, persistent baseline and blocked new order; existing reduce-only case now uses a breached equity baseline and verifies an allowed close. The tests have **not** been executed in this session; their expected behavior remains pending VMware output.

### Other audited limitations

1. No platform-neutral exchange gateway exists across candles/tickers/order book, balances/positions, orders, rules, fees, rate limits and normalized errors. The current `BinanceSpotAdapter` is public-data-only; the paper executor implements its own `OrderExecutor` boundary.
2. No authenticated Binance Spot account/order adapter exists. Consequently no startup reconciliation against live balances/orders/positions, signed-request timestamp synchronization, private order idempotency/recovery or exchange-side order-filter preflight is implemented.
3. Paper halt persists and cancels outstanding simulated orders, but there is no live order gateway on which to enforce exchange-side cancel-all/kill-switch semantics.
4. Risk limits include order notional, per-instrument and total exposure fractions, daily realised loss, drawdown, open-position count and market-price age. The daily-loss semantics above are incomplete; the source does not expose the requested complete live risk envelope through a live exchange adapter.
5. The upward-surge label (+5% before an initial -6% stop, as documented in the feature/model analysis) is not a cycle-low detector. It does not prove that entry is near a cycle/local low. Scaled DCA accumulation and scaled exits are not validated as a multi-cycle long-hold strategy.
6. No complete multiple-cycle bear/bull test exists in the supplied June–December 2026 data window. Reliable max drawdown, time-underwater and after-cost DCA results are not available.
7. The owner-local corporate-action catalogue and valid point-in-time bid/ask coverage for every selected held-out signal are missing acceptance inputs. Training/promotion gates correctly remain closed until they exist.
8. The actual Binance account's eligible products/regions and enabled Spot/API permissions are account-specific and were not inspected. Public Australian registration disclosures do not establish this account's permissions.

## 5. Required continuation order

1. Run the full owner VMware command on [PR #273](https://github.com/NOMORE-M/crypto-ai-trader/pull/273), exact branch `feat/platform-independent-spot-exchange-20261222`. Do not merge the code-bearing PR until Ruff, mypy and pytest all complete successfully on its final head.
2. On green, merge PR #273, delete its branch, close draft PRs #270–#272 as superseded and delete those branches. Update this README and handover with the exact tested head and real output.
3. Continue issue #94 using read-only owner data: prove forward quote continuity/freshness and selected-signal spread coverage; verify owner-local corporate-action event and coverage provenance; only then run one multiplier-1 training/evaluation cycle.
4. Report current held-out model metrics and economic returns only from that fresh valid run; use unseen assets and later time windows for replication. No current metric is inferred from historical README snippets.
5. Review the exchange layer's remaining limitations: build a durable `LocalExchangeState` provider, wire account reconciliation into startup, complete dynamic/account-specific filter handling and fee discount attribution, then retest only through mock transport. Keep live calls locked by default.
6. Design/test a Spot-first scaled accumulation and scaled-exit strategy across multiple complete cycles with fee/spread/slippage and max drawdown/time-underwater. Do not add leverage or margin.
7. Do not enable live trading until the owner explicitly authorizes it in chat and all safeguards, account permissions, extended paper results and a small-size deployment checklist are independently accepted.

## 6. Validation boundary

The full repository suite was not run in this remote GitHub-only session: no repository checkout/VMware runtime was available in the execution container. The README's authoritative one-command suite for PR #273 remains:

```bash
ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing
```

Previous successful owner VMware output in the README applies to PR #268's exact tested head `51c52146dcc4dd88a8105838b1c53fabe43ffc23` (Python 3.12.3, Ruff and mypy passed, pytest 581 passed / 1 skipped, 83% coverage). It does not validate PR #273. No new pass/fail count is asserted here.


## 7. Work added after the audited main SHA — combined integration branch

The following changes were implemented after the historical source snapshot audited above and were subsequently merged into current `main` through [PR #273](https://github.com/NOMORE-M/crypto-ai-trader/pull/273), branch `feat/platform-independent-spot-exchange-20261222`. PR #274's typing and SQLite fixes were incorporated before the integration merge. The current-main SHA and later pending changes are recorded in section 8.

### Dashboard Logs feature

- Draft PR #270's feature is carried into the integration branch: thread-safe in-memory `ApplicationLogBufferHandler`, 2,000-record capacity, 4,000-character message cap, read-only loopback `GET /api/logs`, page filter, manual and 10-second refresh, text-only DOM insertion, plus buffer/endpoint/UI tests.
- Buffer resets at process restart; no persistent log file or table is created.

### Daily mark-to-market loss correction

- Draft PR #272 adds persisted `paper_daily_equity` keyed by quote asset and UTC date; the risk gate now applies the daily loss fraction to starting equity and current mark-to-market equity rather than realised P&L alone.
- The first risk snapshot of a UTC day captures the prior persisted marks before refreshing quotes. This is conservative if the process has been idle across midnight: intervening movement is counted in the next observed daily loss. It is not an exact reconstructed midnight valuation.
- Tests added for an unrealised-only drawdown, UTC rollover, restart persistence and reduce-only continuation. All remain unexecuted pending owner VMware.

### Exchange adapter work

- Added `crypto_trader.exchanges.base` with normalized balances, holdings, symbol filters, commission fractions, rate limits, account snapshot, reconciliation report, normalized error categories, and a single market-data/order/account adapter Protocol.
- Added paper and mock adapters. The mock supports client-ID idempotency, order rejection, partial-fill injection, weighted average fill prices, fee recording, free/locked balance updates, cancellation and persistent-in-process halt/resume.
- Added a Binance Spot adapter with public data delegation and isolated private REST routes. It uses injected `SecretValue` credentials, HMAC request signing, server-time offset, per-symbol current filters and fee schedule, account permission checks, order journal, stable client order IDs, query-before-resend for ambiguous outcomes, partial-fill/commission normalization, order cancellation, persisted halt, stale-data rejection and repeated-error halt. Tests use only `httpx.MockTransport`.

### Remaining exchange limits / risks

1. There is no production implementation of `LocalExchangeState`; the Binance adapter's `reconcile()` reports inconsistent until a durable local provider is injected. It is not wired into the application runtime, and `AppSettings` still rejects live mode.
2. Current local filter preflight models `PRICE_FILTER`, `LOT_SIZE`, `MARKET_LOT_SIZE`, `MIN_NOTIONAL` and `NOTIONAL` bounds/market flags. It does not fully model the dynamic `PERCENT_PRICE` / `PERCENT_PRICE_BY_SIDE`, account/order-count and all asset-specific filters. The exchange remains final validator; local checks do not guarantee acceptance.
3. Commission schedule reads standard/tax/special maker/taker rates and actual trade commissions, but does not apply every possible account discount or buyer/seller adjustment. Current account tier/discount remains unverified.
4. No real account permissions, regional product eligibility, private credentials or exchange connectivity were checked. No private API request or order was submitted.
5. No full suite has run on this branch. No model accuracy, after-cost strategy return, max-drawdown or multi-cycle time-underwater metric is newly measured.



## 8. Current repository refresh — 22 December 2026

### Current main and open work

- Current `main` is `460b6e31aa71e90b41cc4e074623be19ea30d3a3`. The recursive Git tree contains 63 tracked blobs. The complete file list is in the source tree recorded in this audit; all 12 local relative links in the root README were resolved against tracked paths.
- PR #273 and the PR #274 follow-up are integrated. The current README's older status text had described PR #273 as pending; that was stale and has been corrected in this branch.
- The only open PRs found on 22 December are [PR #275](https://github.com/NOMORE-M/crypto-ai-trader/pull/275) (branch `audit/issue94-spread-acceptance-20261222`) and [PR #276](https://github.com/NOMORE-M/crypto-ai-trader/pull/276) (branch `fix/binance-spot-startup-reconciliation-20261222`). [Issue #94](https://github.com/NOMORE-M/crypto-ai-trader/issues/94) remains open. Both PRs are draft; PR #276 now contains the combined validation tree at exact head `the combined PR #276 branch tip (the exact commit SHA is recorded in the PR description and VMware command)`, including the changed files from PR #275. One full VMware run is requested against that exact head; if green, merge #275 first then #276.
- The remote also contains three older non-main branches from the earlier integrated work: `docs/2026-12-22-audit-research-inventory`, `feat/dashboard-log-tab-20261222` and `fix/daily-mark-to-market-loss-20261222`. They are not open PR heads. They must be diff-checked against current main before deletion; this session has no GitHub ref-deletion action, so no remote branch was deleted.

### PR #275 — spread receive-time consistency

- In `SpotMicrostructureFeatureProvider`, the old REST quote path selected `quote_observed_at_ms` from the stored JSON payload before considering the enclosing `MarketObservation.observed_at`. A malformed/inconsistent row could therefore pair an old observation envelope with a newer payload timestamp and pass the freshness cutoff. This is a concrete source-path defect; the failing fixture is represented in the PR regression test, but was not run in this session.
- The collector creates REST bookTicker snapshots with a local receive instant and stores it in the observation envelope and a diagnostic payload field. Binance's all-symbol bookTicker response has no per-row exchange event time. The envelope is therefore the authoritative receive time. WebSocket events have a receive time too; a quote event timestamp later than the observation envelope is inconsistent and must be rejected.
- PR #275 changes the provider to use the envelope for REST snapshots, rejects future quote timestamps relative to the observation envelope for stream observations, and bumps the market-feature definition to v13. Compatibility checks and the training fingerprint must prevent v12 artifacts from silently remaining routable.
- Tests added in the PR exercise a stale REST row with a spoofed payload timestamp and a WebSocket quote timestamp beyond its observation receive time. No synthetic historic spreads are created; the two-bar freshness cutoff and positive/correctly ordered bid/ask checks remain.
- Research note: `docs/research/2026-12-22_model_strategy_exchange_audit.md`, read 22 December 2026, reviews official Binance REST data semantics, order API safety, original research on cryptocurrency out-of-sample forecasting, backtest overfitting and proper scoring rules. It does not justify a new cycle-low model or strategy from the evidence currently available.

### PR #276 — Binance Spot startup and exit safety

- Main's `BinanceSpotAdapter._submit_order_locked` previously checked credentials, account Spot permission and filters, but did not require a successful `reconcile()` before the first new order in a process. `LocalExchangeState` was optional; `reconcile()` returned an inconsistent report when it was missing, but order submission did not enforce that report. The application is not wired to the adapter and live mode remains disabled, so this is an adapter-readiness gap, not evidence of live orders.
- The same order path rejected all `reduce_only=True` requests. The paper protective exit builder creates shared reduce-only requests; the independent risk gate limits a long reduction to SELL and a quantity no greater than the existing signed position. Binance Spot does not expose a `reduceOnly` order field, so a safe adapter must implement this semantic locally and send an ordinary Spot SELL.
- PR #276 starts each process un-reconciled; before the first new order it requires the injected local snapshot to match authenticated exchange balances, tracked positions and open orders. It also requires Spot SELLs to carry the reduce-only intent, rejects reduce-only buys for the long-only adapter, verifies positive local position and caps sell quantity at that position, then uses the existing free-base balance, symbol-filter and fee checks. It does not send a `reduceOnly` parameter.
- PR #276 adds `httpx.MockTransport` regressions for missing local startup state, a valid reducing Spot sell, an over-sized reduction, and the ambiguous order timeout/restart route. All are authored only; no Python suite was executed in this session.
- Assumption: the injected `LocalExchangeState` snapshot represents the complete account balance set and tracked Spot positions. This intentionally fails closed if untracked assets/balances exist. A production provider and runtime wiring do not yet exist.

### Current blockers and measurements

- **Candle completion guard:** the low-level Binance `get_ohlcv` normalizer returns kline rows without filtering the currently forming bar. The actual live prediction path filters to `candle.close_time <= clock.now_utc()` before ticker validation and `MarketIntelligenceModule.analyse`; scheduled historical training similarly filters `close_time <= started_at`, and `HistoricalOutcomeLabeler._validate_history` rejects partial candles. Treat raw adapter/`get_candles` output as potentially containing a forming final bar; external callers must apply the closed-candle guard. This is a caller precondition, not a live runtime look-ahead finding.

1. **Local validation:** no local checkout or VMware is available in this session. No new test pass/fail counts, Ruff result, mypy result, runtime test, or benchmark is claimed. The acceptance command remains `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing`; it must run separately on each final PR head in VMware.
2. **Model quality:** no current held-out walk-forward run was possible against owner-local archives. No current directional accuracy, threshold precision/recall, calibration, net PnL after fees/slippage, drawdown or time-underwater number is asserted. The checked-in June–December 2026 interval is not several full market cycles and its holdout has already been inspected.
3. **Strategy:** no measured evidence validates a cycle-low/high classifier, DCA tranche schedule, long holding-period exits or multi-cycle returns. Spot-first remains the design; leverage/futures support is not part of the build.
4. **Live readiness:** no production `LocalExchangeState` implementation or runtime wiring exists. Current code does not fully preflight all dynamic `PERCENT_PRICE` / `PERCENT_PRICE_BY_SIDE`, account order-count, or asset-specific filters; commission discounts/account-specific effective rates remain incomplete. No account region or product permissions were inspected. The user's account eligibility cannot be proven from public docs alone under the no-external-account rule.
5. **Risk limits:** the existing paper risk gate has order-notional and fractional per-instrument/portfolio exposure limits, daily equity loss, drawdown and open-position count. There is no separate absolute base-quantity cap; this remains a stated limitation rather than a fabricated asset-independent quantity setting.
6. **Credentials and live switch:** API keys remain absent from the repository and tests use only synthetic test-only values. Live mode remains disabled in app settings and README; no private account, testnet or order request was used.



### TODO, stub and placeholder scan

A text scan of the current `main` source tree (20 production Python modules) and test tree (16 Python modules) found no production `TODO`, `FIXME`, `XXX` or `NotImplementedError` markers, and no test TODO/FIXME placeholders. The explicit matches are intentional:

- `src/crypto_trader/dashboard_settings.py:341,350`: best-effort `fchmod` / `chmod` permission hardening; unsupported/denied permission changes are ignored after the secure temporary-file write/atomic replace path.
- `src/crypto_trader/learning_application.py:9972,9979,9985,9994,10007`: shutdown awaits background tasks, deliberately consumes task cancellation, and logs a non-cancellation historical bootstrap error before continuing cleanup.
- `src/crypto_trader/market_intelligence.py:1176`: malformed `Retry-After` falls back to configured exponential backoff; `4464`: cancelled/finished async stream iterator is consumed before closing the stream and flushing observations.
- `src/crypto_trader/trading_execution.py:547`: rollback failure is ignored only to re-raise the original transaction exception.
- `tests/test_market_intelligence.py:662,668`: a narrow fake adapter deliberately raises `NotImplementedError` for unused ticker/order-book methods while testing registry capability selection. These are test doubles, not production stubs.

No commented-out executable blocks or unexplained `pass` body were found by this scan. The scan is a marker audit, not proof that every code path is bug-free; the full runtime suite remains pending.
