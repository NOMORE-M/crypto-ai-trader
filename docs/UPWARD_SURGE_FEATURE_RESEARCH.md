# Upward-Surge Feature Research and Implementation Roadmap

**Research cut-off:** 13 December 2026  
**Current strategy:** upward-only LONG paper entries. A surge label means the +5% target is reached before the configured initial stop within the forecast horizon. Future candles are processed chronologically; if one OHLC candle touches both target and stop, the label resolves conservatively as stop-first because intrabar ordering is unknown. The initial stop defaults to 6% and follows `APP_STOP_LOSS_FRACTION`. Surge-label v4 enters at the next completed candle open and replays the gross paper trailing-exit path (5% activation and 2% trailing distance by default) or initial stop/horizon exit; one-minute OHLC remains an approximation. Current horizons are 5m, 30m, 1h, 4h, 8h, 12h, 18h and 24h.  
**Status:** candle-derived feature additions are implemented under market-feature definition v4; opt-in Spot aggTrade/bookTicker features were added under v5; sequence-validated Spot diff-depth features entered under v6; a point-in-time sell-absorption candidate is added under v7. All captured microstructure features remain research inputs, not approved standalone signals, until coverage, grouped ablations and held-out after-cost promotion gates pass.

## 1. Executive conclusion

The strongest near-term opportunity is not to add dozens of traditional indicators. It is to make better use of information already present in Binance Spot candles, then add a small number of well-founded microstructure and market-context families.

Recommended order:

1. **Executed buy/sell pressure and trade intensity** from taker-buy volume, quote volume and trade count.
2. **Multi-window price action and volatility state**, especially range expansion/compression, upside/downside semivariance, breakout distance and candle structure.
3. **Cross-asset context** from BTC, ETH and market breadth.
4. **Order-book pressure and executable liquidity** from the implemented sequence-validated depth feed, followed by deeper liquidity-shape and execution-quality validation.
5. **Perpetual-futures positioning and funding** as context, particularly for longer surge horizons; never treat funding as a standalone bullish/bearish signal.
6. **On-chain, news, social, options and tokenomics** only after simpler feature families demonstrate incremental value.

The most directly relevant 2026 Binance-minute research is cautionary: microstructure features contained weak short-horizon information, but the tested boosted model overfit under purged walk-forward validation and the tested strategies did not survive realistic exchange fees. The study found range-based spread proxies and realised volatility among the more robust features, and limited transfer between different cryptoassets. This argues for careful asset/horizon validation, not feature-count maximisation.

## 2. What the current model already sees

The current built-in feature engine calculates:

- One- and three-candle returns.
- SMA(5) and SMA(20).
- RSI(14), ATR(14) and 20-period realised volatility.
- A 20-period volume ratio.
- Current spread estimate from ticker bid/ask, when available.
- Trend and volatility regimes, trend strength, market-context confidence and data-quality score.

The candle data model stores Binance OHLCV, quote volume, trade count, taker-buy base volume and taker-buy quote volume. The current feature engine derives signed base-quantity and quote-notional imbalance over 1/3/5/15/60/240/480-candle windows, and a 20-candle trade-count ratio plus quote-volume ratios over 20/240/480 bars. Quote-notional features remain unavailable when the source field or a complete window is missing; they are not estimated from candle close prices. These quote-flow features were integrated in market-feature definition version 2. Market-feature definition v4 added multi-window price structure, prior-resistance breakout distance, range compression, candle close/body/wick shape, quote-flow acceleration/persistence, quote-volume participation and RV5/RV15/RV60/RV240/RV480 plus longer-window compression ratios. The v5 increment adds opt-in, forward-captured Binance Spot aggTrade/bookTicker observations and point-in-time multi-window flow/spread/top-of-book features. Definition v6 adds top-5/top-10/top-20 quote-notional depth imbalance from a local book reconstructed from REST snapshots and `@depth@100ms` diff events; a first-event bridge and every subsequent contiguous update ID are required, and any gap invalidates the affected bucket until a new snapshot is synchronised. These observations are forward-only and require local capture coverage. The example training/bootstrap target is 60,000 five-minute candles. Artifacts from feature definitions v1–5 are ineligible for current routing and must be retrained. Further experiments should test these features and their incremental value on genuinely held-out data rather than treating them as unimplemented work.

