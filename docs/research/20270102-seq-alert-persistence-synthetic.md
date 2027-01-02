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
2. **Two-of-three persistence:** each cell maintains a rolling window of up to the latest three eligible consecutive completed 5-minute bars. It triggers only when the window contains all three bars and at least two scores meet the same threshold. It triggers on that current third bar; two available bars are not enough. The alert uses the actual availability time of the third bar; it is never backdated.

The score cutoff `0.80` and scores used by this utility are fixed synthetic fixtures only. They are not a production threshold, calibrated operating point or selected candidate. The fixed seed `45420270102` makes the synthetic symbol-label ordering reproducible; the harness does not run Monte Carlo or estimate scenario probabilities.

## Physical Q episode and data-support handling

The synthetic utility enumerates the 28 frozen H/tau views. Each physical `q_episode_id` is scanned once per policy, and the earliest actual family alert wins under the frozen cell priority tie-break. Further cell alerts are counted as suppressed duplicates, not separate events. Different physical Q IDs remain distinct even if they share a symbol or timestamp. A later episode can re-arm only through a new physical Q ID.

Bars are explicitly marked eligible, missing, stale, gap-invalid, incomplete or post-censor. An unavailable bar clears the persistence window and cannot be treated as a below-threshold score. If support is incomplete, the cell/episode is `NOT_EVALUABLE`; an alert found in another cell is retained as an observation but does not make the family result evaluable. A valid trigger ends the scan for that cell, so later bars cannot rewrite an already-issued alert.

Forecast availability is checked in feature-bar order. A decreasing availability timestamp marks that cell `NOT_EVALUABLE`; the harness does not reorder bars or backdate alerts. The scanner consumes only Q ID, H/tau cell traces, scores and availability; outcome and target-touch metadata are used only after scanning to calculate recall, lead or false-alert classification.

## Budget and interpretation

The frozen family reference remains **B = 0.1 unique false physical `q_episode_id` episodes per complete eligible-cohort UTC day**. Every scenario supplies the full 21-day UTC scan denominator, including zero-alert days. Reports include false unique physical-episode counts, full denominator, point rate only where support is complete, false counts for every UTC day, per-cell diagnostic counts, duplicate alerts suppressed, early-event denominator/recall, missed and correct-but-late events, censored and NOT_EVALUABLE counts, conservative lead-time quantiles and paired detection delay.

The report always sets `budget_disposition=NOT_EVALUABLE_SYNTHETIC_ONLY`. A synthetic count/rate is not evidence that the real scan controls B. When any no-event physical episode is NOT_EVALUABLE, its false-alert point rate is withheld; the observed numerator, full denominator and support status remain visible.

No uncertainty interval is calculated. The fixtures are explicit falsification cases, not a sampled model of market frequencies or cross-symbol dependence. No empirical false-alarm guarantee, ARL/PFA guarantee, entry EQ, executable fill coverage, after-cost return, profitability or market lift is claimed.

## Fixed 14-scenario inventory

The utility emits 14 deterministic scenarios over 21 complete UTC scan days:

1. **Isolated spikes separated by two lows:** `H,L,L,H,L,L`; the first-crossing rule emits one family alert for the physical episode, while persistence rejects both isolated spikes.
2. **Alternating `H,L,H`:** two-of-three triggers at the third bar. This is an explicit limitation, not a failed test.
3. **Persistent early evidence:** persistence triggers later than first crossing, at the actual third-bar availability.
4. **Genuine one-bar surge:** first crossing detects it; persistence misses it.
5. **Delayed forecast availability:** delay is measured from actual availability; a persistence trigger after the target lower bound is correct-but-late.
6. **Missing forecast support.**
7. **Gap-invalid support.**
8. **Stale-score support.**
9. **Incomplete-bar support.** All four data-quality cases remain `NOT_EVALUABLE` rather than receiving fabricated zero scores.
10. **Tau-boundary-censored episode:** post-censor high scores cannot trigger.
11. **Valid new-episode re-arm:** separate Q IDs for the same synthetic symbol count as distinct physical episodes.
12. **Sparse versus dense cell crossing:** two physical Q episodes are represented, one with only one H/tau cell crossing and the other with all 28 views crossing. Each counts once at family level.
13. **Dense common shock across 28 instruments:** 28 distinct symbols remain 28 physical Q episodes, not one timestamp-deduplicated event.
14. **Weekly clustered no-event days:** 15 false physical episodes cluster across three five-day groups; the denominator remains all 21 complete days, including the six zero-event days.

## Exclusions

CUSUM is excluded because its likelihood increment, null/reference distribution and boundary are not preregistered. E-process/e-detector is excluded because formal validity has not been established for overlapping H/tau cells, cross-symbol dependence, physical-episode family deduplication and this per-day budget. ARL/PFA results are not interchangeable with unique false physical episodes per complete UTC day.

No owner/local or market data, quote capture, archive/backfill, replay, training, calibration fitting, threshold selection, validation/test inspection, promotion, production alert/detector, feature/model/schema/label/decision/risk/trading changes, testnet or live activity are in scope.

**Disposition:** synthetic falsification only. #94 remains HOLD / NOT ACCEPTED and #347 admits no historical exact ordinary-crypto Q_t rows. Paper-only, training-disabled and live-disabled safeguards remain mandatory.
