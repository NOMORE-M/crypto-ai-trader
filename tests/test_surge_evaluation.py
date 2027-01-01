from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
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
    QT_EARLY_FORECAST_SCHEMA_ID,
    QT_EARLY_FORECAST_SCHEMA_VERSION,
    QT_EVENT_EVALUATION_SCHEMA_ID,
    QT_EVENT_EVALUATION_SCHEMA_VERSION,
    FourStateSurgeProbabilities,
    QTEarlyForecastObservation,
    SurgeCohortRow,
    SurgeEvaluationConfig,
    SurgeExecutionQuoteEvent,
    SurgeForecastObservation,
    SurgeSymbolSeries,
    _conditional_outcome_state,
    _simulate_long_exit,
    build_surge_conditional_cohort,
    default_surge_early_windows,
    evaluate_surge_event_episodes,
    evaluate_surge_event_execution,
    evaluate_surge_universe,
    simulate_surge_execution_path,
    simulate_surge_market_order,
    split_surge_conditional_cohort,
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
            ("104", "110", "103.9", "109"),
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

            surge_probability=Decimal(probability),
            expected_return=Decimal("0.05"),
            lower_return_bound=Decimal("-0.02"),
            upper_return_bound=Decimal("0.10"),
            model_id="synthetic",
            model_version="1",
            calibrated=True,
        )
        observation = SurgeForecastObservation(features=features, forecast=forecast)
        point = (observation,)
        early_point = make_q_early_forecast(
            observation,
            tau_id="replay",
            tau=timedelta(minutes=5),
            feature_available_at=feature_candle.close_time,
            inference_started_at=feature_candle.close_time + timedelta(microseconds=100),
            inference_completed_at=feature_candle.close_time + timedelta(microseconds=400),
            forecast_available_at=feature_candle.close_time + timedelta(microseconds=800),
        )
        early_points = (early_point,)
    else:
        early_points = ()
    return SurgeSymbolSeries(
        instrument=selected,
        timeframe="5m",
        candles=tuple(rows),
        forecasts=point,
        unseen_instrument=unseen,
        early_forecasts=early_points,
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


def make_quote(
    instrument: Instrument,
    received_at: datetime,
    fill_at: datetime,
    *,
    bid: str = "100",
    ask: str = "100.1",
    bid_quantity: str = "1",
    ask_quantity: str = "1",
) -> SurgeExecutionQuoteEvent:
    return SurgeExecutionQuoteEvent(
        instrument=instrument,
        received_at=received_at,
        simulated_fill_at=fill_at,
        bid_price=Decimal(bid),
        ask_price=Decimal(ask),
        bid_quantity=Decimal(bid_quantity),
        ask_quantity=Decimal(ask_quantity),
    )


def make_cohort_row(
    row_id: str,
    instrument_key: str,
    feature_as_of: datetime,
) -> SurgeCohortRow:
    return SurgeCohortRow(
        row_id=row_id,
        instrument_key=instrument_key,
        symbol=instrument_key.rsplit("|", maxsplit=1)[-1],
        timeframe="5m",
        horizon="15m",
        feature_as_of=feature_as_of,
        outcome_start_at=feature_as_of + timedelta(minutes=5),
        outcome_end_at=feature_as_of + timedelta(minutes=20),
        base_low=Decimal("100"),
        base_low_time=feature_as_of - timedelta(hours=1),
        outcome_state="no_event",
        unseen_instrument=False,
    )


def make_long_flat_series(
    symbol: str,
    *,
    unseen: bool = False,
    candle_count: int = 130,
) -> SurgeSymbolSeries:
    instrument = make_instrument(symbol)
    candles = tuple(
        make_candle(instrument, index, "100", "100.4", "99.6", "100.2")
        for index in range(candle_count)
    )
    return SurgeSymbolSeries(
        instrument=instrument,
        timeframe="5m",
        candles=candles,
        forecasts=(),
        unseen_instrument=unseen,
    )


def test_four_state_probabilities_derive_coherent_early_and_any_surge_values() -> None:
    probabilities = FourStateSurgeProbabilities(
        early_target=Decimal("0.20"),
        late_target=Decimal("0.30"),
        stop_first=Decimal("0.10"),
        no_event=Decimal("0.40"),
    )

    assert probabilities.early_probability == Decimal("0.20")
    assert probabilities.any_surge_probability == Decimal("0.50")
    assert probabilities.early_probability <= probabilities.any_surge_probability


def test_four_state_probabilities_reject_incoherent_mass() -> None:
    with pytest.raises(ValueError, match="sum exactly to one"):
        FourStateSurgeProbabilities(
            early_target=Decimal("0.20"),
            late_target=Decimal("0.30"),
            stop_first=Decimal("0.10"),
            no_event=Decimal("0.39"),
        )


def test_conditional_cohort_uses_full_grid_and_keeps_all_four_outcomes() -> None:
    early = make_series("EARLY/USDT", surge=True, forecasts=False)
    late_source = make_series("LATE/USDT", surge=True, forecasts=False)
    late_candles = list(late_source.candles)
    late_candles[13] = make_candle(late_source.instrument, 13, "100.5", "101", "100", "100.8")
    late_candles[14] = make_candle(
        late_source.instrument, 14, "100.8", "101.2", "100.5", "100.9"
    )
    late_candles[15] = make_candle(
        late_source.instrument, 15, "100.9", "106", "100.5", "105"
    )
    late = replace(late_source, candles=tuple(late_candles))
    stopped = make_series("STOP/USDT", collision=True, forecasts=False)
    quiet = make_series("QUIET/USDT", surge=False, forecasts=False)

    cohort = build_surge_conditional_cohort(
        (early, late, stopped, quiet),
        horizons=(("15m", timedelta(minutes=15)),),
    )
    states = {row.symbol: row.outcome_state for row in cohort.rows}

    assert states == {
        "EARLY/USDT": "early_target",
        "LATE/USDT": "late_target",
        "STOP/USDT": "stop_first",
        "QUIET/USDT": "no_event",
    }
    assert all(not series.forecasts for series in (early, late, stopped, quiet))


def test_quiet_base_exact_width_and_close_boundaries_are_inclusive() -> None:
    instrument = make_instrument("BOUNDARY/USDT")
    base = [
        make_candle(instrument, index, "100.5", "101", "100", "100.5")
        for index in range(12)
    ]
    close_limit = Decimal("100") * (Decimal("1") + Decimal("0.05") / Decimal("3"))
    feature = replace(
        make_candle(instrument, 12, "100.5", "1000", "0.01", str(close_limit)),
        high=Decimal("1000"),
        low=Decimal("0.01"),
    )
    future = [
        make_candle(instrument, 13 + offset, "100.5", "101", "100", "100.5")
        for offset in range(3)
    ]
    series = SurgeSymbolSeries(
        instrument=instrument,
        timeframe="5m",
        candles=tuple((*base, feature, *future)),
        forecasts=(),
    )

    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )

    assert len(cohort.rows) == 1
    assert cohort.rows[0].base_low == Decimal("100")
    assert cohort.rows[0].outcome_state == "no_event"


def test_conditional_cohort_excludes_base_width_and_close_just_above_bounds() -> None:
    width_source = make_long_flat_series("WIDE/USDT", candle_count=16)
    width_rows = list(width_source.candles)
    width_rows[0] = replace(width_rows[0], high=Decimal("100.6001"))
    too_wide = replace(width_source, candles=tuple(width_rows))
    close_source = make_long_flat_series("LATEBASE/USDT", candle_count=16)
    close_rows = list(close_source.candles)
    base_low = min(candle.low for candle in close_rows[:12])
    close_limit = base_low * (Decimal("1") + Decimal("0.05") / Decimal("3"))
    close_rows[12] = replace(
        close_rows[12],
        close=close_limit + Decimal("0.0001"),
        high=close_limit + Decimal("0.0001"),
    )
    too_late = replace(close_source, candles=tuple(close_rows))

    wide_result = build_surge_conditional_cohort(
        (too_wide,), horizons=(("15m", timedelta(minutes=15)),)
    )
    late_result = build_surge_conditional_cohort(
        (too_late,), horizons=(("15m", timedelta(minutes=15)),)
    )

    assert wide_result.rows == ()
    assert wide_result.exclusions["quiet_base_range_exceeded"] >= 1
    assert late_result.rows == ()
    assert late_result.exclusions["late_entry_refused"] >= 1


def test_conditional_cohort_excludes_insufficient_gapped_unclosed_and_non_5m_rows() -> None:
    short = make_long_flat_series("SHORT/USDT", candle_count=11)
    gap_source = make_long_flat_series("GAPBASE/USDT", candle_count=16)
    gap_rows = list(gap_source.candles)
    for index in range(8, len(gap_rows)):
        gap_rows[index] = replace(
            gap_rows[index],
            open_time=gap_rows[index].open_time + timedelta(minutes=5),
            close_time=gap_rows[index].close_time + timedelta(minutes=5),
        )
    gapped = replace(gap_source, candles=tuple(gap_rows))
    unfinished_source = make_long_flat_series("UNFINISHED/USDT", candle_count=16)
    unfinished_rows = list(unfinished_source.candles)
    unfinished_rows[5] = replace(
        unfinished_rows[5],
        close_time=unfinished_rows[5].open_time + timedelta(minutes=4),
    )
    unfinished = replace(unfinished_source, candles=tuple(unfinished_rows))
    one_minute_source = make_long_flat_series("ONE-MINUTE/USDT", candle_count=16)
    non_5m = replace(
        one_minute_source,
        timeframe="1m",
        candles=tuple(replace(candle, timeframe="1m") for candle in one_minute_source.candles),
    )

    result = build_surge_conditional_cohort(
        (short, gapped, unfinished, non_5m),
        horizons=(("15m", timedelta(minutes=15)),),
    )

    assert result.rows == ()
    assert result.exclusions["insufficient_quiet_base_history"] > 0
    assert result.exclusions["missing_candle_interval"] > 0
    assert result.exclusions["invalid_candle_duration"] > 0
    assert result.exclusions["non_5m_feature_timeframe"] > 0


def test_conditional_cohort_incomplete_forward_history_is_not_no_event() -> None:
    complete = make_long_flat_series("SHORT-FUTURE/USDT", candle_count=16)
    incomplete = replace(complete, candles=complete.candles[:-1])
    result = build_surge_conditional_cohort(
        (incomplete,), horizons=(("15m", timedelta(minutes=15)),)
    )

    # Feature rows at positions 12, 13 and 14 each have a valid 12-bar base,
    # but fewer than three future 5m bars remain for the 15m outcome horizon.
    assert result.rows == ()
    assert result.exclusions["incomplete_forward_horizon"] == 3


