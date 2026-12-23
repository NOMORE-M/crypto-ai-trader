# Exchange adapter contract

Status: Worker 1 interface contract, aligned to the current `main` protocol as of 23 December 2026. This is a design contract, not a claim that a live exchange is wired into the application runtime.

## Goals and boundaries

- Strategy, model and risk code use normalized domain objects and ports. Binance wire payloads, endpoints, error codes and signing remain inside `exchanges/binance/`.
- The primary initial execution product is long-only crypto Spot. A future venue is a new adapter implementation, not a venue-specific branch inside strategy logic.
- Public market-data access, account state, order execution and durable local state are related but separate responsibilities.
- Every order retains a stable `client_order_id` for idempotent retry/query behavior. An uncertain submit outcome is not permission to submit a second order with a new ID.
- Decimal is used for prices, quantities, balances, fee fractions and filter values. Timestamps are timezone-aware and normalized to UTC.

## Protocol layering

The current contracts are composed as follows:

| Port | Current type | Responsibility |
|---|---|---|
| Market-data source | `foundation.MarketDataSource` | `exchange_id`, instrument discovery and normalized ticker retrieval |
| Extended market adapter | `market_intelligence.MarketExchangeAdapter` | Market-data source plus capabilities, OHLCV, aggregate-trade availability, order book and close |
| Order executor | `foundation.OrderExecutor` | Submit, look up and cancel by client order ID |
| Complete exchange adapter | `exchanges.base.ExchangeAdapter` | Extended market adapter + order executor + account, filters, fees, rate limits, time sync, reconciliation, halt and resume |
| Risk gate | `foundation.RiskGate` | Independent approve/reject decision for an order; not part of market prediction |

The complete `ExchangeAdapter` is a structural Protocol. Consumers should depend on the narrowest port they need; code that only reads market data must not require authenticated account access.

## Normalized account and order types

- `ExchangeBalance`: normalized asset code with distinct free and locked Decimal amounts. `total` is their sum; locked funds must not be represented as free funds.
- `ExchangePosition`: instrument, Decimal quantity, observation time, optional average-entry price and optional mark price. Cost basis is not invented when a venue does not provide it.
- `ExchangeAccountSnapshot`: one timestamped projection of balances, positions and open-order states. The timestamp must be timezone-aware; persisted snapshots normalize it to UTC.
- `OrderRequest` / `OrderResult`: the common order contract from `foundation.py`. `client_order_id` is the idempotency key. Open and partially-filled orders remain visible until a confirmed terminal state.
- `ExchangeReconciliationReport`: explicit consistency boolean, issue tuple and check time. Missing or corrupt local state is inconsistent; it is never silently interpreted as an empty account.
- `ExchangeAdapterError`: normalized code plus retryability, optional Retry-After duration, outcome-unknown flag and optional venue code. Safe diagnostics must not include credentials or signed request material.

Account and position timestamps are observations, not proof of a cost basis or a fill price. Callers must preserve source and freshness information when making risk decisions.

## Symbol rules and preflight

`SymbolRules` is an instrument-specific snapshot of current venue filters. It includes applicable price ticks, quantity steps, minimum/maximum quantities and notionals, market-lot differences, percent-price bands, per-symbol and exchange order-count limits, maximum position and per-asset limits.

`validate_order(...)` returns the full set of violations and does not silently round an order. The planner may round a proposed level to an explicitly supplied increment, but the adapter preflight must validate the resulting request against current symbol/account metadata before submission.

In addition to venue `LOT_SIZE` / market-lot maximums, the W1 paper executor and authenticated Binance adapter enforce a hard base-asset quantity ceiling of `1,000,000` units per order. A caller may configure a lower maximum but cannot raise the code ceiling. W1 has handed the independent `IndependentRiskManager` boundary to Worker 2 for matching validation before its reduce-only early return; until that handoff lands, the independent shared-risk boundary is not yet complete. The adapter rejects before journaled submit or exchange I/O.

