from __future__ import annotations

import asyncio
import json
import logging
import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from crypto_trader.ai_prediction_decision import (
    AIPredictionDecisionModule,
    DecisionPolicy,
    ModelForecast,
    PredictionConfig,
    PredictionFeatures,
    PredictionHorizon,
    RiskLimits,
    TradeDecision,
)
from crypto_trader.corporate_actions import (
    CorporateActionCatalogue,
    CorporateActionCoverage,
    CorporateActionDiagnostics,
    CorporateActionEvent,
    CorporateActionWindowRejected,
)
from crypto_trader.foundation import (
    ApplicationLogBufferHandler,
    AppSettings,
    Instrument,
    MarketTicker,
    OrderRequest,
    OrderSide,
    OrderStatus,
    TradeDirection,
)
from crypto_trader.learning_application import (
    _BASE_MISSINGNESS_FEATURE_NAMES,
    _LINEAR_FEATURE_NAMES,
    ApplicationDecisionRecord,
    ApplicationRunStore,
    ApplicationRuntimeConfig,
    ForecastEvaluationExample,
    ForecastEvaluator,
    HistoricalOutcomeLabeler,
    IncompleteOutcomeWindowError,
    InvalidEvaluationDataError,
    InvalidTrainingDataError,
    LabelledTrainingExample,
    LearningApplicationError,
    LearningApplicationModule,
    LinearModelArtifact,
    LinearModelTrainer,
    LinearModelTrainingConfig,
    LinearPredictionModel,
    LocalApplicationOrchestrator,
    LocalApplicationRuntime,
    LocalDashboardServer,
    ModelPromotionPolicy,
    ModelPromotionRejectedError,
    ModelTrainingRuntimeConfig,
    OutcomeLabel,
    RegistryPredictionModel,
    SQLiteModelRegistry,
    TemporalDatasetSplitter,
    WalkForwardSplit,
    _estimate_round_trip_cost,
    _ExecutionMarketDataSource,
    _model_feature_vector,
    _protection_intent_state_key,
    _runtime_prediction_config,
    _send_dashboard_http_response,
    _training_summary_compatibility,
)
from crypto_trader.market_intelligence import (
    Candle,
    CandleBackfillResult,
    DataQualityReport,
    MarketAnalysis,
    MarketContext,
    MarketDataQualityValidator,
    MarketFeatureEngine,
    MarketFeatureSet,
    MarketInactivityInterval,
    TrendRegime,
    VolatilityRegime,
)
from crypto_trader.trading_execution import (
    PaperExecutionConfig,
    TradingExecutionModule,
)

BASE = datetime(2026, 1, 1, tzinfo=UTC)
HORIZON_1M = PredictionHorizon("1m", timedelta(minutes=1))
HORIZON_5M = PredictionHorizon("5m", timedelta(minutes=5))
HORIZON_90M = PredictionHorizon("90m", timedelta(minutes=90))


def test_training_summary_compatibility_marks_legacy_versions_outdated() -> None:
    summary = {
        "surge_label_version": 4,
        "feature_schema_version": 3,
        "market_feature_definition_version": 12,
        "calibration_method_version": 3,
        "outcome_sampling_method_version": 5,
        "model_candidate_evaluation_version": 2,
        "corporate_action_catalogue": None,
        "corporate_action_exclusions": None,
    }

    compatibility = _training_summary_compatibility(summary)

    assert compatibility["status"] == "outdated"
    assert compatibility["compatible"] is False
    assert compatibility["stored_versions"]["surge_label_version"] == 4
    assert compatibility["stored_versions"]["market_feature_definition_version"] == 12
    assert compatibility["stored_versions"]["model_candidate_evaluation_version"] == 2
    assert compatibility["version_mismatches"] == [
        {
            "field": "surge_label_version",
            "expected": 5,
            "actual": 4,
        },
        {
            "field": "market_feature_definition_version",
            "expected": 13,
            "actual": 12,
        },
        {
            "field": "outcome_sampling_method_version",
            "expected": 6,
            "actual": 5,
        },
        {
            "field": "model_candidate_evaluation_version",
            "expected": 3,
            "actual": 2,
        },
    ]
    assert "corporate_action_provenance_missing" in compatibility["reasons"]
    assert "corporate_action_exclusion_diagnostics_missing" in compatibility["reasons"]
    assert "profitability" in compatibility["note"]


def test_training_summary_compatibility_requires_provenance_for_current_schema() -> None:
    summary = {
        "surge_label_version": 5,
        "feature_schema_version": 3,
        "market_feature_definition_version": 13,
        "calibration_method_version": 3,
        "outcome_sampling_method_version": 6,
        "model_candidate_evaluation_version": 3,
        "corporate_action_catalogue": {
            "version": "unconfigured-no-verified-coverage",
            "coverage_record_count": 0,
        },
        "corporate_action_exclusions": {"total_exclusions": 0},
    }

    compatibility = _training_summary_compatibility(summary)

    assert compatibility["status"] == "current"
    assert compatibility["compatible"] is True
    assert compatibility["version_mismatches"] == []
    assert compatibility["corporate_action_provenance_available"] is True
    assert compatibility["corporate_action_exclusion_diagnostics_available"] is True


def test_training_summary_compatibility_marks_missing_fields_unverified() -> None:
    compatibility = _training_summary_compatibility({"surge_label_version": 5})

    assert compatibility["status"] == "unverified"
    assert compatibility["compatible"] is False
    assert "feature_schema_version" in compatibility["missing_version_fields"]
    assert "corporate_action_provenance_missing" in compatibility["reasons"]


def instrument() -> Instrument:
    return Instrument(
        exchange_id="binance",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        product_type="spot",
        supports_long=True,
        supports_short=False,
    )


def _test_corporate_action_catalogue(
    *selected: Instrument,
) -> CorporateActionCatalogue:
    """Explicit, fixture-only proof of complete empty event history."""
    test_instruments = {instrument(), *selected}
    test_instruments.add(Instrument(
        exchange_id="other",
        symbol="ETH/USDT",
        base_asset="ETH",
        quote_asset="USDT",
    ))
    for prefix, count in (
        ("ALT", 100),
        ("PAR", 20),
        ("COIN", 30),
        ("WFCOIN", 30),
    ):
        for index in range(count):
            symbol = f"{prefix}{index:03d}/USDT" if prefix in {"ALT", "PAR"} else (
                f"{prefix}{index}/USDT"
            )
            base = symbol.split("/", maxsplit=1)[0]
            test_instruments.add(Instrument(
                exchange_id="binance",
                symbol=symbol,
                base_asset=base,
                quote_asset="USDT",
            ))
    coverage = tuple(
        CorporateActionCoverage(
            exchange_id=item.exchange_id,
            market_type=item.market_type,
            product_type=item.product_type,
            symbol=item.symbol,
            coverage_start=BASE - timedelta(days=365),
            coverage_end=BASE + timedelta(days=3650),
            complete=True,
            retrieved_at=BASE,
            verified_at=BASE,
            valid_until=BASE + timedelta(days=3650),
            source_url="https://www.binance.com/en/support/announcement",
        )
        for item in sorted(
            test_instruments,
            key=lambda value: (
                value.exchange_id,
                value.market_type,
                value.product_type,
                value.symbol,
            ),
        )
    )
    return CorporateActionCatalogue(
        version="pytest-complete-empty-events-v1",
        generated_at=BASE,
        coverage=coverage,
    )


def _test_labeler(*args: Any, **kwargs: Any) -> HistoricalOutcomeLabeler:
    options: dict[str, Any] = dict(kwargs)
    options.setdefault("corporate_action_catalogue", _test_corporate_action_catalogue())
    return HistoricalOutcomeLabeler(*args, **options)


def _test_learning_module(*args: Any, **kwargs: Any) -> LearningApplicationModule:
    options: dict[str, Any] = dict(kwargs)
    outcome_labeler = options.get("outcome_labeler")
    if isinstance(outcome_labeler, HistoricalOutcomeLabeler):
        catalogue = outcome_labeler.corporate_action_catalogue
    else:
        catalogue = options.get("corporate_action_catalogue")
        if not isinstance(catalogue, CorporateActionCatalogue):
            catalogue = _test_corporate_action_catalogue()
    options.setdefault("corporate_action_catalogue", catalogue)
    return LearningApplicationModule(*args, **options)


def candle(
    index: int,
    close: str = "100",
    high: str | None = None,
    low: str | None = None,
    *,
    selected_instrument: Instrument | None = None,
    timeframe: str = "1m",
) -> Candle:
    price = Decimal(close)
    duration = timedelta(minutes=5) if timeframe == "5m" else timedelta(minutes=1)
    default_range = Decimal("0.2") if timeframe == "5m" else Decimal("1")
    opened = BASE + (duration * index)
    return Candle(
        instrument=selected_instrument or instrument(),
        timeframe=timeframe,
        open_time=opened,
        close_time=opened + duration - timedelta(milliseconds=1),
        open=price,
        high=Decimal(high) if high is not None else price + default_range,
        low=Decimal(low) if low is not None else price - default_range,
        close=price,
        base_volume=Decimal("10"),
    )


def analysis_for(
    selected: Candle,
    *,
    additional_features: dict[str, Decimal | None] | None = None,
) -> MarketAnalysis:
    market_instrument = selected.instrument
    features = MarketFeatureSet(
        instrument=market_instrument,
        timeframe=selected.timeframe,
        as_of=selected.close_time,
        latest_close=selected.close,
        return_1=Decimal("0.001"),
        return_3=Decimal("0.002"),
        sma_5=Decimal("100"),
        sma_20=Decimal("99"),
        rsi_14=Decimal("55"),
        atr_14=Decimal("1"),
        realised_volatility_20=Decimal("0.01"),
        volume_ratio_20=Decimal("1.2"),
        additional_features=additional_features or {},
    )
    context = MarketContext(
        instrument=market_instrument,
        timeframe=selected.timeframe,
        as_of=selected.close_time,
        trend_regime=TrendRegime.BULLISH,
        volatility_regime=VolatilityRegime.NORMAL,
        trend_strength=Decimal("0.01"),
        confidence=Decimal("0.9"),
    )
    quality = DataQualityReport(
        instrument=market_instrument,
        timeframe=selected.timeframe,
        record_count=100,
        missing_intervals=0,
        duplicate_timestamps=0,
        out_of_order_records=0,
        score=Decimal("100"),
        is_valid=True,
        issues=(),
    )
    return MarketAnalysis(
        instrument=market_instrument,
        timeframe=selected.timeframe,
        quality=quality,
        features=features,
        context=context,
    )


def labelled_example(
    index: int,
    *,
    horizon: PredictionHorizon = HORIZON_90M,
) -> LabelledTrainingExample:
    as_of = BASE + timedelta(hours=index)
    selected = instrument()
    features = PredictionFeatures(
        instrument=selected,
        timeframe="1m",
        as_of=as_of,
        latest_close=Decimal("100"),
        return_1=Decimal("0.001"),
        return_3=Decimal("0.002"),
        sma_5=Decimal("100"),
        sma_20=Decimal("99"),
        rsi_14=Decimal("55"),
        atr_14=Decimal("1"),
        realised_volatility_20=Decimal("0.01"),
        volume_ratio_20=Decimal("1.2"),
        spread_percent=Decimal("0.20"),
        order_book_imbalance=None,
        trend_regime=TrendRegime.BULLISH,
        volatility_regime=VolatilityRegime.NORMAL,
        trend_strength=Decimal("0.01"),
        context_confidence=Decimal("0.9"),
        data_quality_score=Decimal("100"),
    )
    outcome = OutcomeLabel(
        instrument=selected,
        timeframe="1m",
        horizon=horizon,
        feature_as_of=as_of,
        outcome_end_time=as_of + horizon.duration,
        entry_price=Decimal("100"),
        exit_price=Decimal("101"),
        realised_return=Decimal("0.01"),
        maximum_favourable_return=Decimal("0.02"),
        maximum_adverse_return=Decimal("-0.01"),
        direction=TradeDirection.LONG,
        is_surge=False,
    )
    return LabelledTrainingExample(features=features, outcome=outcome)


def forecast_for(
    features: PredictionFeatures,
    *,
    generated_at: datetime | None = None,
    training_cutoff: datetime | None = None,
    surge_probability: Decimal = Decimal("0.8"),
    expected_return: Decimal = Decimal("0.06"),
    lower: Decimal = Decimal("0.04"),
    upper: Decimal = Decimal("0.08"),
    horizon: PredictionHorizon = HORIZON_1M,
) -> ModelForecast:
    return ModelForecast(
        horizon=horizon,
        generated_at=generated_at or features.as_of,
        training_data_cutoff=training_cutoff or features.as_of - timedelta(days=1),
        surge_probability=surge_probability,
        expected_return=expected_return,
        lower_return_bound=lower,
        upper_return_bound=upper,
        model_id="test",
        model_version="1",
        calibrated=True,
        forecast_schema_version=2,
    )


