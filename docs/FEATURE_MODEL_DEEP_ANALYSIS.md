# Deep Feature and Model Analysis — Upward Surge First

**Research cut-off:** 12 December 2026  
**Scope:** Source-code and research-document audit of main, with an evidence-led programme for long-surge forecasting and secondary downside/direction detection.  
**Implementation status:** The first implementation tranche is on `improve/prebreakout-candle-flow-features`: causal candle/flow features are added under market-feature definition v4, and fit-only sampling is moved after non-overlap purging and chronological splitting. These changes are not yet merged or validated against the owner's local SQLite history. The 60,000-candle setting is an example target only; expanding the local market database requires a disk-space check and backup. The path-aligned payoff target and independent direction-calibration audit are now implemented in the same working branch. The order-book replay and economic-promotion findings remain outstanding.

## 1. Executive conclusion

The system has the right high-level objective: forecast an upward price excursion, then submit a LONG paper proposal only when the forecast is calibrated, expected edge covers estimated round-trip costs, and the independent risk gate approves. It already has several important safeguards: completed-candle inputs, point-in-time feature timestamps, gap-aware outcomes, non-overlapping samples, chronological fitting/calibration, an unseen-instrument holdout, versioned artifacts and a paper-only execution boundary.

However, the current implementation is not yet a proven early long-surge detector. The key constraints are not solved by adding a large number of indicators. They are:

1. The current working branch now has 240/480-bar price structure, flow and volatility features and an example live lookback of 1,000 candles; that improves context to eight hours on the one-minute base timeframe. It still does not represent a full 24-hour or multi-day market regime for the longest horizons.
2. The former early timestamp cap discarded most high-frequency rows. The working branch now applies the 30,000-row cap only to the fit partition after purge/split, balanced per instrument; the local data run must confirm the retained cadence is adequate.
3. The longest horizons may not reach their minimum independent sample requirement with the reported local history/instrument batch.
4. The upward-surge event and expected-return head measure different outcomes, so the decision policy can reject a successful early surge after it retraces.
5. Only one production model family is fitted, and direction outputs do not have their own independent calibration/promotion evidence.
6. Current evaluation emphasises probability quality but does not yet establish whether a signal entered early enough and produced positive net outcomes under the actual paper exit policy.
7. The code path does not currently give the model a reliable historical and live order-book feature stream.

**Main recommendation:** keep the current linear model as a baseline; do not weaken its promotion gates. First repair sample coverage and align the training target to the actual entry/exit objective. Then run controlled, point-in-time feature-family ablations on the owner's HDD database. Add only features that improve held-out, after-cost results across time windows, instruments and market states.

This document distinguishes code facts, mathematical implications of configured limits, research hypotheses and things that still require a local-data experiment.

## 2. What the current system actually models

### 2.1 Primary long-surge target

Surge-label v4 is positive when a future candle high reaches 5% above the simulated entry before the configured initial stop is reached, within the selected horizon. Historical entry is approximated by the first future completed candle open, not the already-completed feature candle close. Large downward moves are not surges. Where a single OHLC candle touches both the upper target and the stop, the implementation resolves the ambiguity conservatively as stop-first.

The configured horizons are 5m, 30m, 1h, 4h, 8h, 12h, 18h and 24h. Each horizon has its own candidate and promotion outcome.

This is an event-probability target: it asks whether the upper barrier is touched before the lower barrier. It is not, by itself, a complete forecast of the profit earned by a paper position.

### 2.2 Current prediction heads

The current linear artifact fits three outputs from a shared input vector:

- A three-class softmax classifier for LONG, SHORT and NO_TRADE, where direction is determined from the horizon-end close return relative to a deadband.
- A binary classifier for the upward +5%-before-stop event.
- A linear regression for the horizon-end close return.

The inference result exposes probability_up, probability_down, surge_probability, expected_return and a return interval. The router selects a compatible active model independently for each horizon.

### 2.3 Features already present

The base feature vector includes:

- 1- and 3-candle returns.
- SMA(5) and SMA(20) distances from the latest close.
- RSI(14), ATR(14), 20-return realised volatility and a 20-candle volume ratio.
- Spread, order-book quantity imbalance, trend regime, volatility regime, trend strength, context confidence and data-quality score.
- Explicit missingness indicators for nullable feature columns.

