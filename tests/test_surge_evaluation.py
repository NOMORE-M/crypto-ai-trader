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
from crypto_trader.foundation import Instrument
from crypto_trader.market_intelligence import Candle, TrendRegime, VolatilityRegime
from crypto_trader.surge_evaluation import (
    SurgeEvaluationConfig,
    SurgeForecastObservation,
    SurgeSymbolSeries,
    _simulate_long_exit,
    evaluate_surge_universe,
)

BASE = datetime(2026, 1, 1, tzinfo=UTC)
HORIZON_15M = PredictionHorizon("15m", timedelta(minutes=15))


def make_instrument(
    symbol: str,
    *,
    increments: bool = True,
    minimum_quantity: Decimal | None = None,
) -> Instrument:
    return Instrument(
        exchange_id="binance",
        symbol=symbol,
        base_asset=symbol.split("/", maxsplit=1)[0],
        quote_asset="USDT",
        product_type="spot",
        supports_long=True,
        supports_short=False,
        min_quantity=minimum_quantity,
        min_notional=Decimal("1"),
        price_increment=Decimal("0.1") if increments else None,
        quantity_increment=Decimal("0.01") if increments else None,
    )


def make_candle(
    instrument: Instrument,
    index: int,
    opened: str,
    high: str,
    low: str,
    closed: str,
) -> Candle:
    open_time = BASE + timedelta(minutes=5 * index)
    return Candle(
        instrument=instrument,
        timeframe="5m",
        open_time=open_time,
        close_time=open_time + timedelta(minutes=5) - timedelta(milliseconds=1),
        open=Decimal(opened),
        high=Decimal(high),
        low=Decimal(low),
        close=Decimal(closed),
        base_volume=Decimal("100"),
    )


def make_series(
    symbol: str,
    *,
    probability: str = "0.90",
    spread: Decimal | None = Decimal("0.20"),
    surge: bool = True,
    late: bool = False,
    collision: bool = False,
    increments: bool = True,
    unseen: bool = False,
    forecasts: bool = True,
    minimum_quantity: Decimal | None = None,
) -> SurgeSymbolSeries:
    selected = make_instrument(
        symbol,
        increments=increments,
        minimum_quantity=minimum_quantity,
    )
    rows = [
        make_candle(selected, index, "100", "100.4", "99.6", "100.2")
        for index in range(12)
    ]
    feature_close = "102" if late else "100.5"
    rows.append(
        make_candle(
            selected,
            12,
            "101.9" if late else "100.2",
            "102.2" if late else "100.7",
            "100.0" if not late else "101.8",
            feature_close,
        )
    )
    if collision:
        future = [
            ("100.5", "106", "94", "105"),
            ("105", "106", "100", "104"),
            ("104", "106", "102", "105"),
        ]
    elif surge:
        future = [
            ("100.5", "106", "100", "104"),
            ("104", "110", "104.5", "109"),
            ("109", "112", "108", "111"),
        ]
    else:
        future = [
            ("100.5", "101", "100", "100.8"),
            ("100.8", "101.2", "100.3", "100.5"),
            ("100.5", "100.8", "100.2", "100.4"),
        ]
    rows.extend(
        make_candle(selected, 13 + index, *values)
        for index, values in enumerate(future)
    )
    point: tuple[SurgeForecastObservation, ...] = ()
    if forecasts:
        feature_candle = rows[12]
        features = PredictionFeatures(
            instrument=selected,
            timeframe="5m",
            as_of=feature_candle.close_time,
            latest_close=feature_candle.close,
            return_1=None,
            return_3=None,
            sma_5=None,
            sma_20=None,
            rsi_14=None,
            atr_14=None,
            realised_volatility_20=None,
            volume_ratio_20=None,
            spread_percent=spread,
            order_book_imbalance=None,
            trend_regime=TrendRegime.SIDEWAYS,
            volatility_regime=VolatilityRegime.NORMAL,
            trend_strength=None,
            context_confidence=Decimal("1"),
            data_quality_score=Decimal("1"),
        )
        forecast = ModelForecast(
            horizon=HORIZON_15M,
            generated_at=feature_candle.close_time,
            training_data_cutoff=feature_candle.close_time - timedelta(days=1),
            probability_up=Decimal("0.50"),
            probability_down=Decimal("0.10"),
            surge_probability=Decimal(probability),
            expected_return=Decimal("0.05"),
            lower_return_bound=Decimal("-0.02"),
            upper_return_bound=Decimal("0.10"),
            model_id="synthetic",
            model_version="1",
            calibrated=True,
        )
        point = (SurgeForecastObservation(features=features, forecast=forecast),)
    return SurgeSymbolSeries(
        instrument=selected,
        timeframe="5m",
        candles=tuple(rows),
        forecasts=point,
        unseen_instrument=unseen,
    )


