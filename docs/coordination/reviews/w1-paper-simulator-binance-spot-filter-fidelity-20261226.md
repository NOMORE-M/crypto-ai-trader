# W1 audit — paper simulator versus Binance Spot filter fidelity

**Issue:** [#422 — Audit paper simulator Binance Spot filter fidelity](https://github.com/NOMORE-M/crypto-ai-trader/issues/422)
**Base reviewed:** `main` at `d84e8837492e0cbf7c50adebb5e79685b52b6c92`.
**Scope:** read-only source and synthetic-test audit. No code/test changes and no tests, Ruff or mypy run by W1.
**Official contract:** [Binance Spot symbol filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md), sections `LOT_SIZE`, `MIN_NOTIONAL`, `NOTIONAL` and `MARKET_LOT_SIZE`.

## Findings

### 1. Contract boundaries

- `src/crypto_trader/foundation.py:474-494` — `Instrument` exposes only generic `min_quantity`, `min_notional`, `price_increment` and `quantity_increment`. It has no max notional, MARKET applicability flags, average-price window, or separate market lot bounds. Do not interpret `Instrument.min_notional` as the complete Binance Spot filter set.
- `src/crypto_trader/exchanges/base.py:145-177` — W1's runtime `SymbolRules` already has richer filter data: min/max notional, independent MARKET min/max flags, average-price windows, separate market-lot step/min/max and other symbol/account bounds.
- `src/crypto_trader/exchanges/binance/spot.py:423-546` — `get_symbol_rules()` parses `NOTIONAL` (preferring it over `MIN_NOTIONAL`), `MARKET_LOT_SIZE`, the applicability flags, and `avgPriceMins`. This is materially richer than the `Instrument` passed to paper execution.

### 2. Behaviour matrix

| Filter / path | Paper simulator | Binance adapter / venue contract | Verdict |
|---|---|---|---|
| LIMIT minimum notional | At `trading_execution.py:3659-3677`, checks original order quantity × submitted limit price before quote deferral. Matcher does not replace that basis with fill-slice or executable price. | Binance `MIN_NOTIONAL` / `NOTIONAL` use price × quantity; LIMIT has a submitted price. | **SAFE** for the generic minimum rule. |
| LIMIT maximum notional | `Instrument` has no max-notional field; paper has no exchange maximum-notional check. | `NOTIONAL.maxNotional` applies to LIMIT orders. `SymbolRules` supports it. | **GAP**; a paper order may pass the generic filter while exceeding Binance's max. |
| MARKET minimum notional | `Instrument.min_notional` is always applied when present, using paper executable ask (BUY) / bid (SELL) after configured slippage and tick rounding (`trading_execution.py:3848-3918`, `3659-3677`, `3964-3980`, `4164-4182`). | Binance applies the minimum to MARKET only when `MIN_NOTIONAL.applyToMarket` or `NOTIONAL.applyMinToMarket` is true; the reference is symbol reference price, otherwise VWAP for `avgPriceMins`, or last trade when the window is zero. | **APPROXIMATION**; generic paper minimum can false-reject when the venue flag is false, and its executable quote may differ from the venue's reference-price basis. |
| MARKET maximum notional | No max-notional field or check in the paper `Instrument` path. | `NOTIONAL.maxNotional` has its own `applyMaxToMarket` flag. | **GAP**; paper can accept notional above an enabled venue maximum. |
| `avgPriceMins` / reference | Paper does not obtain or retain Binance symbol reference price or VWAP windows; it checks its executable side quote after simulated costs. | Adapter first uses non-null symbol reference price; otherwise `avgPriceMins=0` uses last trade and `5` uses `/api/v3/avgPrice`; unsupported fallback windows and mismatched windows fail closed (`spot.py:562-661`). | **APPROXIMATION** in paper; **BLOCKED** for adapter fallback windows other than the supported cases. |
| MARKET_LOT_SIZE | Paper has only generic `min_quantity` and `quantity_increment`, used for MARKET and LIMIT; no independent MARKET bounds. | Adapter parses `MARKET_LOT_SIZE` into market-specific step/min/max and retains a presence bit (`spot.py:494-497`; `base.py:332-359`). | **APPROXIMATION**; a Binance-specific market quantity bound can differ. |
| Missing / unknown metadata | The paper path has no filter-completeness or source/provenance state: it cannot distinguish a generic minimum from a complete venue rule snapshot. | `spot.py:392-421` accepts any non-empty `filterType` and later ignores types not mapped by `get_symbol_rules`; a missing `filters` key defaults to `[]` (`spot.py:446-455`). Missing MARKET booleans default to `False` (`spot.py:482-493`); missing notional numbers become `None`. `avgPriceMins` itself is validated as a non-negative integer when its filter is present. | **GAP** for any claim of complete parity; malformed/incomplete or newly introduced applicable filter metadata is not universally rejected. |

### 3. Concrete adapter defect — separate follow-up

- `src/crypto_trader/exchanges/binance/spot.py:1405-1437` requests a MARKET notional reference only if at least one corresponding `apply*ToMarket` flag is true. For `NOTIONAL` with both flags false, `validation_price` is therefore `None`.
- `src/crypto_trader/exchanges/base.py:376-379` nevertheless returns `notional_reference_price_unavailable` whenever either min/max field is present, without first checking whether the field applies to this MARKET order. That is a false rejection on the actual adapter preflight path.
- `tests/test_binance_spot_adapter.py:1183-1273` covers the both-false flags but calls `validate_order(..., reference_price=Decimal("100"))` directly. The supplied price hides the production `None` path, so the test is insufficient.
- Follow-up [issue #425](https://github.com/NOMORE-M/crypto-ai-trader/issues/425) tracks the bounded W1 correction and the missing-reference regression. W1 did not change `SymbolRules` or adapter code during this read-only audit.

### 4. Existing regression map

- Paper market executable-price minimum: `tests/test_trading_execution.py:973-1016`; adverse SELL tick-rounding minimum: `1020-1067`.
- Paper LIMIT submitted-price semantics, including a marketable LIMIT whose fill price is below the minimum and partial fills below slice notional: `1070-1236`; invalid LIMIT BUY rejection before missing-ask deferral: `1578-1620`; valid missing-ask LIMIT deferral: `1624-1673`.
- Binance average-price fallback: `tests/test_binance_spot_adapter.py:669-713`; NOTIONAL flags and MARKET_LOT_SIZE parsing: `1183-1273`; `MIN_NOTIONAL.applyToMarket=true` fixtures: `1549-1553` and `1855-1859`.
- No `maximum_notional_exceeded` assertion, no real-preflight `reference_price=None` both-flags-false test, and no missing/unknown filter metadata regression were found in `tests/test_binance_spot_adapter.py`.

## Recommendation

1. Keep `Instrument.min_notional` explicitly generic; do not expand the shared W2-owned `Instrument` by adding a collection of Binance-specific scalar fields.
2. For now, classify paper validation as `generic_minimum_only` / exchange-filter fidelity unknown. Do not present a paper pass as proof of Binance Spot feasibility.
3. If exact exchange fidelity becomes a requirement, pass a separate immutable, timestamped filter snapshot (or the existing `SymbolRules` contract) into the paper execution boundary. It should preserve order-type applicability, min/max notionals, market quantity rules, reference-price policy/window and metadata provenance. Missing, stale or unrecognised applicable constraints should remain `unknown` / fail closed for parity claims rather than silently meaning 'no filter'.
4. W1's concrete `NOTIONAL` false-rejection fix is tracked separately in issue #425. The shared-contract design question is handed to W2 as H-W1-to-W2-015.

## Safety / limitations

Static source and synthetic-fixture review only. No live/authenticated execution, testnet, order placement, account or owner filter data, credentials, capture, archive/backfill, training, replay, OOS/economic evaluation or promotion. Issue #94 remains HOLD / NOT ACCEPTED; TOWNS remains hard-locked.

AUDIT VERDICT: APPROXIMATION WITH GAPS