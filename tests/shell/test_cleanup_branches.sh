#!/usr/bin/env bash
# Regression tests for audited, dry-run-by-default branch maintenance.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
CLEANUP_SOURCE="$REPO_ROOT/scripts/maintenance/cleanup_branches.sh"
[[ -f "$CLEANUP_SOURCE" ]] || { echo "FAIL: branch cleanup tool missing" >&2; exit 1; }

TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/test-branch-cleanup.XXXXXX")"
trap 'rm -rf "$TMP_ROOT"' EXIT
BARE="$TMP_ROOT/origin.git"
REPO="$TMP_ROOT/repo"
FAKE_BIN="$TMP_ROOT/bin"
mkdir -p "$FAKE_BIN"
git init --bare "$BARE" >/dev/null
git clone "$BARE" "$REPO" >/dev/null 2>&1
git -C "$REPO" config user.name "Branch Cleanup Test"
git -C "$REPO" config user.email "cleanup@example.invalid"
git -C "$REPO" checkout -b main >/dev/null
printf 'base\n' > "$REPO/README.md"
git -C "$REPO" add README.md
git -C "$REPO" commit -m "base" >/dev/null
git -C "$REPO" push -u origin main >/dev/null 2>&1

make_branch() {
    local name="$1" merge="$2"
    git -C "$REPO" checkout -b "$name" main >/dev/null
    printf '%s\n' "$name" > "$REPO/$name.txt"
    mkdir -p "$(dirname "$REPO/$name.txt")"
    git -C "$REPO" add -- "$name.txt"
    git -C "$REPO" commit -m "branch $name" >/dev/null
    if [[ "$merge" == "yes" ]]; then
        git -C "$REPO" checkout main >/dev/null
        git -C "$REPO" merge --no-ff "$name" -m "merge $name" >/dev/null
        git -C "$REPO" push origin main >/dev/null 2>&1
    fi
    git -C "$REPO" push origin "$name" >/dev/null 2>&1
}
make_branch "safe-merged" yes
make_branch "open-pr-merged" yes
make_branch "not-merged" no
# Protected historical refs may be fully merged and have no open PR.
git -C "$REPO" push origin main:refs/heads/w2/bidirectional-surge-event-observations-20261225 >/dev/null 2>&1
git -C "$REPO" push origin main:refs/heads/ai/team >/dev/null 2>&1
git -C "$REPO" checkout main >/dev/null

cat > "$FAKE_BIN/gh" <<'SH'
#!/usr/bin/env bash
branch=""
while [[ "$#" -gt 0 ]]; do
    if [[ "$1" == "--head" && "$#" -ge 2 ]]; then
        branch="$2"
        shift 2
    else
        shift
    fi
done
if [[ "$branch" == "open-pr-merged" ]]; then
    echo 1
else
    echo 0
fi
SH
chmod +x "$FAKE_BIN/gh"

REMOTE_SAFE_BEFORE="$(git -C "$REPO" ls-remote --heads origin refs/heads/safe-merged | awk '{print $1}')"
(
    cd "$REPO"
    env -u REPO_ROOT PATH="$FAKE_BIN:$PATH" GH_REPO="NOMORE-M/fixture" bash "$CLEANUP_SOURCE"
) > "$TMP_ROOT/dry-run.log"
grep -Fq "BRANCH_CLEANUP_MODE=dry-run" "$TMP_ROOT/dry-run.log"
grep -Fq "DRY-RUN: would delete remote safe-merged" "$TMP_ROOT/dry-run.log"
grep -Fq "KEEP: open-pr-merged (open PR count is 1)" "$TMP_ROOT/dry-run.log"
grep -Fq "KEEP: not-merged (tip is not contained in origin/main)" "$TMP_ROOT/dry-run.log"
grep -Fq "KEEP: w2/bidirectional-surge-event-observations-20261225 (protected ref)" "$TMP_ROOT/dry-run.log"
REMOTE_SAFE_AFTER_DRY="$(git -C "$REPO" ls-remote --heads origin refs/heads/safe-merged | awk '{print $1}')"
[[ "$REMOTE_SAFE_BEFORE" == "$REMOTE_SAFE_AFTER_DRY" ]] || {
    echo "FAIL: default dry-run deleted a remote ref" >&2
    exit 1
}

(
    cd "$REPO"
    env -u REPO_ROOT PATH="$FAKE_BIN:$PATH" GH_REPO="NOMORE-M/fixture" bash "$CLEANUP_SOURCE" --apply
) > "$TMP_ROOT/apply.log"
grep -Fq "BRANCH_CLEANUP_MODE=apply" "$TMP_ROOT/apply.log"
grep -Fq "DELETED remote safe-merged at exact SHA" "$TMP_ROOT/apply.log"
[[ -z "$(git -C "$REPO" ls-remote --heads origin refs/heads/safe-merged)" ]] || {
    echo "FAIL: merged stale branch remained after apply" >&2
    exit 1
}
[[ -n "$(git -C "$REPO" ls-remote --heads origin refs/heads/open-pr-merged)" ]] || {
    echo "FAIL: branch with an open PR was deleted" >&2
    exit 1
}
[[ -n "$(git -C "$REPO" ls-remote --heads origin refs/heads/not-merged)" ]] || {
    echo "FAIL: unmerged branch was deleted" >&2
    exit 1
}
[[ -n "$(git -C "$REPO" ls-remote --heads origin refs/heads/w2/bidirectional-surge-event-observations-20261225)" ]] || {
    echo "FAIL: explicitly preserved historical branch was deleted" >&2
    exit 1
}
[[ -n "$(git -C "$REPO" ls-remote --heads origin refs/heads/ai/team)" ]] || {
    echo "FAIL: shared team control branch was deleted" >&2
    exit 1
}

echo "PASS: branch cleanup defaults to dry-run"
echo "PASS: apply deletes only merged, unprotected refs with zero open PRs"
echo "PASS: active/unmerged, PR-backed, identity/control and preserved historical refs remain"
