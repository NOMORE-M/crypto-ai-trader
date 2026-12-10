from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from crypto_trader.ai_prediction_decision import (
    ModelForecast,
    PredictionFeatures,
    PredictionHorizon,
)
from crypto_trader.foundation import Instrument, TradeDirection
from crypto_trader.learning_application import (
    ForecastEvaluationExample,
    ForecastEvaluator,
    HistoricalOutcomeLabeler,
    IncompleteOutcomeWindowError,
    InvalidEvaluationDataError,
    InvalidTrainingDataError,
    LabelledTrainingExample,
    LearningApplicationModule,
    OutcomeLabel,
    TemporalDatasetSplitter,
)
from crypto_trader.market_intelligence import (
    Candle,
    DataQualityReport,
    MarketAnalysis,
    MarketContext,
    MarketFeatureSet,
    TrendRegime,
    VolatilityRegime,
)

BASE = datetime(2026, 1, 1, tzinfo=UTC)
HORIZON_1M = PredictionHorizon("1m", timedelta(minutes=1))
HORIZON_90M = PredictionHorizon("90m", timedelta(minutes=90))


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


def candle(
    index: int,
    close: str = "100",
    high: str | None = None,
    low: str | None = None,
    *,
    selected_instrument: Instrument | None = None,
) -> Candle:
    price = Decimal(close)
    opened = BASE + timedelta(minutes=index)
    return Candle(
        instrument=selected_instrument or instrument(),
        timeframe="1m",
        open_time=opened,
        close_time=opened + timedelta(minutes=1) - timedelta(milliseconds=1),
        open=price,
        high=Decimal(high) if high is not None else price + Decimal("1"),
        low=Decimal(low) if low is not None else price - Decimal("1"),
        close=price,
        base_volume=Decimal("10"),
    )


def analysis_for(selected: Candle) -> MarketAnalysis:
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
        spread_percent=None,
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
    probability_up: Decimal = Decimal("0.8"),
    probability_down: Decimal = Decimal("0.1"),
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
        probability_up=probability_up,
        probability_down=probability_down,
        surge_probability=surge_probability,
        expected_return=expected_return,
        lower_return_bound=lower,
        upper_return_bound=upper,
        model_id="test",
        model_version="1",
        calibrated=True,
    )


def test_outcome_labeler_uses_only_future_candles_and_computes_excursions() -> None:
    rows = (
        candle(0, "100", "101", "99"),
        candle(1, "102", "103", "99"),
        candle(2, "107", "108", "105"),
        candle(3, "106", "107", "104"),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = HistoricalOutcomeLabeler().label(features, rows, HORIZON_1M)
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
        candle(1, "250", "260", "98"),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = HistoricalOutcomeLabeler(
        surge_excursion_threshold=Decimal("1.0"),
    ).label(features, rows, HORIZON_1M)
    assert label.realised_return == Decimal("1.5")
    assert label.maximum_favourable_return == Decimal("1.6")
    assert label.is_surge is True


def test_direction_deadband_labels_small_moves_as_no_trade() -> None:
    rows = (
        candle(0, "100"),
        candle(1, "100.05"),
    )
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    label = HistoricalOutcomeLabeler(
        directional_deadband=Decimal("0.001"),
    ).label(features, rows, HORIZON_1M)
    assert label.direction is TradeDirection.NO_TRADE


def test_labeler_rejects_missing_anchor_timestamp() -> None:
    rows = (candle(0), candle(1))
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    mismatched = replace(features, as_of=features.as_of + timedelta(seconds=1))
    with pytest.raises(InvalidTrainingDataError, match="close time"):
        HistoricalOutcomeLabeler().label(mismatched, rows, HORIZON_1M)


def test_labeler_rejects_missing_history_intervals() -> None:
    rows = (candle(0), candle(1), candle(3))
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    with pytest.raises(InvalidTrainingDataError, match="missing intervals"):
        HistoricalOutcomeLabeler().label(features, rows, HORIZON_1M)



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
        HistoricalOutcomeLabeler()._validate_history(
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
        HistoricalOutcomeLabeler().label(features, rows, HORIZON_1M)


def test_labeler_rejects_unordered_history() -> None:
    rows = (candle(0), candle(2), candle(1))
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    with pytest.raises(InvalidTrainingDataError, match="invalid, duplicate, or unordered"):
        HistoricalOutcomeLabeler().label(features, rows, HORIZON_1M)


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
        HistoricalOutcomeLabeler().label(features, mismatched_rows, HORIZON_1M)


def test_labeler_requires_full_forward_horizon() -> None:
    rows = (candle(0),)
    features = PredictionFeatures.from_analysis(analysis_for(rows[0]))
    with pytest.raises(IncompleteOutcomeWindowError):
        HistoricalOutcomeLabeler().label(features, rows, HORIZON_1M)


def test_label_many_omits_only_incomplete_trailing_horizons() -> None:
    app = LearningApplicationModule()
    rows = tuple(candle(index, str(100 + index)) for index in range(30))
    analyses = app.build_historical_analysis(instrument(), "1m", rows)
    labels = app.label_historical_examples(analyses, rows, HORIZON_1M)
    assert len(analyses) == 10
    assert len(labels) == 9
    assert labels[-1].features.as_of == rows[-2].close_time


def test_historical_analysis_uses_a_bounded_lookback() -> None:
    app = LearningApplicationModule()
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


def test_historical_analysis_rejects_partial_candles_without_missing_intervals() -> None:
    app = LearningApplicationModule()
    complete_rows = tuple(candle(index) for index in range(25))
    partial_last = replace(
        complete_rows[-1],
        close_time=complete_rows[-1].close_time - timedelta(seconds=30),
    )
    rows = (*complete_rows[:-1], partial_last)

    with pytest.raises(InvalidTrainingDataError, match="partial candles"):
        app.build_historical_analysis(instrument(), "1m", rows)


def test_historical_analysis_rejects_short_feature_lookback() -> None:
    app = LearningApplicationModule()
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
    )
    example = ForecastEvaluationExample(
        features=features,
        forecast=forecast_for(features),
        outcome=outcome,
    )
    result = ForecastEvaluator().evaluate((example,))
    assert result.sample_count == 1
    assert result.directional_accuracy == Decimal("1")
    assert result.directional_brier_score == Decimal("0.06")
    assert result.surge_brier_score == Decimal("0.04")
    assert result.expected_return_mean_absolute_error == Decimal("0")
    assert result.prediction_interval_coverage == Decimal("1")
    assert result.surge_precision == Decimal("1")
    assert result.surge_recall == Decimal("1")


def test_forecast_evaluator_treats_probability_ties_as_no_trade() -> None:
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
        probability_up=Decimal("0.4"),
        probability_down=Decimal("0.4"),
        surge_probability=Decimal("0.1"),
        expected_return=Decimal("0"),
        lower=Decimal("-0.01"),
        upper=Decimal("0.01"),
    )
    result = ForecastEvaluator().evaluate(
        (ForecastEvaluationExample(features, forecast, outcome),)
    )
    assert result.directional_accuracy == Decimal("1")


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
