"""Tests for the MARKET INTELLIGENCE primary module."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sqlite3
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

import crypto_trader.market_intelligence as market_intelligence_module
from crypto_trader.corporate_actions import (
    CorporateActionCatalogue,
    CorporateActionCoverage,
    CorporateActionDiagnostics,
    CorporateActionEvent,
    CorporateActionWindowRejected,
)
from crypto_trader.foundation import (
    DomainValidationError,
    Instrument,
    MarketObservation,
    MarketTicker,
)
from crypto_trader.market_intelligence import (
    AsyncRequestPacer,
    BinanceSpotAdapter,
    Candle,
    ExchangeAdapterError,
    ExchangeAdapterRegistry,
    ExchangeCapabilities,
    ExchangeRateLimitError,
    InsufficientMarketDataError,
    MarketContextEngine,
    MarketDataNormalizationError,
    MarketDataQualityValidator,
    MarketDataStoreError,
    MarketFeatureEngine,
    MarketInactivityInterval,
    MarketIntelligenceConfig,
    MarketIntelligenceModule,
    OrderBookLevel,
    OrderBookSnapshot,
    SpotDepthFeatureProvider,
    SpotMicrostructureFeatureProvider,
    SQLiteMarketDataStore,
    TrendRegime,
    UnsupportedInstrumentError,
    VolatilityRegime,
    _SequenceValidatedDepthBook,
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
        taker_buy_quote_volume=price * Decimal("5"),
    )



def _live_analysis_catalogue(
    selected: Instrument,
    effective_at: datetime,
) -> CorporateActionCatalogue:
    verified_at = datetime.now(UTC) - timedelta(minutes=1)
    source = "https://www.binance.com/en/support/announcement/detail/test-live-action"
    event = CorporateActionEvent(
        event_id="live-analysis-split",
        exchange_id=selected.exchange_id,
        market_type=selected.market_type,
        product_type=selected.product_type,
        symbol=selected.symbol,
        action_type="stock_split",
        effective_at=effective_at,
        announced_at=effective_at - timedelta(hours=1),
        retrieved_at=verified_at,
        verified_at=verified_at,
        source_url=source,
        price_adjustment_factor=Decimal("10"),
    )
    coverage = CorporateActionCoverage(
        exchange_id=selected.exchange_id,
        market_type=selected.market_type,
        product_type=selected.product_type,
        symbol=selected.symbol,
        coverage_start=datetime(2024, 12, 1, tzinfo=UTC),
        coverage_end=datetime(2025, 2, 1, tzinfo=UTC),
        complete=True,
        retrieved_at=verified_at,
        verified_at=verified_at,
        valid_until=datetime.now(UTC) + timedelta(days=1),
        source_url=source,
    )
    return CorporateActionCatalogue(
        version="market-live-test-v1",
        generated_at=verified_at,
        events=(event,),
        coverage=(coverage,),
    )


@pytest.mark.asyncio
async def test_live_market_analysis_fails_closed_without_corporate_action_coverage() -> None:
    selected = instrument()
    diagnostics = CorporateActionDiagnostics()
    market = MarketIntelligenceModule(
        adapters=(),
        repository=SQLiteMarketDataStore(":memory:"),
        corporate_action_diagnostics=diagnostics,
    )
    try:
        with pytest.raises(CorporateActionWindowRejected) as rejected:
            await market.analyse(selected, "1m", tuple(candle(index) for index in range(25)))
        assert rejected.value.assessment.reason == "coverage_missing"
        assert diagnostics.to_payload()["totals_by_stage"] == {
            "live_feature_lookback": 1
        }
    finally:
        await market.close()


@pytest.mark.asyncio
async def test_live_analysis_rejects_straddling_and_accepts_post_action_window() -> None:
    selected = instrument()
    rows = tuple(candle(index) for index in range(25))
    diagnostics = CorporateActionDiagnostics()
    crossing_market = MarketIntelligenceModule(
        adapters=(),
        repository=SQLiteMarketDataStore(":memory:"),
        corporate_action_catalogue=_live_analysis_catalogue(
            selected, rows[10].open_time
        ),
        corporate_action_diagnostics=diagnostics,
    )
    try:
        with pytest.raises(CorporateActionWindowRejected) as rejected:
            await crossing_market.analyse(selected, "1m", rows)
        assert rejected.value.assessment.reason == "corporate_action_boundary"
    finally:
        await crossing_market.close()

    post_action_diagnostics = CorporateActionDiagnostics()
    post_action_market = MarketIntelligenceModule(
        adapters=(),
        repository=SQLiteMarketDataStore(":memory:"),
        corporate_action_catalogue=_live_analysis_catalogue(
            selected, rows[0].open_time
        ),
        corporate_action_diagnostics=post_action_diagnostics,
    )
    try:
        analysis = await post_action_market.analyse(selected, "1m", rows)
        assert analysis.features.as_of == rows[-1].close_time
        assert post_action_diagnostics.to_payload()["total_exclusions"] == 0
    finally:
        await post_action_market.close()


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
            {
                "symbol": "牛来USDT",
                "baseAsset": "牛来",
                "quoteAsset": "USDT",
                "status": "TRADING",
                "isSpotTradingAllowed": True,
                "filters": [],
            },
            {
                "symbol": "币安人生USDT",
                "baseAsset": "币安人生",
                "quoteAsset": "USDT",
                "status": "TRADING",
                "isSpotTradingAllowed": True,
                "filters": [],
            },
            {
                "symbol": "WRONGUSDT",
                "baseAsset": "OTHER",
                "quoteAsset": "USDT",
                "status": "TRADING",
                "isSpotTradingAllowed": True,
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
    assert len(found) == 3
    assert [item.symbol for item in found] == [
        "BTC/USDT",
        "牛来/USDT",
        "币安人生/USDT",
    ]
    assert found[0].min_notional == Decimal("5")
    assert found[0].supports_short is False
    from crypto_trader.market_intelligence import _binance_symbol

    assert _binance_symbol(found[1]) == "牛来USDT"
    assert _binance_symbol(found[2]) == "币安人生USDT"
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
async def test_binance_fetches_all_spot_book_tickers_without_symbol_filter() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.url.path == "/api/v3/ticker/bookTicker"
        assert request.url.query == b""
        return httpx.Response(
            200,
            json=[
                {
                    "symbol": "BTCUSDT",
                    "bidPrice": "99",
                    "bidQty": "2",
                    "askPrice": "101",
                    "askQty": "3",
                }
            ],
        )

    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(handler),
    )
    adapter = BinanceSpotAdapter(client=client)
    tickers = await adapter.get_all_spot_book_tickers()
    assert calls == 1
    assert len(tickers) == 1
    assert tickers[0]["symbol"] == "BTCUSDT"
    assert tickers[0]["bidPrice"] == "99"
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_market_quote_snapshot_capture_is_idempotent_within_bucket(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    exchange_info = {
        "symbols": [
            {
                "symbol": "BTCUSDT",
                "baseAsset": "BTC",
                "quoteAsset": "USDT",
                "status": "TRADING",
                "isSpotTradingAllowed": True,
                "filters": [],
            },
            {
                "symbol": "ETHUSDT",
                "baseAsset": "ETH",
                "quoteAsset": "USDT",
                "status": "TRADING",
                "isSpotTradingAllowed": True,
                "filters": [],
            },
            {
                "symbol": "SOLUSDT",
                "baseAsset": "SOL",
                "quoteAsset": "USDT",
                "status": "TRADING",
                "isSpotTradingAllowed": True,
                "filters": [],
            },
            {
                "symbol": "BNBUSDT",
                "baseAsset": "BNB",
                "quoteAsset": "USDT",
                "status": "TRADING",
                "isSpotTradingAllowed": True,
                "filters": [],
            },
        ]
    }
    calls: list[str] = []
    quote_snapshot_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal quote_snapshot_calls
        calls.append(request.url.path)
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(200, json=exchange_info)
        if request.url.path == "/api/v3/ticker/bookTicker":
            quote_snapshot_calls += 1
            assert request.url.query == b""
            return httpx.Response(
                200,
                json=[
                    {
                        "symbol": "BTCUSDT",
                        "bidPrice": "99" if quote_snapshot_calls == 1 else "98",
                        "bidQty": "2",
                        "askPrice": "101",
                        "askQty": "3",
                    },
                    {
                        "symbol": "ETHUSDT",
                        "bidPrice": "102",
                        "bidQty": "4",
                        "askPrice": "101",
                        "askQty": "5",
                    },
                    {
                        "symbol": "BNBUSDT",
                        "bidPrice": "600",
                        "bidQty": "2",
                        "askPrice": "600",
                        "askQty": "3",
                    },
                    {
                        "symbol": "SOLUSDT",
                        "bidPrice": "99",
                        "bidQty": "2",
                        "askPrice": "101",
                        "askQty": "3",
                    },
                    {
                        "symbol": "SOLUSDT",
                        "bidPrice": "98",
                        "bidQty": "2",
                        "askPrice": "102",
                        "askQty": "3",
                    },
                ],
            )
        pytest.fail(f"Unexpected Binance endpoint: {request.url.path}")

    config = MarketIntelligenceConfig(
        spot_quote_snapshot_capture_enabled=True,
    )
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(handler),
    )
    adapter = BinanceSpotAdapter(config=config, client=client)
    repository = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(
        config=config,
        adapters=(adapter,),
        repository=repository,
    )
    bucket_start_ms = int(datetime(2025, 1, 1, tzinfo=UTC).timestamp() * 1000)
    receive_times = iter((bucket_start_ms + 10_000, bucket_start_ms + 40_000))
    original_to_milliseconds = market_intelligence_module._to_milliseconds

    def controlled_receive_time(value: datetime, field: str) -> int:
        if field == "Spot quote snapshot receive time":
            return next(receive_times)
        return original_to_milliseconds(value, field)

    monkeypatch.setattr(
        market_intelligence_module, "_to_milliseconds", controlled_receive_time
    )

    caplog.set_level(logging.WARNING, logger="crypto_trader.market")

    first_summary = await market.capture_spot_quote_snapshots("1m", ("USDT",))
    summary = await market.capture_spot_quote_snapshots("1m", ("USDT",))
    assert first_summary["bucket_start_ms"] == summary["bucket_start_ms"]
    stored = await repository.get_observations(
        instrument=instrument(),
        datasets=("spot_quote_snapshot_1m",),
        limit=10,
    )
    eth = Instrument(
        exchange_id="binance",
        symbol="ETH/USDT",
        base_asset="ETH",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
    )
    invalid = await repository.get_observations(
        instrument=eth,
        datasets=("spot_quote_snapshot_1m",),
        limit=10,
    )
    bnb = Instrument(
        exchange_id="binance",
        symbol="BNB/USDT",
        base_asset="BNB",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
    )
    locked = await repository.get_observations(
        instrument=bnb,
        datasets=("spot_quote_snapshot_1m",),
        limit=10,
    )

    assert calls.count("/api/v3/ticker/bookTicker") == 2
    assert summary["status"] == "captured"
    assert summary["selected_instruments"] == 4
    assert summary["observations_saved"] == 1
    assert summary["invalid_quotes"] == 2
    assert summary["duplicate_symbols"] == 1
    assert summary["missing_symbols"] == 0
    assert len(stored) == 1
    assert stored[0].instrument == instrument()
    assert stored[0].payload["best_bid"] == "98"
    assert stored[0].payload["best_ask"] == "101"
    assert stored[0].external_id == "BTCUSDT:1m:" + str(summary["bucket_start_ms"])
    assert stored[0].observed_at.isoformat() == summary["observed_at"]
    assert invalid == ()
    assert locked == ()
    warning_messages = [
        record.getMessage()
        for record in caplog.records
        if record.name == "crypto_trader.market"
        and record.levelno == logging.WARNING
    ]
    assert len(warning_messages) == 2
    assert all("2 invalid, 1 duplicate." in message for message in warning_messages)

    await market.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_successful_spot_quote_snapshot_summary_is_debug_only(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    config = MarketIntelligenceConfig(spot_quote_snapshot_capture_enabled=True)
    logger_name = "test.successful_spot_quote_snapshot"
    logger = logging.getLogger(logger_name)
    repository = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(
        config=config,
        adapters=(),
        repository=repository,
        logger=logger,
    )

    class Adapter:
        async def get_all_spot_book_tickers(self) -> tuple[dict[str, str], ...]:
            return (
                {
                    "symbol": "BTCUSDT",
                    "bidPrice": "99",
                    "bidQty": "2",
                    "askPrice": "101",
                    "askQty": "3",
                },
            )

    async def discover_instruments(**_kwargs: object) -> tuple[Instrument, ...]:
        return (instrument(),)

    monkeypatch.setattr(market, "discover_instruments", discover_instruments)
    monkeypatch.setattr(market, "select_adapter", lambda *_args: Adapter())
    caplog.set_level(logging.DEBUG, logger=logger_name)

    try:
        summary = await market.capture_spot_quote_snapshots("1m", ("USDT",))
        records = [record for record in caplog.records if record.name == logger_name]

        assert summary["status"] == "captured"
        assert summary["observations_saved"] == 1
        assert len(records) == 1
        assert records[0].levelno == logging.DEBUG
        assert "1/1 symbols, 0 missing, 0 invalid, 0 duplicate" in records[0].getMessage()
    finally:
        await market.close()


@pytest.mark.asyncio
async def test_binance_aggregate_trade_check_distinguishes_empty_and_nonempty_windows() -> None:
    calls = 0
    start = datetime(2025, 1, 1, tzinfo=UTC)
    end = start + timedelta(hours=1)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.url.path == "/api/v3/aggTrades"
        assert request.url.params["symbol"] == "BTCUSDT"
        assert request.url.params["startTime"] == str(int(start.timestamp() * 1000))
        assert request.url.params["endTime"] == str(int(end.timestamp() * 1000) - 1)
        assert request.url.params["limit"] == "1"
        return httpx.Response(
            200,
            json=(
                []
                if calls == 1
                else [{"T": int((start + timedelta(minutes=2)).timestamp() * 1000)}]
            ),
        )

    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(handler),
    )
    adapter = BinanceSpotAdapter(client=client)
    assert await adapter.has_aggregate_trades(instrument(), start, end) is False
    assert await adapter.has_aggregate_trades(instrument(), start, end) is True
    assert calls == 2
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


def test_quality_validator_rejects_missing_intervals_without_other_errors() -> None:
    report = MarketDataQualityValidator().validate_candles(
        instrument(), "1m", (candle(0), candle(1), candle(4))
    )
    assert report.missing_intervals == 2
    assert report.is_valid is False
    assert any(
        issue.code == "missing_intervals" and issue.severity == "error"
        for issue in report.issues
    )


def test_quality_validator_accepts_only_fully_verified_inactive_gaps() -> None:
    candles = (candle(0), candle(1), candle(4))
    interval = MarketInactivityInterval(
        instrument=instrument(),
        timeframe="1m",
        start_time=candles[1].close_time + timedelta(milliseconds=1),
        end_time=candles[2].open_time,
        verified_at=datetime.now(UTC),
    )

    report = MarketDataQualityValidator().validate_candles(
        instrument(), "1m", candles, verified_inactive_intervals=(interval,)
    )

    assert report.missing_intervals == 0
    assert report.verified_inactive_candles == 2
    assert report.is_valid is True
    assert any(issue.code == "verified_inactivity" for issue in report.issues)

    incomplete_evidence = replace(
        interval,
        end_time=interval.end_time - timedelta(milliseconds=1),
    )
    unresolved = MarketDataQualityValidator().validate_candles(
        instrument(), "1m", candles, verified_inactive_intervals=(incomplete_evidence,)
    )
    assert unresolved.missing_intervals == 2
    assert unresolved.is_valid is False


def test_quality_validator_accepts_ordered_complete_series() -> None:
    report = MarketDataQualityValidator().validate_candles(
        instrument(), "1m", tuple(candle(index) for index in range(5))
    )
    assert report.is_valid is True
    assert report.score == Decimal("100")


def test_quality_validator_rejects_irregular_candle_cadence() -> None:
    first = candle(0)
    next_candle = candle(1)
    shifted = replace(
        next_candle,
        open_time=next_candle.open_time + timedelta(seconds=10),
    )

    report = MarketDataQualityValidator().validate_candles(
        instrument(), "1m", (first, shifted)
    )

    assert report.is_valid is False
    assert report.irregular_intervals == 1
    assert report.misaligned_timestamps == 1
    assert any(issue.code == "irregular_intervals" for issue in report.issues)
    assert any(issue.code == "misaligned_timestamps" for issue in report.issues)


def test_quality_validator_counts_calendar_month_gaps() -> None:
    def monthly_candle(open_time: datetime) -> Candle:
        return Candle(
            instrument=instrument(),
            timeframe="1M",
            open_time=open_time,
            close_time=open_time + timedelta(days=1) - timedelta(milliseconds=1),
            open=Decimal("100"),
            high=Decimal("102"),
            low=Decimal("99"),
            close=Decimal("101"),
            base_volume=Decimal("10"),
            quote_volume=Decimal("1000"),
        )

    # A normal January-to-February transition is 31 days, not a missing candle.
    consecutive = MarketDataQualityValidator().validate_candles(
        instrument(),
        "1M",
        (
            monthly_candle(datetime(2025, 1, 1, tzinfo=UTC)),
            monthly_candle(datetime(2025, 2, 1, tzinfo=UTC)),
        ),
    )
    assert consecutive.is_valid is True
    assert consecutive.missing_intervals == 0

    # February-to-April is 59 days. The March candle is missing even though
    # a fixed 30-day approximation would under-count the gap.
    missing = MarketDataQualityValidator().validate_candles(
        instrument(),
        "1M",
        (
            monthly_candle(datetime(2025, 2, 1, tzinfo=UTC)),
            monthly_candle(datetime(2025, 4, 1, tzinfo=UTC)),
        ),
    )
    assert missing.is_valid is False
    assert missing.missing_intervals == 1
    assert any(issue.code == "missing_intervals" for issue in missing.issues)


def test_quality_validator_requires_monday_weekly_boundaries() -> None:
    def weekly_candle(open_time: datetime) -> Candle:
        return Candle(
            instrument=instrument(),
            timeframe="1w",
            open_time=open_time,
            close_time=open_time + timedelta(weeks=1) - timedelta(milliseconds=1),
            open=Decimal("100"),
            high=Decimal("102"),
            low=Decimal("99"),
            close=Decimal("101"),
            base_volume=Decimal("10"),
            quote_volume=Decimal("1000"),
        )

    valid = MarketDataQualityValidator().validate_candles(
        instrument(),
        "1w",
        (
            weekly_candle(datetime(2025, 1, 6, tzinfo=UTC)),
            weekly_candle(datetime(2025, 1, 13, tzinfo=UTC)),
        ),
    )
    assert valid.is_valid is True

    shifted = MarketDataQualityValidator().validate_candles(
        instrument(),
        "1w",
        (
            weekly_candle(datetime(2025, 1, 7, tzinfo=UTC)),
            weekly_candle(datetime(2025, 1, 14, tzinfo=UTC)),
        ),
    )
    assert shifted.is_valid is False
    assert shifted.misaligned_timestamps == 2


def test_feature_engine_excludes_quote_and_order_book_after_feature_as_of() -> None:
    rows = tuple(candle(index) for index in range(25))
    as_of = rows[-1].close_time
    future_time = as_of + timedelta(seconds=1)
    quote = MarketTicker(
        instrument=instrument(),
        observed_at=future_time,
        last_price=Decimal("125"),
        bid_price=Decimal("124"),
        ask_price=Decimal("126"),
    )
    book = OrderBookSnapshot(
        instrument=instrument(),
        observed_at=future_time,
        bids=(OrderBookLevel(Decimal("124"), Decimal("10")),),
        asks=(OrderBookLevel(Decimal("126"), Decimal("5")),),
    )

    features = MarketFeatureEngine().calculate(
        instrument(), "1m", rows, ticker=quote, order_book=book
    )

    assert features.as_of == as_of
    assert features.latest_spread_percent is None
    assert features.order_book_imbalance is None


def test_feature_engine_accepts_quote_and_order_book_available_at_as_of() -> None:
    rows = tuple(candle(index) for index in range(25))
    as_of = rows[-1].close_time
    quote = MarketTicker(
        instrument=instrument(),
        observed_at=as_of,
        last_price=Decimal("125"),
        bid_price=Decimal("124"),
        ask_price=Decimal("126"),
    )
    book = OrderBookSnapshot(
        instrument=instrument(),
        observed_at=as_of,
        bids=(OrderBookLevel(Decimal("124"), Decimal("10")),),
        asks=(OrderBookLevel(Decimal("126"), Decimal("5")),),
    )

    features = MarketFeatureEngine().calculate(
        instrument(), "1m", rows, ticker=quote, order_book=book
    )

    assert features.as_of == as_of
    assert features.latest_spread_percent == book.spread_percent
    assert features.order_book_imbalance == book.quantity_imbalance


def test_feature_engine_calculates_indicators_after_warmup() -> None:
    candles = tuple(candle(index) for index in range(25))
    features = MarketFeatureEngine().calculate(instrument(), "1m", candles)
    assert features.sma_5 is not None
    assert features.sma_20 is not None
    assert features.rsi_14 == Decimal("100")
    assert features.atr_14 is not None
    assert features.volume_ratio_20 is not None
    assert features.return_1 is not None


def test_feature_engine_rsi_and_atr_match_wilder_reference_values() -> None:
    prices = (
        100, 101, 102, 101, 100, 98, 99, 100, 102, 103,
        101, 100, 99, 98, 100, 102, 104, 103, 105, 107,
        106, 108, 110, 109, 111,
    )
    history = tuple(
        replace(
            candle(index, str(price)),
            high=Decimal(price) + Decimal(2 + (index % 3)),
            low=Decimal(price) - Decimal(1 + (index % 2)),
        )
        for index, price in enumerate(prices)
    )

    features = MarketFeatureEngine().calculate(instrument(), "1m", history)

    assert features.rsi_14 is not None
    assert abs(
        features.rsi_14 - Decimal("68.72809598638468300732642275")
    ) < Decimal("1e-25")
    assert features.atr_14 is not None
    assert abs(
        features.atr_14 - Decimal("4.761604963214828141076732507")
    ) < Decimal("1e-25")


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
    assert loaded[0].taker_buy_quote_volume == candles[0].taker_buy_quote_volume
    await store.close()


@pytest.mark.asyncio
async def test_latest_ticker_lookup_is_scoped_by_market_and_product() -> None:
    store = SQLiteMarketDataStore(":memory:")
    spot = instrument()
    future = replace(spot, product_type="future", supports_short=True)
    observed_at = datetime(2025, 1, 1, tzinfo=UTC)

    await store.save_ticker(
        MarketTicker(
            instrument=spot,
            observed_at=observed_at,
            last_price=Decimal("100"),
        )
    )
    await store.save_ticker(
        MarketTicker(
            instrument=future,
            observed_at=observed_at + timedelta(minutes=1),
            last_price=Decimal("200"),
        )
    )

    spot_latest = await store.get_latest_ticker(spot)
    future_latest = await store.get_latest_ticker(future)

    assert spot_latest is not None
    assert spot_latest.instrument.product_type == "spot"
    assert spot_latest.last_price == Decimal("100")
    assert future_latest is not None
    assert future_latest.instrument.product_type == "future"
    assert future_latest.last_price == Decimal("200")
    await store.close()


@pytest.mark.asyncio
async def test_sqlite_store_round_trips_verified_inactivity_intervals() -> None:
    store = SQLiteMarketDataStore(":memory:")
    selected = instrument()
    start = datetime(2025, 1, 1, tzinfo=UTC)
    interval = MarketInactivityInterval(
        instrument=selected,
        timeframe="1m",
        start_time=start,
        end_time=start + timedelta(minutes=15),
        verified_at=start + timedelta(days=1),
    )
    await store.save_inactive_interval(interval)

    restored = await store.get_inactive_intervals(
        selected,
        "1m",
        start_time=start + timedelta(minutes=5),
        end_time=start + timedelta(minutes=10),
    )
    assert restored == (interval,)
    assert await store.get_inactive_intervals(
        selected, "1h", start_time=start, end_time=start + timedelta(minutes=15)
    ) == ()
    await store.close()


@pytest.mark.asyncio
async def test_market_module_verifies_and_persists_zero_trade_gaps() -> None:
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=[])
        ),
    )
    adapter = BinanceSpotAdapter(client=client)
    repository = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(adapters=(adapter,), repository=repository)
    candles = (candle(0), candle(1), candle(4))

    verified = await market.verify_inactive_candle_gaps(
        instrument(), "1m", candles
    )
    report = MarketDataQualityValidator().validate_candles(
        instrument(), "1m", candles, verified_inactive_intervals=verified
    )

    assert len(verified) == 1
    assert verified[0].start_time == candles[1].close_time + timedelta(milliseconds=1)
    assert verified[0].end_time == candles[2].open_time
    assert report.is_valid is True
    assert report.verified_inactive_candles == 2
    await market.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_market_analysis_accepts_persisted_verified_inactive_candle_gaps() -> None:
    selected = instrument()
    candles = (candle(0), candle(1), candle(4), candle(5), candle(6))
    repository = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(
        adapters=(BinanceSpotAdapter(),),
        repository=repository,
        corporate_action_catalogue=_live_analysis_catalogue(
            selected, candles[0].open_time
        ),
    )
    inactive_interval = MarketInactivityInterval(
        instrument=selected,
        timeframe="1m",
        start_time=candles[1].close_time + timedelta(milliseconds=1),
        end_time=candles[2].open_time,
        verified_at=datetime.now(UTC),
    )
    await repository.save_inactive_interval(inactive_interval)

    try:
        analysis = await market.analyse(selected, "1m", candles)
        assert analysis.quality.is_valid
        assert analysis.quality.missing_intervals == 0
        assert analysis.quality.verified_inactive_candles == 2
        assert any(
            issue.code == "verified_inactivity"
            for issue in analysis.quality.issues
        )
    finally:
        await market.close()


@pytest.mark.asyncio
async def test_market_analysis_rejects_unverified_inactive_candle_gaps() -> None:
    selected = instrument()
    candles = (candle(0), candle(1), candle(4), candle(5), candle(6))
    repository = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(
        adapters=(BinanceSpotAdapter(),),
        repository=repository,
    )

    try:
        with pytest.raises(
            InsufficientMarketDataError,
            match="Candle series failed data-quality validation",
        ):
            await market.analyse(selected, "1m", candles)
    finally:
        await market.close()


@pytest.mark.asyncio
async def test_sqlite_store_writes_to_existing_market_scoped_candle_schema(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "market_scoped.sqlite3"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE market_candles (
                exchange_id TEXT NOT NULL,
                market_type TEXT NOT NULL,
                product_type TEXT NOT NULL,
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
                PRIMARY KEY (
                    exchange_id, market_type, product_type, symbol, timeframe, open_time_ms
                )
            )
            """
        )

    store = SQLiteMarketDataStore(database_path)
    try:
        selected_candle = candle(0)
        await store.save_candles((selected_candle,))
        loaded = await store.get_candles(instrument(), "1m")
        assert loaded == (selected_candle,)
        scope = store._connection.execute(
            "SELECT market_type, product_type FROM market_candles"
        ).fetchone()
        assert scope is not None
        assert tuple(scope) == ("crypto", "spot")
    finally:
        await store.close()


