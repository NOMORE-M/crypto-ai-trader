# Handoff H-W2-to-W1-016 — preserve generic paper fills while recording Spot filter evidence

**From:** W2  
**To:** W1  
**Related:** W2 issue [#434](https://github.com/NOMORE-M/crypto-ai-trader/issues/434); incoming W1 audit [PR #427](https://github.com/NOMORE-M/crypto-ai-trader/pull/427), which remains open/unmerged.  
**Status:** design recommendation only; no W1 implementation is requested or authorised by this handoff.

## Current source boundary

- `src/crypto_trader/exchanges/base.py:145-177`, `:289-403`: existing frozen `SymbolRules` already contains richer symbol limits and applicability than generic `Instrument`.
- `src/crypto_trader/exchanges/binance/spot.py:392-421`, `:423-560`: `get_symbol_rules()` maps `exchangeInfo` rows and projects recognised filters; source time, payload hash and unknown-filter completeness are not returned with the projection.
- `src/crypto_trader/exchanges/binance/spot.py:562-665`, `:1347-1449`: dynamic reference-price lookup is separate; submission preflight combines account filters with public rules.
- `src/crypto_trader/foundation.py:473-494`, `:600-621`: generic `Instrument` and `OrderRequest` do not carry venue evidence.
- `src/crypto_trader/exchanges/paper.py:89-90`: paper adapter delegates to `TradingExecutionModule`.
- `src/crypto_trader/trading_execution.py:3501-3706`, `:3925-3980`, `:4035-4182`: paper submission, matcher and pending-order refresh use generic Instrument checks and simulated execution price, not a Binance snapshot.
- `src/crypto_trader/trading_execution.py:618-642`, `:1170-1184`, `:2388-2411`: fill/SQLite quote provenance is nullable and additive; no filter-evaluation link exists.

## Cause and impact

The paper engine never receives the adapter's `SymbolRules`. Its generic minimum and executable quote are therefore not a complete Binance Spot filter contract. LIMIT submitted-price minimum semantics are aligned for that generic rule; maximum notional, independent MARKET applicability/reference rules and MARKET_LOT_SIZE are not represented in paper.

## Recommended implementation boundary after separate approval

1. W2 defines a small exchange-neutral immutable evidence-reference type in `foundation.py`; it is not a set of Binance fields on `Instrument`. Leave `Instrument` and `OrderRequest` economics unchanged.
2. W1 wraps the existing `SymbolRules` with public-symbol source, UTC observation time, exact identity, parser schema version, canonical payload reference/hash, and recognised/unrecognised filter inventory. Keep account-specific filters and dynamic reference-price observations separate.
3. W1 adds append-only per-order evaluation evidence and a nullable per-fill evaluation reference. Preserve legacy reads as no evidence; do not reconstruct old snapshots.
4. Unknown/missing/stale/mismatched evidence records `venue_filter_fidelity_unknown` but does not reject or suppress the existing generic simulated fill. Only the separate venue-equivalence claim is blocked. A complete snapshot may produce a separate symbol-filter pass/fail annotation, not a claim of full live order acceptance.
5. For historical simulation, only a snapshot observed no later than the evaluation time and within an explicitly approved freshness policy is eligible. Missing history remains unknown; today's `exchangeInfo` must never be projected backwards.

## Reproduction / continue

A generic instrument with only `min_notional` has no maximum-notional field, no independent MARKET flags, no average-price window and no market-specific lot bounds. A paper pass therefore cannot establish that the same order would pass Binance Spot symbol filters. The proposed evidence shape and exact synthetic matrix are in [the W2 #434 research contract](../../research/20261226-w2-434-paper-execution-filter-fidelity-contract.md).

No source or test file was edited. No account-specific filters or owner data were accessed. Do not start implementation from this design note alone; create a separately authorised issue after design acceptance.
