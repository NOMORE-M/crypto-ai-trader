# W2-4 C4 — surge-only forecast contract

- Pre-change main: `07dd0ee582b0469040fe1aa6cbe8273cc201eb8e`.
- Remove directional probabilities/calibration and the three-class training head; preserve surge labels, decisions and expected-return output.
- Bump model-artifact and forecast schemas to version 2; retain the existing feature and label versions.
- Keep historical SQLite decision columns; new decisions leave those legacy columns unset.
- Schema-v1 registry JSON is still listed and decoded by the legacy reader, but is not calibrated for current routing or promotion.
- Tests retain the C2/C6 synthetic forecast/label/decision characterizations and add schema/legacy-row regressions.
- Exact-head VMware validation: pending.
