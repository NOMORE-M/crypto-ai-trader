# CONTINUE.md — canonical repository state

Last reconciled: 30 December 2026, 14:00 AEDT  
Repository: `NOMORE-M/crypto-ai-trader`  
Authority: this file on `main`, together with `AGENTS.md`. Read live refs from GitHub; never use a chat transcript or an archived snapshot as current state.

## 1. Mission — unchanged

**Identify sudden upward LONG Spot surges earlier, at better entry prices, with fewer false alerts and better prediction quality. The objective is not more signals, more indicators or more PRs.**

Keep the frozen Q_t schema, event labels, eight horizons / 28 H–τ diagnostics, first-warning-per-physical-episode rule, strict point-in-time forecast availability, target-before-stop convention, interval-censored OHLC timing and family false-alert budget (B=0.1) unique false physical episodes per complete eligible UTC day. Do not weaken UNKNOWN/NO_WARNING distinctions or actionability evidence.

#347 still admits zero exact historical ordinary-crypto Q_t rows. Therefore real-market recall, early-warning lift, calibration, EQ/lead, actionable-entry and profitability remain **NOT_EVALUABLE**. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED. Paper-only; training/live disabled; private credentials blank; TOWNS locked.

## 2. Current operating mode — PROJECT-WIDE VM QUALITY REPAIR

Owner directive effective 30 December 2026: W1 and W2 are released to repair the entire repository's Ruff, mypy and test failures, using the connected VMware host as the authoritative validation environment. Hosted GitHub Actions are not required.

- W1 continues on existing PR #521 / branch `w1/early-warning-actionability-scorecard-20261228`, owning the Section 3 W1 lane and full-project Ruff runner coverage.
- W2 continues on existing PR #519 / branch `w2/qt-evaluator-post-collection-fixes-20261228`, owning the Section 3 W2 lane.
- Workers may run checks directly on the VM over the available SSH connection. If direct invocation or permissions are unavailable, they may request one exact copy-paste command from the owner with repo path, branch, pinned SHA, expected output and stop condition.
- Establish a fresh exact-main baseline with Python/tool versions, `ruff check .`, strict `mypy`, full pytest and shell regression output/failure names. Repeat on each worker's exact branch. Maintain a deduplicated owner/file/test/fix ledger.
- Fix every reproducible defect in the appropriate worker lane. W1 must expand the runner Ruff stage to `ruff check .` with fail-closed regression coverage. Do not edit the other worker's source/test lane.
- No blanket ignores, skipped tests, widened xfails, weakened assertions or false green labels. Preserve all surge/Q_t contracts.
- Continue only on existing branches/PRs; normal sync/rebase, no force-push. Do not create new PRs/issues for individual failures.
- #510 remains OPEN / DRAFT / PARKED by default; seek explicit release only if a concrete #510-owned project-blocking defect is proven.
- PRs #327, #335 and #359 were originally closed at approximately 08:54 AEDT on 30 December, outside the rolling three-hour cutoff (14:00 AEDT at review time). They remain CLOSED / UNMERGED and are not released by the current instruction. Preserve their branches/history. Do not reopen a PR merely because it was closed on the same calendar day.
- Workers own their PR lifecycle and may self-merge only under AGENTS Sections 6/13 with honest exact-head VMware evidence and no unexplained/new failures. Final main must be fully green.
- No market data/backfill, model training, calibration fitting, candidate selection, threshold tuning, model promotion, testnet or live work is released. #347 remains zero admitted exact historical ordinary-crypto Q_t rows. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED. Paper-only; training/live disabled; TOWNS locked.

## 3. Existing active PRs — project-wide repair register

| Workstream | Issue / PR | Branch | Current head | Status / acceptance |
|---|---|---|---|---|
| W1 scorecard / whole-project runner | #487 / [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521) | `w1/early-warning-actionability-scorecard-20261228` | `d75de4878d67b03819d72c35aa04fac41c3df6eb` | OPEN / DRAFT / ACTIVE. Full W1-lane quality defects and repository-wide Ruff runner coverage. |
| W2 Q_t evaluator | #514 / [#519](https://github.com/NOMORE-M/crypto-ai-trader/pull/519) | `w2/qt-evaluator-post-collection-fixes-20261228` | `c4c445296fbc9db1c3810335a4a372623d41bf07` | OPEN / DRAFT / ACTIVE. Full W2-lane quality defects. |
| W2 protection recovery | #507 / [#510](https://github.com/NOMORE-M/crypto-ai-trader/pull/510) | `w2/partial-entry-protection-recovery-order-20261228` | `b2b781582f35fe9b7a58f0579834d49f030ea0d0` | OPEN / DRAFT / PARKED by default. Release only for a proven #510-owned project-blocking defect. |

Closed-unmerged PRs #327, #335 and #359 are outside the rolling three-hour cutoff at the time of review; preserve their branches and do not include them in the active queue. All prior Result 1/Result 2 and pre-closeout reports are historical. Workers need fresh exact-head VMware evidence with repo-wide Ruff, strict mypy, full pytest and shell-regression stages. Final main acceptance is all required checks green.

## 4. Other PR dispositions — preserve closed-unmerged history

- **#327:** CLOSED / UNMERGED; original closure approximately 08:54 AEDT on 30 December 2026, outside the three-hour reopening cutoff used for this review. Preserve branch `docs/agents-research-lead-worker-assignments-20261223`; not released.
- **#335:** CLOSED / UNMERGED; original closure approximately 08:54 AEDT on 30 December 2026, outside the cutoff. Preserve branch `w2/c8-learning-labels-extraction-20261224`; not released.
- **#359:** CLOSED / UNMERGED; original closure approximately 08:54 AEDT on 30 December 2026, outside the cutoff. Preserve branch `w2/long-only-order-builder-20261225`; not released.
- These PRs were briefly reopened during the initial broader interpretation, then restored to closed after the user clarified the rolling three-hour condition. The restoration comments record the reason. Do not interpret the brief reopening as a continuing task release.
- **#510:** OPEN / DRAFT / PARKED by default.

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

## 7. Project-wide repair and repository cleanup sequence

1. W1 works #521; W2 works #519. Each uses one active branch and may self-merge only when AGENTS Sections 6/13 exact-head requirements pass.
2. Each task begins with safe current-main sync and a fresh VMware baseline. Run repo-wide Ruff, strict mypy, full pytest and shell regressions; fix every reproducible defect in the task owner's lane.
3. Closed-unmerged PRs #327/#335/#359 are not in the current three-hour reopening window and remain closed. Reopen other closed-unmerged PRs only when their original closure is within the current rolling three-hour window and their work is relevant to project repair, or when separately released by the owner. Preserve their branches.
4. #510 stays parked unless the failure inventory identifies a concrete project-blocking defect from its lane and the lead explicitly releases it.
5. After released work reaches final disposition, finish issue/branch cleanup. Preserve unique work and safety/data gates. After a verified merge, the owning worker deletes its source branch and completed worktree; preserve PR records, `vm-results` and all evidence.
6. Keep market-data access, training, calibration fitting, candidate selection, model promotion, testnet and live activity paused until separately authorised. Final repository acceptance is fully green VM checks on main.

