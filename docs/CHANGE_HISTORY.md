# Change History

This file is the chronological audit trail for merged pull requests. It records what changed, when the change reached its target branch, and the resulting merge commit. The README is deliberately kept to the current project state; do not use it as a running list of old changes.

## Required update process

Every pull request targeting main must add its own entry to this file in the same pull request. Use the heading format shown by the pull-request template and include a concise summary plus the two pending metadata fields.

- The change-history job in .github/workflows/quality.yml fails a pull request if this file is not changed or the PR entry is missing/incomplete.
- .github/pull_request_template.md reminds contributors to add the history record and review whether the current README needs updating.
- .github/workflows/record-merge-history.yml fills in the actual UTC merge timestamp and full merge commit SHA after a PR is merged into main.
- Update the README only when current behaviour, setup, safety boundaries or operator instructions change. Every merge gets a history record, even when the README does not change.
- Update the operator runbook or research documents in the same PR when the task changes those instructions.

New entries are appended after the existing entries. Do not rewrite or remove earlier history; correct an old entry only when it is factually wrong, and explain the correction in the PR summary.

## Merged changes

## PR #1 — feat(foundation): establish shared application foundation
- Merged (UTC): 2026-12-09 05:36:37 UTC
- Merge commit: [5b5ebee](https://github.com/NOMORE-M/crypto-ai-trader/commit/5b5ebee36aba1167c8db2ef29043b9c6d28dd859)
- Pull request: [#1](https://github.com/NOMORE-M/crypto-ai-trader/pull/1)
- Summary: Created validated settings and secret redaction, immutable shared domain contracts, typed async interfaces, injectable UTC clock/logging context, and the hard paper-only/live-disabled configuration gate.

## PR #2 — feat(market-intelligence): add Binance market data and analysis pipeline
- Merged (UTC): 2026-12-09 05:36:52 UTC
- Merge commit: [7fd93d1](https://github.com/NOMORE-M/crypto-ai-trader/commit/7fd93d1f17d4cb5dc60199ef71c9127d95682ee8)
- Pull request: [#2](https://github.com/NOMORE-M/crypto-ai-trader/pull/2)
- Summary: Added the read-only Binance Spot adapter, dynamic instrument discovery, request pacing/retries, ticker/order-book/candle ingestion, SQLite persistence, market features, quality checks and public-connectivity workflow.

## PR #3 — docs: update integrated project status after module merges
- Merged (UTC): 2026-12-09 06:41:06 UTC
- Merge commit: [6600a0d](https://github.com/NOMORE-M/crypto-ai-trader/commit/6600a0df9b9f3247e6ad1bb9afbc53117dadc614)
- Pull request: [#3](https://github.com/NOMORE-M/crypto-ai-trader/pull/3)
- Summary: Recorded the integrated Foundation/Market Intelligence status, Australia as the initial runtime location with global market scope, public connectivity evidence and the still-disabled private/live-trading boundary.

## PR #6 — feat(market-intelligence): add bounded historical data backfill
- Merged (UTC): 2026-12-10 10:31:36 UTC
- Merge commit: [285ca39](https://github.com/NOMORE-M/crypto-ai-trader/commit/285ca39d332201125f6da76566041af7216f8a6f)
- Pull request: [#6](https://github.com/NOMORE-M/crypto-ai-trader/pull/6)
- Target branch: feature/market-intelligence
- Summary: Added bounded paginated candle backfill, quote/symbol selection, exact coverage audits, missing-range incremental sync, page-level persistence and restart-safe idempotent recovery.

## PR #4 — feat(ai-prediction): add forecast decisions and independent risk gate
- Merged (UTC): 2026-12-10 14:02:44 UTC
- Merge commit: [3e2aa4b](https://github.com/NOMORE-M/crypto-ai-trader/commit/3e2aa4b366c569e45e86655020651fcde3da1b45)
- Pull request: [#4](https://github.com/NOMORE-M/crypto-ai-trader/pull/4)
- Summary: Added validated multi-horizon forecast contracts, calibrated/after-cost decision policy, input freshness/quality checks and an independent risk gate that respects instrument capabilities.

## PR #8 — feat(trading): add durable paper execution and portfolio lifecycle
- Merged (UTC): 2026-12-10 14:03:15 UTC
- Merge commit: [e10cfd1](https://github.com/NOMORE-M/crypto-ai-trader/commit/e10cfd1971ad6860386f802bb31bc68b3a35f8f7)
- Pull request: [#8](https://github.com/NOMORE-M/crypto-ai-trader/pull/8)
- Summary: Added the paper-only execution engine with a separate durable SQLite ledger, simulated order/fill lifecycle, portfolio positions and accounting, and risk-controlled paper execution.

## PR #5 — feat(learning): add local paper runtime and model lifecycle
- Merged (UTC): 2026-12-10 14:03:37 UTC
- Merge commit: [aabaf14](https://github.com/NOMORE-M/crypto-ai-trader/commit/aabaf14a277b62eca3f64e17c5e4350c97fbde18)
- Pull request: [#5](https://github.com/NOMORE-M/crypto-ai-trader/pull/5)
- Summary: Added future-only outcome labels, point-in-time historical features, chronological purged train/validation/test splits, model training/evaluation/registry lifecycle and the local application runtime/dashboard.

## PR #9 — Speed up historical bootstrap with six background workers
- Merged (UTC): 2026-12-11 05:25:30 UTC
- Merge commit: [924f630](https://github.com/NOMORE-M/crypto-ai-trader/commit/924f630173f12942ac5c59cfeafcb54748ec0fcf)
- Pull request: [#9](https://github.com/NOMORE-M/crypto-ai-trader/pull/9)
- Summary: Moved resumable historical bootstrap into a bounded six-worker background pool, independent of normal market/paper cycles, while preserving shared exchange request pacing.

## PR #10 — Filter malformed symbols from Binance Spot discovery
- Merged (UTC): 2026-12-11 05:52:28 UTC
- Merge commit: [e4eb10b](https://github.com/NOMORE-M/crypto-ai-trader/commit/e4eb10badcf88603acde5c42d147bc4b8150df99)
- Pull request: [#10](https://github.com/NOMORE-M/crypto-ai-trader/pull/10)
- Summary: Validated Binance base/quote/provider symbol metadata and filtered malformed or mismatched instruments before analysis and bootstrap.

## PR #11 — Support Unicode Binance Spot symbols
- Merged (UTC): 2026-12-11 05:57:42 UTC
- Merge commit: [8439f8d](https://github.com/NOMORE-M/crypto-ai-trader/commit/8439f8db8dd959fef07b892f891b14341410ad50)
- Pull request: [#11](https://github.com/NOMORE-M/crypto-ai-trader/pull/11)
- Summary: Allowed valid Unicode alphanumeric asset symbols and percent-encoded WebSocket paths while retaining strict exchange-symbol consistency checks.

## PR #12 — Reduce HTTP log noise and expand prediction horizons
- Merged (UTC): 2026-12-11 06:09:17 UTC
- Merge commit: [36191dd](https://github.com/NOMORE-M/crypto-ai-trader/commit/36191ddf74ac3af2e9a558b8b0e88066ea084e28)
- Pull request: [#12](https://github.com/NOMORE-M/crypto-ai-trader/pull/12)
- Summary: Reduced routine HTTP log noise and added eight independently evaluated configurable horizons: 5m, 30m, 1h, 4h, 8h, 12h, 18h and 24h.

## PR #13 — Use upward-only surge signals and trade ready horizons independently
- Merged (UTC): 2026-12-11 06:27:15 UTC
- Merge commit: [3522e3f](https://github.com/NOMORE-M/crypto-ai-trader/commit/3522e3fc72b31d8d739f5fb7643ebf482ef0aa8f)
- Pull request: [#13](https://github.com/NOMORE-M/crypto-ai-trader/pull/13)
- Summary: Changed the objective to an upward 5% surge, introduced calibrated LONG-only surge decisions, made horizon promotion independent, and rejected legacy bidirectional-surge artifacts.

## PR #14 — Exclude unfinished candles from live prediction inputs
- Merged (UTC): 2026-12-11 11:28:26 UTC
- Merge commit: [05a9abf](https://github.com/NOMORE-M/crypto-ai-trader/commit/05a9abf4dadec426682e4c4bd96eb0a5adb4c022)
- Pull request: [#14](https://github.com/NOMORE-M/crypto-ai-trader/pull/14)
- Summary: Excluded still-forming candles from live feature analysis so forecasts use completed candle data only.

## PR #15 — Add paper P&L dashboard and upward-surge feature research
- Merged (UTC): 2026-12-11 11:44:09 UTC
- Merge commit: [267ecb5](https://github.com/NOMORE-M/crypto-ai-trader/commit/267ecb53ba4592435c0c44e6676af5851c58016d)
- Pull request: [#15](https://github.com/NOMORE-M/crypto-ai-trader/pull/15)
- Summary: Added read-only portfolio/P&L and position history reporting to the dashboard, fee-aware paper accounting, and the upward-surge feature research document.

## PR #16 — Make SQLite application startup independent of database size
- Merged (UTC): 2026-12-11 14:03:39 UTC
- Merge commit: [3ade93f](https://github.com/NOMORE-M/crypto-ai-trader/commit/3ade93fd4dd5c5d81edd2980a8a092da45c34e76)
- Pull request: [#16](https://github.com/NOMORE-M/crypto-ai-trader/pull/16)
- Summary: Replaced exhaustive database-wide startup scans with bounded SQLite startup checks; retained exhaustive integrity/foreign-key audits for explicit offline maintenance and backup verification.

## PR #17 — Retry training when previously promoted models are missing
- Merged (UTC): 2026-12-11 14:19:46 UTC
- Merge commit: [b6e404a](https://github.com/NOMORE-M/crypto-ai-trader/commit/b6e404abab32359968ad00e658e49959b1d1d85e)
- Pull request: [#17](https://github.com/NOMORE-M/crypto-ai-trader/pull/17)
- Summary: Made the scheduler retry training promptly when a prior promoted result no longer has the required calibrated active models in the registry.

## PR #18 — Retry model training immediately after config changes
- Merged (UTC): 2026-12-11 14:37:22 UTC
- Merge commit: [31e4c00](https://github.com/NOMORE-M/crypto-ai-trader/commit/31e4c000cc8b29dbb31ae1f80f9786b8497c4f9c)
- Pull request: [#18](https://github.com/NOMORE-M/crypto-ai-trader/pull/18)
- Summary: Fingerprinted effective training inputs and promotion policy so a changed training configuration bypasses the normal retry cooldown.

## PR #19 — Add trailing paper exits and align surge labels to 6% risk
- Merged (UTC): 2026-12-11 16:31:41 UTC
- Merge commit: [75f24e3](https://github.com/NOMORE-M/crypto-ai-trader/commit/75f24e3781e7c0e8a174e76e7972cf32dd91acd8)
- Pull request: [#19](https://github.com/NOMORE-M/crypto-ai-trader/pull/19)
- Summary: Added a persistent trailing-profit stop (5% activation, 2% trail), set the default protective stop to 6%, aligned +5% surge labels with conservative stop-first semantics, and added taker-flow/trade-count features.

## PR #20 — Use independent chronological calibration audits
- Merged (UTC): 2026-12-11 16:38:52 UTC
- Merge commit: [a877c11](https://github.com/NOMORE-M/crypto-ai-trader/commit/a877c119aaaaaff37364b7bfaaa9aecadf885c81)
- Pull request: [#20](https://github.com/NOMORE-M/crypto-ai-trader/pull/20)
- Summary: Separated calibration fitting from later untouched reliability auditing, purged overlapping outcomes across the partitions, and versioned the calibration method.

## PR #21 — Train on non-overlapping horizon outcomes
- Merged (UTC): 2026-12-11 16:47:36 UTC
- Merge commit: [3505f60](https://github.com/NOMORE-M/crypto-ai-trader/commit/3505f60014a1536339a6f1211a86bdc12b6acf1c)
- Pull request: [#21](https://github.com/NOMORE-M/crypto-ai-trader/pull/21)
- Summary: Purged overlapping forward outcome windows per instrument/timeframe before training and exposed raw, retained and purged sample counts by horizon.

## PR #22 — Add explicit missingness indicators to model features
- Merged (UTC): 2026-12-11 16:57:11 UTC
- Merge commit: [2f3e80b](https://github.com/NOMORE-M/crypto-ai-trader/commit/2f3e80b0b462611eb73bd8737b0d19f2dd8a950d)
- Pull request: [#22](https://github.com/NOMORE-M/crypto-ai-trader/pull/22)
- Summary: Added schema-v3 missingness indicators so absent measurements are distinguishable from measured zero values; older feature schemas are incompatible with current routing/promotion.

## PR #23 — Monitor paper protective exits independently of market cycles
- Merged (UTC): 2026-12-11 17:06:01 UTC
- Merge commit: [409bf5a](https://github.com/NOMORE-M/crypto-ai-trader/commit/409bf5a3048052a85516e5f925dbbd6168dadc62)
- Pull request: [#23](https://github.com/NOMORE-M/crypto-ai-trader/pull/23)
- Summary: Added a separately scheduled protective-exit monitor with a five-second default interval, serialized exit processing and exposed monitor health through the health endpoint.

## PR #24 — Align model-opened paper positions with forecast horizon
- Merged (UTC): 2026-12-11 17:22:14 UTC
- Merge commit: [b78ed4f](https://github.com/NOMORE-M/crypto-ai-trader/commit/b78ed4f695b6041c173148cac6775eab84e1e11f)
- Pull request: [#24](https://github.com/NOMORE-M/crypto-ai-trader/pull/24)
- Summary: Persisted forecast-horizon expiry on model-opened paper positions and close overdue positions with reduce-only execution while preserving protective exits.

## PR #25 — Coordinate Binance rate-limit cooldown across concurrent requests
- Merged (UTC): 2026-12-11 17:25:40 UTC
- Merge commit: [8b115c3](https://github.com/NOMORE-M/crypto-ai-trader/commit/8b115c3cd631cfe4f548932fb98c4aa79c42c0d5)
- Pull request: [#25](https://github.com/NOMORE-M/crypto-ai-trader/pull/25)
- Summary: Made Binance 429/418 Retry-After cooldown shared across concurrent requests so the adapter-wide request pacer pauses coherently.

## PR #26 — Skip paper entries after forecast horizon expires
- Merged (UTC): 2026-12-11 17:29:55 UTC
- Merge commit: [62ede78](https://github.com/NOMORE-M/crypto-ai-trader/commit/62ede788f02edfd6b868bf1e82cca92db24e8bf3)
- Pull request: [#26](https://github.com/NOMORE-M/crypto-ai-trader/pull/26)
- Summary: Prevented paper entries from being opened after their forecast outcome window has expired and recorded the reason for the skipped execution.

## PR #27 — Version surge labels with their stop-loss configuration
- Merged (UTC): 2026-12-11 17:37:50 UTC
- Merge commit: [36e54b3](https://github.com/NOMORE-M/crypto-ai-trader/commit/36e54b3d860276fd8248432fd4d256edb7fcbd1b)
- Pull request: [#27](https://github.com/NOMORE-M/crypto-ai-trader/pull/27)
- Summary: Added a stable surge-label configuration fingerprint and made training fingerprints/model routing require the current target, stop and stop-first semantics.

## PR #28 — Add quote-notional taker-flow features
- Merged (UTC): 2026-12-11 17:46:57 UTC
- Merge commit: [3af35aa](https://github.com/NOMORE-M/crypto-ai-trader/commit/3af35aa690c718f7547b15e9a0406d1ae9ee0aaf)
- Pull request: [#28](https://github.com/NOMORE-M/crypto-ai-trader/pull/28)
- Summary: Persisted Binance taker-buy quote volume and derived quote-notional imbalance features, with explicit unavailability for legacy/incomplete candles and market-feature definition version 2.

## PR #29 — fix: validate exact candle timeframe cadence
- Merged (UTC): 2026-12-11 23:59:44 UTC
- Merge commit: [afe58ed](https://github.com/NOMORE-M/crypto-ai-trader/commit/afe58edfc710c86d30a6cde7dfc9bb1433c1fb2b)
- Pull request: [#29](https://github.com/NOMORE-M/crypto-ai-trader/pull/29)
- Summary: Added exact UTC timeframe-boundary and cadence validation, including calendar-month arithmetic, and exposed irregular/misaligned candle diagnostics.

## PR #30 — Handle verified market inactivity in bootstrap and training
- Merged (UTC): 2026-12-12 01:17:32 UTC
- Merge commit: [212d7fb](https://github.com/NOMORE-M/crypto-ai-trader/commit/212d7fbc76c2ded9ba3bd01929571d7465d1955d)
- Pull request: [#30](https://github.com/NOMORE-M/crypto-ai-trader/pull/30)
- Summary: Persisted aggregate-trade-verified inactive intervals separately from candles, extended sparse-history bootstrap when needed, trained only on contiguous feature windows and omitted outcomes crossing unresolved gaps; no synthetic candles are created.

## PR #31 — Version gap-aware training outcome sampling
- Merged (UTC): 2026-12-12 01:26:38 UTC
- Merge commit: [5997353](https://github.com/NOMORE-M/crypto-ai-trader/commit/59973533ba2fecd1591905f219894495b7165d24)
- Pull request: [#31](https://github.com/NOMORE-M/crypto-ai-trader/pull/31)
- Summary: Bumped outcome-sampling method to version 3; legacy versions 1 and 2 remain readable for audit but are ineligible for current promotion and routing.

## PR #32 — Refresh README and paper runbook for gap-aware history
- Merged (UTC): 2026-12-12 01:38:24 UTC
- Merge commit: [0b9ae7d](https://github.com/NOMORE-M/crypto-ai-trader/commit/0b9ae7dc59bb7a4534f3b13db8bb6436f710df59)
- Pull request: [#32](https://github.com/NOMORE-M/crypto-ai-trader/pull/32)
- Summary: Updated the README and operator runbook with verified inactivity, no-synthetic-candle handling, outcome-sampling version 3 and the current owner-PC bootstrap/runtime checkpoint.

## PR #33 — Finalize README CI verification note
- Merged (UTC): 2026-12-12 01:40:26 UTC
- Merge commit: [4769589](https://github.com/NOMORE-M/crypto-ai-trader/commit/4769589195114d5fb19dcf78e4eb49c401a66d43)
- Pull request: [#33](https://github.com/NOMORE-M/crypto-ai-trader/pull/33)
- Summary: Corrected the README to record the successful pull-request and post-merge quality runs.

## Closed without merge

- PR #7, “feat(market-intelligence): add resilient history and extensible raw data architecture”, was closed without merging. Its snapshot was preserved separately under the annotated tag archive/market-intelligence-pr-7; it is not part of the deployed main change history and must not be merged wholesale.

## New merge entry

## PR #34 — Clean README and enforce per-merge change history
- Merged (UTC): 2026-12-12 01:50:26 UTC
- Merge commit: [d51212aa97d5acf44e53a6ad30f510af97c6ba45](https://github.com/NOMORE-M/crypto-ai-trader/commit/d51212aa97d5acf44e53a6ad30f510af97c6ba45)
- Pull request: [#34](https://github.com/NOMORE-M/crypto-ai-trader/pull/34)
- Summary: Replace the overgrown README with a current-state project guide, preserve the previous merged work in this chronological log, require a change-history entry in every pull request targeting main, and automatically finalize the real merge timestamp and commit link after merge.


## PR #35 — docs(research): deep audit of surge features and models
- Merged (UTC): 2026-12-12 02:00:42 UTC
- Merge commit: [1b0a5d113ed020bcfcd335134a39f6fb4df5f5f4](https://github.com/NOMORE-M/crypto-ai-trader/commit/1b0a5d113ed020bcfcd335134a39f6fb4df5f5f4)
- Pull request: [#35](https://github.com/NOMORE-M/crypto-ai-trader/pull/35)
- Summary: Add a source-code-grounded review of current feature coverage, multi-horizon sampling limits, surge/payoff target alignment, model calibration and validation gaps, plus a prioritised long-surge feature-ablation and downside-risk research programme.

## PR #36 — feat(market): add pre-breakout features and improve fit sampling
- Merged (UTC): 2026-12-12 03:28:48 UTC
- Merge commit: [da3478decce978b9d0e98b0c8b9a4a46b0d2424f](https://github.com/NOMORE-M/crypto-ai-trader/commit/da3478decce978b9d0e98b0c8b9a4a46b0d2424f)
- Summary: Add point-in-time multi-window price structure, quote-flow acceleration/persistence, participation and volatility features under market-feature definition v4 (including 4h/8h context); expand example live history to 1,000 bars and training/bootstrap history to 60,000 candles; move balanced fit-only sampling after per-instrument outcome purging and chronological partitioning; align surge-label v4 entry and gross expected-return targets to the paper trailing-exit path; add independent direction calibration and selected-signal after-cost diagnostics; preserve natural prevalence in calibration/held-out evaluation; update configuration, tests, research notes and runbook.


## PR #37 — fix(dashboard): handle disconnects and add research ablations
- Merged (UTC): 2026-12-12 03:46:50 UTC
- Merge commit: [969292cffa9d2f62a39f804401fdcc4ac1035988](https://github.com/NOMORE-M/crypto-ai-trader/commit/969292cffa9d2f62a39f804401fdcc4ac1035988)
- Summary: Suppress only expected dashboard client disconnect exceptions while preserving unrelated I/O errors; add an opt-in, fixed-split grouped feature-ablation runner that reports held-out predictive and selected-signal after-cost metrics without registry writes or promotion; add regression tests, local configuration and operator/research documentation.

## PR #38 — Keep live ticker freshness independent of SQLite writes
- Merged (UTC): 2026-12-12 04:48:27 UTC
- Merge commit: [182cece3344d6dc6f28efb658603c4bfe6088723](https://github.com/NOMORE-M/crypto-ai-trader/commit/182cece3344d6dc6f28efb658603c4bfe6088723)
- Pull request: [#38](https://github.com/NOMORE-M/crypto-ai-trader/pull/38)
- Summary: Avoid serializing live decision and paper risk ticker snapshots behind concurrent market-history SQLite writes; retain existing five-second freshness checks and add regression coverage for non-persisting runtime reads.

## PR #39 — Switch surge forecasting to five-minute candles
- Merged (UTC): 2026-12-12 05:26:43 UTC
- Merge commit: [09b8e64c2dd9d1fca35e1d2127d8fce1633aa7e4](https://github.com/NOMORE-M/crypto-ai-trader/commit/09b8e64c2dd9d1fca35e1d2127d8fce1633aa7e4)
- Pull request: [#39](https://github.com/NOMORE-M/crypto-ai-trader/pull/39)
- Summary: Default market analysis and training to 5-minute candles, use 15m as the shortest default horizon, bind model artifacts and registry routing to the training timeframe, scale prediction feature freshness to the candle interval plus cycle interval, preserve existing 1m history as a separate series, and update operator/research documentation.

## PR #40 — Resume historical candle bootstrap from persisted pages
- Merged (UTC): 2026-12-12 05:31:28 UTC
- Merge commit: [46285996f47c88af16174c35cf72a26ef6fff1f7](https://github.com/NOMORE-M/crypto-ai-trader/commit/46285996f47c88af16174c35cf72a26ef6fff1f7)
- Pull request: [#40](https://github.com/NOMORE-M/crypto-ai-trader/pull/40)
- Summary: Resume a backfill from a quality-valid completed-candle prefix already committed to SQLite, fetch only the missing tail, fall back to the original start when stored coverage is invalid, and avoid classifying an in-progress final candle as exhausted history.

## PR #41 — fix(market): recognise short history ending with an open candle
- Merged (UTC): 2026-12-12 05:52:22 UTC
- Merge commit: [529512f3b3ab553789d415e6513144b1e1e25adf](https://github.com/NOMORE-M/crypto-ai-trader/commit/529512f3b3ab553789d415e6513144b1e1e25adf)
- Summary: Preserve the available-history-exhausted signal when a short final Binance page includes an in-progress candle, and add regression coverage for instruments whose available history cannot satisfy the full 60,000-candle target.

## PR #42 — fix(market): classify full-page short-history boundaries
- Merged (UTC): 2026-12-12 06:20:37 UTC
- Merge commit: [0162d52d71103c474e3fb57a21254ef3d1badc57](https://github.com/NOMORE-M/crypto-ai-trader/commit/0162d52d71103c474e3fb57a21254ef3d1badc57)
- Pull request: pending
- Summary: Recognise a full final Binance page as exhausted when an unfinished final candle is returned and the instrument's first available candle begins after the requested history window; add regression coverage while preserving the non-exhausted result when history starts at the requested boundary.

## PR #43 — fix(training): bound historical feature and label accumulation
- Merged (UTC): 2026-12-12 13:57:48 UTC
- Merge commit: [31142d9a580c7a76ec578981153376fcd91dbc2b](https://github.com/NOMORE-M/crypto-ai-trader/commit/31142d9a580c7a76ec578981153376fcd91dbc2b)
- Pull request: pending
- Summary: Bound per-instrument historical feature snapshots and pre-split labelled examples using uniform chronological sampling, enforce horizon-sized gaps before labels are retained, release per-instrument references after processing, expose instrument-level training progress, and persist uncaught background failures as failed runs. Preserve all stored candle history and keep fit-sample capacity, chronological splitting, calibration, held-out evaluation and promotion gates intact.


## PR #44 — fix(learning): require complete after-cost surge evidence
- Merged (UTC): 2026-12-12 14:32:02 UTC
- Merge commit: [88f370dad0d5aa7cd9ba49d84c8453f20236094c](https://github.com/NOMORE-M/crypto-ai-trader/commit/88f370dad0d5aa7cd9ba49d84c8453f20236094c)
- Pull request: [#44](https://github.com/NOMORE-M/crypto-ai-trader/pull/44)
- Summary: Stop treating missing historical spread as zero in held-out surge evaluation; require complete point-in-time spread coverage, a minimum selected-signal count and positive after-cost expectancy for model promotion; reject legacy active models without this economic evidence; document the new readiness requirements.


## PR #45 — feat(market): capture bounded Spot microstructure observations
- Merged (UTC): 2026-12-12 15:03:43 UTC
- Merge commit: [96433d23dcfd76ba36bf81700f85937cc99ec234](https://github.com/NOMORE-M/crypto-ai-trader/commit/96433d23dcfd76ba36bf81700f85937cc99ec234)
- Pull request: pending
- Summary: Add opt-in Binance Spot `aggTrade` and `bookTicker` capture for an explicit watchlist of at most ten symbols; persist only complete timeframe-bucketed observations; derive point-in-time multi-window aggressive-flow, spread and top-of-book features under market-feature definition v5; bound historical provider lookups to each feature lookback; add regression tests and operator guidance. Full sequence-reconciled depth capture and historical quote backfill remain deferred.


## PR #46 — feat(market): reconstruct sequence-validated Spot depth
- Merged (UTC): 2026-12-12 18:56:50 UTC
- Merge commit: [547413e96ec6fd55a48ab5f24831234cce500b15](https://github.com/NOMORE-M/crypto-ai-trader/commit/547413e96ec6fd55a48ab5f24831234cce500b15)
- Pull request: pending
- Summary: Add opt-in Binance Spot `@depth@100ms` capture, bounded per-symbol REST snapshots, buffered first-event bridging and contiguous update-ID checks; resynchronise after gaps/disconnects; persist only completed sequence-valid timeframe buckets; derive point-in-time top-5/top-10/top-20 depth-imbalance features; version market features v6; add tests, configuration and operator guidance. Historical depth backfill remains deferred.


## PR #47 — feat(learning): add research-only early-surge timing diagnostics
- Merged (UTC): 2026-12-12 19:01:01 UTC
- Merge commit: [f21c8002cb8ba0831ada1f7c1270b6021a497674](https://github.com/NOMORE-M/crypto-ai-trader/commit/f21c8002cb8ba0831ada1f7c1270b6021a497674)
- Pull request: pending
- Summary: Derive a conservative first-third-of-horizon early-surge target from the existing time-to-surge label; report early-surge prevalence, timing and selected-signal early-entry diagnostics in held-out candidate metrics, the model registry and grouped feature ablations; add regression tests and research documentation. No production model head, decision rule or live execution path is changed.


## PR #48 — feat(learning): evaluate a research-only early-surge classifier
- Merged (UTC): 2026-12-12 19:09:03 UTC
- Merge commit: [e9aa287af1ae8bce6ea31bf1c3ba35cd2a803dba](https://github.com/NOMORE-M/crypto-ai-trader/commit/e9aa287af1ae8bce6ea31bf1c3ba35cd2a803dba)
- Pull request: pending
- Summary: Add a metrics-only linear classifier for the first-third-of-horizon early-surge target to the opt-in grouped research run; fit features on training only, calibrate on a purged earlier validation subset, audit later validation rows, and report average precision, Brier skill, threshold metrics and selected-signal after-cost evidence on the untouched test. The classifier is never registered, promoted or routed; update tests and operator/research documentation.


## PR #49 — feat(learning): add research-only directional barrier labels
- Merged (UTC): 2026-12-12 19:16:25 UTC
- Merge commit: [4ac8bfa62105c4be7324336530e3779b8fe8cdab](https://github.com/NOMORE-M/crypto-ai-trader/commit/4ac8bfa62105c4be7324336530e3779b8fe8cdab)
- Pull request: pending
- Summary: Add a future-only first-passage research outcome for upper-first, lower-first, neither-barrier and same-candle ambiguous paths; use next-candle-open entry, explicit configurable barriers, post-entry gap timing and conservative ambiguity; add chronological batch labelling with shared history validation and incomplete-tail omission; add regression tests and direction/model research documentation. No production direction, surge label, routing or execution behaviour changes.


## PR #50 — feat(learning): evaluate a research-only first-passage classifier
- Merged (UTC): 2026-12-13 01:40:20 UTC
- Merge commit: [608f119c424ecc668c71e65919d6cb83533cbf75](https://github.com/NOMORE-M/crypto-ai-trader/commit/608f119c424ecc668c71e65919d6cb83533cbf75)
- Pull request: pending
- Summary: Attach first-passage labels only during the opt-in feature-ablation workflow; fit a four-class softmax classifier with training-only scaling/weights, purged validation temperature selection and per-class later-validation reliability audits; report held-out multiclass Brier/skill, log loss, confusion matrix and class-wise metrics; fail closed when any class is missing from training/calibration; add tests and update operator/research documentation. No artifact, registry promotion, production routing or SHORT execution is introduced.


## PR #51 — feat(learning): evaluate barrier research across unseen assets and time folds
- Merged (UTC): 2026-12-13 02:11:26 UTC
- Merge commit: [745e58299b83dd66f27142a0567cac3618f950ea](https://github.com/NOMORE-M/crypto-ai-trader/commit/745e58299b83dd66f27142a0567cac3618f950ea)
- Pull request: pending
- Summary: Add deterministic expanding chronological folds crossed with balanced unseen-instrument groups; purge training/validation outcome windows at each boundary; add per-instrument training-only sampling caps, fold-level calibrated/abstention reports and aggregate held-out confusion/Brier/log-loss/class metrics; expose the nine-fit study behind a separate disabled-by-default environment switch requiring feature ablation; add isolation/calibration/config tests and operator/research documentation. No artifact registration, model promotion, production routing or SHORT execution is introduced.


## PR #52 — feat(learning): compare barrier risk with terminal direction baseline
- Merged (UTC): 2026-12-13 02:22:10 UTC
- Merge commit: [f096f423bb900a46a96c22ba3651eea474dec5fc](https://github.com/NOMORE-M/crypto-ai-trader/commit/f096f423bb900a46a96c22ba3651eea474dec5fc)
- Pull request: pending
- Summary: Add an opt-in matched comparator inside each calibrated first-passage walk-forward fold; train the existing terminal-direction model on the same capped training rows; score its independently calibrated P(down) against the identical LOWER_FIRST held-out labels; report AP, Brier, Brier skill, log loss, direction calibration counts and barrier-minus-baseline deltas; exclude uncalibrated baseline folds from paired aggregation; gate the extra nine fits behind a third disabled-by-default environment setting; add tests and update README/research/handover documentation. No registry promotion, production routing or SHORT execution.


## PR #53 — feat(learning): summarise paired barrier comparison stability
- Merged (UTC): 2026-12-13 02:26:59 UTC
- Merge commit: [2a52a44ed3c3012699993b1c08c3293605a285a4](https://github.com/NOMORE-M/crypto-ai-trader/commit/2a52a44ed3c3012699993b1c08c3293605a285a4)
- Pull request: pending
- Summary: Add descriptive fold-consistency summaries for matched barrier vs terminal-direction AP/Brier deltas; report mean/median/min/max and better/worse/tie counts overall and by time window / held-out asset group; explicitly avoid naive independent-fold confidence intervals because training windows and asset groups are dependent; add tests and update README/research documentation. No model, registry, production routing or execution behaviour changes.


## PR #54 — feat(learning): audit LONG outcomes by lower-first risk score
- Merged (UTC): 2026-12-13 02:33:44 UTC
- Merge commit: [1746bc3f333f43ccb090e16db1d33fdd4084caf4](https://github.com/NOMORE-M/crypto-ai-trader/commit/1746bc3f333f43ccb090e16db1d33fdd4084caf4)
- Pull request: pending
- Summary: Add a calibrated-test-only fixed-band audit of `P(LOWER_FIRST)` against the existing simulated LONG protective-path outcomes; report observed downside-first prevalence, gross protective-path return/positive rate, adverse/favourable excursion and exit reasons; estimate after-cost returns only where finite point-in-time spread is present, with explicit coverage and no imputation; add tests for bucket assignment, fees/slippage/spread arithmetic and uncalibrated abstention; update README and research documentation. No threshold selection, production entry-policy, registry, routing or execution change.


## PR #55 — feat(learning): pool LONG outcomes by lower-first risk band
- Merged (UTC): 2026-12-13 02:42:22 UTC
- Merge commit: [a0485538e423b07e5c07923b38da18dec67e37b4](https://github.com/NOMORE-M/crypto-ai-trader/commit/a0485538e423b07e5c07923b38da18dec67e37b4)
- Pull request: pending
- Summary: Aggregate fixed-band calibrated LOWER_FIRST held-out LONG protective-path audits across walk-forward folds; use test-row, strategy-outcome and spread-covered supports for their respective means/rates; preserve exact positive-return counts and summed exit reasons; expose per-band contributing fold counts and spread coverage; exclude unavailable/uncalibrated folds and never impute missing strategy returns or spreads; add unequal-support regression coverage and update operator/research/handover docs. No threshold selection, production entry policy, model registry, routing or execution changes.


## PR #56 — feat(learning): report LONG-risk band stability by time and asset
- Merged (UTC): 2026-12-13 02:47:04 UTC
- Merge commit: [10d726e83696d4d4dc81b08f38a26dd30f209483](https://github.com/NOMORE-M/crypto-ai-trader/commit/10d726e83696d4d4dc81b08f38a26dd30f209483)
- Pull request: pending
- Summary: Add marginal five-band LOWER_FIRST LONG protective-path audits by expanding time window and held-out instrument group; report fixed highest-versus-lowest band differences for observed downside-first prevalence, gross LONG protective-path mean return and estimated after-cost mean return; leave missing extreme-band or strategy/spread support unavailable; preserve per-group fold/sample supports; add tests and update README, research and handover documentation. These are descriptive overlapping views, not independent samples, confidence intervals, threshold selection or trading rules. No production routing or execution changes.


## PR #57 — feat(learning): measure ordered LOWER_FIRST risk-band consistency
- Merged (UTC): 2026-12-13 02:53:06 UTC
- Merge commit: [c44b2914fb2b21f4bd83a25ca19c5d3994d52afe](https://github.com/NOMORE-M/crypto-ai-trader/commit/c44b2914fb2b21f4bd83a25ca19c5d3994d52afe)
- Pull request: pending
- Summary: Add descriptive ordered-band consistency diagnostics for observed LOWER_FIRST prevalence and LONG gross/after-cost protective-path returns across all five fixed probability bands; report available band supports, ordered and consecutive-pair agreement rates/counts and strict order counts; mark metrics insufficient when fewer than three bands are supported and preserve partial availability; expose the diagnostics overall and by time window/held-out asset group; add tests and update README/research documentation. No confidence intervals, significance claims, threshold selection, production routing or execution changes.


## PR #58 — feat(market): add Spot-flow sell-absorption candidate
- Merged (UTC): 2026-12-13 03:03:38 UTC
- Merge commit: [0cc1ffac679ab25402c6a56d308041a40d9a0816](https://github.com/NOMORE-M/crypto-ai-trader/commit/0cc1ffac679ab25402c6a56d308041a40d9a0816)
- Pull request: [#58](https://github.com/NOMORE-M/crypto-ai-trader/pull/58)
- Summary: Add 3/5/15/60-bar Spot sell-absorption candidate using net aggressive sell quote-notional pressure relative to downside price impact over exactly aligned completed candle windows; fail closed on missing/incomplete buckets, missing/non-finite/negative flow notionals or misaligned price candles; bump market-feature definition to v7 so older models require retraining; add feature/provider and version regression tests; document capture dependency, formula and research acceptance. The feature is a research proxy only and does not alter decision policy, registry promotion or execution.


## PR #59 — feat(trading): configure paper open-position limit
- Merged (UTC): 2026-12-13 03:53:39 UTC
- Merge commit: [94875cdb87ab6a0d6f7b4f966f180567dd911b66](https://github.com/NOMORE-M/crypto-ai-trader/commit/94875cdb87ab6a0d6f7b4f966f180567dd911b66)
- Pull request: [#59](https://github.com/NOMORE-M/crypto-ai-trader/pull/59)
- Summary: Make the paper execution maximum number of distinct open positions configurable through `PAPER_TRADING_MAX_OPEN_POSITIONS`, defaulting to the existing safe value of five; validate positive integer values and wire the value into the default independent risk limits; add configuration, risk-gate and runtime wiring regression tests; document the separate per-cycle order cap and unchanged exposure/loss controls. Paper-only/live-disabled behaviour is unchanged.


## PR #60 — fix(market): honor verified inactivity during live analysis
- Merged (UTC): 2026-12-13 05:21:37 UTC
- Merge commit: [2aed452e585627805d333284b162aef0637a9c85](https://github.com/NOMORE-M/crypto-ai-trader/commit/2aed452e585627805d333284b162aef0637a9c85)
- Pull request: [#60](https://github.com/NOMORE-M/crypto-ai-trader/pull/60)
- Summary: Load persisted exchange-verified inactive intervals for the analyzed candle window and pass them to live candle-quality validation, matching historical-bootstrap validation. Add regression coverage proving fully verified gaps are accepted as warnings while unverified gaps remain rejected. No candle records, bootstrap state, training artifacts, model promotion policy or paper/live execution settings are changed.

## PR #61 — ui: refresh local paper-trading dashboard
- Merged (UTC): 2026-12-13 06:22:35 UTC
- Merge commit: [57593ba061af2af3983627ff533b71dfdaddd5d4](https://github.com/NOMORE-M/crypto-ai-trader/commit/57593ba061af2af3983627ff533b71dfdaddd5d4)
- Pull request: [#61](https://github.com/NOMORE-M/crypto-ai-trader/pull/61)
- Summary: Redesign the existing local read-only dashboard with responsive navigation and layout, runtime-health tiles, paper portfolio KPI cards, clearer position/cycle/decision/model tables, historical-bootstrap progress, training evaluation summaries, ledger reconciliation status and manual/automatic refresh. Preserve the existing GET-only API, loopback binding, paper-only/live-disabled boundary, and avoid external assets or services. Add page-contract regression assertions.
## PR #62 — ui: add dedicated dashboard pages and clearer status colours
- Merged (UTC): 2026-12-13 10:44:19 UTC
- Merge commit: [6640019dbd21eeb9fdaba7b2dc9d5d35f403f35f](https://github.com/NOMORE-M/crypto-ai-trader/commit/6640019dbd21eeb9fdaba7b2dc9d5d35f403f35f)
- Pull request: [#62](https://github.com/NOMORE-M/crypto-ai-trader/pull/62)
- Summary: Replace anchor-scrolling dashboard sections with isolated Overview, Portfolio, Open Positions, Closed Positions, Activity, Learning and Integrity pages; add active-tab navigation, distinct position summaries and full-width detail tables; strengthen positive/negative P/L colour treatment and runtime-health states; retain the local read-only API, loopback-only binding, paper-only/live-disabled boundary, ten-second refresh and no external dependencies.
## PR #63 — docs: refresh operational handover and next-stage checklist
- Merged (UTC): 2026-12-13 10:51:16 UTC
- Merge commit: [35605d7ebc1f5259eddf7ca1985c44c9c785f71e](https://github.com/NOMORE-M/crypto-ai-trader/commit/35605d7ebc1f5259eddf7ca1985c44c9c785f71e)
- Pull request: [#63](https://github.com/NOMORE-M/crypto-ai-trader/pull/63)
- Summary: Update the next-session handover with merged PRs #60–#62, the latest main tip and passing quality runs; distinguish confirmed local startup/training observations from evidence not yet supplied; prioritise local checkout synchronisation, post-PR #60 cycle validation, the 72-hour paper soak, offline SQLite integrity/backup verification and real-data model evidence. No application code, databases, credentials, risk limits or trading execution settings change.
## PR #64 — docs: record owner-PC paper runtime checkpoint
- Merged (UTC): 2026-12-13 11:01:11 UTC
- Merge commit: [8f90e684f2f5915884a4c65b35753d164dfa1eb0](https://github.com/NOMORE-M/crypto-ai-trader/commit/8f90e684f2f5915884a4c65b35753d164dfa1eb0)
- Pull request: [#64](https://github.com/NOMORE-M/crypto-ai-trader/pull/64)
- Summary: Record the owner's 13 December 2026 local checkout sync and paper-runtime API snapshot, including 50 recent zero-error cycles, the 5-minute bootstrap dispositions, surge-label v4/feature v7/sampling v5 training rejection and missing point-in-time spread coverage, paper portfolio and reconciliation totals. Correct runbook maintenance/query commands to use the owner's active `/mnt/archive/crypto-ai-trader/data` directory. Clearly distinguish the initial ~45-minute clean sample from a formal 72-hour soak. No application code, databases, credentials, `.env`, risk limits or execution settings change.

## PR #65 — improve probability calibration temperature search
- Merged (UTC): 2026-12-13 15:28:53 UTC
- Merge commit: [3d3098f965278751a97a473949e1f4ce6f8bd529](https://github.com/NOMORE-M/crypto-ai-trader/commit/3d3098f965278751a97a473949e1f4ce6f8bd529)
- Pull request: [#65](https://github.com/NOMORE-M/crypto-ai-trader/pull/65)
- Summary: Replace the coarse nine-value temperature grid with an 81-point logarithmic search spanning 0.1–10 for binary and multiclass temperature scaling; bump calibration method version so artifacts from the previous search are not treated as current; add regression coverage for the expanded ordered range and updated artifact version. Preserve purged earlier-validation fitting, untouched later-validation audit, all promotion/evidence thresholds and paper/live execution boundaries.

## PR #66 — feat(learning): expose per-horizon calibration failure diagnostics
- Merged (UTC): 2026-12-13 15:35:34 UTC
- Merge commit: [da2c021286275309a5b24d52231fb734c80ea495](https://github.com/NOMORE-M/crypto-ai-trader/commit/da2c021286275309a5b24d52231fb734c80ea495)
- Pull request: [#66](https://github.com/NOMORE-M/crypto-ai-trader/pull/66)
- Summary: Report per-horizon surge and direction calibration diagnostics through the scheduled training summary, including training/fit/audit class support, fit rows purged before calibration, audit ECE and proper scoring metrics, selected temperatures and search-boundary hits, and explicit fail-closed rejection codes. Keep temperature selection confined to the purged earlier fit partition and preserve the untouched later audit and all existing acceptance gates. Add regression tests and update operator/research handover documentation; no production routing, decision, risk or execution policy changes.

## PR #67 — docs: refresh handover after calibration diagnostics merge
- Merged (UTC): 2026-12-13 15:38:21 UTC
- Merge commit: [0d81f0dd2195c95ba8e1579407232cdd3f56988c](https://github.com/NOMORE-M/crypto-ai-trader/commit/0d81f0dd2195c95ba8e1579407232cdd3f56988c)
- Pull request: pending
- Summary: Record the merged PR #66 calibration diagnostics, current main and disposable-branch state, the verified Python 3.11/3.12 validation result, and the owner-PC versus remote-main commit difference. Clarify the next operator steps for local sync, a fresh v3 training run, per-horizon diagnostic review, spread coverage and the formal paper soak. No application code, database, configuration, risk or execution changes.

## PR #68 — fix(learning): clamp directional softmax probability rounding
- Merged (UTC): 2026-12-13 16:11:04 UTC
- Merge commit: [c67e490880c1fd2b4fbe1ee413549264824bd874](https://github.com/NOMORE-M/crypto-ai-trader/commit/c67e490880c1fd2b4fbe1ee413549264824bd874)
- Pull request: [#68](https://github.com/NOMORE-M/crypto-ai-trader/pull/68)
- Summary: Prevent candidate evaluation from failing when the LONG and SHORT components of a three-class softmax sum to slightly more than one after floating-point rounding and Decimal conversion. Cap the exported SHORT probability at the remaining probability mass, add a deterministic regression test and version the candidate-evaluation fingerprint so the pre-fix completed training run is retried after deployment. Calibration method, class-support thresholds, labels, promotion gates, model routing, risk and execution remain unchanged.

## PR #69 — docs: refresh handover after PR #68 merge
- Merged (UTC): 2026-12-13 16:13:48 UTC
- Merge commit: [9e073067f1bac2a157171441a2713968ed4ada4e](https://github.com/NOMORE-M/crypto-ai-trader/commit/9e073067f1bac2a157171441a2713968ed4ada4e)
- Pull request: [#69](https://github.com/NOMORE-M/crypto-ai-trader/pull/69)
- Summary: Record PR #68's merge commit/time and passing Python 3.11/3.12 checks; update the owner-PC versus remote-main position after the merge; replace stale draft status and next steps with a safe local fast-forward, preservation of backups and SQLite stores, and the versioned fresh calibration-v3 rerun. Documentation only; no code, database, local environment file, risk, model-policy or execution changes.

## PR #70 — docs: record post-fix calibration-v3 training results
- Merged (UTC): 2026-12-13 23:30:36 UTC
- Merge commit: [f07be057ec9ce07a2d42848579d9520e108ed9ec](https://github.com/NOMORE-M/crypto-ai-trader/commit/f07be057ec9ce07a2d42848579d9520e108ed9ec)
- Pull request: [#70](https://github.com/NOMORE-M/crypto-ai-trader/pull/70)
- Summary: Record the owner-PC fast-forward to `27b0071`, local Ruff/pytest result, and post-PR #68 calibration-v3 training run `25f470097f0c49d7a925795c695a8b3d`. Document that the probability-sum errors are gone, seven of eight horizons now pass both calibration heads, 15m remains below the fit-positive minimum, and all eight candidates remain rejected on economic evidence including missing point-in-time spread/after-cost return. Record the deterministic six-instrument holdout for the supplied 30-symbol universe and the forward-only, ten-symbol spread-capture constraints. Documentation only; no code, database, local environment file, trading settings or promotion gates change.

## PR #71 — feat(maintenance): add read-only market data coverage report
- Merged (UTC): 2026-12-13 23:37:12 UTC
- Merge commit: [79080d852d67165397b760635514f16c12facd53](https://github.com/NOMORE-M/crypto-ai-trader/commit/79080d852d67165397b760635514f16c12facd53)
- Pull request: [#71](https://github.com/NOMORE-M/crypto-ai-trader/pull/71)
- Summary: Add a read-only SQLite coverage inventory across all stored exchange/market/product/symbol/timeframe groups, with candle counts, first/last timestamps, date spans and verified-inactive interval counts; support an optional timeframe filter; add tests and operator documentation. The report does not infer continuity, invent candles, or modify any store.

## PR #72 — feat(market): add bounded checksum-verified Binance Spot archive import
- Merged (UTC): 2026-12-13 23:53:10 UTC
- Merge commit: [56dd79b206dbcba69011bb7c5477a583ac5d54f5](https://github.com/NOMORE-M/crypto-ai-trader/commit/56dd79b206dbcba69011bb7c5477a583ac5d54f5)
- Pull request: [#72](https://github.com/NOMORE-M/crypto-ai-trader/pull/72)
- Summary: Add a bounded 5m Binance Spot archive downloader/importer for arbitrary supplied symbol lists; verify SHA-256 checksums, validate the 12-column CSV, normalize the documented pre-/post-1 January 2025 timestamp units, enforce exact 5m candle boundaries, and use per-archive SQLite transactions. Default to dry-run, skip identical stored candles, refuse conflicting rows, select all locally persisted Spot symbols (including inactive historical symbols) or add arbitrary external symbols, require explicit stopped-application acknowledgement plus a separately located verified four-store backup before CLI apply, add mocked archive/SQLite tests and document safe operations. No training, model-promotion, spread inference, risk or execution policy changes.

## PR #73 — docs: refresh handover after Binance archive importer merge
- Merged (UTC): 2026-12-13 23:56:16 UTC
- Merge commit: [0e570d1040e598eaf97128d9ed15a3a845493505](https://github.com/NOMORE-M/crypto-ai-trader/commit/0e570d1040e598eaf97128d9ed15a3a845493505)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/73
- Summary: Record PR #72's merge and successful PR-head/post-merge quality results, advance the documented integration base to 5f84248, document that the owner PC remains last confirmed at 27b0071, and distinguish implemented 5m Spot kline archive import from future aggTrades/spread-history work. Clarify the safe broad-universe dry-run procedure and the conservative archive-file cap. Documentation only; no runtime, local environment, database, model or trading-policy changes.

## PR #74 — feat(maintenance): report stored market-observation coverage
- Merged (UTC): 2026-12-13 23:59:48 UTC
- Merge commit: [5e8aefb2182abfe26e1d5d96a4e7b5cf87f40334](https://github.com/NOMORE-M/crypto-ai-trader/commit/5e8aefb2182abfe26e1d5d96a4e7b5cf87f40334)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/74
- Summary: Extend the read-only market-data coverage report with an opt-in grouped inventory of market_observations by source, dataset, schema version, exchange and symbol; report stored counts, distinct external IDs and first/last observation timestamps; keep the extra full-table aggregation disabled by default; add tests for multiple datasets, absent observation tables and CLI opt-in; update operator and historical-data planning docs. No database writes, payload transformation, model, configuration or trading-policy changes.

## PR #75 — fix(market): match flow observations by stable instrument identity
- Merged (UTC): 2026-12-14 00:06:37 UTC
- Merge commit: [1d25abc55415950dd6cd04529fbf5c4478a7c028](https://github.com/NOMORE-M/crypto-ai-trader/commit/1d25abc55415950dd6cd04529fbf5c4478a7c028)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/75
- Summary: Match persisted Spot microstructure observations to candles by stable exchange, market type, product type and symbol identity rather than full Instrument equality, which can change when listing status or exchange trading filters change; preserve the point-in-time observation timestamp cutoff; add a regression test using historical listing metadata; bump market-feature definition to version 8 and update artifact compatibility/version tests so old artifacts require retraining. No trading decision, risk, spread-imputation, promotion or execution policy changes.

## PR #76 — feat(market): import daily Binance Spot aggTrade archives into flow observations
- Merged (UTC): 2026-12-14 00:22:07 UTC
- Merge commit: [555fa56c158f28de3764ec2c054161d9a9300fa0](https://github.com/NOMORE-M/crypto-ai-trader/commit/555fa56c158f28de3764ec2c054161d9a9300fa0)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/76
- Summary: Add a bounded daily-only Binance Spot aggTrades archive importer using the official eight-column CSV; verify SHA-256/ZIP/CSV, normalize pre-/post-2025 timestamp units, validate monotonic aggregate/raw trade IDs and event times, aggregate maker-side aggressive buy/sell volumes plus underlying trade counts into 288 complete 5m observations per verified full day, including confirmed zero-trade buckets; write into the existing spot_microstructure_5m schema with distinct archive external IDs; dry-run by default, per-archive transactions, exact-idempotent skip/conflict refusal, broad stored-symbol selection and the same stopped-application/separate verified-four-store-backup interlocks; add mocked tests and operator guidance. Historical archive payloads do not include quotes or spread; no training retention, model gates, routing, risk or execution settings change.

## PR #77 — docs: record merged historical aggTrade importer
- Merged (UTC): 2026-12-14 00:24:24 UTC
- Merge commit: [c2689f70898d1feeca8648c71b2697cf52cf42cb](https://github.com/NOMORE-M/crypto-ai-trader/commit/c2689f70898d1feeca8648c71b2697cf52cf42cb)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/77
- Summary: Record PR #76's merge commit/time and passing Python 3.11/3.12 PR-head checks, advance the documented main integration base to d69ec2c after merge-history finalization, and note the owner PC remains last confirmed at 27b0071. Mark the historical daily aggTrade importer as integrated, explain the same-bucket live-observation preservation behavior, and prioritize safe owner-PC sync plus broad-universe dry-run/coverage review. Documentation only; no application code, local configuration, databases, models or trading policy changes.

## PR #78 — docs: finalize handover after PR #77 merge
- Merged (UTC): 2026-12-14 00:27:46 UTC
- Merge commit: [aa508a3350dbb2c358a5e5073424e0cf73f6576d](https://github.com/NOMORE-M/crypto-ai-trader/commit/aa508a3350dbb2c358a5e5073424e0cf73f6576d)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/78
- Summary: Record PR #77's merge commit and successful post-merge Python 3.11/3.12 quality run, advance the latest remote-main reference to 115faf68, state that only permanent main remains after automatic branch deletion, and instruct the owner to fast-forward to the latest origin/main rather than a pinned pre-finalizer SHA. Documentation only; no application, local configuration, SQLite, model or trading-policy changes.

## PR #79 — docs: record PR #78 merge-history finalization
- Merged (UTC): 2026-12-14 00:31:09 UTC
- Merge commit: [336241086255affd419e75c39e6c281fcd7307f8](https://github.com/NOMORE-M/crypto-ai-trader/commit/336241086255affd419e75c39e6c281fcd7307f8)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/79
- Summary: Record PR #78's merge and successful post-merge Python 3.11/3.12 quality run, remove the pre-finalizer 115faf68 current-main reference, clarify that the owner must fast-forward to the latest origin/main, and confirm the repository has only permanent main after automatic feature-branch deletion. Documentation only; no source, local configuration, database, training, paper or live-trading changes.


## PR #80 — feat(learning): increase natural calibration sample coverage

- Merged (UTC): 2026-12-14 01:09:23 UTC
- Merge commit: [6d61cd2165d695f6afe279e37d5a0b16c8ea5f11](https://github.com/NOMORE-M/crypto-ai-trader/commit/6d61cd2165d695f6afe279e37d5a0b16c8ea5f11)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/80
- Summary: Add a bounded pre-split historical snapshot multiplier, defaulting to 1, so calibration/audit/held-out partitions can receive denser natural-prevalence observations without raising the separate 30,000-row fit cap; include the setting in the training fingerprint and `/api/training` diagnostics; add runtime-config and budget regression tests; document the 15m calibration support experiment. No class balancing, threshold relaxation, model routing, risk, paper execution or live-trading changes.


## PR #81 — docs: refresh handover after PR #80 calibration update
- Merged (UTC): 2026-12-14 01:12:51 UTC
- Merge commit: [b3503bb29e411e7da482662b6a87c585528dcd03](https://github.com/NOMORE-M/crypto-ai-trader/commit/b3503bb29e411e7da482662b6a87c585528dcd03)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/81
- Summary: Record PR #80's merge commit, successful PR-head and post-merge Python 3.11/3.12 quality checks, automatic deletion of its disposable branch, and the latest remote-main reference. Refresh owner-PC fast-forward guidance and correct the historical-data plan to recognise PR #72/#76 importers as already integrated, while preserving the last owner-confirmed local commit and backup protections. Documentation only; no model, source, local data, configuration, training, paper or live-trading behaviour changes.


## PR #84 — feat(research): add effective-dated cross-venue asset identity registry
- Merged (UTC): pending
- Merge commit: pending
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/84
- Summary: Add a research-only immutable registry mapping exact exchange/market/product instruments to stable canonical asset IDs over evidence-backed half-open time intervals. Reject ticker-only IDs, overlapping mappings, unknown assets, non-HTTPS evidence, naive timestamps and contract-based aliases without contract addresses. Preserve the Bybit TON-to-GRAM transition gap, distinguish OPG Spot from Linear, and support dated AERO contract migration metadata. Add registry tests and implementation notes. No venue downloads, data imports, SQLite changes, training integration, local configuration, model policy, paper execution or live-trading changes.


## PR #85 — feat(research): add read-only Bybit cross-venue Spot history
- Merged (UTC): pending
- Merge commit: pending
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/85
- Summary: Add a read-only Bybit V5 Spot candle adapter with bounded newest-first pagination, Decimal normalization, retries and fail-closed response validation. Add a coordinator that fetches only exact, evidence-backed Spot aliases in their effective time windows and returns venue-specific history slices without persistence, quote conversion, gap filling, Binance candle/label merging or training integration. Add contract tests for pagination, malformed and rate-limited responses, derivatives rejection, alias boundaries and the TON-to-GRAM suspension. No SQLite writes, imports, model policy, paper execution or live-trading changes.



## PR #86 — feat(research): calculate point-in-time cross-venue features
- Merged (UTC): pending
- Merge commit: pending
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/86
- Summary: Add a standalone research-only calculator over provenance-tagged venue history slices. Require effective-dated canonical identity at the feature time, exact active Spot aliases, same quote asset and a different source exchange. Count active aliases even when history is missing. Exclude future/unpublished and stale candles using an explicit publication lag and maximum age. Calculate same-quote return, quote-volume ratio and price dispersion only over contiguous windows with synchronous venue endpoints; never bridge missing bars. No production feature-engine registration, training integration, SQLite writes, model policy, paper execution or live-trading changes.


## PR #82 — feat(research): ablate early-surge feature families

- Merged (UTC): pending
- Merge commit: pending
- Pull request: pending
- Summary: Extend the opt-in early-surge research head from a baseline-only experiment to baseline, price-structure, Spot-flow, Spot-depth, volatility and all-supported-feature comparisons on the same purged chronological partitions; retain training-only fitting, natural prevalence, purged earlier calibration fit, later untouched calibration audit and untouched test; report unavailable families as skipped; expand regression coverage and update the documented fixed-split / total fit budget to 13 / 31 per horizon. Research-only metrics; no artifacts, registration, promotion, production routing, risk, paper execution or live-trading changes.


## PR #83 — feat(learning): train across the full discovered market universe
- Merged (UTC): pending
- Merge commit: pending
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/83
- Summary: Remove the implicit 10/30-market scheduled training batch default and decouple training rotation from the 50-instrument live inference cycle cap. `APP_MODEL_TRAINING_MAX_INSTRUMENTS=0` now selects every instrument dynamically discovered in the configured exchange/market/quote scope; positive values remain an explicit rotating resource cap. Add a bounded history/feature worker pool (APP_MODEL_TRAINING_WORKERS, default 4, range 1–8), with one instrument per worker and deterministic post-collection ordering. Preserve the shared per-instrument snapshot budget, the 30,000-row post-split fit ceiling, purged temporal splits, unseen-instrument holdout, natural class prevalence and all promotion gates. Add regression tests for a 75-symbol universe, a separately bounded live inference batch and concurrent training workers. No live capture, order routing, paper execution or promotion policy changes.


## PR #87 — feat(research): add cross-venue early-surge ablation harness
- Merged (UTC): pending
- Merge commit: pending
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/87
- Summary: Add a standalone offline ablation that compares the existing early-surge baseline with a cross-venue-only feature family on the same already-purged chronological split. Enriches labelled examples at each row's own as-of time using preloaded verified venue-history slices, reports train/validation/test coverage, and skips the cross-venue fit when training has no fresh verified source coverage. Metrics-only; no network access, persistence, production feature registration, model registration, scheduled-training integration, paper execution or live-trading changes.

## PR #88 — fix(data): tolerate exact repeated Binance Spot kline rows
- Merged (UTC): 2026-12-14 11:31:10 UTC
- Merge commit: [71ccf088089aad4c1eaed2d157dcfb6d0c3aa13e](https://github.com/NOMORE-M/crypto-ai-trader/commit/71ccf088089aad4c1eaed2d157dcfb6d0c3aa13e)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/88
- Summary: Accept repeated rows in official Binance Spot kline archives only when the complete 12-field CSV row exactly matches the previously validated row at the same open timestamp. Continue rejecting conflicting duplicate timestamps and out-of-order new candles. Report skipped exact duplicate rows per archive and in the batch summary; add regression tests for the repeated-block case, conflicting duplicates and out-of-order timestamps. No SQLite writes, synthetic candles, quote/spread imputation, model policy, paper execution or live-trading changes.

## PR #91 — feat: use eligible model candidates for paper trading
- Merged (UTC): 2026-12-15 18:26:44 UTC
- Merge commit: [bd78c9bbdb892c360d2dcfe4d32019c88b965468](https://github.com/NOMORE-M/crypto-ai-trader/commit/bd78c9bbdb892c360d2dcfe4d32019c88b965468)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/91
- Summary: Preserve promoted active models as first choice per horizon and add an opt-in paper-runtime fallback to the newest candidate passing calibration, label/configuration fingerprint, timeframe, feature-schema, held-out sample/skill/interval and minimum signal checks. Candidate status is not mutated; missing selected-signal spread and after-cost expectancy continue to block production promotion. Tag candidate-backed forecasts and decision records for audit. Carry model ID, version and registry source from each forecast to its paper entry order, persist attribution on the open position and reconstruct it on closed-position history; expose the fields in the dashboard. Add regression coverage for fallback selection, active-model priority and attribution through the paper position lifecycle. Paper-only routing; no live execution, risk limits, order sizing, position limits or protective exits changed.


## PR #92 — docs: clarify paper fees and refresh roadmap checkpoint
- Merged (UTC): 2026-12-15 18:37:32 UTC
- Merge commit: [6787749b30da322a9d93dae3cfd51e851d95754c](https://github.com/NOMORE-M/crypto-ai-trader/commit/6787749b30da322a9d93dae3cfd51e851d95754c)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/92
- Summary: Clarify that the default paper fee is 0.1% of executed notional per fill, including the fee treatment across partial fills and separate entry/exit legs; document the local environment override and add a regression assertion for the default rate. Refresh the README, local paper runbook and owner handover with the 16 December state, mark Stage 6 paper validation as in progress, and identify the recorded 72-hour soak, post-soak four-store integrity/backup, prospective spread capture and fresh model-evidence work as the remaining ordered milestones. Paper-only settings and all production promotion gates remain unchanged.


## PR #93 — docs: continue paper validation during parallel development
- Merged (UTC): 2026-12-15 18:42:08 UTC
- Merge commit: [14c4fc87f25d1fc23c1b3ae080866b7ebf1051e0](https://github.com/NOMORE-M/crypto-ai-trader/commit/14c4fc87f25d1fc23c1b3ae080866b7ebf1051e0)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/93
- Summary: Make the continuous 72-hour paper soak an optional release/stability exercise rather than a prerequisite for Stage 6 engineering. Update the README, operational runbook, model roadmap and next-session handover to describe concurrent monitored paper operation and incremental software/data improvements. Prioritise a bounded deterministic rotating point-in-time quote/spread-capture design across the wider rotating fit and unseen-asset test universe, with exact timestamp/candle cutoffs, explicit missing-coverage semantics and resource limits. Keep routine reconciliation, risk controls, production promotion gates and paper-only/live-disabled boundaries unchanged.
## PR #95 — style: tidy Python source and test spacing
- Merged (UTC): 2026-12-15 18:54:16 UTC
- Merge commit: [808ebd4e09385763959d95d0276b68a8b5f6158c](https://github.com/NOMORE-M/crypto-ai-trader/commit/808ebd4e09385763959d95d0276b68a8b5f6158c)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/95
- Summary: Remove excess blank-line runs and whitespace-only blank lines from production Python modules and tests. Formatting-only cleanup; no trading, prediction, calibration, risk, storage, configuration or execution behaviour changes.


## PR #90 — docs: preserve owner-PC historical data audit handoff
- Merged (UTC): 2026-12-15 21:56:29 UTC
- Merge commit: [6e192701ca70b93a74235a4d5e3356753a6611c5](https://github.com/NOMORE-M/crypto-ai-trader/commit/6e192701ca70b93a74235a4d5e3356753a6611c5)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/90
- Summary: Preserve the 14–15 December owner-PC historical-data audit evidence, including import reports, per-timeframe candle coverage, inspected cadence discontinuities and explicit no-reimport/no-new-backup operating constraints. Documentation only; no application code, SQLite database, local configuration, model artifacts or trading policy changes.


## PR #96 — feat: expose per-horizon decision diagnostics
- Merged (UTC): 2026-12-15 21:58:11 UTC
- Merge commit: [3b410046863d4ab0f75b8b5d085a61236a86e513](https://github.com/NOMORE-M/crypto-ai-trader/commit/3b410046863d4ab0f75b8b5d085a61236a86e513)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/96
- Summary: Add a read-only diagnostics endpoint reporting active/candidate/unavailable model coverage per configured horizon and complete NO_TRADE reason counts for the latest cycle. Include decision and model usage counts by horizon. No prediction thresholds, training/promotion gates, order sizing, risk controls, paper execution or live-trading behaviour change.

## PR #97 — feat(market): add broad point-in-time Spot quote snapshots
- Merged (UTC): 2026-12-15 22:11:34 UTC
- Merge commit: [0345f5cd140db2aab2142330e76c33828d2fe74e](https://github.com/NOMORE-M/crypto-ai-trader/commit/0345f5cd140db2aab2142330e76c33828d2fe74e)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/97
- Summary: Add an opt-in Binance Spot all-symbol bookTicker REST snapshot for the configured active quote-asset universe. Persist instrument-scoped, locally timestamped observations; reject missing, duplicate, malformed or crossed quotes; reuse the current point-in-time spread feature with the existing candle-time and freshness cutoffs; schedule one bounded snapshot per base-candle interval; cap the selected universe at 1,000 by default (configurable 1–5,000); raise live observation reads to 2,000 and bound training queries/configuration at 200,000. Add regression coverage, operator documentation and explicit HDD row-growth guidance. Forward-only data collection; no historical quote backfill, feature-schema change, prediction threshold, model promotion, risk, paper execution or live-trading behaviour change. Capture remains disabled by default.

## PR #98 — perf(storage): index instrument-scoped observation reads
- Merged (UTC): 2026-12-15 22:15:14 UTC
- Merge commit: [1ad56fde35cfedce192f0112945980599a3dea5c](https://github.com/NOMORE-M/crypto-ai-trader/commit/1ad56fde35cfedce192f0112945980599a3dea5c)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/98
- Summary: Add a composite exchange/symbol/observation-time index and a partial global-observation-time index to the SQLite market observation store. These let the existing per-instrument observation query use indexed lookup paths instead of scanning the entire table as broad quote snapshots accumulate; add a query-plan regression test for instrument and global reads. Indexes are additive and do not change candle/observation rows, model features, training labels, promotion, risk, paper execution or live-trading behavior. The first startup on an older database builds the indexes and consumes extra disk/one-time initialization work proportional to current observation rows.

## PR #99 — docs: refresh current feature and model analysis
- Merged (UTC): pending
- Merge commit: pending
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/99
- Summary: Refresh the deep feature/model analysis to the 16 December implementation: surge label v4, feature schema v3, market-feature definition v8, calibration method v3 and outcome sampling v5; default 15m–24h horizons; persisted point-in-time flow/depth/quote availability; the merged early-surge and first-passage research heads; actual positive-expectancy/spread promotion gates; and the 15 December eight-horizon candidate-rejection evidence. Correct obsolete claims about 30-symbol training defaults, missing sequence-validated depth, unimplemented downside-barrier research and absent economic gates. Update long-horizon sample arithmetic for the all-discovered-instrument training default and document the safe quote/index activation and controlled challenger/ablation roadmap. Documentation only; no production code, local .env, SQLite data, model artifacts, paper execution or live-trading behaviour changes.

## PR #100 — feat(maintenance): audit quote snapshot interval coverage
- Merged (UTC): 2026-12-15 22:29:31 UTC
- Merge commit: [27b9295c54cb1cf2abafea89afafc0dcd7835308](https://github.com/NOMORE-M/crypto-ai-trader/commit/27b9295c54cb1cf2abafea89afafc0dcd7835308)
- Pull request: https://github.com/NOMORE-M/crypto-ai-trader/pull/100
- Summary: Extend the read-only SQLite coverage CLI with opt-in `--include-quote-continuity`. Group broad Spot bookTicker observations by symbol/timeframe and report row counts, valid/distinct bucket starts, duplicate interval rows, invalid/misaligned bucket rows, expected intervals between first/last observed buckets, unobserved intervals, observed interval coverage rate and age of the latest observation. The flag implies existing observation aggregation and is bounded to quote snapshot datasets; it never writes to the database. Notes explicitly distinguish unobserved snapshots from missing trades or exchange outages, exclude leading/trailing periods, and state that symbols with zero quote rows are not inventoried or used to claim configured-universe completeness. Add regression coverage with duplicates, invalid rows and an interior 5m gap; document SQLite JSON-function and read-only behavior. No market data, model, risk or execution behavior changes.


## PR #101 — feat(learning): add immediate manual training trigger
- Merged (UTC): 2026-12-16 04:31:38 UTC
- Merge commit: [0af742d84fd4981a0185a93ee1fae6562f0a2744](https://github.com/NOMORE-M/crypto-ai-trader/commit/0af742d84fd4981a0185a93ee1fae6562f0a2744)
- Pull request: [#101](https://github.com/NOMORE-M/crypto-ai-trader/pull/101)
- Summary: Add a loopback-only manual training action to the local dashboard and HTTP API. The action schedules work inside the existing application, bypasses only the retry/schedule cooldown, rejects duplicate starts, and reports the actual in-process task state separately from the persisted training summary. Existing data-quality, calibration, spread-coverage, after-cost and model-promotion safeguards remain unchanged. Add operator instructions and regression coverage; do not create a second application process or enable live execution.


## PR #102 — docs: record PR #101 merge and continuation state
- Merged (UTC): 2026-12-16 04:32:35 UTC
- Merge commit: [4f88a4933b16b5972e9c72c09800bf8610fc1f5f](https://github.com/NOMORE-M/crypto-ai-trader/commit/4f88a4933b16b5972e9c72c09800bf8610fc1f5f)
- Pull request: [#102](https://github.com/NOMORE-M/crypto-ai-trader/pull/102)
- Summary: Record PR #101's confirmed squash merge and the GitHub Actions runner-provisioning failure (jobs completed with no steps; no test result). Clarify the manual training POST endpoint in README and handover, update the current branch/merge state, and preserve the next work priority: owner-PC verification, representative point-in-time spread capture, then fresh per-horizon early-surge and first-passage evidence. No runtime, model, database, risk or execution behaviour changes.


## PR #103 — feat(maintenance): report quote coverage against instrument universe
- Merged (UTC): 2026-12-16 04:43:35 UTC
- Merge commit: [c6d09f5203b3a75a98a49e5d38aab931f20707e0](https://github.com/NOMORE-M/crypto-ai-trader/commit/c6d09f5203b3a75a98a49e5d38aab931f20707e0)
- Pull request: [#103](https://github.com/NOMORE-M/crypto-ai-trader/pull/103)
- Summary: Extend the opt-in read-only quote-continuity report to compare stored bookTicker observations with the latest locally recorded active Binance crypto Spot ticker inventory, report ticker age, expected/observed/missing instruments and a per-timeframe coverage ratio, and list symbols with no aligned quote bucket. Older databases without market_tickers use an explicitly labelled historical-candle fallback. Only instruments with at least one numeric timeframe-aligned bucket count as observed; the report explicitly does not claim bid/ask payload validity, exact rotating training-batch membership, feature-cutoff freshness or selected-signal spread coverage. Add regression tests for active/inactive latest ticker state, invalid-only quote rows, missing symbols and read-only operation; update operator guidance. No database writes, quote-capture enablement, model, risk, promotion or execution changes.


## PR #104 — docs: finalize PR 103 quote-readiness handover
- Merged (UTC): 2026-12-16 04:44:54 UTC
- Merge commit: [ea5288a1b9246e447a5a431156c4322bd366db52](https://github.com/NOMORE-M/crypto-ai-trader/commit/ea5288a1b9246e447a5a431156c4322bd366db52)
- Pull request: [#104](https://github.com/NOMORE-M/crypto-ai-trader/pull/104)
- Summary: Record PR #103's merge and update README/handover to replace the obsolete quote-capture design task with owner-PC verification and activation steps. Clarify that local inventory coverage is not exact training-batch membership or selected-signal spread evidence. Record the runner-provisioning failure without claiming quality tests passed. Documentation only; no runtime, model, database, capture, risk, promotion or execution behaviour changes.

## PR #105 — fix(runtime): treat insufficient candle history as no-trade
- Merged (UTC): 2026-12-16 13:30:01 UTC
- Merge commit: [901a5b275f7720899005270a6c94adde9a503d1a](https://github.com/NOMORE-M/crypto-ai-trader/commit/901a5b275f7720899005270a6c94adde9a503d1a)
- Pull request: [#105](https://github.com/NOMORE-M/crypto-ai-trader/pull/105)
- Summary: Treat fewer-than-required completed candles as a normal market eligibility outcome rather than a cycle runtime error. Persist an explicit `insufficient_candle_history` NO_TRADE reason for each configured horizon, and skip the ticker request for those markets. Other invalid/stale ticker, candle identity, analysis and runtime errors continue to degrade the cycle. Preserve the configured minimum-history requirement and all model calibration, spread-coverage, after-cost, promotion, paper and live-execution safeguards. Add regression coverage for the expected eligibility path. No database schema/data changes or quote-capture configuration changes.


## PR #106 — feat(dashboard): add read-only quote capture and storage health
- Merged (UTC): 2026-12-16 13:49:58 UTC
- Merge commit: [fe99cbbcd55d30537f7fa342bf8051622b0e7f82](https://github.com/NOMORE-M/crypto-ai-trader/commit/fe99cbbcd55d30537f7fa342bf8051622b0e7f82)
- Pull request: [#106](https://github.com/NOMORE-M/crypto-ai-trader/pull/106)
- Summary: Add a loopback-only read endpoint and Market Data dashboard page reporting the current process's broad Spot quote-capture state, latest in-memory batch counts, success timestamp/age, SQLite database/WAL/SHM file sizes and filesystem free space. Capture metadata is retained only in process memory and resets on restart; browser-side net file-size change is measured only while the dashboard tab remains open. The endpoint uses file metadata and filesystem statistics only, performs no database aggregation or writes, and does not change capture settings, retention, model features, training, promotion, paper execution or live-trading policy. Add endpoint and dashboard regression assertions.

## PR #107 — feat(dashboard): explain no-trade decisions and paginate history
- Merged (UTC): 2026-12-16 14:13:41 UTC
- Merge commit: [96bcd7d408398884e09201ef7e8fb7e09b79c77](https://github.com/NOMORE-M/crypto-ai-trader/commit/96bcd7d408398884e09201ef7e8fb7e09b79c77)
- Pull request: [#107](https://github.com/NOMORE-M/crypto-ai-trader/pull/107)
- Summary: Add a read-only dashboard panel backed by the existing per-horizon diagnostics endpoint, showing active/candidate/unavailable model coverage, latest-cycle NO_TRADE reason counts, directional decisions and order/skip totals so operators can distinguish model availability from lack of an eligible signal or an execution skip. Remove the implicit 50-row closed-position display cap with bounded offset/limit pagination, total-count metadata and a load-next control. Keep each history response bounded, preserve full-history realised P/L and fees, and add regression coverage for pagination and diagnostics display. No fill data or trading policy is changed; no calibration, promotion, spread/after-cost, risk or live-execution gate is relaxed.


## PR #108 — docs: refresh December 17 owner handover and local validation policy
- Merged (UTC): 2026-12-16 14:48:56 UTC
- Merge commit: [b2b6791e224d5eccba15a543decb5c9e9345f4dd](https://github.com/NOMORE-M/crypto-ai-trader/commit/b2b6791e224d5eccba15a543decb5c9e9345f4dd)
- Pull request: [#108](https://github.com/NOMORE-M/crypto-ai-trader/pull/108)
- Summary: Refresh README and next-session handover to the live 17 December main state after PRs #105–#107; record their confirmed merge timestamps and commits; distinguish empty GitHub Actions runner-provisioning failures from Python test results; make local VMware Ruff/mypy/pytest output the required code-validation evidence; confirm disposable PR branch auto-deletion; clarify that issue #94 is now an owner-PC quote/after-cost evidence task; and restate that early-surge prediction remains research-only while production continues to predict the general +5%-before-stop event. Documentation only; no Python behavior, local .env, SQLite data, model artifacts, risk, paper execution or live-trading policy changes.

## PR #109 — fix(quality): resolve VMware lint, typing and quote timestamp failures
- Merged (UTC): 2026-12-16 14:56:20 UTC
- Merge commit: [e553e9ba785e9a7566c80b2a142c6e6c5629f8d4](https://github.com/NOMORE-M/crypto-ai-trader/commit/e553e9ba785e9a7566c80b2a142c6e6c5629f8d4)
- Pull request: [#109](https://github.com/NOMORE-M/crypto-ai-trader/pull/109)
- Summary: Resolve the first owner VMware validation findings on base commit `356b058`. Canonicalise broad Spot quote receive time to the millisecond precision persisted in SQLite so the capture summary and stored observation identify the same instant; explicitly type the capture result mapping; narrow decision-diagnostic model counters before incrementing; rename quote-audit locals to preserve strict mypy types; wrap two overlong SQLite maintenance messages; and await the asynchronous market-data store close in its index test. Scope repository Ruff checks to `src tests`, preserving personal untracked root helpers. On the PR head the owner validated with Python 3.12.3: Ruff clean, mypy clean across 12 source files, and pytest **493 passed, 1 optional Binance integration test skipped**, total coverage **82%** (29.42 seconds); no un-awaited-coroutine warning appeared. Results were recorded in the PR discussion before squash merge. No model labels/features, inference routing, risk, fees, paper execution, live-trading, database schema or historical data changed.

## PR #110 — docs: establish GitHub-only repository editing workflow
- Merged (UTC): 2026-12-16 15:01:20 UTC
- Merge commit: [365fee317db45ed30b61510789cfb475158ec330](https://github.com/NOMORE-M/crypto-ai-trader/commit/365fee317db45ed30b61510789cfb475158ec330)
- Pull request: [#110](https://github.com/NOMORE-M/crypto-ai-trader/pull/110)
- Summary: Establish the project workflow that all tracked source, test, documentation and repository-configuration changes are made remotely on GitHub through disposable task branches and pull requests. Keep the owner's VMware checkout on `main`; local actions are limited to fetching/fast-forwarding `origin/main` and running requested tests. The owner is not asked to edit tracked files, check out task branches, commit, push or cherry-pick locally. When tests fail, the owner supplies the complete output and fixes are prepared on GitHub in a new PR. Local `.env`, credentials, SQLite stores, model artifacts and personal untracked files remain owner-controlled and untouched.

## PR #111 — fix(market): reject locked Spot quotes from spread evidence
- Merged (UTC): 2026-12-16 15:08:26 UTC
- Merge commit: [962fbb9c3704e778f14855cc54b84fe5584bbd4a](https://github.com/NOMORE-M/crypto-ai-trader/commit/962fbb9c3704e778f14855cc54b84fe5584bbd4a)
- Pull request: [#111](https://github.com/NOMORE-M/crypto-ai-trader/pull/111)
- Summary: Align the broad all-symbol Spot bookTicker snapshot collector and persisted quote feature provider with the existing WebSocket rule that best bid must be strictly below best ask. Locked (`bid == ask`) and crossed (`bid > ask`) books are unavailable, never valid zero-spread evidence. Add regression coverage for broad snapshot persistence and the shared point-in-time provider, including a historical locked observation. Bump market-feature definition from v8 to v9; older artifacts remain readable for audit but are ineligible for routing/promotion until retrained. No model weights, prediction thresholds, calibration/promotion gates, risk, fees, paper execution, live trading or owner-local data/configuration changes. Post-merge VMware validation passed on `main` at `d32b71bc03ad2d4334ccbf77aac06f3e7e04e750`: Python 3.12.3, Ruff clean, mypy clean (12 source files), pytest 493 passed / 1 optional integration skip, 82% total coverage.

## PR #112 — feat(maintenance): add read-only SQLite schema and index audit
- Merged (UTC): 2026-12-17 01:14:48 UTC
- Merge commit: [7fca89d6fe735e493bde2a893f0c78f878cd7aab](https://github.com/NOMORE-M/crypto-ai-trader/commit/7fca89d6fe735e493bde2a893f0c78f878cd7aab)
- Pull request: [#112](https://github.com/NOMORE-M/crypto-ai-trader/pull/112)
- Summary: Add `crypto-ai-trader-sqlite audit-schema --data-dir PATH`, a metadata-only read-only audit of the four existing SQLite stores. Verify the 18 required application tables and 14 explicitly declared operational indexes, including owning table, ordered columns, descending flags, BINARY collation, non-unique status and the exact partial-index predicate. Report missing or mismatched schema elements as JSON and return a nonzero result without creating, repairing, migrating, checkpointing or otherwise modifying a store. Add regression tests for clean audits, misordered columns, missing tables, unexpected uniqueness, non-BINARY collation, an incorrect partial predicate, and unchanged database files. No trading, model, fees, risk, paper or live-execution behaviour changes.

## PR #113 — fix(tests): order SQLite audit test imports
- Merged (UTC): 2026-12-17 01:18:10 UTC
- Merge commit: [9f2d9fc9c1a926eb76fcefff466442a4e332749e](https://github.com/NOMORE-M/crypto-ai-trader/commit/9f2d9fc9c1a926eb76fcefff466442a4e332749e)
- Pull request: [#113](https://github.com/NOMORE-M/crypto-ai-trader/pull/113)
- Summary: Reorder the private constants in the SQLite maintenance test import block to satisfy Ruff's import sorting rule. No application, database, schema, trading, paper execution or live-trading behaviour changes.

## PR #114 — feat(maintenance): add read-only market query-plan audit
- Merged (UTC): 2026-12-17 01:21:33 UTC
- Merge commit: [4d06a3e694e42f1a47984cb8449e3aae81a8573f](https://github.com/NOMORE-M/crypto-ai-trader/commit/4d06a3e694e42f1a47984cb8449e3aae81a8573f)
- Pull request: [#114](https://github.com/NOMORE-M/crypto-ai-trader/pull/114)
- Summary: Add `crypto-ai-trader-sqlite audit-query-plans --data-dir PATH` to run `EXPLAIN QUERY PLAN` for the current latest-ticker and bounded candle-range application queries. Report SQLite's selected plan details and table primary-key columns through a read-only connection; do not execute SELECT result reads, benchmark, scan market rows, change indexes, checkpoint WAL or modify database contents. Add tests proving the report is generated and database files remain unchanged. No trading, model, risk, fee, paper or live-execution behaviour changes.

## PR #115 — fix(market-data): scope latest ticker lookups by product
- Opened (UTC): 2026-12-17 05:09:27 UTC
- Merged (UTC): 2026-12-17 05:12:44 UTC
- Merge commit: [b41ddcdda543f9c012a20317ca4465d3bd38e069](https://github.com/NOMORE-M/crypto-ai-trader/commit/b41ddcdda543f9c012a20317ca4465d3bd38e069)
- Pull request: [#115](https://github.com/NOMORE-M/crypto-ai-trader/pull/115)
- Summary: Use exchange, market type, product type and symbol in latest-ticker retrieval so the returned row matches the requested instrument. Align the market ticker primary-key/index DDL and candle index DDL with the scope-aware persisted schema; update schema-audit/query-plan expectations and add a cross-product ticker regression test. Based on the owner's read-only query-plan output, which showed the ticker index used only for exchange_id and a temporary ORDER BY B-tree. No database migration, index repair, quote capture, model, paper/live or trading changes. Post-merge owner-PC validation is pending.

## PR #116 — fix(sqlite): create scoped candle index after legacy migration
- Opened (UTC): 2026-12-17 05:27:34 UTC
- Merged (UTC): 2026-12-17 05:28 UTC
- Merge commit: [fd103647f4f66fd55fdc7679d9b2ddf1d53a8001](https://github.com/NOMORE-M/crypto-ai-trader/commit/fd103647f4f66fd55fdc7679d9b2ddf1d53a8001)
- Pull request: [#116](https://github.com/NOMORE-M/crypto-ai-trader/pull/116)
- Summary: Defer creation of the scope-aware `idx_candles_range` until after `_ensure_candle_scope_columns` adds missing legacy columns. Extend the legacy migration regression test to verify the resulting index column sequence. Relax the synthetic query-plan assertion to verify all four equality predicates and no temporary ORDER BY B-tree without requiring SQLite to select one particular equivalent index. No owner database, WAL/SHM, existing index contents, training data, quote capture or trading settings are modified. Post-merge owner-PC verification is pending.


## PR #118 — fix(market-data): make quote snapshots bucket-idempotent and correct audit ages
- Opened (UTC): 2026-12-17 11:24:09 UTC
- Merged (UTC): 2026-12-17 11:25:09 UTC
- Merge commit: [a3adf1c1b4f79ac0aa668d6ca7effc6de7124572](https://github.com/NOMORE-M/crypto-ai-trader/commit/a3adf1c1b4f79ac0aa668d6ca7effc6de7124572)
- Pull request: [#118](https://github.com/NOMORE-M/crypto-ai-trader/pull/118)
- Summary: Uses a stable instrument/timeframe/bucket identity so repeated broad Spot quote captures replace the earlier observation within the same bucket. Re-anchors coverage-report timestamps and quote/ticker age fields after the read-only database queries complete, preventing observations written during a long audit from appearing future-dated. Adds regression tests for same-bucket replacement and report completion-time age calculation. Existing owner database rows are not deleted or rewritten.

## PR #120 — docs: refresh quote evidence and long-surge handover
- Merged (UTC): 2026-12-17 12:15:14 UTC
- Merge commit: [0c39bbb1de3058a46067bfc665b645ce36cfc6b2](https://github.com/NOMORE-M/crypto-ai-trader/commit/0c39bbb1de3058a46067bfc665b645ce36cfc6b2)
- Pull request: [#120](https://github.com/NOMORE-M/crypto-ai-trader/pull/120)
- Summary: Bring the README and research handover forward to PR #118/#119 and the 17 December owner VMware/quote-continuity evidence; replace stale next-session steps with the restart, idempotency, selected-signal spread and controlled early-surge/snapshot-density sequence. No runtime code, local configuration, SQLite data or trading policy changes.


## PR #122 — docs: record 17 December owner runtime and model evidence
- Merged (UTC): 2026-12-17 13:07:07 UTC
- Merge commit: [5f755db8c747931b635b58bc1222c77bff22d0e0](https://github.com/NOMORE-M/crypto-ai-trader/commit/5f755db8c747931b635b58bc1222c77bff22d0e0)
- Pull request: [#122](https://github.com/NOMORE-M/crypto-ai-trader/pull/122)
- Summary: Record the verified owner archive path and corrected coverage invocation; add the 17 December quote-continuity, live paper-runtime, reconciliation and latest eight-candidate training evidence; clarify that selected-signal spread coverage remains zero and after-cost returns unavailable; update the next evidence gates without changing runtime code, local databases, configuration, model policy or trading behaviour.


## PR #123 — docs: finalize PR #122 owner-evidence history
- Merged (UTC): 2026-12-17 13:07:38 UTC
- Merge commit: [19b6d53a58c64a4dc98cdce4b0f1487a5b514bab](https://github.com/NOMORE-M/crypto-ai-trader/commit/19b6d53a58c64a4dc98cdce4b0f1487a5b514bab)
- Pull request: [#123](https://github.com/NOMORE-M/crypto-ai-trader/pull/123)
- Summary: Replace the pending PR #122 history metadata with GitHub's confirmed merge timestamp and full merge SHA. Documentation-only; no runtime behaviour, local data, configuration or trading policy changes.


## PR #124 — docs: finalize PR #123 merge history
- Merged (UTC): 2026-12-17 13:08:24 UTC
- Merge commit: [0d5844065396b994f03849b468ee40710e61f360](https://github.com/NOMORE-M/crypto-ai-trader/commit/0d5844065396b994f03849b468ee40710e61f360)
- Pull request: [#124](https://github.com/NOMORE-M/crypto-ai-trader/pull/124)
- Summary: Record GitHub's confirmed merge timestamp and full commit SHA for the PR #123 change-history finalizer. Documentation-only; no runtime behaviour, local data, configuration or trading policy changes.


## PR #125 — docs: finalize PR #124 merge metadata
- Merged (UTC): 2026-12-17 13:08:56 UTC
- Merge commit: [6d579b1127cd1e7a3b9fbf9c9eed40aa41a2b9c6](https://github.com/NOMORE-M/crypto-ai-trader/commit/6d579b1127cd1e7a3b9fbf9c9eed40aa41a2b9c6)
- Pull request: [#125](https://github.com/NOMORE-M/crypto-ai-trader/pull/125)
- Summary: Record GitHub's confirmed merge timestamp and full merge SHA for the PR #124 change-history finalizer. Documentation-only; no runtime behaviour, local data, configuration or trading policy changes.


## PR #126 — docs: record post-restart quote capture verification
- Merged (UTC): 2026-12-17 14:22:02 UTC
- Merge commit: [e75cd641dd7ab27a9bb1eb25e4ce0a15dcd39ff6](https://github.com/NOMORE-M/crypto-ai-trader/commit/e75cd641dd7ab27a9bb1eb25e4ce0a15dcd39ff6)
- Pull request: [#126](https://github.com/NOMORE-M/crypto-ai-trader/pull/126)
- Summary: Record the owner-confirmed restart onto PR #118, clean broad quote-capture API evidence and post-restart continuity excerpt; document the expensive full-archive coverage audit and recommend the lightweight quote-capture endpoint for routine monitoring. A subsequent documentation clarification notes that the 60 duplicate rows in the pasted `tail -n 50` excerpt are per-series values, not the archive-wide sum across all 543 series. No runtime code, local configuration, SQLite data, model artifacts, tests or trading policy changed.


## PR #127 — docs: clarify per-series quote coverage evidence
- Merged (UTC): 2026-12-17 14:24:04 UTC
- Merge commit: [8b0e958b0a0921e06e2ee671b8b8d8cc8727b6eb](https://github.com/NOMORE-M/crypto-ai-trader/commit/8b0e958b0a0921e06e2ee671b8b8d8cc8727b6eb)
- Pull request: [#127](https://github.com/NOMORE-M/crypto-ai-trader/pull/127)
- Summary: Clarify that the filtered per-series continuity excerpt is not the archive-wide duplicate total; record exact saved-report paths and correct prior checkpoint wording. Documentation only; no runtime behaviour, local data, configuration or trading policy changes.


## PR #128 — docs: record archive-wide quote idempotency comparison
- Merged (UTC): 2026-12-17 14:27:43 UTC
- Merge commit: [4c82d7783c44a9e540f19fb17409a4f60ef13120](https://github.com/NOMORE-M/crypto-ai-trader/commit/4c82d7783c44a9e540f19fb17409a4f60ef13120)
- Pull request: [#128](https://github.com/NOMORE-M/crypto-ai-trader/pull/128)
- Summary: Record the saved-report comparison across all 543 quote series: archive-wide duplicate interval rows stayed at 32,532 while quote observations increased by 2,710, with no per-series duplicate increases/decreases and no new or missing series. Clarify that this is bounded post-restart evidence for PR #118, not an exhaustive concurrency/restart proof. Documentation only; no runtime code, tests, local data, configuration or trading policy changes.


## PR #130 — docs: record post-restart application health and paper reconciliation
- Merged (UTC): 2026-12-17 14:31:39 UTC
- Merge commit: [fcceebbae470bf235f7da9e0d862c7562893beb2](https://github.com/NOMORE-M/crypto-ai-trader/commit/fcceebbae470bf235f7da9e0d862c7562893beb2)
- Pull request: [#130](https://github.com/NOMORE-M/crypto-ai-trader/pull/130)
- Summary: Record the owner's post-restart health and reconciliation output: scheduler/model ready, protective-exit monitor running with zero errors, paper mode/live disabled, latest cycle completed with 400 NO_TRADE decisions and no orders, and paper ledger reconciliation consistent across 2,226 orders, 434 fills, 115 positions, 868 ledger entries and 32 protective plans. Documentation only; no runtime code, tests, local data or trading policy changes.

## PR #132 — feat(dashboard): add persistent controls for all non-secret settings
- Merged (UTC): 2026-12-17 15:27:19 UTC
- Merge commit: [a4766e901f7da01fded690c2fd9d190f41c68bde](https://github.com/NOMORE-M/crypto-ai-trader/commit/a4766e901f7da01fded690c2fd9d190f41c68bde)
- Pull request: [#132](https://github.com/NOMORE-M/crypto-ai-trader/pull/132)
- Summary: expose all 84 non-secret settings declared in `.env.example` through the loopback dashboard. Persist validated overrides in the Git-ignored `data/application_settings.json`, keep credentials and `DATABASE_URL` in `.env`, lock the paper-only mode flags, and identify every change that needs a restart. Add catalogue parity, persistence, reset, validation and safety regression tests.
- Safety: the dashboard remains loopback-only; no live order-execution path is added or enabled.
- Validation: owner VMware reported 510 passed / 1 optional public Binance integration test skipped and mypy clean; Ruff found one I001 import-order issue, corrected in PR #133. The 510-pass result predates PR #133 and is not exact-tip validation for current main.

## PR #133 — fix(tests): sort dashboard settings imports
- Merged (UTC): 2026-12-17 15:30:09 UTC
- Merge commit: [ac1afe80521479ba3c0057acdf7acfd43268bb84](https://github.com/NOMORE-M/crypto-ai-trader/commit/ac1afe80521479ba3c0057acdf7acfd43268bb84)
- Pull request: [#133](https://github.com/NOMORE-M/crypto-ai-trader/pull/133)
- Summary: sort the `dashboard_settings` imports in `tests/test_platform.py` to resolve Ruff I001 after the PR #132 owner VMware validation. No runtime behaviour or trading policy changed.
- Validation: post-#133 Ruff, strict mypy and full pytest on the exact merged main commit remain pending owner VMware execution; hosted Actions are not used as the acceptance gate.


## PR #134 — docs: correct quote validity and refresh long-surge handover
- Merged (UTC): 2026-12-17 16:09:02 UTC
- Merge commit: [9f147d16ee3bdf73318138d3a655eeb539ee53e2](https://github.com/NOMORE-M/crypto-ai-trader/commit/9f147d16ee3bdf73318138d3a655eeb539ee53e2)
- Pull request: [#134](https://github.com/NOMORE-M/crypto-ai-trader/pull/134)
- Summary: Correct README documentation to match market-feature v9's strict positive-spread rule (locked quotes are unavailable), refresh the repository/VMware validation checkpoint after PRs #132/#133, and replace superseded continuation steps with the exact next owner-PC acceptance and long-surge research sequence. Documentation only; no source code, tests, local settings, databases, model artifacts or trading behaviour changed.
- Validation: reviewed the merged source semantics, current repository/branch/PR state, PR #132/#133 merge metadata and owner-reported VMware results. No Python tests were run or required for this documentation-only change; post-#133 VMware quality checks remain pending.


## PR #136 — docs: record exact-tip VMware validation and next spread gate
- Merged (UTC): 2026-12-17 16:16:37 UTC
- Merge commit: [11ee66d869b7d952cb3ed9ad14515899568d3923](https://github.com/NOMORE-M/crypto-ai-trader/commit/11ee66d869b7d952cb3ed9ad14515899568d3923)
- Pull request: [#136](https://github.com/NOMORE-M/crypto-ai-trader/pull/136)
- Summary: Record the owner's fast-forward pull to `d67ec38858b1ca38de4ae776d5fd9a043de3968e` and exact-tip Python 3.12.3 VMware results: Ruff passed, strict mypy passed on 13 source files, and pytest reported 510 passed / 1 optional Binance integration test skipped / 0 failed with 82% total coverage. Preserve the four explicitly observed untracked files and move the handover from code validation to current runtime/model diagnostics and per-selected-signal spread coverage.
- Validation: documentation-only update grounded in the owner's pasted complete command output. No source code or tests changed. No additional VMware results are claimed.


## PR #137 — docs: finalize PR 136 merge checkpoint
- Merged (UTC): 2026-12-17 16:17:32 UTC
- Merge commit: [c59b29ed271dcd64b0b0eb3e69291c0b33db761c](https://github.com/NOMORE-M/crypto-ai-trader/commit/c59b29ed271dcd64b0b0eb3e69291c0b33db761c)
- Pull request: [#137](https://github.com/NOMORE-M/crypto-ai-trader/pull/137)
- Summary: Record the confirmed PR #136 merge metadata and distinguish the documentation-only main tip from the exact source-code commit validated on VMware.
- Validation: documentation-only consistency update; no Python tests, source code, or local owner data changed.


## PR #138 — docs: finalize PR 137 merge metadata
- Merged (UTC): 2026-12-17 16:18:20 UTC
- Merge commit: [b596e9a3cd1bdd68c38ae89d8780167aa23a5310](https://github.com/NOMORE-M/crypto-ai-trader/commit/b596e9a3cd1bdd68c38ae89d8780167aa23a5310)
- Pull request: [#138](https://github.com/NOMORE-M/crypto-ai-trader/pull/138)
- Summary: Record the confirmed PR #137 merge metadata and refresh the current main SHA in README and handover.
- Validation: documentation-only consistency update; no Python tests, source code, or local owner data changed.


## PR #139 — docs: anchor repository snapshot to verified code commit
- Merged (UTC): 2026-12-17 16:19:00 UTC
- Merge commit: [db6f1dd9c53c16b12de95a3505d69b0ba1e6c5f5](https://github.com/NOMORE-M/crypto-ai-trader/commit/db6f1dd9c53c16b12de95a3505d69b0ba1e6c5f5)
- Pull request: [#139](https://github.com/NOMORE-M/crypto-ai-trader/pull/139)
- Summary: Distinguish the last VMware-validated code-bearing commit from later documentation-only merges, finalize PR #138's merge metadata, and avoid presenting a docs-only main SHA as a new tested code commit.
- Validation: documentation-only update; no code/tests/local data changed.


## PR #140 — docs: finalize PR 139 merge metadata
- Merged (UTC): 2026-12-17 16:19:34 UTC
- Merge commit: [c700610d8a9da18bd6355b756c75f0b71828fc86](https://github.com/NOMORE-M/crypto-ai-trader/commit/c700610d8a9da18bd6355b756c75f0b71828fc86)
- Pull request: [#140](https://github.com/NOMORE-M/crypto-ai-trader/pull/140)
- Summary: Record the confirmed PR #139 merge timestamp and SHA. Documentation only; no source code, tests, local data or runtime settings changed.

## PR #141 — docs: record 18 December runtime and model acceptance evidence
- Merged (UTC): 2026-12-17 20:32:50 UTC
- Merge commit: [b89c0d809ad3070015b41db9535f09974b02aa2b](https://github.com/NOMORE-M/crypto-ai-trader/commit/b89c0d809ad3070015b41db9535f09974b02aa2b)
- Pull request: [#141](https://github.com/NOMORE-M/crypto-ai-trader/pull/141)
- Summary: Record the latest owner-supplied health, quote-capture, reconciliation and training payloads; add the per-horizon held-out spread/gross-return assessment; preserve the no-promotion/multiplier-1 decision; and reprioritise read-only held-out spread-coverage diagnostics. Documentation only; no source code, tests, runtime settings, owner data or trading policy changed.
- Validation: documentation-only consistency update; Python tests not required.



## PR #142 — docs: finalize PR 141 merge metadata
- Merged (UTC): 2026-12-17 20:33:37 UTC
- Merge commit: [4653c23b39210fd62a794be254fc9cb39fb89d9e](https://github.com/NOMORE-M/crypto-ai-trader/commit/4653c23b39210fd62a794be254fc9cb39fb89d9e)
- Pull request: [#142](https://github.com/NOMORE-M/crypto-ai-trader/pull/142)
- Summary: Finalize PR #141's merge metadata in the change history and keep the documentation checkpoint aligned with the latest runtime/model evidence. Documentation only; no source code or tests changed.


## PR #143 — feat(learning): expose held-out spread coverage
- Merged (UTC): 2026-12-18 01:59:54 UTC
- Merge commit: [eed7acd05761f2a07f6238df7fb5ea8409c20c1](https://github.com/NOMORE-M/crypto-ai-trader/commit/eed7acd05761f2a07f6238df7fb5ea8409c20c1)
- Pull request: [#143](https://github.com/NOMORE-M/crypto-ai-trader/pull/143)
- Summary: Add held-out diagnostic count/coverage for finite strictly positive point-in-time spreads across every evaluation row, separately from selected strategy signals. Serialize the all-row metrics in linear/external candidate registry records, feature-ablation results and `/api/models`. Preserve the market-feature v9 locked/crossed-quote semantics and the existing fail-closed after-cost requirement for complete selected-signal spread coverage. No model inputs, quote cutoff/age/identity rules, promotion thresholds, risk settings or trading mode changed.
- Validation: owner VMware, Python 3.12.3, detached worktree with exact head SHA `d40d3f0e84022430d5ce94d23e016817744bfe1a` asserted before execution. Ruff passed; strict mypy passed on 13 source files; pytest **511 passed, 1 skipped, 0 failed in 32.74s**, 82% total coverage (512 collected). The skip was the optional read-only Binance public integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. No hosted Actions were used.

## PR #144 — docs: record PR 143 VMware validation and next evidence gate
- Status: pending merge metadata.
- Pull request: [#144](https://github.com/NOMORE-M/crypto-ai-trader/pull/144)
- Summary: Update the current README and next-session handover with PR #143's verified code head, owner VMware results, merge commit and the next multiplier-1 evidence step; finalize PR #143's change-history entry. Documentation only; no application code, tests, local databases, credentials, owner settings or trading policy changes.
- Validation: content and cross-document consistency review; no Python tests required.

## PR #145 — fix(learning): register spread provider for broad quote snapshots
- Merged (UTC): 2026-12-18 05:27:25 UTC
- Merge commit: [82669880d46d89948ccad2508a96a93956679bf3](https://github.com/NOMORE-M/crypto-ai-trader/commit/82669880d46d89948ccad2508a96a93956679bf3)
- Pull request: [#145](https://github.com/NOMORE-M/crypto-ai-trader/pull/145)
- Summary: Register `SpotMicrostructureFeatureProvider` when either watchlist microstructure capture or broad Spot quote-snapshot capture is enabled, allowing snapshot-only configurations to expose stored best-bid/ask observations as point-in-time spread features. Add runtime-factory regression coverage for all four capture-flag combinations. Preserve strict identity, timestamp, freshness and positive-spread rules, training splits, promotion gates and paper-only safety.
- Validation: owner VMware, Python 3.12.3, exact source-bearing PR head `7370ea25bea8f80be8b776871be21f6f9f476c8a`; `ruff check src tests` passed; strict mypy passed with no issues in 13 source files; pytest **515 passed, 1 skipped, 0 failed in 32.32s**, 82% total coverage (516 collected). The skip is optional read-only Binance integration test `tests/test_market_intelligence.py:2849`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. Later branch commits updated only README, handover and history. No hosted Actions used. No owner-local settings, credentials, SQLite stores or data were changed.

## PR #146 — docs: finalize PR 145 merge and owner validation
- Status: pending merge metadata.
- Pull request: [#146](https://github.com/NOMORE-M/crypto-ai-trader/pull/146)
- Summary: Record PR #145's VMware validation and merge SHA/timestamp; update README and handover with the merged provider-wiring fix and next owner-side runtime verification step. Documentation only; no application code, tests, local databases, credentials, owner settings or trading policy changes.
- Validation: documentation consistency review against PR #145's merge metadata and owner-supplied test output; Python checks not required.

## PR #147 — fix(market-data): reduce routine quote snapshot log noise
- Status: pending owner VMware validation.
- Pull request: [#147](https://github.com/NOMORE-M/crypto-ai-trader/pull/147)
- Summary: Move fully successful broad Spot quote snapshot summaries from INFO to DEBUG, while retaining WARNING-level summaries when missing symbols, invalid quotes or duplicate symbols are detected. Capture cadence, request behaviour, idempotent persistence and stored observations are unchanged; this reduces routine console noise only.
- Validation: owner VMware checks against the exact PR head are pending. Hosted GitHub Actions are not used as the acceptance gate.

## PR #147 — fix(market-data): reduce routine quote snapshot log noise
- Status: pending merge metadata.
- Pull request: [#147](https://github.com/NOMORE-M/crypto-ai-trader/pull/147)
- Summary: Move fully successful broad Spot quote snapshot summaries from INFO to DEBUG, while retaining WARNING-level summaries when missing symbols, invalid quotes or duplicate symbols are detected. Capture cadence, request behaviour, idempotent persistence and stored observations are unchanged; this reduces routine console noise only.
- Owner VMware validation — exact source-bearing PR head: `033b1b4bc015c9d8e8319e126dc3741bf906ee00`, Python 3.12.3. Ruff: **All checks passed!**; strict mypy: **Success: no issues found in 13 source files**; pytest: **516 passed, 1 skipped, 0 failed in 32.05s**, **82% total coverage** (517 collected). The skip is the optional read-only Binance public integration test, gated by `BINANCE_PUBLIC_INTEGRATION=1`. The later change-history update is documentation-only and was not part of that exact source-bearing test commit. No hosted GitHub Actions used.


## PR #149 — fix(learning): guard feature and outcome windows across corporate actions
- Opened: 2026-12-18 (GitHub issue #149)
- Status: open; implementation not started.
- Summary: Require point-in-time corporate-action event provenance and complete-coverage semantics; fail closed for outcome windows crossing confirmed action boundaries and feature lookbacks containing pre-action candles. Track stable instrument identity, effective UTC boundaries, official source provenance, compatibility fingerprints, diagnostics and forward/reverse split tests. Do not hardcode the currently observed CYPHB, SNDKB or SNXXB events, infer split ratios from OHLC jumps, rewrite candles or alter promotion/trading policy.
- Sequencing: complete and validate PR #148 separately. Do not run a new owner-data training job until the feature and outcome guards are implemented, merged and validated on VMware.

## PR #148 — exact-head validation checkpoint — 19 December 2026
- Status: open draft; owner VMware validation pending.
- Current branch head: `f5155487bdc55fe5b01f227b76e8107ff0ee2ee9`; nine commits ahead of main, zero behind at audit time.
- Source/test-bearing commit: `d7c9f92fea72195361a952e9499d3c467f90e1b5`. The later commits in the PR update documentation.
- Scope: cap only the linear return-regression batch-gradient learning rate using a conservative feature-dimension/L2 trace bound; retain configured learning rate as an upper bound. Direction/surge classifiers, labels, split policy, calibration, promotion gates, risk and paper/live routing remain unchanged.
- Validation: not yet reported for the exact PR head. Do not mark passed or merge until owner VMware reports Ruff, strict mypy and full pytest against the exact head SHA. Hosted Actions are not the acceptance gate.


## PR #150 — docs: continue model accuracy and corporate-action handover
- Merged (UTC): 2026-12-18 (GitHub-confirmed merge; timestamp retained by GitHub PR metadata).
- Merge commit: [b7337729924c67ca0cbf7ccd2ee622bfc306013d](https://github.com/NOMORE-M/crypto-ai-trader/commit/b7337729924c67ca0cbf7ccd2ee622bfc306013d)
- Pull request: [#150](https://github.com/NOMORE-M/crypto-ai-trader/pull/150)
- Summary: Refresh the README and next-session handover with the current PR #148 exact-head VMware validation requirement, long-surge accuracy acceptance criteria, the newly tracked corporate-action feature/outcome boundary issue #149, remote-only GitHub workflow, disposable task-branch policy and paper-only safety boundary. Documentation only; no application code, tests, owner-local data, SQLite stores, credentials, model artifacts or runtime settings changed.
- Validation: documentation/link/content review against GitHub metadata and source inspection. No Python tests required or claimed.


## PR #151 — docs: finalize PR 150 merge checkpoint
- Merged (UTC): 2026-12-18 (GitHub-confirmed merge; timestamp retained by GitHub PR metadata).
- Merge commit: [aea82e1f17c0c25dc93258478b0ea91903fe3034](https://github.com/NOMORE-M/crypto-ai-trader/commit/aea82e1f17c0c25dc93258478b0ea91903fe3034)
- Pull request: [#151](https://github.com/NOMORE-M/crypto-ai-trader/pull/151)
- Summary: Finalize PR #150's merge metadata and refresh the README/handover with the confirmed main checkpoint and post-merge disposable-branch inventory. Documentation only; no application code, tests, owner-local data or runtime settings changed.
- Validation: documentation consistency review against GitHub's merge response and branch inventory. No Python tests required or claimed.


## PR #148 — fix(learning): stabilise high-dimensional return regression
- Merged (UTC): 2026-12-18 13:51:30 UTC
- Merge commit: [8bbca8e5d54fc22beea941f40497067a7420fcb1](https://github.com/NOMORE-M/crypto-ai-trader/commit/8bbca8e5d54fc22beea941f40497067a7420fcb1)
- Pull request: [#148](https://github.com/NOMORE-M/crypto-ai-trader/pull/148)
- Tested source/test head: `f5155487bdc55fe5b01f227b76e8107ff0ee2ee9`; source/test-bearing commit: `d7c9f92fea72195361a952e9499d3c467f90e1b5`.
- Summary: Cap only the linear return-regression batch-gradient learning rate with a conservative feature-dimension/L2 trace bound. Retain configured learning rate as an upper bound. Add deterministic 194-column duplicate-feature regression coverage. Direction/surge classifiers, labels, partitions, calibration, promotion gates, risk limits and paper/live routing remain unchanged. This is a numerical-stability correction, not a predictive-accuracy or profitability result.
- Owner VMware validation: Python 3.12.3; exact source/test head asserted before execution. Ruff: **All checks passed**; strict mypy: **Success, no issues in 13 source files**; pytest: **517 passed, 1 skipped, 0 failed** (518 collected), **82% total coverage**, 46.82 seconds. The optional skip is the read-only Binance public integration test at `tests/test_market_intelligence.py:2909`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. No hosted Actions used.
- Main-branch reconciliation: documentation merges made main three commits ahead of the tested task branch while VMware validation was running. The branch was integrated with current main as a merge parent. The tested `learning_application.py` and `test_learning_application.py` contents were carried forward unchanged; README, handover and change history were reconciled. The resulting PR head was merged successfully.
- Workspace: GitHub confirmed `delete_branch_on_merge=true`; the disposable PR #148 branch was automatically deleted after merge.


## PR #153 — docs: finalize PR 148 VMware validation and merge
- Merged (UTC): 2026-12-18 (GitHub-confirmed merge; timestamp retained by GitHub PR metadata).
- Merge commit: [333898a3415a139e9ea0f06846299e5651f59544](https://github.com/NOMORE-M/crypto-ai-trader/commit/333898a3415a139e9ea0f06846299e5651f59544)
- Pull request: [#153](https://github.com/NOMORE-M/crypto-ai-trader/pull/153)
- Summary: Record the exact VMware validation results and confirmed merge SHA for PR #148, update the next-session priority to corporate-action feature/outcome safeguards, and confirm automatic deletion of the task branch. Documentation only; no application code, tests, local owner data, SQLite stores, model artifacts or runtime settings changed.
- Validation: documentation review against owner-supplied exact-head VMware output, PR #148 metadata and GitHub merge/branch state. No Python tests required or claimed.


## PR #154 — docs: finalize PR 153 merge checkpoint
- Merged (UTC): 2026-12-18T13:52:56Z
- Merge commit: [91a76e4084638fdb228e37e7c0bad41c685d6415](https://github.com/NOMORE-M/crypto-ai-trader/commit/91a76e4084638fdb228e37e7c0bad41c685d6415)
- Pull request: [#154](https://github.com/NOMORE-M/crypto-ai-trader/pull/154)
- Summary: Finalize PR #153's merge metadata and keep the README/handover aligned with the confirmed validation and main-branch state. Documentation only; no source code, tests, local data or runtime settings changed.
- Validation: documentation consistency review against GitHub merge response and branch inventory. No Python tests required or claimed.


## PR #155 — docs: finalize PR 154 merge checkpoint
- Merged (UTC): 2026-12-18 (GitHub-confirmed merge; timestamp available in PR metadata).
- Merge commit: [e8542c631b4447f3aceab6046c2ce3dcf4cb964b](https://github.com/NOMORE-M/crypto-ai-trader/commit/e8542c631b4447f3aceab6046c2ce3dcf4cb964b)
- Pull request: [#155](https://github.com/NOMORE-M/crypto-ai-trader/pull/155)
- Summary: Finalize PR #154's merge metadata and confirm PR #148's merged/validated status and the corporate-action follow-up as the next code task. Documentation only; no application code, tests, local data, SQLite stores or runtime settings changed.
- Validation: documentation consistency review against GitHub merge response and branch inventory. No Python tests required or claimed.


## PR #157 — fix(learning): guard feature and outcome windows across corporate actions
- Merged (UTC): 2026-12-18 15:26:51 UTC
- Merge commit: [9843a2f070336a14dc2719ee4cc0e82078d0b1f8](https://github.com/NOMORE-M/crypto-ai-trader/commit/9843a2f070336a14dc2719ee4cc0e82078d0b1f8)
- Pull request: [#157](https://github.com/NOMORE-M/crypto-ai-trader/pull/157)
- Issue: [#149](https://github.com/NOMORE-M/crypto-ai-trader/issues/149)
- Tested PR head: `7b84aa39fc857fa777dc7440058258df002b79b5` (the second parent of the merge commit).
- Summary: Add a versioned corporate-action event/coverage catalogue with stable exchange/market/product/symbol identity, explicit UTC effective boundaries, official-source provenance and freshness checks. Fail closed on missing/incomplete/stale/unverified coverage and on feature-lookback or forward-outcome windows crossing verified action boundaries. Apply the same catalogue to live feature lookbacks and emit per-horizon `NO_TRADE` when live inputs are ineligible. Persist exclusion diagnostics by stage/instrument/horizon/reason and catalogue provenance in training and model-registry reports. Bump surge-label compatibility to v5 and market-feature definition to v10.
- Scope safety: no price-basis factor is applied to OHLC, no candle or SQLite row is modified, no OHLC jump inference is used, and no order execution, threshold change, calibration relaxation or promotion-gate change is made.
- Owner VMware validation (Python 3.12.3; exact tested head asserted): Ruff **passed**; strict mypy **passed, no issues in 14 source files**; pytest **549 passed, 1 skipped, 0 failed** (550 collected) in 45.11 seconds; **82% total coverage**. The skip is the optional read-only Binance integration test at `tests/test_market_intelligence.py:3018`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. No hosted Actions were used as the acceptance gate.
- Validation corrections before the final pass: configured pytest `pythonpath = ["src"]` so detached worktrees import their own source tree; corrected the market feature-version test expectation to v10; aligned the partial-active-model fixture to use the application’s catalogue-aware surge-label fingerprint; and registered `APP_CORPORATE_ACTION_CATALOGUE_PATH` in the dashboard settings catalogue. The final complete test run above includes these corrections.
- Operator caveat: the committed catalogue example is deliberately empty. The current catalogue is manually curated, not an automated universe-wide Binance corporate-action feed. Account-specific asset history is not complete universe-wide coverage. Review official sources and curate the owner-local catalogue before any future owner-data training; leave uncertain ranges incomplete.
- Workspace: GitHub confirmed `delete_branch_on_merge=true`; branch `fix/corporate-action-window-guards-20261219` was absent after merge and was automatically deleted. No owner-local data, SQLite stores, credentials, candles or model artifacts were changed; no owner-data training or promotion was performed.



## PR #159 — docs: refresh current-main long-surge continuation and owner handover
- Merged (UTC): 2026-12-18 16:08:24 UTC
- Merge commit: [9bcc9c628b040d51cb72bf710357f818ec2a98ca](https://github.com/NOMORE-M/crypto-ai-trader/commit/9bcc9c628b040d51cb72bf710357f818ec2a98ca)
- Pull request: [#159](https://github.com/NOMORE-M/crypto-ai-trader/pull/159)
- Summary: Reconcile README, deep feature/model analysis and next-session handover to current main after PR #157/#158. Correct current compatibility versions to surge-label policy v5 and market-feature definition v10; distinguish the pre-provider/pre-corporate-action owner-data runs from future post-fix evaluation; document the owner-local corporate-action catalogue prerequisite, exact VMware validation result, strict point-in-time quote eligibility, long-surge entry-quality research metrics, the remaining spread-evidence gate and GitHub-only disposable-branch workflow.
- Validation: documentation/link/content review against current GitHub source, merged PR metadata, issue #94 and the recorded owner VMware test output. Documentation-only; no Python tests required or claimed. No source code, tests, owner-local data, SQLite stores, credentials, runtime settings or model artifacts changed.


## PR #160 — docs: record PR 159 merge and refresh main checkpoint
- Merged (UTC): 2026-12-18 16:09:40 UTC
- Merge commit: [9ef14a7608227634a3c4ddf43eda23fed619438f](https://github.com/NOMORE-M/crypto-ai-trader/commit/9ef14a7608227634a3c4ddf43eda23fed619438f)
- Pull request: [#160](https://github.com/NOMORE-M/crypto-ai-trader/pull/160)
- Summary: Record PR #159's exact merge timestamp and SHA, update the README and next-session handover to identify PR #159 as the latest continuation update, and distinguish it from the latest source-bearing code integration PR #157. Documentation only; no runtime code, tests, owner-local data, databases, credentials, model artifacts or trading policy changed.
- Validation: documentation consistency review against GitHub PR #159 merge metadata, current branch inventory, current main commit search and owner VMware records. No Python behaviour tests required or claimed.


## PR #161 — docs: finalize PR 160 merge metadata
- Merged (UTC): 2026-12-18 16:10:25 UTC
- Merge commit: [02d0b9165b397b9a6a96634b1dff6a41225747f3](https://github.com/NOMORE-M/crypto-ai-trader/commit/02d0b9165b397b9a6a96634b1dff6a41225747f3)
- Pull request: [#161](https://github.com/NOMORE-M/crypto-ai-trader/pull/161)
- Summary: Record PR #160's confirmed merge timestamp and commit SHA in the change history. Documentation only; no application source, tests, README content, owner-local data, databases, credentials, model artifacts or trading policy changed.
- Validation: consistency review against GitHub PR #160 merge metadata. No Python tests required or claimed.


## PR #162 — feat(learning): add held-out surge average precision
- Status: merged 19 December 2026 at 00:00:09 UTC (11:00:09 Sydney) as `cfd5857ec7c3430a3500754056e416164c259c6c`; disposable branch auto-deleted.
- Pull request: [#162](https://github.com/NOMORE-M/crypto-ai-trader/pull/162)
- Summary: Add a shared tie-safe average-precision calculation for production surge evaluation, early-surge research and first-passage/terminal-direction comparisons. Expose `surge_average_precision` in candidate and external-model registry metrics, `/api/models` output and fixed-split feature ablation; return unavailable for one-class held-out partitions. Increment only candidate-evaluation version 2 to 3; because it is part of the training fingerprint, a fresh scheduled candidate-generation/evaluation cycle becomes due after the owner verifies the corporate-action catalogue and runtime prerequisites. Do not change model weights, features, labels, calibration, splits, sampling, surge threshold, economic/promotion gates or paper/live execution.
- Validation: regression tests cover perfect ranking, tied-score grouping, reversed ranking with a negative-only upper score bucket, and one-class test support. Exact tested source head: `faa89931522eb573aace17f4cda2e3757df76ca8`. Python 3.12.3; Ruff passed; strict mypy passed with no issues in 14 source files; pytest 549 passed, 1 skipped, 0 failed; 82% total coverage. The one skipped test is the optional read-only Binance integration test, gated by BINANCE_PUBLIC_INTEGRATION=1. No hosted Actions were used as an acceptance gate.


## PR #164 — test(learning): prove mixed-score tie order invariance
- Status: merged 19 December 2026 at 03:08:37 UTC (14:08:37 Sydney) as `4dcd2f5093f40055c71e01aa6fe9da8178832cf9`; disposable test branch auto-deleted.
- Pull request: [#164](https://github.com/NOMORE-M/crypto-ai-trader/pull/164)
- Summary: Extend held-out surge average-precision regression coverage to test a mixed positive/negative tie group alongside surrounding score buckets. Reversing the input order within the tie must preserve grouped AP at 5/6. Add explicit all-negative one-class coverage (the all-positive case is already tested). Test-only; no production code, training fingerprint, model artifact, model threshold, promotion gate or paper/live setting changes.
- Validation: exact tested source head `e5b0d99fcedebc783cf51719994c1e196b818e37`. Python 3.12.3; Ruff passed; strict mypy passed with no issues in 14 source files; pytest **549 passed, 1 skipped, 0 failed**, 82% total coverage. The one skip is the optional read-only Binance integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. The final run verified that reordering a mixed positive/negative tied-score bucket preserves AP exactly, while the AP expectation is compared to 5/6 with a tight Decimal tolerance. No hosted Actions were used as the acceptance gate.


## PR — docs: refresh 20 December long-surge continuation and owner handover
- Status: documentation update prepared on disposable branch `docs/refresh-long-surge-handover-20261220`; current main base is `18e51544f2abad36d83c69209e1b000a521b80ed`.
- Summary: reconcile the README with merged PR #166 and the exact current main SHA; record the owner-supplied `/api/training` status without conflating the persisted `candidate_rejected` result with the live disabled-training flag; document the local training safety override and corporate-action catalogue prerequisite; expand the low-entry/early-surge evaluation framework to distinguish event ranking, timing, executable entry path, after-cost economics and robustness. No application source, tests, model artifacts, owner-local settings, databases, credentials or trading controls are changed.
- Validation: GitHub content re-read on the task branch; README checkpoint and merge SHA, handover runtime interpretation, and deep-analysis addendum verified. Documentation-only; no Python behavior tests are required or claimed. VMware remains authoritative for the full code/test suite after the owner pulls the merged main.
- Workflow: one disposable branch, one PR to main; `delete_branch_on_merge=true`. Merge only after reviewing the exact diff and ensuring no stale base conflict. 


## Owner VMware validation checkpoint — 20 December 2026 (Sydney)
- Checkout: the immediately preceding owner terminal transcript confirmed `4a246e01327e1a2b3c6372fc763224142f3f1264` as local `HEAD`; the subsequent supplied test output followed with no intervening pull shown. The test-log excerpt itself does not repeat the SHA assertion, so this attribution retains that evidence qualification.
- Environment: Python 3.12.3, Linux VMware virtual machine.
- Ruff: `ruff check src tests` — **All checks passed!**
- Strict typing: `mypy` — **Success: no issues found in 14 source files**.
- Full suite: `pytest --cov=crypto_trader --cov-report=term-missing` — **555 collected; 554 passed, 1 skipped, 0 failed in 46.96s**.
- Coverage: **82% total** (11,062 statements; 1,955 missed).
- Skip: `tests/test_market_intelligence.py:3018`, the optional read-only Binance integration test requiring `BINANCE_PUBLIC_INTEGRATION=1`.
- Acceptance: owner VMware is authoritative. GitHub-hosted Actions are not the project's acceptance gate. No training run or model promotion is evidenced by this check output; training remains disabled pending a verified owner-local corporate-action catalogue.
- Scope: verification only. No source, tests, runtime settings, owner-local files, SQLite stores, market data, or model artifacts were changed by the test run.


## PR — fix(learning): identify stale persisted training summaries
- Status: merged to `main` as squash commit `35557b04b50dd4ad65d4f51e6ddfad1dfe3ff291`; PR [#169](https://github.com/NOMORE-M/crypto-ai-trader/pull/169) closed as merged on 20 December 2026 at 01:37:25 Sydney time (19 December 2026 14:37:25 UTC). The tested PR head was `033b663e047da29d32fc067e8084d6437d97a690`; the source/test-bearing commit was `7e510ce45534635cbf6b2dd4ef71c572e81f0b4a`. GitHub automatically deleted the disposable PR branch.
- Summary: add a read-only compatibility diagnostic to `GET /api/training` and display a warning in the Learning pipeline card for outdated/unverified summaries. It compares persisted surge-label, feature-schema, market-feature, calibration, outcome-sampling and candidate-evaluation versions with active code, and requires corporate-action provenance/exclusion payloads before calling a summary current. No training is started and no summary or model artifact is rewritten.
- Regression tests: cover an older v4/v9/v2 summary, a current-version summary with provenance, a summary missing required fields, and the no-summary API response. The compatibility label is schema-only; it does not certify catalogue completeness, promotion, predictive accuracy or profitability.
- Exact-head owner VMware validation: Python 3.12.3; `ruff check src tests` — **All checks passed!**; strict `mypy` — **Success: no issues found in 14 source files**; full `pytest --cov=crypto_trader --cov-report=term-missing` — **558 collected, 557 passed, 1 skipped, 0 failed in 38.69s**; **82% total coverage** (11,085 statements; 1,955 missed). The single skip is the optional read-only Binance integration test at `tests/test_market_intelligence.py:3018`, requiring `BINANCE_PUBLIC_INTEGRATION=1`. No hosted Actions were used as the acceptance gate.
- Safety: no promotion thresholds, calibration, model inputs, labels, splits, database schema, owner-local data, runtime settings or trading behavior are changed. The owner-local corporate-action catalogue is still unverified/absent; training remains disabled, paper mode remains mandatory, and the post-pull API smoke check subsequently passed on primary checkout `57d4df1ec849f5ff10dd189910eb991fedd5e162`; visual browser confirmation of the Learning-card warning remains unreported.

## Owner VMware post-merge API smoke test — 20 December 2026 (Sydney)
- Checkout: primary `~/GitHubTraderBot` fast-forwarded successfully from `2c71c5fe265e7956dfe161f50b2654c580a09ec8` to `57d4df1ec849f5ff10dd189910eb991fedd5e162` (PR #170 documentation merge). `git status --short` before and after showed the same four untracked owner files: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py`, and `src/crypto_trader/trading_execution.py.backup`. No cleanup or destructive Git operation was performed.
- Read-only `GET /api/training` returned `summary_compatibility.status=outdated`, `compatible=false` for persisted summary `43a04657a8af49eead2d640df9e2ab9d`. Expected versions were surge-label 5, feature schema 3, market-feature definition 10, calibration 3, outcome sampling 5, candidate evaluation 3. Stored versions were 4, 3, 9, 3, 5, 2 respectively. Exact mismatches: surge-label 4 vs 5; market-feature 9 vs 10; candidate-evaluation 2 vs 3. No version fields were missing. Corporate-action provenance and exclusion-diagnostics fields were both unavailable; reported reasons matched those differences and missing payloads.
- Runtime flags: `training_enabled=false`, `runtime_task_running=false`, `scheduler_running=true`. The response proves the updated API handler is serving and the persisted record is classified as outdated. The supplied transcript does not prove whether the application process was explicitly restarted or hot-reloaded after the pull; do not claim a restart. Visual confirmation of the Learning pipeline warning in the browser remains pending.
- This is a read-only runtime check. No training, model promotion, settings change, persisted-summary rewrite, SQLite modification or trading action was performed. Keep manual/scheduled training disabled until the owner-local corporate-action catalogue is verifiably complete; paper mode and live-trading-disabled controls remain mandatory.

## PR #172 — feat(learning): expose paper candidate fallback rejection diagnostics
- Merged (UTC): 2026-12-19 15:35:41 UTC
- Merge commit: [aa86122](https://github.com/NOMORE-M/crypto-ai-trader/commit/aa861222465e0eccc10ee4712193533398e21e45)
- Pull request: [#172](https://github.com/NOMORE-M/crypto-ai-trader/pull/172)
- Summary: extend read-only `GET /api/decision-diagnostics` with per-horizon paper-candidate fallback diagnostics. The response counts all candidate records, reports how many satisfy the existing fallback gates, aggregates rejection reason codes, and samples the three newest candidates with their reasons. No candidate status, artifact, promotion or training state is mutated.
- Rationale: owner diagnostics showed 296 registry records but zero active/eligible horizons. Current `horizon_diagnostics` reported only `unavailable`; it did not explain whether candidates were rejected for calibration support, version/fingerprint mismatch, held-out sample/instrument support, Brier skill or interval coverage. The new view reuses the exact `_paper_candidate_fallback_rejection_reasons` function and the same default policy; it does not change any eligibility gate.
- Safety: the fallback continues to omit only spread-coverage and after-cost-return requirements for paper-only inference; production promotion still requires full selected-signal spread and positive net-return evidence. No corporate-action check is bypassed. Current owner cycle reasons `corporate_action_window_unavailable:coverage_missing` remain fail-closed. Training stays disabled, paper mode remains mandatory, and live trading remains disabled.
- VMware validation (exact PR head `5045658768e0eadffb0e9a1b076db3b997376355`, Python 3.12.3): Ruff **All checks passed**; strict mypy **Success: no issues found in 14 source files**; pytest **560 collected, 559 passed, 1 skipped, 0 failed in 39.23s**; **82% total coverage** (11,126 statements; 1,959 missed). The skip is optional read-only Binance integration at `tests/test_market_intelligence.py:3018`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. The tested head was then squash-merged as `aa861222465e0eccc10ee4712193533398e21e45`.

## PR #173 — docs: record post-PR #172 owner runtime evidence
- Merged (UTC): 2026-12-19 15:50:13 UTC
- Merge commit: [0d6ed35](https://github.com/NOMORE-M/crypto-ai-trader/commit/0d6ed358eae86637107c54e22423e69235138985)
- Pull request: [#173](https://github.com/NOMORE-M/crypto-ai-trader/pull/173)
- Summary: update README, next-session handover and model deep analysis with the owner's first post-PR #172 runtime response. Record that training remains disabled, the app is paper-only/live-disabled, quote capture is healthy, and the new endpoint rejected all 223 candidate-status records across eight horizons.
- Findings: every one of the 223 candidate records fails the current upward-only label, market-feature definition, label fingerprint and calibration compatibility checks; all also fail minimum held-out strategy signal count. Additional overlapping rejection categories are documented, including old calibration method, Brier skill, feature schema, outcome sampling and evidence support.
- Independent gate: all 400 latest decisions remain NO_TRADE with `corporate_action_window_unavailable:coverage_missing` (50 per horizon). The catalogue is still a hard fail-closed prerequisite. No threshold, model status, training setting, SQLite or runtime behavior is changed.
- Validation: document/link/content review only; no Python tests were applicable to this documentation-only update.

## PR #175 — docs: document Binance corporate-action source boundaries
- Merged (UTC): 2026-12-19 15:55:30 UTC
- Merge commit: [3489ce4](https://github.com/NOMORE-M/crypto-ai-trader/commit/3489ce4b180142526bd5a4e368352c59a0c535ae)
- Pull request: [#175](https://github.com/NOMORE-M/crypto-ai-trader/pull/175)
- Summary: extend the corporate-action catalogue guide with a source audit covering Binance Spot delisting/swap/redenomination announcements, current exchange metadata, account-scoped USER_DATA history and the narrow bStocks/ERC-8056 on-chain multiplier event path. Add corresponding current findings to the README, feature/model analysis and next-session handover.
- Findings: official Binance support documentation identifies announcements for named token/pair removals and token swaps/rebranding/redenomination but does not establish an exhaustive no-event ledger. BNB Chain ERC-8056 documents `UIMultiplierUpdated` with a distinct `effectiveAtTimestamp`, useful only for mapped compliant token contracts and that specific multiplier channel. The source review did not find a supported public universe-wide historical no-event feed for the 542-instrument crypto Spot universe.
- Safety: no `complete=true` assertions or catalogue rows were created. The owner-local catalogue, SQLite stores, model artifacts and settings were untouched. Training remains disabled; paper mode and live-disabled controls remain mandatory.
- Validation: documentation/link/source-claim review only; no Python tests were applicable.

## PR #177 — feat(sqlite): add read-only training corporate-action scope inventory
- Merged (UTC): 2026-12-19 20:32:24 UTC
- Merge commit: [3aabb71](https://github.com/NOMORE-M/crypto-ai-trader/commit/3aabb719a1908712118762c14a9db28aec6bda5e)
- Pull request: [#177](https://github.com/NOMORE-M/crypto-ai-trader/pull/177)
- Summary: add the opt-in `coverage --include-training-window-scope` report, which inventories completed archived Binance crypto Spot candles in the rolling scheduled-training history and emits conservative per-market corporate-action source-review envelopes. The SQLite connection is opened with `mode=ro` and `PRAGMA query_only=ON`; the report neither builds catalogue records nor establishes source completeness.
- Correctness fix before acceptance: the first exact-head run exposed that raw `5m`/`24h` intervals were being passed to a parser that expected quote-snapshot dataset names. The PR now shares a fixed-interval parser between the scope calculation and quote-snapshot parsing, rejects calendar-month `1M`, and reports the exact history-end millisecond cutoff used by its SQL aggregation.
- VMware validation (exact tested PR head `53a579576a961e0190699da36d4090778e3aee56`, Python 3.12.3): Ruff **All checks passed**; strict mypy **Success: no issues found in 14 source files**; pytest **561 passed, 1 skipped, 0 failed in 37.30s**; **82% total coverage** (11,194 statements; 1,965 missed). The single skip is the optional read-only Binance integration test at `tests/test_market_intelligence.py:3018`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. No hosted Actions were used as the acceptance gate.
- Safety: no owner database, WAL/SHM, catalogue, local settings, model artifacts or untracked files were changed by the scope report or validation. Training remains disabled; the owner-local catalogue remains unverified; paper mode and live-trading-disabled controls remain mandatory.

## PR #178 — docs: finalize PR 177 merge record and next owner step
- Merged (UTC): 2026-12-19 20:34:32 UTC
- Merge commit: [69f4adc](https://github.com/NOMORE-M/crypto-ai-trader/commit/69f4adc05736b414481c1aa64f0e0c144cc936ad)
- Pull request: [#178](https://github.com/NOMORE-M/crypto-ai-trader/pull/178)
- Summary: finalize the PR #177 change-history record with its actual merge timestamp, merge commit and exact-head VMware acceptance results; replace the stale pre-merge handover with the post-merge read-only inventory instructions and owner-file preservation steps.
- Validation: documentation/content review only. The referenced code/test state had already passed VMware Ruff, strict mypy and 561 pytest passes / 1 optional integration skip / 0 failures. No hosted Actions were used as the acceptance gate.

## PR #179 — docs: finalize PR 178 merge audit record
- Merged (UTC): 2026-12-19 20:35:32 UTC
- Merge commit: [6d90ebf](https://github.com/NOMORE-M/crypto-ai-trader/commit/6d90ebf837dad65d013817bae05415b94e96d42d)
- Pull request: [#179](https://github.com/NOMORE-M/crypto-ai-trader/pull/179)
- Summary: add the required chronological change-history entry for PR #178 and update the handover's fast-forward check to tolerate subsequent documentation-only commits while still verifying that the validated PR #177 code merge is an ancestor of main.
- Validation: documentation/content review only; no Python tests are applicable.

## PR #180 — docs: record archive bStocks census and next contract audit
- Merged (UTC): 2026-12-19 23:35:40 UTC
- Merge commit: [1a797fb](https://github.com/NOMORE-M/crypto-ai-trader/commit/1a797fb852886f42e594e9651ed5085eca01db1a)
- Pull request: [#180](https://github.com/NOMORE-M/crypto-ai-trader/pull/180)
- Summary: record the owner read-only inventory result (543 archive-backed Binance crypto Spot USDT 5m markets), the cross-check identifying at least 122 bStocks tickers from reviewed official sources, split/dividend event-review leads and Binance's current public `type=3` bStocks token-to-contract endpoint. Update the operator handover to run a read-only exact symbol/contract crosswalk before on-chain event review.
- Safety: no local database, WAL/SHM, settings, catalogue, artifacts or owner files are changed. No event or `complete=true` coverage assertion is created. Training remains disabled, paper mode remains mandatory and live trading remains disabled.
- Validation: documentation/source-link review only; no Python tests are applicable. The type-3 endpoint call remains an owner-local read-only step and has not yet been run.

## PR #182 — docs: refresh README and model-accuracy handover
- Merged (UTC): 2026-12-20 03:18:30 UTC
- Merge commit: [c379357](https://github.com/NOMORE-M/crypto-ai-trader/commit/c3793573f08b715d41bc5e269efd62e7b08fb792)
- Pull request: [#182](https://github.com/NOMORE-M/crypto-ai-trader/pull/182)
- Summary: reconcile the README's current compatibility versions (surge-label v5, market-feature v10 and candidate-evaluation v3), latest PR #177 code-bearing VMware validation, PR #180/#181 merge state and the 543-market archive source-review inventory. Refresh the deep model analysis' latest repository state and next owner-local evidence step.
- Safety: documentation only. No owner archive/database, WAL/SHM, corporate-action catalogue, training setting, model registry, model artifact or live runtime was touched. Training remains disabled while the owner-local catalogue is unverified. No catalogue event or `complete=true` coverage assertion is created.
- Validation: documentation, link and consistency review only; no Python behavior tests are applicable. The owner-local Binance bStocks `type=3` crosswalk remains pending.

## PR #183 — docs: finalize PR 182 merge record
- Merged (UTC): 2026-12-20 03:19:30 UTC
- Merge commit: [1f1b34c](https://github.com/NOMORE-M/crypto-ai-trader/commit/1f1b34c142aabea492788ca2c052b491c5525c42)
- Pull request: [#183](https://github.com/NOMORE-M/crypto-ai-trader/pull/183)
- Summary: record PR #182's confirmed merge timestamp and squash SHA, and bring the README/deep-analysis checkpoint forward through the documentation refresh.
- Safety: documentation only. No owner-local database, WAL/SHM, corporate-action catalogue, settings, model artifacts or runtime were accessed or changed. Training remains disabled while corporate-action source coverage is unverified; paper-only/live-disabled boundaries remain unchanged.
- Validation: documentation and merge-metadata consistency review only; no Python behavior tests are applicable.


## PR #185 — docs: sync confirmed VMware main and strengthen bStocks crosswalk audit
- Merged (UTC): 2026-12-20 03:33:15 UTC
- Merge commit: [7346860](https://github.com/NOMORE-M/crypto-ai-trader/commit/7346860a9a53a1352e591aa90a13dcc2e42ebed0)
- Pull request: [#185](https://github.com/NOMORE-M/crypto-ai-trader/pull/185)
- Summary: record the owner's confirmed fast-forward of the primary VMware checkout to current main, reconcile the README/handover/deep-analysis GitHub checkpoints through PR #184, and expand the read-only Binance bStocks type-3 crosswalk output to include archive symbols without a current match and matched records missing chain/contract identity fields.
- Safety: documentation and an owner-executed read-only report specification only. No application code, local archive/database, WAL/SHM, catalogue, settings, model artifacts or runtime were accessed or changed. Unmatched archive symbols remain unresolved rather than being labelled non-bStocks. Training remains disabled; paper-only/live-disabled controls remain unchanged.
- Validation: GitHub content, merge metadata, shell-script boundaries and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed by this documentation-only PR.


## PR #186 — docs: finalize PR 185 merge and owner pull instructions
- Merged (UTC): 2026-12-20 03:34:30 UTC
- Merge commit: [70aacb0](https://github.com/NOMORE-M/crypto-ai-trader/commit/70aacb0e17e05b876a0b1a82166d48b51f3180e9)
- Pull request: [#186](https://github.com/NOMORE-M/crypto-ai-trader/pull/186)
- Summary: record PR #185's actual merge timestamp and squash SHA; advance the README, next-session handover and deep-analysis checkpoints through the updated bStocks crosswalk report specification; distinguish the last confirmed owner checkout from the newer documentation-only main commit and require a safe fast-forward before running the updated script.
- Safety: documentation only. No application code, local archive/database, WAL/SHM, corporate-action catalogue, settings, model artifacts or runtime are changed. Preserve untracked owner files; the bStocks report remains read-only and does not create event or completeness assertions. Training remains disabled; paper-only/live-disabled controls remain unchanged.
- Validation: documentation, merge-metadata, link and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.


## PR #187 — docs: finalize PR 186 merge audit record
- Merged (UTC): 2026-12-20 03:36:31 UTC
- Merge commit: [0993c58](https://github.com/NOMORE-M/crypto-ai-trader/commit/0993c587ac805679c627deadd48706d2723a634e)
- Pull request: [#187](https://github.com/NOMORE-M/crypto-ai-trader/pull/187)
- Summary: record PR #186's confirmed merge timestamp and squash SHA, and bring the README, next-session handover and deep-analysis continuation checkpoints through the latest documentation-only commits. Clarify that the owner VMware checkout remains at `a14741a...` and must fast-forward to obtain the revised bStocks crosswalk instructions.
- Safety: documentation only. No application code, owner data, local settings, catalogue, model artifacts or runtime are accessed or changed. The next crosswalk remains read-only, and no source-completeness or no-event assertions are created. Training remains disabled; paper-only/live-disabled controls remain unchanged.
- Validation: documentation, merge-metadata, link and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.


## PR #188 — docs: finalize PR 187 merge audit record
- Merged (UTC): 2026-12-20 03:37:38 UTC
- Merge commit: [2c90e09](https://github.com/NOMORE-M/crypto-ai-trader/commit/2c90e09d94a3b640a5e718c4739fe1854eb132c3)
- Pull request: [#188](https://github.com/NOMORE-M/crypto-ai-trader/pull/188)
- Summary: record PR #187's confirmed merge timestamp and squash SHA and advance the README, owner handover and deep-analysis checkpoint through the latest documentation-only commit. Confirm that a safe ff-only pull is required before the owner runs the expanded bStocks type-3 crosswalk.
- Safety: documentation only. No application code, local archive/database, WAL/SHM, catalogue, owner settings, model artifacts or runtime are accessed or changed. Preserve untracked owner files; training remains disabled and paper-only/live-disabled boundaries remain unchanged.
- Validation: documentation, merge-metadata and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.


## PR #189 — docs: finalize PR 188 merge audit record
- Merged (UTC): 2026-12-20 03:38:36 UTC
- Merge commit: [54a8a12](https://github.com/NOMORE-M/crypto-ai-trader/commit/54a8a1205de49e53986dbcb1598813356e72401d)
- Pull request: [#189](https://github.com/NOMORE-M/crypto-ai-trader/pull/189)
- Summary: record PR #188's confirmed merge timestamp and squash SHA, and advance the README, owner handover and deep-analysis continuation checkpoint through current documentation-only `main`. The owner VMware checkout was subsequently fast-forwarded to this exact main SHA.
- Safety: documentation only. No application code, local archive/database, WAL/SHM, catalogue, owner settings, model artifacts or runtime are accessed or changed. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: documentation, merge-metadata, links and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.

## PR #190 — docs: record owner bStocks crosswalk and on-chain event probe
- Merged (UTC): 2026-12-20 04:08:26 UTC
- Merge commit: [2c5c223](https://github.com/NOMORE-M/crypto-ai-trader/commit/2c5c2232dc8abf46c8dca5b208911be60763011e)
- Pull request: [#190](https://github.com/NOMORE-M/crypto-ai-trader/pull/190)
- Summary: record the owner's read-only Binance `type=3` crosswalk (128 exact contract matches among 543 archived Binance Spot USDT 5m symbols) and replace the completed crosswalk task with a bounded on-chain event-probe handover for the three known bStocks split leads. The probe checks both BNB Chain's four-argument and canonical three-argument `UIMultiplierUpdated` event signatures and the optional ERC-8056 cancellation event.
- Safety: documentation only. The command is read-only JSON-RPC and writes no files; it does not modify owner data, SQLite/WAL/SHM, the corporate-action catalogue, settings, training state or model artifacts. The bounded event scan cannot establish source completeness or authorise catalogue coverage. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: documentation/source-contract/content/link review only; no Python behavior tests or owner VMware command execution are claimed.

## PR #191 — docs: finalize PR 190 event probe handover
- Merged (UTC): 2026-12-20 04:10:08 UTC
- Merge commit: [2bcb270](https://github.com/NOMORE-M/crypto-ai-trader/commit/2bcb2704ef2f6dd701fa125f399d9a8748f3dd1b)
- Pull request: [#191](https://github.com/NOMORE-M/crypto-ai-trader/pull/191)
- Summary: record PR #190's confirmed merge timestamp and squash SHA, and advance the README, owner handover and deep-analysis checkpoints through documentation-only `main`. The owner subsequently fast-forwarded VMware to this exact SHA; the four known untracked files remained present.
- Safety: documentation only. No application code, owner archive/database, WAL/SHM, catalogue, settings, model artifacts or runtime are changed. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: documentation, merge-metadata, command-boundary, links and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.

## PR #192 — docs: record BNB Chain archive RPC access failure and retry path
- Merged (UTC): 2026-12-20 04:52:24 UTC
- Merge commit: [6461eef](https://github.com/NOMORE-M/crypto-ai-trader/commit/6461eef9cc468b30a67698b237d64f066db2c9f3)
- Pull request: [#192](https://github.com/NOMORE-M/crypto-ai-trader/pull/192)
- Summary: record the owner's HTTP 403 / personal-token requirement from the first PublicNode historical `eth_getLogs` attempt; make the bounded probe default to the documented no-key SolidRPC BNB Chain endpoint and record provider limitations and retry conditions in the README, handover and deep analysis. No event result is inferred from the failed query. PR #192 is documentation-only and its disposable branch was deleted after merge.
- Safety: no application code, owner SQLite/WAL/SHM, corporate-action catalogue, settings, model artifacts or training state were changed. The next on-chain probe remains read-only and does not authorise catalogue completeness. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: reviewed the owner terminal output, current provider documentation, JSON-RPC chain/range expectations, command extraction path, links and cross-document consistency. No Python behavior tests or owner VMware command execution are claimed.

## PR #193 — docs: finalize PR 192 RPC probe handover
- Merged (UTC): 2026-12-20 04:54:51 UTC
- Merge commit: [446f37f](https://github.com/NOMORE-M/crypto-ai-trader/commit/446f37f86dd427b283688698322662c76a64a09e)
- Pull request: [#193](https://github.com/NOMORE-M/crypto-ai-trader/pull/193)
- Summary: record PR #192's confirmed merge timestamp and squash SHA, and advance README, owner handover and deep analysis through documentation-only `main`. The owner checkout last confirmed at PR #191 remains two documentation commits behind; one ff-only pull will sync both PR #192 and #193.
- Safety: documentation only. No application code, owner data, SQLite/WAL/SHM, catalogue, settings, model artifacts or runtime are changed. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: documentation, merge-metadata, links, branch state and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.

## PR #194 — docs: finalize PR 193 current repository checkpoint
- Merged (UTC): 2026-12-20 04:56:18 UTC
- Merge commit: [af5b780](https://github.com/NOMORE-M/crypto-ai-trader/commit/af5b780b58ab282fde5aba31fa347ca1afbd9719)
- Pull request: [#194](https://github.com/NOMORE-M/crypto-ai-trader/pull/194)
- Summary: finalize PR #193's merge record and advance README, owner handover and deep-analysis checkpoints. The latest owner checkout remains at PR #191, three documentation-only commits behind current `main`; one ff-only pull syncs PRs #192–#194.
- Safety: documentation only. No application code, owner data, SQLite/WAL/SHM, catalogue, settings, model artifacts or runtime are changed. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: metadata, branch, merge record and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.

## PR #195 — docs: finalize PR 194 current repository checkpoint
- Merged (UTC): 2026-12-20 04:57:15 UTC
- Merge commit: [6e8b702](https://github.com/NOMORE-M/crypto-ai-trader/commit/6e8b702fd6ad41a6fe22b798dcbe2d6fd6193419)
- Pull request: [#195](https://github.com/NOMORE-M/crypto-ai-trader/pull/195)
- Summary: finalize PR #194's merge record and advance README, owner handover and deep-analysis checkpoints. The latest owner checkout remains at PR #191, four documentation-only commits behind current `main`; one ff-only pull syncs PRs #192–#195.
- Safety: documentation only. No application code, owner data, SQLite/WAL/SHM, catalogue, settings, model artifacts or runtime are changed. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: metadata, branch, merge record, links and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.

## PR #196 — docs: finalize PR 195 repository checkpoint
- Merged (UTC): 2026-12-20 04:58:01 UTC
- Merge commit: [32018a1](https://github.com/NOMORE-M/crypto-ai-trader/commit/32018a1a9b876099e01d4e5e5a9db3d4caf18e88)
- Pull request: [#196](https://github.com/NOMORE-M/crypto-ai-trader/pull/196)
- Summary: record PR #195's confirmed merge timestamp and squash SHA, and advance README, owner handover and deep analysis through documentation-only `main`. The latest owner checkout remains at PR #191, five documentation-only commits behind current `main`; one ff-only pull syncs PRs #192–#196.
- Safety: documentation only. No application code, owner data, SQLite/WAL/SHM, catalogue, settings, model artifacts or runtime are changed. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: documentation, merge-metadata, links, branch state and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.

## PR #197 — docs: finalize PR 196 repository checkpoint
- Merged (UTC): 2026-12-20 04:58:47 UTC
- Merge commit: [35030e8](https://github.com/NOMORE-M/crypto-ai-trader/commit/35030e8b2c77173da2e85b25c41eb271578a98c4)
- Pull request: [#197](https://github.com/NOMORE-M/crypto-ai-trader/pull/197)
- Summary: record PR #196's confirmed merge timestamp and squash SHA and advance README, owner handover and deep analysis through documentation-only `main`. The latest owner checkout remains at PR #191, six documentation-only commits behind current `main`; one ff-only pull syncs PRs #192–#197.
- Safety: documentation only. No application code, owner data, SQLite/WAL/SHM, catalogue, settings, model artifacts or runtime are changed. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: documentation, merge-metadata, links, branch state and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.

## PR #198 — docs: finalize PR 197 repository checkpoint
- Merged (UTC): 2026-12-20 04:59:38 UTC
- Merge commit: [2dcc693](https://github.com/NOMORE-M/crypto-ai-trader/commit/2dcc693647b3ab1cc5a2790a07fd20111c5acc7d)
- Pull request: [#198](https://github.com/NOMORE-M/crypto-ai-trader/pull/198)
- Summary: record PR #197's confirmed merge timestamp and squash SHA and advance README, owner handover and deep analysis through documentation-only `main`. The latest owner checkout remains at PR #191, seven documentation-only commits behind current `main`; one ff-only pull syncs PRs #192–#198.
- Safety: documentation only. No application code, owner data, SQLite/WAL/SHM, catalogue, settings, model artifacts or runtime are changed. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: documentation, merge-metadata, links, branch state and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.

## PR #199 — docs: finalize PR 198 current repository checkpoint
- Merged (UTC): 2026-12-20 05:00:33 UTC
- Merge commit: [04f94cf](https://github.com/NOMORE-M/crypto-ai-trader/commit/04f94cf3820f27d5e8dc1fa7ed511b4c3760ee0d)
- Pull request: [#199](https://github.com/NOMORE-M/crypto-ai-trader/pull/199)
- Summary: record PR #198's confirmed merge timestamp and synchronize the README, next-session handover and deep-analysis checkpoint. The owner subsequently fast-forwarded VMware to this exact main SHA; the four known untracked files remained present.
- Safety: documentation only. No application code, owner data, SQLite/WAL/SHM, catalogue, settings, model artifacts or runtime are changed. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: documentation, merge-metadata, links, branch state and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.

## PR #200 — docs: harden BNB RPC probe against public rate limits
- Merged (UTC): 2026-12-20 05:07:57 UTC
- Merge commit: [71dc74d](https://github.com/NOMORE-M/crypto-ai-trader/commit/71dc74da6368afb971848105dc8a71e80f57f795)
- Pull request: [#200](https://github.com/NOMORE-M/crypto-ai-trader/pull/200)
- Summary: record the owner's SolidRPC HTTP 429 / JSON-RPC `-32005` response and revise the documented read-only probe with serial request pacing, HTTP/JSON-RPC retry-hint handling, bounded exponential backoff with jitter, and rate-limit-aware log-range error handling. The owner result remains inconclusive; no events were retrieved. PR #200 is documentation-only and its disposable branch was deleted after merge.
- Safety: no application code, owner files, SQLite/WAL/SHM, corporate-action catalogue, settings, model artifacts or training state were changed. The probe remains read-only and does not create event or coverage records. Training remains disabled; paper mode and live-disabled boundaries remain unchanged.
- Validation: reviewed the exact owner output and SolidRPC public RPC documentation; checked the helper's retry, pacing and fail-closed/range-splitting logic and syntax-parsed the revised helper snippet. No Python behavior tests or owner VMware command execution are claimed.

## PR #201 — docs: finalize PR 200 RPC retry handover
- Merged (UTC): 2026-12-20 05:09:07 UTC
- Merge commit: [8c89434](https://github.com/NOMORE-M/crypto-ai-trader/commit/8c89434c8b228db86b1a27ee73d418ca5052dc79)
- Pull request: [#201](https://github.com/NOMORE-M/crypto-ai-trader/pull/201)
- Summary: record PR #200's merge time/SHA and synchronize README, handover and deep-analysis checkpoints through documentation-only `main`. The latest owner checkout remains at PR #199, two documentation-only commits behind current `main`; one ff-only pull syncs PRs #200–#201.
- Safety: documentation only. No application code, owner data, SQLite/WAL/SHM, catalogue, settings, model artifacts or runtime are changed. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: documentation, merge-metadata, branch inventory, links and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.

## PR #202 — docs: finalize PR 201 repository checkpoint
- Merged (UTC): 2026-12-20 05:09:55 UTC
- Merge commit: [e00ad0b](https://github.com/NOMORE-M/crypto-ai-trader/commit/e00ad0b54948f9f7365d6e5e83eac38174f407fa)
- Pull request: [#202](https://github.com/NOMORE-M/crypto-ai-trader/pull/202)
- Summary: record PR #201's confirmed merge time/SHA and advance the README and next-session handover through documentation-only `main`. The owner subsequently fast-forwarded VMware to this exact SHA; the four known untracked owner files remained present.
- Safety: documentation only. No application code, owner data, SQLite/WAL/SHM, catalogue, settings, model artifacts or runtime are changed. Training remains disabled; paper-only/live-disabled boundaries remain unchanged.
- Validation: metadata, branch inventory, links, merge record and cross-document consistency review only. No Python behavior tests or owner VMware command execution are claimed.

## PR #203 — docs: correct BNB public log-range limit and require authenticated RPC
- Merged (UTC): 2026-12-20 05:30:10 UTC
- Merge commit: [1cff4d1](https://github.com/NOMORE-M/crypto-ai-trader/commit/1cff4d1e0bbc53e52d1c20d1fce0708c9776acd7)
- Pull request: [#203](https://github.com/NOMORE-M/crypto-ai-trader/pull/203)
- Summary: record the owner's third bounded BNB Chain probe result: SolidRPC's keyless BSC endpoint rejects filtered `eth_getLogs` ranges above 25 blocks, so the previous 25,000-block chunk assumption was wrong for the public route. Correct the provider distinction across README, handover and deep analysis; require the existing `BSC_RPC_URL` override, prompt for it with hidden terminal input, and remove the probe's public-endpoint fallback.
- Safety: documentation and an owner-executed read-only probe specification only. No application code, local owner files, SQLite/WAL/SHM, corporate-action catalogue, settings, model artifacts or training state were changed. No event or coverage conclusion is inferred. Training remains disabled; paper-only/live-disabled controls remain unchanged.
- Validation: reviewed the exact owner terminal output and current SolidRPC public-policy/BSC endpoint pages; reconciled the 25-block public cap with the 30,000-block authenticated route; reviewed command extraction, credential handling, endpoint fail-closed behaviour, links and cross-document consistency. No Python behavior tests or owner VMware command execution are claimed.

## PR #204 — docs: finalize PR 203 repository checkpoint
- Merged (UTC): 2026-12-20 05:31:53 UTC
- Merge commit: [11386ee](https://github.com/NOMORE-M/crypto-ai-trader/commit/11386ee04c47678eaf870dfbad472b4bbde79571)
- Pull request: [#204](https://github.com/NOMORE-M/crypto-ai-trader/pull/204)
- Summary: record PR #203's confirmed merge timestamp/SHA and advance README, handover and deep-analysis repository checkpoints to then-current `main`. PR #204 was documentation-only. The last supplied VMware checkout remains at `e00ad0b54948f9f7365d6e5e83eac38174f407fa`, before PRs #203 and #204, and is therefore two documentation-only commits behind the current-main checkpoint. The last supplied terminal output preserved four untracked owner files; their present state has not been rechecked. The GitHub branch inventory at the PR #204 merge contained only permanent `main`, with zero open PRs; GitHub auto-deleted the disposable PR #204 branch.
- Safety: documentation only. No application code, owner files, databases, WAL/SHM, catalogue, settings, model artifacts or runtime were accessed or changed. Training remains disabled; paper-only/live-disabled controls remain unchanged.
- Validation: reviewed confirmed PR/commit metadata, branch inventory, owner-checkout evidence, links and cross-document consistency. No Python behavior tests or owner VMware command execution are claimed.

## PR #205 — docs: synchronize PR 204 checkpoint and long-surge handover
- Merged (UTC): 2026-12-20 05:38:45 UTC
- Merge commit: [832b91c](https://github.com/NOMORE-M/crypto-ai-trader/commit/832b91c24a322f56ceabd521b78ea30e026cd971)
- Pull request: [#205](https://github.com/NOMORE-M/crypto-ai-trader/pull/205)
- Summary: synchronize README, handover, change history and deep model analysis after PR #204; correct the owner VMware sync statement to the last supplied SHA and preserve the unverified status of local files; clarify the authenticated read-only BNB probe's limited scope; and explicitly assess the difference between eventual surge classification and early, executable LONG entry.
- Safety: documentation only. No application code, owner files, SQLite/WAL/SHM, catalogue, settings, model artifacts or runtime were accessed or changed. Training remains disabled; paper-only/live-disabled controls remain unchanged.
- Validation: reviewed PR diff and confirmed merge metadata, main SHA and disposable branch deletion. No Python behavior tests, model training or owner VMware command execution are claimed.

## PR #206 — docs: record PR 205 merge in current repository checkpoint
- Merged (UTC): 2026-12-20 05:39:31 UTC
- Merge commit: [56455e1](https://github.com/NOMORE-M/crypto-ai-trader/commit/56455e1c4d7ac4b6a3cc5fa77852336bc03b39ae)
- Pull request: [#206](https://github.com/NOMORE-M/crypto-ai-trader/pull/206)
- Summary: advance README, handover, change history and deep analysis through PR #205 and record its confirmed merge metadata. Documentation-only; no source or runtime behavior changed.
- Safety: no owner files, databases, WAL/SHM, catalogue, settings, model artifacts or runtime were changed.
- Validation: merge metadata, README/handover and branch state reviewed. No Python tests or owner VMware commands are claimed.

## PR #207 — docs: capture BEP-677 overwritten multiplier schedules
- Merged (UTC): 2026-12-20 05:45:48 UTC
- Merge commit: [eb69b13](https://github.com/NOMORE-M/crypto-ai-trader/commit/eb69b13d2eec7509fc64cc9fb3a7358acb51699a)
- Pull request: [#207](https://github.com/NOMORE-M/crypto-ai-trader/pull/207)
- Summary: extend the bounded, read-only BNB Chain probe to capture and decode the BSC-specific `UIMultiplierChangeOverwritten(uint256,uint256,uint256,uint256)` event from draft BEP-677. Retain both three- and four-argument multiplier update signatures and the optional ERC-8056 cancellation event. Document that BEP-677 is Draft, the overwrite event is not itself an effective market boundary, and absence of this optional event is not proof of no overwrite. Record the owner's confirmed VMware fast-forward to PR #206 merge `56455e1c4d7ac4b6a3cc5fa77852336bc03b39ae`.
- Safety: documentation/runbook only. No application source, owner-local files, SQLite/WAL/SHM, catalogue, settings, model artifacts, training or trading state changed.
- Validation: reviewed official BNB Chain Scaled UI Amount, EIP-8056 and draft BEP-677 definitions, probe decoding/filter scope, GitHub diff and merge metadata. No Python behavior tests or owner VMware command execution are claimed.


## PR #208 — docs: finalize PR 207 repository checkpoint
- Merged (UTC): 2026-12-20 05:47:07 UTC
- Merge commit: [9ac6bfe](https://github.com/NOMORE-M/crypto-ai-trader/commit/9ac6bfe3d6543212945e09dfdff0c93e95754941)
- Pull request: [#208](https://github.com/NOMORE-M/crypto-ai-trader/pull/208)
- Summary: finalize the repository README and handover checkpoint after PR #207 and confirm the PR #207 follow-up metadata. Documentation-only; no source or owner-local state changed.
- Safety: no owner files, databases, WAL/SHM, catalogue, settings, model artifacts, training or trading state were changed.
- Validation: merge metadata, main SHA and branch inventory were reviewed. No Python tests or owner VMware commands are claimed.

## PR #209 — docs: replace credentialed RPC step with public-only next actions
- Merged (UTC): 2026-12-20 06:07:18 UTC
- Merge commit: [92cab34](https://github.com/NOMORE-M/crypto-ai-trader/commit/92cab34a314f99e803cc53e89280c1c336f8960a)
- Pull request: [#209](https://github.com/NOMORE-M/crypto-ai-trader/pull/209)
- Summary: withdraw the authenticated BNB Chain RPC probe as an active owner step under the no-external-login constraint; document no-key Binance public market-data endpoints, public-explorer-only corporate-action lead review and read-only local runtime diagnostics. Record the latest PR #208 merge and owner VMware sync. Preserve the unresolved corporate-action gate, paper-only boundary and existing quote collector.
- Safety: documentation-only. No application source, owner-local files, SQLite/WAL/SHM, catalogue, settings, model artifacts, training or trading state were changed. No external account, credential or API key was requested or used.
- Validation: reviewed the exact four-file diff, official Binance authentication documentation, successful merge metadata and the post-merge branch inventory. No Python behavior tests or owner VMware commands are claimed.


## PR #210 — docs: record PR 209 and owner VMware sync
- Merged (UTC): 2026-12-20 06:08:58 UTC
- Merge commit: [a864684](https://github.com/NOMORE-M/crypto-ai-trader/commit/a86468406ac65a75038799ef1b83b1b3b6abe826)
- Pull request: [#210](https://github.com/NOMORE-M/crypto-ai-trader/pull/210)
- Summary: synchronize README, handover and deep model analysis to PR #209's confirmed merge SHA/time; record that the owner's last confirmed VMware checkout is PR #208 and is one documentation-only merge behind. Preserve the four previously observed untracked files and no-login policy.
- Safety: documentation-only. No application source, owner-local files, databases, WAL/SHM, catalogue, settings, model artifacts, training or trading state were changed.
- Validation: reviewed the exact four-file diff, PR #209 merge metadata, successful merge metadata, and the post-merge branch/open-PR inventory. No Python behavior tests or owner VMware commands are claimed.


## PR #211 — docs: finalize PR 210 merge metadata
- Merged (UTC): 2026-12-20 06:09:49 UTC
- Merge commit: [303e416](https://github.com/NOMORE-M/crypto-ai-trader/commit/303e416051a484911d756672a64811c6243b2b41)
- Pull request: [#211](https://github.com/NOMORE-M/crypto-ai-trader/pull/211)
- Summary: record PR #210's confirmed merge timestamp and SHA in the change history, and synchronize README, handover and deep model analysis to the resulting main checkpoint. No code or owner-local state changes.
- Safety: documentation-only. No application source, owner-local files, databases, WAL/SHM, catalogue, settings, model artifacts, training or trading state were changed.
- Validation: reviewed the exact four-file diff, PR #210 merged metadata, successful merge metadata and post-merge branch inventory. No Python behavior tests or owner VMware commands are claimed.


## PR #212 — docs: record PR 211 final checkpoint
- Merged (UTC): 2026-12-20 06:10:43 UTC
- Merge commit: [065a1d4](https://github.com/NOMORE-M/crypto-ai-trader/commit/065a1d436211604f114616702ac3f97ccc5706b4)
- Pull request: [#212](https://github.com/NOMORE-M/crypto-ai-trader/pull/212)
- Summary: records PR #211's confirmed merge time and SHA. The entry had remained as a stale pending placeholder and is reconciled here against GitHub's merged PR metadata.
- Safety: documentation-only. No application source, local owner files, databases, WAL/SHM, catalogue, settings, model artifacts, training or trading state changed.
- Validation: reviewed GitHub PR #212 metadata, current main SHA, branch inventory and cross-document consistency. No Python behavior tests or owner VMware commands are claimed.

## PR #213 — docs: record issuer-verified bStocks split adjustments
- Merged (UTC): 2026-12-20 14:29:58 UTC
- Merge commit: [1985881](https://github.com/NOMORE-M/crypto-ai-trader/commit/1985881f3b9c0928f101fed480f92e978f2bdc9a)
- Pull request: [#213](https://github.com/NOMORE-M/crypto-ai-trader/pull/213)
- Summary: Recorded BTech/ADGM issuer-reported multiplier values and exact GST-to-UTC adjustment timestamps for SNDKB, SNXXB and CYPHB; distinguished issuer adjustment time from Binance Spot resumption; updated catalogue guidance, README, model analysis and handover. No owner-local production catalogue, SQLite data, settings or model artifacts were changed. Documentation-only review; no Python behaviour tests were required or run, and hosted Actions were not used.

## PR #214 — docs: finalize PR 213 merge metadata
- Merged (UTC): 2026-12-20 14:30:47 UTC
- Merge commit: [d4033f8](https://github.com/NOMORE-M/crypto-ai-trader/commit/d4033f8ed7eeb4e7743074e4cf485117c2ba4457)
- Pull request: [#214](https://github.com/NOMORE-M/crypto-ai-trader/pull/214)
- Summary: recorded PR #213's confirmed merge timestamp and exact squash merge SHA, and synchronized the handover's current GitHub checkpoint. Documentation only; no source, tests, owner-local catalogue, runtime, databases or model artifacts changed.

## PR #215 — docs: finalize PR 214 merge metadata
- Merged (UTC): 2026-12-20 14:31:35 UTC
- Merge commit: [bf00a1c](https://github.com/NOMORE-M/crypto-ai-trader/commit/bf00a1c63fd7df95c58fa5523eac54fc4db5f757)
- Pull request: [#215](https://github.com/NOMORE-M/crypto-ai-trader/pull/215)
- Summary: records PR #214's confirmed merge timestamp and exact squash merge SHA, and synchronized the handover checkpoint to the then-current main. The former pending placeholder is reconciled against GitHub's merged PR metadata.
- Safety: documentation-only. No source, tests, owner-local data, runtime, catalogue or model artifacts changed.
- Validation: reviewed GitHub PR #215 metadata, current main SHA, branch inventory and cross-document consistency. No Python behavior tests or owner VMware commands are claimed.

## PR #216 — docs: record PR 215 merge checkpoint
- Merged (UTC): 2026-12-20 14:32:23 UTC
- Merge commit: [21a4e0c](https://github.com/NOMORE-M/crypto-ai-trader/commit/21a4e0c566355394a996712f24adfb1382da771c)
- Pull request: [#216](https://github.com/NOMORE-M/crypto-ai-trader/pull/216)
- Summary: records PR #215's confirmed merge details and synchronizes the handover. This entry completes the merge record that PR #216 itself could not include before its own merge.
- Safety: documentation-only. No application source, tests, owner-local data, runtime, catalogue, settings or model artifacts changed.
- Validation: reviewed GitHub PR #216 metadata, exact main commit, sole-branch inventory and zero-open-PR state. No Python behavior tests or owner VMware commands are claimed.

## PR #217 — docs: record owner runtime readiness and reconcile merge history
- Merged (UTC): 2026-12-20 14:41:15 UTC
- Merge commit: [3b16600](https://github.com/NOMORE-M/crypto-ai-trader/commit/3b16600661296cfd378e51b3b6cb12c2e4c652d4)
- Pull request: [#217](https://github.com/NOMORE-M/crypto-ai-trader/pull/217)
- Summary: recorded the owner-provided read-only runtime, quote-capture and saved-training diagnostics; updated the owner sync checkpoint; reconciled PR #212 and #215 metadata; and added PR #216's merge record.
- Safety: documentation-only. No application source, local owner files, databases, WAL/SHM, catalogue, settings, model artifacts, training or trading state changed.
- Validation: reviewed the owner terminal output, PR merge metadata, branch inventory and exact three-file documentation diff. No Python behavior tests or owner VMware commands are claimed.

## PR #218 — docs: finalize PR 217 merge metadata
- Merged (UTC): 2026-12-20 14:43:30 UTC
- Merge commit: [c13a2d9](https://github.com/NOMORE-M/crypto-ai-trader/commit/c13a2d9ecf9d93da50b654e75f74b9ae8ca73b9f)
- Pull request: [#218](https://github.com/NOMORE-M/crypto-ai-trader/pull/218)
- Summary: recorded PR #217's confirmed merge metadata and synchronized the README and handover checkpoint. The owner subsequently fast-forwarded VMware to this exact merge SHA and confirmed all four previously reported untracked files remained unchanged.
- Safety: documentation-only. No application source, owner-local files, databases, WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: reviewed GitHub PR #218 merge metadata and the owner's exact before/after status and fast-forward transcript. No Python behaviour tests were required or run.

## PR #219 — docs: record PR 218 merge and owner VMware sync
- Merged (UTC): 2026-12-20 14:45:34 UTC
- Merge commit: [2cfa2f0](https://github.com/NOMORE-M/crypto-ai-trader/commit/2cfa2f0261cceb797c64685ddcdde1da1e9011bc)
- Pull request: [#219](https://github.com/NOMORE-M/crypto-ai-trader/pull/219)
- Summary: reconciled PR #218's merge metadata and recorded the owner's confirmed fast-forward to c13a2d9 with all four untracked files preserved; synchronized README and handover.
- Safety: documentation-only. No application source, local owner files, databases, WAL/SHM, corporate-action catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: reviewed the exact user-supplied before/after terminal transcript, PR #218 metadata and cross-document consistency. No Python behaviour tests or new owner commands are claimed.

## PR #220 — docs: finalize PR 219 merge metadata
- Merged (UTC): 2026-12-20 14:46:30 UTC
- Merge commit: [d83b3d1](https://github.com/NOMORE-M/crypto-ai-trader/commit/d83b3d1bc16624c2f6adfbdacdda447ca67e9ec0)
- Pull request: [#220](https://github.com/NOMORE-M/crypto-ai-trader/pull/220)
- Summary: recorded PR #219's confirmed merge metadata and synchronized the README and handover with current main and the previously confirmed owner checkout.
- Safety: documentation-only. No application source, local owner files, databases, WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: reviewed PR #220 merge metadata, current main SHA, sole-branch inventory and documentation-only diff. No Python behaviour tests or owner VMware commands are claimed.

## PR #221 — docs: finalize PR 220 and specify read-only spread diagnostics
- Merged (UTC): 2026-12-20 14:49:13 UTC
- Merge commit: [1adc7cd](https://github.com/NOMORE-M/crypto-ai-trader/commit/1adc7cd12c79e5616dc35953f2f6b48a8115590f)
- Pull request: [#221](https://github.com/NOMORE-M/crypto-ai-trader/pull/221)
- Summary: recorded PR #220's merge metadata and documented the existing read-only /api/models and /api/decision-diagnostics endpoints, including how to compare all-test-row and selected-signal spread coverage.
- Safety: documentation-only. No application source, owner-local files, databases, WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: reviewed the exact API routes and registry summary fields in current GitHub source, merge metadata and documentation-only diff. No Python behaviour tests or owner VMware commands are claimed.

## PR #222 — docs: record PR 221 spread diagnostic checkpoint
- Merged (UTC): 2026-12-20 14:50:24 UTC
- Merge commit: [9a5b484](https://github.com/NOMORE-M/crypto-ai-trader/commit/9a5b484dd05f664caf6b60b25db1e587a3bb9eba)
- Pull request: [#222](https://github.com/NOMORE-M/crypto-ai-trader/pull/222)
- Summary: recorded PR #221's merge metadata and retained the read-only per-horizon model-spread diagnostic procedure as the next owner operation. No source or owner-local state changes.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: verified PR #221 merge metadata, current main SHA, branch inventory and zero-open-PR state; reviewed endpoint source contracts. No Python tests or new owner commands are claimed.

## PR #223 — docs: finalize PR 222 current repository checkpoint
- Merged (UTC): 2026-12-20 14:51:43 UTC
- Merge commit: [27f1863](https://github.com/NOMORE-M/crypto-ai-trader/commit/27f1863352d1147f4ebea45845a248aece05fddf)
- Pull request: [#223](https://github.com/NOMORE-M/crypto-ai-trader/pull/223)
- Summary: recorded PR #222's confirmed merge timestamp and SHA; synchronized README and handover to current main; and confirmed that the owner's c13a2d9 checkout can run the same read-only endpoints because subsequent changes were documentation-only.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: verified PR #223 merge metadata, current main SHA and the sole permanent main branch before the next documentation task. No Python behavior tests or new owner commands are claimed.


## PR #224 — docs: record owner quote-snapshot continuity and idempotency audit
- Merged (UTC): 2026-12-20 15:53:07 UTC
- Merge commit: [1393705](https://github.com/NOMORE-M/crypto-ai-trader/commit/1393705a05f3be07ceec528303e27d399f91e6f5)
- Pull request: [#224](https://github.com/NOMORE-M/crypto-ai-trader/pull/224)
- Summary: recorded the owner's read-only configured-SQLite quote snapshot counts, five-minute bucket gaps, per-batch symbol coverage, observation-limit check, duplicate-group shape and legacy-to-stable external-ID transition after PR #118. Updated README and next-session handover with the supported interpretation and remaining read-only runtime-status check.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: reviewed the supplied read-only SQLite outputs, PR #118 source/history and the exact documentation diff. No Python behaviour tests or new owner VMware commands were claimed.

## PR #225 — docs: record follow-up live quote-capture status
- Merged (UTC): 2026-12-20 16:00:55 UTC
- Merge commit: [a590b29](https://github.com/NOMORE-M/crypto-ai-trader/commit/a590b29436612a91d08ea666b3d49dfebd468313)
- Pull request: [#225](https://github.com/NOMORE-M/crypto-ai-trader/pull/225)
- Summary: recorded the owner's latest read-only `GET /api/quote-capture` response after syncing PR #224, including capture task state, the full-universe successful batch, zero missing/invalid/duplicate symbols, last error and database/WAL/SHM plus filesystem capacity. Updated README and next-session handover with the point-in-time interpretation and preserved prior historical continuity findings.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed. No restart or cleanup was performed.
- Validation: reviewed the owner-supplied API response and exact documentation diff. No Python behaviour tests or owner source-code validation were claimed.

## PR #226 — docs: record owner fast-forward to PR 225
- Merged (UTC): 2026-12-20 16:47:04 UTC
- Merge commit: [ebe233d](https://github.com/NOMORE-M/crypto-ai-trader/commit/ebe233dd89666782e82e5edc9e74a78966f8784c)
- Pull request: [#226](https://github.com/NOMORE-M/crypto-ai-trader/pull/226)
- Summary: recorded the owner's confirmed fast-forward to PR #225's merge commit, including the four untracked files listed before the pull and the fact that only three documentation files changed. Synchronized the README and next-session handover; no post-pull local status was inferred.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed. No cleanup/reset was run.
- Validation: reviewed the exact owner-supplied terminal transcript, PR #225 and #226 merge metadata, the current main SHA and the documentation-only diff. No Python behaviour tests or new owner commands were claimed.


## PR #227 — docs: finalize PR 226 checkpoint
- Merged (UTC): 2026-12-21 01:38:27 UTC
- Merge commit: [ef6d562](https://github.com/NOMORE-M/crypto-ai-trader/commit/ef6d562811c1b5d9d8b20cd12810c24438f20375)
- Pull request: [#227](https://github.com/NOMORE-M/crypto-ai-trader/pull/227)
- Summary: finalized PR #226's merge metadata, refreshed README and handover to current main, and retained the exact owner-local sync boundary and next read-only quote-capture status check.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: verified PR #226's merge metadata, current main SHA, and the three-file documentation-only diff. No Python behaviour tests or new owner commands were claimed.

## PR #228 — docs: record PR 227 merge checkpoint
- Merged (UTC): 2026-12-21 01:39:34 UTC
- Merge commit: [9e146d2](https://github.com/NOMORE-M/crypto-ai-trader/commit/9e146d226193c9df3976a12d78b3f205e4222acb)
- Pull request: [#228](https://github.com/NOMORE-M/crypto-ai-trader/pull/228)
- Summary: recorded PR #227's exact merge timestamp and SHA; synchronized README and next-session handover with current main; retained the last confirmed owner VMware HEAD and next read-only quote-capture continuity check.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: reviewed PR #227 merge metadata, current main SHA, branch inventory and the three-file diff. No Python behaviour tests or owner-local commands were claimed.


## PR #229 — docs: record later clean quote-capture batch
- Merged (UTC): 2026-12-21 01:41:51 UTC
- Merge commit: [c3d105f](https://github.com/NOMORE-M/crypto-ai-trader/commit/c3d105fc8e192c781b434fd5d350901c30315dba)
- Pull request: [#229](https://github.com/NOMORE-M/crypto-ai-trader/pull/229)
- Summary: recorded the owner's later read-only `GET /api/quote-capture` response from 2026-12-21 01:40:03.746 UTC, which showed task running and a full 542/542 batch with zero missing, invalid or duplicate symbols. Recorded bucket advancement, storage values, and the corrected project-directory/virtual-environment context; historical continuity caveats were retained.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed. No restart, database write or cleanup was performed.
- Validation: reviewed the exact user-supplied terminal output and PR #228 merge metadata. No Python behaviour tests or owner source-code validation were claimed.


## PR #230 — docs: record owner sync to PR 229 and next model diagnostic
- Merged (UTC): 2026-12-21 01:44:54 UTC
- Merge commit: [c9726bd](https://github.com/NOMORE-M/crypto-ai-trader/commit/c9726bd57f6d9df57429468cbd52aa0b43f9a76a)
- Pull request: [#230](https://github.com/NOMORE-M/crypto-ai-trader/pull/230)
- Summary: recorded the owner's confirmed fast-forward from PR #225's merge SHA to PR #229's merge SHA, including that all four named untracked owner files were present before and after the pull. Finalized PR #229's merge metadata and added the exact read-only `/api/models` and `/api/decision-diagnostics` report procedure based on the current GET route and response contracts.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed. No training run or gate change was requested or performed.
- Validation: reviewed the user-supplied pre/post-pull terminal transcript, PR #229 merge metadata, and the current HTTP handler/response method source. No Python behaviour tests or owner source-code validation were claimed.


## PR #231 — docs: finalize PR 230 current owner checkpoint
- Merged (UTC): 2026-12-21 01:46:16 UTC
- Merge commit: [abef618](https://github.com/NOMORE-M/crypto-ai-trader/commit/abef61848482224c790f0432bc120d020f80b4ad)
- Pull request: [#231](https://github.com/NOMORE-M/crypto-ai-trader/pull/231)
- Summary: recorded PR #230's exact merge timestamp and SHA, synchronized README and handover to current main, and preserved the last confirmed owner VMware HEAD at PR #229. The next owner operation remains the read-only model registry and latest-cycle diagnostic report.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: verified PR #230 merge metadata, current main SHA, one-branch/zero-open-PR inventory, and the three-file documentation-only diff. No Python behaviour tests or new owner commands were claimed.


## PR #232 — docs: record PR 231 current checkpoint
- Merged (UTC): 2026-12-21 01:47:23 UTC
- Merge commit: [e5214a3](https://github.com/NOMORE-M/crypto-ai-trader/commit/e5214a30a66d7a3c7370944c4026817f20fef5d3)
- Pull request: [#232](https://github.com/NOMORE-M/crypto-ai-trader/pull/232)
- Summary: recorded PR #231's exact merge timestamp and SHA, refreshed README and next-session handover to current main, and retained the last owner-confirmed VMware SHA and next read-only model/decision diagnostics step.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, corporate-action catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: verified PR #231 merge metadata, current main SHA, sole permanent branch, zero open PRs, and the three-file documentation-only diff. No Python behaviour tests or owner commands were claimed.


## PR #233 — docs: record model and decision diagnostics
- Merged (UTC): 2026-12-21 01:54:38 UTC
- Merge commit: [25e0f1e](https://github.com/NOMORE-M/crypto-ai-trader/commit/25e0f1e8144e7628a571bd5bde2e3d1849580526)
- Pull request: [#233](https://github.com/NOMORE-M/crypto-ai-trader/pull/233)
- Summary: recorded the owner-supplied read-only model-registry and decision-diagnostics output: 296 registry rows, zero available horizons, zero eligible fallback candidates from 223 evaluated, the eight-horizon 400/400 NO_TRADE cycle and its common corporate-action coverage-missing reason, per-horizon test-row/selected-signal spread evidence, and absent net-return/corporate-action provenance fields. Recorded the confirmed owner sync to PR #232 and added the next read-only active catalogue-path/file inspection using `GET /api/settings` and the current `CorporateActionCatalogue` loader semantics.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed. The new procedure only reads settings and catalogue metadata/content; no catalogue population or training was requested.
- Validation: reviewed the exact user-supplied API output, PR #232 merge metadata, current main, and the source definitions for the GET endpoints, settings description and catalogue loader. No Python behaviour tests or owner source-code validation were claimed.


## PR #234 — docs: finalize PR 233 model diagnostic checkpoint
- Merged (UTC): 2026-12-21 01:55:59 UTC
- Merge commit: [b42ec9d](https://github.com/NOMORE-M/crypto-ai-trader/commit/b42ec9d8275be856910a9d37c29405bf9d94a548)
- Pull request: [#234](https://github.com/NOMORE-M/crypto-ai-trader/pull/234)
- Summary: finalized PR #233's exact merge metadata and refreshed README/next-session handover to current main. The next owner action remains a fast-forward followed by the read-only corporate-action catalogue path/file inspection.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: verified PR #233 merge metadata, current main SHA, sole permanent branch, zero open PRs, and the three-file documentation-only diff. No Python behaviour tests or owner commands were claimed.


## PR #235 — docs: finalize PR 234 current main checkpoint
- Merged (UTC): 2026-12-21 01:57:20 UTC
- Merge commit: [0f80bfa](https://github.com/NOMORE-M/crypto-ai-trader/commit/0f80bfab762493af5f98cab1019fe419fa1f4fdf)
- Pull request: [#235](https://github.com/NOMORE-M/crypto-ai-trader/pull/235)
- Summary: recorded PR #234's exact merge metadata, synchronized the README and handover to main, and preserved the owner-local next diagnostic.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: verified the merged PR metadata and documentation diff. No Python behaviour tests were claimed for this documentation-only PR.


## PR #236 — docs: provide one-command local quality suite
- Merged (UTC): 2026-12-21 02:03:11 UTC
- Merge commit: [ea4eaae](https://github.com/NOMORE-M/crypto-ai-trader/commit/ea4eaaec788254dd4a76193ab4f6e63ba3158158)
- Pull request: [#236](https://github.com/NOMORE-M/crypto-ai-trader/pull/236)
- Summary: consolidated the VMware quality checks into the single fail-fast command `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing`, and clarified exact-head evidence requirements.
- Safety: documentation-only. No application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
- Validation: the PR itself was reviewed as a documentation-only change; no Python behaviour tests were claimed before merge. The owner subsequently fast-forwarded to the merge commit and ran the suite successfully; the exact output is recorded under PR #237 below.


## PR #237 — docs: record current-main VMware validation
- Merged (UTC): 2026-12-21 02:14:36 UTC
- Merge commit: [997a463](https://github.com/NOMORE-M/crypto-ai-trader/commit/997a4631567a1d53516052aeac7ec257b1e9810e)
- Pull request: [#237](https://github.com/NOMORE-M/crypto-ai-trader/pull/237)
- Summary: recorded the owner-supplied post-pull validation for current main commit `ea4eaaec788254dd4a76193ab4f6e63ba3158158`, updated README and handover evidence, and clarified GitHub automatic deletion of merged PR branches.
- Owner VMware validation (Python 3.12.3): `ruff check src tests` — **All checks passed!**; `mypy` — **Success: no issues found in 14 source files**; pytest collected 562 items, **561 passed, 1 skipped, 0 failed in 53.13s**; total coverage **82%** (11,194 statements; 1,965 missed). The only skip was `tests/test_market_intelligence.py:3018`, gated by `BINANCE_PUBLIC_INTEGRATION=1`.
- Evidence: owner supplied the terminal transcript after `git pull --ff-only origin main`, which fast-forwarded from `0f80bfa` to `ea4eaae`. This is an owner-run local result, not a result executed by this session or a hosted Actions run.
- Safety: documentation-only. No application source, credentials, owner-local files, databases/WAL/SHM, corporate-action catalogue, settings, model artifacts, runtime, training or trading state changed. No live orders were placed.


## PR #238 — docs: finalize current-main VMware evidence checkpoint
- Merged (UTC): 2026-12-21 02:15:36 UTC
- Merge commit: [2f52e2a](https://github.com/NOMORE-M/crypto-ai-trader/commit/2f52e2a828377e26ccc5892eb8641605628875b4)
- Pull request: [#238](https://github.com/NOMORE-M/crypto-ai-trader/pull/238)
- Summary: synchronized the README checkpoint to PR #237's exact merge commit, consolidated duplicate owner VMware validation evidence and removed duplicated branch auto-deletion wording.
- Validation: documentation-only review of the previously supplied owner terminal output and verified PR #237 merge metadata. No new Python behaviour tests or fresh VMware run were claimed.
- Safety: no application source, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.

## PR #239 — fix: reject partial Spot flow feature windows
- Merged (UTC): 2026-12-21 02:26:41 UTC
- Merge commit: [b4b74ab](https://github.com/NOMORE-M/crypto-ai-trader/commit/b4b74ab275c2f782950c870698fd2a886d6471bc)
- Pull request: [#239](https://github.com/NOMORE-M/crypto-ai-trader/pull/239)
- Summary: made Spot-flow quote imbalance, buyer fraction and trade-count features fail closed when any selected completed bucket contains missing, malformed or negative required values. Bumped market-feature definition compatibility from v10 to v11; v10 artifacts remain readable for audit but are ineligible for current routing/promotion.
- Regression evidence: test-first commits added missing-notional assertions before the implementation change, followed by parametrized missing, malformed and negative notional/count cases. The pre-fix partial-window values were statically traced from the calculation path, not executed.
- Owner VMware validation on exact tested PR head `8997d7dc5e027e0ef2ce146e95a7c5d63372323e` (Python 3.12.3): Ruff **All checks passed**; mypy **no issues in 14 source files**; pytest **566 passed, 1 skipped, 0 failed in 55.22s**; coverage **82%** (11,199 statements). The one skip is the optional read-only Binance integration at `tests/test_market_intelligence.py:3075`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. This is owner-supplied local test evidence, not a hosted Actions result.
- Safety: no live execution, order/risk policy, database migration or owner-local data changes. No live orders were enabled or placed.

## PR #240 — docs: record PR #239 validation and merge checkpoint
- Merged (UTC): 2026-12-21 02:28:49 UTC
- Merge commit: [37a0b45](https://github.com/NOMORE-M/crypto-ai-trader/commit/37a0b4560336a5f1d3a76b152d25a5387b16a433)
- Pull request: [#240](https://github.com/NOMORE-M/crypto-ai-trader/pull/240)
- Summary: updated the README, change history and handover with PR #239's exact-head VMware validation, merge commit, v11 compatibility state and automatic branch deletion; corrected the stale pending-validation checkpoint.
- Validation: documentation-only review against owner-supplied terminal output and verified GitHub PR/commit/branch metadata. No Python behaviour tests or fresh VMware run were claimed.
- Safety: no application source, credentials, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.

## PR #241 — docs: finalize PR #240 merge and next owner-data gate
- Merged (UTC): 2026-12-21 02:32:21 UTC
- Merge commit: [caf054d](https://github.com/NOMORE-M/crypto-ai-trader/commit/caf054de0ba5a7e69934189557cdc6970b0b8cc9)
- Pull request: [#241](https://github.com/NOMORE-M/crypto-ai-trader/pull/241)
- Summary: corrected PR #240's merge metadata, clarified that PR #239 is the latest code-bearing merge while PR #241 is the latest repository tip, and replaced stale duplicate-collector wording with the remaining owner-data acceptance gates for issue #94.
- Validation: documentation-only review against verified PR #240/#241 metadata, branch inventory, issue #94 and the existing point-in-time quote collection and evaluation implementation. No Python behaviour tests or fresh VMware run were claimed.
- Safety: no application source, credentials, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.

## PR #242 — docs: record PR #241 merge metadata and owner sync checkpoint
- Merged (UTC): 2026-12-21 02:33:16 UTC
- Merge commit: [19b2e54](https://github.com/NOMORE-M/crypto-ai-trader/commit/19b2e545d7e7da99094d9da68c5da3923f996a0c)
- Pull request: [#242](https://github.com/NOMORE-M/crypto-ai-trader/pull/242)
- Summary: recorded PR #241's exact merge timestamp and commit, and synchronized the README/handover checkpoint to current `main`.
- Validation: documentation-only review against verified GitHub PR metadata and the owner-supplied VMware validation for the preceding code PR. PR #242's Python 3.11/3.12 quality jobs, change-history check and merge-history finalizer reported failures; log retrieval returned 404, so the cause is unresolved. No Python behaviour tests or fresh VMware run are claimed.
- Safety: no application source, credentials, owner-local files, databases/WAL/SHM, catalogue, settings, model artifacts, runtime, training or trading state changed.
## PR #243 — docs: finalize PR #242 metadata and record stopped runtime check
- Merged (UTC): 2026-12-21 02:45:00 UTC
- Merge commit: [a69c8be](https://github.com/NOMORE-M/crypto-ai-trader/commit/a69c8be006a7054612d8e1fd3d18ee04fe49c2ee)
- Pull request: [#243](https://github.com/NOMORE-M/crypto-ai-trader/pull/243)
- Summary: correct PR #242's merge-history metadata, update the README/handover to current `main`, record the PR #242 Actions failure/log-access limitation without inferring a cause, and document the owner-confirmed absence of a running application process and completed PR #239 temporary-worktree removal.
- Validation: documentation-only review against verified GitHub PR #242 metadata and owner-supplied terminal output. PR #243's Python 3.11/3.12 quality jobs and change-history job reported failures with no step details; log retrieval returned `404 BlobNotFound`, so the cause is unresolved. No Python behaviour tests, fresh VMware test run, runtime API inspection, database access or catalogue inspection are claimed.
- Safety: no application source, owner-local files, credentials, databases/WAL/SHM, catalogue, runtime settings, model artifacts, training or trading state changed. No service was started and no live orders were enabled or placed.

## PR #244 — docs: finalize PR #243 merge metadata and current-main checkpoint
- Merged (UTC): 2026-12-21 02:46:37 UTC
- Merge commit: [ddbf4fd](https://github.com/NOMORE-M/crypto-ai-trader/commit/ddbf4fda6eed363d2bd6daa7e10d82d8ad6aac2c)
- Pull request: [#244](https://github.com/NOMORE-M/crypto-ai-trader/pull/244)
- Summary: record PR #243's verified merge timestamp and commit, synchronize README and handover to current `main`, and preserve the distinction between the latest code-bearing PR #239 and subsequent documentation-only merges.
- Validation: documentation-only review against verified GitHub PR #243 metadata, current repository state and owner-provided runtime/process output. No Python behaviour tests, fresh VMware test run or runtime start are claimed.
- Safety: no application source, owner-local files, credentials, databases/WAL/SHM, catalogue, runtime settings, model artifacts, training or trading state changed. No service was started and no live orders were enabled or placed.

## PR #245 — docs: finalize PR #244 merge metadata and current-main checkpoint
- Merged (UTC): 2026-12-21 02:47:36 UTC
- Merge commit: [d983802](https://github.com/NOMORE-M/crypto-ai-trader/commit/d98380213f9fc74269e7f0ac5ecdd62f4b3c8183)
- Pull request: [#245](https://github.com/NOMORE-M/crypto-ai-trader/pull/245)
- Summary: record PR #244's verified merge timestamp and commit, synchronize README and handover to current `main`, and note the unresolved hosted Actions failures without inferring their cause.
- Validation: documentation-only review against verified GitHub PR #244 metadata, current repository state and the previously supplied owner-runtime/process output. PR #244's Python 3.11/3.12 quality jobs and merge-history finalizer reported failures with no step details; log retrieval returned `404 BlobNotFound`. No Python behaviour tests, fresh VMware test run or runtime start are claimed.
- Safety: no application source, owner-local files, credentials, databases/WAL/SHM, catalogue, runtime settings, model artifacts, training or trading state changed. No service was started and no live orders were enabled or placed.

## PR #246 — docs: finalize PR #245 merge metadata and current-main checkpoint
- Merged (UTC): 2026-12-21 02:48:39 UTC
- Merge commit: [b8c2f45](https://github.com/NOMORE-M/crypto-ai-trader/commit/b8c2f452ea00244970df8a961363c54b4c2fb52a)
- Pull request: [#246](https://github.com/NOMORE-M/crypto-ai-trader/pull/246)
- Summary: record PR #245's verified merge timestamp and commit, synchronize README and handover to current `main`, and record the unresolved PR #245 hosted Actions failures without inferring their cause.
- Validation: documentation-only review against verified GitHub PR #245 metadata, the current repository and owner-provided process state. PR #245's Python 3.11/3.12 quality jobs, change-history check and merge-history finalizer reported failures with no step details. No Python behaviour tests, fresh VMware test run, runtime API inspection or service start are claimed.
- Safety: no application source, owner-local files, credentials, databases/WAL/SHM, catalogue, runtime settings, model artifacts, training or trading state changed. No service was started and no live orders were enabled or placed.

## PR #247 — docs: finalize PR #246 merge metadata and current-main checkpoint
- Merged (UTC): pending
- Merge commit: pending
- Pull request: [#247](https://github.com/NOMORE-M/crypto-ai-trader/pull/247)
- Summary: record PR #246's verified merge timestamp and commit, synchronize README and handover to current `main`, and record the unresolved hosted Actions failures without inferring their cause.
- Validation: documentation-only review against verified GitHub PR #246 metadata, the current repository state and owner-provided process check. PR #246's Python 3.11/3.12 quality jobs, change-history job and merge-history finalizer reported failures with no step details. No Python behaviour tests, fresh VMware test run, runtime API inspection or service start are claimed.
- Safety: no application source, owner-local files, credentials, databases/WAL/SHM, catalogue, runtime settings, model artifacts, training or trading state changed. No service was started and no live orders were enabled or placed.



## PR #249 — fix: preserve reduce-only protective exits across bid/ask spread
- Merged (UTC): 2026-12-21 03:27:54 UTC
- Merge commit: [02087ab](https://github.com/NOMORE-M/crypto-ai-trader/commit/02087ab17e03b9bfcb2f9291ac28de7b36bffd03)
- Pull request: [#249](https://github.com/NOMORE-M/crypto-ai-trader/pull/249)
- Summary: included the complete market-order risk pricing and Wilder-indicator changes from superseded PR #248, then corrected the spread interaction that rejected a valid reduce-only short BUY-to-cover. BUY market-order risk now uses ask and SELL uses bid when present (falling back to last price when a side quote is absent); RSI(14) and ATR(14) use Wilder smoothing; market-feature definition compatibility advances from v11 to v12. Reduce-only orders retain signed-position direction, positive existing exposure and maximum base-quantity checks, while avoiding a redundant comparison between executable side notional and last-marked exposure. Added deterministic indicator, quote-side and reduce-only regression tests. PR #248 was closed without merging after its VMware test exposed the protective-exit regression; PR #249 is the merged, validated replacement.
- Validation: owner VMware tested exact PR head `e4fb77fdb0c30605b1dd63db058835aca5494f09` on Python 3.12.3. Ruff: **All checks passed**. Strict mypy: **no issues in 14 source files**. Pytest: **570 passed, 1 skipped, 0 failed** in 42.08 seconds. Coverage: **82%** (11,206 statements; 1,962 missed). The one skip is `tests/test_market_intelligence.py:3105`, the optional read-only Binance integration requiring `BINANCE_PUBLIC_INTEGRATION=1`. The earlier PR #248 attempt had 568 passed, 1 failed, 1 skipped; its failure was `tests/test_trading_execution.py::test_short_stop_loss_triggers_buy_to_cover`, and the replacement regression passed on PR #249. No hosted Actions result is claimed.
- Safety: no secrets, owner-local files, runtime settings, databases, model artifacts or trading state changed. No service was started, no training was run, and no live orders were enabled or placed.


## PR #251 — fix: align market cost, risk and minimum-notional price bases (superseded)
- Merged (UTC): not merged
- Merge commit: none
- Pull request: [#251](https://github.com/NOMORE-M/crypto-ai-trader/pull/251) (closed, superseded by PR #252)
- Summary: proposed strict locked-book rejection, slippage-aware risk notional and minimum-notional checks against the simulated market execution price. The code changes and regressions are carried forward unchanged in PR #252; only the test import ordering was corrected after validation.
- Validation: owner VMware tested exact PR #251 head `bfcff28b2fe94a3c71cdcc3baa3db09f31d7a693` on Python 3.12.3. Ruff reported one `I001` import-order issue in `tests/test_learning_application.py`. The chained command stopped at Ruff; mypy and pytest were not run. No green result is claimed.
- Safety: no secrets, owner-local files, runtime settings, databases, model artifacts or trading state changed. No service was started, no training was run, and no live orders were enabled or placed.


## PR #252 — fix: align market cost and execution price bases
- Merged (UTC): 2026-12-21 03:43:52 UTC
- Merge commit: [762bf6f](https://github.com/NOMORE-M/crypto-ai-trader/commit/762bf6f61c635be1443a2ed3c9ed1128819baa71)
- Pull request: [#252](https://github.com/NOMORE-M/crypto-ai-trader/pull/252)
- Summary: carried forward the market-cost / risk / minimum-notional corrections from superseded PR #251 and corrected the test import order flagged by Ruff. Locked books now produce no round-trip cost estimate; configured paper slippage is conservatively included in market-order risk notional; market minimum-notional uses the simulated side-specific fill price including slippage; limit orders remain checked against their submitted limit price.
- Validation: owner VMware tested exact PR head `99d7fbf4cac358b3f562c532643409c00838497c` on Python 3.12.3. Ruff: **All checks passed**. Strict mypy: **no issues in 14 source files**. Pytest: **574 passed, 1 skipped, 0 failed** in 54.60 seconds. Coverage: **83%** (11,211 statements; 1,960 missed). The one skip is `tests/test_market_intelligence.py:3105`, the optional read-only Binance integration requiring `BINANCE_PUBLIC_INTEGRATION=1`. PR #251's earlier Ruff-only failure is documented separately; its chained command did not reach mypy or pytest.
- Safety: no secrets, owner-local files, runtime settings, databases, model artifacts or trading state changed. No service was started, no training was run, and no live orders were enabled or placed.

## PR #253 — docs: finalize PR #252 merge and owner validation
- Merged (UTC): 2026-12-21 03:46:10 UTC
- Merge commit: [251513e](https://github.com/NOMORE-M/crypto-ai-trader/commit/251513e7acd90c31980b10681adb0073b8adf494)
- Pull request: [#253](https://github.com/NOMORE-M/crypto-ai-trader/pull/253)
- Summary: recorded PR #252's verified merge metadata and exact-head owner VMware validation in the README, handover and feature/model analysis.
- Validation: documentation-only review against PR #252 metadata and the owner-supplied VMware transcript. No Python behaviour tests or fresh runtime/data evaluation are claimed.
- Safety: no application source, credentials, owner-local files, databases/WAL/SHM, catalogue, runtime settings, model artifacts or trading state changed.

## PR #254 — docs: finalize PR #253 merge metadata
- Merged (UTC): 2026-12-21 03:46:57 UTC
- Merge commit: [44c4b22](https://github.com/NOMORE-M/crypto-ai-trader/commit/44c4b221d6e14c771e3187de6bbfb818d2dcce75)
- Pull request: [#254](https://github.com/NOMORE-M/crypto-ai-trader/pull/254)
- Summary: recorded PR #253's verified UTC merge timestamp and squash commit, and updated the next-session handover/README checkpoint.
- Validation: documentation-only review against verified PR #253/#254 metadata. No Python behaviour tests or fresh runtime/data evaluation are claimed.
- Safety: no application source, credentials, owner-local files, databases/WAL/SHM, catalogue, runtime settings, model artifacts or trading state changed.

## PR #256 — docs: record owner sync and protective minimum-notional review
- Merged (UTC): 2026-12-21 03:52:21 UTC
- Merge commit: [bc183c4](https://github.com/NOMORE-M/crypto-ai-trader/commit/bc183c4eae354ee19416bdd6518d6b93001971a8)
- Pull request: [#256](https://github.com/NOMORE-M/crypto-ai-trader/pull/256)
- Summary: recorded the owner's fast-forward of the VMware checkout to `main` at `44c4b221d6e14c771e3187de6bbfb818d2dcce75`, preserved the four observed untracked owner files, finalized PR #254 metadata, and documented the statically traced protective-exit minimum-notional edge tracked in issue #255.
- Validation: documentation-only review against the owner-supplied terminal transcript, verified GitHub merge metadata and static source/test review. No new Python behaviour tests or runtime/data evaluation are claimed.
- Safety: no application source, credentials, owner-local files, databases/WAL/SHM, catalogue, runtime settings, model artifacts or trading state changed. All four untracked owner files were preserved.

## PR #257 — docs: finalize PR #256 merge metadata
- Merged (UTC): 2026-12-21 03:52:58 UTC
- Merge commit: [6087c3b](https://github.com/NOMORE-M/crypto-ai-trader/commit/6087c3b5f4ba24baf87f9e16a74b37d5aeb99722)
- Pull request: [#257](https://github.com/NOMORE-M/crypto-ai-trader/pull/257)
- Summary: recorded PR #256's verified UTC merge timestamp and squash commit in the change history and synchronized the latest README/handover checkpoint.
- Validation: documentation-only review against verified GitHub PR #256/#257 metadata. No Python behaviour tests or fresh runtime/data evaluation are claimed.
- Safety: no application source, credentials, owner-local files, databases/WAL/SHM, catalogue, runtime settings, model artifacts or trading state changed.

## PR #258 — docs: finalize PR #257 merge metadata
- Merged (UTC): 2026-12-21 03:53:35 UTC
- Merge commit: [c947954](https://github.com/NOMORE-M/crypto-ai-trader/commit/c947954315cbc500fda9851fce58f9584b1c685a)
- Pull request: [#258](https://github.com/NOMORE-M/crypto-ai-trader/pull/258)
- Summary: recorded PR #257's verified UTC merge timestamp and squash commit, and synchronized the README/handover documentation checkpoint.
- Validation: documentation-only review against verified PR #257/#258 metadata. No Python behaviour tests or fresh runtime/data evaluation are claimed.
- Safety: no application source, credentials, owner-local files, databases/WAL/SHM, catalogue, runtime settings, model artifacts or trading state changed.

## PR #259 — docs: finalize PR #258 merge metadata
- Merged (UTC): 2026-12-21 03:54:19 UTC
- Merge commit: [f156c07](https://github.com/NOMORE-M/crypto-ai-trader/commit/f156c071823df611d22160f15c6d8a8fee5204c1)
- Pull request: [#259](https://github.com/NOMORE-M/crypto-ai-trader/pull/259)
- Summary: recorded PR #258's verified UTC merge timestamp and squash commit, and synchronized README/next-session handover with the latest owner-sync checkpoint.
- Validation: documentation-only review against verified GitHub PR #258/#259 metadata and owner-supplied terminal output. No Python behaviour tests are claimed.
- Safety: no application source, credentials, owner-local files, databases/WAL/SHM, catalogue, runtime settings, model artifacts or trading state changed.

## PR #260 — fix: defer protective exits below minimum notional
- Merged (UTC): 2026-12-21 04:08:17 UTC
- Merge commit: [3b5ae67](https://github.com/NOMORE-M/crypto-ai-trader/commit/3b5ae671c4bafd786e65d641e041760791ae3523)
- Pull request: [#260](https://github.com/NOMORE-M/crypto-ai-trader/pull/260)
- Tested PR head: `695fb014ba50c9c8a2d9665e76c71efd01c52ee7`
- Summary: persist an observable deferred protective-exit state when the validated side-specific simulated execution price is unavailable or protected notional is below the venue minimum. Latch the original trigger, do not create repeated rejected orders while blocked, and automatically retry using the same validated quote snapshot when executable. Add additive migration, reconciliation checks and portfolio API details. Each protective fill atomically decrements only the protected tranche.
- Owner VMware validation (Python 3.12.3): `ruff check src tests` — **All checks passed**; strict `mypy` — **Success: no issues found in 14 source files**; full `pytest --cov=crypto_trader --cov-report=term-missing` — **577 passed, 1 skipped, 0 failed** (578 collected) in 55.91 seconds; coverage **82%** (11,286 statements; 1,977 missed). The single skip is `tests/test_market_intelligence.py:3105`, the optional read-only Binance integration check gated by `BINANCE_PUBLIC_INTEGRATION=1`. The tested PR head exactly matched the final PR head.
- Regression coverage: LONG/SHORT deferral, slippage, partial protected quantity and sequential protective fills, repeated polls without new orders, restart persistence, recovery after price rebound, legacy schema migration, reconciliation and portfolio API visibility.
- Safety: paper-only. No venue minimum, risk limit, position sizing or live-execution boundary is weakened. The owner's four untracked files shown before the run were left untouched; no owner-local database, catalogue, credentials, model artifacts or trading state was accessed or changed.


## PR #261 — docs: finalize PR 260 validation and merge record
- Merged (UTC): 2026-12-21 04:10:36 UTC
- Merge commit: [3c11d00](https://github.com/NOMORE-M/crypto-ai-trader/commit/3c11d00e1280e0410d13f8c698f42e1d7574350d)
- Pull request: [#261](https://github.com/NOMORE-M/crypto-ai-trader/pull/261)
- Summary: finalized PR #260's exact-head VMware validation and verified merge metadata across the README, change history, next-session handover and deep feature/model analysis.
- Validation: documentation-only review against the owner-supplied PR #260 VMware transcript and verified GitHub metadata. No Python behaviour tests, runtime checks or data evaluation were run for this PR.
- Safety: only README and documentation files changed. No application source, owner-local files, credentials, databases/WAL/SHM, catalogue, runtime settings, model artifacts or trading state changed.

## PR #262 — docs: record PR 261 merge metadata
- Merged (UTC): 2026-12-21 04:11:53 UTC
- Merge commit: [c017817](https://github.com/NOMORE-M/crypto-ai-trader/commit/c0178179bbc970fe4796615b4130caad95ba96b4)
- Pull request: [#262](https://github.com/NOMORE-M/crypto-ai-trader/pull/262)
- Summary: recorded PR #261's verified merge timestamp and squash commit, added PR #261 to the README's documentation-only follow-up list, and updated the next-session handover.
- Validation: documentation-only content/link review against verified GitHub PR #261/#262 metadata. No Python behaviour tests, runtime checks or data evaluation are claimed.
- Safety: only README and documentation files changed. No application source, owner-local files, credentials, databases/WAL/SHM, catalogue, runtime settings, model artifacts or trading state changed.


## PR #264 — fix: use execution quote for market-order risk checks (21 December 2026)

- Merged (UTC): 2026-12-21 04:44:13 UTC
- Merge commit: [dbd66bae46e3942873b6c686c944fa8ac5dbbe56](https://github.com/NOMORE-M/crypto-ai-trader/commit/dbd66bae46e3942873b6c686c944fa8ac5dbbe56)
- Pull request: [#264](https://github.com/NOMORE-M/crypto-ai-trader/pull/264)
- Tested PR head: `9b5a3ce5d4ca00ec1b734812a103c07259040805`
- Branch: `fix/reuse-validated-ticker-for-order-risk-20261221` (automatically deleted after merge)
- Corrected source commit after first VMware F821 diagnostic: `7b9d92914bd9e78552ca8e375044a14a722e595e`
- Summary: the paper execution path previously fetched a ticker to validate and price an order, then the independent risk manager fetched a second ticker for notional limits. A market move between those reads could let risk approve using a lower quote while the matcher filled against the first, higher quote. The risk manager now accepts an optional already-validated ticker; new-order and resumed-open-order paths pass the exact quote used for matching. Standalone callers still fetch and validate their own quote. Three regression tests cover immediate orders, partially filled orders resumed at a changed quote, and a supplied quote that violates the risk manager's own maximum-age limit.
- Owner VMware validation (Python 3.12.3, exact tested head matching final PR head): Ruff output **All checks passed**; strict mypy **Success: no issues found in 14 source files**; pytest **580 passed, 1 skipped, 0 failed** (581 collected) in 41.68 seconds; coverage **83%** (11,286 statements; 1,974 missed). The one skip is `tests/test_market_intelligence.py:3105`, the optional read-only Binance integration check gated by `BINANCE_PUBLIC_INTEGRATION=1`. The terminal transcript's prompt line showed the pytest invocation, while the supplied output also contained the clean Ruff and mypy result lines.
- Hosted Actions: PR quality and change-history jobs, and the post-merge history finalizer, were reported failed with no runner allocated and no steps listed. They did not produce test output and were not substituted for owner VMware acceptance.
- Safety: paper-only. No live credentials, live order APIs, owner-local data, SQLite/WAL/SHM, catalogue, model artifacts or trading state were accessed or changed. No backtest, training or profitability claim is made.

## PR #265 — docs: finalize PR 264 validation and merge record

- Merged (UTC): 2026-12-21 04:47:23 UTC
- Merge commit: [0a89b0bbce9d3b421b3bd8d5dc06e466d9d5295b](https://github.com/NOMORE-M/crypto-ai-trader/commit/0a89b0bbce9d3b421b3bd8d5dc06e466d9d5295b)
- Pull request: [#265](https://github.com/NOMORE-M/crypto-ai-trader/pull/265)
- Summary: recorded PR #264's verified squash-merge metadata and exact-head owner VMware result after its automated merge-history finalizer failed before allocating a runner; synchronized the README, handover and feature/model audit with the merged risk/fill quote correction and remaining issue #94 gates.
- Validation: documentation-only review against PR #264 metadata, exact tested head, owner-supplied terminal transcript and current repository content. No Python behaviour tests, owner runtime checks or data evaluation are claimed.
- Safety: documentation only. No application source, owner-local files, credentials, databases/WAL/SHM, catalogue, runtime settings, model artifacts or trading state changed.

## PR #266 — docs: finalize PR 265 merge record

- Merged (UTC): pending
- Merge commit: pending
- Pull request: [#266](https://github.com/NOMORE-M/crypto-ai-trader/pull/266)
- Summary: record PR #265's verified merge timestamp and squash commit after its own automatic merge-history finalizer failed without allocating a runner; note the recurring hosted-runner issue while preserving PR #264's owner VMware result as the code acceptance evidence.
- Validation: documentation-only review against verified PR #265 metadata, main SHA, merge timestamp and change-history content. No Python behaviour tests, runtime checks or owner-data evaluation are claimed.
- Safety: documentation only. No application source, owner-local files, credentials, databases/WAL/SHM, catalogue, runtime settings, model artifacts or trading state changed.

## PR #268 — feat: add graceful dashboard disconnect control
- Merged (UTC): 2026-12-21 12:55:28
- Merge commit: `2e02b95a8778d3214ab23d23b89e210d33bd8b53`
- Pull request: [#268](https://github.com/NOMORE-M/crypto-ai-trader/pull/268) (merged)
- Tested PR head: `51c52146dcc4dd88a8105838b1c53fabe43ffc23`
- Branch: `feat/dashboard-graceful-disconnect-20261221` (merged)
- Summary: add an always-visible, confirmed dashboard Disconnect action backed by a loopback-only same-origin POST endpoint. The stop request is marshalled safely from the HTTP worker thread to the scheduler event loop; the active cycle and existing background cleanup complete before the runtime closes the dashboard and stores. Add regression tests for rejected origins, accepted and duplicate stop requests, graceful completion and the non-running response.
- Validation: owner VMware, exact tested PR head `51c52146dcc4dd88a8105838b1c53fabe43ffc23`, Python 3.12.3: `ruff check src tests` passed (`All checks passed!`); `mypy` passed (`Success: no issues found in 14 source files`); `pytest --cov=crypto_trader --cov-report=term-missing` completed **581 passed, 1 skipped in 45.02s**; total coverage **83%**. The sole skip is the opt-in read-only Binance public integration check requiring `BINANCE_PUBLIC_INTEGRATION=1`. GitHub Actions jobs reported failure with `runner_id=0` and no steps (runner allocation); they did not execute tests and are not substituted for the owner VMware evidence.
- Safety: paper-only. The action does not kill a PID, force-close SQLite, delete paper positions, change settings, enable training or enable live trading. It stops protective-exit monitoring while the application is disconnected; recorded paper positions remain stored. No owner-local files or databases were accessed or modified by the repository change.



## 2026-12-22 — repository, model and exchange audit (documentation PR)

- Audited main `525e886b0dcd073f1e4b9399e8afab8f5e2cb9af`, including all 53 tracked paths, full README/local references, open PR #270, issue #94, and market-feature, label, split, model-calibration, risk and paper-execution call paths.
- Added `docs/AUDIT_INVENTORY_2026-12-22.md` describing the executable path, current unfinished work, audited calculations, safety limitations and continuation order.
- Added `docs/research/2026-12-22_model_strategy_exchange_audit.md` with same-day source review of official Binance Spot REST/trading/filter documentation, Binance Australia disclosure, ASIC 26-055MR and published market-predictability / overfitting / calibration research.
- Identified a material risk limitation: daily loss gating currently uses realised P&L only and does not include open-position intraday unrealised losses (`ai_prediction_decision.py:722-725`; paper mark-to-market path `trading_execution.py:1387-1423)). No runtime fix is included; a persisted UTC-day equity baseline and rollover/restart tests are required before live execution.
- Confirmed the exchange layer remains public-data-only; private account/order endpoints, a portable exchange execution interface, authenticated Binance Spot adapter and account reconciliation remain unfinished.
- PR #270 remains independently open/draft for owner VMware validation. No tests were run for this documentation change; no test-pass claim is made.


## 2026-12-22 — daily mark-to-market loss risk fix (pending VMware validation)

- Reproduced the defect by source inspection and added a regression before implementation: at equity 9,400 against a 10,000 daily baseline with zero realised P&L, the old gate checked only realised P&L and would not trigger the 5% daily limit (the regression was not executed in this remote environment).
- Added `PortfolioRiskSnapshot.daily_starting_equity`; `IndependentRiskManager` now evaluates `equity - daily_starting_equity` against the configured daily-loss fraction of starting equity.
- Added persistent `paper_daily_equity` keyed by quote asset and UTC date. The paper runtime captures the baseline once before refreshing current marks, and reuses it through subsequent checks and process restarts. If the runtime was idle across midnight, movement since the previous persisted mark is conservatively counted at the next check.
- Added `test_independent_risk_manager_rejects_unrealised_daily_loss`, `test_daily_equity_loss_baseline_rolls_over_and_survives_restart`, and updated the reduce-only regression to show a position can still be reduced after daily loss.
- **Validation:** no test suite was executed remotely. Await exact-head owner VMware output. Live trading remains disabled; this code change does not add a live exchange adapter.


## PR #273 — dashboard Logs, daily mark-to-market risk and Spot exchange adapter (pending VMware)

- Pull request: [#273](https://github.com/NOMORE-M/crypto-ai-trader/pull/273), targeting `main`.
- Branch: `feat/platform-independent-spot-exchange-20261222`.
- Includes the work from draft PR #270: a bounded thread-safe application log buffer, read-only loopback `GET /api/logs`, recent Logs dashboard page, severity filter and log endpoint/UI tests. The buffer is process-local and resets on restart.
- Includes the audit and primary-source research from PR #271: `docs/AUDIT_INVENTORY_2026-12-22.md` and `docs/research/2026-12-22_model_strategy_exchange_audit.md`.
- Includes the daily-loss fix from PR #272: persisted `paper_daily_equity` keyed by quote asset and UTC date; risk compares total equity to its day baseline; tests cover unrealised loss, rollover/restart and reduce-only behavior.
- Adds `crypto_trader.exchanges.base` normalized ExchangeAdapter/account/order/rules/fees/rate-limit/error contracts, plus paper and mock implementations.
- Adds an isolated Binance Spot adapter using official REST API routes for account, symbol metadata/filter snapshots, current account commission, order query/create/cancel/open-orders and server time. Client order IDs are persisted before POST; ambiguous mutation outcomes are queried and never blindly re-posted. The adapter defaults to read-only, and every Binance unit test uses `httpx.MockTransport`. No real key, authenticated request, testnet, or live order was used.
- Remaining exchange limitations: no production `LocalExchangeState` implementation or application runtime wiring; no owner-account permission/region check; dynamic/account-dependent filters are not all preflighted locally; commission discounts/actual account fee tier are unverified. Live trading remains blocked.
- Validation: no Ruff, mypy or pytest was run remotely. Await the owner's full VMware output for the final integration head; no pass/fail count is claimed.


## 2026-12-22 — owner VMware lint feedback and formatting correction (PR #273)

- Initial owner run used Python 3.12.3 at commit `7cd2e785f3b6b320fcc3aed184ef605de1c60045`.
- `ruff check src tests` returned 72 findings: import sorting/unused imports, `Sequence` imports from `typing`, and E501 line-length violations across the new exchange adapters and tests.
- Because the submitted command chains with `&&`, mypy and pytest did **not** execute in that run.
- Corrected the reported import and line-length issues in commits `2d2e1982e103f12f2f4948d5a3a10ebfb52924b7` and `4c88e719db5874bae883aea9b8eabaf7ecfd762c`. A source-level scan confirmed no lines above the configured 100-character limit in the six affected files; this is not claimed as an executed Ruff pass.
- **Next validation:** pull the current branch head and rerun `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing`. No pass/fail result for the rerun is available yet.


## 2026-12-22 — PR #274 merged into integration branch

- PR #274 (`fix/binance-spot-mypy-20261222`) was validated by the owner on exact head `881134c3f776d3e657a42fe00879b6fa0e0a1af5`: Ruff passed, mypy reported no issues in 20 source files, and pytest reported 595 passed / 1 skipped with 81% total coverage. Mypy was run separately; both invocations referenced the same unchanged commit.
- PR #274 fixes nested package imports and strict typing in the Binance adapter, corrects missing commas in two SQLite execute calls, and adds a journal status update regression test.
- Merged PR #274 into PR #273 as squash commit `ad4a70543c94fdc87a076e6ad1742491ebde9a24`. That commit becomes the PR #273 branch head at this checkpoint.
- **Pending:** rerun the complete Ruff + mypy + pytest command on the merged PR #273 head before merging PR #273. The PR #274 test output is not treated as validation of the merged integration tree.


## 2026-12-22 — owner rerun of merged PR #273 integration head

- Exact branch head: `e74ae0ead012f35cd40b03d1438ecef96efac7ab`; Python 3.12.3.
- Owner reports `ruff check src tests` passed.
- Owner reports `pytest --cov=crypto_trader --cov-report=term-missing`: 595 passed, 1 skipped in 42.30s; total coverage 81%.
- The pasted command did not include `mypy`; it was not run on this exact integration head. Previous successful mypy result was on PR #274 pre-merge head `881134c3f776d3e657a42fe00879b6fa0e0a1af5`.
- **Pending:** run `mypy` on unchanged `e74ae0e`. Do not merge PR #273 until this result is green.


## 2026-12-22 — mypy confirmed on PR #273 docs-only successor

- Owner reports `mypy` success (`Success: no issues found in 20 source files`) on exact head `ade3b1f7d3c023b09b574e36cd4cf552acc97440`.
- Ruff passed and pytest reported 595 passed / 1 skipped, 81% coverage on parent `e74ae0ead012f35cd40b03d1438ecef96efac7ab`.
- The e74→ade commit changed only README and docs handover/history; no source or test code changed.
- **Final acceptance:** rerun the complete Ruff + mypy + pytest command on the current updated PR #273 head. No further docs edits should follow that run before merge.

## 2026-12-22 — PR #273 merged after exact-head VMware acceptance

- PR #273 `Integrate dashboard logs, daily equity risk stop and Spot exchange adapters` was squash-merged into `main` as `460b6e31aa71e90b41cc4e074623be19ea30d3a3`; validated PR head was `d03cb08e6dff1c07f466a4b3cf8d5c2eedb4c90e`.
- Owner VMware, Python 3.12.3: Ruff passed; mypy reported no issues in 20 source files; pytest reported 595 passed / 1 skipped in 40.38s, 81% total coverage. The one skip was the optional read-only public Binance integration test.
- PR #274 had already been squash-merged into the integration branch and its corrected Binance imports, strict typing, SQLite journal/halt SQL calls and regression test were included in the final PR #273 run.
- PRs #270, #271 and #272 were closed as superseded by #273. No claim is made that their unmerged branch refs were deleted.

## 2026-12-22 — PR #275 point-in-time spread timestamp integrity (merged)

- Branch `audit/issue94-spread-acceptance-20261222`; based on merged PR #273 main commit `460b6e31aa71e90b41cc4e074623be19ea30d3a3`.
- `SpotMicrostructureFeatureProvider` previously trusted `quote_observed_at_ms` for broad REST snapshots and WebSocket flow buckets. Broad REST bookTicker has no per-row exchange event timestamp; a mismatched payload copy could incorrectly make an old stored snapshot appear fresh.
- For `spot_quote_snapshot_<timeframe>`, freshness now uses `MarketObservation.observed_at` as authoritative local receive time. For WebSocket flow buckets, a quote-specific receive time later than the envelope's last event receive time is rejected. Same-instrument identity, feature cutoff, two-bar age and positive bid<ask rules are preserved.
- Added regressions for a stale snapshot with a falsely current payload timestamp and a WebSocket quote timestamp later than its containing observation receive time.
- Bumped `_MARKET_FEATURE_DEFINITION_VERSION` from 12 to 13; v12 artifacts remain readable for audit but are incompatible with current promotion/routing. Corrected the legacy mismatch assertion to `expected=13, actual=12`.
- **VMware acceptance:** on the combined code/test tree `e5da3d910dd1b061002778d9c1a104a98f63118c` (original validated commit `3c192a18073cf09f0eb61c015de0d97207676c8f`), Ruff passed, mypy reported no issues in 20 source files, and pytest reported 599 passed / 1 skipped in 51.01s; total coverage was 82%. The skip was the optional public read-only Binance integration test requiring `BINANCE_PUBLIC_INTEGRATION=1`.
- PR #275 merged into `main` as `aec6cb9ae31fef1793163c42690b20d123ee5166`. No owner-local database, catalogue, settings or model artifact was accessed or modified.

## 2026-12-22 — PR #276: Binance Spot startup reconciliation and reduce-only exits (VMware validated; merge pending)

- Pull request: [#276](https://github.com/NOMORE-M/crypto-ai-trader/pull/276), branch `fix/binance-spot-startup-reconciliation-20261222`. Rebased onto PR #275 merge commit `aec6cb9ae31fef1793163c42690b20d123ee5166`; the rebased commit `edca479724333c5a1fd8aa93993e8e59438df1b7` has the identical validated Git tree SHA `e5da3d910dd1b061002778d9c1a104a98f63118c`.
- Per-process readiness starts false. A first new Spot order requires a consistent authenticated account snapshot against injected local balances, tracked positions and open orders. Missing local state or any mismatch blocks new mutations.
- Spot SELL requests must carry the shared `reduce_only=True` intent. The adapter rejects reduce-only buys, requires a positive local long position and quantity no greater than that position, then submits a standard Spot SELL without a non-existent Binance Spot `reduceOnly` wire field. Existing free-base balance, exchange filters and fee checks remain active.
- Added mock HTTP regressions for missing startup state, valid locally bounded sell, excessive sell and ambiguous-timeout restart recovery.
- The injected `LocalExchangeState` is assumed to represent the complete account balance set and tracked Spot positions. A production provider and application runtime wiring remain absent; the app remains paper-only and credentials blank.
- Official API references and source-path reasoning are in `docs/research/2026-12-22_binance_spot_order_safety.md`. No account, key, testnet, private request or order was used.
- **VMware acceptance:** owner ran Ruff, mypy and pytest on the identical combined source/test tree. Ruff passed; mypy had no issues in 20 source files; pytest reported 599 passed / 1 skipped in 51.01s; 82% total coverage. The skipped test was optional read-only Binance public integration. The documentation updates in this commit do not change Python source/test files.

## 2026-12-22 — post-merge VMware acceptance and audit checkpoint (both audit PRs merged)

- [PR #275](https://github.com/NOMORE-M/crypto-ai-trader/pull/275) merged as `aec6cb9ae31fef1793163c42690b20d123ee5166`; [PR #276](https://github.com/NOMORE-M/crypto-ai-trader/pull/276) merged as `27412c9db6a9513c0450901837ccd8470f00f362`.
- Owner VMware run on Python 3.12.3 for the combined code/test tree: Ruff all checks passed; mypy no issues in 20 source files; pytest 599 passed / 1 skipped in 51.01s; 82% total coverage (12,529 statements, 2,314 missed). All command exit statuses were zero.
- The skipped test is the opt-in read-only public Binance integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. It was not run. No account credentials, testnet, private endpoint or order were used.
- After #275 merged, #276 was rebased onto the new main commit without changing the validated Git tree; all 37 Python source/test files stayed byte-identical. Both PR branches were automatically removed on merge.
- Issue #94 remains open for owner-local quote continuity, selected-signal spread coverage and corporate-action eligibility. No new held-out model accuracy or profitability claim is made.
- Remaining live-readiness work: production durable `LocalExchangeState`, application runtime wiring, complete dynamic/account-specific symbol filters and fee treatment, absolute quantity cap, 90-day paper soak and account-specific permission review. Keep live mode disabled.
- Three older non-main branches remain and were not deleted: `docs/2026-12-22-audit-research-inventory`, `feat/dashboard-log-tab-20261222`, and `fix/daily-mark-to-market-loss-20261222`. The available GitHub connector has no delete-ref operation.

## PR #277 — docs: finalize audit merges and VMware acceptance checkpoint

- Documentation-only PR [#277](https://github.com/NOMORE-M/crypto-ai-trader/pull/277), branch `docs/2026-12-22-final-merge-checkpoint`.
- Refreshes README Progress / Next, audit inventory, next-session handover and Spot safety research after PRs #275 and #276 merged.
- Records the owner-provided VMware result: Ruff passed; mypy no issues in 20 source files; pytest 599 passed / 1 skipped in 51.01s; 82% total coverage; all three command statuses were zero.
- Corrects the prior Spot safety research note, which said its tests were unrun before the owner supplied the full result.
- A tree comparison against current `main` confirmed all 37 Python source/test files are unchanged in PR #277. The source/test tree already passed the full suite in VMware; this PR is documentation-only.
- Remaining issue #94 owner-data gates and live-readiness blockers are documented. Three older branch refs are still present because the available GitHub connector does not support delete-ref operations.

## PR #278 — docs: refresh current-main compatibility and owner-data continuation status

- Documentation-only PR on branch `docs/2026-12-22-refresh-live-roadmap-status`.
- Corrects stale references that still described PR #275 as pending and market-feature definition v13 as proposed, after PRs #275/#276 and documentation PR #277 had already merged.
- Synchronizes README compatibility versions, development policy, issue #94 status, paper runbook, corporate-action catalogue version context, deep feature/model analysis, current audit inventory and next-session handover.
- Reiterates that the v13 change is an input-integrity correction, not a model-performance improvement; selected-signal spread coverage and owner-local corporate-action completeness are still unresolved.
- No Python source, tests, SQLite data, catalogue or runtime settings are modified. This documentation-only PR does not require a new Python behavior test run.

## PR #279 — feat: add read-only broad quote snapshot batch-cadence diagnostics

- **Merged (UTC):** 2026-12-21 22:56:22 UTC (22 December 2026, 09:56:22 Sydney).
- **Merge commit:** [ccfd747](https://github.com/NOMORE-M/crypto-ai-trader/commit/ccfd74713bda7a3edc3d4803751068d8c8903d37).
- **Pull request:** [#279](https://github.com/NOMORE-M/crypto-ai-trader/pull/279).
- Adds opt-in `coverage --include-quote-batch-cadence`, which implies existing quote continuity/observation reporting.
- Aggregates broad `spot_quote_snapshot_<timeframe>` datasets by source, schema and stored `bucket_start_ms`, reporting batch row count, distinct instruments/symbols, missing/duplicate identities, distinct local receive times and offsets from the bucket start.
- Reports per-UTC-day batch totals and row/instrument count distributions, aligned expected/missing slots and individual inter-batch gaps. Latest ticker inventory is a cardinality reference only, not an exact historical universe manifest.
- Keeps the query read-only. Synthetic regression coverage includes malformed/fractional bucket keys and unchanged fixture database bytes, size and mtime.
- Corrects SQLite coercion in both quote-continuity and batch-cadence queries: only JSON-integer `bucket_start_ms` values are valid; fractional JSON numbers remain invalid instead of being truncated.
- **Owner VMware validation (combined integration head):** tested head `7964281346b4e5c6736c7ddbbadac7859fde1a8c`, Python 3.12.3. Ruff passed; mypy reported no issues in 20 source files; pytest reported **601 passed, 1 skipped, 0 failed in 55.61s**; coverage was **82%**. The skip is the optional read-only Binance public integration test. GitHub confirms the merged `main` tree is identical to the tested Git tree.
- This diagnostic does not establish feature-cutoff freshness, valid spread evidence for every selected signal, or an exact historical universe manifest. Issue #94 owner-data acceptance remains open; no training/backfill was performed.

## PR #280 — feat: configure independent paper risk limits

- **Merged (UTC):** 2026-12-21 22:56:41 UTC (22 December 2026, 09:56:41 Sydney).
- **Merge commit:** [ec307f8](https://github.com/NOMORE-M/crypto-ai-trader/commit/ec307f8b3ca442da8f332d747eafe5023efea4aa).
- **Pull request:** [#280](https://github.com/NOMORE-M/crypto-ai-trader/pull/280).
- Moves the paper engine's existing hard-risk defaults into validated `PaperExecutionConfig` fields loaded from environment variables and the dashboard settings catalog.
- Exposes maximum order notional (default 1,000 quote units), maximum per-instrument marked exposure fraction (0.25), maximum portfolio marked exposure fraction (0.60), maximum daily equity loss fraction (0.05) and peak-to-current drawdown fraction (0.15).
- Preserves existing defaults and programmatic `RiskLimits` injection precedence. These settings apply to paper mode and do not complete live risk integration or add an absolute base-quantity cap.
- Rejects Python booleans in integer/float configuration slots, including max open positions, market-price age, paper ticker age and order expiry.
- **Owner VMware validation (exact PR head):** `7964281346b4e5c6736c7ddbbadac7859fde1a8c`, Python 3.12.3. Ruff: **All checks passed**; mypy: **Success: no issues found in 20 source files**; pytest: **601 passed, 1 skipped, 0 failed in 55.61s**; coverage **82%** (12,633 statements; 2,312 missed). The single skip is `tests/test_market_intelligence.py:3170`, the optional read-only Binance public integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`.
- The final `main` merge commit has the exact same Git tree SHA as the tested commit: `0bf85c9bca58cd6e9bf055e0fc21ae9256aeea7d`. PR #279 was merged first as a merge commit, preserving its branch ancestry.
- Earlier attempts on this integration branch stopped at a Ruff B905 finding and then at a missing local Ruff executable; both blockers were resolved before the passing exact-head run. The merge decision is based on the complete successful VMware output above.
- Hosted Actions quality jobs for the two merge pushes reported failure with no executed step details; these were not treated as test evidence. The owner VMware run is the authoritative validation record.
- Binance Spot remains isolated from the application runtime. No live orders, credentials, testnet, authenticated account request, or exchange login were used. Live trading remains locked.


## PR #281 — docs: finalize PR #279/#280 validation and merge record

- **Merged (UTC):** 2026-12-21 22:59:45 UTC (22 December 2026, 09:59:45 Sydney).
- **Merge commit:** [5380cfc](https://github.com/NOMORE-M/crypto-ai-trader/commit/5380cfcdd8a72c915a5435ab49c26208fb9b7ed4).
- **Pull request:** [#281](https://github.com/NOMORE-M/crypto-ai-trader/pull/281).
- Documentation-only post-merge checkpoint: records PR #279/#280 merge metadata, the exact owner VMware test results and the verified identity of the PR #280 merge tree and tested integration tree.
- Refreshes README Progress / Next, the repository audit inventory and next-session handover to show PRs #279 and #280 as merged and to continue issue #94 owner-data acceptance.
- No production source, tests, runtime settings, credentials, databases, WAL/SHM, catalogues, model artifacts, paper ledger or trading state are changed. No Python behavior tests are claimed for this documentation-only PR.

## PR #282 — docs: finalize PR #281 merge metadata and current-main checkpoint

- **Merged (UTC):** 2026-12-21 23:02:06 UTC (22 December 2026, 10:02:06 Sydney).
- **Merge commit:** [6fa235a](https://github.com/NOMORE-M/crypto-ai-trader/commit/6fa235a3fb43525bf7114fe981c40ebc615aab51).
- **Pull request:** [#282](https://github.com/NOMORE-M/crypto-ai-trader/pull/282).
- Documentation-only follow-up: records PR #281's actual merge timestamp and commit, updates the current `main` tip and clarifies that the later documentation-only merge preserves all 37 source/test blobs from the exact VMware-tested PR #280 integration tree.
- No production source, tests, runtime settings, owner-local data, credentials or trading state are changed. No Python behavior tests are claimed.

## PR #283 — docs: finalize PR #282 merge metadata and current-state handover

- **Merged (UTC):** 2026-12-21 23:03:28 UTC (22 December 2026, 10:03:28 Sydney).
- **Merge commit:** [bc9b614](https://github.com/NOMORE-M/crypto-ai-trader/commit/bc9b614518cca93902e1050a51ba852b1635bc96).
- **Pull request:** [#283](https://github.com/NOMORE-M/crypto-ai-trader/pull/283).
- Documentation-only follow-up: records PR #282 merge metadata and removes stale point-in-time `main` SHA references from the current README/audit/handover status while preserving the verified PR #280 source/test validation checkpoint.
- No production source, tests, runtime settings, owner-local data, credentials or trading state are changed. No Python behavior tests are claimed.


## PR #284 — docs: record owner quote-cadence audit and refresh issue #94 handover

- **Merged (UTC):** 2026-12-21 23:37:15 UTC (22 December 2026, 10:37:15 Sydney).
- **Merge commit:** [3c8eb1f](https://github.com/NOMORE-M/crypto-ai-trader/commit/3c8eb1f3d463568cc53c723b69c5ee3ae3fd2435).
- **Pull request:** [#284](https://github.com/NOMORE-M/crypto-ai-trader/pull/284).
- Records the owner's read-only 21 December UTC broad quote continuity/batch-cadence report supplied on 22 December: 1,166/1,653 aligned five-minute slots, 487 unobserved slots, 230 gap intervals and a 535-minute longest gap; distinguishes 540/540 stale-reference universe presence from selected-signal spread evidence.
- Updates README Progress / Next, the audit inventory and next-session handover with the observed cadence, evidence limits and GET-only next checks for current quote-capture, training/model spread diagnostics and corporate-action catalogue path.
- Finalizes the verified merge timestamp/SHA for documentation-only PR #283.
- No production source, tests, SQLite stores, WAL/SHM, catalogue, runtime settings, credentials, model artifacts or paper ledger are changed. No training, backfill, promotion or Python behaviour tests are performed or claimed.


## PR #285 — docs: finalize PR #284 quote-audit merge checkpoint

- **Merged (UTC):** 2026-12-21 23:38:32 UTC (22 December 2026, 10:38:32 Sydney).
- **Merge commit:** [dafbfa6](https://github.com/NOMORE-M/crypto-ai-trader/commit/dafbfa66ce77143f79955a313b72da98c19e1646).
- **Pull request:** [#285](https://github.com/NOMORE-M/crypto-ai-trader/pull/285).
- Records PR #284's verified merge timestamp and commit in the change history.
- Refreshes the README, audit inventory and next-session handover to identify PR #285 as the latest documentation-only merge while retaining PR #280 as the latest code-bearing merge.
- No production source, tests, owner-local data, runtime settings, credentials, databases, WAL/SHM, catalogues, model artifacts, paper ledger or trading state are changed. No Python behaviour tests are claimed.

## PR #286 — fix: include buyer and seller commission rates in Spot preflight

- **Merged (UTC):** 2026-12-22 02:09:42 UTC (22 December 2026, 13:09:42 Sydney).
- **Merge commit:** [8183f98](https://github.com/NOMORE-M/crypto-ai-trader/commit/8183f98c8d0eac97a1ccc1b912e1344a828ff524).
- **Pull request:** [#286](https://github.com/NOMORE-M/crypto-ai-trader/pull/286).
- **Branch / exact tested PR head:** `fix/binance-side-aware-commissions-20261222`, `6e87642a97e59e44081d9e028c796c34678e0830`; GitHub automatically deleted the branch after merge.
- **Finding / change:** the Binance account-commission response exposes maker/taker plus buyer/seller rates across standard, tax and special commission groups. The normalized `FeeSchedule` now retains all four components and exposes side-aware maker/taker totals; the BUY quote-balance precheck uses taker + buyer. Optional BNB discount is not assumed, keeping the estimate undiscounted and conservative.
- **Regression:** `test_binance_fee_schedule_includes_side_components_and_keeps_discount_conservative` covers all commission groups, both side additions and the BNB discount flags with an HTTP mock.
- **Validation:** owner VMware/Linux, Python 3.12.3, exact tested head above: Ruff `All checks passed!`; mypy `Success: no issues found in 20 source files`; pytest **602 passed, 1 skipped, 0 failed in 43.12s**; total coverage **82%** (12,643 statements; 2,312 missed). The only skip is the opt-in read-only Binance public integration test. No account credentials, testnet or live order were used.
- **Remaining limitation:** `OrderResult` still represents one commission asset per order; multi-asset commissions across fills remain unmodelled. This PR does not wire live trading into the application.

## PR #287 — feat: add dynamic and account-specific Binance Spot filter checks (draft)

- **PR:** [#287](https://github.com/NOMORE-M/crypto-ai-trader/pull/287); branch `fix/binance-dynamic-spot-filters-20261222`.
- **Scope:** dynamic `PERCENT_PRICE` / `PERCENT_PRICE_BY_SIDE` references; account `myFilters` overlays; normal and Spot TWAP/VP open-order counts; `MAX_POSITION` / `MAX_ASSET`; cached all-symbol order metadata resolution; fail-closed handling of unsupported/stale reference-price data.
- **Research:** Binance-maintained Spot filters, REST API and Algo SDK references are documented in `docs/research/2026-12-22_binance_spot_order_safety.md`. The baseline order-preflight weight is material (141, rising to 143/145 for dynamic reference/average-price fallbacks, before other adapter requests).
- **Reconciliation:** the branch now incorporates PR #286's merged side-aware `FeeSchedule`, commission parsing, conservative BUY precheck and regression test. The reconciled branch head `67e528a2cb351d517662d96d99469003ca5faab0` was first tested in VMware; Ruff found a single import-order violation, so the chained `mypy` and `pytest` commands did not run. The import order was fixed in commit `28f090e0a6e08b67038219f8ccee58490f643d3f`; subsequent docs-only commits changed no Python source/test files. Record the live PR head using `git rev-parse HEAD` immediately before the full test run.
- **Validation:** the first earlier attempt on pre-import-fix head `67e528a2cb351d517662d96d99469003ca5faab0` stopped at Ruff; mypy/pytest were not reached. The combined PR #288 tree was then tested on exact head `d551240830f12c4114802d20009ceafffd2c13b7` (Python 3.12.3): Ruff passed, mypy reported seven errors in `spot.py`, and pytest reported **618 passed, 2 failed, 1 skipped in 40.39s** with **82% coverage**. The combined run's errors/failures and subsequent correction are recorded under PR #288 below; no merge is permitted until the new combined head passes.
- **Safety:** mock-only regressions; no authenticated account, API key, testnet, owner database or live order used. The adapter remains isolated from the application runtime.



## PR #288 — fix: avoid stale quote metadata on deferred protective exits (draft; stacked on PR #287)

- **PR:** [#288](https://github.com/NOMORE-M/crypto-ai-trader/pull/288); branch `fix/protective-exit-unavailable-quote-audit-20261222`, based on `fix/binance-dynamic-spot-filters-20261222` for combined validation.
- **Finding:** `TradingExecutionModule.process_protective_exits` used the `ticker` local left by a previous instrument's loop when the post-cancellation fresh-quote request failed. This could mislabel the deferred quote basis in the journal; the failure path does not place an order.
- **Test-first reproduction:** commit `test: reproduce cross-instrument stale quote basis in deferred exits` adds the two-instrument regression against the unchanged defect source. Source inspection predicts the old handler writes `last_trade_after_slippage` where the test requires `executable_quote_unavailable`; the failure has not been executed in this environment.
- **Fix:** the following implementation commit persists `executable_quote_unavailable` and `executable_price=None` on that failure path.
- **First owner VMware combined attempt:** exact head `d551240830f12c4114802d20009ceafffd2c13b7`, Python 3.12.3. Ruff passed; mypy reported seven type errors in `spot.py`; pytest reported **618 passed, 2 failed, 1 skipped in 40.39s**, with **82% coverage** (12,930 statements; 2,330 missed). One failure was an inconsistent partial-fill mock; the other was an overly exact ticker-call-count assertion. This is a failed acceptance run.
- **First correction:** `353721b76361c1c7754d305c9d3474076a5c5f65` validates/types the filter map, renames shadowed locals, corrects the partial-fill mock and isolates the injected protective-exit quote failure.
- **Second owner VMware combined attempt:** exact head `bc89ee672d3eee0a70458c9abc705778e1248ed9`, Python 3.12.3. Ruff passed; mypy reported one error at `spot.py:435` (optional filter mapping passed to a non-optional helper); pytest reported **620 passed, 1 skipped, 0 failed in 40.14s**, with **82% coverage** (12,935 statements; 2,330 missed). The one skip was the optional read-only Binance public integration test.
- **Current source correction:** `44dff84184dae369a1564a0a6cc161939d5d0e91` stores the chosen NOTIONAL/MIN_NOTIONAL mapping in a local optional variable and passes it to the helper only in an explicit non-None branch. This is a typing/narrowing correction, not a trading-behavior change. Final exact-head validation remains pending.
- **Safety:** no account, credentials, owner databases, paper ledger, testnet or live order used.

- **Research/doc follow-up:** the linked Binance filter note explicitly records the conservative TWAP/VP order-count assumption (potential false-positive block, not a confirmed exchange mapping). The model research note adds the contrasting Deprez–Frömmel, Arain–Snudden, MDPI and Berger–Koubová OOS results; no model/strategy change or local accuracy result is claimed. README's stale 601/1 checkpoint is corrected to the verified PR #286 602/1 result, with scope explicitly limited to that PR.


## PR #287 resilience regression follow-up — tests added, validation pending

- Added HTTP-mock coverage for a 429 read response respecting Retry-After and retrying successfully after the specified delay.
- Added HTTP-mock coverage for repeated 503 read errors tripping the configured persistent halt and preventing a later order POST.
- No production runtime code changed for these tests. They are pending the combined exact-head owner VMware run.

## Final acceptance and merge record — PR #287 and PR #288 (22 December 2026)

- **PR #287:** [Add dynamic and account-specific Binance Spot filter checks](https://github.com/NOMORE-M/crypto-ai-trader/pull/287), head `783f67108e680c2c9e81f0d51cf4f85ecb5156a1`, merged 2026-12-22 03:30:08 UTC using a normal merge commit: `b3864ee9808140a85dcb59501072146177e18000`.
- **PR #288:** [Fix stale quote metadata in deferred protective exits](https://github.com/NOMORE-M/crypto-ai-trader/pull/288), exact tested head `5f51d78790af3f84f753bdc68b6df8227acb6380`, merged 2026-12-22 03:31:00 UTC using a normal merge commit: `df102f4285116461a7f9dfcd83e18210c6c10efc`. PR #287 was merged first and remains an ancestor of the combined branch.
- **Final owner VMware validation:** Python 3.12.3 on the exact combined head above. Ruff: `All checks passed!`; mypy: `Success: no issues found in 20 source files`; pytest: **620 passed, 1 skipped, 0 failed in 42.68s**; total coverage **82%** (12,936 statements; 2,330 missed). The single skip was `tests/test_market_intelligence.py:3170`, the opt-in read-only Binance public integration test requiring `BINANCE_PUBLIC_INTEGRATION=1`.
- **Combined change scope:** dynamic Binance Spot price-band/account filter checks and order/asset limits; cached metadata resolution; HTTP-mock 429/503 resilience tests; corrected typed filter handling and metadata variable naming; consistent partial-fill fixture; protective-exit journal metadata when a post-cancellation executable quote is unavailable; related research and audit records.
- **Earlier attempts:** the red/incomplete runs at `d551240...` and `bc89ee...` remain historical. They are superseded for acceptance by the final green exact-head run above; they are not represented as passing runs.
- **Safety and limitations:** no authenticated account, private credentials, testnet or live order. No owner-local database, paper ledger, settings or model artifacts were read or changed. Adapter runtime wiring, a production durable `LocalExchangeState`, account/region permissions, BNB discount eligibility and multi-asset commission attribution remain open live-readiness work. The TWAP/VP contribution to general counters remains a conservative assumption that may cause false-positive rejection.


## PR #291 — fix: preserve product identity and conservative future labels

- Merged (UTC): 2026-12-22 05:00:16 UTC
- Merge commit: [7e282c2](https://github.com/NOMORE-M/crypto-ai-trader/commit/7e282c29e2ad59ca761f1a00995c4bc1fe2b63c3)
- Pull request: [#291](https://github.com/NOMORE-M/crypto-ai-trader/pull/291).
- Summary: Correct four W2-owned code-audit findings. Include `market_type` and `product_type` in SQLite market-observation identity and instrument reads; defer newly raised OHLC trailing stops to the next candle; reject forward outcomes whose target time falls inside an OHLC candle and require runtime forecast horizons to align to the configured candle interval; and use the full market/product provenance key in temporal-split duplicate detection.
- Compatibility: bumped outcome-sampling method version from 5 to 6 for the changed trailing-return and horizon-boundary labels. Version-5 model candidates are not compatible with the new outcome-generation semantics.
- Tests added/updated: same-symbol Spot/Margin observation round trip; ambiguous intrabar trailing-stop; next-candle trailing stop gap behavior; 1m horizon on 5m candles is rejected; runtime rejects non-aligned horizons; same-symbol Spot/Margin walk-forward split; and version-5 candidate promotion rejection. Existing query-plan test was updated for product-scope predicates.
- Research: documented official Bybit V5 Spot kline contract, Wilder RSI/ATR cross-check and forecasting/backtest-overfitting primary sources in `docs/research/2026-12-22_worker2_audit_and_research_verification.md`.
- Validation: owner VMware, exact PR head `8d91a03a7f079fa33e5616f81447cdb293cb49b8`, Python 3.12.3: Ruff passed; mypy passed with no issues in 20 source files; pytest reported 625 passed, 1 skipped, 0 failed in 44.56s; total coverage 82%; all command exit codes were 0. The only skip is the optional read-only Binance integration test.
- Safety: no model training, backfill, owner-local database/catalogue/settings access, credentials, testnet or live orders.
- Hosted CI note: the post-merge GitHub Actions run recorded Python 3.11 and 3.12 quality jobs as failed with no job steps and no retrievable logs; this is not a contrary test result, but its runner/startup cause was not established. The history-check job was skipped on the push event.


## 22 December 2026 — Worker 2 exact-head validation follow-up

Owner-supplied VMware acceptance for the initial Worker 2 branch head `20c460636f88173c36d5c183ad6ca451eb9fd831`: Ruff passed, mypy passed on 20 source files, pytest had 2 failures, 623 passes and 1 optional Binance integration skip. The failures were a malformed OHLC fixture in the trailing-stop regression and a diagnostic-ordering issue that masked a candle gap as a horizon-endpoint mismatch. Both were corrected on `w2/code-model-audit-20261222`. The corrected branch remains unmerged pending a new exact-head full Ruff/mypy/pytest run.


## PR #296 — docs: publish Worker 2 model/backtest contracts and reviews
- Summary: Publish source-derived `model_signal.md` and `backtest_api.md` contracts; add the Worker 2 task board, branch audit, formal reviews and cleanup handoffs. Record evaluator fee-input semantics and feature-time spread limitations. Sync README, shared coordination and handover. H-W2-to-W1-001/002/003 are resolved in PR #295 source. Worker 2 approved current PR #295 head `d27f5df39822f0fd552284627b543b6423affb91` (review `6463450374`); the owner no-merge VMware batch tested its unchanged runner/code/test tree at `799b27c5cce918f9b9c85ed46890386660c61f17`. The batch passed #295 (626 passed / 1 skipped), #293 (637 / 1 skipped) and #294 (639 / 1 skipped), all at 82% coverage with Ruff/mypy passing; targeted inherited-`REPO_ROOT` pytest and seven cleanup-fixture assertions also passed. Current #293/#294/#297 branch tips (`6d8d0c9ef487ec5120bb610d4774aaab70f9c578`, `e015e680704ac62ce938fc426bdd0bb136a529a6`, `9a5cdcb08ceedc0358a72caf524b1734573e7b45`) are documentation-only change-history descendants, separately reviewed by Worker 2; merge mode must test exact live heads. Detailed SHAs and safety state are archived in `docs/coordination/vm_results/2026-12-23-pr295-exact-head-batch.md`. Cleanup was dry-run; no branches were deleted. No Python behavior tests are claimed for this docs-only PR, and no new training/backtest was performed.

- Merged (UTC): 2026-12-22 16:13:41 UTC
- Merge commit: [0a59d4c](https://github.com/NOMORE-M/crypto-ai-trader/commit/0a59d4c4152f40d68bd9ab1f297ecb254de91605)
- **Pull request:** [#296](https://github.com/NOMORE-M/crypto-ai-trader/pull/296).
- Summary: Publish source-derived `model_signal.md` and `backtest_api.md` contracts; add the Worker 2 task board, branch audit, formal reviews and cleanup handoffs. Record evaluator fee-input semantics and feature-time spread limitations. Sync README, shared coordination and handover. H-W2-to-W1-001/002/003 are resolved in PR #295 source. Worker 2 approved current PR #295 head `07bc8e4a7d3a1c776ad2133b75ee7fa6846423df` (review `6463353980`); the owner no-merge VMware batch tested its unchanged code/test tree at `799b27c5cce918f9b9c85ed46890386660c61f17`. The batch passed #295 (626 passed / 1 skipped), #293 (637 / 1 skipped) and #294 (639 / 1 skipped), all at 82% coverage with Ruff/mypy passing; targeted inherited-`REPO_ROOT` pytest and seven cleanup-fixture assertions also passed. The current #295 tip is a docs-only descendant; merge mode must re-test its exact head. Detailed SHAs and safety state are archived in `docs/coordination/vm_results/2026-12-23-pr295-exact-head-batch.md`. Cleanup was dry-run; no branches were deleted. No Python behavior tests are claimed for this docs-only PR, and no new training/backtest was performed.

## PR #293 — feat(exchange): harden durable local Spot state (22 December 2026)

- Merged (UTC): 2026-12-22 16:38:56 UTC
- Merge commit: [a6e539a](https://github.com/NOMORE-M/crypto-ai-trader/commit/a6e539a1074ec609c729c6c7939f9d5faa13e1d4)
- Summary: Adds transactional schema-version protection, revision compare-and-swap and monotonic timestamp checks to durable local Spot account snapshots, with regression coverage for unsupported schemas and stale writers.
- Pull request: [#293](https://github.com/NOMORE-M/crypto-ai-trader/pull/293), branch `w1/durable-exchange-state-hardening`; replacement for superseded PR #290 after Worker 2's money-path review.
- **Worker 2 review:** approved exact head `d977e79c8d9f6dc8da055ce751de5f32d34cebc6`. The review confirms schema-version validation occurs after `BEGIN IMMEDIATE` and before UPSERT; initialized replacements require expected-revision CAS and reject older `observed_at` values.
- New tests cover unsupported-schema overwrite rejection without mutating the stored row, stale timestamp rejection, and delayed stale-revision rejection using two SQLite store connections.
- **Owner VMware exact-head validation and merge:** Python 3.12.3; exact tested head `e725348de14c0da2aa67caf77d5004a5c22bfdf5`; Ruff passed; mypy passed, no issues in 21 source files; pytest **638 passed, 1 skipped, 0 failed in 43.34s**; 82% coverage; chained command exit code 0. GitHub squashed and merged the exact tested head as `a6e539a1074ec609c729c6c7939f9d5faa13e1d4` at 2026-12-22 16:38:56 UTC; the guarded helper deleted the remote and local PR branch.
- **Hosted Actions:** Python quality workflow reported failed jobs for Python 3.11, Python 3.12 and the change-history check. The workflow-run API returned no step details and the job-log download returned BlobNotFound, so the Python runner failure cause is unverified. The change-history metadata fields required by the workflow are now present in this entry and the workflow is being retried.
- Initial state must still be written explicitly with `expected_revision=None`; all subsequent writes pass the revision from the snapshot they were built against. No Binance account bootstrap, private API request, runtime wiring or order execution is added.
- Safety: no credentials, authenticated account, testnet, live order, owner-local DB, paper ledger, settings or model artifact was accessed.

## PR #294 — paper Spot accumulation execution (22 December 2026)

- Merged (UTC): 2026-12-22 16:39:58 UTC
- Merge commit: [3741caf](https://github.com/NOMORE-M/crypto-ai-trader/commit/3741caf1f51b7b76b1564075584e879c153667f2)
- Summary: Adds an operator-defined paper-only Spot accumulation and scaled-exit execution contract, including fee-aware DCA limit tranches, reduce-only take-profit ladders and residual stop/trailing protection.
- Pull request: [#294](https://github.com/NOMORE-M/crypto-ai-trader/pull/294), branch `w1/spot-accumulation-execution`.
- Adds descending limit BUY DCA tranches sized from quote budget and fee reserve; ascending reduce-only limit SELL take-profit tranches; stop/trailing protection for the unallocated remainder; and an idempotent regime-change reduce-only market-exit hook. Sizing uses Decimal and supplied current instrument tick/lot/minimum fields.
- It deliberately does not generate cycle-low signals, sentiment, entry/exit thresholds, price targets or regime classifications. It does not claim historical or forward profitability. Worker 2's independent multi-cycle, after-cost backtest remains necessary.
- **Worker 2 money-path review:** approved exact head `166b1045613c0bfa969402373806b425be2ac663`. The original protective-order suppression defect is fixed: resting reduce-only targets no longer skip stop/trailing/horizon evaluation; on trigger, open instrument orders are cancelled and the refreshed residual position is exited.
- Regression coverage includes a stop firing with multiple targets resting and a partial target fill followed by protective exit of exactly the remaining 0.8 position over repeated partial fills, ending flat with consistent paper reconciliation.
- **Owner VMware exact-head validation and merge:** Python 3.12.3; exact tested head `cb31133e9002593f4e8cfb623d135c978fe31d31`; Ruff passed; mypy passed, no issues in 20 source files; pytest **640 passed, 1 skipped, 0 failed in 43.75s**; 82% coverage; chained command exit code 0. GitHub squashed and merged the exact tested head as `3741caf1f51b7b76b1564075584e879c153667f2` at 2026-12-22 16:39:58 UTC; the guarded helper deleted the remote and local PR branch.
- **Hosted Actions:** Python quality workflow reported failed jobs for Python 3.11, Python 3.12 and the change-history check. The workflow-run API returned no step details and the job-log download returned BlobNotFound, so the Python runner failure cause is unverified. The change-history metadata fields required by the workflow are now present in this entry and the workflow is being retried.
- Safety: paper Spot only; no borrowing, leverage, margin, futures or shorts. No authenticated account, API credentials, private endpoint, testnet or order was used. Live trading remains unimplemented and disabled.

## PR #295 — chore: add safe VMware test and merge helpers (23 December 2026)

- Merged (UTC): 2026-12-22 16:14:43 UTC
- Merge commit: [03bea41](https://github.com/NOMORE-M/crypto-ai-trader/commit/03bea41c61021702449cd27ede84df39180871f6)
- Summary: Adds an owner-VMware test runner, an exact-HEAD PR merge helper and a branch cleanup tool with independent local/remote classification, expected-SHA conditional deletion and race-regression fixtures.
- Pull request: [#295](https://github.com/NOMORE-M/crypto-ai-trader/pull/295), branch `w1/vm-test-runner`.
- `scripts/run_tests.sh` runs Ruff, strict mypy and full pytest coverage using the existing environment without installing dependencies. `scripts/vm_test.sh` checks exact remote branch heads, validates an open PR targeting `main`, requires a Worker 2 review file for money-path PRs, and pins the squash merge to the exact tested SHA with `--match-head-commit`.
- `scripts/cleanup_branches.sh` fetches/prunes, independently classifies local and remote tips, and processes only exact-SHA deletion requests under the W1/W2 `Branches to delete` headings. Remote deletion uses an explicit expected-SHA lease on a delete-only refspec; local deletion uses expected-old-OID `git update-ref -d`. It reports stale race rejections, lists remaining branch dates/stale candidates, never deletes stale candidates automatically, and logs to `~/branch_cleanup.log`. Validation-only `vm_test.sh --no-merge` invokes cleanup with `--dry-run`; merge mode invokes the applying cleanup pass after the branch batch.
- Initial owner VMware batch at pre-fix helper head `d576edc4048e2953ca4c2bc4a21ec839310b2ae5`: Python 3.12.3, Ruff passed, mypy passed on 20 source files, pytest 625 passed / 1 skipped, 82% coverage. This run predates H-W2-to-W1-002/#003 and is not post-fix acceptance evidence. Worker 2 has approved the later cleanup helper and both race-regression cases at reviewed source head `e7724de64dc74071d7cd896a8b5ae6f1f2382c2c`; owner VMware syntax, fixture and exact-head full-suite validation are pending.
- **Owner preflight on 23 December, helper head `56e0b270ba550900a30ce200917ac4b26119a9a9`:** four shell syntax checks passed and the then-current cleanup fixture passed its three race assertions. Ruff then stopped with I001 in `tests/test_cleanup_branches.py`; mypy/pytest were not reached for PR #295. The old in-place branch-switch helper then failed while fast-forwarding PR #293 because tracked documentation and helper-only untracked script paths collided. PR #293 was not tested in that run. This is a helper/worktree failure, not a PR #293 source/test failure.
- PR #294 passed in the same owner batch on exact head `0c6d8696aef4b57ee18cfbd115b63a06c21b9227` (Python 3.12.3): Ruff passed, mypy passed in 20 source files, pytest 639 passed / 1 skipped / 0 failed in 53.78s, 82% coverage.
- Follow-up hardening in the current PR adds `scripts/vm_test_git_helpers.sh` for explicit exact-branch fetches (including restricted single-branch clones), tests each branch in a detached temporary worktree with a temporary HOME, and keeps the owner's checkout/untracked files out of test workspaces. Cleanup dry-run now fetches/reports without branch switching or deletion; applying cleanup requires the current branch to be main and `main` to equal `origin/main`. Local deletion refuses refs checked out in linked worktrees, and remote symbolic `origin/HEAD` is excluded from branch reports.
- The expanded bare-repository fixture now covers exact fetch in a single-branch clone, dry-run preservation of colliding and unrelated untracked files, linked-worktree branch protection, symbolic remote HEAD, and both remote/local expected-SHA race guards. Handoff [H-W1-to-W2-001](docs/coordination/handoffs/H-W1-to-W2-001-vm-worktree-and-cleanup-safety.md) requests Worker 2 review of these follow-up changes. **No owner VMware validation result exists yet for the new helper head or expanded fixture; rerun shell syntax, fixture and the full exact-head `--no-merge` batch before merge.**
- **Owner VMware follow-up (23 December, helper head `530769759d8b9fd152a651e239d052d4be106d2a`, Python 3.12.3):** five `bash -n` checks and the standalone seven-assertion cleanup fixture passed. Ruff passed; mypy reported no issues in 20 source files. Pytest: **625 passed, 1 failed, 1 skipped in 49.51s**, 82% coverage. The one failure was `tests/test_cleanup_branches.py`: the detached runner exports `REPO_ROOT` and the fixture passed it through to the cleanup script instead of overriding it to its own temporary repository; APPLY correctly rejected the outer detached worktree. PR #293 separately passed (637 passed / 1 skipped) and PR #294 passed (639 passed / 1 skipped) in the same batch. The actual no-merge cleanup remained dry-run and the owner checkout/four untracked files were preserved.
- **Fixture/environment correction after that run:** commit `76dd07fe47968eaf22a66958ed093ae7401251a4` removes inherited `REPO_ROOT` from the pytest wrapper environment, explicitly sets `REPO_ROOT="$repo_dir"` in both nested cleanup invocations, and asserts that both report the isolated repository path and APPLY mode. Worker 2 APPROVED the updated wrapper and fixture at this exact source head. A fresh exact-head owner VMware run is still required; no green #295 result is claimed.
- **Final owner VMware acceptance — exact helper head `799b27c5cce918f9b9c85ed46890386660c61f17`, Python 3.12.3:** all five shell syntax checks and seven standalone fixture assertions passed; Ruff passed; mypy had no issues in 20 source files; pytest **626 passed, 1 skipped, 0 failed in 41.37s**, 82% coverage. The fixture's inherited-`REPO_ROOT` issue is fixed and its pytest regression passed. In the same detached-worktree batch, #293 exact head `9d95cac4033158d6cd9281344f672d3c9c061edc` passed Ruff/mypy (21 source files) and pytest **637 passed, 1 skipped, 0 failed in 40.88s**, 82%; #294 exact head `0c6d8696aef4b57ee18cfbd115b63a06c21b9227` passed Ruff/mypy (20 source files) and pytest **639 passed, 1 skipped, 0 failed in 42.86s**, 82%. The one skip per branch was the optional read-only Binance public integration test. Cleanup was dry-run, `ALL_BRANCHES=PASS`, and all four owner untracked files were preserved. Full owner transcript: `docs/coordination/vm_results/2026-12-23-w1-vm-test-runner-799b27c.txt`.
- **Next:** only the human-owned merge-mode rerun remains. Run PR #296 first to publish the formal Worker 2 money-path review files, then #295, #293, #294 and #297. The merge helper reruns each exact head and applies cleanup only after the green batch; Worker 1 does not merge or run the human VM.
- Safety: tracked working-tree changes stop the helpers; no `git clean`, `git reset` or `git stash` is run. Untracked owner files, databases, WAL/SHM, model artifacts and paper ledger are not modified.

## PR #297 — docs: define exchange adapter and strategy API contracts (23 December 2026)

- Merged (UTC): 2026-12-22 16:17:26 UTC
- Merge commit: [c44c13b](https://github.com/NOMORE-M/crypto-ai-trader/commit/c44c13b48269227676f9e68767603987231b2b7e)
- Summary: Publishes Worker 1's normalized exchange-adapter and paper Spot strategy/execution interface contracts, and records the current durable local-state protocol mismatch for follow-up rather than concealing it.
- Pull request: [#297](https://github.com/NOMORE-M/crypto-ai-trader/pull/297), branch `w1/exchange-strategy-contracts`.
- Added `docs/contracts/exchange_adapter.md`: protocol layering, account/order/error normalization, Decimal and UTC semantics, dynamic filter/fee/rate-limit expectations, reconciliation lifecycle, adapter inventory and conformance checklist.
- Added `docs/contracts/strategy_api.md`: normalized strategy/execution boundary, operator-defined Spot accumulation/scale-out plan shapes from PR #294, residual protective-exit behavior, caller-owned regime decision and strict paper-only/evidence boundaries.
- **Known mismatch documented:** `exchanges.base.LocalExchangeStateProvider` exposes `list_local_orders/list_local_positions`, while `BinanceSpotAdapter` currently injects a separate `LocalExchangeState.snapshot()` protocol. PR #293's SQLite implementation follows the snapshot contract. A source-level unification remains follow-up work; the documents do not claim these protocols are interchangeable.
- Validation: documentation-only review. No Python behavior test is claimed or required for this PR.
- Safety: no credentials, authenticated account, testnet, local database, WAL/SHM, model artifact, paper ledger or live order was accessed. Live trading remains disabled.


## PR #298 — fix(exchange): unify local exchange-state provider protocol

- **Status:** merged into `main` on 23 December 2026 at final PR head `3cbb07d7c0f4345b0bfe2cf1cbe0b27760c1dc0f`.
- Merged (UTC): 2026-12-22 23:35:07 UTC
- Merge commit: [db5a2c92ecc61249f2b500083f5f942f7ebf2d3a](https://github.com/NOMORE-M/crypto-ai-trader/commit/db5a2c92ecc61249f2b500083f5f942f7ebf2d3a)
- Pull request: [#298](https://github.com/NOMORE-M/crypto-ai-trader/pull/298), branch `w1/local-exchange-state-contract`.
- Summary: Replaces the incompatible base local-state provider methods with the normalized `snapshot() -> ExchangeAccountSnapshot` contract already consumed by Binance Spot reconciliation and implemented by the durable SQLite snapshot store.
- Updated `src/crypto_trader/exchanges/binance/spot.py` to depend on the shared `LocalExchangeStateProvider`, retaining `LocalExchangeState` as a compatibility type alias.
- Added a type-level regression for the SQLite store against both the canonical provider and legacy Spot import. Updated the exchange-adapter contract and coordination records; added Worker 2's formal review artifact.
- **Worker 2 review:** refreshed formal review record was committed after the Worker 1 status refresh; Worker 2 submitted an APPROVED GitHub review at 23 December 2026, 23:32:39 UTC. The final PR head `3cbb07d7c0f4345b0bfe2cf1cbe0b27760c1dc0f` was merged.
- **Historical validation:** owner VMware merge-mode run on pre-sync head `9bac517e01be274025eb6f09521dda9f278eb072`, Python 3.12.3: Ruff passed; strict mypy clean in 21 source files; pytest **652 passed, 1 skipped, 0 failed in 47.35s**; 82% coverage. GitHub could not merge because README and change history conflicted with `main`; this was a failed earlier attempt, not the final merge run.
- **Final gate:** the repository's merge helper runs the full test runner, then merges with `--match-head-commit` to pin the merge to the tested branch SHA. PR #298 merged at final head `3cbb07d7c0f4345b0bfe2cf1cbe0b27760c1dc0f` as merge commit `db5a2c92ecc61249f2b500083f5f942f7ebf2d3a`; GitHub recorded deletion of the PR head ref. The tracked VM result file does not retain the final merge-mode transcript or numeric totals; the earlier 652/1/82% values remain tied to commit `0756b4ec13704bb2fc64ebe7d86743877fb5723e` only.
- **Safety:** protocol/type change only. No authoritative runtime ledger projection or application wiring is added; expected local state must not be initialized from remote account responses. No credentials, accounts, testnet or live orders used; paper mode and live trading disabled. Wider cleanup is deferred until `BackUpBeforeCleanUp` is created and verified.

## PR #292 — docs: record verified bStocks on-chain multiplier timeline (23 December 2026)

- **Status:** merged into `main` on 23 December 2026.
- **Merge commit:** [`3d33c0e`](https://github.com/NOMORE-M/crypto-ai-trader/commit/3d33c0ec39e69669d1a6289abe9a0f388136ed25).
- **Pull request:** [#292](https://github.com/NOMORE-M/crypto-ai-trader/pull/292), branch `docs/bstocks-onchain-timeline-audit-20261222`.
- **Summary:** separates issuer-reported adjustment time, 01:00 UTC eligibility / multiplier activation and observed 14:30 UTC Spot candle price-basis boundaries for the three reviewed bStocks splits. Records the bounded BNB Chain scan, historical state checks and six public 5m kline observations, with evidence provenance.
- **Independent-source cross-check:** Binance's official split notices corroborate the announced timelines. The official bStocks FAQ lists wider corporate-action types and multiple issuer processing methods; these three scans are positive-event evidence only and do not establish exhaustive coverage.
- **Owner VMware validation:** exact PR head `af705374bb2c90c0c2d11a1c5e314a8cf55fdcd8`, Ruff passed, mypy clean in 21 source files, pytest **652 passed, 1 skipped, 0 failed** in 41.71s, 82% coverage. No Python source or tests changed in PR #292.
- **Safety:** do not set corporate-action coverage complete=true or train, backfill, promote, change paper state or enable live trading from these three positive events.


## PR #301 — fix(research): purge overlapping outcomes in direct candidate builder

- **Status:** merged into `main` on 23 December 2026.
- Merged (UTC): 2026-12-23 04:15:46 UTC
- Merge commit: [ca9b270a39146e83d5572fa570421ac81beddda2](https://github.com/NOMORE-M/crypto-ai-trader/commit/ca9b270a39146e83d5572fa570421ac81beddda2)
- Pull request: [#301](https://github.com/NOMORE-M/crypto-ai-trader/pull/301), branch `w2/w2-5-label-split-calibration-audit-20261223`.
- Summary: Applies the same per-instrument non-overlapping forward-outcome purge used by scheduled training to the standalone `build_and_train_candidate()` helper before chronological train/validation/test splitting. Adds a regression test using overlapping 90-minute labels, documents the lower-level split precondition, and records the W2-5 source audit.
- **Audit result:** Found one internal-partition overlap omission in the direct helper; no further blocking defect found in the reviewed label, split-boundary, calibration, cost arithmetic or SQLite read-only coverage paths. The `round_trip_fee_rate` argument remains a per-side fee rate which is doubled; spread is percentage points divided by 100 once.
- **Owner VMware no-merge validation (23 December 2026):** exact head `f855f01b1b17951b47029df2e76492c7b378b32c`; Ruff passed; strict mypy clean in 21 source files; pytest **653 passed, 1 skipped, 0 failed in 55.35s**, 82% coverage. The one skip was the optional read-only Binance public integration test. No model training, backfill, held-out evaluation or promotion performed.
- **Safety:** no owner-local database, WAL/SHM, registry, model artifact, paper ledger, credentials or runtime settings were accessed or changed. Training remains disabled, paper mode retained and live trading disabled.

## PR #299 — refactor(decision): make the proposal policy surge-only
- Merged (UTC): pending (guarded merge-mode run pending)
- Merge commit: pending
- Pull request: [#299](https://github.com/NOMORE-M/crypto-ai-trader/pull/299)
- Summary: Remove the directional decision mode, SHORT proposal branch, minimum directional-probability setting and directional-calibration abstention reason. Keep the existing calibrated upward-surge LONG path and after-cost gate as the only proposal path; preserve forecast compatibility fields and independent risk-gate code for their separately staged cleanup.
- **Worker 1 review:** source review APPROVED at code head `9146e8a3850bef006801e8c74595057f94c17998`; reviewer record `docs/coordination/reviews/w2-c1-surge-only-decision-policy-20261223.md`.
- **Owner VMware validation (23 December 2026):** combined command `bash scripts/vm_test.sh --no-merge w1/protective-monitor-fail-safe w2/c1-surge-only-decision-policy-20261223`; exact C1 head `cc0738ab3e209def862232180be93dc88c6f8b7c`; Ruff passed; strict mypy clean in 21 source files; pytest **651 passed, 1 skipped, 0 failed in 46.60s**; coverage **82%**. The single skip was the opt-in read-only Binance public integration test. The run completed `ALL_BRANCHES=PASS` with cleanup DRY-RUN. Earlier C1 validation at `9146e8a...` is superseded by this later exact-head run.

## PR #302 — refactor(research): remove off-mission first-passage research

- **Status:** open; guarded exact-head merge validation pending.
- **Pull request:** [#302](https://github.com/NOMORE-M/crypto-ai-trader/pull/302), branch `w2/c2-remove-directional-research-20261223`.
- **Summary:** removes the dedicated directional first-passage/barrier research labeler, splitter, four-class trainer/evaluator, matched comparator, risk-band analysis, scheduled wrapper/configuration, dashboard/environment hooks, 21 barrier-only tests and obsolete research instructions. Keeps production upward-surge and early-surge labels/experiments, the shared protective-path labeler, regular forecast compatibility fields and the separately gated C4 migration boundary.
- **Pre-deletion characterization baseline:** exact head `d1acf5af72afe558439906ff7ba249d8a5a89ec9`, Python 3.12.3: Ruff passed; strict mypy clean in 21 source files; pytest **656 passed, 1 skipped, 0 failed in 46.30s**; 82% coverage. The skip was the optional read-only Binance public integration test.
- **Post-deletion owner VMware batch:** exact C2 head `cd1bf01a1a0af9b42058656732167a7337a53747`, Python 3.12.3: Ruff reported `All checks passed!`; strict mypy reported no issues in 21 source files; pytest collected **636 items**; the helper's compact exact-head summary reported `PASS` for C2. The transcript supplied to W2 did not contain the final pytest pass/skip totals, duration or coverage, so none are asserted here. The overall multi-branch batch was red for a stale W1 runner branch that had already been merged/deleted and an unrelated W2 PR #305 E501; neither failure was C2.
- **Initial post-deletion attempt:** exact head `88c45f5ee7b1d4f9db2fea9f541babd04e22eb1f` stopped at Ruff F401 (`InvalidOperation` unused). The import correction is included in the later C2 head; the corrected combined batch reported C2 PASS.
- **Final gate:** an exact-head VMware validation is required after this documentation update, followed by guarded merge mode. No training, backfill, backtest, held-out evaluation, promotion or OOS metrics were produced. Issue #94 remains a hard stop for new owner-data metrics.
- **Safety:** no owner-local database, WAL/SHM, settings, registry, model artifact, paper ledger, credentials or runtime settings were accessed or changed. Paper mode remains in force and live trading remains disabled.


## W1-3 / C3 — remove executable SHORT support

- What: paper execution now accepts BUY entries and reduce-only SELL exits only.
- Why: the active Spot path must not permit legacy short-capability flags to authorize SHORT execution.
- Compatibility: retain supports_short columns, serialized fields, signed-row readers and TradeDirection.SHORT parsing.
- Legacy negative positions remain inspectable but cannot be protected or traded by this engine.
- Binance Spot validation relies on Spot market/product identity; newly discovered Spot instruments still store supports_short=false.
- Tests: remove five short-execution tests; add SELL/cover rejection, legacy-row reads, Spot planner identity and exchange-state/adapter compatibility tests.
- VM: owner `--no-merge` run passed W1 C3 at `c5b9f9ddb5cf99e085d0753f1693537bed4deddc` (23 Dec 2026); rerun required after W2 C2 advanced main. Worker 1 did not run the host command.


## W1-5 — execution failure-case coverage

- Exercise persistent paper partial-order recovery and idempotent duplicate submission across restart.
- Cover both Binance POST-timeout query outcomes: recover a found order; preserve an unresolved outcome without a second POST.
- Deduplicate repeated Binance trade IDs when aggregating commissions.
- Refresh the Binance clock and replay a signed read once after timestamp error `-1021`.
- Assert rate-limited mutations are not retried, while read retry/backoff remains covered.
- All venue interactions use `httpx.MockTransport`; paper DB tests use isolated temporary or in-memory stores.
- No VMware validation was run by Worker 1; owner exact-head validation is required.


## W1-4 — live journal and hard order quantity

- Require an absolute, persistent journal file when Binance trading is explicitly enabled; read-only/test mode retains in-memory journals.
- Enforce a shared 1,000,000 base-unit per-order ceiling in paper execution and Binance Spot; callers may choose stricter caps only.
- Add `PAPER_TRADING_MAX_ORDER_QUANTITY` to environment and dashboard settings with validation.
- Cancel persisted oversized paper orders before market-data lookup or matching.
- Regression tests cover invalid live journal paths and oversized paper/adapter orders.
- Handoff H-W1-to-W2-004 requests the same cap in the independent risk manager before its reduce-only early return.
- VM: pending owner VMware validation; no local tests or live exchange calls were run by W1.


## W1-0 — validate main and summarize exact branch heads

- What: allow `main` only in `--no-merge` validation and print one final exact-head result per branch plus `ALL_BRANCHES=`.
- Why: keep owner validation read-only while proving main and task branches in one batch.
- Files: `scripts/vm_test.sh`, `scripts/vm_test_git_helpers.sh`, `tests/test_vm_test_runner.py`.
- Tests: add mode-aware branch validation and summary-format regression tests in `tests/test_vm_test_runner.py`.
- VM: pending owner validation; Worker 1 did not run the VMware host command.


## C2 — remove off-mission directional research

Why: keep research aligned with the LONG upward-surge mission.
What: removed bespoke first-passage/barrier labels, splitter, trainer/evaluator, scheduled hooks and 21 barrier-only tests.
Preserved: production surge labels, early-surge research and legacy forecast/artifact compatibility.
Files: learning application, dashboard/env settings, related tests and feature/backtest documentation.
Baseline: pre-deletion VMware run passed (656 passed, 1 skipped; 82% coverage) on the characterization head recorded in PR #302.
Post-deletion: first VMware attempt stopped at Ruff F401 for an unused import; the single import was removed.
VM result: post-fix exact-head Ruff, strict mypy and pytest validation pending.


## LONG-only risk gate: reject legacy short permissions

Why: the mission permits LONG-only Spot entries; stored instrument flags must not reopen SHORT risk paths.
Source: `AIPredictionRiskManager.evaluate` now rejects every non-reduce-only SELL, independent of legacy instrument capability metadata.
Legacy rows: negative signed positions remain readable but cannot be managed by new reduce-only BUY-to-cover orders.
Tests: updated the existing opening-SELL and negative-position cases to assert rejection even when legacy `supports_short=True`.
Compatibility: `Instrument.supports_short` and serialized historical fields are unchanged.
Integration: synchronized to W1 C3 merge commit `6ff38a86eadeda2543694621d37a9808e8c92228` via merge commit `a631907fa358cd6f1f33881329c0acb2bf2048f9`; W1-owned short execution tests now match the long-only Spot execution boundary.
VM result: fresh exact-head Ruff, strict mypy and pytest validation pending.


## W2 surge evaluation harness

- **What:** add a deterministic, research-only sudden-surge evaluator with per-horizon, per-symbol, per-UTC-day and unseen-instrument summaries.
- **Why:** freeze the LOW-to-surge acceptance rules and measure entry timing, capture, giveback, adverse excursion, alert burden and costs without changing production decisions.
- **Files:** `src/crypto_trader/surge_evaluation.py`, `tests/test_surge_evaluation.py`, `docs/contracts/model_signal.md`.
- **Frozen protocol:** 12-bar quiet base, 1% maximum range, +5% event before -6% stop, one-third late-entry guard, eight production horizons, next-open entry and paper LONG protective exit.
- **Cost model:** Decimal price/lot rounding, feature-time positive spread, 5 bps slippage per side and 0.10% fee per side; missing spread or filters withhold net metrics.
- **Regression cases:** one winner/multiple quiet symbols, entry quality/capture/giveback, late refusal, same-candle collision, trailing sequencing, missing spread/filters, incomplete scans and horizons.
- **VMware validation:** 23 Dec 2026, combined no-merge Python 3.12.3 run: pre-#307 main 636 passed / 1 skipped; W1 #307 head `6d4cc9e` passed (645 passed / 1 skipped) and merged as `3e3bf98`; #306 at `11611bdd` passed Ruff/mypy but had 647 passed / 1 failed / 1 skipped (82%). Failure: fixture low 103.5 hit active 103.88 trailing stop; corrected to 103.9 in `164c3317f2c1731efc697cbf85aa7f1ff22f26f9`. Exact-head retest pending.
- **Evidence:** no training, backfill, real-data replay, backtest or OOS metrics produced; issue #94 remains blocking.
- **Handoff:** W1 owns `scripts/evidence_run.sh towns-case`; see `H-W2-to-W1-005-towns-case-evidence-runner.md`.


## W1-8 — Binance BNB discounts and fee attribution

- Preserve standard, tax and special fee components plus Binance discount metadata.
- Keep gross fee estimates as default; expose explicit standard-only BNB multiplier estimates.
- Add per-order commission aggregation by unique trade ID and commission asset.
- Keep different asset amounts separate; clear the legacy single-asset summary for mixed-asset fills.
- Update exchange contract and record official Binance commission semantics.
- Tests: Binance Spot adapter mock-HTTP regression coverage.
- VMware exact-head validation: pending.


## W1-10 — extract Binance Spot available-balance checks

- Extract buy quote-balance and sell free-base-balance checks from order submission.
- Preserve estimated taker-fee reserve, error codes and messages.
- Add a mock-based characterization test for both insufficient-balance paths.
- Assert rejection precedes order journal writes and HTTP submission.
- Test commit precedes source extraction.
- Owner exact-head VMware validation pending; no local tests claimed.


## W1-10 — extract Binance client-order journal recovery

- Extract duplicate client-order-ID recovery from Binance Spot order submission.
- Preserve fingerprint mismatch rejection and exchange query behavior.
- Preserve terminal journal result replay when query returns no result.
- Preserve outcome-unknown handling for unresolved non-terminal intents.
- Add a mock-based characterization test; test commit precedes extraction.
- Owner exact-head VMware validation pending; no local tests claimed.


## W1 C10: Binance order account-eligibility extraction

- Extract the existing Spot account-permission, startup-reconciliation and local reduce-only inventory checks from `_submit_order_locked()` into `_validate_account_order_eligibility()`.
- Preserve original ordering before ticker, symbol-filter, fee, journal and mutation requests.
- Characterization test first committed as `58589d089747b62306b36b2cb413f7d59988dbfe`; source extraction committed as `7f00c01da0273ce732400e3f316cf3eb4235a5f2`.
- Owner VMware passed at original tested base `c81c7ef4713621f54b2a71a993247a218692dcca` and branch head `73b61c7e557a1c03875feea531df82e6e575919e`, with `ALL_BRANCHES=PASS`.
- Main then advanced through W2 PR #324 to `4ebc5ac27b74ea0c4fa53ed46291bdbda13d575f`; synchronization merge `d952068841f0175f67288ba0527b70b6e2cfc5e2` brings that main commit into this branch without changing W1 source/test blobs.
- The PR base is refreshed to current main. Owner VMware exact-head validation on the synchronized branch is pending.
- Worker 1 has not run local Ruff, mypy or pytest; no further test result is claimed.


## C10: Binance Spot signed-request preparation extraction

- Branch: w1/c10-binance-request-signing-extraction-20261224.
- Extracts credential validation, clock freshness, timestamp, recvWindow and HMAC construction into _prepare_signed_request().
- Preserves the copied parameter mapping and returned API-key header value.
- Characterization test pins caller-parameter immutability and the exact HMAC signature.
- Does not change request retry, mutation, or timestamp-skew replay handling.
- Exact-head VMware validation is pending; Worker 1 has not run local tests.


## C10: Binance Spot submission preflight extraction

- Branch: `w1/c10-binance-submit-preflight-extraction-20261224`; base main: `4611d8259cc7791a75cec1e8080ccbf1565b7235`.
- Characterization-first test pins account, ticker, open-order, algo-order, balance, filter, rules, percent-price, fee and available-balance validation order for BUY and reduce-only SELL.
- Extract the live market/account/rule/funds checks into `_validate_order_submission_preflight()`.
- Preserve the block's statements, exceptions, values and order; it still completes before the `SUBMITTING` journal write and signed POST.
- Reduce `_submit_order_locked()` from 184 lines to 84; extracted helper is 105 lines.
- Files: `src/crypto_trader/exchanges/binance/spot.py`, `tests/test_binance_spot_adapter.py`, W1 coordination and this change note.
- No intended change to admission, balance/rule checks, idempotent recovery, journal lifecycle or signed-request outcome handling.
- Worker 1 has not run local Ruff, mypy or pytest. Exact-head owner VMware validation is pending.


## C10: Binance Spot symbol-filter map extraction

- Branch: w1/c10-binance-symbol-filter-map-extraction-20261224.
- Extracts exchange filter-row validation, map construction and account-specific overlays into _build_symbol_filter_map().
- Preserves validation errors, last-row replacement and partial account-filter merging.
- Adds a characterization test for tick-size override while retaining exchange min/max prices.
- Leaves SymbolRules field construction unchanged; one extraction only.
- Exact-head VMware validation is pending; Worker 1 has not run local tests.


## C10: paper closed-position history record extraction

- Branch: w1/c10-paper-closed-history-record-extraction-20261224.
- Extracts completed PaperClosedPosition construction into a read-only record builder.
- Preserves entry/exit averages, fee allocation, realised P&L and return fraction.
- Preserves timestamps and model provenance.
- Characterization test covers two partial-close fills and weighted exit accounting.
- Exact-head VMware validation is pending; Worker 1 has not run local tests.


## C10: paper fill accounting extraction

- Branch: `w1/c10-paper-fill-ledger-extraction-20261224`.
- Characterization test added before the source extraction, covering two partial BUY slices and persisted order, fill, position, cash, daily P&L and ledger values.
- Split the existing fill transaction into accounting calculation, position/account persistence and order/ledger persistence helpers.
- Keep every operation on the same SQLite connection inside the existing transaction; preserve statement order and formulas.
- Reduce `SQLitePaperTradingStore.apply_fill()` from 288 lines to 47; extracted helpers are 131, 68 and 122 lines.
- No intended trading, fee, P&L, lifecycle, persistence or transaction semantics change.
- Worker 1 has not run local Ruff, mypy or pytest. Exact-head VMware validation is pending.


## W1-10 — extract paper protective-plan audit

- Extract read-only protective-plan consistency checks from paper reconciliation.
- Preserve every diagnostic check and its ordering.
- Add a characterization test for combined protective-plan and deferred-exit metadata faults.
- Test commit precedes the source extraction.
- No ledger mutation or schema change is intended.
- Owner exact-head VMware validation pending; no local tests claimed.


## C10: paper protective-plan fill adjustment extraction

- Branch: w1/c10-paper-protective-plan-fill-adjustment-20261224.
- Extracts the attached exit-plan quantity adjustment from apply_fill().
- Keeps the SQLite connection inside the fill transaction.
- Preserves protective-tranche decrement and remaining-position bound behavior.
- Characterization test pins a partial protective fill and ledger consistency.
- Exact-head VMware validation is pending; Worker 1 has not run local tests.


## W1-10 — extract paper order/fill reconciliation

- Extract order and fill consistency diagnostics from `SQLitePaperTradingStore.reconcile`.
- Preserve issue order, fill-derived daily PnL and realised-PnL accumulation.
- Add a characterization test pinning the exact diagnostic tuple for a corrupt order row.
- Extraction remains behaviour-preserving; no schema or ledger writes change.
- VMware exact-head validation: pending.


## W1-10 — extract paper account/order schema setup

- Move account, baseline and order DDL plus its status index into a dedicated SQLite paper-store helper.
- Preserve the existing table definitions, column order and index.
- Add a characterization test for account, baseline and order schema layout.
- The test was committed before the extraction.
- No migration or ledger-row mutation is intended.
- Owner exact-head VMware validation is pending; no local test run is claimed.


## W1 C10: triggered protective-exit execution extraction

- Extracted the existing post-trigger cancel, revalidation, executable-price preflight and submit path from `process_protective_exits()` into `_execute_triggered_protective_exit()`.
- Preserved cancel-before-submit order, refreshed position/quote checks, deferred-trigger handling and minimum-notional gates.
- Characterization test first added in `99a11829dfd7d51fb5bba18440435279673bb2b6`; source extraction in `d90e5ac15a34299e48e24b91c0ccae6fa63ebc6b`.
- Initial owner VMware run had 687 passed, 1 failed, 1 skipped (82% coverage); the test assumed one result and omitted the pre-trigger open-order result.
- Test-only correction `84c1b8161eeabaa54a6d6975dcc5c740595d0b13` fixed the assertion without production source changes.
- Corrected pre-sync owner run passed at `b43b6ccbbb90bf5b77613b74478e91a455e83466`.
- After main advanced through W2 PR #318, merge commit `7da165be4f3fa14f283424679a464edfa41654d6` synchronized main at `07dd0ee582b0469040fe1aa6cbe8273cc201eb8e` into W1.
- Final synchronized owner VMware run passed: main `07dd0ee582b0469040fe1aa6cbe8273cc201eb8e`, branch `f034928b8a802e392474951ac008570f6f00d91d`, `ALL_BRANCHES=PASS`.
- PR #323 exact-head squash-merged as `d9398383f5ddc322a9c54a26963a62a78cfa2013`; GitHub deleted the task branch. Compact final output had no individual test totals or coverage.


## C10: SymbolRules order validation extraction

- Branch: `w1/c10-symbol-rules-validation-extraction-20261224`; base main: `2fa329702f10cc108d248b19bb93ccf1c00d43c4`.
- Characterization test pins the complete ordered violation tuple across quantity, price, notional, asset, percent-price, open-order and position filters.
- Split `SymbolRules.validate_order()` into a short coordinator and five focused validation helpers.
- Preserve filter-selection logic, Decimal operations, reason strings, early instrument-mismatch return and violation ordering.
- Reduce `validate_order()` from 159 to 36 lines; extracted helpers are 36, 34, 25, 42 and 53 lines.
- Files: `src/crypto_trader/exchanges/base.py`, `tests/test_exchange_adapters.py`, W1 coordination and this change note.
- No intended change to order eligibility, filter semantics, rounding, pricing or risk boundaries.
- Worker 1 has not run local Ruff, mypy or pytest. Exact-head owner VMware validation is pending.


## W1-9 — replace Binance signing assert

- Replace the signing-path `assert` with an explicit normalized authentication failure.
- Add a mock-HTTP regression for missing credentials after the initial preflight check.
- Audit W1-owned Python modules and scripts for other `assert` statements.
- Vulture scan not run: sandbox has no Vulture and DNS prevents clone/package install.
- Dead-code deletion is not claimed; no unverified symbol was removed.
- VMware exact-head validation: pending.


## W1 paper entry unit-cost enforcement

- Consume W2's merged `OrderRequest.maximum_entry_unit_cost` contract without changing its derivation or domain semantics.
- Persist the nullable cap as Decimal text and include it in order idempotency and restart restoration.
- Gate each capped BUY fill on the fresh ask, one slippage application, upward tick rounding and one quote fee.
- Reject over-cap or unavailable-ask fills before mark or paper-ledger mutation; preserve valid earlier partial fills.
- Keep cap-less legacy/manual BUY behavior and reduce-only SELL exits unchanged.
- Files: `trading_execution.py` and `test_trading_execution.py`.
- Regressions: boundaries, missing/stale/future/mismatched ask, legacy fallback, partial/restart/idempotency and SELL exemption.
- Owner VMware exact-head validation pending; no local tests, Ruff or mypy are claimed.


## W1-6 — mock-backed LONG Spot protective OCO

- Add an optional normalized Spot protection capability and OCO request/result types.
- Mock adapter reserves base inventory once for paired SELL take-profit and stop-limit legs.
- Validate price ordering, symbol filters, tracked position and available free base quantity.
- Verify fill/sibling-cancel, whole-list cancellation, halt cleanup and stop-limit gap non-fill.
- Document official Binance OCO endpoints, order-count impact, cancellation semantics and residual stop-limit risk.
- Binance authenticated OCO placement remains unimplemented; no live requests or orders.


## W2-332: production surge timing audit

- Issue: #332; branch: w2/w2-332-production-surge-timing-audit-20261224; synchronized source baseline: main 3cb38fb5cce3c1888cc64a1c47544b6d69be018a.
- Production surge_probability targets +5% before stop anywhere in the full horizon; first-third remains research-only.
- Added quiet-base-conditional cohort: 12 completed contiguous 5m bars, width <=1%, feature close <= L * (1 + 0.05/3).
- Defined all eligible rows across train/calibration/test, invalid-context exclusions, and a four-state early/late/stop/no-event proposal.
- Added synthetic base-context membership and outcome-boundary cases; no target or feature semantics changed.
- W1 PR #341 now enforces/persists the cap in the paper matcher; issue #331 is closed (owner VM ALL_BRANCHES=PASS, no suite totals supplied).
- No label, feature, model, decision, evaluator or execution code changed in this PR.
- No training, backfill, owner-data access, archive scan, replay or OOS evaluation performed.
- PR #342 is docs-only; exact synchronized owner VMware validation pending; research-lead design signoff remains required.


## W2-4 C4 — surge-only forecast contract

- Pre-change main: `07dd0ee582b0469040fe1aa6cbe8273cc201eb8e`.
- Remove directional probabilities/calibration and the three-class training head; preserve surge labels, decisions and expected-return output.
- Bump model-artifact and forecast schemas to version 2; retain the existing feature and label versions.
- Keep historical SQLite decision columns; new decisions leave those legacy columns unset.
- Schema-v1 registry JSON is still listed and decoded by the legacy reader, but is not calibrated for current routing or promotion.
- Tests retain the C2/C6 synthetic forecast/label/decision characterizations and add schema/legacy-row regressions.
- Exact-head VMware validation: pending.


## W2-3 C6 — remove isolated cross-venue research

- Pre-change main: `5e6ffe3bdf297370d8b67e85d70e6b2af9efc396`.
- Caller search found no production imports outside the isolated identity/cross-venue package; callers were its own modules and four dedicated tests.
- Add a fixed single-venue characterization for surge labels, forecasts and LONG decisions before cleanup.
- Remove `asset_identity.py`, the three `cross_venue_*.py` modules, their four tests and four feature-specific docs.
- Move the local-first architecture and multi-strategy research notes to `docs/archive/`; keep short stubs at their old paths for existing links.
- No production surge, market feature, training, model, risk, execution or stored-data code is changed.
- Tests: Ruff passed; strict mypy passed (18 source files); pytest 638 passed / 1 skipped; coverage 82% (Python 3.12.3, 24 Dec 2026).
- Exact-head VMware: main `c0716ecea7d917dbc7631f6b8c9638438e60e142` and C6 `88334fa7644ac5ba2999c7367bfd5b2903e17696` both passed; `ALL_BRANCHES=PASS`.


## W2-2b — versioned lower-third surge entry guard

- Derive the base low only from twelve contiguous, completed 5m candles before the feature candle; require a quiet-base width no greater than 1%.
- Exclude the feature candle from the base and fail closed when the prior window is missing, gapped, incomplete or non-quiet.
- Version 2 decisions require the feature close to be at or below `L * (1 + 0.05 / 3)`.
- Keep the base low as decision-only context, outside the learned additional-feature mapping.
- New decisions identify policy version 2; legacy decisions that omit the field continue to default to version 1.
- Add synthetic guard regressions plus application-level 1m fail-closed and valid 5m order/expiry integration coverage.
- No training, backfill, owner-data replay, real account, credentials or live orders.
- 24 Dec VM: main 15c6716 passed (671 passed / 1 skipped); W2 514dc65 passed Ruff/mypy but had 664 passed / 4 failed / 1 skipped because the application fixture omitted quiet-base metadata. Fixture now derives it via `MarketFeatureEngine`; exact-head retest pending.


## W2 — maximum order quantity risk gate

- Implement H-W1-to-W2-004 in the independent risk boundary.
- Default `RiskLimits.maximum_order_quantity` to the shared exchange hard ceiling.
- Permit stricter limits; reject non-finite, non-positive or above-ceiling limits.
- Reject oversized BUY and reduce-only SELL orders before portfolio approval paths.
- Keep the existing positional `maximum_market_price_age_seconds` argument stable.
- Use `Decimal`; retain the shared constant with no duplicate ceiling.
- Add default, validation, over-limit, reduce-only and in-limit regressions.
- Files: risk module, risk tests, W2 coordination/README status block, this fragment.
- Exact-head VMware: prior run stopped at Ruff E501; corrected and synchronized, retest pending.


## W2 maximum entry unit cost

- Adds policy-v3 `TradeDecision.maximum_entry_unit_cost` using the frozen quiet-base formula.
- Carries the positive Decimal cap to non-reduce-only BUY `OrderRequest` values.
- Refuses new application LONG BUY construction when the cap is absent.
- Keeps the cap outside model inputs; v1/v2 decisions and legacy/manual orders remain readable.
- Documents quote/base units and the paper ask, slippage, tick and fee basis.
- Adds exact/just-over, unsupported-timeframe, legacy and propagation regressions.
- Hands actual fill enforcement and nullable persistence to W1 issue #331.
- VMware: exact-head owner validation required; no merge yet.


## W2-4 — data sufficiency note

- Snapshot: `4ebc5ac27b74ea0c4fa53ed46291bdbda13d575f`.
- Inventory committed surge-label, synthetic-evaluation and mocked archive-import fixtures only.
- Primary synthetic universe: 6 observations, 1 event, one 15m horizon, one UTC date.
- Per-symbol: TOWNS fixture 1/1; five flat controls 0/1 each.
- Seven other primary horizons have no observations in that fixture.
- Custom 3m and 100%-threshold unit cases are excluded from primary counts.
- Mock archive fixtures do not form a real market or supervised-label dataset.
- Real-data/OOS result: none produced; issue #94 / EVIDENCE: ON gate unchanged.
- Docs-only; no Python behavior changes.

## PR #343 — research: add point-in-time surge execution replay (25 December 2026)

- **Status:** squash-merged into `main` as `1493cac69ae310f0281ab86850142f929501b6e7`; issue #333 closed as completed.
- **Pull request:** [#343](https://github.com/NOMORE-M/crypto-ai-trader/pull/343), branch `w2/point-in-time-surge-execution-replay-20261224`.
- **Exact owner VMware validation:** tested main `28bddfb6a02a23c300209e69c38936de1e63dc41` and branch head `6b1077e743cde183d8bd38ee8ffe33eb09047f87`; output `ALL_BRANCHES=PASS`. The pasted summary did not provide Ruff, mypy, pytest totals or coverage; none are asserted here.
- **Scope:** `src/crypto_trader/surge_evaluation.py`, `tests/test_surge_evaluation.py`, and research-only additions to `docs/contracts/model_signal.md`.
- **Result boundary:** deterministic synthetic point-in-time cohort and quote/fill replay correctness only. No owner data, real-data replay, training, backfill, held-out economic/OOS evaluation or market-performance claim.
- **Safety:** production labels/features/decisions/routing/promotion were not changed; issue #94 remains OPEN / NOT ACCEPTED and paper/live-disabled safeguards remain in force.

## PR #428 — fix(exchanges): honor MARKET notional applicability flags
- Merged (UTC): 2026-12-25 16:55:37 UTC
- Merge commit: [c3ab836a0e08a52f53d2c88a1ce358c13079cddf](https://github.com/NOMORE-M/crypto-ai-trader/commit/c3ab836a0e08a52f53d2c88a1ce358c13079cddf)
- Pull request: [#428](https://github.com/NOMORE-M/crypto-ai-trader/pull/428)
- Summary: Corrected SymbolRules missing-reference validation for MARKET orders when NOTIONAL min/max applicability flags are false, preserving LIMIT and enabled-MARKET fail-closed checks with targeted synthetic regressions; also cleared three pre-existing W1 script Ruff findings without behavior changes.


## PR #435 — feat(research): add synthetic-only Q_t four-state outcome labels (26 December 2026)

- Merged (UTC): pending.
- Merge commit: pending.
- Pull request: [#435](https://github.com/NOMORE-M/crypto-ai-trader/pull/435).
- Summary: Added an isolated synthetic-only Q_t four-state label constructor and typed outcome/exclusion records for the eight accepted 5m-base horizons and deduplicated primary/challenger tau variants. Uses Decimal +5%/-6% barriers, stop-first same-candle handling, full-horizon integrity/completeness checks, explicit censor reasons, horizon-neutral Q-episode IDs and distinct horizon/tau evaluation IDs.
- Scope: Research-only module, synthetic tests, design note, <=10-line change fragment, W2 coordination and README status. No production label, model, training, calibration, inference, cohort or execution changes.
- Exact owner VMware validation: pending; no local pytest, Ruff or mypy result is claimed.


## PR #437 — docs(review): approve W1 Binance MARKET notional applicability fix (26 December 2026)

- Merged (UTC): pending.
- Merge commit: pending.
- Pull request: [#437](https://github.com/NOMORE-M/crypto-ai-trader/pull/437).
- Summary: Added W2's independent source-level post-merge review of W1 PR #428. Verified order-type and independent MARKET min/max applicability gates, no-reference false/false MARKET path, enabled-bound fail-closed behavior, LIMIT submitted-price min/max logic, exact regression fixtures, and lane boundaries. Formal verdict: APPROVED.
- Evidence: Records the existing exact-head owner VMware PASS and CI evidence from PR #428; no new tests, lint or type checks were run by this review.

## PR #491 — fix(execution): preserve protective pre-submit quote diagnostics
- Merged (UTC): 2026-12-27 00:06:24 UTC
- Merge commit: [e8e84432b9638d721e37667d6bc6b468504fc019](https://github.com/NOMORE-M/crypto-ai-trader/commit/e8e84432b9638d721e37667d6bc6b468504fc019)
- Pull request: [#491](https://github.com/NOMORE-M/crypto-ai-trader/pull/491).
- Summary: Corrected read-only paper fill diagnostics for internally marked protective reduce-only MARKET SELLs that legitimately use a quote observed before persisted order submission. Preserves the original quote timestamp and price decomposition, reports submission-to-quote as not applicable, retains ordinary-order chronology rejection, and adds an end-to-end synthetic protective-stop regression for the `_ticker_override` path.
- Validation: synchronized with current main `14ae7e4a71a13a66ecdb87adfc384a53d0aaa8ce`; exact owner VMware no-merge validation of the final head is pending. The earlier PASS pair predates this synchronization and is not acceptance evidence for the current head.

## PR #502 — [W2] stress-test Q_t family false-alert upper bounds
- Merged (UTC): 2026-12-27 16:03:58 UTC
- Merge commit: [0bba8b8107db9040a72f430c6aa3b4093a09ef7d](https://github.com/NOMORE-M/crypto-ai-trader/commit/0bba8b8107db9040a72f430c6aa3b4093a09ef7d)
- Pull request: [#502](https://github.com/NOMORE-M/crypto-ai-trader/pull/502)
- Summary: Added deterministic synthetic EWT-1 family false-alert stress harness and 36 tests. Owner code/test-head run passed targeted Ruff, module mypy and 36 pytest cases; 220-scenario × 250-replication grid and six paired 2k/10k sensitivities completed. Full-grid EWT coverage was 95.04% pooled, but 37/220 scenario MC intervals had upper endpoints below 95%; worst symbol-cluster coverage was 50.4% with 48.8% false-pass. EWT/Fano remains PROVISIONAL and arbitrary dependence NOT_EVALUABLE. PR is ready for review; exact final-head VM branch run remains pending and #495 stays open.


## PR #509 — fix(validation): execute branch-local VMware runners fail closed
- Merged (UTC): 2026-12-27 23:54:40 UTC
- Merge commit: [c5231dd9e7bdd5195d89b3cd8de6824d70a3ac74](https://github.com/NOMORE-M/crypto-ai-trader/commit/c5231dd9e7bdd5195d89b3cd8de6824d70a3ac74)
- Pull request: [#509](https://github.com/NOMORE-M/crypto-ai-trader/pull/509)
- Summary: Reworked VMware validation to run environment preflight, repository Ruff, mypy, full pytest and optional suites as independent stages, preserve every stage result, and return non-zero if any required stage fails. Updated the wrapper to execute each exact detached branch's own runner, support explicit candidate-runner overrides for main and non-main targets, and require `ALL_STAGES=PASS` before reporting branch success. Added seven deterministic shell status-propagation scenarios and wrapper-selection regression guards. Exact-head owner validation confirms the W1 harness passes while repository Ruff, mypy and full pytest failures remain visible; no repository-wide PASS is claimed.

## PR #530 — refactor: consolidate repository layout and script ownership (2 January 2027)
- Merged (UTC): 2027-01-02 10:16:21 UTC
- Merge commit: [689e708ef272d9ec7c5e573d1327f30cac2649c8](https://github.com/NOMORE-M/crypto-ai-trader/commit/689e708ef272d9ec7c5e573d1327f30cac2649c8)
- Pull request: [#530](https://github.com/NOMORE-M/crypto-ai-trader/pull/530)
- Summary: Consolidated executable scripts into purpose-owned runtime, validation, maintenance, evidence and research locations; moved all script tests under pytest/shell test directories; established one fail-closed quality runner and exact-ref VMware orchestrator; removed the W2-only runner and retired pinned wrapper; separated SQLite and false-alert CLIs from their reusable libraries; moved the local application start command to `scripts/runtime/run_application.py`; and published a canonical command catalogue. Preserved importable compatibility APIs, existing persisted data/schema contracts, paper-only/live-disabled/training-disabled safeguards, and the TOWNS hard-lock. No workflow YAML, owner-local data or trading behavior changed. Exact-head VMware validation remains pending.

## PR #532 — fix(config): default model training and history bootstrap off

- Merged (UTC): 2027-01-02 11:24:46 UTC
- Merge commit: [0f01b6727599f9e854af13ddc82d1f2dbf3b28c2](https://github.com/NOMORE-M/crypto-ai-trader/commit/0f01b6727599f9e854af13ddc82d1f2dbf3b28c2)
- Pull request: [#532](https://github.com/NOMORE-M/crypto-ai-trader/pull/532)
- Summary: Make absent configuration fail safe by defaulting scheduled model training and historical bootstrap to disabled in runtime config factories, dashboard setting defaults and `.env.example`. Preserve explicit environment/dashboard `true` overrides and the paper LONG Spot order notional. Add regressions for default config/factory construction, scheduling suppression and direct manual-queue rejection without invoking the HTTP route or starting training/bootstrap.
- Validation: pending exact-head owner VMware no-merge run and W1 report publication.


## PR #533 — feat(security): add offline TOWNS trust verification and persistent STOP

- Merged (UTC): pending.
- Merge commit: pending.
- Pull request: [#533](https://github.com/NOMORE-M/crypto-ai-trader/pull/533).
- Summary: Implemented owner-pinned offline Ed25519/DSSE trust verification, separate exact-cohort #94 readiness and one-run #376 task permissions, persistent owner-only STOP, protected host-local trust files, and a durable append-only one-shot nonce ledger with strict signed scope and replay checks. Wired the TOWNS runner and direct helper entrypoints through manifest-bound, single-use permits. Added deterministic synthetic-key/temp-directory regressions and documented owner provisioning and rollback boundaries. No owner host provisioning, real key handling, TOWNS invocation, market data, app/runtime, training, calibration, replay, evaluation, promotion, testnet, live activity or workflow edits occurred.
- Validation: worker environment had no mounted repository checkout or SSH/VM execution tool. Local resolver, focused tests, Ruff, strict mypy, full pytest and shell checks are NOT RUN in this session. Exact-head owner VMware no-merge validation is required before merge. The PR remains draft and TOWNS remains hard-locked; owner provisioning/attestation is a separate post-merge gate.

- Owner exact-head VMware result (published in [#376 comment 8308614154](https://github.com/NOMORE-M/crypto-ai-trader/issues/376#issuecomment-8308614154)): main passed all stages at `ff1c6d395d06c8e32e423064dab711dc63deea3a`; candidate head `69b874a2657604d34e95891e5467dee26c3edb1f` failed Ruff (three unused ledger-state variables, two missing `Sequence` annotations/imports and unsorted test imports), strict mypy (the same code issues plus the absent `cryptography` package in the owner's active virtualenv), and pytest collection (the absent package prevented importing the verifier and its tests). All candidate shell checks passed; the report publisher succeeded. This is a validation FAIL, not a partial acceptance.
- Corrective follow-up: use the ledger epoch/time variables to enforce nondecreasing claim history and reject future claims; import `Sequence`; bind permit identity through its verified context; restore Ruff's required import grouping for runner helper aliases; and sort test imports. Added synthetic regressions for decreasing trust epochs/timestamps and future ledger claims. The exact-head run has not yet been repeated.
- The VMware runner reused the owner's existing `.venv`, which did not contain the already-declared project dependency `cryptography>=51.0.1`. Before the next exact-head run, install that dependency into the same active virtualenv (for example, `python -m pip install 'cryptography>=51.0.1'`). No owner environment or untracked local files were modified by this worker.
- PR remains DRAFT; no merge or TOWNS execution is authorized.
