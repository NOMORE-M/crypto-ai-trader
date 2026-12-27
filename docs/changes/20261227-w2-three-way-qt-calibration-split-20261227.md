# Change — W2 three-way Q_t calibration split (2026-12-27)

- Issue #494: separate four-state probability calibration from operating-threshold selection.
- Added synthetic-only Decimal temperature calibration with calibration/threshold/audit split isolation.
- Added full-H episode purging, UTC day/week disjointness, four-state support floors and provenance.
- Family selector accepts explicit threshold_fit while preserving legacy calibration_fit default.
- Added validation-only multiclass log-loss/Brier and per-class reliability diagnostics.
- Added synthetic tests; not run in this connector environment.
- No market calibration, threshold, model training or production integration.
