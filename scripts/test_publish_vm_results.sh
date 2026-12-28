#!/usr/bin/env bash
# Deterministic integration tests for the append-only vm-results publisher.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PUBLISHER="$SCRIPT_DIR/publish_vm_results.sh"
if [[ ! -f "$PUBLISHER" ]]; then
    echo "FAIL: publisher script missing" >&2
    exit 1
fi

TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/test-vm-results-publisher.XXXXXX")"
trap 'rm -rf "$TMP_ROOT"' EXIT
REAL_GIT="$(command -v git)"

fail() {
    echo "FAIL: $1" >&2
    exit 1
}

assert_file_contains() {
    local file="$1"
    local expected="$2"
    grep -Fq -- "$expected" "$file" || fail "missing '$expected' in $file"
}

assert_file_not_contains() {
    local file="$1"
    local unexpected="$2"
    if grep -Fq -- "$unexpected" "$file"; then
        fail "unexpected '$unexpected' in $file"
    fi
}

new_fixture() {
    local name="$1"
    local root="$TMP_ROOT/$name"
    mkdir -p "$root"
    "$REAL_GIT" init --bare "$root/remote.git" >/dev/null
    "$REAL_GIT" clone "$root/remote.git" "$root/owner" >/dev/null 2>&1
    "$REAL_GIT" -C "$root/owner" config user.name "VM Test"
    "$REAL_GIT" -C "$root/owner" config user.email "vm-test@example.invalid"
    printf 'main fixture\n' > "$root/owner/fixture.txt"
    "$REAL_GIT" -C "$root/owner" add fixture.txt
    "$REAL_GIT" -C "$root/owner" commit -m "fixture main" >/dev/null
    "$REAL_GIT" -C "$root/owner" branch -M main
    "$REAL_GIT" -C "$root/owner" push -u origin main >/dev/null 2>&1
    local main_sha
    main_sha="$("$REAL_GIT" -C "$root/owner" rev-parse HEAD)"
    "$REAL_GIT" -C "$root/owner" switch --orphan vm-results >/dev/null 2>&1
    : > "$root/owner/VM Results W1.txt"
    : > "$root/owner/VM Results W2.txt"
    "$REAL_GIT" -C "$root/owner" add -- 'VM Results W1.txt' 'VM Results W2.txt'
    "$REAL_GIT" -C "$root/owner" commit -m "initialize reports" >/dev/null
    "$REAL_GIT" -C "$root/owner" push -u origin vm-results >/dev/null 2>&1
    "$REAL_GIT" -C "$root/owner" switch main >/dev/null 2>&1
    printf '%s\n' "$main_sha" > "$root/main.sha"
}

write_log() {
    local target="$1"
    local main_sha="$2"
    local status="$3"
    local w1_status="$4"
    local w2_status="$5"
    local w1_sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    local w2_sha="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    local main_stage="$status"
    cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
PUBLISHER_PRECHECK_STAGE_BASH_N=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
ENVIRONMENT_ACTIVATION=PASS
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
src/example.py:1:1: F401 unused import [*]
STAGE_REPOSITORY_RUFF=$main_stage
STAGE_REPOSITORY_RUFF_DETAIL=fixture_ruff_status
RUN_STAGE=MYPY COMMAND=mypy
src/example.py:2: error: fixture type error [misc]
STAGE_MYPY=$main_stage
STAGE_MYPY_DETAIL=fixture_mypy_status
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
ERROR tests/test_fixture.py
E   AssertionError: fixture failure detail
FAILED tests/test_fixture.py::test_failure - AssertionError: fixture failure
STAGE_FULL_PYTEST=$main_stage
STAGE_FULL_PYTEST_DETAIL=fixture_pytest_status
STAGE_FAILURE_COUNT=$([[ "$status" == "PASS" ]] && echo 0 || echo 3)
ALL_STAGES=$status
OWNER_LOCAL_DATA_MUST_NOT_BE_PUBLISHED=do-not-publish-this-value
===== w1/sample-branch =====
EXPECTED=$w1_sha
ACTUAL=$w1_sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
STAGE_REPOSITORY_RUFF=$w1_status
RUN_STAGE=MYPY COMMAND=mypy
STAGE_MYPY=$w1_status
RUN_STAGE=FULL_PYTEST COMMAND=pytest
FAILED tests/test_w1_fixture.py::test_w1_failure - AssertionError: W1 fixture failure
STAGE_FULL_PYTEST=$w1_status
STAGE_FAILURE_COUNT=$([[ "$w1_status" == "PASS" ]] && echo 0 || echo 3)
ALL_STAGES=$w1_status
===== w2/sample-branch =====
EXPECTED=$w2_sha
ACTUAL=$w2_sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
STAGE_REPOSITORY_RUFF=$w2_status
RUN_STAGE=MYPY COMMAND=mypy
STAGE_MYPY=$w2_status
RUN_STAGE=FULL_PYTEST COMMAND=pytest
FAILED tests/test_w2_fixture.py::test_w2_failure - AssertionError: W2 fixture failure
STAGE_FULL_PYTEST=$w2_status
STAGE_FAILURE_COUNT=$([[ "$w2_status" == "PASS" ]] && echo 0 || echo 3)
ALL_STAGES=$w2_status
===== Summary =====
$([[ "$status" == "PASS" ]] && echo PASS || echo FAIL): main at $main_sha
$([[ "$w1_status" == "PASS" ]] && echo PASS || echo FAIL): w1/sample-branch at $w1_sha
$([[ "$w2_status" == "PASS" ]] && echo PASS || echo FAIL): w2/sample-branch at $w2_sha
ALL_BRANCHES=$([[ "$status" == "PASS" && "$w1_status" == "PASS" && "$w2_status" == "PASS" ]] && echo PASS || echo FAIL)
LOG
}

