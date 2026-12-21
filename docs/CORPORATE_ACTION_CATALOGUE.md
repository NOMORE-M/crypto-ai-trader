# Point-in-time corporate-action catalogue

## Why the catalogue is a gate

Raw OHLC prices are not comparable across a split boundary unless the complete history is adjusted onto one basis. This implementation deliberately does not adjust or rewrite candles. It excludes any feature or outcome window that crosses a verified corporate-action boundary.

The catalogue must distinguish two very different states:

- **Complete, verified coverage with no event records:** the source was checked for the exact instrument and entire interval, and it reported no applicable actions. A window may be eligible.
- **No coverage, incomplete coverage, stale coverage or an invalid record:** the absence of an event is not evidence that no action occurred. The window is rejected.

This prevents an empty events array from being mistaken for a clean history.

## Runtime configuration

The runtime loads the JSON file from:

    APP_CORPORATE_ACTION_CATALOGUE_PATH

The default is:

    data/corporate_action_catalogue.json

The path is resolved relative to the process working directory. The supplied example at docs/corporate_action_catalogue.example.json is intentionally empty and has no coverage; copying it does not make historical windows eligible.

When the file does not exist, the runtime creates an unconfigured in-memory catalogue. Training feature windows and outcome windows then fail closed with coverage_missing. A malformed file or invalid record stops catalogue loading with a typed CorporateActionCatalogueError; it must be corrected rather than bypassed.

## JSON structure

The root object has:

- schema_version: currently integer 1 (a boolean is not accepted as an integer).
- version: operator-assigned catalogue revision. Change it whenever event facts or coverage assertions change.
- generated_at: UTC time at which this exact catalogue revision was assembled and verified.
- events: zero or more verified action records.
- coverage: explicit complete or incomplete source-coverage assertions, keyed to the full instrument identity.

Each event requires:

| Field | Meaning |
|---|---|
| event_id | Stable unique ID from the official notice or the curation system. |
| exchange_id | Exchange key, e.g. binance. |
| market_type | Instrument market scope, not inferred from symbol text. |
| product_type | Product class, e.g. spot or a derivatives product. |
| symbol | Exact exchange-native symbol, normalized to uppercase. |
| action_type | Stable action identifier such as stock_split, redenomination or token_swap. |
| effective_at | UTC instant when the post-action instrument/price basis takes effect. Prefer an issuer-reported `Adjustment Date & Time` or a verified multiplier `effectiveAtTimestamp` when it identifies the applied adjustment. If no exact adjustment instant is available, use the confirmed post-action Spot reopening as the conservative observable boundary. Never use an eligibility snapshot, announcement time or schedule-set time. |
| announced_at | Optional UTC notice time. This is not the effective boundary. |
| retrieved_at | UTC time the source notice was retrieved. |
| verified_at | UTC time a human or trusted ingestion process verified the event data. |
| source_url | HTTPS official source URL. Binance records must use a Binance-owned binance.com or binance.info host. |
| price_adjustment_factor | Required positive decimal for stock_split and reverse_split events; optional provenance for other action types. It is not used to adjust candles. Define it as the multiplier that puts pre-action prices onto the post-action price basis: an 8-for-1 forward split is 0.125, while a 1-for-10 reverse split is 10. |

Each coverage record requires:

| Field | Meaning |
|---|---|
| exchange_id, market_type, product_type, symbol | Exact instrument identity. Symbol alone is never sufficient. |
| coverage_start, coverage_end | UTC interval the source has been checked for this exact identity. It must fully contain the window being assessed. |
| complete | Boolean. true only when the official source review is complete for the entire stated interval; otherwise false. |
| retrieved_at, verified_at | UTC source retrieval and verification times. |
| valid_until | UTC freshness expiry. The coverage assertion is stale at or after this instant. |
| source_url | HTTPS official source describing the source dataset or review basis. Binance records must use a Binance-owned domain. |

A coverage assertion is a material data-quality claim. Do not set complete=true merely because one announcement page was checked or because no event was found by searching the candle series. It means the relevant official event history has been reviewed for the whole instrument/time interval.