def test_conditional_split_reuses_exact_row_ids_and_purges_overlapping_windows() -> None:
    seen = make_long_flat_series("SEEN/USDT")
    unseen = make_long_flat_series("UNSEEN/USDT", unseen=True)
    cohort = build_surge_conditional_cohort(
        (seen, unseen), horizons=(("15m", timedelta(minutes=15)),)
    )
    first = split_surge_conditional_cohort(cohort.rows)
    second = split_surge_conditional_cohort(cohort.rows)

    assert set(first.assignments) == {row.row_id for row in cohort.rows}
    assert dict(first.assignments) == dict(second.assignments)
    assert {
        "train", "calibration_fit", "validation_audit", "temporal_test", "unseen_instrument_test"
    }.issubset(set(first.assignments.values()))
    assert first.train_cutoffs_by_horizon["15m"] < first.calibration_cutoffs_by_horizon["15m"]
    assert first.calibration_cutoffs_by_horizon["15m"] < first.validation_cutoffs_by_horizon["15m"]

    retained: dict[tuple[str, str], list[SurgeCohortRow]] = {}
    by_id = {row.row_id: row for row in cohort.rows}
    for row_id, partition in first.assignments.items():
        if partition in {
            "outcome_crosses_partition_boundary", "overlapping_outcome_window",
            "insufficient_temporal_support",
        }:
            continue
        row = by_id[row_id]
        retained.setdefault((row.instrument_key, partition), []).append(row)
    for values in retained.values():
        ordered = sorted(values, key=lambda row: row.outcome_start_at)
        assert all(
            current.outcome_start_at > previous.outcome_end_at
            for previous, current in zip(ordered, ordered[1:], strict=False)
        )


def test_conditional_split_requires_twelve_distinct_feature_timestamps() -> None:
    rows = [
        make_cohort_row(
            f"{instrument_index}-{time_index}",
            f"binance|spot|spot|SYMBOL-{instrument_index}",
            BASE + timedelta(hours=time_index),
        )
        for time_index in range(11)
        for instrument_index in range(4)
    ]

    result = split_surge_conditional_cohort(rows)

    assert len(result.assignments) == 44
    assert set(result.assignments.values()) == {"insufficient_temporal_support"}
    assert result.exclusions["insufficient_temporal_support"] == 44
    assert dict(result.train_cutoffs_by_horizon) == {}


def test_conditional_split_uses_unique_times_and_freezes_approved_fractions() -> None:
    feature_times = [BASE + timedelta(hours=index) for index in range(20)]
    rows = [
        make_cohort_row(f"base-{index}", f"binance|spot|spot|BASE-{index}", feature_time)
        for index, feature_time in enumerate(feature_times)
    ]
    rows.extend(
        make_cohort_row(
            f"extra-{instrument_index}-{time_index}",
            f"binance|spot|spot|EXTRA-{instrument_index}-{time_index}",
            feature_times[time_index],
        )
        for time_index in range(10)
        for instrument_index in range(6)
    )

    result = split_surge_conditional_cohort(rows)

    assert result.train_cutoffs_by_horizon["15m"] == feature_times[14]
    assert result.calibration_cutoffs_by_horizon["15m"] == feature_times[15]
    assert result.validation_cutoffs_by_horizon["15m"] == feature_times[17]
    with pytest.raises(ValueError, match="frozen at 70/15/15"):
        split_surge_conditional_cohort(rows, train_fraction=Decimal("0.60"))


def test_market_order_uses_fresh_post_submission_ask_and_applies_one_cost_layer() -> None:
    instrument = make_instrument("ASK/USDT")
    submitted = BASE + timedelta(hours=1)
    quote = make_quote(instrument, submitted, submitted, ask="100.1", bid="100", ask_quantity="1")

    result = simulate_surge_market_order(
        instrument, "BUY", Decimal("0.5"), submitted, (quote,),
        maximum_entry_unit_cost=Decimal("101"),
    )

    assert result.status == "filled"
    assert result.filled_quantity == Decimal("0.5")
    assert result.fills[0].price == Decimal("100.2")
    assert result.fills[0].unit_value == Decimal("100.3002")
    assert result.first_executable_quote_received_at == submitted
    assert result.fills[0].quote_received_at == result.fills[0].fill_at


def test_partial_buy_then_cap_breach_preserves_prior_fill_and_remainder() -> None:
    instrument = make_instrument("PARTIAL/USDT")
    submitted = BASE + timedelta(hours=1)
    quotes = (
        make_quote(instrument, submitted, submitted, bid="99.9", ask="100", ask_quantity="0.4"),
        make_quote(
            instrument, submitted + timedelta(seconds=1), submitted + timedelta(seconds=1),
            bid="100.8", ask="100.9", ask_quantity="0.6",
        ),
    )
    result = simulate_surge_market_order(
        instrument, "BUY", Decimal("1"), submitted, quotes,
        maximum_entry_unit_cost=Decimal("101"),
    )

    assert result.status == "partial"
    assert result.filled_quantity == Decimal("0.4")
    assert result.unfilled_quantity == Decimal("0.6")
    assert result.rejection_reason == "maximum_entry_unit_cost_exceeded"
    assert len(result.fills) == 1
    assert result.fills[0].unit_value == Decimal("100.2001")


def test_market_order_rejects_quote_snapshot_reuse() -> None:
    instrument = make_instrument("SNAPSHOT/USDT")
    submitted = BASE + timedelta(hours=1)
    received_at = submitted + timedelta(milliseconds=100)
    quotes = (
        make_quote(
            instrument, received_at, received_at,
            ask_quantity="0.5",
        ),
        make_quote(
            instrument, received_at, received_at + timedelta(seconds=1),
            ask_quantity="0.5",
        ),
    )

    one_observation = simulate_surge_market_order(
        instrument, "BUY", Decimal("1"), submitted, (quotes[0],),
        maximum_entry_unit_cost=Decimal("200"),
    )
    assert one_observation.status == "partial"
    assert one_observation.filled_quantity == Decimal("0.5")
    assert one_observation.unfilled_quantity == Decimal("0.5")

    with pytest.raises(
        ValueError,
        match="Duplicate quote-observation receive timestamps",
    ):
        simulate_surge_market_order(
            instrument, "BUY", Decimal("1"), submitted, quotes,
            maximum_entry_unit_cost=Decimal("200"),
        )


def test_sell_consumes_bid_rounds_down_and_charges_one_fee() -> None:
    instrument = make_instrument("BID/USDT")
    submitted = BASE + timedelta(hours=1)
    quote = make_quote(instrument, submitted, submitted, bid="101", ask="101.1")
    result = simulate_surge_market_order(
        instrument, "SELL", Decimal("1"), submitted, (quote,)
    )

    assert result.status == "filled"
    assert result.fills[0].price == Decimal("100.9")
    assert result.fills[0].unit_value == Decimal("100.7991")
    assert result.fills[0].fee_paid == Decimal("0.1009")


def test_market_order_rejects_future_stale_pre_submission_and_mismatched_quotes() -> None:
    instrument = make_instrument("TIME/USDT")
    other = make_instrument("OTHER/USDT")
    submitted = BASE + timedelta(hours=1)
    invalid_quotes = (
        (make_quote(instrument, submitted - timedelta(seconds=1), submitted),
         "quote_before_order_submission"),
        (make_quote(instrument, submitted + timedelta(seconds=2), submitted + timedelta(seconds=1)),
         "quote_received_after_simulated_fill"),
        (make_quote(instrument, submitted, submitted + timedelta(seconds=3)),
         "stale_execution_quote"),
        (make_quote(other, submitted, submitted), "quote_instrument_mismatch"),
        (make_quote(instrument, submitted, submitted, bid="100.2", ask="100.1"),
         "invalid_or_crossed_bid_ask"),
    )

    for quote, reason in invalid_quotes:
        result = simulate_surge_market_order(
            instrument, "BUY", Decimal("0.1"), submitted, (quote,),
            maximum_entry_unit_cost=Decimal("200"),
        )
        assert result.status in ("unfilled", "rejected")
        assert result.filled_quantity == Decimal("0")
        assert result.average_unit_value is None
        assert result.rejection_reason == reason


def test_execution_path_separates_feature_signal_submission_quote_fill_and_exit_times() -> None:
    series = make_series("PATH/USDT", surge=True)
    point = series.early_forecasts[0]
    first_future_open = series.candles[13].open_time
    horizon_end = series.candles[-1].close_time
    entry_quote = make_quote(
        series.instrument, first_future_open, first_future_open, bid="100.4", ask="100.5"
    )
    exit_quote = make_quote(
        series.instrument, horizon_end, horizon_end, bid="110", ask="110.1"
    )

    replay, exclusion = simulate_surge_execution_path(
        series, point, Decimal("0.5"), (entry_quote,), (exit_quote,)
    )

    assert exclusion is None
    assert replay is not None
    assert replay.feature_as_of == point.features.as_of
    assert replay.forecast_available_at == point.forecast_available_at
    assert replay.entry_order_submitted_at == first_future_open
    assert replay.entry_order.fills[0].quote_received_at == first_future_open
    assert replay.entry_order.fills[0].fill_at == first_future_open
    assert replay.exit_trigger_at is not None
    assert replay.exit_order is not None
    assert replay.exit_order.fills[0].quote_received_at >= replay.exit_trigger_at
    assert replay.exit_order.fills[0].fill_at >= replay.exit_order.fills[0].quote_received_at
    assert replay.costs_complete
    assert replay.net_return is not None


def test_execution_replay_waits_for_actual_forecast_availability() -> None:
    series = make_series("DELAYED-AVAILABLE/USDT", surge=True)
    source = series.early_forecasts[0]
    delayed_available = source.features.as_of + timedelta(seconds=10)
    delayed = replace(
        source,
        feature_available_at=source.features.as_of + timedelta(seconds=2),
        inference_started_at=source.features.as_of + timedelta(seconds=4),
        inference_completed_at=source.features.as_of + timedelta(seconds=7),
        forecast_available_at=delayed_available,
    )
    series = replace(series, early_forecasts=(delayed,))
    entry_quote = make_quote(
        series.instrument,
        delayed_available,
        delayed_available,
        bid="100.4",
        ask="100.5",
    )

    replay, exclusion = simulate_surge_execution_path(
        series, delayed, Decimal("0.5"), (entry_quote,), ()
    )

    assert exclusion is None
    assert replay is not None
    assert replay.forecast_available_at == delayed_available
    assert replay.entry_order_submitted_at == delayed_available
    assert replay.entry_order.fills[0].quote_received_at == delayed_available


def test_execution_path_with_missing_entry_or_exit_quote_never_reports_free_return() -> None:
    series = make_series("NOQUOTE/USDT", surge=True)
    point = series.early_forecasts[0]
    first_future_open = series.candles[13].open_time
    entry_quote = make_quote(
        series.instrument, first_future_open, first_future_open, bid="100", ask="100.1"
    )
    no_entry, no_entry_exclusion = simulate_surge_execution_path(
        series, point, Decimal("0.5"), (), ()
    )
    no_exit, no_exit_exclusion = simulate_surge_execution_path(
        series, point, Decimal("0.5"), (entry_quote,), ()
    )

    assert no_entry_exclusion is None
    assert no_entry is not None
    assert no_entry.entry_order.status == "unfilled"
    assert no_entry.net_return is None
    assert not no_entry.costs_complete
    assert no_exit_exclusion is None
    assert no_exit is not None
    assert no_exit.entry_order.status == "filled"
    assert no_exit.exit_order is not None
    assert no_exit.exit_order.status == "unfilled"
    assert no_exit.net_return is None
    assert not no_exit.costs_complete


