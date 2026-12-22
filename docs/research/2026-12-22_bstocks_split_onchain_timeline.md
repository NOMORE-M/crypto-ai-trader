# bStocks split on-chain timeline audit — 22 December 2026

## Disposition

This is a read-only evidence reconciliation for the three issuer-disclosed Binance bStocks splits. It corrects an earlier conflation: the issuer-reported adjustment time is **not** the on-chain UI multiplier activation time. The multiplier state changes at Binance's 01:00 UTC eligibility snapshot for all three contracts. Binance separately states that Spot trading resumes at 14:30 UTC at the split-adjusted price.

The first post-resumption 5-minute Binance Spot candles have now been retrieved for all three reviewed symbols. Each first returned candle opens at 14:30:00 UTC, matching the announced Spot reopening. Those observed candle open times establish the Spot price-basis `effective_at` boundaries for these three reviewed events; they remain separate from the 01:00 UTC multiplier activation and the later issuer adjustment times.

## Verified on-chain scan

Network: BNB Smart Chain mainnet, chain ID 56.

The owner scanned the three exact contract addresses from each contract's deployment block through block 140,814,149. The scan covered 768 contiguous block ranges; the range-coverage check and canonical boundary check passed. It queried both the three- and four-argument multiplier-update signatures, cancellation, BEP-677 overwrite and legacy multiplier-update signatures. The returned six logs decoded successfully (two per contract), with zero duplicates and zero malformed logs. All six returned logs were the three-argument UIMultiplierUpdated(uint256,uint256,uint256) variant: one deployment initialisation from 0 to 1 and one later split update per contract.

| Symbol | Contract | Deployment block | Split-update block | Split transaction | Multiplier state transition |
|---|---|---:|---:|---|---|
| SNDKB/USDT | 0x3ee4df61bd4f867e349beae8bfe07bc31b4850fb | 102,441,263 | 134,438,783 | 0xec24894fcc249a7d77dc1f6d51557a722bb92288dce717a1f1d1d5cd56f823ef | 1 → 8 |
| SNXXB/USDT | 0x9e82e3da8f1115b73d24bb24113ab836ffdab6b6 | 109,896,881 | 137,974,006 | 0xb11e9d708845c3e474f4e4297917fc5d537290420c4a65877fb4473ec0fb215b | 1 → 0.125 |
| CYPHB/USDT | 0x0393c28065c54e48b45bdb05eff5c401cf891da1 | 120,664,583 | 138,372,237 | 0x0a53315f7b696a4c5bc03ca837f969b31ff989fa44269963b4a509014228cbec | 1 → 0.1 |

The split-update log's third data word equals the corresponding 01:00 UTC eligibility snapshot epoch. A separate historical-state check then binary-searched block timestamps and called the contract at the block immediately before and the first block at/after each target. The preceding block was exactly one second earlier and returned multiplier 1; the boundary block was timestamped exactly at the target and returned the post-split multiplier:

| Symbol | 01:00 UTC state boundary | Before → at boundary | Issuer adjustment time | State immediately before → at issuer time |
|---|---:|---:|---|---|
| SNDKB | block 134,603,491 | 1 → 8 | 20 Nov 2026 02:59 UTC | 8 → 8 |
| SNXXB | block 138,055,024 | 1 → 0.125 | 8 Dec 2026 09:23 UTC | 0.125 → 0.125 |
| CYPHB | block 138,630,650 | 1 → 0.1 | 11 Dec 2026 04:29 UTC | 0.1 → 0.1 |

The boundary block timestamps were exact (not merely the first block several seconds after the target). At the issuer-reported times there was no second multiplier change: the contract was already at the post-split value.

The state-check script completed with 134 RPC calls and exit status 0. No transaction was submitted, and no catalogue, manifest, application database, market database, setting, model or training state was changed.

## Separate the timelines

| Symbol | Binance Spot suspended | bStocks eligibility snapshot / verified multiplier activation | Issuer-reported adjustment | Binance Spot resumed at split-adjusted price |
|---|---|---|---|---|
| SNDKB | 20 Nov 2026 00:30 UTC | 20 Nov 2026 01:00 UTC | 20 Nov 2026 02:59 UTC | 20 Nov 2026 14:30 UTC |
| SNXXB | 8 Dec 2026 00:00 UTC | 8 Dec 2026 01:00 UTC | 8 Dec 2026 09:23 UTC | 8 Dec 2026 14:30 UTC |
| CYPHB | 11 Dec 2026 00:00 UTC | 11 Dec 2026 01:00 UTC | 11 Dec 2026 04:29 UTC | 11 Dec 2026 14:30 UTC |

