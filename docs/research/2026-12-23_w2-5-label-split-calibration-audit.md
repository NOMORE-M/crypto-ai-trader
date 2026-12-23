# Worker 2 audit — surge labels, temporal splits, calibration and costs

**Checked:** 23 December 2026 (Sydney)  
**Base main:** `986fd839014b5fab6f40b895945603d0ffe4ce22`  
**Owner:** Worker 2  
**Scope:** `learning_application.py`, `sqlite_maintenance.py`, the backtest contract and tests. This is a source audit, not a model run or strategy approval.

## Executive result

One correctness issue was found in the standalone `LearningApplicationModule.build_and_train_candidate()` convenience path. Unlike scheduled training, it sent dense, overlapping same-instrument horizon labels directly into `create_walk_forward_split()`. The split enforces chronological train/validation/test boundaries but does not remove overlap between rows inside each partition. Repeated future candle paths could therefore be counted as multiple training or held-out examples, overstating independent sample support.

The helper now applies `TemporalDatasetSplitter.purge_overlapping_outcomes()` before the chronological split, matching scheduled training. A regression test constructs hourly feature rows with a 90-minute horizon and checks that each output partition has non-overlapping outcome intervals. The change is on this PR branch; owner VMware validation is still required and no test-pass claim is made here.

No other blocking label, split-boundary, calibration, cost-arithmetic or SQLite read-only issue was found in the reviewed paths.

## 1. Historical label construction

Reviewed `src/crypto_trader/learning_application.py`:

- `HistoricalOutcomeLabeler` validates complete, ordered, closed candle history and requires each feature timestamp to equal the close time of its stored anchor candle.
- The feature candle is not reused as a future outcome. Entry is approximated using the next candle open. The configured horizon must land exactly on a candle close; missing intervals, partial windows and incomplete trailing horizons are rejected/omitted rather than filled.
- The corporate-action catalogue is fail-closed. An unconfigured catalogue is not evidence that there were no actions; rejected feature/outcome windows are diagnosed and omitted.
- The upward surge event is a future upside excursion before the configured fixed stop under an adverse-first same-candle collision rule. Strategy return is separately simulated through the paper LONG stop/trailing path. The early-surge timestamp is a candle-resolution upper bound, not an intrabar/tick-exact first-passage time.

**Disposition:** no look-ahead or candle-boundary defect found in the inspected label path. These are OHLC research labels; they do not imply an executable fill.

## 2. Temporal split and overlap finding

### Finding W2-5-01 — standalone candidate builder skipped non-overlap sampling

**Original path:** `LearningApplicationModule.build_and_train_candidate()` built all labels and passed them straight to `create_walk_forward_split()`. The scheduled training cycle already called `purge_overlapping_outcomes()` before splitting, but the convenience helper did not.

**Cause / impact:** boundary purging removes training outcomes that reach validation and validation outcomes that reach test, but it does not make samples within each partition independent. Adjacent feature timestamps can carry overlapping future outcome candles. On one instrument this inflates apparent training/test sample counts and makes evaluation rows more dependent than the reported count suggests. It is a sample-independence/evaluation-support defect, not evidence of a cross-partition future-feature leak.

**Fix on this branch:** the helper calls `purge_overlapping_outcomes()` before `create_walk_forward_split()`. The lower-level split APIs now document that precondition explicitly. The new test at `tests/test_learning_application.py:6604` verifies each returned partition's adjacent feature timestamps are at or after the previous retained outcome end.

**Validation:** regression test added first, then the helper was corrected. The exact branch has not yet been run in owner VMware; no passing result is claimed.

### Remaining split properties checked

- Duplicate identity is keyed by full exchange/market/product/symbol provenance, timeframe and feature timestamp; Spot and other products sharing a symbol remain distinct.
- Same-time rows from different instruments are assigned to the same chronological partition.
- Training outcomes must end strictly before validation start minus embargo; validation outcomes must end strictly before test start minus embargo.
- Optional unseen-instrument holdout is deterministic from full provenance keys and reserves held-out instruments for the later test period.
- The scheduled training cycle purges overlapping outcomes before splitting. The standalone helper now does the same.
- `TemporalDatasetSplitter.split()` and `create_walk_forward_split()` remain lower-level APIs: callers must supply pre-purged per-instrument rows. Their new docstrings and the backtest contract now state this.

**Limitation:** `build_and_train_candidate()` is a single-instrument convenience method and does not create an unseen-instrument holdout. Its returned candidate is not independent unseen-asset evidence and must not be used by itself to justify promotion.

## 3. Training and calibration separation

Reviewed `LinearModelTrainer.train_candidate()` and the scheduled training caller:

