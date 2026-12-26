# Q_t discrete-time competing-risk hazard sidecar

**Status:** synthetic calculation contract only. The hazard representation is a candidate research form, not a fitted model, not calibrated and not promoted. No historical Q_t result is available to assess predictive value.

## Decision

Use **cause-specific discrete-time hazards** as the primary representation for this isolated comparison:

`hT_j = P(first +5% target event in interval j | no earlier target or stop, X at the forecast landmark)`

`hS_j = P(first -6% stop event in interval j | no earlier target or stop, X at the forecast landmark)`

`h0_j = 1 - hT_j - hS_j`

Each interval requires `0 <= hT_j`, `0 <= hS_j`, and `hT_j + hS_j <= 1`. The residual `h0_j` is the conditional probability of neither absorbing event in that interval.

Starting from event-free survival `S_0 = 1`:

`CIF_T(k) = sum(j=1..k) S_(j-1) * hT_j`

`CIF_S(k) = sum(j=1..k) S_(j-1) * hS_j`

`S_k = S_(k-1) * h0_k`

The implementation checks `CIF_T(k) + CIF_S(k) + S_k = 1` after every prefix within a tight `1e-24` Decimal rounding tolerance. The tolerance prevents a valid long sequence of finite-precision Decimal multiplications from failing on sub-ulp accumulation error. A target/stop same-candle collision must be encoded as stop-first upstream: that interval contributes stop hazard only. The helper does not inspect candles or infer intrabar order.

Cause-specific hazards are the more faithful primary form here because stop is an absorbing event for the LONG entry opportunity: after the -6% stop occurs first, that path is no longer at risk of a later actionable +5% target. A subdistribution hazard is a legitimate alternative for direct target-incidence modeling, but it retains competing-event cases in a weighted risk set after the competitor occurs. That is not the operational at-risk state for this paper entry objective, so it is not the primary calculation here.

## Tau and full-horizon scores

For one forecast landmark and exact H/tau:

- Primary early score: `CIF_T(tau)`, computed only from complete future 5m intervals whose inclusive candle-close upper bound is no later than the tau deadline.
- Full-horizon target probability: `CIF_T(H)`.
- Stop-first probability: `CIF_S(H)`.
- Residual no-event probability: `S(H)`, but only when the full H interval path is complete.

A candle interval whose target-touch time straddles the tau deadline is not included in `CIF_T(tau)`. The sidecar reports the excluded boundary interval and its target hazard separately. If that hazard is non-zero, early-versus-late allocation is not identifiable from a single bar hazard, so conversion to the four-state aggregate is refused. Incomplete tau coverage and right-censored/incomplete full-H paths are flagged; partial-horizon survival is not relabelled as `no_event`.

The current four-state contract provides an aggregate distribution, not interval hazards. When all timing is identifiable and paths are complete, the aggregate bridge is:

- `early_target = CIF_T(tau)`
- `late_target = CIF_T(H) - CIF_T(tau)`
- `stop_first = CIF_S(H)`
- `no_event = S(H)`

Thus `P(early_target)` is already the aggregate target cumulative incidence by tau, and `P(early_target)+P(late_target)` is the full-H target incidence. The hazard representation adds a conditional time profile and a coherent event-free survival update; it does not create a different aggregate probability merely by changing notation.

Importantly, the four aggregate probabilities do **not** identify the interval hazards. The synthetic regressions construct two different interval-hazard sequences with the same four-state totals but different within-tau risk curves. Recovering interval hazards requires time-resolved cause-specific event labels/risk sets and a model that predicts them. The existing four-state forecast object alone cannot supply that information.

## Later Q rows and one-alert semantics

The physical Q episode has one fixed event-time origin. Each interval carries its absolute 5m interval index from that origin. A forecast on a later Q row starts at the next absolute interval index, not at interval 1 again. It is conditional on the observed fact that target and stop have not occurred before that landmark.

The conditional survival for a newly issued landmark forecast begins at one because the path is conditioned on event-free survival to that later landmark; the interval index and event age do not reset. Do not multiply overlapping forecast distributions from successive Q rows or treat them as independent observations. The evaluator's one-first-alert identity remains one warning per `(q_episode_id,H,tau_id)`; sequential alert persistence is a separate #454 comparison, not implemented here.

