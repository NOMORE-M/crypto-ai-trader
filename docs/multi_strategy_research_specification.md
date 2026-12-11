# Multi-Strategy Research and Portfolio Evaluation Specification

**Document ID:** MAR-001-RESEARCH-001
**Version:** 0.1 — Draft
**Date:** 10 December 2026
**Owning module:** 05 — LEARNING & APPLICATION
**Related modules:** 02 MARKET INTELLIGENCE, 03 AI PREDICTION & DECISION-MAKING, 04 TRADING & EXECUTION
**Status:** Research specification only; no strategy approved.

---

## 1. Purpose and architecture authority

This specification defines the research and evaluation methodology for developing a dynamically scoped, multi-strategy cryptocurrency trading platform.

It supplements the existing MAR-001 architecture. It does not replace the master README, introduce another roadmap, change module ownership, or authorise implementation outside the agreed architecture.

The five primary production Python modules remain unchanged.

The research objective is to determine:

- Which strategy families are worth investigating.
- Which historical observations and features they require.
- Whether their behaviour persists across instruments and market regimes.
- Whether a portfolio combining them provides useful diversification.
- Whether results survive realistic execution-cost assumptions.
- Whether a strategy meets predefined acceptance gates before paper trading.

A strategy hypothesis is not a trading approval. Historical association, forecast accuracy and profitable portfolio execution are separate questions.

No model training, calibration, production strategy promotion or live trading is authorised by this document.

## 2. Verified research evidence and limitations

### 2.1 Current historical dataset

The owner-side Australian VMware audit established:

- Dynamically discovered Binance Spot universe: 1,390 instruments.
- Distinct base assets: 539.
- Quote assets: 26.
- Local 1h candle records: 5,695,486.
- Historical period: approximately 12 June to 9 December 2026.
- Quote volume, trade count and taker-buy base volume are populated on all stored 1h candles.
- A separate 1m sample contains 10 instruments and 14,400 candles, covering only one day.

The 1m sample is insufficient for broad-market high-frequency strategy validation.

The 180-day dataset is a Binance Spot dataset. It does not establish complete multi-venue global coverage.

### 2.2 Historical label and evaluation foundation

The existing LEARNING & APPLICATION implementation generated:

| Horizon | Historical labels |
|---|---:|
| 1h | 5,658,726 |
| 4h | 5,654,568 |
| 24h | 5,626,848 |
| Total | 16,940,142 |

The labels cover 1,386 eligible instruments across the available Binance Spot universe.

Past-only historical features, future-only outcomes, chronological splits and purged label boundaries are implemented.

The training-only prior baselines and descriptive label-distribution drift audits have also been completed.

These records are not independent experimental observations. Adjacent time periods, assets and overlapping outcome horizons are correlated.

The different surge frequencies across horizons and chronological partitions must be considered when interpreting future results. In particular, 24h surge prevalence increased materially in the final test period.

No production model has been trained, calibrated or promoted.

### 2.3 Initial comparable portfolio research cohort

The first portfolio comparison should use the dynamically discovered USDT-quoted Binance Spot instruments.

The latest readiness report identifies:

- 538 discovered USDT instruments.
- 534 READY_FOR_LABEL_GENERATION instruments.
- 536 complete historical coverage series.
- Four instruments held from label generation: two integrity holds and two insufficient-history/warm-up holds.

The first research cohort is the 534 label-ready instruments.

This is a research cohort, not a permanent hardcoded asset allowlist.

USDT provides a common accounting denomination for the initial experiment. It must not be treated as equivalent to USD or AUD. Other quote currencies must not be combined with USDT without appropriate historical currency conversion and valuation rules.

### 2.4 Point-in-time liquidity evidence

The owner completed a trailing-24-hour quote-volume audit using the 534 label-ready USDT instruments.

The audit covered 4,297 UTC hourly decision timestamps, from 13 June to 9 December 2026, and produced 2,065,109 rolling instrument observations.

All 534 series had 100% coverage of their expected valid rolling windows.

The median number of eligible instruments at different trailing-24h quote-volume thresholds was:

