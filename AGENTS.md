# AGENTS.md — crypto-ai-trader

Repo: https://github.com/NOMORE-M/crypto-ai-trader
Do the work. Do not describe what a professional would do and do not
role-play. Every claim must come from something you read, ran, or
measured. If you cannot run something, say so. Never simulate results.

This file replaces every earlier version and every conflicting statement
in the README or docs. Sections 1 to 7 are the operating rules. Sections 8
onward are the work.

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

## 2. WHO DOES WHAT

THE OWNER DOES ONE THING: run the test command you give them (section 5)
and paste the output into both worker chats. That is all.

THE WORKERS DO EVERYTHING ELSE: code, tests, docs, PRs, labels, rebases,
merges, branch deletion, issue comments, cleanup. The owner has confirmed
that the workers can merge on their own. The owner never runs a merge or
cleanup command. Never ask the owner to
merge, click, change a GitHub setting, tag, approve, review, run a
diagnostic, run a script other than the test command, or make a decision
you can make yourself. Where you need an owner decision, choose the
option most consistent with this file, record it under "Owner notes" in
your coordination file, and keep going. Only the owner's words
"enable live trading" can unlock live trading, and nothing here asks for
them.

Hosted GitHub Actions are unusable (free-plan quota). They prove nothing.
Tests run in the owner's VMware VM through `scripts/vm_test.sh`.

## 3. THE TWO LANES (no waiting by construction)

Worker 1 and Worker 2 run at the same time as separate tasks. Each task
starts from main as it was when the task began. The lanes are built so
that neither worker ever needs the other's unmerged work.

| | WORKER 1 (builder) | WORKER 2 (analyst) |
|---|---|---|
| Source | `exchanges/**`, `trading_execution.py` | `ai_prediction_decision.py`, `learning_application.py`, `market_intelligence.py`, `binance_public_data.py`, `corporate_actions.py`, `sqlite_maintenance.py`, `foundation.py`, `dashboard.html`, `cross_venue_*.py`, `asset_identity.py` |
| Tests | `test_trading_execution.py`, `test_binance_spot_adapter.py`, `test_exchange_*.py`, `test_spot_accumulation.py`, `test_cleanup_branches.py` | every other test file |
| Other | `scripts/**` | `docs/research/**`, `docs/contracts/model_signal.md`, `docs/contracts/backtest_api.md`, new research and evaluation code |
| Coordination | `docs/coordination/W1.md` | `docs/coordination/W2.md` |
| README | only the block between `<!-- W1-STATUS -->` markers | only the block between `<!-- W2-STATUS -->` markers |

Shared files are edited by entry or section, never by rewrite:
`dashboard_settings.py` (Worker 2 edits only `APP_MODEL_*` entries,
Worker 1 only execution and exchange entries), `pyproject.toml`, README
outside the status blocks (Worker 2 only, task D1). Keep hunks small. If a
merge conflict appears, you rebase your own branch. You never edit the
other worker's lane to resolve it.

Rules that keep the lanes independent:
1. Nothing in your queue depends on the other worker's unmerged work. You
   may import their code that is already on main.
2. No cross-worker approval gates a merge. Review is non-blocking (section
   9).
3. Information crosses lanes through exactly three channels: code on main,
   handoff files (fire and forget), and the VM results paste.
4. If you need something from the other lane, write a handoff
   (`docs/coordination/handoffs/H-<from>-to-<to>-<NNN>-<slug>.md` with
   file:line, cause, impact, repro) and CONTINUE. Do not implement their
   module, a copy of it or a mock of it. Do not wait. Do not write that
   you are waiting.
5. Task-board status is one of ACTIVE, DONE, BLOCKED (name the exact
   technical blocker). "Waiting for Worker N" is not a valid status. If you
   want to write it, take the next item in your own queue instead.
6. Your queue in section 14 is long enough to fill every task. When you
   finish an item, start the next one in the same task. When the queue is
   truly empty, end the task with the report. Never take items from the
   other worker's queue.

## 4. THE TASK LOOP (every task, in this order)

S0 SYNC. `git fetch`. Read this file, the README status blocks, your
   coordination file, the other worker's file, and handoffs addressed to
   you. Run the branch audit (section 8, branch lifecycle).
S1 MERGE PHASE. If the task prompt contains a VM RESULTS block, handle YOUR
   branches only (section 6): merge each branch that has
   `PASS: <branch> at <sha>` when the PR head still equals `<sha>`. For a
   `FAIL`, fixing it is your first work item. Ignore the other worker's
   branches in the block.
S2 WORK. Take items from your queue in order. Small, complete units. One
   branch and one PR per item. Push early.
S3 CLOSE. Update your coordination file and your README status block, run
   the branch audit, write the final report (section 17), and finish with
   the owner's test command (section 5) listing every branch of yours that
   is ready for testing.