def test_synthetic_universe_flags_only_the_surge_symbol_and_beats_breakout_alerts() -> None:
    report = evaluate_surge_universe(
        (
            make_series("TOWNS/USDT", surge=True, unseen=True),
            make_series("FLAT1/USDT", probability="0.10", surge=False),
            make_series("FLAT2/USDT", probability="0.10", surge=False),
            make_series("FLAT3/USDT", probability="0.10", surge=False),
            make_series("FLAT4/USDT", probability="0.10", surge=False),
            make_series("FLAT5/USDT", probability="0.10", surge=False),
        )
    )

    assert report.overall.sample_count == 6
    assert report.overall.actual_surge_count == 1
    assert report.overall.model_signal_count == 1
    assert report.overall.true_positives == 1
    assert report.overall.false_positives == 0
    assert report.overall.false_negatives == 0
    assert report.overall.precision == Decimal("1")
    assert report.overall.recall == Decimal("1")
    assert report.overall.false_alarms_per_full_universe_scan == Decimal("0")
    assert report.overall.naive_breakout_count == 6
    assert report.overall.naive_breakout_precision == Decimal("1") / Decimal("6")
    assert report.overall.buy_and_hold_after_cost_mean_return is not None
    assert report.unseen_instruments.sample_count == 1
    assert report.by_horizon["15m"].early_surge_count == 1
    assert set(report.complete_scans_by_horizon) == {
        "15m", "30m", "1h", "4h", "8h", "12h", "18h", "24h"
    }
    assert report.complete_scans_by_horizon["15m"] == 1
    assert sum(report.complete_scans_by_horizon.values()) == 1


def test_entry_metrics_are_decimal_tick_and_lot_rounded_and_hand_calculable() -> None:
    report = evaluate_surge_universe((make_series("TOWNS/USDT"),))
    row = report.observations[0]

    assert row.actual_surge is True
    assert row.early_surge is True
    assert row.raw_entry_open == Decimal("100.5")
    assert row.signal_price == Decimal("100.5")
    assert row.base_low == Decimal("99.6")
    assert row.base_low_time < row.feature_as_of
    assert row.effective_entry_price == Decimal("100.8007")
    assert row.effective_exit_price == Decimal("110.6892")
    assert row.entry_low_quality is not None
    assert Decimal("0") < row.entry_low_quality < (Decimal("1") / Decimal("3"))
    assert row.capture_ratio is not None
    assert row.capture_ratio > Decimal("0.80")
    assert row.exit_giveback is not None
    assert Decimal("0") <= row.exit_giveback < Decimal("0.20")
    assert row.maximum_adverse_excursion is not None
    assert report.overall.after_cost_expectancy_per_signal == row.net_return
    assert report.overall.selected_signal_spread_coverage == Decimal("1")


def test_near_top_candidate_is_refused_by_one_third_entry_guard() -> None:
    report = evaluate_surge_universe((make_series("LATE/USDT", late=True),))

    assert report.observations == ()
    assert report.exclusions["late_entry_refused"] == 1
    assert report.overall.sample_count == 0


def test_same_candle_stop_and_target_collision_is_a_false_alarm() -> None:
    report = evaluate_surge_universe((make_series("COLLISION/USDT", collision=True),))

    assert report.observations[0].actual_surge is False
    assert report.observations[0].model_signal is True
    assert report.overall.true_positives == 0
    assert report.overall.false_positives == 1
    assert report.overall.precision == Decimal("0")
    assert report.overall.false_alarms_per_full_universe_scan == Decimal("1")


def test_trailing_stop_raised_inside_candle_activates_only_on_next_candle() -> None:
    selected = make_instrument("TRAIL/USDT")
    future = (
        make_candle(selected, 0, "100", "110", "98", "106"),
        make_candle(selected, 1, "109", "110", "107", "108"),
    )

    assert _simulate_long_exit(future, Decimal("100"), SurgeEvaluationConfig()) == Decimal(
        "107.8"
    )


def test_missing_spread_or_exchange_increments_withholds_after_cost_metrics() -> None:
    no_spread = evaluate_surge_universe((make_series("NOSPREAD/USDT", spread=None),))
    no_filters = evaluate_surge_universe((make_series("NOFILTER/USDT", increments=False),))

    assert no_spread.observations[0].net_return is None
    assert no_spread.observations[0].execution_unavailable_reason == (
        "positive_feature_time_spread_unavailable"
    )
    assert no_spread.overall.selected_signal_spread_coverage == Decimal("0")
    assert no_spread.overall.after_cost_expectancy_per_signal is None
    assert no_filters.observations[0].net_return is None
    assert no_filters.observations[0].execution_unavailable_reason == (
        "price_or_quantity_increment_unavailable"
    )
    assert no_filters.overall.after_cost_expectancy_per_signal is None


