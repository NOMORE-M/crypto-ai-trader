# Next-session handover — Crypto AI Trader

**Last updated:** Sunday, 13 December 2026 (Sydney)  
**Purpose:** Resume from the current integrated release. The immediate milestone is operational validation and a recorded paper soak; do not start another feature stream until the current runtime evidence is collected.

## 1. Current GitHub state

- Permanent integration branch: `main`.
- PR #60 — `fix(market): honor verified inactivity during live analysis` — merged as `2aed452e585627805d333284b162aef0637a9c85`. The analysis path now passes persisted exchange-verified inactive intervals into live candle-quality validation. The regression tests accept fully verified inactivity as a warning and continue to reject unverified gaps.
- PR #61 — `ui: refresh local paper-trading dashboard` — merged as `57593ba061af2af3983627ff533b71dfdaddd5d4`. It added the responsive local read-only dashboard and bundled `dashboard.html` asset.
- PR #62 — `ui: add dedicated dashboard pages and clearer status colours` — merged as `6640019dbd21eeb9fdaba7b2dc9d5d35f403f35f`. The dashboard now has separate Overview, Portfolio, Open Positions, Closed Positions, Activity, Learning and Integrity pages; P/L and runtime-health states are colour-coded. The exact PR-head CI passed on Python 3.11 and 3.12 (386 passed, 1 skipped per version); post-merge quality CI run 774 also passed on both versions.
- The latest `main` tip after merge-history finalisation and the PR #62 history link is `d72812c070a5b9790b7e7b2d4f0a4b04c54fed5b`. Post-merge quality workflow run 775 passed on Python 3.11 and 3.12.
- The current remote branch list contains only `main`. Keep future work on short-lived branches and merge through pull requests; every PR must update `docs/CHANGE_HISTORY.md`. The merge-history workflow fills in the final timestamp and merge commit.

The latest local checkout confirmation predates PR #62: the owner's `~/GitHubTraderBot` checkout was on `main` at `083e369` after PR #61, with the working tree clean apart from three preserved untracked backup files. The existing stash was also retained. Before the next runtime session, fetch and fast-forward local `main` to the current GitHub tip `d72812c`; preserve those backups, stash and all active data.

## 2. Project objective and safety boundary

Primary objective: find assets while they are still relatively cheap to enter, before a sustained upward move, and exit under a realistic LONG paper protective path. A conventional late breakout signal is not equivalent to an early accumulation signal.

Secondary objective: identify downside risk / SHORT conditions as a separate research problem. The production direction classifier remains based on terminal horizon return and does not establish short-strategy expectancy. PRs #49–#53 build research-only first-passage labels, classifier, repeated time/asset evaluation, matched terminal-direction comparison and descriptive fold-consistency diagnostics. PRs #54–#57 add descriptive LOWER_FIRST risk-band audits of LONG protective-path outcomes. PR #58 also returned to the primary upward-surge objective with a research-only sell-absorption proxy. Neither stream changes production routing or enables short execution.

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
- Market feature definition version 7 on `main` following PR #58.
- Calibration method version 2.
- Outcome sampling method version 5.
- Default market candle interval 5m; default forecast horizons begin at 15m and extend through 24h.
- Historical bootstrap target is 60,000 closed 5-minute candles (about 208.3 days); live inference history is up to 1,000 closed 5-minute candles.

The production baseline remains a regularised linear model with separate terminal-direction, upward-surge and LONG strategy-return outputs. Every horizon has its own artifact and promotion state. LONG paper proposals require calibration, a surge threshold, expected return beyond estimated costs and independent risk approval. Spot instruments do not support short opening.

Model promotion currently requires at least five selected surge-threshold signals, complete point-in-time spread coverage for selected signals, and positive estimated mean strategy return after fees, slippage and spread, alongside statistical/calibration gates. Treat this as a minimum evidence gate, not proof of profitability.

PR #58 added a v7 Spot-flow sell-absorption candidate from already captured aggTrade data. Its windowed score is available only when buyer/seller quote notionals are complete and price candles exactly align to the flow buckets. It is research-only and has no separate runtime toggle; it enters the existing `spot_flow` feature-family ablation.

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

