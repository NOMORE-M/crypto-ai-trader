# W1 #454 — sequential alert stopping-rule design

**Status:** design-only / synthetic falsification plan. No detector implementation, operating-point selection or market comparison is authorised.
**Owner:** Worker 1. **Dependencies:** #487 Stage 1 and #486 formula/synthetic stage; any parameter selection remains blocked until W2 #484's immutable trial ledger and split firewall are merged and integrated.

## 1. Research question and non-goals

Can a sequential stopping rule suppress isolated noisy spikes in the existing early-target evidence without delaying genuine quiet-base surges enough to lose the conservative lead window or actionable entry?

This is a comparison of **alert policies applied to the existing early-target evidence**, not new forecast signals. The model, labels, score, horizons, feature schema and production behavior stay frozen. The comparison is not authorised to increase the number of operational warnings. The frozen single-bar first-crossing policy is the reference; persistence and CUSUM are possible policy alternatives only. An e-process/e-detector is a conditional optional comparator, not a default recommendation.

## 2. Shared comparison unit and frozen budget

- Preserve the same completed feature-bar sequence, feature availability timestamps, calibrated `P(early_target | H,tau)`, target labels, target-touch intervals, source rows, physical `q_episode_id` population and exact split assignment for every policy.
- At most one trigger per `(q_episode_id,H,tau_id)` for cell-level attribution. The operational family union deduplicates across the 28 H/tau views to at most **one first warning per physical `q_episode_id`**. A cell is not an independent event or a new exposure.
- Keep the only operational false-alert budget unchanged: **B = 0.1 unique false physical `q_episode_id` episodes per complete eligible-cohort UTC day** across the frozen family. Calculate the numerator from the deduplicated physical episode union and the denominator from the same complete eligible-cohort days for every policy. Per-cell rates, nominal alpha and average run length (ARL) are secondary diagnostics, not substitutes for B.
- Exposure and uncertainty must be reported. Zero observed false alerts on a short or sparse window is not a pass; an uncertainty procedure that is not validated under the dependence structure is NOT_EVALUABLE.
- Keep `forecast_available_at` as the time the policy could actually act. Do not backdate a trigger to the first bar in a persistence window or to a latent onset. Target lower-bound lead is `target_touch_lower_bound_at - forecast_available_at`; no midpoint or imputed touch time.

## 3. Candidate stopping rules — definitions only

### A. Single-bar first crossing (reference)

For each eligible completed feature bar, apply the existing frozen threshold rule to the existing `P(early_target | H,tau)`. The stopping time is the first completed bar whose score satisfies the current frozen crossing condition and whose forecast is actually available. Emit no later duplicate for that physical Q episode. This is the reference policy; its threshold is not retuned here.

### B. Two-of-three persistence (synthetic comparator)

For each eligible completed feature bar `t`, inspect only the latest three **eligible completed** feature bars in the same frozen episode/cell sequence. Trigger at the actual availability of bar `t` when at least two of those three scores satisfy the same frozen single-bar crossing condition.

- The stopping time is the current bar `t` (the second qualifying observation as it arrives), not the earlier qualifying bar.
- Do not count an incomplete bar, missing forecast, stale score, gap-invalid observation or post-censor bar as a qualifying pass. The treatment of an unavailable slot is recorded as unavailable rather than silently filled with a false or zero score; if the three-bar support cannot be reconstructed, the policy result for that comparison is NOT_EVALUABLE.
- Never backdate the alert to the first qualifying bar. The second qualifying bar's actual `forecast_available_at` determines lead and entry-delay consequences.
- A single genuine one-bar breakout can be missed entirely. That miss is a required outcome, not a nuisance to be removed by changing the rule.

### C. One-sided CUSUM / likelihood accumulation (synthetic comparator)

Define a policy evidence increment `ell_t` for each eligible completed bar, such as the log-likelihood ratio between a frozen early-event evidence distribution and a frozen no-event reference distribution. A one-sided accumulation can be written:

