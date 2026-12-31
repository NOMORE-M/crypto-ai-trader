# Sole Implementation Worker Handoff

## Active task
PR #521 — `w1/early-warning-actionability-scorecard-20261228`
- Current remote PR head: `eea25141f86b23bbb3c66231042b9dc02ab86286`.
- Validated code head: `8224f473933bff47632a22cab4c6b1de5052e4d9`; the only subsequent commit changes the README programme-status block.
- Current main / PR base: `5983c2c23115a816efbf48e306c6a85da7785dea`.
- Compare: 386 commits ahead / 0 behind; main is an ancestor of current head.
- PR #521 is OPEN / DRAFT / NOT ACCEPTED and has `money-path` label. Issue #487 remains OPEN. No merge or progression to #519.
- Worker-1 is the sole implementation worker. Follow the live `ai/team:QUEUE.md` sequence.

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
- Latest W1 `vm-results` report remains stale run `20261230T195025Z-35749`, tested SHA `bc67de93a55ddb1e1ce40f287b2a254ddcbf339b` against main `5983c2c...`; do not reuse it.
- No exact-head VMware report exists for `eea251...`.
- The exact owner wrapper `scripts/owner_quality_validation.sh` checks local branch/HEAD, fetches main/worker remote refs, requires remote main to be an ancestor of candidate SHA, syntax-checks scripts and runs fail-closed/publisher harnesses. It runs `scripts/vm_test.sh --no-merge main <worker branch>` with the candidate fail-closed runner and its paired harness applied to main, then candidate branch-local runner. It compares the tested main/worker SHAs against the precheck pins and sets test exit to failure if either ref moves. It publishes only W1's report and captures test/publisher exits separately.
- **Owner action now required:** from the existing authenticated checkout, local branch must be `w1/early-warning-actionability-scorecard-20261228` and local HEAD must equal `eea25141f86b23bbb3c66231042b9dc02ab86286`; remote main must still equal `5983c2c23115a816efbf48e306c6a85da7785dea`. Run `clear` then `bash scripts/owner_quality_validation.sh` in the existing tmux pane as described in `docs/coordination/VM_VALIDATION.md`. The wrapper stops/fails closed if the refs no longer meet the preconditions.
- Inspect current `VM Results W1.txt` and owner-local logs. Require expected=actual/current remote SHA, `ALL_BRANCHES=PASS` and every required main/candidate stage PASS. A passing publisher only records results; it does not convert failed tests to PASS.

## Identity ref cleanup
- Retired `ai/member/worker-2` identity ref still exists at SHA `0683dc1adfe96d93acb36bafb64b5dd329b70ae3`. Research lead preserved the audit in `ai/team:archive/WORKER_IDENTITY_CONSOLIDATION_20261231.md` and explicitly authorised deleting only this identity ref.
- GitHub connector has no remote-ref deletion operation. Owner may delete that one identity ref from the authenticated checkout after verifying its exact SHA. Preserve every `w2/*` task branch.

## Queue and safety
- #519 / issue #514 is next; #495 follows on the #519 workstream. #510 / #507 remains PARKED until #495 disposition and explicit research-lead release. #484 follows #495/#507. #327 follows #523 disposition. #335 and #359 remain deferred.
- Issue #94 remains OPEN / NOT ACCEPTED. No owner-data access, market-data selection/replay, backfill, training, calibration fitting, promotion, testnet or live activity.
- The `src/crypto_trader/`, `tests/` and `scripts/` directory reorganisation remains post-queue only.
