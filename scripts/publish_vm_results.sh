#!/usr/bin/env bash
# Append the result of one vm_test.sh invocation to the W1/W2 report files.
# Test status and publication status are intentionally independent.
set -uo pipefail

usage() {
    cat <<'USAGE'
Usage:
  bash scripts/publish_vm_results.sh \
    --log <vm-test-log> \
    --test-exit <numeric-exit-status> \
    --main-sha <40-character-invocation-main-sha> \
    --command <exact-safe-vm-command-and-options> \
    [--precheck-status PASS|FAIL|NOT_RUN]

The script never modifies the current checkout. It appends in a detached
worktree of origin/vm-results and pushes one commit containing both reports.
USAGE
}

LOG_FILE=""
TEST_EXIT=""
MAIN_SHA=""
VM_COMMAND=""
PRECHECK_STATUS="NOT_RUN"

while [[ "$#" -gt 0 ]]; do
    case "$1" in
        --log)
            [[ "$#" -ge 2 ]] || { usage >&2; exit 2; }
            LOG_FILE="$2"; shift 2 ;;
        --test-exit)
            [[ "$#" -ge 2 ]] || { usage >&2; exit 2; }
            TEST_EXIT="$2"; shift 2 ;;
        --main-sha)
            [[ "$#" -ge 2 ]] || { usage >&2; exit 2; }
            MAIN_SHA="$2"; shift 2 ;;
        --command)
            [[ "$#" -ge 2 ]] || { usage >&2; exit 2; }
            VM_COMMAND="$2"; shift 2 ;;
        --precheck-status)
            [[ "$#" -ge 2 ]] || { usage >&2; exit 2; }
            PRECHECK_STATUS="$2"; shift 2 ;;
        -h|--help)
            usage; exit 0 ;;
        *)
            printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\n'
            printf 'RESULTS_PUBLISH_DETAIL=unknown_argument:%s\n' "$1"
            exit 2 ;;
    esac
done

if [[ -z "$LOG_FILE" || -z "$TEST_EXIT" || -z "$MAIN_SHA" || -z "$VM_COMMAND" ]]; then
    usage >&2
    exit 2
fi
if [[ ! "$TEST_EXIT" =~ ^[0-9]+$ ]]; then
    printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\nRESULTS_PUBLISH_DETAIL=invalid_test_exit_status\n'
    exit 2
fi
if [[ ! "$MAIN_SHA" =~ ^[0-9a-fA-F]{40}$ ]]; then
    printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\nRESULTS_PUBLISH_DETAIL=invalid_invocation_main_sha\n'
    exit 2
fi
case "$PRECHECK_STATUS" in
    PASS|FAIL|NOT_RUN) ;;
    *)
        printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\nRESULTS_PUBLISH_DETAIL=invalid_precheck_status\n'
        exit 2 ;;
esac
if [[ ! -f "$LOG_FILE" ]]; then
    printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\nRESULTS_PUBLISH_DETAIL=vm_test_log_missing:%s\n' "$LOG_FILE"
    exit 2
fi

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"
if [[ -z "$REPO_ROOT" ]]; then
    printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\nRESULTS_PUBLISH_DETAIL=not_inside_git_repository\n'
    exit 2
fi
UTC_TIMESTAMP="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
RUN_ID="$(date -u '+%Y%m%dT%H%M%SZ')-$$"
LOCAL_BASE="${VM_RESULTS_LOCAL_BASE:-${TMPDIR:-/tmp}/crypto-ai-trader-vm-results}"
LOCAL_DIR="$LOCAL_BASE/$RUN_ID"
mkdir -p "$LOCAL_DIR" || {
    printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\nRESULTS_PUBLISH_DETAIL=local_report_directory_creation_failed\n'
    exit 1
}
cp -- "$LOG_FILE" "$LOCAL_DIR/vm_test.log" 2>/dev/null || true

# The command is useful provenance, but never persist a command containing
# credential-like assignments. Cap it to keep append-only reports bounded.
SAFE_VM_COMMAND="${VM_COMMAND//$'\r'/ }"
SAFE_VM_COMMAND="${SAFE_VM_COMMAND//$'\n'/ }"
if [[ "$SAFE_VM_COMMAND" =~ ([Tt][Oo][Kk][Ee][Nn]|[Pp][Aa][Ss][Ss][Ww][Oo][Rr][Dd]|[Ss][Ee][Cc][Rr][Ee][Tt]|[Aa][Pp][Ii][_ -]?[Kk][Ee][Yy]|[Pp][Rr][Ii][Vv][Aa][Tt][Ee][_ -]?[Kk][Ee][Yy])[[:space:]]*[:=] ]]; then
    SAFE_VM_COMMAND='[omitted: command contains a credential-like assignment]'
fi
SAFE_VM_COMMAND="${SAFE_VM_COMMAND:0:1000}"