`S_t = max(0, S_(t-1) + ell_t)`.

A trigger occurs at the first completed bar where `S_t` reaches a preregistered boundary `h`; stopping time and availability are those of that current bar. The null/reference distribution, likelihood increment, initial state, boundary, missing-bar behavior and reset policy must all be specified before any later authorised calibration-fit selection. This design note does not define empirical distributions, estimate `ell_t`, set `h`, or authorise parameter tuning.

### D. E-process / e-detector (conditional, not assumed valid)

Consider only if a future design can state a defensible filtration, null, conditional validity argument and monitoring process for the actual overlapping Q rows, rolling quiet bases, cross-symbol dependence and 28-cell family scan. Existing sequential theory does not automatically transfer to this dependent stream. Without that proof, record the e-process option as **NOT_TRANSFERABLE** for formal error guarantees and, at most, a synthetic heuristic comparator. Do not report a theorem-based false-alarm guarantee from an unmatched i.i.d. or Markov toy model.

## 4. Stopping, deduplication and re-arm contract

1. Each policy sees the same chronological completed-bar stream and the same point-in-time feature/forecast availability.
2. Within a cell, stop at the first trigger for that `(q_episode_id,H,tau_id)`; later crossings in the same episode/cell do not emit repeated alerts.
3. For the operational family result, union and deduplicate all cell triggers to one first alert for the physical `q_episode_id`. Preserve which cell first caused the family alert as attribution, not as a second episode.
4. Do not re-arm within the same physical Q episode. A reset, CUSUM restart, rolling-window restart or a later H/tau crossing cannot create another independent false-alert exposure.
5. Re-arm only when the frozen Q-episode definition establishes a **new distinct physical `q_episode_id`** with its own valid episode boundary and complete eligible exposure. The re-arm must not be inferred from a temporary score dip, a missing bar, a horizon switch, a tau switch or a reset of internal detector state.
6. If an episode ends through a frozen censoring / incomplete-horizon condition, do not re-arm it as a new complete episode. Retain its existing censored/NOT_EVALUABLE disposition.
7. No policy may use future target touch, later OHLC, future quote/fill or future episode state to decide whether it would have triggered.

## 5. Required comparative outcomes

For the same physical episode population and each exact H/tau diagnostic, report:

- trigger / no-trigger / NOT_EVALUABLE counts and support coverage;
- first trigger's actual `forecast_available_at`;
- detection delay relative to the reference, in completed 5-minute bars and elapsed time; report median and p90, including the delay distribution conditional on both policies triggering;
- definite-early warning recall on the full definite early-target physical-episode denominator, using strict forecast availability before target-touch lower bound;
- missed one-bar surge count/rate: genuine episodes where the reference triggers on one qualifying bar but persistence/CUSUM fails to trigger before the conservative lead window closes or the episode becomes censored;
- conservative lead distribution to target-touch lower bound;
- actionable-entry recall, warning-to-actionable conversion, EQ p50/p75/p90, cost-complete fill coverage and after-cost coverage, without imputing missing fills/costs;
- family false unique physical episodes per complete eligible UTC day and a dependence-aware upper uncertainty bound when validly supported.

Correct-but-late alerts must be counted explicitly: a persistence/CUSUM trigger that is later than the reference or arrives at/after the target lower bound cannot be described as an improvement merely because it removes false alerts. A method that improves a pointwise precision or ARL diagnostic while losing definite-early recall, lead, EQ or actionability is not accepted.

## 6. Synthetic falsification matrix

