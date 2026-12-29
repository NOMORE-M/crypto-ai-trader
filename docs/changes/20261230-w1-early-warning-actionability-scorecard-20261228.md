W1 #487/#486/#454 synthetic research package and W2 label-stage validation repair.
Why: fix paired-lead type/test defects and close the W2 label-test gate without changing W2 code.
Files: scorecard + tests; W2 scoped runner/harness; W1 publisher/harness; AGENTS; W1/README/CONTINUE status.
Result 1: 20261229T170143Z-1808961 tested 8e4b471; scorecard Ruff/mypy/pytest FAIL; repository Ruff 15, mypy 34, pytest 28 failures.
Fix: explicit optional-cutoff narrowing; NO_WARNING interval now straddles its strict cutoff; test imports reordered.
W2 gate: add W2_FOCUSED_QT_LABELS; carry collected/passed/failed counts into Result 2; assert W2-only path filtering and fail-closed behavior.
Sync: Section 5 fetches origin/main without switching local main (586e83c); regression guard (65dee5a).
Current head a242bdba00cba45700785762ada6387d4b9b4ebb; GitHub read-back only, no local shell/harness/project/VM PASS claimed.
No W2 source/test files, production path, model features/schema, market rows, thresholds or training changed.
#347 remains zero admitted exact historical rows; empirical metrics NOT_EVALUABLE; #487 ACTIVE / #521 OPEN-DRAFT / NOT ACCEPTED.