# Parse only explicit wrapper markers and source/test diagnostic lines.
# Arbitrary environment output is never copied into the GitHub reports.
declare -a BRANCHES=()
declare -A BRANCH_SEEN=()
declare -A EXPECTED_SHA=()
declare -A ACTUAL_SHA=()
declare -A ALL_STAGES=()
declare -A FAILURE_COUNTS=()
declare -A FINAL_STATUS=()
declare -A FINAL_SHA=()
declare -A BRANCH_EXIT=()
declare -A STAGE_LINES=()
declare -A DIAGNOSTICS=()
declare -A DIAGNOSTIC_COUNTS=()
CURRENT_BRANCH=""
ACTIVE_STAGE=""
VM_ALL_BRANCHES_STATUS="NOT_REPORTED"
PRECHECK_LINES=""

safe_diagnostic() {
    local value="$1"
    value="${value//$'\r'/}"
    if [[ "$value" =~ ([Tt][Oo][Kk][Ee][Nn]|[Pp][Aa][Ss][Ss][Ww][Oo][Rr][Dd]|[Ss][Ee][Cc][Rr][Ee][Tt]|[Aa][Pp][Ii][_ -]?[Kk][Ee][Yy]|[Pp][Rr][Ii][Vv][Aa][Tt][Ee][_ -]?[Kk][Ee][Yy])[[:space:]]*[:=] ]]; then
        value='[redacted credential-like diagnostic omitted]'
    fi
    printf '%s' "${value:0:500}"
}

while IFS= read -r line || [[ -n "$line" ]]; do
    if [[ "$line" =~ ^=====[[:space:]](.+)[[:space:]]=====$ ]]; then
        heading="${BASH_REMATCH[1]}"
        ACTIVE_STAGE=""
        case "$heading" in
            Summary|Branch\ cleanup|Branch\ cleanup\ summary)
                CURRENT_BRANCH=""
                continue ;;
        esac
        CURRENT_BRANCH="$heading"
        if [[ -z "${BRANCH_SEEN[$CURRENT_BRANCH]:-}" ]]; then
            BRANCHES+=("$CURRENT_BRANCH")
            BRANCH_SEEN["$CURRENT_BRANCH"]=1
            DIAGNOSTIC_COUNTS["$CURRENT_BRANCH"]=0
        fi
        continue
    fi

    if [[ "$line" =~ ^FAIL:[[:space:]]+branch[[:space:]]+([^[:space:]]+)[[:space:]]+at[[:space:]]+([0-9a-fA-F]{7,40}|not-tested)[[:space:]]+\(exit[[:space:]]+([0-9]+)\) ]]; then
        BRANCH_EXIT["${BASH_REMATCH[1]}"]="${BASH_REMATCH[3]}"
    elif [[ "$line" =~ ^FAIL:[[:space:]]+([^[:space:]]+)[[:space:]]+at[[:space:]]+([0-9a-fA-F]{7,40}|not-tested)[[:space:]]+\(exit[[:space:]]+([0-9]+)\) ]]; then
        BRANCH_EXIT["${BASH_REMATCH[1]}"]="${BASH_REMATCH[3]}"
    fi
    if [[ "$line" =~ ^ALL_BRANCHES=(PASS|FAIL)$ ]]; then
        VM_ALL_BRANCHES_STATUS="${BASH_REMATCH[1]}"
    fi
    if [[ "$line" =~ ^(PASS|FAIL):[[:space:]]+([^[:space:]]+)[[:space:]]+at[[:space:]]+([0-9a-fA-F]{7,40}|not-tested)([[:space:]]+\(exit[[:space:]]+([0-9]+)\))?$ ]]; then
        summary_status="${BASH_REMATCH[1]}"
        summary_branch="${BASH_REMATCH[2]}"
        summary_sha="${BASH_REMATCH[3]}"
        summary_exit="${BASH_REMATCH[5]:-}"
        FINAL_STATUS["$summary_branch"]="$summary_status"
        FINAL_SHA["$summary_branch"]="$summary_sha"
        if [[ -n "$summary_exit" ]]; then
            BRANCH_EXIT["$summary_branch"]="$summary_exit"
        elif [[ "$summary_status" == "PASS" ]]; then
            BRANCH_EXIT["$summary_branch"]="0"
        fi
        continue
    fi

    if [[ "$line" =~ ^PUBLISHER_PRECHECK_STAGE_[A-Z0-9_]+=(PASS|FAIL|SKIP)(:[^[:cntrl:]]*)?$ ]]; then
        PRECHECK_LINES+="$line"
        EXPECTED_SHA["$CURRENT_BRANCH"]="${BASH_REMATCH[1]}"
        continue
    fi
    if [[ "$line" =~ ^ACTUAL=([0-9a-fA-F]{40})$ ]]; then
        ACTUAL_SHA["$CURRENT_BRANCH"]="${BASH_REMATCH[1]}"
        continue
    fi
    if [[ "$line" =~ ^ALL_STAGES=(PASS|FAIL)$ ]]; then
        ALL_STAGES["$CURRENT_BRANCH"]="${BASH_REMATCH[1]}"
        continue
    fi
    if [[ "$line" =~ ^STAGE_FAILURE_COUNT=([0-9]+)$ ]]; then
        FAILURE_COUNTS["$CURRENT_BRANCH"]="${BASH_REMATCH[1]}"
        continue
    fi
    if [[ "$line" =~ ^RUN_STAGE=([A-Z0-9_]+)[[:space:]]COMMAND= ]]; then
        ACTIVE_STAGE="${BASH_REMATCH[1]}"
        continue
    fi
    if [[ "$line" =~ ^(STAGE_[A-Z0-9_]+)=(PASS|FAIL|SKIP)$ ]]; then
        STAGE_LINES["$CURRENT_BRANCH"]+="$line"$'\n'
        if [[ "$ACTIVE_STAGE" == "${BASH_REMATCH[1]#STAGE_}" ]]; then
            ACTIVE_STAGE=""
        fi
        continue
    fi
    if [[ "$line" =~ ^(STAGE_[A-Z0-9_]+_DETAIL)=([^[:cntrl:]]*)$ ]]; then
        STAGE_LINES["$CURRENT_BRANCH"]+="${BASH_REMATCH[1]}=${BASH_REMATCH[2]}"$'\n'
        continue
    fi

    if [[ -n "$ACTIVE_STAGE" ]]; then
        if [[ "$line" =~ ^(src|tests|scripts)/[A-Za-z0-9_./-]+:[0-9]+(:[0-9]+)?:[[:space:]] ]] ||
           [[ "$line" =~ ^(ERROR|FAILED|E[[:space:]])[[:space:]] ]] ||
           [[ "$line" =~ ^(=+ short test summary info =+|=+ warnings summary =+) ]]; then
            count="${DIAGNOSTIC_COUNTS[$CURRENT_BRANCH]:-0}"
            if [[ "$count" -lt 180 ]]; then
                DIAGNOSTICS["$CURRENT_BRANCH"]+="$(safe_diagnostic "$line")"$'\n'
                DIAGNOSTIC_COUNTS["$CURRENT_BRANCH"]=$((count + 1))
            fi
        fi
    fi

