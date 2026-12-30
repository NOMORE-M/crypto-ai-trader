---
name: review-pr
description: Perform an independent read-only review of a crypto-ai-trader pull request, especially money-path, exchange, risk, model-contract or security changes.
---

# Read-only review

1. Refresh PR base/head, exact diff, task acceptance and relevant contracts.
2. Do not edit, commit, push, merge or change the reviewed branch.
3. Prioritise correctness, money/risk safety and data integrity. Check for look-ahead/leakage, unclosed candles, window/time-zone off-by-ones, split/purge/embargo errors, indicator parity, Decimal/cost/rounding/precision errors, sizing/stops/partial fills, missing/NaN/stale observations, API/rate-limit/restart/duplicate-order failures, persistence/WAL/transaction recovery, impossible fills/cost omissions/survivor bias, concurrency and regression coverage.
4. Reproduce material issues where safe. Do not claim a test ran unless it ran.
5. Report severity, file:line, failure scenario, impact, minimal reproduction and recommended correction. Distinguish confirmed bugs from questions and risks.
6. End with `VERDICT: APPROVED` or `VERDICT: CHANGES REQUESTED`, listing open findings. Routine review must not become a coordinator bottleneck.