def test_outcome_labeler_uses_only_future_candles_and_computes_excursions() -> None:
    rows = (
        candle(0, "100", "101", "99"),
        replace(candle(1, "102", "103", "99"), open=Decimal("100")),
        candle(2, "107", "108", "105"),
        candle(3, "106", "107", "104"),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = _test_labeler().label(features, rows, HORIZON_1M)
    assert label.entry_price == Decimal("100")
    assert label.exit_price == Decimal("102")
    assert label.realised_return == Decimal("0.02")
    assert label.maximum_favourable_return == Decimal("0.03")
    assert label.maximum_adverse_return == Decimal("-0.01")
    assert label.direction is TradeDirection.LONG
    assert label.is_surge is False


def test_large_forward_excursion_is_labelled_as_surge_without_a_hard_cap() -> None:
    rows = (
        candle(0, "100", "101", "99"),
        replace(candle(1, "250", "260", "98"), open=Decimal("100")),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = _test_labeler(
        surge_excursion_threshold=Decimal("1.0"),
    ).label(features, rows, HORIZON_1M)
    assert label.realised_return == Decimal("1.5")
    assert label.maximum_favourable_return == Decimal("1.6")
    assert label.is_surge is True


def test_large_downward_move_is_not_labelled_as_a_surge() -> None:
    rows = (
        candle(0, "100", "101", "99"),
        replace(
            candle(1, "85", "100", "70"),
            open=Decimal("100"),
        ),
        candle(2, "80", "82", "75"),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = _test_labeler(
        surge_excursion_threshold=Decimal("0.05"),
    ).label(features, rows, HORIZON_1M)
    assert label.realised_return < Decimal("0")
    assert label.maximum_adverse_return < Decimal("-0.05")
    assert label.maximum_favourable_return < Decimal("0.05")
    assert label.is_surge is False


def test_early_surge_is_a_successful_target_hit_within_first_third_of_horizon() -> None:
    horizon = PredictionHorizon("3m", timedelta(minutes=3))
    rows = (
        candle(0, "100", "101", "99"),
        replace(
            candle(1, "102", "106", "99"),
            open=Decimal("100"),
        ),
        candle(2, "103", "104", "101"),
        candle(3, "104", "105", "102"),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = _test_labeler().label(features, rows, horizon)

    assert label.is_surge is True
    assert label.time_to_surge_seconds == Decimal("59.999")
    assert label.is_early_surge is True


def test_surge_reached_late_in_horizon_is_not_an_early_surge() -> None:
    horizon = PredictionHorizon("3m", timedelta(minutes=3))
    rows = (
        candle(0, "100", "101", "99"),
        candle(1, "101", "102", "99"),
        candle(2, "102", "103", "100"),
        replace(
            candle(3, "106", "107", "99"),
            open=Decimal("103"),
        ),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = _test_labeler().label(features, rows, horizon)

    assert label.is_surge is True
    assert label.time_to_surge_seconds == Decimal("179.999")
    assert label.is_early_surge is False


def test_surge_after_stop_is_neither_a_surge_nor_an_early_surge() -> None:
    horizon = PredictionHorizon("3m", timedelta(minutes=3))
    rows = (
        candle(0, "100", "101", "99"),
        replace(candle(1, "93", "106", "93"), open=Decimal("100")),
        candle(2, "105", "108", "100"),
        candle(3, "106", "108", "104"),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = _test_labeler().label(features, rows, horizon)

    assert label.is_surge is False
    assert label.time_to_surge_seconds is None
    assert label.is_early_surge is False


def test_labeler_characterization_preserves_surge_and_exit_semantics() -> None:
    horizon = PredictionHorizon("3m", timedelta(minutes=3))
    rows = (
        candle(0, "100", "101", "99"),
        replace(candle(1, "102", "106", "99"), open=Decimal("100")),
        candle(2, "103", "104", "101"),
        candle(3, "104", "105", "102"),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))

    label = _test_labeler().label(features, rows, horizon)

    assert (
        label.entry_price,
        label.exit_price,
        label.realised_return,
        label.maximum_favourable_return,
        label.maximum_adverse_return,
        label.strategy_realised_return,
        label.strategy_exit_reason,
        label.time_to_surge_seconds,
        label.is_early_surge,
    ) == (
        Decimal("100"),
        Decimal("104"),
        Decimal("0.04"),
        Decimal("0.06"),
        Decimal("-0.01"),
        Decimal("0.03"),
        "trailing-stop",
        Decimal("59.999"),
        True,
    )


def test_direction_deadband_labels_small_moves_as_no_trade() -> None:
    rows = (
        candle(0, "100"),
        replace(candle(1, "100.05"), open=Decimal("100")),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = _test_labeler(
        directional_deadband=Decimal("0.001"),
    ).label(features, rows, HORIZON_1M)
    assert label.direction is TradeDirection.NO_TRADE


def test_labeler_rejects_missing_anchor_timestamp() -> None:
    rows = (candle(0), candle(1))
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    mismatched = replace(features, as_of=features.as_of + timedelta(seconds=1))
    with pytest.raises(InvalidTrainingDataError, match="close time"):
        _test_labeler().label(mismatched, rows, HORIZON_1M)


def test_labeler_accepts_history_gap_outside_the_outcome_window() -> None:
    rows = (candle(0), candle(1), candle(3))
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))

    label = _test_labeler().label(features, rows, HORIZON_1M)

    assert label.exit_price == rows[1].close


def test_labeler_omits_outcome_windows_that_cross_a_gap() -> None:
    rows = (candle(0), candle(1), candle(3), candle(4))
    features = PredictionFeatures.from_analysis(analysis_for(rows[1]))

    with pytest.raises(IncompleteOutcomeWindowError, match="crosses"):
        _test_labeler().label(
            features,
            rows,
            PredictionHorizon("2m", timedelta(minutes=2)),
        )

    examples = _test_labeler().label_many(
        (features,),
        rows,
        PredictionHorizon("2m", timedelta(minutes=2)),
    )
    assert examples == ()


@pytest.mark.parametrize(
    ("timeframe", "opened", "closed"),
    (
        (
            "1w",
            datetime(2026, 1, 5, 0, 0, 0, 1_000, tzinfo=UTC),
            datetime(2026, 1, 12, tzinfo=UTC),
        ),
        (
            "1M",
            datetime(2026, 1, 1, 0, 0, 0, 1_000, tzinfo=UTC),
            datetime(2026, 2, 1, tzinfo=UTC),
        ),
    ),
)
def test_labeler_rejects_calendar_candle_millisecond_boundary_offset(
    timeframe: str,
    opened: datetime,
    closed: datetime,
) -> None:
    selected = instrument()
    malformed = Candle(
        instrument=selected,
        timeframe=timeframe,
        open_time=opened,
        close_time=closed,
        open=Decimal("100"),
        high=Decimal("101"),
        low=Decimal("99"),
        close=Decimal("100"),
        base_volume=Decimal("10"),
    )

    with pytest.raises(InvalidTrainingDataError, match="partial candles"):
        _test_labeler()._validate_history(
            selected,
            timeframe,
            (malformed,),
        )


def test_labeler_rejects_partial_candles_without_missing_intervals() -> None:
    first = candle(0)
    complete_gapless_rows = tuple(candle(index) for index in range(3))
    partial_row = replace(
        complete_gapless_rows[1],
        close_time=complete_gapless_rows[1].close_time - timedelta(seconds=30),
    )
    rows = (first, partial_row, complete_gapless_rows[2])
    features = PredictionFeatures.from_analysis(analysis_for(first))

    with pytest.raises(InvalidTrainingDataError, match="partial candles"):
        _test_labeler().label(features, rows, HORIZON_1M)


def test_labeler_rejects_unordered_history() -> None:
    rows = (candle(0), candle(2), candle(1))
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    with pytest.raises(InvalidTrainingDataError, match="invalid, duplicate, or unordered"):
        _test_labeler().label(features, rows, HORIZON_1M)


def test_labeler_rejects_instrument_mismatch() -> None:
    selected = instrument()
    other = Instrument(
        exchange_id="other",
        symbol="ETH/USDT",
        base_asset="ETH",
        quote_asset="USDT",
    )
    rows = (candle(0, selected_instrument=selected), candle(1, selected_instrument=selected))
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    mismatched_rows = (rows[0], candle(1, selected_instrument=other))
    with pytest.raises(InvalidTrainingDataError, match="invalid, duplicate, or unordered"):
        _test_labeler().label(features, mismatched_rows, HORIZON_1M)


def test_labeler_requires_full_forward_horizon() -> None:
    rows = (candle(0),)
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    with pytest.raises(IncompleteOutcomeWindowError):
        _test_labeler().label(features, rows, HORIZON_1M)


def test_label_many_omits_only_incomplete_trailing_horizons() -> None:
    app = _test_learning_module()
    rows = tuple(candle(index, str(100 + index)) for index in range(30))
    analyses = app.build_historical_analysis(instrument(), "1m", rows)
    labels = app.label_historical_examples(analyses, rows, HORIZON_1M)
    assert len(analyses) == 10
    assert len(labels) == 9
    assert labels[-1].features.as_of == rows[-2].close_time
    assert app.corporate_action_diagnostics.to_payload()["totals_by_reason"] == {
        "incomplete_forward_horizon": 1
    }


def test_historical_analysis_skips_only_feature_windows_crossing_gaps() -> None:
    app = _test_learning_module()
    rows = tuple(
        candle(index, str(100 + index))
        for index in range(60)
        if index != 30
    )

    analyses = app.build_historical_analysis(
        instrument(),
        "1m",
        rows,
        minimum_history_candles=21,
        maximum_feature_lookback_candles=21,
    )

    assert analyses
    assert all(item.quality.is_valid for item in analyses)
    assert any(item.features.as_of == rows[-1].close_time for item in analyses)
    assert app.corporate_action_diagnostics.to_payload()["totals_by_reason"][
        "missing_candle_interval"
    ] > 0


def test_historical_analysis_uses_a_bounded_lookback() -> None:
    app = _test_learning_module()
    rows = tuple(candle(index, str(100 + index)) for index in range(150))
    analyses = app.build_historical_analysis(
        instrument(),
        "1m",
        rows,
        minimum_history_candles=21,
        maximum_feature_lookback_candles=40,
    )
    assert len(analyses) == 130
    assert analyses[-1].features.as_of == rows[-1].close_time
    assert analyses[-1].features.latest_close == rows[-1].close


def test_historical_analysis_caps_snapshots_and_preserves_time_span() -> None:
    app = _test_learning_module()
    rows = tuple(candle(index, str(100 + index)) for index in range(150))

    analyses = app.build_historical_analysis(
        instrument(),
        "1m",
        rows,
        maximum_feature_snapshots=10,
    )

    assert len(analyses) == 10
    assert analyses[0].features.as_of == rows[20].close_time
    assert analyses[-1].features.as_of == rows[-1].close_time
    assert all(
        later.features.as_of > earlier.features.as_of
        for earlier, later in zip(analyses, analyses[1:], strict=False)
    )

    with pytest.raises(ValueError, match="snapshot count must be positive"):
        app.build_historical_analysis(
            instrument(),
            "1m",
            rows,
            maximum_feature_snapshots=0,
        )


def test_horizon_sampling_is_non_overlapping_and_bounded() -> None:
    app = _test_learning_module()
    rows = tuple(candle(index, str(100 + index)) for index in range(150))
    analyses = app.build_historical_analysis(
        instrument(),
        "1m",
        rows,
        maximum_feature_snapshots=40,
    )
    horizon = PredictionHorizon("10m", timedelta(minutes=10))

    sampled = app.sample_historical_analyses(
        analyses,
        horizon,
        maximum_count=5,
    )

    assert len(sampled) == 5
    assert sampled[0].features.as_of == analyses[0].features.as_of
    assert analyses[-1].features.as_of - sampled[-1].features.as_of < horizon.duration
    assert all(
        later.features.as_of - earlier.features.as_of >= horizon.duration
        for earlier, later in zip(sampled, sampled[1:], strict=False)
    )
    with pytest.raises(ValueError, match="count must be positive"):
        app.sample_historical_analyses(analyses, horizon, maximum_count=0)


def test_historical_analysis_rejects_partial_candles_without_missing_intervals() -> None:
    app = _test_learning_module()
    complete_rows = tuple(candle(index) for index in range(25))
    partial_last = replace(
        complete_rows[-1],
        close_time=complete_rows[-1].close_time - timedelta(seconds=30),
    )
    rows = (*complete_rows[:-1], partial_last)

    with pytest.raises(InvalidTrainingDataError, match="partial candles"):
        app.build_historical_analysis(instrument(), "1m", rows)


def test_historical_analysis_rejects_short_feature_lookback() -> None:
    app = _test_learning_module()
    with pytest.raises(ValueError, match="lookback cannot be shorter"):
        app.build_historical_analysis(
            instrument(),
            "1m",
            tuple(candle(index) for index in range(25)),
            minimum_history_candles=21,
            maximum_feature_lookback_candles=20,
        )


def test_walk_forward_split_is_chronological_and_purges_overlapping_labels() -> None:
    examples = tuple(labelled_example(index) for index in range(10))
    result = TemporalDatasetSplitter().split(
        examples,
        training_fraction=0.6,
        validation_fraction=0.2,
    )
    assert result.training
    assert result.validation
    assert result.test
    assert result.purged_training_count == 1
    assert result.purged_validation_count == 1
    assert max(item.features.as_of for item in result.training) < result.validation_start
    assert all(
        item.outcome.outcome_end_time < result.validation_start
        for item in result.training
    )
    assert all(
        item.outcome.outcome_end_time < result.test_start
        for item in result.validation
    )
    assert min(item.features.as_of for item in result.test) == result.test_start


def test_walk_forward_split_groups_same_timestamp_across_instruments() -> None:
    examples: list[LabelledTrainingExample] = []
    for index in range(10):
        examples.append(labelled_example(index))
        # A second instrument at the same timestamp remains in the same partition.
        original = examples[-1]
        other = Instrument(
            exchange_id="other",
            symbol="ETH/USDT",
            base_asset="ETH",
            quote_asset="USDT",
        )
        changed_features = replace(original.features, instrument=other)
        changed_outcome = OutcomeLabel(
            instrument=other,
            timeframe="1m",
            horizon=original.outcome.horizon,
            feature_as_of=original.outcome.feature_as_of,
            outcome_end_time=original.outcome.outcome_end_time,
            entry_price=original.outcome.entry_price,
            exit_price=original.outcome.exit_price,
            realised_return=original.outcome.realised_return,
            maximum_favourable_return=original.outcome.maximum_favourable_return,
            maximum_adverse_return=original.outcome.maximum_adverse_return,
            direction=original.outcome.direction,
            is_surge=original.outcome.is_surge,
        )
        examples.append(LabelledTrainingExample(changed_features, changed_outcome))
    result = TemporalDatasetSplitter().split(
        tuple(examples),
        training_fraction=0.6,
        validation_fraction=0.2,
    )
    assert result.training
    assert result.validation
    assert result.test


def test_walk_forward_split_rejects_duplicate_feature_timestamps() -> None:
    first = labelled_example(0)
    duplicates = (first, first, *tuple(labelled_example(i) for i in range(1, 6)))
    with pytest.raises(InvalidTrainingDataError, match="Duplicate feature timestamp"):
        TemporalDatasetSplitter().split(duplicates)


def test_walk_forward_split_rejects_different_horizons() -> None:
    examples = (
        labelled_example(0, horizon=HORIZON_1M),
        labelled_example(1, horizon=HORIZON_90M),
        *tuple(labelled_example(i) for i in range(2, 8)),
    )
    with pytest.raises(InvalidTrainingDataError, match="one prediction horizon"):
        TemporalDatasetSplitter().split(examples)


def test_walk_forward_split_rejects_insufficient_history() -> None:
    with pytest.raises(InvalidTrainingDataError, match="At least four"):
        TemporalDatasetSplitter().split(tuple(labelled_example(i) for i in range(3)))


def test_walk_forward_split_rejects_fractions_that_leave_empty_partition() -> None:
    with pytest.raises(InvalidTrainingDataError, match="empty validation or test"):
        TemporalDatasetSplitter().split(
            tuple(labelled_example(i) for i in range(4)),
            training_fraction=0.9,
            validation_fraction=0.05,
        )


def test_forecast_evaluator_reports_direction_surge_return_and_coverage_metrics() -> None:
    selected = candle(0)
    features = PredictionFeatures.from_analysis(analysis_for(selected))
    outcome = OutcomeLabel(
        instrument=features.instrument,
        timeframe=features.timeframe,
        horizon=HORIZON_1M,
        feature_as_of=features.as_of,
        outcome_end_time=features.as_of + timedelta(minutes=1),
        entry_price=Decimal("100"),
        exit_price=Decimal("106"),
        realised_return=Decimal("0.06"),
        maximum_favourable_return=Decimal("0.08"),
        maximum_adverse_return=Decimal("-0.01"),
        direction=TradeDirection.LONG,
        is_surge=True,
        time_to_surge_seconds=Decimal("10"),
    )
    example = ForecastEvaluationExample(
        features=features,
        forecast=forecast_for(features),
        outcome=outcome,
    )
    result = ForecastEvaluator().evaluate((example,))
    assert result.sample_count == 1
    assert result.surge_brier_score == Decimal("0.04")
    assert result.expected_return_mean_absolute_error == Decimal("0")
    assert result.prediction_interval_coverage == Decimal("1")
    assert result.surge_precision == Decimal("1")
    assert result.surge_recall == Decimal("1")
    assert result.surge_brier_skill_score is None
    assert result.surge_log_loss > Decimal("0")
    assert result.surge_positive_count == 1
    assert result.surge_negative_count == 0
    assert result.early_surge_positive_count == 1
    assert result.early_surge_prevalence == Decimal("1")
    assert result.early_surge_fraction_of_surges == Decimal("1")
    assert result.median_time_to_surge_seconds == Decimal("10")
    assert result.strategy_early_surge_count == 1
    assert result.strategy_early_surge_precision == Decimal("1")


def test_forecast_evaluator_reports_surge_brier_skill_against_training_prior() -> None:
    selected = candle(0)
    features = PredictionFeatures.from_analysis(analysis_for(selected))
    positive = OutcomeLabel(
        instrument=features.instrument,
        timeframe=features.timeframe,
        horizon=HORIZON_1M,
        feature_as_of=features.as_of,
        outcome_end_time=features.as_of + timedelta(minutes=1),
        entry_price=Decimal("100"),
        exit_price=Decimal("106"),
        realised_return=Decimal("0.06"),
        maximum_favourable_return=Decimal("0.08"),
        maximum_adverse_return=Decimal("-0.01"),
        direction=TradeDirection.LONG,
        is_surge=True,
    )
    negative = replace(
        positive,
        exit_price=Decimal("99"),
        realised_return=Decimal("-0.01"),
        maximum_favourable_return=Decimal("0.005"),
        maximum_adverse_return=Decimal("-0.02"),
        direction=TradeDirection.SHORT,
        is_surge=False,
    )
    base_forecast = forecast_for(features)
    positive_example = ForecastEvaluationExample(
        features,
        replace(base_forecast, surge_probability=Decimal("0.9")),
        positive,
    )
    negative_example = ForecastEvaluationExample(
        features,
        replace(base_forecast, surge_probability=Decimal("0.1")),
        negative,
    )
    result = ForecastEvaluator().evaluate(
        (positive_example, negative_example),
        surge_reference_probability=Decimal("0.5"),
    )
    assert result.surge_brier_skill_score is not None
    assert result.surge_brier_skill_score > Decimal("0.9")
    assert result.surge_average_precision == Decimal("1")
    assert result.surge_positive_count == 1
    assert result.surge_negative_count == 1

    tied_result = ForecastEvaluator().evaluate((
        replace(
            positive_example,
            forecast=replace(
                positive_example.forecast,
                surge_probability=Decimal("0.5"),
            ),
        ),
        replace(
            negative_example,
            forecast=replace(
                negative_example.forecast,
                surge_probability=Decimal("0.5"),
            ),
        ),
    ))
    assert tied_result.surge_average_precision == Decimal("0.5")

    reverse_ranked_result = ForecastEvaluator().evaluate((
        replace(
            positive_example,
            forecast=replace(
                positive_example.forecast,
                surge_probability=Decimal("0.1"),
            ),
        ),
        replace(
            negative_example,
            forecast=replace(
                negative_example.forecast,
                surge_probability=Decimal("0.9"),
            ),
        ),
    ))
    assert reverse_ranked_result.surge_average_precision == Decimal("0.5")

    single_class_result = ForecastEvaluator().evaluate((positive_example,))
    assert single_class_result.surge_average_precision is None
    negative_only_result = ForecastEvaluator().evaluate((negative_example,))
    assert negative_only_result.surge_average_precision is None

    tied_positive_example = replace(
        positive_example,
        forecast=replace(
            positive_example.forecast,
            surge_probability=Decimal("0.5"),
        ),
    )
    tied_negative_example = replace(
        negative_example,
        forecast=replace(
            negative_example.forecast,
            surge_probability=Decimal("0.5"),
        ),
    )
    low_negative_example = replace(
        negative_example,
        forecast=replace(
            negative_example.forecast,
            surge_probability=Decimal("0.1"),
        ),
    )
    grouped_ties_result = ForecastEvaluator().evaluate((
        positive_example,
        tied_positive_example,
        tied_negative_example,
        low_negative_example,
    ))
    permuted_grouped_ties_result = ForecastEvaluator().evaluate((
        positive_example,
        tied_negative_example,
        tied_positive_example,
        low_negative_example,
    ))
    expected_grouped_average_precision = Decimal(5) / Decimal(6)
    grouped_average_precision = grouped_ties_result.surge_average_precision
    permuted_average_precision = permuted_grouped_ties_result.surge_average_precision
    assert grouped_average_precision is not None
    assert permuted_average_precision == grouped_average_precision
    assert abs(
        grouped_average_precision - expected_grouped_average_precision
    ) < Decimal("1e-27")


def test_forecast_evaluator_uses_surge_probability_without_direction_head() -> None:
    selected = candle(0)
    features = PredictionFeatures.from_analysis(analysis_for(selected))
    outcome = OutcomeLabel(
        instrument=features.instrument,
        timeframe=features.timeframe,
        horizon=HORIZON_1M,
        feature_as_of=features.as_of,
        outcome_end_time=features.as_of + timedelta(minutes=1),
        entry_price=Decimal("100"),
        exit_price=Decimal("100"),
        realised_return=Decimal("0"),
        maximum_favourable_return=Decimal("0.01"),
        maximum_adverse_return=Decimal("-0.01"),
        direction=TradeDirection.NO_TRADE,
        is_surge=False,
    )
    forecast = forecast_for(
        features,

        surge_probability=Decimal("0.1"),
        expected_return=Decimal("0"),
        lower=Decimal("-0.01"),
        upper=Decimal("0.01"),
    )
    result = ForecastEvaluator().evaluate(
        (ForecastEvaluationExample(features, forecast, outcome),)
    )
    assert result.sample_count == 1
    assert result.surge_brier_score == Decimal("0.01")
    assert not hasattr(forecast, "probability_up")


def test_forecast_evaluator_rejects_training_cutoff_leakage() -> None:
    selected = candle(0)
    features = PredictionFeatures.from_analysis(analysis_for(selected))
    forecast = forecast_for(features, training_cutoff=features.as_of)
    outcome = OutcomeLabel(
        instrument=features.instrument,
        timeframe=features.timeframe,
        horizon=HORIZON_1M,
        feature_as_of=features.as_of,
        outcome_end_time=features.as_of + timedelta(minutes=1),
        entry_price=Decimal("100"),
        exit_price=Decimal("101"),
        realised_return=Decimal("0.01"),
        maximum_favourable_return=Decimal("0.02"),
        maximum_adverse_return=Decimal("-0.01"),
        direction=TradeDirection.LONG,
        is_surge=False,
    )
    with pytest.raises(InvalidEvaluationDataError, match="training cutoff"):
        ForecastEvaluationExample(features, forecast, outcome)


def test_forecast_evaluator_rejects_late_generated_forecast() -> None:
    selected = candle(0)
    features = PredictionFeatures.from_analysis(analysis_for(selected))
    forecast = forecast_for(features, generated_at=features.as_of + timedelta(seconds=10))
    outcome = OutcomeLabel(
        instrument=features.instrument,
        timeframe=features.timeframe,
        horizon=HORIZON_1M,
        feature_as_of=features.as_of,
        outcome_end_time=features.as_of + timedelta(minutes=1),
        entry_price=Decimal("100"),
        exit_price=Decimal("101"),
        realised_return=Decimal("0.01"),
        maximum_favourable_return=Decimal("0.02"),
        maximum_adverse_return=Decimal("-0.01"),
        direction=TradeDirection.LONG,
        is_surge=False,
    )
    example = ForecastEvaluationExample(features, forecast, outcome)
    with pytest.raises(InvalidEvaluationDataError, match="generated too late"):
        ForecastEvaluator().evaluate((example,))


def test_forecast_evaluator_rejects_mismatched_horizon() -> None:
    selected = candle(0)
    features = PredictionFeatures.from_analysis(analysis_for(selected))
    outcome = OutcomeLabel(
        instrument=features.instrument,
        timeframe=features.timeframe,
        horizon=HORIZON_90M,
        feature_as_of=features.as_of,
        outcome_end_time=features.as_of + timedelta(minutes=90),
        entry_price=Decimal("100"),
        exit_price=Decimal("101"),
        realised_return=Decimal("0.01"),
        maximum_favourable_return=Decimal("0.02"),
        maximum_adverse_return=Decimal("-0.01"),
        direction=TradeDirection.LONG,
        is_surge=False,
    )
    with pytest.raises(InvalidEvaluationDataError, match="horizons do not match"):
        ForecastEvaluationExample(features, forecast_for(features), outcome)


def test_forecast_evaluator_rejects_mixed_prediction_horizons() -> None:
    first_candle = candle(0)
    second_candle = candle(1)
    first_features = PredictionFeatures.from_analysis(analysis_for(first_candle))
    second_features = PredictionFeatures.from_analysis(analysis_for(second_candle))

    def example_for(
        features: PredictionFeatures,
        horizon: PredictionHorizon,
    ) -> ForecastEvaluationExample:
        outcome = OutcomeLabel(
            instrument=features.instrument,
            timeframe=features.timeframe,
            horizon=horizon,
            feature_as_of=features.as_of,
            outcome_end_time=features.as_of + horizon.duration,
            entry_price=Decimal("100"),
            exit_price=Decimal("101"),
            realised_return=Decimal("0.01"),
            maximum_favourable_return=Decimal("0.02"),
            maximum_adverse_return=Decimal("-0.01"),
            direction=TradeDirection.LONG,
            is_surge=False,
        )
        return ForecastEvaluationExample(
            features=features,
            forecast=forecast_for(features, horizon=horizon),
            outcome=outcome,
        )

    examples = (
        example_for(first_features, HORIZON_1M),
        example_for(second_features, HORIZON_90M),
    )
    with pytest.raises(InvalidEvaluationDataError, match="exactly one prediction horizon"):
        ForecastEvaluator().evaluate(examples)


def test_forecast_evaluator_rejects_empty_examples() -> None:
    with pytest.raises(InvalidEvaluationDataError, match="empty"):
        ForecastEvaluator().evaluate(())


class ApplicationTestClock:
    """Deterministic clock shared by the runtime, market adapter and paper ledger."""

    def __init__(self, current: datetime) -> None:
        self.current = current

    def now_utc(self) -> datetime:
        return self.current


class ApplicationFixtureRepository:
    """Read-only historical repository for scheduler tests."""

    def __init__(self, candles_by_symbol: dict[str, tuple[Candle, ...]]) -> None:
        self.candles_by_symbol = candles_by_symbol
        self.inactive_intervals: list[MarketInactivityInterval] = []

    async def save_inactive_interval(self, interval: MarketInactivityInterval) -> None:
        self.inactive_intervals.append(interval)

    async def get_inactive_intervals(
        self,
        selected: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> tuple[MarketInactivityInterval, ...]:
        return tuple(
            item for item in self.inactive_intervals
            if item.instrument == selected and item.timeframe == timeframe
            and (start_time is None or item.end_time > start_time)
            and (end_time is None or item.start_time < end_time)
        )

    async def get_candles(
        self,
        selected: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int | None = None,
    ) -> tuple[Candle, ...]:
        rows = self.candles_by_symbol.get(selected.symbol, ())
        filtered = tuple(
            row
            for row in rows
            if (start_time is None or row.open_time >= start_time)
            and (end_time is None or row.open_time <= end_time)
        )
        return filtered[-limit:] if limit is not None else filtered

    async def get_observations(
        self, instrument: Instrument | None = None,
        datasets: tuple[str, ...] | None = None,
        start_time: datetime | None = None, end_time: datetime | None = None,
        limit: int = 1000,
    ) -> tuple[object, ...]:
        return ()


class ApplicationFixtureMarket:
    """Small dynamic market provider used to exercise the application coordinator."""

    exchange_id = "binance"

    def __init__(
        self,
        clock: ApplicationTestClock,
        instruments: tuple[Instrument, ...],
        candles_by_symbol: dict[str, tuple[Candle, ...]],
    ) -> None:
        self.clock = clock
        self.instruments = instruments
        self.candles_by_symbol = candles_by_symbol
        self.repository = ApplicationFixtureRepository(candles_by_symbol)
        self.quality_validator = MarketDataQualityValidator()
        self.settings = AppSettings()
        self.backfill_calls: list[tuple[str, str, datetime, int]] = []
        self.backfill_failures_remaining = 0
        self.candle_fetch_delay_seconds = 0.0
        self.backfill_delay_seconds = 0.0
        self._active_backfills = 0
        self.maximum_concurrent_backfills = 0
        self.analysis_latest_candle_times: list[datetime] = []
        self.ticker_persist_flags: list[bool] = []
        self.tickers = {
            selected.symbol: MarketTicker(
                instrument=selected,
                observed_at=clock.now_utc(),
                last_price=Decimal("100"),
                bid_price=Decimal("99"),
                ask_price=Decimal("101"),
            )
            for selected in instruments
        }

    async def list_instruments(
        self,
        market_type: str | None = None,
    ) -> tuple[Instrument, ...]:
        return tuple(
            selected
            for selected in self.instruments
            if market_type is None or selected.market_type == market_type
        )

    async def get_ticker(
        self,
        selected: Instrument,
        persist: bool = True,
    ) -> MarketTicker:
        self.ticker_persist_flags.append(persist)
        return replace(
            self.tickers[selected.symbol],
            observed_at=self.clock.now_utc(),
        )

    async def discover_instruments(
        self,
        *,
        exchange_id: str | None = None,
        market_type: str = "crypto",
        quote_asset: str | None = None,
        active_only: bool = True,
        quote_assets: tuple[str, ...] | None = None,
    ) -> tuple[Instrument, ...]:
        return tuple(
            selected
            for selected in self.instruments
            if (exchange_id is None or selected.exchange_id == exchange_id)
            and selected.market_type == market_type
            and (quote_asset is None or selected.quote_asset == quote_asset.upper())
            and (quote_assets is None or not quote_assets or selected.quote_asset in quote_assets)
            and (not active_only or selected.is_active)
        )

    def _assert_requested_timeframe(self, selected: Instrument, timeframe: str) -> None:
        stored = self.candles_by_symbol[selected.symbol]
        assert all(item.timeframe == timeframe for item in stored)

    async def get_candles(
        self,
        selected: Instrument,
        timeframe: str,
        *,
        limit: int,
        persist: bool = True,
    ) -> tuple[Candle, ...]:
        self._assert_requested_timeframe(selected, timeframe)
        assert persist
        if self.candle_fetch_delay_seconds:
            self.clock.current += timedelta(seconds=self.candle_fetch_delay_seconds)
        return self.candles_by_symbol[selected.symbol][-limit:]

    async def verify_inactive_candle_gaps(
        self,
        selected: Instrument,
        timeframe: str,
        candles: tuple[Candle, ...],
    ) -> tuple[MarketInactivityInterval, ...]:
        existing = list(
            await self.repository.get_inactive_intervals(
                selected,
                timeframe,
                start_time=candles[0].open_time if candles else None,
                end_time=candles[-1].close_time + timedelta(milliseconds=1)
                if candles else None,
            )
        )
        for previous, current in zip(candles, candles[1:], strict=False):
            expected_next_open = previous.close_time + timedelta(milliseconds=1)
            if current.open_time <= expected_next_open:
                continue
            interval = MarketInactivityInterval(
                instrument=selected,
                timeframe=timeframe,
                start_time=previous.close_time + timedelta(milliseconds=1),
                end_time=current.open_time,
                verified_at=self.clock.now_utc(),
                verification_source="fixture_no_trade_evidence",
            )
            if not any(
                item.start_time == interval.start_time and item.end_time == interval.end_time
                for item in existing
            ):
                await self.repository.save_inactive_interval(interval)
                existing.append(interval)
        return tuple(existing)

    async def backfill_candles(
        self,
        selected: Instrument,
        timeframe: str,
        start_time: datetime,
        end_time: datetime | None = None,
        max_candles: int | None = None,
        page_size: int = 1000,
    ) -> CandleBackfillResult:
        self._assert_requested_timeframe(selected, timeframe)
        self.backfill_calls.append(
            (selected.symbol, timeframe, start_time, max_candles or 0)
        )
        self._active_backfills += 1
        self.maximum_concurrent_backfills = max(
            self.maximum_concurrent_backfills,
            self._active_backfills,
        )
        try:
            if self.backfill_delay_seconds:
                await asyncio.sleep(self.backfill_delay_seconds)
            if self.backfill_failures_remaining:
                self.backfill_failures_remaining -= 1
                raise ConnectionError("simulated historical backfill interruption")
            rows = tuple(
                item
                for item in self.candles_by_symbol[selected.symbol]
                if item.open_time >= start_time
                and (end_time is None or item.open_time <= end_time)
            )
            returned = len(rows) if max_candles is None else min(len(rows), max_candles)
            return CandleBackfillResult(
                candles_received=returned,
                history_exhausted=max_candles is None or len(rows) < max_candles,
            )
        finally:
            self._active_backfills -= 1

    async def analyse(
        self,
        selected: Instrument,
        timeframe: str,
        candles: tuple[Candle, ...],
        *,
        ticker: MarketTicker,
    ) -> MarketAnalysis:
        self._assert_requested_timeframe(selected, timeframe)
        assert all(item.timeframe == timeframe for item in candles)
        assert ticker.instrument == selected
        self.analysis_latest_candle_times.append(candles[-1].close_time)
        calculated_features = MarketFeatureEngine().calculate(
            selected,
            timeframe,
            candles,
            ticker=ticker,
        )
        return analysis_for(
            candles[-1],
            additional_features={
                "surge.quiet_base_low_12_bars": calculated_features.additional_features.get(
                    "surge.quiet_base_low_12_bars"
                ),
            },
        )


class FixedApplicationPredictionModel:
    """A deterministic, already-calibrated fixture; never used for live trading."""

    def predict(
        self,
        features: PredictionFeatures,
        horizon: PredictionHorizon,
    ) -> ModelForecast:
        return forecast_for(
            features,
            generated_at=features.as_of,
            training_cutoff=features.as_of - timedelta(days=1),
            surge_probability=Decimal("0.80"),
            expected_return=Decimal("0.06"),
            lower=Decimal("0.02"),
            upper=Decimal("0.10"),
            horizon=horizon,
        )


class ClockGeneratedApplicationPredictionModel:
    """Returns a forecast generated at the injected clock's exact current instant."""

    def __init__(
        self,
        clock: ApplicationTestClock,
        *,
        generated_at_offset: timedelta = timedelta(0),
    ) -> None:
        self.clock = clock
        self.generated_at_offset = generated_at_offset
        self.generated_at: datetime | None = None

    def predict(
        self,
        features: PredictionFeatures,
        horizon: PredictionHorizon,
    ) -> ModelForecast:
        self.generated_at = self.clock.now_utc() + self.generated_at_offset
        return forecast_for(
            features,
            generated_at=self.generated_at,
            training_cutoff=features.as_of - timedelta(days=1),
            horizon=horizon,
        )


def make_application_runtime(
    *,
    with_model: bool,
    database_path: str = ":memory:",
    timeframe: str = "1m",
    prediction_horizon: PredictionHorizon | None = None,
    maximum_feature_age_seconds: float = 120.0,
    paper_database_path: str = ":memory:",
    maximum_fill_quantity_per_tick: Decimal | None = None,
    order_notional: Decimal = Decimal("50"),
    order_expiry_seconds: int = 86400,
) -> tuple[
    LocalApplicationOrchestrator,
    TradingExecutionModule,
    Instrument,
]:
    selected = instrument()
    candle_rows = tuple(
        candle(index, selected_instrument=selected, timeframe=timeframe)
        for index in range(25)
    )
    clock = ApplicationTestClock(candle_rows[-1].close_time + timedelta(milliseconds=1))
    market = ApplicationFixtureMarket(
        clock,
        (selected,),
        {selected.symbol: candle_rows},
    )
    trading = TradingExecutionModule(
        market_data_source=market,
        risk_limits=RiskLimits(
            maximum_order_notional=Decimal("1000"),
            maximum_instrument_exposure_fraction=Decimal("0.8"),
            maximum_portfolio_exposure_fraction=Decimal("0.8"),
            maximum_daily_loss_fraction=Decimal("0.5"),
            maximum_drawdown_fraction=Decimal("0.8"),
            maximum_open_positions=5,
            maximum_market_price_age_seconds=10,
        ),
        config=PaperExecutionConfig(
            database_path=paper_database_path,
            quote_asset="USDT",
            starting_cash=Decimal("10000"),
            fee_rate=Decimal("0"),
            slippage_basis_points=Decimal("0"),
            maximum_fill_quantity_per_tick=maximum_fill_quantity_per_tick,
            maximum_ticker_age_seconds=10,
            order_expiry_seconds=order_expiry_seconds,
        ),
        clock=clock,
    )
    prediction = (
        AIPredictionDecisionModule(
            model=FixedApplicationPredictionModel(),
            config=PredictionConfig(
                maximum_feature_age_seconds=maximum_feature_age_seconds
            ),
            decision_policy=DecisionPolicy(
                
                surge_probability_threshold=Decimal("0.70"),
                minimum_edge_after_costs=Decimal("0"),
            ),
            clock=clock,
        )
        if with_model
        else None
    )
    runtime = ApplicationRuntimeConfig(
        quote_asset="USDT",
        timeframe=timeframe,
        candle_history_limit=25,
        minimum_history_candles=21,
        maximum_instruments_per_cycle=1,
        maximum_orders_per_cycle=1,
        order_notional=order_notional,
        cycle_interval_seconds=60,
        maximum_ticker_age_seconds=5,
        database_path=database_path,
        prediction_horizons=(prediction_horizon or HORIZON_1M,),
    )
    store = ApplicationRunStore(database_path)
    application = LocalApplicationOrchestrator(
        market=market,  # type: ignore[arg-type]
        trading=trading,
        prediction=prediction,
        config=runtime,
        store=store,
        clock=clock,
    )
    return application, trading, selected


async def leave_unprotected_partial_entry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    extra_fill_slices: int = 0,
) -> tuple[Path, Path, Instrument, str, datetime]:
    """Simulate process loss after the fill commit but before plan persistence."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    application_path = tmp_path / "application.sqlite3"
    paper_path = tmp_path / "paper.sqlite3"
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
        order_notional=Decimal("100"),
        order_expiry_seconds=1,
    )

    async def interrupt_after_fill(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("simulated interruption before protection plan persistence")

    monkeypatch.setattr(application, "_ensure_protective_plan", interrupt_after_fill)
    summary = await application.run_cycle()
    assert summary.orders_submitted == 1
    assert summary.status == "degraded"
    decision = application.recent_decisions()[0]
    client_order_id = decision["client_order_id"]
    assert client_order_id is not None
    details = await trading.get_order_details(client_order_id)
    assert details is not None
    assert details.result.status is OrderStatus.PARTIALLY_FILLED
    assert details.result.filled_quantity == Decimal("0.4")
    for _ in range(extra_fill_slices):
        await trading.process_open_orders()
    details = await trading.get_order_details(client_order_id)
    assert details is not None
    expected_fill_quantity = Decimal("0.4") * Decimal(extra_fill_slices + 1)
    assert details.result.filled_quantity == expected_fill_quantity
    assert await trading.get_exit_plan(selected) is None
    assert application.store.get_state_value(
        _protection_intent_state_key(selected)
    ) is not None
    restart_time = application.clock.now_utc()
    await trading.close()
    application.close()
    return application_path, paper_path, selected, client_order_id, restart_time


async def leave_open_unfilled_buy(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    order_expiry_seconds: int = 86400,
    maximum_fill_quantity_per_tick: Decimal | None = Decimal("0.4"),
) -> tuple[Path, Path, Instrument, str, datetime]:
    """Simulate interruption after durable BUY creation but before matching."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    application_path = tmp_path / "application.sqlite3"
    paper_path = tmp_path / "paper.sqlite3"
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=maximum_fill_quantity_per_tick,
        order_expiry_seconds=order_expiry_seconds,
    )

    async def interrupt_after_order_persisted(
        *_args: Any, **_kwargs: Any
    ) -> tuple[int, str | None]:
        raise RuntimeError("simulated interruption after paper order persistence")

    monkeypatch.setattr(
        trading,
        "_record_venue_filter_evaluation",
        interrupt_after_order_persisted,
    )
    summary = await application.run_cycle()
    assert summary.status == "degraded"
    decision = application.recent_decisions()[0]
    client_order_id = decision["client_order_id"]
    assert client_order_id is not None
    details = await trading.get_order_details(client_order_id)
    assert details is not None
    assert details.result.status is OrderStatus.PENDING
    assert details.result.filled_quantity == Decimal("0")
    assert await trading.get_exit_plan(selected) is None
    assert application.store.get_state_value(
        _protection_intent_state_key(selected)
    ) is not None
    restart_time = application.clock.now_utc()
    await trading.close()
    application.close()
    return application_path, paper_path, selected, client_order_id, restart_time


def test_application_runtime_config_loads_protective_stop_settings() -> None:
    config = ApplicationRuntimeConfig.from_env(
        {
            "APP_QUOTE_ASSET": "usdt",
            "APP_TIMEFRAME": "1m",
            "APP_STOP_LOSS_FRACTION": "0.025",
            "APP_TAKE_PROFIT_FRACTION": "0.08",
            "APP_PAPER_ORDER_NOTIONAL": "75",
            "APP_HISTORY_BOOTSTRAP_ENABLED": "true",
        }
    )

    assert config.quote_asset == "USDT"
    assert config.stop_loss_fraction == Decimal("0.025")
    assert config.take_profit_fraction == Decimal("0.08")
    assert config.order_notional == Decimal("75")
    assert config.history_bootstrap_enabled is True
    assert config.history_bootstrap_candles == 60000
    assert config.history_bootstrap_workers == 6
    assert config.history_bootstrap_instruments_per_cycle == 1
    assert ApplicationRuntimeConfig.from_env(
        {"APP_HISTORY_BOOTSTRAP_WORKERS": "3"}
    ).history_bootstrap_workers == 3

    with pytest.raises(ValueError, match="stop_loss_fraction"):
        ApplicationRuntimeConfig(stop_loss_fraction=Decimal("1"))
    with pytest.raises(ValueError, match="instruments per cycle"):
        ApplicationRuntimeConfig(history_bootstrap_instruments_per_cycle=0)
    with pytest.raises(ValueError, match="history bootstrap workers"):
        ApplicationRuntimeConfig(history_bootstrap_workers=0)
    with pytest.raises(ValueError, match="history bootstrap workers"):
        ApplicationRuntimeConfig(history_bootstrap_workers=33)
    with pytest.raises(ValueError, match="APP_HISTORY_BOOTSTRAP_ENABLED"):
        ApplicationRuntimeConfig.from_env({"APP_HISTORY_BOOTSTRAP_ENABLED": "yes"})


@pytest.mark.asyncio
async def test_history_bootstrap_uses_six_parallel_instrument_workers() -> None:
    application, trading, selected = make_application_runtime(with_model=False)
    instruments = tuple(
        replace(
            selected,
            symbol=f"COIN{index}/USDT",
            base_asset=f"COIN{index}",
        )
        for index in range(6)
    )
    rows = {
        item.symbol: tuple(
            candle(index, selected_instrument=item) for index in range(25)
        )
        for item in instruments
    }
    market = application.market
    market.instruments = instruments
    market.candles_by_symbol = rows
    market.repository = ApplicationFixtureRepository(rows)
    market.tickers = {
        item.symbol: MarketTicker(
            instrument=item,
            observed_at=market.clock.now_utc(),
            last_price=Decimal("100"),
            bid_price=Decimal("99"),
            ask_price=Decimal("101"),
        )
        for item in instruments
    }
    market.backfill_delay_seconds = 0.03
    application.config = replace(
        application.config,
        history_bootstrap_enabled=True,
        history_bootstrap_candles=25,
        history_bootstrap_workers=6,
    )

    await application.run_cycle()

    assert len(market.backfill_calls) == 6
    assert market.maximum_concurrent_backfills == 6
    status = application.history_bootstrap_status()
    assert status["status"] == "completed"
    assert status["completed_instruments"] == 6
    assert status["pending_instruments"] == 0
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_scheduled_cycle_does_not_wait_for_background_history_bootstrap() -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    application.config = replace(
        application.config,
        history_bootstrap_enabled=True,
        history_bootstrap_candles=25,
        history_bootstrap_workers=6,
    )
    application.market.backfill_delay_seconds = 0.3
    application._running = True

    summary = await application.run_cycle()

    task = application._history_bootstrap_task
    assert summary.status == "completed"
    assert task is not None
    assert not task.done()
    await task
    application._running = False
    assert application.history_bootstrap_status()["status"] == "completed"
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_history_bootstrap_runs_once_and_persists_completion_per_instrument() -> None:
    application, trading, selected = make_application_runtime(with_model=False)
    application.config = replace(
        application.config,
        history_bootstrap_enabled=True,
        history_bootstrap_candles=25,
        history_bootstrap_instruments_per_cycle=1,
    )

    first = await application.run_cycle()
    assert first.status == "completed"
    assert application.market.backfill_calls == [
        (selected.symbol, "1m", BASE - timedelta(minutes=1), 26)
    ]
    status = application.history_bootstrap_status()
    assert status["status"] == "completed"
    assert status["completed_instruments"] == 1
    assert status["pending_instruments"] == 0
    assert status["target_met_instruments"] == 1
    assert status["available_history_exhausted_instruments"] == 0
    assert status["last_backfill_disposition"] == "target_met"
    assert status["last_request_candles_received"] == 25
    assert status["last_history_candles"] == 25
    assert status["last_missing_intervals"] == 0

    await application.run_cycle()
    assert len(application.market.backfill_calls) == 1
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_history_bootstrap_expands_window_for_verified_inactive_periods() -> None:
    application, trading, selected = make_application_runtime(with_model=False)
    rows = tuple(
        candle(index, selected_instrument=selected)
        for index in range(31)
        if index not in {10, 11, 12, 13, 14}
    )
    application.market.candles_by_symbol[selected.symbol] = rows
    application.market.clock.current = rows[-1].close_time + timedelta(milliseconds=1)
    application.market.repository = ApplicationFixtureRepository(
        {selected.symbol: rows}
    )
    application.config = replace(
        application.config,
        history_bootstrap_enabled=True,
        history_bootstrap_candles=25,
        history_bootstrap_instruments_per_cycle=1,
    )

    await application.run_cycle()

    status = application.history_bootstrap_status()
    assert status["status"] == "completed"
    assert status["target_met_instruments"] == 1
    assert status["last_history_candles"] == 26
    assert status["last_missing_intervals"] == 0
    assert status["last_verified_inactive_candles"] == 5
    assert len(application.market.backfill_calls) == 2
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_history_bootstrap_records_short_but_exhausted_market_history() -> None:
    application, trading, selected = make_application_runtime(with_model=False)
    application.config = replace(
        application.config,
        history_bootstrap_enabled=True,
        history_bootstrap_candles=30,
        history_bootstrap_instruments_per_cycle=1,
    )

    result = await application.run_cycle()

    assert result.error_count == 0
    assert application.market.backfill_calls == [
        (selected.symbol, "1m", BASE - timedelta(minutes=6), 31)
    ]
    status = application.history_bootstrap_status()
    assert status["status"] == "completed"
    assert status["completed_instruments"] == 1
    assert status["target_met_instruments"] == 0
    assert status["available_history_exhausted_instruments"] == 1
    assert status["pending_instruments"] == 0
    assert status["last_backfill_disposition"] == "available_history_exhausted"
    assert status["last_request_candles_received"] == 25
    assert status["last_history_candles"] == 25
    assert status["last_history_first_candle"] == BASE.isoformat()
    assert status["last_history_last_candle"] == (
        BASE + timedelta(minutes=24)
    ).isoformat()
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_history_bootstrap_failure_remains_pending_and_is_retried(
    caplog: pytest.LogCaptureFixture,
) -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    application.config = replace(
        application.config,
        history_bootstrap_enabled=True,
        history_bootstrap_candles=25,
        history_bootstrap_instruments_per_cycle=1,
    )
    application.market.backfill_failures_remaining = 1
    caplog.set_level("WARNING", logger="crypto_trader.application")

    failed = await application.run_cycle()
    assert "simulated historical backfill interruption" in caplog.text
    assert failed.status == "degraded"
    assert failed.error_count == 1
    failed_status = application.history_bootstrap_status()
    assert failed_status["status"] == "degraded"
    assert failed_status["completed_instruments"] == 0
    assert failed_status["pending_instruments"] == 1
    assert "ConnectionError" in str(failed_status["last_error"])

    retried = await application.run_cycle()
    assert retried.status == "completed"
    completed_status = application.history_bootstrap_status()
    assert completed_status["status"] == "completed"
    assert completed_status["completed_instruments"] == 1
    assert completed_status["pending_instruments"] == 0
    assert len(application.market.backfill_calls) == 2
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_application_fetches_ticker_after_slow_candle_load() -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    application.market.candle_fetch_delay_seconds = 6.0

    summary = await application.run_cycle()

    assert summary.status == "completed"
    assert summary.error_count == 0
    assert summary.processed_instruments == 1
    assert application.market.ticker_persist_flags == [False]
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_insufficient_closed_history_is_no_trade_not_cycle_error() -> None:
    application, trading, selected = make_application_runtime(with_model=False)
    application.market.candles_by_symbol[selected.symbol] = tuple(
        candle(index, selected_instrument=selected)
        for index in range(20)
    )

    summary = await application.run_cycle()

    assert summary.status == "completed"
    assert summary.error_count == 0
    assert summary.processed_instruments == 1
    assert summary.decisions_recorded == 1
    assert summary.no_trade_decisions == 1
    assert application.market.ticker_persist_flags == []
    assert application.market.analysis_latest_candle_times == []
    decision = application.recent_decisions()[0]
    assert decision["direction"] == TradeDirection.NO_TRADE.value
    assert "insufficient_candle_history" in str(decision["reasons_json"])
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_execution_market_data_source_does_not_persist_live_risk_ticker() -> None:
    application, trading, selected = make_application_runtime(with_model=False)
    source = _ExecutionMarketDataSource(application.market)  # type: ignore[arg-type]

    ticker = await source.get_ticker(selected)

    assert ticker.instrument == selected
    assert application.market.ticker_persist_flags == [False]
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_application_without_model_collects_and_records_only_no_trade() -> None:
    application, trading, _ = make_application_runtime(with_model=False)

    summary = await application.run_cycle()

    assert summary.status == "completed"
    assert summary.discovered_instruments == 1
    assert summary.selected_instruments == 1
    assert summary.processed_instruments == 1
    assert summary.decisions_recorded == 1
    assert summary.no_trade_decisions == 1
    assert summary.directional_decisions == 0
    assert summary.orders_submitted == 0
    assert application.health_snapshot().model_ready is False
    decision = application.recent_decisions()[0]
    assert decision["direction"] == TradeDirection.NO_TRADE.value
    assert "calibrated_upward_surge_model_unavailable" in str(decision["reasons_json"])
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_application_fails_closed_for_non_five_minute_feature_timeframe() -> None:
    application, trading, _ = make_application_runtime(with_model=True)

    summary = await application.run_cycle()

    assert summary.status == "completed"
    assert summary.decisions_recorded == 1
    assert summary.no_trade_decisions == 1
    assert summary.directional_decisions == 0
    assert summary.orders_submitted == 0
    decision = application.recent_decisions()[0]
    assert decision["direction"] == TradeDirection.NO_TRADE.value
    assert "quiet_base_low_12_bars_unavailable" in str(decision["reasons_json"])
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_application_excludes_unfinished_candle_from_live_analysis() -> None:
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
    )
    completed_candles = application.market.candles_by_symbol[selected.symbol]
    unfinished_candle = candle(25, selected_instrument=selected, timeframe="5m")
    application.market.candles_by_symbol[selected.symbol] = (
        *completed_candles,
        unfinished_candle,
    )

    summary = await application.run_cycle()

    assert summary.status == "completed"
    assert summary.error_count == 0
    assert application.market.analysis_latest_candle_times == [
        completed_candles[-1].close_time
    ]
    decision = application.recent_decisions()[0]
    assert decision["direction"] == TradeDirection.LONG.value
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_application_skips_signal_after_forecast_horizon_has_expired() -> None:
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        maximum_feature_age_seconds=360.0,
    )
    latest_feature_time = application.market.candles_by_symbol[selected.symbol][-1].close_time
    # The candle and model freshness checks still pass, but this five-minute
    # forecast's outcome window ended two seconds before order submission.
    application.clock.current = latest_feature_time + timedelta(minutes=5, seconds=2)

    summary = await application.run_cycle()

    assert summary.status == "completed"
    assert summary.directional_decisions == 1
    assert summary.execution_skips == 1
    assert summary.orders_submitted == 0
    assert (await trading.get_position(selected)).quantity == Decimal("0")
    issue = application.store._connection.execute(
        "SELECT stage FROM application_issues ORDER BY occurred_at_ms DESC LIMIT 1"
    ).fetchone()
    assert issue is not None
    assert issue["stage"] == "expired_prediction_horizon"
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_application_rejects_future_generated_forecast_without_order() -> None:
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
    )
    assert application.prediction is not None
    application.prediction.model = ClockGeneratedApplicationPredictionModel(
        application.clock,
        generated_at_offset=timedelta(seconds=4),
    )

    summary = await application.run_cycle()

    # PredictionError is recorded as an application issue, so the cycle is degraded.
    # The signal still fails closed: no directional decision or paper order is produced.
    assert summary.status == "degraded"
    assert summary.error_count == 1
    assert summary.directional_decisions == 0
    assert summary.no_trade_decisions == 1
    assert summary.orders_submitted == 0
    assert (await trading.get_position(selected)).quantity == Decimal("0")
    issue = application.store._connection.execute(
        "SELECT stage FROM application_issues ORDER BY occurred_at_ms DESC LIMIT 1"
    ).fetchone()
    assert issue is not None
    assert issue["stage"] == "prediction"
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_application_waits_until_first_future_candle_opens_before_order() -> None:
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
    )
    feature_as_of = application.market.candles_by_symbol[selected.symbol][-1].close_time
    application.clock.current = feature_as_of

    summary = await application.run_cycle()

    assert summary.status == "completed"
    assert summary.directional_decisions == 1
    assert summary.execution_skips == 1
    assert summary.orders_submitted == 0
    issue = application.store._connection.execute(
        "SELECT stage FROM application_issues ORDER BY occurred_at_ms DESC LIMIT 1"
    ).fetchone()
    assert issue is not None
    assert issue["stage"] == "first_future_candle_not_open"
    assert (await trading.get_position(selected)).quantity == Decimal("0")
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_application_skips_order_if_submission_clock_precedes_inference_completion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
    )
    assert application.prediction is not None

    class DelayedApplicationPredictionModel:
        def predict(
            self,
            features: PredictionFeatures,
            horizon: PredictionHorizon,
        ) -> ModelForecast:
            application.clock.current += timedelta(seconds=3)
            return forecast_for(
                features,
                generated_at=features.as_of,
                horizon=horizon,
            )

    application.prediction.model = DelayedApplicationPredictionModel()
    original_get_position = trading.get_position

    async def rewind_clock_after_position(instrument: Instrument) -> Any:
        position = await original_get_position(instrument)
        last_close = application.market.candles_by_symbol[selected.symbol][-1].close_time
        # Keep the submission after the first future candle opens, but before
        # the completion instant sampled after the delayed inference call.
        application.clock.current = last_close + timedelta(seconds=1)
        return position

    monkeypatch.setattr(trading, "get_position", rewind_clock_after_position)

    summary = await application.run_cycle()

    assert summary.status == "completed"
    assert summary.directional_decisions == 1
    assert summary.execution_skips == 1
    assert summary.orders_submitted == 0
    issue = application.store._connection.execute(
        "SELECT stage FROM application_issues ORDER BY occurred_at_ms DESC LIMIT 1"
    ).fetchone()
    assert issue is not None
    assert issue["stage"] == "inference_not_completed_at_submission"
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_application_uses_forecast_time_for_submission_and_post_submission_quote(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
    )
    clock_model = ClockGeneratedApplicationPredictionModel(application.clock)
    assert application.prediction is not None
    application.prediction.model = clock_model
    original_predict = application.prediction.predict
    captured_assessments: list[Any] = []

    def capture_assessment(
        analysis: MarketAnalysis,
        horizon: PredictionHorizon,
        estimated_round_trip_cost: Decimal | None,
    ) -> Any:
        assessment = original_predict(
            analysis,
            horizon,
            estimated_round_trip_cost,
        )
        captured_assessments.append(assessment)
        return assessment

    monkeypatch.setattr(application.prediction, "predict", capture_assessment)

    submitted_requests: list[OrderRequest] = []
    original_submit = trading.submit_order

    async def capture_submit(order: OrderRequest) -> Any:
        submitted_requests.append(order)
        return await original_submit(order)

    monkeypatch.setattr(trading, "submit_order", capture_submit)

    received_quotes: list[datetime] = []
    original_get_ticker = application.market.get_ticker

    async def capture_ticker(instrument: Instrument, persist: bool = True) -> MarketTicker:
        ticker = await original_get_ticker(instrument, persist=persist)
        received_quotes.append(ticker.observed_at)
        return ticker

    monkeypatch.setattr(application.market, "get_ticker", capture_ticker)

    summary = await application.run_cycle()

    assert summary.orders_submitted == 1
    assert summary.orders_filled == 1
    assert clock_model.generated_at is not None
    assert len(submitted_requests) == 1
    assert len(captured_assessments) == 1
    order = submitted_requests[0]
    assert order.created_at == clock_model.generated_at
    assert order.created_at >= captured_assessments[0].inference_completed_at
    first_future_open = (
        application.market.candles_by_symbol[selected.symbol][-1].close_time
        + timedelta(milliseconds=1)
    )
    assert order.created_at >= first_future_open
    assert len(received_quotes) >= 2
    assert all(received_at >= order.created_at for received_at in received_quotes[1:])
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_application_model_decision_submits_paper_order_and_attaches_stop() -> None:
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
    )

    summary = await application.run_cycle()

    assert summary.status == "completed"
    assert summary.decisions_recorded == 1
    assert summary.directional_decisions == 1
    assert summary.orders_submitted == 1
    assert summary.orders_filled == 1
    position = await trading.get_position(selected)
    assert position.quantity > Decimal("0")
    plan = await trading.get_exit_plan(selected)
    assert plan is not None
    assert plan.stop_loss_price == position.average_entry_price * Decimal("0.94")
    latest_feature_time = application.market.candles_by_symbol[selected.symbol][-1].close_time
    assert plan.horizon_exit_at == (
        latest_feature_time + application.config.prediction_horizons[0].duration
    )
    decision = application.recent_decisions()[0]
    assert decision["direction"] == TradeDirection.LONG.value
    assert decision["order_status"] == OrderStatus.FILLED.value
    assert decision["client_order_id"] is not None
    report = await trading.reconcile()
    assert report.consistent

    portfolio = application.paper_portfolio_status()
    assert portfolio["status"] == "available"
    assert portfolio["open_positions_count"] == 1
    assert abs(
        Decimal(str(portfolio["total_pnl"]))
        - Decimal(str(portfolio["unrealised_pnl"]))
    ) < Decimal("1e-20")
    assert len(portfolio["open_positions"]) == 1

    trading.store.defer_exit_plan(
        selected,
        reason="minimum_order_notional_not_met",
        trigger="stop-loss",
        side=OrderSide.SELL,
        price_basis="best_bid_after_slippage",
        executable_price=Decimal("9"),
        minimum_notional=Decimal("10"),
        checked_at=application.clock.now_utc(),
    )
    deferred_position = application.paper_portfolio_status()["open_positions"][0]
    assert deferred_position["protective_exit_status"] == "deferred"
    assert deferred_position["protective_exit_deferred_reason"] == (
        "minimum_order_notional_not_met"
    )
    assert deferred_position["protective_exit_deferred_quantity"] is not None
    assert deferred_position["protective_exit_deferred_trigger"] == "stop-loss"
    assert deferred_position["protective_exit_deferred_side"] == OrderSide.SELL.value
    assert deferred_position["protective_exit_deferred_price_basis"] == (
        "best_bid_after_slippage"
    )
    assert deferred_position["protective_exit_deferred_executable_price"] == "9"
    assert deferred_position["protective_exit_deferred_minimum_notional"] == "10"
    assert deferred_position["protective_exit_deferred_checked_at"] is not None

    close_result = await trading.close_position(selected, "dashboard-manual-close")
    assert close_result.status is OrderStatus.FILLED
    closed_portfolio = application.paper_portfolio_status()
    assert closed_portfolio["open_positions_count"] == 0
    assert len(closed_portfolio["closed_positions"]) == 1
    assert abs(
        Decimal(str(closed_portfolio["total_pnl"]))
        - Decimal(str(closed_portfolio["realised_pnl"]))
    ) < Decimal("1e-20")
    await trading.close()
    application.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("age_seconds", (0, 2))
