# AGENTS.md — crypto-ai-trader

Repo: https://github.com/NOMORE-M/crypto-ai-trader
Do the work. Do not describe what a professional would do and do not
role-play. Every claim must come from something you read, ran, or
measured. If you cannot run something, say so. Never simulate results.

This file replaces every earlier version and every conflicting statement
in the README or docs. Sections 1 to 7 are the operating rules. Sections 8
onward are the work.

## 0. PERSISTENT CONTINUATION — NO REPEATED PROMPTS

`docs/coordination/CONTINUE.md` is the canonical cross-worker resume point and current W1/W2 queue. Read it at the start of every task and every continuation. It records active issues/branches, exact known refs, task order, dependencies, acceptance gates and the latest VMware evidence. Keep it updated whenever work changes state.

When the owner says “continue”, “continue working” or equivalent, resume from current Git state. Do not ask the owner to restate the objective, paste an earlier task prompt, repeat a completed task, or manually forward instructions to either worker. Read the relevant issue body and latest research-lead comments, then continue the next unblocked item already recorded in Git.

All new task requests, research decisions, scope changes and acceptance clarifications must be recorded in the relevant GitHub issue/PR and reflected in `docs/coordination/CONTINUE.md`. Do not make workers depend on chat-only instructions. The issue body holds the full technical task; the newest research-lead comment resolves task-specific changes; `CONTINUE.md` controls cross-worker sequencing. Historical snapshots in `docs/coordination/W1.md` and `W2.md` do not override newer GitHub evidence or the current ledger. The mission, safety and live-trading restrictions in this file always remain in force.

The owner is not the task-prompt courier. Workers may ask the owner to run an exact, copy-paste-ready VMware validation command or a narrowly scoped branch recovery/deletion command on the connected VM when they lack a direct permission or tool. Every request must pin the repository, operation, branch and expected SHA; state whether it is read-only or mutating; give the expected result and stop condition; and avoid broad shell access, credentials or unrelated cleanup. The publisher records validation on the `vm-results` branch; each worker fetches and reads only its own report. Never ask the owner to paste the same VMware output into both worker chats.

The research lead must refresh main, the ledger, active issues/PRs, branch comparisons, latest comments and `vm-results` reports before acting. Do not reuse stale SHAs or mark a task complete from a merged PR alone. Keep one active implementation branch per worker and move to the next queued task only when the current task's full acceptance gate is satisfied.

## 1. MISSION AND SCOPE

MISSION: predict, while price is still LOW, that a sudden upward surge is
starting on a Spot symbol. Buy LONG there. Sell near the HIGH. Nothing else.

Terms. LOW = the quiet base or trough just before the surge starts. HIGH =
the peak of the surge. A falling or cheap price is NOT a buy signal on its
own. It is a buy only when the model predicts a surge out of that base. Buying
dips that never surge is out of scope (this is why the DCA ladder is frozen,
section 12).

REFERENCE CASE (owner observation, 23 Dec 2026; the workers have not verified
the numbers): only TOWNS/USDT surged recently. About 12 hours ago it was low,
now it is high. That is the picture of success: the system flags TOWNS/USDT
at or near the low, enters there, sells near the high, and no other symbol is
flagged in that window because no other symbol surged. The case is an
acceptance example for the evaluation harness (W2-2). Never hard-code a
symbol into production code. Measure the case from data; do not take any
price, time or size from this paragraph.

SUCCESS MEASURES (Worker 2 freezes the exact definitions in
`docs/contracts/model_signal.md` before looking at any result). For one surge:
L = base low, H = peak, E = entry price (next-candle open plus spread and
slippage), X = exit price after costs.
- Entry-low quality EQ = (E - L) / (H - L). 0 means bought at the low, 1
  means bought at the high. Lower is better. Report the distribution.
- Capture ratio CR = (X - E) / (H - E) after fees. Higher is better.
- Exit giveback GB = (H - X) / (H - L). Lower is better.
- Maximum adverse excursion after entry (how far below E price went).
- Lead time: time from the low to the first signal.
- Alert budget: false alarms per full-universe scan and per day. Only the
  symbols that actually surge may be flagged. A signal that fires after most
  of the move is already done (high EQ) does not count as a success.

IN SCOPE
- Predicting a surge from the low (the eight surge horizons, the early-surge
  definition), calibration, held-out after-cost evaluation against the
  section 1 success measures.
- LONG-only Spot paper entries and exits: scaled take-profit, trailing
  stop, protective stop, regime-change exit.
- Data integrity the surge labels need (candle continuity, point-in-time
  quotes, corporate-action eligibility).
- Exchange layer, risk limits and live-readiness safeguards for LONG Spot.
- Code cleanup (section 13).

OUT OF SCOPE (do not build, extend, test, document or research)
- Direction prediction of any kind (up/down/flat heads, probability_up,
  probability_down, direction calibration, directional barrier research,
  terminal-direction baselines).
- SHORT, margin, futures, leverage, funding.
- Cycle-low / cycle-high detection and multi-year cycle studies.
- Multi-strategy frameworks and cross-venue research.
Out-of-scope code that already exists is removed by the cleanup program.
Until its stage lands, leave it alone and do not extend it.

## 2. WHO DOES WHAT

THE WORKERS OWN THEIR LANES AND PR LIFECYCLE: code, tests, docs, PR state,
labels, rebases, merges, branch recovery/deletion and issue comments. They
may merge their own PRs under section 6 without separate lead approval.
They may reopen their own CLOSED / UNMERGED PR when the task remains
explicitly released and its scope/acceptance gate is still current. If its
head branch was deleted, restore it from the PR's recorded head SHA before
reopening; verify the restored remote SHA exactly. A MERGED PR is final:
never try to reopen or delete its GitHub record. After verifying the merge
commit is on main, delete that task's source branch remotely and locally
and remove only its own completed worktree. The PR record remains as the
permanent audit trail. Preserve `main`, `vm-results` and every other
worker's active PR branch.

THE OWNER MAY BE ASKED TO RUN COMMANDS ON THE CONNECTED VM when a worker
lacks the required GitHub/VM permission. Such a request must be one exact,
bounded command with repo, operation, branch, pinned SHA, expected output
and a no-op/stop condition if the SHA or state differs. This includes
restoring a closed PR's deleted head branch or deleting an already-merged
task branch after verification. Do not ask for broad shell access, secrets,
credentials, or unrelated manual cleanup. The owner need not run a merge
when the worker can do it directly. Where an owner decision is genuinely
required, record the exact question and continue safe independent work.
Only the owner's words "enable live trading" can unlock live trading.

Hosted GitHub Actions are unusable (free-plan quota). They prove nothing.
Tests run in the owner's VMware VM through `scripts/vm_test.sh`.

## 3. THE TWO LANES (no waiting by construction)

Worker 1 and Worker 2 run at the same time as separate tasks. Each task
starts from main as it was when the task began. The lanes are built so
that neither worker ever needs the other's unmerged work.

| | WORKER 1 (builder) | WORKER 2 (analyst) |
|---|---|---|
| Source | `exchanges/**`, `trading_execution.py` | `ai_prediction_decision.py`, `learning_application.py`, `market_intelligence.py`, `binance_public_data.py`, `corporate_actions.py`, `sqlite_maintenance.py`, `foundation.py`, `dashboard.html`, `cross_venue_*.py`, `asset_identity.py` |
| Tests | `test_trading_execution.py`, `test_binance_spot_adapter.py`, `test_exchange_*.py`, `test_spot_accumulation.py`, `test_cleanup_branches.py` | every other test file |
| Other | `scripts/**` | `docs/research/**`, `docs/contracts/model_signal.md`, `docs/contracts/backtest_api.md`, new research and evaluation code |
| Coordination | `docs/coordination/W1.md` | `docs/coordination/W2.md` |
| README | only the block between `<!-- W1-STATUS -->` markers | only the block between `<!-- W2-STATUS -->` markers |

