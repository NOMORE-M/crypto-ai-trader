# Cross-venue asset identity groundwork

**Status:** Research foundation only. This document does not authorise market-data imports, SQLite writes, training changes, paper execution or live trading.

## Why an explicit identity layer is required

Exchange symbols are not global asset identifiers. A ticker can be renamed, reused, quoted in different currencies, or offered as distinct Spot and derivatives products. A cross-venue join based only on a symbol or base asset can therefore connect unrelated instruments or merge data across a period when the venue was not trading the asset.

The registry in src/crypto_trader/asset_identity.py provides an evidence-backed mapping from a complete exchange instrument identity to a stable, namespaced canonical asset ID. The exchange identity includes exchange, market type, product type, symbol, base asset and quote asset.

## Mapping rules

- Canonical asset IDs must be namespaced and stable; ticker strings are not valid canonical IDs.
- Every instrument mapping must include an HTTPS evidence URL, a verification timestamp, an identity method and a half-open effective interval: valid_from <= market_time < valid_until.
- A missing mapping remains unresolved. There is no ticker-equality fallback.
- Mapping intervals for the same exact exchange instrument cannot overlap. A symbol reused for a different asset can be represented by non-overlapping intervals.
- Contract addresses are recorded per interval for contract-based identity and verified contract migrations.
- Spot and derivatives are different instrument identities, even when their exchange symbols look identical.
- Verification timestamps are audit metadata. They are not model features and must not be treated as market-time observations.

## Audited edge cases that the registry must represent

**TON / GRAM on Bybit Spot.** The owner-side read-only history probe returned 7,009 of 8,736 expected five-minute slots. All 1,727 missing slots were contiguous from 2026-06-16 08:05 UTC through 2026-06-22 07:55 UTC. This aligns with the venue's TON-to-GRAM Spot transition window. The interval must remain a non-trading / unresolved gap; do not fabricate zero-volume candles or forward-fill prices. The old TON and new GRAM venue symbols can map to one canonical asset only within separately verified effective intervals.

**AERO contract migration.** A 1:1 contract migration may preserve the canonical asset identity while the contract address changes. Store the old and new contract addresses on distinct effective intervals and retain the evidence for the migration. Do not infer equivalence from the ticker alone.

**OPG Spot and Linear.** Bybit's OPG Spot pair and OPGUSDT Linear perpetual are separate products. Registering the Spot instrument must not implicitly register or resolve the Linear instrument.

## Deliberately out of scope for this foundation

- Downloading or importing candles, trades, funding, open interest or order-book data.
- Modifying the market_observations schema or any local SQLite database.
- Changing Instrument, market discovery, the feature provider interface or scheduled training.
- Joining external venue candles into Binance OHLCV or Binance outcome labels.
- Creating spread estimates from candles or aggTrades.
- Changing model calibration, candidate promotion, decision policy, paper execution or live trading.

## Next implementation stage

After this registry is reviewed, add read-only venue-history adapters and an explicit repository query for related instruments resolved through this registry. A later feature provider may calculate past-only external-venue context, but it must:

1. Resolve asset identity at each Binance feature timestamp.
2. Exclude observations later than the feature timestamp and enforce a maximum age.
3. Keep source venue, product type, quote currency and contract provenance visible.
4. Expose coverage and freshness so missing or suspended venue history is not represented as zero.
5. Keep external OHLCV separate from Binance candles, labels and execution-cost estimates.
6. Be evaluated as a research-only ablation on identical purged chronological splits before any production consideration.

Any future importer must remain dry-run by default, idempotent and conflict-safe. Applying imports requires the application stopped and verified backups of all four SQLite stores at a separate destination.