PR #49 adds a separate first-passage outcome label:
- `UPPER_FIRST`, `LOWER_FIRST`, `NEITHER` and `AMBIGUOUS` describe which of configurable +5% / -6% barriers is reached first.
- Entry is the next completed candle open; a later candle opening gap through a barrier is timestamped at that open relative to entry. The entry candle itself cannot gap through a barrier measured from its own opening price.
- If one OHLC candle touches both barriers, ordering is unknown and the outcome is kept as `AMBIGUOUS`, not assigned directionally.
- A batch labeler validates the candle history once, checks each forward outcome window, and omits incomplete trailing horizons.
- This remains research-only; it does not change the terminal direction label, surge-label v4, model routing, decision rules or execution.

PR #50 adds the four-class first-passage classifier:
- Barrier outcomes are attached to historical examples only when `APP_MODEL_FEATURE_ABLATION_ENABLED=true`; ordinary scheduled training does not calculate these extra research labels.
- The softmax head fits normalisation and weights on training rows only, calibrates temperature on an earlier purged validation subset, and audits each class on later validation rows.
- Any missing training class prevents fitting; any class missing from the validation fit/audit leaves the head explicitly uncalibrated. `NEITHER` and `AMBIGUOUS` remain distinct.
- The held-out report contains multiclass Brier/skill, log loss, confusion matrix, macro recall and class-wise Brier, precision, recall and average precision, including explicit `LOWER_FIRST` diagnostics.
- The head is metrics-only: no artifact, model registry record, promotion, production routing, SHORT proposal or execution.

The opt-in fixed-split workflow performs six surge-feature fits plus the binary early-surge and four-class barrier research heads: up to eight fits per selected horizon. The repeated barrier study adds nine more fits, and the optional matched terminal-direction baseline adds another nine. The full controlled workload can therefore reach 26 fits per selected horizon when all switches are enabled. All switches remain disabled by default and the horizon count is bounded by `APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS`.

PR #51 adds repeated future-window and unseen-instrument evaluation:
- Three expanding chronological test windows are crossed with three deterministic balanced instrument groups, yielding nine folds per selected horizon. Every asset group is tested in every time window.
- Each fold trains and calibrates on non-held-out instruments only, and tests on its disjoint held-out instrument group in a later time window.
- Training outcomes reaching validation start and validation outcomes reaching test start are purged. Test windows progress forward without overlap.
- The training partition alone is evenly thinned per instrument to at most 4,000 rows per fold by default; validation and test rows are left intact at natural prevalence.
- Every fold reports sample counts, held-out instruments, boundaries, purged rows, calibration status and held-out metrics. Only calibrated folds contribute to aggregate metrics; all abstentions remain visible.
- The aggregate report includes pooled class counts/confusion matrix and mean Brier/skill, log loss, accuracy, macro recall and class-wise metrics, including LOWER_FIRST average precision.
- The scheduled study is separately disabled by default. It requires APP_MODEL_FEATURE_ABLATION_ENABLED=true and APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED=true. The second setting adds nine barrier fits per selected horizon; use one horizon initially.
- It creates no artifact or registry row and is not consumed by production inference, model promotion, LONG/SHORT decisions or execution.

PR #52 adds a matched terminal-direction baseline to each calibrated barrier walk-forward fold:
- It trains the existing three-class terminal-direction model on the same per-fold capped training rows, using the original terminal-close labels and its own purged validation calibration/audit.
- It scores only the independently calibrated terminal model's `P(down)` against the identical held-out `LOWER_FIRST` labels used by the barrier model.
- Each completed paired fold reports AP, Brier, Brier skill against the training-fold `LOWER_FIRST` prior, log loss, mean `P(down)`, and the baseline's native three-class directional Brier/calibration counts.
- It reports barrier-minus-baseline AP and Brier deltas on the same observations. Positive AP delta and negative Brier delta favour the first-passage head; neither represents strategy return.
- An uncalibrated terminal-direction model is explicitly marked and excluded from paired aggregation. It is never replaced with raw/uncalibrated probabilities.
- The third opt-in setting is `APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION=true`; it requires feature ablation and the walk-forward flag. It adds nine extra candidate fits per selected horizon.
- This is a prediction comparison only. It does not register or promote either research candidate, alter production routing, or authorize a short/long trade.

