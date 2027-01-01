# W1 #496 — post-fill markout evidence audit

**Date:** 27 December 2026  
**Base:** `main` at `0f47a6b499aef45b8e7b5b26070aa5c576fde22c`  
**Decision:** **NOT AVAILABLE / UNKNOWN** from verified current W1 paper-fill evidence. No source helper is justified.

## Finding

The paper ledger durably preserves each fill and its *fill-time* quote/cost provenance. It does not preserve a fill-linked sequence of subsequent quotes. The separate market-data store has optional sampled BBO-observation paths that could support a coarse, conditional markout only if suitable rows already exist. This audit did not inspect owner-local databases, settings, runtime state or capture coverage, so their actual presence and continuity are **UNKNOWN**. No post-fill markout was calculated.

## SAFE / GAP / UNKNOWN matrix

| Evidence | Status | Source-path result |
|---|---|---|
| Order identity and submit timestamp | **SAFE** | `paper_orders` persists the full instrument identity, side, order type and `created_at`; fills link by `client_order_id`. `get_order_details()` exposes the persisted creation time as `persisted_submitted_at`. [trading_execution.py](../../src/crypto_trader/trading_execution.py#L1473-L1507) [trading_execution.py](../../src/crypto_trader/trading_execution.py#L1915-L1938) |
| Per-slice fill time, side, quantity, price and fee | **SAFE** | `paper_fills` stores `filled_at`, side, quantity, price, fee amount/currency and instrument key. Each row is joined to its parent order. [trading_execution.py](../../src/crypto_trader/trading_execution.py#L1591-L1611) [trading_execution.py](../../src/crypto_trader/trading_execution.py#L2418-L2479) |
| Fill-time BBO / midquote | **SAFE, subject to NULLs** | Fill persistence records quote receive time, bid, ask, last and side reference price in the same transaction as the fill. The diagnostic builder can form a midquote only when both sides are present and valid; legacy rows with all-NULL provenance remain unknown. [trading_execution.py](../../src/crypto_trader/trading_execution.py#L3227-L3253) [trading_execution.py](../../src/crypto_trader/trading_execution.py#L935-L1070) [trading_execution.py](../../src/crypto_trader/trading_execution.py#L1689-L1705) |
| Fill-time quote identity, native update ID and displayed size | **GAP** | The paper-fill schema has no quote snapshot ID, source/update ID, bid quantity or ask quantity. The current `MarketTicker` has only instrument, local `observed_at`, last/bid/ask prices and 24-hour volumes. [trading_execution.py](../../src/crypto_trader/trading_execution.py#L1591-L1611) [foundation.py](../../src/crypto_trader/foundation.py#L517-L550) |
| Entry cost reconstruction | **SAFE for quote-fee paper assumptions** | Persisted rounded fill price and fee rate support the existing BUY all-in unit debit `fill.price * (1 + fee_rate)`; fee amount is separately persisted and audited. The fill price is checked against the side reference, slippage and order price increment, so do not add slippage or tick rounding a second time. This does not convert the paper assumptions into exchange-reported fees. [trading_execution.py](../../src/crypto_trader/trading_execution.py#L935-L1070) [trading_execution.py](../../src/crypto_trader/trading_execution.py#L4017-L4140) |
| Subsequent marks in the W1 paper ledger | **GAP** | No post-fill quote/mark table is joined to a fill. `paper_positions` has one row per instrument; `update_mark()` overwrites `mark_price` and `mark_observed_at`. The row is not per-fill or append-only, and its current value cannot reconstruct a mark path after restart. [trading_execution.py](../../src/crypto_trader/trading_execution.py#L1564-L1589) [trading_execution.py](../../src/crypto_trader/trading_execution.py#L2755-L2775) |
| Optional separate sampled BBO observations | **UNKNOWN coverage; COARSE PROXY only if already present** | The generic `market_observations` SQLite table durably stores instrument identity, receive timestamp, external ID and JSON payload. Opt-in `spot_quote_snapshot_<timeframe>` capture records BBO, sizes and local receive time at most once per instrument/time bucket; microstructure observations also carry a quote receive timestamp and book update ID, but are bucket aggregates persisted only when complete. This store is separate from the paper ledger and has no fill foreign key. Actual configuration, rows, retention and post-fill coverage were not inspected. [market_intelligence.py](../../src/crypto_trader/market_intelligence.py#L2422-L2437) [market_intelligence.py](../../src/crypto_trader/market_intelligence.py#L4283-L4427) [market_intelligence.py](../../src/crypto_trader/market_intelligence.py#L802-L862) [market_intelligence.py](../../src/crypto_trader/market_intelligence.py#L4471-L4527) |
| Completed candle proxy | **COARSE PROXY only** | `market_candles` stores OHLCV bars, not BBO/midquotes. A close from a fully completed bar whose open time is strictly after the fill can be reported separately as a trade-price proxy. Never use the high/low of a bar that overlaps the fill, because OHLC does not reveal whether its extreme occurred before or after that fill. [market_intelligence.py](../../src/crypto_trader/market_intelligence.py#L2401-L2421) |
| Actual existing post-fill coverage / durability in owner stores | **UNKNOWN** | Source code demonstrates optional persistence paths, not that capture was enabled or that suitable observations exist for any fill. No owner-local database, settings or runtime was accessed. |

## Candidate design (not implemented)

For BUY fill slice (i), use its actual persisted fill time (f_i). A fill-time midquote (M_i=(bid_i+ask_i)/2) is admissible only when both sides are positive and belong to the same coherent, same-instrument quote observation. For a predeclared horizon (h), a future BBO midquote (M_{i,h}) would support:

- `mid_markout_bps = 10000 * (M_i,h - M_i) / M_i` — subsequent midquote movement, excluding initial spread/entry costs.
- `all_in_net_markout_bps = 10000 * (M_i,h - C_i) / C_i` — value relative to the persisted rounded fill plus entry fee, where (C_i) is the existing all-in unit debit.

A future mark must be the first eligible same-instrument observation received at or after (f_i+h), within separately predeclared maximum mark-lateness and stale-age limits. Record actual mark lag. No forward-fill, interpolation, overlapping-bar extrema, or reuse of the fill-time quote as a future mark. A missing mark remains UNKNOWN, not zero. Each partial-fill slice has its own fill clock; aggregate within an order by filled quantity and retain order/episode clustering for uncertainty. Markouts remain outcome diagnostics only, never predictors or alert/size inputs.

The issue does not freeze horizons or mark freshness/lateness tolerances. Those must be specified before any future helper or analysis. Optional sampled quote observations may support only a sparse coarse BBO markout after their actual rows and coverage are verified. Candle closes remain a separate coarse trade-price proxy, not a midquote.

## Scope and conclusion

**Firm answer: NOT AVAILABLE / UNKNOWN** for defensible post-fill markouts from the currently verified W1 paper-fill evidence. Fill-time execution shortfall and latency diagnostics are available; they are not post-fill adverse-selection markouts. Conditional, separately stored market observations could improve this only to **COARSE PROXY ONLY**, subject to proof that suitable observations already exist. No pure read-only helper is warranted without that proof.

Source audit and design note only. No code, tests, schema, matcher, fills, costs, risk, quote collection, WebSocket, archive/backfill, public API request, owner data/runtime/store, training, replay, OOS/economic evaluation, promotion, testnet or live activity was performed.
