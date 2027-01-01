# W2 #413 — isolated Q_t v1 feature transformer — 26 December 2026

- Adds a pure research-only builder for the fixed final 21 completed Binance crypto Spot 5m candles.
- Emits seven Decimal raw features, seven explicit missingness bits, exact row identity and separate Q_t metadata.
- Freezes the exact 2/4/5/20/15/15/21-candle feature windows and 12-bar quiet-base rules in the #397 contract addendum.
- Adds synthetic tests for transforms, warm-up, cutoff invariance, candle integrity, Q_t boundaries and missing-vs-zero behavior.
- No production model/inference/training/labels, cohort admission, owner data or live behavior changes.
- Owner VMware exact-head validation pending; no test, lint or type-check results are claimed yet.