## Boundary semantics

All instants are timezone-aware and normalized to UTC. A window crosses an event when:

    window_start < effective_at <= window_end

Feature lookbacks are checked from the first included candle's open_time through the last included candle's close_time. Forward outcomes are checked from the feature timestamp through the final outcome candle's close_time.

The verified adjustment boundary is used even when its announcement or retrieval occurred later. When an issuer disclosure states the actual multiplier `Adjustment Date & Time`, convert that timestamp to UTC and use it as `effective_at`; retain the exchange's first post-action trading resumption as separate operational evidence. If no exact adjustment instant is available, use the confirmed post-action Spot reopening as the conservative observable boundary. Never substitute an eligibility snapshot, announcement/publication time or multiplier schedule-set time. A later notice cannot be backdated to convert a split-straddling historical window into an eligible one. Windows before the effective boundary can remain eligible when their source coverage is complete. Post-action features become eligible only after the entire rolling lookback is post-action.

The same outcome guard is applied before terminal return, protective-path return, favourable/adverse excursions, surge labels and optional first-passage barrier labels are calculated. No label family receives an exemption. Live paper inference uses the same catalogue in MarketIntelligenceModule.analyse; an ineligible live lookback becomes an explicit NO_TRADE decision instead of a forecast.

## Current source limitation and operating policy

The catalogue is a manually curated, provenance-bearing source at this stage. Binance's account-level asset/corporate-action history endpoints are not a universe-wide public event feed and cannot establish complete history for every traded symbol. Do not use an account's personal balance history as an exchange-wide source. There is no automatic no-events assumption or OHLC-jump inference.

The application validates Binance source hostnames, timestamp ordering, event IDs, exact instrument identity and coverage freshness. These checks validate record structure and provenance fields; they do not independently prove that a source page is complete or that an operator's event interpretation is correct. That verification is part of catalogue curation.

If a reliable complete source cannot be established for a symbol and interval, leave coverage absent or incomplete. The consequence is fewer training rows or no eligible candidate, not a relaxed gate. This is intentional. Do not start owner-data retraining until the actual catalogue has been reviewed and exact-head VMware validation has passed.

## Official-source audit — 20 December 2026

This section records what the current official sources can and cannot prove. It is a source-boundary assessment, not a completed catalogue and not an assertion that any Binance Spot instrument has complete no-event coverage.

### Binance Spot crypto assets: announcements are positive-event discovery, not a no-event ledger

Binance's official [delisting information FAQ](https://www.binance.com/en/support/faq/detail/2068a768949b4ccab0cd7ac962465ddd) directs users to the website/app Announcement → Delisting area. It says token delistings, spot/margin pair removals, token swaps, rebranding and redenomination are announced. This is a useful official source for a known event and its exchange-level context. It does not document a complete, machine-enumerable history of every action for every asset, nor does it claim that a search with no results certifies a no-event interval.