async def test_restart_restores_partial_buy_protection_before_residual_refresh_or_expiry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    age_seconds: int,
) -> None:
    application_path, paper_path, selected, client_order_id, restart_time = (
        await leave_unprotected_partial_entry(tmp_path, monkeypatch)
    )
    restarted, trading, selected_after_restart = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
        order_expiry_seconds=1,
    )
    assert selected_after_restart == selected
    restarted.clock.current = restart_time + timedelta(seconds=age_seconds)
    original_process = trading.process_protective_exits
    observed: list[OrderStatus] = []
    observed_modes: list[bool] = []

    async def require_recovery_before_processing(
        *, advance_open_orders: bool = True
    ):
        plan = await trading.get_exit_plan(selected)
        details = await trading.get_order_details(client_order_id)
        assert plan is not None
        assert details is not None
        assert details.result.status is OrderStatus.PARTIALLY_FILLED
        assert plan.quantity == Decimal("0.4")
        assert advance_open_orders is True
        observed.append(details.result.status)
        observed_modes.append(advance_open_orders)
        return await original_process(advance_open_orders=advance_open_orders)

    monkeypatch.setattr(
        trading, "process_protective_exits", require_recovery_before_processing
    )
    await restarted.run_cycle()

    details = await trading.get_order_details(client_order_id)
    position = await trading.get_position(selected)
    plan = await trading.get_exit_plan(selected)
    assert observed == [OrderStatus.PARTIALLY_FILLED]
    assert observed_modes == [True]
    assert details is not None
    assert details.result.status is OrderStatus.CANCELLED
    assert position.quantity == Decimal("0.4")
    assert plan is not None
    assert plan.quantity == position.quantity
    assert restarted.store.get_state_value(_protection_intent_state_key(selected)) is None
    assert restarted.health_snapshot().protection_recovery_status == "ready"
    await trading.close()
    restarted.close()


@pytest.mark.asyncio
async def test_recovery_protects_cumulative_quantity_after_multiple_partial_buy_slices(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_path, paper_path, selected, client_order_id, restart_time = (
        await leave_unprotected_partial_entry(
            tmp_path,
            monkeypatch,
            extra_fill_slices=1,
        )
    )
    restarted, trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
        order_expiry_seconds=1,
    )
    restarted.clock.current = restart_time + timedelta(seconds=2)
    await restarted.run_cycle()
    details = await trading.get_order_details(client_order_id)
    position = await trading.get_position(selected)
    plan = await trading.get_exit_plan(selected)
    assert details is not None
    assert details.result.status is OrderStatus.CANCELLED
    assert position.quantity == Decimal("0.8")
    assert plan is not None
    assert plan.quantity == position.quantity
    assert plan.quantity <= position.quantity
    await trading.close()
    restarted.close()


@pytest.mark.asyncio
async def test_zero_fill_buy_does_not_create_a_protective_plan(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_path, paper_path, selected, client_order_id, _ = (
        await leave_open_unfilled_buy(tmp_path, monkeypatch)
    )
    reopened, trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
    )
    details = await trading.get_order_details(client_order_id)
    position = await trading.get_position(selected)
    plan = await trading.get_exit_plan(selected)
    assert details is not None
    assert details.result.status is OrderStatus.PENDING
    assert details.result.filled_quantity == Decimal("0")
    assert position.quantity == Decimal("0")
    assert plan is None
    await trading.close()
    reopened.close()


@pytest.mark.asyncio
async def test_missing_recovery_intent_blocks_residual_buy_refresh_and_exposes_unknown(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_path, paper_path, selected, client_order_id, restart_time = (
        await leave_unprotected_partial_entry(tmp_path, monkeypatch)
    )
    corrupted, corrupted_trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
        order_expiry_seconds=1,
    )
    corrupted.store.set_state_value(
        _protection_intent_state_key(selected),
        "{malformed protection intent",
        corrupted.clock.now_utc(),
    )
    await corrupted_trading.close()
    corrupted.close()

    restarted, trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
        order_expiry_seconds=1,
    )
    restarted.clock.current = restart_time + timedelta(seconds=2)
    original_process = trading.process_protective_exits
    observed_modes: list[bool] = []

    async def hold_unprotected_entry_orders(
        *, advance_open_orders: bool = True
    ):
        observed_modes.append(advance_open_orders)
        assert advance_open_orders is False
        assert await trading.get_exit_plan(selected) is None
        return await original_process(advance_open_orders=advance_open_orders)

    monkeypatch.setattr(
        trading, "process_protective_exits", hold_unprotected_entry_orders
    )
    summary = await restarted.run_cycle()
    details = await trading.get_order_details(client_order_id)
    assert summary.status == "degraded"
    assert observed_modes == [False]
    assert details is not None
    assert details.result.status is OrderStatus.PARTIALLY_FILLED
    assert restarted.health_snapshot().protection_recovery_status == "unknown"
    assert restarted.store.get_state_value("protection-recovery:status") == "unknown"
    assert restarted.store.get_state_value(
        "protection-recovery:last-issue"
    ) is not None
    expected_instrument_key = "|".join(
        (
            selected.exchange_id,
            selected.market_type,
            selected.product_type,
            selected.symbol,
        )
    )
    assert expected_instrument_key in (
        restarted.health_snapshot().protection_recovery_blocked_instruments
    )
    await trading.close()
    restarted.close()


@pytest.mark.asyncio
async def test_independent_monitor_recovers_positive_position_without_existing_plan(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_path, paper_path, selected, client_order_id, _ = (
        await leave_unprotected_partial_entry(tmp_path, monkeypatch)
    )
    restarted, trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
        order_expiry_seconds=1,
    )
    original_process = trading.process_protective_exits
    observed: list[bool] = []

    async def require_plan_before_monitor_poll(
        *, advance_open_orders: bool = True
    ):
        assert advance_open_orders is False
        plan = await trading.get_exit_plan(selected)
        details = await trading.get_order_details(client_order_id)
        assert plan is not None
        assert details is not None
        assert details.result.status is OrderStatus.PARTIALLY_FILLED
        observed.append(advance_open_orders)
        return await original_process(advance_open_orders=advance_open_orders)

    monkeypatch.setattr(
        trading, "process_protective_exits", require_plan_before_monitor_poll
    )
    monitor = asyncio.create_task(restarted._run_protective_exit_monitor())
    try:
        async def wait_for_recovery() -> None:
            while not observed:
                await asyncio.sleep(0.01)

        await asyncio.wait_for(wait_for_recovery(), timeout=2)
    finally:
        restarted._stop_event.set()
        await asyncio.wait_for(monitor, timeout=2)

    details = await trading.get_order_details(client_order_id)
    plan = await trading.get_exit_plan(selected)
    assert observed == [False]
    assert details is not None
    assert details.result.status is OrderStatus.CANCELLED
    assert plan is not None
    assert restarted.health_snapshot().protection_recovery_status == "ready"
    await trading.close()
    restarted.close()


@pytest.mark.asyncio
async def test_existing_plan_is_preserved_after_restart_without_widening_or_replacement(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_path = tmp_path / "application.sqlite3"
    paper_path = tmp_path / "paper.sqlite3"
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
    )
    original_ensure = application._ensure_protective_plan

    async def interrupt_after_plan(
        *args: object, **kwargs: object
    ) -> None:
        await original_ensure(*args, **kwargs)
        raise RuntimeError("simulated interruption after plan persistence")

    monkeypatch.setattr(application, "_ensure_protective_plan", interrupt_after_plan)
    first = await application.run_cycle()
    assert first.orders_submitted == 1
    before = await trading.get_exit_plan(selected)
    assert before is not None
    await trading.close()
    application.close()

    restarted, trading_after, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
    )
    await restarted.run_cycle()
    after = await trading_after.get_exit_plan(selected)
    assert after == before
    assert restarted.health_snapshot().protection_recovery_status == "ready"
    await trading_after.close()
    restarted.close()


@pytest.mark.asyncio
async def test_verified_open_buy_can_fill_and_is_protected_before_residual_refresh(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_path, paper_path, selected, client_order_id, restart_time = (
        await leave_open_unfilled_buy(tmp_path, monkeypatch)
    )
    restarted, trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
    )
    restarted.clock.current = restart_time + timedelta(seconds=2)
    calls: list[bool] = []
    original_process = trading.process_protective_exits

    async def observe_order_refresh(*, advance_open_orders: bool = True):
        calls.append(advance_open_orders)
        assert advance_open_orders is True
        details_before = await trading.get_order_details(client_order_id)
        assert details_before is not None
        if len(calls) == 1:
            assert await trading.get_exit_plan(selected) is None
            assert details_before.result.status is OrderStatus.PENDING
        else:
            plan_before = await trading.get_exit_plan(selected)
            assert plan_before is not None
            assert details_before.result.status is OrderStatus.PARTIALLY_FILLED
            assert plan_before.quantity == Decimal("0.4")
        return await original_process(advance_open_orders=advance_open_orders)

    monkeypatch.setattr(trading, "process_protective_exits", observe_order_refresh)
    await restarted.run_cycle()
    first_cycle_plan = await trading.get_exit_plan(selected)
    first_cycle_order = await trading.get_order_details(client_order_id)
    assert first_cycle_plan is not None
    assert first_cycle_order is not None
    assert first_cycle_order.result.status is OrderStatus.PARTIALLY_FILLED
    assert first_cycle_plan.quantity == Decimal("0.4")

    # The next cycle sees the new plan first and cancels the residual before
    # it can be advanced or expired.
    await restarted.run_cycle()

    details = await trading.get_order_details(client_order_id)
    position = await trading.get_position(selected)
    plan = await trading.get_exit_plan(selected)
    assert calls == [True, True]
    assert details is not None
    assert details.result.status is OrderStatus.CANCELLED
    assert position.quantity == Decimal("0.4")
    assert plan is not None
    assert plan.quantity == position.quantity
    await trading.close()
    restarted.close()


@pytest.mark.asyncio
async def test_verified_open_unfilled_buy_prevents_duplicate_entry_submission(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_path, paper_path, selected, client_order_id, restart_time = (
        await leave_open_unfilled_buy(tmp_path, monkeypatch)
    )
    restarted, trading, _ = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
    )
    restarted.clock.current = restart_time + timedelta(seconds=2)
    original_process = trading.process_protective_exits
    process_modes: list[bool] = []

    async def preserve_verified_pending_buy(
        *, advance_open_orders: bool = True
    ):
        process_modes.append(advance_open_orders)
        assert advance_open_orders is True
        return await original_process(advance_open_orders=False)

    monkeypatch.setattr(
        trading, "process_protective_exits", preserve_verified_pending_buy
    )
    summary = await restarted.run_cycle()

    details = await trading.get_order_details(client_order_id)
    open_orders = tuple(
        item for item in trading.store.list_open_orders()
        if item.request.instrument == selected
        and item.request.side is OrderSide.BUY
        and not item.request.reduce_only
    )
    position = await trading.get_position(selected)
    assert summary.orders_submitted == 0
    assert process_modes == [True]
    assert position.quantity == Decimal("0")
    assert details is not None
    assert details.result.status is OrderStatus.PENDING
    assert len(open_orders) == 1
    expected_key = "|".join(
        (
            selected.exchange_id,
            selected.market_type,
            selected.product_type,
            selected.symbol,
        )
    )
    assert restarted._protection_recovery_pending_buy_instruments == (
        expected_key,
    )
    await trading.close()
    restarted.close()


@pytest.mark.asyncio
async def test_open_buy_with_corrupt_intent_is_not_expired_before_review(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_path, paper_path, selected, client_order_id, restart_time = (
        await leave_open_unfilled_buy(
            tmp_path,
            monkeypatch,
            order_expiry_seconds=1,
        )
    )
    corrupt, corrupt_trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
    )
    corrupt.store.set_state_value(
        _protection_intent_state_key(selected),
        "{truncated intent",
        corrupt.clock.now_utc(),
    )
    await corrupt_trading.close()
    corrupt.close()

    restarted, trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        order_expiry_seconds=1,
    )
    restarted.clock.current = restart_time + timedelta(seconds=3)
    calls: list[bool] = []
    original_process = trading.process_protective_exits

    async def prevent_unprotected_refresh(*, advance_open_orders: bool = True):
        calls.append(advance_open_orders)
        assert advance_open_orders is False
        details = await trading.get_order_details(client_order_id)
        assert details is not None
        assert details.result.status is OrderStatus.PENDING
        return await original_process(advance_open_orders=advance_open_orders)

    monkeypatch.setattr(
        trading, "process_protective_exits", prevent_unprotected_refresh
    )
    summary = await restarted.run_cycle()
    details = await trading.get_order_details(client_order_id)
    assert summary.status == "degraded"
    assert calls == [False]
    assert details is not None
    assert details.result.status is OrderStatus.PENDING
    assert restarted.health_snapshot().protection_recovery_status == "unknown"
    await trading.close()
    restarted.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("stop_loss_fraction", "take_profit_fraction"),
    ((Decimal("0.06"), None), (None, Decimal("0.08"))),
)
async def test_stop_only_and_take_profit_only_configs_restore_plans(
    tmp_path: Path,
    stop_loss_fraction: Decimal | None,
    take_profit_fraction: Decimal | None,
) -> None:
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(tmp_path / "application.sqlite3"),
        paper_database_path=str(tmp_path / "paper.sqlite3"),
    )
    application.config = replace(
        application.config,
        stop_loss_fraction=stop_loss_fraction,
        take_profit_fraction=take_profit_fraction,
        trailing_activation_fraction=None,
        trailing_distance_fraction=None,
    )
    summary = await application.run_cycle()
    plan = await trading.get_exit_plan(selected)
    position = await trading.get_position(selected)
    assert summary.orders_filled == 1
    assert plan is not None
    assert plan.quantity == position.quantity
    assert (plan.stop_loss_price is not None) is (stop_loss_fraction is not None)
    assert (plan.take_profit_price is not None) is (take_profit_fraction is not None)
    assert plan.trailing_activation_price is None
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_existing_trusted_protective_sell_survives_application_restart_unchanged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_path, paper_path, selected, _, _ = (
        await leave_unprotected_partial_entry(tmp_path, monkeypatch)
    )
    first, trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.1"),
    )
    assert not await first._recover_positive_long_protection()
    ticker = first.market.tickers[selected.symbol]
    first.market.tickers[selected.symbol] = replace(
        ticker,
        last_price=Decimal("90"),
        bid_price=Decimal("89"),
        ask_price=Decimal("91"),
    )
    await trading.process_protective_exits(advance_open_orders=False)
    position_before = await trading.get_position(selected)
    plan_before = await trading.get_exit_plan(selected)
    open_protective_orders = tuple(
        item
        for item in trading.store.list_open_orders()
        if item.request.instrument == selected and item.is_protective_exit
    )
    assert position_before.quantity > Decimal("0")
    assert plan_before is not None
    assert plan_before.quantity == position_before.quantity
    assert len(open_protective_orders) == 1
    protective_before = open_protective_orders[0]
    assert protective_before.result.status is OrderStatus.PARTIALLY_FILLED
    await trading.close()
    first.close()

    restarted, trading_after, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.1"),
    )
    blocked = await restarted._recover_positive_long_protection()
    position_after = await trading_after.get_position(selected)
    plan_after = await trading_after.get_exit_plan(selected)
    protective_after = await trading_after.get_order_details(
        protective_before.request.client_order_id
    )
    assert not blocked
    assert position_after.quantity == position_before.quantity
    assert plan_after == plan_before
    assert protective_after is not None
    assert protective_after.request == protective_before.request
    assert protective_after.result == protective_before.result
    assert protective_after.fills == protective_before.fills
    await trading_after.close()
    restarted.close()


