# Current worker handoff — STANDBY (2 January 2027)

## Latest completed task — REPO-LAYOUT-529

- Issue [#529 — Repository-wide layout cleanup and single-owner script/test organization](https://github.com/NOMORE-M/crypto-ai-trader/issues/529) is closed/completed.
- PR [#530 — refactor: consolidate repository layout and script ownership](https://github.com/NOMORE-M/crypto-ai-trader/pull/530) was squash-merged on 2 January 2027. Merge commit: `689e708ef272d9ec7c5e573d1327f30cac2649c8`.
- Merge was pinned to the exact tested candidate head `bbbf027583190478b0ee2654c9ec0b92c9dbd2d8`; exact base `main` was `57e8bdc0df040159d30fa49108b962e9c93781a7`.
- GitHub confirms `main` is now exactly the merge commit and the source task branch `worker/repo-layout-cleanup-20270102` is absent.
- Owner VMware run: `20270102T101407Z-155716`. Exact expected/actual SHAs matched for both refs. Base `main`: Ruff, mypy (30 files), full pytest (1,266 passed / 1 skipped), shell syntax, runner and cleanup regressions PASS; only the documented legacy publisher wrapper/runbook assertion was SKIP. Candidate: Ruff, mypy (34 files), full pytest (1,395 passed / 1 skipped), shell syntax, runner, cleanup and full publisher regressions PASS. Both refs had `STAGE_FAILURE_COUNT=0` and `ALL_STAGES=PASS`; aggregate `ALL_BRANCHES=PASS`, `VM_TEST_EXIT=0`, `RESULTS_PUBLISH_EXIT=0`.
- W1 report published append-only at `vm-results` commit `b73975af8dc7d65a41feee559077e90966eb714b`, in `VM Results W1.txt`. No W2 report content was changed.
- GitHub Actions run [53278120914](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/53278120914) also passed on exact candidate head: Python 3.11 and 3.12 Ruff, strict mypy, full pytest (1,395 passed / 1 skipped each), and change-history check.
- PR classification `money-path` reflects the branch cleanup and VMware orchestration scripts touched; no product/trading behavior was changed. No independent review is being represented as completed, and this merge did not unlock the live gate.
- No application/runtime start, branch cleanup `--apply`, TOWNS evidence execution, training, calibration, capture, replay, testnet or live operation was run. Owner-local untracked files and databases/settings/credentials were left untouched.
- Final layout: importable code under `src/crypto_trader/`; CLIs under `scripts/{runtime,validation,maintenance,evidence,research}/`; all tests under `tests/`; operational guidance under `docs/runbooks/`.

## Previous completed task — SEQALERT-454-SYNTHETIC

- Research-lead release: issue #454 comment [8298922621](https://github.com/NOMORE-M/crypto-ai-trader/issues/454#issuecomment-8298922621).
- PR [#527](https://github.com/NOMORE-M/crypto-ai-trader/pull/527) was squash-merged on 2 January 2027 at `35687222e1e31d6389fee62b2b158a24062b6de5`, pinned to tested candidate `f356b05f8110d089bbd3f872436c623e1b441157`.
- Exact owner VMware run `20270102T055051Z-137560` passed on exact main and candidate with focused pytest 20 passed, full pytest 1,266 passed / 1 skipped, Ruff, strict mypy, fail-closed regression and all runner stages; zero stage failures and `ALL_BRANCHES=PASS`.
- The synthetic comparison chose no winner, fit no threshold and makes no market-performance or real-world false-alarm guarantee. Issue #454 remains open for any separately authorised future work.

## Worker status and next step

Worker 1 is STANDBY. No queued implementation task remains in this member's current state. Do not select or start another task based on historical handoff snapshots; wait for an explicit research-lead release in the Git-native control plane.

Post-merge audit note: current main head is `512f071f33e6f0ece88c7d352438d20193156e57`, one commit after the #530 merge; compare confirms merge `689e708ef272d9ec7c5e573d1327f30cac2649c8` is its ancestor and the intervening commit changes only `docs/CHANGE_HISTORY.md`. The #530 history entry's final sentence still says exact-head VMware validation is pending, although run `20270102T101407Z-155716` passed before merge. Worker did not edit the consolidated history file because current `main:AGENTS.md` §8 docs discipline prohibits worker edits to `docs/CHANGE_HISTORY.md`; route that factual correction through its designated owner/research-lead process. This is a post-merge documentation discrepancy, not a validation failure or remaining implementation task.

---

## Historical handoff archive — superseded snapshots (audit context only)

Everything below this heading is preserved as historical traceability. Older sections may contain task states, branch heads, validation results or “next task” notes that were accurate only at the time they were written. They are not the live queue and must not be acted on. The current task and current worker status are in the opening section and `STATE.json`; verify all work against current main, live issues/PRs and the research-lead-owned `ai/team` policy before proceeding.

## Previous completed task — LONGONLY-359

PR #359 was squash-merged at `118e5d1da8040a738d871269697becbf2666c73c`, pinned to tested candidate `e0ff2518725a91230ab77d4970cd70100075fd02`. Issue #345 is closed/completed. Exact owner VMware run `20270101T145746Z-85225` passed on main and candidate with zero failures; candidate full pytest 1,244 passed / 1 skipped and focused application tests 180 passed. Published worker report commit: `c9e57d4a25eee7480a6f373ca71fc03d7e5cd8a9`.


---

# Sole Implementation Worker Handoff

## Completed task: #484 — immutable Q_t trial ledger and validation firewall

**Status: DONE / PR #484 squash-merged on 1 January 2027.** The candidate branch head was `b8de3d752754804fcbec2bb94548709d8afe1f94`; the exact validation baseline was main `0088487cfcdcaee71b01c0b1089320bca5119ab3`. Owner VMware run `20270101T041808Z-44218` passed on both exact refs: `ALL_STAGES=PASS`, `STAGE_FAILURE_COUNT=0`, `ALL_BRANCHES=PASS`, and precheck PASS. The published report record was committed to `vm-results` at `aaa2297cb003a7631ba623d5e4b448bb138d543f`.

PR [#484](https://github.com/NOMORE-M/crypto-ai-trader/pull/484) was non-draft, targeted `main`, contained exactly the four intended files, and was mergeable. It was squash-merged with an expected-head guard pinned to `b8de3d752754804fcbec2bb94548709d8afe1f94`; merge commit `718e9433f548bb95ea9fdd4af86cba703e411b26`. GitHub confirms PR #484 is closed/merged, `main` is identical to the merge commit, and the remote task branch was automatically deleted.

Delivered paths: `docs/contracts/qt_trial_ledger.md`, `docs/research/20261228-w2-q-t-trial-ledger.json`, `src/crypto_trader/q_t_trial_ledger.py`, and `tests/test_q_t_trial_ledger.py`. The disposition guard admits only `COMPLETED` / `RETAINED` comparisons; ineligible dispositions remain countable and are rejected before validation state changes. No candidate comparisons, market-data evaluation, calibration/threshold fitting, validation/test holdout inspection, training, replay, testnet, or live activity occurred. Temporal and unseen-instrument test partitions remain sealed.

## Historical queue note — DOCS-327 (RETIRED / SUPERSEDED)

`DOCS-327` remains QUEUED on `docs/agents-research-lead-worker-assignments-20261223` / PR #327. It must not be started until research-lead-owned PR #523 has a final disposition and the research lead confirms which #327 requirements, if any, remain unmet. No implementation task is currently active. The worker's own identity state is marked IDLE; shared `ai/team:QUEUE.md` remains research-lead owned.

**Research-lead review requirement — implemented:** Research-lead review [#484 comment 8132044456](https://github.com/NOMORE-M/crypto-ai-trader/issues/484#issuecomment-8132044456) identified that `record_validation_comparison()` calls `_outcome_for()` but does not gate on the outcome disposition. It currently allows FAILED, NULL, REJECTED, ABANDONED, SYNTHETIC_ONLY, NOT_EVALUABLE, DUPLICATE and SUPERSEDED outcomes to enter paired validation comparison. Require COMPLETED or RETAINED for every compared trial. Add a parameterized regression for each ineligible disposition and verify rejection leaves the ledger's SEALED validation state unchanged and consumes no access. Continue counting these outcomes in summaries; do not drop them.

**Expanded ledger family — recorded:** honour research-lead comment [8135929311](https://github.com/NOMORE-M/crypto-ai-trader/issues/484#issuecomment-8135929311): preregister model-form (#479), calibration-method/natural-prevalence (#516), objective/scorecard policy (#487), sequential detector (#454), and time-of-week, quote/BBO, flow-response, structure and BTC/peer context ablations, including null/rejected/failed/synthetic-only/NOT_EVALUABLE/abandoned/superseded outcomes. Only completed/retained fully paired eligible candidates may be compared on the designated selection partition. Keep probability-calibration-fit, threshold-fit, validation-audit, temporal-test and unseen-instrument-test roles distinct. Validation comparisons consume validation as development; temporal/unseen tests remain sealed until the full finalist policy is frozen. No candidate comparisons were performed as part of this governance implementation.

**Boundaries:** pure research-governance helper, synthetic tests and docs only. Do not access market/owner data, model or calibration state; do not fit thresholds, compare candidate performance, open validation/test holdouts, train, replay, promote, testnet or trade. Preserve B=0.1 unique false physical Q episodes per complete eligible-cohort UTC day and keep empirical prediction claims NOT EVALUABLE absent admitted data.

## Completed task: #507 / PR #510 — partial LONG BUY protection recovery

**Status: DONE / merged 1 January 2027.** The exact tested PR head was `c6e16e1a95848f819ef814f7378265bed8661491`, based on main `37772ed0b24a2d8ea78f7980600ffea86f890c25`. Post-sync targeted Ruff, source mypy, all 178 `tests/test_learning_application.py` tests, diff check, shell syntax checks, fail-closed harness and publisher harness passed. The owner VMware runner tested both exact main and candidate; each emitted `ALL_STAGES=PASS`, zero failures and the aggregate was `ALL_BRANCHES=PASS`. Own W1 report publication commit: `45184fb8f458d8eb721099e4085b30ad88625823`. PR #510 was squash-merged as `0088487cfcdcaee71b01c0b1089320bca5119ab3`; GitHub confirms main at that merge commit and auto-deleted the remote feature branch. Issue #507 closed/completed in comment [8270996860](https://github.com/NOMORE-M/crypto-ai-trader/issues/507#issuecomment-8270996860).## Completed task: #495 immutable statistical-grid closeout

**Status: DONE / issue #495 closed as completed after GitHub-side artifact retention.** This remains an evidence closeout of merged PR #502. The one replay authorized by research-lead comment `8257805212` has been executed exactly once and accepted as a byte-for-byte reconstruction by research-lead comment `8260001705`. Do not run again. Correct accounting is **220 seeded report rows / 219 unique parameter configurations**: the Poisson / 20-week / 0.12-per-day / perfect-positive-overlap configuration appears twice with different row-index seeds. Preserve both raw rows and the historical hash; do not call this 220 distinct parameter configurations. The lead's reporting correction is recorded in issue comment `8260048308` (posted in this checkpoint). No source/test change, estimator/support-floor/threshold/candidate change or new simulation is authorized.

## Completed prerequisite: #519 / #514

- PR #519 was validated at exact head `95523b85006332a1325cbaa9467198d59f434176` against main `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`.
- Owner run `20261231T145255Z-19798`: dedicated Q_t labels 42 passed; exact main and candidate refs matched; both had `ALL_STAGES=PASS`, zero failures and `ALL_BRANCHES=PASS`. Worker-1 report publication commit: `601f666624e750645e5973a042f15bcac82b5bcd`.
- PR #519 squash merge: `37772ed0b24a2d8ea78f7980600ffea86f890c25`. Verified current main is exactly that commit, PR #519 merged, original source branch absent remotely, and issue #514 closed/completed.

## #495 artifact identity and scope audit

- PR #502 merged at `0bba8b8107db9040a72f430c6aa3b4093a09ef7d`; historical PR head `829927b93e2cf3df3dbc1fea608a1611ae632d17`.
- Source blob verified on current main: `8a0984d1ad0d9ce93ba7f0a61d944c1a94b17550`.
- Test blob verified on current main: `328012041a5604a495f18efc43ac17ea58d0fb64`.
- Audited PR #502's seven paths: README, coordination/history/research docs, pure standard-library simulation helper, and pytest tests. The simulation helper imports only standard-library modules; no production model, runtime, trading, execution, feature, or threshold integration is in the merged PR diff.
- Closeout packet blob: `fd757e7691d15818fa471a4cab5443fe4ce6ab5a`. Research note blob: `27d006f3b8b0d609c485127a9c217de20c53686a`.
- The packet and research note agree on seed `49520261227`, 220 scenarios × 250 replications, 2,000 primary bootstrap draws, six paired 2k/10k sensitivities, and report digest `0207614e3a69dcba441f6485018db4f13a99144cba96ebf35a30eebcde96ccb7`.
- Recorded summary: 52,885/55,000 support-evaluable; pooled descriptive coverage 95.04%; 37/220 scenario Wilson intervals have upper endpoints below 95%; adverse 20-week / 100-symbol / 0.75-shock case: 50.4% coverage (44.2–56.5%) and 48.8% false pass. These figures are preserved as reported, not represented as independently rehashed from raw JSON.
- Frozen decision: EWT/Fano PROVISIONAL; arbitrary dependence and unsupported cohorts NOT_EVALUABLE; B=0.1 unique physical Q episodes per complete eligible-cohort UTC day unchanged. No universal week floor, distribution-free guarantee, NB replacement, or market/threshold inference.

## Current status / closeout result

The raw replay archive is now attached to GitHub issue [#495](https://github.com/NOMORE-M/crypto-ai-trader/issues/495) in owner comment [8269987350](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8269987350): [crypto-ai-trader-495-replay.zMIOEg.zip](https://github.com/user-attachments/files/37067963/crypto-ai-trader-495-replay.zMIOEg.zip). Archive identity is 55,277 bytes, SHA-256 `0954c0eec335a71843f17e9e572f94c90b2477f9dd1c7cf5050b101b2b01b3ac`; raw JSON is 822,245 bytes, SHA-256 `0207614e3a69dcba441f6485018db4f13a99144cba96ebf35a30eebcde96ccb7`. Independent inspection is recorded in [comment 8260292796](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8260292796). Research lead accepted the simulation evidence and interpretation in [comment 8261272194](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8261272194). Issue #495 was closed as completed on 1 Jan 2027; the closure record is [comment 8270006390](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8270006390).

The frozen statistical interpretation is unchanged: 220 seeded rows / 219 unique parameter configurations; 95.04% pooled coverage is descriptive only; all 37 under-covered rows and the adverse clustering case are retained; EWT/Fano remains PROVISIONAL; arbitrary dependence and unsupported cohorts remain NOT_EVALUABLE; B=0.1/day unchanged. Exactly one authorized replay was performed. No further simulation, source/test change, or threshold change is authorized.

## Queue and safety

- #495 is DONE / CLOSED after GitHub artifact retention.
- #507 / PR #510 is DONE / merged as `0088487cfcdcaee71b01c0b1089320bca5119ab3`; issue #507 is CLOSED / COMPLETED. Exact-head main/candidate VMware validation passed all stages; report publication commit `45184fb8f458d8eb721099e4085b30ad88625823`.
- #484 / PR #484 is DONE / squash-merged as `718e9433f548bb95ea9fdd4af86cba703e411b26`; exact-head owner VMware validation passed on candidate `b8de3d752754804fcbec2bb94548709d8afe1f94` and baseline `0088487cfcdcaee71b01c0b1089320bca5119ab3`. All stages passed with zero failures, the report was published, main was verified at the merge commit, and the remote task branch was auto-deleted. #327 remains queued behind the #523 final-disposition / research-lead confirmation gate.
- Preserve all 37 under-covered scenarios and the adverse cluster case. Do not tune the estimator, alter support floors, relax B=0.1/day, or treat pooled coverage as a guarantee.
- No market data, owner data/runtime, model training, calibration fitting, threshold/candidate selection, promotion, testnet or live activity.


## 2027-01-01 static-design and artifact-recovery checkpoint

The immutable source was re-read from main and still has blob `8a0984d1ad0d9ce93ba7f0a61d944c1a94b17550`. Its deterministic grid constructor reconciles to 220 entries:
- Poisson base: 6 week counts × 5 rates = 30.
- Gamma-Poisson: 6 weeks × 2 rates × 4 Fano values × 2 multipliers (gamma/lognormal) = 96.
- Negative-binomial: 6 weeks × 2 rates × 4 Fano values = 48.
- Burst/Markov and base symbol-cluster: 12 each.
- Balanced/extreme Poisson weekly allocations: 12.
- Four 28-cell overlap modes and six 20-week symbol/shared-shock variants: 10.
Total: 220. This composition matches the note's per-week grouping and five DGP families; the implementation uses `seed + 10,000 × scenario_index` for grid rows.

The six predeclared draw sensitivities are Poisson, Gamma-Poisson, negative-binomial, burst/Markov, symbol-cluster and extreme-week allocation. Each 2,000/10,000 pair uses the same outer seed within its pair, as required for a paired Monte Carlo-stability comparison. The static code confirms design/seed wiring only; it does not independently validate generated metrics or any of the 37 scenario-level undercoverage intervals.

Recovery search was extended to the connected file library. No title match for a 495 full-grid JSON surfaced. The late-December library listing (JSON/TXT/CSV) returned 12 files; the largest was 339,198 bytes, not the expected 822,245-byte original. The two archived VM captures do not contain the full-grid marker, digest or raw scenario output. The source/test identity and aggregate note remain consistent, but the original report is still unavailable.

**At this checkpoint time:** #495 OPEN / NOT ACCEPTED; replay had not yet been authorized. This status was superseded by research-lead comment 8257805212 and the one completed replay documented below. EWT/Fano PROVISIONAL, arbitrary dependence/unsupported cohorts NOT_EVALUABLE, B=0.1/day unchanged.


## Controlled replay authorization — superseded by completed run

Research lead decision: [issue comment 8257805212](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8257805212) authorizes exactly one reproduction. Use the existing clean detached checkout `$HOME/GitHubTraderBot-w1-487` at current main (the last owner-confirmed state was detached at `37772ed0b24a2d8ea78f7980600ffea86f890c25`). Before execution, fetch origin/main and require HEAD equals origin/main, clean worktree, exact source/test blobs, and imported Python module path resolves to the checked-out source. The invocation must be exactly:

```bash
python -m crypto_trader.false_alert_bound_stress --full-grid --replications 250 --bootstrap-draws 2000 --seed 49520261227 --draw-sensitivity
```

Redirect stdout directly to a raw `.json` file and stderr to a separate log. Do not pipe or post-process stdout. Save Python version, main SHA, source/test blob IDs, exit code, byte count and SHA-256. Validate 220 report rows × 250 replications, 55,000 total, all six paired sensitivity records, 37 under-covered Wilson intervals and the adverse symbol/cohort case. Compare to 822,245 bytes and SHA-256 `0207614e3a69dcba441f6485018db4f13a99144cba96ebf35a30eebcde96ccb7`. The one-run contract prohibits retry, tuning or code changes on mismatch. Keep the raw file for attachment and research-lead review.


## Controlled replay result — 1 Jan 2027 (one run consumed)

Research-lead authorization: issue comment [8257805212](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8257805212). Owner terminal evidence was supplied in chat.

| Check | Result |
|---|---|
| Precheck | PASS; clean detached checkout, HEAD = origin/main |
| Main SHA | `37772ed0b24a2d8ea78f7980600ffea86f890c25` |
| Source / test blobs | `8a0984d1ad0d9ce93ba7f0a61d944c1a94b17550` / `328012041a5604a495f18efc43ac17ea58d0fb64` |
| Python | 3.12.3 |
| CLI exit | 0 |
| Raw output bytes | 822,245 — exact historical match |
| Raw output SHA-256 | `0207614e3a69dcba441f6485018db4f13a99144cba96ebf35a30eebcde96ccb7` — exact historical match |
| Report rows / outer reps | 220 / 55,000 |
| Support | 52,885 evaluable; 2,115 NOT_EVALUABLE |
| Coverage | 50,262 covered; pooled descriptive 95.04%; 37/220 under-covered; 68 lower endpoint >=95%; 115 intervals overlap 95%; range 50.4%–100% |
| Undercoverage family counts | 13 Gamma-Poisson; 5 negative-binomial; 6 burst/Markov; 13 symbol-cluster |
| Six 2k/10k pairs | all six present; EWT metric parity at six-decimal precision |
| Adverse case | 20 weeks, 100 symbols, shared shock 0.75: 50.4% coverage (44.24%–56.54%), 48.8% false pass, zero support exclusions |

**Structure accounting, resolved by research lead:** there are 220 seeded report rows / 219 unique parameter configurations. The base Poisson grid and `required_cell_overlap_scenarios()` both emit Poisson / 20 weeks / 0.12 per day / perfect-positive overlap; the index-derived seed differs, so preserve both seeded rows. This is a disclosure, not a replay failure. The byte-for-byte hash match and all other reported checks stand. Do not deduplicate either row or alter the historical JSON.

One authorized run consumed. **No retry, no code/test edit, no parameter change, and no second replay.** Owner preserved:
- raw JSON: `/home/b/crypto-ai-trader-495-replay.zMIOEg/full-grid.stdout.json`
- stderr: `/home/b/crypto-ai-trader-495-replay.zMIOEg/full-grid.stderr.log`
- validator report: `/home/b/crypto-ai-trader-495-replay.zMIOEg/validation.txt`
- metadata: `/home/b/crypto-ai-trader-495-replay.zMIOEg/metadata.txt`

The raw JSON has not yet been attached to the issue/chat for independent byte-level inspection. Research lead disposition is required on the 219-vs-220 unique-config finding. #495 remains OPEN / NOT ACCEPTED. Frozen decision remains EWT/Fano PROVISIONAL, arbitrary dependence / unsupported cohorts NOT_EVALUABLE, B=0.1/day unchanged.


## Research-lead disposition and remaining artifact gate — 1 Jan 2027

Research lead [accepted the one-run reconstruction](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8260001705). Required wording: **220 seeded report rows / 219 unique parameter configurations**; one Poisson / 20-week / 0.12/day / perfect-positive-overlap configuration occurs twice under different row-index seeds. Retain both raw rows. The pooled 95.04% is descriptive over report rows only, not a 220-unique-configuration average and not a robust-coverage guarantee.

The reporting correction is recorded in [issue comment 8260048308](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8260048308), and the supplied archive has now been independently inspected; results are in [comment 8260292796](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8260292796). The archive was uploaded to this ChatGPT conversation, not directly to GitHub. Its raw JSON is 822,245 bytes with SHA-256 `0207614e3a69dcba441f6485018db4f13a99144cba96ebf35a30eebcde96ccb7`; archive SHA-256 is `0954c0eec335a71843f17e9e572f94c90b2477f9dd1c7cf5050b101b2b01b3ac`. Independent parse confirms 220 report rows × 250 reps = 55,000, 219 unique parameter configurations / 220 distinct row seeds, 52,885 evaluable, 2,115 NOT_EVALUABLE, 50,262 covered, all 37 under-covered rows, and six paired sensitivity sets with EWT metrics matching at six decimals. Metadata's full current-main SHA is `37772ed0b24a2d8ea78f7980600ffea86f890c25`; GitHub resolves it and the source/test blobs at that commit match the frozen pins. The prior checkpoint SHA was missing one zero; the metadata SHA is correct. Remaining action: attach this same archive to GitHub issue #495 using the GitHub UI or supply a durable accessible artifact URL. It is not added to `vm-results`, whose root is restricted to two worker report files. Until GitHub-side artifact retention is complete, #495 stays OPEN / NOT ACCEPTED. #510 remains PARKED; no queue advance or further replay is authorized. EWT/Fano PROVISIONAL; arbitrary dependence / unsupported cohorts NOT_EVALUABLE; B=0.1/day unchanged.


## Research-lead final retention gate — 1 Jan 2027

[Research lead final retention decision 8261272194](https://github.com/NOMORE-M/crypto-ai-trader/issues/495#issuecomment-8261272194): simulation evidence and statistical interpretation are ACCEPTED; #495 remains OPEN only because the raw bundle is not durably attached or linked from GitHub. The conversation-uploaded ZIP was independently inspected and verified (raw JSON exact historical size/SHA, exact main/source/test pins, 220 seeded rows / 219 unique configurations, all 37 under-covered rows, six paired sensitivities, adverse clustering case). The one remaining action is to attach the same ZIP to GitHub issue #495 using its attachment UI or provide a durable accessible artifact URL. Do not put it on vm-results or create an unrelated branch/PR. Once the attachment/link is visible on the issue, close #495 as completed and update worker-1 handoff and the team queue; no further research-lead approval is required. #510 remains PARKED and is not released.

The duplicate chat upload was rechecked in the current runtime: ZIP size 55,277 bytes; SHA-256 `0954c0eec335a71843f17e9e572f94c90b2477f9dd1c7cf5050b101b2b01b3ac`, identical to the archive previously independently inspected. It remains a ChatGPT conversation attachment, not a GitHub issue attachment.

## Completion record — 1 Jan 2027

The owner attached the exact four-file ZIP to issue #495, satisfying the final retention gate. #495 is CLOSED / COMPLETED. Per the research lead's direction, this worker handoff and `ai/team:QUEUE.md` were updated. #510 remains PARKED pending separate explicit research-lead release; it was not started by this closeout. #484 remains queued behind the #507/#510 dependency path. No simulation was rerun.


## Latest completion checkpoint — TRIAL-484 / PR #484 — 1 Jan 2027

Owner VMware validation and published evidence are recorded above. GitHub merge commit: `718e9433f548bb95ea9fdd4af86cba703e411b26`. Post-merge comparison confirms `main` identical to this commit; PR #484 is closed/merged; the candidate branch is absent remotely. This closes TRIAL-484. No update was made to shared `ai/team:QUEUE.md`.

Next queued item remains DOCS-327 / PR #327. Activation requires PR #523 final disposition and research-lead confirmation of residual #327 scope. Until that gate is recorded, worker status is IDLE with no active task. All paper/synthetic and data/holdout/live safety restrictions remain unchanged.


## Completed checkpoint — SCORECARD-487-STAGE2 / PR #524 — 1 Jan 2027

**Disposition: DONE.**

- PR: [#524](https://github.com/NOMORE-M/crypto-ai-trader/pull/524), squash-merged at `63bc07f8d3bc6bfc751b187ee77241b8a910c852`, pinned to tested candidate head `f2e3cb9c82f7b57856c5bdf53e19d4894aadb4e8`.
- Baseline main tested: `718e9433f548bb95ea9fdd4af86cba703e411b26`.
- Owner exact-head VMware run: `20270101T052922Z-60801` (2027-01-01 05:29:22 UTC); command path: `bash scripts/vm_test.sh --no-merge main worker/qt-scorecard-ledger-stage2`, wrapped with branch pin checks, shell syntax checks, regression harnesses and report publication.
- Owner output: `SHELL_CHECK_STATUS=PASS`, `VM_TEST_EXIT=0`, `RESULTS_PUBLISH_EXIT=0`, `STAGE_FAILURE_COUNT=0`, `ALL_STAGES=PASS`, exact PASS lines for main and candidate, `ALL_BRANCHES=PASS`; fail-closed runner harness and publisher regression harness both PASS. Full exact terminal evidence is preserved in [PR comment 8273991585](https://github.com/NOMORE-M/crypto-ai-trader/pull/524#issuecomment-8273991585).
- W1 report publication commit: `7904d11190f0b54935bcaf3f9244691f3c1f7b9a`. Report caveat: its latest run record contains the main baseline block but omits the candidate `worker/*` block due to the existing shared publisher allowlist. This is explicitly recorded in PR #524; the exact candidate PASS is retained from the owner's terminal output. Shared publisher code was not modified.
- Post-merge verification: main points to `63bc07f8d3bc6bfc751b187ee77241b8a910c852`; PR #524 is CLOSED / MERGED; remote source branch `worker/qt-scorecard-ledger-stage2` is absent; issue #487 is CLOSED / COMPLETED.
- Bugs/findings: no product defect discovered in the closeout. A copied refresh command used stale expected SHA `de228418...`; precheck correctly stopped before test execution. Updating only the expected pin to exact head `f2e3cb9...` resolved it. The publisher branch namespace omission remains a reporting limitation, not a test failure.
- Handoffs: no new cross-worker code handoff. Research-lead sequencing direction remains [comment 8273163658](https://github.com/NOMORE-M/crypto-ai-trader/issues/487#issuecomment-8273163658).
- Research/results: no out-of-sample or market results produced; synthetic-only interface/contract/test integration. #347 remains empty; temporal and unseen-instrument holdouts remain sealed.
- Cleanup C1-C10/D1: no project-wide cleanup task was included or claimed. Source branch auto-deleted by GitHub after merge. The worker's identity branch remains.
- Live readiness: no live path, exchange, runtime or training integration was changed or enabled.
- Remaining risk: the published W1 report does not include the candidate branch summary because the shared publisher's branch allowlist excludes `worker/*`; the exact current-head terminal evidence remains in PR comment 8273991585.
- README/code disagreement: none identified; README was not changed.
- Merge permission rejection: none.
- Branch audit: `worker/qt-scorecard-ledger-stage2` — merged and remotely deleted. `ai/member/worker-1` — retained as worker state/handoff branch.
- Owner command: `bash scripts/vm_test.sh --no-merge main worker/qt-scorecard-ledger-stage2`.

**Next assignment:** none active. Worker-1 is IDLE pending research-lead backlog closeout; do not activate a successor. #523 remains research-lead-owned and blocked; #335 and #359 remain deferred.


## Active task — VM-RESULTS-WORKER-BRANCH / issue #525 — 1 Jan 2027

Research lead released #525 as the sole worker-1 implementation task in comment [8274228776](https://github.com/NOMORE-M/crypto-ai-trader/issues/525#issuecomment-8274228776). Main was verified at `63bc07f8d3bc6bfc751b187ee77241b8a910c852`; task branch `worker/vm-results-worker-branch-reporting` was created from that exact SHA.

Scope: add explicit `worker/*` to `scripts/publish_vm_results.sh` while preserving `main|w1/*|w2/*|RUN_NOT_STARTED`; extend `scripts/test_publish_vm_results.sh` for passing/failing worker records, exact SHA/stage retention and unknown-namespace exclusion; add one <=10-line change record. Preserve append-only W1-only publication, W2 byte identity, report-only two-file tree, bounded retry, redaction, independent exit codes. No workflows, shared queue, historical report rewrites, #523 takeover, #335/#359 activation, product/market/training/holdout/live work.

The current source allowlist excludes `worker/*`; the harness covers only legacy `w1/*` and `w2/*`. Acceptance requires a failing regression before the publisher fix, then shell syntax/harness and changed-path checks, exact-head owner VMware validation and a pinned merge. This assistant session has no repository checkout shell, so the required local `tools/ai-team.sh whoami` resolver and local test reproduction are not executable here; control-plane role/task and refs were refreshed directly from the live GitHub branches. Do not claim tests passed until run output exists.


**#525 test-first checkpoint:** branch head `6aa2fb1038a610f40ebebfe9bf21508a9766a947` is two commits ahead of exact base and changes only `scripts/test_publish_vm_results.sh`. The new synthetic worker passing/failing, exact SHA/stage and unknown-namespace assertions are in place; publisher source is unchanged. Owner must run `bash scripts/test_publish_vm_results.sh` from a detached worktree of this exact branch to demonstrate the expected missing-worker record before the publisher allowlist change. No test output has been run/observed yet.

**#525 baseline reproduction / implementation checkpoint:** Owner ran the new regression harness against test-only head `6aa2fb1038a610f40ebebfe9bf21508a9766a947`; expected failure was confirmed: missing `BRANCH=worker/sample-task`, exit 1. This proves the original publisher omission. Fix now explicitly allows `worker/*`, preserving legacy prefixes and unknown-namespace filtering. PR #526 is open as DRAFT. Current exact head `4450bbd616103a7019ba9a20c9f71b403f42c8a4`, base main `63bc07f8d3bc6bfc751b187ee77241b8a910c852`, three intended paths only. Post-fix `bash -n` and the synthetic publisher regression harness remain NOT RUN; owner was given a bounded detached-worktree command. VMware validation not run.



## #525 exact-head validation complete — 1 Jan 2027

Owner completed focused and exact-head VMware validation for [PR #526](https://github.com/NOMORE-M/crypto-ai-trader/pull/526):

- Candidate head: `d513b49ff037f730eaebb1f050ff022d96741528`; exact base main: `63bc07f8d3bc6bfc751b187ee77241b8a910c852`.
- Pre-fix focused regression on `6aa2fb1038a610f40ebebfe9bf21508a9766a947` failed as expected (missing `BRANCH=worker/sample-task`); post-fix `bash -n` and `bash scripts/test_publish_vm_results.sh` passed.
- Owner no-merge run `20270101T062537Z-69696`: exact main and candidate refs matched expected/actual SHA. Both full suites reported 1,242 passed, 1 skipped; Ruff, mypy, all independent runner stages, fail-closed harness and publisher harness passed; `STAGE_FAILURE_COUNT=0`, `ALL_STAGES=PASS`, `ALL_BRANCHES=PASS`.
- Independent status: `VM_TEST_EXIT=0`; `RESULTS_PUBLISH_EXIT=0`. W1 report published at [vm-results commit efbd20fd70477e16fcca433c3797f8fb2c0a65d6](https://github.com/NOMORE-M/crypto-ai-trader/commit/efbd20fd70477e16fcca433c3797f8fb2c0a65d6), with the worker block's exact expected/actual SHA and all PASS stages.
- Report tree remains exactly `VM Results W1.txt` and `VM Results W2.txt`; W2 blob is unchanged (`f737b4c5568e1c729df7d34eeaaf51411aca4f74`), and only W1 was appended.
- Candidate diff remains limited to publisher, its synthetic harness and one 9-line change record. PR #526 remains open/draft until ready/merge pinned to the exact tested head.

Safety exclusions unchanged: no product/runtime/trading changes, no market data, holdout access, training, calibration, promotion, testnet or live activity. #523 remains research-lead-owned/blocked; #335 and #359 remain deferred. No successor task activated pending research-lead backlog closeout.


## Final disposition — VM-RESULTS-WORKER-BRANCH / issue #525 — 1 Jan 2027

**DONE.**

- PR [#526](https://github.com/NOMORE-M/crypto-ai-trader/pull/526) squash-merged pinned to tested candidate head `d513b49ff037f730eaebb1f050ff022d96741528`.
- Merge commit: `d3f1f2869b6745b0e03d58169a2dca7a586b49f8). Verified remote `main` HEAD equals this commit; PR #526 is CLOSED / MERGED; source branch `worker/vm-results-worker-branch-reporting` is absent remotely; issue #525 is CLOSED / COMPLETED.
- Exact owner VMware run `20270101T062537Z-69696` tested main `63bc07f8d3bc6bfc751b187ee77241b8a910c852` and candidate `d513b49ff037f730eaebb1f050ff022d96741528`. Both emitted matching EXPECTED/ACTUAL SHAs, `STAGE_FAILURE_COUNT=0`, `ALL_STAGES=PASS`; aggregate `ALL_BRANCHES=PASS`. Full pytest: 1,242 passed / 1 skipped on each ref.
- Independent status: `VM_TEST_EXIT=0`; `RESULTS_PUBLISH_EXIT=0`. Published report commit [efbd20fd70477e16fcca433c3797f8fb2c0a65d6](https://github.com/NOMORE-M/crypto-ai-trader/commit/efbd20fd70477e16fcca433c3797f8fb2c0a65d6) contains the exact worker record; W1 alone was appended, W2 blob remained unchanged, and the report tree contains exactly two files.
- Pre-fix regression was reproduced (missing worker record); post-fix publisher harness and shell syntax passed. The synthetic harness covers passing/failing worker blocks, exact SHAs/stages, unapproved namespace filtering, publication push failure and bounded race retry.
- Diff remained exactly three paths: publisher, its regression harness, and one 9-line change record. No unrelated paths, workflows, product/runtime or trading changes.
- Research/results: no market or out-of-sample results produced. No market data, training, calibration, holdout access, promotion, testnet or live activity.
- Handoffs: issue #525 and PR #526 record the exact-head run and merge; no cross-worker handoff required.
- Cleanup: source branch auto-deleted by GitHub. No unrelated branches/worktrees deleted; VM branch cleanup ran in dry-run mode.
- Remaining limitations: none within #525 scope. #523 remains research-lead-owned and blocked; #335 and #359 remain deferred.
- Worker-1 status: STANDBY. No successor task activated; wait for research-lead backlog disposition. Shared `ai/team:QUEUE.md` was not modified.


## Control-plane closeout observation — 2 Jan 2027

A fresh GitHub ref check now finds no remote branch named `ai/member/worker-2` (direct ref lookup returns 404; branch search returns no match). The retirement archive remains present at `ai/team:archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md` and records the retired identity's last observed head `0683dc1adfe96d93acb36bafb64b5dd329b70ae3`. A separate branch search confirms `ai/member/worker-1` remains and the legacy task branch `w2/long-only-order-builder-20261225` remains; no `w2/*` task branch was removed in this check. The earlier queue statement that the worker-2 identity ref still exists is therefore stale and should be reconciled by the research lead in `ai/team:QUEUE.md`.

Worker-1 remains STANDBY with no task released. PR #523 remains research-lead-owned, OPEN and NOT MERGE-READY (head `f2c3018e6ecc5f99f05c1c2c80523ddb979d5f4c`, GitHub `mergeable=false`). No work was taken on #523, #335 or #359; no successor task or roadmap phase was activated.


## SEQALERT-454-SYNTHETIC pickup — 2 January 2027

Issue #454 research-lead release comment 8298922621 authorizes the next sole-worker task. Created `worker/seq-alert-persistence-synthetic-20270102` from exact current main `aff95a108ad910ef51e442644c6e594ff05356c7`; task branch currently at that base before implementation. Scope: deterministic synthetic-only two-policy falsification; task-scoped script/tests/research note only. No CUSUM/e-process, policy selection, threshold/calibration fitting, market or owner data, replay, training, validation/test, production path, promotion, testnet/live or workflow edits. The Git-native state/queue and release were read directly; the prescribed local `tools/ai-team.sh whoami` command cannot be executed here because no repository checkout shell is available. No tests or VMware run have been performed at pickup.


## SEQALERT-454-SYNTHETIC implementation checkpoint — 2 January 2027

Draft PR #527 opened on `worker/seq-alert-persistence-synthetic-20270102`, exact head `d99917e423cd180ab27d03109b5a115c0f64158c`, base main `aff95a108ad910ef51e442644c6e594ff05356c7`, 10 ahead / 0 behind. Scope is exactly three paths: `scripts/seq_alert_persistence_synthetic.py`, `tests/test_seq_alert_persistence_synthetic.py`, and a 10-line task note in `docs/changes/`. The harness compares only single-bar first crossing and two-of-three completed-eligible-bar persistence; uses a fixed 0.80 synthetic fixture cutoff only (not an operational threshold); preserves 28-cell family deduplication and B=0.1/day as NOT_EVALUABLE synthetic-only; includes all released adversarial scenarios. A code review fixed full event-denominator accounting and bounds all functions below 150 lines. Tests/Ruff/mypy/full pytest/VMware have NOT RUN in the owner checkout; owner command required. Local identity resolver cannot run in this assistant session; branch/state cross-checked via GitHub refs. No CUSUM/e-process, market/owner data, fit/selection, production/live changes.


## SEQALERT-454-SYNTHETIC static review checkpoint — 2 January 2027

PR #527 remains DRAFT at exact current head `d0b0be4e67f0cf3ddf6a8b0065d94df662fa8853`, 14 ahead / 0 behind pinned base `aff95a108ad910ef51e442644c6e594ff05356c7`, with only the three authorized synthetic script/test/change-note paths. Static checks of retrieved source show all functions <=125 lines and no source/test line >88 characters. Code-review fixes: full early-event denominator is retained when support is missing and recall becomes NOT_EVALUABLE; persistence triggers at actual second qualifying bar; one-bar miss metric counts only exactly one qualifying score in the frozen primary cell. No runtime tests or Ruff/mypy/VMware have run. Owner exact-head validation is required before marking ready or merge.


## SEQALERT-454-SYNTHETIC — current owner handoff (2 January 2027)

- PR: #527 (DRAFT / OPEN / mergeable), branch `worker/seq-alert-persistence-synthetic-20270102`, exact head `1abaf2ce0ce448db0eb14f4213840b371feb7c98`, base `aff95a108ad910ef51e442644c6e594ff05356c7`; 33 ahead / 0 behind; exactly four task paths.
- Final released stopping rule: two of the latest three consecutive eligible completed five-minute bars, trigger on third bar at its actual availability. H,L,H and H,H,L trigger; H,L,L does not.
- Frozen inventory: 14 deterministic scenarios over 21 complete UTC days; 28 H/tau views deduplicated to one physical q_episode_id alert. Daily false counts retained including zero days. Budget B=0.1 unchanged; point rate withheld when no-event support is NOT_EVALUABLE; formal budget disposition always NOT_EVALUABLE_SYNTHETIC_ONLY.
- Static review: no source/test line >88 characters, no function >150 lines. No CUSUM/e-process, policy winner, threshold/calibration fitting, market/owner data, or production/live changes.
- **Pending owner validation:** focused pytest, changed-path Ruff, strict mypy, full pytest and exact-head VMware no-merge run. No such commands have been executed yet in the owner checkout. Keep PR draft and do not merge until exact tested head passes required gates.


## SEQALERT-454-SYNTHETIC owner-validation head — 2 January 2027

Current exact head is `7f4ab236b02fc5af9946fa3379441bebac2f5b2d` after the test file was changed to load the standalone synthetic script by repository path via importlib. PR #527 is still DRAFT / OPEN / mergeable, 34 commits ahead / zero behind pinned main `aff95a108ad910ef51e442644c6e594ff05356c7`, with exactly four task paths. Owner-side focused tests, Ruff, strict mypy (explicitly include both the script and test files), full pytest and VMware no-merge validation have NOT RUN; no pass is claimed. Maintain the paper/synthetic boundary and do not merge until this exact head passes.


## SEQALERT-454-SYNTHETIC owner rerun checkpoint — 2 January 2027

Previous owner run at prior branch head: focused tests 19 passed / 1 failed (missing daily false count output); Ruff B905 on two `zip` calls plus I001 in test imports; strict mypy rejected runtime-loaded SyntheticScenario used as a static type. Fixed on branch. Current exact PR head: `80903e38cb5b733a19ad8c9941b0c8f1fa100908`. Both zip calls now use strict=True; test uses Any for runtime-loaded scenario and dynamic constructor; report includes per-day false episode counts across all 21 days; tests assert false point rate is withheld when any no-event episode is NOT_EVALUABLE. The synthetic report ran successfully on prior version (14 scenarios / 28 H/tau cells), but the fixed head has not yet been rerun locally. Next: fast-forward local task branch from old local head `7f4ab236b02fc5af9946fa3379441bebac2f5b2d`, rerun Ruff, strict mypy on both files, focused tests, report, then full repo runner and exact-head VMware --no-merge. Keep PR draft.


## SEQALERT-454-SYNTHETIC — owner VM failure and corrected head (2 January 2027)

- Owner run `20270102T051321Z-123769` used main `aff95a108ad910ef51e442644c6e594ff05356c7` and candidate `7f4ab236b02fc5af9946fa3379441bebac2f5b2d`. Main passed; candidate failed repository Ruff (two B905 `zip` calls and one I001 import ordering) and full pytest (1,265 passed, 1 failed, 1 skipped). The failing weekly no-event test found the absent `false_unique_physical_episodes_by_utc_day` series. The wrapper reported `PIN_VERIFICATION=FAIL`; no acceptance is claimed.
- Fix commits: `90afe31a2726370daa93ba76370d00db5a08a9a5` adds all-day daily false-episode counts and `zip(strict=True)`; `80903e38cb5b733a19ad8c9941b0c8f1fa100908` sorts imports, corrects dynamically loaded test typing and extends NOT_EVALUABLE assertions. `f356b05f8110d089bbd3f872436c623e1b441157` is documentation-only whitespace.
- Current PR #527 head: `f356b05f8110d089bbd3f872436c623e1b441157`; base main remains `aff95a108ad910ef51e442644c6e594ff05356c7`. The new head has not been validated. Next step is exact-head changed-path Ruff, strict mypy, focused tests/report and owner VMware `--no-merge` run; keep draft and do not merge until required exact-head gates pass.


## SEQALERT-454-SYNTHETIC — DONE / post-merge handoff (2 January 2027)

- PR #527 squash-merged, pinned to tested head `f356b05f8110d089bbd3f872436c623e1b441157`; merge commit `35687222e1e31d6389fee62b2b158a24062b6de5`. GitHub reports PR CLOSED / MERGED, `main` points to the merge commit, and the source branch is deleted.
- Exact owner VMware run: `20270102T055051Z-137560`; base `aff95a108ad910ef51e442644c6e594ff05356c7`; candidate `f356b05f8110d089bbd3f872436c623e1b441157`. Candidate focused Ruff, strict mypy, focused pytest (20 passed), deterministic synthetic-report checks and all owner VMware stages passed. Full pytest: 1,266 passed / 1 skipped (opt-in read-only Binance integration); repository Ruff, strict mypy, fail-closed regression, quote-pilot checks all PASS. `STAGE_FAILURE_COUNT=0`, `ALL_STAGES=PASS`, `ALL_BRANCHES=PASS`, `PIN_VERIFICATION=PASS`, `VM_TEST_EXIT=0`, `RESULTS_PUBLISH_EXIT=0`.
- W1 report append commit: `a040e801ad755d0e8d3aacd6f982f69725380128`; report pins exact candidate and reports `FINAL_BRANCH_RESULT=PASS`.
- Scope delivered: pure synthetic falsification of frozen single-bar first-crossing versus two-of-three persistence; 14 deterministic scenarios, 21 complete UTC days, 28 H/tau views. One physical Q-episode family alert; budget disposition remains NOT_EVALUABLE_SYNTHETIC_ONLY. No market data, policy winner, production threshold/detector or live/trading change.
- Issue #454 remains OPEN for follow-up beyond the released synthetic-only slice. #94 remains HOLD / NOT ACCEPTED, #347 has no admitted historical exact ordinary-crypto Q_t rows. The issue's named successor issues #505, #464 and #472 are currently CLOSED; no new task was automatically activated. Worker-1 is STANDBY pending research-lead queue reconciliation/release.


## REPO-LAYOUT-529 — repository structure and script/test consolidation (2 Jan 2027)

Owner explicitly activated this task after PR #528 closeout. Issue [#529](https://github.com/NOMORE-M/crypto-ai-trader/issues/529). Task branch: `worker/repo-layout-cleanup-20270102`, created from exact main `57e8bdc0df040159d30fa49108b962e9c93781a7`.

### Main initial findings
- One literal root `scripts/` directory exists, but script responsibilities are spread among root scripts, CLI entrypoints inside `src/crypto_trader/`, tests under both `scripts/` and `tests/`, and workflow YAML.
- `scripts/run_tests.sh` and `scripts/run_tests_w2_scoped.sh` are competing runners. `vm_test.sh` retains a W2 override; `owner_quality_validation.sh` is pinned to retired W1 #521.
- `src/crypto_trader/sqlite_maintenance.py` and `false_alert_bound_stress.py` contain CLIs in importable modules.
- `scripts/cleanup_branches.sh` still parses retired W1/W2 coordination paths.
- Python tests in `scripts/` are not covered by the default `pytest testpaths=[tests]` and are specially invoked from the runner.
- `quality.yml` requires a central `docs/CHANGE_HISTORY.md` entry, which conflicts with the root docs guidance. Workflow edits are prohibited by AGENTS §7, so reconcile policy/docs with the existing CI requirement without touching workflow files.

### Target boundaries
- `src/crypto_trader/`: importable application/domain libraries only.
- `scripts/validation/`: one full test runner, one exact-ref VMware orchestrator, shared Git ref helpers, report publisher.
- `scripts/maintenance/`: cleanup and SQLite maintenance CLI wrappers.
- `scripts/evidence/`: hard-locked TOWNS/reference evidence CLI and wrapper.
- `scripts/research/`: standalone synthetic/research/report tools.
- `tests/`: all Python tests and shell harnesses; no tests in scripts.
- `.github/workflows/`: orchestration only and immutable in this task.
- `docs/`: contracts, runbooks and research; no operational executables.

### Required constraints
Preserve importable APIs, legacy persisted record and SQLite schema compatibility, CLI semantics, exact SHA fail-closed VM checks, append-only vm-results (only new W1 report appends; W2 file immutable), paper-only mode, training/live-disabled controls and TOWNS hard-lock. Do not edit/delete/stage/reset any owner-local or untracked files; do not access owner DB/WAL/SHM, settings, credentials or artifacts.

### First inspection
No source changes at activation. Next actions: inspect all imports/path references and CLI/test coupling, then move tests/scripts in small behavior-preserving sets and update the single runner/docs. Exact-head VMware validation required before merge.

## REPO-LAYOUT-529 — final validation handoff (2 Jan 2027)

- Draft PR [#530](https://github.com/NOMORE-M/crypto-ai-trader/pull/530), branch `worker/repo-layout-cleanup-20270102`, base main `57e8bdc0df040159d30fa49108b962e9c93781a7`, exact candidate head `a936860b9828590148df29d1b1dc35e0ff7325f2`.
- Live compare: 126 ahead / 0 behind; 45 paths changed (+2,557 / -3,321). PR is mergeable=true but remains DRAFT.
- Canonical boundaries now: application libraries in `src/crypto_trader/`, reusable research in `src/crypto_trader/research/`, command entrypoints in `scripts/{runtime,validation,maintenance,evidence,research}/`, Python tests in `tests/`, shell harnesses in `tests/shell/`, operator docs in `docs/runbooks/`.
- One runner: `scripts/validation/run_tests.sh`; one exact-ref VM orchestrator: `scripts/validation/vm_test.sh`; one append-only publisher: `scripts/validation/publish_vm_results.sh`. No W2 scoped runner, W2 override or #521-pinned wrapper remains. VM validation no longer runs broad branch cleanup. The separate cleanup CLI defaults to dry-run and requires explicit `--apply`.
- CLI dispatch moved out of importable modules for SQLite, false-alert stress and local-app start. Legacy `main()` APIs are preserved as adapters. Research libraries moved to `crypto_trader.research`. All Python tests are pytest-discovered under `tests/`; shell regressions are under `tests/shell/`.
- Central PR-history entry exists in `docs/CHANGE_HISTORY.md`. Workflows unchanged; inspected workflow files contain no references to old runner/command paths.
- No executable test, Ruff, mypy or VMware run has been performed on this candidate from this session. Do not report PASS/GREEN or merge. Owner exact-head validation must run the complete block from `docs/coordination/VM_VALIDATION.md` with:

```bash
clear
BRANCH="worker/repo-layout-cleanup-20270102"
MAIN_SHA="$(git ls-remote origin refs/heads/main | awk '{print $1}')"
VM_COMMAND="VM_MAIN_RUNNER_OVERRIDE=scripts/validation/run_tests.sh bash scripts/validation/vm_test.sh --no-merge main $BRANCH"
LOG_FILE="$(mktemp /tmp/crypto-ai-trader-vm.XXXXXX.log)"
if VM_MAIN_RUNNER_OVERRIDE=scripts/validation/run_tests.sh bash scripts/validation/vm_test.sh --no-merge main "$BRANCH" > "$LOG_FILE" 2>&1; then
    VM_TEST_EXIT=0
else
    VM_TEST_EXIT=$?
fi
cat "$LOG_FILE"
if bash scripts/validation/publish_vm_results.sh --log "$LOG_FILE" --test-exit "$VM_TEST_EXIT" --main-sha "$MAIN_SHA" --command "$VM_COMMAND"; then
    PUBLISH_EXIT=0
else
    PUBLISH_EXIT=$?
fi
printf 'VM_TEST_EXIT=%s RESULTS_PUBLISH_EXIT=%s\\n' "$VM_TEST_EXIT" "$PUBLISH_EXIT"
```

- Acceptance requires exact EXPECTED/ACTUAL matches, both `main` and candidate `PASS:` results, `ALL_BRANCHES=PASS`, and publisher exit 0. Any failure stays recorded as failure; no merge. No application start, cleanup `--apply`, evidence run, owner data, trading or training activity is authorised by this validation.


### REPO-LAYOUT-529 — final exact-head validation instruction

- Current candidate head: `a4b643230b4c40c8ee1cf317c3584de742593212`; base main: `57e8bdc0df040159d30fa49108b962e9c93781a7`.
- PR #530: DRAFT / OPEN / mergeable, 45 files changed, 127 ahead / 0 behind, +2,559 / -3,321.
- The VMware command must be launched from the local candidate checkout `worker/repo-layout-cleanup-20270102`, not from `main`, because the validator entrypoint itself is new to the candidate. The orchestrator creates detached worktrees to test both base and candidate. It does not reset, clean, stash or overwrite the active checkout.
- Exact owner command is documented in `docs/coordination/VM_VALIDATION.md`; its core invocation is `VM_MAIN_RUNNER_OVERRIDE=scripts/validation/run_tests.sh bash scripts/validation/vm_test.sh --no-merge main worker/repo-layout-cleanup-20270102`. The separate publisher appends to W1 report only. Test and publication statuses are captured separately.
- No executable tests/Ruff/mypy/VMware result is claimed for this candidate yet. Keep PR draft until exact expected/actual SHAs match, both refs PASS, ALL_BRANCHES=PASS and publisher exit is 0.


### REPO-LAYOUT-529 — safe checkout and final exact-head checkpoint

- Final candidate head `a39d4dd08cb7000314eebcda4c79ae5a61ca351b`; main base `57e8bdc0df040159d30fa49108b962e9c93781a7`; PR #530 remains DRAFT / OPEN / mergeable.
- Live compare: 130 ahead / 0 behind; 45 files changed (+2,559 / -3,321).
- The VM validation block now fetches the candidate ref, switches only if Git can do so without conflict, fast-forwards only, verifies local HEAD equals the exact remote branch head, then runs the two-ref no-merge validator and publisher with separate exit capture. On any checkout conflict it prints `VALIDATION=NOT_RUN` and stops; it uses no reset, clean, stash, force-push or local file deletion.
- Run the exact code block in `docs/coordination/VM_VALIDATION.md` from the existing owner checkout. Current tests/Ruff/mypy/VMware validation are NOT RUN on this candidate. Keep PR draft until expected/actual refs match, both refs PASS, `ALL_BRANCHES=PASS`, and report publication exits 0.


### REPO-LAYOUT-529 — owner validation failure and corrective pass (2 January 2027)

- Owner VMware run 20270102T085328Z-148468 tested prior candidate a39d4dd08cb7000314eebcda4c79ae5a61ca351b against exact main 57e8bdc0df040159d30fa49108b962e9c93781a7. It failed; this result is not evidence for the current head.
- Main-ref repository Ruff, strict mypy and full pytest passed (1,266 passed / 1 skipped), but the candidate runner used migrated tests/shell/ paths on pre-migration main. The candidate reported 11 Ruff errors, two mypy errors, one pytest collection error from the moved seq_alert_persistence_synthetic.py path, and cleanup/publisher regression failures. VM_TEST_EXIT=1, RESULTS_PUBLISH_EXIT=0; publication success does not imply test success.
- The cleanup regression inherited the VMware runner's exported REPO_ROOT, so the cleanup utility did not operate only on its temporary test fixture. The protected historical-ref case pattern also contained malformed spacing, and the publisher test required an explicit runbook branch-substitution placeholder.
- Corrective commits in the same branch now: (1) detect legacy scripts/test_*.sh fixtures on main and use tests/shell/ on the migrated candidate; (2) scan shell files across existing scripts and tests trees; (3) clear inherited REPO_ROOT in cleanup fixture invocations; (4) fix the protected historic refs pattern; (5) update the moved synthetic research-script test path; (6) fix the reported import-order, unused import, asdict, and dynamic CLI return typing diagnostics; and (7) add the required BRANCH=worker/your-exact-task-slug runbook substitution guidance.
- Current exact branch head: 4a4b91b57bb2b6cb4f0624d1e2df5fef00b53a04; base main remains 57e8bdc0df040159d30fa49108b962e9c93781a7; live compare 143 ahead / 0 behind; 45 source paths remain consolidated (46 changed files counting README/history updates). PR #530 is OPEN / DRAFT / mergeable.
- These corrective changes have NOT been tested. Next step: run the updated docs/coordination/VM_VALIDATION.md owner command from the task branch checkout and verify exact expected/actual SHAs, all stage summaries PASS, ALL_BRANCHES=PASS, VM_TEST_EXIT=0, and RESULTS_PUBLISH_EXIT=0. Keep PR #530 draft; do not merge before exact-head validation.
- No workflow YAML was changed. The VM run reported branch cleanup disabled; no --apply cleanup, app start, evidence command, database access, training, capture, replay, calibration, testnet or live activity is authorised by this task.


### REPO-LAYOUT-529 — latest CI correction (2 January 2027)

- Current branch / PR #530 head: 41de5129cd032da096e75c5880a0f06c9078005e; main base remains `57e8bdc0df040159d30fa49108b962e9c93781a7`. PR remains OPEN / DRAFT.
- GitHub Actions on prior head `4a4b91b57bb2b6cb4f0624d1e2df5fef00b53a04` showed the remaining lint issue was Ruff I001 in `scripts/runtime/run_application.py`: exactly one blank line is required between the package import and `if __name__ == "__main__"`. It also showed the change-history check requires exact pending marker strings without trailing punctuation.
- Fixed both. Current `docs/CHANGE_HISTORY.md` has the expected `- Merged (UTC): pending` and `- Merge commit: pending` markers; runtime entrypoint has the required import spacing.
- GitHub Actions workflow run `53275912373` is queued on current head 41de5129cd032da096e75c5880a0f06c9078005e. Earlier queued run `53275895866` belongs to immediate prior head `507b24a9e0ddfb3601bd38d6cf54e35f2102b65a`; neither is a passing result yet.
- Exact-head owner VMware validation of 41de5129cd032da096e75c5880a0f06c9078005e remains NOT RUN. Do not merge until current-head Actions are green and the owner runs the updated VMware validation block with exact SHA matches, all stages PASS, `ALL_BRANCHES=PASS`, test exit 0 and publisher exit 0.


### REPO-LAYOUT-529 — GitHub CI green, owner VMware pending (2 January 2027)

- Current candidate: `41de5129cd032da096e75c5880a0f06c9078005e`; exact main base `57e8bdc0df040159d30fa49108b962e9c93781a7`; 145 ahead / 0 behind; PR #530 is OPEN / DRAFT / mergeable.
- GitHub Actions run 53275912373 completed SUCCESS on the exact current head. Python 3.11 job 164987170507 and Python 3.12 job 164987170812 both passed repository Ruff, strict mypy (34 source files) and full pytest (1,395 passed / 1 skipped per interpreter). PR change-history check 164987170780 also passed.
- The one skipped test is the explicitly opt-in read-only Binance integration test. The GitHub quality workflow does not cover the custom VMware shell syntax and shell regression harness stages.
- Initial owner VMware run on prior head `a39d4dd08cb7000314eebcda4c79ae5a61ca351b` failed; corrective changes are described above and in PR #530. No owner VMware run has been performed on `41de5129cd032da096e75c5880a0f06c9078005e` yet.
- Next step is the full owner command in `docs/coordination/VM_VALIDATION.md`, launched from the task-branch checkout. Require exact EXPECTED/ACTUAL hashes, both branch PASS summaries, shell syntax and all shell regression harnesses PASS, `STAGE_FAILURE_COUNT=0`, `ALL_STAGES=PASS`, `ALL_BRANCHES=PASS`, `VM_TEST_EXIT=0`, and `RESULTS_PUBLISH_EXIT=0`. Do not merge or mark DONE until these exact-head gates pass.


### REPO-LAYOUT-529 — owner VM base-only legacy publisher assertion (2 January 2027)

- Owner ran VMware validation on exact main `57e8bdc0df040159d30fa49108b962e9c93781a7` and candidate `41de5129cd032da096e75c5880a0f06c9078005e`. The candidate passed every runner stage, including Ruff, mypy, 1,395 pytest passed / 1 skipped, shell syntax, fail-closed runner regression, cleanup regression and the full current publisher regression. Candidate `STAGE_FAILURE_COUNT=0`, `ALL_STAGES=PASS`.
- Main passed Ruff, mypy, 1,266 pytest passed / 1 skipped, shell syntax, legacy runner regression and cleanup regression. Only the final assertion of the old `scripts/test_publish_vm_results.sh` failed: it asserts that a now-obsolete `owner_quality_validation.sh` wrapper appears in the runbook command. This old assertion is not a test of the publisher implementation and is intentionally superseded by PR #530's single documented runner/publisher path.
- VM overall status was correctly FAIL because main shell-publisher harness exited 1; `ALL_BRANCHES=FAIL`; `VM_TEST_EXIT=1`. Report publication independently succeeded (`RESULTS_PUBLISH_EXIT=0`) and recorded `6ccd26cc7f27581e32bfaeea4a4557c24534968b`.
- Corrective commit `5b55733b3e00c0331993d8f4f5c89a18475a1f12` changes only pre-migration-main compatibility dispatch: main still runs legacy runner and cleanup regressions, but records the obsolete publisher wrapper/runbook contract as `SKIP` with an explicit reason. Migrated candidate still runs all three replacement shell regression harnesses, including full publisher. The next doc commit adds the rationale to `docs/coordination/VM_VALIDATION.md`.
- Current branch head after runbook clarification is `bbbf027583190478b0ee2654c9ec0b92c9dbd2d8`; compare 147 ahead / 0 behind; PR #530 remains DRAFT. GitHub Actions and exact-head owner VMware validation have not yet completed on this latest head. Next step: current-head CI green, then rerun exact-head owner command. Require main `ALL_STAGES=PASS` with only the documented superseded publisher stage SKIP, candidate all stages PASS, both exact SHA matches, `ALL_BRANCHES=PASS`, VM exit 0 and publisher exit 0. No merge or DONE before then.



## SAFE-DEFAULTS-001 — active pickup (2 January 2027)

- Canonical issue: [#531](https://github.com/NOMORE-M/crypto-ai-trader/issues/531), released to worker-1 by research-lead comment 8305038120.
- Task branch: `worker/safe-defaults-001-20270102`, created from exact main `512f071f33e6f0ece88c7d352438d20193156e57`. The branch currently contains only the base commit; no PR has been opened yet.
- Change only the default for `ModelTrainingRuntimeConfig.enabled`, missing environment fallbacks for `APP_MODEL_TRAINING_ENABLED` and `APP_HISTORY_BOOTSTRAP_ENABLED`, `.env.example`, and directly relevant regression tests/guidance. Absent configuration must disable both training and history bootstrap. Explicit `true` environment overrides remain supported unchanged.
- Test default dataclass/factory/default-runtime construction, suppression of scheduled training/bootstrap, and rejection of the internal manual queue helper without enqueueing. Use isolated stubs and temporary paths; do not start the app or call the HTTP route.
- Preserve `APP_PAPER_ORDER_NOTIONAL` exactly and keep paper LONG Spot execution/risk/exit behavior unchanged. Do not access owner-local data, database, registry, credentials, model artifacts, paper ledger or catalogue. No training/bootstrap/backfill, market data/replay, calibration, threshold selection, promotion, testnet/live or workflow edits.
- Required acceptance: focused tests, Ruff, strict mypy, full pytest, shell regressions, then exact-main/exact-candidate owner VMware no-merge PASS and successful W1 report publication. Merge only under current main `AGENTS.md` §6.
- Current implementation checks have not yet been run. Continue by tracing the config definitions, default runtime composition, scheduler creation and manual queue guard before writing the smallest targeted change.


## SAFE-DEFAULTS-001 — implementation / draft PR checkpoint (2 January 2027)

- PR [#532](https://github.com/NOMORE-M/crypto-ai-trader/pull/532) is DRAFT / OPEN against main `512f071f33e6f0ece88c7d352438d20193156e57`.
- Current task branch head: `67baeaf1f249e37a677b0b0fc7a98bb5cd2ad139` (`worker/safe-defaults-001-20270102`). The final two commits only refine test formatting/type narrowing; any earlier CI run is for a stale head.
- Seven authorised paths only: `.env.example`, `README.md`, `docs/CHANGE_HISTORY.md`, `src/crypto_trader/dashboard_settings.py`, `src/crypto_trader/learning_application.py`, `tests/test_learning_application.py`, `tests/test_platform.py`.
- Runtime dataclass/factory defaults and dashboard/.env example defaults now disable scheduled training and history bootstrap when omitted. Explicit environment and dashboard `true` overrides remain available. Paper order notional remains 50.
- Added fixture-only tests for empty-environment defaults, isolated `LocalApplicationRuntime.from_env` construction with temporary store paths, scheduled cycle suppression, default history-bootstrap scheduler suppression, direct `_queue_manual_training` rejection without HTTP, and explicit dashboard overrides.
- Implementation and tests are committed, but no pytest/Ruff/mypy/full runner/VMware result has been executed in this assistant session. Refresh repository CI against this exact head, then request the single current-main/exact-candidate VMware no-merge validation command from `docs/coordination/VM_VALIDATION.md`. Keep the PR draft and do not merge until the exact result is PASS and published to W1.


## SAFE-DEFAULTS-001 — CI regression remediation (2 January 2027)

- First hosted Python-quality run on prior head `67baeaf1f249e37a677b0b0fc7a98bb5cd2ad139` passed Ruff, strict mypy and the PR history gate on both Python versions, but failed pytest: 14 existing tests relied on the old implicit `ModelTrainingRuntimeConfig()` enabled default; the existing runtime-factory integration test also expected the former true defaults.
- Corrective test-only change: training-specific tests now explicitly pass `enabled=True`; the runtime factory test now explicitly sets both `APP_MODEL_TRAINING_ENABLED=true` and `APP_HISTORY_BOOTSTRAP_ENABLED=true` to cover supported opt-in behavior. New default-disabled tests are unchanged. No runtime behavior has been reverted.
- Latest source candidate after this correction: `6bf7222472a5e55971e586a524ad089a1bf73399`. Wait for fresh hosted CI on this exact head, then exact-head owner VMware validation. Previous workflow results are stale and not acceptance evidence.


## SAFE-DEFAULTS-001 — hosted CI pass / VMware gate pending (2 January 2027)

- Exact candidate `6bf7222472a5e55971e586a524ad089a1bf73399`; exact base/current main `512f071f33e6f0ece88c7d352438d20193156e57`; 11 commits ahead / zero behind; seven authorised paths.
- GitHub Actions run [53287972048](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/53287972048) completed SUCCESS on this exact head. Python 3.12: Ruff passed, strict mypy passed (34 source files), pytest 1,398 passed / 1 skipped. Python 3.11: Ruff passed, strict mypy passed (34 source files), pytest 1,398 passed / 1 skipped. Change-history gate passed. Previous failed run was on older head and is explicitly superseded by test fixtures opting into legacy training behavior.
- PR #532 body updated with exact CI evidence; it remains DRAFT / OPEN / mergeable. Hosted CI is supplemental, not the merge gate.
- Main and branch pins were refreshed immediately before owner request. Next: owner exact-main/exact-candidate VMware `--no-merge` run using the current `docs/coordination/VM_VALIDATION.md` protocol, followed by W1-only report publication. Keep draft until both test and publication statuses pass.



## SAFE-DEFAULTS-001 — exact-head validation complete; PR disposition (2 January 2027)

- Canonical issue: [#531](https://github.com/NOMORE-M/crypto-ai-trader/issues/531); released by research-lead comment [8305038120](https://github.com/NOMORE-M/crypto-ai-trader/issues/531#issuecomment-8305038120).
- Exact current main/base: `512f071f33e6f0ece88c7d352438d20193156e57`. Exact task branch head: `6bf7222472a5e55971e586a524ad089a1bf73399`. Live compare: 11 ahead / 0 behind, seven authorised files. PR [#532](https://github.com/NOMORE-M/crypto-ai-trader/pull/532) is OPEN / DRAFT / mergeable and targets main.
- Hosted Actions run [53287972048](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/53287972048) completed SUCCESS on this exact candidate: Python 3.11 and 3.12 both passed repository Ruff, strict mypy (34 source files), and full pytest (1,398 passed / 1 skipped); PR change-history check passed.
- Exact-head owner VMware no-merge run `20270102T111947Z-159246` (2027-01-02 11:19:47 UTC) used `VM_MAIN_RUNNER_OVERRIDE=scripts/validation/run_tests.sh bash scripts/validation/vm_test.sh --no-merge main worker/safe-defaults-001-20270102`.
  - Main: expected and actual `512f071f33e6f0ece88c7d352438d20193156e57`; `FINAL_BRANCH_RESULT=PASS`; `ALL_STAGES=PASS`; `STAGE_FAILURE_COUNT=0`. Environment preflight, repository Ruff, mypy, full pytest, shell syntax, shell runner regression, shell cleanup regression and shell publisher regression all PASS.
  - Candidate: expected and actual `6bf7222472a5e55971e586a524ad089a1bf73399`; same seven stages PASS; `FINAL_BRANCH_RESULT=PASS`; `ALL_STAGES=PASS`; `STAGE_FAILURE_COUNT=0`.
  - Run record reports `VM_TEST_EXIT_STATUS=0` and `VM_ALL_BRANCHES_STATUS=PASS`; both refs have exact SHA equality. The append-only report is present in `VM Results W1.txt` at `vm-results` commit `1c3bcea99f27ab4a31cc22b468090dfa5610ab28` (commit message: `chore(vm-results): append 2027-01-02T11:19:47Z run 20270102T111947Z-159246`). No W2 report was changed.
- The implementation diff remains limited to seven authorised paths: `.env.example`, `README.md`, `docs/CHANGE_HISTORY.md`, `src/crypto_trader/dashboard_settings.py`, `src/crypto_trader/learning_application.py`, `tests/test_learning_application.py`, and `tests/test_platform.py`. Default training/bootstrap are disabled; explicit environment/dashboard true overrides remain supported; paper order notional remains 50; no strategy/exchange/workflow or owner-local data changes.
- Local identity resolver and local test commands were not rerun in this session because no repository checkout is mounted and `git ls-remote https://github.com/NOMORE-M/crypto-ai-trader.git` failed with DNS resolution error. Live GitHub refs, control-plane records, CI and exact-head VMware report were independently refreshed/read through GitHub. The VMware run and append-only report are existing live evidence, not a result simulated in this session.
- Next action: update PR #532's stale validation paragraph, mark it ready, squash merge pinned to exact tested head `6bf7222472a5e55971e586a524ad089a1bf73399`, verify the merge commit/main, then close issue #531 and record final disposition. Do not merge any different head or delete another branch.


## SAFE-DEFAULTS-001 — DONE / PR #532 merged (2 January 2027)

- Canonical issue [#531](https://github.com/NOMORE-M/crypto-ai-trader/issues/531) is CLOSED / COMPLETED; completion and validation evidence were appended to the issue body.
- PR [#532](https://github.com/NOMORE-M/crypto-ai-trader/pull/532) was marked ready and squash-merged at [`0f01b6727599f9e854af13ddc82d1f2dbf3b28c2`](https://github.com/NOMORE-M/crypto-ai-trader/commit/0f01b6727599f9e854af13ddc82d1f2dbf3b28c2), pinned to exact tested candidate `6bf7222472a5e55971e586a524ad089a1bf73399` against base `512f071f33e6f0ece88c7d352438d20193156e57`. GitHub confirms `main` is exactly the merge commit, PR is CLOSED / MERGED, and `worker/safe-defaults-001-20270102` is absent from live refs after automatic deletion.
- VMware run `20270102T111947Z-159246` and W1 publication remain the acceptance evidence: exact expected/actual SHAs for main and candidate; all eight required stages per ref PASS (environment preflight, Ruff, mypy, full pytest, shell syntax, runner regression, cleanup regression, publisher regression); zero stage failures; `ALL_STAGES=PASS`, `ALL_BRANCHES=PASS`, `VM_TEST_EXIT_STATUS=0`. W1 append commit: `1c3bcea99f27ab4a31cc22b468090dfa5610ab28`; only `VM Results W1.txt` changed; W2 remains unchanged.
- Hosted Actions run `53287972048` passed exact candidate: Python 3.11 and 3.12 each Ruff PASS, strict mypy PASS (34 source files), full pytest 1,398 passed / 1 skipped; PR history gate PASS.
- Main change-history automation filled merged UTC `2027-01-02 11:24:46 UTC` and merge SHA. Its PR #532 entry still says `Validation: pending exact-head owner VMware no-merge run and W1 report publication.` This line is stale; the PR body, closed issue #531 and append-only W1 report contain the actual completed evidence. Do not create a status-only follow-up PR contrary to main `AGENTS.md` §8.
- Post-merge GitHub Actions run `53290602195` is still IN_PROGRESS at last refresh; Ruff and strict mypy passed on Python 3.11 and 3.12, full pytest steps were still running. Acceptance is supported by the pre-merge exact-candidate Actions run `53287972048` and exact-head VMware run above; do not relabel the post-merge run as complete.
- Local prescribed identity resolver and local test commands were not executed in this session: no repository checkout was mounted and GitHub DNS resolution from the container failed. The live control plane, GitHub refs/PR/issue, Actions and persisted VMware report were read through the connected GitHub integration. No local files were modified.
- Worker queue: all earlier items remain DONE/RETIRED; SAFE-DEFAULTS-001 is now DONE with tested head, VM run, report commit and merge SHA recorded in `STATE.json`. No next assignment is released or queued. Worker-1 returns to STANDBY; do not self-assign.


## SAFE-DEFAULTS-001 — post-merge CI final confirmation (2 January 2027)

- Post-merge Actions run [53290602195](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/53290602195) completed SUCCESS on merge commit `0f01b6727599f9e854af13ddc82d1f2dbf3b28c2`.
- Python 3.12 job `165033929846`: `ruff check .` — `All checks passed!`; strict mypy — `Success: no issues found in 34 source files`; full pytest — `1,398 passed, 1 skipped in 169.18s`.
- Python 3.11 job `165033929877`: same Ruff and mypy outcomes; full pytest — `1,398 passed, 1 skipped in 101.87s`.
- The sole skip in both jobs is the explicitly opt-in read-only public Binance integration test (`BINANCE_PUBLIC_INTEGRATION=1`).
- The post-merge change-history workflow is reported as SKIPPED because this was a push/merge run, not a PR validation event. The merged PR had already passed the change-history check on pre-merge Actions run `53287972048`.
- Current worker disposition remains STANDBY. Fresh main is `ff1c6d395d06c8e32e423064dab711dc63deea3a`; worker state shows no active/queued successor, no open PR exists, and the only open issues are #334 (mission board), #454/#486 (research follow-ups not released for empirical/production progression), #94 (Stage A HOLD / Stage B BLOCKED) and #376 (TOWNS governance HOLD). No task was started or inferred from these gated issues.
- The prescribed local identity resolver remains NOT RUN because no project checkout is mounted in this session. A filesystem probe found only unrelated Git repositories under `/opt`; `git rev-parse --show-toplevel` from `/` returned `fatal: not a git repository`. The current role, assignment, queue, policy, GitHub refs, issue comments, PR state and validation evidence were read through the connected GitHub integration. No local files were modified.


## COHORT-B-001 — assignment pickup (2 January 2027)

- Released on issue [#94](https://github.com/NOMORE-M/crypto-ai-trader/issues/94) by owner/research-lead comment [8307324482](https://github.com/NOMORE-M/crypto-ai-trader/issues/94#issuecomment-8307324482); population boundary Option B is approved. The historical 542-instrument set is reference/benchmark context only.
- Worker-1 identity state updated before work. Current task: `COHORT-B-001`; no code branch or PR is required unless a concrete technical defect is found. Starting main SHA: `ff1c6d395d06c8e32e423064dab711dc63deea3a`.
- Scope: re-assess GRAM/USDT and AERO/USDT as conditional leads using public primary sources. Establish exact Binance Spot crypto identity, listing/reopening and proposed interval boundaries, first actual eligible 5m candle from the official public API or data.binance.vision archive, price-basis/event register, and interval-wide event-history completeness. Additional candidates require primary-source support. A zero-member cohort is acceptable. No candidate is admitted without research-lead review.
- Per-candidate result must be a cohort card with exact interval/stratum, source URLs and coverage window, first eligible candle plus raw-row/response digest and timestamp-unit interpretation, known events and effective boundaries, completeness assessment, final ADMIT / EXCLUDE / INCOMPLETE disposition, and unresolved risks.
- Hard limits: public sources only; do not access owner-local manifest, .env, SQLite/WAL/SHM, registry, model artifacts, paper ledger or corporate-action catalogue. No app/runtime/settings action, quote capture or seven-day clock, project-data backfill, training, replay, calibration fitting, held-out/economic evaluation, promotion, TOWNS invocation, testnet or live activity.
- Gate state unchanged: #94 OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED; #376 remains a separate governance hold.
- Environment limitation: no repository checkout is mounted, so the prescribed local Git identity resolver and local tests cannot be executed here. Current identity/assignment/release were checked against live GitHub refs and control-plane files; no local commands or tests are claimed.

Next: perform the bounded public-source evidence audit and post one disposition card per candidate on #94 for research-lead review.

## COHORT-B-001 — evidence delivered / worker standby (2 January 2027)

- Canonical owner release: issue #94 comment [8307324482](https://github.com/NOMORE-M/crypto-ai-trader/issues/94#issuecomment-8307324482); Option B approved. Worker pickup recorded first on the worker-1 identity branch; no product-code branch/PR was required.
- Full candidate cards and source links posted to [#94 comment 8307464605](https://github.com/NOMORE-M/crypto-ai-trader/issues/94#issuecomment-8307464605).
- **Result: zero candidates admitted.**
  - **GRAM/USDT — INCOMPLETE.** Established native TON/Gram identity (no ERC-20 contract), Binance Spot rename/reopening boundary (1 TON = 1 GRAM; pair opening 2026-07-02 08:00 UTC), and a proposed screening interval `[2026-07-02T08:00:00Z, 2027-01-02T00:00:00Z)`. First actual eligible Binance Spot 5m candle/raw row/digest/checksum NOT VERIFIED. No exhaustive primary-source TON monetary/protocol event-history boundary established.
  - **AERO/USDT — INCOMPLETE.** Established Binance Spot listing/old Base contract `0x940181a94a35a4569e4529a3cdfb74e38fd98631`, postponed opening 2026-07-17 16:00 UTC, and proposed pre-upgrade interval `[2026-07-17T16:00:00Z, 2026-10-22T00:00:00Z)`. Project's Aero upgrade/emission transition at 22 Oct 00:00 UTC is a material boundary. Later Binance VELO merge/AERO contract swap (old contract -> `0x3f5bF3EdAc59d650D8fDf9657a71F2f904A3a4Ee`, 1:1 old/new AERO; VELO 1:0.044) was recorded as a subsequent stratum. First actual eligible Binance Spot 5m candle/raw row/digest/checksum NOT VERIFIED. No exhaustive project/contract event-history coverage for July–October established.
- Binance's official `binance-public-data` README was used to establish Spot kline source convention: `/api/v3/klines`, daily/monthly archives, Spot timestamps in microseconds from 2025-01-01. Expected archive paths and API queries were attempted, but the browser could not retrieve the Binance endpoints/archive, and container `curl` failed DNS resolution for `data.binance.vision`. This is a session access limitation, not evidence that archives do not exist. No candle row, response digest, or checksum is claimed.
- A public-data issue search result showed a GRAMUSDT **15m USD-M futures** archive; it was explicitly excluded as wrong market class and interval, not used as Spot evidence.
- No owner-local manifest, `.env`, database/WAL/SHM, registry, model, paper ledger or corporate-action catalogue was accessed. No app/runtime/settings action, quote capture or seven-day clock, project-data backfill, training, replay, calibration, held-out/economic evaluation, promotion, TOWNS invocation, testnet or live activity was performed.
- #94 remains OPEN / NOT ACCEPTED; Stage A HOLD / NOT STARTED; Stage B BLOCKED / NOT RE-SCOPED. Research-lead review/adjudication is pending. No candidate may be called admitted until separately reviewed.
- Worker state is now STANDBY; queue item COHORT-B-001 is DONE as a delivered source-evidence task. No code branch/PR created. No next task inferred.
- Required local identity resolver and local tests were not run: there is no project checkout mounted in this session. No local command/test or VMware validation is claimed.



## TOWNS-TRUST-001 — task pickup (2 January 2027)

- Canonical release: [issue #376, comment 8307796981](https://github.com/NOMORE-M/crypto-ai-trader/issues/376#issuecomment-8307796981). Owner approved the trust/STOP decisions and released offline code/tests to worker-1 only.
- Starting main: `ff1c6d395d06c8e32e423064dab711dc63deea3a`. Task branch target: `worker/towns-trust-001-20270102`.
- Approved directory: `/var/lib/crypto-ai-trader/evidence-authority/`. Runtime code reads this boundary and fails closed. It must not create or mutate the directory. Suggested root:crypto-ai-trader ownership, 0750 directory, 0440 trust files; runner reads only STOP/trust. Owner alone changes the STOP latch.
- Implement one offline owner Ed25519 root and pinned public fingerprint; versioned/expiring/monotonic trust metadata; DSSE v1 typed statements for separate exact-cohort data-readiness and single-run task authorization; issuer/key revocation; persistent fail-closed STOP; and durable one-shot file-based nonce claims.
- Validation order: STOP first; then root/trust epoch/signature/issuer/revocation/expiry/audience/runner-commit/permission; then manifest digest and exact scope; then durable exclusive nonce claim; only then guarded side effects. Never trust old env flags or unsigned manifest self-claims.
- Tests use tmp paths, deterministic synthetic Ed25519 keys and fabricated content only. Cover malformed/missing authority and STOP, STOP override/persistence, non-writability, rotation/revocation, missing/corrupt/rollback-uncertain nonce state, duplicate/concurrent nonces, issuer/scope/signature/replay failures before side effects, every direct helper/entrypoint, and legacy env/manifest bypass attempts.
- Hard prohibitions: no mutation/provisioning/chmod/chown/write to the actual host authority directory; no real key generation/storage/access; no TOWNS runner or helper invocation; no actual manifest, data, adapter or market network access; no owner runtime, DB/WAL/SHM, settings or credential access; no app start, quote capture, backfill, training/replay/evaluation/promotion, testnet/live. No workflow edits.
- Merge does not unlock the runner. Owner must separately provision the authority directory, enrol/pin keys offline, verify backup/rollback policy and issue data-readiness/task attestations before any later run.
- Current repository environment has no mounted checkout, so the prescribed identity resolver and local commands cannot yet execute. No test/VM status is claimed at pickup.



## TOWNS-TRUST-001 — PR #533 draft / exact-head validation pending (2 January 2027)

- Release: [#376 comment 8307796981](https://github.com/NOMORE-M/crypto-ai-trader/issues/376#issuecomment-8307796981). Worker-1 sole implementer; owner-approved one offline Ed25519 root, separate DSSE data-readiness/task statements, host-local STOP, durable one-shot nonce and offline tests.
- Draft PR [#533](https://github.com/NOMORE-M/crypto-ai-trader/pull/533): branch `worker/towns-trust-001-20270102`; base/current main `ff1c6d395d06c8e32e423064dab711dc63deea3a`; exact head `69b874a2657604d34e95891e5467dee26c3edb1f`; seven files. Compare was 53 ahead / 0 behind. PR currently open, draft, GitHub reports mergeable.
- Main changes: new `src/crypto_trader/evidence_authorization.py`; TOWNS runner wired to signed manifests/consumed permit and frequent STOP checks; deterministic synthetic-only tests; `cryptography>=51.0.1`; new `docs/runbooks/TOWNS_TRUST_AUTHORITY.md`; updated `docs/runbooks/EVIDENCE_RUNNER.md`; one complete `docs/CHANGE_HISTORY.md` entry. No workflows edited.
- **Validation not run by this worker session:** no checkout mounted; no shell/SSH/VM execution tool. Focused pytest, Ruff, strict mypy, full pytest, shell regressions and exact-head VMware are all NOT RUN. Hosted Actions were not used as acceptance evidence. PR remains draft pending owner VMware.
- Owner exact no-merge command handoff is [#376 comment 8308473692](https://github.com/NOMORE-M/crypto-ai-trader/issues/376#issuecomment-8308473692). The runbook requires it be run from the existing tmux pane/local task-branch checkout, no reset/clean/stash, test/publication exit codes separated, W1 report publication preserved.
- No host authority directory was provisioned or modified; no real private key generated/stored; no TOWNS runner/helper invoked; no owner data/DB/WAL/SHM, manifest or network accessed. No app/runtime, capture, backfill, training, replay, calibration, held-out/economic evaluation, promotion, testnet or live activity.
- **Rollback limitation:** a local append-only hash chain and signed current-head checkpoint detect tampering/stale prefixes, but cannot detect a perfectly consistent snapshot rollback restoring both the exact task-signed predecessor prefix and that task envelope. This is recorded transparently in the runbook and PR. Before any real run, owner must provision the authority store on durable storage excluded from rollback-capable snapshots/backups or approve an independent monotonic anchor; after any uncertain restore, assert STOP and re-enrol. Otherwise keep TOWNS hard-locked.
- **Owner confirmation still required before provisioning:** the code proposes `/etc/crypto-ai-trader/evidence-root.pin` as the out-of-band root fingerprint path. Owner must confirm or specify another protected path.
- TOWNS remains locked after code merge until owner separately provisions the authority directory, enrolls/pins key, verifies storage/backup guarantees and publishes fresh signed readiness/task attestations. #94 remains OPEN / NOT ACCEPTED and no valid readiness attestation is currently available.

