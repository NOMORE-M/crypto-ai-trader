from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256

import pytest

from crypto_trader.foundation import Instrument
from crypto_trader.market_intelligence import Candle
from crypto_trader.q_t_features import (
    QT_CONTINUOUS_FEATURE_NAMES,
    QT_MISSINGNESS_FEATURE_NAMES,
    QT_VECTOR_FEATURE_NAMES,
    QTFeatureRow,
    QTFeatureValidationError,
    build_qt_feature_row,
)

BASE = datetime(2026, 1, 1, tzinfo=UTC)
FIVE_MINUTES = timedelta(minutes=5)


def make_instrument(
    symbol: str = "TEST/USDT",
    *,
    exchange_id: str = "binance",
    market_type: str = "crypto",
    product_type: str = "spot",
) -> Instrument:
    return Instrument(
        exchange_id=exchange_id,
        symbol=symbol,
        base_asset=symbol.split("/", maxsplit=1)[0],
        quote_asset="USDT",
        market_type=market_type,
        product_type=product_type,
        supports_long=True,
        supports_short=False,
    )


def make_candles(
    *,
    selected_instrument: Instrument | None = None,
    closes: tuple[Decimal, ...] | None = None,
    volumes: tuple[Decimal, ...] | None = None,
    flat_ohlc: bool = False,
) -> tuple[Candle, ...]:
    selected = selected_instrument or make_instrument()
    if closes is None:
        closes = (
            Decimal("95"),
            Decimal("96"),
            Decimal("97"),
            Decimal("98"),
            Decimal("99"),
            Decimal("100"),
            *(Decimal("100.30") + Decimal("0.05") * index for index in range(15)),
        )
    if volumes is None:
        volumes = (Decimal("100"),) * 20 + (Decimal("200"),)
    if len(closes) != 21 or len(volumes) != 21:
        raise ValueError("test fixtures require exactly 21 closes and volumes")

    candles: list[Candle] = []
    for index, (close, volume) in enumerate(zip(closes, volumes, strict=True)):
        opened = BASE + FIVE_MINUTES * index
        if flat_ohlc:
            open_price = high = low = close
        elif index >= 6:
            open_price = close
            high = Decimal("101")
            low = Decimal("100")
        else:
            open_price = close
            high = close + Decimal("1")
            low = close - Decimal("1")
        candles.append(
            Candle(
                instrument=selected,
                timeframe="5m",
                open_time=opened,
                close_time=opened + FIVE_MINUTES - timedelta(milliseconds=1),
                open=open_price,
                high=high,
                low=low,
                close=close,
                base_volume=volume,
            )
        )
    return tuple(candles)


def build(
    candles: tuple[Candle, ...],
    *,
    feature_as_of: datetime | None = None,
    available_at: datetime | None = None,
) -> QTFeatureRow:
    cutoff = feature_as_of or candles[-1].close_time
    return build_qt_feature_row(
        candles,
        feature_as_of=cutoff,
        available_at=available_at or cutoff,
    )


