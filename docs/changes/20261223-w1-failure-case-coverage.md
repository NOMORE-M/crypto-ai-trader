# W1-5 — execution failure-case coverage

- Exercise persistent paper partial-order recovery and idempotent duplicate submission across restart.
- Cover both Binance POST-timeout query outcomes: recover a found order; preserve an unresolved outcome without a second POST.
- Deduplicate repeated Binance trade IDs when aggregating commissions.
- Refresh the Binance clock and replay a signed read once after timestamp error `-1021`.
- Assert rate-limited mutations are not retried, while read retry/backoff remains covered.
- All venue interactions use `httpx.MockTransport`; paper DB tests use isolated temporary or in-memory stores.
- No VMware validation was run by Worker 1; owner exact-head validation is required.