Fail closed when a rule requires a reference that is unavailable. Examples include:

- price-band validation without a fresh percent-price reference;
- an order-count limit without its current count;
- a maximum-position filter without current free + locked base holdings and applicable outstanding BUY quantity;
- minimum-notional validation without a trustworthy reference price.

Market orders use the market-specific lot/min-notional applicability fields when present. A caller must not assume that a limit-order filter is identical to a market-order filter.

## Fees, rate limits and clock

- `FeeSchedule` rates are Decimal fractions of notional (for example, 0.001 means 0.1%), not percentage points.
- Maker/taker liquidity rates and buyer/seller side components are additive. The side-specific effective rate is the liquidity rate plus the BUY buyer component or SELL seller component.
- The Binance fee schedule preserves the gross standard, tax and special commission groups plus the API's discount flags, asset and multiplier. Gross side-specific rates remain the default. An explicit `apply_bnb_discount=True` estimate applies the returned multiplier to standard commission only, and only when both account and symbol flags are enabled and the discount asset is BNB; tax and special components remain undiscounted. This is an estimate, not a guarantee that BNB is available when the fill occurs.
- `BinanceSpotAdapter.get_order_fee_attribution()` reads the order's unique `myTrades` rows and totals `commission` independently by `commissionAsset`. Unlike currency amounts are never added together. The generic `OrderResult` has one fee amount/currency pair, so commission enrichment clears that summary when fills charged more than one asset; callers can use the Binance-specific attribution result for the complete breakdown.
- `RateLimit` represents venue-published capacity and interval. An empty sequence means the adapter exposes no local quota model; it does not prove the venue has no limits.
- `synchronize_clock()` returns server-minus-local UTC offset. Signed requests must use a synchronized timestamp policy and the configured receive window.

## Required adapter operations

A complete adapter exposes:

- Market data: instrument discovery, ticker, OHLCV, aggregate-trade availability, order book, capabilities and resource close.
- Orders: `submit_order`, `get_order`, `cancel_order`, `list_open_orders` and `cancel_all_orders`.
- Account: a timestamped account snapshot, balances and positions.
- Preflight: current symbol/account rules and fee schedule.
- Operations: rate limits, clock synchronization, startup reconciliation, halt and explicit resume.

A cancel request is not a cancellation until the adapter returns a confirmed normalized state. Network timeouts and unknown submit outcomes must be queried by the original client ID; never automatically create a replacement order.

## Optional LONG Spot protective OCO capability

`SpotProtectionAdapter` is a separate optional Protocol, not a requirement added
to the complete `ExchangeAdapter`. A venue may expose it only when that venue
supports atomic one-cancels-the-other order lists. The request carries one long
Spot instrument, one quantity, a stable list ID, a take-profit limit, a stop
trigger and a stop-limit price. Both SELL legs protect the same held base
quantity; the adapter must reserve that inventory once, not twice.

For a SELL OCO, validate the take-profit above the latest last-traded price
and the stop trigger below it, then validate both limit legs against current
quantity, price, notional and order-count filters. Activation of one OCO leg cancels its sibling. In particular, a stop trigger
can cancel the take-profit while the stop-limit itself remains open and
unfilled. A fill of the take-profit also leaves no active stop leg. Cancelling
either child is a request to cancel the whole list. Unknown cancellation outcomes must remain unresolved and must not
be treated as confirmed cancellation.

A `STOP_LOSS_LIMIT` is not a guaranteed market exit. After its stop trigger is
reached, its limit price still constrains execution. If the market gaps below
the sell limit, the stop order may remain unfilled and the position remains at
risk. An open stop-limit therefore requires continued supervision and a
separately designed failure response; do not silently replace it with a
market order or claim that exchange-side placement guarantees liquidation.

