# Change — Repository AI efficiency and Git structure
- Pull request: #523
- Merged (UTC): pending
- Merge commit: pending
- Summary: Compact AI startup, on-demand skills, one combined implementation worker for both legacy W1/W2 lanes, one serial queue, per-PR records, Git governance and safe VM report handling.
- Why: reduce repeated context, conflicting status and shared-file contention; keep exact-head validation fail-closed.
- Files: AGENTS, single-worker team roster/queue/resolver, retired worker-2 record, skills, exact-state VM runbook, quality workflow, coordination pointers, changelog archive/pointer and governance docs.
- Tests: Actions 52768108411 at 2326339: change-record, scope detector and resolver/shell integration PASS; Python matrix SKIPPED for no Python paths. Later runbook changes add exact worker-state/remote SHA matching. vm-results commit 97bb38f2733daa4e51550204c42fe7708ff58d97 renamed legacy report paths using the original blob SHAs unchanged.
- VM validation: NOT RUN by coordinator; exact-head VMware acceptance remains outstanding.
