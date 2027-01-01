# W2 post-merge review — W1 paper LONG fill-cost audit
- Review: W1 PR #388, merged as 82763c5ef3e1073d84dbf31d033f1007c89ded10.
- Positive: ask-backed BUY / bid-backed SELL, one slippage application, adverse tick rounding, partial-fill fee/P&L transaction and restart/reconciliation coverage.
- Finding: marketable LIMIT minimum-notional preflight used limit price before the matcher checked the rounded executable price; a rejected order could update the paper mark first.
- Reproduced test-first by W1 in issue #389; source correction tracked in W1 PR #390.
- Recommend a symmetric marketable LIMIT SELL regression as additional coverage.
- Files: W2 review artifact, W2 coordination, README W2 status and this change fragment.
- Tests: documentation-only W2 review; no local tests run or claimed.
- Owner VM: PR #388 exact merge candidate passed before merge; PR #390 earlier head passed but its refreshed current head still requires exact-head validation.
- Safety: paper-only review; no owner data, runtime, credentials, market capture, replay, training, OOS evaluation or live operations.
