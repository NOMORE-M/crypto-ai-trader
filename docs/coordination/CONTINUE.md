# Persistent continuation plan

Last reconciled: 29 December 2026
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

### Current live refs and validation state — 29 December 2026

- main `2c2230995f707df90265e956bc8b474a294054f2`; W1 #521 `ff094352ed32c0a41453983c2aed3c022db62e41`; refresh W2 #519's exact head from Git on each continuation; vm-results `63712d01a602e238f4623224c2e6e2d1e8716307`.
- W1 report-fidelity/publisher changes are on its unmerged candidate branch and have not passed exact-current-head harness validation. The numbered report tree is already present; W1's candidate implements the one-time legacy archive/import. Do not manually rename the report branch.
- Latest W2 report run `20261228T143253Z-1205952` failed publisher harness precheck (exit 1) and stopped with invocation exit 126 / `RUN_NOT_STARTED`; no W2 branch tests ran. Previous started W2 run `20261228T135217Z-1188690` had a 21/0 worker-filter comparison but global stages remained FAIL and scoped W2 gates were absent.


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

- Live refs refreshed 29 Dec 2026: main `2c2230995f707df90265e956bc8b474a294054f2`; W1 PR #521 `ff094352ed32c0a41453983c2aed3c022db62e41` (136 ahead / 0 behind); refresh W2 PR #519's exact head from Git; `vm-results` `63712d01a602e238f4623224c2e6e2d1e8716307`. W2 source/test blobs are unchanged since code-tested head `10c30fced4b8c4ed4b48b712f07329c9ae7d0440`.
- Latest W2-only Result 2 is run `20261228T143253Z-1205952`: publisher integration harness precheck FAIL (exit 1), VM invocation exit 126, `BRANCH=RUN_NOT_STARTED`; no W2 branch tests ran and no SHA was tested. The report does not expose the harness diagnostic or candidate W1 SHA.
- `docs/coordination/W2.md` now contains a fail-closed exact-ref preflight that fetches and exports `W2_MAIN_SHA` and `W2_EXPECTED_SHA` from remote-tracking refs. The 13:51 retry failure was a missing `W2_EXPECTED_SHA` export. This pin block does not invoke the wrapper.
- W1 runner integration is still needed: its Section 5 clears generic runner overrides, while `vm_test.sh` applies `VM_BRANCH_RUNNER_OVERRIDE` to every non-main worker branch. A W2-only wrapper cannot be safely applied to a combined W1+W2 batch through that generic override. W1 must add a W2-specific hook or a separate main+W2 invocation before scoped evidence can be published.
- Last started W2 branch run is `20261228T135217Z-1188690` on exact W2 SHA `10c30fced4b8c4ed4b48b712f07329c9ae7d0440`: 21 W2 baseline failures / 0 new W2 failure names, but repository Ruff/mypy/full pytest FAIL. No W2 scoped Ruff/mypy or individually counted focused pytest stages were published.
- W1 #521's current candidate `ff094352ed32c0a41453983c2aed3c022db62e41` contains the numbered-report publisher and a one-time archive/import path for the old plural report filenames; its AGENTS S0 paths now use the actual numbered files. These candidate changes remain unvalidated at that exact head. The 14:32 W2 report does not prove that it tested current W1 head. The live report tree already contains exactly `VM Result 1.txt` and `VM Result 2.txt`; no manual rename is required.
- H-W2-to-W1-024 remains the coordination record for the report-path problem; its original manual-migration suggestion is superseded by W1's candidate built-in migration. Do not mutate `vm-results` or edit W1-owned scripts.
- Once W1 has a passing current-head candidate publisher/fail-closed precheck, run the fresh exact-head owner command from W1 AGENTS. W2 acceptance requires changed-path Ruff on all nine W2 Python paths, mypy on five W2 source modules, four individually counted focused pytest modules, repository full pytest and same-run worker-filtered baseline comparison. Require zero new W2 failure names, all W2 scoped gates PASS, and preserve global FAIL statuses.
- Code/test scope remains five W2 evaluator/scaling source files and four W2 focused tests. Preserve forecast availability, tau-boundary interval censoring, STOP_FIRST precedence, physical `q_episode_id` identity and calibration partition separation. Do not edit W1-owned paths or `scripts/**`.
- PR #519 remains OPEN / DRAFT; #514 is not accepted. Do not start #495/#507/#510/#484, merge, clean branches, fit models, select thresholds, add indicators or touch testnet/live paths.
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

