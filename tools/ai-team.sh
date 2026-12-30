#!/usr/bin/env bash
# Read-only AI team identity and task resolver.
# Run from a repository checkout; it never changes the working tree.
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage:
  ai-team.sh [whoami|task|policy|team|handoff|validate] [--member <id>]

Commands:
  whoami  Identify the current role; show authority, task, queue and handoff.
  task      Show the selected member's full task and handoff.
  policy    Show shared team rules and global queue.
  team      Show the full roster and all member states.
  handoff   Show only the selected member's latest resume note.
  validate  Show current main VM and quality-repair procedures.

Identity is inferred from the current Git branch using the patterns in TEAM.json.
Use --member or AI_TEAM_MEMBER only when the current branch is unassigned.
USAGE
}

COMMAND="whoami"
MEMBER_OVERRIDE="${AI_TEAM_MEMBER:-}"
if [[ "${1:-}" != "" && "${1:-}" != --* ]]; then
  COMMAND="$1"
  shift
fi
while [[ "$#" -gt 0 ]]; do
  case "$1" in
    --member)
      [[ "$#" -ge 2 ]] || { usage >&2; exit 2; }
      MEMBER_OVERRIDE="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      printf 'Unknown argument: %s\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

case "$COMMAND" in
  whoami|task|policy|team|handoff|validate) ;;
  *) usage >&2; exit 2 ;;
esac

ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || {
  echo "ERROR: run this command from inside the repository checkout." >&2
  exit 2
}
REMOTE="${AI_TEAM_REMOTE:-origin}"
TEAM_BRANCH="ai/team"
CURRENT_BRANCH="$(git -C "$ROOT" branch --show-current)"

fetch_branch() {
  local branch="$1"
  git -C "$ROOT" fetch --quiet "$REMOTE" "+refs/heads/$branch:refs/remotes/$REMOTE/$branch" || {
    printf 'ERROR: unable to fetch %s/%s. Check remote access and branch existence.\n' "$REMOTE" "$branch" >&2
    return 1
  }
}

fetch_branch "$TEAM_BRANCH"
TEAM_REF="refs/remotes/$REMOTE/$TEAM_BRANCH"
fetch_branch main
MAIN_REF="refs/remotes/$REMOTE/main"
MAIN_SHA="$(git -C "$ROOT" rev-parse "$MAIN_REF")"
TEAM_JSON="$(git -C "$ROOT" show "$TEAM_REF:TEAM.json")"

mapfile -t MEMBER_ROWS < <(TEAM_JSON="$TEAM_JSON" python3 - <<'PY'
import json
import os
data = json.loads(os.environ["TEAM_JSON"])
for member in data["members"]:
    print(f'{member["id"]}\t{member["identity_branch"]}')
PY
)

declare -A MEMBER_BRANCH=()
for row in "${MEMBER_ROWS[@]}"; do
  member_id="${row%%$'\t'*}"
  identity_branch="${row#*$'\t'}"
  MEMBER_BRANCH["$member_id"]="$identity_branch"
done

fetch_member_state() {
  local member_id="$1"
  local member_branch="${MEMBER_BRANCH[$member_id]}"
  fetch_branch "$member_branch"
  local member_ref="refs/remotes/$REMOTE/$member_branch"
  MEMBER_STATE="$(git -C "$ROOT" show "$member_ref:STATE.json")"
  MEMBER_PROFILE="$(git -C "$ROOT" show "$member_ref:MEMBER.md")"
  MEMBER_HANDOFF="$(git -C "$ROOT" show "$member_ref:HANDOFF.md")"
  MEMBER_REF="$member_ref"
}

if [[ "$COMMAND" == "policy" ]]; then
  printf '\n========== SHARED TEAM CONTRACT ==========\n'
  git -C "$ROOT" show "$TEAM_REF:TEAM.md"
  printf '\n========== SHARED POLICY ==========\n'
  git -C "$ROOT" show "$TEAM_REF:POLICY.md"
  printf '\n========== GLOBAL QUEUE ==========\n'
  git -C "$ROOT" show "$TEAM_REF:QUEUE.md"
  exit 0