The training response shared during local testing reported 5 instruments considered and 5 with history. That is a narrow asset sample compared with the discovered universe. Model promotion means the model passed configured sample/calibration/held-out gates; it does not establish broad cross-asset generalisation or profitability.

## 3. Evidence review

### 3.1 Binance-minute microstructure: information can still be too weak to trade

Pindza (2026), *Microstructure alpha: hierarchical learning and cross-asset transfer in cryptocurrency markets*, studies more than 3.4 million minute-level observations on six cryptocurrencies across Binance Spot and perpetual futures. It tests a 5-minute forward-return target and microstructure variables including spread proxies, realised volatility, trade/volume intensity, VPIN, depth imbalance, Kyle's lambda, Amihud illiquidity and order-flow imbalance.

The study reports that range-based spread proxies and realised volatility were among the most robust selected variables. It also reports severe gradient-boosted overfit under purged walk-forward controls and no tested strategy surviving realistic exchange fees. Models transferred more successfully between spot and futures for the same asset than between different cryptoassets.

**Implication:** prioritise microstructure features, but judge them on incremental out-of-sample lift and after-cost paper outcomes. Treat asset identity and instrument scope as important evaluation dimensions. This is unusually relevant evidence because its data are Binance minute bars, although its target is a 5-minute return rather than this project's 5% upward-excursion event.

Source: https://doi.org/10.3389/fbloc.2026.1811716

### 3.2 Taker flow and order-flow information

Binance Spot's aggregate-trade stream exposes price, quantity, trade time and the m flag indicating whether the buyer was the market maker. The Spot kline stream exposes base volume, quote volume, trade count, taker-buy base volume, taker-buy quote volume and an x flag indicating whether the candle is closed.

That makes signed aggressive flow measurable without inferring trade direction from candle colour:

- Taker buy volume = Binance taker-buy base volume.
- Taker sell volume = total base volume minus taker-buy base volume.
- Signed volume = taker buy volume minus taker sell volume.
- Normalised imbalance = signed volume divided by total volume, when total volume is non-zero.
- Taker-buy share = taker buy volume divided by total volume.

Aggregate trades allow a finer-grained version. In the aggTrade payload, m=false means the buyer was not the maker, i.e. the incoming buyer was the taker; m=true means the seller was the taker.

**Implication:** test multi-window signed flow, buyer share, cumulative volume delta (CVD) slope/acceleration and flow/price divergence. Preserve event time and local receipt time. Do not classify every green candle as aggressive buying.

Official sources:
- https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md
- https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md

### 3.3 Liquidity determines whether momentum continues or reverses

Zaremba et al. (2021), analysing more than 3,600 cryptoassets, find short-term reversal across many less-liquid assets, while the most liquid and tradeable coins show daily momentum. The result is cross-sectionally dependent on liquidity.

Guo et al. (2024), using Binance data, find cross-cryptocurrency return predictability: lagged returns of other cryptocurrencies help predict a focal asset, with results robust to adaptive LASSO and principal-component approaches.

**Implication:** include liquidity and market context alongside momentum. Test BTC/ETH lagged returns, relative strength, residual returns versus broad market moves, correlation changes and market breadth. Do not hardcode one asset as a permanent leader or assume that momentum has the same meaning across liquid majors and thin altcoins.

Sources:
- https://doi.org/10.1016/j.irfa.2021.101908
- https://doi.org/10.1016/j.jedc.2024.104863

### 3.4 Volatility features are event and risk context, not direction alone

