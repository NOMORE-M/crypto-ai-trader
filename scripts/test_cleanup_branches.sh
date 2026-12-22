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

# A is the common ancestor. It will remain the local fixture branch tip.
printf 'base\n' > fixture.txt
git add fixture.txt
git commit -m "fixture: base commit" >/dev/null
base_sha="$(git rev-parse HEAD)"
git push -u origin main >/dev/null 2>&1

# The remote same-name branch receives an unmerged commit C.
fixture_branch="w1-cleanup-divergence-fixture"
git switch -c "$fixture_branch" >/dev/null
printf 'remote-only\n' > remote-only.txt
git add remote-only.txt
git commit -m "fixture: unmerged remote tip" >/dev/null
git push -u origin "$fixture_branch" >/dev/null 2>&1

# Main advances to B. The local fixture branch is moved back to A, while
# origin/<fixture_branch> remains at C: local is merged, remote is not.
git switch main >/dev/null
printf 'main advance\n' >> fixture.txt
git add fixture.txt
git commit -m "fixture: advance main" >/dev/null
git push origin main >/dev/null 2>&1
git branch -f "$fixture_branch" "$base_sha" >/dev/null

mkdir -p scripts
cp "$CLEANUP_SOURCE" scripts/cleanup_branches.sh

# Keep the test hermetic: the real Git transport uses this temporary bare
# repository, while the wrapper reports a GitHub-shaped origin URL so the
# cleanup helper exercises its PR-status safeguards through fake gh.
real_git="$(command -v git)"
cat > "$bin_dir/git" <<WRAPPER
#!/usr/bin/env bash
if [[ "\${1:-}" == "remote" && "\${2:-}" == "get-url" && "\${3:-}" == "origin" ]]; then
    printf '%s\\n' 'git@github.com:NOMORE-M/crypto-ai-trader.git'
else
    exec "$real_git" "\$@"
fi
WRAPPER
chmod +x "$bin_dir/git"

cat > "$bin_dir/gh" <<'GH'
#!/usr/bin/env bash
case " $* " in
    *" --state open "*) printf '0\n' ;;
    *) printf 'none\n' ;;
esac
GH
chmod +x "$bin_dir/gh"

PATH="$bin_dir:$PATH" HOME="$home_dir" bash scripts/cleanup_branches.sh

if git show-ref --verify --quiet "refs/heads/$fixture_branch"; then
    echo "FAIL: merged local branch was not deleted." >&2
    exit 1
fi
if ! git ls-remote --exit-code --heads origin "refs/heads/$fixture_branch" >/dev/null 2>&1; then
    echo "FAIL: unmerged remote branch was incorrectly deleted." >&2
    exit 1
fi
if ! grep -Fq "DELETED merged local branch $fixture_branch" "$home_dir/branch_cleanup.log"; then
    echo "FAIL: cleanup log does not record the local deletion." >&2
    exit 1
fi

echo "PASS: merged local branch deleted; unmerged same-name remote branch preserved."
