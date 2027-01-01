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

An episode is an early event for a given tau when at least one row has a
target-touch interval whose upper bound is no later than
outcome_start_at + tau. The first completed 5m target-touch candle gives the
interval [candle.open_time, candle.close_time]; when candle.open is already
at/above the target barrier, both bounds equal candle.open_time. The legacy
target_touch_at value is retained only as the upper-bound alias. A row whose
interval straddles its tau deadline is EXCLUDED with
target_touch_time_overlaps_tau_boundary; it is neither early_target nor
late_target. If no row is definitely early and any possible target interval
straddles tau, the whole Q episode is censored for that H/tau, not a miss,
no_event or false alert. A definitely early row can establish an early event
even when another row in the same episode is censored. Stop-first remains
authoritative when target and stop occur in the same candle.

The outcome window is anchored at feature_as_of + 1 ms. Explicit
feature_available_at cannot precede feature_as_of, and
forecast_available_at cannot precede feature_available_at. For a row to
count as a warning, its target interval must be definitely within that row's
tau and the actual forecast_available_at must be strictly before the target
lower bound. Availability in [lower, upper) is AMBIGUOUS; availability at or
after the upper bound is LATE. An ambiguous or late warning earns no early
credit and is not converted into a false alert. The first warning is selected
by actual availability time, with feature time and row ID as deterministic
tie-breaks. Conservative lead is target_touch_lower_bound_at minus
forecast_available_at and must be strictly positive; upper-bound lead is
descriptive only. A definite early event without a credited warning is a
miss. An alert on an episode with no definite early event and no tau-boundary
censor is a false-alert episode when a threshold crossing is available no
later than its tau deadline.

forecast_available_at is the downstream availability timestamp already
validated by QTEarlyForecastObservation. Preserve feature_available_at and
forecast_available_at separately; do not infer either timestamp. Do not
backfill forecast_available_at from
ModelForecast.generated_at, feature_as_of, an inference-start time or a
future-candle boundary. generated_at remains forecast event-time metadata;
it is not a fallback for a missing availability observation. The conservative lead-time measure is
target_touch_lower_bound_at - first_warning_available_at and must be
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

For each H/tau independently, a cutoff passes the frozen screening rule only
when its one-sided 95% **provisional uncertainty diagnostic** for false
early-alert episodes per complete eligible-cohort UTC day is no greater than
the frozen budget. This is not an independently verified or universally
valid 95% confidence guarantee; all inputs remain CALLER_ATTESTED.

\[
B = 0.1\ \text{false early-alert episodes per complete cohort UTC day}.
\]

Among feasible cutoffs, maximize distinct Q-episode warning recall. Resolve
equal-warning-recall candidates lexicographically:

1. Greater actionable-entry recall is better. An actionable entry requires a
   credited definite early warning and a complete filled BUY whose actual
   fill is before the target lower bound, whose rounded fee-inclusive
   all-in unit value respects the persisted entry cap, and whose EQ is
   strictly below the frozen 1/3 limit.
2. Lower median EQ among complete fee-complete BUY entries that filled
   strictly before target and respected the persisted cap is better. Include
   complete fills with EQ >= 1/3 in this distribution; they are not actionable
   successes, but their higher EQ must remain visible. Skip this criterion if
   any tied candidate lacks complete entry evidence for every detected event.
3. Greater median conservative warning lead is better, measured from the
   target lower bound to actual forecast availability.
4. Greater median after-cost net return is better, but only when every
   detected episode for every tied candidate has complete entry/exit costs.
   Never rank a partial-cost subset or treat missing cost as zero.
5. Lower point false-alert rate, then the higher cutoff as deterministic
   final tie-break.

