# W2 review of W1 C3 — Spot identity boundary

- What: review merged W1 PR #303 and identify the remaining non-Spot order path.
- Why: C3 states paper execution is long-only Spot; order-shape checks alone do not enforce product identity.
- Files reviewed: paper executor, independent risk gate, Binance Spot adapter and C3 tests.
- Finding: non-Spot LONG BUY / reduce-only SELL can reach generic paper path; fixture hardcodes Spot.
- Handoff: H-W2-to-W1-007 asks W1 to gate both risk and execution boundaries and add perpetual regressions.
- Review: source-only; no local tests, build, account or owner-data access.
- Evidence: main at e0b704889bbfbce4b341fc0f4bc7fdc2846641f4; W1 PR #303 merge 6ff38a86eadeda2543694621d37a9808e8c92228.
- Disposition: VERDICT: CHANGES REQUESTED; W1 owns code/test correction.
- VM: no Python test result claimed for this review.