## Summary

Describe the user-visible or operational change and why it is needed.

## Per-PR change record (required)

- [ ] Added exactly one `docs/changes/YYYYMMDD-<branch-slug>.md` record (maximum 10 lines).
- [ ] The record includes PR number, Summary, Why, Files, Tests, VM validation and pending merge metadata.
- [ ] Reviewed README; update only when behaviour, setup, safety or operator instructions changed.
- [ ] Updated the relevant contract/runbook only when this change affects it.

The PR workflow validates the isolated record. After merge, GitHub Actions fills in the record's UTC merge time and merge commit SHA. Do not edit `docs/CHANGE_HISTORY.md`; it is the frozen legacy audit index.

## Verification

- [ ] Ruff passed (exact command/environment stated).
- [ ] Strict mypy passed (exact command/environment stated).
- [ ] Pytest passed (exact command/environment stated).
- [ ] Required VMware exact-head validation and report are linked, or marked NOT RUN / BLOCKED.
- [ ] No secrets, local databases or private user data are included.
- [ ] Paper-only / training-disabled / live-disabled safety boundary is preserved.
