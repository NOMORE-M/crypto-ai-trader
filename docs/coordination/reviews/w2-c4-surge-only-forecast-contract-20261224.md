# Worker 1 review — C4 surge-only forecast contract

- **PR:** [#324](https://github.com/NOMORE-M/crypto-ai-trader/pull/324)
- **Branch:** `w2/c4-surge-only-forecast-contract-20261224`
- **Reviewed code head:** `fb0962f4b4a2a283f6c503d6c073f638b3506b56`
- **Base:** `main` at `07dd0ee582b0469040fe1aa6cbe8273cc201eb8e`
- **Merge commit:** `4ebc5ac27b74ea0c4fa53ed46291bdbda13d575f`
- **Review scope:** merged C4 source, compatibility behavior and regression tests. Worker 1 did not modify Worker 2 source or tests.

## Findings checked

1. `ModelForecast` now exposes only upward-surge probability and return bounds, carries `forecast_schema_version=2`, and rejects other forecast schema versions. `TradeDecision` no longer carries directional probability fields. The current decision engine still requires calibrated forecast, complete cost, quiet-base context, a not-late close, LONG capability and after-cost edge; C4 does not weaken that gate.
2. `LinearModelArtifact` serializes `model_schema_version=2` and only surge/return model parameters. The directional training weights, temperature and directional calibration fields are absent from the v2 artifact.
3. The legacy decoder recognises pre-C4 JSON without a schema version, sets schema 1, ignores legacy directional fields and preserves its inspectable non-directional artifact shape. `LinearPredictionModel.calibrated` requires the current schema version as well as current feature, label, sampling and calibration versions, so a schema-1 artifact cannot produce a calibrated forecast. Candidate fallback and promotion therefore fail closed for legacy rows.
4. Registry listing and decode do not rewrite the persisted JSON. The added legacy-row test verifies the row remains listable, loads as schema 1, is uncalibrated, is excluded from candidate fallback, and that the stored JSON is byte-for-byte unchanged after reading.
5. The historical SQLite application-decision probability columns remain in the schema and `ApplicationDecisionRecord` for old-row readability. The current assessment-record builder does not populate those fields, so new C4 decision rows keep them NULL. The schema is not migrated or dropped.
6. Tests cover the v2 artifact round-trip, absence of directional fields, v2 forecast output, unsupported forecast schema rejection and the legacy registry-row path. No owner-local database, registry or artifact was accessed.

## Validation boundary

The PR records owner VMware validation on 24 December 2026 for exact head `fb0962f4b4a2a283f6c503d6c073f638b3506b56`: Ruff passed, strict mypy passed in 18 source files, pytest **640 passed / 1 skipped**, 82% coverage. The PR was merged as `4ebc5ac27b74ea0c4fa53ed46291bdbda13d575f`. Worker 1 did not independently run Ruff, mypy or pytest.

## Review disposition

No source-level finding requiring a change was identified. The model-schema gate, legacy read path, immutable stored JSON and fail-closed calibration behavior are consistent with the C4 contract.

VERDICT: APPROVED
