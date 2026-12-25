# W1 paper exit/evaluator parity audit

- Finding: exact paper LONG protective-exit and synthetic evaluator parity does not hold.
- Cause: the paper SELL matcher falls back to last trade when bid is missing; evaluator requires positive displayed bid and depth.
- Handoff: H-W1-to-W2-010 records the parity table, proxy limits, impact and minimal missing-bid boundary.
- Files: W1 coordination, W1-to-W2 handoff, this change record.
- Validation: owner no-merge passed on pre-sync head 0c91e5104b1cac7b274f59f04a0c3230938039ac; revalidation pending after main sync.
- Safety: docs-only review; no code/tests, owner data, replay, training, promotion or live action.
