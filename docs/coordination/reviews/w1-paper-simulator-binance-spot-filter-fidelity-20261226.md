# W1 follow-up audit — paper simulator versus Binance Spot filter fidelity

**Original audit:** [issue #422](https://github.com/NOMORE-M/crypto-ai-trader/issues/422), initially reviewed against main `d84e8837492e0cbf7c50adebb5e79685b52b6c92`.
**Updated source baseline:** main `9efacd552b9b94270d9d87bc69d5116052517080` (after W1 inference-review PR #424 and W2 design-only PR #438).
**Follow-up:** [issue #432](https://github.com/NOMORE-M/crypto-ai-trader/issues/432); adapter false-rejection correction [PR #428](https://github.com/NOMORE-M/crypto-ai-trader/pull/428).
**Scope:** read-only current-source and synthetic-regression inspection. No source/tests changed; W1 did not run Python tests, Ruff or mypy for this audit.
**Official contract:** [Binance Spot symbol filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md), sections `LOT_SIZE`, `MIN_NOTIONAL`, `NOTIONAL` and `MARKET_LOT_SIZE`.

## 1. Contract boundaries

- `src/crypto_trader/foundation.py:473-494` — shared `Instrument` contains only generic `min_quantity`, `min_notional`, `price_increment` and `quantity_increment`. It has no max notional, MARKET applicability flags, reference-price window, or independent MARKET_LOT_SIZE bounds.
- `src/crypto_trader/exchanges/base.py:145-177` — W1's frozen `SymbolRules` holds richer symbol rules: min/max notional, independent MARKET applicability booleans, `avgPriceMins` windows, separate MARKET lot step/min/max and other symbol/account limits.
- `src/crypto_trader/exchanges/binance/spot.py:423-560` — `get_symbol_rules()` projects recognised `exchangeInfo` filters into `SymbolRules`, preferring `NOTIONAL` when present and parsing `MARKET_LOT_SIZE`, applicability flags and reference windows. This projection is not a complete, timestamped evidence envelope: it does not retain payload hash, observation time, parser version or unknown-filter completeness.
- `src/crypto_trader/trading_execution.py:3656-3677, 3964-3980, 4163-4182` — paper entry, matching and pending-order refresh use the generic `Instrument.min_notional` and simulated executable price for MARKET orders. LIMIT uses the submitted limit price and original order quantity. The paper path does not consume Binance `SymbolRules`.

## 2. Behaviour matrix

| Filter / path | Paper simulator | Binance adapter / symbol-filter contract | Verdict |
|---|---|---|---|
| LIMIT minimum notional | Submission uses original order quantity × submitted limit price (`trading_execution.py:3657-3677`); matcher does not substitute fill-slice or executable price for this order-level check. | `SymbolRules` uses submitted `limit_price`; MARKET flags do not disable LIMIT bounds (`base.py:376-403`). | **SAFE for the generic minimum rule only.** This does not establish complete venue parity. |
| LIMIT maximum notional | Generic `Instrument` has no maximum-notional field; paper has no venue max-notional check. | `NOTIONAL.maxNotional` is represented and checked by `SymbolRules`. | **GAP.** A paper order may pass while above the venue maximum. |
| MARKET minimum notional | Where `Instrument.min_notional` is set, paper applies it using its simulated executable ask/bid after configured slippage and rounding (`trading_execution.py:3657-3677, 3964-3980, 4163-4182`). | Binance applies the min to MARKET only when `MIN_NOTIONAL.applyToMarket` or `NOTIONAL.applyMinToMarket` is true; its price basis is the applicable symbol reference/VWAP/last-trade basis. | **APPROXIMATION.** The generic paper minimum may reject where the venue flag is false, and its executable price basis can differ. This is a remaining paper-versus-venue difference, not the adapter defect described in §3. |
| MARKET maximum notional | No paper maximum-notional field or check is present in the generic Instrument path. | `NOTIONAL.maxNotional` has an independent `applyMaxToMarket` flag. | **GAP.** Paper can accept notional above an enabled venue maximum. |
| `avgPriceMins` / MARKET reference | Paper uses its executable quote after simulated costs; it does not obtain or persist Binance's symbol reference/VWAP basis. | Adapter first uses a non-null symbol reference price; fallback supports zero-minute last trade and five-minute `/api/v3/avgPrice`. Unsupported or mismatched windows fail closed (`spot.py:562-665`). | **APPROXIMATION** in paper. Adapter fallback capability is bounded; it is not evidence that paper uses venue reference semantics. |
| MARKET_LOT_SIZE | Paper has generic `min_quantity` / `quantity_increment` only; no independent market min/max/step. | Adapter parses separate market step/min/max and presence (`spot.py:494-497`; `base.py:325-359`). | **APPROXIMATION.** A market-specific venue bound can differ from the generic paper constraint. |
| Missing / unknown metadata | Paper has no filter snapshot completeness, source, observation-time or provenance state. | `spot.py:446-450` defaults a missing `filters` key to an empty list; the projection reads known filter types, while unknown types are not retained as a completeness verdict. Missing notional values become `None`; applicability defaults are supplied in `spot.py:482-493`. | **GAP for parity claims.** Missing or unrecognised rules cannot prove that no venue restriction exists. |

## 3. Concrete adapter false-rejection — RESOLVED by W1 PR #428

The original audit found that production preflight supplied `reference_price=None` when both NOTIONAL MARKET flags were false, while `SymbolRules` still demanded a reference whenever either notional amount existed. That adapter-specific false rejection is fixed:

- `src/crypto_trader/exchanges/binance/spot.py:1405-1419` — preflight obtains a MARKET notional reference only when the corresponding minimum or maximum bound exists **and** that bound's MARKET applicability flag is true. With both flags false, `market_notional_reference` and the MARKET validation price are `None`.
- `src/crypto_trader/exchanges/base.py:376-403` — `notional_check_applies` is true only if a configured min/max bound applies to the order type. For MARKET with both flags false, no notional-reference error is added. LIMIT continues to apply configured min/max bounds regardless of MARKET flags.
- `tests/test_binance_spot_adapter.py:1183-1277` — `test_binance_exchange_info_filters_preserve_market_notional_flags` parses a NOTIONAL fixture with both flags false, then validates the MARKET order using the exact production-preflight argument `reference_price=None` and expects no violations. The same test checks that an under-minimum LIMIT still fails using its submitted price.
- `tests/test_binance_spot_adapter.py:1280-1312` — min-only and max-only MARKET applicability each still require a reference when it is unavailable.
- `tests/test_binance_spot_adapter.py:1315-1342` — LIMIT minimum validation remains active when both MARKET flags are false; the source predicate also applies configured LIMIT maximum bounds independently of MARKET flags.

The regression exercises the parsed `SymbolRules` validator with the exact `None` reference passed by production preflight; it is not claimed as an end-to-end call through the full submit-order preflight. The earlier test gap (using a non-null reference that hid the production argument) is closed by the new `reference_price=None` assertion.

**Important distinction:** paper's generic `Instrument.min_notional` can still reject a MARKET order even when Binance's MARKET minimum flag is false. That is the explicit generic-paper-versus-venue **APPROXIMATION** in §2; PR #428 fixes the separate Binance adapter false rejection and does not make paper venue-equivalent.

## 4. Regression map

- Paper MARKET generic executable-price minimum and adverse SELL rounding: `tests/test_trading_execution.py:973-1067`.
- Paper LIMIT submitted-price minimum, including marketable LIMIT and partial fills: `tests/test_trading_execution.py:1070-1236`; missing-ask LIMIT BUY preflight/defer cases: `1578-1673`.
- Binance dynamic average-price fallback: `tests/test_binance_spot_adapter.py:669-713`.
- Binance NOTIONAL flags / MARKET_LOT_SIZE parse and no-reference regression: `tests/test_binance_spot_adapter.py:1183-1277`; min-only/max-only missing-reference and LIMIT-flag-independent regressions: `1280-1342`.
- This is source/test inspection only; no new tests were authored or run in the audit PR.

## 5. Shared-model design boundary

W1 retains H-W1-to-W2-015. W2 answered the design request in [PR #438](https://github.com/NOMORE-M/crypto-ai-trader/pull/438), merged as `737f93a9815e02537a2f7a5f48aa92e290e4c42a), with the design-only contract `docs/research/20261226-w2-434-paper-execution-filter-fidelity-contract.md`. The design keeps `Instrument` generic, proposes a separate immutable timestamped public symbol-filter evidence envelope around `SymbolRules`, separates generic paper-fill constraints from venue-filter fidelity, and defines unknown/missing/stale evidence as unknown for venue-equivalence claims without suppressing otherwise valid generic simulated fills.

W2 handoff [H-W2-to-W1-016](../handoffs/H-W2-to-W1-016-paper-filter-evidence-boundary.md) recommends a future split: W2-owned exchange-neutral evidence reference; W1-owned public filter capture, dynamic reference evidence, paper-boundary evaluation and persistence. This is **design only**. Neither PR #438 nor this W1 audit authorises that implementation. Do not add Binance-specific fields to W2-owned `foundation.Instrument`; any implementation requires a separate authorised issue and its own exact-head VM validation.

## Audit conclusion

- **SAFE:** LIMIT submitted-price minimum semantics, for the generic minimum only.
- **APPROXIMATION:** MARKET minimum applicability and reference basis; MARKET_LOT_SIZE; generic paper checks versus venue filters.
- **GAP:** LIMIT/MARKET maximum notional; unknown/missing filter completeness and persisted time-matched venue evidence.
- **RESOLVED:** Binance adapter false rejection for NOTIONAL with both MARKET applicability flags false, by W1 PR #428 and the targeted no-reference regression.

AUDIT VERDICT: APPROXIMATION WITH GAPS

## Safety / limitations

Read-only source and existing synthetic-test inspection. No live/authenticated exchange calls, order placement, testnet, owner/account filters, credentials, owner runtime/data, quote capture, archive/backfill, training, replay, OOS/economic evaluation or promotion. #94 remains HOLD / NOT ACCEPTED; TOWNS remains hard-locked.