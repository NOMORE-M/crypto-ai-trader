# W2 #449 — Q_t precursor feature research

**Decision: RESEARCH ONLY.** Preserve the frozen Q_t v1 14-column vector and the current isolated v2 six-column candidate bundle. Recommend at most two new, separately identified hypotheses for a later authorised synthetic calculation/design task: (1) feature-candle taker-flow pressure relative to the preceding Q_t base, and (2) feature-candle true-range expansion relative to that base. These are hypotheses, not selected features or evidence of predictive gain. No code, schema, labels, model, training, calibration, threshold, data or runtime changes are authorised by this note.

## 1. Existing contract and decision context

Q_t v1 remains seven continuous candle-derived values followed by seven missingness bits: `return_1`, `return_3`, `trend_strength`, `rsi_fraction`, `atr_fraction`, `realised_volatility_20` and `log_volume_ratio_20`. It uses the exact final 21 contiguous, complete Binance Spot 5m candles. The 12 bars immediately before feature candle `t` form the quiet base; the feature candle is excluded from base membership. Q_t eligibility remains positive base low, base width no more than 1%, and feature close no higher than `L * (1 + 0.05/3)`. Q_t v1 identity, 21/12-bar windows, row cutoffs and eligibility remain frozen.

The isolated v2 candidate bundle is already three continuous values plus three missingness bits: (a) one-candle taker-buy quote imbalance, `2 * taker_buy_quote_volume / quote_volume - 1`; (b) feature-candle close location, `(close - low) / (high - low)`; and (c) base width divided by the median of the eleven normalised true ranges from base candles 2–12. It uses explicit microstructure receipt/availability metadata for the feature-candle imbalance, preserves missing values, and is not imported by production. The v2 candidate schema and ordered six-column vector stay unchanged.

**Why this is a narrow follow-up:** v1 already covers returns, trend, RSI, ATR, realised volatility and base-volume surprise. The v2 bundle already covers the raw one-candle taker-buy share, candle close location and relative base compression. The next hypotheses therefore need to capture (i) whether flow is *unusual relative to this specific quiet base*, or (ii) whether the feature candle's range has expanded relative to that base. Merely adding raw activity/volatility columns is not sufficient.

## 2. Ranked recommendation

| Rank | Candidate | Recommendation | Incremental hypothesis |
|---|---|---|---|
| 1 | Relative taker-flow pressure, `ΔI_t` | **Recommend for a later isolated research calculation**, subject to per-row source availability and coverage evidence. Compare robust-median and quote-volume-weighted baselines as alternatives, not two simultaneous features. | Distinguishes a feature candle whose taker-buy pressure has shifted from the preceding quiet base from a candle with the same raw imbalance against a persistently one-sided base. |
| 2 | Feature-candle true-range expansion, `TRX_t` | **Secondary candidate** for a later isolated calculation. Keep it out unless it adds information beyond v1 ATR and the current v2 base-range ratio. | Measures the size of the feature candle's completed range relative to normal movement inside the immediately preceding quiet base; it is distinct from close location, which describes position within the feature candle's range. |

No third preferred candidate is recommended. Quote-turnover and trade-count surprise are assessed below as *one-at-a-time alternatives* to v1 base-volume surprise, not as an additive feature pair.

## 3. Candidate 1 — relative taker-flow pressure

For each completed 5m candle `j`, let `QV_j` be quote-asset volume and `TBQV_j` be taker-buy quote-asset volume. Define the candle's signed taker-buy quote imbalance:

```text
I_j = 2 * TBQV_j / QV_j - 1
```

Its domain is [-1, 1]: -1 means all measured quote turnover was taker-sell; 0 is balanced buy/sell taker quote turnover; +1 means all measured turnover was taker-buy. This is the same *type* of aggregate kline ratio as current v2's one-candle feature, not order-flow imbalance (OFI).

### Baseline and exact alternatives

