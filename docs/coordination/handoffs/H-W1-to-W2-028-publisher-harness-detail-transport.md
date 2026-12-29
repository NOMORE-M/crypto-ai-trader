# W1 → W2 handoff 028 — publisher-harness failure identity transport

**Date:** 29 December 2026
**W1 task:** #487 / PR #521
**Status:** transport plus marker-line correction committed; publisher harness and owner validation pending; #521 remains OPEN / DRAFT / NOT ACCEPTED.

## What changed
- W1's publisher regression harness now emits a stable fixture slug and source line on failure.
- The Section 5 owner command inspects only the failed `PUBLISHER_HARNESS` precheck output and transports the strict token `CASE:<slug>:LINE:<line>`. If either component is missing or invalid, it emits `NOT_AVAILABLE`.
- `publish_vm_results.sh` recognises this dedicated marker only when publishing W1 and emits it in Result 1 outside the shared precheck block. Result 2 continues to show the generic publisher-harness precheck status only; it cannot expose the W1 detail marker.
- Raw harness output, assertion text, temporary paths, environment values and credentials remain in the owner-local `/tmp/vm_publisher_precheck.details.log`. No free-form diagnostics are copied into either report.

## Regression coverage added
The W1 harness now covers case/line output, W1 Result 1 inclusion, Result 2 exclusion, missing/unsafe marker fallback to `NOT_AVAILABLE`, bounded field length, worker-specific report commit pathsets and unchanged counterpart blobs. These fixtures are **not yet executed**; static GitHub read-back is not a harness pass.

## Refs and validation boundary
- W1 transport commits: `333a774d6f19f6e2ce6151ce8a2b3e13fd065425`, `9ad6e76c666daf6c4c9ecb00d6499986258c0497`, `53ef561c5da46414f48528842d5b0abe5d26cffc`.
- Main `b94895bd18df51c4ed620aa02b4fdc9062c90d91` is included as the second parent of W1 ledger-sync merge commit `f046c4e1057f1c5592670f0a182cfef78035e2cd`.
- Latest W1 Result 1 remains `20261229T105839Z-1724153`; it is pre-change, with publisher harness precheck FAIL, VM exit 126 and `RUN_NOT_STARTED`. It does not validate the current W1 head.
- No shell syntax, publisher harness or VMware execution is claimed as PASS. The next owner Section 5 run will run candidate syntax/harness prechecks first, then the one combined `--no-merge` owner batch only if those prechecks pass.

W2 may independently consume Result 2 under its own lane. This handoff does not request W2 to inspect W1 implementation or run W2 tests. W1 continues to consume Result 1 only. No W2 implementation or report was inspected to prepare this handoff.

## Follow-up correction from the 12:43 UTC owner precheck

- W1 Result 1 run `20261229T124321Z-1726326` recorded `CASE:bootstrap:LINE:0`; the publisher integration harness failed its marker smoke-check, so VMware did not start (`VM_INVOCATION_EXIT_STATUS=126`, `BRANCH=RUN_NOT_STARTED`).
- Root cause was the W1 harness's `fail()` line lookup preferring `BASH_LINENO[1]`. At a top-level call, that index is present as zero and masks the valid immediate call-site index `BASH_LINENO[0]`.
- Commit `34dbc93df5cb111b950ad84f50958560f58a5d93` changes the lookup to `BASH_LINENO[0]`. A minimal isolated Bash reproduction confirms a positive line marker, but the repository publisher harness has not yet been rerun. Do not treat the isolated reproduction as a publisher-harness PASS.
- Rerun the current Section 5 owner block before VMware. W1 reads Result 1 only; this correction does not request W2 to inspect W1 code or change W2 implementation.

## Mission boundary
No indicators, features, schema/label/threshold changes, market-row access, candidate selection, fitting, training, validation/test reopening, testnet, live activity, branch cleanup or downstream #486/#517/#522 work is authorised before #487 acceptance.

## Follow-up from the 12:47 UTC owner precheck

- W1 Result 1 run `20261229T124753Z-1729580` records publisher harness precheck FAIL, fixture `w2-scoped-mypy-diagnostics`, marker `CASE:w2-scoped-mypy-diagnostics:LINE:27`, VM exit 126 and `BRANCH=RUN_NOT_STARTED`. No W1 project tests ran.
- The line 27 marker pointed to the `fail()` call inside the `contains()` helper, not the original top-level assertion.
- Commit `3370328290ad2b27d4aef0474c69291325953bf4` walks the function stack to the top-level `main` frame and adds an exact nested-helper line self-test. A minimal isolated Bash reproduction passed; this does not count as a repository harness PASS.
- Rerun the current Section 5 owner block. VMware remains gated on the complete publisher integration harness passing. W1 consumes Result 1 only; no W2 source or Result 2 inspection is requested.


## Follow-up from the 12:53 UTC owner precheck

- W1 Result 1 run `20261229T125348Z-1730503` failed the publisher harness precheck; the safe marker was `NOT_AVAILABLE`, VM exit 126, and `BRANCH=RUN_NOT_STARTED`. No W1 project tests ran.
- Commits `386baecf16aff39d4ac85f3a862a7b2094575254` and `1c8719c4846541d8f2c12988253dad96f59e891d` add and correctly install an EXIT-trap fallback marker for non-zero harness exits that bypass explicit failure/ERR handlers. A dedicated fallback self-test is included.
- An isolated Bash check confirms fallback marker emission and preserves a non-zero exit status. It is not a publisher-harness PASS.
- Rerun the current Section 5 owner block. W1 consumes Result 1 only; no W2 source or Result 2 inspection is requested.


