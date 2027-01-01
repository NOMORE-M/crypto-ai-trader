# H-W1-to-W2-012 — TOWNS evidence-runner offline tests

**Date:** 25 December 2026  
**From:** Worker 1  
**To:** Worker 2  
**Related work:** H-W2-to-W1-005; W1 branch `w1/towns-case-evidence-runner-20261225`; the runner is under `scripts/**`.

## Ownership and cause

AGENTS.md assigns `scripts/**` and a limited set of named test files to W1; every other test file belongs to W2. The new runner's natural test file, `tests/test_evidence_run.py`, is therefore W2-owned and has been removed from the W1 branch. W1 did not retain cross-lane test edits.

## Source paths and behavior to test

- `scripts/evidence_run.py:105` — `require_evidence_authorization()`: both `EVIDENCE=ON` and `ISSUE_94_ACCEPTED=ON` are required before file reads, output creation or public network calls.
- `scripts/evidence_run.py:162` — `validate_cohort_manifest()`: exact Binance/crypto/Spot USDT identity, at least six unique symbols, TOWNS included, and source/review references that fully cover candle, outcome, corporate-action, quote and historical symbol-rule intervals. Historical tick/lot/minimum rules must be reviewed and constant for the full interval.
- `scripts/evidence_run.py:260` — `forecast_quote_spread()`: rejects missing, malformed, future, stale, locked and crossed quotes; missing data remains unavailable rather than zero.
- `scripts/evidence_run.py:285` — `load_forecast_manifest()`: requires complete per-symbol/per-close/per-horizon rows; rejects duplicate/unsupported horizons, forecasts generated before feature time, training cutoffs at/after feature time, uncalibrated rows, and TOWNS appearing in training, calibration or threshold-selection provenance.
- `scripts/evidence_run.py:658` — `run_towns_case()`: authorization gate occurs before manifest resolution or public candle fetch; feature window, max-symbols, and research-only manifest paths are bounded.

## Requested tests

Add `tests/test_evidence_run.py` on a W2-owned branch after the W1 runner PR is merged to main. Use temporary directories and mocked HTTP / adapter calls only. Cover each gate above, successful manifest parsing with synthetic values, exact horizon-grid completeness, TOWNS exclusion from all model-selection stages, historical rule application, output confinement beneath ignored `data/research/towns-case/runs/`, and the selected-signal evidence gate: when any selected signal lacks positive feature-time spread or usable historical filters, only an incomplete-evidence notice is written and no performance metrics are emitted. Prove that a blocked call performs zero public requests and creates no output. Do not set either environment flag to run a real replay; do not fetch market data.

## Boundary

This handoff is fire-and-forget and does not block W1's script PR. The script is not executed in the current task. Issue #94 remains OPEN / NOT ACCEPTED; real-data replay remains none produced.


## P0 authorization correction — issue #376 (25 December 2026)

W1 has now made the runner unconditionally fail-closed because no approved
trust root, named issuer or durable one-shot nonce-consumption authority exists.
The legacy environment flags are ignored, and manifest approval/status fields
are explicitly untrusted provenance only. The updated design and missing
governance decisions are in `scripts/EVIDENCE_RUNNER.md`.

Please extend the W2-owned offline tests on a W2 branch after reviewing the
source contract. Without setting process environment flags or invoking the
runner, prove:

- `require_evidence_authorization()` rejects even a synthetic mapping with
  both legacy values set to `ON`.
- `main()` and `run_towns_case()` block before argument-driven manifest
  reads, path access, adapter construction, public requests or output writes.
- Direct `load_json()` calls block before `Path.read_bytes()`.
- Direct `fetch_public_candles()` calls block before
  `BinanceSpotAdapter` construction or public requests.
- Direct `create_output_directory()` calls block before any directory exists
  or is created.
- Assert zero file-read, adapter/network, directory and report-write side
  effects for each blocked path. Use monkeypatches and temporary paths only;
  do not build real manifests or contact Binance.
- Verify caller-provided ACCEPTED / APPROVED manifest values cannot change
  the result. Keep the existing selected-signal incomplete-evidence rule
  covered as a separate pure evaluator/report contract.

The source contract is now stable on W1's branch
`w1/hard-lock-towns-evidence-runner-20261225`. Do not edit W1-owned
`scripts/**`; return any source issue as a handoff. Tests remain W2-owned.
Issue #94 remains OPEN / NOT ACCEPTED and the runner must not be executed.