Bergsli et al. (2022) find that HAR models using realised variance perform better than daily-data GARCH models for Bitcoin volatility, particularly at short horizons. A 2026 high-frequency comparison across twelve cryptoassets reports that no single volatility model dominates every asset and horizon; HAR, GARCH and EGARCH performance varies with the asset and horizon.

Kim (2026) reports that perpetual-futures funding-based predictors improve Bitcoin spot-volatility forecasts, with stronger gains at weekly and monthly horizons. This is volatility evidence, not proof that funding predicts upward direction.

**Implication:** test realised volatility at multiple windows, upside/downside semivariance, volatility-of-volatility, range estimators, jump scores and compression-to-expansion transitions. Pair those features with flow and price direction. High volatility can indicate a larger move is possible without telling us whether the move will be up.

Sources:
- https://doi.org/10.1016/j.ribaf.2021.101540
- https://doi.org/10.1016/j.jempfin.2026.101779

### 3.5 On-chain and slower fundamentals

Li et al. (2026) compare a broad set of crypto and macro factors and report strong results for tree-based methods in their sample, with market-to-realised-value, new addresses and active addresses ranking highly in SHAP analysis. Another 2026 study of daily Bitcoin forecasting reports a large contribution from on-chain variables such as transaction fees and mining-related measures.

These studies use slower, asset/fundamental horizons; they do not establish that on-chain data improves a 5-minute surge classifier.

**Implication:** reserve on-chain activity, exchange flows, miner/validator measures, token unlocks and protocol economics for slower horizons after the spot-flow baseline is established. Store source/version, event time, first-seen time and revision history. Missing values must not be treated as zero.

Sources:
- https://doi.org/10.1016/j.pacfin.2025.103033
- https://doi.org/10.1080/10293523.2026.2616575

### 3.6 Model complexity is not a shortcut

Jaquart et al. (2021) find that gradient boosting and recurrent models can be useful for short-term Bitcoin classification, but their very short holding-period strategy becomes negative after transaction costs. A 2025 technical-indicator study compares feature-selection methods over more than 130 indicators. A 2026 factor study reports tree-based model gains in its sample. In contrast, the Binance-minute Pindza study finds that a flexible boosted model overfits after strict temporal controls.

**Implication:** keep the current linear model as a benchmark. Compare Random Forest/Extra Trees and a tightly regularised gradient-boosted challenger only on identical purged temporal folds. A more complex model must improve calibrated surge probabilities and after-cost paper economics, not merely training accuracy or a random-split score.

Sources:
- https://doi.org/10.1016/j.jfds.2021.03.001
- https://doi.org/10.32604/cmc.2025.063218
- https://doi.org/10.1016/j.pacfin.2025.103033

## 4. Prioritised feature programme

### Priority 0 — Use the data already collected

These should be implemented and ablated before adding external providers.

The current feature engine already derives 1/3/5/15/60-bar signed base-quantity imbalance and a 20-bar trade-count ratio from Binance klines. It now also retains Binance's actual taker-buy quote volume and derives quote-notional imbalance over the same windows. Quote-notional flow is unavailable on older candles or incomplete windows; the engine never estimates it by multiplying base flow by candle close. Market-feature definition version 5 is now recorded on model artefacts and in the training fingerprint, forcing retraining rather than silently reusing models trained before the candle-structure and optional microstructure feature contract.

