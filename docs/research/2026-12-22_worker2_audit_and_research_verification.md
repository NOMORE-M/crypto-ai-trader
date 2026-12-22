# Worker 2 audit and research verification — 22 December 2026

**Scope:** code paths inspected and limited fixes on branch `w2/code-model-audit-20261222`. This note records source-level findings and research context. It does not claim the VMware tests were run, any new backtest was completed, or the model was improved out of sample.

## 1. Findings fixed in the W2-owned code path

### 1.1 Market-observation identity omitted market/product scope

- **Files:** `src/crypto_trader/market_intelligence.py:2858-2896` and `:2949-2971`.
- **Cause:** the SQLite observation ID included source, dataset, schema, exchange and symbol, but the derived instrument key omitted `market_type` and `product_type`. The instrument-filtered query likewise matched only exchange and symbol. `Instrument` and the persisted `instrument_json` already distinguish these product dimensions.
- **Impact:** same-symbol Spot and Margin/derivative observations using the same source/dataset/external ID could hash to the same primary key and `INSERT OR REPLACE` would overwrite one record. Queries for one product could return another product's observations.
- **Fix:** include exchange, market type, product type and symbol in the hashed instrument scope; filter instrument reads on the two product dimensions as well as exchange and symbol. The existing global-observation inclusion remains unchanged.
- **Regression:** `tests/test_market_intelligence.py:3715` saves same-symbol Spot and Margin observations with identical source/dataset/time/external ID and verifies each query returns only its correct product. The query-plan test at `:3337` now exercises the scope predicates and continues to assert use of the existing observation indexes.
- **Validation:** tests are authored but have not been executed in this GitHub-only session. The pre-fix collision is inferred directly from the previous source identity expression and SQLite primary-key/replace behavior; no runtime failure is claimed.

### 1.2 Ambiguous OHLC sequence could overstate trailing-stop exits

- **Files:** `src/crypto_trader/learning_application.py:815-868`; tests `tests/test_learning_application.py:6705-6750`.
- **Cause:** the simulator raised the trailing stop from a candle's high and then tested the same candle's low against the newly raised stop. OHLC candles do not reveal whether that low occurred before or after the high. Treating the high as first can turn a low-before-high path, where the newly raised stop did not yet exist, into a favourable same-candle trailing fill.
- **Impact:** historical `strategy_realised_return` targets could be overstated in bars where the same candle both reaches the trailing activation/watermark and has a low below the new stop. These labels feed return regression, strategy metrics and promotion evidence; the bias could contaminate model evaluation and thresholds.
- **Fix:** continue checking stops that were active before the candle against its open/low. A watermark observed inside the current candle now updates the trailing stop for the next candle only; the same candle's low is not used to trigger that new stop. Next-candle gap handling continues to fill at the open when it is beyond the stop.
- **Regression:** added an ambiguous single-bar case with open 100, high 110, low 105, close 109, +5% activation and 2% trail. The new expectation is horizon-expiry at 109 rather than an assumed 107.8 trailing fill. Updated the existing two-bar test to assert the next candle's opening gap fills at 98 after a 103.88 trailing level was confirmed by the previous completed bar.
- **Compatibility:** bumped `_OUTCOME_SAMPLING_METHOD_VERSION` from 5 to 6 and extended the artifact schema's accepted version set. Version-5 candidates no longer report calibrated/compatible against the changed outcome-generation semantics and are rejected by current promotion/fallback checks. This is not a model retrain or evidence of better performance.
- **Validation:** tests are authored but have not been executed in this GitHub-only session. No backtest has been run after the label change.

## 2. Calculation audit cross-checks

### Indicators

The market feature engine's RSI implementation uses the first-period simple-average gain/loss seed followed by Wilder recursive smoothing. Its flat-series special case returns neutral 50. ATR uses true range as the maximum of high-low and both previous-close gaps, seeds with a simple mean of the first period of true ranges, then applies Wilder smoothing. The existing test `tests/test_market_intelligence.py:912` pins RSI and ATR against independently calculated Wilder values. This source review did not find a discrepancy in those RSI/ATR formulas.

