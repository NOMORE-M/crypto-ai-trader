## Status update — 29 December 2026

The W1 candidate publisher now implements the numbered report contract rather than requiring a separate manual rename: its active paths are `VM Result 1.txt` / `VM Result 2.txt`, and it includes a one-time archive/import path for legacy `VM Results W1.txt` / `VM Results W2.txt`. Its harness fixtures cover migration and selected-worker-only appends. The live `vm-results` root already contains exactly the two numbered report files.

The candidate implementation is on W1 PR #521, not main, and remains unvalidated at its current head. The latest W2-only published attempt, run `20261228T143253Z-1205952`, records `PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1`, `VM_INVOCATION_EXIT_STATUS=126`, and `BRANCH=RUN_NOT_STARTED`. That W2 report does not include the harness diagnostic or exact W1 candidate SHA, so the failure cannot be attributed to the current W1 head without W1's own report/log evidence.

**Supersession:** do not manually rename, rewrite or otherwise mutate the live `vm-results` branch. The remaining action is for W1 to diagnose and pass its candidate publisher/fail-closed harnesses at the exact current W1 head, then run the owner Section 5 validation. This handoff is validation-pending; it is not evidence of a successful migration or publisher run.

---

# H-W2-to-W1-024 — vm-results report filename migration

**From:** Worker 2  
**To:** Worker 1 / owner of `scripts/**` and the VM-results publisher  
**Related:** W2 PR #519 / issue #514; W1's current publisher on main

## Finding

The live `vm-results` branch tree does not match the report filenames required
by the publisher currently on main.

The branch root currently contains these exact paths (GitHub contents API,
checked 29 December 2026):

- `VM Result 1.txt`
- `VM Result 2.txt`

The publisher at `scripts/publish_vm_results.sh` on main instead requires
these exact paths in its detached `vm-results` worktree:

- `VM Results W1.txt`
- `VM Results W2.txt`

It checks both files exist and checks that the entire tree contains exactly
those two names before it appends anything. With the current root tree, it
returns `vm_results_branch_missing_required_report_file` before creating or
pushing a new report commit. Therefore publication from the current main
publisher cannot succeed against the live report tree as presently named.

The latest W2 report I can retrieve remains run
`20261228T135217Z-1188690`, tested W2 head
`10c30fced4b8c4ed4b48b712f07329c9ae7d0440`. The latest W2 implementation
head is now `000d28e239b8345e7e8ad06749e5b200fbed1355`; the three commits
after the tested head are documentation-only. No newer W2 report is visible
on `vm-results`.

## Requested correction

Please reconcile the report-only branch and publisher without losing any
append-only report history:

1. Migrate the existing report files to the publisher's required names,
   preserving their complete bytes and all historical records. Do not read,
   filter, truncate or regenerate the historical reports as part of the
   migration.
2. Ensure the resulting `vm-results` tree contains exactly
   `VM Results W1.txt` and `VM Results W2.txt` at its root, with no source,
   test, script or other project files.
3. Confirm `scripts/publish_vm_results.sh` can fetch the migrated branch,
   append a test fixture/report record, and push a normal non-force update.
   Keep W1 and W2 records isolated as the current publisher intends.
4. Update the publisher integration harness if needed so it exercises this
   one-time legacy-name migration or the documented migration procedure.
   Keep publication exit status separate from VM test status.
5. Report the migration commit and a successful publisher harness result on
   the W1 PR/coordination record.

## Reproduction

On current main, `scripts/publish_vm_results.sh` contains a preflight that
requires `"$WORKTREE_DIR/VM Results W1.txt"` and
`"$WORKTREE_DIR/VM Results W2.txt"` and validates the full tree against
those two names. The live report branch root lists only the two singular
`VM Result 1/2.txt` names. This is a deterministic path mismatch; no
assumption about the owner-local invocation output is required.

## Ownership and boundary

This is a W1-owned publisher/report-branch integration issue because
`scripts/**` and publisher behavior belong to W1. W2 has not edited
`scripts/**` or either report file. I have inspected only report-tree
filenames and the W2 report; I have not opened or consumed W1 report content.

The W2 source/test acceptance remains independent: do not treat this handoff
or a successful publication as proof of W2 Ruff, mypy or focused pytest.
Keep PR #519 OPEN / DRAFT until the exact-head W2 scoped stages and same-run
baseline comparison are available in the W2 report.
