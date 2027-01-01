# Post-merge review — W1 PR #428: Binance Spot MARKET notional applicability flags

**Reviewed:** 26 December 2026  
**Merged source:** `c3ab836a0e08a52f53d2c88a1ce358c13079cddf`  
**Tested W1 head:** `4ff3864386f422fa64915a0733d08db8d2eed937`  
**Tested base:** `c16c849b7a4c8e8ba12ff93b55862d9d12fd93df`  
**Review basis:** merged `main` source and tests only; no new test run was performed.

## Scope reviewed

W1 PR #428 changes `src/crypto_trader/exchanges/base.py`, `tests/test_binance_spot_adapter.py`, `scripts/evidence_run.py`, W1 coordination, the change fragment and CHANGE_HISTORY. It does not change W2-owned `foundation.py` or the paper matcher `trading_execution.py`. The current main source/test blobs for `base.py` and `test_binance_spot_adapter.py` are unchanged from the #428 merge commit.

## Source review and findings

1. **Per-bound MARKET applicability and missing-reference gate — correct.**  
   `src/crypto_trader/exchanges/base.py:289-323` chooses the submitted `limit_price` where present, otherwise the supplied reference, and distinguishes MARKET from non-MARKET orders. In `:361-403`, `notional_check_applies` is true only when a configured minimum or maximum exists and that bound applies to the current order type (`:376-384`). A missing price adds `notional_reference_price_unavailable` only under that predicate (`:386-388`). For MARKET with both NOTIONAL flags false, the predicate is false and the missing reference is not spuriously rejected.

2. **Enabled MARKET bounds remain fail-closed — correct.**  
   The numeric minimum and maximum checks use the same independent applicability predicates (`:391-401`). If either bound is enabled for MARKET but its reference is missing, the shared missing-reference gate rejects the order. With a supplied reference, only the enabled MARKET bound(s) are evaluated. This preserves min-only and max-only behavior rather than treating the two flags as one combined setting.

3. **LIMIT continues to use the submitted limit price and ignore MARKET flags — correct.**  
   `validate_order()` selects `order.limit_price` when present (`:302-304`). For a LIMIT order, `not is_market` makes each configured minimum and maximum applicable regardless of the MARKET flags (`:378-384`, `:391-401`). The added LIMIT control in `tests/test_binance_spot_adapter.py:1315-1341` supplies a limit price below the minimum and confirms the minimum-notional rejection. The maximum predicate remains in the same unconditional LIMIT branch; this PR does not add a separate max-only LIMIT fixture, but no maximum-check regression is visible in the source diff.

4. **Exchange metadata and production preflight agree — correct.**  
   `src/crypto_trader/exchanges/binance/spot.py:482-493` maps `applyMinToMarket` and `applyMaxToMarket` independently into `SymbolRules`. The actual preflight at `:1347-1449` requests a MARKET notional reference only if at least one configured bound is enabled (`:1405-1416`), then passes that value—including `None` for the false/false case—to `rules.validate_order()` (`:1433-1445`). The revised false/false exchangeInfo regression now calls `validate_order(market_order, reference_price=None)` (`tests/test_binance_spot_adapter.py:1183-1279`), matching the production preflight input and fixing the earlier fixture's false assurance from passing a fabricated price.

5. **Regression matrix — appropriate for the bounded correction.**  
   The false/false parsed exchangeInfo fixture verifies that MARKET passes with no reference and the LIMIT order is still checked (`tests/test_binance_spot_adapter.py:1216-1279`). The parametrized cases at `:1280-1313` exercise both minimum-only and maximum-only enabled MARKET flags and require the missing-reference error. The LIMIT control at `:1315-1341` verifies the submitted limit price still triggers its configured minimum. The test uses mock HTTP fixtures and does not contact Binance.

6. **Unrelated cleanup and lane boundaries — no issue found.**  
   The `scripts/evidence_run.py` changes remove redundant parentheses and an unnecessary f-prefix; `zip(..., strict=False)` explicitly states the prior default zip behavior. The PR file list contains no `foundation.py` or paper matcher change. No W1 file was edited as part of this review.

## Validation evidence (existing PR evidence, not a new run)

The owner supplied exact VMware `--no-merge` evidence on the tested revisions: main `c16c849b7a4c8e8ba12ff93a87aee576c36a3914` PASS, W1 head `4ff3864386f422fa64915a0733d08db8d2eed937` PASS, and `ALL_BRANCHES=PASS`. GitHub Actions on the exact W1 head reported Python 3.11 and 3.12 Ruff PASS, strict mypy PASS (18 source files), pytest 783 passed / 1 skipped on each version, and the required change-history check PASS. These are recorded evidence from PR #428; this source review does not claim a new execution of tests, lint or type-check.

## Verdict

The changed validator now respects independent MARKET notional applicability flags when deciding whether a reference is required, while retaining fail-closed behavior for enabled bounds and unconditional LIMIT min/max checks. The production preflight passes the same `None` reference represented by the corrected regression. No blocking defect was identified in the reviewed scope. The absence of a separate max-only LIMIT test is a small coverage opportunity, not a demonstrated source defect.

This approval is limited to the reviewed Binance Spot filter-validation code and associated synthetic fixtures. It does not imply authenticated order placement, exchange readiness or live authorization.

VERDICT: APPROVED
