# Global AI Work Queue

There is exactly **one implementation worker**. All implementation tasks below are completed sequentially by `worker-1`; W1/W2 are legacy branch prefixes, not separate workers. Former `worker-2` is RETIRED.

## Active now

| Role | Active task | Branch | PR | State |
|---|---|---|---|---|
| Sole implementation worker | No active task | — | — | STANDBY — SEQALERT-454-SYNTHETIC is DONE; no unblocked successor is released. |
| Research lead | No active task | `ai/team` | — | STANDBY — AI-TEAM-008 queue reconciliation DONE; next worker release remains blocked by the documented data and governance gates. |
| Reviewer | Optional, read-only review only when assigned | `ai/member/reviewer` | — | STANDBY |
| Owner | Product direction, priority and material risk authorisation | Human role | — | AVAILABLE |

## Sole worker's sequential queue

| Order | Task | Branch | PR / issue | Activation condition |
|---:|---|---|---|---|
| 1 | Finish scorecard and project-wide quality repair; exact-head VM evidence | `w1/early-warning-actionability-scorecard-20261228` | #521 / #487 | DONE — squash-merged as `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`; post-merge VMware run `20261231T053554Z-69760` passed all stages and all branches; W1 report published |
| 2 | Take over Q_t evaluator/collection fixes and remaining quality defects; reconcile against current main | `w2/qt-evaluator-post-collection-fixes-20261228` | #519 / #514 | DONE — exact head `95523b85006332a1325cbaa9467198d59f434176` passed owner VMware run `20261231T145255Z-19798` against main `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`; 42 dedicated Q_t label tests passed; all stages PASS / zero failures; squash-merged as `37772ed0b24a2d8ea78f7980600ffea86f890c25`; #514 closed/completed |
| 3 | Close out merged #502 statistical-grid evidence; retain exact one-run replay and transparent duplicate-configuration accounting | No implementation branch; read-only evidence task | #495 | DONE — four-file replay ZIP attached to GitHub issue in comment [8269987350](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8269987350); archive independently inspected; issue closed/completed in comment [8270006390](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8270006390) |
| 4 | Resume partial-LONG-BUY protection recovery; preserve durable intent, exact inventory, fail-closed UNKNOWN and trusted reduce-only SELL invariants | `w2/partial-entry-protection-recovery-order-20261228` | #510 / #507 | DONE — exact tested head `c6e16e1a95848f819ef814f7378265bed8661491`; VMware exact-head result `ALL_STAGES=PASS`, zero failures, exact main also PASS; 178 application tests and changed-path Ruff/mypy/shell checks passed; report published at `vm-results` commit `45184fb8f458d8eb721099e4085b30ad88625823`; squash-merged as `0088487cfcdcaee71b01c0b1089320bca5119ab3`; #507 closed/completed |
| 5 | Complete immutable trial ledger and validation firewall; record every hypothesis including failed/null/synthetic-only trials; only completed paired eligible candidates may use selection partition | `w2/trial-ledger-validation-firewall-20261228` | #484 | DONE — candidate `b8de3d752754804fcbec2bb94548709d8afe1f94` and baseline `0088487cfcdcaee71b01c0b1089320bca5119ab3` both had owner VMware `ALL_STAGES=PASS`, zero failures / `ALL_BRANCHES=PASS`; run `20270101T041808Z-44218`, report published at `vm-results` commit `aaa2297cb003a7631ba623d5e4b448bb138d543f`; squash-merged as `718e9433f548bb95ea9fdd4af86cba703e411b26`; remote task branch deleted |
| 6 | Review old agent/workflow documentation; retire #327 if fully superseded by current canonical instructions | `docs/agents-research-lead-worker-assignments-20261223` | #327 | RETIRED / SUPERSEDED — current main `AGENTS.md` §§0–17 and `ai/team` control plane are canonical; old Section 19 two-worker/queue model is stale. PR closed unmerged on 1 Jan 2027 by research-lead comment `8273024035`; source branch and history preserved. Section 18 signal-to-fill material was not merged and would require a separate product-contract task if needed |
| 7 | Implement #487 Stage 2: bind scorecard selection provenance to the immutable #484 trial ledger and six frozen split manifests; no market selection | `worker/qt-scorecard-ledger-stage2` | #487 / PR #524 | DONE — PR #524 squash-merged at `63bc07f8d3bc6bfc751b187ee77241b8a910c852`, issue #487 closed/completed; exact-current-head VMware run `20270101T052922Z-60801` passed main and candidate (`ALL_STAGES=PASS`, zero failures, `ALL_BRANCHES=PASS`); candidate-report omission remains documented and is the bounded follow-up in #525 |
| 8 | VM-RESULTS-WORKER-BRANCH — add `worker/*` branch evidence to the owner-run report publisher with fail-closed regression coverage | `worker/vm-results-worker-branch-reporting` | #525 / PR #526 | DONE — PR #526 squash-merged at `d3f1f2869b6745b0e03d58169a2dca7a586b49f8`; issue #525 CLOSED / COMPLETED; exact-head owner VMware run `20270101T062537Z-69696` passed both main and candidate (1,242 pytest passed / 1 skipped each, `ALL_STAGES=PASS`, zero failures, `ALL_BRANCHES=PASS`); published report commit `efbd20fd70477e16fcca433c3797f8fb2c0a65d6` includes worker branch evidence; W2 report blob unchanged; task branch deleted |
| 9 | Remove residual SHORT order construction from the LONG-only Spot app; preserve legacy SHORT records and readers | `w2/long-only-order-builder-20261225` | #359 / #345 | DONE — PR #359 merged as `118e5d1da8040a738d871269697becbf2666c73c`, pinned to owner-VM-tested candidate `e0ff2518725a91230ab77d4970cd70100075fd02`; run `20270101T145746Z-85225`: both refs ALL_STAGES=PASS, zero failures, ALL_BRANCHES=PASS; candidate 1,244 passed / 1 skipped; #345 completed; source branch deleted |
| 10 | Behavior-preserving extraction of historical outcome labels into `learning_labels.py`; preserve legacy imports and persisted semantics | `w2/c8-learning-labels-extraction-20261224` | #335 | DONE — exact tested candidate `b2d6443e6e171a49f30385e3fe0718f55cc5dc4a`, baseline main `118e5d1da8040a738d871269697becbf2666c73c`; owner VMware run `20270102T035909Z-116725`: both refs `ALL_STAGES=PASS`, zero stage failures, `ALL_BRANCHES=PASS`; PR squash-merged as `aff95a108ad910ef51e442644c6e594ff05356c7`; issue closed; task branch deleted |
| 11 | SEQALERT-454-SYNTHETIC — deterministic synthetic falsification of frozen single-bar first-crossing vs predeclared two-of-three persistence; no production detector or policy winner | `worker/seq-alert-persistence-synthetic-20270102` | #527 MERGED / #454 | DONE — exact tested candidate `f356b05f8110d089bbd3f872436c623e1b441157`; owner VMware run `20270102T055051Z-137560` passed; 1,266 passed / 1 skipped; ALL_STAGES=PASS, zero failures, ALL_BRANCHES=PASS, PIN_VERIFICATION=PASS; PR #527 squash-merged at `35687222e1e31d6389fee62b2b158a24062b6de5`; main verified at merge and task branch deleted. No detector/policy winner selected. |

