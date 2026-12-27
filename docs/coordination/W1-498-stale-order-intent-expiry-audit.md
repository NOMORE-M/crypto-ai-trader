# W1 #498 — stale paper BUY intent-expiry audit

**Reviewed base:** `2c61785faac67a2dc0dd11862685e4e1c2d185e1` (27 December 2026).  
**Decision:** **HANDOFF REQUIRED** for forecast-linked intent expiry. A generic paper-order age limit already exists; it is not an opportunity deadline. No execution behavior, schema, setting or W2 file is changed by this audit.

## Finding

The research-lead hypothesis that the paper matcher has no order-age gate is not quite correct. `PaperExecutionConfig.order_expiry_seconds` defaults to 86,400 seconds (24 hours), reads `PAPER_TRADING_ORDER_EXPIRY_SECONDS`, and `process_open_orders()` expires any persisted pending/open/partially-filled order when its local persisted age reaches that limit. It is a generic maximum age, not a forecast/intent-specific expiry.

The stale-entry risk is nevertheless confirmed. An open or partially filled BUY can be revisited and filled while younger than the generic limit, even after an independently defined warning opportunity has ended. There is no caller-supplied absolute deadline in `OrderRequest`, no persisted intent/forecast clock, and no fill-time guard against such a deadline. The synthetic characterization below demonstrates a second partial BUY slice after an explicit fixture-only opportunity deadline.

## Clock and identity trace

| Clock / identity | Current source evidence | Assessment |
|---|---|---|
| First warning availability | The W2 research contract distinguishes actual `forecast_available_at` from event-time `forecast.generated_at`. The current paper `OrderRequest` has no `forecast_available_at` field; `paper_orders` has no warning/episode key. | **GAP.** A paper order cannot prove which warning it belongs to or when that warning first became available. |
| Caller intent creation | `OrderRequest` contains `created_at`, but the app builder assigns it the sampled `order_submitted_at` (`learning_application.py:8474-8529`). There is no separate intent-creation timestamp. | **GAP.** Do not reinterpret `created_at` as the original warning/intent creation time. |
| Local paper submission / persistence | `TradingExecutionModule.submit_order()` samples its clock and passes that value to `create_order()` (`trading_execution.py:4829-4862)); the insert writes that value into `paper_orders.created_at` (`:1835-1913`). Rehydration sets `OrderRequest.created_at` from the stored column (`:1793-1815`). | **SAFE** as a durable local ledger-order creation boundary; it is not warning availability or a distinct caller intent time. |
| Quote availability | Each fill row stores `quote_observed_at`, bid/ask/last and selected reference price (`trading_execution.py:1591-1611, 3227-3254`). | **SAFE** for the existing fill-time quote evidence; it does not establish forecast validity. |
| Fill-slice time | Each fill row persists its own `filled_at`; `apply_fill()` validates the quote/order chronology and persists each slice transactionally (`trading_execution.py:3398-3500`). | **SAFE** for actual simulated fill-slice timestamps. |
| Target-touch interval | The paper order/fill schema has no target-touch lower/upper bound and no join to a Q episode. | **GAP.** These remain W2 event-evaluation evidence, not reconstructible from the paper order alone. |

Relevant W2 design already separates `forecast_available_at` from event-time `generated_at` and from `order_submitted_at`; see `docs/research/20261226-w2-447-qt-forecast-availability-contract.md`, `docs/contracts/model_signal.md`, and handoff `H-W1-to-W2-017`. The current app samples a local submission instant, gates it against inference completion, `forecast.generated_at` and the first future candle, then passes that submission instant to order construction (`learning_application.py:6802-6861)). That does not by itself supply the separate actual `forecast_available_at` clock demanded by the Q_t contract.

## Order-lifecycle trace