The helper accepts only Decimal hazards and timestamps. It has no feature/candle/covariate argument, preventing future-candle values from entering the calculation. Appending hazards after tau changes the full-H curve but must leave the earlier tau score unchanged.

## Synthetic calculation and comparison

Added `src/crypto_trader/q_t_competing_risk.py` and `tests/test_q_t_competing_risk.py`. Regressions cover:

- target-only and stop-only paths;
- survival weighting of later interval hazards;
- exact CIF mass conservation and hand-computed four-state bridge;
- two distinct hazard paths with identical four-state aggregate totals;
- tau-straddling interval exclusion and refusal to force boundary target mass into early or late;
- same-candle collision represented as stop-first by the upstream label contract;
- incomplete full-H coverage remaining censored;
- a later Q row retaining its absolute episode interval index;
- future-interval append invariance of the earlier tau score;
- invalid hazards, gaps, resets, timestamp boundaries and availability timing;
- a full 288-interval / 24-hour Decimal precision accumulation regression.

No hazard head is fitted, no hazard probability is estimated from the repository's admitted data, and no production or forecast schema integration is made. The sidecar proves only arithmetic and contract invariants.

## Model-form comparison, falsification and next evidence

A fair future comparison would require interval-specific target/stop first-event labels on the same physical Q episodes, exact H/tau, forecast availability and split assignments as the existing four-state baseline. Model fitting and calibration must use calibration-fit data only; validation is a one-shot audit and temporal/unseen-instrument test must remain sealed. Q rows within an episode are dependent: uncertainty and any weighting must be episode-clustered or otherwise dependence-aware, not based on treating each bar interval as an independent event.

Compare the same first-warning policy and family-level false-alert constraint, then report early-event recall, conservative lower-bound lead, EQ, actionable-entry recall, cost-complete coverage, calibration/prediction error for CIFs, and timing coverage. A hazard curve is not allowed to emit repeated alerts. Do not optimize row accuracy or the number of threshold crossings.

Falsify the hazard form if time-resolved hazards do not improve first-warning timing, recall or EQ at the same false-alert budget; if CIF calibration is worse; if no useful conditional update is available on later Q rows; or if gains depend on assigning ambiguous tau-boundary target mass to early outcomes.

**Current result: NOT EVALUABLE for predictive gain.** #347 still has zero admitted exact historical ordinary-crypto Q_t rows, so there is no market sample for fitting, calibration, comparison or OOS scoring. The recommendation is to retain this as a research-only calculation option, not to replace the existing four-state baseline or authorize model/threshold promotion.

## Literature and transfer limits

1. Lee, Feuer & Fine (2018), *On the analysis of discrete time competing risks data*, Biometrics 74(4), 1468–1481. Develops discrete-time cause-specific hazards and associated cumulative-incidence predictions for event times observed on a discrete grid. [DOI: 10.1111/biom.12881](https://doi.org/10.1111/biom.12881).
2. Heyard, Timsit & Held (2020), *Validation of discrete time-to-event prediction models in the presence of competing risks*, Biometrical Journal 62(3), 643–657. Discusses discrimination, calibration and prediction-error validation for discrete competing-risk predictions. [Open article](https://pmc.ncbi.nlm.nih.gov/articles/PMC7217187/).
3. Berger & Schmid (2021; issue year 2022), *Assessing the calibration of subdistribution hazard models in discrete time*, first published 16 July 2021, Canadian Journal of Statistics 50(2), 572–591. Describes calibration for discrete subdistribution hazards that directly relate to cumulative incidence, including weighted treatment of competing-event cases. [DOI: 10.1002/cjs.11633](https://doi.org/10.1002/cjs.11633).
4. Bień-Barkowska & Herrera (2026), *When to be discrete: The importance of time formulation in the modeling of extreme events in finance*, International Journal of Forecasting 42(1), 61–84. Studies discrete-time versus continuous-time formulation for financial extreme-loss modeling on discrete observations. [DOI: 10.1016/j.ijforecast.2025.06.001](https://doi.org/10.1016/j.ijforecast.2025.06.001).

These papers support the statistical framing and the importance of respecting discrete observation intervals. They do **not** establish predictive gain for this Binance Spot 5m +5%/-6% Q_t problem, do not establish this feature/label contract, and do not justify training or threshold selection without admitted data.
