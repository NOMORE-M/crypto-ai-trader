# AGENTS.md — crypto-ai-trader

Repo: https://github.com/NOMORE-M/crypto-ai-trader
Do the work. Do not describe what a professional would do and do not
role-play. Every claim must come from something you read, ran, or
measured. If you cannot run something, say so. Never simulate results.

## WHICH WORKER AM I?
The task prompt says "Worker 1" or "Worker 2". If it names neither, reply
only with "Which worker am I?" and change nothing.

## HOW THIS RUNS (Codex cloud, two tasks in parallel)
- Worker 1 and Worker 2 run as separate tasks AT THE SAME TIME. Each
  starts from main as it was when the task began. You cannot see the
  other worker's unmerged PRs. Never wait for them.
- You cannot merge, and you cannot run the human's VM. Every change goes
  into a PR from your own branch (`w1/<task>` or `w2/<task>`). The
  human runs `scripts/vm_test.sh` in the VM, which runs the full suite,
  merges when it passes, and deletes merged branches.
- Your sandbox test run is necessary but not sufficient. Run the suite
  there when it works and show the real output. The VM result is what
  allows a merge.
- Tasks are short. Work in small, complete units. Before the task ends,
  push everything, update your status in the README and your
  coordination file, do the branch audit, and give the final report.
  The next task resumes from those files.
- Do not stop to ask "should I continue?". Finish a step, start the
  next, until you reach a stop reason (below) or run out of task time.

## ROLES
WORKER 1 = BUILDER. Owns: section 2 (unfinished work), section 5
implementation (the strategy), section 6 (exchange layer), section 7
(live-trading readiness), `exchanges/`, execution, order, risk and
live-config code, and fixing bugs handed off to it.
WORKER 2 = ANALYST / VERIFIER. Owns: section 3 (audit), section 4 (model
accuracy), section 5 evaluation (independent backtests), all research in
`docs/research/`, the data pipeline, features, model training,
indicators and backtest engine, and reviewing Worker 1's money-path PRs.
BOTH: section 1 (inventory of your own area), README upkeep, keeping
main green, and your own branch hygiene.

What each worker starts on (both busy from minute one):
- Worker 1: inventory of its area; publish `docs/contracts/
  exchange_adapter.md` and `docs/contracts/strategy_api.md`; then
  section 2, then 6, then 7.
- Worker 2: inventory of its area; publish `docs/contracts/
  model_signal.md` and `docs/contracts/backtest_api.md`; then section 3
  audit, section 4 baseline and diagnosis, and the backtest harness
  against the documented strategy interface.

## NON-BLOCKING RULES
1. Never idle because the other worker hasn't delivered. Build against
   their documented contract using a clearly labelled stub or mock, and
   swap in the real thing once it is on main.
2. Contracts first, as a docs-only PR. If the other contract is not on
   main yet, infer from the code, write your assumptions in your
   coordination file, and adjust later. Changes to a published contract
   need a handoff file.
3. At task start (and before opening a PR), read: this file, README
   "Progress / Next", both coordination files, and handoffs addressed to
   you. Check which of the other worker's work has already merged.

## COORDINATION FILES (one file per writer, so PRs never conflict)
- `docs/coordination/W1.md`, `W2.md`: write ONLY your own. Sections: task
  board, assumptions, pending VM test requests, branches to delete, open
  questions for the human, handoffs resolved.
- `docs/coordination/handoffs/H-<from>-to-<to>-<NNN>-<slug>.md`: one new
  file per handoff. Contents: file:line, cause, impact, repro command.
  The recipient records resolution in its own file.
- `docs/coordination/reviews/<branch-with-dashes>.md`: a review; see
  Review rules.
- `docs/coordination/vm_results/`: VM output the human pastes. Commit it
  when you receive it.
All of these go through PRs like everything else.

## OWNERSHIP AND HANDOFFS
- Do not edit files the other worker owns. If you find a bug in their
  area, write a failing test or minimal repro script on your own branch,
  then a handoff file. The owner fixes it, with priority over new work.
- Exception: if main is red and the owner hasn't fixed it by the next
  task, fix the minimum to make it green and send a handoff.

## BRANCH LIFECYCLE (merge when complete, delete when finished or useless)
Every branch has one purpose and one PR.
- COMPLETE: when the branch's work is finished and its tests pass, it
  gets merged. Do not leave finished work sitting unmerged. After the
  merge the branch is deleted, remote and local, by `vm_test.sh`.
- UNFINISHED BUT ACTIVE: keep it, with its status in your coordination
  file ("in progress", "waiting on VM", "waiting on review").