## Post-#521 linked-issue reconciliation

PR #521 is merged and its exact tested candidate plus post-merge main both passed VMware validation. That does **not** automatically close every issue mentioned in the PR.

| Issue | Current disposition | Follow-up rule |
|---|---|---|
| #487 | Stage 1 and Stage 2 scorecard/actionability deliverables are DONE / MERGED in #521 and #524; issue closed/completed | The historical #524 owner VMware run passed, but its W1 report omitted the candidate `worker/*` block. Follow-up #525 fixes the publisher for future runs; do not rewrite historical report evidence |
| #486 | Synthetic formula contract, tests and cited research note are delivered on main; no market comparison or feature selection was performed. Empirical value remains NOT_EVALUABLE. | Keep open only for a future separately preregistered ablation after exact cohort admission, #94 data-readiness acceptance and explicit authorization; no current worker release. |
| #454 | Design packet is delivered in #521 and the separate synthetic falsification slice is DONE in PR #527; no detector or policy winner was selected. | Keep open for a separately authorized future empirical/implementation stage only after #94/#347 gates; synthetic rates do not establish real-world B=0.1 control. No current worker release. |

These are issue-level follow-ups, not permission to create duplicate PRs. Attach any future implementation to the existing cohesive PR only if that PR is still open and the scope remains within its acceptance boundary; #521 is merged, so any genuinely new code deliverable requires its own task/PR and queue entry.

## Deferred / parked

| Task | Branch | PR / issue | Rule |
|---|---|---|---|
| #376 TOWNS evidence-runner authorization trust root | — | #376 | GOVERNANCE HOLD — source hard-lock and offline code/test handoff are complete. No approved trust root/issuer, rotation/revocation process, authoritative attestation location or atomic one-shot nonce authority exists. Owner governance decision required; no worker implementation task. |
## PR and issue grouping — prevent orphan follow-ups

A GitHub issue tracks a requirement; a PR delivers a cohesive change. They are not one-to-one. Do not create another PR simply because a related issue number becomes active.

