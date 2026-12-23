# W1-10 — extract Binance Spot available-balance checks

- Extract buy quote-balance and sell free-base-balance checks from order submission.
- Preserve estimated taker-fee reserve, error codes and messages.
- Add a mock-based characterization test for both insufficient-balance paths.
- Assert rejection precedes order journal writes and HTTP submission.
- Test commit precedes source extraction.
- Owner exact-head VMware validation pending; no local tests claimed.