A task never ends by asking the owner for anything except running that
command.

## 5. THE OWNER'S TEST COMMAND

Give the owner exactly one fenced block. The VERY FIRST LINE of its FIRST
command is `clear`. `clear` appears nowhere else: not in later commands,
not in later blocks.

```
clear
git switch main && git pull --ff-only origin main
bash scripts/vm_test.sh --no-merge w1/example w2/example 2>&1 | tee /tmp/vm_test.log | grep -E '^(PASS:|FAIL:|ALL_BRANCHES=)'; grep -A32 '^FAIL:' /tmp/vm_test.log
```

- Replace the branch names with the ready branches of BOTH workers: yours
  plus those listed as ready in the other worker's coordination file.
  Always `--no-merge`: it is read-only (no merge, no branch deletion).
- Tell the owner in one line: "Paste the output into both worker chats
  as `VM RESULTS:` at the start of the next task."
- A fully green run prints `PASS:` lines and `ALL_BRANCHES=PASS`.
- The script currently rejects the branch name `main`. Worker 1's first
  item (W1-0) makes `--no-merge` accept `main`; after that lands, put
  `main` first in the list so every run also proves main is green.
- Evidence runs: real-data evaluation needs the VM. Only when the task
  prompt contains `EVIDENCE: ON` may you add ONE extra line,
  `bash scripts/evidence_run.sh <id>`, to the same block. The first evidence
  id is `towns-case` (section 14, W2-2): the reference-case replay. That script must
  be read-only, use its own gitignored data directory, never open the
  owner's stores, and print a compact result. Otherwise results needing
  owner data stay "none produced" and are not requested.

## 6. MERGING (worker-owned)

Merge your own PR when ALL are true:
1. The VM results show `PASS: <your branch> at <sha>`.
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

## 11. VERIFIED SNAPSHOT (23 Dec 2026; re-verify before relying on it)

- Independent check on main: Python 3.12.3, ruff clean, mypy strict clean
  (21 files), pytest 652 passed / 1 skipped, 82% coverage. Main is green.
- Paper trading only. Money code uses `Decimal`.
- Zero promoted models; every decision is `NO_TRADE`. The blocker is issue
  #94 (quote/spread coverage and corporate-action coverage for the
  evaluation window, owner-local data). Do not ask the owner for
  diagnostics. Work the items that do not need owner data.
- The production target is "+5% before a -6% stop" over 15m to 24h. It
  tolerates a 6% drop after entry and does not measure where in the move the
  entry sat, so it cannot show "bought low". The early-surge classifier
  (first third of the horizon) exists but is research-only. For the mission,
  entry-low quality (EQ) and capture ratio (CR) from section 1 are the
  primary measures.
- No event-driven simulator replays surge signals through entry and exit with
  costs. `backtest_api.md` documents the model evaluator only.
- No exchange-side protective orders: stops are software-polled and do not
  exist while the process is down. No hard max-quantity limit. The adapter
  is not wired into the runtime. PR #298 unifies two incompatible
  local-state protocols.
- Direction code to remove: `DecisionPolicy.signal_mode` defaults to
  `"directional"` and still has a SHORT branch; `ModelForecast` carries
  `probability_up`, `probability_down`, `direction_calibrated`; about 1,620
  lines of directional research in `learning_application.py`
  (`DirectionalBarrierOutcome`, `label_*directional_barriers*`,
  `split_directional_barrier_walk_forward_folds`,
  `train_directional_barrier_research`,
  `evaluate_directional_barrier_walk_forward_research`,
  `_evaluate_terminal_direction_lower_first_baseline`,
  `run_directional_barrier_walk_forward_study`), the
  `APP_MODEL_DIRECTIONAL_BARRIER_*` settings, about 460 "direction" mentions
  there and about 200 in its tests. `cross_venue_*.py` and
  `asset_identity.py` (about 1,560 lines plus tests) are not used by
  production and have no recorded result. Binance Spot instruments are
  `supports_short=False`, so SHORT is unreachable dead weight.
- Risks found, each needs a failing test first: (1) the protective monitor
  skips an armed stop when no fresh quote exists (`except Exception:
  continue` in the exit-plan loop of `trading_execution.py`), with no counter,
  alert or halt; (2) `assert` guards money-path invariants and vanishes
  under `python -O`; (3) `BinanceSpotAdapter.journal_path` defaults to a
  relative path while idempotency depends on that journal; (4) coverage is
  lowest where money moves: `paper.py` 60%, `binance/spot.py` 73%;
  (5) `learning_application.py` is 12.5k lines and 44 functions exceed 150
  lines; (6) docs are about 1.2 MB and 500 of 1,095 commits are docs,
  many only recording another PR's SHA; (7) `vulture` flags 67 candidates
  at 60% confidence, for example `RiskGate` in `foundation.py` and
  `_surge_reached_before_stop` in `learning_application.py` (some are false
  positives: protocol methods, HTTP handler methods).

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

