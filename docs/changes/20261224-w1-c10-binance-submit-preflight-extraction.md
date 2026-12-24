# C10: Binance Spot submission preflight extraction

- Branch: `w1/c10-binance-submit-preflight-extraction-20261224`; base main: `4611d8259cc7791a75cec1e8080ccbf1565b7235`.
- Characterization-first test pins account, ticker, open-order, algo-order, balance, filter, rules, percent-price, fee and available-balance validation order for BUY and reduce-only SELL.
- Extract the live market/account/rule/funds checks into `_validate_order_submission_preflight()`.
- Preserve the block's statements, exceptions, values and order; it still completes before the `SUBMITTING` journal write and signed POST.
- Reduce `_submit_order_locked()` from 184 lines to 84; extracted helper is 105 lines.
- Files: `src/crypto_trader/exchanges/binance/spot.py`, `tests/test_binance_spot_adapter.py`, W1 coordination and this change note.
- No intended change to admission, balance/rule checks, idempotent recovery, journal lifecycle or signed-request outcome handling.
- Worker 1 has not run local Ruff, mypy or pytest. Exact-head owner VMware validation is pending.
