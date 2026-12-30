# Global AI Work Queue

There is exactly **one implementation worker**. All implementation tasks below are completed sequentially by `worker-1`; W1/W2 are legacy branch prefixes, not separate workers. Former `worker-2` is RETIRED.

## Active now

| Role | Active task | Branch | PR | State |
|---|---|---|---|---|
| Sole implementation worker | Project-wide quality repair and synthetic early-warning/actionability scorecard | `w1/early-warning-actionability-scorecard-20261228` | [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521) | ACTIVE / NOT ACCEPTED |
| Research lead | Repository efficiency/control-plane refactor; resolve policy conflict before disposition | `ai/repo-efficiency-20261230` | [#523](https://github.com/NOMORE-M/crypto-ai-trader/pull/523) | VALIDATING / NOT MERGE-READY |
| Reviewer | Optional, read-only review only when assigned | `ai/member/reviewer` | — | STANDBY |
| Owner | Product direction, priority and material risk authorisation | Human role | — | AVAILABLE |

## Sole worker's sequential queue

| Order | Task | Branch | PR / issue | Activation condition |
|---:|---|---|---|---|
| 1 | Finish current scorecard and project-wide quality repair; exact-head VM evidence | `w1/early-warning-actionability-scorecard-20261228` | #521 / #487 | ACTIVE now |
| 2 | Take over Q_t evaluator/collection fixes and remaining quality defects; reconcile against current main | `w2/qt-evaluator-post-collection-fixes-20261228` | #519 / #514 | Only after #521 reaches DONE or explicit retirement |
| 3 | Complete exact statistical-grid closeout of merged #502; verify immutable artifacts, seed, 220×250 grid, sensitivities, digest and all undercoverage cases; no new simulation or estimator tuning | Existing #519 branch / research closeout packet | #495 | After #519 acceptance; retain EWT/Fano PROVISIONAL and B=0.1 |
| 4 | Resume partial-LONG-BUY protection recovery only after #495; preserve durable intent, exact inventory, fail-closed UNKNOWN and trusted reduce-only SELL invariants | `w2/partial-entry-protection-recovery-order-20261228` | #510 / #507 | PARKED until #495 disposition and explicit research-lead release |
| 5 | Complete immutable trial ledger and validation firewall; record every hypothesis including failed/null/synthetic-only trials; only completed paired eligible candidates may use selection partition | `w2/trial-ledger-validation-firewall-20261228` | #484 | After #495 and #507; no candidate comparison before acceptance |
| 6 | Review old agent/workflow documentation; retire #327 if fully superseded by #523, otherwise preserve only unmet requirements | `docs/agents-research-lead-worker-assignments-20261223` | #327 | After #523 has a final disposition and research lead confirms any remaining scope |

## Deferred / parked

| Task | Branch | PR / issue | Rule |
|---|---|---|---|
| Historical outcome-label extraction | `w2/c8-learning-labels-extraction-20261224` | #335 | P2 DEFERRED; preserve label and legacy-read semantics; no work until explicit reprioritisation |
| LONG-only order-construction cleanup | `w2/long-only-order-builder-20261225` | #359 / #345 | P2 DEFERRED; no SHORT strategy; preserve historical SHORT readers; no work until explicit reprioritisation |

## Dependencies and acceptance

- #521 precedes #519; #519 precedes #495.
- #495 precedes #507/#510; #507 and #495 both precede #484.
- #523 is a research-lead-owned control-plane PR, independent of the product-code queue, but #327 disposition depends on its final outcome.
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
