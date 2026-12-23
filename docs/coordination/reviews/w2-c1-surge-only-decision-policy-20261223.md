# Worker 1 review — cleanup C1 surge-only decision policy

- **PR:** [#299](https://github.com/NOMORE-M/crypto-ai-trader/pull/299)
- **Branch:** `w2/c1-surge-only-decision-policy-20261223`
- **Reviewed code head:** `ea11be122f2194fdde88881bfff4cae85aff4082`
- **Base:** `main` at `986fd839014b5fab6f40b895945603d0ffe4ce22`
- **Review scope:** source and regression-test review of the C1 diff. This record is reviewer-owned; it does not alter Worker 2 source files.

## Findings checked

1. `DecisionPolicy` no longer exposes a directional mode or minimum directional-probability setting. The three production application call sites previously passed `signal_mode="surge_only"`; using the new single default policy preserves the path they already selected.
2. `TradeDecisionEngine` now produces LONG only when the instrument is active, the forecast is calibrated, a finite non-negative round-trip cost is available, surge probability reaches threshold, LONG is supported, and expected return strictly exceeds cost plus the configured edge. Otherwise the decision remains `NO_TRADE`. No SHORT proposal branch remains.
3. Directional forecast fields (`probability_up`, `probability_down`, `direction_calibrated`) remain in `ModelForecast` for the later C4 compatibility stage. The independent risk manager's `supports_short` checks and `TradeDirection.SHORT` enum are intentionally left for the separately staged C3/C5 work.
4. Regression tests retain fail-closed handling for missing cost and uncalibrated forecasts, verify a downward forecast on a short-capable perpetual instrument yields `NO_TRADE`, preserve the after-cost gate, and verify an upward-surge LONG can proceed despite a conflicting directional vote.
5. The production default is now equivalent to the application's previous explicit surge-only policy; the change removes the dangerous library-level directional default without changing the configured surge path. No serialized forecast fields, owner-local schemas, registries or artifacts are changed.

## Validation boundary

The source-level review is complete. Ruff, mypy and pytest were **not** run by Worker 1: the isolated clone attempt failed because this workspace could not resolve `github.com`. No test result or new suite total is claimed. The PR records that two obsolete directional tests were removed and one downward/SHORT test was replaced; the exact full-suite total and coverage must come from the owner's VMware run on the final PR head. Run the repository's exact-head helper before merge.

## Review disposition

No source-level finding requiring a change was identified in the scoped C1 diff. This is approval of the reviewed source/test change only; it does not waive the mandatory owner VMware validation.

VERDICT: APPROVED