Primary notices: [SNDKB](https://www.binance.com/en/support/announcement/detail/ec32e6657ae341b3b57f1b154c330c6d), [SNXXB](https://www.binance.com/en/support/announcement/detail/132fa53e22364ae894398952b56e779e), [CYPHB](https://www.binance.com/en/support/announcement/detail/c1772bbe1c894676848286c854ce89f8). Issuer disclosures are linked in [CORPORATE_ACTION_CATALOGUE.md](../CORPORATE_ACTION_CATALOGUE.md).

The events confirm the bStocks multiplier state, not the exchange's Spot candle construction. Binance's announcements explicitly describe the 14:30 reopening as occurring at the split-adjusted price. The 01:00 snapshot is an account-eligibility time; the on-chain multiplier is a holder-balance/UI mechanism; the issuer time is its separate disclosed adjustment time. None should be silently relabelled as the Spot candle boundary.

## Observed Spot candle boundary — public klines, read-only (23 December 2026)

The owner ran the six unauthenticated public GET requests from the VMware repository environment against Binance's public market-data endpoint, `https://data-api.binance.vision/api/v3/klines`, using `interval=5m`. The query windows covered the final bars before suspension and the first bars after the announced reopening. Each suspension window returned three candles; each reopening window returned seven candles.

| Symbol | Last pre-suspension candle open (UTC) | Last pre-suspension close | First post-resumption candle open / Spot `effective_at` (UTC) | First resumed candle OHLC (O / H / L / C) | Trades |
|---|---|---:|---|---|---:|
| SNDKB | 2026-11-20T00:25:00Z | 747.36 | **2026-11-20T14:30:00Z** | 88.00 / 90.80 / 86.70 / 86.96 | 299 |
| SNXXB | 2026-12-07T23:55:00Z | 2.02 | **2026-12-08T14:30:00Z** | 16.80 / 17.37 / 16.56 / 16.94 | 645 |
| CYPHB | 2026-12-10T23:55:00Z | 1.18 | **2026-12-11T14:30:00Z** | 11.80 / 11.80 / 10.90 / 11.10 | 265 |

The first returned post-resumption 5m candle opens at exactly 14:30:00 UTC for all three pairs. Use those observed open times—not the issuer adjustment times or the 01:00 UTC eligibility/multiplier times—as the Spot candle price-basis boundaries for these reviewed events.

A previous-close × price-factor comparison is a sanity check only, not an equality requirement:

| Symbol | Previous close × pre-to-post price factor | First resumed candle open | Difference from simple adjusted close |
|---|---:|---:|---:|
| SNDKB | 747.36 × 0.125 = 93.42 | 88.00 | −5.80% |
| SNXXB | 2.02 × 8 = 16.16 | 16.80 | +3.96% |
| CYPHB | 1.18 × 10 = 11.80 | 11.80 | 0.00% |

The SNDKB and SNXXB first opens are not identical to the simple adjusted previous close; CYPHB is. The prior candle close and first reopening trade are not a controlled test of the mechanical split factor. These observations establish the candle timestamp and provide a price-basis sanity check, but they do not isolate the split adjustment from reopening price discovery or prove that every corporate-action treatment is represented by the on-chain multiplier.

The check was read-only and used six public requests. The returned candles are owner-supplied terminal output; no owner-local catalogue, manifest, database, settings, model, training state or trading state was changed. No application behaviour tests or training were run.

## Evidence files and limits

Owner-generated log-scan summary:

- /mnt/archive/crypto-ai-trader/owner_review/bsc_erc8056_deployment_log_summary_20261222T103351Z.json
- SHA-256: 2fce9028c3a5e8e57a632e9a0d107d766e9b553d4d9f8ff454ab6dd47ea3101c

Owner-generated append-only scan journal:

- /mnt/archive/crypto-ai-trader/owner_review/bsc_erc8056_deployment_log_scan_20261222.jsonl
- SHA-256: a68923a2f4d65743437c9a017e5d214c2d2da5c585ca2819b73d5396373f2567

The current crosswalk manifest SHA-256 is 7e8b185f1c217b34fdb98f53023d349808b50c0a32f94bc35b1f59ec64b9c86b; it covers 538 current Spot USDT instruments, of which 128 have a current exact type-3 bStocks contract mapping and 410 remain unmatched by that crosswalk. All 128 mapped records carry chain IDs and contract addresses. The manifest left every coverage decision as not_asserted; complete coverage was not asserted.

The log scan is bounded to these three exact contract addresses, from their known deployment blocks through the pinned scan end. It does not prove that contract migrations or prior addresses never existed, that all non-multiplier corporate-action paths were absent, or that the multiplier event is an exhaustive treatment for every possible bStocks action. Binance's bStocks FAQ documents other action mechanisms. This is positive-event evidence for three contracts, not complete no-event coverage for these symbols or any wider universe.

## Operating decision

- Keep the three split records as verified positive events, with issuer adjustment time, multiplier activation time, eligibility snapshot, suspension and resumption kept in separate provenance fields in the research record.
- For these three reviewed events, use the observed first post-resumption 5m candle open as the Spot price-basis `effective_at`: 2026-11-20T14:30:00Z (SNDKB), 2026-12-08T14:30:00Z (SNXXB) and 2026-12-11T14:30:00Z (CYPHB).
- Do not populate or mutate the owner-local catalogue from this remote documentation task; do not set complete=true.
- Keep APP_MODEL_TRAINING_ENABLED=false, TRADING_MODE=paper, and LIVE_TRADING_ENABLED=false. No training, backfill, promotion, owner DB write or live order is authorised by this audit.


## Official-source cross-check and evidence provenance (read 23 December 2026)

The owner-supplied RPC scan summary/journal and the six owner-supplied public kline responses are the primary evidence for the exact block/transaction and OHLC observations in this note. Worker 2 did not independently replay the RPC scan or re-fetch the historical kline responses in this review. The following current official sources were checked to interpret the owner evidence and define its limits:

| Official source | What it confirms | What it does not confirm |
|---|---|---|
| [Binance SNDKB 8-for-1 notice](https://www.binance.com/en-AU/support/announcement/detail/ec32e6657ae341b3b57f1b154c330c6d) | 20 Nov 2026 suspension, 01:00 UTC bStocks eligibility snapshot and 14:30 UTC split-adjusted Spot resumption. | The exact on-chain transaction or historical Spot kline payload. |
| [Binance SNXXB 1-for-8 reverse-split notice](https://www.binance.com/en/support/announcement/detail/132fa53e22364ae894398952b56e779e) | 8 Dec 2026 suspension, 01:00 UTC eligibility snapshot and 14:30 UTC split-adjusted Spot resumption. | The exact multiplier-state call or historical kline payload. |
| [Binance CYPHB 1-for-10 reverse-split notice](https://www.binance.com/en/support/announcement/detail/c1772bbe1c894676848286c854ce89f8) | 11 Dec 2026 suspension, 01:00 UTC eligibility snapshot and 14:30 UTC split-adjusted Spot resumption. | The exact multiplier-state call or historical kline payload. |
| [Binance bStocks FAQ](https://www.binance.com/en/support/faq/detail/f0c03cd6509a4085b4cce1636f16be38) | Corporate actions include dividends, splits, reverse splits, mergers, tender offers, rights, warrants, spin-offs, delistings, ETF distributions, liquidations and similar events. Issuers may use multiplier adjustments, reinvestment, sale of property, cash-in-lieu, adjustment, suspension or another permitted method. | That every event is represented by a UIMultiplierUpdated log, or that these three addresses span all bStocks events. |
| [Binance Spot REST API — Kline/Candlestick Data](https://developers.binance.com/en/docs/products/spot/rest-api#klinecandlestick-data) and [general REST API information](https://developers.binance.com/en/docs/products/spot/rest-api) | Spot klines are identified by open time; public market-data requests use the data-api.binance.vision base endpoint. | Independent reproduction of the owner-supplied historical responses in this review. |

The 14:30 values used for effective_at are the reported 5-minute kline open_time values. They identify the start boundary of the first returned post-resumption candle, not a separately measured first trade timestamp. Binance notices confirm the 14:30 Spot reopening at a split-adjusted price; they do not by themselves prove the kline response or that the first trade happened at that exact instant.

The FAQ's broader action list is an additional reason to keep this scan narrowly scoped. A complete source-coverage assertion would need instrument identity and address migration history, applicable action types, issuer/contract mechanisms, source completeness, and a verified time interval for each exact instrument. No such broad assertion is made here.