- Before opening a PR, inspect existing open PRs/issues and identify the canonical parent/workstream issue.
- If an existing PR is still open and the follow-on scope belongs to the same deliverable and acceptance boundary, add the work, tests and documentation to that same branch/PR. Reference all satisfied issues in its body; use closing keywords only for issues fully completed by that PR.
- Do not create a second PR for a small related follow-up, duplicated diff or administrative link to the first PR.
- A separate PR is allowed when the earlier PR is already merged, or the new work has a materially separate acceptance, risk/release boundary, or needs independent rollback/review. Link it to the canonical parent/workstream issue and the relevant child issue(s), not only to the prior PR.
- Every follow-up PR must appear in this queue with an owner, order, branch, linked issue(s), and activation condition. No related open PR may sit outside the queue.
- Before merging or advancing, reconcile the PR's linked issues/checklists with the canonical issue and this queue. Mark only completed issues closed; preserve remaining items as open queued work.
- Do not merge an open PR while known same-deliverable acceptance work remains unfinished unless the exclusion and follow-up are explicitly recorded.

## Post-queue repository organisation — DEFERRED

After all currently active, queued, deferred and parked implementation tasks have reached DONE or have been explicitly retired, perform a repository-structure pass. Until then, do not move existing files or change paths solely for organisation.

The deferred pass will:
1. Inventory the three Python areas: `src/crypto_trader/` (application functionality), `tests/` (proof/regression coverage), and `scripts/` (automation, validation, reporting and maintenance).
2. Add `scripts/README.md` and `tests/README.md` describing ownership, naming, placement and invocation conventions.
3. Introduce subdirectories only where useful and safe; preserve existing command paths or provide compatibility wrappers when paths are referenced by CI, runbooks, VMware commands or external operator workflows.
4. Enforce the rule: `src` contains functionality, `tests` verifies it, and `scripts` operates it. No business logic duplication in scripts or tests.
5. Keep the reorganisation behavior-preserving, with a dedicated proposal, path-reference audit, focused tests and exact VMware validation.

This is a post-queue maintenance milestone, not an active task and not permission to interrupt current work.

## Dependencies and acceptance

- #521, #519, #495, #507/#510, #484, #524, #525, #359, #335 and #527 are DONE / MERGED / CLOSED. Current main is verified at `35687222e1e31d6389fee62b2b158a24062b6de5` (PR #527 merge). The exact #527 owner-VM run and report are recorded in the SEQALERT queue row and issue #454 comment `8300272642`.
- #327 and #523 are retired; their historical branches are preserved. #335 and #359 are complete, not deferred. No open PRs were returned by the live repository PR search on 2 Jan 2027.
- #486's synthetic formula contract is delivered; its empirical ablation remains NOT_EVALUABLE with no admitted historical cohort. #454's synthetic falsification stage is delivered; any empirical or detector implementation follow-up needs a new, separate release.
- #376 remains a P0 governance hold and is not a worker task. #94 remains OPEN / NOT ACCEPTED (Stage A HOLD; Stage B BLOCKED). #347 is closed with zero admitted historical exact ordinary-crypto Q_t rows.
- Each task's existing issue/PR remains its single technical destination. Do not create duplicate issues, branches or PRs.
- Exact file scope, frozen contracts, tests, exclusions and evidence requirements remain in the linked issue/PR and its current material decisions. A stale owner, stale head or stale validation report must be corrected before work resumes.
- #94 remains OPEN / NOT ACCEPTED. Stage A is HOLD and Stage B is BLOCKED. No owner-data diagnostics, quote capture, archive scan, backfill, training, calibration fitting, real-data replay, held-out economic evaluation or promotion is authorised by this queue.
- #347 is closed but admits zero historical exact ordinary-crypto Q_t rows; empirical surge, alert, feature and after-cost claims remain NOT_EVALUABLE.
- Synthetic research and code-quality work may be separately scoped without #94 data, but synthetic correctness is not market evidence and does not by itself create an active task or release.

## Scheduling rules

- Only the first implementation task may be ACTIVE. All later implementation tasks remain QUEUED or PARKED as marked.
- Never create a second worker or run two implementation branches concurrently.
- A branch may be read while queued, but no code edits, cherry-picks or validation runs start until activated.
- The worker may move to the next task without an owner prompt once the current task is accepted or explicitly retired with evidence.
- A task is DONE only after acceptance, exact tested head, required evidence and merged/retired disposition.
- The owner may change priorities at any time; the research lead records the change here and in affected issue/PR instructions.


## Owner direction — finish existing GitHub work before the next phase (1 Jan 2027)

The owner has reaffirmed that repository-wide GitHub cleanup and completion of existing work take priority over starting the next phase.