| Trailing 24h quote volume | Median eligible | P10 | P90 | Ever eligible |
|---|---:|---:|---:|---:|
| 100,000 USDT | 435 | 383 | 473 | 527 |
| 250,000 USDT | 331 | 285 | 413 | 516 |
| 500,000 USDT | 240 | 199 | 310 | 505 |
| 1,000,000 USDT | 167 | 136 | 218 | 489 |
| 2,500,000 USDT | 99 | 78 | 135 | 450 |
| 5,000,000 USDT | 65 | 49 | 95 | 404 |
| 10,000,000 USDT | 42 | 29 | 64 | 321 |

The reported minimum of zero at the earliest timestamps reflects initial rolling-window warm-up. It must not be interpreted as a market-wide liquidity collapse.

These thresholds are sensitivity cohorts, not approved trading restrictions.

The initial research must compare all seven levels. It must not choose a permanent threshold based on full-period averages or future results.

Monthly eligibility also varies. The 100,000 USDT threshold had a median of approximately 389 instruments in June and 462 in October. The 1,000,000 USDT threshold had monthly medians ranging approximately from 147 to 196 instruments.

Liquidity eligibility must therefore be dynamic.

## 3. Initial strategy research families

The six following families form the initial research programme.

They are hypotheses to investigate, not approved strategies. Their parameter ranges and selection rules must be frozen before confirmatory evaluation.

### STR-01 — Trend following

**Hypothesis:** sustained directional price behaviour can provide opportunities to participate in continuing trends.

Research inputs:
- Moving averages.
- Multi-period price relationships.
- Trend strength.
- Trend regime.
- ATR and realised volatility.

Investigate:
- Moving-average alignment and crossover conditions.
- Trend confirmation.
- Trend invalidation.
- Trailing exits.
- Maximum holding periods.

The existing SMA 5 / SMA 20 relationship is an available starting point, not an assumed optimal configuration.

### STR-02 — Time-series momentum

**Hypothesis:** recent price persistence may contain information about subsequent directional movement.

Research inputs:
- Past-only returns across multiple horizons.
- Volatility-normalised returns.
- Historical volume.
- Market regime.

Investigate:
- Return persistence.
- Multi-horizon confirmation.
- Momentum deterioration.
- Time-based and signal-based exits.

Distinguish this from STR-06, which ranks instruments against one another.

### STR-03 — Breakout

**Hypothesis:** a completed close above a preceding trading range may identify a new directional opportunity.

Research inputs:
- Historical highs and lows.
- Candle ranges.
- Volume ratios.
- ATR.
- Trend and volatility context.

Investigate:
- Rolling channel breaks.
- Breakout confirmation.
- Volume expansion.
- Failed-breakout exits.
- Volatility-sensitive position sizing.

Rolling breakout boundaries must exclude the current candle when calculating the preceding range.

The earlier `breakout_low_20_pct` association did not remain robust after six-control adjustment. It must not be promoted on the strength of the earlier two-control result.

### STR-04 — Mean reversion

**Hypothesis:** sufficiently large temporary price deviations may subsequently move towards a recent reference level.

Research inputs:
- RSI.
- Moving-average distance.
- ATR.
- Realised volatility.
- Trend regime.

Investigate:
- Deviation from a rolling reference.
- Recovery conditions.
- Maximum adverse excursion.
- Invalidation and time-based exits.

Test separately in sideways, bullish, bearish and volatility regimes.

Do not assume that an oversold RSI condition guarantees a recovery. Avoid treating a strong downward trend as an ordinary mean-reversion opportunity.

### STR-05 — Volatility-adaptive strategy overlay

**Hypothesis:** adapting exposure to changing volatility may improve portfolio risk characteristics.

Research inputs:
- ATR.
- Realised volatility.
- Volatility regime.
- Existing strategy signals.
- Portfolio exposure.

Investigate:
- Volatility-adjusted position sizing.
- Reduced exposure during high-volatility conditions.
- Participation and capacity restrictions.
- Volatility expansion as a possible directional confirmation.

Volatility alone is not a direction signal.

The principal initial purpose of STR-05 is a risk and position-sizing overlay applied to other strategies. Its contribution must be measured against identical underlying signals without that overlay.

Do not count risk reduction as independent directional alpha.

### STR-06 — Cross-asset relative strength

**Hypothesis:** instruments with stronger relative performance within a comparable market cohort may provide useful portfolio allocation opportunities.

Research inputs:
- Trailing returns.
- Relative-strength rankings.
- Volume and liquidity eligibility.
- Volatility.
- Correlation and portfolio exposure.