The Spot candle feature engine also derives, when the underlying fields are available:

- Taker-buy base-volume and quote-notional imbalance over 1, 3, 5, 15 and 60 candles, with explicit availability flags.
- A 20-candle trade-count ratio and quote-volume ratio.
- Quote-flow acceleration between short and longer windows, positive-flow persistence, and candidate price/flow absorption interactions.
- Multi-window returns, range position, prior-resistance breakout distance, range compression, candle body/wick/close-location ratios, and 5/15/60-candle realised volatility.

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

### Finding A — 100 one-minute candles do not represent the past for an 8–24h forecast

The prior scheduled-training maximum feature lookback was 100 candles (about 100 minutes). The working branch expands the feature lookback to 480 candles (8 hours on the one-minute timeframe), while keeping individual calculations bounded to 480 bars. The live request is now configured for up to 1,000 completed one-minute candles; the market adapter's single-kline request ceiling remains 1,000.

An 8h, 12h, 18h or 24h model therefore does not currently receive a sufficiently broad multi-hour history merely because its label looks forward that far.

**Required change:** use horizon-aware, multi-scale causal features. On a one-minute base series, derive short windows (1–15m), intermediate windows (30m–4h) and slower context (8–24h and, where history permits, multi-day). Do not simply increase every rolling calculation indiscriminately: calculate shared aggregates efficiently, document warm-up requirements, and version the changed feature definition.

### Finding B — the 5m-to-1h training rows are being sampled much too sparsely

The prior implementation divided a 5,000-example-per-horizon cap by the selected instrument count, sampled each instrument before the non-overlap purge, and then could not recover discarded short-horizon precursor rows.

**Working-branch correction:** labels are now built from the full valid candle history, overlapping outcomes are purged, and chronological plus instrument partitions are created before any sample cap is applied. Only the fit partition is capped (30,000 rows by default), with a proportional per-instrument quota and even time coverage within each instrument. Validation, calibration audit and held-out test rows are not passed through this sampler, so their class prevalence remains natural.

This removes the specific early-sampling bug and increases fit coverage substantially. It does not prove the 30,000 cap is optimal: with a large cross-asset batch it can still leave multi-minute gaps between fit observations. The actual retained cadence and class counts must be inspected by horizon on local data.

**Remaining work:** compare several fit caps and sampling cadences using identical temporal partitions, and consider event-aware fit weighting only with a calibration method that can correct for any sampling-induced prior shift. Never balance calibration or test data or report metrics from an artificially balanced test set as live probabilities.

### Finding C — longest horizons are sample-constrained by the current history window

The owner-provided runtime configuration at the last project checkpoint used approximately 30,000 one-minute candles and a training batch of 30 instruments. The working branch's example raises the bootstrap/training history to 60,000 one-minute candles (about 41.7 days), while retaining a 30-instrument batch. The source configuration's default batch is 10; the following calculation uses the owner-reported batch of 30 and the configured 1,000 minimum labelled-example threshold.

Thirty thousand one-minute candles cover about 20.8 days; sixty thousand cover about 41.7 days. With non-overlapping forward outcome windows, the rough theoretical upper bound per instrument is:

| Horizon | Approximate independent windows per instrument | Approximate total across 30 instruments |
|---|---:|---:|
| 5m | 6,000 | 180,000 |
| 30m | 1,000 | 30,000 |
| 1h | 500 | 15,000 |
| 4h | 125 | 3,750 |
| 8h | 62 | 1,860 |
| 12h | 41 | 1,230 |
| 18h | 27 | 810 |
| 24h | 20 | 600 |

These are upper-bound arithmetic estimates, not actual sample counts. Incomplete trailing horizons, unresolved gaps, verified inactivity, label events, asset eligibility and any further sampling reduce the real number.

With 60,000 candles and 30 instruments, the rough upper bound rises to about 2,460 non-overlapping 24h samples, before instrument holdout and temporal test partitioning. That can make the 24h gate arithmetically reachable, but gaps, the actual instrument eligibility, event balance and held-out test counts can still block promotion. Do not treat the upper bound as an achieved count or lower the evidence gates to force readiness.