## 13. CLEANUP PROGRAM: BACK TO SUDDEN LONG-SURGE

Pure removal and behaviour-preserving refactor. Each item is its own PR in
its own lane. No item needs another item to be on main first, so nothing
waits. `TradeDirection.SHORT` stays as a legacy READ value (old rows may
contain it) and no production path may produce it. Add a test that proves
this. Do not remove the enum member.

Rules for every cleanup PR:
- Record the pre-change main SHA in the PR body. Git history keeps all
  removed code; no tag is needed.
- Before deleting a symbol, list its callers (grep and call graph) in the PR
  and prove surge code does not use it. Keep shared helpers such as
  first-passage labeling used by surge labels.
- Characterization test first: freeze a fixture set and assert that surge
  decisions, surge labels and forecasts are identical before and after.
- Old registry rows, SQLite schemas and saved artifacts must still load and
  list, read-only. Do not migrate or drop columns (for example
  `supports_short`). Add a test that opens an old-format row.
- State which tests were removed with the code and the new totals. Coverage
  of the remaining surge path must not fall.
- Remove the docs of removed code in the same PR.

Worker 2 lane
- C1 `ai_prediction_decision.py`: `DecisionPolicy` becomes surge-only.
  Delete the `"directional"` mode and default, the SHORT branch,
  `minimum_directional_probability`,
  `direction_model_not_independently_calibrated`, and the
  `supports_short` branches in the risk manager.
- C2 Delete the directional research in `learning_application.py` (about
  1,620 lines), its `APP_MODEL_DIRECTIONAL_BARRIER_*` settings and dashboard
  entries, its tests, and `docs/DIRECTION_FEATURE_RESEARCH.md`. Keep the
  early-surge research.
- C4 Forecast contract: remove `probability_up`, `probability_down` and
  `direction_calibrated` from `ModelForecast` and the training heads. Bump
  the model/forecast schema version, add a legacy reader so old registry rows
  still list and load, and test it. No owner approval is needed; the legacy
  reader test is the safety.
- C6 Delete `cross_venue_*.py`, `asset_identity.py`, their tests and docs
  after proving production does not import them. Move
  `multi_strategy_research_specification.md` and
  `LOCAL_FIRST_ARCHITECTURE_RESEARCH.md` to `docs/archive/`.
- C7 Dead-code sweep for your files: run `vulture src --min-confidence 60`
  (install in the sandbox only; do not add a dependency). Delete each
  finding you can prove unused, for example `RiskGate`. Keep protocol,
  handler and public-API methods.
- C8 Split `learning_application.py` (12.5k lines) into cohesive modules
  (labels, splits, calibration, evaluation, training, application),
  behaviour-preserving, one extraction per PR, each behind characterization
  tests. Then break the functions over 150 lines.
- D1 Docs consolidation: shrink README to a landing page, fold
  `docs/changes/*.md` into `CHANGE_HISTORY.md`, replace
  `NEXT_SESSION_HANDOVER.md` with a short current-state file plus an
  archive, retire `docs/COORDINATION.md`, fix the conflicting "current
  main" statements.

Worker 1 lane
- C3 Remove unreachable SHORT and `supports_short` logic in
  `trading_execution.py` and `exchanges/**`, keeping schemas and old rows
  readable. Binance Spot stays `supports_short=False` as a stored fact.
- C9 Dead-code sweep for your files (same method as C7), and the `assert`
  replacement in the money path.
- C10 Split the functions over 150 lines in `trading_execution.py` and
  `exchanges/**`, behaviour-preserving, behind characterization tests.

## 14. QUEUES (take the first item in YOUR queue that is not DONE or BLOCKED)

WORKER 1
- W1-0 `scripts/vm_test.sh`: make `--no-merge` accept `main`; add a compact
  summary block (one line per branch, exact tested SHA, final
  `ALL_BRANCHES=` line) so the owner's paste stays short. Keep it read-only.
- W1-1 Get PR #298 (unified local-state protocol) through the loop.
- W1-2 Protective monitor: per-plan counter and log when no fresh quote
  exists, a defined halt-new-entries threshold, tests for a stale quote at
  trigger time. Replace the money-path `assert`s (C9).
- W1-3 C3.
- W1-4 Absolute, validated journal path required in live mode. Hard
  max-quantity limit at the shared risk and adapter boundary.
- W1-5 Failure-case tests and coverage for `paper.py` and `binance/spot.py`
  (restart mid-order, duplicate fill, timeout then query, clock skew, rate
  limit).
