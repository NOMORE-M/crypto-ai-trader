# W1 C10: triggered protective-exit execution extraction

- Extract the existing post-trigger cancel, revalidation, executable-price preflight and submit path from `process_protective_exits()`.
- Preserve cancel-before-submit order, refreshed position/quote checks, deferred-trigger handling and minimum-notional gates.
- Characterization test first added in `99a11829dfd7d51fb5bba18440435279673bb2b6`; source extraction in `d90e5ac15a34299e48e24b91c0ccae6fa63ebc6b`.
- First owner VMware run: 687 passed, 1 failed, 1 skipped; 82% coverage. The new test's result-count assertion overlooked the pre-trigger open-order result.
- Test-only correction commit: `84c1b8161eeabaa54a6d6975dcc5c740595d0b13`; it checks the final protective result and separately verifies persisted cancellation.
- No production source change after the first validation. Worker 1 has not run local Ruff, mypy or pytest.
- Owner VMware exact-head rerun is pending.
