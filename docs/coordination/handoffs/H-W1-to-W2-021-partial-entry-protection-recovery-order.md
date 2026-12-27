# H-W1-to-W2-021 — immediate protection for partial LONG BUY inventory

**From:** Worker 1  
**To:** Worker 2 / owner of `learning_application.py` orchestration  
**Related:** W1 #504; execution invariant from W1 #499  
**Reviewed main:** `ed2d8a6f24de59d37f209592296f1c359167b9ca` (28 December 2026)

## Finding

**GAP — a positive partial BUY position can be restored without protection only after the first recovery order refresh has already run.** This is a W2 application-orchestration defect, not a defect in the atomic W1 fill accounting. W1 did not edit W2 source or tests.

The normal W2 entry caller does install a plan after any positive fill, including a `PARTIALLY_FILLED` result (`learning_application.py:6872-6889`). However, `SQLitePaperTradingStore.apply_fill()` commits the position/account/order/fill/ledger transaction before returning (`trading_execution.py:3398-3500`); strategy-specific exit-plan creation happens later in the caller as a separate operation. A process interruption between those operations leaves a durable positive LONG position and a still-open BUY residual but no persisted plan.

On the next application cycle, W2 `run_cycle()` calls `process_protective_exits()` at `learning_application.py:6538-6539` before enumerating positions and invoking `_ensure_protective_plan()` at `6541-6544`. The execution method defaults to `advance_open_orders=True`; when no plan exists there is no plan-level cancellation, and it calls `process_open_orders()` (`trading_execution.py:6248-6275`). That refresh can advance the remaining BUY or expire it at the generic order-age boundary (`5625-5637`) before plan recovery occurs. The separate monitor starts in `run_forever()` (`learning_application.py:7221-7225`) but skips all work while `list_exit_plans()` is empty (`7164-7177`), so it does not repair this state first.

## SAFE / GAP / UNKNOWN lifecycle matrix

| Lifecycle | Result | Source-backed finding |
|---|---|---|
| 1. First partial BUY creates positive inventory | **GAP at interruption boundary; SAFE on uninterrupted caller path** | `apply_fill()` commits a positive position atomically with account/order/fill/ledger (`trading_execution.py:3398-3500`; transaction wrapper `1438-1454`). The normal caller detects `filled_quantity > 0` for partial or full results and then calls `_ensure_protective_plan()` (`learning_application.py:6872-6889`). Plan persistence is not in the fill transaction; an interruption before that follow-up leaves no plan. |
| 2. Multiple partial BUY slices and cumulative position changes | **SAFE if a plan already exists; GAP while plan is absent** | A plan-bearing instrument has its open non-reduce-only entry orders cancelled before `process_open_orders()` is reached (`trading_execution.py:6262-6275`). Fill accounting adjusts an existing plan only; `_update_protective_plan_after_fill()` returns when no plan row exists (`2941-2957`). During the missing-plan recovery window, the default cycle can advance additional BUY slices before the caller installs a plan. |
| 3. BUY residual expires or is cancelled after a positive partial fill | **SAFE if a plan exists; GAP if it is missing** | With a plan, the residual BUY is cancelled before generic refresh (`trading_execution.py:6266-6275`). Without a plan, generic expiry is evaluated at `5625-5637`, and ordinary quote failure can cancel the pending order at `5640-5659`; both occur before W2's later portfolio maintenance on restart. |
| 4. Process/application restart after partial entry | **GAP** | The position and order/fill ledger survive the fill transaction, while plan creation is a later operation. W2 calls order/protective processing before repair (`learning_application.py:6538-6544`). Its independent monitor is gated on a non-empty plan list (`7164-7177`). W1 `resume()` only validates already-persisted trusted protective SELL obligations; it does not construct strategy plans (`trading_execution.py:6502-6522`). |
| 5. Stop/trailing trigger while BUY residual remains open | **SAFE when plan exists; GAP when missing** | A stored plan causes the entry residual to be cancelled before trigger evaluation (`trading_execution.py:6262-6275`); a triggered exit cancels open orders, re-reads inventory/plan quantity, and submits a trusted reduce-only MARKET SELL (`6135-6245`). With no plan, there is no stop/trailing instruction to evaluate until W2 reconstructs one. |
| 6. Protective SELL partial fill and residual reconciliation | **SAFE in W1 execution transaction** | Each fill updates position, account, plan tranche, order, fill and ledger inside the same `BEGIN IMMEDIATE` transaction (`1438-1454`, `3120-3187`, `3398-3497`). Trusted SELL slices decrement the plan by the exact filled quantity and cap it to remaining LONG inventory (`2941-2987`). The existing synthetic restart regression `tests/test_trading_execution.py:526-613` covers a partial trusted SELL resuming after restart. |
| 7. Repeated cycle/monitor calls and idempotency | **SAFE for an existing plan/order; GAP for missing-plan recovery** | Existing plans keep residual BUYs from advancing and the trusted protective residual is persisted/rechecked; repeated submit is keyed by stable client order ID. But a monitor pass deliberately does nothing when no plan is present (`learning_application.py:7164-7177`), and every normal cycle repeats the unsafe order-before-restoration sequence (`6538-6544`). |

