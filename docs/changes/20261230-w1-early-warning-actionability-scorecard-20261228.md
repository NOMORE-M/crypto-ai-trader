# Change — warning/actionability scorecard and project quality repair (2026-12-31)

- What: add a synthetic, read-only Q_t warning/actionability scorecard with exact H/tau identity, typed order-intent and fill-slice evidence, warning recall and actionable-entry metrics.
- Why: keep early-warning recall distinct from executable-entry quality; preserve UNKNOWN semantics, frozen support, and B=0.1 without claiming market lift.
- Research: include the #486 buy-pressure/price-response diagnostic and #454 sequential stopping/re-arm falsification design; no detector tuning or production feature integration.
- Repairs: fix threshold, onset-observability, Q_t evaluation, exchange-filter and paper-execution quality defects with regression coverage.
- Tooling: require whole-repository Ruff, strict mypy, full pytest, exact-ref VMware checks and fail-closed runner/publisher harnesses.
- Files: scorecard contract/utility/tests; Q_t and paper-execution source/tests; validation and publisher scripts; current programme-status README block.
- Tests: exact-head VMware report is appended to the worker-1 report on the report-only vm-results branch.
- Boundaries: synthetic and paper-only; no owner-data access, market replay, training, calibration fitting, candidate promotion, testnet or live activity.
