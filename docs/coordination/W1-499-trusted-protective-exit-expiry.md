# W1 #499 — trusted protective-exit age-expiry safety

## Disposition

Source-backed execution-safety correction for the ordering defect identified by W1 #498. The generic paper-order age expiry remains configured exactly as before. Only a persisted internally-originated protective reduce-only MARKET SELL is exempted, and only while its residual quantity is still backed by its active protective plan and positive LONG Spot inventory.

## Source evidence

- `src/crypto_trader/trading_execution.py:57` defines the module-local capability token `_TRUSTED_PROTECTIVE_EXIT_ORIGIN`.
- `1506` adds `paper_orders.is_protective_exit INTEGER NOT NULL DEFAULT 0`; `1750-1760` adds the same fail-closed default to legacy stores. `create_order()` at `1835-1913` persists the marker only when the exact private token is supplied, restricts it to reduce-only MARKET SELL, and includes provenance in duplicate-order idempotency checks. Client-order-ID text is not a trust source.
- `get_order_details()` at `1915-1965` hydrates the persisted marker. The prior W2 review artifact for PR #408 confirms the marker's restart durability and the fake-prefix tests; the token is an in-process capability convention, not a security boundary against arbitrary Python executing inside the process.
- `paper_exit_plans` at `1646-1679` is keyed by instrument and persists its protected quantity and exit instructions. It does not store an order ID. `_update_protective_plan_after_fill()` at `2941-2988` reduces the plan tranche atomically with a trusted protective fill and bounds it by the remaining position.
- Before this correction, `process_open_orders()` at `5536-5647` ran the generic age gate before its existing persisted-marker quote-outage preservation path. An aged genuine protective SELL could therefore become EXPIRED before quote recovery.
- The existing plan reconciliation at `4600-4670` validated plan quantity against position but did not validate an open trusted protective order against the exact residual plan tranche.

## New invariant and behavior

For every open persisted trusted protective order, the order must still be a reduce-only Spot MARKET SELL on a LONG-capable instrument; a persisted exit plan and position row must exist for the exact same instrument; the plan must retain at least one configured stop-loss, take-profit, trailing activation/stop, or horizon exit instruction; position and plan quantities must be finite and positive; plan quantity cannot exceed the LONG position; and the plan quantity must exactly equal `order.quantity - filled_quantity`.

- `_protective_exit_obligation_issue()` at `4482-4551` checks the order shape, persisted exit instruction, exact instrument identity, finite residual/plan/position quantities, and exact remaining-tranche match. The store lookup is at `4553-4580`; `_audit_trusted_protective_orders()` at `4581-4611` applies the same invariant in reconciliation.
- `process_open_orders()` at `5525-5635` preflights every open trusted order before advancing any order. A missing/mismatched obligation persists the normal paper halt flag, logs the order and reason, returns without filling, cancelling, or expiring the trusted order, and retains prior fill history for explicit reconciliation/repair.
- The generic `order_expiry_seconds` gate at `5626-5637` is skipped only for trusted orders that passed this preflight. Ordinary BUYs, ordinary/manual reduce-only SELLs and spoofed `protect-` IDs continue through the unchanged age-expiry rule.
- Read-only reconciliation now independently checks every open trusted order against its plan and position and emits `protective_exit_order_obligation_invalid:<client_order_id>:<reason>`. If runtime preflight halted with an open trusted order, the existing `halted_account_has_open_orders` finding remains visible. `resume()` at `6501-6522` repeats the trusted-order obligation check and refuses to clear the persisted halt while any linkage remains invalid.

## Synthetic characterization

- `tests/test_trading_execution.py:3960-4042`: trusted partial protective SELL survives a 30-second generic TTL, process restart and stale quote; a later valid bid completes only the residual under the same client order ID, with two total fills and consistent final reconciliation.
- `4050-4088`: ordinary/manual reduce-only SELL and caller-created `protect-` prefixed reduce-only SELL remain untrusted and still expire under the generic TTL. Existing ordinary BUY expiry coverage remains at `3076-3098`.
- `4105-4214`: missing plan, mismatched residual plan quantity, mismatched or malformed plan/inventory instrument identity, missing position, and a plan with no exit instruction advance beyond the 30-second TTL and halt before further fill/expiry; order/fill state is retained and reconciliation reports the obligation failure.



## Hosted checks observed on the current PR head

GitHub Actions reports `quality (3.11)` and `quality (3.12)` failed at the Ruff lint step; mypy and pytest were skipped. The `Require PR change-history entry` job also fails because `.github/workflows/quality.yml` mandates an edit to `docs/CHANGE_HISTORY.md`, while `AGENTS.md` DOCS DISCIPLINE explicitly prohibits W1 from editing that shared file and requires one `docs/changes/<date>-<branch>.md` fragment instead. The mandated 8-line W1 fragment is present. This W1 PR does not alter the protected history file to satisfy the conflicting workflow check.

## Scope and unknowns

No SQLite schema or migration, TTL default/configuration, TIF, matcher price/quantity, fee, fill ledger, position accounting, stop trigger, exchange adapter, W2-owned source/test, owner runtime/store/settings, market data, or live behavior changed. The tests are authored against synthetic fixtures; no Python/Ruff/mypy execution is claimed from the GitHub connector. Exact-current-main and exact-final-head owner VMware `scripts/vm_test.sh --no-merge` PASS remains mandatory before merge.