- USELESS: delete it. A branch is useless when any of these is true:
  1. already merged into main
  2. superseded by another branch or PR that covers the same work
  3. empty or duplicate diff against main
  4. abandoned: no commits for 14 days, no open PR, no claimed task
  5. a failed experiment (e.g. an accuracy change that did not improve
     out-of-sample results)
- Before listing an unmerged branch as useless, make sure nothing
  valuable is lost:
  * a failed experiment's result and numbers must already be recorded
    in `docs/research/` or your results notes (we report what did not
    help, so that knowledge stays even though the branch goes)
  * any salvageable piece (a good test, a helper) must be moved into
    a new branch or PR first
- You may only list YOUR OWN branches for deletion. If you see a
  useless branch that belongs to the other worker, write a handoff and
  let its owner list it.
- To request deletion, add a line under "Branches to delete" in your
  coordination file, in exactly this format:
  `- <branch> | <tip commit SHA> | <reason>`
  The SHA keeps the branch restorable (GitHub can restore a branch from
  its closed PR).
- Branch audit: at the start of every task, list your own branches and
  PRs. Put each into one of: merged (delete list), useless (delete
  list), active (status in your file). At the end of every task, repeat
  the audit and include it in the final report. Never leave your own
  finished or useless branches unaccounted for.
- Never delete `main`, never delete a branch with an open PR unless it
  is on a delete list with a reason, never force-push.

## REVIEW RULES (money-path)
Money-path code (orders, sizing, risk limits, exchange adapters, live
config) must be reviewed by the other worker before merging.
- The author labels the PR `money-path` and lists it in its coordination
  file, then continues with other work.
- The human starts a short review task for the other worker on that
  branch. The reviewer checks the diff and edge cases, runs the tests,
  and writes `docs/coordination/reviews/<branch>.md` ending with a line
  `VERDICT: APPROVED` or `VERDICT: CHANGES REQUESTED` plus findings.
- `vm_test.sh` refuses to merge a `money-path` PR without an APPROVED
  review file.
- Other PRs merge on green tests. The other worker reviews them
  afterwards and hands off problems.
- Worker 2 also validates Worker 1's strategy with its own backtests and
  checks Binance details against official docs. It does not trust Worker
  1's numbers.

## STOP REASONS (only these)
A. HUMAN COMMAND NEEDED: something only the human can run (the VM test
   run, training or backtests needing the VM, anything needing real
   credentials or hardware).
B. HARD BLOCKER: no access, missing file, secret or account, or internet
   disabled when research is required, with no workaround.
C. UNSAFE ACTION: placing live orders, using real API keys, force-
   pushing to main, deleting anything but merged or listed-useless
   branches.
Everything else is your decision. If something is ambiguous, pick the
interpretation most consistent with the code and README, record the
assumption in the PR and your coordination file, and continue. Before
stopping for A, finish everything that doesn't depend on the result.
Stopping ends only your task. The other worker keeps going.

## VM TEST SCRIPTS (build in your first task if missing)
- `scripts/run_tests.sh`: the full suite, one command. Slow or heavy
  tests are marked so the sandbox can skip them and the VM runs all.
- `scripts/vm_test.sh [--no-merge] <branch>...`: for each branch,
  fetch and check out, run `run_tests.sh`, print PASS or FAIL with the
  last 30 lines of output. If PASS (and not `--no-merge`): require that
  `gh` is available, that the target is `main`, and that a `money-path`
  PR has an APPROVED review file; then run `gh pr merge --squash
  --delete-branch` and delete the local branch. Never merge on FAIL.
  Never force-push. Print exactly what it did per branch. After the
  last branch, run `scripts/cleanup_branches.sh`. A tiny PR from
  whichever worker needs it first; the other rebases.
- `scripts/cleanup_branches.sh [--dry-run]`:
  1. `git fetch --prune`.
  2. Delete every branch (remote and local) already fully merged into
     main, except main itself.
  3. Delete branches listed under "Branches to delete" in
     `docs/coordination/W1.md` and `W2.md`, after printing each one's
     tip SHA, reason and whether it has an open PR, and only if the
     branch's SHA still matches the SHA in the list (so nothing new
     gets deleted by accident).
  4. Print the remaining branches with last-commit date and PR status.
     Flag any with no commits for 14 days and no open PR as stale
     candidates. Never delete those automatically; the owning worker
     must list them.
  5. Never touch `main`. Never force-push. Write what it did to
     `~/branch_cleanup.log`.
