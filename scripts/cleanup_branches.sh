#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'USAGE'
Usage:
  bash scripts/cleanup_branches.sh [--dry-run]

Fetches origin/main, removes branches already merged into main, then processes
only exact-SHA deletion requests in docs/coordination/W1.md and W2.md.
It prints remaining branches and stale candidates, and appends an audit to
~/branch_cleanup.log. Stale candidates are never deleted automatically.
USAGE
}

dry_run=0
if [[ "${1:-}" == "--dry-run" ]]; then
    dry_run=1
    shift
fi
if [[ "$#" -ne 0 ]]; then
    usage >&2
    exit 2
fi

REPO_ROOT="${REPO_ROOT:-$(git rev-parse --show-toplevel)}"
cd "$REPO_ROOT"

if ! command -v git >/dev/null 2>&1; then
    echo "ERROR: git is required." >&2
    exit 127
fi

mkdir -p "$HOME"
exec > >(tee -a "$HOME/branch_cleanup.log") 2>&1

echo "===== Branch cleanup $(date -u +%Y-%m-%dT%H:%M:%SZ) ====="
echo "Repository: $REPO_ROOT"
echo "Mode: $([[ "$dry_run" -eq 1 ]] && echo DRY-RUN || echo APPLY)"

if ! git diff --quiet || ! git diff --cached --quiet; then
    echo "ERROR: tracked working-tree changes exist; cleanup is aborted."
    echo "No reset, stash, clean or checkout overwrite was attempted."
    exit 1
fi

if ! git fetch --prune origin; then
    echo "ERROR: git fetch --prune origin failed."
    exit 1
fi

if ! git show-ref --verify --quiet refs/remotes/origin/main; then
    echo "ERROR: origin/main is unavailable after fetch."
    exit 1
fi

# Refresh the local main tip before using ordinary (non-force) deletion for
# branches proven to be ancestors of origin/main.
if git show-ref --verify --quiet refs/heads/main; then
    if [[ "$(git branch --show-current)" != "main" ]]; then
        git switch main
    fi
else
    git switch --track -c main origin/main
fi
git pull --ff-only origin main

repo_slug=""
origin_url="$(git remote get-url origin)"
case "$origin_url" in
    https://github.com/*) repo_slug="${origin_url#https://github.com/}" ;;
    git@github.com:*) repo_slug="${origin_url#git@github.com:}" ;;
    ssh://git@github.com/*) repo_slug="${origin_url#ssh://git@github.com/}" ;;
esac
repo_slug="${repo_slug%.git}"

gh_available=0
if command -v gh >/dev/null 2>&1 && [[ -n "$repo_slug" ]]; then
    gh_available=1
fi

open_pr_count() {
    local branch="$1"
    if [[ "$gh_available" -eq 0 ]]; then
        printf 'unknown'
        return
    fi
    gh pr list --repo "$repo_slug" --state open --head "$branch" --json number --jq 'length' 2>/dev/null || printf 'unknown'
}

all_pr_states() {
    local branch="$1"
    if [[ "$gh_available" -eq 0 ]]; then
        printf 'unknown'
        return
    fi
    gh pr list --repo "$repo_slug" --state all --head "$branch" --json state --jq 'if length == 0 then "none" else map(.state) | join(",") end' 2>/dev/null || printf 'unknown'
}

ensure_main_checkout() {
    local current
    current="$(git branch --show-current)"
    if [[ "$current" != "main" ]]; then
        if git show-ref --verify --quiet refs/heads/main; then
            git switch main
        else
            git switch --track -c main origin/main
        fi
    fi
    git pull --ff-only origin main
}

delete_local_branch() {
    local branch="$1"
    local allow_unmerged="${2:-false}"
    local current
    current="$(git branch --show-current)"
    if [[ "$current" == "$branch" ]]; then
        ensure_main_checkout
    fi
    if git show-ref --verify --quiet "refs/heads/$branch"; then
        if [[ "$dry_run" -eq 1 ]]; then
            echo "DRY-RUN: would delete local branch $branch"
        elif [[ "$allow_unmerged" == "true" ]]; then
            git branch -D "$branch"
            echo "DELETED listed-useless local branch $branch after exact-SHA verification"
        else
            git branch -d "$branch"
            echo "DELETED merged local branch $branch"
        fi
    fi
}