The twelve base candles are `j = t-12, ..., t-1`. Use the robust median as the primary candidate:

```text
I_base_median = median(I_(t-12), ..., I_(t-1))
ΔI_median_t = I_t - I_base_median
```

For an even sample of twelve, the median is the arithmetic mean of the sixth and seventh values after ascending sort (1-based positions). Each bar has equal weight; one high-turnover base candle cannot dominate the baseline.

Pre-register one aggregate/quote-volume-weighted comparator:

```text
I_base_weighted = sum(TBQV_j, j=t-12..t-1)
                  / sum(QV_j, j=t-12..t-1) * 2 - 1
ΔI_weighted_t = I_t - I_base_weighted
```

Equivalently, `I_base_weighted = sum(QV_j * I_j) / sum(QV_j)`. This gives larger quote-turnover base candles more influence and estimates the base's aggregate taker pressure. It is not as resistant to one extreme high-volume candle as the median. Compare `ΔI_median_t` with `ΔI_weighted_t` and raw `I_t` as three predeclared alternatives; select at most one in any later vector. Do not append both baseline variants or keep raw `I_t` as well merely to increase feature count.

Both deltas are dimensionless and lie in [-2, 2]. Positive values mean the feature candle has more buy-side taker pressure than its base; negative values mean less. A measured zero is valid and means no shift from the chosen baseline.

### Window, availability and missingness

- Use only the feature candle and its twelve immediately preceding base candles, all exact-instrument Binance Spot 5m klines. No later candle, trade, quote or book event is used.
- Require finite `QV_j > 0` and finite `0 <= TBQV_j <= QV_j` for **all thirteen** candles. A missing field, zero/negative quote-volume denominator, non-finite value or out-of-range taker-buy volume makes the candidate `None` with its missing bit set. Do not average only the available subset: a changing subset changes the baseline population and can manufacture a flow shift.
- The current v2 raw `I_t` remains separately defined. Missing base flow does not invalidate the Q_t row, remove the row from the cohort, or convert a missing value to neutral zero.
- Keep `trade_count` outside the formula as a reliability diagnostic. Report missingness and coverage by trade-count strata; do not invent a minimum trade-count gate without a separately justified, predeclared rule.
- The feature cutoff remains `feature_as_of = feature_candle.close_time`. The feature candle must be complete. The actual kline response receipt/availability time must be no later than the feature-row availability time; never treat exchange event-time close as proof that the application received the kline at that instant.

**Source-provenance limitation:** `Candle` already has optional `quote_volume` and `taker_buy_quote_volume` fields, and the Binance Spot kline parser maps them. The current `QTMicrostructureObservation` carries `received_at` and `available_at` for the feature-candle observation, but ordinary `Candle` rows do not carry per-candle receive timestamps. A future point-in-time implementation must prove that the twelve base candles' optional flow fields belonged to the same complete source snapshot available by the row's actual availability (or give each observation its own receipt/availability metadata). Historical archive event timestamps alone cannot establish when a consumer actually received those fields. Do not reconstruct missing receipt times from `close_time`.

### Why this may add information, and what would falsify it

The current v2 `I_t` describes the absolute taker-buy share in the feature candle. `ΔI_t` instead measures a change from the local base regime. For example, the same `I_t = 0.2` is a positive shift after a base median of 0 but a negative shift after a base median of 0.4. This contextual change could distinguish a new flow imbalance from a base that was already persistently buy- or sell-heavy.

The candidate is falsified or not advanced if its availability/missingness is unacceptable; if `ΔI` is effectively redundant with raw `I_t`, close location or v1 short returns; if its signals arrive at/after the canonical target time; or if a later predeclared, same-row comparison shows no incremental event-level value at the frozen false-alert budget and worsens lead time or entry-low quality. The weighted variant should lose priority if one or two high-turnover base bars control it while the median version remains stable. No such comparison was run here.

## 4. Candidate 2 — feature-candle true-range expansion

