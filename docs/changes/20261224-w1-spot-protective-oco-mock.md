# W1-6 — mock-backed LONG Spot protective OCO

- Add an optional normalized Spot protection capability and OCO request/result types.
- Mock adapter reserves base inventory once for paired SELL take-profit and stop-limit legs.
- Validate price ordering, symbol filters, tracked position and available free base quantity.
- Verify fill/sibling-cancel, whole-list cancellation, halt cleanup and stop-limit gap non-fill.
- Document official Binance OCO endpoints, order-count impact, cancellation semantics and residual stop-limit risk.
- Binance authenticated OCO placement remains unimplemented; no live requests or orders.