Investigate:
- Point-in-time cross-sectional rankings.
- Top-ranked instrument selection.
- Periodic rebalancing.
- Concentration limits.
- Turnover and transaction costs.

Use comparable USDT-quoted Spot instruments in the initial experiment.

Ranking must use only observations available at the rebalance timestamp. The cohort must be recalculated dynamically. Use only instruments passing the point-in-time eligibility rules in Section 4 at that rebalance. Because the local data does not provide a complete historical listing, delisting and instrument-status timeline, disclose survivorship limitations and do not present the observed cohort as a complete historical universe.

## 4. Market universe and eligibility rules

### 4.1 Dynamic instrument discovery

The product requirement remains dynamic discovery across supported market-data sources.

The initial research cohort is restricted to Binance Spot USDT because it offers a common quote denomination and substantial historical coverage.

This is not a permanent product-universe restriction.

Never introduce a permanent hardcoded coin allowlist.

Maintain excluded instruments in the universe inventory with explicit reason codes. A temporary data or liquidity exclusion does not remove an instrument from dynamic discovery.

### 4.2 Point-in-time eligibility

At each completed hourly decision timestamp, an instrument must satisfy:

1. Supported Binance Spot instrument.
2. Eligible USDT quote denomination.
3. Valid historical candle sequence.
4. Sufficient feature warm-up.
5. Complete trailing 24-hour quote-volume window.
6. Reason-coded data/readiness acceptance.
7. The specified trailing quote-volume sensitivity threshold.

Eligibility must be recalculated using only observations available at that decision time.

The volume calculation uses the 24 most recent completed 1h candles.

A candle's volume becomes available at its close, not at its open.

A missing candle, invalid volume, incomplete window or data-quality failure must prevent the affected instrument from entering the eligible set until the requirement is satisfied again.

### 4.3 No future-informed liquidity selection

Do not use:
- Full-period average volume to select historical instruments.
- Future trading volume.
- Future listing information.
- Future data quality.
- Final-test outcomes.

The seven volume thresholds in Section 2.4 are sensitivity settings for comparative research only.

### 4.4 Listing and survivorship limitations

The present universe inventory does not provide a complete historical record of exchange listings, delistings and changing instrument status.

Consequently, survivorship and historical-universe bias remain unresolved.

Do not claim the current active Binance Spot universe is a perfectly reconstructed historical universe.

Investigate historical listing/status information before making strong point-in-time universe or long-term profitability claims.

## 5. Feature and data requirements

### 5.1 Existing reusable features

The current MARKET INTELLIGENCE feature engine provides:

- Return over 1 and 3 periods.
- SMA 5 and SMA 20.
- RSI 14.
- ATR 14.
- Realised volatility over 20 periods.
- Volume ratio over 20 periods.
- Optional latest spread and order-book imbalance.

The context engine provides:
- Trend regime.
- Volatility regime.
- Trend strength.
- Context confidence.

These are reusable starting points, not proof of predictive or tradable value.

### 5.2 Additional research calculations

Existing candles can support research-only calculations such as:

- Longer-period momentum.
- Rolling channel highs and lows.
- Candle range percentage.
- Moving-average distance.
- Volatility-normalised returns.
- Relative-strength rankings.
- Volume expansion.
- Correlation and concentration measures.

Do not silently extend `MarketFeatureSet` or `PredictionFeatures`.

Any production feature or shared-contract extension must first be proposed through the appropriate architecture and dependency review.

### 5.3 Missing historical data

The current SQLite database has no stored ticker observations.

Historical bid/ask spreads and historical execution conditions are therefore unavailable from the current dataset.

Other material gaps include:

| Data | Current status |
|---|---|
| Historical OHLCV, 1h | Available |
| Historical quote volume | Available |
| Historical trade counts | Available |
| Historical taker-buy volume | Available |
| Historical 1m coverage | Limited to ten instruments and one day |
| Historical ticker snapshots | No stored observations |
| Historical bid/ask spread | Not available |
| Historical order-book depth | Not available |
| Historical funding rates | Not available |
| Historical open interest | Not available |
| Historical liquidations | Not available |
| Historical fee schedules | Not verified |
| Historical instrument trading filters | Not established as a complete historical dataset |
| Point-in-time listing/delisting history | Incomplete |

Strategies that require missing observations must remain research proposals until appropriate data collection and validation exist.

## 6. Signal timing and execution assumptions

