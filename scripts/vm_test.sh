#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'USAGE'
Usage:
  bash scripts/vm_test.sh [--no-merge] <branch> [<branch> ...]

Runs the repository's full VMware quality suite on each exact remote branch.
By default, a green money-path PR is merged with --squash only when its
Worker 2 review record ends with "VERDICT: APPROVED".

--no-merge  Run validation only. Do not call GitHub CLI merge or delete branches.
USAGE
}

no_merge=0
if [[ "${1:-}" == "--no-merge" ]]; then
    no_merge=1
    shift
fi

if [[ "$#" -eq 0 ]]; then
    usage >&2
    exit 2
fi

if ! command -v git >/dev/null 2>&1; then
    echo "ERROR: git is required." >&2
    exit 127
fi

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT"

GIT_HELPERS="$REPO_ROOT/scripts/vm_test_git_helpers.sh"
if [[ ! -f "$GIT_HELPERS" ]]; then
    echo "ERROR: exact-ref Git helper is missing: $GIT_HELPERS" >&2
    exit 1
fi
# shellcheck source=scripts/vm_test_git_helpers.sh
source "$GIT_HELPERS"

if ! git diff --quiet || ! git diff --cached --quiet; then
    echo "ERROR: tracked working-tree changes exist. Commit them through a PR or stop before switching branches." >&2
    echo "No reset, stash, clean or checkout overwrite was attempted." >&2
    exit 1
fi

if [[ ! -f "$REPO_ROOT/scripts/run_tests.sh" ]]; then
    echo "ERROR: scripts/run_tests.sh is missing from the invocation branch." >&2
    exit 1
fi

# Preserve the test runner while switching among task branches that may not
# yet contain this helper. Only this private temporary directory is removed.
TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/crypto-ai-trader-vm-test.XXXXXX")"
trap 'rm -rf "$TEMP_DIR"' EXIT
RUN_TESTS_COPY="$TEMP_DIR/run_tests.sh"
CLEANUP_COPY="$TEMP_DIR/cleanup_branches.sh"
cp "$REPO_ROOT/scripts/run_tests.sh" "$RUN_TESTS_COPY"
cp "$REPO_ROOT/scripts/cleanup_branches.sh" "$CLEANUP_COPY"
chmod u+x "$RUN_TESTS_COPY" "$CLEANUP_COPY"

REPO_SLUG=""
if [[ "$no_merge" -eq 0 ]]; then
    if ! command -v gh >/dev/null 2>&1; then
        echo "ERROR: gh (GitHub CLI) is required for merge mode. Use --no-merge to validate only." >&2
        exit 127
    fi

    ORIGIN_URL="$(git remote get-url origin)"
    case "$ORIGIN_URL" in
        https://github.com/*)
            REPO_SLUG="${ORIGIN_URL#https://github.com/}"
            ;;
        git@github.com:*)
            REPO_SLUG="${ORIGIN_URL#git@github.com:}"
            ;;
        ssh://git@github.com/*)
            REPO_SLUG="${ORIGIN_URL#ssh://git@github.com/}"
            ;;
        *)
            echo "ERROR: origin is not a supported GitHub URL: $ORIGIN_URL" >&2
            exit 1
            ;;
    esac
    REPO_SLUG="${REPO_SLUG%.git}"
fi

failed=0

