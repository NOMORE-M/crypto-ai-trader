# LONG-only risk gate: reject legacy short permissions

Why: the mission permits LONG-only Spot entries; stored instrument flags must not reopen SHORT risk paths.
Source: `AIPredictionRiskManager.evaluate` now rejects every non-reduce-only SELL, independent of legacy instrument capability metadata.
Legacy rows: negative signed positions remain readable but cannot be managed by new reduce-only BUY-to-cover orders.
Tests: updated the existing opening-SELL and negative-position cases to assert rejection even when legacy `supports_short=True`.
Compatibility: `Instrument.supports_short` and serialized historical fields are unchanged.
Integration: synchronized to W1 C3 merge commit `6ff38a86eadeda2543694621d37a9808e8c92228` via merge commit `a631907fa358cd6f1f33881329c0acb2bf2048f9`; W1-owned short execution tests now match the long-only Spot execution boundary.
VM result: fresh exact-head Ruff, strict mypy and pytest validation pending.
