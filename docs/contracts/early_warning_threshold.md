# Early-target threshold protocol — EWT-1

**Status:** frozen research contract; no cutoff is selected or promoted by this document.  
**Owner:** Worker 2. **Scope:** paper/synthetic evaluator research only.

## 1. Score and event identity

For each exact (H, tau_id), the early-warning score is the already-calibrated
four-state probability

\[
p_{\mathrm{early}} = P(\mathrm{early\_target}) .
\]

FourStateSurgeProbabilities remains a coherent four-state distribution:
early_target + late_target + stop_first + no_event = 1. The threshold helper
reads early_probability only. It must not substitute
any_surge_probability = early_target + late_target, a row label, or the
legacy full-horizon surge_probability.

The physical event key is (q_episode_id, H, tau_id). Adjacent or overlapping
Q_t rows are provenance for one physical episode, not independent positive
examples or false alerts. Event recall is distinct detected early-event
episodes divided by distinct eligible early-event episodes. Each H/tau variant
is evaluated and reported separately; no threshold, numerator, denominator,
confidence interval or event count is pooled across variants.

An episode is an early event for a given tau when at least one row is labelled
early_target and its target touch is within [outcome_start_at,
outcome_start_at + tau]. A late_target row must retain a target touch outside
tau; stop_first and no_event are not early positives. The row's outcome
window is anchored at feature_as_of + 1 ms. Its explicit feature_available_at
cannot precede feature_as_of, and forecast_available_at cannot precede
feature_available_at. Its canonical target time is the earliest
tau-qualified early_target touch upper bound. A warning
is credited only when the row's actual forecast_available_at is strictly
before that target time and the target is still within tau of that row's
outcome_start_at. An alert on an episode with no tau-qualified target is
one false early-alert episode when any row's threshold crossing is available
no later than its tau deadline. An early event warned after its target is a
miss, not an extra false alert.

forecast_available_at is the downstream availability timestamp already
validated by QTEarlyForecastObservation. Preserve feature_available_at and
forecast_available_at separately; do not infer either timestamp. Do not
backfill forecast_available_at from
ModelForecast.generated_at, feature_as_of, an inference-start time or a
future-candle boundary. generated_at remains forecast event-time metadata;
it is not a fallback for a missing availability observation. The lead-time
measure is canonical_target_time - first_warning_available_at and must be
strictly positive. The earliest valid warning is selected by actual
availability time, with feature time and row ID as deterministic tie-breaks.

## 2. Partitions and leakage controls

Use the existing chronological 70/15/15 row split and the existing
calibration_fit, validation_audit, temporal_test and
unseen_instrument_test labels. Apply an episode-atomic purge on top of the
row split: if any (q_episode_id, H, tau_id) appears in more than one
partition, remove that entire episode from every affected partition. A UTC
cohort day must also belong to one partition only. A day crossing a partition
boundary is not a complete day in either partition.

The candidate cutoff is selected only on the earlier calibration_fit
partition. validation_audit rows are supplied to the selector only for
partition/episode leakage checks; their scores and outcomes do not enter
candidate metrics or tie-breaking. Temporal and unseen-instrument rows are
reserved for leakage checks and later reporting only. No cutoff may be
selected, adjusted or replaced using validation-audit, temporal-test or
unseen-instrument results.

The helper accepts one H/tau variant per call and rejects mixed variants.
Caller-attested complete-day manifests for calibration, validation, temporal
test and unseen-instrument test must be pairwise disjoint; validation days
must be strictly later than calibration-fit days. Feature rows from different
partitions must also have disjoint UTC dates, including incomplete dates; a
complete-day manifest cannot overlap another partition's rows. All
threshold inputs must preserve the original Q episode, row, outcome and
availability identities. Do not reconstruct missing forecasts or complete
scan slots from adjacent rows. Rows whose feature timestamps fall on an
incomplete cohort day cannot supply alerts, labels or comparator events; an
episode whose first feature day is incomplete is excluded as a whole.

## 3. Frozen cutoff grid and objective

The predeclared candidate grid is Decimal values 0.01 through 1.00 in
increments of 0.01, excluding 0.70. Crossings are inclusive
(p_early >= cutoff). The value 0.70 is reserved exclusively for the
labelled legacy full-horizon comparator using any_surge_probability; it is
not an early-probability candidate and is not a default early cutoff.

