# Deep Feature and Model Analysis — Upward Surge First

**Research cut-off:** 12 December 2026  
**Scope:** Source-code and research-document audit of main, with an evidence-led programme for long-surge forecasting and secondary downside/direction detection.  
**Implementation status:** PR #36 is merged into `main` (feature merge commit `da3478d`). Main includes causal candle/flow/volatility features under market-feature definition v4, fit-only sampling after non-overlap purging and chronological splitting, the paper-exit-aligned v4 payoff target, independent direction calibration and selected-signal after-cost diagnostics. The 5-minute default, timeframe-bound model artifacts and matching feature-age policy are implemented in this development change; the 5m series and retrained models have not yet been validated on the owner's local PC. The 60,000-candle setting is an example target; expanding the local market database requires a disk-space check and backup. The opt-in grouped feature-ablation runner uses identical purged chronological partitions. Historical order-book replay and hard economic promotion gates remain outstanding.

## 1. Executive conclusion

The system has the right high-level objective: forecast an upward price excursion, then submit a LONG paper proposal only when the forecast is calibrated, expected edge covers estimated round-trip costs, and the independent risk gate approves. It already has several important safeguards: completed-candle inputs, point-in-time feature timestamps, gap-aware outcomes, non-overlapping samples, chronological fitting/calibration, an unseen-instrument holdout, versioned artifacts and a paper-only execution boundary.

However, the current implementation is not yet a proven early long-surge detector. The key constraints are not solved by adding a large number of indicators. They are:

1. Main's feature definition has 240/480-bar price structure, quote-flow and volatility context, with up to 1,000 candles in live inference. With the proposed 5-minute base timeframe, 240/480 bars span 20h/40h, not 4h/8h. It still does not represent a full multi-day regime for the longest horizons.
2. The former early timestamp cap discarded most high-frequency rows. The trainer now purges overlapping labels and splits chronologically before a 30,000-row, per-instrument-balanced fit-only cap; calibration and test rows retain natural prevalence. Local retained cadence still needs measuring.
3. The 5-minute branch uses a 60,000-candle target (~208.3 days), which materially increases calendar coverage for 18–24h independent samples. The earlier 1-minute counts in this document describe the previous configuration only. Gaps, instrument eligibility and event balance may still leave a horizon below its promotion gates.
4. The surge event and return objectives are now better aligned: the return head predicts gross return from a replay of the configured LONG protective-exit path, not only the horizon-end close. Five-minute OHLC remains an approximation of actual fills.
5. Only one production model family is fitted. Direction calibration now has separate ECE and up/down/neutral audit counts; directional decisions abstain unless their own audit passes. The default shortest horizon is 15m rather than one 5m bar; a separate downside-barrier model remains a future improvement.
6. Evaluation now reports gross and estimated after-fee/slippage returns for signals selected at the live 70% surge threshold, plus point-in-time spread coverage. These economic diagnostics are not yet hard promotion gates, and historical spread coverage may be absent.
7. The code path does not currently give the model a reliable historical and live order-book feature stream.

**Main recommendation:** keep the current linear model as a baseline; do not weaken its promotion gates. Main now contains the first repairs to sample coverage, feature context, payoff alignment and direction calibration. Next, use the owner's local SQLite history to quantify retained samples, run grouped feature ablations and compare after-cost results across time periods, instruments and regimes. Add only features that deliver incremental held-out value.

This document distinguishes code facts, mathematical implications of configured limits, research hypotheses and things that still require a local-data experiment.

## 2. What the current system actually models

### 2.1 Primary long-surge target

Surge-label v4 is positive when a future candle high reaches 5% above the simulated entry before the configured initial stop is reached, within the selected horizon. Historical entry is approximated by the first future completed candle open, not the already-completed feature candle close. Large downward moves are not surges. Where a single OHLC candle touches both the upper target and the stop, the implementation resolves the ambiguity conservatively as stop-first.

The configured horizons are 5m, 30m, 1h, 4h, 8h, 12h, 18h and 24h. Each horizon has its own candidate and promotion outcome.

This is an event-probability target: it asks whether the upper barrier is touched before the lower barrier. It is not, by itself, a complete forecast of the profit earned by a paper position.

**Research-only early-entry timing target (new development on `feat/early-entry-outcome-research`):** a successful surge is additionally classified as *early* when the conservative candle-resolution upper bound for time-to-surge is no greater than one third of the forecast horizon. For example, the first 5-minute candle of a 15-minute forecast is within the early window. The definition uses the recorded candle close as an upper bound because OHLC data does not reveal the exact intrabar hit time. This derived label does not change surge-label v4, model inputs, production decisions or promotion gates.

### 2.2 Current prediction heads

The current linear artifact fits three outputs from a shared input vector:

- A three-class softmax classifier for LONG, SHORT and NO_TRADE, where direction is determined from the horizon-end close return relative to a deadband.
- A binary classifier for the upward +5%-before-stop event.
- A linear regression for gross return under the configured paper LONG stop/trailing/horizon exit path; inference-time fees and slippage are deducted separately by the decision policy.

The inference result exposes probability_up, probability_down, surge_probability, expected_return and a return interval. The router selects a compatible active model independently for each horizon.

### 2.3 Features already present

The base feature vector includes:

- 1- and 3-candle returns.
- SMA(5) and SMA(20) distances from the latest close.
- RSI(14), ATR(14), 20-return realised volatility and a 20-candle volume ratio.
- Spread, order-book quantity imbalance, trend regime, volatility regime, trend strength, context confidence and data-quality score.
- Explicit missingness indicators for nullable feature columns.

The Spot candle feature engine also derives, when the underlying fields are available:

- Taker-buy base-volume and quote-notional imbalance over 1, 3, 5, 15, 60, 240 and 480 candles, with explicit availability flags.
- A 20-candle trade-count ratio and quote-volume ratios over 20, 240 and 480 candles.
- Quote-flow acceleration between adjacent short/medium/long windows, positive-flow persistence, and candidate price/flow absorption interactions.
- Multi-window returns, range position, prior-resistance breakout distance, range compression, candle body/wick/close-location ratios, and 5/15/60/240/480-candle realised volatility.

The added families are namespaced additional features and are versioned by market-feature definition v4. Their predictive value is not established until grouped ablations run on local data.

The last three sets are real measurements from Binance candle fields, not estimated from candle colour. Binance documents quote volume, trade count, taker-buy base and taker-buy quote volume in its Spot kline payload: https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md

### 2.4 Important distinction: implemented, collected and actually used

A feature being defined in the feature engine does not mean it is reliably present in both historical training and live inference.

The scheduled historical builder constructs features from candle history and stored observations. It does not pass historical ticker or order-book snapshots to the built-in feature engine. The regular market cycle fetches candles and a fresh ticker, but the feature engine correctly rejects ticker/order-book observations newer than the latest completed candle. The normal cycle does not currently fetch a reconstructed order book for each model feature timestamp.

Consequently:

- Spread and the built-in order-book imbalance may be missing in model feature vectors, unless a historical provider has separately supplied point-in-time values.
- The simple REST order-book snapshot method is not equivalent to a maintained, sequenced local order book.
- A valid order-book signal needs historical snapshots/events and a point-in-time replay that reproduces the book state known at each prediction timestamp.

This is deliberate point-in-time protection, not a reason to attach a newer ticker to an old feature timestamp.

## 3. Highest-priority implementation and research findings

### Finding A — multi-hour context is improved but still incomplete for 12–24h forecasts

