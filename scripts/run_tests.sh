#!/usr/bin/env bash
# Do not use "set -e": every independent quality stage must run and report
# its own exit status, even when an earlier stage fails.
set -uo pipefail

FAILURE_COUNT=0

record_stage() {
    local stage="$1"
    local status="$2"
    local detail="${3:-}"
    printf 'STAGE_%s=%s\n' "$stage" "$status"
    if [[ -n "$detail" ]]; then
        printf 'STAGE_%s_DETAIL=%s\n' "$stage" "$detail"
    fi
    if [[ "$status" == "FAIL" ]]; then
        FAILURE_COUNT=$((FAILURE_COUNT + 1))
    fi
}

run_stage() {
    local stage="$1"
    local executable="$2"
    shift 2

    if ! command -v "$executable" >/dev/null 2>&1; then
        printf 'RUN_STAGE_EXIT=%s EXIT_CODE=127\n' "$stage"
        record_stage "$stage" "FAIL" "missing_required_executable:$executable"
        return 0
    fi

    printf 'RUN_STAGE=%s COMMAND=' "$stage"
    printf '%q ' "$@"
    printf '\n'
    "$@"
    local stage_exit=$?
    printf 'RUN_STAGE_EXIT=%s EXIT_CODE=%s\n' "$stage" "$stage_exit"
    if [[ "$stage_exit" -eq 0 ]]; then
        record_stage "$stage" "PASS"
    else
        record_stage "$stage" "FAIL" "exit_code:$stage_exit"
    fi
    return 0
}

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ -n "${REPO_ROOT:-}" ]]; then
    REPO_ROOT="$REPO_ROOT"
else
    REPO_ROOT="$(git -C "$SCRIPT_DIR/.." rev-parse --show-toplevel 2>/dev/null)"
    if [[ -z "$REPO_ROOT" ]]; then
        REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
    fi
fi

if ! cd -- "$REPO_ROOT"; then
    record_stage "ENV_PREFLIGHT" "FAIL" "repository_root_unavailable"
    for stage in REPOSITORY_RUFF MYPY FULL_PYTEST RUNNER_FAIL_CLOSED_REGRESSION; do
        record_stage "$stage" "FAIL" "repository_root_unavailable"
    done
    record_stage "THRESHOLD_RUFF" "SKIP" "repository_root_unavailable"
    record_stage "THRESHOLD_PYTEST" "SKIP" "repository_root_unavailable"
    record_stage "SCORECARD_RUFF" "SKIP" "repository_root_unavailable"
    record_stage "SCORECARD_MYPY" "SKIP" "repository_root_unavailable"
    record_stage "SCORECARD_PYTEST" "SKIP" "repository_root_unavailable"
    record_stage "QUOTE_PILOT_RUFF" "SKIP" "repository_root_unavailable"
    record_stage "QUOTE_PILOT_PYTEST" "SKIP" "repository_root_unavailable"
    printf 'STAGE_FAILURE_COUNT=%s\n' "$FAILURE_COUNT"
    printf 'ALL_STAGES=FAIL\n'
    exit 1
fi
REPO_ROOT="$(pwd)"

PREFLIGHT_FAILURE=0
if [[ -f "$REPO_ROOT/.venv/bin/activate" ]]; then
    if source "$REPO_ROOT/.venv/bin/activate"; then
        printf 'ENVIRONMENT_ACTIVATION=PASS\n'
    else
        printf 'ENVIRONMENT_ACTIVATION=FAIL\n'
        PREFLIGHT_FAILURE=1
    fi
fi

MISSING_COMMANDS=()
for command_name in python ruff mypy pytest; do
    if command -v "$command_name" >/dev/null 2>&1; then
        printf 'PREFLIGHT_COMMAND_%s=AVAILABLE\n' "$command_name"
    else
        printf 'PREFLIGHT_COMMAND_%s=MISSING\n' "$command_name"
        MISSING_COMMANDS+=("$command_name")
        PREFLIGHT_FAILURE=1
    fi
done

if command -v python >/dev/null 2>&1; then
    python --version
    python_version_exit=$?
    if [[ "$python_version_exit" -ne 0 ]]; then
        printf 'PREFLIGHT_PYTHON_VERSION=FAIL\n'
        PREFLIGHT_FAILURE=1
    else
        printf 'PREFLIGHT_PYTHON_VERSION=PASS\n'
    fi
fi

printf 'Repository: %s\n' "$REPO_ROOT"
if git -C "$REPO_ROOT" rev-parse HEAD >/dev/null 2>&1; then
    printf 'Commit: %s\n' "$(git -C "$REPO_ROOT" rev-parse HEAD)"
else
    printf 'Commit: UNKNOWN (repository fixture has no Git metadata)\n'
fi

if [[ "$PREFLIGHT_FAILURE" -eq 0 ]]; then
    record_stage "ENV_PREFLIGHT" "PASS"
else
    record_stage "ENV_PREFLIGHT" "FAIL" "missing_or_unusable_tooling:${MISSING_COMMANDS[*]:-environment}"
fi

