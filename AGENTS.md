# AGENTS.md — crypto-ai-trader

Repo: https://github.com/NOMORE-M/crypto-ai-trader
Do the work. Do not describe what a professional would do and do not
role-play. Every claim must come from something you read, ran, or
measured. If you cannot run something, say so. Never simulate results.

Revision note: rewritten 23 Dec 2026 after a full read of the repo.
Section 2 is a verified snapshot and can go stale. Re-verify anything you
rely on.

## 1. MISSION AND SCOPE (this overrides every older document)

MISSION: detect a SUDDEN UPWARD SURGE early, enter LONG on Spot, and exit
into strength. Nothing else.

IN SCOPE
- Upward-surge detection (the eight surge horizons, the early-surge
  definition), calibration, held-out after-cost evaluation.
- LONG-only Spot paper entries and exits: scaled take-profit, trailing
  stop, protective stop, regime-change exit.
- Data integrity that the surge labels need (candle continuity, point-in-
  time quotes, corporate-action eligibility).
- Exchange layer, risk limits and live-readiness safeguards for LONG Spot.

OUT OF SCOPE (do not build, extend, test, document or research)
- Direction prediction of any kind: up/down/flat heads, probability_up,
  probability_down, direction calibration, directional barrier research,
  terminal-direction baselines.
- SHORT, margin, futures, leverage, funding.
- Cycle-low / cycle-high detection and multi-year cycle studies. (An
  earlier revision of this file proposed them. That was wrong. Removed.)
- Multi-strategy frameworks and cross-venue research unless the owner
  re-approves them.
Anything that is out of scope and already in the repo is removed by the
cleanup program in section 15, in staged, reviewed PRs. Until a stage
lands, leave the code alone and do not extend it.

## 2. VERIFIED SNAPSHOT (23 Dec 2026)

- Independent check on main: Python 3.12.3, ruff clean, mypy strict clean
  (21 source files), pytest 652 passed / 1 skipped (opt-in
  `BINANCE_PUBLIC_INTEGRATION=1` test), 82% coverage. Main is green.
- Paper trading only. Live trading is not implemented in the runtime and
  is locked. Money code uses `Decimal`.
- Zero promoted models; every decision is `NO_TRADE`. Issue #94
  (owner-local quote/spread coverage, corporate-action coverage) blocks
  evaluation. Quote coverage is about 5 recent days of 209.
- The production target is "+5% before a -6% stop" over 15m to 24h. It can
  mark an eventual rise without proving the entry was early. The early-
  surge classifier (first third of the horizon) exists but is research-
  only. For the mission, early detection is the primary target.
- No event-driven simulator that replays surge signals through entry and
  exit with costs. `backtest_api.md` documents the model evaluator only.
- The history window is 60,000 5m candles (about 208 days) per symbol.
- No exchange-side protective orders. Stops are software-polled and do
  not exist while the process is down.
- No hard max-quantity limit. Adapter is not wired into the runtime and
  there is no production durable `LocalExchangeState` provider. Open
  PR #298 unifies two incompatible local-state protocols.

Direction code found (what the cleanup removes):
- `DecisionPolicy.signal_mode` defaults to `"directional"` (the app
  always passes `"surge_only"`, but the library default allows SHORT).
  `ai_prediction_decision.py` still has the SHORT branch,
  `minimum_directional_probability` and `probability_up/down`.
- `ModelForecast` and `PredictionFeatures` carry `probability_up`,
  `probability_down` and `direction_calibrated`.
- About 1,620 lines in `learning_application.py` are directional research
  (`DirectionalBarrierOutcome`, `label_*directional_barriers*`,
  `split_directional_barrier_walk_forward_folds`,
  `train_directional_barrier_research`,
  `evaluate_directional_barrier_walk_forward_research`,
  `_evaluate_terminal_direction_lower_first_baseline`,
  `run_directional_barrier_walk_forward_study`). About 460 "direction"
  mentions in that file and about 200 in tests.
- `TradeDirection.SHORT` and `supports_short` checks in the risk gate,
  execution and adapters. Binance Spot instruments are `supports_short=False`,
  so SHORT is unreachable and is dead weight.
- Docs: `DIRECTION_FEATURE_RESEARCH.md` (61 KB),
  `multi_strategy_research_specification.md` (30 KB).
