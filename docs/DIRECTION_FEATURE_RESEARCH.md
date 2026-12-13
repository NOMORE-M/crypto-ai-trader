# Direction Feature Research — LONG / SHORT Intelligence

**Document ID:** MAR-001-RSCH-010  
**Architecture ownership:** Section 10 — LONG / SHORT Decision Engine  
**Related sections:** 07 Data Quality & Feature Engineering; 08 Market Regime & Context; 09 Surge Prediction; 11 Independent Risk Management; 15 AI Training & Model Registry  
**Research cut-off:** 10 December 2026  
**Status:** Research specification; candidate features and hypotheses are not production-approved trading signals.

---

## 1. Executive summary

The objective is to identify combinations of information that help predict the distribution and direction of future cryptocurrency returns, then decide whether a LONG, SHORT, or NO TRADE action has positive expected value after realistic costs and risk constraints.

The system must not be a fixed indicator-counting strategy. It must test whether a feature contains incremental information, whether interactions improve out-of-sample prediction, whether the relationship is stable across assets and market regimes, and whether any predictive improvement survives execution costs.

The research universe is deliberately broad. There is no arbitrary cap on the number of candidate features or the size of the return movement the model may estimate. This does **not** mean every feature should run continuously or enter production. Candidate features must be discovered, measured, tested, ranked and selectively enabled. Runtime computation must remain resource-aware.

### Main recommendations

1. Build a multi-family feature universe covering price, volume/trade flow, order books, derivatives, volatility/regimes, cross-market relationships, on-chain data, options, news/sentiment, token supply, calendar/events, and market integrity/data quality.
2. Use specialised feature experts as a research and model-organisation pattern, not as a requirement to create more production scripts. The five-primary-script repository rule remains unchanged.
3. Combine expert outputs through a calibrated meta-model or other validated combination method that can adapt to asset, horizon, data quality and market regime.
4. Predict a return distribution and directional probabilities at multiple horizons, not merely a fixed percentage target.
5. Treat NO TRADE as an action/abstention decision, distinct from the observed market outcome.
6. Require expected net value after commissions, spread, slippage, market impact, funding/borrow costs and other applicable costs.
7. Enforce point-in-time data integrity, purged chronological validation, walk-forward evaluation, model-selection-bias controls and independent risk approval.
8. Start with directly observable exchange data. Add costly or delayed external sources only when their incremental value has been demonstrated.
9. Training, calibration, feature selection and model promotion belong to Section 15 — LEARNING & APPLICATION. Section 10 consumes approved, versioned models and makes inference-time decisions.
10. Nothing in this document authorises live trading. Paper trading remains the only execution mode until the owner approves a separately reviewed live release.

## 2. Architecture boundaries and responsibilities

The separation below is mandatory to avoid duplicated logic and circular dependencies.

| Section | Responsibility | Must not do |
|---|---|---|
| 04–06 MARKET INTELLIGENCE | Collect, normalise, timestamp and persist source observations; manage exchange/source capabilities | Make a trading decision or submit orders |
| 07 Data Quality & Feature Engineering | Calculate reusable, deterministic, point-in-time features and quality metadata | Train or promote predictive models |
| 08 Market Regime & Context | Estimate market state, volatility/liquidity context and cross-market context | Force LONG or SHORT |
| 09 Surge Prediction | Estimate the probability, magnitude distribution and timing of material price movements | Assume a surge direction implies a trade |
| 10 LONG / SHORT Decision | Consume approved model forecasts, evaluate direction, costs, uncertainty and opportunity quality; return LONG, SHORT or NO TRADE proposal | Train/promote models, bypass risk, or submit orders |
| 11 Independent Risk Management | Independently approve/reject proposed risk exposure and enforce hard limits | Depend on model confidence as a substitute for risk controls |
| 12–14 TRADING & EXECUTION | Turn risk-approved proposals into paper orders; live gateway remains locked | Let the model approve live trading |
| 15 LEARNING & APPLICATION | Train, validate, calibrate, compare, version and promote candidate models | Promote models without acceptance evidence |

The five-primary-script rule remains in force. All production implementation for Section 10 belongs in **src/crypto_trader/ai_prediction_decision.py**. Do not create one Python script per feature family or model expert. Supporting research documents, tests and configuration remain permitted and must be listed in the root README.

## 3. Evidence review and interpretation

The following studies inform the design. Their results are evidence about particular samples, markets, venues, periods and methods—not proof that a feature will work in our system.

### 3.1 Crypto microstructure signals are real but may be too weak after costs

Pindza (2026), *Microstructure alpha: hierarchical learning and cross-asset transfer in cryptocurrency markets*, evaluates more than three million minute-level observations from six major cryptocurrencies on Binance spot and perpetual futures. The paper reports stable selection of microstructure features, with range-based spread proxies and realised volatility among the more robust. It also reports severe gradient-boosting overfit under leakage controls and no strategy surviving realistic exchange fees. Models transferred more successfully between spot and futures for the same asset than between different cryptocurrencies.

**Design implication:** collect microstructure features and use them to understand market quality and short-horizon direction, but treat cost survival and asset-specific validation as decisive. Do not assume a BTC model generalises to every altcoin.

Source: https://doi.org/10.3389/fbloc.2026.1811716

### 3.2 World order flow and cross-market flow are candidate predictive information

Anastasopoulos et al. (2026), *Order flow and cryptocurrency returns*, report that international order flows denominated in multiple major currencies explain and predict cryptocurrency cross-sectional returns, with nonlinear machine-learning forecasts showing economic value in their study.

**Design implication:** investigate market-wide and cross-venue flow where suitable data is available. Do not equate this study's currency-denominated world order flow with a simple Binance taker-buy/sell ratio; those are different measurements.

Source: https://doi.org/10.1016/j.finmar.2026.101047

### 3.3 Liquidity changes the relationship between momentum and reversal

Zaremba et al. (2021) examine more than 3,600 cryptoassets and report that short-term return reversal is prominent across many less-liquid assets, while the most liquid and tradeable coins exhibit daily momentum.

**Design implication:** include liquidity as a conditioning variable. Avoid a universal rule that momentum always continues or that a recent rise always reverses.

Source: https://doi.org/10.1016/j.irfa.2021.101908

Wen et al. (2022) report both intraday momentum and reversal in major cryptocurrencies, with behaviour affected by price jumps, FOMC announcements, liquidity and the COVID-19 period.

**Design implication:** regime, event and liquidity context must condition the interpretation of price features.

Source: https://doi.org/10.1016/j.najef.2022.101733

