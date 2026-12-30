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

- W1 queue, one branch at a time: active PR #521 / `w1/early-warning-actionability-scorecard-20261228`; then reopened PR #327 / `docs/agents-research-lead-worker-assignments-20261223` for careful current-main documentation reconciliation.
- W2 queue, one branch at a time: active PR #519 / `w2/qt-evaluator-post-collection-fixes-20261228`; then reopened PR #335 / `w2/c8-learning-labels-extraction-20261224`; then reopened PR #359 / `w2/long-only-order-builder-20261225`.
- The owner reopened #327/#335/#359 after the latest GitHub close events were refreshed at approximately 17:00 AEDT on 30 December; those latest close events fell inside the rolling three-hour window. The PRs are OPEN / UNMERGED; prior closure history and commit heads remain preserved. Reopening is not merge approval.
- Each sequential task must sync/rebase normally onto current main (no force-push), inspect its diff and applicability, and preserve current main instructions and frozen behavior/contracts. Never blindly merge stale branches. If content is already on main or obsolete, record evidence and retire it without restoring outdated code/docs.
- All W1/W2 project-quality defects remain in scope in their code/test lanes. W1 also owns changing the standard runner's Ruff stage to `ruff check .` and regression coverage.
- Workers may run checks directly on the VM over the available SSH connection. If direct invocation or permissions are unavailable, they may request one exact copy-paste command from the owner with repo path, branch, pinned SHA, expected output and stop condition.
- On exact current main, establish a fresh baseline including Python/tool versions, full `ruff check .`, strict `mypy`, full pytest, shell regression harness, complete output and distinct failure names. Repeat the same whole-project checks on each worker's exact branch. Keep a deduplicated owner/file/test/fix ledger in this file.
- Fix every W1-owned or W2-owned failure respectively. Never edit the other worker's source/test lane; hand over exact diagnostics in the existing PR thread and continue independent fixes.
- No blanket ignores, skipped tests, widened xfails, weakened assertions or false green labels. Keep strict mypy, full test coverage and all current model/Q_t contracts.
- No new PRs, branches or issues are needed for individual failures. #510 remains OPEN / DRAFT / PARKED by default; seek explicit lead release only if the failure inventory identifies a concrete #510-owned project-blocking defect.
- Workers retain ownership of their PR lifecycle. They may self-merge their own exact SHA only under AGENTS Sections 6/13 with honest VM reporting and no unexplained/new failures. Staged `REPAIR_NO_REGRESSION` is not a green claim. Final main must be fully green.
- No market data/backfill, model training, calibration fitting, candidate selection, threshold tuning, model promotion, testnet or live work is released. #347 remains zero admitted exact historical ordinary-crypto Q_t rows. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED. Paper-only; training/live disabled; TOWNS locked.

## 3. Existing active and reopened PRs — project-wide repair register