| Feature family | Candidate features | Why test it | Main horizons |
|---|---|---|---|
| Taker pressure | 1/3/5/15/60-bar base-quantity and quote-notional imbalance; taker-buy share; CVD slope and acceleration | Distinguishes price movement accompanied by aggressive demand from a move with weak buying participation, while comparing quantity flow with traded notional | 5m–8h |
| Participation shock | Trade count; quote-volume surprise; relative volume against a time-of-day/day-of-week baseline; trade-arrival intensity | A sudden increase in participation can help identify an emerging event rather than a low-volume wick | 5m–24h |
| Breakout structure | Distance to rolling high/low; close location within candle range; body/wick ratios; range expansion; multi-window return acceleration | Describes whether a move is leaving a prior range and whether the candle closes near its high | 5m–4h |
| Volatility state | Realised volatility at 5/15/60-minute and 4/24-hour windows; upside/downside semivariance; ATR-normalised return; compression/expansion and jump scores | Helps estimate whether the market is entering a state where a 5% excursion is more plausible | 5m–8h (with slower context still required for 12h–24h) |
| Liquidity context | Spread in bps; quote depth proxy; volume-to-range and price-impact proxies | Helps discount apparent surges that occur in thin or expensive markets | All horizons |

### Priority 1 — Capture richer public Spot data

| Feature family | Candidate features | Implementation condition |
|---|---|---|
| Aggregate trade flow | CVD, buy/sell trade counts, trade-size distribution, large-trade share, flow persistence and price response per unit of signed volume | Subscribe only for an opportunity watchlist; retain exchange event time and receipt time |
| Order book | Top-5/top-10/top-20 quote-notional imbalance; future work includes microprice, depth-weighted OFI, depth slope and configured-order-size impact | The bounded local book is implemented using a REST snapshot plus sequenced Spot diff events; invalidate on any update-ID gap and resynchronise before emitting features |

The order book should not be treated as guaranteed executable liquidity. Displayed size can be cancelled before an order arrives. A stale or sequence-invalid book should produce missing/unavailable features and an execution-quality abstention, not a zero imbalance.

### Priority 2 — Market context and derivatives sidecar

- BTC and ETH returns, volatility and relative strength.
- Cross-sectional breadth: share of tracked assets rising, volume breadth and sector/category strength.
- Rolling beta/residual return versus BTC/ETH and lagged returns of liquid assets.
- Perpetual open-interest change, funding level/change, spot-perpetual basis, futures taker imbalance and liquidation intensity.

The current runtime is Binance Spot and the current strategy is LONG-only. Futures data should be an external context feed, not permission to submit futures orders. Open-interest growth is not inherently bullish or bearish; funding extremes are positioning context, not automatic reversal entries. Missing funding/OI must remain unavailable, not zero.

Funding-based volatility studies suggest possible use at longer horizons, but do not demonstrate an upward-direction signal for this model.

### Priority 3 — Slower external context

For 8h–24h experiments only, consider on-chain network activity and exchange flows, protocol fees/usage, token supply/unlock schedules, credible official news/event labels, options implied volatility and carefully quality-controlled attention measures. Options implied volatility is more naturally a volatility/risk feature than a directional LONG feature. News/social features need source provenance, first-seen timestamps, duplicate/bot filtering, entity matching and explicit protection against untrusted text being treated as software instructions.

## 5. Recommended feature definitions

For each completed candle with base volume V and taker-buy base volume B:

- buyShare = B / V
- signedFlow = 2B - V
- flowImbalance(n) = sum(signedFlow over n candles) / sum(base volume over n candles)

When source quantities are valid and total volume is positive, flowImbalance is bounded between -1 and +1. It is venue-specific; it must not be described as global market-wide order flow.

For relative volume, compare current completed-bar quote volume with a causal seasonal baseline for the same UTC time bucket and day type. Use a robust statistic such as a rolling median and median absolute deviation; do not compare a 03:00 UTC bar with a busy 14:00 UTC bar without seasonality adjustment.

For price structure, calculate rolling breakout distance and candle close-location value from completed OHLC data. Keep all transformations causal and normalise returns/ranges by lagged realised volatility or ATR where appropriate.

## 6. Calibration and evidence integrity

