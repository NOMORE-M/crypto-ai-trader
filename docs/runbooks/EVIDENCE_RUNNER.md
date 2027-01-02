# Bounded TOWNS evidence-runner manifest contract

The runner consumes two pre-reviewed files from the ignored
`data/research/` tree, but only after the owner-provisioned trust authority,
separate signed permissions and one-shot nonce permit are valid. The current
host authority directory, out-of-band pin and attestations have not been
provisioned/enrolled; the runner therefore remains HARD-LOCKED. It does not
create manifests, fit a model, run calibration, access the model registry,
or infer missing evidence. Keep credentials and owner-local stores out of
both files. See [TOWNS trust authority](TOWNS_TRUST_AUTHORITY.md).

## Authorization status — HARD-LOCKED pending owner provisioning

The source now verifies the approved offline trust design, but a code merge
does not activate it. Real-data execution remains DENIED until all owner-side
provisioning/enrolment steps are complete and both signed statements exist for
the exact cohort and requested run.

The verifier requires:
- an owner-pinned Ed25519 public-key fingerprint and exact trust epoch /
  metadata version, outside the checkout;
- versioned, expiring, signed root metadata and separate signed
  data-readiness and one-run task statements;
- protected host-local trust and STOP paths, and an existing durable
  append-only nonce ledger;
- a task permit bound to the exact runner commit, case, manifests, interval,
  audience, operation, symbol ceiling and current nonce-ledger head.

The runner rejects missing/malformed/unreadable state, bad signatures,
unexpected fields, wrong issuer or epoch, revocation, expiry, wrong scope,
manifest digest mismatch, replay, and any active/ambiguous STOP state. It
checks STOP before authority and manifest reads, adapter construction,
public requests, output creation and report writes. It does not trust
`EVIDENCE=ON`, `ISSUE_94_ACCEPTED=ON`, timestamps or unsigned manifest
claims.

The current issue #94 is OPEN / NOT ACCEPTED and there is no admitted cohort,
so data-readiness acceptance is not presently available. A future signed
readiness statement must bind the exact #94 acceptance and separate #94 cohort decision,
population ID, UTC interval, evidence digest and cohort-manifest digest. A
separate task statement then authorizes one exact run. Closing #94 alone never
authorizes a run.

No actual host directory provisioning, chmod/chown, real private-key
generation/storage, manifest creation, runner invocation, public data fetch,
or owner data access is part of TOWNS-TRUST-001. Tests use temporary paths and
synthetic keys/data only. The host authority directory, pin, attestations,
nonce-ledger backup policy and key enrollment remain owner-operated post-merge
gates. The runner remains hard-locked if any one is missing or uncertain.

## Authorization design and operations

The detailed exact file names, parent/file permissions, DSSE payload schemas,
pinning and rotation, nonce-ledger checkpoint and rollback contract, emergency
STOP semantics, recovery and verification sequence are maintained in
[TOWNS trust authority](TOWNS_TRUST_AUTHORITY.md). That document is normative
for host provisioning and future authority statements; it is not a command to
provision or invoke anything during implementation.

## Time window and evidence coverage

When a future, independently authorized run is designed, its feature window
must remain at most 24 hours; start and end must be exact completed 5m
candle-close timestamps. The end must be old enough to have a complete 24h
forward outcome window.

The runner requests candles from 65 minutes before the first feature close to
5 minutes after the last feature close plus 24 hours. Corporate-action and
historical symbol-rule evidence must cover that entire interval. Quote-coverage
review evidence must cover the candle fetch start through the final feature
cutoff.

## Cohort manifest

Save as JSON beneath `data/research/` and pass it with
`--cohort-manifest`. This is a schema example, not an approved manifest:

```json
{
  "schema_version": 1,
  "issue_94_status": "ACCEPTED",
  "approval_status": "APPROVED",
  "approval_reference": "[review reference]",
  "approved_by": "[reviewer]",
  "approved_at_utc": "2026-01-01T00:00:00Z",
  "evaluation_window": {
    "start_utc": "[first completed 5m candle close]",
    "end_utc": "[last completed 5m candle close]"
  },
  "cohort": [
    {
      "identity": {
        "exchange_id": "binance",
        "market_type": "crypto",
        "product_type": "spot",
        "symbol": "TOWNS/USDT"
      },
      "corporate_action_coverage": {
        "status": "APPROVED",
        "source": "[exact-instrument corporate-action source]",
        "evidence_ref": "[reviewed evidence reference]",
        "coverage_start_utc": "[start of full candle/outcome interval]",
        "coverage_end_utc": "[end of full candle/outcome interval]"
      },
      "quote_coverage": {
        "status": "APPROVED",
        "source": "[exact-instrument point-in-time quote source]",
        "evidence_ref": "[reviewed coverage report]",
        "coverage_start_utc": "[start of candle interval]",
        "coverage_end_utc": "[last feature cutoff]"
      },
      "symbol_rules": {
        "status": "APPROVED",
        "source": "[historical Binance filter evidence]",
        "evidence_ref": "[reviewed historical filter record]",
        "coverage_start_utc": "[start of full candle/outcome interval]",
        "coverage_end_utc": "[end of full candle/outcome interval]",
        "constant_for_interval": true,
        "price_increment": "[tick size]",
        "quantity_increment": "[lot step size]",
        "min_quantity": "[minimum quantity or null]",
        "min_notional": "[minimum notional or null]"
      }
    }
  ]
}
```

