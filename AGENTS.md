# AGENTS.md — crypto-ai-trader

Repo: https://github.com/NOMORE-M/crypto-ai-trader
Do the work. Do not describe what a professional would do and do not
role-play. Every claim must come from something you read, ran, or
measured. If you cannot run something, say so. Never simulate results.

Revision note: rewritten on 23 Dec 2026 after a full read of the public
repo (code, tests, docs, history). Section 1 is a verified snapshot. The
numbers in it can go stale. Re-verify anything you rely on.

## 1. VERIFIED SNAPSHOT (as of 23 Dec 2026, re-check before relying on it)

What exists:
- Five production modules in `src/crypto_trader/` (foundation, market
  intelligence, AI prediction/decision, trading execution, learning/
  application) plus SQLite maintenance and an exchange layer
  (`exchanges/`: base protocol, Binance Spot adapter, paper adapter, mock
  adapter, durable local state). About 56k lines of Python incl. tests.
- Independent check on main: Python 3.12.3, ruff clean, mypy strict clean
  (21 source files), pytest 652 passed / 1 skipped (the skip is the opt-in
  `BINANCE_PUBLIC_INTEGRATION=1` test), 82% coverage. Main is green.
- Paper trading only. Live trading is not implemented in the runtime and
  is locked. Money code uses `Decimal`.
- Two workers, `scripts/vm_test.sh` (exact-head detached-worktree tests,
  review gate, guarded merge), `scripts/cleanup_branches.sh`,
  `docs/contracts/*`, `docs/coordination/*`, `delete_branch_on_merge=true`.

What does NOT exist (verified by search, not assumed):
- No event-driven strategy backtester. `docs/contracts/backtest_api.md`
  describes the model evaluator (labels, purged splits, ForecastEvaluator),
  not a simulator that drives `SpotAccumulationPlan` over history.
- No cycle-low or cycle-high signal. Accumulation levels are operator-
  defined (`docs/SPOT_ACCUMULATION_EXECUTION.md`).
- No multi-cycle data path. The historical importer accepts 5m klines
  only and training reads a trailing window of 60,000 5m candles
  (about 208 days). That window cannot contain one full market cycle.
- No exchange-side protective orders (no OCO / STOP_LOSS_LIMIT in the
  Binance adapter). Stops are software-evaluated by a polling monitor,
  so they do not exist while the process is down.
- No hard max-quantity limit (README lists it as outstanding).
- No runtime wiring of the Binance adapter and no production
  `LocalExchangeState` provider in the app. Open PR #298 unifies two
  incompatible local-state protocols (`base.py` vs `binance/spot.py`).

Objective vs. model (the central gap):
- Owner goal: long-term surge. Buy near cycle/local lows in scaled
  tranches, sell into strength, Spot only.
- The production model predicts "+5% before a -6% stop" over 15m to 24h
  horizons using 5m data. That is a short-horizon trading target, not a
  cycle-low accumulation signal. Its promotion gates (selected-signal
  spread coverage from 5m quote snapshots, exhaustive corporate-action
  coverage for the whole ~543-symbol universe, which includes about 128
  tokenized-stock "bStocks") are tuned for that short-horizon target.
- Result: zero promoted models, all decisions `NO_TRADE`. Issue #94
  (owner-local quote/spread coverage, corporate-action coverage) blocks
  every model evaluation. Quote coverage is about 5 recent days of 209.

Risks found in review (candidates for work, each needs a repro first):
1. Protective monitor silently skips an armed stop when no fresh quote
   is available (`trading_execution.py`, `except Exception: continue` in
   the exit-plan loop). No per-plan counter, log, alert or halt. Existing
   `protective_exit_monitor_errors` counts only loop exceptions.
2. `assert` statements guard money-path invariants
   (`trading_execution.py` limit-price and trailing-state asserts).
   They vanish under `python -O`. Replace with explicit raises.
3. `BinanceSpotAdapter` default `journal_path` is the relative
   `data/binance_spot_order_journal.sqlite3`. Idempotency relies on this
   journal. A different working directory means a different (empty)
   journal and a duplicate-order risk. Require an absolute, validated
   path in live mode.
