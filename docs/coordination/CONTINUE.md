# CONTINUE.md — canonical repository state

Last reconciled: 30 December 2026, 14:00 AEDT  
Repository: `NOMORE-M/crypto-ai-trader`  
Authority: this file on `main`, together with `AGENTS.md`. Read live refs from GitHub; never use a chat transcript or an archived snapshot as current state.

## 1. Mission — unchanged

**Identify sudden upward LONG Spot surges earlier, at better entry prices, with fewer false alerts and better prediction quality. The objective is not more signals, more indicators or more PRs.**

Keep the frozen Q_t schema, event labels, eight horizons / 28 H–τ diagnostics, first-warning-per-physical-episode rule, strict point-in-time forecast availability, target-before-stop convention, interval-censored OHLC timing and family false-alert budget (B=0.1) unique false physical episodes per complete eligible UTC day. Do not weaken UNKNOWN/NO_WARNING distinctions or actionability evidence.

#347 still admits zero exact historical ordinary-crypto Q_t rows. Therefore real-market recall, early-warning lift, calibration, EQ/lead, actionable-entry and profitability remain **NOT_EVALUABLE**. #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED. Paper-only; training/live disabled; private credentials blank; TOWNS locked.

## 2. Current operating mode — CLEANUP FREEZE

The owner has paused research, implementation and task progression because GitHub became cluttered with repeated work orders, status snapshots and PR activity.

- **No new PRs.** No new branches, issues, handoffs, worker tasks, features, indicators, model work, experiments or research.
- W1 and W2 stop committing and preserve their current branches and PRs in place.
- Workers must not rebase, merge, force-push, close or delete existing PRs or branches. The research lead may close only a PR verified as parked/superseded, after posting a disposition comment; its unmerged branch must remain preserved. No active PR is to be closed and no branch deletion is authorised.
- Do not create repeated READ-FIRST or status comments. No automatic queue advancement. The prior instruction to create one PR per cleanup item is retired.
- The research lead is consolidating canonical docs and GitHub status directly on main. Historical coordination content is archived before replacement.
- Resume worker activity only after explicit owner approval and a recorded release in `AGENTS.md` and this file.

This freeze supersedes all historical numbered work queues and old comments that instructed workers to continue implementation.

## 3. Active PR register — preserve, do not advance

| Workstream | Issue / PR | Branch | Current PR head | Latest owner report | Current disposition |
|---|---|---|---|---|---|
| W1 scorecard / paired lead envelope | #487 / [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521) | `w1/early-warning-actionability-scorecard-20261228` | `4c01e8121a238043e698bdc23310b196b291907a` (base `3de94755...`; compare to audit baseline `f7454ab...`: 318 ahead / 18 behind) | Result 1 `20261229T170143Z-1808961`, tested `8e4b471ff2d7034d3d3c0012d93be346acac149d` | OPEN / DRAFT / NOT ACCEPTED / FROZEN |
| W2 Q_t evaluator | #514 / [#519](https://github.com/NOMORE-M/crypto-ai-trader/pull/519) | `w2/qt-evaluator-post-collection-fixes-20261228` | `5bb512482f8bb248858e8bba11a7c82076308d7a` (base `ef345ed7...`; latest commit is documentation-only main sync; compare to audit baseline `f7454ab...`: 172 ahead / 17 behind) | Result 2 `20261229T170213Z-1823028`, tested `fc35aa77778c0347c009d92de4bd750593b234de` | OPEN / DRAFT / NOT ACCEPTED / FROZEN |

Fresh read-only comparisons were taken against main snapshot `f7454ab27ffc64a8fb5df38adc26d49a92df4c24` immediately before this ledger-only documentation update. W1 was 318 ahead / 18 behind; W2 was 172 ahead / 17 behind on that fixed audit baseline. The counts below are tied to that snapshot, not a claim that worker branches were re-compared after documentation-only main updates. Both worker branches remain diverged; **do not sync them during the freeze**. W1 remains based on `3de94755...`; W2 most recently merged main `ef345ed7...`. W2's `5bb51248...` merge commit is the last ref movement and is explicitly preserved.

### W1 evidence boundary

Result 1 `1808961` passed prechecks and ran W1 at exact tested SHA `8e4b471...`. Threshold 42/42, quote-pilot 19/19, fail-closed runner and same-run baseline (53 existing failures / 0 new) passed. The new scorecard stages failed: Ruff FAIL, mypy FAIL (two Optional-datetime comparison errors), pytest 86/87 (paired minimum-lead NO_WARNING test). Repository Ruff (15), mypy (34) and full pytest (1,174 collected / 1,145 passed / 28 failed / 1 skipped) remain FAIL.