- **Request contract — GAP:** W2-owned `foundation.py:600-641` defines `OrderRequest.created_at` but no `intent_created_at`, `forecast_available_at`, `intent_expires_at`, warning identity or time-in-force.
- **Persisted schema — GAP:** `paper_orders` stores `created_at` / `updated_at` and order/fill state (`trading_execution.py:1473-1510)); it has no explicit expiry, intent provenance or warning/event link.
- **Generic age gate — SAFE, but not sufficient:** `PaperExecutionConfig.order_expiry_seconds` defaults to 86,400 seconds and is validated as a positive integer (`trading_execution.py:436-467, 518-523)); env parsing defaults `PAPER_TRADING_ORDER_EXPIRY_SECONDS` to `86400` (`:554-567`). In `process_open_orders()`, the persisted order age is checked with `>=` before fetching the next quote (`:5469-5480`). No warning-specific deadline is read.
- **Pending/partial matching — GAP:** `_match_order()` leaves an order OPEN/PARTIALLY_FILLED when no eligible execution price is available (`trading_execution.py:5286-5325)); a configured per-tick quantity cap allows partial slices (`:5345-5397`). `process_open_orders()` later fetches a fresh quote and calls the matcher again (`:5399-5411, 5529-5600`). These paths have no forecast/intent deadline gate.
- **Expiry/cancel remainder — SAFE for ledger preservation:** `set_order_state()` changes only status, rejection reasons and `updated_at` (`trading_execution.py:2320-2342)); it does not rewrite prior fill rows or `filled_quantity`. Once EXPIRED/CANCELLED, the order is no longer selected by `list_open_orders()` (`:2302-2318`). The paper `cancel_order()` route changes pending/open/partial orders to CANCELLED (`:5830-5847`). This is a local paper-state transition, not a venue cancellation call.
- **Restart — SAFE for generic age, UNKNOWN for intent expiry:** SQLite reopens the configured paper-ledger file and recreates/loads its schema (`trading_execution.py:1351-1376)); open orders and their stored `created_at` are rehydrated from that database (`:1793-1815, 2302-2318`). The global age check can therefore run after a restart. There is no persisted warning/deadline to resume or audit. The existing restart test covers a FILLED order, not a pending/partial order with a warning deadline (`tests/test_trading_execution.py:3040-3072`).
- **Protective reduce-only SELL — SAFETY GAP:** the generic age check has no side, reduce-only or trusted-protective-origin exclusion (`trading_execution.py:5469-5480`). The special branch preserving a persisted protective MARKET SELL during quote unavailability is later in the loop (`:5483-5495)), so it does not exempt that order from the earlier global age expiry. A separate policy is needed; an entry-intent expiry must never govern a protective exit.
- **Venue TIF — SEPARATE CONTRACT:** the Binance Spot adapter hard-codes `GTC` for LIMIT orders (`exchanges/binance/spot.py:2085-2097)); `OrderRequest` carries no TIF. Binance defines GTC as resting until cancelled, IOC as expiring the unfilled remainder, and FOK as expiring unless the full quantity is executable immediately ([official enums](https://developers.binance.info/en/docs/products/spot/testnet/enums), [Spot glossary](https://developers.binance.com/en/docs/products/spot/faqs/spot_glossary)). These venue semantics do not supply a Q_t opportunity deadline and must not be changed in this task.

## Deterministic characterization

The existing `test_open_order_expires_after_configured_ttl` uses a fake clock and a resting default-BUY LIMIT order; it verifies expiry only after advancing 31 seconds against a 30-second generic TTL (`tests/test_trading_execution.py:3076-3098)). This task adds `test_partial_buy_remainder_can_fill_after_unrepresented_intent_deadline`: a synthetic fixture stipulates a five-second opportunity deadline, fills the first half before it, advances beyond it, then proves the second half can still fill while the generic paper age limit is one hour. The fixture-only deadline is deliberately not passed into `OrderRequest` or execution. This is characterization of the current gap, not acceptance of late fills as correct. It uses fake quotes and a fake clock only; no market or owner runtime data.

## SAFE / GAP / UNKNOWN summary

| Area | Result | Evidence / consequence |
|---|---|---|
| Generic local order-age expiry | **SAFE** | Configurable 24-hour default; applied when `process_open_orders()` is invoked. |
| Forecast-linked absolute expiry | **GAP** | No request field, stored value, warning identity or fill-time enforcement. |
| Pending/partial BUY after opportunity | **GAP** | Deterministic synthetic partial-fill characterization confirms the residual can fill after a fixture-only deadline, before the generic TTL. |
| Restart of generic expiry | **SAFE** | Persisted `created_at` and open status survive in SQLite and are revisited. |
| Restart of warning expiry | **UNKNOWN / GAP** | No warning deadline exists to persist or reconstruct. |
| Residual cancellation on expiry | **SAFE** | Status changes; prior fill quantity/rows remain. The residual is removed from the open-order query. |
| Protective reduce-only SELL under generic age | **GAP** | Global age expiry precedes protective quote-failure preservation and has no trusted-exit exemption. |
| Binance GTC/IOC/FOK vs paper deadline | **SAFE separation; GAP in intent metadata** | Adapter TIF is venue-specific and independent of paper config; it is not a substitute for warning validity. |

## Decision and smallest follow-on

**HANDOFF REQUIRED — not implementable from the current W1 request alone.** A valid entry deadline must be supplied by the caller and tied to the exact warning/intent; W1 must not invent a universal TTL, infer one from H/tau, or substitute `OrderRequest.created_at`, `generated_at` or local ledger insertion time. W2 owns the `OrderRequest` contract and Q_t availability/episode provenance; the minimal interface handoff is in `H-W1-to-W2-018`.

After W2 supplies and merges an approved immutable contract, the smallest W1 implementation should persist the caller's absolute UTC intent deadline and stable warning/intent identity, reject/expire a non-reduce-only BUY at `now >= intent_expires_at`, and recheck that deadline at every fill slice (including inside the atomic fill transaction). Prior partial fills remain committed; only the remainder expires. Missing or malformed deadline evidence for the governed Q_t BUY path must remain UNKNOWN/fail closed, not be backfilled. Legacy/manual orders remain governed by their separately declared policy.

Separately, raise a W1 safety follow-up to separate generic max-age policy from entry-intent expiry and define protection for trusted reduce-only SELL exits. Current generic age expiry can mark such an order EXPIRED; this audit does not change that behavior. No issue is opened by this documentation task.
