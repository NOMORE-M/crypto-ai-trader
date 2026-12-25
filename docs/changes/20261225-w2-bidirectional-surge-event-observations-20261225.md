# W2-12 — symmetric UP/DOWN surge-event observation

- Added synthetic-only UP/DOWN/NONE/AMBIGUOUS/CENSORED event classification at frozen symmetric 5% targets and 6% adverse barriers.
- Preserved the stable Q-episode ID; event IDs distinguish horizon, early window and resolved direction.
- Kept the existing forecast interpretation UP-only; DOWN events are observational and never produce trades or P&L.
- Added complete-day alert denominators and one latest strictly pre-event feature snapshot per physical episode/horizon/direction.
- Reported shared, one-sided and unavailable numeric feature fields plus trend/volatility regime counts.
- Added synthetic regressions for both directions, OHLC collisions, late forecasts, horizon identity, censored paths and complete-day false alerts.
- No real-market data, capture, training, replay, OOS evaluation, execution, promotion or live activity; owner VM validation pending.
