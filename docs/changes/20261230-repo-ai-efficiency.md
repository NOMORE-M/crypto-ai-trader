# Change — Repository AI efficiency and Git structure
- Pull request: #523
- Merged (UTC): pending
- Merge commit: pending
- Summary: Compact AI startup, on-demand skills, one combined implementation worker for both legacy W1/W2 lanes, one serial queue, per-PR records and Git governance; archived the large legacy history.
- Why: reduce repeated context, conflicting status and shared-file contention without disturbing active implementation work.
- Files: AGENTS, single-worker team roster/queue/resolver, retired worker-2 record, skills, VM/quality runbooks, coordination pointers, workflows, changelog archive/pointer and governance docs.
- Tests: Run 52767943555 at 988c635: change-record, scope detector and resolver/shell integration PASS; Python matrix SKIPPED because no Python/source/test/tooling/script paths changed. Prior full run 52761034382: Ruff 35 findings, mypy 39 errors, pytest 74 failures; exact-base run 52744783176 confirms 35 Ruff findings, but skipped mypy/pytest.
- VM validation: NOT RUN by coordinator; exact-head VMware acceptance remains outstanding.
