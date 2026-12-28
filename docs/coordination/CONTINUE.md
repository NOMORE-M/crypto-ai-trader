# Persistent continuation plan

Last reconciled: 28 December 2026 (UTC)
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

## 4. Current shared checkpoint

### Main and completed transport work

- Current main at reconciliation: `9ac0f2c3f314c842327363155ef5c66b23969a31`.
- W1 #513 / PR #518 is complete and merged into main as `9ac0f2c3f314c842327363155ef5c66b23969a31`. The `vm-results` publisher and worker report-consumption instructions are available on main. Issue #513 is closed.
- PR #520 (this persistent-continuation control plane) is merged as `9ca1dd2ffb84e9d3b12dce161fa557509c869d33`. `AGENTS.md` and this ledger now formally remove the need for owner-pasted task prompts or duplicated VM-result pastes.
- Dedicated `vm-results` branch contains append-only `VM Results W1.txt` and `VM Results W2.txt`. The workers must consume only their own file.

### Latest published VMware evidence

Run: `20261228T004527Z-986665`.

- The publisher integration and report append succeeded: `RESULTS_PUBLISH=PASS`.
- The actual test run failed: `VM_TEST_EXIT=1`, `ALL_BRANCHES=FAIL`. This is not repository-green and not a branch PASS.
- Main at that run was `85225f5c329b9e60bb18c034e93dafe89ce1bc88`, before PR #518 advanced main to `9ac0f2c3f314c842327363155ef5c66b23969a31`.
- The W2 #519 branch was tested at exact head `d9a3db0f1f48bec33038019fc740bf78bb303099`. It reduced the post-#512 failure inventory from 74 to 54 named tests, with no new failure names relative to the run's main comparison. Twenty W2 failures disappeared; one W2-owned test remains:
  `tests/test_surge_evaluation.py::test_event_execution_keeps_false_alert_classes_and_unfilled_costs_unavailable[late_target_only-tau0-late_target_only]`.
- The remaining 53 names are W1-owned: 41 early-warning-threshold and 12 trading-execution failures. They remain FAIL, not waived.
- The #519 report does **not** prove changed-file Ruff is clean. Its 31 captured mypy diagnostics are in W1-owned files; scoped W2 Ruff/mypy evidence still needs to be recorded.
- The branch's full-repository Ruff, mypy and pytest stages failed. Repair the one W2 test, run all four W2-focused modules, prove changed-file Ruff/mypy clean, compare full failure names and rerun the exact current head after any source change.
- This run did not validate W1 #487. Do not transfer its branch or infer a W1 PASS.

This is the latest published report checked at this checkpoint; later reports supersede it only when their run IDs, expected/actual SHAs and stage statuses are verified from `vm-results`.

## 5. Worker 1 queue — NOMORE-M

### ACTIVE: #487 — warning/actionability scorecard plus all 41 threshold failures

Branch: `w1/early-warning-actionability-scorecard-20261228`, PR [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521), current source head `d6c9d9cf21863d3aa26dde030e46309379d8bd43` before the documentation refresh. Synced to main `1be77042f187a71d39e69ce698eeb75b4273270c`: 38 commits ahead / 0 behind. The latest main-owned report-only publisher, publisher regression harness, and `AGENTS.md` owner command are now present on this branch. The owner command validates main plus current W1 #487 and W2 #519 remote refs and publishes via the publisher from main. Dedicated targeted Ruff/mypy/pytest gates and the 41-test root-cause inventory remain. Hosted Actions are not an acceptance substitute; exact owner VMware validation is pending. Keep PR #521 draft and unmerged.

Scope: synthetic scorecard Stage 1 and repair all 41 failures in `tests/test_early_warning_threshold.py`, plus W1-owned changed-file Ruff/mypy defects. Keep one active W1 branch. The branch changes are confined to the scorecard research/script/tests and `early_warning_threshold.py`/its tests plus W1 documentation.

Required repairs:
- Complete `EntryQualityEvidence` fixtures with `entry_fill_available_at`, positive `entry_unit_value`, and positive persisted `maximum_entry_unit_cost`.
- Every target-touch row must carry paired lower/upper interval bounds with valid semantics. Do not substitute `target_touch_at` for an exact interval.
- Fix true source/type defects: undefined `_duration_seconds`, unsupported `ThresholdMetrics` constructor keywords and any real Ruff/mypy findings. Do not loosen validation.
- Keep an inventory mapping each former failing test to its source defect or fixture defect.
- Scorecard primary ordering: false-alert feasibility first under B=0.1/day; preserve definitely-early warning recall with zero non-inferiority margin; then maximize actionable-entry recall; then EQ quantiles/conservative lead; after-cost only on complete-cost support. Also report reverse ordering as sensitivity.
- Synthetic-only. No market rows, threshold tuning, candidate selection or validation audit use before #484 firewall.

