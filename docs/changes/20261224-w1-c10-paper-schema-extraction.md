# W1-10 — extract paper account/order schema setup

- Move account, baseline and order DDL plus its status index into a dedicated SQLite paper-store helper.
- Preserve the existing table definitions, column order and index.
- Add a characterization test for account, baseline and order schema layout.
- The test was committed before the extraction.
- No migration or ledger-row mutation is intended.
- Owner exact-head VMware validation is pending; no local test run is claimed.
