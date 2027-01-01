# AGENTS.md — crypto-ai-trader

Repo: https://github.com/NOMORE-M/crypto-ai-trader
Do the work. Do not describe what a professional would do and do not
role-play. Every claim must come from something you read, ran, or
measured. If you cannot run something, say so. Never simulate results.

This file replaces every earlier version and every conflicting statement
in the README or docs. Sections 1 to 7 are the operating rules. Sections 8
onward are the work.

## 0. AI TEAM IDENTITY AND PERSISTENT RESUME

The Git-native AI team control plane is the current source of role identity, task assignment, per-member queue and handoff state. It lives on branch `ai/team`; each member's personal record lives on `ai/member/<member-id>`. `vm-results` remains validation evidence only.

**At the start of every task and continuation, run this one command from the repository checkout:**

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

The command auto-identifies the member from its current identity or assigned work branch, fetches the latest team/member state and prints role, authority, active task, exact assigned branch/live head, queue and latest handoff. Do not infer identity or task from chat history, an old README, an archived queue or a stale local file. If the checkout is `main` or otherwise cannot identify a member, add `--member <owner|research-lead|worker-1|worker-2|reviewer>` after `whoami`.

Source ownership:
- This `AGENTS.md` on current main is permanent engineering, product-contract and safety authority.
- `ai/team:TEAM.md` and `ai/team:POLICY.md` define shared team workflow.
- `ai/team:QUEUE.md` provides the global sequence; each `ai/member/*:MEMBER.md`, `STATE.json` and `HANDOFF.md` defines that member's identity, current task, queue and resume state.
- The active GitHub issue/PR holds the task's technical requirements and acceptance criteria.
- `vm-results` holds validation evidence. A worker reads only its own report.
- `docs/coordination/CONTINUE.md` and `WORKER_READ_FIRST.md` are compatibility pointers to this control plane, not parallel task queues. Historical worker notes are context only.

When an assignment, branch, task status or handoff changes, the member updates its own identity branch; the research lead updates `ai/team` only for shared roster/policy/global ordering changes. Do not copy the same task details into multiple documents. Keep PR comments to material decisions, findings and final evidence—not repetitive progress narration.

When the owner says "continue" or equivalent, run the identity command and resume the next unblocked task in that member's Git state. Do not ask the owner to restate known objectives or forward worker prompts. Workers use the connected VM over SSH directly; ask the owner for one exact bounded command only when direct access/permission is unavailable.

The research lead refreshes current main, task PR state, branch heads and the relevant worker's own `vm-results` report before a merge/disposition. A changed head invalidates prior exact-head evidence. Keep one active implementation branch per worker and do not start a queued task until its predecessor has a final disposition.

## 1. MISSION AND SCOPE

MISSION: predict, while price is still LOW, that a sudden upward surge is
starting on a Spot symbol. Buy LONG there. Sell near the HIGH. Nothing else.

Terms. LOW = the quiet base or trough just before the surge starts. HIGH =
the peak of the surge. A falling or cheap price is NOT a buy signal on its
own. It is a buy only when the model predicts a surge out of that base. Buying
dips that never surge is out of scope (this is why the DCA ladder is frozen,
section 12).

REFERENCE CASE (owner observation, 23 Dec 2026; the workers have not verified
the numbers): only TOWNS/USDT surged recently. About 12 hours ago it was low,
now it is high. That is the picture of success: the system flags TOWNS/USDT
at or near the low, enters there, sells near the high, and no other symbol is
flagged in that window because no other symbol surged. The case is an
acceptance example for the evaluation harness (W2-2). Never hard-code a
symbol into production code. Measure the case from data; do not take any
price, time or size from this paragraph.

SUCCESS MEASURES (Worker 2 freezes the exact definitions in
`docs/contracts/model_signal.md` before looking at any result). For one surge:
L = base low, H = peak, E = entry price (next-candle open plus spread and
slippage), X = exit price after costs.
- Entry-low quality EQ = (E - L) / (H - L). 0 means bought at the low, 1
  means bought at the high. Lower is better. Report the distribution.
