# CONTINUE.md — canonical repository state

Last reconciled: 30 December 2026, 14:00 AEDT  
Repository: `NOMORE-M/crypto-ai-trader`  
Authority: this file on `main`, together with `AGENTS.md`. Read live refs from GitHub; never use a chat transcript or an archived snapshot as current state.

## 1. Mission — unchanged

**Identify sudden upward LONG Spot surges earlier, at better entry prices, with fewer false alerts and better prediction quality. The objective is not more signals, more indicators or more PRs.**

Keep the frozen Q_t schema, event labels, eight horizons / 28 H–τ diagnostics, first-warning-per-physical-episode rule, strict point-in-time forecast availability, target-before-stop convention, interval-censored OHLC timing and family false-alert budget (B=0.1) unique false physical episodes per complete eligible UTC day. Do not weaken UNKNOWN/NO_WARNING distinctions or actionability evidence.

#347 still admits zero exact historical ordinary-crypto Q_t rows. Therefore real-market recall, early-warning lift, calibration, EQ/lead, actionable-entry and profitability remain **NOT_EVALUABLE**. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED. Paper-only; training/live disabled; private credentials blank; TOWNS locked.

## 2. Current operating mode — PROJECT-WIDE VM QUALITY REPAIR

Owner directive effective 30 December 2026: this supersedes the earlier bounded-closeout-only restriction. W1 and W2 are released to repair the entire repository's Ruff, mypy and test failures, using the connected VMware host as the authoritative validation environment. Hosted GitHub Actions are not required.

- W1 continues on existing PR #521 / branch `w1/early-warning-actionability-scorecard-20261228`, owning the Section 3 W1 code/test lane plus full-project Ruff runner coverage. W2 continues on existing PR #519 / branch `w2/qt-evaluator-post-collection-fixes-20261228`, owning the Section 3 W2 code/test lane. The original PR topics no longer limit the defect scope; every reproducible project-quality defect within the worker's lane is in scope.
- Workers may run checks directly on the VM over the available SSH connection. If direct invocation or permissions are unavailable, they may request one exact copy-paste command from the owner with repo path, branch, pinned SHA, expected output and stop condition. Do not ask the owner to forward prompts or paste duplicate test output.
- On exact current main, establish a fresh baseline including Python/tool versions, full `ruff check .`, `mypy`, full pytest, shell regression harness, complete output and distinct failure names. Repeat the same whole-project checks on each worker's exact branch. Keep the baseline and a deduplicated owner/file/test/fix ledger in this file.
- Fix every W1-owned or W2-owned failure respectively. Never edit the other worker's source/test lane; hand over exact diagnostics in the existing PR thread and continue independent fixes. W1 must expand the runner Ruff stage to `ruff check .` and add regression coverage without weakening fail-closed behavior.
- No blanket ignores, skipped tests, widened xfails, weakened assertions or false green labels. Keep strict mypy, full test coverage and all current model/Q_t contracts.
- Continue only on the existing worker branches and PRs; sync current main by normal fetch/merge/rebase and never force-push. Do not create a new PR, branch or issue for each failure.
- #510 remains OPEN / DRAFT / PARKED by default. Only ask for an explicit lead release if the fresh failure inventory identifies a concrete #510-owned defect that blocks project quality.
- Workers retain ownership of their PR lifecycle. A worker may self-merge its own exact SHA under Section 6, including the staged `REPAIR_NO_REGRESSION` path in AGENTS Section 13 only when all its lane defects are fixed, all project checks ran, no new/unexplained failures exist, and remaining failures are explicitly owned by the other active lane. Publish the ordinary full-suite FAIL honestly to `vm-results`; never relabel it PASS. Attach the full exact-main versus exact-head diagnostic and test-failure comparison to the PR thread. The final merge must leave main fully green. No extra lead approval for an eligible exact-head merge.
- After the first staged merge, the remaining worker syncs main and re-runs the full VM baseline before finishing the residual defects. Final acceptance is all-stage green on main: repository-wide Ruff, strict mypy, full pytest and shell regressions.

No market data/backfill, model training, calibration fitting, candidate selection, threshold tuning, model promotion, testnet or live work is released. #347 remains zero admitted exact historical ordinary-crypto Q_t rows. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED. Paper-only; training/live disabled; TOWNS locked.

## 3. Existing active PRs — project-wide repair register

| Workstream | Issue / PR | Branch | Current head | Status / closeout scope |
|---|---|---|---|---|
| W1 scorecard / runner | #487 / [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521) | `w1/early-warning-actionability-scorecard-20261228` | `d75de4878d67b03819d72c35aa04fac41c3df6eb` | OPEN / DRAFT / NOT ACCEPTED. Active W1 whole-project quality repair: fresh main sync, repository-wide Ruff runner, all W1-owned Ruff/mypy/test defects, full exact-head VM suite.
| W2 Q_t evaluator | #514 / [#519](https://github.com/NOMORE-M/crypto-ai-trader/pull/519) | `w2/qt-evaluator-post-collection-fixes-20261228` | `c4c445296fbc9db1c3810335a4a372623d41bf07` | OPEN / DRAFT / NOT ACCEPTED. Active W2 whole-project quality repair: fresh main sync, all W2-owned Ruff/mypy/collection/test defects, full exact-head VM suite.
| W2 protection recovery | #507 / [#510](https://github.com/NOMORE-M/crypto-ai-trader/pull/510) | `w2/partial-entry-protection-recovery-order-20261228` | `b2b781582f35fe9b7a58f0579834d49f030ea0d0` | OPEN / DRAFT / PARKED; no work by default. Release only for a proven #510-owned defect blocking project-wide quality.

