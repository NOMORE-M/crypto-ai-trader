# CURRENT RESEARCH-LEAD CHECKPOINT — 1 January 2027 (post-#525)

This section supersedes the older dated checkpoints below. Refresh live GitHub refs before taking any write action.

## Worker-1 disposition

- Worker-1 completed issue #525 / PR #526, fixing the report publisher's approved `worker/*` namespace and regression tests.
- PR #526 was squash-merged at `d3f1f2869b6745b0e03d58169a2dca7a586b49f8`; issue #525 is CLOSED / COMPLETED; the source task branch was auto-deleted.
- Exact owner VMware run `20270101T062537Z-69696` tested main `63bc07f8d3bc6bfc751b187ee77241b8a910c852` and candidate `d513b49ff037f730eaebb1f050ff022d96741528`. Both passed all stages with zero failures; full pytest was 1,242 passed / 1 skipped on each branch; `ALL_BRANCHES=PASS`.
- Published evidence commit `efbd20fd70477e16fcca433c3797f8fb2c0a65d6` includes the exact `worker/*` candidate record. `VM Results W2.txt` remained byte-identical; vm-results tree remains two files.
- Worker-1 live state is STANDBY, with no active task, branch or PR. Do not assign another task until research-lead backlog closeout is complete.

## Remaining open PR inventory

1. **PR #523 — research-lead-owned, NOT MERGE-READY.** Head `f2c3018e6ecc5f99f05c1c2c80523ddb979d5f4c`; current main `d3f1f2869b6745b0e03d58169a2dca7a586b49f8`; compare diverged 17 ahead / 6 behind; GitHub reports mergeable=false. It still edits `.github/workflows/quality.yml` and `.github/workflows/record-merge-history.yml`, which conflict with current main `AGENTS.md` §7. Prior Actions evidence skipped the Python matrix; no exact-head VMware acceptance is recorded. Research-lead comment `8282076675` says not to merge as-is. Decide whether the non-workflow efficiency changes remain worth carrying; if yes, remove prohibited workflow edits, reconcile current main without force-push and obtain required exact-head validation. Otherwise close unmerged with a documented retirement reason and preserve branch/history. Do not transfer to worker-1.
2. **PR #335 — DEFERRED / OPEN / UNMERGED.** Head `06d2489000532b677e3f8c803d298bd9d4ebfc3f`; current main compare diverged 14 ahead / 224 behind. Existing decision forbids commits, sync, rebase or merge until explicit owner reprioritisation. Preserve branch and history; next review only if the owner separately prioritises label/legacy-import compatibility work.
3. **PR #359 — DEFERRED / OPEN / UNMERGED.** Head `db403aec71f791dc4a53de7ce4d9ea85daf6f9b6`; current main compare diverged 9 ahead / 199 behind. Linked issue #345 is CLOSED / NOT_PLANNED. Existing decision says preserve PR and branch unchanged; no commits, rebase, validation, merge or closure absent explicit reprioritisation. Next review only after a separate LONG-only execution-path priority decision.

## Remaining control-plane cleanup blocker

- Owner comment `8241322508` explicitly directs removal of only remote identity ref `ai/member/worker-2`, after preserving its retirement audit. Verified audit: `ai/team:archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md`, blob `b625363443dbfdfc4bb867881b41105b55cea198`.
- Live remote listing still shows `ai/member/worker-2`. It is not an active identity and must not be used. Preserve every `w2/*` task branch.
- This session's GitHub connector has no delete-ref operation. The remaining operation requires an authenticated checkout: verify remote SHA equals the retired head recorded in the archive, run `git push origin --delete ai/member/worker-2`, then verify absence using `git ls-remote --heads origin ai/member/worker-2`. Do not claim deletion before the final absence check.

## Sequence and stop condition

