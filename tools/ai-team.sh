#!/usr/bin/env bash
# Read-only AI team identity and task resolver.
# Run from a repository checkout; no files are modified.
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage:
  ai-team.sh [whoami|task|team] [--member <id>]

Commands:
  whoami  Identify the current role and show its identity, authority, task and queue.
  task    Show only the selected member's current assignment and next steps.
  team    Show the roster and all member states.

Identity is inferred from the current Git branch when possible.
Use --member or AI_TEAM_MEMBER only when the current branch is not a member/task branch.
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
  whoami|task|team) ;;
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

# Fetch the five identity refs before resolving an identity. A member's own
# STATE.json is the source of truth for active and queued work branches.
mapfile -t MEMBER_ROWS < <(TEAM_JSON="$TEAM_JSON" python3 - <<'PY'
import json
import os
data = json.loads(os.environ["TEAM_JSON"])
for member in data["members"]:
    print(f'{member["id"]}\t{member["identity_branch"]}')
PY
)

declare -A MEMBER_BRANCH=()
declare -A MEMBER_STATE=()
declare -A MEMBER_PROFILE=()
declare -A MEMBER_HANDOFF=()

for row in "${MEMBER_ROWS[@]}"; do
  member_id="${row%%$'\t'*}"
  identity_branch="${row#*$'\t'}"
  MEMBER_BRANCH["$member_id"]="$identity_branch"
  fetch_branch "$identity_branch"
  member_ref="refs/remotes/$REMOTE/$identity_branch"
  MEMBER_STATE["$member_id"]="$(git -C "$ROOT" show "$member_ref:STATE.json")"
  MEMBER_PROFILE["$member_id"]="$(git -C "$ROOT" show "$member_ref:MEMBER.md")"
  MEMBER_HANDOFF["$member_id"]="$(git -C "$ROOT" show "$member_ref:HANDOFF.md")"
done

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
    printf '\n--- %s (%s) ---\n' "$member_id" "${MEMBER_BRANCH[$member_id]}"
    printf '%s\n' "${MEMBER_STATE[$member_id]}"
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
  MATCHES=()
  for member_id in "${!MEMBER_BRANCH[@]}"; do
    identity_branch="${MEMBER_BRANCH[$member_id]}"
    state_json="${MEMBER_STATE[$member_id]}"
    is_match="$(CURRENT_BRANCH="$CURRENT_BRANCH" IDENTITY_BRANCH="$identity_branch" STATE_JSON="$state_json" python3 - <<'PY'
import json
import os
branch = os.environ["CURRENT_BRANCH"]
identity_branch = os.environ["IDENTITY_BRANCH"]
state = json.loads(os.environ["STATE_JSON"])
branches = state.get("work_branches", {})
known = set(branches.get("active", [])) | set(branches.get("queued", []))
print("yes" if branch == identity_branch or branch in known else "no")
PY
)"
    if [[ "$is_match" == "yes" ]]; then
      MATCHES+=("$member_id")
    fi
  done

  if [[ "${#MATCHES[@]}" -ne 1 ]]; then
    echo "ERROR: current branch '$CURRENT_BRANCH' does not identify exactly one AI team member." >&2
    echo "Checkout your identity branch or an assigned task branch, or pass --member <id>." >&2
    echo "Known identity branches:" >&2
    for member_id in "${!MEMBER_BRANCH[@]}"; do
      printf '  %-16s %s\n' "$member_id" "${MEMBER_BRANCH[$member_id]}" >&2
    done
    exit 2
  fi
  SELECTED="${MATCHES[0]}"
fi

MEMBER_REF="refs/remotes/$REMOTE/${MEMBER_BRANCH[$SELECTED]}"
STATE_JSON="${MEMBER_STATE[$SELECTED]}"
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
print_member() {
  local label="$1"
  local path="$2"
  printf '\n========== %s ==========%s' "$label" $'\n'
  git -C "$ROOT" show "$MEMBER_REF:$path"
  printf '\n'
}

printf '========== AI MEMBER IDENTITY ==========\n'
printf 'Member ID: %s\n' "$SELECTED"
printf 'Identity branch: %s\n' "${MEMBER_BRANCH[$SELECTED]}"
printf 'Current checkout: %s (%s)\n' "${CURRENT_BRANCH:-DETACHED}" "$BRANCH_CLASS"
printf 'Current main: %s\n' "$MAIN_SHA"
printf 'Control branch: %s @ %s\n' "$TEAM_BRANCH" "$(git -C "$ROOT" rev-parse --short "$TEAM_REF")"
if [[ -n "$ACTIVE_BRANCH" ]]; then
  printf 'Assigned active work branch: %s\n' "$ACTIVE_BRANCH"
  printf 'Live remote head: %s\n' "$LIVE_ACTIVE_SHA"
fi
if [[ "$BRANCH_CLASS" == "QUEUED_WORK" ]]; then
  printf 'WARNING: this checkout is queued, not active. Finish the current task before starting this branch.\n' >&2
elif [[ "$BRANCH_CLASS" == "OTHER" ]]; then
  printf 'WARNING: this checkout is not the member identity branch or an assigned active/queued task branch. Confirm scope before editing.\n' >&2
fi
printf '\n%s\n' "${MEMBER_STATE[$SELECTED]}" | python3 -m json.tool

if [[ "$COMMAND" == "whoami" ]]; then
  printf '\n========== SHARED TEAM CONTRACT ==========\n'
  git -C "$ROOT" show "$TEAM_REF:TEAM.md"
  printf '\n========== SHARED POLICY ==========\n'
  git -C "$ROOT" show "$TEAM_REF:POLICY.md"
  printf '\n========== GLOBAL QUEUE ==========\n'
  git -C "$ROOT" show "$TEAM_REF:QUEUE.md"
  printf '\n========== MY ROLE AND AUTHORITY ==========\n'
  print_member "MY MEMBER PROFILE" "MEMBER.md"
  print_member "MY LATEST HANDOFF" "HANDOFF.md"
else
  print_member "MY CURRENT TASK AND QUEUE" "MEMBER.md"
  print_member "MY LATEST HANDOFF" "HANDOFF.md"
fi