The previous 1-minute configuration's 100-candle lookback represented about 100 minutes. The current 480-candle training lookback and 240/480-bar features are timeframe-relative: at 5m they represent 40h and 20h/40h. Live inference retains up to 1,000 completed 5-minute candles (about 3.47 days), within the Binance per-request kline limit. The 60,000-candle bootstrap/training target represents about 208.3 days.

This is materially better context for 4h–8h moves and supplies a longer sample history for 18h–24h labels. It still does not give the longest horizons a full 24h or multi-day feature context; a 24h outcome horizon is not automatically a 24h input window.

**Remaining change:** add slower 12h/24h context via efficient causal resampling or higher-timeframe candle series, and benchmark the CPU/storage cost before enabling it for every instrument.

### Finding B — the 5m-to-1h training rows are being sampled much too sparsely

The prior implementation divided a 5,000-example-per-horizon cap by the selected instrument count, sampled each instrument before the non-overlap purge, and then could not recover discarded short-horizon precursor rows.

**Merged correction:** labels are now built from the full valid candle history, overlapping outcomes are purged, and chronological plus instrument partitions are created before any sample cap is applied. Only the fit partition is capped (30,000 rows by default), with a proportional per-instrument quota and even time coverage within each instrument. Validation, calibration audit and held-out test rows are not passed through this sampler, so their class prevalence remains natural.

This removes the specific early-sampling bug and increases fit coverage substantially. It does not prove the 30,000 cap is optimal: with a large cross-asset batch it can still leave multi-minute gaps between fit observations. The actual retained cadence and class counts must be inspected by horizon on local data.

**Remaining work:** compare several fit caps and sampling cadences using identical temporal partitions, and consider event-aware fit weighting only with a calibration method that can correct for any sampling-induced prior shift. Never balance calibration or test data or report metrics from an artificially balanced test set as live probabilities.

### Finding C — longest horizons are sample-constrained by the current history window

The owner-provided runtime configuration at the last project checkpoint used approximately 30,000 one-minute candles and a training batch of 30 instruments. That is a historical 1m checkpoint, not the current 5m dataset. The 5m branch targets 60,000 bars (about 208.3 days) and retains a 30-instrument example training batch. The source configuration's default batch is 10; the following 5m coverage calculation uses the owner-reported batch of 30 and the configured 1,000 minimum labelled-example threshold.

Sixty thousand 5-minute candles cover about 208.3 days. With non-overlapping forward outcome windows, the rough theoretical upper bound per instrument is:

| Horizon | Approximate independent windows per instrument | Approximate total across 30 instruments |
|---|---:|---:|
| 15m | 20,000 | 600,000 |
| 30m | 10,000 | 300,000 |
| 1h | 5,000 | 150,000 |
| 4h | 1,250 | 37,500 |
| 8h | 625 | 18,750 |
| 12h | 416 | 12,480 |
| 18h | 277 | 8,310 |
| 24h | 208 | 6,240 |

These are upper-bound arithmetic estimates, not actual sample counts. Incomplete trailing horizons, unresolved gaps, verified inactivity, label events, asset eligibility and any further sampling reduce the real number.

With 60,000 5m candles and 30 instruments, the rough upper bound is about 6,240 non-overlapping 24h samples before instrument holdout and temporal test partitioning. That can make the 24h gate arithmetically reachable, but gaps, the actual instrument eligibility, event balance and held-out test counts can still block promotion. Do not treat the upper bound as an achieved count or lower the evidence gates to force readiness.

**Required change:** expand the training history window and, where resource budgets allow, the number of instruments used across training runs. A 60–90 day window is a reasonable next experiment for increasing long-horizon coverage; more regimes and longer history may still be required. Before changing the local environment, inspect its actual values and measure the HDD's retained per-horizon counts.

### Finding D — the surge label and expected-return output are now aligned to the paper exit path

The surge head predicts whether +5% was touched before the initial stop at any time during the horizon.

The return head now predicts gross return under the configured paper LONG protective-exit path, not only the final close-to-close return at the horizon boundary. A move that reaches the target early and later retraces is evaluated using the simulated stop/trailing exit rather than its final close alone.

**Working-branch correction:** the labeler now uses the first future candle open as its entry proxy, records a candle-resolution time-to-surge upper bound, and simulates gross LONG return under the current paper stop/trailing/horizon exit path. The regression head and interval residuals train against that strategy-aligned return. Current estimated fees and slippage are deducted separately by the decision engine, avoiding double-counting costs. The same-candle path is intentionally conservative: initial stops are checked before targets, and a new trailing stop can be hit in the same candle under an adverse high-then-low assumption.

On a 5-minute base timeframe this is a coarser OHLC approximation. Same-bar target/stop collisions are resolved stop-first, which is deliberately conservative but can discard genuine surges whose intrabar ordering is unknown. It cannot establish the exact five-second runtime fill, intrabar sequencing, spread crossing, partial fills or gap slippage. Those require tick/trade replay or dedicated paper-fill calibration. The gross-return label is therefore more aligned than horizon-end close regression, but not a claim of exact realised profitability.

### Finding E — direction outputs now carry independent calibration state

The former implementation shared an artifact-level calibrated flag whose promotion criteria were based mainly on upward-surge probability. PR #36 adds a separate later-audit one-vs-rest ECE, per-class fit/audit counts and `direction_calibrated` state. Directional decision mode abstains unless each class has adequate fit and untouched-audit samples and its reliability audit passes. Surge-only LONG mode remains independent of direction calibration.

**Remaining work:** evaluate the direction head's held-out Brier/reliability by instrument and regime, and consider a separately trained downside-barrier head rather than assuming terminal direction is an adequate risk veto.

### Finding F — selected-signal after-cost diagnostics exist, but promotion still needs economic gates

The evaluator now uses the live 70% surge threshold for precision/recall and records selected-signal count, mean gross strategy-path return, and an estimated after-fee/slippage return. It includes point-in-time spread when a historical spread feature exists and separately counts selected signals with spread data. The training fee/slippage assumptions are fingerprinted so changing them triggers retraining.

Historical feature construction currently does not populate spread from a point-in-time historical ticker/book stream. A selected signal without spread data is therefore costed at fees and slippage only; the spread-coverage count makes that limitation visible. Do not call this a complete net-profit result.

The current promotion policy still does not require positive economic expectancy or a minimum spread-coverage rate. Passing current promotion metrics is not proof of an executable profitable strategy.

**Remaining change:** add PR-AUC and per-instrument/regime selected-trade economics; then require adequate signal count, spread/fill coverage and positive after-cost expectancy on an untouched replay before economic approval.

### Finding G — current candle-derived flow is useful, but it is not the whole order flow

The current feature definition now includes base/quote imbalance over 1/3/5/15/60/240/480 bars, flow changes between adjacent windows, five-bar positive-flow persistence, quote-volume ratios and price/flow absorption candidates. These are still completed-candle aggregates, not event-level order flow. The trade-count ratio is a simple previous-20-bar average, not a robust time-of-day baseline.

**Remaining change:** ablate the new flow features against the base model; add cumulative volume delta, trade-size distribution, large-trade share and price response per unit of signed flow when event-level history is available. Add a robust seasonal relative-volume score based on the same UTC time bucket/day type, with causal history only.

### Finding H — order-book snapshots need a proper historical and live lifecycle

