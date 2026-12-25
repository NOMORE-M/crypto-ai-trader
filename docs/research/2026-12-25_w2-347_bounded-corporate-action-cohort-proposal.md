# Bounded corporate-action eligibility proposal — ordinary crypto Spot cohort

Date: 25 December 2026  
Issue: [#347 — bounded cohort feasibility](https://github.com/NOMORE-M/crypto-ai-trader/issues/347)  
Repository baseline: `main` at `b85441bb51e50cc785b4c603775c6ec9556527e4`.

## Decision

**No exact instrument/time interval in the pinned historical universe can be admitted as complete corporate-action coverage on the evidence reviewed here. The presently defensible eligible set is empty.**

The proposed product boundary for a future first early-surge cohort is **ordinary crypto-native Binance Spot**, with bStocks/tokenised securities explicitly separated and excluded. That is a product-class recommendation, not a membership list: every historical symbol still needs exact identity evidence, and an unmatched symbol must remain unknown rather than being presumed ordinary crypto.

The blocker is not proof that all assets experienced actions. It is the absence of a public, source-backed, exhaustive no-event history for exact ordinary Spot instrument identities across the requested interval. Binance's current exchange metadata and positive-event announcements do not provide that proof. The existing catalogue policy is therefore retained: no `complete=true` assertion, and no historical window is admitted by an empty event list.

## Scope and source freshness

Issue #347 supplies the reference universe of 542 Binance Spot USDT instruments, identity-set SHA-256 `323b9f9cd80691ad1fbb8770316defa093919d7d48c7fdbf7db2eac9bb375055`, manifest SHA-256 `074876df61aaf6e2663ed2e2b7dae4b65eba2098065180663e8a187d92ad40de`, and interval `2026-05-26T21:16:28.203145Z` through `2026-12-21T05:16:28.203145Z`. The hashes are reproduced from the issue body only; the owner-local manifest and archive were not opened or accessed.

This proposal refreshed public primary-source material through 25 December 2026, including the Binance bStocks FAQ (published 11 June, updated 1 December), Binance's 24 December dividend notice, the current ADGM Official List, the 16 December ADGM admission notice, and individual BTech/ADGM disclosures. Repository evidence was re-read from `docs/CORPORATE_ACTION_CATALOGUE.md` and `docs/research/2026-12-22_bstocks_split_onchain_timeline.md`.

## Why bStocks must be a separate product cohort

Binance describes bStocks as tokenised securities issued by BTech Holdings Limited in the ADGM, representing contractual/economic exposure to underlying securities rather than direct share ownership. The underlying set includes equities and ETFs; product documentation describes a 24/7 secondary market. Corporate actions can include dividends, splits, reverse splits, mergers, tender offers, rights, warrants, spin-offs, delistings, ETF distributions and liquidations. Depending on the action, the issuer may use a multiplier adjustment, reinvestment, sale of property, cash-in-lieu, adjustment, suspension or another permitted method. Binance also says advance notice is not guaranteed in every circumstance.

This is a different price-formation, legal and market-hours regime from ordinary crypto Spot. A single early-surge model should not mix the two product classes without a separately approved bStocks cohort, feature/market-hours treatment, source-coverage design and event-level evaluation. This proposal therefore excludes bStocks from the first ordinary-crypto model. This exclusion must use authoritative product identity (Binance bStocks tag/product classification, issuer/ADGM security identity and exact Spot pair), **never a trailing-`B` suffix heuristic**.

Sources:
- Binance [bStocks FAQ](https://www.binance.com/en/support/faq/detail/f0c03cd6509a4085b4cce1636f16be38): product identity, instruments, corporate-action types/mechanisms and notice limitations.
- ADGM [Official List of Securities](https://www.adgm.com/financial-services-regulatory-authority/listing-authority/official-list-of-securities): issuer, security description/type and ISIN; not by itself a Binance Spot pair or historical admission crosswalk.
- Example security-specific source: [BTech MongoDB bStocks prospectus, approved 13 October 2026](https://www.adgm.com/globalassets/market-disclosure/content/prospectus/btech-holdings-prospectus---13-october---mongodb-bstocks_10_13_2026_15-50-58.pdf), which identifies the underlying MDB security and certificate ISIN AE000A4AXWH7. Binance's [MDBB/USDT product page](https://www.binance.com/en/trade/MDBB_USDT?contentId=377416179611448) is a separate exchange-side pair/product cross-check. Neither source establishes a complete historical action ledger.

### Exact positive bStocks event evidence

The following are positive action observations, not proof of complete event history. For the three splits, the Spot `effective_at` is the observed first resumed 5-minute candle open supplied in the existing owner-run public-kline record. The issuer adjustment time and the on-chain multiplier/eligibility time are different instants.

| Exact Binance Spot / issuer identity | Action and verified times | Price-basis boundary | Source coverage and disposition |
|---|---|---|---|
| `SNDKB/USDT` | 8-for-1 forward split. Issuer-reported adjustment: 20 Nov 2026 02:59 UTC; owner-retrieved multiplier state changed 1→8 at the 01:00 UTC eligibility snapshot. | 20 Nov 2026 14:30 UTC, first resumed 5m candle open. Pre-to-post reference factor 0.125. | Positive event verified by BTech/ADGM disclosure and Binance [split notice](https://www.binance.com/en/support/announcement/detail/ec32e6657ae341b3b57f1b154c330c6d). Owner-supplied log scan covers the mapped contract from deployment block 102,441,263 to block 140,814,149; the event-source boundary is not a complete all-action history. |
| `SNXXB/USDT` | 1-for-8 reverse split. Issuer-reported adjustment: 8 Dec 2026 09:23 UTC; owner-retrieved multiplier state changed 1→0.125 at the 01:00 UTC eligibility snapshot. | 8 Dec 2026 14:30 UTC, first resumed 5m candle open. Pre-to-post reference factor 8. | Positive event verified by BTech/ADGM disclosure and Binance [reverse-split notice](https://www.binance.com/en/support/announcement/detail/132fa53e22364ae894398952b56e779e). Owner-supplied log scan covers the mapped contract from deployment block 109,896,881 to block 140,814,149; the event-source boundary is not a complete all-action history. |
| `CYPHB/USDT` | 1-for-10 reverse split. Issuer-reported adjustment: 11 Dec 2026 04:29 UTC; owner-retrieved multiplier state changed 1→0.1 at the 01:00 UTC eligibility snapshot. | 11 Dec 2026 14:30 UTC, first resumed 5m candle open. Pre-to-post reference factor 10. | Positive event verified by BTech/ADGM disclosure and Binance [reverse-split notice](https://www.binance.com/en/support/announcement/detail/c1772bbe1c894676848286c854ce89f8). Owner-supplied log scan covers the mapped contract from deployment block 120,664,583 to block 140,814,149; the event-source boundary is not a complete all-action history. |
| `GOOGLB` (issuer certificate ticker) | Cash dividend reinvested into underlying shares. Underlying ex-dividend date: 7 Dec 2026; multiplier 1.000478→1.001020; issuer adjustment time 7 Dec 2026 07:48 GST (03:48 UTC). | No verified Binance Spot OHLC price-basis boundary is established by the issuer disclosure. Do not copy the ex-date, issuer time or multiplier time into `effective_at`. | Positive event: [BTech Services/ADGM Alphabet bStocks disclosure](https://www.adgm.com/globalassets/market-disclosure/content/disclosure/disclosure-on-corporate-action-affecting-alphabet-bstocks_12_14_2026_13-13-28.pdf). No complete event history is established. Binance's current [GOOGLB/USDT Spot product page](https://www.binance.com/en/trade/GOOGLB_USDT?contentId=393001388141645) independently labels the pair as Alphabet (bStocks). |

For the three split cases, the existing repository record reports an owner-supplied scan of three exact contracts, 768 contiguous ranges and six decoded logs through block 140,814,149, followed by a separate owner-supplied public 5m kline check. Those outputs were not re-run for this proposal. Even if every relevant multiplier log was returned for those contract/range pairs, this proves only the reviewed multiplier-event channel for those contracts and that block range. It does not establish historical address migrations, all issuer action channels, or absence of non-multiplier actions. The existing research record explicitly leaves coverage `not_asserted`.

### New 24 December dividend notice — after the pinned history cutoff

Binance's [24 December 2026 cash-dividend announcement](https://www.binance.com/en/support/announcement/detail/ef952ccde722471196cea042e987c0e3) (published 03:00 UTC, updated 08:41 UTC) maps 12 underlying securities/ETFs to these exact bStocks Spot pairs:

| Underlying ticker | bStocks pair |
|---|---|
| MU | `MUB/USDT` |
| MVLL | `MVLLB/USDT` |
| INTW | `INTWB/USDT` |
| SKDD | `SKDDB/USDT` |
| SKUU | `SKUUB/USDT` |
| NVDL | `NVDLB/USDT` |
| MUU | `MUUB/USDT` |
| SOXS | `SOXSB/USDT` |
| KORU | `KORUB/USDT` |
| SOXL | `SOXLB/USDT` |
| TMF | `TMFB/USDT` |
| DRAM | `DRAMB/USDT` |

The corrected notice says the dividend is reinvested net of applicable withholding taxes/fees/costs and that on-chain holders receive the adjustment through a multiplier. Eligibility snapshots are 28 Dec 2026 01:00 UTC (MUB), 29 Dec 2026 01:00 UTC (the ten listed pairs from MVLLB through TMFB) and 30 Dec 2026 01:00 UTC (DRAMB). The same notice says Spot trading of these pairs is not affected; it separately schedules conversion/deposit/withdrawal pauses and says those services resume when distribution is complete, without another announcement. The notice was updated on 24 December to remove SOXX and add SOXS; use the corrected body mapping `SOXS→SOXSB`, not the superseded SOXX mapping.

These are future record/eligibility and service-operation times as at 25 December, not a published multiplier-effective time or Spot price-basis boundary. Binance's FAQ says the multiplier is adjusted after the record date, but the announcement does not give the exact on-chain update time. Preserve the event as a positive pending corporate-action lead with unresolved actual multiplier time and unresolved price-basis boundary. It is outside the issue's pinned interval ending 21 December and must not be backdated.

### Additional ADGM identity evidence

The ADGM [16 December 2026 notice of admission](https://www.adgm.com/globalassets/market-disclosure/content/anouncement/admission-of-securities-to-the-official-list--btech-holdings-limited_12_15_2026_15-34-14.pdf) lists BYD bStocks, Pop Mart bStocks and GigaDevice bStocks as BTech Holdings Limited certificates over shares, with ISINs AE000A4AYGP1, AE000A4AYGW7 and AE000A4AYGZ0. This is positive legal/product identity evidence, not a Binance Spot symbol crosswalk. Do not invent a pair by appending a letter or assuming that every ADGM-listed certificate is present in the pinned 542 historical universe.

## Universe reconciliation — counts are not interchangeable

The repository and issue contain several different snapshots:
- Issue #347's reference is 542 historical Spot USDT instruments over the pinned interval and identity-set hash above.
- `docs/CORPORATE_ACTION_CATALOGUE.md` records a separate archive census of 543 historical Spot USDT markets over a different interval/snapshot.
- The same repository document records a current 538-instrument Spot USDT crosswalk, with 128 current exact `type=3` bStocks contract matches and 410 unmatched entries; all coverage decisions in that crosswalk were left `not_asserted`.
- Issue #347 also cites a prior 125/125 match against the then-current ADGM bStocks register. That current-register crosswalk is not the same universe or snapshot as the 542 historical rows.

These figures cannot be added, subtracted or treated as a reconciliation of the 542-member set. In particular, the 410 unmatched current crosswalk entries are **not** thereby proved to be ordinary crypto, and are not proved to have no corporate actions. The 122-ticker archive lower bound for bStocks in the separate 543-row census is also not a complete product registry. Do not classify by suffix.

## Ordinary crypto Spot: source boundary and decision

Binance's [delisting information FAQ](https://www.binance.com/en/support/faq/detail/2068a768949b4ccab0cd7ac962465ddd) says token delistings and Spot/Margin pair removals are announced, and token swaps, rebranding and redenomination announcements are published. This is useful positive-event discovery. The FAQ does not claim that its announcement surfaces are a complete machine-enumerable event history for every asset over every historical interval.

The public Spot `/api/v3/exchangeInfo` endpoint describes current exchange/symbol status and trading rules; it is not a historical corporate-action ledger. The account-level `/sapi/v1/equity/corp-action/history` and `/sapi/v1/bstocks/corp-action/history` endpoints are USER_DATA/account-history surfaces, not a public exchange-wide no-event service; no account data was requested or accessed. Smooth OHLC, a current symbol listing, an empty event array or a zero-result announcement search cannot certify that a complete no-event interval existed.

**Disposition for ordinary crypto:** it is the recommended product class for the first Q_t early-surge model, but no exact member of the 542-row historical set is admitted by this source review. No per-instrument source package demonstrating complete relevant event history for the full pinned interval has been supplied or found in the reviewed public source set. Therefore the eligible exact-symbol set remains empty, not because zero actions are known, but because complete negative coverage is not demonstrated.

**Interval decision:** the full 26 May–21 December 2026 interval is not defensible for a `complete=true` claim on any ordinary-crypto symbol from the sources reviewed. No shorter sub-interval is promoted either: narrowing dates does not repair the lack of an exhaustive exact-instrument source. The three bStocks split boundaries and GOOGLB dividend are positive event facts for an excluded product class, not grounds to mark the remaining crypto universe clean.

## Proposed inclusion/exclusion contract

| Instrument state | Proposed treatment in first ordinary-crypto cohort | Reason / evidence required |
|---|---|---|
| Exact bStocks identity proven by Binance product tag/type and corresponding issuer/ADGM evidence | **EXCLUDE** | Different security/certificate economics, issuer actions, price formation and trading regime. Use product identity, never suffix. A later bStocks-specific model needs a separate approved cohort and its own action-source design. |
| Exact ordinary-crypto Spot identity proven, but only current exchange metadata or positive-event search exists | **EXCLUDE / INCOMPLETE** | These sources do not prove no-event coverage over the full feature and outcome windows. |
| Historical member whose product identity is unmatched or ambiguous | **EXCLUDE / UNKNOWN** | Unmatched is not synonymous with ordinary crypto or no-event. |
| Exact ordinary-crypto identity plus primary source evidence covering the complete relevant action history for the entire interval, with all known boundaries mapped to Spot price-basis times | **CANDIDATE FOR REVIEW ONLY** | No such exact row is substantiated by this proposal. Any eventual coverage record must be interval-specific, fresh, auditable and separately reviewed. |

A future source review may turn individual candidates into eligible windows; this proposal does not forbid that. It does not authorise a full catalogue, manifest or owner-data edit. Until a separate research-lead decision, leave all unresolved coverage absent or `complete=false`.

## Evidence needed to reopen inclusion

1. Reconcile each historical universe member to an exact Binance Spot base/quote instrument and product class using timestamped authoritative identity evidence. Record listing/delisting intervals and any symbol/contract migrations.
2. For ordinary crypto, establish a per-asset primary-source event history that is complete for the proposed interval (including token migration, swap, redenomination, rebrand, chain migration and exchange price-basis changes). Binance announcement results alone remain positive-event evidence, not proof of absence.
3. Link each verified action to the exact Spot pair and observed/official price-basis boundary. Keep issuer/external-chain effective times, announcement time, exchange suspension, and first resumed candle separate.
4. Demonstrate source coverage start/end and historical exhaustiveness. Only then may a separately reviewed interval-specific coverage record be considered; empty results and smooth candles are insufficient.
5. Keep bStocks in a separate product-specific analysis, requiring the relevant prospectus, ISIN, exact Binance pair, contract deployment/upgrade/migration history, full applicable event channels, issuer/ADGM disclosures, and exchange suspension/resumption evidence.

## Research-lead decision requested

1. Confirm the proposed exclusion of bStocks/tokenised securities from the first ordinary-crypto Spot early-surge cohort.
2. Confirm that the current exact historical eligible set remains empty until per-instrument ordinary-crypto event-history completeness is evidenced; do not lower the `complete=true` standard.
3. Confirm that issue #344's design should use this product boundary and explicit unresolved exclusions. No implementation, training, replay, owner-data or evaluation is requested.

## Safety and limitations

- Research/documentation only. No production source, labels, features, model artifacts, inference or decision logic is changed.
- No owner-local manifest, archive, database, WAL/SHM, catalogue, settings, registry, paper ledger or account history was accessed or changed.
- No quote capture, runtime inspection, training, backfill, replay, out-of-sample evaluation, promotion, private endpoint, testnet or live order was used.
- Keep `APP_MODEL_TRAINING_ENABLED=false`, `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, and private credentials blank.
- The owner-supplied on-chain scan and 5m kline results in the existing repository records are cited as recorded evidence, not claimed as independently reproduced in this review.

## Source register

1. Binance [bStocks FAQ](https://www.binance.com/en/support/faq/detail/f0c03cd6509a4085b4cce1636f16be38) (published 11 June 2026; updated 1 December 2026).
2. Binance [24 December 2026 cash-dividend distribution notice](https://www.binance.com/en/support/announcement/detail/ef952ccde722471196cea042e987c0e3).
3. Binance [delisting / Spot pair removal / token swap FAQ](https://www.binance.com/en/support/faq/detail/2068a768949b4ccab0cd7ac962465ddd).
4. ADGM [Official List of Securities](https://www.adgm.com/financial-services-regulatory-authority/listing-authority/official-list-of-securities) and [16 December 2026 BTech admission notice](https://www.adgm.com/globalassets/market-disclosure/content/anouncement/admission-of-securities-to-the-official-list--btech-holdings-limited_12_15_2026_15-34-14.pdf).
5. BTech Services [Alphabet bStocks dividend disclosure](https://www.adgm.com/globalassets/market-disclosure/content/disclosure/disclosure-on-corporate-action-affecting-alphabet-bstocks_12_14_2026_13-13-28.pdf).
6. Binance [SNDKB split notice](https://www.binance.com/en/support/announcement/detail/ec32e6657ae341b3b57f1b154c330c6d), [SNXXB reverse-split notice](https://www.binance.com/en/support/announcement/detail/132fa53e22364ae894398952b56e779e), and [CYPHB reverse-split notice](https://www.binance.com/en/support/announcement/detail/c1772bbe1c894676848286c854ce89f8).
7. Existing repository source record: `docs/CORPORATE_ACTION_CATALOGUE.md`; detailed owner-supplied split timeline: `docs/research/2026-12-22_bstocks_split_onchain_timeline.md`.
