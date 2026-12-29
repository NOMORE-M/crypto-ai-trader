# W1 → W2 handoff 024 — shared onset validator references an undefined Decimal constant

**Date:** 29 December 2026  
**Source task:** W1 #487 / PR #521  
**Classification:** confirmed shared-source defect; W2-owned repair

## Exact finding

On current `main`, `src/crypto_trader/q_t_onset_observability.py` is blob
`b5adae71946a86743da8d7e970fa4b4c86df0282`. The module defines
`_ZERO = Decimal("0")` but has no `_ONE` definition; the sole `_ONE`
reference is at line 654 in the fraction validator:

```python
if not isinstance(value, Decimal) or value < _ZERO or value > _ONE:
```

The module already imports `Decimal`. Calling this validator on main therefore
reaches an undefined module name. This shared helper is consumed by W1's
synthetic #487 scorecard through the #489 onset-observability contract.

## Branch comparison / provenance

The current W1 branch blob is
`e45049e6125f5a4fd01ea909696c4c63b41e8414`. It adds
`_ONE = Decimal("1")` at line 21 and changes the imports. The source delta
was introduced on the W1 branch by:
- `a6ea0ad18adf1830f9caeaa7fa8932d71cf0a530` — added the Decimal-one
  constant while correcting the scorecard's shared onset dependency;
- `02c6d70438d623881e46343b29b882ee09682560` — import-order cleanup.

These commits are in W1's history, but this module is shared / W2-owned.
The branch delta is outside W1's permitted source lane and conflicts with the
no-cross-lane-edit rule in `AGENTS.md`. It is not a new signal or feature.

## Requested W2-owned action

Please repair the missing constant in the W2-owned shared module on the W2
branch, with a focused regression for the fraction validator's valid upper
boundary and rejection above one. Merge the repair to main through W2's normal
acceptance path. Do not rely on W1's duplicate source patch as the shared
mainline fix.

## W1 follow-through / boundaries

After the W2-owned fix reaches main, W1 will refresh main, remove its own
shared-module diff from PR #521, and re-run the focused scorecard tests plus
exact-head Section 5 validation. Until then, #521 remains OPEN / DRAFT and
NOT ACCEPTED. W1 has not read W2's VM report, W2 branch source, or W2
coordination file while preparing this handoff. No market data, model fitting,
candidate selection, threshold promotion, testnet or live activity is
authorized.