### 3.4 Lagged returns of other cryptocurrencies may carry information

Guo et al. (2024), using Binance data, report cross-cryptocurrency return predictability and identify lagged returns of other coins as useful predictors. Their work uses adaptive LASSO and principal-component analysis and reports a long-short portfolio result after transaction costs in its sample.

**Design implication:** build point-in-time cross-asset features, BTC/ETH context, breadth, correlation and lagged-return relationships. Re-estimate relationships over time; do not hardcode BTC as a permanent leader for all assets and regimes.

Source: https://doi.org/10.1016/j.jedc.2024.104863

### 3.5 Market inefficiency appears state-dependent

Barak (2026), *State-Dependent Market (In)Efficiency in Cryptocurrency Markets*, studies an adaptive meta-learning framework across 50 major cryptocurrencies, integrating on-chain information, Directional Change-derived trend asymmetries, strategy meta-information and market statistics. The paper reports stronger out-of-sample results for its adaptive strategy than static benchmarks.

**Design implication:** regime-aware feature selection and model combination are worth testing. The reported performance is study-specific and must be independently replicated; it is not a return expectation for this project.

Source: https://doi.org/10.1002/fut.70148

### 3.6 Options information may predict volatility better than direction

Wang, Rao and Zhuo (2026), *Do hourly Bitcoin options forecast risk beyond a HAR benchmark?*, report that hourly ATM implied volatility improves short-horizon realised-volatility forecasts in their Deribit sample. They do not find robust return-direction predictability from the tested options signals.

**Design implication:** initially use options data for volatility, tail-risk and positioning context. Do not treat put/call ratios, skew or implied volatility as standalone LONG/SHORT signals.

Source: https://doi.org/10.1016/j.frl.2026.110853

### 3.7 Order-flow imbalance has a strong microstructure rationale, but crypto validation is required

Cont, Kukanov and Stoikov (2014) find that, in their equity order-book data, short-interval price changes are related to order-flow imbalance, with impact depending on market depth.

**Design implication:** investigate OFI, depth-weighted imbalance and liquidity-normalised price impact. This is foundational equity microstructure evidence, not direct proof of identical predictive strength in cryptocurrency markets. Validate on our target venue and instrument.

Source: https://doi.org/10.1093/jjfinec/nbt003

### 3.8 Multiple testing makes feature discovery dangerous

Bailey et al. (2017) propose a framework for estimating Probability of Backtest Overfitting using combinatorially symmetric cross-validation. Bailey and López de Prado (2014) propose the Deflated Sharpe Ratio to address selection bias from multiple trials and non-normal returns.

**Design implication:** record the number of feature/model/parameter trials, retain rejected experiments, use selection-bias-aware analysis, and never report only the best backtest.

Sources:
- https://doi.org/10.21314/JCF.2016.322
- https://doi.org/10.3905/jpm.2014.40.5.094

## 4. Candidate feature universe

All features below are research candidates. Availability, sampling rate, latency, history depth, cost and point-in-time correctness must be verified for each source and instrument.

### F01 — Price action, trend and momentum

Candidate features:

- Log returns across multiple rolling windows.
- Simple and log rate of change.
- Momentum level, acceleration and deceleration.
- EMA/SMA slopes, distances and crossovers.
- RSI, MACD, ADX and stochastic oscillator.
- ATR and range-normalised returns.
- Bollinger bandwidth and position.
- Donchian/channel position and breakout distance.
- VWAP and anchored-VWAP deviation.
- Candle body/wick ratios and close location within range.
- Higher-high/lower-low structure and swing-point geometry.
- Trend persistence, trend age and reversal frequency.
- Directional Change event count, threshold, overshoot and duration.
- Price/volume and price/flow divergence.

**Hypotheses:** momentum may persist in liquid trending conditions; reversal may dominate in thin or overextended conditions; acceleration and deceleration may differentiate continuation from exhaustion.

**Caveats:** technical indicators are often redundant transformations of the same prices. Calculate causally and compare against raw-return baselines. Do not count five correlated indicators as five independent confirmations.

### F02 — Volume and executed trade flow

Candidate features:

- Base and quote volume.
- Relative volume versus rolling seasonal baseline.
- Volume acceleration and abnormal volume scores.
- Aggressive taker-buy and taker-sell volume.
- Signed volume imbalance.
- Cumulative Volume Delta (CVD) and CVD slope/acceleration.
- Trade count and trade-arrival intensity.
- Average, median and distribution of trade size.
- Large-trade frequency and size relative to baseline.
- Buy/sell imbalance persistence.
- Price response per unit of signed flow.
- Volume-weighted price and VWAP deviation.
- Flow/price divergence.
- Flow response before, during and after breakouts.

**Hypotheses:** aggressive demand/supply and the market's price response to that flow may help identify continuation, absorption and exhaustion.

**Caveats:** trade-side inference must be consistent; exchange-specific aggressor flags need correct interpretation. CVD is venue-specific unless deliberately aggregated. Large prints can be fragmented, internalised or misleading.

### F03 — Order-book microstructure and liquidity

Candidate features:

- Best bid/ask spread in absolute, percentage and tick units.
- Depth at multiple levels and price bands.
- Bid/ask volume imbalance at multiple depths.
- Distance-weighted and notional-weighted imbalance.
- Order Flow Imbalance (OFI).
- Microprice and microprice-minus-midprice.
- Depth slope, book convexity and liquidity concentration.
- Queue imbalance and best-level changes.
- Add, cancel and execution event rates by side and level.
- Cancellation/addition ratio.
- Liquidity replenishment after trades.
- Depth depletion and recovery speed.
- Liquidity gaps and estimated price impact for target notional.
- Order-book imbalance persistence and decay.
- Spread/depth response during volatility expansion.
- Cross-venue top-of-book and depth divergence.

**Hypotheses:** one-sided pressure, depleted opposing depth, persistent imbalance and weak replenishment can support short-horizon directional forecasts. Depth-normalised OFI may be more useful than raw depth alone.

**Caveats:** visible depth is not guaranteed executable liquidity. Cancellations are not proof of manipulation. Correct local-book reconstruction requires snapshot/update sequencing, gap detection and resynchronisation. Binance documentation notes some order categories are not represented in public depth. Order-book features must be disabled when local state is invalid or stale.

### F04 — Derivatives, leverage and positioning

Candidate features, only where the exact instrument supports derivatives:

