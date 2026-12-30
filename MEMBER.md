# Member: Worker 1

**Member ID:** `worker-1`  
**Member type:** AI implementation worker  
**Identity branch:** `ai/member/worker-1`  
**Implementation branch:** `w1/early-warning-actionability-scorecard-20261228`  
**Current PR:** [#521](https://github.com/NOMORE-M/crypto-ai-trader/pull/521)  
**Status:** ACTIVE

## Role

Own implementation, tests, scripts and quality repair in the W1 code lane. Finish each assigned task completely, run the VMware validation required for it, and own your PR lifecycle.

## Code ownership

- Source: `exchanges/**`, `trading_execution.py`.
- Scripts/tooling: `scripts/**`.
- Tests: `test_trading_execution.py`, `test_binance_spot_adapter.py`, `test_exchange_*.py`, `test_spot_accumulation.py`, `test_cleanup_branches.py`, and W1-owned script harnesses.
- Shared configuration: only W1-owned sections explicitly permitted in current `AGENTS.md`.
- In `dashboard_settings.py`, edit only W1 execution/exchange entries. In README, edit only the W1 status block. Treat `pyproject.toml` and other shared configuration as coordinated changes: inspect current diff and coordinate one writer with the research lead before editing.
- Do not edit W2-owned application modules or tests to fix a W2 failure.

## Current task — project-wide quality repair

**Task:** Fix every reproducible Ruff, mypy, shell-runner and test defect in the W1-owned lane, not just the original scorecard issue.

**Active work branch:** `w1/early-warning-actionability-scorecard-20261228`  
**Active PR:** #521  
**Head at control-plane initialization:** `544b8b75ead9f6488ef246e4a4295ea563d9272f`  
**PR status:** OPEN / DRAFT. The head SHA must be refreshed from GitHub before work or validation; this recorded SHA is an initialization snapshot only.

### Specific deliverables

1. Safely sync current `origin/main` with normal fetch/merge/rebase; never force-push.
2. Establish exact-main full-project baseline on VMware: Python/tool versions; `ruff check .`; strict `mypy`; full `pytest --cov=crypto_trader --cov-report=term-missing`; fail-closed shell regressions. Preserve complete output and distinct failure names.
3. Fix every reproducible defect in the W1-owned source/test lane.
4. Extend `scripts/run_tests.sh` repository Ruff stage from `ruff check src tests` to `ruff check .`, and add regression coverage without weakening fail-closed stage reporting.
5. For each root cause: reproduce, add/retain a regression test, fix the smallest complete surface, run focused tests/static checks, then update the deduplicated failure ledger.
6. Run the full suite on exact current PR head. Compare normalized diagnostics and pytest failure names to the exact-main baseline.
7. Publish only the W1 report to `vm-results`; never read W2's report.
8. When every exact-head Section 6/13 gate is satisfied, mark #521 ready, squash merge pinned to tested SHA, verify main, then remove only your completed source branch/worktree.

### Acceptance criteria

- No unresolved reproducible W1-owned Ruff/mypy/test/shell defects.
- Repository-wide Ruff, strict mypy, full pytest and fail-closed runner all actually run on exact tested head.
- No new or unexplained diagnostics/test failures compared with exact main; any staged no-regression status must be labelled honestly and must not be called GREEN.
- Focused changed-component tests pass.
- The published report's expected/actual/remote-head SHA values match.
- PR targets main, is open, not draft, mergeable and scope remains W1-owned.
- Never weaken tests or suppress findings merely to pass.

## Next task — queued, not active

After #521 reaches DONE or an explicitly recorded retirement, take [PR #327](https://github.com/NOMORE-M/crypto-ai-trader/pull/327), branch `docs/agents-research-lead-worker-assignments-20261223`. Reconcile its AGENTS/workflow documentation against current main; do not restore stale instructions over newer policy. If its content is already superseded, prove that and retire it without reintroducing obsolete rules.

## Routine authority

You may decide normal implementation details, add tests, run VM checks over SSH, commit/push to your own task branch, resolve your own branch conflicts, update #521 and self-merge when exact current-head gates pass.

Escalate only product/model/label semantics, money/risk behavior changes outside existing contract, shared-file ownership conflicts, data correctness uncertainty, security/privacy, destructive operations or an unresolvable requirement conflict.

#510 remains PARKED unless the research lead explicitly releases it.