Main at project-repair directive sync: `ebbad156475609f6253221ead42e11a8e9f5663b`. Live PR heads at this reconciliation: #521 `d75de4878d67b03819d72c35aa04fac41c3df6eb`; #519 `c4c445296fbc9db1c3810335a4a372623d41bf07`; #510 `b2b781582f35fe9b7a58f0579834d49f030ea0d0`. Earlier Result 1 and Result 2 evidence is historical and cannot validate these heads. Each worker must produce a fresh exact-head VMware report including repo-wide Ruff, strict mypy, full pytest and shell-regression stages. Track normalized main-baseline versus candidate diagnostics and test-failure names; no new or unexplained failures are permitted. Final main acceptance is all checks green.
## 4. Other PR dispositions — parked register

- **#510:** partial LONG BUY protection recovery; remains OPEN / DRAFT / unmergeable and parked. Preserve its branch; no advancement during the freeze.
- **#359:** CLOSED as deferred; branch `w2/long-only-order-builder-20261225` preserved.
- **#335:** CLOSED as parked; branch `w2/c8-learning-labels-extraction-20261224` preserved.
- **#327:** CLOSED as superseded by the current main agent/coordination workflow; branch `docs/agents-research-lead-worker-assignments-20261223` preserved.

These three closures only remove stale PRs from the active review queue. No unmerged code was merged or deleted. Their branch refs are preserved as of this audit. Under the current lifecycle rule, an owning worker may reopen a closed-but-unmerged PR and restore its branch when the task is explicitly released; after a successful merge, remove the source branch remotely and locally. The PR record remains permanent history. No new PR is to be created for cleanup.

## 5. Existing issue register

