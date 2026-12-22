# Worker 2 review — durable exchange-state hardening

- **PR:** [#293](https://github.com/NOMORE-M/crypto-ai-trader/pull/293)
- **Branch:** `w1/durable-exchange-state-hardening`
- **Reviewed current PR head:** `0f07321df1d228c0fc861b2fe88b957917216191` (Worker 2 approval review `6463585851`; README-only descendant of the tested source/test tree)
- **Owner VMware full-suite tested branch head:** `9d95cac4033158d6cd9281344f672d3c9c061edc` (current `state.py` blob `56ed3d09c448d5196d6d5dbd28afed8bf0c54035`; current `test_exchange_state.py` blob `3bcd35161799fa13a5258cb307b911b0347b791f`)
- **Underlying source/test commit before docs-only tip updates:** `d977e79c8d9f6dc8da055ce751de5f32d34cebc6`
- **Exact-head relationship:** current `src/crypto_trader/exchanges/state.py` and `tests/test_exchange_state.py` blobs on PR head `9d95cac...` are unchanged from the owner-tested source/test head. The later successor commits are documentation-only.

## Findings checked

1. The persisted schema-version check is executed after `BEGIN IMMEDIATE` and before the write/upsert. A row from an unsupported newer schema is not silently overwritten as the current schema.
2. Replacing already-initialised state requires `expected_revision`; revision comparison and replacement occur inside the same write transaction, preventing delayed concurrent writers from overwriting a newer revision.
3. Snapshot time is parsed as timezone-aware and monotonicity is enforced; an older snapshot cannot replace a newer persisted snapshot.
4. The normalised snapshot round trip includes balances, positions and open-order result details/timestamps. Decode/validation rejects malformed or non-finite numeric values, bad timestamps, invalid boolean values, unsupported schema versions and duplicate identities.
5. Regression tests cover unsupported-schema overwrite without row mutation, stale snapshot timestamp rejection, and a delayed writer using two SQLite connections.

## Evidence and scope

The owner VMware full suite ran on Python 3.12.3 at exact branch head `9d95cac4033158d6cd9281344f672d3c9c061edc`: Ruff passed; mypy passed in 21 source files; pytest 637 passed, 1 skipped; coverage 82%; command exit code 0. The current PR tip `0f07321df1d228c0fc861b2fe88b957917216191` and its intermediate successor `6d8d0c9ef487ec5120bb610d4774aaab70f9c578` change only README status text. This is owner-supplied evidence, not a test run performed in this review session. This is owner-supplied evidence, not a test run performed in this review session.

This review does not establish production application wiring, an authoritative owner account-state projection, remote account bootstrap, credentials/permissions, exchange reconciliation against a real account, or live readiness. The current provider contract and PR are paper/local persistence components only. GitHub Actions has reported failed jobs with no recorded steps and unavailable logs; no infrastructure cause is inferred from those empty records. The owner merge-mode helper must still retest the exact current PR tip `0f07321df1d228c0fc861b2fe88b957917216191` before merging.

VERDICT: APPROVED
