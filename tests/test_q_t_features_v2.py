from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from crypto_trader.foundation import Instrument
from crypto_trader.market_intelligence import Candle
from crypto_trader.q_t_features_v2 import (
    QT_FEATURE_V2_CANDIDATE_SCHEMA_ID,
    QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION,
    QT_V2_CONTINUOUS_FEATURE_NAMES,
    QT_V2_MISSINGNESS_FEATURE_NAMES,
    QT_V2_VECTOR_FEATURE_NAMES,
    QTFeatureV2CandidateBundle,
    QTMicrostructureObservation,
    build_qt_v2_candidate_bundle,
)

BASE = datetime(2026, 1, 1, tzinfo=UTC)
FIVE_MINUTES = timedelta(minutes=5)
ONE_MILLISECOND = timedelta(milliseconds=1)


def make_instrument(symbol: str = "TEST/USDT") -> Instrument:
    return Instrument(
        exchange_id="binance",
        symbol=symbol,
        base_asset=symbol.split("/", maxsplit=1)[0],
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
    )


def make_candles(*, selected_instrument: Instrument | None = None) -> tuple[Candle, ...]:
    instrument = selected_instrument or make_instrument()
    candles: list[Candle] = []
    for index in range(21):
        opened = BASE + FIVE_MINUTES * index
        if index < 8:
            open_price = Decimal("100")
            high = Decimal("100.5")
            low = Decimal("99.5")
            close = Decimal("100")
        elif index < 20:
            open_price = Decimal("100.25")
            high = Decimal("100.5")
            low = Decimal("100")
            close = Decimal("100.25")
        else:
            open_price = Decimal("100.3")
            high = Decimal("100.6")
            low = Decimal("100.2")
            close = Decimal("100.5")
        candles.append(
            Candle(
                instrument=instrument,
                timeframe="5m",
                open_time=opened,
                close_time=opened + FIVE_MINUTES - ONE_MILLISECOND,
                open=open_price,
                high=high,
                low=low,
                close=close,
                base_volume=Decimal("100"),
            )
        )
    return tuple(candles)


def build(
    candles: tuple[Candle, ...],
    *,
    observation: QTMicrostructureObservation | None = None,
    available_at: datetime | None = None,
) -> QTFeatureV2CandidateBundle:
    feature_as_of = candles[20].close_time
    return build_qt_v2_candidate_bundle(
        candles,
        feature_as_of=feature_as_of,
        available_at=available_at or feature_as_of + timedelta(seconds=1),
        microstructure_observation=observation,
    )


def make_observation(
    candles: tuple[Candle, ...],
    *,
    instrument: Instrument | None = None,
    timeframe: str = "5m",
    candle_open_time: datetime | None = None,
    received_at: datetime | None = None,
    available_at: datetime | None = None,
    quote_volume: Decimal | None = Decimal("200"),
    taker_buy_quote_volume: Decimal | None = Decimal("150"),
    trade_count: int | None = 25,
) -> QTMicrostructureObservation:
    feature = candles[20]
    received = received_at or feature.close_time + timedelta(milliseconds=200)
    available = available_at or feature.close_time + timedelta(milliseconds=400)
    return QTMicrostructureObservation(
        instrument=instrument or feature.instrument,
        timeframe=timeframe,
        candle_open_time=candle_open_time or feature.open_time,
        received_at=received,
        available_at=available,
        quote_volume=quote_volume,
        taker_buy_quote_volume=taker_buy_quote_volume,
        trade_count=trade_count,
    )