def test_builds_the_fixed_14_column_vector_from_hand_computed_transforms() -> None:
    candles = make_candles()
    row = build(candles)
    closes = tuple(candle.close for candle in candles)

    expected_return_1 = Decimal("101") / Decimal("100.95") - Decimal("1")
    expected_return_3 = Decimal("101") / Decimal("100.85") - Decimal("1")
    expected_sma_5 = sum(closes[-5:], start=Decimal("0")) / Decimal("5")
    expected_sma_20 = sum(closes[-20:], start=Decimal("0")) / Decimal("20")
    expected_trend = expected_sma_5 / expected_sma_20 - Decimal("1")

    returns = tuple(
        closes[index] / closes[index - 1] - Decimal("1")
        for index in range(1, 21)
    )
    mean_return = sum(returns, start=Decimal("0")) / Decimal("20")
    expected_variance = sum(
        ((value - mean_return) ** 2 for value in returns),
        start=Decimal("0"),
    ) / Decimal("20")

    assert row.raw_values[0] == expected_return_1
    assert row.raw_values[1] == expected_return_3
    assert row.raw_values[2] == expected_trend
    assert row.raw_values[3] == Decimal("1")
    assert row.raw_values[4] == Decimal("1") / Decimal("101")
    assert row.raw_values[5] == expected_variance.sqrt()
    assert row.raw_values[6] == Decimal("3").ln()
    assert row.missingness_bits == (False,) * 7
    assert row.feature_names == QT_VECTOR_FEATURE_NAMES
    assert row.feature_names[:7] == QT_CONTINUOUS_FEATURE_NAMES
    assert row.feature_names[7:] == QT_MISSINGNESS_FEATURE_NAMES
    assert len(row.ordered_vector) == 14
    assert row.ordered_vector[:7] == row.raw_values
    assert row.ordered_vector[7:] == (Decimal("0"),) * 7


def test_exact_20_vs_21_candle_warmup_boundary() -> None:
    candles = make_candles()
    with pytest.raises(QTFeatureValidationError, match="insufficient_history"):
        build(candles[:20], feature_as_of=candles[19].close_time)
    row = build(candles)
    assert row.feature_as_of == candles[20].close_time


def test_rsi_and_atr_use_exactly_the_final_15_candles() -> None:
    candles = make_candles()
    original = build(candles)

    changed_before_window = list(candles)
    changed_before_window[5] = replace(
        changed_before_window[5],
        open=Decimal("97"),
        high=Decimal("99"),
        low=Decimal("96"),
        close=Decimal("98"),
    )
    unchanged = build(tuple(changed_before_window))
    assert unchanged.raw_values[3] == original.raw_values[3]
    assert unchanged.raw_values[4] == original.raw_values[4]

    changed_in_window = list(candles)
    changed_in_window[6] = replace(
        changed_in_window[6],
        open=Decimal("100.80"),
        high=Decimal("101"),
        low=Decimal("100"),
        close=Decimal("100.80"),
    )
    changed_in_window[7] = replace(
        changed_in_window[7],
        high=Decimal("101.2"),
    )
    changed = build(tuple(changed_in_window))
    assert changed.raw_values[3] != original.raw_values[3]
    assert changed.raw_values[4] != original.raw_values[4]


def test_prepending_older_candles_does_not_change_the_final_21_suffix_row() -> None:
    candles = make_candles()
    prefix: list[Candle] = []
    for index in range(-4, 0):
        opened = BASE + FIVE_MINUTES * index
        prefix.append(
            Candle(
                instrument=candles[0].instrument,
                timeframe="5m",
                open_time=opened,
                close_time=opened + FIVE_MINUTES - timedelta(milliseconds=1),
                open=Decimal("250"),
                high=Decimal("251"),
                low=Decimal("249"),
                close=Decimal("250"),
                base_volume=Decimal("999999"),
            )
        )

    expected = build(candles)
    actual = build((*prefix, *candles))
    assert actual.feature_row_id == expected.feature_row_id
    assert actual.raw_values == expected.raw_values
    assert actual.missingness_bits == expected.missingness_bits
    assert actual.q_t_context == expected.q_t_context


def test_appending_future_candles_after_feature_cutoff_does_not_leak() -> None:
    candles = make_candles()
    future: list[Candle] = []
    for index in range(21, 24):
        opened = BASE + FIVE_MINUTES * index
        future.append(
            Candle(
                instrument=candles[0].instrument,
                timeframe="5m",
                open_time=opened,
                close_time=opened + FIVE_MINUTES - timedelta(milliseconds=1),
                open=Decimal("150"),
                high=Decimal("151"),
                low=Decimal("149"),
                close=Decimal("150"),
                base_volume=Decimal("5000"),
            )
        )

    cutoff = candles[-1].close_time
    expected = build_qt_feature_row(candles, feature_as_of=cutoff, available_at=cutoff)
    actual = build_qt_feature_row(
        (*candles, *future),
        feature_as_of=cutoff,
        available_at=future[-1].close_time,
    )
    assert actual.feature_row_id == expected.feature_row_id
    assert actual.ordered_vector == expected.ordered_vector


