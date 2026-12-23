# Worker 2 review — protective-monitor quote fail-safe

- **PR:** [#300](https://github.com/NOMORE-M/crypto-ai-trader/pull/300)
- **Branch:** `w1/protective-monitor-fail-safe`
- **Reviewed code/test head:** `235bfd2ae54568ce41714130b768d7341c74dd03`
- **Base:** `986fd839014b5fab6f40b895945603d0ffe4ce22`
- **Scope:** money-path implementation and regression-test review, including the corrected partial reduce-only fixture.

## Findings checked

1. The production implementation in `src/crypto_trader/trading_execution.py` is unchanged from the previously reviewed source-bearing commit. The three commits added after the previously tested head `df43c3c0e5a862025f58d4f5c7bf3d6a51ac3b90` modify only Worker 1 coordination, this reviewer record, and `tests/test_trading_execution.py`; no execution source file changed.
2. The consecutive quote-unavailable count is stored per exit plan in SQLite. The schema has a zero default, additive migration preserves existing rows, and the row mapper restores the count.
3. Both the initial protective quote read and post-trigger executable-quote recheck record stale/unavailable failures. A triggered exit is retained as deferred if the executable quote cannot be validated; no prior or other-instrument quote is substituted.
4. The threshold is three consecutive failures. Counter updates, threshold-transition cancellation and order submission share the order lock. New non-reduce-only submissions are rejected at threshold. Open-order processing checks the gate and cancels non-reduce-only entries; reduce-only exits are excluded.
5. A fresh valid monitor pass resets the plan's streak. A successful trigger-detection read does not reset the streak if the subsequent executable-quote recheck fails.
6. All `assert` statements were removed from `trading_execution.py`; missing LIMIT price and incomplete trailing-state guards now raise explicit `PaperPortfolioError` exceptions.
7. The corrected regression test now requests a partial reduce-only fill (`quantity="0.5"`), refreshes the underlying quote source for the independent portfolio-risk snapshot without running the monitor, and checks that the order fills, the remaining position and exit plan are both 0.5, and the three-failure halt remains latched after the fill. This addresses the prior test defect: a full close deletes the exit plan, so the plan-derived halt query no longer reports true after the close.

## Validation boundary

The earlier owner VMware run at `df43c3c0e5a862025f58d4f5c7bf3d6a51ac3b90` reported Ruff and strict mypy clean, but pytest had one failure in the now-corrected reduce-only fixture (655 passed, 1 failed, 1 skipped; 82% coverage). That result is historical and is not attributed to the current head.

The current reviewed head `235bfd2ae54568ce41714130b768d7341c74dd03` still requires owner VMware exact-head validation with the combined W1/W2 no-merge helper. No new Ruff, mypy, pytest or coverage pass is claimed here. A subsequent merge-mode helper run remains the only permitted merge path.

No Binance-specific behaviour claim is introduced, so no Binance documentation recheck was applicable. No live order, authenticated endpoint, owner-local database, WAL/SHM, registry, model artifact, paper ledger, credential or runtime setting was accessed or changed.

## Review disposition

The production source review remains valid; the requested test-only correction now matches the remaining-position semantics and verifies reduce-only operation while a plan remains under the monitor halt. **Source/test review approved at the exact head above, conditional on the mandatory owner VMware run passing.**

VERDICT: APPROVED
