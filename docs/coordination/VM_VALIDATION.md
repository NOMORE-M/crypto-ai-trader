# VMware Validation and Report Publication

This document contains the full owner-run validation/publishing protocol formerly embedded in `AGENTS.md` Section 5. The short permanent rules remain in `AGENTS.md`; read this longer procedure only when an owner-run test invocation or result publication is required.

## 5. THE OWNER'S TEST COMMAND

Give the owner exactly one fenced block. Its first line is `clear`. Run it
at the existing interactive prompt inside the owner's current tmux pane.
Do not use `set -e`, `exit`, `exec`, `logout` or a status-propagating
pipeline. Capture test and publication exit codes separately; a successful
publisher must never relabel failed tests as green.

PR #518 has merged the report publisher onto `main`; do not extract it from
the retired `w1/vm-results-publisher-20261228` branch. The W1/W2 report filenames remain for existing evidence compatibility, not separate worker ownership. Use the publisher and
its regression harness directly from the freshly pulled `main`. Validate `main` plus the branch named by the live sole-worker `STATE.json`. The command fetches `ai/member/worker-1` and discovers exactly one active implementation branch; queued PRs are not added or tested as parallel work. Always use `--no-merge`.

```
clear
VM_LOG="/tmp/vm_test.log"
VM_RAW_LOG="/tmp/vm_test.raw.log"
PRECHECK_LOG="/tmp/vm_publisher_precheck.log"
SHELL_CHECK_STATUS="PASS"
PUBLISH_EXIT="NOT_RUN"
VM_TEST_EXIT="NOT_RUN"
MAIN_SHA=""
VM_BRANCHES=()
if git switch main && git pull --ff-only origin main && git fetch origin; then
  MAIN_SHA="$(git rev-parse HEAD)"
  VM_BRANCHES=(main)
  if git fetch origin +refs/heads/ai/member/worker-1:refs/remotes/origin/ai/member/worker-1; then
    TASK_STATE="$(git show origin/ai/member/worker-1:STATE.json)" || TASK_STATE=""
    TASK_BRANCH="$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("active_work_branch") or "")' <<< "$TASK_STATE")"
    TASK_STATE_SHA="$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("active_head_sha") or "")' <<< "$TASK_STATE")"
    if [[ -z "$TASK_BRANCH" || -z "$TASK_STATE_SHA" ]]; then
      printf 'VM_WORKER_STATE=FAIL:missing_active_branch_or_sha\\n'
      SHELL_CHECK_STATUS="FAIL"
    else
      TASK_REF_OUTPUT="$(git ls-remote --exit-code --heads origin "refs/heads/$TASK_BRANCH" 2>/dev/null)"
      TASK_REF_EXIT=$?
      TASK_REMOTE_SHA="$(awk 'NR == 1 {print $1}' <<< "$TASK_REF_OUTPUT")"
      TASK_ID="${TASK_BRANCH//[^A-Za-z0-9]/_}"
      if [[ "$TASK_REF_EXIT" -eq 0 && -n "$TASK_REMOTE_SHA" && "$TASK_REMOTE_SHA" == "$TASK_STATE_SHA" ]]; then
        VM_BRANCHES+=("$TASK_BRANCH")
        printf 'VM_ACTIVE_WORKER_BRANCH=%s\\n' "$TASK_BRANCH"
        printf 'VM_ACTIVE_WORKER_SHA=%s\\n' "$TASK_REMOTE_SHA"
        printf 'VM_BRANCH_REF_%s=PASS\\n' "$TASK_ID"
      else
        printf 'VM_BRANCH_REF_%s=FAIL:state_sha:%s:remote_sha:%s:ls_remote_exit:%s\\n' "$TASK_ID" "$TASK_STATE_SHA" "$TASK_REMOTE_SHA" "$TASK_REF_EXIT"
        SHELL_CHECK_STATUS="FAIL"
      fi
    fi
  else
    printf 'VM_WORKER_STATE_FETCH=FAIL\\n'
    SHELL_CHECK_STATUS="FAIL"
  fi
  : > "$PRECHECK_LOG"
  printf 'PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS\n' >> "$PRECHECK_LOG"
  run_precheck() {
    local stage="$1"
    shift
    if "$@"; then
      printf 'PUBLISHER_PRECHECK_STAGE_%s=PASS\n' "$stage" >> "$PRECHECK_LOG"
    else
      CHECK_EXIT=$?
      printf 'PUBLISHER_PRECHECK_STAGE_%s=FAIL:exit_code:%s\n' "$stage" "$CHECK_EXIT" >> "$PRECHECK_LOG"
      SHELL_CHECK_STATUS="FAIL"
    fi
  }
  run_precheck BASH_N_RUN_TESTS bash -n scripts/run_tests.sh
  run_precheck BASH_N_VM_TEST bash -n scripts/vm_test.sh
  run_precheck BASH_N_FAIL_CLOSED_HARNESS bash -n scripts/test_run_tests_fail_closed.sh
  run_precheck BASH_N_PUBLISHER bash -n scripts/publish_vm_results.sh
  run_precheck BASH_N_PUBLISHER_HARNESS bash -n scripts/test_publish_vm_results.sh
  run_precheck FAIL_CLOSED_HARNESS bash scripts/test_run_tests_fail_closed.sh
  run_precheck PUBLISHER_HARNESS bash scripts/test_publish_vm_results.sh
  printf -v VM_COMMAND '%q ' bash scripts/vm_test.sh --no-merge "${VM_BRANCHES[@]}"
  VM_COMMAND="${VM_COMMAND% }"

  if [[ "$SHELL_CHECK_STATUS" == "PASS" ]]; then
    if bash scripts/vm_test.sh --no-merge "${VM_BRANCHES[@]}" > "$VM_RAW_LOG" 2>&1; then
      VM_TEST_EXIT=0
    else VM_TEST_EXIT=$?
    fi
    cat "$PRECHECK_LOG" "$VM_RAW_LOG" > "$VM_LOG"
  else
    VM_TEST_EXIT=126
    {
      cat "$PRECHECK_LOG"
      printf 'SHELL_CHECKS=FAIL\n'
      printf 'VM_TEST_NOT_STARTED=precheck_failure\n'
      printf 'VM_COMMAND=%s\n' "$VM_COMMAND"
    } > "$VM_LOG"
  fi

  if bash scripts/publish_vm_results.sh --log "$VM_LOG" --test-exit "$VM_TEST_EXIT" --main-sha "$MAIN_SHA" --command "$VM_COMMAND" --precheck-status "$SHELL_CHECK_STATUS"; then
    PUBLISH_EXIT=0
  else PUBLISH_EXIT=$?
  fi
  grep -E '^(PASS:|FAIL:|ALL_BRANCHES=)' "$VM_LOG" || true
  printf 'VM_TEST_EXIT=%s\n' "$VM_TEST_EXIT"
  printf 'RESULTS_PUBLISH_EXIT=%s\n' "$PUBLISH_EXIT"
  printf 'SHELL_CHECK_STATUS=%s\n' "$SHELL_CHECK_STATUS"
  printf 'Full VM log retained at %s\n' "$VM_LOG"
  printf 'Publisher prechecks retained at %s\n' "$PRECHECK_LOG"
else
  printf 'GIT_SYNC_FAILED=1; VMware and publication were not started.\n'
fi
```

The publisher appends shared `main` evidence to both legacy report files, routes `w1/*` branches to `VM Results W1.txt`, and routes `w2/*` branches to `VM Results W2.txt`. The sole implementation worker owns and reads both files; the split is retained only for historical branch-family compatibility.
The `vm-results` branch is an orphaned report-only branch whose entire tree
contains exactly those two files. Each new publisher commit stages and changes
only those two paths; the full VM log remains under `/tmp` and is never pushed.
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

The sole worker fetches `origin/vm-results` and consumes both named reports as one evidence set.
Reject missing, stale, wrong-branch or wrong-SHA results. Accept a branch
record only when EXPECTED_SHA equals ACTUAL_SHA and the current remote branch
head, FINAL_BRANCH_RESULT=PASS, and ALL_STAGES=PASS.

A fully green test run still requires exact `PASS:` lines and
`ALL_BRANCHES=PASS`. This transport cleanup does not authorize data capture,
training, promotion, testnet, live activity or weakening the fail-closed test
gates.



