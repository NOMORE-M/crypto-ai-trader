from __future__ import annotations

import subprocess
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE = REPO_ROOT / "scripts" / "test_cleanup_branches.sh"


def test_cleanup_deletes_merged_local_ref_without_deleting_unmerged_remote_ref() -> None:
    result = subprocess.run(
        ["bash", str(FIXTURE)],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"cleanup regression fixture failed (exit {result.returncode})\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert "PASS: merged local branch deleted; unmerged same-name remote branch preserved." in result.stdout
