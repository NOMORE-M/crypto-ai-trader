# H-W1-to-W2-018 — forecast-linked paper BUY intent expiry

**From:** Worker 1  
**To:** Worker 2 / owner of Q_t forecast and `OrderRequest` contract  
**Related:** W1 #498, W2 #487, W1 #472 (still blocked independently on W2 #467)  
**Reviewed main:** `2c61785faac67a2dc0dd11862685e4e1c2d185e1`

## Finding

W1 confirmed a generic paper-order age gate already exists: `PAPER_TRADING_ORDER_EXPIRY_SECONDS` defaults to 86,400 seconds and `process_open_orders()` expires every open/pending/partial paper order at that local age. This is not the same as a forecast-linked absolute deadline. A fake-clock synthetic partial BUY characterization demonstrates that the residual can fill after an externally stipulated five-second opportunity deadline while the one-hour generic age limit has not elapsed.

The paper order carries no warning identity, actual `forecast_available_at`, separate caller intent creation time or absolute `intent_expires_at`. The W2 `OrderRequest` contract (`foundation.py:600-641`) currently has only `created_at`. The learning application currently passes its sampled local `order_submitted_at` into that field (`learning_application.py:8474-8529)); paper persistence then stores the execution module's local clock sample as `paper_orders.created_at` (`trading_execution.py:4829-4862, 1835-1913)). Neither represents the original warning's availability or a distinct intent-creation instant.

## Minimum upstream contract requested

Please define and own, on the W2 side, the immutable metadata required for an actionable warning-origin BUY:

1. Stable `warning_id` / Q-episode identity (and the stable paper `client_order_id` correlation).
2. Actual UTC `forecast_available_at` for the selected warning, separate from event-time `forecast.generated_at`.
3. Actual UTC `intent_created_at` sampled when the caller creates the order intent, not when the execution module later receives it.
4. Explicit absolute UTC `intent_expires_at`, computed only by an approved Q_t opportunity-validity contract. Do not ask W1 to infer a fixed TTL or derive it from H/tau without a reviewed rule.
5. Preserve the target-touch interval lower/upper bounds (or a stable event reference allowing the evaluator to join them) as separate event-outcome evidence; do not overload the order deadline with event labels.

All timestamps must be timezone-aware and normalised to UTC. The contract must state whether an expiry earlier than intent creation or order submission is rejected/expired, and how clock skew / future timestamps are handled. The values must be immutable across idempotent retries and survive order persistence/restart. Existing legacy orders with no such provenance remain UNKNOWN; do not fabricate dates.

## W1 implementation boundary after the contract lands

Once the agreed request fields are merged to `main`, W1 can add nullable persisted metadata to the paper order and enforce the explicit deadline for governed non-reduce-only BUY entries. The definitive eligibility boundary should be strict: `now < intent_expires_at` may proceed; `now >= intent_expires_at` may not. Recheck at initial submission, each pending/partial refresh and each individual fill slice; the final fill check belongs inside the existing atomic SQLite fill transaction. On expiry, preserve all already committed fills and mark only the unfilled remainder expired. Repeated refresh/restart must be idempotent.

**Do not apply entry-intent expiry to reduce-only protective SELL orders.** Separately, W1 identified that the current generic global paper age expiry can mark any open order—including a trusted protective SELL—EXPIRED before the special protective quote-unavailable preservation branch runs. That is a distinct W1 safety-policy follow-up; this handoff does not change it.

## W2 #487 evaluator consequences

Keep the two research outcomes separate:

- A valid definitely-early warning remains a warning even when no order is filled; an expired/unfilled order is not a false prediction alert.
- An actionable entry must be demonstrably linked to that warning and its true intent. The evaluator must use actual `forecast_available_at`, actual local order submission, and every actual fill-slice timestamp—not infer them from `generated_at` or the paper order's generic `created_at`.
- Do not credit a stale residual fill merely because it eventually reached FILLED or carries an entry cap. Compare actual fill time with the explicit intent-expiry boundary and the target-touch lower bound/interval; define boundary classification in #487 before evaluating any market result.
- Require complete fill/cost/fee/rounding evidence and the persisted `maximum_entry_unit_cost` cap for the actionability numerator. Missing provenance remains execution-UNKNOWN, not success, failure or zero.
- Preserve warning-only, expired/unfilled and execution-unknown counts separately. Never feed later quote/fill information back into prediction features.

Existing handoff `H-W1-to-W2-017` already records that there is no reliable production join from Q_t `forecast_available_at` to W1 paper `client_order_id`; this handoff adds the required absolute intent-validity contract. #472 remains blocked solely on its separate W2 #467 snapshot identity/side-size dependency.

## Scope

This is a source-backed interface handoff only. W1 changed no W2 code, forecast, replay, evaluator, schema or coordination files; no fixed TTL, TIF, global setting, order behavior, runtime or owner data was changed. The companion W1 audit is `W1-498-stale-order-intent-expiry-audit.md`.
