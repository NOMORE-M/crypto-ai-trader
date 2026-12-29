# CONTINUE.md — canonical repository state

Last reconciled: 30 December 2026, 09:08 AEDT  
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
| W1 scorecard / paired lead envelope | #487 / [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521) | `w1/early-warning-actionability-scorecard-20261228` | `4c01e8121a238043e698bdc23310b196b291907a` (base `3de94755...`; last compare: 318 ahead / 10 behind main `01f511a...`) | Result 1 `20261229T170143Z-1808961`, tested `8e4b471ff2d7034d3d3c0012d93be346acac149d` | OPEN / DRAFT / NOT ACCEPTED / FROZEN |
| W2 Q_t evaluator | #514 / [#519](https://github.com/NOMORE-M/crypto-ai-trader/pull/519) | `w2/qt-evaluator-post-collection-fixes-20261228` | `5bb512482f8bb248858e8bba11a7c82076308d7a` (base `ef345ed7...`; latest commit is documentation-only main sync; last compare: 172 ahead / 9 behind main `01f511a...`) | Result 2 `20261229T170213Z-1823028`, tested `fc35aa77778c0347c009d92de4bd750593b234de` | OPEN / DRAFT / NOT ACCEPTED / FROZEN |

The last branch comparison before this ledger edit used main `01f511aec8b72e0eb66042d35aef0f8527ae027f`: W1 was 318 ahead / 10 behind; W2 was 172 ahead / 9 behind; both PRs reported mergeable=false. W1 remains based on `3de94755...`; W2 most recently merged main `ef345ed7...`. The newer main commits are coordination/archive/readme changes only. Both worker branches are behind main; **do not sync them during the freeze**. W2's `5bb51248...` merge commit is the last ref movement and is explicitly preserved.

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
- Other open issues are not automatically active. Their status must be reviewed before any future assignment.

## 6. Branch and report preservation

### Remote branch inventory — read-only snapshot

W1 has one branch:
- `w1/early-warning-actionability-scorecard-20261228` — PR #521 OPEN / DRAFT / frozen.

W2 has twelve branches:
- `w2/qt-evaluator-post-collection-fixes-20261228` — PR #519 OPEN / DRAFT / frozen.
- `w2/partial-entry-protection-recovery-order-20261228` — PR #510 OPEN / DRAFT / parked.
- `w2/long-only-order-builder-20261225` — PR #359 CLOSED as deferred; branch preserved.
- `w2/c8-learning-labels-extraction-20261224` — PR #335 CLOSED as parked; branch preserved.
- `w2/family-false-alert-bound-stress-20261227` — PR #502 MERGED; remote branch still exists.
- `w2/bidirectional-surge-event-observations-20261225` — branch/PR disposition not yet mapped.
- `w2/closeout-pr420-fill-side-handoff-20261226` — branch/PR disposition not yet mapped.
- `w2/closeout-qt-labeler-fill-review-20261226` — branch/PR disposition not yet mapped.
- `w2/d1-docs-status-20261225` — branch/PR disposition not yet mapped.
- `w2/review-w1-persisted-order-identity-20261225` — branch/PR disposition not yet mapped.
- `w2/three-way-qt-calibration-split-20261227` — branch/PR disposition not yet mapped.
- `w2/trial-ledger-validation-firewall-20261228` — branch/PR disposition not yet mapped.

The six branches whose PR/merge disposition is not fully mapped must be audited before any deletion. The merged #502 branch should also be checked against the exact merge commit before pruning. **No branch deletion is authorised by this ledger.** Preserve all unmerged code and commit history.

`vm-results` is report-only and contains exactly `VM Result 1.txt` and `VM Result 2.txt`. Keep both histories and digests; workers must only read their own report.

## 7. Cleanup sequence — research lead only

1. Keep the current worker freeze in place.
2. Reconcile this ledger, `AGENTS.md`, README status and mission board #334 so there is one current checkpoint and no contradictory queues.
3. Replace stale PR-body summaries with concise current status while preserving the detailed technical acceptance specifications in #487 and #514.
4. Inventory all open PRs, open issues and remote branches; distinguish active, parked, merged, superseded and unowned refs.
5. Only after the inventory is verified, decide which stale PRs/issues can be closed and which merged branches can be deleted. Do not delete unmerged work.
6. Do not resume implementation or create PRs unless the owner explicitly authorises it.

The old continuation snapshots are preserved at [`docs/archive/CONTINUE_HISTORY_20261230.md`](../archive/CONTINUE_HISTORY_20261230.md). That archive is historical only and never overrides this file.
