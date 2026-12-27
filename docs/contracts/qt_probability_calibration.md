# Q_t four-state probability calibration split — v1

**Status:** research-only contract, version 1  
**Owner:** Worker 2  
**Issue:** #494  
**Implementation:** `src/crypto_trader/q_t_probability_calibration.py`

## 1. Purpose and scope

This contract separates probability calibration from operating-threshold selection. The old EWT-1 path selected a threshold from rows named calibration_fit, while the earlier #344 design also proposed fitting a four-state temperature from a calibration_fit subset. Reusing those same observations for both operations leaves an unresolved calibration/selection reuse ambiguity. This version introduces an explicit three-way chronological split. It does not replace the EWT-1 legacy entry point or change the existing four-state label contract.

The helper accepts caller-supplied raw logits from one already-frozen model artifact for one exact horizon H and tau_id. It does not train weights, load a model, fit on exchange data, write an artifact, register a model, or connect to inference/decision paths. All provenance remains CALLER_ATTESTED.

## 2. Frozen partition sequence

The chronological sequence is:

1. TRAIN: model weights and all feature scaling are fitted here only. The current helper receives the model artifact identity and training cutoff; it does not implement this stage.
2. probability_calibration_fit: fit one positive multiclass temperature T using raw four-class logits and definite four-state labels only.
3. threshold_fit: apply the frozen T to later rows. Select one policy/cutoff from this population only.
4. validation_audit: apply the same frozen T and the already selected cutoff once. Validation does not fit T or select/revise the cutoff.
5. temporal_test and unseen_instrument_test: sealed holdouts. They are checked for partition identity, chronology, event overlap and UTC week ownership. Their rows, logits and labels are not returned as calibrated outputs by this helper.

Every call is for exactly one H and tau_id. The four classes are fixed in this order: early_target, late_target, stop_first, no_event. Existing interval-censored/tau-boundary handling remains authoritative: a target-touch interval straddling tau is excluded with the existing target_touch_time_overlaps_tau_boundary reason; it is never assigned to an adjacent class.

## 3. Leakage and cohort rules

Every split has a distinct caller-attested partition manifest ID and belongs to one frozen scan-ledger manifest. All rows must match the model-output attestation, exact H/tau_id, and feature cutoff strictly after the model training-data cutoff. Complete UTC-day manifests must be non-empty for probability_calibration_fit, threshold_fit and validation_audit; every included row must belong to its own complete-day manifest.

No UTC day or ISO Monday–Sunday week may belong to two partitions. Blocks must be strictly chronological. Row IDs are globally unique. One physical q_episode_id cannot appear in more than one partition, even if its row IDs differ. Conflicting four-state labels for one episode within the calibration-fit block are rejected.

Before fitting T, whole earlier Q episodes are purged when any row's full-H outcome window reaches or crosses the start of the next partition's complete-day interval. The same whole-episode purge is applied from threshold_fit to validation_audit, validation_audit to temporal_test, and temporal_test to unseen_instrument_test. The full-H end must be strictly earlier than the next block boundary. Purged episode IDs remain in the result for audit; their rows do not contribute to fitting or subsequent selection. If purging leaves a required block empty, the result is NOT_EVALUABLE.

This contract does not use random folds. It rejects future-to-past blocks, shared UTC weeks, cross-partition Q episodes and duplicate feature-row IDs.

## 4. Temperature fit

The model artifact and feature transforms are frozen before probability_calibration_fit. For each raw logit vector z, the only calibrator is a single positive scalar T:

\[
p = \operatorname{softmax}(z/T), \qquad T > 0.
\]

The objective is four-state multinomial negative log likelihood. Rows are averaged within each physical Q episode and episodes are then weighted equally, so a long episode with many overlapping feature rows does not dominate the calibration objective. The implementation solves in inverse-temperature beta = 1/T using a deterministic Decimal calculation and bracketed bisection on the convex NLL derivative. Softmax subtracts the maximum scaled logit before exponentiation and renormalizes to the exact four-state Decimal simplex.

If the data have inadequate predeclared support in any class, or the objective has no finite positive temperature minimizer inside the frozen search domain, the result is NOT_EVALUABLE. No fallback temperature, class merge, oversampling, synthetic augmentation or support-floor relaxation is allowed.

A scalar temperature changes distribution sharpness but does not change the class argmax. It cannot correct class-specific offsets, rare-class bias, label shift or a misspecified model. Temperature scaling is a low-parameter baseline, not proof of calibration. See scikit-learn's multiclass temperature-scaling description and its one-parameter limitation: https://scikit-learn.org/stable/modules/calibration.html