for branch in "$@"; do
    echo
    echo "===== $branch ====="

    if [[ "$branch" == "main" ]] || ! git check-ref-format --branch "$branch" >/dev/null 2>&1; then
        echo "FAIL: invalid task branch: $branch"
        failed=1
        continue
    fi

    if ! remote_head="$(fetch_exact_remote_branch "$branch")"; then
        echo "FAIL: remote branch origin/$branch could not be fetched to its exact tracking ref."
        failed=1
        continue
    fi

    pr_number=""
    if [[ "$no_merge" -eq 0 ]]; then
        pr_number="$(gh pr list --repo "$REPO_SLUG" --state open --head "$branch" --json number --jq 'if length == 1 then .[0].number else empty end')"
        if [[ -z "$pr_number" ]]; then
            echo "FAIL: expected exactly one open PR for $branch."
            failed=1
            continue
        fi

        base_branch="$(gh pr view "$pr_number" --repo "$REPO_SLUG" --json baseRefName --jq '.baseRefName')"
        if [[ "$base_branch" != "main" ]]; then
            echo "FAIL: PR #$pr_number targets '$base_branch', not main."
            failed=1
            continue
        fi

        labels="$(gh pr view "$pr_number" --repo "$REPO_SLUG" --json labels --jq '[.labels[].name] | join("\n")')"
        if grep -Fxq "money-path" <<< "$labels"; then
            review_path="docs/coordination/reviews/${branch//\//-}.md"
            review_content=""
            if git cat-file -e "origin/main:$review_path" 2>/dev/null; then
                review_content="$(git show "origin/main:$review_path")"
            elif git cat-file -e "origin/$branch:$review_path" 2>/dev/null; then
                review_content="$(git show "origin/$branch:$review_path")"
            fi

            last_review_line="$(awk 'NF {last=$0} END {print last}' <<< "$review_content")"
            if [[ "$last_review_line" != "VERDICT: APPROVED" ]]; then
                echo "FAIL: money-path PR #$pr_number requires $review_path ending with 'VERDICT: APPROVED'."
                failed=1
                continue
            fi
        fi
    fi

    if git show-ref --verify --quiet "refs/heads/$branch"; then
        if ! git switch "$branch"; then
            echo "FAIL: could not switch to local branch $branch; local files were not cleaned or reset."
            failed=1
            continue
        fi
    else
        if ! git switch --track -c "$branch" "refs/remotes/origin/$branch"; then
            echo "FAIL: could not create local tracking branch $branch; local files were not cleaned or reset."
            failed=1
            continue
        fi
    fi

    if ! fast_forward_to_exact_remote_head "$remote_head"; then
        echo "FAIL: branch could not be fast-forwarded to origin/$branch at $remote_head."
        failed=1
        continue
    fi

    actual_head="$(git rev-parse HEAD)"
    remote_head="$(git rev-parse "origin/$branch")"
    echo "EXPECTED=$remote_head"
    echo "ACTUAL=$actual_head"
    if [[ "$actual_head" != "$remote_head" ]]; then
        echo "FAIL: checked-out head does not match the fetched remote branch."
        failed=1
        continue
    fi

    log_file="$TEMP_DIR/${branch//\//-}.log"
    set +e
    REPO_ROOT="$REPO_ROOT" bash "$RUN_TESTS_COPY" 2>&1 | tee "$log_file"
    test_exit="${PIPESTATUS[0]}"
    set -e

    if [[ "$test_exit" -ne 0 ]]; then
        echo "FAIL: $branch at $actual_head (exit $test_exit). Last 30 output lines:"
        tail -n 30 "$log_file"
        failed=1
        continue
    fi

    echo "PASS: $branch at $actual_head"

    if [[ "$no_merge" -eq 1 ]]; then
        continue
    fi

    if ! gh pr merge "$pr_number" --repo "$REPO_SLUG" --squash --delete-branch --match-head-commit "$actual_head"; then
        echo "FAIL: tests passed, but GitHub did not merge the exact tested head $actual_head for PR #$pr_number. The branch was not locally deleted."
        failed=1
        continue
    fi

    pr_state="$(gh pr view "$pr_number" --repo "$REPO_SLUG" --json state --jq '.state')"
    if [[ "$pr_state" != "MERGED" ]]; then
        echo "FAIL: GitHub did not report PR #$pr_number as MERGED. The local branch was not deleted."
        failed=1
        continue
    fi

    if git show-ref --verify --quiet refs/heads/main; then
        git switch main
    else
        git switch --track -c main origin/main
    fi
    git pull --ff-only origin main
    if git show-ref --verify --quiet "refs/heads/$branch"; then
        git branch -D "$branch"
    fi
    echo "MERGED: PR #$pr_number; local branch $branch deleted after GitHub confirmed merge."
done

echo
echo "===== Branch cleanup ====="
set +e
if [[ "$no_merge" -eq 1 ]]; then
    echo "Validation-only mode: cleanup is dry-run; no branches will be deleted."
    REPO_ROOT="$REPO_ROOT" bash "$CLEANUP_COPY" --dry-run
else
    REPO_ROOT="$REPO_ROOT" bash "$CLEANUP_COPY"
fi
cleanup_exit="$?"
set -e
if [[ "$cleanup_exit" -ne 0 ]]; then
    echo "FAIL: branch cleanup exited with status $cleanup_exit."
    failed=1
fi

echo
echo "FINAL_STATUS:"
git status --short --branch
if [[ "$failed" -eq 0 ]]; then
    echo "ALL_BRANCHES=PASS"
else
    echo "ALL_BRANCHES=FAIL"
fi
exit "$failed"