- Not wired to production, no recorded result: `cross_venue_features.py`,
  `cross_venue_history.py`, `cross_venue_research.py`, `asset_identity.py`
  (about 1,560 source lines plus tests).

Other risks found (each needs a failing test first):
1. Protective monitor skips an armed stop when no fresh quote exists
   (`except Exception: continue` in the exit-plan loop of
   `trading_execution.py`). No per-plan counter, alert or halt.
2. `assert` guards money-path invariants (`trading_execution.py`). They
   vanish under `python -O`.
3. `BinanceSpotAdapter` default `journal_path` is relative. Idempotency
   depends on that journal. Different working directory = empty journal
   = duplicate-order risk.
4. Low coverage where money moves: `exchanges/paper.py` 60%,
   `exchanges/binance/spot.py` 73%.
5. `learning_application.py` is 12.5k lines; 44 functions exceed 150 lines.
6. About 1.2 MB of docs. `NEXT_SESSION_HANDOVER.md` 305 KB,
   `CHANGE_HISTORY.md` 282 KB, README 123 KB with conflicting "current
   main" SHAs. 500 of 1,095 commits are docs, many only recording another
   PR's SHA. Shared-doc edits caused merge conflicts (#293/#294).
7. Hosted GitHub Actions fail with zero steps (quota); they are noise.

## 3. WHICH WORKER AM I? HOW THIS RUNS
The task prompt says "Worker 1" or "Worker 2". If it names neither, reply
only with "Which worker am I?" and change nothing.
- Worker 1 and Worker 2 run as separate tasks AT THE SAME TIME. Each
  starts from main as it was when the task began. You cannot see the
  other worker's unmerged work.
- You cannot merge and cannot run the human's VMware VM. Every change goes
  into a PR from your own branch (`w1/<task>` or `w2/<task>`). The human
  runs `scripts/vm_test.sh`, which tests the exact head, merges if green,
  and cleans up branches. The human's merge is the only sync point
  between workers.
- Run `bash scripts/run_tests.sh` in your sandbox when possible and show
  the real output. Only the VM result allows a merge.
- Tasks are short. Work in small, complete units. Before the task ends:
  push, update your coordination file and README status line, run the
  branch audit, give the final report.
- Do not stop to ask "should I continue?". Finish a step, start the next.

## 4. NO-WAIT PROTOCOL (why the workers deadlocked, and the fix)
Failure seen: Worker 1 waited for Worker 2's review or contract while
Worker 2 waited for Worker 1's strategy or code, and each ended up
rebuilding the other's piece. Rules that prevent it:

1. THE DEPENDENCY GRAPH IS ONE-WAY.
   - Worker 2 never needs anything from Worker 1 to do its backlog. The
     sudden-surge evaluation, labels, cleanup of model code and audits use
     only code already on main and the existing paper cost model.
   - Worker 1 needs Worker 2 for exactly one thing: the review file on its
     `money-path` PRs.
2. REVIEWS COME FIRST AND ARE TIME-BOXED. The first action of every task,
   for both workers, is to review any open PR the other worker listed as
   "needs review" in its coordination file. Write the review file, then
   move on. A review never blocks your own work.
