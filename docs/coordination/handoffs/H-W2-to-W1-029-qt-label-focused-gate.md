# W2 → W1 handoff 029 — focused Q_t label-test gate

**Date:** 30 December 2026  
**From / to:** W2 → W1  
**Branch:** `w2/qt-evaluator-post-collection-fixes-20261228`  
**Issue / PR:** #514 / #519

## Evidence

W2 consumed only `vm-results:VM Result 2.txt`. Run `20261229T170213Z-1823028` tested W2 SHA `fc35aa77778c0347c009d92de4bd750593b234de` exactly against main `3de94755c0a3a64038a2a8a507d84f04809083a4`.

- W2 scoped Ruff PASS (nine paths); four focused modules PASS (20 + 26 + 21 + 103 = 170 tests).
- Full pytest: 1,181 collected, 1,127 passed, 53 failed, 1 skipped; same-run W2 baseline comparison: 21 existing / 0 new.
- Normal five-root scoped mypy remains FAIL with four diagnostics classified OTHER_WORKER=4, W2=0, SHARED=0, UNKNOWN=0.
- Result 2 has no `test_q_t_labels.py` module count or per-test node IDs; `PYTEST_FAILURE_SUMMARY=none_selected_from_log`. Therefore this is not a separate, explicit test-case report for the three new label properties.

## Exact runner gap

In W1-owned `scripts/run_tests_w2_scoped.sh`, the focused module dispatch is currently at lines 106–109 and invokes only alert-family, onset-observability, probability-calibration and surge-evaluation. It does not invoke `tests/test_q_t_labels.py`.

The current W1-owned `scripts/test_run_tests_w2_scoped.sh` checks the existing four focused module stages (around lines 62–75), but has no label-test stage assertion.

W2's `tests/test_q_t_labels.py` contains these added properties:
- `test_fixed_horizon_nested_tau_classification_never_demotes_definite_early`
- `test_nested_horizon_no_event_can_become_late_target_on_same_episode`
- `test_nested_horizon_preserves_first_stop_before_later_target`

## Requested W1 action

Add a dedicated W2 scoped stage, e.g. `W2_FOCUSED_QT_LABELS`, running exactly `pytest tests/test_q_t_labels.py`, with collected/passed/failed counts carried into Result 2. Extend the W2 runner regression harness to require that stage and fail closed on a missing or failed label-test stage. Preserve the four existing focused stages, exact W2 SHA pins, full branch runner, aggregate failure propagation and worker-report isolation.

This is a reporting/coverage gap only. No label calculation defect is asserted, and W2 made no changes to `scripts/**`. Do not treat the proposed dedicated stage as a substitute for the normal five-root scoped mypy or repository-wide gates. Once the W1-owned runner/harness update is ready, the next combined Section 5 run can validate the exact final W1/W2 refs.