@pytest.mark.asyncio
async def test_sqlite_store_migrates_legacy_candle_schema_without_scope_columns(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "legacy_market.sqlite3"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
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
            )
            """
        )

    store = SQLiteMarketDataStore(database_path)
    try:
        columns = {
            str(row["name"])
            for row in store._connection.execute("PRAGMA table_info(market_candles)")
        }
        assert {"market_type", "product_type", "taker_buy_quote_volume"}.issubset(
            columns
        )
        candle_index_columns = tuple(
            str(row["name"])
            for row in store._connection.execute(
                "PRAGMA index_info('idx_candles_range')"
            )
        )
        assert candle_index_columns == (
            "exchange_id",
            "market_type",
            "product_type",
            "symbol",
            "timeframe",
            "open_time_ms",
        )
        selected_candle = candle(1)
        await store.save_candles((selected_candle,))
        assert await store.get_candles(instrument(), "1m") == (selected_candle,)
    finally:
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
    ("base_asset", "quote_asset"),
    [("牛来", "USDT"), ("币安人生", "USDT")],
)
def test_binance_symbol_supports_unicode_spot_assets(
    base_asset: str,
    quote_asset: str,
) -> None:
    from crypto_trader.market_intelligence import _binance_symbol

    selected = Instrument(
        exchange_id="binance",
        symbol=f"{base_asset}/{quote_asset}",
        base_asset=base_asset,
        quote_asset=quote_asset,
    )
    assert _binance_symbol(selected) == f"{base_asset}{quote_asset}"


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


def test_quote_notional_flow_can_differ_from_base_quantity_flow() -> None:
    history = tuple(
        replace(
            candle(index),
            base_volume=Decimal("10"),
            taker_buy_base_volume=Decimal("5"),
            quote_volume=Decimal(str((index + 1) * 100)),
            taker_buy_quote_volume=Decimal(str((80, 60, 60)[index])),
        )
        for index in range(3)
    )
    features = MarketFeatureEngine().calculate(instrument(), "1m", history)

    # Base quantity is exactly 50/50, while taker buys represent only 200 of
    # the 600 quote units traded over these candles.
    assert features.additional_features["spot_flow.imbalance_3_bars"] == Decimal("0")
    assert features.additional_features["spot_flow.quote_imbalance_3_bars"] == (
        Decimal("-1") / Decimal("3")
    )
    assert features.additional_features[
        "spot_flow.quote_imbalance_3_bars_available"
    ] == Decimal("1")
    assert features.additional_features["spot_flow.quote_imbalance_1_bars"] == (
        Decimal("-0.6")
    )

    partial = (
        history[0],
        replace(history[1], taker_buy_quote_volume=None),
        history[2],
    )
    partial_features = MarketFeatureEngine().calculate(instrument(), "1m", partial)
    assert partial_features.additional_features["spot_flow.imbalance_3_bars"] is not None
    assert partial_features.additional_features["spot_flow.quote_imbalance_3_bars"] is None
    assert partial_features.additional_features[
        "spot_flow.quote_imbalance_3_bars_available"
    ] == Decimal("0")


def test_candle_rejects_taker_buy_quote_volume_above_total_quote_volume() -> None:
    selected = candle(0)
    assert selected.quote_volume is not None
    with pytest.raises(DomainValidationError, match="taker_buy_quote_volume"):
        replace(
            selected,
            taker_buy_quote_volume=selected.quote_volume + Decimal("1"),
        )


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
    assert rows[0].taker_buy_base_volume == Decimal("6.25")
    assert rows[0].taker_buy_quote_volume == Decimal("631.25")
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
async def test_binance_ticker_uses_receipt_time_not_rolling_window_close_time() -> None:
    stale_window_close = 1735689600000
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"closeTime": stale_window_close, "lastPrice": "100"},
            )
        ),
    )
    adapter = BinanceSpotAdapter(client=client)
    before = datetime.now(UTC)
    ticker = await adapter.get_ticker(instrument())
    after = datetime.now(UTC)

    assert before <= ticker.observed_at <= after
    assert ticker.observed_at.timestamp() * 1000 > stale_window_close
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
async def test_market_module_backfill_persists_pages_and_supports_recent_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = instrument()
    rows = tuple(candle(index) for index in range(5))
    adapter = BinanceSpotAdapter()
    store = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(adapters=(adapter,), repository=store)
    calls: list[datetime] = []

    async def fake_get_ohlcv(
        requested: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        assert requested == selected
        assert timeframe == "1m"
        assert end_time is None
        assert start_time is not None
        calls.append(start_time)
        matching = tuple(item for item in rows if item.open_time >= start_time)
        return matching[:limit]

    monkeypatch.setattr(adapter, "get_ohlcv", fake_get_ohlcv)
    try:
        backfill_result = await market.backfill_candles(
            selected,
            "1m",
            rows[0].open_time,
            max_candles=5,
            page_size=2,
        )
        assert backfill_result.candles_received == 5
        assert backfill_result.history_exhausted is False
        assert len(calls) == 3

        restored = await store.get_candles(selected, "1m")
        assert restored == rows
        latest = await store.get_candles(
            selected,
            "1m",
            start_time=rows[-2].open_time,
        )
        assert latest == rows[-2:]
    finally:
        await market.close()


@pytest.mark.asyncio
async def test_market_backfill_resumes_after_a_valid_persisted_prefix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = instrument()
    rows = tuple(candle(index) for index in range(5))
    adapter = BinanceSpotAdapter()
    store = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(adapters=(adapter,), repository=store)
    calls: list[datetime] = []

    async def fake_get_ohlcv(
        requested: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        assert requested == selected
        assert timeframe == "1m"
        assert start_time is not None
        calls.append(start_time)
        matching = tuple(
            item for item in rows
            if item.open_time >= start_time
            and (end_time is None or item.open_time <= end_time)
        )
        return matching[:limit]

    monkeypatch.setattr(adapter, "get_ohlcv", fake_get_ohlcv)
    try:
        # Simulate a previous process stopping after committing its first page.
        await store.save_candles(rows[:2])

        resumed = await market.backfill_candles(
            selected,
            "1m",
            rows[0].open_time,
            max_candles=5,
            page_size=2,
        )

        assert resumed.candles_received == 3
        assert resumed.history_exhausted is False
        assert calls == [rows[2].open_time, rows[4].open_time]
        assert await store.get_candles(selected, "1m") == rows

        # A repeated call after a completed target performs no historical requests.
        already_complete = await market.backfill_candles(
            selected,
            "1m",
            rows[0].open_time,
            max_candles=5,
            page_size=2,
        )
        assert already_complete.candles_received == 0
        assert already_complete.history_exhausted is False
        assert len(calls) == 2
    finally:
        await market.close()


@pytest.mark.asyncio
async def test_market_backfill_restarts_at_original_window_when_prefix_has_unresolved_gap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = instrument()
    rows = tuple(
        candle(index)
        for index in (0, 2, 3, 4)
    )
    adapter = BinanceSpotAdapter()
    store = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(adapters=(adapter,), repository=store)
    calls: list[datetime] = []

    async def fake_get_ohlcv(
        requested: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        assert start_time is not None
        calls.append(start_time)
        matching = tuple(
            item for item in rows
            if item.open_time >= start_time
            and (end_time is None or item.open_time <= end_time)
        )
        return matching[:limit]

    monkeypatch.setattr(adapter, "get_ohlcv", fake_get_ohlcv)
    try:
        # This persisted prefix has an unverified one-candle gap.
        await store.save_candles(rows[:2])

        result = await market.backfill_candles(
            selected,
            "1m",
            rows[0].open_time,
            max_candles=4,
            page_size=2,
        )

        assert result.candles_received == 4
        assert calls[0] == rows[0].open_time
        assert await store.get_candles(selected, "1m") == rows
    finally:
        await market.close()


@pytest.mark.asyncio
async def test_market_backfill_does_not_mark_an_open_final_candle_as_exhausted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = instrument()
    rows = tuple(candle(index) for index in range(5))
    adapter = BinanceSpotAdapter()
    store = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(adapters=(adapter,), repository=store)
    as_of = rows[3].open_time + timedelta(seconds=30)

    async def fake_get_ohlcv(
        requested: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        assert start_time is not None
        return tuple(
            item for item in rows
            if item.open_time >= start_time
            and (end_time is None or item.open_time <= end_time)
        )[:limit]

    monkeypatch.setattr(adapter, "get_ohlcv", fake_get_ohlcv)
    try:
        await store.save_candles(rows[:3])
        result = await market.backfill_candles(
            selected,
            "1m",
            rows[0].open_time,
            end_time=as_of,
            max_candles=4,
            page_size=4,
        )

        assert result.candles_received == 1
        assert result.history_exhausted is False
        assert await store.get_candles(selected, "1m") == rows[:4]
    finally:
        await market.close()


@pytest.mark.asyncio
async def test_market_backfill_reports_short_history_when_open_final_candle_is_present(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = instrument()
    rows = tuple(candle(index) for index in range(5))
    adapter = BinanceSpotAdapter()
    store = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(adapters=(adapter,), repository=store)
    as_of = rows[4].open_time + timedelta(seconds=30)

    async def fake_get_ohlcv(
        requested: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        assert requested == selected
        assert timeframe == "1m"
        assert start_time is not None
        matching = tuple(
            item for item in rows
            if item.open_time >= start_time
            and (end_time is None or item.open_time <= end_time)
        )
        return matching[:limit]

    monkeypatch.setattr(adapter, "get_ohlcv", fake_get_ohlcv)
    try:
        result = await market.backfill_candles(
            selected,
            "1m",
            rows[0].open_time,
            end_time=as_of,
            max_candles=10,
            page_size=4,
        )

        assert result.candles_received == 5
        assert result.history_exhausted is True
        assert await store.get_candles(selected, "1m") == rows
    finally:
        await market.close()


@pytest.mark.asyncio
async def test_market_backfill_reports_full_page_short_history_when_open_final_candle_is_present(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = instrument()
    rows = tuple(candle(index) for index in range(4))
    adapter = BinanceSpotAdapter()
    store = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(adapters=(adapter,), repository=store)
    requested_start = rows[0].open_time - timedelta(minutes=1)
    as_of = rows[3].open_time + timedelta(seconds=30)

    async def fake_get_ohlcv(
        requested: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        assert requested == selected
        assert timeframe == "1m"
        assert start_time is not None
        matching = tuple(
            item for item in rows
            if item.open_time >= start_time
            and (end_time is None or item.open_time <= end_time)
        )
        return matching[:limit]

    monkeypatch.setattr(adapter, "get_ohlcv", fake_get_ohlcv)
    try:
        result = await market.backfill_candles(
            selected,
            "1m",
            requested_start,
            end_time=as_of,
            max_candles=10,
            page_size=4,
        )

        assert result.candles_received == 4
        assert result.history_exhausted is True
        assert await store.get_candles(selected, "1m") == rows
    finally:
        await market.close()


@pytest.mark.asyncio
async def test_market_backfill_reports_when_available_history_is_exhausted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = instrument()
    rows = tuple(candle(index) for index in range(5))
    adapter = BinanceSpotAdapter()
    store = SQLiteMarketDataStore(":memory:")
    market = MarketIntelligenceModule(adapters=(adapter,), repository=store)

    async def fake_get_ohlcv(
        requested: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        assert requested == selected
        assert start_time is not None
        matching = tuple(item for item in rows if item.open_time >= start_time)
        return matching[:limit]

    monkeypatch.setattr(adapter, "get_ohlcv", fake_get_ohlcv)
    try:
        result = await market.backfill_candles(
            selected,
            "1m",
            rows[0].open_time,
            max_candles=10,
            page_size=2,
        )
        assert result.candles_received == 5
        assert result.history_exhausted is True
        assert await store.get_candles(selected, "1m") == rows
    finally:
        await market.close()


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
async def test_spot_microstructure_stream_buckets_aggressive_flow_and_top_of_book(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = instrument()
    messages = [
        json.dumps({
            "stream": "btcusdt@aggTrade",
            "data": {
                "e": "aggTrade",
                "E": 1735689600100,
                "s": "BTCUSDT",
                "a": 100,
                "p": "100",
                "q": "2",
                "f": 100,
                "l": 101,
                "T": 1735689600090,
                "m": False,
            },
        }),
        json.dumps({
            "stream": "btcusdt@aggTrade",
            "data": {
                "e": "aggTrade",
                "E": 1735689600200,
                "s": "BTCUSDT",
                "a": 101,
                "p": "102",
                "q": "1",
                "f": 102,
                "l": 102,
                "T": 1735689600190,
                "m": True,
            },
        }),
        json.dumps({
            "stream": "btcusdt@bookTicker",
            "data": {
                "u": 123,
                "s": "BTCUSDT",
                "b": "99",
                "B": "4",
                "a": "101",
                "A": "2",
            },
        }),
    ]
    endpoints: list[str] = []

    def fake_connect(endpoint: str, **kwargs: object) -> _TestWebSocket:
        endpoints.append(endpoint)
        return _TestWebSocket(messages)

    monkeypatch.setattr(
        "crypto_trader.market_intelligence.websockets.connect",
        fake_connect,
    )
    adapter = BinanceSpotAdapter()
    stream = adapter.stream_spot_microstructure((selected,), "5m", reconnect=False)
    observation = await anext(stream)

    assert observation.source_id == "binance-spot"
    assert observation.dataset == "spot_microstructure_5m"
    assert observation.instrument == selected
    assert observation.schema_version == 1
    assert observation.payload["buyer_quote_volume"] == "200"
    assert observation.payload["seller_quote_volume"] == "102"
    assert observation.payload["aggregate_trade_count"] == 2
    assert observation.payload["trade_count"] == 3
    assert observation.payload["last_aggregate_trade_id"] == 101
    assert observation.payload["last_trade_time_ms"] == 1735689600190
    assert observation.payload["book_update_id"] == 123
    assert observation.payload["best_bid"] == "99"
    assert observation.payload["best_ask"] == "101"
    assert observation.payload["bid_quantity"] == "4"
    assert observation.payload["ask_quantity"] == "2"
    assert observation.payload["bucket_complete"] is False
    assert endpoints[0].endswith(
        "/stream?streams=btcusdt@aggTrade/btcusdt@bookTicker"
    )
    with pytest.raises(ExchangeAdapterError, match="closed cleanly"):
        await anext(stream)
    await stream.aclose()
    await adapter.close()


def test_spot_microstructure_features_match_stable_identity_not_listing_rules() -> None:
    selected = instrument()
    latest = candle(24)
    bucket_start_ms = int(latest.open_time.timestamp() * 1000)
    historical_instrument = replace(
        selected,
        is_active=False,
        min_quantity=Decimal("0.001"),
        min_notional=Decimal("5"),
        price_increment=Decimal("0.01"),
    )
    observation = MarketObservation(
        source_id="binance-spot",
        dataset="spot_microstructure_1m",
        observed_at=latest.close_time,
        payload={
            "bucket_start_ms": bucket_start_ms,
            "timeframe": "1m",
            "bucket_complete": True,
            "buyer_quote_volume": "300",
            "seller_quote_volume": "100",
            "trade_count": 12,
            "best_bid": None,
            "best_ask": None,
            "bid_quantity": None,
            "ask_quantity": None,
            "quote_observed_at_ms": None,
        },
        instrument=historical_instrument,
        external_id="archive:BTCUSDT:" + str(bucket_start_ms),
    )

    features = MarketFeatureEngine(
        providers=(SpotMicrostructureFeatureProvider(),)
    ).calculate(
        selected,
        "1m",
        (latest,),
        observations=(observation,),
    )

    assert (
        features.additional_features["spot_flow.microstructure_quote_imbalance_1_bars"]
        == Decimal("0.5")
    )
    assert (
        features.additional_features["spot_flow.microstructure_trade_count_1_bars"]
        == Decimal("12")
    )
    assert features.additional_features["spot_flow.spread_percent"] is None


def test_spot_microstructure_feature_provider_adds_causal_flow_and_quote_features() -> None:
    selected = instrument()
    latest = candle(24)
    bucket_start_ms = int(latest.open_time.timestamp() * 1000)
    observed = MarketObservation(
        source_id="binance-spot",
        dataset="spot_microstructure_1m",
        observed_at=latest.close_time,
        payload={
            "bucket_start_ms": bucket_start_ms,
            "timeframe": "1m",
            "bucket_complete": True,
            "buyer_quote_volume": "300",
            "seller_quote_volume": "100",
            "trade_count": 12,
            "best_bid": "99",
            "best_ask": "101",
            "bid_quantity": "4",
            "ask_quantity": "2",
            "quote_observed_at_ms": bucket_start_ms + 30000,
        },
        instrument=selected,
        external_id="BTCUSDT:" + str(bucket_start_ms),
    )
    future = replace(
        observed,
        observed_at=latest.close_time + timedelta(seconds=1),
        payload={
            **dict(observed.payload),
            "buyer_quote_volume": "9999",
            "seller_quote_volume": "1",
        },
        external_id="BTCUSDT:future",
    )
    engine = MarketFeatureEngine(
        providers=(SpotMicrostructureFeatureProvider(),)
    )

    features = engine.calculate(
        selected,
        "1m",
        (latest,),
        observations=(observed, future),
    )

    assert (
        features.additional_features["spot_flow.microstructure_quote_imbalance_1_bars"]
        == Decimal("0.5")
    )
    assert (
        features.additional_features["spot_flow.microstructure_buyer_quote_fraction_1_bars"]
        == Decimal("0.75")
    )
    assert (
        features.additional_features["spot_flow.microstructure_trade_count_1_bars"]
        == Decimal("12")
    )
    assert features.additional_features["spot_flow.spread_percent"] == Decimal("2")
    assert (
        features.additional_features["spot_flow.top_book_imbalance"]
        == Decimal("0.3333333333333333333333333333")
    )


def test_spot_quote_snapshot_provider_is_deterministic_for_unordered_observations() -> None:
    selected = instrument()
    latest = candle(24)
    bucket_start_ms = int(latest.open_time.timestamp() * 1000)
    quote_time_ms = int(latest.close_time.timestamp() * 1000)
    valid = MarketObservation(
        source_id="binance-spot",
        dataset="spot_quote_snapshot_1m",
        observed_at=latest.close_time,
        payload={
            "bucket_start_ms": bucket_start_ms,
            "timeframe": "1m",
            "quote_observed_at_ms": quote_time_ms,
            "best_bid": "99",
            "best_ask": "101",
            "bid_quantity": "2",
            "ask_quantity": "6",
        },
        instrument=selected,
        external_id="BTCUSDT:valid",
    )
    old = replace(
        valid,
        observed_at=latest.close_time - timedelta(minutes=1),
        payload={
            **dict(valid.payload),
            "quote_observed_at_ms": quote_time_ms - 60_000,
            "best_bid": "90",
            "best_ask": "110",
        },
        external_id="BTCUSDT:old",
    )
    provider = SpotMicrostructureFeatureProvider()
    ordered = provider.calculate(selected, "1m", (latest,), None, None, (old, valid))
    unordered = provider.calculate(selected, "1m", (latest,), None, None, (valid, old))
    assert unordered == ordered
    assert unordered["spread_percent"] == Decimal("2")


def test_spot_flow_quote_timestamp_cannot_exceed_receive_timestamp() -> None:
    selected = instrument()
    latest = candle(24)
    bucket_start_ms = int(
        (latest.open_time - timedelta(minutes=1)).timestamp() * 1000
    )
    received_at = latest.open_time - timedelta(seconds=30)
    impossible_quote_time_ms = int(
        (latest.open_time + timedelta(seconds=30)).timestamp() * 1000
    )
    observation = MarketObservation(
        source_id="binance-spot",
        dataset="spot_microstructure_1m",
        observed_at=received_at,
        payload={
            "bucket_start_ms": bucket_start_ms,
            "timeframe": "1m",
            "quote_observed_at_ms": impossible_quote_time_ms,
            "best_bid": "99",
            "best_ask": "101",
            "bid_quantity": "2",
            "ask_quantity": "6",
        },
        instrument=selected,
        external_id="BTCUSDT:future-quote-time",
    )

    features = SpotMicrostructureFeatureProvider().calculate(
        selected,
        "1m",
        (latest,),
        None,
        None,
        (observation,),
    )

    assert features["spread_percent"] is None
    assert features["top_book_imbalance"] is None


def test_spot_quote_snapshot_provider_uses_only_fresh_point_in_time_quotes() -> None:
    selected = instrument()
    latest = candle(24)
    bucket_start_ms = int(latest.open_time.timestamp() * 1000)
    quote_time_ms = int(latest.close_time.timestamp() * 1000)
    snapshot = MarketObservation(
        source_id="binance-spot",
        dataset="spot_quote_snapshot_1m",
        observed_at=latest.close_time,
        payload={
            "bucket_start_ms": bucket_start_ms,
            "timeframe": "1m",
            "quote_observed_at_ms": quote_time_ms,
            "best_bid": "99",
            "best_ask": "101",
            "bid_quantity": "2",
            "ask_quantity": "6",
        },
        instrument=selected,
        external_id="BTCUSDT:1m:" + str(bucket_start_ms),
    )
    future = replace(
        snapshot,
        observed_at=latest.close_time + timedelta(seconds=1),
        payload={
            **dict(snapshot.payload),
            "best_bid": "50",
            "best_ask": "150",
            "quote_observed_at_ms": quote_time_ms + 1000,
        },
        external_id="BTCUSDT:future",
    )
    provider = SpotMicrostructureFeatureProvider()
    features = provider.calculate(
        selected,
        "1m",
        (latest,),
        None,
        None,
        (snapshot, future),
    )
    assert features["spread_percent"] == Decimal("2")
    assert features["top_book_imbalance"] == Decimal("-0.5")
    assert features["quote_age_bars"] == Decimal("0")

    locked = replace(
        snapshot,
        payload={
            **dict(snapshot.payload),
            "best_bid": "101",
            "best_ask": "101",
        },
        external_id="BTCUSDT:locked",
    )
    locked_features = provider.calculate(
        selected,
        "1m",
        (latest,),
        None,
        None,
        (locked,),
    )
    assert locked_features["spread_percent"] is None
    assert locked_features["top_book_imbalance"] is None
    assert locked_features["quote_age_bars"] is None

    stale = replace(
        snapshot,
        observed_at=latest.close_time - timedelta(minutes=3),
        payload={
            **dict(snapshot.payload),
            "quote_observed_at_ms": quote_time_ms - 180_000,
        },
        external_id="BTCUSDT:stale",
    )
    stale_features = provider.calculate(
        selected,
        "1m",
        (latest,),
        None,
        None,
        (stale,),
    )
    assert stale_features["spread_percent"] is None
    assert stale_features["top_book_imbalance"] is None

    # The payload repeats quote_observed_at_ms for diagnostics, but the persisted
    # observation timestamp is the true local receive time. A stale row must not
    # become fresh merely because that payload field is backdated.
    received_three_bars_earlier = latest.close_time - timedelta(minutes=3)
    backdated_payload = replace(
        snapshot,
        observed_at=received_three_bars_earlier,
        payload={
            **dict(snapshot.payload),
            "bucket_start_ms": int(received_three_bars_earlier.timestamp() * 1000),
            "quote_observed_at_ms": quote_time_ms,
        },
        external_id="BTCUSDT:backdated-payload",
    )
    backdated_features = provider.calculate(
        selected,
        "1m",
        (latest,),
        None,
        None,
        (backdated_payload,),
    )
    assert backdated_features["spread_percent"] is None
    assert backdated_features["top_book_imbalance"] is None


def _spot_flow_observations(
    candles: Sequence[Candle],
    *,
    buyer_quote_volume: str,
    seller_quote_volume: str,
    complete: bool = True,
) -> tuple[MarketObservation, ...]:
    selected = instrument()
    return tuple(
        MarketObservation(
            source_id="binance-spot",
            dataset="spot_microstructure_1m",
            observed_at=item.close_time,
            payload={
                "bucket_start_ms": int(item.open_time.timestamp() * 1000),
                "timeframe": "1m",
                "bucket_complete": complete,
                "buyer_quote_volume": buyer_quote_volume,
                "seller_quote_volume": seller_quote_volume,
                "trade_count": 10,
            },
            instrument=selected,
            external_id="BTCUSDT:" + str(int(item.open_time.timestamp() * 1000)),
        )
        for item in candles
    )


def test_spot_flow_sell_absorption_is_high_when_selling_has_little_downside_impact() -> None:
    selected = instrument()
    flat_candles = tuple(
        replace(
            candle(index, "100"),
            open=Decimal("100"),
            high=Decimal("101"),
            low=Decimal("99"),
            close=Decimal("100"),
        )
        for index in range(3)
    )
    engine = MarketFeatureEngine(providers=(SpotMicrostructureFeatureProvider(),))

    flat = engine.calculate(
        selected,
        "1m",
        flat_candles,
        observations=_spot_flow_observations(
            flat_candles,
            buyer_quote_volume="100",
            seller_quote_volume="300",
        ),
    )
    assert (
        flat.additional_features["spot_flow.microstructure_sell_absorption_score_3_bars"]
        == Decimal("0.5")
    )

    falling_candles = (
        flat_candles[0],
        flat_candles[1],
        replace(
            flat_candles[2],
            high=Decimal("101"),
            low=Decimal("89"),
            close=Decimal("90"),
        ),
    )
    falling = engine.calculate(
        selected,
        "1m",
        falling_candles,
        observations=_spot_flow_observations(
            falling_candles,
            buyer_quote_volume="100",
            seller_quote_volume="300",
        ),
    )
    falling_score = falling.additional_features[
        "spot_flow.microstructure_sell_absorption_score_3_bars"
    ]
    assert falling_score is not None
    assert falling_score == Decimal("0.25") / Decimal("0.6")
    assert falling_score < flat.additional_features[
        "spot_flow.microstructure_sell_absorption_score_3_bars"
    ]


def test_spot_flow_sell_absorption_is_zero_without_net_aggressive_selling() -> None:
    candles = tuple(
        replace(
            candle(index, "100"),
            open=Decimal("100"),
            high=Decimal("101"),
            low=Decimal("99"),
            close=Decimal("100"),
        )
        for index in range(3)
    )
    features = MarketFeatureEngine(
        providers=(SpotMicrostructureFeatureProvider(),)
    ).calculate(
        instrument(),
        "1m",
        candles,
        observations=_spot_flow_observations(
            candles,
            buyer_quote_volume="300",
            seller_quote_volume="100",
        ),
    )

    assert (
        features.additional_features["spot_flow.microstructure_sell_absorption_score_3_bars"]
        == Decimal("0")
    )


def test_spot_flow_sell_absorption_requires_complete_aligned_price_history() -> None:
    selected = instrument()
    aligned_candles = tuple(
        replace(
            candle(index, "100"),
            open=Decimal("100"),
            high=Decimal("101"),
            low=Decimal("99"),
            close=Decimal("100"),
        )
        for index in range(24, 27)
    )
    misaligned_candles = (
        aligned_candles[0],
        replace(
            aligned_candles[1],
            open_time=aligned_candles[1].open_time + timedelta(seconds=1),
            close_time=aligned_candles[1].close_time + timedelta(seconds=1),
        ),
        aligned_candles[2],
    )
    features = MarketFeatureEngine(
        providers=(SpotMicrostructureFeatureProvider(),)
    ).calculate(
        selected,
        "1m",
        misaligned_candles,
        observations=_spot_flow_observations(
            aligned_candles,
            buyer_quote_volume="100",
            seller_quote_volume="300",
        ),
    )

    assert (
        features.additional_features["spot_flow.microstructure_quote_imbalance_3_bars"]
        == Decimal("-0.5")
    )
    assert (
        features.additional_features["spot_flow.microstructure_sell_absorption_score_3_bars"]
        is None
    )


@pytest.mark.parametrize("invalid_seller_quote_volume", [None, "-1", "not-a-number"])
def test_spot_flow_notional_features_reject_missing_or_invalid_bucket_notionals(
    invalid_seller_quote_volume: object,
) -> None:
    candles = tuple(
        replace(
            candle(index, "100"),
            open=Decimal("100"),
            high=Decimal("101"),
            low=Decimal("99"),
            close=Decimal("100"),
        )
        for index in range(3)
    )
    observations = list(_spot_flow_observations(
        candles,
        buyer_quote_volume="100",
        seller_quote_volume="300",
    ))
    observations[1] = replace(
        observations[1],
        payload={
            **dict(observations[1].payload),
            "seller_quote_volume": invalid_seller_quote_volume,
        },
    )
    features = MarketFeatureEngine(
        providers=(SpotMicrostructureFeatureProvider(),)
    ).calculate(
        instrument(),
        "1m",
        candles,
        observations=observations,
    )

    # A missing seller notional must invalidate every notional-derived feature,
    # not just the sell-absorption composite. Treating the missing value as zero
    # biases the remaining-window imbalance toward aggressive buying.
    assert (
        features.additional_features[
            "spot_flow.microstructure_quote_imbalance_3_bars"
        ] is None
    )
    assert (
        features.additional_features[
            "spot_flow.microstructure_buyer_quote_fraction_3_bars"
        ] is None
    )
    assert (
        features.additional_features[
            "spot_flow.microstructure_sell_absorption_score_3_bars"
        ] is None
    )


@pytest.mark.parametrize("invalid_trade_count", [None, -1, "not-an-integer"])
def test_spot_flow_trade_count_rejects_missing_or_invalid_bucket_counts(
    invalid_trade_count: object,
) -> None:
    candles = tuple(
        replace(
            candle(index, "100"),
            open=Decimal("100"),
            high=Decimal("101"),
            low=Decimal("99"),
            close=Decimal("100"),
        )
        for index in range(3)
    )
    observations = list(_spot_flow_observations(
        candles,
        buyer_quote_volume="100",
        seller_quote_volume="300",
    ))
    observations[1] = replace(
        observations[1],
        payload={
            **dict(observations[1].payload),
            "trade_count": invalid_trade_count,
        },
    )
    features = MarketFeatureEngine(
        providers=(SpotMicrostructureFeatureProvider(),)
    ).calculate(
        instrument(),
        "1m",
        candles,
        observations=observations,
    )

    assert (
        features.additional_features["spot_flow.microstructure_trade_count_3_bars"]
        is None
    )


def test_market_data_config_requires_explicit_microstructure_watchlist() -> None:
    config = MarketIntelligenceConfig.from_env({
        "MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED": "true",
        "MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS": "btc/usdt, eth/usdt",
        "MARKET_DATA_SPOT_MICROSTRUCTURE_BATCH_SIZE": "125",
        "MARKET_DATA_SPOT_DEPTH_CAPTURE_ENABLED": "true",
        "MARKET_DATA_SPOT_DEPTH_SNAPSHOT_LIMIT": "100",
    })
    assert config.spot_microstructure_capture_enabled is True
    assert config.spot_depth_capture_enabled is True
    assert config.spot_depth_snapshot_limit == 100
    assert config.spot_microstructure_capture_symbols == ("BTC/USDT", "ETH/USDT")
    assert config.spot_microstructure_capture_batch_size == 125
    assert MarketIntelligenceConfig().spot_microstructure_capture_enabled is False
    assert MarketIntelligenceConfig().spot_depth_capture_enabled is False

    too_many_symbols = tuple(f"COIN{index}/USDT" for index in range(11))
    with pytest.raises(DomainValidationError, match="limited to 10 instruments"):
        MarketIntelligenceConfig(
            spot_microstructure_capture_symbols=too_many_symbols,
        )

    with pytest.raises(DomainValidationError, match="explicit symbol watchlist"):
        MarketIntelligenceConfig.from_env({
            "MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED": "true",
        })


def test_sequence_validated_depth_book_applies_ranges_and_detects_stale_or_gapped_events() -> None:
    book = _SequenceValidatedDepthBook.from_snapshot(
        instrument(),
        {
            "lastUpdateId": 100,
            "bids": [["99", "1"], ["98", "2"]],
            "asks": [["101", "1"], ["102", "2"]],
        },
        max_levels=20,
        observed_at_ms=1_735_689_600_000,
    )
    assert book.apply_update({
        "U": 90,
        "u": 100,
    }) == "stale"
    assert book.last_update_id == 100

    assert book.apply_update({
        "U": 100,
        "u": 101,
        "E": 1_735_689_600_100,
        "b": [["99", "3"], ["100", "2"]],
        "a": [["101", "0"], ["100.5", "1"]],
    }) == "applied"
    assert book.last_update_id == 101
    assert book.bids[Decimal("99")] == Decimal("3")
    assert book.bids[Decimal("100")] == Decimal("2")
    assert Decimal("101") not in book.asks
    assert book.asks[Decimal("100.5")] == Decimal("1")

    before_gap = dict(book.bids)
    assert book.apply_update({
        "U": 103,
        "u": 103,
        "E": 1_735_689_600_200,
        "b": [["100", "9"]],
        "a": [],
    }) == "gap"
    assert book.last_update_id == 101
    assert book.bids == before_gap


def test_sequence_validated_depth_book_copy_is_immutable_against_future_updates() -> None:
    book = _SequenceValidatedDepthBook.from_snapshot(
        instrument(),
        {
            "lastUpdateId": 200,
            "bids": [["99", "1"]],
            "asks": [["101", "1"]],
        },
        max_levels=20,
        observed_at_ms=1_735_689_600_000,
    )
    candle_state = book.clone()
    assert book.apply_update({
        "U": 201,
        "u": 201,
        "E": 1_735_689_600_100,
        "b": [["99", "5"]],
        "a": [],
    }) == "applied"
    assert book.bids[Decimal("99")] == Decimal("5")
    assert candle_state.bids[Decimal("99")] == Decimal("1")
    assert candle_state.last_update_id == 200


def test_spot_depth_feature_provider_requires_sequence_complete_point_in_time_buckets() -> None:
    selected = instrument()
    latest = candle(24)
    bucket_start_ms = int(latest.open_time.timestamp() * 1000)
    event_time_ms = int(latest.close_time.timestamp() * 1000)
    valid = MarketObservation(
        source_id="binance-spot",
        dataset="spot_depth_1m",
        observed_at=latest.close_time,
        payload={
            "bucket_start_ms": bucket_start_ms,
            "timeframe": "1m",
            "bucket_complete": True,
            "depth_sequence_complete": True,
            "depth_event_time_ms": event_time_ms,
            "depth_top_5_bid_quote_notional": "600",
            "depth_top_5_ask_quote_notional": "400",
            "depth_top_10_bid_quote_notional": "1000",
            "depth_top_10_ask_quote_notional": "900",
            "depth_top_20_bid_quote_notional": "1800",
            "depth_top_20_ask_quote_notional": "1600",
            "depth_bid_level_count": 20,
            "depth_ask_level_count": 20,
            "depth_last_update_id": 500,
        },
        instrument=selected,
        external_id="BTCUSDT:" + str(bucket_start_ms),
    )
    future = replace(
        valid,
        observed_at=latest.close_time + timedelta(seconds=1),
        payload={
            **dict(valid.payload),
            "depth_top_5_bid_quote_notional": "9999",
            "depth_top_5_ask_quote_notional": "1",
        },
        external_id="BTCUSDT:future-depth",
    )
    provider = SpotDepthFeatureProvider()
    features = provider.calculate(
        selected,
        "1m",
        (latest,),
        ticker=None,
        order_book=None,
        observations=(valid, future),
    )
    assert features["sequence_coverage_1_bars"] == Decimal("1")
    assert features["quote_imbalance_5_levels_1_bars"] == Decimal("0.2")
    assert features["quote_imbalance_10_levels_1_bars"] == (
        Decimal("100") / Decimal("1900")
    )
    assert features["depth_event_age_bars"] == Decimal("0")

    invalid = replace(
        valid,
        payload={**dict(valid.payload), "depth_sequence_complete": False},
    )
    incomplete = provider.calculate(
        selected,
        "1m",
        (latest,),
        ticker=None,
        order_book=None,
        observations=(invalid,),
    )
    assert incomplete["sequence_coverage_1_bars"] == Decimal("0")
    assert incomplete["quote_imbalance_5_levels_1_bars"] is None

    stale = replace(
        valid,
        payload={
            **dict(valid.payload),
            "depth_event_time_ms": event_time_ms - 3 * 60 * 1000,
        },
    )
    stale_features = provider.calculate(
        selected,
        "1m",
        (latest,),
        ticker=None,
        order_book=None,
        observations=(stale,),
    )
    assert stale_features["sequence_coverage_1_bars"] == Decimal("1")
    assert stale_features["depth_event_age_bars"] is None
    assert stale_features["quote_imbalance_5_levels_1_bars"] is None


def test_spot_depth_capture_requires_explicit_watchlist_and_bounded_snapshot() -> None:
    assert MarketIntelligenceConfig().spot_quote_snapshot_capture_enabled is False
    quote_config = MarketIntelligenceConfig.from_env({
        "MARKET_DATA_SPOT_QUOTE_SNAPSHOT_CAPTURE_ENABLED": "true",
        "MARKET_DATA_SPOT_QUOTE_SNAPSHOT_MAX_INSTRUMENTS": "750",
    })
    assert quote_config.spot_quote_snapshot_capture_enabled is True
    assert quote_config.spot_quote_snapshot_max_instruments == 750
    with pytest.raises(DomainValidationError, match="between 1 and 5000"):
        MarketIntelligenceConfig(spot_quote_snapshot_max_instruments=0)
    with pytest.raises(DomainValidationError, match="true or false"):
        MarketIntelligenceConfig.from_env({
            "MARKET_DATA_SPOT_QUOTE_SNAPSHOT_CAPTURE_ENABLED": "enabled",
        })
    with pytest.raises(DomainValidationError, match="explicit symbol watchlist"):
        MarketIntelligenceConfig.from_env({
            "MARKET_DATA_SPOT_DEPTH_CAPTURE_ENABLED": "true",
        })
    with pytest.raises(DomainValidationError, match="between 5 and 1000"):
        MarketIntelligenceConfig(spot_depth_snapshot_limit=1001)
    with pytest.raises(DomainValidationError, match="true or false"):
        MarketIntelligenceConfig.from_env({
            "MARKET_DATA_SPOT_DEPTH_CAPTURE_ENABLED": "enabled",
            "MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS": "BTC/USDT",
        })

@pytest.mark.asyncio
async def test_websocket_stream_percent_encodes_unicode_binance_symbol(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = (
        '{"E":1735689600000,"c":"100.5","b":"100.4","a":"100.6",'
        '"v":"12","q":"1206"}'
    )
    endpoints: list[str] = []

    def fake_connect(endpoint: str, **kwargs: object) -> _TestWebSocket:
        endpoints.append(endpoint)
        return _TestWebSocket([payload])

    monkeypatch.setattr(
        "crypto_trader.market_intelligence.websockets.connect",
        fake_connect,
    )
    selected = Instrument(
        exchange_id="binance",
        symbol="牛来/USDT",
        base_asset="牛来",
        quote_asset="USDT",
    )
    adapter = BinanceSpotAdapter()
    stream = adapter.stream_ticker(selected, reconnect=False)
    ticker = await anext(stream)
    assert ticker.instrument == selected
    assert ticker.last_price == Decimal("100.5")
    assert endpoints[0].endswith("/ws/%E7%89%9B%E6%9D%A5usdt@ticker")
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
    assert engine.calculate(
        instrument(), "1m", tuple(candle(index) for index in range(14))
    ).atr_14 is None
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
        observed_at=candle(4).close_time,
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
        observed_at=candle(4).close_time,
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
async def test_market_observation_store_indexes_instrument_time_and_global_reads() -> None:
    store = SQLiteMarketDataStore(":memory:")
    try:
        indexes = {
            str(row["name"])
            for row in store._connection.execute(
                "PRAGMA index_list(market_observations)"
            ).fetchall()
        }
        assert "idx_observations_instrument_time" in indexes
        assert "idx_observations_global_time" in indexes

        instrument_plan = tuple(
            str(row["detail"])
            for row in store._connection.execute(
                """
                EXPLAIN QUERY PLAN
                SELECT * FROM market_observations
                WHERE (
                    instrument_json IS NULL
                    OR (
                        exchange_id = ? AND symbol = ?
                        AND json_extract(instrument_json, '$.market_type') = ?
                        AND json_extract(instrument_json, '$.product_type') = ?
                    )
                )
                AND observed_at_ms >= ?
                AND observed_at_ms <= ?
                ORDER BY observed_at_ms DESC
                LIMIT ?
                """,
                ("binance", "BTC/USDT", "crypto", "spot", 0, 2**63 - 1, 180000),
            ).fetchall()
        )
        assert any("MULTI-INDEX OR" in item for item in instrument_plan)
        assert any("idx_observations_instrument_time" in item for item in instrument_plan)
        assert any("idx_observations_global_time" in item for item in instrument_plan)
        assert not any(
            item.startswith("SCAN market_observations")
            for item in instrument_plan
        )

        global_plan = tuple(
            str(row["detail"])
            for row in store._connection.execute(
                """
                EXPLAIN QUERY PLAN
                SELECT * FROM market_observations
                WHERE instrument_json IS NULL
                AND observed_at_ms >= ?
                AND observed_at_ms <= ?
                ORDER BY observed_at_ms DESC
                LIMIT ?
                """,
                (0, 2**63 - 1, 180000),
            ).fetchall()
        )
        assert any("idx_observations_global_time" in item for item in global_plan)
        assert not any(
            item.startswith("SCAN market_observations")
            for item in global_plan
        )
    finally:
        await store.close()


@pytest.mark.asyncio
async def test_market_observation_store_round_trips_global_and_instrument_data() -> None:
    store = SQLiteMarketDataStore(":memory:")
    timestamp = candle(3).close_time
    global_observation = MarketObservation(
        source_id="chain-data",
        dataset="network_metrics",
        observed_at=timestamp,
        payload={"active_addresses": 1200, "transaction_count": 4200},
        schema_version=2,
        external_id="block-123",
    )
    scoped_observation = MarketObservation(
        source_id="derivatives-feed",
        dataset="funding_rates",
        observed_at=timestamp,
        payload={"funding_rate": "0.0001"},
        instrument=instrument(),
    )
    await store.save_observations((global_observation, scoped_observation))
    selected = await store.get_observations(instrument=instrument())
    global_only = await store.get_observations()
    assert len(selected) == 2
    assert {item.dataset for item in selected} == {"network_metrics", "funding_rates"}
    assert len(global_only) == 1
    assert global_only[0].schema_version == 2
    assert global_only[0].payload["active_addresses"] == 1200
    await store.close()


def test_market_feature_provider_adds_namespaced_point_in_time_features() -> None:
    class OnChainProvider:
        namespace = "onchain"

        def calculate(self, selected, timeframe, candles, ticker, order_book, observations):
            return {"active_addresses": Decimal(len(observations))}

    candles = tuple(candle(index) for index in range(25))
    in_range = MarketObservation(
        source_id="chain-data",
        dataset="network_metrics",
        observed_at=candles[-1].close_time,
        payload={"active_addresses": 123},
        instrument=instrument(),
    )
    future = MarketObservation(
        source_id="chain-data",
        dataset="network_metrics",
        observed_at=candles[-1].close_time + timedelta(seconds=1),
        payload={"active_addresses": 999},
        instrument=instrument(),
    )
    engine = MarketFeatureEngine(providers=(OnChainProvider(),))
    features = engine.calculate(
        instrument(), "1m", candles, observations=(in_range, future)
    )
    assert engine.provider_namespaces == ("onchain",)
    assert features.additional_features["onchain.active_addresses"] == Decimal("1")
    assert "onchain.active_addresses" in features.additional_features


@pytest.mark.asyncio
async def test_market_discovery_can_include_multiple_or_all_quote_assets() -> None:
    symbols = []
    for base, quote in (("BTC", "USDT"), ("ETH", "USDC"), ("ADA", "FDUSD")):
        symbols.append({
            "symbol": f"{base}{quote}",
            "baseAsset": base,
            "quoteAsset": quote,
            "status": "TRADING",
            "isSpotTradingAllowed": True,
            "filters": [],
        })
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"symbols": symbols})
        ),
    )
    adapter = BinanceSpotAdapter(client=client)
    market = MarketIntelligenceModule(
        config=MarketIntelligenceConfig(),
        adapters=(adapter,),
        repository=SQLiteMarketDataStore(":memory:"),
    )
    selected = await market.discover_instruments(
        exchange_id="binance", quote_assets=("USDT", "USDC")
    )
    all_quotes = await market.discover_instruments(
        exchange_id="binance", quote_assets=()
    )
    assert {item.quote_asset for item in selected} == {"USDT", "USDC"}
    assert {item.quote_asset for item in all_quotes} == {"USDT", "USDC", "FDUSD"}
    await market.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_binance_honours_retry_after_longer_than_thirty_seconds(monkeypatch) -> None:
    attempts = 0
    delays: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "45"})
        return httpx.Response(200, json={"ok": True})

    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=httpx.MockTransport(handler),
    )
    adapter = BinanceSpotAdapter(
        config=MarketIntelligenceConfig(
            max_retries=1,
            retry_backoff_seconds=0.1,
            requests_per_second=1_000_000,
        ),
        client=client,
    )

    async def record_cooldown(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr(adapter._pacer, "defer_for", record_cooldown)
    assert await adapter._request_json("/test") == {"ok": True}
    assert attempts == 2
    assert 45.0 in delays
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_request_pacer_shares_and_extends_server_cooldown() -> None:
    pacer = AsyncRequestPacer(
        max_concurrent_requests=3,
        requests_per_second=1_000_000,
    )
    loop = asyncio.get_running_loop()
    deferred_at = loop.time()
    await pacer.defer_for(0.05)

    async def take_slot() -> float:
        async with pacer.request_slot():
            return loop.time()

    starts = await asyncio.gather(*(take_slot() for _ in range(3)))
    assert min(starts) >= deferred_at + 0.04
    assert max(starts) - min(starts) < 0.04

    await pacer.defer_for(0.02)
    waiting_request = asyncio.create_task(take_slot())
    await asyncio.sleep(0.005)
    extension_started = loop.time()
    await pacer.defer_for(0.04)
    actual_start = await waiting_request
    assert actual_start >= extension_started + 0.035


def test_market_features_derive_taker_flow_and_missingness_flags() -> None:
    history = tuple(candle(index) for index in range(60))
    features = MarketFeatureEngine().calculate(instrument(), "1m", history)
    assert features.additional_features["spot_flow.imbalance_1_bars"] is not None
    assert features.additional_features["spot_flow.imbalance_1_bars_available"] == Decimal("1")
    assert features.additional_features["spot_flow.imbalance_60_bars"] is not None
    assert features.additional_features["spot_flow.trade_count_ratio_20"] is not None
    assert features.additional_features["spot_flow.quote_imbalance_1_bars"] is not None
    assert features.additional_features[
        "spot_flow.quote_imbalance_1_bars_available"
    ] == Decimal("1")
    assert features.additional_features["spot_flow.quote_imbalance_60_bars"] is not None

    legacy_history = tuple(
        Candle(
            instrument=item.instrument, timeframe=item.timeframe,
            open_time=item.open_time, close_time=item.close_time,
            open=item.open, high=item.high, low=item.low, close=item.close,
            base_volume=item.base_volume, quote_volume=item.quote_volume,
            trade_count=item.trade_count, taker_buy_base_volume=None,
        )
        for item in history
    )
    legacy = MarketFeatureEngine().calculate(instrument(), "1m", legacy_history)
    assert legacy.additional_features["spot_flow.imbalance_1_bars"] is None
    assert legacy.additional_features["spot_flow.imbalance_1_bars_available"] == Decimal("0")
    assert legacy.additional_features["spot_flow.quote_imbalance_1_bars"] is None
    assert legacy.additional_features[
        "spot_flow.quote_imbalance_1_bars_available"
    ] == Decimal("0")


def test_prebreakout_features_measure_price_structure_and_quote_flow() -> None:
    selected = instrument()
    history = []
    for index in range(70):
        base = candle(index)
        history.append(
            replace(
                base,
                open=Decimal("100"),
                high=Decimal("101"),
                low=Decimal("99"),
                close=Decimal("100"),
                base_volume=Decimal("10"),
                quote_volume=Decimal("1000"),
                trade_count=10,
                taker_buy_base_volume=Decimal("5"),
                taker_buy_quote_volume=Decimal("400"),
            )
        )
    latest = replace(
        candle(70),
        open=Decimal("100"),
        high=Decimal("103"),
        low=Decimal("99"),
        close=Decimal("102"),
        base_volume=Decimal("10"),
        quote_volume=Decimal("1000"),
        trade_count=30,
        taker_buy_base_volume=Decimal("5"),
        taker_buy_quote_volume=Decimal("800"),
    )
    series = (*history, latest)
    features = MarketFeatureEngine().calculate(selected, "1m", series)
    extra = features.additional_features

    assert extra["price_structure.return_5_bars"] == Decimal("0.02")
    assert extra["price_structure.range_position_5_bars"] == Decimal("0.75")
    assert extra["price_structure.breakout_distance_5_bars"] == (
        Decimal("102") / Decimal("101") - Decimal("1")
    )
    assert extra["price_structure.close_location_1_bar"] == Decimal("0.75")
    assert extra["price_structure.body_fraction_1_bar"] == Decimal("0.5")
    assert extra["price_structure.upper_wick_fraction_1_bar"] == Decimal("0.25")
    assert extra["price_structure.lower_wick_fraction_1_bar"] == Decimal("0.25")

    assert extra["spot_flow.quote_imbalance_1_bars"] == Decimal("0.6")
    assert extra["spot_flow.quote_imbalance_change_1v5"] == Decimal("0.64")
    assert extra["spot_flow.positive_quote_flow_bar_fraction_5"] == Decimal("0.2")
    assert extra["spot_flow.quote_volume_ratio_20"] == Decimal("1")
    assert extra["spot_flow.sell_pressure_absorption_candidate_15"] is not None
    assert extra["volatility.realised_5_bars"] is not None
    assert extra["volatility.realised_15_bars"] is not None
    assert extra["volatility.realised_60_bars"] is not None
    assert extra["volatility.compression_5_vs_20"] is not None

    # A new high in the current candle must not move the prior resistance level.
    altered_latest = replace(latest, high=Decimal("105"))
    altered = MarketFeatureEngine().calculate(
        selected, "1m", (*history, altered_latest)
    )
    assert (
        altered.additional_features["price_structure.breakout_distance_5_bars"]
        == extra["price_structure.breakout_distance_5_bars"]
    )



def test_feature_engine_emits_quiet_base_low_from_twelve_prior_five_minute_bars() -> None:
    selected = instrument()
    start = datetime(2025, 1, 1, tzinfo=UTC)

    def five_minute_bar(
        index: int,
        *,
        low: str = "99",
        high: str = "99.5",
        close: str = "99.2",
    ) -> Candle:
        opened = start + timedelta(minutes=5 * index)
        return Candle(
            instrument=selected,
            timeframe="5m",
            open_time=opened,
            close_time=opened + timedelta(minutes=5) - timedelta(milliseconds=1),
            open=Decimal("99.2"),
            high=Decimal(high),
            low=Decimal(low),
            close=Decimal(close),
            base_volume=Decimal("10"),
            quote_volume=Decimal("992"),
            trade_count=10,
            taker_buy_base_volume=Decimal("5"),
            taker_buy_quote_volume=Decimal("496"),
        )

    base = tuple(five_minute_bar(index) for index in range(12))
    feature_bar = five_minute_bar(12, low="90", high="101", close="100.5")
    features = MarketFeatureEngine().calculate(
        selected, "5m", (*base, feature_bar)
    )

    assert features.additional_features["surge.quiet_base_low_12_bars"] == Decimal("99")


def test_feature_engine_withholds_quiet_base_low_for_non_quiet_or_gapped_window() -> None:
    selected = instrument()
    start = datetime(2025, 1, 1, tzinfo=UTC)

    def five_minute_bar(
        index: int,
        *,
        low: str = "99",
        high: str = "99.5",
    ) -> Candle:
        opened = start + timedelta(minutes=5 * index)
        return Candle(
            instrument=selected,
            timeframe="5m",
            open_time=opened,
            close_time=opened + timedelta(minutes=5) - timedelta(milliseconds=1),
            open=Decimal("99.2"),
            high=Decimal(high),
            low=Decimal(low),
            close=Decimal("99.2"),
            base_volume=Decimal("10"),
            quote_volume=Decimal("992"),
            trade_count=10,
            taker_buy_base_volume=Decimal("5"),
            taker_buy_quote_volume=Decimal("496"),
        )

    non_quiet_base = tuple(
        five_minute_bar(index, high="101" if index == 0 else "99.5")
        for index in range(12)
    )
    feature_bar = five_minute_bar(12)
    non_quiet = MarketFeatureEngine().calculate(
        selected, "5m", (*non_quiet_base, feature_bar)
    )
    assert non_quiet.additional_features["surge.quiet_base_low_12_bars"] is None

    gapped_base = list(five_minute_bar(index) for index in range(12))
    gapped_base[6] = replace(
        gapped_base[6],
        open_time=gapped_base[6].open_time + timedelta(minutes=1),
        close_time=gapped_base[6].close_time + timedelta(minutes=1),
    )
    gapped = MarketFeatureEngine().calculate(
        selected, "5m", (*gapped_base, feature_bar)
    )
    assert gapped.additional_features["surge.quiet_base_low_12_bars"] is None

def test_prebreakout_flow_features_remain_missing_without_quote_notional_data() -> None:
    legacy = tuple(
        replace(
            candle(index),
            quote_volume=None,
            taker_buy_quote_volume=None,
        )
        for index in range(70)
    )
    features = MarketFeatureEngine().calculate(instrument(), "1m", legacy)
    extra = features.additional_features

    assert extra["spot_flow.quote_imbalance_1_bars"] is None
    assert extra["spot_flow.quote_imbalance_1_bars_available"] == Decimal("0")
    assert extra["spot_flow.quote_imbalance_change_1v5"] is None
    assert extra["spot_flow.positive_quote_flow_bar_fraction_5"] is None
    assert extra["spot_flow.quote_volume_ratio_20"] is None
    assert extra["spot_flow.sell_pressure_absorption_candidate_15"] is None
    assert extra["spot_flow.buy_pressure_absorption_candidate_15"] is None

def test_multi_hour_features_require_complete_240_and_480_bar_windows() -> None:
    history = tuple(candle(index) for index in range(500))
    features = MarketFeatureEngine().calculate(instrument(), "1m", history)
    extra = features.additional_features

    assert extra["price_structure.return_240_bars"] is not None
    assert extra["price_structure.return_480_bars"] is not None
    assert extra["price_structure.range_fraction_240_bars"] is not None
    assert extra["price_structure.range_fraction_480_bars"] is not None
    assert extra["price_structure.range_position_480_bars"] is not None
    assert extra["price_structure.breakout_distance_480_bars"] is not None
    assert extra["price_structure.range_compression_60_vs_240"] is not None
    assert extra["price_structure.range_compression_240_vs_480"] is not None
    assert extra["spot_flow.quote_imbalance_240_bars"] is not None
    assert extra["spot_flow.quote_imbalance_480_bars"] is not None
    assert extra["spot_flow.quote_imbalance_change_60v240"] is not None
    assert extra["spot_flow.quote_imbalance_change_240v480"] is not None
    assert extra["spot_flow.quote_volume_ratio_240"] is not None
    assert extra["spot_flow.quote_volume_ratio_480"] is not None
    assert extra["volatility.realised_240_bars"] is not None
    assert extra["volatility.realised_480_bars"] is not None
    assert extra["volatility.compression_60_vs_240"] is not None
    assert extra["volatility.compression_240_vs_480"] is not None

    shorter = MarketFeatureEngine().calculate(
        instrument(), "1m", history[:479]
    ).additional_features
    assert shorter["price_structure.return_480_bars"] is None
    assert shorter["price_structure.range_fraction_480_bars"] is None
    assert shorter["spot_flow.quote_imbalance_480_bars"] is None
    assert shorter["volatility.realised_480_bars"] is None


@pytest.mark.asyncio
async def test_market_observation_store_preserves_market_product_identity() -> None:
    store = SQLiteMarketDataStore(":memory:")
    timestamp = candle(3).close_time
    spot = instrument()
    margin = replace(spot, product_type="margin", supports_short=True)
    spot_observation = MarketObservation(
        source_id="same-source",
        dataset="funding_rates",
        observed_at=timestamp,
        payload={"rate": "0.0001", "product": "spot"},
        instrument=spot,
        external_id="same-bucket",
    )
    margin_observation = replace(
        spot_observation,
        payload={"rate": "0.0002", "product": "margin"},
        instrument=margin,
    )

    await store.save_observations((spot_observation, margin_observation))

    stored_spot = await store.get_observations(instrument=spot)
    stored_margin = await store.get_observations(instrument=margin)
    assert len(stored_spot) == 1
    assert stored_spot[0].instrument == spot
    assert stored_spot[0].payload["product"] == "spot"
    assert len(stored_margin) == 1
    assert stored_margin[0].instrument == margin
    assert stored_margin[0].payload["product"] == "margin"
    await store.close()
