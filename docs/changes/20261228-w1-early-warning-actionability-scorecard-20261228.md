# Change — W1 warning/actionability scorecard (2026-12-28)

- #487 Stage 1 adds a synthetic, read-only warning/actionability scorecard; no market rows or candidate selection.
- Keep definitely-early warning recall distinct from actionable-entry recall, preserving exact H/tau strata and R(m) at 0/5/10/15/30 minutes.
- Actionable evidence requires stable warning/forecast linkage and complete, timely BUY intent/fill/fee/rounding/cap/EQ identity; missing evidence stays UNKNOWN.
- Preserve the family false-alert budget B=0.1/day, frozen-baseline no-warning-recall-loss policy and warning-first comparator.
- Repair synthetic threshold Decimal/duration fixtures without relaxing production validators; cover support withholding, late intent and UNKNOWN evidence.
- Add scorecard contract/tests and targeted threshold/scorecard Ruff, mypy, pytest and fail-closed stages.
- W1 publisher records selected-worker commands, exits and counts; each append changes one report and preserves the counterpart blob.
- Publisher harness now expects PASSED=unknown when logs report only failures; it does not infer a zero pass count.
- Owner VMware validation pending: latest precheck failed the publisher harness before branch tests; earlier focused results are stale; no market-performance results produced.