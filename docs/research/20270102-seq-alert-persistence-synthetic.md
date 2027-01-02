# SEQALERT-454-SYNTHETIC — fixed synthetic falsification harness

**Status:** research-only falsification implementation; no production detector approval.  
**Issue:** #454; scope release comment 8298922621; research-lead approval comment 8299048988.  
**Base:** main `aff95a108ad910ef51e442644c6e594ff05356c7`.  
**Frozen policy contract:** `docs/contracts/qt_alert_family_policy.md`; design packet: `docs/research/w1_454_sequential_alert_stopping_rules.md`.

## Decision question

Does the predeclared two-of-three completed-eligible-bar rule suppress isolated score spikes, and what delay / missed one-bar event cost does it incur, versus the frozen single-bar first-crossing reference on the same synthetic Q episodes?

The task compares two policies only. It does not choose a winner, select an operating point or establish market performance.

## Frozen comparison

1. **Single-bar first crossing:** each enabled H/tau cell emits its first eligible completed bar with score greater than or equal to the fixed fixture threshold.
2. **Two-of-three persistence:** each cell waits for a complete window of three eligible completed 5-minute bars. It triggers on the current third bar only when at least two of those three scores meet the same threshold. Two available bars are not enough. The alert uses the actual availability time of the third bar; it is never backdated.

The score cutoff `0.80` and scores used by this utility are fixed synthetic fixtures only. They are not a production threshold, calibrated operating point or selected candidate. The seed `45420270102` only fixes the ordering of synthetic symbol labels in the dense/clustered cases; no Monte Carlo draw or probability estimate is performed.

## Physical Q episode and data-support handling

The synthetic utility enumerates the 28 frozen H/tau views. All cells for one physical episode share the same five-minute completed-bar sequence. Each physical `q_episode_id` is scanned once per policy, and the earliest actual family alert wins under the frozen cell priority tie-break. Further cell alerts are counted as suppressed duplicates, not separate events. Different physical Q IDs remain distinct even if they share a symbol or timestamp. A later episode can re-arm only through a new physical Q ID.

Bars are explicitly marked eligible, missing, stale, gap-invalid, incomplete or post-censor. An unavailable bar before a candidate trigger cannot be silently treated as a below-threshold score. If support is incomplete, the cell/episode is `NOT_EVALUABLE`; an alert found in another cell is retained as an observation but does not make the family result evaluable. A valid trigger ends the scan for that cell, so later bars cannot rewrite an already-issued alert.

Forecast availability must be nondecreasing in feature-bar order for this synthetic-v1 harness. Non-monotone availability is rejected at fixture construction rather than retrospectively reordered. The scanner consumes only Q ID, H/tau cell traces, scores and availability; outcome and target-touch metadata are used only after scanning to calculate recall, lead or false-alert classification.

## Budget and interpretation

The frozen family reference remains **B = 0.1 unique false physical `q_episode_id` episodes per complete eligible-cohort UTC day**. Every scenario supplies a complete 30-day UTC denominator, including zero-alert days. Reports include the false unique physical-episode numerator, denominator, rate where support is complete, per-cell diagnostic counts, duplicate alerts suppressed, early-event denominator/recall, missed and correct-but-late events, censored and NOT_EVALUABLE counts, conservative lead-time quantiles and paired detection delay.

The report always sets `budget_disposition=NOT_EVALUABLE_SYNTHETIC_ONLY`. A synthetic count/rate is not evidence that the real scan controls B. When any no-event physical episode is NOT_EVALUABLE, its false-alert point rate is also withheld; the observed numerator, full denominator and support status remain visible.

No uncertainty interval is calculated. The fixtures are explicit falsification cases, not a sampled model of market frequencies or cross-symbol dependence. No empirical false-alarm guarantee, ARL/PFA guarantee, entry EQ, executable fill coverage, after-cost return, profitability or market lift is claimed.

## Fixed scenario inventory

The utility emits 11 deterministic scenarios over 30 complete days:

1. **Isolated spike:** one threshold crossing followed by sub-threshold bars; persistence rejects it.
2. **Alternating noise:** `H,L,H,L,H`; two-of-three does trigger at the third bar. This is an explicit limitation, not a failed test.
3. **Persistent early evidence:** persistence triggers later than first crossing, but before the synthetic target lower bound.
4. **Genuine one-bar surge:** first crossing detects it; persistence misses it.
5. **Delayed forecast availability:** delay is measured from actual availability; triggers after the target lower bound are correct-but-late.
6. **Missing / stale / gap-invalid support:** incomplete support remains NOT_EVALUABLE, never zero-imputed.
7. **Censored episode:** post-censor bars cannot trigger; the episode is not reclassified as an ordinary false or early event.
8. **Valid new-episode re-arm:** separate Q IDs for the same synthetic symbol count as distinct physical episodes.
9. **Sparse one/few-symbol events:** three early episodes plus an isolated false episode.
10. **Dense common shock:** eight distinct symbols surge together; they remain eight physical episodes, not one timestamp-deduplicated event.
11. **Clustered no-event days:** fifteen no-event physical episodes cluster across three UTC days; the denominator remains all 30 complete days.

## Exclusions

CUSUM is excluded because its likelihood increment, null/reference distribution and boundary are not preregistered. E-process/e-detector is excluded because formal validity has not been established for overlapping H/tau cells, cross-symbol dependence, physical-episode family deduplication and this per-day budget. ARL/PFA results are not interchangeable with unique false physical episodes per complete UTC day.

No owner/local or market data, quote capture, archive/backfill, replay, training, calibration fitting, threshold selection, validation/test inspection, promotion, production alert/detector, feature/model/schema/label/decision/risk/trading changes, testnet or live activity are in scope.

**Disposition:** synthetic falsification only. #94 remains HOLD / NOT ACCEPTED and #347 admits no historical exact ordinary-crypto Q_t rows. Paper-only, training-disabled and live-disabled safeguards remain mandatory.