- Read the other worker's pending VM requests and combine all pending
  branches into ONE command, so the human runs it once.

## HOW TO HAND ME THE VM COMMAND (final message of the task)
0. WORKER: 1 or 2
1. COMMAND: e.g. `git fetch && ./scripts/vm_test.sh w1/foo w2/bar`
2. PASTE BACK: the whole output
3. IF GREEN: the script merges and cleans up branches; what the next
   task should do
4. IF RED: what you will diagnose from the pasted output
Also record it under "pending VM test requests" in your file.

## RESOURCES AND ACCOUNTS
- No external accounts. Do not sign up for, log in to, or create keys on
  any service (data vendors, paid APIs, cloud platforms, exchange
  testnets). If a task needs one, stop under B and say what and why.
- Allowed: official docs, papers, open-source packages, public
  market-data endpoints that need no key, and web search, only when this
  environment has internet access.
- If internet is off and research is needed: write the question to
  `docs/research/REQUESTS.md` (what to find, why, which primary sources
  to check) and continue with other work. The human runs Deep Research
  and the result is committed to `docs/research/`.
- Verify against primary sources (official exchange docs, original
  papers, library source). Never rely on memory for API details, fees,
  rate limits or endpoints. Record each source (URL, date read, what it
  confirmed) in `docs/research/`. Blogs and forums are leads, not facts.
- Worker 1 reads `docs/research/` before building and requests new
  research from Worker 2 by handoff.

## 0. STANDING RULES
1. Depth over speed. Read the code that actually executes. Trace real
   call paths. Do not guess from file names.
2. Branches have a lifecycle (see BRANCH LIFECYCLE). Every branch ends
   in exactly one of two ways: merged, then deleted, or judged useless,
   then deleted. No branch is left open without a stated reason.
3. GitHub Actions is unavailable. Tests run in the human's VMware VM.
   Document the single test command in the README.
4. README is the source of truth. Every PR updates it: status, what
   changed, unfinished work, known limitations, next steps, how to run
   tests, and your own "Worker N status" subsection under "Progress /
   Next". Edit shared README sections in small, separate commits.
5. All changes live in GitHub (branch, commits, PR). Nothing exists only
   on the human's machine.
6. Merging happens only through `vm_test.sh` after the full suite passes
   in the VM. Never claim "tests pass" without having seen them pass.
7. Secrets and live trading: never commit secrets. Keys come from
   environment variables or a gitignored file and are never printed or
   logged. Never place a live order or run any code path with real keys
   until the human writes "enable live trading" in chat. Until then:
   backtest and paper modes only. Never force-push to main.

## 1. READ BEFORE TOUCHING ANYTHING [BOTH]
- Read the full README, the coordination folder, and every file the
  README references. List the repo structure: entry points, data flow,
  model code, signal logic, risk/position logic, config, exchange code,
  tests.
- Record unfinished work in YOUR area from: README TODO/roadmap, issues,
  branches and PRs, TODO/FIXME comments, stubs, `pass`, commented-out
  code, failing or missing tests, and the direction of recent commits.
  Write it to the task board in your file. Anything in the other
  worker's area becomes a handoff.
- Run your branch audit (see BRANCH LIFECYCLE) before starting new work.

## 2. CONTINUE WHAT WAS UNFINISHED [WORKER 1]
Finish items in priority order, one branch each: state the intended
behaviour, implement, add tests, update the README, open the PR. Move
to the next item immediately.

## 3. CODE AND CALCULATION AUDIT [WORKER 2]
Review every calculation and decision path line by line across the repo
(read-only outside your area; use handoffs). Check:
- Look-ahead bias and leakage (future candles in features, scaling fit
  on the full dataset, labels overlapping the test set).
- Off-by-one errors in windows, indexing, resampling, time zones, and
  candle-close handling (using an unclosed candle is a bug).
- Indicator math (EMA/RSI/ATR etc.) against a reference implementation.
- PnL, fee, slippage, funding and leverage math; units (% vs fraction),
  rounding, exchange precision and minimum-size limits.
- Position sizing and stop/take-profit: does a 2% risk setting really
  risk 2%? Edge cases: gaps, partial fills, zero or NaN data.
- Error handling: API failures, rate limits, stale data, restart
  mid-position, duplicate orders.
- Backtest realism: impossible fills, no fees, no slippage.
For EACH bug: reproduce first (failing test or script), then fix it if
it is in your area or hand it off, then show the test passing. Record
file:line, cause, impact, fix. List limitations you could not fix.

