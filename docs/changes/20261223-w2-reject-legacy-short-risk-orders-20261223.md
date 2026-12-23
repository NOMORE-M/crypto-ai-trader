# LONG-only risk gate: reject legacy short permissions

Why: the mission permits LONG-only Spot entries; stored instrument flags must not reopen SHORT risk paths.
Source: `AIPredictionRiskManager.evaluate` now rejects every non-reduce-only SELL, independent of legacy instrument capability metadata.
Legacy rows: negative signed positions remain readable but cannot be managed by new reduce-only BUY-to-cover orders.
Tests: updated the existing opening-SELL and negative-position cases to assert rejection even when legacy `supports_short=True`.
Compatibility: `Instrument.supports_short` and serialized historical fields are unchanged.
VM result: not yet run; exact-head Ruff, strict mypy and pytest validation pending.
