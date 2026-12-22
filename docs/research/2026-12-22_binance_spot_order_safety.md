# Binance Spot order-safety audit — 22 December 2026

## Findings from the executable order path

The paper strategy's protective exit path builds OrderRequest(reduce_only=True) in
src/crypto_trader/trading_execution.py (around line 3330). The shared
IndependentRiskManager permits a reducing SELL only when the signed local position
is positive and the requested quantity does not exceed it
(src/crypto_trader/ai_prediction_decision.py, around lines 678–721).

The original BinanceSpotAdapter._submit_order_locked rejected every
reduce_only=True order because Binance Spot does not expose a reduceOnly wire
parameter. That made the common paper/risk contract incompatible with a future Spot
adapter exit path. The order builder had no alternate mapping for a Spot SELL.

A second safety gap was that submit_order checked the account's Spot permission but
did not require reconcile() to have succeeded in the current adapter process. The
LocalExchangeState argument was optional, and the public reconcile() correctly
returned durable_local_state_provider_not_configured when it was absent, but that
report was not a gate on the first POST. A caller that enabled allow_trading and
supplied valid credentials could therefore reach order placement without the
required local-vs-remote check.

## Change on branch fix/binance-spot-startup-reconciliation-20261222

- Every new adapter process starts with reconciliation readiness false.
- Before its first new order, the adapter compares durable local balances, tracked
  positions and open orders against the authenticated Spot account. Missing state,
  account errors or any mismatch leave the adapter blocked. Read-only lookups and
  emergency cancellation remain available.
- A Spot SELL must be marked reduce_only=True; a reduce-only BUY is rejected
  because this adapter is long-only Spot.
- A reducing SELL is allowed only when a durable local snapshot contains a positive
  quantity for that instrument and the order quantity is no greater than that local
  position. Existing free-base-balance, tick/lot/notional and fee checks still apply.
- No reduceOnly parameter is sent to Binance. The order is a normal Spot SELL,
  bounded locally by the reconciled position and the exchange's free base balance.
- Regression coverage is added with httpx.MockTransport; no real account, keys,
  testnet or order is used.

## Validation status — owner VMware result recorded 22 December 2026

The adapter change and the companion point-in-time spread corrections were tested together by the owner in VMware on Python 3.12.3. The original combined commit was `3c192a18073cf09f0eb61c015de0d97207676c8f`, with Git tree `e5da3d910dd1b061002778d9c1a104a98f63118c`.

- Ruff: all checks passed.
- Mypy: no issues found in 20 source files.
- Pytest: 599 passed, 1 skipped in 51.01s.
- Total coverage: 82% (12,529 statements; 2,314 missed).
- All three exit statuses were 0; the owner reported `FULL_SUITE=PASS`.

The one skipped test is the optional read-only Binance integration in `tests/test_market_intelligence.py`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. It was not run. No private account, credentials, testnet or order was used.

After PR #275 merged, the PR #276 branch was rebased onto merge commit `aec6cb9ae31fef1793163c42690b20d123ee5166` while preserving the identical tested Git tree. A later docs-only checkpoint compared all 37 Python source/test blobs and confirmed none changed. PR #276 merged into `main` as `27412c9db6a9513c0450901837ccd8470f00f362`.

The production `LocalExchangeState` provider and application runtime wiring remain unfinished; live mode remains disabled.

## Official contract reviewed

- Binance Spot REST general information:
  https://developers.binance.com/en/docs/products/spot/rest-api
  Read 22 December 2026. Confirms order mutations can time out with unknown execution
  state and callers must query order status rather than assume failure.
- Binance Spot filters:
  https://github.com/binance/binance-spot-api-docs/blob/master/filters.md
  Read 22 December 2026. Confirms symbol PRICE_FILTER, LOT_SIZE,
  MIN_NOTIONAL / NOTIONAL rules and their market-order applicability.
- Binance Spot trade REST reference:
  https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md
  Read 22 December 2026. Confirms the Spot new-order request contract; no
  reduceOnly field is part of the Spot new-order parameters.

The official references define API behavior; they do not prove this account's region,
permissions, fee tier or trading eligibility. No account was accessed.

## Dynamic and account-specific Spot filters — PR #287 research

**Read date:** 22 December 2026 (Sydney). Primary sources below are maintained by Binance; this is a contract review, not an account-specific permission check.

### Official references and what they confirm

