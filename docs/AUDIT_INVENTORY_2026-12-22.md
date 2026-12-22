# Repository audit inventory — 22 December 2026

**Initial audited source:** `main` at `525e886b0dcd073f1e4b9399e8afab8f5e2cb9af` (21 December 2026 UTC; historical 53-file snapshot).
**Current main refresh:** `main` at `df102f4285116461a7f9dfcd83e18210c6c10efc`, after PR #287 and PR #288 merged on 22 December 2026 UTC. The deeper audit sections retain the earlier source snapshot and task-time findings; section 16 records the final merged state and exact-head acceptance.
**Scope:** the historical complete tree plus the current README and local document references, open GitHub issue/PR state, production call paths, associated tests, and same-day primary-source research.
**Execution boundary:** repository source/docs and public references were reviewed remotely; the owner supplied the exact-head VMware validation transcript for PRs #279/#280. No owner-local database, WAL/SHM, active paper runtime, exchange account or credentials were accessed. No live order was sent.

## 1. Repository structure and executable path

The historical audited commit contained 53 tracked files: its source/test inventory is preserved in this document. The current `main` tree contains 73 entries (64 blobs, 9 directories): 20 production Python files, 16 test modules, 18 Markdown files under `docs/`, and 8 root/configuration/workflow blobs. It also contains the dashboard HTML and the two now-merged changes summarized in the post-merge addendum below.

| Path | Role and executed responsibility | Audit status / unfinished work |
|---|---|---|
| `src/crypto_trader/foundation.py` | Shared domain types, protocols, configuration, secrets, clocks, logging, SQLite startup/integrity helpers. | Live approval is deliberately locked. No authenticated exchange secret consumer exists yet. |
| `src/crypto_trader/market_intelligence.py` | Market-source contracts/adapter, instrument discovery, public Binance Spot REST/WebSocket data, candle/ticker/book normalization, storage, validation, features and regime context. | Shipped venue is Binance public Spot only. The adapter is read-only; it is not a portable account/order adapter. |
| `src/crypto_trader/ai_prediction_decision.py` | Feature-to-prediction contract, model inference, decision policy, and independent risk gate. | Positive integer/finite numeric risk configuration rejects booleans explicitly. Paper daily loss and drawdown controls are independently enforced in the execution/risk path. |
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
| `src/crypto_trader/dashboard.html` | Local loopback dashboard interface. | Logs view and validated non-secret paper risk settings are integrated; the dashboard remains loopback-only. |
| `tests/` | 16 test modules cover domain, prediction/risk, data/adapter, learning, paper execution, SQLite and research components. | Exact combined integration head for PRs #279/#280 passed Ruff, strict mypy and pytest in owner VMware. |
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



## 8. Current repository refresh — 22 December 2026 (both audit PRs merged)

### Current main and merged work

- Current `main` after docs-only PR #277 is `8a82a083faa128093d1e37d2f5b24842838b401f`; its recursive Git tree contains 64 tracked blobs. PR #277 changed documentation only and did not modify Python source or tests.
- PR #273 and the PR #274 follow-up are integrated. PR #275 (point-in-time spread receive-time integrity) merged as `aec6cb9ae31fef1793163c42690b20d123ee5166`. PR #276 (Binance Spot startup reconciliation and locally bounded reduce-only SELLs) merged as `27412c9db6a9513c0450901837ccd8470f00f362`.
- Issue #94 remains open. The timestamp code defect is fixed; owner-local spread continuity, selected-signal coverage and corporate-action eligibility remain unresolved.
- Three old non-main branches remain: `docs/2026-12-22-audit-research-inventory`, `feat/dashboard-log-tab-20261222`, and `fix/daily-mark-to-market-loss-20261222`. They are not open PR heads. Tree comparisons show they are stale divergent snapshots (they contain older source/test blobs or omit later-added files), not fast-forward copies of current `main`. They have not been deleted because the available GitHub connector exposes GET-only repository fetches and no delete-ref action; do not assume they are removed.

### PR #275 — spread receive-time consistency (merged)

- The old REST quote path selected `quote_observed_at_ms` from the stored payload before considering the enclosing `MarketObservation.observed_at`. An inconsistent row could pair an old observation envelope with a newer payload timestamp and pass freshness.
- Binance's all-symbol REST bookTicker has no per-row exchange event time. The collector records local receive time in the observation envelope, so that envelope is authoritative. WebSocket quote timestamps later than the bucket's final receive time are rejected.
- PR #275 uses the envelope for REST snapshots, rejects future WebSocket quote timestamps, preserves same-instrument identity/two-bar freshness/positive bid-ask checks, and bumps market-feature compatibility to v13 so v12 artifacts cannot silently remain routable.
- Regression tests cover a stale REST snapshot with a spoofed current payload timestamp and a WebSocket quote timestamp later than its observation envelope. The v13 compatibility regression expects `expected=13, actual=12`.
- Merged as `aec6cb9ae31fef1793163c42690b20d123ee5166`.

### PR #276 — Binance Spot startup and exit safety (merged)

