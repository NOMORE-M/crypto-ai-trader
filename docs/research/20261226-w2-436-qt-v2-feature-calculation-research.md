# W2 #436 — Q_t v2 feature and calculation research

**Decision: DESIGN ONLY.** This is a ranked, source-backed research proposal. It does not authorise code, data work, training, calibration, threshold selection, production integration, or a feature/forecast schema change. No empirical feature-gain claim is made.

## 1. Executive recommendation

Keep the Q_t population and label/evaluation contracts frozen. Retain the Q_t v1 14-column vector as the benchmark. The best-supported v2 hypotheses are (in order): (1) a one-candle taker-buy quote imbalance; (2) feature-candle close location; (3) quiet-base range relative to within-base true range; (4) quote-turnover surprise, compared directly with the existing base-volume surprise. The Q_t low-gap scalar is highly relevant to entry location but should remain evaluator-only by default; include it in a separately identified validation-only feature ablation, not the initial preferred model vector.

This ordering is a hypothesis based on source availability and distinctness from v1—not a measured predictive ranking. No admitted historical Q_t cohort is available under #347, so none of these candidates has demonstrated incremental value.

## 2. Frozen baseline and immutable boundaries

Current Q_t v1 is implemented as an isolated pure feature-row builder in `src/crypto_trader/q_t_features.py`. It uses exactly the final 21 contiguous completed Binance Spot 5m candles at a supplied cutoff: seven raw values followed by seven missingness bits.

| Existing v1 continuous column | Current calculation |
|---|---|
| `return_1` | `C_t / C_{t-1} - 1` |
| `return_3` | `C_t / C_{t-3} - 1` |
| `trend_strength` | `SMA_5 / SMA_20 - 1` |
| `rsi_fraction` | Arithmetic 14-change RSI on exactly 15 closes, divided by 100 |
| `atr_fraction` | Arithmetic 14-TR ATR on exactly 15 candles, divided by final close |
| `realised_volatility_20` | Population standard deviation of 20 simple close returns over 21 closes; not annualised |
| `log_volume_ratio_20` | `ln(1 + V_t / mean(V[t-20:t-1]))`, using base volume and excluding the feature candle from its baseline |

The Q_t base remains the twelve immediately preceding completed 5m candles. Require positive base low `L`, `base_width = (base_high - L) / L <= 1%`, and `C_t <= L * (1 + 0.05/3)`.  The feature candle does not enter its own base. Q_t identity, base low/width, feature cutoff and timestamps remain metadata, not learned inputs, except for a separately reviewed scalar proposal below.

Do not change:
- Exact ordinary-crypto Binance Spot identity and #347's source-completeness admission rule; zero exact historical rows are currently admitted.
- 21-candle suffix, 12-candle base, 5m timeframe, cutoff, continuity/completeness or Q_t eligibility boundaries.
- Four outcomes: `early_target`, `late_target`, `stop_first`, `no_event`; +5% target, -6% stop, next-future-candle-open anchor, stop-first same-candle collision, incomplete-horizon censoring.
- Eight horizons (15m, 30m, 1h, 4h, 8h, 12h, 18h, 24h), primary `tau_H = min(H/3, 15m)`, challenger tau variants, or `B = 0.1` false early-alert episodes per complete eligible-cohort UTC day.
- Natural four-class prevalence, regularised multinomial softmax baseline, purge/embargo, whole-instrument holdout, or research-only status.

## 3. Source audit: same-candle fields are available, but not uniformly present in old rows

The current normalised `Candle` model contains `quote_volume`, `trade_count`, `taker_buy_base_volume` and `taker_buy_quote_volume` as optional fields (`market_intelligence.py:503-569`). The Binance Spot kline parser maps response indices 7, 8, 9 and 10 into those fields (`market_intelligence.py:1443-1459`); the public archive parser does the same (`binance_public_data.py:403-425`). The official Binance kline response schema identifies these respectively as quote-asset volume, number of trades and taker-buy base/quote volume.

The existing broader `MarketFeatureEngine` already derives:
- one-bar and multi-bar `spot_flow.quote_imbalance_*_bars` using quote volume and taker-buy quote volume (`market_intelligence.py:3776-3832`);
- `spot_flow.trade_count_ratio_20` from the feature candle's trade count against the mean of the preceding 20 candles (`market_intelligence.py:3834-3845`).

