# Shared Dependency Register

This file is **not** a member task queue. It contains only cross-member dependencies, shared governance gates and programme-wide sequencing decisions.

## Sources of truth

- A member's identity, active task, queued tasks, task status and handoff live only on that member's `ai/member/<id>` branch.
- The canonical issue/PR contains technical scope, acceptance criteria and implementation discussion.
- `ai/team:TEAM.md`, `TEAM.json` and `POLICY.md` contain shared roster, role relationships and collaboration rules.
- This register records only dependencies that cross roles/members or change shared programme ordering. Never copy worker-1's task list here.

No open PRs were returned by the live repository-wide PR inventory on 2 January 2027. Refresh before acting; this line is an audit snapshot, not a continuing assertion.

## Shared gates

| Gate | Current disposition | What changes the gate |
|---|---|---|
| #94 — point-in-time quote evidence | OPEN / NOT ACCEPTED. Stage A HOLD; Stage B BLOCKED. | New owner-approved data-readiness decision and explicitly scoped task authorization. No capture, owner-data diagnostics, replay, training or economic evaluation by implication. |
| #347 — exact historical eligible cohort | CLOSED; zero admitted historical exact ordinary-crypto Q_t rows. | New independently substantiated primary-source evidence and a fresh research-lead cohort decision. No empty-to-nonempty inference. |
| #376 — TOWNS runner trust governance | OPEN / GOVERNANCE HOLD; runner remains hard-locked. | Owner must approve trust root/issuer, key rotation/revocation, authoritative attestation location and atomic one-shot nonce authority. Worker must not invent these decisions. |
| #454 — sequential alert persistence | Synthetic falsification slice DONE in PR #527; issue remains OPEN for future separately authorized work. | Separate empirical or production release only after the relevant #94/#347 gates and a new preregistered task packet. |
| #486 — buy-pressure/price-response diagnostic | Synthetic formula contract delivered; empirical incremental value NOT_EVALUABLE. | One separately preregistered ablation after eligible-cohort admission and the data/validation gates. |

Preserve `B=0.1` unique false physical `q_episode_id` episodes per complete eligible-cohort UTC day. EWT/Fano remains PROVISIONAL; synthetic results do not establish real-world error control or market performance. Paper only; training disabled; live trading disabled.

## Branch hygiene policy

- Permanent refs to preserve: `main`, `vm-results`, `ai/team`, and all active member identity refs (`ai/member/owner`, `ai/member/research-lead`, `ai/member/worker-1`, `ai/member/reviewer`).
- Never create parallel member-status branches or extra coordination branches. New implementation work gets one task branch for the sole worker; shared policy changes go directly to `ai/team`.
- A task branch is eligible for deletion only after a merged PR or explicit retirement, no open PR, and confirmation that unique unmerged work has been archived or intentionally discarded. Branch ownership rules still apply: members delete only their own task branches.
- Closed-but-unmerged branches explicitly designated PRESERVED remain untouched until their owner/lead records a separate archive/disposal decision.
- `vm-results` is append-only and must never be cleaned up as a normal task branch.

### Live branch audit — 2 January 2027

The repository has 16 remote branches after the owner deleted one redundant W2 task ref (2 January 2027). The following are permanent refs: `main`, `vm-results`, `ai/team`, and the four active identity branches.

| Branch | Main comparison | Audit classification |
|---|---:|---|
| `ai/repo-efficiency-20261230` | 17 ahead / 9 behind | KEEP — PR #523 closed unmerged / retired; prior lead decision explicitly preserves branch and commits. |
| `docs/agents-research-lead-worker-assignments-20261223` | 9 ahead / 231 behind | KEEP — PR #327 closed unmerged / retired; prior lead decision explicitly preserves branch and commits. |
| `docs/agents-surge-only-mission-20261223` | 1 ahead / 234 behind | DELETE READY — old full AGENTS.md snapshot is superseded by current main, which expressly replaces earlier versions; no open PR. |
| `w2/bidirectional-surge-event-observations-20261225` | 20 ahead / 167 behind | KEEP — issue #377 is CLOSED / NOT PLANNED; lead comment `8120510330` explicitly preserves this exact scratch branch for historical traceability and prohibits resuming/using it. |
| `w2/closeout-pr420-fill-side-handoff-20261226` | 5 ahead / 146 behind | DELETE READY — docs-only follow-up to closed issue/merged PR #420; H-W2-to-W1-012 is implemented in merged PR #416; branch status text is stale; no open PR. |
| `w2/closeout-qt-labeler-fill-review-20261226` | 0 ahead / 138 behind | DELETED — owner executed SHA-leased remote deletion on 2 Jan 2027; output `[deleted]` and `ls-remote` absence check succeeded. Exact deleted head `06de1b29eb96f6954032f8c7464e422ceda9a6c4`. |
| `w2/d1-docs-status-20261225` | 1 ahead / 208 behind | DELETE READY — one stale documentation/status snapshot from 25 Dec; PR #348 is merged and current README/member control-plane records supersede it; no open PR. |
| `w2/family-false-alert-bound-stress-20261227` | 17 ahead / 96 behind | DELETE READY — superseded by merged #502 and current main versions of the same source, tests and research note; main contains all prior symbols plus later stress-grid/sensitivity coverage; no open PR. |
| `w2/review-w1-persisted-order-identity-20261225` | 2 ahead / 165 behind | DELETE READY — post-merge review is on main via PR #393; change record is byte-identical to main and main review has the later baseline; no open PR. |
| `w2/three-way-qt-calibration-split-20261227` | 29 ahead / 100 behind | DELETE READY — superseded by merged #500; research note is byte-identical to main and current main helper/tests retain the same public symbols with later refinements; no open PR. |

This audit records exact classifications. The owner has already deleted the single fully redundant `w2/closeout-qt-labeler-fill-review-20261226` ref. Six additional refs are marked DELETE READY with exact-head leases to prevent deleting moved refs. The explicitly preserved #377 scratch branch and the two closed-unmerged retained branches are not deletion candidates.

## Scheduling rule

Each member advances from its own `STATE.json` and handoff. The research lead updates this register only when a shared dependency, role boundary or programme-wide gate changes. A member's implementation queue is never duplicated here.