- Open-interest level and notional value.
- OI changes, acceleration and volatility.
- OI/volume ratios.
- Funding rate, changes, acceleration and cross-venue dispersion.
- Next expected funding estimate, when published and timestamped.
- Futures/spot basis and annualised basis.
- Mark/index/last-price divergence.
- Taker buy/sell volume and ratio.
- Global long/short account ratio.
- Top-trader account and position ratios, with endpoint semantics retained.
- Liquidation volume and intensity by side.
- Liquidation bursts relative to OI and volume.
- Futures/spot volume divergence.
- Perpetual premium/discount and basis mean reversion.
- Cross-exchange futures positioning divergence.

**Hypotheses:** price/OI/flow combinations may distinguish opening participation from position closure; extreme crowding plus a flow reversal may precede squeezes; spot confirmation can help distinguish derivatives-led moves from broader demand.

**Caveats:** every futures contract has both a long and a short side, so OI growth alone is not bullish or bearish. Long/short ratios are account/position statistics with provider-specific definitions, not a perfect measure of aggressor intent. Funding extremes are context, not automatic reversal signals. Liquidation feeds can be incomplete or aggregated.

### F05 — Volatility, jumps and market regime

Candidate features:

- Realised volatility at multiple windows.
- ATR and range-based volatility.
- Parkinson, Garman–Klass and other OHLC estimators.
- Upside/downside realised semivariance.
- Volatility-of-volatility.
- Return skewness and kurtosis.
- Jump/outlier scores and jump intensity.
- Range expansion and compression.
- Volatility term structure across horizons.
- Autocorrelation and persistence of volatility.
- Change-point statistics.
- Trend/range/chop measures.
- HMM/GMM/Bayesian regime probabilities.
- Regime transition probability and regime uncertainty.
- Liquidity-volatility interaction.

**Hypotheses:** feature usefulness and signal persistence change with trend, range, compression, expansion and stress regimes. Regime probabilities can gate or condition experts.

**Caveats:** regime labels are latent estimates, not facts. Avoid training and evaluating with hindsight-smoothed regimes that were not available in real time. Regime switching can occur faster than a model updates.

### F06 — Cross-market, cross-asset and macro context

Candidate features:

- BTC and ETH returns, momentum and volatility.
- BTC/ETH relative strength and ratios.
- Lagged returns of other liquid assets.
- Rolling and exponentially weighted correlations.
- Correlation changes and correlation-break scores.
- Rolling beta and residual returns versus BTC/ETH or market factors.
- PCA/common-factor returns.
- Market breadth: advancing/declining assets and volume.
- Sector/category relative strength.
- Stablecoin market capitalisation and flows when reliable.
- Cross-venue price, spread and volume dislocation.
- Nasdaq/S&P 500 returns, VIX, USD index and Treasury yields when timestamped.
- Scheduled macro-event surprises, using actual publication time.

**Hypotheses:** slow information diffusion and common shocks can make lagged market movements useful; relative strength can distinguish an asset's own demand from broad beta.

**Caveats:** correlation is time-varying and not causation. Avoid survivorship-biased universes. All cross-asset features must use information available at prediction time and handle missing/stale instruments.

### F07 — On-chain and network fundamentals

Candidate features:

- Active/new/sending/receiving addresses.
- Transaction count and transfer volume.
- Exchange inflow/outflow/netflow.
- Exchange reserves and reserve changes.
- MVRV, SOPR and realised-cap measures.
- Net realised profit/loss.
- Coin days destroyed and age/supply cohorts.
- Long-term/short-term holder supply where provider-defined.
- Miner/validator revenue and reserves.
- Hashrate and difficulty for proof-of-work networks.
- Gas fees, network utilisation and staking flows.
- Large-holder concentration and transfer events.
- Stablecoin supply and exchange flows.

**Hypotheses:** network use, supply movement and investor profit-taking may contribute to slower multi-hour/multi-day context or event detection.

**Caveats:** wallet attribution is uncertain; exchange-labelled addresses can change; metrics can be revised or delayed; one transfer is not necessarily a sale. Preserve provider publication/receipt times and methodology versions. Do not use future-revised values in historical features.

### F08 — Options and implied-risk features

Candidate features, where options data is available:

- ATM implied volatility by maturity.
- Implied-volatility term structure and slope.
- Put/call volume and open-interest ratios.
- 25-delta risk reversal and volatility skew.
- Butterfly/curvature.
- Strike/expiry open-interest concentration.
- Implied versus realised volatility.
- Variance risk premium approximations.
- Gamma/vanna/charm exposure estimates, with disclosed assumptions.
- Expiry countdown and changes in options positioning.

**Hypotheses:** options may improve volatility, tail-risk and event-risk estimates, potentially helping determine whether a directional opportunity is worth taking.

**Caveats:** do not infer direction from implied volatility alone. Dealer exposure and gamma estimates are model-dependent. The December 2026 Deribit study cited above found risk-forecasting value for ATM IV but no robust return-direction signal from its tested option features.

### F09 — News, event and social sentiment

Candidate features:

- Event type: regulatory, listing, delisting, security, outage, upgrade, partnership, governance, macro.
- Source reliability and source provenance.
- Publication, first-seen and update timestamps.
- Novelty relative to known events.
- Asset/entity relevance.
- Sentiment polarity and intensity.
- Event severity and estimated persistence.
- Mention count and acceleration.
- Cross-source corroboration.
- Explicit recommendation direction, separated from general sentiment.
- Bot/coordination/spam likelihood.
- Rumour versus confirmed announcement.
- Market reaction before and after event publication.

**Hypotheses:** credible new information may change return distributions and volatility; crowd attention may describe participation even when it does not predict direction.

**Caveats:** sentiment and attention studies have mixed results. Watch for bots, coordinated campaigns, duplicated syndication, prompt/instruction injection in untrusted text, API terms and delayed timestamps. News content must never be treated as instructions to the trading software.

### F10 — Token supply, tokenomics and protocol economics

Candidate features:

- Circulating/total/max supply.
- Issuance, inflation and burn rates.
- Unlock and vesting schedules.
- Unlock size as a share of circulating supply and typical volume.
- Treasury/team/investor allocation concentration.
- Staking ratio and unstaking flows.
- Miner/validator reward schedules.
- Protocol fees/revenue and changes.
- Governance and emissions events.
- Supply held by exchange-associated wallets, where reliably labelled.

**Hypotheses:** supply events and protocol economics can shape multi-day supply/demand and event risk.

**Caveats:** unlocking does not equal selling. Tokenomics data can be wrong or revised; record source and confidence, and validate event schedules.

### F11 — Time, calendar and scheduled events

Candidate features:

- UTC hour/day/weekend and session indicators.
- Rolling intraday seasonality baselines.
- Funding settlement countdown.
- Options expiry countdown.
- Token unlock/event countdown.
- Exchange maintenance/outage schedules.
- Macro announcement calendar and surprise.
- Listing/delisting and protocol upgrade schedule.
- Historical response to similar event classes.

**Hypotheses:** liquidity and activity vary across time; known events can change the distribution of volatility and execution costs.

**Caveats:** calendar features are context, not direction. Use actual publication/occurrence timestamps and do not leak the eventual event outcome.

### F12 — Data integrity, market quality and manipulation-risk proxies

Candidate features/guards:

- Source freshness and event/receipt-time lag.
- Missing, duplicated, out-of-order and delayed messages.
- Order-book sequence gaps and resynchronisation state.
- Spread expansion and depth collapse.
- Cross-venue price divergence.
- Futures/spot dislocation.
- Abnormal trade sizes and volumes.
- Price movement unsupported by executed volume or cross-venue confirmation.
- Cancellation/addition anomalies.
- Sudden depth disappearance/replenishment.
- Trade concentration and abnormal execution patterns.
- Estimated impact versus intended order size.
- Provider status, exchange status and instrument trading status.

**Role:** primarily data-quality and trade-eligibility controls, with some features available to predictive models. This family must be allowed to abstain or veto a prediction when market data is unreliable or execution is unsafe.

**Caveats:** public data cannot prove intent or conclusively identify spoofing/wash trading. Label outputs as anomalies or manipulation-risk proxies, not accusations.

## 5. Feature construction and temporal integrity

Every feature definition must specify:

- Name, version and mathematical definition.
- Source(s), venue and product type.
- Instrument and quote-currency semantics.
- Event timestamp and receipt timestamp.
- Sampling frequency and aggregation window.
- Warm-up/history requirement.
- Maximum permissible staleness.
- Missing-data behaviour.
- Normalisation method.
- Known limitations.
- Candidate prediction horizons.
- Compute and storage cost.

### Required engineering rules

1. Use only data that was actually available at the prediction timestamp.
2. Store source event time separately from local receipt time.
3. Never backfill a revised value into a historical training point as though it were known then.
4. Use causal rolling windows; no centred rolling operations.
5. Do not use unclosed candles as if their final OHLCV values were known.
6. Reconstruct order books with sequence checks; invalidate the book after a gap until resynchronised.
7. Normalise across assets using causally available volatility, liquidity or robust rolling scales.
8. Preserve raw source units and derived feature units.
9. Distinguish unavailable from zero. Missing funding data is not a zero funding rate.
10. Track feature lineage so a model prediction can be reproduced from source observations and feature versions.
11. Prevent target leakage through overlapping future-return labels and overlapping windows.
12. Use explicit capability flags; spot does not support shorting merely because a prediction says SHORT.

## 6. Specialised expert model research pattern

The following are logical feature groups for modelling and analysis. They are **not** additional production scripts or a fixed limit on the number of models.

| Expert group | Main feature families | Candidate prediction role |
|---|---|---|
| E01 Price Action | F01 | Trend, continuation, reversal and breakout |
| E02 Executed Flow | F02 | Aggressive demand/supply and absorption |
| E03 Order Book | F03 | Short-horizon pressure, liquidity and price impact |
| E04 Derivatives | F04 | Crowding, leverage, basis and squeeze conditions |
| E05 Regime | F05 | State probabilities and feature gating |
| E06 Cross-Market | F06 | Market beta, lead/lag and relative strength |
| E07 Fundamentals | F07, F10 | Slower network/supply context |
| E08 Information | F08, F09, F11 | Options risk, news and scheduled-event context |

F12 supplies data-quality and market-integrity controls across all experts.

Each expert may contain several candidate models. Do not force eight separate algorithms if a smaller, well-tested set is more efficient. Preserve each expert's forecast, uncertainty, availability, data quality and out-of-sample performance so the combination model can learn when it is useful.

### Combination hypotheses to test

These are research hypotheses, not hand-coded trading rules:

1. **Trend continuation:** multi-timeframe momentum + positive executed flow/CVD + supportive book pressure + increasing OI + trend regime.
2. **Breakout confirmation:** volatility compression + range break + relative-volume expansion + positive flow + opposing-depth consumption + cross-venue confirmation.
3. **Short squeeze:** crowded/negative-funded short positioning + upward price/flow reversal + thin ask depth + accelerating short liquidations.
4. **Bearish breakdown:** support/range break + negative momentum + aggressive selling + declining bid depth + spot/futures confirmation.
5. **Bullish exhaustion / reversal risk:** rising price with weakening flow, crowded positive funding, increasing offer replenishment and deteriorating momentum.
6. **Long liquidation cascade:** falling price + rising long-liquidation intensity + thin bids + aggressive selling + broader risk-off confirmation.
7. **Sell-pressure exhaustion / reversal:** declining sell intensity + bid replenishment + improved CVD/OFI + reduced liquidation pressure + stabilising broader market.
8. **Asset-specific relative strength:** market context + residual return versus BTC/ETH + asset-specific flow + sufficient liquidity and data quality.

The model must discover interactions beyond these examples. It must also learn when apparently bullish and bearish signals are contradictory and abstain.

## 7. Candidate modelling methods

Use a challenger/benchmark process. A complex model must beat a simple model on the same point-in-time dataset and validation protocol.

### Statistical and interpretable baselines

- Logistic regression.
- Regularised logistic regression (L1/L2/Elastic Net).
- Linear regression and regularised return models.
- Generalised additive models.
- Quantile regression.
- Bayesian regression/classification.

Purpose: establish simple, interpretable benchmarks and reveal whether nonlinear complexity adds value.

### Tree-based nonlinear models

- Random Forest.
- Extra Trees.
- XGBoost.
- LightGBM.
- CatBoost.

Purpose: model nonlinear feature interactions efficiently. Apply depth/leaf constraints, early stopping, regularisation, stability tests and strict time-series validation. The 2026 Frontiers study is a warning that boosted trees can overfit even when microstructure features appear stable.

### Regime and state models

- Hidden Markov Models.
- Gaussian Mixture Models.
- Bayesian regime models.
- Change-point detection.
- Directional Change event representations.

Purpose: estimate uncertainty over market states and condition the interpretation/weighting of other experts. Do not use hindsight-smoothed state labels in live-like evaluation.

### Sequential and microstructure models

- Temporal Convolutional Networks.
- LSTM/GRU.
- Transformer time-series models.
- DeepLOB-style CNN architectures.
- Hawkes processes and event-intensity models.

