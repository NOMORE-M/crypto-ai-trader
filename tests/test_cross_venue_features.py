"""Tests for point-in-time research features from cross-venue history."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from crypto_trader.asset_identity import (
    AssetIdentityRegistry,
    AssetInstrumentAlias,
    CanonicalAsset,
)
from crypto_trader.cross_venue_features import (
    CrossVenueFeatureConfig,
    CrossVenuePointInTimeFeatureCalculator,
)
from crypto_trader.cross_venue_history import VenueHistorySlice
from crypto_trader.foundation import DomainValidationError, Instrument
from crypto_trader.market_intelligence import Candle


def ts(value: str) -> datetime:
    return datetime.fromisoformat(value).replace(tzinfo=UTC)


def instrument(
    exchange: str,
    symbol: str,
    base: str,
    *,
    quote: str = "USDT",
    product: str = "spot",
) -> Instrument:
    return Instrument(
        exchange_id=exchange,
        symbol=symbol,
        base_asset=base,
        quote_asset=quote,
        product_type=product,
        supports_long=True,
        supports_short=False,
    )


def asset() -> CanonicalAsset:
    return CanonicalAsset(
        asset_id="asset:bitcoin",
        display_name="Bitcoin",
        identity_reference="native:bitcoin",
        identity_method="native_asset",
        verified_at=ts("2026-12-14T00:00:00"),
        evidence_url="https://example.org/bitcoin",
    )


def alias(
    selected: Instrument,
    *,
    valid_from: datetime | None = None,
    valid_until: datetime | None = None,
) -> AssetInstrumentAlias:
    return AssetInstrumentAlias(
        canonical_asset_id="asset:bitcoin",
        instrument=selected,
        valid_from=valid_from or ts("2026-01-01T00:00:00"),
        valid_until=valid_until,
        evidence_url="https://example.org/exchange/identity",
        identity_method="official_listing",
        verified_at=ts("2026-12-14T00:00:00"),
    )


def make_registry(
    instruments: tuple[Instrument, ...],
) -> AssetIdentityRegistry:
    return AssetIdentityRegistry(
        assets=(asset(),),
        aliases=tuple(alias(item) for item in instruments),
    )


def make_candles(
    selected: Instrument,
    *,
    start: datetime | None = None,
    count: int = 20,
    price_start: Decimal = Decimal("100"),
    price_step: Decimal = Decimal("1"),
    volume_start: Decimal = Decimal("1000"),
    volume_step: Decimal = Decimal("10"),
) -> tuple[Candle, ...]:
    start_time = start if start is not None else ts("2026-01-01T00:00:00")
    result = []
    for index in range(count):
        open_time = start_time + timedelta(minutes=5 * index)
        price = price_start + price_step * index
        volume = volume_start + volume_step * index
        result.append(
            Candle(
                instrument=selected,
                timeframe="5m",
                open_time=open_time,
                close_time=open_time + timedelta(minutes=5) - timedelta(milliseconds=1),
                open=price,
                high=price + Decimal("1"),
                low=price - Decimal("1"),
                close=price,
                base_volume=Decimal("1"),
                quote_volume=volume,
            )
        )
    return tuple(result)


def history_slice(
    selected: Instrument,
    selected_alias: AssetInstrumentAlias,
    candles: tuple[Candle, ...],
    *,
    retrieved_at: datetime | None = None,
) -> VenueHistorySlice:
    retrieval_time = (
        retrieved_at
        if retrieved_at is not None
        else ts("2026-01-01T02:00:00")
    )
    requested_start = (
        candles[0].open_time
        if candles
        else selected_alias.valid_from
    )
    requested_end = (
        candles[-1].close_time + timedelta(milliseconds=1)
        if candles
        else retrieval_time
    )
    return VenueHistorySlice(
        canonical_asset_id="asset:bitcoin",
        alias=selected_alias,
        requested_start=requested_start,
        requested_end=requested_end,
        retrieved_at=retrieval_time,
        candles=candles,
    )


def primary() -> Instrument:
    return instrument("binance", "BTC/USDT", "BTC")


def test_calculator_aggregates_only_fresh_verified_spot_venues() -> None:
    bybit = instrument("bybit", "BTCUSDT", "BTC")
    okx = instrument("okx", "BTC-USDT", "BTC")
    registry = make_registry((primary(), bybit, okx))
    bybit_candles = make_candles(bybit, price_start=Decimal("100"))
    okx_candles = make_candles(
        okx,
        price_start=Decimal("101"),
        price_step=Decimal("0.5"),
        volume_start=Decimal("2000"),
        volume_step=Decimal("20"),
    )
    retrieved = ts("2026-01-01T02:00:00")
    histories = (
        history_slice(bybit, alias(bybit), bybit_candles, retrieved_at=retrieved),
        history_slice(okx, alias(okx), okx_candles, retrieved_at=retrieved),
    )
    calculator = CrossVenuePointInTimeFeatureCalculator(registry)
    as_of = ts("2026-01-01T01:40:00")

    features = calculator.calculate(primary(), as_of, histories)

    assert features["cross_venue.configured_venue_count"] == Decimal("2")
    assert features["cross_venue.fresh_venue_count"] == Decimal("2")
    assert features["cross_venue.coverage_ratio"] == Decimal("1")
    assert features["cross_venue.median_price_return_short"] is not None
    assert features["cross_venue.median_price_return_long"] is not None
    assert features["cross_venue.median_quote_volume_ratio"] is not None
    assert features["cross_venue.price_dispersion_bps"] is not None
    assert features["cross_venue.mean_source_age_seconds"] is not None


def test_calculator_does_not_use_candles_before_publication_lag() -> None:
    bybit = instrument("bybit", "BTCUSDT", "BTC")
    registry = make_registry((primary(), bybit))
    candles = make_candles(bybit)
    selected_alias = alias(bybit)
    history = history_slice(
        bybit,
        selected_alias,
        candles,
        retrieved_at=ts("2026-01-01T02:00:00"),
    )
    calculator = CrossVenuePointInTimeFeatureCalculator(
        registry,
        CrossVenueFeatureConfig(
            publication_lag=timedelta(minutes=1),
            maximum_source_age=timedelta(hours=1),
        ),
    )
    latest_close = candles[-1].close_time
    as_of = latest_close + timedelta(seconds=30)

    features = calculator.calculate(primary(), as_of, (history,))

    eligible_latest = candles[-2]
    expected = eligible_latest.close / candles[-5].close - Decimal("1")
    assert features["cross_venue.configured_venue_count"] == Decimal("1")
    assert features["cross_venue.fresh_venue_count"] == Decimal("1")
    assert features["cross_venue.median_price_return_short"] == expected
    assert features["cross_venue.price_dispersion_bps"] is None
    assert features["cross_venue.mean_source_age_seconds"] is not None


def test_calculator_excludes_stale_sources_but_reports_coverage() -> None:
    bybit = instrument("bybit", "BTCUSDT", "BTC")
    registry = make_registry((primary(), bybit))
    candles = make_candles(bybit)
    history = history_slice(
        bybit,
        alias(bybit),
        candles,
        retrieved_at=ts("2026-01-01T02:00:00"),
    )
    calculator = CrossVenuePointInTimeFeatureCalculator(
        registry,
        CrossVenueFeatureConfig(maximum_source_age=timedelta(minutes=2)),
    )

    features = calculator.calculate(
        primary(),
        ts("2026-01-01T02:00:00"),
        (history,),
    )

    assert features["cross_venue.configured_venue_count"] == Decimal("1")
    assert features["cross_venue.fresh_venue_count"] == Decimal("0")
    assert features["cross_venue.coverage_ratio"] == Decimal("0")
    assert features["cross_venue.median_price_return_short"] is None


def test_calculator_excludes_future_candles() -> None:
    bybit = instrument("bybit", "BTCUSDT", "BTC")
    registry = make_registry((primary(), bybit))
    candles = make_candles(bybit, count=20)
    history = history_slice(
        bybit,
        alias(bybit),
        candles,
        retrieved_at=ts("2026-01-01T02:00:00"),
    )
    calculator = CrossVenuePointInTimeFeatureCalculator(
        registry,
        CrossVenueFeatureConfig(
            publication_lag=timedelta(0),
            maximum_source_age=timedelta(hours=2),
        ),
    )
    as_of = candles[-2].close_time

    features = calculator.calculate(primary(), as_of, (history,))

    assert features["cross_venue.fresh_venue_count"] == Decimal("1")
    assert features["cross_venue.median_price_return_short"] is not None
    expected = candles[-2].close / candles[-5].close - Decimal("1")
    assert features["cross_venue.median_price_return_short"] == expected


def test_calculator_does_not_stitch_return_across_a_missing_candle() -> None:
    bybit = instrument("bybit", "BTCUSDT", "BTC")
    registry = make_registry((primary(), bybit))
    candles = make_candles(bybit)
    broken = candles[:15] + candles[16:]
    history = history_slice(
        bybit,
        alias(bybit),
        broken,
        retrieved_at=ts("2026-01-01T02:00:00"),
    )
    calculator = CrossVenuePointInTimeFeatureCalculator(
        registry,
        CrossVenueFeatureConfig(
            publication_lag=timedelta(0),
            maximum_source_age=timedelta(hours=1),
        ),
    )

    features = calculator.calculate(
        primary(),
        candles[-1].close_time,
        (history,),
    )

    assert features["cross_venue.fresh_venue_count"] == Decimal("1")
    assert features["cross_venue.median_price_return_short"] is not None
    assert features["cross_venue.median_price_return_long"] is None


def test_calculator_excludes_wrong_quote_and_derivative_sources() -> None:
    bybit = instrument("bybit", "BTCUSDT", "BTC")
    wrong_quote = instrument(
        "kucoin",
        "BTC-USDC",
        "BTC",
        quote="USDC",
    )
    linear = instrument(
        "okx",
        "BTC-USDT-SWAP",
        "BTC",
        product="linear",
    )
    registry = make_registry((primary(), bybit, wrong_quote, linear))
    valid = history_slice(
        bybit,
        alias(bybit),
        make_candles(bybit),
    )
    wrong_quote_history = history_slice(
        wrong_quote,
        alias(wrong_quote),
        make_candles(wrong_quote),
    )
    linear_history = history_slice(
        linear,
        alias(linear),
        make_candles(linear),
    )

    calculator = CrossVenuePointInTimeFeatureCalculator(registry)
    features = calculator.calculate(
        primary(),
        ts("2026-01-01T01:40:00"),
        (valid, wrong_quote_history, linear_history),
    )

    assert features["cross_venue.configured_venue_count"] == Decimal("1")
    assert features["cross_venue.fresh_venue_count"] == Decimal("1")


def test_calculator_uses_alias_active_at_historical_feature_time() -> None:
    old_bybit = instrument("bybit", "OLD/USDT", "OLD")
    new_bybit = instrument("bybit", "NEW/USDT", "NEW")
    primary_instrument = primary()
    old_alias = alias(
        old_bybit,
        valid_from=ts("2026-01-01T00:00:00"),
        valid_until=ts("2026-01-01T00:30:00"),
    )
    registry = AssetIdentityRegistry(
        assets=(asset(),),
        aliases=(
            alias(primary_instrument),
            old_alias,
            alias(
                new_bybit,
                valid_from=ts("2026-01-01T00:45:00"),
            ),
        ),
    )
    old_history = history_slice(
        old_bybit,
        old_alias,
        make_candles(old_bybit, count=6),
    )

    calculator = CrossVenuePointInTimeFeatureCalculator(registry)
    features = calculator.calculate(
        primary_instrument,
        ts("2026-01-01T00:35:00"),
        (old_history,),
    )

    assert features["cross_venue.configured_venue_count"] == Decimal("0")
    assert features["cross_venue.fresh_venue_count"] == Decimal("0")


def test_unresolved_primary_asset_returns_missing_external_features() -> None:
    registry = make_registry(())
    calculator = CrossVenuePointInTimeFeatureCalculator(registry)

    features = calculator.calculate(
        primary(),
        ts("2026-01-01T01:00:00"),
        (),
    )

    assert features["cross_venue.configured_venue_count"] == Decimal("0")
    assert features["cross_venue.fresh_venue_count"] == Decimal("0")
    assert features["cross_venue.coverage_ratio"] is None
    assert features["cross_venue.median_price_return_short"] is None


def test_duplicate_source_venue_instruments_fail_closed() -> None:
    bybit_a = instrument("bybit", "BTCUSDT", "BTC")
    bybit_b = instrument("bybit", "XBTUSDT", "BTC")
    registry = make_registry((primary(), bybit_a, bybit_b))
    histories = (
        history_slice(bybit_a, alias(bybit_a), make_candles(bybit_a)),
        history_slice(bybit_b, alias(bybit_b), make_candles(bybit_b)),
    )
    calculator = CrossVenuePointInTimeFeatureCalculator(registry)

    with pytest.raises(DomainValidationError, match="Multiple active Spot instruments"):
        calculator.calculate(
            primary(),
            ts("2026-01-01T01:40:00"),
            histories,
        )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"publication_lag": timedelta(seconds=-1)},
        {"maximum_source_age": timedelta(0)},
        {"short_return_bars": 0},
        {"long_return_bars": 1},
        {"volume_lookback_bars": True},
        {"maximum_cross_venue_skew": timedelta(seconds=-1)},
    ],
)
def test_invalid_feature_config_is_rejected(kwargs: dict[str, object]) -> None:
    with pytest.raises(DomainValidationError):
        CrossVenueFeatureConfig(**kwargs)  # type: ignore[arg-type]


def test_calculator_rejects_naive_as_of_timestamp() -> None:
    bybit = instrument("bybit", "BTCUSDT", "BTC")
    calculator = CrossVenuePointInTimeFeatureCalculator(
        make_registry((primary(), bybit))
    )

    with pytest.raises(DomainValidationError, match="timezone-aware"):
        calculator.calculate(primary(), datetime(2026, 1, 1), ())



def test_active_alias_without_a_history_slice_counts_as_missing_coverage() -> None:
    bybit = instrument("bybit", "BTCUSDT", "BTC")
    okx = instrument("okx", "BTC-USDT", "BTC")
    registry = make_registry((primary(), bybit, okx))
    bybit_history = history_slice(
        bybit,
        alias(bybit),
        make_candles(bybit),
    )
    calculator = CrossVenuePointInTimeFeatureCalculator(registry)

    features = calculator.calculate(
        primary(),
        ts("2026-01-01T01:40:00"),
        (bybit_history,),
    )

    assert features["cross_venue.configured_venue_count"] == Decimal("2")
    assert features["cross_venue.fresh_venue_count"] == Decimal("1")
    assert features["cross_venue.coverage_ratio"] == Decimal("0.5")



def test_cross_venue_price_dispersion_requires_synchronous_sources() -> None:
    bybit = instrument("bybit", "BTCUSDT", "BTC")
    okx = instrument("okx", "BTC-USDT", "BTC")
    registry = make_registry((primary(), bybit, okx))
    bybit_history = history_slice(
        bybit,
        alias(bybit),
        make_candles(bybit, start=ts("2026-01-01T00:00:00")),
    )
    okx_history = history_slice(
        okx,
        alias(okx),
        make_candles(okx, start=ts("2026-01-01T00:05:00")),
    )
    calculator = CrossVenuePointInTimeFeatureCalculator(
        registry,
        CrossVenueFeatureConfig(
            publication_lag=timedelta(0),
            maximum_source_age=timedelta(hours=1),
        ),
    )

    features = calculator.calculate(
        primary(),
        ts("2026-01-01T02:00:00"),
        (bybit_history, okx_history),
    )

    assert features["cross_venue.fresh_venue_count"] == Decimal("2")
    assert features["cross_venue.synchronous_venue_count"] == Decimal("1")
    assert features["cross_venue.price_dispersion_bps"] is None
    expected_okx_return = (
        okx_history.candles[-1].close
        / okx_history.candles[-4].close
        - Decimal("1")
    )
    assert features["cross_venue.median_price_return_short"] == expected_okx_return


def test_active_venue_without_a_history_slice_is_missing_coverage() -> None:
    bybit = instrument("bybit", "BTCUSDT", "BTC")
    registry = make_registry((primary(), bybit))
    calculator = CrossVenuePointInTimeFeatureCalculator(registry)

    features = calculator.calculate(
        primary(),
        ts("2026-01-01T01:00:00"),
        (),
    )

    assert features["cross_venue.configured_venue_count"] == Decimal("1")
    assert features["cross_venue.fresh_venue_count"] == Decimal("0")
    assert features["cross_venue.coverage_ratio"] == Decimal("0")
