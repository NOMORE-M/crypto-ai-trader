#!/usr/bin/env bash
# Deterministic stub-based regression tests for scripts/run_tests.sh.
set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
RUNNER_SOURCE="$SCRIPT_DIR/run_tests.sh"
SELF_SOURCE="$SCRIPT_DIR/test_run_tests_fail_closed.sh"
if [[ ! -f "$RUNNER_SOURCE" ]]; then
    printf 'FAIL: runner_missing:%s\n' "$RUNNER_SOURCE" >&2
    exit 1
fi

TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/run-tests-fail-closed.XXXXXX")"
trap 'rm -rf "$TMP_ROOT"' EXIT

fail() {
    printf 'FAIL: %s\n' "$1" >&2
    exit 1
}

assert_contains() {
    local file="$1"
    local expected="$2"
    grep -Fq -- "$expected" "$file" || fail "missing_output:$expected"
}

assert_log_contains() {
    local file="$1"
    local expected="$2"
    grep -Fq -- "$expected" "$file" || fail "missing_invocation:$expected"
}

make_case() {
    local name="$1"
    local quote_pilot="$2"
    CASE_ROOT="$TMP_ROOT/$name"
    CASE_REPO="$CASE_ROOT/repo"
    CASE_BIN="$CASE_ROOT/bin"
    CASE_LOG="$CASE_ROOT/commands.log"
    CASE_OUTPUT="$CASE_ROOT/runner.log"
    mkdir -p "$CASE_REPO/scripts" "$CASE_BIN"
    cp "$RUNNER_SOURCE" "$CASE_REPO/scripts/run_tests.sh"
    cp "$SELF_SOURCE" "$CASE_REPO/scripts/test_run_tests_fail_closed.sh"

    if [[ "$quote_pilot" == "present" ]]; then
        : > "$CASE_REPO/scripts/quote_pilot_report.py"
        : > "$CASE_REPO/scripts/test_quote_pilot_report.py"
    fi
    if [[ "${3:-absent}" == "present" ]]; then
        : > "$CASE_REPO/scripts/qt_actionability_scorecard.py"
        : > "$CASE_REPO/scripts/test_qt_actionability_scorecard.py"
    fi
    if [[ "${4:-absent}" == "present" ]]; then
        mkdir -p "$CASE_REPO/src/crypto_trader" "$CASE_REPO/tests"
        : > "$CASE_REPO/src/crypto_trader/early_warning_threshold.py"
        : > "$CASE_REPO/tests/test_early_warning_threshold.py"
    fi

    STUB="$CASE_BIN/stub-command"
    cat > "$STUB" <<'STUB'
#!/bin/bash
name="${0##*/}"
printf '%s %s\n' "$name" "$*" >> "${STUB_LOG:?}"
exit_code=0
case "$name" in
    python)
        if [[ "${1:-}" == "--version" ]]; then
            printf 'Python 3.12.0 (stub)\n'
        fi
        ;;
    ruff)
        case "$*" in
            "check .")
                exit_code="${STUB_REPO_RUFF_EXIT:-0}"
                ;;
            *"qt_actionability_scorecard.py"*)
                exit_code="${STUB_SCORECARD_RUFF_EXIT:-0}"
                ;;
            *"early_warning_threshold.py"*)
                exit_code="${STUB_THRESHOLD_RUFF_EXIT:-0}"
                ;;
            *"quote_pilot_report.py"*)
                exit_code="${STUB_QUOTE_RUFF_EXIT:-0}"
                ;;
        esac
        ;;
    mypy)
        case "$*" in
            *"qt_actionability_scorecard.py"*)
                exit_code="${STUB_SCORECARD_MYPY_EXIT:-0}"
                ;;
            *)
                exit_code="${STUB_MYPY_EXIT:-0}"
                ;;
        esac
        ;;
    pytest)
        case "$*" in
            *"--cov=crypto_trader"*)
                exit_code="${STUB_FULL_PYTEST_EXIT:-0}"
                ;;
            *"test_early_warning_threshold.py"*)
                exit_code="${STUB_THRESHOLD_PYTEST_EXIT:-0}"
                ;;
            *"test_qt_actionability_scorecard.py"*)
                exit_code="${STUB_SCORECARD_PYTEST_EXIT:-0}"
                ;;
            *"test_quote_pilot_report.py"*)
                exit_code="${STUB_QUOTE_PYTEST_EXIT:-0}"
                ;;
        esac
        ;;
esac
exit "$exit_code"
STUB
    chmod +x "$STUB"

    for command_name in python ruff mypy pytest; do
        ln -s "$STUB" "$CASE_BIN/$command_name"
    done
    rm -f "$CASE_BIN/dirname" "$CASE_BIN/env"
    ln -s "$(command -v dirname)" "$CASE_BIN/dirname"
    ln -s "$(command -v env)" "$CASE_BIN/env"
}