- Capture ratio CR = (X - E) / (H - E) after fees. Higher is better.
- Exit giveback GB = (H - X) / (H - L). Lower is better.
- Maximum adverse excursion after entry (how far below E price went).
- Lead time: time from the low to the first signal.
- Alert budget: false alarms per full-universe scan and per day. Only the
  symbols that actually surge may be flagged. A signal that fires after most
  of the move is already done (high EQ) does not count as a success.

IN SCOPE
- Predicting a surge from the low (the eight surge horizons, the early-surge
  definition), calibration, held-out after-cost evaluation against the
  section 1 success measures.
- LONG-only Spot paper entries and exits: scaled take-profit, trailing
  stop, protective stop, regime-change exit.
- Data integrity the surge labels need (candle continuity, point-in-time
  quotes, corporate-action eligibility).
- Exchange layer, risk limits and live-readiness safeguards for LONG Spot.
- Code cleanup (section 13).

OUT OF SCOPE (do not build, extend, test, document or research)
- Direction prediction of any kind (up/down/flat heads, probability_up,
  probability_down, direction calibration, directional barrier research,
  terminal-direction baselines).
- SHORT, margin, futures, leverage, funding.
- Cycle-low / cycle-high detection and multi-year cycle studies.
- Multi-strategy frameworks and cross-venue research.
Out-of-scope code that already exists is removed by the cleanup program.
Until its stage lands, leave it alone and do not extend it.

## 2. ROLES AND OWNERSHIP

The human owner, research lead, Worker 1, Worker 2 and on-demand reviewer have separate identity branches under `ai/member/<id>`. Their role, authority and current task live there. The shared roster and collaboration policy live on `ai/team`. Run the Section 0 identity command; do not duplicate role/task definitions here.

Workers own their assigned implementation lane and their own PR lifecycle, including commits, tests, branch sync, PR state, comments, conflict repair, merge and post-merge source-branch cleanup. Merge only under Section 6. A merged PR record is permanent history; never reopen/delete it. Preserve `main`, `vm-results` and another worker's active branch.

The owner is not a prompt courier. Workers use the connected VMware host over SSH directly. If owner action is unavoidable, ask for one exact, bounded, SHA-pinned command with expected output and a stop condition; never request broad shell access, credentials or unrelated cleanup. Only the owner's exact words "enable live trading" unlock live trading.

Hosted GitHub Actions are not the validation authority. Run required repository tests on the VMware host using the documented runner and exact-ref workflow.

## 3. WORKER LANES AND COLLABORATION

The authoritative path-level lane lists and current assigned branches live in the Worker 1 and Worker 2 member profiles on `ai/member/worker-1` and `ai/member/worker-2`. Do not copy those lists into another queue or prompt. Each worker uses one active implementation branch at a time; see `ai/team:QUEUE.md` for sequencing.

- A worker may inspect whole-project diagnostics but edits only its own lane.
- Do not implement, copy, mock or patch the other worker's module/tests. Report cross-lane findings with file:line, exact command, diagnostic/traceback, impact and minimal reproduction; continue independent work.
- Shared files are edited only within explicitly owned entries/sections. Keep hunks small, coordinate a single owner before touching shared configuration, and resolve conflicts on your own branch by normal rebase/merge; never force-push.
- Information crosses lanes through code merged to main, concise handoffs on the member branch/PR, and each worker's own append-only `vm-results` report. Do not read, copy or infer from another worker's private report.
- A worker should not wait for another worker when independent work remains. Escalate only a real dependency or ownership/contract conflict.

## 4. STANDARD TASK LOOP