| Workstream | Issue / PR | Branch | Current head | Status / owner sequence |
|---|---|---|---|---|
| W1 scorecard / whole-project runner | #487 / [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521) | `w1/early-warning-actionability-scorecard-20261228` | `d75de4878d67b03819d72c35aa04fac41c3df6eb` | OPEN / DRAFT / ACTIVE W1 first. Full W1-lane quality defects and repository-wide Ruff runner coverage. |
| W1 documentation reconciliation | [#327](https://github.com/NOMORE-M/crypto-ai-trader/pull/327) | `docs/agents-research-lead-worker-assignments-20261223` | `0d9f73f566f4a14231ad960ad7479484e058e088` | REOPENED / OPEN / UNMERGED. W1 next after #521. Reconcile only still-needed documentation against current main; preserve current AGENTS policy. |
| W2 Q_t evaluator | #514 / [#519](https://github.com/NOMORE-M/crypto-ai-trader/pull/519) | `w2/qt-evaluator-post-collection-fixes-20261228` | `c4c445296fbc9db1c3810335a4a372623d41bf07` | OPEN / DRAFT / ACTIVE W2 first. Full W2-lane quality defects. |
| W2 historical label extraction | [#335](https://github.com/NOMORE-M/crypto-ai-trader/pull/335) | `w2/c8-learning-labels-extraction-20261224` | `06d2489000532b677e3f8c803d298bd9d4ebfc3f` | REOPENED / OPEN / UNMERGED. W2 next after #519. Behavior-preserving extraction; preserve label semantics and legacy imports. |
| W2 LONG-only order construction | #345 / [#359](https://github.com/NOMORE-M/crypto-ai-trader/pull/359) | `w2/long-only-order-builder-20261225` | `db403aec71f791dc4a53de7ce4d9ea85daf6f9b6` | REOPENED / OPEN / UNMERGED. W2 after #335. Preserve legacy historical SHORT reads/labels; remove only order construction paths that violate LONG-only. |
| W2 protection recovery | #507 / [#510](https://github.com/NOMORE-M/crypto-ai-trader/pull/510) | `w2/partial-entry-protection-recovery-order-20261228` | `b2b781582f35fe9b7a58f0579834d49f030ea0d0` | OPEN / DRAFT / PARKED by default. Release only for a proven #510-owned project-blocking defect. |

Main at latest register reconciliation: `444066c66a3e7ffa6ba632ac1781f9a98d6a6f7c`. Earlier Result 1/Result 2 and all pre-reopen reports are historical; they cannot validate current heads. Every worker must produce fresh exact-head VMware evidence with repo-wide Ruff, strict mypy, full pytest and shell-regression stages. Track exact baseline/candidate diagnostics and test-failure names; no new or unexplained failures are permitted. Final main acceptance is all required checks green.

## 4. Reopened PRs — owner release and preservation

- **#327** reopened 30 December 2026; W1 queue position 2 after #521. Documentation-only branch is stale/diverged. Rebase normally, inspect every hunk, and retain current main's canonical worker assignments, project-wide quality-repair directive, merge policy and safety boundaries. Do not blindly merge historical AGENTS.md text.
- **#335** reopened 30 December 2026; W2 queue position 2 after #519. Inspect the existing label-extraction diff after syncing to current main. Keep behavior, persisted semantics, legacy imports and Q_t contracts unchanged unless separately authorised.
- **#359** reopened 30 December 2026; W2 queue position 3 after #335. Inspect the LONG-only order-construction cleanup after syncing to current main. Keep historical SHORT enum/record/SQLite readers backward-compatible; no SHORT strategy or forecast is authorized.
- The latest GitHub close events for these PRs were 06:00:35Z, 06:00:37Z and 06:00:40Z on 30 December (approximately 17:00 AEDT), generated during the rollback after the owner's time-window clarification. Those latest close events were inside the rolling three-hour window, so the owner reopened the PRs. The original earlier closure timing remains recorded in comments; preserve all commit history.
- Reopening is not merge approval. Each worker must sync/rebase to current main and validate the exact head before merging.
- **#510:** OPEN / DRAFT / PARKED by default; not in the automatic queue.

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

1. W1 works #521 then #327 sequentially. W2 works #519 then #335 then #359 sequentially. Each worker uses one active branch at a time and may self-merge only when AGENTS Sections 6/13 exact-head requirements pass.
2. Every task begins with safe current-main sync and a fresh VMware baseline. Run repository-wide Ruff, strict mypy, full pytest and shell regression checks; fix all reproducible defects in the task owner's lane. Preserve exact logs and failure comparisons.
3. Reopened branches may be stale/diverged. Rebase normally, never force-push; preserve canonical current main docs and inspect the diff before coding. If a PR's work is obsolete or fully represented in main, record proof and retire it without reintroducing stale behavior.
4. #510 stays parked unless the failure inventory identifies a concrete project-blocking defect from its lane and the lead explicitly releases it.
5. After all released PRs reach final disposition, finish issue/branch cleanup. Preserve unique work and safety/data gates. After a verified merge, the owning worker deletes its source branch locally/remotely and removes its completed worktree; the PR record remains permanent history. Preserve `vm-results` and all evidence.
6. Keep market-data access, training, calibration fitting, candidate selection, model promotion, testnet and live activity paused until separately authorised. Final repository acceptance is fully green VM checks on main.

