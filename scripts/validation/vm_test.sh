#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'USAGE'
Usage:
  bash scripts/vm_test.sh [--no-merge] <branch> [<branch> ...]

Runs the repository's full VMware quality suite on each exact remote branch.
Each branch is tested in a temporary detached Git worktree so the owner's
checkout, untracked files, and active branch are not overwritten.
By default, a green money-path PR is merged with --squash only when its
independent review record ends with "VERDICT: APPROVED".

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
    echo "ERROR: git is required."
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
    echo "ERROR: tracked working-tree changes exist. Commit them through a PR or stop before validation." >&2
    echo "No reset, stash, clean or checkout overwrite was attempted." >&2
    exit 1
fi

if [[ ! -f "$REPO_ROOT/scripts/run_tests.sh" || ! -f "$REPO_ROOT/scripts/cleanup_branches.sh" ]]; then
    echo "ERROR: the test runner or cleanup helper is missing from the invocation branch." >&2
    exit 1
fi

# Preserve the owner's existing interpreter and tools while tests run from
# an isolated worktree that deliberately contains no .env or local data.
TEST_PATH="$PATH"
if [[ -x "$REPO_ROOT/.venv/bin/python" ]]; then
    TEST_PATH="$REPO_ROOT/.venv/bin:$TEST_PATH"
fi
export TEST_PATH

TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/crypto-ai-trader-vm-test.XXXXXX")"
WORKTREE_ROOT="$TEMP_DIR/worktrees"
mkdir -p "$WORKTREE_ROOT" "$TEMP_DIR/home"
CLEANUP_COPY="$TEMP_DIR/cleanup_branches.sh"
cp "$REPO_ROOT/scripts/cleanup_branches.sh" "$CLEANUP_COPY"
chmod u+x "$CLEANUP_COPY"

WORKTREES=()
cleanup_temp() {
    local worktree
    for worktree in "${WORKTREES[@]}"; do
        if [[ -d "$worktree" ]]; then
            git -C "$REPO_ROOT" worktree remove --force "$worktree" >/dev/null 2>&1 || true
        fi
    done
    # Remove only worktrees created by this invocation; do not prune
    # unrelated stale registrations belonging to the owner's other worktrees.
    rm -rf "$TEMP_DIR"
}
trap cleanup_temp EXIT

remove_test_worktree() {
    local worktree="$1"
    if [[ -d "$worktree" ]]; then
        git -C "$REPO_ROOT" worktree remove --force "$worktree"
    fi
}

REPO_SLUG=""
if [[ "$no_merge" -eq 0 ]]; then
    if ! git fetch origin main; then
        echo "ERROR: could not refresh origin/main before checking merge/review gates." >&2
        exit 1
    fi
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
SUMMARY_LINES=()

