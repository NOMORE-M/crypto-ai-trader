# Research-only cross-venue early-surge ablation

**Status:** Offline research harness only. This does not register a model, alter production features, change scheduled training, or affect paper/live trading.

## Purpose

The cross-venue identity, history and point-in-time feature layers now exist as separate research foundations. This follow-up tests one narrow question:

> Do verified, fresh, same-quote external Spot features add useful early-surge prediction information beyond the existing price/market baseline?

The experiment compares two early-surge research heads:

- **Baseline:** the existing base feature vector only.
- **Cross-venue:** the same base vector plus only the `cross_venue.*` feature family.

Both use the exact same already-purged chronological training, validation and untouched test partitions. The existing early-surge trainer fits feature scaling and weights on training rows, fits probability temperature on the earlier purged validation-fit subset, audits calibration on later untouched validation rows, and reports test metrics only on the held-out test partition.

## Data contract

The caller supplies:

1. An `AssetIdentityRegistry` with owner-reviewed canonical asset identities and effective-dated exact instrument aliases. The repository does not ship a guessed ticker map.
2. An existing `WalkForwardSplit` of labelled feature examples. Build and purge this split before invoking the ablation.
3. A history resolver that returns preloaded `VenueHistorySlice` values for each primary instrument and feature timestamp.

The history resolver performs no work inside this harness beyond returning already obtained slices. The harness itself makes no HTTP requests and has no database, archive or exchange-client dependency.

For every example timestamp, the merged `CrossVenuePointInTimeFeatureCalculator` remains responsible for:
- exact effective-dated asset identity and active Spot aliases;
- same quote asset, excluding the primary exchange and derivatives;
- completed source candles and publication lag;
- maximum source age and cross-venue timestamp synchrony;
- contiguous return and volume windows, without filling or bridging missing bars.

The feature calculation is performed independently at each row's own `as_of`. A resolver may return later candles in a preloaded slice, but the point-in-time calculator must exclude any candle not published by that row's timestamp. The training split, validation split, test split, target labels, sample order and outcome windows are unchanged.

## Coverage and fail-closed behaviour

The report includes configured and fresh external venue coverage, mean coverage ratio, fresh venue observations, and per-feature availability counts for training, validation and test separately.

The cross-venue model fit is skipped unless at least one training example has a fresh, verified external Spot venue. Coverage in validation or test alone is not considered training evidence. Existing `cross_venue.*` names on an input example cause an error rather than being silently overwritten.

When source features are unavailable, their values remain missing (`None`) and the existing trainer's missingness indicators apply. The harness does not convert missing observations into synthetic returns, volume or prices.

## Output

`CrossVenueEarlySurgeAblation.run()` returns a metrics-only dictionary containing:
- the baseline research result;
- the cross-venue result, or an explicit `skipped_no_training_coverage` status;
- unchanged partition sample counts;
- per-partition source coverage and feature availability;
- explicit flags stating that there is no production integration, model registration or trading effect.

The cross-venue-only fit selects the `cross_venue` family. It does not include other optional feature families, so the comparison isolates the incremental cross-venue contribution relative to the base feature vector. Run existing price-structure, Spot-flow, Spot-depth and volatility ablations separately on the same split when comparing all families.

## Interpretation rules

Do not retain a feature family because one test split looks better. Review:
- test average precision and positive support;
- Brier score and Brier skill against the training-prevalence reference;
- log loss and calibration status / calibration audit counts;
- precision and recall at the fixed probability threshold;
- number of selected early-surge signals and their after-cost evidence coverage;
- configured, fresh and synchronous venue coverage in every partition.

A test metric without adequate test positives, or a score from an uncalibrated head, is not evidence of improvement. The experiment is descriptive and comparative, not a significance test or a profitability claim. Any follow-up multi-period or unseen-instrument comparison must keep the same purging, calibration and held-out discipline.

## Deliberately excluded

- No built-in canonical alias catalogue or ticker-only identity inference.
- No automatic exchange downloads or historical imports.
- No Binance candle or label mutation, quote conversion, price averaging or synthetic spread.
- No feature registration with `MarketFeatureEngine`.
- No integration into the scheduled training application or model promotion.
- No model artifact, SQLite write, inference, decision, risk, paper execution or live trading change.