run_publisher() {
    local repo="$1"
    local log="$2"
    local test_exit="$3"
    local main_sha="$4"
    local local_base="$5"
    local output="$6"
    if ! (
        cd "$repo"
        VM_RESULTS_LOCAL_BASE="$local_base" \
            bash "$PUBLISHER" \
            --log "$log" \
            --test-exit "$test_exit" \
            --main-sha "$main_sha" \
            --command 'bash scripts/vm_test.sh --no-merge main w1/sample-branch w2/sample-branch' \
            --precheck-status PASS
    ) > "$output" 2>&1; then
        cat "$output" >&2
        return 1
    fi
}

# 1. Fully green run appends shared main + W1-only and W2-only branch
#    results to separate files in exactly one commit/push.
new_fixture green
ROOT="$TMP_ROOT/green"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS PASS
before_count="$("$REAL_GIT" -C "$ROOT/owner" rev-list --count origin/vm-results)"
run_publisher "$ROOT/owner" "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/publish.out"
assert_file_contains "$ROOT/publish.out" 'RESULTS_PUBLISH=PASS'
"$REAL_GIT" -C "$ROOT/owner" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/owner" checkout -B vm-results origin/vm-results >/dev/null 2>&1
W1_FILE="$ROOT/owner/VM Results W1.txt"
W2_FILE="$ROOT/owner/VM Results W2.txt"
assert_file_contains "$W1_FILE" 'BRANCH=main'
assert_file_contains "$W1_FILE" 'BRANCH=w1/sample-branch'
assert_file_not_contains "$W1_FILE" 'BRANCH=w2/sample-branch'
assert_file_contains "$W2_FILE" 'BRANCH=main'
assert_file_contains "$W2_FILE" 'BRANCH=w2/sample-branch'
assert_file_not_contains "$W2_FILE" 'BRANCH=w1/sample-branch'
assert_file_contains "$W1_FILE" 'FINAL_BRANCH_RESULT=PASS'
assert_file_contains "$W1_FILE" 'STAGE_REPOSITORY_RUFF=PASS'
assert_file_contains "$W1_FILE" 'PUBLISHER_PRECHECK_STAGE_BASH_N=PASS'
assert_file_contains "$W1_FILE" 'PYTEST_FAILURE_SUMMARY_BEGIN'
assert_file_contains "$W1_FILE" 'FAILED tests/test_fixture.py::test_failure - AssertionError: fixture failure'
assert_file_contains "$W1_FILE" 'FAILED tests/test_w1_fixture.py::test_w1_failure - AssertionError: W1 fixture failure'
assert_file_not_contains "$W1_FILE" 'FAILED tests/test_w2_fixture.py::test_w2_failure - AssertionError: W2 fixture failure'
assert_file_contains "$W2_FILE" 'FAILED tests/test_w2_fixture.py::test_w2_failure - AssertionError: W2 fixture failure'
assert_file_not_contains "$W2_FILE" 'FAILED tests/test_w1_fixture.py::test_w1_failure - AssertionError: W1 fixture failure'
assert_file_contains "$W2_FILE" 'PYTEST_FAILURE_SUMMARY_END'
assert_file_contains "$W2_FILE" 'VM_TEST_EXIT_STATUS=0'
report_tree_files="$("$REAL_GIT" -C "$ROOT/owner" ls-tree -r --name-only origin/vm-results | sort)"
expected_report_tree_files="$(printf '%s\n' 'VM Results W1.txt' 'VM Results W2.txt')"
[[ "$report_tree_files" == "$expected_report_tree_files" ]] || fail "vm-results branch contains paths beyond the two report text files"
after_count="$("$REAL_GIT" -C "$ROOT/owner" rev-list --count origin/vm-results)"
[[ "$after_count" -eq $((before_count + 1)) ]] || fail "green run did not publish both reports in one commit"
changed_files="$("$REAL_GIT" -C "$ROOT/owner" diff-tree --no-commit-id --name-only -r origin/vm-results | sort | tr '\n' ' ')"
[[ "$changed_files" == 'VM Results W1.txt VM Results W2.txt ' ]] || fail "publisher commit changed files outside the two worker reports"
assert_file_not_contains "$W1_FILE" 'do-not-publish-this-value'
assert_file_not_contains "$W2_FILE" 'do-not-publish-this-value'