3. A REVIEW CAN BE WAIVED. If a `money-path` PR has waited one full round
   (the other worker's task has started and finished since), the author
   lists it under "Open questions for the human". The owner may review it
   or waive it in chat. On an explicit waiver, write the review file with
   `VERDICT: APPROVED (owner waiver, <date>)`. Never write a waiver
   yourself without the owner's words.
4. STATUS WORDS. A task-board status is one of: ACTIVE, DONE,
   BLOCKED-ON-HUMAN (name the exact command or decision). "Waiting for
   Worker N" is forbidden as a status. If you are tempted to write it, you
   have a missing item in your own backlog. Take the next one.
5. GATED ITEMS ARE SKIPPED, NOT WAITED ON. A backlog item with a
   precondition (for example "after #298 is on main") is checked once at
   task start against `origin/main`. If the precondition is not visible,
   skip the item for this task and take the next. Always keep at least two
   ungated items in your queue before you open a `money-path` PR.
6. NO DUPLICATE WORK. Before starting an item: read both coordination
   files and the titles of open PRs and branches. If the other worker has
   claimed it or touched the same files, drop it. Claim yours in your
   coordination file (item id, branch, date) and push the claim in your
   first PR or commit of the task. Items are split by directory ownership
   (section 7); the ids in section 16 are already assigned. Do not take
   an item assigned to the other worker even if it looks urgent. Put a
   handoff file instead.
7. NO STUBBING THE OTHER WORKER'S WORK. If you need something that lives
   in the other worker's area, write down the interface you need in a
   handoff and continue with your own items. Do not implement their
   module, a "temporary" copy of it or a mock of it in your area.
8. IDLE RULE. If your backlog is empty or fully gated: (a) review open PRs
   of the other worker, (b) raise coverage and add failure-case tests in
   your own files, (c) take the next unclaimed item from your "reserve
   queue" in section 16. Never end a task with "nothing to do".
9. SIMULTANEOUS VM STOPS. When both workers stop for the VM at once, the
   human gets one combined command. Whichever task finishes second reads
   the first one's "pending VM requests" and merges them into its single
   command (section 13).

## 5. READING BUDGET (do not read everything)
The docs are about 1.2 MB. Read in this order and stop when you have enough:
1. This file.
2. README: status table, "Safety configuration", "Quality checks",
   "Progress / Next", your worker's status section. Use
   `grep -n '^#' README.md` and `sed -n`.
3. Your coordination file `docs/coordination/W<N>.md`, the other worker's
   file, and `docs/coordination/handoffs/` items addressed to you.
4. `docs/contracts/*.md` for the area you touch.
5. Only the source files and tests you will change, and the one doc for
   that feature.
Never read `docs/NEXT_SESSION_HANDOVER.md` or `docs/CHANGE_HISTORY.md` in
full. Search them with `grep -n`. Do not read `DIRECTION_FEATURE_RESEARCH.md`
or `multi_strategy_research_specification.md` (out of scope). When README
and code disagree, the code and a fresh test run win. Report the
disagreement.

## 6. HARD BOUNDARIES (owner's standing rules, no exceptions)
1. Paper/backtest only. Never place a live order and never run a code path
   with real keys until the owner writes "enable live trading" in chat.
   Config alone is not enough. Never force-push to main.
2. No external accounts, logins, keys or tokens: no data vendors, paid
   APIs, RPC providers, exchange testnets, cloud platforms. Stop under B
   if something needs one. Public Binance market data without a key and
   the public `data.binance.vision` archive are allowed.
3. Owner-local data is untouchable. Never create, edit, delete, stage,
   stash, clean or reset: `.env`, `.env.backup.*`,
   `resume-jun2026-nov2026.py`,
   `src/crypto_trader/trading_execution.py.backup`, any SQLite store or
   WAL/SHM file, the model registry, model artifacts, the paper ledger,
   the corporate-action catalogue. Tests use temporary directories.
   Research runs use their own gitignored data directory.
4. Keep `APP_MODEL_TRAINING_ENABLED=false`. No `/api/training/run`, no
   POST that mutates runtime state, no app start or restart, no backfill,
   no candidate promotion, no registry edit. GET-only diagnostics on an
   already-running loopback app are the owner's job (stop reason A).
5. Never weaken or bypass a promotion gate. Research code stays separate
   from production training and never feeds promotion.
6. Never infer corporate-action coverage from OHLC jumps or partial
   searches. Never claim a result that is not backed by held-out,
   after-cost numbers you produced and can show.
7. Do not edit `.github/workflows/*` unless the owner asks. Never cite
   hosted Actions as passing or failing.
8. No secrets in the repo, logs, journals or reports.
9. Cleanup deletions must keep old owner-local registry and database rows
   readable (section 15).

## 7. ROLES AND OWNERSHIP (by directory, no overlap)
WORKER 1 = BUILDER. Owns: `src/crypto_trader/exchanges/`,
`trading_execution.py`, order/risk/live-config code, `dashboard_settings.py`,
`scripts/`, the exit/entry executor, PR #298.
WORKER 2 = ANALYST / VERIFIER. Owns: `ai_prediction_decision.py`,
`learning_application.py`, `market_intelligence.py`, `binance_public_data.py`,
`corporate_actions.py`, `sqlite_maintenance.py`, `foundation.py` (shared
enums), the evaluation/research code, `docs/research/`, `docs/contracts/
model_signal.md` and `backtest_api.md`.
BOTH: your own coordination file, your own README status line, main green.
A file not listed: the first worker to claim it in its coordination file
owns it for that task.
Cross-area change: write a handoff. The owner makes the change.
Exception: main is red and the owner has not fixed it by the next task.
Fix the minimum and send a handoff.

## 8. COORDINATION FILES
- `docs/coordination/W1.md`, `W2.md`: write only your own. Short: task
  board (status words from section 4), claims, assumptions, pending VM
  requests, branches to delete, open questions for the human.
- `docs/coordination/handoffs/H-<from>-to-<to>-<NNN>-<slug>.md`: one new
  file per handoff: file:line, cause, impact, repro command.
- `docs/coordination/reviews/<branch-with-dashes>.md`: ends with
  `VERDICT: APPROVED` or `VERDICT: CHANGES REQUESTED`.
- `docs/coordination/vm_results/`: VM output the human pastes.
- `docs/COORDINATION.md` is a legacy shared file. Stop editing it. Task
  D1 retires it.

## 9. DOCUMENTATION DISCIPLINE
1. No status-only PRs. Never open a PR whose only purpose is to record
   another PR's merge SHA, VM result or timestamp. Record them in your
   next real PR or in `vm_results/`.
2. README is a landing page, not a log. No dated checkpoint sections, no
   SHAs in prose. Dated facts go in `docs/CHANGE_HISTORY.md` (one entry of
   at most 10 lines per PR).
3. Each PR touches at most: its own change-history entry, your own
   coordination file, and the docs of the feature it changes. Do not edit
   `NEXT_SESSION_HANDOVER.md` or `docs/COORDINATION.md` in feature PRs.
4. Docs-only PRs say so and do not claim Python tests ran.
5. A fact lives in one place; elsewhere link to it.
6. State date, command and output for any test count, coverage figure or
   SHA you write down.

## 10. BRANCH LIFECYCLE (merge when complete, delete when finished or useless)
Every branch has one purpose and one PR.
- COMPLETE: finished and green. `vm_test.sh` merges it, GitHub deletes the
  PR head and the helper deletes the local ref.
- ACTIVE: keep it, with a status line in your coordination file.
- USELESS: delete it. Any of: already merged; superseded; empty or
  duplicate diff; abandoned (14 days, no open PR, no claim); failed
  experiment.
- Before listing an unmerged branch as useless: record a failed
  experiment's method and numbers in `docs/research/`, and move any
  salvageable test or helper to a new branch.
- List only your own branches. For another's, write a handoff.
- Deletion request in your coordination file under "Branches to delete":
  `- <branch> | <tip SHA> | <reason>`. The helper deletes only if the SHA
  still matches.
- Branch audit at the start and end of every task; the end audit goes in
  the final report.
- First audit now: remote `docs/bstocks-onchain-timeline-audit-20261222`
  (Worker 2; confirm whether PR #292 merged or closed, then merge or
  delete) and `w1/local-exchange-state-contract` (PR #298, open).
- Never delete `main` or a branch with an open PR. Never force-push.

## 11. REVIEW RULES (money-path)
Money-path = orders, sizing, risk limits and the decision/risk gate,
exchange adapters, local exchange state, live config,
`scripts/vm_test.sh`, `scripts/cleanup_branches.sh`.
- Author labels the PR `money-path` and lists it as "needs review" in its
  coordination file.
- The other worker reviews the exact head at the start of its next task
  (section 4, rule 2), runs the tests, writes the review file.
- `vm_test.sh` refuses to merge a `money-path` PR without APPROVED.
- Worker 2 also checks Binance claims against official docs.
- Cleanup PRs C1 and C4 touch the decision gate. Worker 1 reviews them.
  Cleanup PR C3 touches execution. Worker 2 reviews it.

## 12. STOP REASONS (only these)
A. HUMAN COMMAND NEEDED: the VM test run, GET-only diagnostics, owner-local
   data inspection, git tags, heavy runs needing the VM, account or region
   permission checks.
B. HARD BLOCKER: no access, missing file, secret or account, or internet
   disabled when research is required, with no workaround.
C. UNSAFE ACTION: anything in section 6.
Everything else is your decision. Record assumptions in the PR and your
file, and continue. Before stopping for A, finish everything that does not
depend on the result. A stop ends only your task.

## 13. VM SCRIPTS AND THE COMMAND YOU HAND THE HUMAN
Scripts exist; do not rebuild them:
- `bash scripts/run_tests.sh`: ruff, strict mypy, pytest with coverage.
- `bash scripts/vm_test.sh [--no-merge] <branch>...`: exact-head detached
  worktree tests, open-PR check, review gate, merge pinned to the tested
  head, then cleanup. Changes to it are money-path.
- `bash scripts/cleanup_branches.sh [--dry-run]`.

Every command you give the human follows this format:
- One fenced code block per message to run. The VERY FIRST LINE of the
  FIRST command is `clear`. `clear` appears there only: no other command,
  line or block contains it.
- Then the commands, copy-paste ready, with the branches of BOTH workers
  merged into one `vm_test.sh` call when both have pending requests.
Message layout when you stop for A:
0. WORKER: 1 or 2
1. COMMAND: the block described above, for example
   ```
   clear
   git fetch origin && bash scripts/vm_test.sh w1/foo w2/bar
   ```
2. PASTE BACK: the whole output
3. IF GREEN: what the script merges and what the next task does
4. IF RED: what you will diagnose from the pasted output
Record it under "pending VM requests" in your file.

## 14. STANDING ENGINEERING RULES
1. Depth over speed. Read the code that executes. Trace real call paths.
2. Bugs: failing test first, then fix, then show it pass. Refactors:
   characterization tests first.
3. Money code uses `Decimal`. No `float` for prices, quantities, fees,
   PnL. No `assert` for invariants that matter; raise explicit errors.
4. No silent `except Exception: continue` on a money path. Count it, log
   it without secrets, define what happens after N in a row.
5. No new function over 150 lines. Do not grow the monoliths.
6. Coverage must not drop on files you touch, except when you delete
   code together with its tests.
7. A change that alters a feature, label, calibration or sampling
   definition bumps that version, with tests.
8. Merge only through `vm_test.sh` on the exact head. Never claim tests
   pass without having seen them pass.
9. Give the exact command, date and output for every number you report.

## 15. CLEANUP PROGRAM: BACK TO SUDDEN LONG-SURGE
Purpose: remove direction prediction and other off-mission code so the
surge path is the only path. Pure removal. No behaviour change to the
surge path. Each stage is its own PR, reviewed, VM-tested and merged
before the next stage that depends on it.

Safety rules for every stage:
- C0 first (human): tag the pre-cleanup state so nothing is lost:
  `git tag pre-surge-cleanup origin/main && git push origin pre-surge-cleanup`
  (give it to the human in the standard command format).
- Before deleting a symbol, prove it is unused by surge code: list its
  callers with grep and the call graph in the PR. Keep shared helpers
  (for example first-passage labeling used by surge labels).
- Characterization test before the change: freeze a fixed fixture set and
  assert the surge-only decisions, surge labels and forecasts are
  identical before and after. The fixture and its output are in the PR.
- Old owner-local registry rows, SQLite schemas and saved artifacts must
  still load and list (read-only). Do not migrate or drop columns
  (for example `supports_short`). Add tests that open an old-format row.
- The PR states which tests were removed with the code and the new total.
  Coverage of the remaining surge path must not fall.
- Remove docs for removed code in the same PR (or archive under
  `docs/archive/`). Update README only where the PR changes setup or
  behaviour.

Stages:
- C1 [W2] Decision policy is surge-only. Delete the `"directional"` mode,
  the SHORT branch, `minimum_directional_probability`,
  `direction_model_not_independently_calibrated`. `DecisionPolicy` has one
  mode and the dangerous `"directional"` default is gone. Keep the
  `TradeDirection.SHORT` enum member until C5. Reviewer: Worker 1.
- C2 [W2] Delete the directional research (~1,620 lines in
  `learning_application.py`, its CLI/dashboard hooks, its tests, and
  `docs/DIRECTION_FEATURE_RESEARCH.md`). Keep the early-surge research.
  Reviewer: Worker 1 for any decision-gate edits; otherwise none.
- C3 [W1] Remove unreachable SHORT/`supports_short` logic in the risk gate,
  execution and adapters, keeping schemas and old rows readable. Binance
  Spot stays `supports_short=False` as a stored fact. Reviewer: Worker 2.
- C4 [W2] Forecast contract: remove `probability_up`, `probability_down`,
  `direction_calibrated` from `ModelForecast` and the training heads.
  This changes serialized artifacts. It needs a version bump, a legacy
  reader so `/api/models` still lists old rows, and OWNER APPROVAL before
  the PR is opened (put the question in "Open questions for the human",
  continue other work). Reviewer: Worker 1.
  Gate: needs C1 and C2 on main. If not visible, skip for this task.
- C5 [W2] Remove `TradeDirection.SHORT` once C1 to C4 are on main and
  grep shows no references outside legacy readers.
- C6 [W2] Archive off-mission research with the owner's approval: move
  `cross_venue_*.py`, `asset_identity.py`, their tests and docs, and
  `multi_strategy_research_specification.md`, `LOCAL_FIRST_ARCHITECTURE_
  RESEARCH.md` to `docs/archive/` (or delete; git history and the C0 tag
  keep them). Confirm none is imported by production code first.
- D1 [W2] Docs consolidation (section 9): shrink README, archive the
  handover, retire `docs/COORDINATION.md`, fix the conflicting "current
  main" statements, propose disabling the broken hosted workflows. Draft a
  plan PR first; execute after owner approval.
Owner decision pending: the DCA accumulation planner
(`SpotAccumulationPlan`, descending limit buys) is for slow accumulation,
not surge entry. Keep it, take no new work on it, and keep the scaled-
exit, trailing and regime-exit parts, which fit surge trading. Do not
remove the planner until the owner decides.

## 16. WORK BACKLOG (ordered; take the first item you own that is not
##     done or gated; ids are already assigned, do not swap)

### Worker 1 (builder)
W1-1. PR #298 (unified local-state protocol). It is already in review.
      Do not wait for it; it merges by the VM script.
W1-2. Protective monitor: per-plan quote-unavailable counter and log, a
      defined halt-new-entries threshold, tests for a stale quote at
      trigger time. Replace the money-path `assert`s.
W1-3. Absolute, validated journal path required in live mode. Add the
      hard max-quantity limit at the shared risk and adapter boundary.
W1-4. C3 (unreachable SHORT removal), after C0 tag is on the remote.
W1-5. Exchange-side protection for a LONG Spot position (OCO /
      STOP_LOSS_LIMIT), against the mock adapter, with failure modes
      documented. Verify the Binance behaviour in the official docs
      yourself and cite them in `docs/research/`; Worker 2 re-checks.
W1-6. Failure-case tests and coverage for `paper.py` and `binance/spot.py`
      (restart mid-order, duplicate fill, timeout then query, clock skew,
      rate limit).
W1-7. [gated: #298 on main] Durable `LocalExchangeState` provider and
      runtime wiring in paper-shadow mode only (compare, never send).
W1-8. BNB-discount and multi-asset fee attribution from official docs.
      Account/region permission check is stop reason A.
Reserve queue (idle rule): shrink long functions you own, add type-level
tests for adapter error mapping, review Worker 2 PRs.

### Worker 2 (analyst / verifier)
W2-0. First action of every task: review the other worker's open
      "needs review" PRs.
W2-1. C1 then C2 (section 15). Independent of Worker 1.
W2-2. Sudden-surge evaluation harness. Uses only code on main and the
      existing paper cost model. Before looking at any out-of-sample
      result, write and freeze in `docs/contracts/model_signal.md`:
      the surge event definition (move size, time window, quiet-base
      condition), the early-detection definition, entry rule (next-candle
      open plus spread and slippage), exit rule (the paper LONG protective
      path), costs, splits and the metrics list.
      Metrics: precision and recall at the entry threshold, false alarms
      per symbol per day, lead time before the move, entry cost versus the
      move, after-cost expectancy per signal, drawdown, calibration, and
      all of it by time window and for unseen instruments, against a
      naive baseline (for example "enter on any breakout") and
      buy-and-hold. Replays signals through entry and exit with Decimal
      costs and tick/lot rounding, and no impossible fills.
      Unit-test it with hand-computed cases.
      The run itself needs owner data (stop reason A) when it uses
      owner-local stores. Otherwise use the public archive in a separate
      data directory. Report "none produced" until it has run.
W2-3. Data sufficiency for the mission: how many surge events exist per
      horizon in the current window, per symbol and per time window, and
      whether the 5m history needs extending with the existing importer
      (the import itself is an owner action, stop reason A). Write the
      numbers and the ask in `docs/research/`.
W2-4. Issue #94: write the exact GET-only diagnostics and acceptance
      criteria for the owner. The owner runs them.
W2-5. Audit not yet done (section 17): label, split and calibration paths
      in `learning_application.py`, `sqlite_maintenance.py`, and the cost
      naming trap (`round_trip_fee_rate` is a per-side rate that is
      doubled).
W2-6. C4 (owner approval first), C5 and C6 as their gates open.
W2-7. D1 plan.
Reserve queue (idle rule): raise coverage and shrink long functions in
the files you own, verify Worker 1's Binance claims against the docs.

## 17. AUDIT CHECKLIST (Worker 2; Worker 1 applies it to its own code)
- Look-ahead and leakage: future candles in features, scaling fit on the
  full set, labels overlapping the test set, purge and embargo widths.
- Off-by-one errors in windows, resampling, time zones, candle close.
  An unclosed candle used as a feature is a bug.
- Indicator math against a reference implementation.
- PnL, fee, slippage and spread math. Units (% vs fraction), rounding
  direction, exchange precision and minimum sizes.
- Sizing and stops: does a 2% risk setting risk 2%? Gaps, partial fills,
  zero and NaN data.
- Error handling: API failures, rate limits, stale data, restart
  mid-position, duplicate orders, silent exception swallowing.
- Evaluation realism: impossible fills, missing costs, survivor bias
  (delisted symbols), listing-date effects, tokenized-stock splits.
- Concurrency and persistence: SQLite WAL, locks, transactions, journal
  and ledger consistency after a crash.
For EACH bug: reproduce first, fix it if you own it or hand it off, show
the test passing. Record file:line, cause, impact, fix.

## 18. SURGE MODEL AND STRATEGY RULES
- Time-based, purged splits and an unseen-instrument holdout only. Report
  out-of-sample numbers with sample size and period, against baselines.
  Report calibration, drawdown, after-cost expectancy.
- Change one thing at a time. Keep it only if repeated out-of-sample
  results improve after costs without hurting calibration. Record what
  did not help.
- Keep the regularised linear model as the benchmark. No new model family
  until the data gates pass and a baseline evaluation exists.
- Spot, LONG only, no leverage. Entry after a calibrated surge signal;
  exits: scaled take-profit, trailing stop, protective stop, regime exit.
  Holds are hours to days.

## 19. EXCHANGE LAYER AND LIVE READINESS (build now, enable only on the owner's word)
- One `ExchangeAdapter` interface. No Binance-specific names outside
  `exchanges/binance/`. A second exchange later = a new adapter folder
  plus config. Run modes: backtest, paper, live; default to the safest.
- Needed before any live trial (tested against the mock first): durable
  startup reconciliation; exchange-side protection or a supervised-
  process rule; hard limits (order notional, quantity, position, total
  exposure, daily loss, drawdown); a kill switch that blocks new orders,
  cancels open ones and stays blocked if confirmation fails; idempotent
  client order IDs; rate-limit backoff, clock sync, stale-data halt,
  repeated-error halt; structured logs and trade journal without
  secrets; trade-only keys with no withdrawal and an IP allow-list;
  owner confirmation of Spot/API permission for their jurisdiction; a
  paper soak of at least 90 consecutive days with the README's evidence
  list; a smallest-size first trial reconciled by hand.
- The README pre-flight checklist stays the gate.

## 20. FINAL REPORT (end of every task)
State your worker number, then:
1. Completed and still unfinished, with PR links
2. Bugs found or fixed: file:line, cause, fix, proving test
3. Handoffs sent and received
4. Research used and what each source changed
5. Results: out-of-sample numbers with sample size, period, costs and
   baselines, or "none produced"
6. Cleanup stage status (C0 to C6, D1)
7. Live-readiness: built, tested, missing
8. Remaining limitations and risks, ranked
9. README/code disagreements you found
10. Next steps, then the VM command if stopping for A (section 13 format)
11. Branch audit: one line per branch of yours (merged, useless with
    reason, or active with status) and the delete list you wrote
