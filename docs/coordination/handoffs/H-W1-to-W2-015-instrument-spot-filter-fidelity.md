# H-W1-to-W2-015 — Keep generic Instrument separate from Binance Spot filter fidelity

**From:** W1
**To:** W2
**Related:** W1 audit issue [#422](https://github.com/NOMORE-M/crypto-ai-trader/issues/422), review PR pending; W1 adapter follow-up [#425](https://github.com/NOMORE-M/crypto-ai-trader/issues/425).
**Status:** design handoff; no W2 code change requested by this audit.

## Exact source boundary

- `src/crypto_trader/foundation.py:474-494`: shared `Instrument` only exposes generic `min_quantity`, `min_notional`, `price_increment` and `quantity_increment`.
- `src/crypto_trader/trading_execution.py:3659-3677`, `3964-3980`, `4164-4182`: paper execution consumes only `Instrument.min_notional` for order-level minimums; MARKET checks use the simulated executable side price. Paper has no `NOTIONAL.maxNotional`, independent MARKET flags, `avgPriceMins` reference policy, or separate `MARKET_LOT_SIZE` bounds.
- `src/crypto_trader/exchanges/base.py:145-177` and `src/crypto_trader/exchanges/binance/spot.py:423-546`: W1's exchange adapter already models most of the richer filter contract in `SymbolRules`.

## Cause and impact

The paper path receives a generic `Instrument`, not the exchange adapter's current `SymbolRules` snapshot. It therefore cannot establish exact Binance Spot feasibility from `Instrument.min_notional` alone. MARKET min applicability, MARKET reference-price policy, maximum notional and separate market quantity bounds are not represented. Depending on the actual Binance filter, this can produce both false rejection and false acceptance relative to the venue while leaving internal paper accounting deterministic.

## Requested design decision

Do not add Binance-specific booleans/windows/maxima directly to `Instrument` as an ad-hoc field expansion. If paper-to-Binance filter parity is required, prefer a separate immutable, timestamped `SpotFilterSnapshot` / reuse of `SymbolRules` at the paper execution boundary, with explicit source and observed-at provenance. The snapshot must retain LIMIT versus MARKET applicability, min/max notional, `avgPriceMins` reference policy and MARKET_LOT_SIZE. If absent, stale or incomplete, mark parity `unknown` (or block only the claim of venue-equivalent feasibility); do not infer that an absent field means no exchange restriction.

If exact parity is not currently a requirement, keep `Instrument.min_notional` as a generic paper minimum and label its fidelity accordingly. This preserves the existing W2-owned shared model and legacy instruments.

## Reproduction / continue

An instrument with only `min_notional=10` can be paper-accepted at a LIMIT price/quantity while exceeding Binance `NOTIONAL.maxNotional`, because paper carries no maximum. A MARKET instrument can also be rejected by the generic minimum even when Binance has `applyToMarket=false`; alternatively, using the wrong reference price can disagree with a venue-enabled MARKET filter. Existing paper regressions cover the generic minimum semantics, not exact Binance parity. See the audit note for the full test matrix and lines.

No edits to `foundation.py`, `ai_prediction_decision.py`, `learning_application.py` or W2 tests were made. Paper/synthetic only; no live/testnet, order placement, owner data, credentials, capture, training, replay, OOS or promotion.