- W1-6 Exchange-side protection for a LONG Spot position (OCO /
  STOP_LOSS_LIMIT) against the mock adapter, failure modes documented, the
  Binance behaviour verified in the official docs and cited in
  `docs/research/`.
- W1-7 Durable `LocalExchangeState` provider and runtime wiring in
  paper-shadow mode only (compare, never send). Check at task start that
  #298 is on main; if not, skip to the next item for this task.
- W1-8 BNB-discount and multi-asset fee attribution from official docs.
- W1-9 C9 then C10.
- R Post-merge review of Worker 2's money-path PRs (C1, C4) when they appear
  on main. Never blocks anything.

WORKER 2
- W2-1 C1, then C2.
- W2-2 Sudden-surge evaluation harness, research-only, on code already on
  main and the existing paper cost model. First write and freeze in
  `docs/contracts/model_signal.md`, before looking at any out-of-sample
  result: the surge event definition (move size, time window, quiet-base
  condition), the early-detection definition, the entry rule (next-candle
  open plus spread and slippage), the exit rule (the paper LONG protective
  path), costs, splits and the metric list. Metrics: precision and recall at
  the entry threshold, false alarms per symbol per day, lead time before the
  move, entry cost versus the move, after-cost expectancy per signal,
  drawdown, calibration, all by time window and for unseen instruments,
  against a naive baseline (enter on any breakout) and buy-and-hold. Replay
  signals through entry and exit with `Decimal` costs, tick/lot rounding and
  no impossible fills. Unit-test it with hand-computed cases. Add the
  section 1 measures (EQ, CR, GB, maximum adverse excursion, lead time, alert
  budget) to the metric list, and evaluate the existing exit rules by CR and
  GB. Findings about the exit logic go to Worker 1 as a handoff, which Worker
  1 treats as a priority item.
  REFERENCE-CASE REPLAY. Build it in two parts. (a) Unit tests with a
  synthetic universe: one symbol with a flat base then a surge, many flat
  symbols, assert that only the surging symbol is flagged, that the entry
  lands in the lower part of the move (EQ below the frozen limit), and that
  the late-entry guard refuses a signal fired near the top. (b) The
  `scripts/evidence_run.sh towns-case` replay for the owner's TOWNS/USDT
  observation. It fetches PUBLIC no-key Binance klines (existing client) for
  TOWNS/USDT and a broad sample of other symbols over the surrounding
  window, into its own gitignored directory, excludes TOWNS/USDT from any
  fitting, replays with the frozen rules, and prints: the time and price of
  the low, the first signal time and price, EQ, the exit, CR, GB, maximum
  adverse excursion, and which other symbols were flagged in the window.
  One case is an anecdote. In the same run, report the same measures for
  every surge event in the fetched window. Until an evidence run is allowed
  (section 5), real-data results are "none produced". If the surge cannot be
  found in the fetched data, report that instead of adjusting the rules.
- W2-2b Late-entry guard in `ai_prediction_decision.py` and its tests, using
  the limit frozen in W2-2. No hard-coded symbol. Version-bump the decision
  policy and keep old decisions readable.
- W2-3 C6, then C4.
- W2-4 Data sufficiency note for the mission: how many surge events exist per
  horizon, per symbol and per time window in the available data, from code
  and tests with synthetic and archive fixtures. Write it to
  `docs/research/`.
- W2-5 Audit what has not been audited (section 15): label, split and
  calibration paths in `learning_application.py`, `sqlite_maintenance.py`,
  and the cost naming trap (`round_trip_fee_rate` is a per-side rate that
  is doubled).
- W2-6 C7, then C8.
- W2-7 D1.
- W2-8 `docs/live_readiness.md`: the live-gate checklist with evidence slots.
- R Post-merge review of Worker 1's money-path PRs (#298, W1-2, W1-3, W1-4,
  W1-6, W1-7) when they appear on main. Check every Binance claim against
  the official docs. Never blocks anything.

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
## 18. AUTHORITATIVE SURGE-ONLY CLARIFICATIONS (23 Dec 2026)

This section is a current, explicit clarification of the mission and
supersedes stale implementation-status and queue statements above where
they conflict. It does not relax any paper-only, data-safety, or live gate.

### The one prediction target

Predict a sudden, material UPWARD price surge early enough to enter while
the asset is still near its quiet base/low. The desired event is a large
positive excursion within a defined forward horizon, not merely a positive
close-to-close return. The system must predict the event before the price
expansion, not recognize it after the move.

- A falling price, oversold indicator, cheap asset, ordinary positive drift,
  generic uptrend, or breakout already in progress is not a buy signal.
- A downward move is never a target event. No SHORT entries, no short
  predictions, no down-direction model, no "trade either direction" mode.
