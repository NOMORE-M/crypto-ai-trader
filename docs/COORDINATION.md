# Coordination

Last checked: 23 December 2026 (Sydney). Default branch: `main`.
Main head observed: `c44c13b48269227676f9e68767603987231b2b7e` (after the 23 December VMware merge-mode batch).
Worker 2 per-writer task board and assumptions are in [docs/coordination/W2.md](coordination/W2.md); review verdicts are in `docs/coordination/reviews/`. This is a repository-side documentation update; no local VMware test is claimed.

## Task board

| Task | Owner | Branch | Status |
|---|---|---|---|
| [BOTH] Initial repository inventory: README and linked docs, tracked tree, execution/data paths, branches, PRs, issues and recent commits | BOTH (Worker 1 performed initial pass; Worker 2 audit is in `docs/AUDIT_INVENTORY_2026-12-22.md`) | main | Complete; Worker 2 may amend |
| [WORKER 1] Daily mark-to-market daily-loss gate | Worker 1 | historical `fix/daily-mark-to-market-loss-20261222` | Already integrated on current main: persisted UTC-day opening-equity baseline and unrealised-loss regression tests present. Historical branch diverges and is not being reused/deleted. |
| [WORKER 1] Durable local exchange-state provider | Worker 1 | `w1/durable-exchange-state-hardening`, [PR #293](https://github.com/NOMORE-M/crypto-ai-trader/pull/293) | OPEN; current head `7efd0a5c3a96e79290014c5a868e96b02bee0c40`, mergeable after syncing `docs/COORDINATION.md` with main. Worker 2 formal review is on main from #296. The prior merge-mode exact head `05f113c9cca2d21ddc9310c37e0c01de637e652f` passed Ruff, mypy (21 files) and pytest 637 passed / 1 skipped (82%); the actual merge was blocked only by the shared-document conflict. The new exact head must be rerun.
| [WORKER 1] Spot-first accumulation / scaled-exit execution contract | Worker 1 | `w1/spot-accumulation-execution`, [PR #294](https://github.com/NOMORE-M/crypto-ai-trader/pull/294) | OPEN; current head `0b21c7876365ec34eb81bb4487457dc6d38eafb3`, mergeable after syncing `docs/COORDINATION.md` with main. Worker 2 formal review is on main from #296. The prior merge-mode exact head `8e85a8d70ef349e79e83d0407ff49bb0f3f95d3d` passed Ruff, mypy (20 files) and pytest 639 passed / 1 skipped (82%); the actual merge was blocked only by the shared-document conflict. The new exact head must be rerun. No cycle-low or profitability claim.
| [WORKER 1] Exchange adapter / Binance research and implementation | Worker 1; Worker 2 verifies official contracts | main + future task branch | Existing platform-neutral adapter, Binance Spot adapter, paper adapter and mock adapter are present. Runtime wiring and durable local-state source remain unfinished; account permissions remain unverified. |
| [WORKER 2] Model/backtest contracts, code/calculation audit and money-path reviews | Worker 2 | merged [PR #296](https://github.com/NOMORE-M/crypto-ai-trader/pull/296) | MERGED at exact tested head `fcd11c53f8c4d5459f4d929fe5d039a3bcfdbe38` (merge commit `0a59d4c4152f40d68bd9ab1f297ecb254de91605`). Model/backtest contracts and formal Worker 2 review verdict files for #293/#294 are on main. Documentation-only PR; no runtime behaviour change.
| [WORKER 2] bStocks timeline evidence | Worker 2 | `docs/bstocks-onchain-timeline-audit-20261222`, [PR #292](https://github.com/NOMORE-M/crypto-ai-trader/pull/292) | First resumed 5m candles verified at 14:30 UTC for all three reviewed pairs; production catalogue untouched. |
| [WORKER 1] Exchange adapter / strategy API contracts | Worker 1 | merged [PR #297](https://github.com/NOMORE-M/crypto-ai-trader/pull/297) | MERGED at exact tested head `f11f1f7df740a2d80f082fcbd115b63c9c061edc` (merge commit `c44c13b48269227676f9e68767603987231b2b7e`). Documentation-only; the local-state protocol mismatch remains an integration follow-up.
| [WORKER 2] Independent baseline / long-cycle accumulation strategy evaluation | Worker 2 | Future evaluation branch | Research and source paths reviewed; no new OOS/backtest metrics. Issue #94 owner data still blocks evaluation; continue only after quote/corporate-action evidence is accepted. |
| [WORKER 1] VMware test/merge/cleanup helper | Worker 1 | merged [PR #295](https://github.com/NOMORE-M/crypto-ai-trader/pull/295) | MERGED at exact tested head `a73d9e0516c8f6e3527ba7eb50a7590f79d57aed` (merge commit `03bea41c61021702449cd27ede84df39180871f6`). Exact-SHA detached-worktree runner, review gate and guarded cleanup are now available on main.
| [BOTH] README and coordination upkeep; keep main green | BOTH | Per task | Ongoing |

## Handoffs

| From | To | What | Repro |
|---|---|---|---|
| Worker 2 | Worker 1 | All three W2→W1 cleanup handoffs are resolved in PR #295 source. Exact-SHA remote leases, expected-OID local deletion, and a move-after-check regression fixture protect both remote and local refs. | Isolated bare-repository fixture asserts both newly advanced refs survive the conditional deletes. |

## Open questions for the human

- Account-level Binance Australia Spot/API permissions, permitted products, withdrawal setting and IP allow-list are not known. Do not provide credentials; confirm account eligibility manually before any future authenticated connection.
- Live trading remains disabled and is not authorised. No private account access, testnet account, keys or live order may be used.

## Pending VM test requests

Only PRs #293 and #294 remain in the Worker 1 merge batch. The owner must run the helper from the current `main` checkout, in this order:

```bash
cd ~/GitHubTraderBot
git status --short --branch
git fetch origin
git switch main
git pull --ff-only origin main
EXPECTED="$(git ls-remote origin refs/heads/main | awk 'NR == 1 {print $1}')"
ACTUAL="$(git rev-parse HEAD)"
printf 'EXPECTED=%s\\nACTUAL=%s\\n' "$EXPECTED" "$ACTUAL"
test "$ACTUAL" = "$EXPECTED" || exit 1
gh auth status
bash scripts/vm_test.sh \\
  w1/durable-exchange-state-hardening \\
  w1/spot-accumulation-execution
```

The previous merge-mode run passed all tests on #293 head `05f113c9cca2d21ddc9310c37e0c01de637e652f` (637 passed / 1 skipped) and #294 head `8e85a8d70ef349e79e83d0407ff49bb0f3f95d3d` (639 passed / 1 skipped), but GitHub refused both merges because their shared `docs/COORDINATION.md` conflicted with main. Worker 1 synced that document to the exact main blob on both branches. Current heads are #293 `7efd0a5c3a96e79290014c5a868e96b02bee0c40` and #294 `0b21c7876365ec34eb81bb4487457dc6d38eafb3`; GitHub reports both mergeable. This repair changed documentation only, but the exact new heads require a fresh full VMware run.

PR #296 is already merged, so the formal Worker 2 review files are on main and the helper review gate can pass. PR #295 is merged, so the helper exists on main. PR #297 is also merged. Leave Worker 2's separate PR #292 untouched.

The last owner merge-mode run ended `ALL_BRANCHES=FAIL` because of those two merge conflicts, not test failures. It did merge #296, #295 and #297. The checkout ended on `main...origin/main`, retaining the four owner untracked files: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py`, and `src/crypto_trader/trading_execution.py.backup`. No database, WAL/SHM, settings, registry, model artifact or paper ledger was touched. Do not clean/reset/stash owner data.

### Worker 2 VMware validation and repair checkpoint — 22 December 2026

The first exact-head run was supplied by the owner from Python 3.12.3 at `20c460636f88173c36d5c183ad6ca451eb9fd831`. Ruff: pass. Mypy: pass (20 source files). Pytest: 2 failed, 623 passed, 1 skipped in 51.13s. The optional skip was the read-only Binance integration test gated by `BINANCE_PUBLIC_INTEGRATION=1`. The two failures were isolated and corrected on the Worker 2 branch: (1) the trailing-stop regression fixture used an impossible low/high/open combination and now has a valid low; (2) missing-candle continuity was checked after horizon endpoint alignment and therefore received the wrong diagnostic reason. Continuity is now checked first. The corrected branch requires a fresh full exact-head run; no merge is authorised by the initial partial pass.

The same VMware terminal output showed four untracked local files: `.env.backup.20261212-035855`, `.env.backup.20261212-035902`, `resume-jun2026-nov2026.py` and `src/crypto_trader/trading_execution.py.backup`. Preserve them; this task made no local cleanup or changes to them. Live trading remains disabled.


### Worker 2 VMware acceptance — 22 December 2026

The owner supplied a successful full validation for source-bearing SHA `5f4087fd7b2d4168502c4652d2532b9d25d02868`: Python 3.12.3; Ruff passed; mypy passed on 20 source files; pytest 625 passed, 1 skipped, 0 failed in 56.75s; total coverage 82%. The sole skip is the optional read-only Binance public integration test. Following this pass, a documentation-only adjustment removed terminal periods from the two pending change-history metadata lines so they exactly match the hosted validator. Latest PR head: `395941863b8ba3c31598293b4ee0cefb38434f91`. Repeat exact-head acceptance before merge. GitHub Actions showed three failed jobs with zero recorded steps and no available job logs on the prior head; runner startup could not be diagnosed from the exposed job records. The owner VM suite is the acceptance evidence; do not misreport the hosted run as a test failure or pass.


### Worker 2 PR #291 merged — 22 December 2026

PR [#291](https://github.com/NOMORE-M/crypto-ai-trader/pull/291) merged at 2026-12-22 05:00:16 UTC as `7e282c29e2ad59ca761f1a00995c4bc1fe2b63c3`. The exact pre-merge head `8d91a03a7f079fa33e5616f81447cdb293cb49b8` passed owner VMware on Python 3.12.3: Ruff passed; mypy passed on 20 source files; pytest 625 passed, 1 skipped, 0 failed in 44.56s; total coverage 82%; all three exit codes were zero. The optional Binance public integration test was skipped. GitHub post-merge Python 3.11/3.12 jobs failed with no recorded steps; step fetch was empty and job-log retrieval returned 404, so the infrastructure cause is unknown. Do not describe the hosted pipeline as green or treat those zero-step jobs as failing Python assertions. The PR change-history entry was manually completed because the merge-history workflow did not update its pending fields. Main remains paper-only with live trading disabled; issue #94 data gates still block fresh training/evaluation. No local databases, WAL/SHM files, settings, model artifacts or untracked files were altered.