done < "$LOG_FILE"

# A log that failed before any branch began still needs a durable record in
# both files. It is marked NOT_RUN/FAIL, never fabricated as a branch result.
if [[ "${#BRANCHES[@]}" -eq 0 ]]; then
    BRANCHES+=("RUN_NOT_STARTED")
    BRANCH_SEEN["RUN_NOT_STARTED"]=1
    EXPECTED_SHA["RUN_NOT_STARTED"]=""
    ACTUAL_SHA["RUN_NOT_STARTED"]=""
    ALL_STAGES["RUN_NOT_STARTED"]="FAIL"
    FAILURE_COUNTS["RUN_NOT_STARTED"]="1"
    FINAL_STATUS["RUN_NOT_STARTED"]="FAIL"
    FINAL_SHA["RUN_NOT_STARTED"]="not-tested"
    BRANCH_EXIT["RUN_NOT_STARTED"]="$TEST_EXIT"
    STAGE_LINES["RUN_NOT_STARTED"]=$'STAGE_VM_TEST_COMMAND=FAIL\nSTAGE_VM_TEST_COMMAND_DETAIL=no_branch_section_in_log\n'
    DIAGNOSTICS["RUN_NOT_STARTED"]="No branch section was found in the retained VM log."$'\n'
fi

# Prepare records in memory. Main is shared; worker branches are strictly
# routed by prefix and never copied to the other worker's report.
W1_RECORDS="$LOCAL_DIR/new-w1-records.txt"
W2_RECORDS="$LOCAL_DIR/new-w2-records.txt"
: > "$W1_RECORDS"
: > "$W2_RECORDS"