- The only entry proposal is LONG Spot. If evidence is missing, stale,
  uncalibrated, late, too costly, or below the frozen surge threshold, the
  result is NO_TRADE.
- The eight existing time horizons are alternative windows for the same
  upward-surge event, not eight different trading missions.
- Do not add a second strategy, dip-buying, DCA entry, market-making,
  trend-following, or generic direction strategy.

### Signal-to-fill timing is part of the prediction

The feature timestamp, signal timestamp, order submission, and executable
fill are different times. The current policy's lower-third guard is based
on the completed feature-candle close relative to the quiet-base low, while
the paper market order is sized from the later ticker ask and filled by the
execution path. Therefore the close-time guard alone does NOT prove that
the actual fill was early.

Before any surge-only signal can be counted as an eligible entry, enforce
the frozen late-entry limit again against the executable entry quote/fill
used by the paper simulator. If the next-candle open, ask, spread, slippage,
or gap has carried price beyond the allowed fraction of the base-to-surge
move, reject it as NO_TRADE. Never assume a next-candle fill at a price
that was not available. Record both signal-time and fill-time EQ, and test
gap-up, spread widening, delayed execution, partial fill, and stale quote
cases. Use Decimal throughout. The threshold and event definition must be
frozen in the model-signal contract before evaluating held-out results.

### Required proof, not just a plausible architecture

Do not claim the bot predicts surges successfully because it has a model,
high confidence, passing unit tests, or a surge-only decision gate. Success
requires repeatable, point-in-time, held-out event replay with:
- calibrated surge probabilities and a declared probability threshold;
- event precision/recall and false alarms per symbol/day and per full scan;
- first eligible signal time, signal price, executable entry price, and
  lead time relative to the base low and surge expansion;
- entry-low quality (EQ), maximum adverse excursion, after-cost expectancy;
- exit capture ratio (CR), exit giveback (GB), drawdown and exposure time;
- spread, fees, slippage, tick/lot rounding, gaps, partial fills and rejected
  late fills represented realistically;
- chronological purged/embargoed splits and unseen-instrument holdout;
- naive breakout and buy-and-hold baselines, sample sizes and date ranges;
- stability by horizon, instrument, volatility/liquidity regime and period.

Use a full-universe scan. A good result on one hand-picked symbol is not
evidence of a working predictor. The TOWNS/USDT owner observation is a
reference case to investigate, never a symbol-specific rule or proof by
itself. Do not tune thresholds or labels to make that anecdote pass.

### Scope and code hygiene

Keep the production path minimal: validated market data -> point-in-time
surge features -> calibrated upward-surge forecast -> quiet-base and
late-entry eligibility -> cost-aware LONG-only decision -> independent
risk gate -> paper execution -> protective exit -> immutable evaluation
record.

Keep research-only code out of production training, promotion and order
paths. Cross-venue or other auxiliary research is not a production feature
unless it has point-in-time coverage, unseen-instrument evidence and a
measured after-cost improvement. Remove unused research and duplicate
abstractions only after proving there are no production callers and keeping
legacy persisted data readable. Prefer deleting dead code over maintaining
large, unvalidated frameworks. Do not delete a helper that the upward-surge
label or evaluation path actually uses.

The current decision path is surge-led and requires a calibrated surge
forecast, cost estimate and quiet-base context before proposing LONG. That
is directionally aligned with this mission, but it is not proof of predictive
performance. Preserve the fail-closed NO_TRADE behaviour.

### Immediate priorities

1. Close the signal-to-fill late-entry gap described above. Add regression
   tests for a next-candle gap/ask that crosses the frozen late-entry limit.
2. Finish the event-driven, after-cost, full-universe surge evaluation and
   report real held-out results. Do not report fabricated or synthetic
   metrics as market evidence; synthetic fixtures are for correctness tests.
3. Audit surge label construction and feature timing for look-ahead,
   overlapping labels, unclosed candles, survivorship/listing bias and
   corporate-action contamination. Freeze label/feature versions.
4. Validate the exit path against CR, GB and maximum adverse excursion.
   Send concrete exit-path defects to the execution lane with file:line,
   impact and a reproducible case.
5. Remove remaining off-mission directional/SHORT/cross-venue research and
   dead code in small, tested PRs. Keep legacy database and model-registry
   reads compatible. No new architecture or model family until the baseline
   has credible held-out evidence.
6. Keep all runtime activity paper-only. Never enable live trading, use real
   exchange credentials, mutate owner-local stores, or bypass promotion gates.

### Status correction

Merged work already visible in the inspected main history includes:
- PR #299: surge-only decision proposal policy.
- PR #302: removal of off-mission first-passage research.
- PR #303: removal of unreachable SHORT support from Spot execution.

