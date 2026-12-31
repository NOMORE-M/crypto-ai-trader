# Sole Implementation Worker Handoff

## Active task
PR #519 / issue #514 — take over the Q_t evaluator and collection repair work
- Sole worker sequence: QUALITY-001 / PR #521 is DONE. It was squash-merged at `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`.
- Post-merge main VMware run `20261231T053554Z-69760` tested exact main `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`: `ALL_STAGES=PASS`, `STAGE_FAILURE_COUNT=0`, `PASS: main at 7ee4925...`, `ALL_BRANCHES=PASS`. Remote main was unchanged before/after. W1 report publication succeeded at `vm-results` commit `7d8333144ca69ffbafbb9f82584734abb736ff19`.
- QUALITY-002 remains active on the existing PR #519 branch `w2/qt-evaluator-post-collection-fixes-20261228`; current pushed head is `95523b85006332a1325cbaa9467198d59f434176`, branch compare 178 ahead / 0 behind against main `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`. Parent `c9e72e860a23a000914fc752a43ab6b63228375b` is the normal merge of original PR head and current main; `95523b8` is documentation-only cleanup restoring `docs/CHANGE_HISTORY.md` and consolidating change fragments to one nine-line file. PR remains OPEN / DRAFT / NOT ACCEPTED; issue #514 remains OPEN.
- Main remains `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`; it is the PR branch merge base. At parent code head `c9e72e8`, local focused checks passed: five Q_t/evaluator modules 212 tests; changed-path Ruff; normal five-root scoped mypy; and diff check. Owner VMware also passed main + #519 at that parent head (run `20261231T143337Z-12339`, publisher commit `1cd559b0de68e563293cf0274467ab82a2f66ddc`, both branches `ALL_STAGES=PASS`, zero failures). Since `95523b8` moves the head docs-only, repeat the dedicated `tests/test_q_t_labels.py` gate and exact-head VMware main + #519 run before acceptance.
- Scope is the existing #514 evaluator repair only. Reproduce the listed W2/Q_t defects from issue #514, make minimal source/test fixes, and update the existing PR. Preserve frozen Q_t schema, physical `q_episode_id`, H/τ, interval censoring, STOP_FIRST, availability, split provenance, UNKNOWN/NO_WARNING and complete-fill evidence.
- The latest PR description and research notes predate the new main. Refresh exact refs and validation evidence after syncing. No #495 until #519 is accepted; #510/#507 remains parked pending #495 disposition and explicit research-lead release; #484 follows #495/#507. #327 depends on #523 disposition. #94 remains OPEN / NOT ACCEPTED.
- Safety: paper/synthetic only; no owner data/runtime/store, market data/replay/backfill, model training, calibration fitting, threshold/candidate selection, promotion, testnet or live activity.

## Cohesive work on #521
All work remains on the existing #521 branch; no separate PR or branch:
1. **#487 scorecard:** research-only synthetic Q_t warning/actionability metrics and tests; warning recall distinct from actionable-entry recall, physical episode/H/tau identity, intent/expiry/fill/cost evidence, UNKNOWN semantics, EQ support gating, B=0.1 and #484 trial-firewall prerequisite preserved.
2. **#486 buy-pressure:** formula/helper, synthetic tests and falsification note; no production feature, vector or schema integration and no empirical claim.
3. **#454 sequential-alert design:** single-bar/persistence/CUSUM/e-detector caveats, stop/re-arm and synthetic falsification note only; no detector implementation or tuning.
4. **#488/#491 paper protective-exit follow-through:** closed review #488 identified a valid internally-originated protective exit using a quote selected before the persisted order row was created. Merged PR #491 improved diagnostic reporting, but the persisted fill boundary still rejected this trusted protective fill. #521 narrowly permits `observed_at < persisted_submitted_at` only when the persisted internal `is_protective_exit` marker is true and the order is reduce-only Spot MARKET SELL; it still rejects missing submission timestamps and future-dated quotes. Ordinary orders retain strict quote-at/after-submission chronology. Synthetic protective-stop `_ticker_override` regression covers this path. This affects paper protective-exit execution only; PR #521 is labelled `money-path`.
5. **Test and validation tooling:** repaired the threshold missing-EQ fixture without changing tie-break semantics; support-qualified onset EQ tests use synthetic unfilled events and preserve unsupported-stratum withholding; corrected aggregate disposition count. `scripts/owner_quality_validation.sh` applies the candidate runner to both main and candidate, ensures current main is an ancestor of candidate and fails if either pinned ref moves. `scripts/run_tests.sh` uses its paired `SCRIPT_DIR` fail-closed harness even when applied to main. The existing harness asserts these conditions. README programme-status block now reflects the sole-worker queue.