The realised-volatility feature is a custom population standard deviation of recent simple close-to-close returns; it is not labelled or treated as annualised volatility. Volume ratio compares the current volume with the mean of the preceding window and excludes the current bar from that baseline.

### Feature and label timing

Source inspection found:
- `MarketFeatureEngine.build_historical_analysis` constructs each snapshot from a bounded preceding candle window ending at that snapshot's candle; observations are bisected to that same interval and excluded when their receive timestamp is later than the feature candle close.
- Partial candles and invalid candle series are rejected. A feature window containing missing candle intervals is skipped.
- `HistoricalOutcomeLabeler` requires feature `as_of` to equal a stored candle close, validates the anchor close, and starts the outcome path from the next candle's open rather than granting a fill at the feature close.
- The requested forward outcome must be fully covered, contiguous and pass its candle-quality / corporate-action checks.
- `TemporalDatasetSplitter` keeps one horizon per split, removes overlapping outcome windows, creates chronological train/validation/test periods and can retain disjoint unseen instruments for test.
- `LinearModelTrainer` computes feature means/scales from training rows only. Validation calibration is split chronologically into a fit half and a later audit half, with fitting rows purged when their outcomes reach the audit period. The test partition is not used to choose model temperature.

These are source-level observations, not a fresh whole-suite audit proof. No held-out data was run by this session. The outcome labeler now additionally requires the requested horizon to end exactly on a completed candle close; non-aligned horizon/candle combinations are rejected rather than consuming a whole candle that extends beyond the horizon.

## 3. Research verification (primary sources; read 22 December 2026)

### Bybit V5 Spot kline contract

- **Official source:** https://bybit-exchange.github.io/docs/v5/market/kline
- **Confirmed:** `GET /v5/market/kline`; the `category` selector distinguishes Spot/linear/inverse and defaults to linear if omitted; intervals include numeric minute values and D/W/M; start/end are millisecond timestamps; page limit is 1–1000; returned `list` is reverse-sorted by start time; the close field for an unclosed candle is the last traded price.
- **Code implication:** `BybitSpotHistoryAdapter` explicitly sends `category=spot`, bounds page size to 1000, paginates backward, parses the seven documented row fields and excludes a candle unless its calculated close time is earlier than both the requested end and current UTC time. This audit did not perform an authenticated request; the endpoint is public.

### Forecastability is not the same as profitable entry/exit timing

- **Yae & Tian (2022), Physica A, DOI 10.1016/j.physa.2022.127379:** https://www.sciencedirect.com/science/article/pii/S0378437122002928
  - Their out-of-sample comparison covers daily Bitcoin, Ethereum and Ripple returns. Several familiar in-sample predictors, including trading volume and investor attention, failed their out-of-sample tests; a change in stochastic correlation with stock markets was the only predictor they found with persistent meaningful OOS predictability in their sample. This cautions against assuming that a technically plausible feature will survive time-based holdouts.
- **Deprez & Frömmel (2024), International Review of Economics & Finance, DOI 10.1016/j.iref.2024.05.003:** https://www.sciencedirect.com/science/article/pii/S1059056024003010
  - They evaluate 75,360 simple technical rules, account for transaction costs and multiple testing, then report that selected rule portfolios can outperform Bitcoin buy-and-hold out of sample, especially on risk-return measures. The lesson is not that any individual rule works: broad search, costs, multiple-hypothesis control and OOS selection are essential.
- **Arain & Snudden (first published 17 December 2025; Journal of Forecasting, 2026 issue, DOI 10.1002/for.70077):** https://onlinelibrary.wiley.com/doi/full/10.1002/for.70077
  - Their real-time OOS Bitcoin forecast study (daily bivariate VARs, October 2021–February 2024) finds that mean directional accuracy and mean-squared forecast error alone do not determine trading profitability. They introduce conditional DA tied to movement magnitude and report profit only when accuracy remains stable during large market swings. This supports measuring threshold-specific performance in large moves, not headline directional accuracy alone.