Do not re-run these as if they are still pending. Re-check main and the
current coordination files before assigning remaining cleanup. The older
"VERIFIED SNAPSHOT" and queue entries above are historical notes, not
evidence of current state; re-verify them against main before acting.


## 19. RESEARCH LEAD, WORKER ROLES AND ACTIVE ASSIGNMENTS

### Role split

The research lead is the strategy analyst and planner. The research lead:
- owns mission clarity, source research, architecture decisions, prioritisation,
  cross-lane task design, acceptance criteria and review of worker evidence;
- inspects repository code, contracts, tests, issues, PRs and worker reports;
- does NOT run local commands, Python tests, builds, training, backtests,
  historical-data jobs, quote capture, owner-store diagnostics or data
  collection. It must not claim tests or data results it did not run;
- writes actionable task packets and handoffs. Workers implement and validate.

Worker 1 is the execution engineer. Owns exchange adapters, paper matching,
order lifecycle, execution pricing, protective exits, portfolio risk,
persistence of execution state and execution tests.

Worker 2 is the AI/research engineer. Owns features, point-in-time market
context, labels, forecast/model contracts, model training/evaluation code,
calibration, decision policy, application orchestration, research contracts
and model tests.

Workers must respect the source/test lanes in section 3. A task packet must
state: objective, why it matters to the surge mission, exact scope/files,
implementation requirements, dependencies/handoffs, acceptance tests,
compatibility requirements and exclusions. One purpose per branch/PR.
Workers run their own permitted code validation; the research lead does not.

### Active assignments — start from current main, not stale queue text

The current main observed by the research lead is
`1f0f9a7e7f3fd1219545b663b85e2d4016e6e674`, which includes merged C4 PR
#324, W2-4 fixture inventory PR #328 and W1 C10 PR #326. Re-fetch main and PR heads at
task start; this SHA is a planning checkpoint, not a permanent pin.

#### WORKER 1 — execution lane

