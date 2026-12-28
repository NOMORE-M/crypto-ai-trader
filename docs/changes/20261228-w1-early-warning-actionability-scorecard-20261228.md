# Change — W1 warning/actionability scorecard (2026-12-28)

- #487 Stage 1: freeze separate definitely-early warning and actionable-entry recall definitions.
- Reuse #489 onset/observability output and six-way early-event decomposition; preserve open-through and intrabar metrics per exact H/tau with no pooling.
- Add synthetic typed complete-fill intent evidence: stable warning linkage, forecast/warning availability, explicit intent creation/expiry, submission, all fill-slice timestamps, fee/rounding, BUY identity and persisted cap.
- Missing intent evidence remains UNKNOWN; expired intent or any late residual fill cannot be counted actionable. Preserve the #489 labeler contract.
- Add minimum-lead warning recall curve R(m) for m={0,5,10,15,30} minutes and compare Pareto frontiers using the complete curve.
- Mission-constrained synthetic policy requires a VALIDATED family-budget PASS and zero definitely-early warning-recall loss versus an explicit frozen baseline; actionable-entry recall is optimized only within that constraint. Keep warning-first comparator.
- Require verified threshold-fit/trial/split provenance, frozen baseline ID, and validation/test firewall. No market selection in Stage 1.
- Require VALIDATED family upper <= B=0.1/day; PROVISIONAL stays NOT_EVALUABLE.
- Repair synthetic threshold fixtures and Decimal duration/metrics typing without weakening production interval, evidence or censoring guards.
- Add synthetic contract regressions for warning/actionability separation, R(m), frozen-baseline no-loss policy, missing/expired intent and late residual slices.
- VMware owner validation pending; no market results, candidate selection or empirical performance claim.

- Add a per-test root-cause inventory for all 41 pre-repair early-warning threshold failures.
- Add targeted `THRESHOLD_RUFF`; preserve independent `SCORECARD_RUFF`, `SCORECARD_MYPY` and `SCORECARD_PYTEST` stages, with fail-closed synthetic harness coverage.
- Correct the scorecard onset dependency's undefined Decimal `_ONE` constant and normalize its imports.
- Add PR #521's required pending entry to `docs/CHANGE_HISTORY.md`; GitHub will populate merge metadata only after merge.

- Repair the publisher regression harness's orphan-reset, clean-race run-count and owner-command audit assumptions; the owner command exercises this exact W1-branch harness against the publisher from main until the fix merges.
- Exact-head owner VMware validation remains pending; the prior exit-126 report did not start any branch tests.
- Owner precheck rerun `20261228T031035Z-1005707` advanced past the orphan-reset defect but exposed an incorrect race-fixture count: each worker report legitimately contains the shared main record plus its own worker record. The initial expectation of one run ID was wrong.
- Corrected the race assertions to exactly two run IDs, one `BRANCH=main`, one worker-specific branch, and explicit cross-worker/concurrent-marker isolation in commit `948326e7b77e76e014764e8d4fa49c8c6f15d550`. Exact-head VMware and full publisher-harness rerun remain pending.