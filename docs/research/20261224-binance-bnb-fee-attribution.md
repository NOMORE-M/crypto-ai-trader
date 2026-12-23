# Binance Spot BNB discount and multi-asset fee attribution

**Checked:** 24 December 2026.
**Scope:** Public official documentation and mock-only adapter implementation. No private account, API key, testnet or exchange request was used for this research.

## Commission schedule semantics

Binance's Spot Commission FAQ documents three independent commission groups: `standardCommission`, `taxCommission` and `specialCommission`. The `GET /api/v3/account/commission` response also includes `discount.enabledForAccount`, `discount.enabledForSymbol`, `discount.discountAsset` and `discount.discount`.

The API's `discount` value is a **multiplier applied to standard commission when BNB is used**, not the percentage reduction to subtract from 1. For example, a returned multiplier of `0.25` means the standard component is multiplied by 0.25. The FAQ states that tax and special commissions are not discounted. Both account and symbol flags must be enabled for the BNB path, and the FAQ warns that insufficient BNB causes the full commission to be charged from the received asset instead.

Implementation consequence:
- Keep the normalized gross fee schedule as the default and preserve standard rates separately from tax/special rates.
- Offer the discounted figure only as an explicit estimate and only when both API flags, the BNB discount asset and the multiplier are present.
- Do not claim that a fill will pay in BNB or use the estimate as a guaranteed realized fee. Actual fill rows are authoritative.

## Multi-asset fill attribution

The Spot REST API's `GET /api/v3/myTrades` returns both `commission` and `commissionAsset` for each trade. The endpoint defaults to 500 rows and caps responses at 1,000; its documented `orderId` + `fromId` combination supports paging from the earliest trade ID. Trade commission amounts therefore cannot be safely summed across assets. Deduplicate by trade ID, page through the complete order trade list, then aggregate amount independently for each asset. Preserve the legacy `OrderResult` single-currency summary only where all observed commissions for an order use one asset; expose the full per-asset breakdown separately when there are multiple assets.

## Official references

- Commission FAQ: https://github.com/binance/binance-spot-api-docs/blob/master/faqs/commission_faq.md
- Spot REST API (`GET /api/v3/account/commission`, `GET /api/v3/myTrades`, including the 1,000-row cap and `orderId` + `fromId` paging): https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md

