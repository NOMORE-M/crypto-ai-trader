# W1 C10: triggered protective-exit execution extraction

- Extract the existing post-trigger cancel, revalidation, executable-price preflight and submit path from `process_protective_exits()`.
- Preserve the same cancel-before-submit order, refreshed position check, deferred-trigger handling and minimum-notional gates.
- Keep the existing quote snapshot for preflight and fill submission.
- Add a characterization test proving a resting reduce-only take-profit is cancelled before a triggered stop closes the position.
- Test-first commit: `99a11829dfd7d51fb5bba18440435279673bb2b6`.
- Source extraction commit: `d90e5ac15a34299e48e24b91c0ccae6fa63ebc6b`.
- No local Ruff, mypy or pytest run by Worker 1; owner VMware exact-head validation is pending.
