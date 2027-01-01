# 2027-01-01 — VM results worker branch reporting

- What: retain approved `worker/*` branch records in the W1 VM results report.
- Why: the explicit publisher allowlist omitted current task branches.
- Files: `scripts/publish_vm_results.sh`, `scripts/test_publish_vm_results.sh`.
- Tests: baseline reproduction failed as expected: missing `BRANCH=worker/sample-task`.
- Regression coverage: passing/failing worker records, exact SHAs/stages, unknown namespace exclusion, race retry.
- Validation: post-fix harness and shell syntax checks NOT RUN in this session.
- VMware: exact-head owner validation NOT RUN; no result claimed.