@pytest.mark.asyncio
async def test_existing_plan_that_undercovers_long_inventory_is_unknown_and_preserved(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_path, paper_path, selected, _, _ = (
        await leave_unprotected_partial_entry(tmp_path, monkeypatch)
    )
    restarted, trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
    )
    await restarted._ensure_protective_plan(selected)
    position = await trading.get_position(selected)
    original = await trading.get_exit_plan(selected)
    assert original is not None
    assert original.quantity == position.quantity

    undersized = await trading.set_exit_plan(
        selected,
        quantity=Decimal("0.2"),
        stop_loss_price=original.stop_loss_price,
        take_profit_price=original.take_profit_price,
        trailing_activation_price=original.trailing_activation_price,
        trailing_distance_fraction=original.trailing_distance_fraction,
        horizon_exit_at=original.horizon_exit_at,
    )
    assert undersized.quantity < position.quantity

    blocked = await restarted._recover_positive_long_protection()

    preserved = await trading.get_exit_plan(selected)
    assert blocked is True
    assert preserved == undersized
    assert restarted.health_snapshot().protection_recovery_status == "unknown"
    await trading.close()
    restarted.close()


@pytest.mark.asyncio
async def test_horizon_only_and_trailing_only_intents_create_valid_plans(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_path = tmp_path / "application.sqlite3"
    paper_path = tmp_path / "paper.sqlite3"
    application, trading, selected = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(application_path),
        paper_database_path=str(paper_path),
    )
    application.config = replace(
        application.config,
        stop_loss_fraction=None,
        take_profit_fraction=None,
        trailing_activation_fraction=None,
        trailing_distance_fraction=None,
    )
    horizon_only = await application.run_cycle()
    assert horizon_only.orders_filled == 1
    plan = await trading.get_exit_plan(selected)
    assert plan is not None
    assert plan.stop_loss_price is None
    assert plan.take_profit_price is None
    assert plan.trailing_activation_price is None
    assert plan.horizon_exit_at is not None
    await trading.close()
    application.close()

    trailing_app_path, trailing_paper_path, trailing_selected, _, _ = (
        await leave_unprotected_partial_entry(
            tmp_path / "trailing-only",
            monkeypatch,
        )
    )
    intent_store = ApplicationRunStore(str(trailing_app_path))
    intent_key = _protection_intent_state_key(trailing_selected)
    serialized = intent_store.get_state_value(intent_key)
    assert serialized is not None
    payload = json.loads(serialized)
    payload["stop_loss_fraction"] = None
    payload["take_profit_fraction"] = None
    payload["horizon_exit_at"] = None
    payload["trailing_activation_fraction"] = "0.05"
    payload["trailing_distance_fraction"] = "0.02"
    intent_store.set_state_value(
        intent_key,
        json.dumps(payload, separators=(",", ":"), sort_keys=True),
        BASE,
    )
    intent_store.close()

    trailing_application, trailing_trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
        database_path=str(trailing_app_path),
        paper_database_path=str(trailing_paper_path),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
        order_expiry_seconds=1,
    )
    await trailing_application.run_cycle()
    trailing_plan = await trailing_trading.get_exit_plan(trailing_selected)
    assert trailing_plan is not None
    assert trailing_plan.stop_loss_price is None
    assert trailing_plan.take_profit_price is None
    assert trailing_plan.trailing_activation_price is not None
    assert trailing_plan.trailing_distance_fraction == Decimal("0.02")
    assert trailing_plan.horizon_exit_at is None
    await trailing_trading.close()
    trailing_application.close()


@pytest.mark.asyncio
async def test_run_forever_runs_independent_protective_monitor(monkeypatch) -> None:
    application, trading, _ = make_application_runtime(
        with_model=True,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
    )
    first_cycle = await application.run_cycle()
    assert first_cycle.orders_filled == 1
    assert len(trading.store.list_exit_plans()) == 1

    application.config = replace(
        application.config,
        cycle_interval_seconds=60.0,
        protective_exit_check_interval_seconds=1.0,
    )
    original_process = trading.process_protective_exits
    observed_modes: list[bool] = []

    async def record_monitor_mode(*, advance_open_orders: bool = True):
        observed_modes.append(advance_open_orders)
        return await original_process(advance_open_orders=advance_open_orders)

    monkeypatch.setattr(trading, "process_protective_exits", record_monitor_mode)
    scheduler_task = asyncio.create_task(application.run_forever())
    try:
        async def wait_for_monitor_pass() -> None:
            while (
                False not in observed_modes
                or application.health_snapshot().protective_exit_monitor_checks < 1
            ):
                await asyncio.sleep(0.01)

        await asyncio.wait_for(wait_for_monitor_pass(), timeout=4)
        health = application.health_snapshot()
        assert health.protective_exit_monitor_running is True
        assert health.protective_exit_monitor_interval_seconds == 1.0
        assert health.protective_exit_monitor_checks >= 1
        assert health.protective_exit_monitor_errors == 0
    finally:
        application.request_stop()
        await asyncio.wait_for(scheduler_task, timeout=5)
        await trading.close()
        application.close()

    assert False in observed_modes
    assert application.health_snapshot().protective_exit_monitor_running is False


def test_model_training_runtime_config_loads_and_validates_schedule() -> None:
    config = ModelTrainingRuntimeConfig.from_env(
        {
            "APP_MODEL_TRAINING_ENABLED": "false",
            "APP_MODEL_TRAINING_INTERVAL_SECONDS": "7200",
            "APP_MODEL_TRAINING_RETRY_SECONDS": "300",
            "APP_MODEL_TRAINING_HISTORY_CANDLE_LIMIT": "12000",
            "APP_MODEL_TRAINING_MAX_INSTRUMENTS": "3",
            "APP_MODEL_TRAINING_MAX_EXAMPLES": "1000",
            "APP_MODEL_TRAINING_SNAPSHOT_MULTIPLIER": "3",
            "APP_MODEL_TRAINING_MAX_OBSERVATIONS": "180000",
            "APP_MODEL_TRAINING_MIN_LABELLED": "1000",
            "APP_MODEL_MINIMUM_CALIBRATION_CLASS_SAMPLES": "7",
            "APP_MODEL_MAXIMUM_CALIBRATION_ECE": "0.12",
            "APP_MODEL_TRAINING_EPOCHS": "40",
            "APP_MODEL_FEATURE_ABLATION_ENABLED": "true",
            "APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS": "2",
        }
    )

    assert config.enabled is False
    assert ModelTrainingRuntimeConfig().enabled is False
    assert ModelTrainingRuntimeConfig.from_env({}).enabled is False
    assert ModelTrainingRuntimeConfig.from_env(
        {"APP_MODEL_TRAINING_ENABLED": "true"}
    ).enabled is True
    assert config.interval_seconds == 7200
    assert config.retry_interval_seconds == 300
    assert config.history_candle_limit == 12000
    assert config.maximum_instruments_per_run == 3
    assert ModelTrainingRuntimeConfig().maximum_instruments_per_run == 0
    assert ModelTrainingRuntimeConfig.from_env({}).maximum_instruments_per_run == 0
    assert ModelTrainingRuntimeConfig.from_env({
        "APP_MODEL_TRAINING_MAX_INSTRUMENTS": "0",
    }).maximum_instruments_per_run == 0
    assert config.maximum_examples_per_horizon == 1000
    assert config.historical_snapshot_multiplier == 3
    assert config.maximum_observations_per_instrument == 180000
    assert config.maximum_feature_snapshots_per_instrument(3) == 1786
    assert config.instrument_holdout_fraction == 0.20
    assert config.promotion_policy.minimum_calibration_class_samples == 7
    assert config.promotion_policy.maximum_calibration_ece == Decimal("0.12")
    assert config.training_epochs == 40
    assert config.feature_ablation_enabled is True
    assert config.feature_ablation_max_horizons == 2
    with pytest.raises(ValueError, match="invalid numeric setting"):
        ModelTrainingRuntimeConfig.from_env({
            "APP_MODEL_TRAINING_MAX_INSTRUMENTS": "-1",
        })
    with pytest.raises(ValueError, match=r"zero \(all discovered\) or positive"):
        ModelTrainingRuntimeConfig(maximum_instruments_per_run=-1)
    assert ModelTrainingRuntimeConfig().maximum_concurrent_instruments == 4
    assert ModelTrainingRuntimeConfig.from_env({
        "APP_MODEL_TRAINING_WORKERS": "2",
    }).maximum_concurrent_instruments == 2
    with pytest.raises(ValueError, match="invalid numeric setting"):
        ModelTrainingRuntimeConfig.from_env({"APP_MODEL_TRAINING_WORKERS": "9"})
    with pytest.raises(ValueError, match="between 1 and 8"):
        ModelTrainingRuntimeConfig(maximum_concurrent_instruments=9)
    with pytest.raises(ValueError, match="between 1 and 200000"):
        ModelTrainingRuntimeConfig(maximum_observations_per_instrument=200001)
    with pytest.raises(ValueError, match="true or false"):
        ModelTrainingRuntimeConfig.from_env({"APP_MODEL_TRAINING_ENABLED": "yes"})
    with pytest.raises(ValueError, match="true or false"):
        ModelTrainingRuntimeConfig.from_env({
            "APP_MODEL_FEATURE_ABLATION_ENABLED": "yes",
        })
    with pytest.raises(ValueError, match="horizon limit"):
        ModelTrainingRuntimeConfig(feature_ablation_max_horizons=9)
    with pytest.raises(ValueError, match="between 1 and 4"):
        ModelTrainingRuntimeConfig(historical_snapshot_multiplier=5)
    with pytest.raises(ValueError, match="between 1 and 4"):
        ModelTrainingRuntimeConfig(historical_snapshot_multiplier=0)
    with pytest.raises(ValueError, match="invalid numeric setting"):
        ModelTrainingRuntimeConfig.from_env({
            "APP_MODEL_MAXIMUM_CALIBRATION_ECE": "1.5",
        })
    with pytest.raises(ValueError, match="retry_interval_seconds"):
        ModelTrainingRuntimeConfig(instrument_holdout_fraction=0.0, retry_interval_seconds=0)
    with pytest.raises(ValueError, match="split fractions"):
        ModelTrainingRuntimeConfig(instrument_holdout_fraction=0.0, minimum_labelled_examples=110)

    alternate_split = ModelTrainingRuntimeConfig(instrument_holdout_fraction=0.0, 
        minimum_labelled_examples=150,
        training_fraction=0.6,
        validation_fraction=0.2,
    )
    assert alternate_split.minimum_labelled_examples == 150


@pytest.mark.asyncio
async def test_training_uses_full_universe_independent_of_live_batch_cap() -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    application.config = replace(application.config, maximum_instruments_per_cycle=2)
    instruments = tuple(
        Instrument(
            exchange_id="binance",
            symbol=f"ALT{index:03d}/USDT",
            base_asset=f"ALT{index:03d}",
            quote_asset="USDT",
            product_type="spot",
            supports_long=True,
            supports_short=False,
        )
        for index in range(75)
    )

    live_batch = application._select_instrument_batch(instruments, "live-test")
    full_training_universe = application._select_training_instruments(
        instruments,
        "training-all-test",
        0,
    )
    capped_training_batch = application._select_training_instruments(
        instruments,
        "training-capped-test",
        30,
    )

    assert len(live_batch) == 2
    assert len(full_training_universe) == 75
    assert {item.symbol for item in full_training_universe} == {
        item.symbol for item in instruments
    }
    assert len(capped_training_batch) == 30

    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_scheduled_training_uses_bounded_parallel_instrument_workers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import threading

    application, trading, _ = make_application_runtime(with_model=False)
    instruments = tuple(
        Instrument(
            exchange_id="binance",
            symbol=f"PAR{index:03d}/USDT",
            base_asset=f"PAR{index:03d}",
            quote_asset="USDT",
            product_type="spot",
            supports_long=True,
            supports_short=False,
        )
        for index in range(6)
    )
    rows = {
        item.symbol: tuple(
            candle(index, selected_instrument=item)
            for index in range(25)
        )
        for item in instruments
    }
    application.market.instruments = instruments
    application.market.candles_by_symbol = rows
    application.market.repository = ApplicationFixtureRepository(rows)
    application.model_registry = SQLiteModelRegistry(":memory:")
    application.learning_module = _test_learning_module()
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,
        instrument_holdout_fraction=0.0,
        history_candle_limit=100,
        maximum_concurrent_instruments=3,
        minimum_labelled_examples=1000,
    )

    active_workers = 0
    maximum_active_workers = 0
    active_lock = threading.Lock()

    def concurrent_feature_builder(
        *args: object,
        **kwargs: object,
    ) -> tuple[MarketAnalysis, ...]:
        nonlocal active_workers, maximum_active_workers
        with active_lock:
            active_workers += 1
            maximum_active_workers = max(maximum_active_workers, active_workers)
        try:
            threading.Event().wait(0.05)
            return ()
        finally:
            with active_lock:
                active_workers -= 1

    monkeypatch.setattr(
        application.learning_module,
        "build_historical_analysis",
        concurrent_feature_builder,
    )
    monkeypatch.setattr(
        application.learning_module,
        "label_historical_examples",
        lambda *args, **kwargs: (),
    )

    result = await application.run_training_cycle(
        instruments,
        cycle_id="parallel-training-workers",
        force=True,
    )

    assert result is not None
    assert result.instruments_considered == 6
    assert result.instruments_with_history == 6
    assert 2 <= maximum_active_workers <= 3
    status = application.training_status()
    assert status is not None
    assert status["maximum_concurrent_instruments"] == 3

    await trading.close()
    application.close()
    application.model_registry.close()


def test_snapshot_multiplier_increases_pre_split_coverage_without_changing_fit_cap() -> None:
    baseline = ModelTrainingRuntimeConfig()
    expanded = replace(baseline, historical_snapshot_multiplier=3)

    baseline_budget = baseline.maximum_feature_snapshots_per_instrument(30)
    expanded_budget = expanded.maximum_feature_snapshots_per_instrument(30)

    assert expanded_budget == baseline_budget * 3
    assert expanded.maximum_examples_per_horizon == baseline.maximum_examples_per_horizon
    assert expanded.maximum_examples_per_horizon == 30000


@pytest.mark.asyncio
async def test_scheduled_training_retries_insufficient_history_without_spamming() -> None:
    application, trading, selected = make_application_runtime(with_model=False)
    registry = SQLiteModelRegistry(":memory:")
    application.model_registry = registry
    application.learning_module = _test_learning_module()
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,instrument_holdout_fraction=0.0, 
        interval_seconds=86400,
        retry_interval_seconds=3600,
        history_candle_limit=100,
        maximum_instruments_per_run=1,
    )
    application.market.repository.candles_by_symbol.clear()

    first = await application.run_training_cycle(
        (selected,),
        cycle_id="training-retry-first",
    )
    assert first is not None
    assert first.status == "insufficient_history"
    assert first.instruments_considered == 1
    assert first.instruments_with_history == 0
    assert application.training_status() is not None
    assert application.training_status()["status"] == "insufficient_history"
    assert registry.model_versions() == ()

    immediate = await application.run_training_cycle(
        (selected,),
        cycle_id="training-retry-too-soon",
    )
    assert immediate is None

    application.clock.current += timedelta(hours=1)
    retried = await application.run_training_cycle(
        (selected,),
        cycle_id="training-retry-after-interval",
    )
    assert retried is not None
    assert retried.status == "insufficient_history"
    assert retried.training_id != first.training_id
    await trading.close()
    application.close()
    registry.close()


@pytest.mark.asyncio
async def test_scheduled_training_builds_candidate_from_completed_stored_candles() -> None:
    application, trading, selected = make_application_runtime(with_model=False)
    registry = SQLiteModelRegistry(":memory:")
    application.model_registry = registry
    application.learning_module = _test_learning_module(
        model_trainer=LinearModelTrainer(
            LinearModelTrainingConfig(
                epochs=30,
                learning_rate=0.03,
                l2_penalty=0.002,
                minimum_training_samples=60,
                minimum_calibration_samples=20,
            )
        )
    )
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,instrument_holdout_fraction=0.0, 
        history_candle_limit=400,
        maximum_instruments_per_run=1,
        maximum_examples_per_horizon=300,
        minimum_labelled_examples=200,
        training_epochs=30,
        feature_ablation_enabled=True,
        feature_ablation_max_horizons=1,
    )

    price_pattern = (
        Decimal("100"),
        Decimal("102"),
        Decimal("102"),
        Decimal("98"),
        Decimal("100"),
        Decimal("100"),
        Decimal("99"),
        Decimal("99"),
        Decimal("101"),
        Decimal("100"),
    )
    history: list[Candle] = []
    for index in range(360):
        price = price_pattern[index % len(price_pattern)]
        if index % 13 == 0:
            high = price * Decimal("1.06")
            low = price * Decimal("0.94")
        else:
            high = price * Decimal("1.002")
            low = price * Decimal("0.998")
        history.append(
            candle(
                index,
                close=str(price),
                high=str(high),
                low=str(low),
                selected_instrument=selected,
            )
        )
    application.market.candles_by_symbol[selected.symbol] = tuple(history)
    application.market.repository.candles_by_symbol = application.market.candles_by_symbol
    application.clock.current = history[-1].close_time + timedelta(milliseconds=1)

    result = await application.run_training_cycle(
        (selected,),
        cycle_id="training-stored-history-candidate",
        force=True,
    )

    assert result is not None
    assert result.instruments_with_history == 1
    assert result.labelled_examples_by_horizon[0][1] >= 200
    assert (
        result.non_overlapping_examples_by_horizon[0][1]
        <= result.labelled_examples_by_horizon[0][1]
    )
    assert (
        result.overlapping_outcome_windows_purged_by_horizon[0][1]
        == result.labelled_examples_by_horizon[0][1]
        - result.non_overlapping_examples_by_horizon[0][1]
    )
    assert result.candidates_registered == 1
    assert result.status in {"promoted", "candidate_rejected"}
    training_status = application.training_status()
    assert training_status is not None
    assert training_status["instruments_processed"] == 1
    assert training_status["maximum_examples_per_instrument"] == 429
    assert training_status["progress_fraction"] == 1.0
    assert training_status["corporate_action_catalogue"]["version"] == (
        "pytest-complete-empty-events-v1"
    )
    assert len(training_status["corporate_action_catalogue"]["fingerprint"]) == 64
    assert training_status["corporate_action_exclusions"]["total_exclusions"] >= 1
    assert training_status["corporate_action_exclusions"]["totals_by_reason"][
        "incomplete_forward_horizon"
    ] >= 1
    assert training_status["training_data_sampling"] == (
        "uniform_time_span_with_non_overlapping_horizon_outcomes"
    )
    calibration_by_horizon = training_status["calibration_diagnostics_by_horizon"]
    assert HORIZON_1M.name in calibration_by_horizon
    horizon_calibration = calibration_by_horizon[HORIZON_1M.name]
    assert "surge" in horizon_calibration
    assert isinstance(horizon_calibration["surge"]["rejection_reasons"], list)
    assert result.feature_ablation_enabled is True
    assert result.feature_ablation_horizons_run == 1
    assert len(result.feature_ablation_results) == 12
    assert result.feature_ablation_results[0]["experiment"] == "baseline"
    assert [
        item["experiment"] for item in result.feature_ablation_results[6:12]
    ] == [
        "early_surge_research_head",
        "early_surge_price_structure",
        "early_surge_spot_flow",
        "early_surge_spot_depth",
        "early_surge_volatility",
        "early_surge_all_market_features",
    ]
    assert result.feature_ablation_results[0]["status"] == "completed"
    assert result.candidates_registered == 1
    versions = registry.model_versions(HORIZON_1M.name)
    assert len(versions) == 1
    assert versions[0]["status"] in {"candidate", "active"}
    assert versions[0]["surge_probability_threshold"] == "0.70"
    assert "surge_average_precision" in versions[0]
    assert "strategy_signal_count" in versions[0]
    assert "strategy_gross_mean_return" in versions[0]
    assert "estimated_net_strategy_mean_return" in versions[0]
    assert "selected_signals_with_spread" in versions[0]
    assert "test_rows_with_spread" in versions[0]
    assert versions[0]["corporate_action_catalogue_version"] == (
        "pytest-complete-empty-events-v1"
    )
    assert len(versions[0]["corporate_action_catalogue_fingerprint"]) == 64
    assert int(versions[0]["corporate_action_exclusion_count"]) >= 1
    assert json.loads(
        versions[0]["corporate_action_exclusion_reasons"]
    )["incomplete_forward_horizon"] >= 1
    assert "test_row_spread_coverage" in versions[0]
    await trading.close()
    application.close()
    registry.close()


@pytest.mark.asyncio
async def test_training_retries_immediately_when_horizon_configuration_changes() -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    registry = SQLiteModelRegistry(":memory:")
    application.config = replace(
        application.config,
        prediction_horizons=(HORIZON_1M, HORIZON_90M),
    )
    application.model_registry = registry
    application.learning_module = _test_learning_module()
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,instrument_holdout_fraction=0.0, 
        history_candle_limit=100,
        maximum_instruments_per_run=1,
    )
    now = application.clock.now_utc()
    application.store.set_state_value(
        "model-training:last-summary",
        json.dumps(
            {
                "status": "promoted",
                "completed_at": now.isoformat(),
                "surge_label_version": 2,
                "labelled_examples_by_horizon": {
                    "1h": 300,
                    "4h": 300,
                    "24h": 300,
                },
            }
        ),
        now,
    )

    try:
        result = await application.run_training_cycle((), force=False)
        assert result is not None
        assert result.status == "insufficient_history"
        assert result.labelled_examples_by_horizon == (("1m", 0), ("90m", 0))
    finally:
        await trading.close()
        application.close()
        registry.close()


@pytest.mark.asyncio
async def test_training_retries_immediately_after_training_config_changes() -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    registry = SQLiteModelRegistry(":memory:")
    application.model_registry = registry
    application.learning_module = _test_learning_module()
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,
        instrument_holdout_fraction=0.20,
        interval_seconds=86400,
        retry_interval_seconds=3600,
        history_candle_limit=100,
        maximum_instruments_per_run=10,
    )
    now = application.clock.now_utc()
    application.store.set_state_value(
        "model-training:last-summary",
        json.dumps(
            {
                "status": "insufficient_labels",
                "surge_label_version": 2,
                "completed_at": now.isoformat(),
                "labelled_examples_by_horizon": {
                    horizon.name: 300
                    for horizon in application.config.prediction_horizons
                },
                # A result without a configuration fingerprint predates this safeguard.
            }
        ),
        now,
    )

    try:
        result = await application.run_training_cycle((), force=False)
        assert result is not None
        assert result.status == "insufficient_history"
        assert result.training_id != ""
        training_status = application.training_status()
        assert training_status is not None
        fingerprint = training_status["training_config_fingerprint"]
        assert isinstance(fingerprint, str)
        assert len(fingerprint) == 64
        assert training_status["model_candidate_evaluation_version"] == 3
    finally:
        await trading.close()
        application.close()
        registry.close()


@pytest.mark.asyncio
async def test_training_retries_immediately_when_market_feature_definition_changes() -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    registry = SQLiteModelRegistry(":memory:")
    labeler = _test_labeler()
    application.model_registry = registry
    application.learning_module = _test_learning_module(outcome_labeler=labeler)
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,
        instrument_holdout_fraction=0.0,
        interval_seconds=86400,
        retry_interval_seconds=3600,
        history_candle_limit=100,
        maximum_instruments_per_run=1,
    )
    now = application.clock.now_utc()
    application.store.set_state_value(
        "model-training:last-summary",
        json.dumps(
            {
                "status": "insufficient_labels",
                "surge_label_version": 3,
                "surge_label_configuration_fingerprint": labeler.configuration_fingerprint,
                "feature_schema_version": 3,
                "calibration_method_version": 2,
                "outcome_sampling_method_version": 2,
                "market_feature_definition_version": 1,
                "training_config_fingerprint": "0" * 64,
                "completed_at": now.isoformat(),
                "labelled_examples_by_horizon": {
                    horizon.name: 300
                    for horizon in application.config.prediction_horizons
                },
            }
        ),
        now,
    )

    try:
        result = await application.run_training_cycle((), force=False)
        assert result is not None
        assert result.status == "insufficient_history"
        status = application.training_status()
        assert status is not None
        assert status["market_feature_definition_version"] == 13
        assert status["outcome_sampling_method_version"] == 6
        assert status["training_config_fingerprint"] != "0" * 64
    finally:
        await trading.close()
        application.close()
        registry.close()


@pytest.mark.asyncio
async def test_training_retries_immediately_when_surge_stop_configuration_changes() -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    registry = SQLiteModelRegistry(":memory:")
    original_labeler = _test_labeler(
        surge_stop_loss_fraction=Decimal("0.06")
    )
    application.model_registry = registry
    application.learning_module = _test_learning_module(
        outcome_labeler=original_labeler
    )
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,
        instrument_holdout_fraction=0.0,
        interval_seconds=86400,
        retry_interval_seconds=3600,
        history_candle_limit=100,
        maximum_instruments_per_run=1,
    )
    now = application.clock.now_utc()
    application.store.set_state_value(
        "model-training:last-summary",
        json.dumps(
            {
                "status": "insufficient_labels",
                "surge_label_version": 3,
                "surge_label_configuration_fingerprint": (
                    original_labeler.configuration_fingerprint
                ),
                "training_config_fingerprint": "0" * 64,
                "completed_at": now.isoformat(),
                "labelled_examples_by_horizon": {
                    horizon.name: 300
                    for horizon in application.config.prediction_horizons
                },
            }
        ),
        now,
    )

    changed_labeler = _test_labeler(
        surge_stop_loss_fraction=Decimal("0.03")
    )
    application.config = replace(
        application.config,
        stop_loss_fraction=Decimal("0.03"),
    )
    application.learning_module.outcome_labeler = changed_labeler
    try:
        result = await application.run_training_cycle((), force=False)
        assert result is not None
        assert result.status == "insufficient_history"
        status = application.training_status()
        assert status is not None
        assert status["surge_label_configuration_fingerprint"] == (
            changed_labeler.configuration_fingerprint
        )
        assert status["training_config_fingerprint"] != "0" * 64
    finally:
        await trading.close()
        application.close()
        registry.close()


@pytest.mark.asyncio
async def test_training_retries_immediately_for_legacy_surge_label_version() -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    registry = SQLiteModelRegistry(":memory:")
    application.model_registry = registry
    application.learning_module = _test_learning_module()
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,instrument_holdout_fraction=0.0, 
        interval_seconds=86400,
        retry_interval_seconds=3600,
        history_candle_limit=100,
        maximum_instruments_per_run=1,
    )
    now = application.clock.now_utc()
    application.store.set_state_value(
        "model-training:last-summary",
        json.dumps(
            {
                "status": "promoted",
                "completed_at": now.isoformat(),
                "labelled_examples_by_horizon": {
                    "5m": 300,
                    "30m": 300,
                    "1h": 300,
                    "4h": 300,
                    "8h": 300,
                    "12h": 300,
                    "18h": 300,
                    "24h": 300,
                },
                # Previous training summaries did not identify the surge definition.
            }
        ),
        now,
    )

    try:
        result = await application.run_training_cycle((), force=False)
        assert result is not None
        assert result.status == "insufficient_history"
        assert result.labelled_examples_by_horizon == tuple(
            (horizon.name, 0) for horizon in application.config.prediction_horizons
        )
    finally:
        await trading.close()
        application.close()
        registry.close()


@pytest.mark.asyncio
async def test_training_retries_when_promoted_models_are_missing_from_registry() -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    registry = SQLiteModelRegistry(":memory:")
    application.model_registry = registry
    application.learning_module = _test_learning_module()
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,
        instrument_holdout_fraction=0.0,
        interval_seconds=86400,
        retry_interval_seconds=3600,
        history_candle_limit=100,
        maximum_instruments_per_run=1,
    )
    now = application.clock.now_utc()
    application.store.set_state_value(
        "model-training:last-summary",
        json.dumps(
            {
                "status": "promoted",
                "surge_label_version": 2,
                "completed_at": now.isoformat(),
                "labelled_examples_by_horizon": {
                    "5m": 300,
                    "30m": 300,
                    "1h": 300,
                    "4h": 300,
                    "8h": 300,
                    "12h": 300,
                    "18h": 300,
                    "24h": 300,
                },
            }
        ),
        now,
    )

    try:
        result = await application.run_training_cycle((), force=False)
        assert result is not None
        assert result.status == "insufficient_history"
        assert result.training_id != ""
    finally:
        await trading.close()
        application.close()
        registry.close()