The current order-book snapshot object calculates a simple raw quantity imbalance over returned levels. The Binance Spot adapter can fetch a REST depth snapshot, but the code does not currently maintain the sequenced local book needed to derive reliable order-flow imbalance (OFI), cancellations, depth depletion and replenishment.

Binance's documented reconstruction process requires buffering events, obtaining a snapshot, applying events in update-ID order, and restarting after sequence gaps. A stale or invalid book must be marked unavailable, never treated as neutral pressure. Documentation: https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md

**Required change:** first archive a point-in-time book state or the event stream with sequence validation. Then test multi-level bid/ask notional imbalance, OFI, microprice, spread, depth slope, depth replenishment and price impact at the intended paper order size. Only add these features after historical replay is correct.

## 4. What might actually precede an upward surge?

There is no single indicator that reliably says “a surge is about to happen”. The strongest candidates are conditional combinations. The following are testable hypotheses, not approved trading rules.

### 4.1 Early accumulation / pre-breakout watch state

Potential evidence to investigate:

- Price has spent time in a relatively compressed range and is not already far above its recent value.
- Downside attempts stop making progress; lows are held or reclaimed.
- Aggressive sell flow weakens or price stops falling despite persistent selling, suggesting that sell pressure may be getting absorbed.
- Taker-buy quote imbalance then turns positive and strengthens across short windows, rather than flashing positive for one candle.
- Participation begins increasing relative to that instrument's own time-of-day baseline.
- The instrument starts outperforming BTC/ETH or the broader tracked universe.

This is the phase most relevant to entering before a visible breakout. It is also the phase with the most ambiguous evidence: compressed price action can resolve either way, and apparent absorption can persist for a long time. The model must measure whether these states actually precede target hits more often than comparable control periods.

### 4.2 Confirmed breakout / continuation state

A more confirmed, but potentially later, signal is a combination of:

- A close above a rolling local resistance/high, with the break large enough relative to recent volatility to be meaningful.
- Positive taker-buy quote imbalance persisting across several windows.
- Relative quote-volume and trade-count expansion.
- A candle closing toward the top of its range, with limited upper-wick rejection.
- Price responding positively to signed buy flow rather than repeatedly stalling.
- A tight, usable spread and sufficient ask-side depth/liquidity for the intended paper order.
- Supportive BTC/ETH context and broad participation, or demonstrable relative strength when the wider market is flat.

The important confirmation is not “the candle is green”. It is that price is moving through a meaningful structure level with real executed participation and acceptable liquidity.

### 4.3 Exhaustion / late-entry warning

Avoid interpreting these as bullish confirmation by themselves:

- Price has already travelled a large distance relative to its ATR or recent range.
- Buy imbalance remains high but price stops making progress, closes with repeated upper wicks or fails several resistance tests.
- Quote volume rises while price impact per unit of buying falls.
- Volatility and spread expand together.
- The instrument underperforms the market while its price is still rising.
- Derivatives positioning becomes crowded in the same direction.

Strong taker-buy flow with no upside price response can indicate passive supply absorbing aggressive buyers. It is not automatically accumulation. Conversely, heavy selling with little further downside and improving bid support can indicate sell-pressure absorption. These relationships need the price response and subsequent path, not just the signed-flow value.

### 4.4 Downside / bearish-risk state

A plausible bearish-risk combination is:

- Persistent negative taker-buy imbalance (net aggressive selling) and a falling CVD slope.
- A support/range-low break that closes near the candle low.
- Increasing downside semivariance or range expansion.
- Rising spread, declining bid depth or negative OFI when a valid local book is available.
- Weak relative performance versus BTC/ETH and deteriorating market breadth.
- A price decline confirmed by spot flow rather than being only a derivatives mark/basis dislocation.

This should first inform a downside-risk estimate and help avoid poor LONG entries. A true SHORT model requires an independently defined downside-event target, independently calibrated direction probabilities and a venue/product that explicitly supports short exposure. No short execution is part of this research phase.

### 4.5 Short squeeze is an upward-surge scenario, not a short signal

Crowded short positioning can contribute to an upward squeeze only when combined with evidence of upward spot demand, price reversal/breakout and liquidity conditions that can force short covering. Negative funding or open-interest growth alone is not a reliable upward signal. Open interest always has both long and short sides.

## 5. Feature programme — ranked by value and data readiness

### Priority 0 — improve use of existing candle data

| Family | Candidate features | Why it matters | Current status |
|---|---|---|---|
| Multi-window price structure | Returns, range position, prior-resistance breakout distance over 5/15/30/60 candles; candle body/wick ratios and close location | Distinguishes early strength, confirmed breakout and exhaustion | Implemented as causal namespaced features in market-feature definition v4; grouped ablation pending |
| Executed flow | Base/quote imbalance; short-vs-long quote-flow change; positive-flow persistence; candidate price/flow absorption; quote-volume ratio | Measures who is crossing the spread and whether that pressure moves price | 1/3/5/15/60/240/480 flow, acceleration, persistence and candidate absorption features implemented in v4; CVD/trade-size history still absent |
| Participation shock | Quote-volume surprise, trade-count surprise, median trade size and robust relative-volume score | Helps separate a meaningful move from a thin wick or ordinary time-of-day activity | Current trade-count ratio is a simple previous-20-bar average; no seasonal baseline |
| Volatility state | Multi-window realised volatility, range estimators, upside/downside semivariance, volatility percentile, compression/expansion and jump scores | Measures move potential and risk without pretending volatility alone predicts direction | RV5/15/20/60/240/480 and compression ratios through 480 bars implemented; semivariance, percentiles and jump scores remain open |
| Cross-asset context | BTC/ETH lagged returns, breadth, relative strength and residual return after market beta | Tests whether a coin is moving on its own demand or merely following the market | Not currently a built-in feature family |

These can be derived from the stored candles without introducing a new external data provider. The key work is correct causal definitions, feature versioning and an ablation report—not simply adding a large indicator library.

### Priority 1 — improve liquidity and order-flow measurement

After the book stream and historical replay are correct:

- Multi-level bid/ask notional depth.
- Depth-weighted imbalance and OFI.
- Microprice deviation from mid-price.
- Add/cancel/trade event rates and cancellation/addition ratio.
- Bid/ask depth depletion and replenishment.
- Spread changes, liquidity gaps and estimated impact at the intended paper order size.
- Flow price-impact and absorption proxies.

### Priority 2 — derivatives positioning as context

Only after the Spot baseline is measured, investigate public futures context such as open-interest change, funding, spot-perpetual basis, taker imbalance and liquidation bursts. Preserve exact contract, source and event-time semantics. These are not standalone LONG/SHORT signals, and they do not authorise futures execution.

### Priority 3 — slower or external context

On-chain, options, news, social, token unlock and macro features should come later. They are more useful for selected longer horizons and event context than for an unproven 5-minute entry edge. Each provider requires historical point-in-time values, first-seen timestamps, revision history, reliability checks and a measured incremental improvement before it is accepted.

## 6. Model architecture — what to test next

### Keep the current linear model as the benchmark

The current custom regularised linear model is valuable because it is deterministic, CPU-light and relatively interpretable. It should remain the baseline that every challenger must beat.

### Add challengers one at a time

1. A stronger regularised statistical baseline (for example Elastic Net / logistic and a generalised additive model) to capture stable nonlinear feature effects without a large model.
2. One tightly constrained tree-based challenger, such as a shallow boosted-tree model, only after the baseline dataset and validation are sound.
3. Regime-conditioned models or expert groups only if grouped ablations show that different market states genuinely need different relationships.
4. Sequence/deep models only if archived event-level data is available and simpler models establish a meaningful ceiling.