- [Binance Spot filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md), read 22 December 2026: `PERCENT_PRICE` / `PERCENT_PRICE_BY_SIDE` use a non-null symbol reference price first; otherwise they use the preceding `avgPriceMins` VWAP, with last price when `avgPriceMins=0`. BUY uses bid multipliers; SELL uses ask multipliers. `MAX_NUM_ORDERS` counts normal and algo orders on a symbol. `EXCHANGE_MAX_NUM_ORDERS` is the exchange-wide order cap. `MAX_POSITION` is free base balance + locked base balance + quantity of open BUY orders. `MAX_ASSET` limits one order by base quantity or quote notional.
- [Binance Spot REST API — exchangeInfo](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#exchange-information), read 22 December 2026: `GET /api/v3/exchangeInfo` supplies current symbol metadata and has request weight 20.
- [Binance Spot REST API — reference price](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#query-reference-price), read 22 December 2026: `GET /api/v3/referencePrice` has weight 2, returns `referencePrice` plus a validity timestamp, can return a null reference, and returns error `-2043` if one has never been set.
- [Binance Spot REST API — average price](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#current-average-price), read 22 December 2026: `GET /api/v3/avgPrice` has weight 2 and currently reports `mins: 5`, `price` and `closeTime` (last trade time).
- [Binance Spot REST API — open orders](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#current-open-orders-user_data), read 22 December 2026: `GET /api/v3/openOrders` has weight 6 for one symbol and weight 80 when the symbol is omitted; the omitted-symbol form returns all Spot open orders.
- [Binance Spot REST API — relevant filters](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#query-relevant-filters-user_data), read 22 December 2026: signed `GET /api/v3/myFilters` has weight 40 and is the only endpoint that reports account-specific `MAX_ASSET`; its response includes `exchangeFilters`, `symbolFilters`, `assetFilters` and `rateLimits`.
- [Binance-maintained Spot Algo Trading SDK — `spot_algo_api.py`](https://github.com/binance/binance-connector-python/blob/master/clients/algo/src/binance_sdk_algo/rest_api/api/spot_algo_api.py), read 22 December 2026: documents signed `GET /sapi/v1/algo/spot/openOrders` (USER_DATA, IP weight 1) as the query for all open Spot TWAP and VP algo orders. The paired [response model](https://github.com/binance/binance-connector-python/blob/master/clients/algo/src/binance_sdk_algo/rest_api/models/query_current_algo_open_orders_spot_algo_response_orders_inner.py) defines `symbol`, `side`, `totalQty`, `executedQty`, `algoStatus` and `algoType`. The same SDK response model permits `orders` and `total` to be absent; the adapter accepts a missing/null `orders` list only when `total` explicitly equals zero, and otherwise fails closed.

### Implementation on draft PR #287

- Shared `SymbolRules` now represents dynamic price bands, per-symbol/exchange open-order caps, `MAX_POSITION`, notional averaging windows and normalized `MAX_ASSET` limits.
- The reference selection follows Binance's precedence. A non-null, fresh `/api/v3/referencePrice` is used first. If absent (`null` or `-2043`), the configured zero-minute rule uses the adapter's current ticker last price; a five-minute rule uses `/api/v3/avgPrice`. A fallback window other than 0 or 5 minutes, inconsistent fallback windows, a stale timestamp or malformed response closes the preflight instead of guessing.
- Account `symbolFilters` from `/api/v3/myFilters` overlay the public `exchangeInfo` filter values. The order gate checks per-symbol and exchange-wide open order counts, includes free+locked base balance and outstanding BUY remainder quantities for `MAX_POSITION`, and checks base quantity / limit-order quote notional for `MAX_ASSET`.
- The all-symbol open-order lookup is normalized using one 60-second all-symbol `exchangeInfo` metadata cache when orders are not already tracked. This avoids one symbol lookup per unrelated open order and still resolves inactive/non-trading existing symbols for cancellation/reconciliation.
- The separate Spot TWAP/VP open-order list is obtained from signed `/sapi/v1/algo/spot/openOrders`. Its remaining quantities are included in the local per-symbol and exchange-wide order-count estimates and in pending BUY base quantity used for `MAX_POSITION`; malformed or unresolved rows block the order.
- **Explicit conservative assumption:** Binance's filter documentation says `MAX_NUM_ORDERS` and `EXCHANGE_MAX_NUM_ORDERS` count both normal and "algo" orders, but its documented `MAX_NUM_ALGO_ORDERS` examples define algo order types as stop-loss/take-profit orders. The docs/SDK expose Spot TWAP/VP orders separately but do not explicitly state how those SAPI order objects contribute to the general counters or `MAX_POSITION`. This implementation counts them to avoid underestimating outstanding activity/base exposure. That may conservatively reject an otherwise valid new order if Binance tracks TWAP/VP separately; this is an assumption, not a confirmed account-level result. It must be revisited against a primary contract or non-trading response before any live integration.
- A quote-asset `MAX_ASSET` filter causes MARKET orders to fail closed because this adapter sends base quantity and cannot guarantee the eventual quote notional before execution.
- The shared order contract currently exposes only `MARKET` and `LIMIT`. The separate `MAX_NUM_ALGO_ORDERS` / `EXCHANGE_MAX_NUM_ALGO_ORDERS` filters apply to stop-loss/take-profit order types, which this adapter does not create; order-list/iceberg filters are likewise outside the current request contract. The normal `MAX_NUM_ORDERS` / `EXCHANGE_MAX_NUM_ORDERS` checks still count the current normal open-order snapshot, including order types returned there.

### Operational cost and limits

The documented baseline request weights for the new order preflight are: all-symbol normal open orders 80 + symbol `exchangeInfo` 20 + `myFilters` 40 + Spot TWAP/VP open orders 1 = **141**. When a dynamic price/notional filter applies, `referencePrice` adds 2 = **143**. If the reference is null and the configured window needs the five-minute fallback, `avgPrice` adds a further 2 = **145**. A cold all-symbol metadata cache adds one further `exchangeInfo` weight 20; it is then reused for up to 60 seconds. These totals exclude existing ticker, balance, commission, clock-sync and other adapter requests. The weight cost is material and makes this unsuitable for high-frequency trading; it is only being considered for low-frequency Spot accumulation and is not runtime-wired.

The implementation does not support fallback windows other than 0 and 5 minutes; it blocks quote-asset `MAX_ASSET` for MARKET orders; account filters are covered by mocks only; and no user's regional product permission, account settings or filter payload has been queried. The current adapter still lacks production application wiring and durable local state. These changes remain draft/unvalidated until the owner runs the full VMware suite on the exact PR head.