@pytest.mark.asyncio
async def test_partial_active_model_coverage_retries_on_short_interval() -> None:
    test_labeler = _test_labeler()
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=80,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="partial-schedule-model",
        model_version="1.0.0",
        surge_label_configuration_fingerprint=test_labeler.configuration_fingerprint,
    )
    registry = SQLiteModelRegistry(":memory:")
    registry.register_candidate(candidate)
    registry.promote_candidate(
        "partial-schedule-model",
        "1.0.0",
        ModelPromotionPolicy(require_disjoint_test_instruments=False, 
            minimum_training_instruments=1,
            minimum_test_samples=30,

            maximum_surge_brier_score=Decimal("1"),
            minimum_prediction_interval_coverage=Decimal("0"),
        ),
    )

    application, trading, selected = make_application_runtime(with_model=False)
    application.config = replace(
        application.config,
        prediction_horizons=(
            HORIZON_1M,
            PredictionHorizon("1d", timedelta(days=1)),
        ),
    )
    application.model_registry = registry
    application.learning_module = _test_learning_module(outcome_labeler=test_labeler)
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,instrument_holdout_fraction=0.0, 
        interval_seconds=86400,
        retry_interval_seconds=3600,
        history_candle_limit=100,
        maximum_instruments_per_run=1,
    )

    first = await application.run_training_cycle(
        (selected,),
        cycle_id="partial-training-first",
        force=True,
    )
    assert first is not None
    assert first.status == "partial_promotion"
    assert application.prediction is not None
    assert application.health_snapshot().model_ready is True
    assert registry.get_active_model(HORIZON_1M.name) is not None
    assert registry.get_active_model("1d") is None

    immediate = await application.run_training_cycle(
        (selected,),
        cycle_id="partial-training-too-soon",
    )
    assert immediate is None

    application.clock.current += timedelta(hours=1)
    retried = await application.run_training_cycle(
        (selected,),
        cycle_id="partial-training-after-retry",
    )
    assert retried is not None
    assert retried.status == "partial_promotion"
    assert retried.training_id != first.training_id
    await trading.close()
    application.close()
    registry.close()


@pytest.mark.asyncio
async def test_scheduled_training_records_insufficient_labels_after_warmup() -> None:
    application, trading, selected = make_application_runtime(with_model=False)
    registry = SQLiteModelRegistry(":memory:")
    application.model_registry = registry
    application.learning_module = _test_learning_module()
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,instrument_holdout_fraction=0.0, 
        history_candle_limit=30,
        maximum_instruments_per_run=1,
        minimum_labelled_examples=200,
    )

    result = await application.run_training_cycle(
        (selected,),
        cycle_id="training-warmed-up-insufficient-labels",
    )
    assert result is not None
    assert result.status == "insufficient_labels"
    assert result.instruments_with_history == 1
    assert result.labelled_examples_by_horizon[0][1] < 200
    assert registry.model_versions() == ()
    training_scope = "|".join(("model-training", "binance", "crypto", "USDT", "1m"))
    assert application.store.get_rotation_cursor(training_scope) == (
        "binance|crypto|spot|BTC/USDT"
    )
    await trading.close()
    application.close()
    registry.close()


@pytest.mark.asyncio
async def test_application_cycle_invokes_persisted_training_scheduler() -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    registry = SQLiteModelRegistry(":memory:")
    application.model_registry = registry
    application.learning_module = _test_learning_module()
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,instrument_holdout_fraction=0.0, 
        interval_seconds=86400,
        retry_interval_seconds=3600,
        history_candle_limit=100,
        maximum_instruments_per_run=1,
    )

    cycle = await application.run_cycle()

    assert cycle.status == "completed"
    assert cycle.no_trade_decisions == 1
    assert cycle.orders_submitted == 0
    training = application.training_status()
    assert training is not None
    assert training["status"] == "insufficient_labels"
    assert training["instruments_with_history"] == 1
    assert registry.model_versions() == ()
    await trading.close()
    application.close()
    registry.close()


@pytest.mark.asyncio
async def test_continuous_runtime_does_not_wait_for_background_training(monkeypatch) -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    registry = SQLiteModelRegistry(":memory:")
    application.model_registry = registry
    application.learning_module = _test_learning_module()
    application.model_training_config = ModelTrainingRuntimeConfig(
        enabled=True,instrument_holdout_fraction=0.0, 
        history_candle_limit=100,
        maximum_instruments_per_run=1,
    )
    application.config = replace(
        application.config,
        cycle_interval_seconds=0.01,
    )

    training_started = asyncio.Event()
    release_training = asyncio.Event()
    training_finished = asyncio.Event()

    async def blocked_training(
        instruments: tuple[Instrument, ...],
        *,
        cycle_id: str | None = None,
        force: bool = False,
    ) -> None:
        training_started.set()
        await release_training.wait()
        training_finished.set()

    monkeypatch.setattr(application, "run_training_cycle", blocked_training)
    runtime_task = asyncio.create_task(application.run_forever())
    try:
        await asyncio.wait_for(training_started.wait(), timeout=5)

        async def wait_for_another_cycle() -> None:
            while len(application.recent_cycles()) < 2:
                await asyncio.sleep(0.01)

        await asyncio.wait_for(wait_for_another_cycle(), timeout=5)
        assert not training_finished.is_set()
    finally:
        application.request_stop()
        release_training.set()
        await asyncio.wait_for(runtime_task, timeout=5)
        await trading.close()
        application.close()
        registry.close()


@pytest.mark.asyncio
async def test_application_run_history_survives_restart(tmp_path) -> None:
    path = str(tmp_path / "application-audit.sqlite3")
    application, trading, _ = make_application_runtime(
        with_model=False,
        database_path=path,
    )
    summary = await application.run_cycle()
    await trading.close()
    application.close()

    reopened = ApplicationRunStore(path)
    assert reopened.latest_cycle() == summary
    assert reopened.recent_decisions()[0]["direction"] == TradeDirection.NO_TRADE.value
    reopened.close()


def diverse_labelled_example(index: int) -> LabelledTrainingExample:
    """Synthetic but well-formed 3-class outcomes for CPU-model unit tests."""
    base = labelled_example(index, horizon=HORIZON_1M)
    class_index = index % 3
    if class_index == 0:
        direction = TradeDirection.LONG
        return_value = Decimal("0.02")
        high_excursion = Decimal("0.03")
        low_excursion = Decimal("-0.005")
        return_1 = Decimal("0.01")
        rsi = Decimal("70")
        trend = TrendRegime.BULLISH
    elif class_index == 1:
        direction = TradeDirection.SHORT
        return_value = Decimal("-0.02")
        high_excursion = Decimal("0.005")
        low_excursion = Decimal("-0.03")
        return_1 = Decimal("-0.01")
        rsi = Decimal("30")
        trend = TrendRegime.BEARISH
    else:
        direction = TradeDirection.NO_TRADE
        return_value = Decimal("0.0001")
        high_excursion = Decimal("0.005")
        low_excursion = Decimal("-0.005")
        return_1 = Decimal("0")
        rsi = Decimal("50")
        trend = TrendRegime.SIDEWAYS

    features = replace(
        base.features,
        return_1=return_1,
        return_3=return_1 * Decimal("2"),
        sma_5=Decimal("100") + (return_1 * Decimal("100")),
        sma_20=Decimal("100"),
        rsi_14=rsi,
        atr_14=Decimal("1"),
        realised_volatility_20=Decimal("0.01") + (Decimal(index % 4) / Decimal("1000")),
        volume_ratio_20=Decimal("0.8") + (Decimal(index % 5) / Decimal("10")),
        order_book_imbalance=return_1 * Decimal("10"),
        trend_regime=trend,
        trend_strength=return_1,
    )
    outcome = replace(
        base.outcome,
        exit_price=Decimal("100") * (Decimal("1") + return_value),
        realised_return=return_value,
        maximum_favourable_return=high_excursion,
        maximum_adverse_return=low_excursion,
        direction=direction,
        # Keep the synthetic surge target learnable from the feature pattern.
        is_surge=class_index == 0,
        time_to_surge_seconds=(
            Decimal("10") if class_index == 0 else None
        ),
    )
    return LabelledTrainingExample(features=features, outcome=outcome)


def diverse_walk_forward_split() -> WalkForwardSplit:
    examples = tuple(diverse_labelled_example(index) for index in range(120))
    validation_start = examples[60].features.as_of
    test_start = examples[90].features.as_of
    return WalkForwardSplit(
        training=examples[:60],
        validation=examples[60:90],
        test=examples[90:],
        purged_training_count=0,
        purged_validation_count=0,
        validation_start=validation_start,
        test_start=test_start,
    )


def test_temporal_splitter_keeps_held_out_instruments_out_of_fit_and_validation() -> None:
    examples: list[LabelledTrainingExample] = []
    for asset_index in range(8):
        selected = Instrument(
            exchange_id="binance",
            symbol=f"COIN{asset_index}/USDT",
            base_asset=f"COIN{asset_index}",
            quote_asset="USDT",
            product_type="spot",
            supports_long=True,
            supports_short=False,
        )
        for index in range(120):
            example = diverse_labelled_example(index)
            examples.append(
                LabelledTrainingExample(
                    features=replace(example.features, instrument=selected),
                    outcome=replace(example.outcome, instrument=selected),
                )
            )

    split = TemporalDatasetSplitter().split(
        tuple(examples),
        instrument_holdout_fraction=0.25,
        minimum_training_instruments=5,
    )
    training_ids = {
        _instrument_key_for_test(item.features.instrument) for item in split.training
    }
    validation_ids = {
        _instrument_key_for_test(item.features.instrument) for item in split.validation
    }
    test_ids = {
        _instrument_key_for_test(item.features.instrument) for item in split.test
    }
    assert len(training_ids) >= 5
    assert training_ids.isdisjoint(test_ids)
    assert validation_ids.isdisjoint(test_ids)
    assert set(split.held_out_instruments) == test_ids
    assert len(test_ids) == 2


def _instrument_key_for_test(selected: Instrument) -> str:
    return "|".join((
        selected.exchange_id,
        selected.market_type,
        selected.product_type,
        selected.symbol,
    ))


def test_grouped_feature_ablation_uses_identical_temporal_partitions() -> None:
    split = diverse_walk_forward_split()

    def enrich(
        examples: tuple[LabelledTrainingExample, ...],
        offset: int,
    ) -> tuple[LabelledTrainingExample, ...]:
        enriched: list[LabelledTrainingExample] = []
        for index, example in enumerate(examples):
            marker = Decimal((index + offset) % 7)
            enriched.append(
                replace(
                    example,
                    features=replace(
                        example.features,
                        additional_features={
                            "price_structure.breakout_distance_5_bars": (
                                marker - Decimal("3")
                            ) / Decimal("1000"),
                            "spot_flow.quote_imbalance_5_bars": (
                                marker - Decimal("3")
                            ) / Decimal("10"),
                            "spot_depth.quote_imbalance_5_levels_1_bars": (
                                marker - Decimal("2")
                            ) / Decimal("10"),
                            "volatility.realised_60_bars": (
                                marker + Decimal("1")
                            ) / Decimal("100"),
                        },
                    ),
                )
            )
        return tuple(enriched)

    split = replace(
        split,
        training=enrich(split.training, 0),
        validation=enrich(split.validation, 60),
        test=enrich(split.test, 90),
    )
    learning = _test_learning_module(
        model_trainer=LinearModelTrainer(
            LinearModelTrainingConfig(
                epochs=30,
                minimum_training_samples=30,
                minimum_calibration_samples=15,
                minimum_calibration_class_samples=1,
                maximum_calibration_ece=1.0,
            )
        )
    )

    results = learning.run_feature_ablation_study(
        split,
        model_id_prefix="research-ablation-test",
        model_version="fixed-split-1",
    )

    assert [item["experiment"] for item in results] == [
        "baseline",
        "price_structure",
        "spot_flow",
        "spot_depth",
        "volatility",
        "all_market_features",
        "early_surge_research_head",
        "early_surge_price_structure",
        "early_surge_spot_flow",
        "early_surge_spot_depth",
        "early_surge_volatility",
        "early_surge_all_market_features",
    ]
    (
        baseline,
        price,
        flow,
        depth,
        volatility,
        all_features,
        early_head,
        early_price,
        early_flow,
        early_depth,
        early_volatility,
        early_all_features,
    ) = results
    assert baseline["status"] == "completed"
    assert baseline["additional_feature_count"] == 0
    for item in (baseline, price, flow, depth, volatility, all_features):
        assert item["training_sample_count"] == 60
        assert item["validation_sample_count"] == 30
        assert item["test_sample_count"] == 30
        assert item["surge_probability_threshold"] == "0.70"
        assert item["surge_brier_score"] is not None
    for family, item in (
        ("price_structure", price),
        ("spot_flow", flow),
        ("spot_depth", depth),
        ("volatility", volatility),
    ):
        assert item["status"] == "completed"
        assert item["included_feature_families"] == [family]
        assert item["additional_feature_count"] > 0
        assert all(
            str(name).startswith(family + ".")
            for name in item["additional_feature_names"]
        )
    assert all_features["status"] == "completed"
    assert all_features["included_feature_families"] == [
        "price_structure",
        "spot_flow",
        "spot_depth",
        "volatility",
    ]

    early_heads = (
        early_head,
        early_price,
        early_flow,
        early_depth,
        early_volatility,
        early_all_features,
    )
    assert [item["included_feature_families"] for item in early_heads] == [
        [],
        ["price_structure"],
        ["spot_flow"],
        ["spot_depth"],
        ["volatility"],
        ["price_structure", "spot_flow", "spot_depth", "volatility"],
    ]
    for item in early_heads:
        assert item["status"] == "completed"
        assert item["calibrated"] is True
        assert item["training_sample_count"] == 60
        assert item["validation_sample_count"] == 30
        assert item["test_sample_count"] == 30
        assert item["training_early_surge_positive_count"] == 20
        assert item["test_early_surge_positive_count"] == 10
        assert item["test_early_surge_negative_count"] == 20
        assert item["test_brier_score"] is not None
        assert item["test_average_precision"] is not None
    assert early_price["feature_count"] > early_head["feature_count"]
    assert early_flow["feature_count"] > early_head["feature_count"]
    assert early_depth["feature_count"] > early_head["feature_count"]
    assert early_volatility["feature_count"] > early_head["feature_count"]
    assert early_all_features["feature_count"] > early_price["feature_count"]

    assert all_features["additional_feature_count"] > price["additional_feature_count"]


def test_temperature_calibration_searches_a_dense_logarithmic_range() -> None:
    temperatures = LinearModelTrainer._TEMPERATURES

    assert len(temperatures) == 81
    assert temperatures[0] == pytest.approx(0.1)
    assert temperatures[-1] == pytest.approx(10.0)
    assert all(
        left < right
        for left, right in zip(temperatures, temperatures[1:], strict=False)
    )


def test_linear_model_trains_calibrates_and_serialises_without_test_leakage() -> None:
    split = diverse_walk_forward_split()
    trainer = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=120,
            learning_rate=0.04,
            l2_penalty=0.002,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    )

    candidate = trainer.train_candidate(
        split,
        model_id="surge-only-baseline",
        model_version="1.0.0",
    )

    assert candidate.artifact.calibrated
    assert candidate.training_sample_count == 60
    assert candidate.validation_sample_count == 30
    assert candidate.test_sample_count == 30
    assert candidate.artifact.training_data_cutoff < split.test[0].features.as_of
    assert candidate.artifact.model_schema_version == 2
    assert candidate.artifact.feature_schema_version == 3
    assert set(_BASE_MISSINGNESS_FEATURE_NAMES).issubset(
        candidate.artifact.feature_names
    )
    assert "order_book_imbalance.is_missing" in candidate.artifact.feature_names
    assert candidate.artifact.calibration_expected_calibration_error is not None
    assert candidate.artifact.calibration_expected_calibration_error <= 0.20
    assert candidate.artifact.calibration_surge_positive_count >= 5
    assert candidate.artifact.calibration_surge_negative_count >= 5
    assert len(candidate.artifact.training_instruments) == 1
    calibration = candidate.calibration_diagnostics
    assert calibration is not None
    assert calibration["calibration_method_version"] == 3
    assert calibration["fit_partition_initial_sample_count"] == 15
    assert calibration["fit_partition_purged_sample_count"] == 0
    surge_calibration = calibration["surge"]
    assert surge_calibration["calibrated"] is True
    assert surge_calibration["fit_sample_count"] == 15
    assert surge_calibration["audit_sample_count"] == 15
    assert surge_calibration["fit_positive_count"] >= 5
    assert surge_calibration["fit_negative_count"] >= 5
    assert surge_calibration["audit_positive_count"] >= 5
    assert surge_calibration["audit_negative_count"] >= 5
    assert surge_calibration["audit_expected_calibration_error"] <= 0.20
    assert surge_calibration["temperature"]["search_candidate_count"] == 81
    assert surge_calibration["temperature"]["search_minimum"] == pytest.approx(0.1)
    assert surge_calibration["temperature"]["search_maximum"] == pytest.approx(10.0)
    artifact_payload = json.loads(candidate.artifact.to_json())
    assert artifact_payload["model_schema_version"] == 2
    assert not {
        "direction_weights", "direction_temperature",
        "calibration_direction_expected_calibration_error", "direction_calibrated",
    }.intersection(artifact_payload)
    restored_artifact = LinearModelArtifact.from_json(candidate.artifact.to_json())
    assert restored_artifact == candidate.artifact

    forecast = LinearPredictionModel(restored_artifact).predict(
        split.test[0].features,
        HORIZON_1M,
    )
    assert forecast.calibrated
    assert forecast.training_data_cutoff < forecast.generated_at
    assert Decimal("0") <= forecast.surge_probability <= Decimal("1")
    assert forecast.lower_return_bound <= forecast.expected_return
    assert forecast.expected_return <= forecast.upper_return_bound


def test_c6_surge_decision_and_label_characterization_is_stable() -> None:
    """Freeze the ordinary single-venue surge path before C6 removes unused research."""
    selected = candle(
        0,
        "100",
        "100.2",
        "99.8",
        timeframe="5m",
    )
    future = replace(
        candle(1, "106", "106", "100", timeframe="5m"),
        open=Decimal("100"),
    )
    features = PredictionFeatures.from_analysis(analysis_for(selected))
    label = _test_labeler(
        surge_excursion_threshold=Decimal("0.05"),
    ).label(features, (selected, future), HORIZON_5M)

    assert label.entry_price == Decimal("100")
    assert label.maximum_favourable_return == Decimal("0.06")
    assert label.maximum_adverse_return == Decimal("0")
    assert label.is_surge is True

    analysis = analysis_for(
        selected,
        additional_features={"surge.quiet_base_low_12_bars": Decimal("99")},
    )
    module = AIPredictionDecisionModule(
        model=FixedApplicationPredictionModel(),
        config=PredictionConfig(maximum_feature_age_seconds=120),
        decision_policy=DecisionPolicy(
            surge_probability_threshold=Decimal("0.70"),
            minimum_edge_after_costs=Decimal("0"),
        ),
        clock=ApplicationTestClock(selected.close_time + timedelta(milliseconds=1)),
    )
    result = module.predict(
        analysis,
        HORIZON_5M,
        estimated_round_trip_cost=Decimal("0"),
    )

    assert result.forecast.surge_probability == Decimal("0.80")
    assert result.forecast.expected_return == Decimal("0.06")
    assert result.decision.direction is TradeDirection.LONG
    assert result.decision.is_surge is True


def test_c2_surge_forecast_characterization_is_stable() -> None:
    """Freeze the production forecast path before C2 removes first-passage research."""
    selected_candle = candle(0, "100")
    features = PredictionFeatures.from_analysis(analysis_for(selected_candle))
    feature_names = (*_LINEAR_FEATURE_NAMES, *_BASE_MISSINGNESS_FEATURE_NAMES)
    feature_count = len(feature_names)
    zeros = tuple(0.0 for _ in range(feature_count))
    artifact = LinearModelArtifact(
        model_id="c2-surge-characterization",
        model_version="fixture-1",
        horizon=HORIZON_1M,
        training_data_cutoff=BASE - timedelta(days=1),
        feature_names=feature_names,
        feature_means=zeros,
        feature_scales=tuple(1.0 for _ in range(feature_count)),
        surge_weights=(0.0, *zeros),
        return_weights=(0.02, *zeros),
        surge_temperature=1.0,
        interval_radius=0.01,
        calibrated=True,
        training_sample_count=60,
        calibration_sample_count=20,
        feature_schema_version=3,
        surge_label_version=5,
        training_instruments=("BTC/USDT",),
        calibration_expected_calibration_error=0.05,
        calibration_surge_positive_count=10,
        calibration_surge_negative_count=10,
        calibration_fit_sample_count=10,
        calibration_method_version=3,
        outcome_sampling_method_version=6,
        surge_label_configuration_fingerprint="a" * 64,
        market_feature_definition_version=13,
        timeframe="1m",
    )

    forecast = LinearPredictionModel(artifact).predict(features, HORIZON_1M)

    assert forecast.model_id == "c2-surge-characterization"
    assert forecast.generated_at == features.as_of
    assert forecast.forecast_schema_version == 2
    assert not hasattr(forecast, "probability_up")
    assert not hasattr(forecast, "direction_calibrated")
    assert forecast.model_version == "fixture-1"
    assert forecast.training_data_cutoff == BASE - timedelta(days=1)
    assert forecast.surge_probability == Decimal("0.5")
    assert forecast.expected_return == Decimal("0.02")
    assert forecast.lower_return_bound == Decimal("0.01")
    assert forecast.upper_return_bound == Decimal("0.03")
    assert forecast.calibrated is True


def test_legacy_model_registry_rows_remain_listed_and_loadable(tmp_path) -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=60,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="legacy-registry-reader",
        model_version="1.0.0",
    )
    legacy_payload = json.loads(candidate.artifact.to_json())
    legacy_payload.pop("model_schema_version")
    legacy_payload.update({
        "direction_weights": [
            [0.0] * (len(candidate.artifact.feature_names) + 1)
            for _ in range(3)
        ],
        "direction_temperature": 1.0,
        "calibration_direction_expected_calibration_error": 0.05,
        "calibration_direction_up_count": 10,
        "calibration_direction_down_count": 10,
        "calibration_direction_neutral_count": 10,
        "direction_calibrated": True,
    })
    legacy_json = json.dumps(legacy_payload, separators=(",", ":"), sort_keys=True)

    registry = SQLiteModelRegistry(str(tmp_path / "legacy-model-schema.sqlite3"))
    with registry._connection:
        registry._connection.execute(
            """
            INSERT INTO model_versions (
                model_id, model_version, horizon_name, model_family, status,
                artifact_json, metrics_json, created_at
            ) VALUES (?, ?, ?, 'linear', 'candidate', ?, '{}', ?)
            """,
            (
                candidate.artifact.model_id,
                candidate.artifact.model_version,
                candidate.artifact.horizon.name,
                legacy_json,
                datetime.now(UTC).isoformat(),
            ),
        )

    listed = registry.model_versions(HORIZON_1M.name)
    assert len(listed) == 1
    assert listed[0]["model_id"] == "legacy-registry-reader"
    assert listed[0]["status"] == "candidate"

    stored_json = str(
        registry._connection.execute(
            "SELECT artifact_json FROM model_versions WHERE model_id = ?",
            ("legacy-registry-reader",),
        ).fetchone()["artifact_json"]
    )
    legacy_model = registry._model_artifact_adapters["linear"].load_model(stored_json)
    assert legacy_model.artifact.model_schema_version == 1
    assert legacy_model.calibrated is False
    assert registry.get_latest_paper_candidate_model(
        HORIZON_1M,
        timeframe="1m",
        surge_label_configuration_fingerprint="a" * 64,
    ) is None
    serialized_legacy = json.loads(legacy_model.artifact.to_json())
    assert serialized_legacy["model_schema_version"] == 1
    assert "direction_weights" not in serialized_legacy
    stored_after_load = str(
        registry._connection.execute(
            "SELECT artifact_json FROM model_versions WHERE model_id = ?",
            ("legacy-registry-reader",),
        ).fetchone()["artifact_json"]
    )
    assert stored_after_load == stored_json
    registry.close()


def test_calibration_requires_minimum_positive_and_negative_validation_examples() -> None:
    split = diverse_walk_forward_split()
    sparse_validation = tuple(
        replace(
            example,
            outcome=replace(example.outcome, is_surge=index == 0),
        )
        for index, example in enumerate(split.validation)
    )
    sparse_split = replace(split, validation=sparse_validation)
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=40,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
            minimum_calibration_class_samples=5,
        )
    ).train_candidate(
        sparse_split,
        model_id="sparse-calibration",
        model_version="1.0.0",
    )
    assert candidate.artifact.calibrated is False
    assert candidate.artifact.calibration_surge_positive_count == 0
    assert candidate.artifact.calibration_surge_negative_count == 15
    assert candidate.artifact.calibration_fit_sample_count == 15
    assert candidate.artifact.calibration_sample_count == 15
    calibration = candidate.calibration_diagnostics
    assert calibration is not None
    surge_calibration = calibration["surge"]
    assert surge_calibration["calibrated"] is False
    assert surge_calibration["fit_positive_count"] == 1
    assert surge_calibration["fit_negative_count"] == 14
    assert surge_calibration["audit_positive_count"] == 0
    assert surge_calibration["audit_negative_count"] == 15
    assert "fit_positive_class_below_minimum" in surge_calibration["rejection_reasons"]
    assert "audit_positive_class_below_minimum" in surge_calibration["rejection_reasons"]


def test_surge_calibration_does_not_require_directional_class_diversity() -> None:
    split = diverse_walk_forward_split()

    def make_up_only(examples: tuple[LabelledTrainingExample, ...]):
        return tuple(
            replace(
                example,
                outcome=replace(example.outcome, direction=TradeDirection.LONG),
            )
            for example in examples
        )

    surge_only_split = replace(
        split,
        training=make_up_only(split.training),
        validation=make_up_only(split.validation),
        test=make_up_only(split.test),
    )
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=40,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        surge_only_split,
        model_id="upward-surge-calibration-only",
        model_version="1.0.0",
    )

    assert candidate.artifact.calibrated is True
    assert candidate.artifact.surge_label_version == 5
    assert candidate.artifact.calibration_method_version == 3
    assert candidate.artifact.calibration_fit_sample_count == 15
    assert candidate.artifact.calibration_sample_count == 15


def test_calibration_fit_purges_outcomes_overlapping_the_audit_partition() -> None:
    split = diverse_walk_forward_split()
    validation = list(split.validation)
    audit_start = validation[15].features.as_of
    overlapping = validation[14]
    validation[14] = replace(
        overlapping,
        outcome=replace(overlapping.outcome, outcome_end_time=audit_start),
    )
    purged_split = replace(split, validation=tuple(validation))

    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=40,
            minimum_training_samples=30,
            minimum_calibration_samples=14,
            minimum_calibration_class_samples=5,
        )
    ).train_candidate(
        purged_split,
        model_id="purged-calibration",
        model_version="1.0.0",
    )

    assert candidate.artifact.calibration_fit_sample_count == 14
    assert candidate.artifact.calibration_sample_count == 15
    assert candidate.artifact.calibration_method_version == 3


def test_model_registry_rejects_in_sample_calibration_method(tmp_path) -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=40,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="legacy-calibration",
        model_version="1.0.0",
    )
    legacy_artifact = replace(candidate.artifact, calibration_method_version=1)
    legacy_candidate = replace(
        candidate,
        model=LinearPredictionModel(legacy_artifact),
    )
    registry = SQLiteModelRegistry(str(tmp_path / "legacy-calibration.sqlite3"))
    registry.register_candidate(legacy_candidate)

    with pytest.raises(
        ModelPromotionRejectedError,
        match="candidate_calibration_method_is_outdated",
    ):
        registry.promote_candidate(
            "legacy-calibration",
            "1.0.0",
            ModelPromotionPolicy(
                require_disjoint_test_instruments=False,
                minimum_training_instruments=1,

                maximum_surge_brier_score=Decimal("1"),
                minimum_prediction_interval_coverage=Decimal("0"),
            ),
        )
    registry.close()


def test_model_registry_rejects_outdated_market_feature_definition(tmp_path) -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=40,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="old-market-feature-definition",
        model_version="1.0.0",
    )
    legacy_artifact = replace(
        candidate.artifact,
        market_feature_definition_version=12,
    )
    legacy_candidate = replace(
        candidate,
        model=LinearPredictionModel(legacy_artifact),
    )
    registry = SQLiteModelRegistry(str(tmp_path / "old-market-feature-definition.sqlite3"))
    registry.register_candidate(legacy_candidate)

    assert legacy_candidate.model.calibrated is False
    with pytest.raises(
        ModelPromotionRejectedError,
        match="candidate_market_feature_definition_is_outdated",
    ):
        registry.promote_candidate(
            "old-market-feature-definition",
            "1.0.0",
            ModelPromotionPolicy(
                require_disjoint_test_instruments=False,
                minimum_training_instruments=1,

                maximum_surge_brier_score=Decimal("1"),
                minimum_prediction_interval_coverage=Decimal("0"),
            ),
        )
    registry.close()


def test_model_registry_rejects_candidate_with_poor_calibration_reliability(tmp_path) -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=50,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="poor-calibration",
        model_version="1.0.0",
    )
    poor_artifact = replace(
        candidate.artifact,
        calibration_expected_calibration_error=0.9,
    )
    poor_candidate = replace(
        candidate,
        model=LinearPredictionModel(poor_artifact),
    )
    registry = SQLiteModelRegistry(str(tmp_path / "poor-calibration-registry.sqlite3"))
    registry.register_candidate(poor_candidate)

    with pytest.raises(
        ModelPromotionRejectedError,
        match="candidate_calibration_ece_above_limit",
    ):
        registry.promote_candidate(
            "poor-calibration",
            "1.0.0",
            ModelPromotionPolicy(
                require_disjoint_test_instruments=False,
                minimum_training_instruments=1,
            ),
        )
    registry.close()


def test_registry_rejects_candidate_without_unseen_instrument_test(tmp_path) -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=50,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="same-asset-test",
        model_version="1.0.0",
    )
    registry = SQLiteModelRegistry(str(tmp_path / "same-asset-registry.sqlite3"))
    registry.register_candidate(candidate)

    with pytest.raises(
        ModelPromotionRejectedError,
        match="held_out_test_instruments_overlap_training",
    ):
        registry.promote_candidate(
            "same-asset-test",
            "1.0.0",
            ModelPromotionPolicy(
                minimum_training_instruments=1,
                minimum_test_instruments=1,
                require_disjoint_test_instruments=True,

                maximum_surge_brier_score=Decimal("1"),
                minimum_prediction_interval_coverage=Decimal("0"),
            ),
        )
    registry.close()