- The original adapter did not require successful `reconcile()` before a first new order in a process; missing local state produced an inconsistent report but did not gate the order. It also rejected all shared `reduce_only=True` requests.
- The adapter now starts un-reconciled. A first new order requires a consistent authenticated snapshot against injected local balances, tracked positions and open orders. Missing state or mismatches block order mutations.
- Spot SELL requests must carry reduce-only intent, reduce-only BUYs are rejected, and the requested sell quantity must not exceed a positive tracked local long position. The adapter sends a normal Spot SELL without a non-existent `reduceOnly` wire parameter.
- Mock HTTP tests cover missing startup state, a valid locally bounded sell, over-selling, and ambiguous-timeout/restart recovery.
- The injected `LocalExchangeState` is assumed to represent the complete account balance set and tracked Spot positions. The production durable local-state provider and app runtime wiring remain absent. The app is still paper-only.

### VMware validation — owner output pasted 22 December 2026

Owner ran the required full command on the combined source/test tree at original commit `3c192a18073cf09f0eb61c015de0d97207676c8f`, Python 3.12.3:

```text
RUFF: All checks passed!
MYPY: Success: no issues found in 20 source files
PYTEST: 599 passed, 1 skipped in 51.01s
RUFF_EXIT=0
MYPY_EXIT=0
PYTEST_EXIT=0
FULL_SUITE=PASS
TOTAL COVERAGE: 82% (12,529 statements; 2,314 missed)
```

The only skipped test is `tests/test_market_intelligence.py:3170`, the optional read-only Binance integration gated by `BINANCE_PUBLIC_INTEGRATION=1`. It was not run; no live/private endpoint or exchange order was used.

After PR #275 merged, PR #276 was rebased onto `aec6cb9ae31fef1793163c42690b20d123ee5166`. The rebased commit `edca479724333c5a1fd8aa93993e8e59438df1b7` retained the identical tested Git tree SHA `e5da3d910dd1b061002778d9c1a104a98f63118c`. A subsequent documentation checkpoint changed README/audit/history blobs only; a Git tree comparison confirmed all 37 Python source/test files are unchanged from the validated tree. PR #276 then merged as `27412c9db6a9513c0450901837ccd8470f00f362`.

### Remaining limitations and measurements

- **Candle completion:** low-level Binance `get_ohlcv` may return a forming final kline. The live prediction path filters to `candle.close_time <= clock.now_utc()`; scheduled training filters to its as-of time; the outcome labeler rejects partial candles. External callers must also apply the close-time guard.
- **Model quality:** no new held-out walk-forward evaluation was run. No new directional accuracy, threshold precision/recall, calibration, after-cost PnL, drawdown or time-underwater metrics are claimed. The June–December 2026 sample is not multiple full cycles and its holdout has already been examined.
- **Accumulation strategy:** no measured validation of cycle-low/high detection, DCA tranches, multi-tranche exits or multi-cycle outcomes. Spot-first; no leverage/futures.
- **Live readiness:** no production `LocalExchangeState` implementation or runtime wiring. Dynamic `PERCENT_PRICE` / `PERCENT_PRICE_BY_SIDE`, account order-count and asset-specific filters are not fully preflighted; fee discounts/effective account rates and absolute quantity limits remain incomplete. Account region and product permissions were not checked.
- **Credentials and live switch:** no real credentials were used; live mode remains disabled; no account login, testnet or order request was made.
- **Research:** `docs/research/2026-12-22_model_strategy_exchange_audit.md` records official Spot API, model-evaluation and Australian product eligibility sources. `docs/research/2026-12-22_binance_spot_order_safety.md` records the Spot order safety review and its VMware result.

### TODO, stub and placeholder scan

A text scan of the current `main` source tree (20 production Python modules) and test tree (16 Python modules) found no production `TODO`, `FIXME`, `XXX` or `NotImplementedError` markers, and no test TODO/FIXME placeholders. The explicit matches are intentional:

- `src/crypto_trader/dashboard_settings.py:341,350`: best-effort `fchmod` / `chmod` permission hardening.
- `src/crypto_trader/learning_application.py:9972,9979,9985,9994,10007`: task cancellation and shutdown cleanup.
- `src/crypto_trader/market_intelligence.py:1176,4464`: malformed `Retry-After` fallback and async stream cancellation cleanup.
- `src/crypto_trader/trading_execution.py:547`: rollback failure is ignored only to re-raise the original transaction exception.
- `tests/test_market_intelligence.py:662,668`: deliberately unsupported methods on a fake test adapter used for capability selection; not production stubs.

No commented-out executable blocks or unexplained `pass` bodies were found by this scan. A marker scan does not prove every path bug-free. The historical owner VMware pass recorded earlier in the README applies to the pre-PR-#279/#280 source/test tree only; the new changes still require exact-head validation.

## 9. PR #279 source audit — malformed fractional bucket timestamp (22 December 2026)

**Audited branch:** `feat/quote-snapshot-batch-cadence-audit-20261222`, original head `f22a1c7bf71bce8a9e493cedcc21a5652a3754f9`; the corrected head is recorded on PR #279.

