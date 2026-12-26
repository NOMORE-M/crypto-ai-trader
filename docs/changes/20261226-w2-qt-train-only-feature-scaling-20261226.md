# W2 Q_t train-only scaler
- What: add immutable Decimal fit/transform for separate Q_t v1 and v2 schemas.
- Why: freeze train-only population scaling, mean imputation and unscaled missingness.
- Files: isolated scaler, synthetic tests, scaling contract, W2 coordination/README.
- Tests: authored; not run by W2 in connector environment.
- VM: exact-current-main and exact-head owner VMware no-merge validation pending.
