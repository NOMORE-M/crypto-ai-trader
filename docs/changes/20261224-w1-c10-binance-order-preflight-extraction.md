# W1 C10: Binance order account-eligibility extraction

- Extract the existing Spot account-permission, startup-reconciliation and local reduce-only inventory checks from `_submit_order_locked()`.
- Preserve the original ordering before ticker, symbol-filter, fee, journal and mutation requests.
- Characterization test first committed as `58589d089747b62306b36b2cb413f7d59988dbfe`; source extraction committed as `7f00c01da0273ce732400e3f316cf3eb4235a5f2`.
- No local Ruff, mypy or pytest run by Worker 1; owner exact-head VMware validation is pending.
