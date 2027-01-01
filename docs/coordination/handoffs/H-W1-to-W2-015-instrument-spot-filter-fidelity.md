# H-W1-to-W2-015 — Keep generic Instrument separate from Binance Spot filter fidelity

**From:** W1  
**To:** W2  
**Related:** W1 audit issue [#422](https://github.com/NOMORE-M/crypto-ai-trader/issues/422), audit PR [#427](https://github.com/NOMORE-M/crypto-ai-trader/pull/427), adapter correction [#428](https://github.com/NOMORE-M/crypto-ai-trader/pull/428), W2 design issue [#434](https://github.com/NOMORE-M/crypto-ai-trader/issues/434), merged design PR [#438](https://github.com/NOMORE-M/crypto-ai-trader/pull/438), and W2 response [H-W2-to-W1-016](H-W2-to-W1-016-paper-filter-evidence-boundary.md).  
**Status:** design question answered by W2's merged design-only PR #438; no implementation is requested or authorised by this handoff.

## Exact source boundary

- `src/crypto_trader/foundation.py:473-494`: shared `Instrument` has only generic `min_quantity`, `min_notional`, `price_increment` and `quantity_increment`.
- `src/crypto_trader/trading_execution.py:3656-3677, 3964-3980, 4163-4182`: paper submission, matching and refresh consume only the generic minimum and simulated executable price; no Binance filter snapshot is passed.
- `src/crypto_trader/exchanges/base.py:145-177, 289-403` and `src/crypto_trader/exchanges/binance/spot.py:423-560`: the adapter already has richer `SymbolRules` for price, quantity, notional applicability, reference windows and MARKET_LOT_SIZE.

## Cause and impact

Paper receives a generic `Instrument`, not a time-matched Binance symbol-filter snapshot or the adapter's `SymbolRules`. It therefore cannot establish exact Binance Spot symbol-filter feasibility. LIMIT submitted-price minimum semantics are aligned for the generic minimum only; maximum notional, independent MARKET applicability/reference policy, and MARKET_LOT_SIZE are not represented. Missing or unknown filter metadata has no completeness state.

The concrete adapter false rejection from the original audit is **resolved** by PR #428: when both NOTIONAL MARKET flags are false, preflight passes `reference_price=None` and `SymbolRules` no longer requests a reference for a MARKET bound that does not apply. The targeted regression is at `tests/test_binance_spot_adapter.py:1183-1277`. This does not change the generic paper MARKET minimum approximation.

## Design response and boundary

W2's merged design contract in [PR #438](https://github.com/NOMORE-M/crypto-ai-trader/pull/438) recommends an immutable, timestamped, exchange-neutral evidence envelope around the existing `SymbolRules`; keep public symbol-filter evidence separate from account filters and dynamic reference-price observations. It defines `generic_minimum_only`, `venue_filter_snapshot_complete` and `venue_filter_fidelity_unknown` as distinct evidence states. Missing, stale, future-dated, mismatched or unknown applicable evidence blocks only venue-equivalence claims and the separate symbol-filter comparison; it does not suppress a generic simulated fill. See [the W2 design contract](../../research/20261226-w2-434-paper-execution-filter-fidelity-contract.md) and H-W2-to-W1-016 for its proposed ownership split.

Do not add Binance-specific booleans, windows or maximums to W2-owned `Instrument`. The W2 document is design only and explicitly authorises no production change. Any later implementation needs a separate authorised issue: W2 for the exchange-neutral evidence reference; W1 for Binance public snapshot provenance, dynamic reference evidence, paper execution integration and persistence. No historical filter may be reconstructed from today's `exchangeInfo`; absent history remains unknown.

## Safety

Source and existing synthetic-test inspection only. No live/authenticated requests, account-specific filters, owner runtime/data, credentials, quote capture, archive/backfill, training, replay, OOS/economic evaluation, testnet or live activity. #94 remains HOLD / NOT ACCEPTED; TOWNS remains hard-locked.