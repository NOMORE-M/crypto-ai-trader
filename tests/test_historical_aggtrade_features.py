"""End-to-end feature contract tests for archive-imported Spot aggTrades."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from crypto_trader.foundation import Instrument, MarketObservation
from crypto_trader.market_intelligence import (
    Candle,
    MarketFeatureEngine,
    SpotMicrostructureFeatureProvider,
)


def _instrument() -> Instrument:
    return Instrument(
        exchange_id="binance",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
        is_active=True,
    )


def test_historical_aggtrade_observations_feed_five_minute_flow_without_spread() -> None:
    selected = _instrument()
    opened = datetime(2025, 1, 1, tzinfo=UTC)
    latest = Candle(
        instrument=selected,
        timeframe="5m",
        open_time=opened,
        close_time=opened + timedelta(minutes=5) - timedelta(milliseconds=1),
        open=Decimal("100"),
        high=Decimal("102"),
        low=Decimal("99"),
        close=Decimal("101"),
        base_volume=Decimal("3"),
        quote_volume=Decimal("301"),
        trade_count=5,
        taker_buy_base_volume=Decimal("1"),
        taker_buy_quote_volume=Decimal("101"),
    )
    bucket_start_ms = 1735689600000
    historical_instrument = replace(
        selected,
        is_active=False,
        min_quantity=Decimal("0.001"),
        min_notional=Decimal("5"),
    )
    observation = MarketObservation(
        source_id="binance-spot",
        dataset="spot_microstructure_5m",
        observed_at=latest.close_time,
        payload={
            "bucket_start_ms": bucket_start_ms,
            "timeframe": "5m",
            "bucket_complete": True,
            "buyer_base_volume": "1",
            "seller_base_volume": "2",
            "buyer_quote_volume": "101",
            "seller_quote_volume": "200",
            "aggregate_trade_count": 2,
            "trade_count": 5,
            "last_price": "101",
            "last_aggregate_trade_id": 6,
            "last_trade_time_ms": bucket_start_ms + 120_000,
            "best_bid": None,
            "best_ask": None,
            "bid_quantity": None,
            "ask_quantity": None,
            "quote_observed_at_ms": None,
        },
        instrument=historical_instrument,
        schema_version=1,
        external_id=f"archive-aggTrades:BTCUSDT:{bucket_start_ms}",
    )

    features = MarketFeatureEngine(
        providers=(SpotMicrostructureFeatureProvider(),)
    ).calculate(
        selected,
        "5m",
        (latest,),
        observations=(observation,),
    )

    assert features.additional_features["spot_flow.microstructure_coverage_1_bars"] == 1
    assert (
        features.additional_features["spot_flow.microstructure_quote_imbalance_1_bars"]
        == Decimal("-99") / Decimal("301")
    )
    assert (
        features.additional_features["spot_flow.microstructure_trade_count_1_bars"]
        == Decimal("5")
    )
    assert features.additional_features["spot_flow.spread_percent"] is None
