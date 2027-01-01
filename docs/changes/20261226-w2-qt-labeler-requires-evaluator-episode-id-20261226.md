# W2 evaluator Q-episode identity fix
- What: require the full-grid evaluator's Q-episode ID and episode-start provenance.
- Why: preserve one physical episode ID across adjacent eligible Q_t rows.
- Files: Q_t labeler, synthetic tests, W2 coordination, this fragment.
- Tests: not run by W2; awaiting owner VMware validation.
- VM: exact-head --no-merge command will be pinned in PR.