A model family is not better because it is more complex. A 2026 Binance-minute study used more than 3.4 million observations across six major coins and found that microstructure variables contained weak information, but its boosted model overfit under purged walk-forward evaluation and tested strategies did not survive realistic exchange fees. It also found limited transfer between different cryptoassets. Its target was a five-minute forward return, not this system's +5%-before-stop event, so treat it as a cautionary comparison rather than a direct performance estimate: https://doi.org/10.3389/fbloc.2026.1811716

### Separate the output heads and their acceptance evidence

Recommended model outputs per instrument/horizon:

- Upward +5%-before-stop probability.
- Downside barrier/event probability.
- Positive / neutral / negative terminal direction probabilities.
- Expected net return under the actual LONG paper exit policy.
- Expected MFE and MAE or their calibrated quantiles.
- Time-to-target / probability of target being reached within sub-windows.
- Uncertainty and data-quality/feature-availability state.

Each head needs its own calibration and held-out diagnostics. An upward-surge model can be ready while directional or downside outputs remain experimental. Do not expose one shared calibrated flag as proof that every output is calibrated.

A SHORT research model should have a clear downside barrier/exit definition. Until independently promoted, use it only as a bearish-risk warning that can veto or reduce LONG conviction.

### Meta-models need honest out-of-fold inputs

If specialist models for price, flow, volatility, cross-market context or order-book state are later combined, the meta-model must train only on time-ordered out-of-fold forecasts from experts that did not see the same target rows. In-sample expert predictions would make a stacked model look better than it is.

## 7. Required experiment design: prove which features matter

The next meaningful output should be a repeatable experiment report, per horizon. It should not be a dashboard of feature weights alone.

### 7.1 Baseline and ablations

For every configured horizon, train and evaluate the same temporal partitions for:

1. Current base features only.
2. Base + existing base/quote flow features.
3. Base + multi-window price structure.
4. Base + participation and seasonality features.
5. Base + multi-window volatility features.
6. Base + cross-asset context.
7. The best supported combinations and selected interactions.

A feature family is accepted only when it adds incremental out-of-sample value beyond the base model, not because it has a large coefficient or SHAP value in one fitted model.

### 7.2 Validation splits

Maintain purged chronological validation. Improve the evaluation design so two distinct questions are measured separately:

- **Future-time generalisation:** later unseen time periods on instruments that were available during training.
- **Unseen-instrument generalisation:** instruments excluded from fitting and calibration.

Then report their joint performance as an additional stress test. Also break results down by instrument, liquidity tier, quote asset, volatility regime and broad market direction.

Use several rolling walk-forward windows spanning different market states and preserve a final untouched period. Maintain an experiment registry of every attempted family, parameter set and model. Use selection-bias controls such as Probability of Backtest Overfitting / combinatorially symmetric cross-validation and Deflated Sharpe Ratio where strategy selection is performed.

### 7.3 Predictive and calibration metrics

At minimum report:

- Positive surge prevalence and positive/negative counts.
- Early-surge prevalence, share of successful surges reached within the first third of the horizon, and median time-to-surge.
- PR-AUC, precision, recall and false-positive rate.
- Precision/recall and coverage at the actual 0.70 surge-entry threshold, plus a threshold curve.
- Brier score, Brier skill versus a prior calculated on training data, log loss and calibration reliability bins.
- Top-probability bucket hit rate and realised outcomes.
- Metrics by horizon, instrument, regime and liquidity tier.
- Confidence intervals or uncertainty around the estimates.

Do not use an artificially balanced calibration/test set. The live universe has the natural event prevalence, and calibrated probabilities must represent that prevalence.

### 7.4 Economic and entry-timing metrics

Replay the exact paper policy, using historically plausible entry timing and costs:

- Net expectancy per entry and distribution of net returns.
- Share of entries that reach the +5% target before stop.
- MFE, MAE and time-to-target.
- Return captured after the entry (not movement that happened before it).
- Profit factor, drawdown, turnover and holding time.
- Fees, bid/ask spread, slippage, latency and price impact.
- Sensitivity to worse fills and missed/partial entries.
- Results for the pre-breakout watch state versus confirmed-breakout entries.

This directly tests “get in with low and sell high”. Optimising only surge recall could create many late or uneconomic entries. The held-out diagnostics now also report the fraction of selected surge-threshold signals whose realised outcome was an early surge. This is a diagnostic of the existing signal, not an early-surge model precision score. The next modelling step should predict the early target directly and compare its incremental value on identical purged chronological partitions.

### 7.5 Feature diagnostics

For each feature and family:

- Report missingness, data coverage, distribution and staleness.
- Check redundancy/correlation with existing features.
- Run grouped ablation and held-out permutation tests.
- Track sign/importance stability across time windows and assets.
- Check monotonic or conditional relationships only where justified by data.
- Record the exact feature definition/version, units, source and prediction-time availability.

SHAP and fitted coefficients are diagnostics—not causal proof and not sufficient for feature acceptance.

## 8. Changes required before trusting a SHORT probability

The present direction label uses horizon-end close return. That is not the same as “price falls by a meaningful amount before it rallies”, just as the current surge label is not the same as terminal return.

For a secondary downside-risk model, define a future downside event explicitly (for example, a configured lower barrier reached before an upper barrier, with the collision policy documented). Keep neutral/sideways as an observed market outcome, not as a decision label. Calibrate positive, neutral and negative probabilities independently and publish class counts/metrics. On Spot, the output can warn against LONG exposure; actual SHORT execution is out of scope.

Do not enable any short trading merely because a model reports a high probability_down. It needs an explicitly supported instrument, product, borrow/funding/fee treatment and a separately reviewed paper strategy.

## 9. Recommended implementation sequence

| Stage | Work | Acceptance evidence |
|---|---|---|
| 0 — Local data audit | Read-only verify current versions, actual per-horizon counts, independent sample cadence, class balance, candidate rejections and database coverage | Fresh version-4 local training report and a reproducible data/label summary |
| 1 — Objective and sampling repair | **Completed in PR #36:** align payoff head with paper exits, use next-candle-open entry proxy, purge and split before fit-only sampling, retain natural calibration/test prevalence | CI regression suite passed; owner-PC retained counts and replay evidence still required |
| 2 — Multi-scale candle features | **Implemented in PR #36:** causal price structure, Spot-flow and multi-window volatility through 8h | The new fixed-split grouped ablation runner is implemented; owner-PC results showing incremental held-out value are pending |
| 3 — Better evaluation | Separate future-time and unseen-asset tests; add event and economic metrics at actual thresholds | Rolling results by horizon/asset/regime with untouched final evaluation |
| 4 — Constrained challenger | Compare one interpretable nonlinear model to the linear baseline | Same splits, same features, same cost assumptions; no promotion without robust improvement |
| 5 — Order-book/derivatives context | Archive and replay validated public data streams; add features only when data is sufficiently complete | Sequence/freshness tests, historical replay parity and incremental ablation evidence |
| 6 — Paper validation and iterative improvement | Continue paper-only runtime validation while improving data coverage, model evidence and position auditability | Repeated healthy cycles, consistent reconciliation, complete provenance, representative point-in-time costs and unchanged promotion gates; a 72-hour soak is optional release evidence, not a development gate |