**W1-COMPLETE: C10 order-preflight extraction**
- PR [#326](https://github.com/NOMORE-M/crypto-ai-trader/pull/326) merged as `1f0f9a7e7f3fd1219545b663b85e2d4016e6e674`.
- Exact tested head: `1d8b4bcd70663426732635268b4ca36f8311f86a`; owner VMware output recorded on the PR: main `4ebc5ac27b74ea0c4fa53ed46291bdbda13d575f` PASS, W1 head PASS, `ALL_BRANCHES=PASS`.
- This is the accepted C10 characterization-led extraction only; no surge-entry rule was mixed into it.

**W1-NEXT: enforce the maximum executable entry cost in paper execution** (GitHub task: issue [#331](https://github.com/NOMORE-M/crypto-ai-trader/issues/331); contract dependency: issue [#330](https://github.com/NOMORE-M/crypto-ai-trader/issues/330))
- Priority: P0, because the existing late-entry check is evaluated on the
  completed feature close, but the application later submits a market BUY
  using a new ticker ask. A gap, spread widening or delay can therefore
  turn an eligible signal into a late fill.
- Start after #326 is closed cleanly and Worker 2's order-constraint
  contract is available on main. Until then, finish independent W1 work
  and prepare the precise fill-path handoff; do not invent a parallel
  order-field contract.
- Implement in the W1-owned paper/execution path, primarily
  `trading_execution.py` and `exchanges/paper.py`, with focused tests.
- Every new model-generated LONG entry carrying the maximum-entry-cost
  constraint must be checked at the actual simulated fill, after the same
  quote selection, price rounding, spread/slippage and fee treatment used
  by the paper matcher. Never rely only on the earlier candle-close check.
- Compare each proposed fill's all-in quote cost per base unit with the
  constraint. Reject/decline an over-limit fill before balance, position,
  fee, fill or ledger mutation. Do not chase a rising price by resubmitting
  above the cap.
- For partial fills, a later over-limit slice must not fill. Preserve prior
  valid partial fills, cancel or leave the remaining quantity unfilled
  according to the existing order lifecycle, and persist the reason.
- Persist and restore the constraint across restart and idempotent replay.
  Do not apply this entry cap to reduce-only SELL exits.
- Characterization/regression cases: next-candle gap above cap, ask above
  cap while close passes, widened spread, configured slippage, tick
  rounding, fee treatment, missing/stale quote, partial fill followed by
  price breach, restart, duplicate matching, and reduce-only exit unaffected.
- Paper-only. Do not enable or implement live order submission as part of
  this task. If a live market order cannot guarantee a hard price ceiling,
  record that as a live-readiness blocker rather than claiming equivalence.

**W1-NEXT AFTER P0: complete execution-path safety and maintainability**
- Continue C10 only where the current main audit proves a remaining
  production function exceeds 150 lines; one behavior-preserving extraction
  per PR with characterization first.
- Then review paper fill/exit error paths, stale quotes, cancel/replace,
  partial fills, restart reconciliation and kill-switch behavior.
- Do not spend time extending DCA accumulation or non-surge entry behavior.

#### WORKER 2 — AI and research lane

**W2-ACTIVE: finish H-W1-to-W2-004 independent maximum order quantity gate**
- Continue branch `w2/max-order-quantity-risk-gate-20261224`, PR #329.
- The current diff adds `RiskLimits.maximum_order_quantity`, defaults to the shared `HARD_MAXIMUM_ORDER_QUANTITY`, permits only stricter finite positive Decimals, and rejects oversized BUY and reduce-only SELL requests before portfolio snapshot lookup.
- Preserve the shared constant and existing positional constructor compatibility. Keep this a bounded independent risk-limit task; do not combine it with the entry-cost cap.
- Exact-head owner VMware validation for `61926ea17b23c107be3a30a9fb2f2b743039bb68` is pending. Do not claim merge readiness until the exact current PR head has passed.

**W2-COMPLETE: C4 surge-only forecast contract**
- PR #324 merged at `4ebc5ac27b74ea0c4fa53ed46291bdbda13d575f`.
- Exact-head VMware result recorded in the merged PR: main
  `d9398383f5ddc322a9c54a26963a62a78cfa2013` passed Ruff, strict mypy
  (18 source files), pytest 641 passed / 1 skipped, 82%; C4 head
  `fb0962f4b4a2a283f6c503d6c073f638b3506b56` passed Ruff, strict mypy
  (18 source files), pytest 640 passed / 1 skipped, 82%.
- Directional forecast/training/calibration heads were removed. Forecasts
  now retain the upward-surge and expected-return heads; schema-v1 legacy
  registry rows remain readable but uncalibrated for current inference and
  promotion. Existing stored payloads are not rewritten by reads.

**W2-NEXT P0 after PR #329: define and propagate the maximum executable entry cost** (GitHub task: issue [#330](https://github.com/NOMORE-M/crypto-ai-trader/issues/330))
- Priority: P0; this is the model/application half of W1's execution guard. PR #328's repository-only fixture inventory is complete and merged; W2 is finishing PR #329 first because that independent risk-limit task was already active.
- Add one canonical, Decimal-valued order constraint named
  `maximum_entry_unit_cost` (or document a better single name before
  implementation). Define it as the maximum all-in quote cost per unit of
  base asset for a LONG entry, using the same cost basis as entry-low quality.
- Derive the frozen ceiling from the decision-only quiet-base low L:
  `L * (1 + 0.05 / 3)`. Do not change the frozen target, late-entry
  fraction or threshold in response to observed test outcomes.
- Propagate the value from validated quiet-base context to
  `TradeDecision`, then to the model-generated BUY `OrderRequest` created
  by application orchestration. Put the field in the shared domain contract
  owned by W2; Worker 1 consumes the exact field and enforces it in the
  paper fill path.
- The cap is decision/execution metadata only. Never feed it back into the
  learned feature vector. Missing base context, invalid values, or a
  missing cap on a new model-generated surge BUY must fail closed to
  NO_TRADE / no order.
- Keep unrelated operator/manual or legacy records readable. Existing
  persisted orders with no cap remain readable; do not silently invent a
  historical cap. Document whether legacy records are read-only and ensure
  the new model-generated path cannot bypass the cap.
- Version the decision/order contract if required, add compatibility
  readers/defaults, and provide a handoff to Worker 1 with the exact field
  name, units, fill-price semantics and persistence requirements.
- Tests: exact boundary, just-over boundary, missing/gapped/non-quiet base,
  non-5m fail-closed behavior, field propagation from decision to order,
  cap excluded from model features, legacy decision/order deserialization,
  and no cap on reduce-only SELL exits.
- Do not implement the paper matcher itself; that belongs to Worker 1.

**W2-NEXT AFTER P0: audit whether the model predicts the right time window** (GitHub task: issue [#332](https://github.com/NOMORE-M/crypto-ai-trader/issues/332))
- Trace the entire source-to-target path:
  `HistoricalOutcomeLabeler` -> `OutcomeLabel.is_surge` and
  `time_to_surge_seconds` -> training target construction -> model
  `surge_probability` -> decision threshold -> evaluation metrics.
- Specifically verify whether production `surge_probability` predicts a
  +5% event anywhere in the full horizon while "early surge" (first third
  of the horizon) is only a research diagnostic. If so, explain whether
  that target can distinguish an imminent sudden surge from a much later
  event.
- Deliver a source-backed research note with exact definitions, file/line
  references, target leakage risks, and a recommended target definition
  that best matches "enter before the sudden surge". Separate event
  detection from timing/entry eligibility.
- Do not change label semantics or train a new candidate until the note
  defines the proposed event/timing target, all affected version bumps,
  legacy compatibility and synthetic boundary tests. The research lead
  will review the design first.
- No owner-data run, archive backtest, quote capture, retraining or
  promotion. Issue #94 remains open; its data-acceptance gate is unchanged.

**W2-NEXT AFTER TIMING AUDIT: specify realistic point-in-time entry/exit replay** (GitHub task: issue [#333](https://github.com/NOMORE-M/crypto-ai-trader/issues/333))
- After the timing audit in issue #332 and research-lead approval, deliver a bounded design and then research-only implementation plan for timestamped executable entry/exit quotes, partial fills, missing quotes, fees, slippage, tick/lot rounding and no look-ahead. Use synthetic fixtures only while issue #94 remains open. Do not create a collector or run real-data evaluation.

### Shared P0 contract between workers

Execution follow-on is tracked in Worker 1 issue [#331](https://github.com/NOMORE-M/crypto-ai-trader/issues/331); the model/domain contract is tracked in Worker 2 issue [#330](https://github.com/NOMORE-M/crypto-ai-trader/issues/330).

Worker 2 owns the definition and propagation of
`maximum_entry_unit_cost`; Worker 1 owns enforcement at simulated fill.
The cap is based on the twelve completed contiguous 5m quiet-base candles
and the frozen formula above. The decision-time completed candle close
must still satisfy the current gate, but that check is not a substitute
for the fill-time check. An order with the cap must never receive a fill
whose all-in unit cost exceeds the cap. Worker 2 sends a handoff with
file/line, exact units and serialization semantics; Worker 1 adds the
execution integration and persistence. Neither worker changes the other's
source lane.

### GitHub task register

- **W1 completed:** PR [#326](https://github.com/NOMORE-M/crypto-ai-trader/pull/326) merged as `1f0f9a7e7f3fd1219545b663b85e2d4016e6e674`, tested head `1d8b4bcd70663426732635268b4ca36f8311f86a`; next W1 P0 is issue [#331](https://github.com/NOMORE-M/crypto-ai-trader/issues/331), dependent on W2 issue #330.
- **Current W1:** PR [#326](https://github.com/NOMORE-M/crypto-ai-trader/pull/326), exact synchronized-head validation pending.
- **Current W2:** PR [#329](https://github.com/NOMORE-M/crypto-ai-trader/pull/329), independent maximum-order-quantity risk gate. Current head `61926ea17b23c107be3a30a9fb2f2b743039bb68` has a hosted Ruff E501 finding at `tests/test_ai_prediction_decision.py:664`; fix it, sync to current main `1f0f9a7e7f3fd1219545b663b85e2d4016e6e674`, then obtain exact-head VMware validation.
- **Completed W2-4:** PR [#328](https://github.com/NOMORE-M/crypto-ai-trader/pull/328) merged to main as `25462895b821da2a31128e56f27c5b7496fb2d07`; the note proves only the limits of committed synthetic/mocked fixtures.
- **Next shared P0:** W2 issue [#330](https://github.com/NOMORE-M/crypto-ai-trader/issues/330) defines/propagates the cap; W1 issue [#331](https://github.com/NOMORE-M/crypto-ai-trader/issues/331) consumes and enforces it at simulated BUY fill.
- **Next research:** W2 issue [#332](https://github.com/NOMORE-M/crypto-ai-trader/issues/332) audits production surge timing; issue [#333](https://github.com/NOMORE-M/crypto-ai-trader/issues/333) specifies a more execution-realistic point-in-time replay after research-lead design review.
- **Master board:** issue [#334](https://github.com/NOMORE-M/crypto-ai-trader/issues/334) is the canonical cross-worker mission/task register.
- **Evidence hold:** issue [#94](https://github.com/NOMORE-M/crypto-ai-trader/issues/94) remains open; no owner-data training, replay, archive scan, quote capture or promotion until its acceptance gate is met.

### Research lead review gates

The research lead checks each worker deliverable against the mission:
- Does it predict an upward surge, rather than generic direction or cheapness?
- Does it prevent late execution after a gap or spread change?
- Are point-in-time inputs, timestamps, candle continuity and label horizons
  correct, with no look-ahead?
- Are missing data, costs and incomplete evidence handled fail-closed?
- Are legacy artifacts and records still readable?
- Are claims backed by exact PR diffs and worker/VM test outputs?
- Is the output still paper-only?

Synthetic tests establish code correctness only. They are not market
evidence. Real held-out performance remains unproven until the #94 data
acceptance gate is satisfied and a permitted evaluation is actually run.
