# W2 #450/#473 — interval-censored early-target threshold protocol
- Freeze early_target probability, per-(Q episode,H,tau) scoring, calibration-fit cutoff selection and legacy-only 0.70 comparator.
- Record target-touch [open, close] bounds (exact open when already through) and retain close as the backward-compatible alias.
- Exclude tau-straddling row labels and censor episodes without a definitely early row; preserve same-candle stop-first.
- Credit warnings only when actual availability is strictly before the lower bound; report EARLY / AMBIGUOUS / LATE / MISSING and interval width.
- Apply the same timing to threshold selection, naive breakout and event-to-execution join; freeze the rule for future CUSUM/persistence designs.
- Separate warning recall from complete pre-target filled BUY actionability (fee-inclusive persisted cap, EQ < 1/3); retain all complete-fill EQ values.
- Add synthetic boundary, tau-censoring, stop-first, actionable-entry, selection and execution regressions.
- Research/synthetic only; no market/owner data, production signal or label changes, real-data evaluation or promotion. Tests/Ruff/mypy remain pending owner exact-head VM run.