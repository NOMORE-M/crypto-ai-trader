# Point-in-time cross-venue feature calculation

**Status:** Research-only calculation. It is not registered with the production feature engine and is not used by scheduled training or trading decisions.

## Input and identity requirements

The calculator accepts a primary instrument, a timezone-aware feature timestamp and a collection of VenueHistorySlice values returned by the read-only history client.

The primary instrument must resolve through the effective-dated canonical identity registry at the feature timestamp. An external venue counts as configured when an exact alias for the same canonical asset is active at the feature timestamp and:
- the alias is a Spot instrument;
- its quote asset exactly matches the primary instrument (no quote conversion);
- it belongs to a different exchange than the primary instrument.

An active alias counts toward configured coverage even when its history slice is missing or empty. This makes a missing adapter/history slice visible as reduced coverage. A supplied slice is used only when its alias exactly matches the active registry entry. At most one active Spot instrument per external venue is allowed for one canonical asset and quote scope; ambiguity fails closed rather than double-counting a venue.

## Point-in-time availability and freshness

A source candle is usable only when:

candle.close_time + publication_lag <= as_of

The default publication lag is one minute. The default maximum source age is 15 minutes. Both are explicit configuration values. A source is stale when its latest eligible candle is older than the maximum age. Future or not-yet-published candles are excluded. The publication-lag test is applied to every candle in each return and volume window, not only the latest bar.

The alias must be active at the feature timestamp, not merely at the candle's historical timestamp. That rule deliberately prevents joining a pre-rebrand symbol across an exchange's trading suspension into post-rebrand history.

## Synchronous aggregation

Freshness and cross-venue synchrony are reported separately. The default maximum cross-venue timestamp skew is zero: return, volume and price-dispersion aggregates use only venues whose latest publishable candle has the same availability timestamp as the freshest venue. A less synchronous source can count as fresh for coverage while remaining excluded from multi-venue aggregation. This avoids comparing price/return samples from different bar endpoints.

## Metrics

All values use the cross_venue namespace:
- configured, fresh and synchronous venue counts, plus the fresh/configured coverage ratio;
- median same-quote external price returns over short and long bar windows;
- range of those returns across synchronous venues;
- median latest quote-volume ratio against the preceding contiguous-window mean;
- cross-venue price dispersion in basis points, using same-time source closes only;
- mean age of all fresh source candles after publication-lag adjustment.

Return and volume windows require every expected bar to be present at the configured interval. Missing bars do not get zero-filled or bridged. Cross-venue price dispersion is a descriptive source-price diagnostic, not an execution spread, bid/ask estimate or slippage input.

When no eligible source metric exists, the corresponding value is None; counts and a measured zero coverage ratio are diagnostics only. The calculator does not invent prices, returns or volume values.

## Deliberately not integrated

This PR does not implement MarketFeatureProvider, does not register with MarketFeatureEngine, does not modify the training snapshot builder, and does not write model features to SQLite. It does not change training scope, labels, calibration, promotion, inference, risk, paper execution or live trading.

## Future integration requirements

A separate follow-up must pass the point-in-time history context to each training feature snapshot, persist the exact venue and alias provenance used for each sample, include feature availability/configuration in the training fingerprint, and test purged temporal split boundaries. Until that integration is reviewed and evaluated as a research-only ablation, these metrics must not influence a model candidate or decision.
