"""Tests for the MARKET INTELLIGENCE primary module."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from crypto_trader.foundation import (
    DomainValidationError,
    Instrument,
    MarketDataProvenance,
    MarketTicker,
    RawMarketDataEvent,
)
from crypto_trader.market_intelligence import (
    AsyncRequestPacer,
    BinanceSpotAdapter,
    Candle,
    ExchangeAdapterError,
    ExchangeAdapterRegistry,
    ExchangeCapabilities,
    ExchangeRateLimitError,
    HistoricalBackfillReport,
    HistoricalCoverageReport,
    HistoricalSyncReport,
    InsufficientMarketDataError,
    MarketContextEngine,
    MarketDataNormalizationError,
    MarketDataQualityValidator,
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
    _is_aligned_candle_open,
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





class FakeHistoricalAdapter:
    """Small deterministic adapter for historical backfill orchestration tests."""

    def __init__(
        self,
        instruments: tuple[Instrument, ...],
        candles_by_symbol: dict[str, tuple[Candle, ...]],
        failing_symbols: frozenset[str] = frozenset(),
    ) -> None:
        self._instruments = instruments
        self._candles_by_symbol = candles_by_symbol
        self._failing_symbols = failing_symbols
        self.requested: list[tuple[str, str]] = []
        self.requested_windows: list[tuple[str, str, datetime, datetime | None, int | None]] = []
        self.fail_on_calls: frozenset[int] = frozenset()
        self._fetch_call_count = 0

    @property
    def exchange_id(self) -> str:
        return "fixture"

    @property
    def capabilities(self) -> ExchangeCapabilities:
        return ExchangeCapabilities(
            exchange_id="fixture",
            market_types=("crypto",),
            product_types=("spot",),
            public_tickers=True,
            historical_ohlcv=True,
            order_book=False,
            websocket_tickers=False,
        )

    async def list_instruments(
        self,
        market_type: str | None = None,
        *,
        capture_raw: bool = True,
    ) -> tuple[Instrument, ...]:
        return tuple(
            item
            for item in self._instruments
            if market_type is None or item.market_type == market_type
        )

    async def get_ticker(
        self,
        instrument: Instrument,
        *,
        capture_raw: bool = True,
    ) -> MarketTicker:
        raise NotImplementedError

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
        *,
        capture_raw: bool = True,
    ) -> tuple[Candle, ...]:
        return self._candles_by_symbol.get(instrument.symbol, ())[:limit]

    async def get_order_book(
        self,
        instrument: Instrument,
        limit: int = 20,
        *,
        capture_raw: bool = True,
    ) -> OrderBookSnapshot:
        raise NotImplementedError

    async def fetch_historical_candles(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime,
        end_time: datetime | None = None,
        max_candles: int | None = None,
        page_size: int = 1000,
        *,
        capture_raw: bool = True,
    ) -> tuple[Candle, ...]:
        self.requested.append((instrument.symbol, timeframe))
        self.requested_windows.append(
            (instrument.symbol, timeframe, start_time, end_time, max_candles)
        )
        self._fetch_call_count += 1
        if self._fetch_call_count in self.fail_on_calls:
            raise ExchangeAdapterError("fixture injected page failure")
        if instrument.symbol in self._failing_symbols:
            raise ExchangeAdapterError("fixture request failed")
        candles = tuple(
            item
            for item in self._candles_by_symbol.get(instrument.symbol, ())
            if item.open_time >= start_time
            and (end_time is None or item.open_time <= end_time)
        )
        return candles[:max_candles] if max_candles is not None else candles

    async def close(self) -> None:
        return None


def fixture_instrument(base_asset: str, quote_asset: str) -> Instrument:
    return Instrument(
        exchange_id="fixture",
        symbol=f"{base_asset}/{quote_asset}",
        base_asset=base_asset,
        quote_asset=quote_asset,
        market_type="crypto",
        product_type="spot",
    )


def fixture_candle(instrument_value: Instrument, index: int) -> Candle:
    price = Decimal("100") + Decimal(index)
    opened = datetime(2025, 1, 1, tzinfo=UTC) + timedelta(minutes=index)
    return Candle(
        instrument=instrument_value,
        timeframe="1m",
        open_time=opened,
        close_time=opened + timedelta(minutes=1) - timedelta(milliseconds=1),
        open=price,
        high=price + Decimal("1"),
        low=price - Decimal("1"),
        close=price,
        base_volume=Decimal("10"),
        quote_volume=price * Decimal("10"),
    )



def test_monthly_quality_counts_calendar_month_gaps_exactly() -> None:
    selected = instrument()

    def monthly_candle(month: int) -> Candle:
        opened = datetime(2025, month, 1, tzinfo=UTC)
        next_month = (
            datetime(2025, month + 1, 1, tzinfo=UTC)
            if month < 12
            else datetime(2026, 1, 1, tzinfo=UTC)
        )
        return Candle(
            instrument=selected,
            timeframe="1M",
            open_time=opened,
            close_time=next_month - timedelta(milliseconds=1),
            open=Decimal("100"),
            high=Decimal("101"),
            low=Decimal("99"),
            close=Decimal("100"),
            base_volume=Decimal("10"),
        )

    validator = MarketDataQualityValidator()
    consecutive = validator.validate_candles(
        selected,
        "1M",
        (monthly_candle(1), monthly_candle(2)),
    )
    skipped_month = validator.validate_candles(
        selected,
        "1M",
        (monthly_candle(1), monthly_candle(3)),
    )

    assert consecutive.missing_intervals == 0
    assert skipped_month.missing_intervals == 1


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
async def test_binance_adapter_persists_raw_ticker_response_before_normalising() -> None:
    payload = {
        "closeTime": 1735689600000,
        "lastPrice": "100.25",
        "bidPrice": "100.20",
        "askPrice": "100.30",
        "volume": "12.5",
        "quoteVolume": "1253.125",
    }
    raw_body = (
        b'{"closeTime":1735689600000,"lastPrice":"100.25",'
        b'"bidPrice":"100.20","askPrice":"100.30",'
        b'"volume":"12.5","quoteVolume":"1253.125"}'
    )
    store = SQLiteMarketDataStore(":memory:")
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, content=raw_body)),
    )
    adapter = BinanceSpotAdapter(client=client, raw_event_repository=store)
    ticker = await adapter.get_ticker(instrument())
    events = await store.get_events(
        source_id="binance.spot.rest",
        event_type="ticker_24h_snapshot",
        instrument=instrument(),
    )

    assert ticker.last_price == Decimal(payload["lastPrice"])
    assert len(events) == 1
    assert events[0].raw_payload == raw_body
    assert events[0].provenance.event_time == datetime.fromtimestamp(
        payload["closeTime"] / 1000, tz=UTC
    )
    assert events[0].provenance.venue_id == "binance"
    assert events[0].provenance.native_instrument_id == "BTCUSDT"
    await adapter.close()
    await client.aclose()
    await store.close()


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



def test_feature_engine_resets_warmup_after_missing_candle_intervals() -> None:
    selected = tuple(candle(index) for index in range(15)) + tuple(
        candle(index) for index in range(16, 31)
    )
    report = MarketDataQualityValidator().validate_candles(
        instrument(), "1m", selected
    )
    features = MarketFeatureEngine().calculate(instrument(), "1m", selected)

    assert report.missing_intervals == 1
    assert report.is_valid is True
    assert any(issue.code == "missing_intervals" for issue in report.issues)
    # Only the 15 candles after the gap may contribute to the 20-period SMA.
    assert features.sma_20 is None
    assert features.sma_5 == sum(
        (item.close for item in selected[-5:]), start=Decimal("0")
    ) / Decimal("5")


def test_quality_validator_flags_shortened_provider_candles_and_features_reset() -> None:
    sample = candle(14)
    shortened = Candle(
        instrument=sample.instrument,
        timeframe=sample.timeframe,
        open_time=sample.open_time,
        close_time=sample.open_time + timedelta(seconds=30) - timedelta(milliseconds=1),
        open=sample.open,
        high=sample.high,
        low=sample.low,
        close=sample.close,
        base_volume=sample.base_volume,
        quote_volume=sample.quote_volume,
        trade_count=sample.trade_count,
        taker_buy_base_volume=sample.taker_buy_base_volume,
    )
    selected = tuple(candle(index) for index in range(14)) + (shortened,) + tuple(
        candle(index) for index in range(15, 30)
    )

    report = MarketDataQualityValidator().validate_candles(
        instrument(), "1m", selected
    )
    features = MarketFeatureEngine().calculate(instrument(), "1m", selected)

    assert report.partial_candles == 1
    assert report.is_valid is True
    assert any(issue.code == "partial_candles" for issue in report.issues)
    # The shortened candle and all candles before it are excluded from the
    # trailing feature window; only 15 complete candles remain.
    assert features.sma_20 is None
    assert features.sma_5 == sum(
        (item.close for item in selected[-5:]), start=Decimal("0")
    ) / Decimal("5")



def test_feature_engine_excludes_partial_candle_when_it_follows_a_gap() -> None:
    first = candle(0)
    sample = candle(2)
    shortened = Candle(
        instrument=sample.instrument,
        timeframe=sample.timeframe,
        open_time=sample.open_time,
        close_time=sample.open_time + timedelta(seconds=30) - timedelta(milliseconds=1),
        open=sample.open,
        high=sample.high,
        low=sample.low,
        close=sample.close,
        base_volume=sample.base_volume,
        quote_volume=sample.quote_volume,
        trade_count=sample.trade_count,
        taker_buy_base_volume=sample.taker_buy_base_volume,
    )

    # The shortened candle is both after a missing interval and the final row.
    # It must not become the only candle in the selected feature window.
    with pytest.raises(InsufficientMarketDataError, match="fully formed contiguous"):
        MarketFeatureEngine().calculate(instrument(), "1m", (first, shortened))


def test_feature_engine_rejects_a_trailing_shortened_candle() -> None:
    sample = candle(0)
    shortened = Candle(
        instrument=sample.instrument,
        timeframe=sample.timeframe,
        open_time=sample.open_time,
        close_time=sample.open_time + timedelta(seconds=30) - timedelta(milliseconds=1),
        open=sample.open,
        high=sample.high,
        low=sample.low,
        close=sample.close,
        base_volume=sample.base_volume,
        quote_volume=sample.quote_volume,
        trade_count=sample.trade_count,
        taker_buy_base_volume=sample.taker_buy_base_volume,
    )

    with pytest.raises(InsufficientMarketDataError, match="fully formed contiguous"):
        MarketFeatureEngine().calculate(instrument(), "1m", (shortened,))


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
async def test_sqlite_store_appends_and_replays_raw_events_idempotently() -> None:
    store = SQLiteMarketDataStore(":memory:")
    selected = instrument()
    provenance = MarketDataProvenance(
        source_id="BINANCE.SPOT.REST",
        adapter_version="test-adapter/1",
        schema_version=1,
        received_at=datetime(2026, 1, 1, tzinfo=UTC),
        event_time=datetime(2025, 12, 31, 23, 59, tzinfo=UTC),
        source_event_id="request-123",
        venue_id="BINANCE",
        native_instrument_id="BTCUSDT",
    )
    event = RawMarketDataEvent(
        event_type="ticker_snapshot",
        raw_payload=b'{"lastPrice":"100"}',
        provenance=provenance,
        instrument=selected,
    )

    assert await store.append_event(event) is True
    assert await store.append_event(event) is False

    restored = await store.get_events(
        source_id="binance.spot.rest",
        event_type="ticker_snapshot",
        instrument=selected,
    )
    assert len(restored) == 1
    assert restored[0].event_id == event.event_id
    assert restored[0].raw_payload == b'{"lastPrice":"100"}'
    assert restored[0].payload_sha256 == event.payload_sha256
    assert restored[0].provenance.event_time == provenance.event_time
    assert restored[0].provenance.received_at == provenance.received_at
    assert restored[0].provenance.native_instrument_id == "BTCUSDT"
    assert restored[0].instrument == selected
    await store.close()


@pytest.mark.asyncio
async def test_sqlite_store_raw_events_filter_by_received_time_and_source() -> None:
    store = SQLiteMarketDataStore(":memory:")
    selected = instrument()
    for index in range(2):
        event = RawMarketDataEvent(
            event_type="trade",
            raw_payload=f'{{"trade":{index}}}'.encode(),
            provenance=MarketDataProvenance(
                source_id="binance.spot.websocket",
                adapter_version="test/1",
                schema_version=1,
                received_at=datetime(2026, 1, 1, 0, index, tzinfo=UTC),
                source_sequence=index,
                venue_id="binance",
            ),
            instrument=selected,
        )
        await store.append_event(event)

    later = await store.get_events(
        "binance.spot.websocket",
        received_from=datetime(2026, 1, 1, 0, 1, tzinfo=UTC),
    )
    assert len(later) == 1
    assert later[0].provenance.source_sequence == 1
    assert await store.get_events("other-source") == ()
    await store.close()


def test_raw_market_data_event_rejects_missing_stable_identity() -> None:
    with pytest.raises(DomainValidationError):
        RawMarketDataEvent(
            event_type="unknown",
            raw_payload=b"{}",
            provenance=MarketDataProvenance(
                source_id="test",
                adapter_version="test/1",
                schema_version=1,
                received_at=datetime.now(UTC),
            ),
            instrument=instrument(),
        )


def test_raw_market_data_event_rejects_mismatched_digest() -> None:
    with pytest.raises(DomainValidationError):
        RawMarketDataEvent(
            event_type="ticker",
            raw_payload=b'{"a":1}',
            provenance=MarketDataProvenance(
                source_id="test",
                adapter_version="test/1",
                schema_version=1,
                received_at=datetime.now(UTC),
                source_event_id="event-1",
            ),
            payload_sha256="0" * 64,
        )


@pytest.mark.asyncio
async def test_market_module_persist_false_does_not_write_raw_ticker_event() -> None:
    payload = {
        "closeTime": 1735689600000,
        "lastPrice": "100.25",
        "bidPrice": "100.20",
        "askPrice": "100.30",
        "volume": "12.5",
        "quoteVolume": "1253.125",
    }
    store = SQLiteMarketDataStore(":memory:")
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
    )
    adapter = BinanceSpotAdapter(client=client, raw_event_repository=store)
    module = MarketIntelligenceModule(
        config=MarketIntelligenceConfig(sqlite_database_path=":memory:"),
        adapters=(adapter,),
        repository=store,
    )

    ticker = await module.get_ticker(instrument(), persist=False)
    raw_events = await store.get_events("binance.spot.rest")

    assert ticker.last_price == Decimal("100.25")
    assert await store.get_latest_ticker(instrument()) is None
    assert raw_events == ()
    await module.close()
    await client.aclose()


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


# Extended deterministic edge-case coverage. These tests never place orders.

@pytest.mark.parametrize(
    "settings",
    [
        {"MARKET_DATA_TIMEOUT_SECONDS": "nan"},
        {"MARKET_DATA_TIMEOUT_SECONDS": "inf"},
        {"MARKET_DATA_RETRY_BACKOFF_SECONDS": "nan"},
        {"MARKET_DATA_REQUESTS_PER_SECOND": "inf"},
        {"MARKET_DATA_WS_RECONNECT_SECONDS": "nan"},
    ],
)
def test_market_config_rejects_non_finite_numeric_values(settings: dict[str, str]) -> None:
    with pytest.raises(DomainValidationError):
        MarketIntelligenceConfig.from_env(settings)


@pytest.mark.parametrize(
    "settings",
    [
        {"BINANCE_REST_BASE_URL": "ftp://example.com"},
        {"BINANCE_WS_BASE_URL": "https://example.com"},
        {"MARKET_DATA_MAX_RETRIES": "-1"},
        {"MARKET_DATA_MAX_CONCURRENCY": "0"},
        {"MARKET_DATA_DATABASE_PATH": ""},
        {"MARKET_DATA_TIMEOUT_SECONDS": "not-a-number"},
    ],
)
def test_market_config_rejects_invalid_environment(settings: dict[str, str]) -> None:
    with pytest.raises(DomainValidationError):
        MarketIntelligenceConfig.from_env(settings)


def test_exchange_capabilities_require_supported_products() -> None:
    with pytest.raises(DomainValidationError):
        ExchangeCapabilities(
            exchange_id="binance",
            market_types=(),
            product_types=("spot",),
            public_tickers=True,
            historical_ohlcv=True,
            order_book=True,
            websocket_tickers=True,
        )


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", "not-a-number"])
def test_provider_decimal_parser_rejects_invalid_values(value: str) -> None:
    from crypto_trader.market_intelligence import _decimal

    with pytest.raises(MarketDataNormalizationError):
        _decimal(value, "test")


def test_provider_parsers_handle_optional_values_and_invalid_time() -> None:
    from crypto_trader.market_intelligence import (
        _optional_positive_decimal,
        _utc_from_milliseconds,
    )

    assert _optional_positive_decimal("0", "test") is None
    assert _optional_positive_decimal("-1", "test") is None
    assert _optional_positive_decimal("1.25", "test") == Decimal("1.25")
    with pytest.raises(MarketDataNormalizationError):
        _utc_from_milliseconds("not-a-timestamp", "test")


def test_datetime_conversion_rejects_naive_datetime() -> None:
    from crypto_trader.market_intelligence import _to_milliseconds

    with pytest.raises(DomainValidationError):
        _to_milliseconds(datetime(2026, 1, 1), "test")


def test_binance_symbol_guard_rejects_other_exchange_and_product() -> None:
    from crypto_trader.market_intelligence import _binance_symbol

    other = Instrument(
        exchange_id="another_exchange",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
    )
    future = Instrument(
        exchange_id="binance",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        product_type="perpetual",
    )
    with pytest.raises(UnsupportedInstrumentError):
        _binance_symbol(other)
    with pytest.raises(UnsupportedInstrumentError):
        _binance_symbol(future)


@pytest.mark.parametrize(
    ("base_asset", "quote_asset", "expected"),
    [
        ("币安人生", "U", "币安人生U"),
        ("币安人生", "USD1", "币安人生USD1"),
        ("币安人生", "USDC", "币安人生USDC"),
        ("币安人生", "USDT", "币安人生USDT"),
        ("牛来", "USDC", "牛来USDC"),
        ("牛来", "USDT", "牛来USDT"),
    ],
)
def test_binance_symbol_supports_unicode_alphanumeric_assets(
    base_asset: str,
    quote_asset: str,
    expected: str,
) -> None:
    from crypto_trader.market_intelligence import _binance_symbol

    instrument = Instrument(
        exchange_id="binance",
        symbol=f"{base_asset}/{quote_asset}",
        base_asset=base_asset,
        quote_asset=quote_asset,
    )

    assert _binance_symbol(instrument) == expected


@pytest.mark.parametrize(
    ("base_asset", "quote_asset"),
    [
        ("BAD-ASSET", "USDT"),
        ("BAD_ASSET", "USDT"),
        ("BAD ASSET", "USDT"),
        ("A" * 27, "USDT"),
    ],
)
def test_binance_symbol_still_rejects_invalid_characters_and_length(
    base_asset: str,
    quote_asset: str,
) -> None:
    from crypto_trader.market_intelligence import _binance_symbol

    instrument = Instrument(
        exchange_id="binance",
        symbol=f"{base_asset}/{quote_asset}",
        base_asset=base_asset,
        quote_asset=quote_asset,
    )

    with pytest.raises(UnsupportedInstrumentError):
        _binance_symbol(instrument)


@pytest.mark.asyncio
async def test_binance_other_market_filter_makes_no_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("No request should be made for an unsupported market type.")

    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(handler),
    )
    adapter = BinanceSpotAdapter(client=client)
    assert await adapter.list_instruments("equities") == ()
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_binance_exchange_info_rejects_malformed_payload() -> None:
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"unexpected": []})
        ),
    )
    adapter = BinanceSpotAdapter(client=client)
    with pytest.raises(MarketDataNormalizationError):
        await adapter.list_instruments()
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_binance_request_retries_transient_server_error() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"ok": True})

    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(handler),
    )
    adapter = BinanceSpotAdapter(
        config=MarketIntelligenceConfig(max_retries=1, retry_backoff_seconds=0),
        client=client,
    )
    assert await adapter._request_json("/test") == {"ok": True}
    assert attempts == 2
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_binance_request_retries_transport_error() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ConnectError("temporary connection failure", request=request)
        return httpx.Response(200, json={"connected": True})

    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(handler),
    )
    adapter = BinanceSpotAdapter(
        config=MarketIntelligenceConfig(max_retries=1, retry_backoff_seconds=0),
        client=client,
    )
    assert await adapter._request_json("/test") == {"connected": True}
    assert attempts == 2
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_binance_rate_limit_retries_and_exhaustion() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "invalid"})
        return httpx.Response(200, json={"ok": True})

    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(handler),
    )
    adapter = BinanceSpotAdapter(
        config=MarketIntelligenceConfig(max_retries=1, retry_backoff_seconds=0),
        client=client,
    )
    assert await adapter._request_json("/test") == {"ok": True}
    assert attempts == 2
    await adapter.close()
    await client.aclose()

    limited_client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(lambda request: httpx.Response(418)),
    )
    limited_adapter = BinanceSpotAdapter(
        config=MarketIntelligenceConfig(max_retries=0),
        client=limited_client,
    )
    with pytest.raises(ExchangeRateLimitError):
        await limited_adapter._request_json("/test")
    await limited_adapter.close()
    await limited_client.aclose()


@pytest.mark.asyncio
async def test_binance_api_error_and_invalid_json_are_not_success() -> None:
    api_error_client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"code": -1121, "msg": "Invalid symbol"},
            )
        ),
    )
    api_error_adapter = BinanceSpotAdapter(client=api_error_client)
    with pytest.raises(ExchangeAdapterError, match="Invalid symbol"):
        await api_error_adapter._request_json("/test")
    await api_error_adapter.close()
    await api_error_client.aclose()

    invalid_json_client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, content=b"not-json")
        ),
    )
    invalid_json_adapter = BinanceSpotAdapter(client=invalid_json_client)
    with pytest.raises(MarketDataNormalizationError):
        await invalid_json_adapter._request_json("/test")
    await invalid_json_adapter.close()
    await invalid_json_client.aclose()


@pytest.mark.asyncio
async def test_binance_order_book_and_ohlcv_normalise_public_payloads() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/depth"):
            return httpx.Response(
                200,
                json={
                    "bids": [["99.5", "2.0"], ["99.0", "3.0"]],
                    "asks": [["100.5", "1.0"], ["101.0", "3.0"]],
                },
            )
        return httpx.Response(
            200,
            json=[
                [
                    1735689600000,
                    "100",
                    "102",
                    "99",
                    "101",
                    "12.5",
                    1735689659999,
                    "1262.5",
                    50,
                    "6.25",
                    "631.25",
                    "0",
                ]
            ],
        )

    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(handler),
    )
    adapter = BinanceSpotAdapter(client=client)
    book = await adapter.get_order_book(instrument(), limit=5)
    assert book.best_bid == Decimal("99.5")
    assert book.best_ask == Decimal("100.5")
    assert book.quantity_imbalance > Decimal("0")

    rows = await adapter.get_ohlcv(instrument(), "1m", limit=1)
    assert len(rows) == 1
    assert rows[0].open == Decimal("100")
    assert rows[0].close == Decimal("101")
    assert rows[0].trade_count == 50
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_binance_order_book_and_ohlcv_reject_invalid_requests() -> None:
    adapter = BinanceSpotAdapter()
    with pytest.raises(DomainValidationError):
        await adapter.get_order_book(instrument(), limit=4)
    with pytest.raises(DomainValidationError):
        await adapter.get_ohlcv(instrument(), "1m", limit=1001)
    now = datetime.now(UTC)
    with pytest.raises(DomainValidationError):
        await adapter.get_ohlcv(
            instrument(),
            "1m",
            start_time=now,
            end_time=now,
            limit=1,
        )
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_ticker_requires_timestamp() -> None:
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"lastPrice": "100"})
        ),
    )
    adapter = BinanceSpotAdapter(client=client)
    with pytest.raises(MarketDataNormalizationError):
        await adapter.get_ticker(instrument())
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_historical_candle_pagination_and_maximum(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = BinanceSpotAdapter()
    pages = [(candle(0), candle(1)), (candle(2), candle(3))]
    calls = 0

    async def fake_get_ohlcv(
        selected: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        nonlocal calls
        result = pages[calls]
        calls += 1
        return result

    monkeypatch.setattr(adapter, "get_ohlcv", fake_get_ohlcv)
    rows = await adapter.fetch_historical_candles(
        instrument(),
        "1m",
        datetime(2025, 1, 1, tzinfo=UTC),
        max_candles=3,
        page_size=2,
    )
    assert len(rows) == 3
    assert calls == 2
    await adapter.close()


@pytest.mark.asyncio
async def test_historical_candle_pagination_rejects_invalid_bounds() -> None:
    adapter = BinanceSpotAdapter()
    start = datetime(2025, 1, 2, tzinfo=UTC)
    end = datetime(2025, 1, 1, tzinfo=UTC)
    with pytest.raises(DomainValidationError):
        await adapter.fetch_historical_candles(
            instrument(), "1m", start, end_time=end
        )
    with pytest.raises(DomainValidationError):
        await adapter.fetch_historical_candles(
            instrument(), "1m", start, max_candles=0
        )
    await adapter.close()


class _TestWebSocket:
    def __init__(self, messages: Sequence[str]) -> None:
        self._messages = iter(messages)

    async def __aenter__(self) -> _TestWebSocket:
        return self

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> None:
        return None

    def __aiter__(self) -> _TestWebSocket:
        return self

    async def __anext__(self) -> str:
        try:
            return next(self._messages)
        except StopIteration as exc:
            raise StopAsyncIteration from exc


@pytest.mark.asyncio
async def test_websocket_stream_emits_ticker_and_reports_clean_close(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = (
        '{"E":1735689600000,"c":"100.5","b":"100.4","a":"100.6",'
        '"v":"12","q":"1206"}'
    )
    monkeypatch.setattr(
        "crypto_trader.market_intelligence.websockets.connect",
        lambda *args, **kwargs: _TestWebSocket([payload]),
    )
    adapter = BinanceSpotAdapter()
    stream = adapter.stream_ticker(instrument(), reconnect=False)
    ticker = await anext(stream)
    assert ticker.last_price == Decimal("100.5")
    with pytest.raises(ExchangeAdapterError, match="closed cleanly"):
        await anext(stream)
    await stream.aclose()
    await adapter.close()


@pytest.mark.asyncio
async def test_websocket_stream_rejects_invalid_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "crypto_trader.market_intelligence.websockets.connect",
        lambda *args, **kwargs: _TestWebSocket(["not-json"]),
    )
    adapter = BinanceSpotAdapter()
    stream = adapter.stream_ticker(instrument(), reconnect=False)
    with pytest.raises(MarketDataNormalizationError):
        await anext(stream)
    await stream.aclose()
    await adapter.close()


def test_data_quality_reports_empty_mismatch_and_out_of_order_data() -> None:
    validator = MarketDataQualityValidator()
    empty = validator.validate_candles(instrument(), "1m", ())
    assert empty.is_valid is False
    assert empty.score == Decimal("0")
    assert empty.issues[0].code == "empty_dataset"

    report = validator.validate_candles(
        instrument(), "1m", (candle(2), candle(1), candle(3))
    )
    assert report.out_of_order_records == 1
    assert report.is_valid is False
    assert any(issue.code == "out_of_order" for issue in report.issues)

    other = Instrument(
        exchange_id="binance",
        symbol="ETH/USDT",
        base_asset="ETH",
        quote_asset="USDT",
    )
    sample = candle(0)
    wrong = Candle(
        instrument=other,
        timeframe="5m",
        open_time=sample.open_time,
        close_time=sample.close_time,
        open=sample.open,
        high=sample.high,
        low=sample.low,
        close=sample.close,
        base_volume=sample.base_volume,
    )
    mismatch = validator.validate_candles(instrument(), "1m", (wrong,))
    assert mismatch.is_valid is False
    assert any(issue.code == "series_mismatch" for issue in mismatch.issues)


def test_candle_and_order_book_models_reject_invalid_values() -> None:
    sample = candle(0)
    with pytest.raises(DomainValidationError):
        Candle(
            instrument=sample.instrument,
            timeframe=sample.timeframe,
            open_time=sample.open_time,
            close_time=sample.open_time - timedelta(seconds=1),
            open=sample.open,
            high=sample.high,
            low=sample.low,
            close=sample.close,
            base_volume=sample.base_volume,
        )

    with pytest.raises(DomainValidationError):
        OrderBookSnapshot(
            instrument=instrument(),
            observed_at=datetime.now(UTC),
            bids=(),
            asks=(OrderBookLevel(Decimal("101"), Decimal("1")),),
        )
    with pytest.raises(DomainValidationError):
        OrderBookSnapshot(
            instrument=instrument(),
            observed_at=datetime.now(UTC),
            bids=(OrderBookLevel(Decimal("102"), Decimal("1")),),
            asks=(OrderBookLevel(Decimal("101"), Decimal("1")),),
        )


def test_order_book_zero_depth_has_zero_imbalance() -> None:
    book = OrderBookSnapshot(
        instrument=instrument(),
        observed_at=datetime.now(UTC),
        bids=(OrderBookLevel(Decimal("99"), Decimal("0")),),
        asks=(OrderBookLevel(Decimal("101"), Decimal("0")),),
    )
    assert book.quantity_imbalance == Decimal("0")


def test_feature_engine_warmup_falling_flat_and_market_inputs() -> None:
    engine = MarketFeatureEngine()
    short = engine.calculate(instrument(), "1m", (candle(0), candle(1)))
    assert short.sma_5 is None
    assert short.sma_20 is None
    assert short.rsi_14 is None
    assert short.atr_14 is None
    assert short.realised_volatility_20 is None
    assert short.volume_ratio_20 is None

    falling = engine.calculate(
        instrument(), "1m", tuple(candle(index, str(120 - index)) for index in range(20))
    )
    assert falling.rsi_14 == Decimal("0")

    flat = engine.calculate(
        instrument(), "1m", tuple(candle(index, "100") for index in range(20))
    )
    assert flat.rsi_14 == Decimal("50")


def test_feature_engine_uses_spread_and_rejects_mismatched_ticker() -> None:
    selected = instrument()
    ticker = MarketTicker(
        instrument=selected,
        observed_at=datetime.now(UTC),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    features = MarketFeatureEngine().calculate(
        selected, "1m", tuple(candle(index) for index in range(5)), ticker=ticker
    )
    assert features.latest_spread_percent is not None

    other = Instrument(
        exchange_id="binance",
        symbol="ETH/USDT",
        base_asset="ETH",
        quote_asset="USDT",
    )
    wrong_ticker = MarketTicker(
        instrument=other,
        observed_at=datetime.now(UTC),
        last_price=Decimal("100"),
    )
    with pytest.raises(DomainValidationError):
        MarketFeatureEngine().calculate(
            selected, "1m", (candle(0),), ticker=wrong_ticker
        )


def test_market_context_classifies_bearish_sideways_and_unknown() -> None:
    engine = MarketContextEngine()
    falling = MarketFeatureEngine().calculate(
        instrument(), "1m", tuple(candle(index, str(120 - index)) for index in range(30))
    )
    assert engine.classify(falling).trend_regime is TrendRegime.BEARISH

    flat = MarketFeatureEngine().calculate(
        instrument(), "1m", tuple(candle(index, "100") for index in range(30))
    )
    flat_context = engine.classify(flat)
    assert flat_context.trend_regime is TrendRegime.SIDEWAYS
    assert flat_context.volatility_regime is VolatilityRegime.LOW

    small = MarketFeatureEngine().calculate(instrument(), "1m", (candle(0),))
    unknown = engine.classify(small)
    assert unknown.trend_regime is TrendRegime.UNKNOWN
    assert unknown.volatility_regime is VolatilityRegime.UNKNOWN
    assert unknown.confidence <= Decimal("0.5")


@pytest.mark.asyncio
async def test_sqlite_store_supports_filtered_queries_and_missing_ticker() -> None:
    store = SQLiteMarketDataStore(":memory:")
    selected = instrument()
    assert await store.get_latest_ticker(selected) is None
    rows = tuple(candle(index) for index in range(5))
    await store.save_candles(rows)
    filtered = await store.get_candles(
        selected,
        "1m",
        start_time=rows[2].open_time,
        end_time=rows[3].open_time,
        limit=1,
    )
    assert len(filtered) == 1
    assert filtered[0].open_time == rows[2].open_time
    await store.close()


@pytest.mark.asyncio
async def test_sqlite_store_candle_query_rejects_use_after_close() -> None:
    store = SQLiteMarketDataStore(":memory:")
    await store.close()
    with pytest.raises(MarketDataStoreError):
        await store.get_candles(instrument(), "1m")


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.skipif(
    os.getenv("BINANCE_PUBLIC_INTEGRATION") != "1",
    reason="Set BINANCE_PUBLIC_INTEGRATION=1 for read-only live Binance checks.",
)
async def test_binance_public_live_connectivity() -> None:
    """Call public Spot endpoints only; this test never signs or submits orders."""
    config = MarketIntelligenceConfig(
        request_timeout_seconds=20,
        max_retries=2,
        retry_backoff_seconds=1,
        max_concurrent_requests=1,
        requests_per_second=2,
    )
    async with BinanceSpotAdapter(config=config) as adapter:
        instruments = await adapter.list_instruments("crypto")
        btc_usdt = next(
            (
                item
                for item in instruments
                if item.symbol == "BTC/USDT" and item.is_active
            ),
            None,
        )
        assert btc_usdt is not None
        ticker = await adapter.get_ticker(btc_usdt)
        candles = await adapter.get_ohlcv(btc_usdt, "1m", limit=2)
        assert ticker.last_price > Decimal("0")
        assert len(candles) == 2
        assert candles[-1].close > Decimal("0")


@pytest.mark.asyncio
async def test_async_request_pacer_grants_request_slots() -> None:
    pacer = AsyncRequestPacer(max_concurrent_requests=2, requests_per_second=10000)
    async with pacer.request_slot():
        async with pacer.request_slot():
            assert True


@pytest.mark.asyncio
async def test_websocket_clean_disconnect_reconnects_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = (
        '{"E":1735689600000,"c":"101","b":"100.9","a":"101.1",'
        '"v":"8","q":"808"}'
    )
    calls = 0

    def fake_connect(*args: object, **kwargs: object) -> _TestWebSocket:
        nonlocal calls
        calls += 1
        return _TestWebSocket([] if calls == 1 else [payload])

    async def no_wait(delay: float) -> None:
        return None

    monkeypatch.setattr(
        "crypto_trader.market_intelligence.websockets.connect",
        fake_connect,
    )
    monkeypatch.setattr(
        "crypto_trader.market_intelligence.asyncio.sleep",
        no_wait,
    )
    adapter = BinanceSpotAdapter(
        config=MarketIntelligenceConfig(websocket_reconnect_seconds=0.01)
    )
    stream = adapter.stream_ticker(instrument(), reconnect=True)
    ticker = await anext(stream)
    assert ticker.last_price == Decimal("101")
    assert calls == 2
    await stream.aclose()
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_server_error_exhaustion_is_reported() -> None:
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(lambda request: httpx.Response(500)),
    )
    adapter = BinanceSpotAdapter(
        config=MarketIntelligenceConfig(max_retries=1, retry_backoff_seconds=0),
        client=client,
    )
    with pytest.raises(ExchangeAdapterError, match="server error"):
        await adapter._request_json("/test")
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_binance_ohlcv_rejects_malformed_candle_row() -> None:
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=[["short"]])
        ),
    )
    adapter = BinanceSpotAdapter(client=client)
    with pytest.raises(MarketDataNormalizationError):
        await adapter.get_ohlcv(instrument(), "1m", limit=1)
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_historical_pagination_stops_if_cursor_does_not_advance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = BinanceSpotAdapter()
    page = (candle(0),)
    calls = 0

    async def repeated_page(
        selected: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        nonlocal calls
        calls += 1
        return page

    monkeypatch.setattr(adapter, "get_ohlcv", repeated_page)
    with pytest.raises(MarketDataNormalizationError, match="did not advance"):
        await adapter.fetch_historical_candles(
            instrument(),
            "1m",
            candle(0).open_time,
            page_size=1,
        )
    assert calls == 2
    await adapter.close()


def test_market_feature_engine_uses_order_book_imbalance() -> None:
    selected = instrument()
    book = OrderBookSnapshot(
        instrument=selected,
        observed_at=datetime.now(UTC),
        bids=(OrderBookLevel(Decimal("99"), Decimal("3")),),
        asks=(OrderBookLevel(Decimal("101"), Decimal("1")),),
    )
    features = MarketFeatureEngine().calculate(
        selected,
        "1m",
        tuple(candle(index) for index in range(5)),
        order_book=book,
    )
    assert features.order_book_imbalance == Decimal("0.5")


def test_market_context_classifies_high_volatility() -> None:
    oscillating = tuple(
        candle(index, "120" if index % 2 else "80")
        for index in range(30)
    )
    features = MarketFeatureEngine().calculate(instrument(), "1m", oscillating)
    context = MarketContextEngine().classify(features)
    assert context.volatility_regime is VolatilityRegime.HIGH


@pytest.mark.asyncio
async def test_discover_instruments_can_include_all_quote_assets() -> None:
    btc_usdt = fixture_instrument("BTC", "USDT")
    eth_btc = fixture_instrument("ETH", "BTC")
    adapter = FakeHistoricalAdapter((btc_usdt, eth_btc), {})
    store = SQLiteMarketDataStore(":memory:")
    module = MarketIntelligenceModule(adapters=(adapter,), repository=store)

    default_quote = await module.discover_instruments(exchange_id="fixture")
    all_quotes = await module.discover_instruments(
        exchange_id="fixture",
        all_quote_assets=True,
    )

    assert tuple(item.symbol for item in default_quote) == ("BTC/USDT",)
    assert tuple(item.symbol for item in all_quotes) == ("BTC/USDT", "ETH/BTC")
    with pytest.raises(DomainValidationError):
        await module.discover_instruments(
            exchange_id="fixture",
            quote_asset="USDT",
            all_quote_assets=True,
        )
    await module.close()


@pytest.mark.asyncio
async def test_historical_backfill_persists_series_and_isolates_failures() -> None:
    btc_usdt = fixture_instrument("BTC", "USDT")
    eth_btc = fixture_instrument("ETH", "BTC")
    btc_candles = tuple(fixture_candle(btc_usdt, index) for index in range(2))
    adapter = FakeHistoricalAdapter(
        instruments=(btc_usdt, eth_btc),
        candles_by_symbol={"BTC/USDT": btc_candles},
        failing_symbols=frozenset({"ETH/BTC"}),
    )
    store = SQLiteMarketDataStore(":memory:")
    module = MarketIntelligenceModule(adapters=(adapter,), repository=store)
    start = datetime(2025, 1, 1, tzinfo=UTC)
    end = start + timedelta(minutes=5)

    report = await module.backfill_historical_data(
        start_time=start,
        end_time=end,
        timeframes=("1m",),
        exchange_id="fixture",
        all_quote_assets=True,
        max_concurrent_series=2,
    )

    assert isinstance(report, HistoricalBackfillReport)
    assert report.series_count == 2
    assert report.successful_series == 1
    assert report.failed_series == 1
    assert report.usable_series == 1
    assert report.received_candles == 2
    assert report.persisted_candles == 2
    btc_result = next(item for item in report.results if item.instrument.symbol == "BTC/USDT")
    eth_result = next(item for item in report.results if item.instrument.symbol == "ETH/BTC")
    assert btc_result.is_usable
    assert btc_result.persisted_count == 2
    assert btc_result.data_quality is not None
    assert btc_result.data_quality.missing_intervals == 0
    assert not eth_result.request_succeeded
    assert "fixture request failed" in (eth_result.error or "")

    stored = await store.get_candles(btc_usdt, "1m", start_time=start, end_time=end)
    assert len(stored) == 2
    assert stored[0].instrument.quote_asset == "USDT"
    await module.close()


@pytest.mark.asyncio
async def test_historical_backfill_excludes_unclosed_trailing_candle() -> None:
    btc_usdt = fixture_instrument("BTC", "USDT")
    candles = tuple(fixture_candle(btc_usdt, index) for index in range(3))
    adapter = FakeHistoricalAdapter(
        instruments=(btc_usdt,),
        candles_by_symbol={"BTC/USDT": candles},
    )
    store = SQLiteMarketDataStore(":memory:")
    module = MarketIntelligenceModule(adapters=(adapter,), repository=store)
    start = datetime(2025, 1, 1, tzinfo=UTC)
    end = start + timedelta(minutes=2, seconds=30)

    report = await module.backfill_historical_data(
        start_time=start,
        end_time=end,
        timeframes=("1m",),
        exchange_id="fixture",
    )

    result = report.results[0]
    assert result.received_count == 3
    assert result.persisted_count == 2
    assert result.first_candle_open_time == start
    assert result.last_candle_close_time == start + timedelta(minutes=2) - timedelta(milliseconds=1)
    stored = await store.get_candles(btc_usdt, "1m", start_time=start, end_time=end)
    assert len(stored) == 2
    await module.close()


@pytest.mark.asyncio
async def test_historical_backfill_rejects_invalid_bounds_and_limits() -> None:
    btc_usdt = fixture_instrument("BTC", "USDT")
    adapter = FakeHistoricalAdapter((btc_usdt,), {})
    module = MarketIntelligenceModule(
        adapters=(adapter,),
        repository=SQLiteMarketDataStore(":memory:"),
        config=MarketIntelligenceConfig(max_concurrent_requests=2),
    )
    start = datetime(2025, 1, 1, tzinfo=UTC)

    with pytest.raises(DomainValidationError):
        await module.backfill_historical_data(
            start_time=start,
            end_time=start,
            timeframes=("1m",),
            exchange_id="fixture",
        )
    with pytest.raises(DomainValidationError):
        await module.backfill_historical_data(
            start_time=start,
            end_time=start + timedelta(minutes=1),
            timeframes=("1m", "1m"),
            exchange_id="fixture",
        )
    with pytest.raises(DomainValidationError):
        await module.backfill_historical_data(
            start_time=start,
            end_time=start + timedelta(minutes=1),
            timeframes=("1m",),
            exchange_id="fixture",
            max_concurrent_series=3,
        )
    await module.close()


@pytest.mark.asyncio
async def test_historical_backfill_report_uses_selected_fallback_exchange() -> None:
    btc_usdt = fixture_instrument("BTC", "USDT")
    adapter = FakeHistoricalAdapter((btc_usdt,), {"BTC/USDT": ()})
    module = MarketIntelligenceModule(
        adapters=(adapter,),
        repository=SQLiteMarketDataStore(":memory:"),
    )
    start = datetime(2025, 1, 1, tzinfo=UTC)

    report = await module.backfill_historical_data(
        start_time=start,
        end_time=start + timedelta(minutes=1),
        timeframes=("1m",),
    )

    assert report.exchange_id == "fixture"
    assert report.series_count == 1
    assert report.successful_series == 1
    assert report.usable_series == 0
    await module.close()

@pytest.mark.asyncio
async def test_sqlite_store_migrates_legacy_keys_and_separates_products(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "legacy-market-data.sqlite3"
    spot = fixture_instrument("BTC", "USDT")
    spot_candle = fixture_candle(spot, 0)
    observed_at = datetime(2025, 1, 1, tzinfo=UTC)
    observed_at_ms = int(observed_at.timestamp() * 1000)
    connection = sqlite3.connect(database_path)
    connection.executescript(
        """
        CREATE TABLE market_tickers (
            exchange_id TEXT NOT NULL,
            symbol TEXT NOT NULL,
            base_asset TEXT NOT NULL,
            quote_asset TEXT NOT NULL,
            market_type TEXT NOT NULL,
            product_type TEXT NOT NULL,
            supports_long INTEGER NOT NULL,
            supports_short INTEGER NOT NULL,
            is_active INTEGER NOT NULL,
            observed_at_ms INTEGER NOT NULL,
            last_price TEXT NOT NULL,
            bid_price TEXT,
            ask_price TEXT,
            base_volume_24h TEXT,
            quote_volume_24h TEXT,
            PRIMARY KEY (exchange_id, symbol, observed_at_ms)
        );
        CREATE INDEX idx_tickers_latest
            ON market_tickers (exchange_id, symbol, observed_at_ms DESC);
        CREATE TABLE market_candles (
            exchange_id TEXT NOT NULL,
            symbol TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            open_time_ms INTEGER NOT NULL,
            close_time_ms INTEGER NOT NULL,
            open TEXT NOT NULL,
            high TEXT NOT NULL,
            low TEXT NOT NULL,
            close TEXT NOT NULL,
            base_volume TEXT NOT NULL,
            quote_volume TEXT,
            trade_count INTEGER,
            taker_buy_base_volume TEXT,
            PRIMARY KEY (exchange_id, symbol, timeframe, open_time_ms)
        );
        CREATE INDEX idx_candles_range
            ON market_candles (exchange_id, symbol, timeframe, open_time_ms);
        """
    )
    connection.execute(
        """
        INSERT INTO market_tickers (
            exchange_id, symbol, base_asset, quote_asset, market_type,
            product_type, supports_long, supports_short, is_active,
            observed_at_ms, last_price, bid_price, ask_price,
            base_volume_24h, quote_volume_24h
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            spot.exchange_id,
            spot.symbol,
            spot.base_asset,
            spot.quote_asset,
            spot.market_type,
            spot.product_type,
            1,
            0,
            1,
            observed_at_ms,
            "100",
            "99",
            "101",
            None,
            None,
        ),
    )
    connection.execute(
        """
        INSERT INTO market_candles (
            exchange_id, symbol, timeframe, open_time_ms, close_time_ms,
            open, high, low, close, base_volume, quote_volume,
            trade_count, taker_buy_base_volume
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            spot.exchange_id,
            spot.symbol,
            spot_candle.timeframe,
            int(spot_candle.open_time.timestamp() * 1000),
            int(spot_candle.close_time.timestamp() * 1000),
            str(spot_candle.open),
            str(spot_candle.high),
            str(spot_candle.low),
            str(spot_candle.close),
            str(spot_candle.base_volume),
            str(spot_candle.quote_volume)
            if spot_candle.quote_volume is not None
            else None,
            spot_candle.trade_count,
            (
                str(spot_candle.taker_buy_base_volume)
                if spot_candle.taker_buy_base_volume is not None
                else None
            ),
        ),
    )
    connection.commit()
    connection.close()

    store = SQLiteMarketDataStore(database_path)
    restored_ticker = await store.get_latest_ticker(spot)
    restored_candles = await store.get_candles(spot, "1m")
    assert restored_ticker is not None
    assert restored_ticker.last_price == Decimal("100")
    assert len(restored_candles) == 1

    perpetual = Instrument(
        exchange_id=spot.exchange_id,
        symbol=spot.symbol,
        base_asset=spot.base_asset,
        quote_asset=spot.quote_asset,
        market_type=spot.market_type,
        product_type="perpetual",
        supports_short=True,
    )
    perpetual_ticker = MarketTicker(
        instrument=perpetual,
        observed_at=observed_at,
        last_price=Decimal("101"),
        bid_price=Decimal("100"),
        ask_price=Decimal("102"),
    )
    await store.save_ticker(perpetual_ticker)
    await store.save_candles((fixture_candle(perpetual, 0),))

    spot_ticker_after = await store.get_latest_ticker(spot)
    perpetual_ticker_after = await store.get_latest_ticker(perpetual)
    spot_candles_after = await store.get_candles(spot, "1m")
    perpetual_candles_after = await store.get_candles(perpetual, "1m")
    assert spot_ticker_after is not None
    assert perpetual_ticker_after is not None
    assert spot_ticker_after.last_price == Decimal("100")
    assert perpetual_ticker_after.last_price == Decimal("101")
    assert len(spot_candles_after) == 1
    assert len(perpetual_candles_after) == 1
    await store.close()

@pytest.mark.asyncio
async def test_historical_backfill_selects_exact_requested_symbols() -> None:
    btc_usdt = fixture_instrument("BTC", "USDT")
    eth_usdt = fixture_instrument("ETH", "USDT")
    xrp_usdt = fixture_instrument("XRP", "USDT")
    adapter = FakeHistoricalAdapter(
        instruments=(btc_usdt, eth_usdt, xrp_usdt),
        candles_by_symbol={
            "BTC/USDT": (fixture_candle(btc_usdt, 0),),
            "ETH/USDT": (fixture_candle(eth_usdt, 0),),
            "XRP/USDT": (fixture_candle(xrp_usdt, 0),),
        },
    )
    module = MarketIntelligenceModule(
        adapters=(adapter,),
        repository=SQLiteMarketDataStore(":memory:"),
    )
    start = datetime(2025, 1, 1, tzinfo=UTC)

    report = await module.backfill_historical_data(
        start_time=start,
        end_time=start + timedelta(minutes=2),
        timeframes=("1m",),
        exchange_id="fixture",
        quote_asset="USDT",
        max_instruments=2,
        symbols=("ETH/USDT", "BTC/USDT"),
        max_concurrent_series=1,
    )

    assert tuple(item.instrument.symbol for item in report.results) == (
        "ETH/USDT",
        "BTC/USDT",
    )
    assert adapter.requested == [("ETH/USDT", "1m"), ("BTC/USDT", "1m")]
    assert report.persisted_candles == 2
    await module.close()


@pytest.mark.asyncio
async def test_historical_backfill_rejects_unavailable_requested_symbol() -> None:
    btc_usdt = fixture_instrument("BTC", "USDT")
    adapter = FakeHistoricalAdapter((btc_usdt,), {})
    module = MarketIntelligenceModule(
        adapters=(adapter,),
        repository=SQLiteMarketDataStore(":memory:"),
    )
    start = datetime(2025, 1, 1, tzinfo=UTC)

    with pytest.raises(ExchangeAdapterError, match="ETH/USDT"):
        await module.backfill_historical_data(
            start_time=start,
            end_time=start + timedelta(minutes=2),
            timeframes=("1m",),
            exchange_id="fixture",
            symbols=("BTC/USDT", "ETH/USDT"),
        )
    assert adapter.requested == []
    await module.close()


@pytest.mark.asyncio
async def test_historical_backfill_rejects_invalid_symbol_selection() -> None:
    btc_usdt = fixture_instrument("BTC", "USDT")
    adapter = FakeHistoricalAdapter((btc_usdt,), {})
    module = MarketIntelligenceModule(
        adapters=(adapter,),
        repository=SQLiteMarketDataStore(":memory:"),
    )
    start = datetime(2025, 1, 1, tzinfo=UTC)
    end = start + timedelta(minutes=2)

    with pytest.raises(DomainValidationError):
        await module.backfill_historical_data(
            start_time=start,
            end_time=end,
            timeframes=("1m",),
            exchange_id="fixture",
            symbols=("BTC/USDT", "BTC/USDT"),
        )
    with pytest.raises(DomainValidationError):
        await module.backfill_historical_data(
            start_time=start,
            end_time=end,
            timeframes=("1m",),
            exchange_id="fixture",
            max_instruments=1,
            symbols=("BTC/USDT", "ETH/USDT"),
        )
    await module.close()




@pytest.mark.asyncio
async def test_partial_provider_candle_is_not_usable_or_complete() -> None:
    selected = fixture_instrument("BTC", "USDT")
    sample = fixture_candle(selected, 0)
    partial = Candle(
        instrument=selected,
        timeframe="1m",
        open_time=sample.open_time,
        close_time=sample.open_time + timedelta(seconds=30) - timedelta(milliseconds=1),
        open=sample.open,
        high=sample.high,
        low=sample.low,
        close=sample.close,
        base_volume=sample.base_volume,
        quote_volume=sample.quote_volume,
        trade_count=sample.trade_count,
        taker_buy_base_volume=sample.taker_buy_base_volume,
    )
    adapter = FakeHistoricalAdapter(
        (selected,),
        {"BTC/USDT": (partial,)},
    )
    store = SQLiteMarketDataStore(":memory:")
    module = MarketIntelligenceModule(adapters=(adapter,), repository=store)
    end = sample.open_time + timedelta(minutes=1)

    backfill = await module.backfill_historical_data(
        start_time=sample.open_time,
        end_time=end,
        timeframes=("1m",),
        exchange_id="fixture",
    )
    coverage = await module.audit_historical_coverage(
        selected,
        "1m",
        sample.open_time,
        end,
    )

    assert coverage.stored_candle_count == 0
    assert coverage.missing_candle_count == 1
    assert coverage.data_quality.partial_candles == 1
    assert not coverage.is_complete

    result = backfill.results[0]
    assert result.data_quality is not None
    assert result.data_quality.partial_candles == 1
    assert not result.is_usable

    await module.close()



@pytest.mark.parametrize(
    ("timeframe", "boundary", "offset"),
    (
        (
            "1w",
            datetime(2025, 1, 6, tzinfo=UTC),
            datetime(2025, 1, 6, 0, 0, 0, 1_000, tzinfo=UTC),
        ),
        (
            "1M",
            datetime(2025, 1, 1, tzinfo=UTC),
            datetime(2025, 1, 1, 0, 0, 0, 1_000, tzinfo=UTC),
        ),
    ),
)
def test_weekly_and_monthly_candle_opens_require_exact_boundary(
    timeframe: str,
    boundary: datetime,
    offset: datetime,
) -> None:
    assert _is_aligned_candle_open(boundary, timeframe)
    assert not _is_aligned_candle_open(offset, timeframe)


@pytest.mark.asyncio
async def test_historical_coverage_audit_reports_edge_and_internal_gaps() -> None:
    selected = fixture_instrument("BTC", "USDT")
    start = datetime(2025, 1, 1, tzinfo=UTC)
    adapter = FakeHistoricalAdapter((selected,), {})
    store = SQLiteMarketDataStore(":memory:")
    await store.save_candles(
        (
            fixture_candle(selected, 1),
            fixture_candle(selected, 2),
        )
    )
    module = MarketIntelligenceModule(adapters=(adapter,), repository=store)

    report = await module.audit_historical_coverage(
        selected,
        "1m",
        start,
        start + timedelta(minutes=5),
    )

    assert isinstance(report, HistoricalCoverageReport)
    assert report.expected_candle_count == 5
    assert report.stored_candle_count == 2
    assert report.missing_candle_count == 3
    assert report.unexpected_candle_count == 0
    assert report.coverage_percent == Decimal("40")
    assert report.first_expected_open_time == start
    assert report.last_expected_open_time == start + timedelta(minutes=4)
    assert report.first_stored_open_time == start + timedelta(minutes=1)
    assert report.last_stored_open_time == start + timedelta(minutes=2)
    assert tuple(
        (gap.start_open_time, gap.end_open_time, gap.missing_candle_count)
        for gap in report.missing_ranges
    ) == (
        (start, start, 1),
        (start + timedelta(minutes=3), start + timedelta(minutes=4), 2),
    )
    assert not report.is_complete
    await module.close()


@pytest.mark.asyncio
async def test_historical_coverage_audit_rejects_unaligned_start() -> None:
    selected = fixture_instrument("BTC", "USDT")
    module = MarketIntelligenceModule(
        adapters=(FakeHistoricalAdapter((selected,), {}),),
        repository=SQLiteMarketDataStore(":memory:"),
    )
    start = datetime(2025, 1, 1, tzinfo=UTC) + timedelta(seconds=1)

    with pytest.raises(DomainValidationError, match="align"):
        await module.audit_historical_coverage(
            selected,
            "1m",
            start,
            start + timedelta(minutes=2),
        )
    await module.close()




@pytest.mark.asyncio
async def test_historical_sync_repairs_a_shortened_stored_candle() -> None:
    selected = fixture_instrument("BTC", "USDT")
    complete = fixture_candle(selected, 0)
    partial = Candle(
        instrument=selected,
        timeframe="1m",
        open_time=complete.open_time,
        close_time=complete.open_time + timedelta(seconds=30) - timedelta(milliseconds=1),
        open=complete.open,
        high=complete.high,
        low=complete.low,
        close=complete.close,
        base_volume=complete.base_volume,
        quote_volume=complete.quote_volume,
    )
    adapter = FakeHistoricalAdapter((selected,), {"BTC/USDT": (complete,)})
    store = SQLiteMarketDataStore(":memory:")
    await store.save_candles((partial,))
    module = MarketIntelligenceModule(adapters=(adapter,), repository=store)

    end = complete.open_time + timedelta(minutes=1)
    report = await module.sync_historical_data(
        instruments=(selected,),
        start_time=complete.open_time,
        end_time=end,
        timeframes=("1m",),
        max_concurrent_series=1,
    )

    result = report.results[0]
    assert result.coverage_before.stored_candle_count == 0
    assert result.coverage_before.missing_candle_count == 1
    assert result.persisted_count == 1
    assert result.coverage_after.is_complete
    repaired = await store.get_candles(
        selected,
        "1m",
        start_time=complete.open_time,
        end_time=end,
    )
    assert len(repaired) == 1
    assert repaired[0].close_time == complete.close_time
    await module.close()


@pytest.mark.asyncio
async def test_binance_sync_fetches_a_single_missing_candle_range() -> None:
    selected = instrument()
    existing = (candle(0), candle(2))
    missing = candle(1)
    request_urls: list[httpx.URL] = []

    payload = [[
        int(missing.open_time.timestamp() * 1000),
        str(missing.open),
        str(missing.high),
        str(missing.low),
        str(missing.close),
        str(missing.base_volume),
        int(missing.close_time.timestamp() * 1000),
        str(missing.quote_volume),
        missing.trade_count or 0,
        str(missing.taker_buy_base_volume or Decimal("0")),
        "0",
    ]]

    async def handler(request: httpx.Request) -> httpx.Response:
        request_urls.append(request.url)
        return httpx.Response(200, json=payload)

    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(handler),
    )
    adapter = BinanceSpotAdapter(client=client)
    store = SQLiteMarketDataStore(":memory:")
    await store.save_candles(existing)
    module = MarketIntelligenceModule(
        adapters=(adapter,),
        repository=store,
    )

    start = existing[0].open_time
    end = existing[-1].close_time
    report = await module.sync_historical_data(
        instruments=(selected,),
        start_time=start,
        end_time=end,
        timeframes=("1m",),
        page_size=10,
        max_concurrent_series=1,
    )

    assert report.complete_series == 1
    assert report.failed_series == 0
    assert report.persisted_candles == 1
    assert len(request_urls) == 1
    assert int(request_urls[0].params["startTime"]) == int(
        missing.open_time.timestamp() * 1000
    )
    assert int(request_urls[0].params["endTime"]) == int(
        missing.close_time.timestamp() * 1000
    )
    stored = await store.get_candles(
        selected,
        "1m",
        start_time=start,
        end_time=end,
    )
    assert len(stored) == 3

    await module.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_historical_sync_fills_only_missing_ranges_and_is_idempotent() -> None:
    selected = fixture_instrument("BTC", "USDT")
    start = datetime(2025, 1, 1, tzinfo=UTC)
    all_candles = tuple(fixture_candle(selected, index) for index in range(5))
    adapter = FakeHistoricalAdapter(
        (selected,),
        {"BTC/USDT": all_candles},
    )
    store = SQLiteMarketDataStore(":memory:")
    await store.save_candles((all_candles[1], all_candles[2]))
    module = MarketIntelligenceModule(adapters=(adapter,), repository=store)

    report = await module.sync_historical_data(
        instruments=(selected,),
        start_time=start,
        end_time=start + timedelta(minutes=5),
        timeframes=("1m",),
        page_size=2,
        max_concurrent_series=1,
    )

    assert isinstance(report, HistoricalSyncReport)
    assert report.series_count == 1
    assert report.complete_series == 1
    assert report.failed_series == 0
    assert report.persisted_candles == 3
    assert report.persisted_pages == 2
    result = report.results[0]
    assert result.coverage_before.coverage_percent == Decimal("40")
    assert result.coverage_after.is_complete
    assert result.coverage_after.stored_candle_count == 5
    assert result.error is None
    assert tuple(
        (window[2], window[3]) for window in adapter.requested_windows
    ) == (
        (
            start,
            start + timedelta(minutes=1) - timedelta(milliseconds=1),
        ),
        (
            start + timedelta(minutes=3),
            start + timedelta(minutes=5) - timedelta(milliseconds=1),
        ),
    )

    request_count = len(adapter.requested_windows)
    repeated = await module.sync_historical_data(
        instruments=(selected,),
        start_time=start,
        end_time=start + timedelta(minutes=5),
        timeframes=("1m",),
        page_size=2,
        max_concurrent_series=1,
    )
    assert repeated.complete_series == 1
    assert repeated.persisted_candles == 0
    assert repeated.received_candles == 0
    assert len(adapter.requested_windows) == request_count
    await module.close()


@pytest.mark.asyncio
async def test_historical_sync_resumes_from_last_committed_page_after_failure() -> None:
    selected = fixture_instrument("BTC", "USDT")
    start = datetime(2025, 1, 1, tzinfo=UTC)
    all_candles = tuple(fixture_candle(selected, index) for index in range(5))
    adapter = FakeHistoricalAdapter(
        (selected,),
        {"BTC/USDT": all_candles},
    )
    adapter.fail_on_calls = frozenset({2})
    module = MarketIntelligenceModule(
        adapters=(adapter,),
        repository=SQLiteMarketDataStore(":memory:"),
    )

    interrupted = await module.sync_historical_data(
        instruments=(selected,),
        start_time=start,
        end_time=start + timedelta(minutes=5),
        timeframes=("1m",),
        page_size=2,
        max_concurrent_series=1,
    )
    first_result = interrupted.results[0]
    assert interrupted.failed_series == 1
    assert first_result.error is not None
    assert first_result.persisted_count == 2
    assert first_result.pages_persisted == 1
    assert first_result.coverage_after.stored_candle_count == 2
    assert not first_result.is_complete

    adapter.fail_on_calls = frozenset()
    resumed = await module.sync_historical_data(
        instruments=(selected,),
        start_time=start,
        end_time=start + timedelta(minutes=5),
        timeframes=("1m",),
        page_size=2,
        max_concurrent_series=1,
    )
    second_result = resumed.results[0]
    assert resumed.complete_series == 1
    assert second_result.coverage_before.stored_candle_count == 2
    assert second_result.persisted_count == 3
    assert second_result.coverage_after.stored_candle_count == 5
    assert second_result.coverage_after.is_complete
    # The resumed run starts at the first candle not committed by the failed run.
    assert adapter.requested_windows[2][2] == start + timedelta(minutes=2)
    stored = await module.repository.get_candles(
        selected,
        "1m",
        start_time=start,
        end_time=start + timedelta(minutes=5),
    )
    assert len(stored) == 5
    await module.close()


@pytest.mark.asyncio
async def test_historical_sync_limit_leaves_a_restartable_partial_series() -> None:
    selected = fixture_instrument("BTC", "USDT")
    start = datetime(2025, 1, 1, tzinfo=UTC)
    all_candles = tuple(fixture_candle(selected, index) for index in range(5))
    adapter = FakeHistoricalAdapter((selected,), {"BTC/USDT": all_candles})
    module = MarketIntelligenceModule(
        adapters=(adapter,),
        repository=SQLiteMarketDataStore(":memory:"),
    )

    limited = await module.sync_historical_data(
        instruments=(selected,),
        start_time=start,
        end_time=start + timedelta(minutes=5),
        timeframes=("1m",),
        page_size=2,
        max_new_candles_per_series=2,
        max_concurrent_series=1,
    )
    result = limited.results[0]
    assert result.persisted_count == 2
    assert result.truncated_by_limit
    assert result.coverage_after.stored_candle_count == 2
    assert not result.is_complete

    resumed = await module.sync_historical_data(
        instruments=(selected,),
        start_time=start,
        end_time=start + timedelta(minutes=5),
        timeframes=("1m",),
        page_size=2,
        max_concurrent_series=1,
    )
    assert resumed.complete_series == 1
    assert resumed.persisted_candles == 3
    await module.close()


@pytest.mark.asyncio
async def test_historical_sync_rejects_duplicate_instruments_and_unaligned_range() -> None:
    selected = fixture_instrument("BTC", "USDT")
    module = MarketIntelligenceModule(
        adapters=(FakeHistoricalAdapter((selected,), {}),),
        repository=SQLiteMarketDataStore(":memory:"),
    )
    start = datetime(2025, 1, 1, tzinfo=UTC)

    with pytest.raises(DomainValidationError, match="duplicates"):
        await module.sync_historical_data(
            instruments=(selected, selected),
            start_time=start,
            end_time=start + timedelta(minutes=2),
            timeframes=("1m",),
        )
    with pytest.raises(DomainValidationError, match="align"):
        await module.sync_historical_data(
            instruments=(selected,),
            start_time=start + timedelta(seconds=1),
            end_time=start + timedelta(minutes=2),
            timeframes=("1m",),
        )
    await module.close()
