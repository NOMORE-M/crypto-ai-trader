# Persistent continuation plan

Last reconciled: 29 December 2026 — W1 unavailable-inventory assertions scoped to latest RUN_ID record; owner rerun pending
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

- Branch: `w1/early-warning-actionability-scorecard-20261228`.
- Current exact head: `84fdef0f2272c364ef44272be85ccd5308a62c2d`.
- Live compare to main `151f08ce5978b205a853c943301e7158371eb900`: **39 ahead / 1 behind**; merge base is `1be77042f187a71d39e69ce698eeb75b4273270c`. It must safely sync the newest shared-ledger commit before acceptance. PR #521 remains DRAFT.
- The code/docs add the synthetic warning/actionability scorecard, repair the required fill-evidence fixtures and target interval fixtures, add the threshold-failure root-cause inventory and retain the fail-closed runner additions. No market-origin data is used.
- Owner VM run `20261228T023102Z-1001626` tested a stale W1 head (`79cd257...`), not current `84fdef...`. On that old W1 head, threshold Ruff and scorecard Ruff passed, but scorecard mypy failed and scorecard pytest failed (exit 2); full suite had 34 failing test names. The current W1 head has no exact-head test or VM result. Hosted Actions run `52210020510` stopped at repository Ruff, so mypy/pytest were skipped.
- Required before acceptance: all 41 `tests/test_early_warning_threshold.py` cases pass; all 25 scorecard tests pass; explicit Ruff and mypy on every changed W1 Python file pass (including scorecard script); full pytest shows no threshold failure names and no new test failure names versus current main; exact-head owner VMware report is published. Update the PR body/status with the current head and exact evidence. Keep PR draft until every gate is met.
- The W1 branch contains an outdated one-line edit to this shared `CONTINUE.md`; preserve the newer current-main ledger when syncing. Keep W1 implementation history in `docs/coordination/W1.md` and issue/PR, not as an old cross-worker SHA snapshot here.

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

## Historical checkpoint — 29 December 2026 (superseded; see current section 8)

This section supersedes stale SHA, run and queue snapshots above. Refresh live refs again before any worker action.

### Main and open PR register
- Main: `2c2230995f707df90265e956bc8b474a294054f2`; latest visible commit message: `docs(coordination): add latest owner VM evidence and live refs`. Previous main checkpoints: `151f08ce5978b205a853c943301e7158371eb900`, `1be77042f187a71d39e69ce698eeb75b4273270c`.
- #521 W1: head `a1a52bf583067ec1a50624902f2e6397a3f39004`, base `2c2230995f707df90265e956bc8b474a294054f2`, 181 ahead / 0 behind, OPEN / DRAFT / mergeable. Nineteen changed files: AGENTS, README, change history/note, scorecard contract, W1 coordination, threshold inventory, publisher/runner scripts and harnesses, scorecard implementation/tests, early-warning threshold and its tests, plus the shared onset-observability module.
- #519 W2: head `30c8ccf175bd1bfccb8fa402bfdad3a3894288b7`, base `2c2230995f707df90265e956bc8b474a294054f2`, 91 ahead / 0 behind, OPEN / DRAFT / mergeable. Fifteen changed files: README, change history/note, CONTINUE/W1/W2 coordination and handoff, five Q_t/evaluation source modules and four focused test modules.
- #510 W2 recovery: head `b2b781582f35fe9b7a58f0579834d49f030ea0d0`, base `2c2230995f707df90265e956bc8b474a294054f2`, 52 ahead / 15 behind, diverged / unmergeable. Five files: README, one change note, W2 coordination, learning application and its tests. QUEUED; not an active W2 branch.
- #359: head `db403aec71f791dc4a53de7ce4d9ea85daf6f9b6`, base `9db7353b2fd03bf0dfd70d2d6a2ee89447d2170a`, unmergeable, P2 deferred.
- #335: head `06d2489000532b677e3f8c803d298bd9d4ebfc3f`, base `e3b9d9dd7d21b3a68b5ca8c043a36aa0726df23c`, unmergeable, P2 parked.
- #327: head `0d9f73f566f4a14231ad960ad7479484e058e088`, base `4ebc5ac27b74ea0c4fa53ed46291bdbda13d575f`, mergeable but stale, P2 deferred.
- No PR is merged or closed by this reconciliation.

