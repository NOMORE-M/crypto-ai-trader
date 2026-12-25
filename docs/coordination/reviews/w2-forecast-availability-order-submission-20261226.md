# W1 review — forecast availability before paper order submission

**Date:** 26 December 2026  
**Target:** [W2 PR #409](https://github.com/NOMORE-M/crypto-ai-trader/pull/409), head `02a3bfe559cd97880d03a688cdac8460e7dd1c1b`; review requested by [issue #406](https://github.com/NOMORE-M/crypto-ai-trader/issues/406).  
**Review base:** main `7981e37d499d353c2b946af2532bce1f7ac4bfc4`.

| Contract | Source and tests | Verdict |
|---|---|---|
| Future forecast availability | `ai_prediction_decision.py:486-516` samples the clock after inference and rejects `generated_at > checked_at`; equality is accepted. `tests/test_ai_prediction_decision.py:666-713` covers future (+4s), equal-now and over-five-second feature-to-generated timestamp cases. | **SAFE** for this bounded guard. |
| Actual application submission boundary | `learning_application.py:6797-6861` samples submission time after the flat-position check, requires it to be at/after forecast generation and the first future candle open, rechecks horizon expiry, and passes the same value to the order builder and `OrderRequest.created_at`. Tests at `test_learning_application.py:1977-2109` cover future forecast/no order, candle-open gate, equal-now submission and post-request quote receive time. | **SAFE** for the synchronous application path. |
| Normal paper execution quote | On current main, `trading_execution.py:3237-3257` persists the order under the order lock before the normal path fetches a quote at `3318-3328`; `_get_valid_ticker()` calls the configured market-data source at `3490-3493`. The ordinary application call does not pass `_ticker_override`. | **SAFE** for the ordinary entry path. |
| Adapter timestamp and freshness | `market_intelligence.py:1158-1216` issues HTTP requests and only returns a successful response after retries; there is no cached ticker reuse in this path. `get_ticker()` at `1298-1314` stamps `observed_at=datetime.now(UTC)` after the response. `exchanges/binance/spot.py:274-286` checks age/future skew; `exchanges/paper.py:59-60` delegates without caching. | **SAFE** for the configured Binance/Paper adapter path reviewed. |
| Side, costs and lifecycle invariants | W1 execution remains unchanged by #409. `trading_execution.py:3570-3611` uses BUY ask / SELL bid and adverse slippage; the matcher retains cap, min-notional, fill and fee accounting. Existing W1 tests include `test_market_buy_uses_ask_slippage_fee_and_updates_portfolio`, `test_valid_bid_sell_preserves_lot_rounding_minimum_slippage_and_fee`, and the file-backed protective-exit restart/stale-quote/rebound regression at `test_trading_execution.py:463-550`. | **SAFE** in the reviewed diff; no W1 execution source or tests are changed. |
| Model generation timestamp semantics | `learning_application.py:1975-1987` still has `LinearPredictionModel.predict()` set `generated_at=features.as_of`. That is feature event-time, not measured inference-completion wall time. Synchronous prediction returns before the application can submit, so the call sequence is causal, but this field is not independent proof of runtime availability or elapsed inference time. | **FOLLOW-UP REQUIRED** before using `generated_at` as wall-clock availability evidence. See H-W1-to-W2-013. |

## Disposition

**SAFE WITH FOLLOW-UP; non-blocking for PR #409's narrow future-timestamp and submission-order guard.** The PR closes the supplied future-generated forecast acceptance case and adds the requested candle-open gate. A separate W2-owned injected-clock/model-port follow-up is required to represent actual inference completion without changing historical feature event-time semantics. Do not treat the current linear model's `generated_at` as an independently measured wall-clock timestamp.

The reviewed normal entry path has no cached quote path: the request is persisted, then the Binance public ticker GET is performed and timestamped on successful response receipt. Triggered protective exits intentionally use their just-fetched validated trigger quote through the private override path; that distinct W1 flow was not changed by #409 and retains its existing recovery/ledger regressions.

**Repository state:** after W1 PR #408 merged, main advanced to `7981e37d499d353c2b946af2532bce1f7ac4bfc4`. GitHub compare reports PR #409 head `02a3bfe559cd97880d03a688cdac8460e7dd1c1b` as 19 commits ahead / 1 behind and its current PR metadata reports `mergeable=false`. W2 must synchronize its own branch to current main and rerun the required exact-head VMware validation before merge. This review does not alter W2 files or branch.

**Validation performed by W1:** source/diff review only. No local pytest, Ruff or mypy run, and no VM result is claimed for PR #409. The supplied VM PASS applied to W1 PR #408's exact head/base pair only.