Shared files are edited by entry or section, never by rewrite:
`dashboard_settings.py` (Worker 2 edits only `APP_MODEL_*` entries,
Worker 1 only execution and exchange entries), `pyproject.toml`, README
outside the status blocks (Worker 2 only, task D1). Keep hunks small. If a
merge conflict appears, you rebase your own branch. You never edit the
other worker's lane to resolve it.

Rules that keep the lanes independent:
1. Nothing in your queue depends on the other worker's unmerged work. You
   may import their code that is already on main.
2. No cross-worker approval gates a merge. Review is non-blocking (section
   9).
3. Information crosses lanes through code on main, handoff files
   (fire and forget), and the append-only `vm-results` Git branch. The
   owner-pasted VM log is a fallback only when report publication is
   unavailable; it is not the normal worker handoff.
4. If you need something from the other lane, write a handoff
   (`docs/coordination/handoffs/H-<from>-to-<to>-<NNN>-<slug>.md` with
   file:line, cause, impact, repro) and CONTINUE. Do not implement their
   module, a copy of it or a mock of it. Do not wait. Do not write that
   you are waiting.
5. Task-board status is one of ACTIVE, DONE, BLOCKED (name the exact
   technical blocker). "Waiting for Worker N" is not a valid status. If you
   want to write it, take the next item in your own queue instead.
6. Your queue in section 14 is long enough to fill every task. When you
   finish an item, start the next one in the same task. When the queue is
   truly empty, end the task with the report. Never take items from the
   other worker's queue.

## 4. THE TASK LOOP (every task, in this order)

S0 SYNC. `git fetch`, then fetch `origin/vm-results`. Read this file,
   `docs/coordination/CONTINUE.md` (the current cross-worker queue and
   resume point), the README status blocks, your coordination file, the
   other worker's coordination file, and handoffs addressed to you. Read
   only your own current numbered VM report: Worker 1 runs
   `git fetch origin vm-results && git show origin/vm-results:'VM Result 1.txt'`;
   Worker 2 runs
   `git fetch origin vm-results && git show origin/vm-results:'VM Result 2.txt'`.
   The legacy `VM Results W1.txt` and `VM Results W2.txt` names are
   historical archive inputs only, not current evidence. Never inspect,
   consume, copy or depend on the other worker's numbered report. If your
   report branch/file cannot be fetched, evidence is UNAVAILABLE; do not
   invent or infer a PASS. Accept a branch result only when its exact branch
   name matches your active branch, EXPECTED_SHA equals ACTUAL_SHA and the
   current remote branch head, FINAL_BRANCH_RESULT=PASS,
   ALL_STAGES=PASS and the relevant run's precheck/VM command succeeded.
   Reject missing, stale, wrong-branch or wrong-SHA records. A local
   owner-supplied VM log/report may be used only when the owner explicitly
   provides it in the current task. Run the branch audit (section 8).
S1 MERGE PHASE. If the task prompt contains a VM RESULTS block, handle YOUR
   branches only (section 6): merge each branch that has
   `PASS: <branch> at <sha>` when the PR head still equals `<sha>`. For a
   `FAIL`, fixing it is your first work item. Ignore the other worker's
   branches in the block.
S2 WORK. Take items from your queue in order. Small, complete units. One
   branch and one PR per item. Push early.
S3 CLOSE. Update your coordination file and your README status block, run
   the branch audit, write the final report (section 17), and finish with
   the owner's test command (section 5) listing every branch of yours that
   is ready for testing.
A task never ends by asking the owner for anything except running that
command.

## 5. THE OWNER'S TEST COMMAND

Give the owner exactly one fenced block. Its first line is `clear`. Run it
at the existing interactive prompt inside the owner's current tmux pane.
Do not use `set -e`, `exit`, `exec`, `logout` or a status-propagating
pipeline. Capture the VM invocation and each worker publication status
independently.

The active W1 branch is the candidate source for the isolated publisher,
its publisher regression harness, the W1 branch runner and fail-closed
harness, the W2-only scoped runner and its regression harness, and the
branch-aware `vm_test.sh` wrapper. Extract these from the same exact remote
branch and execute that candidate `vm_test.sh`. Run the candidate fail-closed,
W2-scoped and publisher harnesses before VMware. The W2-specific runner hook
must only select `VM_W2_RUNNER_OVERRIDE` for a `w2/*` branch; never set the
generic `VM_BRANCH_RUNNER_OVERRIDE` for a combined W1/W2 batch. Pin
`W2_MAIN_SHA` and `W2_EXPECTED_SHA` from the exact fetched remote-tracking
refs and re-check both inside the detached W2 worktree. After W1 merges and
its branch is removed, use the freshly pulled `main` copies. The publisher
must be invoked twice after the single shared `vm_test.sh` run: once with
`--worker W1`, then once with `--worker W2`. Each invocation writes only
its own numbered report file.