def test_first_target_candle_close_upper_bound_uses_inclusive_one_third_boundary() -> None:
    instrument = make_instrument("TIMING/USDT")
    early = make_candle(instrument, 0, "100", "106", "100", "105")
    exact = replace(early, close_time=BASE + timedelta(minutes=5))
    after = replace(early, close_time=BASE + timedelta(minutes=5, milliseconds=1))
    config = SurgeEvaluationConfig()
    horizon = timedelta(minutes=15)

    assert _conditional_outcome_state((early,), Decimal("100"), horizon, config) == "early_target"
    assert _conditional_outcome_state((exact,), Decimal("100"), horizon, config) == "early_target"
    assert _conditional_outcome_state((after,), Decimal("100"), horizon, config) == "late_target"


def test_first_candle_stop_target_collision_is_classified_stop_first() -> None:
    instrument = make_instrument("COLLISION-STATE/USDT")
    collision = make_candle(instrument, 0, "100", "106", "94", "105")
    state = _conditional_outcome_state(
        (collision,), Decimal("100"), timedelta(minutes=15), SurgeEvaluationConfig()
    )
    assert state == "stop_first"


def test_buy_cap_breach_on_first_slice_rejects_without_any_fill() -> None:
    instrument = make_instrument("CAP/USDT")
    submitted = BASE + timedelta(hours=1)
    quote = make_quote(
        instrument, submitted, submitted, bid="100.9", ask="101.1", ask_quantity="1"
    )
    result = simulate_surge_market_order(
        instrument, "BUY", Decimal("1"), submitted, (quote,),
        maximum_entry_unit_cost=Decimal("101"),
    )

    assert result.status == "rejected"
    assert result.rejection_reason == "maximum_entry_unit_cost_exceeded"
    assert result.filled_quantity == Decimal("0")
    assert result.unfilled_quantity == Decimal("1")
    assert result.fills == ()
    assert result.average_unit_value is None


def test_order_quantity_is_rounded_down_to_lot_step_before_fill() -> None:
    instrument = make_instrument("LOT/USDT")
    submitted = BASE + timedelta(hours=1)
    quote = make_quote(instrument, submitted, submitted, ask_quantity="1")
    result = simulate_surge_market_order(
        instrument, "BUY", Decimal("0.555"), submitted, (quote,),
        maximum_entry_unit_cost=Decimal("101"),
    )

    assert result.requested_quantity == Decimal("0.555")
    assert result.rounded_quantity == Decimal("0.55")
    assert result.filled_quantity == Decimal("0.55")
    assert result.status == "filled"
    assert result.unfilled_quantity == Decimal("0")


def test_market_order_cancels_partial_remainder_after_two_second_lifetime() -> None:
    instrument = make_instrument("ORDER-EXPIRY/USDT")
    submitted = BASE + timedelta(hours=1)
    first_quote = make_quote(
        instrument,
        submitted + timedelta(milliseconds=500),
        submitted + timedelta(seconds=1),
        ask_quantity="0.4",
    )
    expired_quote = make_quote(
        instrument,
        submitted + timedelta(seconds=3),
        submitted + timedelta(seconds=3),
        ask_quantity="1",
    )

    result = simulate_surge_market_order(
        instrument,
        "BUY",
        Decimal("1"),
        submitted,
        (first_quote, expired_quote),
        maximum_entry_unit_cost=Decimal("200"),
    )

    assert result.order_expires_at == submitted + timedelta(seconds=2)
    assert result.status == "partial"
    assert result.rejection_reason == "market_order_expired"
    assert result.filled_quantity == Decimal("0.4")
    assert result.unfilled_quantity == Decimal("0.6")
    assert len(result.fills) == 1
    assert result.fills[0].fill_at == submitted + timedelta(seconds=1)


def test_nonpositive_or_missing_execution_costs_never_become_a_fill() -> None:
    instrument = make_instrument("NO-ASK-SIZE/USDT")
    submitted = BASE + timedelta(hours=1)
    quote = make_quote(instrument, submitted, submitted, ask_quantity="0")
    result = simulate_surge_market_order(
        instrument, "BUY", Decimal("0.1"), submitted, (quote,),
        maximum_entry_unit_cost=Decimal("200"),
    )

    assert result.status == "unfilled"
    assert result.filled_quantity == Decimal("0")
    assert result.rejection_reason == "no_executable_displayed_quantity"
    assert result.average_unit_value is None


def test_market_order_accepts_a_fill_at_the_inclusive_expiry_boundary() -> None:
    instrument = make_instrument("ORDER-EXPIRY-BOUNDARY/USDT")
    submitted = BASE + timedelta(hours=1)
    quote = make_quote(
        instrument,
        submitted + timedelta(seconds=2),
        submitted + timedelta(seconds=2),
        ask_quantity="1",
    )

    result = simulate_surge_market_order(
        instrument,
        "BUY",
        Decimal("1"),
        submitted,
        (quote,),
        maximum_entry_unit_cost=Decimal("200"),
    )

    assert result.order_expires_at == submitted + timedelta(seconds=2)
    assert result.status == "filled"
    assert result.filled_quantity == Decimal("1")
    assert result.unfilled_quantity == Decimal("0")


def test_conditional_replay_rejects_non_frozen_market_order_lifetime() -> None:
    series = make_series("ORDER-LIFETIME-FROZEN/USDT")
    point = series.early_forecasts[0]
    config = SurgeEvaluationConfig(market_order_max_lifetime=timedelta(seconds=3))

    with pytest.raises(ValueError, match="frozen #342 assumptions"):
        simulate_surge_execution_path(
            series, point, Decimal("0.5"), (), (), config=config
        )

def test_execution_path_does_not_fill_from_a_quote_after_horizon_end() -> None:
    series = make_series("AFTER-HORIZON/USDT", surge=True)
    point = series.early_forecasts[0]
    next_open = series.candles[13].open_time
    after_horizon = series.candles[-1].close_time + timedelta(seconds=1)
    future_quote = make_quote(
        series.instrument,
        after_horizon,
        after_horizon,
        bid="100",
        ask="100.1",
    )

    replay, exclusion = simulate_surge_execution_path(
        series, point, Decimal("0.5"), (future_quote,), ()
    )

    assert exclusion is None
    assert replay is not None
    assert replay.entry_order.order_submitted_at == next_open
    assert replay.entry_order.status == "unfilled"
    assert replay.entry_order.fills == ()
    assert replay.net_return is None



def make_event_forecast(
    instrument: Instrument,
    candle: Candle,
    *,
    probability: Decimal,
    generated_at: datetime | None = None,
    horizon: PredictionHorizon = HORIZON_15M,
) -> SurgeForecastObservation:
    as_of = candle.close_time
    features = PredictionFeatures(
        instrument=instrument,
        timeframe="5m",
        as_of=as_of,
        latest_close=candle.close,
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
        horizon=horizon,
        generated_at=generated_at or as_of + timedelta(seconds=1),
        training_data_cutoff=as_of - timedelta(days=1),
        surge_probability=probability,
        expected_return=Decimal("0.05"),
        lower_return_bound=Decimal("-0.02"),
        upper_return_bound=Decimal("0.10"),
        model_id="synthetic-event-test",
        model_version="1",
        calibrated=True,
    )
    return SurgeForecastObservation(features=features, forecast=forecast)


def make_q_early_forecast(
    observation: SurgeForecastObservation,
    *,
    tau_id: str,
    tau: timedelta,
    feature_available_at: datetime | None = None,
    inference_started_at: datetime | None = None,
    inference_completed_at: datetime | None = None,
    forecast_available_at: datetime | None = None,
    four_state_probabilities: FourStateSurgeProbabilities | None = None,
) -> QTEarlyForecastObservation:
    features = observation.features
    forecast = observation.forecast
    feature_time = features.as_of.astimezone(UTC)
    generated_at = forecast.generated_at.astimezone(UTC)
    feature_ready = feature_available_at or max(
        feature_time + timedelta(microseconds=100),
        generated_at,
    )
    inference_start = inference_started_at or feature_ready + timedelta(microseconds=100)
    inference_complete = inference_completed_at or inference_start + timedelta(microseconds=100)
    available = forecast_available_at or max(
        inference_complete + timedelta(microseconds=100),
        generated_at,
    )
    early_probability = forecast.surge_probability / Decimal("2")
    late_probability = forecast.surge_probability - early_probability
    instrument = features.instrument
    instrument_key = "|".join(
        (
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol,
        )
    )
    feature_row_id = "|".join(
        (instrument_key, features.timeframe, forecast.horizon.name, feature_time.isoformat())
    )
    return QTEarlyForecastObservation(
        observation=observation,
        feature_row_id=feature_row_id,
        feature_available_at=feature_ready,
        inference_started_at=inference_start,
        inference_completed_at=inference_complete,
        forecast_available_at=available,
        first_future_candle_open_at=feature_time + timedelta(milliseconds=1),
        horizon_name=forecast.horizon.name,
        horizon_duration=forecast.horizon.duration,
        tau_id=tau_id,
        tau=tau,
        probabilities=four_state_probabilities or FourStateSurgeProbabilities(
            early_target=early_probability,
            late_target=late_probability,
            stop_first=Decimal("0"),
            no_event=Decimal("1") - forecast.surge_probability,
        ),
    )


