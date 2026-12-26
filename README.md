# Crypto AI Trader

A local-first cryptocurrency market-intelligence, upward-surge forecasting and paper-trading platform. The active mission is to identify sudden upward LONG surges from a quiet base before most of the move has occurred.

**Operating boundary:** paper trading only. Live order execution is not enabled or approved. Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, and `APP_MODEL_TRAINING_ENABLED=false`; leave private exchange credentials blank.

## Current status

| Area | Status |
|---|---|
| Market data | Binance Spot public market data; primary model timeframe is completed 5-minute candles. |
| Forecasting | Upward-surge LONG forecasting across configured horizons; otherwise `NO_TRADE`. |
| Execution | Paper simulator and independent risk controls only; no production live-order route. |
| Evaluation | Synthetic research evaluator for point-in-time surge execution is merged. Synthetic fixtures are correctness evidence, not market evidence. |
| Data readiness | Issue [#94](https://github.com/NOMORE-M/crypto-ai-trader/issues/94) remains OPEN / NOT ACCEPTED and blocks owner-data diagnostics, training, backfill, real-data replay, held-out economic evaluation and promotion. |
| Live readiness | Blocked. Runtime exchange-adapter wiring, durable exchange state, full readiness review and explicit owner authorisation are absent. |

Missing, stale, incomplete or non-contiguous market observations are unavailable rather than being fabricated as zero or synthetic candles. Historical candle continuity, point-in-time spread and exact-instrument corporate-action eligibility remain distinct data gates.

## Architecture

| Component | Responsibility |
|---|---|
| `foundation.py` | Settings, shared models/contracts, clocks, logging and validation. |
| `market_intelligence.py` | Exchange adapters, market discovery/storage, candle quality, features and market context. |
| `ai_prediction_decision.py` | Forecast contracts, horizon policies, opportunity assessment and independent risk gate. |
| `trading_execution.py` | Paper orders, fills, portfolio, protective exits, halt and reconciliation. |
| `learning_application.py` | Labels, training/evaluation code, model registry, scheduler, runtime and dashboard. |
| `sqlite_maintenance.py` | SQLite integrity, backup and read-only maintenance operations. |

The primary production modules live under `src/crypto_trader/`. Research-only evaluators and experiments must remain separate from production routing and promotion.

## Safety configuration

Retain these effective settings:

- `TRADING_MODE=paper`
- `LIVE_TRADING_ENABLED=false`
- `APP_MODEL_TRAINING_ENABLED=false`
- Binance private API credentials blank

Do not enable training, start a real-data replay, backfill or promote a model while issue #94 remains OPEN / NOT ACCEPTED. Do not place live orders. Never commit secrets or modify owner-local databases, SQLite WAL/SHM files, model artifacts, paper ledger, local settings or backup files as part of a repository change.

The default paper fee is a simulator assumption of 0.1% per executed fill, separately from slippage and observed spread. It is not a statement about an exchange account's actual fee tier.

## Install and run

Python 3.11 or newer is required; Python 3.12 is the preferred validation target.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp -n .env.example .env
```

Review `.env` before starting. Keep paper/live/training safeguards as above and leave private credentials blank.

Start from the repository root:

```bash
crypto-ai-trader
```

Open the dashboard locally at [http://127.0.0.1:8765](http://127.0.0.1:8765). It is loopback-only. Saved dashboard overrides are local, non-secret settings and take effect after restart.

## Quality checks

Owner VMware is the authoritative environment for repository validation. Hosted GitHub Actions are not an acceptance substitute. Follow [AGENTS.md](AGENTS.md) for the worker lanes, exact-head merge gate and owner command.

The standard local quality stages are:

```bash
ruff check src tests
mypy
pytest --cov=crypto_trader --cov-report=term-missing
```

The guarded owner helper `scripts/vm_test.sh` checks exact remote branch heads in detached worktrees. Use the exact `--no-merge` command supplied for the current task. Do not clean/reset an owner's checkout or remove untracked files to make it appear tidy.

## Project documentation

- [Agent and repository workflow](AGENTS.md)
- [Model signal and surge-evaluation contract](docs/contracts/model_signal.md)
- [Backtest API contract](docs/contracts/backtest_api.md)
- [Change history](docs/CHANGE_HISTORY.md)
- [Current handover](docs/NEXT_SESSION_HANDOVER.md)
- [Worker 1 coordination](docs/coordination/W1.md)
- [Worker 2 coordination](docs/coordination/W2.md)
- [Corporate-action catalogue contract](docs/CORPORATE_ACTION_CATALOGUE.md)
- [Local paper-soak runbook](docs/LOCAL_PAPER_SOAK_RUNBOOK.md)
- [Archived task-board history](docs/archive/COORDINATION-20261225.md)
- [Archived handover history](docs/archive/NEXT_SESSION_HANDOVER-20261225.md)

## Worker 2 status — surge timing and point-in-time evaluation

<!-- W2-STATUS -->
### Worker 2 status — current

- **W2-11 P1 event-level Q-episode recall DONE:** [PR #362](https://github.com/NOMORE-M/crypto-ai-trader/pull/362) / [issue #358](https://github.com/NOMORE-M/crypto-ai-trader/issues/358) is merged. The synthetic evaluator counts physical Q episodes once per H/τ, applies all-row/all-horizon re-arm and strict forecast-availability timing, and limits false-alert denominators to complete eligible-cohort scan days. Owner VM passed: 708 passed / 1 skipped, 83% coverage; this is not market/OOS evidence.
- **W2-10 early-surge design-contract corrections MERGED:** [PR #356](https://github.com/NOMORE-M/crypto-ai-trader/pull/356) is merged as `fdd0aa273768e42938b8256f222a3e307fd7311b`, pinned to tested head `5e6901fe96e5d23c400e21c73c38e9746e90cfbc`. Owner VM: Ruff and strict mypy passed (18 files), pytest **694 passed / 1 skipped / 0 failed**, 83% coverage. Docs-only.
- **P1 point-in-time surge execution replay DONE:** [PR #343](https://github.com/NOMORE-M/crypto-ai-trader/pull/343) is merged. It is synthetic-only correctness evidence, not market-performance or OOS evidence.
- **P1 bounded corporate-action cohort proposal MERGED:** [PR #352](https://github.com/NOMORE-M/crypto-ai-trader/pull/352) is merged. Exact bStocks/tokenised securities are excluded from the first ordinary-crypto Spot Q_t cohort; unmatched historical instruments remain unknown/excluded. The currently admitted historical exact-symbol set remains empty under the complete source-coverage standard.
- **P1 early-surge forecast design DONE (design only):** [PR #353](https://github.com/NOMORE-M/crypto-ai-trader/pull/353) is merged. Accepted contract corrections are now in PR #356. No model implementation, training, cutoff selection or data evaluation is authorized.
- **H-W1-to-W2-007 quote-snapshot liquidity fix MERGED:** [PR #355](https://github.com/NOMORE-M/crypto-ai-trader/pull/355) prevents one synthetic top-of-book observation from being counted twice within an order. Production matcher unchanged.
- **W1 early-warning timestamp handoff MERGED:** [PR #354](https://github.com/NOMORE-M/crypto-ai-trader/pull/354) records the forecast.generated_at warning-availability and non-backdated order-submission rules.
- **W1 C3 Spot-identity finding RESOLVED:** the original W2 post-merge review [PR #364](https://github.com/NOMORE-M/crypto-ai-trader/pull/364) requested changes for ordinary paper BUY / reduce-only SELL identity enforcement. W1 executor fix [PR #367](https://github.com/NOMORE-M/crypto-ai-trader/pull/367) and W2 independent risk-gate fix [PR #369](https://github.com/NOMORE-M/crypto-ai-trader/pull/369) are now merged; W2's follow-up review of #367 is APPROVED (formal review linked in W2 coordination).
- **W1-4 durable journal / quantity cap review DONE:** [W2 PR #365](https://github.com/NOMORE-M/crypto-ai-trader/pull/365) merged after exact-head owner VM PASS (708 passed / 1 skipped, 83%). W2's formal APPROVED post-merge review verified Binance journal validation and adapter/paper quantity enforcement; W2 PR #329 supplies the independent risk-gate ceiling. Not a live-readiness approval.
- **W1-6 mock-backed Spot protective OCO review DONE:** W2's APPROVED post-merge review of [W1 PR #309](https://github.com/NOMORE-M/crypto-ai-trader/pull/309) is merged in [PR #366](https://github.com/NOMORE-M/crypto-ai-trader/pull/366). Approval is limited to the mock implementation; no authenticated Binance OCO adapter or runtime path exists, and this is not live-ready.
- **H-W1-to-W2-011 DONE:** W1 PR #367 and W2 PR #369 now enforce active crypto Spot identity at both paper-executor and independent-risk boundaries for ordinary BUY and reduce-only SELL requests. The combined owner VMware run passed at W2 branch head `21e0f31d925ecf287bbf498cd18b8546e49f2edf` (732 passed / 1 skipped, 83%). This is paper-only, not live-readiness evidence.
- **W2 H-W1-to-W2-011 risk-gate implementation DONE:** [PR #369](https://github.com/NOMORE-M/crypto-ai-trader/pull/369) squash-merged as `05f58df35be2d8864b8e5efaac1e40411ed09600`, pinned to exact tested head `21e0f31d925ecf287bbf498cd18b8546e49f2edf`. Owner VM passed Ruff and strict mypy (18 files), pytest 732 passed / 1 skipped / 0 failed, 83% coverage. Legacy negative-position Spot records remain readable; no data migration or live path was added.
- **W2-8 live-readiness checklist DONE:** [docs/live_readiness.md](docs/live_readiness.md) is an evidence register, not a live-readiness pass or authorization.
- **P2 LONG-only order-builder cleanup DEFERRED:** [PR #359](https://github.com/NOMORE-M/crypto-ai-trader/pull/359) remains OPEN / UNMERGED under explicit research-lead sequencing; do not touch absent reprioritisation.
- **C7 dead-code scan BLOCKED:** Vulture is unavailable in the permitted sandbox; no scan or deletion is claimed.
- **C8 learning-label extraction PARKED:** [PR #335](https://github.com/NOMORE-M/crypto-ai-trader/pull/335) remains parked pending explicit reprioritisation.
- **D1 documentation consolidation DONE:** [PR #348](https://github.com/NOMORE-M/crypto-ai-trader/pull/348) merged the README landing-page refresh and documentation consolidation.
- **W1 persisted-order identity finding RESOLVED:** [PR #383](https://github.com/NOMORE-M/crypto-ai-trader/pull/383) revalidates each saved open order before quote, mark, risk or no-bid SELL processing. W2's post-merge review is APPROVED; [formal review](docs/coordination/reviews/w1-persisted-order-identity-revalidation-20261225.md). Paper-only; not a live-readiness approval.
- **W1 #361 fail-closed SELL bid finding RESOLVED:** W1 [PR #374](https://github.com/NOMORE-M/crypto-ai-trader/pull/374) defers the no-bid reduce-only MARKET SELL minimum-notional check and enforces the original order's notional at the current slipped execution price before fill accounting. W2's post-merge review is APPROVED; [formal review](docs/coordination/reviews/w1-no-bid-market-sell-min-notional-20261225.md). Paper simulator only; not live readiness.
- **P0 TOWNS runner hard-lock / H-W1-to-W2-012:** W1 PR #379 is merged; the runner remains unconditionally hard-locked. W2 [PR #381](https://github.com/NOMORE-M/crypto-ai-trader/pull/381) offline regressions passed on pre-sync head `044fd5acc7a77ea3da81f321fabf689e850048ea`: Ruff and strict mypy clean (18 source files), pytest 747 passed / 1 skipped / 0 failed, 83% coverage. Main passed in the same no-merge run at `3fdb981176bbb632244a8cf196e34c6a8083121f` (738 passed / 1 skipped, 83% coverage). The branch is synchronized with current main `535830fe4b82daf197a1416c8abcacc314a39b91` by merge commit `d363907dcc9857d79f390899f23ee864541e201e`; exact post-sync validation is the remaining merge gate. Tests verify hard-lock rejection without invoking the runner or fetching market data. Issue #94 remains OPEN / NOT ACCEPTED.


- **#347 bounded cohort source proposal posted for lead review:** [decision-grade recommendation](https://github.com/NOMORE-M/crypto-ai-trader/issues/347#issuecomment-8064459786). Conditional GRAM/AERO pair-overlap only; no exact historical Q_t cohort admitted.
- **#385 public Binance fee/filter research CLOSED / COMPLETE:** [final cost input contract](https://github.com/NOMORE-M/crypto-ai-trader/issues/385#issuecomment-8064477307). Account-specific rates, BNB eligibility, fee assets and historical filter snapshots remain UNKNOWN.
- **W2 PR #399 post-merge review MERGED:** [PR #399](https://github.com/NOMORE-M/crypto-ai-trader/pull/399) records W2's CHANGES REQUESTED review of W1 PR #395 and H-W2-to-W1-010; the finding is assigned to W1 issue #394.
- **W2 post-merge review of W1 PR #388 — CHANGES REQUESTED (corrected):** the submitted LIMIT price is the MIN_NOTIONAL filter price; W2 withdraws its earlier executable-price interpretation. The remaining wrong executable-price checks are in `_match_order()` and `process_open_orders()`. Formal review updated at [w1-paper-long-fill-cost-audit-20261225.md](docs/coordination/reviews/w1-paper-long-fill-cost-audit-20261225.md).
- **W1 PR #400 LIMIT min-notional correction MERGED / W2 REVIEW APPROVED:** [PR #400](https://github.com/NOMORE-M/crypto-ai-trader/pull/400) is merged as `5020ad61744cc95f9b5bb1b326bdf2ed455db3cd`, pinned to exact owner-VM-passed head `3b6e9164b793800c9fe3cf8f770586cf4a551c08`. H-W2-to-W1-011 is resolved; the [formal W2 post-merge review](docs/coordination/reviews/w1-submitted-limit-min-notional-20261226.md) is APPROVED for the paper LIMIT contract only.
- **W2 post-merge review PR #411 MERGED:** records the APPROVED formal review of W1 PR #400's submitted-price LIMIT contract; the approval is paper-only and not a live-readiness finding.
- **W1 PR #395 merged; post-merge review CHANGES REQUESTED:** the SELL regression expects an executable-price fill at 100.10 although submitted LIMIT notional 100 × 1 is below the 100.075 minimum. Issue #394 is reopened; see the [formal W2 review](docs/coordination/reviews/w1-marketable-limit-sell-min-notional-test-20261225.md) and [handoff H-W2-to-W1-010](docs/coordination/handoffs/H-W2-to-W1-010-limit-sell-regression-contract.md).
- **W2 post-merge review of W1 PR #390 — CHANGES REQUESTED:** PR #390 is merged at exact VMware-passed head `72357685365080cc47d15bde8d65fa7e71b01e3c`, but it changes marketable LIMIT preflight to executable price and its new BUY test expects the wrong filter outcome. Handoff [H-W2-to-W1-009](docs/coordination/handoffs/H-W2-to-W1-009-limit-order-min-notional-filter-contract.md); formal review [w1-limit-order-min-notional-filter-contract-20261225.md](docs/coordination/reviews/w1-limit-order-min-notional-filter-contract-20261225.md). W2's earlier executable-price SELL coverage suggestion is withdrawn.
- **W2 PR #396 LIMIT min-notional review MERGED:** [PR #396](https://github.com/NOMORE-M/crypto-ai-trader/pull/396) records W2's post-merge review of PR #390 and corrected LIMIT filter interpretation. The remaining execution-path correction is assigned to W1 in reopened issue #394; see the formal reviews and H-W2-to-W1-009.
- **W2 PR #393 persisted-order identity review MERGED:** approved review of W1 PR #383 is recorded in [formal review](docs/coordination/reviews/w1-persisted-order-identity-revalidation-20261225.md). PR #393 squash merge `4903c41017346815e2313781fda918bca8fe46d9`, pinned to tested head `45a6e163101d5f6dd20d19124267ba9a05afcb44`; owner VMware reported main and branch PASS / `ALL_BRANCHES=PASS`.
- **W2 issue #392 point-in-time feature readiness audit DONE:** [PR #402](https://github.com/NOMORE-M/crypto-ai-trader/pull/402) merged as `dad53938799333e6978dea93b269affb9ed3a264`, pinned to owner-VM-passed head `cac5d892aa82158372435bf5e3305e2a692f4b66` (`ALL_BRANCHES=PASS`). The source-backed [research table](docs/research/20261226-w2-392-point-in-time-feature-readiness.md) recommends seven candle-only candidates and documents conditional/excluded optional inputs and interface blockers.
- **W2 issue #397 Q_t first-baseline interface specification DONE:** [PR #403](https://github.com/NOMORE-M/crypto-ai-trader/pull/403) squash-merged as `656dbc74750e5c2d21c9199ed0f5e7e0756805ed`, pinned to exact owner-VM-passed head `c9a536f265a2b115e24456c84ac1c321e101887c` (`ALL_BRANCHES=PASS`). The [research contract](docs/research/20261226-w2-397-q-t-first-baseline-feature-interface.md) freezes the proposed 14-column candle-only vector, point-in-time rules, four-state early forecast interface and synthetic test plan. Documentation only; research-lead acceptance and separate implementation authorization remain required. PR #407's docs closeout merged as `46324dbbab8f87c4293482e40580208aed988f93`, pinned to tested head `8409291dd29734d9ba08ac185db2e07a25beea8a` (`ALL_BRANCHES=PASS`).
- **W2 issue #405 forecast-to-order timestamp gate DONE:** [PR #409](https://github.com/NOMORE-M/crypto-ai-trader/pull/409) passed exact-head owner VMware no-merge validation (main `7981e37d499d353c2b946af2532bce1f7ac4bfc4`, W2 head `7cfbc1666660ce0f63ebe0722d98301acce67485`, plus W1 review branch; `ALL_BRANCHES=PASS`; no suite totals supplied) and was squash-merged as `c2e3acdc562471134a4528f26ad494d5818b8aac`; issue #405 is closed. Future-generated/stale forecasts and pre-next-candle paper submissions fail closed. Forecast schema v2 is unchanged.
- **H-W1-to-W2-013 DONE:** [W2 PR #415](https://github.com/NOMORE-M/crypto-ai-trader/pull/415) adds runtime-only injected-clock inference completion metadata, bounds measured model-call duration separately from feature age, and gates paper submission on that timestamp. The corrected-head owner VMware --no-merge run passed both main and the W2 branch with ALL_BRANCHES=PASS; forecast schema v2 and historical event-time semantics remain unchanged.
- **H-W1-to-W2-014 W2 CORRECTION MERGED; W1 VERDICT UPDATE PENDING:** W1's post-merge review in [PR #424](https://github.com/NOMORE-M/crypto-ai-trader/pull/424) identified an invalid event-time-offset comparison against the inference-duration limit. W2 [PR #426](https://github.com/NOMORE-M/crypto-ai-trader/pull/426) removes only that redundant gate, preserves measured synchronous call-duration / feature-age / event-time / paper-submission checks, and adds the fast-call acceptance regression. Exact owner VMware output passed main `d84e8837492e0cbf7c50adebb5e79685b52b6c92` and tested W2 head `e1921cdace25c234fa32aefa03b8a938e02dfee9` with `ALL_BRANCHES=PASS`; merged as `d997f44e9bf64b8961c248bb6c7b56570a76d739`. W1's independent review verdict remains pending its own update on PR #424.
- **W2 #413 DONE — isolated Q_t v1 feature transformer:** [PR #430](https://github.com/NOMORE-M/crypto-ai-trader/pull/430) squash-merged as `b1d594b88d2e052344667f5a60a5c812a7448b1f`; exact owner VMware validation passed main `9c3271dc507542449529e58a87aee576c36a3914` and the tested W2 head with `ALL_BRANCHES=PASS`.
- **W2 #418 DONE — synthetic-only Q_t four-state labels:** [PR #435](https://github.com/NOMORE-M/crypto-ai-trader/pull/435) squash-merged as `06de1b29eb96f6954032f8c7464e422ceda9a6c4`; exact owner VMware validation passed main `b1d594b88d2e052344667f5a60a5c812a7448b1` and tested W2 head `4ff022bf569ca1d2a1d54abd904f7467382f2fda` with `ALL_BRANCHES=PASS`. No pytest totals were supplied.
- **W2 #421 DONE — W1 PR #416 post-merge review APPROVED:** formal review is in `docs/coordination/reviews/w1-persist-paper-fill-quote-provenance-20261226.md`, scoped to paper fill quote/cost provenance and order/fill side integrity; no live-readiness approval is implied.
- **W2 #433 DONE — W1 PR #428 MARKET notional applicability review APPROVED:** [W2 PR #437](https://github.com/NOMORE-M/crypto-ai-trader/pull/437) is merged with the formal source-level review; issue #433 is closed completed. Approval is limited to the reviewed adapter filter applicability behaviour.
- **W2 #434 DONE (design only) — paper execution-filter fidelity:** [research contract](docs/research/20261226-w2-434-paper-execution-filter-fidelity-contract.md) and [H-W2-to-W1-016](docs/coordination/handoffs/H-W2-to-W1-016-paper-filter-evidence-boundary.md) separate generic paper minima from timestamped venue symbol-filter evidence. Missing or stale evidence blocks venue-equivalence claims, not generic simulated fills; no production code or data changed.
- **W1 PR #408 post-merge review APPROVED:** W2's [formal review](docs/coordination/reviews/w1-persist-protective-exit-provenance-20261226.md) verified that persisted protective-exit provenance, not caller-controlled order-ID prefixes, governs paper residual recovery and plan-tranche accounting. Approval is paper-only and not a live-readiness approval.
- **W2 PR #419 DONE:** W2's formal approval of W1 PR #408 is merged as [PR #419](https://github.com/NOMORE-M/crypto-ai-trader/pull/419); exact owner VMware `--no-merge` validation passed main and the review branch with `ALL_BRANCHES=PASS`. Paper-only; not live readiness.
- **H-W2-to-W1-012 RESOLVED:** W1 [PR #416](https://github.com/NOMORE-M/crypto-ai-trader/pull/416) binds every persisted fill side to its parent order side, including legacy rows, and adds zero-spread tamper coverage. W2's post-merge review is APPROVED; [formal review](docs/coordination/reviews/w1-persist-paper-fill-quote-provenance-20261226.md). Paper-path approval only; not live readiness.
- **Safety:** #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; TOWNS runner hard-locked. No owner data, runtime, credentials, market capture, archive/backfill, training, replay, OOS/economic evaluation, promotion, testnet or live activity was performed.
<!-- /W2-STATUS -->
