# W2-4 — surge data sufficiency from committed synthetic and archive fixtures

**Snapshot:** `main` at `4ebc5ac27b74ea0c4fa53ed46291bdbda13d575f` (24 December 2026, Sydney). This is a repository-fixture inventory, not a market-data study. No owner-local database, model registry, artifact, paper ledger or catalogue was opened. No training, backfill, fitting or out-of-sample evaluation was run.

## Event and horizon definition

The default labeler defines a surge as the future high reaching at least **entry × 1.05** before a future low reaches **entry × 0.94**. Entry is the next candle open; a same-candle stop/target collision is resolved stop-first. Label version 5 fingerprints this policy. The eight configured primary horizons are **15m, 30m, 1h, 4h, 8h, 12h, 18h and 24h**. The research harness requires complete, contiguous, correctly aligned forward candles; invalid/incomplete horizons are exclusions, not negative events. See [labeler and default horizons](https://github.com/NOMORE-M/crypto-ai-trader/blob/main/src/crypto_trader/learning_application.py#L100-L112), [surge-before-stop logic](https://github.com/NOMORE-M/crypto-ai-trader/blob/main/src/crypto_trader/learning_application.py#L482-L516), and [frozen evaluation protocol](https://github.com/NOMORE-M/crypto-ai-trader/blob/main/docs/contracts/model_signal.md#L140-L160).

## Primary eight-horizon synthetic-universe fixture

The committed universe test in [test_surge_evaluation.py](https://github.com/NOMORE-M/crypto-ai-trader/blob/main/tests/test_surge_evaluation.py#L171-L201) creates six symbols, one forecast observation per symbol, and one 15-minute future path per observation. All observations fall on **2026-01-01 UTC**. Only the synthetic TOWNS path reaches the +5% target before the -6% stop. Five flat controls do not. The test asserts one complete scan and one early surge.

| Primary horizon | Observations in this fixture | Positive surge events | Symbols with an event | UTC dates represented |
|---|---:|---:|---:|---:|
| 15m | 6 | 1 | 1 | 1 (2026-01-01) |
| 30m | 0 | 0 | 0 | 0 |
| 1h | 0 | 0 | 0 | 0 |
| 4h | 0 | 0 | 0 | 0 |
| 8h | 0 | 0 | 0 | 0 |
| 12h | 0 | 0 | 0 | 0 |
| 18h | 0 | 0 | 0 | 0 |
| 24h | 0 | 0 | 0 | 0 |

The 15m per-symbol breakdown is: **TOWNS/USDT 1/1 event/observations; FLAT1/USDT through FLAT5/USDT each 0/1**. These names and prices are test data, not evidence that TOWNS/USDT surged in the market. The other seven horizons have no fixture observations; their zero counts mean “not represented by this fixture”, not “no real events”. The harness report has by-horizon, by-symbol and by-UTC-day slices, but the committed synthetic universe supplies only this one date and one horizon.

## Other labeler unit cases (not primary-horizon support)

[test_learning_application.py](https://github.com/NOMORE-M/crypto-ai-trader/blob/main/tests/test_learning_application.py#L436-L520) includes two synthetic default-threshold 3m examples: one early target hit and one late target hit. A separate 3m same-candle stop-first example is a non-event. The 3m horizon is not one of the configured eight. Another one-minute test sets the threshold to **100%**, so it is not comparable to the default +5% event definition. These are individual branch/edge-case assertions, not a sampled symbol universe or time series and must not be pooled into horizon-frequency estimates.

## Mocked Binance archive-import fixtures

The archive tests build ZIP/CSV bytes in memory and serve them through an HTTP mock; they are parser/importer regressions, not downloaded Binance history. The main multi-candle kline fixture in [test_binance_public_data.py](https://github.com/NOMORE-M/crypto-ai-trader/blob/main/tests/test_binance_public_data.py#L268-L315) contains **18 unique contiguous 5m candles** for synthetic CGPT/USDT, after 15 exact duplicate rows are discarded. The unique rows span 2026-04-26 00:00 through 01:25 UTC (18 opens); every row has O/H/L/C = 100 / 101 / 99 / 100.5. No high reaches the default +5% target from the 100 next-open reference. The importer test creates no feature/forecast rows and therefore supplies **zero supervised label examples**; it is not a frequency denominator.

Other kline importer tests contain isolated one-candle BTC rows (2024-12-01 and 2025-01-01), or a missing archive response. A single candle cannot support a complete forward outcome horizon. The aggTrade archive fixtures use two raw trades for 2024-12-31 or one raw trade for 2025-01-01; the importer materialises 288 synthetic five-minute flow-observation buckets per fixture, not OHLC candles or surge outcomes. These rows are excluded from event counts. See [archive test helpers](https://github.com/NOMORE-M/crypto-ai-trader/blob/main/tests/test_binance_public_data.py#L65-L150), [single-candle kline fixtures](https://github.com/NOMORE-M/crypto-ai-trader/blob/main/tests/test_binance_public_data.py#L176-L245), and [aggTrade fixture](https://github.com/NOMORE-M/crypto-ai-trader/blob/main/tests/test_binance_public_data.py#L681-L710).

## Sufficiency conclusion and evidence boundary

The committed fixtures demonstrate that the labeler and evaluator exercise positive, negative, early, late, stop-first, incomplete-window and archive-import cases. They do **not** provide a usable estimate of real surge-event frequency per primary horizon, per market symbol, or across daily/weekly/monthly windows. The only explicit primary-horizon universe fixture is six synthetic 15m observations on one UTC day with one synthetic event; the archive-import fixtures are mocked and too limited to establish a historical market sample. No actual archive OHLC corpus, complete eligible instrument universe, or real event counts were assessed in this note.

**Real-data/OOS results: none produced.** Issue #94 remains the data/evidence gate; do not start the TOWNS replay, training, backfill or owner-data evaluation unless the task explicitly contains `EVIDENCE: ON` and the issue gate is accepted.