1. Resolve PR #523 (repair into a policy-compliant, current-main PR with exact validation, or retire it with evidence).
2. Complete the separately owner-authorised deletion of only `ai/member/worker-2`.
3. Reconcile every linked issue, open PR, stale branch and explicit deferred item. #335/#359 remain deferred unless the owner changes those decisions.
4. Keep worker-1 STANDBY. Do not start a feature, research experiment or repository reorganisation. The src/tests/scripts organisation pass remains post-queue and deferred until every active, queued, deferred and parked item is DONE or explicitly retired.

# CURRENT RESEARCH-LEAD CHECKPOINT — 31 December 2026

This block supersedes stale PR head/status details in the historical notes below. Refresh GitHub refs before acting.

## Current control-plane work

- Research lead owns `ai/team`. Latest team policy commit: `5f967eda80ac956570d4f58a56d09509ada7c08a`.
- `TEAM.json` active roles: owner, research-lead, worker-1, reviewer. Exactly one implementation worker and one implementation-worker identity branch are defined: `ai/member/worker-1`.
- Former worker-2 retirement audit is preserved in `ai/team:archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md`. The remote `ai/member/worker-2` ref still existed at last branch-list verification; it has not yet been deleted. Do not claim deletion until a fresh remote listing proves absence.
- `POLICY.md` now states that issues and PRs are not one-to-one. Same-deliverable follow-on issues extend the existing OPEN PR; separate PRs require a prior merged PR or a materially distinct acceptance/risk/release/rollback boundary. Every follow-up PR must be recorded in `QUEUE.md` with owner, order, branch, linked issues and activation condition. Before merge/task completion, reconcile PR links, issue checklists and the queue to prevent orphaned work.
- `QUEUE.md` now includes a post-queue repository-organisation milestone. The `src/crypto_trader/`, `tests/` and `scripts/` structure is intentionally unchanged until all active, queued, deferred and parked implementation work is DONE or explicitly retired. The future pass includes `scripts/README.md`, `tests/README.md`, a path-reference audit and behavior-preserving VMware validation.
- Open implementation queue remains serial: #521 active; #519 behind it; other tasks remain queued/deferred/parked as recorded in `ai/team:QUEUE.md`. Do not consolidate existing PRs mechanically without confirming the acceptance boundary.
- PR #523 (`ai/repo-efficiency-20261230`) recorded head: `f2c3018e6ecc5f99f05c1c2c80523ddb979d5f4c`; current status remains VALIDATING. Exact-head Actions/VMware evidence must be refreshed before disposition. No VM acceptance or GREEN claim is made here.

## Immediate follow-up

Continue control-plane validation and coordinate deletion of only `ai/member/worker-2` via an authenticated Git ref deletion. Preserve `w2/*` task branches and all other identity refs. Keep worker-1 focused on #521.

---

# Research Lead Handoff — Repository AI efficiency refactor

## Current task

