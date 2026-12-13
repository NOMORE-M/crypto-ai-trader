# Next-session handover — Crypto AI Trader

**Last updated:** Monday, 14 December 2026 (Sydney)  
**Purpose:** Continue from the current integrated release. The immediate milestone is a documented 72-hour paper-runtime soak, followed by storage integrity/backup and evidence-based model investigation.

## 1. Current GitHub state

- Permanent integration branch: `main`.
- PR #60 — `fix(market): honor verified inactivity during live analysis` — merged as `2aed452e585627805d333284b162aef0637a9c85`. The analysis path now passes persisted exchange-verified inactive intervals into live candle-quality validation; fully verified inactivity is accepted as a warning and unverified gaps remain rejected.
- PR #61 — `ui: refresh local paper-trading dashboard` — merged as `57593ba061af2af3983627ff533b71dfdaddd5d4`. It added the responsive local read-only dashboard and bundled `dashboard.html` asset.
- PR #62 — `ui: add dedicated dashboard pages and clearer status colours` — merged as `6640019dbd21eeb9fdaba7b2dc9d5d35f403f35f`. The dashboard has independent Overview, Portfolio, Open Positions, Closed Positions, Activity, Learning and Integrity pages, with colour-coded P/L and runtime-health states. PR-head and post-merge quality checks passed on Python 3.11 and 3.12.
- PR #63 — `docs: refresh operational handover and next-stage checklist` — merged as `35605d7ebc1f5259eddf7ca1985c44c9c785f71e`; merge-history finalisation and PR-link correction advanced `main` to `bc83759bb93d164ae961189ad6780621d8f52aaf`. PR-head change-history, Ruff, mypy and pytest passed on Python 3.11 and 3.12; post-merge quality run 778 passed on the exact `bc83759` tip on both versions.
- PR #65 — `Improve probability calibration temperature search` — merged as `3d3098f965278751a97a473949e1f4ce6f8bd529` on 13 December 2026 at 15:28:53 UTC. The final PR head `f300c32` passed change-history validation, Ruff, strict mypy and pytest on Python 3.11 and 3.12. It adds an 81-point logarithmic temperature search over 0.1–10, calibration method v3 and the artifact-validator compatibility fix.
- PR #66 — `Expose per-horizon calibration failure diagnostics` — merged as `da2c021286275309a5b24d52231fb734c80ea495` on 13 December 2026 at 15:35:34 UTC. Final-head CI run #789 passed change-history validation, Ruff, strict mypy and pytest on Python 3.11 and 3.12. It adds fit/audit counts, calibration scoring metrics, temperature-boundary indicators and explicit rejection reasons to `/api/training`; calibration and promotion gates are unchanged.
- Latest owner-confirmed local checkout snapshot (13 December): `~/GitHubTraderBot`, branch `main`, commit `bc83759`, with three preserved untracked backups: `.env.backup.20261212-035855`, `.env.backup.20261212-035902` and `src/crypto_trader/trading_execution.py.backup`. Remote `main` has since advanced to `f183593` after PRs #65 and #66; the local checkout has not yet been confirmed at that newer tip. Preserve all three backups during the next local sync.
- Current remote branch inventory during this handover update: `main` and `docs/calibration-diagnostics-handover`. The calibration and diagnostics branches were removed after PRs #65 and #66 merged. The documentation branch is disposable after PR #67 is merged. Every PR must update `docs/CHANGE_HISTORY.md`; merge-history finalisation fills in the UTC timestamp and merge commit.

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
- Calibration method version 3 after PR #65.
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

## 6. Latest owner-PC runtime and model checkpoint

The owner supplied a complete local terminal/API snapshot on **13 December 2026 at approximately 10:54:21 UTC** after synchronising the checkout to `bc83759`. These are owner-reported local measurements; GitHub Actions does not inspect the local databases or runtime.

### Runtime and market-data health