## W2 correction requested

1. Before any startup/normal-cycle call that can advance, expire or cancel a risk-increasing pending BUY, enumerate positive LONG Spot positions and ensure each has a valid persisted strategy-specific protection plan. Do not invent a stop or infer strategy terms in W1.
2. Make missing/invalid plan restoration fail closed for order advancement and new risk-increasing entries. A plan-install failure currently gets recorded as a cycle issue (`learning_application.py:6890-6897`) but does not itself prevent the next cycle's order refresh.
3. Ensure the independent protective monitor cannot be the first component to run against an unrestored position; restore/validate obligations before enabling its polling path.
4. Add W2 orchestration tests for interruption after a partial fill but before plan write, restart with a pending residual, and assertions that no residual slice or TTL transition occurs before plan restoration. Cover both a fresh quote and an aged order at/over the generic expiry boundary.
5. Resolve the conditional plan-builder path: `_ensure_protective_plan()` computes trailing activation at `7415-7420`, but returns at `7464-7465` if stop and take-profit are absent. That skips trailing-only and horizon-only inputs even though the W1 setter accepts a configured trailing or horizon instruction (`trading_execution.py:6028-6036`). Current config defaults include a 6% stop and 5% trailing activation (`learning_application.py:4482-4486`); explicitly test or reject the non-default combination rather than treating this as current-default behavior.

## Deterministic synthetic reproduction

Use only temporary directories, a fake clock, synthetic quotes and a temporary SQLite store; no owner store/runtime or exchange calls.

1. Configure a positive partial-fill slice (for example, BUY quantity `1`, first fill `0.4`) and an application config with a valid protection rule. Inject a simulated interruption immediately after `submit_order()` returns the committed `PARTIALLY_FILLED` result and before `_ensure_protective_plan()` persists the plan. Close and reconstruct the application/execution objects against that same temporary test database.
2. Verify the restored state has a positive LONG position, an open BUY residual and no exit-plan row.
3. Invoke the first `run_cycle()` with a fresh synthetic ask. Observe that `process_protective_exits()` is called before `_ensure_protective_plan()`; under current ordering, the pending BUY can be advanced before the plan exists.
4. Repeat with the order aged to the generic expiry boundary. Under current ordering, `process_open_orders()` can mark the residual EXPIRED before W2 plan restoration.
5. Acceptance: the corrected startup path restores and validates the plan first; the first order-refresh path cannot add a BUY slice, expire/cancel the residual before recovery, or run the protective monitor with a positive unprotected position. Assert the plan quantity never exceeds actual positive inventory, and no plan is created for a zero-fill order.

W2 owns `learning_application.py` and its application tests. W1 has not edited these files and will not add duplicate orchestration or strategy logic in the execution layer.

## Evidence limits and scope

This is a source review against main `ed2d8a6f24de59d37f209592296f1c359167b9ca`. W1's execution tests include generic partial BUY continuation (`tests/test_trading_execution.py:2358-2381`) and trusted partial protective SELL restart (`526-613`); they do not exercise the W2 application interruption/recovery sequence. No Python tests, Ruff or mypy were run for this audit. No full integration coverage claim is made.

Paper/synthetic only. No owner runtime, databases, stores, settings, credentials, authenticated exchange access, market-data capture, backfill, training, replay, OOS/economic evaluation, promotion, testnet or live activity. Keep #94 OPEN / NOT ACCEPTED, Stage A HOLD / NOT STARTED, Stage B BLOCKED / NOT RE-SCOPED, and TOWNS hard-locked.