fi

if [[ "$COMMAND" == "validate" ]]; then
  printf '\n========== VM VALIDATION ==========\n'
  git -C "$ROOT" show "$MAIN_REF:docs/coordination/VM_VALIDATION.md"
  printf '\n========== PROJECT QUALITY REPAIR ==========\n'
  git -C "$ROOT" show "$MAIN_REF:docs/coordination/QUALITY_REPAIR.md"
  exit 0
fi

if [[ "$COMMAND" == "team" ]]; then
  printf 'AI TEAM — %s\n' "$(git -C "$ROOT" rev-parse --short "$TEAM_REF")"
  printf 'Repository: %s\n' "$(basename "$ROOT")"
  printf 'Current checkout: %s\n' "${CURRENT_BRANCH:-DETACHED}"
  printf 'Current main: %s\n' "$MAIN_SHA"
  printf 'Control branch: %s\n' "$TEAM_BRANCH"
  printf '\n========== SHARED TEAM CONTRACT ==========\n'
  git -C "$ROOT" show "$TEAM_REF:TEAM.md"
  printf '\n========== SHARED POLICY ==========\n'
  git -C "$ROOT" show "$TEAM_REF:POLICY.md"
  printf '\n========== GLOBAL QUEUE ==========\n'
  git -C "$ROOT" show "$TEAM_REF:QUEUE.md"
  for member_id in "${!MEMBER_BRANCH[@]}"; do
    fetch_member_state "$member_id"
    printf '\n--- %s (%s) ---\n' "$member_id" "${MEMBER_BRANCH[$member_id]}"
    printf '%s\n' "$MEMBER_STATE" | python3 -m json.tool
  done
  exit 0
fi

if [[ -n "$MEMBER_OVERRIDE" ]]; then
  if [[ -z "${MEMBER_BRANCH[$MEMBER_OVERRIDE]:-}" ]]; then
    printf 'ERROR: unknown member ID: %s\n' "$MEMBER_OVERRIDE" >&2
    printf 'Known member IDs: %s\n' "${!MEMBER_BRANCH[*]}" >&2
    exit 2
  fi
  SELECTED="$MEMBER_OVERRIDE"
else
  MATCH_OUTPUT="$(TEAM_JSON="$TEAM_JSON" CURRENT_BRANCH="$CURRENT_BRANCH" python3 - <<'PY'
import fnmatch
import json
import os

branch = os.environ["CURRENT_BRANCH"]
data = json.loads(os.environ["TEAM_JSON"])
matches = []
for member in data["members"]:
    candidates = [member["identity_branch"], *member.get("branch_patterns", [])]
    if any(fnmatch.fnmatchcase(branch, pattern) for pattern in candidates):
        matches.append(member["id"])
print("\n".join(matches))
PY
)"
  MATCHES=()
  while IFS= read -r match; do
    [[ -n "$match" ]] && MATCHES+=("$match")
  done <<< "$MATCH_OUTPUT"

  if [[ "${#MATCHES[@]}" -ne 1 ]]; then
    echo "ERROR: current branch '$CURRENT_BRANCH' does not identify exactly one AI team member." >&2
    echo "Checkout your identity/task branch or pass --member <id>." >&2
    echo "Identity branches:" >&2
    for member_id in "${!MEMBER_BRANCH[@]}"; do
      printf '  %-16s %s\n' "$member_id" "${MEMBER_BRANCH[$member_id]}" >&2
    done
    exit 2
  fi
  SELECTED="${MATCHES[0]}"
fi

