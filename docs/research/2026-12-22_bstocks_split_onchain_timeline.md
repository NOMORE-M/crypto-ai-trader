# bStocks split on-chain timeline audit — 22 December 2026

## Disposition

This is a read-only evidence reconciliation for the three issuer-disclosed Binance bStocks splits. It corrects an earlier conflation: the issuer-reported adjustment time is **not** the on-chain UI multiplier activation time. The multiplier state changes at Binance's 01:00 UTC eligibility snapshot for all three contracts. Binance separately states that Spot trading resumes at 14:30 UTC at the split-adjusted price.

The Spot candle price-basis boundary is **not yet finally recorded**. The first post-resumption 5-minute Binance Spot kline still needs to be retrieved and checked. Do not substitute the issuer time or the multiplier activation time for that candle boundary.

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

## Next owner check — public Spot klines, read-only

[Binance's Spot REST API documentation](https://developers.binance.com/en/docs/products/spot/rest-api) documents GET /api/v3/klines as its candlestick endpoint; klines are keyed by open time, returned chronologically, and use millisecond timestamps by default. The public market-data base endpoint is https://data-api.binance.vision. The runtime timeframe is 5m, so retrieve both the last traded bars before suspension and the first bars after reopening before assigning the Spot price-basis effective_at.

Run this from the VMware repository root. It makes six unauthenticated public GET requests (suspension and resumption windows for each symbol), prints the bars only, and writes nothing:

~~~bash
./.venv/bin/python - <<'PY'
import json
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import urlopen

cases = [
    ("SNDKB", "2026-11-20T00:30:00+00:00", "2026-11-20T14:30:00+00:00"),
    ("SNXXB", "2026-12-08T00:00:00+00:00", "2026-12-08T14:30:00+00:00"),
    ("CYPHB", "2026-12-11T00:00:00+00:00", "2026-12-11T14:30:00+00:00"),
]
for symbol, suspended, resumed in cases:
    for label, instant, after_minutes in (
        ("SUSPENSION_WINDOW", suspended, 15),
        ("RESUMPTION_WINDOW", resumed, 30),
    ):
        boundary = int(datetime.fromisoformat(instant).timestamp() * 1000)
        query = urlencode({
            "symbol": symbol + "USDT", "interval": "5m",
            "startTime": boundary - 15 * 60_000,
            "endTime": boundary + after_minutes * 60_000, "limit": 20,
        })
        url = "https://data-api.binance.vision/api/v3/klines?" + query
        with urlopen(url, timeout=15) as response:
            rows = json.load(response)
        print(symbol, label, "rows=", len(rows) if isinstance(rows, list) else "API_ERROR")
        if not isinstance(rows, list):
            print(rows)
            continue
        for row in rows:
            opened = datetime.fromtimestamp(row[0] / 1000, timezone.utc).isoformat()
            print(opened, "OHLC=", row[1:5], "trades=", row[8])
PY
~~~

For each symbol, retain the last traded pre-suspension candle and the first returned post-resumption candle, including exact open_time, OHLC and trade count. Compare the pre-close to post-open against the expected factor (0.125 for SNDKB, 8 for SNXXB, 10 for CYPHB), allowing for normal market movement. Confirm whether the first resumed 5m candle opens at 14:30 UTC; if it is later, record that actual candle open time rather than manufacturing a candle. Paste the complete output for review before changing the catalogue event boundary.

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
- For the candle-window guard, wait for the read-only 5m kline output and set the Spot price-basis boundary to the confirmed first post-resumption candle open.
- Do not populate or mutate the owner-local catalogue from this remote documentation task; do not set complete=true.
- Keep APP_MODEL_TRAINING_ENABLED=false, TRADING_MODE=paper, and LIVE_TRADING_ENABLED=false. No training, backfill, promotion, owner DB write or live order is authorised by this audit.