def test_candidate_bundle_uses_hand_computed_formulas_and_separate_schema() -> None:
    candles = make_candles()
    observation = make_observation(candles)

    bundle = build(candles, observation=observation)

    expected_base_width = Decimal("0.5") / Decimal("100")
    typical_normalised_true_range = Decimal("0.5") / Decimal("100.25")
    expected_base_range_ratio = expected_base_width / typical_normalised_true_range

    assert bundle.raw_values == (
        Decimal("0.5"),
        Decimal("0.75"),
        expected_base_range_ratio,
    )
    assert bundle.missingness_bits == (False, False, False)
    assert bundle.missing_reasons == (None, None, None)
    assert bundle.ordered_vector == (
        *bundle.raw_values,
        Decimal("0"),
        Decimal("0"),
        Decimal("0"),
    )
    assert bundle.feature_names == QT_V2_VECTOR_FEATURE_NAMES
    assert bundle.schema_id == QT_FEATURE_V2_CANDIDATE_SCHEMA_ID
    assert bundle.schema_version == QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION
    assert bundle.feature_names[:3] == QT_V2_CONTINUOUS_FEATURE_NAMES
    assert bundle.feature_names[3:] == QT_V2_MISSINGNESS_FEATURE_NAMES
    assert QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION == 2
    assert QT_FEATURE_V2_CANDIDATE_SCHEMA_ID == "q_t_feature_v2_candidates_v1"
    assert bundle.microstructure.trade_count == 25
    assert bundle.microstructure.received_at == observation.received_at
    assert bundle.microstructure.available_at == observation.available_at
    assert bundle.feature_candle_open_time == candles[20].open_time


@pytest.mark.parametrize(
    ("taker_buy_quote_volume", "expected"),
    [
        (Decimal("0"), Decimal("-1")),
        (Decimal("50"), Decimal("0")),
        (Decimal("100"), Decimal("1")),
    ],
)
def test_taker_buy_quote_imbalance_inclusive_bounds(
    taker_buy_quote_volume: Decimal,
    expected: Decimal,
) -> None:
    candles = make_candles()
    observation = make_observation(
        candles,
        quote_volume=Decimal("100"),
        taker_buy_quote_volume=taker_buy_quote_volume,
    )

    bundle = build(candles, observation=observation)

    assert bundle.raw_values[0] == expected
    assert bundle.missingness_bits[0] is False


@pytest.mark.parametrize(
    ("quote_volume", "taker_buy_quote_volume", "reason"),
    [
        (None, Decimal("10"), "quote_volume_missing"),
        (Decimal("100"), None, "taker_buy_quote_volume_missing"),
        (Decimal("0"), Decimal("0"), "quote_volume_not_positive"),
        (Decimal("100"), Decimal("-1"), "taker_buy_quote_volume_out_of_range"),
        (Decimal("100"), Decimal("101"), "taker_buy_quote_volume_out_of_range"),
        (Decimal("NaN"), Decimal("0"), "quote_volume_invalid"),
    ],
)
def test_missing_or_invalid_optional_quote_inputs_are_explicitly_missing(
    quote_volume: Decimal | None,
    taker_buy_quote_volume: Decimal | None,
    reason: str,
) -> None:
    candles = make_candles()
    observation = make_observation(
        candles,
        quote_volume=quote_volume,
        taker_buy_quote_volume=taker_buy_quote_volume,
    )

    bundle = build(candles, observation=observation)

    assert bundle.raw_values[0] is None
    assert bundle.missingness_bits[0] is True
    assert bundle.missing_reasons[0] == reason
    assert bundle.microstructure.quote_imbalance_missing_reason == reason
    assert bundle.raw_values[1] == Decimal("0.75")
    assert bundle.raw_values[2] is not None


def test_missing_observation_does_not_fabricate_a_zero_imbalance() -> None:
    bundle = build(make_candles())

    assert bundle.raw_values[0] is None
    assert bundle.missingness_bits[0] is True
    assert bundle.missing_reasons[0] == "microstructure_observation_missing"
    assert bundle.microstructure.observation_present is False
    assert bundle.microstructure.trade_count_missing_reason == (
        "microstructure_observation_missing"
    )


def test_trade_count_is_preserved_as_metadata_not_added_to_candidate_vector() -> None:
    candles = make_candles()
    observation = make_observation(candles, trade_count=None)

    bundle = build(candles, observation=observation)

    assert bundle.raw_values[0] == Decimal("0.5")
    assert bundle.microstructure.trade_count is None
    assert bundle.microstructure.trade_count_missing_reason == "trade_count_missing"
    assert len(bundle.raw_values) == 3
    assert "trade_count" not in bundle.feature_names