Include at least six and at most 250 unique Binance crypto Spot USDT pairs,
including the exact `TOWNS/USDT` identity. Each instrument needs separate
APPROVED corporate-action, quote-coverage and historical symbol-rule evidence. The symbol-rule evidence must prove
that tick size, lot step, minimum quantity and minimum notional were constant
over the full fetch/outcome interval. The runner replaces current exchangeInfo
filter values with these reviewed historical values; it does not use today's
filters as a proxy for past trading rules. If rules changed during the interval,
the manifest is not admissible for this version of the runner. An OHLC series
or an empty action list does not itself establish corporate-action completeness.

## Forecast manifest

Save as JSON beneath `data/research/` and pass it with
`--forecast-manifest`. This file must be a separately generated, point-in-time
forecast export; the runner never creates forecasts or performs fitting.

Required top-level fields:

- `schema_version: 1`
- non-empty `model_id`, `model_version`
- non-empty `forecast_export_reference`, `forecast_exported_by`
- `training_instruments`: exact identity objects for all model-fitting
  instruments. This list must not contain `binance|crypto|spot|TOWNS/USDT`.
- `calibration_instruments`: non-empty exact identities used to calibrate the
  exported model. TOWNS must be absent. A `calibration_reference` is required.
- `threshold_selection_instruments`: exact identities used to select any
  threshold. TOWNS must be absent. An empty list is allowed only when the
  frozen 0.70 threshold was used unchanged; a non-empty list requires
  `threshold_selection_reference`.
- `forecasts`: one record for every observed 5m candle close in the feature
  window, for every cohort instrument and every frozen horizon:
  15m, 30m, 1h, 4h, 8h, 12h, 18h and 24h. A missing row is an incomplete
  scan, not a negative prediction; the runner fails closed.

Each forecast record uses these fields:

```json
{
  "identity": {
    "exchange_id": "binance",
    "market_type": "crypto",
    "product_type": "spot",
    "symbol": "TOWNS/USDT"
  },
  "feature_as_of_utc": "[exact candle close timestamp]",
  "generated_at_utc": "[forecast availability timestamp]",
  "training_data_cutoff_utc": "[strictly before feature_as_of_utc]",
  "horizon": "15m",
  "surge_probability": "0.70",
  "expected_return": "0.05",
  "lower_return_bound": "-0.02",
  "upper_return_bound": "0.10",
  "calibrated": true,
  "spread_quote": {
    "observed_at_utc": "[at or before feature_as_of_utc]",
    "bid_price": "[positive bid]",
    "ask_price": "[positive ask greater than bid]"
  }
}
```

Use `spread_quote: null` only when no admissible observation exists. The
runner will also treat malformed, crossed, future or older-than-10-minute
quotes as unavailable, never as zero spread. The spread is computed as
`100 * (ask - bid) / midpoint`, matching the repository market-data feature.
All eight horizons must have calibrated forecasts; missing/un-calibrated rows
are not silently counted as no-signal outcomes. If any selected model signal
lacks a positive feature-time spread or an executable historical tick/lot/
minimum-rule result, the run writes an incomplete-evidence notice and emits
no row/event performance metrics.

## Command and outputs

There is intentionally no runnable real-data command while the hard lock is
active. The shell wrapper and Python entry point return
`EVIDENCE_STATUS=BLOCKED` before argument processing, manifest reads,
Binance adapter construction, public market requests, output-directory
creation or report writes. Direct calls to `run_towns_case()`,
`load_json()`, `fetch_public_candles()` and
`create_output_directory()` are guarded as well. Supplying the legacy
environment flags does not change this result.

The CLI shape below is reserved for a future independently authorized
implementation; it is not an invocation instruction and cannot run today:

```text
towns-case --start-utc [UTC candle-close] --end-utc [UTC candle-close]
  --cohort-manifest data/research/[cohort].json
  --forecast-manifest data/research/[forecasts].json
```

Raw public klines, JSON summary and Markdown report are written only under
`data/research/towns-case/runs/`. The report includes row-level and event-level
metrics, sample counts, exclusions, complete scans, calibration, EQ/CR/GB,
MAE, lead time, drawdown, alert budget, naive-breakout and buy-and-hold
baselines, plus the target's selected signals and other alerted symbols.
Missing spread/filter support remains unavailable and after-cost aggregates
are withheld according to the frozen evaluator rules.

## Official Binance public-data endpoint reference

Binance documents `data-api.binance.vision` as a no-API-key public market-data
endpoint, including both `GET /api/v3/exchangeInfo` and `GET /api/v3/klines`.
The runner uses that host only for public symbol discovery and candle reads:
[Market Data Only URLs](https://developers.binance.com/en/docs/products/spot/faqs/market_data_only).
No private endpoint or account data is requested.
