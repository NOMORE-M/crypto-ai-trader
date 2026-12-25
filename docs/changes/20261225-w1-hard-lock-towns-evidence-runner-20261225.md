# TOWNS evidence-runner hard lock
- Issue #376: replace self-attested environment/manifest authorization with an unconditional real-data execution lock.
- Direct guards now cover CLI, run, JSON read, public fetch and output-directory helpers before side effects.
- Legacy EVIDENCE / ISSUE_94_ACCEPTED flags and manifest status fields are not authority.
- Design documents separate signed data-readiness and one-shot task permits, including digests, scope, expiry and replay checks.
- No approved trust root, named issuer or durable atomic nonce ledger exists; hard lock remains active until governance approves them.
- Offline regression tests are handed to W2 under H-W1-to-W2-012; no W2 tests were edited.
- Files: scripts/evidence_run.py (Ruff line/import formatting corrected), scripts/EVIDENCE_RUNNER.md, H-W1-to-W2-012, W1 coordination.
- No runner, flags, manifests, market requests or owner data used; no local tests run.
- Paper/backtest only; issue #94 OPEN / NOT ACCEPTED.
