# W2 crypto Spot identity risk gate
- Require active `crypto|spot` identity in the independent risk manager before portfolio snapshot or quote access.
- Reject market/product mismatch with `instrument_not_crypto_spot`; retain `instrument_inactive` for inactive instruments.
- Apply the gate to ordinary BUY entries and reduce-only SELL exits.
- Test crypto perpetual and non-crypto Spot identity mismatch on both paths with zero provider/quote calls.
- Test inactive reduce-only SELL and preserve legacy negative-position rejection on a valid Spot instrument.
- Files: `ai_prediction_decision.py`, `test_ai_prediction_decision.py`, W2 coordination, README W2 status.
- Tests: not run in this connector workspace; exact-head owner VMware no-merge validation pending.
- Safety: paper-only; no owner data, credentials, training, replay, OOS evaluation, promotion or live activity.