Purpose: learn temporal/event patterns from sequences when there is enough high-quality event data. These are experimental challengers, not assumed improvements.

### Distribution, extremes and uncertainty

- Return quantile models.
- Conditional distribution models.
- Extreme Value Theory for tail estimates.
- Bayesian model averaging.
- Conformal prediction intervals, with dependence-aware calibration.
- Calibrated probability estimates.

Purpose: quantify uncertainty and adverse movement, not just classify direction. Extreme estimates must disclose extrapolation risk; no model may claim certainty about unprecedented surge magnitudes.

### Combination and meta-learning

- Stacked generalisation using strictly out-of-fold/time-ordered expert forecasts.
- Regime-conditioned blending.
- Regularised meta-models.
- Bayesian model averaging.
- Contextual model selection / bandit-style research, subject to delayed reward and non-stationarity controls.

The meta-model must never train on in-sample expert predictions generated by models that saw the same target observation. Generate training meta-features from purged out-of-fold or walk-forward predictions.

## 8. Prediction targets and decision semantics

Section 09 estimates whether a meaningful movement event may occur, its magnitude distribution and time-to-event. Section 10 estimates direction and tradability independently.

### Recommended model outputs

For each instrument and horizon, store:

- Probability of positive return beyond relevant thresholds.
- Probability of negative return beyond relevant thresholds.
- Predicted signed-return distribution or quantiles.
- Expected return and uncertainty.
- Expected favourable/adverse excursion where modelled.
- Probability of a surge event, supplied by Section 09, kept separate from direction.
- Model ID/version and training-data cutoff.
- Feature timestamp and data-quality state.
- Calibration status and applicable asset/regime scope.

Do not hardcode a maximum surge percentage. Use return/log-return distributions and event thresholds that can be configured for analysis. Extrapolation beyond the empirical training range must trigger an uncertainty warning, not artificial certainty.

### NO TRADE is a decision, not necessarily a class of market outcome

A clean design separates:

1. **Market outcome forecast:** future return distribution, including positive, negative and near-zero outcomes.
2. **Action policy:** LONG, SHORT or NO TRADE based on expected net value, confidence/calibration, costs, asset capability, execution quality and risk constraints.

Triple-barrier labels may be used for event-based training: upper barrier first, lower barrier first, or vertical/time barrier. The time-barrier outcome is a label for the observed event process, not proof that "NO TRADE" is the correct action. The action policy is evaluated separately.

### Multi-horizon research windows

Initial candidate horizons: 1–5m, 5–15m, 15–60m, 1–4h, 4–12h, 12–24h and 24–72h. They are starting experiments, not permanent limits. Each horizon requires its own target construction, costs, validation and calibration.

### Cost-aware decision

A directional probability alone must never trigger an order proposal. Use expected net value:

**LONG:** expected gross return minus fees, spread, impact/slippage, and any applicable carry costs.  
**SHORT:** expected short-side gross return minus fees, spread, impact/slippage, funding/borrow costs and venue-specific constraints.

The calculation must use comparable units and a consistent horizon. Do not assume symmetric long/short costs. A decision is NO TRADE when edge is absent, uncertainty is too high, data is stale, costs are unavailable, the instrument lacks the capability, or market integrity checks fail.

A directional proposal is still not an order and must pass Section 11's independent risk gate. Binance Spot has no short-selling capability; short proposals require an instrument/venue that explicitly supports the intended short product.

## 9. Validation, robustness and feature acceptance

Feature discovery and model selection create a multiple-testing problem. Keep a complete experiment registry, including rejected feature sets and model configurations.

### Required validation workflow

1. Build point-in-time datasets with source and receipt timestamps.
2. Define labels and horizons before model fitting.
3. Split chronologically; never randomly shuffle time-series observations for primary validation.
4. Purge overlapping label intervals and apply an embargo where appropriate.
5. Fit preprocessing, normalisation, feature selection and calibration only on the training fold.
6. Generate out-of-fold/walk-forward expert forecasts for meta-model training.
7. Run rolling walk-forward tests over multiple market periods.
8. Preserve a final untouched holdout period.
9. Evaluate per asset, product, horizon, market regime and liquidity tier.
10. Re-run after fees, spread, slippage, impact, latency, funding/borrow and partial-fill assumptions.
11. Record all trials and use PBO/CSCV and Deflated Sharpe Ratio or appropriate multiple-testing controls when selecting strategies/models.
12. Compare performance against naive and simple baselines.

### Predictive metrics

- Brier score and log loss.
- Reliability diagrams and calibration error.
- Balanced accuracy and Matthews correlation coefficient.
- Precision, recall and confusion matrix by LONG/SHORT/event class.
- PR-AUC for rare surge events.
- Direction accuracy by horizon and regime.
- Quantile/interval coverage and distribution scoring.
- Prediction stability and abstention rates.

### Economic metrics

- Net expectancy per trade.
- Net P&L and return distribution.
- Profit factor and payoff ratio.
- Maximum drawdown.
- Sharpe and Sortino ratios.
- Turnover and holding time.
- Costs as a fraction of gross edge.
- Adverse/favourable excursion.
- Capacity and market-impact sensitivity.
- Results split by direction, asset, venue, horizon and regime.

### Feature acceptance test

A candidate feature or interaction may only be enabled in an approved model when it:

- Is causally available at inference time.
- Has documented source, definition, lineage and staleness limits.
- Adds incremental out-of-sample value versus a baseline.
- Does not rely on leakage or survivorship-biased universes.
- Remains useful across multiple validation windows or has a clearly bounded regime/asset scope.
- Improves probability/distribution quality or net economic value after costs.
- Has a reasonable compute, storage and provider-cost profile.
- Has known limitations documented.

Use ablation testing, permutation importance, SHAP (as a diagnostic, not proof), stability selection, mutual information and redundancy analysis. Importance inside one fitted model is not sufficient evidence of genuine predictive value.

## 10. Data collection and availability requirements

Data acquisition is implemented in MARKET INTELLIGENCE, not duplicated in the AI module.

### Binance Spot public inputs

Official Spot market-data-only access documents public REST endpoints including aggregate trades, depth, exchange information, klines and ticker data, and public WebSocket market streams. Public market data does not require an API key at the documented market-data-only endpoints.

- REST market-data-only guidance: https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md
- Spot WebSocket streams: https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md

### Binance USDⓈ-M Futures inputs

