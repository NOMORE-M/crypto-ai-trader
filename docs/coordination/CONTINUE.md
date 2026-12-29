# Persistent continuation plan

Last reconciled: 28 December 2026, 02:36 UTC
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

- Branch: w2/qt-evaluator-post-collection-fixes-20261228. Resolve its exact current head from live PR #519 metadata immediately before any owner command; this continuation updates coordination/docs only after the last reported tested implementation head.
- Live main is fb37eff0c017508676502c1c6c44c3d25cef3bbf. Live W1 branch is w1/early-warning-actionability-scorecard-20261228 at 910f8cc10c08a76b2c30171c84d3e83dbaab062d; its publisher/harness implementation was committed at 653ac012cb539cf3c16f9ec52a0bee2769d74be8 and the latest W1 commit is README-only. PR #519 and PR #521 remain OPEN/DRAFT. These live refs supersede the older snapshot values in the historical main/PR register above.
- Latest W2-only owner report: 20261229T004140Z-1425834 tested W2 EXPECTED=ACTUAL=2c6364d80020e66ec478719b4bac8ac24a112810 with invocation main fb37eff0c017508676502c1c6c44c3d25cef3bbf. It predates the W1 publisher inventory update and subsequent W2 documentation commits, so it is not exact-current-head acceptance evidence.
- On that report: scoped W2 Ruff PASS; four focused modules separately PASS (20/20 alert family, 26/26 onset observability, 21/21 probability calibration, 103/103 surge evaluation; 170 total); W2 same-run baseline comparison PASS (21 baseline names / 0 new). Scoped W2 mypy FAIL (exit 1, four errors), but Result 2 contains no actual diagnostic messages or paths. Repository Ruff/mypy and full pytest remain FAIL; full pytest 1,174 collected / 1,120 passed / 53 failed / 1 skipped. Keep the global FAIL visible.
- Read-only W2 baseline inventory is committed at docs/research/w2_514_baseline_failure_inventory.md. It lists 21 W2 failure node IDs and first tracked test-file commits/PRs. Current main test definitions were checked. The Result 2 comparator is aggregate-only and does not publish its per-node main-side failure set; do not claim an individual main-side failure match.
- W1 publisher implementation commit 653ac012cb539cf3c16f9ec52a0bee2769d74be8 (on current W1 head 910f8cc10c08a76b2c30171c84d3e83dbaab062d) adds W2 scoped-mypy diagnostic inventory: total/W2/SHARED/UNKNOWN/OTHER_WORKER counts and path/count rows for W2/SHARED/UNKNOWN. Its exact-stage harness fixture classifies a synthetic six-diagnostic sample 3 W2 / 1 SHARED / 1 UNKNOWN / 1 OTHER_WORKER, excludes SHARED/UNKNOWN/W1 message text from Result 2, retains the full local log and checks the counterpart report blob is unchanged. This is source/harness inspection only; no owner report has exercised this candidate yet.
- Shared onset source src/crypto_trader/q_t_onset_observability.py is byte-identical on W1 and W2 at blob e45049e6125f5a4fd01ea909696c4c63b41e8414. Keep its ownership SHARED; no independent W2 edit.
- Required next action: run the exact Section 5 block from the live W1 candidate AGENTS.md, which pins current main and W2 refs, extracts the publisher/runner/harnesses from the live W1 branch (currently 910f8cc10c08a76b2c30171c84d3e83dbaab062d), runs prechecks and a single no-merge main+W1+W2 VM invocation, then publishes each worker report separately. After publication, W2 reads only VM Result 2.txt and classifies the four actual mypy errors from the new inventory. If W2-owned errors appear, repair only those proven issues; if all are SHARED, hand off for coordinated treatment without solo edits.
- Keep #519 OPEN/DRAFT and #514 NOT ACCEPTED until exact-current-head scoped Ruff=0, scoped mypy=0, all four focused modules PASS, zero new W2 failure names, and the final owner report are present. Do not start #495/#507/#510/#484; no indicators, schema expansion, model fitting, threshold selection, market-data/owner-data activity, testnet or live.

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

## 7. Research-lead live reconciliation — 29 December 2026, 21:45 UTC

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
