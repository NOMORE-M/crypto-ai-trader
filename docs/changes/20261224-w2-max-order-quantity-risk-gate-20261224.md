# W2 — maximum order quantity risk gate
- Implement H-W1-to-W2-004 in the independent risk boundary.
- Default `RiskLimits.maximum_order_quantity` to the shared exchange hard ceiling.
- Permit stricter limits; reject non-finite, non-positive or above-ceiling limits.
- Reject oversized BUY and reduce-only SELL orders before portfolio approval paths.
- Keep the existing positional `maximum_market_price_age_seconds` argument stable.
- Use `Decimal`; retain the shared constant with no duplicate ceiling.
- Add default, validation, over-limit, reduce-only and in-limit regressions.
- Files: risk module, risk tests, W2 coordination/README status block, this fragment.
- Exact-head VMware: prior run stopped at Ruff E501; corrected and synchronized, retest pending.