**Required change:** expand the training history window and, where resource budgets allow, the number of instruments used across training runs. A 60–90 day window is a reasonable next experiment for increasing long-horizon coverage; more regimes and longer history may still be required. Before changing the local environment, inspect its actual values and measure the HDD's retained per-horizon counts.

### Finding D — the surge label and expected-return output are now aligned to the paper exit path

The surge head predicts whether +5% was touched before the initial stop at any time during the horizon.

The return head predicts only the final close-to-close return at the horizon boundary.

Example: an asset reaches +5.4% in the first half of a four-hour horizon, then retraces and closes the horizon at +0.3%. The event label is positive, but the terminal-return estimate can be too small to cover costs. If it closes negative, the current surge-only policy rejects the LONG even though the target event happened.

The current paper exit design also includes protective and trailing behaviour, so the horizon-end close is not necessarily the return that the simulated position would realise.

**Working-branch correction:** the labeler now uses the first future candle open as its entry proxy, records a candle-resolution time-to-surge upper bound, and simulates gross LONG return under the current paper stop/trailing/horizon exit path. The regression head and interval residuals train against that strategy-aligned return. Current estimated fees and slippage are deducted separately by the decision engine, avoiding double-counting costs. The same-candle path is intentionally conservative: initial stops are checked before targets, and a new trailing stop can be hit in the same candle under an adverse high-then-low assumption.

This remains a one-minute OHLC approximation. It cannot establish the exact five-second runtime fill, intrabar sequencing, spread crossing, partial fills or gap slippage. Those require tick/trade replay or dedicated paper-fill calibration. The gross-return label is therefore more aligned than horizon-end close regression, but not a claim of exact realised profitability.

### Finding E — direction outputs now carry independent calibration state

Directional probabilities share an artifact-level calibrated flag whose promotion criteria are based mainly on the upward-surge probability. The direction temperature is fitted, but the direction output does not have the same independent later-audit ECE, class-count and held-out promotion checks.

Therefore the current probability_up/probability_down values should be treated as experimental directional estimates, not proven calibrated LONG/SHORT probabilities.

**Working-branch correction:** model artifacts now store a separate direction-calibration ECE and up/down/neutral audit counts. Directional trading mode abstains unless every class has adequate fit and untouched-audit examples and every one-vs-rest ECE passes the configured limit. Upward-surge calibration remains a separate gate, so a surge-only LONG model can still be eligible even when directional outputs are not. SHORT remains a risk warning only for Spot; no short execution is enabled.

**Remaining work:** evaluate the direction head's held-out Brier/reliability by instrument and regime, and consider a separately trained downside-barrier head rather than assuming terminal direction is an adequate risk veto.

### Finding F — current promotion/evaluation does not yet certify an executable surge strategy

The evaluator reports surge Brier score, Brier skill, log loss, precision and recall. The precision/recall threshold defaults to 0.50, whereas the live surge decision threshold is 0.70. There is no full threshold curve or dedicated report at the actual entry threshold.

The current promotion policy can test probability and interval quality, but it does not directly require profitable simulated net outcomes under the configured entry/exit policy. It also allows only one held-out instrument by default, which is weak evidence for a claim of broad cross-asset generalisation.

**Required change:** preserve probability metrics, but add threshold-specific and economic acceptance tests. Include per-instrument and per-regime confidence intervals, natural-prevalence precision/recall, PR-AUC for rare surges, top-score bucket performance, false-positive cost, time-to-target, MFE/MAE, net expectancy, drawdown, turnover and cost sensitivity. Test known instruments in later unseen time periods and unseen instruments as separate evaluation axes.

### Finding G — current candle-derived flow is useful, but it is not the whole order flow

The existing taker-buy base and quote imbalance features are a valuable baseline. Their quote-notional form is particularly useful for comparing activity on different-priced assets. However, they aggregate activity over completed candles, and the current trade-count ratio compares the latest bar with the preceding 20 bars rather than with a robust time-of-day baseline.

**Required change:** test flow slope/acceleration, persistence, cumulative volume delta, trade-size distribution and price response per unit of signed flow. Add a robust seasonal relative-volume score based on the same UTC time bucket/day type, with causal history only.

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

