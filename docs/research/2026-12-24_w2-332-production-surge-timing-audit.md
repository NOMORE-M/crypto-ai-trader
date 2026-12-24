# W2-332 — production surge target timing audit

**Audit baseline:** `main` at `3cb38fb5cce3c1888cc64a1c47544b6d69be018a` (24 December 2026, Sydney; includes W1 PR #341 paper BUY cap enforcement).  
**Scope:** source, contract and synthetic-test inspection only. No label, feature, model, decision, evaluator or execution code was changed. No training, backfill, owner-store access, archive scan, replay or market-data evaluation was performed.

## Finding

The production `surge_probability` is calibrated to predict **whether a +5% upward target is reached at any time in the requested forecast horizon before the configured initial stop is reached**. It is not a probability that the surge occurs in the first third, immediately, or early enough to guarantee an entry near the quiet-base low.

The first-third timing concept exists separately as `OutcomeLabel.is_early_surge` and in a non-deployable research classifier. The production forecast and decision path do not contain or consume an early-surge probability or time-to-event forecast. This distinction is explicit in source and confirmed by the existing synthetic late-hit test.

## 1. Source facts — production event and time anchor

### Label construction

- `src/crypto_trader/learning_application.py:216-240` defines `OutcomeLabel`, including the binary `is_surge` and optional `time_to_surge_seconds`. The label documentation describes a future high crossing the configured surge threshold from entry.
- The default threshold is `_DEFAULT_SURGE_THRESHOLD = Decimal("0.05")` at `learning_application.py:98-101`. `HistoricalOutcomeLabeler` defaults to a 6% initial stop, 5% trailing activation and 2% trailing distance at `:305-345`; runtime construction supplies the configured stop fraction at `:8849`. The label-configuration fingerprint records surge-label version 5, the target, stop, trailing parameters and next-completed-candle-open entry policy at `:357-380`.
- The binary-event timing check is `_time_to_surge_before_stop()` at `:501-522`. It sets the target to `entry_price * (1 + surge_excursion_threshold)` and the stop to `entry_price * (1 - surge_stop_loss_fraction)`. It scans future candles in order. A candle open or low at/below the stop is resolved first and ends the event as unsuccessful; otherwise a high at/above target is a success. Therefore a same-candle OHLC stop/target collision is conservatively stop-first.
- `_label_validated()` at `:578-700` anchors the feature row to a stored candle whose `close_time` equals `features.as_of` and whose close equals `features.latest_close` (`:585-594`). It requires complete, continuous forward candles ending exactly at `features.as_of + horizon`, validates candle quality and corporate-action eligibility (`:596-654`), and sets the entry proxy to the **first future candle open** (`:655-660`). It then calls the timing check and sets `is_surge = (time_to_surge_seconds is not None)` (`:668-700`).
- The returned `time_to_surge_seconds` is a candle-resolution upper bound: the close time of the first target-touch candle minus the first future candle's open time (`:512-521`). It is not the intrabar target-touch timestamp. A target touched early within a candle can consequently have a recorded time close to that candle's full duration.

Thus, the production binary label is a +5% event from the **next-candle-open entry proxy**, before the configured stop, at any point through the full requested horizon. It is not measured from the quiet-base low, and it has no first-third constraint.

### Timing label and research-only classifier

- `OutcomeLabel.is_early_surge` at `learning_application.py:274-287` is true only when `is_surge` is already true and the candle-resolution time bound is no greater than one third of `horizon.duration`. Its docstring explicitly describes it as research-only.
- `LinearModelTrainer.train_candidate()` builds the production binary target from `example.outcome.is_surge` at `:2078-2208`. It fits the surge weights from those full-horizon labels (`:2194-2208`), then calibrates the same target on an earlier, purged portion of validation data and audits calibration on later validation rows (`:2221-2268`, `:2333-2389`). The model's inference path applies the fitted surge temperature and returns `surge_probability` at `:1943-1978`. It does not emit `is_early_surge`, an early probability, or a time-to-surge distribution.
- The separate `train_early_surge_research()` method at `:2457-2470` explicitly says it is non-deployable, returns metrics only and creates no artifact, registry candidate or production-inference probability. It uses `is_early_surge` labels for its training, validation calibration and held-out diagnostic calculations at `:2577-2685`. The experiment runner invokes it as separate `early_surge_*` experiments at `:4368-4408`.
- `ForecastEvaluationMetrics.evaluate()` at `:1076-1305` calculates Brier score, log loss, precision, recall and the 0.70 classifier counts against `outcome.is_surge` (`:1127-1143`, `:1182-1205`). It separately counts early outcomes and time-to-surge values (`:1129-1134`), and reports early counts/fraction and median timing (`:1291-1304`). `strategy_early_surge_count` is the number of already-selected full-horizon model signals whose outcomes happen to be early (`:1182-1186`); it is not the output of an early-surge production classifier.
- The research-only `surge_evaluation.py` follows the same separation: the event is +5% before the fixed stop anywhere in the future horizon (`:317-330`); `_replay_surge_outcome()` derives a separate first-third flag from the target candle close (`:475-495`); and `_build_observation()` sets `model_signal` only from calibration plus the probability threshold, while storing `actual_surge` and `early_surge` independently (`:568-620`).

## 2. Source facts — production decision and execution eligibility

- The configured production horizon defaults are 15m, 30m, 1h, 4h, 8h, 12h, 18h and 24h (`learning_application.py:103-113`; research evaluator constants in `surge_evaluation.py:34-43`). Training creates separate per-horizon label groups and runs overlap purging for each horizon in `learning_application.py:7955-8015`.
- The decision policy's default probability threshold is 0.70 (`ai_prediction_decision.py:287-299`). `TradeDecisionEngine.decide()` tests the calibrated forecast's `surge_probability` against that threshold at `:357-434`; it also requires available cost, expected return greater than required costs, LONG support and quiet-base context. There is no early-probability or time-to-event input in this method.
- The production lower-third entry eligibility guard is separate from the forecast target. For a valid decision, it requires the completed feature close to be no greater than `L * (1 + 0.05 / 3)`, where `L` is the quiet-base low supplied outside `PredictionFeatures` (`ai_prediction_decision.py:378-415`, `:461-502`). The twelve-candle, contiguous 5m quiet-base low is decision-only metadata and is removed from the model feature object (`:80-82`, `:145-205`). This guard says the feature close has not moved too far from the base; it does **not** make the model's probability an early-event probability.
- The feature timestamp is the completed latest candle close: `MarketFeatureEngine.calculate()` sets `as_of=latest.close_time` at `market_intelligence.py:3680-4050`, and rejects market observations later than that cutoff at `:3714-3736`. The forecast/decision module also rejects a training-data cutoff that is not strictly earlier than the feature timestamp (`ai_prediction_decision.py:461-502`).
- PR #338 merged the policy-v3 all-in unit-cost cap from eligible LONG decisions to model-generated BUY requests on `99f2758300325f13455979d3a2521593cd53901b`. W1 PR #341 completed the paper matcher implementation on current main `3cb38fb5cce3c1888cc64a1c47544b6d69be018a`; issue #331 is closed. The cap remains a price constraint, not a timing forecast.
- Current `trading_execution.py` adds nullable Decimal-text persistence and restore (`:1023`, `:1147-1174`, `:1226-1228`, `:1278-1301`), compares the cap in idempotency equality (`:832-843`), and uses `_maximum_entry_unit_cost_rejection_reason()` (`:3405-3431`) before capped BUY mark/fill paths. It requires the matching fresh positive ask, applies one slippage, rounds upward to the tick when present, adds one quote fee, and fails closed over cap. The per-slice matcher gate is at `:3504`; open-order resume rechecks and preserves the cap at `:3665-3690`.
- Synthetic execution regressions in `tests/test_trading_execution.py:478-806` cover exact/over boundaries, no-mutation rejection, missing ask without last-price fallback, stale/future/mismatched quotes, partial fill then breach, restart/idempotency and reduce-only SELL exemption. Legacy cap-less rows migrate to NULL at `:1350-1390`.
- W1 issue #331 records owner no-merge validation for main `99f2758300325f13455979d3a2521593cd53901b` and branch head `53a4433c4baec72bbbd5309872d934b921920388`, with `ALL_BRANCHES=PASS`; no suite totals were supplied. This is paper-simulator protection only, not evidence of exchange fills or live execution.

## 3. Splits, calibration and leakage boundaries

- `TemporalDatasetSplitter.purge_overlapping_outcomes()` at `learning_application.py:732-788` groups by exchange/market/product/symbol provenance and timeframe, orders examples by feature time and removes rows whose forward outcome overlaps the preceding retained outcome for that instrument/timeframe.
- `split()` at `:790-938` uses chronological 70% training / 15% validation / remainder test defaults, can hold out instruments deterministically, and retains held-out instruments only in the test pool. Current `TrainingConfig` defaults to a 20% instrument holdout and a 0-second *additional* embargo (`:4697-4703`; environment parsing at `:4858-4875`). Even with zero additional embargo, training and validation rows must have their outcome end strictly before the following partition boundary (`:904-915`).
- The scheduled training path purges overlapping outcomes per horizon before calling the chronological/instrument splitter (`:7977-8015`). Candidate training checks that the latest validation outcome ends before the first test feature timestamp (`:2117-2124`). Feature normalization is fitted using training rows only (`:2172-2195`); surge calibration is fitted on the earlier purged validation subset and assessed on later validation rows, with no test rows used to choose the temperature (`:2221-2268`).
- The target is future-only with respect to the feature cutoff: the labeler uses candles strictly after the anchor candle, and the model inference module checks the training-data cutoff against the feature timestamp. The source protections do not establish complete point-in-time quote availability, executable fill realism or complete corporate-action coverage; issue #94 remains the owner-data gate.
- The configured zero additional embargo is worth keeping visible in reports. The strict outcome-end boundary and per-instrument overlap purge are meaningful protections, but they are not the same thing as a positive time embargo. A future timing target must be purged using its own declared information-finalization interval, while the full-horizon target must retain its full outcome interval.

## 4. Consequences for early-entry claims

1. A calibrated `surge_probability >= 0.70` supports the statement “the model predicts the full-horizon +5%-before-stop event.” It does not support “the model predicts an imminent/first-third surge.”
2. A late full-horizon event remains a positive production label. The synthetic regression `test_surge_reached_late_in_horizon_is_not_an_early_surge` explicitly asserts `is_surge=True` and `is_early_surge=False` (`tests/test_learning_application.py:488-504`). This is the clearest boundary proof.
3. The current probability's calibration and precision/recall are about any-horizon events. They cannot be reused as early-event calibration or early-event precision. The early metrics are descriptive slices of the selected full-horizon signals, not proof of a separately learned timing signal.
4. The lower-third close guard can reject already-late feature candles, improving eligibility discipline, but it does not estimate the remaining time-to-target. W1 PR #341 now checks the all-in unit debit at each capped simulated BUY slice against the fresh ask and fee-inclusive cap, including after partial-fill restart. This closes the identified paper-matcher gap; it does not make the model probability an early-event forecast or establish real-exchange fill realism.
5. Entry-low quality (EQ), lead time and false alarms should be evaluated for the signal population, with an explicit early-event outcome alongside the any-horizon outcome. Report distributions and calibration separately; no such new held-out results are produced by this source audit.

## 5. Design recommendation — no implementation in this task

Keep the current full-horizon target as a named benchmark; do not silently redefine `is_surge` or reuse its calibration for timing.

For a future design review, define a second, explicit early-event target with the **same entry anchor, target, stop-first rule and candle-resolution convention**, but positive only when the target-touch upper bound is within the first third of the configured horizon. It is logically a subset of the any-horizon target. The model contract should represent and calibrate the two probabilities distinctly, with an invariant that the early-event probability cannot exceed the any-event probability; decision thresholds must be selected on validation data and evaluated on untouched test/unseen-instrument data. Alternatively, a discrete-time hazard/time-to-event model could represent the timing distribution, but it must distinguish a stop-before-target competing event from a horizon-censored no-hit outcome rather than collapsing both into a single `None`.

Keep this target independent of execution eligibility. The early forecast answers “how likely is the event within the early window?”; the quiet-base / late-entry guard and actual all-in fill cap answer “is the current price still eligible?” A future decision policy may require both only after a separate design review and out-of-sample validation.

If approved later, version the new label definition/fingerprint (the present surge label is v5), the model-artifact/forecast contract (currently schema v2), and the evaluator metrics. Bump decision-policy version only if a new timing probability changes a production decision. Preserve existing v5/full-horizon labels, schema-v1/v2 registry compatibility and existing decision readers; never reinterpret old probabilities as early probabilities. This is a recommendation, not an approved change.

## 6. Synthetic acceptance cases for a future implementation

- A target touched in the first future candle: full-horizon positive and early positive, with the recorded target-candle-close upper bound shown.
- Target first touched strictly before one third of the horizon: both targets positive.
- Target first touched exactly at one third: test the documented inclusive boundary (`<= H/3`).
- Target first touched after one third but before horizon expiry, with no earlier stop: any-horizon positive, early negative.
- Stop touched before target, or both stop and target touched in one OHLC candle: negative under the existing stop-first rule.
- No target before horizon expiry: any-horizon negative; incomplete/gapped/misaligned forward history: ineligible, not a negative label.
- Feature close passes the base guard but next-candle ask gaps above the all-in cap: signal eligibility and actual fill eligibility must be reported separately; capped BUY must not fill above cap.
- Verify the early probability is no greater than the any-horizon probability and that each probability's calibration is assessed separately.

## 7. Existing synthetic evidence and limitations

- `tests/test_learning_application.py:469-520` covers first-third success, a late full-horizon success that is not early, and a target after stop that is not a surge.
- `tests/test_learning_application.py:6066-6127` verifies that the separate early research head fails closed without training class variation and remains uncalibrated when its validation audit has no positive class.
- `tests/test_ai_prediction_decision.py:355-420` covers the 0.70 probability decision not forcing a trade when expected return does not cover cost, a calibrated LONG path, missing base context and rejection beyond the lower-third feature-close limit.
- `tests/test_surge_evaluation.py:180-225` verifies separate early reporting and synthetic entry metrics. These are correctness fixtures only.
- W1 paper fill regressions on current main, `tests/test_trading_execution.py:478-806`, cover capped BUY ask/slippage/tick/fee, exact and over-cap boundaries, no-mutation rejection, no ask fallback, stale/future/mismatched quote, partial breach, restart/idempotency and reduce-only SELL exemption. W1 issue #331 records owner VMware `ALL_BRANCHES=PASS` for main `99f2758300325f13455979d3a2521593cd53901b` and PR #341 head `53a4433c4baec72bbbd5309872d934b921920388`; no suite totals were in the pasted output.
- No training, owner-data query, archive scan, evidence replay, real-data event-frequency estimate, held-out timing score, economic result or market-performance claim was produced. Issue #94 remains open.

## Research-lead design clarification — quiet-base-conditional population

The research lead asked that a future early-timing design specify the eligible training/calibration/test population and synthetic base-context boundaries. This is a proposal for review, not an approved implementation.

### Population, defined only at the feature cutoff

For each instrument, feature timestamp and horizon, start from the full scheduled feature-snapshot grid. Do not begin from positive events, model alerts or instruments that later surge. At feature cutoff t, define Q_t=1 only when:
- the 12 immediately preceding candles are completed, contiguous 5m bars; the feature candle is excluded;
- their minimum low L is positive and their base width (max high - L)/L is <=1%; and
- the completed feature-candle close is <= L * (1 + 0.05/3).

This eligibility uses only information available at t and stays outside `PredictionFeatures`. Incomplete/gapped/non-5m/invalid bases and a feature close above the frozen limit are excluded with explicit reasons, not counted as negative examples.

### Training, calibration and test population

The conditional early model's population is **all Q_t=1 rows**, including later early hits, late full-horizon hits, stop-first cases and rows with no surge. A valid quiet base with no later surge remains a negative outcome; a row with invalid base context is not a negative. Preserve natural prevalence and report eligible/excluded counts by horizon, time and instrument.

Partition eligible rows per horizon using the existing chronological 70%/15%/15% structure and unseen-instrument holdout. Keep identical eligible row IDs, instrument holdouts and temporal cutoffs for all target comparisons. Fit normalization/model parameters on training only; fit calibration on an earlier purged validation subset; report calibration on the later validation audit subset; reserve temporal and unseen-instrument test rows for final evaluation only. Purge overlapping full forward outcome windows by instrument provenance/timeframe and enforce outcome-end boundaries before the next partition. The current additional embargo default is zero; any nonzero embargo must be predeclared, recorded and frozen before test evaluation. Do not sample only positives or only signals above a threshold.

At inference, an early-conditional probability is in-domain only when the current feature-time base also satisfies Q_t=1. Outside that domain it is unavailable/not-applicable, not a zero-probability negative. Keep quiet-base metadata outside model features.

### Conditional target design

On the same Q_t=1 rows, propose four mutually exclusive horizon outcomes using the existing next-candle-open entry proxy, +5% target, configured stop-first ordering and first-target-candle close-time upper bound:
1. early target: target before stop, with target-time upper bound <= H/3;
2. late target: target before stop, after H/3 but by horizon end;
3. stop first: stop occurs before the target;
4. no target/stop by horizon: neither barrier occurs before horizon end.

Then define P(early|Q_t) from state 1 and P(any|Q_t)=P(early|Q_t)+P(late|Q_t). The subset relation holds structurally, with stop-first and horizon-no-event diagnostics distinct. Both conditional outputs share the same eligible rows and partitions and are calibrated/evaluated on that population. The current all-universe `surge_probability` remains unchanged and is not interchangeable with these conditional probabilities. This is a proposal, not an approved architecture.

Keep three questions separate: early-event probability; feature-time quiet-base/late-entry eligibility; and actual paper BUY fill eligibility. W1 PR #341 now persists the cap and enforces all-in debit per simulated fill slice against a fresh positive ask, but this is paper simulation, not real exchange execution.

If approved, version the conditional target/state definition and sampling fingerprint, model artifact/forecast contract and evaluator outputs. Bump decision-policy version only if a conditional early probability is later consumed by production decisions. Preserve current v5 full-horizon labels and schema-v1/v2 readers; never reinterpret the legacy all-universe probability.

### Synthetic base-context and target tests required

- Exactly 12 contiguous completed 5m base bars, width exactly 1%, and feature close exactly L*(1+0.05/3): eligible; pin feature-candle exclusion from the base.
- Width just above 1%, close just above the bound, fewer than 12 bars, missing interval, unfinished bar or non-5m feature timeframe: excluded with reason, not labelled negative.
- Changing feature-candle high/low while holding prior 12 bars fixed does not alter L/base width. Changing a base bar changes eligibility only at the frozen boundaries.
- A valid eligible quiet base with no later surge stays in the negative population; no positive-only selection. Reuse the same row IDs for fit, calibration, audit, temporal test and unseen-instrument test.
- First-candle/strictly-before-H/3 hit, exact H/3 hit (inclusive), just-after-H/3 late hit, stop-first collision, stop-before-target, no event through H, and incomplete forward history map to the correct state or exclusion.
- Keep feature cutoff, next-candle-open label proxy, target-candle-close upper-bound time, actual quote/fill timestamp and exit timestamp distinct.
- A feature-close-eligible row whose next ask gaps above the persisted cap must be rejected by the current paper matcher before any ledger mutation (PR #341 regression coverage).

## Documentation discrepancy

`docs/contracts/model_signal.md:172` still describes the lower-third guard as “not yet a production guard,” while the production decision code at `ai_prediction_decision.py:378-415` and the contract's production decision section at `model_signal.md:92-98` show it is implemented. This appears to be stale status wording from before PR #310; this audit does not change the frozen contract or the decision code.

---

**Disposition:** source audit and explicit quiet-base-conditional cohort proposal complete. No label, feature, model, policy or evaluation implementation is approved by this note. PR #342's revised design requires research-lead review; issue #333 remains blocked pending explicit design approval.


## Research-lead disposition — 24 December 2026, 11:52 UTC

The final synchronized design in this note is **approved as the design basis for issue #333's synthetic-only research evaluator implementation**. This supersedes the earlier disposition above that awaited research-lead approval. This approval authorizes W2 to implement and test the point-in-time evaluator using deterministic synthetic fixtures and the quiet-base-conditional cohort described here.

It does **not** authorize a deployable early-surge model, production label/feature/forecast/decision/schema changes, model training, registry promotion, owner-data access, quote capture, archive scans, real-data replay or held-out market evaluation. Issue #94 remains OPEN / NOT ACCEPTED. W1 is a non-blocking reviewer of the eventual #333 PR for execution-boundary and all-in cost consistency with the merged paper matcher.