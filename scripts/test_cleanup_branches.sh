#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CLEANUP_SOURCE="$SCRIPT_DIR/cleanup_branches.sh"
if [[ ! -f "$CLEANUP_SOURCE" ]]; then
    echo "ERROR: cleanup_branches.sh is missing beside this fixture." >&2
    exit 1
fi

GIT_HELPERS_SOURCE="$SCRIPT_DIR/vm_test_git_helpers.sh"
if [[ ! -f "$GIT_HELPERS_SOURCE" ]]; then
    echo "ERROR: vm_test_git_helpers.sh is missing beside this fixture." >&2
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
linked_worktree_branch="w1-cleanup-linked-worktree"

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

# A separate merged branch is actively checked out in a linked worktree.
# Cleanup must not remove a ref that another worktree is using.
git branch "$linked_worktree_branch" "$expected_sha"
git worktree add "$tmp_root/linked-worktree" "$linked_worktree_branch" >/dev/null

# Build C as an unmerged child of A. Use it for the divergent and race refs.
git switch -c cleanup-race-work "$expected_sha" >/dev/null
printf 'new work that must survive\n' > race-work.txt
git add race-work.txt
git commit -m "fixture: concurrent new work" >/dev/null
race_sha="$(git rev-parse HEAD)"

git push origin "$race_sha:refs/heads/$divergent_branch" >/dev/null 2>&1

# Advance main to B, making A merged while C remains unmerged. This
# main-only path becomes an untracked collision when checked out on C.
git switch main >/dev/null
printf 'main advance\n' >> fixture.txt
printf 'tracked on main only\n' > dry-run-collision.txt
git add fixture.txt dry-run-collision.txt
git commit -m "fixture: advance main" >/dev/null
git push origin main >/dev/null 2>&1
git fetch origin main >/dev/null 2>&1
git remote set-head origin main >/dev/null

# Verify exact branch fetch works in a single-branch clone whose configured
# fetch refspec includes main only. The helper must explicitly map the task ref.
single_clone="$tmp_root/single-branch-clone"
git clone --single-branch --branch main "$remote_dir" "$single_clone" >/dev/null 2>&1
single_fetch_config="$(git -C "$single_clone" config --get-all remote.origin.fetch)"
if [[ "$single_fetch_config" != "+refs/heads/main:refs/remotes/origin/main" ]]; then
    echo "FAIL: single-branch fixture did not restrict its fetch refspec as expected." >&2
    exit 1
fi
single_fetched_sha="$(cd "$single_clone" && source "$GIT_HELPERS_SOURCE" && fetch_exact_remote_branch "$divergent_branch")"
if [[ "$single_fetched_sha" != "$race_sha" ]]; then
    echo "FAIL: exact branch fetch returned $single_fetched_sha; expected $race_sha." >&2
    exit 1
fi
if ! git -C "$single_clone" show-ref --verify --quiet "refs/remotes/origin/$divergent_branch"; then
    echo "FAIL: exact branch fetch did not create its remote-tracking ref." >&2
    exit 1
fi
echo "PASS: exact task-branch fetch works with a single-branch origin refspec."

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

# Exercise dry-run from a non-main branch with both unrelated owner data and
# an untracked path that is tracked by main. A dry-run must not switch/pull.
git switch cleanup-race-work >/dev/null
printf 'preserve this colliding file\n' > dry-run-collision.txt
printf 'preserve unrelated owner file\n' > owner-untracked.txt
dry_run_branch_before="$(git branch --show-current)"
dry_run_race_before="$(git rev-parse "refs/heads/$local_race_branch")"
dry_run_output="$(REPO_ROOT="$repo_dir" PATH="$bin_dir:$PATH" HOME="$home_dir" \
    REAL_GIT="$real_git" EXPECTED_SHA="$expected_sha" RACE_SHA="$race_sha" \
    REMOTE_RACE_BRANCH="$remote_race_branch" LOCAL_RACE_BRANCH="$local_race_branch" \
    REMOTE_MARKER="$tmp_root/remote-race-injected" LOCAL_MARKER="$tmp_root/local-race-injected" \
    bash scripts/cleanup_branches.sh --dry-run)"
if [[ "$(git branch --show-current)" != "$dry_run_branch_before" ]]; then
    echo "FAIL: cleanup dry-run changed the current branch." >&2
    exit 1
fi
if [[ "$(cat dry-run-collision.txt)" != "preserve this colliding file" ]] ||
   [[ "$(cat owner-untracked.txt)" != "preserve unrelated owner file" ]]; then
    echo "FAIL: cleanup dry-run changed or removed untracked data." >&2
    exit 1
fi
if [[ "$(git rev-parse "refs/heads/$local_race_branch")" != "$dry_run_race_before" ]]; then
    echo "FAIL: cleanup dry-run changed a local branch ref." >&2
    exit 1
fi
if ! grep -Fq "Repository: $repo_dir" <<< "$dry_run_output"; then
    echo "FAIL: cleanup dry-run did not target the isolated fixture repository." >&2
    exit 1
fi
grep -Fq "Mode: DRY-RUN" <<< "$dry_run_output"
echo "PASS: dry-run from a non-main branch preserves colliding and unrelated untracked files."
rm -f dry-run-collision.txt owner-untracked.txt
git switch main >/dev/null

apply_output="$(REPO_ROOT="$repo_dir" PATH="$bin_dir:$PATH" HOME="$home_dir" \
    REAL_GIT="$real_git" EXPECTED_SHA="$expected_sha" RACE_SHA="$race_sha" \
    REMOTE_RACE_BRANCH="$remote_race_branch" LOCAL_RACE_BRANCH="$local_race_branch" \
    REMOTE_MARKER="$tmp_root/remote-race-injected" LOCAL_MARKER="$tmp_root/local-race-injected" \
    bash scripts/cleanup_branches.sh)"
if ! grep -Fq "Repository: $repo_dir" <<< "$apply_output"; then
    echo "FAIL: cleanup APPLY did not target the isolated fixture repository." >&2
    exit 1
fi
if ! grep -Fq "Mode: APPLY" <<< "$apply_output"; then
    echo "FAIL: cleanup regression fixture did not exercise APPLY mode." >&2
    exit 1
fi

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
actual_linked_sha="$(git rev-parse "refs/heads/$linked_worktree_branch")"
if [[ "$actual_linked_sha" != "$expected_sha" ]]; then
    echo "FAIL: branch checked out in a linked worktree was changed or deleted." >&2
    exit 1
fi

log="$home_dir/branch_cleanup.log"
grep -Fq "SKIP: atomic remote delete rejected for origin/$remote_race_branch" "$log"
grep -Fq "SKIP: atomic local delete rejected for $local_race_branch" "$log"
grep -Fq "SKIP: local branch $linked_worktree_branch is checked out in a linked worktree." "$log"
if grep -Fq "REMOTE: origin |" "$log"; then
    echo "FAIL: symbolic origin/HEAD was reported as a real remote branch." >&2
    exit 1
fi

echo "PASS: symbolic origin/HEAD is excluded from the branch audit."
echo "PASS: branch checked out in a linked worktree is preserved."
echo "PASS: merged local ref removed independently of unmerged same-name remote ref."
echo "PASS: remote expected-SHA lease preserved a ref moved after validation."
echo "PASS: local expected-OID delete preserved a ref moved after validation."