def test_qt_accepts_exact_one_percent_base_width_and_exact_feature_close_limit() -> None:
    candles = make_candles()
    row = build(candles)
    assert row.q_t_context.eligible is True
    assert row.q_t_context.base_low == Decimal("100")
    assert row.q_t_context.base_high == Decimal("101")
    assert row.q_t_context.base_width == Decimal("0.01")

    close_limit = Decimal("100") * (
        Decimal("1") + Decimal("0.05") / Decimal("3")
    )
    exact_close = replace(
        candles[-1],
        open=close_limit,
        high=close_limit,
        low=Decimal("100"),
        close=close_limit,
    )
    exact_row = build((*candles[:-1], exact_close))
    assert exact_row.q_t_context.feature_close_limit == close_limit


def test_qt_rejects_base_width_just_above_one_percent() -> None:
    candles = list(make_candles())
    candles[8] = replace(
        candles[8],
        high=Decimal("101.00000000000000000001"),
    )
    with pytest.raises(QTFeatureValidationError, match="qt_base_too_wide"):
        build(tuple(candles))


def test_qt_rejects_feature_close_just_above_late_entry_limit() -> None:
    candles = make_candles()
    close_limit = Decimal("100") * (
        Decimal("1") + Decimal("0.05") / Decimal("3")
    )
    above = close_limit + Decimal("0.00000000000000000001")
    feature = replace(
        candles[-1],
        open=above,
        high=above,
        low=Decimal("100"),
        close=above,
    )
    with pytest.raises(QTFeatureValidationError, match="feature_close_above_qt_limit"):
        build((*candles[:-1], feature))


def test_feature_candle_high_low_do_not_change_its_own_qt_base() -> None:
    candles = make_candles()
    original = build(candles)
    changed_feature = replace(
        candles[-1],
        high=Decimal("500"),
        low=Decimal("1"),
    )
    changed = build((*candles[:-1], changed_feature))
    assert changed.q_t_context.base_low == original.q_t_context.base_low
    assert changed.q_t_context.base_high == original.q_t_context.base_high
    assert changed.q_t_context.base_width == original.q_t_context.base_width
    assert changed.q_t_context.base_low_candle_open_time == (
        original.q_t_context.base_low_candle_open_time
    )


@pytest.mark.parametrize(
    ("mutation", "reason"),
    [
        ("gap", "candle_gap"),
        ("duplicate", "duplicate_candle"),
        ("out_of_order", "candle_order_invalid"),
        ("wrong_identity", "instrument_identity_mismatch"),
        ("wrong_timeframe", "timeframe_mismatch"),
        ("short_close", "candle_close_boundary_invalid"),
    ],
)
def test_malformed_21_candle_suffix_fails_closed(mutation: str, reason: str) -> None:
    candles = list(make_candles())
    if mutation == "gap":
        candles[10] = replace(
            candles[10],
            open_time=candles[10].open_time + FIVE_MINUTES,
            close_time=candles[10].close_time + FIVE_MINUTES,
        )
    elif mutation == "duplicate":
        candles[10] = replace(
            candles[10],
            open_time=candles[9].open_time,
            close_time=candles[9].close_time,
        )
    elif mutation == "out_of_order":
        earlier_open = candles[8].open_time
        candles[10] = replace(
            candles[10],
            open_time=earlier_open,
            close_time=earlier_open + FIVE_MINUTES - timedelta(milliseconds=1),
        )
    elif mutation == "wrong_identity":
        candles[10] = replace(candles[10], instrument=make_instrument("OTHER/USDT"))
    elif mutation == "wrong_timeframe":
        candles[10] = replace(candles[10], timeframe="1m")
    elif mutation == "short_close":
        candles[20] = replace(
            candles[20],
            close_time=candles[20].close_time - timedelta(milliseconds=1),
        )

    feature_as_of = candles[-1].close_time
    with pytest.raises(QTFeatureValidationError, match=reason):
        build_qt_feature_row(
            tuple(candles),
            feature_as_of=feature_as_of,
            available_at=feature_as_of,
        )


