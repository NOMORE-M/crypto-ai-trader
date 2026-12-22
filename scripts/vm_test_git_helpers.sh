#!/usr/bin/env bash
# Fetch a named remote task branch even when remote.origin.fetch is restricted.
fetch_exact_remote_branch() {
    local branch="$1"
    local remote_ref="refs/remotes/origin/$branch"

    if ! git check-ref-format --branch "$branch" >/dev/null 2>&1; then
        echo "ERROR: invalid remote task branch: $branch" >&2
        return 1
    fi

    if ! git fetch --no-tags origin "+refs/heads/$branch:$remote_ref"; then
        echo "ERROR: could not fetch exact remote branch origin/$branch." >&2
        return 1
    fi

    git rev-parse --verify "$remote_ref^{commit}"
}
