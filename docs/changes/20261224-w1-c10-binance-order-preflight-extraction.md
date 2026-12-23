# W1 C10: Binance order account-eligibility extraction

- Extract the existing Spot account-permission, startup-reconciliation and local reduce-only inventory checks from `_submit_order_locked()` into `_validate_account_order_eligibility()`.
- Preserve original ordering before ticker, symbol-filter, fee, journal and mutation requests.
- Characterization test first committed as `58589d089747b62306b36b2cb413f7d59988dbfe`; source extraction committed as `7f00c01da0273ce732400e3f316cf3eb4235a5f2`.
- Owner VMware passed at original tested base `c81c7ef4713621f54b2a71a993247a218692dcca` and branch head `73b61c7e557a1c03875feea531df82e6e575919e`, with `ALL_BRANCHES=PASS`.
- Main then advanced through W2 PR #324 to `4ebc5ac27b74ea0c4fa53ed46291bdbda13d575f`; synchronization merge `d952068841f0175f67288ba0527b70b6e2cfc5e2` brings that main commit into this branch without changing W1 source/test blobs.
- The PR base is refreshed to current main. Owner VMware exact-head validation on the synchronized branch is pending.
- Worker 1 has not run local Ruff, mypy or pytest; no further test result is claimed.