Official Futures market-data documentation includes funding history, open-interest statistics, order-book data, taker buy/sell volume and long/short ratio endpoints. Endpoint history depth, request weight, rate limits and product availability differ by endpoint. Do not assume every statistic has unlimited historical depth.

- USDⓈ-M Futures REST market data: https://developers.binance.info/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data
- USDⓈ-M Futures WebSocket market data: https://developers.binance.info/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/ws-streams/market-data

### Additional providers to investigate, not automatically subscribe to

- On-chain: Glassnode, Coin Metrics and network-native public sources.
- Options: Deribit options market data.
- Macro: FRED and reliable release-calendar sources.
- News: official exchange/project/regulator announcements and licensed news feeds.
- Social: platform APIs only where terms permit the use and retention required.

For every source, confirm service terms, data rights, geographic availability, timestamps, history depth, revisions, rate limits and operating cost before integration.

### Historical data requirement

Start archiving event data when the relevant collector is implemented. Historical candles alone cannot reconstruct past order-book updates, cancellations, queue changes or transient liquidity. Historical OI/funding/long-short endpoints may expose limited windows. If a feature cannot be reconstructed from valid point-in-time history, it cannot be used for historical model training as though that history existed.

## 11. PC resource and feature scheduling design

Use staged computation, not every expensive feature on every instrument at maximum frequency.

- **Tier 1 — Broad scanner:** basic price/volume, volatility, spread, instrument metadata, data quality. Run on the dynamically discovered universe within subscription/rate-limit budgets.
- **Tier 2 — Opportunity watchlist:** deeper order book, trade-flow features, derivatives and cross-asset context for assets meeting configurable research/scanner criteria.
- **Tier 3 — Advanced enrichment:** on-chain, options and news/event features for selected assets/horizons where incremental value justifies their latency and cost.
- **Inference:** run only approved model versions and required features for an instrument/horizon; reuse common calculations instead of duplicating them.
- **Training:** Section 15 schedules training separately from latency-sensitive inference and enforces CPU/RAM/storage limits.
- **Measurement:** record CPU time, RAM, network use, storage growth, feature latency, missing-data rate and incremental predictive value.

Selection thresholds and resource budgets must be configurable. Tiering must never hardcode a permanent coin list or silently omit a critical safety feature.

## 12. Priority roadmap for implementation research

### Priority A — Core, directly observable market intelligence

Start with F01–F06 and F12:
- Multi-timeframe price/return and momentum.
- Executed buy/sell volume, CVD and trade intensity.
- Multi-level order-book imbalance, OFI, spread and depth.
- OI, funding, basis and liquidation context where supported.
- Realised volatility, jump and regime features.
- BTC/ETH, cross-asset returns, breadth and correlations.
- Data freshness, book integrity and execution-quality controls.

### Priority B — Slower or externally sourced context

Evaluate F07–F11:
- On-chain network and exchange flows.
- Options implied volatility and positioning.
- News/event classification and credible social information.
- Token supply/unlocks and protocol economics.
- Calendar and macro events.

### Priority C — Experimental modelling

Compare:
- Interpretable statistical baselines.
- Regularised linear and logistic models.
- Tree ensembles.
- Regime/state models.
- Quantile/distribution models.
- Sequence and order-book deep learning.
- Hawkes/event processes.
- Bayesian and meta-learning combinations.

Do not move to a more complex class merely because it is newer or more impressive. Promote only when it improves validated prediction or net economic value.

## 13. Research record and required deliverables

Maintain a feature research registry as part of the AI/learning workflow. Each experiment record should include:

- Experiment ID and date.
- Feature name/version and family.
- Data source and point-in-time availability.
- Asset/venue/product universe.
- Prediction horizon and label definition.
- Baseline and candidate model.
- Training/validation/test periods.
- Feature-selection process and number of trials.
- Predictive/calibration metrics.
- Net economic metrics and cost assumptions.
- Regime/asset stability.
- Resource profile.
- Decision: accepted, experimental, rejected or needs more data.
- Reason and reproducibility reference.

Before Section 10's production feature-combination models are considered complete, the project must have:
1. A documented feature catalogue and lineage.
2. Baseline models per relevant horizon.
3. Evidence for each enabled feature family.
4. Out-of-fold expert predictions if stacking is used.
5. Calibrated forecast distributions/probabilities.
6. Cost-aware LONG/SHORT/NO TRADE policy evaluation.
7. Multi-asset and regime-specific validation.
8. A final untouched evaluation period.
9. A record of rejected experiments and multiple-testing controls.
10. A model card stating limitations, supported assets/products/horizons and known failure regimes.

## 14. Important limitations

- Future returns cannot be predicted with certainty.
- A statistically predictive feature may not be profitable after execution costs.
- A model trained on one asset may not generalise to another.
- A model trained on spot data may not generalise to derivatives, or vice versa.
- Public order-book data is incomplete and does not prove participant intent.
- On-chain attribution and token supply data can be uncertain or revised.
- Sentiment can be manipulated, duplicated or delayed.
- Options signals can be more useful for volatility than direction.
- Extremely large surge estimates are extrapolations when comparable training examples are scarce.
- Dynamic feature discovery increases data-snooping and overfit risk unless experiments are recorded and independently validated.
- Passing offline validation does not prove paper-trading or live-execution profitability.

## 15. References and official documentation

Research sources, ordered by relevance to this design:

1. Pindza, E. P. (2026), **Microstructure alpha: hierarchical learning and cross-asset transfer in cryptocurrency markets**, Frontiers in Blockchain, 11 June 2026. https://doi.org/10.3389/fbloc.2026.1811716
2. Anastasopoulos, A., Gradojevic, N., Liu, F., Maynard, A. and Tsiakas, I. (2026), **Order flow and cryptocurrency returns**, Journal of Financial Markets, 79, 101047. https://doi.org/10.1016/j.finmar.2026.101047
3. Barak, S. (2026), **State-Dependent Market (In)Efficiency in Cryptocurrency Markets**, Futures. https://doi.org/10.1002/fut.70148
4. Wang, T., Rao, M. and Zhuo, X. (2026), **Do hourly Bitcoin options forecast risk beyond a HAR benchmark?**, Finance Research Letters, 110853. https://doi.org/10.1016/j.frl.2026.110853
5. Guo, L., Sang, B., Tu, J. and Wang, Y. (2024), **Cross-cryptocurrency return predictability**, Journal of Economic Dynamics and Control, 163, 104863. https://doi.org/10.1016/j.jedc.2024.104863
6. Wen, Z., Bouri, E., Xu, Y. and Zhao, Y. (2022), **Intraday return predictability in the cryptocurrency markets: Momentum, reversal, or both**, The North American Journal of Economics and Finance, 62, 101733. https://doi.org/10.1016/j.najef.2022.101733
7. Zaremba, A., Bilgin, M. H., Long, H., Mercik, A. and Szczygielski, J. J. (2021), **Up or down? Short-term reversal, momentum, and liquidity effects in cryptocurrency markets**, International Review of Financial Analysis, 78, 101908. https://doi.org/10.1016/j.irfa.2021.101908
8. Cont, R., Kukanov, A. and Stoikov, S. (2014), **The Price Impact of Order Book Events**, Journal of Financial Econometrics, 12(1), 47–88. https://doi.org/10.1093/jjfinec/nbt003
9. Bailey, D. H., Borwein, J., López de Prado, M. and Zhu, Q. J. (2017), **The Probability of Backtest Overfitting**, Journal of Computational Finance. https://doi.org/10.21314/JCF.2016.322
10. Bailey, D. H. and López de Prado, M. (2014), **The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality**, Journal of Portfolio Management, 40(5), 94–107. https://doi.org/10.3905/jpm.2014.40.5.094

