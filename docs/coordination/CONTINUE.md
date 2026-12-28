# Persistent continuation plan

Last reconciled: 28 December 2026 (W1 precheck recovery and exact-head refresh)
Repository: `NOMORE-M/crypto-ai-trader`
Main is a live ref. Resolve current `main` from Git on every continuation; the SHAs below are lineage/evidence anchors, not a substitute for refreshing refs.

This is the single cross-worker resume point. It prevents chat-only task instructions, duplicate work and repeated owner prompting. Update this file whenever an issue changes state, a branch/PR is created or merged, a validation result is published, or the research lead changes task order.

## 1. The continuation rule

When the owner says **“continue”**, **“continue working”**, or equivalent:

1. Resume this existing programme from Git. Do not ask the owner to restate the objective, paste earlier task prompts, repeat completed work, or manually forward worker instructions.
2. Refresh current `main`; read this file and `AGENTS.md`; inspect the active W1/W2 issues, PRs, branch heads and recent issue/PR comments; read the latest published `vm-results` reports. Use the current repository state, not stale chat summaries.
3. Reconcile the queue below against that evidence. A merged/accepted item is not reissued. A branch or PR that moved gets re-evaluated at its new exact head. An older status paragraph in `docs/coordination/W1.md` or `W2.md` never overrides newer GitHub evidence or this file.
4. Continue the next unblocked task in each worker's lane. Keep at most one active implementation branch per worker. Do not start a later task just because a previous branch has one commit; finish the acceptance gate first.
5. Put every new instruction, clarification, research decision and acceptance change in the relevant GitHub issue/PR comment and update this file. Do not make workers depend on chat-only commands.
6. Update the status, exact refs, evidence and next task here as work progresses. This file is the research lead's shared continuation ledger; the issue body remains the full technical specification and the latest research-lead issue comment is the task-specific direction.

The owner does not need to keep pasting task prompts or worker commands. The only recurring owner-side action is a VMware run when a new exact branch head is ready for local validation. The publisher writes the output to the `vm-results` branch; workers fetch and consume their own report. **Do not ask the owner to paste the same output into both worker chats.** If publication itself fails, use the publisher's retained local report/log and request only the missing evidence needed to restore Git publication.

## 2. Authority and evidence

- `AGENTS.md` remains authoritative for mission boundaries, security, owner-local data, no-live-trading lock, worker file ownership and VMware mechanics.
- This file is authoritative for current cross-worker queue order and the shared resume point.
- The issue body is authoritative for a task's complete scope and acceptance tests. A newer research-lead issue/PR comment supersedes an older conflicting comment; record the resulting queue change here.
- `docs/coordination/W1.md` and `W2.md` are worker-owned technical status/history files. Their historical entries are useful evidence but may contain stale status snapshots. Update only within the ownership rules in `AGENTS.md`.
- A merge alone is not a successful task. A result counts only when the required exact-head checks and VM evidence satisfy that task's acceptance contract.
- Report test execution, publication and merge states separately. `RESULTS_PUBLISH=PASS` means only that evidence was published. It does not make failed tests pass. A branch is not green unless its exact current head has the required `PASS` line, `ALL_STAGES=PASS` and the run's prechecks/VM command succeeded.
- Never describe VMware tests as run unless an exact report from `vm-results` or an owner-supplied log proves they ran. Hosted Actions do not substitute for the owner VM validation under the current repository contract.

## 3. Mission and decision objective

**The objective is not to produce more signals. It is to identify sudden upward surges earlier, at better entry prices, with fewer false alerts and improve prediction quality. Not more indicators: improvements first. Add a feature only after a predeclared, one-at-a-time test demonstrates incremental value against the frozen baseline on the same eligible episodes.**

The operating strategy remains LONG-only Binance Spot. No shorts, leverage, futures, live orders, testnet, market-data capture or model promotion is authorised by this plan.

