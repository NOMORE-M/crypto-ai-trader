#!/usr/bin/env bash
# Worker-isolated, append-only VMware result publisher.
set -uo pipefail

usage() {
  cat <<'USAGE'
Usage: publish_vm_results.sh --worker W1|W2 --log FILE --test-exit N --main-sha SHA --command TEXT [--precheck-status PASS|FAIL|NOT_RUN]
Publishes only VM Result 1.txt (W1) or VM Result 2.txt (W2).
USAGE
}
WORKER="" LOG_FILE="" TEST_EXIT="" MAIN_SHA="" VM_COMMAND="" PRECHECK_STATUS="NOT_RUN"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --worker) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; WORKER="$2"; shift 2 ;;
    --log) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; LOG_FILE="$2"; shift 2 ;;
    --test-exit) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; TEST_EXIT="$2"; shift 2 ;;
    --main-sha) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; MAIN_SHA="$2"; shift 2 ;;
    --command) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; VM_COMMAND="$2"; shift 2 ;;
    --precheck-status) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; PRECHECK_STATUS="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\nRESULTS_PUBLISH_DETAIL=unknown_argument:%s\n' "$1"; exit 2 ;;
  esac
done
[[ "$WORKER" == W1 || "$WORKER" == W2 ]] || { usage >&2; exit 2; }
[[ -n "$LOG_FILE" && -n "$TEST_EXIT" && -n "$MAIN_SHA" && -n "$VM_COMMAND" ]] || { usage >&2; exit 2; }
[[ "$TEST_EXIT" =~ ^[0-9]+$ ]] || { echo 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'; echo 'RESULTS_PUBLISH_DETAIL=invalid_invocation_exit_status'; exit 2; }
[[ "$MAIN_SHA" =~ ^[0-9a-fA-F]{40}$ ]] || { echo 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'; echo 'RESULTS_PUBLISH_DETAIL=invalid_invocation_main_sha'; exit 2; }
[[ "$PRECHECK_STATUS" == PASS || "$PRECHECK_STATUS" == FAIL || "$PRECHECK_STATUS" == NOT_RUN ]] || { echo 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'; echo 'RESULTS_PUBLISH_DETAIL=invalid_precheck_status'; exit 2; }
[[ -f "$LOG_FILE" ]] || { echo 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'; echo "RESULTS_PUBLISH_DETAIL=missing_log:$LOG_FILE"; exit 2; }

if [[ "$WORKER" == W1 ]]; then
  PREFIX="w1/" REPORT="VM Result 1.txt" COUNTERPART="VM Result 2.txt"
else
  PREFIX="w2/" REPORT="VM Result 2.txt" COUNTERPART="VM Result 1.txt"
fi
LEGACY1="VM Results W1.txt" LEGACY2="VM Results W2.txt"
NEW_TREE="$(printf '%s\n' 'VM Result 1.txt' 'VM Result 2.txt')"
OLD_TREE="$(printf '%s\n' "$LEGACY1" "$LEGACY2" | LC_ALL=C sort)"
ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"
[[ -n "$ROOT" ]] || { echo 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'; echo 'RESULTS_PUBLISH_DETAIL=not_inside_git_repository'; exit 2; }

STAMP="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
RUN_ID="$(date -u '+%Y%m%dT%H%M%SZ')-$$"
LOCAL_BASE="${VM_RESULTS_LOCAL_BASE:-${TMPDIR:-/tmp}/crypto-ai-trader-vm-results}"
LOCAL_DIR="$LOCAL_BASE/$RUN_ID"
mkdir -p "$LOCAL_DIR" || { echo 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'; echo 'RESULTS_PUBLISH_DETAIL=local_directory_failed'; exit 1; }
cp -- "$LOG_FILE" "$LOCAL_DIR/vm_test.log" 2>/dev/null || true
SAFE_COMMAND='bash scripts/vm_test.sh --no-merge main [worker-isolated-branch]'
if [[ "$VM_COMMAND" =~ (TOKEN|PASSWORD|SECRET|API[_ -]?KEY|PRIVATE[_ -]?KEY)[[:space:]]*[:=] ]]; then
  SAFE_COMMAND='[omitted: credential-like command]'
fi

declare -a BRANCHES=()
declare -A SEEN=() EXPECTED=() ACTUAL=() STAGES=() STAGE_STATUS=() FAILCOUNT=() STATUS=() FINALSHA=() EXITCODE=()
declare -A STAGEOUT=() DIAG=() DIAGCOUNT=() PYFAIL=() PYCOUNT=() PYFAIL_SET=() FULLPYTEST_RUN=()
declare -A RUN_COMMAND=() RUN_EXIT=() RUN_COLLECTED=() RUN_COLLECTED_EXPLICIT=() RUN_SUMMARY_SEEN=() RUN_PASSED=() RUN_FAILED=() RUN_SKIPPED=() RUN_ERRORS=() WORKER_EVIDENCE=()
declare -A W2_MYPY_DIAG_COUNTS=() W2_MYPY_DIAG_PATH_COUNTS=() MYPY_W1_SIGNATURE_SET=()
declare -a W2_MYPY_DIAG_PATH_KEYS=() RUN_KEYS=()
CURRENT="" ACTIVE=""
PRECHECK=""
safe_line() {
  local v="$1"
  v="${v//$'\r'/}"
  if [[ "$v" =~ (TOKEN|PASSWORD|SECRET|API[_ -]?KEY|PRIVATE[_ -]?KEY)[[:space:]]*[:=] ]]; then
    v='[redacted credential-like diagnostic omitted]'
  fi
  printf '%s' "${v:0:500}"
}


# Explicit worker ownership allowlist for diagnostic paths. The onset
# observability implementation is identical on both active branches and is
# deliberately classified SHARED, then omitted from both worker summaries.
diagnostic_path_owner() {
  case "$1" in
    src/crypto_trader/q_t_onset_observability.py)
      printf 'SHARED'
      ;;
    src/crypto_trader/early_warning_threshold.py|tests/test_early_warning_threshold.py|scripts/*|src/crypto_trader/trading_execution.py|tests/test_trading_execution.py|src/crypto_trader/exchanges/*|tests/test_binance_spot_adapter.py|tests/test_exchange_*.py|tests/test_spot_accumulation.py|tests/test_cleanup_branches.py)
      printf 'W1'
      ;;
    src/crypto_trader/q_t_alert_family.py|tests/test_q_t_alert_family.py|tests/test_q_t_onset_observability.py|src/crypto_trader/q_t_probability_calibration.py|tests/test_q_t_probability_calibration.py|src/crypto_trader/q_t_scaling.py|tests/test_q_t_scaling.py|src/crypto_trader/surge_evaluation.py|tests/test_surge_evaluation.py)
      printf 'W2'
      ;;
    *)
      printf 'UNKNOWN'
      ;;
  esac
}

diagnostic_path_from_line() {
  local value="$1"
  if [[ "$value" =~ ^([^:[:space:]]+\.py):[0-9]+(:[0-9]+)?:[[:space:]]error: ]]; then
    printf '%s' "${BASH_REMATCH[1]}"
  elif [[ "$value" =~ (src|tests|scripts)/[A-Za-z0-9_./-]+ ]]; then
    value="${BASH_REMATCH[0]}"
    printf '%s' "${value%%:*}"
  fi
}

worker_owns_diagnostic_line() {
  local candidate_path="$1"
  [[ -n "$candidate_path" ]] || return 1
  [[ "$(diagnostic_path_owner "$candidate_path")" == "$WORKER" ]]
}
while IFS= read -r line || [[ -n "$line" ]]; do
  if [[ "$line" =~ ^=====[[:space:]](.+)[[:space:]]=====$ ]]; then
    CURRENT="${BASH_REMATCH[1]}" ACTIVE=""
    case "$CURRENT" in Summary|Branch\ cleanup|Branch\ cleanup\ summary) CURRENT=""; continue ;; esac
    if [[ -z "${SEEN[$CURRENT]:-}" ]]; then
      BRANCHES+=("$CURRENT"); SEEN["$CURRENT"]=1; DIAGCOUNT["$CURRENT"]=0; PYCOUNT["$CURRENT"]=0
    fi
    continue
  fi
  if [[ "$line" =~ ^FAIL:[[:space:]]+branch[[:space:]]+([^[:space:]]+)[[:space:]]+at[[:space:]]+[^[:space:]]+[[:space:]]+\(exit[[:space:]]+([0-9]+)\) ]]; then
    EXITCODE["${BASH_REMATCH[1]}"]="${BASH_REMATCH[2]}"
  fi
  if [[ "$line" =~ ^(PASS|FAIL):[[:space:]]+([^[:space:]]+)[[:space:]]+at[[:space:]]+([0-9a-fA-F]{7,40}|not-tested)([[:space:]]+\(exit[[:space:]]+([0-9]+)\))?$ ]]; then
    STATUS["${BASH_REMATCH[2]}"]="${BASH_REMATCH[1]}"
    FINALSHA["${BASH_REMATCH[2]}"]="${BASH_REMATCH[3]}"
    [[ -z "${BASH_REMATCH[5]:-}" ]] || EXITCODE["${BASH_REMATCH[2]}"]="${BASH_REMATCH[5]}"
    continue
  fi
  if [[ "$line" =~ ^PUBLISHER_PRECHECK_STAGE_[A-Z0-9_]+=(PASS|FAIL|SKIP)(:[^[:cntrl:]]*)?$ ]]; then
    PRECHECK+="$line"$'\n'; continue
  fi
  [[ -n "$CURRENT" ]] || continue
  if [[ "$line" =~ ^EXPECTED=([0-9a-fA-F]{40})$ ]]; then EXPECTED["$CURRENT"]="${BASH_REMATCH[1]}"; continue; fi
  if [[ "$line" =~ ^ACTUAL=([0-9a-fA-F]{40})$ ]]; then ACTUAL["$CURRENT"]="${BASH_REMATCH[1]}"; continue; fi
  if [[ "$line" =~ ^ALL_STAGES=(PASS|FAIL)$ ]]; then STAGES["$CURRENT"]="${BASH_REMATCH[1]}"; continue; fi
  if [[ "$line" =~ ^STAGE_FAILURE_COUNT=([0-9]+)$ ]]; then FAILCOUNT["$CURRENT"]="${BASH_REMATCH[1]}"; continue; fi
  if [[ "$line" =~ ^RUN_STAGE=([A-Z0-9_]+)[[:space:]]COMMAND=(.*)$ ]]; then
    ACTIVE="${BASH_REMATCH[1]}"
    run_key="$CURRENT::$ACTIVE"
    if [[ -z "${RUN_COMMAND[$run_key]+present}" ]]; then RUN_KEYS+=("$run_key"); fi
    RUN_COMMAND["$run_key"]="${BASH_REMATCH[2]}"
    if [[ "$ACTIVE" == "FULL_PYTEST" ]]; then FULLPYTEST_RUN["$CURRENT"]=1; fi
    continue
  fi
  if [[ "$line" =~ ^RUN_STAGE_EXIT=([A-Z0-9_]+)[[:space:]]EXIT_CODE=([0-9]+)$ ]]; then
    RUN_EXIT["$CURRENT::${BASH_REMATCH[1]}"]="${BASH_REMATCH[2]}"
    continue
  fi
  if [[ "$line" =~ ^(STAGE_[A-Z0-9_]+)=(PASS|FAIL|SKIP)$ ]]; then
    stage_name="${BASH_REMATCH[1]#STAGE_}"
    stage_status="${BASH_REMATCH[2]}"
    case "$stage_name" in
      W1_*|W2_*) [[ "$stage_name" == "$WORKER"_* ]] || { ACTIVE=""; continue; } ;;
    esac
    STAGE_STATUS["$CURRENT::$stage_name"]="$stage_status"
    STAGEOUT["$CURRENT"]+="$line"
  fi
  if [[ "$line" =~ ^(STAGE_[A-Z0-9_]+_DETAIL)=([^[:cntrl:]]*)$ ]]; then
    detail_stage="${BASH_REMATCH[1]#STAGE_}"
    detail_value="${BASH_REMATCH[2]}"
    case "$detail_stage" in
      W1_*|W2_*) [[ "$detail_stage" == "$WORKER"_* ]] || continue ;;
    esac
    detail_stage="${detail_stage%_DETAIL}"
    if [[ "$detail_value" =~ ^exit_code:([0-9]+)$ ]]; then
      run_key="$CURRENT::$detail_stage"
      if [[ -z "${RUN_COMMAND[$run_key]+present}" ]]; then RUN_KEYS+=("$run_key"); RUN_COMMAND["$run_key"]="not_recorded"; fi
      [[ -n "${RUN_EXIT[$run_key]:-}" ]] || RUN_EXIT["$run_key"]="${BASH_REMATCH[1]}"
    fi
    STAGEOUT["$CURRENT"]+="$line"$'\n'; continue
  fi
  if [[ "$line" =~ ^(W1|W2)_[A-Z0-9_]+=[^[:cntrl:]]*$ ]]; then
    [[ "${BASH_REMATCH[1]}" == "$WORKER" ]] && WORKER_EVIDENCE["$CURRENT"]+="$(safe_line "$line")"$'\n'
    continue
  fi
  if [[ "$line" =~ ^FULL_PYTEST_WORKER_BASELINE_[A-Z0-9_]+=[^[:cntrl:]]*$ ]]; then
    WORKER_EVIDENCE["$CURRENT"]+="RUNNER_REPORTED_$line"$'\n'
    continue
  fi
  if [[ -n "$ACTIVE" ]]; then
    run_key="$CURRENT::$ACTIVE"
    if [[ "$line" =~ collected[[:space:]]([0-9]+)[[:space:]]items? ]]; then
      RUN_COLLECTED["$run_key"]="${BASH_REMATCH[1]}"
      RUN_COLLECTED_EXPLICIT["$run_key"]=1
    fi
    summary_seen=0
    if [[ "$line" =~ ([0-9]+)[[:space:]]+passed ]]; then RUN_PASSED["$run_key"]="${BASH_REMATCH[1]}"; summary_seen=1; fi
    if [[ "$line" =~ ([0-9]+)[[:space:]]+failed ]]; then RUN_FAILED["$run_key"]="${BASH_REMATCH[1]}"; summary_seen=1; fi
    if [[ "$line" =~ ([0-9]+)[[:space:]]+skipped ]]; then RUN_SKIPPED["$run_key"]="${BASH_REMATCH[1]}"; summary_seen=1; fi
    if [[ "$line" =~ ([0-9]+)[[:space:]]+errors? ]]; then RUN_ERRORS["$run_key"]="${BASH_REMATCH[1]}"; summary_seen=1; fi
    if [[ "$summary_seen" -eq 1 ]]; then
      RUN_SUMMARY_SEEN["$run_key"]=1
      summary_total=$((
        ${RUN_PASSED[$run_key]:-0} + ${RUN_FAILED[$run_key]:-0} +
        ${RUN_SKIPPED[$run_key]:-0} + ${RUN_ERRORS[$run_key]:-0}
      ))
      if [[ -z "${RUN_COLLECTED[$run_key]:-}" ]]; then RUN_COLLECTED["$run_key"]="$summary_total"; fi
    fi
    diagnostic_path="$(diagnostic_path_from_line "$line")"
    # During a W1 publication, collect exact W1-owned global mypy signatures
    # from both main and the selected W1 branch. Only aggregate counts leave
    # this parser; neither main diagnostics nor other-lane diagnostics are
    # written into Result 1.
    if [[ "$WORKER" == "W1" && "$ACTIVE" == "MYPY" &&
          "$line" =~ ^[^[:space:]:]+\.py:[0-9]+(:[0-9]+)?:[[:space:]]error: ]]; then
      if [[ -n "$diagnostic_path" && "$(diagnostic_path_owner "$diagnostic_path")" == "W1" ]]; then
        MYPY_W1_SIGNATURE_SET["$CURRENT::$line"]=1
      fi
    fi
    # Record ownership metadata only in Result 2 and only for the exact W2_SCOPED_MYPY command.
    # Shared diagnostics are represented by counts/path inventory, never by their message text.
    # Unexpected W1-owned lines are counted without exposing their paths or details.
    if [[ "$WORKER" == "W2" && "$ACTIVE" == "W2_SCOPED_MYPY" &&
          "$line" =~ ^[^[:space:]:]+\.py:[0-9]+(:[0-9]+)?:[[:space:]]error: ]]; then
      diagnostic_owner="UNKNOWN"
      if [[ -n "$diagnostic_path" ]]; then
        diagnostic_owner="$(diagnostic_path_owner "$diagnostic_path")"
      else
        diagnostic_path="UNRESOLVED_PATH"
      fi
      case "$diagnostic_owner" in
        W1) diagnostic_bucket="OTHER_WORKER" ;;
        W2|SHARED|UNKNOWN) diagnostic_bucket="$diagnostic_owner" ;;
        *) diagnostic_bucket="UNKNOWN" ;;
      esac
      owner_key="$CURRENT::W2_SCOPED_MYPY::$diagnostic_bucket"
      W2_MYPY_DIAG_COUNTS["$owner_key"]=$(( ${W2_MYPY_DIAG_COUNTS[$owner_key]:-0} + 1 ))
      total_key="$CURRENT::W2_SCOPED_MYPY::TOTAL"
      W2_MYPY_DIAG_COUNTS["$total_key"]=$(( ${W2_MYPY_DIAG_COUNTS[$total_key]:-0} + 1 ))
      if [[ "$diagnostic_bucket" != "OTHER_WORKER" ]]; then
        path_key="$CURRENT::W2_SCOPED_MYPY::$diagnostic_bucket::$diagnostic_path"
        if [[ -z "${W2_MYPY_DIAG_PATH_COUNTS[$path_key]+present}" ]]; then
          W2_MYPY_DIAG_PATH_KEYS+=("$path_key")
        fi
        W2_MYPY_DIAG_PATH_COUNTS["$path_key"]=$(( ${W2_MYPY_DIAG_PATH_COUNTS[$path_key]:-0} + 1 ))
      fi
    fi
    if worker_owns_diagnostic_line "$diagnostic_path"; then
      n="${DIAGCOUNT[$CURRENT]:-0}"
      if [[ "$n" -lt 180 ]]; then DIAG["$CURRENT"]+="$(safe_line "$line")"$'\n'; DIAGCOUNT["$CURRENT"]=$((n+1)); fi
    fi
  fi
done < "$LOG_FILE"

# Extract full-pytest failure names within branch-local sections only.
CURRENT="" ACTIVE=""
while IFS= read -r line || [[ -n "$line" ]]; do
  if [[ "$line" =~ ^=====[[:space:]](.+)[[:space:]]=====$ ]]; then
    CURRENT="${BASH_REMATCH[1]}" ACTIVE=""
    case "$CURRENT" in Summary|Branch\ cleanup|Branch\ cleanup\ summary) CURRENT=""; continue ;; esac
    continue
  fi
  [[ -n "$CURRENT" ]] || continue
  if [[ "$line" =~ ^RUN_STAGE=FULL_PYTEST[[:space:]]COMMAND= ]]; then ACTIVE="FULL_PYTEST"; continue; fi
  if [[ "$line" =~ ^RUN_STAGE= ]]; then ACTIVE=""; continue; fi
  if [[ "$ACTIVE" == FULL_PYTEST && "$line" =~ ^(FAILED|ERROR)[[:space:]] ]]; then
    failure_path="$(diagnostic_path_from_line "$line")"
    if worker_owns_diagnostic_line "$failure_path"; then
      failure_name="${line#* }"
      failure_name="${failure_name%% *}"
      if [[ -n "$failure_name" ]]; then
        PYFAIL_SET["$CURRENT::$failure_name"]=1
      fi
      n="${PYCOUNT[$CURRENT]:-0}"
      if [[ "$n" -lt 160 ]]; then PYFAIL["$CURRENT"]+="$(safe_line "$line")"$'\n'; PYCOUNT["$CURRENT"]=$((n+1)); fi
    fi
  fi
done < "$LOG_FILE"

SELECTED="" COUNT=0
for b in "${BRANCHES[@]}"; do
  if [[ "$b" == "$PREFIX"* ]]; then SELECTED="$b"; COUNT=$((COUNT+1)); fi
done
if [[ "$COUNT" -ne 1 ]]; then
  SELECTED="RUN_NOT_STARTED"
  EXPECTED["RUN_NOT_STARTED"]="" ACTUAL["RUN_NOT_STARTED"]=""
  STAGES["RUN_NOT_STARTED"]="FAIL" FAILCOUNT["RUN_NOT_STARTED"]="1"
  STATUS["RUN_NOT_STARTED"]="FAIL" FINALSHA["RUN_NOT_STARTED"]="not-tested"
  EXITCODE["RUN_NOT_STARTED"]="$TEST_EXIT"
  STAGEOUT["RUN_NOT_STARTED"]=$'STAGE_WORKER_BRANCH_SELECTION=FAIL\nSTAGE_WORKER_BRANCH_SELECTION_DETAIL=expected_exactly_one_selected_worker_branch\n'
  if [[ "$COUNT" -eq 0 ]]; then DIAG["RUN_NOT_STARTED"]="No branch section for this worker was found in the retained VM log."$'\n'
  else DIAG["RUN_NOT_STARTED"]="Multiple branch sections for this worker were found; attribution is ambiguous."$'\n'; fi
fi

WORKER_BASELINE_COMPARISON="NOT_AVAILABLE"
WORKER_BASELINE_FAILURE_COUNT="unknown"
WORKER_NEW_FAILURE_COUNT="unknown"
if [[ "$SELECTED" != "RUN_NOT_STARTED" &&
      -n "${SEEN[main]:-}" && -n "${SEEN["$SELECTED"]:-}" &&
      -n "${FULLPYTEST_RUN[main]:-}" && -n "${FULLPYTEST_RUN["$SELECTED"]:-}" &&
      -n "${RUN_EXIT[main::FULL_PYTEST]:-}" &&
      -n "${RUN_EXIT["$SELECTED"::FULL_PYTEST]:-}" &&
      "${EXPECTED[main]:-}" =~ ^[0-9a-fA-F]{40}$ &&
      "${EXPECTED[main]:-}" == "${ACTUAL[main]:-}" &&
      "${ACTUAL[main]:-}" == "$MAIN_SHA" &&
      "${EXPECTED[$SELECTED]:-}" =~ ^[0-9a-fA-F]{40}$ &&
      "${EXPECTED[$SELECTED]:-}" == "${ACTUAL[$SELECTED]:-}" ]]; then
  declare -A MAIN_WORKER_FAILURES=()
  for failure_key in "${!PYFAIL_SET[@]}"; do
    if [[ "$failure_key" == main::* ]]; then
      failure_name="${failure_key#main::}"
      MAIN_WORKER_FAILURES["$failure_name"]=1
    fi
  done
  WORKER_BASELINE_FAILURE_COUNT="${#MAIN_WORKER_FAILURES[@]}"
  WORKER_NEW_FAILURE_COUNT=0
  for failure_key in "${!PYFAIL_SET[@]}"; do
    if [[ "$failure_key" == "$SELECTED"::* ]]; then
      failure_name="${failure_key#"$SELECTED"::}"
      if [[ -z "${MAIN_WORKER_FAILURES[$failure_name]:-}" ]]; then
        WORKER_NEW_FAILURE_COUNT=$((WORKER_NEW_FAILURE_COUNT + 1))
      fi
    fi
  done
  if [[ "$WORKER_NEW_FAILURE_COUNT" -eq 0 ]]; then
    WORKER_BASELINE_COMPARISON="PASS"
  else
    WORKER_BASELINE_COMPARISON="FAIL"
  fi
fi

# Compare the exact W1-owned global mypy diagnostic signatures from this same
# invocation's main and selected-branch runs. A signature is its source
# path, line/optional column, and full error message. Require exact refs,
# completed MYPY stages, and identical commands on both refs.
W1_MYPY_SIGNATURE_COMPARISON="NOT_AVAILABLE"
W1_MYPY_MAIN_SIGNATURE_COUNT="unknown"
W1_MYPY_BRANCH_SIGNATURE_COUNT="unknown"
W1_MYPY_COMMON_SIGNATURE_COUNT="unknown"
W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT="unknown"
W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT="unknown"
if [[ "$WORKER" == "W1" && "$SELECTED" != "RUN_NOT_STARTED" ]]; then
  main_mypy_key="main::MYPY"
  branch_mypy_key="$SELECTED::MYPY"
  if [[ -n "${RUN_COMMAND[$main_mypy_key]:-}" &&
        -n "${RUN_COMMAND[$branch_mypy_key]:-}" &&
        "${RUN_COMMAND[$main_mypy_key]}" == "${RUN_COMMAND[$branch_mypy_key]}" &&
        "${STAGE_STATUS[$main_mypy_key]:-}" =~ ^(PASS|FAIL)$ &&
        "${STAGE_STATUS[$branch_mypy_key]:-}" =~ ^(PASS|FAIL)$ &&
        "${EXPECTED[main]:-}" =~ ^[0-9a-fA-F]{40}$ &&
        "${EXPECTED[main]:-}" == "${ACTUAL[main]:-}" &&
        "${ACTUAL[main]:-}" == "$MAIN_SHA" &&
        "${EXPECTED[$SELECTED]:-}" =~ ^[0-9a-fA-F]{40}$ &&
        "${EXPECTED[$SELECTED]:-}" == "${ACTUAL[$SELECTED]:-}" ]]; then
    declare -A MAIN_W1_MYPY_SIGNATURES=() BRANCH_W1_MYPY_SIGNATURES=()
    for signature_key in "${!MYPY_W1_SIGNATURE_SET[@]}"; do
      if [[ "$signature_key" == "main::"* ]]; then
        signature="${signature_key#main::}"
        MAIN_W1_MYPY_SIGNATURES["$signature"]=1
      elif [[ "$signature_key" == "$SELECTED::"* ]]; then
        signature="${signature_key#"$SELECTED"::}"
        BRANCH_W1_MYPY_SIGNATURES["$signature"]=1
      fi
    done
    W1_MYPY_MAIN_SIGNATURE_COUNT="${#MAIN_W1_MYPY_SIGNATURES[@]}"
    W1_MYPY_BRANCH_SIGNATURE_COUNT="${#BRANCH_W1_MYPY_SIGNATURES[@]}"
    W1_MYPY_COMMON_SIGNATURE_COUNT=0
    for signature in "${!MAIN_W1_MYPY_SIGNATURES[@]}"; do
      if [[ -n "${BRANCH_W1_MYPY_SIGNATURES[$signature]:-}" ]]; then
        W1_MYPY_COMMON_SIGNATURE_COUNT=$((W1_MYPY_COMMON_SIGNATURE_COUNT + 1))
      fi
    done
    W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=$((W1_MYPY_MAIN_SIGNATURE_COUNT - W1_MYPY_COMMON_SIGNATURE_COUNT))
    W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=$((W1_MYPY_BRANCH_SIGNATURE_COUNT - W1_MYPY_COMMON_SIGNATURE_COUNT))
    if [[ "$W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT" -eq 0 && "$W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT" -eq 0 ]]; then
      W1_MYPY_SIGNATURE_COMPARISON="PASS"
    else
      W1_MYPY_SIGNATURE_COMPARISON="FAIL"
    fi
  fi
fi

RECORD="$LOCAL_DIR/new-worker-record.txt"
{
  printf '============================================================\n'
  printf 'RUN_ID=%s\nUTC_TIMESTAMP=%s\nREPORT_WORKER=%s\n' "$RUN_ID" "$STAMP" "$WORKER"
  printf 'VM_COMMAND=%s\nINVOCATION_MAIN_SHA=%s\nVM_INVOCATION_EXIT_STATUS=%s\nPRECHECK_STATUS=%s\n' "$SAFE_COMMAND" "$MAIN_SHA" "$TEST_EXIT" "$PRECHECK_STATUS"
  printf 'DIAGNOSTIC_FILTER_POLICY=explicit_worker_owned_path_allowlist\n'
  printf 'DIAGNOSTIC_OWNERSHIP_W1=early_warning_threshold,actionability_scorecard,trading_execution,Binance_Spot\n'
  printf 'DIAGNOSTIC_OWNERSHIP_W2=qt_alert_family,qt_onset_tests,qt_probability_calibration,qt_scaling,surge_evaluation\n'
  printf 'DIAGNOSTIC_SHARED_PATH_POLICY=omit_from_both_worker_summaries:src/crypto_trader/q_t_onset_observability.py\n'
  printf 'DIAGNOSTIC_UNKNOWN_PATH_POLICY=omit_from_worker_summaries; full_log_retained_locally\n'
  printf 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=%s\n' "$WORKER_BASELINE_COMPARISON"
  printf 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=%s\n' "$WORKER_BASELINE_FAILURE_COUNT"
  printf 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=%s\n' "$WORKER_NEW_FAILURE_COUNT"
  if [[ "$WORKER_BASELINE_COMPARISON" == "NOT_AVAILABLE" ]]; then
    WORKER_BASELINE_CAPTURE_STATUS="NOT_AVAILABLE"
  else
    WORKER_BASELINE_CAPTURE_STATUS="PASS"
  fi
  if [[ "$WORKER" == "W1" ]]; then
    printf 'W1_BASELINE_CAPTURE_STATUS=%s\n' "$WORKER_BASELINE_CAPTURE_STATUS"
    printf 'W1_BASELINE_FAILURE_COUNT=%s\n' "$WORKER_BASELINE_FAILURE_COUNT"
    printf 'W1_BASELINE_NEW_FAILURE_COUNT=%s\n' "$WORKER_NEW_FAILURE_COUNT"
  else
    printf 'W2_BASELINE_CAPTURE_STATUS=%s\n' "$WORKER_BASELINE_CAPTURE_STATUS"
    printf 'W2_BASELINE_FAILURE_COUNT=%s\n' "$WORKER_BASELINE_FAILURE_COUNT"
    printf 'W2_BASELINE_NEW_FAILURE_COUNT=%s\n' "$WORKER_NEW_FAILURE_COUNT"
  fi
  printf '%s' "$PRECHECK"
  printf 'BRANCH=%s\nEXPECTED_SHA=%s\nACTUAL_SHA=%s\n' "$SELECTED" "${EXPECTED[$SELECTED]:-not-reported}" "${ACTUAL[$SELECTED]:-not-reported}"
  result="${STATUS[$SELECTED]:-FAIL}" final_sha="${FINALSHA[$SELECTED]:-not-tested}" stages="${STAGES[$SELECTED]:-NOT_REPORTED}"
  if [[ "$result" == PASS && ( "$stages" != PASS || ! "${EXPECTED[$SELECTED]:-}" =~ ^[0-9a-fA-F]{40}$ || "${EXPECTED[$SELECTED]:-}" != "${ACTUAL[$SELECTED]:-}" || "$final_sha" != "${ACTUAL[$SELECTED]:-}" ) ]]; then
    result="FAIL"; printf 'PUBLISHER_GUARD=PASS_SUMMARY_DOWNGRADED_DUE_TO_MISSING_OR_MISMATCHED_STAGE_REF\n'
  fi
  printf 'FINAL_BRANCH_RESULT=%s\nBRANCH_RUNNER_EXIT_STATUS=%s\nALL_STAGES=%s\nSTAGE_FAILURE_COUNT=%s\n' "$result" "${EXITCODE[$SELECTED]:-unknown}" "$stages" "${FAILCOUNT[$SELECTED]:-unknown}"
  printf '%s' "${STAGEOUT[$SELECTED]:-STAGE_RECORD=UNAVAILABLE$'\n'}"
  printf 'WORKER_SCOPED_EVIDENCE_BEGIN\n'
  printf '%s' "${WORKER_EVIDENCE[$SELECTED]:-}"
  printf 'WORKER_SCOPED_EVIDENCE_END\n'
  printf 'STAGE_EXECUTION_EVIDENCE_BEGIN\n'
  for run_key in "${RUN_KEYS[@]}"; do
    [[ "$run_key" == "$SELECTED::"* ]] || continue
    run_stage_name="${run_key#"$SELECTED"::}"
    run_command="$(safe_line "${RUN_COMMAND[$run_key]}")"
    printf 'RUN_STAGE_COMMAND_%s=%s\n' "$run_stage_name" "$run_command"
    printf 'RUN_STAGE_EXIT_CODE_%s=%s\n' "$run_stage_name" "${RUN_EXIT[$run_key]:-unknown}"
    count_collected="${RUN_COLLECTED[$run_key]:-unknown}"
    count_passed="${RUN_PASSED[$run_key]:-unknown}"
    count_failed="${RUN_FAILED[$run_key]:-unknown}"
    count_skipped="${RUN_SKIPPED[$run_key]:-unknown}"
    count_errors="${RUN_ERRORS[$run_key]:-unknown}"
    # Only infer absent zero-count categories when pytest explicitly reported
    # the collected total and its observed result categories account for all
    # collected tests. A summary like "1 failed" without an explicit total
    # remains unknown for the absent pass count.
    if [[ -n "${RUN_COLLECTED_EXPLICIT[$run_key]:-}" &&
          -n "${RUN_SUMMARY_SEEN[$run_key]:-}" &&
          "$count_collected" =~ ^[0-9]+$ ]]; then
      known_total=0
      for category_count in "$count_passed" "$count_failed" "$count_skipped" "$count_errors"; do
        if [[ "$category_count" =~ ^[0-9]+$ ]]; then
          known_total=$((known_total + category_count))
        fi
      done
      if [[ "$known_total" -eq "$count_collected" ]]; then
        [[ "$count_passed" != unknown ]] || count_passed=0
        [[ "$count_failed" != unknown ]] || count_failed=0
        [[ "$count_skipped" != unknown ]] || count_skipped=0
        [[ "$count_errors" != unknown ]] || count_errors=0
      fi
    fi
    if [[ "$count_collected" != unknown || "$count_passed" != unknown || "$count_failed" != unknown || "$count_skipped" != unknown || "$count_errors" != unknown ]]; then
      printf 'RUN_STAGE_COUNTS_%s COLLECTED=%s PASSED=%s FAILED=%s SKIPPED=%s ERRORS=%s\n' \
        "$run_stage_name" "$count_collected" "$count_passed" \
        "$count_failed" "$count_skipped" "$count_errors"
    fi
    if [[ "$WORKER" == "W2" ]]; then
      case "$run_stage_name" in
        W2_FOCUSED_ALERT_FAMILY) module_key="ALERT_FAMILY" ;;
        W2_FOCUSED_ONSET_OBSERVABILITY) module_key="ONSET_OBSERVABILITY" ;;
        W2_FOCUSED_PROBABILITY_CALIBRATION) module_key="PROBABILITY_CALIBRATION" ;;
        W2_FOCUSED_SURGE_EVALUATION) module_key="SURGE_EVALUATION" ;;
        *) module_key="" ;;
      esac
      if [[ -n "$module_key" ]]; then
        printf 'W2_MODULE_%s_COLLECTED=%s\n' "$module_key" "$count_collected"
        printf 'W2_MODULE_%s_PASSED=%s\n' "$module_key" "$count_passed"
        printf 'W2_MODULE_%s_FAILED=%s\n' "$module_key" "$count_failed"
      fi
    fi
  done
  printf 'STAGE_EXECUTION_EVIDENCE_END\n'
  if [[ "$WORKER" == "W1" ]]; then
    printf "W1_MYPY_SIGNATURE_POLICY=exact_path_line_column_error_message\\n"
    printf "W1_MYPY_SIGNATURE_COMPARISON=%s\\n" "$W1_MYPY_SIGNATURE_COMPARISON"
    printf "W1_MYPY_MAIN_SIGNATURE_COUNT=%s\\n" "$W1_MYPY_MAIN_SIGNATURE_COUNT"
    printf "W1_MYPY_BRANCH_SIGNATURE_COUNT=%s\\n" "$W1_MYPY_BRANCH_SIGNATURE_COUNT"
    printf "W1_MYPY_COMMON_SIGNATURE_COUNT=%s\\n" "$W1_MYPY_COMMON_SIGNATURE_COUNT"
    printf "W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=%s\\n" "$W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT"
    printf "W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=%s\\n" "$W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT"
  fi
  if [[ "$WORKER" == "W2" ]]; then
    w2_mypy_key="$SELECTED::W2_SCOPED_MYPY"
    w2_total_count_key="$SELECTED::W2_SCOPED_MYPY::TOTAL"
    w2_owned_count_key="$SELECTED::W2_SCOPED_MYPY::W2"
    w2_shared_count_key="$SELECTED::W2_SCOPED_MYPY::SHARED"
    w2_unknown_count_key="$SELECTED::W2_SCOPED_MYPY::UNKNOWN"
    w2_other_count_key="$SELECTED::W2_SCOPED_MYPY::OTHER_WORKER"
    if [[ -n "${RUN_COMMAND[$w2_mypy_key]+present}" && -n "${RUN_EXIT[$w2_mypy_key]:-}" ]]; then
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_INVENTORY_STATUS=CAPTURED\n"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_TOTAL_COUNT=%s\n" "${W2_MYPY_DIAG_COUNTS[$w2_total_count_key]:-0}"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_W2_OWNED_COUNT=%s\n" "${W2_MYPY_DIAG_COUNTS[$w2_owned_count_key]:-0}"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_SHARED_COUNT=%s\n" "${W2_MYPY_DIAG_COUNTS[$w2_shared_count_key]:-0}"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_UNKNOWN_COUNT=%s\n" "${W2_MYPY_DIAG_COUNTS[$w2_unknown_count_key]:-0}"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_OTHER_WORKER_COUNT=%s\n" "${W2_MYPY_DIAG_COUNTS[$w2_other_count_key]:-0}"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_PATHS_BEGIN\n"
      for path_key in "${W2_MYPY_DIAG_PATH_KEYS[@]}"; do
        [[ "$path_key" == "$SELECTED::W2_SCOPED_MYPY::"* ]] || continue
        path_owner_and_value="${path_key#"$SELECTED::W2_SCOPED_MYPY::"}"
        path_owner="${path_owner_and_value%%::*}"
        path_value="${path_owner_and_value#*::}"
        printf "W2_SCOPED_MYPY_DIAGNOSTIC_PATH=%s OWNER=%s COUNT=%s\n" "$path_value" "$path_owner" "${W2_MYPY_DIAG_PATH_COUNTS[$path_key]}"
      done
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_PATHS_END\n"
    else
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_INVENTORY_STATUS=NOT_AVAILABLE\n"
    fi
  fi
  if [[ -n "${DIAG[$SELECTED]:-}" ]]; then printf 'DIAGNOSTICS_BEGIN\n%sDIAGNOSTICS_END\n' "${DIAG[$SELECTED]}"; else printf 'DIAGNOSTICS=none_selected_from_log\n'; fi
  if [[ -n "${PYFAIL[$SELECTED]:-}" ]]; then printf 'PYTEST_FAILURE_SUMMARY_BEGIN\n%sPYTEST_FAILURE_SUMMARY_END\n' "${PYFAIL[$SELECTED]}"; else printf 'PYTEST_FAILURE_SUMMARY=none_selected_from_log\n'; fi
  printf '============================================================\n\n'
} > "$RECORD"
cp -- "$RECORD" "$LOCAL_DIR/$REPORT"
printf 'LOCAL_REPORT_DIR=%s\nLOCAL_REPORT_FILE=%s/%s\nLOCAL_VM_LOG=%s/vm_test.log\n' "$LOCAL_DIR" "$LOCAL_DIR" "$REPORT" "$LOCAL_DIR"

if ! git -C "$ROOT" remote get-url origin >/dev/null 2>&1; then
  echo 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'; echo 'RESULTS_PUBLISH_DETAIL=origin_remote_unavailable'; exit 1
fi
MAX="${VM_RESULTS_MAX_PUSH_ATTEMPTS:-3}"; [[ "$MAX" =~ ^[1-5]$ ]] || MAX=3
ATTEMPT=1 RESULT="FAIL_LOCAL_REPORT_RETAINED" DETAIL="push_not_attempted" COMMIT_SHA=""
while [[ "$ATTEMPT" -le "$MAX" ]]; do
  git -C "$ROOT" fetch --no-tags origin +refs/heads/vm-results:refs/remotes/origin/vm-results >/dev/null 2>&1 || { DETAIL="fetch_failed"; break; }
  REMOTE="$(git -C "$ROOT" rev-parse --verify refs/remotes/origin/vm-results 2>/dev/null)"
  [[ -n "$REMOTE" ]] || { DETAIL="vm_results_ref_missing"; break; }
  WT="$(mktemp -d "${TMPDIR:-/tmp}/vm-results-publish.XXXXXX")"; rmdir "$WT" 2>/dev/null || true
  git -C "$ROOT" worktree add --detach "$WT" "$REMOTE" >/dev/null 2>&1 || { DETAIL="worktree_add_failed"; break; }
  TREE="$(git -C "$WT" ls-tree -r --name-only HEAD | LC_ALL=C sort)"
  MIGRATE=0
  if [[ "$TREE" == "$OLD_TREE" ]]; then MIGRATE=1
  elif [[ "$TREE" != "$NEW_TREE" ]]; then
    DETAIL="unexpected_report_tree"
    git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true
    break
  fi

  if [[ "$MIGRATE" -eq 1 ]]; then
    cp -- "$WT/$LEGACY1" "$LOCAL_DIR/legacy-w1.txt"; cp -- "$WT/$LEGACY2" "$LOCAL_DIR/legacy-w2.txt"
    git -C "$WT" switch --orphan "vm-results-migration-$RUN_ID" >/dev/null 2>&1 || { DETAIL="orphan_migration_switch_failed"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; }
    {
      printf 'LEGACY_HISTORICAL_ARCHIVE_BEGIN source=%s migrated_at=%s\n' "$LEGACY1" "$STAMP"
      cat -- "$LOCAL_DIR/legacy-w1.txt"
      printf '\nLEGACY_HISTORICAL_ARCHIVE_END source=%s\n' "$LEGACY1"
    } > "$WT/VM Result 1.txt"
    {
      printf 'LEGACY_HISTORICAL_ARCHIVE_BEGIN source=%s migrated_at=%s\n' "$LEGACY2" "$STAMP"
      cat -- "$LOCAL_DIR/legacy-w2.txt"
      printf '\nLEGACY_HISTORICAL_ARCHIVE_END source=%s\n' "$LEGACY2"
    } > "$WT/VM Result 2.txt"
    git -C "$WT" add -- 'VM Result 1.txt' 'VM Result 2.txt' || { DETAIL="migration_git_add_failed"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; }
    MIGRATION_STAGED="$(git -C "$WT" diff --cached --name-only | LC_ALL=C sort)"
    if [[ "$MIGRATION_STAGED" != "$NEW_TREE" ]]; then DETAIL="migration_staged_paths_mismatch"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
    git -C "$WT" commit -m 'chore(vm-results): archive legacy reports as numbered worker files' >/dev/null 2>&1 || { DETAIL="migration_commit_failed"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; }
    MIGRATION_PATHS="$(git -C "$WT" diff-tree --root --no-commit-id --name-only -r HEAD | LC_ALL=C sort)"
    if [[ "$MIGRATION_PATHS" != "$NEW_TREE" ]]; then DETAIL="migration_commit_paths_mismatch"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
    MIGRATION_OUT="$(git -C "$WT" push --force-with-lease="refs/heads/vm-results:$REMOTE" origin HEAD:refs/heads/vm-results 2>&1)"
    MIGRATION_EXIT=$?
    if [[ "$MIGRATION_EXIT" -ne 0 ]]; then
      git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true
      if [[ "$MIGRATION_OUT" =~ [Nn]on-fast-forward|[Ff]etch[[:space:]]+first|[Ss]tale[[:space:]]+info|[Ff]ailed[[:space:]]+to[[:space:]]+update[[:space:]]+ref ]]; then ATTEMPT=$((ATTEMPT+1)); DETAIL="migration_head_moved_retry"; continue; fi
      DETAIL="migration_push_failed"; break
    fi
    printf 'REPORT_SCHEMA_MIGRATION=PASS\n'
  fi

  CURTREE="$(git -C "$WT" ls-tree -r --name-only HEAD | LC_ALL=C sort)"
  if [[ "$CURTREE" != "$NEW_TREE" ]]; then DETAIL="numbered_tree_invalid"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
  if grep -Fq "RUN_ID=$RUN_ID" "$WT/$REPORT"; then DETAIL="duplicate_run_id_refused"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
  OTHER_BEFORE="$(git -C "$WT" ls-tree HEAD -- "$COUNTERPART" | awk '{print $3}')"
  cat -- "$RECORD" >> "$WT/$REPORT"
  git -C "$WT" add -- "$REPORT" || { DETAIL="selected_report_add_failed"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; }
  STAGED="$(git -C "$WT" diff --cached --name-only | LC_ALL=C sort)"
  if [[ "$STAGED" != "$REPORT" ]]; then DETAIL="staged_paths_not_worker_only"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
  git -C "$WT" commit -m "chore(vm-results): append $WORKER run $RUN_ID" >/dev/null 2>&1 || { DETAIL="worker_report_commit_failed"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; }
  COMMIT_SHA="$(git -C "$WT" rev-parse HEAD)"
  COMMIT_PATHS="$(git -C "$WT" diff-tree --no-commit-id --name-only -r HEAD | LC_ALL=C sort)"
  OTHER_AFTER="$(git -C "$WT" ls-tree HEAD -- "$COUNTERPART" | awk '{print $3}')"
  if [[ "$COMMIT_PATHS" != "$REPORT" || "$OTHER_BEFORE" != "$OTHER_AFTER" ]]; then DETAIL="worker_commit_paths_or_counterpart_blob_invalid"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
  cp -- "$WT/$REPORT" "$LOCAL_DIR/$REPORT"
  PUSH="$(git -C "$WT" push origin HEAD:refs/heads/vm-results 2>&1)"; PUSH_EXIT=$?
  if [[ "$PUSH_EXIT" -eq 0 ]]; then RESULT="PASS"; DETAIL="published_only_$REPORT"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
  git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true
  if [[ "$PUSH" =~ [Nn]on-fast-forward|[Ff]etch[[:space:]]+first|[Ss]tale[[:space:]]+info|[Ff]ailed[[:space:]]+to[[:space:]]+update[[:space:]]+ref ]]; then ATTEMPT=$((ATTEMPT+1)); DETAIL="remote_head_moved_retry"; continue; fi
  DETAIL="worker_report_push_failed"; break
done

if [[ "$RESULT" == PASS ]]; then
  printf 'RESULTS_PUBLISH=PASS\nRESULTS_PUBLISH_WORKER=%s\nRESULTS_PUBLISH_FILE=%s\nRESULTS_PUBLISH_COMMIT=%s\nRESULTS_PUBLISH_DETAIL=%s\n' "$WORKER" "$REPORT" "$COMMIT_SHA" "$DETAIL"
  exit 0
fi
printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\nRESULTS_PUBLISH_WORKER=%s\nRESULTS_PUBLISH_DETAIL=%s\nLOCAL_REPORT_DIR=%s\nLOCAL_REPORT_FILE=%s/%s\nLOCAL_VM_LOG=%s/vm_test.log\n' "$WORKER" "$DETAIL" "$LOCAL_DIR" "$LOCAL_DIR" "$REPORT" "$LOCAL_DIR"
exit 1
\n'
    [[ "$ACTIVE" != "$stage_name" ]] || ACTIVE=""
    continue
  fi
  if [[ "$line" =~ ^(STAGE_[A-Z0-9_]+_DETAIL)=([^[:cntrl:]]*)$ ]]; then
    detail_stage="${BASH_REMATCH[1]#STAGE_}"
    detail_value="${BASH_REMATCH[2]}"
    case "$detail_stage" in
      W1_*|W2_*) [[ "$detail_stage" == "$WORKER"_* ]] || continue ;;
    esac
    detail_stage="${detail_stage%_DETAIL}"
    if [[ "$detail_value" =~ ^exit_code:([0-9]+)$ ]]; then
      run_key="$CURRENT::$detail_stage"
      if [[ -z "${RUN_COMMAND[$run_key]+present}" ]]; then RUN_KEYS+=("$run_key"); RUN_COMMAND["$run_key"]="not_recorded"; fi
      [[ -n "${RUN_EXIT[$run_key]:-}" ]] || RUN_EXIT["$run_key"]="${BASH_REMATCH[1]}"
    fi
    STAGEOUT["$CURRENT"]+="$line"$'\n'; continue
  fi
  if [[ "$line" =~ ^(W1|W2)_[A-Z0-9_]+=[^[:cntrl:]]*$ ]]; then
    [[ "${BASH_REMATCH[1]}" == "$WORKER" ]] && WORKER_EVIDENCE["$CURRENT"]+="$(safe_line "$line")"$'\n'
    continue
  fi
  if [[ "$line" =~ ^FULL_PYTEST_WORKER_BASELINE_[A-Z0-9_]+=[^[:cntrl:]]*$ ]]; then
    WORKER_EVIDENCE["$CURRENT"]+="RUNNER_REPORTED_$line"$'\n'
    continue
  fi
  if [[ -n "$ACTIVE" ]]; then
    run_key="$CURRENT::$ACTIVE"
    if [[ "$line" =~ collected[[:space:]]([0-9]+)[[:space:]]items? ]]; then
      RUN_COLLECTED["$run_key"]="${BASH_REMATCH[1]}"
      RUN_COLLECTED_EXPLICIT["$run_key"]=1
    fi
    summary_seen=0
    if [[ "$line" =~ ([0-9]+)[[:space:]]+passed ]]; then RUN_PASSED["$run_key"]="${BASH_REMATCH[1]}"; summary_seen=1; fi
    if [[ "$line" =~ ([0-9]+)[[:space:]]+failed ]]; then RUN_FAILED["$run_key"]="${BASH_REMATCH[1]}"; summary_seen=1; fi
    if [[ "$line" =~ ([0-9]+)[[:space:]]+skipped ]]; then RUN_SKIPPED["$run_key"]="${BASH_REMATCH[1]}"; summary_seen=1; fi
    if [[ "$line" =~ ([0-9]+)[[:space:]]+errors? ]]; then RUN_ERRORS["$run_key"]="${BASH_REMATCH[1]}"; summary_seen=1; fi
    if [[ "$summary_seen" -eq 1 ]]; then
      RUN_SUMMARY_SEEN["$run_key"]=1
      summary_total=$((
        ${RUN_PASSED[$run_key]:-0} + ${RUN_FAILED[$run_key]:-0} +
        ${RUN_SKIPPED[$run_key]:-0} + ${RUN_ERRORS[$run_key]:-0}
      ))
      if [[ -z "${RUN_COLLECTED[$run_key]:-}" ]]; then RUN_COLLECTED["$run_key"]="$summary_total"; fi
    fi
    diagnostic_path="$(diagnostic_path_from_line "$line")"
    # During a W1 publication, collect exact W1-owned global mypy signatures
    # from both main and the selected W1 branch. Only aggregate counts leave
    # this parser; neither main diagnostics nor other-lane diagnostics are
    # written into Result 1.
    if [[ "$WORKER" == "W1" && "$ACTIVE" == "MYPY" &&
          "$line" =~ ^[^[:space:]:]+\.py:[0-9]+(:[0-9]+)?:[[:space:]]error: ]]; then
      if [[ -n "$diagnostic_path" && "$(diagnostic_path_owner "$diagnostic_path")" == "W1" ]]; then
        MYPY_W1_SIGNATURE_SET["$CURRENT::$line"]=1
      fi
    fi
    # Record ownership metadata only in Result 2 and only for the exact W2_SCOPED_MYPY command.
    # Shared diagnostics are represented by counts/path inventory, never by their message text.
    # Unexpected W1-owned lines are counted without exposing their paths or details.
    if [[ "$WORKER" == "W2" && "$ACTIVE" == "W2_SCOPED_MYPY" &&
          "$line" =~ ^[^[:space:]:]+\.py:[0-9]+(:[0-9]+)?:[[:space:]]error: ]]; then
      diagnostic_owner="UNKNOWN"
      if [[ -n "$diagnostic_path" ]]; then
        diagnostic_owner="$(diagnostic_path_owner "$diagnostic_path")"
      else
        diagnostic_path="UNRESOLVED_PATH"
      fi
      case "$diagnostic_owner" in
        W1) diagnostic_bucket="OTHER_WORKER" ;;
        W2|SHARED|UNKNOWN) diagnostic_bucket="$diagnostic_owner" ;;
        *) diagnostic_bucket="UNKNOWN" ;;
      esac
      owner_key="$CURRENT::W2_SCOPED_MYPY::$diagnostic_bucket"
      W2_MYPY_DIAG_COUNTS["$owner_key"]=$(( ${W2_MYPY_DIAG_COUNTS[$owner_key]:-0} + 1 ))
      total_key="$CURRENT::W2_SCOPED_MYPY::TOTAL"
      W2_MYPY_DIAG_COUNTS["$total_key"]=$(( ${W2_MYPY_DIAG_COUNTS[$total_key]:-0} + 1 ))
      if [[ "$diagnostic_bucket" != "OTHER_WORKER" ]]; then
        path_key="$CURRENT::W2_SCOPED_MYPY::$diagnostic_bucket::$diagnostic_path"
        if [[ -z "${W2_MYPY_DIAG_PATH_COUNTS[$path_key]+present}" ]]; then
          W2_MYPY_DIAG_PATH_KEYS+=("$path_key")
        fi
        W2_MYPY_DIAG_PATH_COUNTS["$path_key"]=$(( ${W2_MYPY_DIAG_PATH_COUNTS[$path_key]:-0} + 1 ))
      fi
    fi
    if worker_owns_diagnostic_line "$diagnostic_path"; then
      n="${DIAGCOUNT[$CURRENT]:-0}"
      if [[ "$n" -lt 180 ]]; then DIAG["$CURRENT"]+="$(safe_line "$line")"$'\n'; DIAGCOUNT["$CURRENT"]=$((n+1)); fi
    fi
  fi
done < "$LOG_FILE"

# Extract full-pytest failure names within branch-local sections only.
CURRENT="" ACTIVE=""
while IFS= read -r line || [[ -n "$line" ]]; do
  if [[ "$line" =~ ^=====[[:space:]](.+)[[:space:]]=====$ ]]; then
    CURRENT="${BASH_REMATCH[1]}" ACTIVE=""
    case "$CURRENT" in Summary|Branch\ cleanup|Branch\ cleanup\ summary) CURRENT=""; continue ;; esac
    continue
  fi
  [[ -n "$CURRENT" ]] || continue
  if [[ "$line" =~ ^RUN_STAGE=FULL_PYTEST[[:space:]]COMMAND= ]]; then ACTIVE="FULL_PYTEST"; continue; fi
  if [[ "$line" =~ ^RUN_STAGE= ]]; then ACTIVE=""; continue; fi
  if [[ "$ACTIVE" == FULL_PYTEST && "$line" =~ ^(FAILED|ERROR)[[:space:]] ]]; then
    failure_path="$(diagnostic_path_from_line "$line")"
    if worker_owns_diagnostic_line "$failure_path"; then
      failure_name="${line#* }"
      failure_name="${failure_name%% *}"
      if [[ -n "$failure_name" ]]; then
        PYFAIL_SET["$CURRENT::$failure_name"]=1
      fi
      n="${PYCOUNT[$CURRENT]:-0}"
      if [[ "$n" -lt 160 ]]; then PYFAIL["$CURRENT"]+="$(safe_line "$line")"$'\n'; PYCOUNT["$CURRENT"]=$((n+1)); fi
    fi
  fi
done < "$LOG_FILE"

SELECTED="" COUNT=0
for b in "${BRANCHES[@]}"; do
  if [[ "$b" == "$PREFIX"* ]]; then SELECTED="$b"; COUNT=$((COUNT+1)); fi
done
if [[ "$COUNT" -ne 1 ]]; then
  SELECTED="RUN_NOT_STARTED"
  EXPECTED["RUN_NOT_STARTED"]="" ACTUAL["RUN_NOT_STARTED"]=""
  STAGES["RUN_NOT_STARTED"]="FAIL" FAILCOUNT["RUN_NOT_STARTED"]="1"
  STATUS["RUN_NOT_STARTED"]="FAIL" FINALSHA["RUN_NOT_STARTED"]="not-tested"
  EXITCODE["RUN_NOT_STARTED"]="$TEST_EXIT"
  STAGEOUT["RUN_NOT_STARTED"]=$'STAGE_WORKER_BRANCH_SELECTION=FAIL\nSTAGE_WORKER_BRANCH_SELECTION_DETAIL=expected_exactly_one_selected_worker_branch\n'
  if [[ "$COUNT" -eq 0 ]]; then DIAG["RUN_NOT_STARTED"]="No branch section for this worker was found in the retained VM log."$'\n'
  else DIAG["RUN_NOT_STARTED"]="Multiple branch sections for this worker were found; attribution is ambiguous."$'\n'; fi
fi

WORKER_BASELINE_COMPARISON="NOT_AVAILABLE"
WORKER_BASELINE_FAILURE_COUNT="unknown"
WORKER_NEW_FAILURE_COUNT="unknown"
if [[ "$SELECTED" != "RUN_NOT_STARTED" &&
      -n "${SEEN[main]:-}" && -n "${SEEN["$SELECTED"]:-}" &&
      -n "${FULLPYTEST_RUN[main]:-}" && -n "${FULLPYTEST_RUN["$SELECTED"]:-}" &&
      -n "${RUN_EXIT[main::FULL_PYTEST]:-}" &&
      -n "${RUN_EXIT["$SELECTED"::FULL_PYTEST]:-}" &&
      "${EXPECTED[main]:-}" =~ ^[0-9a-fA-F]{40}$ &&
      "${EXPECTED[main]:-}" == "${ACTUAL[main]:-}" &&
      "${ACTUAL[main]:-}" == "$MAIN_SHA" &&
      "${EXPECTED[$SELECTED]:-}" =~ ^[0-9a-fA-F]{40}$ &&
      "${EXPECTED[$SELECTED]:-}" == "${ACTUAL[$SELECTED]:-}" ]]; then
  declare -A MAIN_WORKER_FAILURES=()
  for failure_key in "${!PYFAIL_SET[@]}"; do
    if [[ "$failure_key" == main::* ]]; then
      failure_name="${failure_key#main::}"
      MAIN_WORKER_FAILURES["$failure_name"]=1
    fi
  done
  WORKER_BASELINE_FAILURE_COUNT="${#MAIN_WORKER_FAILURES[@]}"
  WORKER_NEW_FAILURE_COUNT=0
  for failure_key in "${!PYFAIL_SET[@]}"; do
    if [[ "$failure_key" == "$SELECTED"::* ]]; then
      failure_name="${failure_key#"$SELECTED"::}"
      if [[ -z "${MAIN_WORKER_FAILURES[$failure_name]:-}" ]]; then
        WORKER_NEW_FAILURE_COUNT=$((WORKER_NEW_FAILURE_COUNT + 1))
      fi
    fi
  done
  if [[ "$WORKER_NEW_FAILURE_COUNT" -eq 0 ]]; then
    WORKER_BASELINE_COMPARISON="PASS"
  else
    WORKER_BASELINE_COMPARISON="FAIL"
  fi
fi

# Compare the exact W1-owned global mypy diagnostic signatures from this same
# invocation's main and selected-branch runs. A signature is its source
# path, line/optional column, and full error message. Require exact refs,
# recorded MYPY stages/exits, and identical commands on both refs.
W1_MYPY_SIGNATURE_COMPARISON="NOT_AVAILABLE"
W1_MYPY_MAIN_SIGNATURE_COUNT="unknown"
W1_MYPY_BRANCH_SIGNATURE_COUNT="unknown"
W1_MYPY_COMMON_SIGNATURE_COUNT="unknown"
W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT="unknown"
W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT="unknown"
if [[ "$WORKER" == "W1" && "$SELECTED" != "RUN_NOT_STARTED" ]]; then
  main_mypy_key="main::MYPY"
  branch_mypy_key="$SELECTED::MYPY"
  if [[ -n "${RUN_COMMAND[$main_mypy_key]:-}" &&
        -n "${RUN_COMMAND[$branch_mypy_key]:-}" &&
        "${RUN_COMMAND[$main_mypy_key]}" == "${RUN_COMMAND[$branch_mypy_key]}" &&
        -n "${RUN_EXIT[$main_mypy_key]:-}" &&
        -n "${RUN_EXIT[$branch_mypy_key]:-}" &&
        "${EXPECTED[main]:-}" =~ ^[0-9a-fA-F]{40}$ &&
        "${EXPECTED[main]:-}" == "${ACTUAL[main]:-}" &&
        "${ACTUAL[main]:-}" == "$MAIN_SHA" &&
        "${EXPECTED[$SELECTED]:-}" =~ ^[0-9a-fA-F]{40}$ &&
        "${EXPECTED[$SELECTED]:-}" == "${ACTUAL[$SELECTED]:-}" ]]; then
    declare -A MAIN_W1_MYPY_SIGNATURES=() BRANCH_W1_MYPY_SIGNATURES=()
    for signature_key in "${!MYPY_W1_SIGNATURE_SET[@]}"; do
      if [[ "$signature_key" == "main::"* ]]; then
        signature="${signature_key#main::}"
        MAIN_W1_MYPY_SIGNATURES["$signature"]=1
      elif [[ "$signature_key" == "$SELECTED::"* ]]; then
        signature="${signature_key#"$SELECTED"::}"
        BRANCH_W1_MYPY_SIGNATURES["$signature"]=1
      fi
    done
    W1_MYPY_MAIN_SIGNATURE_COUNT="${#MAIN_W1_MYPY_SIGNATURES[@]}"
    W1_MYPY_BRANCH_SIGNATURE_COUNT="${#BRANCH_W1_MYPY_SIGNATURES[@]}"
    W1_MYPY_COMMON_SIGNATURE_COUNT=0
    for signature in "${!MAIN_W1_MYPY_SIGNATURES[@]}"; do
      if [[ -n "${BRANCH_W1_MYPY_SIGNATURES[$signature]:-}" ]]; then
        W1_MYPY_COMMON_SIGNATURE_COUNT=$((W1_MYPY_COMMON_SIGNATURE_COUNT + 1))
      fi
    done
    W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=$((W1_MYPY_MAIN_SIGNATURE_COUNT - W1_MYPY_COMMON_SIGNATURE_COUNT))
    W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=$((W1_MYPY_BRANCH_SIGNATURE_COUNT - W1_MYPY_COMMON_SIGNATURE_COUNT))
    if [[ "$W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT" -eq 0 && "$W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT" -eq 0 ]]; then
      W1_MYPY_SIGNATURE_COMPARISON="PASS"
    else
      W1_MYPY_SIGNATURE_COMPARISON="FAIL"
    fi
  fi
fi

RECORD="$LOCAL_DIR/new-worker-record.txt"
{
  printf '============================================================\n'
  printf 'RUN_ID=%s\nUTC_TIMESTAMP=%s\nREPORT_WORKER=%s\n' "$RUN_ID" "$STAMP" "$WORKER"
  printf 'VM_COMMAND=%s\nINVOCATION_MAIN_SHA=%s\nVM_INVOCATION_EXIT_STATUS=%s\nPRECHECK_STATUS=%s\n' "$SAFE_COMMAND" "$MAIN_SHA" "$TEST_EXIT" "$PRECHECK_STATUS"
  printf 'DIAGNOSTIC_FILTER_POLICY=explicit_worker_owned_path_allowlist\n'
  printf 'DIAGNOSTIC_OWNERSHIP_W1=early_warning_threshold,actionability_scorecard,trading_execution,Binance_Spot\n'
  printf 'DIAGNOSTIC_OWNERSHIP_W2=qt_alert_family,qt_onset_tests,qt_probability_calibration,qt_scaling,surge_evaluation\n'
  printf 'DIAGNOSTIC_SHARED_PATH_POLICY=omit_from_both_worker_summaries:src/crypto_trader/q_t_onset_observability.py\n'
  printf 'DIAGNOSTIC_UNKNOWN_PATH_POLICY=omit_from_worker_summaries; full_log_retained_locally\n'
  printf 'FULL_PYTEST_WORKER_BASELINE_COMPARISON=%s\n' "$WORKER_BASELINE_COMPARISON"
  printf 'FULL_PYTEST_WORKER_BASELINE_FAILURE_COUNT=%s\n' "$WORKER_BASELINE_FAILURE_COUNT"
  printf 'FULL_PYTEST_WORKER_NEW_FAILURE_COUNT=%s\n' "$WORKER_NEW_FAILURE_COUNT"
  if [[ "$WORKER_BASELINE_COMPARISON" == "NOT_AVAILABLE" ]]; then
    WORKER_BASELINE_CAPTURE_STATUS="NOT_AVAILABLE"
  else
    WORKER_BASELINE_CAPTURE_STATUS="PASS"
  fi
  if [[ "$WORKER" == "W1" ]]; then
    printf 'W1_BASELINE_CAPTURE_STATUS=%s\n' "$WORKER_BASELINE_CAPTURE_STATUS"
    printf 'W1_BASELINE_FAILURE_COUNT=%s\n' "$WORKER_BASELINE_FAILURE_COUNT"
    printf 'W1_BASELINE_NEW_FAILURE_COUNT=%s\n' "$WORKER_NEW_FAILURE_COUNT"
  else
    printf 'W2_BASELINE_CAPTURE_STATUS=%s\n' "$WORKER_BASELINE_CAPTURE_STATUS"
    printf 'W2_BASELINE_FAILURE_COUNT=%s\n' "$WORKER_BASELINE_FAILURE_COUNT"
    printf 'W2_BASELINE_NEW_FAILURE_COUNT=%s\n' "$WORKER_NEW_FAILURE_COUNT"
  fi
  printf '%s' "$PRECHECK"
  printf 'BRANCH=%s\nEXPECTED_SHA=%s\nACTUAL_SHA=%s\n' "$SELECTED" "${EXPECTED[$SELECTED]:-not-reported}" "${ACTUAL[$SELECTED]:-not-reported}"
  result="${STATUS[$SELECTED]:-FAIL}" final_sha="${FINALSHA[$SELECTED]:-not-tested}" stages="${STAGES[$SELECTED]:-NOT_REPORTED}"
  if [[ "$result" == PASS && ( "$stages" != PASS || ! "${EXPECTED[$SELECTED]:-}" =~ ^[0-9a-fA-F]{40}$ || "${EXPECTED[$SELECTED]:-}" != "${ACTUAL[$SELECTED]:-}" || "$final_sha" != "${ACTUAL[$SELECTED]:-}" ) ]]; then
    result="FAIL"; printf 'PUBLISHER_GUARD=PASS_SUMMARY_DOWNGRADED_DUE_TO_MISSING_OR_MISMATCHED_STAGE_REF\n'
  fi
  printf 'FINAL_BRANCH_RESULT=%s\nBRANCH_RUNNER_EXIT_STATUS=%s\nALL_STAGES=%s\nSTAGE_FAILURE_COUNT=%s\n' "$result" "${EXITCODE[$SELECTED]:-unknown}" "$stages" "${FAILCOUNT[$SELECTED]:-unknown}"
  printf '%s' "${STAGEOUT[$SELECTED]:-STAGE_RECORD=UNAVAILABLE$'\n'}"
  printf 'WORKER_SCOPED_EVIDENCE_BEGIN\n'
  printf '%s' "${WORKER_EVIDENCE[$SELECTED]:-}"
  printf 'WORKER_SCOPED_EVIDENCE_END\n'
  printf 'STAGE_EXECUTION_EVIDENCE_BEGIN\n'
  for run_key in "${RUN_KEYS[@]}"; do
    [[ "$run_key" == "$SELECTED::"* ]] || continue
    run_stage_name="${run_key#"$SELECTED"::}"
    run_command="$(safe_line "${RUN_COMMAND[$run_key]}")"
    printf 'RUN_STAGE_COMMAND_%s=%s\n' "$run_stage_name" "$run_command"
    printf 'RUN_STAGE_EXIT_CODE_%s=%s\n' "$run_stage_name" "${RUN_EXIT[$run_key]:-unknown}"
    count_collected="${RUN_COLLECTED[$run_key]:-unknown}"
    count_passed="${RUN_PASSED[$run_key]:-unknown}"
    count_failed="${RUN_FAILED[$run_key]:-unknown}"
    count_skipped="${RUN_SKIPPED[$run_key]:-unknown}"
    count_errors="${RUN_ERRORS[$run_key]:-unknown}"
    # Only infer absent zero-count categories when pytest explicitly reported
    # the collected total and its observed result categories account for all
    # collected tests. A summary like "1 failed" without an explicit total
    # remains unknown for the absent pass count.
    if [[ -n "${RUN_COLLECTED_EXPLICIT[$run_key]:-}" &&
          -n "${RUN_SUMMARY_SEEN[$run_key]:-}" &&
          "$count_collected" =~ ^[0-9]+$ ]]; then
      known_total=0
      for category_count in "$count_passed" "$count_failed" "$count_skipped" "$count_errors"; do
        if [[ "$category_count" =~ ^[0-9]+$ ]]; then
          known_total=$((known_total + category_count))
        fi
      done
      if [[ "$known_total" -eq "$count_collected" ]]; then
        [[ "$count_passed" != unknown ]] || count_passed=0
        [[ "$count_failed" != unknown ]] || count_failed=0
        [[ "$count_skipped" != unknown ]] || count_skipped=0
        [[ "$count_errors" != unknown ]] || count_errors=0
      fi
    fi
    if [[ "$count_collected" != unknown || "$count_passed" != unknown || "$count_failed" != unknown || "$count_skipped" != unknown || "$count_errors" != unknown ]]; then
      printf 'RUN_STAGE_COUNTS_%s COLLECTED=%s PASSED=%s FAILED=%s SKIPPED=%s ERRORS=%s\n' \
        "$run_stage_name" "$count_collected" "$count_passed" \
        "$count_failed" "$count_skipped" "$count_errors"
    fi
    if [[ "$WORKER" == "W2" ]]; then
      case "$run_stage_name" in
        W2_FOCUSED_ALERT_FAMILY) module_key="ALERT_FAMILY" ;;
        W2_FOCUSED_ONSET_OBSERVABILITY) module_key="ONSET_OBSERVABILITY" ;;
        W2_FOCUSED_PROBABILITY_CALIBRATION) module_key="PROBABILITY_CALIBRATION" ;;
        W2_FOCUSED_SURGE_EVALUATION) module_key="SURGE_EVALUATION" ;;
        *) module_key="" ;;
      esac
      if [[ -n "$module_key" ]]; then
        printf 'W2_MODULE_%s_COLLECTED=%s\n' "$module_key" "$count_collected"
        printf 'W2_MODULE_%s_PASSED=%s\n' "$module_key" "$count_passed"
        printf 'W2_MODULE_%s_FAILED=%s\n' "$module_key" "$count_failed"
      fi
    fi
  done
  printf 'STAGE_EXECUTION_EVIDENCE_END\n'
  if [[ "$WORKER" == "W1" ]]; then
    printf "W1_MYPY_SIGNATURE_POLICY=exact_path_line_column_error_message\\n"
    printf "W1_MYPY_SIGNATURE_COMPARISON=%s\\n" "$W1_MYPY_SIGNATURE_COMPARISON"
    printf "W1_MYPY_MAIN_SIGNATURE_COUNT=%s\\n" "$W1_MYPY_MAIN_SIGNATURE_COUNT"
    printf "W1_MYPY_BRANCH_SIGNATURE_COUNT=%s\\n" "$W1_MYPY_BRANCH_SIGNATURE_COUNT"
    printf "W1_MYPY_COMMON_SIGNATURE_COUNT=%s\\n" "$W1_MYPY_COMMON_SIGNATURE_COUNT"
    printf "W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT=%s\\n" "$W1_MYPY_MAIN_ONLY_SIGNATURE_COUNT"
    printf "W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT=%s\\n" "$W1_MYPY_BRANCH_ONLY_SIGNATURE_COUNT"
  fi
  if [[ "$WORKER" == "W2" ]]; then
    w2_mypy_key="$SELECTED::W2_SCOPED_MYPY"
    w2_total_count_key="$SELECTED::W2_SCOPED_MYPY::TOTAL"
    w2_owned_count_key="$SELECTED::W2_SCOPED_MYPY::W2"
    w2_shared_count_key="$SELECTED::W2_SCOPED_MYPY::SHARED"
    w2_unknown_count_key="$SELECTED::W2_SCOPED_MYPY::UNKNOWN"
    w2_other_count_key="$SELECTED::W2_SCOPED_MYPY::OTHER_WORKER"
    if [[ -n "${RUN_COMMAND[$w2_mypy_key]+present}" && -n "${RUN_EXIT[$w2_mypy_key]:-}" ]]; then
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_INVENTORY_STATUS=CAPTURED\n"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_TOTAL_COUNT=%s\n" "${W2_MYPY_DIAG_COUNTS[$w2_total_count_key]:-0}"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_W2_OWNED_COUNT=%s\n" "${W2_MYPY_DIAG_COUNTS[$w2_owned_count_key]:-0}"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_SHARED_COUNT=%s\n" "${W2_MYPY_DIAG_COUNTS[$w2_shared_count_key]:-0}"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_UNKNOWN_COUNT=%s\n" "${W2_MYPY_DIAG_COUNTS[$w2_unknown_count_key]:-0}"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_OTHER_WORKER_COUNT=%s\n" "${W2_MYPY_DIAG_COUNTS[$w2_other_count_key]:-0}"
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_PATHS_BEGIN\n"
      for path_key in "${W2_MYPY_DIAG_PATH_KEYS[@]}"; do
        [[ "$path_key" == "$SELECTED::W2_SCOPED_MYPY::"* ]] || continue
        path_owner_and_value="${path_key#"$SELECTED::W2_SCOPED_MYPY::"}"
        path_owner="${path_owner_and_value%%::*}"
        path_value="${path_owner_and_value#*::}"
        printf "W2_SCOPED_MYPY_DIAGNOSTIC_PATH=%s OWNER=%s COUNT=%s\n" "$path_value" "$path_owner" "${W2_MYPY_DIAG_PATH_COUNTS[$path_key]}"
      done
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_PATHS_END\n"
    else
      printf "W2_SCOPED_MYPY_DIAGNOSTIC_INVENTORY_STATUS=NOT_AVAILABLE\n"
    fi
  fi
  if [[ -n "${DIAG[$SELECTED]:-}" ]]; then printf 'DIAGNOSTICS_BEGIN\n%sDIAGNOSTICS_END\n' "${DIAG[$SELECTED]}"; else printf 'DIAGNOSTICS=none_selected_from_log\n'; fi
  if [[ -n "${PYFAIL[$SELECTED]:-}" ]]; then printf 'PYTEST_FAILURE_SUMMARY_BEGIN\n%sPYTEST_FAILURE_SUMMARY_END\n' "${PYFAIL[$SELECTED]}"; else printf 'PYTEST_FAILURE_SUMMARY=none_selected_from_log\n'; fi
  printf '============================================================\n\n'
} > "$RECORD"
cp -- "$RECORD" "$LOCAL_DIR/$REPORT"
printf 'LOCAL_REPORT_DIR=%s\nLOCAL_REPORT_FILE=%s/%s\nLOCAL_VM_LOG=%s/vm_test.log\n' "$LOCAL_DIR" "$LOCAL_DIR" "$REPORT" "$LOCAL_DIR"

if ! git -C "$ROOT" remote get-url origin >/dev/null 2>&1; then
  echo 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED'; echo 'RESULTS_PUBLISH_DETAIL=origin_remote_unavailable'; exit 1
fi
MAX="${VM_RESULTS_MAX_PUSH_ATTEMPTS:-3}"; [[ "$MAX" =~ ^[1-5]$ ]] || MAX=3
ATTEMPT=1 RESULT="FAIL_LOCAL_REPORT_RETAINED" DETAIL="push_not_attempted" COMMIT_SHA=""
while [[ "$ATTEMPT" -le "$MAX" ]]; do
  git -C "$ROOT" fetch --no-tags origin +refs/heads/vm-results:refs/remotes/origin/vm-results >/dev/null 2>&1 || { DETAIL="fetch_failed"; break; }
  REMOTE="$(git -C "$ROOT" rev-parse --verify refs/remotes/origin/vm-results 2>/dev/null)"
  [[ -n "$REMOTE" ]] || { DETAIL="vm_results_ref_missing"; break; }
  WT="$(mktemp -d "${TMPDIR:-/tmp}/vm-results-publish.XXXXXX")"; rmdir "$WT" 2>/dev/null || true
  git -C "$ROOT" worktree add --detach "$WT" "$REMOTE" >/dev/null 2>&1 || { DETAIL="worktree_add_failed"; break; }
  TREE="$(git -C "$WT" ls-tree -r --name-only HEAD | LC_ALL=C sort)"
  MIGRATE=0
  if [[ "$TREE" == "$OLD_TREE" ]]; then MIGRATE=1
  elif [[ "$TREE" != "$NEW_TREE" ]]; then
    DETAIL="unexpected_report_tree"
    git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true
    break
  fi

  if [[ "$MIGRATE" -eq 1 ]]; then
    cp -- "$WT/$LEGACY1" "$LOCAL_DIR/legacy-w1.txt"; cp -- "$WT/$LEGACY2" "$LOCAL_DIR/legacy-w2.txt"
    git -C "$WT" switch --orphan "vm-results-migration-$RUN_ID" >/dev/null 2>&1 || { DETAIL="orphan_migration_switch_failed"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; }
    {
      printf 'LEGACY_HISTORICAL_ARCHIVE_BEGIN source=%s migrated_at=%s\n' "$LEGACY1" "$STAMP"
      cat -- "$LOCAL_DIR/legacy-w1.txt"
      printf '\nLEGACY_HISTORICAL_ARCHIVE_END source=%s\n' "$LEGACY1"
    } > "$WT/VM Result 1.txt"
    {
      printf 'LEGACY_HISTORICAL_ARCHIVE_BEGIN source=%s migrated_at=%s\n' "$LEGACY2" "$STAMP"
      cat -- "$LOCAL_DIR/legacy-w2.txt"
      printf '\nLEGACY_HISTORICAL_ARCHIVE_END source=%s\n' "$LEGACY2"
    } > "$WT/VM Result 2.txt"
    git -C "$WT" add -- 'VM Result 1.txt' 'VM Result 2.txt' || { DETAIL="migration_git_add_failed"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; }
    MIGRATION_STAGED="$(git -C "$WT" diff --cached --name-only | LC_ALL=C sort)"
    if [[ "$MIGRATION_STAGED" != "$NEW_TREE" ]]; then DETAIL="migration_staged_paths_mismatch"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
    git -C "$WT" commit -m 'chore(vm-results): archive legacy reports as numbered worker files' >/dev/null 2>&1 || { DETAIL="migration_commit_failed"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; }
    MIGRATION_PATHS="$(git -C "$WT" diff-tree --root --no-commit-id --name-only -r HEAD | LC_ALL=C sort)"
    if [[ "$MIGRATION_PATHS" != "$NEW_TREE" ]]; then DETAIL="migration_commit_paths_mismatch"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
    MIGRATION_OUT="$(git -C "$WT" push --force-with-lease="refs/heads/vm-results:$REMOTE" origin HEAD:refs/heads/vm-results 2>&1)"
    MIGRATION_EXIT=$?
    if [[ "$MIGRATION_EXIT" -ne 0 ]]; then
      git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true
      if [[ "$MIGRATION_OUT" =~ [Nn]on-fast-forward|[Ff]etch[[:space:]]+first|[Ss]tale[[:space:]]+info|[Ff]ailed[[:space:]]+to[[:space:]]+update[[:space:]]+ref ]]; then ATTEMPT=$((ATTEMPT+1)); DETAIL="migration_head_moved_retry"; continue; fi
      DETAIL="migration_push_failed"; break
    fi
    printf 'REPORT_SCHEMA_MIGRATION=PASS\n'
  fi

  CURTREE="$(git -C "$WT" ls-tree -r --name-only HEAD | LC_ALL=C sort)"
  if [[ "$CURTREE" != "$NEW_TREE" ]]; then DETAIL="numbered_tree_invalid"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
  if grep -Fq "RUN_ID=$RUN_ID" "$WT/$REPORT"; then DETAIL="duplicate_run_id_refused"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
  OTHER_BEFORE="$(git -C "$WT" ls-tree HEAD -- "$COUNTERPART" | awk '{print $3}')"
  cat -- "$RECORD" >> "$WT/$REPORT"
  git -C "$WT" add -- "$REPORT" || { DETAIL="selected_report_add_failed"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; }
  STAGED="$(git -C "$WT" diff --cached --name-only | LC_ALL=C sort)"
  if [[ "$STAGED" != "$REPORT" ]]; then DETAIL="staged_paths_not_worker_only"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
  git -C "$WT" commit -m "chore(vm-results): append $WORKER run $RUN_ID" >/dev/null 2>&1 || { DETAIL="worker_report_commit_failed"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; }
  COMMIT_SHA="$(git -C "$WT" rev-parse HEAD)"
  COMMIT_PATHS="$(git -C "$WT" diff-tree --no-commit-id --name-only -r HEAD | LC_ALL=C sort)"
  OTHER_AFTER="$(git -C "$WT" ls-tree HEAD -- "$COUNTERPART" | awk '{print $3}')"
  if [[ "$COMMIT_PATHS" != "$REPORT" || "$OTHER_BEFORE" != "$OTHER_AFTER" ]]; then DETAIL="worker_commit_paths_or_counterpart_blob_invalid"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
  cp -- "$WT/$REPORT" "$LOCAL_DIR/$REPORT"
  PUSH="$(git -C "$WT" push origin HEAD:refs/heads/vm-results 2>&1)"; PUSH_EXIT=$?
  if [[ "$PUSH_EXIT" -eq 0 ]]; then RESULT="PASS"; DETAIL="published_only_$REPORT"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; break; fi
  git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true
  if [[ "$PUSH" =~ [Nn]on-fast-forward|[Ff]etch[[:space:]]+first|[Ss]tale[[:space:]]+info|[Ff]ailed[[:space:]]+to[[:space:]]+update[[:space:]]+ref ]]; then ATTEMPT=$((ATTEMPT+1)); DETAIL="remote_head_moved_retry"; continue; fi
  DETAIL="worker_report_push_failed"; break
done

if [[ "$RESULT" == PASS ]]; then
  printf 'RESULTS_PUBLISH=PASS\nRESULTS_PUBLISH_WORKER=%s\nRESULTS_PUBLISH_FILE=%s\nRESULTS_PUBLISH_COMMIT=%s\nRESULTS_PUBLISH_DETAIL=%s\n' "$WORKER" "$REPORT" "$COMMIT_SHA" "$DETAIL"
  exit 0
fi
printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\nRESULTS_PUBLISH_WORKER=%s\nRESULTS_PUBLISH_DETAIL=%s\nLOCAL_REPORT_DIR=%s\nLOCAL_REPORT_FILE=%s/%s\nLOCAL_VM_LOG=%s/vm_test.log\n' "$WORKER" "$DETAIL" "$LOCAL_DIR" "$LOCAL_DIR" "$REPORT" "$LOCAL_DIR"
exit 1
