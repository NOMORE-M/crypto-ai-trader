# Crypto AI Trader

**Current project snapshot: 21 December 2026 (Sydney).** This README describes the current implementation and the latest confirmed owner-PC state. The dated record of merged work is maintained separately in [docs/CHANGE_HISTORY.md](docs/CHANGE_HISTORY.md).

## Purpose

A local-first cryptocurrency market-intelligence, upward-surge forecasting and paper-trading platform. It collects public market data, stores it locally, evaluates forecasts and manages a simulated portfolio.

**Operating boundary:** paper trading only. Live order execution is not implemented. Keep live trading disabled; no prediction or model-training result can change that boundary. No external logins, API keys or RPC tokens are to be used in the current research/development phase. Binance public Spot market data is available without authentication; private order/account APIs are a separate future phase.

## Current status

| Area | Current state |
|---|---|
| Application | Five primary production modules integrated on **main** |
| Market data | Binance Spot public REST/WebSocket adapter; dynamic discovery; optional ten-symbol aggTrade/depth watchlist and broad opt-in all-symbol bookTicker snapshots |
| Market coverage | Configurable quote-asset universe; Binance Spot is the only shipped exchange adapter |
| Historical data | Resumable 60,000-closed-5m-candle bootstrap target; UTC cadence and gap validation |
| Gap handling | Exchange-verified no-trade intervals stored separately; no synthetic candles |
| Forecasting | Eight independently evaluated upward-surge horizons |
| Decisions | LONG-only paper entries; otherwise NO_TRADE |
| Risk and execution | Independent risk gate, persistent paper ledger, 0.1% fee per executed fill, separate slippage, protective exits and reconciliation |
| Learning | Future-only labels, purged chronological evaluation, calibration, strict held-out promotion gates and opt-in research; paper-only candidate fallback is available without changing production promotion gates |
| Dashboard | Loopback-only dashboard with runtime health, market-data coverage, paper-ledger integrity, manual training and validated persistent controls for every non-secret environment setting |
| Live trading | Not implemented; remains locked |

### Code-audit finding — partial Spot flow fields (PR #239 merged)

- In `SpotMicrostructureFeatureProvider.calculate`, a completed bucket with a missing/invalid buyer or seller quote notional previously contributed zero to the running sum while the provider still emitted a quote-imbalance and buyer-fraction value from the remaining buckets. The sell-absorption composite already rejected the same partial window. Missing, malformed or negative trade counts were also converted to zero and included in a numeric count feature.
- PR #239 added regression coverage for missing, malformed and negative quote notionals and trade counts, requires complete valid values across the selected window for each derived feature, and advances market-feature definition compatibility from v10 to v11 so older artifacts cannot consume the changed semantics.
- The tests were authored before the implementation change in the PR branch history. Owner VMware validation passed on the exact tested PR head `8997d7dc5e027e0ef2ce146e95a7c5d63372323e` (Python 3.12.3): Ruff passed, mypy reported no issues in 14 source files, and pytest reported **566 passed, 1 skipped, 0 failed in 55.22s** with **82% coverage** (11,199 statements). The sole skip is the optional read-only Binance integration test at `tests/test_market_intelligence.py:3075`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. PR #239 was squash-merged as `b4b74ab275c2f782950c870698fd2a886d6471bc`.

### Issuer-verified bStocks split adjustments — 21 December 2026 (Sydney)

BTech Services Limited's individual public corporate-action disclosures, made on behalf of BTech Holdings Limited, establish the pre/post bStocks multiplier and issuer-reported `Adjustment Date & Time` for the three split events previously identified in Binance announcements. The issuer reports use Gulf Standard Time (GST, UTC+4).

| Instrument | Underlying action | Multiplier before → after | Issuer adjustment time (GST → UTC) | Pre-action → post-action price factor | Binance Spot resumption (UTC) |
|---|---|---:|---|---:|---|
| `SNDKB/USDT` | 8-for-1 forward split | 1 → 8 | 20 Nov 2026 06:59 → **02:59 UTC** | 0.125 | 20 Nov 2026 14:30 |
| `SNXXB/USDT` | 1-for-8 reverse split | 1 → 0.125 | 8 Dec 2026 13:23 → **09:23 UTC** | 8 | 8 Dec 2026 14:30 |
| `CYPHB/USDT` | 1-for-10 reverse split | 1 → 0.1 | 11 Dec 2026 08:29 → **04:29 UTC** | 10 | 11 Dec 2026 14:30 |