Temperature calibration must be fitted on earlier validation observations and checked on later, untouched observations. The trainer now fits directional/surge temperatures and the prediction interval on the earlier validation segment, purges fit examples whose forward outcome windows reach into the later segment, and calculates expected calibration error (ECE) and class counts only on that later audit segment. A model is marked calibrated only when both partitions meet their independent minimum sample and class-count requirements.

This is intentionally stricter: short or heavily overlapping validation histories will leave a horizon uncalibrated rather than allow an optimistic reliability score. Calibration-method version 1 artefacts are not eligible for promotion or runtime use; retrain them with the independent audit method.

### Label configuration provenance

The surge event uses the same initial stop fraction configured for paper position protection. Each model artefact stores a fingerprint of the target threshold, directional deadband, stop fraction and same-candle collision policy. The scheduled-training fingerprint includes that identity, so a change to `APP_STOP_LOSS_FRACTION` forces a fresh training cycle instead of reusing labels generated under a different stop. Runtime readiness also checks the fingerprint; an old model with unknown or mismatched label settings is not served.

## 7. Independent outcome samples

Row counts are not independent observations when adjacent labels use overlapping future price paths. The scheduled trainer now retains non-overlapping forward outcome windows per instrument and timeframe before temporal and instrument holdout splitting. Other instruments at the same timestamp remain eligible. The training summary reports raw labelled rows, retained non-overlapping rows, and rows purged because their forward outcomes overlap.

This intentionally reduces the available evidence for long horizons. A 24-hour target needs roughly a day between retained samples from the same instrument; a few weeks of one-minute candles cannot support thousands of independent 24-hour outcomes per asset. If retained counts fall below training, calibration or held-out promotion requirements, the horizon remains unavailable until more history accumulates. Do not lower those evidence gates merely to make a horizon trade.

## 8. Missing-feature semantics

Optional model inputs are no longer represented only by numeric zero. Feature schema version 3 adds an explicit `.is_missing` indicator for nullable base and provider features. A missing order-book reading is therefore distinguishable from a measured zero imbalance. Dynamic provider fields may also be absent at inference when the trained schema includes their missingness indicator. Dynamic predictor columns that were never observed in training are not added to the model.

Feature schema version 1/2 artefacts do not contain these indicators and are no longer eligible for promotion or runtime use. Direction calibration is separately audited from upward-surge probability; the direction head is not usable for directional decisions unless its own per-class count and one-vs-rest ECE gates pass. They remain in registry history but need retraining using schema version 3.

## 9. Paper holding-period alignment

Model-opened paper positions now carry a persisted horizon expiry at the exact forecast boundary: feature `as_of` plus the selected prediction horizon. The independent protective monitor closes the remaining position through a reduce-only market order when that timestamp is reached. Existing stop-loss, trailing-stop and take-profit triggers take precedence at the same observation. Manually opened and pre-existing positions without a known forecast horizon retain no inferred time exit.

This makes paper holding periods consistent with the outcome window used to evaluate the forecast. Before submitting an entry, the runtime also checks that the forecast window has not already expired; an otherwise-fresh feature set can still be too old for a short horizon. Expired signals are recorded as skipped executions rather than opened and immediately closed. This does not guarantee execution at the expiry price: the paper engine still needs a fresh ticker and applies its simulated fill assumptions.

## 10. Evaluation plan — how we decide a feature actually helps

