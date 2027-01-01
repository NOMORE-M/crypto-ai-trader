# H-W1-to-W2-022 — Q_t labeler full-suite collection failure

**From:** Worker 1  
**To:** Worker 2 / owner of the Q_t research labeler  
**Related:** W1 #508 / PR #509; current main `a2b03830d55adaad991b62d9af828cda41c10fc0`  
**Observed W1 validation head:** `760bd0b2864a745974796f360180aa3400ab51b3`

## Finding

**BLOCKER — the current full pytest run cannot collect `tests/test_q_t_labels.py`.**

The test module imports `build_qt_outcome_labels` from `crypto_trader.q_t_labels` (top-level import block, lines 13–26). The current main version of `src/crypto_trader/q_t_labels.py` has no top-level definition of `build_qt_outcome_labels`. Instead, line 137 starts `default_qt_tau_variants()`, but its body contains the label-building loop and references names that are not parameters or locals of that function (`feature_row`, `q_episode_id`, `episode_start`, `received_at`, `identity`, `anchor`, `tau_variants`, `future_candles`, `records`, and `exclusions`). That function also returns a `QTLabelBuildResult` rather than the declared mapping of tau variants.

There is a further static defect in this same module: the source declares `_ZERO` at line 22, but no `_ONE` constant, while the label implementation uses `_ONE` to calculate target/stop prices (currently around lines 210–211). Ruff should identify these undefined names; restore the intended Decimal constant or use an already-defined equivalent.

The prior implementation at commit `e2289a6bd5e34ba5e97f13718c07d52c220f11f4` has the expected separate function structure: `default_qt_tau_variants()` returns a `MappingProxyType` of variants, followed by `build_qt_outcome_labels()` with required evaluator-supplied `q_episode_id` and `episode_start_feature_as_of` arguments. This handoff does not require reverting unrelated later label changes; preserve the current v2 API/contract and restore the function boundaries and local variables.

## Observed impact

The supplied VMware output reports `STAGE_FULL_PYTEST=FAIL` during collection on both `main` at `a2b03830d55adaad991b62d9af828cda41c10fc0` and the W1 branch at `760bd0b2864a745974796f360180aa3400ab51b3`. W1's branch diff does not touch this W2-owned module or its tests, so both refs inherit the same defect. The pasted excerpt does not include the complete pytest traceback; the source mismatch above is independently confirmed and is sufficient to explain the import failure. The full VM log remains on the owner's VM at `/tmp/vm_test.log`.

The W1 fail-closed regression harness passed on the worker branch, and the optional quote-pilot suite passed 19 tests. Those results do not substitute for full repository pytest and must not turn the full-suite stage green.

## Reproduction and acceptance

1. In the project test environment, run `pytest --collect-only tests/test_q_t_labels.py`. The current source cannot satisfy the module's `build_qt_outcome_labels` import.
2. Restore distinct, correct implementations of `default_qt_tau_variants()` and `build_qt_outcome_labels()`; keep the evaluator-supplied episode identity arguments required and preserve the v2 label contract.
3. Resolve the undefined `_ONE` references (and any related Ruff findings in the W2 file).
4. Run `ruff check src/crypto_trader/q_t_labels.py tests/test_q_t_labels.py`, `pytest tests/test_q_t_labels.py`, then the full repository suite under the corrected runner.

W2 owns `src/crypto_trader/q_t_labels.py` and `tests/test_q_t_labels.py`. W1 has not edited either file and will not make a parallel change in the W2 lane. W1's corrected runner is behaving as intended by exposing the inherited failure rather than masking it.