# 2. A test FAIL is still published and its non-zero runner status remains
#    separate from publication success.
new_fixture failed
ROOT="$TMP_ROOT/failed"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" FAIL FAIL PASS
run_publisher "$ROOT/owner" "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/publish.out"
assert_file_contains "$ROOT/publish.out" 'RESULTS_PUBLISH=PASS'
"$REAL_GIT" -C "$ROOT/owner" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/owner" checkout -B vm-results origin/vm-results >/dev/null 2>&1
assert_file_contains "$ROOT/owner/VM Results W1.txt" 'VM_TEST_EXIT_STATUS=1'
assert_file_contains "$ROOT/owner/VM Results W1.txt" 'VM_ALL_BRANCHES_STATUS=FAIL'
assert_file_contains "$ROOT/owner/VM Results W1.txt" 'FINAL_BRANCH_RESULT=FAIL'
assert_file_contains "$ROOT/owner/VM Results W1.txt" 'STAGE_FULL_PYTEST_DETAIL=fixture_pytest_status'
assert_file_contains "$ROOT/owner/VM Results W2.txt" 'BRANCH=w2/sample-branch'
assert_file_not_contains "$ROOT/owner/VM Results W1.txt" 'BRANCH=w2/sample-branch'

# 3. A rejected push keeps both complete local reports and the original full
#    VM log. The publisher failure must not change the recorded test result.
new_fixture push-fail
ROOT="$TMP_ROOT/push-fail"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" FAIL FAIL PASS
mkdir -p "$ROOT/remote.git/hooks"
cat > "$ROOT/remote.git/hooks/pre-receive" <<'HOOK'
#!/bin/sh
echo 'controlled test rejection' >&2
exit 1
HOOK
chmod +x "$ROOT/remote.git/hooks/pre-receive"
if run_publisher "$ROOT/owner" "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/publish.out"; then
    fail "publisher reported PASS after rejected push"
fi
assert_file_contains "$ROOT/publish.out" 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'
LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/publish.out" | tail -n 1)"
[[ -f "$LOCAL_DIR/VM Results W1.txt" ]] || fail "local W1 report missing after push failure"
[[ -f "$LOCAL_DIR/VM Results W2.txt" ]] || fail "local W2 report missing after push failure"
[[ -f "$LOCAL_DIR/vm_test.log" ]] || fail "full VM log copy missing after push failure"
cmp -s "$ROOT/vm_test.log" "$LOCAL_DIR/vm_test.log" || fail "retained VM log differs from original"
assert_file_contains "$LOCAL_DIR/VM Results W1.txt" 'VM_TEST_EXIT_STATUS=1'
assert_file_contains "$LOCAL_DIR/VM Results W2.txt" 'VM_TEST_EXIT_STATUS=1'

# 4. Simulate another publisher advancing vm-results between our fetch and
#    push. The first push must be rejected; a bounded re-fetch/rebuild must
#    preserve the concurrent record and append this run exactly once.
new_fixture race
ROOT="$TMP_ROOT/race"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS PASS
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/racer" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/racer" config user.name "Concurrent Publisher"
"$REAL_GIT" -C "$ROOT/racer" config user.email "concurrent@example.invalid"
"$REAL_GIT" -C "$ROOT/racer" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/racer" checkout -B vm-results origin/vm-results >/dev/null 2>&1
mkdir -p "$ROOT/fakebin"
cat > "$ROOT/fakebin/git" <<'SHIM'
#!/usr/bin/env bash
set -e
if [[ "${1:-}" == "-C" && "${3:-}" == "push" && ! -f "${VM_RESULTS_RACE_MARKER:?}" ]]; then
    "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" checkout vm-results >/dev/null 2>&1
    printf 'CONCURRENT_REPORT_RECORD\n' >> "$VM_RESULTS_RACER_REPO/VM Results W1.txt"
    "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" add -- 'VM Results W1.txt'
    "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" commit -m 'concurrent append' >/dev/null
    "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" push origin vm-results >/dev/null 2>&1
    : > "$VM_RESULTS_RACE_MARKER"