delete_remote_branch() {
    local branch="$1"
    if git ls-remote --exit-code --heads origin "refs/heads/$branch" >/dev/null 2>&1; then
        if [[ "$dry_run" -eq 1 ]]; then
            echo "DRY-RUN: would delete remote branch origin/$branch"
        else
            git push origin --delete "$branch"
            echo "DELETED remote branch origin/$branch"
        fi
    fi
}

echo
echo "## Delete branches already fully merged into origin/main"
declare -A processed=()
while IFS= read -r ref; do
    [[ -z "$ref" || "$ref" == "origin/HEAD" ]] && continue
    branch="${ref#origin/}"
    [[ "$branch" == "main" ]] && continue
    [[ -n "${processed[$branch]:-}" ]] && continue

    if git merge-base --is-ancestor "$ref" origin/main; then
        # Only suppress the local-ref pass after the remote tip itself is
        # proven merged. An unmerged remote ref must not hide a merged local
        # ref with the same name.
        processed["$branch"]=1
        open_count="$(open_pr_count "$branch")"
        pr_states="$(all_pr_states "$branch")"
        echo "MERGED-CANDIDATE: $branch | tip=$(git rev-parse "$ref") | open_prs=$open_count | pr_states=$pr_states"
        if [[ "$open_count" == "0" ]]; then
            delete_remote_branch "$branch"
            delete_local_branch "$branch"
        else
            echo "SKIP: $branch has an open PR or its PR status is unknown."
        fi
    fi
done < <(git for-each-ref --format='%(refname:short)' refs/remotes/origin)

# Also remove local-only branches whose tips are ancestors of main.
while IFS= read -r branch; do
    [[ -z "$branch" || "$branch" == "main" ]] && continue
    [[ -n "${processed[$branch]:-}" ]] && continue
    if git merge-base --is-ancestor "refs/heads/$branch" origin/main; then
        open_count="$(open_pr_count "$branch")"
        pr_states="$(all_pr_states "$branch")"
        echo "LOCAL-MERGED-CANDIDATE: $branch | tip=$(git rev-parse "refs/heads/$branch") | open_prs=$open_count | pr_states=$pr_states"
        if [[ "$open_count" == "0" ]]; then
            delete_local_branch "$branch"
        else
            echo "SKIP: $branch has an open PR or its PR status is unknown."
        fi
    fi
done < <(git for-each-ref --format='%(refname:short)' refs/heads)

echo
echo "## Explicit deletion requests from W1/W2 coordination files"
process_delete_list() {
    local worker_file="$1"
    local source_ref="origin/main:$worker_file"
    local content
    if ! git cat-file -e "$source_ref" 2>/dev/null; then
        echo "NO FILE on origin/main: $worker_file"
        return
    fi
    content="$(git show "$source_ref")"
    local in_section=0
    local line raw_branch raw_sha raw_reason branch expected_sha reason
    while IFS= read -r line; do
        if [[ "$line" == "## Branches to delete" || "$line" == "### Branches to delete" ]]; then
            in_section=1
            continue
        fi
        if [[ "$line" == "## "* || "$line" == "### "* ]]; then
            in_section=0
        fi
        [[ "$in_section" -eq 1 ]] || continue
        [[ "$line" == "- "* ]] || continue
        [[ "$line" == *" | "* ]] || continue

        IFS='|' read -r raw_branch raw_sha raw_reason <<< "$line"
        branch="${raw_branch#- }"
        expected_sha="$raw_sha"
        reason="$raw_reason"
        branch="$(sed 's/^[[:space:]]*//;s/[[:space:]]*$//' <<< "$branch")"
        expected_sha="$(sed 's/^[[:space:]]*//;s/[[:space:]]*$//' <<< "$expected_sha")"
        reason="$(sed 's/^[[:space:]]*//;s/[[:space:]]*$//' <<< "$reason")"

        if [[ "$branch" == "main" ]]; then
            echo "SKIP: main is never eligible for deletion."
            continue
        fi
        if ! git check-ref-format --branch "$branch" >/dev/null 2>&1 ||
           [[ ! "$expected_sha" =~ ^[0-9a-f]{40}$ ]] ||
           [[ -z "$reason" ]]; then
            echo "SKIP malformed deletion request in $worker_file: $line"
            continue
        fi

        remote_sha="$(git ls-remote --heads origin "refs/heads/$branch" | awk 'NR == 1 {print $1}')"
        local_sha=""
        if git show-ref --verify --quiet "refs/heads/$branch"; then
            local_sha="$(git rev-parse "refs/heads/$branch")"
        fi
        current_sha="$remote_sha"
        [[ -n "$current_sha" ]] || current_sha="$local_sha"
        open_count="$(open_pr_count "$branch")"
        pr_states="$(all_pr_states "$branch")"
        echo "REQUESTED: $branch | expected=$expected_sha | remote=${remote_sha:-absent} | local=${local_sha:-absent} | reason=$reason | open_prs=$open_count | pr_states=$pr_states"

        if [[ -z "$current_sha" ]]; then
            echo "SKIP: $branch no longer exists remotely or locally."
            continue
        fi
        if [[ "$current_sha" != "$expected_sha" ]] ||
           [[ -n "$remote_sha" && "$remote_sha" != "$expected_sha" ]] ||
           [[ -n "$local_sha" && "$local_sha" != "$expected_sha" ]]; then
            echo "SKIP: $branch tip SHA changed; refresh the delete list before retrying."
            continue
        fi
        if [[ "$open_count" == "unknown" ]]; then
            echo "SKIP: cannot verify open-PR status for $branch (gh unavailable)."
            continue
        fi

        if [[ "$dry_run" -eq 1 ]]; then
            echo "DRY-RUN: would delete listed branch $branch"
            continue
        fi

        # A listed branch is an explicit owner deletion request. The exact
        # SHA lease prevents deleting a branch that received new work.
        if [[ -n "$remote_sha" ]]; then
            delete_remote_branch "$branch"
        fi
        if [[ -n "$local_sha" ]]; then
            delete_local_branch "$branch" true
        fi
    done <<< "$content"
}

