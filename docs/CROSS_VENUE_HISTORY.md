# Read-only cross-venue Spot history

**Status:** Research-only reader. No persistence, training integration or trading behaviour is enabled.

## Scope

PR #85 stacks on the effective-dated identity registry in PR #84. It introduces a read-only Bybit V5 Spot kline adapter and a coordinator that resolves verified instrument aliases into separate history slices. The initial adapter is deliberately Bybit Spot only. KuCoin and OKX are deferred until their current response formats and historical pagination behaviour have dedicated contract tests.

## Guarantees

- Only exact instruments registered in the canonical asset identity registry are considered.
- Alias validity windows are intersected with the requested history window. A ticker transition hiatus remains a gap; the reader never bridges it.
- Only product_type=spot and explicitly configured quote assets (USDT by default) are fetched. No quote-currency conversion is performed.
- Bybit is always queried with category=spot. Linear, inverse and other derivatives products are rejected before an HTTP request.
- Bybit page sizes are bounded to 1–1000 and pagination must move strictly backwards.
- Candle prices and volumes are parsed as Decimal. Conflicting overlapping pages, malformed responses and API errors fail closed.
- The adapter returns only completed candles whose open times are in the requested half-open interval.
- Missing / no-trade intervals stay absent. The reader does not create zero-volume rows or forward-fill prices.
- Results are returned as one VenueHistorySlice per effective alias interval and remain separate by exchange instrument.

## Deliberately not included

- No local SQLite writes, observation persistence, or archive importer.
- No mixing cross-venue candles into Binance candles or Binance outcome labels.
- No cross-exchange price averaging, quote conversion, spread reconstruction, or assumed execution prices.
- No default aliases for real assets. Registry entries still require owner-reviewed evidence and effective dates.
- No scheduler, CLI, model feature provider, train-time integration, model promotion, paper trading or live trading changes.

## Point-in-time feature work that remains

A future feature provider must join source candles to Binance feature timestamps using only completed external candles available by that timestamp. It must enforce freshness, retain source venue and quote currency, expose per-venue coverage, and mark unavailable observations as missing rather than zero. The provider should first be evaluated as a research-only ablation on identical purged chronological partitions.

## API reference notes

Bybit V5 Get Kline documents Spot category, millisecond start/end parameters, supported intervals and up to 1,000 candles per page. Its response is newest-first, so pagination walks the end cursor backwards. The implementation deliberately requests category=spot rather than relying on the API default.

KuCoin's current Spot Kline documentation describes a 1,500-candle response limit and explicitly notes that no candle is published when an interval has no ticks. It is intentionally not included until the current response ordering is covered by dedicated fixtures.