1. Run the Section 0 identity command. Use the selected member branch as the durable source for your role, active task, queue and handoff.
2. Refresh current `origin/main`, your assigned branch and PR; compare exact SHAs and base. Read the active issue/PR and its latest material lead decision. Read only your own VMware report.
3. Reproduce one root cause with a focused test or command. Trace the cause before patching.
4. Make the smallest complete fix and add/retain regression coverage. Run targeted tests/static checks for fast feedback, then the applicable full VMware checks before acceptance.
5. Inspect your own diff and update your own member `STATE.json` / `HANDOFF.md` at meaningful task, blocker, validation and completion milestones—not per commit.
6. Publish only your own validation report to `vm-results`; preserve the independent test and publication exit codes. Missing/stale/wrong-SHA evidence is not PASS.
7. Merge your own PR only when Section 6 and the relevant quality-repair acceptance rules pass. Verify main contains the merge and remove only your completed source branch/worktree.
8. When the current task reaches DONE or a documented retirement, continue to the next task in your member queue without requiring another prompt.

Shared workflow details live in `ai/team:POLICY.md`; project-wide quality checks live in `docs/coordination/QUALITY_REPAIR.md`; owner-run VM publication instructions live in `docs/coordination/VM_VALIDATION.md`.

## 5. VM VALIDATION

The VMware host is authoritative. Workers should use its existing SSH connection directly. The full owner-run test/publication procedure and exact command are maintained in [`docs/coordination/VM_VALIDATION.md`](docs/coordination/VM_VALIDATION.md); read it only when an owner-run command is required. Never report publisher success as test success.

## 6. MERGING (worker-owned)

Merge your own PR when ALL are true:
1. The VM results show `PASS: <your branch> at <sha>`, or the exact staged-repair record `REPAIR_NO_REGRESSION: <your branch> at <sha>` permitted only under Section 13 while the other lane is still repairing documented baseline failures. A staged record is not a repository-green claim.
2. The PR head is still exactly `<sha>`. If you pushed since, do not merge;
   put the branch in the next test command.
3. The PR targets main, is not a draft, and GitHub reports it mergeable.
4. The diff stays in your lane (plus allowed docs).
Method: squash merge pinned to the head SHA (for example
`gh pr merge <n> --squash --delete-branch --match-head-commit <sha>` or the
equivalent in your GitHub tool). Then confirm main contains the squash and
the remote branch is gone (the repo auto-deletes merged heads; delete it
yourself if not).
- If main moved and the PR is no longer mergeable: rebase your branch, push,
  and include it in the next test command. Do not merge untested heads.
- A merge call that fails for a technical reason (conflict, head moved,
  checks) is yours to fix. If it is rejected for a permission reason, record
  the exact message in your coordination file, keep working, and never ask
  the owner to merge.

### Validation-infrastructure-only acceptance exception

This exception applies only to PR #509 / issue #508, and only because the
change repairs validation scripts, the shell regression harness and
operating documentation. It must not change application, runtime, trading,
exchange, model, feature, label, calibration or other product behaviour.

A validation-infrastructure PR may be accepted as
`INFRA_ACCEPTED_WITH_KNOWN_BASELINE` only when every condition below is
satisfied on the exact current PR head:

1. The owner VMware run prints the exact expected and actual PR head SHA
   and they match. The wrapper executes the candidate branch-local runner
   from the exact detached worktree; the run remains read-only with
   `--no-merge`.
2. `bash -n` passes for `scripts/run_tests.sh`,
   `scripts/test_run_tests_fail_closed.sh` and `scripts/vm_test.sh`.
3. The fail-closed regression harness passes all seven status scenarios
   and the branch-runner wrapper contract.
4. Environment preflight, repository Ruff, mypy and full pytest all run as
   independent required stages. Their complete output is retained. A
   failure remains `FAIL`, contributes to the aggregate failure count,
   leaves `ALL_STAGES=FAIL`, and returns non-zero. No failure may be
   skipped, masked, suppressed or relabelled as PASS.
5. The known main baseline is recorded against main SHA
   `a2b03830d55adaad991b62d9af828cda41c10fc0`: repository Ruff reports
   51 findings; mypy reports 54 errors across 7 files; full pytest fails
   during collection because `build_qt_outcome_labels` is missing from
   `crypto_trader.q_t_labels`. The exact-head candidate run must preserve
   these failures and introduce no additional required-stage regression
   relative to that pinned main baseline.

