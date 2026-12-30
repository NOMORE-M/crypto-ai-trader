# Change — Repository AI efficiency and Git structure
- Pull request: #523
- Merged (UTC): pending
- Merge commit: pending
- Summary: Compact AI startup, on-demand skills, canonical task state, retired stale ledgers, per-PR records and Git governance guidance; archived the large legacy history file.
- Why: reduce repeated context, conflicting status and shared-file contention without disturbing active implementation work.
- Files: AGENTS, ai/team resolver/policy, skills, coordination entry points, workflows, changelog archive/pointer and governance docs.
- Tests: Initial Actions run: resolver bash -n PASS, Ruff FAIL, mypy/pytest skipped; workflow amended to run all quality stages independently.
- VM validation: NOT RUN by coordinator; exact-head VMware acceptance remains outstanding.