### 6.1 Decision timing

All signal calculations must use completed candles only.

The decision timestamp is the latest completed candle's close time.

No signal may use:
- An unfinished candle.
- Future candle volume.
- Future highs or lows.
- Future instrument eligibility.
- Future indicator values.

### 6.2 Simulated execution

The initial historical simulation should use the open of the immediately following 1h candle after the completed signal candle. This is the next scheduled hourly bar, not the next later bar for which data happens to be available.

If that immediately following candle is missing, invalid or fails point-in-time execution eligibility, expire the signal. Do not carry it forward to a later observed candle or substitute a later price.

There is no same-candle-close execution assumption.

A missing next candle or an unusable execution observation must be handled explicitly rather than replaced with an optimistic price.

For a market-style simulated fill:

- Buy prices receive adverse upward slippage.
- Sell prices receive adverse downward slippage.
- Entry and exit fees are separately accounted for.
- Realised returns include both entry and exit costs.

Do not assume that a passive limit order filled merely because an hourly high or low crossed its limit price.

Where OHLC data cannot identify the actual sequence of intrabar events, use a conservative resolution or classify the simulated event as ambiguous.

### 6.3 Fee assumptions

The historical database does not establish the owner's actual account fee schedule.

Use configurable and documented fee assumptions.

The research programme must include:
- A stated baseline fee scenario.
- Less favourable fee scenarios.
- Maker/taker distinctions only where the simulated order type and fill assumptions justify them.
- Separate fee accounting at entry and exit.

Do not claim that assumed fees are historical observed costs.

### 6.4 Spread and slippage assumptions

No historical bid/ask observations are currently stored.

Use transparent configurable spread/slippage scenarios and clearly identify them as assumptions.

Include adverse-cost sensitivity.

Do not present assumed spread or slippage as reconstructed exchange execution.

### 6.5 Capacity and market impact

Apply order-size participation constraints using historical information available at decision time.

For the initial research, the trailing 24-hour quote volume is the principal observable liquidity input.

Test multiple participation caps and disclose their effect on:
- Eligible portfolio capital.
- Order capacity.
- Turnover.
- Rejected opportunities.
- Strategy performance.

Do not use the next hourly candle's full volume to justify an order supposedly filled at its opening price.

The current hourly dataset cannot establish detailed intrabar market impact or exact partial-fill sequences.

## 7. Portfolio construction

### 7.1 Initial operating assumptions

The initial portfolio research should use:

- USDT accounting.
- Binance Spot instruments.
- LONG-only positions.
- No leverage.
- No borrowing.
- No derivatives.
- Cash-backed position sizing.

Binance Spot does not support the SHORT position capability in the current adapter. A historical SHORT label describes a downward price outcome, not permission to short-sell.

A bearish strategy assessment must therefore result in NO TRADE for a proposed short entry. In this LONG-only Spot experiment, NO TRADE applies to a new entry or an increase in exposure. Management of an existing long position must instead follow a separately specified hold, reduce or exit rule and independent risk controls. An adverse risk-gate decision may require reducing or closing an existing position regardless of the directional signal.

### 7.2 Position sizing comparisons

Evaluate at least:

1. Fixed-notional per-position allocation (a constant quote amount per entry, subject to risk and capacity caps).
2. Equal-weight allocation across concurrent eligible positions (equal shares of the relevant strategy budget).
3. Volatility-adjusted position sizing.
4. Explicit strategy-level allocation budgets.
5. Portfolio-wide exposure constraints applied after instrument exposure is aggregated across strategies.

Do not choose the sizing approach from gross return alone.

A higher return caused by greater exposure or leverage is not automatically an improvement.

### 7.3 Combined strategy portfolios

Evaluate:
- Each strategy independently.
- Combinations of complementary strategies.
- Combined instrument exposure.
- Strategy-level attribution.
- Cash utilisation.
- Concurrent positions.
- Correlation and concentration.
- Turnover and total costs.

Where multiple strategies produce signals for the same instrument, aggregate actual instrument exposure before checking portfolio limits.

Do not allow separate strategy allocations to bypass total instrument or portfolio risk limits.

### 7.4 Independent risk controls

Risk validation must remain separate from prediction, strategy selection and learning.

