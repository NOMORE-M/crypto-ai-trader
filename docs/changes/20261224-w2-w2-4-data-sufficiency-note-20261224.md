# W2-4 — data sufficiency note

- Snapshot: `4ebc5ac27b74ea0c4fa53ed46291bdbda13d575f`.
- Inventory committed surge-label, synthetic-evaluation and mocked archive-import fixtures only.
- Primary synthetic universe: 6 observations, 1 event, one 15m horizon, one UTC date.
- Per-symbol: TOWNS fixture 1/1; five flat controls 0/1 each.
- Seven other primary horizons have no observations in that fixture.
- Custom 3m and 100%-threshold unit cases are excluded from primary counts.
- Mock archive fixtures do not form a real market or supervised-label dataset.
- Real-data/OOS result: none produced; issue #94 / EVIDENCE: ON gate unchanged.
- Docs-only; no Python behavior changes.