fetch_member_state "$SELECTED"
STATE_JSON="$MEMBER_STATE"
ACTIVE_BRANCH="$(STATE_JSON="$STATE_JSON" python3 - <<'PY'
import json
import os
print(json.loads(os.environ["STATE_JSON"]).get("active_work_branch") or "")
PY
)"
BRANCH_CLASS="$(CURRENT_BRANCH="$CURRENT_BRANCH" IDENTITY_BRANCH="${MEMBER_BRANCH[$SELECTED]}" STATE_JSON="$STATE_JSON" python3 - <<'PY'
import json
import os
state = json.loads(os.environ["STATE_JSON"])
current = os.environ["CURRENT_BRANCH"]
if current == os.environ["IDENTITY_BRANCH"]:
    print("IDENTITY")
elif current == state.get("active_work_branch"):
    print("ACTIVE_WORK")
elif current in state.get("work_branches", {}).get("queued", []):
    print("QUEUED_WORK")
else:
    print("OTHER")
PY
)"
LIVE_ACTIVE_SHA=""
if [[ -n "$ACTIVE_BRANCH" ]]; then
  fetch_branch "$ACTIVE_BRANCH"
  ACTIVE_REF="refs/remotes/$REMOTE/$ACTIVE_BRANCH"
  LIVE_ACTIVE_SHA="$(git -C "$ROOT" rev-parse "$ACTIVE_REF")"
fi

printf 'MEMBER=%s\n' "$SELECTED"
printf 'ROLE=%s\n' "$(TEAM_JSON="$TEAM_JSON" SELECTED="$SELECTED" python3 - <<'PY'
import json, os
for member in json.loads(os.environ["TEAM_JSON"])["members"]:
    if member["id"] == os.environ["SELECTED"]:
        print(member["role"])
        break
PY
)"
printf 'CHECKOUT=%s (%s)\n' "${CURRENT_BRANCH:-DETACHED}" "$BRANCH_CLASS"
printf 'MAIN_SHA=%s\n' "$MAIN_SHA"
printf 'TEAM_SHA=%s\n' "$(git -C "$ROOT" rev-parse --short "$TEAM_REF")"
if [[ -n "$ACTIVE_BRANCH" ]]; then
  printf 'ACTIVE_BRANCH=%s\n' "$ACTIVE_BRANCH"
  printf 'ACTIVE_BRANCH_SHA=%s\n' "$LIVE_ACTIVE_SHA"
fi

case "$COMMAND" in
  whoami)
    STATE_JSON="$STATE_JSON" python3 - <<'PY'
import json, os
s=json.loads(os.environ["STATE_JSON"])
print(f'STATUS={s.get("status","UNKNOWN")}')
print(f'TASK_ID={s.get("current_task_id") or "NONE"}')
print(f'TASK={s.get("current_task_title") or "NONE"}')
print(f'PR={s.get("active_pr") or "NONE"}')
queued = [
    f'{item.get("pr") or item.get("id")}:{item.get("title")}'
    for item in s.get("queue", [])
    if item.get("status") in {"QUEUED", "PARKED"}
]
print("QUEUED=" + (" | ".join(queued) if queued else "NONE"))
PY
    if [[ "$BRANCH_CLASS" == "QUEUED_WORK" ]]; then
      echo "WARNING=checkout is queued, not active" >&2
    elif [[ "$BRANCH_CLASS" == "OTHER" ]]; then
      echo "WARNING=checkout is not this member's identity/active/queued branch" >&2
    fi
    ;;
  task)
    printf '\n========== MEMBER STATE ==========\n'
    printf '%s\n' "$MEMBER_STATE" | python3 -m json.tool
    printf '\n========== ROLE AND TASK ==========\n'
    printf '%s\n' "$MEMBER_PROFILE"
    printf '\n========== LATEST HANDOFF ==========\n'
    printf '%s\n' "$MEMBER_HANDOFF"
    ;;
  handoff)
    printf '\n========== LATEST HANDOFF ==========\n'
    printf '%s\n' "$MEMBER_HANDOFF"
    ;;
esac