For each candle `j`, use the standard true range:

```text
TR_j = max(
    high_j - low_j,
    abs(high_j - close_(j-1)),
    abs(low_j - close_(j-1))
)
NTR_j = TR_j / close_(j-1)
```

Let the twelve base candles be `t-12, ..., t-1`. The proposed feature is:

```text
TR_base_median = median(NTR_(t-12), ..., NTR_(t-1))
TRX_t = NTR_t / TR_base_median
```

The first base true range uses `close_(t-13)`; the existing 21-candle suffix contains that preceding close. The feature-candle true range uses the last base close `close_(t-1)`. The twelve base bars, not the feature candle, form the denominator. For twelve values, use the arithmetic mean of the sixth and seventh sorted values. This is a non-negative dimensionless ratio: 1 means the feature candle's normalised true range equals the median base true range; values above 1 indicate expansion and values below 1 indicate contraction. Do not clip, log-transform or winsorise it in this research definition.

Require the exact completed 21-candle suffix, valid positive closes and valid OHLC throughout, and a positive base median. A zero median makes `TRX_t` undefined: retain `None` plus a missing bit; do not divide by zero or replace the value with zero. A genuinely flat feature candle with positive base median produces a valid zero. True range includes gaps from the previous close; using only `high - low` would miss an opening gap and is not the selected definition.

### Redundancy and falsification

- **v1 `atr_fraction`:** ATR is a 14-true-range arithmetic average over the fixed last 15 candles divided by the feature close; it includes the feature candle and smooths it with prior movement. `TRX_t` is a single-bar shock divided by the median of the twelve immediately preceding base ranges. They are related, but not identical. Its claimed addition must survive a comparison conditional on v1 ATR.
- **v2 `qt_base_range_to_typical_true_range`:** current v2 measures the *whole base width* divided by the median of eleven within-base normalised true ranges, and excludes the feature candle. `TRX_t` instead measures the feature candle's true range relative to the twelve base true ranges. The numerator and candle set differ; nevertheless, compressed bases will mechanically affect both and their redundancy must be measured.
- **v2 `feature_close_location`:** close location measures where the close lies within the current high-low range, not the size of that range relative to the base. A high close location can coexist with a small range; `TRX_t` is intended to distinguish the range magnitude.
- The candidate is falsified if elevated `TRX_t` is mainly observed once the target has already been touched, produces no strictly pre-target availability, is redundant with v1 ATR/current v2 compression, or fails to improve event recall/lead time/entry quality at the unchanged false-alert budget. It should be a separately reported candidate, not a reason to alter Q_t eligibility or the early-target label.

## 5. Activity alternatives — compare, do not add both

The frozen v1 activity column is:

```text
v1_log_volume_ratio_20 = ln(1 + base_volume_t / mean(base_volume_(t-20..t-1)))
```

The feature candle is excluded from the twenty-bar baseline. Two alternatives can be compared **separately, on exactly the same rows and split assignments**:

```text
quote_turnover_surprise_t = ln(1 + quote_volume_t
                                  / mean(quote_volume_(t-20..t-1)))

trade_count_surprise_t = ln(1 + trade_count_t
                              / mean(trade_count_(t-20..t-1)))
```

Both are dimensionless natural-log ratios. For each alternative, require its feature value and all twenty preceding values to be valid and the preceding mean to be positive. A measured current zero with a positive baseline is a valid zero; an absent field or zero baseline is missing, not a numeric zero. Keep the feature candle out of its own baseline. Do not mix base volume, quote turnover and trade count into one synthetic numerator.

**Quote turnover:** it measures quote-notional activity rather than base-unit quantity and can reduce some price-level scaling of base volume. But within a short quiet-base window `quote_volume ≈ price * base_volume`; it may simply restate v1 volume surprise plus price changes. Rank it as the first *replacement comparator* if the base-volume ratio's units/price drift look problematic, not as an additive preferred feature.