PR #54 adds a held-out LONG protective-path audit by calibrated `P(LOWER_FIRST)` band:
- Uses fixed 20-percentage-point score bands ([0.0,0.2), ... [0.8,1.0]); it does not select a trading threshold or create a LONG veto rule.
- Reports each band's test sample count, mean predicted downside-first probability, observed LOWER_FIRST count/prevalence, and the existing simulated LONG protective-path gross return and positive-return rate.
- Also reports mean adverse/favourable excursion and stop-loss/trailing-stop/horizon-expiry counts, to show how downside-risk score relates to the actual protective exit path.
- After-cost results subtract configured round-trip fees and slippage plus point-in-time spread, and are reported only where spread is finite, non-negative and available. Missing spread is not imputed; coverage is explicit.
- The audit is emitted only when the barrier head passed its validation calibration checks. Uncalibrated heads explicitly skip the risk-band report.
- This is a held-out diagnostic only. It does not alter production entry policy, produce an automatic short, or prove profitability. Check all folds, future windows and asset groups on real 5-minute data.

PR #55 pools those fixed score bands across calibrated folds:
- Probability/prevalence and adverse/favourable excursion are weighted by test-row count in each band.
- Gross protective-path return and positive rate use only rows with a simulated strategy outcome.
- After-cost return and positive rate use only rows with an observed finite, non-negative point-in-time spread; missing spread and missing strategy outcomes are not imputed.
- Positive-return counts are summed exactly from fold counts, exit reasons are summed, and fold contribution/sample support are explicit for each band.
- Uncalibrated/unavailable fold audits are counted but excluded from pooled outcomes. The pooled result is a descriptive summary of the same held-out observations, not another independent test or a threshold-selection procedure.

PR #56 adds marginal stability views to that pooled audit:
- Re-pools the same fixed bands independently for each of the three expanding future-time windows and each of the three held-out instrument groups.
- Reports high-minus-low differences between the [0.8,1.0] and [0.0,0.2) bands for observed LOWER_FIRST prevalence, LONG gross mean return and after-cost mean return.
- A missing extreme band or missing strategy/spread evidence leaves the contrast unavailable; it is not imputed.
- These are overlapping descriptive views of the same crossed folds, not independent samples, confidence intervals, significance tests or entry thresholds.


PR #57 adds descriptive monotonicity checks across all five bands:
- Observed LOWER_FIRST prevalence is expected to be non-decreasing as the probability band rises.
- LONG protective-path gross and after-cost mean returns are expected to be non-increasing.
- Per metric, the report shows available bands and sample support, all ordered-pair comparisons, consecutive-bin comparisons, agreement counts/rates and strict-order counts.
- A metric with fewer than three supported bands is marked `insufficient_band_support`; missing bands are not interpolated. The overall summary is `partially_available` when only some metrics meet support.
- The same check is reported for the overall pooled data and each time-window/held-out-asset subgroup. These are descriptive checks over overlapping observations, not independent samples, confidence intervals or significance tests.

PR #53 adds descriptive paired-comparator stability diagnostics:
- Summarises mean, median, minimum and maximum barrier-minus-terminal-direction AP and Brier deltas.
- Counts folds where the barrier model is better, terminal direction is better, or they tie. AP is better when the delta is positive; Brier is better when the delta is negative.
- Provides marginal breakdowns by expanding time window and by held-out instrument group, so a mean gain concentrated in one regime or asset group is visible.
- These are descriptive robustness statistics, not confidence intervals or significance tests. The nine crossed folds share expanding training history and repeat asset groups across time windows; do not treat them as nine independent observations.
- If a future inferential result is needed, design a separate block/cluster procedure that accounts for repeated instruments and overlapping time histories.

## 5. Market data and features

