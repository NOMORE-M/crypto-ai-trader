#!/usr/bin/env bash
# Integration regression suite for the worker-isolated vm-results publisher.
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PUBLISHER="$SCRIPT_DIR/publish_vm_results.sh"
W2_SCOPED_RUNNER="$SCRIPT_DIR/run_tests_w2_scoped.sh"
HARNESS_CASE_ID="bootstrap"
HARNESS_CASE_START_LINE=0
HARNESS_FAILURE_MARKER_EMITTED=0

emit_failure_marker() {
  local failure_line="$1"
  [[ "$failure_line" =~ ^[0-9]{1,6}$ ]] || failure_line=0
  if [[ "$HARNESS_FAILURE_MARKER_EMITTED" -eq 0 ]]; then
    printf 'PUBLISHER_HARNESS_FAILURE_CASE=%s\n' "$HARNESS_CASE_ID" >&2
    printf 'PUBLISHER_HARNESS_FAILURE_LINE=%s\n' "$failure_line" >&2
    HARNESS_FAILURE_MARKER_EMITTED=1
  fi
}

fail() {
  local failure_line="" frame=1
  while (( frame < ${#FUNCNAME[@]} )); do
    if [[ "${FUNCNAME[$frame]}" == "main" ]]; then
      failure_line="${BASH_LINENO[$((frame - 1))]:-}"
      break
    fi
    frame=$((frame + 1))
  done
  [[ "$failure_line" =~ ^[1-9][0-9]{0,5}$ ]] || failure_line="${BASH_LINENO[0]:-${LINENO:-0}}"
  [[ "$failure_line" =~ ^[0-9]{1,6}$ ]] || failure_line=0
  emit_failure_marker "$failure_line"
  echo "FAIL: $1" >&2
  exit 1
}

on_unhandled_failure() {
  local exit_status="$1" failure_line="$2"
  emit_failure_marker "$failure_line"
  exit "$exit_status"
}

cleanup_harness() {
  local exit_status="$?"
  trap - EXIT
  if [[ -n "${TMP_ROOT:-}" ]]; then rm -rf "$TMP_ROOT" >/dev/null 2>&1 || true; fi
  if [[ "$exit_status" -ne 0 && "$HARNESS_FAILURE_MARKER_EMITTED" -eq 0 ]]; then
    emit_failure_marker "$HARNESS_CASE_START_LINE"
  fi
  exit "$exit_status"
}
trap cleanup_harness EXIT
trap 'status=$?; failure_line="${BASH_LINENO[0]:-${LINENO:-0}}"; trap - ERR; on_unhandled_failure "$status" "$failure_line"' ERR
contains() { grep -Fq -- "$2" "$1" || fail "missing '$2' in $1"; }
not_contains() { ! grep -Fq -- "$2" "$1" || fail "unexpected '$2' in $1"; }
marker_self_test_helper() { fail "failure marker helper self-test"; }
if [[ "${1:-}" == "--self-test-failure-marker" ]]; then
  HARNESS_CASE_ID="${2:-marker-self-test}"
  HARNESS_CASE_ID="${HARNESS_CASE_ID//[^A-Za-z0-9_.-]/_}"
  if [[ "${3:-}" == "--through-helper" ]]; then
    printf 'PUBLISHER_HARNESS_EXPECTED_FAILURE_LINE=%s\n' "$((LINENO + 1))" >&2
    marker_self_test_helper
  fi
  fail "failure marker self-test"
fi
if [[ "${1:-}" == "--self-test-exit-marker" ]]; then
  HARNESS_CASE_ID="exit-fallback-smoke"
  HARNESS_CASE_START_LINE="$LINENO"
  trap - ERR
  exit 23
fi
[[ -f "$PUBLISHER" ]] || fail 'publisher script missing'
[[ -f "$W2_SCOPED_RUNNER" ]] || fail 'W2 scoped runner missing'
TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/test-vm-results-publisher.XXXXXX")"
REAL_GIT="$(command -v git)"

# Verify the harness itself emits a safe fixture slug and source-line marker.
if bash "$SCRIPT_DIR/test_publish_vm_results.sh" --self-test-failure-marker marker-smoke > "$TMP_ROOT/failure-marker-smoke.out" 2>&1; then
  fail "failure marker self-test unexpectedly succeeded"
fi
contains "$TMP_ROOT/failure-marker-smoke.out" 'PUBLISHER_HARNESS_FAILURE_CASE=marker-smoke'
grep -Eq '^PUBLISHER_HARNESS_FAILURE_LINE=[1-9][0-9]{0,5} { "$REAL_GIT" -C "$1" ls-tree -r --name-only "$2" | LC_ALL=C sort; }
fetch_reports() {
  "$REAL_GIT" -C "$1" fetch origin vm-results >/dev/null 2>&1
  "$REAL_GIT" -C "$1" checkout -B vm-results origin/vm-results >/dev/null 2>&1
}
commit_paths() { "$REAL_GIT" -C "$1" diff-tree --no-commit-id --name-only -r "$2" | LC_ALL=C sort; }
blob_oid() { "$REAL_GIT" -C "$1" ls-tree "$2" -- "$3" | awk '{print $3}'; }

new_fixture() {
  local name="$1" schema="$2" root="$TMP_ROOT/$1"
  HARNESS_CASE_ID="${name//[^A-Za-z0-9_.-]/_}"
  HARNESS_CASE_START_LINE="${BASH_LINENO[0]:-0}"
  HARNESS_FAILURE_MARKER_EMITTED=0
  mkdir -p "$root"
  "$REAL_GIT" init --bare "$root/remote.git" >/dev/null
  "$REAL_GIT" clone "$root/remote.git" "$root/owner" >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" config user.name "VM Publisher Test"
  "$REAL_GIT" -C "$root/owner" config user.email "vm-publisher-test@example.invalid"
  printf 'main fixture\n' > "$root/owner/fixture.txt"
  "$REAL_GIT" -C "$root/owner" add fixture.txt
  "$REAL_GIT" -C "$root/owner" commit -m 'fixture main' >/dev/null
  "$REAL_GIT" -C "$root/owner" branch -M main
  "$REAL_GIT" -C "$root/owner" push -u origin main >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" switch --orphan vm-results >/dev/null 2>&1
  if [[ "$schema" == legacy ]]; then
    printf 'legacy W1 main provenance\nLEGACY_OLD_W1_RECORD\n' > "$root/owner/VM Results W1.txt"
    printf 'legacy W2 main provenance\nLEGACY_OLD_W2_RECORD\n' > "$root/owner/VM Results W2.txt"
    "$REAL_GIT" -C "$root/owner" add -- 'VM Results W1.txt' 'VM Results W2.txt'
  else
    : > "$root/owner/VM Result 1.txt"
    : > "$root/owner/VM Result 2.txt"
    "$REAL_GIT" -C "$root/owner" add -- 'VM Result 1.txt' 'VM Result 2.txt'
  fi
  "$REAL_GIT" -C "$root/owner" commit -m 'initialize isolated report fixture' >/dev/null
  "$REAL_GIT" -C "$root/owner" push -u origin vm-results >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" switch main >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" fetch origin vm-results >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" config user.name "VM Publisher Test"
  "$REAL_GIT" -C "$root/owner" config user.email "vm-publisher-test@example.invalid"
  "$REAL_GIT" -C "$root/owner" rev-parse HEAD > "$root/main.sha"
}

write_log() {
  local target="$1" main_sha="$2" w1_status="$3" w2_status="$4"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  local w2sha="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  local w1exit=0 w2exit=0
  [[ "$w1_status" == PASS ]] || w1exit=1
  [[ "$w2_status" == PASS ]] || w2exit=1
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
PUBLISHER_PRECHECK_STAGE_BASH_N=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_w1_execution_failure - main baseline W1 failure
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - main baseline W2 failure
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$w1sha
ACTUAL=$w1sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
STAGE_REPOSITORY_RUFF=$w1_status
RUN_STAGE=SCORECARD_MYPY COMMAND=mypy
STAGE_SCORECARD_MYPY=$w1_status
RUN_STAGE=FULL_PYTEST COMMAND=pytest
FAILED tests/test_w1_fixture.py::test_w1_failure - AssertionError: W1 detail
STAGE_FULL_PYTEST=$w1_status
STAGE_FAILURE_COUNT=$([[ "$w1_status" == PASS ]] && echo 0 || echo 1)
ALL_STAGES=$w1_status
===== w2/sample-branch =====
EXPECTED=$w2sha
ACTUAL=$w2sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=W2_SCOPED_RUFF COMMAND=ruff check
STAGE_W2_SCOPED_RUFF=$w2_status
RUN_STAGE=FULL_PYTEST COMMAND=pytest
FAILED tests/test_w2_fixture.py::test_w2_failure - AssertionError: W2 detail
STAGE_FULL_PYTEST=$w2_status
STAGE_FAILURE_COUNT=$([[ "$w2_status" == PASS ]] && echo 0 || echo 1)
ALL_STAGES=$w2_status
===== Summary =====
PASS: main at $main_sha
$([[ "$w1_status" == PASS ]] && echo PASS || echo FAIL): w1/sample-branch at $w1sha (exit $w1exit)
$([[ "$w2_status" == PASS ]] && echo PASS || echo FAIL): w2/sample-branch at $w2sha (exit $w2exit)
ALL_BRANCHES=$([[ "$w1_status" == PASS && "$w2_status" == PASS ]] && echo PASS || echo FAIL)
LOG
}

write_scoped_log() {
  local target="$1" main_sha="$2" mode="${3:-match}"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  local w2sha="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  local main_w1_execution_signature="W1 execution mypy detail"
  local branch_w1_binance_line="src/crypto_trader/exchanges/binance/spot.py:21: error: W1 Binance mypy detail"
  local main_w1_binance_detail="W1 Binance mypy detail"
  local branch_mypy_command="mypy" main_mypy_exit="RUN_STAGE_EXIT=MYPY EXIT_CODE=1" main_mypy_detail="STAGE_MYPY_DETAIL=exit_code:1" branch_expected="$w1sha"
  if [[ "$mode" == "mismatch" ]]; then main_w1_execution_signature="W1 main-only execution mypy detail"; fi
  if [[ "$mode" == "reduction" ]]; then
    branch_w1_binance_line=""
    main_w1_binance_detail="W1 main-only Binance mypy detail"
  fi
  if [[ "$mode" == "interrupted" ]]; then main_mypy_exit=""; main_mypy_detail=""; fi
  if [[ "$mode" == "exit-127" ]]; then main_mypy_exit="RUN_STAGE_EXIT=MYPY EXIT_CODE=127"; main_mypy_detail="STAGE_MYPY_DETAIL=exit_code:127"; fi
  if [[ "$mode" == "command-mismatch" ]]; then branch_mypy_command="mypy --strict"; fi
  if [[ "$mode" == "ref-mismatch" ]]; then branch_expected="cccccccccccccccccccccccccccccccccccccccc"; fi
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=MYPY COMMAND=mypy
src/crypto_trader/trading_execution.py:20: error: $main_w1_execution_signature
src/crypto_trader/exchanges/binance/spot.py:21: error: $main_w1_binance_detail
src/crypto_trader/q_t_alert_family.py:30: error: W2-only mypy path filter fixture
src/crypto_trader/q_t_onset_observability.py:31: error: SHARED onset mypy detail
src/crypto_trader/unclassified_dependency.py:32: error: UNKNOWN-only mypy path filter fixture
$main_mypy_exit
STAGE_MYPY=FAIL
$main_mypy_detail
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_w1_execution_failure - main baseline W1 failure
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - main baseline W2 failure
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$branch_expected
ACTUAL=$w1sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
src/crypto_trader/early_warning_threshold.py:10:1: E501 W1 threshold Ruff detail
scripts/qt_actionability_scorecard.py:11:1: E501 W1 scorecard Ruff detail
src/crypto_trader/q_t_alert_family.py:12:1: E501 W2 alert-family Ruff detail
src/crypto_trader/q_t_onset_observability.py:13:1: E501 SHARED onset Ruff detail
STAGE_REPOSITORY_RUFF=FAIL
RUN_STAGE=MYPY COMMAND=$branch_mypy_command
src/crypto_trader/trading_execution.py:20: error: W1 execution mypy detail
$branch_w1_binance_line
src/crypto_trader/q_t_alert_family.py:32: error: W2-only branch mypy path filter fixture
src/crypto_trader/q_t_onset_observability.py:33: error: SHARED onset mypy detail
src/crypto_trader/unclassified_dependency.py:34: error: UNKNOWN-only branch mypy path filter fixture
RUN_STAGE_EXIT=MYPY EXIT_CODE=1
STAGE_MYPY=FAIL
STAGE_MYPY_DETAIL=exit_code:1
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_early_warning_threshold.py::test_w1_threshold_failure - AssertionError: W1 threshold
FAILED scripts/test_qt_actionability_scorecard.py::test_w1_scorecard_failure - AssertionError: W1 scorecard
FAILED tests/test_trading_execution.py::test_w1_execution_failure - AssertionError: W1 execution (same main baseline)
FAILED tests/test_binance_spot_adapter.py::test_w1_binance_failure - AssertionError: W1 Binance
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - AssertionError: W2 alert family (same main baseline)
FAILED tests/test_q_t_onset_observability.py::test_w2_onset_failure - AssertionError: W2 onset
FAILED tests/test_q_t_probability_calibration.py::test_w2_calibration_failure - AssertionError: W2 calibration
FAILED tests/test_surge_evaluation.py::test_w2_surge_failure - AssertionError: W2 surge
ERROR src/crypto_trader/q_t_onset_observability.py::test_shared_onset_source_failure - AssertionError: shared source
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FAILURE_COUNT=3
ALL_STAGES=FAIL
===== w2/sample-branch =====
EXPECTED=$w2sha
ACTUAL=$w2sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
src/crypto_trader/q_t_alert_family.py:12:1: E501 W2 alert-family Ruff detail
STAGE_REPOSITORY_RUFF=FAIL
RUN_STAGE_EXIT=REPOSITORY_RUFF EXIT_CODE=1
RUN_STAGE=MYPY COMMAND=mypy
src/crypto_trader/q_t_probability_calibration.py:22: error: W2 calibration mypy detail
src/crypto_trader/q_t_scaling.py:23: error: W2 scaling mypy detail
RUN_STAGE_EXIT=MYPY EXIT_CODE=1
STAGE_MYPY=FAIL
STAGE_MYPY_DETAIL=exit_code:1
RUN_STAGE=W2_SCOPED_RUFF COMMAND=ruff check
STAGE_W2_SCOPED_RUFF=FAIL
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - AssertionError: W2 alert family (same main baseline)
FAILED tests/test_q_t_onset_observability.py::test_w2_onset_failure - AssertionError: W2 onset
FAILED tests/test_q_t_probability_calibration.py::test_w2_calibration_failure - AssertionError: W2 calibration
FAILED tests/test_surge_evaluation.py::test_w2_surge_failure - AssertionError: W2 surge
ERROR src/crypto_trader/q_t_onset_observability.py::test_shared_onset_source_failure - AssertionError: shared source
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FAILURE_COUNT=3
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $main_sha (exit 1)
FAIL: w1/sample-branch at $w1sha (exit 1)
FAIL: w2/sample-branch at $w2sha (exit 1)
ALL_BRANCHES=FAIL
LOG
}

write_comparison_pass_log() {
  local target="$1" main_sha="$2"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_baseline_w1_failure - main baseline detail
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$w1sha
ACTUAL=$w1sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_baseline_w1_failure - same W1 baseline detail
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $main_sha (exit 1)
FAIL: w1/sample-branch at $w1sha (exit 1)
ALL_BRANCHES=FAIL
LOG
}

write_worker_scoped_evidence_log() {
  local target="$1" main_sha="$2"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  local w2sha="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_known_w1_baseline - inherited W1 baseline
FAILED tests/test_q_t_alert_family.py::test_known_w2_baseline - inherited W2 baseline
2 failed in 0.10s
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$w1sha
ACTUAL=$w1sha
RUN_STAGE=THRESHOLD_PYTEST COMMAND=pytest tests/test_early_warning_threshold.py
collected 3 items
3 passed in 0.01s
RUN_STAGE_EXIT=THRESHOLD_PYTEST EXIT_CODE=0
STAGE_THRESHOLD_PYTEST=PASS
RUN_STAGE=SCORECARD_PYTEST COMMAND=pytest scripts/test_qt_actionability_scorecard.py
collected 4 items
1 failed, 3 passed in 0.02s
RUN_STAGE_EXIT=SCORECARD_PYTEST EXIT_CODE=1
STAGE_SCORECARD_PYTEST=FAIL
STAGE_W1_SCOPED_RUFF=PASS
W1_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/early_warning_threshold.py scripts/qt_actionability_scorecard.py
W1_SCOPED_RUFF_EXIT_CODE=0
STAGE_W1_SCOPED_MYPY=PASS
W1_SCOPED_MYPY_COMMAND=mypy scripts/qt_actionability_scorecard.py
W1_SCOPED_MYPY_EXIT_CODE=0
STAGE_W2_SCOPED_RUFF=FAIL
W2_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/q_t_alert_family.py tests/test_q_t_alert_family.py
W2_SCOPED_RUFF_EXIT_CODE=1
STAGE_W1_BASELINE_CAPTURE=PASS
FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS
FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1
FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_known_w1_baseline - inherited baseline
1 failed in 2.10s
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w2/sample-branch =====
EXPECTED=$w2sha
ACTUAL=$w2sha
STAGE_W2_SCOPED_RUFF=PASS
W2_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/q_t_alert_family.py tests/test_q_t_alert_family.py
W2_SCOPED_RUFF_EXIT_CODE=0
STAGE_W2_SCOPED_MYPY=PASS
W2_SCOPED_MYPY_COMMAND=mypy src/crypto_trader/q_t_alert_family.py
W2_SCOPED_MYPY_EXIT_CODE=0
RUN_STAGE=W2_FOCUSED_ALERT_FAMILY COMMAND=pytest tests/test_q_t_alert_family.py
collected 2 items
2 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_ALERT_FAMILY EXIT_CODE=0
STAGE_W2_FOCUSED_ALERT_FAMILY=PASS
RUN_STAGE=W2_FOCUSED_ONSET_OBSERVABILITY COMMAND=pytest tests/test_q_t_onset_observability.py
collected 3 items
3 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_ONSET_OBSERVABILITY EXIT_CODE=0
STAGE_W2_FOCUSED_ONSET_OBSERVABILITY=PASS
RUN_STAGE=W2_FOCUSED_PROBABILITY_CALIBRATION COMMAND=pytest tests/test_q_t_probability_calibration.py
collected 4 items
4 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_PROBABILITY_CALIBRATION EXIT_CODE=0
STAGE_W2_FOCUSED_PROBABILITY_CALIBRATION=PASS
RUN_STAGE=W2_FOCUSED_SURGE_EVALUATION COMMAND=pytest tests/test_surge_evaluation.py
collected 5 items
5 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_SURGE_EVALUATION EXIT_CODE=0
STAGE_W2_FOCUSED_SURGE_EVALUATION=PASS
STAGE_W2_BASELINE_CAPTURE=PASS
W2_MODULE_ALERT_FAMILY_COMMAND=pytest tests/test_q_t_alert_family.py
W2_MODULE_ALERT_FAMILY_EXIT_CODE=0
W2_MODULE_ONSET_OBSERVABILITY_COMMAND=pytest tests/test_q_t_onset_observability.py
W2_MODULE_ONSET_OBSERVABILITY_EXIT_CODE=0
W2_MODULE_PROBABILITY_CALIBRATION_COMMAND=pytest tests/test_q_t_probability_calibration.py
W2_MODULE_PROBABILITY_CALIBRATION_EXIT_CODE=0
W2_MODULE_SURGE_EVALUATION_COMMAND=pytest tests/test_surge_evaluation.py
W2_MODULE_SURGE_EVALUATION_EXIT_CODE=0
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_q_t_alert_family.py::test_known_w2_baseline - inherited baseline
1 failed in 2.20s
STAGE_FULL_PYTEST=FAIL
STAGE_FULL_PYTEST_DETAIL=exit_code:1
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $main_sha (exit 1)
FAIL: w1/sample-branch at $w1sha (exit 1)
FAIL: w2/sample-branch at $w2sha (exit 1)
ALL_BRANCHES=FAIL
LOG
}


write_w2_scoped_mypy_diagnostics_log() {
  local target="$1"
  local fixture_root="$TMP_ROOT/w2-scoped-runner-output"
  local repo="$fixture_root/repo" fakebin="$fixture_root/fakebin"
  local runner_main_sha w2sha runner_exit=0
  mkdir -p "$repo/scripts" "$repo/src/crypto_trader" "$fakebin"
  "$REAL_GIT" -C "$repo" init -b main >/dev/null
  "$REAL_GIT" -C "$repo" config user.name "W2 Scoped Runner Output Test"
  "$REAL_GIT" -C "$repo" config user.email "w2-runner-output@example.invalid"
  for source in q_t_alert_family.py q_t_onset_observability.py q_t_probability_calibration.py q_t_scaling.py surge_evaluation.py trading_execution.py unclassified_dependency.py; do
    printf "# synthetic path placeholder; no W2 implementation is inspected\n" > "$repo/src/crypto_trader/$source"
  done
  cat > "$repo/scripts/run_tests.sh" <<'SH'
#!/usr/bin/env bash
printf "RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader\n"
printf "collected 1 item\n1 passed in 0.01s\n"
printf "RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=0\n"
printf "STAGE_FULL_PYTEST=PASS\n"
printf "STAGE_FAILURE_COUNT=0\nALL_STAGES=PASS\n"
SH
  chmod +x "$repo/scripts/run_tests.sh"
  "$REAL_GIT" -C "$repo" add -- scripts/run_tests.sh src
  "$REAL_GIT" -C "$repo" commit -m "synthetic W2 runner main fixture" >/dev/null
  runner_main_sha="$("$REAL_GIT" -C "$repo" rev-parse HEAD)"
  "$REAL_GIT" -C "$repo" update-ref refs/remotes/origin/main "$runner_main_sha"
  "$REAL_GIT" -C "$repo" switch -c w2/sample-branch >/dev/null
  printf "W2 branch pin fixture\n" > "$repo/w2-fixture.txt"
  "$REAL_GIT" -C "$repo" add -- w2-fixture.txt
  "$REAL_GIT" -C "$repo" commit -m "synthetic W2 runner branch fixture" >/dev/null
  w2sha="$("$REAL_GIT" -C "$repo" rev-parse HEAD)"
  cat > "$fakebin/ruff" <<'SH'
#!/usr/bin/env bash
exit 0
SH
  cat > "$fakebin/mypy" <<'SH'
#!/usr/bin/env bash
cat >&2 <<'DIAGNOSTICS'
src/crypto_trader/q_t_alert_family.py:41: error: W2 scoped alert-family diagnostic [arg-type]
src/crypto_trader/q_t_probability_calibration.py:72: error: W2 scoped calibration diagnostic [arg-type]
src/crypto_trader/q_t_scaling.py:93: error: W2 scoped scaling diagnostic [arg-type]
src/crypto_trader/q_t_onset_observability.py:24: error: SHARED scoped onset diagnostic [arg-type]
src/crypto_trader/trading_execution.py:20: error: W1 scoped dependency diagnostic [arg-type]
src/crypto_trader/unclassified_dependency.py:30: error: UNKNOWN scoped dependency diagnostic [arg-type]
Found 6 errors in 7 files (checked 5 source files)
DIAGNOSTICS
exit 1
SH
  cat > "$fakebin/pytest" <<'SH'
#!/usr/bin/env bash
printf "collected 1 item\n1 passed in 0.01s\n"
exit 0
SH
  chmod +x "$fakebin/ruff" "$fakebin/mypy" "$fakebin/pytest"
  {
    printf "PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS\n"
    printf "===== main =====\nEXPECTED=%s\nACTUAL=%s\n" "$runner_main_sha" "$runner_main_sha"
    printf "RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader\nRUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1\nSTAGE_FULL_PYTEST=FAIL\nALL_STAGES=FAIL\n"
    printf "===== w1/sample-branch =====\nEXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\nACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n"
    printf "RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader\nRUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1\nSTAGE_FULL_PYTEST=FAIL\nALL_STAGES=FAIL\n"
    printf "===== w2/sample-branch =====\nEXPECTED=%s\nACTUAL=%s\n" "$w2sha" "$w2sha"
    printf "RUNNER_OVERRIDE=w2 uses the W2-scoped fail-closed runner for w2/sample-branch.\n"
    if env PATH="$fakebin:$PATH" REPO_ROOT="$repo" W2_MAIN_SHA="$runner_main_sha" W2_EXPECTED_SHA="$w2sha" bash "$W2_SCOPED_RUNNER"; then
      runner_exit=0
    else
      runner_exit=$?
    fi
    printf "FAIL: branch w2/sample-branch at %s (exit %s)\n" "$w2sha" "$runner_exit"
    printf "===== Summary =====\nALL_BRANCHES=FAIL\n"
  } > "$target" 2>&1
  printf "%s\n" "$runner_main_sha" > "$fixture_root/main.sha"
  printf "%s\n" "$w2sha" > "$fixture_root/w2.sha"
  [[ "$runner_exit" -eq 1 ]] || fail "W2 scoped runner fixture did not preserve its mypy failure"
}

run_publisher() {
  local repo="$1" worker="$2" logfile="$3" testexit="$4" mainsha="$5" localbase="$6" out="$7" precheck="${8:-PASS}"
  if ! (
    cd "$repo"
    VM_RESULTS_LOCAL_BASE="$localbase" bash "$PUBLISHER" \
      --worker "$worker" --log "$logfile" --test-exit "$testexit" \
      --main-sha "$mainsha" \
      --command 'bash scripts/vm_test.sh --no-merge main w1/sample-branch w2/sample-branch' \
      --precheck-status "$precheck"
  ) > "$out" 2>&1; then
    cat "$out" >&2
    fail "publisher invocation failed for worker ${worker}"
  fi
}

# 1. Migration preserves each legacy history, then the W1 commit changes only Result 1.
new_fixture migration legacy
ROOT="$TMP_ROOT/migration"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1.out"
contains "$ROOT/w1.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
HEAD_W1="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
PARENT_W1="$("$REAL_GIT" -C "$ROOT/owner" rev-parse "$HEAD_W1^")"
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W1")" == 'VM Result 1.txt' ]] || fail 'W1 append commit changed more than Result 1'
[[ "$(blob_oid "$ROOT/owner" "$HEAD_W1" 'VM Result 2.txt')" == "$(blob_oid "$ROOT/owner" "$PARENT_W1" 'VM Result 2.txt')" ]] || fail 'W1 append changed Result 2 blob'
[[ "$(tree_names "$ROOT/owner" "$HEAD_W1")" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'migration did not produce exactly numbered report files'
contains "$ROOT/owner/VM Result 1.txt" 'LEGACY_HISTORICAL_ARCHIVE_BEGIN source=VM Results W1.txt'
contains "$ROOT/owner/VM Result 1.txt" 'LEGACY_OLD_W1_RECORD'
contains "$ROOT/owner/VM Result 2.txt" 'LEGACY_HISTORICAL_ARCHIVE_BEGIN source=VM Results W2.txt'
contains "$ROOT/owner/VM Result 2.txt" 'LEGACY_OLD_W2_RECORD'
contains "$ROOT/owner/VM Result 1.txt" 'REPORT_WORKER=W1'
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=w1/sample-branch'
contains "$ROOT/owner/VM Result 1.txt" 'INVOCATION_MAIN_SHA='
contains "$ROOT/owner/VM Result 1.txt" 'VM_INVOCATION_EXIT_STATUS=0'
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_SCORECARD_MYPY=PASS'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=main'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=w2/sample-branch'
not_contains "$ROOT/owner/VM Result 1.txt" 'test_w2_failure'
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_SCOPED_RUFF'
W1_ARCHIVE_END="$(grep -n '^LEGACY_HISTORICAL_ARCHIVE_END source=VM Results W1.txt$' "$ROOT/owner/VM Result 1.txt" | cut -d: -f1)"
tail -n "+$((W1_ARCHIVE_END + 1))" "$ROOT/owner/VM Result 1.txt" > "$ROOT/w1-new.txt"
not_contains "$ROOT/w1-new.txt" 'BRANCH=main'
not_contains "$ROOT/w1-new.txt" 'BRANCH=w2/sample-branch'
not_contains "$ROOT/w1-new.txt" 'test_w2_failure'

# 2. Sequential W2 publication changes only Result 2, preserving Result 1 byte-for-byte.
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 1.txt')"
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2.out"
contains "$ROOT/w2.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
HEAD_W2="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
PARENT_W2="$("$REAL_GIT" -C "$ROOT/owner" rev-parse "$HEAD_W2^")"
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W2")" == 'VM Result 2.txt' ]] || fail 'W2 append commit changed more than Result 2'
[[ "$(blob_oid "$ROOT/owner" "$HEAD_W2" 'VM Result 1.txt')" == "$W1_BLOB_BEFORE" ]] || fail 'W2 append changed Result 1 blob'
[[ "$(blob_oid "$ROOT/owner" "$HEAD_W2" 'VM Result 2.txt')" != "$(blob_oid "$ROOT/owner" "$PARENT_W2" 'VM Result 2.txt')" ]] || fail 'W2 append did not change Result 2'
contains "$ROOT/owner/VM Result 2.txt" 'REPORT_WORKER=W2'
contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=w2/sample-branch'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_SCOPED_RUFF=PASS'
not_contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=main'
not_contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=w1/sample-branch'
not_contains "$ROOT/owner/VM Result 2.txt" 'test_w1_failure'
not_contains "$ROOT/owner/VM Result 2.txt" 'SCORECARD_MYPY'

# The last two report commits are independently worker-scoped.
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W1")" == 'VM Result 1.txt' ]] || fail 'W1 commit pathset changed'
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W2")" == 'VM Result 2.txt' ]] || fail 'W2 commit pathset changed'
[[ "$(tree_names "$ROOT/owner" "$HEAD_W2")" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'numbered report tree contains unexpected files'

# 3. Mixed-lane full-suite diagnostics are filtered by worker ownership.
#    src/crypto_trader/q_t_onset_observability.py is byte-identical on W1/W2
#    and is classified SHARED; diagnostics for that source are omitted from
#    both worker reports. tests/test_q_t_onset_observability.py remains a W2
#    test path. Global stage statuses remain FAIL; the full log stays local.
new_fixture scope-filter new
ROOT="$TMP_ROOT/scope-filter"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_scoped_log "$ROOT/vm_test.log" "$MAIN_SHA"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-scope.out"
contains "$ROOT/w1-scope.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
W1_LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/w1-scope.out" | tail -n 1)"
contains "$W1_REPORT" 'DIAGNOSTIC_FILTER_POLICY=explicit_worker_owned_path_allowlist'
contains "$W1_REPORT" 'DIAGNOSTIC_SHARED_PATH_POLICY=omit_from_both_worker_summaries:src/crypto_trader/q_t_onset_observability.py'
contains "$W1_REPORT" 'DIAGNOSTIC_OWNERSHIP_W1=early_warning_threshold,actionability_scorecard,trading_execution,Binance_Spot'
contains "$W1_REPORT" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=FAIL'
contains "$W1_REPORT" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$W1_REPORT" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=3'
contains "$W1_REPORT" 'STAGE_REPOSITORY_RUFF=FAIL'
contains "$W1_REPORT" 'STAGE_MYPY=FAIL'
contains "$W1_REPORT" 'STAGE_FULL_PYTEST=FAIL'
contains "$W1_REPORT" 'early_warning_threshold.py:10:1: E501 W1 threshold Ruff detail'
contains "$W1_REPORT" 'qt_actionability_scorecard.py:11:1: E501 W1 scorecard Ruff detail'
contains "$W1_REPORT" 'trading_execution.py:20: error: W1 execution mypy detail'
contains "$W1_REPORT" 'binance/spot.py:21: error: W1 Binance mypy detail'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_POLICY=no_new_branch_signatures'
contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=PASS'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=PASS'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_RESOLUTION_STATUS=NONE'
contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_COMMON_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=0'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=0'
not_contains "$W1_REPORT" 'W2-only mypy path filter fixture'
not_contains "$W1_REPORT" 'SHARED onset mypy detail'
not_contains "$W1_REPORT" 'UNKNOWN-only mypy path filter fixture'
contains "$W1_REPORT" 'tests/test_early_warning_threshold.py::test_w1_threshold_failure'
contains "$W1_REPORT" 'scripts/test_qt_actionability_scorecard.py::test_w1_scorecard_failure'
contains "$W1_REPORT" 'tests/test_trading_execution.py::test_w1_execution_failure'
contains "$W1_REPORT" 'tests/test_binance_spot_adapter.py::test_w1_binance_failure'
not_contains "$W1_REPORT" 'q_t_alert_family.py'
not_contains "$W1_REPORT" 'q_t_probability_calibration.py'
not_contains "$W1_REPORT" 'q_t_scaling.py'
not_contains "$W1_REPORT" 'surge_evaluation.py'
not_contains "$W1_REPORT" 'test_q_t_alert_family.py::'
not_contains "$W1_REPORT" 'test_q_t_onset_observability.py::'
not_contains "$W1_REPORT" 'test_q_t_probability_calibration.py::'
not_contains "$W1_REPORT" 'test_surge_evaluation.py::'
not_contains "$W1_REPORT" 'src/crypto_trader/q_t_onset_observability.py:'
contains "$W1_LOCAL_DIR/vm_test.log" 'SHARED onset Ruff detail'
contains "$W1_LOCAL_DIR/vm_test.log" 'test_w2_surge_failure'

# A branch-only signature is a regression and must remain FAIL.
write_scoped_log "$ROOT/mypy-mismatch.log" "$MAIN_SHA" mismatch
run_publisher "$ROOT/owner" W1 "$ROOT/mypy-mismatch.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-mypy-mismatch.out"
contains "$ROOT/w1-mypy-mismatch.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=FAIL'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=FAIL'
contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_COMMON_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=1'
not_contains "$W1_REPORT" 'W1 main-only execution mypy detail'

# Main-only reductions with zero branch-only signatures are a no-new PASS;
# their source-level attribution remains explicitly NEEDS_REVIEW. Use a unique
# main-only marker because each synthetic report appends to the same report file.
write_scoped_log "$ROOT/mypy-reduction.log" "$MAIN_SHA" reduction
run_publisher "$ROOT/owner" W1 "$ROOT/mypy-reduction.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-mypy-reduction.out"
contains "$ROOT/w1-mypy-reduction.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=PASS'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=NEEDS_REVIEW'
contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_COMMON_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=0'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_RESOLUTION_STATUS=NEEDS_REVIEW'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_PATH=src/crypto_trader/exchanges/binance/spot.py COUNT=1'
not_contains "$W1_REPORT" 'W1 main-only Binance mypy detail'

# Missing exit, command mismatch and ref mismatch must leave comparison NOT_AVAILABLE.
for mode in interrupted command-mismatch ref-mismatch exit-127; do
  write_scoped_log "$ROOT/mypy-$mode.log" "$MAIN_SHA" "$mode"
  run_publisher "$ROOT/owner" W1 "$ROOT/mypy-$mode.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-mypy-$mode.out"
  contains "$ROOT/w1-mypy-$mode.out" 'RESULTS_PUBLISH=PASS'
  fetch_reports "$ROOT/owner"
  W1_REPORT="$ROOT/owner/VM Result 1.txt"
  contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=NOT_AVAILABLE'
  contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=NOT_AVAILABLE'
  contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=unknown'
  contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=unknown'
done
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2-scope.out"
contains "$ROOT/w2-scope.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W2_REPORT="$ROOT/owner/VM Result 2.txt"
W2_LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/w2-scope.out" | tail -n 1)"
contains "$W2_REPORT" 'DIAGNOSTIC_OWNERSHIP_W2=qt_alert_family,qt_onset_tests,qt_probability_calibration,qt_scaling,surge_evaluation'
contains "$W2_REPORT" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=FAIL'
contains "$W2_REPORT" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$W2_REPORT" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=3'
contains "$W2_REPORT" 'STAGE_REPOSITORY_RUFF=FAIL'
contains "$W2_REPORT" 'STAGE_MYPY=FAIL'
contains "$W2_REPORT" 'STAGE_FULL_PYTEST=FAIL'
contains "$W2_REPORT" 'q_t_alert_family.py:12:1: E501 W2 alert-family Ruff detail'
contains "$W2_REPORT" 'q_t_probability_calibration.py:22: error: W2 calibration mypy detail'
contains "$W2_REPORT" 'q_t_scaling.py:23: error: W2 scaling mypy detail'
contains "$W2_REPORT" 'tests/test_q_t_alert_family.py::test_w2_alert_family_failure'
contains "$W2_REPORT" 'tests/test_q_t_onset_observability.py::test_w2_onset_failure'
contains "$W2_REPORT" 'tests/test_q_t_probability_calibration.py::test_w2_calibration_failure'
contains "$W2_REPORT" 'tests/test_surge_evaluation.py::test_w2_surge_failure'
not_contains "$W2_REPORT" 'early_warning_threshold.py'
not_contains "$W2_REPORT" 'qt_actionability_scorecard.py'
not_contains "$W2_REPORT" 'trading_execution.py'
not_contains "$W2_REPORT" 'binance/spot.py'
not_contains "$W2_REPORT" 'test_early_warning_threshold.py::'
not_contains "$W2_REPORT" 'test_qt_actionability_scorecard.py::'
not_contains "$W2_REPORT" 'test_trading_execution.py::'
not_contains "$W2_REPORT" 'test_binance_spot_adapter.py::'
not_contains "$W2_REPORT" 'src/crypto_trader/q_t_onset_observability.py:'
not_contains "$W2_REPORT" 'SHARED onset mypy detail'
contains "$W2_LOCAL_DIR/vm_test.log" 'SHARED onset mypy detail'
contains "$W2_LOCAL_DIR/vm_test.log" 'test_w1_threshold_failure'
W2_BLOB_AFTER="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
[[ "$W1_BLOB_BEFORE" == "$W2_BLOB_AFTER" ]] || fail 'W2 scope-filter append changed Result 1 counterpart blob'

# 3b. W2-scoped mypy diagnostics are captured from the exact RUN_STAGE output.
#     W2-owned diagnostics belong only in Result 2; the shared onset source is
#     omitted under the explicit SHARED policy and remains in the local log.
new_fixture w2-scoped-mypy-diagnostics new
ROOT="$TMP_ROOT/w2-scoped-mypy-diagnostics"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_w2_scoped_mypy_diagnostics_log "$ROOT/vm_test.log" "$MAIN_SHA"
W2_RUN_MAIN_SHA="$(cat "$TMP_ROOT/w2-scoped-runner-output/main.sha")"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$W2_RUN_MAIN_SHA" "$ROOT/local" "$ROOT/w1-scoped-mypy.out"
contains "$ROOT/w1-scoped-mypy.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
contains "$W1_REPORT" 'DIAGNOSTIC_SHARED_PATH_POLICY=omit_from_both_worker_summaries:src/crypto_trader/q_t_onset_observability.py'
not_contains "$W1_REPORT" 'RUN_STAGE_COMMAND_W2_SCOPED_MYPY='
not_contains "$W1_REPORT" 'W2 scoped alert-family diagnostic'
not_contains "$W1_REPORT" 'W2 scoped calibration diagnostic'
not_contains "$W1_REPORT" 'W2 scoped scaling diagnostic'
not_contains "$W1_REPORT" 'SHARED scoped onset diagnostic'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_INVENTORY_STATUS=CAPTURED'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_DIAGNOSTIC_TOTAL_COUNT=6'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_OWNED_COUNT=3'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_SHARED_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_UNKNOWN_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_BEGIN'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_PATH=src/crypto_trader/trading_execution.py OWNER=W1 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_DIAGNOSTIC=src/crypto_trader/trading_execution.py:20: error: W1 scoped dependency diagnostic'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_END'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_PATH=src/crypto_trader/q_t_alert_family.py OWNER=W2 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_PATH=src/crypto_trader/q_t_probability_calibration.py OWNER=W2 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_PATH=src/crypto_trader/q_t_scaling.py OWNER=W2 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_SHARED_PATH=src/crypto_trader/q_t_onset_observability.py OWNER=SHARED COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_UNKNOWN_PATH=src/crypto_trader/unclassified_dependency.py OWNER=UNKNOWN COUNT=1'
contains "$W1_REPORT" 'trading_execution.py:20: error: W1 scoped dependency diagnostic'

# If the scoped mypy process is unavailable (e.g. tool missing), the inventory
# is NOT_AVAILABLE rather than a misleading CAPTURED zero/partial diagnostic set.
sed 's/RUN_STAGE_EXIT=W2_SCOPED_MYPY EXIT_CODE=1/RUN_STAGE_EXIT=W2_SCOPED_MYPY EXIT_CODE=127/' \
  "$ROOT/vm_test.log" > "$ROOT/vm_test-w2-mypy-127.log"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test-w2-mypy-127.log" 1 "$W2_RUN_MAIN_SHA" "$ROOT/local" "$ROOT/w1-scoped-mypy-127.out"
contains "$ROOT/w1-scoped-mypy-127.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_INVENTORY_STATUS=NOT_AVAILABLE'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_DIAGNOSTIC_TOTAL_COUNT=unknown'
not_contains "$W1_REPORT" 'W1 scoped dependency diagnostic'
not_contains "$W1_REPORT" 'W2 scoped alert-family diagnostic'
not_contains "$W1_REPORT" 'W2 scoped calibration diagnostic'
not_contains "$W1_REPORT" 'W2 scoped scaling diagnostic'
not_contains "$W1_REPORT" 'SHARED scoped onset diagnostic'
not_contains "$W1_REPORT" 'UNKNOWN scoped dependency diagnostic'
# Capture the updated Result 1 blob after the W1 retry so the following W2
# append proves it leaves the latest counterpart byte-identical.
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 1 "$W2_RUN_MAIN_SHA" "$ROOT/local" "$ROOT/w2-scoped-mypy.out"
contains "$ROOT/w2-scoped-mypy.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W2_REPORT="$ROOT/owner/VM Result 2.txt"
W2_LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/w2-scoped-mypy.out" | tail -n 1)"
contains "$W2_REPORT" 'DIAGNOSTIC_SHARED_PATH_POLICY=omit_from_both_worker_summaries:src/crypto_trader/q_t_onset_observability.py'
contains "$W2_REPORT" 'STAGE_W2_SCOPED_MYPY=FAIL'
contains "$W2_REPORT" 'STAGE_W2_SCOPED_MYPY_DETAIL=exit_code:1'
contains "$W2_REPORT" 'RUN_STAGE_COMMAND_W2_SCOPED_MYPY=mypy src/crypto_trader/q_t_alert_family.py'
contains "$W2_REPORT" 'RUN_STAGE_EXIT_CODE_W2_SCOPED_MYPY=1'
contains "$W2_REPORT" 'q_t_alert_family.py:41: error: W2 scoped alert-family diagnostic'
contains "$W2_REPORT" 'q_t_probability_calibration.py:72: error: W2 scoped calibration diagnostic'
contains "$W2_REPORT" 'q_t_scaling.py:93: error: W2 scoped scaling diagnostic'
not_contains "$W2_REPORT" 'SHARED scoped onset diagnostic'
not_contains "$W2_REPORT" 'W1 scoped dependency diagnostic'
not_contains "$W2_REPORT" 'trading_execution.py'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_INVENTORY_STATUS=CAPTURED'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_TOTAL_COUNT=6'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_W2_OWNED_COUNT=3'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_SHARED_COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_UNKNOWN_COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_OTHER_WORKER_COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_PATH=src/crypto_trader/q_t_onset_observability.py OWNER=SHARED COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_PATH=src/crypto_trader/unclassified_dependency.py OWNER=UNKNOWN COUNT=1'
not_contains "$W2_REPORT" 'W1 scoped dependency diagnostic'
not_contains "$W2_REPORT" 'UNKNOWN scoped dependency diagnostic'
[[ "$W1_BLOB_BEFORE" == "$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')" ]] || fail 'W2 scoped mypy append changed Result 1 counterpart blob'
contains "$W2_LOCAL_DIR/vm_test.log" 'SHARED scoped onset diagnostic'
contains "$W2_LOCAL_DIR/vm_test.log" 'W1 scoped dependency diagnostic'
contains "$W2_LOCAL_DIR/vm_test.log" 'UNKNOWN scoped dependency diagnostic'

# 4. A worker's full-suite failures identical to main are a clean comparison.
new_fixture comparison-pass new
ROOT="$TMP_ROOT/comparison-pass"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_comparison_pass_log "$ROOT/vm_test.log" "$MAIN_SHA"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/comparison-pass.out"
contains "$ROOT/comparison-pass.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
contains "$ROOT/owner/VM Result 1.txt" 'ALL_STAGES=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=main'

# 4b. Selected-worker scoped overrides, exact stage exits, pytest counts and
#     baseline-capture metadata survive the report without cross-lane leakage.
new_fixture scoped-evidence new
ROOT="$TMP_ROOT/scoped-evidence"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_worker_scoped_evidence_log "$ROOT/vm_test.log" "$MAIN_SHA"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-evidence.out"
contains "$ROOT/w1-evidence.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W1_SCOPED_RUFF=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/early_warning_threshold.py scripts/qt_actionability_scorecard.py'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_RUFF_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_MYPY_COMMAND=mypy scripts/qt_actionability_scorecard.py'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_MYPY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W1_SCOPED_MYPY=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W1_BASELINE_CAPTURE=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COMMAND_THRESHOLD_PYTEST=pytest tests/test_early_warning_threshold.py'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_EXIT_CODE_THRESHOLD_PYTEST=0'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COUNTS_THRESHOLD_PYTEST COLLECTED=3 PASSED=3 FAILED=0'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COMMAND_SCORECARD_PYTEST=pytest scripts/test_qt_actionability_scorecard.py'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_EXIT_CODE_SCORECARD_PYTEST=1'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COUNTS_SCORECARD_PYTEST COLLECTED=4 PASSED=3 FAILED=1'
grep -Fxq 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS' "$ROOT/owner/VM Result 1.txt" || fail 'W1 proof-bearing comparison was not PASS'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 1.txt" 'ALL_STAGES=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W2_SCOPED_RUFF'
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_SCOPED_RUFF_COMMAND='
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_SCOPED_MYPY_COMMAND='
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_BASELINE_FAILURE_COUNT'
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2-evidence.out"
contains "$ROOT/w2-evidence.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_SCOPED_RUFF=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/q_t_alert_family.py tests/test_q_t_alert_family.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_RUFF_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_MYPY_COMMAND=mypy src/crypto_trader/q_t_alert_family.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_MYPY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_SCOPED_MYPY=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_BASELINE_CAPTURE=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_ALERT_FAMILY=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_ONSET_OBSERVABILITY=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_PROBABILITY_CALIBRATION=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_SURGE_EVALUATION=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_BASELINE_CAPTURE_STATUS=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 2.txt" 'W2_BASELINE_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 2.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 2.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0'
grep -Fxq 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS' "$ROOT/owner/VM Result 2.txt" || fail 'W2 proof-bearing comparison was not PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_COMMAND=pytest tests/test_q_t_alert_family.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_COLLECTED=2'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_PASSED=2'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_COMMAND=pytest tests/test_q_t_onset_observability.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_COLLECTED=3'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_PASSED=3'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_COMMAND=pytest tests/test_q_t_probability_calibration.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_COLLECTED=4'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_PASSED=4'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_COMMAND=pytest tests/test_surge_evaluation.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_COLLECTED=5'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_PASSED=5'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'RUN_STAGE_COMMAND_FULL_PYTEST=pytest --cov=crypto_trader'
contains "$ROOT/owner/VM Result 2.txt" 'RUN_STAGE_EXIT_CODE_FULL_PYTEST=1'
contains "$ROOT/owner/VM Result 2.txt" 'RUN_STAGE_COUNTS_FULL_PYTEST COLLECTED=1 PASSED=unknown FAILED=1'
contains "$ROOT/owner/VM Result 2.txt" 'ALL_STAGES=FAIL'
not_contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W1_SCOPED_RUFF'
not_contains "$ROOT/owner/VM Result 2.txt" 'W1_BASELINE_FAILURE_COUNT'
[[ "$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')" == "$W1_BLOB_BEFORE" ]] || fail 'W2 scoped evidence append changed Result 1 counterpart blob'
[[ "$(tree_names "$ROOT/owner" HEAD)" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'scoped evidence fixture changed report tree'

# 5b. A worker full-pytest run without any main branch section is NOT_AVAILABLE.
new_fixture no-main-section new
ROOT="$TMP_ROOT/no-main-section"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== w1/sample-branch =====
EXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_worker_failure_without_main - worker failure
1 failed in 0.10s
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== Summary =====
FAIL: w1/sample-branch at aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa (exit 1)
ALL_BRANCHES=FAIL
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/no-main.out"
contains "$ROOT/no-main.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=w1/sample-branch'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=main'

# 5. A baseline comparison is NOT_AVAILABLE when main's full pytest never ran.
new_fixture comparison-unavailable new
ROOT="$TMP_ROOT/comparison-unavailable"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$MAIN_SHA
ACTUAL=$MAIN_SHA
STAGE_FULL_PYTEST=FAIL
STAGE_FULL_PYTEST_DETAIL=missing_required_executable:pytest
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_baseline_w1_failure - W1 test failure
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $MAIN_SHA (exit 1)
FAIL: w1/sample-branch at aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa (exit 1)
ALL_BRANCHES=FAIL
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/comparison-unavailable.out"
contains "$ROOT/comparison-unavailable.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=unknown'

# 5c. A main full-pytest heading without an exit record is incomplete evidence.
new_fixture incomplete-main new
ROOT="$TMP_ROOT/incomplete-main"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$MAIN_SHA
ACTUAL=$MAIN_SHA
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_incomplete_main_baseline - interrupted baseline
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_incomplete_worker_run - worker failure
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $MAIN_SHA (exit 1)
FAIL: w1/sample-branch at aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa (exit 1)
ALL_BRANCHES=FAIL
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/incomplete-main.out"
contains "$ROOT/incomplete-main.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=unknown'

# 6. A W1 failure is recorded independently of invocation-level status.
new_fixture fail new
ROOT="$TMP_ROOT/fail"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" FAIL PASS
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/fail.out"
contains "$ROOT/fail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'VM_INVOCATION_EXIT_STATUS=1'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH_RUNNER_EXIT_STATUS=1'
not_contains "$ROOT/owner/VM Result 1.txt" 'test_w2_failure'

# 4. Missing worker branch creates a not-started failure only in that worker report.
new_fixture missing new
ROOT="$TMP_ROOT/missing"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$MAIN_SHA
ACTUAL=$MAIN_SHA
ALL_STAGES=PASS
===== w2/sample-branch =====
EXPECTED=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
ACTUAL=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
ALL_STAGES=PASS
===== Summary =====
PASS: main at $MAIN_SHA
PASS: w2/sample-branch at bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
ALL_BRANCHES=PASS
LOG
W2_BEFORE="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 2.txt')"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/missing.out"
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=RUN_NOT_STARTED'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W2_SCOPED_RUFF'
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_BASELINE_FAILURE_COUNT=1'
[[ "$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 2.txt')" == "$W2_BEFORE" ]] || fail 'missing W1 branch changed Result 2'

# 4c. A stale branch SHA is downgraded even if the summary says PASS.
new_fixture stale-sha new
ROOT="$TMP_ROOT/stale-sha"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
sed -i '0,/ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/s//ACTUAL=cccccccccccccccccccccccccccccccccccccccc/' "$ROOT/vm_test.log"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/stale-sha.out"
contains "$ROOT/stale-sha.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'EXPECTED_SHA=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
contains "$ROOT/owner/VM Result 1.txt" 'ACTUAL_SHA=cccccccccccccccccccccccccccccccccccccccc'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
contains "$ROOT/owner/VM Result 1.txt" 'PUBLISHER_GUARD=PASS_SUMMARY_DOWNGRADED_DUE_TO_MISSING_OR_MISMATCHED_STAGE_REF'

# 5. Push rejection retains only the selected report and complete local VM log.
new_fixture pushfail new
ROOT="$TMP_ROOT/pushfail"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
mkdir -p "$ROOT/remote.git/hooks"
cat > "$ROOT/remote.git/hooks/pre-receive" <<'HOOK'
#!/bin/sh
echo 'controlled publisher rejection' >&2
exit 1
HOOK
chmod +x "$ROOT/remote.git/hooks/pre-receive"
if run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/pushfail.out"; then
  fail 'publisher passed after rejected push'
fi
contains "$ROOT/pushfail.out" 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'
LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/pushfail.out" | tail -n 1)"
[[ -f "$LOCAL_DIR/VM Result 1.txt" ]] || fail 'selected local report not retained'
[[ -f "$LOCAL_DIR/vm_test.log" ]] || fail 'full local VM log not retained'
[[ ! -f "$LOCAL_DIR/VM Result 2.txt" ]] || fail 'counterpart local report unexpectedly created'

# 6. A concurrent W2 update is not lost when W1's first push races.
new_fixture race new
ROOT="$TMP_ROOT/race"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/racer" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/racer" config user.name "Concurrent Publisher"
"$REAL_GIT" -C "$ROOT/racer" config user.email "concurrent-publisher@example.invalid"
"$REAL_GIT" -C "$ROOT/racer" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/racer" checkout -B vm-results origin/vm-results >/dev/null 2>&1
mkdir -p "$ROOT/fakebin"
cat > "$ROOT/fakebin/git" <<'SHIM'
#!/usr/bin/env bash
set -e
if [[ "${1:-}" == "-C" && "${3:-}" == "push" && ! -f "${VM_RESULTS_RACE_MARKER:?}" ]]; then
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" checkout vm-results >/dev/null 2>&1
  printf 'CONCURRENT_W2_RECORD\n' >> "$VM_RESULTS_RACER_REPO/VM Result 2.txt"
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" add -- 'VM Result 2.txt'
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" commit -m 'concurrent W2 append' >/dev/null
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" push origin vm-results >/dev/null 2>&1
  : > "$VM_RESULTS_RACE_MARKER"
fi
exec "$REAL_GIT_FOR_TEST" "$@"
SHIM
chmod +x "$ROOT/fakebin/git"
(
  cd "$ROOT/owner"
  PATH="$ROOT/fakebin:$PATH" REAL_GIT_FOR_TEST="$REAL_GIT" \
  VM_RESULTS_RACER_REPO="$ROOT/racer" VM_RESULTS_RACE_MARKER="$ROOT/raced.once" \
  VM_RESULTS_LOCAL_BASE="$ROOT/local" \
    bash "$PUBLISHER" --worker W1 --log "$ROOT/vm_test.log" --test-exit 0 --main-sha "$MAIN_SHA" \
      --command 'bash scripts/vm_test.sh --no-merge main w1/sample-branch w2/sample-branch' --precheck-status PASS
) > "$ROOT/race.out" 2>&1 || { cat "$ROOT/race.out" >&2; fail 'concurrent retry did not complete'; }
contains "$ROOT/race.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
RACE_HEAD="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
RACE_PARENT="$("$REAL_GIT" -C "$ROOT/owner" rev-parse "$RACE_HEAD^")"
contains "$ROOT/owner/VM Result 2.txt" 'CONCURRENT_W2_RECORD'
[[ "$(commit_paths "$ROOT/owner" "$RACE_HEAD")" == 'VM Result 1.txt' ]] || fail 'race retry commit was not W1-only'
[[ "$(blob_oid "$ROOT/owner" "$RACE_HEAD" 'VM Result 2.txt')" == "$(blob_oid "$ROOT/owner" "$RACE_PARENT" 'VM Result 2.txt')" ]] || fail 'W1 retry changed concurrently updated Result 2'

# 7. Refresh a stale report ref after a root rewrite and preserve the replacement legacy history.
new_fixture rewrite legacy
ROOT="$TMP_ROOT/rewrite"
MAIN_SHA="$(cat "$ROOT/main.sha")"
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/rewriter" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" config user.name "Report Root Rewriter"
"$REAL_GIT" -C "$ROOT/rewriter" config user.email "report-root-rewriter@example.invalid"
"$REAL_GIT" -C "$ROOT/rewriter" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" checkout -B vm-results origin/vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" switch --orphan vm-results-reset >/dev/null 2>&1
printf 'rewritten W1 archive\n' > "$ROOT/rewriter/VM Results W1.txt"
printf 'rewritten W2 archive\n' > "$ROOT/rewriter/VM Results W2.txt"
"$REAL_GIT" -C "$ROOT/rewriter" add -- 'VM Results W1.txt' 'VM Results W2.txt'
"$REAL_GIT" -C "$ROOT/rewriter" commit -m 'rewrite legacy report root' >/dev/null
"$REAL_GIT" -C "$ROOT/rewriter" push --force origin HEAD:refs/heads/vm-results >/dev/null 2>&1
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/rewrite.out"
contains "$ROOT/rewrite.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'rewritten W1 archive'
contains "$ROOT/owner/VM Result 2.txt" 'rewritten W2 archive'
contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=w2/sample-branch'
[[ "$(tree_names "$ROOT/owner" origin/vm-results)" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'rewritten result tree is not exactly the two numbered reports'

# 8. The script uses a guarded one-time root migration and non-force normal pushes.
grep -Fq -- '--force-with-lease="refs/heads/vm-results:$REMOTE"' "$PUBLISHER" || fail 'one-time migration is not lease guarded'
grep -Fq -- 'push origin HEAD:refs/heads/vm-results' "$PUBLISHER" || fail 'normal non-force report push missing'
if grep -Eq 'git .*push .*--force([[:space:]]|$)' "$PUBLISHER"; then fail 'unguarded force push found'; fi

# 9. The owner command extracts both candidate scripts and calls publishers independently.
AGENTS_FILE="$SCRIPT_DIR/../AGENTS.md"
if [[ -f "$AGENTS_FILE" ]]; then
  awk 'BEGIN { fence=sprintf("%c%c%c",96,96,96) } /^## 5\. THE OWNER.S TEST COMMAND/{inside=1;next} inside && substr($0,1,3)==fence {if (!seen) {seen=1; next} else exit} seen {print}' "$AGENTS_FILE" > "$TMP_ROOT/owner-command.txt"
  if grep -Eq '(^|[;&|[:space:]])(set[[:space:]]+-e|exit|exec|logout)([[:space:];&|]|$)' "$TMP_ROOT/owner-command.txt"; then fail 'owner command contains tmux-terminating directive'; fi
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/publish_vm_results.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/test_publish_vm_results.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/run_tests_w2_scoped.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/test_run_tests_w2_scoped.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'VM_TEST_PATH="$CANDIDATE_PUBLISHER_ROOT/scripts/vm_test.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'VM_W2_RUNNER_OVERRIDE=$CANDIDATE_W2_RUNNER_PATH'
  contains "$TMP_ROOT/owner-command.txt" 'W2_EXPECTED_SHA=$W2_EXPECTED_SHA'
  contains "$TMP_ROOT/owner-command.txt" 'PRECHECK_DETAIL_LOG="/tmp/vm_publisher_precheck.details.log"'
  contains "$TMP_ROOT/owner-command.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL'
  contains "$TMP_ROOT/owner-command.txt" 'PUBLISHER_HARNESS_FAILURE_CASE='
  contains "$TMP_ROOT/owner-command.txt" 'PUBLISHER_HARNESS_FAILURE_LINE='
  contains "$TMP_ROOT/owner-command.txt" 'HARNESS_FAILURE_CASE_ID'
  contains "$TMP_ROOT/owner-command.txt" 'HARNESS_FAILURE_LINE'
  contains "$TMP_ROOT/owner-command.txt" '--worker W1'
  contains "$TMP_ROOT/owner-command.txt" '--worker W2'
  contains "$TMP_ROOT/owner-command.txt" 'RESULTS_PUBLISH_W1_EXIT=$?'
  contains "$TMP_ROOT/owner-command.txt" 'RESULTS_PUBLISH_W2_EXIT=$?'
  contains "$TMP_ROOT/owner-command.txt" 'VM_TEST_EXIT=$?'
  contains "$TMP_ROOT/owner-command.txt" 'PRECHECK_DETAIL_LOG="/tmp/vm_publisher_precheck.details.log"'
  contains "$TMP_ROOT/owner-command.txt" 'cat "$PRECHECK_STAGE_LOG"'
  contains "$TMP_ROOT/owner-command.txt" '===== PRECHECK_STAGE=%s EXIT_CODE=%s COMMAND='
  contains "$TMP_ROOT/owner-command.txt" 'Publisher precheck diagnostics retained at %s'
  contains "$TMP_ROOT/owner-command.txt" 'if "${VM_TEST_ENV[@]}" bash "$VM_TEST_PATH" --no-merge "${VM_BRANCHES[@]}"'
  [[ "$(grep -Fc 'if "${VM_TEST_ENV[@]}" bash "$VM_TEST_PATH" --no-merge "${VM_BRANCHES[@]}"' "$TMP_ROOT/owner-command.txt")" -eq 1 ]] || fail 'owner command must run candidate vm_test once'
fi
if [[ -f "$AGENTS_FILE" ]]; then
  awk '/^S0 SYNC\./ {inside=1} /^S1 MERGE PHASE/ {inside=0} inside {print}' "$AGENTS_FILE" > "$TMP_ROOT/s0-sync.txt"
  contains "$TMP_ROOT/s0-sync.txt" "git fetch origin vm-results && git show origin/vm-results:'VM Result 1.txt'"
  contains "$TMP_ROOT/s0-sync.txt" "git fetch origin vm-results && git show origin/vm-results:'VM Result 2.txt'"
  not_contains "$TMP_ROOT/s0-sync.txt" 'origin/vm-results:"VM Results W1.txt"'
  not_contains "$TMP_ROOT/s0-sync.txt" 'origin/vm-results:"VM Results W2.txt"'
fi

# 10. Publisher-harness precheck identity is bounded and W1-only.
new_fixture publisher-precheck-detail new
ROOT="$TMP_ROOT/publisher-precheck-detail"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1
W1_PUBLISHER_HARNESS_FAILURE_DETAIL=CASE:scope-filter:LINE:523
SHELL_CHECKS=FAIL
VM_TEST_NOT_STARTED=precheck_failure
LOG
W2_BLOB_BEFORE="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 2.txt')"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-precheck-detail.out" FAIL
contains "$ROOT/w1-precheck-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_DETAIL_BLOB="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 1.txt')"
W1_DETAIL_HEAD="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
[[ "$(commit_paths "$ROOT/owner" "$W1_DETAIL_HEAD")" == 'VM Result 1.txt' ]] || fail 'W1 detail commit pathset is not Result 1 only'
[[ "$(blob_oid "$ROOT/owner" "$W1_DETAIL_HEAD" 'VM Result 2.txt')" == "$W2_BLOB_BEFORE" ]] || fail 'W1 detail publication changed Result 2 blob'
contains "$ROOT/owner/VM Result 1.txt" 'PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1'
contains "$ROOT/owner/VM Result 1.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=CASE:scope-filter:LINE:523'
not_contains "$ROOT/owner/VM Result 1.txt" 'PUBLISHER_HARNESS_FAILURE_CASE='
not_contains "$ROOT/owner/VM Result 1.txt" '/tmp/private'
PRECHECK_DETAIL_LINE="$(grep -F 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=' "$ROOT/owner/VM Result 1.txt" | tail -n 1)"
[[ "${#PRECHECK_DETAIL_LINE}" -le 140 ]] || fail 'published detail exceeded size bound'
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2-precheck-detail.out" FAIL
contains "$ROOT/w2-precheck-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 2.txt" 'PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1'
not_contains "$ROOT/owner/VM Result 2.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL'
not_contains "$ROOT/owner/VM Result 2.txt" 'PUBLISHER_HARNESS_FAILURE_CASE='
not_contains "$ROOT/owner/VM Result 2.txt" 'CASE:scope-filter:LINE:523'
[[ "$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 1.txt')" == "$W1_DETAIL_BLOB" ]] || fail 'W2 detail publication changed Result 1 blob'
W2_DETAIL_HEAD="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
[[ "$(commit_paths "$ROOT/owner" "$W2_DETAIL_HEAD")" == 'VM Result 2.txt' ]] || fail 'W2 detail commit pathset is not Result 2 only'

# 10b. Missing or unsafe detail must be explicit NOT_AVAILABLE.
new_fixture publisher-precheck-unavailable new
ROOT="$TMP_ROOT/publisher-precheck-unavailable"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1
SHELL_CHECKS=FAIL
VM_TEST_NOT_STARTED=precheck_failure
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/no-detail.out" FAIL
contains "$ROOT/no-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=NOT_AVAILABLE'

new_fixture publisher-precheck-unsafe new
ROOT="$TMP_ROOT/publisher-precheck-unsafe"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1
W1_PUBLISHER_HARNESS_FAILURE_DETAIL=CASE:bad;TOKEN=sample-secret;PATH=/tmp/private/key.txt
SHELL_CHECKS=FAIL
VM_TEST_NOT_STARTED=precheck_failure
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/unsafe-detail.out" FAIL
contains "$ROOT/unsafe-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=NOT_AVAILABLE'
not_contains "$ROOT/owner/VM Result 1.txt" 'sample-secret'
not_contains "$ROOT/owner/VM Result 1.txt" '/tmp/private'
UNSAFE_DETAIL_LINE="$(grep -F 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=' "$ROOT/owner/VM Result 1.txt" | tail -n 1)"
[[ "${#UNSAFE_DETAIL_LINE}" -le 140 ]] || fail 'NOT_AVAILABLE field exceeded size bound'

# 11. Independent status capture does not propagate into the interactive shell.
set +e
bash -c '
  if false; then RESULTS_PUBLISH_W1_EXIT=0; else RESULTS_PUBLISH_W1_EXIT=$?; fi
  if false; then RESULTS_PUBLISH_W2_EXIT=0; else RESULTS_PUBLISH_W2_EXIT=$?; fi
  printf "W1=%s W2=%s\\n" "$RESULTS_PUBLISH_W1_EXIT" "$RESULTS_PUBLISH_W2_EXIT"
' > "$TMP_ROOT/status.out" 2>&1
CALLER_EXIT=$?
set -e
[[ "$CALLER_EXIT" -eq 0 ]] || fail 'worker publication status capture propagated failure'
contains "$TMP_ROOT/status.out" 'W1=1 W2=1'

printf 'PASS: worker-isolated vm-results publisher regression harness (worker-scoped stage/exit/count metadata, real W2 scoped-runner output ownership inventory, W1/W2 one-path commits, baseline PASS/FAIL/NOT_AVAILABLE, no-main and RUN_NOT_STARTED, stale SHA, push retention, concurrency and tmux-safe status capture)\n'
 "$TMP_ROOT/failure-marker-smoke.out" || fail "failure line marker missing or invalid"
if bash "$SCRIPT_DIR/test_publish_vm_results.sh" --self-test-failure-marker marker-helper --through-helper > "$TMP_ROOT/failure-marker-helper.out" 2>&1; then
  fail "helper failure marker self-test unexpectedly succeeded"
fi
contains "$TMP_ROOT/failure-marker-helper.out" 'PUBLISHER_HARNESS_FAILURE_CASE=marker-helper'
expected_helper_line="$(sed -n 's/^PUBLISHER_HARNESS_EXPECTED_FAILURE_LINE=\([1-9][0-9]*\)$/\1/p' "$TMP_ROOT/failure-marker-helper.out" | head -n 1)"
actual_helper_line="$(sed -n 's/^PUBLISHER_HARNESS_FAILURE_LINE=\([1-9][0-9]*\)$/\1/p' "$TMP_ROOT/failure-marker-helper.out" | head -n 1)"
[[ -n "$expected_helper_line" && "$expected_helper_line" == "$actual_helper_line" ]] || fail "helper failure line marker does not identify the assertion call site"
if bash "$SCRIPT_DIR/test_publish_vm_results.sh" --self-test-exit-marker > "$TMP_ROOT/failure-marker-exit.out" 2>&1; then
  fail "exit fallback marker self-test unexpectedly succeeded"
fi
contains "$TMP_ROOT/failure-marker-exit.out" 'PUBLISHER_HARNESS_FAILURE_CASE=exit-fallback-smoke'
grep -Eq '^PUBLISHER_HARNESS_FAILURE_LINE=[1-9][0-9]{0,5} { "$REAL_GIT" -C "$1" ls-tree -r --name-only "$2" | LC_ALL=C sort; }
fetch_reports() {
  "$REAL_GIT" -C "$1" fetch origin vm-results >/dev/null 2>&1
  "$REAL_GIT" -C "$1" checkout -B vm-results origin/vm-results >/dev/null 2>&1
}
commit_paths() { "$REAL_GIT" -C "$1" diff-tree --no-commit-id --name-only -r "$2" | LC_ALL=C sort; }
blob_oid() { "$REAL_GIT" -C "$1" ls-tree "$2" -- "$3" | awk '{print $3}'; }

new_fixture() {
  local name="$1" schema="$2" root="$TMP_ROOT/$1"
  HARNESS_CASE_ID="${name//[^A-Za-z0-9_.-]/_}"
  mkdir -p "$root"
  "$REAL_GIT" init --bare "$root/remote.git" >/dev/null
  "$REAL_GIT" clone "$root/remote.git" "$root/owner" >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" config user.name "VM Publisher Test"
  "$REAL_GIT" -C "$root/owner" config user.email "vm-publisher-test@example.invalid"
  printf 'main fixture\n' > "$root/owner/fixture.txt"
  "$REAL_GIT" -C "$root/owner" add fixture.txt
  "$REAL_GIT" -C "$root/owner" commit -m 'fixture main' >/dev/null
  "$REAL_GIT" -C "$root/owner" branch -M main
  "$REAL_GIT" -C "$root/owner" push -u origin main >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" switch --orphan vm-results >/dev/null 2>&1
  if [[ "$schema" == legacy ]]; then
    printf 'legacy W1 main provenance\nLEGACY_OLD_W1_RECORD\n' > "$root/owner/VM Results W1.txt"
    printf 'legacy W2 main provenance\nLEGACY_OLD_W2_RECORD\n' > "$root/owner/VM Results W2.txt"
    "$REAL_GIT" -C "$root/owner" add -- 'VM Results W1.txt' 'VM Results W2.txt'
  else
    : > "$root/owner/VM Result 1.txt"
    : > "$root/owner/VM Result 2.txt"
    "$REAL_GIT" -C "$root/owner" add -- 'VM Result 1.txt' 'VM Result 2.txt'
  fi
  "$REAL_GIT" -C "$root/owner" commit -m 'initialize isolated report fixture' >/dev/null
  "$REAL_GIT" -C "$root/owner" push -u origin vm-results >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" switch main >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" fetch origin vm-results >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" config user.name "VM Publisher Test"
  "$REAL_GIT" -C "$root/owner" config user.email "vm-publisher-test@example.invalid"
  "$REAL_GIT" -C "$root/owner" rev-parse HEAD > "$root/main.sha"
}

write_log() {
  local target="$1" main_sha="$2" w1_status="$3" w2_status="$4"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  local w2sha="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  local w1exit=0 w2exit=0
  [[ "$w1_status" == PASS ]] || w1exit=1
  [[ "$w2_status" == PASS ]] || w2exit=1
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
PUBLISHER_PRECHECK_STAGE_BASH_N=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_w1_execution_failure - main baseline W1 failure
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - main baseline W2 failure
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$w1sha
ACTUAL=$w1sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
STAGE_REPOSITORY_RUFF=$w1_status
RUN_STAGE=SCORECARD_MYPY COMMAND=mypy
STAGE_SCORECARD_MYPY=$w1_status
RUN_STAGE=FULL_PYTEST COMMAND=pytest
FAILED tests/test_w1_fixture.py::test_w1_failure - AssertionError: W1 detail
STAGE_FULL_PYTEST=$w1_status
STAGE_FAILURE_COUNT=$([[ "$w1_status" == PASS ]] && echo 0 || echo 1)
ALL_STAGES=$w1_status
===== w2/sample-branch =====
EXPECTED=$w2sha
ACTUAL=$w2sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=W2_SCOPED_RUFF COMMAND=ruff check
STAGE_W2_SCOPED_RUFF=$w2_status
RUN_STAGE=FULL_PYTEST COMMAND=pytest
FAILED tests/test_w2_fixture.py::test_w2_failure - AssertionError: W2 detail
STAGE_FULL_PYTEST=$w2_status
STAGE_FAILURE_COUNT=$([[ "$w2_status" == PASS ]] && echo 0 || echo 1)
ALL_STAGES=$w2_status
===== Summary =====
PASS: main at $main_sha
$([[ "$w1_status" == PASS ]] && echo PASS || echo FAIL): w1/sample-branch at $w1sha (exit $w1exit)
$([[ "$w2_status" == PASS ]] && echo PASS || echo FAIL): w2/sample-branch at $w2sha (exit $w2exit)
ALL_BRANCHES=$([[ "$w1_status" == PASS && "$w2_status" == PASS ]] && echo PASS || echo FAIL)
LOG
}

write_scoped_log() {
  local target="$1" main_sha="$2" mode="${3:-match}"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  local w2sha="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  local main_w1_execution_signature="W1 execution mypy detail"
  local branch_w1_binance_line="src/crypto_trader/exchanges/binance/spot.py:21: error: W1 Binance mypy detail"
  local main_w1_binance_detail="W1 Binance mypy detail"
  local branch_mypy_command="mypy" main_mypy_exit="RUN_STAGE_EXIT=MYPY EXIT_CODE=1" main_mypy_detail="STAGE_MYPY_DETAIL=exit_code:1" branch_expected="$w1sha"
  if [[ "$mode" == "mismatch" ]]; then main_w1_execution_signature="W1 main-only execution mypy detail"; fi
  if [[ "$mode" == "reduction" ]]; then
    branch_w1_binance_line=""
    main_w1_binance_detail="W1 main-only Binance mypy detail"
  fi
  if [[ "$mode" == "interrupted" ]]; then main_mypy_exit=""; main_mypy_detail=""; fi
  if [[ "$mode" == "exit-127" ]]; then main_mypy_exit="RUN_STAGE_EXIT=MYPY EXIT_CODE=127"; main_mypy_detail="STAGE_MYPY_DETAIL=exit_code:127"; fi
  if [[ "$mode" == "command-mismatch" ]]; then branch_mypy_command="mypy --strict"; fi
  if [[ "$mode" == "ref-mismatch" ]]; then branch_expected="cccccccccccccccccccccccccccccccccccccccc"; fi
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=MYPY COMMAND=mypy
src/crypto_trader/trading_execution.py:20: error: $main_w1_execution_signature
src/crypto_trader/exchanges/binance/spot.py:21: error: $main_w1_binance_detail
src/crypto_trader/q_t_alert_family.py:30: error: W2-only mypy path filter fixture
src/crypto_trader/q_t_onset_observability.py:31: error: SHARED onset mypy detail
src/crypto_trader/unclassified_dependency.py:32: error: UNKNOWN-only mypy path filter fixture
$main_mypy_exit
STAGE_MYPY=FAIL
$main_mypy_detail
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_w1_execution_failure - main baseline W1 failure
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - main baseline W2 failure
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$branch_expected
ACTUAL=$w1sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
src/crypto_trader/early_warning_threshold.py:10:1: E501 W1 threshold Ruff detail
scripts/qt_actionability_scorecard.py:11:1: E501 W1 scorecard Ruff detail
src/crypto_trader/q_t_alert_family.py:12:1: E501 W2 alert-family Ruff detail
src/crypto_trader/q_t_onset_observability.py:13:1: E501 SHARED onset Ruff detail
STAGE_REPOSITORY_RUFF=FAIL
RUN_STAGE=MYPY COMMAND=$branch_mypy_command
src/crypto_trader/trading_execution.py:20: error: W1 execution mypy detail
$branch_w1_binance_line
src/crypto_trader/q_t_alert_family.py:32: error: W2-only branch mypy path filter fixture
src/crypto_trader/q_t_onset_observability.py:33: error: SHARED onset mypy detail
src/crypto_trader/unclassified_dependency.py:34: error: UNKNOWN-only branch mypy path filter fixture
RUN_STAGE_EXIT=MYPY EXIT_CODE=1
STAGE_MYPY=FAIL
STAGE_MYPY_DETAIL=exit_code:1
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_early_warning_threshold.py::test_w1_threshold_failure - AssertionError: W1 threshold
FAILED scripts/test_qt_actionability_scorecard.py::test_w1_scorecard_failure - AssertionError: W1 scorecard
FAILED tests/test_trading_execution.py::test_w1_execution_failure - AssertionError: W1 execution (same main baseline)
FAILED tests/test_binance_spot_adapter.py::test_w1_binance_failure - AssertionError: W1 Binance
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - AssertionError: W2 alert family (same main baseline)
FAILED tests/test_q_t_onset_observability.py::test_w2_onset_failure - AssertionError: W2 onset
FAILED tests/test_q_t_probability_calibration.py::test_w2_calibration_failure - AssertionError: W2 calibration
FAILED tests/test_surge_evaluation.py::test_w2_surge_failure - AssertionError: W2 surge
ERROR src/crypto_trader/q_t_onset_observability.py::test_shared_onset_source_failure - AssertionError: shared source
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FAILURE_COUNT=3
ALL_STAGES=FAIL
===== w2/sample-branch =====
EXPECTED=$w2sha
ACTUAL=$w2sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
src/crypto_trader/q_t_alert_family.py:12:1: E501 W2 alert-family Ruff detail
STAGE_REPOSITORY_RUFF=FAIL
RUN_STAGE_EXIT=REPOSITORY_RUFF EXIT_CODE=1
RUN_STAGE=MYPY COMMAND=mypy
src/crypto_trader/q_t_probability_calibration.py:22: error: W2 calibration mypy detail
src/crypto_trader/q_t_scaling.py:23: error: W2 scaling mypy detail
RUN_STAGE_EXIT=MYPY EXIT_CODE=1
STAGE_MYPY=FAIL
STAGE_MYPY_DETAIL=exit_code:1
RUN_STAGE=W2_SCOPED_RUFF COMMAND=ruff check
STAGE_W2_SCOPED_RUFF=FAIL
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - AssertionError: W2 alert family (same main baseline)
FAILED tests/test_q_t_onset_observability.py::test_w2_onset_failure - AssertionError: W2 onset
FAILED tests/test_q_t_probability_calibration.py::test_w2_calibration_failure - AssertionError: W2 calibration
FAILED tests/test_surge_evaluation.py::test_w2_surge_failure - AssertionError: W2 surge
ERROR src/crypto_trader/q_t_onset_observability.py::test_shared_onset_source_failure - AssertionError: shared source
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FAILURE_COUNT=3
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $main_sha (exit 1)
FAIL: w1/sample-branch at $w1sha (exit 1)
FAIL: w2/sample-branch at $w2sha (exit 1)
ALL_BRANCHES=FAIL
LOG
}

write_comparison_pass_log() {
  local target="$1" main_sha="$2"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_baseline_w1_failure - main baseline detail
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$w1sha
ACTUAL=$w1sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_baseline_w1_failure - same W1 baseline detail
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $main_sha (exit 1)
FAIL: w1/sample-branch at $w1sha (exit 1)
ALL_BRANCHES=FAIL
LOG
}

write_worker_scoped_evidence_log() {
  local target="$1" main_sha="$2"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  local w2sha="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_known_w1_baseline - inherited W1 baseline
FAILED tests/test_q_t_alert_family.py::test_known_w2_baseline - inherited W2 baseline
2 failed in 0.10s
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$w1sha
ACTUAL=$w1sha
RUN_STAGE=THRESHOLD_PYTEST COMMAND=pytest tests/test_early_warning_threshold.py
collected 3 items
3 passed in 0.01s
RUN_STAGE_EXIT=THRESHOLD_PYTEST EXIT_CODE=0
STAGE_THRESHOLD_PYTEST=PASS
RUN_STAGE=SCORECARD_PYTEST COMMAND=pytest scripts/test_qt_actionability_scorecard.py
collected 4 items
1 failed, 3 passed in 0.02s
RUN_STAGE_EXIT=SCORECARD_PYTEST EXIT_CODE=1
STAGE_SCORECARD_PYTEST=FAIL
STAGE_W1_SCOPED_RUFF=PASS
W1_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/early_warning_threshold.py scripts/qt_actionability_scorecard.py
W1_SCOPED_RUFF_EXIT_CODE=0
STAGE_W1_SCOPED_MYPY=PASS
W1_SCOPED_MYPY_COMMAND=mypy scripts/qt_actionability_scorecard.py
W1_SCOPED_MYPY_EXIT_CODE=0
STAGE_W2_SCOPED_RUFF=FAIL
W2_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/q_t_alert_family.py tests/test_q_t_alert_family.py
W2_SCOPED_RUFF_EXIT_CODE=1
STAGE_W1_BASELINE_CAPTURE=PASS
FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS
FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1
FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_known_w1_baseline - inherited baseline
1 failed in 2.10s
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w2/sample-branch =====
EXPECTED=$w2sha
ACTUAL=$w2sha
STAGE_W2_SCOPED_RUFF=PASS
W2_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/q_t_alert_family.py tests/test_q_t_alert_family.py
W2_SCOPED_RUFF_EXIT_CODE=0
STAGE_W2_SCOPED_MYPY=PASS
W2_SCOPED_MYPY_COMMAND=mypy src/crypto_trader/q_t_alert_family.py
W2_SCOPED_MYPY_EXIT_CODE=0
RUN_STAGE=W2_FOCUSED_ALERT_FAMILY COMMAND=pytest tests/test_q_t_alert_family.py
collected 2 items
2 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_ALERT_FAMILY EXIT_CODE=0
STAGE_W2_FOCUSED_ALERT_FAMILY=PASS
RUN_STAGE=W2_FOCUSED_ONSET_OBSERVABILITY COMMAND=pytest tests/test_q_t_onset_observability.py
collected 3 items
3 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_ONSET_OBSERVABILITY EXIT_CODE=0
STAGE_W2_FOCUSED_ONSET_OBSERVABILITY=PASS
RUN_STAGE=W2_FOCUSED_PROBABILITY_CALIBRATION COMMAND=pytest tests/test_q_t_probability_calibration.py
collected 4 items
4 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_PROBABILITY_CALIBRATION EXIT_CODE=0
STAGE_W2_FOCUSED_PROBABILITY_CALIBRATION=PASS
RUN_STAGE=W2_FOCUSED_SURGE_EVALUATION COMMAND=pytest tests/test_surge_evaluation.py
collected 5 items
5 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_SURGE_EVALUATION EXIT_CODE=0
STAGE_W2_FOCUSED_SURGE_EVALUATION=PASS
STAGE_W2_BASELINE_CAPTURE=PASS
W2_MODULE_ALERT_FAMILY_COMMAND=pytest tests/test_q_t_alert_family.py
W2_MODULE_ALERT_FAMILY_EXIT_CODE=0
W2_MODULE_ONSET_OBSERVABILITY_COMMAND=pytest tests/test_q_t_onset_observability.py
W2_MODULE_ONSET_OBSERVABILITY_EXIT_CODE=0
W2_MODULE_PROBABILITY_CALIBRATION_COMMAND=pytest tests/test_q_t_probability_calibration.py
W2_MODULE_PROBABILITY_CALIBRATION_EXIT_CODE=0
W2_MODULE_SURGE_EVALUATION_COMMAND=pytest tests/test_surge_evaluation.py
W2_MODULE_SURGE_EVALUATION_EXIT_CODE=0
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_q_t_alert_family.py::test_known_w2_baseline - inherited baseline
1 failed in 2.20s
STAGE_FULL_PYTEST=FAIL
STAGE_FULL_PYTEST_DETAIL=exit_code:1
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $main_sha (exit 1)
FAIL: w1/sample-branch at $w1sha (exit 1)
FAIL: w2/sample-branch at $w2sha (exit 1)
ALL_BRANCHES=FAIL
LOG
}


write_w2_scoped_mypy_diagnostics_log() {
  local target="$1"
  local fixture_root="$TMP_ROOT/w2-scoped-runner-output"
  local repo="$fixture_root/repo" fakebin="$fixture_root/fakebin"
  local runner_main_sha w2sha runner_exit=0
  mkdir -p "$repo/scripts" "$repo/src/crypto_trader" "$fakebin"
  "$REAL_GIT" -C "$repo" init -b main >/dev/null
  "$REAL_GIT" -C "$repo" config user.name "W2 Scoped Runner Output Test"
  "$REAL_GIT" -C "$repo" config user.email "w2-runner-output@example.invalid"
  for source in q_t_alert_family.py q_t_onset_observability.py q_t_probability_calibration.py q_t_scaling.py surge_evaluation.py trading_execution.py unclassified_dependency.py; do
    printf "# synthetic path placeholder; no W2 implementation is inspected\n" > "$repo/src/crypto_trader/$source"
  done
  cat > "$repo/scripts/run_tests.sh" <<'SH'
#!/usr/bin/env bash
printf "RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader\n"
printf "collected 1 item\n1 passed in 0.01s\n"
printf "RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=0\n"
printf "STAGE_FULL_PYTEST=PASS\n"
printf "STAGE_FAILURE_COUNT=0\nALL_STAGES=PASS\n"
SH
  chmod +x "$repo/scripts/run_tests.sh"
  "$REAL_GIT" -C "$repo" add -- scripts/run_tests.sh src
  "$REAL_GIT" -C "$repo" commit -m "synthetic W2 runner main fixture" >/dev/null
  runner_main_sha="$("$REAL_GIT" -C "$repo" rev-parse HEAD)"
  "$REAL_GIT" -C "$repo" update-ref refs/remotes/origin/main "$runner_main_sha"
  "$REAL_GIT" -C "$repo" switch -c w2/sample-branch >/dev/null
  printf "W2 branch pin fixture\n" > "$repo/w2-fixture.txt"
  "$REAL_GIT" -C "$repo" add -- w2-fixture.txt
  "$REAL_GIT" -C "$repo" commit -m "synthetic W2 runner branch fixture" >/dev/null
  w2sha="$("$REAL_GIT" -C "$repo" rev-parse HEAD)"
  cat > "$fakebin/ruff" <<'SH'
#!/usr/bin/env bash
exit 0
SH
  cat > "$fakebin/mypy" <<'SH'
#!/usr/bin/env bash
cat >&2 <<'DIAGNOSTICS'
src/crypto_trader/q_t_alert_family.py:41: error: W2 scoped alert-family diagnostic [arg-type]
src/crypto_trader/q_t_probability_calibration.py:72: error: W2 scoped calibration diagnostic [arg-type]
src/crypto_trader/q_t_scaling.py:93: error: W2 scoped scaling diagnostic [arg-type]
src/crypto_trader/q_t_onset_observability.py:24: error: SHARED scoped onset diagnostic [arg-type]
src/crypto_trader/trading_execution.py:20: error: W1 scoped dependency diagnostic [arg-type]
src/crypto_trader/unclassified_dependency.py:30: error: UNKNOWN scoped dependency diagnostic [arg-type]
Found 6 errors in 7 files (checked 5 source files)
DIAGNOSTICS
exit 1
SH
  cat > "$fakebin/pytest" <<'SH'
#!/usr/bin/env bash
printf "collected 1 item\n1 passed in 0.01s\n"
exit 0
SH
  chmod +x "$fakebin/ruff" "$fakebin/mypy" "$fakebin/pytest"
  {
    printf "PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS\n"
    printf "===== main =====\nEXPECTED=%s\nACTUAL=%s\n" "$runner_main_sha" "$runner_main_sha"
    printf "RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader\nRUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1\nSTAGE_FULL_PYTEST=FAIL\nALL_STAGES=FAIL\n"
    printf "===== w1/sample-branch =====\nEXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\nACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n"
    printf "RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader\nRUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1\nSTAGE_FULL_PYTEST=FAIL\nALL_STAGES=FAIL\n"
    printf "===== w2/sample-branch =====\nEXPECTED=%s\nACTUAL=%s\n" "$w2sha" "$w2sha"
    printf "RUNNER_OVERRIDE=w2 uses the W2-scoped fail-closed runner for w2/sample-branch.\n"
    if env PATH="$fakebin:$PATH" REPO_ROOT="$repo" W2_MAIN_SHA="$runner_main_sha" W2_EXPECTED_SHA="$w2sha" bash "$W2_SCOPED_RUNNER"; then
      runner_exit=0
    else
      runner_exit=$?
    fi
    printf "FAIL: branch w2/sample-branch at %s (exit %s)\n" "$w2sha" "$runner_exit"
    printf "===== Summary =====\nALL_BRANCHES=FAIL\n"
  } > "$target" 2>&1
  printf "%s\n" "$runner_main_sha" > "$fixture_root/main.sha"
  printf "%s\n" "$w2sha" > "$fixture_root/w2.sha"
  [[ "$runner_exit" -eq 1 ]] || fail "W2 scoped runner fixture did not preserve its mypy failure"
}

run_publisher() {
  local repo="$1" worker="$2" logfile="$3" testexit="$4" mainsha="$5" localbase="$6" out="$7" precheck="${8:-PASS}"
  if ! (
    cd "$repo"
    VM_RESULTS_LOCAL_BASE="$localbase" bash "$PUBLISHER" \
      --worker "$worker" --log "$logfile" --test-exit "$testexit" \
      --main-sha "$mainsha" \
      --command 'bash scripts/vm_test.sh --no-merge main w1/sample-branch w2/sample-branch' \
      --precheck-status "$precheck"
  ) > "$out" 2>&1; then
    cat "$out" >&2
    fail "publisher invocation failed for worker ${worker}"
  fi
}

# 1. Migration preserves each legacy history, then the W1 commit changes only Result 1.
new_fixture migration legacy
ROOT="$TMP_ROOT/migration"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1.out"
contains "$ROOT/w1.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
HEAD_W1="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
PARENT_W1="$("$REAL_GIT" -C "$ROOT/owner" rev-parse "$HEAD_W1^")"
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W1")" == 'VM Result 1.txt' ]] || fail 'W1 append commit changed more than Result 1'
[[ "$(blob_oid "$ROOT/owner" "$HEAD_W1" 'VM Result 2.txt')" == "$(blob_oid "$ROOT/owner" "$PARENT_W1" 'VM Result 2.txt')" ]] || fail 'W1 append changed Result 2 blob'
[[ "$(tree_names "$ROOT/owner" "$HEAD_W1")" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'migration did not produce exactly numbered report files'
contains "$ROOT/owner/VM Result 1.txt" 'LEGACY_HISTORICAL_ARCHIVE_BEGIN source=VM Results W1.txt'
contains "$ROOT/owner/VM Result 1.txt" 'LEGACY_OLD_W1_RECORD'
contains "$ROOT/owner/VM Result 2.txt" 'LEGACY_HISTORICAL_ARCHIVE_BEGIN source=VM Results W2.txt'
contains "$ROOT/owner/VM Result 2.txt" 'LEGACY_OLD_W2_RECORD'
contains "$ROOT/owner/VM Result 1.txt" 'REPORT_WORKER=W1'
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=w1/sample-branch'
contains "$ROOT/owner/VM Result 1.txt" 'INVOCATION_MAIN_SHA='
contains "$ROOT/owner/VM Result 1.txt" 'VM_INVOCATION_EXIT_STATUS=0'
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_SCORECARD_MYPY=PASS'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=main'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=w2/sample-branch'
not_contains "$ROOT/owner/VM Result 1.txt" 'test_w2_failure'
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_SCOPED_RUFF'
W1_ARCHIVE_END="$(grep -n '^LEGACY_HISTORICAL_ARCHIVE_END source=VM Results W1.txt$' "$ROOT/owner/VM Result 1.txt" | cut -d: -f1)"
tail -n "+$((W1_ARCHIVE_END + 1))" "$ROOT/owner/VM Result 1.txt" > "$ROOT/w1-new.txt"
not_contains "$ROOT/w1-new.txt" 'BRANCH=main'
not_contains "$ROOT/w1-new.txt" 'BRANCH=w2/sample-branch'
not_contains "$ROOT/w1-new.txt" 'test_w2_failure'

# 2. Sequential W2 publication changes only Result 2, preserving Result 1 byte-for-byte.
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 1.txt')"
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2.out"
contains "$ROOT/w2.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
HEAD_W2="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
PARENT_W2="$("$REAL_GIT" -C "$ROOT/owner" rev-parse "$HEAD_W2^")"
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W2")" == 'VM Result 2.txt' ]] || fail 'W2 append commit changed more than Result 2'
[[ "$(blob_oid "$ROOT/owner" "$HEAD_W2" 'VM Result 1.txt')" == "$W1_BLOB_BEFORE" ]] || fail 'W2 append changed Result 1 blob'
[[ "$(blob_oid "$ROOT/owner" "$HEAD_W2" 'VM Result 2.txt')" != "$(blob_oid "$ROOT/owner" "$PARENT_W2" 'VM Result 2.txt')" ]] || fail 'W2 append did not change Result 2'
contains "$ROOT/owner/VM Result 2.txt" 'REPORT_WORKER=W2'
contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=w2/sample-branch'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_SCOPED_RUFF=PASS'
not_contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=main'
not_contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=w1/sample-branch'
not_contains "$ROOT/owner/VM Result 2.txt" 'test_w1_failure'
not_contains "$ROOT/owner/VM Result 2.txt" 'SCORECARD_MYPY'

# The last two report commits are independently worker-scoped.
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W1")" == 'VM Result 1.txt' ]] || fail 'W1 commit pathset changed'
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W2")" == 'VM Result 2.txt' ]] || fail 'W2 commit pathset changed'
[[ "$(tree_names "$ROOT/owner" "$HEAD_W2")" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'numbered report tree contains unexpected files'

# 3. Mixed-lane full-suite diagnostics are filtered by worker ownership.
#    src/crypto_trader/q_t_onset_observability.py is byte-identical on W1/W2
#    and is classified SHARED; diagnostics for that source are omitted from
#    both worker reports. tests/test_q_t_onset_observability.py remains a W2
#    test path. Global stage statuses remain FAIL; the full log stays local.
new_fixture scope-filter new
ROOT="$TMP_ROOT/scope-filter"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_scoped_log "$ROOT/vm_test.log" "$MAIN_SHA"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-scope.out"
contains "$ROOT/w1-scope.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
W1_LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/w1-scope.out" | tail -n 1)"
contains "$W1_REPORT" 'DIAGNOSTIC_FILTER_POLICY=explicit_worker_owned_path_allowlist'
contains "$W1_REPORT" 'DIAGNOSTIC_SHARED_PATH_POLICY=omit_from_both_worker_summaries:src/crypto_trader/q_t_onset_observability.py'
contains "$W1_REPORT" 'DIAGNOSTIC_OWNERSHIP_W1=early_warning_threshold,actionability_scorecard,trading_execution,Binance_Spot'
contains "$W1_REPORT" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=FAIL'
contains "$W1_REPORT" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$W1_REPORT" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=3'
contains "$W1_REPORT" 'STAGE_REPOSITORY_RUFF=FAIL'
contains "$W1_REPORT" 'STAGE_MYPY=FAIL'
contains "$W1_REPORT" 'STAGE_FULL_PYTEST=FAIL'
contains "$W1_REPORT" 'early_warning_threshold.py:10:1: E501 W1 threshold Ruff detail'
contains "$W1_REPORT" 'qt_actionability_scorecard.py:11:1: E501 W1 scorecard Ruff detail'
contains "$W1_REPORT" 'trading_execution.py:20: error: W1 execution mypy detail'
contains "$W1_REPORT" 'binance/spot.py:21: error: W1 Binance mypy detail'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_POLICY=no_new_branch_signatures'
contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=PASS'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=PASS'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_RESOLUTION_STATUS=NONE'
contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_COMMON_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=0'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=0'
not_contains "$W1_REPORT" 'W2-only mypy path filter fixture'
not_contains "$W1_REPORT" 'SHARED onset mypy detail'
not_contains "$W1_REPORT" 'UNKNOWN-only mypy path filter fixture'
contains "$W1_REPORT" 'tests/test_early_warning_threshold.py::test_w1_threshold_failure'
contains "$W1_REPORT" 'scripts/test_qt_actionability_scorecard.py::test_w1_scorecard_failure'
contains "$W1_REPORT" 'tests/test_trading_execution.py::test_w1_execution_failure'
contains "$W1_REPORT" 'tests/test_binance_spot_adapter.py::test_w1_binance_failure'
not_contains "$W1_REPORT" 'q_t_alert_family.py'
not_contains "$W1_REPORT" 'q_t_probability_calibration.py'
not_contains "$W1_REPORT" 'q_t_scaling.py'
not_contains "$W1_REPORT" 'surge_evaluation.py'
not_contains "$W1_REPORT" 'test_q_t_alert_family.py::'
not_contains "$W1_REPORT" 'test_q_t_onset_observability.py::'
not_contains "$W1_REPORT" 'test_q_t_probability_calibration.py::'
not_contains "$W1_REPORT" 'test_surge_evaluation.py::'
not_contains "$W1_REPORT" 'src/crypto_trader/q_t_onset_observability.py:'
contains "$W1_LOCAL_DIR/vm_test.log" 'SHARED onset Ruff detail'
contains "$W1_LOCAL_DIR/vm_test.log" 'test_w2_surge_failure'

# A branch-only signature is a regression and must remain FAIL.
write_scoped_log "$ROOT/mypy-mismatch.log" "$MAIN_SHA" mismatch
run_publisher "$ROOT/owner" W1 "$ROOT/mypy-mismatch.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-mypy-mismatch.out"
contains "$ROOT/w1-mypy-mismatch.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=FAIL'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=FAIL'
contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_COMMON_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=1'
not_contains "$W1_REPORT" 'W1 main-only execution mypy detail'

# Main-only reductions with zero branch-only signatures are a no-new PASS;
# their source-level attribution remains explicitly NEEDS_REVIEW. Use a unique
# main-only marker because each synthetic report appends to the same report file.
write_scoped_log "$ROOT/mypy-reduction.log" "$MAIN_SHA" reduction
run_publisher "$ROOT/owner" W1 "$ROOT/mypy-reduction.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-mypy-reduction.out"
contains "$ROOT/w1-mypy-reduction.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=PASS'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=NEEDS_REVIEW'
contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_COMMON_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=0'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_RESOLUTION_STATUS=NEEDS_REVIEW'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_PATH=src/crypto_trader/exchanges/binance/spot.py COUNT=1'
not_contains "$W1_REPORT" 'W1 main-only Binance mypy detail'

# Missing exit, command mismatch and ref mismatch must leave comparison NOT_AVAILABLE.
for mode in interrupted command-mismatch ref-mismatch exit-127; do
  write_scoped_log "$ROOT/mypy-$mode.log" "$MAIN_SHA" "$mode"
  run_publisher "$ROOT/owner" W1 "$ROOT/mypy-$mode.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-mypy-$mode.out"
  contains "$ROOT/w1-mypy-$mode.out" 'RESULTS_PUBLISH=PASS'
  fetch_reports "$ROOT/owner"
  W1_REPORT="$ROOT/owner/VM Result 1.txt"
  contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=NOT_AVAILABLE'
  contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=NOT_AVAILABLE'
  contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=unknown'
  contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=unknown'
done
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2-scope.out"
contains "$ROOT/w2-scope.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W2_REPORT="$ROOT/owner/VM Result 2.txt"
W2_LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/w2-scope.out" | tail -n 1)"
contains "$W2_REPORT" 'DIAGNOSTIC_OWNERSHIP_W2=qt_alert_family,qt_onset_tests,qt_probability_calibration,qt_scaling,surge_evaluation'
contains "$W2_REPORT" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=FAIL'
contains "$W2_REPORT" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$W2_REPORT" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=3'
contains "$W2_REPORT" 'STAGE_REPOSITORY_RUFF=FAIL'
contains "$W2_REPORT" 'STAGE_MYPY=FAIL'
contains "$W2_REPORT" 'STAGE_FULL_PYTEST=FAIL'
contains "$W2_REPORT" 'q_t_alert_family.py:12:1: E501 W2 alert-family Ruff detail'
contains "$W2_REPORT" 'q_t_probability_calibration.py:22: error: W2 calibration mypy detail'
contains "$W2_REPORT" 'q_t_scaling.py:23: error: W2 scaling mypy detail'
contains "$W2_REPORT" 'tests/test_q_t_alert_family.py::test_w2_alert_family_failure'
contains "$W2_REPORT" 'tests/test_q_t_onset_observability.py::test_w2_onset_failure'
contains "$W2_REPORT" 'tests/test_q_t_probability_calibration.py::test_w2_calibration_failure'
contains "$W2_REPORT" 'tests/test_surge_evaluation.py::test_w2_surge_failure'
not_contains "$W2_REPORT" 'early_warning_threshold.py'
not_contains "$W2_REPORT" 'qt_actionability_scorecard.py'
not_contains "$W2_REPORT" 'trading_execution.py'
not_contains "$W2_REPORT" 'binance/spot.py'
not_contains "$W2_REPORT" 'test_early_warning_threshold.py::'
not_contains "$W2_REPORT" 'test_qt_actionability_scorecard.py::'
not_contains "$W2_REPORT" 'test_trading_execution.py::'
not_contains "$W2_REPORT" 'test_binance_spot_adapter.py::'
not_contains "$W2_REPORT" 'src/crypto_trader/q_t_onset_observability.py:'
not_contains "$W2_REPORT" 'SHARED onset mypy detail'
contains "$W2_LOCAL_DIR/vm_test.log" 'SHARED onset mypy detail'
contains "$W2_LOCAL_DIR/vm_test.log" 'test_w1_threshold_failure'
W2_BLOB_AFTER="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
[[ "$W1_BLOB_BEFORE" == "$W2_BLOB_AFTER" ]] || fail 'W2 scope-filter append changed Result 1 counterpart blob'

# 3b. W2-scoped mypy diagnostics are captured from the exact RUN_STAGE output.
#     W2-owned diagnostics belong only in Result 2; the shared onset source is
#     omitted under the explicit SHARED policy and remains in the local log.
new_fixture w2-scoped-mypy-diagnostics new
ROOT="$TMP_ROOT/w2-scoped-mypy-diagnostics"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_w2_scoped_mypy_diagnostics_log "$ROOT/vm_test.log" "$MAIN_SHA"
W2_RUN_MAIN_SHA="$(cat "$TMP_ROOT/w2-scoped-runner-output/main.sha")"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$W2_RUN_MAIN_SHA" "$ROOT/local" "$ROOT/w1-scoped-mypy.out"
contains "$ROOT/w1-scoped-mypy.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
contains "$W1_REPORT" 'DIAGNOSTIC_SHARED_PATH_POLICY=omit_from_both_worker_summaries:src/crypto_trader/q_t_onset_observability.py'
not_contains "$W1_REPORT" 'RUN_STAGE_COMMAND_W2_SCOPED_MYPY='
not_contains "$W1_REPORT" 'W2 scoped alert-family diagnostic'
not_contains "$W1_REPORT" 'W2 scoped calibration diagnostic'
not_contains "$W1_REPORT" 'W2 scoped scaling diagnostic'
not_contains "$W1_REPORT" 'SHARED scoped onset diagnostic'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_INVENTORY_STATUS=CAPTURED'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_DIAGNOSTIC_TOTAL_COUNT=6'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_OWNED_COUNT=3'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_SHARED_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_UNKNOWN_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_BEGIN'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_PATH=src/crypto_trader/trading_execution.py OWNER=W1 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_DIAGNOSTIC=src/crypto_trader/trading_execution.py:20: error: W1 scoped dependency diagnostic'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_END'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_PATH=src/crypto_trader/q_t_alert_family.py OWNER=W2 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_PATH=src/crypto_trader/q_t_probability_calibration.py OWNER=W2 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_PATH=src/crypto_trader/q_t_scaling.py OWNER=W2 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_SHARED_PATH=src/crypto_trader/q_t_onset_observability.py OWNER=SHARED COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_UNKNOWN_PATH=src/crypto_trader/unclassified_dependency.py OWNER=UNKNOWN COUNT=1'
contains "$W1_REPORT" 'trading_execution.py:20: error: W1 scoped dependency diagnostic'

# If the scoped mypy process is unavailable (e.g. tool missing), the inventory
# is NOT_AVAILABLE rather than a misleading CAPTURED zero/partial diagnostic set.
sed 's/RUN_STAGE_EXIT=W2_SCOPED_MYPY EXIT_CODE=1/RUN_STAGE_EXIT=W2_SCOPED_MYPY EXIT_CODE=127/' \
  "$ROOT/vm_test.log" > "$ROOT/vm_test-w2-mypy-127.log"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test-w2-mypy-127.log" 1 "$W2_RUN_MAIN_SHA" "$ROOT/local" "$ROOT/w1-scoped-mypy-127.out"
contains "$ROOT/w1-scoped-mypy-127.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_INVENTORY_STATUS=NOT_AVAILABLE'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_DIAGNOSTIC_TOTAL_COUNT=unknown'
not_contains "$W1_REPORT" 'W1 scoped dependency diagnostic'
not_contains "$W1_REPORT" 'W2 scoped alert-family diagnostic'
not_contains "$W1_REPORT" 'W2 scoped calibration diagnostic'
not_contains "$W1_REPORT" 'W2 scoped scaling diagnostic'
not_contains "$W1_REPORT" 'SHARED scoped onset diagnostic'
not_contains "$W1_REPORT" 'UNKNOWN scoped dependency diagnostic'
# Capture the updated Result 1 blob after the W1 retry so the following W2
# append proves it leaves the latest counterpart byte-identical.
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 1 "$W2_RUN_MAIN_SHA" "$ROOT/local" "$ROOT/w2-scoped-mypy.out"
contains "$ROOT/w2-scoped-mypy.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W2_REPORT="$ROOT/owner/VM Result 2.txt"
W2_LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/w2-scoped-mypy.out" | tail -n 1)"
contains "$W2_REPORT" 'DIAGNOSTIC_SHARED_PATH_POLICY=omit_from_both_worker_summaries:src/crypto_trader/q_t_onset_observability.py'
contains "$W2_REPORT" 'STAGE_W2_SCOPED_MYPY=FAIL'
contains "$W2_REPORT" 'STAGE_W2_SCOPED_MYPY_DETAIL=exit_code:1'
contains "$W2_REPORT" 'RUN_STAGE_COMMAND_W2_SCOPED_MYPY=mypy src/crypto_trader/q_t_alert_family.py'
contains "$W2_REPORT" 'RUN_STAGE_EXIT_CODE_W2_SCOPED_MYPY=1'
contains "$W2_REPORT" 'q_t_alert_family.py:41: error: W2 scoped alert-family diagnostic'
contains "$W2_REPORT" 'q_t_probability_calibration.py:72: error: W2 scoped calibration diagnostic'
contains "$W2_REPORT" 'q_t_scaling.py:93: error: W2 scoped scaling diagnostic'
not_contains "$W2_REPORT" 'SHARED scoped onset diagnostic'
not_contains "$W2_REPORT" 'W1 scoped dependency diagnostic'
not_contains "$W2_REPORT" 'trading_execution.py'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_INVENTORY_STATUS=CAPTURED'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_TOTAL_COUNT=6'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_W2_OWNED_COUNT=3'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_SHARED_COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_UNKNOWN_COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_OTHER_WORKER_COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_PATH=src/crypto_trader/q_t_onset_observability.py OWNER=SHARED COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_PATH=src/crypto_trader/unclassified_dependency.py OWNER=UNKNOWN COUNT=1'
not_contains "$W2_REPORT" 'W1 scoped dependency diagnostic'
not_contains "$W2_REPORT" 'UNKNOWN scoped dependency diagnostic'
[[ "$W1_BLOB_BEFORE" == "$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')" ]] || fail 'W2 scoped mypy append changed Result 1 counterpart blob'
contains "$W2_LOCAL_DIR/vm_test.log" 'SHARED scoped onset diagnostic'
contains "$W2_LOCAL_DIR/vm_test.log" 'W1 scoped dependency diagnostic'
contains "$W2_LOCAL_DIR/vm_test.log" 'UNKNOWN scoped dependency diagnostic'

# 4. A worker's full-suite failures identical to main are a clean comparison.
new_fixture comparison-pass new
ROOT="$TMP_ROOT/comparison-pass"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_comparison_pass_log "$ROOT/vm_test.log" "$MAIN_SHA"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/comparison-pass.out"
contains "$ROOT/comparison-pass.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
contains "$ROOT/owner/VM Result 1.txt" 'ALL_STAGES=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=main'

# 4b. Selected-worker scoped overrides, exact stage exits, pytest counts and
#     baseline-capture metadata survive the report without cross-lane leakage.
new_fixture scoped-evidence new
ROOT="$TMP_ROOT/scoped-evidence"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_worker_scoped_evidence_log "$ROOT/vm_test.log" "$MAIN_SHA"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-evidence.out"
contains "$ROOT/w1-evidence.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W1_SCOPED_RUFF=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/early_warning_threshold.py scripts/qt_actionability_scorecard.py'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_RUFF_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_MYPY_COMMAND=mypy scripts/qt_actionability_scorecard.py'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_MYPY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W1_SCOPED_MYPY=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W1_BASELINE_CAPTURE=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COMMAND_THRESHOLD_PYTEST=pytest tests/test_early_warning_threshold.py'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_EXIT_CODE_THRESHOLD_PYTEST=0'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COUNTS_THRESHOLD_PYTEST COLLECTED=3 PASSED=3 FAILED=0'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COMMAND_SCORECARD_PYTEST=pytest scripts/test_qt_actionability_scorecard.py'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_EXIT_CODE_SCORECARD_PYTEST=1'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COUNTS_SCORECARD_PYTEST COLLECTED=4 PASSED=3 FAILED=1'
grep -Fxq 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS' "$ROOT/owner/VM Result 1.txt" || fail 'W1 proof-bearing comparison was not PASS'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 1.txt" 'ALL_STAGES=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W2_SCOPED_RUFF'
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_SCOPED_RUFF_COMMAND='
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_SCOPED_MYPY_COMMAND='
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_BASELINE_FAILURE_COUNT'
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2-evidence.out"
contains "$ROOT/w2-evidence.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_SCOPED_RUFF=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/q_t_alert_family.py tests/test_q_t_alert_family.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_RUFF_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_MYPY_COMMAND=mypy src/crypto_trader/q_t_alert_family.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_MYPY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_SCOPED_MYPY=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_BASELINE_CAPTURE=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_ALERT_FAMILY=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_ONSET_OBSERVABILITY=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_PROBABILITY_CALIBRATION=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_SURGE_EVALUATION=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_BASELINE_CAPTURE_STATUS=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 2.txt" 'W2_BASELINE_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 2.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 2.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0'
grep -Fxq 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS' "$ROOT/owner/VM Result 2.txt" || fail 'W2 proof-bearing comparison was not PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_COMMAND=pytest tests/test_q_t_alert_family.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_COLLECTED=2'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_PASSED=2'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_COMMAND=pytest tests/test_q_t_onset_observability.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_COLLECTED=3'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_PASSED=3'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_COMMAND=pytest tests/test_q_t_probability_calibration.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_COLLECTED=4'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_PASSED=4'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_COMMAND=pytest tests/test_surge_evaluation.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_COLLECTED=5'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_PASSED=5'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'RUN_STAGE_COMMAND_FULL_PYTEST=pytest --cov=crypto_trader'
contains "$ROOT/owner/VM Result 2.txt" 'RUN_STAGE_EXIT_CODE_FULL_PYTEST=1'
contains "$ROOT/owner/VM Result 2.txt" 'RUN_STAGE_COUNTS_FULL_PYTEST COLLECTED=1 PASSED=unknown FAILED=1'
contains "$ROOT/owner/VM Result 2.txt" 'ALL_STAGES=FAIL'
not_contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W1_SCOPED_RUFF'
not_contains "$ROOT/owner/VM Result 2.txt" 'W1_BASELINE_FAILURE_COUNT'
[[ "$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')" == "$W1_BLOB_BEFORE" ]] || fail 'W2 scoped evidence append changed Result 1 counterpart blob'
[[ "$(tree_names "$ROOT/owner" HEAD)" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'scoped evidence fixture changed report tree'

# 5b. A worker full-pytest run without any main branch section is NOT_AVAILABLE.
new_fixture no-main-section new
ROOT="$TMP_ROOT/no-main-section"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== w1/sample-branch =====
EXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_worker_failure_without_main - worker failure
1 failed in 0.10s
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== Summary =====
FAIL: w1/sample-branch at aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa (exit 1)
ALL_BRANCHES=FAIL
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/no-main.out"
contains "$ROOT/no-main.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=w1/sample-branch'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=main'

# 5. A baseline comparison is NOT_AVAILABLE when main's full pytest never ran.
new_fixture comparison-unavailable new
ROOT="$TMP_ROOT/comparison-unavailable"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$MAIN_SHA
ACTUAL=$MAIN_SHA
STAGE_FULL_PYTEST=FAIL
STAGE_FULL_PYTEST_DETAIL=missing_required_executable:pytest
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_baseline_w1_failure - W1 test failure
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $MAIN_SHA (exit 1)
FAIL: w1/sample-branch at aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa (exit 1)
ALL_BRANCHES=FAIL
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/comparison-unavailable.out"
contains "$ROOT/comparison-unavailable.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=unknown'

# 5c. A main full-pytest heading without an exit record is incomplete evidence.
new_fixture incomplete-main new
ROOT="$TMP_ROOT/incomplete-main"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$MAIN_SHA
ACTUAL=$MAIN_SHA
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_incomplete_main_baseline - interrupted baseline
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_incomplete_worker_run - worker failure
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $MAIN_SHA (exit 1)
FAIL: w1/sample-branch at aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa (exit 1)
ALL_BRANCHES=FAIL
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/incomplete-main.out"
contains "$ROOT/incomplete-main.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=unknown'

# 6. A W1 failure is recorded independently of invocation-level status.
new_fixture fail new
ROOT="$TMP_ROOT/fail"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" FAIL PASS
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/fail.out"
contains "$ROOT/fail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'VM_INVOCATION_EXIT_STATUS=1'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH_RUNNER_EXIT_STATUS=1'
not_contains "$ROOT/owner/VM Result 1.txt" 'test_w2_failure'

# 4. Missing worker branch creates a not-started failure only in that worker report.
new_fixture missing new
ROOT="$TMP_ROOT/missing"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$MAIN_SHA
ACTUAL=$MAIN_SHA
ALL_STAGES=PASS
===== w2/sample-branch =====
EXPECTED=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
ACTUAL=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
ALL_STAGES=PASS
===== Summary =====
PASS: main at $MAIN_SHA
PASS: w2/sample-branch at bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
ALL_BRANCHES=PASS
LOG
W2_BEFORE="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 2.txt')"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/missing.out"
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=RUN_NOT_STARTED'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W2_SCOPED_RUFF'
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_BASELINE_FAILURE_COUNT=1'
[[ "$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 2.txt')" == "$W2_BEFORE" ]] || fail 'missing W1 branch changed Result 2'

# 4c. A stale branch SHA is downgraded even if the summary says PASS.
new_fixture stale-sha new
ROOT="$TMP_ROOT/stale-sha"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
sed -i '0,/ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/s//ACTUAL=cccccccccccccccccccccccccccccccccccccccc/' "$ROOT/vm_test.log"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/stale-sha.out"
contains "$ROOT/stale-sha.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'EXPECTED_SHA=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
contains "$ROOT/owner/VM Result 1.txt" 'ACTUAL_SHA=cccccccccccccccccccccccccccccccccccccccc'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
contains "$ROOT/owner/VM Result 1.txt" 'PUBLISHER_GUARD=PASS_SUMMARY_DOWNGRADED_DUE_TO_MISSING_OR_MISMATCHED_STAGE_REF'

# 5. Push rejection retains only the selected report and complete local VM log.
new_fixture pushfail new
ROOT="$TMP_ROOT/pushfail"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
mkdir -p "$ROOT/remote.git/hooks"
cat > "$ROOT/remote.git/hooks/pre-receive" <<'HOOK'
#!/bin/sh
echo 'controlled publisher rejection' >&2
exit 1
HOOK
chmod +x "$ROOT/remote.git/hooks/pre-receive"
if run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/pushfail.out"; then
  fail 'publisher passed after rejected push'
fi
contains "$ROOT/pushfail.out" 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'
LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/pushfail.out" | tail -n 1)"
[[ -f "$LOCAL_DIR/VM Result 1.txt" ]] || fail 'selected local report not retained'
[[ -f "$LOCAL_DIR/vm_test.log" ]] || fail 'full local VM log not retained'
[[ ! -f "$LOCAL_DIR/VM Result 2.txt" ]] || fail 'counterpart local report unexpectedly created'

# 6. A concurrent W2 update is not lost when W1's first push races.
new_fixture race new
ROOT="$TMP_ROOT/race"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/racer" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/racer" config user.name "Concurrent Publisher"
"$REAL_GIT" -C "$ROOT/racer" config user.email "concurrent-publisher@example.invalid"
"$REAL_GIT" -C "$ROOT/racer" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/racer" checkout -B vm-results origin/vm-results >/dev/null 2>&1
mkdir -p "$ROOT/fakebin"
cat > "$ROOT/fakebin/git" <<'SHIM'
#!/usr/bin/env bash
set -e
if [[ "${1:-}" == "-C" && "${3:-}" == "push" && ! -f "${VM_RESULTS_RACE_MARKER:?}" ]]; then
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" checkout vm-results >/dev/null 2>&1
  printf 'CONCURRENT_W2_RECORD\n' >> "$VM_RESULTS_RACER_REPO/VM Result 2.txt"
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" add -- 'VM Result 2.txt'
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" commit -m 'concurrent W2 append' >/dev/null
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" push origin vm-results >/dev/null 2>&1
  : > "$VM_RESULTS_RACE_MARKER"
fi
exec "$REAL_GIT_FOR_TEST" "$@"
SHIM
chmod +x "$ROOT/fakebin/git"
(
  cd "$ROOT/owner"
  PATH="$ROOT/fakebin:$PATH" REAL_GIT_FOR_TEST="$REAL_GIT" \
  VM_RESULTS_RACER_REPO="$ROOT/racer" VM_RESULTS_RACE_MARKER="$ROOT/raced.once" \
  VM_RESULTS_LOCAL_BASE="$ROOT/local" \
    bash "$PUBLISHER" --worker W1 --log "$ROOT/vm_test.log" --test-exit 0 --main-sha "$MAIN_SHA" \
      --command 'bash scripts/vm_test.sh --no-merge main w1/sample-branch w2/sample-branch' --precheck-status PASS
) > "$ROOT/race.out" 2>&1 || { cat "$ROOT/race.out" >&2; fail 'concurrent retry did not complete'; }
contains "$ROOT/race.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
RACE_HEAD="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
RACE_PARENT="$("$REAL_GIT" -C "$ROOT/owner" rev-parse "$RACE_HEAD^")"
contains "$ROOT/owner/VM Result 2.txt" 'CONCURRENT_W2_RECORD'
[[ "$(commit_paths "$ROOT/owner" "$RACE_HEAD")" == 'VM Result 1.txt' ]] || fail 'race retry commit was not W1-only'
[[ "$(blob_oid "$ROOT/owner" "$RACE_HEAD" 'VM Result 2.txt')" == "$(blob_oid "$ROOT/owner" "$RACE_PARENT" 'VM Result 2.txt')" ]] || fail 'W1 retry changed concurrently updated Result 2'

# 7. Refresh a stale report ref after a root rewrite and preserve the replacement legacy history.
new_fixture rewrite legacy
ROOT="$TMP_ROOT/rewrite"
MAIN_SHA="$(cat "$ROOT/main.sha")"
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/rewriter" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" config user.name "Report Root Rewriter"
"$REAL_GIT" -C "$ROOT/rewriter" config user.email "report-root-rewriter@example.invalid"
"$REAL_GIT" -C "$ROOT/rewriter" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" checkout -B vm-results origin/vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" switch --orphan vm-results-reset >/dev/null 2>&1
printf 'rewritten W1 archive\n' > "$ROOT/rewriter/VM Results W1.txt"
printf 'rewritten W2 archive\n' > "$ROOT/rewriter/VM Results W2.txt"
"$REAL_GIT" -C "$ROOT/rewriter" add -- 'VM Results W1.txt' 'VM Results W2.txt'
"$REAL_GIT" -C "$ROOT/rewriter" commit -m 'rewrite legacy report root' >/dev/null
"$REAL_GIT" -C "$ROOT/rewriter" push --force origin HEAD:refs/heads/vm-results >/dev/null 2>&1
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/rewrite.out"
contains "$ROOT/rewrite.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'rewritten W1 archive'
contains "$ROOT/owner/VM Result 2.txt" 'rewritten W2 archive'
contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=w2/sample-branch'
[[ "$(tree_names "$ROOT/owner" origin/vm-results)" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'rewritten result tree is not exactly the two numbered reports'

# 8. The script uses a guarded one-time root migration and non-force normal pushes.
grep -Fq -- '--force-with-lease="refs/heads/vm-results:$REMOTE"' "$PUBLISHER" || fail 'one-time migration is not lease guarded'
grep -Fq -- 'push origin HEAD:refs/heads/vm-results' "$PUBLISHER" || fail 'normal non-force report push missing'
if grep -Eq 'git .*push .*--force([[:space:]]|$)' "$PUBLISHER"; then fail 'unguarded force push found'; fi

# 9. The owner command extracts both candidate scripts and calls publishers independently.
AGENTS_FILE="$SCRIPT_DIR/../AGENTS.md"
if [[ -f "$AGENTS_FILE" ]]; then
  awk 'BEGIN { fence=sprintf("%c%c%c",96,96,96) } /^## 5\. THE OWNER.S TEST COMMAND/{inside=1;next} inside && substr($0,1,3)==fence {if (!seen) {seen=1; next} else exit} seen {print}' "$AGENTS_FILE" > "$TMP_ROOT/owner-command.txt"
  if grep -Eq '(^|[;&|[:space:]])(set[[:space:]]+-e|exit|exec|logout)([[:space:];&|]|$)' "$TMP_ROOT/owner-command.txt"; then fail 'owner command contains tmux-terminating directive'; fi
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/publish_vm_results.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/test_publish_vm_results.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/run_tests_w2_scoped.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/test_run_tests_w2_scoped.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'VM_TEST_PATH="$CANDIDATE_PUBLISHER_ROOT/scripts/vm_test.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'VM_W2_RUNNER_OVERRIDE=$CANDIDATE_W2_RUNNER_PATH'
  contains "$TMP_ROOT/owner-command.txt" 'W2_EXPECTED_SHA=$W2_EXPECTED_SHA'
  contains "$TMP_ROOT/owner-command.txt" 'PRECHECK_DETAIL_LOG="/tmp/vm_publisher_precheck.details.log"'
  contains "$TMP_ROOT/owner-command.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL'
  contains "$TMP_ROOT/owner-command.txt" 'PUBLISHER_HARNESS_FAILURE_CASE='
  contains "$TMP_ROOT/owner-command.txt" 'PUBLISHER_HARNESS_FAILURE_LINE='
  contains "$TMP_ROOT/owner-command.txt" 'HARNESS_FAILURE_CASE_ID'
  contains "$TMP_ROOT/owner-command.txt" 'HARNESS_FAILURE_LINE'
  contains "$TMP_ROOT/owner-command.txt" '--worker W1'
  contains "$TMP_ROOT/owner-command.txt" '--worker W2'
  contains "$TMP_ROOT/owner-command.txt" 'RESULTS_PUBLISH_W1_EXIT=$?'
  contains "$TMP_ROOT/owner-command.txt" 'RESULTS_PUBLISH_W2_EXIT=$?'
  contains "$TMP_ROOT/owner-command.txt" 'VM_TEST_EXIT=$?'
  contains "$TMP_ROOT/owner-command.txt" 'PRECHECK_DETAIL_LOG="/tmp/vm_publisher_precheck.details.log"'
  contains "$TMP_ROOT/owner-command.txt" 'cat "$PRECHECK_STAGE_LOG"'
  contains "$TMP_ROOT/owner-command.txt" '===== PRECHECK_STAGE=%s EXIT_CODE=%s COMMAND='
  contains "$TMP_ROOT/owner-command.txt" 'Publisher precheck diagnostics retained at %s'
  contains "$TMP_ROOT/owner-command.txt" 'if "${VM_TEST_ENV[@]}" bash "$VM_TEST_PATH" --no-merge "${VM_BRANCHES[@]}"'
  [[ "$(grep -Fc 'if "${VM_TEST_ENV[@]}" bash "$VM_TEST_PATH" --no-merge "${VM_BRANCHES[@]}"' "$TMP_ROOT/owner-command.txt")" -eq 1 ]] || fail 'owner command must run candidate vm_test once'
fi
if [[ -f "$AGENTS_FILE" ]]; then
  awk '/^S0 SYNC\./ {inside=1} /^S1 MERGE PHASE/ {inside=0} inside {print}' "$AGENTS_FILE" > "$TMP_ROOT/s0-sync.txt"
  contains "$TMP_ROOT/s0-sync.txt" "git fetch origin vm-results && git show origin/vm-results:'VM Result 1.txt'"
  contains "$TMP_ROOT/s0-sync.txt" "git fetch origin vm-results && git show origin/vm-results:'VM Result 2.txt'"
  not_contains "$TMP_ROOT/s0-sync.txt" 'origin/vm-results:"VM Results W1.txt"'
  not_contains "$TMP_ROOT/s0-sync.txt" 'origin/vm-results:"VM Results W2.txt"'
fi

# 10. Publisher-harness precheck identity is bounded and W1-only.
new_fixture publisher-precheck-detail new
ROOT="$TMP_ROOT/publisher-precheck-detail"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1
W1_PUBLISHER_HARNESS_FAILURE_DETAIL=CASE:scope-filter:LINE:523
SHELL_CHECKS=FAIL
VM_TEST_NOT_STARTED=precheck_failure
LOG
W2_BLOB_BEFORE="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 2.txt')"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-precheck-detail.out" FAIL
contains "$ROOT/w1-precheck-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_DETAIL_BLOB="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 1.txt')"
W1_DETAIL_HEAD="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
[[ "$(commit_paths "$ROOT/owner" "$W1_DETAIL_HEAD")" == 'VM Result 1.txt' ]] || fail 'W1 detail commit pathset is not Result 1 only'
[[ "$(blob_oid "$ROOT/owner" "$W1_DETAIL_HEAD" 'VM Result 2.txt')" == "$W2_BLOB_BEFORE" ]] || fail 'W1 detail publication changed Result 2 blob'
contains "$ROOT/owner/VM Result 1.txt" 'PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1'
contains "$ROOT/owner/VM Result 1.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=CASE:scope-filter:LINE:523'
not_contains "$ROOT/owner/VM Result 1.txt" 'PUBLISHER_HARNESS_FAILURE_CASE='
not_contains "$ROOT/owner/VM Result 1.txt" '/tmp/private'
PRECHECK_DETAIL_LINE="$(grep -F 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=' "$ROOT/owner/VM Result 1.txt" | tail -n 1)"
[[ "${#PRECHECK_DETAIL_LINE}" -le 140 ]] || fail 'published detail exceeded size bound'
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2-precheck-detail.out" FAIL
contains "$ROOT/w2-precheck-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 2.txt" 'PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1'
not_contains "$ROOT/owner/VM Result 2.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL'
not_contains "$ROOT/owner/VM Result 2.txt" 'PUBLISHER_HARNESS_FAILURE_CASE='
not_contains "$ROOT/owner/VM Result 2.txt" 'CASE:scope-filter:LINE:523'
[[ "$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 1.txt')" == "$W1_DETAIL_BLOB" ]] || fail 'W2 detail publication changed Result 1 blob'
W2_DETAIL_HEAD="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
[[ "$(commit_paths "$ROOT/owner" "$W2_DETAIL_HEAD")" == 'VM Result 2.txt' ]] || fail 'W2 detail commit pathset is not Result 2 only'

# 10b. Missing or unsafe detail must be explicit NOT_AVAILABLE.
new_fixture publisher-precheck-unavailable new
ROOT="$TMP_ROOT/publisher-precheck-unavailable"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1
SHELL_CHECKS=FAIL
VM_TEST_NOT_STARTED=precheck_failure
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/no-detail.out" FAIL
contains "$ROOT/no-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=NOT_AVAILABLE'

new_fixture publisher-precheck-unsafe new
ROOT="$TMP_ROOT/publisher-precheck-unsafe"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1
W1_PUBLISHER_HARNESS_FAILURE_DETAIL=CASE:bad;TOKEN=sample-secret;PATH=/tmp/private/key.txt
SHELL_CHECKS=FAIL
VM_TEST_NOT_STARTED=precheck_failure
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/unsafe-detail.out" FAIL
contains "$ROOT/unsafe-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=NOT_AVAILABLE'
not_contains "$ROOT/owner/VM Result 1.txt" 'sample-secret'
not_contains "$ROOT/owner/VM Result 1.txt" '/tmp/private'
UNSAFE_DETAIL_LINE="$(grep -F 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=' "$ROOT/owner/VM Result 1.txt" | tail -n 1)"
[[ "${#UNSAFE_DETAIL_LINE}" -le 140 ]] || fail 'NOT_AVAILABLE field exceeded size bound'

# 11. Independent status capture does not propagate into the interactive shell.
set +e
bash -c '
  if false; then RESULTS_PUBLISH_W1_EXIT=0; else RESULTS_PUBLISH_W1_EXIT=$?; fi
  if false; then RESULTS_PUBLISH_W2_EXIT=0; else RESULTS_PUBLISH_W2_EXIT=$?; fi
  printf "W1=%s W2=%s\\n" "$RESULTS_PUBLISH_W1_EXIT" "$RESULTS_PUBLISH_W2_EXIT"
' > "$TMP_ROOT/status.out" 2>&1
CALLER_EXIT=$?
set -e
[[ "$CALLER_EXIT" -eq 0 ]] || fail 'worker publication status capture propagated failure'
contains "$TMP_ROOT/status.out" 'W1=1 W2=1'

printf 'PASS: worker-isolated vm-results publisher regression harness (worker-scoped stage/exit/count metadata, real W2 scoped-runner output ownership inventory, W1/W2 one-path commits, baseline PASS/FAIL/NOT_AVAILABLE, no-main and RUN_NOT_STARTED, stale SHA, push retention, concurrency and tmux-safe status capture)\n'
 "$TMP_ROOT/failure-marker-exit.out" || fail "exit fallback failure line marker missing or invalid"
tree_names() { "$REAL_GIT" -C "$1" ls-tree -r --name-only "$2" | LC_ALL=C sort; }
fetch_reports() {
  "$REAL_GIT" -C "$1" fetch origin vm-results >/dev/null 2>&1
  "$REAL_GIT" -C "$1" checkout -B vm-results origin/vm-results >/dev/null 2>&1
}
commit_paths() { "$REAL_GIT" -C "$1" diff-tree --no-commit-id --name-only -r "$2" | LC_ALL=C sort; }
blob_oid() { "$REAL_GIT" -C "$1" ls-tree "$2" -- "$3" | awk '{print $3}'; }

new_fixture() {
  local name="$1" schema="$2" root="$TMP_ROOT/$1"
  HARNESS_CASE_ID="${name//[^A-Za-z0-9_.-]/_}"
  mkdir -p "$root"
  "$REAL_GIT" init --bare "$root/remote.git" >/dev/null
  "$REAL_GIT" clone "$root/remote.git" "$root/owner" >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" config user.name "VM Publisher Test"
  "$REAL_GIT" -C "$root/owner" config user.email "vm-publisher-test@example.invalid"
  printf 'main fixture\n' > "$root/owner/fixture.txt"
  "$REAL_GIT" -C "$root/owner" add fixture.txt
  "$REAL_GIT" -C "$root/owner" commit -m 'fixture main' >/dev/null
  "$REAL_GIT" -C "$root/owner" branch -M main
  "$REAL_GIT" -C "$root/owner" push -u origin main >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" switch --orphan vm-results >/dev/null 2>&1
  if [[ "$schema" == legacy ]]; then
    printf 'legacy W1 main provenance\nLEGACY_OLD_W1_RECORD\n' > "$root/owner/VM Results W1.txt"
    printf 'legacy W2 main provenance\nLEGACY_OLD_W2_RECORD\n' > "$root/owner/VM Results W2.txt"
    "$REAL_GIT" -C "$root/owner" add -- 'VM Results W1.txt' 'VM Results W2.txt'
  else
    : > "$root/owner/VM Result 1.txt"
    : > "$root/owner/VM Result 2.txt"
    "$REAL_GIT" -C "$root/owner" add -- 'VM Result 1.txt' 'VM Result 2.txt'
  fi
  "$REAL_GIT" -C "$root/owner" commit -m 'initialize isolated report fixture' >/dev/null
  "$REAL_GIT" -C "$root/owner" push -u origin vm-results >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" switch main >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" fetch origin vm-results >/dev/null 2>&1
  "$REAL_GIT" -C "$root/owner" config user.name "VM Publisher Test"
  "$REAL_GIT" -C "$root/owner" config user.email "vm-publisher-test@example.invalid"
  "$REAL_GIT" -C "$root/owner" rev-parse HEAD > "$root/main.sha"
}

write_log() {
  local target="$1" main_sha="$2" w1_status="$3" w2_status="$4"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  local w2sha="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  local w1exit=0 w2exit=0
  [[ "$w1_status" == PASS ]] || w1exit=1
  [[ "$w2_status" == PASS ]] || w2exit=1
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
PUBLISHER_PRECHECK_STAGE_BASH_N=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_w1_execution_failure - main baseline W1 failure
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - main baseline W2 failure
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$w1sha
ACTUAL=$w1sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
STAGE_REPOSITORY_RUFF=$w1_status
RUN_STAGE=SCORECARD_MYPY COMMAND=mypy
STAGE_SCORECARD_MYPY=$w1_status
RUN_STAGE=FULL_PYTEST COMMAND=pytest
FAILED tests/test_w1_fixture.py::test_w1_failure - AssertionError: W1 detail
STAGE_FULL_PYTEST=$w1_status
STAGE_FAILURE_COUNT=$([[ "$w1_status" == PASS ]] && echo 0 || echo 1)
ALL_STAGES=$w1_status
===== w2/sample-branch =====
EXPECTED=$w2sha
ACTUAL=$w2sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=W2_SCOPED_RUFF COMMAND=ruff check
STAGE_W2_SCOPED_RUFF=$w2_status
RUN_STAGE=FULL_PYTEST COMMAND=pytest
FAILED tests/test_w2_fixture.py::test_w2_failure - AssertionError: W2 detail
STAGE_FULL_PYTEST=$w2_status
STAGE_FAILURE_COUNT=$([[ "$w2_status" == PASS ]] && echo 0 || echo 1)
ALL_STAGES=$w2_status
===== Summary =====
PASS: main at $main_sha
$([[ "$w1_status" == PASS ]] && echo PASS || echo FAIL): w1/sample-branch at $w1sha (exit $w1exit)
$([[ "$w2_status" == PASS ]] && echo PASS || echo FAIL): w2/sample-branch at $w2sha (exit $w2exit)
ALL_BRANCHES=$([[ "$w1_status" == PASS && "$w2_status" == PASS ]] && echo PASS || echo FAIL)
LOG
}

write_scoped_log() {
  local target="$1" main_sha="$2" mode="${3:-match}"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  local w2sha="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  local main_w1_execution_signature="W1 execution mypy detail"
  local branch_w1_binance_line="src/crypto_trader/exchanges/binance/spot.py:21: error: W1 Binance mypy detail"
  local main_w1_binance_detail="W1 Binance mypy detail"
  local branch_mypy_command="mypy" main_mypy_exit="RUN_STAGE_EXIT=MYPY EXIT_CODE=1" main_mypy_detail="STAGE_MYPY_DETAIL=exit_code:1" branch_expected="$w1sha"
  if [[ "$mode" == "mismatch" ]]; then main_w1_execution_signature="W1 main-only execution mypy detail"; fi
  if [[ "$mode" == "reduction" ]]; then
    branch_w1_binance_line=""
    main_w1_binance_detail="W1 main-only Binance mypy detail"
  fi
  if [[ "$mode" == "interrupted" ]]; then main_mypy_exit=""; main_mypy_detail=""; fi
  if [[ "$mode" == "exit-127" ]]; then main_mypy_exit="RUN_STAGE_EXIT=MYPY EXIT_CODE=127"; main_mypy_detail="STAGE_MYPY_DETAIL=exit_code:127"; fi
  if [[ "$mode" == "command-mismatch" ]]; then branch_mypy_command="mypy --strict"; fi
  if [[ "$mode" == "ref-mismatch" ]]; then branch_expected="cccccccccccccccccccccccccccccccccccccccc"; fi
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=MYPY COMMAND=mypy
src/crypto_trader/trading_execution.py:20: error: $main_w1_execution_signature
src/crypto_trader/exchanges/binance/spot.py:21: error: $main_w1_binance_detail
src/crypto_trader/q_t_alert_family.py:30: error: W2-only mypy path filter fixture
src/crypto_trader/q_t_onset_observability.py:31: error: SHARED onset mypy detail
src/crypto_trader/unclassified_dependency.py:32: error: UNKNOWN-only mypy path filter fixture
$main_mypy_exit
STAGE_MYPY=FAIL
$main_mypy_detail
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_w1_execution_failure - main baseline W1 failure
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - main baseline W2 failure
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$branch_expected
ACTUAL=$w1sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
src/crypto_trader/early_warning_threshold.py:10:1: E501 W1 threshold Ruff detail
scripts/qt_actionability_scorecard.py:11:1: E501 W1 scorecard Ruff detail
src/crypto_trader/q_t_alert_family.py:12:1: E501 W2 alert-family Ruff detail
src/crypto_trader/q_t_onset_observability.py:13:1: E501 SHARED onset Ruff detail
STAGE_REPOSITORY_RUFF=FAIL
RUN_STAGE=MYPY COMMAND=$branch_mypy_command
src/crypto_trader/trading_execution.py:20: error: W1 execution mypy detail
$branch_w1_binance_line
src/crypto_trader/q_t_alert_family.py:32: error: W2-only branch mypy path filter fixture
src/crypto_trader/q_t_onset_observability.py:33: error: SHARED onset mypy detail
src/crypto_trader/unclassified_dependency.py:34: error: UNKNOWN-only branch mypy path filter fixture
RUN_STAGE_EXIT=MYPY EXIT_CODE=1
STAGE_MYPY=FAIL
STAGE_MYPY_DETAIL=exit_code:1
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_early_warning_threshold.py::test_w1_threshold_failure - AssertionError: W1 threshold
FAILED scripts/test_qt_actionability_scorecard.py::test_w1_scorecard_failure - AssertionError: W1 scorecard
FAILED tests/test_trading_execution.py::test_w1_execution_failure - AssertionError: W1 execution (same main baseline)
FAILED tests/test_binance_spot_adapter.py::test_w1_binance_failure - AssertionError: W1 Binance
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - AssertionError: W2 alert family (same main baseline)
FAILED tests/test_q_t_onset_observability.py::test_w2_onset_failure - AssertionError: W2 onset
FAILED tests/test_q_t_probability_calibration.py::test_w2_calibration_failure - AssertionError: W2 calibration
FAILED tests/test_surge_evaluation.py::test_w2_surge_failure - AssertionError: W2 surge
ERROR src/crypto_trader/q_t_onset_observability.py::test_shared_onset_source_failure - AssertionError: shared source
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FAILURE_COUNT=3
ALL_STAGES=FAIL
===== w2/sample-branch =====
EXPECTED=$w2sha
ACTUAL=$w2sha
STAGE_ENV_PREFLIGHT=PASS
RUN_STAGE=REPOSITORY_RUFF COMMAND=ruff check src tests
src/crypto_trader/q_t_alert_family.py:12:1: E501 W2 alert-family Ruff detail
STAGE_REPOSITORY_RUFF=FAIL
RUN_STAGE_EXIT=REPOSITORY_RUFF EXIT_CODE=1
RUN_STAGE=MYPY COMMAND=mypy
src/crypto_trader/q_t_probability_calibration.py:22: error: W2 calibration mypy detail
src/crypto_trader/q_t_scaling.py:23: error: W2 scaling mypy detail
RUN_STAGE_EXIT=MYPY EXIT_CODE=1
STAGE_MYPY=FAIL
STAGE_MYPY_DETAIL=exit_code:1
RUN_STAGE=W2_SCOPED_RUFF COMMAND=ruff check
STAGE_W2_SCOPED_RUFF=FAIL
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_q_t_alert_family.py::test_w2_alert_family_failure - AssertionError: W2 alert family (same main baseline)
FAILED tests/test_q_t_onset_observability.py::test_w2_onset_failure - AssertionError: W2 onset
FAILED tests/test_q_t_probability_calibration.py::test_w2_calibration_failure - AssertionError: W2 calibration
FAILED tests/test_surge_evaluation.py::test_w2_surge_failure - AssertionError: W2 surge
ERROR src/crypto_trader/q_t_onset_observability.py::test_shared_onset_source_failure - AssertionError: shared source
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FAILURE_COUNT=3
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $main_sha (exit 1)
FAIL: w1/sample-branch at $w1sha (exit 1)
FAIL: w2/sample-branch at $w2sha (exit 1)
ALL_BRANCHES=FAIL
LOG
}

write_comparison_pass_log() {
  local target="$1" main_sha="$2"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_baseline_w1_failure - main baseline detail
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$w1sha
ACTUAL=$w1sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_baseline_w1_failure - same W1 baseline detail
STAGE_FULL_PYTEST=FAIL
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $main_sha (exit 1)
FAIL: w1/sample-branch at $w1sha (exit 1)
ALL_BRANCHES=FAIL
LOG
}

write_worker_scoped_evidence_log() {
  local target="$1" main_sha="$2"
  local w1sha="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  local w2sha="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  cat > "$target" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$main_sha
ACTUAL=$main_sha
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_known_w1_baseline - inherited W1 baseline
FAILED tests/test_q_t_alert_family.py::test_known_w2_baseline - inherited W2 baseline
2 failed in 0.10s
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=$w1sha
ACTUAL=$w1sha
RUN_STAGE=THRESHOLD_PYTEST COMMAND=pytest tests/test_early_warning_threshold.py
collected 3 items
3 passed in 0.01s
RUN_STAGE_EXIT=THRESHOLD_PYTEST EXIT_CODE=0
STAGE_THRESHOLD_PYTEST=PASS
RUN_STAGE=SCORECARD_PYTEST COMMAND=pytest scripts/test_qt_actionability_scorecard.py
collected 4 items
1 failed, 3 passed in 0.02s
RUN_STAGE_EXIT=SCORECARD_PYTEST EXIT_CODE=1
STAGE_SCORECARD_PYTEST=FAIL
STAGE_W1_SCOPED_RUFF=PASS
W1_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/early_warning_threshold.py scripts/qt_actionability_scorecard.py
W1_SCOPED_RUFF_EXIT_CODE=0
STAGE_W1_SCOPED_MYPY=PASS
W1_SCOPED_MYPY_COMMAND=mypy scripts/qt_actionability_scorecard.py
W1_SCOPED_MYPY_EXIT_CODE=0
STAGE_W2_SCOPED_RUFF=FAIL
W2_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/q_t_alert_family.py tests/test_q_t_alert_family.py
W2_SCOPED_RUFF_EXIT_CODE=1
STAGE_W1_BASELINE_CAPTURE=PASS
FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS
FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1
FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_known_w1_baseline - inherited baseline
1 failed in 2.10s
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w2/sample-branch =====
EXPECTED=$w2sha
ACTUAL=$w2sha
STAGE_W2_SCOPED_RUFF=PASS
W2_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/q_t_alert_family.py tests/test_q_t_alert_family.py
W2_SCOPED_RUFF_EXIT_CODE=0
STAGE_W2_SCOPED_MYPY=PASS
W2_SCOPED_MYPY_COMMAND=mypy src/crypto_trader/q_t_alert_family.py
W2_SCOPED_MYPY_EXIT_CODE=0
RUN_STAGE=W2_FOCUSED_ALERT_FAMILY COMMAND=pytest tests/test_q_t_alert_family.py
collected 2 items
2 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_ALERT_FAMILY EXIT_CODE=0
STAGE_W2_FOCUSED_ALERT_FAMILY=PASS
RUN_STAGE=W2_FOCUSED_ONSET_OBSERVABILITY COMMAND=pytest tests/test_q_t_onset_observability.py
collected 3 items
3 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_ONSET_OBSERVABILITY EXIT_CODE=0
STAGE_W2_FOCUSED_ONSET_OBSERVABILITY=PASS
RUN_STAGE=W2_FOCUSED_PROBABILITY_CALIBRATION COMMAND=pytest tests/test_q_t_probability_calibration.py
collected 4 items
4 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_PROBABILITY_CALIBRATION EXIT_CODE=0
STAGE_W2_FOCUSED_PROBABILITY_CALIBRATION=PASS
RUN_STAGE=W2_FOCUSED_SURGE_EVALUATION COMMAND=pytest tests/test_surge_evaluation.py
collected 5 items
5 passed in 0.01s
RUN_STAGE_EXIT=W2_FOCUSED_SURGE_EVALUATION EXIT_CODE=0
STAGE_W2_FOCUSED_SURGE_EVALUATION=PASS
STAGE_W2_BASELINE_CAPTURE=PASS
W2_MODULE_ALERT_FAMILY_COMMAND=pytest tests/test_q_t_alert_family.py
W2_MODULE_ALERT_FAMILY_EXIT_CODE=0
W2_MODULE_ONSET_OBSERVABILITY_COMMAND=pytest tests/test_q_t_onset_observability.py
W2_MODULE_ONSET_OBSERVABILITY_EXIT_CODE=0
W2_MODULE_PROBABILITY_CALIBRATION_COMMAND=pytest tests/test_q_t_probability_calibration.py
W2_MODULE_PROBABILITY_CALIBRATION_EXIT_CODE=0
W2_MODULE_SURGE_EVALUATION_COMMAND=pytest tests/test_surge_evaluation.py
W2_MODULE_SURGE_EVALUATION_EXIT_CODE=0
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_q_t_alert_family.py::test_known_w2_baseline - inherited baseline
1 failed in 2.20s
STAGE_FULL_PYTEST=FAIL
STAGE_FULL_PYTEST_DETAIL=exit_code:1
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $main_sha (exit 1)
FAIL: w1/sample-branch at $w1sha (exit 1)
FAIL: w2/sample-branch at $w2sha (exit 1)
ALL_BRANCHES=FAIL
LOG
}


write_w2_scoped_mypy_diagnostics_log() {
  local target="$1"
  local fixture_root="$TMP_ROOT/w2-scoped-runner-output"
  local repo="$fixture_root/repo" fakebin="$fixture_root/fakebin"
  local runner_main_sha w2sha runner_exit=0
  mkdir -p "$repo/scripts" "$repo/src/crypto_trader" "$fakebin"
  "$REAL_GIT" -C "$repo" init -b main >/dev/null
  "$REAL_GIT" -C "$repo" config user.name "W2 Scoped Runner Output Test"
  "$REAL_GIT" -C "$repo" config user.email "w2-runner-output@example.invalid"
  for source in q_t_alert_family.py q_t_onset_observability.py q_t_probability_calibration.py q_t_scaling.py surge_evaluation.py trading_execution.py unclassified_dependency.py; do
    printf "# synthetic path placeholder; no W2 implementation is inspected\n" > "$repo/src/crypto_trader/$source"
  done
  cat > "$repo/scripts/run_tests.sh" <<'SH'
#!/usr/bin/env bash
printf "RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader\n"
printf "collected 1 item\n1 passed in 0.01s\n"
printf "RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=0\n"
printf "STAGE_FULL_PYTEST=PASS\n"
printf "STAGE_FAILURE_COUNT=0\nALL_STAGES=PASS\n"
SH
  chmod +x "$repo/scripts/run_tests.sh"
  "$REAL_GIT" -C "$repo" add -- scripts/run_tests.sh src
  "$REAL_GIT" -C "$repo" commit -m "synthetic W2 runner main fixture" >/dev/null
  runner_main_sha="$("$REAL_GIT" -C "$repo" rev-parse HEAD)"
  "$REAL_GIT" -C "$repo" update-ref refs/remotes/origin/main "$runner_main_sha"
  "$REAL_GIT" -C "$repo" switch -c w2/sample-branch >/dev/null
  printf "W2 branch pin fixture\n" > "$repo/w2-fixture.txt"
  "$REAL_GIT" -C "$repo" add -- w2-fixture.txt
  "$REAL_GIT" -C "$repo" commit -m "synthetic W2 runner branch fixture" >/dev/null
  w2sha="$("$REAL_GIT" -C "$repo" rev-parse HEAD)"
  cat > "$fakebin/ruff" <<'SH'
#!/usr/bin/env bash
exit 0
SH
  cat > "$fakebin/mypy" <<'SH'
#!/usr/bin/env bash
cat >&2 <<'DIAGNOSTICS'
src/crypto_trader/q_t_alert_family.py:41: error: W2 scoped alert-family diagnostic [arg-type]
src/crypto_trader/q_t_probability_calibration.py:72: error: W2 scoped calibration diagnostic [arg-type]
src/crypto_trader/q_t_scaling.py:93: error: W2 scoped scaling diagnostic [arg-type]
src/crypto_trader/q_t_onset_observability.py:24: error: SHARED scoped onset diagnostic [arg-type]
src/crypto_trader/trading_execution.py:20: error: W1 scoped dependency diagnostic [arg-type]
src/crypto_trader/unclassified_dependency.py:30: error: UNKNOWN scoped dependency diagnostic [arg-type]
Found 6 errors in 7 files (checked 5 source files)
DIAGNOSTICS
exit 1
SH
  cat > "$fakebin/pytest" <<'SH'
#!/usr/bin/env bash
printf "collected 1 item\n1 passed in 0.01s\n"
exit 0
SH
  chmod +x "$fakebin/ruff" "$fakebin/mypy" "$fakebin/pytest"
  {
    printf "PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS\n"
    printf "===== main =====\nEXPECTED=%s\nACTUAL=%s\n" "$runner_main_sha" "$runner_main_sha"
    printf "RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader\nRUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1\nSTAGE_FULL_PYTEST=FAIL\nALL_STAGES=FAIL\n"
    printf "===== w1/sample-branch =====\nEXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\nACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n"
    printf "RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader\nRUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1\nSTAGE_FULL_PYTEST=FAIL\nALL_STAGES=FAIL\n"
    printf "===== w2/sample-branch =====\nEXPECTED=%s\nACTUAL=%s\n" "$w2sha" "$w2sha"
    printf "RUNNER_OVERRIDE=w2 uses the W2-scoped fail-closed runner for w2/sample-branch.\n"
    if env PATH="$fakebin:$PATH" REPO_ROOT="$repo" W2_MAIN_SHA="$runner_main_sha" W2_EXPECTED_SHA="$w2sha" bash "$W2_SCOPED_RUNNER"; then
      runner_exit=0
    else
      runner_exit=$?
    fi
    printf "FAIL: branch w2/sample-branch at %s (exit %s)\n" "$w2sha" "$runner_exit"
    printf "===== Summary =====\nALL_BRANCHES=FAIL\n"
  } > "$target" 2>&1
  printf "%s\n" "$runner_main_sha" > "$fixture_root/main.sha"
  printf "%s\n" "$w2sha" > "$fixture_root/w2.sha"
  [[ "$runner_exit" -eq 1 ]] || fail "W2 scoped runner fixture did not preserve its mypy failure"
}

run_publisher() {
  local repo="$1" worker="$2" logfile="$3" testexit="$4" mainsha="$5" localbase="$6" out="$7" precheck="${8:-PASS}"
  if ! (
    cd "$repo"
    VM_RESULTS_LOCAL_BASE="$localbase" bash "$PUBLISHER" \
      --worker "$worker" --log "$logfile" --test-exit "$testexit" \
      --main-sha "$mainsha" \
      --command 'bash scripts/vm_test.sh --no-merge main w1/sample-branch w2/sample-branch' \
      --precheck-status "$precheck"
  ) > "$out" 2>&1; then
    cat "$out" >&2
    fail "publisher invocation failed for worker ${worker}"
  fi
}

# 1. Migration preserves each legacy history, then the W1 commit changes only Result 1.
new_fixture migration legacy
ROOT="$TMP_ROOT/migration"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1.out"
contains "$ROOT/w1.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
HEAD_W1="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
PARENT_W1="$("$REAL_GIT" -C "$ROOT/owner" rev-parse "$HEAD_W1^")"
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W1")" == 'VM Result 1.txt' ]] || fail 'W1 append commit changed more than Result 1'
[[ "$(blob_oid "$ROOT/owner" "$HEAD_W1" 'VM Result 2.txt')" == "$(blob_oid "$ROOT/owner" "$PARENT_W1" 'VM Result 2.txt')" ]] || fail 'W1 append changed Result 2 blob'
[[ "$(tree_names "$ROOT/owner" "$HEAD_W1")" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'migration did not produce exactly numbered report files'
contains "$ROOT/owner/VM Result 1.txt" 'LEGACY_HISTORICAL_ARCHIVE_BEGIN source=VM Results W1.txt'
contains "$ROOT/owner/VM Result 1.txt" 'LEGACY_OLD_W1_RECORD'
contains "$ROOT/owner/VM Result 2.txt" 'LEGACY_HISTORICAL_ARCHIVE_BEGIN source=VM Results W2.txt'
contains "$ROOT/owner/VM Result 2.txt" 'LEGACY_OLD_W2_RECORD'
contains "$ROOT/owner/VM Result 1.txt" 'REPORT_WORKER=W1'
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=w1/sample-branch'
contains "$ROOT/owner/VM Result 1.txt" 'INVOCATION_MAIN_SHA='
contains "$ROOT/owner/VM Result 1.txt" 'VM_INVOCATION_EXIT_STATUS=0'
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_SCORECARD_MYPY=PASS'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=main'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=w2/sample-branch'
not_contains "$ROOT/owner/VM Result 1.txt" 'test_w2_failure'
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_SCOPED_RUFF'
W1_ARCHIVE_END="$(grep -n '^LEGACY_HISTORICAL_ARCHIVE_END source=VM Results W1.txt$' "$ROOT/owner/VM Result 1.txt" | cut -d: -f1)"
tail -n "+$((W1_ARCHIVE_END + 1))" "$ROOT/owner/VM Result 1.txt" > "$ROOT/w1-new.txt"
not_contains "$ROOT/w1-new.txt" 'BRANCH=main'
not_contains "$ROOT/w1-new.txt" 'BRANCH=w2/sample-branch'
not_contains "$ROOT/w1-new.txt" 'test_w2_failure'

# 2. Sequential W2 publication changes only Result 2, preserving Result 1 byte-for-byte.
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 1.txt')"
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2.out"
contains "$ROOT/w2.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
HEAD_W2="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
PARENT_W2="$("$REAL_GIT" -C "$ROOT/owner" rev-parse "$HEAD_W2^")"
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W2")" == 'VM Result 2.txt' ]] || fail 'W2 append commit changed more than Result 2'
[[ "$(blob_oid "$ROOT/owner" "$HEAD_W2" 'VM Result 1.txt')" == "$W1_BLOB_BEFORE" ]] || fail 'W2 append changed Result 1 blob'
[[ "$(blob_oid "$ROOT/owner" "$HEAD_W2" 'VM Result 2.txt')" != "$(blob_oid "$ROOT/owner" "$PARENT_W2" 'VM Result 2.txt')" ]] || fail 'W2 append did not change Result 2'
contains "$ROOT/owner/VM Result 2.txt" 'REPORT_WORKER=W2'
contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=w2/sample-branch'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_SCOPED_RUFF=PASS'
not_contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=main'
not_contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=w1/sample-branch'
not_contains "$ROOT/owner/VM Result 2.txt" 'test_w1_failure'
not_contains "$ROOT/owner/VM Result 2.txt" 'SCORECARD_MYPY'

# The last two report commits are independently worker-scoped.
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W1")" == 'VM Result 1.txt' ]] || fail 'W1 commit pathset changed'
[[ "$(commit_paths "$ROOT/owner" "$HEAD_W2")" == 'VM Result 2.txt' ]] || fail 'W2 commit pathset changed'
[[ "$(tree_names "$ROOT/owner" "$HEAD_W2")" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'numbered report tree contains unexpected files'

# 3. Mixed-lane full-suite diagnostics are filtered by worker ownership.
#    src/crypto_trader/q_t_onset_observability.py is byte-identical on W1/W2
#    and is classified SHARED; diagnostics for that source are omitted from
#    both worker reports. tests/test_q_t_onset_observability.py remains a W2
#    test path. Global stage statuses remain FAIL; the full log stays local.
new_fixture scope-filter new
ROOT="$TMP_ROOT/scope-filter"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_scoped_log "$ROOT/vm_test.log" "$MAIN_SHA"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-scope.out"
contains "$ROOT/w1-scope.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
W1_LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/w1-scope.out" | tail -n 1)"
contains "$W1_REPORT" 'DIAGNOSTIC_FILTER_POLICY=explicit_worker_owned_path_allowlist'
contains "$W1_REPORT" 'DIAGNOSTIC_SHARED_PATH_POLICY=omit_from_both_worker_summaries:src/crypto_trader/q_t_onset_observability.py'
contains "$W1_REPORT" 'DIAGNOSTIC_OWNERSHIP_W1=early_warning_threshold,actionability_scorecard,trading_execution,Binance_Spot'
contains "$W1_REPORT" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=FAIL'
contains "$W1_REPORT" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$W1_REPORT" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=3'
contains "$W1_REPORT" 'STAGE_REPOSITORY_RUFF=FAIL'
contains "$W1_REPORT" 'STAGE_MYPY=FAIL'
contains "$W1_REPORT" 'STAGE_FULL_PYTEST=FAIL'
contains "$W1_REPORT" 'early_warning_threshold.py:10:1: E501 W1 threshold Ruff detail'
contains "$W1_REPORT" 'qt_actionability_scorecard.py:11:1: E501 W1 scorecard Ruff detail'
contains "$W1_REPORT" 'trading_execution.py:20: error: W1 execution mypy detail'
contains "$W1_REPORT" 'binance/spot.py:21: error: W1 Binance mypy detail'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_POLICY=no_new_branch_signatures'
contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=PASS'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=PASS'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_RESOLUTION_STATUS=NONE'
contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_COMMON_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=0'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=0'
not_contains "$W1_REPORT" 'W2-only mypy path filter fixture'
not_contains "$W1_REPORT" 'SHARED onset mypy detail'
not_contains "$W1_REPORT" 'UNKNOWN-only mypy path filter fixture'
contains "$W1_REPORT" 'tests/test_early_warning_threshold.py::test_w1_threshold_failure'
contains "$W1_REPORT" 'scripts/test_qt_actionability_scorecard.py::test_w1_scorecard_failure'
contains "$W1_REPORT" 'tests/test_trading_execution.py::test_w1_execution_failure'
contains "$W1_REPORT" 'tests/test_binance_spot_adapter.py::test_w1_binance_failure'
not_contains "$W1_REPORT" 'q_t_alert_family.py'
not_contains "$W1_REPORT" 'q_t_probability_calibration.py'
not_contains "$W1_REPORT" 'q_t_scaling.py'
not_contains "$W1_REPORT" 'surge_evaluation.py'
not_contains "$W1_REPORT" 'test_q_t_alert_family.py::'
not_contains "$W1_REPORT" 'test_q_t_onset_observability.py::'
not_contains "$W1_REPORT" 'test_q_t_probability_calibration.py::'
not_contains "$W1_REPORT" 'test_surge_evaluation.py::'
not_contains "$W1_REPORT" 'src/crypto_trader/q_t_onset_observability.py:'
contains "$W1_LOCAL_DIR/vm_test.log" 'SHARED onset Ruff detail'
contains "$W1_LOCAL_DIR/vm_test.log" 'test_w2_surge_failure'

# A branch-only signature is a regression and must remain FAIL.
write_scoped_log "$ROOT/mypy-mismatch.log" "$MAIN_SHA" mismatch
run_publisher "$ROOT/owner" W1 "$ROOT/mypy-mismatch.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-mypy-mismatch.out"
contains "$ROOT/w1-mypy-mismatch.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=FAIL'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=FAIL'
contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_COMMON_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=1'
not_contains "$W1_REPORT" 'W1 main-only execution mypy detail'

# Main-only reductions with zero branch-only signatures are a no-new PASS;
# their source-level attribution remains explicitly NEEDS_REVIEW. Use a unique
# main-only marker because each synthetic report appends to the same report file.
write_scoped_log "$ROOT/mypy-reduction.log" "$MAIN_SHA" reduction
run_publisher "$ROOT/owner" W1 "$ROOT/mypy-reduction.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-mypy-reduction.out"
contains "$ROOT/w1-mypy-reduction.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=PASS'
contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=NEEDS_REVIEW'
contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=2'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_COMMON_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=1'
contains "$W1_REPORT" 'W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=0'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_RESOLUTION_STATUS=NEEDS_REVIEW'
contains "$W1_REPORT" 'W1_MYPY_MAIN_ONLY_PATH=src/crypto_trader/exchanges/binance/spot.py COUNT=1'
not_contains "$W1_REPORT" 'W1 main-only Binance mypy detail'

# Missing exit, command mismatch and ref mismatch must leave comparison NOT_AVAILABLE.
for mode in interrupted command-mismatch ref-mismatch exit-127; do
  write_scoped_log "$ROOT/mypy-$mode.log" "$MAIN_SHA" "$mode"
  run_publisher "$ROOT/owner" W1 "$ROOT/mypy-$mode.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-mypy-$mode.out"
  contains "$ROOT/w1-mypy-$mode.out" 'RESULTS_PUBLISH=PASS'
  fetch_reports "$ROOT/owner"
  W1_REPORT="$ROOT/owner/VM Result 1.txt"
  contains "$W1_REPORT" 'W1_MYPY_NO_NEW_SIGNATURE_COMPARISON=NOT_AVAILABLE'
  contains "$W1_REPORT" 'W1_MYPY_SIGNATURE_COMPARISON=NOT_AVAILABLE'
  contains "$W1_REPORT" 'W1_MYPY_MAIN_SIGNATURE_COUNT=unknown'
  contains "$W1_REPORT" 'W1_MYPY_BRANCH_SIGNATURE_COUNT=unknown'
done
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2-scope.out"
contains "$ROOT/w2-scope.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W2_REPORT="$ROOT/owner/VM Result 2.txt"
W2_LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/w2-scope.out" | tail -n 1)"
contains "$W2_REPORT" 'DIAGNOSTIC_OWNERSHIP_W2=qt_alert_family,qt_onset_tests,qt_probability_calibration,qt_scaling,surge_evaluation'
contains "$W2_REPORT" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=FAIL'
contains "$W2_REPORT" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$W2_REPORT" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=3'
contains "$W2_REPORT" 'STAGE_REPOSITORY_RUFF=FAIL'
contains "$W2_REPORT" 'STAGE_MYPY=FAIL'
contains "$W2_REPORT" 'STAGE_FULL_PYTEST=FAIL'
contains "$W2_REPORT" 'q_t_alert_family.py:12:1: E501 W2 alert-family Ruff detail'
contains "$W2_REPORT" 'q_t_probability_calibration.py:22: error: W2 calibration mypy detail'
contains "$W2_REPORT" 'q_t_scaling.py:23: error: W2 scaling mypy detail'
contains "$W2_REPORT" 'tests/test_q_t_alert_family.py::test_w2_alert_family_failure'
contains "$W2_REPORT" 'tests/test_q_t_onset_observability.py::test_w2_onset_failure'
contains "$W2_REPORT" 'tests/test_q_t_probability_calibration.py::test_w2_calibration_failure'
contains "$W2_REPORT" 'tests/test_surge_evaluation.py::test_w2_surge_failure'
not_contains "$W2_REPORT" 'early_warning_threshold.py'
not_contains "$W2_REPORT" 'qt_actionability_scorecard.py'
not_contains "$W2_REPORT" 'trading_execution.py'
not_contains "$W2_REPORT" 'binance/spot.py'
not_contains "$W2_REPORT" 'test_early_warning_threshold.py::'
not_contains "$W2_REPORT" 'test_qt_actionability_scorecard.py::'
not_contains "$W2_REPORT" 'test_trading_execution.py::'
not_contains "$W2_REPORT" 'test_binance_spot_adapter.py::'
not_contains "$W2_REPORT" 'src/crypto_trader/q_t_onset_observability.py:'
not_contains "$W2_REPORT" 'SHARED onset mypy detail'
contains "$W2_LOCAL_DIR/vm_test.log" 'SHARED onset mypy detail'
contains "$W2_LOCAL_DIR/vm_test.log" 'test_w1_threshold_failure'
W2_BLOB_AFTER="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
[[ "$W1_BLOB_BEFORE" == "$W2_BLOB_AFTER" ]] || fail 'W2 scope-filter append changed Result 1 counterpart blob'

# 3b. W2-scoped mypy diagnostics are captured from the exact RUN_STAGE output.
#     W2-owned diagnostics belong only in Result 2; the shared onset source is
#     omitted under the explicit SHARED policy and remains in the local log.
new_fixture w2-scoped-mypy-diagnostics new
ROOT="$TMP_ROOT/w2-scoped-mypy-diagnostics"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_w2_scoped_mypy_diagnostics_log "$ROOT/vm_test.log" "$MAIN_SHA"
W2_RUN_MAIN_SHA="$(cat "$TMP_ROOT/w2-scoped-runner-output/main.sha")"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$W2_RUN_MAIN_SHA" "$ROOT/local" "$ROOT/w1-scoped-mypy.out"
contains "$ROOT/w1-scoped-mypy.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
contains "$W1_REPORT" 'DIAGNOSTIC_SHARED_PATH_POLICY=omit_from_both_worker_summaries:src/crypto_trader/q_t_onset_observability.py'
not_contains "$W1_REPORT" 'RUN_STAGE_COMMAND_W2_SCOPED_MYPY='
not_contains "$W1_REPORT" 'W2 scoped alert-family diagnostic'
not_contains "$W1_REPORT" 'W2 scoped calibration diagnostic'
not_contains "$W1_REPORT" 'W2 scoped scaling diagnostic'
not_contains "$W1_REPORT" 'SHARED scoped onset diagnostic'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_INVENTORY_STATUS=CAPTURED'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_DIAGNOSTIC_TOTAL_COUNT=6'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_OWNED_COUNT=3'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_SHARED_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_UNKNOWN_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_BEGIN'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_PATH=src/crypto_trader/trading_execution.py OWNER=W1 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_DIAGNOSTIC=src/crypto_trader/trading_execution.py:20: error: W1 scoped dependency diagnostic'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED_END'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_PATH=src/crypto_trader/q_t_alert_family.py OWNER=W2 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_PATH=src/crypto_trader/q_t_probability_calibration.py OWNER=W2 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_W2_PATH=src/crypto_trader/q_t_scaling.py OWNER=W2 COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_SHARED_PATH=src/crypto_trader/q_t_onset_observability.py OWNER=SHARED COUNT=1'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_UNKNOWN_PATH=src/crypto_trader/unclassified_dependency.py OWNER=UNKNOWN COUNT=1'
contains "$W1_REPORT" 'trading_execution.py:20: error: W1 scoped dependency diagnostic'

# If the scoped mypy process is unavailable (e.g. tool missing), the inventory
# is NOT_AVAILABLE rather than a misleading CAPTURED zero/partial diagnostic set.
sed 's/RUN_STAGE_EXIT=W2_SCOPED_MYPY EXIT_CODE=1/RUN_STAGE_EXIT=W2_SCOPED_MYPY EXIT_CODE=127/' \
  "$ROOT/vm_test.log" > "$ROOT/vm_test-w2-mypy-127.log"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test-w2-mypy-127.log" 1 "$W2_RUN_MAIN_SHA" "$ROOT/local" "$ROOT/w1-scoped-mypy-127.out"
contains "$ROOT/w1-scoped-mypy-127.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_REPORT="$ROOT/owner/VM Result 1.txt"
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_INVENTORY_STATUS=NOT_AVAILABLE'
contains "$W1_REPORT" 'CROSS_LANE_W2_SCOPED_MYPY_DIAGNOSTIC_TOTAL_COUNT=unknown'
not_contains "$W1_REPORT" 'W1 scoped dependency diagnostic'
not_contains "$W1_REPORT" 'W2 scoped alert-family diagnostic'
not_contains "$W1_REPORT" 'W2 scoped calibration diagnostic'
not_contains "$W1_REPORT" 'W2 scoped scaling diagnostic'
not_contains "$W1_REPORT" 'SHARED scoped onset diagnostic'
not_contains "$W1_REPORT" 'UNKNOWN scoped dependency diagnostic'
# Capture the updated Result 1 blob after the W1 retry so the following W2
# append proves it leaves the latest counterpart byte-identical.
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 1 "$W2_RUN_MAIN_SHA" "$ROOT/local" "$ROOT/w2-scoped-mypy.out"
contains "$ROOT/w2-scoped-mypy.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W2_REPORT="$ROOT/owner/VM Result 2.txt"
W2_LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/w2-scoped-mypy.out" | tail -n 1)"
contains "$W2_REPORT" 'DIAGNOSTIC_SHARED_PATH_POLICY=omit_from_both_worker_summaries:src/crypto_trader/q_t_onset_observability.py'
contains "$W2_REPORT" 'STAGE_W2_SCOPED_MYPY=FAIL'
contains "$W2_REPORT" 'STAGE_W2_SCOPED_MYPY_DETAIL=exit_code:1'
contains "$W2_REPORT" 'RUN_STAGE_COMMAND_W2_SCOPED_MYPY=mypy src/crypto_trader/q_t_alert_family.py'
contains "$W2_REPORT" 'RUN_STAGE_EXIT_CODE_W2_SCOPED_MYPY=1'
contains "$W2_REPORT" 'q_t_alert_family.py:41: error: W2 scoped alert-family diagnostic'
contains "$W2_REPORT" 'q_t_probability_calibration.py:72: error: W2 scoped calibration diagnostic'
contains "$W2_REPORT" 'q_t_scaling.py:93: error: W2 scoped scaling diagnostic'
not_contains "$W2_REPORT" 'SHARED scoped onset diagnostic'
not_contains "$W2_REPORT" 'W1 scoped dependency diagnostic'
not_contains "$W2_REPORT" 'trading_execution.py'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_INVENTORY_STATUS=CAPTURED'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_TOTAL_COUNT=6'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_W2_OWNED_COUNT=3'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_SHARED_COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_UNKNOWN_COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_OTHER_WORKER_COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_PATH=src/crypto_trader/q_t_onset_observability.py OWNER=SHARED COUNT=1'
contains "$W2_REPORT" 'W2_SCOPED_MYPY_DIAGNOSTIC_PATH=src/crypto_trader/unclassified_dependency.py OWNER=UNKNOWN COUNT=1'
not_contains "$W2_REPORT" 'W1 scoped dependency diagnostic'
not_contains "$W2_REPORT" 'UNKNOWN scoped dependency diagnostic'
[[ "$W1_BLOB_BEFORE" == "$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')" ]] || fail 'W2 scoped mypy append changed Result 1 counterpart blob'
contains "$W2_LOCAL_DIR/vm_test.log" 'SHARED scoped onset diagnostic'
contains "$W2_LOCAL_DIR/vm_test.log" 'W1 scoped dependency diagnostic'
contains "$W2_LOCAL_DIR/vm_test.log" 'UNKNOWN scoped dependency diagnostic'

# 4. A worker's full-suite failures identical to main are a clean comparison.
new_fixture comparison-pass new
ROOT="$TMP_ROOT/comparison-pass"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_comparison_pass_log "$ROOT/vm_test.log" "$MAIN_SHA"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/comparison-pass.out"
contains "$ROOT/comparison-pass.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
contains "$ROOT/owner/VM Result 1.txt" 'ALL_STAGES=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=main'

# 4b. Selected-worker scoped overrides, exact stage exits, pytest counts and
#     baseline-capture metadata survive the report without cross-lane leakage.
new_fixture scoped-evidence new
ROOT="$TMP_ROOT/scoped-evidence"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_worker_scoped_evidence_log "$ROOT/vm_test.log" "$MAIN_SHA"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-evidence.out"
contains "$ROOT/w1-evidence.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_BLOB_BEFORE="$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')"
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W1_SCOPED_RUFF=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/early_warning_threshold.py scripts/qt_actionability_scorecard.py'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_RUFF_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_MYPY_COMMAND=mypy scripts/qt_actionability_scorecard.py'
contains "$ROOT/owner/VM Result 1.txt" 'W1_SCOPED_MYPY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W1_SCOPED_MYPY=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W1_BASELINE_CAPTURE=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=PASS'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COMMAND_THRESHOLD_PYTEST=pytest tests/test_early_warning_threshold.py'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_EXIT_CODE_THRESHOLD_PYTEST=0'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COUNTS_THRESHOLD_PYTEST COLLECTED=3 PASSED=3 FAILED=0'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COMMAND_SCORECARD_PYTEST=pytest scripts/test_qt_actionability_scorecard.py'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_EXIT_CODE_SCORECARD_PYTEST=1'
contains "$ROOT/owner/VM Result 1.txt" 'RUN_STAGE_COUNTS_SCORECARD_PYTEST COLLECTED=4 PASSED=3 FAILED=1'
grep -Fxq 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS' "$ROOT/owner/VM Result 1.txt" || fail 'W1 proof-bearing comparison was not PASS'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 1.txt" 'ALL_STAGES=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W2_SCOPED_RUFF'
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_SCOPED_RUFF_COMMAND='
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_SCOPED_MYPY_COMMAND='
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_BASELINE_FAILURE_COUNT'
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2-evidence.out"
contains "$ROOT/w2-evidence.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_SCOPED_RUFF=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_RUFF_COMMAND=ruff check src/crypto_trader/q_t_alert_family.py tests/test_q_t_alert_family.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_RUFF_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_MYPY_COMMAND=mypy src/crypto_trader/q_t_alert_family.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_SCOPED_MYPY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_SCOPED_MYPY=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_BASELINE_CAPTURE=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_ALERT_FAMILY=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_ONSET_OBSERVABILITY=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_PROBABILITY_CALIBRATION=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W2_FOCUSED_SURGE_EVALUATION=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_BASELINE_CAPTURE_STATUS=PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 2.txt" 'W2_BASELINE_NEW_FAILURE_COUNT=0'
contains "$ROOT/owner/VM Result 2.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=1'
contains "$ROOT/owner/VM Result 2.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=0'
grep -Fxq 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=PASS' "$ROOT/owner/VM Result 2.txt" || fail 'W2 proof-bearing comparison was not PASS'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_COMMAND=pytest tests/test_q_t_alert_family.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_COLLECTED=2'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_PASSED=2'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ALERT_FAMILY_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_COMMAND=pytest tests/test_q_t_onset_observability.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_COLLECTED=3'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_PASSED=3'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_ONSET_OBSERVABILITY_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_COMMAND=pytest tests/test_q_t_probability_calibration.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_COLLECTED=4'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_PASSED=4'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_PROBABILITY_CALIBRATION_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_COMMAND=pytest tests/test_surge_evaluation.py'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_EXIT_CODE=0'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_COLLECTED=5'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_PASSED=5'
contains "$ROOT/owner/VM Result 2.txt" 'W2_MODULE_SURGE_EVALUATION_FAILED=0'
contains "$ROOT/owner/VM Result 2.txt" 'RUN_STAGE_COMMAND_FULL_PYTEST=pytest --cov=crypto_trader'
contains "$ROOT/owner/VM Result 2.txt" 'RUN_STAGE_EXIT_CODE_FULL_PYTEST=1'
contains "$ROOT/owner/VM Result 2.txt" 'RUN_STAGE_COUNTS_FULL_PYTEST COLLECTED=1 PASSED=unknown FAILED=1'
contains "$ROOT/owner/VM Result 2.txt" 'ALL_STAGES=FAIL'
not_contains "$ROOT/owner/VM Result 2.txt" 'STAGE_W1_SCOPED_RUFF'
not_contains "$ROOT/owner/VM Result 2.txt" 'W1_BASELINE_FAILURE_COUNT'
[[ "$(blob_oid "$ROOT/owner" HEAD 'VM Result 1.txt')" == "$W1_BLOB_BEFORE" ]] || fail 'W2 scoped evidence append changed Result 1 counterpart blob'
[[ "$(tree_names "$ROOT/owner" HEAD)" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'scoped evidence fixture changed report tree'

# 5b. A worker full-pytest run without any main branch section is NOT_AVAILABLE.
new_fixture no-main-section new
ROOT="$TMP_ROOT/no-main-section"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== w1/sample-branch =====
EXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_worker_failure_without_main - worker failure
1 failed in 0.10s
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== Summary =====
FAIL: w1/sample-branch at aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa (exit 1)
ALL_BRANCHES=FAIL
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/no-main.out"
contains "$ROOT/no-main.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=w1/sample-branch'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=main'

# 5. A baseline comparison is NOT_AVAILABLE when main's full pytest never ran.
new_fixture comparison-unavailable new
ROOT="$TMP_ROOT/comparison-unavailable"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$MAIN_SHA
ACTUAL=$MAIN_SHA
STAGE_FULL_PYTEST=FAIL
STAGE_FULL_PYTEST_DETAIL=missing_required_executable:pytest
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_baseline_w1_failure - W1 test failure
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $MAIN_SHA (exit 1)
FAIL: w1/sample-branch at aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa (exit 1)
ALL_BRANCHES=FAIL
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/comparison-unavailable.out"
contains "$ROOT/comparison-unavailable.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=unknown'

# 5c. A main full-pytest heading without an exit record is incomplete evidence.
new_fixture incomplete-main new
ROOT="$TMP_ROOT/incomplete-main"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$MAIN_SHA
ACTUAL=$MAIN_SHA
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_incomplete_main_baseline - interrupted baseline
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== w1/sample-branch =====
EXPECTED=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader
FAILED tests/test_trading_execution.py::test_incomplete_worker_run - worker failure
RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=1
STAGE_FULL_PYTEST=FAIL
ALL_STAGES=FAIL
===== Summary =====
FAIL: main at $MAIN_SHA (exit 1)
FAIL: w1/sample-branch at aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa (exit 1)
ALL_BRANCHES=FAIL
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/incomplete-main.out"
contains "$ROOT/incomplete-main.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_NEW_FAILURE_COUNT=unknown'

# 6. A W1 failure is recorded independently of invocation-level status.
new_fixture fail new
ROOT="$TMP_ROOT/fail"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" FAIL PASS
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 1 "$MAIN_SHA" "$ROOT/local" "$ROOT/fail.out"
contains "$ROOT/fail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'VM_INVOCATION_EXIT_STATUS=1'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH_RUNNER_EXIT_STATUS=1'
not_contains "$ROOT/owner/VM Result 1.txt" 'test_w2_failure'

# 4. Missing worker branch creates a not-started failure only in that worker report.
new_fixture missing new
ROOT="$TMP_ROOT/missing"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
===== main =====
EXPECTED=$MAIN_SHA
ACTUAL=$MAIN_SHA
ALL_STAGES=PASS
===== w2/sample-branch =====
EXPECTED=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
ACTUAL=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
ALL_STAGES=PASS
===== Summary =====
PASS: main at $MAIN_SHA
PASS: w2/sample-branch at bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
ALL_BRANCHES=PASS
LOG
W2_BEFORE="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 2.txt')"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/missing.out"
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'BRANCH=RUN_NOT_STARTED'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_CAPTURE_STATUS=NOT_AVAILABLE'
contains "$ROOT/owner/VM Result 1.txt" 'W1_BASELINE_FAILURE_COUNT=unknown'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
not_contains "$ROOT/owner/VM Result 1.txt" 'STAGE_W2_SCOPED_RUFF'
not_contains "$ROOT/owner/VM Result 1.txt" 'W2_BASELINE_FAILURE_COUNT=1'
[[ "$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 2.txt')" == "$W2_BEFORE" ]] || fail 'missing W1 branch changed Result 2'

# 4c. A stale branch SHA is downgraded even if the summary says PASS.
new_fixture stale-sha new
ROOT="$TMP_ROOT/stale-sha"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
sed -i '0,/ACTUAL=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/s//ACTUAL=cccccccccccccccccccccccccccccccccccccccc/' "$ROOT/vm_test.log"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/stale-sha.out"
contains "$ROOT/stale-sha.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'EXPECTED_SHA=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
contains "$ROOT/owner/VM Result 1.txt" 'ACTUAL_SHA=cccccccccccccccccccccccccccccccccccccccc'
contains "$ROOT/owner/VM Result 1.txt" 'FINAL_BRANCH_RESULT=FAIL'
contains "$ROOT/owner/VM Result 1.txt" 'PUBLISHER_GUARD=PASS_SUMMARY_DOWNGRADED_DUE_TO_MISSING_OR_MISMATCHED_STAGE_REF'

# 5. Push rejection retains only the selected report and complete local VM log.
new_fixture pushfail new
ROOT="$TMP_ROOT/pushfail"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
mkdir -p "$ROOT/remote.git/hooks"
cat > "$ROOT/remote.git/hooks/pre-receive" <<'HOOK'
#!/bin/sh
echo 'controlled publisher rejection' >&2
exit 1
HOOK
chmod +x "$ROOT/remote.git/hooks/pre-receive"
if run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/pushfail.out"; then
  fail 'publisher passed after rejected push'
fi
contains "$ROOT/pushfail.out" 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'
LOCAL_DIR="$(sed -n 's/^LOCAL_REPORT_DIR=//p' "$ROOT/pushfail.out" | tail -n 1)"
[[ -f "$LOCAL_DIR/VM Result 1.txt" ]] || fail 'selected local report not retained'
[[ -f "$LOCAL_DIR/vm_test.log" ]] || fail 'full local VM log not retained'
[[ ! -f "$LOCAL_DIR/VM Result 2.txt" ]] || fail 'counterpart local report unexpectedly created'

# 6. A concurrent W2 update is not lost when W1's first push races.
new_fixture race new
ROOT="$TMP_ROOT/race"
MAIN_SHA="$(cat "$ROOT/main.sha")"
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/racer" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/racer" config user.name "Concurrent Publisher"
"$REAL_GIT" -C "$ROOT/racer" config user.email "concurrent-publisher@example.invalid"
"$REAL_GIT" -C "$ROOT/racer" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/racer" checkout -B vm-results origin/vm-results >/dev/null 2>&1
mkdir -p "$ROOT/fakebin"
cat > "$ROOT/fakebin/git" <<'SHIM'
#!/usr/bin/env bash
set -e
if [[ "${1:-}" == "-C" && "${3:-}" == "push" && ! -f "${VM_RESULTS_RACE_MARKER:?}" ]]; then
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" checkout vm-results >/dev/null 2>&1
  printf 'CONCURRENT_W2_RECORD\n' >> "$VM_RESULTS_RACER_REPO/VM Result 2.txt"
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" add -- 'VM Result 2.txt'
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" commit -m 'concurrent W2 append' >/dev/null
  "$REAL_GIT_FOR_TEST" -C "$VM_RESULTS_RACER_REPO" push origin vm-results >/dev/null 2>&1
  : > "$VM_RESULTS_RACE_MARKER"
fi
exec "$REAL_GIT_FOR_TEST" "$@"
SHIM
chmod +x "$ROOT/fakebin/git"
(
  cd "$ROOT/owner"
  PATH="$ROOT/fakebin:$PATH" REAL_GIT_FOR_TEST="$REAL_GIT" \
  VM_RESULTS_RACER_REPO="$ROOT/racer" VM_RESULTS_RACE_MARKER="$ROOT/raced.once" \
  VM_RESULTS_LOCAL_BASE="$ROOT/local" \
    bash "$PUBLISHER" --worker W1 --log "$ROOT/vm_test.log" --test-exit 0 --main-sha "$MAIN_SHA" \
      --command 'bash scripts/vm_test.sh --no-merge main w1/sample-branch w2/sample-branch' --precheck-status PASS
) > "$ROOT/race.out" 2>&1 || { cat "$ROOT/race.out" >&2; fail 'concurrent retry did not complete'; }
contains "$ROOT/race.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
RACE_HEAD="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
RACE_PARENT="$("$REAL_GIT" -C "$ROOT/owner" rev-parse "$RACE_HEAD^")"
contains "$ROOT/owner/VM Result 2.txt" 'CONCURRENT_W2_RECORD'
[[ "$(commit_paths "$ROOT/owner" "$RACE_HEAD")" == 'VM Result 1.txt' ]] || fail 'race retry commit was not W1-only'
[[ "$(blob_oid "$ROOT/owner" "$RACE_HEAD" 'VM Result 2.txt')" == "$(blob_oid "$ROOT/owner" "$RACE_PARENT" 'VM Result 2.txt')" ]] || fail 'W1 retry changed concurrently updated Result 2'

# 7. Refresh a stale report ref after a root rewrite and preserve the replacement legacy history.
new_fixture rewrite legacy
ROOT="$TMP_ROOT/rewrite"
MAIN_SHA="$(cat "$ROOT/main.sha")"
"$REAL_GIT" clone "$ROOT/remote.git" "$ROOT/rewriter" >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" config user.name "Report Root Rewriter"
"$REAL_GIT" -C "$ROOT/rewriter" config user.email "report-root-rewriter@example.invalid"
"$REAL_GIT" -C "$ROOT/rewriter" fetch origin vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" checkout -B vm-results origin/vm-results >/dev/null 2>&1
"$REAL_GIT" -C "$ROOT/rewriter" switch --orphan vm-results-reset >/dev/null 2>&1
printf 'rewritten W1 archive\n' > "$ROOT/rewriter/VM Results W1.txt"
printf 'rewritten W2 archive\n' > "$ROOT/rewriter/VM Results W2.txt"
"$REAL_GIT" -C "$ROOT/rewriter" add -- 'VM Results W1.txt' 'VM Results W2.txt'
"$REAL_GIT" -C "$ROOT/rewriter" commit -m 'rewrite legacy report root' >/dev/null
"$REAL_GIT" -C "$ROOT/rewriter" push --force origin HEAD:refs/heads/vm-results >/dev/null 2>&1
write_log "$ROOT/vm_test.log" "$MAIN_SHA" PASS PASS
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 0 "$MAIN_SHA" "$ROOT/local" "$ROOT/rewrite.out"
contains "$ROOT/rewrite.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'rewritten W1 archive'
contains "$ROOT/owner/VM Result 2.txt" 'rewritten W2 archive'
contains "$ROOT/owner/VM Result 2.txt" 'BRANCH=w2/sample-branch'
[[ "$(tree_names "$ROOT/owner" origin/vm-results)" == "$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')" ]] || fail 'rewritten result tree is not exactly the two numbered reports'

# 8. The script uses a guarded one-time root migration and non-force normal pushes.
grep -Fq -- '--force-with-lease="refs/heads/vm-results:$REMOTE"' "$PUBLISHER" || fail 'one-time migration is not lease guarded'
grep -Fq -- 'push origin HEAD:refs/heads/vm-results' "$PUBLISHER" || fail 'normal non-force report push missing'
if grep -Eq 'git .*push .*--force([[:space:]]|$)' "$PUBLISHER"; then fail 'unguarded force push found'; fi

# 9. The owner command extracts both candidate scripts and calls publishers independently.
AGENTS_FILE="$SCRIPT_DIR/../AGENTS.md"
if [[ -f "$AGENTS_FILE" ]]; then
  awk 'BEGIN { fence=sprintf("%c%c%c",96,96,96) } /^## 5\. THE OWNER.S TEST COMMAND/{inside=1;next} inside && substr($0,1,3)==fence {if (!seen) {seen=1; next} else exit} seen {print}' "$AGENTS_FILE" > "$TMP_ROOT/owner-command.txt"
  if grep -Eq '(^|[;&|[:space:]])(set[[:space:]]+-e|exit|exec|logout)([[:space:];&|]|$)' "$TMP_ROOT/owner-command.txt"; then fail 'owner command contains tmux-terminating directive'; fi
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/publish_vm_results.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/test_publish_vm_results.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/run_tests_w2_scoped.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'git show "origin/$HARNESS_BRANCH:scripts/test_run_tests_w2_scoped.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'VM_TEST_PATH="$CANDIDATE_PUBLISHER_ROOT/scripts/vm_test.sh"'
  contains "$TMP_ROOT/owner-command.txt" 'VM_W2_RUNNER_OVERRIDE=$CANDIDATE_W2_RUNNER_PATH'
  contains "$TMP_ROOT/owner-command.txt" 'W2_EXPECTED_SHA=$W2_EXPECTED_SHA'
  contains "$TMP_ROOT/owner-command.txt" 'PRECHECK_DETAIL_LOG="/tmp/vm_publisher_precheck.details.log"'
  contains "$TMP_ROOT/owner-command.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL'
  contains "$TMP_ROOT/owner-command.txt" 'PUBLISHER_HARNESS_FAILURE_CASE='
  contains "$TMP_ROOT/owner-command.txt" 'PUBLISHER_HARNESS_FAILURE_LINE='
  contains "$TMP_ROOT/owner-command.txt" 'HARNESS_FAILURE_CASE_ID'
  contains "$TMP_ROOT/owner-command.txt" 'HARNESS_FAILURE_LINE'
  contains "$TMP_ROOT/owner-command.txt" '--worker W1'
  contains "$TMP_ROOT/owner-command.txt" '--worker W2'
  contains "$TMP_ROOT/owner-command.txt" 'RESULTS_PUBLISH_W1_EXIT=$?'
  contains "$TMP_ROOT/owner-command.txt" 'RESULTS_PUBLISH_W2_EXIT=$?'
  contains "$TMP_ROOT/owner-command.txt" 'VM_TEST_EXIT=$?'
  contains "$TMP_ROOT/owner-command.txt" 'PRECHECK_DETAIL_LOG="/tmp/vm_publisher_precheck.details.log"'
  contains "$TMP_ROOT/owner-command.txt" 'cat "$PRECHECK_STAGE_LOG"'
  contains "$TMP_ROOT/owner-command.txt" '===== PRECHECK_STAGE=%s EXIT_CODE=%s COMMAND='
  contains "$TMP_ROOT/owner-command.txt" 'Publisher precheck diagnostics retained at %s'
  contains "$TMP_ROOT/owner-command.txt" 'if "${VM_TEST_ENV[@]}" bash "$VM_TEST_PATH" --no-merge "${VM_BRANCHES[@]}"'
  [[ "$(grep -Fc 'if "${VM_TEST_ENV[@]}" bash "$VM_TEST_PATH" --no-merge "${VM_BRANCHES[@]}"' "$TMP_ROOT/owner-command.txt")" -eq 1 ]] || fail 'owner command must run candidate vm_test once'
fi
if [[ -f "$AGENTS_FILE" ]]; then
  awk '/^S0 SYNC\./ {inside=1} /^S1 MERGE PHASE/ {inside=0} inside {print}' "$AGENTS_FILE" > "$TMP_ROOT/s0-sync.txt"
  contains "$TMP_ROOT/s0-sync.txt" "git fetch origin vm-results && git show origin/vm-results:'VM Result 1.txt'"
  contains "$TMP_ROOT/s0-sync.txt" "git fetch origin vm-results && git show origin/vm-results:'VM Result 2.txt'"
  not_contains "$TMP_ROOT/s0-sync.txt" 'origin/vm-results:"VM Results W1.txt"'
  not_contains "$TMP_ROOT/s0-sync.txt" 'origin/vm-results:"VM Results W2.txt"'
fi

# 10. Publisher-harness precheck identity is bounded and W1-only.
new_fixture publisher-precheck-detail new
ROOT="$TMP_ROOT/publisher-precheck-detail"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS
PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1
W1_PUBLISHER_HARNESS_FAILURE_DETAIL=CASE:scope-filter:LINE:523
SHELL_CHECKS=FAIL
VM_TEST_NOT_STARTED=precheck_failure
LOG
W2_BLOB_BEFORE="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 2.txt')"
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/w1-precheck-detail.out" FAIL
contains "$ROOT/w1-precheck-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
W1_DETAIL_BLOB="$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 1.txt')"
W1_DETAIL_HEAD="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
[[ "$(commit_paths "$ROOT/owner" "$W1_DETAIL_HEAD")" == 'VM Result 1.txt' ]] || fail 'W1 detail commit pathset is not Result 1 only'
[[ "$(blob_oid "$ROOT/owner" "$W1_DETAIL_HEAD" 'VM Result 2.txt')" == "$W2_BLOB_BEFORE" ]] || fail 'W1 detail publication changed Result 2 blob'
contains "$ROOT/owner/VM Result 1.txt" 'PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1'
contains "$ROOT/owner/VM Result 1.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=CASE:scope-filter:LINE:523'
not_contains "$ROOT/owner/VM Result 1.txt" 'PUBLISHER_HARNESS_FAILURE_CASE='
not_contains "$ROOT/owner/VM Result 1.txt" '/tmp/private'
PRECHECK_DETAIL_LINE="$(grep -F 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=' "$ROOT/owner/VM Result 1.txt" | tail -n 1)"
[[ "${#PRECHECK_DETAIL_LINE}" -le 140 ]] || fail 'published detail exceeded size bound'
run_publisher "$ROOT/owner" W2 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/w2-precheck-detail.out" FAIL
contains "$ROOT/w2-precheck-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 2.txt" 'PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1'
not_contains "$ROOT/owner/VM Result 2.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL'
not_contains "$ROOT/owner/VM Result 2.txt" 'PUBLISHER_HARNESS_FAILURE_CASE='
not_contains "$ROOT/owner/VM Result 2.txt" 'CASE:scope-filter:LINE:523'
[[ "$(blob_oid "$ROOT/owner" origin/vm-results 'VM Result 1.txt')" == "$W1_DETAIL_BLOB" ]] || fail 'W2 detail publication changed Result 1 blob'
W2_DETAIL_HEAD="$("$REAL_GIT" -C "$ROOT/owner" rev-parse origin/vm-results)"
[[ "$(commit_paths "$ROOT/owner" "$W2_DETAIL_HEAD")" == 'VM Result 2.txt' ]] || fail 'W2 detail commit pathset is not Result 2 only'

# 10b. Missing or unsafe detail must be explicit NOT_AVAILABLE.
new_fixture publisher-precheck-unavailable new
ROOT="$TMP_ROOT/publisher-precheck-unavailable"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1
SHELL_CHECKS=FAIL
VM_TEST_NOT_STARTED=precheck_failure
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/no-detail.out" FAIL
contains "$ROOT/no-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=NOT_AVAILABLE'

new_fixture publisher-precheck-unsafe new
ROOT="$TMP_ROOT/publisher-precheck-unsafe"
MAIN_SHA="$(cat "$ROOT/main.sha")"
cat > "$ROOT/vm_test.log" <<LOG
PUBLISHER_PRECHECK_STAGE_PUBLISHER_HARNESS=FAIL:exit_code:1
W1_PUBLISHER_HARNESS_FAILURE_DETAIL=CASE:bad;TOKEN=sample-secret;PATH=/tmp/private/key.txt
SHELL_CHECKS=FAIL
VM_TEST_NOT_STARTED=precheck_failure
LOG
run_publisher "$ROOT/owner" W1 "$ROOT/vm_test.log" 126 "$MAIN_SHA" "$ROOT/local" "$ROOT/unsafe-detail.out" FAIL
contains "$ROOT/unsafe-detail.out" 'RESULTS_PUBLISH=PASS'
fetch_reports "$ROOT/owner"
contains "$ROOT/owner/VM Result 1.txt" 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=NOT_AVAILABLE'
not_contains "$ROOT/owner/VM Result 1.txt" 'sample-secret'
not_contains "$ROOT/owner/VM Result 1.txt" '/tmp/private'
UNSAFE_DETAIL_LINE="$(grep -F 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=' "$ROOT/owner/VM Result 1.txt" | tail -n 1)"
[[ "${#UNSAFE_DETAIL_LINE}" -le 140 ]] || fail 'NOT_AVAILABLE field exceeded size bound'

# 11. Independent status capture does not propagate into the interactive shell.
set +e
bash -c '
  if false; then RESULTS_PUBLISH_W1_EXIT=0; else RESULTS_PUBLISH_W1_EXIT=$?; fi
  if false; then RESULTS_PUBLISH_W2_EXIT=0; else RESULTS_PUBLISH_W2_EXIT=$?; fi
  printf "W1=%s W2=%s\\n" "$RESULTS_PUBLISH_W1_EXIT" "$RESULTS_PUBLISH_W2_EXIT"
' > "$TMP_ROOT/status.out" 2>&1
CALLER_EXIT=$?
set -e
[[ "$CALLER_EXIT" -eq 0 ]] || fail 'worker publication status capture propagated failure'
contains "$TMP_ROOT/status.out" 'W1=1 W2=1'

printf 'PASS: worker-isolated vm-results publisher regression harness (worker-scoped stage/exit/count metadata, real W2 scoped-runner output ownership inventory, W1/W2 one-path commits, baseline PASS/FAIL/NOT_AVAILABLE, no-main and RUN_NOT_STARTED, stale SHA, push retention, concurrency and tmux-safe status capture)\n'
