---
name: review-pr
description: Perform an independent read-only review of a crypto-ai-trader pull request, especially money-path, exchange, risk, model-contract or security changes.
---

# Read-only review

1. Refresh PR base/head, exact diff, task acceptance and relevant contracts.
2. Do not edit, commit, push, merge or change the reviewed branch.
3. Prioritise correctness, data/availability leakage, money/risk safety, exchange fidelity, persistence/recovery, concurrency and regression coverage.
4. Reproduce material issues where safe. Do not claim a test ran unless it ran.
5. Report severity, file:line, failure scenario, impact, minimal reproduction and recommended correction. Distinguish confirmed bugs from questions and risks.
6. End with `VERDICT: APPROVED` or `VERDICT: CHANGES REQUESTED`, listing open findings. Routine review must not become a coordinator bottleneck.