- Binance Spot is the only shipped exchange adapter.
- PR #45 added opt-in `aggTrade` and `bookTicker` capture for an explicit watchlist of at most ten Spot symbols. It is forward-only; it does not reconstruct old historical trades or quotes.
- PR #46 added opt-in `@depth@100ms` capture, bounded REST snapshots, update-ID sequencing, resynchronisation after gaps and complete-bucket-only depth features. Stale or unsynchronised depth is unavailable, not zero.
- Spot flow/depth capture is disabled by default. Enabling it creates a forward-only dataset; no historical backfill is available.
- Price-structure, flow, volatility and depth features are versioned and their predictive value still needs grouped ablation on the owner's real data.
- Cross-asset BTC/ETH relative strength and breadth, seasonal relative volume, CVD/large-trade distribution and a true downside barrier remain research opportunities, not accepted model inputs.
- A feature being implemented does not guarantee it is populated historically and point-in-time available in both training and live inference.
- PR #58 added `spot_flow.microstructure_sell_absorption_score_{3,5,15,60}_bars`, computed only from complete flow notionals and an exactly time-aligned price window. It remains unavailable (`None`) when the flow or corresponding price window is incomplete/misaligned. It is a candidate proxy, not proof of hidden buyers or an impending reversal.

## 6. The most important missing evidence

GitHub cannot inspect the owner's local SQLite stores or current running process. Do not infer local data quality, model readiness or profitability from source code, GitHub CI, synthetic fixtures or dashboard startup alone.

Latest owner-provided local observations from 13 December 2026:

- The active local checkout was last confirmed on `main` at `083e369` (after PR #61); it has not yet been confirmed at the latest GitHub `main` tip `d72812c`.
- The last reported application startup was at 06:25:44 UTC, logging the loopback dashboard URL `http://127.0.0.1:8765`. This confirms startup only; no subsequent cycle log or dashboard/API snapshot was supplied to prove sustained normal operation.
- A training attempt completed at 05:44:43 UTC with status `candidate_rejected`, 8 candidates and 0 promoted. This is an evaluation outcome, not by itself a runtime failure. The owner has not yet supplied the corresponding full training payload proving the current label/feature/sampling versions, per-horizon evidence and rejection reasons.
- A previous local bootstrap report listed 540 instruments accounted for (526 target-met, 14 available-history-exhausted and 0 pending). Re-check the active 5-minute series in `/api/history-bootstrap`; do not assume an older timeframe's coverage proves the current series is ready.
- The active local database directory is `/mnt/archive/crypto-ai-trader/data`; the four configured stores are market data, application, model registry and paper trading. GitHub CI does not validate these local files.

The most important remaining proof is operational: demonstrate that ordinary scheduler cycles continue after PR #60 without recurring unresolved-candle-gap failures; that the protective-exit monitor remains healthy; that candle/bootstrap state progresses; and that paper-ledger reconciliation stays consistent. Then complete and record a continuous 72-hour paper soak using the latest merged `main`.

After the soak, inspect a fresh training run on the real 5-minute dataset. Verify `surge_label_version=4`, market feature definition v7 and `outcome_sampling_method_version=5`; inspect each horizon's sample counts, calibration, selected-signal spread coverage, after-cost metrics and candidate rejection reasons. A candidate rejection or `NO_TRADE` is acceptable when evidence is insufficient. Never weaken the existing promotion gates to force readiness.

Outstanding local proof, in priority order:

1. Update the owner's checkout to latest `main` and verify the dashboard's separate pages render.
2. Capture fresh `/api/health`, `/api/cycles`, `/api/history-bootstrap`, `/api/training`, `/api/models`, `/api/portfolio` and `/api/reconciliation` evidence. Confirm the PR #60 live-analysis fix is exercised by normal cycles.
3. Complete the continuous 72-hour paper soak and preserve timestamped checkpoints.
4. Stop cleanly, run the exhaustive SQLite maintenance check against the actual active data directory, and create and verify a coordinated four-store backup on a separate destination.
5. Review a fresh real-data training report and historical point-in-time spread coverage before starting any optional one-horizon feature-ablation experiment.

Never move, delete, rebuild or substitute the four SQLite stores during a code update. The local HDD database paths are owner configuration. Do not upload the databases or paste credentials into GitHub issues, logs or chat.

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
# Optional; adds nine more barrier-model fits on repeated time/asset holdouts.
APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED=true
# Optional; adds nine calibrated terminal-direction baseline fits for same-test comparison.
APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION=true
```

Run the local application and inspect:
- `http://127.0.0.1:8765/api/training`
- `http://127.0.0.1:8765/api/models`

Preserve the complete `feature_ablation_results` payload with training ID, code commit, timeframe/horizon and train/validation/test counts. Inspect the early-surge and four-class barrier research outputs. For the merged PR #58 feature, inspect the `spot_flow` ablation, v7 feature coverage and the held-out early-surge/after-cost deltas with and without the flow family; do not infer feature value from synthetic tests. Preserve the walk-forward and risk-band diagnostics for downside research, with missing evidence left unavailable. Restore `APP_MODEL_FEATURE_ABLATION_ENABLED=false` after the controlled run.

If using one microstructure feed across a full 60,000-candle history, the observation cap may need to be 60,000 per instrument. If both flow and depth feeds are enabled, it may need to be 120,000. Do not increase the cap or enable capture blindly; review RAM, database growth, watchlist size and Binance request weight first.

## 8. Next work, in order

1. **Synchronise the local runtime checkout.** In `~/GitHubTraderBot`, fetch and fast-forward `main` to `d72812c`. Keep the existing `.env`, preserved backup files, stash and active HDD databases unchanged.
2. **Verify the dashboard and safety boundary.** Hard-refresh `http://127.0.0.1:8765`; confirm Overview shows only Overview, and Portfolio, Open Positions, Closed Positions, Activity, Learning and Integrity each show only their own page. Confirm paper mode, live execution locked and the new green/amber/red status treatment. Check `/api/health` still reports `trading_mode=paper` and `live_trading_enabled=false`.
3. **Validate normal runtime cycles after PR #60.** Confirm cycle timestamps advance, error counts are understood and not persistently rising, verified inactive intervals are accepted as warnings, unverified gaps still block analysis, and the protective-exit monitor is running without accumulating errors. Stop and investigate if reconciliation is inconsistent/unavailable or unresolved market-data errors persist.
4. **Run and record the formal 72-hour paper soak.** Start the observation window only after the latest `main` is running. Record the UTC start/end, commit SHA, health/cycle snapshots, 5-minute bootstrap coverage, training status and versions, model registry states, candle growth and paper reconciliation at regular checkpoints. This is a stability test, not a profitability test or a requirement to generate trades.
5. **Perform the offline storage audit and backup.** After the soak, stop the application cleanly. Run `python -m crypto_trader.sqlite_maintenance check --data-dir /mnt/archive/crypto-ai-trader/data`, then create a coordinated backup to a new separate-disk destination and run `verify-backup`. Keep all four stores from the same backup generation together.
6. **Audit fresh model evidence on actual 5-minute data.** Verify surge-label v4, market-feature definition v7 and outcome-sampling method v5, then inspect the per-horizon training counts, purged windows, calibration, selected-signal spread coverage, after-cost metrics and promotion rejections. A horizon without complete evidence remains NO_TRADE.
7. **Only then run bounded research.** If data coverage and resource capacity justify it, enable the feature-ablation study for one horizon, compare feature groups on identical purged partitions and preserve the complete report. Restore all research-only flags to `false` afterwards. Keep the repeated nine-fold studies disabled unless a separate controlled run is explicitly planned.
8. Continue research into Spot-flow/absorption, price structure, depth and downside barriers only when real-data held-out evidence justifies it. Subgroup comparisons remain descriptive; missing spread or feature evidence is unavailable, never zero.
9. Do not weaken calibration, spread-coverage, after-cost, drawdown or independent risk gates. Paper P/L and simulated fills do not establish future profitability. Live execution remains out of scope and requires a separate owner-approved design and review.

## 9. New-chat continuation prompt

Start the next chat by reading this handover file and the current PR/Actions state. Do not repeat the full repository audit. Continue from the first unfinished item in section 8, commit each coherent change on a disposable branch, update this handover/change history as work progresses, and keep production routing and trading paper-only.
