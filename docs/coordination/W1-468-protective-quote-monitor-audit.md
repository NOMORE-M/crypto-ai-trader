# W1 #468 — protective quote and monitor source audit

Baseline main: `dc66f876cb624e4fe0a33d132a1e455c1b7eef18`; branch: `w1/protective-quote-monitor-guard-20261226`. Source review only; synthetic tests were authored, not run in this connector environment.

## SAFE / GAP / UNKNOWN matrix

| Observation | BUY entry | SELL / LONG protection | Evidence / disposition |
|---|---|---|---|
| Missing executable side | Missing ask cannot produce a paper fill: MARKET BUY remains resting; LIMIT BUY retains submitted-limit validation and waits for ask. Binance Spot MARKET BUY preflight now rejects missing ask as UNAVAILABLE; LIMIT BUY remains limit-priced. | Missing bid cannot produce a paper SELL fill. A triggered protective SELL is durably deferred with no executable price; this branch also increments the persisted quote-failure streak and does not reset it until a positive bid is available. | **SAFE** — `trading_execution.py:4576-4592, 5525-5615`; `spot.py:1917-1922`; tests below. |
| Stale quote | Whole ticker rejected before risk approval or financial mutation. | Whole ticker rejected before trigger evaluation / mark mutation; protective failure is counted and a latched trigger remains pending. | **SAFE** for age limit; default maximum age is 5s (`trading_execution.py:456, 4670-4675`). |
| Wrong instrument | Exact instrument equality required before use. | Same exact-identity guard; no quote substitution across instruments. | **SAFE** — `trading_execution.py:4649-4655`. |
| Non-positive / non-finite prices | Last and every present bid/ask must be positive finite; missing ask remains unavailable rather than a last-price fallback. | Same validation; missing/zero/non-finite bid cannot price an exit. | **SAFE** — `trading_execution.py:4656-4663, 4766-4795`. |
| Crossed quote | Bid greater than ask is rejected. | Same crossed-book rejection. | **SAFE** — `trading_execution.py:4664-4669`. |
| Future-dated quote | More than 5s ahead of local clock is rejected; no fill or risk approval. | Same validation and failure accounting. | **APPROXIMATION / GAP** — up to 5s future is tolerated (`trading_execution.py:56, 4670-4675)); input `MarketTicker.observed_at` is local receipt time, not a native venue event time (`market_intelligence.py:1298-1314`). |

## Counter, recovery and visibility

- The existing 3-consecutive-failure threshold is retained. It matches the default 5s protective-monitor cadence: three consecutive scheduled observations reach the halt threshold; the count is per persisted exit plan/instrument. The count has an additive SQLite migration default of zero and is restored by the row mapper (`trading_execution.py:58, 718-739, 1232-1242, 1326-1354, 3163-3224`; cadence `learning_application.py:4480-4483`).
- At threshold, the order lock serializes the state transition; pending non-reduce-only orders are cancelled and new risk-increasing submissions are rejected. Reduce-only exits are not blocked (`trading_execution.py:4435-4447, 4682-4717, 4998-5012`).
- A deferred stop/trailing/target/horizon trigger remains latched across a price rebound. A fresh executable bid resets the streak and allows the protective exit to proceed; a missing bid does not reset it (`trading_execution.py:5525-5615, 5693-5765`).
- Logs are transition-based: one outage-start warning, one threshold error and one recovery info log per failure streak, rather than one warning per poll (`trading_execution.py:4682-4738`). No `assert` statements remain in the W1 execution module.
- Existing diagnostics expose monitor running/interval/check/error/last-check fields through `/api/health`, and position-level protective status, deferred reason, trigger, side, price basis and checked time through `paper_portfolio_status()` (`learning_application.py:5142-5155, 6245-6347, 6497-6515, 9153-9187`). The durable per-plan consecutive count remains available from `PaperExitPlan` / `get_exit_plan()`; the existing application payload does not currently serialize that count. No W2-owned serializer was changed.

## Focused synthetic coverage

- Existing BUY tests: missing ask waits without fill/mutation (`tests/test_trading_execution.py:1583-1637`); stale quote rejects before risk approval (`:3099-3114`); stale/future/mismatched quotes reject (`:1739-1786`). Binance adapter test covers missing-ask MARKET BUY fail-closed and LIMIT BUY submitted-price control (`tests/test_binance_spot_adapter.py:1546-1605`).
- Existing SELL tests: stale/future/wrong-instrument/non-positive/crossed quotes reject without financial mutation (`tests/test_trading_execution.py:409-469`); missing/zero bid at protective trigger defers without mark or ledger mutation (`:319-401`); stale executable recheck is counted (`:3357-3397`).
- New #468 regression covers fresh-but-missing bid through repeated polls and SQLite restart, threshold halt, no financial mutation, one-time outage/threshold/recovery logs and successful recovery on a fresh positive bid (`tests/test_trading_execution.py:3401-3480`); existing threshold/recovery test also asserts one outage-start log (`:3489-3580`).

## Explicit unknowns / boundary

This audit does not add native quote event time, snapshot identity, bid/ask size or venue trade linkage. Those remain W2/shared-contract questions already recorded in W1 handoffs #016 and #017. A locally fresh price-only ticker is not proof of displayed liquidity, queue position or exchange fillability. No W2 code, owner runtime/data, credentials, authenticated endpoint, public exchange call, capture/backfill, training, real-data replay, OOS/economic evaluation, testnet or live action was used.