write_record() {
    local file="$1"
    local report_worker="$2"
    local branch="$3"
    local final_status="${FINAL_STATUS[$branch]:-FAIL}"
    local final_sha="${FINAL_SHA[$branch]:-not-tested}"
    local expected="${EXPECTED_SHA[$branch]:-}"
    local actual="${ACTUAL_SHA[$branch]:-}"
    local all_stage_status="${ALL_STAGES[$branch]:-NOT_REPORTED}"
    local failures="${FAILURE_COUNTS[$branch]:-unknown}"
    local branch_exit="${BRANCH_EXIT[$branch]:-unknown}"
    local mismatch=0

    if [[ "$final_status" == "PASS" ]]; then
        if [[ "$all_stage_status" != "PASS" || ! "$expected" =~ ^[0-9a-fA-F]{40}$ || "$expected" != "$actual" || "$final_sha" != "$actual" ]]; then
            final_status="FAIL"
            mismatch=1
        fi
    fi

    {
        printf '%s\n' '============================================================'
        printf 'RUN_ID=%s\n' "$RUN_ID"
        printf 'UTC_TIMESTAMP=%s\n' "$UTC_TIMESTAMP"
        printf 'REPORT_WORKER=%s\n' "$report_worker"
        printf 'VM_COMMAND=%s\n' "$SAFE_VM_COMMAND"
        printf 'INVOCATION_MAIN_SHA=%s\n' "$MAIN_SHA"
        printf 'PRECHECK_STATUS=%s\n' "$PRECHECK_STATUS"
        printf '%s' "$PRECHECK_LINES"
        printf 'VM_TEST_EXIT_STATUS=%s\n' "$TEST_EXIT"
        printf 'VM_ALL_BRANCHES_STATUS=%s\n' "$VM_ALL_BRANCHES_STATUS"
        printf 'BRANCH=%s\n' "$branch"
        printf 'EXPECTED_SHA=%s\n' "${expected:-not-reported}"
        printf 'ACTUAL_SHA=%s\n' "${actual:-not-reported}"
        printf 'FINAL_BRANCH_RESULT=%s\n' "$final_status"
        printf 'BRANCH_RUNNER_EXIT_STATUS=%s\n' "$branch_exit"
        printf 'ALL_STAGES=%s\n' "$all_stage_status"
        printf 'STAGE_FAILURE_COUNT=%s\n' "$failures"
        if [[ "$mismatch" -eq 1 ]]; then
            printf '%s\n' 'PUBLISHER_GUARD=PASS_SUMMARY_DOWNGRADED_DUE_TO_MISSING_OR_MISMATCHED_STAGE_REF'
        fi
        printf '%s' "${STAGE_LINES[$branch]:-STAGE_RECORD=UNAVAILABLE$'\n'}"
        if [[ -n "${DIAGNOSTICS[$branch]:-}" ]]; then
            printf '%s\n' 'DIAGNOSTICS_BEGIN'
            printf '%s' "${DIAGNOSTICS[$branch]}"
            printf '%s\n' 'DIAGNOSTICS_END'
        else
            printf '%s\n' 'DIAGNOSTICS=none_selected_from_log'
        fi
        printf '%s\n' '============================================================'
        printf '\n'
    } >> "$file"
}