PR #521 now identifies `a242bdba...` as the later executable/test head and `4c01e812...` as the current docs/status head. Those later changes have no new owner-VM validation. Do not represent Result 1 as validating them.

### W2 evidence boundary

Result 2 `1823028` tested exact W2 code SHA `fc35aa7...`. W2 scoped Ruff passed; four focused modules passed 170/170; same-run baseline (21 existing failures / 0 new) passed. Normal five-root scoped mypy remains FAIL with four diagnostics classified OTHER_WORKER=4, W2=0, SHARED=0, UNKNOWN=0. Repository Ruff (18), mypy (31) and full pytest (1,181 collected / 1,127 passed / 53 failed / 1 skipped) remain FAIL.

Current W2 PR head `5bb51248...` is a documentation-only merge of the previous continuation ledger after the tested code SHA. The three added `tests/test_q_t_labels.py` properties were included in full-suite collection, but Result 2 did not separately report that module or their individual outcomes. Do not claim a dedicated focused-label gate passed. Handoff H-W2-to-W1-029 is preserved.

## 4. Other PR dispositions — parked register

- **#510:** partial LONG BUY protection recovery; remains OPEN / DRAFT / unmergeable and parked. Preserve its branch; no advancement during the freeze.
- **#359:** CLOSED as deferred; branch `w2/long-only-order-builder-20261225` preserved.
- **#335:** CLOSED as parked; branch `w2/c8-learning-labels-extraction-20261224` preserved.
- **#327:** CLOSED as superseded by the current main agent/coordination workflow; branch `docs/agents-research-lead-worker-assignments-20261223` preserved.

These three closures only remove stale PRs from the active review queue. No unmerged code was merged or deleted. No branch deletion is authorised. No new PR is to be created for cleanup.

## 5. Existing issue register

- #487 and #514: existing implementation specifications, frozen with their PRs.
- #486 and #454: research-only deliverables already present on W1's branch; research is paused and they remain unvalidated.
- #495, #507, #510 and #484: parked/deferred; no queue advancement.
- #347: zero admitted exact historical ordinary-crypto Q_t rows.
- #94: OPEN / NOT ACCEPTED; data/evaluation gate remains closed.
- Live GitHub snapshot: 30 open non-PR issue records remain (#522, #517, #516, #515, #514, #511, #507, #505, #495, #490, #487, #486, #484, #481, #478, #477, #476, #472, #470, #467, #465, #464, #462, #455, #454, #380, #376, #345, #334 and #94), in addition to the three open PRs. They are frozen historical/parked records, not an active queue; existing assignees and labels do not override the freeze. Do not mass-close or reassign them during cleanup.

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

**Preservation rule:** all remote heads above are retained. No branch was deleted, renamed, force-pushed, rebased or synchronized. One branch (`w2/closeout-qt-labeler-fill-review-20261226`) is proven to have no unique commits, but even that stale ref remains untouched because branch deletion is not authorised during the freeze. All other non-main work branches contain unique commits and must be preserved.

## 7. Cleanup sequence — research lead only

1. Keep the current worker and research freeze in place.
2. Keep `AGENTS.md`, this ledger, README and mission board #334 aligned; this is a documentation-only reconciliation.
3. Open-PR audit is complete: #521, #519 and #510 remain OPEN / DRAFT / frozen; the only stale parked/superseded PRs closed in this pass are #327, #335 and #359. No open PR remains eligible for closure without a new verified disposition.
4. Open-issue audit is complete: 30 non-PR issues remain open as frozen records. Do not mass-close, reassign or reactivate them. They are not an automatic work queue.
5. Branch audit is complete: all 17 refs are mapped above. No branch deletion is authorised during this freeze, including the one ref with zero unique commits. Preserve every unique unmerged commit and the `vm-results` report history.
6. Do not merge, synchronize, rebase, force-push, rename, delete, or add commits to worker branches. Do not create PRs or advance implementation.
7. Resume worker or research activity only after the owner explicitly authorises it and the release is recorded in both `AGENTS.md` and this file.

The old continuation snapshots are preserved at [`docs/archive/CONTINUE_HISTORY_20261230.md`](../archive/CONTINUE_HISTORY_20261230.md). That archive is historical only and never overrides this file.
