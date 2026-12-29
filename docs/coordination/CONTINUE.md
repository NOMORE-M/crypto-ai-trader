# Persistent continuation plan

Last reconciled: 29 December 2026, 15:22 UTC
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


## 8. Historical checkpoint — 29 December 2026, 11:27 UTC (superseded by section 9)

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
- Research-lead detailed task on PR #521: comment `8183915567`; issue #487 tracking note: `8183931719`.
- Root cause of the repeated *diagnostic communication gap* is established from the source: Section 5 writes precheck command/output to owner-local `/tmp/vm_publisher_precheck.details.log`, while its published `VM_LOG` contains only summary exit markers. The publisher cannot include the assertion because it never receives the detail.
- W1 must implement bounded/sanitised/case-ID precheck detail transport to Result 1 only; Result 2 must retain generic precheck status without W1 assertion text. Before the final acceptance run, sync the two current-main ledger commits into the W1 branch (no source conflict expected because only CONTINUE changed on main) and test the resulting exact head. Add synthetic tests for no leakage, secret redaction, path removal, size cap, NOT_AVAILABLE fallback, report-only pathset and unchanged counterpart blob. Preserve the existing worker-owned diagnostic allowlists and no-new-mypy-signature evidence rules.
- After these tests pass, run one combined no-merge Section 5 invocation at exact live refs. Use the new Result 1 to diagnose the actual failing fixture; repair only that demonstrated issue, then complete exact-head validation.
- Four main-only W1 mypy signatures remain NEEDS_REVIEW unless source resolution is established. Zero branch-only signatures count as no-new-regression only with complete same-command, exit, exact-ref and diagnostic-capture proof.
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


## 9. Current live checkpoint — 29 December 2026, 15:22 UTC

This section is now the active cross-worker source of truth. It supersedes the earlier 11:27 checkpoint and all older W1/W2 run/ref snapshots. Refresh live GitHub state before each continuation.

### Current refs and branch dispositions
- Main at checkpoint start: `b94895bd18df51c4ed620aa02b4fdc9062c90d91`.
- W1 branch `w1/early-warning-actionability-scorecard-20261228`; PR #521 / issue #487; head `2377cbe09c4b5cb461d6f96b019bd10605ad7fa2`; base `b94895bd...`; OPEN / DRAFT / NOT ACCEPTED / mergeable=true.
- W2 branch `w2/qt-evaluator-post-collection-fixes-20261228`; PR #519 / issue #514; head `73f49ba6e1c20229715ce48628cdb3749d17e9c4`; base still `fb37eff0...`; OPEN / DRAFT / NOT ACCEPTED / mergeable=false (3 behind current main).
- One active implementation branch per worker. No merge, branch deletion or second implementation branch before the active issue's gates are accepted.
- W1 task comment `8190190670`; W2 task comment `8190201156`. These replace the 11:27 directions and explicitly contain multiple sequenced tasks.

### Latest exact owner evidence — publisher blocker cleared
**W1 Result 1** run `20261229T140742Z-1766411` (14:07:42 UTC):
- Invocation main: `b94895bd...`; exact tested W1 code SHA: `74723b4bc8f3cb513f245d4b45e7c17b277b3cca`; EXPECTED=ACTUAL.
- All publisher, fail-closed, W2-runner and shell prechecks PASS; branch started.
- Focused threshold Ruff/pytest 42/42 PASS; scorecard Ruff/mypy/pytest 42/42 PASS; quote-pilot Ruff/pytest 19/19 PASS; fail-closed runner regression PASS.
- Same-run W1 full-pytest baseline: 53 baseline failure names / 0 new PASS.
- Global required stages remain FAIL: Ruff 15 findings, mypy 34 errors, full pytest 1,174 collected / 1,145 passed / 28 failed / 1 skipped. `FINAL_BRANCH_RESULT=FAIL`, `ALL_STAGES=FAIL`. This is not repo-green or PR acceptance.
- Current PR head `2377cbe...` is 13 commits after `74723b4...`; compare shows only README.md and `docs/coordination/W1.md`, no executable or test paths. Record `TESTED_CODE_SHA`, `CURRENT_HEAD_SHA`, and `VALIDATION_INHERITED_FROM`; do not claim the docs head was executed by VMware.
- The targeted owner comparison reported same Binance/trading-execution Ruff/mypy diagnostics and identical 12 failed test IDs on W1 and main in those targeted paths. It did not waive these errors. An isolated threshold-only mypy check on an intermediate W1 archive succeeded; imported W1 diagnostics shown in W2's five-root run belong to the separate main-based W2 worktree, not evidence to guess at or patch W2.
- Keep #521 OPEN/DRAFT while its overall owner run remains FAIL; preserve no-new-baseline evidence as a separate PASS.