For each H/tau independently, a cutoff is feasible only when its one-sided
95% upper uncertainty bound for false early-alert episodes per complete
eligible-cohort UTC day is no greater than the frozen budget

\[
B = 0.1\ \text{false early-alert episodes per complete cohort UTC day}.
\]

Among feasible cutoffs, maximize distinct Q-episode early-event recall.
Resolve equal-recall candidates lexicographically:

1. Lower median entry-low quality (EQ) is better, but apply this tie-break
   only when every tied candidate has complete EQ for all of its detected
   episodes.
2. Greater median lead time is better; this means earlier actual
   forecast_available_at relative to the canonical target.
3. Greater median after-cost net return is better, but only when every
   detected episode for every tied candidate has complete entry/exit costs.
   Never rank a partial-cost subset or treat missing cost as zero.
4. Lower point false-alert rate, then the higher cutoff as deterministic
   final tie-break.

If a tie-break metric is incomplete for any remaining tied candidate, skip
that metric for all candidates still tied and continue to the next criterion.
Signal/row accuracy, adjacent-row counts, precision, and naive-breakout
counts are diagnostics only; they cannot override the episode-recall and
false-alert-budget objective.

Return SELECTED with the frozen cutoff, NO_FEASIBLE_THRESHOLD when at
least one candidate is evaluable but none satisfies B, and NOT_EVALUABLE
when evidence support is insufficient. Never relax B or move selection to a
later partition to obtain a cutoff.

## 4. Complete-day support and uncertainty

A complete eligible-cohort UTC day contains the full expected 288 completed
5m feature scans for every declared eligible instrument. Q_t=0 scans count.
A missing scan slot makes that cohort-day incomplete. Absence of a model
forecast at a completed scan is not itself a scan gap. The denominator comes
from the complete scan ledger, independent of forecast presence. Count false
episodes only when their episode-start UTC day belongs to the applicable
complete-day set. An empty cohort or zero eligible days is unavailable, not
a zero false-alert rate.

The minimum support for either selection or audit is:

- 70 complete eligible-cohort UTC days;
- 10 fully complete Monday-to-Sunday UTC week clusters;
- 20 distinct early-event episodes represented in those full weeks; and
- at least 5 of those week clusters containing an eligible early event.

These are conservative protocol eligibility floors, not claims of statistical
power. Failure of any floor is NOT_EVALUABLE, not a pass based on zero
observations. Partial calendar weeks may contribute to descriptive point
rates, but not to the week-block bootstrap.

For uncertainty, keep every instrument, symbol and Q episode from a UTC day
inside that day cluster; do not resample rows or symbols independently. Form
contiguous Monday-to-Sunday blocks of seven such day clusters, preserving
within-day cross-symbol dependence and within-week dependence. Use 2,000
deterministic resamples of the full-week blocks with replacement. Report a
two-sided 95% percentile interval for episode recall and the 95th percentile
of the block-bootstrap false-alert rate. For the one-sided 95% false-alert
upper bound, take the greater of that bootstrap percentile and a small-sample
Garwood Poisson upper rate, using only complete seven-day blocks for both
bounds (partial weeks remain descriptive only). Inflate the latter's
full-week effective-day exposure by the observed weekly Fano factor when it
exceeds one; use the Wilson–Hilferty chi-square quantile approximation for
counts >=2. For 0 observed false alerts use the exact one-sided 95% upper
count 2.995732273553991; for 1 observed alert use 4.743864518390577.
Under the optimistic homogeneous-independent Poisson assumption, zero
alerts require 30 complete days to push the bound below B=0.1/day, while one
alert requires 47.5 days (48 whole days). Dependence, week blocks and
overdispersion can require more; these bare exposure calculations never
override the 70-day, 10-week and early-event support floors. This positive upper-bound
floor prevents an all-zero observed false-alert count from being interpreted
as certainty of a zero underlying rate. Events are clustered before
resampling; individual symbols, rows or adjacent alerts are never treated as
independent samples.

The day-clustered moving-week block method captures within-day cross-symbol
dependence and dependence across each consecutive seven-day block. It does
not prove independence between distant blocks. Any material dependence
beyond the seven-day block, unstable week coverage, or insufficient
clusters makes the confidence statement provisional or NOT_EVALUABLE; do not shorten the block or relax the support floors after
looking at outcomes. Report both the point false-alert rate and its upper
bound, recall and its interval, event counts, complete days/weeks, and
false-alert classes (late_target_only, stop_first, no_event).

