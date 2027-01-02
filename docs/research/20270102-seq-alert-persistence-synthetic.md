# SEQALERT-454-SYNTHETIC — fixed synthetic falsification matrix

**Status:** research-only implementation task; not production detector approval.  
**Issue:** #454; research-lead approval comment 8299048988; scope release 8298922621.  
**Base:** main `aff95a108ad910ef51e442644c6e594ff05356c7`.  
**Contract dependencies:** `docs/research/w1_454_sequential_alert_stopping_rules.md` and `docs/contracts/qt_alert_family_policy.md`.

## Decision question

Does the predeclared two-of-three completed-eligible-bar persistence rule reject isolated one-bar crossings, and what delay / missed-one-bar cost does it incur, when compared with the unchanged first-crossing reference on identical synthetic physical Q episodes?

This is a rule falsification check. It does not select a winner, set an operating point or establish market performance.

## Frozen policies

1. **First crossing:** for each of the frozen 28 H/tau cells, emit its first eligible completed-bar score satisfying the same caller-supplied frozen crossing threshold. The physical episode's family alert is the earliest actual alert availability across cells, with the existing fixed cell order as the deterministic tie-break.
2. **Two-of-three:** per cell, inspect the latest three consecutive eligible completed 5-minute bars. Trigger on the current third bar when at least two of the three scores meet the same threshold. Do not backdate to an earlier crossing. Use the actual availability time of the current bar (the latest availability in the window under the required monotone-availability condition).

No threshold grid, calibration, fitting, parameter search, policy selection or winner declaration occurs. The threshold is supplied as a fixed input and the fixture scores are placed just above or below it only to represent the crossing bits.

## Physical episode and support rules

Each synthetic physical episode carries exactly the 28 frozen `DEFAULT_CELL_PRIORITY` H/tau views and a shared completed-bar time grid. It is one exposure regardless of how many cells cross.

The family output contains at most one first alert per `q_episode_id`. A separate physical episode remains a separate exposure even when another instrument has the same timestamp. No re-arm is possible inside the same physical episode; re-arm is represented only by a new distinct Q ID.

Incomplete, stale, missing-forecast or gap-invalid support before a policy's first trigger is `NOT_EVALUABLE`, not a false/no-alert outcome. A missing or invalid slot is never treated as a below-threshold score. The comparison requires consecutive feature-bar indices at a 5-minute cadence and nondecreasing forecast availability. Out-of-order availability is conservatively `NOT_EVALUABLE`; the harness does not reorder or backdate it. Once a policy has actually triggered, later slots cannot rewrite that already-issued alert.

Target outcome and target-touch lower bound are used only after the alert decision to score definite-early, correct-but-late, false or censored results. They never affect trigger selection. Censored episodes are neither early successes nor false alerts.

## Frozen family budget and reporting

The only operational reference remains **B = 0.1 unique false physical `q_episode_id` episodes per complete eligible-cohort UTC scan day**. For each policy and scenario, report the false physical episode numerator, all complete days in the denominator (including zero-alert days), per-day counts, event recall where support is complete, correct-but-late alerts, missed early episodes, censored and NOT_EVALUABLE counts, duplicate cell alerts suppressed, and paired delay (median/p90) where both policies alert.

The harness marks its evidence scope `SYNTHETIC_ONLY` and its uncertainty status `NOT_ESTIMATED_FIXED_FIXTURE_MATRIX`. There is no Monte Carlo, no confidence interval and no probabilistic claim about how often a fixture occurs in a market. This is deliberate: the repository has not frozen a distribution over noise patterns, event frequencies or cross-symbol dependence; selecting one would add an arbitrary synthetic prior. The scenario matrix probes known logical failure modes rather than estimating a real-world rate. A synthetic point rate below B is not evidence that B is controlled in production.

## Fixed scenarios

The harness constructs a deterministic 14-scenario matrix over 21 explicit complete UTC scan days:

- isolated spikes separated by two sub-threshold bars (`H,L,L,H,L,L`);
- alternating `H,L,H,L`, which **does trigger** two-of-three at the third bar and is a known limitation, not a failed assertion;
- persistent early evidence, where persistence should trigger later but before the synthetic target lower bound;
- a genuine one-bar surge (`H,L,L`), which first crossing detects and two-of-three misses;
- delayed forecast availability, charging the actual availability delay and counting a persistence alert at/after the target lower bound as correct-but-late;
- missing forecast, gap-invalid, stale-score and incomplete-bar support;
- tau-boundary-censored outcome;
- two distinct consecutive physical Q episodes for one instrument, proving re-arm occurs only at a new Q ID;
- sparse one-cell versus dense 28-cell crossing, with family deduplication;
- 28 distinct instruments under a simultaneous dense common shock (28 physical episodes, not one timestamp-deduplicated event);
- weekly-clustered no-event days, with explicit per-day counts across three weeks.

## Interpretation limits

This comparison says only what the two fixed rules do on these declared fixtures. It does not show that persistence improves market precision, that any detector meets B under the real scan dependence, or that entries are actionable/profitable. Entry EQ, point-in-time quote completeness, execution cost, after-cost return and formal sequential guarantees are not estimable from this synthetic harness.

CUSUM is excluded because no likelihood increment, null/reference distribution or trigger boundary is preregistered. E-process/e-detector is excluded because formal validity has not been established for the overlapping 28-cell family, physical-episode deduplication, cross-symbol shocks and the repository's per-day budget. ARL/PFA theory is not interchangeable with false physical Q episodes per complete UTC day.

**Disposition:** synthetic falsification only. #94 remains HOLD / NOT ACCEPTED; #347 admits no historical exact ordinary-crypto Q_t rows. No market or owner data, quote capture, replay/backfill, training, calibration, threshold fitting, validation/test inspection, promotion, production detector, testnet or live activity is authorised by this note.
