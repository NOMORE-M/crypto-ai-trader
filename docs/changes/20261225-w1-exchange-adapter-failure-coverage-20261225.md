# W1 exchange-adapter failure-path coverage
- Extend `PaperExchangeAdapter` proxy/lifecycle and exchange-mismatch tests.
- Cover HTTP 418 ban response without retry or sleep despite a read retry budget.
- Cover signed Binance mutation timestamp rejection without automatic replay.
- Existing tests already cover paper restart/duplicate submit and Binance timeout/query, duplicate trades, GET clock skew and 429 handling.
- Files: `tests/test_exchange_adapters.py`, `tests/test_binance_spot_adapter.py`, W1 coordination.
- No production adapter source changed.
- Tests not run locally; exact-head owner VMware validation pending.
- Safety: mocks only; no credentials, private API, testnet, owner data or live activity.