Acceptance: all 41 threshold tests and all 25 scorecard synthetic tests pass; changed W1 files have zero targeted Ruff/mypy findings (threshold and scorecard source); full pytest has no W1 threshold failure names and no new failures versus current main; exact final-head VMware evidence is published; update the issue/PR and this ledger. The current source head `d6c9d9cf21863d3aa26dde030e46309379d8bd43` is synced to main `1be77042f187a71d39e69ce698eeb75b4273270c` (38 ahead / 0 behind) and includes the current main-owned report-only publisher, publisher harness and owner command. Exact-head owner VMware validation, all focused tests, targeted mypy and the runner harness remain pending. Hosted Actions are not an acceptance substitute under current AGENTS.md; the prior workflow run only provides historical diagnostics (history gate pass, global Ruff fails on unrelated files, type/test skipped). Do not mark DONE just because an aggregate count improves.

### NEXT: #486 — buy-pressure / price-response diagnostic

Start only after #487 is accepted. Preserve the predeclared candle-level formula:
`buy_pressure_unrewarded = max(I_t,0) * (1 - min(max(r_t,0)/NTR_t,1))`.
It is a coarse flow/price-response disagreement / possible absorption diagnostic, not a bullish signal. The complementary accepted-pressure component is diagnostic only. Test domain/bounds/zero-NTR/missingness and synthetic falsification. Do not implement VPIN from 5m candles, add a production input, or claim the feature predicts a surge. Any market comparison or feature selection remains behind #484's immutable trial ledger.

### NEXT: #517 — W1 execution and adapter regressions

Start after #486. Own the 12 W1 execution failures and the Binance/trading Ruff/mypy findings. Trace each as source defect, fixture/expectation defect or unresolved. Keep the narrow trusted protective reduce-only MARKET SELL pre-submit-quote exception only when provenance, instrument, side, snapshot, venue-filter, actual-fill-time and reduce-only quantity bounds all validate. Ordinary BUY/SELL must continue rejecting quotes predating submission. Preserve atomic accounting and all venue-filter freshness/fidelity rules. All relevant execution tests and changed-file static checks must pass; exact VM evidence is required.

### LATER / DEPENDENCIES

- #454 sequential alert persistence: only after W2 #484 is merged; research/design work may be retained but no production sequential policy before the ledger/firewall.
- #464 event-level one-at-a-time ablation contract: after the candidate definitions are stable and with the #484 firewall in force.
- #455 robust-scaling comparison: only after W2 #465 partition-provenance work.
- Keep one W1 branch active; take the next unblocked item in this order. If a dependency is not met, record it and advance only to another explicitly unblocked W1 task.

## 6. Worker 2 queue — NONOCAT-MORE

### ACTIVE: #519 — Q_t evaluator regression repair

Issue/PR: #519 / [draft PR #519](https://github.com/NOMORE-M/crypto-ai-trader/pull/519).
Branch: `w2/qt-evaluator-post-collection-fixes-20261228`.
Last checked after PR #520, the branch was 19 commits ahead / 2 behind; merge base is pre-#518 main `85225f5c329b9e60bb18c034e93dafe89ce1bc88`. Main has since gained a ledger-maintenance commit, so recompute the live offset. Sync all current main changes safely without force-push before final exact-head validation; do not open a second W2 branch.

Immediate next action:
1. Trace the remaining `late_target_only` test through the cohort/outcome rows, actual target interval lower/upper bounds, `outcome_start_at + tau`, exact tau cell, first alert and false-alert class. Correct the fixture only if the fixture is wrong; otherwise repair the source. Do not weaken interval-censor semantics.
2. Run all four W2-focused modules: `test_q_t_alert_family.py`, `test_q_t_onset_observability.py`, `test_q_t_probability_calibration.py`, `test_surge_evaluation.py`.
3. Run Ruff and mypy on every changed W2 source/test file; require zero findings.
4. Run full pytest and compare the exact failure-name set with current main. The 53 W1 failures remain visible FAILs; no new names are allowed.
5. Publish an exact-current-head VMware result and update PR #519 / issue #514 and this ledger. Repeat after any source/head change.
Acceptance is not met while any W2-owned focused test or changed-file static finding remains.