**Trade count:** it measures the number of prints, not traded size. It can separate many small trades from fewer large trades, but is sensitive to exchange aggregation, order splitting and low-count noise. Keep it as a second replacement comparator, below quote turnover. Neither alternative has a source-backed reason to join the preferred vector alongside v1 base-volume surprise without a same-row incremental comparison. Do not add quote-turnover and trade-count surprise together by default.

## 6. Liquidity and flow reliability: what the supported sources do and do not provide

| Input / concept | Available from the supported 5m kline | Research treatment |
|---|---|---|
| OHLC, base volume, quote-asset volume, trade count, taker-buy base and quote volume | Yes. These are explicit Binance Spot kline response fields; the current `Candle` model and parser map the optional quote/trade/taker-buy fields. | Eligible candle-derived inputs, subject to completed-bar and receipt-time checks. |
| Taker-buy quote share / relative taker pressure | Derivable from kline quote volume and taker-buy quote volume. | Coarse aggregated trade-side proxy only; not OFI, not queue imbalance and not proof of price impact. |
| Trade-count and quote-turnover ratios | Derivable from kline trade count / quote volume history when all source values are present. | Activity alternatives and reliability strata only until separately compared. |
| Best bid/ask, spread at the feature cutoff, depth at levels, queue imbalance | No. Requires a timestamped ticker/top-of-book or depth snapshot, not the kline row. | Exclude from this feature pass. Existing point-in-time audit says raw ticker/book observations normally arrive after the candle cutoff and optional observation capture defaults off. |
| OFI from limit orders, market orders and cancellations | No. Requires event-by-event best-bid/ask price and size changes, including depth state. | Explicitly reject as a kline-derived feature. |
| VPIN / volume-time toxicity | No. Requires buyer/seller-classified trade flow allocated into volume buckets and a volume-time calculation. | Explicitly reject as a five-minute kline feature. Do not relabel aggregate taker-buy share as VPIN. |
| Market impact, replenishment, queue position or executable depth | No. Not identified by OHLCV or taker-buy aggregates. | Exclude; would require a separate, approved, point-in-time market-data contract. |

The Binance API documents kline quote asset volume, number of trades and taker-buy base/quote volumes as distinct fields. This availability does not mean every legacy stored candle contains all optional fields or that historical receipt-time provenance exists. Report field coverage and missingness; do not use a data-quality score, trade count or quote volume as a liquidity label without independent validation.

## 7. Literature and transfer limits

