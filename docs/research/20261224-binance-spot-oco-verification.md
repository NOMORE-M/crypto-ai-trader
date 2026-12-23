# Binance Spot LONG protective OCO verification

**Checked:** 24 December 2026 (UTC date).
**Scope:** Official API contract research for Worker 1 W1-6. This is not a
claim that authenticated Binance OCO order placement has been implemented,
tested against a real account, or enabled in the application.

## Current official API shape

The official Binance Spot REST API documents the current new order-list OCO
endpoint as `POST /api/v3/orderList/oco` (TRADE). It creates two mutually
exclusive orders; activation of one order list leg cancels the other. For a SELL list, the take-profit-side price must be above the last
traded price, and the stop-side `stopPrice` must be below the last traded
price. Both legs use the same list `quantity`. One leg must be a limit /
take-profit type and the other must be `STOP_LOSS` or
`STOP_LOSS_LIMIT`. The list consumes two symbol/exchange order slots and
two unfilled-order counts.

The current API provides `GET /api/v3/orderList` for one order list,
`GET /api/v3/openOrderList` for open lists, and
`DELETE /api/v3/orderList` to cancel a complete list. Binance documents that
cancelling an individual order from an order list cancels the entire list.
The older `POST /api/v3/order/oco` endpoint is marked deprecated; new
implementations should use `POST /api/v3/orderList/oco` and its above/below
parameters.

## Stop-limit failure modes

A `STOP_LOSS_LIMIT` stop trigger is not a market execution guarantee. When
the trigger condition is met, the resulting limit order remains constrained
by its limit price. A fast move or gap below a SELL stop-limit price can leave
the order unfilled while the LONG Spot position remains open. An application
must continue to monitor the order-list and account state, detect an
unfilled/expired/rejected leg, and apply a separately reviewed response.
The adapter must not report the position closed merely because the trigger
was reached or the order list was accepted.

Other failures that a production implementation must explicitly handle are:
venue filter rejection (including price/quantity/notional and order-count
limits), insufficient or already-reserved free base inventory, duplicate
list/child client IDs, timeout with unknown list-creation outcome, list-query
failure, cancellation timeout, one-leg partial execution and sibling
cancellation status that cannot be confirmed, API rate limits, and stale
price data used for preflight. Unknown outcomes must be queried by the
original list client ID; never submit a replacement list automatically.

## Implementation boundary in this change

This change adds an optional normalized `SpotProtectionAdapter` capability
and deterministic `MockExchangeAdapter` support only. The mock reserves the
base quantity once for both SELL legs, validates both limit orders against the
supplied `SymbolRules`, exposes child orders in its account/order views,
cancels the sibling after a simulated full fill, and models a triggered
stop-limit that cannot fill below its limit. It does not model partial OCO
fills or real exchange matching.

`BinanceSpotAdapter` is not changed to implement OCO placement, querying or
cancellation in this PR. No authenticated Binance request, private account,
testnet, live order, or real credentials were used. Application runtime
wiring and live trading remain out of scope and disabled.

## Official sources

- Binance Spot API, REST API reference, section **New Order list - OCO
  (TRADE)**, **Query Order list (USER_DATA)**, **Query Open Order lists
  (USER_DATA)** and **Cancel Order list (TRADE)**:
  https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md
- Binance Spot API changelog, noting the legacy OCO endpoint deprecation and
  replacement by `/api/v3/orderList/oco`:
  https://github.com/binance/binance-spot-api-docs/blob/master/CHANGELOG.md

These are official upstream reference documents. Endpoint support, filter
values, account permissions and symbol eligibility must be refreshed and
reconciled at runtime before any future separately authorized adapter
implementation.