These are not currently part of the isolated Q_t v1 vector. They show that the source data shape exists; they do not prove every legacy stored candle has the optional columns, that #347 admits any historical rows, or that the feature is predictive. The Q_t v1 validator explicitly validates base volume; a future Q_t v2 implementation would need explicit validation and missingness rules for the optional fields.

No ticker, order-book, depth, trade-by-trade capture or additional data source is proposed. Kline taker-buy share is an aggregated trade-side proxy, not order-flow imbalance (OFI), depth imbalance, or a reconstruction of queue events.

## 4. Ranked candidate hypotheses

All formulas use only the exact v1 21-candle suffix and completed feature candle (t), unless stated otherwise. They are raw, dimensionless values. No clipping, winsorising or implicit unit conversion is proposed. The rank is a research priority, not an assertion of measured importance.

### Rank 1 — one-bar taker-buy quote imbalance (preferred new signal)

```text
F_t = 2 * TBQV_t / QV_t - 1
```

Here `QV_t` is feature-candle quote-asset volume and `TBQV_t` is taker-buy quote-asset volume. Domain: `[-1, 1]`; `-1` means all measured quote turnover was taker-sell, `0` equal taker-buy/sell quote turnover, and `+1` all taker-buy. This is the same one-bar calculation already used by `MarketFeatureEngine` for `spot_flow.quote_imbalance_1_bars`, but that broader feature is not part of Q_t v1.

- **Window/cutoff:** feature candle `t` only; require the exact completed 5m kline, available no later than the feature-row availability timestamp.
- **Availability:** supported by current `Candle` fields and Binance Spot kline mapping; optional on legacy or partial records.
- **Missing/zero:** raw `None` plus missing bit 1 if either field is absent, `QV_t = 0`, or the values fail `0 <= TBQV_t <= QV_t`. A measured `F_t = 0` is valid and has missing bit 0.
- **Expected benefit:** an intrabar aggressor-side activity descriptor that is not in the current v1 close-return/indicator vector. It may distinguish a quiet candle with one-sided taker participation from one with balanced trade flow.
- **Failure/redundancy:** a 5m aggregate is coarse, may be noisy on low trade counts, and is related to close location and short returns. It does not include resting orders, cancellations, depth or price impact. Do not describe it as OFI or a directional prediction head.
- **Role/version:** learned-feature candidate. If selected, add one continuous value and one missing bit to Q_t feature schema v2; do not change the four-state label schema.

### Rank 2 — feature-candle close location

```text
CL_t = (C_t - Low_t) / (High_t - Low_t)
```

Domain: `[0, 1]`, measuring where the close sits within the feature candle's full high-low range.

- **Window/cutoff:** feature candle `t` only, all OHLC values from the same completed 5m kline.
- **Availability:** OHLC is required and validated by the current Q_t v1 candle path.
- **Missing/zero:** if `High_t = Low_t`, return `None` plus missing bit 1 because close location is undefined. A valid value of 0 or 1 is observed information, not missing.
- **Expected benefit:** a dimensionless within-bar structure feature; it can distinguish a close near the low from a close near the high even when close-to-close return is similar.
- **Failure/redundancy:** it can be strongly correlated with the taker-buy quote imbalance, `return_1`, and the close/open body. It may add little beyond v1. Do not add `(C_t - O_t) / (H_t - L_t)` or wick asymmetry at the same time in the first ablation: these share the same range and are likely redundant. A body/range value may replace CLV in a separately pre-registered alternate, not join it.
- **Role/version:** learned-feature candidate; one new continuous value and one missing bit in Q_t feature schema v2 if selected.

### Rank 3 — Q_t base range relative to typical within-base true range

For the twelve base candles `i = 1,...,12`, compute eleven true ranges using the preceding base candle close:

```text
TR_i = max(H_i - L_i, abs(H_i - C_{i-1}), abs(L_i - C_{i-1}))
R_base = ((base_high - L) / L) / median(TR_i / C_{i-1}, i=2,...,12)
```
[
R_{base}=\frac{(base\_high-L)/L}
{\operatorname{median}_{i=2,...,12}(TR_i/C_{i-1})}
\]

Both numerator and denominator are dimensionless. The numerator is the already-frozen Q_t base width; the denominator is typical one-bar true range as a fraction of the prior close inside that same base. No extra pre-base candle is needed.

