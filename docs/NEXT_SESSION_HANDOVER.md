# Next-session handover — Crypto AI Trader


## CURRENT AUTHORITATIVE CHECKPOINT — 23 December 2026 (Sydney)

**Current main:** `3a4c75ccb12568b37f3ff0d34d863af2fc99674f`. This checkpoint supersedes the earlier 22 December checkpoints below; those entries are retained as historical audit records.

### GitHub branch cleanup

- Open PRs #292–#297 remain active. Worker 1's four branches (#293, #294, #295, #297) and Worker 2's branches (#292, #296) all have open PRs. PR #291 is merged and its branch is absent.
- W1 and W2 `Branches to delete` lists are empty. No remote or local branch was deleted by this task; no PR was closed or merged. W1's four task branches are complete and awaiting the ordered human merge-mode run; W2's #292 remains a separate active docs task and #296 is the review/contract dependency.
- The latest no-merge owner cleanup was dry-run only. It displayed local merged-branch candidates but applied no deletions. It excluded symbolic `origin/HEAD`, preserved the owner's current branch, and left the four untracked files untouched.
- Four owner untracked files were present and preserved: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`. Do not stage, edit, delete, stash, clean or reset them. Preserve databases, WAL/SHM, settings, models and paper-ledger data.

### Owner VMware results received — 23 December

The owner ran the previous helper implementation at `56e0b270ba550900a30ce200917ac4b26119a9a9` on Python 3.12.3:

- The four then-current `bash -n` checks passed.
- The then-current cleanup fixture passed its three race assertions: independently classify divergent local/remote refs; preserve a remote branch moved after validation; preserve a local branch moved after validation.
- PR #295 stopped at Ruff I001 in `tests/test_cleanup_branches.py`; mypy and pytest were not reached on that helper head.
- PR #293 did not run. The old in-place VM helper failed to fast-forward from #295 to #293 because branch-specific tracked docs and helper-only untracked script paths would be overwritten. This is a helper/branch-switching failure, not evidence of a #293 source or test failure.
- PR #294 passed on exact head `0c6d8696aef4b57ee18cfbd115b63a06c21b9227`: Ruff passed; mypy reported no issues in 20 source files; pytest **639 passed, 1 skipped, 0 failed in 53.78s**; coverage **82%**. The skip was the optional read-only Binance integration test.
- The old helper's cleanup report was dry-run; no real branches were deleted. The owner checkout ended on `main` and retained all four untracked files.

### Previous owner VMware attempt — 23 December (helper head `530769759d8b9fd152a651e239d052d4be106d2a`)

- Python 3.12.3. All five shell `bash -n` checks passed. The standalone `bash scripts/test_cleanup_branches.sh` run passed all seven assertions, including exact-ref fetch, untracked-file preservation, linked-worktree protection, symbolic remote HEAD exclusion, independent local/remote handling and both expected-SHA race guards.
- In the detached-worktree batch, PR #295 Ruff passed and mypy reported no issues in 20 source files. Pytest collected 627 items and returned **625 passed, 1 failed, 1 skipped in 49.51s**, 82% coverage. The sole failure was the cleanup regression pytest wrapper: `vm_test.sh` exports `REPO_ROOT` as its detached test worktree, and the shell fixture inadvertently inherited it for its cleanup subprocesses. Instead of operating on its own `$tmp_root/repo`, the cleanup helper changed directory to the detached test worktree and correctly rejected APPLY with `current branch is .`. This is a test-fixture environment leak; it does not show a defect in the production cleanup guard.
- PR #293 passed Ruff, mypy (21 files), and pytest **637 passed / 1 skipped in 40.94s**, 82% coverage. PR #294 passed Ruff, mypy (20 files), and pytest **639 passed / 1 skipped in 42.14s**, 82% coverage. Their skips were the optional read-only Binance public integration test.
- Final owner status remained `w1/vm-test-runner` and preserved all four untracked files. The real cleanup stage was dry-run; no owner branches were deleted.
- Worker 1 corrected the fixture at commit `76dd07fe47968eaf22a66958ed093ae7401251a4`: both dry-run and APPLY subprocesses explicitly receive `REPO_ROOT="$repo_dir"`, and the fixture asserts that each invocation reports that repository path. This fixture correction is not yet VMware-tested or Worker 2-reviewed. No full-suite PASS for PR #295 is claimed.

### Final owner VMware batch — 23 December (helper head `799b27c5cce918f9b9c85ed46890386660c61f17`)

- Python 3.12.3. The five shell syntax checks all passed, and the standalone cleanup fixture passed all seven assertions.
- PR #295 / exact head `799b27c5cce918f9b9c85ed46890386660c61f17`: Ruff passed; mypy clean in 20 source files; pytest **626 passed, 1 skipped, 0 failed in 41.37s**, 82% coverage. The corrected pytest wrapper strips inherited `REPO_ROOT`, and the fixture pins and verifies both nested cleanup runs against its temporary repo.
- PR #293 / exact head `9d95cac4033158d6cd9281344f672d3c9c061edc`: Ruff passed; mypy clean in 21 source files; pytest **637 passed, 1 skipped, 0 failed in 40.88s**, 82% coverage.
- PR #294 / exact head `0c6d8696aef4b57ee18cfbd115b63a06c21b9227`: Ruff passed; mypy clean in 20 source files; pytest **639 passed, 1 skipped, 0 failed in 42.86s**, 82% coverage.
- The single skip on each branch was the optional read-only Binance public integration test at `tests/test_market_intelligence.py:3170`, gated by `BINANCE_PUBLIC_INTEGRATION=1`.
- Expected and actual SHAs matched for all three detached worktrees. All three branches printed PASS and the runner ended `ALL_BRANCHES=PASS`.
- The final repository cleanup stage was DRY-RUN; no owner branch was deleted. The owner checkout remained `w1/vm-test-runner` and all four untracked owner files were preserved. Full transcript is committed at `docs/coordination/vm_results/2026-12-23-w1-vm-test-runner-799b27c.txt`.
- Worker 2 has approved the helper/fixture correction. The complete no-merge owner acceptance gate is now green; only the human-controlled merge-mode run remains.

### Current PR #295 helper implementation — Worker 2-reviewed and owner-VM validated

The latest Worker 1 branch contains follow-up hardening after the failed preflight:

- `scripts/vm_test_git_helpers.sh` explicitly fetches a named remote task branch using a refspec, so the VM runner also works in a single-branch clone.
- `scripts/vm_test.sh` pins the fetched SHA to the advertised remote SHA, then tests that commit in a detached temporary Git worktree with a temporary HOME. It no longer switches the owner's main worktree between task branches; it does not copy owner .env, databases or local data into the temp worktree.
- `scripts/cleanup_branches.sh --dry-run` fetches refs and reports candidates without switching/pulling, pruning, or deleting branch refs. Applying cleanup requires the active checkout to be `main` and local `main` exactly equal to `origin/main`; it does not switch branches.
- Cleanup skips branches checked out in linked worktrees, excludes symbolic `refs/remotes/origin/HEAD`, processes local and remote refs independently, and keeps expected-SHA / expected-OID compare-and-delete guards.
- The expanded bare-repository fixture covers exact task fetch under a single-branch refspec, dry-run preservation of colliding and unrelated untracked files from a non-main branch, linked-worktree branch protection, symbolic remote HEAD exclusion, independent local/remote refs, and remote/local ref movement after the pre-check. The standalone fixture passed seven assertions and the corrected fixture also passed in pytest. Commit `76dd07fe47968eaf22a66958ed093ae7401251a4` strips inherited `REPO_ROOT` from the pytest subprocess environment, explicitly sets `REPO_ROOT` to the temporary fixture repo for both cleanup runs, and asserts the reported path and APPLY mode. Worker 2 APPROVED this correction; the final exact-head VMware batch passed as recorded above.
- Worker 1 created [H-W1-to-W2-001](docs/coordination/handoffs/H-W1-to-W2-001-vm-worktree-and-cleanup-safety.md) requesting Worker 2 review of the follow-up worktree, fetch and cleanup-safety changes. Worker 2 subsequently **APPROVED** the helper and expanded fixture source at `35b5256316ca6c4f3f847044325713478c936c9a` (review `6462276149`). A tree comparison confirms the six helper/script/test files reviewed at that SHA are byte-for-byte unchanged on the current PR #295 head; only README, this handover and W1 coordination docs changed afterward. H-W1-to-W2-001 is resolved by this approval.
- The helper runner and expanded fixture now have exact-head owner VMware acceptance at `799b27c5cce918f9b9c85ed46890386660c61f17`; all checks passed. Worker 2 APPROVED the wrapper/fixture correction at source head `76dd07fe47968eaf22a66958ed093ae7401251a4`. The next human action is the merge-mode batch in dependency order; Worker 1 must not merge.

### Required owner VMware command

From `~/GitHubTraderBot`, first preserve the four untracked files and all owner data. Switch only to the helper branch and fast-forward it; do not run `git clean`, `git reset` or `git stash`.

```bash
cd ~/GitHubTraderBot
git status --short --branch
git fetch origin
git switch w1/vm-test-runner
git pull --ff-only origin w1/vm-test-runner
EXPECTED="$(git ls-remote origin refs/heads/w1/vm-test-runner | awk 'NR == 1 {print $1}')"
ACTUAL="$(git rev-parse HEAD)"
printf 'EXPECTED=%s\\nACTUAL=%s\\n' "$EXPECTED" "$ACTUAL"
test "$ACTUAL" = "$EXPECTED" || exit 1

bash scripts/vm_test.sh \
  w2/worker2-audit-reviews-coordination-20261223 \
  w1/vm-test-runner \
  w1/durable-exchange-state-hardening \
  w1/spot-accumulation-execution \
  w1/exchange-strategy-contracts
```

Paste the complete output including the exact helper SHA, shell checks, every fixture PASS line, expected/actual SHAs for each detached worktree, Ruff/mypy/pytest counts and coverage, cleanup dry-run report, and final `git status --short --branch`. The new runner uses detached temp worktrees, and the no-merge cleanup is dry-run only. Expected: the owner's current branch remains the helper branch and its four untracked files remain untouched.

### Merge dependency / next steps

1. The exact owner no-merge VMware batch is green at helper head `799b27c5cce918f9b9c85ed46890386660c61f17`; Worker 2 approved the #295 correction and the full transcript is saved in `docs/coordination/vm_results/`.
2. Run the human-controlled merge-mode helper in this dependency order: PR #296 first (publish the money-path review files), then #295, #293, #294 and #297. The helper reruns Ruff/mypy/pytest against each exact advertised head, merges only passing heads and applies branch cleanup after the batch. Check `gh` is installed/authenticated. Do not run merge mode from this Worker 1 task; the human owns the VM and merges.
3. PR #292 remains Worker 2's separate active docs task; leave its branch/PR untouched.
4. Issue #94 still blocks new training/backfill/promotion: use GET-only inspection of an already-running loopback runtime to establish fresh quote capture, positive point-in-time spread coverage for every selected held-out signal, and exhaustive exact-instrument corporate-action eligibility. Do not mutate owner DB/catalogue/WAL/SHM/settings/registry or paper ledger.
5. Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, credentials blank. Runtime wiring and production durable local-state integration remain incomplete; account/region permissions, BNB discount eligibility and multi-asset fee attribution remain unresolved.

**Stop reason for Worker 1:** A — the validation-only exact-head VMware batch is complete and green. The only remaining operation is the human-owned merge-mode rerun, which tests and merges the ordered batch; Worker 1 cannot run the human VM or merge PRs.


---

# Next-session handover — Crypto AI Trader

## CURRENT AUTHORITATIVE CHECKPOINT — 22 December 2026 (Sydney)

**Current `main`:** `df102f4285116461a7f9dfcd83e18210c6c10efc` (PR #288 merge commit). The following historical checkpoint entries are retained as an audit trail; this section supersedes their earlier “open”, “pending” and pre-acceptance status.

### Merged changes
- **PR #287** merged 2026-12-22 03:30:08 UTC as normal merge commit `b3864ee9808140a85dcb59501072146177e18000`. It adds dynamic/account-specific Binance Spot filters, price-band references, order/asset limits, cached symbol metadata, and HTTP-mock coverage for 429 Retry-After backoff and persistent halt after repeated 503 read errors.
- **PR #288** merged 2026-12-22 03:31:00 UTC as normal merge commit `df102f4285116461a7f9dfcd83e18210c6c10efc`. It fixes the deferred protective-exit quote-basis bug and includes the type/fixture corrections required by the final combined validation. When the post-cancellation quote is unavailable, the journal records `executable_quote_unavailable` and `executable_price=None`; the stale ticker from another instrument is not reused.

### Final VMware validation — exact combined head
- Owner-confirmed branch: `fix/protective-exit-unavailable-quote-audit-20261222`; exact tested commit: `5f51d78790af3f84f753bdc68b6df8227acb6380`.
- Python 3.12.3. Ruff: **All checks passed!** Mypy: **Success: no issues found in 20 source files**. Pytest: **620 passed, 1 skipped, 0 failed in 42.68s**. Coverage: **82%** (12,936 statements; 2,330 missed).
- The only skip was `tests/test_market_intelligence.py:3170`, the optional read-only Binance public integration check gated by `BINANCE_PUBLIC_INTEGRATION=1`. It was not enabled; no live integration result is claimed.
- PR #287 merged first with a normal merge commit; PR #288 merged second with a normal merge commit. The final passing run covered the exact PR #288 head before merge.

### Owner-local preservation and safety
- The owner's checkout was `/home/b/GitHubTraderBot`. The final reported `git status --short --branch` retained these four untracked files: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`. Do not stage, edit, delete, clean or reset them.
- No owner database, WAL/SHM, paper ledger, model artifact or settings file was read or modified. No credentials, account, testnet or live order was used.
- Live trading remains disabled. The Spot adapter is not wired into the application runtime, there is no production durable `LocalExchangeState`, account/region permissions were not established, and BNB discount / multi-asset commission handling remain incomplete. TWAP/VP inclusion in the general order-count estimate is conservative and may false-positive block.