def test_feature_as_of_must_be_timezone_aware_and_not_future() -> None:
    candles = make_candles()
    with pytest.raises(QTFeatureValidationError, match="feature_as_of_must_be_timezone_aware"):
        build_qt_feature_row(
            candles,
            feature_as_of=candles[-1].close_time.replace(tzinfo=None),
            available_at=candles[-1].close_time,
        )
    with pytest.raises(QTFeatureValidationError, match="feature_candle_not_yet_available"):
        build_qt_feature_row(
            candles,
            feature_as_of=candles[-1].close_time,
            available_at=candles[-1].close_time - timedelta(milliseconds=1),
        )


def test_rejects_an_instrument_outside_ordinary_binance_spot_scope() -> None:
    unsupported = make_instrument(exchange_id="kraken")
    with pytest.raises(QTFeatureValidationError, match="unsupported_instrument_identity"):
        build(make_candles(selected_instrument=unsupported))


def test_row_id_uses_exact_identity_and_cutoff_but_identity_is_not_a_feature() -> None:
    candles = make_candles()
    original = build(candles)
    other_instrument = make_instrument("OTHER/USDT")
    other_candles = tuple(
        replace(candle, instrument=other_instrument) for candle in candles
    )
    other = build(other_candles)

    assert original.instrument_identity != other.instrument_identity
    assert original.feature_row_id != other.feature_row_id
    assert original.raw_values == other.raw_values
    assert original.ordered_vector == other.ordered_vector

    payload = "\x1f".join(
        (*original.instrument_identity, "5m", original.feature_as_of.isoformat())
    )
    assert original.feature_row_id == sha256(payload.encode("utf-8")).hexdigest()


def test_zero_values_are_measured_not_missing_and_zero_volume_baseline_is_missing() -> None:
    flat_closes = (Decimal("100"),) * 21
    positive_baseline_volumes = (Decimal("100"),) * 20 + (Decimal("0"),)
    flat = make_candles(
        closes=flat_closes,
        volumes=positive_baseline_volumes,
        flat_ohlc=True,
    )
    row = build(flat)
    assert row.raw_values[:6] == (
        Decimal("0"),
        Decimal("0"),
        Decimal("0"),
        Decimal("0.5"),
        Decimal("0"),
        Decimal("0"),
    )
    assert row.raw_values[6] == Decimal("0")
    assert row.missingness_bits == (False,) * 7

    zero_baseline_volumes = (Decimal("0"),) * 20 + (Decimal("10"),)
    missing_volume = build(make_candles(volumes=zero_baseline_volumes))
    assert missing_volume.raw_values[6] is None
    assert missing_volume.missingness_bits == (False, False, False, False, False, False, True)
    assert missing_volume.ordered_vector[-1] == Decimal("1")


def test_qt_context_and_exact_identity_are_metadata_not_vector_columns() -> None:
    row = build(make_candles())
    assert row.q_t_context.eligible is True
    assert row.q_t_context.base_start == BASE + FIVE_MINUTES * 8
    assert row.q_t_context.base_end == BASE + FIVE_MINUTES * 20 - timedelta(milliseconds=1)
    assert len(row.feature_names) == 14
    assert "instrument_identity" not in row.feature_names
    assert "feature_as_of" not in row.feature_names
    assert "q_t_context" not in row.feature_names
    assert len(row.raw_values) == 7
    assert len(row.missingness_bits) == 7