| Synthetic stream | Expected discriminator / falsification |
|---|---|
| One isolated high-score bar followed by sub-threshold bars | Single-bar triggers; two-of-three must reject. Record the persistence delay / missed-event cost if the high bar is a genuine one-bar surge. |
| Alternating high/low noise | Two-of-three should reject repeated isolated spikes; if it still triggers without two qualifying bars, the implementation is wrong. |
| Persistent rising evidence | Persistence/CUSUM may trigger; measure actual stopping bar and delay versus the first crossing. |
| Genuine one-bar surge followed by no signal | Persistence should be marked as a missed surge if it never triggers; it must not be rescued by retrospective backdating. |
| Repeated moderate increments | CUSUM may accumulate where no single bar crosses; ensure the null and increments are predeclared and no post-event state leaks backward. |
| Delayed inference / late `forecast_available_at` | Delay is charged at actual availability; trigger at/after target lower bound loses definite-early credit. |
| Missing bar, stale score, gap or incomplete candle | No fabricated pass/fail; unavailable support remains NOT_EVALUABLE or non-qualifying under the frozen rule. |
| Tau overlap or incomplete horizon | Retain existing censoring disposition; no new trigger exposure or re-arm. |
| New physical episode after a valid frozen boundary | One new episode may re-arm; adjacent rows or a detector reset within the same `q_episode_id` may not. |
| Clustered no-event episodes / common-symbol shock | Family false-alert union and uncertainty must reflect dependence; per-cell independence or 28-fold alert counting falsifies the comparison. |
| Sparse event affecting one/few instruments vs dense common shock | Exercise both stream structures; do not assume a dense or sparse alternative is universally better. |

## 7. Stage gates and falsification

**Before #484:** research/design and deterministic synthetic comparisons only. No threshold fitting, model recalibration, candidate selection, market outcomes, validation audit or test reading. This note does not nominate a selected detector or operating point.

**After #484:** any later separately authorised parameter choice must use calibration_fit only; validation_audit is one-shot with the frozen rule; temporal/unseen-instrument test stays sealed. A new implementation requires its own PR/task scope and exact owner validation; no implementation is authorised by this design note.

Reject persistence/CUSUM as an improvement if it only suppresses false alerts by delaying warnings until the lower-third entry opportunity or target-touch lower bound has passed; misses genuine one-bar surges without a compensating mission-level benefit at the same B=0.1 budget; reduces actionable-entry recall or cost-complete coverage; worsens EQ or conservative lead; or relies on a per-cell false-alarm/ARL claim that does not control the deduplicated physical-episode/day budget. If uncertainty or matched support cannot establish the comparison, mark NOT_EVALUABLE.

## 8. Literature and transfer limits

- Achenchabe et al. (2023), early classification and accuracy/earliness trade-off, PMLR: https://proceedings.mlr.press/v189/achenchabe23a.html
- Shin, Ramdas & Rinaldo (2024), e-detectors and sequential false-alarm/delay theory under stated conditions: https://doi.org/10.51387/23-NEJSDS51
- CUSUM/change-detection method reference: https://doi.org/10.1080/07474946.2023.2276170
- Saha & Ramdas (2026), non-partitioned e-detectors: https://arxiv.org/abs/2607.28322
- Martin, Satterthwaite & Barnett (2026), simulation-calibrated sequential family-wise false positives under dependent repeated testing: https://arxiv.org/abs/2607.15423
- Jankovic, Fischer & Brannath (2026), online FWER under dependent test statistics: https://doi.org/10.1177/09622802261461776
- Dandapanthula & Ramdas (2025), multi-stream sequential detection and error-over-patience: https://arxiv.org/abs/2501.04130
- Halme & Koivunen (2026), multi-stream quickest detection and sparse/dense dependence structure: https://doi.org/10.3390/e28050566
- Shekhar & Ramdas (2024), sequential change detection / average run length under the stated construction: https://proceedings.mlr.press/v235/shekh ar24a.html

ARL is expected stopping time under a particular null stream, not the same quantity as B=0.1 unique false physical Q episodes per complete eligible day. None of the listed results automatically guarantees control for overlapping Q rows, cross-symbol shocks, rolling baselines, overlapping H/tau cells and our family deduplication. Without a matching filtration and dependence-valid proof, label formal guarantees **NOT_TRANSFERABLE**.

**Disposition:** design-only packet. No model/threshold/feature/schema/label/evaluator/production change; no market data, validation/test, training, replay, promotion, testnet or live activity.
