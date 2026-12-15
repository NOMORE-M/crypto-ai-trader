# Operator Handoff — Historical Spot Data Audit (2026-12-15)

## Purpose

This note preserves the owner-PC state from the December 14–15, 2026 Binance Spot historical-data work so a new chat can continue without repeating imports, creating more backups, or re-investigating resolved gaps.

## Repository checkpoint

- Repository: `NOMORE-M/crypto-ai-trader`
- Default branch: `main`
- Latest confirmed main commit at handoff: `d234e98c9ff5a771d4a68821601dddf6d2d9f881`
- PR #89, **UI: dark dashboard and mobile-friendly tables**, merged at 2026-12-14 19:23:27 UTC. It adds the dark dashboard palette, sticky section navigation, and mobile labelled-card layouts at viewport widths up to 900px. PR #89's description says browser visual testing and local application/API tests were not run.
- PR #88, **fix(data): tolerate exact repeated Binance Spot kline rows**, is merged at `71ccf088089aad4c1eaed2d157dcfb6d0c3aa13e`. Its focused importer tests passed (23); Ruff and strict mypy passed; the full suite reported 477 passed, 1 skipped, 83% source coverage in the tested worktree.
- The current `docs/CHANGE_HISTORY.md` ended at PR #88 when this handoff was prepared. This PR should add PR #89's merge metadata and its own handoff entry.

When syncing the owner PC, inspect `git status --short --branch` first so local untracked files and backup artifacts are preserved. Fetch and fast-forward to current `origin/main`; do not hard-reset or clean untracked files.

## Owner-PC data locations and operating constraints

- Repository checkout: `~/GitHubTraderBot`
- Active virtual environment in the recent terminal sessions: `.venv`
- Live market database (HDD): `/mnt/archive/crypto-ai-trader/data/market_data.sqlite3`
- Full data directory: `/mnt/archive/crypto-ai-trader/data`
- Previously verified pre-import backup: `/mnt/archive/crypto-ai-trader-backups/pre-usdt-kline-import-20261214-122045`
- Audit directory: `~/crypto-ai-trader-coverage-20261214T044338Z`

The owner explicitly wants to avoid accumulating further backups. Reuse the existing verified backup where the importer requires it; do not create another backup unless the owner specifically requests one. Keep all database work on the HDD path above, not the repository's local `data/` directory on the SSD.

The owner also requires long-running commands to stay attached to one foreground terminal, with live progress and the prompt returning only after completion. Do not use `nohup`, background `&`, or separate progress-monitoring commands for these jobs. Do not recommend shell `exit` commands or `$?` exit-code checks. For future imports, ensure the trading application is stopped before applying changes. Live trading remains unimplemented/locked; paper trading only.

## Historical import status

The target is Binance Spot, USDT-quoted, 5-minute klines, with six monthly archives per symbol per six-month batch.

### 2024-12 through 2025-05

The original batch report recorded:
- 3,240 archives requested
- 1,838 validated
- 1,402 unavailable
- 15,810,810 new candles
- `applied: true`

### 2025-06 through 2025-11

The first apply attempt stopped at `LITEBUSDT-5m-2025-08.zip`. A subsequent resume list began at `LITEB/USDT` and excluded the five tokenised-stock pairs that did not yet belong in that historical period: `LITEB/USDT`, `METAB/USDT`, `MSFTB/USDT`, `PLTRB/USDT`, and `QQQB/USDT`.

The resumed HDD log recorded:
- 262 symbols
- 1,572 archives requested
- 1,047 validated
- 525 unavailable
- 9,092,652 new candles
- `applied: true`

### 2025-12 through 2026-05

The 535-symbol list excluded those same five later tokenised-stock pairs. The first sequential attempt was slow and was interrupted. A later three-worker foreground run reported all 535/535 symbols completed and wrote per-symbol reports before each DONE message. The terminal was interrupted during the final coordinator wait/summary, after the last symbol had reported DONE. Treat the per-symbol reports as the evidence; do not rerun the whole six-month import just to obtain a prettier summary.

### 2026-06 through 2026-11

The eight-worker foreground runner processed all 540 symbols, including all five tokenised-stock pairs. Its final summary was:

| Metric | Result |
|---|---:|
| Symbols processed | 540 / 540 |
| Successful, including resumed | 540 |
| Failed | 0 |
| New candles inserted | 0 |
| Already-present candles matched | 24,969,870 |
| Archives validated | 2,913 |
| Archives unavailable | 327 |

The zero new-candle result means the imported archive rows were already present and matched; the run did not add another 24.97 million rows. All reports were saved.

Report directory:
`~/crypto-ai-trader-coverage-20261214T044338Z/kline-2026-06_to_2026-11-symbol-reports`

Classification CSV:
`~/crypto-ai-trader-coverage-20261214T044338Z/kline-2026-06_to_2026-11-symbol-reports/archive-gap-classification.csv`

The 540-symbol input list is:
`~/crypto-ai-trader-coverage-20261214T044338Z/stored-usdt-spot-symbols-2026-06_to_2026-11.txt`

