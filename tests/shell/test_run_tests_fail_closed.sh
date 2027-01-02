#!/usr/bin/env bash
# Regression tests for the single canonical full quality runner.
set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
RUNNER_SOURCE="$REPO_ROOT/scripts/validation/run_tests.sh"
[[ -f "$RUNNER_SOURCE" ]] || { echo "FAIL: canonical runner missing" >&2; exit 1; }

TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/runner-fail-closed.XXXXXX")"
trap 'rm -rf "$TMP_ROOT"' EXIT
CASE_REPO="$TMP_ROOT/repo"
FAKE_BIN="$TMP_ROOT/bin"
mkdir -p "$CASE_REPO/scripts/validation" "$CASE_REPO/tests/shell" "$FAKE_BIN"
cp "$RUNNER_SOURCE" "$CASE_REPO/scripts/validation/run_tests.sh"
cp "$SCRIPT_DIR/test_run_tests_fail_closed.sh" "$CASE_REPO/tests/shell/test_run_tests_fail_closed.sh"

cat > "$FAKE_BIN/python" <<'SH'
#!/usr/bin/env bash
if [[ "${1:-}" == "--version" ]]; then
    echo "Python 3.12.3"
    exit 0
fi
exit 0
SH
cat > "$FAKE_BIN/ruff" <<'SH'
#!/usr/bin/env bash
echo "ruff stub: $*"
exit "${STUB_RUFF_EXIT:-0}"
SH
cat > "$FAKE_BIN/mypy" <<'SH'
#!/usr/bin/env bash
echo "mypy stub: $*"
exit "${STUB_MYPY_EXIT:-0}"
SH
cat > "$FAKE_BIN/pytest" <<'SH'
#!/usr/bin/env bash
echo "pytest stub: $*"
exit "${STUB_PYTEST_EXIT:-0}"
SH
chmod +x "$FAKE_BIN/"*

fail() {
    echo "FAIL: $1" >&2
    exit 1
}
assert_contains() {
    grep -Fq -- "$2" "$1" || fail "missing output: $2"
}
run_case() {
    local name="$1" ruff_exit="$2" mypy_exit="$3" pytest_exit="$4"
    local output="$TMP_ROOT/$name.log"
    local exit_code=0
    if (
        cd "$CASE_REPO"
        PATH="$FAKE_BIN:/usr/bin:/bin" \
        RUNNER_STUB_TEST_MODE=1 \
        STUB_RUFF_EXIT="$ruff_exit" \
        STUB_MYPY_EXIT="$mypy_exit" \
        STUB_PYTEST_EXIT="$pytest_exit" \
        REPO_ROOT="$CASE_REPO" \
            bash scripts/validation/run_tests.sh
    ) >"$output" 2>&1; then
        exit_code=0
    else
        exit_code=$?
    fi
    printf '%s %s\n' "$name" "$exit_code"
}

# All stages pass.
run_case all-pass 0 0 0
assert_contains "$TMP_ROOT/all-pass.log" "STAGE_ENV_PREFLIGHT=PASS"
assert_contains "$TMP_ROOT/all-pass.log" "STAGE_REPOSITORY_RUFF=PASS"
assert_contains "$TMP_ROOT/all-pass.log" "STAGE_MYPY=PASS"
assert_contains "$TMP_ROOT/all-pass.log" "STAGE_FULL_PYTEST=PASS"
assert_contains "$TMP_ROOT/all-pass.log" "STAGE_SHELL_SYNTAX=PASS"
assert_contains "$TMP_ROOT/all-pass.log" "ALL_STAGES=PASS"

# Ruff failure must not suppress mypy or full pytest.
run_case ruff-fail 7 0 0
assert_contains "$TMP_ROOT/ruff-fail.log" "STAGE_REPOSITORY_RUFF=FAIL"
assert_contains "$TMP_ROOT/ruff-fail.log" "STAGE_MYPY=PASS"
assert_contains "$TMP_ROOT/ruff-fail.log" "STAGE_FULL_PYTEST=PASS"
assert_contains "$TMP_ROOT/ruff-fail.log" "STAGE_FAILURE_COUNT=1"
assert_contains "$TMP_ROOT/ruff-fail.log" "ALL_STAGES=FAIL"

# Mypy failure must not suppress full pytest.
run_case mypy-fail 0 8 0
assert_contains "$TMP_ROOT/mypy-fail.log" "STAGE_REPOSITORY_RUFF=PASS"
assert_contains "$TMP_ROOT/mypy-fail.log" "STAGE_MYPY=FAIL"
assert_contains "$TMP_ROOT/mypy-fail.log" "STAGE_FULL_PYTEST=PASS"
assert_contains "$TMP_ROOT/mypy-fail.log" "ALL_STAGES=FAIL"

# Pytest failure must determine the final aggregate.
run_case pytest-fail 0 0 9
assert_contains "$TMP_ROOT/pytest-fail.log" "STAGE_REPOSITORY_RUFF=PASS"
assert_contains "$TMP_ROOT/pytest-fail.log" "STAGE_MYPY=PASS"
assert_contains "$TMP_ROOT/pytest-fail.log" "STAGE_FULL_PYTEST=FAIL"
assert_contains "$TMP_ROOT/pytest-fail.log" "ALL_STAGES=FAIL"

# A shell harness fixture cannot recursively invoke itself.
assert_contains "$TMP_ROOT/all-pass.log" "STAGE_SHELL_RUNNER_REGRESSION=SKIP"
assert_contains "$TMP_ROOT/all-pass.log" "STAGE_SHELL_CLEANUP_REGRESSION=SKIP"
assert_contains "$TMP_ROOT/all-pass.log" "STAGE_SHELL_PUBLISHER_REGRESSION=SKIP"

echo "PASS: canonical runner fail-closed harness (independent Ruff/mypy/pytest stages and recursion guard)"
