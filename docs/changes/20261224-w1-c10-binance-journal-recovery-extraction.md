# W1-10 — extract Binance client-order journal recovery

- Extract duplicate client-order-ID recovery from Binance Spot order submission.
- Preserve fingerprint mismatch rejection and exchange query behavior.
- Preserve terminal journal result replay when query returns no result.
- Preserve outcome-unknown handling for unresolved non-terminal intents.
- Add a mock-based characterization test; test commit precedes extraction.
- Owner exact-head VMware validation pending; no local tests claimed.
