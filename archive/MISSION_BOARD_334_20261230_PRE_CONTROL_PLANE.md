# Archived mission board snapshot — 30 December 2026

This is the pre-control-plane issue #334 body preserved for audit. The live board is intentionally concise; role/task/queue state now lives on `ai/team` and per-member identity branches.

---

# Research lead mission board — canonical status

**Owner directive: project-wide quality repair — 30 December 2026.**

**W1 and W2 are released to fix every reproducible repository-wide Ruff, mypy and test failure in their code/test lanes. VMware is the authoritative validation host; workers may use its available SSH connection or request exact owner-run commands. This supersedes the earlier bounded-closeout-only restriction.**

## Git-native AI team control plane

The single source for member identity, authority, active task, task queue and handoff is the Git control plane on [`ai/team`](https://github.com/NOMORE-M/crypto-ai-trader/tree/ai/team), with one persistent branch per member under `ai/member/<id>`. The identity resolver is read-only and uses the current Git branch to identify the worker.

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

Member branches: `ai/member/owner`, `ai/member/research-lead`, `ai/member/worker-1`, `ai/member/worker-2`, `ai/member/reviewer`. Implementation code stays on task/PR branches; `vm-results` remains append-only test evidence. Do not duplicate role/task packets in this mission-board issue or compatibility files.

## Mission
Identify genuine sudden upward LONG Spot surges earlier, at better entry prices, with fewer false alerts and better prediction quality.

**Not more signals. Not more indicators. Not more PRs.** W1 works #521 then reopened #327, sequentially. W2 works #519, then reopened #335 and #359, sequentially. All five are released for project-wide quality repair in their respective lanes, not just their original PR topics. #510 remains parked by default. No new market-research or feature work is released.

## Current operating state
- No new PRs, branches or issues are needed for individual failures. W1 and W2 use only the existing branches and PRs in the published sequence; normal main sync/rebase is allowed without force-push. Use one active branch per worker.
- Both workers must run repository-wide `ruff check .`, strict `mypy`, full `pytest --cov=crypto_trader --cov-report=term-missing`, and shell regression/full VM runner checks on the connected VMware host. GitHub Actions are not the validation source.
- W1 owns the Section 3 W1 lane and full-repository Ruff runner coverage; after #521, W1 reconciles the AGENTS.md-only PR #327 against current main without restoring stale rules. W2 owns the Section 3 W2 lane; after #519, W2 works #335 then #359 sequentially. Each worker fixes every reproducible quality failure in its lane, not only the original PR-specific defects. Cross-lane failures are handed off with exact diagnostics.
- Workers may self-merge their own exact-head PR when AGENTS Section 13/6 criteria are satisfied, including the narrow no-new-failure staged path while the other lane is active. The final merge must leave `main` fully green. No separate lead approval is needed for an eligible exact-head merge.
- #510 stays OPEN / DRAFT / PARKED by default; reopen its work only after a concrete failure is traced to that branch and the lead explicitly releases it.
- The full PR, issue and branch inventory is recorded in `docs/coordination/CONTINUE.md`. Preserve historical PR discussions and unique unmerged commits; worker-owned branch lifecycle follows the rules below.

## Repository cleanup snapshot — 30 December 2026

- **Open PRs: 6.** #521 and #519 remain OPEN / DRAFT and are the first active repair tasks. #327, #335 and #359 were reopened as OPEN / UNMERGED on 30 December 2026 (Sydney date) and are queued sequentially: W1 takes #327 after #521; W2 takes #335 then #359 after #519. All are not approved for merge; each branch must be reconciled against current main and validated on the VMware host. #510 remains OPEN / DRAFT / PARKED.
- **Open non-PR issues: 11 after housekeeping.** Nineteen queued/deferred issues were closed with state reason `not_planned` for this cycle, not marked completed. The remaining issues document active closeout, required safety/data gates or paused deliverables.
- **Remote branches: 17 at the last audit.** This is 1 W1 branch, 12 W2 branches, 2 legacy `docs/*` refs, `main`, and `vm-results`. The full per-branch head, ahead/behind comparison, and disposition are in `docs/coordination/CONTINUE.md`. Each worker removes its own source branch after a verified merge; `main` and `vm-results` are never removed.
- PRs #327, #335 and #359 were originally closed-unmerged at approximately 08:54 AEDT. During the rolling three-hour cutoff check, they were briefly reopened then reclosed; those rollback close events occurred around 17:00 AEDT and fell within the requested three-hour window. The owner reopened them again. They are currently OPEN / UNMERGED and their original branches/commit histories are preserved.
- No remote branch had been deleted, renamed, rebased, force-pushed or synchronized at the time of the audit. Most non-main refs contain unique unmerged commits. The W2 ref with zero unique commits is a stale-ref cleanup candidate; its owning worker may remove it after rechecking that it has no unique commits and no open PR depends on it.
- Mapping correction: merged PR #502 used `w2/false-alert-bound-stress-20261227`; it did **not** use the still-unmerged `w2/family-false-alert-bound-stress-20261227` branch. The two refs must not be conflated.

## PR and branch lifecycle — owner-authorised

- A worker may reopen its own CLOSED / UNMERGED PR when the task remains explicitly released and its original scope and acceptance criteria still apply. No new PR is needed for resuming that same work.
- If the PR's head branch was deleted, restore it from the PR's recorded head SHA (GitHub's Restore branch action or an exact-SHA ref restore), then verify the remote branch SHA before any commit or test. Reopening/restoring does not waive current-main sync, exact-head validation or any acceptance gate.
- A MERGED PR is final and is not reopened. Its GitHub record remains as permanent audit history and cannot be deleted. Once the owning worker verifies the merge commit is on main, it removes the source branch from GitHub and its local clone and removes only its own completed worktree.
- A closed-but-unmerged PR may be finally retired by its owner: record its final head SHA in the PR/issue first, confirm no open PR depends on that branch, then delete the branch. It can be restored at that recorded SHA if the task is later re-authorized and GitHub still retains the commit.
- Never delete `main`, `vm-results`, another worker's active PR branch or report/evidence history. When direct permissions are missing, the worker may ask the owner to run one exact, SHA-pinned recovery/deletion command on the connected VM, with an expected result and stop condition.

## Existing PRs — active project-wide quality repair, not accepted yet

| Lane | Issue / PR | Branch head | Base / comparison | Latest owner evidence |
|---|---|---|---|---|
| W1 | [#487](https://github.com/NOMORE-M/crypto-ai-trader/issues/487) / [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521) | `d75de4878d67b03819d72c35aa04fac41c3df6eb` | Base `main`; OPEN / DRAFT / mergeable at last live check | Active full-project repair in W1 lane; previous Result 1 is stale and cannot validate this head |
| W2 | [#514](https://github.com/NOMORE-M/crypto-ai-trader/issues/514) / [#519](https://github.com/NOMORE-M/crypto-ai-trader/pull/519) | `c4c445296fbc9db1c3810335a4a372623d41bf07` | Base `main`; OPEN / DRAFT / mergeable at last live check | Active full-project repair in W2 lane; previous Result 2 is stale and cannot validate this head |

The current canonical main SHA at this board update is `b636bef1fb0e3ad7e303243d44b58d283b1103bd`. Current PR heads are #521 `d75de4878d67b03819d72c35aa04fac41c3df6eb`; #519 `c4c445296fbc9db1c3810335a4a372623d41bf07`; #327 `0d9f73f566f4a14231ad960ad7479484e058e088`; #335 `06d2489000532b677e3f8c803d298bd9d4ebfc3f`; #359 `db403aec71f791dc4a53de7ce4d9ea85daf6f9b6`; #510 `b2b781582f35fe9b7a58f0579834d49f030ea0d0`. The reopened branches are unchanged and each requires normal current-main sync plus fresh VMware validation. All reopened PR heads need normal sync/rebase and fresh VMware validation; historical reports do not validate them.

Other PR dispositions: #510 remains OPEN / DRAFT / parked with its branch preserved. #327, #335 and #359 are now REOPENED / OPEN / UNMERGED under the 30 December project-wide repair release. They are in the worker queue after #521/#519; their original branch heads remain preserved.

## Evidence and safety
- #347 admits zero exact historical ordinary-crypto Q_t rows. Real-market predictive lift, recall, EQ, false-alert improvement, calibration and profitability are NOT_EVALUABLE.
- Preserve frozen Q_t schema, event definitions, 8 horizons / 28 H–τ diagnostics, interval-censoring, strict forecast availability, one warning per physical episode and B=0.1.
- EWT/Fano stays PROVISIONAL; arbitrary dependence remains NOT_EVALUABLE.
- #94 remains OPEN / NOT ACCEPTED. Stage A HOLD; Stage B BLOCKED. Paper-only; training/live disabled; private credentials blank; TOWNS locked.

## Canonical sources
1. `AGENTS.md` on main — permanent engineering, model-contract and safety rules.
2. `ai/team` branch — shared roster, workflow, global queue and identity resolver.
3. Each `ai/member/<id>` branch — the member's identity, authority, current task, queue and handoff.
4. Active issue/PR — technical change requirements and acceptance criteria.
5. `vm-results` — exact VMware validation evidence; each worker reads only its own report.
6. `README.md`, `CONTINUE.md` and `WORKER_READ_FIRST.md` — human-facing or compatibility pointers only; they are not parallel task queues.

Worker sequence: W1 #521 → #327; W2 #519 → #335 → #359, one branch at a time. #510 stays parked unless a specific blocking defect is traced to it and explicitly released. Do not create new PRs or delete unmerged branches. Merge only with exact-head VMware evidence under AGENTS.md Sections 6/13; reopening is not merge approval. Final main must pass repository-wide Ruff, strict mypy, full pytest and shell regressions.
