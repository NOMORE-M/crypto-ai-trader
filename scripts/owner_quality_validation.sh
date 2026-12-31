#!/usr/bin/env bash
# One-command exact-head VMware validation and vm-results publication for #521.
# Test and publisher exits remain independent; this wrapper never merges.
set -uo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"
if [[ -z "$REPO_ROOT" ]]; then
    echo "QUALITY_VALIDATION=FAIL:not_in_git_repository"
    false
else
    cd "$REPO_ROOT" || false

    BRANCH="w1/early-warning-actionability-scorecard-20261228"
    LOCAL_BRANCH="$(git branch --show-current)"
    EXPECTED_SHA="$(git rev-parse HEAD 2>/dev/null)"
    RUN_ID="$(date -u '+%Y%m%dT%H%M%SZ')-$$"
    LOG_ROOT="${TMPDIR:-/tmp}/w1-quality-validation/$RUN_ID"
    mkdir -p "$LOG_ROOT"

    VM_LOG="$LOG_ROOT/vm_test.log"
    VM_RAW_LOG="$LOG_ROOT/vm_test.raw.log"
    PRECHECK_LOG="$LOG_ROOT/prechecks.log"
    : > "$PRECHECK_LOG"

    SHELL_CHECK_STATUS="PASS"
    VM_TEST_EXIT=126
    PUBLISH_EXIT=2
    REMOTE_MAIN_SHA=""
    REMOTE_BRANCH_SHA=""

    record_precheck() {
        printf 'PUBLISHER_PRECHECK_STAGE_%s=%s\n' "$1" "$2" >> "$PRECHECK_LOG"
    }

    run_precheck() {
        local stage="$1"
        shift
        if "$@"; then
            record_precheck "$stage" "PASS"
        else
            local check_exit=$?
            record_precheck "$stage" "FAIL:exit_code:$check_exit"
            SHELL_CHECK_STATUS="FAIL"
        fi
    }

    if [[ "$LOCAL_BRANCH" != "$BRANCH" ]]; then
        record_precheck "ACTIVE_BRANCH" "FAIL:expected_$BRANCH-got_${LOCAL_BRANCH:-detached}"
        SHELL_CHECK_STATUS="FAIL"
    else
        record_precheck "ACTIVE_BRANCH" "PASS"
    fi

    if [[ -n "$EXPECTED_SHA" ]]; then
        record_precheck "LOCAL_HEAD" "PASS:$EXPECTED_SHA"
    else
        record_precheck "LOCAL_HEAD" "FAIL:unresolved"
        SHELL_CHECK_STATUS="FAIL"
    fi

    if git diff --quiet && git diff --cached --quiet; then
        record_precheck "TRACKED_WORKTREE" "PASS"
    else
        record_precheck "TRACKED_WORKTREE" "FAIL:tracked_changes_present"
        SHELL_CHECK_STATUS="FAIL"
    fi

    if git fetch --no-tags origin main "$BRANCH"; then
        record_precheck "REMOTE_REFS_FETCH" "PASS"
    else
        record_precheck "REMOTE_REFS_FETCH" "FAIL"
        SHELL_CHECK_STATUS="FAIL"
    fi

    MAIN_REF_OUTPUT="$(git ls-remote --exit-code --heads origin refs/heads/main 2>/dev/null)"
    MAIN_REF_EXIT=$?
    REMOTE_MAIN_SHA="$(awk 'NR == 1 {print $1}' <<< "$MAIN_REF_OUTPUT")"
    if [[ "$MAIN_REF_EXIT" -eq 0 && "$REMOTE_MAIN_SHA" =~ ^[0-9a-f]{40}$ ]]; then
        record_precheck "REMOTE_MAIN_REF" "PASS:$REMOTE_MAIN_SHA"
    else
        record_precheck "REMOTE_MAIN_REF" "FAIL:ls_remote_exit_$MAIN_REF_EXIT"
        SHELL_CHECK_STATUS="FAIL"
    fi

    BRANCH_REF_OUTPUT="$(git ls-remote --exit-code --heads origin "refs/heads/$BRANCH" 2>/dev/null)"
    BRANCH_REF_EXIT=$?
    REMOTE_BRANCH_SHA="$(awk 'NR == 1 {print $1}' <<< "$BRANCH_REF_OUTPUT")"
    if [[ "$BRANCH_REF_EXIT" -eq 0 && "$REMOTE_BRANCH_SHA" == "$EXPECTED_SHA" ]]; then
        record_precheck "REMOTE_WORKER_REF" "PASS:$REMOTE_BRANCH_SHA"
    else
        record_precheck "REMOTE_WORKER_REF" "FAIL:expected_$EXPECTED_SHA-got_${REMOTE_BRANCH_SHA:-absent}"
        SHELL_CHECK_STATUS="FAIL"
    fi

    if [[ "$REMOTE_MAIN_SHA" =~ ^[0-9a-f]{40}$ &&
          "$EXPECTED_SHA" =~ ^[0-9a-f]{40}$ ]] &&
       git merge-base --is-ancestor "$REMOTE_MAIN_SHA" "$EXPECTED_SHA"; then
        record_precheck "WORKER_CONTAINS_CURRENT_MAIN" "PASS:$REMOTE_MAIN_SHA"
    else
        record_precheck "WORKER_CONTAINS_CURRENT_MAIN" "FAIL:worker_is_behind_or_main_unavailable"
        SHELL_CHECK_STATUS="FAIL"
    fi

    run_precheck BASH_N_RUN_TESTS bash -n scripts/run_tests.sh
    run_precheck BASH_N_OWNER_QUALITY_VALIDATION bash -n scripts/owner_quality_validation.sh
    run_precheck BASH_N_VM_TEST bash -n scripts/vm_test.sh
    run_precheck BASH_N_FAIL_CLOSED_HARNESS bash -n scripts/test_run_tests_fail_closed.sh
    run_precheck BASH_N_PUBLISHER bash -n scripts/publish_vm_results.sh
    run_precheck BASH_N_PUBLISHER_HARNESS bash -n scripts/test_publish_vm_results.sh
    run_precheck FAIL_CLOSED_HARNESS bash scripts/test_run_tests_fail_closed.sh
    run_precheck PUBLISHER_HARNESS bash scripts/test_publish_vm_results.sh

    VM_COMMAND='VM_MAIN_RUNNER_OVERRIDE=scripts/run_tests.sh bash scripts/vm_test.sh --no-merge main w1/early-warning-actionability-scorecard-20261228'

    if [[ "$SHELL_CHECK_STATUS" == "PASS" ]]; then
        if VM_MAIN_RUNNER_OVERRIDE="scripts/run_tests.sh" bash scripts/vm_test.sh --no-merge main "$BRANCH" > "$VM_RAW_LOG" 2>&1; then
            VM_TEST_EXIT=0
        else
            VM_TEST_EXIT=$?
        fi
        MAIN_TEST_SHA="$(awk '
            /^===== main =====$/ { in_main=1; next }
            in_main && /^EXPECTED=/ { sub(/^EXPECTED=/, ""); print; exit }
        ' "$VM_RAW_LOG")"
        BRANCH_TEST_SHA="$(awk -v branch="$BRANCH" '
            $0 == "===== " branch " =====" { in_branch=1; next }
            in_branch && /^EXPECTED=/ { sub(/^EXPECTED=/, ""); print; exit }
        ' "$VM_RAW_LOG")"
        if [[ "$MAIN_TEST_SHA" != "$REMOTE_MAIN_SHA" ]]; then
            printf 'VM_MAIN_REF_MOVED=expected_%s-tested_%s\\n' "$REMOTE_MAIN_SHA" "${MAIN_TEST_SHA:-unknown}" >> "$VM_RAW_LOG"
            VM_TEST_EXIT=1
        fi
        if [[ "$BRANCH_TEST_SHA" != "$EXPECTED_SHA" ]]; then
            printf 'VM_WORKER_REF_MOVED=expected_%s-tested_%s\\n' "$EXPECTED_SHA" "${BRANCH_TEST_SHA:-unknown}" >> "$VM_RAW_LOG"
            VM_TEST_EXIT=1
        fi
        {
            cat "$PRECHECK_LOG"
            cat "$VM_RAW_LOG"
        } > "$VM_LOG"
    else
        {
            cat "$PRECHECK_LOG"
            printf 'SHELL_CHECKS=FAIL\n'
            printf 'VM_TEST_NOT_STARTED=precheck_failure\n'
            printf 'VM_COMMAND=%s\n' "$VM_COMMAND"
            printf '===== main =====\nEXPECTED=%s\nACTUAL=not-tested\nFAIL: main at not-tested\n' "${REMOTE_MAIN_SHA:-unknown}"
            printf '===== %s =====\nEXPECTED=%s\nACTUAL=not-tested\nFAIL: %s at not-tested\n' "$BRANCH" "$EXPECTED_SHA" "$BRANCH"
            printf 'ALL_BRANCHES=FAIL\n'
        } > "$VM_LOG"
        MAIN_TEST_SHA="$REMOTE_MAIN_SHA"
    fi

    if [[ "${MAIN_TEST_SHA:-}" =~ ^[0-9a-f]{40}$ ]]; then
        if bash scripts/publish_vm_results.sh \
            --log "$VM_LOG" \
            --test-exit "$VM_TEST_EXIT" \
            --main-sha "$MAIN_TEST_SHA" \
            --command "$VM_COMMAND" \
            --precheck-status "$SHELL_CHECK_STATUS"; then
            PUBLISH_EXIT=0
        else
            PUBLISH_EXIT=$?
        fi
    else
        printf 'RESULTS_PUBLISH=NOT_RUN\nRESULTS_PUBLISH_DETAIL=main_sha_unavailable\n'
    fi

    grep -E '^(PASS:|FAIL:|ALL_BRANCHES=)' "$VM_LOG" | tail -n 8 || true
    printf 'QUALITY_VALIDATION_BRANCH=%s\n' "$BRANCH"
    printf 'QUALITY_VALIDATION_SHA=%s\n' "$EXPECTED_SHA"
    printf 'VM_TEST_EXIT=%s\n' "$VM_TEST_EXIT"
    printf 'RESULTS_PUBLISH_EXIT=%s\n' "$PUBLISH_EXIT"
    printf 'SHELL_CHECK_STATUS=%s\n' "$SHELL_CHECK_STATUS"
    printf 'QUALITY_VALIDATION_LOG_DIR=%s\n' "$LOG_ROOT"
    [[ "$VM_TEST_EXIT" -eq 0 && "$PUBLISH_EXIT" -eq 0 ]]
fi
