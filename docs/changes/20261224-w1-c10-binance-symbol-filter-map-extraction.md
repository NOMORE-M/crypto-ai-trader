# C10: Binance Spot symbol-filter map extraction

- Branch: w1/c10-binance-symbol-filter-map-extraction-20261224.
- Extracts exchange filter-row validation, map construction and account-specific overlays into _build_symbol_filter_map().
- Preserves validation errors, last-row replacement and partial account-filter merging.
- Adds a characterization test for tick-size override while retaining exchange min/max prices.
- Leaves SymbolRules field construction unchanged; one extraction only.
- Exact-head VMware validation is pending; Worker 1 has not run local tests.
