#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CLEANUP_SOURCE="$SCRIPT_DIR/cleanup_branches.sh"
if [[ ! -f "$CLEANUP_SOURCE" ]]; then
    echo "ERROR: cleanup_branches.sh is missing beside this fixture." >&2
    exit 1
fi

tmp_root="$(mktemp -d)"
trap 'rm -rf "$tmp_root"' EXIT
repo_dir="$tmp_root/repo"
remote_dir="$tmp_root/origin.git"
bin_dir="$tmp_root/bin"
home_dir="$tmp_root/home"
mkdir -p "$bin_dir" "$home_dir"

git init --bare "$remote_dir" >/dev/null
git --git-dir="$remote_dir" symbolic-ref HEAD refs/heads/main
git clone "$remote_dir" "$repo_dir" >/dev/null 2>&1
cd "$repo_dir"
git config user.name "Cleanup Regression"
git config user.email "cleanup-regression@example.invalid"
git switch -c main >/dev/null

# A is an ancestor of main and is the pre-check value for both race fixtures.
printf 'base\n' > fixture.txt
git add fixture.txt
git commit -m "fixture: base commit" >/dev/null
expected_sha="$(git rev-parse HEAD)"
git push -u origin main >/dev/null 2>&1

divergent_branch="w1-cleanup-divergent"
remote_race_branch="w1-cleanup-remote-race"
local_race_branch="w1-cleanup-local-race"

# This branch models H-W2-to-W1-002: local A is merged, remote C is not.
git branch "$divergent_branch" "$expected_sha"
git push -u origin "$divergent_branch" >/dev/null 2>&1

# This remote branch is initially at merged A. A racing writer will advance
# it to C after cleanup has checked A but before its conditional delete.
git branch "$remote_race_branch" "$expected_sha"
git push -u origin "$remote_race_branch" >/dev/null 2>&1
git branch -D "$remote_race_branch" >/dev/null

# This local-only branch is initially at merged A. A racing writer will move
# it to C after cleanup has checked A but before its atomic local deletion.
git branch "$local_race_branch" "$expected_sha"

# Build C as an unmerged child of A. Use it for the divergent and race refs.
git switch -c cleanup-race-work "$expected_sha" >/dev/null
printf 'new work that must survive\n' > race-work.txt
git add race-work.txt
git commit -m "fixture: concurrent new work" >/dev/null
race_sha="$(git rev-parse HEAD)"

git push origin "$race_sha:refs/heads/$divergent_branch" >/dev/null 2>&1

# Advance main to B, making A merged while C remains unmerged.
git switch main >/dev/null
printf 'main advance\n' >> fixture.txt
git add fixture.txt
git commit -m "fixture: advance main" >/dev/null
git push origin main >/dev/null 2>&1

mkdir -p scripts
cp "$CLEANUP_SOURCE" scripts/cleanup_branches.sh
real_git="$(command -v git)"

# The wrapper injects a writer exactly between the helper's validation and
# conditional delete. The subsequent lease / expected-OID operation must
# reject the stale deletion and preserve C.
cat > "$bin_dir/git" <<'WRAPPER'
#!/usr/bin/env bash
set -euo pipefail
real_git="${REAL_GIT:?}"
expected_sha="${EXPECTED_SHA:?}"
race_sha="${RACE_SHA:?}"
remote_branch="${REMOTE_RACE_BRANCH:?}"
local_branch="${LOCAL_RACE_BRANCH:?}"
remote_marker="${REMOTE_MARKER:?}"
local_marker="${LOCAL_MARKER:?}"

if [[ "${1:-}" == "remote" && "${2:-}" == "get-url" && "${3:-}" == "origin" ]]; then
    printf '%s\n' 'git@github.com:NOMORE-M/crypto-ai-trader.git'
    exit 0
fi

if [[ "${1:-}" == "push" && ! -e "$remote_marker" ]]; then
    for arg in "$@"; do
        if [[ "$arg" == "--force-with-lease=refs/heads/$remote_branch:$expected_sha" ]]; then
            "$real_git" push origin "$race_sha:refs/heads/$remote_branch" >/dev/null 2>&1
            touch "$remote_marker"
            break
        fi
    done
fi

if [[ "${1:-}" == "update-ref" && "${2:-}" == "-d" &&
      "${3:-}" == "refs/heads/$local_branch" &&
      "${4:-}" == "$expected_sha" && ! -e "$local_marker" ]]; then
    "$real_git" update-ref "refs/heads/$local_branch" "$race_sha" "$expected_sha"
    touch "$local_marker"
fi

exec "$real_git" "$@"
WRAPPER
chmod +x "$bin_dir/git"

cat > "$bin_dir/gh" <<'GH'
#!/usr/bin/env bash
if [[ " $* " == *" --state open "* ]]; then
    printf '0\n'
else
    printf 'none\n'
fi
GH
chmod +x "$bin_dir/gh"

PATH="$bin_dir:$PATH" HOME="$home_dir" \
REAL_GIT="$real_git" EXPECTED_SHA="$expected_sha" RACE_SHA="$race_sha" \
REMOTE_RACE_BRANCH="$remote_race_branch" LOCAL_RACE_BRANCH="$local_race_branch" \
REMOTE_MARKER="$tmp_root/remote-race-injected" LOCAL_MARKER="$tmp_root/local-race-injected" \
bash scripts/cleanup_branches.sh

actual_divergent_remote="$(git ls-remote --heads origin "refs/heads/$divergent_branch" | awk 'NR == 1 {print $1}')"
if [[ "$actual_divergent_remote" != "$race_sha" ]]; then
    echo "FAIL: unmerged divergent remote ref was not preserved." >&2
    exit 1
fi
if git show-ref --verify --quiet "refs/heads/$divergent_branch"; then
    echo "FAIL: merged same-name local ref was not independently deleted." >&2
    exit 1
fi

actual_remote_race="$(git ls-remote --heads origin "refs/heads/$remote_race_branch" | awk 'NR == 1 {print $1}')"
if [[ "$actual_remote_race" != "$race_sha" ]]; then
    echo "FAIL: remote ref moved during cleanup was deleted or has unexpected tip." >&2
    exit 1
fi
actual_local_race="$(git rev-parse "refs/heads/$local_race_branch")"
if [[ "$actual_local_race" != "$race_sha" ]]; then
    echo "FAIL: local ref moved during cleanup was deleted or has unexpected tip." >&2
    exit 1
fi

log="$home_dir/branch_cleanup.log"
grep -Fq "SKIP: atomic remote delete rejected for origin/$remote_race_branch" "$log"
grep -Fq "SKIP: atomic local delete rejected for $local_race_branch" "$log"
if grep -Fq "REMOTE: origin |" "$log"; then
    echo "FAIL: symbolic origin/HEAD was reported as a real remote branch." >&2
    exit 1
fi

echo "PASS: symbolic origin/HEAD is excluded from the branch audit."
echo "PASS: merged local ref removed independently of unmerged same-name remote ref."
echo "PASS: remote expected-SHA lease preserved a ref moved after validation."
echo "PASS: local expected-OID delete preserved a ref moved after validation."
