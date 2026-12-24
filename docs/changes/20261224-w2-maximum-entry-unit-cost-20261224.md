# W2 maximum entry unit cost
- Adds policy-v3 `TradeDecision.maximum_entry_unit_cost` using the frozen quiet-base formula.
- Carries the positive Decimal cap to non-reduce-only BUY `OrderRequest` values.
- Refuses new application LONG BUY construction when the cap is absent.
- Keeps the cap outside model inputs; v1/v2 decisions and legacy/manual orders remain readable.
- Documents quote/base units and the paper ask, slippage, tick and fee basis.
- Adds exact/just-over, unsupported-timeframe, legacy and propagation regressions.
- Hands actual fill enforcement and nullable persistence to W1 issue #331.
- VMware: exact-head owner validation required; no merge yet.
