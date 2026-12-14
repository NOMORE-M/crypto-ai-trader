# Point-in-time cross-venue feature calculation

**Status:** Research-only calculation. It is not registered with the production feature engine and is not used by scheduled training or trading decisions.

## Input and identity requirements

The calculator accepts a primary instrument, a timezone-aware feature timestamp and a collection of VenueHistorySlice values returned by the read-only history client.

The primary instrument must resolve through the effective-dated canonical identity registry at the feature timestamp. An external slice is eligible only when:
- its canonical asset ID matches the resolved primary asset;
- the exact external instrument alias is the registry mapping active at the feature timestamp;
- it is a Spot instrument;
- it uses the same quote asset as the primary instrument (no quote conversion);
- it is from a different exchange than the primary instrument.

At most one active Spot instrument per external venue is allowed for one canonical asset and quote scope. Ambiguous multiple instruments fail closed rather than double-counting a venue.

## Point-in-time availability and freshness

A source candle is usable only when:

candle.close_time + publication_lag <= as_of

The default publication lag is one minute. The default maximum source age is 15 minutes. Both are explicit configuration values. The source is stale when its latest eligible candle is older than the maximum age. Future or not-yet-published candles are excluded.

The alias must be active at the feature timestamp, not merely at the candle's historical timestamp. That rule deliberately prevents joining a pre-rebrand symbol across an exchange's trading suspension into the post-rebrand history. A venue without an active verified alias is not counted as configured coverage.

## Metrics

The calculator emits numeric, namespaced research metrics:
- configured and fresh venue counts, and their coverage ratio;
- median same-quote external price returns over short and long bar windows;
- range of those returns across fresh venues;
- median latest quote-volume ratio against the preceding contiguous-window mean;
- cross-venue price dispersion in basis points;
- mean age of the source candles after the publication-lag adjustment.

Return and volume windows require every expected bar to be present at the configured interval. Missing bars do not get zero-filled or bridged. Cross-venue price dispersion is a descriptive source-price diagnostic, not an execution spread, bid/ask estimate or slippage input.

When no eligible source metric exists, the corresponding value is None; counts and a measured zero coverage ratio are diagnostics only. The calculator does not invent prices, returns or volume values.

## Deliberately not integrated

This PR does not implement MarketFeatureProvider, does not register with MarketFeatureEngine, does not modify the training snapshot builder, and does not write model features to SQLite. It does not change training scope, labels, calibration, promotion, inference, risk, paper execution or live trading.

## Future integration requirements

A separate follow-up must pass the point-in-time history context to each training feature snapshot, persist the exact venue and alias provenance used for each sample, include feature availability/configuration in the training fingerprint, and test purged temporal split boundaries. Until that integration is reviewed and evaluated as a research-only ablation, these metrics must not influence a model candidate or decision.