## 5. Validation-audit report and comparators

After selection, apply the exact frozen cutoff once to the later
validation_audit partition. Report its event recall and 95% interval,
false-alert episode count, point false-alert rate and one-sided 95% upper
bound, complete-day/week counts, false-alert classes, and the selected
H/tau identity. A validation budget failure is an audit failure; it does not
authorize retuning. Temporal-test and unseen-instrument partitions remain
untouched until the protocol and cutoff are frozen.

Report the early-probability Brier score as a diagnostic on validation-audit
rows: calculate the row-level binary early-target Brier value only when the
forecast was actually available by the row's tau deadline (and strictly
before target for a positive row), average rows within each physical
Q episode, then weight each episode equally. State the row and episode
counts. This is a calibration diagnostic, not a second threshold objective
and not calibration fitting.

Also report two labelled descriptive comparators on the same eligible
episode/day population:

- **Legacy full-horizon 0.70:** threshold
  any_surge_probability = p(early_target) + p(late_target) at 0.70.
  It is not the early score, does not enter the cutoff grid and is not a
  fitted early-model cutoff.
- **Naive breakout:** the existing feature-close-above-base-high rule,
  counted once per physical Q episode and judged against the same strict
  pre-target/tau timing. It is a count/timing comparator only.

Neither comparator may set or relax the selected early-probability cutoff.
Keep per-H/tau reports separate.

## 6. Caller-attestation boundary

The pure helper validates the shape and internal consistency of supplied
partition IDs, calibration IDs, scan-ledger IDs, row IDs, score values,
timestamps and complete-day manifests. The returned provenance labels are
explicitly `CALLER_ATTESTED`: an identifier is not a signature, the helper
does not open or authenticate an upstream split manifest or calibration
artifact, and a supplied complete-day list does not independently prove that
all 288 five-minute scans for every eligible instrument exist. The caller
must retain and attest those source manifests outside this helper. The
selection freezes the exact validation row IDs, validation-day set and a
content fingerprint; the audit rejects changed or substituted validation
rows. This detects post-selection input drift, but it does not upgrade
caller attestations into independent provenance verification.

EQ tie-breaking accepts only typed entry evidence that identifies the exact
Q episode, H, tau and source row, and attests a fully filled, quantity-matched
entry with complete entry fees. Missing or incomplete EQ evidence disables
the EQ tie-break for all still-tied candidates. This is structural validation
of supplied evidence, not verification against a paper ledger or exchange.

The naive breakout comparator uses its supplied feature-close breakout
availability timestamp only when it is within that row's tau deadline and,
for an early event, strictly before the same canonical target time. It is
counted once per physical Q episode as an early detection or false alert.
A breakout at/after target is a miss for that event, not an early detection.

## 7. Implementation and evidence boundary

src/crypto_trader/early_warning_threshold.py is a pure research helper over
already-calibrated four-state probability observations and supplied complete
scan-day ledgers. The Q-episode event evaluator's primary alert and
false-alert budget use only early_probability; its execution-row fallback
uses the same score. No primary early cutoff is supplied by default. The
separately named legacy comparator retains any_surge_probability at the
existing full-horizon 0.70 setting. The existing row-level
evaluate_surge_universe() surge_probability/model_signal behaviour remains
unchanged. No model or calibration is fitted, and no production inference,
feature, schema version, training, decision, execution or promotion path is
changed.

Synthetic tests cover early-vs-any-surge scoring in both Q-episode evaluator
paths, threshold feasibility and no-feasible outcomes, exact zero/one-alert
Poisson exposure checks, deterministic tie order, insufficient
days/events, adjacent-row episode deduplication, cross-partition purging,
H/tau separation, actual availability before target, validation/test
isolation, complete-day and row-day partition manifests, chronological
calibration/validation exposure, attestation/input-drift checks, typed EQ
evidence and naive breakout timing. No market result is produced by this contract. #347 currently
admits zero exact historical ordinary-crypto Q_t rows. #94 remains OPEN /
NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED;
TOWNS runner hard-locked.