for branch in "${BRANCHES[@]}"; do
    case "$branch" in
        main)
            write_record "$W1_RECORDS" W1 "$branch"
            write_record "$W2_RECORDS" W2 "$branch"
            ;;
        w1/*)
            write_record "$W1_RECORDS" W1 "$branch"
            ;;
        w2/*)
            write_record "$W2_RECORDS" W2 "$branch"
            ;;
        RUN_NOT_STARTED)
            write_record "$W1_RECORDS" W1 "$branch"
            write_record "$W2_RECORDS" W2 "$branch"
            ;;
        *)
            # Other branch namespaces are deliberately excluded from both
            # worker reports; they cannot be misattributed by the publisher.
            ;;
    esac
done

# Keep a local fallback before the first network operation. If remote fetch,
# commit or push fails, these two files and the full log remain available.
cp -- "$W1_RECORDS" "$LOCAL_DIR/VM Results W1.txt"
cp -- "$W2_RECORDS" "$LOCAL_DIR/VM Results W2.txt"
printf 'LOCAL_REPORT_DIR=%s\n' "$LOCAL_DIR"
printf 'LOCAL_VM_LOG=%s/vm_test.log\n' "$LOCAL_DIR"

if ! git -C "$REPO_ROOT" remote get-url origin >/dev/null 2>&1; then
    printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\n'
    printf 'RESULTS_PUBLISH_DETAIL=origin_remote_unavailable\n'
    printf 'LOCAL_REPORT_DIR=%s\n' "$LOCAL_DIR"
    exit 1
fi

MAX_ATTEMPTS="${VM_RESULTS_MAX_PUSH_ATTEMPTS:-3}"
if [[ ! "$MAX_ATTEMPTS" =~ ^[1-5]$ ]]; then
    MAX_ATTEMPTS=3
fi

PUBLISH_STATUS="FAIL_LOCAL_REPORT_RETAINED"
PUBLISH_DETAIL="push_not_attempted"
PUBLISH_COMMIT=""
ATTEMPT=1

while [[ "$ATTEMPT" -le "$MAX_ATTEMPTS" ]]; do
    FETCH_OUTPUT="$(git -C "$REPO_ROOT" fetch --no-tags origin refs/heads/vm-results:refs/remotes/origin/vm-results 2>&1)"
    FETCH_EXIT=$?
    if [[ "$FETCH_EXIT" -ne 0 ]]; then
        PUBLISH_DETAIL="fetch_vm_results_failed"
        break
    fi

    REMOTE_HEAD="$(git -C "$REPO_ROOT" rev-parse --verify refs/remotes/origin/vm-results 2>/dev/null)"
    ADVERTISED_HEAD="$(git -C "$REPO_ROOT" ls-remote --heads origin refs/heads/vm-results 2>/dev/null | awk 'NR == 1 {print $1}')"
    if [[ -z "$REMOTE_HEAD" || "$REMOTE_HEAD" != "$ADVERTISED_HEAD" ]]; then
        PUBLISH_DETAIL="vm_results_remote_ref_missing_or_moved_during_fetch"
        ATTEMPT=$((ATTEMPT + 1))
        continue
    fi

    WORKTREE_DIR="$(mktemp -d "${TMPDIR:-/tmp}/vm-results-publish.XXXXXX")"
    rmdir "$WORKTREE_DIR" 2>/dev/null || true
    if ! git -C "$REPO_ROOT" worktree add --detach "$WORKTREE_DIR" "$REMOTE_HEAD" >/dev/null 2>&1; then
        PUBLISH_DETAIL="could_not_create_detached_vm_results_worktree"
        break
    fi

    if [[ ! -f "$WORKTREE_DIR/VM Results W1.txt" || ! -f "$WORKTREE_DIR/VM Results W2.txt" ]]; then
        PUBLISH_DETAIL="vm_results_branch_missing_required_report_file"
        git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_DIR" >/dev/null 2>&1 || true
        break
    fi

    # Append in the fetched worktree. Re-fetch/rebuild on a non-fast-forward
    # retry so concurrent reports are preserved and our run is appended once.
    cat -- "$W1_RECORDS" >> "$WORKTREE_DIR/VM Results W1.txt"
    cat -- "$W2_RECORDS" >> "$WORKTREE_DIR/VM Results W2.txt"
    cp -- "$WORKTREE_DIR/VM Results W1.txt" "$LOCAL_DIR/VM Results W1.txt"
    cp -- "$WORKTREE_DIR/VM Results W2.txt" "$LOCAL_DIR/VM Results W2.txt"

    if ! git -C "$WORKTREE_DIR" add -- 'VM Results W1.txt' 'VM Results W2.txt'; then
        PUBLISH_DETAIL="git_add_failed_for_report_files"
        git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_DIR" >/dev/null 2>&1 || true
        break
    fi
    COMMIT_OUTPUT="$(git -C "$WORKTREE_DIR" commit -m "chore(vm-results): append $UTC_TIMESTAMP run $RUN_ID" 2>&1)"
    COMMIT_EXIT=$?
    if [[ "$COMMIT_EXIT" -ne 0 ]]; then
        PUBLISH_DETAIL="git_commit_failed:$(printf '%s' "$COMMIT_OUTPUT" | sed -E 's#(https?://)[^/@[:space:]]+@#\1[REDACTED]@#g' | tail -n 2 | tr '\n' ' ' | cut -c1-300)"
        git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_DIR" >/dev/null 2>&1 || true
        break
    fi
    CANDIDATE_COMMIT="$(git -C "$WORKTREE_DIR" rev-parse HEAD)"

    PUSH_OUTPUT="$(git -C "$WORKTREE_DIR" push origin HEAD:refs/heads/vm-results 2>&1)"
    PUSH_EXIT=$?
    if [[ "$PUSH_EXIT" -eq 0 ]]; then
        PUBLISH_STATUS="PASS"
        PUBLISH_DETAIL="published_both_worker_reports_in_one_commit"
        PUBLISH_COMMIT="$CANDIDATE_COMMIT"
        if ! git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_DIR" >/dev/null 2>&1; then
            printf 'RESULTS_PUBLISH_CLEANUP=FAIL_TEMP_WORKTREE_REMAINS:%s\n' "$WORKTREE_DIR"
        fi
        break
    fi

    PUSH_SUMMARY="$(printf '%s' "$PUSH_OUTPUT" | sed -E 's#(https?://)[^/@[:space:]]+@#\1[REDACTED]@#g' | tail -n 4 | tr '\n' ' ' | cut -c1-400)"
    git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_DIR" >/dev/null 2>&1 || true
    if [[ "$PUSH_OUTPUT" =~ [Nn]on-fast-forward|[Ff]etch[[:space:]]+first|[Ss]tale[[:space:]]+info|[Ff]ailed[[:space:]]+to[[:space:]]+update[[:space:]]+ref ]]; then
        PUBLISH_DETAIL="remote_vm_results_head_moved_retry_${ATTEMPT}:$PUSH_SUMMARY"
        ATTEMPT=$((ATTEMPT + 1))
        continue
    fi
    PUBLISH_DETAIL="git_push_failed:$PUSH_SUMMARY"
    break
done

if [[ "$PUBLISH_STATUS" == "PASS" ]]; then
    printf 'RESULTS_PUBLISH=PASS\n'
    printf 'RESULTS_PUBLISH_COMMIT=%s\n' "$PUBLISH_COMMIT"
    printf 'RESULTS_PUBLISH_DETAIL=%s\n' "$PUBLISH_DETAIL"
    printf 'LOCAL_REPORT_DIR=%s\n' "$LOCAL_DIR"
    exit 0
fi

printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\n'
printf 'RESULTS_PUBLISH_DETAIL=%s\n' "$PUBLISH_DETAIL"
printf 'LOCAL_REPORT_DIR=%s\n' "$LOCAL_DIR"
printf 'LOCAL_VM_LOG=%s/vm_test.log\n' "$LOCAL_DIR"
exit 1
\n'
        continue
    fi

    [[ -n "$CURRENT_BRANCH" ]] || continue

    if [[ "$line" =~ ^EXPECTED=([0-9a-fA-F]{40})$ ]]; then
        EXPECTED_SHA["$CURRENT_BRANCH"]="${BASH_REMATCH[1]}"
        continue
    fi
    if [[ "$line" =~ ^ACTUAL=([0-9a-fA-F]{40})$ ]]; then
        ACTUAL_SHA["$CURRENT_BRANCH"]="${BASH_REMATCH[1]}"
        continue
    fi
    if [[ "$line" =~ ^ALL_STAGES=(PASS|FAIL)$ ]]; then
        ALL_STAGES["$CURRENT_BRANCH"]="${BASH_REMATCH[1]}"
        continue
    fi
    if [[ "$line" =~ ^STAGE_FAILURE_COUNT=([0-9]+)$ ]]; then
        FAILURE_COUNTS["$CURRENT_BRANCH"]="${BASH_REMATCH[1]}"
        continue
    fi
    if [[ "$line" =~ ^RUN_STAGE=([A-Z0-9_]+)[[:space:]]COMMAND= ]]; then
        ACTIVE_STAGE="${BASH_REMATCH[1]}"
        continue
    fi
    if [[ "$line" =~ ^(STAGE_[A-Z0-9_]+)=(PASS|FAIL|SKIP)$ ]]; then
        STAGE_LINES["$CURRENT_BRANCH"]+="$line"$'\n'
        if [[ "$ACTIVE_STAGE" == "${BASH_REMATCH[1]#STAGE_}" ]]; then
            ACTIVE_STAGE=""
        fi
        continue
    fi
    if [[ "$line" =~ ^(STAGE_[A-Z0-9_]+_DETAIL)=([^[:cntrl:]]*)$ ]]; then
        STAGE_LINES["$CURRENT_BRANCH"]+="${BASH_REMATCH[1]}=${BASH_REMATCH[2]}"$'\n'
        continue
    fi

    if [[ -n "$ACTIVE_STAGE" ]]; then
        if [[ "$line" =~ ^(src|tests|scripts)/[A-Za-z0-9_./-]+:[0-9]+(:[0-9]+)?:[[:space:]] ]] ||
           [[ "$line" =~ ^(ERROR|FAILED|E[[:space:]])[[:space:]] ]] ||
           [[ "$line" =~ ^(=+ short test summary info =+|=+ warnings summary =+) ]]; then
            count="${DIAGNOSTIC_COUNTS[$CURRENT_BRANCH]:-0}"
            if [[ "$count" -lt 180 ]]; then
                DIAGNOSTICS["$CURRENT_BRANCH"]+="$(safe_diagnostic "$line")"$'\n'
                DIAGNOSTIC_COUNTS["$CURRENT_BRANCH"]=$((count + 1))
            fi
        fi
    fi

done < "$LOG_FILE"

# A log that failed before any branch began still needs a durable record in
# both files. It is marked NOT_RUN/FAIL, never fabricated as a branch result.
if [[ "${#BRANCHES[@]}" -eq 0 ]]; then
    BRANCHES+=("RUN_NOT_STARTED")
    BRANCH_SEEN["RUN_NOT_STARTED"]=1
    EXPECTED_SHA["RUN_NOT_STARTED"]=""
    ACTUAL_SHA["RUN_NOT_STARTED"]=""
    ALL_STAGES["RUN_NOT_STARTED"]="FAIL"
    FAILURE_COUNTS["RUN_NOT_STARTED"]="1"
    FINAL_STATUS["RUN_NOT_STARTED"]="FAIL"
    FINAL_SHA["RUN_NOT_STARTED"]="not-tested"
    BRANCH_EXIT["RUN_NOT_STARTED"]="$TEST_EXIT"
    STAGE_LINES["RUN_NOT_STARTED"]=$'STAGE_VM_TEST_COMMAND=FAIL\nSTAGE_VM_TEST_COMMAND_DETAIL=no_branch_section_in_log\n'
    DIAGNOSTICS["RUN_NOT_STARTED"]="No branch section was found in the retained VM log."$'\n'
fi

# Prepare records in memory. Main is shared; worker branches are strictly
# routed by prefix and never copied to the other worker's report.
W1_RECORDS="$LOCAL_DIR/new-w1-records.txt"
W2_RECORDS="$LOCAL_DIR/new-w2-records.txt"
: > "$W1_RECORDS"
: > "$W2_RECORDS"

write_record() {
    local file="$1"
    local report_worker="$2"
    local branch="$3"
    local final_status="${FINAL_STATUS[$branch]:-FAIL}"
    local final_sha="${FINAL_SHA[$branch]:-not-tested}"
    local expected="${EXPECTED_SHA[$branch]:-}"
    local actual="${ACTUAL_SHA[$branch]:-}"
    local all_stage_status="${ALL_STAGES[$branch]:-NOT_REPORTED}"
    local failures="${FAILURE_COUNTS[$branch]:-unknown}"
    local branch_exit="${BRANCH_EXIT[$branch]:-unknown}"
    local mismatch=0

    if [[ "$final_status" == "PASS" ]]; then
        if [[ "$all_stage_status" != "PASS" || ! "$expected" =~ ^[0-9a-fA-F]{40}$ || "$expected" != "$actual" || "$final_sha" != "$actual" ]]; then
            final_status="FAIL"
            mismatch=1
        fi
    fi

    {
        printf '%s\n' '============================================================'
        printf 'RUN_ID=%s\n' "$RUN_ID"
        printf 'UTC_TIMESTAMP=%s\n' "$UTC_TIMESTAMP"
        printf 'REPORT_WORKER=%s\n' "$report_worker"
        printf 'VM_COMMAND=%s\n' "$SAFE_VM_COMMAND"
        printf 'INVOCATION_MAIN_SHA=%s\n' "$MAIN_SHA"
        printf 'PRECHECK_STATUS=%s\n' "$PRECHECK_STATUS"
        printf 'VM_TEST_EXIT_STATUS=%s\n' "$TEST_EXIT"
        printf 'VM_ALL_BRANCHES_STATUS=%s\n' "$VM_ALL_BRANCHES_STATUS"
        printf 'BRANCH=%s\n' "$branch"
        printf 'EXPECTED_SHA=%s\n' "${expected:-not-reported}"
        printf 'ACTUAL_SHA=%s\n' "${actual:-not-reported}"
        printf 'FINAL_BRANCH_RESULT=%s\n' "$final_status"
        printf 'BRANCH_RUNNER_EXIT_STATUS=%s\n' "$branch_exit"
        printf 'ALL_STAGES=%s\n' "$all_stage_status"
        printf 'STAGE_FAILURE_COUNT=%s\n' "$failures"
        if [[ "$mismatch" -eq 1 ]]; then
            printf '%s\n' 'PUBLISHER_GUARD=PASS_SUMMARY_DOWNGRADED_DUE_TO_MISSING_OR_MISMATCHED_STAGE_REF'
        fi
        printf '%s' "${STAGE_LINES[$branch]:-STAGE_RECORD=UNAVAILABLE$'\n'}"
        if [[ -n "${DIAGNOSTICS[$branch]:-}" ]]; then
            printf '%s\n' 'DIAGNOSTICS_BEGIN'
            printf '%s' "${DIAGNOSTICS[$branch]}"
            printf '%s\n' 'DIAGNOSTICS_END'
        else
            printf '%s\n' 'DIAGNOSTICS=none_selected_from_log'
        fi
        printf '%s\n' '============================================================'
        printf '\n'
    } >> "$file"
}

for branch in "${BRANCHES[@]}"; do
    case "$branch" in
        main)
            write_record "$W1_RECORDS" W1 "$branch"
            write_record "$W2_RECORDS" W2 "$branch"
            ;;
        w1/*)
            write_record "$W1_RECORDS" W1 "$branch"
            ;;
        w2/*)
            write_record "$W2_RECORDS" W2 "$branch"
            ;;
        RUN_NOT_STARTED)
            write_record "$W1_RECORDS" W1 "$branch"
            write_record "$W2_RECORDS" W2 "$branch"
            ;;
        *)
            # Other branch namespaces are deliberately excluded from both
            # worker reports; they cannot be misattributed by the publisher.
            ;;
    esac
done

# Keep a local fallback before the first network operation. If remote fetch,
# commit or push fails, these two files and the full log remain available.
cp -- "$W1_RECORDS" "$LOCAL_DIR/VM Results W1.txt"
cp -- "$W2_RECORDS" "$LOCAL_DIR/VM Results W2.txt"
printf 'LOCAL_REPORT_DIR=%s\n' "$LOCAL_DIR"
printf 'LOCAL_VM_LOG=%s/vm_test.log\n' "$LOCAL_DIR"

if ! git -C "$REPO_ROOT" remote get-url origin >/dev/null 2>&1; then
    printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\n'
    printf 'RESULTS_PUBLISH_DETAIL=origin_remote_unavailable\n'
    printf 'LOCAL_REPORT_DIR=%s\n' "$LOCAL_DIR"
    exit 1
fi

MAX_ATTEMPTS="${VM_RESULTS_MAX_PUSH_ATTEMPTS:-3}"
if [[ ! "$MAX_ATTEMPTS" =~ ^[1-5]$ ]]; then
    MAX_ATTEMPTS=3
fi

PUBLISH_STATUS="FAIL_LOCAL_REPORT_RETAINED"
PUBLISH_DETAIL="push_not_attempted"
PUBLISH_COMMIT=""
ATTEMPT=1

while [[ "$ATTEMPT" -le "$MAX_ATTEMPTS" ]]; do
    FETCH_OUTPUT="$(git -C "$REPO_ROOT" fetch --no-tags origin refs/heads/vm-results:refs/remotes/origin/vm-results 2>&1)"
    FETCH_EXIT=$?
    if [[ "$FETCH_EXIT" -ne 0 ]]; then
        PUBLISH_DETAIL="fetch_vm_results_failed"
        break
    fi

    REMOTE_HEAD="$(git -C "$REPO_ROOT" rev-parse --verify refs/remotes/origin/vm-results 2>/dev/null)"
    ADVERTISED_HEAD="$(git -C "$REPO_ROOT" ls-remote --heads origin refs/heads/vm-results 2>/dev/null | awk 'NR == 1 {print $1}')"
    if [[ -z "$REMOTE_HEAD" || "$REMOTE_HEAD" != "$ADVERTISED_HEAD" ]]; then
        PUBLISH_DETAIL="vm_results_remote_ref_missing_or_moved_during_fetch"
        ATTEMPT=$((ATTEMPT + 1))
        continue
    fi

    WORKTREE_DIR="$(mktemp -d "${TMPDIR:-/tmp}/vm-results-publish.XXXXXX")"
    rmdir "$WORKTREE_DIR" 2>/dev/null || true
    if ! git -C "$REPO_ROOT" worktree add --detach "$WORKTREE_DIR" "$REMOTE_HEAD" >/dev/null 2>&1; then
        PUBLISH_DETAIL="could_not_create_detached_vm_results_worktree"
        break
    fi

    if [[ ! -f "$WORKTREE_DIR/VM Results W1.txt" || ! -f "$WORKTREE_DIR/VM Results W2.txt" ]]; then
        PUBLISH_DETAIL="vm_results_branch_missing_required_report_file"
        git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_DIR" >/dev/null 2>&1 || true
        break
    fi

    # Append in the fetched worktree. Re-fetch/rebuild on a non-fast-forward
    # retry so concurrent reports are preserved and our run is appended once.
    cat -- "$W1_RECORDS" >> "$WORKTREE_DIR/VM Results W1.txt"
    cat -- "$W2_RECORDS" >> "$WORKTREE_DIR/VM Results W2.txt"
    cp -- "$WORKTREE_DIR/VM Results W1.txt" "$LOCAL_DIR/VM Results W1.txt"
    cp -- "$WORKTREE_DIR/VM Results W2.txt" "$LOCAL_DIR/VM Results W2.txt"

    if ! git -C "$WORKTREE_DIR" add -- 'VM Results W1.txt' 'VM Results W2.txt'; then
        PUBLISH_DETAIL="git_add_failed_for_report_files"
        git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_DIR" >/dev/null 2>&1 || true
        break
    fi
    COMMIT_OUTPUT="$(git -C "$WORKTREE_DIR" commit -m "chore(vm-results): append $UTC_TIMESTAMP run $RUN_ID" 2>&1)"
    COMMIT_EXIT=$?
    if [[ "$COMMIT_EXIT" -ne 0 ]]; then
        PUBLISH_DETAIL="git_commit_failed:$(printf '%s' "$COMMIT_OUTPUT" | sed -E 's#(https?://)[^/@[:space:]]+@#\1[REDACTED]@#g' | tail -n 2 | tr '\n' ' ' | cut -c1-300)"
        git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_DIR" >/dev/null 2>&1 || true
        break
    fi
    CANDIDATE_COMMIT="$(git -C "$WORKTREE_DIR" rev-parse HEAD)"

    PUSH_OUTPUT="$(git -C "$WORKTREE_DIR" push origin HEAD:refs/heads/vm-results 2>&1)"
    PUSH_EXIT=$?
    if [[ "$PUSH_EXIT" -eq 0 ]]; then
        PUBLISH_STATUS="PASS"
        PUBLISH_DETAIL="published_both_worker_reports_in_one_commit"
        PUBLISH_COMMIT="$CANDIDATE_COMMIT"
        if ! git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_DIR" >/dev/null 2>&1; then
            printf 'RESULTS_PUBLISH_CLEANUP=FAIL_TEMP_WORKTREE_REMAINS:%s\n' "$WORKTREE_DIR"
        fi
        break
    fi

    PUSH_SUMMARY="$(printf '%s' "$PUSH_OUTPUT" | sed -E 's#(https?://)[^/@[:space:]]+@#\1[REDACTED]@#g' | tail -n 4 | tr '\n' ' ' | cut -c1-400)"
    git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_DIR" >/dev/null 2>&1 || true
    if [[ "$PUSH_OUTPUT" =~ [Nn]on-fast-forward|[Ff]etch[[:space:]]+first|[Ss]tale[[:space:]]+info|[Ff]ailed[[:space:]]+to[[:space:]]+update[[:space:]]+ref ]]; then
        PUBLISH_DETAIL="remote_vm_results_head_moved_retry_${ATTEMPT}:$PUSH_SUMMARY"
        ATTEMPT=$((ATTEMPT + 1))
        continue
    fi
    PUBLISH_DETAIL="git_push_failed:$PUSH_SUMMARY"
    break
done

if [[ "$PUBLISH_STATUS" == "PASS" ]]; then
    printf 'RESULTS_PUBLISH=PASS\n'
    printf 'RESULTS_PUBLISH_COMMIT=%s\n' "$PUBLISH_COMMIT"
    printf 'RESULTS_PUBLISH_DETAIL=%s\n' "$PUBLISH_DETAIL"
    printf 'LOCAL_REPORT_DIR=%s\n' "$LOCAL_DIR"
    exit 0
fi

printf 'RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED\n'
printf 'RESULTS_PUBLISH_DETAIL=%s\n' "$PUBLISH_DETAIL"
printf 'LOCAL_REPORT_DIR=%s\n' "$LOCAL_DIR"
printf 'LOCAL_VM_LOG=%s/vm_test.log\n' "$LOCAL_DIR"
exit 1