def make_q_event_series(
    *,
    target: bool,
    target_index: int = 14,
    symbol: str = "QEVENT/USDT",
    unseen: bool = False,
    probability_by_index: Mapping[int, Decimal] | None = None,
    four_state_by_index: Mapping[int, FourStateSurgeProbabilities] | None = None,
    increments: bool = True,
    generated_at_by_index: Mapping[int, datetime] | None = None,
    feature_available_at_by_index: Mapping[int, datetime] | None = None,
    inference_started_at_by_index: Mapping[int, datetime] | None = None,
    inference_completed_at_by_index: Mapping[int, datetime] | None = None,
    forecast_available_at_by_index: Mapping[int, datetime] | None = None,
    forecast_indices: tuple[int, ...] = (12, 13),
) -> SurgeSymbolSeries:
    instrument = make_instrument(symbol, increments=increments)
    probabilities = probability_by_index or {}
    probability_vectors = four_state_by_index or {}
    candles = [
        make_candle(instrument, index, "100", "100.4", "99.6", "100.2")
        for index in range(20)
    ]
    candles[target_index] = make_candle(
        instrument,
        target_index,
        "100.5",
        "106" if target else "101.7",
        "100",
        "105" if target else "101.7",
    )
    generated = generated_at_by_index or {}
    feature_ready = feature_available_at_by_index or {}
    inference_started = inference_started_at_by_index or {}
    inference_completed = inference_completed_at_by_index or {}
    available = forecast_available_at_by_index or {}
    horizons = (
        PredictionHorizon("15m", timedelta(minutes=15)),
        PredictionHorizon("30m", timedelta(minutes=30)),
    )
    forecasts_list: list[SurgeForecastObservation] = []
    early_forecasts: list[QTEarlyForecastObservation] = []
    tau_by_horizon = {
        "15m": (
            ("five", timedelta(minutes=5)),
            ("ten", timedelta(minutes=10)),
            ("inclusive", timedelta(minutes=5) - timedelta(milliseconds=1)),
            ("outside", timedelta(minutes=5) - timedelta(milliseconds=2)),
        ),
        "30m": (("five", timedelta(minutes=5)),),
    }
    for index in forecast_indices:
        for horizon in horizons:
            observation = make_event_forecast(
                instrument,
                candles[index],
                probability=probabilities.get(index, Decimal("0.90")),
                generated_at=generated.get(index),
                horizon=horizon,
            )
            forecasts_list.append(observation)
            for tau_id, tau in tau_by_horizon[horizon.name]:
                early_forecasts.append(
                    make_q_early_forecast(
                        observation,
                        tau_id=tau_id,
                        tau=tau,
                        feature_available_at=feature_ready.get(index),
                        inference_started_at=inference_started.get(index),
                        inference_completed_at=inference_completed.get(index),
                        forecast_available_at=available.get(index),
                        four_state_probabilities=probability_vectors.get(index),
                    )
                )
    return SurgeSymbolSeries(
        instrument=instrument,
        timeframe="5m",
        candles=tuple(candles),
        forecasts=tuple(forecasts_list),
        unseen_instrument=unseen,
        early_forecasts=tuple(early_forecasts),
    )


def make_complete_scan_event_series(
    *,
    missing_candle_index: int | None = None,
    missing_forecast_index: int | None = None,
) -> SurgeSymbolSeries:
    instrument = make_instrument("FULLSCAN/USDT")
    candles_by_index = {
        index: make_candle(instrument, index, "100", "100.4", "99.6", "100.2")
        for index in range(291)
        if index != missing_candle_index
    }
    candles_by_index[14] = make_candle(
        instrument, 14, "100.5", "101.7", "100", "101.7"
    )
    candles = [candles_by_index[index] for index in sorted(candles_by_index)]
    forecasts = tuple(
        make_event_forecast(
            instrument,
            candles_by_index[index],
            probability=Decimal("0.90") if index in {12, 13} else Decimal("0.10"),
        )
        for index in range(288)
        if index in candles_by_index and index != missing_forecast_index
    )
    early_forecasts = tuple(
        make_q_early_forecast(
            observation,
            tau_id="five",
            tau=timedelta(minutes=5),
        )
        for observation in forecasts
    )
    return SurgeSymbolSeries(
        instrument=instrument,
        timeframe="5m",
        candles=tuple(candles),
        forecasts=forecasts,
        early_forecasts=early_forecasts,
    )



def test_interval_censored_event_evaluator_has_independent_schema_version() -> None:
    assert QT_EVENT_EVALUATION_SCHEMA_ID == "q_t_event_evaluation_schema_v2"
    assert QT_EVENT_EVALUATION_SCHEMA_VERSION == 2

def test_q_episode_identity_is_horizon_independent_and_window_ids_are_separate() -> None:
    series = make_q_event_series(target=True)
    horizons = (
        ("15m", timedelta(minutes=15)),
        ("30m", timedelta(minutes=30)),
    )
    cohort = build_surge_conditional_cohort((series,), horizons=horizons)

    assert len(cohort.episodes) == 1
    episode = cohort.episodes[0]
    assert len(episode.feature_times) == 2
    assert len(episode.q_episode_id) == 64
    assert {
        row.q_episode_id for row in cohort.rows
    } == {episode.q_episode_id}
    assert {row.horizon for row in cohort.rows} == {"15m", "30m"}

    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={
            "15m": (("five", timedelta(minutes=5)), ("ten", timedelta(minutes=10))),
            "30m": (("five", timedelta(minutes=5)),),
        },
    )
    results = {
        (row.horizon, row.tau_id): row for row in report.episodes
    }
    assert results[("15m", "five")].q_episode_id == results[("30m", "five")].q_episode_id
    assert (
        results[("15m", "five")].event_evaluation_id
        != results[("30m", "five")].event_evaluation_id
    )
    assert (
        results[("15m", "five")].event_evaluation_id
        != results[("15m", "ten")].event_evaluation_id
    )


def _event_instrument_key(series: SurgeSymbolSeries) -> str:
    instrument = series.instrument
    return "|".join(
        (
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol,
        )
    )


def _event_execution_quote_maps(
    series: SurgeSymbolSeries,
    point: QTEarlyForecastObservation,
    *,
    entry_ask: str = "100.1",
    entry_ask_quantity: str = "1",
    exit_bid: str = "100",
    exit_bid_quantity: str = "1",
) -> tuple[
    dict[str, tuple[SurgeExecutionQuoteEvent, ...]],
    dict[str, tuple[SurgeExecutionQuoteEvent, ...]],
]:
    key = _event_instrument_key(series)
    entry_at = point.forecast_available_at
    exit_at = series.candles[15].open_time
    entry = make_quote(
        series.instrument,
        entry_at,
        entry_at,
        bid=str(Decimal(entry_ask) - Decimal("0.1")),
        ask=entry_ask,
        ask_quantity=entry_ask_quantity,
    )
    exit_quote = make_quote(
        series.instrument,
        exit_at,
        exit_at,
        bid=exit_bid,
        ask=str(Decimal(exit_bid) + Decimal("0.1")),
        bid_quantity=exit_bid_quantity,
    )
    return {key: (entry,)}, {key: (exit_quote,)}


def test_event_execution_keeps_each_horizon_and_tau_variant_separate() -> None:
    series = make_q_event_series(target=True)
    cohort = build_surge_conditional_cohort(
        (
            series,
        ),
        horizons=(
            ("15m", timedelta(minutes=15)),
            ("30m", timedelta(minutes=30)),
        ),
    )
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        {},
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={
            "15m": (("five", timedelta(minutes=5)), ("ten", timedelta(minutes=10))),
            "30m": (("five", timedelta(minutes=5)),),
        },
    )

    by_variant = {
        (event.horizon, event.tau_id): event for event in report.events
    }
    assert set(by_variant) == {
        ("15m", "five"),
        ("15m", "ten"),
        ("30m", "five"),
    }
    assert len({event.q_episode_id for event in report.events}) == 1
    assert len({event.event_evaluation_id for event in report.events}) == 3
    assert len({event.execution_replay_id for event in report.events}) == 3
    for key in ("15m|five", "15m|ten", "30m|five"):
        assert report.by_horizon_window[key].q_episode_count == 1
        assert report.by_horizon_window[key].replay_attempt_count == 1


def test_event_execution_never_falls_back_to_legacy_generated_at() -> None:
    series = replace(make_q_event_series(target=True), early_forecasts=())
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        {},
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    assert len(report.events) == 1
    event = report.events[0]
    assert event.first_warning_available_at is None
    assert event.first_alert_available_at is None
    assert event.selected_source_row_id is None
    assert event.execution_replay_id is None
    assert event.replay is None
    assert report.by_horizon_window["15m|ten"].alerted_episode_count == 0
    assert report.by_horizon_window["15m|ten"].replay_attempt_count == 0
    assert report.exclusions["forecast_availability_missing"] > 0


def test_event_execution_joins_one_earliest_alert_and_hand_checks_cost_metrics() -> None:
    series = make_q_event_series(target=True)
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    point = next(
        point for point in series.early_forecasts
        if point.features.as_of == series.candles[12].close_time and point.tau_id == "ten"
    )
    entry_quotes, exit_quotes = _event_execution_quote_maps(series, point)
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        entry_quotes,
        exit_quotes,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    assert len(report.events) == 1
    event = report.events[0]
    metrics = report.by_horizon_window["15m|ten"]
    assert len(event.source_row_ids) == 2
    assert event.q_episode_id == cohort.episodes[0].q_episode_id
    assert event.selected_source_row_id == cohort.rows[0].row_id
    assert event.selected_feature_row_id == point.feature_row_id
    assert event.selected_feature_as_of == point.features.as_of
    assert event.first_warning_available_at == point.forecast_available_at
    assert event.first_alert_available_at == point.forecast_available_at
    assert event.execution_signal_available_at == point.forecast_available_at
    assert event.selected_alert_kind == "early_warning"
    assert event.target_time_lower_bound == series.candles[14].open_time
    assert event.target_time_upper_bound == series.candles[14].close_time
    assert event.warning_timing_certainty == "EARLY"
    assert event.entry_timing_certainty == "EARLY"
    assert event.actionable_entry is True
    assert event.actionable_entry_low_quality is not None
    assert event.actionable_entry_low_quality < Decimal("1") / Decimal("3")
    assert event.warning_lead_seconds is not None
    lead_delta = event.target_time_lower_bound - point.forecast_available_at
    expected_lead = (
        Decimal(lead_delta.days * 86400 + lead_delta.seconds)
        + Decimal(lead_delta.microseconds) / Decimal("1000000")
    )
    assert event.warning_lead_seconds == expected_lead
    assert event.execution_replay_id is not None
    assert event.execution_replay_id == (
        f"{event.event_evaluation_id}|{event.selected_source_row_id}"
    )
    assert event.replay is not None
    replay = event.replay
    assert replay.entry_order_submitted_at == point.forecast_available_at
    assert replay.exit_order is not None
    assert event.entry_order_status == "filled"
    assert event.exit_order_status == "filled"
    assert event.cost_complete is True
    assert event.event_high is not None
    assert event.event_high == Decimal("106")
    assert event.base_low == Decimal("99.6")
    assert event.entry_low_quality is not None
    assert event.capture_ratio is not None
    assert event.exit_giveback is not None
    assert event.maximum_adverse_excursion is not None
    assert event.entry_cost_fraction_of_move is not None
    assert event.net_return is not None
    assert event.net_return == replay.net_return

    entry_value = replay.entry_order.average_unit_value
    exit_value = replay.exit_order.average_unit_value
    assert entry_value is not None
    assert exit_value is not None
    assert event.entry_low_quality == (
        entry_value - event.base_low
    ) / (event.event_high - event.base_low)
    assert event.capture_ratio == (
        exit_value - entry_value
    ) / (event.event_high - entry_value)
    assert event.exit_giveback == (
        event.event_high - exit_value
    ) / (event.event_high - event.base_low)
    assert event.maximum_adverse_excursion == max(
        Decimal("0"),
        (entry_value - min(candle.low for candle in series.candles[13:16])) / entry_value,
    )
    raw_entry = series.candles[13].open
    assert event.entry_cost_fraction_of_move == (
        entry_value - raw_entry
    ) / (event.event_high - event.base_low)
    assert event.net_return == (exit_value / entry_value) - Decimal("1")

    assert metrics.q_episode_count == 1
    assert metrics.alerted_episode_count == 1
    assert metrics.eligible_early_event_count == 1
    assert metrics.detected_early_event_count == 1
    assert metrics.event_recall == Decimal("1")
    assert metrics.actionable_entry_count == 1
    assert metrics.actionable_entry_recall == Decimal("1")
    assert metrics.actionable_entry_low_quality_values == (event.actionable_entry_low_quality,)
    assert metrics.warning_timing_early_count == 1
    assert metrics.warning_timing_ambiguous_count == 0
    assert metrics.warning_timing_late_count == 0
    assert metrics.replay_attempt_count == 1
    assert metrics.cost_complete_fill_count == 1
    assert metrics.cost_complete_fill_coverage == Decimal("1")
    assert metrics.entry_order_status_counts == {"filled": 1}
    assert metrics.exit_order_status_counts == {"filled": 1}
    assert metrics.exit_trigger_reason_counts == {"trailing_stop_gap": 1}
    assert metrics.entry_low_quality_values == (event.entry_low_quality,)
    assert metrics.after_cost_net_return_values == (event.net_return,)
    assert metrics.naive_breakout_episode_count == 0
    assert report.by_horizon_window_and_instrument_cohort["15m|ten|fitted"].q_episode_count == 1
    assert report.by_horizon_window_and_instrument_cohort["15m|ten|unseen"].q_episode_count == 0




