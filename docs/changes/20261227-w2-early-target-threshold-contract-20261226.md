# W2 #473 — OHLC target-time interval censoring
- Versioned the research Q_t four-state label contract as v2; production surge-label v5 is unchanged.
- Record target-touch [open, close] bounds, exact open-through-barrier touches, and preserve close as the legacy upper-bound alias.
- Exclude target intervals overlapping tau and censor episodes with no definite early row.
- Require actual forecast availability strictly before the target lower bound; report EARLY / AMBIGUOUS / LATE / MISSING and interval width.
- Keep stop-first collisions and naive/event/execution joins consistent; freeze the same bounds rule for any future sequential-persistence/CUSUM design (no such path exists).
- Separate warning recall from complete pre-target filled BUY actionable-entry recall (persisted cap, fee-inclusive EQ < 1/3).
- Retain EQ for all complete pre-target cap-respecting entries, including non-actionable high-EQ fills.
- Added synthetic label, threshold, event-timing, execution and boundary regressions; no market/owner data or real-data evaluation.
- Tests, Ruff and mypy not run in connector; exact-head owner VM validation pending.