The documented [Binance Spot REST API](https://developers.binance.com/en/docs/products/spot/rest-api) exposes public market-data and exchange-information interfaces, including `/api/v3/exchangeInfo`; that endpoint describes the current exchange/symbol state and trading rules. It is not a historical corporate-action ledger. A current symbol list cannot reconstruct all past symbols, pair migrations, token swaps or periods with no applicable event.

The documented account-level `/sapi/v1/equity/corp-action/history` and `/sapi/v1/bstocks/corp-action/history` endpoints are USER_DATA/account-history surfaces, not public exchange-wide event history. An account's lack of a record is not evidence that no action occurred for a symbol or the wider market.

**Use these sources for:** recording a specific verified Binance-announced event, after establishing the exact affected base asset and Spot symbol, the event's actual market-effective boundary, and the relevant post-action/resumption boundary.

**Do not use them alone for:** `complete=true` no-event coverage for a symbol/interval, a whole quote-asset universe, or an instrument's history before it was listed. In particular, a zero-result announcement search, current `exchangeInfo`, candles without visible jumps, or one account's USER_DATA history is not proof of exhaustive no-event coverage.

### bStocks / ERC-8056: a useful narrow on-chain event source

Binance's [bStocks launch notice](https://www.binance.com/en/support/announcement/detail/2c0c92ed15ac42d1b14bb1eac00d22bb), published 11 June 2026 and updated 10 July 2026, describes bStocks as tokenised securities issued by BTech Holdings Limited and says dividends and splits are handled through an on-chain multiplier mechanism. Binance's [bStocks FAQ](https://www.binance.com/en/support/faq/detail/f0c03cd6509a4085b4cce1636f16be38) describes a wider corporate-action set (including dividends, stock/reverse splits, mergers, tender offers, rights, warrants, spin-offs, delistings, ETF distributions and liquidations). It also says advance notice is provided **where practicable** and is not guaranteed in every circumstance. The bStocks product is a selected set of tokenised US/Hong Kong securities, not the general crypto Spot universe.

The official [BNB Chain Scaled UI Amount (ERC-8056) documentation](https://docs.bnbchain.org/developer-kit/scaled-ui-amount/) specifies the four-argument event variant:

```solidity
event UIMultiplierUpdated(
    uint256 oldMultiplier,
    uint256 newMultiplier,
    uint256 setAtTimestamp,
    uint256 effectiveAtTimestamp
);
```

The documentation states that the event fires when a future multiplier is set, but view functions continue using the old multiplier until `block.timestamp >= effectiveAtTimestamp`. When a matching deployed-contract event is verified, `effectiveAtTimestamp` is the contract-level multiplier boundary; `setAtTimestamp` is the earlier scheduling time and must not be substituted. The issuer disclosures recorded below provide a separate public evidence path for three specific bStocks adjustments: they state the applied pre/post multiplier and an `Adjustment Date & Time`. Those issuer records do not establish that a particular on-chain event log was retrieved; a matching log remains an optional independent cross-check, not a fact already established by these PDFs.

The separate BNB Chain [BEP-677 draft](https://github.com/bnb-chain/BEPs/blob/master/BEPs/BEP-677.md) adopts the three-argument upstream EIP-8056 event and adds the BSC-specific `UIMultiplierChangeOverwritten(uint256,uint256,uint256,uint256)` schedule-overwrite event. The latter records the overwritten multiplier and its intended effective time, plus the replacement multiplier and its intended effective time. It is not itself an effective market boundary; a reviewer must trace the replacement schedule and its actual effective timestamp. ERC-8056 also includes the optional `UIMultiplierUpdateCancelled(uint256,uint256)` event. The current BNB Chain Scaled UI Amount guide documents a separate four-argument update variant, so the bounded owner probe deliberately filters both update signatures, cancellation and the BEP-677 overwrite signature. BEP-677 is labelled Draft; do not assume every deployed historical token implements its optional BSC extension. An absent overwrite log does not establish that no overwrite occurred.

This creates a promising **narrow, positive-event source** for a bStocks instrument only when all of the following are established:

1. The issuer's official contract/address mapping identifies the exact token contract and its corresponding Binance Spot symbol/product.
2. The contract demonstrably implements ERC-8056 (or is in an issuer-confirmed allowlist), and the event ABI/topic is verified against that contract.
3. Logs are collected over the complete relevant block range from contract deployment through the end of the claimed interval, with block numbers/hashes and a trustworthy chain data source retained. Review both update signatures, cancellation and (where the contract implements the draft BSC extension) schedule-overwrite events; a missing optional/draft event is not evidence of a negative event.
4. Every relevant corporate-action treatment for that token is known to be represented by this multiplier event. Binance's FAQ also describes other possible methods (such as sale of property, cash-in-lieu, adjustment or suspension); the multiplier log alone cannot prove those other channels did not apply.
5. The event is mapped to the exact instrument identity and its true effective UTC timestamp; contract deployment/upgrade history and any symbol or contract migrations are accounted for.

Even complete ERC-8056 log coverage proves only the multiplier-event channel for the identified contract and block range. It does **not** establish corporate-action completeness for ordinary Binance Spot crypto assets, or for a bStock's non-multiplier treatment unless the issuer confirms the multiplier is the exhaustive mechanism.

### Owner archive census and bStocks event leads — 20 December 2026

The owner ran the opt-in inventory against `/mnt/archive/crypto-ai-trader/data` with the 60,000-candle, 5m, USDT, 21-candle warm-up, 480-lookback and 24h-horizon parameters. The report returned **543 distinct Binance crypto Spot USDT markets**. All 543 received the broad `candidate_review_envelope` classification; none were counted as insufficient-history or too-short-for-maximum-horizon. The report's requested interval was 2026-05-25 14:17:48.355 UTC through 2026-12-19 22:17:48.355 UTC.

This classification only tests candle counts and overall time span. It does not test continuity, every individual feature/outcome window, current live-universe membership, instrument identity history or corporate-action coverage. It is not a training eligibility result and does not change the catalogue gate.

The inventory also contains a material bStocks subset. A cross-check of its exact symbols against Binance's published bStocks FAQ list and separate official listing notices positively identified **at least 122 distinct bStocks tickers** in the 543-market archive inventory. This is a reviewed lower bound, not a complete provider registry: Binance's Q4 2026 blog says 100 bStock tokens were available but its visible example/list section contains fewer names, while listing announcements add names over time. The FAQ says US bStocks typically add a `B` suffix and HK names can use the company name plus `B`; a trailing `B` alone is not a classifier. Ordinary symbols such as `ARB`, `BB`, `BNB`, `CKB`, `DGB`, `SHIB`, `TRB` and `YB` also end in B. Use the exact Binance product/type mapping, never a suffix heuristic.

A useful current **positive-identification** endpoint is documented in Binance's [Agentic Wallet skill](https://www.binance.com/en-PH/skills/detail/binance-web3/binance-agentic-wallet): `GET https://www.binance.com/bapi/defi/v1/public/wallet-direct/buw/wallet/market/token/rwa/stock/detail/list/ai?type=3` selects bStocks (`type=3`), as distinct from Ondo (`type=1`) and xStocks-style (`type=2`). Binance's companion tokenized-securities skill documents the same token-list response fields (`symbol`, `ticker`, `type`, `chainId`, `contractAddress` and `multiplier`) for the shared endpoint; the Agentic Wallet guide is the source that explicitly identifies `type=3` as bStocks. The owner-local read must validate the actual `type=3` response shape before consuming it. Use only returned records with `type == 3`, and match their exact token symbol against the archive Spot symbol. Treat this as a current public crosswalk, not a historical address/contract-migration ledger or proof that every past bStocks contract is represented. Preserve chain ID and address; do not infer them from ticker text.

#### Issuer-verified split adjustments overlapping the archive interval — 21 December 2026

Three positive split events now have individual BTech Services Limited disclosures in the ADGM public-disclosure register. Each report gives the split ratio, multiplier before and after adjustment, and issuer-reported `Adjustment Date & Time`. The times below are converted from GST (UTC+4) to UTC.

| Instrument | Underlying action | Multiplier before → after | Issuer adjustment time (GST → UTC) | Pre-action → post-action price factor | Binance Spot resumption (UTC) |
|---|---|---:|---|---:|---|
| `SNDKB/USDT` | 8-for-1 forward split | 1 → 8 | 20 Nov 2026 06:59 → **02:59 UTC** | 0.125 | 20 Nov 2026 14:30 |
| `SNXXB/USDT` | 1-for-8 reverse split | 1 → 0.125 | 8 Dec 2026 13:23 → **09:23 UTC** | 8 | 8 Dec 2026 14:30 |
| `CYPHB/USDT` | 1-for-10 reverse split | 1 → 0.1 | 11 Dec 2026 08:29 → **04:29 UTC** | 10 | 11 Dec 2026 14:30 |

Issuer reports: [SanDisk bStocks / SNDKB](https://www.adgm.com/globalassets/market-disclosure/content/disclosure/disclosure-on-corporate-action-affecting-sandisk-bstocks_11_23_2026_06-29-50.pdf) (published 23 November); [Tradr 2X Long SNDK ETF bStocks / SNXXB](https://www.adgm.com/globalassets/market-disclosure/content/disclosure/disclosure-on-corporate-action-affecting-tradr-2x-long-sndk-etf-bstocks_12_14_2026_13-15-23.pdf) and [Cypherpunk Technologies bStocks / CYPHB](https://www.adgm.com/globalassets/market-disclosure/content/disclosure/disclosure-on-corporate-action-affecting-cypherpunk-technologies-bstocks_12_14_2026_13-17-54.pdf) (both published 14 December). Matching Binance notices: [SNDKB forward split](https://www.binance.com/en/support/announcement/detail/ec32e6657ae341b3b57f1b154c330c6d), [SNXXB reverse split](https://www.binance.com/en/support/announcement/detail/132fa53e22364ae894398952b56e779e), and [CYPHB reverse split](https://www.binance.com/en/support/announcement/detail/c1772bbe1c894676848286c854ce89f8).

The issuer identifies BTech Services Limited as reporting entity on behalf of BTech Holdings Limited. The SNDKB disclosure was published on 23 November 2026; the SNXXB and CYPHB disclosures were published on 14 December. The owner downloaded and extracted the SNDKB PDF; its local SHA-256 is `79989c3f68a8c6e0eba87eb628e0b170f9d14479c4ed5b66573e7408eb79f53f`.

The issuer's `Adjustment Date & Time` is the verified multiplier-adjustment timestamp. It is distinct from Binance's 01:00 UTC eligibility snapshot and 14:30 UTC Spot resumption. For these three records, use the issuer timestamp as the event's `effective_at`; retain the 14:30 resumption as market-operation evidence and the first resumed-candle boundary. Do not claim that an on-chain `UIMultiplierUpdated` transaction/log was retrieved: no such log or transaction hash was obtained in this review.

The catalogue's `price_adjustment_factor` maps pre-action OHLC prices onto the post-action price basis. It is not the bStocks multiplier itself and it is not applied by rewriting stored candles. Thus SNDKB's multiplier increases from 1 to 8 while the pre-to-post price factor is 0.125; SNXXB's multiplier changes from 1 to 0.125 while the price factor is 8; CYPHB's multiplier changes from 1 to 0.1 while the price factor is 10.

The runtime `CorporateActionEvent` currently accepts one `source_url`, and its Binance-instrument validator requires that URL to use a Binance-owned host. When these events are later curated into the owner-local JSON catalogue, retain the matching Binance notice in `source_url`; preserve the ADGM/BTech issuer PDF as linked supporting evidence in the accompanying source-review record. The current event schema does not persist multiple supporting URLs as machine-readable event fields.

**Coverage decision:** these are three verified positive events for exact Binance Spot symbol identities. They do not prove complete no-event history for these symbols, the 128 current bStocks crosswalk matches or the 543-market historical archive. Do not set `complete=true` from these event reports. Keep every unreviewed instrument/interval absent or incomplete; the owner-local production catalogue is not changed by this documentation update, and training remains disabled until source coverage is reviewed for the intended universe and interval.

#### Dividend-reinvestment notice leads

The review also found official dividend-reinvestment notices affecting at least **29 distinct bStocks symbols** in the requested interval. Examples include:
- `AMATB` and `MSFTB`, announced 17 August 2026, with 20 August record-date snapshots ([Binance notice](https://www.binance.com/en/support/announcement/detail/122b4caa33224565a302cb1d1de544a7)).
- `QCOMB`, `PYPLB` and `GOOGLB`, announced 31 August, with 3–4 September snapshots ([Binance notice](https://www.binance.com/en/support/announcement/detail/1bf42a37f8dd4642a73e6cef78440eec)).
- `AVGOB`, `QQQB`, `METAB` and `STXB`, announced 18 September ([Binance notice](https://www.binance.com/en/support/announcement/detail/7df43402f0094e79b293bd7fbb574474)).
- `SKHYB`, `GSB` and `ZMB`, announced 27 November ([Binance notice](https://www.binance.com/en/support/announcement/detail/b3fb3864ae1743ce8a2c4eb3417e09f4)).
- `GOOGLB`, `BMNRB`, `HPEB` and `TSMB`, announced 4 December ([Binance notice](https://www.binance.com/en/support/announcement/detail/a565007f5e9d42c28c4fd79608282b5a)).
- A further 11 December notice covers 12 ETF and equity bStocks: `METAB`, `EWYB`, `EWZB`, `EWZSB`, `EWTB`, `EWJB`, `IWMB`, `SOXXB`, `IGVB`, `ARTYB`, `CRMB` and `SPYB` ([Binance notice](https://www.binance.com/en/support/announcement/detail/6aa342d0fc094247b161cb8624824485)).

These are positive notices and record-date evidence, not no-event coverage. Binance's FAQ says the multiplier update happens shortly after the record date; it does not define the precise update instant. A dividend record date, snapshot block or eligibility time must therefore **not** be copied into `effective_at`. Locate the matching token contract and retrieve its actual multiplier update event; if no verifiable log or exhaustive issuer processing evidence is available, retain the action as unresolved and leave relevant coverage absent/incomplete.

A later notice published on 2026-12-18 covers `QQQB`, `SMHB`, `AVGOB`, `VSTB`, `STXB`, `SQQQB` and `TQQQB`, with record snapshots on 21–23 December ([Binance notice](https://www.binance.com/en/support/announcement/detail/496e3e0bfa5f4ea6b88ab4c739ca801b)). Those dates fall after this archive report's 2026-12-19 22:17 UTC cutoff, but will matter to subsequent rolling history windows.

**Decision:** create no catalogue events or coverage assertions from this census alone. The next safe research task is to obtain the current official `type=3` token-to-contract crosswalk, compare it with the 543 archive symbols, and then review mapped BNB Chain contract deployments and event logs. Ordinary crypto Spot assets still require their own event-source review; no suffix or bStocks API result proves their no-event history.

## Read-only archive-backed training-window inventory

The SQLite maintenance CLI has an opt-in read-only report to identify the broad historical intervals that may need corporate-action source review. From the repository root, use the **effective market-data path**, not the project-local `data/` directory when the application is configured to use the archive:

```bash
python -m crypto_trader.sqlite_maintenance coverage \
  --data-dir /mnt/archive/crypto-ai-trader/data \
  --timeframe 5m \
  --include-training-window-scope \
  --training-history-candle-limit 60000 \
  --training-quote-asset USDT \
  --training-minimum-feature-history 21 \
  --training-maximum-feature-lookback 480 \
  --training-maximum-horizon 24h
```

The command opens `market_data.sqlite3` with SQLite `mode=ro` and `PRAGMA query_only=ON`. It does not write a report file, touch WAL/SHM state, change the catalogue, or invoke the training/model registry. The scope query uses the same rolling history calculation as scheduled training: `as_of - timeframe_duration * history_candle_limit`, then counts stored candles whose close time is no later than the report's initial UTC timestamp.

For each archived Binance crypto Spot 5m candle series whose symbol ends in `/USDT`, the report includes the completed-candle count in that rolling history, first completed candle open, last completed candle close, and a conservative source-review envelope. A market is marked as a candidate envelope only if it has at least the configured minimum feature-history count and its overall stored span could contain that warm-up plus the configured maximum forward outcome horizon. This is a time-span filter, not a candle-continuity or data-quality validation.

The envelope from first completed candle open through last completed candle close is a **superset** of possible feature-lookback and fully contained outcome windows for that archive history. It is not a list of exact sampled windows. It also is not the exact live-discovered/rotating training batch: archive rows can include markets that are no longer active, and a current discovered instrument with no archived candle rows will not appear. The training pipeline separately validates candle continuity, feature-window quality and outcome completeness, and may reject many candidate windows inside the envelope.

The command defaults mirror current code defaults for `APP_MODEL_TRAINING_HISTORY_CANDLE_LIMIT=60000`, `APP_MODEL_TRAINING_MINIMUM_HISTORY=21`, `APP_MODEL_TRAINING_MAXIMUM_LOOKBACK=480`, the current USDT-only market scope and the longest 24h horizon. Pass the effective configured values explicitly if local runtime overrides differ; run one report per configured quote asset. The report does not read local `.env` or dashboard settings, and the operator must ensure the parameters match the intended training configuration.

**This report only scopes source research.** It does not establish that an official source is exhaustive, mark coverage complete, create event records, or make any window eligible. Use the output to prepare a separate owner-local evidence manifest and review each exact identity/interval against authoritative sources. Keep all catalogue records absent or incomplete until that review supports them.

### Coverage assertion evidence standard

A coverage record is a positive claim that the authoritative source set was reviewed exhaustively for the exact identity and interval. Before setting `complete=true`, retain an owner-local review manifest (separate from the catalogue until the schema supports richer evidence) containing at least:

- Full `exchange_id | market_type | product_type | symbol` identity and the historical symbol/contract mapping.
- Exact UTC review start/end interval and why those bounds contain every feature-lookback and forward-outcome window to be admitted.
- Every official source and source category checked; exact query/filters, date bounds, pages/cursors and counts where the source is enumerable.
- For on-chain sources: chain/network, contract address, deployment block, reviewed block range, block hashes, event signature/parser version and log counts.
- Retrieved/verified timestamps, reviewer, unresolved ambiguities and the reason the source is believed exhaustive for that action type.
- Independent second review for any source or interval that will authorise training windows.

The catalogue's current `source_url`, `retrieved_at` and `verified_at` fields preserve basic provenance, but they do not themselves prove search pagination, a source's historical completeness, or the absence of a second action channel. Do not place credentials, account history or private owner data in a repository file or evidence manifest.

### Decision from this audit

No supported public Binance source found in this audit provides an exhaustive universe-wide historical no-event ledger. The earlier 542-instrument figure is the runtime-discovered universe from the preceding health snapshot; the later archive-backed census counts 543 historical 5m USDT Spot symbol rows. Neither figure changes the source-completeness requirement. The bStocks/ERC-8056 path is a specific source for mapped compliant token contracts, not a general solution. Continue to record confirmed events where evidence is strong; leave every unverified instrument/interval absent or `complete=false`. The current catalogue gate must remain closed until the exact intended training universe and interval have evidence sufficient to support each coverage assertion.

## Diagnostics and model compatibility

Training summaries and registered candidate metrics include:

- catalogue schema/version, semantic fingerprint and source provenance;
- counts of events and coverage records;
- exclusions by stage, full instrument identity, horizon and reason;
- distinct reasons for confirmed action boundaries, missing/incomplete/stale coverage, ordinary missing candle intervals and incomplete trailing horizons.

Malformed event/coverage records fail catalogue loading with invalid_event_record or invalid_coverage_record; they are not silently dropped.

Historical policy snapshot: when this catalogue section was first written, the label policy was v5 and the market feature-definition policy was v10. The catalogue revision is included in feature/outcome fingerprints. **Current-main status (22 December 2026):** the label policy remains v5, while market-feature definition is now v13 after merged PR #275; v1–v12 market-feature artifacts remain audit-readable but are ineligible for current routing/promotion. The chronological purging, unseen-instrument holdouts, calibration, after-cost evaluation and promotion gates remain unchanged. This compatibility update does not establish complete owner-local catalogue coverage.

## Safety and data handling

- No historical candle is adjusted, rewritten, imported or deleted.
- No SQLite database is modified by catalogue loading or window assessment.
- No orders are created by this feature; paper-only and live-trading locks remain unchanged.
- Keep the actual owner catalogue in the configured local data path unless it has been separately reviewed for public repository inclusion. Never put credentials, account history or private owner data into this file.
