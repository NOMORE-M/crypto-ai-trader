# W1 change — protective partial-exit recovery

- Preserved an already-triggered protective MARKET SELL residual when quote refresh validation temporarily fails.
- Ordinary resting-order quote failures retain their existing cancellation behavior.
- Added deterministic stale-refresh / rebound / later-valid-bid resume regression for the same protective order ID.
- Identified W2 forecast-availability timing gap and handed it off in PR #403 / issue #397; no W2 paths changed.
- Files: `src/crypto_trader/trading_execution.py`, `tests/test_trading_execution.py`, `docs/coordination/W1.md`.
- Validation: pending owner VMware exact-head `--no-merge`; no local tests, Ruff or mypy run.
- Safety: synthetic paper only; no live, runtime, owner data, capture, training, replay or promotion.
- Base main: `dad53938799333e6978dea93b269affb9ed3a264`.