run_case() {
    local repo_ruff="$1"
    local mypy_status="$2"
    local full_pytest="$3"
    local quote_ruff="$4"
    local quote_pytest="$5"
    local remove_mypy="$6"

    if [[ "$remove_mypy" == "yes" ]]; then
        rm -f "$CASE_BIN/mypy"
    fi

    if REPO_ROOT="$CASE_REPO" \
        PATH="$CASE_BIN" \
        STUB_LOG="$CASE_LOG" \
        STUB_REPO_RUFF_EXIT="$repo_ruff" \
        STUB_MYPY_EXIT="$mypy_status" \
        STUB_SCORECARD_MYPY_EXIT="${7:-0}" \
        STUB_SCORECARD_PYTEST_EXIT="${8:-0}" \
        STUB_THRESHOLD_RUFF_EXIT="${9:-0}" \
        STUB_THRESHOLD_PYTEST_EXIT="${10:-0}" \
        STUB_FULL_PYTEST_EXIT="$full_pytest" \
        STUB_QUOTE_RUFF_EXIT="$quote_ruff" \
        STUB_QUOTE_PYTEST_EXIT="$quote_pytest" \
        RUNNER_STUB_TEST_MODE=1 \
        "$BASH" "$CASE_REPO/scripts/run_tests.sh" > "$CASE_OUTPUT" 2>&1
    then
        CASE_EXIT=0
    else
        CASE_EXIT=$?
    fi
}

# 1. A failing repository Ruff stage must not skip mypy/full pytest or be
#    overwritten by the later passing optional quote-pilot stages.
make_case "ruff-fails" "present"
run_case 7 0 0 0 0 no
[[ "$CASE_EXIT" -ne 0 ]] || fail "ruff_failure_was_masked"
assert_contains "$CASE_OUTPUT" "STAGE_REPOSITORY_RUFF=FAIL"
assert_contains "$CASE_OUTPUT" "RUN_STAGE_EXIT=REPOSITORY_RUFF EXIT_CODE=7"
assert_contains "$CASE_OUTPUT" "RUN_STAGE_EXIT=MYPY EXIT_CODE=0"
assert_contains "$CASE_OUTPUT" "STAGE_MYPY=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_FULL_PYTEST=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_QUOTE_PILOT_RUFF=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_QUOTE_PILOT_PYTEST=PASS"
assert_contains "$CASE_OUTPUT" "ALL_STAGES=FAIL"
assert_log_contains "$CASE_LOG" "ruff check ."
assert_log_contains "$CASE_LOG" "mypy "
assert_log_contains "$CASE_LOG" "pytest --cov=crypto_trader"
assert_log_contains "$CASE_LOG" "pytest scripts/test_quote_pilot_report.py"

# 2. Mypy failure must not prevent the full repository pytest stage.
make_case "mypy-fails" "absent"
run_case 0 5 0 0 0 no
[[ "$CASE_EXIT" -ne 0 ]] || fail "mypy_failure_was_masked"
assert_contains "$CASE_OUTPUT" "STAGE_MYPY=FAIL"
assert_contains "$CASE_OUTPUT" "STAGE_FULL_PYTEST=PASS"
assert_contains "$CASE_OUTPUT" "ALL_STAGES=FAIL"
assert_log_contains "$CASE_LOG" "pytest --cov=crypto_trader"

# 3. A failing full pytest stage must determine the aggregate result.
make_case "pytest-fails" "absent"
run_case 0 0 6 0 0 no
[[ "$CASE_EXIT" -ne 0 ]] || fail "full_pytest_failure_was_masked"
assert_contains "$CASE_OUTPUT" "STAGE_REPOSITORY_RUFF=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_MYPY=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_FULL_PYTEST=FAIL"
assert_contains "$CASE_OUTPUT" "ALL_STAGES=FAIL"

# 4. A fully passing set of required stages returns zero. Missing optional
#    quote-pilot and not-yet-present scorecard files are explicit SKIPs.
make_case "all-pass" "absent"
run_case 0 0 0 0 0 no
[[ "$CASE_EXIT" -eq 0 ]] || fail "all_pass_scenario_returned_failure"
assert_contains "$CASE_OUTPUT" "STAGE_ENV_PREFLIGHT=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_REPOSITORY_RUFF=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_MYPY=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_FULL_PYTEST=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_QUOTE_PILOT_RUFF=SKIP"
assert_contains "$CASE_OUTPUT" "STAGE_QUOTE_PILOT_PYTEST=SKIP"
assert_contains "$CASE_OUTPUT" "ALL_STAGES=PASS"

