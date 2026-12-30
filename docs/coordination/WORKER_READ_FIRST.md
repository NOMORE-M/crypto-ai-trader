# Worker read-first and execution protocol

> **BOUNDED CLOSEOUT RELEASE (30 December 2026):** Owner authorization releases W1 PR #521 on its existing W1 branch and W2 PR #519 on its existing W2 branch. Read current `AGENTS.md` and `docs/coordination/CONTINUE.md` for the exact limited tasks. No new workstream, unrelated PR, branch, issue, handoff, worktree, feature or research. W1 and W2 may commit only to their named existing branches and sync current main normally without force-push. W1 does #521 only; W2 does #519 only. PR #510 remains parked and untouched until #519 is decided and the lead explicitly releases it. Each worker owns its own PR lifecycle: it may reopen a closed-but-unmerged PR while its task remains explicitly released; if its head branch was deleted, restore it from the PR's recorded exact head SHA and verify the remote ref before continuing. Reopening/restoring does not waive any acceptance gate. Workers may mark their own PR ready and squash-merge without extra lead approval once every AGENTS section 6 condition passes on the exact current head. Pin the merge to the tested SHA, verify the merge commit is on main, then delete the source branch remotely and locally and remove only the worker's completed worktree. The merged PR record remains permanent audit history and cannot be deleted or reopened. Never merge on a failed, stale, moved or incomplete result; report blockers to the research lead. Workers may ask the owner to run one exact, SHA-pinned validation/recovery/deletion command on the connected VM when they lack permission. No repetitive READ-FIRST/status comments.


> **CLOSEOUT / LIFECYCLE BOUNDARY:** The current bounded release remains limited to #521 and #519; #510 remains parked until explicitly released. Do not use historical queue wording to start unrelated tasks. During the closeout, workers may perform lifecycle actions only on their own lane's PR/branch: reopen a closed-but-unmerged PR only when its task is currently released, restore a deleted head branch from the PR's exact recorded SHA, and delete the source branch after a successful merge is verified on main. Do not reopen merged PRs. Keep the GitHub PR record as the permanent audit trail. Do not delete `main`, `vm-results`, another worker's active branch or evidence. If the owner must run a branch command, request one exact, bounded command with the expected SHA and a stop condition. This boundary takes precedence over historical freeze language and auto-advance rules.


**Applies to every W1 and W2 task, continuation, handoff, review and follow-up. No exception.**

This protocol is mandatory. It supplements `AGENTS.md`; it does not replace it. If any instruction conflicts, follow this precedence: safety and frozen model contract in `AGENTS.md` → current task-specific research-lead comment → active issue body → `docs/coordination/CONTINUE.md` → worker coordination notes → historical material. Ask no one to resolve a conflict that can be resolved from those sources; record the interpretation and continue safely.

## 1. Read before doing anything

At the start of **every new task and every continuation**, and again whenever the task order or scope changes, fetch current `main` and read all of the following before editing code, docs, tests, PR metadata or reports:

1. The complete current `AGENTS.md`, including the mission, safety rules, lane ownership, task loop, validation requirements, and final-report format.
2. The complete current `docs/coordination/CONTINUE.md`, especially the latest checkpoint and the active queue.
3. Your own coordination file (`docs/coordination/W1.md` or `W2.md`) and the other worker's coordination file for handoff context only.
4. The active issue body, active PR body, and **all research-lead comments added since your last checkpoint**, newest first. Read linked technical specifications and every handoff addressed to your lane.
5. Your own latest report only: W1 reads only `VM Results W1.txt`; W2 reads only `VM Results W2.txt`. Never read or infer from the other worker's report.
6. Current remote refs: main SHA, your branch SHA, PR base SHA, ahead/behind comparison, PR draft/open/mergeable state, and the latest commit list. Do not treat a chat summary, stale README paragraph or older comment as current state.

If a required source cannot be fetched, record exactly which source is unavailable. Do not silently skip it, infer its content, or claim the read-first gate passed.

## 2. Prove that the instructions were read

**During the cleanup freeze, do not post a checkpoint or status comment.** The freeze notice and canonical ledger are the checkpoint; another comment would add noise.

Outside a freeze, before the first change in a newly released task, post one short **READ-FIRST CHECKPOINT** on the existing issue or PR. Include:

- worker lane and active branch;
- current main SHA, branch SHA, PR base SHA, and ahead/behind state;
- the current numbered task order, with DONE / ACTIVE / BLOCKED status;
- relevant frozen-contract restrictions;
- the exact own-worker report run ID and tested SHA, or `UNAVAILABLE / NOT APPLICABLE`.

Do not post duplicate checkpoints for the same task and unchanged refs. Update the existing checkpoint comment where possible; add a new checkpoint only when the task or material refs actually change. A checkpoint is not a permission request. Continue only when the current `AGENTS.md` and `CONTINUE.md` explicitly show that work is released.

## 3. Execute the whole assigned work order; do not stop after one subtask

The lead's numbered work order is a sequenced work package, not a one-ticket stop signal.