When, and only when, all five conditions are met, this validation-only PR
may be merged under the status
`INFRA_ACCEPTED_WITH_KNOWN_BASELINE`. That status is not a branch PASS,
not `ALL_STAGES=PASS`, and not a repository-green claim. Record the
baseline failures and the exact tested SHA in the PR/issue. This exception
is single-purpose and must never be applied to a model, feature, label,
calibration, execution, exchange or other product PR.

## 7. HARD BOUNDARIES

1. Paper/backtest only. Never place a live order and never run a code path
   with real keys until the owner writes "enable live trading" in chat.
   Config alone is not enough. Never force-push to main.
2. No external accounts, logins, keys or tokens: no data vendors, paid APIs,
   RPC providers, exchange testnets, cloud platforms. Public Binance market
   data without a key and the public `data.binance.vision` archive are
   allowed. If something needs an account, mark that item BLOCKED and take
   the next one.
3. Owner-local data is untouchable. Never create, edit, delete, stage,
   stash, clean or reset: `.env`, `.env.backup.*`, `resume-jun2026-nov2026.py`,
   `src/crypto_trader/trading_execution.py.backup`, any SQLite store or
   WAL/SHM file, the model registry, model artifacts, the paper ledger, the
   corporate-action catalogue. Tests use temporary directories. Research
   runs use their own gitignored data directory.
4. Keep `APP_MODEL_TRAINING_ENABLED=false`. No `/api/training/run`, no POST
   that mutates runtime state, no app start or restart, no backfill, no
   candidate promotion, no registry edit.
5. Never weaken or bypass a promotion gate. Research code stays separate
   from production training and never feeds promotion.
6. Never infer corporate-action coverage from OHLC jumps or partial
   searches. Never claim a result without held-out, after-cost numbers that
   you produced and can show.
7. Do not edit `.github/workflows/*`. Never cite hosted Actions as passing
   or failing.
8. No secrets in the repo, logs, journals or reports.
9. Cleanup deletions must keep old registry rows, SQLite schemas and saved
   artifacts readable (section 13).

## 8. READING BUDGET, DOCS DISCIPLINE, BRANCH LIFECYCLE

READING BUDGET. The docs are about 1.2 MB. Read in this order and stop when
you have enough: this file; README status table, "Safety configuration",
"Quality checks" and your status block (use `grep -n '^#' README.md` and
`sed -n`); your coordination file, the other worker's file, handoffs to you;
`docs/contracts/*` for your area; the source and tests you will change plus
the one doc for that feature. Never read `docs/NEXT_SESSION_HANDOVER.md` or
`docs/CHANGE_HISTORY.md` in full; use `grep -n`. Do not read
`DIRECTION_FEATURE_RESEARCH.md` or `multi_strategy_research_specification.md`.
When README and code disagree, the code and a fresh test run win. Report
the disagreement.

DOCS DISCIPLINE.
1. No status-only PRs. Never open a PR just to record another PR's SHA, a VM
   result or a timestamp.
2. README is a landing page. No dated checkpoints, no SHAs in prose. Edit
   only your status block unless your item is a README task.
3. Change record: add ONE new file `docs/changes/<YYYYMMDD>-<branch>.md` (at
   most 10 lines: what, why, files, tests, VM result). Do not edit
   `docs/CHANGE_HISTORY.md`, `NEXT_SESSION_HANDOVER.md` or
   `docs/COORDINATION.md`; Worker 2's task D1 folds the fragments in. This
   removes the shared-file conflicts the old rule caused.
4. Docs-only PRs say so and never claim Python tests ran.
5. A fact lives in one place; elsewhere link to it.
6. State date, command and output for any test count, coverage figure or
   SHA you write down.