At every stage, keep the five-primary-module architecture. Feature collection/definitions belong in MARKET INTELLIGENCE; inference and proposal logic in AI PREDICTION & DECISION-MAKING; training, calibration and promotion in LEARNING & APPLICATION. Do not create separate production scripts per feature expert.

**Current roadmap position (16 December 2026): Stage 6 — Paper validation and iterative improvement, in progress.** The integrated application and paper execution path are on `main`, and PR #91 added a paper-only fallback to compatible calibrated candidates plus model-ID/version/source attribution for positions. The latest owner-data training run registered eight candidates but promoted none; candidate fallback is experimental paper inference and does not satisfy production promotion. A continuous 72-hour soak is optional release/stability evidence, not a prerequisite for continued engineering. Paper operation should be monitored at routine checkpoints while engineering and tests proceed in parallel. The immediate technical priority is to improve representative point-in-time spread coverage across the rotating fit and unseen-asset test universe, preserving exact quote timing, missing-data semantics and resource bounds. Fresh model evidence and feature ablations follow as coverage becomes available. Integrity checks and coordinated backups remain required before storage maintenance or other risky database operations, not as a 72-hour milestone gate.


## 10. What this audit cannot yet conclude

The source code shows which features are implemented, how examples are sampled, how labels are constructed and which promotion checks run. PR #36's v4 multi-hour feature, payoff-label and fit-sampling changes are merged into main. The optional fixed-split grouped ablation runner is now implemented as a research-only facility, but code alone cannot tell us which feature actually preceded a surge on the owner's local market history.

The four SQLite databases are stored on the owner's HDD and were not read in this session. No actual per-feature ablation, feature-importance stability, probability reliability, paper-fill replay or fresh per-horizon local training report for surge-label v4 / outcome-sampling v5 has been produced here. The previous owner-provided runtime checkpoint had model_ready=false and a training summary from outcome-sampling version 2; it is historical context, not evidence for current version-4 labels or version-5 sampling.

The next empirical step is a **read-only local data audit** followed by the grouped feature-ablation run on the owner's data. Do not move, delete, rebuild or overwrite the four SQLite stores. Verify a consistent backup before any planned maintenance. Keep TRADING_MODE=paper, LIVE_TRADING_ENABLED=false and the loopback dashboard setting unchanged. The ablation flag is disabled by default; enable it only for a controlled run and then restore it to false.

## 11. Research references

1. Pindza (2026), *Microstructure alpha: hierarchical learning and cross-asset transfer in cryptocurrency markets*, Frontiers in Blockchain. https://doi.org/10.3389/fbloc.2026.1811716
2. Xue and Zhou (November 2026), *Diagnostic expectations and cryptocurrency returns*, Journal of Economic Dynamics and Control. Their study of 319 Binance USDT pairs reports short-horizon negative return predictability: past one-hour returns forecast subsequent one- to four-hour returns negatively for most coins, including BTC and ETH. This is important evidence against assuming that positive recent momentum always continues. The target and identification strategy differ from this project's +5%-before-stop event. https://doi.org/10.1016/j.jedc.2026.105416
3. Wen, Bouri, Xu and Zhao (2022), *Intraday return predictability in the cryptocurrency markets: Momentum, reversal, or both*, The North American Journal of Economics and Finance. https://doi.org/10.1016/j.najef.2022.101733
4. Binance Spot WebSocket Streams — kline/trade/depth event definitions and local order-book reconstruction requirements. https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md
5. Bailey et al. (2017), *The Probability of Backtest Overfitting*. https://doi.org/10.21314/JCF.2016.322
6. Bailey and López de Prado (2014), *The Deflated Sharpe Ratio*. https://doi.org/10.3905/jpm.2014.40.5.094

**Important interpretation:** these papers inform hypotheses and evaluation design. They do not establish a profitable signal, an expected return, or a guarantee that any feature will work in this system.


## 12. Next milestone — run grouped feature ablations on owner history

PR #37 adds an opt-in, research-only runner. On the exact same purged chronological training split for each selected horizon, it compares:

1. The baseline feature vector without additional market-feature families.
2. Baseline plus `price_structure`.
3. Baseline plus `spot_flow`.
4. Baseline plus `volatility`.
5. Baseline plus all three market-feature families.

Each trial fits only on the existing fit partition, calibrates on the same untouched validation partition and reports metrics on the same held-out test partition. Results include feature/sample counts, surge prevalence, Brier score and skill, log loss, precision/recall at the 70% threshold, and selected-signal gross and estimated after-fee/slippage returns with spread-coverage counts. These research trials are not registered, cannot be promoted and cannot affect the ordinary production candidate or paper decision.

The runner is disabled by default. For a bounded local experiment, temporarily set `APP_MODEL_FEATURE_ABLATION_ENABLED=true` and `APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS=1` in `.env`. The run adds up to five linear fits for the first eligible horizon. After training completes, inspect `/api/training` and preserve the `feature_ablation_results` payload with the main commit, horizon, split counts, prevalence and coverage. Restore the flag to `false` after collecting the report.

A group should advance only if its improvement is repeatable across rolling future-time folds, unseen instruments and regimes, and is supported by sufficient after-cost opportunity count and spread/fill coverage. This one-run report is an experiment result, not a promotion decision or profitability claim.

## 13. Five-minute base-timeframe transition

The active development configuration selects `APP_TIMEFRAME=5m` rather than 1m. The default shortest forecast horizon changes from 5m to 15m so the event outcome includes three future bars. This avoids making the shortest production head depend on only one OHLC candle; a same-bar +5% target / -6% initial stop collision still resolves conservatively stop-first. A 5m forecast horizon remains available for explicitly configured research, but it is not the default.

The 60,000-bar target now spans about 208.3 calendar days, while 1,000 live bars span about 3.47 days. The 480-bar feature lookback spans 40 hours; the 240/480-bar families span 20/40 hours. These are bar-based features, so their wall-clock meanings change with the configured timeframe. The scheduled-training fingerprint and model artifact now include the timeframe. A model trained on 1m cannot be loaded or routed for 5m features; every horizon must be trained and promoted independently on the 5m series.

The old 1m database rows are retained as a separate timeframe series. No candle conversion or deletion is performed. A 5m bootstrap progress marker is new and starts independently; the historical owner-PC report of 6/540 progress on the 1m bootstrap is not progress against the 5m target. The public 5m series must be downloaded, checked for gaps/inactivity and trained before the surge router can become ready.

For execution, do not wait for the next 5m close to protect an open paper position. The existing fresh live ticker checks, five-second protective-exit monitor and independent risk gate remain the execution layer. A future research milestone can test a separate 1m/tick confirmation layer for entry timing, but it must be archived and evaluated point-in-time rather than mixed into a model trained on 5m-only inputs.


## 14. Early-entry target and first held-out diagnostics

The disposable branch `feat/early-entry-outcome-research` adds an early-surge outcome as a derived property of the existing `OutcomeLabel`. A successful surge is early when `time_to_surge_seconds <= horizon_seconds / 3`. The existing `time_to_surge_seconds` is deliberately a conservative candle-resolution upper bound, not an invented intrabar timestamp. For a 15-minute horizon on 5-minute candles, a target reached in the first completed future candle counts as early; reaching it in the second or third does not.

The held-out evaluator now reports:

- `early_surge_positive_count` and `early_surge_prevalence` across all test examples.
- `early_surge_fraction_of_surges`, the fraction of successful surge labels that were early.
- `median_time_to_surge_seconds` across successful surge outcomes.
- `strategy_early_surge_count` and `strategy_early_surge_precision` for forecasts selected by the existing surge-probability threshold. This is the share of selected signals whose realised outcome was early; it is not precision from a separately trained early-surge head.

These diagnostics are persisted in model candidate metrics, exposed by the model registry endpoint and included in grouped feature-ablation results. They are descriptive only and do not affect model routing, order proposals, promotion gates or paper execution.

Tests cover early first-third hits, late hits, stop-before-target paths and the held-out diagnostic calculations. The next research increment is to run this measurement on the owner's 5-minute data, then decide whether a separately calibrated early-surge prediction head is justified. Do not train or promote a second head solely because the new label exists.


## 15. Research-only early-surge classifier and feature-family ablations

The early-surge research head is a small regularised linear classifier for the derived first-third-of-horizon target. It runs only inside the existing opt-in grouped feature-ablation study, using the exact same purged chronological train/validation/test split as the general upward-surge feature comparisons. The initial baseline experiment is retained as `early_surge_research_head`; the runner now adds separate early-target comparisons for `price_structure`, `spot_flow`, `spot_depth`, `volatility`, and all supported market-feature families together.

Each experiment follows the same temporal discipline:

- Feature normalisation and binary classifier weights are fitted on training rows only.
- Training, calibration-fit, calibration-audit and test rows retain their natural event prevalence; there is no class balancing or resampling.
- Probability temperature is selected on the earlier, purged validation-fit subset.
- Calibration reliability is audited on the later, untouched validation rows.
- Brier score/skill, log loss, average precision, precision/recall at 0.70 and selected-signal gross/estimated after-cost diagnostics are calculated only on the untouched test partition.
- Each report identifies its included feature families and partition counts. A requested family with no available training inputs is explicitly reported as `skipped_no_features`, not substituted with another feature set.

The result entries appear separately in `feature_ablation_results` as `early_surge_research_head`, `early_surge_price_structure`, `early_surge_spot_flow`, `early_surge_spot_depth`, `early_surge_volatility` and `early_surge_all_market_features`. These are metrics-only experiments: they create no artifact, are not registered or promoted, do not modify the production forecast contract and are never read by the router or decision engine. A low, missing or uncalibrated result is useful evidence; do not relax sample or calibration requirements to force a pass.

The fixed-split grouped study now contains 13 fits per selected horizon: six general upward-surge feature comparisons, six early-surge feature comparisons, and one four-class first-passage research head. The optional repeated barrier study adds nine fits, and its optional matched terminal-direction baseline adds another nine; the full controlled workload therefore reaches at most 31 fits per selected horizon. The runner remains disabled by default and is bounded by `APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS`.

The next evidence gate remains a fresh owner-PC run on the actual 5-minute dataset. Compare early-target fit/audit/test class counts, calibration status and ECE, held-out AP/Brier skill/log loss, selected early-signal count, spread coverage and after-cost return together. Retain a feature family only when it improves held-out early-entry quality consistently across future periods and unseen instruments, not because its coefficients or a single split appear promising. No variant becomes a production candidate without additional multi-fold evidence and all existing independent promotion gates.


## 16. Independent downside-before-upside research label

The present three-class direction head is trained from the terminal close return. A negative terminal return does not establish that a tradable downside move occurred before a rebound; likewise, an eventual positive close does not show whether a downside barrier was hit first. Its LONG-strategy expected-return head must not be reused as SHORT-strategy expectancy.

The disposable branch `feat/directional-barrier-research` adds a research-only first-passage label with four states: `UPPER_FIRST`, `LOWER_FIRST`, `NEITHER` and `AMBIGUOUS`. It uses next-candle-open entry, configurable +5% / -6% default barriers, timestamps a subsequent candle gap at that candle open relative to entry, and explicitly marks one-candle touches of both barriers as ambiguous. The batch labeler is chronological, validates data gaps and omits only incomplete trailing horizons.

This is label infrastructure only. It does not change production direction outputs, surge-label v4, model routing, SHORT decisions or execution. It is not a model-performance result. The next step is a research-only calibrated model and held-out comparison against terminal-return direction, with separate treatment for neutral/no-barrier and ambiguous paths. Use downside probability as a Spot LONG-risk warning until an independently costed and supported short strategy exists.


## 17. Four-class first-passage research classifier

The disposable branch `feat/directional-barrier-model-research` builds a four-output regularised softmax classifier over the first-passage outcomes added in PR #49. It runs only inside the existing opt-in feature-ablation study and returns metrics only.

The experiment:
- Attaches the barrier outcome to each historical example only when the feature-ablation flag is enabled; ordinary model training does not compute or carry the extra label.
- Uses the existing purged chronological train/validation/test partition.
- Fits feature scaling and model weights on training rows only, preserving the natural class distribution.
- Chooses one softmax temperature on an earlier validation subset after purging outcomes that extend into the later validation audit.
- Audits one-vs-rest reliability independently for all four classes on later validation rows. Calibration is marked failed when any class is below the configured minimum sample count or any class ECE exceeds the configured limit.
- Reports untouched-test multiclass Brier score/skill, log loss, accuracy, macro recall, confusion matrix, and class-wise Brier, precision, recall and average precision. `LOWER_FIRST` precision/recall/AP are made explicit for downside-risk analysis.

If any training class is absent, the experiment returns `insufficient_training_class_variation`. If any class is absent from the calibration fit or audit, the result remains `uncalibrated_research_only`. It does not merge `NEITHER` or `AMBIGUOUS` into either direction and it does not infer an intrabar order.

The result is appended as `directional_barrier_research_head` in `feature_ablation_results`. It creates no artifact, registry row, production forecast, SHORT proposal or decision-engine input. A `LOWER_FIRST` probability may eventually be investigated as a Spot LONG-risk warning, but this implementation does not create a SHORT strategy or prove profitable downside trades.

The opt-in workflow now runs six general-surge feature comparisons, six early-surge feature comparisons and one four-class directional barrier head: up to 13 small linear fits per selected horizon. It remains disabled by default and is bounded by `APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS`.


## 18. Expanding-window and unseen-instrument validation

The disposable branch feat/directional-barrier-walkforward-research adds a research-only evaluator that crosses three expanding chronological test windows with three deterministic, balanced instrument groups. Every instrument group is held out in every future test window, so each market is evaluated on later observations while excluded from that fold's training and validation sets. The result is nine fits per selected horizon.

Each fold:
- Uses only non-held-out instruments for fit and validation, and only its held-out group for test.
- Expands the training window by one test-window interval for each later time fold.
- Uses chronological validation and test windows that advance without overlap.
- Purges training outcomes ending at or beyond validation start, and validation outcomes ending at or beyond test start.
- Reports held-out instrument identities, counts, boundaries and purged rows.
- Fits feature scaling/weights on training only, selects temperature on an earlier purged validation slice, and requires class coverage/reliability in the later validation audit.

Only calibrated folds contribute to aggregate metrics. The report retains all fold-level failures/abstentions, provides a pooled confusion matrix and class counts, and reports unweighted means across calibrated folds for multiclass Brier/skill, log loss, accuracy, macro recall and class-wise precision/recall/AP/Brier. LOWER_FIRST average precision is included explicitly. The per-fold training set is evenly thinned per instrument to a maximum of 4,000 rows by default; validation and test rows are not sampled or class-balanced.

