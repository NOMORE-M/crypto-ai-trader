# Global AI Work Queue

There is exactly **one implementation worker**. All implementation tasks below are completed sequentially by `worker-1`; W1/W2 are legacy branch prefixes, not separate workers. Former `worker-2` is RETIRED.

## Active now

| Role | Active task | Branch | PR | State |
|---|---|---|---|---|
| Sole implementation worker | PROTECTION-510 — partial-LONG-BUY protection recovery (#507) | `w2/partial-entry-protection-recovery-order-20261228` | [#510](https://github.com/NOMORE-M/crypto-ai-trader/pull/510) / [#507](https://github.com/NOMORE-M/crypto-ai-trader/issues/507) | RELEASED to worker-1 on 1 Jan 2027; resume existing branch via normal main-into-branch merge (no force-push); current PR head `b2b781582f35fe9b7a58f0579834d49f030ea0d0`, 52 ahead / 81 behind, DRAFT / not mergeable; exact-head validation required |
| Research lead | Repository efficiency/control-plane refactor; resolve policy conflict and complete worker-identity-ref cleanup | `ai/repo-efficiency-20261230` | [#523](https://github.com/NOMORE-M/crypto-ai-trader/pull/523) | BLOCKED / NOT MERGE-READY; head `f2c3018e6ecc5f99f05c1c2c80523ddb979d5f4c`, base `5983c2c23115a816efbf48e306c6a85da7785dea`, 17 ahead / 0 behind; GitHub mergeable=false; latest recorded workflow validates resolver/scope/change-record only and skips Python; VMware NOT RUN; `.github/workflows/*` edits conflict with main AGENTS.md §7 |
| Reviewer | Optional, read-only review only when assigned | `ai/member/reviewer` | — | STANDBY |
| Owner | Product direction, priority and material risk authorisation | Human role | — | AVAILABLE |

## Sole worker's sequential queue

| Order | Task | Branch | PR / issue | Activation condition |
|---:|---|---|---|---|
| 1 | Finish scorecard and project-wide quality repair; exact-head VM evidence | `w1/early-warning-actionability-scorecard-20261228` | #521 / #487 | DONE — squash-merged as `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`; post-merge VMware run `20261231T053554Z-69760` passed all stages and all branches; W1 report published |
| 2 | Take over Q_t evaluator/collection fixes and remaining quality defects; reconcile against current main | `w2/qt-evaluator-post-collection-fixes-20261228` | #519 / #514 | DONE — exact head `95523b85006332a1325cbaa9467198d59f434176` passed owner VMware run `20261231T145255Z-19798` against main `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`; 42 dedicated Q_t label tests passed; all stages PASS / zero failures; squash-merged as `37772ed0b24a2d8ea78f7980600ffea86f890c25`; #514 closed/completed |
| 3 | Close out merged #502 statistical-grid evidence; retain exact one-run replay and transparent duplicate-configuration accounting | No implementation branch; read-only evidence task | #495 | DONE — four-file replay ZIP attached to GitHub issue in comment [8269987350](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8269987350); archive independently inspected; issue closed/completed in comment [8270006390](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8270006390) |
| 4 | Resume partial-LONG-BUY protection recovery; preserve durable intent, exact inventory, fail-closed UNKNOWN and trusted reduce-only SELL invariants | `w2/partial-entry-protection-recovery-order-20261228` | #510 / #507 | RELEASED / ACTIVE assignment — #495 and #519 are complete; first merge current main into existing branch without force-push, resolve README/W2-doc overlap, verify five-path scope, then rerun focused/static/full exact-head VMware gates. Keep PR DRAFT until acceptance |
| 5 | Complete immutable trial ledger and validation firewall; record every hypothesis including failed/null/synthetic-only trials; only completed paired eligible candidates may use selection partition | `w2/trial-ledger-validation-firewall-20261228` | #484 | After #495 and #507; no candidate comparison before acceptance |
| 6 | Review old agent/workflow documentation; retire #327 if fully superseded by #523, otherwise preserve only unmet requirements | `docs/agents-research-lead-worker-assignments-20261223` | #327 | After #523 has a final disposition and research lead confirms any remaining scope |

## Post-#521 linked-issue reconciliation

PR #521 is merged and its exact tested candidate plus post-merge main both passed VMware validation. That does **not** automatically close every issue mentioned in the PR.

| Issue | Current disposition | Follow-up rule |
|---|---|---|
| #487 | Main scorecard/actionability deliverable merged in #521; GitHub issue remains open | Reconcile its acceptance checklist and close only if every requirement is satisfied by the merged code/evidence |
| #486 | Synthetic buy-pressure/price-response formula, tests and research note were included in #521; empirical value remains NOT_EVALUABLE | Keep open until its remaining acceptance scope is explicitly dispositioned; any empirical comparison remains gated by #484 and eligible data/authorisation |
| #454 | Sequential-alert stopping/re-arm design note was included in #521; no production detector or parameter selection was implemented | Keep implementation/selection follow-up gated by #484 and separate owner authorisation; do not treat the design note as detector acceptance |

These are issue-level follow-ups, not permission to create duplicate PRs. Attach any future implementation to the existing cohesive PR only if that PR is still open and the scope remains within its acceptance boundary; #521 is merged, so any genuinely new code deliverable requires its own task/PR and queue entry.

## Deferred / parked

| Task | Branch | PR / issue | Rule |
|---|---|---|---|
| Historical outcome-label extraction | `w2/c8-learning-labels-extraction-20261224` | #335 | P2 DEFERRED; preserve label and legacy-read semantics; no work until explicit reprioritisation |
| LONG-only order-construction cleanup | `w2/long-only-order-builder-20261225` | #359 / #345 | P2 DEFERRED; no SHORT strategy; preserve historical SHORT readers; no work until explicit reprioritisation |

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

- #521 and #519 are DONE/merged in order; #519 precedes #495. Current main is `37772ed0b24a2d8ea78f7980600ffea86f890c25`.
- #495 is DONE/CLOSED and #519 is merged. #507 / PR #510 is RELEASED to worker-1 and is the sole active implementation task; #484 remains QUEUED until #507 is accepted.
- #523 is a research-lead-owned control-plane PR, independent of the product-code queue, but #327 disposition depends on its final outcome.
- #487/#486/#454 remain visible as issue records after #521 merge; follow the linked-issue reconciliation table above and never assume merge alone closes all three.
- Each task's existing issue/PR remains its single technical destination. Do not create duplicate issues, branches or PRs.
- Exact file scope, frozen contracts, tests, exclusions and evidence requirements remain in the linked issue/PR and its current material decisions. A stale owner, stale head or stale validation report must be corrected before work resumes.
- #94 remains OPEN / NOT ACCEPTED. No owner-data diagnostics, quote capture, archive scan, backfill, training, calibration fitting, real-data replay, held-out economic evaluation or promotion is authorised by this queue.
- Synthetic research and code-quality work may proceed without #94 data, but synthetic correctness is not market evidence.

## Scheduling rules

- Only the first implementation task may be ACTIVE. All later implementation tasks remain QUEUED or PARKED as marked.
- Never create a second worker or run two implementation branches concurrently.
- A branch may be read while queued, but no code edits, cherry-picks or validation runs start until activated.
- The worker may move to the next task without an owner prompt once the current task is accepted or explicitly retired with evidence.
- A task is DONE only after acceptance, exact tested head, required evidence and merged/retired disposition.
- The owner may change priorities at any time; the research lead records the change here and in affected issue/PR instructions.


## 1 Jan 2027 closeout update

Issue #495 is DONE / CLOSED after the owner attached the four-file replay archive directly to the issue. Archive link: [crypto-ai-trader-495-replay.zMIOEg.zip](https://github.com/user-attachments/files/37067963/crypto-ai-trader-495-replay.zMIOEg.zip). Archive SHA-256 `0954c0eec335a71843f17e9e572f94c90b2477f9dd1c7cf5050b101b2b01b3ac`; raw JSON SHA-256 `0207614e3a69dcba441f6485018db4f13a99144cba96ebf35a30eebcde96ccb7`. Research-lead acceptance: [comment 8261272194](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8261272194); attachment: [comment 8269987350](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8269987350); completed closure: [comment 8270006390](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8270006390). No additional simulation occurred. #510 remains PARKED pending explicit research-lead release; it is not activated by #495 closure. #484 remains queued pending #507/#510 prerequisites.