### Validation evidence and limitations
- #521 Actions run `52346031780`: Python 3.11/3.12 lint failed; mypy and tests skipped; change-history gate passed. Latest W1 owner report `20261228T170535Z-1224188` tested older head `dcf171446a6d3855f7e2e83358b91e312b124c1c`, not current `a1a52bf...`. On that older head: threshold 42/42, scorecard 35/35, scorecard Ruff/mypy and W1 baseline comparison 53 baseline / 0 new passed; repository Ruff, mypy and full pytest failed (1,145 passed / 28 failed / 1 skipped). Current W1 head adds scorecard source/test changes and has no exact-head owner validation.
- #519 Actions run `52345263362`: Python 3.11/3.12 lint failed; mypy/tests skipped; change-history gate passed. Latest W2 owner report `20261228T170611Z-1238493` tested older head `ab18371f27486922134753369cc98a512b4135a0`: scoped Ruff passed; focused modules passed 20/20, 26/26, 21/21, 103/103 (170 total); W2 baseline comparison 21 / 0 passed; scoped mypy failed with four errors whose diagnostic lines were omitted from Result 2. Global Ruff/mypy/full pytest failed (1,120 passed / 53 failed / 1 skipped). The 13 commits from that tested W2 head to current `30c8ccf...` are documentation/coordination only; source/test paths are unchanged, but exact final-head acceptance is not recorded.
- #510 Actions run `52178221079` failed. Earlier owner run at main `a2b03830...` and head `b2b78158...` failed collection because that main tree lacked `build_qt_outcome_labels`; a #512 overlay still had 74 failures and is not #510 acceptance.
- Hosted Actions are not acceptance under AGENTS. Combined commit status returned no status records for these heads. Exact-head VMware reports remain the required acceptance source.

### Active worker assignments and handoffs
- W1 active: #487 / PR #521, branch `w1/early-warning-actionability-scorecard-20261228`. Finish W1-owned publisher fidelity so Result 2 retains W2-scoped mypy diagnostics without leaking W1 diagnostics; label shared diagnostics SHARED. Then validate exact current #521 head: 42 threshold tests, 35 scorecard tests, changed-file Ruff/mypy, same-run W1 failure-name comparison, exact expected=actual SHA and owner report. Do not start #486 until #487 is accepted.
- #521 and #519 contain the same patch in `src/crypto_trader/q_t_onset_observability.py` (Mapping import and `_ONE`). This is W2-owned shared source; W1 must make no further edits to it and reconcile the duplicate delta when #519 reaches main.
- W2 active: #514 / PR #519, branch `w2/qt-evaluator-post-collection-fixes-20261228`. Obtain the four scoped mypy diagnostics via W1's publisher fidelity fix; repair only demonstrated W2-owned errors; rerun nine-path scoped Ruff, five-source mypy, all four focused modules and same-run baseline comparison at exact current head. Do not start #495 until #514 is accepted.
- W2 next: #495 exact statistical-grid post-merge audit; preserve 37/220 under-covered scenarios and the adverse symbol/cohort case (50.4% coverage / 48.8% false pass). EWT/Fano remains PROVISIONAL; arbitrary dependence NOT_EVALUABLE; B=0.1/day unchanged.
- W2 after #495: #507 / existing PR #510 partial-LONG-BUY protection recovery. Safely sync the 15-commit divergence, rerun the full learning-application module, changed-file Ruff/mypy, restart/identity tests and full failure-name comparison, then exact-head owner validation. #507's latest lead sequencing comment is `8135939154`: do not work #510 in parallel with #519 or #495.
- W2 after #507: #484 immutable trial ledger / validation firewall. W1 #486/#517 remain after #487 and the trial-governance gate as previously specified. Keep one active implementation branch per worker.
- Handoff references: W1→W2 #507 source audit H-W1-to-W2-021; W2→W1 #519 report-filename/diagnostic handoff H-W2-to-W1-024. W1 owns publisher/scripts; W2 owns Q_t source and tests.

### Data gate and safety
- #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED. #347 admitted zero exact historical ordinary-crypto Q_t rows under its proposal; this is a coverage limitation, not evidence of no market events.
- No owner-data diagnostics, quote capture, archive scan, backfill, training, replay, OOS/economic evaluation or promotion is requested or performed while #94 remains open.
- Preserve paper-only, live-disabled, training-disabled, blank-credential and TOWNS hard-lock safeguards. No market-performance, calibration, recall or profitability claim is supported by the current evidence.


## 8. Current live checkpoint — 29 December 2026, 11:27 UTC

This section is the active cross-worker truth and supersedes all earlier branch-head, run, queue and handoff snapshots in this file. Refresh live refs again before any subsequent action.

