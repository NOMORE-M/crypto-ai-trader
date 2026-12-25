# Bounded TOWNS evidence-runner manifest contract

The runner consumes two pre-reviewed files from the ignored `data/research/`
tree. It does not create either manifest, fit a model, run calibration,
access the model registry, or infer missing evidence. Keep credentials and
owner-local stores out of both files.

## Authorization and time window

The command requires both environment variables:

- `EVIDENCE=ON`
- `ISSUE_94_ACCEPTED=ON`

The cohort manifest must independently record `issue_94_status: "ACCEPTED"`
and `approval_status: "APPROVED"`. The feature window is at most 24 hours;
start and end must be exact completed 5m candle-close timestamps. The end
must be old enough to have a complete 24h forward outcome window.

The runner requests candles from 65 minutes before the first feature close to
5 minutes after the last feature close plus 24 hours. Corporate-action and historical symbol-rule evidence must cover that entire
interval. Quote-coverage review evidence must cover the candle fetch start
through the final feature cutoff.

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
including the exact `TOWNS/USDT` identity. Each instrument needs separate APPROVED corporate-action, quote-coverage
and historical symbol-rule evidence. The symbol-rule evidence must prove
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

Only the documented case identifier is accepted:

```bash
EVIDENCE=ON ISSUE_94_ACCEPTED=ON bash scripts/evidence_run.sh towns-case \
  --start-utc "[UTC candle-close]" \
  --end-utc "[UTC candle-close]" \
  --cohort-manifest data/research/[approved-cohort].json \
  --forecast-manifest data/research/[approved-forecasts].json
```

The example is intentionally unusable until issue #94 is accepted and a
later task explicitly authorises the real-data run. The script does not start
or request the run in the current task.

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
