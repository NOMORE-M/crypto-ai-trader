# W1 C10: triggered protective-exit execution extraction

- Extract the existing post-trigger cancel, revalidation, executable-price preflight and submit path from `process_protective_exits()`.
- Preserve cancel-before-submit order, refreshed position/quote checks, deferred-trigger handling and minimum-notional gates.
- Characterization test first added in `99a11829dfd7d51fb5bba18440435279673bb2b6`; source extraction in `d90e5ac15a34299e48e24b91c0ccae6fa63ebc6b`.
- First owner VMware run: 687 passed, 1 failed, 1 skipped; 82% coverage. The test's result-count assertion omitted the pre-trigger open-order result.
- Test-only correction `84c1b8161eeabaa54a6d6975dcc5c740595d0b13`; subsequent owner run passed at pre-sync head `b43b6ccbbb90bf5b77613b74478e91a455e83466` with `ALL_BRANCHES=PASS`.
- Main then advanced through W2 PR #318 to `07dd0ee582b0469040fe1aa6cbe8273cc201eb8e`; merge commit `7da165be4f3fa14f283424679a464edfa41654d6` synchronizes it into this branch without changing W1 file blobs.
- Owner VMware rerun against the synchronized head is pending. Worker 1 has not run local Ruff, mypy or pytest.
