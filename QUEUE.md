# Global AI Work Queue

There is exactly **one implementation worker**. All implementation tasks below are completed sequentially by `worker-1`; W1/W2 are legacy branch prefixes, not separate workers.

## Active now

| Role | Active task | Branch | PR | State |
|---|---|---|---|---|
| Sole implementation worker | Project-wide quality repair: finish the early-warning scorecard, whole-repository Ruff runner coverage and all W1-lane defects | `w1/early-warning-actionability-scorecard-20261228` | [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521) | ACTIVE |
| Research lead | Verify and complete the repository efficiency/control-plane refactor | `ai/repo-efficiency-20261230` | [#523](https://github.com/NOMORE-M/crypto-ai-trader/pull/523) | VALIDATING |
| Reviewer | Optional, read-only review only when assigned | `ai/member/reviewer` | — | STANDBY |
| Owner | Product direction, priority and material risk authorisation | Human role | — | AVAILABLE |

## Sole worker's sequential queue

| Order | Task | Branch | PR | Activation condition |
|---:|---|---|---|---|
| 1 | Finish current W1 project-wide quality repair and scorecard | `w1/early-warning-actionability-scorecard-20261228` | #521 | ACTIVE now |
| 2 | Take over Q_t evaluator/collection fixes and W2 quality defects; reconcile against current main | `w2/qt-evaluator-post-collection-fixes-20261228` | #519 | Only after #521 reaches DONE or explicit retirement |
| 3 | Review old agent/workflow documentation; retire PR if fully superseded by #523, otherwise preserve only unmet requirements | `docs/agents-research-lead-worker-assignments-20261223` | #327 | After #519; wait for #523 to merge first |
| 4 | Historical outcome-label extraction and quality repair, preserving label semantics and legacy reads | `w2/c8-learning-labels-extraction-20261224` | #335 | After #327 disposition |
| 5 | LONG-only order-construction cleanup, preserving historical SHORT reads | `w2/long-only-order-builder-20261225` | #359 | After #335 reaches DONE or explicit retirement |

## Parked

| Task | Branch | PR | Rule |
|---|---|---|---|
| Partial-entry protection recovery | `w2/partial-entry-protection-recovery-order-20261228` | #510 | PARKED. Do not advance unless a fresh failure is proven to belong to this scope and the owner explicitly releases it. |

## Scheduling rules

- Only the first task may be ACTIVE. All later tasks remain QUEUED.
- Never create a second worker or run two implementation branches concurrently.
- A branch may be prepared/read while queued, but no code edits, cherry-picks or validation runs start until activated.
- The worker may move to the next task without an owner prompt once the current task is merged or explicitly retired with evidence.
- A task is DONE only after acceptance, exact tested head, required evidence and merged/retired disposition.
- The owner may change priorities at any time; the research lead records the change here and in the affected worker state.
