#!/usr/bin/env python3
"""Bounded, read-only TOWNS reference-case evaluator.

The runner consumes public Binance Spot klines and precomputed forecasts only.
It never trains, calibrates, reads the registry or owner stores, or submits
orders. Execution requires the owner-provisioned offline trust authority,
separate signed readiness/task statements and a consumed one-shot nonce.
Caller-controlled flags and manifest self-claims are never authority.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import fields, is_dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from crypto_trader.ai_prediction_decision import (
    ModelForecast,
    PredictionFeatures,
    PredictionHorizon,
)
from crypto_trader.evidence_authorization import (
    AuthorizationContext,
    AuthorizationPermit,
    EvidenceAuthorizationError,
)
from crypto_trader.evidence_authorization import (
    begin_evidence_authorization as _begin_evidence_authorization,
)
from crypto_trader.evidence_authorization import (
    bind_authorized_run_scope as _bind_authorized_run_scope,
)
from crypto_trader.evidence_authorization import (
    check_emergency_stop as _check_emergency_stop,
)
from crypto_trader.evidence_authorization import (
    finalize_evidence_authorization as _finalize_evidence_authorization,
)
from crypto_trader.evidence_authorization import (
    require_manifest_read_authorization as _require_manifest_read_authorization,
)
from crypto_trader.evidence_authorization import (
    require_run_permit as _require_run_permit,
)
from crypto_trader.foundation import Instrument
from crypto_trader.market_intelligence import (
    BinanceSpotAdapter,
    Candle,
    MarketIntelligenceConfig,
    TrendRegime,
    VolatilityRegime,
)
from crypto_trader.surge_evaluation import (
    DEFAULT_SURGE_HORIZONS,
    SurgeCohortBuildResult,
    SurgeEvaluationConfig,
    SurgeForecastObservation,
    SurgeSymbolSeries,
    build_surge_conditional_cohort,
    default_surge_early_windows,
    evaluate_surge_event_episodes,
    evaluate_surge_universe,
    split_surge_conditional_cohort,
)

MODULE_SCHEMA_VERSION = 1
FORECAST_SCHEMA_VERSION = 1
TARGET_SYMBOL = "TOWNS/USDT"
BASE_TIMEFRAME = "5m"
BAR_DURATION = timedelta(minutes=5)
QUIET_BASE_DURATION = timedelta(minutes=60)
MAX_FEATURE_WINDOW = timedelta(hours=24)
MAX_SYMBOLS = 250
MIN_COHORT_SYMBOLS = 6
MAX_QUOTE_AGE = timedelta(minutes=10)
BINANCE_PUBLIC_REST = "https://data-api.binance.vision"
LEGACY_FLAG_AUTHORIZATION_BLOCK_REASON = (
    "Legacy environment flags and caller-provided claims cannot bypass "
    "the hard-locked TOWNS runner."
)


class EvidenceRunError(RuntimeError):
    """Raised when evidence inputs do not meet the frozen safety contract."""


def identity_key(identity: Mapping[str, object]) -> str:
    required = ("exchange_id", "market_type", "product_type", "symbol")
    if any(
        not isinstance(identity.get(name), str) or not str(identity[name]).strip()
        for name in required
    ):
        raise EvidenceRunError(
            "Every instrument identity requires exchange, market, "
            "product and symbol."
        )
    return "|".join(
        str(identity[name]).strip().upper() if name == "symbol"
        else str(identity[name]).strip().lower()
        for name in required
    )


def instrument_key(instrument: Instrument) -> str:
    return "|".join(
        (
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol.upper(),
        )
    )


def parse_utc_datetime(value: object, field_name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise EvidenceRunError(f"{field_name} must be an ISO-8601 timestamp.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise EvidenceRunError(f"{field_name} is not a valid ISO-8601 timestamp.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise EvidenceRunError(f"{field_name} must include an explicit UTC offset.")
    return parsed.astimezone(UTC)


def decimal_value(value: object, field_name: str) -> Decimal:
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        raise EvidenceRunError(f"{field_name} must be a decimal string or integer.")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise EvidenceRunError(f"{field_name} is not a decimal value.") from exc
    if not result.is_finite():
        raise EvidenceRunError(f"{field_name} must be finite.")
    return result


def require_evidence_authorization(environ: Mapping[str, str]) -> None:
    """Reject the legacy flags-only authorization path."""
    _ = environ
    raise EvidenceRunError(LEGACY_FLAG_AUTHORIZATION_BLOCK_REASON)


def research_path(
    path_value: str | Path,
    repo_root: Path,
    field_name: str,
    *,
    authorization_context: AuthorizationContext,
) -> Path:
    try:
        _require_manifest_read_authorization(
            authorization_context,
            Path(path_value) if Path(path_value).is_absolute() else repo_root / path_value,
        )
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    research_root = repo_root / "data" / "research"
    if any(part.is_symlink() for part in (repo_root / "data", research_root) if part.exists()):
        raise EvidenceRunError("Refusing a symlink in the data/research path.")
    candidate = Path(path_value)
    if not candidate.is_absolute():
        candidate = repo_root / candidate
    try:
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(research_root.resolve(strict=False))
    except (OSError, ValueError) as exc:
        raise EvidenceRunError(
            f"{field_name} must be an existing file under data/research/."
        ) from exc
    if not resolved.is_file() or candidate.is_symlink():
        raise EvidenceRunError(f"{field_name} must be a regular, non-symlink file.")
    cursor = candidate
    while cursor != research_root and cursor != cursor.parent:
        if cursor.is_symlink():
            raise EvidenceRunError(f"{field_name} path contains a symlink.")
        cursor = cursor.parent
    return resolved


def load_json(
    path: Path,
    field_name: str,
    *,
    authorization_context: AuthorizationContext | None = None,
) -> tuple[dict[str, object], str]:
    try:
        _require_manifest_read_authorization(authorization_context, path)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    try:
        result = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EvidenceRunError(f"{field_name} is not valid UTF-8 JSON.") from exc
    if not isinstance(result, dict):
        raise EvidenceRunError(f"{field_name} must contain a JSON object.")
    return result, digest


def validate_coverage_review(
    item: Mapping[str, object], *, field_name: str,
    coverage_start: datetime, coverage_end: datetime,
) -> None:
    if item.get("status") != "APPROVED":
        raise EvidenceRunError(f"{field_name}.status must be APPROVED.")
    for name in ("source", "evidence_ref"):
        if not isinstance(item.get(name), str) or not str(item[name]).strip():
            raise EvidenceRunError(f"{field_name}.{name} is required.")
    observed_start = parse_utc_datetime(
        item.get("coverage_start_utc"), f"{field_name}.coverage_start_utc"
    )
    observed_end = parse_utc_datetime(
        item.get("coverage_end_utc"), f"{field_name}.coverage_end_utc"
    )
    if (
        observed_start > coverage_start
        or observed_end < coverage_end
        or observed_start >= observed_end
    ):
        raise EvidenceRunError(
            f"{field_name} does not cover the required UTC interval."
        )


def validate_cohort_manifest(
    manifest: Mapping[str, object], *, start_utc: datetime, end_utc: datetime,
    fetch_start: datetime, fetch_end: datetime, max_symbols: int,
) -> tuple[dict[str, dict[str, object]], str]:
    if manifest.get("schema_version") != MODULE_SCHEMA_VERSION:
        raise EvidenceRunError("Unsupported cohort manifest schema_version.")
    if (
        manifest.get("issue_94_status") != "ACCEPTED"
        or manifest.get("approval_status") != "APPROVED"
    ):
        raise EvidenceRunError(
            "Cohort manifest must record issue #94 ACCEPTED and an "
            "APPROVED cohort decision."
        )
    for name in ("approval_reference", "approved_by"):
        if not isinstance(manifest.get(name), str) or not str(manifest[name]).strip():
            raise EvidenceRunError(f"Cohort manifest requires {name}.")
    parse_utc_datetime(manifest.get("approved_at_utc"), "approved_at_utc")
    window = manifest.get("evaluation_window")
    if not isinstance(window, Mapping):
        raise EvidenceRunError("Cohort manifest requires evaluation_window.")
    if parse_utc_datetime(window.get("start_utc"), "evaluation_window.start_utc") != start_utc:
        raise EvidenceRunError("Cohort manifest start_utc does not match the requested window.")
    if parse_utc_datetime(window.get("end_utc"), "evaluation_window.end_utc") != end_utc:
        raise EvidenceRunError("Cohort manifest end_utc does not match the requested window.")
    entries = manifest.get("cohort")
    if not isinstance(entries, list) or len(entries) < MIN_COHORT_SYMBOLS:
        raise EvidenceRunError(
            f"Cohort must contain at least {MIN_COHORT_SYMBOLS} "
            "approved Spot instruments."
        )
    if len(entries) > max_symbols or len(entries) > MAX_SYMBOLS:
        raise EvidenceRunError("Approved cohort exceeds the configured symbol ceiling.")
    selected: dict[str, dict[str, object]] = {}
    symbols: set[str] = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, Mapping) or not isinstance(entry.get("identity"), Mapping):
            raise EvidenceRunError(f"cohort[{index}] requires an identity object.")
        identity = entry["identity"]
        key = identity_key(identity)
        if key in selected:
            raise EvidenceRunError("Cohort contains a duplicate exact instrument identity.")
        if any(identity.get(name) != expected for name, expected in (
            ("exchange_id", "binance"), ("market_type", "crypto"), ("product_type", "spot")
        )):
            raise EvidenceRunError(f"Cohort instrument {key} is not Binance crypto Spot.")
        symbol = str(identity["symbol"]).strip().upper()
        if not symbol.endswith("/USDT") or symbol in symbols:
            raise EvidenceRunError(
                f"Cohort instrument {key} must be a unique "
                "USDT-quoted Spot pair."
            )
        symbols.add(symbol)
        corporate_review = entry.get("corporate_action_coverage")
        quote_review = entry.get("quote_coverage")
        rules_review = entry.get("symbol_rules")
        if (
            not isinstance(corporate_review, Mapping)
            or not isinstance(quote_review, Mapping)
            or not isinstance(rules_review, Mapping)
        ):
            raise EvidenceRunError(
                f"Cohort instrument {key} is missing corporate-action, "
                "quote or symbol-rule reviews."
            )
        validate_coverage_review(
            corporate_review, field_name=f"cohort[{index}].corporate_action_coverage",
            coverage_start=fetch_start, coverage_end=fetch_end,
        )
        validate_coverage_review(
            quote_review, field_name=f"cohort[{index}].quote_coverage",
            coverage_start=fetch_start, coverage_end=end_utc,
        )
        validate_coverage_review(
            rules_review, field_name=f"cohort[{index}].symbol_rules",
            coverage_start=fetch_start, coverage_end=fetch_end,
        )
        if rules_review.get("constant_for_interval") is not True:
            raise EvidenceRunError(
                f"cohort[{index}].symbol_rules must confirm constant "
                "rules for the entire interval."
            )
        parsed_rules: dict[str, Decimal | None] = {}
        for rule_name in ("price_increment", "quantity_increment"):
            rule_value = decimal_value(
                rules_review.get(rule_name),
                f"cohort[{index}].symbol_rules.{rule_name}",
            )
            if rule_value <= 0:
                raise EvidenceRunError(
                    f"cohort[{index}].symbol_rules.{rule_name} must be positive."
                )
            parsed_rules[rule_name] = rule_value
        for rule_name in ("min_quantity", "min_notional"):
            raw_value = rules_review.get(rule_name)
            if raw_value is None:
                parsed_rules[rule_name] = None
            else:
                rule_value = decimal_value(raw_value, f"cohort[{index}].symbol_rules.{rule_name}")
                if rule_value <= 0:
                    raise EvidenceRunError(
                        f"cohort[{index}].symbol_rules.{rule_name} "
                        "must be positive when supplied."
                    )
                parsed_rules[rule_name] = rule_value
        selected[key] = {
            "identity": dict(identity),
            "symbol_rules": parsed_rules,
            "corporate_action_coverage": dict(corporate_review),
            "quote_coverage": dict(quote_review),
            "symbol_rules_evidence": {
                name: rules_review[name]
                for name in (
                    "status", "source", "evidence_ref", "coverage_start_utc",
                    "coverage_end_utc", "constant_for_interval",
                )
            },
        }
    target_key = "binance|crypto|spot|TOWNS/USDT"
    if target_key not in selected:
        raise EvidenceRunError("The reviewed cohort does not contain TOWNS/USDT.")
    return selected, target_key


def forecast_quote_spread(
    quote: object, feature_as_of: datetime
) -> tuple[Decimal | None, str | None]:
    if quote is None:
        return None, "missing_quote"
    if not isinstance(quote, Mapping):
        return None, "malformed_quote"
    try:
        observed_at = parse_utc_datetime(
            quote.get("observed_at_utc"), "spread_quote.observed_at_utc"
        )
        bid = decimal_value(quote.get("bid_price"), "spread_quote.bid_price")
        ask = decimal_value(quote.get("ask_price"), "spread_quote.ask_price")
    except EvidenceRunError:
        return None, "invalid_quote_fields"
    age = feature_as_of - observed_at
    if age < timedelta(0):
        return None, "future_quote"
    if age > MAX_QUOTE_AGE:
        return None, "stale_quote"
    if bid <= 0 or ask <= bid:
        return None, "non_positive_locked_or_crossed_quote"
    midpoint = (bid + ask) / Decimal("2")
    spread = (ask - bid) / midpoint * Decimal("100")
    if not spread.is_finite() or spread <= 0:
        return None, "invalid_spread"
    return spread, None


def load_forecast_manifest(
    manifest: Mapping[str, object], *, cohort: Mapping[str, dict[str, object]],
    candles_by_key: Mapping[str, tuple[Candle, ...]], start_utc: datetime,
    end_utc: datetime, target_key: str,
) -> tuple[dict[str, tuple[SurgeForecastObservation, ...]], dict[str, object]]:
    if manifest.get("schema_version") != FORECAST_SCHEMA_VERSION:
        raise EvidenceRunError("Unsupported forecast manifest schema_version.")
    model_id, model_version = manifest.get("model_id"), manifest.get("model_version")
    if (
        not isinstance(model_id, str)
        or not model_id.strip()
        or not isinstance(model_version, str)
        or not model_version.strip()
    ):
        raise EvidenceRunError("Forecast manifest requires model_id and model_version.")
    training = manifest.get("training_instruments")
    calibration = manifest.get("calibration_instruments")
    threshold_selection = manifest.get("threshold_selection_instruments")
    if not isinstance(training, list) or not training:
        raise EvidenceRunError("Forecast manifest requires training_instruments provenance.")
    if (
        not isinstance(calibration, list)
        or not calibration
        or not isinstance(threshold_selection, list)
    ):
        raise EvidenceRunError(
            "Forecast manifest requires non-empty calibration_instruments "
            "and a threshold_selection_instruments list."
        )
    if (
        not isinstance(manifest.get("calibration_reference"), str)
        or not str(manifest["calibration_reference"]).strip()
    ):
        raise EvidenceRunError("Forecast manifest requires calibration_reference.")
    if threshold_selection and (
        not isinstance(manifest.get("threshold_selection_reference"), str)
        or not str(manifest["threshold_selection_reference"]).strip()
    ):
        raise EvidenceRunError(
            "A non-empty threshold_selection_instruments list requires "
            "threshold_selection_reference."
        )
    training_keys = {identity_key(row) for row in training if isinstance(row, Mapping)}
    calibration_keys = {identity_key(row) for row in calibration if isinstance(row, Mapping)}
    threshold_keys = {identity_key(row) for row in threshold_selection if isinstance(row, Mapping)}
    if (
        len(training_keys) != len(training)
        or len(calibration_keys) != len(calibration)
        or len(threshold_keys) != len(threshold_selection)
    ):
        raise EvidenceRunError(
            "Model provenance instrument lists contain malformed "
            "or duplicate identities."
        )
    if target_key in training_keys:
        raise EvidenceRunError("TOWNS/USDT must be excluded from fitting.")
    if target_key in calibration_keys:
        raise EvidenceRunError("TOWNS/USDT must be excluded from model calibration.")
    if target_key in threshold_keys:
        raise EvidenceRunError("TOWNS/USDT must be excluded from threshold selection.")
    for name in ("forecast_export_reference", "forecast_exported_by"):
        if not isinstance(manifest.get(name), str) or not str(manifest[name]).strip():
            raise EvidenceRunError(f"Forecast manifest requires {name}.")
    rows = manifest.get("forecasts")
    if not isinstance(rows, list):
        raise EvidenceRunError("Forecast manifest requires a forecasts array.")
    horizon_map = dict(DEFAULT_SURGE_HORIZONS)
    instruments = {
        key: candles[0].instrument
        for key, candles in candles_by_key.items()
        if candles
    }
    feature_candles = {
        key: {
            candle.close_time: candle
            for candle in candles
            if start_utc <= candle.close_time <= end_utc
        }
        for key, candles in candles_by_key.items()
    }
    result: dict[str, list[SurgeForecastObservation]] = {key: [] for key in cohort}
    seen: set[tuple[str, datetime, str]] = set()
    quote_exclusions: Counter[str] = Counter()
    now = datetime.now(UTC)
    for index, row in enumerate(rows):
        if not isinstance(row, Mapping) or not isinstance(row.get("identity"), Mapping):
            raise EvidenceRunError(f"forecasts[{index}] requires an identity object.")
        key = identity_key(row["identity"])
        if key not in cohort:
            raise EvidenceRunError(
                f"Forecast references an instrument outside the "
                f"approved cohort: {key}."
            )
        feature_time = parse_utc_datetime(
            row.get("feature_as_of_utc"),
            f"forecasts[{index}].feature_as_of_utc",
        )
        if not start_utc <= feature_time <= end_utc:
            raise EvidenceRunError("Forecast timestamp is outside the approved feature window.")
        horizon_name = row.get("horizon")
        if not isinstance(horizon_name, str) or horizon_name not in horizon_map:
            raise EvidenceRunError(f"Forecast has an unsupported horizon: {horizon_name!r}.")
        lookup = (key, feature_time, horizon_name)
        if lookup in seen:
            raise EvidenceRunError("Duplicate instrument/feature-time/horizon forecast.")
        seen.add(lookup)
        candle = feature_candles[key].get(feature_time)
        if candle is None:
            raise EvidenceRunError(
                "Forecast feature_as_of_utc does not match a completed candle close."
            )
        generated_at = parse_utc_datetime(
            row.get("generated_at_utc"), f"forecasts[{index}].generated_at_utc"
        )
        training_cutoff = parse_utc_datetime(
            row.get("training_data_cutoff_utc"),
            f"forecasts[{index}].training_data_cutoff_utc",
        )
        if generated_at < feature_time:
            raise EvidenceRunError("Forecast generated_at_utc cannot precede feature_as_of_utc.")
        if training_cutoff >= feature_time:
            raise EvidenceRunError(
                "training_data_cutoff_utc must strictly precede "
                "feature_as_of_utc."
            )
        if generated_at > now:
            raise EvidenceRunError("Forecast generated_at_utc cannot be in the future.")
        if row.get("calibrated") is not True:
            raise EvidenceRunError(
                "Every forecast used by this frozen threshold evaluation "
                "must be calibrated."
            )
        spread, quote_reason = forecast_quote_spread(row.get("spread_quote"), feature_time)
        if quote_reason is not None:
            quote_exclusions[quote_reason] += 1
        features = PredictionFeatures(
            instrument=instruments[key], timeframe=BASE_TIMEFRAME, as_of=feature_time,
            latest_close=candle.close, return_1=None, return_3=None, sma_5=None,
            sma_20=None, rsi_14=None, atr_14=None, realised_volatility_20=None,
            volume_ratio_20=None, spread_percent=spread, order_book_imbalance=None,
            trend_regime=TrendRegime.UNKNOWN, volatility_regime=VolatilityRegime.UNKNOWN,
            trend_strength=None, context_confidence=Decimal("0"), data_quality_score=Decimal("0"),
            additional_features={},
        )
        forecast = ModelForecast(
            horizon=PredictionHorizon(horizon_name, horizon_map[horizon_name]),
            generated_at=generated_at,
            training_data_cutoff=training_cutoff,
            surge_probability=decimal_value(row.get("surge_probability"), "surge_probability"),
            expected_return=decimal_value(row.get("expected_return"), "expected_return"),
            lower_return_bound=decimal_value(row.get("lower_return_bound"), "lower_return_bound"),
            upper_return_bound=decimal_value(row.get("upper_return_bound"), "upper_return_bound"),
            model_id=model_id, model_version=model_version, calibrated=row["calibrated"],
        )
        result[key].append(SurgeForecastObservation(features=features, forecast=forecast))

    expected: set[tuple[str, datetime, str]] = set()
    for key, by_time in feature_candles.items():
        for feature_time in by_time:
            for horizon_name in horizon_map:
                expected.add((key, feature_time, horizon_name))
    missing = expected - seen
    if missing:
        samples = sorted(
            f"{key} {time.isoformat()} {horizon}"
            for key, time, horizon in missing
        )[:5]
        raise EvidenceRunError(
            f"Forecast manifest is incomplete: {len(missing)} "
            f"exact scan/horizon rows missing; examples={samples}"
        )
    if seen - expected:
        raise EvidenceRunError("Forecast manifest contains rows outside the observed scan grid.")
    return (
        {
            key: tuple(
                sorted(
                    value,
                    key=lambda item: (
                        item.features.as_of,
                        item.forecast.horizon.name,
                    ),
                )
            )
            for key, value in result.items()
        },
        {
            "model_id": model_id,
            "model_version": model_version,
            "forecast_export_reference": manifest.get("forecast_export_reference"),
            "forecast_exported_by": manifest.get("forecast_exported_by"),
            "training_instrument_count": len(training_keys),
            "calibration_instrument_count": len(calibration_keys),
            "calibration_reference": manifest.get("calibration_reference"),
            "threshold_selection_instrument_count": len(threshold_keys),
            "threshold_selection_reference": manifest.get("threshold_selection_reference"),
            "target_excluded_from_training": True,
            "target_excluded_from_calibration": True,
            "target_excluded_from_threshold_selection": True,
            "forecast_rows": len(seen),
            "quote_exclusions": dict(quote_exclusions),
        },
    )


def candle_record(candle: Candle) -> dict[str, object]:
    return {
        "identity": {
            "exchange_id": candle.instrument.exchange_id,
            "market_type": candle.instrument.market_type,
            "product_type": candle.instrument.product_type,
            "symbol": candle.instrument.symbol,
        },
        "timeframe": candle.timeframe,
        "open_time_utc": candle.open_time.isoformat().replace("+00:00", "Z"),
        "close_time_utc": candle.close_time.isoformat().replace("+00:00", "Z"),
        "open": str(candle.open), "high": str(candle.high), "low": str(candle.low),
        "close": str(candle.close), "base_volume": str(candle.base_volume),
        "quote_volume": str(candle.quote_volume) if candle.quote_volume is not None else None,
        "trade_count": candle.trade_count,
    }


def json_value(value: object) -> object:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat().replace("+00:00", "Z")
    if isinstance(value, timedelta):
        return str(value.total_seconds())
    if is_dataclass(value):
        return {item.name: json_value(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Mapping):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list, set, frozenset)):
        return [json_value(item) for item in value]
    return value


def count_candle_gaps(candles: Sequence[Candle]) -> int:
    ordered = sorted(candles, key=lambda candle: candle.open_time)
    return sum(
        max(0, int((right.open_time - left.open_time).total_seconds() // 300) - 1)
        for left, right in zip(ordered, ordered[1:], strict=False)
    )


def restrict_cohort_window(
    cohort: SurgeCohortBuildResult, start_utc: datetime, end_utc: datetime,
) -> SurgeCohortBuildResult:
    rows = tuple(row for row in cohort.rows if start_utc <= row.feature_as_of <= end_utc)
    episode_times: dict[str, set[datetime]] = defaultdict(set)
    for row in rows:
        episode_times[row.q_episode_id].add(row.feature_as_of)
    episodes = tuple(
        replace(
            episode,
            start_feature_as_of=min(episode_times[episode.q_episode_id]),
            end_feature_as_of=max(episode_times[episode.q_episode_id]),
            feature_times=tuple(sorted(episode_times[episode.q_episode_id])),
        )
        for episode in cohort.episodes
        if episode.q_episode_id in episode_times
    )
    return SurgeCohortBuildResult(
        rows=rows, exclusions=cohort.exclusions, episodes=episodes, horizons=cohort.horizons,
    )


def safe_filename(symbol: str) -> str:
    return re.sub(r"[^A-Z0-9_-]", "_", symbol.upper()) + ".jsonl"


def render_markdown(summary: Mapping[str, object]) -> str:
    row_report = summary["row_level_report"]
    event_report = summary["event_level_report"]
    reference_case = summary["reference_case"]
    first_signal = reference_case["first_signal"]
    first_signal_time = (
        first_signal["feature_as_of"] if first_signal else "none"
    )
    first_signal_price = (
        first_signal["signal_price"] if first_signal else "unavailable"
    )
    lines = [
        "# TOWNS reference-case evaluation",
        "",
        f"Status: {summary['status']}",
        "",
        (
            "This report uses already-generated forecasts. It does not train, "
            "fit or calibrate a model."
        ),
        "",
        f"- Feature window: {summary['window']['start_utc']} to {summary['window']['end_utc']}",
        f"- Approved cohort size: {summary['cohort']['instrument_count']}",
        (
            f"- Model: {summary['forecast_provenance']['model_id']} / "
            f"{summary['forecast_provenance']['model_version']}"
        ),
        f"- TOWNS excluded from training/calibration/threshold selection: "
        f"{summary['forecast_provenance']['target_excluded_from_training']}/"
        f"{summary['forecast_provenance']['target_excluded_from_calibration']}/"
        f"{summary['forecast_provenance']['target_excluded_from_threshold_selection']}",
        f"- First TOWNS signal: {first_signal_time} at {first_signal_price}",
        "",
        "## Row-level metrics by horizon",
        "",
        (
            "| Horizon | Samples | Events | Early | Signals | Precision | Recall | "
            "False/full scan | False/symbol-day | Brier | ECE | EQ | CR | GB | "
            "MAE | Lead s | Entry cost/move | Drawdown | Naive precision | "
            "Naive recall | Naive after-cost | Buy/hold mean | Spread coverage | "
            "After-cost mean | Scans |"
        ),
        (
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
            "---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
            "---:|---:|---:|"
        ),
    ]
    for horizon, metrics in row_report["by_horizon"].items():
        lines.append(
            f"| {horizon} | {metrics['sample_count']} | {metrics['actual_surge_count']} | "
            f"{metrics['early_surge_count']} | {metrics['model_signal_count']} | "
            f"{metrics['precision']} | {metrics['recall']} | "
            f"{metrics['false_alarms_per_full_universe_scan']} | "
            f"{metrics['false_alarms_per_symbol_day']} | "
            f"{metrics['brier_score']} | {metrics['expected_calibration_error']} | "
            f"{metrics['mean_entry_low_quality']} | {metrics['mean_capture_ratio']} | "
            f"{metrics['mean_exit_giveback']} | {metrics['mean_maximum_adverse_excursion']} | "
            f"{metrics['median_lead_time_seconds']} | "
            f"{metrics['mean_entry_cost_fraction_of_move']} | "
            f"{metrics['sequential_signal_max_drawdown']} | "
            f"{metrics['naive_breakout_precision']} | {metrics['naive_breakout_recall']} | "
            f"{metrics['naive_breakout_after_cost_expectancy']} | "
            f"{metrics['buy_and_hold_after_cost_mean_return']} | "
            f"{metrics['selected_signal_spread_coverage']} | "
            f"{metrics['after_cost_expectancy_per_signal']} | "
            f"{row_report['complete_scans_by_horizon'].get(horizon, 0)} |"
        )
    lines.extend([
        "",
        "## Event-level Q-episode metrics",
        "",
        (
            "| Variant | Eligible events | Detected | Recall | False episodes | "
            "False/day | False/instrument-day | Budget | Meets | Complete days |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ])
    for variant, metrics in event_report["by_horizon_window"].items():
        lines.append(
            f"| {variant} | {metrics['eligible_early_event_count']} | "
            f"{metrics['detected_event_count']} | "
            f"{metrics['event_recall']} | {metrics['false_alert_episode_count']} | "
            f"{metrics['false_alert_episodes_per_complete_utc_day']} | "
            f"{metrics['false_alert_episodes_per_eligible_instrument_day']} | "
            f"{metrics['false_alert_budget']} | {metrics['meets_false_alert_budget']} | "
            f"{', '.join(metrics['complete_eligible_utc_days']) or 'none'} |"
        )
    lines.extend([
        "",
        "## TOWNS reference case",
        "",
        f"- Selected TOWNS model signals: {len(reference_case['selected_signals'])}",
        (
            "- Other symbols with a selected model signal: "
            f"{', '.join(reference_case['other_flagged_symbols']) or 'none'}"
        ),
        f"- All selected symbols: {', '.join(reference_case['flagged_symbols']) or 'none'}",
        "",
    ])
    for signal in reference_case["selected_signals"]:
        lines.append(
            f"- {signal['horizon']} at {signal['feature_as_of']}: base low "
            f"{signal['base_low']} ({signal['base_low_time']}), event high {signal['event_high']}, "
            f"entry {signal['effective_entry_price']}, exit {signal['effective_exit_price']}, "
            f"EQ {signal['entry_low_quality']}, CR {signal['capture_ratio']}, "
            f"GB {signal['exit_giveback']}, MAE {signal['maximum_adverse_excursion']}, "
            f"lead {signal['lead_time_seconds']} seconds."
        )
    lines.extend([
        "",
        "## Frozen evaluator configuration",
        "",
        f"- Configuration: {summary['evaluation_config']}",
        "",
        "## Coverage and limitations",
        "",
        f"- Quote exclusions: {summary['forecast_provenance']['quote_exclusions']}",
        f"- Candle gaps by instrument: {summary['data_quality']['candle_gaps_by_instrument']}",
        f"- Conditional cohort exclusions: {event_report['exclusions']}",
        f"- Row-level evaluator exclusions: {row_report['exclusions']}",
        "- False-alert classes by horizon/window are in the machine-readable report.",
        "- Missing spreads remain unavailable, not zero-cost fills.",
        (
            "- After-cost aggregate metrics are withheld when selected-signal "
            "execution evidence is incomplete."
        ),
        "- One reference case is N=1 evidence, not a market-performance estimate.",
        (
            "- No training, registry access, owner stores, private APIs, "
            "promotion or live orders were used."
        ),
        "",
    ])
    return "\n".join(lines)


async def fetch_public_candles(
    instruments: Sequence[Instrument],
    *,
    fetch_start: datetime,
    fetch_end: datetime,
    permit: AuthorizationPermit | None = None,
) -> tuple[dict[str, tuple[Candle, ...]], dict[str, str]]:
    try:
        _require_run_permit(
            permit,
            instrument_keys=tuple(instrument_key(item) for item in instruments),
            fetch_start_utc=fetch_start,
            fetch_end_utc=fetch_end,
        )
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    config = MarketIntelligenceConfig(
        rest_base_url=BINANCE_PUBLIC_REST, request_timeout_seconds=20.0,
        max_retries=3, retry_backoff_seconds=1.0,
        max_concurrent_requests=5, requests_per_second=5.0,
    )
    adapter = BinanceSpotAdapter(config)
    try:
        async def fetch_one(
            instrument: Instrument,
        ) -> tuple[str, tuple[Candle, ...] | None, str | None]:
            key = instrument_key(instrument)
            try:
                try:
                    _require_run_permit(permit)
                except EvidenceAuthorizationError as exc:
                    raise EvidenceRunError(str(exc)) from exc
                values = tuple(await adapter.get_ohlcv(
                    instrument,
                    BASE_TIMEFRAME,
                    start_time=fetch_start,
                    end_time=fetch_end,
                    limit=1000,
                ))
                try:
                    _require_run_permit(permit)
                except EvidenceAuthorizationError as exc:
                    raise EvidenceRunError(str(exc)) from exc
                if not values:
                    return key, None, "no_candles_returned"
                if any(
                    candle.instrument != instrument
                    or candle.timeframe != BASE_TIMEFRAME
                    for candle in values
                ):
                    return key, None, "instrument_or_timeframe_mismatch"
                ordered = tuple(sorted(values, key=lambda candle: candle.open_time))
                if len({candle.open_time for candle in ordered}) != len(ordered):
                    return key, None, "duplicate_candle_open_time"
                return key, ordered, None
            except EvidenceRunError:
                raise
            except Exception as exc:
                return key, None, f"{type(exc).__name__}: {exc}"

        results = await asyncio.gather(*(fetch_one(item) for item in instruments))
        try:
            _require_run_permit(permit)
        except EvidenceAuthorizationError as exc:
            raise EvidenceRunError(str(exc)) from exc
        found: dict[str, tuple[Candle, ...]] = {}
        failures: dict[str, str] = {}
        for key, candles, error in results:
            if candles is None:
                failures[key] = error or "fetch_failed"
            else:
                found[key] = candles
        return found, failures
    finally:
        await adapter.close()


def create_output_directory(
    repo_root: Path,
    *,
    start_utc: datetime,
    end_utc: datetime,
    digest: str,
    permit: AuthorizationPermit | None = None,
) -> Path:
    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    if permit is None:
        raise EvidenceRunError("A one-shot authorization permit is required for output.")
    if (
        start_utc.tzinfo is None
        or start_utc.utcoffset() is None
        or start_utc.astimezone(UTC) != permit.context.start_utc
        or end_utc.tzinfo is None
        or end_utc.utcoffset() is None
        or end_utc.astimezone(UTC) != permit.context.end_utc
        or digest != permit.context.cohort_manifest_sha256
    ):
        raise EvidenceRunError("Output path scope differs from the signed task authorization.")
    data_root = repo_root / "data"
    research_root = data_root / "research"
    for path in (data_root, research_root):
        if path.is_symlink():
            raise EvidenceRunError("Refusing a symlink in data/research output path.")
    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    research_root.mkdir(parents=True, exist_ok=True)
    case_root = research_root / "towns-case"
    runs_root = case_root / "runs"
    for path in (case_root, runs_root):
        if path.is_symlink():
            raise EvidenceRunError("Refusing a symlink in TOWNS output path.")
    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    runs_root.mkdir(parents=True, exist_ok=True)
    label = f"{start_utc.strftime('%Y%m%dT%H%MZ')}_{end_utc.strftime('%Y%m%dT%H%MZ')}_{digest[:10]}"
    output = runs_root / label
    if output.exists():
        raise EvidenceRunError(f"Refusing to overwrite existing output: {output}")
    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    output.mkdir()
    return output


async def run_towns_case(
    *, start_utc: datetime, end_utc: datetime,
    cohort_manifest_path: str | Path, forecast_manifest_path: str | Path,
    max_symbols: int = 100, repo_root: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Path:
    # Caller-supplied environment values remain compatibility-only and are
    # never accepted as an authorization source.
    _ = environ
    try:
        _check_emergency_stop()
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    root = (repo_root or Path(__file__).resolve().parents[2]).resolve()
    if start_utc.tzinfo is None or start_utc.utcoffset() is None:
        raise EvidenceRunError("start_utc must include an explicit timezone.")
    if end_utc.tzinfo is None or end_utc.utcoffset() is None:
        raise EvidenceRunError("end_utc must include an explicit timezone.")
    start, end = start_utc.astimezone(UTC), end_utc.astimezone(UTC)
    if start >= end or end - start > MAX_FEATURE_WINDOW:
        raise EvidenceRunError("Feature window must be positive and no longer than 24 hours.")
    for name, value in (("start_utc", start), ("end_utc", end)):
        if int(value.timestamp() * 1000) % 300_000 != 299_999:
            raise EvidenceRunError(f"{name} must be an exact completed 5m candle-close timestamp.")
    if end + timedelta(hours=24, minutes=5) > datetime.now(UTC):
        raise EvidenceRunError(
            "End timestamp is too recent for a fully completed "
            "24h outcome horizon."
        )
    if isinstance(max_symbols, bool) or not 1 <= max_symbols <= MAX_SYMBOLS:
        raise EvidenceRunError(f"max_symbols must be between 1 and {MAX_SYMBOLS}.")

    try:
        authorization_context = _begin_evidence_authorization(
            repo_root=root,
            case_id="towns-case",
            start_utc=start,
            end_utc=end,
            max_symbols=max_symbols,
        )
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    cohort_path = research_path(
        cohort_manifest_path, root, "cohort_manifest",
        authorization_context=authorization_context,
    )
    forecast_path = research_path(
        forecast_manifest_path, root, "forecast_manifest",
        authorization_context=authorization_context,
    )
    cohort_manifest, cohort_digest = load_json(
        cohort_path, "cohort_manifest", authorization_context=authorization_context,
    )
    forecast_manifest, forecast_digest = load_json(
        forecast_path, "forecast_manifest", authorization_context=authorization_context,
    )
    fetch_start = start - QUIET_BASE_DURATION - BAR_DURATION + timedelta(milliseconds=1)
    fetch_end = end + timedelta(hours=24) + BAR_DURATION
    cohort, target_key = validate_cohort_manifest(
        cohort_manifest, start_utc=start, end_utc=end,
        fetch_start=fetch_start, fetch_end=fetch_end, max_symbols=max_symbols,
    )
    try:
        permit = _finalize_evidence_authorization(
            authorization_context,
            cohort_manifest_sha256=cohort_digest,
            forecast_manifest_sha256=forecast_digest,
        )
        permit = _bind_authorized_run_scope(
            permit,
            instrument_keys=tuple(sorted(cohort)),
            fetch_start_utc=fetch_start,
            fetch_end_utc=fetch_end,
        )
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc

    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    discovery = BinanceSpotAdapter(MarketIntelligenceConfig(
        rest_base_url=BINANCE_PUBLIC_REST, request_timeout_seconds=20.0,
        max_retries=3, retry_backoff_seconds=1.0,
        max_concurrent_requests=5, requests_per_second=5.0,
    ))
    try:
        try:
            _require_run_permit(permit)
        except EvidenceAuthorizationError as exc:
            raise EvidenceRunError(str(exc)) from exc
        discovered = tuple(await discovery.list_instruments("crypto"))
        try:
            _require_run_permit(permit)
        except EvidenceAuthorizationError as exc:
            raise EvidenceRunError(str(exc)) from exc
    finally:
        await discovery.close()
    by_key = {instrument_key(item): item for item in discovered}
    missing = sorted(set(cohort) - set(by_key))
    if missing:
        raise EvidenceRunError(
            "Approved identities are not returned by Binance Spot "
            "exchangeInfo: " + ", ".join(missing[:10])
        )
    instruments = tuple(
        replace(
            by_key[key],
            price_increment=cohort[key]["symbol_rules"]["price_increment"],
            quantity_increment=cohort[key]["symbol_rules"]["quantity_increment"],
            min_quantity=cohort[key]["symbol_rules"]["min_quantity"],
            min_notional=cohort[key]["symbol_rules"]["min_notional"],
        )
        for key in sorted(cohort)
    )
    cohort_instruments = {instrument_key(item): item for item in instruments}
    candles_by_key, fetch_failures = await fetch_public_candles(
        instruments, fetch_start=fetch_start, fetch_end=fetch_end, permit=permit,
    )
    if fetch_failures:
        output = create_output_directory(
            root, start_utc=start, end_utc=end, digest=cohort_digest, permit=permit,
        )
        try:
            _require_run_permit(permit)
        except EvidenceAuthorizationError as exc:
            raise EvidenceRunError(str(exc)) from exc
        (output / "preflight-failure.json").write_text(
            json.dumps({
                "status": "INCOMPLETE_PUBLIC_CANDLE_FETCH",
                "failures": fetch_failures,
                "cohort_manifest_sha256": cohort_digest,
                "forecast_manifest_sha256": forecast_digest,
            }, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        raise EvidenceRunError(
            f"Public candle fetch failed for {len(fetch_failures)} "
            f"approved instruments; see {output}"
        )

    forecasts_by_key, forecast_metadata = load_forecast_manifest(
        forecast_manifest, cohort=cohort, candles_by_key=candles_by_key,
        start_utc=start, end_utc=end, target_key=target_key,
    )
    series = tuple(
        SurgeSymbolSeries(
            instrument=cohort_instruments[key], timeframe=BASE_TIMEFRAME,
            candles=candles_by_key[key], forecasts=forecasts_by_key[key],
            unseen_instrument=(key == target_key),
        )
        for key in sorted(cohort)
    )
    gaps = {key: count_candle_gaps(candles_by_key[key]) for key in sorted(cohort)}
    scan_only_series = tuple(
        SurgeSymbolSeries(
            instrument=item.instrument, timeframe=item.timeframe,
            candles=tuple(candle for candle in item.candles if candle.close_time <= end),
            forecasts=item.forecasts, unseen_instrument=item.unseen_instrument,
        )
        for item in series
    )
    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    evaluation_config = SurgeEvaluationConfig()
    row_report = evaluate_surge_universe(series, config=evaluation_config)
    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    unavailable_selected_signals = [
        {
            "identity": cohort[row.instrument_key]["identity"],
            "feature_as_of_utc": row.feature_as_of,
            "horizon": row.horizon,
            "execution_unavailable_reason": row.execution_unavailable_reason,
        }
        for row in row_report.observations
        if row.model_signal and row.execution_unavailable_reason is not None
    ]
    if unavailable_selected_signals:
        output = create_output_directory(
            root, start_utc=start, end_utc=end, digest=cohort_digest, permit=permit,
        )
        failure = {
            "status": "INCOMPLETE_SELECTED_SIGNAL_EXECUTION_EVIDENCE",
            "reason": (
                "A selected model signal lacks accepted point-in-time spread "
                "or historical filter execution support; no performance "
                "metrics are emitted."
            ),
            "unavailable_selected_signals": unavailable_selected_signals,
            "cohort_manifest_sha256": cohort_digest,
            "forecast_manifest_sha256": forecast_digest,
        }
        try:
            _require_run_permit(permit)
        except EvidenceAuthorizationError as exc:
            raise EvidenceRunError(str(exc)) from exc
        (output / "preflight-failure.json").write_text(
            json.dumps(json_value(failure), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        raise EvidenceRunError(
            f"{len(unavailable_selected_signals)} selected signals lack "
            f"execution evidence; no metrics emitted (see {output})."
        )
    horizon_order = {
        name: index for index, (name, _duration) in enumerate(DEFAULT_SURGE_HORIZONS)
    }
    target_signals = sorted(
        (
            row for row in row_report.observations
            if row.symbol.upper() == TARGET_SYMBOL and row.model_signal
        ),
        key=lambda row: (row.feature_as_of, horizon_order[row.horizon]),
    )
    flagged_symbols = sorted(
        row.symbol.upper()
        for row in row_report.observations
        if row.model_signal
    )
    reference_case = {
        "symbol": TARGET_SYMBOL,
        "first_signal": (
            target_signals[0]
            if target_signals
            else None
        ),
        "selected_signals": [
            {
                "horizon": row.horizon,
                "feature_as_of": row.feature_as_of,
                "signal_price": row.signal_price,
                "base_low": row.base_low,
                "base_high": row.base_high,
                "event_high": row.event_high,
                "base_low_time": row.base_low_time,
                "raw_entry_open": row.raw_entry_open,
                "effective_entry_price": row.effective_entry_price,
                "effective_exit_price": row.effective_exit_price,
                "entry_low_quality": row.entry_low_quality,
                "capture_ratio": row.capture_ratio,
                "exit_giveback": row.exit_giveback,
                "maximum_adverse_excursion": row.maximum_adverse_excursion,
                "lead_time_seconds": row.lead_time_seconds,
                "actual_surge": row.actual_surge,
                "early_surge": row.early_surge,
            }
            for row in target_signals
        ],
        "flagged_symbols": flagged_symbols,
        "other_flagged_symbols": [symbol for symbol in flagged_symbols if symbol != TARGET_SYMBOL],
    }
    all_cohort = build_surge_conditional_cohort(series, config=evaluation_config)
    window_cohort = restrict_cohort_window(all_cohort, start, end)
    split = split_surge_conditional_cohort(window_cohort.rows)
    split_counts: dict[str, int] = {}
    for partition in set(split.assignments.values()):
        split_counts[partition] = sum(
            1 for value in split.assignments.values() if value == partition
        )
    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    event_report = evaluate_surge_event_episodes(
        scan_only_series, window_cohort,
        tau_variants=default_surge_early_windows(window_cohort.horizons),
        config=evaluation_config,
    )
    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc

    output = create_output_directory(
        root, start_utc=start, end_utc=end, digest=cohort_digest, permit=permit,
    )
    candle_dir = output / "candles"
    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    candle_dir.mkdir()
    for key, values in candles_by_key.items():
        try:
            _require_run_permit(permit)
        except EvidenceAuthorizationError as exc:
            raise EvidenceRunError(str(exc)) from exc
        with (candle_dir / safe_filename(by_key[key].symbol)).open("w", encoding="utf-8") as handle:
            for candle in values:
                try:
                    _require_run_permit(permit)
                except EvidenceAuthorizationError as exc:
                    raise EvidenceRunError(str(exc)) from exc
                handle.write(json.dumps(candle_record(candle), sort_keys=True) + "\n")

    summary: dict[str, object] = {
        "schema_version": MODULE_SCHEMA_VERSION,
        "status": "COMPLETE",
        "generated_at_utc": datetime.now(UTC),
        "evaluation_config": evaluation_config,
        "frozen_horizons": DEFAULT_SURGE_HORIZONS,
        "window": {"start_utc": start, "end_utc": end},
        "fetch_interval": {"start_utc": fetch_start, "end_utc": fetch_end},
        "cohort": {
            "instrument_count": len(instruments), "target_in_cohort": target_key in cohort,
            "approved_instruments_and_historical_rules": [cohort[key] for key in sorted(cohort)],
            "manifest_sha256": cohort_digest,
            "approval_reference": cohort_manifest.get("approval_reference"),
        },
        "forecast_provenance": {
            **forecast_metadata, "manifest_sha256": forecast_digest,
            "training_instruments": forecast_manifest.get("training_instruments"),
            "calibration_instruments": forecast_manifest.get("calibration_instruments"),
            "calibration_reference": forecast_manifest.get("calibration_reference"),
            "threshold_selection_instruments": forecast_manifest.get(
                "threshold_selection_instruments"
            ),
            "threshold_selection_reference": forecast_manifest.get("threshold_selection_reference"),
        },
        "data_quality": {
            "candles_by_instrument": {key: len(values) for key, values in candles_by_key.items()},
            "candle_gaps_by_instrument": gaps,
            "source": BINANCE_PUBLIC_REST, "timeframe": BASE_TIMEFRAME,
        },
        "row_level_report": row_report,
        "conditional_cohort": {
            "row_count": len(window_cohort.rows), "episode_count": len(window_cohort.episodes),
            "exclusions": window_cohort.exclusions,
            "split_assignments": split.assignments, "split_counts": split_counts,
            "train_cutoffs_by_horizon": split.train_cutoffs_by_horizon,
            "calibration_cutoffs_by_horizon": split.calibration_cutoffs_by_horizon,
            "validation_cutoffs_by_horizon": split.validation_cutoffs_by_horizon,
            "split_exclusions": split.exclusions,
        },
        "reference_case": reference_case,
        "event_level_report": event_report,
    }
    serialised = json_value(summary)
    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    (output / "summary.json").write_text(
        json.dumps(serialised, indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    try:
        _require_run_permit(permit)
    except EvidenceAuthorizationError as exc:
        raise EvidenceRunError(str(exc)) from exc
    (output / "summary.md").write_text(render_markdown(serialised), encoding="utf-8")
    return output


def parse_arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("towns-case",))
    parser.add_argument(
        "--start-utc",
        required=True,
        help="First feature candle close timestamp (ISO-8601).",
    )
    parser.add_argument(
        "--end-utc",
        required=True,
        help="Last feature candle close timestamp (ISO-8601).",
    )
    parser.add_argument(
        "--cohort-manifest",
        required=True,
        help="Approved JSON under data/research/.",
    )
    parser.add_argument(
        "--forecast-manifest",
        required=True,
        help="Precomputed forecast JSON under data/research/.",
    )
    parser.add_argument(
        "--max-symbols",
        type=int,
        default=100,
        help="Maximum approved instruments (1-250).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    try:
        _check_emergency_stop()
        args = parse_arguments(sys.argv[1:] if argv is None else argv)
        output = asyncio.run(run_towns_case(
            start_utc=parse_utc_datetime(args.start_utc, "start-utc"),
            end_utc=parse_utc_datetime(args.end_utc, "end-utc"),
            cohort_manifest_path=args.cohort_manifest,
            forecast_manifest_path=args.forecast_manifest,
            max_symbols=args.max_symbols,
            environ=os.environ,
        ))
        print("EVIDENCE_STATUS=COMPLETE")
        print(f"EVIDENCE_OUTPUT={output}")
        return 0
    except (EvidenceRunError, EvidenceAuthorizationError) as exc:
        print(f"EVIDENCE_STATUS=BLOCKED: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"EVIDENCE_STATUS=ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