- Checkout: `main` at `bc83759`, matching `origin/main`. The only reported untracked files are the three preserved backups listed in section 1; do not remove or overwrite them.
- `/api/health`: scheduler running; protective-exit monitor running at 5-second intervals with 2,353 checks and 0 errors; `trading_mode=paper`; `live_trading_enabled=false`; `model_ready=false`.
- The latest cycle completed at `2026-12-13T10:54:15Z`: 540 discovered instruments, 50 selected and processed, 400 `NO_TRADE` decisions, 0 directional decisions, 0 orders submitted and 0 cycle errors.
- The 50 records returned by `/api/cycles` all had status `completed` and `error_count=0`. They span approximately 10:08:34–10:53:49 UTC (about 45 minutes), with 50 instruments processed and 400 `NO_TRADE` decisions per cycle. This is a useful clean initial sample, **not** a 72-hour soak.
- Five-minute bootstrap: `completed`, 540 instruments accounted for, 404 `target_met`, 136 `available_history_exhausted`, 0 pending, target 60,000 candles per instrument. Available-history exhaustion is a distinct disposition and is not the same as target-met.

### Latest scheduled training and model state

Training ID `c73f0f75b2b74857b6b99e65bd63edb1` ran from 05:25:19 to 05:44:43 UTC and completed with `candidate_rejected`: 30 instruments considered and with history, 8 candidates registered and 0 promoted. Compatibility versions were surge label v4, feature schema v3, market feature definition v7, calibration method v2 and outcome sampling v5. Feature ablation and the repeated directional-barrier walk-forward study were disabled.

| Horizon | Labelled / non-overlapping examples |
|---|---:|
| 15m | 51,783 |
| 30m | 51,121 |
| 1h | 49,657 |
| 4h | 24,229 |
| 8h | 15,749 |
| 12h | 9,630 |
| 18h | 6,818 |
| 24h | 5,290 |

All eight newly registered horizon candidates had `selected_signals_with_spread=0`; estimated net strategy return was unavailable for every horizon. Held-out signal counts were also below minimum on several horizons, and surge Brier skill was below its minimum on 15m, 30m, 1h, 8h and 24h. The 15m candidate additionally failed probability calibration and minimum calibration-class support. Some longer horizons had positive Brier skill, but they still failed the spread/after-cost evidence gate. This is an expected fail-closed rejection, not a reason to relax any promotion gate. The candle-only historical path does not itself supply historical point-in-time bid/ask spread.

### Per-horizon calibration diagnostics — merged PR #66

The merged implementation adds `calibration_diagnostics_by_horizon` to the persisted `/api/training` result. Each horizon reports:

- Upward-surge training, purged-fit and untouched-audit sample counts, with positive/negative class counts for each partition.
- Fit rows removed because their outcome windows overlapped the later audit period.
- Audit ECE, Brier score and log loss; fit Brier before/after temperature selection.
- Selected binary and directional temperatures, the searched range and whether the optimum hit either endpoint.
- Separate LONG/SHORT/NO_TRADE fit/audit support and one-vs-rest ECE for direction.
- Explicit fail-closed rejection codes, so class support, partition size and ECE failures are distinguishable.

The earlier fit partition alone selects temperature. Later-audit metrics are diagnostic only and do not tune the model. PR #66 does not change the calibration threshold, class-support requirements, promotion gates, routing or execution. The owner-PC training run above predates calibration v3 and this diagnostics payload; a fresh local training run is required to collect these fields.

### Paper portfolio and ledger

At the same snapshot, the simulated USDT account had initial funding of 10,000, cash of approximately 9,487.06, equity of 9,980.40 and total P/L of -19.60 USDT (-0.196%). Realised P/L was -12.20, unrealised P/L was -7.40 and recorded fees were 4.99 USDT. There were 10 open positions and 45 closed positions (13 positive and 32 negative realised outcomes). All 10 open positions had persisted stop-loss and horizon-exit values; their persisted market marks were approximately 4.5–6 seconds old at the snapshot. These are simulator/ledger observations, not evidence of future profitability or real-exchange fill quality.