Primary decision priorities:
1. Respect the frozen family false-alert budget: `B = 0.1` unique false physical `q_episode_id` episodes per complete eligible-cohort UTC day. Where uncertainty cannot support the claim, report `NOT_EVALUABLE`; never relax B.
2. Protect definitely-early warning recall; early warning and actionable-entry recall are separate outcomes.
3. Improve actionable-entry recall only with complete evidence of a fee-inclusive, correctly rounded, filled BUY before the target-touch lower bound, an enforced persisted all-in cap, and `EQ < 1/3`. Unknown execution remains UNKNOWN.
4. Improve entry quality `EQ = (E-L)/(H-L)` (report p50/p75/p90) and conservative lead time. Do not let incomplete fills/costs count as success.
5. Compare after-cost outcomes only on identical complete-cost support.

Frozen evaluation contract: previous 12 contiguous completed 5m candles form the Q_t quiet base; width <=1%; feature candle excluded from the base; feature close <= L*(1+0.05/3). Entry anchor is the next future candle open. Eight horizons and 28 `(H,tau_id)` diagnostic cells remain fixed. The +5% target must precede the -6% stop; preserve interval-censored OHLC target timing and same-candle stop-first. Forecast availability must strictly precede the conservative target-touch lower bound to receive definitely-early credit. The four outcome states remain mutually exclusive: `early_target`, `late_target`, `stop_first`, `no_event`; primary score is `P(early_target)`, not early+late. One operational first warning per physical `q_episode_id`.

The current EWT/Fano family uncertainty procedure remains PROVISIONAL. Its synthetic stress grid shows scenario-specific undercoverage, including severe symbol/cohort dependence; arbitrary dependence remains NOT_EVALUABLE. The 2026 literature and the repo's own synthetic results do not justify adding VPIN, extra candle indicators or a production feature. Tick-level VPIN cannot be inferred from 5m OHLCV.

Data gate: issue #347 still admits zero exact historical ordinary-crypto Q_t rows. Therefore empirical recall, calibration, EQ/actionability and profitability are NOT EVALUABLE. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; training/live disabled; TOWNS hard-locked.


## 4. Current shared checkpoint — refreshed 28 Dec 2026, 02:36 UTC

### Main, continuation control and reports publisher

- Current main: `151f08ce5978b205a853c943301e7158371eb900`.
- PR #518 / issue #513 is merged/closed; PR #520 is merged. `AGENTS.md` section 5 now uses the publisher from freshly pulled main and validates the current W1 #487 / W2 #519 branches. It no longer extracts the retired `w1/vm-results-publisher-20261228` branch.
- Current vm-results head: `117cba98ea97cdf51768edc5a77a992b7f2dbf52`. It remains an orphan/root commit whose complete tree contains **exactly** `VM Results W1.txt` (156,346 bytes) and `VM Results W2.txt` (150,946 bytes); both report histories are preserved. No repository `src/`, `tests/`, `scripts/` or other project files remain in this branch.
- Main publisher now fetches the remote report ref directly (one less `ls-remote` round trip), allows the one-time ref rewrite in its remote-tracking refspec, checks the report branch contains exactly the two expected paths, and verifies the staged path set is exactly those two .txt files. Normal subsequent pushes remain non-force and retry on a concurrent non-fast-forward race.
- The publisher regression harness now asserts the report-only tree and exercises an intentional branch-root rewrite from a clone with a stale remote-tracking ref. Owner run `20261228T023102Z-1001626` reports `PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=PASS` and `PUBLISHER_PRECHECK_STAGE_FAIL_CLOSED_HARNESS=PASS`; the shell regression harness was therefore actually executed and passed on that owner environment.
- Workers read only their own report file. The full VM log stays under /tmp; only the two text reports are published. `RESULTS_PUBLISH=PASS` remains separate from test success.

### Latest VMware and Actions evidence

