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
| effective_at | UTC market boundary when the post-action instrument/price basis becomes effective. For a trading suspension and resumption, use the confirmed post-action resumption boundary. |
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

The effective market boundary is used even when its announcement or retrieval occurred later. A later notice cannot be backdated to convert a split-straddling historical window into an eligible one. Windows before the effective boundary can remain eligible when their source coverage is complete. Post-action features become eligible only after the entire rolling lookback is post-action.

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

The official [BNB Chain Scaled UI Amount (ERC-8056) documentation](https://docs.bnbchain.org/developer-kit/scaled-ui-amount/) specifies the event:

```solidity
event UIMultiplierUpdated(
    uint256 oldMultiplier,
    uint256 newMultiplier,
    uint256 setAtTimestamp,
    uint256 effectiveAtTimestamp
);
```

The documentation states that the event fires when a future multiplier is set, but view functions continue using the old multiplier until `block.timestamp >= effectiveAtTimestamp`. For a confirmed multiplier-change event, `effectiveAtTimestamp` is therefore the event boundary; `setAtTimestamp` is the earlier scheduling time and must not be substituted.

This creates a promising **narrow, positive-event source** for a bStocks instrument only when all of the following are established:

1. The issuer's official contract/address mapping identifies the exact token contract and its corresponding Binance Spot symbol/product.
2. The contract demonstrably implements ERC-8056 (or is in an issuer-confirmed allowlist), and the event ABI/topic is verified against that contract.
3. Logs are collected over the complete relevant block range from contract deployment through the end of the claimed interval, with block numbers/hashes and a trustworthy chain data source retained.
4. Every relevant corporate-action treatment for that token is known to be represented by this multiplier event. Binance's FAQ also describes other possible methods (such as sale of property, cash-in-lieu, adjustment or suspension); the multiplier log alone cannot prove those other channels did not apply.
5. The event is mapped to the exact instrument identity and its true effective UTC timestamp; contract deployment/upgrade history and any symbol or contract migrations are accounted for.

Even complete ERC-8056 log coverage proves only the multiplier-event channel for the identified contract and block range. It does **not** establish corporate-action completeness for ordinary Binance Spot crypto assets, or for a bStock's non-multiplier treatment unless the issuer confirms the multiplier is the exhaustive mechanism.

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

No supported public Binance source found in this audit provides an exhaustive universe-wide historical no-event ledger for the 542-instrument crypto Spot training universe. The bStocks/ERC-8056 path is a specific source for mapped compliant token contracts, not a general solution. Continue to record confirmed events where evidence is strong; leave every unverified instrument/interval absent or `complete=false`. The current catalogue gate must remain closed until the exact intended training universe and interval have evidence sufficient to support each coverage assertion.

## Diagnostics and model compatibility

Training summaries and registered candidate metrics include:

- catalogue schema/version, semantic fingerprint and source provenance;
- counts of events and coverage records;
- exclusions by stage, full instrument identity, horizon and reason;
- distinct reasons for confirmed action boundaries, missing/incomplete/stale coverage, ordinary missing candle intervals and incomplete trailing horizons.

Malformed event/coverage records fail catalogue loading with invalid_event_record or invalid_coverage_record; they are not silently dropped.

The label policy is version 5 and the market feature-definition policy is version 10. Their fingerprints include the catalogue revision. Older model artifacts are not compatible with this feature/outcome policy and cannot be used as the current model. The existing chronological purging, unseen-instrument holdouts, calibration requirements, after-cost evaluation and promotion gates are unchanged.

## Safety and data handling

- No historical candle is adjusted, rewritten, imported or deleted.
- No SQLite database is modified by catalogue loading or window assessment.
- No orders are created by this feature; paper-only and live-trading locks remain unchanged.
- Keep the actual owner catalogue in the configured local data path unless it has been separately reviewed for public repository inclusion. Never put credentials, account history or private owner data into this file.