for branch in "$@"; do
    echo
    echo "===== $branch ====="

    if ! vm_test_branch_is_valid "$branch" "$no_merge"; then
        echo "FAIL: invalid task branch: $branch"
        failed=1
        SUMMARY_LINES+=("FAIL: $branch at not-tested")
        continue
    fi

    if ! remote_head="$(fetch_exact_remote_branch "$branch")"; then
        echo "FAIL: could not fetch exact remote branch origin/$branch."
        failed=1
        SUMMARY_LINES+=("FAIL: $branch at not-tested")
        continue
    fi

    advertised_head="$(git ls-remote --heads origin "refs/heads/$branch" | awk 'NR == 1 {print $1}')"
    if [[ -z "$remote_head" || "$remote_head" != "$advertised_head" ]]; then
        echo "FAIL: origin/$branch moved during fetch (fetched=${remote_head:-absent} advertised=${advertised_head:-absent})."
        failed=1
        SUMMARY_LINES+=("FAIL: $branch at not-tested")
        continue
    fi

    pr_number=""
    if [[ "$no_merge" -eq 0 ]]; then
        pr_number="$(gh pr list --repo "$REPO_SLUG" --state open --head "$branch" --json number --jq 'if length == 1 then .[0].number else empty end')"
        if [[ -z "$pr_number" ]]; then
            echo "FAIL: expected exactly one open PR for $branch."
            failed=1
            SUMMARY_LINES+=("FAIL: $branch at not-tested")
            continue
        fi

        base_branch="$(gh pr view "$pr_number" --repo "$REPO_SLUG" --json baseRefName --jq '.baseRefName')"
        if [[ "$base_branch" != "main" ]]; then
            echo "FAIL: PR #$pr_number targets '$base_branch', not main."
            failed=1
            SUMMARY_LINES+=("FAIL: $branch at not-tested")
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
                SUMMARY_LINES+=("FAIL: $branch at not-tested")
                continue
            fi
        fi
    fi

    worktree_path="$WORKTREE_ROOT/${branch//\//--}"
    if ! git worktree add --detach "$worktree_path" "$remote_head"; then
        echo "FAIL: could not create isolated worktree for $branch at $remote_head."
        failed=1
        SUMMARY_LINES+=("FAIL: $branch at not-tested")
        continue
    fi
    WORKTREES+=("$worktree_path")

    actual_head="$(git -C "$worktree_path" rev-parse HEAD)"
    echo "EXPECTED=$remote_head"
    echo "ACTUAL=$actual_head"
    if [[ "$actual_head" != "$remote_head" ]]; then
        echo "FAIL: isolated worktree HEAD does not match the fetched remote branch."
        failed=1
        remove_test_worktree "$worktree_path" || true
        SUMMARY_LINES+=("FAIL: $branch at not-tested")
        continue
    fi

    if [[ "$branch" == "main" && -n "${VM_MAIN_RUNNER_OVERRIDE:-}" ]]; then
        branch_runner="$VM_MAIN_RUNNER_OVERRIDE"
        echo "RUNNER_OVERRIDE=main uses the candidate fail-closed runner."
    elif [[ "$branch" == w2/* && -n "${VM_W2_RUNNER_OVERRIDE:-}" ]]; then
        branch_runner="$VM_W2_RUNNER_OVERRIDE"
        echo "RUNNER_OVERRIDE=w2 uses the W2-scoped fail-closed runner for $branch."
    elif [[ "$branch" != "main" && -n "${VM_BRANCH_RUNNER_OVERRIDE:-}" ]]; then
        branch_runner="$VM_BRANCH_RUNNER_OVERRIDE"
        echo "RUNNER_OVERRIDE=branch uses the candidate fail-closed runner for $branch."
    else
        branch_runner="$worktree_path/scripts/run_tests.sh"
    fi
    if [[ ! -f "$branch_runner" ]]; then
        echo "FAIL: branch $branch has no usable scripts/run_tests.sh at $actual_head."
        failed=1
        remove_test_worktree "$worktree_path" || true
        SUMMARY_LINES+=("FAIL: $branch at $actual_head")
        continue
    fi

    log_file="$TEMP_DIR/${branch//\//-}.log"
    set +e
    HOME="$TEMP_DIR/home" REPO_ROOT="$worktree_path" PATH="$TEST_PATH" bash "$branch_runner" 2>&1 | tee "$log_file"
    test_exit="${PIPESTATUS[0]}"
    set -e

    # A PASS requires the branch-local fail-closed runner's explicit aggregate
    # summary, not merely a zero from an older copied invocation runner.
    if ! grep -Fxq "ALL_STAGES=PASS" "$log_file"; then
        if grep -Fxq "ALL_STAGES=FAIL" "$log_file"; then
            echo "FAIL: branch $branch reported ALL_STAGES=FAIL."
        else
            echo "FAIL: branch $branch did not emit the required ALL_STAGES=PASS summary."
        fi
        test_exit=1
    fi

    if ! remove_test_worktree "$worktree_path"; then
        echo "FAIL: could not remove temporary test worktree for $branch."
        failed=1
        SUMMARY_LINES+=("FAIL: $branch at $actual_head")
        continue
    fi

    if [[ "$test_exit" -ne 0 ]]; then
        echo "FAIL: $branch at $actual_head (exit $test_exit). Last 30 output lines:"
        tail -n 30 "$log_file"
        failed=1
        SUMMARY_LINES+=("FAIL: $branch at $actual_head")
        continue
    fi

    if [[ "$no_merge" -eq 1 ]]; then
        SUMMARY_LINES+=("PASS: $branch at $actual_head")
        continue
    fi

    if ! gh pr merge "$pr_number" --repo "$REPO_SLUG" --squash --delete-branch --match-head-commit "$actual_head"; then
        echo "FAIL: tests passed, but GitHub did not merge the exact tested head $actual_head for PR #$pr_number. No local task branch was deleted."
        failed=1
        SUMMARY_LINES+=("FAIL: $branch at $actual_head")
        continue
    fi

    pr_state="$(gh pr view "$pr_number" --repo "$REPO_SLUG" --json state --jq '.state')"
    if [[ "$pr_state" != "MERGED" ]]; then
        echo "FAIL: GitHub did not report PR #$pr_number as MERGED. No local task branch was deleted."
        failed=1
        SUMMARY_LINES+=("FAIL: $branch at $actual_head")
        continue
    fi

    git fetch origin main
    if git show-ref --verify --quiet refs/heads/main; then
        git switch main
    else
        git switch --track -c main origin/main
    fi
    git pull --ff-only origin main
    if git show-ref --verify --quiet "refs/heads/$branch"; then
        if git branch -D "$branch"; then
            echo "DELETED local branch $branch after GitHub confirmed PR #$pr_number merged."
        else
            echo "FAIL: GitHub merged PR #$pr_number, but local branch $branch could not be deleted."
            failed=1
            SUMMARY_LINES+=("FAIL: $branch at $actual_head")
            continue
        fi
    fi
    echo "MERGED: PR #$pr_number at exact tested head $actual_head."
    SUMMARY_LINES+=("PASS: $branch at $actual_head")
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
git -C "$REPO_ROOT" status --short --branch
echo "===== Summary ====="
for summary_line in "${SUMMARY_LINES[@]}"; do
    echo "$summary_line"
done
if [[ "$failed" -eq 0 ]]; then
    echo "ALL_BRANCHES=PASS"
else
    echo "ALL_BRANCHES=FAIL"
fi
exit "$failed"
