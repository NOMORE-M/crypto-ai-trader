# C10: Binance Spot signed-request preparation extraction

- Branch: w1/c10-binance-request-signing-extraction-20261224.
- Extracts credential validation, clock freshness, timestamp, recvWindow and HMAC construction into _prepare_signed_request().
- Preserves the copied parameter mapping and returned API-key header value.
- Characterization test pins caller-parameter immutability and the exact HMAC signature.
- Does not change request retry, mutation, or timestamp-skew replay handling.
- Exact-head VMware validation is pending; Worker 1 has not run local tests.
