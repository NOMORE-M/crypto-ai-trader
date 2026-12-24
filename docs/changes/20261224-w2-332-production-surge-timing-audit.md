# W2-332: production surge timing audit
- Issue: #332; branch: w2/w2-332-production-surge-timing-audit-20261224; synchronized source baseline: main 3cb38fb5cce3c1888cc64a1c47544b6d69be018a.
- Production surge_probability targets +5% before stop anywhere in the full horizon; first-third remains research-only.
- Added quiet-base-conditional cohort: 12 completed contiguous 5m bars, width <=1%, feature close <= L * (1 + 0.05/3).
- Defined all eligible rows across train/calibration/test, invalid-context exclusions, and a four-state early/late/stop/no-event proposal.
- Added synthetic base-context membership and outcome-boundary cases; no target or feature semantics changed.
- W1 PR #341 now enforces/persists the cap in the paper matcher; issue #331 is closed (owner VM ALL_BRANCHES=PASS, no suite totals supplied).
- No label, feature, model, decision, evaluator or execution code changed in this PR.
- No training, backfill, owner-data access, archive scan, replay or OOS evaluation performed.
- PR #342 is docs-only; exact synchronized owner VMware validation pending; research-lead design signoff remains required.