#!/usr/bin/env bash
# Isolated regression coverage for the W2-only scoped runner adapter.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
RUNNER="$SCRIPT_DIR/run_tests_w2_scoped.sh"
VM_TEST="$SCRIPT_DIR/vm_test.sh"
[[ -f "$RUNNER" ]] || { echo "FAIL: W2 scoped runner missing" >&2; exit 1; }
[[ -f "$VM_TEST" ]] || { echo "FAIL: vm_test.sh missing" >&2; exit 1; }
grep -Fq 'elif [[ "$branch" == w2/* && -n "${VM_W2_RUNNER_OVERRIDE:-}" ]]; then' "$VM_TEST" || {
    echo "FAIL: vm_test.sh has no W2-only branch override" >&2
    exit 1
}

TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/test-w2-scoped-runner.XXXXXX")"
trap 'rm -rf "$TMP_ROOT"' EXIT
REPO="$TMP_ROOT/repo"
FAKEBIN="$TMP_ROOT/fakebin"
mkdir -p "$REPO/scripts" "$FAKEBIN"
git -C "$REPO" init -b main >/dev/null
git -C "$REPO" config user.name "W2 Scoped Runner Test"
git -C "$REPO" config user.email "w2-scoped-runner@example.invalid"
printf 'fixture\n' > "$REPO/fixture.txt"
git -C "$REPO" add fixture.txt
git -C "$REPO" commit -m 'test fixture main' >/dev/null
MAIN_SHA="$(git -C "$REPO" rev-parse HEAD)"
git -C "$REPO" update-ref refs/remotes/origin/main "$MAIN_SHA"
git -C "$REPO" switch -c w2/test-runner >/dev/null
printf 'w2 fixture\n' > "$REPO/w2-fixture.txt"
git -C "$REPO" add w2-fixture.txt
git -C "$REPO" commit -m 'test fixture w2' >/dev/null
W2_SHA="$(git -C "$REPO" rev-parse HEAD)"

cat > "$REPO/scripts/run_tests.sh" <<'SH'
#!/usr/bin/env bash
printf 'RUN_STAGE=FULL_PYTEST COMMAND=pytest --cov=crypto_trader\n'
printf 'collected 1 item\n1 passed in 0.01s\n'
printf 'RUN_STAGE_EXIT=FULL_PYTEST EXIT_CODE=0\n'
printf 'STAGE_FULL_PYTEST=PASS\n'
printf 'STAGE_FAILURE_COUNT=0\n'
printf 'ALL_STAGES=PASS\n'
SH
chmod +x "$REPO/scripts/run_tests.sh"

cat > "$FAKEBIN/ruff" <<'SH'
#!/usr/bin/env bash
printf 'ruff stub: %s\n' "$*"
exit "${STUB_RUFF_EXIT:-0}"
SH
cat > "$FAKEBIN/mypy" <<'SH'
#!/usr/bin/env bash
printf 'mypy stub: %s\n' "$*"
exit "${STUB_MYPY_EXIT:-0}"
SH
cat > "$FAKEBIN/pytest" <<'SH'
#!/usr/bin/env bash
if [[ "${*: -1}" == "tests/test_q_t_labels.py" ]]; then
    if [[ "${STUB_QT_LABELS_EXIT:-0}" -eq 0 ]]; then
        printf 'collected 3 items\n3 passed in 0.01s\n'
    else
        printf 'collected 3 items\n2 passed, 1 failed in 0.01s\n'
        printf 'FAILED tests/test_q_t_labels.py::test_fixed_horizon_nested_tau_classification_never_demotes_definite_early\n'
    fi
    exit "${STUB_QT_LABELS_EXIT:-0}"
fi
printf 'collected 2 items\n2 passed in 0.01s\n'
exit "${STUB_PYTEST_EXIT:-0}"
SH
chmod +x "$FAKEBIN/ruff" "$FAKEBIN/mypy" "$FAKEBIN/pytest"

# 1. Exact pins run all six scoped gates and the ordinary repository runner.
if ! env PATH="$FAKEBIN:$PATH" REPO_ROOT="$REPO" W2_MAIN_SHA="$MAIN_SHA" \
    W2_EXPECTED_SHA="$W2_SHA" bash "$RUNNER" > "$TMP_ROOT/pass.log" 2>&1; then
    cat "$TMP_ROOT/pass.log" >&2
    echo "FAIL: exact-pin W2 runner did not pass" >&2
    exit 1
