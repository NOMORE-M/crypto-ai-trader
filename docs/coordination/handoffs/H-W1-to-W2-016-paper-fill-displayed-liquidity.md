# H-W1-to-W2-016 — Paper fill capacity and point-in-time displayed liquidity

**From:** W1  
**To:** W2  
**Related:** W1 issue [#456](https://github.com/NOMORE-M/crypto-ai-trader/issues/456)  
**Status:** W1 source audit and synthetic characterization complete; shared quote-liquidity contract handed off. No W2-owned source or tests changed.

## Finding

The paper matcher prices a fill from one best bid/ask observation but has no point-in-time displayed base-quantity budget. It can account a requested quantity larger than the displayed top-level amount because that amount never reaches the execution boundary. The configured `maximum_fill_quantity_per_tick` is a simulator throttle, not exchange liquidity evidence.

## Current-main file:line audit

All references below are against main at `a787902d49241ee23f977a887c713b1ec2cb8bfd`.

| Area | Source trace | Classification |
|---|---|---|
| Price freshness | W1 `exchanges/binance/spot.py:398-410` delegates `get_ticker` and checks its age (default maximum 5s); W1 `trading_execution.py:4649-4679` validates instrument, positive/non-crossed prices and ticker age before matching. The public provider stamps local receive time at W2 `market_intelligence.py:1303-1314`; fill rows separately retain quote-observed and fill times. | **APPROXIMATION** — freshness is bounded, but a <=5s-old quote is not proof that its price/size remains executable at fill time; the `ticker/24hr` path supplies no venue book-event timestamp or displayed size. |
| Displayed quantity | W2 `foundation.py:516-527` defines `MarketTicker` with bid/ask prices but no bid/ask quantities or snapshot identity. W2 `market_intelligence.py:1298-1314` builds it from `/api/v3/ticker/24hr` without `bidQty`/`askQty`. | **UNKNOWN** — there is no side-size field at the matcher boundary, so the matcher cannot compare a fill against visible size. |
| Separate bookTicker data | W2 `market_intelligence.py:1316-1327` fetches all-symbol `/api/v3/ticker/bookTicker` rows separately. The optional capture path parses `bidQty`/`askQty` at `market_intelligence.py:4361-4379` into research `MarketObservation` payloads; neither is the `MarketTicker` supplied to paper matching. | **UNKNOWN for paper execution** — separate research/capture availability is not execution provenance and does not prove the quote was used by an order. |
| Repeated snapshot reuse | W1 `trading_execution.py:4947-4959, 5029-5032` fetches a ticker for each open-order refresh; `_match_order` at `:4834-4933` has no snapshot ID or consumed-size ledger. The synthetic `FakeMarketDataSource.get_ticker` at W1 `tests/test_trading_execution.py:116-120` returns the same cached `MarketTicker` object when no queued observation exists. New regression: `test_cached_quote_snapshot_can_support_multiple_partial_fill_refreshes`. | **APPROXIMATION / UNGUARDED** — a repeat of the exact same immutable observation is accepted on a later refresh and can support another fill slice. The default Binance provider issues a new REST `ticker/24hr` request per call; the source audit does not claim that the venue itself returned the same wire snapshot twice. No source snapshot identity exists to distinguish a repeated cached observation from a new observation with identical prices. |
| Price impact | W1 `trading_execution.py:4757-4790` uses only BUY ask or SELL bid plus fixed configured slippage; no depth walk, level sweep or quantity-dependent impact function exists. | **UNKNOWN** — price impact beyond the best quote is not modelled or measured. |
| Partial-fill capacity | W1 `trading_execution.py:450-466` sets `maximum_fill_quantity_per_tick=None` by default; `:504-510` validates only a positive Decimal when configured; `:4893-4904` caps each invocation, rounds to lot and applies BUY cash affordability. It does not compare against `askQty` for BUY or `bidQty` for SELL. | **APPROXIMATION** — the cap limits a simulator slice per invocation, not cumulative same-snapshot or venue-visible liquidity. With the default `None`, the entire remaining quantity can be filled in one invocation. |
| Persisted fill provenance | W1 `trading_execution.py:1160-1175` defines nullable quote time, bid/ask/last prices, side reference price, fee/slippage and filter-evaluation ID on `paper_fills`; no displayed quantities or book snapshot ID are present. `:4920-4933` passes the matched ticker to the atomic fill writer. | **UNKNOWN** — historical and new fill rows have no persisted side-size or source-snapshot consumption evidence. |

## Synthetic reproduction

The W1 test configures a 0.5 per-invocation slice cap and a 1.0 BUY. The fake market-data source returns the exact same `MarketTicker` object with the same `observed_at` on the initial submission and the next `process_open_orders()` refresh. The current matcher accepts both slices and fills 1.0 total. This is a source/test characterization of the paper interface, not a Binance call or proof of actual venue liquidity. The test is authored but has not been run in the connector environment; exact owner-VM validation is pending.

## W2 shared-contract proposal

Do not add a second W1-only quote DTO. W2 owns the shared domain contract (`foundation.py`) and research evaluator; please define one immutable, exchange-neutral top-of-book evidence type for both the paper path and event-level replay. Suggested shape:

- `instrument`: exact immutable `Instrument` identity.
- `snapshot_id`: non-empty, provider-assigned identity for one received observation; a cached/replayed copy must retain the same ID. Do not derive identity from prices alone.
- `received_at`: timezone-aware local receive/availability time for the complete response, distinct from any venue event timestamp.
- `source_event_at`: nullable venue event time when the source supplies one; never substitute local receive time or candle time.
- `source_update_id`: nullable native sequence/update identifier when the venue supplies one (for example, a depth stream update).
- `bid_price`, `bid_quantity`, `ask_price`, `ask_quantity`: nullable positive Decimal prices and non-negative Decimal base-asset quantities; each side's price and size should be present together or both unavailable.
- `source_id` and explicit `scope="top_of_book"`: make provenance and the level of evidence clear; do not label it full depth.

**Consumption contract:** BUY consumes ask quantity; SELL consumes bid quantity. Track aggregate consumed quantity by `(instrument, snapshot_id, side)` across every order and refresh in the paper simulator. A repeated snapshot ID must not reset the available-size budget. Apply lot rounding after the remaining displayed size is bounded. Persist the snapshot ID, receive/event times, side-specific price/quantity and actual fill quantity on each fill so reconciliation can reconstruct consumption; use additive nullable columns. Missing historical size/identity remains NULL / UNKNOWN, never inferred from 24h volume, close price or a later snapshot. Ensure W2 replay consumes the same identity and side quantity once rather than creating a separate liquidity convention.

For the current REST `bookTicker` response, if no venue sequence exists, the provider should mint one unique local observation ID per completed response and retain it when that response is cached/reused. Two separate responses should receive different IDs even when all prices and quantities are identical. Native event/sequence metadata remains a separate nullable field.

## Boundaries

Top-of-book size is only the quantity displayed at the best price at one observation. It is **not** full order-book depth, queue priority, guaranteed execution, protection against cancellation before arrival, or a market-impact estimate. A multi-level depth model would require its own sequence-valid evidence and price-walk rules. No public calls, live/testnet calls, quote capture, owner data/runtime/stores, credentials, training, replay, OOS/economic evaluation or promotion were used. Issue #94 remains HOLD / NOT ACCEPTED; TOWNS remains hard-locked.