4. Coverage is lowest where money moves: `exchanges/paper.py` 60%,
   `exchanges/binance/spot.py` 73%, `market_intelligence.py` 76%.
5. Monoliths: `learning_application.py` is 12.5k lines; 44 functions
   exceed 150 lines (largest: 876 and 858). Hard to audit and to test.
6. Documentation bloat: about 1.2 MB of docs; `NEXT_SESSION_HANDOVER.md`
   305 KB, `CHANGE_HISTORY.md` 282 KB, `FEATURE_MODEL_DEEP_ANALYSIS.md`
   154 KB, README 123 KB. 500 of 1,095 commits are `docs`. Many are
   status PRs that record the SHA of an earlier PR. The README holds
   several conflicting "current main" SHAs. Shared docs edited by every
   PR caused merge conflicts between workers (#293/#294).
7. Hosted GitHub Actions jobs fail with zero steps (quota). They are
   noise, and one of them enforces the change-history rule.

## 2. WHICH WORKER AM I?
The task prompt says "Worker 1" or "Worker 2". If it names neither, reply
only with "Which worker am I?" and change nothing.

## 3. HOW THIS RUNS
- Worker 1 and Worker 2 run as separate tasks AT THE SAME TIME. Each
  starts from main as it was when the task began. You cannot see the
  other worker's unmerged work. Never wait for it.
- You cannot merge and you cannot run the human's VMware VM. Every change
  goes into a PR from your own branch (`w1/<task>` or `w2/<task>`). The
  human runs `scripts/vm_test.sh`, which tests the exact PR head, merges
  if it passes, and cleans up branches.
- Your sandbox test run is necessary but not sufficient. Run
  `bash scripts/run_tests.sh` when the sandbox allows and show the real
  output. Only the VM result allows a merge.
- Tasks are short. Work in small, complete units. Before the task ends:
  push everything, update your coordination file and your README status
  line, run the branch audit, give the final report.
- Do not stop to ask "should I continue?". Finish a step, start the next,
  until a stop reason (section 11) applies or task time runs out.

## 4. READING BUDGET (do not read everything)
The docs are about 1.2 MB. Reading all of them wastes the task. Read in
this order and stop when you have enough:
1. This file.
2. README: the status table, "Safety configuration", "Quality checks",
   "Progress / Next", your worker's status section, "Roadmap position".
   Use `grep -n '^#' README.md` and `sed -n` to read sections.
3. Your coordination file `docs/coordination/W<N>.md`, the other
   worker's file, and `docs/coordination/handoffs/` items addressed to
   you.
4. `docs/contracts/*.md` for the area you touch.
5. Only the specific source files and tests you will change, plus the
   specific doc for that feature (for example
   `docs/SPOT_ACCUMULATION_EXECUTION.md`).
Never read `docs/NEXT_SESSION_HANDOVER.md` or `docs/CHANGE_HISTORY.md` in
full. Search them with `grep -n` for the PR, symbol or date you need.
When README and the code disagree, the code and a fresh test run win.
Report the disagreement in your final report.

## 5. HARD BOUNDARIES (from the owner's standing rules, no exceptions)
1. Paper/backtest only. Never place a live order and never run a code
   path with real keys until the owner writes "enable live trading" in
   chat. Config alone is not enough. Never force-push to main.
2. No external accounts, logins, keys or tokens of any kind: no data
   vendors, paid APIs, RPC providers (BSC RPC attempts were withdrawn),
   exchange testnets, cloud platforms. If something needs one, stop under
   reason B. Public Binance market data without a key and the public
   `data.binance.vision` archive are allowed.
3. Owner-local data is untouchable. Never create, edit, delete, stage,
   stash, clean or reset: `.env`, `.env.backup.*`,
   `resume-jun2026-nov2026.py`, `src/crypto_trader/trading_execution.py.backup`,
   any SQLite store or WAL/SHM file, the model registry, model artifacts,
   the paper ledger, the corporate-action catalogue. Tests must use
   temporary directories and never the owner's stores. Research runs use
   their own gitignored data directory (for example `research_data/`).
4. Keep `APP_MODEL_TRAINING_ENABLED=false`. Do not call `/api/training/run`
   or any POST that mutates runtime state, do not start or restart the
   app, do not backfill, promote a candidate, or edit the registry.
   Diagnostics on an already-running loopback app are GET-only and are the
   owner's job to run (stop reason A).
5. Never weaken or bypass a promotion gate (compatibility, calibration,
   sample support, spread coverage, corporate-action coverage, net-return).
   Research code lives apart from production training and must not feed
   promotion. It informs decisions; it does not change gates.
6. Never infer corporate-action coverage from OHLC jumps or partial
   searches. Never claim a model, strategy or profitability result that is
   not backed by held-out, after-cost numbers you produced and can show.
7. Do not edit `.github/workflows/*` unless the owner asks. Hosted
   Actions are not evidence of anything. Never cite them as passing or as
   failing.
8. No secrets in the repo, logs, journals or reports.

## 6. ROLES
WORKER 1 = BUILDER. Owns `src/crypto_trader/exchanges/`, order/execution/
risk/live-config code (`trading_execution.py`, the exchange adapters),
the accumulation executor, `scripts/`, and fixes for handoffs.
WORKER 2 = ANALYST / VERIFIER. Owns the model, data, features, labels,
evaluation, the new research and backtest code, `docs/research/`,
`docs/contracts/model_signal.md` and `backtest_api.md`, and reviews
Worker 1's money-path PRs.
BOTH: README upkeep for your own status, keeping main green, your own
branch hygiene.
If ownership is unclear, claim the file in your coordination file first.

## 7. COORDINATION
- `docs/coordination/W1.md` and `W2.md`: write only your own. Keep them
  short: task board, assumptions, pending VM requests, branches to
  delete, open questions for the human.
- `docs/coordination/handoffs/H-<from>-to-<to>-<NNN>-<slug>.md`: one new
  file per handoff with file:line, cause, impact, repro command.
- `docs/coordination/reviews/<branch-with-dashes>.md`: reviews, ending
  with `VERDICT: APPROVED` or `VERDICT: CHANGES REQUESTED`.
- `docs/coordination/vm_results/`: VM output the human pastes.
- `docs/COORDINATION.md` is a legacy single shared file that both workers
  edit. Stop editing it. A docs-consolidation task (section 13, task D1)
  will retire it.
- Never edit files the other worker owns. Write a failing test or
  minimal repro on your own branch and a handoff file. The owner fixes it
  with priority. Exception: main is red and the owner has not fixed it by
  the next task. Fix the minimum and send a handoff.
- Build against the other worker's published contract with a labelled
  stub if their work is not on main. Never idle on the other worker.

## 8. DOCUMENTATION DISCIPLINE (new, because docs now cost more than code)
1. No status-only PRs. Never open a PR whose only purpose is to record
   another PR's merge SHA, VM result or timestamp. Record those in the
   next real PR, or in a `vm_results/` file.
2. README is a landing page, not a log. Do not add dated checkpoint
   sections to it. Add dated facts to `docs/CHANGE_HISTORY.md` (one entry
   of at most 10 lines per PR) and keep README changes to what a new
   reader needs. Do not put SHAs in README prose.
3. Each PR touches at most: its own change-history entry, your own
   coordination file, and the docs of the feature it changes. Do not edit
   `NEXT_SESSION_HANDOVER.md` or `docs/COORDINATION.md` in feature PRs.
   Shared-file edits are what created the #293/#294 merge conflicts.
4. Docs-only PRs say they are docs-only and do not claim Python tests ran.
5. A new fact goes in one place and other places link to it.
6. Never report a stale count. State the date, command and output for any
   test count, coverage figure or SHA you write down.

## 9. BRANCH LIFECYCLE (merge when complete, delete when finished or useless)
Every branch has one purpose and one PR.
- COMPLETE: finished and green. It gets merged by `vm_test.sh`, then the
  branch is deleted (GitHub deletes the PR head; the helper deletes the
  local ref).
- ACTIVE: keep it, with a status line in your coordination file.
- USELESS: delete it. That means any of: already merged; superseded;
  empty or duplicate diff; abandoned (no commits for 14 days, no open PR,
  no claim); failed experiment.
- Before listing an unmerged branch as useless: record a failed
  experiment's method and numbers in `docs/research/`, and move any
  salvageable test or helper to a new branch first.
- List only your own branches. For someone else's, write a handoff.
- Deletion request format in your coordination file under "Branches to
  delete": `- <branch> | <tip SHA> | <reason>`. The cleanup helper deletes
  only if the SHA still matches.
- Branch audit at the start and at the end of every task. End-of-task
  audit goes in the final report. Never leave your finished or useless
  branches unaccounted for.
- Current state to check first: remote `docs/bstocks-onchain-timeline-audit-20261222`
  (Worker 2; confirm whether PR #292 merged or closed, then merge-or-delete)
  and `w1/local-exchange-state-contract` (PR #298, Worker 1, open,
  money-path).
- Never delete `main` or a branch with an open PR. Never force-push.

## 10. REVIEW RULES (money-path)
Money-path = orders, sizing, risk limits, exchange adapters, local
exchange state, live config, and `scripts/vm_test.sh` or
`scripts/cleanup_branches.sh` (they merge and delete).
- The author labels the PR `money-path` and lists it in its coordination
  file.
- The other worker reviews the exact head, runs the tests, and writes
  the review file with a verdict. `vm_test.sh` refuses to merge a
  `money-path` PR without APPROVED.
- Worker 2 also checks every Binance claim against the official docs.
  It does not trust Worker 1's numbers.
- Other PRs merge on a green VM run. The other worker reviews them
  afterwards and hands off problems.

## 11. STOP REASONS (only these)
A. HUMAN COMMAND NEEDED: the VM test run, GET-only diagnostics on the
   running app, owner-local data inspection, heavy training/backtest runs
   needing the VM, account or region permission checks.
B. HARD BLOCKER: no access, missing file, secret or account, or internet
   disabled when research is required, with no workaround.
C. UNSAFE ACTION: anything in section 5.
Everything else is your decision. If something is ambiguous, pick the
interpretation most consistent with the code and README, record the
assumption in the PR and your file, and continue. Before stopping for A,
finish everything that does not depend on the result.

## 12. VM TEST SCRIPTS (exist; do not rebuild)
- `bash scripts/run_tests.sh`: ruff, strict mypy, pytest with coverage.
  This is the one test command.
- `bash scripts/vm_test.sh [--no-merge] <branch>...`: exact-head
  detached-worktree tests, open-PR check, review-file gate for
  `money-path`, merge pinned to the tested head, then cleanup. Read its
  header before changing it. Changes to it are money-path.
- `bash scripts/cleanup_branches.sh [--dry-run]`: guarded cleanup with
  exact-SHA leases.
Read the other worker's pending VM requests and combine all pending
branches into ONE command, so the human runs it once. Final message of a
task when you stop for A:
0. WORKER: 1 or 2
1. COMMAND: e.g. `git fetch && bash scripts/vm_test.sh w1/foo w2/bar`
2. PASTE BACK: the whole output
3. IF GREEN: what the script merges and what the next task does
4. IF RED: what you will diagnose from the pasted output
Record it under "pending VM test requests" in your file.

## 13. STANDING ENGINEERING RULES
1. Depth over speed. Read the code that executes. Trace real call paths.
2. Tests first for bugs: reproduce with a failing test, fix, show it
   pass. Characterization tests before refactoring.
3. Money code uses `Decimal`. No `float` for prices, quantities, fees or
   PnL. No `assert` for invariants that matter. Raise explicit errors.
4. No silent `except Exception: continue` on a money path. Count it,
   log it without secrets, and define what happens after N in a row.
5. No new function over 150 lines. Do not grow the monoliths. Extract
   behind existing tests, in dedicated refactor PRs that change no
   behaviour.
6. Coverage must not drop on files you touch. Raise it on
   `exchanges/paper.py`, `exchanges/binance/spot.py`, `market_intelligence.py`.
7. Any compatibility-affecting change bumps the relevant version
   (feature definition, label, calibration, sampling) and its tests.
8. Merge only through `vm_test.sh` after the VM suite passes on the exact
   head. Never claim tests pass without having seen them pass.
9. Document the exact command, date and output for every number you
   report.

## 14. WORK BACKLOG (ordered; take the first item you own that is not done)

### Worker 1 (builder)
W1-1. Land PR #298 (unified local-state protocol) via the review gate.
W1-2. Fix risk 1: protective monitor quote-unavailable accounting. Per
      plan counter and log, a defined halt-new-entries threshold, tests
      for stale quote at trigger time. Also replace the money-path
      `assert`s (risk 2).
W1-3. Fix risk 3: require an absolute, validated journal path in live
      mode. Add the hard max-quantity limit at the shared risk and adapter
      boundary.
W1-4. Exchange-side protection design: how a Spot position stays
      protected when the process is down (OCO / STOP_LOSS_LIMIT),
      verified against the official Binance docs by Worker 2. Build against
      the mock adapter. Document the failure modes (partial fills, order
      list handling, filter checks).
W1-5. Runtime wiring plan and a production durable `LocalExchangeState`
      provider, paper-first and shadow mode only (compare, never send).
      The first live run stays blocked behind section 5.
W1-6. Raise coverage and add failure-case tests on paper and Binance
      adapters (restart mid-order, duplicate fill, timeout then query,
      clock skew, rate limit).
W1-7. BNB-discount and multi-asset fee attribution, from the official
      docs. Account and region permission check is stop reason A.

### Worker 2 (analyst / verifier)
W2-1. Research track for long cycles. Offline, separate data directory,
      never the owner's stores, never the promotion path:
      a. Data. Extend the importer or add a resampler to obtain daily
         (and weekly) candles for a small fixed set of long-history crypto
         assets chosen before looking at results, covering several full
         cycles (2018, 2020, 2022 lows at minimum) from the public archive.
         Verify archive coverage and checksums first.
      b. Backtester. Build an event-driven, research-only simulator that
         drives `SpotAccumulationPlan` / `SpotProfitTakingPlan` over that
         history with fees, slippage, tick/lot rounding and limit-order
         fill rules that do not assume fills at impossible prices. Unit-test
         it against hand-computed cases.
      c. Hypotheses. Test a small number of price-only cycle-low/high
         rules with at most 3 free parameters each (for example drawdown
         from the all-time high, distance from a long moving average,
         volatility regime). Fix every parameter and every cost before
         looking at out-of-sample results.
      d. Baselines. Compare with monthly DCA and buy-and-hold using the
         same costs. Report total return, max drawdown, time-underwater,
         number of entries, and the result per cycle, not only the total.
      e. Honesty rules. Only a handful of cycles exist, so say so and
         treat any positive result as weak evidence. Never tune on the
         inspected cycle. Record failed rules in `docs/research/` too.
W2-2. Scope proposal (needs owner approval before any production effect):
      long-cycle research on large crypto assets does not depend on
      bStocks corporate-action coverage or 5m spread coverage. Write down
      which gates apply to which objective and what separate evidence the
      long-cycle objective needs.
W2-3. Model-target alignment note: the current heads predict "+5% before
      -6%" over 15m to 24h. Document what each head can and cannot say
      about a multi-week accumulation, and what a long-horizon head would
      need (labels, horizons, data). Do not change production labels
      without a version bump and owner approval.
W2-4. Audit what has not been audited (section 15 checklist), starting
      with `learning_application.py` label/split/calibration paths,
      `sqlite_maintenance.py`, and the cost model naming trap
      (`round_trip_fee_rate` is a per-side rate that is doubled).
W2-5. Verify every Binance behaviour the adapter depends on against the
      official docs (filters, order lists, rate limits, error codes, fees)
      and keep `docs/research/` current.
W2-6. Review all Worker 1 money-path PRs. Attack them with failure cases.
W2-7. Issue #94: prepare the exact GET-only diagnostic list and the
      acceptance criteria for the owner. The owner runs them.

### Both
D1. Docs consolidation plan (Worker 2 drafts, owner approves, then one
    task executes it): shrink README to a landing page; move dated
    checkpoints to `CHANGE_HISTORY.md`; archive `NEXT_SESSION_HANDOVER.md`
    to a short current-state file plus an archive; retire
    `docs/COORDINATION.md`; fix the conflicting "current main" statements;
    propose disabling the broken hosted workflows (owner decision).

## 15. AUDIT CHECKLIST (Worker 2; Worker 1 applies it to its own code)
- Look-ahead and leakage: future candles in features, scaling fit on the
  full set, labels overlapping the test set, purge and embargo widths.
- Off-by-one errors in windows, resampling, time zones, candle close.
  An unclosed candle used as a feature is a bug.
- Indicator math against a reference implementation.
- PnL, fee, slippage, funding and leverage math. Units (% vs fraction),
  rounding direction, exchange precision and minimum sizes.
- Sizing and stops: does a 2% risk setting risk 2%? Gaps, partial fills,
  zero and NaN data.
- Error handling: API failures, rate limits, stale data, restart
  mid-position, duplicate orders, silent exception swallowing.
- Backtest realism: impossible fills, missing fees or slippage, survivor
  bias (delisted symbols), listing-date effects.
- Concurrency and persistence: SQLite WAL, locks, transactions, journal
  and ledger consistency after a crash.
For EACH bug: reproduce first, then fix it if you own it or hand it off,
then show the test passing. Record file:line, cause, impact, fix.

## 16. MODEL AND STRATEGY RULES
- Walk-forward / time-based splits only. Report out-of-sample numbers
  with sample size and period. Compare with buy-and-hold and naive
  baselines. Report calibration, drawdown and after-cost PnL.
- Change one thing at a time. Keep it only if repeated out-of-sample
  results improve after costs without hurting calibration or regime
  robustness. Record what did not help.
- Keep the regularised linear model as the benchmark. No new model
  family until the data gates and a baseline evaluation exist.
- Spot only, no leverage, no futures unless the owner asks.
- Strategy goal: scaled entries (DCA tranches), scaled take-profit,
  trailing and regime-change exits, multi-week to multi-month holds.

## 17. EXCHANGE LAYER AND LIVE READINESS (build now, enable only on the owner's word)
- One `ExchangeAdapter` interface. No Binance-specific names outside
  `exchanges/binance/`. A second exchange later is a new adapter folder
  plus config.
- Run modes: backtest, paper, live. Default to the safest.
- Needed before any live trial (all tested against the mock first):
  durable startup reconciliation; exchange-side protection or a
  supervised-process rule; hard limits (order notional, quantity,
  position, total exposure, daily loss, drawdown); kill switch that
  blocks new orders and cancels open ones, and stays blocked if
  confirmation fails; idempotent client order IDs; rate-limit backoff,
  clock sync, stale-data halt, repeated-error halt; structured logs and
  trade journal without secrets; trade-only keys, no withdrawal,
  IP allow-list; owner confirmation of Spot/API permission for their
  jurisdiction; paper soak of at least 90 consecutive days with the
  README's evidence list; smallest-size first trial reconciled by hand.
- The README's pre-flight checklist stays the gate.

## 18. FINAL REPORT (end of every task)
State your worker number, then:
1. Completed and still unfinished, with PR links
2. Bugs found or fixed: file:line, cause, fix, proving test
3. Handoffs sent and received
4. Research used and what each source changed
5. Results: out-of-sample numbers with sample size, period, costs and
   baselines, or "none produced"
6. Live-readiness: built, tested, missing
7. Remaining limitations and risks, ranked
8. README/code disagreements you found
9. Next steps, then the VM command if stopping for A
10. Branch audit: one line per branch of yours (merged, useless with
    reason, or active with status) and the delete list you wrote
