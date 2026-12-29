# Change — W2 Q_t post-collection evaluator repair (2026-12-28)
- #514: fix onset fraction/report field, support-gated EQ visibility, valid incomplete-day fixture, family counts and audit overrides.
- Fix probability split day-variable typing, cross-partition duplicate fixture and regex case.
- Preserve exact disjoint UTC-day/week and physical-episode validation.
- Fix surge interval, forecast-availability, tau identity, conservative-lead and late-target fixture semantics.
- Narrow optional endpoints/entry evidence and Literal mapping without relaxing runtime gates.
- Correct W2 import order, Mapping/Sequence imports, optional-value narrowing and strict four-class zip.
- Read-only 21-node baseline inventory: docs/research/w2_514_baseline_failure_inventory.md; file-origin provenance is recorded without inferring per-node main failures.
- Latest Result 2 run 20261229T004140Z-1425834 tested exact head 2c6364d...: Ruff PASS (9 paths), focused pytest PASS (170), mypy FAIL (4 errors; diagnostic paths/messages absent).
- Same-run W2 baseline comparison PASS (21 baseline / 0 new); global Ruff/mypy/full pytest FAIL. #514 remains unaccepted; no repository-green or market-performance claim.