- Latest published VMware run is `20261228T023102Z-1001626` (02:31:02 UTC). All publisher/fail-closed prechecks PASS, including `PUBLISHER_HARNESS=PASS`; the report records `VM_TEST_EXIT_STATUS=1` and `VM_ALL_BRANCHES_STATUS=FAIL`. Publication succeeded, tests did not. Invocation main was the older `829a066ee9b7b8cd95b899ea559d402faef575fc`; W1 was tested at old head `79cd257c3aa9cfb6b45729f827b7315348e0230c`; W2 was tested at exact head `1a468f3bcfe06b8183e24b6b5cb12c6fea88c216`. It is not an acceptance run for current W1, and its main base is behind current main.
- W1 PR Actions run `52210020510` tested head `84fdef0f2272c364ef44272be85ccd5308a62c2d`; the change-history gate passed, but repository Ruff failed and mypy/pytest were skipped. It is not W1 focused-test or owner-VM acceptance evidence.
- Main Actions run `52210105253` for current main `151f08ce5978b205a853c943301e7158371eb900` fails at repository Ruff; mypy and pytest are skipped. The 15 known lint findings are detailed in the research-lead #519 comments; W2-owned findings must be fixed in #519, while the Binance adapter finding remains W1 #517-owned.
- Current W1 branch is newer than the W1 SHA in run `023102`; current W2 SHA was exactly tested. The report branch is still report-only and now contains both new worker records. Always compare expected/actual SHA and invocation main to live refs before using any result.

## 5. Worker 1 queue — NOMORE-M

### ACTIVE: #487 / draft PR #521 — warning/actionability scorecard and all 41 threshold repairs

- Branch: `w1/early-warning-actionability-scorecard-20261228`; PR #521 remains DRAFT/open/mergeable. The exact post-ledger-update branch SHA is maintained in the PR body; immediately before this ledger refresh the branch head was `da66da0786cc4f183df15d77d9a198d67ea6b884` (53 ahead / 0 behind main `2c2230995f707df90265e956bc8b474a294054f2`).
- Latest implementation commit: `948326e7b77e76e014764e8d4fa49c8c6f15d550`. The implementation remains synthetic-only: separate definitely-early warning and actionable-entry recall, typed complete-fill intent/expiry/all-slice evidence, exact H/tau/onset decomposition, minimum-lead R(m), and no-loss-to-baseline constrained scorecard. Threshold fixture/type repairs and the 42-test threshold / 25-test scorecard gates remain part of acceptance.
- Latest W1 report `20261228T031035Z-1005707` is a precheck failure, not branch validation: the repaired harness reached the race test but failed an incorrect record-count expectation; `PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1`, `VM_TEST_EXIT_STATUS=126`, `BRANCH=RUN_NOT_STARTED`. Publication succeeded; no main/W1/W2 branch test ran.
- The race fixture must expect two publisher records per report: shared `main` plus that report's worker branch. `CONCURRENT_REPORT_RECORD` is a third concurrent append without a RUN_ID and belongs in W1 only. The earlier expectation of one was incorrect. Commit `948326e7b77e76e014764e8d4fa49c8c6f15d550` restores count two and adds exact main/worker record counts plus cross-worker and concurrent-marker isolation assertions.
- Section 5 extracts the corrected publisher harness from the active W1 remote branch and pairs it with main's publisher and main `AGENTS.md`; main's fail-closed harness, publisher, VM runner and all target code remain unchanged. Once W1 merges/deletes, it falls back to main's harness.
- The last owner run confirms the prior orphan-reset exit-128 defect is fixed, but the complete publisher harness has not yet passed after the latest race correction. The 42 threshold tests, 25 scorecard tests, changed-W1 Ruff/mypy, full pytest failure-name comparison and exact-head VMware matrix remain unverified.
- Acceptance requires all 42 threshold tests and all 25 scorecard tests pass; changed-W1 Ruff and mypy have zero findings; the ten-scenario fail-closed harness passes; full pytest has no threshold failures or new names versus current main; exact-head owner VMware validation is published. Keep PR #521 draft; no #509 infrastructure-only exception applies.
- The research-lead queue decision requires shared GitHub coordination cleanup only after both #487/#521 and #514/#519 independently meet acceptance and merge. Do not advance to #486 before that cleanup is complete.
- Preserve synthetic-only boundaries: no market rows, candidate selection, fitting/calibration, validation/test access, owner-local data/runtime/store, credentials, capture/backfill, training, promotion, testnet or live activity.
### NEXT: #486 — buy-pressure / price-response diagnostic