# 5. A required executable missing from PATH is a failure, not a SKIP, and
#    the other independent stages still execute.
make_case "mypy-missing" "absent"
run_case 0 0 0 0 0 yes
[[ "$CASE_EXIT" -ne 0 ]] || fail "missing_required_tool_was_not_failure"
assert_contains "$CASE_OUTPUT" "PREFLIGHT_COMMAND_mypy=MISSING"
assert_contains "$CASE_OUTPUT" "RUN_STAGE_EXIT=MYPY EXIT_CODE=127"
assert_contains "$CASE_OUTPUT" "STAGE_ENV_PREFLIGHT=FAIL"
assert_contains "$CASE_OUTPUT" "STAGE_MYPY=FAIL"
assert_contains "$CASE_OUTPUT" "missing_required_executable:mypy"
assert_contains "$CASE_OUTPUT" "STAGE_FULL_PYTEST=PASS"
assert_contains "$CASE_OUTPUT" "ALL_STAGES=FAIL"
assert_log_contains "$CASE_LOG" "pytest --cov=crypto_trader"

# 6. When the optional report suite exists, a lint failure is still fatal and
#    its pytest stage is independently invoked and reported.
make_case "quote-pilot-ruff-fails" "present"
run_case 0 0 0 9 0 no
[[ "$CASE_EXIT" -ne 0 ]] || fail "optional_quote_ruff_failure_was_masked"
assert_contains "$CASE_OUTPUT" "STAGE_QUOTE_PILOT_RUFF=FAIL"
assert_contains "$CASE_OUTPUT" "STAGE_QUOTE_PILOT_PYTEST=PASS"
assert_contains "$CASE_OUTPUT" "ALL_STAGES=FAIL"
assert_log_contains "$CASE_LOG" "pytest scripts/test_quote_pilot_report.py"

# 7. Optional quote-pilot pytest failures are also included in the aggregate.
make_case "quote-pilot-pytest-fails" "present"
run_case 0 0 0 0 8 no
[[ "$CASE_EXIT" -ne 0 ]] || fail "optional_quote_pytest_failure_was_masked"
assert_contains "$CASE_OUTPUT" "STAGE_QUOTE_PILOT_RUFF=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_QUOTE_PILOT_PYTEST=FAIL"
assert_contains "$CASE_OUTPUT" "ALL_STAGES=FAIL"

# The VMware wrapper must run the runner checked out inside each branch's
# detached worktree. Copying the invocation checkout's runner would test main
# while merely changing REPO_ROOT, which masked the original false green.
VM_TEST_SOURCE="$SCRIPT_DIR/vm_test.sh"
if [[ ! -f "$VM_TEST_SOURCE" ]]; then
    fail "vm_test_wrapper_missing"
fi
assert_contains "$VM_TEST_SOURCE" 'bash "$branch_runner" 2>&1 | tee "$log_file"'
assert_contains "$VM_TEST_SOURCE" 'branch_runner="$worktree_path/scripts/run_tests.sh"'
assert_contains "$VM_TEST_SOURCE" 'branch_runner="$VM_MAIN_RUNNER_OVERRIDE"'
assert_contains "$VM_TEST_SOURCE" 'branch_runner="$VM_BRANCH_RUNNER_OVERRIDE"'
assert_contains "$VM_TEST_SOURCE" 'RUNNER_OVERRIDE=main uses the candidate fail-closed runner.'
assert_contains "$VM_TEST_SOURCE" 'RUNNER_OVERRIDE=branch uses the candidate fail-closed runner for $branch.'
assert_contains "$VM_TEST_SOURCE" 'branch_runner="$worktree_path/scripts/run_tests.sh"'
assert_contains "$VM_TEST_SOURCE" 'test_exit="${PIPESTATUS[0]}"'
assert_contains "$VM_TEST_SOURCE" 'grep -Fxq "ALL_STAGES=PASS" "$log_file"'
assert_contains "$VM_TEST_SOURCE" 'git worktree add --detach "$worktree_path" "$remote_head"'
assert_contains "$RUNNER_SOURCE" 'FAIL_CLOSED_HARNESS="$SCRIPT_DIR/test_run_tests_fail_closed.sh"'
assert_contains "$RUNNER_SOURCE" 'run_stage "RUNNER_FAIL_CLOSED_REGRESSION" "bash" bash "$FAIL_CLOSED_HARNESS"'
if grep -Fq 'bash scripts/test_run_tests_fail_closed.sh' "$RUNNER_SOURCE"; then
    fail "runner_uses_source_worktree_fail_closed_harness_instead_of_its_paired_harness"
fi
if grep -Fq 'cp "$REPO_ROOT/scripts/run_tests.sh"' "$VM_TEST_SOURCE"; then
    fail "vm_test_wrapper_still_copies_invocation_runner"
fi