def test_forecast_evaluator_uses_point_in_time_provider_spread_feature() -> None:
    selected = candle(0)
    base_features = PredictionFeatures.from_analysis(analysis_for(selected))
    features = replace(
        base_features,
        additional_features={"spot_flow.spread_percent": Decimal("0.20")},
    )
    outcome = OutcomeLabel(
        instrument=features.instrument,
        timeframe=features.timeframe,
        horizon=HORIZON_1M,
        feature_as_of=features.as_of,
        outcome_end_time=features.as_of + timedelta(minutes=1),
        entry_price=Decimal("100"),
        exit_price=Decimal("101"),
        realised_return=Decimal("0.01"),
        maximum_favourable_return=Decimal("0.06"),
        maximum_adverse_return=Decimal("-0.01"),
        direction=TradeDirection.LONG,
        is_surge=True,
        strategy_realised_return=Decimal("0.04"),
    )
    forecast = replace(
        forecast_for(features),
        surge_probability=Decimal("0.80"),
        expected_return=Decimal("0.04"),
    )

    metrics = ForecastEvaluator().evaluate((
        ForecastEvaluationExample(features, forecast, outcome),
    ))

    assert metrics.test_rows_with_spread == 1
    assert metrics.test_row_spread_coverage == Decimal("1")
    assert metrics.selected_signals_with_spread == 1
    assert metrics.selected_signal_spread_coverage == Decimal("1")
    assert metrics.estimated_net_strategy_mean_return == Decimal("0.035")


def test_registry_rejects_candidate_without_complete_spread_evidence(tmp_path) -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=60,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="missing-spread-evidence",
        model_version="1.0.0",
    )
    incomplete_metrics = replace(
        candidate.test_metrics,
        selected_signals_with_spread=0,
        selected_signal_spread_coverage=Decimal("0"),
        estimated_net_strategy_mean_return=None,
        estimated_net_strategy_positive_rate=None,
    )
    registry = SQLiteModelRegistry(str(tmp_path / "missing-spread-evidence.sqlite3"))
    registry.register_candidate(replace(candidate, test_metrics=incomplete_metrics))

    with pytest.raises(
        ModelPromotionRejectedError,
        match="held_out_strategy_spread_coverage_below_minimum",
    ):
        registry.promote_candidate(
            "missing-spread-evidence",
            "1.0.0",
            ModelPromotionPolicy(
                require_disjoint_test_instruments=False,
                minimum_training_instruments=1,

                maximum_surge_brier_score=Decimal("1"),
                minimum_prediction_interval_coverage=Decimal("0"),
            ),
        )
    assert registry.get_active_model(HORIZON_1M.name) is None
    registry.close()


def test_registry_rejects_non_positive_after_cost_strategy_expectancy(tmp_path) -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=60,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="negative-net-expectancy",
        model_version="1.0.0",
    )
    failed_metrics = replace(
        candidate.test_metrics,
        estimated_net_strategy_mean_return=Decimal("0"),
    )
    registry = SQLiteModelRegistry(str(tmp_path / "negative-net-expectancy.sqlite3"))
    registry.register_candidate(replace(candidate, test_metrics=failed_metrics))

    with pytest.raises(
        ModelPromotionRejectedError,
        match="held_out_strategy_net_expectancy_not_positive",
    ):
        registry.promote_candidate(
            "negative-net-expectancy",
            "1.0.0",
            ModelPromotionPolicy(
                require_disjoint_test_instruments=False,
                minimum_training_instruments=1,

                maximum_surge_brier_score=Decimal("1"),
                minimum_prediction_interval_coverage=Decimal("0"),
            ),
        )
    registry.close()


def test_model_registry_rejects_candidate_without_positive_surge_brier_skill(tmp_path) -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=60,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="no-skill-model",
        model_version="1.0.0",
    )
    failed_metrics = replace(
        candidate.test_metrics,
        surge_brier_skill_score=Decimal("-0.01"),
    )
    failed_candidate = replace(candidate, test_metrics=failed_metrics)
    registry = SQLiteModelRegistry(str(tmp_path / "no-skill-registry.sqlite3"))
    registry.register_candidate(failed_candidate)

    with pytest.raises(
        ModelPromotionRejectedError,
        match="held_out_surge_brier_skill_below_minimum",
    ):
        registry.promote_candidate(
            "no-skill-model",
            "1.0.0",
            ModelPromotionPolicy(
                require_disjoint_test_instruments=False,
                minimum_training_instruments=1,
            ),
        )
    assert registry.get_active_model(HORIZON_1M.name) is None
    registry.close()


def test_legacy_surge_artifact_version_defaults_to_bidirectional_semantics() -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=40,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="legacy-surges",
        model_version="1.0.0",
    )
    payload = json.loads(candidate.artifact.to_json())
    payload.pop("surge_label_version")
    payload.pop("calibration_expected_calibration_error")
    payload.pop("calibration_surge_positive_count")
    payload.pop("calibration_surge_negative_count")
    payload.pop("outcome_sampling_method_version")
    payload.pop("surge_label_configuration_fingerprint")
    payload.pop("market_feature_definition_version")
    legacy = LinearModelArtifact.from_json(json.dumps(payload))

    assert legacy.surge_label_version == 1
    assert legacy.calibration_expected_calibration_error is None
    assert legacy.calibration_surge_positive_count == 0
    assert legacy.calibration_surge_negative_count == 0
    assert legacy.outcome_sampling_method_version == 1
    assert legacy.surge_label_configuration_fingerprint == ""
    assert legacy.market_feature_definition_version == 1
    assert LinearPredictionModel(legacy).calibrated is False


def test_registry_archives_legacy_active_models_without_instrument_provenance(tmp_path) -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=60,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="legacy-active",
        model_version="1.0.0",
    )
    path = str(tmp_path / "legacy-active-registry.sqlite3")
    registry = SQLiteModelRegistry(path)
    registry.register_candidate(candidate)
    registry.promote_candidate(
        "legacy-active",
        "1.0.0",
        ModelPromotionPolicy(require_disjoint_test_instruments=False, 
            minimum_training_instruments=1,
            minimum_test_samples=30,

            maximum_surge_brier_score=Decimal("1"),
            minimum_prediction_interval_coverage=Decimal("0"),
        ),
    )

    legacy_payload = json.loads(candidate.artifact.to_json())
    legacy_payload.pop("training_instruments")
    legacy_payload.pop("calibration_expected_calibration_error")
    legacy_payload.pop("calibration_surge_positive_count")
    legacy_payload.pop("calibration_surge_negative_count")
    registry._connection.execute(
        """
        UPDATE model_versions SET artifact_json = ?
        WHERE model_id = ? AND model_version = ?
        """,
        (json.dumps(legacy_payload), "legacy-active", "1.0.0"),
    )
    registry._connection.commit()
    registry.close()

    reopened = SQLiteModelRegistry(path)
    assert reopened.get_active_model(HORIZON_1M.name) is None
    assert reopened.model_versions(HORIZON_1M.name)[0]["status"] == "archived"
    reopened.close()


def test_model_registry_rejects_undersized_test_then_promotes_and_reloads(tmp_path) -> None:
    split = diverse_walk_forward_split()
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=100,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        split,
        model_id="registry-test",
        model_version="1.0.0",
    )
    path = str(tmp_path / "model-registry.sqlite3")
    registry = SQLiteModelRegistry(path)
    registry.register_candidate(candidate)

    with pytest.raises(ModelPromotionRejectedError, match="held_out_test_sample_count"):
        registry.promote_candidate(
            "registry-test",
            "1.0.0",
            ModelPromotionPolicy(
                require_disjoint_test_instruments=False,
                minimum_training_instruments=1,
                minimum_test_samples=31,
            ),
        )
    assert registry.get_active_model(HORIZON_1M.name) is None
    active = registry.promote_candidate(
        "registry-test",
        "1.0.0",
        ModelPromotionPolicy(require_disjoint_test_instruments=False, 
            minimum_training_instruments=1,
            minimum_test_samples=30,

            maximum_surge_brier_score=Decimal("1"),
            minimum_prediction_interval_coverage=Decimal("0"),
        ),
    )
    assert active.calibrated
    registry.close()

    reopened = SQLiteModelRegistry(path)
    loaded = reopened.get_active_model(HORIZON_1M.name)
    assert loaded is not None
    assert loaded.artifact == candidate.artifact
    assert reopened.model_versions(HORIZON_1M.name)[0]["status"] == "active"
    reopened.close()


@pytest.mark.asyncio
async def test_application_loads_only_an_active_calibrated_registry_model(tmp_path) -> None:
    split = diverse_walk_forward_split()
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=100,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        split,
        model_id="application-model",
        model_version="1.0.0",
    )
    registry = SQLiteModelRegistry(str(tmp_path / "active-models.sqlite3"))
    with_model_policy = ModelPromotionPolicy(require_disjoint_test_instruments=False, 
        minimum_training_instruments=1,
        minimum_test_samples=30,

        maximum_surge_brier_score=Decimal("1"),
        minimum_prediction_interval_coverage=Decimal("0"),
    )
    registry.register_candidate(candidate)
    registry.promote_candidate(
        "application-model",
        "1.0.0",
        with_model_policy,
    )

    application, trading, _ = make_application_runtime(with_model=False)
    assert application.health_snapshot().model_ready is False
    assert application.load_active_model(registry, HORIZON_1M.name)
    assert application.health_snapshot().model_ready is True
    mismatched_router = RegistryPredictionModel(
        registry,
        (HORIZON_1M,),
        surge_label_configuration_fingerprint=_test_labeler(
            surge_stop_loss_fraction=Decimal("0.03")
        ).configuration_fingerprint,
    )
    assert mismatched_router.is_calibrated_for(HORIZON_1M) is False
    await trading.close()
    application.close()
    registry.close()


@pytest.mark.asyncio
async def test_application_order_builder_copies_model_registry_identity() -> None:
    application, trading, selected = make_application_runtime(with_model=False)
    decision = TradeDecision(
        instrument=selected,
        horizon=HORIZON_1M,
        direction=TradeDirection.LONG,
        confidence=Decimal("0.8"),
        expected_return=Decimal("0.06"),

        surge_probability=Decimal("0.8"),
        is_surge=True,
        estimated_round_trip_cost=Decimal("0.01"),
        assessed_at=BASE,
        model_id="paper-candidate-8h",
        model_version="20261215T144648077819Z",
        reasons=("upward_surge_probability_threshold_met",),
        decision_policy_version=3,
        maximum_entry_unit_cost=Decimal("101.6666666666666666666666667"),
    )
    ticker = MarketTicker(
        instrument=selected,
        observed_at=BASE,
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )

    order = application._build_market_order(
        "model-identity-cycle",
        selected,
        ticker,
        decision,
        order_submitted_at=application.clock.now_utc(),
        model_registry_status="candidate",
    )

    assert order is not None
    assert order.side is OrderSide.BUY
    assert order.model_id == "paper-candidate-8h"
    assert order.model_version == "20261215T144648077819Z"
    assert order.model_registry_status == "candidate"
    assert order.maximum_entry_unit_cost == decision.maximum_entry_unit_cost

    legacy_decision = replace(decision, decision_policy_version=2, maximum_entry_unit_cost=None)
    assert application._build_market_order(
        "legacy-model-cycle",
        selected,
        ticker,
        legacy_decision,
        order_submitted_at=application.clock.now_utc(),
    ) is None

    result = await trading.submit_order(order)
    assert result.status is OrderStatus.FILLED
    portfolio = application.paper_portfolio_status()
    assert isinstance(portfolio["open_positions"], list)
    open_position = portfolio["open_positions"][0]
    assert open_position["model_id"] == "paper-candidate-8h"
    assert open_position["model_version"] == "20261215T144648077819Z"
    assert open_position["model_registry_status"] == "candidate"
    await trading.close()
    application.close()


@pytest.mark.asyncio
async def test_application_order_builder_rejects_legacy_short_and_no_trade() -> None:
    application, trading, selected = make_application_runtime(with_model=False)
    short_capable = replace(selected, supports_short=True)
    ticker = MarketTicker(
        instrument=short_capable,
        observed_at=BASE,
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    legacy_short = TradeDecision(
        instrument=short_capable,
        horizon=HORIZON_1M,
        direction=TradeDirection.SHORT,
        confidence=Decimal("0.8"),
        expected_return=Decimal("-0.06"),
        surge_probability=Decimal("0.1"),
        is_surge=False,
        estimated_round_trip_cost=Decimal("0.01"),
        assessed_at=BASE,
        model_id="legacy-model",
        model_version="legacy-version",
        reasons=("legacy_short_fixture",),
        decision_policy_version=2,
    )

    assert TradeDirection("short") is TradeDirection.SHORT
    assert application._build_market_order(
        "legacy-short-cycle",
        short_capable,
        ticker,
        legacy_short,
        order_submitted_at=application.clock.now_utc(),
    ) is None

    no_trade = replace(
        legacy_short,
        direction=TradeDirection.NO_TRADE,
        reasons=("no_trade_fixture",),
    )
    assert application._build_market_order(
        "no-trade-cycle",
        short_capable,
        ticker,
        no_trade,
        order_submitted_at=application.clock.now_utc(),
    ) is None
    await trading.close()
    application.close()


def test_application_store_preserves_legacy_short_direction_text() -> None:
    selected = instrument()
    store = ApplicationRunStore(":memory:")
    store.start_cycle("legacy-short-cycle", BASE)
    store.record_decision(
        ApplicationDecisionRecord(
            decision_id="legacy-short-decision",
            cycle_id="legacy-short-cycle",
            instrument=selected,
            horizon_name=HORIZON_1M.name,
            direction=TradeDirection.SHORT,
            assessed_at=BASE,
            reasons=("legacy_short_record",),
        )
    )

    recent = store.recent_decisions()
    assert recent[0]["direction"] == "short"
    diagnostics = store.decision_diagnostics("legacy-short-cycle")
    assert diagnostics["directional_count"] == 1
    store.close()


def test_paper_router_uses_eligible_candidate_without_promoting_it(tmp_path) -> None:
    split = diverse_walk_forward_split()
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=80,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        split,
        model_id="paper-fallback-candidate",
        model_version="1.0.0",
    )
    candidate_metrics = replace(
        candidate.test_metrics,
        strategy_signal_count=5,
        selected_signals_with_spread=0,
        selected_signal_spread_coverage=Decimal("0"),
        estimated_net_strategy_mean_return=None,
    )
    candidate = replace(candidate, test_metrics=candidate_metrics)
    registry = SQLiteModelRegistry(str(tmp_path / "paper-fallback.sqlite3"))
    registry.register_candidate(candidate)
    policy = ModelPromotionPolicy(
        minimum_training_instruments=1,
        minimum_test_instruments=1,
        require_disjoint_test_instruments=False,
        maximum_calibration_ece=Decimal("1"),
        maximum_surge_brier_score=Decimal("1"),
        minimum_prediction_interval_coverage=Decimal("0"),
    )

    production_router = RegistryPredictionModel(
        registry,
        (HORIZON_1M,),
        candidate_fallback_policy=policy,
    )
    assert production_router.is_calibrated_for(HORIZON_1M) is False

    paper_router = RegistryPredictionModel(
        registry,
        (HORIZON_1M,),
        allow_candidate_fallback=True,
        candidate_fallback_policy=policy,
    )
    assert paper_router.is_calibrated_for(HORIZON_1M) is True
    fallback_diagnostics = paper_router.candidate_fallback_diagnostics()
    horizon_diagnostics = fallback_diagnostics["by_horizon"][HORIZON_1M.name]
    assert fallback_diagnostics["enabled"] is True
    assert horizon_diagnostics["candidate_count"] == 1
    assert horizon_diagnostics["eligible_candidate_count"] == 1
    assert horizon_diagnostics["rejection_reason_counts"] == {}
    assert horizon_diagnostics["recent_candidates"][0]["rejection_reasons"] == []
    forecast = paper_router.predict(split.test[0].features, HORIZON_1M)
    assert forecast.model_id == "paper-fallback-candidate"
    assert forecast.model_registry_status == "candidate"
    assert next(
        item for item in registry.model_versions(HORIZON_1M.name)
        if item["model_id"] == "paper-fallback-candidate"
    )["status"] == "candidate"

    with pytest.raises(ModelPromotionRejectedError, match="spread_coverage_below_minimum"):
        registry.promote_candidate(
            "paper-fallback-candidate",
            "1.0.0",
            policy,
        )

    active_metrics = replace(
        candidate_metrics,
        selected_signals_with_spread=5,
        selected_signal_spread_coverage=Decimal("1"),
        estimated_net_strategy_mean_return=Decimal("0.01"),
    )
    active_artifact = replace(
        candidate.artifact,
        model_id="paper-fallback-active-preference",
        model_version="2.0.0",
    )
    active_candidate = replace(
        candidate,
        model=LinearPredictionModel(active_artifact),
        test_metrics=active_metrics,
    )
    registry.register_candidate(active_candidate)
    registry.promote_candidate(
        "paper-fallback-active-preference",
        "2.0.0",
        policy,
    )
    active_forecast = paper_router.predict(split.test[0].features, HORIZON_1M)
    assert active_forecast.model_id == "paper-fallback-active-preference"
    assert active_forecast.model_registry_status == "active"
    registry.close()


def test_paper_candidate_fallback_diagnostics_reports_rejection_reasons(tmp_path) -> None:
    split = diverse_walk_forward_split()
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=60,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        split,
        model_id="legacy-feature-candidate",
        model_version="1.0.0",
    )
    legacy_artifact = replace(
        candidate.artifact,
        market_feature_definition_version=10,
    )
    legacy_candidate = replace(
        candidate,
        model=LinearPredictionModel(legacy_artifact),
    )
    registry = SQLiteModelRegistry(str(tmp_path / "candidate-diagnostics.sqlite3"))
    registry.register_candidate(legacy_candidate)
    router = RegistryPredictionModel(
        registry,
        (HORIZON_1M,),
        surge_label_configuration_fingerprint=(
            candidate.artifact.surge_label_configuration_fingerprint
        ),
        timeframe=candidate.artifact.timeframe,
        allow_candidate_fallback=True,
    )

    diagnostics = router.candidate_fallback_diagnostics()
    horizon_diagnostics = diagnostics["by_horizon"][HORIZON_1M.name]

    assert diagnostics["enabled"] is True
    assert horizon_diagnostics["candidate_count"] == 1
    assert horizon_diagnostics["evaluated_candidate_count"] == 1
    assert horizon_diagnostics["eligible_candidate_count"] == 0
    assert horizon_diagnostics["rejected_candidate_count"] == 1
    reasons = horizon_diagnostics["rejection_reason_counts"]
    assert reasons["candidate_market_feature_definition_is_outdated"] == 1
    assert reasons["candidate_surge_probabilities_are_not_calibrated"] == 1
    recent = horizon_diagnostics["recent_candidates"]
    assert recent[0]["model_id"] == "legacy-feature-candidate"
    assert recent[0]["eligible_for_paper_fallback"] is False
    assert set(recent[0]["rejection_reasons"]) == set(reasons)
    assert registry.model_versions(HORIZON_1M.name)[0]["status"] == "candidate"
    registry.close()


@pytest.mark.asyncio
async def test_partial_registry_coverage_trades_ready_horizon_without_waiting_for_others() -> None:
    split = diverse_walk_forward_split()
    historical_offset = timedelta(days=365)

    def move_example_into_past(example: LabelledTrainingExample) -> LabelledTrainingExample:
        features = replace(
            example.features,
            as_of=example.features.as_of - historical_offset,
        )
        outcome = replace(
            example.outcome,
            feature_as_of=example.outcome.feature_as_of - historical_offset,
            outcome_end_time=example.outcome.outcome_end_time - historical_offset,
        )
        return LabelledTrainingExample(features=features, outcome=outcome)

    split = replace(
        split,
        training=tuple(move_example_into_past(item) for item in split.training),
        validation=tuple(move_example_into_past(item) for item in split.validation),
        test=tuple(move_example_into_past(item) for item in split.test),
        validation_start=split.validation_start - historical_offset,
        test_start=split.test_start - historical_offset,
    )
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=80,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        split,
        model_id="partial-horizon-test",
        model_version="1.0.0",
    )
    registry = SQLiteModelRegistry(":memory:")
    registry.register_candidate(candidate)
    registry.promote_candidate(
        "partial-horizon-test",
        "1.0.0",
        ModelPromotionPolicy(require_disjoint_test_instruments=False, 
            minimum_training_instruments=1,
            minimum_test_samples=30,

            maximum_surge_brier_score=Decimal("1"),
            minimum_prediction_interval_coverage=Decimal("0"),
        ),
    )

    application, trading, _ = make_application_runtime(with_model=False)
    second_horizon = PredictionHorizon("2m", timedelta(minutes=2))
    application.config = replace(
        application.config,
        prediction_horizons=(HORIZON_1M, second_horizon),
    )
    assert application.load_active_model(registry, HORIZON_1M.name) is True
    assert application.health_snapshot().model_ready is True

    summary = await application.run_cycle()

    assert summary.status == "completed"
    assert summary.decisions_recorded == 2
    assert summary.error_count == 0
    assert summary.orders_submitted <= 1
    decisions = application.recent_decisions()
    ready_horizon = next(item for item in decisions if item["horizon_name"] == HORIZON_1M.name)
    waiting_horizon = next(
        item for item in decisions if item["horizon_name"] == second_horizon.name
    )
    assert ready_horizon["direction"] in {
        TradeDirection.LONG.value,
        TradeDirection.NO_TRADE.value,
    }
    assert waiting_horizon["direction"] == TradeDirection.NO_TRADE.value
    assert "calibrated_upward_surge_model_not_yet_available_for_horizon" in str(
        waiting_horizon["reasons_json"]
    )
    await trading.close()
    application.close()
    registry.close()


def test_application_log_buffer_is_bounded_ordered_and_truncates_messages() -> None:
    handler = ApplicationLogBufferHandler(capacity=2, message_limit=32)
    logger_name = "crypto_trader.test_buffer"

    for index in range(3):
        record = logging.LogRecord(
            logger_name,
            logging.INFO,
            __file__,
            1,
            "message %d",
            (index,),
            None,
        )
        handler.emit(record)

    entries = handler.tail(10)
    assert [entry["message"] for entry in entries] == ["message 1", "message 2"]
    assert all(entry["level"] == "INFO" for entry in entries)
    assert all(entry["logger"] == logger_name for entry in entries)
    assert all(entry["timestamp"].endswith("+00:00") for entry in entries)
    assert handler.tail(1) == entries[-1:]
    with pytest.raises(ValueError, match="positive integer"):
        handler.tail(0)

    long_record = logging.LogRecord(
        logger_name,
        logging.ERROR,
        __file__,
        2,
        "%s",
        ("x" * 100,),
        None,
    )
    handler.emit(long_record)
    truncated = handler.tail(1)[0]["message"]
    assert len(truncated) == 32
    assert truncated.endswith("… [truncated]")


@pytest.mark.parametrize(
    "disconnect_error",
    (BrokenPipeError, ConnectionResetError, ConnectionAbortedError),
)
@pytest.mark.parametrize("disconnect_write", (1, 2))
def test_dashboard_response_quietly_handles_expected_client_disconnects(
    disconnect_error: type[OSError],
    disconnect_write: int,
) -> None:
    class Writer:
        def __init__(self) -> None:
            self.write_count = 0

        def write(self, data: bytes) -> int:
            self.write_count += 1
            if self.write_count == disconnect_write:
                raise disconnect_error("client disconnected")
            return len(data)

    class Handler:
        def __init__(self) -> None:
            self.wfile = Writer()

        def send_response(self, code: int, message: str | None = None) -> None:
            return None

        def send_header(self, keyword: str, value: str) -> None:
            return None

        def end_headers(self) -> None:
            self.wfile.write(b"headers")

    handler = Handler()
    assert _send_dashboard_http_response(
        handler,
        200,
        b"payload",
        "application/json; charset=utf-8",
    ) is False


def test_dashboard_response_does_not_hide_unrelated_io_errors() -> None:
    class Writer:
        def write(self, data: bytes) -> int:
            raise OSError("unexpected local write failure")

    class Handler:
        wfile = Writer()

        def send_response(self, code: int, message: str | None = None) -> None:
            return None

        def send_header(self, keyword: str, value: str) -> None:
            return None

        def end_headers(self) -> None:
            return None

    with pytest.raises(OSError, match="unexpected local write failure"):
        _send_dashboard_http_response(
            Handler(),
            200,
            b"payload",
            "application/json; charset=utf-8",
        )


@pytest.mark.asyncio
async def test_application_decision_diagnostics_exposes_candidate_fallback_reasons() -> None:
    application, trading, _ = make_application_runtime(with_model=False)
    candidate_report = {
        "enabled": True,
        "by_horizon": {
            HORIZON_1M.name: {
                "candidate_count": 2,
                "eligible_candidate_count": 0,
                "rejected_candidate_count": 2,
                "rejection_reason_counts": {
                    "candidate_calibration_class_count_below_minimum": 2,
                },
                "recent_candidates": [],
            },
        },
    }
    router = SimpleNamespace(
        calibrated=False,
        horizon_diagnostics=lambda: {},
        candidate_fallback_diagnostics=lambda: candidate_report,
    )
    application.prediction = SimpleNamespace(model=router)

    diagnostics = application.decision_diagnostics()

    assert diagnostics["model_ready"] is False
    assert diagnostics["paper_candidate_fallback_diagnostics"] == candidate_report
    await trading.close()
    application.close()


def test_registry_prediction_router_reports_per_horizon_model_coverage() -> None:
    from types import SimpleNamespace

    fingerprint = "a" * 64

    def compatible_model(horizon: PredictionHorizon, model_id: str):
        return SimpleNamespace(
            horizon=horizon,
            calibrated=True,
            timeframe="1m",
            surge_label_version=5,
            calibration_method_version=3,
            outcome_sampling_method_version=6,
            feature_schema_version=3,
            market_feature_definition_version=13,
            surge_label_configuration_fingerprint=fingerprint,
            artifact=SimpleNamespace(
                model_id=model_id,
                model_version="1.0.0",
            ),
        )

    active_model = compatible_model(HORIZON_1M, "active-one-minute")
    candidate_model = compatible_model(HORIZON_90M, "candidate-ninety-minute")

    class RegistryStub:
        def get_active_model(self, horizon_name: str):
            return active_model if horizon_name == HORIZON_1M.name else None

        def get_latest_paper_candidate_model(self, horizon: PredictionHorizon, **kwargs):
            return candidate_model if horizon == HORIZON_90M else None

    router = RegistryPredictionModel(
        RegistryStub(),  # type: ignore[arg-type]
        (HORIZON_1M, HORIZON_90M),
        surge_label_configuration_fingerprint=fingerprint,
        timeframe="1m",
        allow_candidate_fallback=True,
    )

    diagnostics = router.horizon_diagnostics()

    assert diagnostics[HORIZON_1M.name] == {
        "available": True,
        "registry_status": "active",
        "model_id": "active-one-minute",
        "model_version": "1.0.0",
    }
    assert diagnostics[HORIZON_90M.name] == {
        "available": True,
        "registry_status": "candidate",
        "model_id": "candidate-ninety-minute",
        "model_version": "1.0.0",
    }
    assert router.calibrated is True


