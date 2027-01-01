# SCORECARD-487-STAGE2 — 2027-01-01
- What: bind scorecard frontiers to immutable Q_t registration, outcome and six-partition provenance.
- Why: replace caller-asserted split strings with ledger-backed fail-closed checks.
- Files: scorecard/ledger helpers, synthetic tests, and both Q_t provenance contracts.
- Tests: owner VMware run 20270101T050638Z-52191 passed focused threshold/scorecard suites and full pytest; shell regression harnesses passed.
- Ruff/mypy: focused scorecard Ruff/mypy, threshold and quote-pilot Ruff, and repository-wide Ruff all PASS.
- VMware: exact main 718e9433f548bb95ea9fdd4af86cba703e411b26 and candidate de22841826949af3a9011d185fb4d7c4ad9a68ba; ALL_STAGES=PASS, zero failures, ALL_BRANCHES=PASS.
- Report: W1 publication commit e28e215a0aca5738a5c04f9ef76ddf6b3867988b; candidate PASS is also in PR comment 8273623268. The report file currently omits the worker/* candidate block because the publisher allowlist is stale; PR remains draft pending reconciliation.