The scheduled application exposes this as a separate opt-in setting, APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED=true, and it requires APP_MODEL_FEATURE_ABLATION_ENABLED=true. It is disabled by default. Three time folds × three instrument groups adds nine additional linear fits per selected horizon; the 13 fixed-split fits plus those nine folds can therefore reach 22 fits per horizon. Begin with one horizon and the default 3×3 setting. Insufficient asset count, missing class coverage or failed calibration must remain visible as an uncalibrated result rather than being fixed by lowering thresholds.

This is evidence infrastructure, not a production strategy. It does not register a model, promote an artifact, feed inference, authorize a SHORT, or establish profitability. A LOWER_FIRST probability may be evaluated later as a Spot LONG-risk warning, after multi-period and multi-asset results are stable.

## 19. Matched first-passage vs terminal-direction baseline

The disposable branch feat/barrier-vs-terminal-direction-research adds a paired baseline inside each calibrated first-passage walk-forward fold. It trains the existing regularised terminal-direction model on the same capped training rows and scores its calibrated P(down) against the exact same held-out LOWER_FIRST labels used by the four-class barrier head.

The comparison is evaluated only when the barrier fold is calibrated and the existing terminal-direction artifact independently passes its own direction calibration checks. A failed direction audit is reported as uncalibrated_terminal_direction_baseline and is excluded from the paired aggregate; it is not silently filled with a raw/uncalibrated probability.

Each completed paired fold reports baseline LOWER_FIRST average precision, Brier score, Brier skill against the training-fold LOWER_FIRST prior, log loss, mean P(down), and native three-class directional Brier/calibration audit counts. It also reports barrier-minus-baseline AP and Brier deltas on identical observations. Positive AP delta and negative Brier delta favour the first-passage head; neither metric is a strategy return.

The walk-forward aggregate separately reports the number of successfully calibrated paired folds and means for the terminal baseline metrics and paired deltas. Fold-level calibration failures remain visible. This distinguishes three questions: whether terminal close direction predicts a downside-first path at all, whether the explicit barrier target improves ranking/calibration of that path, and whether either probability has usable value as a LONG-risk warning after later cost-sensitive strategy testing.

The matched comparison is gated by APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION=true. It requires APP_MODEL_FEATURE_ABLATION_ENABLED=true and APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED=true. It adds nine terminal-direction candidate fits on top of the nine barrier fits; with the 13 fixed-split fits, the opt-in maximum becomes 31 fits per horizon. It creates no model registry entry or deployed artifact and never enters production inference or decision policy. The default remains disabled.

## 20. Paired comparator consistency across time and asset groups

The active branch feat/barrier-comparator-stability-research adds a descriptive stability layer to the matched `P(LOWER_FIRST)` vs terminal `P(down)` comparison. For the successfully calibrated paired folds it reports mean, median, minimum and maximum of the AP and Brier deltas, plus counts of folds where the barrier model is better, terminal direction is better, or they tie. It also provides marginal summaries by expanding time window and by held-out instrument group.

Interpretation remains descriptive. The nine crossed folds are not independent draws: expanding training windows share historical rows, and the same asset groups recur in later time windows. The report therefore does not compute a naive standard error, bootstrap confidence interval or p-value from the nine cells. Use the per-window/per-group consistency to spot unstable effects; do not convert it into an inferential claim. A future inferential design must explicitly account for repeated instruments, overlapping training histories and time/regime blocks.

When the comparator is disabled, `paired_comparison_consistency.paired_fold_count` is zero and the descriptive delta groups are empty. When enabled, only folds where both classifiers independently calibrate contribute. Fold-level abstentions and raw metrics remain visible.

## 21. Held-out LONG protective-path audit by first-passage downside probability

The `directional_barrier_research_head` now reports a second, strategy-oriented diagnostic on the untouched test partition, but only when the four-class head passes validation calibration. It sorts no thresholds and creates no trading rule. Instead, it assigns calibrated `P(LOWER_FIRST)` to fixed 20-percentage-point bands: [0.0,0.2), [0.2,0.4), [0.4,0.6), [0.6,0.8), and [0.8,1.0].

Within each band it reports sample count, mean predicted probability, observed LOWER_FIRST count/prevalence, and outcomes from the existing simulated LONG protective path (`stop-loss`, `trailing-stop`, `horizon-expiry`). Strategy gross mean/positive rate, mean maximum adverse/favourable excursion and exit-reason counts show whether a high downside-first score aligns with weaker LONG outcomes. Rows without a strategy return stay in probability/prevalence counts but are excluded from strategy return means.

After-cost mean/positive rate subtracts the configured round-trip fees and slippage plus point-in-time spread. It is calculated only for rows whose spread is present, finite and non-negative; missing spread is not imputed. Each band reports spread coverage so a small cost-covered sample cannot be mistaken for the whole test population. These are per-fold held-out diagnostics and should be examined across all nine folds, time windows and asset groups.

This audit directly addresses whether `P(LOWER_FIRST)` can help avoid poor LONG entries. It does not assume that the downside-first target is a short opportunity, does not select an exclusion threshold, and does not modify the production LONG decision policy. A useful signal must show consistent deterioration in LONG protective-path outcomes in higher-risk bands across real 5-minute data, assets and regimes, with adequate spread coverage and cost-adjusted returns.

## 22. Pooled LONG-risk bands across calibrated walk-forward folds

The walk-forward aggregate now includes `aggregate_calibrated_fold_metrics.test_lower_first_long_risk_audit` in addition to retaining the per-fold `test_lower_first_long_risk_audit`. It pools the five fixed score bands over all folds whose barrier head passed calibration and whose band audit completed. It reports total test support, the number of contributing fold audits, and fold contribution for each band.

Aggregation uses the denominator matching each statistic: mean predicted probability, observed LOWER_FIRST prevalence and maximum adverse/favourable excursion are weighted by test-row count; gross LONG protective-path mean and positive rate use rows with a simulated strategy outcome; after-cost mean and positive rate use only strategy outcomes with an observed spread. Exact positive counts are carried from each fold rather than reconstructed from rounded rates. Exit-reason counts are summed. Spread coverage is shown relative to both strategy-outcome rows and all held-out test rows.

Uncalibrated/missing fold audits are excluded and counted explicitly. Missing strategy returns and missing spreads are not imputed. The pooled report is a descriptive roll-up of the same held-out observations already used in the nine folds; it is not a new independent test, does not justify a threshold, and does not replace inspecting each time window and asset group separately.

## 23. LONG-risk band stability by future window and held-out asset group

The walk-forward aggregate now retains the pooled five-band `P(LOWER_FIRST)` LONG protective-path audit at three levels: across all calibrated folds, separately for each expanding future-time window, and separately for each held-out instrument group. The time-window and asset-group views are marginal breakdowns of the same nine-fold test observations; they are not independent datasets and should not be added together.

Each subgroup reports its contributing fold count and support-aware five-band audit. It also compares the pre-defined lowest band ([0.0,0.2)) with the highest band ([0.8,1.0]) by reporting high-minus-low observed LOWER_FIRST prevalence, LONG gross protective-path mean return, and estimated after-cost mean return. A positive prevalence delta means the high score band contains more downside-first events; a negative return delta means its LONG protective-path outcome is worse.

If either extreme band has no rows, or if strategy/spread observations are unavailable, the corresponding contrast remains `null` and the subgroup reports insufficient support. No score threshold is selected, no missing spread/return is imputed, and no confidence interval or significance claim is produced. These grouped summaries are intended to reveal whether a pooled relationship is concentrated in a single future window or a handful of asset groups before any further modelling or policy discussion.