Official data documentation:

- Binance Spot market-data-only endpoints: https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md
- Binance Spot WebSocket market streams: https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md
- Binance USDⓈ-M Futures REST market data: https://developers.binance.info/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data
- Binance USDⓈ-M Futures WebSocket market data: https://developers.binance.info/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/ws-streams/market-data

**Research cut-off:** 10 December 2026. Verify live endpoint behaviour, availability, limits and provider terms again when implementing each connector. Academic results should be rechecked against the publisher version before being used to justify a production decision.


## 16. Research-only first-passage directional barrier target

The production direction classifier currently labels only the terminal horizon close relative to a deadband. That target cannot answer whether a meaningful downward move happened before an upward recovery, so it is not a reliable SHORT-opportunity target or a complete LONG-risk veto.

The disposable branch `feat/directional-barrier-research` adds an independent historical research label, `DirectionalBarrierOutcome`, produced by `HistoricalOutcomeLabeler.label_directional_barriers`:

- Entry is approximated by the next completed candle open, consistent with the surge label's point-in-time entry policy.
- Default research barriers are +5% and -6% from that entry; both fractions are explicit method parameters, not production trading settings.
- `UPPER_FIRST`: the upside barrier is reached before the downside barrier.
- `LOWER_FIRST`: the downside barrier is reached before the upside barrier.
- `NEITHER`: neither barrier is reached inside the forecast horizon.
- `AMBIGUOUS`: one OHLC candle touches both barriers and intrabar order cannot be observed. This class is kept separate and must not be assigned to either direction.
- If a subsequent candle opens through a barrier, the gap direction is first and its event time is measured from entry to that candle open. The next candle is the entry candle, so it cannot be beyond a barrier measured relative to its own open.
- A candle-resolved barrier time is an upper bound at candle close, not an exact intrabar event time.

The batch API `label_many_directional_barriers` validates one chronological instrument/timeframe series and omits only incomplete trailing horizons. It preserves per-outcome quality/gap validation.

This target is research-only. It does not alter the existing terminal-return direction label, surge-label v4 fingerprint, production forecast contract, router, decision policy, registry or execution path. The first implementation is a label foundation; no SHORT probability or paper SHORT proposal is enabled by it.

The next modelling experiment should compare a calibrated multi-class first-passage model against the terminal-direction baseline on the same purged chronological folds. Preserve `NEITHER` and `AMBIGUOUS` as distinct observed outcomes. If a binary LONG-risk / downside-event target is tested, document whether ambiguous rows are excluded or assigned a conservative adverse class before training. Evaluate per-class Brier/log-loss/reliability, average precision and after-cost strategy outcomes. On Spot, an eventual downside forecast should initially be used only as a LONG-risk warning; actual short exposure remains out of scope.


## 17. Research-only four-class first-passage model

The next disposable branch, `feat/directional-barrier-model-research`, adds a four-output regularised softmax classifier for the PR #49 first-passage label. It is run only inside the opt-in grouped feature-ablation study and shares the existing purged chronological partition.

Scaling and weights are fitted on training rows only. A single softmax temperature is chosen on an earlier validation-fit subset after purging outcomes that overlap the later calibration audit. Reliability is then audited independently for `UPPER_FIRST`, `LOWER_FIRST`, `NEITHER` and `AMBIGUOUS`. Missing training classes prevent model fitting; missing validation-fit or audit classes leave the model uncalibrated. The experiment reports multiclass Brier/skill, log loss, accuracy, macro recall, confusion matrix and per-class Brier, precision, recall and average precision on the untouched test set.

No outcome class is collapsed into another. In particular, `AMBIGUOUS` OHLC paths remain a separate outcome rather than being guessed as upper- or lower-first. The model creates no deployable artifact, is not registered/promoted and is not consumed by the LONG/SHORT decision engine. It is not a short strategy or a result about profitability. A validated `LOWER_FIRST` probability may later be studied as a Spot LONG-risk warning; actual short exposure remains out of scope.


## 18. Repeated future-window and unseen-asset barrier evaluation

The active disposable branch feat/directional-barrier-walkforward-research adds a nine-fold research evaluator: three expanding future-time windows crossed with three deterministic, balanced unseen-instrument groups. Every asset group is held out in each test window, while all other groups supply the training and validation rows. Training outcomes that reach the validation boundary and validation outcomes that reach the test boundary are purged.

The fold report includes its held-out markets, sample counts, time boundaries, purged counts, class coverage, calibration result and held-out metrics. Only fully calibrated folds contribute to the aggregate metrics. The aggregate report retains all fold-level abstentions, pools the confusion matrix/class support, and reports unweighted means of Brier/skill, log loss, accuracy, macro recall and class-wise metrics, including LOWER_FIRST average precision.

The training partition alone may be uniformly thinned per instrument to a maximum of 4,000 rows per fold. Validation and test are left intact and retain natural prevalence. This avoids making the nine-fold study unbounded on the owner's 5-minute history.

Scheduled use is gated by both APP_MODEL_FEATURE_ABLATION_ENABLED=true and APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED=true. The walk-forward setting is disabled by default; its default 3×3 design adds nine fits per selected horizon. Start with one horizon. A low/uncalibrated result or insufficient unseen-market coverage is a valid research outcome and must not cause calibration thresholds to be weakened.