1. **Freeze the target and baseline.** Preserve the current upward-only 5% future-high event definition for the first comparison. Keep the existing model and current feature set as the benchmark.
2. **Measure the event base rate.** Report positive/negative counts per horizon, asset and time period. Surge events may be rare; accuracy alone can look high when a model mostly predicts no surge.
3. **Add one family at a time.** Compare baseline, baseline + taker flow, baseline + participation, baseline + volatility, then tested interactions. Retain a feature only if its incremental benefit is repeatable.
4. **Keep time honest.** Use chronological folds, purge overlapping outcome windows, add embargo where needed, fit scaling/selection/calibration on training/validation only, and maintain an untouched final period.
5. **Test both asset and time generalisation.** Report per symbol, liquidity tier, horizon and volatility regime. Separate tests should hold out entire instruments; random row splits across the same coins are not evidence of cross-asset transfer.
6. **Evaluate the probabilities.** Report PR-AUC for the surge class, Brier score, log loss, reliability/calibration plots, precision and recall at the current 70% decision threshold, and the fraction of opportunities on which the model abstains.
7. **Evaluate the paper outcomes.** Record net P/L after simulated fees/slippage, false-surge frequency, average favourable/adverse excursion, time-to-surge, holding time, turnover, drawdown and cost per captured event.
8. **Control multiple testing.** Log every feature/model/parameter trial, including rejected trials. Use stability/ablation tests and selection-bias-aware checks such as Probability of Backtest Overfitting or Deflated Sharpe Ratio where enough trials exist.
9. **Promote only incremental winners.** A feature family is not approved because it looks intuitive or ranks highly in one SHAP chart. It must improve held-out probability/distribution quality or after-cost economic value without degrading key regimes/assets.

### Important target diagnostic

The current label is a first-passage event: the +5% target must be observed before the configured fixed stop. A same-candle target/stop collision is labelled negative. The stop fraction, target fraction, directional deadband and same-candle policy are fingerprinted into each newly trained model artefact. Changing any of these settings forces retraining, and the runtime router refuses to serve an active model whose label fingerprint differs from the current configuration.

This is more conservative than a maximum-high-only label, but it is not a full execution-path simulation. In particular, it does not model a trailing stop being activated and ratcheting intrabar after the +5% event, nor does it reconstruct bid/ask execution, fees, slippage, partial fills or the five-second observation delay. Continue to report time-to-first target, maximum adverse excursion before/after target, trailing-stop outcomes, horizon-close return and realised paper exits. These diagnostics reveal whether the model identifies a tradable path rather than merely a target touch.

## 11. Resource-aware implementation sequence

- **Broad scan:** existing candles plus taker-flow, participation, volatility, spread and data-quality features on the normal rolling universe.
- **Opportunity watchlist:** subscribe to aggregate trades and order books only for instruments selected by a configurable scanner. Do not open hundreds of high-rate streams by default.
- **Advanced enrichment:** futures, on-chain, options and news only when source coverage, history, terms, timestamps and incremental value are established.
- **Training:** train challengers separately from latency-sensitive paper cycles; version the full feature schema and source lineage with each artefact.

This sequence is designed for the current Ubuntu/local-first application and avoids assuming paid feeds or hosted AI services are already connected.

## 12. References

1. Pindza, E. (2026), “Microstructure alpha: hierarchical learning and cross-asset transfer in cryptocurrency markets,” *Frontiers in Blockchain*, published 11 June 2026. https://doi.org/10.3389/fbloc.2026.1811716
2. Anastasopoulos, A., Gradojevic, N., Liu, F., Maynard, A. and Tsiakas, I. (2026), “Order flow and cryptocurrency returns,” *Journal of Financial Markets*, 79, 101047. https://doi.org/10.1016/j.finmar.2026.101047
3. Kim, D.-H. (2026), “Perpetual futures as predictors of Bitcoin volatility,” *Journal of Empirical Finance*, 101779. https://doi.org/10.1016/j.jempfin.2026.101779
4. Li, X., Liu, Z., Liu, Y., Zhu, S. and Yan, J. (2026), “Predicting cryptocurrency returns with machine learning: Evidence from high-dimensional factor modeling,” *Pacific-Basin Finance Journal*, 96, 103033. https://doi.org/10.1016/j.pacfin.2025.103033
5. Guo, L., Sang, B., Tu, J. and Wang, Y. (2024), “Cross-cryptocurrency return predictability,” *Journal of Economic Dynamics and Control*, 163, 104863. https://doi.org/10.1016/j.jedc.2024.104863
6. Zaremba, A., Bilgin, M. H., Long, H., Mercik, A. and Szczygielski, J. J. (2021), “Up or down? Short-term reversal, momentum, and liquidity effects in cryptocurrency markets,” *International Review of Financial Analysis*, 78, 101908. https://doi.org/10.1016/j.irfa.2021.101908
7. Jaquart, P., Dann, D. and Weinhardt, C. (2021), “Short-term bitcoin market prediction via machine learning,” *The Journal of Finance and Data Science*, 7, 45–66. https://doi.org/10.1016/j.jfds.2021.03.001
8. Bergsli, L. Ø., Lind, A. F., Molnár, P. and Polasik, M. (2022), “Forecasting volatility of Bitcoin,” *Research in International Business and Finance*, 59, 101540. https://doi.org/10.1016/j.ribaf.2021.101540