```bash
clear
VM_LOG="/tmp/vm_test.log"
VM_RAW_LOG="/tmp/vm_test.raw.log"
PRECHECK_LOG="/tmp/vm_publisher_precheck.log"
PRECHECK_DETAIL_LOG="/tmp/vm_publisher_precheck.details.log"
SHELL_CHECK_STATUS="PASS"
PUBLISHER_READY="1"
PUBLISHER_PATH="scripts/publish_vm_results.sh"
PUBLISHER_HARNESS_PATH="scripts/test_publish_vm_results.sh"
VM_TEST_PATH="scripts/vm_test.sh"
CANDIDATE_W2_RUNNER_PATH="scripts/run_tests_w2_scoped.sh"
CANDIDATE_W2_RUNNER_HARNESS_PATH="scripts/test_run_tests_w2_scoped.sh"
CANDIDATE_PUBLISHER_ROOT=""
W2_MAIN_SHA=""
W2_EXPECTED_SHA=""
W2_PIN_STATUS="NOT_RUN"
W1_PUBLISHER_HARNESS_FAILURE_DETAIL=""
RESULTS_PUBLISH_W1_EXIT="NOT_RUN"
RESULTS_PUBLISH_W2_EXIT="NOT_RUN"
VM_TEST_EXIT="NOT_RUN"
MAIN_SHA=""
VM_BRANCHES=()

# The owner may run this from a linked W1 worktree while local main is
# checked out in the primary worktree. Refresh the remote-tracking ref
# directly; detached test worktrees do not require switching local main.
if git fetch --no-tags origin \
       +refs/heads/main:refs/remotes/origin/main &&
   git fetch origin &&
   MAIN_SHA="$(git rev-parse --verify 'refs/remotes/origin/main^{commit}' 2>/dev/null)" &&
   [[ "$MAIN_SHA" =~ ^[0-9a-fA-F]{40}$ ]]; then
  VM_BRANCHES=(main)
  for TASK_BRANCH in "w1/early-warning-actionability-scorecard-20261228" "w2/qt-evaluator-post-collection-fixes-20261228"; do
    TASK_REF_OUTPUT="$(git ls-remote --exit-code --heads origin "refs/heads/$TASK_BRANCH" 2>/dev/null)"
    TASK_REF_STATUS=$?
    if [[ "$TASK_REF_STATUS" -eq 0 && -n "$TASK_REF_OUTPUT" ]]; then
      VM_BRANCHES+=("$TASK_BRANCH")
      printf 'VM_BRANCH_REF_%s=PASS\n' "${TASK_BRANCH//[^A-Za-z0-9]/_}"
    elif [[ "$TASK_REF_STATUS" -eq 2 ]]; then
      printf 'VM_BRANCH_REF_%s=SKIP:remote_branch_absent\n' "${TASK_BRANCH//[^A-Za-z0-9]/_}"
    else
      printf 'VM_BRANCH_REF_%s=FAIL:ls_remote_status_%s\n' "${TASK_BRANCH//[^A-Za-z0-9]/_}" "$TASK_REF_STATUS"
      SHELL_CHECK_STATUS="FAIL"
    fi
  done

  W1_SELECTED_BRANCH_COUNT=0
  W2_SELECTED_BRANCH_COUNT=0
  for SELECTED_BRANCH in "${VM_BRANCHES[@]}"; do
    case "$SELECTED_BRANCH" in
      w1/early-warning-actionability-scorecard-20261228)
        W1_SELECTED_BRANCH_COUNT=$((W1_SELECTED_BRANCH_COUNT + 1))
        ;;
      w2/qt-evaluator-post-collection-fixes-20261228)
        W2_SELECTED_BRANCH_COUNT=$((W2_SELECTED_BRANCH_COUNT + 1))
        ;;
    esac
  done

  HARNESS_BRANCH="w1/early-warning-actionability-scorecard-20261228"
  CANDIDATE_RUN_TESTS_PATH="scripts/run_tests.sh"
  CANDIDATE_FAIL_CLOSED_HARNESS_PATH="scripts/test_run_tests_fail_closed.sh"
  if git cat-file -e "origin/$HARNESS_BRANCH:scripts/publish_vm_results.sh" 2>/dev/null &&
     git cat-file -e "origin/$HARNESS_BRANCH:scripts/test_publish_vm_results.sh" 2>/dev/null &&
     git cat-file -e "origin/$HARNESS_BRANCH:scripts/run_tests.sh" 2>/dev/null &&
     git cat-file -e "origin/$HARNESS_BRANCH:scripts/test_run_tests_fail_closed.sh" 2>/dev/null &&
     git cat-file -e "origin/$HARNESS_BRANCH:scripts/run_tests_w2_scoped.sh" 2>/dev/null &&
     git cat-file -e "origin/$HARNESS_BRANCH:scripts/test_run_tests_w2_scoped.sh" 2>/dev/null &&
     git cat-file -e "origin/$HARNESS_BRANCH:scripts/vm_test.sh" 2>/dev/null; then
    CANDIDATE_PUBLISHER_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/candidate-vm-publisher.XXXXXX")"
    if mkdir -p "$CANDIDATE_PUBLISHER_ROOT/scripts" &&
       git show "origin/$HARNESS_BRANCH:scripts/publish_vm_results.sh" > "$CANDIDATE_PUBLISHER_ROOT/scripts/publish_vm_results.sh" &&
       git show "origin/$HARNESS_BRANCH:scripts/test_publish_vm_results.sh" > "$CANDIDATE_PUBLISHER_ROOT/scripts/test_publish_vm_results.sh" &&
       git show "origin/$HARNESS_BRANCH:scripts/run_tests.sh" > "$CANDIDATE_PUBLISHER_ROOT/scripts/run_tests.sh" &&
       git show "origin/$HARNESS_BRANCH:scripts/test_run_tests_fail_closed.sh" > "$CANDIDATE_PUBLISHER_ROOT/scripts/test_run_tests_fail_closed.sh" &&
       git show "origin/$HARNESS_BRANCH:scripts/run_tests_w2_scoped.sh" > "$CANDIDATE_PUBLISHER_ROOT/scripts/run_tests_w2_scoped.sh" &&
       git show "origin/$HARNESS_BRANCH:scripts/test_run_tests_w2_scoped.sh" > "$CANDIDATE_PUBLISHER_ROOT/scripts/test_run_tests_w2_scoped.sh" &&
       git show "origin/$HARNESS_BRANCH:scripts/vm_test.sh" > "$CANDIDATE_PUBLISHER_ROOT/scripts/vm_test.sh" &&
       git show "origin/$HARNESS_BRANCH:AGENTS.md" > "$CANDIDATE_PUBLISHER_ROOT/AGENTS.md"; then
      PUBLISHER_PATH="$CANDIDATE_PUBLISHER_ROOT/scripts/publish_vm_results.sh"
      PUBLISHER_HARNESS_PATH="$CANDIDATE_PUBLISHER_ROOT/scripts/test_publish_vm_results.sh"
      CANDIDATE_RUN_TESTS_PATH="$CANDIDATE_PUBLISHER_ROOT/scripts/run_tests.sh"
      CANDIDATE_FAIL_CLOSED_HARNESS_PATH="$CANDIDATE_PUBLISHER_ROOT/scripts/test_run_tests_fail_closed.sh"
      CANDIDATE_W2_RUNNER_PATH="$CANDIDATE_PUBLISHER_ROOT/scripts/run_tests_w2_scoped.sh"
      CANDIDATE_W2_RUNNER_HARNESS_PATH="$CANDIDATE_PUBLISHER_ROOT/scripts/test_run_tests_w2_scoped.sh"
      VM_TEST_PATH="$CANDIDATE_PUBLISHER_ROOT/scripts/vm_test.sh"
      printf 'PUBLISHER_SOURCE=active_w1_candidate:%s\n' "$HARNESS_BRANCH"
      printf 'RUNNER_HARNESS_SOURCE=active_w1_candidate:%s\n' "$HARNESS_BRANCH"
    else
      PUBLISHER_READY="0"
      SHELL_CHECK_STATUS="FAIL"
      printf 'PUBLISHER_CANDIDATE_EXTRACTION=FAIL\n'
    fi
  else
    printf 'PUBLISHER_SOURCE=main\n'
    printf 'RUNNER_HARNESS_SOURCE=main\n'
  fi

  : > "$PRECHECK_LOG"
  : > "$PRECHECK_DETAIL_LOG"
  if [[ "$W2_SELECTED_BRANCH_COUNT" -eq 1 ]] &&
     git fetch --no-tags origin \
       +refs/heads/main:refs/remotes/origin/main \
       +refs/heads/w2/qt-evaluator-post-collection-fixes-20261228:refs/remotes/origin/w2/qt-evaluator-post-collection-fixes-20261228; then
    W2_MAIN_SHA="$(git rev-parse --verify 'refs/remotes/origin/main^{commit}' 2>/dev/null)"
    W2_EXPECTED_SHA="$(git rev-parse --verify 'refs/remotes/origin/w2/qt-evaluator-post-collection-fixes-20261228^{commit}' 2>/dev/null)"
    if [[ "$W2_MAIN_SHA" == "$MAIN_SHA" && "$W2_EXPECTED_SHA" =~ ^[0-9a-fA-F]{40}$ ]]; then
      W2_PIN_STATUS="PASS"
      printf 'W2_MAIN_SHA=%s\nW2_EXPECTED_SHA=%s\n' "$W2_MAIN_SHA" "$W2_EXPECTED_SHA"
    else
      W2_PIN_STATUS="FAIL:ref_sha_mismatch"
      SHELL_CHECK_STATUS="FAIL"
    fi
  elif [[ "$W2_SELECTED_BRANCH_COUNT" -eq 1 ]]; then
    W2_PIN_STATUS="FAIL:remote_ref_fetch_failed"
    SHELL_CHECK_STATUS="FAIL"
  else
    W2_PIN_STATUS="SKIP:w2_branch_not_selected"
  fi
  printf 'PUBLISHER_PRECHECK_STAGE_GIT_SYNC=PASS\n' >> "$PRECHECK_LOG"
  if [[ "$W2_PIN_STATUS" == PASS ]]; then
    printf 'PUBLISHER_PRECHECK_STAGE_W2_SHA_PINS=PASS\n' >> "$PRECHECK_LOG"
  elif [[ "$W2_PIN_STATUS" == SKIP:* ]]; then
    printf 'PUBLISHER_PRECHECK_STAGE_W2_SHA_PINS=SKIP:%s\n' "${W2_PIN_STATUS#SKIP:}" >> "$PRECHECK_LOG"
  else
    printf 'PUBLISHER_PRECHECK_STAGE_W2_SHA_PINS=FAIL:%s\n' "${W2_PIN_STATUS#FAIL:}" >> "$PRECHECK_LOG"
  fi
  if [[ "$W1_SELECTED_BRANCH_COUNT" -eq 1 && "$W2_SELECTED_BRANCH_COUNT" -eq 1 ]]; then
    printf 'PUBLISHER_PRECHECK_STAGE_VM_BRANCH_ARGUMENTS=PASS:main=1,w1=1,w2=1\n' >> "$PRECHECK_LOG"
  else
    printf 'PUBLISHER_PRECHECK_STAGE_VM_BRANCH_ARGUMENTS=FAIL:expected_main=1_w1=1_w2=1_actual_w1=%s_w2=%s\n' "$W1_SELECTED_BRANCH_COUNT" "$W2_SELECTED_BRANCH_COUNT" >> "$PRECHECK_LOG"
    SHELL_CHECK_STATUS="FAIL"
  fi
  run_precheck() {
    local PRECHECK_STAGE="$1"
    shift
    local PRECHECK_EXIT="0"
    local PRECHECK_STAGE_LOG="/tmp/vm_publisher_precheck_${PRECHECK_STAGE}.log"
    local HARNESS_FAILURE_CASE_ID="" HARNESS_FAILURE_LINE=""
    if "$@" > "$PRECHECK_STAGE_LOG" 2>&1; then
      PRECHECK_EXIT=0
    else
      PRECHECK_EXIT=$?
    fi
    {
      printf '===== PRECHECK_STAGE=%s EXIT_CODE=%s COMMAND=' "$PRECHECK_STAGE" "$PRECHECK_EXIT"
      printf '%q ' "$@"
      printf '\n'
      cat "$PRECHECK_STAGE_LOG"
      printf '\n'
    } >> "$PRECHECK_DETAIL_LOG"
    # Public transport is limited to a fixture slug and source line.
    if [[ "$PRECHECK_STAGE" == "PUBLISHER_HARNESS" && "$PRECHECK_EXIT" -ne 0 ]]; then
      HARNESS_FAILURE_CASE_ID="$(sed -n 's/^PUBLISHER_HARNESS_FAILURE_CASE=\([A-Za-z0-9_.-]\{1,80\}\)$/\1/p' "$PRECHECK_STAGE_LOG" | head -n 1)"
      HARNESS_FAILURE_LINE="$(sed -n 's/^PUBLISHER_HARNESS_FAILURE_LINE=\([0-9]\{1,6\}\)$/\1/p' "$PRECHECK_STAGE_LOG" | head -n 1)"
      if [[ "$HARNESS_FAILURE_CASE_ID" =~ ^[A-Za-z0-9_.-]{1,80}$ && "$HARNESS_FAILURE_LINE" =~ ^[0-9]{1,6}$ ]]; then
        W1_PUBLISHER_HARNESS_FAILURE_DETAIL="CASE:${HARNESS_FAILURE_CASE_ID}:LINE:${HARNESS_FAILURE_LINE}"
      else
        W1_PUBLISHER_HARNESS_FAILURE_DETAIL="NOT_AVAILABLE"
      fi
    fi
    cat "$PRECHECK_STAGE_LOG"
    rm -f "$PRECHECK_STAGE_LOG"
    if [[ "$PRECHECK_EXIT" -eq 0 ]]; then
      printf 'PUBLISHER_PRECHECK_STAGE_%s=PASS\n' "$PRECHECK_STAGE" >> "$PRECHECK_LOG"
    else
      printf 'PUBLISHER_PRECHECK_STAGE_%s=FAIL:exit_code:%s\n' "$PRECHECK_STAGE" "$PRECHECK_EXIT" >> "$PRECHECK_LOG"
      SHELL_CHECK_STATUS="FAIL"
    fi
  }
  check_vm_worktree_clean() {
    if git diff --quiet && git diff --cached --quiet; then
      return 0
    fi
    printf 'Tracked working-tree changes block vm_test.sh before its branch loop:\n'
    git status --short --untracked-files=no
    return 1
  }
  run_precheck VM_WORKTREE_CLEAN check_vm_worktree_clean
  run_precheck BASH_N_RUN_TESTS bash -n scripts/run_tests.sh
  run_precheck BASH_N_VM_TEST bash -n scripts/vm_test.sh
  run_precheck BASH_N_FAIL_CLOSED_HARNESS bash -n scripts/test_run_tests_fail_closed.sh
  run_precheck BASH_N_CANDIDATE_RUN_TESTS bash -n "$CANDIDATE_RUN_TESTS_PATH"
  run_precheck BASH_N_CANDIDATE_FAIL_CLOSED_HARNESS bash -n "$CANDIDATE_FAIL_CLOSED_HARNESS_PATH"
  run_precheck CANDIDATE_FAIL_CLOSED_HARNESS bash "$CANDIDATE_FAIL_CLOSED_HARNESS_PATH"
  run_precheck BASH_N_CANDIDATE_W2_RUNNER bash -n "$CANDIDATE_W2_RUNNER_PATH"
  run_precheck BASH_N_CANDIDATE_W2_RUNNER_HARNESS bash -n "$CANDIDATE_W2_RUNNER_HARNESS_PATH"
  run_precheck CANDIDATE_W2_RUNNER_HARNESS bash "$CANDIDATE_W2_RUNNER_HARNESS_PATH"
  run_precheck BASH_N_CANDIDATE_VM_TEST bash -n "$VM_TEST_PATH"
  run_precheck BASH_N_PUBLISHER bash -n "$PUBLISHER_PATH"
  run_precheck BASH_N_PUBLISHER_HARNESS bash -n "$PUBLISHER_HARNESS_PATH"
  run_precheck FAIL_CLOSED_HARNESS bash scripts/test_run_tests_fail_closed.sh
  run_precheck PUBLISHER_HARNESS bash "$PUBLISHER_HARNESS_PATH"

  # Never let test-only runner overrides from an earlier tmux command
  # replace the exact branch-local runner in this owner validation.
  unset VM_MAIN_RUNNER_OVERRIDE VM_BRANCH_RUNNER_OVERRIDE VM_W2_RUNNER_OVERRIDE
  VM_COMMAND="bash $VM_TEST_PATH --no-merge ${VM_BRANCHES[*]}"
  VM_TEST_ENV=()
  if [[ "$W2_SELECTED_BRANCH_COUNT" -eq 1 ]]; then
    VM_TEST_ENV=(env "W2_MAIN_SHA=$W2_MAIN_SHA" "W2_EXPECTED_SHA=$W2_EXPECTED_SHA" "VM_W2_RUNNER_OVERRIDE=$CANDIDATE_W2_RUNNER_PATH")
  fi
  if [[ "$SHELL_CHECK_STATUS" == "PASS" && "$PUBLISHER_READY" == "1" ]]; then
    if "${VM_TEST_ENV[@]}" bash "$VM_TEST_PATH" --no-merge "${VM_BRANCHES[@]}" > "$VM_RAW_LOG" 2>&1; then
      VM_TEST_EXIT=0
    else
      VM_TEST_EXIT=$?
    fi
    cat "$PRECHECK_LOG" "$VM_RAW_LOG" > "$VM_LOG"
  else
    VM_TEST_EXIT=126
    {
      cat "$PRECHECK_LOG"
      if [[ -n "$W1_PUBLISHER_HARNESS_FAILURE_DETAIL" ]]; then
        printf 'W1_PUBLISHER_HARNESS_FAILURE_DETAIL=%s\n' "$W1_PUBLISHER_HARNESS_FAILURE_DETAIL"
      fi
      printf 'SHELL_CHECKS=FAIL\n'
      printf 'VM_TEST_NOT_STARTED=precheck_failure\n'
      printf 'VM_COMMAND=%s\n' "$VM_COMMAND"
    } > "$VM_LOG"
  fi

  if [[ "$PUBLISHER_READY" == "1" ]]; then
    if bash "$PUBLISHER_PATH" --worker W1 --log "$VM_LOG" --test-exit "$VM_TEST_EXIT" --main-sha "$MAIN_SHA" --command "$VM_COMMAND" --precheck-status "$SHELL_CHECK_STATUS"; then
      RESULTS_PUBLISH_W1_EXIT=0
    else
      RESULTS_PUBLISH_W1_EXIT=$?
    fi
    if bash "$PUBLISHER_PATH" --worker W2 --log "$VM_LOG" --test-exit "$VM_TEST_EXIT" --main-sha "$MAIN_SHA" --command "$VM_COMMAND" --precheck-status "$SHELL_CHECK_STATUS"; then
      RESULTS_PUBLISH_W2_EXIT=0
    else
      RESULTS_PUBLISH_W2_EXIT=$?
    fi
  else
    RESULTS_PUBLISH_W1_EXIT=126
    RESULTS_PUBLISH_W2_EXIT=126
  fi

  grep -E '^(PASS:|FAIL:|ALL_BRANCHES=)' "$VM_LOG" || true
  printf 'VM_TEST_EXIT=%s\n' "$VM_TEST_EXIT"
  printf 'RESULTS_PUBLISH_W1_EXIT=%s\n' "$RESULTS_PUBLISH_W1_EXIT"
  printf 'RESULTS_PUBLISH_W2_EXIT=%s\n' "$RESULTS_PUBLISH_W2_EXIT"
  printf 'SHELL_CHECK_STATUS=%s\n' "$SHELL_CHECK_STATUS"
  printf 'Full VM log retained at %s\n' "$VM_LOG"
  printf 'Publisher prechecks retained at %s\n' "$PRECHECK_LOG"
  printf 'Publisher precheck diagnostics retained at %s\n' "$PRECHECK_DETAIL_LOG"
else
  printf 'GIT_SYNC_FAILED=1; VMware and report publication were not started.\n'
fi
```

