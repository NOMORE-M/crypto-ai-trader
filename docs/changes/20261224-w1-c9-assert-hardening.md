# W1-9 — replace Binance signing assert

- Replace the signing-path `assert` with an explicit normalized authentication failure.
- Add a mock-HTTP regression for missing credentials after the initial preflight check.
- Audit W1-owned Python modules and scripts for other `assert` statements.
- Vulture scan not run: sandbox has no Vulture and DNS prevents clone/package install.
- Dead-code deletion is not claimed; no unverified symbol was removed.
- VMware exact-head validation: pending.