fi
grep -Fxq 'STAGE_W2_RUNNER_OVERRIDE_PROBE=PASS' "$TMP_ROOT/pass.log"
grep -Fxq 'STAGE_W2_SCOPED_RUFF=PASS' "$TMP_ROOT/pass.log"
grep -Fxq 'STAGE_W2_SCOPED_MYPY=PASS' "$TMP_ROOT/pass.log"
grep -Fxq 'STAGE_W2_FOCUSED_ALERT_FAMILY=PASS' "$TMP_ROOT/pass.log"
grep -Fxq 'STAGE_W2_FOCUSED_ONSET_OBSERVABILITY=PASS' "$TMP_ROOT/pass.log"
grep -Fxq 'STAGE_W2_FOCUSED_PROBABILITY_CALIBRATION=PASS' "$TMP_ROOT/pass.log"
grep -Fxq 'STAGE_W2_FOCUSED_SURGE_EVALUATION=PASS' "$TMP_ROOT/pass.log"
grep -Fxq 'STAGE_W2_FOCUSED_QT_LABELS=PASS' "$TMP_ROOT/pass.log"
grep -Fq 'W2_MODULE_ALERT_FAMILY_COMMAND=pytest tests/test_q_t_alert_family.py' "$TMP_ROOT/pass.log"
grep -Fq 'W2_MODULE_ALERT_FAMILY_EXIT_CODE=0' "$TMP_ROOT/pass.log"
grep -Fq 'W2_MODULE_QT_LABELS_COMMAND=pytest tests/test_q_t_labels.py' "$TMP_ROOT/pass.log"
grep -Fq 'W2_MODULE_QT_LABELS_EXIT_CODE=0' "$TMP_ROOT/pass.log"
grep -Fq 'W2_MODULE_QT_LABELS_COLLECTED=3' "$TMP_ROOT/pass.log"
grep -Fq 'W2_MODULE_QT_LABELS_PASSED=3' "$TMP_ROOT/pass.log"
grep -Fq 'W2_MODULE_QT_LABELS_FAILED=0' "$TMP_ROOT/pass.log"
grep -Fxq 'STAGE_FULL_PYTEST=PASS' "$TMP_ROOT/pass.log"
grep -Fxq 'ALL_STAGES=PASS' "$TMP_ROOT/pass.log"

# 2. A missing or stale W2 SHA pin fails before any scoped tool is called.
if env PATH="$FAKEBIN:$PATH" REPO_ROOT="$REPO" W2_MAIN_SHA="$MAIN_SHA" \
    bash "$RUNNER" > "$TMP_ROOT/pin-fail.log" 2>&1; then
    echo "FAIL: W2 runner accepted a missing expected SHA" >&2
    exit 1
fi
grep -Fxq 'STAGE_W2_RUNNER_OVERRIDE_PROBE=FAIL' "$TMP_ROOT/pin-fail.log"
grep -Fxq 'ALL_STAGES=FAIL' "$TMP_ROOT/pin-fail.log"
! grep -Fq 'RUN_STAGE=W2_SCOPED_RUFF ' "$TMP_ROOT/pin-fail.log"

# 3. A scoped lint failure remains FAIL even when repository-wide stages pass.
if env PATH="$FAKEBIN:$PATH" REPO_ROOT="$REPO" W2_MAIN_SHA="$MAIN_SHA" \
    W2_EXPECTED_SHA="$W2_SHA" STUB_RUFF_EXIT=2 bash "$RUNNER" > "$TMP_ROOT/scoped-fail.log" 2>&1; then
    echo "FAIL: W2 runner hid a scoped Ruff failure" >&2
    exit 1
fi
grep -Fxq 'STAGE_W2_SCOPED_RUFF=FAIL' "$TMP_ROOT/scoped-fail.log"
grep -Fxq 'STAGE_FULL_PYTEST=PASS' "$TMP_ROOT/scoped-fail.log"
grep -Fxq 'ALL_STAGES=FAIL' "$TMP_ROOT/scoped-fail.log"

# 4. A missing or failed label-contract gate must fail the aggregate.
if env PATH="$FAKEBIN:$PATH" REPO_ROOT="$REPO" W2_MAIN_SHA="$MAIN_SHA" \
    W2_EXPECTED_SHA="$W2_SHA" STUB_QT_LABELS_EXIT=1 bash "$RUNNER" > "$TMP_ROOT/labels-fail.log" 2>&1; then
    echo "FAIL: W2 runner hid a label-contract test failure" >&2
    exit 1
fi
grep -Fxq 'STAGE_W2_FOCUSED_ALERT_FAMILY=PASS' "$TMP_ROOT/labels-fail.log"
grep -Fxq 'STAGE_W2_FOCUSED_ONSET_OBSERVABILITY=PASS' "$TMP_ROOT/labels-fail.log"
grep -Fxq 'STAGE_W2_FOCUSED_PROBABILITY_CALIBRATION=PASS' "$TMP_ROOT/labels-fail.log"
grep -Fxq 'STAGE_W2_FOCUSED_SURGE_EVALUATION=PASS' "$TMP_ROOT/labels-fail.log"
grep -Fxq 'STAGE_W2_FOCUSED_QT_LABELS=FAIL' "$TMP_ROOT/labels-fail.log"
grep -Fq 'RUN_STAGE_EXIT=W2_FOCUSED_QT_LABELS EXIT_CODE=1' "$TMP_ROOT/labels-fail.log"
grep -Fxq 'STAGE_FULL_PYTEST=PASS' "$TMP_ROOT/labels-fail.log"
grep -Fxq 'ALL_STAGES=FAIL' "$TMP_ROOT/labels-fail.log"

printf 'PASS: W2 scoped runner exact SHA pins, W2-only dispatch, five focused gates, full-run preservation and fail-closed aggregation\n'