# W1 focused gates run first so their independent diagnostics are preserved
# before repository-wide lint/type/test output. Main also runs threshold tests.
if [[ -f "$REPO_ROOT/src/crypto_trader/early_warning_threshold.py" && -f "$REPO_ROOT/tests/test_early_warning_threshold.py" ]]; then
    run_stage "THRESHOLD_RUFF" "ruff" \
        ruff check src/crypto_trader/early_warning_threshold.py \
        tests/test_early_warning_threshold.py
    run_stage "THRESHOLD_PYTEST" "pytest" pytest tests/test_early_warning_threshold.py
elif [[ ! -e "$REPO_ROOT/src/crypto_trader/early_warning_threshold.py" && ! -e "$REPO_ROOT/tests/test_early_warning_threshold.py" ]]; then
    record_stage "THRESHOLD_RUFF" "SKIP" "threshold_files_not_present_on_this_ref"
    record_stage "THRESHOLD_PYTEST" "SKIP" "threshold_files_not_present_on_this_ref"
else
    record_stage "THRESHOLD_RUFF" "FAIL" "threshold_source_and_test_must_be_present_together"
    record_stage "THRESHOLD_PYTEST" "FAIL" "threshold_source_and_test_must_be_present_together"
fi

if [[ -f "$REPO_ROOT/scripts/qt_actionability_scorecard.py" && -f "$REPO_ROOT/scripts/test_qt_actionability_scorecard.py" ]]; then
    run_stage "SCORECARD_RUFF" "ruff" ruff check scripts/qt_actionability_scorecard.py scripts/test_qt_actionability_scorecard.py
    run_stage "SCORECARD_MYPY" "mypy" mypy scripts/qt_actionability_scorecard.py
    run_stage "SCORECARD_PYTEST" "pytest" env "PYTHONPATH=$REPO_ROOT${PYTHONPATH:+:$PYTHONPATH}" pytest scripts/test_qt_actionability_scorecard.py
elif [[ ! -e "$REPO_ROOT/scripts/qt_actionability_scorecard.py" && ! -e "$REPO_ROOT/scripts/test_qt_actionability_scorecard.py" ]]; then
    record_stage "SCORECARD_RUFF" "SKIP" "scorecard_files_not_present_on_this_ref"
    record_stage "SCORECARD_MYPY" "SKIP" "scorecard_files_not_present_on_this_ref"
    record_stage "SCORECARD_PYTEST" "SKIP" "scorecard_files_not_present_on_this_ref"
else
    record_stage "SCORECARD_RUFF" "FAIL" "scorecard_source_and_test_must_be_present_together"
    record_stage "SCORECARD_MYPY" "FAIL" "scorecard_source_and_test_must_be_present_together"
    record_stage "SCORECARD_PYTEST" "FAIL" "scorecard_source_and_test_must_be_present_together"
fi

# Required repository-wide stages remain independent of the focused W1 gates.
run_stage "REPOSITORY_RUFF" "ruff" ruff check .
run_stage "MYPY" "mypy" mypy
run_stage "FULL_PYTEST" "pytest" pytest --cov=crypto_trader --cov-report=term-missing

# The P0 regression harness itself runs stubbed copies of this runner. Its
# fixture sets RUNNER_STUB_TEST_MODE=1 to prevent recursive self-invocation.
FAIL_CLOSED_HARNESS="$SCRIPT_DIR/test_run_tests_fail_closed.sh"
if [[ -f "$FAIL_CLOSED_HARNESS" ]]; then
    if [[ "${RUNNER_STUB_TEST_MODE:-0}" == "1" ]]; then
        record_stage "RUNNER_FAIL_CLOSED_REGRESSION" "SKIP" "disabled_inside_stub_fixture"
    else
        # The harness belongs to this exact runner, even when VMware applies
        # the candidate runner to a different source worktree for baseline parity.
        run_stage "RUNNER_FAIL_CLOSED_REGRESSION" "bash" bash "$FAIL_CLOSED_HARNESS"
    fi
else
    record_stage "RUNNER_FAIL_CLOSED_REGRESSION" "SKIP" "regression_harness_not_present_beside_runner"
fi

if [[ -f "$REPO_ROOT/scripts/quote_pilot_report.py" && -f "$REPO_ROOT/scripts/test_quote_pilot_report.py" ]]; then
    run_stage "QUOTE_PILOT_RUFF" "ruff" ruff check scripts/quote_pilot_report.py scripts/test_quote_pilot_report.py
    run_stage "QUOTE_PILOT_PYTEST" "pytest" pytest scripts/test_quote_pilot_report.py
elif [[ ! -e "$REPO_ROOT/scripts/quote_pilot_report.py" && ! -e "$REPO_ROOT/scripts/test_quote_pilot_report.py" ]]; then
    record_stage "QUOTE_PILOT_RUFF" "SKIP" "optional_quote_pilot_files_absent"
    record_stage "QUOTE_PILOT_PYTEST" "SKIP" "optional_quote_pilot_files_absent"
else
    record_stage "QUOTE_PILOT_RUFF" "FAIL" "quote_pilot_source_and_test_must_be_present_together"
    record_stage "QUOTE_PILOT_PYTEST" "FAIL" "quote_pilot_source_and_test_must_be_present_together"
fi

printf 'STAGE_FAILURE_COUNT=%s\n' "$FAILURE_COUNT"
if [[ "$FAILURE_COUNT" -gt 0 ]]; then
    printf 'ALL_STAGES=FAIL\n'
    exit 1
fi
printf 'ALL_STAGES=PASS\n'
exit 0