Current scope: `MockExchangeAdapter` implements this optional capability for
deterministic tests, including single reservation, sibling cancellation,
stop-trigger activation and a non-fill below the stop limit. Its fill hook
models full fills only; it is not a matching engine or evidence of venue
execution. `BinanceSpotAdapter` does not yet implement the capability, and no
application runtime or live order path is wired to it.

## Local durable state and reconciliation

The expected local ledger is not the remote account response. It is populated from the application's own durable transaction/position ledger and compared with a fresh exchange account snapshot before new orders are permitted.

The intended lifecycle is:

1. Load an explicitly initialized local expected-state projection.
2. Fetch a fresh remote account snapshot.
3. Compare balances, positions and open orders by normalized identity and client order ID.
4. Keep the adapter/order path fail-closed when local state is missing, corrupt, stale or inconsistent.
5. After a locally acknowledged transaction, update the local projection from the authoritative application ledger using revision-aware persistence.

**Unified provider interface:** `exchanges.base.LocalExchangeStateProvider` exposes one read-only `snapshot() -> ExchangeAccountSnapshot` method. `BinanceSpotAdapter` consumes that shared protocol, and the durable `SQLiteLocalExchangeState` store structurally implements it. The previous `exchanges.binance.spot.LocalExchangeState` import remains a type alias for source compatibility. `LocalOrderState` remains a normalized helper type, not a separate provider interface.

**Remaining integration gap:** the application still does not construct and maintain this provider from an authoritative live transaction/position ledger. The snapshot must be initialized and updated from that local ledger, never from remote Binance balances. Runtime wiring, owner-account bootstrap and live enablement remain separate work; this protocol consolidation does not supply them.

The durable snapshot store is only a local projection. It must be initialized from the actual local ledger, never bootstrapped from remote Binance balances. First initialization is explicit; later updates use the exact expected revision and monotonically increasing observation time. Unsupported schema, corrupt payload, missing state or stale writers must raise and block reconciliation.

## Implementations and current limits

| Implementation | Current role | Limit |
|---|---|---|
| `BinanceSpotAdapter` in `exchanges/binance/spot.py` | Authenticated Spot adapter with signed account/order methods, dynamic filters, order journal and reconciliation gate | Constructor defaults to `allow_trading=False`; runtime wiring, durable local-state projection integration and account permission verification remain outstanding |
| `PaperExchangeAdapter` | Adapts the local paper ledger plus a market-data source to the normalized exchange shape | It never calls private endpoints and does not own its injected dependencies |
| `MockExchangeAdapter` | In-memory deterministic adapter for tests; implements optional `SpotProtectionAdapter` | Protective fills are deterministic full-fill test hooks, not an exchange simulator or performance model |
| Binance market-data adapter in `market_intelligence.py` | Public market data | It is distinct from the authenticated Spot adapter |

The Binance adapter receives redacted `SecretValue` credentials through explicit injection; it does not load keys from arbitrary files. Real order placement remains locked by default. Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, credentials blank and no live orders until the owner explicitly authorizes a separately reviewed live-readiness task.

## Conformance checklist for a new adapter

- [ ] Implements the full Protocol or is typed against a narrower port.
- [ ] Normalizes all Decimal units, status values, UTC timestamps, errors and instruments.
- [ ] Preserves free versus locked balances and does not fabricate cost basis.
- [ ] Applies current symbol and account filters without silent order rounding.
- [ ] Uses stable client order IDs; handles duplicate IDs and ambiguous outcomes without duplicate submission.
- [ ] Reports partial fills and confirmed cancellation states accurately.
- [ ] Provides a fresh account snapshot and fail-closed reconciliation against durable local state.
- [ ] Handles rate limits, Retry-After, clock skew, stale data and repeated failures.
- [ ] Keeps secrets out of logs/errors and defaults to read-only or paper behavior.
- [ ] Has mock-backed tests for rejects, timeouts, duplicate requests, partial fills, restarts and kill-switch behavior.