- **Finding:** `src/crypto_trader/sqlite_maintenance.py` originally accepted `json_type(...)` values `integer` and `real`, then applied `CAST(json_extract(...) AS INTEGER)` in both the new batch-cadence query (around lines 504–507) and the existing quote-continuity query (around lines 1271–1274). SQLite truncates a fractional REAL millisecond timestamp instead of rejecting it.
- **Reproduction:** the exact SQLite expression returned `json_type='real'`, cast value `1700000000000`, and an integer-bucket alignment result for JSON `{"bucket_start_ms":1700000000000.5}`. The source collector computes integer bucket starts; the market-feature provider's `_integer` contract accepts only `int` or numeric string, not float. The diagnostic therefore could call malformed rows valid even though the production feature path ignores the same value.
- **Impact:** incorrect quote-continuity and batch-cadence coverage counts only. This diagnostic is read-only and is not a model feature or order input; no trading decision, fill or account state was changed.
- **Fix:** both SQL expressions now require `json_type(...) = 'integer'` and read the integer without a lossy cast. Fractional JSON numbers and other non-integer types stay in the invalid-bucket counts.
- **Regression:** `tests/test_sqlite_maintenance.py::test_market_data_coverage_reports_quote_batch_cadence_read_only` now inserts a fractional bucket timestamp and asserts both quote-continuity and batch-cadence reports classify it as invalid. The fixture still checks database bytes, size and mtime for read-only behavior.
- **Validation boundary:** the SQLite reproduction was run in this session. The updated pytest, Ruff and mypy checks were not run here because this session has no local repository checkout/VMware runtime. Exact-head full-suite owner validation is required before merge. No model/strategy change, training run, account access or exchange request occurred.

## 10. Paper risk-limit configuration audit — 22 December 2026

**Finding type:** missing operator configuration, not a defective risk calculation.

- **Cause:** `TradingExecutionModule.__init__` constructed the fallback `RiskLimits` with numeric literals (maximum order notional 1,000; per-instrument exposure 0.25; portfolio exposure 0.60; daily loss 0.05; peak drawdown 0.15). The constructor allowed a Python caller to inject `RiskLimits`, but `PaperExecutionConfig.from_env` and the dashboard's editable settings catalog did not expose those limits.
- **Impact:** an owner changing `.env` or dashboard Settings could change fee/slippage and open-position count but could not review or adjust the other hard risk values without changing code. This made the operator-facing configuration incomplete even though the independent risk manager enforced those default values.
- **Fix:** add the five numeric risk controls as validated `PaperExecutionConfig` fields, parse matching environment variables, expose them in the non-secret dashboard settings catalog, and pass the config values into the default `RiskLimits`. Programmatically injected `RiskLimits` continues to take precedence. Existing default values are unchanged.
- **Definitions:** maximum order notional is quote-asset notional per risk-increasing order; per-instrument and total exposure fractions are marked notional divided by equity; daily loss is measured against persisted UTC-day opening equity; drawdown is measured from peak equity. All fractions must be finite and in `(0, 1]`; max order notional must be finite and positive. Reduce-only order quantity rules remain separate and protective exits are not blocked by entry loss thresholds.
- **Regression coverage added:** explicit environment parsing and defaults; configuration reaches `IndependentRiskManager`; invalid order-notional and fraction values are rejected. The existing dashboard catalog test compares all non-secret `.env.example` keys with editable setting definitions and therefore covers the five new entries.
- **Boundary:** this config is the current paper engine only. It does not connect the isolated Binance Spot adapter to the scheduler, prove account-specific live-risk controls, or add a separate absolute base-quantity cap. The exact-head full VMware suite has not yet run; see the PR's validation requirement. No live account or order was accessed.
## 11. Additional risk configuration type-coercion defect — 22 December 2026

**Finding:** Python's `bool` type is a subclass of `int`. The shared `RiskLimits` validator originally checked only `maximum_open_positions < 1`, so `True` was accepted as a one-position limit. Its numeric maximum-price-age validation likewise accepted `True` as one second. `PaperExecutionConfig` had equivalent gaps for boolean ticker-age and order-expiry values.

- **Impact:** invalid typed configuration could be silently interpreted as a valid restrictive value. It did not bypass or weaken a risk maximum, but it hid a type/configuration error and made the validation contract inconsistent with the stricter paper open-position check.
- **Fix:** explicitly require a non-boolean integer for the open-position count and order-expiry seconds, and a non-boolean finite positive int/float for maximum market-price age and the paper ticker-age setting.
- **Regression:** added tests asserting that `RiskLimits(maximum_open_positions=True)`, `RiskLimits(maximum_market_price_age_seconds=True)`, `PaperExecutionConfig(maximum_ticker_age_seconds=True)` and `PaperExecutionConfig(order_expiry_seconds=True)` raise `ValueError`.
- **Validation:** these new tests and the combined suite have not been run locally; exact-head VMware validation remains required.
## 12. Current tracked tree and continuation inventory — PRs #279/#280 (22 December 2026)

**Repository structure:** the current `main` recursive tree has 73 path entries: 64 blobs and 9 directories. The blobs include 20 production Python files, 16 Python test modules, 19 files under `docs/` (including research notes and the example JSON catalogue), and 8 root/configuration/workflow files. The active integration branch adds no new packages; it changes the existing SQLite diagnostic and paper risk-configuration paths.