### Main and active PR register
- **Current main:** `91d64d9f0dc5d684bbb96afa008ab53e8d2d9109`. It advanced by two documentation-only ledger commits (`5157f21` and `91d64d9`) after the worker branches were created.
- W1 issue #487 / PR #521: branch `w1/early-warning-actionability-scorecard-20261228`, head `5a90c931c03237352d75582a06707feb3dd0cb00`; current-main comparison 254 ahead / 2 behind (diverged); OPEN / DRAFT / NOT ACCEPTED / GitHub mergeable=false until synced.
- W2 issue #514 / PR #519: branch `w2/qt-evaluator-post-collection-fixes-20261228`, head `73f49ba6e1c20229715ce48628cdb3749d17e9c4`; current-main comparison 146 ahead / 2 behind (diverged); OPEN / DRAFT / NOT ACCEPTED / GitHub mergeable=false until synced.
- One implementation branch per worker. Neither branch is to merge or be deleted until its own complete acceptance gate passes.

**Mergeability note:** Main is now `91d64d9...`; both active PR heads currently compare as diverged (W1 254/2, W2 146/2) because these two ledger-only commits are ahead of their base. Neither PR is mergeable until its worker incorporates current main. Do not confuse this base-sync requirement with project-code regression evidence.\n\n### Latest owner evidence — precheck failure is not project validation
- W1 Result 1 run `20261229T105839Z-1724153`, report blob `9c29c66b0981d48607a6784e21e66ca67062dace`: publisher integration harness precheck FAIL (exit 1); VM invocation exit 126; W1 `BRANCH=RUN_NOT_STARTED`; expected/actual SHA unavailable. No W1 code tests, full-pytest baseline comparator or scoped-mypy provenance ran.
- W2 Result 2 run `20261229T105844Z-1724212`, report blob `f95bee018868611df6c2d7ab09096255615db3b2`: same publisher precheck failure; VM exit 126; W2 `RUN_NOT_STARTED`; no W2 Ruff, mypy, focused tests, full pytest or baseline ran.
- Last historical W1 project-stage result: run `20261229T081039Z-1682703` tested `0d6b6e7b2d468c6a187457bd0a4717818552ed1b`; focused threshold 42/42, scorecard 42/42, quote-pilot 19/19, W1 baseline 53 existing / 0 new passed. Global Ruff 15 findings, mypy 34 errors, full pytest 1,174 collected / 1,145 passed / 28 failed / 1 skipped; aggregate FAIL.
- Last historical W2 project-stage result: run `20261229T081108Z-1697102` tested `06a34827db7cc3b71599158d3f39f63b1444d307`; scoped Ruff passed on nine paths; four focused modules 170/170; baseline 21 existing / 0 new passed; normal five-root mypy failed with four diagnostics classified total=4, W2=0, SHARED=0, UNKNOWN=0, OTHER_WORKER=4. Global Ruff 18, mypy 31, full pytest 1,174 / 1,120 passed / 53 failed / 1 skipped; aggregate FAIL.
- W1 code/test/publisher changes since its historical 08:10 tested head include publisher/harness changes, so that run is not current acceptance evidence. W2 compare from its 08:11 tested code SHA to its current head shows documentation-only changes, but the 10:58 run never validated the current head.

### Current W1 assignment — publisher diagnostics and #487 acceptance
- Research-lead detailed task: PR #521 comment `8183915567`; issue #487 tracking note: `8183931719`.
- The diagnostic communication gap was confirmed in source: Section 5 retained precheck stdout/stderr in owner-local `/tmp/vm_publisher_precheck.details.log`, but the VM log sent to the publisher contained only generic summary status. The W1-only transport is now implemented in commits `333a774d6f19f6e2ce6151ce8a2b3e13fd065425`, `9ad6e76c666daf6c4c9ecb00d6499986258c0497` and `53ef561c5da46414f48528842d5b0abe5d26cffc`: fixture failure emits a bounded case slug and source line; Section 5 accepts only that grammar or `NOT_AVAILABLE`; the publisher emits the dedicated field in Result 1 only. Result 2 retains generic precheck status and no W1 detail.
- Synthetic regression fixtures now cover the case/line marker, W1 Result 1 inclusion, Result 2 exclusion, malformed/missing fallback, credential/path non-disclosure, detail cap and one-report-file/counterpart-blob invariants. They have **not** been executed in this environment; GitHub blob read-back/static checks are not shell validation.
- Current main `b94895bd18df51c4ed620aa02b4fdc9062c90d91` was folded into W1 as second parent `f046c4e1057f1c5592670f0a182cfef78035e2cd`. The three main commits since `fb37eff...` modified only this ledger.
- Next W1 action: owner runs the current exact Section 5 block. Candidate shell syntax and publisher harness run first; only if all prechecks pass does the combined `--no-merge` main/W1/W2 VMware batch start. Use only Result 1. The last Result 1 (`20261229T105839Z-1724153`) is pre-change, failed at publisher harness exit 1, VM exit 126 / `RUN_NOT_STARTED`; it does not test this transport. If the new harness still fails, use its safe case/line marker and repair only that observed assertion.
- Four main-only W1 mypy signatures remain `NEEDS_REVIEW` unless source resolution is established. Zero branch-only signatures count as no-new-regression only with complete same-command, exit, exact-ref and diagnostic-capture proof.
- Keep #522 (27 legacy #457 Binance/trading-execution diagnostics), #486 flow/price response, #517 execution repairs and #511 warning-to-fill decay queued; do not start these before #487 acceptance and sequencing review.