## 13. Execution-cost evidence required for promotion

A held-out model score is not an economic result. The evaluator now withholds estimated_net_strategy_mean_return and estimated_net_strategy_positive_rate unless every selected 70%-threshold surge signal has a point-in-time spread observation. It does not silently treat missing spread as zero. When available, the accepted spread source is either the validated core spread field or the canonical provider feature execution.spread_percent (full bid/ask spread in percent, available no later than the feature timestamp).

The default promotion gate requires at least five held-out selected surge signals, complete spread coverage across those signals, and positive mean return after two-sided fees, configured slippage and the observed spread. Legacy active models that lack this evidence are archived when the registry is opened and cannot be routed. These conditions are evidence gates, not a profitability guarantee: the spread can change between feature time and fill time, and the paper fill model remains an approximation.

The current historical training builder primarily replays completed candles and does not reconstruct historical bid/ask quotes. Do not use a candle-range proxy as though it were an observed spread. The optional Binance Spot capture persists timestamped aggregate-trade and best-bid/ask buckets and exposes their spread through spot_flow.spread_percent. The separate opt-in level-two feed now reconstructs the local book from a REST snapshot and sequenced @depth diff updates, resynchronises after update-ID gaps and exposes point-in-time top-5/top-10/top-20 quote-notional imbalance under the spot_depth namespace. Both feeds are forward-only; neither reconstructs historical quotes or depth. Until their coverage and incremental value are demonstrated on held-out data, no promoted LONG model is preferable to a model whose estimated costs are understated.

**Interpretation:** these papers use different assets, venues, sampling rates, labels, horizons, costs and evaluation designs. Their published rankings are hypotheses for this project, not expected accuracy gains or return forecasts.


## 14. Binance Spot microstructure capture — first increment

The first public microstructure capture increment is implemented as an explicit, bounded watchlist, disabled by default:

- `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED=true`
- `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS=BTC/USDT,ETH/USDT`
- Optional `MARKET_DATA_SPOT_MICROSTRUCTURE_BATCH_SIZE` controls persistence batch size.

The runtime opens combined public `@aggTrade` and `@bookTicker` streams only for the configured instruments (maximum 10). In-memory aggregation produces one persisted `spot_microstructure_<timeframe>` observation per instrument and candle interval. Every record retains its observation timestamp, bucket start, completeness marker, aggressive buyer/seller base and quote volume, aggregate-trade count, underlying trade count, latest price, best bid/ask, displayed top-level quantities, book update ID and quote observation time. Aggregate trade direction uses Binance's maker flag rather than candle colour.

