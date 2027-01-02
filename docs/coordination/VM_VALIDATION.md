# VMware Validation and Report Publication

This document contains the full owner-run validation/publishing protocol formerly embedded in `AGENTS.md` Section 5. The short permanent rules remain in `AGENTS.md`; read this longer procedure only when an owner-run test invocation or result publication is required.

## Owner VMware validation command

Give the owner exactly one fenced block. Its first line is `clear`. Run it
at the existing interactive prompt inside the owner's current tmux pane.
Do not use `set -e`, `exit`, `exec`, `logout` or a status-propagating
pipeline. Capture test and publication exit codes separately; a successful
publisher must never relabel failed tests as green.

For a task PR, run the exact current `main` ref and exact task branch in
validation-only mode. Substitute the branch from the live PR and member
`STATE.json`; refresh the current main SHA immediately before running.

For future tasks, replace the literal placeholder `BRANCH="worker/your-exact-task-slug"`
with the exact approved task branch from the live PR and member state. The
block below shows the current PR #530 value. The candidate runner also detects
the pre-migration layout on `main`: it scans the existing shell paths and runs
the legacy `scripts/test_*.sh` harnesses there, while the candidate uses
`tests/shell/`.

Run from the local task-branch checkout (`worker/repo-layout-cleanup-20270102` for PR #530), not from `main`: the validator entrypoint and base-runner bridge are read from the candidate checkout while the orchestrator tests both refs in detached worktrees. Do not reset, clean, stash or overwrite the checkout; stop if it cannot be switched to the task branch without touching local files.

```bash
clear
BRANCH="worker/repo-layout-cleanup-20270102"
STOP=0
if ! git fetch origin "refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"; then
    echo "STOP: unable to fetch exact task branch; no checkout changes made."
    STOP=1
fi
if [[ "$STOP" -eq 0 ]]; then
    if git show-ref --verify --quiet "refs/heads/$BRANCH"; then
        if ! git switch "$BRANCH"; then
            echo "STOP: Git refused to switch to the task branch; no reset/clean/stash attempted."
            STOP=1
        fi
    elif ! git switch --track "origin/$BRANCH"; then
        echo "STOP: could not create a local tracking branch; no reset/clean/stash attempted."
        STOP=1
    fi
fi
if [[ "$STOP" -eq 0 ]] && ! git pull --ff-only origin "$BRANCH"; then
    echo "STOP: task checkout cannot be fast-forwarded safely; no history rewrite attempted."
    STOP=1
fi
if [[ "$STOP" -eq 0 ]]; then
    LOCAL_SHA="$(git rev-parse HEAD)"
    REMOTE_SHA="$(git rev-parse "refs/remotes/origin/$BRANCH")"
    if [[ "$LOCAL_SHA" != "$REMOTE_SHA" ]]; then
        echo "STOP: local task checkout does not equal the exact remote head."
        printf 'LOCAL_SHA=%s REMOTE_SHA=%s\n' "$LOCAL_SHA" "$REMOTE_SHA"
        STOP=1
    fi
fi
if [[ "$STOP" -eq 0 ]]; then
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
    printf 'VM_TEST_EXIT=%s RESULTS_PUBLISH_EXIT=%s\n' "$VM_TEST_EXIT" "$PUBLISH_EXIT"
else
    echo "VALIDATION=NOT_RUN"
fi
```

The base ref uses the same single candidate runner because pre-merge `main`
still has the old path. The candidate ref uses its own
`scripts/validation/run_tests.sh`. Both execute in isolated detached worktrees.
The validation command does not merge or delete branches. The separate
publisher records both PASS and FAIL results; publisher success never changes
a failed test into a pass. The temporary log remains under `/tmp`.

For the pre-migration `main` ref only, the runner skips the legacy publisher
harness because its final assertion pins a retired owner-validation wrapper
and an obsolete runbook heading. The base still runs Ruff, mypy, full pytest,
shell syntax, runner regression and cleanup regression. The migrated candidate
runs the complete replacement publisher regression under `tests/shell/`.

Acceptance requires exact EXPECTED/ACTUAL SHA equality, a `PASS:` line for
both `main` and the candidate, `ALL_BRANCHES=PASS`, and a successful report
publication. Preserve and review the full output. Do not use a separate
branch-pinned validation wrapper.

There is one implementation worker. When `scripts/validation/publish_vm_results.sh` is
run after validation, it appends `main` plus the selected task-branch records
to `VM Results W1.txt` only. The legacy `VM Results W2.txt` remains present
and byte-for-byte unchanged as historical evidence. The `vm-results` branch
is an orphaned report-only branch whose tree contains exactly those two files.
Each publisher commit stages and pushes only `VM Results W1.txt`; full VM logs
stay under `/tmp` and are never pushed.
The publisher fetches only the `vm-results` ref, safely accepts its one-time
root rewrite, and uses a normal non-force push with bounded retry on a race.
Test status and publication status remain independent:
- `ALL_BRANCHES=FAIL` with `RESULTS_PUBLISH=PASS` means the failure was
  successfully recorded; it is not a test PASS.
- `RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED` means publication failed.
  The publisher prints the local report directory and full log path.
- A moved report ref is handled by bounded fetch/rebuild retry. Prior records
  are preserved; no report is overwritten.
- `/tmp/vm_test.log` and `/tmp/vm_test.raw.log` are retained, and the
  publisher copies local report outputs into a unique
  `/tmp/crypto-ai-trader-vm-results/<run-id>/` directory.

The sole worker fetches `origin/vm-results` and may read both legacy files to
reconcile prior evidence. New results are recorded only in `VM Results W1.txt`;
`VM Results W2.txt` is read-only historical context. Reject missing, stale,
wrong-branch or wrong-SHA results. Accept a branch record only when
EXPECTED_SHA equals ACTUAL_SHA and the current remote branch head,
FINAL_BRANCH_RESULT=PASS, and ALL_STAGES=PASS.

A fully green test run still requires exact `PASS:` lines and
`ALL_BRANCHES=PASS`. This transport cleanup does not authorize data capture,
training, promotion, testnet, live activity or weakening the fail-closed test
gates.



