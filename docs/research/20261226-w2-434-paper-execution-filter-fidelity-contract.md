# W2 #434 — paper execution-filter fidelity contract

**Status: DESIGN ONLY.** This document specifies a boundary for future work. It does not change or approve production execution behaviour, and it does not make the paper executor venue-equivalent.

## Decision

Keep `foundation.Instrument` generic. Its `min_quantity`, `min_notional`, `price_increment` and `quantity_increment` remain generic paper constraints, not a compressed Binance Spot rule set.

Keep the current paper fill model intact when venue-filter evidence is absent, stale or incomplete. Record that the paper check was `generic_minimum_only` and that `venue_filter_fidelity_unknown`; do not reject or suppress an otherwise-valid generic simulated fill merely because historical venue evidence is unavailable. A paper fill is not evidence that Binance would have accepted the order.

Where a valid, time-matched public symbol-filter snapshot exists, record `venue_filter_snapshot_complete` for the supported symbol-filter scope and calculate a separate symbol-filter feasibility annotation. That annotation must not be described as full venue-order acceptance: account filters, balances, open-order limits, exchange/asset state and market conditions remain separate.

## Evidence reviewed

- W2 issue [#434](https://github.com/NOMORE-M/crypto-ai-trader/issues/434).
- Incoming W1 handoff `H-W1-to-W2-015` and audit note in W1 PR [#427](https://github.com/NOMORE-M/crypto-ai-trader/pull/427). PR #427 remains open/unmerged; its handoff is treated as design input, not as merged main code.
- Current-main source paths listed below were re-read for this contract.
- Official [Binance Spot symbol filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md), especially `LOT_SIZE`, `MIN_NOTIONAL`, `NOTIONAL` and `MARKET_LOT_SIZE`.

## Current call paths and boundary

| Layer | Current source | Observed contract |
|---|---|---|
| Shared instrument | `src/crypto_trader/foundation.py:473-494` | Frozen generic `Instrument`; only the four generic quantity/notional/price increments. It has no source, timestamp, maximum notional, MARKET applicability, average-price window or separate MARKET_LOT_SIZE. |
| Shared order request | `src/crypto_trader/foundation.py:600-621` | `OrderRequest` is exchange-independent and has no filter-evidence reference. |
| Venue rules | `src/crypto_trader/exchanges/base.py:145-177` | Frozen `SymbolRules` already models price tick/range, LOT_SIZE and MARKET_LOT_SIZE, minimum/maximum notional, independent MARKET applicability flags, average-price windows and other filters. |
| Rule validation | `src/crypto_trader/exchanges/base.py:289-323`, `:325-359`, `:361-403` | `validate_order()` checks identity, quantity, price/notional, asset, percent-price and order-capacity constraints. LIMIT notional uses its submitted limit price; MARKET uses the supplied reference price. |
| Binance rule acquisition | `src/crypto_trader/exchanges/binance/spot.py:392-421`, `:423-560` | `get_symbol_rules()` fetches Spot `/api/v3/exchangeInfo`, builds a filter map and projects recognised values into `SymbolRules`. The projection has no `observed_at`, raw-payload reference/hash, parser version or retained unknown-filter list. |
| Binance dynamic reference | `src/crypto_trader/exchanges/binance/spot.py:562-665` | The adapter prefers a non-null symbol reference price; otherwise it uses last trade for a zero-minute window or the average-price endpoint for its supported five-minute window. Unsupported/mismatched windows fail closed. This reference is separate from the static filter payload. |
| Binance submission | `src/crypto_trader/exchanges/binance/spot.py:1347-1449` | Preflight obtains account filters, calls `get_symbol_rules()`, obtains applicable dynamic references and calls `SymbolRules.validate_order()`. Account-specific filters are merged into the rule map at `:412-421`; they must not be copied into a reusable public-symbol snapshot. |
| Paper adapter | `src/crypto_trader/exchanges/paper.py:89-90` | `PaperExchangeAdapter.submit_order()` delegates directly to `TradingExecutionModule.submit_order()`; it does not request or pass `SymbolRules`. |
| Paper submission | `src/crypto_trader/trading_execution.py:3501-3706` | The paper path validates the generic instrument contract, obtains a fresh ticker and checks generic `min_notional`. LIMIT uses `limit_price * original order quantity`; MARKET uses the simulated executable price. |
| Paper matcher / refresh | `src/crypto_trader/trading_execution.py:3925-3980`, `:4035-4182` | MARKET generic minimum checks are repeated against simulated execution price during matching and pending-order refresh. No public Binance filter snapshot is consumed. |
| Persisted fill | `src/crypto_trader/trading_execution.py:618-642`, `:1170-1184`, `:2388-2411` | `PaperFill` records fill, quote and fee/slippage provenance. Additive nullable columns preserve legacy rows, but no filter-evidence link is currently persisted. |

### Current semantic comparison

| Filter / question | Binance Spot symbol-filter semantics and adapter | Current paper behaviour | Finding |
|---|---|---|---|
| LIMIT minimum notional | LIMIT has a submitted price; `SymbolRules` uses `limit_price * original quantity`. | Paper preflight uses the submitted LIMIT price and original order quantity. | **Aligned for the generic minimum only.** It is not a complete venue snapshot. |
| LIMIT maximum notional | `NOTIONAL.maxNotional` is represented and checked by `SymbolRules`. | `Instrument` has no maximum-notional field and paper has no such check. | **Gap.** A paper order may pass while above a venue maximum. |
| MARKET minimum notional | `MIN_NOTIONAL.applyToMarket` or `NOTIONAL.applyMinToMarket` controls applicability. A reference price, VWAP window or last trade supplies the MARKET price basis. | The generic minimum is applied using the paper executable side price after simulated slippage/rounding. | **Approximation.** It may reject when the venue flag is false, or disagree because the price basis differs. |
| MARKET maximum notional | `NOTIONAL.applyMaxToMarket` independently controls its maximum. | No generic or venue maximum is represented. | **Gap.** |
| LOT_SIZE / MARKET_LOT_SIZE | `LOT_SIZE` and the distinct MARKET quantity bounds have separate symbol-filter semantics; `SymbolRules` holds MARKET step/min/max and a presence bit. | Paper uses generic `min_quantity` and `quantity_increment` for both order types. | **Approximation.** |
| `avgPriceMins` and reference basis | For applicable MARKET notional, Binance documents the symbol reference price first, then VWAP over the configured window, or last trade when the window is zero. | Paper uses executable bid/ask after simulated slippage; it does not obtain or retain this venue reference basis. | **Approximation.** Never substitute the paper fill price for venue reference evidence. |
| Unknown/missing filter metadata | The adapter validates malformed rows but its `SymbolRules` projection only reads known filter types; unrecognised types are not retained as a completeness signal. The absent `filters` key defaults to an empty list in `get_symbol_rules()`. | No completeness, origin, timestamp or unknown-filter state exists. | **Gap for parity claims.** An unparsed or absent payload cannot prove that no restriction exists. |

Relevant current regressions include `tests/test_trading_execution.py:974-1016`, `:1070-1236`, `:1248+`; and `tests/test_binance_spot_adapter.py:670-713`, `:850+`, `:1183-1341`. These cover generic executable-price MARKET minima, submitted-price LIMIT minima, reference fallback and known filter parsing. They do not establish persisted historical filter evidence, a maximum-notional paper check, or unknown/stale snapshot handling.

## Proposed evidence boundary

Prefer a small immutable, exchange-neutral evidence envelope that wraps the existing frozen `SymbolRules`; do not copy Binance scalar fields into `Instrument`.

Minimum envelope fields:

- `source`: venue + market + source endpoint (for example, Binance Spot public `exchangeInfo` symbol metadata).
- `observed_at`: UTC time captured by the injected clock after the response is received. If the source supplies its own as-of timestamp, store it separately; do not invent an effective-from time.
- Identity: `exchange_id`, venue symbol, base/quote assets, `market_type` and `product_type`. A symbol string alone is not a safe key.
- `parser_schema_version` and supported order profile; do not invent a venue API version if the payload provides none.
- Content-addressed reference to the canonical public symbol-filter JSON, its SHA-256 hash, and the recognised and unrecognised `filterType` names. Preserve unknown rows in the stored payload instead of silently dropping them.
- Parsed immutable `SymbolRules` projection, including LIMIT/MARKET applicability, independent min/max notional, `avgPriceMins`, LOT_SIZE and MARKET_LOT_SIZE.
- A completeness result scoped to ordinary Spot LIMIT/MARKET symbol filters. Unknown applicable filters or malformed required fields make the result unknown.

The public symbol snapshot must exclude `account_symbol_filters`, private/account data, balances, open-order counts and credentials. The current adapter combines account filters with public rules for live preflight; that combined result is not a reusable public symbol-filter snapshot. A complete symbol snapshot also does not claim complete account/exchange/asset-level order acceptance.

Keep dynamic MARKET price-basis evidence separate from static rules. It must include the actual reference value, source/basis (symbol reference, VWAP window or last trade), and its own UTC observation time. A MARKET check is not complete when its required reference is missing, stale, future-dated or from an unsupported window.

## Required fidelity states and fill semantics

Use two distinct facts rather than overloading a single boolean:

1. `paper_constraint_mode = generic_minimum_only`: the existing generic paper constraints govern simulated fills. This remains the default and remains available for legacy instruments.
2. `venue_filter_fidelity = venue_filter_snapshot_complete` or `venue_filter_fidelity_unknown`: this describes the quality of the separate venue symbol-filter evidence, not the paper-fill engine.

Set `venue_filter_snapshot_complete` only when identity and product match, the payload is valid and hash-verifiable, it is observed no later than the evaluation time and within an explicitly configured freshness policy, the parser recognises every filter relevant to the declared order profile, and any dynamic reference required by that order is time-matched and supported.

Use `venue_filter_fidelity_unknown` for no snapshot, historical gaps, stale/future snapshots, identity mismatch, malformed/missing payload, unknown applicable filter types, invalid required fields, unsupported reference windows, or missing/stale dynamic reference evidence. Never interpret missing metadata or an unrecognised filter as “no restriction”.

**Unknown fidelity blocks only the venue-equivalence claim and the separate symbol-filter comparison. It does not block an otherwise-valid generic simulated fill.** Do not convert unknown into a venue rejection, a venue pass, or a generic paper rejection. A complete snapshot may produce a separate `symbol_filter_result = pass | fail`; by itself that result still does not assert real venue acceptance.

## Time and historical-simulation policy

- Capture each snapshot immutably with its observation time and content hash. Set freshness through an explicit, versioned policy; do not borrow the unrelated 60-second all-symbol metadata cache as a filter-evidence TTL.
- At each paper order evaluation (initial submission and any later pending-order revalidation), use only a matching snapshot with `observed_at <= evaluation_at` and age within the configured bound. Record a new evaluation row rather than overwriting the prior decision's evidence.
- For a historical simulation at time `t`, select only a stored, identity-matched snapshot observed at or before `t` and within the same declared freshness policy. The source does not provide a trustworthy historical effective-from timestamp, so an observed snapshot proves only what was captured as known then; it must not be projected backwards across an unobserved interval.
- Never reconstruct past filters from today's `exchangeInfo`, and never backfill missing history by inference. If no eligible historical snapshot (or required reference-price evidence) exists, label fidelity unknown and keep the generic simulation result separate.
- The simulated fill continues to use its own point-in-time executable quote, slippage, tick rounding and fee assumptions. Venue reference-price evidence is not a replacement fill price.

## Persistence and backward compatibility

Recommended additive sidecar, not a rewrite of existing domain rows:

- Immutable `paper_filter_snapshots`: identity, source, observed time, parser schema version, canonical payload JSON/reference, payload hash, filter-type inventory and completeness scope.
- Append-only `paper_order_filter_evaluations`: order ID, evaluation time, snapshot ID (nullable), fidelity state, dynamic reference-evidence reference (nullable), order profile and separate symbol-filter result/reason codes.
- Add a nullable evaluation reference to each new fill so partial fills identify the exact evaluation/snapshot used at that fill. Do not copy a mutable “latest snapshot” onto every historic fill.

Compatibility rules:

- Do not add venue-specific fields to `Instrument`; existing rows retain their four generic constraints and load unchanged.
- Keep `OrderRequest` exchange-independent and unchanged. The evidence travels as a separate optional execution context/sidecar, not as new order economics.
- Any future `PaperFill` evidence reference is optional and defaults to `None`; add its database column nullable through an idempotent additive migration, following the current nullable quote-provenance migration pattern.
- Legacy orders/fills with no evidence reference remain readable and are reported as `generic_minimum_only` / `venue_filter_fidelity_unknown`. Do not reconstruct, infer or bulk-populate historical filter data.
- Snapshot/evaluation writes and the corresponding fill reference must be transactionally consistent. One order may have multiple evaluations as it rests; each partial fill points to the evaluation current for that fill.

## Exact future synthetic test matrix

1. **Identity and immutability:** exact exchange/symbol/base/quote/market/product match; wrong symbol, venue or product becomes unknown; frozen envelope; canonical payload hash verifies; changed payload yields a distinct snapshot; unknown filter rows are retained.
2. **Payload completeness:** valid complete filter list; explicit empty list; missing `filters` key; malformed list/row; missing `filterType`; unknown applicable filter; malformed recognised filter field; parser-version change. Only valid, fully recognised in-scope payload is complete.
3. **LIMIT semantics:** minimum and maximum notional use submitted `limit_price * original order quantity`; MARKET applicability flags do not disable LIMIT rules; marketable LIMIT uses submitted price; partial-fill slice size does not replace original order quantity for order-level filter assessment.
4. **MARKET notional:** `MIN_NOTIONAL.applyToMarket` false/true; `NOTIONAL.applyMinToMarket` and `applyMaxToMarket` independently false/true; minimum and maximum boundaries; no reference when no bound applies; missing required reference is unknown, not a guessed pass.
5. **MARKET reference basis:** non-null symbol reference wins; zero-minute window uses last trade; supported VWAP window matches `avgPriceMins`; mismatched/unsupported window, stale/future or absent reference becomes unknown; paper executable bid/ask is never substituted for the venue filter reference.
6. **Quantity filters:** LIMIT and MARKET `LOT_SIZE`; present and absent `MARKET_LOT_SIZE`; independent market min/max/step; exact boundary and step mismatch cases.
7. **Time/history:** snapshot before, equal to and after evaluation time; within/outside configured freshness; same-symbol but wrong product; no historical snapshot; newer current snapshot must not satisfy an earlier event time.
8. **Fill preservation:** absent/stale/unknown evidence leaves the same generic paper acceptance, rejection, fill quantity, simulated price, fee and ledger outcome as the legacy path while annotating fidelity unknown; complete evidence records a separate pass/fail result without silently changing generic fill economics.
9. **Persistence/compatibility:** old Instrument, OrderRequest and PaperFill fixtures load; new nullable fields are null for legacy rows; repeated migration is safe; snapshot/evaluation/fill links survive restart; multiple partial fills link to their own evaluation; tamper/hash mismatch is detected.

## Smallest future two-lane split

- **W2 shared-contract lane:** if implementation is separately authorised, add only an exchange-neutral immutable evidence-reference/envelope type in W2-owned `foundation.py`, plus compatibility tests in W2-owned tests. Do not add Binance rules to `Instrument`, change `OrderRequest` economics, or alter any model/forecast contract.
- **W1 adapter/execution lane:** wrap/capture the public Binance `exchangeInfo` filter payload with source/time/identity/version/hash/unknown-type provenance; keep account filters separate; provide dynamic reference-price evidence; integrate the optional evidence at the paper feasibility boundary; persist append-only evaluations and nullable per-fill references; add adapter and paper-matcher synthetic tests in W1-owned files.

The shared envelope is a reference/provenance contract, not a second copy of Binance rules. W1 remains the sole owner of `exchanges/**`, `trading_execution.py` and W1 tests. Each lane requires a separate implementation issue and exact owner-VM validation; this issue authorises none of that work.

## Safety and scope

Research/design only. No code, tests, database, owner/account filter data, credentials, authenticated execution, market capture, historical archive, replay, training, OOS/economic evaluation, testnet or live activity was performed. #94 remains OPEN / NOT ACCEPTED; Stage A remains HOLD / NOT STARTED; TOWNS runner remains hard-locked.