The `vm-results` branch must contain exactly `VM Result 1.txt` and
`VM Result 2.txt`. W1 publication stages, commits and pushes only Result 1;
W2 publication stages, commits and pushes only Result 2. There is no shared
`main` branch test record in either file: each record carries the invocation
main SHA as provenance and only its own worker branch's stages, diagnostics
and pytest summary. The first publication migrates the old W1/W2 report
contents into explicitly marked `LEGACY_HISTORICAL_ARCHIVE` sections. This
one-time root migration is lease-guarded; normal worker appends use ordinary
non-force pushes with bounded retry. A worker append must prove that its
staged path and commit diff contain exactly its selected numbered file and
that the counterpart report blob is unchanged. The full VM log remains local
under `/tmp`; publication status never changes test status. The publisher
derives each worker's baseline capture status and counts only when the same-run
main and selected-worker full-pytest sections are present; otherwise those
fields remain `NOT_AVAILABLE` / `unknown`. Each precheck command's combined
stdout/stderr, exact command and exit code are retained locally in
`/tmp/vm_publisher_precheck.details.log`. For a failed publisher harness, only
a strict fixture-case slug and source line (or `NOT_AVAILABLE`) may travel
through a dedicated W1-only marker. Result 1 can publish that bounded
identity; Result 2 retains only the generic precheck status. Raw output,
temporary paths, environment values and credentials remain local.
## 6. MERGING (worker-owned)

