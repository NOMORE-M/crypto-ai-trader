# W2 #450 early-target threshold contract

- Freeze early_target probability, per-(H,tau_id) episode scoring and calibration_fit-only cutoff selection.
- Keep the 0.70 any-surge comparator legacy-only; audit the frozen cutoff once on validation_audit.
- Add week-clustered false-alert uncertainty, minimum support floors and event-weighted Brier diagnostics.
- Add pure research helper and synthetic isolation, feasibility, tie-break and deduplication tests.
- No production inference, labels, model, training, calibration fit, market data or threshold result changed.
- Freeze caller-attested validation inputs, reject audit population drift, exclude incomplete-day rows, and time the naive comparator strictly before target.
- Enforce disjoint complete-day manifests and UTC row-day ownership across calibration, validation, temporal-test and unseen-test partitions.