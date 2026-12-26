# W1 #472 — snapshot-scoped paper fill capacity source audit

Baseline main: `69e427183494231ed54736cb8523869af5c75e1c` (26 December 2026).
Branch: `w1/snapshot-scoped-paper-fill-capacity-audit-20261226`.
Status: **BLOCKED** for capacity enforcement until the W2 #467 shared quote contract is merged to main. This is a W1-only source audit and persistence proposal; no source or test file is changed in this checkpoint.

## Current source boundary

The current mainline `MarketTicker` is price-only for execution purposes. `foundation.py:517-550` defines instrument, local `observed_at`, last/bid/ask prices and 24-hour volumes. It does not define quote `snapshot_id`, `source_id`, native event/update metadata, `bid_quantity` or `ask_quantity`. W2 owns this shared type and its market-data normalization; W1 will not add a parallel quote DTO or edit W2 files.

W2 issue [#467](https://github.com/NOMORE-M/crypto-ai-trader/issues/467) is still open and has no merged implementation on main. Its required fields are `snapshot_id`, `source_id`, `source_event_at`, `source_update_id`, `bid_quantity`, `ask_quantity`, while retaining `observed_at` as local receipt/availability time. W1 can consume these only after they are merged to main.

## SAFE / GAP / UNKNOWN matrix

| Path | Finding | Status / source |
|---|---|---|
| Side-specific executable price | `apply_fill()` selects ask as the BUY reference and bid as the SELL reference. It rejects a missing/non-positive selected price and persists the reference price. | **SAFE for price selection only** — `trading_execution.py:2981-2999, 2802-2809`. No quantity is available. |
| Shared quote identity and side size | Current `MarketTicker` has no provider snapshot identity, source identity or displayed bid/ask base quantity. A timestamp or equal price tuple cannot distinguish a cached copy from a distinct received observation. | **GAP** — W2-owned `foundation.py:517-550`; W2 issue #467. |
| Matcher fill sizing | `_match_order()` starts from order remainder, applies `maximum_fill_quantity_per_tick` (a per-invocation simulator cap), rounds to quantity increment and checks affordability. It has no shared snapshot/side capacity input. | **GAP** — `trading_execution.py:4843-4954`, especially `:4902-4912`. The invocation cap is not displayed liquidity. |
| Refresh/replay | `process_open_orders()` re-fetches a ticker and re-enters the matcher for each open order. There is no stable quote ID to determine whether equal/reused ticker data is the same observation or a new one. | **GAP** — `trading_execution.py:4956-5095`. |
| Atomic financial boundary | `_transaction()` takes the store lock and begins `BEGIN IMMEDIATE`; `apply_fill()` validates persisted order/quote terms before writing position, account, fill, order and ledger state in the same transaction. | **SAFE atomic boundary exists** — `trading_execution.py:1003-1018, 2955-3057, 2883-2953, 2677-2811`. Snapshot capacity is not currently checked inside it. |
| Persisted fill evidence | `paper_fills` stores fill quantity and side plus local quote receipt time, bid/ask/last, selected reference price, fee and slippage. It has no provider quote snapshot ID/source/native metadata or side displayed quantity. | **GAP** — schema `trading_execution.py:1155-1178`; nullable provenance migration `:1253-1270`. |
| Cross-order / restart capacity | Existing fill rows survive restart, but no snapshot key links them to one received book observation. Therefore W1 cannot sum consumption across different orders or prevent a cached observation from becoming fresh capacity after restart. | **GAP** — `paper_fills` schema above; no consumption key is persisted. |
| Reconciliation | Reconciliation is read-only and validates fill/order totals and current nullable quote-price/time/fee provenance. It does not group fills by quote snapshot and side or compare cumulative fills with displayed size. | **SAFE read-only; GAP capacity audit** — `trading_execution.py:4113-4182, 3483-3571, 3574-3710`. |
| Existing duplicate protection | Client-order identity is persisted; terminal orders cannot receive another fill. There is no upstream fill-event ID for distinguishing an identical repeated partial slice while the parent remains open. | **SAFE for same-order identity / terminal replay; GAP for partial-event identity** — `trading_execution.py:2555-2564`; see W1 #469 audit. Capacity conservation will not create a missing upstream event ID. |
| Legacy rows | Existing nullable quote fields remain NULL for old rows; no historical quote size or snapshot identity can be reconstructed. | **UNKNOWN by design** — `trading_execution.py:1253-1270, 3574-3615`. |

## W1 persistence and transaction proposal — not implemented

Do not implement this proposal against invented or locally generated quote IDs. Once W2 #467 is merged, extend the existing paper-fill path using the exact shared `MarketTicker` evidence; do not create a second quote type.

1. Add an immutable `paper_quote_snapshots` table keyed by `(instrument_key, snapshot_id)`. Persist source ID, local `observed_at`, nullable native event/update metadata, both side prices and both side base quantities as Decimal text. The key is the provider snapshot identity scoped to the exact instrument; identical prices/times with distinct IDs remain distinct.
2. Add nullable `quote_snapshot_id` and `quote_reference_quantity` to `paper_fills`. Each fill row already stores its actual fill quantity and side; together with its snapshot reference and existing `reference_price`, that records the side price, side displayed size and actual executed slice. The immutable snapshot row supplies source identity and timestamp metadata. Legacy values remain NULL.
3. In `apply_fill()`, inside the existing `BEGIN IMMEDIATE` transaction and before any position/account/ledger mutation, insert-or-read the immutable snapshot row and compare every identity-bearing field. Reusing one ID with a changed instrument, source, receipt time, side price or side quantity must fail; never overwrite the original snapshot.
4. Compute consumed base quantity from persisted fills for the exact `(instrument_key, snapshot_id, side)`. BUY uses only `ask_quantity` / ask price; reduce-only SELL uses only `bid_quantity` / bid price. The fill insert and accounting writes commit together. SQLite's immediate write transaction serializes competing store writers; the check must be repeated at this transaction boundary, not trusted from a matcher-side pre-read.
5. Bound the committed slice by remaining capacity, round down to the instrument quantity increment, and calculate fee/accounting from the actual committed quantity. If no usable capacity remains, leave the order OPEN or PARTIALLY_FILLED for a later distinct snapshot; do not cancel it as a quote failure. Equality is allowed; cumulative quantity above capacity is not.
6. Keep compatibility explicit. Generic paper mode may continue without snapshot/side-size evidence but must expose capacity fidelity as UNKNOWN and must not claim executable top-of-book capacity. An explicit capacity-required mode must fail closed before financial mutation whenever snapshot ID, source identity, local receipt time, selected side price or selected side quantity is missing/invalid.
7. Reconciliation must join fill rows to immutable snapshots, reject inconsistent repeated identity payloads, and aggregate BUY fill quantity against ask size and SELL fill quantity against bid size for every `(instrument_key, snapshot_id, side)`. Legacy all-NULL rows remain UNKNOWN; do not infer a size, ID or zero consumption.

This uses persisted fill rows as the consumption source of truth rather than a second mutable counter. If an optimization later adds a counter, reconciliation must prove it equals the sum of committed fill slices.

## Required synthetic regressions after the shared contract lands

- Two partial-fill polls reuse one snapshot and share one cumulative side budget.
- Two distinct orders compete for one snapshot; competing writers cannot each spend the full size.
- Restart preserves consumed capacity; a repeated cached snapshot cannot replenish it.
- Identical quote values with distinct IDs create separate budgets; the same ID with changed instrument/source/price/quantity is rejected.
- BUY consumes ask only; reduce-only SELL consumes bid only.
- Exact-capacity fill succeeds; over-capacity request is bounded to the residual; exhausted capacity leaves the order resting.
- Missing ID/size/source, mixed or tampered metadata, and legacy NULL provenance report UNKNOWN or fail closed in capacity-required mode without financial mutation.
- Reconciliation catches cumulative BUY/SELL over-consumption and snapshot tampering and remains read-only.
- Existing terminal-fill replay rejection remains covered. Do not claim exactly-once deduplication of indistinguishable partial fill events without a stable upstream event ID.

## Dependency and scope decision

W2 #467 owns `foundation.MarketTicker` and its public market-data normalizer. It is not merged to main at this audit baseline. W1 has therefore completed the possible W1-only work for this task—matcher/store audit and atomic persistence design—and **does not implement or simulate missing fields**. Resume #472's source/schema/tests only after the shared contract is on main. No W2 source or tests were edited.

No depth walking, market impact, queue-position model or guaranteed fill claim is in scope. This is a top-of-book quantity upper bound only.