The archive-month pattern classification was:
- 422 symbols had all six months available.
- 110 symbols had only a missing prefix (first available archive between July and November).
- 8 symbols had all six months unavailable.
- 0 symbols had internal missing months or missing suffixes.

The 327 unavailable archives consisted of 279 months preceding the first available month for the 110 later-starting symbols, plus 48 archives for the eight symbols with no trading history in this window. The eight all-unavailable symbols were COSTB, MINIMAXB, MON, PREDICT, TENCENTB, XIAOMIB, ZHIPUB and ZHONGJIB. Prior listing-date checks found these began trading after the 2026-06 through 2026-11 window. The five specifically tracked tokenised-stock pairs (LITEB, METAB, MSFTB, PLTRB and QQQB) were included in the 540-symbol run and each reported 44,190 already-present candles and zero unavailable archives.

Do not rerun the June–November batch. The reports are complete.

## Read-only timeframe coverage audit

Audit JSON:
`~/crypto-ai-trader-coverage-20261214T044338Z/read-only-timeframe-continuity-audit.json`

The audit queried Binance crypto Spot rows in `market_candles` and made no database changes.

| Timeframe | Symbols | Candles | First stored date (UTC) | Last stored date (UTC) |
|---|---:|---:|---|---|
| 1m | 540 | 17,029,217 | 2026-10-31 | 2026-12-12 |
| 5m | 540 | 82,055,500 | 2024-12-01 | 2026-12-14 |
| 1h | 1,390 | 5,695,486 | 2026-06-12 | 2026-12-09 |

Within-month cadence scan:
- 1m: 1,084 symbol-months checked; 2 flagged months; 1,740 estimated absent one-minute intervals; 0 off-grid months.
- 5m: 9,269 symbol-months checked; 3 flagged months; 564 estimated absent five-minute intervals; 0 off-grid months.
- 1h: 9,336 symbol-months checked; 2 flagged months; 27 estimated absent hourly intervals; 0 off-grid months.

These counts are candidate absent intervals calculated between the first and last stored candle in each month. They are not by themselves proof of missing data because a market may have no trades or may be under a trading suspension.

### Seven flagged discontinuities inspected

| Timeframe | Symbol | Gap (UTC) | Assessment |
|---|---|---|---|
| 1m | CYPHB/USDT | 2026-12-10 23:59 → 2026-12-11 14:30 | Binance corporate-action/reverse-split suspension; trading resumed at 14:30. |
| 1m | SNXXB/USDT | 2026-12-07 23:59 → 2026-12-08 14:30 | Binance corporate-action/reverse-split suspension; trading resumed at 14:30. |
| 5m | SNDKB/USDT | 2026-11-20 00:25 → 2026-11-20 14:30 | Binance forward-split suspension; trading resumed at 14:30. |
| 1h | SNDKB/USDT | 2026-11-20 00:00 → 2026-11-20 14:00 | Same SNDKB suspension. |
| 1h | SNXXB/USDT | 2026-12-07 23:00 → 2026-12-08 14:00 | Same SNXXB suspension. |
| 5m | USUAL/USDT | 2024-12-17 08:55 → 2024-12-18 11:00 | Pre-market ended and regular Spot trading opened the following day. |
| 5m | RED/USDT | 2025-03-06 08:55 → 2025-03-06 16:00 | Spot opened at 13:00. Read-only Binance aggregate-trade requests for 13:00–14:00, 14:00–15:00 and 15:00–16:00 all returned HTTP 200 with empty trade lists. No evidence of missed trades in those three hours. |

The exact gap inspection was read-only. No candle repairs are justified by the evidence collected. Do not manufacture candles or patch these intervals.

## Next task for the new chat

**Next recommended task: a read-only per-symbol data-freshness audit across 1m, 5m and 1h.**

The earlier timeframe scan only gave global first/last dates. It did not establish each symbol's latest candle or whether that candle is stale for its trading schedule.

The next audit should:
1. Report each symbol's latest candle timestamp per timeframe for the 540-symbol USDT Spot universe.
2. Calculate age relative to a single captured UTC audit time.
3. Separate continuous crypto markets from tokenised stocks and other instruments with scheduled sessions; do not use one universal staleness threshold.
4. Distinguish a no-trade interval from an ingestion failure where public aggregate-trade evidence can resolve it.
5. Save CSV/JSON outputs in the existing audit directory, without writing to SQLite.
6. Summarise stale, current, no-history and not-applicable symbols; inspect outliers before recommending any backfill.

Do not start another historical import, create a new backup, restore a database, or alter candle rows as part of this freshness audit.

## Suggested opening instruction for the next chat

“Read `docs/OPERATOR_HANDOFF_2026-12-15.md` on the current GitHub main branch first. The 5-minute Binance Spot history through November 2026 has already been imported/verified and the read-only gap review found no repairable missing candles. Continue with the next recommended read-only per-symbol freshness audit across 1m, 5m and 1h. Use the HDD database at `/mnt/archive/crypto-ai-trader/data/market_data.sqlite3`. Do not create more backups, do not rerun historical imports, keep long commands in one foreground terminal with live progress, and do not use shell exit-code checks or exit commands.”