The portfolio evaluation must consider:
- Maximum order notional.
- Maximum instrument exposure.
- Maximum total exposure.
- Maximum number of open positions.
- Daily loss.
- Maximum drawdown.
- Correlated asset concentration.
- Strategy-specific risk budgets.
- Emergency-stop and trading-pause behaviour.

Existing `IndependentRiskManager` controls are a foundation, not proof that all multi-strategy portfolio controls are already implemented.

Any required contract extensions must be reviewed separately. No strategy or AI component may change its own critical risk limits or approve live trading.

## 8. Evaluation methodology

### 8.1 Individual strategy evaluation

Report results separately for every strategy family and parameter configuration.

Required measures include:

**Performance**
- Net return after fees and simulated execution costs.
- Gross return before costs.
- Maximum drawdown.
- Volatility.
- Sharpe ratio.
- Sortino ratio.
- Calmar ratio.
- Win rate.
- Average win and average loss.
- Profit factor.

**Trading activity**
- Number of trades.
- Turnover.
- Average and maximum holding period.
- Time in market.
- Uninvested cash.
- Average and maximum position size.
- Concurrent open positions.

**Execution and capacity**
- Fees.
- Spread assumptions.
- Slippage assumptions.
- Market-impact assumptions.
- Eligible capital.
- Volume participation.
- Rejected or unfilled orders.

Use caution when annualising performance statistics from this relatively short historical period.

### 8.2 Baselines

Compare each strategy against:
- Holding USDT cash.
- BTC/USDT buy-and-hold, where the sample supports a comparable period.
- A clearly specified passive long-only benchmark using the eligible research cohort.

Benchmark construction must not use future instrument selection.

Before comparison, freeze each benchmark's constituent-selection rule, weighting method, rebalance frequency, cash treatment, entry and exit timing, and transaction-cost assumptions. Apply the same starting capital and documented cost scenarios used for the strategy comparison, accounting for the benchmark's actual turnover. Any benchmark based on the 534 currently label-ready instruments must be identified as a research-panel benchmark. Because historical listing and delisting coverage is incomplete, it must not be described as a fully reconstructed point-in-time historical market benchmark.

### 8.3 Portfolio evaluation

A successful individual signal is not necessarily a successful portfolio strategy.

Measure combined portfolio performance after shared capital, cash, exposure, transaction costs and correlated asset movements are accounted for.

Attribute performance to each strategy and distinguish incremental value from exposure duplication.

Use a consistent marked-to-market total-equity series that accounts for USDT cash, open positions, unrealised and realised PnL, and all fees exactly once. Document the valuation frequency, UTC return aggregation, treatment of missing or stale prices, and treatment of residual cash before confirmatory testing. Report combined-portfolio net return, maximum drawdown, volatility, risk-adjusted performance, gross and net exposure, concentration, cash utilisation, concurrent positions, turnover, transaction costs, capacity constraints and risk-limit breaches. Use consistent valuation and return conventions when comparing standalone strategies with combined portfolios.

### 8.4 Statistical uncertainty

Do not treat individual candles, assets or overlapping labels as independent experiments.

Use joint UTC-date block resampling across instruments to preserve common market shocks and time dependence.

Investigate multiple block lengths, including 3, 7 and 14 days.

Report:
- Point estimates.
- Confidence intervals.
- Coverage.
- Sensitivity to block length.
- Per-instrument variability.
- Regime dependence.

Account for multiple strategy families and parameter comparisons. Do not report only the best-performing configuration while concealing the number of alternatives investigated.

### 8.5 Transaction-cost sensitivity

Every serious strategy candidate must be evaluated under:
- Baseline documented fee and execution assumptions.
- Higher fees.
- Higher slippage.
- More conservative spread.
- Lower participation capacity.
- Combined adverse-cost scenarios.

A candidate that only works under optimistic costs must not advance.

## 9. Walk-forward and holdout policy

### 9.1 Historical sample classification

The June–December 2026 dataset has already been extensively used for historical data, label, feature, validation and research audits.

Treat new strategy discovery results from this dataset as exploratory.

The existing final frozen-threshold holdout is closed.

Its horizon-specific test boundaries are:

- 1h: 12 November 2026, 10:59:59.999 UTC.
- 4h: 12 November 2026, 07:59:59.999 UTC.
- 24h: 11 November 2026, 14:59:59.999 UTC.

Do not reopen that final test, tune parameters against its outcomes, or claim a fresh independent strategy test using previously examined results.

The `range_pct` result remains research-only and was not robustly confirmed.

