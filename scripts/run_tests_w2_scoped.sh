#!/usr/bin/env bash
# W2-only validation adapter: scoped Q_t gates followed by the branch's
# ordinary repository-wide runner. It is selected only for w2/* worktrees.
set -uo pipefail

FAILURE_COUNT=0
LAST_STAGE_EXIT=0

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

    printf 'RUN_STAGE=%s COMMAND=' "$stage"
    printf '%q ' "$@"
    printf '\n'
    if ! command -v "$executable" >/dev/null 2>&1; then
        LAST_STAGE_EXIT=127
        printf 'RUN_STAGE_EXIT=%s EXIT_CODE=127\n' "$stage"
        record_stage "$stage" "FAIL" "missing_required_executable:$executable"
        return 0
    fi

    "$@"
    LAST_STAGE_EXIT=$?
    printf 'RUN_STAGE_EXIT=%s EXIT_CODE=%s\n' "$stage" "$LAST_STAGE_EXIT"
    if [[ "$LAST_STAGE_EXIT" -eq 0 ]]; then
        record_stage "$stage" "PASS"
    else
        record_stage "$stage" "FAIL" "exit_code:$LAST_STAGE_EXIT"
    fi
    return 0
}

REPO_ROOT="${REPO_ROOT:-}"
if [[ -z "$REPO_ROOT" || ! -d "$REPO_ROOT" ]] || ! cd -- "$REPO_ROOT"; then
    record_stage "W2_RUNNER_OVERRIDE_PROBE" "FAIL" "repository_root_unavailable"
    printf 'STAGE_FAILURE_COUNT=%s\nALL_STAGES=FAIL\n' "$FAILURE_COUNT"
    exit 1
fi
REPO_ROOT="$(pwd)"

ACTUAL_SHA="$(git rev-parse --verify HEAD 2>/dev/null)"
REMOTE_MAIN_SHA="$(git rev-parse --verify 'refs/remotes/origin/main^{commit}' 2>/dev/null)"
if [[ ! "${W2_MAIN_SHA:-}" =~ ^[0-9a-fA-F]{40}$ ||
      ! "${W2_EXPECTED_SHA:-}" =~ ^[0-9a-fA-F]{40}$ ||
      "$REMOTE_MAIN_SHA" != "${W2_MAIN_SHA:-}" ||
      "$ACTUAL_SHA" != "${W2_EXPECTED_SHA:-}" ]]; then
    printf 'W2_MAIN_SHA=%s\n' "${W2_MAIN_SHA:-not-set}"
    printf 'W2_EXPECTED_SHA=%s\n' "${W2_EXPECTED_SHA:-not-set}"
    printf 'W2_ACTUAL_MAIN_SHA=%s\n' "${REMOTE_MAIN_SHA:-not-found}"
    printf 'W2_ACTUAL_BRANCH_SHA=%s\n' "${ACTUAL_SHA:-not-found}"
    record_stage "W2_RUNNER_OVERRIDE_PROBE" "FAIL" "missing_or_mismatched_exact_sha_pin"
    for skipped_stage in W2_SCOPED_RUFF W2_SCOPED_MYPY W2_FOCUSED_ALERT_FAMILY W2_FOCUSED_ONSET_OBSERVABILITY W2_FOCUSED_PROBABILITY_CALIBRATION W2_FOCUSED_SURGE_EVALUATION W2_FOCUSED_QT_LABELS; do
        record_stage "$skipped_stage" "SKIP" "exact_sha_pin_failed"
    done
    printf 'STAGE_FAILURE_COUNT=%s\nALL_STAGES=FAIL\n' "$FAILURE_COUNT"
    exit 1
fi

printf 'W2_MAIN_SHA=%s\nW2_EXPECTED_SHA=%s\n' "$W2_MAIN_SHA" "$W2_EXPECTED_SHA"
record_stage "W2_RUNNER_OVERRIDE_PROBE" "PASS"

