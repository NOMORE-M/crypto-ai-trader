# 2027-01-01 — VM results worker branch reporting

- What: retain approved `worker/*` branch records in the W1 VM results report.
- Why: the explicit publisher allowlist omitted current task branches.
- Files: `scripts/publish_vm_results.sh`, `scripts/test_publish_vm_results.sh`.
- Tests: pre-fix omission reproduced; post-fix publisher harness and `bash -n` PASS on 2027-01-01.
- Regression coverage: passing/failing worker records, exact SHAs/stages, unknown namespace exclusion, race retry.
- VMware: exact-head owner no-merge validation pending; no VM result claimed.
