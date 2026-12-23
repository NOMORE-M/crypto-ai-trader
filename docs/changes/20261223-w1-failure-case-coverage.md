# W1-5 — execution failure-case coverage

- Exercise persistent paper partial-order recovery and idempotent duplicate submission across restart.
- Resolve an ambiguous Binance order POST timeout by querying the same client order ID after restart.
- Deduplicate repeated Binance trade IDs when aggregating commissions.
- Refresh the Binance clock and replay a signed read once after timestamp error `-1021`.
- Assert rate-limited mutations are not retried, while read retry/backoff remains covered.
- All venue interactions use `httpx.MockTransport`; paper DB tests use isolated temporary or in-memory stores.
- No VMware validation was run by Worker 1; owner exact-head validation is required.