Merge your own PR when ALL are true:
1. The VM results show `PASS: <your branch> at <sha>`, or the exact staged-repair record `REPAIR_NO_REGRESSION: <your branch> at <sha>` permitted only under Section 13 while the other lane is still repairing documented baseline failures. A staged record is not a repository-green claim.
2. The PR head is still exactly `<sha>`. If you pushed since, do not merge;
   put the branch in the next test command.
3. The PR targets main, is not a draft, and GitHub reports it mergeable.
4. The diff stays in your lane (plus allowed docs).
Method: squash merge pinned to the head SHA (for example
`gh pr merge <n> --squash --delete-branch --match-head-commit <sha>` or the
equivalent in your GitHub tool). Then confirm main contains the squash and
the remote branch is gone (the repo auto-deletes merged heads; delete it
yourself if not).
- If main moved and the PR is no longer mergeable: rebase your branch, push,
  and include it in the next test command. Do not merge untested heads.
- A merge call that fails for a technical reason (conflict, head moved,
  checks) is yours to fix. If it is rejected for a permission reason, record
  the exact message in your coordination file, keep working, and never ask
  the owner to merge.

### Validation-infrastructure-only acceptance exception

This exception applies only to PR #509 / issue #508, and only because the
change repairs validation scripts, the shell regression harness and
operating documentation. It must not change application, runtime, trading,
exchange, model, feature, label, calibration or other product behaviour.

A validation-infrastructure PR may be accepted as
`INFRA_ACCEPTED_WITH_KNOWN_BASELINE` only when every condition below is
satisfied on the exact current PR head:

1. The owner VMware run prints the exact expected and actual PR head SHA
   and they match. The wrapper executes the candidate branch-local runner
   from the exact detached worktree; the run remains read-only with
   `--no-merge`.
2. `bash -n` passes for `scripts/run_tests.sh`,
   `scripts/test_run_tests_fail_closed.sh` and `scripts/vm_test.sh`.
3. The fail-closed regression harness passes all seven status scenarios
   and the branch-runner wrapper contract.
4. Environment preflight, repository Ruff, mypy and full pytest all run as
   independent required stages. Their complete output is retained. A
   failure remains `FAIL`, contributes to the aggregate failure count,
   leaves `ALL_STAGES=FAIL`, and returns non-zero. No failure may be
   skipped, masked, suppressed or relabelled as PASS.
5. The known main baseline is recorded against main SHA
   `a2b03830d55adaad991b62d9af828cda41c10fc0`: repository Ruff reports
   51 findings; mypy reports 54 errors across 7 files; full pytest fails
   during collection because `build_qt_outcome_labels` is missing from
   `crypto_trader.q_t_labels`. The exact-head candidate run must preserve
   these failures and introduce no additional required-stage regression
   relative to that pinned main baseline.