process_delete_list "docs/coordination/W1.md"
process_delete_list "docs/coordination/W2.md"

# Refresh remote-tracking refs after the deletion passes before reporting.
if ! git fetch --prune origin; then
    echo "ERROR: final git fetch --prune origin failed."
    exit 1
fi
ensure_main_checkout

echo
echo "## Remaining branches"
declare -A listed=()
while IFS= read -r ref; do
    [[ -z "$ref" || "$ref" == "origin/HEAD" ]] && continue
    branch="${ref#origin/}"
    [[ "$branch" == "main" ]] && continue
    if [[ -n "${listed[$branch]:-}" ]]; then
        continue
    fi
    listed["$branch"]=1
    tip="$(git rev-parse "$ref")"
    last_commit="$(git log -1 --format=%cI "$ref")"
    commit_epoch="$(git log -1 --format=%ct "$ref")"
    age_days=$(( ( $(date +%s) - commit_epoch ) / 86400 ))
    open_count="$(open_pr_count "$branch")"
    pr_states="$(all_pr_states "$branch")"
    echo "REMOTE: $branch | tip=$tip | last_commit=$last_commit | age_days=$age_days | open_prs=$open_count | pr_states=$pr_states"
    if [[ "$age_days" -ge 14 && "$open_count" == "0" ]]; then
        echo "STALE-CANDIDATE (not deleted): $branch"
    fi
done < <(git for-each-ref --format='%(refname:short)' refs/remotes/origin)

while IFS= read -r branch; do
    [[ -z "$branch" || "$branch" == "main" ]] && continue
    [[ -n "${listed[$branch]:-}" ]] && continue
    tip="$(git rev-parse "refs/heads/$branch")"
    last_commit="$(git log -1 --format=%cI "refs/heads/$branch")"
    age_days=$(( ( $(date +%s) - $(git log -1 --format=%ct "refs/heads/$branch") ) / 86400 ))
    open_count="$(open_pr_count "$branch")"
    pr_states="$(all_pr_states "$branch")"
    echo "LOCAL-ONLY: $branch | tip=$tip | last_commit=$last_commit | age_days=$age_days | open_prs=$open_count | pr_states=$pr_states"
    if [[ "$age_days" -ge 14 && "$open_count" == "0" ]]; then
        echo "STALE-CANDIDATE (not deleted): $branch"
    fi
done < <(git for-each-ref --format='%(refname:short)' refs/heads)

echo
echo "Cleanup complete. Log appended to $HOME/branch_cleanup.log"