fi
exec "$REAL_GIT_FOR_TEST" "$@"
SHIM
chmod +x "$ROOT/fakebin/git"
(
    cd "$ROOT/owner"
    PATH="$ROOT/fakebin:$PATH" \
    REAL_GIT_FOR_TEST="$REAL_GIT" \
    VM_RESULTS_RACER_REPO="$ROOT/racer" \
    VM_RESULTS_RACE_MARKER="$ROOT/raced.once" \
    VM_RESULTS_LOCAL_BASE="$ROOT/local" \
        bash "$PUBLISHER" --log "$ROOT/vm_test.log" --test-exit 0 --main-sha "$MAIN_SHA" \
        --command 'bash scripts/vm_test.sh --no-merge main w1/sample-branch w2/sample-branch' \
        --precheck-status PASS
) > "$ROOT/publish.out" 2>&1 || { cat "$ROOT/publish.out" >&2; exit 1; }
assert_file_contains "$ROOT/publish.out" 'RESULTS_PUBLISH=PASS'
"$REAL_GIT" -C "$ROOT/owner" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/owner" checkout -B vm-results origin/vm-results >/dev/null 2>&1
assert_file_contains "$ROOT/owner/VM Results W1.txt" 'CONCURRENT_REPORT_RECORD'
assert_file_not_contains "$ROOT/owner/VM Results W2.txt" 'CONCURRENT_REPORT_RECORD'
# Each worker report contains the shared main record plus exactly its own
# worker-specific branch record. The concurrent append has no RUN_ID.
[[ "$(grep -c '^RUN_ID=' "$ROOT/owner/VM Results W1.txt")" -eq 2 ]] || { cat "$ROOT/publish.out"; cat "$ROOT/owner/VM Results W1.txt"; fail "race retry duplicated or lost W1 run records"; }
[[ "$(grep -c '^RUN_ID=' "$ROOT/owner/VM Results W2.txt")" -eq 2 ]] || { cat "$ROOT/publish.out"; cat "$ROOT/owner/VM Results W2.txt"; fail "race retry duplicated or lost W2 run records"; }
[[ "$(grep -c '^BRANCH=main

# 5. An intentional report-only branch rewrite is fetched safely by a clone
#    that still has the old remote-tracking ref. Existing report contents are
#    retained, and the next publication remains limited to the two text files.
new_fixture rewrite
ROOT="$TMP_ROOT/rewrite"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS PASS
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/rewriter" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" config user.name "Report Branch Reset"
"$REAL_GIT" -C "$ROOT/rewriter" config user.email "report-reset@example.invalid"
"$REAL_GIT" -C "$ROOT/rewriter" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" checkout -B vm-results origin/vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" switch --orphan vm-results-reset >/dev/null 2>&1
printf 'preserved earlier W1 history\n' > "$ROOT/rewriter/VM Results W1.txt"
printf 'preserved earlier W2 history\n' > "$ROOT/rewriter/VM Results W2.txt"
"$REAL_GIT" -C "$ROOT/rewriter" add -- 'VM Results W1.txt' 'VM Results W2.txt'
"$REAL_GIT" -C "$ROOT/rewriter" commit -m 'reset report-only root' >/dev/null
"$REAL_GIT" -C "$ROOT/rewriter" push --force origin HEAD:refs/heads/vm-results >/dev/null 2>&1
run_publisher "$ROOT/owner" "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/publish.out"
assert_file_contains "$ROOT/publish.out" 'RESULTS_PUBLISH=PASS'
"$REAL_GIT" -C "$ROOT/owner" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/owner" checkout -B vm-results origin/vm-results >/dev/null 2>&1
assert_file_contains "$ROOT/owner/VM Results W1.txt" 'preserved earlier W1 history'
assert_file_contains "$ROOT/owner/VM Results W2.txt" 'preserved earlier W2 history'
report_tree_files="$("$REAL_GIT" -C "$ROOT/owner" ls-tree -r --name-only origin/vm-results | sort)"
expected_report_tree_files="$(printf '%s\n' 'VM Results W1.txt' 'VM Results W2.txt')"
[[ "$report_tree_files" == "$expected_report_tree_files" ]] || fail "rewritten vm-results branch contains unexpected paths"

# 6. Tmux safety: inspect only the first owner-command block in AGENTS.md.
#    It must capture both statuses in if branches and avoid shell-terminating
#    directives in the interactive block.
AGENTS_FILE="$SCRIPT_DIR/../AGENTS.md"
if [[ -f "$AGENTS_FILE" ]]; then
    awk 'BEGIN { fence=sprintf("%c%c%c",96,96,96) } /^## 5\. THE OWNER.S TEST COMMAND/{inside=1;next} inside && substr($0,1,3)==fence {if (!seen) {seen=1; next} else exit} seen {print}' "$AGENTS_FILE" > "$TMP_ROOT/owner-command.txt"
    if grep -Eq '(^|[;&|[:space:]])(set[[:space:]]+-e|exit|exec|logout)([[:space:];&|]|$)' "$TMP_ROOT/owner-command.txt"; then
        fail "owner command contains a tmux-terminating directive"
    fi
    grep -Fq 'if bash scripts/publish_vm_results.sh --log "$VM_LOG"' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not call publisher in a status-safe if branch"
    grep -Fq 'else PUBLISH_EXIT=$?' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not capture publisher exit status"
    if grep -Eq 'git[[:space:]].*push.*(--force|[[:space:]]-f([[:space:]]|$))' "$PUBLISHER"; then
        fail "publisher contains a force-push command"
    fi
    grep -Fq 'else VM_TEST_EXIT=$?' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not capture test exit status"
fi

# 7. The safe caller pattern preserves the failure codes but leaves its
#    interactive parent shell with a zero status.
set +e
bash -c '
  if false; then VM_TEST_EXIT=0; else VM_TEST_EXIT=$?; fi
  if false; then PUBLISH_EXIT=0; else PUBLISH_EXIT=$?; fi
  printf "VM_TEST_EXIT=%s PUBLISH_EXIT=%s\\n" "$VM_TEST_EXIT" "$PUBLISH_EXIT"
' > "$TMP_ROOT/status-capture.out" 2>&1
CALLER_EXIT=$?
set -e
[[ "$CALLER_EXIT" -eq 0 ]] || fail "tmux-safe status capture propagated a failure"
assert_file_contains "$TMP_ROOT/status-capture.out" 'VM_TEST_EXIT=1 PUBLISH_EXIT=1'

printf 'PASS: vm-results publisher regression harness (green, fail, routing, push failure, race retry, tmux-safe status capture)\n'
 "$ROOT/owner/VM Results W1.txt")" -eq 1 ]] || fail "W1 report lost or duplicated shared main record"
[[ "$(grep -c '^BRANCH=w1/sample-branch

# 5. An intentional report-only branch rewrite is fetched safely by a clone
#    that still has the old remote-tracking ref. Existing report contents are
#    retained, and the next publication remains limited to the two text files.
new_fixture rewrite
ROOT="$TMP_ROOT/rewrite"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS PASS
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/rewriter" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" config user.name "Report Branch Reset"
"$REAL_GIT" -C "$ROOT/rewriter" config user.email "report-reset@example.invalid"
"$REAL_GIT" -C "$ROOT/rewriter" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" checkout -B vm-results origin/vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" switch --orphan vm-results-reset >/dev/null 2>&1
printf 'preserved earlier W1 history\n' > "$ROOT/rewriter/VM Results W1.txt"
printf 'preserved earlier W2 history\n' > "$ROOT/rewriter/VM Results W2.txt"
"$REAL_GIT" -C "$ROOT/rewriter" add -- 'VM Results W1.txt' 'VM Results W2.txt'
"$REAL_GIT" -C "$ROOT/rewriter" commit -m 'reset report-only root' >/dev/null
"$REAL_GIT" -C "$ROOT/rewriter" push --force origin HEAD:refs/heads/vm-results >/dev/null 2>&1
run_publisher "$ROOT/owner" "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/publish.out"
assert_file_contains "$ROOT/publish.out" 'RESULTS_PUBLISH=PASS'
"$REAL_GIT" -C "$ROOT/owner" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/owner" checkout -B vm-results origin/vm-results >/dev/null 2>&1
assert_file_contains "$ROOT/owner/VM Results W1.txt" 'preserved earlier W1 history'
assert_file_contains "$ROOT/owner/VM Results W2.txt" 'preserved earlier W2 history'
report_tree_files="$("$REAL_GIT" -C "$ROOT/owner" ls-tree -r --name-only origin/vm-results | sort)"
expected_report_tree_files="$(printf '%s\n' 'VM Results W1.txt' 'VM Results W2.txt')"
[[ "$report_tree_files" == "$expected_report_tree_files" ]] || fail "rewritten vm-results branch contains unexpected paths"

# 6. Tmux safety: inspect only the first owner-command block in AGENTS.md.
#    It must capture both statuses in if branches and avoid shell-terminating
#    directives in the interactive block.
AGENTS_FILE="$SCRIPT_DIR/../AGENTS.md"
if [[ -f "$AGENTS_FILE" ]]; then
    awk 'BEGIN { fence=sprintf("%c%c%c",96,96,96) } /^## 5\. THE OWNER.S TEST COMMAND/{inside=1;next} inside && substr($0,1,3)==fence {if (!seen) {seen=1; next} else exit} seen {print}' "$AGENTS_FILE" > "$TMP_ROOT/owner-command.txt"
    if grep -Eq '(^|[;&|[:space:]])(set[[:space:]]+-e|exit|exec|logout)([[:space:];&|]|$)' "$TMP_ROOT/owner-command.txt"; then
        fail "owner command contains a tmux-terminating directive"
    fi
    grep -Fq 'if bash scripts/publish_vm_results.sh --log "$VM_LOG"' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not call publisher in a status-safe if branch"
    grep -Fq 'else PUBLISH_EXIT=$?' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not capture publisher exit status"
    if grep -Eq 'git[[:space:]].*push.*(--force|[[:space:]]-f([[:space:]]|$))' "$PUBLISHER"; then
        fail "publisher contains a force-push command"
    fi
    grep -Fq 'else VM_TEST_EXIT=$?' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not capture test exit status"
fi

# 7. The safe caller pattern preserves the failure codes but leaves its
#    interactive parent shell with a zero status.
set +e
bash -c '
  if false; then VM_TEST_EXIT=0; else VM_TEST_EXIT=$?; fi
  if false; then PUBLISH_EXIT=0; else PUBLISH_EXIT=$?; fi
  printf "VM_TEST_EXIT=%s PUBLISH_EXIT=%s\\n" "$VM_TEST_EXIT" "$PUBLISH_EXIT"
' > "$TMP_ROOT/status-capture.out" 2>&1
CALLER_EXIT=$?
set -e
[[ "$CALLER_EXIT" -eq 0 ]] || fail "tmux-safe status capture propagated a failure"
assert_file_contains "$TMP_ROOT/status-capture.out" 'VM_TEST_EXIT=1 PUBLISH_EXIT=1'

printf 'PASS: vm-results publisher regression harness (green, fail, routing, push failure, race retry, tmux-safe status capture)\n'
 "$ROOT/owner/VM Results W1.txt")" -eq 1 ]] || fail "W1 report lost or duplicated W1 branch record"
[[ "$(grep -c '^BRANCH=main

# 5. An intentional report-only branch rewrite is fetched safely by a clone
#    that still has the old remote-tracking ref. Existing report contents are
#    retained, and the next publication remains limited to the two text files.
new_fixture rewrite
ROOT="$TMP_ROOT/rewrite"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS PASS
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/rewriter" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" config user.name "Report Branch Reset"
"$REAL_GIT" -C "$ROOT/rewriter" config user.email "report-reset@example.invalid"
"$REAL_GIT" -C "$ROOT/rewriter" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" checkout -B vm-results origin/vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" switch --orphan vm-results-reset >/dev/null 2>&1
printf 'preserved earlier W1 history\n' > "$ROOT/rewriter/VM Results W1.txt"
printf 'preserved earlier W2 history\n' > "$ROOT/rewriter/VM Results W2.txt"
"$REAL_GIT" -C "$ROOT/rewriter" add -- 'VM Results W1.txt' 'VM Results W2.txt'
"$REAL_GIT" -C "$ROOT/rewriter" commit -m 'reset report-only root' >/dev/null
"$REAL_GIT" -C "$ROOT/rewriter" push --force origin HEAD:refs/heads/vm-results >/dev/null 2>&1
run_publisher "$ROOT/owner" "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/publish.out"
assert_file_contains "$ROOT/publish.out" 'RESULTS_PUBLISH=PASS'
"$REAL_GIT" -C "$ROOT/owner" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/owner" checkout -B vm-results origin/vm-results >/dev/null 2>&1
assert_file_contains "$ROOT/owner/VM Results W1.txt" 'preserved earlier W1 history'
assert_file_contains "$ROOT/owner/VM Results W2.txt" 'preserved earlier W2 history'
report_tree_files="$("$REAL_GIT" -C "$ROOT/owner" ls-tree -r --name-only origin/vm-results | sort)"
expected_report_tree_files="$(printf '%s\n' 'VM Results W1.txt' 'VM Results W2.txt')"
[[ "$report_tree_files" == "$expected_report_tree_files" ]] || fail "rewritten vm-results branch contains unexpected paths"

# 6. Tmux safety: inspect only the first owner-command block in AGENTS.md.
#    It must capture both statuses in if branches and avoid shell-terminating
#    directives in the interactive block.
AGENTS_FILE="$SCRIPT_DIR/../AGENTS.md"
if [[ -f "$AGENTS_FILE" ]]; then
    awk 'BEGIN { fence=sprintf("%c%c%c",96,96,96) } /^## 5\. THE OWNER.S TEST COMMAND/{inside=1;next} inside && substr($0,1,3)==fence {if (!seen) {seen=1; next} else exit} seen {print}' "$AGENTS_FILE" > "$TMP_ROOT/owner-command.txt"
    if grep -Eq '(^|[;&|[:space:]])(set[[:space:]]+-e|exit|exec|logout)([[:space:];&|]|$)' "$TMP_ROOT/owner-command.txt"; then
        fail "owner command contains a tmux-terminating directive"
    fi
    grep -Fq 'if bash scripts/publish_vm_results.sh --log "$VM_LOG"' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not call publisher in a status-safe if branch"
    grep -Fq 'else PUBLISH_EXIT=$?' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not capture publisher exit status"
    if grep -Eq 'git[[:space:]].*push.*(--force|[[:space:]]-f([[:space:]]|$))' "$PUBLISHER"; then
        fail "publisher contains a force-push command"
    fi
    grep -Fq 'else VM_TEST_EXIT=$?' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not capture test exit status"
fi

# 7. The safe caller pattern preserves the failure codes but leaves its
#    interactive parent shell with a zero status.
set +e
bash -c '
  if false; then VM_TEST_EXIT=0; else VM_TEST_EXIT=$?; fi
  if false; then PUBLISH_EXIT=0; else PUBLISH_EXIT=$?; fi
  printf "VM_TEST_EXIT=%s PUBLISH_EXIT=%s\\n" "$VM_TEST_EXIT" "$PUBLISH_EXIT"
' > "$TMP_ROOT/status-capture.out" 2>&1
CALLER_EXIT=$?
set -e
[[ "$CALLER_EXIT" -eq 0 ]] || fail "tmux-safe status capture propagated a failure"
assert_file_contains "$TMP_ROOT/status-capture.out" 'VM_TEST_EXIT=1 PUBLISH_EXIT=1'

printf 'PASS: vm-results publisher regression harness (green, fail, routing, push failure, race retry, tmux-safe status capture)\n'
 "$ROOT/owner/VM Results W2.txt")" -eq 1 ]] || fail "W2 report lost or duplicated shared main record"
[[ "$(grep -c '^BRANCH=w2/sample-branch

# 5. An intentional report-only branch rewrite is fetched safely by a clone
#    that still has the old remote-tracking ref. Existing report contents are
#    retained, and the next publication remains limited to the two text files.
new_fixture rewrite
ROOT="$TMP_ROOT/rewrite"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS PASS
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/rewriter" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" config user.name "Report Branch Reset"
"$REAL_GIT" -C "$ROOT/rewriter" config user.email "report-reset@example.invalid"
"$REAL_GIT" -C "$ROOT/rewriter" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" checkout -B vm-results origin/vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" switch --orphan vm-results-reset >/dev/null 2>&1
printf 'preserved earlier W1 history\n' > "$ROOT/rewriter/VM Results W1.txt"
printf 'preserved earlier W2 history\n' > "$ROOT/rewriter/VM Results W2.txt"
"$REAL_GIT" -C "$ROOT/rewriter" add -- 'VM Results W1.txt' 'VM Results W2.txt'
"$REAL_GIT" -C "$ROOT/rewriter" commit -m 'reset report-only root' >/dev/null
"$REAL_GIT" -C "$ROOT/rewriter" push --force origin HEAD:refs/heads/vm-results >/dev/null 2>&1
run_publisher "$ROOT/owner" "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/publish.out"
assert_file_contains "$ROOT/publish.out" 'RESULTS_PUBLISH=PASS'
"$REAL_GIT" -C "$ROOT/owner" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/owner" checkout -B vm-results origin/vm-results >/dev/null 2>&1
assert_file_contains "$ROOT/owner/VM Results W1.txt" 'preserved earlier W1 history'
assert_file_contains "$ROOT/owner/VM Results W2.txt" 'preserved earlier W2 history'
report_tree_files="$("$REAL_GIT" -C "$ROOT/owner" ls-tree -r --name-only origin/vm-results | sort)"
expected_report_tree_files="$(printf '%s\n' 'VM Results W1.txt' 'VM Results W2.txt')"
[[ "$report_tree_files" == "$expected_report_tree_files" ]] || fail "rewritten vm-results branch contains unexpected paths"

# 6. Tmux safety: inspect only the first owner-command block in AGENTS.md.
#    It must capture both statuses in if branches and avoid shell-terminating
#    directives in the interactive block.
AGENTS_FILE="$SCRIPT_DIR/../AGENTS.md"
if [[ -f "$AGENTS_FILE" ]]; then
    awk 'BEGIN { fence=sprintf("%c%c%c",96,96,96) } /^## 5\. THE OWNER.S TEST COMMAND/{inside=1;next} inside && substr($0,1,3)==fence {if (!seen) {seen=1; next} else exit} seen {print}' "$AGENTS_FILE" > "$TMP_ROOT/owner-command.txt"
    if grep -Eq '(^|[;&|[:space:]])(set[[:space:]]+-e|exit|exec|logout)([[:space:];&|]|$)' "$TMP_ROOT/owner-command.txt"; then
        fail "owner command contains a tmux-terminating directive"
    fi
    grep -Fq 'if bash scripts/publish_vm_results.sh --log "$VM_LOG"' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not call publisher in a status-safe if branch"
    grep -Fq 'else PUBLISH_EXIT=$?' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not capture publisher exit status"
    if grep -Eq 'git[[:space:]].*push.*(--force|[[:space:]]-f([[:space:]]|$))' "$PUBLISHER"; then
        fail "publisher contains a force-push command"
    fi
    grep -Fq 'else VM_TEST_EXIT=$?' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not capture test exit status"
fi

# 7. The safe caller pattern preserves the failure codes but leaves its
#    interactive parent shell with a zero status.
set +e
bash -c '
  if false; then VM_TEST_EXIT=0; else VM_TEST_EXIT=$?; fi
  if false; then PUBLISH_EXIT=0; else PUBLISH_EXIT=$?; fi
  printf "VM_TEST_EXIT=%s PUBLISH_EXIT=%s\\n" "$VM_TEST_EXIT" "$PUBLISH_EXIT"
' > "$TMP_ROOT/status-capture.out" 2>&1
CALLER_EXIT=$?
set -e
[[ "$CALLER_EXIT" -eq 0 ]] || fail "tmux-safe status capture propagated a failure"
assert_file_contains "$TMP_ROOT/status-capture.out" 'VM_TEST_EXIT=1 PUBLISH_EXIT=1'

printf 'PASS: vm-results publisher regression harness (green, fail, routing, push failure, race retry, tmux-safe status capture)\n'
 "$ROOT/owner/VM Results W2.txt")" -eq 1 ]] || fail "W2 report lost or duplicated W2 branch record"
assert_file_not_contains "$ROOT/owner/VM Results W1.txt" 'BRANCH=w2/sample-branch'
assert_file_not_contains "$ROOT/owner/VM Results W2.txt" 'BRANCH=w1/sample-branch'

# 5. An intentional report-only branch rewrite is fetched safely by a clone
#    that still has the old remote-tracking ref. Existing report contents are
#    retained, and the next publication remains limited to the two text files.
new_fixture rewrite
ROOT="$TMP_ROOT/rewrite"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS PASS
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/rewriter" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" config user.name "Report Branch Reset"
"$REAL_GIT" -C "$ROOT/rewriter" config user.email "report-reset@example.invalid"
"$REAL_GIT" -C "$ROOT/rewriter" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" checkout -B vm-results origin/vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" switch --orphan vm-results-reset >/dev/null 2>&1
printf 'preserved earlier W1 history\n' > "$ROOT/rewriter/VM Results W1.txt"
printf 'preserved earlier W2 history\n' > "$ROOT/rewriter/VM Results W2.txt"
"$REAL_GIT" -C "$ROOT/rewriter" add -- 'VM Results W1.txt' 'VM Results W2.txt'
"$REAL_GIT" -C "$ROOT/rewriter" commit -m 'reset report-only root' >/dev/null
"$REAL_GIT" -C "$ROOT/rewriter" push --force origin HEAD:refs/heads/vm-results >/dev/null 2>&1
run_publisher "$ROOT/owner" "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/publish.out"
assert_file_contains "$ROOT/publish.out" 'RESULTS_PUBLISH=PASS'
"$REAL_GIT" -C "$ROOT/owner" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/owner" checkout -B vm-results origin/vm-results >/dev/null 2>&1
assert_file_contains "$ROOT/owner/VM Results W1.txt" 'preserved earlier W1 history'
assert_file_contains "$ROOT/owner/VM Results W2.txt" 'preserved earlier W2 history'
report_tree_files="$("$REAL_GIT" -C "$ROOT/owner" ls-tree -r --name-only origin/vm-results | sort)"
expected_report_tree_files="$(printf '%s\n' 'VM Results W1.txt' 'VM Results W2.txt')"
[[ "$report_tree_files" == "$expected_report_tree_files" ]] || fail "rewritten vm-results branch contains unexpected paths"

# 6. Tmux safety: inspect only the first owner-command block in AGENTS.md.
#    It must capture both statuses in if branches and avoid shell-terminating
#    directives in the interactive block.
AGENTS_FILE="$SCRIPT_DIR/../AGENTS.md"
if [[ -f "$AGENTS_FILE" ]]; then
    awk 'BEGIN { fence=sprintf("%c%c%c",96,96,96) } /^## 5\. THE OWNER.S TEST COMMAND/{inside=1;next} inside && substr($0,1,3)==fence {if (!seen) {seen=1; next} else exit} seen {print}' "$AGENTS_FILE" > "$TMP_ROOT/owner-command.txt"
    if grep -Eq '(^|[;&|[:space:]])(set[[:space:]]+-e|exit|exec|logout)([[:space:];&|]|$)' "$TMP_ROOT/owner-command.txt"; then
        fail "owner command contains a tmux-terminating directive"
    fi
    grep -Fq 'if bash scripts/publish_vm_results.sh --log "$VM_LOG"' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not call publisher in a status-safe if branch"
    grep -Fq 'else PUBLISH_EXIT=$?' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not capture publisher exit status"
    if grep -Eq 'git[[:space:]].*push.*(--force|[[:space:]]-f([[:space:]]|$))' "$PUBLISHER"; then
        fail "publisher contains a force-push command"
    fi
    grep -Fq 'else VM_TEST_EXIT=$?' "$TMP_ROOT/owner-command.txt" ||
        fail "owner command does not capture test exit status"
fi

# 7. The safe caller pattern preserves the failure codes but leaves its
#    interactive parent shell with a zero status.
set +e
bash -c '
  if false; then VM_TEST_EXIT=0; else VM_TEST_EXIT=$?; fi
  if false; then PUBLISH_EXIT=0; else PUBLISH_EXIT=$?; fi
  printf "VM_TEST_EXIT=%s PUBLISH_EXIT=%s\\n" "$VM_TEST_EXIT" "$PUBLISH_EXIT"
' > "$TMP_ROOT/status-capture.out" 2>&1
CALLER_EXIT=$?
set -e
[[ "$CALLER_EXIT" -eq 0 ]] || fail "tmux-safe status capture propagated a failure"
assert_file_contains "$TMP_ROOT/status-capture.out" 'VM_TEST_EXIT=1 PUBLISH_EXIT=1'

printf 'PASS: vm-results publisher regression harness (green, fail, routing, push failure, race retry, tmux-safe status capture)\n'