`/api/reconciliation` reported `consistent=true` with an empty issues list: 831 orders, 100 fills, 65 positions, 200 ledger entries and 10 protective plans audited.

### What remains unproven

The 10:54 UTC snapshot is the **pre-soak operational baseline**. It does not prove the application will remain up for 72 hours or that the dashboard pages have been visually inspected in a browser. Record an explicit UTC soak start separately, keep the application on this verified commit, and collect regular checkpoints. After a continuous 72-hour window, stop cleanly, run the exhaustive SQLite integrity check against `/mnt/archive/crypto-ai-trader/data`, and create/verify a coordinated four-store backup on a separate destination.

After the soak and backup, investigate the missing point-in-time spread coverage with a bounded, forward-only data-collection plan and fresh real-data training. Do not infer spread as zero, and do not enable a broad microstructure watchlist without checking disk, RAM and request weight. Keep every horizon at `NO_TRADE` until its own existing calibration, sample, spread and after-cost promotion gates are met.

Never move, delete, rebuild or substitute the four SQLite stores during a code update. Do not upload the databases or paste credentials into GitHub issues, logs or chat.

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

1. **Synchronise the owner-PC checkout to current `main` after the documentation PR is merged.** The last owner-confirmed checkout is `bc83759`; remote `main` is now `f183593`. Inspect `git status` first, preserve the three untracked backups, and do not move, replace or rebuild the four SQLite stores.
2. **Run a fresh local training cycle using calibration method v3.** Inspect `/api/training.calibration_diagnostics_by_horizon` for all eight horizons. Determine whether each failure is caused by low training/fit/audit class support, calibration-partition purging, audit ECE or a boundary-hit temperature. Preserve the training ID, code commit, timeframe and complete report.
3. **Separate calibration failures from economic promotion failures.** The historical candidates had zero selected signals with point-in-time spread. A calibrated model can still be rejected economically. Build bounded forward-only spread capture for a small explicit watchlist only after checking disk, RAM, request weight and recovery behaviour; never impute missing spread as zero.
4. **Keep calibration changes evidence-led.** Compare the 81-point method with alternative calibrators only on identical time-purged partitions with an untouched later audit, natural class prevalence and sufficient per-class support. Do not tune on the audit set or change the existing thresholds to force a pass.
5. **Finish visual dashboard confirmation.** Confirm the Overview, Portfolio, Open Positions and Closed Positions pages each display only their own content, with the paper/live badges and status colours visible.
6. **Start and record the formal 72-hour paper soak.** The 10:54:21 UTC snapshot on 13 December 2026 is the pre-soak baseline, not a formal soak start. Record a separate UTC start and the exact verified `main` commit. Collect health, cycle, protective monitor, bootstrap, training/model and ledger checkpoints.
7. **After the continuous soak, perform offline storage integrity and backup.** Stop cleanly, run `python -m crypto_trader.sqlite_maintenance check --data-dir /mnt/archive/crypto-ai-trader/data`, then create a coordinated backup to a new separate-disk destination and run `verify-backup`. Keep all four stores from the same backup generation together.
8. **Only then run bounded feature and downside research.** Use identical purged partitions and natural class prevalence; review sell-absorption, Spot flow/depth, early-surge and first-passage outputs on real data. Restore all optional research flags to `false` after each controlled run.
9. Do not weaken calibration, spread-coverage, after-cost, drawdown or independent risk gates. Paper P/L and simulated fills do not establish future profitability. Live execution remains out of scope and requires a separate owner-approved design.

## 9. New-chat continuation prompt

Start the next chat by reading this handover file and the current PR/Actions state. Do not repeat the full repository audit. Continue from the first unfinished item in section 8, commit each coherent change on a disposable branch, update this handover/change history as work progresses, and keep production routing and trading paper-only.