| Path | Executing responsibility | Current unfinished work |
|---|---|---|
| `src/crypto_trader/foundation.py` | Shared domain objects, protocols, clocks, settings, secrets, logging and SQLite integrity. | Live mode remains locked; no live approval flag is exposed through dashboard settings. |
| `src/crypto_trader/market_intelligence.py` | Public market-data interface, Binance Spot market feed, storage, candle validation, point-in-time features, quote and order-book normalization. | Owner-local quote continuity and selected-signal spread evidence are still not accepted; exact account permissions are not established. |
| `src/crypto_trader/binance_public_data.py` | Public Binance REST/WebSocket market collection. | Public market-data client is not the application order gateway. |
| `src/crypto_trader/ai_prediction_decision.py` | Prediction/decision policy and independent `RiskLimits`/`IndependentRiskManager`. | PR #280 now rejects bool-as-int/float config values and exposes default paper risk controls; absolute per-asset quantity limit for future live integration is not implemented. |
| `src/crypto_trader/trading_execution.py` | Durable paper order/fill/position ledger, fees/slippage, protective exits, risk gates, reconciliation and persistent halt. | Paper only; no production `LocalExchangeState` or connection from the scheduler to live order execution; no measured DCA/long-hold cycle strategy. |
| `src/crypto_trader/learning_application.py` | Local runtime, scheduling, training/evaluation/registry, labels, dashboard endpoints and app orchestration. | Training gates await owner corporate-action catalogue and selected-signal spread evidence; no fresh valid OOS economics. |
| `src/crypto_trader/exchanges/base.py` | Platform-neutral exchange contracts and normalized types/errors. | Interface exists; strategy/runtime is not routed through it for live orders. |
| `src/crypto_trader/exchanges/paper.py` and `src/crypto_trader/exchanges/mock.py` | Paper and deterministic test adapters. | Continue to validate through unit tests; no account-dependent tests are run here. |
| `src/crypto_trader/exchanges/binance/spot.py` | Isolated authenticated Spot account/order adapter, signing, metadata/filter and fee lookups, journal, idempotency, reconciliation gate, cancellation and halt. | Requires a real durable `LocalExchangeState` provider and application wiring. Dynamic/account-specific filters, all fee discounts and absolute quantity caps remain incomplete; no account request was made. |
| `src/crypto_trader/corporate_actions.py` | Versioned point-in-time corporate-action eligibility and fail-closed window assessment. | Checked-in example is empty; owner-specific exact-instrument catalogue coverage is not remotely verifiable. |
| `src/crypto_trader/sqlite_maintenance.py` | Read-only coverage, integrity, query-plan and maintenance diagnostics. | PR #279 adds broad quote-batch cadence; it is not yet validated on the final combined head or run against the owner's active database. |
| `src/crypto_trader/dashboard_settings.py` and `src/crypto_trader/dashboard.html` | Validated non-secret settings persistence and loopback UI. | New paper risk settings appear in the catalog; live/secret values remain locked. |
| `src/crypto_trader/asset_identity.py`, `cross_venue_features.py`, `cross_venue_history.py`, `cross_venue_research.py` | Canonical instrument identity and cross-venue research/feature calculations. | Research paths are not production order adapters; only retain them with point-in-time validation. |
| `tests/test_ai_prediction_decision.py`, `tests/test_trading_execution.py` | Independent risk and paper execution regression tests. | PR #280 adds settings parsing, flow, invalid-range and bool-coercion tests; full suite is pending VMware. |
| `tests/test_sqlite_maintenance.py` | Read-only maintenance/coverage regression tests. | PR #279 tests invalid-only series, fractional buckets, cadence metrics and unchanged fixture DB; full suite is pending VMware. |
| `tests/test_binance_spot_adapter.py`, `tests/test_exchange_adapters.py` | Mock-transport and mock/paper exchange contract tests. | No account keys, testnet or private authenticated request may be used in this validation run. |
| `tests/test_learning_application.py`, `tests/test_market_intelligence.py`, `tests/test_corporate_actions.py`, `tests/test_cross_venue_*.py`, `tests/test_asset_identity.py`, `tests/test_historical_aggtrade_features.py`, `tests/test_binance_public_data.py`, `tests/test_platform.py`, `tests/test_sqlite_startup_integrity.py` | Runtime, point-in-time data, labels, training, research, public market collection, settings and storage regression coverage. | Owner data gates and OOS evaluation require local data and later distinct test windows. |
| `.env.example`, `pyproject.toml`, `.gitignore` | Safe non-secret defaults, dependencies, test/lint/type policy and local exclusions. | New paper risk defaults are environment-configurable; private credentials stay blank. |

## Current 22 December post-merge addendum

