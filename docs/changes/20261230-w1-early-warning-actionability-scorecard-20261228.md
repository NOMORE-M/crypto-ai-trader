W1 #487/#486/#454 synthetic research package and W2 label-stage validation repair.
Why: correct paired-lead typing/boundary test and close W2 label-test coverage gap.
Files: paired scorecard/tests; W2 scoped runner/harness; W1 publisher/harness; W1/README/CONTINUE status.
Result 1: 20261229T170143Z-1808961 tested 8e4b471; scorecard Ruff/mypy/pytest FAIL; global Ruff 15, mypy 34, full pytest 28 failures.
Scorecard correction: explicit optional cutoff narrowing and NO_WARNING fixture interval across the strict cutoff; test imports reordered.
W2 gate: W2_FOCUSED_QT_LABELS added; Result 2 parser counts and W2-only diagnostic ownership added; regression covers fail-closed behavior and Result 1 isolation.
Owner sync: Section 5 fetches origin/main without switching local main; static guards reject the old switch/pull pattern.
Executable/test head a242bdba; docs/status parent 731c2ce. GitHub read-back only; no shell/harness/project/VM PASS is claimed.
No W2 source/test, production feature/schema, market rows or candidate/threshold selection changed.
#347 has zero admitted exact historical rows; metrics NOT_EVALUABLE; #487 ACTIVE / #521 OPEN-DRAFT / NOT ACCEPTED.