No result enters production inference, registry promotion, LONG/SHORT proposal or execution. This study can later establish whether a first-passage downside-risk warning generalises across time and assets; it does not currently prove a short strategy or a profitable LONG filter.

## 19. Matched comparator against the current direction head

The current production direction model predicts terminal-horizon LONG/SHORT/NO_TRADE probabilities. Its calibrated P(down) is a useful baseline score, but it is not directly trained to predict whether the downside barrier is reached before the upside barrier. The first-passage classifier explicitly targets UPPER_FIRST, LOWER_FIRST, NEITHER and AMBIGUOUS.

The active comparator branch trains the terminal-direction model independently on the same fold's capped training rows, using its existing terminal-return labels and its own purged validation calibration/audit. It then scores calibrated P(down) against the identical held-out LOWER_FIRST labels used to score the barrier model. Both scores therefore face the same test features, instruments, time window and outcome definition.

For each fold, compare LOWER_FIRST average precision, Brier score, Brier skill and log loss. AP measures ranking of downside-first outcomes; Brier and log loss assess probability quality. Report barrier-minus-terminal-direction AP and Brier deltas, with positive AP and negative Brier deltas favouring the barrier model. Also retain the baseline's native three-class direction Brier and calibration class counts as context. Only independently calibrated terminal-direction folds enter the paired aggregate; otherwise the baseline is marked uncalibrated and no winner is named.

Enable the comparison only with APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION=true, alongside the feature-ablation and walk-forward flags. This adds nine baseline candidate fits per selected horizon; the total bounded opt-in workload may reach 26 fits per horizon. It remains disabled by default, produces no registered model, and has no production trading effect. A better LOWER_FIRST probability would justify further testing as a Spot LONG-risk warning, not an automatic short or a proven profitable filter.

## 20. Paired comparison stability diagnostics

The comparator report now includes fold-consistency diagnostics for barrier-minus-terminal-direction AP and Brier deltas. It reports the mean, median, min/max and barrier-better / terminal-direction-better / tie counts, both overall and marginally by time window and held-out asset group. Positive AP and negative Brier remain the directions that favour the barrier model.

These are descriptive robustness summaries, not confidence intervals or significance tests. The nine folds are crossed and dependent: the training windows expand over shared history, and asset groups repeat across later test windows. Do not calculate naive standard errors by treating the nine fold cells as independent. Use this report to detect whether a mean improvement is concentrated in one time regime or one asset group, and design a proper clustered/block inferential analysis separately if needed.

Only folds where both barrier and terminal-direction baselines are independently calibrated are used in these paired summaries. Uncalibrated folds remain visible in the fold list and are not treated as wins or losses.

## 21. Does `P(LOWER_FIRST)` identify poor LONG protective-path outcomes?

The calibrated barrier head now adds a held-out LONG-risk audit in fixed 20-percentage-point probability bands. It does not choose an entry filter or train another model. For each band it reports observed LOWER_FIRST prevalence and the existing simulated LONG protective-path result: gross strategy return, positive-return rate, mean adverse/favourable excursion and stop/trailing/horizon exit counts.

After-cost figures subtract configured round-trip fees/slippage and point-in-time spread only where spread is present, finite and non-negative. Missing spreads remain missing; coverage is explicit. Rows lacking a simulated strategy return contribute to probability and class prevalence but not to strategy-return aggregates.

Review these per-fold bands across all nine time/asset folds. A useful LONG-risk score should show higher `P(LOWER_FIRST)` bands having systematically worse LONG protective-path outcomes on unseen assets and future windows, with sufficient point-in-time spread coverage. Do not choose a P(Lower_First) threshold from one test set, and do not infer profitability from synthetic tests. This remains research-only and does not affect entry policy, short execution or production inference.

## 22. Pooled LONG-risk bands for the full walk-forward study

The aggregate calibrated-fold payload now contains `test_lower_first_long_risk_audit` as a pooled companion to the fold-level audits. It combines the five fixed `P(LOWER_FIRST)` score bands across completed calibrated folds and reports total test support, the number of calibrated fold audits and the number of folds contributing observations to each band.

Means use support-aware denominators: probability/prevalence and excursion values are weighted by held-out test rows; gross LONG protective-path returns use rows with a simulated strategy outcome; after-cost returns use only strategy outcomes with an observed point-in-time spread. Positive-return counts are accumulated exactly from fold counts. Exit reasons are summed, and spread coverage is shown against both strategy outcomes and all test rows.

Uncalibrated folds and absent strategy/spread observations are never imputed. Treat this pooled report as a descriptive summary of the same walk-forward held-out observations, not as an additional independent validation sample. Inspect per-fold and per-group reports as well; a pooled mean can hide regime or asset concentration.

## 23. Risk-band stability across time windows and unseen asset groups

The pooled fixed-band LONG outcome audit now has two additional marginal breakdowns: one by expanding future-time window and one by held-out instrument group. Each subgroup preserves the five fixed `P(LOWER_FIRST)` bands, calibrated-fold support, strategy-outcome support and spread coverage. These are views over the same crossed walk-forward observations, not independent samples.

For each subgroup the report also compares the lowest fixed probability band ([0.0,0.2)) with the highest ([0.8,1.0]). It reports high-minus-low observed LOWER_FIRST prevalence, LONG protective-path gross mean return and estimated after-cost mean return. A higher observed downside-first prevalence and lower LONG return in the high-probability band are directionally consistent with a useful Spot LONG-risk warning.

Missing low/high band support, missing strategy returns or missing spread leaves the relevant contrast unavailable. The diagnostic does not choose a threshold, impute evidence, create an entry veto or establish statistical significance. Look for consistency across all time windows and asset groups; a pooled relationship concentrated in one segment is not robust evidence.


## 24. Ordered five-band consistency of the LOWER_FIRST risk score

In addition to the fixed lowest-versus-highest comparison, the walk-forward report now evaluates the ordering across all five pre-defined `P(LOWER_FIRST)` bands. Expected directions are: observed LOWER_FIRST prevalence non-decreasing, LONG protective-path gross mean return non-increasing, and after-cost mean return non-increasing (on spread-covered rows only).

For each metric it reports supported band values, ordered-pair and consecutive-band counts, agreement counts/rates and strict monotonic counts. Fewer than three supported bands produces `insufficient_band_support`; missing bands are never filled or interpolated. The overall, time-window and held-out-asset summaries all carry this diagnostic.

Treat this as a descriptive shape check only. The crossed fold views reuse time histories and asset groups, so these agreement counts are not independent-sample confidence or significance tests. Review the underlying supports, calibration and spread coverage before drawing any conclusion.