# Exact nine changed W2 Python paths: five implementation modules and four
# corresponding focused test modules. The separate label-contract suite is
# an additional focused gate, although its test file predates this branch.
run_stage "W2_SCOPED_RUFF" ruff ruff check \
    src/crypto_trader/q_t_alert_family.py \
    src/crypto_trader/q_t_onset_observability.py \
    src/crypto_trader/q_t_probability_calibration.py \
    src/crypto_trader/q_t_scaling.py \
    src/crypto_trader/surge_evaluation.py \
    tests/test_q_t_alert_family.py \
    tests/test_q_t_onset_observability.py \
    tests/test_q_t_probability_calibration.py \
    tests/test_surge_evaluation.py

run_stage "W2_SCOPED_MYPY" mypy mypy \
    src/crypto_trader/q_t_alert_family.py \
    src/crypto_trader/q_t_onset_observability.py \
    src/crypto_trader/q_t_probability_calibration.py \
    src/crypto_trader/q_t_scaling.py \
    src/crypto_trader/surge_evaluation.py

run_w2_module() {
    local module_key="$1"
    local stage="$2"
    local test_path="$3"
    printf 'W2_MODULE_%s_COMMAND=pytest %s\n' "$module_key" "$test_path"
    run_stage "$stage" pytest pytest "$test_path"
    printf 'W2_MODULE_%s_EXIT_CODE=%s\n' "$module_key" "$LAST_STAGE_EXIT"
}

run_w2_module ALERT_FAMILY W2_FOCUSED_ALERT_FAMILY tests/test_q_t_alert_family.py
run_w2_module ONSET_OBSERVABILITY W2_FOCUSED_ONSET_OBSERVABILITY tests/test_q_t_onset_observability.py
run_w2_module PROBABILITY_CALIBRATION W2_FOCUSED_PROBABILITY_CALIBRATION tests/test_q_t_probability_calibration.py
run_w2_module SURGE_EVALUATION W2_FOCUSED_SURGE_EVALUATION tests/test_surge_evaluation.py
run_w2_module QT_LABELS W2_FOCUSED_QT_LABELS tests/test_q_t_labels.py

# Run all branch-standard stages independently after the focused W2 gates.
# Strip only the generic aggregate footer so this adapter can publish one
# aggregate that includes both the focused gates and repository-wide stages.
if [[ ! -f "$REPO_ROOT/scripts/run_tests.sh" ]]; then
    record_stage "W2_REPOSITORY_RUNNER" "FAIL" "branch_run_tests_script_missing"
else
    FULL_LOG="$(mktemp "${TMPDIR:-/tmp}/w2-scoped-full-run.XXXXXX")"
    if REPO_ROOT="$REPO_ROOT" bash "$REPO_ROOT/scripts/run_tests.sh" > "$FULL_LOG" 2>&1; then
        FULL_RUN_EXIT=0
    else
        FULL_RUN_EXIT=$?
    fi
    RUNNER_AGGREGATE="$(awk '/^ALL_STAGES=(PASS|FAIL)$/ {value=$0} END {print value}' "$FULL_LOG")"
    RUNNER_FAILURES="$(awk -F= '/^STAGE_FAILURE_COUNT=[0-9]+$/ {value=$2} END {print value}' "$FULL_LOG")"
    sed -e '/^ALL_STAGES=PASS$/d' -e '/^ALL_STAGES=FAIL$/d' -e '/^STAGE_FAILURE_COUNT=[0-9][0-9]*$/d' "$FULL_LOG"
    rm -f "$FULL_LOG"

    if [[ "$RUNNER_FAILURES" =~ ^[0-9]+$ ]]; then
        FAILURE_COUNT=$((FAILURE_COUNT + RUNNER_FAILURES))
        if [[ "$RUNNER_FAILURES" -eq 0 &&
              ( "$FULL_RUN_EXIT" -ne 0 || "$RUNNER_AGGREGATE" != "ALL_STAGES=PASS" ) ]]; then
            FAILURE_COUNT=$((FAILURE_COUNT + 1))
        fi
    else
        FAILURE_COUNT=$((FAILURE_COUNT + 1))
    fi
fi

printf 'STAGE_FAILURE_COUNT=%s\n' "$FAILURE_COUNT"
if [[ "$FAILURE_COUNT" -gt 0 ]]; then
    printf 'ALL_STAGES=FAIL\n'
    exit 1
fi
printf 'ALL_STAGES=PASS\n'
exit 0
