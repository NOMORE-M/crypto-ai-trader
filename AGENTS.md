# AGENTS.md — crypto-ai-trader

This is the permanent repository instruction entry point. Keep it short. Load detailed procedures from `.agents/skills/` only when relevant. Current role/task state lives in Git, not chat history or historical coordination files.

## 1. Identity and authority

At the start of every task or continuation, run from the assigned checkout:

```bash
git fetch origin +refs/heads/ai/team:refs/remotes/origin/ai/team && git show origin/ai/team:tools/ai-team.sh | bash -s -- whoami
```

The compact output identifies the member, current checkout, active task, PR, branch, state and live SHAs. Then load only what is needed: `task` (full personal assignment), `policy` (shared rules), `team` (all members/queue), `handoff` (personal resume note), or `validate` (VM/quality procedures). From an unassigned branch, add `--member <owner|research-lead|worker-1|reviewer>` after `whoami`. Never infer identity from chat or stale files.

Source-of-truth order:
1. Owner's latest explicit product/risk/authorisation decision.
2. This file on current `main`: permanent mission, engineering and safety rules.
3. `ai/team`: shared roster, operating policy, resolver and global ordering.
4. Selected `ai/member/<id>` branch: member role, state and handoff.
5. Active GitHub issue/PR: exact task requirements, acceptance and technical discussion.
6. Frozen contracts under `docs/contracts/`.
7. `vm-results`: append-only validation evidence; the sole worker reads both legacy W1/W2 report files as one evidence set.
8. Historical files/comments: context only, never task authority.

Do not duplicate task descriptions or status across these sources. Each fact has one authoritative home.

## 2. Mission and scope

MISSION: identify a sudden upward LONG Spot surge while price is still near its quiet base/LOW, enter early, and exit near the surge HIGH. A cheap or falling price alone is never a buy signal. Optimise earlier actionable entries and fewer false alerts—not more signals, indicators or features.

The owner-observed TOWNS/USDT example is an evaluation case, not a production symbol rule. Never hard-code symbols, prices, timestamps or quantities from narrative examples.

IN SCOPE: upward-surge forecasting from the base; frozen surge horizons and early-surge definitions; point-in-time data integrity; calibration and held-out after-cost evaluation; LONG-only Spot paper execution, protective exits, exchange fidelity and safeguards.

OUT OF SCOPE: directional up/down/flat prediction or calibration; SHORT, margin, futures, leverage or funding; cycle-low/high and multi-year cycle work; multi-strategy and cross-venue research. Remove out-of-scope legacy code only under an assigned cleanup task; never extend it.

Do not add DCA/averaging-down logic or treat descending ladder buys as surge entries; the legacy accumulation planner is frozen unless an explicit cleanup task says otherwise. Existing scaled exits/trailing behaviour remains governed by its contract.\n\nUse `docs/contracts/model_signal.md` and the task's frozen contract for metric, label, split, availability and alert-budget definitions. Do not reinterpret frozen contracts without owner authorisation.

## 3. Non-negotiable safety

- Paper/backtest only. Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, `APP_MODEL_TRAINING_ENABLED=false`, and private exchange credentials blank. Never place a live order or enable a live path. Only the owner's exact words **"enable live trading"** unlock the live gate; configuration alone never does.
- Issue #94 remains OPEN / NOT ACCEPTED until the owner changes that decision. Do not access owner data, run backfills, training, calibration fitting, real-data replay, held-out economic evaluation, candidate selection/promotion or testnet work while gates remain closed. TOWNS remains locked.
- No external accounts, paid services, private APIs, cloud services or exchange testnets. Public Binance market data and public `data.binance.vision` archives are allowed.
- Owner-local data is untouchable: never create, edit, delete, stage, stash, clean or reset `.env`, backups, owner databases/SQLite WAL/SHM, model registry/artifacts, paper ledger, corporate-action catalogue, private settings or personal backups. Tests use temporary directories; research uses a separate gitignored data directory.
- Never commit credentials, tokens, private data or local runtime artefacts. Never weaken promotion gates or claim market performance without held-out after-cost evidence.
- Hosted CI is automation, not the authoritative VMware acceptance result. Do not claim CI or publisher success as a VM test PASS.

## 4. Ownership and one-worker execution

There is exactly one implementation worker: `worker-1`. It owns the full application/test/tooling surface, including the former W1 and W2 lanes. Legacy `w1/*` and `w2/*` refs both resolve to that same member; new task branches should use `worker/*`. The former `worker-2` identity is retired and must not be assigned work.

- The sole worker has one active task, one implementation branch and one interactive worktree. Finish or explicitly retire the active task before activating the next queue item. Do not run W1/W2 branches concurrently and do not wait for a second implementation worker.
- The worker may inspect and fix defects anywhere in the repository within the active task and frozen contracts. There is no cross-lane handoff boundary between former W1 and W2 areas.
- The research lead owns `ai/team`, the global queue and shared policy. The sole worker owns only `ai/member/worker-1` for personal state. The owner controls owner identity, product direction and risk authorisation.
- Shared GitHub workflows, root policy and shared configuration have one designated writer; coordinate with the research lead before editing.
- The reviewer is an optional read-only function, not an implementation worker. It has no coding queue and cannot block routine work.
- Use one dedicated worktree for the sole active task. Inspect `git worktree list --porcelain` before creating/removing it. Never share a writable checkout or switch branches under an active task.
- Never force-push. Never delete `main`, `vm-results`, another member's identity branch or any branch with an open PR. Identity branches are permanent records and never merge into main.