## Hosted CI evidence
- Actions run [52890208118](https://github.com/NOMORE-M/crypto-ai-trader/actions/runs/52890208118) on code head `8224f473933bff47632a22cab4c6b1de5052e4d9` completed successfully: Python 3.11 and 3.12 each passed Ruff, strict Mypy and full pytest (**1,173 passed / 1 skipped**); change-history validation passed.
- Current branch head `eea25141f86b23bbb3c66231042b9dc02ab86286` adds only the README programme-status block after that validated code head. No source, test or script changed after `8224f47...`.
- Prior run `52889430036` at code head `35d4ee...` also passed both Python matrices with 1,173 passed / 1 skipped each; it preceded the current-main ancestry/ref-stability checks.
- Hosted CI remains supplemental and does not replace VMware acceptance.

## VMware acceptance state
- PR #521 final candidate head `12a4e083a8a573828cec84aac5a1aa0a11fe0215` passed exact candidate run `20261231T052230Z-62032`; it merged at `7ee4925c93deae707ca64e8f63012d0be7e7d1bb`.
- Post-merge main run `20261231T053554Z-69760` passed all required stages on that exact SHA; `STAGE_FAILURE_COUNT=0`, `ALL_STAGES=PASS`, `ALL_BRANCHES=PASS`. Publisher commit `7d8333144ca69ffbafbb9f82584734abb736ff19`; result publication exit 0.
- Active validation is now #519 at exact pushed head `95523b85006332a1325cbaa9467198d59f434176`. The previous exact-head run at parent c9e72e8 is successful but does not validate the documentation-only new tip. The legacy `scripts/owner_quality_validation.sh` is hard-coded to the completed #521 branch; do not run it. Run the dedicated Q_t label test on this exact head, then use `VM_MAIN_RUNNER_OVERRIDE=scripts/run_tests.sh bash scripts/vm_test.sh --no-merge main w2/qt-evaluator-post-collection-fixes-20261228` with independent prechecks and publish to worker-1 `VM Results W1.txt`.
- Full main and candidate-green is established for PR #521 only; do not infer #519 or #495 acceptance from that result.

## Identity ref cleanup
- Retired `ai/member/worker-2` identity ref still exists at SHA `0683dc1adfe96d93acb36bafb64b5dd329b70ae3`. Research lead preserved the audit in `ai/team:archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md` and explicitly authorised deleting only this identity ref.
- GitHub connector has no remote-ref deletion operation. Owner may delete that one identity ref from the authenticated checkout after verifying its exact SHA. Preserve every `w2/*` task branch.

## Queue and safety
- #519 / issue #514 is next; #495 follows on the #519 workstream. #510 / #507 remains PARKED until #495 disposition and explicit research-lead release. #484 follows #495/#507. #327 follows #523 disposition. #335 and #359 remain deferred.
- Issue #94 remains OPEN / NOT ACCEPTED. No owner-data access, market-data selection/replay, backfill, training, calibration fitting, promotion, testnet or live activity.
- The `src/crypto_trader/`, `tests/` and `scripts/` directory reorganisation remains post-queue only.
