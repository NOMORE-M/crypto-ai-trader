# Owner VMware exact-head batch — 23 December 2026

## Scope and result

Owner-supplied Ubuntu VMware run from `~/GitHubTraderBot`, Python 3.12.3. The run used the no-merge path and tested the exact current branch tips. Final result: **ALL_BRANCHES=PASS**.

| Branch / PR | Tested commit | Ruff | Strict mypy | Pytest | Coverage |
|---|---|---|---|---:|---:|
| `w1/vm-test-runner` / #295 | `799b27c5cce918f9b9c85ed46890386660c61f17` | Passed | No issues in 20 source files | **626 passed, 1 skipped** (42.47s) | 82% |
| `w1/durable-exchange-state-hardening` / #293 | `9d95cac4033158d6cd9281344f672d3c9c061edc` | Passed | No issues in 21 source files | **637 passed, 1 skipped** (42.80s) | 82% |
| `w1/spot-accumulation-execution` / #294 | `0c6d8696aef4b57ee18cfbd115b63a06c21b9227` | Passed | No issues in 20 source files | **639 passed, 1 skipped** (41.28s) | 82% |

Python test counts were 627, 638 and 640 collected respectively. The single skip in each suite was `tests/test_market_intelligence.py:3170`, the opt-in read-only Binance public integration test requiring `BINANCE_PUBLIC_INTEGRATION=1`. No authenticated exchange or live-trading path was enabled.

## Helper and regression checks

- Ruff import check: `ruff check --select I tests/test_cleanup_branches.py` — passed.
- Shell syntax: `bash -n` passed for `scripts/run_tests.sh`, `scripts/vm_test_git_helpers.sh`, `scripts/vm_test.sh`, `scripts/cleanup_branches.sh` and `scripts/test_cleanup_branches.sh`.
- Inherited-environment regression: `REPO_ROOT="$PWD" pytest -q tests/test_cleanup_branches.py` — **1 passed in 0.81s**.
- Direct `bash scripts/test_cleanup_branches.sh` — all seven PASS assertions: exact branch fetch from a restricted single-branch origin; non-main dry-run preserving colliding and unrelated untracked files; exclusion of symbolic `origin/HEAD`; linked-worktree branch preservation; independent local/remote same-name classification; remote expected-SHA lease rejecting a moved ref; local expected-OID deletion rejecting a moved ref.

## End state and safety

The full batch ended with `ALL_BRANCHES=PASS`. The post-run remote advertisement equalled the tested #295 commit:

- `TESTED=799b27c5cce918f9b9c85ed46890386660c61f17`
- `POST_REMOTE=799b27c5cce918f9b9c85ed46890386660c61f17`
- `EXACT_HEAD_STILL_CURRENT=PASS`

The runner's final cleanup stage was explicitly **DRY-RUN**. No PR was merged and no local or remote branch refs were deleted. The final checkout remained `w1/vm-test-runner...origin/w1/vm-test-runner`. These four owner files remained untracked and preserved:

- `.env.backup.20261212-035855`
- `.env.backup.20261212-035902`
- `resume-jun2026-nov2026.py`
- `src/crypto_trader/trading_execution.py.backup`

No database, WAL/SHM, settings, model artifact, registry or paper-ledger data was changed. No live orders, credentials or testnet were used.

## Follow-up

Worker 2 approved the exact current PR #295 head `d27f5df39822f0fd552284627b543b6423affb91` (review `6463450374`). The owner no-merge validation measured the code/test tree at `799b27c5cce918f9b9c85ed46890386660c61f17`; all newer descendant commits change only `docs/CHANGE_HISTORY.md`, and the runner, helpers, fixture and Python tests are unchanged. Merge mode must still retest the live exact head. Merge PR #296 first to publish the formal Worker 2 approval files for money-path PRs #293/#294; then run the owner helper in merge mode in dependency order for #295, #293, #294 and #297. The current #293/#294/#297 heads also have only documentation-only change-history updates and are separately approved by Worker 2; exact-head merge-mode tests remain mandatory. Do not treat this acceptance as live-trading readiness or model/strategy profitability evidence.