- **Zaremba et al. (2021), International Review of Financial Analysis, DOI 10.1016/j.irfa.2021.101908:** https://www.sciencedirect.com/science/article/pii/S1057521921002349
  - Their cross-section of more than 3,600 cryptoassets reports short-term reversal among less liquid coins but daily momentum among the largest and most tradable coins. This is a warning against transferring broad altcoin reversal findings to liquid BTC/ETH pairs without liquidity/regime segmentation.
- **Bailey, Borwein, López de Prado & Zhu (2017), “The Probability of Backtest Overfitting,” DOI 10.21314/JCF.2016.322:** https://escholarship.org/uc/item/4w1110bb
  - They show why ordinary holdout can be unreliable after repeated strategy selection and propose combinatorially symmetric cross-validation as a PBO diagnostic. This repo's single chronological test split is necessary but does not by itself quantify the overfitting caused by repeated feature/threshold searches.

### Indicator reference implementation

- **TA-Lib RSI reference:** https://github.com/TA-Lib/ta-lib/blob/main/src/ta_func/ta_RSI.c
- **TA-Lib ATR reference:** https://github.com/TA-Lib/ta-lib/blob/main/src/ta_func/ta_ATR.c
- **TA-Lib definitions:** https://github.com/TA-Lib/ta-lib/blob/main/ta_codegen/input/rsi/rsi.md and https://github.com/TA-Lib/ta-lib/blob/main/ta_codegen/input/atr/atr.md
- **Confirmed:** SMA-seeded Wilder smoothing for gains/losses and true range. TA-Lib's current RSI source also gives the zero-total-gain/loss case a neutral 50 result. The existing fixed-value regression test aligns with the project's implementations.

## 4. Results and limitations

- No fresh walk-forward model run, backtest, confidence calibration, strategy return, max drawdown, time-underwater or full-cycle result is claimed.
- No owner-local market database, WAL/SHM, model registry, training settings or corporate-action catalogue was read or changed.
- Issue #94 still blocks a valid new training/evaluation cycle until fresh quote cadence, selected-signal spread coverage and exact-instrument corporate-action eligibility are proven on the owner's data.
- The new regression tests and affected full suite remain pending VMware execution on the final W2 PR head.
- Cross-venue Bybit source review confirms the request/response assumptions above, but this session did not run a live public endpoint test or inspect current Bybit service rate counters beyond the official contract page.


### 1.4 Walk-forward split duplicate guard omitted product identity

- **File:** `src/crypto_trader/learning_application.py:1110-1118` (the `TemporalDatasetSplitter.split` input identity guard; check exact final line numbers after formatting).
- **Cause:** split holdouts and non-overlap purging already use `_instrument_provenance_key` (exchange + market type + product type + symbol), but the duplicate timestamp guard used only exchange + symbol + timeframe + feature time.
- **Impact:** a same-symbol Spot and Margin/derivative row at the same time was treated as a duplicate and caused the whole dataset split to fail, despite the splitter otherwise modelling those as distinct instruments.
- **Fix:** build the duplicate guard from `_instrument_provenance_key(instrument)`, timeframe and feature time, consistent with the rest of the splitter.
- **Regression:** `tests/test_learning_application.py` adds a same-symbol/same-timestamp Spot + Margin split and checks both products remain in the training partition. No changes were made to holdout, chronological boundary or purging logic.
- **Validation:** test authored but not executed in this session. The previous identity tuple directly caused the false duplicate for two product types; no test output is claimed.


### Split identity and after-cost unit checks

- The duplicate-snapshot key in the temporal splitter is now aligned with the full market/product identity already used by its holdout and overlap-purge paths; regression coverage is authored for identical symbol/time across Spot and Margin.
- Source review of `ForecastEvaluator` confirms the current unit conventions: fee rate is a decimal fraction applied on each side; slippage basis points are divided by 10,000 per side; feature spread is stored as a percentage (0.20 means 0.20%) and divided by 100 to obtain a return fraction. Existing test coverage expects 0.5% total cost for 0.1% one-way fee, 5 bps one-way slippage and a 0.20% spread.
- Limitation: the spread comes from the feature-time quote. It is not a reconstructed spread at each future fill/exit time; the current evaluator therefore does not fully model time-varying bid/ask, depth, partial fills or exit spread. Do not describe its net mean as a complete exchange-fill simulation.