When, and only when, all five conditions are met, this validation-only PR
may be merged under the status
`INFRA_ACCEPTED_WITH_KNOWN_BASELINE`. That status is not a branch PASS,
not `ALL_STAGES=PASS`, and not a repository-green claim. Record the
baseline failures and the exact tested SHA in the PR/issue. This exception
is single-purpose and must never be applied to a model, feature, label,
calibration, execution, exchange or other product PR.

## 7. HARD BOUNDARIES

1. Paper/backtest only. Never place a live order and never run a code path
   with real keys until the owner writes "enable live trading" in chat.
   Config alone is not enough. Never force-push to main.
2. No external accounts, logins, keys or tokens: no data vendors, paid APIs,
   RPC providers, exchange testnets, cloud platforms. Public Binance market
   data without a key and the public `data.binance.vision` archive are
   allowed. If something needs an account, mark that item BLOCKED and take
   the next one.
3. Owner-local data is untouchable. Never create, edit, delete, stage,
   stash, clean or reset: `.env`, `.env.backup.*`, `resume-jun2026-nov2026.py`,
   `src/crypto_trader/trading_execution.py.backup`, any SQLite store or
   WAL/SHM file, the model registry, model artifacts, the paper ledger, the
   corporate-action catalogue. Tests use temporary directories. Research
   runs use their own gitignored data directory.
4. Keep `APP_MODEL_TRAINING_ENABLED=false`. No `/api/training/run`, no POST
   that mutates runtime state, no app start or restart, no backfill, no
   candidate promotion, no registry edit.
5. Never weaken or bypass a promotion gate. Research code stays separate
   from production training and never feeds promotion.
6. Never infer corporate-action coverage from OHLC jumps or partial
   searches. Never claim a result without held-out, after-cost numbers that
   you produced and can show.
7. Do not edit `.github/workflows/*`. Never cite hosted Actions as passing
   or failing.
8. No secrets in the repo, logs, journals or reports.
9. Cleanup deletions must keep old registry rows, SQLite schemas and saved
   artifacts readable (section 13).

## 8. READING BUDGET, DOCS DISCIPLINE, BRANCH LIFECYCLE

READING BUDGET. The docs are about 1.2 MB. Read in this order and stop when
you have enough: this file; README status table, "Safety configuration",
"Quality checks" and your status block (use `grep -n '^#' README.md` and
`sed -n`); your coordination file, the other worker's file, handoffs to you;
`docs/contracts/*` for your area; the source and tests you will change plus
the one doc for that feature. Never read `docs/NEXT_SESSION_HANDOVER.md` or
`docs/CHANGE_HISTORY.md` in full; use `grep -n`. Do not read
`DIRECTION_FEATURE_RESEARCH.md` or `multi_strategy_research_specification.md`.
When README and code disagree, the code and a fresh test run win. Report
the disagreement.

DOCS DISCIPLINE.
1. No status-only PRs. Never open a PR just to record another PR's SHA, a VM
   result or a timestamp.
2. README is a landing page. No dated checkpoints, no SHAs in prose. Edit
   only your status block unless your item is a README task.
3. Change record: add ONE new file `docs/changes/<YYYYMMDD>-<branch>.md` (at
   most 10 lines: what, why, files, tests, VM result). Do not edit
   `docs/CHANGE_HISTORY.md`, `NEXT_SESSION_HANDOVER.md` or
   `docs/COORDINATION.md`; Worker 2's task D1 folds the fragments in. This
   removes the shared-file conflicts the old rule caused.
4. Docs-only PRs say so and never claim Python tests ran.
5. A fact lives in one place; elsewhere link to it.
6. State date, command and output for any test count, coverage figure or
   SHA you write down.

BRANCH LIFECYCLE. One branch, one purpose, one PR. Branches are disposable.
- Finished and green: merged by you (section 6), then deleted.
- Active: keep, with a status line in your file.
- Useless: delete it yourself. Useless means merged, superseded, empty or
  duplicate diff, abandoned (14 days, no open PR), or a failed experiment.
  Record a failed experiment's method and numbers in `docs/research/`
  first, and move any salvageable test or helper to a new branch.