- `SCORECARD-487-STAGE2` is complete and merged. Its exact-head run passed; the only closeout gap was that the publisher excluded the current `worker/*` branch namespace from the appended report.
- **No automatic feature or roadmap-phase advance after #487 Stage 2.** The research lead has explicitly released one bounded closeout remediation, #525, to make future exact-head worker validation reports complete. This is not a new product feature or research phase. After #525 reaches a final disposition, pause again for the repository-wide open-work closeout before activating anything else.
- The closeout must account for every extant open PR and its linked issues, including blocked, deferred and parked work. Each item must be merged with required evidence, or explicitly closed/retired with a reason, or left explicitly deferred by an owner/research-lead decision with its preservation/next-review condition recorded. No item may be silently abandoned or treated as complete merely because it is stale.
- Current known open PRs: #523 is research-lead-owned and BLOCKED / NOT MERGE-READY pending resolution of its policy conflict and validation gaps; #335 and #359 remain DEFERRED / preserved under their existing decisions. Do not assign these to worker-1 or alter their dispositions without a deliberate recorded decision. #525 is the sole newly released worker closeout task.
- Reconcile linked issue states, duplicate/orphan follow-ups, stale branches, obsolete queue entries, and exact validation evidence before declaring the GitHub backlog clean. Preserve history and avoid unnecessary branch churn.
- The post-queue repository reorganisation remains later still: it begins only after all active, queued, deferred and parked items are DONE or explicitly retired. This owner direction does not relax any safety, validation, branch-ownership or no-force-push rule.

## 1 Jan 2027 closeout update

Issue #495 is DONE / CLOSED after the four-file replay archive was attached and independently inspected. Archive retention and statistical interpretation are recorded in comments `8269987350`, `8260292796` and `8261272194`. No additional simulation occurred. #510/#507 and #484 have subsequently completed and merged; see the completion records below.


## 1 Jan 2027 worker completion and next-task disposition

- **PROTECTION-510 / #507:** exact candidate `c6e16e1a95848f819ef814f7378265bed8661491` passed required owner VMware stages on itself and current main `37772ed0b24a2d8ea78f7980600ffea86f890c25`: `ALL_STAGES=PASS`, zero failures, `ALL_BRANCHES=PASS`. Targeted Ruff/mypy, diff check, shell syntax and regression harnesses passed; `tests/test_learning_application.py` reported 178 passed. Worker report publication commit `45184fb8f458d8eb721099e4085b30ad88625823`. PR #510 squash-merged as `0088487cfcdcaee71b01c0b1089320bca5119ab3`; #507 closed/completed in comment `8270996860`.
- **TRIAL-484 / #484:** exact candidate `b8de3d752754804fcbec2bb94548709d8afe1f94` and baseline `0088487cfcdcaee71b01c0b1089320bca5119ab3` both passed owner VMware with zero failures; run `20270101T041808Z-44218`; report publication commit `aaa2297cb003a7631ba623d5e4b448bb138d543f`. PR #484 merged as `718e9433f548bb95ea9fdd4af86cba703e411b26`; source branch deleted.
- **DOCS-327 / #327:** retired as superseded by current `main:AGENTS.md` and the `ai/team` single-worker control plane. PR closed unmerged; source branch preserved. Research-lead disposition in comment `8273024035`. Do not merge its obsolete two-worker role/queue material. Its separate signal-to-fill text was not adopted as part of this role-documentation task.
- **Worker-1 status:** IDLE; no task is currently released. #335 and #359 remain DEFERRED, not automatically activated. Post-queue repository reorganisation remains deferred until active, queued, deferred and parked items are DONE or explicitly retired.
- **PR #523:** remains an independent research-lead-owned blocked control-plane PR. It is not a worker dependency after #327 retirement; do not assign worker-1 work on it.

## 1 Jan 2027 publisher-report closeout release

- **SCORECARD-487-STAGE2 / PR #524:** DONE / MERGED at `63bc07f8d3bc6bfc751b187ee77241b8a910c852`. Exact owner VMware run `20270101T052922Z-60801` passed main and candidate at exact SHAs with `ALL_STAGES=PASS`, zero failures and `ALL_BRANCHES=PASS`. PR #524 comment `8273991585` discloses that the published W1 record omitted the `worker/*` candidate block.
- **VM-RESULTS-WORKER-BRANCH / issue #525:** explicitly RELEASED to worker-1 as the sole implementation task. Reproduced root cause: `scripts/publish_vm_results.sh` only writes `main|w1/*|w2/*|RUN_NOT_STARTED`, despite new task branches using `worker/*`; the harness tests legacy prefixes only. The fix is limited to publisher allowlist + regression harness + one <=10-line change record, with unknown namespaces still excluded and all report safety/append-only invariants retained.
- Worker-1's member state was IDLE at release; worker-1 must run the current resolver and update its own `STATE.json` / `HANDOFF.md` when it picks up #525. This research-lead queue edit does not impersonate the worker.
- #523 stays research-lead-owned and blocked; #335 and #359 stay deferred. No product/roadmap phase is activated. After #525 final disposition, research lead resumes the open-PR and linked-issue closeout.