The `SpotMicrostructureFeatureProvider` exposes fully covered 1/3/5/15/60/240/480-bar quote imbalance, buyer quote fraction and trade count, plus fresh spread and top-of-book imbalance. It also exposes a 3/5/15/60-bar sell-absorption candidate: net aggressive-sell quote-notional pressure is combined with the downside price move over the exact same completed candle window. The score is `sell_pressure² / (sell_pressure + downside_move)`, where both terms are fractions; it is bounded between zero and one and does not infer hidden buyers. High values mean substantial net aggressive selling occurred with relatively little observed downside price response. Only complete flow buckets, valid non-negative buyer/seller notionals and a candle window whose open timestamps exactly match the flow buckets produce a value. A missing, stale, incomplete or non-contiguous input remains `None`, never zero. The first connection bucket and buckets interrupted by a reconnect are dropped rather than persisted, preventing a partial row from replacing a previously complete observation. Stored observation timestamps are used for point-in-time filtering.

The `SpotDepthFeatureProvider` exposes 1/3/5/15/60/240/480-bar top-5/top-10/top-20 bid-versus-ask quote-notional imbalance and sequence-coverage ratios. Every bucket in a feature window must be complete and sequence-valid; depth levels are not treated as executable liquidity or a market-impact guarantee. The depth adapter waits for a buffered diff event to bridge the REST snapshot update ID and applies only contiguous `U/u` update ranges. A gap or disconnect invalidates the affected bucket and starts a new snapshot synchronisation.

The feature definition is now version 7; older v6 and earlier models are ineligible and require retraining. Historical training slices the sorted observation history to each bounded candle lookback using binary search, avoiding a full-history scan for every sampled feature snapshot. For full five-minute 208-day training coverage, raise the per-instrument observation cap from 5,000 to 60,000 for one feed or 120,000 when both flow and depth are enabled, after checking local memory and disk capacity.

**Limitations and next depth step:** both feeds are forward-only and have no historical backfill. `@bookTicker` remains best-bid/ask only. The separate `@depth@100ms` feed now builds a bounded local book from a REST snapshot plus buffered diff events, checks the first update-ID bridge and contiguous `U/u` ranges, and resynchronises after gaps or disconnects. Only completed bars flagged sequence-complete are eligible; the feed reports top-level notional imbalance rather than a guaranteed executable-liquidity estimate. Further work should evaluate depth coverage, snapshot resynchronisation rate, request-weight use, deeper book metrics, order-size impact proxies, sell-absorption coverage and grouped feature ablations before treating any microstructure metric as a durable predictive edge.



## 18. Sell absorption as an early LONG-surge candidate

The current Spot flow provider already retains aggressive buyer/seller quote-notional volume from Binance `aggTrade` records. Market-feature definition v7 adds an explicitly derived interaction between net aggressive selling and downside price impact over the same 3/5/15/60-bar windows.

For a complete aligned window:

`sell_pressure = max(0, (seller_quote - buyer_quote) / (seller_quote + buyer_quote))`

`downside_move = max(0, (first_candle_open - last_candle_close) / first_candle_open)`

`sell_absorption_score = sell_pressure^2 / (sell_pressure + downside_move)`

When the denominator is zero the score is zero. The score is bounded by the net sell-pressure fraction. A high value indicates relatively strong net aggressive selling with limited downside price response; a low value indicates little net selling pressure or a downside move that is large relative to the sell pressure. This is a *candidate absorption proxy*, not proof of passive buyer identity, a reversal, or a future surge.

The feature is emitted only when every expected Spot flow bucket is complete, buyer/seller quote notionals are finite and non-negative, and the price candle open times exactly match those same bucket starts. Missing or misaligned flow/price evidence is `None`. It is namespaced under `spot_flow`, so it participates in the existing Spot-flow feature ablation without adding a new runtime toggle or a separate model. PR #58 adds tests for flat-price absorption, sell pressure with material downside impact, zero net sell pressure, missing notionals and time misalignment.

**Research acceptance:** compare the existing `spot_flow` group with/without the new feature on identical purged chronological partitions, then assess incremental early-surge and after-cost value over multiple future windows and unseen instruments. The feed is forward-only; the feature will not exist in the owner's historical database until Spot microstructure capture has run for sufficient complete coverage. Do not lower spread or promotion requirements to manufacture an apparent lift.
