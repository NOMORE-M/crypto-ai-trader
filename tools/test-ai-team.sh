#!/usr/bin/env bash
# Integration fixture for the single-worker Git-native resolver.
set -euo pipefail

: "${AI_TEAM_SCRIPT:?Set AI_TEAM_SCRIPT to the resolver script under test.}"
: "${AI_TEAM_MANIFEST:?Set AI_TEAM_MANIFEST to the live TEAM.json manifest.}"
python3 - "$AI_TEAM_MANIFEST" <<'PY'
import fnmatch
import json
import sys
from pathlib import Path

manifest = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
cases = {
    "ai/member/owner": "owner",
    "ai/member/research-lead": "research-lead",
    "ai/team": "research-lead",
    "ai/repo-efficiency-20261230": "research-lead",
    "ai/member/worker-1": "worker-1",
    "w1/fixture-task": "worker-1",
    "w1/early-warning-actionability-scorecard-20261228": "worker-1",
    "w2/fixture-task": "worker-1",
    "w2/qt-evaluator-post-collection-fixes-20261228": "worker-1",
    "worker/new-task": "worker-1",
    "docs/agents-research-lead-worker-assignments-20261223": "worker-1",
    "ai/member/reviewer": "reviewer",
}
for branch, expected in cases.items():
    matches = [member["id"] for member in manifest["members"] if any(
        fnmatch.fnmatchcase(branch, pattern)
        for pattern in [member["identity_branch"], *member.get("branch_patterns", [])]
    )]
    if matches != [expected]:
        raise SystemExit(f"{branch}: expected exactly {expected}, got {matches}")
if any(member["id"] == "worker-2" for member in manifest["members"]):
    raise SystemExit("worker-2 must not remain an active roster member")
print("AI_TEAM_SINGLE_WORKER_MANIFEST=PASS")
PY
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
REMOTE="$TMP/fixture.git"
SEED="$TMP/seed"
CHECKOUT="$TMP/checkout"

git init --bare --initial-branch=main "$REMOTE" >/dev/null
git clone -q "$REMOTE" "$SEED"
git -C "$SEED" config user.name "AI Team Fixture"
git -C "$SEED" config user.email "ai-team-fixture@example.invalid"
git -C "$SEED" switch -c main >/dev/null
mkdir -p "$SEED/docs/coordination"
printf '# VM fixture\n' > "$SEED/docs/coordination/VM_VALIDATION.md"
printf '# Quality fixture\n' > "$SEED/docs/coordination/QUALITY_REPAIR.md"
git -C "$SEED" add .
git -C "$SEED" commit -qm "fixture: seed main"
git -C "$SEED" push -q origin main

git -C "$SEED" switch -c ai/member/worker-1 main >/dev/null
cat > "$SEED/MEMBER.md" <<'EOF'
# Sole worker fixture profile
Fixture member role.
EOF
cat > "$SEED/HANDOFF.md" <<'EOF'
# Fixture handoff
Resume here after the test.
EOF
cat > "$SEED/STATE.json" <<'EOF'
{
  "schema_version": 1,
  "member_id": "worker-1",
  "status": "ACTIVE",
  "current_task_id": "FIXTURE-001",
  "current_task_title": "Unified fixture task",
  "active_work_branch": "w2/fixture-task",
  "active_pr": 123,
  "work_branches": {"active": ["w2/fixture-task"], "queued": []},
  "queue": [{"order": 1, "id": "FIXTURE-001", "title": "Unified fixture task", "status": "ACTIVE"}]
}
EOF
git -C "$SEED" add MEMBER.md HANDOFF.md STATE.json
git -C "$SEED" commit -qm "fixture: add unified member state"
git -C "$SEED" push -q origin HEAD
git -C "$SEED" switch -c w2/fixture-task main >/dev/null
git -C "$SEED" commit --allow-empty -qm "fixture: legacy W2 task branch"
git -C "$SEED" push -q origin HEAD

git -C "$SEED" switch -c ai/team main >/dev/null
mkdir -p "$SEED/tools"
cat > "$SEED/TEAM.json" <<'EOF'
{
  "schema_version": 1,
  "members": [{
    "id": "worker-1",
    "role": "Sole implementation worker",
    "identity_branch": "ai/member/worker-1",
    "branch_patterns": ["w1/*", "w2/*", "worker/*"]
  }]
}
EOF
printf '# Fixture team contract\n' > "$SEED/TEAM.md"
printf '# Fixture shared policy\nFixture policy loaded.\n' > "$SEED/POLICY.md"
printf '# Fixture global queue\n' > "$SEED/QUEUE.md"
git -C "$SEED" add TEAM.json TEAM.md POLICY.md QUEUE.md
git -C "$SEED" commit -qm "fixture: seed single-worker control plane"
git -C "$SEED" push -q origin HEAD
git clone -q "$REMOTE" "$CHECKOUT"
git -C "$CHECKOUT" fetch -q origin
git -C "$CHECKOUT" switch -c w2/fixture-task --track origin/w2/fixture-task >/dev/null
cd "$CHECKOUT"

run_cli() { AI_TEAM_REMOTE=origin bash "$AI_TEAM_SCRIPT" "$@"; }

WHOAMI="$(run_cli whoami)"
grep -Fq 'MEMBER=worker-1' <<< "$WHOAMI"
grep -Fq 'CHECKOUT=w2/fixture-task (ACTIVE_WORK)' <<< "$WHOAMI"
grep -Fq 'TASK_ID=FIXTURE-001' <<< "$WHOAMI"
grep -Fq 'PR=123' <<< "$WHOAMI"

TASK="$(run_cli task)"
grep -Fq 'Fixture member role' <<< "$TASK"
HANDOFF="$(run_cli handoff)"
grep -Fq 'Resume here after the test.' <<< "$HANDOFF"
POLICY="$(run_cli policy)"
grep -Fq 'Fixture policy loaded.' <<< "$POLICY"
TEAM="$(run_cli team)"
grep -Fq 'worker-1' <<< "$TEAM"
grep -Fq 'FIXTURE-001' <<< "$TEAM"
VALIDATE="$(run_cli validate)"
grep -Fq 'VM fixture' <<< "$VALIDATE"
grep -Fq 'Quality fixture' <<< "$VALIDATE"

git switch main >/dev/null
OVERRIDE="$(run_cli whoami --member worker-1)"
grep -Fq 'MEMBER=worker-1' <<< "$OVERRIDE"
if run_cli whoami --member worker-2 >/dev/null 2>&1; then
  echo "retired worker-2 override unexpectedly succeeded" >&2
  exit 1
fi
if run_cli whoami --member unknown-member >/dev/null 2>&1; then
  echo "unknown member override unexpectedly succeeded" >&2
  exit 1
fi

echo "AI_TEAM_SINGLE_WORKER_FIXTURE=PASS"