- Delete only your own branches. For the other worker's, write a handoff.
- Branch audit at the start and end of every task; the end audit goes in the
  report. First audit: remote `docs/bstocks-onchain-timeline-audit-20261222`
  (Worker 2: confirm whether PR #292 merged or closed, then delete) and
  `w1/local-exchange-state-contract` (PR #298, Worker 1).
- Never delete `main` or a branch with an open PR. Never force-push.

## 9. REVIEW (non-blocking) AND THE LIVE GATE

Money-path = orders, sizing, risk limits, the decision/risk gate, exchange
adapters, local exchange state, live config, `scripts/vm_test.sh`,
`scripts/cleanup_branches.sh`. Label such PRs `money-path`.
- Review never blocks a merge and never blocks your work. The VM pass is the
  merge condition.
- After a money-path PR is merged, the OTHER worker reviews it when it
  reaches that item in its queue (item R in section 14). It writes
  `docs/coordination/reviews/<branch-with-dashes>.md` ending with
  `VERDICT: APPROVED` or `VERDICT: CHANGES REQUESTED`, and hands off any
  finding as a handoff. The owner of the code fixes findings as ordinary
  items with priority over new items.
- THE LIVE GATE is where review is mandatory: live trading may not even be
  proposed until every money-path change on main has a review file ending in
  `VERDICT: APPROVED` and no open finding, and the README pre-flight list
  (section 16) is complete. Worker 2 maintains
  `docs/live_readiness.md` as that checklist with the evidence for each line.

## 10. ENGINEERING RULES

1. Depth over speed. Read the code that executes. Trace real call paths.
2. Bugs: failing test first, fix, show it pass. Refactors: characterization
   tests first, behaviour unchanged.
3. Money code uses `Decimal`. No `float` for prices, quantities, fees or
   PnL. No `assert` for invariants that matter; raise explicit errors.
4. No silent `except Exception: continue` on a money path. Count it, log it
   without secrets, define the action after N in a row.
5. No new function over 150 lines. Do not grow the monoliths.
6. Coverage must not drop on files you touch, except when you delete code
   together with its tests.
7. A change that alters a feature, label, calibration or sampling definition
   bumps that version, with tests.
8. Run `bash scripts/run_tests.sh` in your sandbox when it can run and show
   the real output. Only the VM result allows a merge.
9. Give the exact command, date and output for every number you report.

## 11. VERIFIED SNAPSHOT (23 Dec 2026; re-verify before relying on it)

- Independent check on main: Python 3.12.3, ruff clean, mypy strict clean
  (21 files), pytest 652 passed / 1 skipped, 82% coverage. Main is green.
- Paper trading only. Money code uses `Decimal`.
- Zero promoted models; every decision is `NO_TRADE`. The blocker is issue
  #94 (quote/spread coverage and corporate-action coverage for the
  evaluation window, owner-local data). Do not ask the owner for
  diagnostics. Work the items that do not need owner data.
- The production target is "+5% before a -6% stop" over 15m to 24h. It
  tolerates a 6% drop after entry and does not measure where in the move the
  entry sat, so it cannot show "bought low". The early-surge classifier
  (first third of the horizon) exists but is research-only. For the mission,
  entry-low quality (EQ) and capture ratio (CR) from section 1 are the
  primary measures.
- No event-driven simulator replays surge signals through entry and exit with
  costs. `backtest_api.md` documents the model evaluator only.
- No exchange-side protective orders: stops are software-polled and do not
  exist while the process is down. No hard max-quantity limit. The adapter
  is not wired into the runtime. PR #298 unifies two incompatible
  local-state protocols.
- Direction code to remove: `DecisionPolicy.signal_mode` defaults to
  `"directional"` and still has a SHORT branch; `ModelForecast` carries
  `probability_up`, `probability_down`, `direction_calibrated`; about 1,620
  lines of directional research in `learning_application.py`
  (`DirectionalBarrierOutcome`, `label_*directional_barriers*`,
  `split_directional_barrier_walk_forward_folds`,
  `train_directional_barrier_research`,
  `evaluate_directional_barrier_walk_forward_research`,
  `_evaluate_terminal_direction_lower_first_baseline`,
  `run_directional_barrier_walk_forward_study`), the
  `APP_MODEL_DIRECTIONAL_BARRIER_*` settings, about 460 "direction" mentions
  there and about 200 in its tests. `cross_venue_*.py` and
  `asset_identity.py` (about 1,560 lines plus tests) are not used by
  production and have no recorded result. Binance Spot instruments are
  `supports_short=False`, so SHORT is unreachable dead weight.
- Risks found, each needs a failing test first: (1) the protective monitor
  skips an armed stop when no fresh quote exists (`except Exception:
  continue` in the exit-plan loop of `trading_execution.py`), with no counter,
  alert or halt; (2) `assert` guards money-path invariants and vanishes
  under `python -O`; (3) `BinanceSpotAdapter.journal_path` defaults to a
  relative path while idempotency depends on that journal; (4) coverage is
  lowest where money moves: `paper.py` 60%, `binance/spot.py` 73%;
  (5) `learning_application.py` is 12.5k lines and 44 functions exceed 150
  lines; (6) docs are about 1.2 MB and 500 of 1,095 commits are docs,
  many only recording another PR's SHA; (7) `vulture` flags 67 candidates
  at 60% confidence, for example `RiskGate` in `foundation.py` and
  `_surge_reached_before_stop` in `learning_application.py` (some are false
  positives: protocol methods, HTTP handler methods).

## 12. SURGE MODEL, STRATEGY, EXCHANGE AND LIVE RULES

MODEL
- Time-based, purged splits and an unseen-instrument holdout only. Report
  out-of-sample numbers with sample size, period and baselines. Report
  calibration, drawdown and after-cost expectancy.
- Change one thing at a time. Keep it only if repeated out-of-sample results
  improve after costs without hurting calibration. Record what did not help.
- Keep the regularised linear model as the benchmark. No new model family
  until the data gates pass and a baseline evaluation exists.
STRATEGY
- Spot, LONG only, no leverage. Buy low: enter on a calibrated surge signal
  taken from the base, before the expansion. A late-entry guard returns
  NO_TRADE when the price has already moved more than a frozen fraction of
  the expected surge since the base low. Sell high: scaled take-profit plus a
  trailing stop that follows the peak, a protective stop below the base, and
  a regime exit. Holds are hours to days. Exit quality is judged by CR and
  GB (section 1). The DCA accumulation planner (descending limit buys) is
  frozen because it buys falling prices, not surges: keep it, add no work,
  keep its scaled-exit and trailing parts.
EXCHANGE
- One `ExchangeAdapter` interface. No Binance-specific names outside
  `exchanges/binance/`. A second exchange later is a new adapter folder plus
  config. Run modes: backtest, paper, live; default to the safest.
LIVE READINESS (build now, enable only on the owner's word)
- Durable startup reconciliation; exchange-side protection or a
  supervised-process rule; hard limits (order notional, quantity, position,
  total exposure, daily loss, drawdown); a kill switch that blocks new
  orders, cancels open ones and stays blocked if confirmation fails;
  idempotent client order IDs; rate-limit backoff, clock sync, stale-data
  halt, repeated-error halt; structured logs and trade journal without
  secrets; trade-only keys with no withdrawal and an IP allow-list; a
  paper soak of at least 90 consecutive days; a smallest-size first trial
  reconciled by hand. Account and region permission is confirmed by the
  owner only at the live gate, not before.

## 13. PROJECT-WIDE QUALITY REPAIR — VM-AUTHORITATIVE

**Owner directive, effective 30 December 2026.** This section supersedes the bounded-closeout-only restriction and releases W1 and W2 to repair repository-wide Ruff, mypy and test failures. The goal is a clean, tested project—not merely completion of the narrow #521/#519 deliverables.

### VM is the validation environment

- Run Ruff, mypy, pytest and shell-regression tests on the owner's connected VMware VM. Workers may use the VM directly over the available SSH connection. When direct invocation or permissions are unavailable, request one exact copy-paste command from the owner; include repository path, branch, exact SHA, command, expected output and stop condition.
- GitHub Actions are not the validation source. Do not wait for hosted Actions.
- Establish a fresh baseline on exact current `origin/main` and record its SHA, Python/tool versions, command lines, complete stage output, failure names and counts.
- Required project checks: `ruff check .` (all tracked Python code, including scripts), `mypy`, full `pytest --cov=crypto_trader --cov-report=term-missing`, `bash scripts/test_run_tests_fail_closed.sh`, and the full branch-local `bash scripts/run_tests.sh` / `bash scripts/vm_test.sh --no-merge ...` stages. Preserve each command's independent exit status. The runner's current repository Ruff stage checks only `src tests`; W1 must extend it to cover the whole repository (`ruff check .`) and add/adjust regression coverage without weakening fail-closed behavior.
- Run targeted tests for each defect first, fix it, then rerun affected modules and the full suite. Rerun full Ruff and mypy after all changes. Keep complete logs on the VM and publish each worker's own report through `vm-results`; a report must pin the exact remote branch SHA. Never read or copy the other worker's private report.

### Work scope and ownership

- **W1 owns the W1 lane in Section 3:** `exchanges/**`, `trading_execution.py`, `scripts/**`, and the W1 test families listed there. W1 must also fix all reproducible Ruff, mypy, shell-runner and test defects in that lane, not just the scorecard issue. W1 owns the repository-wide Ruff-runner coverage change.
- **W2 owns the W2 lane in Section 3:** the listed application modules and all other test files, plus its existing evaluator/label contracts. W2 must fix all reproducible Ruff, mypy, collection and test defects in that lane, not just the current Q_t PR failures.
- Run the whole-project checks on each worker's exact branch so cross-lane failures are visible. Fix only your own lane. For a failure in the other lane, record the exact file:line, command, traceback/diagnostic and minimal reproduction in that worker's existing PR thread; continue independent fixes. Shared configuration changes stay narrow and follow Section 3 ownership rules. Do not edit the other worker's application code.
- Continue using existing repair PRs in sequence, one active branch per worker: W1 #521 then #327; W2 #519 then #335 then #359. The owner reopened #327/#335/#359 after the latest GitHub close events were refreshed at approximately 17:00 AEDT on 30 December, putting those close events inside the rolling three-hour window. Those three PRs are OPEN / UNMERGED and explicitly released; their prior original closure history is preserved. The reopened PRs are not merge-approved and must be reconciled against current main before work. No new PRs, branches or issues are needed for this repair.
- #510 remains OPEN / DRAFT / PARKED. Do not advance its separate protection-recovery task unless the current full-suite failure inventory proves a specific #510-owned defect must be fixed to restore the project; in that case record the exact blocker and obtain lead release before touching #510.
- PRs #327, #335 and #359 are OPEN / UNMERGED following the latest close events at approximately 17:00 AEDT on 30 December; those GitHub close events fell inside the rolling three-hour window and the PRs were reopened. W1 takes #327 after #521; W2 takes #335 then #359 after #519, sequentially. Preserve original branch heads and commit history. Other closed-unmerged work may be reopened only when its latest closure falls within the owner's rolling three-hour window and its task is relevant to project repair, or when the owner separately releases it. After successful merge, remove the completed source branch as already specified above.

### Repair discipline and acceptance

- Do not silence failures: no blanket Ruff ignores, mypy ignores, broad `type: ignore`, disabled checks, skipped tests, widened xfails, weakened assertions, relaxed thresholds, or test deletion merely to obtain green.
- Preserve the frozen Q_t schema, event labels, episode identity, strict availability, interval-censoring, warning/no-warning/unknown distinctions, fixed H/tau support and B=0.1 alert budget. Synthetic tests prove correctness only; they do not prove market lift or profitability.
- Maintain a single failure ledger in `docs/coordination/CONTINUE.md`: unique diagnostic/test name, owning lane, first failing SHA, current status, proving command and final disposition. Deduplicate repeated test failures; do not create a new issue per failure.
- **Staged merge is allowed only to unblock the two independent lanes:** a worker may self-merge its own exact head using `REPAIR_NO_REGRESSION: <branch> at <sha>` only after (a) all defects attributed to that worker's lane are fixed; (b) focused tests for every changed component pass; (c) full `ruff check .`, mypy, full pytest and shell harness have all actually run on the exact head; (d) normalized Ruff/mypy diagnostics and pytest failure names are a strict subset of the exact pinned main baseline, with zero new failures and no unexplained differences; (e) every remaining failure is explicitly assigned to the other active lane in the ledger; (f) the ordinary VMware publisher report honestly records the full-suite FAIL (never relabel it PASS) while the raw baseline/candidate comparison is attached to the existing PR thread as `REPAIR_NO_REGRESSION` with exact main SHA, branch SHA, complete commands, normalized diagnostics and pytest failure names; and (g) GitHub PR is open, ready (not draft), targets main and is mergeable. This is not a green claim. Pin the squash merge to that exact SHA, verify main contains it and delete only the worker's completed branch.
- After the first staged merge, the other worker must sync the new main, rerun baseline/full checks, clear all remaining failures in its lane and achieve ordinary `PASS: <branch> at <sha>` with every required project stage green. The final resulting main must then pass `ruff check .`, mypy, full pytest and the shell harness with zero unexplained failures. If the second lane cannot make the full suite green, do not merge; escalate the exact residual diagnostics.
- A worker must not use staged acceptance for an unknown failure, a new failure, a regression, a failing changed-path test, an incomplete run or a result that does not match the exact head. Never merge a failing or untested head.
- No work on market data, backfill, model training, calibration fitting, candidate selection, threshold tuning, promotion, testnet or live trading is released by this directive. This is engineering-quality repair only.

The surge mission remains unchanged. #347 has zero admitted exact historical ordinary-crypto Q_t rows; market lift, EQ, recall, calibration and profitability remain NOT_EVALUABLE. #94 remains OPEN / NOT ACCEPTED; training/live remain disabled; TOWNS stays locked.

## 14. CURRENT QUEUE — PROJECT-WIDE QUALITY REPAIR

**Worker 1: ACTIVE — full-project quality repair.** Continue on existing PR #521 / branch `w1/early-warning-actionability-scorecard-20261228`. Establish the exact-main VM baseline, extend the runner's Ruff stage to `ruff check .`, and fix all W1-owned Ruff/mypy/test/shell defects. After #521 reaches an accepted or explicitly retired disposition, take reopened PR #327 / branch `docs/agents-research-lead-worker-assignments-20261223` as the next W1 task. Rebase it normally onto current main, reconcile only still-needed documentation, and preserve current main rules; never restore stale historical AGENTS policy.

**Worker 2: ACTIVE — full-project quality repair.** Continue on existing PR #519 / branch `w2/qt-evaluator-post-collection-fixes-20261228`. Establish the exact-main VM baseline and fix all W2-owned Ruff/mypy/collection/test defects. After #519 reaches an accepted or explicitly retired disposition, take reopened PR #335 / branch `w2/c8-learning-labels-extraction-20261224`; after #335 reaches a disposition, take reopened PR #359 / branch `w2/long-only-order-builder-20261225`. These are sequential tasks, not concurrent W2 branches. Rebase normally onto current main and re-check applicability before coding.

**Reopened PRs #327, #335 and #359:** OPEN / UNMERGED following the latest GitHub close events at approximately 17:00 AEDT on 30 December, within the rolling three-hour window. The owner reopened all three. Reopening is not merge approval; reconcile the exact diff against current main and validate on VMware before merge.

**#510: PARKED / NO TOUCH by default.** Remains OPEN / DRAFT / PARKED. It is not in the automatic queue. If the fresh full-suite inventory proves a specific #510-owned defect blocks project quality, ask for explicit lead release before work.

**Project acceptance target:** repository-wide `ruff check .`, strict `mypy`, full `pytest --cov=crypto_trader --cov-report=term-missing`, and fail-closed shell regressions all pass on final main. During parallel repair, staged merge is possible only under exact no-new-failure conditions in Section 13; final worker must deliver fully green main and rerun every check.

**Research and operational safety:** no market-data/backfill, training, calibration, candidate selection, threshold fitting, model promotion, testnet or live activity. Preserve all surge/Q_t contracts and safety gates. Do not create new PRs, branches or issue records for individual lint/type/test failures.

## 15. AUDIT CHECKLIST

- Look-ahead and leakage: future candles in features, scaling fit on the
  full set, labels overlapping the test set, purge and embargo widths.
- Off-by-one errors in windows, resampling, time zones, candle close. An
  unclosed candle used as a feature is a bug.
- Indicator math against a reference implementation.
- PnL, fee, slippage and spread math. Units (% vs fraction), rounding
  direction, exchange precision and minimum sizes.
- Sizing and stops: does a 2% risk setting risk 2%? Gaps, partial fills,
  zero and NaN data.
- Error handling: API failures, rate limits, stale data, restart
  mid-position, duplicate orders, silent exception swallowing.
- Evaluation realism: impossible fills, missing costs, survivor bias
  (delisted symbols), listing-date effects, tokenized-stock splits.
- Concurrency and persistence: SQLite WAL, locks, transactions, journal and
  ledger consistency after a crash.
For each bug: reproduce first, fix it if it is in your lane or hand it off,
show the test passing. Record file:line, cause, impact, fix.

## 16. LIVE PRE-FLIGHT (the README list stays the gate; Worker 2 tracks it in
##     `docs/live_readiness.md`)
Every money-path change reviewed APPROVED; no open finding; kill switch
tested; durable reconciliation tested; exchange-side protection or
supervised-process rule in place; hard limits configured; paper soak of at
least 90 consecutive days with the README evidence list; owner confirmation
of Spot/API permission for their jurisdiction. Nothing in this file lets a
worker skip a line.

## 17. FINAL REPORT (end of every task)

State your worker number, then:
1. Merged this task (PR, tested SHA) and still open (PR, status)
2. Bugs found or fixed: file:line, cause, fix, proving test
3. Handoffs sent and received
4. Research used and what each source changed
5. Results: out-of-sample numbers with sample size, period, costs and
   baselines, or "none produced"
6. Cleanup status (C1 to C10, D1) and test totals before and after
7. Live-readiness: built, tested, missing
8. Remaining limitations and risks, ranked
9. README/code disagreements found
10. Any merge rejected for a permission reason (exact message), or "none"
11. Branch audit: one line per branch of yours (merged, useless with
    reason, or active with status)
12. The owner's test command (section 5), and nothing else for the owner
