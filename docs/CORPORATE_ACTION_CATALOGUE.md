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
