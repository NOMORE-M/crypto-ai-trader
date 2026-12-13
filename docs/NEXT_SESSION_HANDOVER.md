# Next-session handover — Crypto AI Trader

**Last updated:** 13 December 2026 (Sydney)  
**Purpose:** Continue the upward-surge-first research and engineering work without repeating the repository audit.

## 1. Current GitHub state

- Permanent integration branch: `main`.
- PR #46 — sequence-validated Spot depth capture — merged as `547413e96ec6fd55a48ab5f24831234cce500b15`.
- PR #47 — research-only first-third early-surge target and held-out timing diagnostics — merged as `f21c8002cb8ba0831ada1f7c1270b6021a497674`.
- PR #48 — research-only early-surge classifier — merged as `e9aa287af1ae8bce6ea31bf1c3ba35cd2a803dba`; latest PR-head CI passed Ruff, strict mypy and pytest on Python 3.11 and 3.12, plus the PR history check. Post-merge `main` quality CI also passed.
- PR #49 — research-only first-passage directional barrier labels — merged as `4ac8bfa62105c4be7324336530e3779b8fe8cdab`; the history workflow finalized `main` at `b301969131aab7364227f5450674154064391d4b`, and post-merge quality CI passed on Python 3.11/3.12.
- PR #50 — four-class directional barrier research head — merged as `608f119c424ecc668c71e65919d6cb83533cbf75`; merge-history finalized `main` at `af54374cb394381bc11f9c25cfac18b739a981a6`, and post-merge Ruff, strict mypy and pytest passed on Python 3.11/3.12.
- PR #51 — expanding-window/unseen-instrument first-passage evaluation — merged as `745e58299b83dd66f27142a0567cac3618f950ea`; merge-history finalized `main` at `16d51d5b1a61f585204e9839e8ed393ad1da876a`, and post-merge Ruff, strict mypy and pytest passed on Python 3.11/3.12.
- PR #52 — matched first-passage vs terminal-direction comparison — merged as `f096f423bb900a46a96c22ba3651eea474dec5fc`; merge-history finalized `main` at `dd0a5c6483667c47b624605d446975def8517687`, and post-merge Ruff, strict mypy and pytest passed on Python 3.11/3.12.
- PR #53 — paired barrier comparator stability diagnostics — merged as `2a52a44ed3c3012699993b1c08c3293605a285a4`; merge-history finalized `main` at `88facca90ea6fc5ab2bebdd419b263459277e3ea`, and post-merge Ruff, strict mypy and pytest passed on Python 3.11/3.12.
- PR #54 — held-out LONG outcomes by LOWER_FIRST risk score — merged as `1746bc3f333f43ccb090e16db1d33fdd4084caf4`; merge-history finalized `main` at `1e7bcaab7d84ded623a8860a4d87fe6c46bcd319`, and post-merge quality CI passed.
- PR #55 — pooled LONG protective-path risk-band aggregation — merged as `a0485538e423b07e5c07923b38da18dec67e37b4`; merge-history finalized `main` at `25eff402ab56eccdfddf65ddf1620aa62a03e6a1`, and PR-head CI passed Ruff, strict mypy and pytest (371 passed, 1 skipped) on Python 3.11 and 3.12.
- PR #56 — LONG-risk band stability by time window and held-out asset group — merged as `10d726e83696d4d4dc81b08f38a26dd30f209483`; merge-history finalized `main` at `b48b3003ae987bd1a5c4a148d19511e5aaf822c0`, and post-merge Ruff, strict mypy and pytest passed on Python 3.11/3.12.
- PR #57 — ordered LOWER_FIRST risk-band consistency — merged as `c44b2914fb2b21f4bd83a25ca19c5d3994d52afe`; merge-history finalized `main` at `8aba946c7bf24512ceb1bac5488645ae799b928e`, and PR-head plus post-merge Ruff, strict mypy and pytest passed on Python 3.11/3.12 (377 passed, 1 skipped per version).
- PR #58 — Spot-flow sell-absorption candidate — merged as `0cc1ffac679ab25402c6a56d308041a40d9a0816`; it adds a v7 point-in-time 3/5/15/60-bar interaction of aggressive sell quote-notional pressure and same-window downside price impact. This remains an unvalidated research feature, not a production signal; PR-head Ruff, strict mypy and pytest checks passed.
- PR #59 — configurable paper open-position limit — current workspace `feat/configurable-paper-position-limit`; makes the independent risk-gate cap configurable without weakening the other risk checks. Pending PR/CI.
- The disposable branch `feat/early-entry-outcome-research` is merged (PR #47). Older merged workspaces include `feat/sequence-correct-spot-depth` (PR #46), `feat/spot-microstructure-capture` (PR #45), and `fix/economic-promotion-evidence` (PR #44).

Repository settings currently have `delete_branch_on_merge=false`. The available GitHub connection supports branch creation and merge but does not expose branch deletion or repository-setting mutation. Merged workspace branches therefore remain until removed in GitHub's Branches page; keep `main` and any open PR branch.

Every PR targeting `main` must update `docs/CHANGE_HISTORY.md` with its own `PR #N` entry. The merge-history workflow fills in the actual UTC merge date and commit after merge.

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

The owner's four local SQLite databases were not accessible during this review. Do not claim that the model has a profitable edge based on source code or synthetic CI fixtures.

The last owner-provided runtime checkpoint in README/runbook was an older 1-minute series and an obsolete training summary; it showed `model_ready=false`. It is **not** evidence that current surge-label v4 / sampling v5 models have trained and promoted successfully on the new 5-minute dataset.

Outstanding local proof:
1. Confirm the 5-minute 60,000-candle bootstrap has actually run. The old 1-minute data is a separate timeframe series and does not count.
2. Run fresh scheduled training on current `main`; verify label v4, feature v7 and sampling v5 in the training summary.
3. Inspect per-horizon raw labels, non-overlapping examples, purged windows, early positive/negative counts, first-passage class counts and candidate rejection reasons.
4. Enable the bounded feature-ablation study for one horizon and record `early_surge_research_head`, `directional_barrier_research_head` and the `spot_flow` feature-family ablation. For the merged PR #58 feature, compare the Spot-flow feature group on identical purged partitions, record sell-absorption column coverage and early-surge held-out metrics, and include after-cost results. For repeated barrier work, preserve the nine-fold class calibration/comparison and LONG-risk band diagnostics; missing spread or feature evidence stays unavailable, not zero.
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

1. Complete PR #59 on `feat/configurable-paper-position-limit`: run Ruff, strict mypy and pytest on Python 3.11/3.12; merge only after the required checks pass.
2. Remove merged disposable branches after verifying PR #44–#58 are in `main`; keep only `main` and current unmerged workspaces. Automatic deletion is not currently enabled.
3. Run the owner-PC data/training audit on current feature definition v7, after enabling Spot microstructure capture for a small explicit watchlist and allowing complete forward-only buckets to accumulate. Compare the Spot-flow feature group and inspect actual absorption coverage before assessing any model lift. Check actual absorption coverage before assessing any model lift.
4. Run the nine-fold expanding-window/unseen-instrument barrier study on actual 5-minute history. Require stable calibration and classwise metrics across folds; use the matched comparator to see whether first-passage `P(LOWER_FIRST)` adds to terminal-direction `P(down)` on the same held-out observations.
5. Inspect pooled, by-time-window and by-instrument-group LONG-risk bands. Verify that higher LOWER_FIRST bands correspond to worse protective-path outcomes across future windows/assets, with credible point-in-time spread coverage and after-cost results. Do not set a live/production filter from one test.
6. Inspect whether any single asset group, time window or regime dominates the result. Subgroup views are marginal summaries of the same crossed folds, not independent samples or confidence intervals.
7. Evaluate whether ambiguous rows should be excluded or treated conservatively for any binary downside-risk experiment; record the choice before training.
8. If results justify it, extend early and barrier heads to price structure, Spot flow, Spot depth and volatility on identical splits; only accept groups with repeatable incremental held-out and after-cost value.
9. Compare one constrained nonlinear challenger (e.g. shallow boosted trees) against the linear baseline only after targets/features demonstrate value.
10. Strengthen future-time, unseen-asset, confidence-interval, drawdown and cost-sensitivity evidence before any production promotion.
11. Finish operational paper soak and reconciliation. Live execution remains a separate future design/review.

## 9. New-chat continuation prompt

Start the next chat by reading this handover file and the current PR/Actions state. Do not repeat the full repository audit. Continue from the first unfinished item in section 8, commit each coherent change on a disposable branch, update this handover/change history as work progresses, and keep production routing and trading paper-only.