### Current W2 assignment — #514 evidence and synthetic calculations
- Research-lead detailed task on PR #519: comment `8183917455`; issue #514 tracking note: `8183932440`.
- Do not patch W2 sources from four OTHER_WORKER mypy diagnostics. Complete the read-only W2-owned transitive-import closure inventory and proposed 12-root supplemental mypy command; label PROPOSED / NOT EXECUTED / not a substitute for normal five-root or global mypy.
- Build a synthetic-only four-state probability contract matrix: per-cell simplex, nested H/tau coherence, physical episode/origin matching, train-only baseline provenance, censoring dispositions, and separation of forecast quality from complete filled BUY actionability. No market rows, validation/test reads, model fitting or threshold selection.
- Add a read-only #516 design annex for training-only natural prevalence Brier Skill Score and fixed forecast-age landmarks; landmark origins must derive from feature-time chronology, not future target touch. #516 implementation remains queued until #514, #495, #507/#510, #484 and provenance dependencies are satisfied.
- The W2 branch also changes `docs/coordination/CONTINUE.md`; reconcile its W2 coordination entries with the new main section 8 rather than overwriting either side. Sync current main into W2 before final acceptance; document-only changes still require exact-head provenance, while project-code reruns are governed by changed executable inputs. After W1 restores the safe combined validation route, W2 consumes Result 2 only and records exact W2-owned evidence. Keep #495, #507/#510 and #484 parked until #514 acceptance and dependency order.

