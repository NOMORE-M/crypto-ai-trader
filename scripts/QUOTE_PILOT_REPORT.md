# Read-only Stage A quote pilot report

## Purpose and boundary

\`quote_pilot_report.py\` audits stored 5-minute Spot quote snapshots against a
pre-frozen, externally SHA-256-pinned instrument manifest and a fixed seven-day
UTC half-open window. It is read-only: it opens \`market_data.sqlite3\` with
SQLite \`mode=ro\` and \`query_only\`, and does not create or update manifests,
database rows, schemas, collector state or runtime settings.

This is a report implementation, **not** an approved way to discover or freeze
the live pilot cohort. Do not generate a live manifest from a separate
\`exchangeInfo\` request and assume that it equals the tuple selected by the
first collector capture. Use only an operator procedure that the research
lead has expressly approved for the exact baseline and UTC window. Until that
source is available and frozen, Stage A is NOT STARTED and its seven-day clock
must not run.

## Manifest v1

The CLI requires two independent inputs: a path to the exact manifest bytes
and the SHA-256 digest recorded outside that file. The file must be a regular,
non-symlink UTF-8 JSON file no larger than 1 MiB. Duplicate JSON keys,
unknown/missing fields, non-standard JSON constants and a digest mismatch fail
closed. This digest pins file content; it is not a digital signature and does
not by itself authenticate who issued the manifest.

The top-level object must contain exactly these fields:

| Field | Required value / meaning |
|---|---|
| \`manifest_version\` | Integer \`1\` |
| \`pilot_id\` | Non-empty operator-assigned identifier |
| \`frozen_at_utc\` | Canonical \`YYYY-MM-DDTHH:MM:SSZ\`, no later than window start |
| \`capture_commit\` | Full 40-character hexadecimal Git commit SHA |
| \`source_id\` | \`binance-spot\` |
| \`dataset\` | \`spot_quote_snapshot_5m\` |
| \`schema_version\` | Integer \`1\` |
| \`timeframe\` | \`5m\` |
| \`cadence_ms\` | Integer \`300000\` |
| \`window_start_utc\`, \`window_end_utc\` | Canonical UTC timestamps; aligned to 5m and exactly seven days apart |
| \`exchange_id\` | \`binance\` |
| \`market_type\` | \`crypto\` |
| \`product_type\` | \`spot\` |
| \`quote_asset\` | \`USDT\` |
| \`instrument_count\` | Integer equal to the instrument array length |
| \`instruments\` | Non-empty array of 1-1,000 unique exact identities |

Each instrument object must contain exactly these six string fields:

\`exchange_id\`, \`market_type\`, \`product_type\`, \`symbol\`, \`base_asset\`,
\`quote_asset\`.

Every identity must be Binance crypto Spot quoted in USDT, and its symbol must
be exactly \`BASE/USDT\` where \`BASE\` equals \`base_asset\`.

The following shape is a **synthetic example only**. It is not a live cohort or
an operator instruction to select BTC/USDT and ETH/USDT:

\`\`\`json
{
  "manifest_version": 1,
  "pilot_id": "synthetic-example-only",
  "frozen_at_utc": "2023-11-14T22:14:00Z",
  "capture_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "source_id": "binance-spot",
  "dataset": "spot_quote_snapshot_5m",
  "schema_version": 1,
  "timeframe": "5m",
  "cadence_ms": 300000,
  "window_start_utc": "2023-11-14T22:15:00Z",
  "window_end_utc": "2023-11-21T22:15:00Z",
  "exchange_id": "binance",
  "market_type": "crypto",
  "product_type": "spot",
  "quote_asset": "USDT",
  "instrument_count": 2,
  "instruments": [
    {
      "exchange_id": "binance",
      "market_type": "crypto",
      "product_type": "spot",
      "symbol": "BTC/USDT",
      "base_asset": "BTC",
      "quote_asset": "USDT"
    },
    {
      "exchange_id": "binance",
      "market_type": "crypto",
      "product_type": "spot",
      "symbol": "ETH/USDT",
      "base_asset": "ETH",
      "quote_asset": "USDT"
    }
  ]
}
\`\`\`

## Invocation

After an authorised operator procedure has produced the exact manifest and
the digest has been recorded independently, run:

\`\`\`bash
sha256sum /path/to/frozen-pilot-manifest.json
python scripts/quote_pilot_report.py \\
  --data-dir /path/to/data \\
  --manifest /path/to/frozen-pilot-manifest.json \\
  --manifest-sha256 <externally-recorded-64-character-digest>
\`\`\`

The command prints JSON to standard output. It does not save or rewrite a
report file. Missing manifest or digest arguments, an invalid digest, or any
schema/window/identity mismatch returns an error rather than falling back to
the current ticker inventory, historical candle inventory or another inferred
universe.

## Accounting and interpretation

A seven-day window contains 2,016 expected 5-minute buckets per instrument.
The denominator includes every slot in \`[window_start_utc, window_end_utc)\`,
including leading/trailing slots and instruments with no stored rows.

A bucket contributes to the numerator only if exactly one stored row matches
the complete manifest identity and has an integer aligned in-window bucket
key; SQLite receive time falls inside that bucket; payload receive time equals
the stored receive time; bid and ask are finite with \`0 < bid < ask\`; and
both quantities are finite and non-negative. Duplicate buckets are excluded
even if one duplicate is otherwise valid. Invalid, missing, duplicate,
unaligned, out-of-window and identity-mismatched cases are reported
separately. The 95% target is applied independently to every instrument; a
cohort-weighted average cannot hide a deficient instrument.

The store records successful observations, not durable per-symbol attempt,
failure, retry or omission events. Therefore missing slots cannot be assigned
a cause. The report labels attempt/failure observability \`UNOBSERVABLE\`;
it must not be read as proof that a collection attempt failed or never ran.

The synthetic tests are in \`scripts/test_quote_pilot_report.py\` and are
included by \`scripts/run_tests.sh\`. Synthetic passing tests establish report
logic only. They do not create a live manifest, start Stage A, validate
production capture, establish market-data quality or establish any trading
performance.