- **Current `main`:** PR #286 is the latest code-bearing merge, merged at 2026-12-22 02:09:42 UTC as `8183f98c8d0eac97a1ccc1b912e1344a828ff524`. Documentation-only PRs #281–#285 preceded it; PRs #279 and #280 remain the preceding code-bearing paper diagnostics/risk-limit changes.
- **PR #279:** merged as `ccfd74713bda7a3edc3d4803751068d8c8903d37`. Adds read-only batch-cadence/receive-time/gap reporting and strict JSON-integer bucket timestamp handling.
- **PR #280:** merged as `ec307f8b3ca442da8f332d747eafe5023efea4aa`. Exposes existing paper risk limits to validated environment/dashboard configuration and prevents bool-as-int/float coercion.
- **PR #286:** merged as `8183f98c8d0eac97a1ccc1b912e1344a828ff524`; exact owner-tested head `6e87642a97e59e44081d9e028c796c34678e0830`. Adds side-aware fee components and conservative undiscounted BUY funds preflight.
- **Latest owner VMware validation (Python 3.12.3, exact tested PR #286 head):** Ruff all checks passed; mypy no issues in 20 source files; pytest **602 passed, 1 skipped, 0 failed in 43.12s**; coverage **82%** (12,643 statements; 2,312 missed). The optional read-only Binance public integration test was skipped because `BINANCE_PUBLIC_INTEGRATION=1` was not enabled.
- The owner-supplied VMware output is the acceptance evidence. Hosted Actions results with no executed-step detail are not used as test evidence.
- **Issue #94 remains open.** Remaining work is owner-local quote continuity/freshness, selected-signal spread validity at each held-out feature cutoff, and exhaustive exact-instrument corporate-action eligibility. The #279 batch report remains diagnostic, not proof that these gates pass.
- **Model/strategy:** no new chronological walk-forward OOS metrics, entry-threshold precision/recall, confidence calibration, after-cost PnL, max drawdown, time-underwater, full-cycle bear/bull test, local-low/high detector, or DCA tranche results were measured. The checked-in 2026 sample is not multiple complete cycles and its holdout has been examined.
- **Live readiness:** Spot only; no Margin/Futures path. No live order was sent. The adapter is isolated and not runtime-wired; production durable local state, application wiring, BNB-discount/multi-asset commission handling, an absolute base-quantity cap and account/region permission confirmation remain outstanding. Draft PR #287 proposes the dynamic/account-specific filter work, but its final reconciled head is not yet VMware-validated.
- **Branch hygiene:** PR #286's task branch was automatically deleted after merge. PRs #287 and #288 remain open; older non-main snapshots and the owner's rescue branch are preserved for separate review.


### Owner-local quote continuity and batch-cadence audit — 22 December 2026

The owner ran the merged read-only coverage diagnostic against the configured active market-data directory. The report was generated at **2026-12-21T23:26:35.653913Z**, spans **2026-12-16T05:45:00Z–2026-12-21T23:25:00Z**, and reports 543 quote series.

- **Cadence:** 1,166 aligned five-minute batches from 1,653 possible slots; 487 unobserved slots; 70.5384% interval coverage; 230 inter-batch gaps; longest gap 535 minutes / 106 missing slots (20 Dec 16:40 UTC to 21 Dec 01:35 UTC).
- **Daily batches:** 178 (16 Dec), 238 (17 Dec), 237 (18 Dec), 246 (19 Dec), 154 (20 Dec), 113 (21 Dec).
- **Batch sizes:** 1,102 batches had 542 distinct instruments; 64 had 543. Sixty batches had a second receive-time row set (48 with 1,084 observations, 12 with 1,086). Invalid bucket rows, unaligned batches and unaligned rows were zero.
- **Universe proxy:** 540/540 instruments in the latest local active-ticker reference had at least one aligned bucket. The ticker entries were 846,361–850,342 seconds old at report generation (~9.8 days). All observed batches had 542 or 543 instruments, above the reference count of 540. The report explicitly labels the ticker inventory as a cardinality reference, not the exact historical rotating universe.
- **Per-series continuity:** the report's continuity records show 1,166 distinct snapshot buckets, 487 unobserved intervals and 60 duplicate interval rows. Missing stored quote buckets may reflect collector interruption, invalid/duplicate input or absence of a valid two-sided quote; they do not prove missing trades or an exchange outage. The report excludes leading/trailing intervals outside the measured endpoints.
- **Evidence limit:** the report is read-only and does not validate bid/ask payload values, selected feature-cutoff freshness, selected-signal spread coverage, after-cost economics or corporate-action eligibility. `training_window_scope_included=false`. The database and all four expected SQLite stores existed at the confirmed configured path; no database/WAL/SHM/catalogue/settings changes were reported.

### Next action — inspect the existing application without starting training

If the existing loopback application is already running, collect GET-only status from `/api/quote-capture`, `/api/training`, `/api/models` and `/api/settings`. Do not restart the app solely for this diagnostic. Compare all-held-out-row spread coverage against selected-signal coverage and after-cost availability for the newest compatible model records. Read the active `APP_CORPORATE_ACTION_CATALOGUE_PATH`; for a relative path, resolve it against the running application's working directory and inspect metadata/coverage without editing the file.

```bash
for endpoint in quote-capture training models settings; do
  echo "===== GET /api/$endpoint ====="
  curl --show-error --fail --silent --max-time 5 "http://127.0.0.1:8765/api/$endpoint" | python -m json.tool
done
```

Keep `APP_MODEL_TRAINING_ENABLED=false`. Do not call POST `/api/training/run`, backfill, train, promote or modify the owner database/WAL/SHM, catalogue, settings, registry or paper ledger. Live trading remains disabled.

## 2026-12-22 addendum — Binance commission calculation defect (PR #286 merged)

- **Files:** `src/crypto_trader/exchanges/base.py` (`FeeSchedule`); `src/crypto_trader/exchanges/binance/spot.py` (`get_fee_schedule`, BUY quote-balance precheck, commission-component summation); `tests/test_binance_spot_adapter.py` (mocked commission response regression).
- **Cause:** the Binance account-commission response has separate `maker`, `taker`, `buyer` and `seller` components in `standardCommission`, `taxCommission` and `specialCommission`. The former parser summed only maker/taker. The BUY funds precheck also used only the taker total.
- **Impact:** side-specific fee estimates and BUY quote-funds preflight could be understated when buyer/seller components are non-zero.
- **Fix:** merged PR #286 adds buyer/seller fractions and side-aware maker/taker methods; the BUY precheck uses taker + buyer. The optional BNB discount is deliberately not applied.
- **Validation:** exact PR head `6e87642a97e59e44081d9e028c796c34678e0830`, Python 3.12.3: Ruff passed, mypy clean in 20 source files, pytest **602 passed, 1 skipped, 0 failed in 43.12s**, total coverage 82%. No authenticated account, API key, testnet or live order was used.
- **Remaining fee limitation:** `OrderResult` still supports one commission asset per order. A fill sequence charging fees in multiple assets is not faithfully represented by that shape and needs a separate normalized multi-fee change before live use.

## 13. Draft PR #287 — Binance dynamic and account-specific Spot filters (22 December 2026)

- **Branch / PR:** `fix/binance-dynamic-spot-filters-20261222`, [draft PR #287](https://github.com/NOMORE-M/crypto-ai-trader/pull/287). This branch incorporates the already merged PR #286 side-aware fee change. After the initial VMware run found one Ruff import-order issue (mypy/pytest were not reached), the import order was corrected in commit `28f090e0a6e08b67038219f8ccee58490f643d3f`.
- **Files:** `src/crypto_trader/exchanges/base.py` extends `SymbolRules` with dynamic price-band, order-count, average-price-window, maximum-position and account-asset-limit fields; `src/crypto_trader/exchanges/binance/spot.py` parses public and account filters, obtains reference/average price data, counts normal and Spot TWAP/VP orders, and batches symbol metadata resolution; `tests/test_binance_spot_adapter.py` adds HTTP-mock regressions for filters, account overrides, order parsing, malformed responses and request behavior.
- **Dynamic reference:** a fresh non-null `/api/v3/referencePrice` is preferred. A null/never-set reference falls back only to the supported zero-minute ticker or five-minute `/api/v3/avgPrice` windows. Stale, malformed, unsupported or internally inconsistent values fail closed.
- **Account limits:** `/api/v3/myFilters` symbol filters overlay public `exchangeInfo`; the adapter checks symbol/exchange normal open-order caps, includes normal and TWAP/VP outstanding BUY remainder in `MAX_POSITION`, and applies `MAX_ASSET` to base quantity or limit-order quote notional. Quote-asset `MAX_ASSET` blocks MARKET orders because eventual quote notional is unknown.
- **TWAP/VP order-count assumption:** these separate Spot Algo order rows are included conservatively in the normal symbol/exchange counters and pending-BUY position estimate. Binance documentation explicitly includes normal and algo orders in `MAX_NUM_ORDERS`, but it defines the `MAX_NUM_ALGO_ORDERS` types as stop/take-profit; the public contract does not expressly explain whether separate TWAP/VP SAPI orders enter the general order counters. Record this as a conservative fail-closed assumption with potential false-positive rejection, not as a verified exchange rule.
- **Order resolution:** all-symbol `/api/v3/openOrders` is resolved through a 60-second cached `exchangeInfo` metadata map when an order is not already tracked. Unknown or malformed rows are not silently ignored. Spot TWAP/VP orders are read separately through signed `/sapi/v1/algo/spot/openOrders`; malformed responses fail closed.
- **Research basis:** Binance-maintained `filters.md`, Spot REST reference, and Binance connector Algo SDK are linked in `docs/research/2026-12-22_binance_spot_order_safety.md`. Documented request weights total 141 for the baseline filter preflight, 143 with reference price, and 145 if a five-minute average fallback is also required, excluding other adapter requests; this is unsuitable for high-frequency use.
- **Limitations:** the implementation supports only current MARKET/LIMIT order types and fallback windows of zero or five minutes. It does not establish account permissions/region, provide production application wiring or durable state, or resolve the existing live-readiness gaps.
- **Validation:** the initial exact-head VMware attempt stopped at Ruff with an import-order error in `tests/test_binance_spot_adapter.py`; `mypy` and `pytest` were not reached. The import order was fixed in commit `28f090e0a6e08b67038219f8ccee58490f643d3f`. A complete rerun remains pending; no passing result is claimed for PR #287. No account, API key, testnet or live order was used.



## 15. Draft PR #288 — protective-exit deferred quote-basis audit defect (22 December 2026)

- **Files:** `src/crypto_trader/trading_execution.py` (post-cancellation quote failure in `TradingExecutionModule.process_protective_exits`, around line 3328); `tests/test_trading_execution.py` (two-instrument regression).
- **Cause:** after a protective trigger and cancellation, a fresh ticker fetch can raise. The exception handler previously used the local `ticker` variable from the previous iteration of the per-instrument plan loop. With multiple open plans, this could be another instrument's quote.
- **Impact:** the failure path sends no order, but can persist the wrong quote-basis label in the paper trade journal. This corrupts execution audit metadata, not PnL or a fill.
- **Test-first reproduction:** the branch history places `test_deferred_exit_does_not_reuse_another_instruments_quote_basis` in a test-only commit before the fix. Against the old source, the other instrument's ticker has no bid, so the stale-variable handler selects `last_trade_after_slippage`; the test expects `executable_quote_unavailable`. This expected failure is confirmed by source/test inspection, not by execution in this environment.
- **Fix:** store `executable_quote_unavailable` and `executable_price=None`; never infer an executable basis from a stale local ticker.
- **Validation:** combined PR #287 + #288 exact-head VMware quality run pending. No Ruff, mypy or pytest pass is claimed for either draft.
- **PR state:** [PR #288](https://github.com/NOMORE-M/crypto-ai-trader/pull/288) is stacked on [PR #287](https://github.com/NOMORE-M/crypto-ai-trader/pull/287) for one combined test run; merge #287 first and #288 second only after green.


### PR #287 — resilience regression follow-up (22 December 2026)

- New HTTP-mock tests cover Retry-After backoff for a 429 GET and an automatic persistent halt after repeated 503 read errors.
- The latter asserts that a later order submission is rejected before any order POST. No live account, key or network access is involved.
- These tests are included in the combined PR #288 head and are not yet executed.

## 16. Final acceptance and merge status — PR #287 / PR #288 (22 December 2026)

- **Current main:** `df102f4285116461a7f9dfcd83e18210c6c10efc`.
- **PR #287:** merged 2026-12-22 03:30:08 UTC as normal merge commit `b3864ee9808140a85dcb59501072146177e18000`.
- **PR #288:** merged 2026-12-22 03:31:00 UTC as normal merge commit `df102f4285116461a7f9dfcd83e18210c6c10efc`. Exact tested head before merge: `5f51d78790af3f84f753bdc68b6df8227acb6380`; PR #287's merge is an ancestor.
- **Owner VMware result on that exact combined head (Python 3.12.3):** Ruff passed; mypy reported no issues in 20 source files; pytest **620 passed, 1 skipped, 0 failed in 42.68s**; coverage **82%** (12,936 statements; 2,330 missed). The sole skip was the optional read-only Binance public integration test at `tests/test_market_intelligence.py:3170`, requiring `BINANCE_PUBLIC_INTEGRATION=1`.
- **Merged findings:** the Binance Spot filter work adds dynamic price references and account filters/limits, with conservative TWAP/VP order estimates; the deferred protective-exit correction prevents cross-instrument stale ticker metadata from being written as an executable price basis when a fresh post-cancellation quote fails. The branch also contains typed filter parsing, metadata-variable renaming and corrected test fixture data.
- **Limitations:** TWAP/VP inclusion in general order-count/pending-position estimates is not a confirmed Binance mapping and can cause false positives. The adapter is not runtime wired and lacks a production durable state provider; account/region permissions, BNB eligibility and multi-asset fill-fee support remain unverified/incomplete.
- **Operational boundary:** no authenticated account, credentials, testnet or live order was used; no owner-local DB, paper ledger, settings or model artifacts were read or changed. Keep paper mode and live trading disabled. Older entries in sections 13 and 15 record the earlier draft/pending stages and are superseded for current status by this final acceptance section.


## Worker 2 follow-up audit — 22 December 2026

### Reproduced-by-test design and corrected in W2 branch (runtime execution pending)

1. **SQLite market-observation identity omitted market/product scope**
   - Files: `src/crypto_trader/market_intelligence.py:2858-2896` and `:2949-2971`.
   - Root cause: the observation hash used exchange + symbol but not `market_type`/`product_type`; `INSERT OR REPLACE` can overwrite an otherwise identical Spot/Margin row. The instrument-filtered SELECT also lacked the two scope filters.
   - Fix in `w2/code-model-audit-20261222`: include the full instrument scope in the hashed ID; enforce market/product scope in the SQL query while preserving global observations.
   - Regression: `tests/test_market_intelligence.py:3715`, same timestamp/source/dataset/external ID across Spot and Margin, asserting distinct round trips. Query-plan test `:3337` updated to retain index expectations.
   - Runtime status: unexecuted in this session. The old-code failure is inferred from its key expression + replace semantics; no failing output is claimed.

2. **Trailing-stop OHLC sequencing could overstate strategy exit labels**
   - File: `src/crypto_trader/learning_application.py:815-868`.
   - Root cause: the high of a candle raised the trailing stop, then the same candle's low was allowed to trigger the new stop. OHLC does not establish whether the low predated the high; an ambiguous low-before-high path therefore received a favourable high-before-low fill.
   - Fix: validate only stops active before the candle; apply a new trailing watermark after bar completion, for the next candle. Next-candle opening gaps still fill at the open.
   - Regression: `tests/test_learning_application.py:6705` updates the two-bar gap case; `:6733` adds a one-bar ambiguous high/low case. Same-bar original-stop priority remains covered at `:6768`.
   - Compatibility: `_OUTCOME_SAMPLING_METHOD_VERSION` bumped from 5 to 6; version-5 artifacts are no longer calibration-compatible with the changed outcome semantics. Current versioned model candidates would require a new, gated training run; no training was run.
   - Runtime status: unexecuted in this session. No before/after backtest statistics are claimed.

### Audit checks without a new defect claim

- RSI and ATR implementations follow Wilder's seed-and-smoothing form; existing fixed-value regression at `tests/test_market_intelligence.py:912` asserts reference values. Current TA-Lib reference source also uses neutral RSI 50 when total gain and loss are both zero.
- Historical features use bounded past-only candle slices and observation timestamps no later than the candle close. Outcome labels use the next candle open and reject incomplete/missing/invalid forward windows. Train/test partitions are chronological and forward outcome windows are purged; feature standardization is fit on training rows only. These are source-review findings, not new runtime test evidence.
- The dated primary-source cross-check, limitations and exact research takeaways are recorded in [`docs/research/2026-12-22_worker2_audit_and_research_verification.md`](research/2026-12-22_worker2_audit_and_research_verification.md).

### Not measured in this session

- No new directional accuracy, threshold precision/recall, calibration, net PnL, maximum drawdown, time-underwater or full-cycle accumulation result.
- No model training or data backfill. Issue #94 remains an owner-data acceptance blocker: freshness/cadence, selected-held-out-signal spreads and exact-instrument corporate-action completeness must be established before fresh training.
- The W2 regression tests and full quality suite remain pending the final-head VMware run.



### 1.3 Forward horizon could include a candle that closes after the target time

- **Files:** `src/crypto_trader/learning_application.py:869-914` (label selection) and `:7215-7221` (runtime horizon validation).
- **Cause:** the labeler selected the first candle with `close_time >= feature_as_of + horizon` and used that entire candle's high, low and close. Runtime config parsed arbitrary minute/hour/day horizons but did not require them to end on the base candle boundary.
- **Impact:** for a 1-minute horizon on 5-minute candles, the selected 5-minute candle extends almost four minutes beyond the target. Its later high/low could change surge, stop or return labels using information unavailable at the requested horizon.
- **Fix:** the labeler now requires an exact candle close at the target timestamp and raises `IncompleteOutcomeWindowError` when the target falls inside a candle. `ApplicationRuntimeConfig` also rejects any configured prediction horizon that is not an exact multiple of the candle interval.
- **Regression:** `tests/test_learning_application.py:6776` supplies a 1-minute horizon on 5-minute OHLC and requires rejection; the runtime config test at `:6128` rejects a 1m horizon with a 5m timeframe.
- **Compatibility:** this outcome-label semantic change is covered by `_OUTCOME_SAMPLING_METHOD_VERSION = 6` (same version bump as the conservative trailing-stop correction); version-5 artifacts are incompatible.
- **Validation:** test authored but not executed in this session; no failing or passing test output is claimed.


### 1.4 Walk-forward split duplicate guard omitted product identity

- **File:** `src/crypto_trader/learning_application.py:1110-1118` (the `TemporalDatasetSplitter.split` input identity guard; check exact final line numbers after formatting).
- **Cause:** split holdouts and non-overlap purging already use `_instrument_provenance_key` (exchange + market type + product type + symbol), but the duplicate timestamp guard used only exchange + symbol + timeframe + feature time.
- **Impact:** a same-symbol Spot and Margin/derivative row at the same time was treated as a duplicate and caused the whole dataset split to fail, despite the splitter otherwise modelling those as distinct instruments.
- **Fix:** build the duplicate guard from `_instrument_provenance_key(instrument)`, timeframe and feature time, consistent with the rest of the splitter.
- **Regression:** `tests/test_learning_application.py` adds a same-symbol/same-timestamp Spot + Margin split and checks both products remain in the training partition. No changes were made to holdout, chronological boundary or purging logic.
- **Validation:** test authored but not executed in this session. The previous identity tuple directly caused the false duplicate for two product types; no test output is claimed.

## Corporate-action evidence update — bStocks multiplier and Spot candle timeline (23 December 2026)

The owner completed a bounded read-only BNB Chain event/state review on 22 December for SNDKB, SNXXB and CYPHB. Exact contract addresses were matched from the current Binance type-3 crosswalk. The log scan covered each contract from its deployment block through 140,814,149 using 768 contiguous ranges; six logs decoded, with zero duplicates or malformed logs. Historical eth_call boundary checks verified 1→8, 1→0.125 and 1→0.1 state transitions exactly at each 01:00 UTC bStocks eligibility snapshot; the contracts were already at the new multiplier at the subsequent issuer adjustment times (02:59, 09:23 and 04:29 UTC).

The owner then completed six read-only public Binance 5m kline requests. The last pre-suspension candle closes were 747.36 (SNDKB), 2.02 (SNXXB) and 1.18 (CYPHB). The first returned post-resumption 5m candle for each pair opens at exactly 14:30:00 UTC: 2026-11-20 (SNDKB), 2026-12-08 (SNXXB) and 2026-12-11 (CYPHB). These observed opens establish the Spot candle price-basis effective_at boundary for these three reviewed events. The first resumed candle opens were 88.00, 16.80 and 11.80 respectively; comparison with previous close × theoretical price factor differs by −5.80%, +3.96% and 0.00%, a sanity check rather than an exact split-factor validation. Detailed OHLC, trade counts, event blocks, transaction IDs, report hashes and scope limits are in [the research note](research/2026-12-22_bstocks_split_onchain_timeline.md).

No code or tests changed. No owner-local catalogue, market/application DB, WAL/SHM, manifest, settings, registry, model or paper ledger was modified. No training/backfill/promotion/live order occurred. This positive-event audit does not prove coverage completeness, address migration history or absence of other bStocks/ordinary crypto Spot corporate actions.


The [Binance bStocks FAQ](https://www.binance.com/en/support/faq/detail/f0c03cd6509a4085b4cce1636f16be38), read 23 December 2026, lists dividends, splits, reverse splits, mergers, tender offers, rights offerings, warrants, spin-offs, delistings, ETF distributions, liquidations and similar corporate actions. It also permits different issuer processing methods, including multiplier changes, reinvestment, sale of property, cash-in-lieu, adjustment and suspension. The three-contract multiplier scan is positive-event evidence only; it cannot assert that all bStocks corporate actions emit a multiplier event or that no other action applies.


## Owner VMware validation for W2 bStocks audit / W1 provider protocol — 23 December 2026

The owner no-merge helper tested exact heads #292 `af705374bb2c90c0c2d11a1c5e314a8cf55fdcd8` and #298 `5ee4ab276b1b85e3941a2c14d4ecb61873b6cc06` on Python 3.12.3. Both passed Ruff, mypy (21 source files), pytest 652 passed / 1 skipped / 0 failed, and 82% coverage. The only skip was the optional read-only Binance public integration. This result is recorded in `docs/coordination/vm_results/2026-12-23-w2-bstocks-pr298-no-merge.md`. Cleanup was dry-run; no branches were deleted. PR #292 is ready for its guarded merge-mode rerun. PR #298 is still W1-owned; it must be synchronized and retested after #292 changes main.