**W2 Result 2** run `20261229T140808Z-1780349` (14:08:08 UTC):
- Invocation main: `b94895bd...`; exact W2 SHA: `73f49ba6e1c20229715ce48628cdb3749d17e9c4`; EXPECTED=ACTUAL.
- All publisher, fail-closed, W2-runner and shell prechecks PASS; W2 branch started.
- Scoped Ruff PASS across nine W2 paths.
- Four focused modules PASS: alert-family 20/20, onset-observability 26/26, probability-calibration 21/21, surge-evaluation 103/103 (170 total).
- Same-run full-pytest baseline: 21 existing W2 failures / 0 new PASS.
- Normal five-root scoped mypy FAIL exit 1 with 4 diagnostics, inventory total 4 / W2-owned 0 / SHARED 0 / UNKNOWN 0 / OTHER_WORKER 4. Result 2 withholds foreign diagnostic messages; don't infer or patch W2 source based on a count.
- Global repository Ruff 18, mypy 31, full pytest 1,174 collected / 1,120 passed / 53 failed / 1 skipped; aggregate FAIL. This is not repo-green or #514 acceptance.
- This 14:08 run supersedes all 10:58/08:11 W2 statuses. Update README, W2.md, PR #519, #514 and import-provenance note.

### Current W1 tasks — issue #487 / PR #521
The W1 active work order is [PR #521 comment 8190190670](https://github.com/NOMORE-M/crypto-ai-trader/pull/521#issuecomment-8190190670).
1. Reconcile #487's evidence matrix and clean the PR summary: current code test 74723..., current docs head 2377..., docs-only diff; label every metric contract requirement PASS / GAP / NOT_EVALUABLE. Keep global FAIL explicit.
2. Add a pure, synthetic-only paired lead-time identification helper to the existing research scorecard (not production): for same episode interval [L,U], reference/challenger warning times aR/aC and minimum lead m, compute d(T)=1[T>aC+m]-1[T>aR+m], then sharp min/max across T∈[L,U]. Evaluate endpoints, in-range breakpoints and open segments; preserve strict inequality. Missing/incomplete/censored support returns NOT_EVALUABLE. Keep official definite-early metric unchanged; no new label/feature.
3. Produce #486 formula/design package for the existing accepted/unrewarded buy-pressure decomposition, with no VPIN/feature/schema integration, no market rows, and preregistered falsification after matching the initial impulse, spread/liquidity and volatility at B=0.1.
4. Prepare a #454 sequential-warning stopping-rule design: single-bar baseline vs persistence/CUSUM, explicitly quantify detection delay and missed one-bar surge; no parameter tuning until #484.
All work stays on the one current W1 branch; no market/validation/test selection or production integration.

### Current W2 tasks — issue #514 / PR #519
The W2 active work order is [PR #519 comment 8190201156](https://github.com/NOMORE-M/crypto-ai-trader/pull/519#issuecomment-8190201156).
1. Update #514/PR #519/W2.md/README/change note to make Result 2 `20261229T140808Z-1780349` the current run. Explicitly retire 10:58 PRECHECK-only and the 08:11 historical run.
2. Sync current main into W2 safely, preserving main's canonical section 8 and moving W2-specific history into W2.md. No force-push. W2's `CONTINUE.md` must not overwrite the cross-worker ledger.
3. Correct `docs/research/w2_514_mypy_import_provenance.md`: the explicit 12-root closure is 11 W2-owned local files plus the shared onset-observability root, not 12 W2-owned. Keep the four Result2 diagnostics classified OTHER_WORKER without path guesses. The 12-root `--follow-imports=silent` proposal is PROPOSED / NOT EXECUTED / NOT AN ACCEPTANCE SUBSTITUTE; preserve normal five-root and global mypy.
4. Produce a synthetic-only W2 four-state contract/test-gap matrix: simplex; nested H/tau relationships; physical Q episode/origin identity; target-touch interval/tau censoring/STOP_FIRST; strict forecast availability; split provenance; proper-score support; execution/actionability separation. Add a test only if a concrete uncovered W2-owned property is shown.
5. Prepare the #495 merged-PR closeout packet as documentation/checklist only, to be used after #514 acceptance. PR #502 is already merged; preserve the 220-scenario × 250-replication report, 37/220 under-covered scenario intervals, adverse symbol-cluster case, six 2k/10k sensitivities and report digest. Keep EWT/Fano PROVISIONAL; arbitrary dependence NOT_EVALUABLE. Do not open a second W2 branch or start #507 ahead of the #495 closeout sequence.

### Research updates — what could genuinely improve prediction quality
1. **Policy-level warnings matter more than ranking alone.** Phothong et al., *Analytics* 5(4), 51 (11 Nov 2026; DOI 10.3390/analytics5040051), evaluated 2,340 daily Bitcoin observations and 51 two-sided extreme events. One selected volatility policy issued 77 warnings and captured nine events; other policies with apparently stronger or comparable ranking produced materially different operating warning counts. This is daily Bitcoin tail-risk, not 5m Spot evidence, but it directly reinforces our separation of score ranking, fixed-budget warning policy and economic/execution value. citeturn526734view0turn526734view1
2. **Label and threshold construction can dominate apparent warning skill.** Sukprasert et al., *Risks* 14(9), 215 (15 Sep 2026; DOI 10.3390/risks14090215), used 334 daily BTC observations with five expanding folds. Fixed vs train-only event definitions materially changed AP, and one locked operating rule produced no true-positive warnings under train-only cutoffs. This is not transferable performance evidence; it supports freezing our event labels and judging the actual operating warning policy, not tuning labels to improve scores. citeturn526734view3turn358643search0
3. **Early-warning precursor signatures can be event-specific.** Garcia Seuma's July 2026 crypto-perpetual liquidation-cascade preprint found no single critical-slowing-down signature across seven events; some abrupt exogenous shocks lacked the signature. This is downside futures evidence, not an upward Spot predictor, but it warns against expecting a universal precursor or adding a generic persistence/variance feature. Test warning calculations on matched event episodes and keep alternative mechanisms as uncertainty, not new feature sources. citeturn724544view2
4. **Order-flow evidence is contradictory and context dependent.** Kitvanitphasu et al. report VPIN predicts Bitcoin price jumps in a high-frequency study; Rajendran & Singaravelu's one-second Bybit BTC/ETH futures study found its matched price-impact persistence difference was not distinguishable after matching key initial conditions. Neither validates VPIN for our Binance Spot 5m model. No new indicator is proposed. citeturn358643search3turn358643search4
5. **Competing-risk calibration belongs to each cause and time horizon.** Alberge et al. (AISTATS/PMLR 300, 2026) explain why generic survival calibration is inadequate for competing-risk probabilities. Our current next step is read-only coherence/calibration audit for each frozen H/tau cell; no new model head, censoring estimator or score objective is authorised. citeturn358643academia9

### Global stop conditions and tidy-up
#347 still admits zero exact historical ordinary-crypto Q_t rows; empirical lift, recall, calibration, actionability, EQ and profitability remain NOT_EVALUABLE. #94 remains OPEN/NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; training/live disabled; TOWNS locked.

Do not start broad GitHub cleanup while #521/#519 remain active. After acceptance, perform one controlled tidy pass: align README/CONTINUE/W1/W2/PR bodies, replace repetitive stale status narratives with a current checkpoint plus immutable run history, standardise labels/owners, close only proven superseded issues with links, verify one branch per worker, and remove only branches proven merged/stale. Preserve report digests and all provenance.


## 10. W1 current checkpoint — focused repairs and W2 label gate committed; local validation pending (30 December 2026)

This W1 update preserves canonical shared sections 1-9 and all W2 coordination/history. It records W1-only evidence. Refresh live refs and consume only W1 Result 1 on every continuation.

### Current W1 refs and status
- Main / PR base: `3de94755c0a3a64038a2a8a507d84f04809083a4`.
- W1 branch `w1/early-warning-actionability-scorecard-20261228`; current PR #521 head `a242bdba00cba45700785762ada6387d4b9b4ebb` (316 ahead / 0 behind; merge base equals main). PR #521 / issue #487 remain OPEN / DRAFT / ACTIVE / NOT ACCEPTED / unmerged.
- Only one active W1 implementation branch exists. No force-push, second branch, merge or cleanup is permitted before acceptance. The branch is in Worker 1's lane; no W2 source/test changes were made.

### Latest W1 evidence — Result 1 only
Latest W1 report remains run `20261229T170143Z-1808961`, tested SHA `8e4b471ff2d7034d3d3c0012d93be346acac149d` exactly against invocation main `3de94755c0a3a64038a2a8a507d84f04809083a4`. Prechecks passed and W1 ran.
- Threshold Ruff/pytest: PASS, 42/42.
- Scorecard Ruff: FAIL, one finding (the exact Ruff diagnostic line is not present in the published Result 1).
- Scorecard mypy: FAIL, two `datetime | None` comparison errors at `scripts/qt_actionability_scorecard.py:221,223`.
- Scorecard pytest: FAIL, 86/87; `test_paired_minimum_lead_genuine_no_warning_is_not_unknown` failed at test line 1267.
- Fail-closed runner and quote-pilot 19/19: PASS. Same-run W1 full-pytest baseline: PASS, 53 existing / 0 new.
- Repository-wide Ruff 15, mypy 34, full pytest 1,174 collected / 1,145 passed / 28 failed / 1 skipped remain FAIL; `ALL_STAGES=FAIL`.

### W1 ordered work package
1. **DONE:** #487 Stage 1 evidence matrix and tested-code provenance reconciliation.
2. **IMPLEMENTED / OWNER VALIDATION PENDING:** paired minimum-lead closed-form helper. Current commit narrows optional cutoffs for mypy and changes the NO_WARNING test interval to cross the cutoff; it preserves strict endpoints, true NO_WARNING versus UNKNOWN and NOT_EVALUABLE.
3. **IMPLEMENTED / OWNER VALIDATION PENDING:** #486 synthetic-only buy-pressure decomposition, ten synthetic tests and cited formula/falsification note; no new vector/schema/production input.
4. **DONE — DESIGN ONLY:** #454 single-bar / persistence / CUSUM stopping-rule package. No detector or operating point was selected.
5. **IMPLEMENTED / LOCAL HARNESS VALIDATION PENDING:** W1-owned W2 scoped runner now includes `W2_FOCUSED_QT_LABELS` for `tests/test_q_t_labels.py`. The runner regression checks count propagation and a deliberately failing label test; publisher parsing writes its module counts and diagnostics only to Result 2, with explicit W2 path ownership.

### Sync repair, validation boundary and restrictions
The previous owner attempt stopped before VMware because `git switch main` failed while local `main` was checked out in the primary worktree. The W1 branch already contains current main (316/0); no merge/rebase is needed. Section 5 fetches directly into `refs/remotes/origin/main` and resolves `MAIN_SHA` from that ref. Its regression contract rejects local-main switching/pulling. Relevant commits: `586e83c0a8018d0beadc136f84b2b51194db7c70`, `65dee5ac3abf507b16b176b9bf8d5f4e04667ed8`, and current source/test head `a242bdba00cba45700785762ada6387d4b9b4ebb`.

No shell syntax, candidate harness, project tests or VM run is claimed for the current head: this execution runtime has no mounted worker checkout and GitHub DNS is unavailable to its shell. Next W1 action is to execute candidate shell syntax and the runner/publisher/fail-closed regression harnesses in the worker checkout. Only after they pass should the exact-head Section 5 `--no-merge` owner batch be issued. Do not accept older Result 1 as current code evidence. Do not read Result 2.

Frozen constraints: no market/validation/test rows, capture/backfill, candidate/threshold selection or fitting, new features/indicators/signals/labels/schema, production integration, training, promotion, testnet or live activity. Preserve B=0.1 unique false physical `q_episode_id` episodes per complete eligible UTC day, one family first warning, exact H/tau, strict forecast availability / target lower-bound timing, and UNKNOWN distinct from NO_WARNING. #347 has zero admitted exact historical rows; empirical performance is NOT_EVALUABLE. #94 OPEN / NOT ACCEPTED; TOWNS locked.