@pytest.mark.parametrize(
    ("availability_position", "expected_certainty", "expected_warning"),
    [
        ("before_open", "EARLY", True),
        ("at_open", "AMBIGUOUS", False),
        ("inside", "AMBIGUOUS", False),
        ("at_close", "LATE", False),
        ("after_close", "LATE", False),
    ],
)
def test_target_touch_interval_sets_strict_warning_timing_certainty(
    availability_position: str,
    expected_certainty: str,
    expected_warning: bool,
) -> None:
    initial = make_q_event_series(target=True)
    target_open = initial.candles[14].open_time
    target_close = initial.candles[14].close_time
    availability = {
        "before_open": target_open - timedelta(milliseconds=1),
        "at_open": target_open,
        "inside": target_open + timedelta(minutes=2),
        "at_close": target_close,
        "after_close": target_close + timedelta(milliseconds=1),
    }[availability_position]
    series = make_q_event_series(
        target=True,
        forecast_indices=(12,),
        forecast_available_at_by_index={12: availability},
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )
    event = report.episodes[0]
    assert event.target_time_lower_bound == target_open
    assert event.target_time_upper_bound == target_close
    assert event.warning_timing_certainty == expected_certainty
    assert (event.first_warning_available_at is not None) is expected_warning
    assert event.warning_lead_seconds == (
        Decimal("0.001") if availability_position == "before_open" else None
    )


def test_target_open_already_through_barrier_is_an_exact_touch_not_a_five_minute_interval() -> None:
    series = make_q_event_series(target=True)
    candles = list(series.candles)
    candles[14] = replace(candles[14], open=Decimal("106"))
    series = replace(series, candles=tuple(candles))
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )
    event = report.episodes[0]
    assert event.target_time_lower_bound == series.candles[14].open_time
    assert event.target_time_upper_bound == series.candles[14].open_time
    assert event.target_touch_interval_width_seconds == Decimal("0")


def test_same_candle_target_stop_collision_remains_stop_first() -> None:
    series = make_q_event_series(target=True)
    candles = list(series.candles)
    candles[14] = replace(candles[14], low=Decimal("90"))
    series = replace(series, candles=tuple(candles))
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    target_row = next(
        row for row in cohort.rows
        if row.feature_as_of == series.candles[12].close_time
    )
    assert target_row.outcome_state == "stop_first"
    assert target_row.target_touch_lower_bound_at is None
    assert target_row.target_touch_upper_bound_at is None



def test_event_execution_preserves_ambiguous_warning_and_entry_timing() -> None:
    initial = make_q_event_series(target=True)
    available_at = initial.candles[14].open_time + timedelta(minutes=2)
    series = make_q_event_series(
        target=True,
        forecast_indices=(12,),
        forecast_available_at_by_index={12: available_at},
    )
    point = series.early_forecasts[0]
    entry_quotes, exit_quotes = _event_execution_quote_maps(series, point)
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        entry_quotes,
        exit_quotes,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    event = report.events[0]
    metrics = report.by_horizon_window["15m|ten"]
    assert event.is_early_event is True
    assert event.first_warning_available_at is None
    assert event.first_alert_available_at == available_at
    assert event.selected_alert_kind == "ambiguous_timing"
    assert event.warning_timing_certainty == "AMBIGUOUS"
    assert event.entry_timing_certainty == "AMBIGUOUS"
    assert event.actionable_entry is False
    assert event.entry_low_quality is None
    assert metrics.eligible_early_event_count == 1
    assert metrics.detected_early_event_count == 0
    assert metrics.actionable_entry_count == 0
    assert metrics.warning_timing_ambiguous_count == 1