Warning recall remains independent of execution availability. A valid warning
with an unfilled, unavailable, late or otherwise non-actionable entry is still
a warning but is not an actionable entry and is not an additional false alert.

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
of the block-bootstrap false-alert rate. For the one-sided 95% false-alert upper-rate diagnostic, take the greater
of that bootstrap percentile and a small-sample Garwood Poisson upper rate,
using only complete seven-day blocks for both bounds (partial weeks remain
descriptive only). The weekly Fano factor is sample variance divided by mean
weekly false-alert count; when it exceeds one, **reduce** the Poisson
calculation's full-week effective-day exposure by dividing complete days by
that factor (equivalently, inflate the upper rate). Use the
Wilson–Hilferty chi-square quantile approximation for counts >=2. For 0 observed false alerts use the exact one-sided 95% upper
count 2.995732273553991; for 1 observed alert use 4.743864518390577.
The Garwood upper count is exact only under a homogeneous independent
Poisson count model. Estimating a weekly design effect from finite clusters
does not make the adjusted rate an exact 95% bound under arbitrary
overdispersion or dependence. The week-block bootstrap and Fano-adjusted
Poisson calculation are therefore **PROVISIONAL conservative diagnostics**,
not universal confidence guarantees. Threshold metrics expose
`uncertainty_status=PROVISIONAL` when the frozen support floors pass and
`uncertainty_status=NOT_EVALUABLE` when they fail; a budget flag or selected
cutoff is only a research screening result under this provisional method.
Under the optimistic homogeneous-independent Poisson assumption, zero
alerts require 30 complete days to push the bound below B=0.1/day, while one
alert requires 47.5 days (48 whole days). Dependence, week blocks and
overdispersion can require more; these bare exposure calculations never
override the 70-day, 10-week and early-event support floors. This positive
upper-rate floor prevents an all-zero observed false-alert count from being
interpreted as certainty of a zero underlying rate. Events are clustered
before resampling; individual symbols, rows or adjacent alerts are never
treated as independent samples.

The day-clustered moving-week block method captures within-day cross-symbol
dependence and dependence across each consecutive seven-day block, but it
does not prove independence between distant blocks. Any material dependence
beyond seven-day blocks or unstable week coverage keeps the uncertainty
diagnostic PROVISIONAL; insufficient support or an inadequate cluster count
sets `uncertainty_status=NOT_EVALUABLE`. Do not shorten the block or relax the
support floors after looking at outcomes. Report both the point false-alert rate and its upper
bound, recall and its interval, event counts, complete days/weeks, and
false-alert classes (late_target_only, stop_first, no_event).

## 5. Validation-audit report and comparators

After selection, apply the exact frozen cutoff once to the later
validation_audit partition. Report its event recall and 95% interval,
false-alert episode count, point false-alert rate and one-sided 95% upper
bound, complete-day/week counts, false-alert classes, and the selected
H/tau identity. Also report EARLY / AMBIGUOUS / LATE / MISSING timing
counts, tau-boundary-censored episode count and the target-touch interval-width
distribution; do not hide ambiguous or missing timing coverage. A validation
budget failure is an audit failure; it does not authorize retuning.
Temporal-test and unseen-instrument partitions remain untouched until the
protocol and cutoff are frozen.

Report the early-probability Brier score as a diagnostic on validation-audit
rows only when the label is not tau-boundary-censored and the forecast was
available by the row's tau deadline. A positive row additionally requires
forecast_available_at strictly before target_touch_lower_bound_at; forecasts
at/inside the touch interval are not positive successes. Average rows within
each physical Q episode, then weight episodes equally. State row and episode
counts. This is a diagnostic, not calibration fitting.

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

Any future sequential-persistence or CUSUM warning design must consume only
the same interval-aware observations: definite early credit requires actual
availability strictly before the target lower bound and the target upper
bound within that observation's tau. AMBIGUOUS / LATE / MISSING observations
cannot accrue early-warning credit; tau-boundary-censored episodes cannot be
recast as ordinary misses or false alerts. No sequential-persistence or
CUSUM warning path is implemented by this helper.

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

Entry-EQ reporting and actionability accept only typed entry evidence
identifying the exact Q episode, H, tau, source row and replay. It must attest
a complete quantity-matched BUY fill with complete entry fees and rounding
provenance, actual fill availability after forecast availability but strictly
before the target lower bound, and an all-in unit value within the persisted
cap. Include its EQ in the complete-entry distribution even when EQ >= 1/3;
such an entry is not actionable. Actionability is the subset with EQ < 1/3.
Missing, partial, ambiguous-time or cap-violating evidence is neither an
actionable entry nor complete EQ evidence. Warning recall remains separate.
This is structural caller-attested validation, not ledger verification.

The naive breakout comparator uses its actual supplied feature-close breakout
availability timestamp only when it is within that row's tau deadline and,
for an early event, strictly before the target lower bound with the target
upper bound still inside that row's tau. Availability inside the target-touch
interval is ambiguous; at/after the upper bound is late. It is counted once
per physical Q episode. Tau-boundary-censored episodes are not false alerts.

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
paths, target-open/inside/close timing certainty, exact tau-boundary censoring,
stop-first collisions, actionable-entry timing/cap/EQ requirements, threshold
feasibility, no-feasible outcomes, zero/one-alert exposure, tie order,
insufficient support, episode deduplication, partition purging, H/tau
separation, validation isolation, caller-attestation drift and naive-breakout
timing. No market result is produced by this contract. #347 currently
admits zero exact historical ordinary-crypto Q_t rows. #94 remains OPEN /
NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED;
TOWNS runner hard-locked.