## 1 Jan 2027 — post-#525 repository backlog closeout

- **Worker-1:** STANDBY; no implementation task active or released. #525 is DONE / CLOSED / COMPLETED; PR #526 merged at `d3f1f2869b6745b0e03d58169a2dca7a586b49f8`. Exact owner VMware run `20270101T062537Z-69696` passed main `63bc07f8d3bc6bfc751b187ee77241b8a910c852` and candidate `d513b49ff037f730eaebb1f050ff022d96741528`; both 1,242 pytest passed / 1 skipped, all stages PASS, zero failures, aggregate ALL_BRANCHES PASS. Published report commit `efbd20fd70477e16fcca433c3797f8fb2c0a65d6` includes the exact `worker/*` record; W2 report blob stayed unchanged; source branch was deleted.
- **PR #523:** CLOSED / RETIRED UNMERGED on 1 Jan 2027. Head `f2c3018e6ecc5f99f05c1c2c80523ddb979d5f4c`; current main at disposition `d3f1f2869b6745b0e03d58169a2dca7a586b49f8`. The retirement decision is recorded in PR comment [8282175305](https://github.com/NOMORE-M/crypto-ai-trader/pull/523#issuecomment-8282175305): workflow edits violate main AGENTS.md §7; removing them would leave the per-PR change-record flow incomplete; branch guidance is stale/incomplete against current main; no exact-head VMware acceptance exists. The `ai/repo-efficiency-20261230` branch and all commits are preserved unchanged. No cherry-pick/new PR is opened.
- **PR #335:** remains PARKED / DEFERRED / OPEN / UNMERGED; exact head `06d2489000532b677e3f8c803d298bd9d4ebfc3f`; current main compare is diverged 14 ahead / 224 behind. No commits, sync, rebase, validation or merge without explicit reprioritisation. Preserve branch and history. Next review only after a separate owner-approved label/legacy-compatibility task decision.
- **PR #359:** remains DEFERRED / OPEN / UNMERGED; exact head `db403aec71f791dc4a53de7ce4d9ea85daf6f9b6`; current main compare is diverged 9 ahead / 199 behind. Linked issue #345 is already CLOSED / NOT_PLANNED. Preserve PR/branch unchanged; no commits, sync, rebase, validation, merge or closure without explicit reprioritisation. Next review only after the LONG-only execution-path audit gives this cleanup a separate priority.
- **Former identity ref:** `ai/member/worker-2` was deleted by the owner on 1 Jan 2027. The authenticated `git push origin --delete ai/member/worker-2` returned `- [deleted]`; the subsequent `git ls-remote --heads origin ai/member/worker-2` returned no output; an independent GitHub branch search also returned zero matches. The archived retirement record was updated at blob `a21ae9fb140afc0e28d86132290dc23b15cca44f`. No `w2/*` task branch was deleted.
- **No next implementation phase:** worker-1 remains STANDBY; only #335 and #359 remain open, both explicitly deferred and unchanged; repository restructuring stays deferred. PR #523 and the retired identity-ref cleanup are now disposed. The remaining research-lead validation blocker is AI-TEAM-003 (actual VMware resolver invocation); do not release implementation or roadmap work until that blocker and the deferred-PR decisions are reconciled.


## 1 Jan 2027 — retired identity ref deletion verified

The owner deleted only `ai/member/worker-2` from the authenticated remote. `git push origin --delete` succeeded; the immediate `ls-remote` returned no ref line; a fresh GitHub branch search also returned no branch. Audit retained and updated at `archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md`. All legacy `w2/*` task branches were preserved. The identity-ref cleanup blocker is DONE.


## 1 Jan 2027 — PR #523 final disposition and resolver-verification blocker

This block supersedes earlier entries that show #523 as active or not merge-ready.