Only after #487 is accepted. Retain the predeclared `buy_pressure_unrewarded = max(I_t,0) * (1 - min(max(r_t,0)/NTR_t,1))` as a synthetic-only hypothesis; it may represent absorption or delayed accumulation and is not automatically bullish. Domain, zero-NTR, missingness, range and falsification tests only. No VPIN from 5m OHLCV, no production input and no market selection before #484.

### NEXT: #517 — execution and Binance adapter regressions

After #486. Own the 12 W1 execution failures and the Binance/trading Ruff/mypy items, including the trusted protective reduce-only MARKET SELL pre-submit-quote exception with provenance/time/side/instrument/snapshot/filter/quantity bounds. Ordinary BUY/SELL must continue rejecting pre-submit quotes. Preserve atomic fill accounting, venue filter integrity and UNKNOWN handling. All relevant execution tests and changed-file static checks must pass; exact-head owner VM evidence required.

### Later W1 dependencies

- #454 sequential alert persistence only after #484; first-crossing vs persistence/CUSUM under the unchanged family B=0.1/day, with detection delay and actionability/EQ penalties.
- #505 and #472 when their intent-provenance / snapshot-capacity dependencies are satisfied.
- #464 event-level one-at-a-time ablation contract after candidate definitions and #484 firewall.
- #455 robust scaling after W2 #465 train-partition provenance.
- #511 warning-to-fill price decay/adverse-selection diagnostics only after #487, #472 and #467. It is measurement of quote-to-fill timing/cost, not a new surge signal; no fill/latency inference from 5m OHLCV.

One active W1 implementation branch at a time. Do not start the next item before the current acceptance gate passes.

## 6. Worker 2 queue — NONOCAT-MORE

### ACTIVE: #514 / draft PR #519 — Q_t evaluator regressions

- Branch: `w2/qt-evaluator-post-collection-fixes-20261228`.
- Current exact head: `1a468f3bcfe06b8183e24b6b5cb12c6fea88c216`.
- Live compare to current main `151f08ce5978b205a853c943301e7158371eb900`: **31 ahead / 7 behind**; merge base `829a066ee9b7b8cd95b899ea559d402faef575fc`. It still needs a safe main sync without force-push.
- The worker diagnosed the last old W2-owned late-target-only failure as a synthetic cohort fixture that incorrectly extended the Q episode through candle 17. The fixture now ends the Q episode before the target without weakening source interval-censoring or availability rules. Owner run `20261228T023102Z-1001626` tested this exact W2 head (`EXPECTED_SHA=ACTUAL_SHA=1a468f...`) and found no W2-owned failing test names in the full-suite report; all 53 remaining pytest failures were W1-owned (41 threshold + 12 execution).
- The W2 report's 31 mypy diagnostics are all in W1-owned files (`binance/spot.py`, `trading_execution.py`, `early_warning_threshold.py`); no changed-W2 mypy diagnostic appears. However repository Ruff still fails and this report has no scoped W2 Ruff proof. The four W2-focused modules were not reported as a separate targeted stage. Full-repository failures remain FAIL, not a green repository.
- Current Actions lint diagnostics include findings in W2-owned changed source/tests (`q_t_alert_family.py`, `q_t_probability_calibration.py`, `q_t_scaling.py`, `surge_evaluation.py`, and their focused tests). Fix all W2-owned Ruff findings, not only the import-order examples. One separate finding in `tests/test_binance_spot_adapter.py` is W1 #517-owned and must not be edited in this W2 branch.
- Required next: sync current main safely; inspect the final diff; run all four W2-focused modules (`test_q_t_alert_family.py`, `test_q_t_onset_observability.py`, `test_q_t_probability_calibration.py`, `test_surge_evaluation.py`); prove zero Ruff and mypy findings on every changed W2 file; full pytest must have no new names versus current main/post-#512 (W1-owned failures remain visible FAIL); publish exact-current-head owner VMware evidence. Keep PR draft until scoped Ruff, focused tests and exact-head validation meet the W2 gate.

