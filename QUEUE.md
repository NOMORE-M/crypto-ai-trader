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
| #94 — point-in-time quote evidence | OPEN / NOT ACCEPTED. Option B approved; COHORT-B-001 DONE as source research on 2 Jan 2027. GRAM/USDT and AERO/USDT both INCOMPLETE; 0 candidates admitted. Stage A HOLD; Stage B BLOCKED. | New separately released public-source task must obtain exact first Spot 5m rows and demonstrably complete interval-wide event-history evidence. Do not infer admission from pair-opening notices or inaccessible archive URLs. No capture, owner-data diagnostics, replay, training or economic evaluation by implication. |
| #347 — exact historical eligible cohort | CLOSED; zero admitted historical exact ordinary-crypto Q_t rows. | New independently substantiated primary-source evidence and a fresh research-lead cohort decision. No empty-to-nonempty inference. |
| #376 — TOWNS runner trust governance | OPEN / GOVERNANCE HOLD; TOWNS-TRUST-001 released to worker-1 for offline implementation/tests only. Owner approved single offline root, protected host-local authority directory at /var/lib/crypto-ai-trader/evidence-authority/, and persistent owner-only emergency STOP (comments 8307675932 and 8307796981). Runner remains hard-locked. | Exact-head offline tests/VM validation and merge; then owner provisions protected host authority store, performs offline key enrolment/out-of-band pinning and verifies backup/rollback policy. Separate data-readiness and task attestations plus explicit run authorization remain required. No runner invocation. |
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

The repository has 10 remote branches after the owner deleted seven audited legacy task refs (2 January 2027). The following are permanent refs: `main`, `vm-results`, `ai/team`, and the four active identity branches.

| Branch | Main comparison | Audit classification |
|---|---:|---|
| `ai/repo-efficiency-20261230` | 17 ahead / 9 behind | KEEP — PR #523 closed unmerged / retired; prior lead decision explicitly preserves branch and commits. |
| `docs/agents-research-lead-worker-assignments-20261223` | 9 ahead / 231 behind | KEEP — PR #327 closed unmerged / retired; prior lead decision explicitly preserves branch and commits. |
| `docs/agents-surge-only-mission-20261223` | 1 ahead / 234 behind | DELETED — owner completed the SHA-leased batch removal; audited head `0dcbe5ffccdb89f8415588da57770c634c5b6a7a`; absent from live remote inventory. Old AGENTS.md snapshot was superseded by main; no open PR. |
| `w2/bidirectional-surge-event-observations-20261225` | 20 ahead / 167 behind | KEEP — issue #377 is CLOSED / NOT PLANNED; lead comment `8120510330` explicitly preserves this exact scratch branch for historical traceability and prohibits resuming/using it. |
| `w2/closeout-pr420-fill-side-handoff-20261226` | 5 ahead / 146 behind | DELETED — owner completed the SHA-leased batch removal; audited head `778ca8b5a0c8c72505e7599f0b53e8b5c34d31c4`; absent from live remote inventory. H-W2-to-W1-012 is implemented in merged PR #416; no open PR. |
| `w2/closeout-qt-labeler-fill-review-20261226` | 0 ahead / 138 behind | DELETED — owner executed SHA-leased remote deletion on 2 Jan 2027; output `[deleted]` and `ls-remote` absence check succeeded. Exact deleted head `06de1b29eb96f6954032f8c7464e422ceda9a6c4`. |
| `w2/d1-docs-status-20261225` | 1 ahead / 208 behind | DELETED — owner completed the SHA-leased batch removal; audited head `34626c1afbdee9079a2424feb047ab784154c791`; absent from live remote inventory. Stale documentation snapshot is superseded by merged #348 and current control-plane records. |
| `w2/family-false-alert-bound-stress-20261227` | 17 ahead / 96 behind | DELETED — owner completed the SHA-leased batch removal; audited head `aed3c461514ac5b0370fc2cb45dfa53a30756b97`; absent from live remote inventory. Superseded by merged #502 and later main stress-grid/sensitivity coverage. |
| `w2/review-w1-persisted-order-identity-20261225` | 2 ahead / 165 behind | DELETED — owner completed the SHA-leased batch removal; audited head `53f978aaee334178a55b16de2d2e9b2417cc4a3b`; absent from live remote inventory. Post-merge review is preserved on main via #393. |
| `w2/three-way-qt-calibration-split-20261227` | 29 ahead / 100 behind | DELETED — owner completed the SHA-leased batch removal; audited head `15b836f42966737dc8bb197da1cc2c845f4701f1`; absent from live remote inventory. Superseded by merged #500; current main helper/tests contain later refinements. |

This audit records exact classifications. All seven approved legacy task-ref removals are now complete: the owner first deleted `w2/closeout-qt-labeler-fill-review-20261226` at `06de1b29eb96f6954032f8c7464e422ceda9a6c4`, then completed the six-ref SHA-leased batch listed above. A fresh live GitHub branch inventory confirms all seven deleted refs are absent and the repository now has exactly 10 remote refs. The retained #377 scratch branch and the two closed-unmerged #523/#327 branches remain intentionally preserved. The later documentation-alignment task branch `ai/repo-efficiency-control-plane-20270102` is an authorised temporary eleventh ref while draft PR #528 is open; close it only after merge or explicit retirement.

## Scheduling rule

Each member advances from its own `STATE.json` and handoff. The research lead updates this register only when a shared dependency, role boundary or programme-wide gate changes. A member's implementation queue is never duplicated here.