def test_minimum_quantity_filter_and_zero_spread_fail_closed() -> None:
    below_minimum = evaluate_surge_universe(
        (make_series("MINQ/USDT", minimum_quantity=Decimal("2")),)
    )
    locked_spread = evaluate_surge_universe(
        (make_series("LOCKED/USDT", spread=Decimal("0")),)
    )

    assert below_minimum.observations[0].net_return is None
    assert below_minimum.observations[0].execution_unavailable_reason == (
        "rounded_quantity_below_minimum"
    )
    assert below_minimum.overall.after_cost_expectancy_per_signal is None
    assert locked_spread.observations[0].net_return is None
    assert locked_spread.observations[0].execution_unavailable_reason == (
        "positive_feature_time_spread_unavailable"
    )


def test_incomplete_universe_scan_is_not_used_as_a_zero_false_alarm_denominator() -> None:
    report = evaluate_surge_universe(
        (
            make_series("PRESENT/USDT"),
            make_series("MISSING/USDT", forecasts=False),
        )
    )

    assert report.overall.sample_count == 1
    assert report.complete_scans_by_horizon["15m"] == 0
    assert report.overall.false_alarms_per_full_universe_scan is None


def test_missing_candle_interval_excludes_only_that_sample() -> None:
    original = make_series("GAP/USDT")
    rows = list(original.candles)
    rows[13:] = [
        replace(
            candle,
            open_time=candle.open_time + timedelta(minutes=5),
            close_time=candle.close_time + timedelta(minutes=5),
        )
        for candle in rows[13:]
    ]
    gapped = replace(original, candles=tuple(rows))

    report = evaluate_surge_universe((gapped,))

    assert report.observations == ()
    assert report.exclusions["missing_candle_interval"] == 1


def test_incomplete_forward_horizon_is_not_counted_as_a_negative_event() -> None:
    original = make_series("INCOMPLETE/USDT")
    incomplete = replace(original, candles=original.candles[:-1])

    report = evaluate_surge_universe((incomplete,))

    assert report.observations == ()
    assert report.exclusions["incomplete_forward_horizon"] == 1
    assert report.overall.actual_surge_count == 0


def test_one_bar_five_minute_horizon_is_excluded_from_primary_metrics() -> None:
    selected = make_instrument("ONEBAR/USDT")
    rows = list(make_series("ONEBAR/USDT").candles)
    features = PredictionFeatures(
        instrument=selected,
        timeframe="5m",
        as_of=rows[12].close_time,
        latest_close=rows[12].close,
        return_1=None,
        return_3=None,
        sma_5=None,
        sma_20=None,
        rsi_14=None,
        atr_14=None,
        realised_volatility_20=None,
        volume_ratio_20=None,
        spread_percent=Decimal("0.20"),
        order_book_imbalance=None,
        trend_regime=TrendRegime.SIDEWAYS,
        volatility_regime=VolatilityRegime.NORMAL,
        trend_strength=None,
        context_confidence=Decimal("1"),
        data_quality_score=Decimal("1"),
    )
    forecast = ModelForecast(
        horizon=PredictionHorizon("5m", timedelta(minutes=5)),
        generated_at=rows[12].close_time,
        training_data_cutoff=rows[12].close_time - timedelta(days=1),
        probability_up=Decimal("0.5"),
        probability_down=Decimal("0.1"),
        surge_probability=Decimal("0.9"),
        expected_return=Decimal("0.05"),
        lower_return_bound=Decimal("-0.02"),
        upper_return_bound=Decimal("0.10"),
        model_id="synthetic",
        model_version="1",
        calibrated=True,
    )
    series = SurgeSymbolSeries(
        instrument=selected,
        timeframe="5m",
        candles=tuple(rows),
        forecasts=(SurgeForecastObservation(features, forecast),),
    )

    report = evaluate_surge_universe((series,))

    assert report.observations == ()
    assert report.exclusions["one_bar_5m_horizon_excluded_from_primary_evaluation"] == 1
    expected_horizons = {"15m", "30m", "1h", "4h", "8h", "12h", "18h", "24h"}
    assert set(report.by_horizon) == expected_horizons
    assert set(report.complete_scans_by_horizon) == expected_horizons
    assert report.by_horizon["15m"].sample_count == 0
    assert all(value == 0 for value in report.complete_scans_by_horizon.values())