### NEXT: #495 — exact statistical-grid closeout

After #519. PR #502's simulation artifact is merged, but #495 remains OPEN / NOT ACCEPTED. Verify exact source/test hashes, RNG seed, DGPs, 220 scenarios × 250 replications, report digest and paired 2k/10k sensitivities. Preserve every under-covered scenario (37/220) and the adverse symbol/cohort clustering result (50.4% coverage / 48.8% false-pass in that reported case). Explain unsupported dependence plainly. EWT/Fano stays PROVISIONAL, arbitrary dependence NOT_EVALUABLE and B=0.1/day unchanged. Do not tune the grid to hide adverse scenarios.

### NEXT: #507 / existing PR #510 — partial LONG BUY protection recovery

After #495. Keep PR #510 parked until this task becomes active; one W2 branch only. Recompute live compare, sync main without force-push, rerun `tests/test_learning_application.py`, changed-file Ruff/mypy, crash/restart and order/fill/position/protection identity tests. Protection must be restored before any BUY refresh/expiry/advance; zero, partial and complete fills remain distinct; UNKNOWN fails closed. Exact-head VMware required.

### NEXT: #484 — immutable trial ledger / validation firewall

After #495 and #507/#510. Ledger every attempt/disposition, including NULL/REJECTED/FAILED/ABANDONED/SYNTHETIC_ONLY/NOT_EVALUABLE/DUPLICATE/SUPERSEDED, but only eligible COMPLETED/RETAINED paired candidates may be compared. Include feature/model, calibration/prevalence, scorecard-policy, sequential-policy and all queued ablation trials. Preserve train/calibration-fit, threshold-fit, validation-audit, temporal-test and unseen-instrument roles; one-shot validation audit; sealed tests.

### REMAINING W2 ORDER

After #484: `#465 -> #467 -> #476 -> #462 -> #470 -> #477 -> #478 -> #481 -> #516 -> #515`.
- #465 train-partition provenance; unblocks W1 #455.
- #467 immutable point-in-time BBO quote snapshot/capacity identity.
- #476 persistent BBO queue imbalance/liquidity context after #467; use a state-first diagnostic order, test QI only for incremental gain, and reject it if redundant. BBO is not full L2/OFI.
- #462 structural support/resistance event candidates.
- #470 relative-flow / feature-range candidates.
- #477 time-of-week activity normalization.
- #478 strictly lagged same-venue BTC/peer context.
- #481 downside-shock competing-risk context.
- #516 training-prevalence Brier Skill Score and fixed forecast-age landmark diagnostics; no flexible calibration or validation tuning without support.
- #515 prequential calibration-drift monitoring using frozen metrics.

One active W2 implementation branch at a time. Continue the queue automatically after each item meets full acceptance; do not start parallel branches or add indicators by default.


## 7. Operating rules for the research lead

- At the start of each continuation, re-read this file from current main; verify all branch comparisons and latest GitHub states rather than trusting the numbers above indefinitely.
- Do not ask the owner to repeat known project context. Do not ask for a new prompt when an issue already defines the task.
- Do not add, rename or change production indicators simply to increase signal count. Keep the frozen Q_t schema and current feature set until an approved one-at-a-time ablation demonstrates a material improvement in early-surge recall, actionability, EQ/lead and false-alert feasibility.
- Preserve the calibration-fit / threshold-fit / validation-audit / temporal-test / unseen-instrument separation. No repeated validation peeking or threshold/feature selection before #484.
- Keep UNKNOWN distinct from false alert, miss, no-event and successful execution. No fills/cost evidence may be inferred from candles.
- Update this document and the corresponding issue/PR on every material transition. When a task merges, record the merge SHA and acceptance evidence, move it out of ACTIVE, and promote the next unblocked task.
- Do not manufacture VMware logs, synthetic success claims, CI green status, market outcomes or current branch SHAs. If evidence cannot be refreshed, record it as unverified.

