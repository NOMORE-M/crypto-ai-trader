# C10: SymbolRules order validation extraction

- Branch: `w1/c10-symbol-rules-validation-extraction-20261224`; base main: `2fa329702f10cc108d248b19bb93ccf1c00d43c4`.
- Characterization test pins the complete ordered violation tuple across quantity, price, notional, asset, percent-price, open-order and position filters.
- Split `SymbolRules.validate_order()` into a short coordinator and five focused validation helpers.
- Preserve filter-selection logic, Decimal operations, reason strings, early instrument-mismatch return and violation ordering.
- Reduce `validate_order()` from 159 to 36 lines; extracted helpers are 36, 34, 25, 42 and 53 lines.
- Files: `src/crypto_trader/exchanges/base.py`, `tests/test_exchange_adapters.py`, W1 coordination and this change note.
- No intended change to order eligibility, filter semantics, rounding, pricing or risk boundaries.
- Worker 1 has not run local Ruff, mypy or pytest. Exact-head owner VMware validation is pending.