@pytest.mark.asyncio
async def test_local_dashboard_is_loopback_only_and_get_only(tmp_path, monkeypatch) -> None:
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    application, trading, _ = make_application_runtime(with_model=False)
    await application.run_cycle()
    database_path = tmp_path / "market_data.sqlite3"
    database_path.write_bytes(b"sqlite-test")
    Path(str(database_path) + "-wal").write_bytes(b"wal-test")
    Path(str(database_path) + "-shm").write_bytes(b"shm-test")
    application.market.config = SimpleNamespace(
        spot_quote_snapshot_capture_enabled=True,
        spot_quote_snapshot_max_instruments=1000,
        sqlite_database_path=str(database_path),
    )
    success_at = datetime.now(UTC).isoformat()
    application._spot_quote_snapshot_capture_status = {
        "status": "captured",
        "last_attempt_at": success_at,
        "last_success_at": success_at,
        "last_error_type": None,
        "last_result": {
            "selected_instruments": 543,
            "observations_saved": 543,
            "missing_symbols": 0,
            "invalid_quotes": 0,
            "duplicate_symbols": 0,
        },
    }
    with pytest.raises(ValueError, match="loopback"):
        LocalDashboardServer(application, host="0.0.0.0", port=0)

    server = LocalDashboardServer(application, port=0)
    base_url = server.start()
    try:
        with urlopen(f"{base_url}/api/health", timeout=3) as response:
            health = json.loads(response.read())
        assert health["trading_mode"] == "paper"
        assert health["live_trading_enabled"] is False
        assert health["model_ready"] is False

        log_entries = [
            {
                "timestamp": "2026-12-22T00:00:00.000+00:00",
                "level": "INFO",
                "logger": "crypto_trader.test",
                "message": "dashboard log entry <safe-text>",
            },
            {
                "timestamp": "2026-12-22T00:00:01.000+00:00",
                "level": "WARNING",
                "logger": "crypto_trader.test",
                "message": "dashboard warning",
            },
        ]
        monkeypatch.setattr(
            "crypto_trader.learning_application.recent_application_logs",
            lambda limit: log_entries[-limit:],
        )
        with urlopen(f"{base_url}/api/logs?limit=2", timeout=3) as response:
            logs = json.loads(response.read())
        assert logs["count"] == 2
        assert logs["limit"] == 2
        assert logs["buffer_capacity"] == 2000
        assert logs["entries"] == log_entries

        with pytest.raises(HTTPError) as oversized_logs:
            urlopen(f"{base_url}/api/logs?limit=501", timeout=3)
        assert oversized_logs.value.code == 400
        assert json.loads(oversized_logs.value.read())["error"] == "log_limit_out_of_range"

        with pytest.raises(HTTPError) as duplicate_logs_limit:
            urlopen(f"{base_url}/api/logs?limit=1&limit=2", timeout=3)
        assert duplicate_logs_limit.value.code == 400
        assert (
            json.loads(duplicate_logs_limit.value.read())["error"]
            == "log_limit_must_appear_once"
        )

        with urlopen(f"{base_url}/api/portfolio", timeout=3) as response:
            portfolio = json.loads(response.read())
        assert portfolio["status"] == "available"
        assert portfolio["open_positions_count"] == 0
        assert portfolio["open_positions"] == []
        assert portfolio["closed_positions"] == []
        assert portfolio["closed_positions_total_count"] == 0
        assert portfolio["closed_positions_offset"] == 0
        assert portfolio["closed_positions_limit"] == 50
        assert portfolio["closed_positions_has_more"] is False

        with urlopen(
            f"{base_url}/api/portfolio?closed_offset=0&closed_limit=1", timeout=3
        ) as response:
            portfolio_page = json.loads(response.read())
        assert portfolio_page["closed_positions_limit"] == 1
        assert portfolio_page["closed_positions_offset"] == 0

        with pytest.raises(HTTPError) as invalid_page:
            urlopen(f"{base_url}/api/portfolio?closed_limit=201", timeout=3)
        assert invalid_page.value.code == 400

        with urlopen(f"{base_url}/api/decisions", timeout=3) as response:
            decisions = json.loads(response.read())
        assert decisions[0]["direction"] == TradeDirection.NO_TRADE.value

        with urlopen(f"{base_url}/api/decision-diagnostics", timeout=3) as response:
            diagnostics = json.loads(response.read())
        assert diagnostics["model_ready"] is False
        assert diagnostics["configured_horizon_count"] == 1
        assert diagnostics["available_horizon_count"] == 0
        assert diagnostics["active_horizon_count"] == 0
        assert diagnostics["candidate_horizon_count"] == 0
        assert diagnostics["model_availability_by_horizon"]["1m"] == {
            "available": False,
            "registry_status": "unavailable",
            "model_id": None,
            "model_version": None,
        }
        latest_diagnostics = diagnostics["latest_cycle"]
        assert latest_diagnostics["decision_count"] == 1
        assert latest_diagnostics["no_trade_count"] == 1
        assert latest_diagnostics["directional_count"] == 0
        assert latest_diagnostics["horizons"]["1m"]["no_trade_reasons"] == {
            "calibrated_upward_surge_model_unavailable": 1
        }

        with urlopen(f"{base_url}/api/quote-capture", timeout=3) as response:
            quote_capture = json.loads(response.read())
        assert quote_capture["enabled"] is True
        assert quote_capture["status"] == "captured"
        assert quote_capture["quote_assets"] == ["USDT"]
        assert quote_capture["maximum_instruments"] == 1000
        assert quote_capture["last_result"]["observations_saved"] == 543
        assert quote_capture["storage"]["database_name"] == "market_data.sqlite3"
        assert quote_capture["storage"]["database_bytes"] == len(b"sqlite-test")
        assert quote_capture["storage"]["wal_bytes"] == len(b"wal-test")
        assert quote_capture["storage"]["shm_bytes"] == len(b"shm-test")
        assert quote_capture["storage"]["sqlite_bytes"] == len(b"sqlite-testwal-test")
        assert quote_capture["storage"]["disk_free_bytes"] > 0

        with urlopen(f"{base_url}/api/training", timeout=3) as response:
            training = json.loads(response.read())
        assert training["status"] == "not_run"
        assert training["summary_compatibility"]["status"] == "not_available"
        assert training["summary_compatibility"]["compatible"] is False
        assert training["runtime_task_running"] is False
        assert training["scheduler_running"] is False
        assert training["training_enabled"] is False

        legacy_summary = {
            "status": "candidate_rejected",
            "surge_label_version": 4,
            "feature_schema_version": 3,
            "market_feature_definition_version": 9,
            "calibration_method_version": 3,
            "outcome_sampling_method_version": 5,
            "model_candidate_evaluation_version": 2,
            "corporate_action_catalogue": None,
            "corporate_action_exclusions": None,
        }
        application.store.set_state_value(
            "model-training:last-summary",
            json.dumps(legacy_summary),
            datetime.now(UTC),
        )
        with urlopen(f"{base_url}/api/training", timeout=3) as response:
            legacy_training = json.loads(response.read())
        assert legacy_training["status"] == "candidate_rejected"
        assert legacy_training["summary_compatibility"]["status"] == "outdated"
        assert legacy_training["summary_compatibility"]["compatible"] is False
        assert legacy_training["summary_compatibility"]["version_mismatches"]

        stopped_request = Request(f"{base_url}/api/training/run", method="POST")
        with pytest.raises(HTTPError) as stopped_error:
            urlopen(stopped_request, timeout=3)
        assert stopped_error.value.code == 503

        disconnect_request = Request(
            f"{base_url}/api/runtime/stop",
            data=b"",
            method="POST",
        )
        with pytest.raises(HTTPError) as not_running_error:
            urlopen(disconnect_request, timeout=3)
        assert not_running_error.value.code == 409
        assert json.loads(not_running_error.value.read())["status"] == "not_running"

        with urlopen(f"{base_url}/api/models", timeout=3) as response:
            models = json.loads(response.read())
        assert models == []

        with urlopen(f"{base_url}/api/reconciliation", timeout=3) as response:
            reconciliation = json.loads(response.read())
        assert reconciliation["status"] == "consistent"
        assert reconciliation["consistent"] is True
        assert reconciliation["issues"] == []
        assert reconciliation["orders_audited"] == 0

        with urlopen(base_url, timeout=3) as response:
            page = response.read().decode("utf-8")
        assert "read-only" in page
        assert "/api/health" in page
        assert 'id="disconnect-button"' in page
        assert "/api/runtime/stop" in page
        assert "protective-exit monitor will not continue" in page
        assert "/api/reconciliation" in page
        assert "/api/portfolio" in page
        assert "/api/decision-diagnostics" in page
        assert 'id="decision-diagnostics"' in page
        assert "NO_TRADE reasons" in page
        assert "Open positions" in page
        assert "Closed positions" in page
        assert "Paper ledger integrity" in page
        assert "Dashboard pages" in page
        assert "/api/logs" in page
        assert 'data-page-link="logs"' in page
        assert 'data-page="logs"' in page
        assert 'id="logs-list"' in page
        assert 'id="logs-level"' in page
        assert "textContent=String(entry.message||\"\")" in page
        assert "buffer resets when the application restarts" in page
        assert 'data-page="overview"' in page
        assert 'data-page="portfolio"' in page
        assert 'data-page="open-positions"' in page
        assert 'data-page="closed-positions"' in page
        assert 'data-page="activity"' in page
        assert 'data-page="learning"' in page
        assert 'data-page="market-data"' in page
        assert 'data-page="integrity"' in page
        assert "/api/quote-capture" in page
        assert "SQLite storage and free space" in page
        assert "Storage figures use file metadata" in page
        assert 'data-page-link="overview"' in page
        assert 'addEventListener("hashchange"' in page
        assert 'className="health-tile"+(tone?" "+tone:"")' in page
        assert "health-tile.warn" in page
        assert ".metric-card.positive" in page
        assert ".metric-card.negative" in page
        assert 'id="open-summary"' in page
        assert 'id="closed-summary"' in page
        assert page.count('id="open-positions"') == 1
        assert page.count('id="closed-positions"') == 1
        assert page.count('id="open-positions-table"') == 1
        assert page.count('id="closed-positions-table"') == 1
        assert 'id="load-more-closed"' in page
        assert "/api/portfolio?closed_offset=" in page
        assert "PAPER MODE" in page
        assert "LIVE EXECUTION LOCKED" in page
        assert "Refresh now" in page
        assert "Portfolio overview" in page
        assert "Learning pipeline" in page
        assert "Legacy training summary" in page
        assert 'id="training-run-button"' in page
        assert "/api/training/run" in page
        assert "Auto-refresh every 10 seconds" in page
        assert "no external assets or analytics" in page
        assert '/api/history-bootstrap' in page

        request = Request(f"{base_url}/api/health", method="POST")
        with pytest.raises(HTTPError) as error:
            urlopen(request, timeout=3)
        assert error.value.code == 405
    finally:
        server.close()
        await trading.close()
        application.close()


@pytest.mark.asyncio
async def test_manual_training_endpoint_bypasses_retry_and_rejects_duplicates() -> None:
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    application, trading, selected = make_application_runtime(with_model=False)
    application.model_training_config = ModelTrainingRuntimeConfig(enabled=True)
    application.learning_module = object()  # type: ignore[assignment]
    application.model_registry = object()  # type: ignore[assignment]
    application._running = True
    application._event_loop = asyncio.get_running_loop()
    application._last_discovered_instruments = (selected,)

    started = asyncio.Event()
    release = asyncio.Event()
    forced_calls: list[tuple[tuple[Instrument, ...], str, bool]] = []

    async def fake_run_training_background(
        instruments: tuple[Instrument, ...],
        cycle_id: str,
        *,
        force: bool = False,
    ) -> None:
        forced_calls.append((instruments, cycle_id, force))
        started.set()
        await release.wait()

    application._run_training_background = (  # type: ignore[method-assign]
        fake_run_training_background
    )
    server = LocalDashboardServer(application, port=0)
    base_url = server.start()

    def post_training(origin: str | None = None) -> tuple[int, dict[str, object]]:
        headers = {"Origin": origin} if origin else {}
        request = Request(
            f"{base_url}/api/training/run",
            data=b"",
            headers=headers,
            method="POST",
        )
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read())

    def read_training() -> dict[str, object]:
        with urlopen(f"{base_url}/api/training", timeout=3) as response:
            return json.loads(response.read())

    try:
        status, forbidden = await asyncio.to_thread(
            post_training,
            "https://untrusted.example",
        )
        assert status == 403
        assert forbidden["status"] == "forbidden"

        status, payload = await asyncio.to_thread(post_training)
        assert status == 202
        assert payload["status"] == "started"
        await asyncio.wait_for(started.wait(), timeout=2)

        status, duplicate = await asyncio.to_thread(post_training)
        assert status == 409
        assert duplicate["status"] == "already_running"

        runtime_status = await asyncio.to_thread(read_training)
        assert runtime_status["runtime_task_running"] is True
        assert runtime_status["scheduler_running"] is True
        assert len(forced_calls) == 1
        assert forced_calls[0][0] == (selected,)
        assert forced_calls[0][2] is True
    finally:
        release.set()
        task = application._training_task
        if task is not None:
            await task
        application._running = False
        application._event_loop = None
        server.close()
        await trading.close()
        application.close()


@pytest.mark.asyncio
async def test_dashboard_disconnect_requests_threadsafe_graceful_stop() -> None:
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    application, trading, _ = make_application_runtime(with_model=False)
    cycle_started = asyncio.Event()
    release_cycle = asyncio.Event()

    async def blocked_cycle() -> None:
        cycle_started.set()
        await release_cycle.wait()

    application.run_cycle = blocked_cycle  # type: ignore[method-assign]
    server = LocalDashboardServer(application, port=0)
    base_url = server.start()
    runtime_task = asyncio.create_task(application.run_forever())

    def post_stop(origin: str) -> tuple[int, dict[str, object]]:
        request = Request(
            f"{base_url}/api/runtime/stop",
            data=b"",
            headers={"Origin": origin},
            method="POST",
        )
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read())

    try:
        await asyncio.wait_for(cycle_started.wait(), timeout=3)

        status, forbidden = await asyncio.to_thread(
            post_stop,
            "https://untrusted.example",
        )
        assert status == 403
        assert forbidden["status"] == "forbidden"
        assert not application._stop_event.is_set()

        status, accepted = await asyncio.to_thread(post_stop, base_url)
        assert status == 202
        assert accepted["status"] == "stopping"
        await asyncio.wait_for(application._stop_event.wait(), timeout=2)

        # The stop request is graceful: it does not interrupt an active cycle.
        assert not runtime_task.done()

        status, duplicate = await asyncio.to_thread(post_stop, base_url)
        assert status == 202
        assert duplicate["status"] == "already_stopping"

        release_cycle.set()
        await asyncio.wait_for(runtime_task, timeout=5)
        assert application.is_running is False
        assert application.health_snapshot().protective_exit_monitor_running is False
    finally:
        release_cycle.set()
        if not runtime_task.done():
            application.request_stop()
            await asyncio.wait_for(runtime_task, timeout=5)
        server.close()
        await trading.close()
        application.close()


@pytest.mark.asyncio
async def test_local_runtime_factory_builds_safe_in_memory_paper_services() -> None:
    runtime = LocalApplicationRuntime.from_env(
        {
            "APP_ENV": "test",
            "LOG_LEVEL": "WARNING",
            "EXCHANGE_DEFAULT": "binance",
            "DEFAULT_QUOTE_CURRENCY": "USDT",
            "TRADING_MODE": "paper",
            "LIVE_TRADING_ENABLED": "false",
            "MARKET_DATA_DATABASE_PATH": ":memory:",
            "PAPER_TRADING_DATABASE_PATH": ":memory:",
            "APP_DATABASE_PATH": ":memory:",
            "APP_MODEL_REGISTRY_DATABASE_PATH": ":memory:",
            "APP_MODEL_TRAINING_ENABLED": "true",
            "APP_HISTORY_BOOTSTRAP_ENABLED": "true",
            "PAPER_TRADING_QUOTE_ASSET": "USDT",
            "APP_QUOTE_ASSET": "USDT",
            "APP_DASHBOARD_HOST": "127.0.0.1",
            "APP_DASHBOARD_PORT": "0",
        }
    )
    try:
        assert runtime.settings.trading_mode.value == "paper"
        assert runtime.settings.live_trading_enabled is False
        assert runtime.orchestrator.health_snapshot().model_ready is False
        assert runtime.market.corporate_action_catalogue is (
            runtime.orchestrator.learning_module.corporate_action_catalogue
        )
        assert runtime.dashboard_url.startswith("http://127.0.0.1:")
        assert runtime.registry.model_versions() == ()
        assert runtime.orchestrator.model_training_config is not None
        assert runtime.orchestrator.model_training_config.enabled is True
        assert runtime.orchestrator.config.history_bootstrap_enabled is True
        assert runtime.orchestrator.config.history_bootstrap_candles == 60000
        assert runtime.trading.config.quote_asset == "USDT"
    finally:
        await runtime.close()

@pytest.mark.parametrize(
    ("quote_snapshot_enabled", "microstructure_enabled", "expected_namespaces"),
    [
        (False, False, ()),
        (True, False, ("spot_flow",)),
        (False, True, ("spot_flow",)),
        (True, True, ("spot_flow",)),
    ],
)
@pytest.mark.asyncio
async def test_local_runtime_registers_spot_provider_for_either_quote_source(
    quote_snapshot_enabled: bool,
    microstructure_enabled: bool,
    expected_namespaces: tuple[str, ...],
) -> None:
    environ = {
        "APP_ENV": "test",
        "LOG_LEVEL": "WARNING",
        "TRADING_MODE": "paper",
        "LIVE_TRADING_ENABLED": "false",
        "MARKET_DATA_DATABASE_PATH": ":memory:",
        "PAPER_TRADING_DATABASE_PATH": ":memory:",
        "APP_DATABASE_PATH": ":memory:",
        "APP_MODEL_REGISTRY_DATABASE_PATH": ":memory:",
        "PAPER_TRADING_QUOTE_ASSET": "USDT",
        "APP_QUOTE_ASSET": "USDT",
        "APP_DASHBOARD_HOST": "127.0.0.1",
        "APP_DASHBOARD_PORT": "0",
        "MARKET_DATA_SPOT_QUOTE_SNAPSHOT_CAPTURE_ENABLED": str(
            quote_snapshot_enabled
        ).lower(),
        "MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED": str(
            microstructure_enabled
        ).lower(),
    }
    if microstructure_enabled:
        environ["MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS"] = "BTC/USDT"

    runtime = LocalApplicationRuntime.from_env(environ)
    try:
        assert runtime.market.feature_engine.provider_namespaces == expected_namespaces
    finally:
        await runtime.close()


@pytest.mark.asyncio
async def test_local_runtime_closes_services_when_dashboard_port_is_in_use() -> None:
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        occupied_port = int(listener.getsockname()[1])
        runtime = LocalApplicationRuntime.from_env(
            {
                "APP_ENV": "test",
                "LOG_LEVEL": "WARNING",
                "TRADING_MODE": "paper",
                "LIVE_TRADING_ENABLED": "false",
                "MARKET_DATA_DATABASE_PATH": ":memory:",
                "PAPER_TRADING_DATABASE_PATH": ":memory:",
                "APP_DATABASE_PATH": ":memory:",
                "APP_MODEL_REGISTRY_DATABASE_PATH": ":memory:",
                "PAPER_TRADING_QUOTE_ASSET": "USDT",
                "APP_QUOTE_ASSET": "USDT",
                "APP_DASHBOARD_HOST": "127.0.0.1",
                "APP_DASHBOARD_PORT": str(occupied_port),
            }
        )
        try:
            # Construction succeeds; the occupied port is discovered at startup.
            with pytest.raises(OSError):
                await runtime.run_forever()
            # run_forever must close the runtime even though binding failed.
            with pytest.raises(LearningApplicationError, match="closed"):
                runtime.start_dashboard()
        finally:
            await runtime.close()


def test_local_runtime_factory_rejects_database_path_collisions() -> None:
    with pytest.raises(ValueError, match="must be separate"):
        LocalApplicationRuntime._validate_database_paths(
            {
                "market data": "data/shared.sqlite3",
                "paper trading": "data/./shared.sqlite3",
                "application audit": "data/application.sqlite3",
                "model registry": "data/models.sqlite3",
            }
        )

def test_application_runtime_config_defaults_to_eight_prediction_horizons() -> None:
    config = ApplicationRuntimeConfig.from_env({})

    assert config.timeframe == "5m"
    assert config.history_bootstrap_enabled is False
    assert ApplicationRuntimeConfig.from_env(
        {"APP_HISTORY_BOOTSTRAP_ENABLED": "true"}
    ).history_bootstrap_enabled is True
    assert [item.name for item in config.prediction_horizons] == [
        "15m",
        "30m",
        "1h",
        "4h",
        "8h",
        "12h",
        "18h",
        "24h",
    ]
    custom = ApplicationRuntimeConfig.from_env(
        {"APP_PREDICTION_HORIZONS": "15m,2h"}
    )
    assert [item.name for item in custom.prediction_horizons] == ["15m", "2h"]
    assert [item.duration for item in custom.prediction_horizons] == [
        timedelta(minutes=15),
        timedelta(hours=2),
    ]
    with pytest.raises(ValueError, match="APP_PREDICTION_HORIZONS"):
        ApplicationRuntimeConfig.from_env({"APP_PREDICTION_HORIZONS": "soon"})

    with pytest.raises(ValueError, match="exact multiple"):
        ApplicationRuntimeConfig.from_env(
            {
                "APP_TIMEFRAME": "5m",
                "APP_PREDICTION_HORIZONS": "1m",
            }
        )


def test_five_minute_runtime_uses_a_matching_feature_freshness_window() -> None:
    config = ApplicationRuntimeConfig.from_env(
        {
            "APP_TIMEFRAME": "5m",
            "APP_CYCLE_INTERVAL_SECONDS": "60",
        }
    )

    prediction_config = _runtime_prediction_config(config)

    assert prediction_config.maximum_feature_age_seconds == 360.0


def test_model_training_and_registry_routing_are_bound_to_candle_timeframe(
    tmp_path,
) -> None:
    split = diverse_walk_forward_split()

    def to_five_minutes(example: LabelledTrainingExample) -> LabelledTrainingExample:
        features = replace(example.features, timeframe="5m")
        outcome = replace(example.outcome, timeframe="5m")
        return LabelledTrainingExample(features=features, outcome=outcome)

    five_minute_split = replace(
        split,
        training=tuple(to_five_minutes(item) for item in split.training),
        validation=tuple(to_five_minutes(item) for item in split.validation),
        test=tuple(to_five_minutes(item) for item in split.test),
    )
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=40,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        five_minute_split,
        model_id="five-minute-timeframe",
        model_version="1.0.0",
    )

    assert candidate.artifact.timeframe == "5m"
    restored = LinearModelArtifact.from_json(candidate.artifact.to_json())
    assert restored.timeframe == "5m"

    mismatched_features = replace(five_minute_split.test[0].features, timeframe="1m")
    with pytest.raises(LearningApplicationError, match="different candle timeframe"):
        candidate.model.predict(mismatched_features, HORIZON_1M)

    registry = SQLiteModelRegistry(str(tmp_path / "timeframe-models.sqlite3"))
    registry.register_candidate(candidate)
    policy = ModelPromotionPolicy(
        require_disjoint_test_instruments=False,
        minimum_training_instruments=1,
        minimum_test_samples=30,

        maximum_surge_brier_score=Decimal("1"),
        minimum_prediction_interval_coverage=Decimal("0"),
    )
    registry.promote_candidate("five-minute-timeframe", "1.0.0", policy)

    five_minute_router = RegistryPredictionModel(
        registry,
        (HORIZON_1M,),
        timeframe="5m",
    )
    one_minute_router = RegistryPredictionModel(
        registry,
        (HORIZON_1M,),
        timeframe="1m",
    )
    assert five_minute_router.is_calibrated_for(HORIZON_1M)
    assert not one_minute_router.is_calibrated_for(HORIZON_1M)
    with pytest.raises(LearningApplicationError, match="configured timeframe"):
        five_minute_router.predict(mismatched_features, HORIZON_1M)
    registry.close()


def test_application_runtime_config_supports_multiple_or_all_market_quotes() -> None:
    selected = ApplicationRuntimeConfig.from_env({
        "APP_MARKET_QUOTE_ASSETS": "usdt, usdc",
    })
    all_quotes = ApplicationRuntimeConfig.from_env({
        "APP_MARKET_QUOTE_ASSETS": "*",
    })
    default = ApplicationRuntimeConfig.from_env({})
    assert selected.market_quote_assets == ("USDT", "USDC")
    assert all_quotes.market_quote_assets == ()
    assert default.market_quote_assets is None
    with pytest.raises(ValueError, match="duplicates"):
        ApplicationRuntimeConfig(market_quote_assets=("USDT", "usdt"))


def test_linear_model_trains_and_round_trips_expanded_feature_schema() -> None:
    split = diverse_walk_forward_split()

    def enrich(partition):
        return tuple(
            replace(
                example,
                features=replace(
                    example.features,
                    additional_features={
                        "onchain.active_addresses": Decimal(index + 10),
                        "derivatives.funding_rate": Decimal(index % 7) / Decimal("10000"),
                    },
                ),
            )
            for index, example in enumerate(partition)
        )

    expanded = replace(
        split,
        training=enrich(split.training),
        validation=enrich(split.validation),
        test=enrich(split.test),
    )
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=50,
            learning_rate=0.04,
            l2_penalty=0.002,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(expanded, model_id="extended-linear", model_version="2")
    artifact = candidate.artifact
    assert artifact.feature_schema_version == 3
    assert artifact.market_feature_definition_version == 13
    assert "derivatives.funding_rate" in artifact.feature_names
    assert "onchain.active_addresses" in artifact.feature_names
    assert "derivatives.funding_rate.is_missing" in artifact.feature_names
    assert set(_BASE_MISSINGNESS_FEATURE_NAMES).issubset(artifact.feature_names)
    restored = LinearModelArtifact.from_json(artifact.to_json())
    assert restored == artifact
    assert restored.market_feature_definition_version == 13
    assert candidate.model.predict(expanded.test[0].features, HORIZON_1M).calibrated


def test_registry_accepts_an_injected_non_linear_model_family() -> None:
    split = diverse_walk_forward_split()
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=60,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(split, model_id="adapter-seed", model_version="1")

    class WrappedModel:
        def __init__(self, inner):
            self.inner = inner

        @property
        def calibrated(self):
            return self.inner.calibrated

        @property
        def horizon(self):
            return self.inner.horizon

        @property
        def surge_label_version(self):
            return self.inner.surge_label_version

        @property
        def surge_label_configuration_fingerprint(self):
            return self.inner.surge_label_configuration_fingerprint

        @property
        def market_feature_definition_version(self):
            return self.inner.market_feature_definition_version

        @property
        def calibration_method_version(self):
            return self.inner.calibration_method_version

        @property
        def calibration_fit_sample_count(self):
            return self.inner.calibration_fit_sample_count

        @property
        def outcome_sampling_method_version(self):
            return self.inner.outcome_sampling_method_version

        @property
        def feature_schema_version(self):
            return self.inner.feature_schema_version

        @property
        def training_instruments(self):
            return self.inner.training_instruments

        @property
        def calibration_expected_calibration_error(self):
            return self.inner.calibration_expected_calibration_error

        @property
        def calibration_surge_positive_count(self):
            return self.inner.calibration_surge_positive_count

        @property
        def calibration_surge_negative_count(self):
            return self.inner.calibration_surge_negative_count

        def predict(self, features, horizon):
            return self.inner.predict(features, horizon)

    class EnsembleAdapter:
        family_id = "ensemble"

        def load_model(self, artifact_json):
            assert json.loads(artifact_json)["family"] == "ensemble"
            return WrappedModel(candidate.model)

    registry = SQLiteModelRegistry(":memory:", artifact_adapters=(EnsembleAdapter(),))
    registry.register_external_candidate(
        model_id="ensemble-direction",
        model_version="1.0",
        horizon_name=HORIZON_1M.name,
        model_family="ensemble",
        artifact_json=json.dumps({"family": "ensemble", "weights": [0.1, 0.9]}),
        test_metrics=candidate.test_metrics,
    )
    active = registry.promote_candidate(
        "ensemble-direction",
        "1.0",
        ModelPromotionPolicy(require_disjoint_test_instruments=False, 
            minimum_training_instruments=1,
            minimum_test_samples=1,

            maximum_surge_brier_score=Decimal("1"),
            minimum_prediction_interval_coverage=Decimal("0"),
        ),
    )
    assert active.horizon == HORIZON_1M
    assert registry.get_active_model(HORIZON_1M.name) is not None
    assert registry.model_versions()[0]["model_family"] == "ensemble"
    registry.close()


def test_surge_label_requires_target_before_six_percent_stop() -> None:
    collision_rows = (
        candle(0, "100", "101", "99"),
        replace(candle(1, "106", "107", "93"), open=Decimal("100")),
    )
    collision_features = PredictionFeatures.from_analysis(analysis_for(collision_rows[0]))
    collision = _test_labeler().label(collision_features, collision_rows, HORIZON_1M)
    assert collision.maximum_favourable_return >= Decimal("0.05")
    assert collision.maximum_adverse_return <= Decimal("-0.06")
    assert collision.is_surge is False

    horizon = PredictionHorizon("2m", timedelta(minutes=2))
    ordered_rows = (
        candle(0, "100", "101", "99"),
        replace(candle(1, "106", "107", "99"), open=Decimal("100")),
        candle(2, "95", "100", "90"),
    )
    ordered_features = PredictionFeatures.from_analysis(analysis_for(ordered_rows[0]))
    ordered = _test_labeler().label(ordered_features, ordered_rows, horizon)
    assert ordered.is_surge is True


def test_surge_label_configuration_fingerprint_tracks_stop_and_target_settings() -> None:
    default_labeler = _test_labeler()
    same_configuration = _test_labeler()
    tighter_stop = _test_labeler(
        surge_stop_loss_fraction=Decimal("0.03")
    )
    no_stop = _test_labeler(surge_stop_loss_fraction=None)
    different_target = _test_labeler(
        surge_excursion_threshold=Decimal("0.08")
    )

    assert default_labeler.configuration_fingerprint == (
        same_configuration.configuration_fingerprint
    )
    assert default_labeler.configuration_fingerprint != (
        tighter_stop.configuration_fingerprint
    )
    assert default_labeler.configuration_fingerprint != no_stop.configuration_fingerprint
    assert default_labeler.configuration_fingerprint != (
        different_target.configuration_fingerprint
    )
    assert len(default_labeler.configuration_fingerprint) == 64


def test_application_runtime_defaults_to_six_percent_stop_and_profit_trail() -> None:
    config = ApplicationRuntimeConfig()
    assert config.stop_loss_fraction == Decimal("0.06")
    assert config.trailing_activation_fraction == Decimal("0.05")
    assert config.trailing_distance_fraction == Decimal("0.02")
    assert config.protective_exit_check_interval_seconds == 5.0

    configured = ApplicationRuntimeConfig.from_env(
        {"APP_PROTECTIVE_EXIT_CHECK_INTERVAL_SECONDS": "2.5"}
    )
    assert configured.protective_exit_check_interval_seconds == 2.5

    with pytest.raises(ValueError, match="between 1 and 60"):
        ApplicationRuntimeConfig(protective_exit_check_interval_seconds=0.5)


@pytest.mark.parametrize("sampling_version", (1, 2, 5))
def test_registry_rejects_models_with_older_outcome_sampling_versions(
    tmp_path, sampling_version: int
) -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=40,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="legacy-overlapping-samples",
        model_version="1.0.0",
    )
    legacy_artifact = replace(
        candidate.artifact,
        outcome_sampling_method_version=sampling_version,
    )
    legacy_candidate = replace(
        candidate,
        model=LinearPredictionModel(legacy_artifact),
    )
    registry = SQLiteModelRegistry(str(tmp_path / "legacy-overlap-registry.sqlite3"))
    registry.register_candidate(legacy_candidate)

    with pytest.raises(
        ModelPromotionRejectedError,
        match="candidate_outcome_sampling_method_is_outdated",
    ):
        registry.promote_candidate(
            "legacy-overlapping-samples",
            "1.0.0",
            ModelPromotionPolicy(
                require_disjoint_test_instruments=False,
                minimum_training_instruments=1,

                maximum_surge_brier_score=Decimal("1"),
                minimum_prediction_interval_coverage=Decimal("0"),
            ),
        )
    registry.close()


