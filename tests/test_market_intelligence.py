"""Tests for the MARKET INTELLIGENCE primary module."""

import asyncio
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest

from crypto_trader.foundation import DomainValidationError, Instrument, MarketTicker
from crypto_trader.market_intelligence import (
    BinanceSpotAdapter,
    Candle,
    ExchangeAdapterError,
    ExchangeCapabilities,
    ExchangeRateLimitError,
    ExchangeAdapterRegistry,
    InsufficientMarketDataError,
    MarketContextEngine,
    MarketDataQualityValidator,
    MarketDataNormalizationError,
    MarketDataStoreError,
    MarketFeatureEngine,
    MarketIntelligenceConfig,
    MarketIntelligenceModule,
    OrderBookLevel,
    OrderBookSnapshot,
    SQLiteMarketDataStore,
    TrendRegime,
    UnsupportedInstrumentError,
    VolatilityRegime,
    _timeframe_duration,
)


def instrument() -> Instrument:
    return Instrument(
        exchange_id="binance",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
    )


def candle(index: int, close: str | None = None) -> Candle:
    price = Decimal(close) if close is not None else Decimal("100") + Decimal(index)
    opened = datetime(2025, 1, 1, tzinfo=UTC) + timedelta(minutes=index)
    return Candle(
        instrument=instrument(),
        timeframe="1m",
        open_time=opened,
        close_time=opened + timedelta(minutes=1) - timedelta(milliseconds=1),
        open=price - Decimal("0.5"),
        high=price + Decimal("1"),
        low=price - Decimal("1"),
        close=price,
        base_volume=Decimal("10") + Decimal(index),
        quote_volume=price * (Decimal("10") + Decimal(index)),
        trade_count=10 + index,
        taker_buy_base_volume=Decimal("5"),
    )


def test_timeframe_duration_parses_common_intervals() -> None:
    assert _timeframe_duration("5m") == timedelta(minutes=5)
    assert _timeframe_duration("1h") == timedelta(hours=1)
    assert _timeframe_duration("1d") == timedelta(days=1)


def test_timeframe_duration_rejects_invalid_input() -> None:
    with pytest.raises(ValueError):
        _timeframe_duration("five minutes")


def test_market_config_rejects_zero_request_rate() -> None:
    with pytest.raises(ValueError):
        MarketIntelligenceConfig(requests_per_second=0)


def test_binance_capabilities_are_spot_only_and_do_not_claim_shorting() -> None:
    adapter = BinanceSpotAdapter()
    assert adapter.capabilities.exchange_id == "binance"
    assert adapter.capabilities.product_types == ("spot",)
    assert instrument().supports_short is False


@pytest.mark.asyncio
async def test_binance_list_instruments_normalises_exchange_info() -> None:
    payload = {
        "symbols": [
            {
                "symbol": "BTCUSDT",
                "baseAsset": "BTC",
                "quoteAsset": "USDT",
                "status": "TRADING",
                "isSpotTradingAllowed": True,
                "filters": [
                    {"filterType": "LOT_SIZE", "minQty": "0.00001", "stepSize": "0.00001"},
                    {"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                    {"filterType": "MIN_NOTIONAL", "minNotional": "5"},
                ],
            },
            {
                "symbol": "OLDUSDT",
                "baseAsset": "OLD",
                "quoteAsset": "USDT",
                "status": "BREAK",
                "isSpotTradingAllowed": False,
                "filters": [],
            },
        ]
    }
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=payload)
        ),
    )
    adapter = BinanceSpotAdapter(client=client)
    found = await adapter.list_instruments("crypto")
    assert len(found) == 1
    assert found[0].symbol == "BTC/USDT"
    assert found[0].min_notional == Decimal("5")
    assert found[0].supports_short is False
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_binance_ticker_normalises_decimal_fields() -> None:
    payload = {
        "closeTime": 1735689600000,
        "lastPrice": "100.25",
        "bidPrice": "100.20",
        "askPrice": "100.30",
        "volume": "12.5",
        "quoteVolume": "1253.125",
    }
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
    )
    adapter = BinanceSpotAdapter(client=client)
    ticker = await adapter.get_ticker(instrument())
    assert ticker.last_price == Decimal("100.25")
    assert ticker.bid_price == Decimal("100.20")
    assert ticker.observed_at.tzinfo == UTC
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_binance_maps_http_errors_to_adapter_error() -> None:
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(lambda request: httpx.Response(400)),
    )
    adapter = BinanceSpotAdapter(
        config=MarketIntelligenceConfig(max_retries=0),
        client=client,
    )
    with pytest.raises(ExchangeAdapterError):
        await adapter.get_ticker(instrument())
    await adapter.close()
    await client.aclose()