## Follow-up from the 12:59 UTC owner precheck and harness repair

- W1 Result 1 run `20261229T125952Z-1731437` records publisher harness precheck FAIL, `CASE:bootstrap:LINE:0`, VM exit 126 and `BRANCH=RUN_NOT_STARTED`. No W1 project tests ran.
- Investigation found the W1 harness's marker assertion line had been malformed and the later helper-test block had been appended after the final PASS marker, duplicating the rest of the script and leaving the initial marker check invalid.
- Commit `9b2e7236c204b82351dd9e3dae63657cc5333d65` rebuilds the harness from the last intact publisher-harness version and reapplies direct, helper, ERR-trap and EXIT-fallback marker self-tests in the correct pre-fixture location. GitHub read-back confirms one 1,276-line script, no malformed first marker check and one definition of each fixture helper.
- These are source-integrity checks, not execution. Rerun the current Section 5 owner command; the full candidate publisher harness must pass before VMware starts. W1 consumes Result 1 only.


## Follow-up from the 13:07 UTC W1 precheck

- W1 Result 1 run `20261229T130754Z-1732389` failed publisher harness precheck in marker self-test assertion at line 95; VM exit 126 and `BRANCH=RUN_NOT_STARTED`. Other listed prechecks passed; no W1 project stage ran.
- The direct/helper/ERR marker tests used six sed capture expressions with doubled backslashes, making expected/actual line captures empty. Commit `5a6fbb7c1b4690374d5e718b5327c00ef83682f2` corrects all six BRE capture expressions. A separate shell smoke check verified matching `95` extraction; this is not a full publisher-harness PASS.
- Rerun current Section 5 owner block. W1 consumes Result 1 only.


## Follow-up from the 13:11 UTC W1 precheck

- W1 Result 1 run `20261229T131153Z-1735670` failed harness assertion `CASE:w2-scoped-mypy-diagnostics:LINE:743`; no VMware/project stage ran.
- A synthetic fixture wrote `FAIL: branch w2/sample-branch ...`, while publisher parser expects `FAIL: w2/sample-branch ...`. This prevented the terminal branch SHA/result from being captured and left the W1 cross-lane inventory not available.
- Commit `123e43c9cd7e09b20db3666212af28ae95e975a8` corrects this one test-fixture summary line. No W2 implementation or Result 2 inspected.
- Rerun the exact current Section 5 owner block. W1 consumes Result 1 only.


## Follow-up from the 13:18 UTC W1 precheck

- W1 Result 1 run `20261229T131843Z-1739116` failed the publisher harness at `CASE:w2-scoped-mypy-diagnostics:LINE:771`; all other listed prechecks passed, but VMware did not start.
- The exit-127 fixture marked the cross-lane inventory `NOT_AVAILABLE` but showed that a W1-owned line from the incomplete W2-scoped stage leaked into generic W1 diagnostic output.
- Commit `86649bc1181ad9172d72e7332c89bbb089919158` defers those lines to the dedicated cross-lane inventory block, emitted only when that inventory is validated. Existing harness assertions cover CAPTURED inclusion and NOT_AVAILABLE suppression.
- Rerun exact current Section 5 block; command text is unchanged. W1 consumes Result 1 only.


## Follow-up from owner rerun reporting publisher syntax error

- Owner command output showed candidate `publish_vm_results.sh` syntax error at line 272 near `done`; publisher harness failed at migration fixture line 538. `VM_TEST_EXIT=126`; W1 and W2 report publication exits were both 2; no new Result 1 was pushed.
- Cause was incomplete prior guard edit: omitted diagnostic append/count statements and closing `fi`.
- Commit `62116ba4ddee1a20b93127c48113462bd381ea9e` restores append/count and balanced conditional/loop syntax. Source read-back only; owner syntax/harness not yet rerun.
- Repeat exact Section 5 command, unchanged; W1 consumes Result 1 only.


## Follow-up from the 13:26 UTC W1 owner run

- New W1 Result 1 run `20261229T132614Z-1744327` was successfully pushed. It reports publisher Bash syntax FAIL at line 1127 and publisher harness fail at `w2-scoped-mypy-diagnostics:LINE:771`; VM exit 126 and no project stage ran.
- The publisher contained an orphaned fragment and duplicated 443-line tail after its final `exit 1`, causing the syntax error. Commit `0b71b0717bc50ad5a290e30e0accbe20ff95e2bf` trims the publisher to its single 719-line body.
- The same commit excludes all W2 branch diagnostics from W1 generic output; validated W1-owned cross-lane evidence remains in the dedicated evidence-gated inventory.
- Static read-back only; repeat the unchanged Section 5 owner command. W1 consumes Result 1 only.


## Follow-up from the 13:36 UTC W1 owner run

- W1 Result 1 run `20261229T133634Z-1747717` successfully pushed. Publisher Bash syntax and publisher harness Bash syntax passed; integration harness failed at line 771. VMware did not start.
- The assertion was checking the whole accumulated W1 report after a previous CAPTURED record deliberately contained the W1 diagnostic. This made the NOT_AVAILABLE assertion fail on historical content regardless of the latest record.
- Commit `42285967032984996583421704aa106fff36f6aa` extracts the latest `RUN_ID` record and checks NOT_AVAILABLE exclusions against that record alone. No owner integration PASS is yet claimed.
- Rerun exact Section 5 command, unchanged. W1 consumes Result 1 only.