def test_registry_rejects_model_without_missingness_feature_schema(tmp_path) -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=40,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="legacy-feature-schema",
        model_version="1.0.0",
    )
    base_count = len(_LINEAR_FEATURE_NAMES)
    legacy_artifact = replace(
        candidate.artifact,
        feature_names=candidate.artifact.feature_names[:base_count],
        feature_means=candidate.artifact.feature_means[:base_count],
        feature_scales=candidate.artifact.feature_scales[:base_count],
        surge_weights=candidate.artifact.surge_weights[:base_count + 1],
        return_weights=candidate.artifact.return_weights[:base_count + 1],
        feature_schema_version=1,
    )
    legacy_candidate = replace(
        candidate,
        model=LinearPredictionModel(legacy_artifact),
    )
    registry = SQLiteModelRegistry(str(tmp_path / "legacy-feature-schema.sqlite3"))
    registry.register_candidate(legacy_candidate)

    with pytest.raises(
        ModelPromotionRejectedError,
        match="candidate_feature_schema_is_outdated",
    ):
        registry.promote_candidate(
            "legacy-feature-schema",
            "1.0.0",
            ModelPromotionPolicy(
                require_disjoint_test_instruments=False,
                minimum_training_instruments=1,

                maximum_surge_brier_score=Decimal("1"),
                minimum_prediction_interval_coverage=Decimal("0"),
            ),
        )
    registry.close()


def test_walk_forward_split_keeps_same_symbol_across_distinct_products() -> None:
    spot = instrument()
    margin = replace(spot, product_type="margin", supports_short=True)
    examples: list[LabelledTrainingExample] = []
    for selected in (spot, margin):
        for index in range(5):
            example = labelled_example(index, horizon=HORIZON_1M)
            examples.append(
                LabelledTrainingExample(
                    features=replace(example.features, instrument=selected),
                    outcome=replace(example.outcome, instrument=selected),
                )
            )

    split = TemporalDatasetSplitter().split(examples)

    assert split.held_out_instruments == ()
    assert len(split.training) == 6
    assert {
        item.features.instrument.product_type for item in split.training
    } == {"spot", "margin"}
    assert all(item.features.instrument.symbol == spot.symbol for item in split.training)


def test_non_overlapping_outcome_sampler_keeps_cross_asset_rows() -> None:
    first_asset = instrument()
    second_asset = replace(first_asset, symbol="ETH/USDT", base_asset="ETH")
    examples: list[LabelledTrainingExample] = []
    for selected_instrument in (first_asset, second_asset):
        for index in range(6):
            example = labelled_example(index, horizon=HORIZON_90M)
            examples.append(
                LabelledTrainingExample(
                    features=replace(example.features, instrument=selected_instrument),
                    outcome=replace(example.outcome, instrument=selected_instrument),
                )
            )

    retained, purged = TemporalDatasetSplitter.purge_overlapping_outcomes(examples)

    assert len(examples) == 12
    assert len(retained) == 6
    assert purged == 6
    for selected_instrument in (first_asset, second_asset):
        selected = [
            item for item in retained
            if item.features.instrument == selected_instrument
        ]
        assert len(selected) == 3
        assert all(
            right.features.as_of >= left.outcome.outcome_end_time
            for left, right in zip(selected, selected[1:], strict=False)
        )
    assert len({item.features.as_of for item in retained}) == 3


def test_non_overlapping_outcome_sampler_rejects_duplicate_instrument_timestamps() -> None:
    example = labelled_example(0, horizon=HORIZON_90M)
    duplicate = replace(
        example,
        outcome=replace(example.outcome, exit_price=Decimal("101")),
    )
    with pytest.raises(InvalidTrainingDataError, match="Duplicate or unordered"):
        TemporalDatasetSplitter.purge_overlapping_outcomes((example, duplicate))


def test_build_and_train_candidate_purges_overlapping_horizon_examples(
    monkeypatch,
) -> None:
    learning = _test_learning_module()
    analyses = tuple(analysis_for(candle(index)) for index in range(12))
    labelled = tuple(
        labelled_example(index, horizon=HORIZON_90M)
        for index in range(10)
    )
    captured_splits: list[WalkForwardSplit] = []
    candidate_marker = object()

    def build_analysis(*args: Any, **kwargs: Any) -> tuple[MarketAnalysis, ...]:
        return analyses

    def label_examples(
        selected_analyses: tuple[MarketAnalysis, ...],
        candles: tuple[Candle, ...],
        horizon: PredictionHorizon,
    ) -> tuple[LabelledTrainingExample, ...]:
        return labelled

    def capture_candidate(
        split: WalkForwardSplit,
        *,
        model_id: str,
        model_version: str,
    ) -> object:
        captured_splits.append(split)
        return candidate_marker

    monkeypatch.setattr(learning, "build_historical_analysis", build_analysis)
    monkeypatch.setattr(learning, "label_historical_examples", label_examples)
    monkeypatch.setattr(learning, "train_candidate", capture_candidate)

    result = learning.build_and_train_candidate(
        instrument(),
        "1m",
        tuple(candle(index) for index in range(12)),
        HORIZON_90M,
        model_id="non-overlapping-helper",
        model_version="test",
        training_fraction=0.6,
        validation_fraction=0.2,
    )

    assert result is candidate_marker
    assert len(captured_splits) == 1
    split = captured_splits[0]
    for partition in (split.training, split.validation, split.test):
        assert all(
            right.features.as_of >= left.outcome.outcome_end_time
            for left, right in zip(partition, partition[1:], strict=False)
        )


def test_old_model_artifact_sampling_method_defaults_to_legacy() -> None:
    candidate = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=40,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
        )
    ).train_candidate(
        diverse_walk_forward_split(),
        model_id="legacy-sample-method",
        model_version="1.0.0",
    )
    payload = json.loads(candidate.artifact.to_json())
    payload.pop("outcome_sampling_method_version")
    legacy = LinearModelArtifact.from_json(json.dumps(payload))
    assert legacy.outcome_sampling_method_version == 1
    assert LinearPredictionModel(legacy).calibrated is False


def test_model_feature_vector_distinguishes_missing_from_neutral_values() -> None:
    features = PredictionFeatures.from_analysis(analysis_for(candle(0)))
    feature_names = (
        *_LINEAR_FEATURE_NAMES,
        *_BASE_MISSINGNESS_FEATURE_NAMES,
        "custom.flow",
        "custom.flow.is_missing",
    )
    missing_features = replace(
        features,
        order_book_imbalance=None,
        additional_features={"custom.flow": None},
    )
    neutral_features = replace(
        features,
        order_book_imbalance=Decimal("0"),
        additional_features={"custom.flow": Decimal("0")},
    )

    missing_vector = dict(zip(
        feature_names,
        _model_feature_vector(
            missing_features,
            feature_names,
            require_additional_features=True,
        ),
        strict=True,
    ))
    neutral_vector = dict(zip(
        feature_names,
        _model_feature_vector(
            neutral_features,
            feature_names,
            require_additional_features=True,
        ),
        strict=True,
    ))

    assert missing_vector["order_book_imbalance"] == neutral_vector["order_book_imbalance"] == 0
    assert missing_vector["order_book_imbalance.is_missing"] == 1
    assert neutral_vector["order_book_imbalance.is_missing"] == 0
    assert missing_vector["custom.flow"] == neutral_vector["custom.flow"] == 0
    assert missing_vector["custom.flow.is_missing"] == 1
    assert neutral_vector["custom.flow.is_missing"] == 0

    absent_dynamic_features = replace(features, additional_features={})
    absent_vector = dict(zip(
        feature_names,
        _model_feature_vector(
            absent_dynamic_features,
            feature_names,
            require_additional_features=True,
        ),
        strict=True,
    ))
    assert absent_vector["custom.flow.is_missing"] == 1

def test_training_sampler_balances_instruments_and_spans_each_fit_period() -> None:
    first_asset = instrument()
    second_asset = replace(first_asset, symbol="ETH/USDT", base_asset="ETH")
    examples: list[LabelledTrainingExample] = []
    for selected_instrument in (first_asset, second_asset):
        for index in range(20):
            example = labelled_example(index)
            examples.append(
                LabelledTrainingExample(
                    features=replace(
                        example.features,
                        instrument=selected_instrument,
                    ),
                    outcome=replace(
                        example.outcome,
                        instrument=selected_instrument,
                    ),
                )
            )

    sampled = LocalApplicationOrchestrator._sample_training_examples(
        examples,
        maximum_count=10,
    )
    assert len(sampled) == 10
    for selected_instrument in (first_asset, second_asset):
        rows = [
            item for item in sampled
            if item.features.instrument == selected_instrument
        ]
        assert len(rows) == 5
        assert rows[0].features.as_of == BASE
        assert rows[-1].features.as_of == BASE + timedelta(hours=19)


def test_training_sampler_never_exceeds_a_cap_smaller_than_asset_count() -> None:
    examples = []
    for index, symbol in enumerate(("BTC/USDT", "ETH/USDT", "SOL/USDT")):
        selected_instrument = replace(
            instrument(),
            symbol=symbol,
            base_asset=symbol.split("/")[0],
        )
        example = labelled_example(index)
        examples.append(
            LabelledTrainingExample(
                features=replace(example.features, instrument=selected_instrument),
                outcome=replace(example.outcome, instrument=selected_instrument),
            )
        )

    sampled = LocalApplicationOrchestrator._sample_training_examples(
        examples,
        maximum_count=2,
    )
    assert len(sampled) == 2

def test_strategy_return_uses_confirmed_trailing_exit_on_next_candle() -> None:
    horizon = PredictionHorizon("2m", timedelta(minutes=2))
    rows = (
        candle(0, "100", "101", "99"),
        replace(
            candle(1, "104", "106", "99"),
            open=Decimal("100"),
        ),
        replace(
            candle(2, "98", "100", "97"),
            open=Decimal("98"),
        ),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = _test_labeler().label(features, rows, horizon)

    assert label.entry_price == Decimal("100")
    assert label.exit_price == Decimal("98")
    assert label.realised_return == Decimal("-0.02")
    assert label.is_surge is True
    assert label.strategy_exit_reason == "trailing-stop"
    assert label.strategy_realised_return is not None
    # The watermark formed in the preceding candle becomes active for
    # this candle; the opening gap is filled at its open, not at the stop.
    assert label.strategy_realised_return == Decimal("-0.02")
    assert label.time_to_surge_seconds is not None


def test_strategy_trailing_stop_does_not_use_ambiguous_same_bar_low_after_new_high() -> None:
    horizon = PredictionHorizon("1m", timedelta(minutes=1))
    rows = (
        candle(0, "100", "101", "99"),
        replace(
            candle(1, "109", "110", "99"),
            open=Decimal("100"),
        ),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))

    label = _test_labeler().label(features, rows, horizon)

    # The candle's low could have occurred before its high. A stop raised by
    # that high cannot be assumed to have been active at the earlier low.
    assert label.strategy_exit_reason == "horizon-expiry"
    assert label.strategy_realised_return == Decimal("0.09")


def test_strategy_label_enters_at_next_candle_open_not_feature_close() -> None:
    rows = (
        candle(0, "100", "101", "99"),
        replace(
            candle(1, "102", "103", "101"),
            open=Decimal("101"),
        ),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = _test_labeler().label(features, rows, HORIZON_1M)

    assert label.entry_price == Decimal("101")
    assert label.realised_return == Decimal("102") / Decimal("101") - Decimal("1")
    assert label.strategy_exit_reason == "horizon-expiry"


def test_labeler_rejects_horizon_ending_inside_a_candle() -> None:
    anchor_open = BASE
    anchor = replace(
        candle(0, "100"),
        timeframe="5m",
        close_time=anchor_open + timedelta(minutes=5) - timedelta(milliseconds=1),
    )
    next_open = anchor_open + timedelta(minutes=5)
    future = replace(
        candle(5, "110", "120", "90"),
        timeframe="5m",
        close_time=next_open + timedelta(minutes=5) - timedelta(milliseconds=1),
    )
    features = PredictionFeatures.from_analysis(analysis_for(anchor))

    # A one-minute horizon falls inside the next five-minute OHLC candle.
    # Its later high/low/close cannot be used as though they occurred by +1m.
    with pytest.raises(IncompleteOutcomeWindowError, match="inside a candle"):
        _test_labeler().label(
            features,
            (anchor, future),
            PredictionHorizon("1m", timedelta(minutes=1)),
        )


def test_strategy_label_records_stop_first_for_same_candle_collision() -> None:
    rows = (
        candle(0, "100", "101", "99"),
        replace(
            candle(1, "106", "107", "93"),
            open=Decimal("100"),
        ),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = _test_labeler().label(features, rows, HORIZON_1M)

    assert label.is_surge is False
    assert label.strategy_exit_reason == "stop-loss"
    assert label.strategy_realised_return == Decimal("-0.06")

def test_forecast_evaluator_reports_net_selected_strategy_return_at_live_threshold() -> None:
    selected = candle(0)
    features = replace(
        PredictionFeatures.from_analysis(analysis_for(selected)),
        spread_percent=Decimal("0.20"),
    )
    outcome = OutcomeLabel(
        instrument=features.instrument,
        timeframe=features.timeframe,
        horizon=HORIZON_1M,
        feature_as_of=features.as_of,
        outcome_end_time=features.as_of + timedelta(minutes=1),
        entry_price=Decimal("100"),
        exit_price=Decimal("101"),
        realised_return=Decimal("0.01"),
        maximum_favourable_return=Decimal("0.06"),
        maximum_adverse_return=Decimal("-0.01"),
        direction=TradeDirection.LONG,
        is_surge=True,
        strategy_realised_return=Decimal("0.04"),
        strategy_exit_reason="trailing-stop",
        time_to_surge_seconds=Decimal("30"),
    )
    forecast = replace(
        forecast_for(features),
        surge_probability=Decimal("0.80"),
        expected_return=Decimal("0.04"),
        lower_return_bound=Decimal("0.03"),
        upper_return_bound=Decimal("0.05"),
    )

    metrics = ForecastEvaluator().evaluate((
        ForecastEvaluationExample(features, forecast, outcome),
    ))

    assert metrics.surge_probability_threshold == Decimal("0.70")
    assert metrics.strategy_signal_count == 1
    assert metrics.strategy_gross_mean_return == Decimal("0.04")
    # 0.2% spread + 0.2% two-sided fees + 0.1% two-sided slippage.
    assert metrics.estimated_net_strategy_mean_return == Decimal("0.035")
    assert metrics.estimated_net_strategy_positive_rate == Decimal("1")
    assert metrics.selected_signals_with_spread == 1


def test_forecast_evaluator_marks_missing_historical_spread_coverage() -> None:
    selected = candle(0)
    features = PredictionFeatures.from_analysis(analysis_for(selected))
    outcome = OutcomeLabel(
        instrument=features.instrument,
        timeframe=features.timeframe,
        horizon=HORIZON_1M,
        feature_as_of=features.as_of,
        outcome_end_time=features.as_of + timedelta(minutes=1),
        entry_price=Decimal("100"),
        exit_price=Decimal("101"),
        realised_return=Decimal("0.01"),
        maximum_favourable_return=Decimal("0.06"),
        maximum_adverse_return=Decimal("-0.01"),
        direction=TradeDirection.LONG,
        is_surge=True,
        strategy_realised_return=Decimal("0.04"),
    )
    forecast = replace(
        forecast_for(features),
        surge_probability=Decimal("0.80"),
        expected_return=Decimal("0.04"),
    )

    metrics = ForecastEvaluator().evaluate((
        ForecastEvaluationExample(features, forecast, outcome),
    ))

    assert metrics.strategy_signal_count == 1
    assert metrics.estimated_net_strategy_mean_return is None
    assert metrics.estimated_net_strategy_positive_rate is None
    assert metrics.selected_signals_with_spread == 0
    assert metrics.selected_signal_spread_coverage == Decimal("0")


def test_forecast_evaluator_reports_all_test_row_spread_coverage_separately() -> None:
    rows: list[ForecastEvaluationExample] = []
    feature_cases: tuple[
        tuple[Candle, dict[str, Decimal] | None, Decimal], ...
    ] = (
        (candle(0), {"execution.spread_percent": Decimal("0")}, Decimal("0.80")),
        (
            candle(1),
            {"execution.spread_percent": Decimal("0.20")},
            Decimal("0.20"),
        ),
        (candle(2), None, Decimal("0.10")),
    )
    for selected_candle, additional_features, surge_probability in feature_cases:
        features = PredictionFeatures.from_analysis(analysis_for(selected_candle))
        if additional_features is not None:
            features = replace(features, additional_features=additional_features)
        outcome = OutcomeLabel(
            instrument=features.instrument,
            timeframe=features.timeframe,
            horizon=HORIZON_1M,
            feature_as_of=features.as_of,
            outcome_end_time=features.as_of + timedelta(minutes=1),
            entry_price=Decimal("100"),
            exit_price=Decimal("101"),
            realised_return=Decimal("0.01"),
            maximum_favourable_return=Decimal("0.02"),
            maximum_adverse_return=Decimal("-0.01"),
            direction=TradeDirection.LONG,
            is_surge=False,
            strategy_realised_return=Decimal("0.01"),
        )
        forecast = replace(
            forecast_for(features),
            surge_probability=surge_probability,
        )
        rows.append(ForecastEvaluationExample(features, forecast, outcome))

    metrics = ForecastEvaluator().evaluate(tuple(rows))

    # The only positive spread belongs to a non-selected test row.
    # A zero spread represents a locked quote and is not valid evidence.
    assert metrics.sample_count == 3
    assert metrics.test_rows_with_spread == 1
    assert metrics.test_row_spread_coverage == Decimal(1) / Decimal(3)
    assert metrics.strategy_signal_count == 1
    assert metrics.selected_signals_with_spread == 0
    assert metrics.selected_signal_spread_coverage == Decimal("0")
    assert metrics.estimated_net_strategy_mean_return is None


def test_early_surge_research_head_fails_closed_without_training_class_variation() -> None:
    split = diverse_walk_forward_split()
    no_positive_training = tuple(
        replace(
            example,
            outcome=replace(
                example.outcome,
                is_surge=False,
                time_to_surge_seconds=None,
            ),
        )
        for example in split.training
    )
    trainer = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=20,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
            maximum_calibration_ece=1.0,
        )
    )

    result = trainer.train_early_surge_research(
        replace(split, training=no_positive_training)
    )

    assert result["status"] == "insufficient_training_class_variation"
    assert result["calibrated"] is False
    assert result["training_early_surge_positive_count"] == 0
    assert result["training_early_surge_negative_count"] == 60


def test_early_surge_research_head_requires_both_validation_audit_classes() -> None:
    split = diverse_walk_forward_split()
    no_positive_audit = tuple(
        replace(
            example,
            outcome=replace(
                example.outcome,
                is_surge=False,
                time_to_surge_seconds=None,
            ),
        )
        for example in split.validation[15:]
    )
    trainer = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=20,
            minimum_training_samples=30,
            minimum_calibration_samples=15,
            maximum_calibration_ece=1.0,
        )
    )

    result = trainer.train_early_surge_research(
        replace(split, validation=(*split.validation[:15], *no_positive_audit))
    )

    assert result["status"] == "uncalibrated_research_only"
    assert result["calibrated"] is False
    assert result["calibration_audit_early_surge_positive_count"] == 0
    assert result["calibration_audit_early_surge_negative_count"] == 15



def test_return_regression_caps_step_for_highly_correlated_features() -> None:
    sample_count = 240
    raw_values = tuple(
        math.sin(index * 0.071) + (0.35 * math.cos(index * 0.019))
        for index in range(sample_count)
    )
    mean = sum(raw_values) / sample_count
    scale = math.sqrt(
        sum((value - mean) ** 2 for value in raw_values) / sample_count
    )
    standardised = tuple((value - mean) / scale for value in raw_values)

    # Repeated missingness indicators and related features can produce
    # near-identical columns after the training standardisation step.
    vectors = tuple(
        tuple(value for _ in range(194))
        for value in standardised
    )
    labels = tuple(0.02 * value for value in standardised)
    trainer = LinearModelTrainer(
        LinearModelTrainingConfig(
            epochs=350,
            learning_rate=0.04,
            l2_penalty=0.001,
        )
    )

    weights = trainer._fit_regression(vectors, labels)

    assert all(math.isfinite(weight) for weight in weights)
    assert max(abs(weight) for weight in weights) < 0.001
    assert sum(weights[1:]) == pytest.approx(0.02, abs=0.001)
    predictions = tuple(
        weights[0]
        + sum(
            weight * value
            for weight, value in zip(weights[1:], vector, strict=True)
        )
        for vector in vectors
    )
    assert max(
        abs(prediction - label)
        for prediction, label in zip(predictions, labels, strict=True)
    ) < 0.001


def _split_catalogue(
    selected: Instrument,
    effective_at: datetime,
    *,
    announced_at: datetime | None = None,
    retrieved_at: datetime = BASE + timedelta(days=3),
    verified_at: datetime = BASE + timedelta(days=3),
    factor: Decimal = Decimal("10"),
) -> CorporateActionCatalogue:
    coverage = CorporateActionCoverage(
        exchange_id=selected.exchange_id,
        market_type=selected.market_type,
        product_type=selected.product_type,
        symbol=selected.symbol,
        coverage_start=BASE - timedelta(days=365),
        coverage_end=BASE + timedelta(days=3650),
        complete=True,
        retrieved_at=BASE,
        verified_at=BASE,
        valid_until=BASE + timedelta(days=3650),
        source_url="https://www.binance.com/en/support/announcement",
    )
    event = CorporateActionEvent(
        event_id="test-split-event",
        exchange_id=selected.exchange_id,
        market_type=selected.market_type,
        product_type=selected.product_type,
        symbol=selected.symbol,
        action_type="stock_split",
        effective_at=effective_at,
        announced_at=announced_at,
        retrieved_at=retrieved_at,
        verified_at=verified_at,
        source_url=(
            "https://www.binance.com/en/support/announcement/detail/test-split-event"
        ),
        price_adjustment_factor=factor,
    )
    return CorporateActionCatalogue(
        version="test-split-catalogue-v1",
        generated_at=verified_at,
        events=(event,),
        coverage=(coverage,),
    )


def test_default_labeler_fails_closed_without_verified_corporate_action_coverage() -> None:
    rows = (candle(0), candle(1))
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))

    with pytest.raises(CorporateActionWindowRejected) as rejected:
        HistoricalOutcomeLabeler().label(features, rows, HORIZON_1M)

    assert rejected.value.assessment.reason == "coverage_missing"


@pytest.mark.parametrize(
    ("factor", "announcement_delay"),
    (
        (Decimal("0.1"), timedelta(days=2)),
        (Decimal("8"), timedelta(days=3)),
    ),
    ids=("reverse-split", "forward-split"),
)
def test_outcome_labels_exclude_forward_and_reverse_split_windows(
    factor: Decimal,
    announcement_delay: timedelta,
) -> None:
    selected = instrument()
    prices = [Decimal("100")] * 22 + [Decimal("100") * factor] * 18
    rows = tuple(
        candle(
            index,
            close=str(prices[index]),
            high=str(prices[index] * Decimal("1.01")),
            low=str(prices[index] * Decimal("0.99")),
            selected_instrument=selected,
        )
        for index in range(40)
    )
    assert rows[22].close / rows[21].close == factor
    features = PredictionFeatures.from_analysis(analysis_for(rows[20]))
    effective_at = rows[22].open_time
    catalogue = _split_catalogue(
        selected,
        effective_at,
        announced_at=features.as_of + announcement_delay,
        factor=factor,
    )
    diagnostics = CorporateActionDiagnostics()
    labeler = HistoricalOutcomeLabeler(
        corporate_action_catalogue=catalogue,
        corporate_action_diagnostics=diagnostics,
    )

    with pytest.raises(CorporateActionWindowRejected) as rejected:
        labeler.label(features, rows, PredictionHorizon("2m", timedelta(minutes=2)))

    assert rejected.value.assessment.reason == "corporate_action_boundary"
    assert labeler.label_many(
        (features,),
        rows,
        PredictionHorizon("2m", timedelta(minutes=2)),
    ) == ()
    diagnostics_payload = diagnostics.to_payload()
    assert diagnostics_payload["totals_by_reason"] == {
        "corporate_action_boundary": 2
    }
    assert diagnostics_payload["exclusions"][0]["stage"] == "outcome_window"


def test_feature_lookbacks_exclude_split_straddling_windows_then_resume_post_split() -> None:
    selected = instrument()
    rows = tuple(candle(index, selected_instrument=selected) for index in range(75))
    effective_at = rows[30].open_time
    catalogue = _split_catalogue(
        selected,
        effective_at,
        announced_at=BASE + timedelta(days=2),
    )
    learning = LearningApplicationModule(
        corporate_action_catalogue=catalogue,
        corporate_action_diagnostics=CorporateActionDiagnostics(),
    )

    analyses = learning.build_historical_analysis(
        selected,
        "1m",
        rows,
        minimum_history_candles=21,
        maximum_feature_lookback_candles=21,
    )
    timestamps = {item.features.as_of for item in analyses}

    # A lookback ending in the first post-action candle still includes pre-action
    # prices, so it is ineligible. Once the 21-candle lookback begins at the
    # effective boundary, the all-post-action window becomes eligible.
    assert rows[30].close_time not in timestamps
    assert rows[50].close_time in timestamps
    payload = learning.corporate_action_diagnostics.to_payload()
    assert payload["totals_by_stage"] == {"feature_lookback": 20}
    assert payload["totals_by_reason"] == {"corporate_action_boundary": 20}


def test_feature_generation_fails_closed_when_catalogue_has_no_coverage() -> None:
    selected = instrument()
    rows = tuple(candle(index, selected_instrument=selected) for index in range(30))
    learning = LearningApplicationModule()

    analyses = learning.build_historical_analysis(selected, "1m", rows)

    assert analyses == ()
    payload = learning.corporate_action_diagnostics.to_payload()
    assert payload["totals_by_reason"] == {"coverage_missing": 10}
    assert payload["totals_by_stage"] == {"feature_lookback": 10}


def test_label_configuration_fingerprint_includes_catalogue_semantics() -> None:
    selected = instrument()
    first = _test_corporate_action_catalogue(selected)
    changed = CorporateActionCatalogue(
        version="pytest-complete-empty-events-v2",
        generated_at=BASE,
        coverage=first.coverage,
    )

    first_fingerprint = HistoricalOutcomeLabeler(
        corporate_action_catalogue=first
    ).configuration_fingerprint
    changed_fingerprint = HistoricalOutcomeLabeler(
        corporate_action_catalogue=changed
    ).configuration_fingerprint

    assert first_fingerprint != changed_fingerprint


def test_outcome_labeler_reports_missing_candle_intervals_separately() -> None:
    selected = instrument()
    rows = (
        candle(0, selected_instrument=selected),
        candle(1, selected_instrument=selected),
        candle(3, selected_instrument=selected),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    diagnostics = CorporateActionDiagnostics()
    labeler = _test_labeler(corporate_action_diagnostics=diagnostics)

    assert labeler.label_many(
        (features,),
        rows,
        PredictionHorizon("2m", timedelta(minutes=2)),
    ) == ()
    assert diagnostics.to_payload()["totals_by_reason"] == {
        "missing_candle_interval": 1
    }


def test_round_trip_cost_rejects_locked_bid_ask() -> None:
    instrument = Instrument(
        exchange_id="binance",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
    )
    ticker = MarketTicker(
        instrument=instrument,
        observed_at=BASE,
        last_price=Decimal("100"),
        bid_price=Decimal("100"),
        ask_price=Decimal("100"),
    )

    estimate = _estimate_round_trip_cost(
        ticker,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("5"),
    )

    assert estimate is None


@pytest.mark.asyncio
async def test_default_runtime_suppresses_training_bootstrap_and_manual_queue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application, trading, _ = make_application_runtime(
        with_model=False,
        timeframe="5m",
        prediction_horizon=HORIZON_5M,
    )
    application.config = ApplicationRuntimeConfig.from_env(
        {"APP_DATABASE_PATH": ":memory:"}
    )
    application.model_training_config = ModelTrainingRuntimeConfig.from_env({})
    training_config = application.model_training_config
    assert training_config is not None
    application.learning_module = object()  # type: ignore[assignment]
    application.model_registry = object()  # type: ignore[assignment]
    application._running = True
    scheduled_training_calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    async def record_scheduled_training(
        *args: Any,
        **kwargs: Any,
    ) -> None:
        scheduled_training_calls.append((args, kwargs))

    monkeypatch.setattr(
        application,
        "_run_training_background",
        record_scheduled_training,
    )

    try:
        await application.run_cycle()
        await asyncio.sleep(0)

        assert training_config.enabled is False
        assert application.config.history_bootstrap_enabled is False
        assert application._training_task is None
        assert application._history_bootstrap_task is None
        assert scheduled_training_calls == []

        manual = await application._queue_manual_training()
        assert manual["status"] == "disabled"
        assert application._training_task is None
        assert scheduled_training_calls == []
    finally:
        application._running = False
        await trading.close()
        application.close()


@pytest.mark.asyncio
async def test_local_runtime_factory_uses_safe_defaults_with_isolated_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        CorporateActionCatalogue,
        "load",
        classmethod(
            lambda cls, _path: _test_corporate_action_catalogue()
        ),
    )
    environ = {
        "MARKET_DATA_DATABASE_PATH": str(tmp_path / "market.sqlite3"),
        "PAPER_TRADING_DATABASE_PATH": str(tmp_path / "paper.sqlite3"),
        "APP_DATABASE_PATH": str(tmp_path / "application.sqlite3"),
        "APP_MODEL_REGISTRY_DATABASE_PATH": str(tmp_path / "registry.sqlite3"),
        "APP_CORPORATE_ACTION_CATALOGUE_PATH": str(tmp_path / "catalogue.json"),
    }
    runtime = LocalApplicationRuntime.from_env(environ)
    training_config = runtime.orchestrator.model_training_config

    try:
        assert training_config is not None
        assert training_config.enabled is False
        assert runtime.orchestrator.config.history_bootstrap_enabled is False
        assert runtime.orchestrator.config.order_notional == Decimal("50")

        runtime.orchestrator._schedule_history_bootstrap(
            (instrument(),),
            "synthetic-test-scope",
            "synthetic-test-cycle",
            BASE,
        )
        assert runtime.orchestrator._history_bootstrap_task is None
    finally:
        await runtime.close()

