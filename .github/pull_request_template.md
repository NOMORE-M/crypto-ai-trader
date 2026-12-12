## Summary

Describe the user-visible or operational change.

## Change history (required)

- [ ] Added one entry to docs/CHANGE_HISTORY.md with the heading format shown in that file.
- [ ] Entry includes a concise summary, Merged (UTC): pending, and Merge commit: pending.
- [ ] Reviewed the README. Updated it only if the current implementation, setup, safety boundary or operator instructions changed.
- [ ] Updated the operator runbook or research documents when this change affects their instructions.

The quality workflow enforces the change-history entry. After merge, GitHub Actions fills in the actual UTC merge time and merge commit SHA.

## Verification

- [ ] Ruff passes.
- [ ] Strict mypy passes.
- [ ] Pytest passes on Python 3.11 and 3.12.
- [ ] No secrets, local databases or private user data are included.
- [ ] Paper-only/live-disabled safety boundary is preserved.