def test_invalid_trade_count_is_retained_as_missing_metadata_only() -> None:
    candles = make_candles()
    observation = make_observation(candles, trade_count=-1)

    bundle = build(candles, observation=observation)

    assert bundle.raw_values[0] == Decimal("0.5")
    assert bundle.microstructure.trade_count == -1
    assert bundle.microstructure.trade_count_missing_reason == "trade_count_invalid"
    assert len(bundle.raw_values) == 3

def test_flat_feature_candle_has_missing_close_location() -> None:
    candles = list(make_candles())
    candles[20] = replace(
        candles[20],
        open=Decimal("100.5"),
        high=Decimal("100.5"),
        low=Decimal("100.5"),
        close=Decimal("100.5"),
    )

    bundle = build(tuple(candles), observation=make_observation(tuple(candles)))

    assert bundle.raw_values[1] is None
    assert bundle.missingness_bits[1] is True
    assert bundle.missing_reasons[1] == "flat_feature_candle"


def test_zero_median_within_base_true_range_is_missing_not_zero() -> None:
    candles = list(make_candles())
    for index in range(8, 20):
        candles[index] = replace(
            candles[index],
            open=Decimal("100"),
            high=Decimal("100"),
            low=Decimal("100"),
            close=Decimal("100"),
        )

    bundle = build(tuple(candles))

    assert bundle.raw_values[2] is None
    assert bundle.missingness_bits[2] is True
    assert bundle.missing_reasons[2] == "zero_median_within_base_true_range"


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("instrument", "microstructure_instrument_identity_mismatch"),
        ("timeframe", "microstructure_timeframe_mismatch"),
        ("candle_open_time", "microstructure_candle_open_time_mismatch"),
    ],
)
def test_wrong_microstructure_identity_timeframe_or_candle_is_excluded(
    case: str,
    reason: str,
) -> None:
    candles = make_candles()
    if case == "instrument":
        observation = make_observation(candles, instrument=make_instrument("OTHER/USDT"))
    elif case == "timeframe":
        observation = make_observation(candles, timeframe="1m")
    else:
        observation = make_observation(
            candles,
            candle_open_time=BASE + FIVE_MINUTES * 19,
        )

    bundle = build(candles, observation=observation)

    assert bundle.raw_values[0] is None
    assert bundle.missingness_bits[0] is True
    assert bundle.missing_reasons[0] == reason
    assert bundle.microstructure.exclusion_reason == reason
    assert bundle.microstructure.trade_count_missing_reason == reason


def test_future_receive_timestamp_is_excluded_from_feature_row() -> None:
    candles = make_candles()
    feature_as_of = candles[20].close_time
    row_available_at = feature_as_of + timedelta(seconds=1)
    observation = make_observation(
        candles,
        received_at=row_available_at + timedelta(milliseconds=1),
        available_at=row_available_at + timedelta(milliseconds=2),
    )

    bundle = build(
        candles,
        observation=observation,
        available_at=row_available_at,
    )

    assert bundle.raw_values[0] is None
    assert bundle.missing_reasons[0] == "microstructure_future_receive_time"
    assert bundle.microstructure.exclusion_reason == "microstructure_future_receive_time"


def test_future_availability_timestamp_is_excluded_from_feature_row() -> None:
    candles = make_candles()
    feature_as_of = candles[20].close_time
    row_available_at = feature_as_of + timedelta(seconds=1)
    observation = make_observation(
        candles,
        received_at=feature_as_of + timedelta(milliseconds=100),
        available_at=row_available_at + timedelta(milliseconds=1),
    )

    bundle = build(
        candles,
        observation=observation,
        available_at=row_available_at,
    )

    assert bundle.raw_values[0] is None
    assert bundle.missing_reasons[0] == "microstructure_future_availability_time"