## 5. Class support and provenance

The caller must supply a support-policy ID and a positive minimum unique-episode count for each of the four classes before the outcome labels are examined. The repository does not approve a universal numeric floor for market cohorts. Support is counted by physical Q episode, not row count. Any class below its declared floor returns a typed NOT_EVALUABLE result with the deficient class names. Do not pool H/tau, instruments, onset strata or outcome classes to manufacture support.

The result binds model artifact ID/version, model-output attestation, training-data cutoff, label-configuration fingerprint, H/tau_id, calibration-support-policy ID, all five partition-manifest IDs, scan-ledger manifest, all calibration row/episode IDs (with labelled calibration episodes identified separately), threshold/audit row and episode IDs, complete UTC days and ISO weeks, purged episode IDs, temperature, and calibration attestation fingerprint. The output provenance string is CALLER_ATTESTED: opaque caller identifiers do not cryptographically establish the truth or completeness of an external dataset or model artifact.

Calibrated threshold_fit and validation_audit rows carry the frozen temperature-derived FourStateSurgeProbabilities, actual forecast_available_at, combined split-manifest fingerprint and calibration attestation. The validation row IDs and values are then frozen by the family selector's one-shot audit fingerprint.

## 6. Selection and audit

The new path calls select_q_t_alert_family_policy with fit_partition="threshold_fit". The previous default fit_partition="calibration_fit" remains for backwards compatibility with EWT-1 callers; it is not the three-way protocol. The returned family-selection value records its fit_partition and exposes complete_threshold_fit_days for the new path.

The selected family mode/cutoff is based only on threshold_fit outcomes. Validation rows are passed only to freeze their exact identities/content and later support the one-shot audit. The selection helper rejects NOT_EVALUABLE calibration results before threshold selection. A failed validation audit does not permit recalibration, threshold reselection or a second audit on the same holdout.

The separate per-cell legacy EWT-1 API is not rewritten by this change. A caller must not describe legacy calibration_fit rows as a separate temperature-fit block unless the new three-way contract was used.

## 7. Diagnostics

After T is frozen, qt_probability_calibration_diagnostics accepts validation_audit rows only. It reports event-weighted multiclass log loss and Brier score, unique-episode support for all four classes, and per-class one-vs-rest reliability bins (with early_target bins exposed separately). Empty bins remain explicit. Tau-boundary and unavailable/late forecast exclusions are counted separately. The diagnostic does not choose T or a threshold and does not compute an ECE-based selection objective.

A single aggregate score cannot establish classwise or temporal calibration. Inspect every class's support and reliability, especially early_target. A scalar temperature does not provide class-specific recalibration.

## 8. Cross-fitting alternative considered

A purged rolling-origin cross-fit could fit each threshold row's calibrator without its own event, overlapping full-H window, UTC week or future observations. However, the final all-calibration-data refit would change the calibrator that generated the out-of-fold threshold-fit probabilities; using the out-of-fold selected cutoff with that refitted calibrator requires an additional compatibility proof. The repository has no admitted empirical four-state cohort to demonstrate that equivalence. This version therefore chooses the transparent three-block design and does not implement cross-fitting or a final calibrator refit. This respects rolling-origin chronology: future observations must not construct earlier forecasts. Reference: https://otexts.com/fpp3/tscv.html

## 9. Compatibility and non-claims

- New row partition literals are additive: probability_calibration_fit and threshold_fit. Existing calibration_fit remains valid for legacy EWT-1.
- Existing four-state probabilities and label semantics are unchanged.
- Existing EWT-1 bootstrap/Fano uncertainty remains PROVISIONAL and is not improved by this contract.
- The code contains no production model trainer, model artifact writer, registry, inference wiring, or decision/execution integration.
- No market-data calibration, threshold selection, empirical reliability result, OOS/economic result or deployment decision is produced.
- #347 still admits zero exact historical ordinary-crypto Q_t rows; empirical calibration and classwise reliability remain NOT EVALUABLE.

## 10. References

1. scikit-learn 1.10, Probability calibration, “Temperature Scaling”: https://scikit-learn.org/stable/modules/calibration.html
2. “Class-Imbalance Learning Through the Lens of Class Priors and Data Distributions: A Structured Review” (2026): https://www.mdpi.com/2076-3417/16/20/10308
3. Hyndman and Athanasopoulos, Forecasting: Principles and Practice, 3rd ed., “Time series cross-validation”: https://otexts.com/fpp3/tscv.html
