# Next-session handover — Crypto AI Trader

**Last updated:** 13 December 2026 (Sydney)  
**Purpose:** Continue the upward-surge-first research and engineering work without repeating the repository audit.

## 1. Current GitHub state

- Permanent integration branch: `main`.
- PR #46 — sequence-validated Spot depth capture — merged as `547413e96ec6fd55a48ab5f24831234cce500b15`.
- PR #47 — research-only first-third early-surge target and held-out timing diagnostics — merged as `f21c8002cb8ba0831ada1f7c1270b6021a497674`.
- PR #48 — research-only early-surge classifier — open from `feat/early-surge-research-head`. Check the PR's current head and latest Actions run before merging. The last verified CI run during this handover passed Ruff, strict mypy and pytest on Python 3.11 and 3.12, plus the PR history check; a final documentation commit may trigger a fresh run.
- The disposable branch `feat/early-entry-outcome-research` is merged (PR #47). Older merged workspaces include `feat/sequence-correct-spot-depth` (PR #46), `feat/spot-microstructure-capture` (PR #45), and `fix/economic-promotion-evidence` (PR #44).

The GitHub connection used for this work supports branch creation, file commits, pull requests and merging, but did not expose a branch-delete operation. The merged disposable branches have **not** been deleted. After confirming each merge, remove those merged branches through GitHub's branch management UI. Keep `main` and any open PR branch.

Every PR targeting `main` must update `docs/CHANGE_HISTORY.md` with its own `PR #N` entry. The merge-history workflow fills in the actual UTC merge date and commit after merge.

## 2. Project objective and safety boundary

Primary objective: find assets while they are still relatively cheap to enter, before a sustained upward move, and exit under a realistic LONG paper protective path. A conventional late breakout signal is not equivalent to an early accumulation signal.

Secondary objective: identify downside risk / SHORT conditions as a separate research problem. The current direction classifier is based on terminal horizon return; it is **not** a downside-barrier-before-upside model and does not establish short-strategy expectancy.

Operating boundary remains paper-only:
- `TRADING_MODE=paper`
- `LIVE_TRADING_ENABLED=false`
- `APP_DASHBOARD_HOST=127.0.0.1`

Do not implement or enable live order execution as part of routine feature/model work. Do not weaken calibration, spread-coverage or after-cost promotion gates to force model readiness.

## 3. Current architecture and model state

Five primary production modules remain authoritative:

1. `foundation.py` — settings, domain types, shared contracts, safety and SQLite integrity.
2. `market_intelligence.py` — Binance Spot market collection, historical candles, flow/depth observations, features and context.
3. `ai_prediction_decision.py` — forecast contract, decision policy and independent risk gate.
4. `trading_execution.py` — paper orders/fills, portfolio, protective exits and reconciliation.
5. `learning_application.py` — future-only labels, purged chronological splits, model fitting/calibration, registry, scheduler and dashboard.

Current compatibility contracts on `main`:
- Surge label version 4.
- Feature schema version 3.
- Market feature definition version 6.
- Calibration method version 2.
- Outcome sampling method version 5.
- Default market candle interval 5m; default forecast horizons begin at 15m and extend through 24h.
- Historical bootstrap target is 60,000 closed 5-minute candles (about 208.3 days); live inference history is up to 1,000 closed 5-minute candles.

The production baseline remains a regularised linear model with separate terminal-direction, upward-surge and LONG strategy-return outputs. Every horizon has its own artifact and promotion state. LONG paper proposals require calibration, a surge threshold, expected return beyond estimated costs and independent risk approval. Spot instruments do not support short opening.

Model promotion currently requires at least five selected surge-threshold signals, complete point-in-time spread coverage for selected signals, and positive estimated mean strategy return after fees, slippage and spread, alongside statistical/calibration gates. Treat this as a minimum evidence gate, not proof of profitability.

## 4. Upward-surge target and early-entry work already completed

The production upward-surge label asks whether the configured +5% upside barrier is reached before the initial stop. Entry is approximated by the next completed candle open. Ambiguous OHLC stop/target collisions are resolved conservatively. The expected-return head is aligned to the LONG paper stop/trailing/horizon exit path.

PR #47 adds a research-only derived label:
- An outcome is an **early surge** when it is a successful surge and `time_to_surge_seconds <= horizon_seconds / 3`.
- `time_to_surge_seconds` is a conservative candle-resolution upper bound (the candle close), not an invented intrabar target timestamp.
- For a 15-minute horizon on 5-minute candles, reaching the target within the first future 5-minute candle counts as early.
- Held-out metrics include early count/prevalence, the share of successful surges that were early, median time-to-surge, and the share of existing surge-threshold-selected signals whose realised outcome was early.
- These metrics do not change surge-label v4, production model weights, routing, decision rules or promotion policy.

PR #48 adds a metrics-only early-surge classifier to the existing opt-in grouped feature-ablation runner:
- Uses the baseline feature vector initially (no additional market-feature groups).
- Fits feature scaling and classifier weights on training rows only, using natural class prevalence.
- Fits probability temperature on an earlier validation subset after purging examples whose outcome windows overlap the later validation audit.
- Audits reliability on later validation examples.
- Reports Brier score/skill, log loss, average precision, precision/recall at 0.70 and selected-signal gross/estimated after-cost diagnostics on the untouched test partition.
- The result appears in `/api/training` as an `early_surge_research_head` entry inside `feature_ablation_results`.
- Fail-closed tests verify that no early-positive training class returns `insufficient_training_class_variation`, and a validation audit missing either class returns `uncalibrated_research_only`.
- It produces no model artifact, is not registered or promoted, and is never read by production inference or the decision engine.

The opt-in grouped surge-feature comparison has six fits (baseline, price structure, Spot flow, Spot depth, volatility and all supported market features). The research head adds at most one more fit for each selected horizon: up to seven linear fits per horizon.

## 5. Market data and features

- Binance Spot is the only shipped exchange adapter.
- PR #45 added opt-in `aggTrade` and `bookTicker` capture for an explicit watchlist of at most ten Spot symbols. It is forward-only; it does not reconstruct old historical trades or quotes.
- PR #46 added opt-in `@depth@100ms` capture, bounded REST snapshots, update-ID sequencing, resynchronisation after gaps and complete-bucket-only depth features. Stale or unsynchronised depth is unavailable, not zero.
- Spot flow/depth capture is disabled by default. Enabling it creates a forward-only dataset; no historical backfill is available.
- Price-structure, flow, volatility and depth features are versioned and their predictive value still needs grouped ablation on the owner's real data.
- Cross-asset BTC/ETH relative strength and breadth, seasonal relative volume, CVD/large-trade distribution and a true downside barrier remain research opportunities, not accepted model inputs.
- A feature being implemented does not guarantee it is populated historically and point-in-time available in both training and live inference.

## 6. The most important missing evidence

The owner's four local SQLite databases were not accessible during this review. Do not claim that the model has a profitable edge based on source code or synthetic CI fixtures.

The last owner-provided runtime checkpoint in README/runbook was an older 1-minute series and an obsolete training summary; it showed `model_ready=false`. It is **not** evidence that current surge-label v4 / sampling v5 models have trained and promoted successfully on the new 5-minute dataset.

Outstanding local proof:
1. Confirm the 5-minute 60,000-candle bootstrap has actually run. The old 1-minute data is a separate timeframe series and does not count.
2. Run fresh scheduled training; verify label v4, feature v6 and sampling v5 in the training summary.
3. Inspect per-horizon raw labels, non-overlapping examples, purged windows, early positive/negative counts, calibration-fit/audit counts and candidate rejection reasons.
4. Enable the bounded feature-ablation study for one horizon and record the `early_surge_research_head` results.
5. Confirm historical spread coverage and after-cost signal quality.
6. Complete backup/restore and safe-restart checks.
7. Complete and record the continuous 72-hour paper soak.

Never move, delete, rebuild or substitute the four SQLite stores during a code update. Verify backups before any planned storage maintenance. At the full 540-instrument target, 60,000 5-minute candles can mean up to 32.4 million rows; check disk and memory before expanding.

## 7. Owner-PC research run

From the repository root, after updating to the merged code and checking local database paths/config:

```bash
python -m pip install -e ".[dev]"
ruff check .
mypy
pytest --cov=crypto_trader --cov-report=term-missing
```

Keep paper/live/dashboard safety settings unchanged. For one bounded research horizon, temporarily set in the local `.env`:

```dotenv
APP_MODEL_FEATURE_ABLATION_ENABLED=true
APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS=1
```

Run the local application and inspect:
- `http://127.0.0.1:8765/api/training`
- `http://127.0.0.1:8765/api/models`

Preserve the complete `feature_ablation_results` payload with the training ID, code commit, timeframe, horizon, training/validation/test counts, natural class prevalence and spread coverage. Confirm the `early_surge_research_head` result is either calibrated or explicitly reports why it is uncalibrated / under-sampled. Restore `APP_MODEL_FEATURE_ABLATION_ENABLED=false` after the controlled run.

If using one microstructure feed across a full 60,000-candle history, the observation cap may need to be 60,000 per instrument. If both flow and depth feeds are enabled, it may need to be 120,000. Do not increase the cap or enable capture blindly; review RAM, database growth, watchlist size and Binance request weight first.

## 8. Next work, in order

1. Finish PR #48 CI, inspect the exact latest head and merge only when all required checks are green.
2. Remove merged disposable branches after verifying PR #44–#47 are in `main`; keep only `main` and currently open workspaces.
3. Run the read-only owner-PC data/training audit and the one-horizon early-surge experiment described above.
4. Compare the early head with the ordinary surge model on multiple rolling future-time folds, unseen instruments and regimes. Do not treat one test fold as sufficient.
5. If results justify it, extend early-head experiments to price structure, Spot flow, Spot depth and volatility on identical splits; only accept groups with repeatable incremental held-out and after-cost value.
6. Build an independent downside-barrier-before-upside research target and SHORT-risk head; do not reuse terminal direction or LONG expected return as a short strategy.
7. Compare one constrained nonlinear challenger (e.g. shallow boosted trees) against the linear baseline only after the target/features have demonstrated value.
8. Strengthen future-time, unseen-asset, confidence-interval, drawdown and cost-sensitivity evidence before any production promotion.
9. Finish operational paper soak and reconciliation. Live execution remains a separate future design/review.

## 9. New-chat continuation prompt

Start the next chat by reading this handover file and the current PR/Actions state. Do not repeat the full repository audit. Continue from the first unfinished item in section 8, commit each coherent change on a disposable branch, update this handover/change history as work progresses, and keep production routing and trading paper-only.