## 24. Ordered risk-band consistency across the five fixed bins

The walk-forward risk audit now reports whether the relationship is directionally consistent across all five fixed `P(LOWER_FIRST)` probability bands, not just between the lowest and highest bands. It evaluates three metrics separately:

- Observed LOWER_FIRST prevalence should be non-decreasing as the predicted-risk band rises.
- Mean LONG protective-path gross return should be non-increasing.
- Mean after-cost LONG protective-path return should be non-increasing, using only spread-covered strategy outcomes.

For each metric the report includes available band values and sample support, all ordered comparisons between available bands, adjacent-band comparisons (only when bins are consecutive), agreement counts/rates and strict monotonic comparison counts. If fewer than three bands contain the metric, that metric is marked `insufficient_band_support`; if some metrics are available and others are not, the overall result is `partially_available`. Missing bands are not interpolated.

The same diagnostic is included in the overall pooled report and each marginal time-window/held-out-asset report. These are descriptive shape checks over the existing crossed folds, not independent samples, statistical tests, confidence intervals or proof that a score threshold improves trading. A monotonic pattern should be examined alongside class calibration, per-band support, spread coverage, time-window consistency and the LONG protective-path results.


## 25. Spot flow sell-absorption candidate (market-feature definition v7)

PR #58 adds a point-in-time `spot_flow.microstructure_sell_absorption_score_{3,5,15,60}_bars` to the existing `SpotMicrostructureFeatureProvider`. It uses data already captured by the Binance Spot `aggTrade` stream; it does not require a new feed or live-trading path.

For each completed window, let `sell_pressure` be the positive part of seller quote notional minus buyer quote notional, divided by total aggressive quote notional. Let `downside_move` be the positive part of first-candle open minus last-candle close, divided by first-candle open. The bounded score is `sell_pressure² / (sell_pressure + downside_move)`, or zero if the denominator is zero. It is therefore larger when net aggressive selling is substantial relative to the measured downside price response.

The score is intentionally conservative about missing evidence. All flow buckets must be complete; buyer and seller notionals must be present, finite and non-negative; and the candle open timestamps must exactly match the same expected flow buckets. If any constituent candle, bucket or notional is missing or misaligned, the feature is `None`. It is not filled with zero and does not use future observations.

This is only a *candidate absorption proxy*. It cannot identify the passive counterparty, distinguish absorption from hidden liquidity replenishment, prove accumulation or guarantee an upward move. The same sell pressure can occur during a downtrend. Use the existing `spot_flow` feature-family ablation to compare the prior flow inputs with and without incremental value from this feature on identical purged splits. Require repeatable improvement in early-surge prediction and net LONG protective-path outcomes after costs, across future windows and unseen instruments. Spot flow is forward-only; older historical candles cannot reconstruct these observations.

## 24. Calibration method v3 and per-horizon failure diagnostics

PR #65 updates the production calibration-method contract to version 3. Binary surge and multiclass direction temperature scaling now search 81 logarithmically spaced temperatures from 0.1 to 10, rather than the earlier coarse nine-value grid. Binary temperature is selected by Brier score; multiclass temperature is selected by log loss.

The data separation remains unchanged: model weights are fitted on the training partition, temperature is selected on the earlier validation-fit partition after purging outcomes that overlap the later audit period, and the later validation audit is not used to choose temperature. The held-out test partition remains untouched for promotion metrics. The artifact validator accepts method versions 1–3, while runtime routing and promotion still require the current method version.

A denser search only reduces discretisation error in the temperature choice. It cannot fix weak ranking, a missing class, a small calibration partition, non-stationarity or poor held-out skill. In particular, the owner's historical 15-minute candidate failed calibration and class-support checks, while all eight horizons also lacked selected-signal spread evidence. These are separate failure classes.

Merged PR #66 adds `calibration_diagnostics_by_horizon` to the persisted `/api/training` summary. For each horizon it reports:

- Training, earlier-fit and later-audit sample counts, positive/negative surge support, and the number of earlier validation rows purged because their outcome windows overlap the later audit.
- Binary surge audit ECE, Brier score and log loss, plus fit Brier before and after temperature selection.
- Selected temperature, search bounds, candidate count and whether the selected value hit the minimum or maximum search boundary.
- Separate LONG/SHORT/NO_TRADE support and one-vs-rest ECE for the terminal-direction head, including its selected temperature and audit scoring metrics.
- Explicit machine-readable rejection reasons for partition size, training/fit/audit class support and audit ECE failures.

These diagnostics explain why the existing calibration gates fail; they do not relax or replace them. The fit partition is the only partition used to choose temperature. Later-audit metrics are descriptive and cannot be fed back into temperature selection or model tuning. A selected temperature on a search boundary is a reason to investigate the search range and the raw logit distribution, not an automatic permission to widen the grid.

After a fresh owner-PC training run using method v3, inspect all horizons separately. Compare audit ECE with Brier and log loss, check whether the selected temperature hits a boundary, and distinguish calibration rejection from held-out Brier-skill, selected-signal count, spread-coverage and after-cost rejection. Do not change ECE limits, minimum class counts, spread requirements or positive expectancy requirements simply to obtain a promoted model.

Further alternatives such as Platt scaling, beta calibration and isotonic regression should remain offline candidates. Compare them on identical time-purged data with an untouched later reliability audit, adequate per-class support and natural class prevalence. Do not choose the method by audit ECE alone or by the best result across many unreported experiments.


## 25. Calibration support: bounded snapshot-density experiment

The latest owner-provided calibration-v3 run has one remaining calibration failure: the 15m upward-surge head had 987 earlier-fit rows before overlap purging, 966 afterward, and only two positive labels. Its later audit contained five positives. The selected temperature did not hit a search boundary and the audit ECE was low; the explicit failure is insufficient positive support in the fit partition.

The training cycle derives a per-instrument feature-snapshot budget from the desired fit-row cap, instrument holdout and chronological training fraction. That budget is used before splitting, both when building feature snapshots and when selecting horizon-spaced outcomes. Consequently, it limits the density of the common dataset available to calibration-fit, calibration-audit and held-out partitions too. A separate sampler applies the configured fit-row ceiling after the split, so the pre-split grid can be made denser without raising that final fit ceiling.

The new `APP_MODEL_TRAINING_SNAPSHOT_MULTIPLIER` is bounded to integers 1–4 and defaults to 1. Values 2 or 3 increase the uniform pre-split snapshot budget while preserving chronological ordering, overlap purging, natural class prevalence, the post-split training cap, the untouched audit/test partitions, and all existing thresholds. It does not resample positives, duplicate observations, fabricate labels, or tune on the later audit. The setting is included in the training fingerprint and the effective multiplier/budget is exposed in `/api/training`.

For the next owner-PC run, test multiplier 2 first; increase to 3 only if resource use remains acceptable. Compare positive/negative counts and sample totals in the fit, audit and held-out partitions for every horizon, especially the 15m head. Also compare calibration ECE, Brier/log loss, temperature boundary status, held-out Brier skill, selected-signal count, spread coverage and after-cost return. A larger sample can still fail if the underlying event prevalence is too low or unstable across time. If support remains inadequate, preserve the failure and investigate more historical coverage, more eligible instruments or a longer strategy horizon. Do not lower the minimum class count, oversample calibration/test positives, or relax economic promotion gates.
