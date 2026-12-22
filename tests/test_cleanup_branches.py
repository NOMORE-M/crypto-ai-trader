from __future__ import annotations

import os
import subprocess

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE = os.path.join(REPO_ROOT, "scripts", "test_cleanup_branches.sh")


def test_cleanup_deletes_merged_local_ref_without_deleting_unmerged_remote_ref() -> None:
    env = os.environ.copy()
    env.pop("REPO_ROOT", None)
    result = subprocess.run(
        ["bash", FIXTURE],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, (
        f"cleanup regression fixture failed (exit {result.returncode})\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert "PASS: symbolic origin/HEAD is excluded from the branch audit." in result.stdout
    assert (
        "PASS: merged local ref removed independently of unmerged "
        "same-name remote ref."
    ) in result.stdout
    assert (
        "PASS: remote expected-SHA lease preserved a ref moved after "
        "validation."
    ) in result.stdout
    assert (
        "PASS: local expected-OID delete preserved a ref moved after "
        "validation."
    ) in result.stdout
    assert (
        "PASS: exact task-branch fetch works with a single-branch origin "
        "refspec."
    ) in result.stdout
    assert (
        "PASS: dry-run from a non-main branch preserves colliding and "
        "unrelated untracked files."
    ) in result.stdout
    assert (
        "PASS: branch checked out in a linked worktree is preserved."
    ) in result.stdout