- #487 and #514: existing implementation specifications, frozen with their PRs.
- #486 and #454: research-only deliverables already present on W1's branch; research is paused and they remain unvalidated.
- #495, #507, #510 and #484: parked/deferred; no queue advancement.
- #347: zero admitted exact historical ordinary-crypto Q_t rows.
- #94: OPEN / NOT ACCEPTED; data/evaluation gate remains closed.
- Live GitHub snapshot after issue housekeeping: **11 open non-PR issue records** remain (#514, #507, #495, #490, #487, #486, #484, #454, #376, #334 and #94), in addition to the three open PRs. Nineteen queued/deferred issues were closed as `not_planned` for this cycle, not marked completed. Reopen an issue only when a current task requires it and the lead releases that work.

## 6. Branch and report preservation

### Verified remote branch inventory — 30 December 2026

The branch-comparison audit baseline was main snapshot `f7454ab27ffc64a8fb5df38adc26d49a92df4c24`, taken immediately before this documentation-only ledger update. The live repository has **17 remote branches**: 1 W1, 12 W2, 2 legacy documentation refs, `main`, and `vm-results`.

| Branch | Current head at audit | Compare to audit baseline `f7454ab...` | Disposition |
|---|---|---:|---|
| `main` | Audit baseline `f7454ab27ffc64a8fb5df38adc26d49a92df4c24` | baseline | Canonical source of truth; subsequent main changes in this cleanup are documentation-only. |
| `vm-results` | `b30fab8a266888647e016ae6bd24aecb393d67b2` | report-only | Preserve both report files and history; no worker may read the other worker's report. |
| `w1/early-warning-actionability-scorecard-20261228` | `4c01e8121a238043e698bdc23310b196b291907a` | 318 ahead / 18 behind | PR #521 OPEN / DRAFT / NOT ACCEPTED / FROZEN. Unique code, tests and reports; preserve. |
| `w2/bidirectional-surge-event-observations-20261225` | `88ad8a77ec6d7faa7cb3a38039c25eb4e85c4051` | 20 ahead / 118 behind | Issue #377 is closed; no current PR is associated with this branch head. Unique source/test changes; preserve. |
| `w2/c8-learning-labels-extraction-20261224` | `06d2489000532b677e3f8c803d298bd9d4ebfc3f` | 14 ahead / 178 behind | PR #335 CLOSED as parked. Unique learning-label source/tests; preserve unmerged branch. |
| `w2/closeout-pr420-fill-side-handoff-20261226` | `778ca8b5a0c8c72505e7599f0b53e8b5c34d31c4` | 5 ahead / 97 behind | Three documentation files only; no PR is associated with this branch head. PR #420 used a different branch; preserve this ref pending owner release. |
| `w2/closeout-qt-labeler-fill-review-20261226` | `06de1b29eb96f6954032f8c7464e422ceda9a6c4` | 0 ahead / 89 behind | No unique commits: its head is already reachable from main (the shared commit is also present in PR #435's history). Stale-ref candidate only; do not delete during freeze. |
| `w2/d1-docs-status-20261225` | `34626c1afbdee9079a2424feb047ab784154c791` | 1 ahead / 159 behind | PR #349 CLOSED without merge. One unique documentation commit; preserve. |
| `w2/family-false-alert-bound-stress-20261227` | `aed3c461514ac5b0370fc2cb45dfa53a30756b97` | 17 ahead / 47 behind | Unique research/source/tests; no PR is associated with this branch head. **This is not the branch used by merged PR #502.** Preserve. |
| `w2/long-only-order-builder-20261225` | `db403aec71f791dc4a53de7ce4d9ea85daf6f9b6` | 9 ahead / 153 behind | PR #359 CLOSED as deferred. Unique source/tests; preserve unmerged branch. |
| `w2/partial-entry-protection-recovery-order-20261228` | `b2b781582f35fe9b7a58f0579834d49f030ea0d0` | 52 ahead / 39 behind | PR #510 OPEN / DRAFT / parked. Preserve; no advancement. |
| `w2/qt-evaluator-post-collection-fixes-20261228` | `5bb512482f8bb248858e8bba11a7c82076308d7a` | 172 ahead / 17 behind | PR #519 OPEN / DRAFT / NOT ACCEPTED / FROZEN. Preserve. |
| `w2/review-w1-persisted-order-identity-20261225` | `53f978aaee334178a55b16de2d2e9b2417cc4a3b` | 2 ahead / 116 behind | Two unique documentation/review files; issues #371/#382 are closed. No current PR is associated with this branch head; preserve. |
| `w2/three-way-qt-calibration-split-20261227` | `15b836f42966737dc8bb197da1cc2c845f4701f1` | 29 ahead / 51 behind | Unique calibration source/tests and research docs; no current PR is associated with this branch head; preserve. |
| `w2/trial-ledger-validation-firewall-20261228` | `53d3a6b199d45f5705660f1f64e200f09df50fc9` | 15 ahead / 42 behind | Unique trial-ledger source/tests/research data; issue #484 remains open; preserve. |
| `docs/agents-research-lead-worker-assignments-20261223` | `0d9f73f566f4a14231ad960ad7479484e058e088` | 9 ahead / 182 behind | PR #327 CLOSED as superseded. Unique changes are confined to AGENTS.md; preserve historical ref. |
| `docs/agents-surge-only-mission-20261223` | `0dcbe5ffccdb89f8415588da57770c634c5b6a7a` | 1 ahead / 185 behind | One historical AGENTS.md commit; no PR is associated with this branch. Preserve pending owner release. |

**Mapping corrections:** PR #502 was merged from `w2/false-alert-bound-stress-20261227`, which is not the current `w2/family-false-alert-bound-stress-20261227` ref. The latter has 17 unique commits and remains unmerged. Similarly, PR #420 used `w2/handoff-fill-side-reconciliation-20261226`, not the current `w2/closeout-pr420-fill-side-handoff-20261226` ref. Do not conflate branch names merely because their topics are related.

**Audit snapshot and current lifecycle rule:** all 17 remote heads above were retained at the time of this branch audit; no branch was rewritten. One branch (`w2/closeout-qt-labeler-fill-review-20261226`) was proven to have no unique commits. From now on, each worker owns cleanup of its own PR branch: after a verified merge, delete remote and local source branches and its completed worktree; a closed-but-unmerged PR/branch may be reopened/restored at the exact recorded head SHA when the task is explicitly released. Preserve unique unmerged work unless its owning task has a final retirement disposition. Never delete `main`, `vm-results` or another worker's active PR branch.

## 7. Lead closeout and cleanup sequence

1. W1 closes only #521; W2 closes only #519. Both work on existing branches only and preserve canonical main coordination files. Each worker may self-merge its own PR when the exact-head AGENTS section 6 gate passes; no lead approval step is required.
2. Require exact current-head owner validation and every applicable AGENTS section 6 condition. Never merge an untested or failing head.
3. If a PR fails the acceptance gate after its bounded closeout, the research lead records the precise blocker and closes/parks it with the final head SHA recorded. Its owning worker may reopen it and restore the source branch later only when the task is explicitly released; no validation gate is waived.
4. Revisit #510 only after #519 is decided; do not create a second active W2 task.
5. After all three PRs have final dispositions, finish issue/branch cleanup: close genuinely obsolete, duplicate, superseded or deferred issues as `not_planned`, while preserving required safety/data gates. After a PR merge is verified on main, its owning worker deletes the remote and local source branch and its completed worktree; the PR record remains as history. Delete other branches only when proven empty/duplicate or finally retired with no unique work. Closed-but-unmerged PR branches remain restorable from their recorded head SHA if the work is later released. Preserve `vm-results` and its reports.
6. Keep research, market-data access, training, calibration fitting, candidate selection, model promotion, testnet and live activity paused until separately authorised.
