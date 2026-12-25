# Live readiness checklist

Last reviewed: 26 December 2026  
Baseline: `main` at `ba51da2ea38dbc9e571a7e52c98abba74cedce0e`.

This is an evidence register for the mandatory live gate in `AGENTS.md` §9 and §16. It does not authorize live trading, private API access, testnet use, or owner-data inspection. A gate is complete only when the evidence slot is filled with a source commit, exact test/review result, date, and an approval where required. "Not verified" is not a pass.

## Current gate status

| Gate | Status | Current evidence and gap | Evidence slot to complete |
|---|---|---|---|
| Every money-path change on main has a reviewer-owned record ending `VERDICT: APPROVED`, with no open finding | **BLOCKED — inventory incomplete** | Existing review records include PRs #293, #294, #298, #300, #299, #324 and #336 under `docs/coordination/reviews/`, plus W2's APPROVED post-merge review of W1 PR #408 at source merge 7981e37d499d353c2b946af7f0a9bfb11f96ae (tested PR head b509fa7e97aa9defe88c4b31da9c5abd879d947b; owner VMware base/head pair 41390b70b2a80818a764c38af7f0a9bfb11f96ae / b509fa7e97aa9defe88c4b31da9c5abd879d947b, ALL_BRANCHES=PASS; formal review linked in W2 coordination). W2 PR #415 also adds a paper-order submission-time gate and is merged at ba51da2ea38dbc9e571a7e52c98abba74cedce0e from tested head 8664c538930b9ddc5f0638d9b144d17d0d48d978; an independent W1 review record is not yet present. This is not yet a reconciled inventory of every money-path change now on main; approval of a subset does not satisfy the gate. | Enumerate each money-path PR/commit on main; link its review file, reviewed source/test SHA, reviewer, verdict and resolved-comment evidence. Add a separate review artifact for every missing item. |
| Kill switch tested | **PARTIAL — code-level tests, no live application route** | Paper halt is persistent and cancels simulated orders. Mock/adapter tests include `test_mock_adapter_validates_filters_and_kill_switch` and `test_binance_persistent_kill_switch_blocks_orders_after_restart`. However, the application has no production live-order route wired to the adapter, and there is no end-to-end runtime result proving live halt blocks new orders, cancels open venue orders and remains blocked when cancellation confirmation fails. | Record exact adapter/runtime SHA, failure-injected tests for new-order rejection, open-order cancellation and failed-cancel persistence, plus evidence from the integrated execution route. Never place a live order to create this evidence. |
| Durable reconciliation tested | **BLOCKED — runtime wiring incomplete** | PR #298 and its review cover the local exchange-state protocol/provider contract. The review explicitly says authoritative application-ledger projection and application/runtime adapter wiring remain absent. | Record the completed durable-ledger projection and runtime integration commits, restart/recovery and mismatch/fail-closed tests, exact test output, and reviewer approval. Do not use a remote account or private endpoint as a substitute. |
| Exchange-side protection or an approved supervised-process rule is in place | **BLOCKED — mock capability is not live integration** | W1 PR #309 added mock-backed Spot protective OCO capability. README still states there is no production live-order route; runtime adapter wiring remains incomplete. A mock-backed test is not proof of venue-side protection. | Provide the supported live adapter path, official venue documentation reference, failure-mode tests, and evidence of either venue-hosted protection or a documented and tested supervised-process rule. |
| Hard limits configured | **PARTIAL — paper code gates only** | Main contains the shared maximum order-quantity gate (W1 PR #307 / W2 PR #329) and maximum-entry-unit-cost paper enforcement (W2 PR #338 / W1 PR #341). This does not establish live-mode configuration, deployment values, or all account/portfolio limits. | Record each required live limit, its enforced boundary, configured value/source, rejection tests and exact evidence. Do not inspect or modify owner-local settings as part of this documentation task. |
| At least 90 consecutive days of paper soak, with the README evidence list | **BLOCKED — no qualifying record** | The local paper-soak runbook says a separately timestamped 72-hour soak had not been reported as started or completed. That optional 72-hour exercise is not the required 90-day soak. No 90-day record is present. | Link an uninterrupted 90-day run record with start/end timestamps, runtime/version SHA, monitoring, reconciliation, incidents, gaps/restarts and the README evidence list. |
| Owner confirmation of Spot/API permission for the owner's jurisdiction | **NOT VERIFIED** | No live account, private endpoint, or jurisdiction-specific permission check was performed. | Record the owner's explicit confirmation of the relevant Spot product and API permissions for the jurisdiction; never infer permission from public market-data access. |
| Explicit owner authorization to enable live trading | **NOT AUTHORIZED** | No exact owner instruction "enable live trading" is recorded. All other gates remain independent and must pass first. | Record the exact authorization only after every preceding gate is approved. Until then keep live trading disabled. |

## Separate data and model-evidence boundary

Issue [#94](https://github.com/NOMORE-M/crypto-ai-trader/issues/94) remains OPEN / NOT ACCEPTED. The current evidence is a synthetic point-in-time execution replay, not a real-market or out-of-sample result. No owner-data diagnostics, quote capture, archive scan, real-data replay, training, backfill, held-out after-cost evaluation or candidate promotion is authorized by this checklist. These require their own acceptance and explicit evidence authorization.

## Safety invariants

- Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, and `APP_MODEL_TRAINING_ENABLED=false`; keep private exchange credentials blank.
- This repository record does not verify the owner's local `.env` or other local settings. Do not read or change owner-local credentials, databases, WAL/SHM files, paper ledger, catalogue, registry or model artifacts to complete the checklist.
- Do not use GitHub Actions as validation evidence. Use the exact owner VMware command and reviewed exact commit SHA required by `AGENTS.md`.
- A gate can move to PASS only by appending dated, traceable evidence. Never convert an unknown or incomplete state into PASS.

## Update record

| Date | Change | Evidence |
|---|---|---|
| 25 Dec 2026 | Initial checklist created. All live gates remain blocked, partial or unverified as recorded above. | Repository documents on baseline `2320bb5e3ce79a6ea560bb8241e04da1db9ac572`; no live checks or owner-local inspection performed. |
| 25 Dec 2026 | Refined kill-switch status after locating code-level paper/mock/adapter tests; integration remains unproven. | `tests/test_exchange_adapters.py::test_mock_adapter_validates_filters_and_kill_switch`; `tests/test_binance_spot_adapter.py::test_binance_persistent_kill_switch_blocks_orders_after_restart`; repository audit says no application live-order route is wired. |
| 26 Dec 2026 | Added W2's approved post-merge review of W1 PR #408 and recorded W2 PR #415 as a paper submission-time money-path change with independent W1 review still unrecorded; inventory gate remains blocked. | docs/coordination/reviews/w1-persist-protective-exit-provenance-20261226.md; PR #408 merge 7981e37d499d353c2b946af7f0a9bfb11f96ae; PR #415 merge ba51da2ea38dbc9e571a7e52c98abba74cedce0e. |