- **PR #523:** closed unmerged / RETIRED. PR comment `8282175305` records the policy, stale-documentation and missing exact-head VMware reasons. The head `f2c3018e6ecc5f99f05c1c2c80523ddb979d5f4c` and branch `ai/repo-efficiency-20261230` are preserved unchanged. No workflow, application or other repository file was changed as part of retirement.
- **Open PR inventory:** GitHub's live search now returns exactly two open PRs: #335 and #359. Both remain deliberately deferred, with their current heads unchanged; do not commit, rebase, validate or close them absent explicit owner reprioritisation.
- **AI-TEAM-003 — DONE / VERIFIED 1 Jan 2027:** owner supplied actual VMware SSH output. Command `git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami --member worker-1` exited successfully and returned `MEMBER=worker-1`, `STATUS=STANDBY`, `TASK_ID=NONE`, `PR=NONE`, `QUEUED=NONE`, `MAIN_SHA=d3f1f2869b6745b0e03d58169a2dca7a586b49f8`, `TEAM_SHA=752cb830`. `CHECKOUT=w2/trial-ledger-validation-firewall-20261228 (OTHER)` and its warning are correct because that local checkout is a historical task branch, not the active identity/work branch; the explicit member override correctly selected worker-1. Resolver invocation from the real VMware checkout is verified; no application code or runtime state was touched.
- **AI-TEAM-004 — BLOCKED / read-only audit complete:** worker-1's live `STATE.json` is `STANDBY` with no active task/branch/PR, but its `MEMBER.md` still says `Status: ACTIVE` and describes #484 as most recent / #327 as next; its `STATE.json` historical queue still labels #525 `ACTIVE`; its `HANDOFF.md` begins with stale #524 active-task details. These are worker-owned identity files. Research lead must not edit `ai/member/worker-1`; a worker-owned reconciliation is needed before calling the member profile tidy.
- **Implementation worker:** worker-1 remains STANDBY. No next implementation task, product phase or repository reorganisation is released.

## 1 Jan 2027 — VMware resolver verification and worker-profile audit

- Owner-provided VMware SSH output confirms the live `ai/team:tools/ai-team.sh` resolver executes successfully in checkout `w2/trial-ledger-validation-firewall-20261228`. Explicit `--member worker-1` returns the live worker identity, STANDBY state and no active task/PR/queued task. Checkout classification `OTHER` is expected for this historical task branch.
- AI-TEAM-003 is DONE. No further VMware invocation is required solely to prove resolver execution.
- AI-TEAM-004 read-only audit found stale status/task pointers in the worker-owned identity files. The current state file says STANDBY/no current task, whereas MEMBER.md still says ACTIVE and points to #484/#327; its historical task queue still labels #525 ACTIVE; HANDOFF.md begins with an old #524 active-task snapshot. Research lead must not edit worker-1's identity branch. Keep AI-TEAM-004 BLOCKED pending worker-owned reconciliation; do not assign product work or touch local worktrees.


## 1 Jan 2027 — owner-directed worker assignment

- The owner directed that available implementation workers be assigned work. The active roster has exactly one implementation worker: `worker-1`. Former `worker-2` remains RETIRED; its identity branch must not be recreated. Reviewer remains optional and read-only, not an additional worker.
- **LONGONLY-359 is now ACTIVE** for worker-1. This explicitly supersedes the prior deferral of PR #359 / issue #345. Issue #345 was reopened and the release/scope/acceptance rules were recorded in PR comment [8282503884](https://github.com/NOMORE-M/crypto-ai-trader/pull/359#issuecomment-8282503884).
- Existing task branch `w2/long-only-order-builder-20261225` is a legacy `w2/*` ref mapped to worker-1 by the current roster. At release, head was `db403aec71f791dc4a53de7ce4d9ea85daf6f9b6`; current main was `d3f1f2869b6745b0e03d58169a2dca7a586b49f8`; compare was 9 ahead / 199 behind with merge base `9db7353b2fd03bf0dfd70d2d6a2ee89447d2170a`. No source change, sync or validation was performed as part of the assignment.
- First implementation action is a normal main-into-branch merge, preserving all nine task commits. No force-push or history rewrite. If the change is already superseded or cannot be reconciled narrowly, stop and report exact evidence.
- Keep the existing five-file scope. No SHORT strategy/forecast, no schema or historical-label changes. Preserve legacy SHORT parsing/persisted records; ensure non-LONG decisions cannot construct orders and valid capped LONG decisions produce BUY. Focused regressions, Ruff, strict mypy, full pytest and exact-head VMware PASS are required before merge.
- **#335 remains DEFERRED / OPEN / UNMERGED** and is untouched. No second implementation task or parallel worker branch is active.
- #94 remains OPEN / NOT ACCEPTED; all owner-data/runtime, market-data/replay/backfill, training, calibration/threshold fitting, promotion, testnet and live safeguards remain unchanged.
- Post-queue repository reorganisation remains deferred until all active, queued, deferred and parked items are DONE or explicitly retired.


## 1 Jan 2027 — LONGONLY-359 completion and LABEL-335 activation