- **Window/cutoff:** only the twelve base candles immediately preceding feature candle `t`; feature candle excluded.
- **Availability:** OHLC is mandatory in the existing base and therefore source-supported.
- **Missing/zero:** if the median of the eleven normalised true ranges is zero, return `None` plus missing bit 1. If the numerator is zero and the denominator positive, the measured result is 0 with missing bit 0.
- **Expected benefit:** measures how compressed the whole quiet base is relative to the typical movement of its own constituent bars; it may distinguish a compact base formed by uniformly tiny ranges from a base containing a few wider intrabase moves.
- **Failure/redundancy:** Q_t already caps base width at 1%, and v1 ATR/realised-volatility overlap with local range. A 12-bar median is a short, potentially unstable denominator. Compare it only as a single candidate and report redundancy with `atr_fraction` and `realised_volatility_20`.
- **Role/version:** learned-feature candidate; one new continuous value and one missing bit in Q_t feature schema v2 if selected.

### Rank 4 — quote-turnover surprise (compare against base-volume surprise)

```text
QVratio_t = QV_t / mean(QV[t-20:t-1])
QVT_t = ln(1 + QVratio_t)
```

Use the same prior-20 baseline window and log1p construction as v1 `log_volume_ratio_20`, changing only the volume measure from base units to quote-asset turnover. Compare it against the frozen v1 base-volume ratio on exactly the same rows; do not assume both should enter the combined vector.

- **Window/cutoff:** feature candle plus the twenty preceding completed candles; exclude feature candle from the denominator.
- **Availability:** `quote_volume` and `trade_count` are present in the current Binance kline mapping, but `Candle.quote_volume` is optional for legacy records.
- **Missing/zero:** require current and all twenty baseline quote volumes. If any is absent, or the prior-20 mean is zero, return `None` plus missing bit 1. Current quote volume zero with positive baseline yields valid value 0 and missing bit 0.
- **Expected benefit:** measures notional turnover in quote units rather than base quantity. It may better represent economic activity and liquidity relevance when compared across time within one instrument.
- **Failure/redundancy:** in the narrow Q_t low-price band, quote volume is approximately price times base volume, so it may be very highly correlated with the existing `log_volume_ratio_20`. Quote currency turnover is still not a spread, depth or executable-liquidity measure.
- **Trade-count comparator:** same source exposes trade count `N_t`. The existing engine uses `N_t / mean(N[t-20:t-1])`. Pre-register `ln(1 + N_t / mean(N[t-20:t-1]) )` as an alternative activity measure, not an automatic sixth feature or an additional simultaneous input. Require all 21 counts; zero prior mean is missing, zero current count with a positive baseline is a valid zero. Compare quote-turnover and trade-count variants individually against v1.
- **Role/version:** one of quote-turnover or trade-count surprise may be selected as a learned feature; each adds one continuous value and one missing bit to Q_t feature schema v2.

### Rank 5 — Q_t low-gap scalar (evaluator-only by default)

```text
base_gap_t = C_t / L - 1
base_gap_scaled_t = base_gap_t / (0.05 / 3)
```

`L` is the minimum low of the preceding twelve base candles. The frozen Q_t gate constrains only the upper end: `C_t <= L * (1 + 0.05/3)`. Do not clip or rescale this value into `[0, 1]`; a feature close below `L` gives a negative, valid value.

- **Window/cutoff:** same twelve base candles and completed feature close; no new source.
- **Availability/missingness:** available whenever current `QTFeatureContext` is valid; `L > 0` is already required, so it has no additional missing case for an eligible row.
- **Expected benefit:** makes the location inside the permitted low band explicit. It is the most direct candidate for separating rows near the low from rows near the upper eligibility edge.
- **Critical limitation:** it is also mechanically close to the mission's entry-low-quality (EQ) objective and overlaps with v1 returns and the existing Q_t close guard. EQ uses the later next-candle-open entry (plus costs), so the gap is not the same as EQ and does not leak future data, but a high apparent gain may simply encode entry location rather than improve early-event detection. It could increase event recall at worse EQ, or improve EQ without adding event recall.
- **Recommendation:** keep it in Q_t metadata and report its distribution and association with EQ, event recall and lead time as evaluator-only metadata first. Run one separately reported validation-only model-feature ablation to answer the research question; do not make it part of the preferred v2 vector absent incremental event-level value at the fixed false-alert budget.
- **Role/version:** evaluator-only by default; if the separate feature ablation is selected, add it as one continuous value plus missing bit in Q_t feature schema v2. Do not move the full `QTFeatureContext` or base low/high timestamps into the learned vector.