This directly tests “get in with low and sell high”. Optimising only surge recall could create many late or uneconomic entries. The target is a good probability of an early enough move with positive net outcome under the real exit process.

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
| 0 — Local data audit | Read-only verify current versions, per-horizon counts, independent sample counts, class balance, candidate rejections and database coverage | Fresh version-3 training report and a reproducible data/label summary |
| 1 — Correct objective and sampling | Align payoff head with paper exits; use realistic entry timing; remove early sparse sampling of short-horizon rows; retain natural prevalence for calibration/test | Unit tests for labels/entry/exit; per-horizon retained counts; replay metrics |
| 2 — Multi-scale candle features | Add price structure, flow dynamics, participation seasonality and multi-window volatility | Versioned feature catalogue plus grouped ablations showing incremental held-out value |
| 3 — Better evaluation | Separate future-time and unseen-asset tests; add event and economic metrics at actual thresholds | Rolling results by horizon/asset/regime with untouched final evaluation |
| 4 — Constrained challenger | Compare one interpretable nonlinear model to the linear baseline | Same splits, same features, same cost assumptions; no promotion without robust improvement |
| 5 — Order-book/derivatives context | Archive and replay validated public data streams; add features only when data is sufficiently complete | Sequence/freshness tests, historical replay parity and incremental ablation evidence |
| 6 — Paper validation | Run only the promoted surge strategy under the existing paper-only limits | Reconciliation, operational health and a continuous recorded paper soak |

At every stage, keep the five-primary-module architecture. Feature collection/definitions belong in MARKET INTELLIGENCE; inference and proposal logic in AI PREDICTION & DECISION-MAKING; training, calibration and promotion in LEARNING & APPLICATION. Do not create separate production scripts per feature expert.

## 10. What this audit cannot yet conclude

The source code shows which features are implemented, how examples are sampled, how labels are constructed and which promotion checks run. The v4 multi-hour feature, v4 payoff-label and fit-sampling improvements are on a working branch, but code changes alone cannot tell us which feature actually led a surge on the owner's local market history.

The four SQLite databases are stored on the owner's HDD and were not read as part of this source-code audit. No actual per-feature ablation, feature-importance stability, probability reliability, paper-fill replay or per-horizon local training report has been produced here. The previous owner-provided runtime checkpoint had model_ready=false and a training summary from outcome-sampling version 2; it is stale evidence for the current version-4 label and sampling implementation and must not be used as a fresh result.

The next empirical step is a **read-only local data audit** followed by a reproducible feature-ablation run. Do not move, delete, rebuild or overwrite the four SQLite stores. Verify a consistent backup before any planned maintenance. Keep TRADING_MODE=paper, LIVE_TRADING_ENABLED=false and the loopback dashboard setting unchanged.

## 11. Research references

1. Pindza (2026), *Microstructure alpha: hierarchical learning and cross-asset transfer in cryptocurrency markets*, Frontiers in Blockchain. https://doi.org/10.3389/fbloc.2026.1811716
2. Xue and Zhou (November 2026), *Diagnostic expectations and cryptocurrency returns*, Journal of Economic Dynamics and Control. Their study of 319 Binance USDT pairs reports short-horizon negative return predictability: past one-hour returns forecast subsequent one- to four-hour returns negatively for most coins, including BTC and ETH. This is important evidence against assuming that positive recent momentum always continues. The target and identification strategy differ from this project's +5%-before-stop event. https://doi.org/10.1016/j.jedc.2026.105416
3. Wen, Bouri, Xu and Zhao (2022), *Intraday return predictability in the cryptocurrency markets: Momentum, reversal, or both*, The North American Journal of Economics and Finance. https://doi.org/10.1016/j.najef.2022.101733
4. Binance Spot WebSocket Streams — kline/trade/depth event definitions and local order-book reconstruction requirements. https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md
5. Bailey et al. (2017), *The Probability of Backtest Overfitting*. https://doi.org/10.21314/JCF.2016.322
6. Bailey and López de Prado (2014), *The Deflated Sharpe Ratio*. https://doi.org/10.3905/jpm.2014.40.5.094

**Important interpretation:** these papers inform hypotheses and evaluation design. They do not establish a profitable signal, an expected return, or a guarantee that any feature will work in this system.