def test_event_execution_compares_one_naive_breakout_per_episode_without_replaying_it() -> None:
    series = make_q_event_series(target=True)
    candles = list(series.candles)
    feature = candles[12]
    candles[12] = replace(
        feature,
        high=Decimal("101.1"),
        close=Decimal("101"),
    )
    adjusted_forecasts = tuple(
        replace(
            point,
            features=replace(point.features, latest_close=Decimal("101")),
        )
        if point.features.as_of == feature.close_time else point
        for point in series.forecasts
    )
    adjusted_early = tuple(
        replace(
            point,
            observation=replace(
                point.observation,
                features=replace(point.features, latest_close=Decimal("101")),
            ),
        )
        if point.features.as_of == feature.close_time else point
        for point in series.early_forecasts
    )
    series = replace(
        series,
        candles=tuple(candles),
        forecasts=adjusted_forecasts,
        early_forecasts=adjusted_early,
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        {},
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    event = report.events[0]
    metrics = report.by_horizon_window["15m|ten"]
    assert event.naive_breakout_source_row_id is not None
    assert event.naive_breakout_feature_as_of == feature.close_time
    assert event.naive_breakout_is_early is True
    assert metrics.naive_breakout_episode_count == 1
    assert metrics.naive_breakout_detected_early_event_count == 1
    assert metrics.naive_breakout_event_recall == Decimal("1")
    assert metrics.replay_attempt_count == 1
    assert event.execution_replay_id is not None


def test_event_execution_selects_earliest_availability_not_earliest_feature_row() -> None:
    initial = make_q_event_series(target=True, target_index=15)
    first_time = initial.candles[12].close_time
    later_row_time = initial.candles[13].close_time
    series = make_q_event_series(
        target=True,
        target_index=15,
        forecast_available_at_by_index={
            12: first_time + timedelta(minutes=7),
            13: later_row_time + timedelta(milliseconds=1300),
        },
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        {},
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    event = report.events[0]
    later_point = next(
        point for point in series.early_forecasts
        if point.features.as_of == later_row_time and point.tau_id == "ten"
    )
    assert event.first_warning_available_at == later_point.forecast_available_at
    assert event.first_warning_feature_as_of == later_row_time
    assert event.first_alert_available_at == later_point.forecast_available_at
    assert event.selected_feature_as_of == later_row_time
    assert event.selected_source_row_id == next(
        row.row_id for row in cohort.rows if row.feature_as_of == later_row_time
    )
    assert event.replay is not None
    assert event.replay.entry_order_submitted_at == later_point.forecast_available_at
    assert event.execution_replay_id is not None
    assert report.by_horizon_window["15m|ten"].replay_attempt_count == 1


def test_event_execution_keeps_late_alert_after_target_availability() -> None:
    initial = make_q_event_series(target=True)
    target_time = initial.candles[14].close_time
    series = make_q_event_series(
        target=True,
        forecast_available_at_by_index={
            12: target_time + timedelta(seconds=1),
            13: target_time + timedelta(seconds=1),
        },
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    point = next(
        point for point in series.early_forecasts
        if point.features.as_of == series.candles[12].close_time and point.tau_id == "ten"
    )
    entry_quotes, _ = _event_execution_quote_maps(series, point)
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        entry_quotes,
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    event = report.events[0]
    assert event.is_early_event is True
    assert event.first_warning_available_at is None
    assert event.first_alert_available_at == target_time + timedelta(seconds=1)
    assert event.selected_alert_kind == "late_timing"
    assert event.warning_timing_certainty == "LATE"
    assert event.entry_timing_certainty in {"LATE", "MISSING"}
    assert event.actionable_entry is False
    assert event.selected_feature_as_of == series.candles[12].close_time
    assert event.warning_lead_seconds is None
    assert event.replay is not None
    assert event.replay.entry_order_submitted_at == event.first_alert_available_at
    assert report.by_horizon_window["15m|ten"].detected_early_event_count == 0
    assert report.by_horizon_window["15m|ten"].warning_timing_late_count == 1
    assert report.by_horizon_window["15m|ten"].actionable_entry_count == 0
    assert report.by_horizon_window["15m|ten"].replay_attempt_count == 1


@pytest.mark.parametrize(
    ("outcome", "tau_id", "tau", "expected_class"),
    [
        (
            "late_target_only", "outside",
            timedelta(minutes=5) - timedelta(milliseconds=2), "late_target_only",
        ),
        ("stop_first", "five", timedelta(minutes=5), "stop_first"),
        ("no_event", "five", timedelta(minutes=5), "no_event"),
    ],
)
def test_event_execution_keeps_false_alert_classes_and_unfilled_costs_unavailable(
    outcome: str,
    tau_id: str,
    tau: timedelta,
    expected_class: str,
) -> None:
    series = make_q_event_series(
        target=outcome == "late_target_only",
        target_index=18 if outcome == "late_target_only" else 14,
    )
    if outcome == "late_target_only":
        candles = list(series.candles)
        # End the quiet episode before the target; otherwise the target candle
        # itself becomes a later Q row whose own tau window contains the touch.
        candles[17] = make_candle(
            series.instrument, 17, "100.5", "102.4", "100", "102"
        )
        series = replace(series, candles=tuple(candles))
    if outcome == "stop_first":
        candles = list(series.candles)
        candles[14] = make_candle(
            series.instrument, 14, "100.5", "101.7", "94", "100.8"
        )
        series = replace(series, candles=tuple(candles))
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    tau_id = "five" if tau == timedelta(minutes=5) else "outside"
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        {},
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": ((tau_id, tau),)},
    )

    event = report.events[0]
    metrics = report.by_horizon_window[f"15m|{tau_id}"]
    class_metrics = report.by_horizon_window_and_false_alert_class[
        f"15m|{tau_id}|{expected_class}"
    ]
    assert event.is_early_event is False
    assert event.is_censored is False
    assert event.false_alert_class == expected_class
    assert event.first_alert_available_at is not None
    assert event.execution_replay_id is not None
    assert event.replay is not None
    assert event.entry_order_status == "unfilled"
    assert event.entry_fill_coverage == Decimal("0")
    assert event.cost_complete is False
    assert event.net_return is None
    assert event.capture_ratio is None
    assert event.exit_giveback is None
    assert metrics.false_alert_episode_count == 0
    assert metrics.replay_attempt_count == 1
    assert metrics.cost_complete_fill_count == 0
    assert class_metrics.q_episode_count == 1
    assert class_metrics.after_cost_net_return_values == ()


@pytest.mark.parametrize(
    ("partial_side", "expected_entry_coverage", "expected_exit_coverage"),
    [
        ("entry", Decimal("0.5"), Decimal("1")),
        ("exit", Decimal("1"), Decimal("0.5")),
        ("no_entry_depth", Decimal("0"), None),
    ],
)
def test_event_execution_partial_or_missing_depth_never_reports_profit(
    partial_side: str,
    expected_entry_coverage: Decimal,
    expected_exit_coverage: Decimal | None,
) -> None:
    series = make_q_event_series(target=True)
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    point = next(
        point for point in series.early_forecasts
        if point.features.as_of == series.candles[12].close_time and point.tau_id == "ten"
    )
    if partial_side == "no_entry_depth":
        entry_quotes: dict[str, tuple[SurgeExecutionQuoteEvent, ...]] = {}
        exit_quotes: dict[str, tuple[SurgeExecutionQuoteEvent, ...]] = {}
    else:
        entry_quotes, exit_quotes = _event_execution_quote_maps(
            series,
            point,
            entry_ask_quantity="0.5" if partial_side == "entry" else "1",
            exit_bid_quantity="0.5" if partial_side == "exit" else "1",
        )
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        entry_quotes,
        exit_quotes,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    event = report.events[0]
    assert event.replay is not None
    assert event.entry_fill_coverage == expected_entry_coverage
    assert event.exit_fill_coverage == expected_exit_coverage
    assert event.cost_complete is False
    assert event.net_return is None
    assert report.by_horizon_window["15m|ten"].after_cost_net_return_values == ()
    assert report.by_horizon_window["15m|ten"].cost_complete_fill_count == 0
    if partial_side == "entry":
        assert event.entry_order_status == "partial"
    elif partial_side == "exit":
        assert event.entry_order_status == "filled"
        assert event.exit_order_status == "partial"
        assert event.capture_ratio is None
        assert event.exit_giveback is None
    else:
        assert event.entry_order_status == "unfilled"


def test_event_execution_reuses_late_entry_refusal_from_the_existing_replay() -> None:
    original = make_q_event_series(target=True)
    cohort = build_surge_conditional_cohort(
        (original,), horizons=(("15m", timedelta(minutes=15)),)
    )
    candles = list(original.candles)
    candles[12] = replace(
        candles[12], high=Decimal("102"), close=Decimal("102")
    )
    late_features = tuple(
        replace(
            point,
            observation=replace(
                point.observation,
                features=replace(point.features, latest_close=Decimal("102")),
            ),
        )
        if point.features.as_of == candles[12].close_time else point
        for point in original.early_forecasts
    )
    series = replace(
        original,
        candles=tuple(candles),
        early_forecasts=late_features,
    )
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        {},
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    event = report.events[0]
    assert event.execution_replay_id is not None
    assert event.replay is None
    assert event.replay_exclusion_reason == "late_entry_refused"
    assert event.entry_order_status is None
    assert event.net_return is None
    assert report.by_horizon_window["15m|ten"].replay_attempt_count == 1
    assert report.by_horizon_window["15m|ten"].cost_complete_fill_count == 0


def test_event_execution_late_price_is_rejected_by_the_frozen_entry_cap() -> None:
    series = make_q_event_series(target=True)
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    point = next(
        point for point in series.early_forecasts
        if point.features.as_of == series.candles[12].close_time and point.tau_id == "ten"
    )
    key = _event_instrument_key(series)
    entry_at = point.forecast_available_at
    over_cap = make_quote(
        series.instrument, entry_at, entry_at, bid="101.4", ask="101.5"
    )
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        {key: (over_cap,)},
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    event = report.events[0]
    assert event.replay is not None
    assert event.entry_order_status == "rejected"
    assert event.replay.entry_order.rejection_reason == "maximum_entry_unit_cost_exceeded"
    assert event.cost_complete is False
    assert event.net_return is None


def test_event_execution_accepts_entry_cost_exactly_at_frozen_cap() -> None:
    series = make_q_event_series(target=True)
    base_low = Decimal("99.54206557377049180327868849")
    candles = list(series.candles)
    candles[11] = replace(candles[11], low=base_low)
    series = replace(series, candles=tuple(candles))
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    point = next(
        point for point in series.early_forecasts
        if point.features.as_of == series.candles[12].close_time and point.tau_id == "ten"
    )
    key = _event_instrument_key(series)
    quote = make_quote(
        series.instrument,
        point.forecast_available_at,
        point.forecast_available_at,
        bid="100.85",
        ask="100.95",
    )
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        {key: (quote,)},
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    event = report.events[0]
    assert event.replay is not None
    cap = base_low * (
        Decimal("1") + Decimal("0.05") / Decimal("3")
    )
    assert cap == Decimal("101.2011")
    assert event.entry_order_status == "filled"
    assert event.replay.entry_cap_per_unit == cap
    assert event.replay.entry_order.average_unit_value == cap
    assert event.cost_complete is False
    assert event.net_return is None


def test_event_execution_reports_fitted_and_unseen_instruments_separately() -> None:
    fitted = make_q_event_series(target=True, symbol="FITTED/USDT")
    unseen = make_q_event_series(
        target=True, symbol="UNSEEN/USDT", unseen=True
    )
    cohort = build_surge_conditional_cohort(
        (fitted, unseen), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_execution(
        (fitted, unseen),
        cohort,
        {},
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    fitted_metrics = report.by_horizon_window_and_instrument_cohort["15m|ten|fitted"]
    unseen_metrics = report.by_horizon_window_and_instrument_cohort["15m|ten|unseen"]
    assert len(report.events) == 2
    assert fitted_metrics.q_episode_count == 1
    assert unseen_metrics.q_episode_count == 1
    assert fitted_metrics.eligible_early_event_count == 1
    assert unseen_metrics.eligible_early_event_count == 1
    assert {event.unseen_instrument for event in report.events} == {False, True}


def test_event_execution_uses_separate_complete_days_for_fitted_and_unseen_slices() -> None:
    fitted = make_complete_scan_event_series()
    unseen = make_q_event_series(
        target=False, symbol="UNSEEN-PARTIAL/USDT", unseen=True
    )
    cohort = build_surge_conditional_cohort(
        (fitted, unseen), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_execution(
        (fitted, unseen),
        cohort,
        {},
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
    )

    overall = report.by_horizon_window["15m|five"]
    fitted_metrics = report.by_horizon_window_and_instrument_cohort[
        "15m|five|fitted"
    ]
    unseen_metrics = report.by_horizon_window_and_instrument_cohort[
        "15m|five|unseen"
    ]
    assert overall.complete_eligible_utc_days == ()
    assert overall.false_alert_episodes_per_complete_utc_day is None
    assert fitted_metrics.complete_eligible_utc_days == ("2026-01-01",)
    assert fitted_metrics.false_alert_episode_count == 1
    assert fitted_metrics.false_alert_episodes_per_complete_utc_day == Decimal("1")
    assert unseen_metrics.complete_eligible_utc_days == ()
    assert unseen_metrics.false_alert_episodes_per_complete_utc_day is None


def test_event_execution_false_alert_rate_uses_complete_eligible_utc_days_only() -> None:
    series = make_complete_scan_event_series()
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        {},
        {},
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
    )

    metrics = report.by_horizon_window["15m|five"]
    assert metrics.complete_eligible_utc_days == ("2026-01-01",)
    assert metrics.false_alert_episode_count == 1
    assert metrics.false_alert_episodes_per_complete_utc_day == Decimal("1")


def test_event_detection_counts_episode_once_and_keeps_earliest_valid_warning() -> None:
    series = make_q_event_series(
        target=True,
        generated_at_by_index={
            12: BASE + timedelta(minutes=65) - timedelta(milliseconds=1)
            + timedelta(microseconds=100),
            13: BASE + timedelta(minutes=70) - timedelta(milliseconds=1)
            + timedelta(microseconds=100),
        },
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={
            "15m": (("five", timedelta(minutes=5)), ("ten", timedelta(minutes=10)))
        },
    )

    by_variant = report.by_horizon_window
    five = by_variant["15m|five"]
    ten = by_variant["15m|ten"]
    assert five.eligible_early_event_count == 1
    assert five.detected_event_count == 1
    assert five.event_recall == Decimal("1")
    assert ten.eligible_early_event_count == 1
    assert ten.detected_event_count == 1
    assert ten.event_recall == Decimal("1")

    results = {row.tau_id: row for row in report.episodes}
    five_result = results["five"]
    ten_result = results["ten"]
    assert five_result.first_warning_feature_as_of == series.candles[13].close_time
    assert ten_result.first_warning_feature_as_of == series.candles[12].close_time
    assert ten_result.source_row_ids == tuple(row.row_id for row in cohort.rows)
    assert ten_result.warning_lead_seconds is not None
    assert ten_result.warning_lead_seconds > Decimal("0")


def test_forecast_available_at_target_is_late_even_when_feature_cutoff_is_earlier() -> None:
    target_time = make_candle(
        make_instrument("QEVENT/USDT"), 14, "100.5", "106", "100", "105"
    ).close_time
    series = make_q_event_series(
        target=True,
        forecast_available_at_by_index={12: target_time, 13: target_time},
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    metrics = report.by_horizon_window["15m|ten"]
    result = report.episodes[0]
    assert metrics.eligible_early_event_count == 1
    assert metrics.detected_event_count == 0
    assert metrics.missed_event_count == 1
    assert result.first_warning_available_at is None
    assert result.first_warning_feature_as_of is None
    assert result.first_alert_available_at == target_time
    assert result.warning_lead_seconds is None


def test_early_forecast_has_own_schema_and_preserves_production_v2_forecast() -> None:
    series = make_series("SCHEMA-BOUNDARY/USDT")
    point = series.early_forecasts[0]

    assert point.schema_id == QT_EARLY_FORECAST_SCHEMA_ID
    assert point.schema_version == QT_EARLY_FORECAST_SCHEMA_VERSION == 1
    assert point.forecast.forecast_schema_version == 2
    assert point.forecast.generated_at == point.features.as_of
    assert point.forecast_available_at > point.forecast.generated_at
    assert point.first_future_candle_open_at == point.features.as_of + timedelta(
        milliseconds=1
    )


def test_delayed_inference_and_packaging_reduce_lead_time_to_actual_availability() -> None:
    series = make_q_event_series(target=True)
    feature_time = series.candles[12].close_time
    feature_ready = feature_time + timedelta(seconds=10)
    inference_started = feature_time + timedelta(seconds=20)
    inference_completed = feature_time + timedelta(seconds=35)
    forecast_available = feature_time + timedelta(seconds=45)
    series = make_q_event_series(
        target=True,
        feature_available_at_by_index={12: feature_ready},
        inference_started_at_by_index={12: inference_started},
        inference_completed_at_by_index={12: inference_completed},
        forecast_available_at_by_index={12: forecast_available},
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    result = report.episodes[0]
    target_time = result.target_time_lower_bound
    assert target_time is not None
    assert result.first_warning_available_at == forecast_available
    assert result.first_warning_feature_as_of == feature_time
    lead_delta = target_time - forecast_available
    expected_lead = (
        Decimal(lead_delta.days * 86400 + lead_delta.seconds)
        + Decimal(lead_delta.microseconds) / Decimal("1000000")
    )
    assert result.warning_lead_seconds == expected_lead
    dto = next(
        point
        for point in series.early_forecasts
        if point.features.as_of == feature_time and point.tau_id == "ten"
    )
    assert dto.feature_available_at == feature_ready
    assert dto.inference_started_at == inference_started
    assert dto.inference_completed_at == inference_completed
    assert dto.forecast_available_at == forecast_available


def test_forecast_available_after_target_is_not_credited_as_an_early_warning() -> None:
    target_time = make_candle(
        make_instrument("QEVENT/USDT"), 14, "100.5", "106", "100", "105"
    ).close_time
    series = make_q_event_series(
        target=True,
        forecast_available_at_by_index={
            12: target_time + timedelta(seconds=1),
            13: target_time + timedelta(seconds=1),
        },
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    result = report.episodes[0]
    assert result.is_early_event is True
    assert result.first_warning_available_at is None
    assert result.warning_lead_seconds is None


def test_legacy_model_forecast_without_availability_never_falls_back_to_generated_at() -> None:
    series = make_q_event_series(target=True)
    series = replace(series, early_forecasts=())
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )

    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("ten", timedelta(minutes=10)),)},
    )

    result = report.episodes[0]
    assert result.first_warning_available_at is None
    assert result.first_alert_available_at is None
    assert report.by_horizon_window["15m|ten"].detected_event_count == 0
    assert report.exclusions["forecast_availability_missing"] > 0


def test_early_forecast_dto_normalizes_utc_and_keeps_future_open_separate() -> None:
    series = make_series("UTC-AVAIL/USDT")
    point = series.early_forecasts[0]
    offset = timezone(timedelta(hours=10))
    shifted = replace(
        point,
        feature_available_at=point.feature_available_at.astimezone(offset),
        inference_started_at=point.inference_started_at.astimezone(offset),
        inference_completed_at=point.inference_completed_at.astimezone(offset),
        forecast_available_at=point.forecast_available_at.astimezone(offset),
        first_future_candle_open_at=point.first_future_candle_open_at.astimezone(offset),
    )

    assert shifted.feature_available_at.tzinfo is UTC
    assert shifted.inference_started_at is not None
    assert shifted.inference_started_at.tzinfo is UTC
    assert shifted.inference_completed_at is not None
    assert shifted.inference_completed_at.tzinfo is UTC
    assert shifted.forecast_available_at.tzinfo is UTC
    assert shifted.first_future_candle_open_at == shifted.features.as_of + timedelta(
        milliseconds=1
    )
    assert shifted.forecast_available_at != shifted.first_future_candle_open_at


@pytest.mark.parametrize(
    ("field", "replacement", "reason"),
    [
        (
            "feature_available_at",
            BASE - timedelta(milliseconds=1),
            "cannot precede its event-time cutoff",
        ),
        ("forecast_available_at", None, "must be an explicit timestamp"),
        (
            "forecast_available_at",
            datetime(2026, 1, 1, 0, 0, 0),
            "timezone-aware",
        ),
        ("forecast_available_at", BASE, "cannot precede feature-row availability"),
        ("feature_row_id", None, "feature_row_id must be a non-empty string"),
        (
            "inference_started_at",
            BASE - timedelta(milliseconds=1),
            "cannot precede feature-row availability",
        ),
        ("schema_version", True, "schema version"),
        ("tau_id", "", "H/tau identity"),
    ],
)
def test_early_forecast_dto_rejects_missing_or_misordered_contract_fields(
    field: str,
    replacement: object,
    reason: str,
) -> None:
    point = make_series("BAD-AVAIL/USDT").early_forecasts[0]
    with pytest.raises(ValueError, match=reason):
        replace(point, **{field: replacement})


def test_inference_completion_cannot_precede_inference_start() -> None:
    point = make_series("INFERENCE-ORDER/USDT").early_forecasts[0]
    with pytest.raises(ValueError, match="completion cannot precede inference start"):
        replace(
            point,
            inference_started_at=point.feature_available_at + timedelta(seconds=3),
            inference_completed_at=point.feature_available_at + timedelta(seconds=2),
            forecast_available_at=point.feature_available_at + timedelta(seconds=4),
        )


def test_forecast_availability_cannot_precede_delayed_inference_completion() -> None:
    point = make_series("BAD-INFERENCE/USDT").early_forecasts[0]
    completion = point.feature_available_at + timedelta(seconds=4)

    with pytest.raises(ValueError, match="cannot precede inference lifecycle timestamps"):
        replace(
            point,
            inference_started_at=point.feature_available_at + timedelta(seconds=1),
            inference_completed_at=completion,
            forecast_available_at=completion - timedelta(milliseconds=1),
        )


def test_tau_boundary_is_inclusive_and_just_outside_is_not_an_early_event() -> None:
    series = make_q_event_series(target=True)
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={
            "15m": (
                ("inclusive", timedelta(minutes=5) - timedelta(milliseconds=1)),
                ("outside", timedelta(minutes=5) - timedelta(milliseconds=2)),
            )
        },
    )

    inclusive = report.by_horizon_window["15m|inclusive"]
    outside = report.by_horizon_window["15m|outside"]
    assert inclusive.eligible_early_event_count == 1
    assert outside.eligible_early_event_count == 0
    assert outside.late_target_only_false_alerts == 0
    assert outside.tau_boundary_censored_episode_count == 1
    outside_result = next(row for row in report.episodes if row.tau_id == "outside")
    assert outside_result.is_early_event is False
    assert outside_result.is_censored is True
    assert outside_result.censor_reason == "target_touch_time_overlaps_tau_boundary"
    assert outside_result.false_alert_class is None


def test_episode_rearm_waits_for_latest_horizon_finalisation_and_twelve_reset_bars() -> None:
    original = make_long_flat_series("REARM/USDT", candle_count=40)
    candles = list(original.candles)
    candles[14] = make_candle(
        original.instrument, 14, "100.5", "101.7", "100", "101.7"
    )
    series = replace(original, candles=tuple(candles))
    cohort = build_surge_conditional_cohort(
        (series,),
        horizons=(
            ("15m", timedelta(minutes=15)),
            ("30m", timedelta(minutes=30)),
        ),
    )

    assert len(cohort.episodes) == 2
    first, second = cohort.episodes
    assert first.end_feature_as_of == candles[13].close_time
    assert first.outcome_finalized_at == candles[19].close_time
    assert second.start_feature_as_of == candles[32].close_time
    assert second.q_episode_id != first.q_episode_id
    assert cohort.exclusions["rearm_reset_bars_not_satisfied"] > 0


def test_unfinished_forward_path_censors_episode_and_blocks_rearm() -> None:
    original = make_long_flat_series("INVALID-Q/USDT", candle_count=50)
    candles = list(original.candles)
    candles[14] = replace(
        candles[14],
        close_time=candles[14].open_time + timedelta(minutes=4),
    )
    series = replace(original, candles=tuple(candles))
    cohort = build_surge_conditional_cohort(
        (series,),
        horizons=(
            ("15m", timedelta(minutes=15)),
            ("30m", timedelta(minutes=30)),
        ),
    )

    assert len(cohort.episodes) == 1
    episode = cohort.episodes[0]
    assert episode.feature_times == (
        candles[12].close_time,
        candles[13].close_time,
    )
    assert episode.outcome_finalized_at is None
    assert episode.censored_reason == "invalid_forward_candle_duration"
    assert cohort.exclusions["invalid_candle_duration"] > 0
    assert cohort.exclusions["prior_episode_outcome_unresolved"] > 0


def test_reset_range_and_next_feature_close_guard_both_fail_closed() -> None:
    original = make_long_flat_series("RESET-GUARD/USDT", candle_count=70)
    candles = list(original.candles)
    candles[14] = make_candle(
        original.instrument, 14, "100.5", "101.7", "100", "101.7"
    )
    candles[31] = replace(candles[31], high=Decimal("102"))
    candles[44] = replace(
        candles[44], high=Decimal("101.7"), close=Decimal("101.7")
    )
    series = replace(original, candles=tuple(candles))
    cohort = build_surge_conditional_cohort(
        (series,),
        horizons=(
            ("15m", timedelta(minutes=15)),
            ("30m", timedelta(minutes=30)),
        ),
    )

    assert len(cohort.episodes) == 2
    assert cohort.episodes[1].start_feature_as_of == candles[57].close_time
    assert cohort.exclusions["quiet_base_range_exceeded"] > 0
    assert cohort.exclusions["late_entry_refused"] > 0


def test_data_gap_ends_active_q_run_and_censors_rearm() -> None:
    original = make_long_flat_series("Q-GAP/USDT", candle_count=70)
    candles = list(original.candles)
    for index in range(15, len(candles)):
        candles[index] = replace(
            candles[index],
            open_time=candles[index].open_time + timedelta(minutes=5),
            close_time=candles[index].close_time + timedelta(minutes=5),
        )
    series = replace(original, candles=tuple(candles))
    cohort = build_surge_conditional_cohort(
        (series,),
        horizons=(
            ("15m", timedelta(minutes=15)),
            ("30m", timedelta(minutes=30)),
        ),
    )

    assert len(cohort.episodes) == 1
    assert cohort.episodes[0].feature_times == (
        candles[12].close_time,
        candles[13].close_time,
        candles[14].close_time,
    )
    assert cohort.episodes[0].outcome_finalized_at is None
    assert cohort.episodes[0].censored_reason == "missing_forward_candle_interval"
    assert cohort.exclusions["missing_forward_candle_interval"] > 0
    assert cohort.exclusions["prior_episode_outcome_unresolved"] > 0


def test_incomplete_longer_horizon_censors_episode_and_prevents_rearm() -> None:
    original = make_long_flat_series("CENSORED/USDT", candle_count=45)
    candles = list(original.candles)
    candles[14] = make_candle(
        original.instrument, 14, "100.5", "101.7", "100", "101.7"
    )
    for index in range(18, len(candles)):
        candles[index] = replace(
            candles[index],
            open_time=candles[index].open_time + timedelta(minutes=5),
            close_time=candles[index].close_time + timedelta(minutes=5),
        )
    gapped = replace(original, candles=tuple(candles))
    cohort = build_surge_conditional_cohort(
        (gapped,),
        horizons=(
            ("15m", timedelta(minutes=15)),
            ("30m", timedelta(minutes=30)),
        ),
    )

    assert len(cohort.episodes) == 1
    assert cohort.episodes[0].outcome_finalized_at is None
    assert cohort.episodes[0].censored_reason == "missing_forward_candle_interval"
    assert cohort.exclusions["prior_episode_outcome_unresolved"] > 0


def test_stop_first_episode_is_classified_separately_from_no_event() -> None:
    series = make_q_event_series(target=False)
    candles = list(series.candles)
    candles[14] = make_candle(
        series.instrument, 14, "100.5", "101.7", "94", "100.8"
    )
    series = replace(series, candles=tuple(candles))
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
    )

    assert len(report.episodes) == 1
    assert report.episodes[0].false_alert_class == "stop_first"
    assert report.episodes[0].first_alert_available_at is not None


def test_late_threshold_crossing_outside_tau_is_not_a_false_early_alert() -> None:
    series = make_q_event_series(
        target=False,
        generated_at_by_index={
            12: make_candle(
                make_instrument("QEVENT/USDT"), 13, "100.5", "101", "100", "100.8"
            ).open_time + timedelta(minutes=5, seconds=2),
            13: make_candle(
                make_instrument("QEVENT/USDT"), 14, "100.5", "101", "100", "100.8"
            ).open_time + timedelta(minutes=5, seconds=2),
        },
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
    )

    assert report.episodes[0].first_alert_available_at is None
    assert report.episodes[0].false_alert_class is None
    assert report.by_horizon_window["15m|five"].false_alert_episode_count == 0


def test_false_alerts_require_a_fully_scanned_eligible_utc_day() -> None:
    complete_series = make_complete_scan_event_series()
    complete_cohort = build_surge_conditional_cohort(
        (complete_series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    complete_report = evaluate_surge_event_episodes(
        (complete_series,),
        complete_cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
    )
    complete_metrics = complete_report.by_horizon_window["15m|five"]

    assert complete_metrics.complete_eligible_utc_days == ("2026-01-01",)
    assert complete_metrics.false_alert_episode_count == 1
    assert complete_metrics.no_event_false_alerts == 1
    assert complete_metrics.false_alert_episodes_per_complete_utc_day == Decimal("1")
    assert complete_metrics.false_alert_episodes_per_eligible_instrument_day == Decimal("1")
    assert complete_metrics.meets_false_alert_budget is False
    assert complete_metrics.false_alert_episodes_by_instrument == {
        "binance|crypto|spot|FULLSCAN/USDT": 1
    }

    incomplete_series = make_complete_scan_event_series(missing_candle_index=200)
    incomplete_cohort = build_surge_conditional_cohort(
        (incomplete_series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    incomplete_report = evaluate_surge_event_episodes(
        (incomplete_series,),
        incomplete_cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
    )
    incomplete_metrics = incomplete_report.by_horizon_window["15m|five"]
    assert incomplete_metrics.complete_eligible_utc_days == ()
    assert incomplete_metrics.false_alert_episode_count == 0
    assert incomplete_metrics.false_alert_episodes_per_complete_utc_day is None
    assert incomplete_metrics.meets_false_alert_budget is None

    missing_forecast_series = make_complete_scan_event_series(
        missing_forecast_index=200
    )
    missing_forecast_cohort = build_surge_conditional_cohort(
        (missing_forecast_series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    missing_forecast_report = evaluate_surge_event_episodes(
        (missing_forecast_series,),
        missing_forecast_cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
    )
    assert missing_forecast_report.by_horizon_window[
        "15m|five"
    ].complete_eligible_utc_days == ("2026-01-01",)


def test_empty_approved_cohort_has_no_evaluable_days_not_zero_false_alerts() -> None:
    cohort = build_surge_conditional_cohort(
        (), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (),
        cohort,
        early_probability_threshold=Decimal("0.40"),
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
    )

    metrics = report.by_horizon_window["15m|five"]
    assert report.empty_eligible_cohort is True
    assert report.exclusions["empty_approved_cohort"] == 1
    assert metrics.complete_eligible_utc_days == ()
    assert metrics.false_alert_episode_count is None
    assert metrics.false_alert_episodes_per_complete_utc_day is None
    assert metrics.meets_false_alert_budget is None


def test_default_early_windows_deduplicate_horizon_and_fixed_window_aliases() -> None:
    windows = default_surge_early_windows(
        (
            ("15m", timedelta(minutes=15)),
            ("30m", timedelta(minutes=30)),
        )
    )

    assert windows["15m"] == (
        ("primary_min_h3_15m", timedelta(minutes=5)),
    )
    assert dict((name, tau) for name, tau in windows["30m"]) == {
        "primary_min_h3_15m": timedelta(minutes=10),
        "fixed_5m": timedelta(minutes=5),
        "fixed_15m": timedelta(minutes=15),
    }


def _replace_q_series_four_state_probabilities(
    series: SurgeSymbolSeries,
    probabilities: FourStateSurgeProbabilities,
) -> SurgeSymbolSeries:
    updated = tuple(
        replace(point, probabilities=probabilities)
        for point in series.early_forecasts
        if point.features.as_of in {
            series.candles[12].close_time,
            series.candles[13].close_time,
        }
    )
    other = tuple(
        point for point in series.early_forecasts
        if point.features.as_of not in {
            series.candles[12].close_time,
            series.candles[13].close_time,
        }
    )
    return replace(series, early_forecasts=(*other, *updated))


def test_q_episode_early_score_does_not_alert_or_charge_budget_on_late_probability_only() -> None:
    series = make_complete_scan_event_series()
    series = _replace_q_series_four_state_probabilities(
        series,
        FourStateSurgeProbabilities(
            early_target=Decimal("0.20"),
            late_target=Decimal("0.70"),
            stop_first=Decimal("0.05"),
            no_event=Decimal("0.05"),
        ),
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
        early_probability_threshold=Decimal("0.50"),
    )

    event = report.episodes[0]
    metrics = report.by_horizon_window["15m|five"]
    assert event.first_alert_available_at is None
    assert event.first_warning_available_at is None
    assert event.false_alert_class is None
    assert metrics.false_alert_episode_count == 0
    assert metrics.legacy_full_horizon_0_70_alert_episode_count == 1
    assert metrics.legacy_full_horizon_0_70_false_alert_episode_count == 1
    assert metrics.legacy_full_horizon_0_70_detected_early_event_count == 0


def test_q_episode_early_probability_crossing_is_primary_even_without_extra_late_mass() -> None:
    series = make_complete_scan_event_series()
    series = _replace_q_series_four_state_probabilities(
        series,
        FourStateSurgeProbabilities(
            early_target=Decimal("0.75"),
            late_target=Decimal("0.15"),
            stop_first=Decimal("0.05"),
            no_event=Decimal("0.05"),
        ),
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
        early_probability_threshold=Decimal("0.50"),
    )

    event = report.episodes[0]
    metrics = report.by_horizon_window["15m|five"]
    assert event.first_alert_available_at is not None
    assert event.false_alert_class == "no_event"
    assert metrics.false_alert_episode_count == 1
    assert metrics.no_event_false_alerts == 1
    assert metrics.legacy_full_horizon_0_70_alert_episode_count == 1
    assert metrics.legacy_full_horizon_0_70_false_alert_episode_count == 1


def test_q_episode_primary_threshold_defaults_to_unselected_not_legacy_point_seventy() -> None:
    series = make_complete_scan_event_series()
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
    )

    event = report.episodes[0]
    metrics = report.by_horizon_window["15m|five"]
    assert event.first_alert_available_at is None
    assert metrics.false_alert_episode_count == 0
    assert metrics.legacy_full_horizon_0_70_alert_episode_count == 1
    assert metrics.legacy_full_horizon_0_70_false_alert_episode_count == 1


def test_q_episode_legacy_comparator_does_not_promote_late_target_only_to_early_event() -> None:
    series = make_q_event_series(
        target=False,
        probability_by_index={
            12: Decimal("0.90"),
            13: Decimal("0.90"),
        },
        four_state_by_index={
            index: FourStateSurgeProbabilities(
                early_target=Decimal("0.20"),
                late_target=Decimal("0.70"),
                stop_first=Decimal("0.05"),
                no_event=Decimal("0.05"),
            )
            for index in (12, 13)
        },
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
        early_probability_threshold=Decimal("0.50"),
    )

    assert report.episodes[0].is_early_event is False
    assert report.episodes[0].first_alert_available_at is None
    assert report.episodes[0].legacy_full_horizon_first_alert_available_at is not None


def test_q_episode_execution_fallback_cannot_reselect_late_probability_as_early_alert() -> None:
    series = make_complete_scan_event_series()
    series = _replace_q_series_four_state_probabilities(
        series,
        FourStateSurgeProbabilities(
            early_target=Decimal("0.20"),
            late_target=Decimal("0.70"),
            stop_first=Decimal("0.05"),
            no_event=Decimal("0.05"),
        ),
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_execution(
        (series,),
        cohort,
        {},
        {},
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
        early_probability_threshold=Decimal("0.50"),
    )

    event = report.events[0]
    assert event.first_alert_available_at is None
    assert event.first_warning_available_at is None
    assert event.selected_source_row_id is None
    assert event.execution_replay_id is None
    assert event.replay is None


def test_q_episode_legacy_comparator_is_fixed_at_seventy_not_row_level_config() -> None:
    series = make_q_event_series(
        target=False,
        probability_by_index={
            12: Decimal("0.85"),
            13: Decimal("0.85"),
        },
        four_state_by_index={
            index: FourStateSurgeProbabilities(
                early_target=Decimal("0.20"),
                late_target=Decimal("0.65"),
                stop_first=Decimal("0.05"),
                no_event=Decimal("0.10"),
            )
            for index in (12, 13)
        },
    )
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    report = evaluate_surge_event_episodes(
        (series,),
        cohort,
        tau_variants={"15m": (("five", timedelta(minutes=5)),)},
        early_probability_threshold=Decimal("0.50"),
        config=SurgeEvaluationConfig(
            surge_probability_threshold=Decimal("0.95")
        ),
    )

    event = report.episodes[0]
    metrics = report.by_horizon_window["15m|five"]
    assert event.first_alert_available_at is None
    assert event.legacy_full_horizon_first_alert_available_at is not None
    assert metrics.legacy_full_horizon_0_70_alert_episode_count == 1


@pytest.mark.parametrize(
    "cutoff", (Decimal("0"), Decimal("0.505"), Decimal("0.70"))
)
def test_early_probability_cutoff_must_come_from_frozen_hundredth_grid(
    cutoff: Decimal,
) -> None:
    with pytest.raises(ValueError, match="frozen hundredth-step"):
        SurgeEvaluationConfig(early_probability_threshold=cutoff)

    series = make_complete_scan_event_series()
    cohort = build_surge_conditional_cohort(
        (series,), horizons=(("15m", timedelta(minutes=15)),)
    )
    with pytest.raises(ValueError, match="frozen hundredth-step"):
        evaluate_surge_event_episodes(
            (series,),
            cohort,
            tau_variants={"15m": (("five", timedelta(minutes=5)),)},
            early_probability_threshold=cutoff,
        )
