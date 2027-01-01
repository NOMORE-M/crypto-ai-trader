# H-W1-to-W2-019 — Paper entry latency diagnostics

**Status:** W1 [PR #485](https://github.com/NOMORE-M/crypto-ai-trader/pull/485) merged as `cedb7c863378e0a3313dc37644253fa3d40bc60b`. Its post-merge pre-submission-quote finding from W2 [PR #488](https://github.com/NOMORE-M/crypto-ai-trader/pull/488) is addressed by W1 [PR #491](https://github.com/NOMORE-M/crypto-ai-trader/pull/491) on branch `w1/protective-exit-latency-diagnostics-20261227`; exact owner VMware validation is pending.

## Source and metric contract

- `PaperOrderExecutionDiagnostics` is derived read-only from `paper_orders.created_at` and each persisted `paper_fills` row; no duplicate timestamp columns are added (`src/crypto_trader/trading_execution.py:719-758, 869-1229, 1890-1968, 5771-5780`).
- Per slice: `submission_to_quote_ms = quote_observed_at - order.created_at`; `quote_to_fill_ms = filled_at - quote_observed_at`; `submission_to_fill_ms = filled_at - order.created_at`. Milliseconds are integer-truncated from UTC-aware elapsed time.
- First fill is the earliest known fill timestamp, but is reported only when every slice has a known fill time (otherwise first-fill identity is ambiguous). Per-slice rows remain ordered by persisted fill sequence.
- Each latency summary reports filled-quantity-weighted mean, covered/unknown slice counts, and covered/unknown base quantity. UNKNOWN slices are excluded from the weighted mean; no missing time is imputed.
- BUY: midquote `(bid+ask)/2` when both are present; spread crossing `ask-midquote`; execution residual `fill_price-ask`; all-in unit debit `fill_price*(1+fee_rate)`.
- Reduce-only SELL: midquote when both sides are present; spread crossing `midquote-bid`; execution residual `bid-fill_price`; all-in unit proceeds `fill_price*(1-fee_rate)`. Missing opposite-side prices do not get inferred.
- Execution residual is the signed difference from the same-side reference after configured simulator slippage, limit capping (when applicable) and tick rounding; it is **not** pure market impact, queue cost, depth walking or realized exchange slippage.
- `quote_observed_at` missing means quote-based latency UNKNOWN, even where stored price/fee inputs still permit price decomposition. Fully legacy all-NULL quote/cost provenance leaves price decomposition UNKNOWN. For a persisted internal protective-exit order only, a fresh quote may be selected before the later paper order row is created: preserve the UTC quote timestamp and price evidence, set `quote_selected_before_submission=true`, and report `submission_to_quote_ms=NULL` as not applicable; quote-to-fill remains measured from the original observation time. Ordinary orders still reject quote-before-submit chronology. Invalid order/side/instrument identity, quote-after-fill, fill-after-order-update, fee, slippage, fill-price or BUY-cap provenance is rejected.
- `OrderRequest.created_at`/persisted paper order creation time is a local paper submission-start time only. There is no forecast-availability timestamp in W1 paper rows, so forecast-to-submit latency cannot be calculated. This is local simulator timing, not exchange/network acknowledgement latency.
- No snapshot identity/native event time/displayed size exists in the current shared contract on main; this task does not solve replayed-snapshot reuse or prove displayed-liquidity capacity. W1 #472 remains blocked pending W2 #467 contract merge.
- Tests are synthetic and authored in `tests/test_trading_execution.py`; no connector-side Python/Ruff/mypy execution or VM result is claimed. Exact owner VMware output is the acceptance gate.

## W2 post-merge review correction — protective-exit pre-submit quote

W2 PR #488 identified that `_execute_triggered_protective_exit()` obtains a valid ticker before submitting the reduce-only MARKET SELL, while the paper order's persisted `created_at` is sampled later. The fill path preserves the quote's actual earlier `observed_at`; the original diagnostics incorrectly rejected it.

W1's correction is deliberately provenance-gated by the existing persisted `PaperOrderDetails.is_protective_exit` bit, which is set only through the internal protective-exit origin token. The flag is accepted only with SELL / MARKET / reduce-only order shape. A pre-submit timestamp on an ordinary order remains a hard diagnostic error. The per-fill diagnostic now exposes `quote_observed_at` and `quote_selected_before_submission`; `submission_to_quote_ms` is NULL for that protected pre-submit selection, while `quote_to_fill_ms`, `submission_to_fill_ms` and bid/midquote/price decomposition remain available.

The added regression drives a real synthetic stop-trigger path through the `_ticker_override`, then verifies fill completion and truthful diagnostics. This is an observability correction only; it does not alter execution or accounting.