### NEXT: #495 — honest exact statistical-grid closeout

The synthetic grid was merged through PR #502, but issue #495 remains OPEN / NOT ACCEPTED. This is a closeout/audit task, not permission to rerun or tune the simulation to hide adverse cells. Reconcile final source/test blob hashes, RNG seed, DGP definitions, all 220 scenarios × 250 replications, report digest, 2k/10k paired sensitivities, and exact-stage evidence. Preserve all 37 under-covered scenarios and the adverse symbol/cohort clustering cell (50.4% coverage; 48.8% false-pass in the reported setting). State assumptions and unsupported dependence cases plainly. EWT/Fano stays PROVISIONAL, arbitrary dependence NOT_EVALUABLE and B=0.1/day unchanged. Close the issue only with a contradiction-free, authoritative evidence record.

### NEXT: #507 / existing PR #510 — partial LONG BUY protection recovery

Keep existing branch `w2/partial-entry-protection-recovery-order-20261228` and draft PR #510 parked until #495 closeout is complete. Its latest compare after #520, before the subsequent ledger-maintenance commit, was 52 commits ahead / 5 behind (merge base `a2b03830d55adaad991b62d9af828cda41c10fc0`). Recompute the live offset when this task becomes active, then rebase/sync it to current main without force-push and rerun the full `tests/test_learning_application.py` module on the new exact head (the old 178-test PASS was on an earlier head). Require zero changed-file Ruff/mypy findings, crash/restart regressions, exact intent/order/fill/position/protection identity, protection restored before any residual BUY refresh/expiry/advance, and UNKNOWN fail-closed behaviour. Zero fill must not create a position plan; partial and complete fill remain distinct; existing trusted protective SELLs remain intact. Full pytest must introduce no new test names versus current main. Publish exact-head VMware evidence before merge.

### NEXT: #484 — immutable trial ledger / validation firewall

Start only after both #495 and #507 are complete. Preserve every trial disposition in the ledger, but only `COMPLETED` / `RETAINED` trials may enter validation comparisons. Freeze candidate universe, one-at-a-time ablations, split provenance, selection protocol and one-shot validation audit before any market-origin model/feature selection.

### REMAINING W2 ORDER

After #484, continue in order:
`#465 -> #467 -> #476 -> #462 -> #470 -> #477 -> #478 -> #481 -> #516 -> #515`.
Respect each issue's own dependencies and acceptance criteria. In summary:
- #465: train/fit partition provenance (unblocks W1 #455).
- #467: immutable point-in-time BBO quote snapshot.
- #476: persistent top-of-book imbalance using genuine quote provenance.
- #462: structural event definitions.
- #470: relative-flow / TRX / VSI comparison.
- #477: time-of-week nuisance normalization.
- #478: strictly lagged BTC/peer context.
- #481: downside-shock context.
- #516: prediction ranking vs calibration vs actionability diagnostics.
- #515: final queued W2 synthesis/closeout.
No candidate is promoted without registered ablation evidence on eligible episodes.

## 7. Operating rules for the research lead

- At the start of each continuation, re-read this file from current main; verify all branch comparisons and latest GitHub states rather than trusting the numbers above indefinitely.
- Do not ask the owner to repeat known project context. Do not ask for a new prompt when an issue already defines the task.
- Do not add, rename or change production indicators simply to increase signal count. Keep the frozen Q_t schema and current feature set until an approved one-at-a-time ablation demonstrates a material improvement in early-surge recall, actionability, EQ/lead and false-alert feasibility.
- Preserve the calibration-fit / threshold-fit / validation-audit / temporal-test / unseen-instrument separation. No repeated validation peeking or threshold/feature selection before #484.
- Keep UNKNOWN distinct from false alert, miss, no-event and successful execution. No fills/cost evidence may be inferred from candles.
- Update this document and the corresponding issue/PR on every material transition. When a task merges, record the merge SHA and acceptance evidence, move it out of ACTIVE, and promote the next unblocked task.
- Do not manufacture VMware logs, synthetic success claims, CI green status, market outcomes or current branch SHAs. If evidence cannot be refreshed, record it as unverified.
