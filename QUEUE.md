# Global AI Work Queue

This is the global ordering index. Detailed role/task ownership and resume state live only on the member identity branches.

## Active now

| Member | Active task | Implementation branch | PR | State |
|---|---|---|---|---|
| W1 | Project-wide quality repair, including scorecard and runner fixes | `w1/early-warning-actionability-scorecard-20261228` | [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521) | ACTIVE |
| W2 | Project-wide quality repair, including Q_t evaluator and all W2-lane defects | `w2/qt-evaluator-post-collection-fixes-20261228` | [#519](https://github.com/NOMORE-M/crypto-ai-trader/pull/519) | ACTIVE |
| Research lead | AI repository efficiency and Git structure refactor; verify PR #523 | `ai/repo-efficiency-20261230` | [#523](https://github.com/NOMORE-M/crypto-ai-trader/pull/523) | VALIDATING |
| Reviewer | Stand by; independent review only when assigned | `ai/member/reviewer` | — | STANDBY |
| Owner | Product direction, priority and material risk authorization | Human role | — | AVAILABLE |

## Next tasks (strictly sequential per worker)

| Member | Order | Task | Branch | PR | Activation condition |
|---|---:|---|---|---|---|
| W1 | 2 | Reconcile current-main agent/workflow documentation; preserve current policy | `docs/agents-research-lead-worker-assignments-20261223` | #327 | #521 reaches DONE or explicitly retired |
| W2 | 2 | Behavior-preserving historical outcome-label extraction / quality repair | `w2/c8-learning-labels-extraction-20261224` | #335 | #519 reaches DONE or explicitly retired |
| W2 | 3 | LONG-only order-construction cleanup / quality repair | `w2/long-only-order-builder-20261225` | #359 | #335 reaches DONE or explicitly retired |

## Parked

| Task | Branch | PR | Rule |
|---|---|---|---|
| Partial-entry protection recovery | `w2/partial-entry-protection-recovery-order-20261228` | #510 | PARKED. Do not advance unless a fresh failure is traced to this scope and the owner explicitly releases it. |

## Scheduling rules

- Do not start a queued task until the preceding task has a recorded final disposition.
- A task may be marked DONE only after merge or explicit retirement with evidence and a disposition.
- A worker may mark its current task BLOCKED only with exact diagnostic, reproducer, owning dependency and safe work that continues.
- Keep the queue here short. Role-specific task packet and next steps belong on that member's branch.
- The owner may change priority at any time; record the change here and in the affected member state.