### Progress / Next
1. Fast-forward the local `main` checkout to `origin/main` without cleaning the working tree. Preserve the four untracked files above; do not run `git clean`, reset or destructive cleanup.
2. Resume issue [#94](https://github.com/NOMORE-M/crypto-ai-trader/issues/94) using GET-only owner-data review: establish fresh quote status, positive point-in-time spread coverage for every selected held-out signal, and exhaustive exact-instrument corporate-action eligibility.
3. Do not train/backfill, promote models, mutate owner databases/catalogues/settings, or enable live execution.

**Last updated:** Tuesday, 22 December 2026 (Sydney)  
**Current main:** contains code-bearing PR #280 plus documentation-only follow-ups #281–#284; PR #284 is merge commit `3c8eb1f3d463568cc53c723b69c5ee3ae3fd2435` (merged 2026-12-21 23:37:15 UTC). The latest code-bearing merge remains PR #280.  
**Purpose:** Continue issue #94 owner-data acceptance after the exact-head VMware validation and merge of PRs #279 and #280. Keep tracked repository changes GitHub-only, preserve local user files, do not run training/backfill during the data audit, and do not enable live trading.

# Next-session handover — Crypto AI Trader

**Last updated:** Tuesday, 22 December 2026 (Sydney)  
**Current main:** PR #286 merge commit `8183f98c8d0eac97a1ccc1b912e1344a828ff524`. Draft PR #287 and stacked PR #288 remain open; no merge of either is authorized yet.  
**Active VMware validation branch:** `fix/protective-exit-unavailable-quote-audit-20261222`; latest correction commit `353721b76361c1c7754d305c9d3474076a5c5f65`.  
**Purpose:** Complete exact-head quality acceptance of the combined Binance adapter and protective-exit changes, preserve owner-local files, then resume issue #94 GET-only owner-data acceptance. Do not train, backfill, promote models or enable live trading.

## Current VMware validation checkpoint — combined PR #287/#288

- The owner's checkout is `/home/b/GitHubTraderBot`, remote `git@github.com:NOMORE-M/crypto-ai-trader.git`. The owner confirmed the branch `fix/protective-exit-unavailable-quote-audit-20261222` and exact head `d551240830f12c4114802d20009ceafffd2c13b7`.
- The full suite was run with the repository `.venv` on Python 3.12.3. Ruff passed. Mypy reported seven errors in `src/crypto_trader/exchanges/binance/spot.py`. Pytest reported **618 passed, 2 failed, 1 skipped in 40.39s**; coverage was **82%** (12,930 statements; 2,330 missed). The optional read-only Binance public integration test was the one skip.
- The two pytest failures were: (1) `test_binance_open_orders_resolve_many_untracked_symbols_with_one_metadata_request`, whose mock represented 0.1 filled units with cumulative quote quantity zero; (2) `test_deferred_exit_does_not_reuse_another_instruments_quote_basis`, whose total ticker-call count assertion expected exactly two but observed three while the substantive deferred-state assertions succeeded.
- Correction commit `353721b76361c1c7754d305c9d3474076a5c5f65` updates the filter map to an explicitly validated `dict[str, dict[str, Any]]`, renames the shadowed tracked-instrument/metadata local variables, corrects the inconsistent partial-fill fixture to cumulative quote amount 10, and makes the protective-exit test assert that the intended second-read exception was actually injected. The protective-exit test now disables unrelated open-order advancement and continues to verify the exact deferred reason, trigger, side, quote basis, absent executable price and retained position.
- **No validation result exists yet for commit `353721b76361c1c7754d305c9d3474076a5c5f65`.** The red result on `d551240...` must not be reported as green. Do not merge PR #287 or #288 until the full suite passes on the exact current PR #288 head.
- The four owner-local untracked files observed in `git status` remain: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`. Do not stage, edit, delete, clean or reset them. No local databases, WAL/SHM files, model artifacts or paper ledger were read or changed.

### Progress / Next

1. In `/home/b/GitHubTraderBot`, fetch and fast-forward the existing PR #288 branch; confirm `git rev-parse HEAD` equals `353721b76361c1c7754d305c9d3474076a5c5f65`.
2. Use `./.venv/bin/ruff check src tests`, `./.venv/bin/mypy` and `./.venv/bin/pytest --cov=crypto_trader --cov-report=term-missing`. Capture each stage and the final Git status; no early-exit shell wrapper is required.
3. If all three stages pass on the exact head, merge PR #287 first with a normal merge commit (not squash/rebase), retarget PR #288 to `main`, verify its remaining diff is only the intended incremental fix/docs, and merge only after confirming ancestry and unchanged tested code. If red, diagnose and rerun; do not merge.
4. After both code PRs are merged, continue issue #94 with GET-only review of owner quote-cadence/spread and exact-instrument corporate-action evidence. Do not run training or backfill, mutate databases/catalogues/settings, or enable live execution.

---

# Next-session handover — Crypto AI Trader

**Last updated:** Tuesday, 22 December 2026 (Sydney)  
**Current main:** PR #286 merge commit `8183f98c8d0eac97a1ccc1b912e1344a828ff524`. Draft PR #287 and stacked PR #288 remain open; neither is ready to merge.  
**Active VMware validation branch:** `fix/protective-exit-unavailable-quote-audit-20261222`; latest source correction `44dff84184dae369a1564a0a6cc161939d5d0e91`.  
**Purpose:** Complete exact-head quality acceptance of the combined Binance adapter and protective-exit changes, preserve owner-local files, then resume issue #94 GET-only owner-data acceptance. Do not train, backfill, promote models or enable live trading.

## Current VMware validation checkpoint — combined PR #287/#288

- The owner's checkout is `/home/b/GitHubTraderBot`, remote `git@github.com:NOMORE-M/crypto-ai-trader.git`. The owner confirmed the active branch `fix/protective-exit-unavailable-quote-audit-20261222`.
- First combined run on `d551240830f12c4114802d20009ceafffd2c13b7` (Python 3.12.3): Ruff passed; mypy reported seven errors; pytest reported **618 passed, 2 failed, 1 skipped in 40.39s**; coverage 82%. Those two tests were corrected on the PR branch.
- Second combined run on exact head `bc89ee672d3eee0a70458c9abc705778e1248ed9` (Python 3.12.3): Ruff passed; mypy reported one remaining error at `spot.py:435` because the conditional expression supplied an optional mapping to a non-optional helper; pytest reported **620 passed, 1 skipped, 0 failed in 40.14s** and **82% coverage** (12,935 statements; 2,330 missed). The one skip was the optional read-only Binance public integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`.
- Source fix `44dff84184dae369a1564a0a6cc161939d5d0e91` introduces the selected NOTIONAL/MIN_NOTIONAL filter as a local optional mapping and calls the required-integer parser only after an explicit non-None check. This is a typing/narrowing correction; no trade behavior change is intended.
- **No full validation result exists yet for the current commit after the docs-only checkpoint that follows `44dff...`.** Verify the live PR #288 head before running; no merge until Ruff, mypy and pytest all pass on the exact head.
- The four owner-local untracked files observed in `git status` remain: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`. Do not stage, edit, delete, clean or reset them. No local databases, WAL/SHM files, model artifacts or paper ledger were read or changed.

### Progress / Next

1. In `/home/b/GitHubTraderBot`, fetch and fast-forward the existing PR #288 branch; verify the exact live PR head given in the next-session status.
2. Use `./.venv/bin/ruff check src tests`, `./.venv/bin/mypy` and `./.venv/bin/pytest --cov=crypto_trader --cov-report=term-missing`. Capture each stage and the final Git status; do not use a shell early-exit wrapper.
3. If all three stages pass on the exact current head, merge PR #287 first with a normal merge commit (not squash/rebase), retarget PR #288 to `main`, verify its remaining diff is only the intended incremental fix/docs and preserve the tested code tree. If red, diagnose and rerun; do not merge.
4. After both code PRs are merged, continue issue #94 with GET-only review of owner quote-cadence/spread and exact-instrument corporate-action evidence. Do not run training or backfill, mutate databases/catalogues/settings, or enable live execution.

---

## Latest continuation checkpoint — 22 December 2026 (Sydney; PRs #279/#280 merged)

### Merged changes

- **PR #279** — [read-only quote snapshot batch-cadence diagnostics](https://github.com/NOMORE-M/crypto-ai-trader/pull/279). Merged 2026-12-21 22:56:22 UTC as merge commit `ccfd74713bda7a3edc3d4803751068d8c8903d37`. Adds cross-symbol batch counts, receive-time spans, missing/duplicate identities, daily batch distributions, aligned slots and inter-batch gaps. Both quote-continuity and batch-cadence SQL queries accept only JSON-integer `bucket_start_ms`; fractional values remain invalid.
- **PR #280** — [configurable paper hard-risk limits](https://github.com/NOMORE-M/crypto-ai-trader/pull/280). Merged 2026-12-21 22:56:41 UTC as merge commit `ec307f8b3ca442da8f332d747eafe5023efea4aa`. Exposes the existing order-notional, per-instrument exposure, total exposure, daily loss and drawdown defaults through validated environment/dashboard settings. Boolean values are rejected in integer/float configuration slots.
- PR #279 was merged first with a merge commit so its commit ancestry is preserved inside PR #280. Both feature branch refs were automatically deleted after merge.
- At PR #280's code-merge point, `main` tree SHA `0bf85c9bca58cd6e9bf055e0fc21ae9256aeea7d` exactly matched the tree of the VMware-tested commit `7964281346b4e5c6736c7ddbbadac7859fde1a8c`. Documentation-only follow-ups PR #281 and #282 then merged; the current `main` tree still has all 37 `src/` and `tests/` blobs identical to the tested integration head.

### Owner VMware validation — exact combined head

Python **3.12.3**; exact tested commit `7964281346b4e5c6736c7ddbbadac7859fde1a8c`; command:

```bash
ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing
```

- Ruff: **All checks passed**.
- Mypy: **Success: no issues found in 20 source files**.
- Pytest: **601 passed, 1 skipped, 0 failed in 55.61s** (602 collected).
- Total coverage: **82%** (12,633 statements; 2,312 missed).
- The single skip is `tests/test_market_intelligence.py:3170`, the optional read-only Binance public integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. No private exchange account, credentials, testnet or live order was used.
- Earlier runs stopped at Ruff B905 and then at a missing Ruff executable; neither was a code-test result. The final run above completed all three stages successfully.
- Hosted Actions quality jobs for the merge pushes reported failures with no executed step details. VMware output above is the acceptance record; hosted results were not used to approve the merge.

### Delivered behavior and constraints

- PR #279's quote batch report is diagnostic and read-only. Batch size/cardinality does not prove exact historical universe membership, quote validity at the model feature cutoff or selected-signal spread coverage.
- PR #280 preserves the previous paper risk defaults while making them explicit operator settings. These paper controls do not provide a separate absolute base-quantity cap or finish live risk integration.
- Current runtime remains paper-only: `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`; keep private credentials blank. No production durable `LocalExchangeState` provider or application runtime wiring exists for Binance Spot. Dynamic/account-specific filters, full account fee treatment and account permission verification remain incomplete.
- No new walk-forward out-of-sample performance, calibration, after-cost return, drawdown/time-underwater or complete multi-cycle/DCA result was generated. Do not claim profitability or validated cycle-low detection.
- The owner rescue branch `rescue/pre-switch-20261222` preserves detached local commit `033b663e047da29d32fc067e8084d6437d97a690`. Keep it until separately reviewed; do not clean/reset local workspace or remove untracked files.
- Three stale GitHub refs remain for review: `docs/2026-12-22-audit-research-inventory`, `feat/dashboard-log-tab-20261222` and `fix/daily-mark-to-market-loss-20261222`. They are not active PR heads. The connected repository tool surface in this session does not expose branch deletion. The docs-only PR #281 and #282 branches were automatically deleted.

### Remaining work and constraints

- Issue [#94](https://github.com/NOMORE-M/crypto-ai-trader/issues/94) remains open. Engineering diagnostics now include quote snapshot batch cadence, but owner-local quote continuity/freshness, complete point-in-time spread evidence for all selected held-out signals, and exact-instrument corporate-action eligibility remain acceptance gates.
- The checked-in corporate-action catalogue example is empty. Do not infer no-action coverage from missing events, OHLC jumps, partial source checks or a current token/contract crosswalk.
- Do not train, backfill, change catalogues/settings or inspect/modify live paper SQLite/WAL/SHM files during the next diagnostic step.

### Progress / Next

1. Confirm the exact active owner market-data directory and that broad quote capture was deliberately enabled after disk/backup review. Use the documented read-only command in `docs/LOCAL_PAPER_SOAK_RUNBOOK.md` (`crypto-ai-trader-sqlite coverage --data-dir <active-data-dir> --timeframe 5m --include-quote-continuity --include-quote-batch-cadence`). The runbook's `/mnt/archive/crypto-ai-trader/data` value is an example and must only be used if it is still the active source.
2. Review batch sizes, receive-time spans, missing slots/gaps and inventory age; do not interpret reference ticker cardinality as exact historical batch membership. Confirm point-in-time quote freshness and positive spread coverage for every selected held-out signal separately.
3. Establish complete exact-instrument corporate-action eligibility for the exact proposed universe and training window from official, time-valid sources. Keep catalogue changes owner-reviewed and fail closed where evidence is missing.
4. Only after gates 1–3 pass, run fresh chronological purged walk-forward evaluation with unseen-instrument holdouts, buy-and-hold/naive baselines, calibration, complete fees/slippage/spreads, drawdown and time-underwater. Do not reuse the examined holdout for tuning.
5. Continue the 90-day consecutive paper-soak evidence. Keep Spot-first, no leverage, and scaled entries/exits research-only until independent evidence passes.
6. Live integration remains blocked pending durable local state, runtime wiring, dynamic filters/fees, an absolute quantity cap, account eligibility, paper-soak evidence, and explicit owner approval `enable live trading`.



**Last updated:** Monday, 21 December 2026 (Sydney)  
**Purpose:** Continue the integrated paper-only release through GitHub-only tracked changes, with owner VMware used for exact-head validation. The 72-hour soak is optional release/stability evidence, not a prerequisite for engineering work. No external logins, API keys, personal tokens, paid RPC services or private exchange credentials are to be used in the current research/development phase. Use public Binance market-data endpoints for exchange data; use public explorer pages and official notices where available for corporate-action leads, and leave unverifiable coverage incomplete. Keep training disabled until the owner-local corporate-action evidence and point-in-time spread gates are defensible, then evaluate early LONG entry timing and after-cost economics before any model-complexity change.

## Latest continuation checkpoint — 21 December 2026 (Sydney)

### Dashboard graceful disconnect control — issue #267 / PR #268 merged

- The owner requested a UI backup to stop the application when terminal access or Ctrl+C is unavailable. Issue [#267](https://github.com/NOMORE-M/crypto-ai-trader/issues/267) tracks this feature.
- PR [#268](https://github.com/NOMORE-M/crypto-ai-trader/pull/268) merged on 21 December 2026 at 12:55:28 UTC as `2e02b95a8778d3214ab23d23b89e210d33bd8b53`. The exact tested PR head was `51c52146dcc4dd88a8105838b1c53fabe43ffc23`.
- Owner VMware validation on that exact head, Python 3.12.3: Ruff passed; mypy passed (14 source files); pytest **581 passed, 1 skipped in 45.02s**; coverage **83%**. The sole skip is the opt-in read-only Binance public integration test (`BINANCE_PUBLIC_INTEGRATION=1`). GitHub Actions jobs showed `runner_id=0` with no steps, so they did not allocate a runner or execute tests; the validation evidence is the owner's VMware run.
- UI: always-visible **Disconnect** button with explicit confirmation. It POSTs to loopback-only, same-origin `/api/runtime/stop`; returns stopping/already-stopping/not-running/unavailable without exposing a process-kill API.
- The scheduler stop request is marshalled from the dashboard HTTP thread with `loop.call_soon_threadsafe`. The current cycle completes, then the existing runtime shutdown path waits for quote-capture, protective-monitor, history-bootstrap and any in-flight training tasks to finish their existing cleanup, closes stores and dashboard, and exits. No PID kill, force-close, database deletion or settings change is used.
- The confirmation warns that paper positions remain stored but protective-exit monitoring stops while the application is disconnected and resumes only after restarting the app. This is a graceful stop, not a forced emergency kill; a blocked in-flight operation can delay shutdown.
- Regression coverage includes a rejected foreign Origin, accepted stop from the dashboard worker thread, duplicate stop handling, non-running response and orderly completion after an active cycle is released.
- Next: the owner should inspect `git status --short --branch`, fast-forward the existing VMware checkout to `main`, then start/restart the app through its normal procedure so the merged dashboard code loads. Preserve all untracked/local files; do not reset or clean. Do not launch a second instance or kill an existing process manually. Do not mutate the active database or its WAL/SHM files.
- Issue #94's latest effective-database audit found 616,796+ `spot_quote_snapshot_5m` records across the 542-instrument scope, but only from 16 Dec onward; the 99-point/instrument pre-split feature grid found 2,089 valid-spread cutoffs of 53,658 total (3.9% overall, 79.9% within quote-covered cutoffs). Snapshot continuity audit found 1,105 bucket timestamps, 993 exact 542-symbol buckets, 64 overfull buckets (up to 1,086 rows), 414 missing slots and a largest gap of 535 minutes. These are read-only diagnostics, not selected-signal/held-out acceptance. Keep training disabled and corporate-action gate closed.


## Latest continuation checkpoint — 22 December 2026 (Sydney)

### Dashboard Logs page — issue #270 / PR #270 in progress

- The owner requested a dedicated dashboard location for application logs rather than relying only on the tmux terminal. Issue [#270](https://github.com/NOMORE-M/crypto-ai-trader/issues/270) tracks the feature; branch: `feat/dashboard-log-tab-20261222`.
- The current design adds a **Logs** navigation page with timestamp, level, logger name and message; a minimum-severity filter; manual refresh; and automatic refresh every 10 seconds while the Logs page is open.
- Backend: a thread-safe in-memory `ApplicationLogBufferHandler` is attached to the `crypto_trader` logger by `configure_logging`. It retains at most 2,000 records and caps each message at 4,000 characters. The read-only loopback `GET /api/logs?limit=300` endpoint validates limits from 1 through 500; the browser displays up to 300 latest entries and uses text-only DOM insertion.
- The log tail is process-local and resets on application restart; it does not recover earlier output from the previous tmux terminal. No log file, SQLite table, or persistent logging store is added. The feature does not change trading behaviour or configuration.
- Tests added for buffer ordering, bounded retention, per-message truncation, endpoint response shape and invalid limits, plus dashboard page/controls. **No Ruff, mypy or pytest result has been run or claimed yet.** The final exact PR head must pass the full owner VMware command before merge.
- PR #268's Disconnect feature has already merged and passed owner VMware validation (581 passed, 1 skipped; 83% coverage). The owner fast-forwarded `~/GitHubTraderBot` to `525e886b0dcd073f1e4b9399e8afab8f5e2cb9af`, preserving the four existing untracked files, then gracefully stopped the old process via its original tmux pane and started the updated application. The owner verified HTTP 200 on `/api/health` and the `disconnect-button` element in the served page. Do not assume this current runtime contains the Logs tab until the new PR is merged and a normal restart is completed.

### Progress / Next — 21 December 2026

- PR #249 remains the preceding code merge: 2026-12-21 03:27:54 UTC, `02087ab17e03b9bfcb2f9291ac28de7b36bffd03`. PR #250 was the intervening documentation checkpoint: `6afbbc11d44feb08521bee884c04302a783535bb`.
- PR #251 was closed without merging after its exact-head VMware run stopped at one Ruff `I001` import-order issue; because the command used `&&`, mypy and pytest did not run. PR #252 carried the same source fixes/tests with the import order corrected.
- **PR #252 merged:** 2026-12-21 03:43:52 UTC as squash commit `762bf6f61c635be1443a2ed3c9ed1128819baa71`; exact tested PR head `99d7fbf4cac358b3f562c532643409c00838497c`.
- **Owner VMware validation — exact PR #252 head, Python 3.12.3:** Ruff **All checks passed**; strict mypy **Success: no issues found in 14 source files**; pytest **574 passed, 1 skipped, 0 failed in 54.60s**; coverage **83%** (11,211 statements; 1,960 missed). The sole skip is `tests/test_market_intelligence.py:3105`, the optional read-only Binance public integration test requiring `BINANCE_PUBLIC_INTEGRATION=1`.
- The merged code rejects locked bid/ask books for round-trip-cost estimation, includes a conservative positive reserve for configured paper slippage in market-order risk notional, and checks market minimum-notional against the simulated side-specific fill price including slippage. Limit orders continue to use the submitted limit price.
- No training, backtest, walk-forward or owner-data evaluation was performed. The corporate-action catalogue remains owner-local and unverified; issue #94's quote/spread and selected-signal economics gate remains open. Keep `APP_MODEL_TRAINING_ENABLED=false`, paper-only and live trading disabled.
- Documentation-only PR #253 merged at 2026-12-21 03:46:10 UTC as `251513e7acd90c31980b10681adb0073b8adf494`; PR #254 finalized its merge metadata at 03:46:57 UTC as `44c4b221d6e14c771e3187de6bbfb818d2dcce75`.
- **Owner VMware checkout sync — 21 December:** the owner ran `git status --short`, `git fetch origin`, `git switch main`, `git pull --ff-only origin main` and `git rev-parse HEAD`. The checkout fast-forwarded from `958bbf5` to `44c4b221d6e14c771e3187de6bbfb818d2dcce75`; Git reported 12 tracked files changed (380 insertions, 47 deletions). The pre-sync status showed exactly four untracked files—`.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`—and they remained listed after the sync. They were not staged, altered or deleted. No Python tests were run in this sync transcript; PR #252's suite remains accepted on its separately recorded exact tested PR head. The later documentation-only merges #256–#258 advanced `main` beyond the owner's observed sync SHA; a future `git pull --ff-only origin main` will bring the checkout current without touching the four untracked files.
- **Protective-exit minimum-notional edge:** issue [#255](https://github.com/NOMORE-M/crypto-ai-trader/issues/255) records the statically traced case where a plan is valid at average entry, then triggers when executable notional is below `min_notional`. PR #260 adds a persisted deferred state and deterministic regressions; the owner VMware run remains pending. Preserve the minimum-notional gate and position.
- Documentation-only PR #256 merged at 2026-12-21 03:52:21 UTC as `bc183c4eae354ee19416bdd6518d6b93001971a8`; PR #257 finalized its metadata at 03:52:58 UTC as `6087c3b5f4ba24baf87f9e16a74b37d5aeb99722`; PR #258 finalized PR #257's metadata at 03:53:35 UTC as `c947954315cbc500fda9851fce58f9584b1c685a`. These are documentation-only and do not change application code.


- **Latest owner VMware main sync:** after the earlier sync to `44c4b221d6e14c771e3187de6bbfb818d2dcce75`, the owner fast-forwarded again to `f156c071823df611d22160f15c6d8a8fee5204c1`. That second pull contained documentation-only changes (4 files; 52 insertions, 7 deletions); no Python tests were run in the sync transcript. Preserve the four untracked files recorded above.
- **Documentation checkpoint:** PR #259 finalized PR #258's metadata and merged at 2026-12-21 03:54:19 UTC as `f156c071823df611d22160f15c6d8a8fee5204c1`.
- **Issue #255 branch under review:** `fix/protective-min-notional-deferred-20261221`, intended PR #260. The branch first adds failing regressions, then adds additive SQLite fields for deferred reason/trigger/side/price basis/executable price/minimum/last-check time. The trigger remains latched through price rebound and restart. A preflight below minimum records the deferral without persisting an order; when the price becomes valid, the plan is cleared and the order is submitted against the same already-validated ticker snapshot. If no fresh executable quote is available after a trigger, the trigger is also latched as unavailable rather than discarded.
- The read-only portfolio API now reports deferred protective-exit status, reason, protected quantity, trigger, side, price basis, executable price, minimum notional and last-check timestamp. Reconciliation checks deferred-state metadata and the recorded below-minimum arithmetic.
- Regression coverage added for LONG SELL and SHORT BUY deferral/recovery, slippage, partial protected quantity and subsequent partial protective fills, repeated monitor polls, persistence across module restart, additive migration from an older exit-plan schema, reconciliation and portfolio-status visibility. **No Ruff, mypy or pytest result exists yet for this branch.** The final exact PR head must receive the full owner VMware command before merge.

### GitHub and owner-workspace state

- Repository: private NOMORE-M/crypto-ai-trader. `main` is at `f156c071823df611d22160f15c6d8a8fee5204c1` after documentation-only PR #259 (03:54:19 UTC); it also includes code PR #252 (`762bf6f61c635be1443a2ed3c9ed1128819baa71`) and PR #249 (`02087ab17e03b9bfcb2f9291ac28de7b36bffd03`). GitHub automatically deletes merged PR head branches. PRs #248 and #251 are closed without merging; leave those historical branches untouched. PR #260 is open from `fix/protective-min-notional-deferred-20261221` and its current final head is shown on the PR page; no VMware result has been supplied yet.
- PR #252's exact final head has passed the owner VMware suite and is merged. Do not re-run or reinterpret the old PR #251 Ruff-only result as a PR #252 failure.
- The latest supplied full green owner test is PR #252 exact head `99d7fbf4cac358b3f562c532643409c00838497c` (574 passed, 1 skipped, 83% coverage). The supplied transcript does not include a post-test `git status --short`; preserve all owner-local files, databases, WAL/SHM, model artifacts and worktrees when syncing.

### Latest owner process check — 21 December 2026 (Sydney)

The attempted read-only request to `http://127.0.0.1:8765/api/settings` failed with `ConnectionRefusedError`. A separate `ss`/`pgrep` check returned no listener on ports 8765, 8000 or 8080 and no matching `uvicorn`, `gunicorn`, `crypto_trader` or `learning_application` process.

- The application service is not running at this observation point. The runtime API cannot currently provide effective settings, quote-capture state, saved training status, model registry details or the process-relative corporate-action catalogue path.
- No service was started, no training endpoint was called, and no database, catalogue, settings or model files were touched by these checks. This is application unavailability, not evidence of data loss.
- Do not start the application solely to complete this diagnostic. When the owner deliberately resumes normal operation, use the documented owner startup procedure, keep `APP_MODEL_TRAINING_ENABLED=false`, and begin with read-only GET endpoints. Do not call `/api/training/run` or enable scheduled training.
- The first `git worktree remove /tmp/crypto-ai-trader-pr239` completed successfully; the later repeated attempt failed because the worktree was already gone. A subsequent `git worktree list | grep` confirmed it is absent. Do not prune or remove unrelated historical worktrees.

### Historical owner-local runtime and saved-training diagnostics — 21 December 2026 (Sydney)

This is a historical snapshot from when the loopback service was running; the API timestamps below are UTC.

- **Runtime safety and cycle:** scheduler running; protective-exit monitor running every 5 seconds, 1,227 checks and zero errors; model_ready=false; trading_mode=paper; live_trading_enabled=false. The last cycle completed at 2026-12-20 14:36:37 UTC after processing 50 of 542 discovered instruments. It recorded 400 NO_TRADE decisions, zero directional decisions and zero submitted, filled or rejected orders; no cycle errors.
- **Quote capture and capacity:** capture enabled/running at 5m for USDT. The last success at 2026-12-20 14:34:59.879 UTC saved 542/542 observations, with zero missing symbols, invalid quotes or duplicate symbols. Reported age at query time was about 128 seconds. SQLite plus WAL/SHM totalled 28,971,066,472 bytes; disk free space was 57,828,761,600 bytes.
- **Saved training record (historical, before PR #239):** 43a04657a8af49eead2d640df9e2ab9d, status candidate_rejected, run completed 19 December 2026 13:23:55 UTC. It considered 542 instruments, registered eight candidates and promoted zero. Stored versions were surge-label v4, feature schema v3, market-feature v9, calibration v3, outcome-sampling v5 and candidate-evaluation v2; current expectations are v5/v3/v11/v3/v5/v3. Compatibility is false, corporate-action provenance is unavailable, and corporate-action exclusion diagnostics are unavailable.
- **Strategy/calibration gates:** each of the eight horizons reports held-out spread coverage below minimum and held-out net return unavailable. The 15m and 30m surge calibration audits additionally fail the minimum audit positive-class count. Some other horizon calibration statuses are acceptable, but they do not override the failed strategy/economic and compatibility gates. Runtime flags confirm training_enabled=false and runtime_task_running=false.

**Assessment:** the API snapshot showed the service and quote-capture task running at that observation time; the later archive audit found many missing five-minute buckets, so this does not establish continuity across the full measured period. The model and saved training artefact are not eligible. The all-NO_TRADE cycle is consistent with model_ready=false and the fail-closed corporate-action coverage gap, not evidence of a service crash. Current 542/542 observations do not establish historical source completeness or point-in-time selected-signal spread coverage. Do not start/restart the runtime, call /api/training/run, promote a candidate, change the snapshot multiplier, or relax compatibility/calibration/spread/net-return gates. Keep training disabled, paper mode active and live trading disabled.

### Follow-up live quote-capture status — 21 December 2026 (Sydney)

The owner queried the existing loopback `GET /api/quote-capture` after syncing the documentation-only PR #224. No runtime restart was performed or reported.

- `enabled=true`, `task_running=true`, `status="captured"`, timeframe `5m`, quote assets [`USDT`], maximum instruments 1,000.
- Last attempt: `2026-12-20T15:54:59.005814Z`. Last success: `2026-12-20T15:54:59.939Z`. Reported age at query: 219.527849 seconds. Last error type: null.
- Latest result: 542 selected, 542 observations saved, zero missing symbols, zero invalid quotes, zero duplicate symbols. Bucket start: `1797781800000` (2026-12-20 15:50:00 UTC).
- Storage: available=true; database 28,654,968,832 bytes; WAL 28,390,952 bytes; SHM 65,536 bytes; database plus WAL 28,683,359,784 bytes. Filesystem free 58,102,247,424 bytes of 210,239,463,424 bytes (about 27.6%).

**Interpretation:** this confirms the collector task was running and had completed one clean, full-universe batch at the sampled time. It does not establish continuous capture since 16 December, resolve the previously counted missing five-minute slots, or prove that the current process is running a particular source SHA. A later status query after a subsequent five-minute boundary can check whether the success timestamp/bucket advances; do not restart the runtime solely to obtain that evidence. Retain the earlier continuity and duplicate findings; do not clean or rewrite old rows.

### Later live quote-capture status — 21 December 2026 (Sydney)

The owner first ran the commands from the home directory, where Git correctly returned `fatal: not a git repository`; the system interpreter also did not expose `python` outside the project virtual environment. The owner then changed to `~/GitHubTraderBot`, activated `.venv`, and successfully queried the existing loopback service. The Git sync was not retried from the repository in the supplied transcript. No runtime restart was reported.

- Capture enabled and task running; status `captured`; timeframe `5m`; quote asset `USDT`; maximum instruments 1,000.
- Last attempt: `2026-12-21T01:40:02.662772Z`. Last success: `2026-12-21T01:40:03.746Z`. Reported age at query: 13.529907 seconds. `last_error_type=null`.
- Latest batch: 542 selected, 542 saved; zero missing symbols, zero invalid quotes and zero duplicate symbols.
- Bucket start: `1797817200000` = 2026-12-21 01:40:00 UTC. This is later than the previously recorded 2026-12-20 15:50:00 UTC bucket.
- Storage: database 28,668,276,736 bytes; WAL 12,005,712 bytes; SHM 32,768 bytes; database plus WAL 28,680,282,448 bytes. Filesystem free: 58,095,869,952 of 210,239,463,424 bytes.

**Interpretation:** this confirms a later successful complete-universe batch and that the collector task was running at the query time. It is encouraging point-in-time evidence, but it does not establish that every five-minute slot between the two observed batches was captured or remove the earlier measured continuity gaps. The API does not report the source SHA. Do not restart the runtime, rewrite historical rows or backfill old candles with later quotes.

### Owner-local quote-snapshot continuity and identity audit — 21 December 2026 (Sydney)

The owner ran read-only Python/SQLite queries against the database selected by `MARKET_DATA_DATABASE_PATH`, not the repository-local default file. No rows were inserted, updated or deleted.

- **Coverage horizon and row growth:** the `spot_quote_snapshot_5m` archive starts at 2026-12-16 05:45:14.047 UTC. The initial census returned 595,192 rows across 543 symbols, ending 2026-12-20 15:24:59.742 UTC. Subsequent snapshots returned 596,818 rows / 1,041 distinct bucket timestamps, then an identifier-format census totalling 597,360 rows. The latest persisted observation in that final census was 2026-12-20 15:44:59.812 UTC. This is only about four and a half days of forward capture and cannot reconstruct spreads for the earlier months of candle history.
- **Bucket continuity:** the bucket-level query at its observation point counted 1,040 distinct five-minute buckets against 1,270 possible slots between 2026-12-16 05:45 UTC and 2026-12-20 15:30 UTC: 230 missing slots, 205 separate gaps, and a longest gap of 90 minutes. Median spacing was five minutes; every timestamp aligned to a five-minute boundary. Every captured batch contained 542–543 symbols. A later count showed 1,041 distinct buckets, but the expected-slot/gap calculation was not rerun against the later endpoint, so 230 is the exact result of the earlier audit snapshot, not a live current gap count.
- **No per-batch universe collapse:** daily bucket counts were 178 (16 Dec, 543 symbols at least once), 238 (17 Dec), 237 (18 Dec), 246 (19 Dec) and 141 (20 Dec through the audited period); later per-batch reports showed 542 symbols per batch. These observations support whole-interval gaps more strongly than systematic partial-universe batches, but they do not identify why intervals were missed.
- **Observation retrieval cap:** `APP_MODEL_TRAINING_MAX_OBSERVATIONS=5000`. The quoted interval's per-symbol observation totals were no more than 1,099, with zero instrumentless/global observations in that interval. This cap did not displace the captured quote rows in the measured window.
- **Duplicate groups:** a read-only aggregate found 32,532 duplicate symbol/instrument/bucket groups and 32,532 extra rows; each repeated group had exactly two rows, schema version 1, two external IDs and two observed timestamps. Example IDs had the legacy form `SYMBOL:5m:BUCKET:RECEIVE_MS`, with two captures near the beginning and end of the same bucket. No manual cleanup or deduplication was performed.
- **PR #118 identifier transition:** PR #118 merged at 2026-12-17 11:25:09 UTC as `a3adf1c1b4f79ac0aa668d6ca7effc6de7124572`. Its source changed the external ID to the stable `SYMBOL:5m:BUCKET` form and its merge description explicitly says existing owner rows are not rewritten. The owner's ID census found 191,402 timestamp-suffixed legacy rows from 2026-12-16 05:45:14.047 through 2026-12-17 11:24:59.860, followed by 405,958 stable bucket-ID rows from 2026-12-17 11:29:59.834 through 2026-12-20 15:44:59.812. Sampled duplicate groups use the legacy format. This strongly supports historical pre-fix duplicates, while the full duplicate-group set was not separately cross-tabulated by ID format; do not claim that all 32,532 groups have been assigned conclusively.
- **Current process verification:** the recent stored IDs demonstrate stable-key writes after the PR #118 rollout, but database contents do not attest the currently running process's source SHA. The existing `GET /api/quote-capture` status reports enabled/task-running state, last attempt/success, error type and last result; it does not return a code SHA. Use that read-only endpoint for current status rather than restarting the runtime or relying on old log history.

**Assessment:** two separate data limitations remain: quotes cover only a short forward period, and the sampled five-minute schedule contains many missing buckets. The historic duplicate rows are consistent with the pre-PR #118 external-ID scheme; leave them intact. Continue to require point-in-time quote freshness and complete selected-signal spread evidence. Do not backfill by assigning later quotes to earlier candles, impute missing spreads, change the two-bar age limit, adjust model gates, or start training. The separate corporate-action catalogue coverage block remains unresolved.

### Three issuer-verified bStocks split adjustments

The owner retrieved individual public ADGM disclosures by BTech Services Limited (on behalf of BTech Holdings Limited), downloaded the PDFs under `/tmp/btech-corporate-actions`, and extracted their text with `pdftotext`. Their `Adjustment Date & Time` values are in Gulf Standard Time (GST, UTC+4):

| Instrument | Underlying action | Multiplier before → after | Issuer adjustment time (GST → UTC) | Pre-action → post-action price factor | Binance Spot resumption (UTC) |
|---|---|---:|---|---:|---|
| `SNDKB/USDT` | 8-for-1 forward split | 1 → 8 | 20 Nov 2026 06:59 → **02:59 UTC** | 0.125 | 20 Nov 2026 14:30 |
| `SNXXB/USDT` | 1-for-8 reverse split | 1 → 0.125 | 8 Dec 2026 13:23 → **09:23 UTC** | 8 | 8 Dec 2026 14:30 |
| `CYPHB/USDT` | 1-for-10 reverse split | 1 → 0.1 | 11 Dec 2026 08:29 → **04:29 UTC** | 10 | 11 Dec 2026 14:30 |

Issuer reports: [SanDisk bStocks / SNDKB](https://www.adgm.com/globalassets/market-disclosure/content/disclosure/disclosure-on-corporate-action-affecting-sandisk-bstocks_11_23_2026_06-29-50.pdf) (published 23 November); [Tradr 2X Long SNDK ETF bStocks / SNXXB](https://www.adgm.com/globalassets/market-disclosure/content/disclosure/disclosure-on-corporate-action-affecting-tradr-2x-long-sndk-etf-bstocks_12_14_2026_13-15-23.pdf) and [Cypherpunk Technologies bStocks / CYPHB](https://www.adgm.com/globalassets/market-disclosure/content/disclosure/disclosure-on-corporate-action-affecting-cypherpunk-technologies-bstocks_12_14_2026_13-17-54.pdf) (both published 14 December). Matching Binance notices: [SNDKB forward split](https://www.binance.com/en/support/announcement/detail/ec32e6657ae341b3b57f1b154c330c6d), [SNXXB reverse split](https://www.binance.com/en/support/announcement/detail/132fa53e22364ae894398952b56e779e), and [CYPHB reverse split](https://www.binance.com/en/support/announcement/detail/c1772bbe1c894676848286c854ce89f8).

- SNDKB's PDF was published on 23 November 2026. Its locally extracted SHA-256 is `79989c3f68a8c6e0eba87eb628e0b170f9d14479c4ed5b66573e7408eb79f53f`.
- SNXXB and CYPHB issuer disclosures were published on 14 December 2026.
- The issuer adjustment times occur inside the corresponding Binance trading suspensions. The associated Spot pairs resumed at 14:30 UTC on each event date. The issuer time is the exact reported multiplier-adjustment time; 14:30 is the first resumed trading observation, not the adjustment time. Do not substitute the 01:00 UTC eligibility snapshot.
- The pre-action-to-post-action price factors are SNDKB 0.125, SNXXB 8 and CYPHB 10. They are not the post-action multipliers and do not authorise rewriting historical OHLC candles.
- No on-chain transaction or `UIMultiplierUpdated` event log was retrieved. The issuer disclosures are a separate official source for these three positive adjustments; previous historical RPC failures remain provider-access failures, not zero-event evidence.

### Catalogue, training and model-quality decisions

- The owner-local `data/corporate_action_catalogue.json` has **not** been populated by this documentation update. A previous service-directory check found it missing; do not assume a different current state without a fresh read-only check.
- The runtime event currently stores one `source_url`; for Binance instruments its validator requires that URL to use a Binance-owned domain. If the owner later curates these events, retain the matching Binance notice as `source_url`; keep the ADGM/BTech issuer PDF as linked supporting evidence in the companion source-review record. The current event schema does not persist multiple supporting URLs as machine-readable fields.
- These are three verified positive events, **not** complete no-event coverage for those symbols, the 128 current bStocks crosswalk matches, or the 543-market historical archive. Do not set `complete=true` from the issuer event reports alone.
- Keep `APP_MODEL_TRAINING_ENABLED=false` until the intended owner-local event and coverage catalogue is verified. Keep paper mode and `LIVE_TRADING_ENABLED=false`; no live execution is implemented.
- The production regularised linear model remains the benchmark, and early-surge/first-passage heads remain research-only. There is no post-PR #157 owner-data evaluation, promoted model, measured early-LONG entry improvement or positive after-cost LONG expectancy. Finding the actions is data-integrity progress, not model-accuracy evidence.
- Preserve the long-surge objective: identify an early, affordable LONG entry before upward expansion and exit into strength. Only after the catalogue and point-in-time quote/spread gates are defensible should one multiplier-1 evaluation run; keep all chronological, unseen-instrument, calibration, minimum-support, complete-selected-spread and after-cost gates unchanged.

### Owner model-registry and decision diagnostic — 21 December 2026 (Sydney; read-only)

The owner ran the report against the already-running loopback service after syncing VMware to PR #232. Both `/api/models` and `/api/decision-diagnostics` returned the expected structures; no training or write endpoint was called.

- **Registry inventory:** 296 rows: 235 `candidate`, 61 `archived`. The newest row for each of the eight configured horizons is a candidate using model version `20261219T121826600428Z`, created 19 December 2026. None is promoted.
- **Router availability:** `model_ready=false`; 8 configured horizons, 0 available, 0 active and 0 selected candidate horizons. Candidate fallback is enabled, but it evaluated 223 candidates across the eight horizons and accepted 0. Registry candidate-status rows (235) and fallback-evaluated candidates (223) are distinct counts; do not assume they are identical populations.
- **Common fallback rejections:** all 223 evaluated candidates were rejected for each of: `candidate_surge_probabilities_are_not_calibrated`, `candidate_does_not_use_upward_only_surge_labels`, `candidate_market_feature_definition_is_outdated`, and `candidate_surge_label_configuration_mismatch`. Other overlapping rejection incidences: held-out strategy signals below minimum 164; held-out surge Brier skill below minimum 150; calibration method outdated 130; calibration class count below minimum 46; feature schema outdated 52; outcome-sampling method outdated 58; timeframe mismatch 57. Reason counts overlap and are not a partition.
- **Latest completed cycle:** ID `75f5f723000543c29298f5ca5da81c87`; 400 decisions, all 400 `NO_TRADE`, zero directional decisions and empty model usage. Each of the eight horizons has 50 no-trade decisions. Every horizon's sole reason is `corporate_action_window_unavailable:coverage_missing`.
- **Newest candidate metrics by horizon:**

| Horizon | Test-row spread | Strategy signals with spread | Surge Brier skill | Calibration positives |
|---|---:|---:|---:|---:|
| 15m | 38.57% | 0 / 0 | -0.01904 | 1 |
| 30m | 38.57% | 0 / 0 | -0.01220 | 1 |
| 1h | 36.39% | 0 / 0 | 0.06316 | 290 |
| 4h | 29.60% | 1 / 3 | 0.12931 | 59 |
| 8h | 22.72% | 1 / 5 | 0.07158 | 151 |
| 12h | 21.90% | 2 / 10 | 0.04576 | 161 |
| 18h | 17.93% | 3 / 18 | 0.01359 | 290 |
| 24h | 15.63% | 3 / 22 | 0.00452 | 334 |

  The 15m, 30m and 1h candidates have no strategy signals, so their selected-signal spread ratios are undefined. Estimated net strategy mean return, estimated net positive rate and surge average precision are blank for all eight latest candidates. Gross-return fields, where present, are not after-cost profitability evidence.
- **Catalogue provenance:** every one of the newest eight registry rows has blank corporate-action catalogue version/fingerprint and records zero events and zero coverage records. Runtime decisions separately confirm missing coverage. These are provenance/coverage blockers, not evidence that no corporate actions occurred.

**Assessment:** the later 542/542 quote batch is encouraging, but does not fix model or catalogue blockers. There is no available model, no eligible fallback candidate, no selected-signal spread completeness and no positive after-cost evidence. The all-`NO_TRADE` result is consistent with the fail-closed corporate-action coverage guard. Do not retrain, promote, weaken gates or change catalogue data until the actual configured catalogue path and evidence are verified.

### Next owner diagnostic — inspect active corporate-action catalogue, read-only

Current source confirms that:
- `GET /api/settings` describes `APP_CORPORATE_ACTION_CATALOGUE_PATH` and exposes its active value without returning secrets.
- Application construction uses that active path (default `data/corporate_action_catalogue.json`).
- `CorporateActionCatalogue.load(path)` uses `Path(path)`; a missing file returns version `unconfigured-no-verified-coverage`, with zero events and zero coverage. Relative paths are resolved against the application process working directory.

With the existing application already running and `.venv` active, run this read-only inspection from `~/GitHubTraderBot`. It prints only the target setting and catalogue summary, not source URLs or full event data.

```bash
python - <<'PY'
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path.cwd() / "src"))
from crypto_trader.corporate_actions import CorporateActionCatalogue

BASE = "http://127.0.0.1:8765"
request = Request(f"{BASE}/api/settings", headers={"Accept": "application/json"})
with urlopen(request, timeout=20) as response:
    settings = json.load(response)

matches = [
    item
    for group in settings.get("groups", [])
    for item in group.get("settings", [])
    if item.get("key") == "APP_CORPORATE_ACTION_CATALOGUE_PATH"
]
if len(matches) != 1:
    raise RuntimeError(
        "Expected exactly one APP_CORPORATE_ACTION_CATALOGUE_PATH setting; "
        f"found {len(matches)}"
    )

setting = matches[0]
active_value = str(setting.get("active_value") or setting.get("value") or "").strip()
if not active_value:
    raise RuntimeError("The active corporate-action catalogue path is empty.")

configured_path = Path(active_value).expanduser()
resolved_from_shell = (
    configured_path if configured_path.is_absolute()
    else (Path.cwd() / configured_path)
).resolve()

result = {
    "settings_path": settings.get("settings_path"),
    "override_count": settings.get("override_count"),
    "settings_restart_required": settings.get("restart_required"),
    "catalogue_setting": {
        "value": setting.get("value"),
        "base_value": setting.get("base_value"),
        "active_value": setting.get("active_value"),
        "overridden": setting.get("overridden"),
        "restart_required": setting.get("restart_required"),
    },
    "shell_cwd": str(Path.cwd()),
    "configured_path": active_value,
    "resolved_from_shell_cwd": str(resolved_from_shell),
    "exists_from_shell_cwd": resolved_from_shell.is_file(),
}
if resolved_from_shell.is_file():
    stat = resolved_from_shell.stat()
    catalogue = CorporateActionCatalogue.load(resolved_from_shell)
    result["file_bytes"] = stat.st_size
    result["catalogue"] = {
        "schema_version": catalogue.schema_version,
        "version": catalogue.version,
        "generated_at": catalogue.generated_at.isoformat(),
        "fingerprint": catalogue.fingerprint,
        "event_count": len(catalogue.events),
        "coverage_record_count": len(catalogue.coverage),
        "complete_coverage_records": sum(item.complete for item in catalogue.coverage),
        "incomplete_coverage_records": sum(not item.complete for item in catalogue.coverage),
        "unique_event_symbols": len({item.symbol for item in catalogue.events}),
        "unique_coverage_symbols": len({item.symbol for item in catalogue.coverage}),
    }
else:
    result["catalogue"] = {
        "status": "not_found_from_shell_cwd",
        "interpretation": (
            "If the configured path is relative, confirm the running app's "
            "working directory before concluding the file is absent."
        ),
    }

print(json.dumps(result, indent=2, sort_keys=True))
PY
```

This is an API GET and file read only. It does not modify the catalogue, settings, database, runtime or training state. If the active path is relative and the file is not found from the shell CWD, do not infer that the running process loaded an absent file until its working directory is confirmed. Paste the JSON result; do not edit or populate the catalogue yet.

### Next owner sync

The owner last confirmed VMware at `e5214a30a66d7a3c7370944c4026817f20fef5d3` after PR #232, with all four untracked files present before and after that pull. PRs #233 and #234 have since advanced GitHub `main` to `b42ec9d8275be856910a9d37c29405bf9d94a548` via documentation-only changes. First fast-forward from `~/GitHubTraderBot` after checking `git status --short`; verify the four untracked files remain before and after the pull. Then, with the existing app already running and `.venv` active, run the read-only active catalogue-path/file inspection above. Do not restart the runtime or modify the catalogue.

## Current continuation checkpoint — 20 December 2026 (Sydney)

### GitHub state and disposable workspace

- Repository: private `NOMORE-M/crypto-ai-trader`. Latest code-bearing merge: PR [#177](https://github.com/NOMORE-M/crypto-ai-trader/pull/177), squash commit `3aabb719a1908712118762c14a9db28aec6bda5e`, validated on the exact PR head as recorded below. Documentation-only PRs #180–#211 cover archive census, bStocks crosswalk, long-surge assessment, no-login Binance market-data guidance, local runtime handover and merge metadata. PR #211 merged at 2026-12-20 06:09:49 UTC as `303e416051a484911d756672a64811c6243b2b41`. The last supplied VMware checkout is `9ac6bfe3d6543212945e09dfdff0c93e95754941` (PR #208); it is three documentation-only merges behind. The pre-pull status supplied with the last sync showed four untracked owner files (`.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py`, `src/crypto_trader/trading_execution.py.backup`). No post-pull status was supplied; preserve them and all newer local work. The post-PR #211 GitHub branch inventory contains only permanent `main` and zero open PRs; the PR #211 branch was automatically deleted. Issue [#94](https://github.com/NOMORE-M/crypto-ai-trader/issues/94) remains open for point-in-time spread coverage and long-surge economics; Issue [#149](https://github.com/NOMORE-M/crypto-ai-trader/issues/149) is closed for code safeguards, while owner-local catalogue completeness remains unresolved.
- PR #166 scopes broad stored Binance Spot archive imports to USDT by default and adds explicit quote-asset override for both klines and aggregate trades. Explicit symbol and symbols-file inputs are unchanged.
- **Historical full VMware validation — exact PR #177 head (superseded by PR #239):**
- All tracked changes must be made on GitHub on disposable PR branches. VMware stays on `main` and is used only to pull/fast-forward, run checks and report output. Once exact source/test changes pass the required VMware checks, merge without a separate permission prompt. Keep README, this handover, deep analysis and change history aligned with each relevant merge.
- Before pulling, inspect `git status --short`. Preserve every untracked file, `.env`, `data/`, SQLite databases and WAL/SHM files, backups and model artifacts. Never use `git clean`, `git reset --hard`, destructive re-imports, or local edits/commits to tracked source.
- **Immediate owner command after this documentation sync:** first inspect `git status --short`, preserve all untracked/local data, then fast-forward with `git pull --ff-only origin main` and report `git rev-parse HEAD`. The last supplied owner checkout is `9ac6bfe3d6543212945e09dfdff0c93e95754941` (PR #208); PRs #209–#211 advanced `main` to `303e416051a484911d756672a64811c6243b2b41` with documentation only. Do not run `git clean`, `git reset`, destructive imports or local edits to tracked files.
- **Current next action — local-only diagnostics:** do not run the old authenticated BNB Chain probe or set `BSC_RPC_URL`. If the existing loopback paper runtime is already running, collect read-only `GET /api/health`, `GET /api/quote-capture` and `GET /api/training` responses. See the public-only owner step below. Do not start/restart the runtime or trigger training.
- **No-login Binance boundary:** the current public Spot REST/WebSocket market-data endpoints require no API key. The existing bounded bookTicker collector is already implemented; do not add a second collector. Private Binance order/account endpoints and credentials are deferred until a separate, explicit live-execution plan. Live trading remains disabled.
- **Corporate-action boundary:** the three earlier BNB event-probe attempts returned no logs and are inconclusive, not evidence of no event. The three known bStocks contracts may be reviewed through public BscScan pages and official notices only where accessible without registration. The 415 archive symbols without a current type-3 match remain unresolved. Do not set `complete=true` from partial announcements, public-page gaps, current multipliers, one contract scan or OHLC jumps. Keep `APP_MODEL_TRAINING_ENABLED=false`.
- **Model-evaluation boundary:** only after source coverage and point-in-time quote observability are defensible may one multiplier-1 evaluation be considered. Inspect all-row versus selected-signal spread coverage, per-horizon support, AP, Brier skill, log loss, calibration ECE, early-surge timing, next-candle entry/path and after-cost LONG protective-path return. Do not lower the five-signal, complete-spread, calibration, positive-net-return or repeatability gates. No model complexity changes are justified before baseline evidence exists.
- PR #169's read-only `/api/training.summary_compatibility` diagnostic and Learning pipeline warning remain historical safeguards; schema compatibility does not certify source completeness, model skill or profitability. Its validation details remain in `docs/CHANGE_HISTORY.md`.

### Owner VMware sync and runtime API smoke test after PR #169 merge

Historical PR #169-era sync: the owner fast-forwarded the primary checkout `~/GitHubTraderBot` from `2c71c5fe265e7956dfe161f50b2654c580a09ec8` to `57d4df1ec849f5ff10dd189910eb991fedd5e162`. This is retained as a dated historical runtime/API observation; the latest primary checkout is recorded in the separate 20 December sync section below. The before/after `git status --short` output shows these four untracked files remained unchanged:

- `.env.backup.20261212-035855`
- `.env.backup.20261212-035902`
- `resume-jun2026-nov2026.py`
- `src/crypto_trader/trading_execution.py.backup`

The owner queried `GET /api/training` on `127.0.0.1:8765`. The new handler returned `summary_compatibility.status="outdated"`, `compatible=false` for persisted report `43a04657a8af49eead2d640df9e2ab9d`. Expected versions: surge-label 5, feature schema 3, market-feature 10, calibration 3, outcome sampling 5, candidate evaluation 3. Stored versions: 4, 3, 9, 3, 5, 2. Mismatches were surge-label v4 vs v5, market-feature v9 vs v10, candidate-evaluation v2 vs v3. There were no missing version fields. Both corporate-action provenance and exclusion-diagnostics payloads were unavailable, with matching reason codes.

Runtime flags were `training_enabled=false`, `runtime_task_running=false`, `scheduler_running=true`. This confirms the updated API handler is active and the persisted report remains a read-only historical record. The supplied terminal excerpt does not establish whether the application process was explicitly restarted or hot-reloaded after the pull; do not claim a restart. The outstanding operator observation is visual confirmation in the browser that the Learning pipeline card displays its legacy-summary warning.

**Safety remains unchanged:** do not call `/api/training/run` or enable training. The owner-local corporate-action catalogue was previously confirmed absent/unconfigured, so the data gate remains open. Schema compatibility does not certify catalogue completeness, model quality or profitability. Keep paper mode and live-trading-disabled controls in force.


### Corporate-action source audit and remaining catalogue gate — 20 December 2026 (Sydney)

A fresh review of official Binance and BNB Chain documentation found one useful narrow positive-event source, but no general solution to universe-wide no-event coverage.

- Binance's [official delisting FAQ](https://www.binance.com/en/support/faq/detail/2068a768949b4ccab0cd7ac962465ddd) says token and pair removals are announced and that token swaps, rebranding and redenominations have announcements. It is useful for identifying known positive events; it is not documented as an exhaustive, machine-enumerable historical no-event ledger.
- Binance's documented public Spot REST API includes current exchange/symbol metadata such as `/api/v3/exchangeInfo`, not a full historical corporate-action ledger. The account-level equity/bStocks corporate-action history endpoints are USER_DATA, not exchange-wide public history.
- Binance's [bStocks launch notice](https://www.binance.com/en/support/announcement/detail/2c0c92ed15ac42d1b14bb1eac00d22bb) and [bStocks FAQ](https://www.binance.com/en/support/faq/detail/f0c03cd6509a4085b4cce1636f16be38) describe tokenised securities and their multiplier-based action processing. The FAQ lists multiple types of actions and says advance notice is provided where practicable, not guaranteed in every circumstance.
- BNB Chain's official [ERC-8056 / Scaled UI Amount documentation](https://docs.bnbchain.org/developer-kit/scaled-ui-amount/) specifies `UIMultiplierUpdated(oldMultiplier,newMultiplier,setAtTimestamp,effectiveAtTimestamp)`. The event fires when a future multiplier is set, but old UI values remain in effect until `block.timestamp >= effectiveAtTimestamp`. For a confirmed mapped multiplier event, use `effectiveAtTimestamp` as the market boundary, not `setAtTimestamp`.
- This on-chain path applies only to identified compliant token contracts and proves only that event channel over the reviewed block range. It cannot cover ordinary crypto Spot assets, or non-multiplier treatment methods unless the issuer confirms all relevant actions are represented by that multiplier.
- The current catalogue guide now requires a separate owner-local evidence manifest before any `complete=true` assertion: exact instrument/symbol/contract mapping, interval bounds, official source categories, date filters and pagination/cursors, counts, on-chain block ranges/hashes where relevant, retrieval/verification timestamps, unresolved exceptions and reviewer evidence. The existing catalogue `source_url` and timestamps do not themselves prove exhaustiveness.

**Decision:** no supported public Binance source found in this audit supplies exhaustive historical no-event coverage for the 542-instrument crypto Spot universe. Keep ordinary assets' coverage missing/incomplete unless a genuinely exhaustive source is established. Do not use the bStocks event interface to infer coverage for unrelated instruments. Training remains disabled; no local catalogue was created or modified, and no training/data operation was performed.

### PR #177 merge finalization — 20 December 2026 (Sydney)

- PR [#177](https://github.com/NOMORE-M/crypto-ai-trader/pull/177) merged successfully at 2026-12-19 20:32:24 UTC (20 December 2026, Sydney time).
- Merge commit: `3aabb719a1908712118762c14a9db28aec6bda5e`.
- Exact tested PR head: `53a579576a961e0190699da36d4090778e3aee56`.
- Owner VMware validation (Python 3.12.3): Ruff passed; strict mypy passed with no issues in 14 source files; pytest **561 passed, 1 skipped, 0 failed** in 37.30 seconds; **82% total coverage**. The skip is the optional read-only Binance integration test requiring `BINANCE_PUBLIC_INTEGRATION=1`.
- The first exact-head run found and fixed the raw fixed-interval parsing bug before merge. The final implementation also keeps the reported training-window end identical to the SQL cutoff.
- No hosted Actions were used as the acceptance gate. The tests used temporary fixtures; no owner SQLite database, WAL/SHM, catalogue, settings, model artifacts or untracked files were changed.
- The feature is a read-only archive-backed source-review worklist only. It is not an exact training batch or proof of corporate-action source completeness. Training remains disabled, the owner-local catalogue remains unverified, paper mode remains mandatory and live trading remains disabled.

### Owner archive inventory result — 20 December 2026 (Sydney)

The owner ran the merged PR #177 `coverage --include-training-window-scope` report against `/mnt/archive/crypto-ai-trader/data` from primary checkout `6d90ebf837dad65d013817bae05415b94e96d42d`. The command was read-only and completed successfully. PR #180 later advanced main with a documentation-only merge. At the time of that archive inventory, the owner checkout was still `6d90ebf837dad65d013817bae05415b94e96d42d`; the later safe fast-forward to current `main` is recorded in the next subsection. `git status --short` showed the same four untracked owner files before the pull and after it; preserve them unchanged:

- `.env.backup.20261212-035855`
- `.env.backup.20261212-035902`
- `resume-jun2026-nov2026.py`
- `src/crypto_trader/trading_execution.py.backup`

**Inventory result:** 543 distinct Binance crypto Spot USDT 5m markets; all 543 had a `candidate_review_envelope`; zero were classified as insufficient-history or too-short-for-24h-span. Parameters were 60,000 candles, 21 minimum feature-history candles, 480 maximum lookback and 24h maximum outcome horizon. Requested interval: 2026-05-25 14:17:48.355 UTC through 2026-12-19 22:17:48.355 UTC. The symbols are archive-backed, not a verified live-discovered universe. The scope status tests overall candle count/time span only; it does not prove continuity or validate every sampled training window.

### PR #180 merge finalization — 20 December 2026 (Sydney)

- PR [#180](https://github.com/NOMORE-M/crypto-ai-trader/pull/180) merged at 2026-12-19 23:35:40 UTC.
- Merge commit: `1a797fb852886f42e594e9651ed5085eca01db1a`.
- Documentation-only: records the completed archive census and the next read-only Binance bStocks contract crosswalk.
- No owner runtime, database, WAL/SHM, catalogue, settings or model artifacts were touched. The direct public type-3 API request is still pending owner execution.


### Latest owner VMware sync and preserved local files — 20 December 2026 (Sydney)

The owner has fast-forwarded the primary `~/GitHubTraderBot` checkout from `a14741a996a71c8d4a7032ee4938c3930203e57b` to `54a8a1205de49e53986dbcb1598813356e72401d`; the supplied `git rev-parse HEAD` confirmed that SHA. PR #190 subsequently advanced `main` to `2c5c2232dc8abf46c8dca5b208911be60763011e` with documentation only, so the owner checkout is one documentation commit behind. Run the safe ff-only pull in the next command block to obtain the new event-probe instructions. The same terminal transcript showed the four untracked owner files listed below before and after the pull. No cleanup, reset, local tracked-file edit or database operation is evidenced. The pull and crosswalk were synchronization/source-review steps, not test acceptance.

- `.env.backup.20261212-035855`
- `.env.backup.20261212-035902`
- `resume-jun2026-nov2026.py`
- `src/crypto_trader/trading_execution.py.backup`

No cleanup, reset, local tracked-file edit or database operation is evidenced by that transcript. Preserve these files and any newer owner work. The pull itself is not a test run; the latest full source/test validation remains the exact PR #177 VMware run above. GitHub confirms only `main` exists and there are no open PRs after PR #190.

### Completed owner step — map exact bStocks contracts from Binance's public type-3 endpoint

A cross-check of the archive symbols against Binance's published bStocks FAQ and separate official listing notices positively identified at least 122 distinct bStocks tickers inside the 543-market archive set. The current FAQ list has 81 entries (all 81 matched); later individual listings add further tokens. The archive also contains ordinary crypto symbols ending in B, so suffix matching is not a safe classifier.

Official Binance's Agentic Wallet skill documents the public token list endpoint with `type=3` for bStocks:

`https://www.binance.com/bapi/defi/v1/public/wallet-direct/buw/wallet/market/token/rwa/stock/detail/list/ai?type=3`

The next read-only command uses the exact API-provided token symbol/type and maps it to the exact USDT Spot pair in the archive. It prints chain ID and contract address for manual verification. This is a **current** crosswalk, not a historical contract/address migration ledger. It makes one public HTTPS GET and opens the archive SQLite database with `mode=ro` plus `PRAGMA query_only=ON`; it does not write output files, alter SQLite/WAL/SHM, change settings or touch the corporate-action catalogue.

PR #185 added the expanded audit fields to this handover on `main` after the owner's last confirmed pull. First inspect the worktree, preserve the listed untracked files, then fast-forward safely to obtain this exact script. Do not use cleanup/reset commands. Confirm the validated PR #177 code merge remains an ancestor, then run:

```bash
cd ~/GitHubTraderBot
set -euo pipefail

echo "===== preserve local work ====="
git status --short

echo "===== fast-forward main, preserving untracked files ====="
git pull --ff-only origin main
git merge-base --is-ancestor 3aabb719a1908712118762c14a9db28aec6bda5e HEAD || {
  echo "Validated PR #177 merge is not present; stopping."
  exit 1
}
echo "Main checkout: $(git rev-parse HEAD)"

PY="$HOME/GitHubTraderBot/.venv/bin/python"

echo "===== read-only Binance bStocks type-3 contract crosswalk ====="
"$PY" - <<'PY'
import json
import sqlite3
from pathlib import Path
from urllib.request import Request, urlopen

database = Path("/mnt/archive/crypto-ai-trader/data/market_data.sqlite3")
if not database.is_file():
    raise SystemExit(f"Archive market database is missing: {database}")

uri = f"file:{database.resolve().as_posix()}?mode=ro"
with sqlite3.connect(uri, uri=True, timeout=10.0) as connection:
    connection.execute("PRAGMA query_only = ON")
    archived_symbols = {
        str(row[0]).strip().upper()
        for row in connection.execute(
            """
            SELECT DISTINCT symbol
            FROM market_candles
            WHERE exchange_id = 'binance'
              AND market_type = 'crypto'
              AND product_type = 'spot'
              AND timeframe = '5m'
              AND symbol LIKE '%/USDT'
            ORDER BY symbol
            """
        )
    }

endpoint = (
    "https://www.binance.com/bapi/defi/v1/public/wallet-direct/"
    "buw/wallet/market/token/rwa/stock/detail/list/ai?type=3"
)
request = Request(
    endpoint,
    headers={
        "Accept-Encoding": "identity",
        "User-Agent": "binance-web3/1.1 (Skill)",
    },
)
with urlopen(request, timeout=30) as response:
    if response.status != 200:
        raise SystemExit(f"Binance public API returned HTTP {response.status}")
    payload = json.loads(response.read().decode("utf-8"))

if not isinstance(payload, dict) or payload.get("code") != "000000":
    raise SystemExit(
        "Binance token-list response was not successful: "
        + json.dumps(payload, ensure_ascii=False)[:1200]
    )
records = payload.get("data")
if not isinstance(records, list):
    raise SystemExit(
        "Unexpected Binance token-list data shape: "
        + json.dumps(payload, ensure_ascii=False)[:1200]
    )

type3 = [
    row for row in records
    if isinstance(row, dict) and str(row.get("type")) == "3"
]
matched = []
type3_symbols_not_in_archive = []
empty_token_symbol_record_count = 0

for row in type3:
    token_symbol = str(row.get("symbol") or "").strip().upper()
    if not token_symbol:
        empty_token_symbol_record_count += 1
        continue
    spot_symbol = (
        token_symbol if "/" in token_symbol else f"{token_symbol}/USDT"
    )
    if spot_symbol in archived_symbols:
        matched.append(
            {
                "spot_symbol": spot_symbol,
                "token_symbol": token_symbol,
                "underlying_ticker": row.get("ticker"),
                "chain_id": row.get("chainId"),
                "contract_address": row.get("contractAddress"),
                "current_multiplier": row.get("multiplier"),
                "type": row.get("type"),
            }
        )
    else:
        type3_symbols_not_in_archive.append(token_symbol)

matched.sort(
    key=lambda item: (
        item["spot_symbol"],
        str(item["chain_id"]),
        str(item["contract_address"]),
    )
)
matched_archive_symbols = {row["spot_symbol"] for row in matched}
archive_symbols_without_current_type3_match = sorted(
    archived_symbols - matched_archive_symbols
)
matched_contract_records_missing_chain_or_address = [
    row for row in matched
    if not str(row.get("chain_id") or "").strip()
    or not str(row.get("contract_address") or "").strip()
]

print(json.dumps(
    {
        "archive_5m_usdt_symbol_count": len(archived_symbols),
        "binance_type3_record_count": len(type3),
        "archive_symbol_matches": len(matched_archive_symbols),
        "matched_contract_record_count": len(matched),
        "empty_type3_token_symbol_record_count": empty_token_symbol_record_count,
        "type3_symbols_not_in_archive": sorted(set(type3_symbols_not_in_archive)),
        "archive_symbols_without_current_type3_match": (
            archive_symbols_without_current_type3_match
        ),
        "matched_contract_records_missing_chain_or_address": (
            matched_contract_records_missing_chain_or_address
        ),
        "matches": matched,
        "scope_note": (
            "Current Binance type=3 token-to-contract crosswalk only. "
            "Archive symbols without a current type=3 match remain unresolved; "
            "they must not be classified as ordinary crypto from absence alone. "
            "Type-3 symbols outside the archive are not part of this archive set. "
            "The output does not prove historical address continuity, event-log "
            "completeness, corporate-action completeness, or no-event coverage. "
            "The current multiplier is informational and must not be used as a "
            "historical event timestamp."
        ),
    },
    indent=2,
    ensure_ascii=False,
))
PY
```

The output should be returned for review. Match only exact API records with `type=3`; do not promote a symbol to bStocks because its name ends in B. If Binance changes the endpoint schema, stop on the validation error rather than guessing at response fields.

### Owner-run Binance bStocks type-3 crosswalk result — 20 December 2026 (Sydney)

The owner ran the read-only endpoint/SQLite crosswalk on the primary VMware checkout after fast-forwarding to `54a8a1205de49e53986dbcb1598813356e72401d`. The terminal output reported:

- Archived Binance crypto Spot USDT 5m symbols: **543**.
- Current Binance `type=3` records: **128**.
- Exact archive symbol matches: **128**; matched contract records: **128**.
- Current type-3 symbols absent from the archive: **0**.
- All returned matches showed chain ID `56` and a non-empty contract address. The known split leads mapped to:
  - `SNDKB/USDT`: `0x3ee4df61bd4f867e349beae8bfe07bc31b4850fb`, current multiplier `8`.
  - `SNXXB/USDT`: `0x9e82e3da8f1115b73d24bb24113ab836ffdab6b6`, current multiplier `0.125`.
  - `CYPHB/USDT`: `0x0393c28065c54e48b45bdb05eff5c401cf891da1`, current multiplier `0.1`.

The 128 matches are positive current type-3 identifications. The 415 archived symbols without a current type-3 match are **unresolved by this endpoint**, not proven non-bStocks. The endpoint result does not prove historical contract/address continuity, event-log completeness or complete corporate-action coverage. Current multipliers are not historical timestamps. No catalogue rows or coverage assertions were created; no database, WAL/SHM, settings or model artifacts were changed.

### Owner-run BNB Chain event-probe attempt — archive RPC authorization blocked (20 December 2026, Sydney)

The owner had last been checked out at `2bcb2704ef2f6dd701fa125f399d9a8748f3dd1b` (PR #191) when this first attempt was prepared; PR #192 then advanced `main` with documentation only. The later supplied transcript confirms the safe fast-forward to `04f94cf3820f27d5e8dc1fa7ed511b4c3760ee0d` before the SolidRPC retry, documented in the next section. The initial PublicNode attempt's `git status --short` preserved all four known untracked files:

- `.env.backup.20261212-035855`
- `.env.backup.20261212-035902`
- `resume-jun2026-nov2026.py`
- `src/crypto_trader/trading_execution.py.backup`

The guarded terminal wrapper kept the interactive VMware shell open. The probe then stopped with exit status 1 on the first historical `eth_getLogs` request. PublicNode returned HTTP 403 and JSON-RPC error `-32602`: **“Archive requests require a personal token.”** No event logs were returned and no contract event was decoded. This is an RPC authorization failure, **not** an empty scan and not evidence that any of the three contracts had no multiplier event.

PublicNode's current BNB Smart Chain endpoint documentation explicitly says historical mainnet requests require an API token, while `eth_getLogs` is otherwise a supported method ([PublicNode BSC RPC](https://bsc.publicnode.com/)). The targeted dates are historical relative to this run, so the response is consistent with its published archive-access restriction.

The script's default endpoint was changed to SolidRPC's public BSC endpoint, `https://rpc.solidrpc.io/public/evm/56`. SolidRPC documents chain ID 56, full/archive routing, standard EVM methods including historical queries, `eth_getLogs` ranges up to 30,000 blocks per call, and a no-API-key public URL subject to limits ([SolidRPC BSC RPC reference](https://solidrpc.io/docs/chains/bnb-smart-chain)). Its 25,000-block chunks are below that published range ceiling. The owner's subsequent call reached the endpoint but was rate-limited before the first historical log query; see the next attempt record. Basic endpoint reachability is not evidence that the bounded log scan has succeeded. Do not paste an API token into source, README, shell history or chat; the existing `BSC_RPC_URL` environment override remains available for an owner-controlled endpoint.

The failed attempt did not modify SQLite, WAL/SHM, the corporate-action catalogue, settings, model artifacts, local tracked files or untracked files. It did not run tests or training.

### Owner-run BNB Chain event-probe retry — public RPC rate limit (20 December 2026, Sydney)

The owner fast-forwarded the VMware checkout to `04f94cf3820f27d5e8dc1fa7ed511b4c3760ee0d` (current `main` at the time of the run). The four known untracked files were still present and unchanged: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`.

The second bounded probe reached SolidRPC's public BNB endpoint and completed initial network/head calls, but stopped during the first historical timestamp-to-block lookup. `eth_getBlockByNumber` returned HTTP 429 / JSON-RPC `-32005`, message `Public RPC per-IP rate limit exceeded`, with `retryAfterSeconds: 10`. No `eth_getLogs` query ran and no event records were retrieved. This is a transient per-IP throttle, **not** an empty event scan and not evidence that any contract lacked a multiplier event.

The existing helper made four attempts with fixed waits of 1.5, 3.0 and 4.5 seconds; it did not read `retryAfterSeconds` or the HTTP `Retry-After` header, and it did not pace ordinary calls. Its total retry wait was shorter than the server's stated 10-second mitigation period. The next script revision corrects that: one JSON-RPC request at a time with at least 1.1 seconds between request starts, parsing both HTTP and JSON-RPC retry hints, exponential backoff with jitter, and a bounded retry count. An exhausted rate-limit error will stop as inconclusive instead of being misclassified as a log-range error and recursively splitting the same request.

SolidRPC documents its no-key public route as limited to 10 requests per 10 seconds per IP, followed by a 10-second mitigation period; it directs callers to honour `Retry-After` and use exponential backoff with jitter. It also says the keyless endpoint is for wallets, development, testing and lightweight traffic—not indexing or production backfills. See [SolidRPC public RPC limits](https://solidrpc.io/docs/public-rpc) and [BNB Smart Chain RPC details](https://solidrpc.io/docs/chains/bnb-smart-chain). This was the historical fallback recommendation before the owner's no-external-login constraint. It is superseded: do not create a provider account, obtain a token or set `BSC_RPC_URL`.

The failed attempt did not write files or modify SQLite, WAL/SHM, the corporate-action catalogue, settings, model artifacts, training state or the four untracked owner files. It did not run tests or training.
### Owner-run BNB Chain event-probe retry — public log-range limit (20 December 2026, Sydney)

The owner safely fast-forwarded `~/GitHubTraderBot` from `04f94cf3820f27d5e8dc1fa7ed511b4c3760ee0d` to current `main` `e00ad0b54948f9f7365d6e5e83eac38174f407fa`. The supplied `git status --short` output still showed all four untracked owner files: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`.

The rate-aware read-only probe progressed through the initial RPC calls and began the first `eth_getLogs` range. SolidRPC returned JSON-RPC `-32602`: **eth_getLogs block range too large: 25000 blocks requested, filtered queries on this chain are limited to 25**. The helper recursively reduced the request range (25,000 → 12,500 → 6,250 → 3,125 → 1,563 → 782), but the final request still exceeded the endpoint's 25-block ceiling and the probe exited with status 1. No successful log page was returned and no multiplier/cancellation event was decoded. This is a public-endpoint range-policy failure, **not** an empty scan and not evidence of no event.

The earlier 30,000-block figure was correct for SolidRPC's authenticated BNB Chain endpoint, but it was incorrectly applied to the keyless public route. The current [public RPC policy](https://solidrpc.io/docs/public-rpc) explicitly lists BNB Chain's filtered and unfiltered public `eth_getLogs` limits as 25 blocks; it also says that an API-key request uses the network-specific limit. The [BNB Chain endpoint page](https://solidrpc.io/docs/chains/bnb-smart-chain) lists up to 30,000 blocks per call for that authenticated network route. SolidRPC currently lists a Free authenticated account with 10K responses/day at 10 requests/second and no card required. Do not retry this multi-day scan against the keyless endpoint or shrink to 25-block pages.

This paragraph records the then-proposed authenticated retry before the owner stated that no external logins are acceptable. That proposal is withdrawn and must not be followed. The later public-only handover section is authoritative; no RPC account or credential is required or requested.

The owner output shows no change to the four untracked files. The probe made read-only JSON-RPC calls only; it did not write files or modify SQLite, WAL/SHM, the corporate-action catalogue, settings, model artifacts or training state. It did not run tests or training.
### Next safe owner step — public market-data and local diagnostics only (no external login)

**Standing constraint:** do not create or use an external account, API key, RPC token, paid tier or private exchange credential in the current research/development phase. Do not run the old command that prompts for `BSC_RPC_URL`, and do not retry the SolidRPC/PublicNode historical log probe. The three previous BNB Chain attempts returned no event logs; they are documented failures/inconclusive outcomes, not evidence that an event did or did not occur.

#### Binance data access without credentials

Binance's official [Spot Market Data Only URLs](https://developers.binance.com/en/docs/products/spot/faqs/market_data_only) page explicitly states that public market-data endpoints need no authentication or API key. The supported REST host is `https://data-api.binance.vision`; it includes `exchangeInfo`, `klines`, `depth`, `ticker/bookTicker`, `aggTrades` and other public endpoints. Public WebSocket market streams use `data-stream.binance.vision`. Issue #94 confirms the broad bounded bookTicker collector is already implemented, so do not create another.

The public feed supports market-data collection and forward quote observability, not private account state or order placement. Binance's Spot REST security table classifies public market-data endpoints as `NONE`, while `TRADE` and `USER_DATA` endpoints require signed authenticated requests. Private Binance credentials are out of scope until a separately planned and explicitly authorised live-execution phase. This project remains paper-only and `LIVE_TRADING_ENABLED=false`.

A public REST bookTicker request returns a current top-of-book view, not a historical point-in-time spread replay. Never back-date a current quote into an older candle or selected signal. Continue using receive-time-stamped persisted observations and the existing cutoff/age/positive-price/bid<ask rules.

#### Completed owner operation — read-only local runtime evidence (21 December 2026)

The owner completed the three read-only loopback queries after confirming the service was already running. The resulting health, quote-capture and persisted-training evidence is recorded in the latest owner-local runtime subsection at the top of this handover. No runtime start/restart, training operation, catalogue update, database write or setting change was requested or reported.

There is no further runtime command in this step. The unresolved work remains source-complete corporate-action coverage and defensible point-in-time selected-signal spread evidence. The last saved training result is legacy/incompatible and cannot be used to justify retraining or promotion.

#### Next owner operation — inspect saved model spreads (read-only)

The owner has confirmed that current 5m quote snapshots are being saved, but the persisted training summary does not expose the per-model all-row and selected-signal spread metrics. The current local dashboard source exposes these read-only GET endpoints:

- `GET /api/models`: saved registry summaries include `test_rows_with_spread`, `test_row_spread_coverage`, `strategy_signal_count`, `selected_signals_with_spread`, `estimated_net_strategy_mean_return`, Brier skill and calibration fields.
- `GET /api/decision-diagnostics`: per-horizon model availability, paper-candidate fallback eligibility/rejection counts, a small newest-candidate sample, and latest-cycle reason counts.

The requested compact report should join each horizon's newest candidate from `paper_candidate_fallback_diagnostics.by_horizon[*].recent_candidates` to `/api/models` using `model_id` and `model_version`. Derive selected-signal spread coverage as `selected_signals_with_spread / strategy_signal_count` when the denominator is nonzero; preserve the API's all-test-row `test_row_spread_coverage` separately. This distinguishes universe/test-row quote coverage from selected-signal coverage and avoids treating an all-row capture rate as executable strategy coverage.

Run only after confirming the existing loopback service is already available. Both endpoints are GET requests; do not call `/api/training/run`, `/api/settings`, or any POST endpoint. No database writes, training, settings changes or catalogue updates are required. Preserve output fields for model IDs, creation timestamps, strategy counts, spread metrics, net-return availability, calibration/Brier metrics, corporate-action provenance/exclusion fields and candidate rejection reasons. If no model row matches a recent candidate, report it as unmatched rather than guessing.


#### Public-only corporate-action lead review

Binance Spot market-data endpoints are not an exchange-wide historical corporate-action ledger and cannot return BNB Chain contract event logs. For the three known bStocks split leads, these public contract-page entry points do not require an RPC API key:

- [SNDKB contract on BscScan](https://bscscan.com/address/0x3ee4df61bd4f867e349beae8bfe07bc31b4850fb#events)
- [SNXXB contract on BscScan](https://bscscan.com/address/0x9e82e3da8f1115b73d24bb24113ab836ffdab6b6#events)
- [CYPHB contract on BscScan](https://bscscan.com/address/0x0393c28065c54e48b45bdb05eff5c401cf891da1#events)

Use only pages and official announcements that open without registration, a key or a paywall. If the explorer does not expose the needed event history freely, stop; do not sign up or substitute a restricted endpoint. A visible positive event may be recorded as a lead with its transaction/block and effective timestamp only after its ABI and contract mapping are verified. An empty page, inaccessible page, partial history or absent optional event does not prove no action. The current BEP-677 overwrite event is draft/optional; preserve the documented caveats.

This is not an exhaustive audit of the 543 archived Spot symbols or the 415 unresolved archive symbols outside the current bStocks type-3 crosswalk. Do not create catalogue rows or `complete=true` assertions from partial pages, current multipliers, OHLC jumps or announcement searches. If public evidence cannot establish complete coverage for an exact instrument/interval, leave it missing/incomplete and keep `APP_MODEL_TRAINING_ENABLED=false`.


### Verified bStocks event leads inside the archive window

Three Binance split notices overlap the reported archive interval:

- `SNDKB/USDT`: 8-for-1 forward split; Spot pause 2026-11-20 00:30 UTC and resume 14:30 UTC.
- `SNXXB/USDT`: 1-for-8 reverse split; Spot pause 2026-12-08 00:00 UTC and resume 14:30 UTC.
- `CYPHB/USDT`: 1-for-10 reverse split; Spot pause 2026-12-11 00:00 UTC and resume 14:30 UTC.

The source notices also mention 01:00 UTC eligibility snapshots and on-chain multiplier adjustments. Dividend notices show multiple additional bStocks actions. Binance's FAQ says the multiplier is updated shortly after the record date, so neither the record-date snapshot nor the notice publication time is the verified event boundary. For mapped ERC-8056 contracts, the log's `effectiveAtTimestamp` is the relevant multiplier boundary; collect full relevant log ranges and verify other issuer processing channels before considering any catalogue event.

A 2026-12-18 dividend notice for `QQQB`, `SMHB`, `AVGOB`, `VSTB`, `STXB`, `SQQQB` and `TQQQB` has record-date snapshots on 21–23 December. Those are after the archive report's 19 December 22:17 UTC cutoff but matter to subsequent rolling history windows.

**No catalogue rows or coverage assertions are to be created from the type-3 mapping or announcement snapshots alone.** Training remains disabled, the corporate-action gate remains fail-closed, paper mode remains mandatory and live trading remains disabled.

### Post-PR #172 owner runtime verification — 20 December 2026 (Sydney)

The owner fast-forwarded the VMware primary checkout to `f0fafaa4e505962b94354d71f1799fcddf234e46`; `git status --short` before and after showed the same four untracked owner files. The application was launched with the documented `crypto-ai-trader` command, and the following read-only loopback checks succeeded.

- `/api/settings`: `APP_MODEL_TRAINING_ENABLED.value=false`, `active_value=false`, `restart_required=false`.
- `/api/health`: paper mode; live trading disabled; scheduler running; `model_ready=false`. Latest completed cycle: 542 instruments discovered, 50 selected/processed, 400 decisions, all NO_TRADE; zero directional decisions, submitted/filled/rejected orders, execution skips or cycle errors.
- `/api/decision-diagnostics.paper_candidate_fallback_diagnostics`: enabled; eight horizons; **223 records with status=candidate**, 223 evaluated, zero eligible, 223 rejected. Per-horizon candidate counts: 15m 25; 30m 35; 1h 35; 4h 27; 8h 21; 12h 24; 18h 25; 24h 31. This is distinct from the earlier `/api/models` response count of 296 total registry records, which includes registry history beyond current candidate-status rows.
- Every one of the 223 candidate records failed all four current compatibility checks: `candidate_does_not_use_upward_only_surge_labels`, `candidate_market_feature_definition_is_outdated`, `candidate_surge_label_configuration_mismatch`, and `candidate_surge_probabilities_are_not_calibrated`. Every candidate also failed `held_out_strategy_signal_count_below_minimum`.
- Additional overlapping rejection counts across the eight horizons: calibration method outdated 130; Brier skill below minimum 150; feature schema outdated 52; outcome sampling outdated 59; calibration class count below minimum 46; calibration ECE above limit 20. Other failures include timeframe mismatch (57), held-out test instrument count below minimum (8), training instrument count below minimum (8), surge Brier score above limit (4), and prediction interval coverage below minimum (1). Reason totals overlap: one candidate may contribute multiple rejection reasons.
- Independent decision gate: all 400 latest decisions still have `corporate_action_window_unavailable:coverage_missing` (50 per horizon). This remains the direct cause of all-NO_TRADE decisions even if a compatible model were available.
- `/api/quote-capture`: enabled/running, captured; 542/542 USDT observations saved, zero missing/invalid/duplicate; last success about 172.1 seconds old, `last_error_type=null`.

**Assessment:** persisted candidate artefacts do not satisfy current v5 upward-only label semantics, market-feature v10, the current label fingerprint or calibration requirements; all also lack minimum held-out strategy signal support. Do not select them, relax fallback/promotion gates or treat registry candidate status as readiness. The corporate-action coverage gate is independently blocking all decisions. Keep training disabled until the owner-local catalogue is verifiably complete; do not run `/api/training/run`, modify registry/SQLite data, change thresholds, or bypass the coverage gate. Paper-only and live-disabled controls remain mandatory.

### Earlier pre-PR #172 owner model readiness and quote snapshot — 20 December 2026 (superseded)

After pulling documentation-only PR #171, the owner queried `/api/health`, `/api/quote-capture`, `/api/decision-diagnostics`, `/api/models`, `/api/settings`, and `df`.

- Primary checkout is `f16005061cfb1b1fbd02c7567d73a7db7f416695`; the four known untracked files remained present. No cleanup/reset was performed.
- `/api/health`: scheduler running; `model_ready=false`; paper mode; live trading disabled; protective-exit monitor running every 5 seconds with 359 checks and zero errors. Latest cycle: 542 instruments discovered, 50 processed, 400 decisions, all NO_TRADE, zero directional decisions/orders/fills/rejects/skips/errors.
- `/api/decision-diagnostics`: 8 configured horizons; 0 available; 0 active; 0 candidate-fallback eligible. All 400 decisions were rejected with `corporate_action_window_unavailable:coverage_missing` (50 per horizon). This is the direct fail-closed reason for the latest all-NO_TRADE cycle.
- `/api/models` (pre-PR #172 snapshot): 296 total registry records; the latest eight horizon records had `status=candidate`. 15m and 30m latest candidates showed one calibration positive each, below `ModelPromotionPolicy.minimum_calibration_class_samples=5`; 12h reported `direction_calibrated=false`. Candidate status does not imply paper-fallback eligibility. At the time, the endpoint did not expose full candidate fallback rejection reasons; see the newer post-PR #172 diagnostic section above.
- `/api/quote-capture`: enabled/running, 5m, `[USDT]`; most recent batch selected/saved 542/542, zero missing/invalid/duplicate. Last-success age was ~192.8 seconds. Market DB 28,480,733,184 bytes; WAL 13,822,632 bytes; SHM 32,768 bytes.
- Effective `MARKET_DATA_DATABASE_PATH` is `/mnt/archive/crypto-ai-trader/data/market_data.sqlite3`; `df -h /mnt/archive/crypto-ai-trader/data` reports 196G total, 132G used, 55G available (71%). The earlier 42G reading was for `~/GitHubTraderBot/data`, a separate path/mount and not the active archive DB. Use the active path for capacity decisions.
- Source inspection: `model_ready=false` means the registry router has no configured horizon with a compatible calibrated active or eligible paper-candidate model. Fallback eligibility retains existing schema/fingerprint, calibration, disjoint test instrument, held-out sample, Brier skill and prediction interval coverage gates. It relaxes only spread/after-cost gates for paper-only inference. Do not weaken these gates.

PR #172 merged as `aa861222465e0eccc10ee4712193533398e21e45` after owner VMware validation of exact head `5045658768e0eadffb0e9a1b076db3b997376355` on Python 3.12.3: Ruff passed; strict mypy passed with no issues in 14 source files; pytest collected 560, **559 passed, 1 optional skip, 0 failed in 39.23s**, with **82% coverage**. The one skip is the optional read-only Binance integration test. The new read-only `paper_candidate_fallback_diagnostics` section of `/api/decision-diagnostics` reports per-horizon candidate counts, eligible/rejected counts, aggregate reason codes and a small newest-candidate sample. It reuses the exact current fallback rejection function and does not mutate candidate status or training state.

**Safety:** the corporate-action catalogue remains absent/unconfigured, and all decisions correctly fail closed with `coverage_missing`. Do not run `/api/training/run`, enable training, change thresholds, alter the catalogue, create backups, modify SQLite, or expand quote capture. Keep paper mode and live-trading-disabled controls locked.

### Owner runtime on prior main before PR #169 merge — 20 December

The owner first stopped the old process cleanly, then started the updated checkout after asserting `2c71c5fe265e7956dfe161f50b2654c580a09ec8`. Read-only `/api/settings` now confirms the local dashboard override `APP_MODEL_TRAINING_ENABLED=false` is active (`active_value=false`, `restart_required=false`). Paper mode and live trading disabled remain locked. The dashboard remains on loopback; the effective market scope remains USDT-only, broad quote snapshots are enabled, and the research flags remain off.

The accompanying `/api/training` response contains the persisted older training record `43a04657a8af49eead2d640df9e2ab9d`, not a new run. It reports label v4, market feature v9 and candidate-evaluation v2, whereas current main uses v5/v10/v3. Its corporate-action provenance/exclusion fields are absent. It considered 542 instruments, registered 8 candidates, promoted none and reported historical spread-coverage/net-return rejection reasons. Treat it strictly as a legacy diagnostic; it is not current-main model evidence and cannot establish catalogue status. Runtime flags separately confirmed no task running, scheduler running, training disabled.

**Do not call `/api/training/run` or enable training.** The owner-local catalogue was previously confirmed absent, so the source/coverage gate is still open. This prior runtime response is now covered by the merged read-only `summary_compatibility` field on `/api/training`, which labels persisted summaries as current, outdated or unverified using compatibility versions and corporate-action provenance fields; it does not trigger a run or change promotion policy. The owner must still pull and restart before this local process serves the new field.


### Owner runtime and scheduled-training safety — 20 December

The owner supplied this `GET /api/training` snapshot:

```json
{
  "status": "candidate_rejected",
  "runtime_task_running": false,
  "scheduler_running": true,
  "training_enabled": false
}
```

Interpret the fields independently:

- `status=candidate_rejected` is the last persisted training-cycle status. Candidate rejection means no candidate passed promotion; it is not the same as a Python exception or an application crash.
- `runtime_task_running=false` means no training task is active in the queried process.
- `scheduler_running=true` means the application scheduler is running.
- `training_enabled=false` means scheduled/manual model training is disabled in the active runtime configuration.

Issue #94 records the reason for the disabled state: after review of current-main scheduling behavior, the owner saved `APP_MODEL_TRAINING_ENABLED=false` via `POST /api/settings`. The desired override is stored in the ignored local `data/application_settings.json`; saving it did not change `.env` or SQLite. The setting is restart-required. The safeguard prevents an immediate, potentially expensive full-universe retraining when current-main label/configuration fingerprints differ from the prior summary.

**Do not call `/api/training/run`, set the flag true, or restart into an enabled training configuration while the corporate-action catalogue is unconfigured.** Keep the local override at false until the data gate below is resolved. Re-check `/api/training` after each controlled app start; do not assume the saved desired value is active until the endpoint confirms `training_enabled=false`.

### PR #166 — archive-universe scope and test boundary

The `--all-stored-spot-symbols` option now takes only stored Binance Spot instruments whose quote asset matches `--stored-quote-asset`, which defaults to USDT. `--stored-quote-asset USDC` selects USDC; `--stored-quote-asset '*'` explicitly opts into all stored Spot quote assets. This filter is only for the database-derived stored-symbol set. Explicit `--symbol` and `--symbols-file` values are not silently filtered. Both historical kline and aggregate-trade import CLIs share these semantics. No archive was imported and no owner SQLite store was modified by PR #166.

PR #166's earlier focused/full-suite results remain historical evidence for that code change. The current-main full-suite result above supersedes the earlier statement that no complete validation for merge commit `4a246e01327e1a2b3c6372fc763224142f3f1264` had been supplied. PR #167 and this continuation update are documentation-only; no application or test code changed.

### Corporate-action catalogue remains a hard data gate

PR #157 added versioned event/coverage checks to historical feature windows, all central forward outcomes and live inference. Missing, incomplete, stale, unverified or boundary-crossing coverage fails closed. The checked-in example `docs/corporate_action_catalogue.example.json` is intentionally empty and has no coverage; copying it does not authorise training.

Read [CORPORATE_ACTION_CATALOGUE.md](CORPORATE_ACTION_CATALOGUE.md). The owner-local `data/corporate_action_catalogue.json` must describe the intended Binance Spot instrument universe and exact historical period, with source provenance and valid freshness. A complete/no-event assertion is a strong factual claim. The documented public Spot metadata and identified announcements do not establish a supported exhaustive public no-event history for every instrument. Unsupported CMS routes, account-specific history, partial searches and OHLC-jump heuristics are not adequate substitutes. If the official evidence cannot establish completeness, leave coverage incomplete and accept data exclusions. Do not upload private data or account history to GitHub.

### Long-surge goal and current evidence boundary

The business target is to identify a low, timely and executable LONG entry before a sustained upward surge, then capture the move without sacrificing the entry edge to spread, fees, slippage or downside. Production surge v5 still represents the broad outcome `+5% before the initial -6% stop at any point in the horizon`; it does not prove the event happens early. The first-third-of-horizon early-surge classifier and first-passage downside head remain research-only.

The prior owner-data runs with zero spread coverage pre-date the snapshot-only provider wiring fix and/or corporate-action guards. They cannot establish current-main accuracy or profitability. No post-PR #157 owner-data training, promotion, or after-cost LONG expectancy is recorded. Keep the regularised linear model as the benchmark. Keep all feature-ablation/early-surge/first-passage research switches off in normal operation; never choose a winner by repeatedly inspecting the same held-out test set.

For each horizon, separate:
1. **Event ranking and calibration:** held-out tie-safe average precision, fixed-threshold precision/recall, Brier skill against a training-only prevalence prior, log loss, calibration ECE and fit/audit/test class support.
2. **Entry timing and path:** first-third hit support/precision, time-to-surge upper bound, entry-to-target bars, adverse excursion before favourable excursion, next-candle-open entry and conservative stop-first handling of ambiguous same-candle barriers.
3. **Executable economics:** valid positive point-in-time spread at every selected held-out signal, configured two-sided fee/slippage assumptions, after-cost LONG protective-path mean and support, then repeatability across later windows and unseen instruments.

A future local minimum is an outcome statistic, never an entry feature or a hindsight selection oracle. A valid "low entry" feature must use only information known at the decision cutoff: position in a completed rolling range, distance to prior resistance, range compression, realised volatility, taker-flow acceleration/absorption, current valid spread and verified order-book context. Test feature families by fixed-split ablation against the linear baseline; do not add indicators merely because they sound relevant.

### Exact next sequence

1. Keep VMware on `main`. Check `git status --short`, preserve local files/data and confirm the expected GitHub merge SHA before pulling any subsequent docs update.
2. Run on the exact pulled main commit using the existing Python 3.12 environment:
   ```bash
   python --version
   ruff check src tests
   mypy
   pytest --cov=crypto_trader --cov-report=term-missing
   ```
   Record the exact SHA, interpreter version, full output, coverage and optional integration skip. Hosted Actions are not the acceptance gate.
3. Keep `APP_MODEL_TRAINING_ENABLED=false`. Inspect `/api/health`, `/api/settings`, `/api/training`, `/api/quote-capture` and `/api/reconciliation` read-only. Confirm paper mode, live trading disabled, loopback dashboard, quote capture freshness and disk headroom. Do not run the expensive full archive scan for routine checks.
4. Curate and verify the owner-local corporate-action catalogue from exhaustive, supportable sources. If complete coverage cannot be established, do not train those intervals.
5. Only after the catalogue and runtime gates pass, enable one scheduled multiplier-1 training run. Check `/api/training` first; never queue a manual duplicate while `runtime_task_running=true`.
6. Inspect the eight newest `/api/models` records. Compare all-row spread coverage with selected-signal spread coverage; inspect per-horizon support, AP, calibration, Brier skill, log loss, first-third timing, catalogue fingerprints/exclusion reasons and net LONG protective-path results.
7. If all-row spreads remain zero, open a narrowly scoped read-only reason-code diagnostic for absent/post-cutoff/stale/invalid/locked/crossed observations. Keep it outside model inputs and preserve strict cutoff/age/positive-price/bid<ask rules. If all-row coverage exists but selected-signal coverage is weak, inspect timestamp overlap before changing sampling. Do not weaken promotion requirements.
8. Consider feature ablations or a GAM/shallow-tree challenger only on the same purged chronological partitions, unseen-instrument holdouts, calibration procedure and costs, with repeated future-window lift. Keep multiplier 1 until representative quote coverage is demonstrated.

Paper-only remains mandatory: `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, loopback dashboard, no exchange credentials and no live order execution.

## Historical checkpoint — 18 December 2026 (Sydney; superseded by the 20 December continuation above)

### Historical owner VMware checkpoint — PR #143 code commit d40d3f0 (superseded by PR #157)

- PR [#132](https://github.com/NOMORE-M/crypto-ai-trader/pull/132) merged 17 December 2026 at 15:27:19 UTC as `a4766e901f7da01fded690c2fd9d190f41c68bde`. It added the loopback-only dashboard Settings page for all 84 non-secret `.env.example` settings, persists validated overrides in ignored `data/application_settings.json`, excludes secrets from the API, and locks `TRADING_MODE=paper` / `LIVE_TRADING_ENABLED=false`.
- PR [#133](https://github.com/NOMORE-M/crypto-ai-trader/pull/133) merged 17 December 2026 at 15:30:09 UTC as `ac1afe80521479ba3c0057acdf7acfd43268bb84`. It corrects the Ruff import ordering in `tests/test_platform.py`.
- PR [#134](https://github.com/NOMORE-M/crypto-ai-trader/pull/134) merged at 16:09:02 UTC as `9f147d16ee3bdf73318138d3a655eeb539ee53e2`; PR [#135](https://github.com/NOMORE-M/crypto-ai-trader/pull/135) recorded that merge at 16:09:36 UTC as `d67ec38858b1ca38de4ae776d5fd9a043de3968e`. PR #134/#135 were documentation-only.
- PRs #136–#142 were documentation-only. PR [#141](https://github.com/NOMORE-M/crypto-ai-trader/pull/141) merged 17 December 2026 at 20:32:50 UTC as `b89c0d809ad3070015b41db9535f09974b02aa2b`; PR [#142](https://github.com/NOMORE-M/crypto-ai-trader/pull/142) merged at 20:33:37 UTC as `4653c23b39210fd62a794be254fc9cb39fb89d9e`. PR [#143](https://github.com/NOMORE-M/crypto-ai-trader/pull/143) adds the held-out all-test-row spread diagnostics, was validated on VMware and merged 18 December 2026 at 01:59:54 UTC as `eed7acd05761f2a07f6238df7fb5ea8409c20c1c`. The latest VMware-validated code-bearing commit is PR #143 head `d40d3f0e84022430d5ce94d23e016817744bfe1a`.
- **Exact-tip VMware validation — PASS:** owner tested PR #143 head `d40d3f0e84022430d5ce94d23e016817744bfe1a` in a detached temporary worktree on Python 3.12.3; the command asserted the fetched SHA before running checks. Ruff: `All checks passed!`; strict mypy: `Success: no issues found in 13 source files`; pytest: **511 passed, 1 skipped, 0 failed in 32.74s**, 82% total coverage (512 collected). The one skip is optional read-only Binance public integration test `tests/test_market_intelligence.py:2849`, gated by `BINANCE_PUBLIC_INTEGRATION=1`. PR #143 is merged as `eed7acd05761f2a07f6238df7fb5ea8409c20c1`.
- **Owner workspace preservation:** before pulling, `git status --short` listed `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup` as untracked. The pull was a fast-forward only; preserve all four files and any newer local files. Do not clean/reset/reimport/move local data.
- The app Settings page is local runtime configuration, not a GitHub settings editor. Saving settings writes only to the owner's ignored local file and requires restart.

### PR #143 — held-out spread coverage (merged and VMware-validated)

PR [#143](https://github.com/NOMORE-M/crypto-ai-trader/pull/143) is merged as `eed7acd05761f2a07f6238df7fb5ea8409c20c1` (18 December 2026 01:59:54 UTC). Its exact source-bearing head was `d40d3f0e84022430d5ce94d23e016817744bfe1a`.

The evaluator now reports `test_rows_with_spread` and `test_row_spread_coverage` across all held-out rows, separately from selected strategy signal spread count/coverage. The metrics are serialized in linear/external candidate registry records, feature-ablation output and `/api/models`. Only finite strictly positive spreads count. Zero/locked spreads remain unavailable and negative spreads remain invalid. The existing after-cost calculation still fails closed unless every selected strategy signal has a valid spread; no model input, feature schema, quote eligibility rule, calibration threshold, promotion gate, risk setting or paper/live boundary changed.

**VMware validation:** Python 3.12.3, detached worktree at the exact PR head with a SHA equality check; Ruff passed, strict mypy passed on 13 source files, and pytest reported **511 passed / 1 optional integration skip / 0 failed in 32.74s**, with 82% total coverage (512 collected). The skip is the read-only Binance public integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`.

The regression case deliberately combines a selected row with a zero/locked spread, a non-selected row with a valid positive spread and a row with no spread. It proves all-row coverage increases only for the positive non-selected row, while selected-signal spread coverage remains zero and estimated net strategy mean return remains unavailable.

The prior 17 December training payload predates this code and the later quote batch. It does not contain the new diagnostic fields and must not be treated as a post-PR #143 result.

### Latest owner runtime and model gate evidence — 18 December 2026 (Sydney)

The owner supplied the current JSON from the existing loopback application. API event timestamps are UTC on 17 December; this checkpoint is dated 18 December in Sydney.

- **Health:** scheduler/model ready; paper mode; live trading disabled. Protective-exit monitor interval 5 seconds, 1,311 checks and zero errors (last checked 20:28:04.470 UTC). The latest cycle completed at 20:27:38.055 UTC with 542 discovered, 50 selected/processed, 400 decisions (all NO_TRADE), no directional decisions, orders, fills, rejects, execution skips or errors.
- **Quote capture:** enabled/running, captured; success at 20:24:59.676 UTC, age 198.128 seconds at query time; 542/542 observations saved, zero missing, invalid or duplicate symbols. Database 28,176,805,888 bytes; filesystem free 59,304,013,824 / 210,239,463,424 bytes (about 28.2%). Continue monitoring free space while forward capture runs.
- **Reconciliation:** consistent with no issues at 20:28:17.838 UTC; 2,678 orders, 504 fills, 127 positions, 1,008 ledger entries and 36 protective plans audited.
- **Training:** ID d35dbc10e1d342b4a6397f5e662b20c5; candidate_rejected; started 05:44:39.817 and completed 06:49:50.389 UTC on 17 December; 542/542 instruments with history; multiplier 1; eight candidates, zero promotions. The endpoint does not expose the training code SHA; do not infer it from the later local test commit.
- **Eight newest models:** 63 selected strategy signals total (4h 2, 8h 9, 12h 12, 18h 19, 24h 21; 15m/30m/1h zero). **All eight have zero selected signals with spread**, so all after-cost mean/positive-rate fields are unavailable. Brier skill is positive on seven horizons and negative at 18h. The best Brier skill is 4h (+0.2083), but it has only two selected signals, below the five-signal minimum. Gross means are +4.639% (4h, n=2), +0.414% (8h, n=9), +1.384% (12h, n=12), -1.041% (18h, n=19) and -0.130% (24h, n=21). These are gross-only, low-support results, not net expectancy.
- **Per-horizon test evidence:**

| Horizon | Audit surge positives | Brier skill | Selected signals | Gross mean | With spread | Net mean |
|---|---:|---:|---:|---:|---:|---:|
| 15m | 4 | +0.0146 | 0 | — | 0 | unavailable |
| 30m | 11 | +0.0706 | 0 | — | 0 | unavailable |
| 1h | 23 | +0.1741 | 0 | — | 0 | unavailable |
| 4h | 88 | +0.2083 | 2 | +4.639% | 0 | unavailable |
| 8h | 121 | +0.1085 | 9 | +0.414% | 0 | unavailable |
| 12h | 174 | +0.1116 | 12 | +1.384% | 0 | unavailable |
| 18h | 247 | -0.0163 | 19 | -1.041% | 0 | unavailable |
| 24h | 351 | +0.0687 | 21 | -0.130% | 0 | unavailable |

- **Rare-event/entry caveats:** 15m calibration is rejected because there are only two positive fit examples and four positive audit examples. Do not interpret its ECE of 0.0031 as evidence of strong calibration. Early-surge precision is based on 2–8 selected signals (4h's 1.0 is n=2); the first-third-of-horizon candle-resolution target remains research-only. feature_ablation_enabled=false, so this run does not measure incremental value by feature family.
- **Temporal interpretation:** this training run finished at 06:49:50 UTC, while the latest successful capture supplied here is at 20:24:59 UTC. Later snapshots cannot be backdated into prior feature cutoffs. The new batch proves the collector is functioning now; it does not resolve historical held-out signal coverage.
- **Decision:** keep multiplier 1; no model promotions; no adjustment to spread, calibration, signal-count or positive-net-return gates; remain paper-only/live-disabled.

### Next evidence step — fresh all-row and selected-signal spread evaluation

The all-test-row diagnostic requested here is implemented in PR #143. It reuses the spread values already present in the locked held-out feature vectors; it does not fetch or backfill quotes, change the same-instrument/cutoff/age rules, or create a new model feature. The key distinction to inspect after the next training run is whether all-row coverage is materially higher than selected-signal coverage. If it is, quote observations exist in the held-out window but not at enough selected signal timestamps; if both are low, broad point-in-time coverage remains the constraint. These comparisons are diagnostics, not permission to weaken the complete selected-signal coverage or positive after-cost gates.

The owner has now completed a fresh multiplier-1 run on 18 December, but all eight candidates reported zero all-row and selected-signal spread coverage. That run preceded the snapshot-only provider wiring correction, which is now merged in PR #145 as `82669880d46d89948ccad2508a96a93956679bf3`. **Do not repeat training until the local application is updated to this merge.** Stop the existing app, fast-forward local `main`, and restart. Because the enabled provider namespace is included in the training configuration fingerprint, the scheduled trainer should consider the changed configuration due on the first application cycle. Check `/api/training` before any manual request; do not queue a duplicate while `runtime_task_running=true`. If no scheduled run starts after the first cycle and training is idle, queue one manual multiplier-1 run using the existing quote archive. Compare `test_rows_with_spread` / `test_row_spread_coverage` with `selected_signals_with_spread` / `selected_signal_spread_coverage`. The quote capture window is about 47 hours, and the current full-history snapshot sampler may select feature timestamps roughly 51 hours apart per instrument, so timestamp overlap may remain sparse. Measure actual overlap before considering further collection or sampling changes. Do not extend capture to 30 days, raise the observation limit or change the multiplier at this stage. Retain all calibration, sample-count, Brier-skill, complete selected-spread and strictly-positive net-return gates. Keep `TRADING_MODE=paper` and `LIVE_TRADING_ENABLED=false`.

### Follow-up owner-data training and snapshot-provider diagnosis — 18 December 2026 UTC

The owner supplied a fresh `/api/training` response and the newest eight `/api/models` records after PR #143 had merged.

- **Training run:** ID `06323c56f9b24544a5c88fd587df7628`; started `2026-12-18T03:54:13.470753+00:00`, completed `2026-12-18T04:59:21.186329+00:00`; multiplier 1; all 542/542 instruments had history; 8 candidates registered; 0 promoted; `issues=[]`.
- **Spread result:** every one of the newest eight models reported `test_rows_with_spread=0`, `test_row_spread_coverage=0` and `selected_signals_with_spread=0`. Estimated after-cost metrics remained blank. This is the first run with PR #143's all-held-out-row metrics; unlike the prior 17 December run, it does confirm zero spread coverage on all sampled test rows, not merely selected signals.
- **Candidate-quality caveats:** 15m and 30m surge calibration were uncalibrated; 4h direction calibration was uncalibrated. Held-out surge Brier skill was negative at 15m, 18h and 24h. Positive Brier skill on some other horizons is not promotion evidence without signal support, spreads and positive after-cost returns.
- **Read-only quote inventory:** the owner query returned 286,794 `spot_quote_snapshot_5m` rows, 286,794 distinct external IDs and 543 instruments. First stored quote: `2026-12-16 05:45:14 UTC`; last: `2026-12-18 05:05:02 UTC`. Daily rows: 119,858 (16 Dec), 138,210 (17 Dec) and 28,726 (18 Dec). This is about 47 hours of forward-only quote snapshots.
- **Active runtime settings:** `/api/settings` showed broad snapshot capture active/configured true and microstructure capture active/configured false; neither setting had a pending restart.
- **Code diagnosis:** `LocalApplicationRuntime.from_env` previously registered `SpotMicrostructureFeatureProvider` only when `spot_microstructure_capture_enabled` was true. The provider itself already understands `spot_quote_snapshot_<timeframe>` and computes a strictly positive `spread_percent` only with matching identity, a non-future receive timestamp and a quote no older than two bars. However, a snapshot-only runtime did not register the provider, so the already persisted broad snapshots never reached that feature calculation. The provider also bounds its observation scan to the preceding 480 base-timeframe bars (40 hours at 5m). This is a feature-provider wiring issue, not evidence that the collector failed to save quotes.
- **PR #145 — merged and owner VMware-validated:** source-bearing head `7370ea25bea8f80be8b776871be21f6f9f476c8a`; merge commit `82669880d46d89948ccad2508a96a93956679bf3` at 18 December 2026 05:27:25 UTC. Python 3.12.3; Ruff passed; strict mypy passed on 13 source files; pytest **515 passed, 1 optional Binance integration test skipped, 0 failed in 32.32s**, 82% total coverage (516 collected). The follow-up changes to README, handover and change history were documentation-only. The code fix registers the existing market-feature v9 provider when either microstructure capture or broad quote-snapshot capture is enabled. A parametrized runtime-factory regression test covers both flags independently and together, including the disabled case. The provider namespace is included in the training configuration fingerprint. No feature-definition version increment, quote-rule change, training sampler/observation-cap change, promotion-gate change, settings-file write or database write was included.
- **Sampling caveat:** with 60,000 candles, 542 instruments, 30,000 maximum fit examples, 70% chronological fit share and 20% asset holdout, the current per-instrument feature snapshot budget is 99. The builder spaces those snapshots uniformly across the available candle history, approximately 612 five-minute bars (about 51 hours) apart for a full 60,000-candle series. For each feature timestamp the provider scans only the previous 480 bars (40 hours) and then applies its two-bar quote-age rule. The 47-hour quote archive may therefore overlap only the latest sampled feature timestamp for some instruments. After the provider fix, measure the actual all-row spread count first; if still zero, investigate timestamp alignment/sampling next rather than immediately extending capture or increasing the multiplier.
- **Next action:** PR #145 is merged. Stop the owner app, fast-forward local `main` only (no reset/clean), then restart. Check `/api/training` after the first application cycle because the provider-set fingerprint should make a new scheduled multiplier-1 run due. Do not submit a duplicate manual request if `runtime_task_running=true`; only queue one manually if no scheduled run starts and training is idle. Once complete, inspect the four spread fields and per-horizon rejection reasons. Keep trading paper-only/live-disabled and do not weaken any gate.

### Follow-up owner-PC quote-capture verification — 17 December 2026 UTC

The owner restarted the existing application with `crypto-ai-trader` at 13:49:25 UTC. Startup reported the dashboard at `127.0.0.1:8765` and clean broad Spot captures (542/542 symbols; zero missing, invalid or duplicate symbols). The subsequent `/api/quote-capture` response confirmed capture enabled and running, status `captured`, last success 13:54:59.936 UTC, 542 saved observations, no capture error and zero missing/invalid/duplicate symbols. The database file was about 28.13 GB and filesystem free space about 59.4 GB at that check.

The previous and later filtered tails showed example per-series entries only; the owner then ran a Python comparison over the two saved complete JSON reports. Across all **543 common quote series**, archive-wide duplicate interval rows stayed exactly **32,532 before and after**. Quote rows increased from **204,952 to 207,662 (+2,710)**. Zero series increased or decreased its own duplicate-row count; there were no new or missing series. Thus the observed additional quote observations did not increase duplicate interval rows after the restart onto PR #118. This is strong but bounded evidence for forward idempotency over the observed period, not a proof for all possible concurrency/restart scenarios. The individual `60` shown in the filtered tail was a per-series value. No historical rows were deleted or rewritten.

The later report showed 82,610,188 candles and 207,662 total market observations (all observation datasets, not quote rows alone). Its 540/540 instrument-universe result remains only an inventory proxy, not point-in-time spread coverage for selected model signals.

**Idempotency conclusion:** retain PR #118 as verified for the observed post-restart capture interval; keep this bounded-evidence qualification. The remaining model-data question is selected-signal point-in-time spread coverage, not the previously observed historical duplicate baseline.

### Follow-up application health and reconciliation — 17 December 2026 UTC

The owner supplied post-restart `/api/health` at 14:29:48 UTC and `/api/reconciliation` at 14:30:07 UTC.

- **Runtime:** scheduler running; `model_ready=true`; protective-exit monitor running at a 5-second interval, 167 checks and zero errors. Trading mode remained `paper`; live trading remained disabled.
- **Latest completed cycle:** cycle `f061e73f97b646738bc1913f90a200b2`, completed at 14:28:39.561 UTC with status `completed`, zero runtime errors. It discovered 542 instruments, selected and processed 50, recorded 400 decisions, all 400 `NO_TRADE`; zero directional decisions, submitted orders, fills, rejects or execution skips. This is a healthy completed cycle, not evidence of a buy signal or model profitability.
- **Paper reconciliation:** `status=consistent`, `consistent=true`, no issues. Audited 2,226 orders, 434 fills, 115 positions, 868 ledger entries and 32 protective plans.
- **Interpretation:** runtime safety and paper-ledger consistency are now verified after the PR #118 restart. The 400 `NO_TRADE` decisions are consistent with conservative per-horizon gates. The earlier training evidence still showed zero selected-signal point-in-time spread coverage; no new selected-signal spread or held-out after-cost evidence was supplied by these endpoints. Keep multiplier 1 and all model-promotion gates unchanged.

**Avoid repeating the full coverage report for routine checks.** The current CLI has no recent-window flag: it aggregates the selected candle timeframe, then `--include-quote-continuity` adds observation aggregation and quote-bucket JSON checks. This is expensive on the 82.6-million-candle archive. Use `curl -fsS http://127.0.0.1:8765/api/quote-capture` for routine lightweight capture monitoring; reserve full archive scans for milestone comparisons.

Post-restart `/api/health` and `/api/reconciliation` are now verified healthy and consistent as recorded in the 14:29:48–14:30:07 UTC checkpoint above. Selected-signal spread coverage and positive held-out after-cost evidence remain unproven. Keep snapshot multiplier 1; do not promote or start a density experiment based solely on clean collector batches.

- **GitHub-only editing workflow (authoritative):** all tracked code, test, documentation and repository-configuration changes are made on GitHub, on disposable task branches that are reviewed/merged through PRs. The owner must not edit tracked files, create commits, push, cherry-pick or check out task branches locally. Keep VMware on `main`; local actions are limited to `git status`, fetch/fast-forward pull of `origin/main`, and running requested tests. After a merge, pull `main` and test when asked. If tests fail, paste the complete output; the correction will be made on GitHub in a new PR, then pulled and retested. Local `.env`, credentials, SQLite stores, model artifacts and personal untracked files remain owner-controlled and are never changed remotely.
- **GitHub main / latest code-bearing merge:** PR #143 is the latest VMware-validated source change, merged as `eed7acd05761f2a07f6238df7fb5ea8409c20c1` with tested source head `d40d3f0e84022430d5ce94d23e016817744bfe1a`. Its all-held-out-row spread metrics are separate from selected-signal spread metrics. After the merge, continue to use disposable GitHub PR branches for tracked edits; task branches are auto-deleted. Do not switch the owner checkout to task branches. The owner should fast-forward local `main` when ready, preserving all personal untracked files and local data, then run the next multiplier-1 training only after representative forward quotes have accumulated.
- **Recent merges:** PR #105 merged at 2026-12-16 13:30:01 UTC as `901a5b275f7720899005270a6c94adde9a503d1a` (insufficient history is normal `NO_TRADE`); PR #106 merged at 13:49:58 UTC as `fe99cbbcd55d30537f7fa342bf8051622b0e7f82` (read-only quote/storage health); PR #107 merged at 14:13:41 UTC as `96bcd7d408398884e09201ef7e8fb7e09b79c77d` (per-horizon no-trade diagnostics and closed-history pagination); PR #108 merged at 14:48:56 UTC as `b2b6791e224d5eccba15a543decb5c9e9345f4dd` (documentation checkpoint); and PR #109 merged at 14:56:20 UTC as `e553e9ba785e9a7566c80b2a142c6e6c5629f8d4` (local quality fixes); PR #110 merged at 15:01:20 UTC as `365fee317db45ed30b61510789cfb475158ec330` (GitHub-only edit workflow); and PR #111 merged at 15:08:26 UTC as `962fbb9c3704e778f14855cc54b84fe5584bbd4a` (strict Spot spread validity / market definition v9).
- **Hosted Actions:** PR #118's Python 3.11 and 3.12 quality jobs and merge-history finalizer failed immediately with empty step lists and no logs; no hosted validation step ran. Treat local VMware as the authoritative validation for PR #118. The owner subsequently ran Ruff, mypy and pytest successfully on Python 3.12.3 as recorded above.
- **PR #111 local validation:** complete on `main` at `d32b71bc03ad2d4334ccbf77aac06f3e7e04e750`, Python 3.12.3. Ruff output: **All checks passed**. Mypy: **Success: no issues found in 12 source files**. Pytest: **493 passed, 1 skipped in 30.12s**, 82% total coverage. The single skip was the optional read-only Binance public integration test (`BINANCE_PUBLIC_INTEGRATION=1`). No test failures were reported.
- **First local quality run on base `356b058` (17 December):** editable install passed on Python 3.12.3. `ruff check .` produced six findings: four in the preserved untracked root helper `resume-jun2026-nov2026.py` (import order, two datetime UTC aliases and one long line) and two tracked long lines in `src/crypto_trader/sqlite_maintenance.py`. Use repository-scoped `ruff check src tests` going forward; never edit the untracked helper to silence Ruff. Mypy reported five errors: one inferred dictionary-return type in `market_intelligence.py`, two object-to-int counter conversions in `learning_application.py`, and two loop-variable type collisions in `sqlite_maintenance.py`. Pytest: 492 passed, one optional Binance integration test skipped, one failed. The failure was a microsecond-vs-millisecond mismatch between quote capture summary and SQLite observation timestamp. A resource warning also showed a store-close coroutine not awaited in the observation-index test.
- **PR #109 fix and validation:** the merged changes canonicalise the quote-capture receive instant to the same millisecond value persisted in SQLite; explicitly type the capture summary; narrow decision-diagnostic count types; rename quote-audit locals for strict mypy; wrap two long SQLite error strings; and await the async market-data store close in its index test. On the PR head, the owner ran Python 3.12.3 checks: Ruff clean (`ruff check src tests`), mypy clean (12 source files), and pytest **493 passed / 1 optional integration skip**, 82% total coverage, in 29.42 seconds. The skipped test requires `BINANCE_PUBLIC_INTEGRATION=1`. No un-awaited-coroutine warning appeared. PR #109 was then squash-merged; no follow-up code changes are pending from that validation run.
- **Owner checkout:** the owner has fast-forwarded local `main` from `0507163` to `d32b71b`, run the three checks successfully and preserved the same four untracked files (`.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py`, `src/crypto_trader/trading_execution.py.backup`). Continue keeping the checkout on `main`; use GitHub PRs for all tracked changes. Do not clean or overwrite the untracked files.
- **Preserve local files:** do not clean, overwrite or delete the existing untracked `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` or `src/crypto_trader/trading_execution.py.backup`. Check `git status --short` before syncing; fetch and fast-forward only. Do not use `reset --hard`, `git clean`, reimport historical candles or change the four SQLite stores as part of a routine code update.
- **Owner-reported history:** two years of 5m history for 540 USDT instruments and more than 82 million candle rows were reported by the owner. GitHub cannot inspect or independently verify the local HDD data. The active data path was previously reported as `/mnt/archive/crypto-ai-trader/data`; confirm it locally and never substitute it.
- **Latest documented training evidence:** the 15 December report remains the latest owner-supplied model run: eight candidates registered, zero promoted. Calibration passed at 30m/4h/8h/12h/24h; 15m failed positive fit support, 1h failed direction ECE and 18h failed surge/direction calibration. Selected held-out signals had no point-in-time spread coverage, so after-cost return was unavailable. No newer owner-data model payload is available in this repository checkpoint.
- **Long-surge objective:** production surge v4 still means +5% before an initial -6% stop at any point in the configured horizon. The first-third-of-horizon early-surge classifier is research-only and does not route or create production paper entries. A general surge can be correctly forecast yet still be too late to buy at a favourable price. First prove incremental early-surge and entry-quality value on identical purged time/unseen-asset splits, then cost it with real point-in-time spreads. Keep the current regularised linear model as benchmark; do not promote a research head based on one split or synthetic tests.
- **Quote capture and issue #94:** broad all-symbol Spot bookTicker snapshots are implemented (PR #97) and remain disabled by default/forward-only. PR #98 added indexes; PRs #100/#103 added read-only quote continuity and active-universe diagnostics. The latter is only a universe proxy, not exact training-batch membership or proof of selected-signal feature-cutoff coverage. PR #106 adds process-local capture counters, latest batch/age and storage/free-space visibility; counters reset at app restart. Issue #94 is being re-scoped to owner-side activation, measured selected-signal spread coverage and after-cost evidence, not a missing collector implementation.
- **Paper safety:** `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, `APP_DASHBOARD_HOST=127.0.0.1`; default fee `PAPER_TRADING_FEE_RATE=0.001`. Candidate fallback is experimental paper inference, not production promotion. Live execution is unimplemented and stays disabled.
- The 72-hour soak remains optional release/stability evidence, not a development gate.

### Owner quote-capture evidence — 17 December 2026
- The owner reports 55.49 GiB free on the archive filesystem and a 26.132 GiB market-data database. The paper ledger already has its model attribution columns on orders/positions and the model index. Local config reports TRADING_MODE=paper, LIVE_TRADING_ENABLED=false, and broad Spot quote capture enabled; the running process reports the quote-capture task active.
- A live capture status response reported 542/542 selected instruments saved, with zero missing, invalid or duplicate symbols in that batch.
- The subsequent read-only 5m coverage report counted 82,553,110 candles, 156,172 observations and 543 quote series. Against the latest local active-ticker inventory, 540/540 instruments had at least one aligned quote bucket. For 542 series, it reported 238 distinct buckets over 291 expected (81.79%), 50 duplicate-bucket rows and 53 unobserved intervals per series, with no invalid or unaligned bucket rows. One additional PNUT/USDT series was stale and ended on 16 December. This is continuity evidence only, not selected-signal spread coverage.
- The report showed seconds_since_last_observation=-896.764 for the 542 newer series because generated_at_utc was captured before the read-only coverage queries. Final rows were newer than that start timestamp. PR #118 re-anchors report ages at completion; rerun the audit after merge to distinguish scan-duration effects from any genuine clock mismatch.
- PR #118 also makes future broad quote writes idempotent by instrument/timeframe/bucket. It does not remove or rewrite the historical duplicate observations already in the owner's database. The existing .env setting and running collector were not changed remotely.

### Post-PR #118 owner verification — 17 December 2026
- Local repository: owner reports `main` already up to date after `git fetch origin` / `git pull --ff-only origin main`. The same four untracked files remain present: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`.
- Python 3.12.3 validation: Ruff clean, mypy clean across 12 source files, pytest **504 passed / 1 optional read-only Binance integration test skipped**, total coverage 83% (35.97 seconds). This includes the PR #118 idempotent-capture and coverage-report age regression tests.
- Owner runtime status response at 2026-12-17 11:29:59 UTC showed broad quote capture enabled and running; 542 of 542 selected instruments saved, with zero missing, invalid or duplicate symbols in that batch. The response reported 55.37 GiB free, a 26.19 GiB `market_data.sqlite3` file and a roughly 53.2 MiB WAL.
- Read-only 5m coverage report generated 2026-12-17 11:45:29 UTC: 82,593,589 candles; 193,028 stored market observations; 543 quote series. Local active-ticker inventory proxy: 540/540 instruments had at least one aligned quote bucket, but the inventory timestamps were approximately 5.3 days old. A representative active series had 296 distinct buckets from 360 expected (82.2222%), 60 duplicate rows, 64 unobserved intervals and zero invalid/unaligned rows. Its last quote was 29.486 seconds old at report completion. The stale PNUT/USDT series remains separate. These are universe continuity metrics, not selected-signal spread coverage or proof of current exchange listing status.
- Important interpretation: the 60 duplicate rows are included in the lifetime aggregate and are not removed by PR #118. The report followed the merge and local tests, but the owner has not yet explicitly confirmed a restart of the running application onto the updated code. Do not claim that post-PR #118 runtime captures are duplicate-free until the app has been restarted normally and subsequent five-minute capture buckets have been observed. After restart, compare aggregate duplicate counts across two read-only reports; any existing historical duplicates remain by design.


### Latest owner-PC verification — 17 December 2026, about 13:01 UTC

This is the newest owner-supplied runtime/data/model checkpoint. Runtime health, capture activity, reconciliation and a 17 December training payload are now checked; the dashboard does not expose the running process's source commit SHA, so the exact runtime code generation still needs to be confirmed rather than inferred.

- **Repository and preservation:** local `main` is synchronized at `1f14d7a`. The same four personal untracked files remain; do not modify them. The active market-data archive is `/mnt/archive/crypto-ai-trader/data/market_data.sqlite3`.
- **Important CLI path correction:** `crypto-ai-trader-sqlite coverage` defaults to `./data` and does not read the application's `.env` database path. Always pass `--data-dir /mnt/archive/crypto-ai-trader/data` for the owner archive. The earlier zero-candle report read `/home/b/GitHubTraderBot/data/market_data.sqlite3`; it was a path mismatch, not evidence of lost historical data.
- **Runtime:** `/api/health` reported scheduler running, model ready, `trading_mode=paper`, `live_trading_enabled=false`, protective-exit monitor running and zero monitor errors. `/api/quote-capture` reported enabled/running, status `captured`, last success `2026-12-17T13:00:00.460Z`, about 84 seconds old at query time, and no last error. Paper reconciliation was `consistent`, auditing 2,166 orders, 423 fills and 114 positions. The runtime is active; the endpoint does not expose a source commit SHA, so do not infer the running process's exact code generation solely from health.
- **Correct-path 5m report** (`2026-12-17T12:55:40.298Z`): 82,600,962 candles; 200,074 observations; 543 quote series; 167,542 distinct buckets; 32,532 duplicate rows; 35,783 unobserved intervals; zero invalid and zero unaligned bucket rows. Median interval coverage was 0.824. Freshest/stalest series ages were 40.165 seconds / 89,740.666 seconds. Inventory proxy: 540/540 instruments with at least one aligned bucket; ticker-inventory ages were 462,906–466,887 seconds (about 5.35–5.40 days). This is continuity/inventory evidence only, not point-in-time spread availability for a model signal.
- **PR #118 idempotency:** 32,532 is the current lifetime duplicate-row baseline; PR #118 does not delete pre-existing duplicate records. The first five freshest series each show 60 historical duplicate rows. A second aggregate report is still needed to prove that the lifetime duplicate total did not increase across new buckets. Compare total observations, distinct buckets and duplicate rows; new unique buckets should increase stored rows and distinct counts without increasing the duplicate count. Do not clean historical rows.
- **Latest completed training run:** started `2026-12-17T05:44:39.816876Z`, completed `2026-12-17T06:49:50.388951Z`; 542/542 instruments with history; snapshot multiplier 1; eight candidates registered, zero promoted. Labelled examples by horizon ranged from 49,430 (24h) to 53,037 (15m); reported non-overlapping counts matched those totals. The training run predates the 13:00 capture success.
- **Newest eight model candidates:** seven have positive Brier skill; 18h is slightly negative. Together they show 63 selected strategy signals (24h 21, 18h 19, 12h 12, 8h 9, 4h 2; 1h/30m/15m zero). All eight have zero selected signals with spread. Estimated after-cost strategy return is unavailable. Early-surge precision ranges from 0.263 to 1.0 on the horizons with selected signals, but individual support is only 2–21 signals. Treat as exploratory, not proof of good entry quality. `/api/models` returns the full registry ordered newest-first; the older rows include historical candidates and archived versions and must not be combined with the latest eight.
- **Current decision:** keep the training multiplier at 1 and do not trigger the density experiment yet. The archive has 82.6m candles but only 200k retained quote observations and a relatively recent quote history; global universe coverage does not establish that the selected held-out signal timestamps have contemporaneous, valid spreads. A fresh multiplier-2 training run becomes relevant only after the selected-signal spread coverage is representative. Never lower promotion gates to force a model through.


## 1. Current GitHub state

- Permanent integration branch: `main`.
- PR #60 — `fix(market): honor verified inactivity during live analysis` — merged as `2aed452e585627805d333284b162aef0637a9c85`. The analysis path now passes persisted exchange-verified inactive intervals into live candle-quality validation; fully verified inactivity is accepted as a warning and unverified gaps remain rejected.
- PR #61 — `ui: refresh local paper-trading dashboard` — merged as `57593ba061af2af3983627ff533b71dfdaddd5d4`. It added the responsive local read-only dashboard and bundled `dashboard.html` asset.
- PR #62 — `ui: add dedicated dashboard pages and clearer status colours` — merged as `6640019dbd21eeb9fdaba7b2dc9d5d35f403f35f`. The dashboard has independent Overview, Portfolio, Open Positions, Closed Positions, Activity, Learning and Integrity pages, with colour-coded P/L and runtime-health states. PR-head and post-merge quality checks passed on Python 3.11 and 3.12.
- PR #63 — `docs: refresh operational handover and next-stage checklist` — merged as `35605d7ebc1f5259eddf7ca1985c44c9c785f71e`; merge-history finalisation and PR-link correction advanced `main` to `bc83759bb93d164ae961189ad6780621d8f52aaf`. PR-head change-history, Ruff, mypy and pytest passed on Python 3.11 and 3.12; post-merge quality run 778 passed on the exact `bc83759` tip on both versions.
- PR #65 — `Improve probability calibration temperature search` — merged as `3d3098f965278751a97a473949e1f4ce6f8bd529` on 13 December 2026 at 15:28:53 UTC. The final PR head `f300c32` passed change-history validation, Ruff, strict mypy and pytest on Python 3.11 and 3.12. It adds an 81-point logarithmic temperature search over 0.1–10, calibration method v3 and the artifact-validator compatibility fix.
- PR #66 — `Expose per-horizon calibration failure diagnostics` — merged as `da2c021286275309a5b24d52231fb734c80ea495` on 13 December 2026 at 15:35:34 UTC. Final-head CI run #789 passed change-history validation, Ruff, strict mypy and pytest on Python 3.11 and 3.12. It adds fit/audit counts, calibration scoring metrics, temperature-boundary indicators and explicit rejection reasons to `/api/training`; calibration and promotion gates are unchanged.
- Latest owner-confirmed local checkout (13 December 2026): `~/GitHubTraderBot`, branch `main`, commit `27b0071`, fast-forwarded to `origin/main` after PRs #68 and #69. No later local sync has been reported; remote `main` has advanced through PR #80 and its merge-history finalizer, so the owner's next local action remains a fast-forward sync to the latest `origin/main` after preserving the noted untracked backups and confirming runtime/data paths. Do not pin the sync to an older commit hash. Local `ruff check .` passed and pytest passed 388 tests with 1 optional Binance integration test skipped on Python 3.12.3; coverage was 82%. The pasted local command initially omitted `mypy`; a subsequent owner run passed with `Success: no issues found in 7 source files`. PR #68 and PR #69 CI also passed strict mypy on Python 3.11 and 3.12. Three untracked backups remain preserved: `.env.backup.20261212-035855`, `.env.backup.20261212-035902` and `src/crypto_trader/trading_execution.py.backup`; never remove or overwrite them.
- PR #68 — `Fix directional softmax probability rounding` — merged as `c67e490880c1fd2b4fbe1ee413549264824bd874` on 13 December 2026 at 16:11:04 UTC. CI passed change-history validation, Ruff, strict mypy and pytest on Python 3.11 and 3.12 (388 passed, one optional integration test skipped on each version). It corrects floating-point probability-sum overflow at the model forecast boundary and versions candidate evaluation in the training fingerprint so the existing v3 run is retried after deployment. It does not alter calibration, promotion, risk or execution gates.
- PR #69 — `Refresh handover after PR 68 merge` — merged as `9e073067f1bac2a157171441a2713968ed4ada4e` on 13 December 2026 at 16:13:48 UTC. It records the PR #68 merge and safe owner-PC resync steps.
- PR #70 — `Record post-fix calibration v3 training results` — merged as `f07be057ec9ce07a2d42848579d9520e108ed9ec` on 13 December 2026 at 23:30:36 UTC. It records the owner's latest calibration-v3 run, the 24h candidate diagnostic, the broad-universe requirement, and a plan to expand historical data without confusing the ten-symbol live-capture limit with training scope. Its PR-head change-history, Ruff, strict mypy and pytest workflow passed on Python 3.11 and 3.12.
- PR #71 — `Add read-only all-symbol historical candle coverage audit` — merged as `79080d852d67165397b760635514f16c12facd53` on 13 December 2026 at 23:37:12 UTC. It adds a read-only all-symbol/timeframe candle coverage inventory, a timeframe filter, regression tests and operator guidance. PR-head Ruff, strict mypy, pytest and change-history checks passed on Python 3.11 and 3.12; post-merge quality also passed. The merge-history workflow advanced `main` to `c2969b3026ad909eaaa91fb49fe758a2da100868`. Its feature branch was automatically deleted.
- PR #72 — Add bounded checksum-verified Binance Spot archive importer — merged as 56dd79b206dbcba69011bb7c5477a583ac5d54f5 on 13 December 2026 at 23:53:10 UTC. It adds bounded daily/monthly 5m Spot kline downloads, local broad-symbol selection, checksum/ZIP/CSV validation, timestamp normalization, dry-run/idempotent imports and separate verified-backup/stopped-app interlocks. PR-head and post-merge CI passed on Python 3.11 and 3.12.
- PR #73 — `Refresh handover after Binance archive importer merge` — merged as `0e570d1040e598eaf97128d9ed15a3a845493505` on 13 December 2026 at 23:56:16 UTC. It records the kline importer merge, safe owner-PC sync and separation of OHLCV archives from quote/spread evidence. PR-head and post-merge CI passed both Python versions; its documentation branch was auto-deleted.
- PR #74 — `Add read-only market observation coverage inventory` — merged as `5e8aefb2182abfe26e1d5d96a4e7b5cf87f40334` on 13 December 2026 at 23:59:48 UTC. It adds opt-in `--include-observations` to the read-only coverage CLI, grouped by source/dataset/schema/symbol with counts and date spans; PR-head Ruff, strict mypy, pytest and change-history checks passed on Python 3.11 and 3.12. Its branch was auto-deleted.
- PR #75 — `Match historical flow observations by stable instrument identity` — merged as `1d25abc55415950dd6cd04529fbf5c4478a7c028` on 14 December 2026 at 00:06:37 UTC. It removes mutable listing/trading filters from the observation identity comparison while retaining stable exchange/market/product/symbol identity and the point-in-time timestamp cutoff; it bumps market-feature definition to v8 and requires model retraining. PR-head and post-merge quality checks passed on both supported Python versions; its branch was automatically deleted.
- PR #76 — `Import historical Binance Spot aggTrades into flow observations` — merged as `555fa56c158f28de3764ec2c054161d9a9300fa0` on 14 December 2026 at 00:22:07 UTC. It adds bounded, daily-only, checksum-verified Spot aggTrade archive imports into the existing `spot_microstructure_5m` observation schema, aggregating 288 complete 5m buckets per verified full day with correct maker-side buyer/seller flow and explicit zero-flow buckets. It supports the broad stored symbol set, dry-run by default, idempotent per-archive writes, complete-day-only imports and verified-backup/stopped-application interlocks. It preserves existing live quote-bearing buckets and reports those skipped by bucket identity. PR-head change-history, Ruff, strict mypy and pytest passed on Python 3.11 and 3.12; the feature branch was automatically deleted. Historical flow still does not create spread evidence.
- PR #77 — `Refresh handover after historical aggTrade importer merge` — merged as `c2689f70898d1feeca8648c71b2697cf52cf42cb` on 14 December 2026 at 00:24:24 UTC. It marks PR #76's daily aggTrade importer as integrated, updates the historical-data plan and documents live-bucket preservation. PR-head change-history, Ruff, strict mypy and pytest passed on Python 3.11 and 3.12; post-merge quality run #49184792048 also passed both versions. Its documentation branch was automatically deleted.
- PR #78 — `Finalize handover after PR #77 merge` — merged as `aa508a3350dbb2c358a5e5073424e0cf73f6576d` on 14 December 2026 at 00:27:46 UTC. It removes the pinned pre-finalizer sync hash and confirms fast-forwarding to the latest `origin/main`. PR-head change-history, Ruff, strict mypy and pytest passed on Python 3.11 and 3.12; post-merge quality run #49185158045 also passed both versions. Its documentation branch was automatically deleted.
- PR #79 — `Record PR #78 merge-history finalization` — merged as `336241086255affd419e75c39e6c281fcd7307f8` on 14 December 2026 at 00:31:09 UTC. It records PR #78's merge and the successful post-merge quality result, and removes the pre-finalizer main reference. Documentation only.
- PR #80 — `Improve rare-event calibration support without relaxing gates` — merged as `6d61cd2165d695f6afe279e37d5a0b16c8ea5f11` on 14 December 2026 at 01:09:23 UTC. It adds the bounded `APP_MODEL_TRAINING_SNAPSHOT_MULTIPLIER` (1–4, default 1) to densify the uniformly sampled pre-split dataset while preserving the 30,000-row post-split fit cap, chronological purging, natural class prevalence, calibration minimums and promotion gates. PR-head workflow #843 passed change-history validation, Ruff, strict mypy and pytest on Python 3.11 and 3.12. Post-merge quality run #844 was still in progress when this handover update was prepared. The feature branch was automatically deleted.
- Latest integration state: PR #80 is the latest substantive code change; PRs #77–#79 are documentation-only. PR #80's merge-history finalizer advanced `main` to `44b09382572f0ee9fdc5f598836c049cdf5c4540` after the squash merge. The current branch inventory contains only permanent `main`; the PR #80 feature branch was automatically deleted. Always sync the owner PC to the latest `origin/main`; do not rely on any pinned pre-finalizer SHA. Continue using one short-lived branch per coherent change; every PR must update `docs/CHANGE_HISTORY.md` and pass both Python-version CI matrices before merge.

## 2. Project objective and safety boundary

Primary objective: find assets while they are still relatively cheap to enter, before a sustained upward move, and exit under a realistic LONG paper protective path. A conventional late breakout signal is not equivalent to an early accumulation signal.

Secondary objective: identify downside risk / SHORT conditions as a separate research problem. The production direction classifier remains based on terminal horizon return and does not establish short-strategy expectancy. PRs #49–#53 build research-only first-passage labels, classifier, repeated time/asset evaluation, matched terminal-direction comparison and descriptive fold-consistency diagnostics. PRs #54–#57 add descriptive LOWER_FIRST risk-band audits of LONG protective-path outcomes. PR #58 also returned to the primary upward-surge objective with a research-only sell-absorption proxy. Neither stream changes production routing or enables short execution.

Operating boundary remains paper-only:
- `TRADING_MODE=paper`
- `LIVE_TRADING_ENABLED=false`
- `APP_DASHBOARD_HOST=127.0.0.1`

Do not implement or enable live order execution as part of routine feature/model work. Do not weaken calibration, spread-coverage or after-cost promotion gates to force model readiness.

## 3. Current architecture and model state

Five primary production modules remain authoritative:

1. `foundation.py` — settings, domain types, shared contracts, safety and SQLite integrity.
2. `market_intelligence.py` — Binance Spot market collection, historical candles, flow/depth observations, features and context.
3. `ai_prediction_decision.py` — forecast contract, decision policy and independent risk gate.
4. `trading_execution.py` — paper orders/fills, portfolio, protective exits and reconciliation.
5. `learning_application.py` — future-only labels, purged chronological splits, model fitting/calibration, registry, scheduler and dashboard.

Current compatibility contracts on `main`:
- Surge label version 4.
- Feature schema version 3.
- Market feature definition version 9. Version 8 matched Spot flow observations to stable exchange/market/product/symbol identity rather than mutable listing status or exchange trading filters. Version 9 requires `best_bid < best_ask` for persisted spread/top-book features; locked and crossed quotes remain unavailable and cannot appear as zero-cost spread. Versions 1–8 artifacts are ineligible for current routing and require fresh training.
- Calibration method version 3 after PR #65.
- Outcome sampling method version 5.
- Default market candle interval 5m; default forecast horizons begin at 15m and extend through 24h.
- Historical bootstrap target is 60,000 closed 5-minute candles (about 208.3 days); live inference history is up to 1,000 closed 5-minute candles.
- Scheduled training defaults to every dynamically discovered eligible instrument in the configured exchange/market/quote scope. `APP_MODEL_TRAINING_MAX_INSTRUMENTS=0` means all instruments; a positive value is an opt-in rotating cap. Training selection is separate from the live `APP_MAX_INSTRUMENTS_PER_CYCLE` batch and optional ten-symbol microstructure watchlist. The snapshot budget is divided across the full selected universe and the post-split fit cap remains 30,000 rows per horizon. History/feature preparation uses a bounded worker pool (APP_MODEL_TRAINING_WORKERS=4 by default, valid 1–8); each worker handles one instrument at a time and releases intermediate histories after labelling.

The production baseline remains a regularised linear model with separate terminal-direction, upward-surge and LONG strategy-return outputs. Every horizon has its own artifact and promotion state. LONG paper proposals require calibration, a surge threshold, expected return beyond estimated costs and independent risk approval. Spot instruments do not support short opening.

Model promotion currently requires at least five selected surge-threshold signals, complete point-in-time spread coverage for selected signals, and positive estimated mean strategy return after fees, slippage and spread, alongside statistical/calibration gates. Treat this as a minimum evidence gate, not proof of profitability.

PR #58 added a v7 Spot-flow sell-absorption candidate from already captured aggTrade data. Its windowed score is available only when buyer/seller quote notionals are complete and price candles exactly align to the flow buckets. It is research-only and has no separate runtime toggle; it enters the existing `spot_flow` feature-family ablation.

## 4. Upward-surge target and early-entry work already completed

The production upward-surge label asks whether the configured +5% upside barrier is reached before the initial stop. Entry is approximated by the next completed candle open. Ambiguous OHLC stop/target collisions are resolved conservatively. The expected-return head is aligned to the LONG paper stop/trailing/horizon exit path.

PR #47 adds a research-only derived label:
- An outcome is an **early surge** when it is a successful surge and `time_to_surge_seconds <= horizon_seconds / 3`.
- `time_to_surge_seconds` is a conservative candle-resolution upper bound (the candle close), not an invented intrabar target timestamp.
- For a 15-minute horizon on 5-minute candles, reaching the target within the first future 5-minute candle counts as early.
- Held-out metrics include early count/prevalence, the share of successful surges that were early, median time-to-surge, and the share of existing surge-threshold-selected signals whose realised outcome was early.
- These metrics do not change surge-label v4, production model weights, routing, decision rules or promotion policy.

PR #48 adds a metrics-only early-surge classifier to the existing opt-in grouped feature-ablation runner. The original baseline-only experiment remains the reference. The runner now compares the early-surge target across baseline, `price_structure`, `spot_flow`, `spot_depth`, `volatility`, and all supported families together, using the same purged chronological train/validation/test partitions:
- Feature scaling and classifier weights are fitted on training rows only, using natural class prevalence.
- Each experiment fits probability temperature on the earlier validation subset after purging outcomes that overlap the later validation audit.
- Reliability is audited on the later, untouched validation rows.
- Each held-out test report includes Brier score/skill, log loss, average precision, precision/recall at 0.70 and selected-signal gross/estimated after-cost diagnostics.
- Results appear as separate early-surge entries in `feature_ablation_results`; unavailable feature families are explicitly reported as skipped.
- Fail-closed tests verify that no early-positive training class returns `insufficient_training_class_variation`, and a validation audit missing either class returns `uncalibrated_research_only`.
- All variants are metrics-only: no model artifact, registry row, promotion, production inference, decision-engine or execution effect is created.

PR #49 adds a separate first-passage outcome label:
- `UPPER_FIRST`, `LOWER_FIRST`, `NEITHER` and `AMBIGUOUS` describe which of configurable +5% / -6% barriers is reached first.
- Entry is the next completed candle open; a later candle opening gap through a barrier is timestamped at that open relative to entry. The entry candle itself cannot gap through a barrier measured from its own opening price.
- If one OHLC candle touches both barriers, ordering is unknown and the outcome is kept as `AMBIGUOUS`, not assigned directionally.
- A batch labeler validates the candle history once, checks each forward outcome window, and omits incomplete trailing horizons.
- This remains research-only; it does not change the terminal direction label, surge-label v4, model routing, decision rules or execution.

PR #50 adds the four-class first-passage classifier:
- Barrier outcomes are attached to historical examples only when `APP_MODEL_FEATURE_ABLATION_ENABLED=true`; ordinary scheduled training does not calculate these extra research labels.
- The softmax head fits normalisation and weights on training rows only, calibrates temperature on an earlier purged validation subset, and audits each class on later validation rows.
- Any missing training class prevents fitting; any class missing from the validation fit/audit leaves the head explicitly uncalibrated. `NEITHER` and `AMBIGUOUS` remain distinct.
- The held-out report contains multiclass Brier/skill, log loss, confusion matrix, macro recall and class-wise Brier, precision, recall and average precision, including explicit `LOWER_FIRST` diagnostics.
- The head is metrics-only: no artifact, model registry record, promotion, production routing, SHORT proposal or execution.

The opt-in fixed-split workflow performs six general-surge feature comparisons, six early-surge feature comparisons and one four-class barrier research head: up to 13 fits per selected horizon. The repeated barrier study adds nine more fits, and the optional matched terminal-direction baseline adds another nine. The full controlled workload can therefore reach 31 fits per selected horizon when all switches are enabled. All switches remain disabled by default and the horizon count is bounded by `APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS`.

PR #51 adds repeated future-window and unseen-instrument evaluation:
- Three expanding chronological test windows are crossed with three deterministic balanced instrument groups, yielding nine folds per selected horizon. Every asset group is tested in every time window.
- Each fold trains and calibrates on non-held-out instruments only, and tests on its disjoint held-out instrument group in a later time window.
- Training outcomes reaching validation start and validation outcomes reaching test start are purged. Test windows progress forward without overlap.
- The training partition alone is evenly thinned per instrument to at most 4,000 rows per fold by default; validation and test rows are left intact at natural prevalence.
- Every fold reports sample counts, held-out instruments, boundaries, purged rows, calibration status and held-out metrics. Only calibrated folds contribute to aggregate metrics; all abstentions remain visible.
- The aggregate report includes pooled class counts/confusion matrix and mean Brier/skill, log loss, accuracy, macro recall and class-wise metrics, including LOWER_FIRST average precision.
- The scheduled study is separately disabled by default. It requires APP_MODEL_FEATURE_ABLATION_ENABLED=true and APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED=true. The second setting adds nine barrier fits per selected horizon; use one horizon initially.
- It creates no artifact or registry row and is not consumed by production inference, model promotion, LONG/SHORT decisions or execution.

PR #52 adds a matched terminal-direction baseline to each calibrated barrier walk-forward fold:
- It trains the existing three-class terminal-direction model on the same per-fold capped training rows, using the original terminal-close labels and its own purged validation calibration/audit.
- It scores only the independently calibrated terminal model's `P(down)` against the identical held-out `LOWER_FIRST` labels used by the barrier model.
- Each completed paired fold reports AP, Brier, Brier skill against the training-fold `LOWER_FIRST` prior, log loss, mean `P(down)`, and the baseline's native three-class directional Brier/calibration counts.
- It reports barrier-minus-baseline AP and Brier deltas on the same observations. Positive AP delta and negative Brier delta favour the first-passage head; neither represents strategy return.
- An uncalibrated terminal-direction model is explicitly marked and excluded from paired aggregation. It is never replaced with raw/uncalibrated probabilities.
- The third opt-in setting is `APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION=true`; it requires feature ablation and the walk-forward flag. It adds nine extra candidate fits per selected horizon.
- This is a prediction comparison only. It does not register or promote either research candidate, alter production routing, or authorize a short/long trade.

PR #54 adds a held-out LONG protective-path audit by calibrated `P(LOWER_FIRST)` band:
- Uses fixed 20-percentage-point score bands ([0.0,0.2), ... [0.8,1.0]); it does not select a trading threshold or create a LONG veto rule.
- Reports each band's test sample count, mean predicted downside-first probability, observed LOWER_FIRST count/prevalence, and the existing simulated LONG protective-path gross return and positive-return rate.
- Also reports mean adverse/favourable excursion and stop-loss/trailing-stop/horizon-expiry counts, to show how downside-risk score relates to the actual protective exit path.
- After-cost results subtract configured round-trip fees and slippage plus point-in-time spread, and are reported only where spread is finite, non-negative and available. Missing spread is not imputed; coverage is explicit.
- The audit is emitted only when the barrier head passed its validation calibration checks. Uncalibrated heads explicitly skip the risk-band report.
- This is a held-out diagnostic only. It does not alter production entry policy, produce an automatic short, or prove profitability. Check all folds, future windows and asset groups on real 5-minute data.

PR #55 pools those fixed score bands across calibrated folds:
- Probability/prevalence and adverse/favourable excursion are weighted by test-row count in each band.
- Gross protective-path return and positive rate use only rows with a simulated strategy outcome.
- After-cost return and positive rate use only rows with an observed finite, non-negative point-in-time spread; missing spread and missing strategy outcomes are not imputed.
- Positive-return counts are summed exactly from fold counts, exit reasons are summed, and fold contribution/sample support are explicit for each band.
- Uncalibrated/unavailable fold audits are counted but excluded from pooled outcomes. The pooled result is a descriptive summary of the same held-out observations, not another independent test or a threshold-selection procedure.

PR #56 adds marginal stability views to that pooled audit:
- Re-pools the same fixed bands independently for each of the three expanding future-time windows and each of the three held-out instrument groups.
- Reports high-minus-low differences between the [0.8,1.0] and [0.0,0.2) bands for observed LOWER_FIRST prevalence, LONG gross mean return and after-cost mean return.
- A missing extreme band or missing strategy/spread evidence leaves the contrast unavailable; it is not imputed.
- These are overlapping descriptive views of the same crossed folds, not independent samples, confidence intervals, significance tests or entry thresholds.


PR #57 adds descriptive monotonicity checks across all five bands:
- Observed LOWER_FIRST prevalence is expected to be non-decreasing as the probability band rises.
- LONG protective-path gross and after-cost mean returns are expected to be non-increasing.
- Per metric, the report shows available bands and sample support, all ordered-pair comparisons, consecutive-bin comparisons, agreement counts/rates and strict-order counts.
- A metric with fewer than three supported bands is marked `insufficient_band_support`; missing bands are not interpolated. The overall summary is `partially_available` when only some metrics meet support.
- The same check is reported for the overall pooled data and each time-window/held-out-asset subgroup. These are descriptive checks over overlapping observations, not independent samples, confidence intervals or significance tests.

PR #53 adds descriptive paired-comparator stability diagnostics:
- Summarises mean, median, minimum and maximum barrier-minus-terminal-direction AP and Brier deltas.
- Counts folds where the barrier model is better, terminal direction is better, or they tie. AP is better when the delta is positive; Brier is better when the delta is negative.
- Provides marginal breakdowns by expanding time window and by held-out instrument group, so a mean gain concentrated in one regime or asset group is visible.
- These are descriptive robustness statistics, not confidence intervals or significance tests. The nine crossed folds share expanding training history and repeat asset groups across time windows; do not treat them as nine independent observations.
- If a future inferential result is needed, design a separate block/cluster procedure that accounts for repeated instruments and overlapping time histories.

## 5. Market data and features

- Binance Spot is the only shipped exchange adapter.
- PR #45 added opt-in `aggTrade` and `bookTicker` capture for an explicit watchlist of at most ten Spot symbols. It is forward-only; it does not reconstruct old historical trades or quotes.
- PR #46 added opt-in `@depth@100ms` capture, bounded REST snapshots, update-ID sequencing, resynchronisation after gaps and complete-bucket-only depth features. Stale or unsynchronised depth is unavailable, not zero.
- Spot flow/depth capture is disabled by default. Enabling it creates a forward-only dataset; no historical backfill is available.
- Price-structure, flow, volatility and depth features are versioned and their predictive value still needs grouped ablation on the owner's real data.
- Cross-asset BTC/ETH relative strength and breadth, seasonal relative volume, CVD/large-trade distribution and a true downside barrier remain research opportunities, not accepted model inputs.
- A feature being implemented does not guarantee it is populated historically and point-in-time available in both training and live inference.
- PR #58 added `spot_flow.microstructure_sell_absorption_score_{3,5,15,60}_bars`, computed only from complete flow notionals and an exactly time-aligned price window. It remains unavailable (`None`) when the flow or corresponding price window is incomplete/misaligned. It is a candidate proxy, not proof of hidden buyers or an impending reversal.

## 6. Latest owner-PC runtime and model checkpoint

The owner first supplied a complete pre-sync local snapshot on **13 December 2026 at approximately 10:54:21 UTC** at `bc83759`. The prior calibration-v3 diagnostic run was at 15:46–16:04 UTC on `d3420d6`; the latest owner-provided terminal/API snapshot is from **13 December 2026, 16:34–16:52 UTC**, after syncing to `27b0071` and deploying PR #68. These are owner-reported local measurements; GitHub Actions does not inspect the local databases or runtime.

### Runtime and market-data health

- Checkout: `main` at `27b0071`, fast-forwarded from `d3420d6` to `origin/main`. `git status` showed no tracked modifications; the only untracked files were the three preserved backups listed in section 1.
- Local validation on Python 3.12.3: editable install succeeded; `ruff check .` passed; pytest completed with 388 passed and 1 optional Binance integration test skipped (82% total coverage). The pasted local command omitted `mypy`; the exact PR #68 code passed strict mypy in PR CI on Python 3.11 and 3.12.
- `crypto-ai-trader` launched at `2026-12-13T16:34:22` and reported the loopback dashboard at `http://127.0.0.1:8765`. This transcript did not include a post-restart `/api/health`, `/api/reconciliation` or visual dashboard check, so those are not claimed as verified here.
- The earlier `/api/health` at `2026-12-13T15:46:14Z` reported scheduler running, protective-exit monitor running at 5-second intervals with 2 checks and 0 errors, `trading_mode=paper`, `live_trading_enabled=false`, `model_ready=false`. `/api/reconciliation` at `2026-12-13T15:46:18Z` reported `consistent=true` with 836 orders, 104 fills, 65 positions, 208 ledger entries and 6 protective plans audited; these checks predate the latest restart.
- The 10:54 UTC 50-cycle sample spans about 45 minutes and remains only an initial clean sample, **not** a 72-hour soak. The 5-minute bootstrap's last reported disposition remains 540 instruments accounted for, 404 `target_met`, 136 `available_history_exhausted`, 0 pending; this was not re-queried in the latest snapshot.

### Historical scheduled training and model state — calibration v2

The prior training ID `c73f0f75b2b74857b6b99e65bd63edb1` ran from 05:25:19 to 05:44:43 UTC and completed with `candidate_rejected`: 30 instruments considered and with history, 8 candidates registered and 0 promoted. It used surge label v4, feature schema v3, market feature definition v7, **calibration method v2** and outcome sampling v5. This is retained as the pre-v3 baseline, not the current result. Feature ablation and the repeated directional-barrier walk-forward study were disabled.

| Horizon | Labelled / non-overlapping examples |
|---|---:|
| 15m | 51,783 |
| 30m | 51,121 |
| 1h | 49,657 |
| 4h | 24,229 |
| 8h | 15,749 |
| 12h | 9,630 |
| 18h | 6,818 |
| 24h | 5,290 |

All eight newly registered horizon candidates had `selected_signals_with_spread=0`; estimated net strategy return was unavailable for every horizon. Held-out signal counts were also below minimum on several horizons, and surge Brier skill was below its minimum on 15m, 30m, 1h, 8h and 24h. The 15m candidate additionally failed probability calibration and minimum calibration-class support. Some longer horizons had positive Brier skill, but they still failed the spread/after-cost evidence gate. This is an expected fail-closed rejection, not a reason to relax any promotion gate. The candle-only historical path does not itself supply historical point-in-time bid/ask spread.

### Per-horizon calibration diagnostics — merged PR #66

The merged implementation adds `calibration_diagnostics_by_horizon` to the persisted `/api/training` result. Each horizon reports:

- Upward-surge training, purged-fit and untouched-audit sample counts, with positive/negative class counts for each partition.
- Fit rows removed because their outcome windows overlapped the later audit period.
- Audit ECE, Brier score and log loss; fit Brier before/after temperature selection.
- Selected binary and directional temperatures, the searched range and whether the optimum hit either endpoint.
- Separate LONG/SHORT/NO_TRADE fit/audit support and one-vs-rest ECE for direction.
- Explicit fail-closed rejection codes, so class support, partition size and ECE failures are distinguishable.

The earlier fit partition alone selects temperature. Later-audit metrics are diagnostic only and do not tune the model. PR #66 does not change the calibration threshold, class-support requirements, promotion gates, routing or execution. The fresh owner-PC run below supplies the first v3 diagnostic payload from the local dataset.

### Owner-PC calibration-v3 run — 13 December 2026

Training ID `0995a8ecd1594683acd8c91558d84a80` ran from `2026-12-13T15:46:30Z` to `2026-12-13T16:04:11Z` on commit `d3420d6`. It completed `candidate_rejected` after processing 30/30 instruments, registered 5 candidates and promoted 0. Versions were surge label v4, feature schema v3, market feature definition v7, calibration method v3 and outcome sampling v5. Ablation and the directional-barrier walk-forward settings remained disabled.

| Horizon | Calibration diagnostics | Key finding |
|---|---|---|
| 15m | Surge uncalibrated; direction calibrated | 30 surge positives in training, but only 2 in fit and 1 in audit; minimum is 5 in each calibration partition. |
| 30m | Surge uncalibrated; direction calibrated | 55 surge positives in training; fit has 5, audit has 4, so audit support is below minimum. |
| 1h | Unavailable | Candidate evaluation raised `ValueError: Directional probabilities cannot sum to more than one.` |
| 4h | Unavailable | Same probability-sum `ValueError`. |
| 8h | Unavailable | Same probability-sum `ValueError`. |
| 12h | Surge and direction calibrated | Surge audit ECE 0.0441; directional maximum one-vs-rest ECE 0.1107. No temperature boundary hit. |
| 18h | Surge and direction calibrated | Surge audit ECE 0.0700; directional maximum one-vs-rest ECE 0.1302. No temperature boundary hit. |
| 24h | Surge and direction calibrated | Surge audit ECE 0.0954; directional maximum one-vs-rest ECE 0.1119. Fifteen fit rows purged before calibration; no temperature boundary hit. |

**Root cause of the 1h/4h/8h errors:** the three-class softmax can make the LONG and SHORT floating-point outputs sum to `1.0000000000000002` when NO_TRADE probability is effectively zero. Converting the LONG and SHORT values independently to `Decimal` preserves that tiny excess, and the strict `ModelForecast` contract rejects the forecast. This is numerical round-off in candidate evaluation, not evidence of invalid training labels or a reason to loosen forecast validation.

PR #68 merged as `c67e490880c1fd2b4fbe1ee413549264824bd874` on 13 December 2026 at 16:11:04 UTC. Its boundary correction caps the exported SHORT probability at the remaining mass after conversion of LONG, with a deterministic regression test. It also adds candidate-evaluation version 2 to the scheduler fingerprint, so the old completed v3 run is retried once on the next application start after deployment rather than waiting for the 24-hour candidate-rejection interval. The PR-head CI passed change-history validation, Ruff, strict mypy and pytest on Python 3.11 and 3.12 (388 passed and one optional integration test skipped on each version). Calibration method remains v3; label, class-support, calibration ECE, spread, after-cost and promotion gates remain unchanged.

No horizon was promoted in the v3 run. A calibrated diagnostic status is not a promotion approval or evidence of profitable expectancy. The 15m/30m surge class-support failures also remain unresolved and must be assessed on natural-prevalence data without calibration-set balancing.

### Post-fix calibration-v3 verification — owner-PC run

Training ID `25f470097f0c49d7a925795c695a8b3d` ran from `2026-12-13T16:34:46Z` to `2026-12-13T16:52:06Z` on commit `27b0071`, after the owner fast-forwarded PR #68. It completed `candidate_rejected` after processing 30/30 instruments, registering 8 candidates and promoting 0. There were no training issues. Compatibility versions were surge label v4, feature schema v3, market feature definition v7, calibration method v3, candidate-evaluation version 2 and outcome sampling v5. Feature ablation and directional-barrier walk-forward remained disabled.

| Horizon | Non-overlapping examples | Surge calibration | Direction calibration | Surge audit ECE | Direction max one-vs-rest ECE |
|---|---:|---|---|---:|---:|
| 15m | 49,934 | **Failed** — fit positives 2 (minimum 5); audit positives 5 | Passed | 0.0061 (diagnostic only; class support fails) | 0.0692 |
| 30m | 49,212 | Passed — fit/audit positives 6/11 | Passed | 0.0116 | 0.0521 |
| 1h | 48,627 | Passed — fit/audit positives 15/16 | Passed | 0.0129 | 0.0844 |
| 4h | 23,299 | Passed — fit/audit positives 45/36 | Passed | 0.0128 | 0.0995 |
| 8h | 15,406 | Passed — fit/audit positives 43/56 | Passed | 0.0503 | 0.1315 |
| 12h | 9,285 | Passed — fit/audit positives 29/61 | Passed | 0.0716 | 0.1369 |
| 18h | 6,615 | Passed — fit/audit positives 21/53 | Passed | 0.0722 | 0.1013 |
| 24h | 5,134 | Passed — fit/audit positives 26/58 | Passed | 0.1869 | 0.1801 |

All temperature searches avoided both grid endpoints. The 15m fit partition started with 987 rows, purged 21 for overlap with the later audit, and retained 966; its 2 positive surge labels are below the per-class minimum. The 15m audit has 5 positive labels, so the remaining failure is specifically fit support. This is the only horizon whose surge head remains uncalibrated. **Seven of eight horizons have both surge and direction calibration passing.**

The 24h surge ECE (0.1869) and direction maximum ECE (0.1801) are below the 0.20 limit but close enough to warrant monitoring on future untouched audits. Do not treat a calibration pass as model readiness or profitability.

All eight candidates were evaluated; the prior `Directional probabilities cannot sum to more than one` errors on 1h/4h/8h did not recur. No candidate was promoted. The common economic blocker was `held_out_strategy_spread_coverage_below_minimum` with `held_out_strategy_net_return_unavailable` on **all eight horizons**. Additional failures were:
- Held-out surge Brier skill below minimum: 30m, 4h, 8h, 12h, 18h and 24h.
- Held-out strategy signal count below minimum: 15m, 30m, 1h, 12h and 18h.
- 15m also failed `candidate_surge_probabilities_are_not_calibrated`.

These are separate model-evidence gates. Do not relax the calibration, held-out Brier-skill, minimum-signal, spread-coverage or positive after-cost return requirements.

### Spread-evidence investigation

The code path confirms that the canonical spread evidence can come from point-in-time `features.spread_percent`, `execution.spread_percent` or `spot_flow.spread_percent`. The Spot flow provider derives the latter from persisted `bookTicker` best-bid/ask observations and only accepts a quote no older than two base-candle intervals at the feature timestamp. Missing spread is not imputed. Capture is forward-only: it cannot populate old historical candles.

The capture is optional and limited to ten Binance Spot symbols. It uses `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED` and `MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS`; training observation retention is controlled by `APP_MODEL_TRAINING_MAX_OBSERVATIONS` (default 5,000). The README estimates that 5,000 five-minute observations span about 17.4 days, while 60,000 span the full 60,000-candle / roughly 208-day history for one feed. Do not raise this cap or enable capture blindly; inspect actual disk/RAM and local settings first.

For the exact 30-symbol universe in run `25f4700`, the 20% instrument holdout is deterministically six symbols, ordered by SHA-256 of the canonical `binance|crypto|spot|SYMBOL` identity: `ZHONGJIB/USDT`, `YFI/USDT`, `XTZ/USDT`, `牛来/USDT`, `XEC/USDT` and `XAI/USDT`. This list applies only to that run. Training instrument selection uses a persisted rotation cursor, and the preceding owner run selected a different symbol range; future batches therefore have different holdout sets. The microstructure stream is capped at ten symbols and is forward-only, so a static watchlist cannot be assumed to cover every rotating test batch. Capturing only held-out symbols would also make flow features available in test but missing in the fit population, creating a feature-availability shift. Any capture design must first align the training universe/batch and capture watchlist, cover both fit and held-out instruments, and account for the time needed to accumulate point-in-time quotes. Do not enable a watchlist until the owner's effective settings and actual `/api/models` test metrics are inspected.
### Paper portfolio and ledger

At the same snapshot, the simulated USDT account had initial funding of 10,000, cash of approximately 9,487.06, equity of 9,980.40 and total P/L of -19.60 USDT (-0.196%). Realised P/L was -12.20, unrealised P/L was -7.40 and recorded fees were 4.99 USDT. There were 10 open positions and 45 closed positions (13 positive and 32 negative realised outcomes). All 10 open positions had persisted stop-loss and horizon-exit values; their persisted market marks were approximately 4.5–6 seconds old at the snapshot. These are simulator/ledger observations, not evidence of future profitability or real-exchange fill quality.

`/api/reconciliation` reported `consistent=true` with an empty issues list: 831 orders, 100 fills, 65 positions, 200 ledger entries and 10 protective plans audited.

### What remains unproven

The 10:54 UTC snapshot is the **pre-soak operational baseline**. It does not prove the application will remain up for 72 hours or that the dashboard pages have been visually inspected in a browser. Record an explicit UTC soak start separately, keep the application on this verified commit, and collect regular checkpoints. After a continuous 72-hour window, stop cleanly, run the exhaustive SQLite integrity check against `/mnt/archive/crypto-ai-trader/data`, and create/verify a coordinated four-store backup on a separate destination.

After the soak and backup, investigate the missing point-in-time spread coverage with a bounded, forward-only data-collection plan and fresh real-data training. Do not infer spread as zero, and do not enable a broad microstructure watchlist without checking disk, RAM and request weight. Keep every horizon at `NO_TRADE` until its own existing calibration, sample, spread and after-cost promotion gates are met.

Never move, delete, rebuild or substitute the four SQLite stores during a code update. Do not upload the databases or paste credentials into GitHub issues, logs or chat.

## 7. Owner-PC research run

From the repository root, after updating to the merged code and checking local database paths/config:

```bash
python -m pip install -e ".[dev]"
ruff check src tests
mypy
pytest --cov=crypto_trader --cov-report=term-missing
```

Keep paper/live/dashboard safety settings unchanged. For one bounded research horizon, temporarily set in the local `.env`:

```dotenv
APP_MODEL_FEATURE_ABLATION_ENABLED=true
APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS=1
# Optional; adds nine more barrier-model fits on repeated time/asset holdouts.
APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED=true
# Optional; adds nine calibrated terminal-direction baseline fits for same-test comparison.
APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION=true
```

Run the local application and inspect:
- `http://127.0.0.1:8765/api/training`
- `http://127.0.0.1:8765/api/models`

Preserve the complete `feature_ablation_results` payload with training ID, code commit, timeframe/horizon and train/validation/test counts. Inspect the early-surge and four-class barrier research outputs. For the merged PR #58 feature, inspect the `spot_flow` ablation, v7 feature coverage and the held-out early-surge/after-cost deltas with and without the flow family; do not infer feature value from synthetic tests. Preserve the walk-forward and risk-band diagnostics for downside research, with missing evidence left unavailable. Restore `APP_MODEL_FEATURE_ABLATION_ENABLED=false` after the controlled run.

If using one microstructure feed across a full 60,000-candle history, the observation cap may need to be 60,000 per instrument. If both flow and depth feeds are enabled, it may need to be 120,000. Do not increase the cap or enable capture blindly; review RAM, database growth, watchlist size and Binance request weight first.

## 8. Next work, in order — validate spread observability before new training

The exact-tip VMware quality run remains confirmed on code commit `d67ec38858b1ca38de4ae776d5fd9a043de3968e`: Python 3.12.3, Ruff clean, strict mypy clean across 13 files, 510 passed / 1 optional read-only Binance skip, 82% coverage. The 18 December runtime/model payloads are recorded above. The next code change is open as PR #143; do not retrain at multiplier 2 or promote any candidate.

1. **Completed — runtime checkpoint.** The owner payload shows scheduler/model ready, paper/live-disabled, protective-exit monitor 1,311 checks/zero errors, 542/542 current quote observations saved, and reconciliation consistent across 2,678 orders, 504 fills, 127 positions, 1,008 ledger entries and 36 protective plans. The latest cycle processed 50 instruments and recorded 400 NO_TRADE decisions, with no orders or errors.
2. **Completed — model checkpoint.** Latest training ID `d35dbc10e1d342b4a6397f5e662b20c5`, multiplier 1, eight candidates registered, zero promoted. The eight models have 63 selected signals in aggregate and zero selected-signal spreads; net metrics are unavailable. The training API did not provide a source commit SHA.
3. **Implemented, pending validation — PR #143.** The PR adds `test_rows_with_spread` and `test_row_spread_coverage` to the evaluator, candidate metric persistence, feature-ablation output and `/api/models`. These count all held-out rows with a finite, strictly positive feature-vector spread, including non-selected rows. The selected-signal spread counts/coverage remain separately calculated and still control after-cost availability and promotion. A locked zero spread is unavailable; a negative spread still raises a validation error.
4. **Owner verification — run the PR head in an isolated detached worktree.** This preserves the owner's `main` checkout, untracked backups, local `.env` and SQLite stores; it creates no local task branch and makes no source edits. In the existing VMware shell run:

```bash
set -euo pipefail
ROOT="$HOME/GitHubTraderBot"
WORKTREE_PARENT="$(mktemp -d /tmp/crypto-ai-trader-pr143.XXXXXX)"
TEST_DIR="$WORKTREE_PARENT/checkout"
cleanup() {
    if [ -d "$TEST_DIR" ]; then
        git -C "$ROOT" worktree remove --force "$TEST_DIR" >/dev/null 2>&1 || true
    fi
    rmdir "$WORKTREE_PARENT" 2>/dev/null || true
}
trap cleanup EXIT

git -C "$ROOT" fetch origin pull/143/head
git -C "$ROOT" worktree add --detach "$TEST_DIR" FETCH_HEAD

(
    cd "$TEST_DIR"
    export PYTHONPATH="$TEST_DIR/src"
    "$ROOT/.venv/bin/ruff" check src tests
    "$ROOT/.venv/bin/mypy"
    "$ROOT/.venv/bin/pytest" --cov=crypto_trader --cov-report=term-missing
)
```

Report the PR head SHA and all three complete outputs. Do not remove/clean any files in the main checkout. If the run fails, keep the PR open and paste the full failing output; the correction will be made on a new GitHub commit.
5. **After green VMware validation:** merge PR #143, then `git pull --ff-only origin main` in the owner's main checkout. Capture the post-merge tested code SHA and record the result. Do not run full archive coverage again for routine monitoring.
6. **Diagnose the next owner-data run.** Wait until forward quote observations cover representative held-out feature timestamps. Run multiplier 1 and inspect all-test-row spread coverage alongside selected-signal spread coverage, per-horizon calibration/class support, Brier skill, signal counts and after-cost LONG protective-path means. The latest 542/542 quote batch cannot be backdated to the previous training feature cutoffs.
7. **Only then consider multiplier 2.** Compare identical code, target, split, instrument universe and untouched audit/test timestamps. Preserve natural prevalence, chronological purging, the 30,000 fit-row ceiling, 20% unseen-instrument holdout and every promotion gate.
8. **Measure early-entry quality independently.** Report early-event prevalence, AP, Brier skill, log loss, calibration fit/audit support and ECE, fixed-threshold precision/recall/support, lead time, spread coverage and net LONG protective-path returns. The first-third-of-horizon label remains a candle-resolution upper-bound proxy and research-only.
9. **Compare model families only after data acceptance.** Keep regularised linear as benchmark; test a GAM or shallow boosted trees only on identical features/labels/splits/costs and future windows/unseen assets. Seek stable held-out entry-quality lift, not training-fit gains. The 72-hour soak remains optional.

## 9. SQLite query-plan findings and scoped ticker correction

PR #112 is merged as `7fca89d6fe735e493bde2a893f0c78f878cd7aab` (17 December 2026, 01:14:48 UTC). It added the metadata-only, read-only `audit-schema` command. PR #113 merged as `9f2d9fc9c1a926eb76fcefff466442a4e332749e` (01:18:10 UTC) to correct Ruff import ordering. PR #114 merged as `4d06a3e694e42f1a47984cb8449e3aae81a8573f` (01:21:33 UTC) and added the read-only `audit-query-plans` command.

### Owner-PC verification — 17 December 2026

The owner fast-forwarded local `main` from `dcb6944` to `5afad93` and ran Ruff, mypy, pytest and the query-plan report on Python 3.12.3:
- Ruff: all checks passed.
- Mypy: no issues in 12 source files.
- Pytest: **503 passed, 1 optional Binance public integration test skipped**, **83% total coverage**.
- `audit-query-plans` completed read-only against `/mnt/archive/crypto-ai-trader/data/market_data.sqlite3`.

The candle-range plan is:
`SEARCH market_candles USING INDEX idx_candles_range (exchange_id=? AND market_type=? AND product_type=? AND symbol=? AND timeframe=? AND open_time_ms>? AND open_time_ms<?)`.
Its primary key is `(exchange_id, market_type, product_type, symbol, timeframe, open_time_ms)`. This is aligned with the actual query and index.

The latest-ticker plan is:
`SEARCH market_tickers USING INDEX idx_tickers_latest (exchange_id=?)` followed by `USE TEMP B-TREE FOR ORDER BY`.
Its primary key is `(exchange_id, market_type, product_type, symbol, observed_at_ms)`.

### Diagnosis

The ticker lookup in `SQLiteMarketDataStore._get_latest_ticker_sync` filtered only by `exchange_id` and `symbol`. It omitted the instrument's `market_type` and `product_type`, even though the local ticker table's primary key separates those scopes. This can return the latest ticker for another product sharing the same symbol, as well as causing SQLite to use only the first index key and build a temporary sort.

The previous schema audit reported two index mismatches because the tracked DDL and audit expectations had omitted the scope columns:
- Actual `idx_tickers_latest`: `(exchange_id, market_type, product_type, symbol, observed_at_ms DESC)`.
- Actual `idx_candles_range`: `(exchange_id, market_type, product_type, symbol, timeframe, open_time_ms)`.

These actual layouts are consistent with the query scope and the local primary-key definitions. The prior differences were not evidence of missing/corrupt indexes. No repair, migration, backup, WAL checkpoint or database write was performed.

### PR #115 merged — scoped ticker retrieval

PR #115 ([merged 17 December 2026 at 05:12:44 UTC](https://github.com/NOMORE-M/crypto-ai-trader/pull/115)) is merged as `b41ddcdda543f9c012a20317ca4465d3bd38e069`. It scopes latest-ticker retrieval by exchange, market type, product type and symbol, aligns DDL/audit definitions with the actual scope-aware schema, and adds product-scope regression/query-plan coverage.

### Post-merge owner-PC verification — 17 December 2026

The owner fast-forwarded `main` from `5afad93` to `ba45597` and reported:
- Ruff: all checks passed.
- Mypy: no issues in 12 source files.
- Pytest: **502 passed, 2 failed, 1 optional Binance integration test skipped**, **83% total coverage**.
- Read-only schema audit: **14/14 declared indexes matched**, all four stores and all required tables present.
- Read-only latest-ticker plan now uses all four equality predicates:
  `SEARCH market_tickers USING INDEX idx_tickers_latest (exchange_id=? AND market_type=? AND product_type=? AND symbol=?)`. No temporary ORDER BY B-tree is reported.
- Candle-range plan continues to use `idx_candles_range` across exchange, market, product, symbol, timeframe and time bounds.

The two test failures are isolated to migration/test-fixture logic, not the live database:
1. `test_sqlite_store_migrates_legacy_candle_schema_without_scope_columns` failed because `_create_schema` tried to create the new scope-aware `idx_candles_range` before `_ensure_candle_scope_columns` had added the missing legacy columns. The exception was `sqlite3.OperationalError: no such column: market_type` on a temporary pytest database.
2. `test_market_query_plan_audit_is_read_only_and_reports_primary_keys` assumed the fixture's planner must choose the literal secondary-index name `idx_tickers_latest`. SQLite is free to use an equivalent primary-key index when it can satisfy the same predicates/order. The actual owner-database plan does choose `idx_tickers_latest` and is healthy.

PR #116 ([merged 17 December 2026 at 05:28 UTC](https://github.com/NOMORE-M/crypto-ai-trader/pull/116)) is merged as `fd103647f4f66fd55fdc7679d9b2ddf1d53a8001`. It moves scope-aware candle-index creation until after the additive legacy-column migration, extends the legacy migration test to check index columns, and changes the synthetic plan test to assert the four constrained identity predicates and absence of a temporary sort, without pinning SQLite to one equivalent index choice. It does not drop/rebuild indexes or touch owner databases. A local SQLite reproduction confirmed that the legacy columns can be added before creating the six-column index, and that the query-plan assertion works against an indexed scope lookup. This is a focused SQLite reproduction, not a substitute for the full project test suite.

### Follow-up status after PR #116 and PR #118

PR #116 is included in the owner's later PR #118 checkout. The owner reports the full Python 3.12.3 suite passed after pulling PR #118: Ruff clean, mypy clean across 12 source files, pytest 504 passed / 1 optional integration skip, and 83% coverage. The earlier 502-pass/two-fail result predates PR #116 and must not be presented as the current result. The previous query-plan inspection showed scope-constrained latest-ticker and candle-range lookups; no new owner query-plan output was supplied with the PR #118 test report. Both audit commands remain read-only and may be rerun after the normal restart if a fresh plan snapshot is useful.

The owner should not repeat a manual migration, reindex, database repair or historical import.

The existing four-store backups, WAL/SHM companions and local configuration remain owner-controlled. Any future audit is read-only; do not repair/rebuild indexes or stores as part of a code update. The immediate next task is the restart/quote-evidence sequence in section 8, not another SQLite migration.

## 10. New-chat continuation prompt

Start the next chat by reading this handover file and current GitHub state. Do not repeat the full repository audit. All repository edits must be performed remotely on GitHub via disposable branches and PRs; never ask the owner to edit tracked files or check out task branches locally. Keep the local checkout on `main` for pull-and-test only. Continue from the first unfinished item in section 8, update README/handover/change history through GitHub, preserve owner-local data/configuration, and keep production routing and trading paper-only.


## 11. 19 December 2026 — return-regression instability investigation

The paper application remains in `TRADING_MODE=paper` with `LIVE_TRADING_ENABLED=false`. It has 10 existing paper positions and the latest cycle produced 400 NO_TRADE decisions, zero submissions and zero fills. The active settings show a 100-position cap, so the current lack of entries is not explained by the max-position setting. All inspected horizon forecasts remained below the configured surge-only decision threshold; do not lower that threshold or bypass calibration to force new entries.

### Owner-data candle scan

A read-only scan of the latest 18h candidate's 413 training instruments inspected 22,713,176 five-minute candles:
- Invalid OHLC rows: 0.
- Large range/jump events: six in the full scan.
- Inspected events:
  - CYPHB/USDT: previous observed close 1.18; event candle at 2026-12-11 14:30 UTC opened 11.80 and closed 11.10. The previous stored candle was at 23:55 UTC the prior day; the next bar stayed near 11.1.
  - SNDKB/USDT: previous observed close 747.36; event candle at 2026-11-20 14:30 UTC opened 88.00 and closed 86.96. The next bar stayed near 87.6.
  - SNXXB/USDT: previous observed close 2.02; event candle at 2026-12-08 14:30 UTC opened 16.80 and closed 16.94. The next bar stayed near 16.6.
  - RE/USDT: 2026-06-18 14:00 UTC candle ranged from 0.05 to 0.448 and closed 0.3897; the next bar traded around 0.39–0.42.
The three persistent level shifts are confirmed Binance bStocks corporate actions, not arbitrary bad candles:
- CYPHB/USDT: Binance announced a 1-for-10 reverse split of Cypherpunk Technologies bStocks. The local 2026-12-11 14:30 UTC candle is exactly the scheduled 22:30 UTC+8 trading resumption and opens at 10 times the previous observed close. [Binance notice](https://www.binance.com/en/square/post/397064878383124).
- SNDKB/USDT: Binance announced an 8-for-1 forward split of SanDisk bStocks, with post-split price expected near one-eighth of the prior price. The local 2026-11-20 candle trades around the corresponding adjusted level after the stored-candle gap. [Binance notice](https://www.binance.com/en/square/post/386968834922437).
- SNXXB/USDT: Binance announced a 1-for-8 reverse split of Tradr 2X Long SNDK ETF bStocks. The local 2026-12-08 14:30 UTC candle is the scheduled 22:30 UTC+8 trading resumption and opens at roughly 8.3 times the previous observed close. [Binance notice](https://www.binance.com/en/square/post/394509488525308).

The three are corporate-action price changes rather than evidence of faulty OHLC. However, model outcomes must be adjusted for the changed share/token ratio: the current labeler calculates realised and simulated strategy return directly as exit price divided by entry price minus one, without a corporate-action adjustment (see HistoricalOutcomeLabeler around the return calculation). Therefore, any forward training window that crosses one of these split boundaries can receive a false return, adverse/favourable excursion, directional or surge label. This is a separate data/labeling issue from the regression optimiser stability fix and must be addressed before using new training runs. RE/USDT remains a separate unusually wide candle (0.05 low / 0.448 high) with its following candle trading around 0.39–0.42. The earlier scan also found IOTX/USDT and GTC/USDT as large movements; their neighbouring candles were not established in the latest pasted output. Do not delete, rewrite or repair stored candles manually.

### Regression diagnosis and proposed correction

`LinearModelTrainer._fit_regression` uses standardised feature vectors, mean-squared-error batch gradients and the same configured 0.04 learning-rate ceiling regardless of feature count. With 194 columns, exact/near duplicate missingness indicators can make the Hessian's largest eigenvalue much larger than the per-feature scale; a synthetic 194-identical-column reproduction diverges under 0.04. The proposed fix caps only the regression head's rate using a conservative trace bound that includes the L2 term. This is a numerical-stability correction, not a model-quality or promotion change.

PR #148 exact-head owner VMware validation has passed. Python 3.12.3; exact head `f5155487bdc55fe5b01f227b76e8107ff0ee2ee9` asserted; Ruff clean; strict mypy clean on 13 source files; pytest 517 passed / 1 optional Binance integration test skipped / 0 failed, 82% coverage, 46.82 seconds. The source/test files are being integrated without modification after later documentation merges advanced main. The source-and-test-bearing commit is `d7c9f92fea72195361a952e9499d3c467f90e1b5`; later PR commits only update documentation. Do not retrain from the current unstable main revision. Validating and merging this optimiser fix does not clear the separate split-label defect. Implement and validate split-aware outcome handling before any new training run. After that data/labeling safeguard is in place, inspect every horizon's coefficient finiteness, maximum absolute return weight, held-out return MAE and interval radius before relying on new predictions. Existing registered artifacts and local SQLite stores are not modified by this code change; they will not be repaired retroactively. Keep all promotion, calibration, held-out spread and after-cost gates unchanged.


### Mandatory split-aware label check before fresh training

The code review confirms HistoricalOutcomeLabeler currently calculates realised_return and strategy_realised_return as raw exit_price / entry_price - 1. The bStocks adjustments above are therefore not neutralised in historical outcomes. Before a new training run is used for candidate assessment, add a point-in-time corporate-action adjustment source or fail closed by excluding feature/outcome windows that cross a confirmed split boundary for affected instruments. Apply the same adjustment/exclusion consistently to realised return, strategy protective-path return, favourable/adverse excursion, surge and directional labels. Do not hardcode only the three dates into the live model, infer split ratios from candle prices, or alter the local database. Add deterministic tests for both forward and reverse splits, including horizons whose feature time is before and outcome end is after the action. Keep this task separate from PR #148 so the optimiser fix remains narrowly reviewable.


## 12. Continuation checkpoint — 19 December 2026 (Sydney)

### Current repository state
- Permanent integration branch: `main`, SHA `8bbca8e5d54fc22beea941f40497067a7420fcb1` after PR #148 merge.
- PR #148 merged successfully as `8bbca8e5d54fc22beea941f40497067a7420fcb1` on 18 December 2026 at 13:51:30 UTC. The validated source/test head was `f5155487bdc55fe5b01f227b76e8107ff0ee2ee9`; the later reconciliation preserved the source/test files unchanged. Source/test-bearing commit: `d7c9f92fea72195361a952e9499d3c467f90e1b5`.
- New open issue #149: corporate-action boundary safeguards for feature and outcome windows.
- GitHub repository setting `delete_branch_on_merge=true`. Task branches are disposable; do not preserve merged task branches.
- Owner has requested all tracked modifications be made remotely through GitHub. Keep VMware checkout on main for pull-and-test; use detached temporary worktrees for validation. Do not ask owner to edit source or check out task branches locally.

### Immediate next action — PR #148
1. Ask owner to fast-forward/pull main only after preserving any current local changes; do not clean/reset or overwrite untracked files.
2. Validate exact PR head in a detached VMware worktree. Fetch the PR head into FETCH_HEAD and assert it equals `f5155487bdc55fe5b01f227b76e8107ff0ee2ee9` before running tests.
3. Run `ruff check src tests`, strict `mypy`, and `pytest --cov=crypto_trader --cov-report=term-missing` using the existing Python 3.12.3 VMware environment. Record exact outputs, test counts, coverage, Python version and SHA in the PR.
4. If any check fails, keep the PR open and fix remotely on the same disposable GitHub task branch; repeat all checks on the new exact head. Do not merge on stale source/test results.
5. Once all exact-head checks pass, merge without another permission prompt, as the owner has already authorised that standing workflow. Confirm GitHub merge SHA and branch deletion; update README, handover and change history through a new disposable docs branch/PR.

### Corporate-action label integrity — issue #149
The inspected source confirms two independent risks:
- `HistoricalOutcomeLabeler._label_validated` derives terminal return, protective-path return, time-to-surge, favourable/adverse excursions and direction directly from raw OHLC ratios. A split boundary inside the forward window can corrupt all of these labels.
- `LearningApplicationModule.build_historical_analysis` builds rolling feature windows up to 480 candles. A post-action feature timestamp may still use pre-action candles, corrupting returns, averages, volatility and range features even when its forward outcome is entirely post-action.

Implement a point-in-time official corporate-action catalogue with stable exchange/market/product/symbol identity, action ratio/type, effective UTC market boundary, source URL, retrieval/verification time, version and explicit completeness coverage. Fail closed when source coverage is absent, stale or incomplete. Initially exclude cross-boundary feature and outcome windows rather than guessing adjustments. Add per-reason/instrument/horizon diagnostics and compatibility fingerprint/version changes. Do not infer split ratios from candle jumps, hardcode the three observed events, or rewrite SQLite candle rows. Test forward/reverse splits, exact boundary semantics, later-received events, missing/incomplete coverage, identity collisions, multiple actions, feature-lookback contamination and every outcome family.

No fresh owner-data training run until issue #149 safeguards are merged and exact merged code passes VMware Ruff, strict mypy and full pytest. Keep existing temporal purging, unseen-instrument holdout, calibration, spread, after-cost and promotion gates unchanged.

### Model accuracy / long-surge research priorities
The objective is early LONG entry before a genuine upward surge, not merely detecting a move after it has started. Keep production linear as the benchmark and early-surge / first-passage heads research-only. On identical purged chronological splits and unseen-asset holdouts, compare feature families and any constrained nonlinear challenger. Evaluate held-out average precision, Brier skill, log loss, calibration fit/audit class support and ECE, precision/recall at fixed thresholds, signal support, time-to-surge, all-row and selected-signal point-in-time spread coverage, and net LONG protective-path expectancy after fees, slippage and spread. Require repeated future-window and unseen-asset consistency. Never use training fit as accuracy proof.

Latest documented owner evidence remains eight candidates / zero promoted; 63 selected signals / zero selected spreads; after-cost expectancy unavailable. No threshold reduction, forced paper order, candidate promotion, multiplier increase or live routing is authorised as a workaround.

### Owner environment and safety
- Hosted GitHub Actions are not used as acceptance gate.
- Owner VMware runs tests locally; GitHub remains the source of truth.
- Preserve local .env, credentials, SQLite stores, backups, WAL/SHM files and untracked files.
- Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, dashboard loopback-only. Live execution is not implemented.
- Update README, `docs/NEXT_SESSION_HANDOVER.md` and `docs/CHANGE_HISTORY.md` on GitHub whenever implementation, test status, safety or operator steps change.


### PR #150 merge finalization — 19 December 2026
- PR #150 merged successfully as `b7337729924c67ca0cbf7ccd2ee622bfc306013d`.
- GitHub branch inventory after merge: `fix/stable-return-regression-20261219`, `main`. The docs PR branch is no longer present; `delete_branch_on_merge=true` is active.
- PR #148 remains the first unfinished code task. Its exact-head VMware results are still pending; no code merge or new owner-data training is claimed.


### PR #151 merge finalization — 19 December 2026
- PR #151 merged successfully as `aea82e1f17c0c25dc93258478b0ea91903fe3034`.
- Branch inventory at the time of the check: `fix/stable-return-regression-20261219`, `main`. PR #151's docs branch is expected to be deleted automatically by the repository setting.
- PR #148 merged as `8bbca8e5d54fc22beea941f40497067a7420fcb1`; its disposable branch was deleted. Issue #149 remains the next label-integrity code task.


### PR #148 merge finalization — 19 December 2026
- GitHub confirmed merge time: 2026-12-18 13:51:30 UTC.
- Merge commit: `8bbca8e5d54fc22beea941f40497067a7420fcb1`.
- Exact VMware validation: source/test state `f5155487bdc55fe5b01f227b76e8107ff0ee2ee9`; Python 3.12.3; Ruff passed; strict mypy passed on 13 source files; pytest 517 passed / 1 skipped / 0 failed, 82% coverage, 46.82 seconds. Skip: optional read-only Binance public integration test.
- The docs-only reconciliation after tests kept both changed Python files byte-for-byte at the same Git blob content, so no code/test changes followed the reported run.
- Branch inventory after merge: only `main`; GitHub automatically removed `fix/stable-return-regression-20261219`.
- Next code task: implement issue #149 corporate-action feature-lookback and outcome-window guards. Do not start a new owner-data model training run until that safeguard has passed the same VMware acceptance workflow.


### PR #153 merge finalization — 19 December 2026
- PR #153 merged successfully as `333898a3415a139e9ea0f06846299e5651f59544`.
- Branch inventory at the time of check: `main`. PR #153's task branch is expected to be removed by the repository's `delete_branch_on_merge=true` setting.
- PR #148 is merged and validated. The next code task is issue #149; no new owner-data training should occur until its corporate-action feature/outcome guards are implemented and VMware validated.


### PR #154 merge finalization — 19 December 2026
- PR #154 merged successfully as `91a76e4084638fdb228e37e7c0bad41c685d6415`.
- Branch inventory after merge: `main`. GitHub's `delete_branch_on_merge=true` setting remains active.
- PR #148 is merged and its task branch is deleted. Issue #149 is next: corporate-action lookback and outcome-window safeguards.


### PR #155 merge finalization — 19 December 2026
- PR #155 merged successfully as `e8542c631b4447f3aceab6046c2ce3dcf4cb964b`.
- PR #148 remains merged with the exact VMware result recorded in README and change history.
- The live task-branch inventory has only `main`; all merged disposable branches were automatically deleted.
- Next code work is issue #149; continue to defer owner-data retraining until corporate-action feature and outcome windows are guarded.


## Issue #149 — corporate-action feature/outcome window safeguards (merged)

**Status:** implementation and VMware acceptance are complete.  
**Pull request:** [#157](https://github.com/NOMORE-M/crypto-ai-trader/pull/157)  
**Issue:** [#149](https://github.com/NOMORE-M/crypto-ai-trader/issues/149)  
**Tested PR head:** `7b84aa39fc857fa777dc7440058258df002b79b5`  
**Main merge commit:** `9843a2f070336a14dc2719ee4cc0e82078d0b1f8`  
**Merged:** 2026-12-18 15:26:51 UTC (19 December 2026, Sydney time).  
**Task branch:** `fix/corporate-action-window-guards-20261219`; GitHub automatically deleted it after merge (`delete_branch_on_merge=true`).

### Implementation now on main
- `src/crypto_trader/corporate_actions.py`: versioned JSON catalogue, event and explicit coverage records, UTC validation, stable exchange/market/product/symbol identity, Binance official-host validation, freshness expiry, deterministic `start < effective_at <= end` boundary semantics, semantic fingerprint and source provenance.
- `learning_application.py`: one shared catalogue gates rolling historical feature lookbacks and central forward outcome labels, including terminal/protective-path returns, excursions, surge and optional first-passage barrier labels. Missing, incomplete, stale, unverified, contradictory or out-of-range coverage fails closed. No price adjustment is applied.
- `market_intelligence.py`: the same catalogue gates live feature lookbacks. A rejected live window produces an explicit per-horizon `NO_TRADE`, so split-contaminated features cannot enter inference.
- Diagnostics record exclusions by stage, instrument, horizon and reason, including separation of corporate-action exclusions from ordinary missing-candle intervals and incomplete trailing outcomes. Catalogue provenance and diagnostics appear in training status/summaries, candidate metrics and registered-model reports.
- Compatibility is bumped to surge-label policy v5 and market-feature definition v10. Incompatible older artifacts are not silently reused. Existing promotion, calibration, chronological purging, unseen-instrument, after-cost and paper-only rules remain unchanged.
- `APP_CORPORATE_ACTION_CATALOGUE_PATH` defaults to `data/corporate_action_catalogue.json`. The committed example is intentionally empty with no coverage and cannot authorise training windows.

### Final owner VMware acceptance — exact tested head
- Python 3.12.3; exact PR head `7b84aa39fc857fa777dc7440058258df002b79b5` asserted in the detached worktree.
- Ruff: **All checks passed**.
- Strict mypy: **Success; no issues in 14 source files**.
- Pytest: **549 passed, 1 skipped, 0 failed** in 45.11 seconds; **82% total coverage** (550 collected).
- The one skip is the optional read-only Binance integration test at `tests/test_market_intelligence.py:3018`, requiring `BINANCE_PUBLIC_INTEGRATION=1`.
- The exact tested head is the second parent of merge commit `9843a2f070336a14dc2719ee4cc0e82078d0b1f8`; main points to that merge commit. No hosted Actions were used as the acceptance gate.

### Source limitation and next required operator task
The catalogue is a manually curated source at this stage, not an automated universe-wide Binance corporate-action feed. Account-specific asset-history endpoints are not complete public instrument history. Official URL hostnames are validated, but event completeness and interpretation still require a deliberate source review.

Before any fresh owner-data training:
1. Read `docs/CORPORATE_ACTION_CATALOGUE.md`.
2. Curate the owner-local `data/corporate_action_catalogue.json` for the intended Binance Spot universe and exact historical training interval, using exhaustive official-source review. Do not infer split events or ratios from OHLC jumps.
3. Assert complete coverage only for instrument/time ranges actually verified; leave uncertain or unreviewed ranges missing/incomplete so the fail-closed gate excludes them.
4. Keep the tracked empty example as a schema example only; do not treat it as production coverage.

No owner-data training, model promotion, candle rewrite, SQLite mutation, local untracked-file edit, credential change or live order execution was performed as part of issue #149. Existing temporal purging, calibration, spread, after-cost and promotion gates remain unchanged. Paper mode and `LIVE_TRADING_ENABLED=false` remain mandatory.

### Repository workflow
- GitHub is the source of truth for tracked files. The owner VMware checkout remains on `main`; never check out task branches locally or clean/reset untracked owner files.
- Before syncing, inspect `git status --short` and preserve local owner files, .env, SQLite stores, backups, WAL/SHM files and model artifacts. Fast-forward `main` only when safe.
- The next engineering/research task remains the separate forward quote/spread evidence work tracked by issue #94. Do not weaken model thresholds or run owner-data retraining as a substitute for catalogue curation or spread evidence.



## Continuation checkpoint — 21 December 2026 (Sydney), current audit session

- Repository snapshot reviewed: main at `0f80bfab762493af5f98cab1019fe419fa1f4fdf`; PR #235 is merged; no open PRs were reported at the initial inventory. One open issue remains: #94, point-in-time quote/spread acceptance and owner-data economic validation.
- Current code-bearing baseline remains PR #177 / source head `53a579576a961e0190699da36d4090778e3aee56`, with the owner-reported VMware result of 561 passed, 1 skipped, 0 failed, 82% coverage. This is historical evidence for that exact head, not a test result for current main.
- Latest supplied owner diagnostics in README show model_ready=false, training disabled, no promoted horizon, all latest cycle decisions NO_TRADE, missing corporate-action catalogue coverage and no valid selected-signal spread / after-cost expectancy. These are owner-reported historical snapshots, not a live runtime observation from this session.
- The corporate-action catalogue remains the primary owner-data blocker. The checked-in example is intentionally empty; the production file is owner-local and must not be guessed, overwritten or fabricated. The documented next action remains read-only inspection of the configured path and file metadata in the running VMware environment, followed by exhaustive official-source review before any training.
- The current README previously listed Ruff, mypy and pytest as separate commands. This PR documents the single fail-fast command: `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing`. Dependencies must already be installed in the active Python 3.12 virtual environment.
- Validation boundary: this session used GitHub repository contents/metadata only. It did not have access to the owner's VMware runtime, local data, catalogue, SQLite stores, model artifacts or historical candle/quote archive. No local test command, backtest, model evaluation, line-by-line runtime audit or live API smoke test was run. No accuracy or profitability improvement is claimed.
- Safety: paper-only remains mandatory; no credentials, settings, databases, catalogue, model state or trading state were changed. No live orders were placed.


## Owner VMware validation — current main, 21 December 2026 (Sydney)

- The owner ran `git pull --ff-only origin main`; Git fast-forwarded local `main` from `0f80bfa` to `ea4eaaec788254dd4a76193ab4f6e63ba3158158`, the merge commit for PR #236.
- On Python 3.12.3 the owner ran the README command `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing`.
- Observed output: Ruff **All checks passed!**; strict mypy **no issues in 14 source files**; pytest **562 collected, 561 passed, 1 skipped, 0 failed in 53.13s**; coverage **82%** (11,194 statements; 1,965 missed). The skip is `tests/test_market_intelligence.py:3018`, the optional read-only Binance public integration test requiring `BINANCE_PUBLIC_INTEGRATION=1`.
- This is the first supplied complete-suite result for the exact PR #236 merge commit. The earlier 561 passed / 1 skipped / 37.30s result documented for PR #177 remains evidence for that older code-bearing head, not a replacement for this current-main run.
- GitHub repository metadata confirms `delete_branch_on_merge=true`; GitHub removes a merged PR's head branch automatically. Do not treat merged-branch cleanup as a separate manual action.
- Evidence boundary: the supplied terminal output did not include a post-pull `git status --short`, so it does not establish the current untracked-file inventory. It contains no new owner runtime/API, database, catalogue, backtest or model-training observations. No accuracy or profitability improvement is claimed.

### Next actions

1. Continue the existing read-only inspection of the running app's effective `APP_CORPORATE_ACTION_CATALOGUE_PATH` and the configured owner-local file metadata/validated counts. Do not edit the catalogue speculatively.
2. Keep `APP_MODEL_TRAINING_ENABLED=false` until reliable source coverage exists for the intended instruments and historical interval.
3. After verified catalogue coverage, confirm live paper-runtime and quote-capture freshness, then allow one scheduled multiplier-1 evaluation. Inspect `/api/training` first and do not queue a duplicate while training is running.
4. Require point-in-time spread coverage for every selected held-out signal, adequate sample support, calibration and positive after-cost LONG protective-path expectancy before promotion. Do not infer profitability from the test-suite result.


## PR #237 merge follow-up — 21 December 2026 (Sydney)

- PR #237 merged at 2026-12-21 02:14:36 UTC as `997a4631567a1d53516052aeac7ec257b1e9810e`. It is documentation-only and does not alter the application code tested on parent commit `ea4eaaec788254dd4a76193ab4f6e63ba3158158`.
- The current `main` tip is therefore
- GitHub automatically removes merged PR heads under `delete_branch_on_merge=true`; do not manually delete successfully merged task branches.


## PR #239 — merged code fix and owner VMware validation (21 December 2026, Sydney)

- Status: merged at 2026-12-21 02:26:41 UTC as squash merge commit `b4b74ab275c2f782950c870698fd2a886d6471bc`.
- PR: [#239](https://github.com/NOMORE-M/crypto-ai-trader/pull/239). Tested PR head: `8997d7dc5e027e0ef2ce146e95a7c5d63372323e`. GitHub confirms the merged task branch `fix/spot-flow-partial-observations-20261221` has been automatically deleted under `delete_branch_on_merge=true`.
- Finding: the Spot microstructure provider previously zero-filled missing buyer/seller quote-notional values during aggregation, then emitted quote-imbalance and buyer-fraction features from a partial window. Missing/malformed/negative trade counts were also treated as zero and partial sums were emitted.
- Fix: notional values are accumulated only when both sides are finite and non-negative; imbalance/fraction become `None` unless every selected bucket is valid and total notional is positive. Trade count becomes `None` unless every selected bucket has an integer count >= 0. Market-feature definition compatibility is v11. Artifacts at v10 remain parseable but are not eligible for current routing/promotion.
- Regression coverage includes seller quote notional missing, negative and malformed; and trade count missing, negative and non-integer. The test-first commits precede the implementation fix. The pre-fix partial-window result was statically traced from source; it was not executed.
- **Owner VMware validation — exact tested PR head, Python 3.12.3:** Ruff **All checks passed**; mypy **Success: no issues found in 14 source files**; pytest **566 passed, 1 skipped, 0 failed in 55.22s**; total coverage **82%** (11,199 statements). The skip is `tests/test_market_intelligence.py:3075`, optional read-only Binance integration gated by `BINANCE_PUBLIC_INTEGRATION=1`. These are owner-supplied results, not hosted Actions output.
- Owner's pre-test `git status --short` showed four untracked owner-local files (including environment backups, a local script and a trading-module backup). They were not staged, modified or removed. Preserve them and all other local data.
- The temporary validation worktree was removed successfully after the primary checkout was fast-forwarded. The initial `git worktree remove /tmp/crypto-ai-trader-pr239` returned successfully; the repeated attempt reported that it was no longer a working tree, and a later `git worktree list | grep` confirmed it was absent. Do not manually remove merged GitHub branches or prune unrelated historical worktrees.
- No live execution, order/risk policy, database migration, owner-local SQLite/catalogue/settings/model state, credentials or live trading was changed.

## PRs #240–#242 — documentation merge follow-ups

- PR #240 merged at 2026-12-21 02:28:49 UTC as `37a0b4560336a5f1d3a76b152d25a5387b16a433`; PR #241 merged at 02:32:21 UTC as `caf054de0ba5a7e69934189557cdc6970b0b8cc9`; PR #242 merged at 02:33:16 UTC as `19b2e545d7e7da99094d9da68c5da3923f996a0c`, the current `main` tip. All three are documentation-only; PR #239 remains the latest code-bearing merge.
- GitHub confirms the merged task branches for PRs #239–#242 were automatically deleted under `delete_branch_on_merge=true`. Do not manually delete merged branches.

### Owner checkout sync and temporary-worktree cleanup — completed

The owner fast-forwarded the primary checkout from PR #236's merge to current `main` at PR #242, with the tracked diff checks passing and the four untracked files preserved. The owner then successfully ran `git worktree remove /tmp/crypto-ai-trader-pr239`; a later repeated removal correctly returned “not a working tree”, and `git worktree list | grep` confirmed that temporary validation worktree is absent. Do not run the removal again. Other historical detached/prunable worktrees were present in the listing and must not be pruned or removed.

The owner-side sync and PR #239 worktree cleanup are complete. Do not repeat either operation solely for this documentation update.

### Next owner-side acceptance work — issue #94

- Do **not** create a second quote collector: broad all-symbol Binance Spot bookTicker capture (PR #97), same-bucket idempotency (PR #118), held-out all-row and selected-signal spread metrics (PR #143), snapshot-only provider wiring (PR #145), and point-in-time feature/corporate-action safeguards (PR #157) are already on main.
- The next gate is read-only owner-data acceptance during deliberate normal runtime operation: inspect active capture settings/status, quote age, storage headroom, and persisted point-in-time quote-observation distribution over the actual historical feature/test interval. Confirm the local database path from `/api/settings`; do not infer it from the repository directory. The service is currently stopped, so do not start it solely for this diagnostic.
- Distinguish absent observations, observations received after the feature cutoff, stale quotes, malformed values, locked quotes and crossed quotes. Keep event-time/cutoff, same-instrument, two-bar freshness, positive-price and `best_bid < best_ask` rules unchanged. Never back-date current quotes.
- Before any owner-data retraining, verify the owner-local corporate-action catalogue against the intended universe and historical interval using authoritative source records. The checked-in example remains empty and is not evidence of coverage.
- Keep `APP_MODEL_TRAINING_ENABLED=false`. Do not invoke `/api/training/run`, enable scheduled training, promote a candidate, edit the catalogue speculatively, or weaken calibration, sample-support, spread or after-cost gates until the corporate-action and point-in-time spread evidence is adequate. After those gates are met, inspect `/api/training` before allowing one scheduled multiplier-1 evaluation; do not queue a duplicate while it is running.


## PRs #242–#246 and current owner runtime checkpoint

- PR #242 merged at 2026-12-21 02:33:16 UTC as `19b2e545d7e7da99094d9da68c5da3923f996a0c`; PR #243 merged at 02:45:00 UTC as `a69c8be006a7054612d8e1fd3d18ee04fe49c2ee`; PR #244 at 02:46:37 UTC as `ddbf4fda6eed363d2bd6daa7e10d82d8ad6aac2c`; PR #245 at 02:47:36 UTC as `d98380213f9fc74269e7f0ac5ecdd62f4b3c8183`; and PR #246 at 02:48:39 UTC as `b8c2f452ea00244970df8a961363c54b4c2fb52a`, the current `main` tip. All five are documentation-only; PR #239 remains the latest code-bearing merge.
- PR #242's Python quality jobs for 3.11 and 3.12, change-history check and merge-history finalizer reported failures. PR #243's Python quality jobs for 3.11 and 3.12 and its change-history job also reported failures with no step details. PR #244's Python 3.11/3.12 quality jobs and merge-history finalizer reported failures with no step details. PR #245's Python 3.11/3.12 quality jobs, change-history check and merge-history finalizer also reported failures with no step details. PR #246's Python 3.11/3.12 quality jobs, change-history check and merge-history finalizer likewise reported failures with no step details. Log retrieval for the failed jobs returned `404 BlobNotFound`; the causes are unresolved. No claim is made that hosted Actions passed, and these red results are not VMware test results. The owner-provided exact-head VMware suite for code PR #239 remains the latest code acceptance evidence.
- The owner's primary checkout was last fast-forwarded to PR #242's `main` tip. PRs #243–#246 were merged afterwards as documentation-only updates; no further owner sync or local Python test run is recorded.
- The application process check in this session found no service listener or matching application process. The latest runtime API diagnostics are therefore unavailable until the owner intentionally resumes the service; do not start it just to gather diagnostics.
- Keep training disabled, live trading locked and paper-only. The owner-data next gate remains issue #94: inspect runtime quote evidence and the owner-local corporate-action catalogue only during deliberate normal runtime operation; no new collector, speculative catalogue edits, training, promotion or gate weakening.

## Latest code merge and owner VMware acceptance — PR #260 (21 December 2026, Sydney)

- **Issue / pull request:** issue [#255](https://github.com/NOMORE-M/crypto-ai-trader/issues/255) was closed by PR [#260](https://github.com/NOMORE-M/crypto-ai-trader/pull/260), `fix: defer protective exits below minimum notional`.
- **Merge metadata:** PR #260 merged at **2026-12-21 04:08:17 UTC** by squash as `3b5ae671c4bafd786e65d641e041760791ae3523`. The exact PR head tested by the owner was `695fb014ba50c9c8a2d9665e76c71efd01c52ee7`; GitHub confirmed that exact SHA remained the live PR head immediately before merge.
- **Owner VMware acceptance (Python 3.12.3):** Ruff reported **All checks passed!**; mypy reported **Success: no issues found in 14 source files**; pytest collected 578 tests and reported **577 passed, 1 skipped, 0 failed in 55.91s**. Coverage was **82%** (11,286 statements; 1,977 missed). The only skip was `tests/test_market_intelligence.py:3105`, the optional read-only Binance integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. This is the owner-supplied test output for the exact PR head, not a hosted Actions result.
- **Change delivered:** protective exits now persist a deferred state when the validated side-specific executable price is unavailable or protected notional including slippage is below the instrument minimum. The position and plan are retained; repeated monitor polls do not create rejected orders. The original trigger and reduce-only side remain latched across restart and price rebound, and retry resumes when executable notional is valid using the same validated ticker snapshot for preflight and fill. Deferred metadata is visible in `paper_portfolio_status` and included in reconciliation. SQLite schema migration is additive. Each partial protective fill consumes the protected tranche atomically; no fill is fabricated and no reduce-only quantity is expanded.
- **Local workspace preservation:** the pre-test `git status --short` showed four untracked files: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`. They were not staged, edited or removed. The supplied transcript switched the owner checkout to the feature branch at the tested head; it does not show a later checkout back to `main`. Preserve all four files and fast-forward the primary checkout to `origin/main` when the documentation follow-up is merged. Do not reset/clean the working tree.
- **Next project gate:** issue #94 remains open for forward quote/spread acceptance and owner-data economics. Keep `APP_MODEL_TRAINING_ENABLED=false`, paper mode enabled and live trading disabled until the owner-local corporate-action catalogue can be verified for the intended universe/interval and point-in-time selected-signal spread evidence is adequate. No training, backtest, walk-forward evaluation, model promotion or profitability claim resulted from PR #260 or its software tests.
- **Safety boundary:** no owner-local databases/WAL/SHM, catalogue, credentials, runtime settings, model artifacts or trading state were accessed or changed. The four untracked files remain owner-controlled. Do not start the runtime or run training merely to complete this code merge.


## Documentation follow-up merge — PR #261 (21 December 2026, Sydney)

- PR [#261](https://github.com/NOMORE-M/crypto-ai-trader/pull/261), `docs: finalize PR 260 validation and merge record`, merged at **2026-12-21 04:10:36 UTC** as squash commit `3c11d00e1280e0410d13f8c698f42e1d7574350d`.
- It updated README Progress / Next and roadmap status, finalized the PR #260 change-history record, added the current owner test/merge checkpoint to this handover and replaced the stale untested statement in `docs/FEATURE_MODEL_DEEP_ANALYSIS.md`.
- Documentation-only validation: content reviewed against the owner-supplied exact-head PR #260 VMware output and GitHub PR #260/#261 metadata. No Python behaviour tests, owner runtime checks or data access were performed for PR #261.
- PR [#262](https://github.com/NOMORE-M/crypto-ai-trader/pull/262) is the documentation-only follow-up recording PR #261's merge metadata and adding PR #261 to the README's documentation-only follow-up list. The PR #262 change-history entry is pending final merge metadata.
- The owner-side checkout was last shown on local branch `fix/protective-min-notional-deferred-20261221` at tested head `695fb014ba50c9c8a2d9665e76c71efd01c52ee7`; the transcript does not show a post-merge checkout to `main`. After PR #262 merges, fast-forward the local primary checkout to `origin/main` with `git checkout main && git pull --ff-only origin main && git rev-parse HEAD`. Preserve all four untracked owner files; do not reset or clean.


## Final documentation checkpoint — PR #262 merged (21 December 2026, Sydney)

- PR [#262](https://github.com/NOMORE-M/crypto-ai-trader/pull/262), `docs: record PR 261 merge metadata`, merged at **2026-12-21 04:11:53 UTC** as squash commit `c0178179bbc970fe4796615b4130caad95ba96b4`.
- The change history now contains verified merge metadata for PR #261 and PR #262. README lists PRs #261 and #262 as documentation-only follow-ups. The current code-bearing merge remains PR #260; no application code changed in these documentation PRs.
- The owner's VMware checkout was last observed on `fix/protective-min-notional-deferred-20261221` at `695fb014ba50c9c8a2d9665e76c71efd01c52ee7`. The next owner-side step is to return the primary checkout to `main` and fast-forward after the current documentation update merges. Use `git checkout main && git pull --ff-only origin main && git rev-parse HEAD && git status --short`; do not clean/reset. Preserve the four untracked files previously listed.
- No Python tests are required or claimed for PRs #261/#262; both are documentation-only. No runtime, owner data, training or live execution was involved.


## Continuation checkpoint — risk/fill quote consistency audit (21 December 2026, Sydney)

- Current main at task start: `da93395bbafa7a5aa03fddea46a07dc54cf7300e`.
- Branch: `fix/reuse-validated-ticker-for-order-risk-20261221`. It is a disposable branch based on that main head.
- Static audit finding: `TradingExecutionModule.submit_order` validates a fresh ticker and passes it to `_match_order`, but previously called `IndependentRiskManager.evaluate(order)` without it. The risk manager independently fetched another ticker. The same mismatch existed when `process_open_orders` rechecked a pending/partial order: the matcher used the fetched ticker while the risk manager fetched a second one. If the second quote was lower, notional and exposure checks could understate the price at which the paper matcher would fill.
- Fix: `IndependentRiskManager.evaluate(..., ticker_override=...)` uses the supplied ticker after the existing instrument and freshness checks; without an override it retains its standalone market-data fetch. Both new and resumed order paths pass the validated ticker used by `_match_order`. Portfolio snapshots may still refresh marks for open positions; order notional is based on the exact execution quote.
- Regression tests: immediate BUY order where the execution ask is 200 and a lower later quote is available; and a partially filled order resumed with the execution ask at 200 while the marked portfolio price remains 100. Both assert rejection against the configured notional cap before another fill. Test fixture tracks quote requests and queued quotes.
- Commit chain: test reproduction `97ecf48f9d92cd845608f61356d02b0720b56306`; source fix `6b7663fa5af5ae2311df2f98bea75c2cbf1b83ae`; test cleanup `785eeb152f1e5301ea77947a219179b7834b7ee5`. Final source/test commit before PR creation: `89e754aa93cb273c370e5ee4c8f79db9f435e0a7`; subsequent PR metadata is checked against the actual GitHub head.
- Validation boundary: no local Python execution is available in this session. No Ruff, mypy or pytest output exists for this branch. Do not merge until the owner runs the full README command on the exact final PR head.
- Current owner-data blocker remains unchanged: issue #94 is open; training remains disabled; corporate-action coverage is not verified; selected-signal spread coverage and after-cost expectancy remain incomplete. No owner-local catalogue/database, training, backtest or runtime was touched.
- Next: run the exact-head VMware quality suite. If green, merge and delete this branch, then resume issue #94 with read-only owner-data checks. If red, diagnose the pasted output and fix on a new GitHub branch.


## PR #264 — market-order risk/fill quote consistency (21 December 2026, Sydney)

- PR [#264](https://github.com/NOMORE-M/crypto-ai-trader/pull/264) is open against `main` from `fix/reuse-validated-ticker-for-order-risk-20261221`.
- Exact PR head: `79fa712417ea909eba71fa959f81e02a998a0134`.
- Three regression tests cover immediate market-order quote divergence, resumed partial-order quote divergence, and the independent risk manager's own maximum quote-age limit when a caller supplies the execution ticker.
- README, change history, runbook and feature/model audit notes are updated in the PR.
- No local Python tests were run in this session. PR #264 must remain unmerged until the owner runs `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing` on the exact head above and supplies the real output.
- If green, merge PR #264, delete its branch, and continue issue #94. If red, diagnose the pasted failure and push a fix on a new task branch/PR.


## PR #264 validation failure and correction — 21 December 2026 (Sydney)

- Owner pulled exact PR head `d813ad1f0ec815fba053e9bcf5aed99132441579`, Python 3.12.3, then ran Ruff only (the supplied command omitted the README's leading Ruff and mypy chain) and Ruff stopped with `F821 Undefined name MarketTicker` at `src/crypto_trader/ai_prediction_decision.py:598`. Mypy and pytest were not run.
- Cause: the new optional `ticker_override: MarketTicker | None` annotation used a foundation domain type without importing it in `ai_prediction_decision.py`.
- Fix: add `MarketTicker` to the existing `.foundation` import block. This is the only source change in the correction commit.
- Corrected PR head: `7b9d92914bd9e78552ca8e375044a14a722e595e`. Three regression tests remain: immediate quote divergence, partial-order resumption at a changed quote, and enforcement of risk-manager freshness on supplied tickers.
- No passing result is claimed. Run the full README command on this corrected exact head. If green, merge PR #264 and delete the branch; if red, diagnose and correct on GitHub before requesting another run.


## PR #264 — F821 import correction clarified (21 December 2026, Sydney)

- The owner supplied this command: `pytest --cov=crypto_trader --cov-report=term-missing`. Its output contained a Ruff-style `F821 Undefined name MarketTicker` diagnostic at `src/crypto_trader/ai_prediction_decision.py:598`, but did not contain a pytest summary. It does not establish that separate Ruff or mypy steps ran.
- Cause: the new optional risk-manager annotation referred to `MarketTicker` without importing it. Corrected by adding `MarketTicker` to the existing `.foundation` import block; code commit `7b9d92914bd9e78552ca8e375044a14a722e595e`.
- PR #264 remains open. No Python test result is claimed. The current GitHub PR head must receive the full README command `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing`.
- After a green exact-head result, merge PR #264, delete its branch, then continue issue #94. A red result must be diagnosed and fixed before another test request.


## Post-merge checkpoint — PR #264 owner validation and merge (21 December 2026, Sydney)

This is the authoritative post-merge update and supersedes the earlier PR #264 pending/open sections above.

- PR [#264](https://github.com/NOMORE-M/crypto-ai-trader/pull/264) was squash-merged at **2026-12-21 04:44:13 UTC** as `dbd66bae46e3942873b6c686c944fa8ac5dbbe56`. The tested final PR head was exactly `9b5a3ce5d4ca00ec1b734812a103c07259040805`; GitHub PR metadata confirmed the same SHA immediately before merge. The remote task branch `fix/reuse-validated-ticker-for-order-risk-20261221` was automatically deleted. The local VMware checkout may still retain its local branch ref.
- Owner VMware transcript: Python 3.12.3; Ruff reported **All checks passed**; mypy reported **Success: no issues found in 14 source files**; pytest collected 581 and reported **580 passed, 1 skipped, 0 failed** in 41.68 seconds; coverage **83%** (11,286 statements, 1,974 missed). The sole skip was `tests/test_market_intelligence.py:3105`, the optional read-only Binance integration gated by `BINANCE_PUBLIC_INTEGRATION=1`. The transcript prompt showed the pytest invocation, while the same supplied output also contained the Ruff and mypy success lines. This validation applies to the exact final PR head only.
- The first test attempt on earlier head `d813ad1f0ec815fba053e9bcf5aed99132441579` found Ruff F821 because `MarketTicker` was missing from `ai_prediction_decision.py` imports. The import was added in source commit `7b9d92914bd9e78552ca8e375044a14a722e595e`, then the corrected final head above passed the owner checks.
- Hosted GitHub Actions quality and history jobs for PR #264, and the post-merge history finalizer, ended as failures before a runner was allocated or any steps were listed (`runner_id=0`, empty step arrays). They yielded no hosted test result. The finalizer therefore did not replace the pending merge fields automatically; this documentation follow-up records the verified merge metadata manually.
- The market order risk/fill mismatch is closed: both new and resumed pending/partial order paths pass the same validated ticker to independent risk checks and simulated matching. The independent risk manager retains its instrument/time freshness validation on an override and still fetches its own ticker for standalone callers.
- This remains a paper-execution risk-control fix only. No training, backtest, walk-forward, model promotion, profitability/drawdown result, live execution, or owner-local data operation was performed.
- **Local VMware checkout:** the supplied command shows the checkout on local branch `fix/reuse-validated-ticker-for-order-risk-20261221` after pulling the tested head. Since its remote branch is now deleted, inspect `git status --short --branch` first, then switch to local `main` and fast-forward `origin/main` when safe. Do not reset, clean or delete owner files; preserve all untracked files and local state. The latest transcript did not include a new status inventory, so do not assume which untracked files remain.
- **Current next gate:** issue #94 remains open. Keep `APP_MODEL_TRAINING_ENABLED=false`, paper mode active and live trading disabled while owner-local corporate-action coverage remains unverified and selected-signal spread coverage/after-cost evidence remain incomplete. Continue read-only owner-data validation only; no training or backtest until both gates are independently satisfied.

## Documentation follow-up — PR #265 merged (21 December 2026, Sydney)

- PR [#265](https://github.com/NOMORE-M/crypto-ai-trader/pull/265), `docs: finalize PR 264 validation and merge record`, was squash-merged at **2026-12-21 04:47:23 UTC** as `0a89b0bbce9d3b421b3bd8d5dc06e466d9d5295b`. Its task branch `docs/finalize-pr264-validation-merge-20261221` was automatically deleted.
- PR #265 correctly finalized PR #264's pending change-history fields and synchronized the README, handover and feature/model audit with PR #264's tested/merged status.
- PR #265's own change-history entry still required finalization because the post-merge workflow failed. GitHub run `50730536189` was retried once; the retry also failed before runner allocation (`runner_id=0`, no steps). PR #266 is the documentation-only follow-up recording PR #265's merge metadata.
- PR #265 was docs-only. No Python behaviour tests, runtime checks or owner-data evaluation were claimed. Its hosted quality/history jobs likewise failed without runner/step output; they are not the code acceptance gate.
- No source code, runtime, owner-local files, databases/WAL/SHM, catalogue, credentials, training or trading state changed.



- PR [#265](https://github.com/NOMORE-M/crypto-ai-trader/pull/265), `docs: finalize PR 264 validation and merge record`, is the documentation-only follow-up for PR #264's verified merge metadata, owner test result and the failed no-runner merge-history finalizer.
- It updates README Progress / Next and roadmap status, finalizes PR #264's change-history record, records the merge/test checkpoint here, and updates the deep feature/model audit. PR #265's own change-history entry is pending its merge metadata.
- No source code, runtime, owner-local files, databases/WAL/SHM, catalogue, credentials, training or trading state is changed by this follow-up.


## Documentation follow-up — PR #266 (21 December 2026, Sydney)

- PR #266, `docs: finalize PR 265 merge record`, is a documentation-only follow-up. It finalizes PR #265's verified 2026-12-21 04:47:23 UTC merge metadata and records squash commit `0a89b0bbce9d3b421b3bd8d5dc06e466d9d5295b`.
- PR #265's merge-history finalizer and one retry failed without a runner or steps. PR #266's own entry remains pending and will be checked against the repository's normal merge-history workflow after merge.
- No application source, runtime, owner-local files, credentials, SQLite/WAL/SHM, catalogue, model artifacts, training or trading state is changed by this follow-up.


### PR #273 — final combined validation checkpoint

- Pull request: [#273](https://github.com/NOMORE-M/crypto-ai-trader/pull/273), draft, base `main`, head branch `feat/platform-independent-spot-exchange-20261222`.
- This PR consolidates the dashboard Logs feature, repository/research audit, persisted UTC daily-equity risk stop, normalized exchange interface, paper/mock adapters and isolated Binance Spot adapter.
- Final full test command from README: `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing`.
- No suite result exists for this PR yet. Do not merge without exact-head output from the owner VMware.
- If green, merge PR #273, delete its branch, then close PRs #270, #271 and #272 as superseded and delete those feature branches. Continue with issue #94 using read-only owner-local data. If red, fix on a new disposable branch and rerun the full command.


## PR #273 — response to first owner VMware run

- The owner ran the combined command on Python 3.12.3 at original commit `7cd2e785f3b6b320fcc3aed184ef605de1c60045`.
- Ruff exited non-zero with 72 findings. The shell's `&&` chain means mypy and pytest were not reached.
- Fixed the reported lint issues in the exchange contract, Binance adapter, mock/paper adapters and their tests. First correction commit: `2d2e1982e103f12f2f4948d5a3a10ebfb52924b7`; follow-up formatting commit: `4c88e719db5874bae883aea9b8eabaf7ecfd762c`.
- The current branch head has advanced. Pull it before rerunning; do not use the old 7cd commit for acceptance.
- Ruff has not been rerun; mypy and pytest have not run for this integration PR. Keep PR #273 draft until the complete exact-head suite is green.


## PR #274 merged — awaiting final PR #273 validation (22 December 2026)

- PR #274, [Fix Binance adapter typing, imports and journal SQL](https://github.com/NOMORE-M/crypto-ai-trader/pull/274), was squash-merged into PR #273. Squash commit and new PR #273 branch head at this checkpoint: `ad4a70543c94fdc87a076e6ad1742491ebde9a24`.
- Owner VMware results on the unchanged PR #274 head `881134c3f776d3e657a42fe00879b6fa0e0a1af5`: Ruff passed; mypy reported no issues in 20 source files; pytest reported 595 passed, 1 skipped, 81% total coverage. Ruff and pytest were in one command; mypy was run separately, all on the same unchanged SHA.
- The PR #274 corrections include proper package-relative imports, Mapping-based API parameters, typed JSON account validation, credential narrowing, SQLite parameter-tuple separators in journal/kill-switch statements, and a journal update regression test.
- These results validate the PR #274 head only. The merged PR #273 tree at `ad4a70543c94fdc87a076e6ad1742491ebde9a24` still requires one complete exact-head command: `ruff check src tests && mypy && pytest --cov=crypto_trader --cov-report=term-missing`.
- Keep PR #273 draft and unmerged until the full suite is green on its final head. Do not merge it on the strength of pre-merge PR #274 results alone.


## Owner rerun on merged PR #273 head — 22 December 2026

- Owner checked out and fast-forwarded `feat/platform-independent-spot-exchange-20261222` to exact head `e74ae0ead012f35cd40b03d1438ecef96efac7ab`, Python 3.12.3.
- `ruff check src tests`: all checks passed.
- `pytest --cov=crypto_trader --cov-report=term-missing`: 595 passed, 1 skipped in 42.30s; total coverage 81%. The single skip is the optional read-only public Binance integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`.
- The command pasted for this run did not contain `mypy`. The preceding mypy success (`Success: no issues found in 20 source files`) was on PR #274's pre-merge head `881134c3f776d3e657a42fe00879b6fa0e0a1af5`, not explicitly invoked at `e74ae0e`.
- **Remaining acceptance step:** run `mypy` alone on the unchanged `e74ae0ead012f35cd40b03d1438ecef96efac7ab` checkout. Do not change files or pull new commits before doing so. If it passes, the exact PR #273 head has all three validation results. Then merge #273, remove its branch, close #270–#272 as superseded, and continue issue #94. If it fails, fix and rerun the complete suite.


## Mypy completed on PR #273 docs-only successor — 22 December 2026

- Owner ran `mypy` on exact branch head `ade3b1f7d3c023b09b574e36cd4cf552acc97440`; result: `Success: no issues found in 20 source files`.
- On parent head `e74ae0ead012f35cd40b03d1438ecef96efac7ab`, owner previously ran Ruff (all checks passed) and pytest (595 passed, 1 skipped, 81% total coverage).
- The e74→ade commit changed only `README.md`, `docs/CHANGE_HISTORY.md` and `docs/NEXT_SESSION_HANDOVER.md`; no source or test files changed.
- This is effectively a green source/test result across the unchanged code tree, but for exact final-head acceptance run the complete command below once on the current PR #273 head after this documentation update. Do not create another docs commit after that final validation before merging.

## 2026-12-22 — PR #273 merged and issue #94 timestamp integrity follow-up

- PR #273 merged to `main` as squash commit `460b6e31aa71e90b41cc4e074623be19ea30d3a3`. Exact owner VMware-tested PR head: `d03cb08e6dff1c07f466a4b3cf8d5c2eedb4c90e`, Python 3.12.3; Ruff passed, mypy clean in 20 source files, pytest 595 passed / 1 skipped, 81% coverage. The only skip was the opt-in read-only Binance public integration test. PRs #270–#272 are closed as superseded; do not assume their branch refs were deleted.
- New issue #94 follow-up branch: `audit/issue94-spread-acceptance-20261222`. Source review found an integrity gap: broad REST snapshot payload time could be inconsistent with `MarketObservation.observed_at` (the collector's local receive time) and could incorrectly refresh an old observation. For the REST snapshot dataset, provider freshness now uses the envelope timestamp only. For WebSocket flow buckets, quote-specific receive time is rejected if later than the bucket envelope's final receive time.
- Regressions added for both mismatch cases. Market-feature definition compatibility advances to v13; v12 artifacts remain parseable for audit but cannot route/promote under the new code.
- **Pending owner validation:** run Ruff, strict mypy and full pytest on PR #275's exact head. No model accuracy or profitability claim is made.
- **Issue #94 owner-local gates remain blocked:** inspect the active catalogue path and real `data/corporate_action_catalogue.json` metadata/coverage read-only; confirm forward quote capture freshness and storage/disk/backup headroom; compare all-row vs selected-signal spread coverage in the next multiplier-1 run; only then evaluate per-horizon calibration, support and after-cost LONG protective-path returns. Do not edit the owner catalogue, database/WAL/SHM, settings, registry or model artifacts from a remote repository session. Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, no private credentials and no live orders.


## Owner-local broad quote continuity and batch-cadence result — 22 December 2026 (Sydney)

The owner supplied the full read-only `crypto-ai-trader-sqlite coverage` output from the configured active market-data directory. The report timestamp is **2026-12-21T23:26:35.653913Z**; the observed quote window ends at **2026-12-21T23:25:03.548Z**. The database path existed and all four expected stores (`market_data.sqlite3`, `paper_trading.sqlite3`, `application.sqlite3`, `model_registry.sqlite3`) were present. The diagnostic reports itself read-only; no store, WAL/SHM, setting or catalogue modification was reported.

- The `spot_quote_snapshot_5m` batch series contains **1,166 aligned batches** between 2026-12-16 05:45 UTC and 2026-12-21 23:25 UTC. There are **1,653 expected five-minute slots**, **487 unobserved slots**, an interval coverage ratio of **0.705384 (70.54%)**, and **230 separate gap intervals**.
- The longest gap is **535 minutes**, from 2026-12-20 16:40 UTC to 2026-12-21 01:35 UTC, representing 106 missing five-minute slots. The report's notes are explicit: unobserved intervals mean no valid quote row was stored; this may reflect capture interruption, invalid/duplicate data or no valid two-sided quote. It does not prove missing trades or an exchange outage. Leading/trailing intervals outside the observed span are excluded.
- Batch counts by UTC date: 16 Dec 178; 17 Dec 238; 18 Dec 237; 19 Dec 246; 20 Dec 154; 21 Dec 113. Distinct-instrument distribution: 542 in 1,102 batches and 543 in 64 batches. Sixty batches contained two receive-time row sets (48 with 1,084 rows and 12 with 1,086); invalid bucket rows, unaligned batches and unaligned rows were zero.
- The latest local active-ticker reference contains 540 instruments; 540/540 had at least one aligned quote bucket (100% universe-presence coverage, zero symbols without any aligned bucket). However, the newest/oldest ticker-row ages were 846,361–850,342 seconds (about 9.8 days) at report time, and every batch held 542 or 543 distinct instruments—above the stale 540-instrument reference. This inventory is a cardinality proxy only, not the exact historical/rotating training universe.
- The per-series continuity records report 1,166 distinct buckets, 487 unobserved intervals and 60 duplicate interval rows across the measured endpoints. Numeric timestamp alignment and universe presence do not validate bid/ask payload values, freshness at each feature cutoff or executable spread. The report's `training_window_scope_included` is false; it does not report held-out selected-signal coverage or after-cost returns.

**Disposition:** forward quote data is present across the broad universe, but the observed five-minute cadence is incomplete. This audit does not satisfy issue #94's selected-signal spread gate or corporate-action gate. It is a historical snapshot from 21 December UTC; its 92.105-second last-observation age applied only at report generation and must not be described as current feed freshness on 22 December.

### Next owner inspection — GET-only, no training

When the already-running loopback application is available, collect the following status endpoints. They are GET-only. Do not restart the application just to obtain this snapshot; if it is stopped/unavailable, report that fact rather than starting training or changing settings.

```bash
for endpoint in quote-capture training models settings; do
  echo "===== GET /api/$endpoint ====="
  curl --show-error --fail --silent --max-time 5 "http://127.0.0.1:8765/api/$endpoint" | python -m json.tool
done
```

- `/api/quote-capture`: current `task_running`, status, last success, error and last result; this is not inferred from the old coverage report.
- `/api/training` and `/api/models`: compare `test_rows_with_spread` / `test_row_spread_coverage` with `selected_signals_with_spread` / `selected_signal_spread_coverage` for the newest compatible records. Record the training fingerprint, selected-signal counts, missing spread reasons and net-return availability. Do not call POST `/api/training/run`.
- `/api/settings`: read the active `APP_CORPORATE_ACTION_CATALOGUE_PATH`. The application resolves a relative path from its own working directory, so a shell-relative path is conclusive only if that is the same directory. Inspect the real catalogue's path, metadata, validity and exact-instrument coverage read-only; the checked-in empty example is not owner-data evidence.
- Keep `APP_MODEL_TRAINING_ENABLED=false`. Do not edit the catalogue, database/WAL/SHM, settings, registry, model artifacts or paper ledger; do not backfill, train, promote, request private exchange access or send live orders. Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false` and credentials blank.

## Completed task — PR #286, 22 December 2026

- [PR #286 — Binance Spot side-aware commission preflight](https://github.com/NOMORE-M/crypto-ai-trader/pull/286) merged at **2026-12-22 02:09:42 UTC** as `8183f98c8d0eac97a1ccc1b912e1344a828ff524`.
- Exact owner-tested PR head: `6e87642a97e59e44081d9e028c796c34678e0830`, Python 3.12.3. Ruff passed, mypy found no issues in 20 source files, pytest reported **602 passed, 1 skipped, 0 failed in 43.12s**, and total coverage was **82%** (12,643 statements; 2,312 missed). The one skip is the opt-in read-only Binance integration test.
- The branch was automatically deleted after merge. The merged fix records standard/tax/special maker/taker plus buyer/seller commission, uses taker + buyer in the BUY funds preflight and does not assume a BNB discount. Multi-asset fill-fee attribution remains incomplete.
- No authenticated account, API key, testnet or live order was used. Paper-only mode is unchanged; live adapter runtime wiring remains blocked.

## Current open task — PR #287, 22 December 2026

- Draft [PR #287 — dynamic and account-specific Binance Spot filters](https://github.com/NOMORE-M/crypto-ai-trader/pull/287), branch `fix/binance-dynamic-spot-filters-20261222`.
- This branch adds `PERCENT_PRICE` / `PERCENT_PRICE_BY_SIDE` reference-price checks, account `myFilters` overlays, normal and Spot TWAP/VP open-order counts, `MAX_POSITION`, `MAX_ASSET` and cached symbol resolution. It fails closed for malformed, stale or unsupported filter reference data.
- Reconciliation brings the exact merged PR #286 side-aware `FeeSchedule`, Binance buyer/seller commission parsing, conservative BUY quote precheck and its regression into this same branch. The first VMware run on `67e528a2cb351d517662d96d99469003ca5faab0` stopped at Ruff's import-order check; mypy and pytest were not reached. That import order is fixed in commit `28f090e0a6e08b67038219f8ccee58490f643d3f`.
- **Validation pending:** the first attempt on code head `67e528a2cb351d517662d96d99469003ca5faab0` reported only the Ruff import-order error; `mypy` and `pytest` did not run. The import fix is in source commit `28f090e0a6e08b67038219f8ccee58490f643d3f`; subsequent docs-only follow-ups do not change Python code/tests. Record the live PR head using `git rev-parse HEAD`, then run the full README quality command on that exact SHA; do not merge on stale results.
- Primary API contract research is documented in `docs/research/2026-12-22_binance_spot_order_safety.md`. The filter preflight request-weight estimate is 141 baseline / 143 with reference price / 145 with five-minute average fallback, before existing ticker, balances, commission and clock requests.
- No authenticated account, private key, testnet, owner database, paper ledger or live order is used. Live mode remains disabled.

**Next:** rerun the full local VMware quality suite on the new live PR #288 head after fast-forwarding branch `fix/protective-exit-unavailable-quote-audit-20261222`. Do not merge either code PR until Ruff, mypy and pytest all pass on that exact combined head. If green, merge PR #287 first with a normal merge commit to preserve the tested ancestor; retarget PR #288 to main and merge only its tested incremental change. If red, diagnose and rerun. Only after both code PRs are merged, continue issue #94 GET-only owner-data gates; do not train, backfill, promote or change owner data.

## Stacked validation task — PR #288 (22 December 2026)

- Draft [PR #288 — fix stale quote metadata in deferred protective exits](https://github.com/NOMORE-M/crypto-ai-trader/pull/288), branch `fix/protective-exit-unavailable-quote-audit-20261222`, stacked on PR #287 branch `fix/binance-dynamic-spot-filters-20261222`.
- The first incremental commit is test-only: `test: reproduce cross-instrument stale quote basis in deferred exits`. It adds the regression while leaving the old `trading_execution.py` exception handler unchanged. Source inspection shows that the regression expects `executable_quote_unavailable` but the old handler selects `last_trade_after_slippage` from the other instrument's quote. The test was not executed here.
- The following implementation commit changes the failing branch to record `executable_quote_unavailable` with `executable_price=None`. No order or PnL path changes.
- PR #287 also adds two mock-only resilience regressions for 429 Retry-After backoff and an automatic persistent halt after repeated 503 read failures; no production adapter runtime behavior changed for these tests.
- PR #288 head includes PR #287's dynamic/account-specific filter implementation, the 429 backoff and repeated-503 halt regressions, then the test-first two-instrument protective-exit regression and fix. The complete VMware command on the live PR #288 head validates both code tasks and the adapter resilience tests in one run; the README identifies the last successful #286 result separately and does not confuse it with this pending branch.
- If green, merge PR #287 with a normal merge commit so its tested head remains an ancestor, then retarget PR #288 to main and merge its already-tested incremental changes. If red, diagnose and rerun; do not merge.
- No credentials, account, private API, testnet, owner SQLite/WAL/SHM, paper ledger or live order is accessed. Keep paper mode; live remains disabled.


## PR #285 historical merge metadata

PR [#285](https://github.com/NOMORE-M/crypto-ai-trader/pull/285) merged at **2026-12-21 23:38:32 UTC** as `dafbfa66ce77143f79955a313b72da98c19e1646`. That was the main tip at the time; current `main` subsequently advanced when PR #286 merged as `8183f98c8d0eac97a1ccc1b912e1344a828ff524` on 22 December 2026. PR #286's validation/merge details are recorded above.


## Worker 2 continuation — 23 December 2026

- Current main observed: `c38e03ee49f5629169b7cf8c5b201f8133889269`. Worker 2 documentation/review branch: `w2/worker2-audit-reviews-coordination-20261223`, [PR #296](https://github.com/NOMORE-M/crypto-ai-trader/pull/296); see [Worker 2 coordination](coordination/W2.md).
- Published source-derived contracts: [model signal](contracts/model_signal.md) and [backtest API](contracts/backtest_api.md). No application source/tests changed. The evaluator cost note clarifies that the legacy `round_trip_fee_rate` argument is supplied as a per-side fee and doubled; the calculation is consistent with tests, but the name is misleading. Feature-time spread is a cost estimate, not exit-time execution evidence.
- Worker 2 approved current PR #293 head `32a94da8d91c5da6e2ae256e10330ee8b3019e5a` and PR #294 head `78ebb23789fb96b4a1597dea481deb0902f52751`. Formal review files are `docs/coordination/reviews/w1-durable-exchange-state-hardening.md` and `docs/coordination/reviews/w1-spot-accumulation-execution.md`. The source/test blobs match their owner-VM-tested code/test ancestors, but exact current heads still need full VM validation.
- PR #295 adds `scripts/run_tests.sh` and `scripts/vm_test.sh`. The first owner preflight must run `bash -n` on both scripts and execute `vm_test.sh --no-merge` before any merge-mode request. No run has been performed by Worker 2 in this repository-side session.
- Issue #94 remains blocked by owner-local corporate-action coverage and incomplete quote history. Latest supplied audit found 616,796 5m quote snapshots for all 542 manifest instruments, only 2,089/53,658 pre-split sampled grid points with a valid recent spread, and 414 missing 5m batch slots/218 gaps (maximum 535 minutes). This is not held-out selected-signal spread coverage. Inspect only GET endpoints on an already-running app; keep training disabled and do not mutate owner data.
- Preserve the four untracked owner files, `.env`, databases/WAL/SHM, settings, registry, models and paper ledger. Paper mode only; live execution is not authorised.


## Worker 2 continuation — current-main sync and branch-cleanup handoff (23 December 2026)

- Latest `main` is `3a4c75ccb12568b37f3ff0d34d863af2fc99674f` (commit `Update AGENTS.md`). Worker 2 branch `w2/worker2-audit-reviews-coordination-20261223` now includes that exact AGENTS content and a two-parent merge commit. PR #296 remains open; compare it with current main before the final local pull.
- Worker 2's own branch audit is recorded in `docs/coordination/W2.md`: active PR #292 branch `docs/bstocks-onchain-timeline-audit-20261222`; active PR #296 branch `w2/worker2-audit-reviews-coordination-20261223`; former PR #291 branch merged/deleted. No W2 branches are listed for deletion.
- Historical H-W2-to-W1-001 finding: PR #295 originally lacked `scripts/cleanup_branches.sh` and a post-loop call. Worker 1 subsequently added both; the current #295 head is `d576edc4048e2953ca4c2bc4a21ec839310b2ae5`. H-W2-to-W1-001 is resolved at source level (VM validation pending). Worker 2 did not modify Worker 1 files.
- PR #296 is documentation-only: contracts in `docs/contracts/`, Worker 2 board, source-derived fee/spread limitations and current Worker 2 reviews of #293/#294. No new source/test change, model fit, backtest, promotion or owner-data mutation was made. The hosted Actions jobs repeatedly show failure with no execution steps and unavailable logs; root cause unknown.
- First human VM operation remains one combined non-merging validation: syntax-check PR #295 scripts, then run `vm_test.sh --no-merge` on `w1/vm-test-runner`, `w1/durable-exchange-state-hardening`, and `w1/spot-accumulation-execution`. Do not use merge mode until Worker 1 resolves the cleanup-helper handoff and the non-merging run is green. PR #296 itself does not require Python behaviour tests.
- Keep issue #94 blocked pending owner-data GET diagnostics, complete per-instrument corporate-action coverage and selected-signal spread availability. Keep `APP_MODEL_TRAINING_ENABLED=false`, `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, and credentials blank. Preserve all four owner untracked files, .env, database/WAL/SHM, settings, registry, model artifacts and paper ledger.


## Worker 2 branch audit and cleanup-helper handoff — 23 December 2026

- Latest main is `3a4c75ccb12568b37f3ff0d34d863af2fc99674f`; Worker 2 branch `w2/worker2-audit-reviews-coordination-20261223` includes this commit as a merge parent and contains the same current `AGENTS.md` blob. PR #296 remains open, documentation-only.
- The W2 branch audit is in `docs/coordination/W2.md`: PR #292 branch and PR #296 branch are active; PR #291's former branch is merged/deleted; no W2 branch is listed for deletion.
- H-W2-to-W1-001 (`docs/coordination/handoffs/H-W2-to-W1-001-branch-cleanup-helper.md`) was sent after the helper was initially absent; Worker 1 has since added `scripts/cleanup_branches.sh` and invokes it after the branch loop. The source-level correction is in PR #295 current head `d576edc4048e2953ca4c2bc4a21ec839310b2ae5`; owner VMware syntax/no-merge validation is pending. No W1 files were edited by Worker 2.
- First VM operation: `bash -n scripts/run_tests.sh`, `bash -n scripts/vm_test.sh`, `bash -n scripts/cleanup_branches.sh`, then one `vm_test.sh --no-merge` batch for `w1/vm-test-runner`, `w1/durable-exchange-state-hardening` and `w1/spot-accumulation-execution`. This validates the helper and current exact tips without merge/delete. Do not use merge mode before this run passes and W1 resolves H-W2-to-W1-002.
- PR #296's hosted GitHub Actions jobs have repeatedly failed with zero recorded steps and unavailable logs; cause unknown. This PR contains docs only, so no Python behaviour test was run or claimed. Current source/test-head approvals for PRs #293/#294 remain on their reviewed SHAs; the latest code/test ancestor results are not substituted for a fresh current-tip VMware run.
- Issue #94 owner-data gates remain unchanged. No training, backfill, promotion, owner catalogue/database/WAL/SHM/settings/registry/model mutation or live order occurred. Keep paper mode, training disabled and credentials blank.


## Worker 1 cleanup-helper follow-up — 23 December 2026

- PR #295 current head is `d576edc4048e2953ca4c2bc4a21ec839310b2ae5`. Worker 1 added `scripts/cleanup_branches.sh`; `scripts/vm_test.sh` copies it before switching branches and invokes it after the loop (dry-run under `--no-merge`). This resolves H-W2-to-W1-001 at the implementation level. Owner VMware `bash -n` and combined preflight remain pending.
- Worker 2 reviewed the cleanup implementation and reproduced one incomplete-cleanup edge case in [H-W2-to-W1-002](coordination/handoffs/H-W2-to-W1-002-cleanup-local-merged-branch.md): the remote loop sets `processed[branch]` before testing remote-tip ancestry, and the local loop skips processed names. If `origin/feature` is unmerged but the local `feature` tip is an ancestor of `origin/main`, that local ref is skipped. Worker 1 owns the correction.
- Current PR #293 head `00c089f13b0a2619df1ef9f8c87ae8415109521f` retains the owner-tested `state.py` and `test_exchange_state.py` blobs from head `d977e79c8d9f6dc8da055ce751de5f32d34cebc6`; Worker 2 refreshed approval to the current exact head. Current PR #294 head `57e095843466967d25b818704fa0ebbf0d833225` retains the owner-tested `trading_execution.py` and `test_spot_accumulation.py` blobs from head `166b1045613c0bfa969402373806b425be2ac663`; Worker 2 refreshed approval to the current exact head. Fresh full VM suite on both tips remains mandatory.
- The combined non-merging owner VM command is recorded in `docs/coordination/W2.md`. Run it only after fast-forwarding the local bStocks documentation branch to its current remote head if that branch is checked out; preserve the four untracked owner files. Do not use merge mode until the run is green and H-W2-to-W1-002 is resolved.
- PR #292 branch has been synced with current main `3a4c75ccb12568b37f3ff0d34d863af2fc99674f`; it remains active/open. PR #296 also has current main as an ancestor and remains active/open.


## Worker 2 latest review checkpoint — 23 December 2026

- PR #293 current head `00c089f13b0a2619df1ef9f8c87ae8415109521f` remains source/test-identical to the owner-tested ancestor `d977e79c8d9f6dc8da055ce751de5f32d34cebc6`; current blobs are `56ed3d09c448d5196d6d5dbd28afed8bf0c54035` (`state.py`) and `3bcd35161799fa13a5258cb307b911b0347b791f` (`test_exchange_state.py`). Worker 2 refreshed APPROVE on the exact current head. Fresh full VMware result is still required.
- PR #294 current head `57e095843466967d25b818704fa0ebbf0d833225` remains source/test-identical to owner-tested ancestor `166b1045613c0bfa969402373806b425be2ac663`; current blobs are `bf0bb4bdc9a35c271adb45d6e1f9d4844a7bb042` (`trading_execution.py`) and `2837fad619ac5e9eee55edf5e0428c6e5eb62394` (`test_spot_accumulation.py`). Worker 2 refreshed APPROVE on the exact current head. Fresh full VMware result is still required.
- PR #295 current head is `d576edc4048e2953ca4c2bc4a21ec839310b2ae5`; the helper exists and is called after the VM branch loop. H-W2-to-W1-001 is resolved in source; H-W2-to-W1-002 remains open because the `processed` guard still skips an independently merged same-name local branch. Do not use merge mode until W1 fixes it and the no-merge VM preflight passes.
- PR #297 current head `e8748ae3ee5578cee549223f26535760af30f239` documents the `LocalExchangeStateProvider` vs `LocalExchangeState.snapshot()` protocol mismatch correctly and the strategy plan matches PR #294. Worker 2 posted COMMENT review ID `6460952302`: correct the `Pull request` link under PR #297 in `CHANGE_HISTORY.md` (currently #296) and sync from current main `3a4c75ccb12568b37f3ff0d34d863af2fc99674f`.
- PR #296 stays documentation-only, no Python behavior tests claimed. PR #292 and #296 are current-base branches at main `3a4c75...`; preserve their exact current remote heads when syncing. No new owner-local data or model work was performed.


## PR #297 Worker 2 review — 23 December 2026

- PR #297 head `e8748ae3ee5578cee549223f26535760af30f239` was reviewed. The adapter-state protocol mismatch is source-confirmed and correctly documented; the strategy API matches the operator-defined paper Spot surface in PR #294. Worker 2 submitted COMMENT review `6460952302` requesting correction of the #297 change-history `Pull request:` link (currently incorrectly `#296`) and syncing the branch from current main `3a4c75ccb12568b37f3ff0d34d863af2fc99674f`. No approval was submitted pending those corrections.

## Cleanup handoff status — latest PR #295 head

- H-W2-to-W1-002 remains unresolved at PR #295 head `d576edc4048e2953ca4c2bc4a21ec839310b2ae5`; `scripts/cleanup_branches.sh` still marks remote names as processed before checking remote ancestry and skips the local same-name ref. The isolated-bare-repository reproduction and requested fix are in `docs/coordination/handoffs/H-W2-to-W1-002-cleanup-local-merged-branch.md` and PR #295 comment. Keep merge mode blocked.


## Worker 2 continuation — latest cleanup and adapter-contract review (23 December 2026)

- Current main remains `3a4c75ccb12568b37f3ff0d34d863af2fc99674f`. PR #296 is a current-main descendant and remains open, documentation-only. Its body now records the latest #293/#294 approvals and H-W2-to-W1-001/002/003 status.
- PR #293 latest observed head `00c089f13b0a2619df1ef9f8c87ae8415109521f` and PR #294 latest observed head `57e095843466967d25b818704fa0ebbf0d833225` remain source/test-identical to the owner-tested source/test ancestors. Worker 2 approvals are recorded on those exact heads. Fresh full VMware suites remain mandatory after Worker 1 fast-forwards each branch to current main.
- PR #295 latest observed head `d5cd55986099a63843a706a0a667ea138c844c67` includes the cleanup helper and post-loop call. It also fixes H-W2-to-W1-002 with an isolated bare-repository regression fixture. H-W2-to-W1-003 remains open: the helper validates a branch SHA, then uses generic remote/local deletion commands without an atomic expected-SHA precondition. See `docs/coordination/handoffs/H-W2-to-W1-003-exact-sha-delete-race.md` and PR #295 comment `7953420195`. Do not use applying cleanup or merge mode until W1 fixes and tests this.
- PR #297 latest observed head `6a4ce229669a948c471543736629e6497c945c1f`; its change-history line now correctly links #297. The exchange adapter/local-state protocol mismatch is accurately documented and the strategy plan matches PR #294 source. Worker 2 has COMMENTed and requested the one-commit current-main sync before approval. No Python behavior tests are required for this docs-only PR.
- Current pending owner command is the three-branch non-merging VM preflight in `docs/coordination/W2.md`. It must wait until Worker 1 syncs #293–#295 with main and resolves H-W2-to-W1-003. The command is syntax checks for all three scripts followed by `vm_test.sh --no-merge` for `w1/vm-test-runner`, `w1/durable-exchange-state-hardening`, and `w1/spot-accumulation-execution`.
- H-W2-to-W1-001 and H-W2-to-W1-002 are closed at source level. H-W2-to-W1-003 is the only outstanding W2→W1 cleanup handoff. The issue #94 owner-data blocker remains; do not train, backfill, promote or mutate owner-local state.
- W2 branch audit: active PR #292 (`docs/bstocks-onchain-timeline-audit-20261222`) and PR #296 (`w2/worker2-audit-reviews-coordination-20261223`); PR #291 branch merged/deleted; no W2 branches requested for deletion.


## Worker 2 latest branch/review checkpoint — 23 December 2026

- Main remains `3a4c75ccb12568b37f3ff0d34d863af2fc99674f`. PR #296 branch is a current-main descendant; branch/PR remains open and documentation-only.
- PR #293 current head `11fb4111e5127bd55d27288556201f4bc58d203f` has unchanged source/test blobs `56ed3d09c448d5196d6d5dbd28afed8bf0c54035` (`state.py`) and `3bcd35161799fa13a5258cb307b911b0347b791f` (`test_exchange_state.py`) matching owner-tested head `d977e79c8d9f6dc8da055ce751de5f32d34cebc6`. Worker 2 refreshed APPROVE on exact head `11fb...`. PR #294 current head `eeec489af497526fe4c425e1e487f1a3214df15f` has unchanged source/test blobs `bf0bb4bdc9a35c271adb45d6e1f9d4844a7bb042` (`trading_execution.py`) and `2837fad619ac5e9eee55edf5e0428c6e5eb62394` (`test_spot_accumulation.py`) matching owner-tested head `166b1045613c0bfa969402373806b425be2ac663`. Worker 2 refreshed APPROVE on exact head `eeec...`. Both branches remain based 2 commits behind current main; W1 must sync and run fresh exact-tip VMware suites.
- PR #295 current head `b5bd25d9bb47f4f685bee74b282469407cffc220`. The cleanup script blob remains `b552fbc9689b5e74335c67d9b9ff7745ab5b6e0a`, unchanged from the reviewed version. H-W2-to-W1-001/002 are fixed at source level, with the isolated bare-repository regression fixture and pytest wrapper for #002. H-W2-to-W1-003 remains open: exact-SHA checks are not coupled atomically to `git push --delete` / `git branch -D`. Worker 2 COMMENT review `6461308013` is anchored to this exact head. Do not apply cleanup or use merge mode until W1 fixes this and adds a move-after-check fixture.
- PR #297 current head `9b487eef9b14a0ef9d88e85680720135bbd82b40`. The PR #297 change-history link is corrected. The adapter-state protocol mismatch and strategy plan contract remain accurate. Worker 2 COMMENT review `6461290899` confirms content but asks W1 to sync its one-commit-behind branch from main before approval.
- Sandbox validation attempt: `git clone --depth 1 --branch w1/vm-test-runner https://github.com/NOMORE-M/crypto-ai-trader.git` failed with `Could not resolve host: github.com`. No sandbox tests ran. The owner VMware is the only available test environment for the pending exact-head suite.
- Final owner command is blocked until W1 syncs PRs #293–#295 with main and fixes H-W2-to-W1-003. Then use the command in `docs/coordination/W2.md`: syntax-check the three scripts and run `vm_test.sh --no-merge` for #295/#293/#294. No merge, deletion or cleanup-apply operation is authorised in this preflight.
- Branch audit: W2 owns only active PR #292 and #296 branches; PR #291 is merged/deleted; `Branches to delete` remains `None`. Issue #94 remains blocked on owner-local GET-only runtime/capture and exact corporate-action coverage evidence. Do not train, backfill, promote or mutate owner data.


## Final Worker 2 checkpoint — current-main sync completed (23 December 2026)

- Current main: `3a4c75ccb12568b37f3ff0d34d863af2fc99674f`. All reviewed Worker 1 PR branches #293, #294, #295 and #297 are now based on current main (compare behind=0).
- PR #293 current head `129f1fe3b5d9ead5d77073b14ec2190ec3f5ab72`: Worker 2 APPROVED review `6461361550`. Its `state.py` and `test_exchange_state.py` blobs remain identical to owner-tested ancestor `d977e79c8d9f6dc8da055ce751de5f32d34cebc6`. New exact-tip VMware suite still required.
- PR #294 current head `6715864bf74ab885b9180e4eb8907d58bdace24f`: Worker 2 APPROVED review `6461362285`. Its `trading_execution.py` and `test_spot_accumulation.py` blobs remain identical to owner-tested ancestor `166b1045613c0bfa969402373806b425be2ac663`. New exact-tip VMware suite still required.
- PR #297 current synced head `e439fd5e1ce5b3f9331651537888b3e610dab40c`: Worker 2 APPROVED documentation review `6461362864`. The change-history link correctly points to #297; the documented `LocalExchangeStateProvider` / Binance snapshot protocol mismatch is confirmed and remains an integration follow-up. No Python behavior tests required.
- PR #295 current synced head `7be73ab5aec53ed7ffcea3ea68127748c4292581`: H-W2-to-W1-001 and H-W2-to-W1-002 are fixed in source; current script includes the isolated bare-repository fixture and pytest wrapper. H-W2-to-W1-003 remains open; cleanup script blob `b552fbc9689b5e74335c67d9b9ff7745ab5b6e0a` still uses non-conditional `git push --delete` and `git branch -D` after point-in-time SHA checks. Worker 2 COMMENT review `6461365048`. Do not use cleanup APPLY or merge mode until exact-SHA remote lease/local expected-OID deletion and move-after-check regression are implemented.
- Sandbox validation was attempted by cloning the helper branch, but DNS resolution of `github.com` failed. No sandbox test ran. Owner VMware remains the only available acceptance environment.
- Human stop reason: once W1 fixes H-W2-to-W1-003, run the single combined non-merging VM command in `docs/coordination/W2.md`: syntax checks for all three scripts, then `vm_test.sh --no-merge` for `w1/vm-test-runner`, `w1/durable-exchange-state-hardening`, `w1/spot-accumulation-execution`. It runs final cleanup in dry-run; no branches are deleted. Do not use merge mode until it returns PASS.
- PR #296 is docs-only, current-main-based. W2 branch audit: active #292 and #296; PR #291 branch merged/deleted; no W2 branches listed for deletion. Issue #94 owner-data gate still blocks new model training/backtest; preserve all local data and paper-only settings.


## Final Worker 2 stop checkpoint — cleanup handoffs resolved (23 December 2026)

- PR #295 current synced head: `e7724de64dc74071d7cd896a8b5ae6f1f2382c2c`. H-W2-to-W1-001/002/003 are resolved at source level. The cleanup helper uses remote `--force-with-lease` tied to the observed old SHA and local `git update-ref -d` tied to the expected old OID; the automatic merged-branch pass carries the observed ancestry-check SHA through.
- The new bare-repository fixture injects a remote ref update immediately before the lease delete and a local ref move immediately before the expected-OID delete; it asserts both new tips survive and both rejections are logged. It also tests the merged local/unmerged same-name remote case. `tests/test_cleanup_branches.py` wraps the fixture for pytest.
- Worker 2 APPROVED PR #295 exact head (review `6461448287`). This is source/test review only; no script syntax or full test suite has run in this connector session. Current owner VMware validation is mandatory.
- PR #293 exact synced head `129f1fe3b5d9ead5d77073b14ec2190ec3f5ab72` remains Worker 2 APPROVED (review `6461361550`), source/test blobs identical to owner-tested ancestor. PR #294 exact synced head `6715864bf74ab885b9180e4eb8907d58bdace24f` remains Worker 2 APPROVED (review `6461362285`), source/test blobs identical to owner-tested ancestor. Both need fresh exact-head full VMware suites.
- PR #297 exact synced head `e439fd5e1ce5b3f9331651537888b3e610dab40c` is Worker 2 APPROVED (review `6461362864`), documentation-only.
- All PR branches #293–#295 and #297 are now current-main descendants at `3a4c75ccb12568b37f3ff0d34d863af2fc99674f`. W2 PR #296 is documentation-only/current-main-based.
- **Human stop reason:** run the combined no-merge owner VMware command in `docs/coordination/W2.md`. It syntax-checks `run_tests.sh`, `vm_test.sh`, `cleanup_branches.sh`, then runs exact current tips for `w1/vm-test-runner`, `w1/durable-exchange-state-hardening` and `w1/spot-accumulation-execution`. In `--no-merge` mode the cleanup script is invoked with `--dry-run`; it will not delete branches. Do not use merge mode until the whole command returns PASS.
- Sandbox clone attempt previously failed because the environment could not resolve `github.com`; no local sandbox run is claimed. Preserve all four owner-local untracked files and all DB/WAL/SHM/settings/model/paper-ledger state. Issue #94 data acceptance remains a blocker for training/backtests; paper-only and live disabled.


## Latest Worker 2 review checkpoint — final Worker 1 heads (23 December 2026)

- Current main: `3a4c75ccb12568b37f3ff0d34d863af2fc99674f`. All four Worker 1 PR branches #293–#295/#297 are current-main descendants.
- PR #293 latest observed head `8134d37c8ce4c7faf34ceff1d48f1f6df2e52ccd`; Worker 2 APPROVED exact head (review `6461526345`). `state.py` and `test_exchange_state.py` blobs remain unchanged from owner-tested ancestor `d977e79c8d9f6dc8da055ce751de5f32d34cebc6`. Fresh exact-head VMware suite remains required.
- PR #294 latest observed head `791756f23105c3cf685df2662aa71a5a5577458a`; Worker 2 APPROVED exact head (review `6461527286`). `trading_execution.py` and `test_spot_accumulation.py` blobs remain unchanged from owner-tested ancestor `166b1045613c0bfa969402373806b425be2ac663`. Fresh exact-head VMware suite remains required.
- PR #295 latest observed head `3eb6f182617af26b5db8a407c2bc044b5e323caf`; Worker 2 APPROVED exact head (review `6461528849`). H-W2-to-W1-001/002/003 are resolved in source: post-loop cleanup, independent local-ref scan, expected-SHA remote lease, expected-OID local delete, and a bare-repository race fixture that advances both refs between check and delete and asserts new tips survive. Owner VM syntax/fixture/full suite remain unrun.
- PR #297 latest observed head `52a18de05b6e33c40cfde223755ab61b52286f79`; Worker 2 APPROVED exact docs head (review `6461528095`). The protocol mismatch is accurately recorded; the change-history link points to #297.
- PR #296 current Worker 2 docs PR head is the latest commit from this handover update; branch remains based on current main. W2 active branches: #292 and #296; #291 is merged/deleted; `Branches to delete` remains `None`.
- **Human stop reason:** on the Ubuntu VM, switch safely to `w1/vm-test-runner`, run `bash -n` for all three scripts, then the combined `vm_test.sh --no-merge` batch for `w1/vm-test-runner`, `w1/durable-exchange-state-hardening`, and `w1/spot-accumulation-execution`. It invokes cleanup with `--dry-run`; no branch deletion or PR merge occurs. Preserve the four owner untracked files and existing databases/settings/model/paper-ledger state. Do not use merge mode until the whole batch passes.
- Issue #94 still blocks new training/backtests pending owner-local GET-only capture/model/settings/corporate-action evidence. Keep `APP_MODEL_TRAINING_ENABLED=false`, `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, credentials blank.


## Latest exact-head Worker 2 approvals — 23 December 2026

- PR #293 latest observed head `9d95cac4033158d6cd9281344f672d3c9c061edc`; Worker 2 APPROVED review `6461593234`. Source/test hashes still match owner-tested head `d977e79c8d9f6dc8da055ce751de5f32d34cebc6`.
- PR #294 latest observed head `0c6d8696aef4b57ee18cfbd115b63a06c21b9227`; Worker 2 APPROVED review `6461594040`. Source/test hashes still match owner-tested head `166b1045613c0bfa969402373806b425be2ac663`.
- PR #295 latest observed head `7b22b32c38075fe88c27f0da4b7beca3dbaeb419`; Worker 2 APPROVED review `6461594823`. Cleanup script and race fixture are unchanged at `9a36bee22a7c6d4d57d9f706c4a5e91ad57cfee1` / `74c95b48186c44623a953d26edd30cd42cb6085b`. H001/002/003 are resolved at source level, including conditional remote lease, atomic local expected-OID delete and concurrent ref-move fixture.
- PR #297 latest observed head `90f781c27d5efa1dfdd36fa6b3c53c1ca15c2730`; Worker 2 APPROVED review `6461595557`. Documentation content is unchanged and remains accurate.
- **Only remaining acceptance:** owner VMware shell syntax and full `vm_test.sh --no-merge` batch for the three branches. Do not merge until complete run returns PASS. No local VM result exists yet; sandbox clone failed on DNS resolution of `github.com`.


## Final VM command — four shell syntax checks

Run from the repository root after safely switching/fast-forwarding to `w1/vm-test-runner`:

```bash
bash -n scripts/run_tests.sh
bash -n scripts/vm_test.sh
bash -n scripts/cleanup_branches.sh
bash -n scripts/test_cleanup_branches.sh
bash scripts/vm_test.sh --no-merge \
  w1/vm-test-runner \
  w1/durable-exchange-state-hardening \
  w1/spot-accumulation-execution
```

This is validation-only; `vm_test.sh --no-merge` runs the cleanup helper with `--dry-run`. Preserve all four owner-local untracked files. Do not use merge mode until the complete run returns PASS.

## Latest owner VMware acceptance — 23 December 2026

This section supersedes all earlier pending/no-merge instructions in the dated chronology above. The owner completed the exact-head no-merge batch on Ubuntu VMware, Python 3.12.3:

- PR #295 `w1/vm-test-runner` at `799b27c5cce918f9b9c85ed46890386660c61f17`: Ruff passed; all five shell syntax checks passed; `REPO_ROOT="$PWD" pytest -q tests/test_cleanup_branches.py` reported 1 passed; direct cleanup fixture passed all seven assertions; mypy had no issues in 20 source files; pytest **626 passed, 1 skipped**, 82% coverage.
- PR #293 `w1/durable-exchange-state-hardening` at `9d95cac4033158d6cd9281344f672d3c9c061edc`: Ruff passed; mypy had no issues in 21 source files; pytest **637 passed, 1 skipped**, 82% coverage.
- PR #294 `w1/spot-accumulation-execution` at `0c6d8696aef4b57ee18cfbd115b63a06c21b9227`: Ruff passed; mypy had no issues in 20 source files; pytest **639 passed, 1 skipped**, 82% coverage.
- All three skips were the opt-in read-only Binance public integration test. The full batch ended `ALL_BRANCHES=PASS`; the post-run GitHub SHA still matched #295.
- Cleanup was dry-run only. No PR or branch was merged/deleted. The checkout stayed on `w1/vm-test-runner`; the four protected untracked owner files remained present.
- Detailed evidence: [`docs/coordination/vm_results/2026-12-23-pr295-exact-head-batch.md`](docs/coordination/vm_results/2026-12-23-pr295-exact-head-batch.md). Worker 2 approved the current #295 PR head `07bc8e4a7d3a1c776ad2133b75ee7fa6846423df` (review `6463353980`); the no-merge run tested code/test tree `799b27c5cce918f9b9c85ed46890386660c61f17`, and the live head is a docs-only descendant that must be re-tested in merge mode.

## Current dependency and next owner action

PR #296 is documentation-only and carries the formal Worker 2 approval records for money-path PRs #293 and #294. Merge PR #296 first so those files are available on `origin/main`. Then use the owner VMware helper in merge mode in dependency order #295, #293 and #294. The helper tests exact remote heads before each merge, checks the Worker 2 review files for money-path PRs, and applies the repository's branch cleanup only after the merge batch. No live trading, credentials, training, model promotion or profitability claims are authorised by these test results. Issue #94 owner-data acceptance remains open.