### Research calculation priorities — improvement without new indicators
1. Preserve current official definite-early warning metric. Add only a read-only interval-onset envelope for minimum lead: for warning availability (a), feasible target-touch interval ([L,U]), and required lead (m), guaranteed success iff (a < L-m), possible success iff (a < U-m). Compare frozen/challenger policies paired on the same physical `q_episode_id` and same feasible onset; do not impute a midpoint.
2. Audit the existing 28 H/tau four-state probabilities for mathematical coherence on matched episode/instrument/origin rows. No probability projection or model change unless a defect is reproducible.
3. Once #484 protects the split ledger, pre-register a falsification comparison: frozen policy vs current reactive/persistence comparator vs dependence-preserving within-instrument/time-block shifted-warning control, same physical episode support and B=0.1; never tune on test.
4. Existing flow context (#486/#476) may only enter a one-at-a-time ablation after dependencies. Match or stratify on initial price impulse, spread/liquidity and volatility; test only incremental *subsequent* early-target prediction, actionable-entry recall, lead and EQ at the identical alert budget. If balance or matched support is inadequate, report NOT_EVALUABLE.
5. Keep model score (four-state Brier/log loss and cause-time calibration), operational warning policy, and actual filled-Spot execution scorecard separate. Never let raw alert count, price severity ranking or forecast accuracy stand in for actionable early warnings.

### New research synthesis — order-flow evidence is conditional
- Kitvanitphasu et al., `Bitcoin wild moves: Evidence from order flow toxicity and price jumps`, *Research in International Business and Finance* 81 (Jan 2026), DOI `10.1016/j.ribaf.2025.103163`, reports VPIN predicts future positive Bitcoin jumps. Its VPIN uses 1-minute bars and 16 volume buckets for an approximately 8-hour block; this is not the frozen 5-minute Binance Spot Q_t task.
- Rajendran & Singaravelu, `Order-flow toxicity in cryptocurrency perpetual futures: Order flow signals, price-impact persistence, and the limits of volatility-based metrics`, *International Review of Economics & Finance* 112 (Dec 2026), DOI `10.1016/j.iref.2026.105876`, use one-second BTC/ETH Bybit perpetual data. The raw selected/missed persistence gap is not distinguishable after matching on initial price impact, spread, OFI and volatility. It is one venue/futures evidence, not transferable Spot proof.
- Sinclair et al., `Learning Rare Events: Deep Learning Approaches to Extreme Price Prediction`, *Forecasting* 8(3), 52 (17 Jun 2026), DOI `10.3390/forecast8030052`, review 20 studies and emphasise label/problem formulation, class imbalance and evaluation rather than architecture novelty.
- Decision: no VPIN/toxicity/extra indicator is added. Existing flow variables must demonstrate incremental value after matching on the initial impulse/liquidity/volatility context, strict past-only timing, and fixed B=0.1.

- Detailed paired lead-time formula, cause/horizon calibration and training-prevalence BSS design were added to #516 comment `8183989970`. The paired comparison uses the same feasible onset time per Q episode rather than subtracting marginal bounds. AISTATS 2026 competing-risk calibration evidence supports exact cause/time cell checks, but does not authorise importing a new censoring estimator or training objective.

### GitHub hygiene and communication gate
Do not clean up active branches or status history while #521/#519 are blocked. After both are accepted, do one controlled tidy pass:
- consolidate repeated stale status paragraphs into one live checkpoint plus short immutable test history with tested SHA provenance;
- reconcile README, this ledger, W1/W2 coordination files, issue bodies, PR summaries and board to the same refs and run IDs;
- use consistent labels/status vocabulary (ACTIVE, QUEUED, BLOCKED, NOT_EVALUABLE, ACCEPTED) and one named owner per active issue;
- close only proven duplicates/superseded issues with links to the surviving issue; do not close merely because a PR exists;
- verify one active branch per worker and remove only merged/stale branches after checking they are not active;
- preserve `vm-results` as the report-only branch with exactly the two worker result files and retain historical run evidence.
A new task must go into the owned issue/PR and this ledger, not only chat. Workers read only their own VM report.

### Data and safety gate
#347 remains closed with zero admitted exact historical ordinary-crypto Q_t rows. Real-market predictive lift, recall, calibration, actionable entry, EQ and profitability remain NOT_EVALUABLE. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; training/live disabled; TOWNS locked. No market-data capture/backfill, candidate selection, fitting, validation/test reopening, testnet or live activity.


## 9. W1 current checkpoint — 29 December 2026, 12:43 UTC

This checkpoint supersedes the W1 head and owner-evidence references in the earlier section 8 snapshot. It records only W1 Result 1; W1 has not inspected Result 2 or W2 source.

- Current main: `b94895bd18df51c4ed620aa02b4fdc9062c90d91`.
- Current W1 #487 / PR #521 head: `34dbc93df5cb111b950ad84f50958560f58a5d93`. The prior owner batch ran while W1 was still at `d0d116c37129344268b8a9ca74a9282da11210e6`.
- W2 ref pinned by the owner's combined command: `73f49ba6e1c20229715ce48628cdb3749d17e9c4`. No W2 report or implementation is read here.
- W1 Result 1 run `20261229T124321Z-1726326`, report blob `5cf264613a4aa363dd3d882f8f21b997f6265095`, records publisher harness precheck FAIL / exit 1, marker `CASE:bootstrap:LINE:0`, VM exit 126 and `BRANCH=RUN_NOT_STARTED`. Candidate shell syntax, fail-closed and W2 scoped-runner harness prechecks passed; the publisher harness marker smoke-check failed. No W1 project stage or baseline comparison ran.
- Root cause was a line-index bug in W1 harness `fail()`: `BASH_LINENO[1]` is zero at a direct top-level call and masked the valid immediate call-site `BASH_LINENO[0]`. Commit `34dbc93df5cb111b950ad84f50958560f58a5d93` switches to index 0. A minimal isolated Bash reproduction passed; the full repository harness has not been rerun and no PASS is claimed.
- Next W1 gate: rerun the exact current `AGENTS.md` Section 5 block. The combined VMware run may start only after every precheck, including the publisher integration harness, passes. Consume Result 1 only and require exact current W1 SHA, focused gates, and proof-bearing W1 baseline comparison. Keep PR #521 OPEN / DRAFT / NOT ACCEPTED; #486/#517/#522 remain queued.
- No market rows, threshold/candidate choice, new features/indicators, model fitting/training, validation/test reopening, testnet, live activity or cleanup is authorised.


## 10. W1 current checkpoint — 29 December 2026, 12:47 UTC

This W1 checkpoint supersedes earlier W1 refs and precheck records in section 8 and section 9. It relies only on W1 Result 1.

- Current main: `b94895bd18df51c4ed620aa02b4fdc9062c90d91`.
- W1 publisher harness helper-call-site correction: `3370328290ad2b27d4aef0474c69291325953bf4`. PR #521 remains OPEN / DRAFT / NOT ACCEPTED.
- W2 branch ref fetched by the prior owner batch: `73f49ba6e1c20229715ce48628cdb3749d17e9c4`. W1 has not inspected W2 Result 2 or W2 implementation.
- Latest W1 Result 1 run `20261229T124753Z-1729580`, report blob `77894f586010cdea7b57d2b43c9ee5c2990cedc0`: candidate syntax, fail-closed and W2 scoped-runner checks passed; publisher harness failed in fixture `w2-scoped-mypy-diagnostics`. VM exit 126 / `BRANCH=RUN_NOT_STARTED`; no W1 project test or baseline comparison ran.
- The failure marker's `LINE:27` identified the `contains()` helper's internal `fail()` call, not the assertion caller. Commit `3370328290ad2b27d4aef0474c69291325953bf4` walks the function stack to the top-level call site and adds a nested-helper marker regression check. A local isolated Bash reproduction passed direct and helper-wrapped call-site checks; the repository publisher harness has not yet been rerun.
- Next gate: run the exact current `AGENTS.md` Section 5 block at live refs. The full publisher harness must pass before VMware starts. Then inspect only W1 Result 1 and require exact W1 head SHA, focused W1 checks and same-run proof-bearing baseline comparison. Keep PR #521 OPEN / DRAFT; #486/#517/#522 remain queued.
- No market rows, threshold/candidate choice, new features/indicators, model fitting/training, validation/test reopening, testnet, live activity or cleanup is authorised.


## 11. W1 current checkpoint — 29 December 2026, 12:53 UTC

This W1 checkpoint supersedes earlier W1 branch and owner-precheck snapshots in sections 8–10. It records only W1 Result 1.

- Main: `b94895bd18df51c4ed620aa02b4fdc9062c90d91`.
- W1 branch head: `1c8719c4846541d8f2c12988253dad96f59e891d`. PR #521 remains OPEN / DRAFT / NOT ACCEPTED.
- W2 branch ref fetched by the owner's previous combined batch: `73f49ba6e1c20229715ce48628cdb3749d17e9c4`. W1 has not inspected Result 2 or W2 implementation.
- W1 Result 1 run `20261229T125348Z-1730503`, report blob `b3c9338d7548d67e8abc03a417633ea33b6c1d3a`: candidate syntax, fail-closed and W2 scoped-runner harness prechecks passed; publisher harness failed and the safe detail was `NOT_AVAILABLE`. VM exit 126 / `BRANCH=RUN_NOT_STARTED`; no W1 project stage or baseline comparison ran.
- Cause of the remaining evidence gap: non-zero harness exits that bypass both explicit `fail()` and ERR handling had no marker. Commit `386baecf16aff39d4ac85f3a862a7b2094575254` adds an EXIT fallback plus a self-test; commit `1c8719c4846541d8f2c12988253dad96f59e891d` installs it before early exits and keeps cleanup errors from suppressing the marker. An isolated Bash test confirmed marker emission and exit-status preservation; the repository harness has not passed.
- Next gate: run the exact current `AGENTS.md` Section 5 block at live refs. The entire publisher harness, including the abnormal-exit self-test, must pass before VMware starts. Then inspect W1 Result 1 only, verify exact current W1 head SHA, focused W1 checks and same-run baseline proof.
- No market rows, candidate threshold selection, features/indicators, model fitting/training, validation/test reopening, testnet, live activity or branch cleanup.

## 12. W1 current checkpoint — 29 December 2026, 13:00 UTC

This supersedes earlier W1 refs and owner-precheck snapshots in sections 8–11. It uses only W1 `VM Result 1.txt`.

- Main: `b94895bd18df51c4ed620aa02b4fdc9062c90d91`.
- W1 latest publisher-harness head: `9b2e7236c204b82351dd9e3dae63657cc5333d65`. PR #521 remains OPEN / DRAFT / NOT ACCEPTED.
- W2 ref used in the prior owner invocation: `73f49ba6e1c20229715ce48628cdb3749d17e9c4`. W1 has not inspected Result 2 or W2 implementation.
- Latest W1 Result 1 run `20261229T125952Z-1731437`, blob `fadfec30e800dde342701018b8f870c3c2d46abe`: publisher harness precheck failed; transported marker `CASE:bootstrap:LINE:0`; VM exit 126 / `BRANCH=RUN_NOT_STARTED`; no W1 project-stage validation or baseline capture ran.
- Root cause was a corrupted W1 harness file: its marker smoke-check had lost the report-path/assertion tail, while a helper-test edit had appended a duplicate test-script segment after the final PASS line. Commit `9b2e7236c204b82351dd9e3dae63657cc5333d65` restores the last intact harness base and cleanly reapplies marker handling. GitHub read-back verifies one 1,276-line harness body, a single fixture/helper declaration set, one final PASS line, no malformed marker line, and direct/helper/ERR/EXIT self-tests before publisher fixtures.
- No `bash -n`, actual publisher harness PASS or VMware result is claimed for this commit. Next gate: current Section 5 prechecks; VMware starts only if all pass. Then W1 reads Result 1 only and evaluates exact-head W1 tests plus same-run baseline proof.
- No market rows, candidate selection, features/indicators, training, validation/test reopening, testnet, live activity or cleanup.

## 13. W1 current checkpoint — 29 December 2026, 13:08 UTC

This supersedes earlier W1 run snapshots in sections 8–12 and uses only Result 1.

- Main: `b94895bd18df51c4ed620aa02b4fdc9062c90d91`.
- W1 head after current marker-capture correction: `5a6fbb7c1b4690374d5e718b5327c00ef83682f2`. PR #521 remains OPEN / DRAFT / NOT ACCEPTED.
- Previous owner-run W2 pin: `73f49ba6e1c20229715ce48628cdb3749d17e9c4`. No W2 Result 2 or source inspection is part of this W1 checkpoint.
- Latest W1 Result 1 run `20261229T130754Z-1732389`, blob `773389c7d8dc4c1a699aafac02ce7a4a7c84cad5`: publisher harness precheck FAIL, marker `CASE:bootstrap:LINE:95`, VM exit 126 / `BRANCH=RUN_NOT_STARTED`. All other listed prechecks passed. The run tested the prior W1 head and no project test/baseline stage ran.
- Root cause: six sed basic-regex captures in the direct/helper/ERR marker self-tests used doubled backslashes, so expected/actual source-line captures were empty and line 95 assertion failed. Commit `5a6fbb7c1b4690374d5e718b5327c00ef83682f2` corrects all six escapes. A shell smoke check of the capture pattern returned matching line `95`; repository harness not yet executed against the current head.
- Next gate: run the exact current `AGENTS.md` Section 5 command. All candidate syntax and publisher harness checks must pass before combined VMware. Then W1 consumes Result 1 only, requires exact branch SHA and same-run W1 baseline proof.
- No market rows, candidate selection, indicators, training, validation/test reopening, testnet, live activity or branch cleanup.

## 14. W1 current checkpoint — 29 December 2026, 13:12 UTC

- Current W1 head: `123e43c9cd7e09b20db3666212af28ae95e975a8`; main remains `b94895bd18df51c4ed620aa02b4fdc9062c90d91`. PR #521 OPEN / DRAFT / NOT ACCEPTED.
- Latest W1 Result 1 run `20261229T131153Z-1735670`, blob `0759a19540d1f6956c3286e22fa8b6b5a8da6ce2`: publisher harness precheck FAIL at `CASE:w2-scoped-mypy-diagnostics:LINE:743`; all other listed prechecks passed. VM exit 126; no W1 project tests or baseline stage ran.
- The synthetic diagnostic fixture emitted `FAIL: branch w2/sample-branch ...`, but publisher parser's canonical branch result matcher is `FAIL: w2/sample-branch ...`. Exit status was seen, but final branch SHA/result was not; this blocked the W1 cross-lane inventory capture.
- Commit `123e43c9cd7e09b20db3666212af28ae95e975a8` corrects the single fixture summary token. This is W1 harness test data only, not a W2 source change. Marker capture fix remains `5a6fbb7c1b4690374d5e718b5327c00ef83682f2`.
- No current-head owner syntax/harness run or VMware run is claimed. Rerun exact Section 5 block. Only after every precheck passes should combined no-merge VMware start. Consume Result 1 only and require exact W1 SHA and same-run baseline proof. Do not inspect Result 2 or W2 implementation.

## 15. W1 current checkpoint — 29 December 2026, 13:19 UTC

- Main: `b94895bd18df51c4ed620aa02b4fdc9062c90d91`.
- W1 head: `86649bc1181ad9172d72e7332c89bbb089919158`; PR #521 OPEN / DRAFT / NOT ACCEPTED.
- Latest W1 Result 1 run `20261229T131843Z-1739116`, blob `0ded5689862b0eb639e64951f850d07e5b12fa2d`: publisher harness FAIL at `CASE:w2-scoped-mypy-diagnostics:LINE:771`; all other listed prechecks passed. VM exit 126, no project stage or baseline comparison ran.
- In the synthetic exit-127/unavailable fixture, publisher marked cross-lane W2 scoped mypy inventory `NOT_AVAILABLE` but leaked a W1-owned diagnostic into generic output. Existing test asserts this diagnostic is omitted unless inventory evidence is validly captured.
- Commit `86649bc1181ad9172d72e7332c89bbb089919158` defers W1-owned diagnostics from the W2-scoped stage to the dedicated validated cross-lane inventory output, preventing partial diagnostic leakage.
- No current-head syntax check or publisher integration PASS is claimed. Rerun the exact Section 5 block; it is textually unchanged. VMware starts only after all prechecks pass. Consume Result 1 only, require exact W1 SHA and same-run baseline proof; no Result 2 or W2 source inspection.

## 16. W1 current checkpoint — after owner command returned publisher exit 2

- Main: `b94895bd18df51c4ed620aa02b4fdc9062c90d91`.
- W1 head: `62116ba4ddee1a20b93127c48113462bd381ea9e`; PR #521 OPEN / DRAFT / NOT ACCEPTED.
- Owner terminal output reported candidate publisher syntax error near `done < "$LOG_FILE"` at line 272; publisher harness failed on migration fixture line 538. The command ended with `VM_TEST_EXIT=126`, `RESULTS_PUBLISH_W1_EXIT=2`, `RESULTS_PUBLISH_W2_EXIT=2`, `SHELL_CHECK_STATUS=FAIL`.
- Thus neither W1 nor W2 result report was pushed. Last known W1 Result 1 is still run `20261229T131843Z-1739116` (blob `0ded5689862b0eb639e64951f850d07e5b12fa2d`), which predates this correction; no current validation can be inferred from it.
- Cause: previous edit for fail-closed W1 cross-lane diagnostic suppression accidentally omitted generic diagnostic append/count statements and the outer conditional's closing `fi`. Commit `62116ba4ddee1a20b93127c48113462bd381ea9e` restores append, count increment and balanced conditionals.
- Read-back confirms that code block exists. No current-head owner `bash -n`, integration harness PASS or VMware run is claimed.
- Next: rerun exact Section 5 command; unchanged. Require publisher Bash syntax PASS, entire publisher harness PASS and W1 report publication exit 0 before combined no-merge VMware. W1 consumes Result 1 only; no Result 2 or W2 source inspection.

## 17. W1 current checkpoint — 29 December 2026, 13:27 UTC

- Main: `b94895bd18df51c4ed620aa02b4fdc9062c90d91`.
- W1 head: `0b71b0717bc50ad5a290e30e0accbe20ff95e2bf`; PR #521 OPEN / DRAFT / NOT ACCEPTED.
- Latest pushed W1 Result 1 run `20261229T132614Z-1744327`, blob `5a05114c0189a123db8b906fb49867265ce5ff04`: publisher `bash -n` failed at line 1127 near `(`; publisher harness failed at scoped-mypy fixture line 771. VM exit 126; no project stage ran.
- Publisher source contained a full 719-line script body, then an orphaned line plus a duplicated 443-line tail after the final `exit 1`. This duplicate left a dangling quote and caused the line-1127 parser error. Commit `0b71b0717bc50ad5a290e30e0accbe20ff95e2bf` removes the orphan and duplicated tail.
- The exit-127 scoped-mypy fixture's W1-owned diagnostic continued to leak into generic W1 output. Same commit omits all `w2/*` diagnostics from W1 generic diagnostics; valid W1-owned cross-lane output is emitted only by the evidence-gated inventory block.
- Source read-back: one 719-line body; duplicate tail removed; no per-line quote imbalance; corrected W2 branch guard. No owner `bash -n`, integration harness PASS or VMware run claimed yet.
- Next: rerun exact Section 5 command, unchanged. Require publisher Bash syntax PASS, full publisher harness PASS and W1 publication exit 0 before VMware. Consume Result 1 only; no Result 2 or W2 source inspection.

## 18. W1 current checkpoint — 29 December 2026, 13:37 UTC

- Main: `b94895bd18df51c4ed620aa02b4fdc9062c90d91`.
- W1 head: `42285967032984996583421704aa106fff36f6aa`; PR #521 OPEN / DRAFT / NOT ACCEPTED.
- Latest pushed W1 Result 1 run `20261229T133634Z-1747717`, blob `5397ed6b7b5b4a2180dcaa043369f586da0f37c9`: publisher `bash -n` PASS, publisher harness `bash -n` PASS, integration harness FAIL at `w2-scoped-mypy-diagnostics:LINE:771`; VM exit 126 and no W1 project tests ran.
- Line 771 was a false positive: the fixture appended a CAPTURED report containing the W1-owned diagnostic, then later asserted that the entire accumulated report did not contain it in the NOT_AVAILABLE scenario.
- Commit `42285967032984996583421704aa106fff36f6aa` extracts the latest `RUN_ID` record and scopes NOT_AVAILABLE content assertions to that new record. It keeps the prior CAPTURED test and adds a fail-closed missing-latest-record assertion.
- No full integration harness PASS or VMware run is claimed after this fix. Rerun exact Section 5 command (unchanged); require publisher integration PASS and W1 publication exit 0 before VMware. Consume Result 1 only; do not inspect Result 2 or W2 source.