def test_exchange_registry_selects_by_market_capabilities() -> None:
    class Adapter:
        exchange_id = "binance"

        @property
        def capabilities(self):
            from crypto_trader.market_intelligence import ExchangeCapabilities

            return ExchangeCapabilities(
                exchange_id="binance",
                market_types=("crypto",),
                product_types=("spot",),
                public_tickers=True,
                historical_ohlcv=True,
                order_book=True,
                websocket_tickers=True,
            )

        async def list_instruments(self, market_type=None):
            return ()

        async def get_ticker(self, selected):
            raise NotImplementedError

        async def get_ohlcv(self, selected, timeframe, start_time=None, end_time=None, limit=500):
            return ()

        async def get_order_book(self, selected, limit=20):
            raise NotImplementedError

        async def close(self):
            return None

    registry = ExchangeAdapterRegistry()
    registry.register(Adapter())
    assert registry.select(require_historical_ohlcv=True).exchange_id == "binance"
    with pytest.raises(ExchangeAdapterError):
        registry.select(market_type="equities")


def test_order_book_calculates_spread_and_imbalance() -> None:
    book = OrderBookSnapshot(
        instrument=instrument(),
        observed_at=datetime.now(UTC),
        bids=(OrderBookLevel(Decimal("99"), Decimal("10")),),
        asks=(OrderBookLevel(Decimal("101"), Decimal("5")),),
    )
    assert book.spread_percent > Decimal("1")
    assert book.quantity_imbalance == Decimal("1") / Decimal("3")


def test_quality_validator_detects_missing_intervals_and_duplicates() -> None:
    validator = MarketDataQualityValidator()
    candles = (candle(0), candle(1), candle(1), candle(4))
    report = validator.validate_candles(instrument(), "1m", candles)
    assert report.duplicate_timestamps == 1
    assert report.missing_intervals >= 2
    assert report.is_valid is False


def test_quality_validator_accepts_ordered_complete_series() -> None:
    report = MarketDataQualityValidator().validate_candles(
        instrument(), "1m", tuple(candle(index) for index in range(5))
    )
    assert report.is_valid is True
    assert report.score == Decimal("100")


def test_feature_engine_calculates_indicators_after_warmup() -> None:
    candles = tuple(candle(index) for index in range(25))
    features = MarketFeatureEngine().calculate(instrument(), "1m", candles)
    assert features.sma_5 is not None
    assert features.sma_20 is not None
    assert features.rsi_14 == Decimal("100")
    assert features.atr_14 is not None
    assert features.volume_ratio_20 is not None
    assert features.return_1 is not None


def test_feature_engine_rejects_empty_history() -> None:
    with pytest.raises(InsufficientMarketDataError):
        MarketFeatureEngine().calculate(instrument(), "1m", ())


def test_market_context_classifies_trend_and_volatility() -> None:
    candles = tuple(candle(index) for index in range(30))
    features = MarketFeatureEngine().calculate(instrument(), "1m", candles)
    context = MarketContextEngine().classify(features)
    assert context.trend_regime == TrendRegime.BULLISH
    assert context.volatility_regime in {
        VolatilityRegime.LOW,
        VolatilityRegime.NORMAL,
        VolatilityRegime.HIGH,
        VolatilityRegime.UNKNOWN,
    }


@pytest.mark.asyncio
async def test_sqlite_store_round_trips_ticker_and_candles() -> None:
    store = SQLiteMarketDataStore(":memory:")
    selected = instrument()
    ticker = MarketTicker(
        instrument=selected,
        observed_at=datetime.now(UTC),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    await store.save_ticker(ticker)
    restored = await store.get_latest_ticker(selected)
    assert restored is not None
    assert restored.last_price == Decimal("100")

    candles = (candle(0), candle(1))
    await store.save_candles(candles)
    loaded = await store.get_candles(selected, "1m")
    assert len(loaded) == 2
    assert loaded[0].open == candles[0].open
    await store.close()


@pytest.mark.asyncio
async def test_sqlite_store_rejects_use_after_close() -> None:
    store = SQLiteMarketDataStore(":memory:")
    await store.close()
    with pytest.raises(MarketDataStoreError):
        await store.get_latest_ticker(instrument())


def test_market_intelligence_default_quote_currency_is_usdt() -> None:
    from crypto_trader.foundation import AppSettings

    module = MarketIntelligenceModule(
        settings=AppSettings.from_env({}),
        config=MarketIntelligenceConfig(sqlite_database_path=":memory:"),
    )
    assert module.settings.default_quote_currency == "USDT"
    assert module.registry.exchange_ids == ("binance",)
