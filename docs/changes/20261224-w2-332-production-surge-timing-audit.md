# W2-332: production surge timing audit
- Issue: #332; branch: `w2/w2-332-production-surge-timing-audit-20261224`; source baseline: main `99f2758300325f13455979d3a2521593cd53901b`.
- Traced labeler, full-horizon training target, calibration, inference, decision gate, evaluator and synthetic boundary tests.
- Production `surge_probability` predicts +5% before the configured stop anywhere in the horizon; first-third timing remains research-only.
- Documented timestamp, purging/embargo, entry-low and documentation-status risks plus a versioned future design recommendation.
- No label, feature, model, decision, evaluator or execution code changed.
- No training, backfill, owner-data access, archive scan, replay or OOS evaluation performed.
- PR #336 bounded post-merge review recorded APPROVED; it does not block W1 #331.
- Tests: docs-only; existing synthetic tests cited; no suite run by this documentation change.
- Exact-head owner VMware validation: pending.