- **LONGONLY-359 / PR #359 / #345: DONE.** PR #359 squash-merged as `118e5d1da8040a738d871269697becbf2666c73c`, pinned to exact owner-VM-tested candidate `e0ff2518725a91230ab77d4970cd70100075fd02`. Owner run `20270101T145746Z-85225`: main and candidate exact refs matched; both ALL_STAGES=PASS, zero failures, ALL_BRANCHES=PASS; main pytest 1,242 passed / 1 skipped; candidate 1,244 passed / 1 skipped; focused application tests 180 passed. W1 report commit `c9e57d4a25eee7480a6f373ca71fc03d7e5cd8a9`. Issue #345 CLOSED / COMPLETED; source branch deleted.
- **LABEL-335: ACTIVE** for worker-1. The owner's instruction to continue after the completed task is treated as explicit reprioritisation of the next serial queue item; this supersedes the old deferral. Release comment [8283911993](https://github.com/NOMORE-M/crypto-ai-trader/pull/335#issuecomment-8283911993).
- Reuse existing PR #335 and `w2/c8-learning-labels-extraction-20261224`; do not create a duplicate branch or PR. Live main at activation `118e5d1da8040a738d871269697becbf2666c73c`; branch head `06d2489000532b677e3f8c803d298bd9d4ebfc3f`; compare 14 ahead / 225 behind, diverged; merge base `e3b9d9dd7d21b3a68b5ca8c043a36aa0726df23c`.
- Main does not contain `learning_labels.py`; `OutcomeLabel` and historical labeling logic remain in `learning_application.py`. The extraction remains outstanding.
- First implementation step is a normal merge of current main into the existing branch, preserving all 14 task commits. No force-push, history rewrite or cherry-pick. Inspect all changes and keep to the existing seven PR paths. If conflicts threaten label semantics or scope, stop and report.
- Preserve the characterization-first, behavior-identical extraction; public/legacy imports; surge fingerprint, next-open entry, adverse-first stops, excursions and persisted historical records. No label/model/feature/schema semantics changes.
- Exact-head acceptance requires tests, Ruff, strict mypy, full pytest and owner VMware no-merge PASS on the same final SHA. Previous head Ruff I001/F401 and VMware FAIL are historical failures, not acceptance evidence.
- Keep all data/trading gates unchanged. No owner data, market data, quote capture, replay/backfill, training, promotion, testnet or live activity. #94 remains OPEN / NOT ACCEPTED; #347 still has zero admitted exact historical ordinary-crypto Q_t rows.
- Reviewer remains optional and read-only. There is only one implementation worker and one active implementation branch.


## 1 Jan 2027 — LABEL-335 main synchronization

- Normal two-parent merge commit: `b66d573a6a3c3d590dcd931c54f2e538046bc26f`; first parent is the preserved task head `06d2489000532b677e3f8c803d298bd9d4ebfc3f`, second parent is pinned main `118e5d1da8040a738d871269697becbf2666c73c`. No force-push, rebase rewrite or cherry-pick.
- Live compare after sync: 15 ahead / 0 behind; merge base is `118e5d1da8040a738d871269697becbf2666c73c`. GitHub reports PR #335 mergeable; no code-quality or VMware acceptance is implied.
- Conflicts were confined to README and W2 coordination documentation. Main-side project/status history was retained; source and application-test changes were combined from non-overlapping edits. Exact scope remains seven paths.
- Next: inspect the merged source/test diff, run characterization and compatibility regressions, changed-path Ruff, strict mypy and full pytest; then request exact-head owner VMware no-merge validation. Do not merge PR #335 until every required stage passes.


## 2 Jan 2027 — LABEL-335 exact-head acceptance and merge

- **Validation:** owner VMware run `20270102T035909Z-116725` pinned main `118e5d1da8040a738d871269697becbf2666c73c` and candidate `b2d6443e6e171a49f30385e3fe0718f55cc5dc4a`. Both branches reported `FINAL_BRANCH_RESULT=PASS`, `ALL_STAGES=PASS`, `STAGE_FAILURE_COUNT=0`; aggregate `ALL_BRANCHES=PASS`. Shell, publisher and fail-closed prechecks passed. The compact report supplied no per-suite test totals.
- **Merge:** PR #335 was squash-merged on 2 January 2027 at 04:01:14 UTC as `aff95a108ad910ef51e442644c6e594ff05356c7`; `main` now points to that merge commit. The validated task head was `b2d6443e6e171a49f30385e3fe0718f55cc5dc4a`; the previous synchronization commit `b66d573a6a3c3d590dcd931c54f2e538046bc26f` was superseded by later task commits before validation.
- **Scope/result:** seven authorized paths only; historical label implementation extracted into `learning_labels.py`, legacy symbols remain re-exported from `learning_application.py`, and the characterization/compatibility suite was part of the full exact-head validation. No schema/model/feature/strategy change or data/training/replay/live work.
- **Repository state:** PR #335 CLOSED / MERGED; issue #335 CLOSED; the task branch no longer appears in the branch search. VM report is recorded in `vm-results` branch head `3a928adc52d5d9f59030eb5ce587389404c54b02`.
- **Priority review history:** the earlier research-lead deferral note preceded the exact-head VMware run and merge. That deferred/open status is superseded by this completed result; no reactivation or further work on #335 is required.
- **Worker-1:** STANDBY. There is no next implementation task released. Do not self-assign parked documentation, cleanup, owner-data, replay, training or live work; wait for a mission-priority queue release.
- **Evidence boundary:** #94 remains OPEN / NOT ACCEPTED; #347 admits zero exact historical ordinary-crypto Q_t rows. EWT/Fano remains PROVISIONAL; arbitrary dependence and unsupported cohorts remain NOT_EVALUABLE; B=0.1 unique false physical episodes per complete eligible-cohort UTC day is unchanged. Paper-only, training-disabled, live-disabled safeguards remain mandatory.


