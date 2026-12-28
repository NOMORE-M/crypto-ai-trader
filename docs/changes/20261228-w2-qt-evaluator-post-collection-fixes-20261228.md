# Change — W2 Q_t post-collection evaluator repair (2026-12-28)
- #514: fix onset fraction/report field, support-gated EQ visibility, valid incomplete-day fixture, family counts and audit overrides.
- Fix probability split day-variable typing, cross-partition duplicate fixture and regex case.
- Preserve exact disjoint UTC-day/week and physical-episode validation.
- Fix surge interval, forecast-availability, tau identity, conservative-lead and late-target fixture semantics.
- Narrow optional endpoints/entry evidence and Literal mapping without relaxing runtime gates.
- Correct W2 import order, Mapping/Sequence imports, optional-value narrowing and strict four-class zip.
- Files: W2 Q_t onset/family/calibration/scaling and surge source/tests.
- Tests: owner VM run `20261228T231429Z-1320810` tested exact W2 code head `30c8ccf...`: Ruff PASS (9 paths); focused pytest PASS (20+26+21+103 = 170); scoped mypy FAIL (4 errors, diagnostics absent from Result 2).
- VM: same-run W2 baseline comparison PASS (21 baseline / 0 new); global Ruff/mypy/full pytest FAIL. Main sync `6e876e8...` was documentation-only; final exact-head validation remains pending. No repository-green or market-performance claim.
