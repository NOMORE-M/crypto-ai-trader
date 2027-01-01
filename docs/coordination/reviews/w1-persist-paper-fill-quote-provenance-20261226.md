# Post-merge review — W1 PR #416: point-in-time paper fill quote provenance

**Reviewed:** 26 December 2026
**Merged source:** `e13f511f7907d381c9fd8b53960c23593b0583f8`
**Tested PR head:** `bce4632f14acb47abea6d0d4472226b7bfc15393`
**Tested base:** `1703517d13336aec98e27b0045ecc6ba54734e9d`

## Scope reviewed

W1 PR #416 changes `src/crypto_trader/trading_execution.py`, `tests/test_trading_execution.py`, W1 coordination and one change fragment. This review covers the persisted per-fill quote/cost provenance and the H-W2-to-W1-012 order-side integrity correction. It does not approve a live exchange path or live readiness.

## Source and regression findings

- `src/crypto_trader/trading_execution.py:1168-1184` adds the seven quote/cost columns additively and leaves them nullable, preserving legacy rows without inferred quote values.
- `:2485-2560` validates instrument identity, quote timestamp bounds, positive finite quote prices, non-crossed bid/ask and fee/slippage assumptions before entering the accounting transaction. `:2351-2440` stores the exact matcher `MarketTicker`, BUY ask / SELL bid reference, fee rate and slippage basis points in the same transaction as the fill and ledger writes.
- `:1400-1450` and `:1600-1670` expose persisted provenance through order-detail and account-fill reads. The read paths retain NULLs for legacy rows.
- `:3003-3011` now compares each fill's persisted side with its parent order side and records `fill_side_order_side_mismatch:<fill_id>` before deriving reconciliation totals. `:3076-3200` independently validates quote timing, side-specific reference, fee assumptions and reconstructed MARKET/LIMIT execution price. `:3343-3346` runs both checks during reconciliation; `:3290-3432` is a read-only audit.
- The H-W2-to-W1-012 correction is independently exercised by `tests/test_trading_execution.py:2345-2397`, `test_reconciliation_rejects_fill_side_mismatch_even_with_zero_spread`. It flips a BUY fill to SELL under `last=bid=ask=100`, zero slippage, and covers both fully-provenanced and legacy all-NULL provenance rows. The legacy case also asserts that it produces no quote-provenance error.
- Supporting regressions cover per-fill BUY/SELL quote persistence, different snapshots across partial fills, restart/config drift, MARKET/LIMIT tick rounding and caps, temporal rejection without accounting mutation, additive legacy migration, and quote/reference/fee/execution-price tampering (`tests/test_trading_execution.py:2069-2342`).

## Validation evidence

Owner VMware `scripts/vm_test.sh --no-merge` result supplied on the merged PR: `PASS: main at 1703517d13336aec98e27b0045ecc6ba54734e9d`; `PASS: w1/persist-paper-fill-quote-provenance-20261226 at bce4632f14acb47abea6d0d4472226b7bfc15393`; `ALL_BRANCHES=PASS`. PR #416 was squash-merged pinned to that tested head as `e13f511f7907d381c9fd8b53960c23593b0583f8`. No pytest totals, Ruff or mypy stage details were supplied; none are inferred.

## Verdict

No remaining defect was identified in the reviewed paper fill quote-provenance and fill-side/order-side integrity scope. The zero-spread mismatch is rejected independently of quote metadata, including on legacy rows. This approval is limited to the reviewed paper path and does not establish durable live runtime integration, venue-side protection, soak evidence or live authorization.

VERDICT: APPROVED
