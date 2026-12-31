# W1 #486 — buy-pressure / price-response absorption diagnostic

**Status:** synthetic formula contract only; no market comparison, candidate choice or feature/schema integration.
**Owner:** Worker 1. **Dependency:** #487 Stage 1; #484 remains the market-selection firewall.
**Primary hypothesis:** `buy_pressure_unrewarded` is the one preregistered diagnostic candidate. `buy_pressure_accepted` is its algebraic complement and a diagnostic interpretation only, not a second independent model input.

## Definition

For one completed feature candle and its exact prior close:

- `I_t = 2 * TBQV_t / QV_t - 1`
- `r_t = ln(close_t / close_(t-1))`
- `TR_t = max(high_t-low_t, abs(high_t-close_(t-1)), abs(low_t-close_(t-1)) )`
- `NTR_t = TR_t / close_(t-1)`

When all inputs and point-in-time provenance are valid and `NTR_t > 0`:

`response_fraction_t = clip(r_t / NTR_t, 0, 1)`

`buy_pressure_accepted_t = max(I_t, 0) * response_fraction_t`

`buy_pressure_unrewarded_t = max(I_t, 0) - buy_pressure_accepted_t`

The exact identity is `accepted_t + unrewarded_t = max(I_t,0)`. Both components are dimensionless and lie in [0,1]. The accepted component is diagnostic-only; the unrewarded component is the single primary research hypothesis.

## Interpretation and limits

High unrewarded pressure means positive taker-buy imbalance was not accompanied by a proportionate positive close-to-close response relative to the candle's own true range. This is a coarse flow/price-response disagreement that may be consistent with passive sell-side absorption or exhaustion. It may also reflect accumulation preceding a delayed upward move. The formula does not distinguish those mechanisms, reveal hidden liquidity, identify passive order placement/cancellations, estimate queue depth, measure VPIN or establish a bullish/bearish cause.

The construction uses completed-candle OHLC and taker-buy quote volume only. It is not order-flow toxicity or order-book imbalance. The cited high-frequency VPIN evidence is not replicated: the available input is not trade-level classified volume buckets.

## Domain, timing and missingness

- `QV_t` must be finite and strictly positive; `TBQV_t` must be finite and within [0,QV_t].
- OHLC and the exact previous close must be finite and strictly positive, with `low <= min(open,close) <= max(open,close) <= high`.
- The previous-close row must belong to the same instrument, have a distinct row ID from the current feature row, and have its candle closed and available no later than the feature candle open. The current candle must be completed before its availability timestamp, and feature availability must be no later than the feature-row as-of timestamp.
- `TR_t` is gap-aware: the two previous-close gap terms can dominate the candle high-low range.
- If `NTR_t=0`, return typed NOT_EVALUABLE; do not divide, substitute a floor or impute a response. Missing/non-finite OHLC, QV/TBQV, invalid volume domains, row identity mismatches, naive timestamps or a future/unavailable source similarly return NOT_EVALUABLE.
- For valid positive OHLC, true range is at least the positive close change, while `ln(1+x) < x`; hence the clipped response fraction is naturally below 1 for a valid positive close return. The upper clip is retained as a defensive formula guard, not evidence of a second state.
- No future candle is consumed. Appending later candles cannot alter the output for an already specified feature row.

## Synthetic falsification matrix

| Synthetic case | Expected disposition / invariant |
|---|---|
| Positive imbalance, flat close | accepted = 0; unrewarded = max(I,0) |
| Positive imbalance, positive close response near candle range | accepted increases; unrewarded decreases; exact complement identity holds |
| Positive imbalance, negative return | accepted = 0; unrewarded = max(I,0) |
| Zero or negative imbalance | both positive-pressure components = 0 |
| Gap where prior-close distance exceeds high-low range | TR uses the larger gap-aware term |
| Zero true range / NTR | NOT_EVALUABLE; no division or floor |
| Missing/invalid OHLC, QV<=0, TBQV<0 or TBQV>QV | NOT_EVALUABLE |
| Missing/naive timestamps, previous close after candle open, incomplete candle or future availability | NOT_EVALUABLE |
| Missing instrument/row identity or previous-close/current-row identity mismatch | NOT_EVALUABLE |
| Previous-close candle close after current candle open or availability | NOT_EVALUABLE |
| Future-candle append | existing feature-row result unchanged |

## Preregistered empirical falsification — blocked until #484 and data admission

The primary candidate is rejected if it is redundant with existing v2 taker imbalance, close-location, return_1, ATR/realised-volatility or #470 relative-flow context; is unavailable/late at the feature cutoff; or adds no subsequent definite-early target information after matching initial impulse, spread/liquidity and volatility at the identical family false-alert budget B=0.1. Reject it if any apparent gain only recognises an already-large move, if it worsens definite-early recall, actionable-entry recall, EQ, conservative lead or cost-complete coverage, or if benefit is confined to high-spread/thin-book states without matching support.

If #484 later authorises a trial, compare the primary unrewarded component against a no-interaction baseline on identical row IDs, physical Q episodes, exact H/tau, source availability and frozen splits. Retain the accepted complement as a diagnostic only. Do not compare across changed support or relabel censored outcomes.

## Literature and transfer limits

- Alexander, Heck, Kaeck & Riordan (2024), *Order Flow Impact and Price Formation in Centralized Crypto Exchanges*, https://doi.org/10.2139/ssrn.4867599 — limit-order activity contributes to price discovery in their Coinbase/Binance Bitcoin samples; not a 5m altcoin effect estimate.
- Alexander, Heck & Kaeck (2022), *Price Discovery in Bitcoin: The Role of Limit Orders*, https://doi.org/10.2139/ssrn.4150979 — asymmetric order-flow impact and book-state dependence in their sample; no direct Q_t inference.
- Silantyev (2019), *Order flow analysis of cryptocurrency markets*, https://doi.org/10.1007/s42521-019-00007-w — trade-flow imbalance results from a BitMEX perpetual sample; venue/instrument transfer is limited.
- Cont, Kukanov & Stoikov (2014), https://doi.org/10.1093/jjfinec/nbt003 — short-horizon OFI price impact depends on depth; not evidence of candle-level hidden liquidity.
- Kitvanitphasu et al. (2026), *Bitcoin wild moves: Evidence from order flow toxicity and price jumps*, https://doi.org/10.1016/j.ribaf.2025.103163 — one-minute volume-bucket VPIN in a high-frequency Bitcoin sample; not replicated by this formula.
- Andersen & Bondarenko (2014), https://doi.org/10.1016/j.jbankfin.2013.12.005 — VPIN construction/endogeneity concerns; underscores why no VPIN proxy is claimed.

**Disposition:** synthetic formula contract only. No Q_t schema/vector changes, new model inputs, threshold/calibration changes, production integration, market rows, model selection, training, test access or trading activity.
