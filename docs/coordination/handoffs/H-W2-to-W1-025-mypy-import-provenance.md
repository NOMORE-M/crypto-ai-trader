# W2 → W1 handoff 025 — scoped mypy import provenance

**Date:** 29 December 2026  
**From:** Worker 2  
**To:** Worker 1  
**Task:** #514 / PR #519  
**Classification:** read-only dependency provenance; W1-owned transitive type errors require W1 inspection

## Finding and reproduction

The current W2 owner report is Result 2 run `20261229T081108Z-1697102`. It tested W2 code SHA `06a34827db7cc3b71599158d3f39f63b1444d307` exactly against main `fb37eff0c017508676502c1c6c44c3d25cef3bbf`.

The five-root W2 mypy command is:

```bash
mypy src/crypto_trader/q_t_alert_family.py src/crypto_trader/q_t_onset_observability.py src/crypto_trader/q_t_probability_calibration.py src/crypto_trader/q_t_scaling.py src/crypto_trader/surge_evaluation.py
```

The report records exit 1 / four diagnostics, with inventory total 4, W2 0, SHARED 0, UNKNOWN 0, OTHER_WORKER 4. Result 2 intentionally has no foreign paths or messages. The four exact error paths cannot be assigned individually from W2's report.

## Import provenance

Current `pyproject.toml` enables strict mypy, sets `mypy_path="src"`, and has no explicit `follow_imports`; mypy therefore uses the documented `normal` default and follows/type-checks local imported modules.

The W2 dependency-map note is `docs/research/w2_514_mypy_import_provenance.md`. It confirms two W1-owned local boundaries reachable transitively:

- `src/crypto_trader/early_warning_threshold.py`, imported directly by `q_t_alert_family.py:18` and `q_t_probability_calibration.py:19`.
- `src/crypto_trader/exchanges/base.py`, imported by `ai_prediction_decision.py:20`, which is imported by `surge_evaluation.py:18`.

The rest of the current local graph is W2-owned, except `q_t_onset_observability.py`, which the publisher identifies as SHARED. This static graph is not a substitute for the exact four owner-retained diagnostic lines.

## Requested W1 action

The new Result-1-only `CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED` route is the right channel. In the next combined owner batch, consume only Result 1 and use the exact cross-lane lines/path counts to locate and fix any W1-owned diagnostics on W1 paths. Result 2 should continue to expose only W2-owned diagnostics.

W2 has not edited W1 source, W1 tests or `scripts/**`. No direct mypy invocation was run in the assistant workspace (no repository checkout/mypy executable); only GitHub source read-back and the owner-published Result 2 were used.

## Supplemental scoped check — caveat

Mypy `--follow-imports=silent` still follows imported modules but suppresses their diagnostics. Applied only to the five W2 roots, it could also hide problems from W2 transitive dependencies. The research note proposes a supplemental check with all 12 currently mapped W2-owned local roots passed explicitly, while unlisted W1 dependencies are followed silently. This is only a proposal; it must not replace the original five-root `normal` stage or global mypy. W1 owns runner/harness changes; add a separate stage only with explicit lead approval and harness coverage.

## Shared onset patch already in W2 #519

W2 branch blob `e45049e6125f5a4fd01ea909696c4c63b41e8414` defines `_ONE = Decimal("1")` in `q_t_onset_observability.py`; main blob `b5adae71946a86743da8d7e970fa4b4c86df0282` lacks it. #519 already carries the fix and focused onset tests. The latest mypy ownership inventory reports SHARED=0. Once #519's shared fix reaches main, W1 can remove its duplicate shared-source delta as planned.

## Validation and boundaries

W1's publisher/harness changes are not yet owner-validated. The next owner action after this handoff is the one combined no-merge Section 5 command from the current W1 branch `AGENTS.md`, which runs candidate syntax/fail-closed/W2-runner/publisher prechecks before VMware and publishes Result 1 and Result 2 independently. Precheck failure must not be described as branch-test execution.

No merge, branch cleanup, market data, fitting, training, threshold selection, testnet or live activity is requested.