## 5. Candidates not recommended for the initial v2 vector

- **Body/range and wick asymmetry:** plausible candle-shape alternatives, but close location, body and wick measures are algebraically related through the same OHLC range. Start with one structure scalar; only replace it in a separate validation-only comparison.
- **Within-base volume compression:** possible, but likely overlaps both base-volume surprise and the base-width/true-range ratio. It also needs a choice of a stable within-base baseline. Defer rather than add multiple closely related activity measures.
- **Short-horizon impulse / local volatility:** v1 already includes `return_1`, `return_3` and `atr_fraction`; a normalized impulse risks restating their ratio. Defer unless a precise non-redundant formula is justified.
- **Order-flow imbalance/depth:** the Cont et al. OFI construction uses best-bid/ask order-book events and market depth. Those event/depth inputs are not part of the Q_t 21-candle kline row. Do not label a kline taker-buy fraction as OFI. No book/tick source or capture is proposed.
- **Trade count and quote turnover together:** count can add activity breadth, but both can rise with the same event; test as alternatives first. Existing `spot_flow.trade_count_ratio_20` makes a same-candle/20-bar comparison straightforward without introducing another source.

## 6. Literature assessment and transfer limits

1. **Cont, Kukanov & Stoikov (2014), “The Price Impact of Order Book Events.”** Using NYSE Trades and Quotes for 50 US stocks, they relate short-interval price changes to best-level order-flow imbalance and show the price-impact slope varies inversely with market depth. This supports the general hypothesis that supply/demand pressure contains information, but their OFI is built from order-book events and depth. It is not the same as Binance 5m taker-buy quote share, and the study does not validate this Q_t feature or its upward-surge lead.
2. **Silantyev (2019), “Order flow analysis of cryptocurrency markets.”** The study uses BitMEX XBTUSD perpetual trade/quote data and reports trade-flow imbalance as better than aggregate OFI for explaining contemporaneous price changes. This is the closest crypto microstructure motivation for examining taker flow, but it is a perpetual market, a different venue/product and a contemporaneous price-change result—not proof of prospective 5m Spot early-target prediction.
3. **Alexander, Heck & Kaeck (2022), “Price Discovery in Bitcoin: The Role of Limit Orders.”** Their study uses Coinbase BTC/USD Spot and finds order-book state and limit-order activity matter for price discovery. This supports keeping a future book-data hypothesis distinct from candle-only proxies. It is one asset/venue and depends on richer order-book information not present in the Q_t v1 input.
4. **López de Prado (2018), *Advances in Financial Machine Learning*, Chapter 7, §§7.3–7.4.** The discussion explains that overlapping label intervals and serial dependence can leak information across train/test boundaries; it describes purging overlapping training labels and embargoing observations adjacent to test intervals. This supports purging full-`H` outcome intervals and applying the same predeclared embargo to every v1/v2 comparison.
5. **scikit-learn probability calibration guide.** It identifies Brier and log loss as strictly proper scoring rules, while cautioning that they jointly reflect calibration, discrimination and outcome uncertainty; a lower Brier score alone does not establish better calibration. Report classwise reliability/calibration alongside proper scores, not as a substitute for the event and mission metrics.

**Literature conclusion:** the papers motivate hypotheses about activity and order flow, but none validates the proposed feature formulas on Binance ordinary-crypto Spot 5m Q_t episodes. The kline taker-buy ratio is a coarse observable proxy only. Do not add unavailable book depth or event-by-event OFI by analogy.

## 7. Scaling, imputation and zero semantics

For each continuous feature, fit all transform parameters using **non-missing training rows only**. Never fit on validation, calibration audit, final test or unseen instruments.

