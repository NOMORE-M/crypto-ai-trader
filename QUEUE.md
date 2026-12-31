# Global AI Work Queue

There is exactly **one implementation worker**. All implementation tasks below are completed sequentially by `worker-1`; W1/W2 are legacy branch prefixes, not separate workers. Former `worker-2` is RETIRED.

## Active now

| Role | Active task | Branch | PR | State |
|---|---|---|---|---|
| Sole implementation worker | Take over Q_t evaluator/collection fixes; reconcile existing branch with newly merged main, repair defects and complete exact-head validation | `w2/qt-evaluator-post-collection-fixes-20261228` | [#519](https://github.com/NOMORE-M/crypto-ai-trader/pull/519) | ACTIVE / DRAFT / NOT ACCEPTED; branch is 176 ahead / 26 behind main |
| Research lead | Repository efficiency/control-plane refactor; resolve policy conflict and complete worker-identity-ref cleanup | `ai/repo-efficiency-20261230` | [#523](https://github.com/NOMORE-M/crypto-ai-trader/pull/523) | BLOCKED / NOT MERGE-READY; 17 ahead / 1 behind main; hosted CI passed, VMware NOT RUN; workflow-policy conflict unresolved |
| Reviewer | Optional, read-only review only when assigned | `ai/member/reviewer` | — | STANDBY |
| Owner | Product direction, priority and material risk authorisation | Human role | — | AVAILABLE |

## Sole worker's sequential queue

| Order | Task | Branch | PR / issue | Activation condition |
|---:|---|---|---|---|
| 1 | Finish scorecard and project-wide quality repair; exact-head VM evidence | `w1/early-warning-actionability-scorecard-20261228` | #521 / #487 | DONE — squash-merged as `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`; post-merge VMware run `20261231T053554Z-69760` passed all stages and all branches; W1 report published |
| 2 | Take over Q_t evaluator/collection fixes and remaining quality defects; reconcile against current main | `w2/qt-evaluator-post-collection-fixes-20261228` | #519 / #514 | ACTIVE — current main `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`; branch head `c4c445296fbc9db1c3810335a4a372623d41bf07`; compare 176 ahead / 26 behind; safely sync before edits/validation; no force-push |
| 3 | Complete exact statistical-grid closeout of merged #502; one research-lead-authorized deterministic replay solely to reconstruct/verify the missing raw artifact | No implementation branch; read-only evidence task | #495 | ACTIVE after #519 acceptance; run once only on exact source/test blobs and frozen seed/parameters; compare raw JSON SHA to historical digest; stop on any mismatch; no tuning; retain EWT/Fano PROVISIONAL and B=0.1/day |
| 4 | Resume partial-LONG-BUY protection recovery only after #495; preserve durable intent, exact inventory, fail-closed UNKNOWN and trusted reduce-only SELL invariants | `w2/partial-entry-protection-recovery-order-20261228` | #510 / #507 | PARKED until #495 disposition and explicit research-lead release |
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

- #521 precedes #519; #519 precedes #495.
- #495 precedes #507/#510; #507 and #495 both precede #484.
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
