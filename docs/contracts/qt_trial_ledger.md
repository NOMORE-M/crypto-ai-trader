# Q_t research trial ledger and validation firewall — v1

**Status:** research-governance contract, version 1

**Owner:** Worker 2 (with W1-owned issue specifications indexed, not implemented)

**Issue:** [#484](https://github.com/NOMORE-M/crypto-ai-trader/issues/484)

**Implementation:** `src/crypto_trader/q_t_trial_ledger.py`

**Issue-spec index:** `docs/research/20261228-w2-q-t-trial-ledger.json`

## 1. Purpose and non-claims

This contract prevents the Q_t research program from searching an unrecorded number
of candidate formulas, reusing the same validation rows for repeated selection,
or opening temporal/unseen tests before the complete finalist is frozen. It
records a stable trial identity, candidate and parameterisation, frozen
data/split provenance, outcome disposition, dependence group and validation/test
exposure.

The helper is pure and immutable: each API call returns a new `TrialLedger`
value. It does not read market data, open a model, calculate candidate features,
fit a calibrator, select a threshold, persist to SQLite, validate external
attestations, or physically prevent an unrelated process from reading a holdout.
The caller must preserve and archive the returned ledger values and must invoke
the access transition before opening the relevant data. The issue-spec JSON is
versioned in Git; it is a backlog/specification index, not an executable
`TrialLedger` object or a durable external store.

A GitHub issue's creation timestamp does not prove that the exact current
issue-body revision existed at creation. Completed items imported from earlier
issues are therefore explicitly marked `RETROSPECTIVE_IMPORT`; this contract
does not claim the new API was used before those earlier experiments. New queued
items are recorded prospectively in the current versioned issue-spec index.
Actual execution still requires an executable registration with exact frozen
split/input identities.

No model was trained, no market calibration/threshold was fitted, and no
validation/test market rows were accessed by this implementation. Candidate
predictive performance remains NOT EVALUABLE where the repository has no
admitted historical cohort.

## 2. Registration before outcome inspection

A `TrialRegistration` fixes, under a stable unique `trial_id`:

- GitHub issue number/URL and W1/W2/shared ownership lane;
- candidate identity, parameterisation identity, trial kind and registration basis;
- preregistration timestamp and candidate formula/schema version;
- model form, exact feature set, declared horizon/tau scope and eligible physical-Q event population ID/fingerprint;
- label version and exact label-configuration fingerprint;
- primary metric, comparator IDs, intended subgroups, expected direction and falsification conditions;
- the lexicographic selection rule, frozen LONG entry gate and report-template identity;
- model artifact ID/version and training-data cutoff when a model exists;
- feature-transform fingerprint, calibration method, optional calibrator artifact and class-support-policy ID;
- all six split manifests and their row IDs, physical `q_episode_id` IDs, UTC dates, ISO weeks, time windows and point-in-time input fingerprints;
- dependence-group identity and whether the candidate is eligible to become a finalist.

An issue-spec entry is not sufficient to run a trial. Before an executable
registration is recorded, each partition needs a distinct immutable manifest ID,
timezone-aware start/end window and point-in-time input fingerprint. A scorecard
selection additionally requires non-empty row IDs, physical Q episode IDs,
complete UTC days and ISO weeks in every partition. Each identity is unique
across the six partitions. Empty or incomplete support remains NOT EVALUABLE and
cannot be selected or silently pooled.

The helper rejects a second registration with the same `trial_id`, rejects
cross-study rows, and rejects additions after any outcome or exposure has been
recorded. The complete candidate set must be registered before the first attempt
outcome is recorded. A changed formula, parameterisation, scaler, model, label
contract or selection policy is a new trial ID; duplicate and superseded
references must point to earlier registered trials.

`registration_fingerprint` hashes the complete immutable registration;
`trial_ledger_fingerprint` hashes registrations, outcomes and exposure state.
Both are integrity fingerprints, not proof that caller-supplied IDs or external
data are authentic. Registration records also freeze the exact H/tau cell pairs
and an eligible physical-Q population fingerprint, separately from the
human-readable population ID and broad scope description.

## 3. Frozen split protocol

The required ordered partitions are:

1. `train`: model weights and feature transforms only; identify the model artifact, version and training-data cutoff.
2. `probability_calibration_fit`: fit a declared probability calibrator only here, if a calibrator is used.
3. `threshold_fit`: choose the operating point/policy only from this later population using the already frozen model and calibrator.
4. `validation_audit`: audit the single frozen finalist once; it cannot fit the calibrator or revise the threshold.
5. `temporal_test`: sealed holdout.
6. `unseen_instrument_test`: separately sealed holdout.

This is the #494 contract. Do not rename a shared `calibration_fit` population
into two different roles. The legacy EWT-1 selector's default `calibration_fit`
remains a backwards-compatible path, but it is not the three-way calibration
protocol. A trial using calibrated probabilities must record the calibrator
method/artifact and distinct `probability_calibration_fit` and `threshold_fit`
manifest identities.

The model training cutoff must precede the probability-calibration population.
Partition windows are strictly chronological and non-overlapping. Row IDs, Q
episode IDs, UTC days and ISO weeks cannot occur in more than one partition.
Each partition carries its own point-in-time input fingerprint. The validation
comparison API additionally requires candidate trials to share the exact same
six partition manifests, row/event/date/week IDs, time windows, input
fingerprints, eligible event population, label contract, H/tau scope, primary
metric, family budget and selection rule. Different candidate features may be
compared only while using those same frozen inputs and paired physical episodes.

The split/manifest identity is caller-attested. The helper does not recompute a
Q episode hash, inspect source candles or cryptographically verify a model/data
archive. These responsibilities remain with the upstream provenance system and
its review.

## 4. Frozen family objective and entry constraint

The family false-alert budget is immutable:

[
B = 0.1
]

unique false physical `q_episode_id` values per complete eligible-cohort UTC
day. The helper rejects any registration that changes the rate unit or value.
Do not replace the union rate with the sum/average of per-cell rates or a count
of repeated channel crossings.

The predeclared ordering is:

1. satisfy the actual family-wide budget with a defensible uncertainty status; otherwise return NOT EVALUABLE or infeasible;
2. maximize distinct physical definitely-early Q-episode recall, using actual `forecast_available_at` and the conservative target-touch lower bound;
3. improve conservative lead and actionable-entry recall while preserving `EQ < 1/3` and the frozen all-in BUY entry-unit-cost cap;
4. compare after-cost outcomes only where fills, fees, rounding, cap and provenance are complete.

Unknown execution evidence is not a false prediction and is not an actionable
fill. Keep warning recall and actionable-entry recall separate. Row-level
accuracy is secondary to the event-level mission.

The current EWT/Fano family uncertainty bound remains PROVISIONAL. Arbitrary
dependence is NOT EVALUABLE. The #495 synthetic stress grid found scenario-
specific undercoverage despite a 95.04% pooled result; neither a large bootstrap
draw count nor this ledger turns that provisional bound into a formal guarantee.
Keep B=0.1/day unchanged and do not infer a deployment support floor from the
synthetic grid.

## 5. Outcomes, nulls and dependence

Each registered trial receives at most one immutable `TrialOutcome`. Its
caller-attested `evidence_origin` is `UNKNOWN`, `SYNTHETIC_FIXTURE` or
`MARKET`; this label is not external authentication. The scorecard integration
currently permits selection only from `SYNTHETIC_FIXTURE` outcomes, never from
market or unknown origin:

- `COMPLETED` or `RETAINED`;
- `NULL`, `REJECTED`, `FAILED` or `ABANDONED`;
- `DUPLICATE` or `SUPERSEDED` with explicit earlier-trial linkage;
- `SYNTHETIC_ONLY` or `NOT_EVALUABLE`.

The outcome binds a summary, evidence reference and, where available,
result-manifest and metric-summary fingerprints. Retrying after a
failed/abandoned attempt requires a separately registered trial ID and
parameterisation record; the previous attempt is never overwritten.

The summary reports registered trials, unique candidates, parameterisations,
attempted outcomes, unresolved registrations, every disposition count,
dependence-group counts, repeated-group counts, validation comparisons and
temporal/unseen access counts. It does not divide by trial count to manufacture
an effective sample size. Candidates can share labels, features, Q episodes,
time periods, source snapshots and overlapping horizons. Trials in a shared
dependence group are not assumed independent, even when parameterisation IDs
differ.

For paired comparisons, the exact same row IDs, physical Q IDs, split
dates/weeks and input fingerprints are required. Use episode-level paired
differences and dependence-aware uncertainty. Do not use row-level standard
errors or treat 28 overlapping cells as 28 independent replications.

## 6. Validation and holdout state machine

There are two valid validation paths.

**One finalist, one audit:** register the complete trial family and frozen
partitions; record all trial outcomes; call `freeze_finalist` with the selected
trial and fingerprints for the model policy, feature set, family policy,
threshold, entry gate and report template; then call `record_validation_audit`
exactly once for that finalist and the exact registered validation manifest.

**Validation used to compare candidates:** call `record_validation_comparison`
with at least two exactly paired candidates, each with a recorded `COMPLETED` or
`RETAINED` disposition. `NULL`, `REJECTED`, `FAILED`, `ABANDONED`,
`SYNTHETIC_ONLY`, `NOT_EVALUABLE`, `DUPLICATE` and `SUPERSEDED` outcomes remain
in the ledger and summary, but are ineligible for comparison; rejection occurs
before access, leaving validation `SEALED`. A valid comparison changes the
state to `CONSUMED_AS_DEVELOPMENT`. A later call cannot claim an untouched
one-shot validation audit. Freeze one finalist after the comparison, but
describe validation as development data, not as a final audit.

Temporal and unseen-instrument tests remain sealed until the finalist and all
policy/report fingerprints are frozen and validation has either been audited
once or explicitly consumed as development data. Each holdout partition can
be recorded as accessed once, using its exact frozen manifest. Do not revise the
model, features, threshold, entry gate or report after observing a test; a test
used for diagnosis is no longer untouched.

The API is an audit/state-transition helper, not a security boundary: callers
must not read validation/test data outside the recorded access protocol. The
source data and returned ledger state are not stored by this package.

## 7. Trial-spec registry and ordering

`docs/research/20261228-w2-q-t-trial-ledger.json` contains 21 issue-linked
specifications: four historical protocol imports (#479, #482, #494, #495), 16
queued candidate/method hypotheses, and one closed NOT_PLANNED specification-only
record (#516). The registry preserves the legacy W1/W2 issue lanes as
historical specification metadata. Current implementation ownership and serial
task assignment are defined by the live `ai/team` control plane; worker-1 is
the sole implementation worker.

W2's queued hypotheses include causal support/resistance and structure (#462),
median/weighted relative taker-flow and range expansion alternatives (#470),
snapshot/persistent top-of-book imbalance and ask-depletion diagnostics (#476),
UTC/New York local activity normalization (#477), same-venue BTC/peer lead-lag
context (#478), and downside-shock concentration (#481). A separate
specification-only record captures the training-only natural-prevalence
reference / fixed forecast-age diagnostic from #516, which is closed
NOT_PLANNED. W1-owned entries
include the dual warning/actionability scorecard (#487), buy-pressure/price-
response absorption (#486), sequential warning persistence (#454) and train-
only median/IQR scaling (#455). Their issue-level dependencies remain
authoritative; the registry does not reorder or unblock them.

#465 (verified TRAIN membership) and #467 (shared quote-snapshot
identity/capacity) are provenance prerequisites, not additional predictive
candidates. #487 is W1's scorecard/metric-contract owner. #454, #455 and #486
remain W1 work. No W1 source/test/coordination path is changed here.

## 8. References and interpretation limits

- Bailey and López de Prado (2014), “The Deflated Sharpe Ratio,” motivates recording search breadth and selection bias. Sharpe-specific formulas are not imported as a false-alert confidence procedure: https://doi.org/10.2139/ssrn.2460551
- Bailey et al. (2016), “The Probability of Backtest Overfitting,” motivates separation of selection and evaluation; it does not establish independence of our Q episodes: https://www.davidhbailey.com/dhbpapers/overfit-tools.pdf
- Aparicio and López de Prado (2018), “The Model Confidence Set and Backtest Overfitting,” motivates explicit trial-family accounting; it does not select a Q_t operating policy: https://doi.org/10.3233/AF-180231
- Hyndman and Athanasopoulos, *Forecasting: Principles and Practice*, 3rd ed., describes chronological rolling-origin validation rather than random-row folds: https://otexts.com/fpp3/tscv.html

These references motivate transparent trial accounting and separation of
selection from final evaluation. They are not imported as an inference
procedure or a substitute for the event-level dependence model.

## 9. Acceptance and boundaries

Synthetic tests cover stable IDs and fingerprints, immutable registration/
outcomes, exact population fingerprints and H/tau cells, fixed family B,
six-partition disjointness, paired manifests and input fingerprints, TRAIN-to-
calibrator chronology, all eight ineligible dispositions rejected without
consuming SEALED validation, validation consumption after eligible comparison,
single-finalist audit, frozen policy/report identity and sealed holdout access.

This is pure research-governance code/tests/docs only. No market
data, owner data/runtime/store/credentials, archive/backfill, public API calls,
model training, calibration fit, real-data threshold selection, replay,
OOS/economic evaluation, feature/schema promotion, testnet or live activity.
#347 continues to admit zero exact historical ordinary-crypto Q_t rows; all
empirical predictive results remain NOT EVALUABLE.
