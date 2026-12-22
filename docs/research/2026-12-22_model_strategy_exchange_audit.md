# Research and official-document review — 22 December 2026

**Read date:** 22 December 2026 (Sydney).
**Scope:** current official Binance Spot API / filter documentation, current Binance Australia legal disclosure and ASIC enforcement information, and peer-reviewed cryptocurrency forecasting studies / original methodological papers. Sources are linked below with what they actually establish. No account login, API key, testnet, paid data source or exchange order was used.

## 1. Binance Spot interface facts verified against official sources

| Primary source | Confirmed detail | Engineering consequence |
|---|---|---|
| [Binance Spot REST API — general information](https://developers.binance.com/en/docs/products/spot/rest-api) | Binance recommends `https://data-api.binance.vision` for public market-data-only requests. Request parameters `startTime`, `endTime` and `timestamp` may be milliseconds or microseconds. HTTP 429 denotes rate-limit exhaustion; failure to back off after 429 can lead to HTTP 418 IP bans, and `Retry-After` is provided. The documented matching-engine request timeout is 10 seconds and the execution status can be unknown; a timeout is not proof an order failed, and Binance directs the caller to query order status. | Keep unauthenticated public market data separate from signed trade/account endpoints. Honour `Retry-After`. Treat timeouts/5XX with unknown order state as reconciliation events; do not blindly resubmit a create-order request. |
| [Binance Spot REST API — trading endpoints](https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/rest-api/trade) | New order and account/order operations are distinct TRADE endpoints. `newClientOrderId` uniqueness is documented among open orders; a prior order can be re-used once filled. Signed requests include a timestamp; `recvWindow` cannot exceed 60,000 ms. | A locally stable client ID is necessary but not sufficient for retry idempotency after a timeout or fill. Query by symbol/client order ID and reconcile status before any resend. Signed time/receive-window handling and order-query recovery must be in the exchange adapter. |
| [Binance Spot symbol filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md) | `PRICE_FILTER` enforces min/max price and tick-size multiples; `LOT_SIZE` enforces min/max quantity and step-size multiples; `MIN_NOTIONAL` / `NOTIONAL` apply notional bounds, with market-order reference-price rules. The filters are symbol data returned from exchange metadata. | Fetch and version current symbol rules. Use Decimal arithmetic and validate tick/lot/notional limits before every order; do not hardcode symbol precision or minimum sizes. |
| [Binance Spot REST API changelog and product navigation](https://developers.binance.com/en/docs/products/spot/rest-api) | Spot, Margin and Futures are separate product/API areas in Binance's documentation. | Build Spot first. No futures/margin adapter or product assumption is included in the current work. |

The repository's `BinanceSpotAdapter` includes public market-data methods and an opt-in authenticated Spot account/order path, gated by explicit trading permission, credentials and an injected `LocalExchangeState` provider. The adapter is not wired into the strategy/application runtime, and the concrete durable local-state provider is absent. No authenticated request was sent, so account-specific behavior remains unverified.

## 2. Australia/product-permission scope

- [Binance Australia legal/licence disclosure](https://www.binance.com/en-AU/about-legal/licenses), read 22 December 2026, states InvestbyBit Pty Ltd (trading as Binance Australia) operates a digital currency exchange registered with AUSTRAC. The page does not confirm this user's account-level Spot eligibility or the exact API product permissions.
- [ASIC media release 26-055MR](https://www.asic.gov.au/about-asic/news-centre/find-a-media-release/2026-releases/26-055mr-binance-australia-derivatives-ordered-to-pay-10-million-penalty-for-onboarding-failures-causing-millions-in-client-trading-losses), published in 2026 and read 22 December 2026, records a Federal Court penalty against Oztures Trading Pty Ltd (Binance Australia Derivatives) for historical derivative-client classification failures between July 2022 and April 2023. It concerns derivatives onboarding; it is not evidence that this user's Spot account is permitted or prohibited.
- No account login was attempted. Account-specific product availability, API Spot trading permission, withdrawal permission, and IP allow-list configuration remain **unverified**. A human account-owner check is required before a later live phase. For any future API credential, the documented project security requirement is trade-only permission, withdrawal disabled, IP allow-list enabled, environment-variable injection, and no credential in source, settings UI, logs or test output.

## 3. Predictability evidence and what it does not show

### Liquidity-conditional momentum and reversal

Zaremba, Bilgin, Long, Mercik and Szczygielski (2021), *Up or down? Short-term reversal, momentum, and liquidity effects in cryptocurrency markets*, *International Review of Financial Analysis* 78, Article 101908, DOI [10.1016/j.irfa.2021.101908](https://doi.org/10.1016/j.irfa.2021.101908). The paper studies more than 3,600 cryptoassets over 2015–2021. Its abstract reports short-term reversal across many coins, but daily momentum for the handful of largest and most tradeable coins; the effect depends on liquidity. **Implication:** test liquidity-conditioned effects and cross-sectional differences. It does not establish that a single-asset oversold threshold identifies multi-week cycle lows.

### Predictor and algorithm comparison under out-of-sample evaluation

Yae and Tian (2022), *Out-of-sample forecasting of cryptocurrency returns: A comprehensive comparison of predictors and algorithms*, *Physica A* 598, Article 127379, DOI [10.1016/j.physa.2022.127379](https://doi.org/10.1016/j.physa.2022.127379), published 15 July 2022. Their comparison covers daily BTC, ETH and XRP returns. The published abstract says investor-attention and trading-volume predictors that appeared in-sample did not produce statistically significant out-of-sample predictability in their test, while changes in stochastic correlation with stock markets were the only meaningful predictor in that sample; algorithm performance varied and mechanism-inspired predictors performed better than generic algorithms. **Implication:** do not assume more volume features or a more complex learner improve out-of-sample performance; retain features only after an identical, frozen OOS comparison. The results are specific to those three assets and that daily-return target.

### Backtest/model-selection bias

Bailey, Borwein, López de Prado and Zhu (2017), *The Probability of Backtest Overfitting*, *Journal of Computational Finance*, DOI [10.21314/JCF.2016.322](https://doi.org/10.21314/JCF.2016.322). The original paper explains why a conventional holdout can be unreliable after repeated strategy selection and proposes combinatorially symmetric cross-validation (CSCV) to estimate probability of backtest overfitting. **Implication:** the repository's held-out test must not be repeatedly re-used to choose features, thresholds or strategy variants; freeze decisions on validation and reserve later periods/unseen instruments for confirmation. Do not quote a CSCV result unless the method is actually run.

### Proper scoring and probability quality

Gneiting and Raftery (2007), *Strictly Proper Scoring Rules, Prediction, and Estimation*, *Journal of the American Statistical Association* 102(477), DOI [10.1198/016214506000001437](https://doi.org/10.1198/016214506000001437). The paper formalizes proper scoring rules for probabilistic forecasts. **Implication:** assess forecast probabilities with Brier score/log loss and calibration diagnostics, not directional accuracy alone. This does not establish profitability after costs.

## 4. Research conclusions for this repository

1. There is no primary research basis here to replace the existing regularised linear benchmark with a more complex model, or to add a fixed oversold/RSI/DCA rule to production.
2. Current market studies examine daily cross-sectional or short-horizon return prediction, not the repo's desired *accumulate near cycle/local lows, then scale out into strength* objective. No cycle-low accuracy or multi-cycle return statistic was established by this review.
3. Keep liquidity/spread, regime and cost context as candidate variables. Their incremental usefulness must be shown on frozen chronological/unseen-asset test partitions and after the actual fee, spread and slippage model.
4. The current surge label is an upward excursion target with protective-stop constraints, not a local-low label. A valid cycle-low research target needs an explicit causal decision time (only past data at entry), a future confirmation/horizon rule, and next-executable-price entry. The label must not select the historical minimum retrospectively as an entry.
5. The current owner-data gates remain decisive: complete owner-local corporate-action coverage, point-in-time spread for every selected held-out signal, adequate class/signal support, calibrated probabilities and positive after-cost protective-path expectancy. Until these exist, no strategy/model improvement is claimed.

## 5. Review log

- 2026-12-22 — Binance official Spot REST API general information, trading endpoints and filter specification: public market-data-only base URL, timestamp units, retry-after/rate-limit and timeout-unknown semantics, trade endpoint/client-order-ID behavior, signed request time window and symbol execution filters.
- 2026-12-22 — Binance Australia legal disclosure and ASIC 26-055MR: corporate DCE registration disclosure and a separate historical derivatives onboarding enforcement finding; neither establishes the user's account-level product access.
- 2026-12-22 — Zaremba et al. 2021 and Yae & Tian 2022, peer-reviewed return prediction papers: liquidity-dependent reversal/momentum; some popular predictors failed out of sample in BTC/ETH/XRP daily sample.
- 2026-12-22 — Bailey et al. 2017 and Gneiting & Raftery 2007, original methodological papers: repeated backtest selection can overfit; probabilistic predictions require proper scoring/calibration.

This note was researched on the date above; exchange endpoints, limits, symbol filters, eligibility, legal status and research results must be rechecked before any future exchange implementation or live release.


## 6. Additional official Spot account and metadata endpoints checked

These sources were checked on 22 December 2026 while cross-checking the isolated adapter's private Spot path. They confirm API contracts, not account permissions or live execution:

| Official source | Confirmed detail | Consequence |
|---|---|---|
| [Spot REST API — Account information](https://developers.binance.me/en/docs/catalog/core-trading-spot-trading/api/rest-api/account) | `GET /api/v3/account` is signed `USER_DATA`; it requires an API key header and signed timestamp, returns balances as separate `free` and `locked` amounts, and returns permission indicators such as `canTrade` and `permissions`. The documented request weight is 20. | The adapter normalizes available and locked balances separately and exposes Spot permission fields; those authenticated response paths have not been run against an actual account. Public market-data access is not evidence of account permission. |
| [Spot REST API — General / Exchange information](https://developers.binance.com/en/docs/products/spot/rest-api) | `GET /api/v3/exchangeInfo` returns current symbol status, base/quote assets, per-symbol filters and a `rateLimits` array containing `REQUEST_WEIGHT`, `ORDERS` and `RAW_REQUESTS` limit definitions. | Query live metadata at runtime; do not hardcode precision, lot sizes, min notional or rate limits. Reject symbols not enabled for Spot. |
| [Spot REST API — Trade endpoints](https://developers.binance.com/en/docs/products/spot/rest-api) | The trade reference separates new order, order query, open orders and cancellation. Order query/cancel are symbol-scoped; cancellation by exchange order ID is the preferred documented route where available. | A portable order interface must retain the symbol and exchange order ID as well as the client ID to support cancel/recovery across restarts. |
| [Spot Commission Rates FAQ](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/commission_faq.md) | The account commission endpoint is `GET /api/v3/account/commission`; the documented commission components include standard, tax and special rates and may vary by pair/account/discount. | The adapter requests per-symbol account commission rates, includes standard/tax/special components, and normalizes returned trade commissions; no account fee schedule or discount was checked in this audit. |
| [Official Binance Spot API source repository](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md) | The primary open-source reference documents `/api/v3/time`, `/api/v3/exchangeInfo` and public order/candle routes; it is maintained by Binance. | Use the canonical docs repository as the contract source for public endpoint details and version changes. |

No authenticated request was sent. The private adapter methods exist, but account-specific permissions, the current account fee schedule, and live symbol restrictions remain unverified. The adapter still requires a concrete durable `LocalExchangeState` provider and application runtime integration. Do not create an API key for this audit.


## 7. Adapter implementation cross-check — official references and code limits

Read again on 22 December 2026 against the official Binance REST documentation and Binance-maintained `binance-spot-api-docs` repository:

| Official source | What it confirms for this implementation | What remains incomplete |
|---|---|---|
| [General Spot REST information](https://developers.binance.com/en/docs/products/spot/rest-api) and [REST API reference](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md) | `/api/v3/time`, `/api/v3/exchangeInfo`, signed requests, order and account operations are separate API contracts. REST timestamps are milliseconds by default, and `recvWindow` has a documented maximum. A timeout or server-side error on a matching-engine mutation can leave execution status unknown. | The adapter performs server time offset and sends a signed `recvWindow`; order mutation timeouts are treated as unknown and queried before another submit. Runtime integration is not present. |
| [Binance REST rate-limit handling](https://developers.binance.com/en/docs/products/spot/rest-api) | HTTP 429 means request weight/rate limits were exceeded; repeated violations or failure to back off may result in HTTP 418 IP bans; responses include `Retry-After`. | The adapter observes 429/418 and retries read operations with backoff. Rate-limit state is not yet centrally shared across multiple processes/adapters. |
| [Binance Spot filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md) | Defines `PRICE_FILTER`, `LOT_SIZE`, `MARKET_LOT_SIZE`, `MIN_NOTIONAL` and `NOTIONAL`, including market-order applicability flags. The same reference also documents dynamic price and account/order-count filters. | The adapter parses static price/lot/notional filters and their market flags. It does **not** locally implement every dynamic/account-dependent filter (including `PERCENT_PRICE_BY_SIDE`); server-side acceptance remains authoritative. |
| [Binance Spot Commission Rates FAQ](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/commission_faq.md) | REST `GET /api/v3/account/commission` reports standard, tax and special maker/taker/buyer/seller rate fields. The documented fee formula adds the buyer or seller component to the maker/taker component; a BNB discount applies to standard commission only when eligible. | The commission-correction branch sums all four components for each group. The normalized schedule exposes buyer/seller add-ons, and the BUY quote precheck uses taker + buyer. It deliberately keeps the full undiscounted rate because BNB availability at fill is not guaranteed. Account tier/actual discount payment remains unverified. |
| [Binance Spot account and order response schema](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md) | Account records distinguish free/locked balances; trade/order responses include order ID, client ID, execution quantity, cumulative quote quantity and commission fields. | Spot inventory is normalized from base-asset balance; acquisition cost is left unset because account balances alone do not identify lot-level cost basis. The concrete durable local-state reconciler is not yet implemented. |

No private request was made to validate an account response, fees or permissions. Do not infer region eligibility from public docs; the account owner must confirm Spot/API trading permission, withdrawal-disabled status and IP allow-listing without sharing keys in this workflow.


## 8. Australian product and account eligibility — public documentation only

Read 22 December 2026. These sources do not inspect or determine the permission set of the repository owner's account:

| Official Binance source | What it establishes | What it does not establish |
|---|---|---|
| [Binance Australia identity-verification FAQ](https://www.binance.com/en-AU/support/faq/detail/360027287111) (page updated 5 May 2026) | Binance says verification level determines account trading limits; its FAQ says new users need the Verified level for products and trading, and unverified existing accounts may be restricted to Withdraw Only. | It does not tell us the owner's KYC tier, account entity, product eligibility, or whether API trading is currently enabled. |
| [Binance Australia Spot trading guide](https://www.binance.com/en-AU/how-to-buy/bitcoin) | The public AU guide describes Spot trading, while explicitly saying product availability depends on jurisdiction and eligibility. | A public guide is not a guarantee that every pair, account or API key is eligible. |
| [Binance Australia derivatives wind-down announcement](https://www.binance.com/en-AU/blog/all/5937431074265361443) (6 April 2023) | Binance announced it would wind down the Australian derivatives business and described its local Spot platform. | This is a dated historical announcement, not evidence of the current permission set for a particular account in December 2026. It must not be used to infer the owner's current Margin/Futures availability. |
| [Binance Spot account information API](https://developers.binance.com/en/docs/products/spot/rest-api) | The signed account-information response includes `canTrade` and permission fields, which can be checked by an authenticated account owner/adapter. | No such request was made here. |

The only supported implementation scope in this repository is **Spot**. The current adapter checks `canTrade` and the `SPOT` permission when asked to submit a new Spot order, but it is not wired into the app. No Margin or Futures adapter or order path was implemented. Do not assume Margin/Futures access is either present or absent on an individual account based on public web pages. Before any future private integration, the owner must verify their account's legal entity/jurisdiction, KYC level, Spot/API permissions, and each symbol's trading availability in the authenticated account UI/API. No credentials or external account were accessed for this audit.

## 9. Buyer/seller commission components — adapter correction

**Read date:** 22 December 2026 (Sydney).

Primary reference: [Binance-maintained Spot Commission Rates FAQ](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/commission_faq.md), read 22 December 2026. It specifies separate `maker`, `taker`, `buyer` and `seller` components under each of `standardCommission`, `taxCommission` and `specialCommission`. Its worked example calculates a SELL fee using the maker/taker component plus the seller component, and a BUY fee using the liquidity component plus buyer component. The same document says the BNB discount applies to standard commission only when the account and symbol are eligible and BNB is available.

**Source-code finding:** `BinanceSpotAdapter.get_fee_schedule` previously summed only maker and taker keys from the three component groups. The BUY free-quote precheck then used the raw taker value. Both paths omitted buyer/seller surcharges, so the estimated fee and required quote balance could be understated. The correction adds normalized buyer/seller fractions to `FeeSchedule`, computes side-aware maker/taker rates, and uses taker + buyer for BUY quote-balance preflight. No actual user commission rate was queried.

**Discount policy:** the preflight intentionally does not reduce the standard fee for a possible BNB discount. The response's eligibility flags do not establish that sufficient BNB will be available when partial fills execute. The full undiscounted rate is retained as a conservative estimate. Multi-currency commissions across fills still cannot be represented by the current single-fee-asset `OrderResult` shape and remain a separate limitation.

**Validation:** a regression test uses the documented response shape with distinct component values and enabled discount flags. It asserts each component and side-specific combined rate. The owner VMware full suite has not yet run on this branch; no passing result is claimed.