PR [#523](https://github.com/NOMORE-M/crypto-ai-trader/pull/523), branch `ai/repo-efficiency-20261230`. Current recorded head: `1f37960f52580ecc5a5ec045f811d8705bded17a`. Refresh from GitHub before using.

## Implemented in this pass

- Reduced root `AGENTS.md` from 26,057 to 10,268 characters while retaining mission, safety, ownership, engineering and exact-head acceptance rules.
- Added six repo skills: start-task, implement-fix, worker-worktree, validate-vm, review-pr and merge-cleanup.
- Added `START_HERE.md` for fresh chats with no checkout and `docs/architecture/GIT_GOVERNANCE.md`.
- Replaced oversized `docs/coordination/W1.md` and `W2.md` active ledgers with short pointers. Prior full contents remain in Git history.
- Replaced dated `NEXT_SESSION_HANDOVER.md` with a live bootstrap pointer; refreshed README, COORDINATION, CONTINUE and WORKER_READ_FIRST.
- Switched PR documentation to one independent `docs/changes/YYYYMMDD-<slug>.md` file. `CHANGE_HISTORY.md` is frozen as a legacy consolidated index; quality and merge workflows now validate/finalise per-PR files.
- Updated live `ai/team` resolver with compact `whoami` and `task`, `policy`, `team`, `handoff`, `validate` modes; added task queue entry for PR #523.

## Validation and limitations

- GitHub branch/diff/tree inspection performed; PR #523 is open and targets main. Latest PR head: `7ef4df495231bd226786f0e5ce2fb0ad1c928232` (refresh before disposition).
- A GitHub Actions step checks resolver `bash -n` on PRs. The first run passed this syntax check; the PR change-record gate initially rejected the intentional legacy-history migration, so a one-time PR #523 exception was added. The workflow now schedules Ruff, mypy and pytest independently after successful dependency installation.
- Local shell/YAML execution and actual VMware SSH validation were not available from this coordinator environment (container DNS lookup failed). No shell syntax, YAML, tests or VM PASS is claimed until the workflow/VM commands execute.
- GitHub reports no rulesets; classic branch-protection inspection returned 403. No branch protection was configured. Actual per-role write isolation requires distinct GitHub identities/permissions, not branch naming.
- W1 #521, W2 #519, parked #510 and their source branches were not modified. W1/W2 member branches were not modified.
- W1/W2 member branches were not changed because each member owns its own identity branch. Their long task profiles remain an outstanding cleanup after each worker's current checkpoint.

## Next action

Refresh PR #523's check runs and exact head. Fix any workflow or resolver defects. Obtain exact-head VMware validation before merge. Keep lead status VALIDATING until those proofs exist.

## Latest exact-head checkpoint (30 Dec 2026)

- PR #523 current checked head: `7ef4df495231bd226786f0e5ce2fb0ad1c928232`; base main: `5983c2c23115a816efbf48e306c6a85da7785dea`; open, not draft, GitHub reports mergeable.
- GitHub Actions run [52757222615](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/52757222615): per-PR change-record gate PASS; resolver `bash -n` plus local bare-remote integration fixture (including live TEAM.json branch-pattern cases) PASS; Ruff FAIL and mypy FAIL on both Python matrices; pytest was still IN_PROGRESS on Python 3.11/3.12 at last inspection.
- The exact main base SHA has a recorded Actions Ruff failure. Main mypy and full pytest were not run in the same baseline workflow, so do not attribute those PR failures to baseline without a same-head comparison.
- Actual VMware/SSH acceptance has not been run by this coordinator. No full project GREEN claim. Keep PR open and do not merge until the required checks and exact-head VM gates are satisfied.


## Single implementation worker consolidation (30 Dec 2026)

Owner directive: reduce the team to one implementation worker because the split W1/W2 roles created waiting and handoff overhead.

- `worker-1` is now the sole implementation worker and owns both former W1 and W2 code/test/tooling areas.
- Live roster `ai/team:TEAM.json` now contains owner, research-lead, worker-1 and optional read-only reviewer; worker-2 is not an active member.
- Both `w1/*` and `w2/*` task branch prefixes resolve to worker-1. New task branches should use `worker/*`.
- `ai/member/worker-1` now owns the single serial queue: #521 active, #519 next, #327 docs disposition after #523, then #335 and #359. #510 remains parked.
- `ai/member/worker-2` is marked RETIRED and retained for history only. Its open PRs/branches were preserved and transferred, not deleted or rewritten.
- PR comments were posted to #521, #519, #327, #335 and #359 to communicate the serial queue and pause separate W2 execution.
- The main PR branch now documents one-worker ownership, removes cross-lane waiting and staged two-lane merge logic, and confirms that the sole worker reads both legacy VM report files.
- Current PR #523 head after consolidation and dynamic active-branch VM validation update: `1f37960f52580ecc5a5ec045f811d8705bded17a`. Refresh live before use.
- Latest Actions run [52761034382](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/52761034382) on this head: change-record validator PASS; live resolver syntax/integration fixture PASS; Ruff FAIL and mypy FAIL on Python 3.11/3.12; pytest was IN_PROGRESS on both matrices at last inspection. Main's baseline Ruff is also known to fail, but there is no same-run main mypy/pytest comparison. VMware exact-head validation remains unrun by this coordinator. Do not merge until exact-head verification completes.
