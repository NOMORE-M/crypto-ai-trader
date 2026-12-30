# CONTINUE.md — canonical repository state

Last reconciled: 30 December 2026, 14:00 AEDT  
Repository: `NOMORE-M/crypto-ai-trader`  
Authority: this file on `main`, together with `AGENTS.md`. Read live refs from GitHub; never use a chat transcript or an archived snapshot as current state.

## 1. Mission — unchanged

**Identify sudden upward LONG Spot surges earlier, at better entry prices, with fewer false alerts and better prediction quality. The objective is not more signals, more indicators or more PRs.**

Keep the frozen Q_t schema, event labels, eight horizons / 28 H–τ diagnostics, first-warning-per-physical-episode rule, strict point-in-time forecast availability, target-before-stop convention, interval-censored OHLC timing and family false-alert budget (B=0.1) unique false physical episodes per complete eligible UTC day. Do not weaken UNKNOWN/NO_WARNING distinctions or actionability evidence.

#347 still admits zero exact historical ordinary-crypto Q_t rows. Therefore real-market recall, early-warning lift, calibration, EQ/lead, actionable-entry and profitability remain **NOT_EVALUABLE**. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED. Paper-only; training/live disabled; private credentials blank; TOWNS locked.

## 2. Current operating mode — BOUNDED EXISTING-PR CLOSEOUT

The owner has delegated lead decisions and authorised finishing the work already represented by the current open implementation PRs before repository cleanup. This is a narrow release, not a general research restart.

- W1 may finish only PR #521 on its current W1 branch; W2 may finish only PR #519 on its current W2 branch.
- No new PRs, branches, issues, handoffs, worktrees, features, indicators, model/label/horizon/schema changes, research or experiments.
- Workers may commit only to their named existing branch and may sync current main using normal merge/rebase without force-push. Preserve canonical main coordination instructions and the mission board.
- #510 remains OPEN / DRAFT / PARKED and untouched until #519 is decided and the research lead explicitly releases its closeout.
- Preserve unrelated branches and issues during this phase, but apply the worker-owned PR lifecycle below: reopen a worker's own closed-but-unmerged PR only while its task is explicitly released; restore a deleted head branch from the PR's exact recorded SHA; after a verified merge, delete that task's remote and local source branch and remove only its completed worktree. The GitHub PR record remains permanent history. Never delete `main`, `vm-results` or another worker's active branch.
- No repeated READ-FIRST or progress comments. The closeout instructions in the existing PR threads and this ledger are the single checkpoint.
- W1/W2 own their merges and their own PR lifecycle. When every AGENTS.md section 6 condition passes on the exact current PR head, the worker marks its PR ready and squash-merges it pinned to that tested SHA, verifies the merge on main, and deletes the source branch remotely and locally. No extra lead approval is needed. A closed-but-unmerged PR may be reopened by its owner only while the task remains explicitly released; restore a deleted head branch from the PR's recorded exact SHA and verify it before work resumes. Merged PRs cannot be reopened or deleted; their GitHub records remain as audit history. If any gate fails, head moves, PR is not mergeable, or scope/evidence is unclear, the worker does not merge and reports the exact blocker to the research lead.

All other historical queues remain PAUSED. Synthetic correctness is not market evidence; #347 still admits zero exact historical ordinary-crypto Q_t rows. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED. Paper-only; training/live disabled; TOWNS locked.
## 3. Existing PR closeout register

| Workstream | Issue / PR | Branch | Current head | Status / closeout scope |
|---|---|---|---|---|
| W1 scorecard / runner | #487 / [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521) | `w1/early-warning-actionability-scorecard-20261228` | `4c01e8121a238043e698bdc23310b196b291907a` | OPEN / DRAFT / NOT ACCEPTED. W1 closeout only: safe main sync, W1-owned focused defects, candidate runner/harness, exact Result 1 validation. |
| W2 Q_t evaluator | #514 / [#519](https://github.com/NOMORE-M/crypto-ai-trader/pull/519) | `w2/qt-evaluator-post-collection-fixes-20261228` | `5bb512482f8bb248858e8bba11a7c82076308d7a` | OPEN / DRAFT / NOT ACCEPTED. W2 closeout only: safe main sync, focused Q_t modules including label tests, W2-owned defects, exact Result 2 validation. |
| W2 protection recovery | #507 / [#510](https://github.com/NOMORE-M/crypto-ai-trader/pull/510) | `w2/partial-entry-protection-recovery-order-20261228` | `b2b781582f35fe9b7a58f0579834d49f030ea0d0` | OPEN / DRAFT / PARKED; no work until #519 receives a final disposition and the lead explicitly releases it. |

All prior validation evidence remains historical and cannot validate a later head. W1 Result 1 `20261229T170143Z-1808961` tested `8e4b471...`, not #521's current head. W2 Result 2 `20261229T170213Z-1823028` tested `fc35aa7...`, not #519's current head. Any commit, merge/rebase or changed test/code path requires fresh exact-head evidence. The branch and issue acceptance requirements remain controlling.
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
