# Change — Repository AI efficiency and Git structure
- Pull request: #523
- Merged (UTC): pending
- Merge commit: pending
- Summary: Compact AI startup, on-demand skills, one combined implementation worker for both legacy W1/W2 lanes, one serial queue, per-PR records and Git governance; archived the large legacy history.
- Why: reduce repeated context, conflicting status and shared-file contention without disturbing active implementation work.
- Files: AGENTS, single-worker team roster/queue/resolver, retired worker-2 record, skills, VM/quality runbooks, coordination pointers, workflows, changelog archive/pointer and governance docs.
- Tests: Initial Actions run: resolver bash -n PASS, Ruff FAIL, mypy/pytest skipped; workflow amended to run all quality stages independently.
- VM validation: NOT RUN by coordinator; exact-head VMware acceptance remains outstanding.
