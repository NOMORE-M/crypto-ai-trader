# W2 #445 — isolated Q_t v2 candidate calculations

**Status: synthetic calculation implementation; no predictive-performance evidence.**

## Scope and schema

The new `src/crypto_trader/q_t_features_v2.py` module builds a research-only candidate bundle for one structurally eligible Q_t row. It delegates the completed 21-candle suffix and quiet-base eligibility contract to the unchanged Q_t v1 builder. It does not modify or append to the frozen Q_t v1 14-column vector.

Candidate schema:
- ID: `q_t_feature_v2_candidates_v1`; version: `2`.
- Continuous values, in order: `taker_buy_quote_imbalance`, `feature_close_location`, `qt_base_range_to_typical_true_range`.
- The three corresponding `.is_missing` flags follow the continuous values in the ordered six-column bundle. Flags are Boolean metadata and serialize to unscaled Decimal 0/1 in `ordered_vector`.
- Raw values are `Decimal | None`. Missing candidates stay `None`; this module does no imputation, fitting, scaling or clipping.
- `QTFeatureV2CandidateBundle` keeps row identity, exact instrument identity, feature-candle open, feature cutoff, row availability and Q_t context outside the vector.

## Formulas and windows

1. **One-candle taker-buy quote imbalance**

   `2 * taker_buy_quote_volume / quote_volume - 1`

   The feature-candle observation only is accepted when `quote_volume > 0` and `0 <= taker_buy_quote_volume <= quote_volume`. Its domain is [-1, 1]. A balanced measured value of zero is valid. Missing fields, non-finite values, zero/negative quote volume and out-of-range taker-buy volume return `None` with an explicit missing reason.

2. **Feature-candle close location**

   `(close - low) / (high - low)`

   Only the completed feature candle is used. A non-flat range yields [0, 1], including valid observed endpoints. A flat candle (`high == low`) returns `None` with `flat_feature_candle`; it is not imputed to zero.

3. **Q_t base range relative to typical within-base true range**

   For the twelve candles immediately preceding the feature candle, take the eleven true ranges from base candles 2..12:

   `TR_i = max(high_i - low_i, abs(high_i - close_(i-1)), abs(low_i - close_(i-1)))`

   `R_base = ((base_high - base_low) / base_low) / median(TR_i / close_(i-1))`

   The base uses exactly the same 12-candle window as the v1 Q_t context; the feature candle and the prior pre-base candle are excluded. If the median normalised true range is zero, the result is `None` with `zero_median_within_base_true_range`. A zero base width with a positive denominator remains a measured zero.

All arithmetic is Decimal. The median of eleven values is the sixth sorted value (zero-based index five); there is no interpolation or extra pre-base candle.

## Optional microstructure provenance

`QTMicrostructureObservation` is a typed optional input carrying the `Instrument`, timeframe, exact candle-open timestamp, `received_at`, `available_at`, quote volume, taker-buy quote volume and trade count. Its identity must match the feature row's exchange, market, product and exact symbol; timeframe must be `5m`; candle open must match the feature candle.

Receipt and availability timestamps must be timezone-aware, at or after the completed feature-candle cutoff, in chronological order (`available_at >= received_at`), and no later than the feature row's `available_at`. Valid timestamps are normalised to UTC in output metadata. A wrong identity/timeframe/candle or invalid/future timestamp excludes that observation from the imbalance calculation and records an `exclusion_reason`; malformed timestamp inputs are retained as received in provenance metadata with the invalid-time reason. Missing or invalid quote fields record a quote-imbalance missing reason. No zero is substituted.

`trade_count` is retained in provenance metadata only. It is not a feature in this first candidate bundle; trade-count surprise remains a separately compared alternative under the #436 design note.

## Synthetic coverage and boundaries

`tests/test_q_t_features_v2.py` covers hand-computed formulas, inclusive imbalance bounds, missing/invalid quote inputs, missing observation, trade-count separation, flat candle, zero median, mismatched instrument/timeframe/candle, future receive/availability timestamps, exact base-window boundaries and invariance to appended future candles.

No production module imports this transformer. No v1 vector, eligibility threshold, labels, outcome evaluator, model, forecast, training, calibration, dashboard, decision or execution path is changed. No public or owner data was fetched or read, and no real-data feature gain or market-performance result is produced. Q_t v1 remains the benchmark; scaling/missingness preprocessing is reserved for the separately assigned #446.
