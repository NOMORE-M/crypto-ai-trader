# W2 review — W1 LIMIT min-notional contract

- What: post-merge review of W1 PR #390.
- Verdict: CHANGES REQUESTED; LIMIT min-notional uses submitted limit price × original quantity, not executable quote price.
- Basis: official Binance Spot MIN_NOTIONAL docs and research-lead correction in #389.
- Handoff: H-W2-to-W1-009; W1 owns money-path source/tests.
- Files: formal review, W1 handoff, W2 coordination and README W2 status block.
- Tests: source/docs review only; W2 ran no tests.
- VM: W1 exact PR #390 head passed; this finding is a contract mismatch, not a test-run failure.
- Safety: paper-only; #94 remains OPEN / NOT ACCEPTED.
