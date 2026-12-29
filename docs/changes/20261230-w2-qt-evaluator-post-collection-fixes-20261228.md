# W2 exact-head owner validation — 30 December 2026

- Run `20261229T170213Z-1823028` tested code SHA `fc35aa77778c0347c009d92de4bd750593b234de` against main `3de94755c0a3a64038a2a8a507d84f04809083a4`; Result 2 blob `f1882a620bf33f2e93acd31c89bba3889cfcd86e`.
- Publisher, shell, fail-closed and W2-runner prechecks passed; branch expected=actual.
- W2 scoped Ruff passed on nine paths; four focused modules passed 170/170.
- Same-run W2 baseline passed: 21 existing failures / 0 new.
- Scoped mypy failed with four diagnostics classified OTHER_WORKER=4 (W2=0 / SHARED=0 / UNKNOWN=0).
- Repository-wide Ruff 18, mypy 31 and pytest 1,181 collected / 1,127 passed / 53 failed / 1 skipped remain FAIL.
- Full pytest ran; Result 2 does not emit a dedicated label-test module or per-case count. Handoff H-W2-to-W1-029 requests a focused label gate.
- PR #519 / issue #514 remain OPEN / NOT ACCEPTED; #495 is deferred until #514 acceptance. No market or live activity.