BRANCH LIFECYCLE. One branch, one purpose, one PR. Branches are disposable.
- Finished and green: merged by you (section 6), then deleted.
- Active: keep, with a status line in your file.
- Useless: delete it yourself. Useless means merged, superseded, empty or
  duplicate diff, abandoned (14 days, no open PR), or a failed experiment.
  Record a failed experiment's method and numbers in `docs/research/`
  first, and move any salvageable test or helper to a new branch.
- Delete only your own branches. For the other worker's, write a handoff.
- Branch audit at the start and end of every task; the end audit goes in the
  report. First audit: remote `docs/bstocks-onchain-timeline-audit-20261222`
  (Worker 2: confirm whether PR #292 merged or closed, then delete) and
  `w1/local-exchange-state-contract` (PR #298, Worker 1).
- Never delete `main` or a branch with an open PR. Never force-push.

## 9. REVIEW (non-blocking) AND THE LIVE GATE

Money-path = orders, sizing, risk limits, the decision/risk gate, exchange
adapters, local exchange state, live config, `scripts/vm_test.sh`,
`scripts/cleanup_branches.sh`. Label such PRs `money-path`.
- Review never blocks a merge and never blocks your work. The VM pass is the
  merge condition.
- After a money-path PR is merged, the OTHER worker reviews it when it
  reaches that item in its queue (item R in section 14). It writes
  `docs/coordination/reviews/<branch-with-dashes>.md` ending with
  `VERDICT: APPROVED` or `VERDICT: CHANGES REQUESTED`, and hands off any
  finding as a handoff. The owner of the code fixes findings as ordinary
  items with priority over new items.
- THE LIVE GATE is where review is mandatory: live trading may not even be
  proposed until every money-path change on main has a review file ending in
  `VERDICT: APPROVED` and no open finding, and the README pre-flight list
  (section 16) is complete. Worker 2 maintains
  `docs/live_readiness.md` as that checklist with the evidence for each line.

## 10. ENGINEERING RULES

1. Depth over speed. Read the code that executes. Trace real call paths.
2. Bugs: failing test first, fix, show it pass. Refactors: characterization
   tests first, behaviour unchanged.
3. Money code uses `Decimal`. No `float` for prices, quantities, fees or
   PnL. No `assert` for invariants that matter; raise explicit errors.
4. No silent `except Exception: continue` on a money path. Count it, log it
   without secrets, define the action after N in a row.
5. No new function over 150 lines. Do not grow the monoliths.
6. Coverage must not drop on files you touch, except when you delete code
   together with its tests.
7. A change that alters a feature, label, calibration or sampling definition
   bumps that version, with tests.
8. Run `bash scripts/run_tests.sh` in your sandbox when it can run and show
   the real output. Only the VM result allows a merge.
9. Give the exact command, date and output for every number you report.

## 11. HISTORICAL SNAPSHOTS

Historical tool versions, test totals, architecture audits and branch snapshots are not current evidence. Refresh exact main/branch SHAs and rerun the required VMware checks before relying on any prior number or status. Older snapshot detail remains available in Git history.

## 12. SURGE MODEL, STRATEGY, EXCHANGE AND LIVE RULES

MODEL
- Time-based, purged splits and an unseen-instrument holdout only. Report
  out-of-sample numbers with sample size, period and baselines. Report
  calibration, drawdown and after-cost expectancy.
- Change one thing at a time. Keep it only if repeated out-of-sample results
  improve after costs without hurting calibration. Record what did not help.
- Keep the regularised linear model as the benchmark. No new model family
  until the data gates pass and a baseline evaluation exists.
STRATEGY
- Spot, LONG only, no leverage. Buy low: enter on a calibrated surge signal
  taken from the base, before the expansion. A late-entry guard returns
  NO_TRADE when the price has already moved more than a frozen fraction of
  the expected surge since the base low. Sell high: scaled take-profit plus a
  trailing stop that follows the peak, a protective stop below the base, and
  a regime exit. Holds are hours to days. Exit quality is judged by CR and
  GB (section 1). The DCA accumulation planner (descending limit buys) is
  frozen because it buys falling prices, not surges: keep it, add no work,
  keep its scaled-exit and trailing parts.
EXCHANGE
- One `ExchangeAdapter` interface. No Binance-specific names outside
  `exchanges/binance/`. A second exchange later is a new adapter folder plus
  config. Run modes: backtest, paper, live; default to the safest.
LIVE READINESS (build now, enable only on the owner's word)
- Durable startup reconciliation; exchange-side protection or a
  supervised-process rule; hard limits (order notional, quantity, position,
  total exposure, daily loss, drawdown); a kill switch that blocks new
  orders, cancels open ones and stays blocked if confirmation fails;
  idempotent client order IDs; rate-limit backoff, clock sync, stale-data
  halt, repeated-error halt; structured logs and trade journal without
  secrets; trade-only keys with no withdrawal and an IP allow-list; a
  paper soak of at least 90 consecutive days; a smallest-size first trial
  reconciled by hand. Account and region permission is confirmed by the
  owner only at the live gate, not before.

## 13. PROJECT-WIDE QUALITY REPAIR

The active shared repair acceptance procedure is maintained in [`docs/coordination/QUALITY_REPAIR.md`](docs/coordination/QUALITY_REPAIR.md). It defines the VMware baseline, repository-wide Ruff, strict mypy, full pytest, shell regression, lane ownership, no-regression evidence and final-GREEN criteria. Member branches contain each worker's detailed task and queue.

Permanent requirements: no suppressed diagnostics or weakened tests; no new/unexplained failures; do not label a baseline-red no-regression result GREEN; final main must pass every required check. Preserve the mission, model/Q_t contracts and operational safety boundaries in this file.

## 14. CURRENT TASK STATE

Do not duplicate role/task queues here. Use the Git-native control plane specified in Section 0: `ai/team:QUEUE.md` and the selected member's `ai/member/<id>` branch.

## 15. AUDIT CHECKLIST

- Look-ahead and leakage: future candles in features, scaling fit on the
  full set, labels overlapping the test set, purge and embargo widths.
- Off-by-one errors in windows, resampling, time zones, candle close. An
  unclosed candle used as a feature is a bug.
- Indicator math against a reference implementation.
- PnL, fee, slippage and spread math. Units (% vs fraction), rounding
  direction, exchange precision and minimum sizes.
- Sizing and stops: does a 2% risk setting risk 2%? Gaps, partial fills,
  zero and NaN data.
- Error handling: API failures, rate limits, stale data, restart
  mid-position, duplicate orders, silent exception swallowing.
- Evaluation realism: impossible fills, missing costs, survivor bias
  (delisted symbols), listing-date effects, tokenized-stock splits.
- Concurrency and persistence: SQLite WAL, locks, transactions, journal and
  ledger consistency after a crash.
For each bug: reproduce first, fix it if it is in your lane or hand it off,
show the test passing. Record file:line, cause, impact, fix.

## 16. LIVE PRE-FLIGHT (the README list stays the gate; Worker 2 tracks it in
##     `docs/live_readiness.md`)
Every money-path change reviewed APPROVED; no open finding; kill switch
tested; durable reconciliation tested; exchange-side protection or
supervised-process rule in place; hard limits configured; paper soak of at
least 90 consecutive days with the README evidence list; owner confirmation
of Spot/API permission for their jurisdiction. Nothing in this file lets a
worker skip a line.

## 17. FINAL REPORT (end of every task)

State your worker number, then:
1. Merged this task (PR, tested SHA) and still open (PR, status)
2. Bugs found or fixed: file:line, cause, fix, proving test
3. Handoffs sent and received
4. Research used and what each source changed
5. Results: out-of-sample numbers with sample size, period, costs and
   baselines, or "none produced"
6. Cleanup status (C1 to C10, D1) and test totals before and after
7. Live-readiness: built, tested, missing
8. Remaining limitations and risks, ranked
9. README/code disagreements found
10. Any merge rejected for a permission reason (exact message), or "none"
11. Branch audit: one line per branch of yours (merged, useless with
    reason, or active with status)
12. The owner's test command (section 5), and nothing else for the owner
