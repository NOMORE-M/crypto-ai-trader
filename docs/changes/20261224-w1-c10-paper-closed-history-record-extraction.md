# C10: paper closed-position history record extraction

- Branch: w1/c10-paper-closed-history-record-extraction-20261224.
- Extracts completed PaperClosedPosition construction into a read-only record builder.
- Preserves entry/exit averages, fee allocation, realised P&L and return fraction.
- Preserves timestamps and model provenance.
- Characterization test covers two partial-close fills and weighted exit accounting.
- Exact-head VMware validation is pending; Worker 1 has not run local tests.
