# W2 #514 read-only baseline failure inventory

**Scope:** #514 / PR #519, the post-#512 Q_t evaluator repair. This is a read-only attribution record; it does not propose broad remediation outside #514.

## Evidence and limits

- The 21-node list below is the W2-owned failure inventory recorded in the earlier W2 owner-report history (vm-results:VM Result 2.txt, run 20261228T023102Z-1001626). It maps to the #514 issue ownership split: 2 alert-family, 9 onset-observability, 2 probability-calibration and 8 surge-evaluation nodes.
- The latest W2 report, run 20261229T004140Z-1425834, compares exact W2 head 2c6364d80020e66ec478719b4bac8ac24a112810 against main fb37eff0c017508676502c1c6c44c3d25cef3bbf. It records W2_BASELINE_FAILURE_COUNT=21, W2_BASELINE_NEW_FAILURE_COUNT=0 and FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS.
- The published current comparison is aggregate-only: it does not publish the 21 main-side node IDs. Current main's four test files were fetched and every listed test function is present (20 alert-family functions, 24 onset-observability, 21 probability-calibration, 86 surge-evaluation). For the three parameter cases below, the underlying parametrized test function is present. This confirms current-main test definitions, not an independently observed per-node failure result on main.
- Consequently, the 21 names below are retained as the established W2 ownership inventory and match the comparator's 21-name count, but per-node main failure membership is not separately exposed by the current Result 2 summary. Do not claim a per-node main comparison that the report does not contain.
- File-origin commits below come from Git path history. They identify the earliest tracked commit for each test file, not necessarily the exact commit that introduced each individual test function.

## Test-node inventory

### Alert family — 2 nodes

Test file: tests/test_q_t_alert_family.py

Earliest tracked file commit: fa3a433b5c6cb5adfbe5241de787ac685ebe4508, PR #497, Control the Q_t family-wide false-alert budget.

1. test_earlier_actual_availability_wins_before_later_higher_score
2. test_q_episode_spanning_complete_and_incomplete_dates_is_counted_once

### Onset observability — 9 nodes

Test file: tests/test_q_t_onset_observability.py

Earliest tracked file commit: e572049e632669d64688f4fde6292b6ac355387f, PR #493, Audit Q_t onset heterogeneity and 5m observability. Issue #514's source-root-cause notes separately connect the undefined _ONE defect to the #489 onset-observability contract.

1. test_execution_unknown_and_unfilled_remain_distinct_from_false_alerts
2. test_complete_fill_with_eq_at_or_above_one_third_is_not_actionable
3. test_complete_fill_after_target_or_over_cap_is_not_actionable
4. test_all_early_event_categories_reconcile_without_merging_unknowns
5. test_support_floor_is_applied_separately_to_each_onset_type
6. test_incomplete_cohort_day_events_are_excluded_from_each_subtype_denominator
7. test_complete_fill_requires_fee_rounding_and_rounded_quantity_evidence
8. test_complete_fill_evidence_must_match_episode_h_tau_and_buy_side
9. test_insufficient_support_keeps_rates_and_distribution_not_evaluable

### Probability calibration — 2 nodes

Test file: tests/test_q_t_probability_calibration.py

Earliest tracked file commit: 89eb08585d5316e859bd879a80c10f0f646c09ad, PR #500, Separate Q_t probability calibration from threshold selection.

1. test_duplicate_row_ids_across_blocks_are_rejected
2. test_partition_manifest_and_raw_model_attestation_are_enforced

### Surge evaluation — 8 nodes

Test file: tests/test_surge_evaluation.py

Earliest tracked file commit: aebb4601b3bcb3efd3f6557ace7ee7c978119722, PR #306, Add sudden-surge evaluation harness. The path was later changed by #343, #355, #458, #461 and #450-related work; Git path history does not establish which of those later commits first introduced each individual test below.

1. test_conditional_cohort_uses_full_grid_and_keeps_all_four_outcomes
2. test_event_execution_selects_earliest_availability_not_earliest_feature_row
3. test_event_execution_keeps_late_alert_after_target_availability
4. test_event_execution_keeps_false_alert_classes_and_unfilled_costs_unavailable[late_target_only-tau0-late_target_only]
5. test_event_execution_keeps_false_alert_classes_and_unfilled_costs_unavailable[stop_first-tau1-stop_first]
6. test_event_execution_keeps_false_alert_classes_and_unfilled_costs_unavailable[no_event-tau2-no_event]
7. test_event_detection_counts_episode_once_and_keeps_earliest_valid_warning
8. test_delayed_inference_and_packaging_reduce_lead_time_to_actual_availability

## Scope decision

All 21 nodes belong to the #514 W2 repair inventory. The latest same-run owner comparison reports 21 baseline names and zero new W2 names; no broader legacy remediation is inferred from the repository-wide 53-failure total. Preserve the frozen Q_t schema, four-state outcome simplex, actual forecast-availability timestamps, STOP_FIRST precedence, conservative interval lower-bound timing, tau-overlap censoring, physical q_episode_id identity and UNKNOWN distinctions.

## Latest exact-head validation addendum — 29 December 2026

- Owner run `20261229T053544Z-1509113` tested exact current W2 head `af84cc2347637b8df94bb00d029c614c3a33b085` against main `fb37eff0c017508676502c1c6c44c3d25cef3bbf`.
- Focused W2 modules passed 170/170, scoped Ruff passed, and same-run baseline comparison remained 21 baseline / 0 new.
- Scoped W2 mypy exited 1. The publisher marked its inventory CAPTURED but reported total=0, W2-owned=0, SHARED=0, UNKNOWN=0, OTHER_WORKER=0, with no path rows. Its scoped-mypy count line contains pytest-like totals and the diagnostic block contains pytest traceback/coverage material rather than mypy path:line:error entries.
- This is a report-capture limitation, not evidence that the baseline list changed or that mypy passed. The report does not expose the current 21 per-node main-side failure set, and no new per-node comparison is claimed.