- **Primary matrix:** mean/std standardisation `z = (x - mean_train) / std_train`. Impute a missing continuous raw value to the training-only mean, so its transformed numeric value is 0; retain its independent missing bit as exactly 0/1 and do not scale that bit.
- **Pre-registered scaling ablation:** median/IQR scaling `z = (x - median_train) / IQR_train`, with missing values imputed to the training median. Keep the 0/1 missing bits unscaled. Compare this one alternative on the same validation development rows; do not search arbitrary transforms.
- **Zero variance/dispersion:** if training standard deviation is zero, use scale 1 and produce zero for observed values; record the feature as constant in the fitted-transform metadata. If training IQR is zero, use scale 1 similarly. Do not divide by zero, drop a column opportunistically, or derive a scale from validation/test.
- **Missingness:** optional-source missing values remain raw `None` plus missing bit 1. A measured numeric zero (flat close return, zero quote turnover with positive baseline, neutral taker imbalance, zero close location where range is nonzero) has missing bit 0. Undefined denominators or absent required source values are missing, not measured zero.
- **Coverage gate:** if a candidate has no observed non-missing value in the training partition, mark that candidate unavailable for that split; do not fabricate a value or use validation/test to make it available. Do not drop Q_t rows just because an optional v2 field is missing.
- Keep raw values, missingness, fitted parameters, ordered column names and schema identifiers separately auditable. No clipping or unregistered nonlinear transforms.

## 8. Minimal validation-only ablation plan

1. Freeze the v1 baseline, model family, regularisation search grid, row identities, split cutoffs, full-H purging and embargo before looking at candidate results.
2. Use exactly the same eligible `feature_row_id` and physical `q_episode_id` set for v1 and every candidate. Keep missing optional values as missing+flag; never create a candidate-specific complete-case cohort.
3. Preserve chronological 70/15/15 train/validation/final-test partitions and whole-instrument holdout. Purge training rows whose full-`H` outcome interval overlaps the validation/test boundary for the exact instrument/timeframe; apply the same predeclared embargo to every ablation. Keep all H and tau variants as separate evaluations, never pool them to choose a winner.
4. In an earlier internal portion of the 15% validation partition, compare v1 with one-at-a-time additions in rank order: taker-buy quote imbalance; close location; base-range/typical-TR; quote-turnover surprise versus trade-count surprise; then the separate low-gap feature ablation. Do not start with combinatorial feature search. Choose regularisation and any retained feature set using this validation-development portion only.
5. Fit mean/std scalers on the training partition only; compare the single pre-registered median/IQR alternative on validation development. Missing-value imputation and zero-variance rules are those in §7. Fit any four-class calibrator on an earlier, purged validation calibration-fit segment and assess it on a later disjoint validation calibration-audit segment. Do not use that later audit segment to select features, transforms or hyperparameters.
6. Once a single candidate/transform/regularisation/calibration procedure is frozen on validation, evaluate the final chronological test and unseen-instrument holdout once as report-only. Never use test results to choose a candidate, threshold, tau or calibration method.
7. Keep natural class prevalence and all four labels. No oversampling, class weighting, manufactured negatives, class merging, extra heads or threshold relaxation.
8. Report event-level recall and earliest valid warning lead alongside the unchanged `B = 0.1` false-alert budget over complete eligible-cohort UTC days. Also report classwise reliability/calibration, multiclass log loss, multiclass Brier score (and, where possible, its reliability/resolution/uncertainty decomposition), and mission metrics EQ, CR, GB and maximum adverse excursion. Use event-, instrument- and time-block-aware uncertainty estimates; do not use row-IID confidence intervals.
9. Keep the empty #347 admitted cohort visible. Until cohort admission and complete labels exist, the result is a design/availability audit only; no empirical gain, calibration, event recall or economics can be computed.

## 9. Forecast time semantics

The production `ModelForecast` schema v2 currently has `generated_at`; the current linear model assigns it the feature `as_of` event time. The prediction coordinator separately records runtime-only `PredictionAssessment.inference_completed_at` after the synchronous model call. These are not interchangeable.

For a future, separately versioned Q_t early-forecast DTO, use explicit distinct fields:

- `feature_as_of`: exchange event-time close of the feature candle.
- `feature_available_at`: actual time the completed feature candle/row was received and available to the application (the Q_t row's existing `available_at`).
- `inference_started_at` and `inference_completed_at`: injected-clock runtime times around the synchronous model call; completion is not necessarily public warning availability.
- `forecast_available_at`: actual UTC time the forecast has completed inference, validation and packaging and is first available to the downstream consumer. Capture it at publication/hand-off time; require it not to precede feature availability or inference completion.
- `first_future_candle_open_at`: the label/execution anchor (feature\_as\_of+1ms). This event-time boundary is not a receipt or processing timestamp.
- `order_submitted_at`: actual execution-layer submission timestamp, distinct from all forecast timestamps and no earlier than both forecast availability and the first future candle open.

Credit a real-time warning only when `forecast_available_at < canonical_target_time`; compute earliest lead as canonical target upper-bound time minus `forecast_available_at`. Do not use `feature_as_of` or the production v2 `generated_at` field as proof that a warning was available then. Keep the production `ModelForecast` v2 reader/writer and its historical/event-time semantics unchanged.

The current #397 early-forecast DTO proposal uses a generic `generated_at` label for availability. This research recommends replacing that ambiguous name with `forecast_available_at` before any implementation: that is a breaking field-contract clarification and would require a separately versioned Q_t early-forecast DTO revision. It does **not** justify a production `ModelForecast` schema-v2 change here.

## 10. Schema/version impact and implementation boundary

- Current Q_t feature schema v1 remains exactly 14 columns. If any candidates are later accepted, introduce a separate Q_t feature schema v2 with an explicit ordered vector, one missing bit per optional continuous field, raw-unit definitions and a versioned feature fingerprint. Do not append columns silently to v1.
- The separately proposed Q_t early forecast DTO would need its own version revision to replace ambiguous `generated_at` availability semantics with `forecast_available_at`; keep it distinct from production forecast schema v2.
- Do not change production `feature_schema_version`, market-feature definition version, `ModelForecast`, `surge_probability`, label/sampling/calibration versions, model artifacts, registry, decision policy, training or inference code in this task.
- Any implementation requires a separate research-lead authorisation, exact candidate set and feature schema, plus new synthetic tests for formulas, zero/undefined values, cutoff/future invariance, missing-source compatibility, missingness bits, scale fitting and forecast timestamp ordering.

## 11. Sources and references

### Repository source baseline (current main, rechecked 26 December 2026)

- `src/crypto_trader/q_t_features.py:24-46,57-95,98-114,243-260,277-312` — v1 column names, metadata/vector separation, cutoff, Q_t eligibility and exact calculations.
- `src/crypto_trader/market_intelligence.py:503-569,1443-1459` — `Candle` optional quote/trade fields and Binance kline parser; `:3776-3845` — existing quote imbalance and trade-count ratio calculations.
- `src/crypto_trader/binance_public_data.py:403-425` — the same quote volume, trade-count and taker-buy fields in the public kline archive parser.
- `src/crypto_trader/q_t_labels.py:37-46,82-108,139-160` — frozen eight horizons, tau variants and four-state next-candle anchor label contract.
- `src/crypto_trader/ai_prediction_decision.py:212-250`; `src/crypto_trader/learning_application.py:1968`; `docs/contracts/model_signal.md` — production forecast schema v2 and event-time `generated_at` semantics; runtime inference completion remains a separate assessment timestamp.

### External literature and data contracts

- Cont, R., Kukanov, A. & Stoikov, S. (2014). “The Price Impact of Order Book Events.” *Journal of Financial Econometrics*, 12(1), 47–88. https://doi.org/10.1093/jjfinec/nbt003
- Silantyev, E. (2019). “Order flow analysis of cryptocurrency markets.” *Digital Finance*, 1(1), 191–218. https://doi.org/10.1007/s42521-019-00007-w
- Alexander, C., Heck, D. & Kaeck, A. (2022). “Price Discovery in Bitcoin: The Role of Limit Orders.” SSRN 4150979. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4150979
- López de Prado, M. (2018). *Advances in Financial Machine Learning*, Chapter 7, “Cross-Validation in Finance,” §§7.3–7.4, pp. 104–107. https://agorism.dev/book/finance/ml/Marcos%20Lopez%20de%20Prado%20-%20Advances%20in%20Financial%20Machine%20Learning-Wiley%20%282018%29.pdf
- scikit-learn, “Probability calibration” and “Log loss” documentation. https://scikit-learn.org/stable/modules/calibration.html and https://scikit-learn.org/stable/modules/model_evaluation.html#log-loss
- Binance Spot REST API, “Kline/Candlestick data” response fields. https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data

## 12. Scope and safety

Design-only source/literature inspection. No code or test file changes, model implementation, inference, training, calibration, artifact/registry access, threshold selection, public-data request, owner data/store access, quote capture, archive download, backfill, replay, OOS/economic evaluation, promotion, testnet or live activity occurred. #347 remains at zero admitted exact historical Q_t rows; #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; TOWNS runner hard-locked.