### 9.2 New strategy development

Use chronological research periods.

- Training data: develop candidate rules and fit permitted parameters.
- Validation data: evaluate predeclared configurations and select candidates under documented criteria.
- Forward test data: evaluate frozen rules without parameter or strategy selection.

Purging and embargo must account for the maximum outcome horizon and the maximum strategy holding period, not only the original label horizon.

### 9.3 Genuine out-of-sample confirmation

Because existing data has already been extensively examined, new confirmatory evidence should be collected after strategy definitions and cost assumptions are frozen.

Future observations must not flow backwards into parameter selection.

No future observation may be treated as independent merely because it belongs to another instrument.

The project must distinguish exploratory historical research, validation, independent forward testing and paper observation.

## 10. Acceptance gates

A strategy must not enter paper trading solely because it produces positive gross historical returns.

The following gates are required:

| Gate | Requirement |
|---|---|
| 1. Data integrity | Sufficient history, valid timestamps and point-in-time eligibility |
| 2. Strategy specification | Entry, exit, sizing and invalidation rules documented and frozen |
| 3. Historical research | Chronological and leakage-aware evaluation |
| 4. Cost robustness | Net performance evaluated under adverse execution assumptions |
| 5. Portfolio validation | Exposure, drawdown and combined-strategy assessment |
| 6. Statistical robustness | Time-block uncertainty and sensitivity reporting |
| 7. Independent review | Methodology and implementation reviewed |
| 8. Paper readiness | Order, fee, reconciliation, monitoring and emergency-stop controls tested |

Numerical acceptance thresholds must be explicitly approved and recorded before confirmatory testing.

Do not invent performance thresholds after inspecting validation or test outcomes.

A strategy can be rejected, retained for further research or approved for a separately controlled paper-trading experiment.

Paper approval does not imply live-trading approval.

## 11. Integration ownership

| Responsibility | MAR-001 module |
|---|---|
| Configuration, shared models and safety contracts | 01 FOUNDATION |
| Instrument discovery, market data, quality and reusable features | 02 MARKET INTELLIGENCE |
| Prediction, decision proposals and independent risk validation | 03 AI PREDICTION & DECISION-MAKING |
| Portfolio state, orders, positions and paper execution | 04 TRADING & EXECUTION |
| Strategy research, historical portfolio evaluation, walk-forward analysis and model evaluation | 05 LEARNING & APPLICATION |

The offline research/backtesting capability belongs in LEARNING & APPLICATION.

Operational paper execution belongs in TRADING & EXECUTION.

This specification does not authorise an additional primary production module.

Do not create duplicate shared contracts.

This document predates the current integrated delivery process. The repository now uses `main` as its only active development branch, and the five primary modules are integrated there. Historical pull-request numbers and draft states are not current implementation instructions. This document remains a research-only specification; it does not authorise strategy approval, additional production modules, live trading, or branch changes.

## 12. Outstanding design decisions

The following numeric settings must be documented before confirmatory portfolio testing:

- Initial paper portfolio capital.
- Baseline fee schedule and its evidence/source.
- Low, baseline and adverse slippage assumptions.
- Spread assumptions.
- Market-volume participation limits.
- Maximum individual position exposure.
- Maximum portfolio exposure.
- Strategy allocation budgets.
- Maximum open positions.
- Daily-loss and drawdown limits.
- Strategy-specific parameter search ranges.
- Minimum evidence requirements for advancement.

These must be defined without using the closed final holdout.

## 13. Explicit exclusions

This specification does not:
- Train or calibrate a production model.
- Promote a production strategy.
- Implement autonomous paper trading.
- Enable live exchange orders.
- Verify Binance Australia private trading APIs.
- Establish complete global multi-venue historical coverage.
- Claim predictive skill or profitability.
- Reopen completed `range_pct` research.
- Authorise additional primary Python modules.

The initial paper-trading observation period, after the system is genuinely ready, remains a separately gated stage. The paper-trading plan must specify and approve its minimum observation period and extension criteria before the experiment begins. The earlier 4–8-week planning range is provisional, not an approved minimum, launch date or performance guarantee.

## 14. Version history

- **v0.1 — 10 December 2026:** Initial research-only specification based on owner-side historical dataset, readiness, label, distribution-drift, feature research and point-in-time USDT liquidity audits. No production implementation or strategy promotion.