@pytest.mark.parametrize(
    ("received_at", "available_at", "reason"),
    [
        (
            BASE + FIVE_MINUTES * 21 - timedelta(milliseconds=2),
            BASE + FIVE_MINUTES * 21 + timedelta(milliseconds=100),
            "microstructure_received_before_feature_close",
        ),
        (
            BASE + FIVE_MINUTES * 21 + timedelta(milliseconds=500),
            BASE + FIVE_MINUTES * 21 + timedelta(milliseconds=100),
            "microstructure_available_before_receive",
        ),
        (
            datetime(2026, 1, 1, 1, 40, 1),
            BASE + FIVE_MINUTES * 20 + timedelta(seconds=2),
            "microstructure_received_at_must_be_timezone_aware",
        ),
    ],
)
def test_invalid_microstructure_timestamp_order_or_timezone_is_excluded(
    received_at: datetime,
    available_at: datetime,
    reason: str,
) -> None:
    candles = make_candles()
    observation = make_observation(
        candles,
        received_at=received_at,
        available_at=available_at,
    )

    bundle = build(candles, observation=observation)

    assert bundle.raw_values[0] is None
    assert bundle.missing_reasons[0] == reason
    assert bundle.microstructure.exclusion_reason == reason


def test_valid_non_utc_microstructure_timestamps_are_normalised_to_utc() -> None:
    candles = make_candles()
    local_zone = timezone(timedelta(hours=2))
    feature = candles[20]
    observation = make_observation(
        candles,
        candle_open_time=feature.open_time.astimezone(local_zone),
        received_at=(feature.close_time + timedelta(milliseconds=200)).astimezone(
            local_zone
        ),
        available_at=(feature.close_time + timedelta(milliseconds=400)).astimezone(
            local_zone
        ),
    )

    bundle = build(candles, observation=observation)

    assert bundle.raw_values[0] == Decimal("0.5")
    assert bundle.microstructure.candle_open_time == feature.open_time
    assert bundle.microstructure.received_at == (
        feature.close_time + timedelta(milliseconds=200)
    )
    assert bundle.microstructure.available_at == (
        feature.close_time + timedelta(milliseconds=400)
    )
    assert bundle.microstructure.received_at is not None
    assert bundle.microstructure.received_at.tzinfo is UTC


def test_base_range_uses_only_the_twelve_pre_feature_candles() -> None:
    candles = list(make_candles())
    candles[7] = replace(
        candles[7],
        high=Decimal("200"),
        low=Decimal("50"),
    )
    candles[8] = replace(
        candles[8],
        open=Decimal("100.1"),
        high=Decimal("100.2"),
        low=Decimal("99.9"),
        close=Decimal("100.1"),
    )
    candles[19] = replace(candles[19], high=Decimal("100.6"))
    candles[20] = replace(
        candles[20],
        high=Decimal("150"),
        low=Decimal("100"),
    )
    selected = tuple(candles)

    bundle = build(selected)

    expected_width = (Decimal("100.6") - Decimal("99.9")) / Decimal("99.9")
    expected_median_true_range = Decimal("0.5") / Decimal("100.25")
    assert bundle.q_t_context.base_start == selected[8].open_time
    assert bundle.q_t_context.base_end == selected[19].close_time
    assert bundle.q_t_context.base_low == Decimal("99.9")
    assert bundle.q_t_context.base_high == Decimal("100.6")
    assert bundle.raw_values[2] == expected_width / expected_median_true_range


def test_appending_future_candles_does_not_change_candidate_bundle() -> None:
    candles = make_candles()
    original = build(candles, observation=make_observation(candles))
    next_open = candles[-1].open_time + FIVE_MINUTES
    future = Candle(
        instrument=candles[-1].instrument,
        timeframe="5m",
        open_time=next_open,
        close_time=next_open + FIVE_MINUTES - ONE_MILLISECOND,
        open=Decimal("100.5"),
        high=Decimal("101"),
        low=Decimal("100"),
        close=Decimal("100.8"),
        base_volume=Decimal("500"),
    )

    extended = build(candles + (future,), observation=make_observation(candles))

    assert extended == original
