# W2 discrete competing-risk hazard sidecar

- Added a Decimal-only cause-specific Q_t interval-hazard calculation and CIF/survival identities.
- Keeps absolute 5m interval indices across successive Q-row landmark forecasts.
- Excludes tau-straddling intervals from CIF_T(tau); incomplete H remains censored.
- Added synthetic regressions for event paths, survival updates, four-state mapping and non-identifiability.
- Added a cited research note; no fit, calibration, forecast/label schema or production integration.
- Files: W2 research sidecar, focused tests, research note, coordination/README and this fragment.
- Tests authored; no local pytest, Ruff or mypy result is claimed.
- Exact-current-main and exact-final-head owner VMware no-merge validation remains required.
