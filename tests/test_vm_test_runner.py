from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BRANCH_HELPERS = REPO_ROOT / "scripts" / "validation" / "vm_test_git_helpers.sh"
VM_TEST_SCRIPT = REPO_ROOT / "scripts" / "validation" / "vm_test.sh"


def _validate_branch(branch: str, *, no_merge: bool) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "bash",
            "-c",
            'source "$1"; vm_test_branch_is_valid "$2" "$3"',
            "branch-validation",
            str(BRANCH_HELPERS),
            branch,
            str(int(no_merge)),
        ],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


def test_main_is_allowed_only_for_validation_runs() -> None:
    assert _validate_branch("main", no_merge=True).returncode == 0
    assert _validate_branch("main", no_merge=False).returncode != 0
    assert _validate_branch("worker/example", no_merge=True).returncode == 0
    assert _validate_branch("worker/example", no_merge=False).returncode == 0
    # Historical W1/W2 refs remain valid for audit-only validation.
    assert _validate_branch("w2/historical", no_merge=True).returncode == 0
    assert _validate_branch("bad ref", no_merge=True).returncode != 0


def test_vm_test_runner_emits_compact_exact_head_summary() -> None:
    source = VM_TEST_SCRIPT.read_text(encoding="utf-8")

    assert "VM_W2_RUNNER_OVERRIDE" not in source
    assert "VM_BRANCH_RUNNER_OVERRIDE" not in source
    assert 'branch_runner="$VM_MAIN_RUNNER_OVERRIDE"' in source
    assert 'branch_runner="$worktree_path/scripts/validation/run_tests.sh"' in source
    assert "SUMMARY_LINES=()" in source
    assert 'SUMMARY_LINES+=("PASS: $branch at $actual_head")' in source
    assert 'SUMMARY_LINES+=("FAIL: $branch at $actual_head")' in source
    assert 'echo "===== Summary ====="' in source
    assert 'echo "ALL_BRANCHES=PASS"' in source
    assert 'echo "ALL_BRANCHES=FAIL"' in source
