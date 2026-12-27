# W2 #507 — partial BUY protection recovery
- Why: restart previously refreshed or expired residual BUYs before restoring protection.
- Change: persist exact strategy exit intent before any application BUY submission.
- Recovery: validate linked decision, order, fills, attribution and positive LONG quantity.
- Ordering: recover before refresh; re-scan after fills; cancel residual before next refresh.
- Failure: missing/corrupt intent persists UNKNOWN and blocks ordinary refresh/new entries.
- Coverage: partial slices, open zero-fill BUY, duplicate-entry guard, TTL, corrupt intent, monitor.
- Preservation: exact plan/position quantity required; trusted reduce-only SELLs remain unchanged.
- Validation: owner-VM targeted Ruff, mypy and pytest pending on the final branch head.
- Scope: W2 application orchestration/tests/docs only; paper-only, no W1 execution edits.