# The #521 validation wrapper must apply the candidate's full-repository
# fail-closed runner to main as well as testing the candidate's own runner.
OWNER_QUALITY_SOURCE="$SCRIPT_DIR/owner_quality_validation.sh"
if [[ ! -f "$OWNER_QUALITY_SOURCE" ]]; then
    fail "owner_quality_validation_wrapper_missing"
fi
assert_contains "$OWNER_QUALITY_SOURCE" "VM_COMMAND='VM_MAIN_RUNNER_OVERRIDE=scripts/run_tests.sh bash scripts/vm_test.sh --no-merge main w1/early-warning-actionability-scorecard-20261228'"
assert_contains "$OWNER_QUALITY_SOURCE" 'if VM_MAIN_RUNNER_OVERRIDE="scripts/run_tests.sh" bash scripts/vm_test.sh --no-merge main "$BRANCH"'
assert_contains "$OWNER_QUALITY_SOURCE" 'run_precheck BASH_N_OWNER_QUALITY_VALIDATION bash -n scripts/owner_quality_validation.sh'
assert_contains "$OWNER_QUALITY_SOURCE" 'git fetch --no-tags origin main "$BRANCH"'
assert_contains "$OWNER_QUALITY_SOURCE" 'git merge-base --is-ancestor "$REMOTE_MAIN_SHA" "$EXPECTED_SHA"'
assert_contains "$OWNER_QUALITY_SOURCE" 'record_precheck "WORKER_CONTAINS_CURRENT_MAIN" "PASS:$REMOTE_MAIN_SHA"'
assert_contains "$OWNER_QUALITY_SOURCE" 'VM_MAIN_REF_MOVED=expected_%s-tested_%s'
assert_contains "$OWNER_QUALITY_SOURCE" 'VM_WORKER_REF_MOVED=expected_%s-tested_%s'


# 8. The scorecard source has a separate mypy stage because the repository's
#    default mypy file list covers src/crypto_trader only.
make_case "scorecard-mypy-fails" "absent" "present"
run_case 0 0 0 0 0 no 9
[[ "$CASE_EXIT" -ne 0 ]] || fail "scorecard_mypy_failure_was_masked"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_RUFF=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_MYPY=FAIL"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_PYTEST=PASS"
assert_contains "$CASE_OUTPUT" "ALL_STAGES=FAIL"
assert_log_contains "$CASE_LOG" "mypy scripts/qt_actionability_scorecard.py"
assert_log_contains "$CASE_LOG" "pytest scripts/test_qt_actionability_scorecard.py"


# 9. The threshold source and its synthetic fixtures receive a dedicated
#    changed-file Ruff gate independent of unrelated repository lint debt.
make_case "threshold-ruff-fails" "absent" "present" "present"
run_case 0 0 0 0 0 no 0 0 9 0
[[ "$CASE_EXIT" -ne 0 ]] || fail "threshold_ruff_failure_was_masked"
assert_contains "$CASE_OUTPUT" "STAGE_THRESHOLD_RUFF=FAIL"
assert_contains "$CASE_OUTPUT" "STAGE_THRESHOLD_PYTEST=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_RUFF=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_MYPY=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_PYTEST=PASS"
assert_contains "$CASE_OUTPUT" "ALL_STAGES=FAIL"
assert_log_contains "$CASE_LOG" "ruff check src/crypto_trader/early_warning_threshold.py tests/test_early_warning_threshold.py"

# 10. The focused threshold pytest suite has its own independent failure gate.
make_case "threshold-pytest-fails" "absent" "present" "present"
run_case 0 0 0 0 0 no 0 0 0 9
[[ "$CASE_EXIT" -ne 0 ]] || fail "threshold_pytest_failure_was_masked"
assert_contains "$CASE_OUTPUT" "STAGE_THRESHOLD_RUFF=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_THRESHOLD_PYTEST=FAIL"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_RUFF=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_MYPY=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_PYTEST=PASS"
assert_contains "$CASE_OUTPUT" "ALL_STAGES=FAIL"
assert_log_contains "$CASE_LOG" "pytest tests/test_early_warning_threshold.py"

# 11. The focused scorecard pytest stage has an independent fatal exit gate.
make_case "scorecard-pytest-fails" "absent" "present"
run_case 0 0 0 0 0 no 0 9 0 0
[[ "$CASE_EXIT" -ne 0 ]] || fail "scorecard_pytest_failure_was_masked"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_RUFF=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_MYPY=PASS"
assert_contains "$CASE_OUTPUT" "STAGE_SCORECARD_PYTEST=FAIL"
assert_contains "$CASE_OUTPUT" "ALL_STAGES=FAIL"
assert_log_contains "$CASE_LOG" "pytest scripts/test_qt_actionability_scorecard.py"
printf 'PASS: run_tests.sh fail-closed regression harness (11 status scenarios + branch-runner wrapper contract)\n'