Issuer reports: [SanDisk bStocks / SNDKB](https://www.adgm.com/globalassets/market-disclosure/content/disclosure/disclosure-on-corporate-action-affecting-sandisk-bstocks_11_23_2026_06-29-50.pdf) (published 23 November); [Tradr 2X Long SNDK ETF bStocks / SNXXB](https://www.adgm.com/globalassets/market-disclosure/content/disclosure/disclosure-on-corporate-action-affecting-tradr-2x-long-sndk-etf-bstocks_12_14_2026_13-15-23.pdf) and [Cypherpunk Technologies bStocks / CYPHB](https://www.adgm.com/globalassets/market-disclosure/content/disclosure/disclosure-on-corporate-action-affecting-cypherpunk-technologies-bstocks_12_14_2026_13-17-54.pdf) (both published 14 December). Matching Binance notices: [SNDKB forward split](https://www.binance.com/en/support/announcement/detail/ec32e6657ae341b3b57f1b154c330c6d), [SNXXB reverse split](https://www.binance.com/en/support/announcement/detail/132fa53e22364ae894398952b56e779e), and [CYPHB reverse split](https://www.binance.com/en/support/announcement/detail/c1772bbe1c894676848286c854ce89f8).

The issuer adjustment time is distinct from Binance's 01:00 UTC eligibility snapshot and 14:30 UTC Spot trading resumption. The issuer time is the exact reported multiplier-adjustment time; 14:30 is the first resumed Spot trading observation. The pre-action → post-action price factor is not the bStocks multiplier and is recorded only as price-basis provenance; stored OHLC candles are not rewritten.

These are three verified positive events, **not** complete no-event coverage for these symbols, the bStocks subset or the full Binance Spot universe. The owner-local production catalogue has not been populated by this documentation update. Keep training disabled while the intended catalogue coverage remains unverified. No new model-accuracy, candidate-promotion or profitability result follows from finding corporate-action records.



### Continuation checkpoint — 21 December 2026 (Sydney)

- **GitHub merge checkpoint:** PR #239 merged at 2026-12-21 02:26:41 UTC as `b4b74ab275c2f782950c870698fd2a886d6471bc`; it was the latest code-bearing merge at the time of that earlier checkpoint. Documentation-only PR #240 merged at 02:28:49 UTC as `37a0b4560336a5f1d3a76b152d25a5387b16a433`, PR #241 at 02:32:21 UTC as `caf054de0ba5a7e69934189557cdc6970b0b8cc9`, PR #242 at 02:33:16 UTC as `19b2e545d7e7da99094d9da68c5da3923f996a0c`, PR #243 at 02:45:00 UTC as `a69c8be006a7054612d8e1fd3d18ee04fe49c2ee`, PR #244 at 02:46:37 UTC as `ddbf4fda6eed363d2bd6daa7e10d82d8ad6aac2c`, PR #245 at 02:47:36 UTC as `d98380213f9fc74269e7f0ac5ecdd62f4b3c8183`, and PR #246 at 02:48:39 UTC as `b8c2f452ea00244970df8a961363c54b4c2fb52a`, the current `main` tip at this checkpoint. PRs #180–#238 were documentation-only follow-ups; PRs #240–#247 are documentation-only. GitHub automatically deletes merged PR heads because `delete_branch_on_merge=true`; merged task branches #239–#246 are absent. The issuer-verified bStocks events remain positive-event evidence only and do not establish complete corporate-action coverage or model improvement.
- **Later same-day code merge and exact-head acceptance — PR #249:** PR #249 merged at 2026-12-21 03:27:54 UTC as `02087ab17e03b9bfcb2f9291ac28de7b36bffd03`, making it the current latest code-bearing merge. Owner VMware tested exact source head `e4fb77fdb0c30605b1dd63db058835aca5494f09` on Python 3.12.3: Ruff passed; strict mypy had no issues in 14 source files; pytest reported **570 passed, 1 skipped, 0 failed** in 42.08 seconds; coverage was **82%** (11,206 statements). The optional read-only Binance integration at `tests/test_market_intelligence.py:3105` was skipped. PR #248 was closed without merging after its earlier protective BUY-to-cover test failed; PR #249 includes the complete change set and the fix. The merged PR #249 branch was automatically deleted.
- **Latest owner-runtime process check — 21 December:** the read-only API probe to `127.0.0.1:8765` was refused; a separate process/listener check found no process matching the application and no listener on ports 8765, 8000 or 8080. No application process was started. Runtime settings, quote-capture freshness, training state, model registry and the active catalogue path therefore remain unobserved in this check; this is service unavailability, not evidence of data loss.
- **Earlier code-bearing VMware acceptance — PR #239 tested head:** owner-tested `8997d7dc5e027e0ef2ce146e95a7c5d63372323e` on Python 3.12.3. `ruff check src tests`: **All checks passed**; `mypy`: **no issues in 14 source files**; pytest: **566 passed, 1 skipped, 0 failed in 55.22s**; **82% total coverage** (11,199 statements). The one skip is `tests/test_market_intelligence.py:3075`, the optional read-only Binance integration requiring `BINANCE_PUBLIC_INTEGRATION=1`. The tested code was squash-merged as `b4b74ab275c2f782950c870698fd2a886d6471bc`. Hosted Actions were not used as the acceptance gate.
- **Earlier owner VMware sync and exact-main validation — PR #236, 21 December:** `git pull --ff-only origin main` fast-forwarded `~/GitHubTraderBot` from `0f80bfa` to `ea4eaaec788254dd4a76193ab4f6e63ba3158158` (PR #236 merge commit). The owner ran the README's single quality-suite command on Python 3.12.3: Ruff **All checks passed!**; strict mypy **no issues in 14 source files**; pytest **562 collected; 561 passed, 1 skipped, 0 failed in 53.13s**; coverage **82%** (11,194 statements; 1,965 missed). The one skip is `tests/test_market_intelligence.py:3018`, the optional read-only Binance integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. PR #237 is documentation-only and does not change the tested application code. The transcript does not include post-pull `git status --short`, so it does not re-confirm the current untracked-file inventory; preserve all owner-local files regardless. This is the owner-provided local result, not a hosted Actions result.
- **Owner archive training-window inventory — 20 December:** the read-only PR #177 report against `/mnt/archive/crypto-ai-trader/data` found 543 archived Binance crypto Spot USDT 5m symbols, each with a candidate review envelope for the configured 60,000-candle history, 21-candle minimum feature history, 480-candle lookback and 24h maximum horizon. The conservative interval was 2026-05-25 14:17:48.355 UTC through 2026-12-19 22:17:48.355 UTC. This is an archive-backed source-review superset, not the exact live-discovered or sampled training batch. A sufficient candle count/span does not prove candle continuity, exact sampled-window eligibility or corporate-action source completeness. The command was read-only; no owner database, WAL/SHM, catalogue or settings were modified.
- **Owner VMware sync and bStocks crosswalk — 20 December:** the owner fast-forwarded `~/GitHubTraderBot` from `a14741a996a71c8d4a7032ee4938c3930203e57b` to `54a8a1205de49e53986dbcb1598813356e72401d` with `git pull --ff-only origin main`. The supplied status output preserved the same four untracked owner files: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py`, and `src/crypto_trader/trading_execution.py.backup`. The read-only Binance `type=3` query returned 128 records, all 128 exact USDT Spot symbol matches in the 543-symbol archive, and zero type-3 symbols outside the archive. Every matched row showed chain ID 56 and a contract address. This positively identifies 128 current bStocks token/contract records in the archived market set. The 415 archive symbols without a type-3 match remain unclassified by this endpoint; do not label them ordinary crypto or infer historical non-bStocks status. This current crosswalk is not a historical address ledger and does not establish corporate-action event completeness. No local database, catalogue, settings, model artifact or untracked file was changed; the command did not run tests.
- **Owner-run BNB Chain probe — inconclusive and now discontinued:** the historical PublicNode attempt required a personal token (HTTP 403), the SolidRPC public endpoint rate-limited timestamp lookup (HTTP 429), and its keyless BSC `eth_getLogs` route rejected ranges above 25 blocks. No event logs were returned; these are inconclusive provider failures, not empty-event evidence. The credentialed RPC workaround is withdrawn under the owner's no-external-login constraint; do not request or set `BSC_RPC_URL`. Use public BscScan contract pages and official Binance notices only where accessible without registration. If event history cannot be verified from public pages, leave the catalogue gap unresolved.
- **Owner-local quote-snapshot audit — read-only SQLite evidence, 21 December (all stored times UTC):** using the configured `MARKET_DATA_DATABASE_PATH`, the `spot_quote_snapshot_5m` census began at 2026-12-16 05:45:14.047 UTC across 543 symbols. The first inventory counted 595,192 rows; subsequent counts were 596,818 and then 597,360 rows as capture continued. The latest identifier-format aggregation split 191,402 legacy timestamp-suffixed IDs (first 2026-12-16 05:45:14.047; last 2026-12-17 11:24:59.860) from 405,958 stable bucket IDs (first 2026-12-17 11:29:59.834; last 2026-12-20 15:44:59.812). This is consistent with the stable key introduced by PR #118 being used for post-rollout persisted captures; the endpoint does not expose the running process SHA.
- **Quote continuity and duplicate interpretation:** the five-minute bucket audit at its snapshot counted 1,040 distinct buckets from 1,270 possible between its first and last bucket: 230 missing slots, 205 gaps, longest gap 90 minutes, median interval five minutes, timestamps aligned, and 542–543 symbols in every captured batch. A later total query reported 1,041 distinct buckets; the gap totals were not recalculated after that later bucket appeared. A duplicate-group audit found 32,532 groups / 32,532 extra rows, with exactly two rows per repeated symbol/instrument/bucket, schema v1, and distinct external IDs and observation times. Sampled repeated groups use the legacy timestamp-suffixed ID format. The aggregate ID-format split places legacy-format rows before the first stable-ID row; however, duplicate groups were not separately cross-tabulated by ID format, so do not assert that every legacy duplicate has been isolated. PR #118 changed future writes to stable bucket IDs and explicitly left historical owner rows untouched. Do not delete or rewrite historical rows.
- **Observation-limit check:** the configured `APP_MODEL_TRAINING_MAX_OBSERVATIONS` value was 5,000. The per-symbol observation totals over the quote-capture interval remained at or below 1,099 in the supplied report, with zero shared/global rows in that interval; the training observation limit did not crowd out these quote snapshots.
- **Interpretation and next diagnostic:** the short forward-only quote window and missing five-minute slots explain incomplete historical spread availability; the current evidence does not establish why the collector missed those slots (runtime stops, restarts, host sleep or capture exceptions remain unseparated). Later persisted rows use stable bucket IDs, which supports the PR #118 idempotency behavior for those rows, but it is not a direct process-version attestation. Use the existing read-only `GET /api/quote-capture` for current `task_running`, `status`, `last_success_at`, `last_error_type` and `last_result`; do not restart the process merely to investigate. No database rows, runtime settings or training state were changed by these audits.
- **Follow-up live quote-capture status — 21 December (Sydney; API timestamps UTC):** the owner queried the existing loopback `GET /api/quote-capture` without restarting the runtime. It returned `enabled=true`, `task_running=true`, `status="captured"`, timeframe `5m`, quote asset `USDT`, and `maximum_instruments=1000`. Attempt began `2026-12-20T15:54:59.005814Z`; success was `2026-12-20T15:54:59.939Z`, with `last_success_age_seconds=219.527849` at query time. The batch selected and saved 542/542 instruments; missing, invalid and duplicate counts were all zero; `last_error_type=null`. Storage was available: database 28,654,968,832 bytes, WAL 28,390,952 bytes, SHM 65,536 bytes, database plus WAL 28,683,359,784 bytes; filesystem free space 58,102,247,424 of 210,239,463,424 bytes (about 27.6%). This is a point-in-time successful batch and storage snapshot, not proof that historical missing five-minute buckets have stopped or that the entire collection period was continuous; the endpoint does not report the running source SHA.
- **Later owner-local quote-capture status — 21 December (Sydney; API timestamps UTC):** after initially running shell commands from `~` (Git correctly reported “not a git repository” and system Python was unavailable outside the virtual environment), the owner changed to `~/GitHubTraderBot`, activated `.venv`, and successfully queried the existing service. No source sync, runtime restart or other mutation was reported. The response showed `enabled=true`, `task_running=true`, `status="captured"`, 5m USDT, maximum 1,000 instruments. Attempt: `2026-12-21T01:40:02.662772Z`; success: `2026-12-21T01:40:03.746Z`; age at query: 13.529907 seconds; `last_error_type=null`. The batch saved 542/542 selected instruments with zero missing symbols, invalid quotes or duplicate symbols. `bucket_start_ms=1797817200000` = 2026-12-21 01:40:00 UTC. Storage: database 28,668,276,736 bytes; WAL 12,005,712; SHM 32,768; database plus WAL 28,680,282,448 bytes; disk free 58,095,869,952 of 210,239,463,424 bytes. Compared with the earlier 2026-12-20 15:54:59.939 UTC success, this confirms a later successful batch. It does not show that every intervening five-minute bucket was captured or clear the earlier 230-slot gap audit; do not infer full continuity from two successful endpoints.
- **Latest owner-local runtime diagnostics — 21 December (Sydney; API timestamps are UTC):** the already-running loopback service returned all three requested read-only endpoints. /api/health showed scheduler and protective-exit monitor running, model_ready=false, paper mode, live trading disabled, 1,227 protective checks and zero monitor errors. The latest completed cycle processed 50 of 542 discovered instruments and recorded 400 NO_TRADE decisions, zero directional decisions and no orders. /api/quote-capture was enabled/running; its 14:34:59.879 UTC batch saved 542/542 USDT observations with zero missing, invalid or duplicate symbols, about 128 seconds old at query time. SQLite plus WAL/SHM occupied 28,971,066,472 bytes; disk free space was 57,828,761,600 bytes. /api/training returned only the persisted rejected run 43a04657a8af49eead2d640df9e2ab9d: old versions v4/v9/v2 versus expected v5/v10/v3; compatibility false; corporate-action provenance and exclusion diagnostics absent; eight candidates registered, zero promoted. Every horizon lacked required selected-spread coverage and held-out net return; 15m and 30m surge audits also failed the minimum positive-class count. Runtime flags showed training_enabled=false and runtime_task_running=false. This is a completed read-only observation, not a new training run or a model-quality result.

- **Owner model-registry and decision diagnostic — 21 December (read-only):** `GET /api/models` returned 296 rows (235 candidate, 61 archived). The newest row on each of the eight configured horizons was a candidate using version `20261219T121826600428Z`, created 19 December; none is promoted. The active router reports zero available horizons. Candidate fallback is enabled, but 223 candidates were evaluated across the eight horizons and zero were eligible. Four rejection reasons applied to all 223: surge probabilities not calibrated, labels not upward-only, market-feature definition outdated, and surge-label configuration mismatch. Additional overlapping rejection counts: insufficient held-out strategy signals 164; below-minimum Brier skill 150; outdated calibration method 130; calibration class count below minimum 46; feature schema outdated 52; outcome-sampling method outdated 58; timeframe mismatch 57.
- **Latest cycle and corporate-action guard:** cycle `75f5f723000543c29298f5ca5da81c87` had 400 decisions: 50 per horizon, all 400 `NO_TRADE`, zero directional and no model usage. Every horizon's only recorded no-trade reason was `corporate_action_window_unavailable:coverage_missing`. The newest eight candidates have blank corporate-action catalogue version/fingerprint, event count 0 and coverage-record count 0. This is missing provenance in these candidate records, not evidence that no market actions occurred.
- **Held-out spread and economics by horizon:**
 
| Horizon | Test-row spread coverage | Strategy signals with spread | Surge Brier skill | Calibration positives |
|---|---:|---:|---:|---:|
| 15m | 38.57% | 0 / 0 | -0.01904 | 1 |
| 30m | 38.57% | 0 / 0 | -0.01220 | 1 |
| 1h | 36.39% | 0 / 0 | 0.06316 | 290 |
| 4h | 29.60% | 1 / 3 | 0.12931 | 59 |
| 8h | 22.72% | 1 / 5 | 0.07158 | 151 |
| 12h | 21.90% | 2 / 10 | 0.04576 | 161 |
| 18h | 17.93% | 3 / 18 | 0.01359 | 290 |
| 24h | 15.63% | 3 / 22 | 0.00452 | 334 |

The 15m, 30m and 1h rows have no strategy signals, so selected-signal spread ratio is undefined. Estimated net strategy mean return and positive rate are blank for all eight candidates; average precision is blank as well. Gross means, where present, are not after-cost evidence.
- **Next owner diagnostic — inspect the active corporate-action catalogue path, read-only:** `GET /api/settings` exposes `APP_CORPORATE_ACTION_CATALOGUE_PATH` and its active value. The application loads that path relative to the process working directory; `CorporateActionCatalogue.load` returns an unconfigured zero-coverage catalogue if the resolved file is missing. Inspect the active path and file metadata/validated counts without editing it. A relative path checked from the shell is conclusive only if the shell CWD matches the running app's CWD.
 
- **Readiness interpretation and next gate:** the fresh cycle's all-NO_TRADE result is consistent with model_ready=false and the unresolved corporate-action coverage guard; it is not a runtime failure. Fresh quote collection proves current batch completeness only, not historical source completeness or selected-signal-time spread coverage. Keep APP_MODEL_TRAINING_ENABLED=false; do not call /api/training/run, enable scheduled training, promote a candidate, modify registry/SQLite data or weaken compatibility, calibration, sample-support, spread or net-return gates. The three issuer-verified bStocks events remain positive-event evidence only, not complete no-event coverage.
- **Training and data safety:** keep `APP_MODEL_TRAINING_ENABLED=false` in the owner-local override while corporate-action evidence is incomplete. Do not call `/api/training/run`, re-enable scheduled training, change `.env`, curate the catalogue speculatively, modify registry/SQLite data, or weaken a compatibility, calibration, sample-support, spread or promotion gate. Preserve owner `.env`, local settings, all four SQLite stores and WAL/SHM files, model artifacts, backups and untracked files. The checked-in example catalogue is deliberately empty and authorises no training coverage.
- **Model and long-surge objective:** PR #239 has advanced current market-feature definition compatibility to v11. Other compatibility versions are surge-label v5, feature schema v3, calibration v3, outcome sampling v5 and candidate-evaluation v3. The production learner remains the regularised linear benchmark; the early-surge classifier remains research-only. The production `+5% before an initial -6% stop` target can identify an eventual favourable path without proving that entry was early or cheap. The objective is an early, affordable LONG entry before the upward expansion and an exit into strength. No post-PR #157 owner-data evaluation, current selected-signal spread result, positive net LONG expectancy or promoted model is documented. Resolve verified corporate-action coverage and point-in-time quote observability first; then run one multiplier-1 evaluation and compare ranking, early timing, next-candle entry/path and after-cost performance across future windows and unseen instruments. Do not introduce a more complex model, add features or relax gates until that evidence exists.
- **Workflow:** tracked changes are made on GitHub only, one disposable PR branch at a time. VMware stays on `main`, performs safe fast-forward pulls and local Ruff/strict-mypy/pytest acceptance, and never edits tracked files. Hosted GitHub Actions are not the acceptance gate. Merge code only after the exact proposed code head passes the required VMware checks; documentation-only changes receive content/link review and do not claim Python tests ran.

### Latest owner-PC and merged-code checkpoint — 18 December 2026 (Sydney)

- **Latest VMware-validated code commit:** `7370ea25bea8f80be8b776871be21f6f9f476c8a` (PR #145 source-bearing head). The owner validated this exact code-bearing commit in a detached VMware worktree on Python 3.12.3; Ruff passed, strict mypy passed on 13 source files, and pytest reported **515 passed, 1 skipped, 0 failed in 32.32s**, with 82% total coverage. PR #145 merged on 18 December 2026 at 05:27:25 UTC as `82669880d46d89948ccad2508a96a93956679bf3`. PR #143's previous source-bearing head was `d40d3f0e84022430d5ce94d23e016817744bfe1a`, merged as `eed7acd05761f2a07f6238df7fb5ea8409c20c1`. PR #145 connects the existing quote-snapshot feed to the market-feature v9 provider when broad snapshots alone are enabled; it does not change feature definitions or promotion gates. The skip is the optional read-only Binance integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. Earlier PRs #132–#144 record Settings, safety, runtime and documentation checkpoints.
- **GitHub workspace state:** permanent integration branch `main`; PR [#145](https://github.com/NOMORE-M/crypto-ai-trader/pull/145) is merged as `82669880d46d89948ccad2508a96a93956679bf3`; disposable task branches are automatically removed after merge (`delete_branch_on_merge=true`). Issues [#94](https://github.com/NOMORE-M/crypto-ai-trader/issues/94) (forward quote/spread acceptance) and [#149](https://github.com/NOMORE-M/crypto-ai-trader/issues/149) (corporate-action label integrity) remain open. PR [#148](https://github.com/NOMORE-M/crypto-ai-trader/pull/148) is merged and its task branch is deleted.
- **Owner VMware validation — exact PR #143 code commit now included in main:** tested detached at `d40d3f0e84022430d5ce94d23e016817744bfe1a` on Python 3.12.3, with the exact SHA asserted before the run. `ruff check src tests`: **All checks passed!**; `mypy`: **Success: no issues found in 13 source files**; `pytest --cov=crypto_trader --cov-report=term-missing`: **511 passed, 1 skipped, 0 failed in 32.74s**, **82% total coverage** (512 collected). The skip is the optional read-only Binance public integration test at `tests/test_market_intelligence.py:2849`, which requires `BINANCE_PUBLIC_INTEGRATION=1`. PR #143 subsequently merged as `eed7acd05761f2a07f6238df7fb5ea8409c20c1c`. Hosted Actions are not the validation gate.
- **Owner checkout preservation:** the last explicitly documented checkout inventory included `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`. Preserve those files and any newer local work. Keep VMware on `main`; never clean, reset, reimport, move or replace local data as part of a pull/test cycle. The 18 December pull/test transcript explicitly showed these four untracked files before the pull and no cleanup operation was run: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`.
- **Live app health — 17 December, about 13:01 UTC:** `/api/health` reported scheduler and model router running, paper mode, live trading disabled, protective-exit monitor running and zero protective-monitor errors. `/api/quote-capture` showed capture enabled, task running, last status `captured`, last success at 13:00:00 UTC, about 84 seconds old at query time, and no capture error. `/api/reconciliation` was consistent: 2,166 orders, 423 fills and 114 positions audited.
- **Correct owner archive path:** coverage must be run with `--data-dir /mnt/archive/crypto-ai-trader/data`. Omitting `--data-dir` reads the repository-local `./data` directory, which produced a misleading zero-data report; it did not indicate loss of the archive. The verified report path was `/mnt/archive/crypto-ai-trader/data/market_data.sqlite3`.
- **Read-only quote continuity report — 17 December 12:55:40 UTC:** 82,600,962 candles; 200,074 market observations across 543 quote series; 167,542 distinct snapshot buckets; 32,532 duplicate rows; 35,783 unobserved intervals; zero invalid and zero unaligned bucket rows. Median per-series interval coverage was 82.4%. The freshest quote was 40.165 seconds old and the stalest was 89,740.666 seconds old (about 24.9 hours). The inventory proxy showed 540/540 instruments with at least one aligned bucket, but ticker-inventory timestamps were about 5.35–5.40 days old. Universe coverage is not feature-cutoff coverage for a selected model signal.
- **Idempotency evidence:** PR #118 intentionally leaves historical duplicate rows in place. A Python comparison of the two saved reports summed `quote_snapshot_continuity[].duplicate_interval_rows` across all 543 series: the archive-wide duplicate total remained **32,532 before and after**. Every series was present in both reports; zero series increased or decreased its duplicate count. Quote observations increased from **204,952 to 207,662 (+2,710)**. This is strong, bounded post-restart evidence that the additional observations were stored without increasing duplicate interval rows. It does not test every restart/concurrency scenario, and historical duplicate rows were not deleted or rewritten.
- **Latest owner-data training run — 17 December:** started at 05:44:39 UTC and completed at 06:49:50 UTC; 542/542 instruments had history; the snapshot multiplier was 1; eight candidates were registered and zero promoted. The newest eight model records contained 63 selected strategy signals in total and **zero signals with point-in-time spread evidence**. Their after-cost strategy means were therefore unavailable. Seven of eight Brier skill scores were positive, while 18h was slightly negative; this alone is not promotion evidence. Early-surge precision for the few horizons with signals is based on small counts. The `/api/models` endpoint returns full registry history, not just the latest eight models.
- **Fresh owner-data training run — 18 December, 03:54:13–04:59:21 UTC:** training ID `06323c56f9b24544a5c88fd587df7628`; 542/542 instruments had history; multiplier 1; eight candidates registered, zero promoted, and no runtime issues. Every newest horizon record reported `test_rows_with_spread=0`, `test_row_spread_coverage=0` and `selected_signals_with_spread=0`; after-cost means remain unavailable. This result was produced before the quote-provider wiring correction described below and is not proof that the saved snapshot rows are unusable.
- **Owner quote archive inventory — read-only query, 18 December:** 286,794 `spot_quote_snapshot_5m` rows and 286,794 distinct snapshot IDs across 543 instruments, from 16 December 05:45:14 UTC to 18 December 05:05:02 UTC. By UTC day: 119,858 rows on 16 December, 138,210 on 17 December and 28,726 on 18 December. This is a roughly 47-hour forward-only quote window, not historical bid/ask coverage across the full candle archive.
- **Provider wiring finding:** `/api/settings` confirmed `MARKET_DATA_SPOT_QUOTE_SNAPSHOT_CAPTURE_ENABLED=true` and `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED=false`, with no restart pending. Runtime construction previously registered `SpotMicrostructureFeatureProvider` only when microstructure capture was enabled, so snapshot-only configuration persisted quotes but did not pass them into feature calculation. PR [#145](https://github.com/NOMORE-M/crypto-ai-trader/pull/145), merged as `82669880d46d89948ccad2508a96a93956679bf3`, fixes this and adds startup regression coverage.
- **Next acceptance order:** PR #145's provider-wiring correction is merged and VMware-validated. The owner should stop the running app, fast-forward local `main`, and restart it. Check `/api/training` after the first application cycle because the enabled provider namespace is included in the training configuration fingerprint and should make scheduled training due. Do not queue a manual run while `runtime_task_running=true`; if no scheduled run starts after the first cycle and training is idle, queue one manual multiplier-1 run. Inspect `test_rows_with_spread` / `test_row_spread_coverage` alongside `selected_signals_with_spread` / `selected_signal_spread_coverage`. The quote window is about 47 hours while the current full-history snapshot sampler may select feature timestamps at roughly 51-hour intervals per instrument, so timestamp overlap may remain sparse; measure it rather than assuming all saved rows become held-out coverage. Do not increase capture history, multiplier, or training observation limits yet. Preserve strict feature-cutoff rules, all calibration/economic gates, complete selected-signal spread coverage, positive held-out after-cost evidence and paper-only operation.
- **Long-surge objective and safety:** production surge v4 predicts +5% before the initial -6% stop at any point in the horizon; it is not an early-entry target. The first-third-of-horizon classifier remains research-only. Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, `APP_DASHBOARD_HOST=127.0.0.1` and the 0.1% per-fill paper fee assumption. Live execution remains unimplemented.

### PR #143 — held-out spread coverage (merged and VMware-validated)

PR [#143](https://github.com/NOMORE-M/crypto-ai-trader/pull/143) adds `test_rows_with_spread` and `test_row_spread_coverage` to candidate registry records and `/api/models`, independently of `selected_signals_with_spread` and `selected_signal_spread_coverage`. It also exposes the all-test-row metrics in feature-ablation output. Only finite, strictly positive point-in-time spreads count; a locked zero spread remains unavailable and negative spreads remain invalid. After-cost strategy expectancy still requires complete selected-signal spread coverage. The diagnostic is calculated from the existing held-out feature vectors and does not change quote eligibility, model inputs, training split policy, promotion gates or trading settings.

**Owner VMware validation — exact PR head:** `d40d3f0e84022430d5ce94d23e016817744bfe1a`, tested in a detached temporary worktree on Python 3.12.3. Ruff passed; strict mypy passed on 13 source files; pytest reported **511 passed, 1 skipped, 0 failed in 32.74s**, with **82% total coverage**. The one skip is the optional read-only Binance public integration test, gated by `BINANCE_PUBLIC_INTEGRATION=1`. PR #143 merged 18 December 2026 at 01:59:54 UTC as `eed7acd05761f2a07f6238df7fb5ea8409c20c1c`. The earlier 17 December training run is not a post-merge evaluation and cannot be attributed to this code SHA.

### Latest owner runtime and model evidence — 18 December 2026 (Sydney)

The owner supplied fresh JSON from the existing loopback app. The UTC timestamps below fall on 17 December; this checkpoint is dated 18 December in Sydney.

- **Runtime health — /api/health (protective check 20:28:04 UTC):** scheduler and model service ready; protective-exit monitor running every 5 seconds, 1,311 checks and zero errors. Trading remains paper, live trading is disabled. The latest cycle completed at 20:27:38 UTC with 542 instruments discovered, 50 selected/processed and 400 decisions recorded; all 400 were NO_TRADE, with zero directional decisions, orders, fills, rejects, skips or runtime errors.
- **Quote capture — /api/quote-capture:** enabled and running, status captured; last successful batch at 20:24:59.676 UTC was about 198 seconds old at query time. It saved 542/542 instruments with zero missing symbols, invalid quotes or duplicate symbols. market_data.sqlite3 was 28,176,805,888 bytes; filesystem free space was 59,304,013,824 of 210,239,463,424 bytes (about 28.2%). Continue monitoring disk headroom as forward capture accumulates.
- **Paper reconciliation — /api/reconciliation (20:28:17 UTC):** consistent, no issues; 2,678 orders, 504 fills, 127 positions, 1,008 ledger entries and 36 protective plans audited.
- **Training — /api/training:** run d35dbc10e1d342b4a6397f5e662b20c5, completed 17 December 06:49:50 UTC; status candidate_rejected; 542/542 instruments had history; snapshot multiplier 1; eight candidates registered and zero promoted. The payload does not expose the training code SHA, so do not attribute this run to a particular repository commit without separate build provenance.
- **Eight newest candidate records:** 63 selected strategy signals in total, and **zero selected signals with point-in-time spread evidence**. After-cost mean and positive-rate fields are blank for all eight; no after-cost expectancy can be inferred. Brier skill is positive for seven horizons but negative at 18h. The 4h score is strongest (+0.2083) but has only two selected signals, below the five-signal minimum. The 12h and 8h gross means are positive on 12 and 9 signals respectively, while 18h and 24h gross means are negative on 19 and 21 signals. These small gross-only samples are not evidence of net profitability.
- **Per-horizon held-out diagnostics:**

| Horizon | Audit surge positives | Brier skill | Selected signals | Gross mean | With spread | Net mean |
|---|---:|---:|---:|---:|---:|---:|
| 15m | 4 | +0.0146 | 0 | — | 0 | unavailable |
| 30m | 11 | +0.0706 | 0 | — | 0 | unavailable |
| 1h | 23 | +0.1741 | 0 | — | 0 | unavailable |
| 4h | 88 | +0.2083 | 2 | +4.639% | 0 | unavailable |
| 8h | 121 | +0.1085 | 9 | +0.414% | 0 | unavailable |
| 12h | 174 | +0.1116 | 12 | +1.384% | 0 | unavailable |
| 18h | 247 | -0.0163 | 19 | -1.041% | 0 | unavailable |
| 24h | 351 | +0.0687 | 21 | -0.130% | 0 | unavailable |

- **Calibration and early-entry caveats:** 15m surge calibration is rejected because its calibration partitions have only 2 positive fit examples and 4 positive audit examples, despite a superficially small ECE. Early-surge precision is supported by only 2–8 selected signals on horizons with early signals; 4h's 1.0 precision is based on two examples. The early target is still a first-third-of-horizon candle-resolution proxy and research-only. Feature ablation was disabled for this run, so it provides no feature-family contribution test.
- **Interpretation and decision:** the collector and paper ledger are healthy, but the model acceptance gate remains blocked by missing selected-signal spreads and unavailable net returns. The training run finished at 06:49:50 UTC, many hours before the 20:24:59 UTC quote batch; later observations cannot be backdated to earlier feature cutoffs. Keep multiplier 1, keep every promotion gate unchanged, and do not promote candidates. Maintain TRADING_MODE=paper and LIVE_TRADING_ENABLED=false.

PR #143 now exposes held-out spread availability across **all test rows** alongside selected-signal spread coverage. These measures distinguish general held-out quote coverage from overlap at selected signal timestamps. They remain outside model inputs, and future quotes must never fill historical cutoffs. The next evidence step is a fresh multiplier-1 evaluation after representative forward quotes have accumulated; compare the new all-row and selected-signal coverage fields rather than treating the earlier 17 December candidate records as post-change results.

### Follow-up owner-PC quote-capture verification — 17 December 2026 UTC (18 December Sydney)

- **Restart:** the owner launched the existing application with `crypto-ai-trader` at 13:49:25 UTC. The dashboard reported `http://127.0.0.1:8765`. Startup captures reported 542/542 symbols, zero missing, zero invalid and zero duplicate symbols.
- **Capture API:** `/api/quote-capture` reported `enabled=true`, `task_running=true`, status `captured`, last success at 13:54:59.936 UTC, 542 observations saved, zero missing symbols, invalid quotes or duplicate symbols, and no capture error. The market-data SQLite file was about 28.13 GB, with about 59.4 GB filesystem space free at that check.
- **Post-restart continuity comparison:** the filtered report tails showed per-series examples only; the owner then compared the complete saved JSON files across all 543 series. Quote rows increased from **204,952 to 207,662 (+2,710)** while the archive-wide sum of duplicate interval rows stayed **32,532**. All 543 series were common to both reports, and zero series had an increase or decrease in duplicate rows. This establishes that the observed post-restart interval added quote observations without increasing the measured duplicate-row total. The filtered tail's individual value of 60 was per series, not the global total. Invalid and unaligned rows remained zero in the displayed continuity entries.
- **Database totals at the later report:** 82,610,188 stored candles and 207,662 total market observations. The total observation count includes datasets beyond broad quote snapshots and must not be interpreted as quote rows alone. The report's 540/540 inventory result is a universe-level proxy, not selected-signal point-in-time spread coverage.
- **Why the audit was slow:** the existing `coverage` command has no recent-time-window argument. Its candle inventory groups the full selected timeframe, and `--include-quote-continuity` also aggregates stored observations and performs quote-bucket JSON checks. On this archive it is a heavyweight read-only audit, not evidence that the collector is stalled. Do not rerun it for each 5m bucket; use the lightweight `/api/quote-capture` endpoint for routine process monitoring and reserve the full archive report for later milestone comparisons.
- **Remaining gates:** post-restart `/api/health` and `/api/reconciliation` are now verified healthy and consistent (see the follow-up runtime checkpoint below). Point-in-time spread coverage for held-out selected model signals and positive held-out after-cost returns are still unproven. Keep snapshot multiplier 1 and do not promote candidates or infer profitability from collector health.

### Follow-up application health and reconciliation — 17 December 2026 UTC

The owner supplied post-restart `/api/health` at 14:29:48 UTC and `/api/reconciliation` at 14:30:07 UTC.

- **Runtime:** scheduler running; `model_ready=true`; protective-exit monitor running at a 5-second interval, 167 checks and zero errors. Trading mode remained `paper`; live trading remained disabled.
- **Latest completed cycle:** cycle `f061e73f97b646738bc1913f90a200b2`, completed at 14:28:39.561 UTC with status `completed`, zero runtime errors. It discovered 542 instruments, selected and processed 50, recorded 400 decisions, all 400 `NO_TRADE`; zero directional decisions, submitted orders, fills, rejects or execution skips. This is a healthy completed cycle, not evidence of a buy signal or model profitability.
- **Paper reconciliation:** `status=consistent`, `consistent=true`, no issues. Audited 2,226 orders, 434 fills, 115 positions, 868 ledger entries and 32 protective plans.
- **Interpretation:** runtime safety and paper-ledger consistency are now verified after the PR #118 restart. The 400 `NO_TRADE` decisions are consistent with conservative per-horizon gates. The earlier training evidence still showed zero selected-signal point-in-time spread coverage; no new selected-signal spread or held-out after-cost evidence was supplied by these endpoints. Keep multiplier 1 and all model-promotion gates unchanged.

## Architecture

The five primary production modules are:

| Module | File | Responsibility |
|---|---|---|
| 01 Foundation | src/crypto_trader/foundation.py | Settings, shared models/contracts, clocks, logging and validation |
| 02 Market intelligence | src/crypto_trader/market_intelligence.py | Exchange adapters, discovery, market storage, candle quality, features and context |
| 03 AI prediction and decision | src/crypto_trader/ai_prediction_decision.py | Forecast contracts, horizon policies, opportunity assessment and independent risk gate |
| 04 Trading and execution | src/crypto_trader/trading_execution.py | Paper orders, fills, portfolio, protective exits, halt and reconciliation |
| 05 Learning and application | src/crypto_trader/learning_application.py | Labels, training, evaluation, model registry, scheduler, runtime and dashboard |

Supporting SQLite integrity/backup maintenance is in src/crypto_trader/sqlite_maintenance.py. Tests, documentation and workflows do not add production trading modules.

## Read-only corporate-action source-review inventory

The maintenance CLI can produce a read-only, archive-backed candidate interval inventory for corporate-action research. It is not a catalogue builder and does not assert source completeness. Use the configured archive path:

```bash
python -m crypto_trader.sqlite_maintenance coverage \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --timeframe 5m \
  --include-training-window-scope \
  --training-history-candle-limit 60000 \
  --training-quote-asset USDT \
  --training-minimum-feature-history 21 \
  --training-maximum-feature-lookback 480 \
  --training-maximum-horizon 24h
```

The command opens the market-data database read-only and reports per-symbol completed-candle counts and a conservative first-open to last-close source-review envelope inside the rolling training history. It is an archive-backed superset, not the exact live-discovered training batch or exact sampled windows. It does not validate candle continuity, create catalogue rows, or turn `complete=true` on. Adjust the explicit parameters to match effective local runtime overrides. See [docs/CORPORATE_ACTION_CATALOGUE.md](docs/CORPORATE_ACTION_CATALOGUE.md) before curating any owner-local coverage assertion.

## Data integrity and model compatibility

The current example uses **5-minute candles**. The 60,000-closed-candle bootstrap target therefore represents about **208.3 days** per instrument; the 1,000-candle live window represents about 3.47 days. At the full 540-instrument target this is up to 32.4 million stored candles, so check local disk capacity and verified backups before starting. The earlier owner checkpoint is a 1-minute series and does not count toward the 5-minute target. Candle rows and bootstrap completion markers are timeframe-scoped: switching to 5m creates a separate series and does not delete, convert or overwrite the existing 1m data. Check free disk space and back up before allowing the new series to accumulate. It distinguishes:

- **Target met:** the requested count of completed real candles is present and valid.
- **Available history exhausted:** the exchange has no more history in the requested window, but the target count was not reached.
- **Pending:** unresolved gaps, request failures or incomplete retrieval still require retry.

An empty Binance kline response alone does not prove market inactivity. The application checks Binance aggregate trades for an aligned missing interval. Only a successful zero-trade verification is stored in market_inactive_intervals, separate from OHLCV candles in market_candles. No synthetic candle is created. A positive trade result or verification error leaves the interval unresolved. Feature lookbacks use contiguous real-candle windows, and outcome windows crossing unresolved candle gaps are excluded.

Current compatibility versions:

| Contract | Current version |
|---|---:|
| Surge label | 5 |
| Feature schema | 3 |
| Market feature definition | 12 (pending VMware validation on this branch) |
| Calibration method | 3 |
| Outcome sampling method | 5 |
| Candidate evaluation | 3 |

Older outcome-sampling versions 1–4, market-feature definitions 1–11, surge-label versions 1–4 and candidate-evaluation versions 1–2 remain readable for audit, but are not eligible for current model promotion or routing. A current training report must record outcome-sampling v5, market-feature definition v12 (pending validation), surge-label v5, calibration v3 and candidate-evaluation v3, together with the required corporate-action provenance and exclusion diagnostics. Version compatibility alone does not prove that the owner-local corporate-action catalogue is exhaustive or that a model passed quality/economic promotion gates.

The current feature definition adds causal multi-window price structure, prior-resistance breakout distance, candle range/wick shape, quote-flow acceleration/persistence, quote-volume participation and realised-volatility context over 5/15/30/60/240/480 bars. Market-feature definition v5 added optional Binance Spot microstructure features from timeframe-bucketed aggregate trades and best-bid/ask updates: aggressive buy/sell quote-notional imbalance, observed trade count, spread and top-of-book quantity imbalance. Definition v6 adds opt-in level-2 depth imbalance from a locally reconstructed Binance Spot book; it is usable only after a REST snapshot has been bridged by a contiguous WebSocket diff sequence, and every update gap invalidates the in-progress bucket and triggers resynchronisation. These observations are available only after capture is enabled and the selected market has completed full buckets; partial buckets, missing intervals, stale quotes and unsynchronised depth remain unavailable rather than being filled with zero. Definition v7 adds a Spot-flow sell-absorption candidate over 3/5/15/60-bar windows: it combines net aggressive sell quote-notional pressure with the downside price movement over the exact same completed, time-aligned candle window. High values mean net aggressive selling was observed with relatively little downside price response; the value is bounded by the net sell-pressure fraction. Incomplete flow buckets or a missing/non-contiguous candle window produce `None`, not zero. This is a research feature, not evidence of hidden buyers or a guaranteed reversal. On the 5-minute base timeframe the windows span 25 minutes to 40 hours; live analysis retains up to 1,000 completed 5-minute candles and training uses up to 480 bars. The default forecast horizons begin at 15 minutes (three future 5-minute bars), followed by 30m, 1h, 4h, 8h, 12h, 18h and 24h. A 5m horizon can still be explicitly configured, but is only a one-bar outcome and is especially exposed to conservative same-bar stop/target collision handling. These are model inputs, not approved standalone signals. Model artifacts now record their training timeframe; the 5m router will not serve a 1m-trained artifact. The timeframe and feature definition are part of the scheduled-training fingerprint, so the 5m dataset is retrained separately. Market-feature definition v8 made historical Spot flow observations match instruments by stable exchange/market/product/symbol identity, not mutable listing filters or active status. Market-feature definition v9 requires a strictly positive spread (`best_bid < best_ask`) for all persisted top-of-book spread features. Locked (`best_bid == best_ask`) and crossed (`best_bid > best_ask`) quotes remain unavailable rather than being interpreted as zero-cost spread. Market-feature definition v10 adds the versioned corporate-action eligibility guard: feature lookbacks that are affected by a confirmed action boundary or missing, incomplete, stale or unverified source coverage are unavailable; the same policy excludes affected forward outcome windows. The implementation does not guess adjustment ratios or rewrite historical candle rows. Market-feature definition v11 (PR #239) makes Spot microstructure quote-imbalance, buyer-fraction and trade-count outputs unavailable whenever any completed bucket in that window has missing, malformed or negative required values. It no longer silently substitutes zero for missing notionals or counts. The v11 bump invalidates v10 model artifacts for routing and promotion; they remain readable for audit.

Surge-label v5 approximates entry at the next completed candle open (rather than the already-completed feature close) and records the gross outcome of the configured paper LONG protective path: initial stop, +5% trailing activation, 2% trailing distance and horizon expiry. Ambiguous intrabar stop ordering is resolved conservatively. The expected-return head now predicts that gross strategy-path return; the live decision still subtracts a fresh fee/slippage estimate. Direction probabilities have an independent reliability audit and are not approved unless their own per-class counts and one-vs-rest calibration pass.

By default, scheduled training includes every currently discovered eligible instrument for the configured exchange, market and quote-asset scope (`APP_MODEL_TRAINING_MAX_INSTRUMENTS=0`). A positive value opts into a rotating per-run cap for resource-constrained hosts; this is independent of `APP_MAX_INSTRUMENTS_PER_CYCLE` (live inference) and the optional ten-symbol microstructure watchlist. The per-instrument snapshot quota is recomputed across the full selected universe. Up to four instruments are prepared concurrently by default; configure APP_MODEL_TRAINING_WORKERS from 1 to 8 to tune throughput against available CPU and RAM. The worker pool is bounded: each worker loads and processes one instrument, with no unbounded fan-out. The post-split training cap remains 30,000 **fit rows per horizon**. To bound peak memory before labels are allocated, training now builds uniformly spaced feature snapshots per instrument, then keeps horizon-spaced outcome windows before accumulating examples. The cap is scaled for the configured chronological fit fraction and instrument holdout, so the intended fit-row ceiling remains available; calibration and held-out partitions are not class-balanced, but they are drawn from the same bounded time sample rather than every candle in the full history. The optional `APP_MODEL_TRAINING_SNAPSHOT_MULTIPLIER` (integer 1–4, default 1) increases the density of that uniformly spaced pre-split sample while leaving the post-split fit-row ceiling unchanged. It is intended for rare-event calibration support: start at 2, then 3 if needed, and inspect memory/runtime plus the separate fit/audit/test class counts. It never balances, duplicates or fabricates positive labels. Training observation records are capped per instrument and sliced to each 480-bar feature lookback before provider evaluation. For five-minute capture, 5,000 observations cover about 17.4 days for one feed. Use `APP_MODEL_TRAINING_MAX_OBSERVATIONS=60000` for one feed, `120000` for two feeds, or `180000` for quote snapshots plus flow and depth across a full 60,000-candle (~208-day) history; the query cap is 200,000. Check local RAM and HDD capacity before raising the default. Training history preparation uses the bounded worker pool above, while each worker releases its per-instrument intermediate histories after producing labelled examples. The live history window remains 1,000 completed candles and the training feature lookback remains 480 candles. Existing local `.env` files are not overwritten by `cp -n`; update `APP_MODEL_TRAINING_MAX_EXAMPLES=30000` explicitly after updating the checkout.

The 20% unseen-instrument holdout remains applied across the selected training universe. Model promotion additionally requires at least five held-out predicted-surge signals, point-in-time spread coverage for every selected signal, and a strictly positive held-out mean return after two-sided fees, slippage and spread. Missing historical spread is treated as unavailable, never as zero; a candidate without complete spread coverage cannot be promoted. Spread may come from the canonical point-in-time execution field or the spot_flow.spread_percent provider field. The built-in candle-only backfill does not reconstruct historical bid/ask spread. The optional broad quote-snapshot capture described below supplies forward-only spread evidence across the configured active Spot quote universe; it does not backfill historical quotes. Do not weaken these gates to make a model appear ready. Each horizon is evaluated independently; a horizon without a compatible, calibrated, promoted model remains NO_TRADE.

## Optional Binance Spot microstructure capture

Capture is disabled by default and requires an explicit watchlist of at most 10 active Binance Spot symbols. Set `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED=true` and list symbols in `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS` (for example `BTC/USDT,ETH/USDT`). The runtime subscribes only to those symbols' public `@aggTrade` and `@bookTicker` streams. Each symbol is aggregated in memory into one record per configured candle interval and batch-persisted to the existing market-observation store. It does not store every trade or quote tick.

The flow side follows Binance's maker flag: `m=false` contributes aggressive buyer volume; `m=true` contributes aggressive seller volume. The quote side stores best bid/ask and displayed top-level quantities. Features include windowed quote-notional imbalance, buyer fraction, trade count, spread and top-of-book imbalance. Only complete buckets and contiguous windows produce flow values; capture gaps and partial reconnect buckets remain missing. The first bucket after connection and any bucket interrupted by a reconnect are dropped rather than persisted, so they cannot overwrite an earlier complete observation. Stored observation timestamps are used for point-in-time filtering.

The aggTrade/bookTicker stream remains **top-of-book** and provides best bid/ask, not a depth ladder. It is independent of the separate level-2 depth capture described below. The capture is forward-only; it does not backfill historical trades or quotes.

## Optional Binance Spot level-2 depth capture

Depth capture is disabled by default. To enable it for the same explicit watchlist, set `MARKET_DATA_SPOT_DEPTH_CAPTURE_ENABLED=true` and configure `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS` (for example, start with `BTC/USDT` only). `MARKET_DATA_SPOT_DEPTH_SNAPSHOT_LIMIT` controls the REST snapshot size from 5 to 1,000 levels; the default is 1,000 so the local book has a reasonable buffer behind the top 20 levels. The adapter opens the public `@depth@100ms` stream first, buffers diff events, obtains a REST `/api/v3/depth` snapshot, discards events already represented by the snapshot and requires the first remaining event to bridge the next update ID. Later events must continue contiguously; a sequence gap, malformed/crossed book or disconnect prevents affected buckets from being used and starts a new snapshot synchronisation.

Only completed timeframe buckets whose full interval had a synchronised depth book are persisted. Each record contains snapshot/current update IDs, event timestamp and top-5/top-10/top-20 bid/ask quote notionals. Derived features include multi-window quote-notional depth imbalance and sequence-coverage ratios over 1/3/5/15/60/240/480 bars. Depth feature windows require every constituent bucket to be complete and sequence-valid; no partial or gap-spanning feature is filled with zero. This is a bounded local reconstruction from the 1,000-level REST snapshot and diff stream, not a full historical book replay; resynchronisation after any gap is mandatory.

Depth capture uses a separate public WebSocket connection and bounded REST snapshots per watched symbol. Start with one or two symbols, check request-weight usage, RAM, reconnect quality and SQLite growth over routine monitored sessions, then widen only in measured increments when those checks remain healthy. A fixed 72-hour soak is not required to progress staged development. Capture is forward-only and has no historical depth backfill. The model feature definition advances to v7, so v6 and earlier artifacts must be retrained. Capture remains disabled by default and live trading is unchanged.

When using flow or depth features for training, set `APP_MODEL_TRAINING_MAX_OBSERVATIONS` high enough to span the desired captured history. The broader quote snapshot feed is independent of the ten-symbol flow/depth watchlist.

## Optional broad Binance Spot quote snapshots

This separate capture is **disabled by default** and is intended to provide real point-in-time spread observations for the broader training and unseen-instrument universe, without subscribing to hundreds of WebSocket streams. Enable it with `MARKET_DATA_SPOT_QUOTE_SNAPSHOT_CAPTURE_ENABLED=true`. It uses one public `GET /api/v3/ticker/bookTicker` request without a symbol parameter per configured base-candle interval. Binance documents that an unfiltered request returns the best bid/ask book ticker for all symbols, with request weight 4; the returned rows are then filtered locally to active instruments in the application's configured quote-asset scope. See the [official Binance Spot REST documentation](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#symbol-order-book-ticker).

The default universe bound is 1,000 instruments (`MARKET_DATA_SPOT_QUOTE_SNAPSHOT_MAX_INSTRUMENTS`, allowed range 1–5,000). If the discovered active universe exceeds the configured bound, capture stops with an explicit error; it does not silently rotate, sample or claim full coverage. Each valid instrument quote is stored as an instrument-scoped `spot_quote_snapshot_<timeframe>` observation in the existing market-observation database. The snapshot records a single local receive timestamp and interval bucket. Binance's REST book-ticker response does not provide a per-row event timestamp, so the application does **not** invent one: a quote is usable only when the local receive time is no later than the candle feature timestamp and the quote is no more than two base-candle intervals old.

Missing symbols, malformed quotes, crossed quotes, locked quotes and duplicate symbol rows remain unavailable. The collector and feature provider require a strictly positive, uncrossed spread (`best_bid < best_ask`); `best_bid == best_ask` is not retained as zero-spread evidence, and `best_bid > best_ask` is rejected. Zero displayed size does not invalidate an otherwise valid price spread, but top-book imbalance is unavailable when total size is zero. The snapshot never manufactures a quote for a missing instrument and never backfills historical spreads.

At runtime, the application registers `SpotMicrostructureFeatureProvider` when either `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED=true` **or** `MARKET_DATA_SPOT_QUOTE_SNAPSHOT_CAPTURE_ENABLED=true`. This is required for snapshot-only installations: it converts the stored best-bid/ask observations into the point-in-time `spot_flow.spread_percent` feature already defined by market-feature version 9. For each feature timestamp, the provider scans only the preceding 480 base-timeframe bars and still enforces same-instrument identity, a non-future quote timestamp, a maximum quote age of two bars and a strictly positive spread. The enabled provider namespace is included in the training configuration fingerprint; this change does not introduce a new feature-definition version or relax promotion gates.

At the reported 540-instrument, five-minute universe, one row per instrument per 5m interval means up to 155,520 quote observations per day and about 32.4 million over a 60,000-candle (~208-day) history. This is material SQLite/HDD growth. Keep the feature disabled until disk capacity and the owner's database/backup policy have been checked. The default training observation limit remains 5,000; it does not change automatically when capture is enabled.

For training history at five-minute cadence, set `APP_MODEL_TRAINING_MAX_OBSERVATIONS=60000` for one quote/flow/depth feed, `120000` for two feeds, or `180000` when quote snapshots, flow and depth are all retained for the same instrument. The repository and training configuration both enforce a 200,000-row maximum. Increase the local value only after reviewing RAM, HDD growth, and representative observation coverage. Never change a local `.env` automatically as part of a code update.

## Storage

The application uses four distinct SQLite stores:

| Store | Contents |
|---|---|
| Market data | Instruments, tickers, candles, verified inactive intervals and observations |
| Paper trading | Simulated account, orders, fills, positions, protective plans and ledger |
| Application | Cycles, decisions, issues, bootstrap and training status |
| Model registry | Model artifacts, versions, candidates, active state and promotion history |

The default paths are shown in .env.example; the owner's local .env may point to other local disks. Keep all four stores separate. The active database paths are owner configuration: do not move, delete, rebuild or substitute the databases as part of routine code updates. Make and verify a consistent backup before any planned storage maintenance.

The market-observation store also maintains instrument/time and global/time indexes for bounded per-instrument observation reads. These are created automatically when the store opens. On a database that predates these indexes, the first startup builds them by scanning the current observation table and adds index storage; allow for one-time startup work proportional to the existing observation row count. This matters before enabling broad quote capture: without the instrument/time index, a training read for one symbol can degrade to a full scan as quote snapshots accumulate. Keep quote capture disabled until the index build is complete and local disk capacity has been checked. The index adds no synthetic or modified observation rows.

For a read-only inventory of stored historical candles across every symbol and timeframe, run `crypto-ai-trader-sqlite coverage --data-dir /path/to/data`. Add `--timeframe 5m` to filter the report. It prints JSON with per-market candle counts, earliest open/latest close timestamps, date-span and verified-inactive-interval counts. It never writes to the database and deliberately does not claim that the rows form a gap-free series; run it before planning an archive backfill or increasing historical retention. Add `--include-observations` to also group persisted `market_observations` by source, dataset, schema version and symbol, with stored counts, distinct external IDs and first/last observation timestamps. This separate read-only aggregation is opt-in because the table may be large. Add `--include-quote-continuity` to audit only `spot_quote_snapshot_<timeframe>` datasets. It reports per-symbol stored rows, valid/distinct interval buckets, duplicate and invalid rows, unobserved intervals between the first and last observed bucket, interval coverage rate and age of the latest snapshot. It implies `--include-observations` and uses SQLite JSON functions. It also adds version-2 universe coverage: expected instruments are based on the latest locally recorded active Binance crypto Spot ticker row per symbol, with oldest/newest ticker age, valid timeframe-aligned bucket coverage and a list of instruments with no aligned quote bucket. If the ticker table does not exist, it uses the historical Binance crypto Spot candle inventory as a clearly labelled fallback. The local ticker inventory is a proxy, not proof of current exchange status or the exact rotating training batch. An aligned bucket timestamp does not validate bid/ask payload values, feature-cutoff freshness or an executable spread. Unobserved intervals do not prove missing trades or an exchange outage, and leading/trailing intervals outside the first/last observed buckets are excluded. Use `/api/training` and `/api/models` to verify actual selected-signal point-in-time spread coverage and after-cost evidence; do not infer those from universe coverage.

For a read-only explanation of the current latest-ticker and bounded candle-range SQLite access paths, run `crypto-ai-trader-sqlite audit-query-plans --data-dir /path/to/data`. It uses `EXPLAIN QUERY PLAN` against a read-only connection and reports the selected plan details plus each table's primary-key columns; it does not execute the SELECTs, fetch market rows, benchmark, or modify the database.

For broader historical Binance Spot 5-minute candles, use the bounded public-archive importer. By default, `--all-stored-spot-symbols` selects the union of symbols recorded in the local Binance Spot ticker and candle tables whose quote asset is **USDT**, including inactive historical symbols. Use `--stored-quote-asset USDC` to select another quote asset, or `--stored-quote-asset '*'` to explicitly include all stored Spot quote assets. This filter applies only to the database-derived `--all-stored-spot-symbols` set; explicit `--symbol` and `--symbols-file` entries remain exactly as supplied and should be reviewed separately. You can supply any number of extra symbols in a UTF-8 file (one `BASE/QUOTE` per line); neither method is limited to the ten-symbol live microstructure watchlist. The first invocation is a **dry run** and downloads/checksums archives without writing:

```bash
crypto-ai-trader-sqlite import-binance-spot-klines \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --all-stored-spot-symbols \
  --start-date 2024-01-01 --end-date 2024-01-31
```

Add `--symbols-file /path/to/additional-symbols.txt` or repeat `--symbol BASE/QUOTE` to supplement the persisted symbol set. The symbols-file and the local database symbol selection can also be used without one another.

The importer chooses monthly archives for complete months and daily archives for partial month edges, verifies each `.CHECKSUM`, normalises pre-2025 millisecond and 2025-onward microsecond Spot timestamps, and refuses conflicting rows. It defaults to at most 24 archive files and 50 MiB per compressed archive; change those bounds deliberately for larger batches. A 404 is reported as unavailable, not converted into synthetic candles. Exact existing rows are skipped, so a completed archive may be safely retried.

**Applying writes is deliberately guarded.** Stop the application first, create and verify a coordinated four-store backup on a separate destination, then provide that verified backup directory:

```bash
crypto-ai-trader-sqlite backup \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --destination /mnt/backup/crypto-ai-trader-before-archive-import
crypto-ai-trader-sqlite verify-backup \
  --backup-dir /mnt/backup/crypto-ai-trader-before-archive-import
# After stopping crypto-ai-trader:
crypto-ai-trader-sqlite import-binance-spot-klines \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --backup-dir /mnt/backup/crypto-ai-trader-before-archive-import \
  --all-stored-spot-symbols \
  --start-date 2024-01-01 --end-date 2024-01-31 --apply \
  --confirm-application-stopped
```

The CLI verifies the backup manifest and checksums again before writing. Writes commit one archive at a time, not as one global batch; if a later archive fails, earlier completed archives remain committed and may be safely retried. Keep the runtime stopped throughout an applying run.

Historical Binance Spot aggregate trades can also be imported into the existing flow-observation schema. It uses the same `--all-stored-spot-symbols` / `--stored-quote-asset` selection (USDT by default) and explicit-symbol behaviour as the candle importer. This command is separate from candle import and does not create quotes or spread:

```bash
crypto-ai-trader-sqlite import-binance-spot-aggtrades \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --all-stored-spot-symbols \
  --start-date 2024-01-01 --end-date 2024-01-01
```

The aggTrade command is dry-run by default. It verifies each daily ZIP and SHA-256 checksum, validates the eight-column aggregate-trade CSV, uses millisecond timestamps before 1 January 2025 and microseconds from that date onward, and aggregates each verified full-day file into 288 five-minute buckets. It applies Binance's taker-side convention: `isBuyerMaker=true` contributes seller-aggressive flow; `false` contributes buyer-aggressive flow. Both aggregate-event count and underlying raw trade count are recorded. Empty five-minute buckets are explicit zero-flow observations only when the full-day archive is present and checksum-valid; a 404 archive is unavailable and creates no buckets. The importer accepts completed UTC days only; the current and future UTC day are rejected so partial-day data cannot be labelled complete.

The importer writes `spot_microstructure_5m` schema-version-1 observations compatible with the current feature provider. Historical rows contain no bookTicker values: bid, ask, sizes and `quote_observed_at_ms` stay null. **They improve historical buy/sell flow features but do not improve spread coverage.**

The default limits are 24 daily archive files per run, 256 MiB compressed per archive and 2 GiB uncompressed per CSV. These are per-run resource bounds, not a limit on the number of symbols in the overall research universe. Use dry-run batches and inspect actual storage before increasing them. The archive-count check is `unique symbols × requested days`; a broad universe will need multiple batches or an explicitly reviewed `--max-archives` value. A successful archive writes 288 observations per symbol-day. Exact existing observations are skipped; conflicting rows fail closed. If a different live observation already owns the same 5-minute bucket (matched by the stored `bucket_start_ms` even when its receive timestamp is earlier than bucket close), the archive bucket is skipped and counted in `existing_bucket_rows_skipped`; this preserves any captured live bookTicker quotes and prevents duplicate time buckets. Applying requires `--apply`, `--confirm-application-stopped` and a separately verified four-store `--backup-dir`, just like the kline import. Keep the application stopped while applying. Use the same `backup` and `verify-backup` workflow described above; each symbol-day file commits independently and is retryable.

The current `APP_MODEL_TRAINING_MAX_OBSERVATIONS=5000` captures about 17.4 days at one five-minute observation per instrument, even though candle history can span about 208 days. A full 208-day quote-snapshot history adds roughly 32.4 million observations for 540 instruments; the capture is opt-in and the storage growth must be budgeted explicitly. Do not change local `.env` or assume the capture task raises the training window.

Historical OHLCV/aggregate-trade archives do **not** reconstruct historical best-bid/ask or satisfy point-in-time spread evidence.

## Safety configuration

Review the local .env and retain these settings:

- TRADING_MODE=paper
- LIVE_TRADING_ENABLED=false
- APP_DASHBOARD_HOST=127.0.0.1
- Public market-data credentials are not required; leave Binance private API credentials blank unless a separately reviewed feature explicitly requires them.
- `PAPER_TRADING_MAX_OPEN_POSITIONS=5` controls the maximum number of distinct open paper positions. It is configurable; increase it deliberately (for example, to `20`) only after reviewing available paper equity and exposure limits.
- `APP_MAX_ORDERS_PER_CYCLE=5` is a separate throughput cap on order submissions in one scheduler cycle. Raising it does not raise the open-position cap.

The open-position cap is enforced by the independent risk manager for new instruments. Existing instrument exposure, order notional, per-instrument exposure, total portfolio exposure, daily loss and drawdown checks remain independently enforced. Reduce-only exits remain governed by their position/quantity checks.

## Paper execution fee assumption

The default paper fee is `PAPER_TRADING_FEE_RATE=0.001`, which is **0.1% of executed notional value per fill**. For each fill the simulator calculates:

```
fee = filled_quantity × simulated_execution_price × 0.001
```

Partial-fill fees are summed across the actual fills. Both the entry fill and the exit fill incur their own 0.1% fee; for equal entry/exit notionals that is approximately 0.2% round-trip fees, before the separately configured slippage and any observed spread. This is a simulator assumption, not a claim about the user's Binance fee tier or actual exchange commissions.

Configuration precedence is: saved dashboard overrides, process environment, local `.env`, then code defaults. The Settings tab shows both the saved value and the value active in the running process. Use the per-setting **Reset override** action to remove a dashboard override; the process environment still takes precedence over `.env`:

```bash
printf 'process environment: '
printenv PAPER_TRADING_FEE_RATE || echo '(unset)'
grep -n '^PAPER_TRADING_FEE_RATE=' .env || true
```

Set the effective value to `0.001` and restart the application if the active value differs. If it is absent from all three configuration sources, the code default is `0.001`. Changing this value changes training cost assumptions and the runtime training fingerprint; scheduled training will be due again after the configuration change.


Market collection is read-only. Binance Spot public-data connectivity does not verify private account APIs, Binance Australia product availability or order placement. No live execution gateway is present.

## Install and run

Python 3.11 or newer is required. Python 3.12 is the preferred validation target.

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp -n .env.example .env
~~~

Review .env before starting, especially the database paths and paper-only settings.

Start the application from the repository root:

~~~bash
crypto-ai-trader
~~~

Open the dashboard from the same machine at [http://127.0.0.1:8765](http://127.0.0.1:8765). The **Settings** tab exposes all 84 non-secret settings in `.env.example`, grouped by function. Changes are validated together and saved locally to `data/application_settings.json`; `.env` and credentials are not rewritten. Every saved change requires an application restart. `TRADING_MODE=paper` and `LIVE_TRADING_ENABLED=false` are visible but locked, and the dashboard remains loopback-only.

## Operator endpoints

Status endpoints are read-only GET requests. Manual training and settings updates are loopback-only POST actions. Settings updates write only validated non-secret overrides to the local settings file; they do not reconfigure the running process until it is restarted.

| Endpoint | Purpose |
|---|---|
| /api/health | Scheduler, model readiness, paper/live mode and protective-exit monitor |
| /api/cycles | Recent cycle results and errors |
| /api/decisions | Recent decisions and execution outcomes |
| /api/decision-diagnostics | Active/candidate model availability by horizon and complete latest-cycle `NO_TRADE` reason counts |
| /api/history-bootstrap | Discovered instruments, bootstrap dispositions and latest gap/inactivity diagnostics |
| /api/training | Latest training summary, versions, per-horizon calibration fit/audit counts, purged rows, ECE, Brier/log-loss, selected temperature, explicit calibration rejection reasons and actual in-process task state |
| POST /api/training/run | Queue one immediate training attempt on the running scheduler; bypasses only retry cooldown and rejects duplicate/disabled requests |
| /api/settings | Read-only view of non-secret settings, local overrides, and restart-required state |
| POST /api/settings | Validate and save local non-secret setting overrides; rejects unknown/locked settings and invalid combined configurations |
| /api/models | Model registry versions, surge/direction calibration, held-out skill and selected-signal gross/estimated after-fee-slippage diagnostics, including historical spread coverage |
| /api/reconciliation | Paper-ledger consistency and audit results |
| /api/portfolio | Paper equity, cash, P&L, fees and position history |

## Quality checks — local VMware is authoritative

**GitHub-only repository editing policy:** all tracked source, test, documentation and repository-configuration changes are made remotely on GitHub, using disposable task branches and pull requests. Never ask the owner to edit tracked files, create commits, push changes, cherry-pick, or check out a task branch in VMware. The owner's local checkout stays on `main`; the local workflow is limited to fetching/fast-forwarding `origin/main`, running the requested checks, and sharing the output. After a PR is merged, the owner pulls `main` and runs the checks when requested. If a check fails, the owner posts the full output; the fix is made on GitHub in a new PR, then the owner pulls and reruns. Local `.env`, credentials, databases, model artifacts and personal untracked files remain owner-controlled and must never be edited or replaced as part of a repository patch.

Hosted GitHub Actions are **not a required validation dependency** for this project. PR #242's Python quality jobs for 3.11 and 3.12, change-history check and merge-history finalizer reported failures. PR #243's Python quality jobs for 3.11 and 3.12 and its change-history job also reported failures with no step details. PR #244's Python 3.11/3.12 quality jobs and merge-history finalizer reported failures with no step details. PR #245's Python 3.11/3.12 quality jobs, change-history check and merge-history finalizer also reported failures with no step details. PR #246's Python 3.11/3.12 quality jobs, change-history check and merge-history finalizer likewise reported failures with no step details. Log retrieval for failed jobs in these runs returned `404 BlobNotFound`, so the causes are unresolved; do not describe those checks as passing or infer that the owner's local suite failed. The latest code-bearing owner VMware result is the exact-head PR #260 run recorded below: Python 3.12.3, Ruff passed, mypy had no issues in 14 source files, pytest reported 577 passed and 1 skipped in 55.91 seconds, and coverage was 82%. The tested head was `695fb014ba50c9c8a2d9665e76c71efd01c52ee7`; the skip is the optional read-only Binance integration check. Earlier exact-head results remain historical records for their respective PRs. The owner keeps VMware on `main`, pulls merged changes, and runs requested local checks after the pull. Record the exact commit, Python version and command results; never claim a pass from inaccessible or empty hosted jobs.

From the repository root, on Python 3.12 (Python 3.11 may also be checked when installed), install the development dependencies once:

~~~bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
~~~

After syncing the exact proposed commit and confirming `git status --short`, run the complete local quality suite with **one command**:

~~~bash
ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing
~~~

This single command stops at the first failure and runs Ruff over the repository-owned `src` and `tests` trees, strict mypy over the configured package, then the complete pytest suite with coverage. Record the exact commit, Python version, full command output, pass/fail/skip counts and coverage in the PR. The command must run in the owner's VMware environment; hosted Actions are not a substitute.

Do not clean/reset untracked files to make the checkout look tidy. Preserve the owner's .env, backup/helper files, databases, WAL/SHM, model artifacts and local paper ledger. Tests must remain isolated from the active four SQLite stores and production data. If the command fails, do not merge the code PR: capture the full output, fix remotely on a new disposable GitHub branch/PR, then pull and rerun. Do not patch the local checkout. Record skipped optional integration tests separately from failures. Documentation-only PRs require document/link/content review and must not claim that Python behaviour tests ran.

The workflow files under `.github/workflows/` may remain as optional automation, but do not use failed or inaccessible hosted-job logs as local validation evidence. The owner VMware output is the required code-quality record.

### Progress / Next — 21 December 2026

- **Current integration state:** PR #260 is the latest code-bearing merge, squash-merged at 2026-12-21 04:08:17 UTC as `3b5ae671c4bafd786e65d641e041760791ae3523`. Its exact VMware-tested head was `695fb014ba50c9c8a2d9665e76c71efd01c52ee7`.
- **Latest audit task:** PR [#264](https://github.com/NOMORE-M/crypto-ai-trader/pull/264) is open from `fix/reuse-validated-ticker-for-order-risk-20261221`. The source audit found that new and resumed market orders were checked against a second ticker fetched inside the independent risk manager, while the matcher filled against the first ticker. The fix passes the validated execution ticker to the risk check and retains standalone risk-manager fetching when no quote is supplied. Three deterministic regressions cover immediate orders, resumed partial fills and the independent risk freshness limit. Final PR head is `7b9d92914bd9e78552ca8e375044a14a722e595e`; the first VMware attempt stopped at Ruff with F821 (missing `MarketTicker` import), now fixed; mypy and pytest have not yet run on the corrected head.
- **Owner VMware acceptance — PR #260:** Python 3.12.3; Ruff passed; strict mypy had no issues in 14 source files; pytest **577 passed, 1 skipped, 0 failed** in 55.91 seconds; coverage **82%** (11,286 statements; 1,977 missed). This historical result applies only to exact tested head `695fb014ba50c9c8a2d9665e76c71efd01c52ee7`, not this new branch. The single skip was the optional read-only Binance integration test.
- **PR #252 fixes:** locked books produce no spread-cost estimate; market-order risk notional includes configured paper slippage; minimum-notional preflight uses the side-specific simulated market fill price. Limit orders retain their specified limit-price basis.
- **PR #260 fixes:** protective exits persist a fail-closed deferred state below executable venue minimum notional, retain the original trigger across rebound/restart, retry against the validated quote, and decrement protected quantity atomically for each partial protective fill.
- **Open issues:** #94 remains open for forward quote/spread acceptance, corporate-action data eligibility and owner-data economic validation. No second quote collector is required or proposed.
- **Owner-data and operating gates:** the production corporate-action catalogue remains owner-local and unverified. Keep `APP_MODEL_TRAINING_ENABLED=false`, paper mode active and live trading disabled. Do not modify owner databases, WAL/SHM, catalogue, credentials or model artefacts.
- **Model evidence:** latest owner-supplied 21 December diagnostics show 0/8 available horizons, 223/223 candidate fallback records rejected, incomplete selected-signal spread coverage for every horizon with signals, and blank after-cost expectancy. The latest recorded 400 decisions were all NO_TRADE because corporate-action coverage was missing. These are dated owner-supplied snapshots, not live state. No fresh walk-forward, backtest, multi-cycle surge-strategy result or profitability improvement is established.
- **Next:** obtain owner VMware exact-head results for the current risk/fill-quote PR. If green, merge and delete its branch, then continue with issue #94's read-only owner-data eligibility and spread-evidence steps. Do not train until the catalogue and quote gates are independently satisfied.

## Roadmap position and next acceptance gates

The project remains at **Stage 6 — paper validation and evidence-led improvement**. The integrated production learner remains the regularised linear model family. The long-term objective is to enter near cycle/local lows, accumulate in bounded tranches and exit into strength; no implementation or profitability claim is justified until the owner data supports point-in-time, after-cost validation.

**Current blockers, in order:**

1. **Risk/fill quote consistency — code PR awaiting owner test.** New and resumed market orders must be evaluated against the same validated ticker used by the simulated matcher. The branch adds regression coverage for both execution paths and the independent freshness limit. Its first VMware attempt found an F821 undefined `MarketTicker` annotation at `ai_prediction_decision.py:598`; the import was added in the corrected head `7b9d92914bd9e78552ca8e375044a14a722e595e`. The full suite still needs to run.
2. **Corporate-action eligibility.** The checked-in catalogue example is intentionally empty. Owner-local coverage must be verified from exhaustive official-source evidence for the exact instruments and training interval. Do not infer actions or no-action coverage from OHLC jumps, partial searches or the 128-token current bStocks crosswalk. Keep training disabled.
3. **Point-in-time execution costs.** Quote snapshots are forward-only and locally receive-timestamped. The 21 December supplied diagnostics showed incomplete spread coverage on selected held-out signals and no net expectancy. Never back-date quotes or synthesize historic bid/ask from OHLC/aggTrades.
4. **Owner-data model evaluation.** Only after gates 2 and 3 are satisfied, allow one scheduled multiplier-1 training/evaluation run. Keep purged chronological splits, unseen-instrument holdouts, calibration, minimum signal support, complete selected-signal spread coverage and positive after-cost LONG protective-path return requirements unchanged.
5. **Strategy goal and multi-cycle evidence.** The checked-in 2026 June–December research sample is not multiple complete market cycles; its final holdout has already been examined and is closed. No reliable max drawdown/time-underwater or full-cycle DCA/trailing-exit result is currently established. Collect genuinely new forward evidence after a strategy specification and cost assumptions are frozen. No leverage/live trading.
6. **Model challengers and features.** Retain the regularised linear model as benchmark. Only test feature groups or a challenger on identical frozen splits, and retain changes only if repeated out-of-sample results improve without worsening calibration, support, regimes or after-cost economics.

**Test command:** `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing`. Run on the exact proposed commit in VMware; do not claim green until the actual output is supplied. Hosted GitHub Actions are not the acceptance gate.

## Project documentation

- [Local paper runtime operations and optional stability runbook](docs/LOCAL_PAPER_SOAK_RUNBOOK.md) — installation, safety, monitoring, bootstrap, training, backups and optional prolonged observation.
- [Operator historical Spot data handoff](docs/OPERATOR_HANDOFF_2026-12-15.md) — owner-PC import/freshness audit evidence and strict no-reimport/no-new-backup constraints.
- [Local-first architecture research](docs/LOCAL_FIRST_ARCHITECTURE_RESEARCH.md) — storage, deployment and integration constraints.
- [Upward-surge feature research](docs/UPWARD_SURGE_FEATURE_RESEARCH.md) — evidence and feature research for the current forecasting target.
- [Direction feature research](docs/DIRECTION_FEATURE_RESEARCH.md) — further point-in-time feature/data research.
- [Deep feature and model analysis](docs/FEATURE_MODEL_DEEP_ANALYSIS.md) — source-code audit, long-surge hypotheses, model gaps and the empirical experiment roadmap.
- [Multi-strategy research specification](docs/multi_strategy_research_specification.md) — research specification, not an approved strategy implementation.
- [Change history](docs/CHANGE_HISTORY.md) — dated record of merged changes.
- [Next-session handover](docs/NEXT_SESSION_HANDOVER.md) — current branch/PR state, safety boundaries, owner-PC evidence gaps and exact continuation steps.

## Development and merge policy

`main` is the only permanent integration branch. Every task uses one short-lived feature/fix/docs branch and one pull request targeting `main`. A branch is a disposable workspace, not a long-lived development line. GitHub automatically deletes the PR head when it merges because `delete_branch_on_merge=true`; no separate manual deletion step is required. PR #260 is the latest code-bearing merge; issue #255's protective-exit minimum-notional fix is complete. PRs #240–#247 and #250, #253, #254, #256–#259, #261 and #262 are documentation-only follow-ups. PRs #248 and #251 were closed without merging, superseded by PRs #249 and #252 respectively. Issue #149's code work is complete. Issue #94 (forward quote/spread acceptance and owner-data economic validation) remains open.

Every pull request must add its own dated/pending entry to `docs/CHANGE_HISTORY.md` in the same PR. After merge, verify that the merge-history finalizer replaced the pending timestamp and SHA. If it did not, create a documentation-only follow-up after verifying the actual UTC merge time and merge commit; never guess either value or infer the cause of a failed/inaccessible workflow. Keep this README, `docs/NEXT_SESSION_HANDOVER.md` and the change history current whenever implementation, setup, safety, validation or owner-operator instructions change. README updates are part of the same relevant PR, not an informal future task.

Before merging code, run Ruff, strict mypy and pytest locally in VMware using the commands above and attach the real output, exact tested commit and Python version to the PR. Once the required VMware checks pass on the exact proposed code head, merge without waiting for a separate owner permission prompt. This standing authorization does not replace the required test output: do not merge code on stale results, an untested head, or an empty Actions job. Documentation-only PRs need document/link/content review and an accurate change-history entry; they do not require Python behaviour tests and must not claim that such tests ran.

Do not add live trading, hosted databases or hosted AI dependencies as part of routine feature work. Live execution remains unimplemented and requires a separate owner-approved design and review.