- Feature means/scales and model weights are fit from the training partition only.
- The validation partition is chronologically separated into an initial calibration-fit portion and later audit portion. Fit rows whose forward outcome reaches the audit start are purged.
- Temperature selection uses only the purged calibration-fit portion. The binary surge temperature minimises Brier score; the legacy multiclass temperature minimises log loss. Search is over the fixed logarithmic grid 0.1–10, and boundary selections are exposed in diagnostics.
- Later audit rows are used for reliability metrics, class-count/ECE acceptance and diagnostics, not to select temperature.
- Test forecasts are generated after fitting/calibration. Test rows are then used for held-out reporting, with validation outcome cutoff required to precede the first test feature timestamp.
- Artifact compatibility fingerprints include feature schema, surge-label, calibration, sampling and candidate-evaluation versions. Current source constants are feature schema 3, market-feature definition 13, surge label 5, calibration method 3, outcome sampling 6 and candidate evaluation 3.

**Disposition:** no train/test calibration leakage was found in this path. A calibration audit pass is still not a strategy-performance result; promotion remains subject to the existing support, disjointness, spread and after-cost gates.

## 4. Evaluation cost arithmetic and naming trap

In `ForecastEvaluator`, the fixed round-trip estimate is:

```text
2 × fee_rate_per_side
+ 2 × slippage_bps_per_side / 10,000
```

Spread is stored in percentage points (for example, 0.20 means 0.20%) and is converted once by dividing by 100. A locked/non-positive spread is unavailable, not free execution. Estimated net metrics are withheld when any selected signal lacks a valid positive spread. This is consistent with the current implementation and tests.

The public argument `round_trip_fee_rate` is misleadingly named: the trainer passes a **per-side** `paper_fee_rate`, and the evaluator doubles it. Passing an already doubled fee would double-count. The backtest contract records this; the name is a compatibility/documentation trap, not an arithmetic defect found in this audit.

**Realism boundary:** spread is the feature-time spread, not a reconstructed exit-time quote. The historical OHLC path does not reproduce queue priority, depth, market impact, partial-fill sequencing, exchange precision, or actual historical commissions. Report estimated after-cost protective-path returns, not account PnL.

## 5. SQLite coverage and quote diagnostics

Reviewed `src/crypto_trader/sqlite_maintenance.py`:

- `market_data_coverage()` opens `market_data.sqlite3` with SQLite `mode=ro` and enables `PRAGMA query_only=ON`.
- Optional training-window scope requires an exact fixed timeframe and fixed maximum horizon. It counts stored completed candles within the rolling history window and emits a per-market date-span envelope.
- `candidate_review_envelope` is a **screening envelope**, not proof that every candle interval is continuous, that every feature/outcome passes the quality validator, that the market is in the exact live-discovered/rotating batch, or that corporate-action evidence is complete. The source output explicitly disclaims those inferences.
- Quote continuity reports bucket cadence, duplicates, invalid/unaligned buckets and last-observation age. The universe comparison may use the latest active ticker inventory (and reports its age) or a candle-inventory fallback. It does not establish the historical universe at every quote bucket or selected-signal spread coverage.
- No local SQLite command was run as part of this code audit. No owner-local database, WAL/SHM, catalogue, registry, paper ledger or runtime setting was read or modified.

**Disposition:** no write path or read-only violation found in the inspected coverage function. Do not treat its broad inventory/envelope counts as training eligibility or Issue #94 acceptance.

## 6. Outstanding limits and work not performed

- Issue #94's owner-local quote-cadence, selected-signal spread and exhaustive exact-instrument corporate-action gates remain prerequisites for fresh owner-data evaluation.
- No model training, historical backfill, new held-out evaluation, promotion, backtest performance result or profitability claim was produced. Results: **none produced**.
- Keep `APP_MODEL_TRAINING_ENABLED=false`, `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, and credentials blank.
- The labeler, cost model and evaluation reports are not proof of fills or realised exchange performance.

## 7. Changed files on this PR branch

- `src/crypto_trader/learning_application.py`: make the single-instrument convenience builder purge same-instrument overlapping outcome windows before temporal splitting; document the lower-level split precondition.
- `tests/test_learning_application.py`: add the overlapping-horizon regression.
- `docs/contracts/backtest_api.md`: document the non-overlap precondition and the convenience helper behavior.
- `docs/CHANGE_HISTORY.md`: add the required pending PR history entry.
- `docs/coordination/W2.md`: record W2-5 audit status, exact branch and owner validation boundary.
- This audit report.

No changes were made to `sqlite_maintenance.py`, trading execution, model artifacts, owner data or runtime configuration.