## 5. Task workflow

1. Run `whoami`; refresh `origin/main`, your task branch, PR and exact SHAs.
2. Read current `AGENTS.md`, your member state, the active issue/PR, and only the contract/source/docs needed. Do not load historical `docs/coordination/W1.md` or `W2.md`; they are retired aliases.
3. Reproduce one root cause before editing. Bugs get a regression test first; refactors get characterisation coverage first.
4. Trace the actual call path, make the smallest complete fix and retain/add regression coverage. Do not patch symptoms or suppress diagnostics.
5. Run focused tests/static checks; then exact-ref VMware validation at the task's acceptance gate.
6. Inspect your diff, update `ai/member/worker-1:STATE.json` and `HANDOFF.md` at meaningful milestones, and read both legacy VM report files as one worker-owned evidence set.
7. The sole worker owns the PR lifecycle. Merge only under Section 7. Verify the merge on main before removing only the completed task branch/worktree.

Use the matching on-demand skill under `.agents/skills/` for startup, implementation, worktrees, review, validation or merge/cleanup. Skills are procedures, not competing policy sources.

## 6. Engineering and data rules

- Trace production call paths. Bugs require a reproducer; refactors require characterisation coverage.
- Money-path prices, sizes, fees and PnL use `Decimal`, never `float`. Do not use `assert` for runtime invariants or silently swallow money-path exceptions.
- No new function over 150 lines. Keep modules cohesive; do not grow monoliths.
- Coverage must not fall on touched files unless code and its tests are intentionally removed together.
- Any feature, label, calibration or sampling definition change requires a versioned contract update and tests.
- Preserve point-in-time availability, candle continuity, interval censoring, episode identity, purging/embargo, no look-ahead, explicit missing/unknown distinctions and after-cost execution realism. Research splits are time-based/purged with an unseen-instrument holdout; report sample size, period, baselines, calibration, drawdown and after-cost expectancy. Change one factor at a time, retain the regularised linear benchmark, and do not add model families before data gates and a baseline evaluation pass.
- One `ExchangeAdapter` contract. Binance-specific names stay in `exchanges/binance/`. Default to the safest run mode.
- No blanket Ruff ignores, broad `type: ignore`, skipped/xfail-widened tests, relaxed assertions or threshold changes just to get green.

## 7. Validation, merge and evidence

VMware is the acceptance environment. The runbook is `docs/coordination/VM_VALIDATION.md`; project-wide baseline/no-regression/final-green rules are `docs/coordination/QUALITY_REPAIR.md`. Load the `validate-vm` skill when validating.

Required checks: repository-wide `ruff check .`, strict `mypy`, full `pytest --cov=crypto_trader --cov-report=term-missing`, fail-closed shell regressions and applicable runner stages. Preserve full output and separate exit codes.

Evidence vocabulary:
- `FOCUSED_PASS`: changed-component checks passed.
- `NO_REGRESSION`: exact-main baseline comparison has no new/unexplained failures, but baseline may remain red.
- `GREEN`: every required check passed on the exact candidate SHA.
- `NOT_RUN`, `UNAVAILABLE` and `FAIL` are distinct. Missing/stale evidence is not PASS.

The sole worker may merge its own PR only when it targets main, is open and ready (not draft), GitHub says mergeable, current PR head equals the tested SHA, all required VMware checks pass on that exact head, and the scope matches the active task. A NO_REGRESSION result is not sufficient for a normal implementation merge; this serial workflow requires GREEN. Pin the merge to the tested SHA, verify main contains it, then clean up only the completed task branch/worktree.

Each PR adds one new `docs/changes/YYYYMMDD-<branch-slug>.md` record (maximum 10 lines). Do not edit `docs/CHANGE_HISTORY.md` in ordinary PRs; it is the frozen legacy index and no longer a shared write target. The merge workflow finalises each PR's own record.

## 8. Live readiness remains locked

No worker can authorise live trading. Before live trading can even be proposed, every money-path change on main must have independent review ending `VERDICT: APPROVED` with no open finding; durable exchange reconciliation, exchange-side protection/supervised-process rules, hard order/position/loss/drawdown limits, fail-safe kill switch, idempotent order IDs, rate-limit/clock/stale-data/error halts, secret-free journaling, trade-only keys/IP allow-list and a 90-consecutive-day paper soak must be evidenced. The owner separately confirms regional/API permission and authorises the gate.

## 9. Task closeout

Record task/PR and exact tested SHA; changes and proving tests; VM status (or why not run); handoffs; remaining blockers/risks; branch/worktree disposition; and whether the result is `FOCUSED_PASS`, `NO_REGRESSION` or `GREEN`. State "none" rather than inventing evidence.
