#!/usr/bin/env bash
# Audited Git branch maintenance. Dry-run is the default; --apply is explicit.
set -euo pipefail

usage() {
    cat <<'USAGE'
Usage:
  bash scripts/maintenance/cleanup_branches.sh [--dry-run|--apply]

Lists local and remote task refs whose exact tip is already contained in
origin/main and which have no open PR. Dry-run is the default. --apply
deletes only those merged refs after checking the exact SHA again. Protected
identity, control, live-task and explicitly preserved history refs are never
deleted. No checkout, reset, clean, stash or worktree mutation is performed.
USAGE
}

mode="dry-run"
case "${1:-}" in
    "") ;;
    --dry-run) mode="dry-run" ;;
    --apply) mode="apply" ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
esac
[[ "$#" -le 1 ]] || { usage >&2; exit 2; }

REPO_ROOT="${REPO_ROOT:-$(git rev-parse --show-toplevel)}"
cd "$REPO_ROOT"
command -v git >/dev/null 2>&1 || { echo "ERROR: git is required." >&2; exit 127; }

if ! git diff --quiet || ! git diff --cached --quiet; then
    echo "ERROR: tracked working-tree changes exist; cleanup is aborted." >&2
    exit 1
fi

if [[ "$mode" == "apply" ]]; then
    [[ "$(git branch --show-current)" == "main" ]] || {
        echo "ERROR: --apply must run from main; no branch was switched." >&2
        exit 1
    }
fi

git fetch origin
git show-ref --verify --quiet refs/remotes/origin/main || {
    echo "ERROR: origin/main is unavailable after fetch." >&2
    exit 1
}
if [[ "$mode" == "apply" ]]; then
    local_main="$(git rev-parse refs/heads/main)"
    remote_main="$(git rev-parse refs/remotes/origin/main)"
    [[ "$local_main" == "$remote_main" ]] || {
        echo "ERROR: local main is not exactly synchronized with origin/main." >&2
        echo "LOCAL=$local_main REMOTE=$remote_main" >&2
        exit 1
    }
fi

repo_slug=""
origin_url="$(git remote get-url origin)"
case "$origin_url" in
    https://github.com/*) repo_slug="${origin_url#https://github.com/}" ;;
    git@github.com:*) repo_slug="${origin_url#git@github.com:}" ;;
    ssh://git@github.com/*) repo_slug="${origin_url#ssh://git@github.com/}" ;;
esac
repo_slug="${repo_slug%.git}"
repo_slug="${GH_REPO:-$repo_slug}"
if [[ -z "$repo_slug" ]] || ! command -v gh >/dev/null 2>&1; then
    echo "ERROR: GitHub CLI and a recognised GitHub origin are required to verify open PRs." >&2
    exit 127
fi

is_protected_branch() {
    local branch="$1"
    case "$branch" in
        main|vm-results|ai/team|ai/member/*|worker/*)
            return 0
            ;;
        ai/repo-efficiency-20261230)
            return 0
            ;;
        docs/agents-research-lead-worker-assignments-20261223)
            return 0
            ;;
        w2/bidirectional-surge-event-observations-20261225)
            return 0
            ;;
        *)
            return 1
            ;;
    esac
}

open_pr_count() {
    local branch="$1"
    gh pr list --repo "$repo_slug" --state open --head "$branch" --json number --jq 'length'
}

delete_remote_if_unchanged() {
    local branch="$1" expected="$2" current
    current="$(git ls-remote --heads origin "refs/heads/$branch" | awk 'NR == 1 {print $1}')"
    if [[ "$current" != "$expected" ]]; then
        echo "SKIP: remote $branch moved; expected=$expected actual=${current:-absent}"
        return
    fi
    if [[ "$mode" == "dry-run" ]]; then
        echo "DRY-RUN: would delete remote $branch at $expected"
        return
    fi
    if git push "--force-with-lease=refs/heads/$branch:$expected" origin ":refs/heads/$branch"; then
        echo "DELETED remote $branch at exact SHA $expected"
    else
        echo "SKIP: atomic remote delete rejected for $branch"
    fi
}

delete_local_if_unchanged() {
    local branch="$1" expected="$2" current
    git show-ref --verify --quiet "refs/heads/$branch" || return
    if [[ "$(git branch --show-current)" == "$branch" ]]; then
        echo "SKIP: refusing to delete checked-out branch $branch"
        return
    fi
    if git worktree list --porcelain | grep -Fqx "branch refs/heads/$branch"; then
        echo "SKIP: $branch is checked out in a linked worktree"
        return
    fi
    current="$(git rev-parse "refs/heads/$branch" 2>/dev/null || true)"
    if [[ "$current" != "$expected" ]]; then
        echo "SKIP: local $branch moved; expected=$expected actual=${current:-absent}"
        return
    fi
    if [[ "$mode" == "dry-run" ]]; then
        echo "DRY-RUN: would delete local $branch at $expected"
    elif git update-ref -d "refs/heads/$branch" "$expected"; then
        echo "DELETED local $branch at exact SHA $expected"
    else
        echo "SKIP: atomic local delete rejected for $branch"
    fi
}

printf 'BRANCH_CLEANUP_MODE=%s\n' "$mode"
printf 'REPOSITORY=%s\n' "$REPO_ROOT"
printf 'ORIGIN_MAIN=%s\n' "$(git rev-parse refs/remotes/origin/main)"

declare -A seen=()
while IFS= read -r ref; do
    [[ -n "$ref" ]] || continue
    branch="${ref#refs/remotes/origin/}"
    [[ "$branch" != "HEAD" && "$branch" != "main" ]] || continue
    [[ -z "${seen[$branch]:-}" ]] || continue
    seen["$branch"]=1
    tip="$(git rev-parse "$ref")"

    if is_protected_branch "$branch"; then
        echo "KEEP: $branch (protected ref) tip=$tip"
        continue
    fi
    if ! git merge-base --is-ancestor "$tip" origin/main; then
        echo "KEEP: $branch (tip is not contained in origin/main) tip=$tip"
        continue
    fi

    open_count="$(open_pr_count "$branch")"
    if [[ "$open_count" != "0" ]]; then
        echo "KEEP: $branch (open PR count is $open_count) tip=$tip"
        continue
    fi

    echo "MERGED_STALE_CANDIDATE: $branch tip=$tip open_prs=0"
    delete_remote_if_unchanged "$branch" "$tip"
    if git show-ref --verify --quiet "refs/heads/$branch"; then
        delete_local_if_unchanged "$branch" "$tip"
    fi
done < <(git for-each-ref --format='%(refname)' refs/remotes/origin)

printf 'BRANCH_CLEANUP_COMPLETE=PASS\n'