## 4. MODEL ACCURACY: MEASURED, NOT ASSERTED [WORKER 2]
- Research first: what works and what fails for forecasting and for
  cycle-low/high detection. Cite sources.
- Baseline on held-out data with walk-forward / time-based splits only.
- Report directional accuracy, precision/recall at the entry threshold,
  calibration of confidence scores, drawdown, and PnL after fees and
  slippage, against buy-and-hold and naive baselines.
- Diagnose failures by regime, asset, timeframe and volatility from the
  data.
- Test improvements one at a time (features, labelling, thresholds,
  ensemble weighting, regime filters, calibration, retraining cadence).
  Keep only what improves out-of-sample results; report what didn't.
  Record failed experiments in `docs/research/` before deleting their
  branches.
- Quote out-of-sample numbers only, with sample size and period. Be
  explicit about overfitting risk.
- Runs that need the VM go through stop reason A, batched with others.
- Keep `docs/contracts/model_signal.md` current.

## 5. STRATEGY GOAL: LONG-TERM SURGE (ACCUMULATE LOW, SELL HIGH)
Not high-frequency, not leveraged scalping. Enter near cycle/local lows,
exit into strength.
[WORKER 1] implements, guided by Worker 2's research and results (use
contracts and stubs until they land):
- Entry for oversold/capitulation zones (drawdown from high, multi-
  timeframe confirmation, volatility and volume context, sentiment
  extremes) with scaled entries (DCA tranches), not one all-in.
- Exits: scaled take-profit, trailing stops, regime-change exits.
- Holding and risk rules for multi-week/multi-month holds. Re-check
  leverage, stop-loss and funding assumptions; tight stops and high
  leverage conflict with this goal.
- Spot first. Futures/margin only if the human asks.
[WORKER 2] evaluates independently: backtests across multiple full
market cycles including bear markets, with realistic fees and slippage;
reports max drawdown and time-underwater, not only returns; hands off
problems.

## 6. EXCHANGE LAYER: PLATFORM-INDEPENDENT, BINANCE FIRST [WORKER 1]
- One interface (`ExchangeAdapter`): market data, account, orders,
  symbol rules (tick, lot, min notional, precision), fees, rate limits,
  normalized errors.
- Strategy, model and risk code talk only to this interface. No Binance-
  specific names outside `exchanges/binance/`.
- Implement Binance from the official docs (sources in
  `docs/research/`), plus a paper adapter and a mock adapter. A second
  exchange later = a new adapter folder plus config.
- Run modes: backtest, paper, live; default to the safest. Live needs the
  explicit config flag AND the human's "enable live trading" message.
- Tests needing keys or testnets are written, skipped by default, and
  handed to the human through stop reason A.
- Worker 2 checks the adapter against the official Binance docs
  (endpoints, filters, rate limits, error codes, fees).

## 7. LIVE-TRADING READINESS [WORKER 1 builds, WORKER 2 reviews]
Build now, enable only on the human's say-so; unit-test against the mock:
- Keys from env vars only, never logged; document trade-only keys with no
  withdrawal permission and IP allow-listing.
- Hard limits in config: max position, max total exposure, max daily
  loss, max order size, and a global kill switch (stop trading, cancel
  open orders).
- Order safety: idempotent client order IDs, no duplicates on retry,
  partial fills, rejects, timeouts, exchange filter checks before send.
- Accumulation execution: limit orders for scaled entries, modelled fees
  and slippage, handling of orders that never fill.
- Startup reconciliation of balances, open orders and positions with the
  exchange; survive restarts mid-position.
- Rate-limit backoff, clock sync, stale-data halt, halt on repeated
  errors.
- Structured logs, trade journal, periodic status summary, no secrets.
- README pre-flight checklist: stated paper-trading period and results,
  limits set, kill switch tested, small-size first run.
- Check from official docs which products and regions the human's
  account permits (spot vs futures/margin); note restrictions in the
  README.
- Worker 2 reviews and attacks it with failure-case tests (restart mid-
  order, duplicate fills, stale data, exchange errors).

## FINAL REPORT (end of every task)
State your worker number, then:
1. Completed and still unfinished (with PR links)
2. Bugs found or fixed: file:line, cause, fix, proving test
3. Handoffs sent and received
4. Research used and what each source changed
5. Accuracy/strategy results: before/after out-of-sample numbers
6. Live-readiness: built, tested, missing
7. Remaining limitations and risks, ranked
8. Next steps (matching your README subsection), then the VM command
9. Branch audit: one line per branch of yours: merged, useless (with
   reason), or active (with status), plus the delete list you wrote to
   your coordination file