1. **Cont, Kukanov & Stoikov, “The Price Impact of Order Book Events,” Journal of Financial Econometrics 12(1), 47–88 (2014), [doi:10.1093/jjfinec/nbt003](https://doi.org/10.1093/jjfinec/nbt003).** The study uses NYSE Trades and Quotes for 50 US stocks. Its OFI is constructed from best-bid/ask order-book events and depth; short-interval price impact varies inversely with depth. This supports a general supply/demand-pressure hypothesis, but it specifically warns against calling a kline taker-buy ratio OFI. The asset class, market structure and data resolution are not Binance Spot 5m Q_t.

2. **Silantyev, “Order flow analysis of cryptocurrency markets,” Digital Finance 1(1), 191–218 (2019), [doi:10.1007/s42521-019-00007-w](https://doi.org/10.1007/s42521-019-00007-w).** The study analyses BitMEX XBTUSD perpetual trade and quote data and reports that trade-flow imbalance explains contemporaneous price changes better than aggregate OFI. This is relevant crypto microstructure motivation for inspecting taker flow, but it is a perpetual contract with trade/quote data, and the reported relationship is contemporaneous. It does not validate a future 5m Binance Spot Q_t warning.

3. **Kitvanitphasu, Kyaw, Likitapiwat & Treepongkaruna, “Bitcoin wild moves: Evidence from order flow toxicity and price jumps,” Research in International Business and Finance 81, article 103163 (January 2026; early online 16 October 2025), [doi:10.1016/j.ribaf.2025.103163](https://doi.org/10.1016/j.ribaf.2025.103163).** This peer-reviewed Bitcoin study uses high-frequency data and VPIN, a volume-synchronised probability-of-informed-trading measure, in a VAR analysis and reports predictive association with future price jumps. Its frequency and volume-time trade inputs are not reproduced by a single five-minute kline. The paper argues for investigating flow toxicity with fit-for-purpose data; it does not justify a VPIN proxy built from the present Q_t candle fields.

4. **Zaremba, Bilgin, Long, Mercik & Szczygielski, “Up or down? Short-term reversal, momentum, and liquidity effects in cryptocurrency markets,” International Review of Financial Analysis 78, article 101908 (November 2021), [doi:10.1016/j.irfa.2021.101908](https://doi.org/10.1016/j.irfa.2021.101908).** Across daily prices for more than 3,600 cryptoassets during 2015–2021, the paper reports that reversal varies with liquidity and that the largest, most tradeable coins exhibit daily momentum. This changes the design recommendation: liquidity is a reason to stratify and report heterogeneity, not a universal sign rule or permission to add unmeasured spread/depth features. Daily cross-sectional results do not establish intraday 5m Spot continuation.

**Literature conclusion:** the evidence motivates bounded hypotheses about taker flow and local range expansion, but none validates these exact formulas, the Q_t low-base population, or an early-target forecast. Transfer limits are substantive, not footnotes.

## 8. Point-in-time, leakage and missingness contract for any later calculation

- Preserve exact Binance Spot instrument identity and `5m` timeframe. Use the exact 21-candle v1 suffix and the same feature-row identity/cutoff. Do not change Q_t eligibility, base low/width, labels, horizons, `tau`, episode IDs, outcomes or re-arm.
- `feature_as_of` is the feature candle's UTC `close_time`; it is an event-time boundary. Use only completed, aligned, contiguous candles. The actual source snapshot receipt and `available_at` must be no later than the feature row's actual availability. A kline timestamp is not a receipt timestamp.
- The feature candle must be complete before calculating OHLC, quote flow or range expansion. An in-progress candle is unavailable, not a partial feature. No future candles or post-cutoff top-of-book/trades may enter the row.
- For relative flow, the feature and every base kline must have valid quote-volume/taker-buy-quote-volume values; do not calculate a median from a changing subset. Record `None` and a missing bit for unavailable data; retain the Q_t row and its label.
- For true-range expansion, require the one preceding close for each true range, valid OHLC and positive median base true range. Zero denominator is missing; valid zero feature true range with positive baseline is observed zero.
- For quote-turnover/trade-count alternatives, require all 21 source observations and a positive preceding-20 mean. Current value zero with positive baseline is observed zero.
- Preserve each raw value, missing bit, source identity, source snapshot/receipt provenance, formula ID and ordered schema metadata. Do not impute, scale, clip, winsorise, fit transforms or use later partitions in this task.
- Synthetic formula fixtures must check exact hand calculations, weighted-versus-median behavior, zero/missing/out-of-range inputs, all-12/all-20 completeness, timestamp order, identity mismatches, incomplete candles, gap-aware true range, zero median, and invariance when future candles are appended. No market or model results are produced by those fixtures.

## 9. Future falsification plan — not run in this task

If a separately authorised later task admits a valid cohort, compare one candidate at a time on identical feature-row IDs, event IDs, H/tau, chronological purged splits and unseen-instrument holdout. Keep the existing v1 and current v2 bundle frozen as the benchmark. Do not change the four outcome classes or select a new horizon, `tau`, threshold or false-alert budget in a feature-comparison pass.

For each candidate, require evidence of incremental value beyond the existing vector—not merely correlation with a label or a better training score. Report optional-source coverage/missingness first; event recall, strict pre-target lead-time distribution and false-alert episodes per complete eligible UTC day at the already frozen budget; and entry-low quality / cost-complete execution only where later task scope permits it. Keep each H/tau and fitted/unseen slice separate. If a candidate improves a generic score but reduces strict pre-target warning, worsens EQ, violates the frozen false-alert budget or only works on one liquidity stratum without a predeclared explanation, do not advance it.

This is a falsification plan only. #347 currently admits zero exact historical ordinary-crypto Q_t rows; this research task fetched no market data and produced no sample, prediction, calibration, OOS or economic result.

## 10. Synthetic acceptance cases for a later formula-only implementation

- Twelve base candles with `I_j = 0` and feature `I_t = 0.4` produce `ΔI_median = 0.4`; a base median of 0.4 with the same feature value produces zero. Raw `I_t` alone cannot distinguish these cases.
- Eleven balanced base candles and one high-turnover extreme candle distinguish the unweighted median baseline from the quote-volume-weighted aggregate; a test must hand-check both formulas and prove only one variant is emitted.
- A missing base `QV`, zero base `QV`, absent taker-buy field or `TBQV > QV` makes relative flow missing, never neutral zero. A balanced observed candle produces zero with missing bit 0.
- A base with twelve normalised true ranges all equal to 0.002 and feature `NTR_t = 0.004` gives `TRX_t = 2`; feature `NTR_t = 0.001` gives 0.5. A gap-driven true range uses previous close; a zero median is unavailable.
- Quote-turnover and trade-count surprise each use their own exact preceding-20 denominator; tests must show that a valid current zero differs from a missing input and that neither alternative is silently appended to v1.
- Appending future candles must not change any feature at a fixed cutoff. A feature candle not yet closed or a source observation received after row availability must be rejected or marked unavailable, not backdated.

## 11. Sources and repository evidence

**External literature / source documentation**

- Cont, Kukanov & Stoikov (2014), *Journal of Financial Econometrics*: https://doi.org/10.1093/jjfinec/nbt003
- Silantyev (2019), *Digital Finance*: https://doi.org/10.1007/s42521-019-00007-w
- Kitvanitphasu et al. (2026), *Research in International Business and Finance*: https://doi.org/10.1016/j.ribaf.2025.103163
- Zaremba et al. (2021), *International Review of Financial Analysis*: https://doi.org/10.1016/j.irfa.2021.101908
- Binance Spot REST API, `GET /api/v3/klines`: https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data

**Current repository contracts inspected**

- `src/crypto_trader/q_t_features.py` — Q_t v1 21-candle builder, 12-bar eligibility base and frozen 14-column vector.
- `src/crypto_trader/q_t_features_v2.py` — isolated three-candidate v2 calculation and `QTMicrostructureObservation` receipt/availability contract.
- `src/crypto_trader/market_intelligence.py` — optional `Candle.quote_volume`, `trade_count`, `taker_buy_quote_volume` fields and Binance kline parser mapping.
- `docs/research/20261226-w2-436-qt-v2-feature-calculation-research.md` and `docs/research/20261226-w2-445-qt-v2-candidate-calculation.md` — earlier ranking and exact v2 formulas.
- `docs/research/20261226-w2-392-point-in-time-feature-readiness.md` — optional-field coverage/availability limitations and exclusions.

## 12. Scope, evidence and safety

- Documentation-only literature and repository-source inspection. No production or research source implementation, no tests run, no market data requested/downloaded, no owner files/stores/runtime accessed, and no quote capture, archive request, backfill, replay, model training, calibration fitting, threshold selection, OOS/economic evaluation, feature promotion, testnet or live activity.
- No historical Q_t rows are admitted under #347; no feature gain, recall, lead-time, calibration, execution or economic result was measured. Results: **none produced**.
- Q_t v1 and the present v2 six-column candidate bundle remain frozen. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; TOWNS runner remains hard-locked.

**Worker:** 2  
**Issue:** #449  
**Branch:** `w2/qt-precursor-feature-research-20261226`