## 2 Jan 2027 — SEQALERT-454-SYNTHETIC release

- Owner continuation instruction on 2 Jan 2027 was interpreted narrowly as authorization for a synthetic-only falsification task under existing open issue #454. Research-lead release comment: 8298922621. No new issue or PR was created.
- Worker-1 is QUEUED for `SEQALERT-454-SYNTHETIC`, branch to create as `worker/seq-alert-persistence-synthetic-20270102` from exact current main `aff95a108ad910ef51e442644c6e594ff05356c7`. Worker-1 owns branch creation and all implementation; no branch/PR exists at release time.
- Exact comparison: frozen single-bar first-crossing reference versus the already-defined two-of-three completed-eligible-bar persistence comparator, same unchanged threshold and actual availability of the second qualifying bar. No CUSUM because its increments/boundary are not frozen; no e-process/e-detector.
- Exercise deterministic synthetic sparse/dense and clustered regimes, the 28 H/tau diagnostic views, physical Q-episode deduplication, B=0.1 false physical episodes per complete eligible UTC scan day, lead/delay and one-bar miss costs. One first alert per physical `q_episode_id`; no backdating or within-episode re-arm.
- No production signal/feature/model/label/schema/decision/risk/trading change, no policy winner selection, threshold/calibration fitting, validation/test access, market/owner data, quote capture, replay/backfill, training, promotion, testnet or live action. Synthetic rates are not real-world guarantees or market-performance evidence.
- Acceptance: deterministic output, adversarial regression tests, explicit per-scenario denominators, focused checks/Ruff/mypy/full pytest, exact-head owner VMware no-merge validation, and merge only under main AGENTS.md §6.


## 2 Jan 2027 — SEQALERT completion and successor release gate

- **SEQALERT-454-SYNTHETIC is DONE.** PR #527 is CLOSED / MERGED at `35687222e1e31d6389fee62b2b158a24062b6de5`, pinned to owner-VM-tested candidate `f356b05f8110d089bbd3f872436c623e1b441157`. Owner VMware run `20270102T055051Z-137560` tested exact main `aff95a108ad910ef51e442644c6e594ff05356c7` and candidate; focused tests 20 passed; full candidate pytest 1,266 passed / 1 skipped; repository Ruff, strict mypy, fail-closed shell regression and all runner stages passed; zero stage failures, `ALL_BRANCHES=PASS`, `PIN_VERIFICATION=PASS`; report published at `a040e801ad755d0e8d3aacd6f982f69725380128`. Main was verified at the merge commit and the task branch was deleted.
- **Worker-1:** STANDBY, no active or queued task. Live GitHub search found no open PRs. No successor implementation task is released.
- **#454 remains OPEN** for later work only; the synthetic task tested two fixed policies and selected no winner. **#486 remains OPEN / NOT_EVALUABLE** for empirical incremental value; the synthetic formula contract is delivered, but no cohort/market comparison exists.
- **Release blockers:** #94 is OPEN / NOT ACCEPTED (Stage A HOLD; Stage B BLOCKED); #347 is CLOSED with zero admitted historical exact ordinary-crypto Q_t rows; #376 remains a governance hold pending owner decisions on trust root, issuer, rotation/revocation, authoritative attestation location and atomic one-shot nonce. Do not ask the worker to invent governance or bypass hard locks.
- **Lead decision:** retain the serial queue with no active worker item. Reassess only after a material blocker changes (cohort evidence is admitted, #94 is formally accepted/re-scoped, or the owner resolves #376 governance). Do not advance to empirical evaluation, detector implementation, feature selection, repository reorganisation, quote capture, replay, training, promotion, testnet or live activity by implication.
- Preserve `B=0.1` unique false physical `q_episode_id` episodes per complete eligible-cohort UTC day, EWT/Fano PROVISIONAL status and paper/training-disabled/live-disabled safeguards.
