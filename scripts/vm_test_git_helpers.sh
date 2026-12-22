#!/usr/bin/env bash
# Exact-ref helpers shared by the VMware runner and its isolated regression fixture.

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

fast_forward_to_exact_remote_head() {
    local expected_head="$1"
    local current_head

    current_head="$(git rev-parse HEAD)"
    if [[ "$current_head" == "$expected_head" ]]; then
        return 0
    fi

    if ! git merge-base --is-ancestor "$current_head" "$expected_head"; then
        echo "ERROR: local HEAD is not an ancestor of the fetched remote branch." >&2
        echo "LOCAL=$current_head REMOTE=$expected_head" >&2
        return 1
    fi

    if ! git merge --ff-only "$expected_head"; then
        echo "ERROR: could not fast-forward to the exact fetched remote head." >&2
        return 1
    fi

    current_head="$(git rev-parse HEAD)"
    if [[ "$current_head" != "$expected_head" ]]; then
        echo "ERROR: fast-forward result does not match the fetched remote SHA." >&2
        echo "EXPECTED=$expected_head ACTUAL=$current_head" >&2
        return 1
    fi
}