- Complete each numbered item in order on the existing lane branch, including its implementation/design, tests, documentation, issue/PR status and required handoffs.
- After completing one item, start the next unblocked item in the same work order without waiting for another prompt.
- If an item is technically blocked, write the exact reproduction/evidence, file and line (where applicable), impact, owner and handoff. Then continue with the next independent item in your own queue. Never use “waiting for Worker 1/2” as a status.
- Do not start a new branch or take work from the other lane unless the lead explicitly changes the lane assignment.
- Do not repeat a completed item. Check the commit history and current evidence first.
- Do not mark an item DONE merely because code was committed, tests were added, a PR exists, or another worker reports a result. Apply that item's complete acceptance gate.

A task is complete only when every unblocked item in the current work order is either accepted/DONE or explicitly handed off as BLOCKED with evidence, and the final report records the remaining queue. A worker must not end after the first easy subtask while later assigned work remains.

## 4. Mission lock — improvement, not more signals

The objective is to identify genuine **sudden upward Spot surges earlier**, at a lower/better entry price, with fewer false alerts and better calibrated predictions. The objective is not to increase alert volume, feature count or indicator count.

- Do not add production indicators, feature columns, model heads, labels, horizons, warning types, candidate signals or schema fields under this protocol.
- First improve the calculation, episode-level evaluation, point-in-time availability, calibration, warning policy, entry/actionability evidence, costs and false-alert control using the frozen contract.
- A proposed new indicator remains a research hypothesis only. It cannot enter production or expand the frozen schema unless a pre-registered, matched, disjoint out-of-sample comparison proves **incremental** benefit over the current baseline on the same physical episodes, with the same false-alert budget, and reports earlier lead, lower EQ / better entry, fewer false alerts, recall, calibration and after-cost actionability. It must not win by generating more alerts or changing event definitions.
- Synthetic tests establish implementation correctness only. They are not evidence of market lift, predictive value, better entries, profitability or readiness.
- Preserve every frozen definition, split, episode identity, label, horizon, strict availability bound, false-alert family budget and actionability rule. Do not tune on validation/test data or reopen sealed sets.
- No market-data capture/backfill, owner data/runtime/store access, training, calibration fitting, threshold/candidate selection, promotion, testnet or live activity unless separately authorised by the existing gate. Live trading remains locked.

## 5. Evidence and validation discipline

For every implementation or calculation change:

1. State the question and the baseline being improved. Explain why it could improve early warning, entry EQ or false-alert control without increasing signal count.
2. Write the exact mathematical definition, units, temporal availability, edge cases, missing-data behaviour and invariant before coding.
3. Add focused synthetic/property tests for both positive and adversarial boundary cases. Keep research helpers out of production routing.
4. Run the required focused checks and the full owner-VM validation process when required. Record exact commands, exit codes, counts, run ID, branch, expected SHA and actual SHA.
5. Separate focused PASS, same-run baseline comparison, global repository result and acceptance. Never let one substitute for another. Preserve FAIL as FAIL; no baseline waiver or “green” wording without evidence.
6. For a docs-only change, identify the exact changed paths and code/test-tree comparison. State whether existing code validation is inherited or whether a new exact-head run is required.
7. Report market evidence only with the frozen splits, physical episode support, period, sample size, costs, baselines and uncertainty. Otherwise say `NOT_EVALUABLE`.

Never fabricate test output, worker progress, VM results, market rows, references, commits or acknowledgements. If a command cannot be run, state why and what remains unverified.

## 6. Standard task packet and communication

Every new lead work order must use this structure so the workers can execute it without another prompt:

1. **Mission and non-goals** — repeat the surge objective and the no-more-signals lock.
2. **Current checkpoint** — main/branch/base SHAs, PR state, latest own report run and its tested SHA.
3. **Read-first requirement** — link this file and name the documents/comments/reports to reread.
4. **Ordered multi-task queue** — numbered tasks, dependencies, exact deliverables, and which later tasks can proceed if an item blocks.
5. **Acceptance gates** — exact files, tests, commands, expected evidence and what is NOT accepted.
6. **Safety / no-touch boundary** — market data, splits, production, training, promotion and live restrictions.
7. **Handoffs / communication** — who owns each dependency, exact handoff format and issue/PR location.
8. **Final report** — completed, blocked, commit SHAs, changed paths, exact test evidence, limitations and next task.

Keep one canonical active issue per workstream and one active implementation branch per worker. Put full technical requirements in the issue body; put changes in the newest lead comment; put cross-worker sequencing in `CONTINUE.md`. Link the same task packet from the issue and PR. Do not split identical instructions across multiple chat messages with conflicting wording.

## 7. Required end-of-task report

Post one final checkpoint on the active issue/PR and update your coordination file and the continuation ledger. Include:

- lane, branch, PR and exact head SHA;
- numbered work-order items marked DONE / BLOCKED / NOT STARTED, with evidence;
- commit SHAs and changed paths for each item;
- tests/commands, exit codes, counts, exact VM run ID, expected/actual SHA and baseline/global status;
- bugs found/fixed with file:line, cause, impact and proving test;
- handoffs sent/received and any exact blocker;
- research sources used and what they changed (or `research paused / none used`);
- market results with support and uncertainty, or `NOT_EVALUABLE`;
- remaining risks and the next unblocked task;
- PR state and whether merge criteria are satisfied.

Do not merge until the existing `AGENTS.md` merge and exact-head validation rules are satisfied. Do not delete an active source branch before final disposition. After a verified merge, delete that worker's source branch remotely and locally as directed by `AGENTS.md`; never delete `vm-results` or worker evidence.
