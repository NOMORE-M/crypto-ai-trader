"""Mock-HTTP contract tests for the Binance Spot adapter.

All requests use httpx.MockTransport. No DNS/network calls, real credentials,
account, testnet or exchange orders are used.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from urllib.parse import urlencode

import httpx
import pytest

from crypto_trader.exchanges.base import (
    HARD_MAXIMUM_ORDER_QUANTITY,
    AssetLimit,
    ExchangeAccountSnapshot,
    ExchangeAdapter,
    ExchangeAdapterError,
    ExchangeBalance,
    ExchangeErrorCode,
    ExchangePosition,
    FeeSchedule,
    SymbolRules,
)
from crypto_trader.exchanges.binance import BinanceSpotAdapter, LocalExchangeState
from crypto_trader.foundation import (
    Instrument,
    MarketTicker,
    OrderRequest,
    OrderResult,
    OrderSide,
    OrderStatus,
    OrderType,
    SecretValue,
)
from crypto_trader.market_intelligence import (
    ExchangeCapabilities,
    OrderBookLevel,
    OrderBookSnapshot,
)

TEST_KEY = "public-test-key-not-a-real-credential"
TEST_SECRET = "unit-test-secret-not-a-real-credential"


class FakeClock:
    def __init__(self) -> None:
        self.current = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)

    def now_utc(self) -> datetime:
        return self.current


class FakeLocalState:
    def __init__(self, value: ExchangeAccountSnapshot) -> None:
        self.value = value
        self.read_count = 0

    async def snapshot(self) -> ExchangeAccountSnapshot:
        self.read_count += 1
        return self.value


class FakeMarketData:
    exchange_id = "binance"

    def __init__(self, clock: FakeClock, instrument: Instrument) -> None:
        self.clock = clock
        self.instrument = instrument

    @property
    def capabilities(self) -> ExchangeCapabilities:
        return ExchangeCapabilities(
            exchange_id="binance",
            market_types=("crypto",),
            product_types=("spot",),
            public_tickers=True,
            historical_ohlcv=True,
            order_book=True,
            websocket_tickers=False,
            authenticated_data=False,
        )

    async def list_instruments(self, market_type: str | None = None):
        return (self.instrument,) if market_type in (None, "crypto") else ()

    async def get_ticker(self, instrument: Instrument) -> MarketTicker:
        assert instrument == self.instrument
        return MarketTicker(
            instrument=instrument,
            observed_at=self.clock.now_utc(),
            last_price=Decimal("100"),
            bid_price=Decimal("99.9"),
            ask_price=Decimal("100.1"),
        )

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ):
        return ()

    async def has_aggregate_trades(
        self, instrument: Instrument, start_time: datetime, end_time: datetime
    ) -> bool:
        return False

    async def get_order_book(
        self, instrument: Instrument, limit: int = 20
    ) -> OrderBookSnapshot:
        return OrderBookSnapshot(
            instrument=instrument,
            observed_at=self.clock.now_utc(),
            bids=(OrderBookLevel(Decimal("99.9"), Decimal("1")),),
            asks=(OrderBookLevel(Decimal("100.1"), Decimal("1")),),
        )

    async def close(self) -> None:
        return None


def instrument(*, legacy_supports_short: bool = False) -> Instrument:
    return Instrument(
        exchange_id="binance",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=legacy_supports_short,
    )


def order(clock: FakeClock, instrument_value: Instrument) -> OrderRequest:
    return OrderRequest(
        instrument=instrument_value,
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        quantity=Decimal("0.1"),
        client_order_id="unit-test-order-1",
        created_at=clock.now_utc(),
        limit_price=Decimal("100"),
    )


def credentials() -> tuple[SecretValue, SecretValue]:
    return SecretValue(TEST_KEY), SecretValue(TEST_SECRET)


def make_adapter(
    transport: httpx.AsyncBaseTransport,
    clock: FakeClock,
    instrument_value: Instrument,
    *,
    allow_trading: bool = False,
    journal_path: str = ":memory:",
    maximum_order_quantity: Decimal = HARD_MAXIMUM_ORDER_QUANTITY,
    local_state: LocalExchangeState | None = None,
    max_read_retries: int = 0,
    error_halt_threshold: int = 5,
) -> BinanceSpotAdapter:
    client = httpx.AsyncClient(
        base_url="https://api.binance.com",
        transport=transport,
        timeout=httpx.Timeout(1.0),
    )
    key, secret = credentials()
    return BinanceSpotAdapter(
        FakeMarketData(clock, instrument_value),
        api_key=key,
        api_secret=secret,
        client=client,
        clock=clock,
        journal_path=journal_path,
        maximum_order_quantity=maximum_order_quantity,
        tracked_instruments=(instrument_value,),
        local_state=local_state,
        allow_trading=allow_trading,
        max_read_retries=max_read_retries,
        error_halt_threshold=error_halt_threshold,
    )


@pytest.mark.asyncio
async def test_binance_adapter_is_read_only_by_default() -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    exchange: ExchangeAdapter = adapter
    assert exchange.capabilities.product_types == ("spot",)
    with pytest.raises(ExchangeAdapterError) as locked:
        await adapter.submit_order(order(clock, pair))
    assert locked.value.code is ExchangeErrorCode.PERMISSION
    assert requests == []
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_submit_replays_terminal_journal_result_without_new_order(
    tmp_path,
    monkeypatch,
) -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[httpx.Request] = []
    adapter = make_adapter(
        httpx.MockTransport(
            lambda request: (
                requests.append(request),
                pytest.fail(f"Unexpected HTTP request: {request.method} {request.url}"),
            )[0]
        ),
        clock,
        pair,
        allow_trading=True,
        journal_path=str(tmp_path / "terminal-order-journal.sqlite3"),
    )
    request = order(clock, pair)
    symbol = adapter._symbol(pair)
    fingerprint = BinanceSpotAdapter._fingerprint(request)
    recorded = OrderResult(
        client_order_id=request.client_order_id,
        status=OrderStatus.FILLED,
        updated_at=clock.now_utc(),
        filled_quantity=Decimal("0.1"),
        average_fill_price=Decimal("100"),
    )
    journal_lookups: list[str] = []
    query_calls: list[str] = []

    def journal_get(client_order_id: str):
        journal_lookups.append(client_order_id)
        return symbol, fingerprint, "FILLED"

    async def query_order(_instrument, client_order_id: str):
        query_calls.append(client_order_id)
        return None

    def journal_result(client_order_id: str):
        assert client_order_id == request.client_order_id
        return recorded

    monkeypatch.setattr(adapter, "_journal_get", journal_get)
    monkeypatch.setattr(adapter, "_query_order", query_order)
    monkeypatch.setattr(adapter, "_journal_result", journal_result)

    try:
        result = await adapter.submit_order(request)
        assert result == recorded
        assert journal_lookups == [request.client_order_id]
        assert query_calls == [request.client_order_id]
        assert requests == []
    finally:
        await adapter.close()


@pytest.mark.asyncio
async def test_signed_request_rechecks_credentials_before_constructing_signature(
    monkeypatch,
) -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={})

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    adapter._api_secret = None
    monkeypatch.setattr(adapter, "_ensure_credentials", lambda: None)

    with pytest.raises(ExchangeAdapterError) as missing:
        await adapter._request_json(
            "GET",
            "/api/v3/account",
            {},
            signed=True,
        )

    assert missing.value.code is ExchangeErrorCode.AUTHENTICATION
    assert requests == []
    await adapter.close()


@pytest.mark.asyncio
async def test_legacy_short_flag_does_not_reclassify_binance_spot_instrument() -> None:
    clock = FakeClock()
    legacy_pair = instrument(legacy_supports_short=True)
    adapter = make_adapter(
        httpx.MockTransport(lambda request: httpx.Response(200, json={})),
        clock,
        legacy_pair,
    )

    assert adapter.capabilities.product_types == ("spot",)
    adapter._validate_instrument(legacy_pair)
    assert adapter._symbol(legacy_pair) == "BTCUSDT"
    assert legacy_pair.supports_short is True
    await adapter.close()


@pytest.mark.parametrize("journal_path", ["relative-journal.sqlite3", ":memory:", ""])
def test_binance_live_trading_requires_absolute_persistent_journal(
    journal_path: str,
) -> None:
    clock = FakeClock()
    pair = instrument()
    key, secret = credentials()
    with pytest.raises(ValueError, match="journal_path|persistent"):
        BinanceSpotAdapter(
            FakeMarketData(clock, pair),
            api_key=key,
            api_secret=secret,
            clock=clock,
            journal_path=journal_path,
            tracked_instruments=(pair,),
            allow_trading=True,
        )


def test_binance_live_trading_rejects_journal_directory(tmp_path) -> None:
    clock = FakeClock()
    pair = instrument()
    key, secret = credentials()
    with pytest.raises(ValueError, match="regular file"):
        BinanceSpotAdapter(
            FakeMarketData(clock, pair),
            api_key=key,
            api_secret=secret,
            clock=clock,
            journal_path=tmp_path,
            tracked_instruments=(pair,),
            allow_trading=True,
        )


def test_binance_live_trading_rejects_journal_with_file_parent(tmp_path) -> None:
    clock = FakeClock()
    pair = instrument()
    key, secret = credentials()
    parent = tmp_path / "not-a-directory"
    parent.write_text("placeholder", encoding="utf-8")
    with pytest.raises(ValueError, match="parent must be a directory"):
        BinanceSpotAdapter(
            FakeMarketData(clock, pair),
            api_key=key,
            api_secret=secret,
            clock=clock,
            journal_path=parent / "journal.sqlite3",
            tracked_instruments=(pair,),
            allow_trading=True,
        )


def test_binance_adapter_rejects_quantity_limit_above_hard_ceiling() -> None:
    clock = FakeClock()
    pair = instrument()
    key, secret = credentials()
    with pytest.raises(ValueError, match="at most the hard maximum"):
        BinanceSpotAdapter(
            FakeMarketData(clock, pair),
            api_key=key,
            api_secret=secret,
            clock=clock,
            journal_path=":memory:",
            tracked_instruments=(pair,),
            allow_trading=False,
            maximum_order_quantity=HARD_MAXIMUM_ORDER_QUANTITY + Decimal("1"),
        )


@pytest.mark.asyncio
async def test_binance_adapter_rejects_order_above_hard_quantity_limit(tmp_path) -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.path)
        raise AssertionError("Quantity rejection must happen before any API request.")

    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=str(tmp_path / "order-journal.sqlite3"),
        maximum_order_quantity=Decimal("0.05"),
    )
    with pytest.raises(ExchangeAdapterError) as blocked:
        await adapter.submit_order(order(clock, pair))
    assert blocked.value.code is ExchangeErrorCode.INVALID_ORDER
    assert requests == []
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_order_requires_explicit_spot_permission(tmp_path) -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.path)
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/api/v3/account":
            return httpx.Response(
                200,
                json={
                    "canTrade": True,
                    "permissions": ["MARGIN"],
                    "balances": [{"asset": "USDT", "free": "1000", "locked": "0"}],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=str(tmp_path / "order-journal.sqlite3"),
    )
    with pytest.raises(ExchangeAdapterError) as denied:
        await adapter.submit_order(order(clock, pair))
    assert denied.value.code is ExchangeErrorCode.PERMISSION
    assert requests == ["/api/v3/time", "/api/v3/account"]
    assert adapter._journal_get("unit-test-order-1") is None
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_signed_read_resynchronizes_once_after_timestamp_skew() -> None:
    clock = FakeClock()
    pair = instrument()
    local_time_ms = int(clock.now_utc().timestamp() * 1000)
    time_calls = 0
    account_timestamps: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal time_calls
        if request.url.path == "/api/v3/time":
            time_calls += 1
            offset_ms = 15000 if time_calls == 2 else 0
            return httpx.Response(
                200,
                json={"serverTime": local_time_ms + offset_ms},
            )
        if request.url.path == "/api/v3/account":
            account_timestamps.append(int(request.url.params["timestamp"]))
            if len(account_timestamps) == 1:
                return httpx.Response(
                    400,
                    json={"code": -1021, "msg": "Timestamp outside recvWindow."},
                )
            return httpx.Response(
                200,
                json={
                    "balances": [
                        {"asset": "USDT", "free": "1000", "locked": "0"}
                    ]
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    balances = await adapter.get_balances()

    assert len(balances) == 1
    assert balances[0].asset == "USDT"
    assert account_timestamps == [local_time_ms, local_time_ms + 15000]
    assert time_calls == 2
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_signed_account_request_uses_hmac_and_normalizes_balances() -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v3/time":
            return httpx.Response(
                200,
                json={
                    "serverTime": int(clock.now_utc().timestamp() * 1000) + 250
                },
            )
        if request.url.path == "/api/v3/account":
            return httpx.Response(
                200,
                json={
                    "canTrade": True,
                    "permissions": ["SPOT"],
                    "balances": [
                        {"asset": "USDT", "free": "200.00", "locked": "10.00"},
                        {"asset": "BTC", "free": "0.1", "locked": "0.02"},
                        {"asset": "BNB", "free": "0", "locked": "0"},
                    ],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    balances = {item.asset: item for item in await adapter.get_balances()}
    assert balances["USDT"].free == Decimal("200.00")
    assert balances["USDT"].locked == Decimal("10.00")
    assert balances["BTC"].total == Decimal("0.12")
    assert "BNB" not in balances

    signed = next(item for item in requests if item.url.path == "/api/v3/account")
    assert signed.headers["X-MBX-APIKEY"] == TEST_KEY
    params = dict(signed.url.params)
    signature = params.pop("signature")
    expected = hmac.new(
        TEST_SECRET.encode(),
        urlencode(params).encode(),
        hashlib.sha256,
    ).hexdigest()
    assert signature == expected
    assert params["recvWindow"] == "5000"
    assert abs(int(params["timestamp"]) - int(clock.now_utc().timestamp() * 1000) - 250) <= 1
    await adapter.close()


def test_symbol_rules_validate_dynamic_price_order_position_and_asset_filters() -> None:
    clock = FakeClock()
    pair = instrument()
    rules = SymbolRules(
        instrument=pair,
        price_tick=Decimal("0.01"),
        quantity_step=Decimal("0.001"),
        minimum_quantity=Decimal("0.001"),
        maximum_quantity=Decimal("100"),
        minimum_notional=Decimal("10"),
        percent_price_multiplier_up=Decimal("1.2"),
        percent_price_multiplier_down=Decimal("0.8"),
        percent_price_avg_minutes=5,
        percent_price_bid_multiplier_up=Decimal("1.3"),
        percent_price_bid_multiplier_down=Decimal("0.9"),
        percent_price_ask_multiplier_up=Decimal("1.3"),
        percent_price_ask_multiplier_down=Decimal("0.7"),
        percent_price_by_side_avg_minutes=5,
        maximum_open_orders=2,
        maximum_exchange_open_orders=5,
        maximum_position=Decimal("1.0"),
        asset_limits=(
            AssetLimit("BTC", Decimal("0.8")),
            AssetLimit("USDT", Decimal("100")),
        ),
    )
    buy = OrderRequest(
        instrument=pair,
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        quantity=Decimal("0.6"),
        client_order_id="dynamic-filter-buy",
        created_at=clock.now_utc(),
        limit_price=Decimal("120"),
    )
    assert rules.validate_order(
        buy,
        reference_price=Decimal("120"),
        percent_price_reference=Decimal("100"),
        open_order_count=1,
        base_position_quantity=Decimal("0.2"),
        exchange_open_order_count=4,
    ) == ()

    oversized_buy = replace(buy, quantity=Decimal("0.9"))
    rejected = rules.validate_order(
        oversized_buy,
        reference_price=Decimal("120"),
        percent_price_reference=Decimal("100"),
        open_order_count=2,
        base_position_quantity=Decimal("0.5"),
        exchange_open_order_count=5,
    )
    assert "maximum_open_orders_exceeded" in rejected
    assert "exchange_maximum_open_orders_exceeded" in rejected
    assert "maximum_position_exceeded" in rejected
    assert "max_asset_exceeded:BTC" in rejected
    assert "max_asset_exceeded:USDT" in rejected

    missing = rules.validate_order(buy, reference_price=Decimal("120"))
    assert "percent_price_reference_unavailable" in missing
    assert "open_order_count_unavailable" in missing
    assert "base_position_quantity_unavailable" in missing
    assert "exchange_open_order_count_unavailable" in missing


@pytest.mark.asyncio
async def test_binance_dynamic_filters_parse_and_fetch_five_minute_average() -> None:
    clock = FakeClock()
    pair = instrument()
    now_ms = int(clock.now_utc().timestamp() * 1000)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": [
                            {"filterType": "PERCENT_PRICE", "multiplierUp": "1.25",
                             "multiplierDown": "0.75", "avgPriceMins": 5},
                            {"filterType": "PERCENT_PRICE_BY_SIDE", "bidMultiplierUp": "1.1",
                             "bidMultiplierDown": "0.9", "askMultiplierUp": "1.2",
                             "askMultiplierDown": "0.8", "avgPriceMins": 5},
                            {"filterType": "MAX_NUM_ORDERS", "maxNumOrders": 25},
                            {"filterType": "MAX_POSITION", "maxPosition": "2.5"},
                        ],
                    }],
                },
            )
        if request.url.path == "/api/v3/referencePrice":
            assert request.url.params["symbol"] == "BTCUSDT"
            return httpx.Response(
                200,
                json={"symbol": "BTCUSDT", "referencePrice": None, "timestamp": now_ms},
            )
        if request.url.path == "/api/v3/avgPrice":
            assert request.url.params["symbol"] == "BTCUSDT"
            return httpx.Response(
                200,
                json={"mins": 5, "price": "101.25", "closeTime": now_ms},
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    rules = await adapter.get_symbol_rules(pair)
    assert rules.percent_price_multiplier_up == Decimal("1.25")
    assert rules.percent_price_multiplier_down == Decimal("0.75")
    assert rules.percent_price_bid_multiplier_up == Decimal("1.1")
    assert rules.percent_price_ask_multiplier_down == Decimal("0.8")
    assert rules.maximum_open_orders == 25
    assert rules.maximum_position == Decimal("2.5")
    reference = await adapter._get_percent_price_reference(
        pair,
        rules,
        MarketTicker(instrument=pair, last_price=Decimal("100"), observed_at=clock.now_utc()),
    )
    assert reference == Decimal("101.25")
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_market_notional_uses_reference_price_or_vwap_fallback() -> None:
    clock = FakeClock()
    pair = instrument()
    now_ms = int(clock.now_utc().timestamp() * 1000)
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.path)
        if request.url.path == "/api/v3/referencePrice":
            return httpx.Response(
                200,
                json={"symbol": "BTCUSDT", "referencePrice": None, "timestamp": now_ms},
            )
        if request.url.path == "/api/v3/avgPrice":
            return httpx.Response(
                200,
                json={"mins": 5, "price": "98.75", "closeTime": now_ms},
            )
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    rules = SymbolRules(
        instrument=pair,
        price_tick=None,
        quantity_step=None,
        minimum_quantity=None,
        maximum_quantity=None,
        minimum_notional=Decimal("10"),
        minimum_notional_applies_to_market=True,
        minimum_notional_avg_minutes=5,
        percent_price_multiplier_up=Decimal("1.2"),
        percent_price_multiplier_down=Decimal("0.8"),
        percent_price_avg_minutes=1,
    )
    reference = await adapter._get_percent_price_reference(
        pair,
        rules,
        MarketTicker(instrument=pair, last_price=Decimal("100"), observed_at=clock.now_utc()),
        for_market_notional=True,
        for_limit_price=False,
    )
    assert reference == Decimal("98.75")
    assert requests == ["/api/v3/referencePrice", "/api/v3/avgPrice"]
    await adapter.close()


def test_market_quote_asset_max_asset_is_rejected_without_known_execution_notional() -> None:
    clock = FakeClock()
    pair = instrument()
    rules = SymbolRules(
        instrument=pair,
        price_tick=None,
        quantity_step=None,
        minimum_quantity=None,
        maximum_quantity=None,
        minimum_notional=None,
        asset_limits=(AssetLimit("USDT", Decimal("1000")),),
    )
    order = OrderRequest(
        instrument=pair,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("0.5"),
        client_order_id="market-quote-cap",
        created_at=clock.now_utc(),
    )
    assert "max_asset_market_order_notional_unbounded" in rules.validate_order(
        order,
        reference_price=Decimal("100"),
    )


@pytest.mark.asyncio
async def test_binance_account_symbol_filters_override_exchange_info_values() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": [
                            {"filterType": "PRICE_FILTER", "minPrice": "0", "maxPrice": "0",
                             "tickSize": "0.01"},
                            {"filterType": "MAX_POSITION", "maxPosition": "10"},
                        ],
                    }],
                },
            )
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    rules = await adapter.get_symbol_rules(
        pair,
        account_symbol_filters=(
            {"filterType": "PRICE_FILTER", "minPrice": "0", "maxPrice": "0", "tickSize": "0.05"},
            {"filterType": "MAX_POSITION", "maxPosition": "2.5"},
        ),
    )
    assert rules.price_tick == Decimal("0.05")
    assert rules.maximum_position == Decimal("2.5")
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_dynamic_price_filter_uses_non_null_reference_before_average() -> None:
    clock = FakeClock()
    pair = instrument()
    now_ms = int(clock.now_utc().timestamp() * 1000)
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.path)
        if request.url.path == "/api/v3/referencePrice":
            return httpx.Response(
                200,
                json={
                    "symbol": "BTCUSDT",
                    "referencePrice": "125.5",
                    "timestamp": now_ms,
                },
            )
        raise AssertionError(f"Unexpected fallback request: {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    rules = SymbolRules(
        instrument=pair,
        price_tick=None,
        quantity_step=None,
        minimum_quantity=None,
        maximum_quantity=None,
        minimum_notional=None,
        percent_price_multiplier_up=Decimal("1.2"),
        percent_price_multiplier_down=Decimal("0.8"),
        percent_price_avg_minutes=1,
        percent_price_bid_multiplier_up=Decimal("1.1"),
        percent_price_bid_multiplier_down=Decimal("0.9"),
        percent_price_ask_multiplier_up=Decimal("1.2"),
        percent_price_ask_multiplier_down=Decimal("0.8"),
        percent_price_by_side_avg_minutes=5,
    )
    reference = await adapter._get_percent_price_reference(
        pair,
        rules,
        MarketTicker(instrument=pair, last_price=Decimal("100"), observed_at=clock.now_utc()),
    )
    assert reference == Decimal("125.5")
    assert requested == ["/api/v3/referencePrice"]
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_open_orders_reject_rows_without_identity_fields() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/api/v3/openOrders":
            return httpx.Response(200, json=[{
                "symbol": "BTCUSDT",
                "side": "BUY",
                "origQty": "1",
                "executedQty": "0",
                "price": "100",
            }])
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    with pytest.raises(ExchangeAdapterError, match="identity fields were missing"):
        await adapter.list_open_orders()
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_account_filters_reject_missing_symbol_filter_array() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/api/v3/myFilters":
            return httpx.Response(
                200,
                json={"exchangeFilters": [], "assetFilters": [], "rateLimits": []},
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    with pytest.raises(
        ExchangeAdapterError,
        match="account-specific filters response was malformed",
    ):
        await adapter._get_account_filters(pair)
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_dynamic_price_filter_blocks_unsupported_and_stale_averages() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/referencePrice":
            return httpx.Response(
                200,
                json={
                    "symbol": "BTCUSDT",
                    "referencePrice": None,
                    "timestamp": int(clock.now_utc().timestamp() * 1000),
                },
            )
        if request.url.path == "/api/v3/avgPrice":
            return httpx.Response(
                200,
                json={"mins": 5, "price": "100", "closeTime": 1},
            )
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    unsupported = SymbolRules(
        instrument=pair,
        price_tick=None,
        quantity_step=None,
        minimum_quantity=None,
        maximum_quantity=None,
        minimum_notional=None,
        percent_price_multiplier_up=Decimal("1.2"),
        percent_price_multiplier_down=Decimal("0.8"),
        percent_price_avg_minutes=1,
    )
    with pytest.raises(ExchangeAdapterError):
        await adapter._get_percent_price_reference(
            pair,
            unsupported,
            MarketTicker(instrument=pair, last_price=Decimal("100"), observed_at=clock.now_utc()),
        )
    stale = SymbolRules(
        instrument=pair,
        price_tick=None,
        quantity_step=None,
        minimum_quantity=None,
        maximum_quantity=None,
        minimum_notional=None,
        percent_price_multiplier_up=Decimal("1.2"),
        percent_price_multiplier_down=Decimal("0.8"),
        percent_price_avg_minutes=5,
    )
    with pytest.raises(ExchangeAdapterError):
        await adapter._get_percent_price_reference(
            pair,
            stale,
            MarketTicker(instrument=pair, last_price=Decimal("100"), observed_at=clock.now_utc()),
        )
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_spot_algo_open_orders_are_parsed_for_order_and_position_preflight() -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.path)
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/sapi/v1/algo/spot/openOrders":
            return httpx.Response(
                200,
                json={
                    "total": 2,
                    "orders": [
                        {
                            "algoId": 14517,
                            "symbol": "BTCUSDT",
                            "side": "BUY",
                            "totalQty": "2.000",
                            "executedQty": "0.500",
                            "algoStatus": "WORKING",
                            "algoType": "TWAP",
                        },
                        {
                            "algoId": 14518,
                            "symbol": "ETHUSDT",
                            "side": "SELL",
                            "totalQty": "1.000",
                            "executedQty": "0.250",
                            "algoStatus": "WORKING",
                            "algoType": "VP",
                        },
                    ],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    orders = await adapter._get_open_spot_algo_orders()
    assert orders == (
        ("BTCUSDT", "BUY", Decimal("1.500")),
        ("ETHUSDT", "SELL", Decimal("0.750")),
    )
    assert requests == ["/api/v3/time", "/sapi/v1/algo/spot/openOrders"]
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_spot_algo_open_orders_accept_omitted_rows_when_total_is_zero() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/sapi/v1/algo/spot/openOrders":
            return httpx.Response(200, json={"total": 0})
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    assert await adapter._get_open_spot_algo_orders() == ()
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_spot_algo_open_orders_reject_malformed_count_or_quantities() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/sapi/v1/algo/spot/openOrders":
            return httpx.Response(
                200,
                json={
                    "total": 2,
                    "orders": [{
                        "algoId": 14517,
                        "symbol": "BTCUSDT",
                        "side": "BUY",
                        "totalQty": "1",
                        "executedQty": "2",
                        "algoStatus": "WORKING",
                        "algoType": "TWAP",
                    }],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    with pytest.raises(ExchangeAdapterError, match="count did not match"):
        await adapter._get_open_spot_algo_orders()
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_account_max_asset_filters_are_loaded_from_signed_my_filters() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/api/v3/myFilters":
            assert request.url.params["symbol"] == "BTCUSDT"
            return httpx.Response(
                200,
                json={
                    "exchangeFilters": [
                        {"filterType": "EXCHANGE_MAX_NUM_ORDERS", "maxNumOrders": 1000},
                    ],
                    "symbolFilters": [],
                    "assetFilters": [
                        {"filterType": "MAX_ASSET", "asset": "BTC", "limit": "0.5"},
                        {"filterType": "MAX_ASSET", "asset": "USDT", "limit": "1000"},
                    ],
                    "rateLimits": [],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    limits, maximum_exchange_orders, symbol_filters = await adapter._get_account_filters(pair)
    assert limits == (
        AssetLimit("BTC", Decimal("0.5")),
        AssetLimit("USDT", Decimal("1000")),
    )
    assert maximum_exchange_orders == 1000
    assert symbol_filters == ()
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_open_orders_resolve_many_untracked_symbols_with_one_metadata_request(
) -> None:
    clock = FakeClock()
    pair = instrument()
    metadata_requests = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal metadata_requests
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/api/v3/openOrders":
            return httpx.Response(
                200,
                json=[
                    {
                        "clientOrderId": "other-btc-buy-1",
                        "symbol": "BTCFDUSD",
                        "side": "BUY",
                        "origQty": "0.4",
                        "executedQty": "0.1",
                        "cummulativeQuoteQty": "10",
                        "status": "NEW",
                    },
                    {
                        "clientOrderId": "other-btc-buy-2",
                        "symbol": "BTCEUR",
                        "side": "BUY",
                        "origQty": "0.3",
                        "executedQty": "0",
                        "cummulativeQuoteQty": "0",
                        "status": "NEW",
                    },
                ],
            )
        if request.url.path == "/api/v3/exchangeInfo":
            metadata_requests += 1
            assert "symbol" not in request.url.params
            return httpx.Response(
                200,
                json={
                    "symbols": [
                        {
                            "symbol": "BTCFDUSD",
                            "baseAsset": "BTC",
                            "quoteAsset": "FDUSD",
                            "status": "BREAK",
                            "isSpotTradingAllowed": False,
                        },
                        {
                            "symbol": "BTCEUR",
                            "baseAsset": "BTC",
                            "quoteAsset": "EUR",
                            "status": "TRADING",
                            "isSpotTradingAllowed": True,
                        },
                    ],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    orders = await adapter.list_open_orders()
    assert len(orders) == 2
    assert metadata_requests == 1
    assert adapter._open_order_details["other-btc-buy-1"][0].base_asset == "BTC"
    assert adapter._open_order_details["other-btc-buy-2"][0].base_asset == "BTC"
    assert adapter._open_order_details["other-btc-buy-1"][2] == Decimal("0.3")
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_open_orders_retain_remaining_buy_quantity_for_max_position() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/api/v3/openOrders":
            return httpx.Response(
                200,
                json=[{
                    "clientOrderId": "existing-open-buy",
                    "symbol": "BTCUSDT",
                    "side": "BUY",
                    "origQty": "2",
                    "executedQty": "0.5",
                    "price": "100",
                    "cummulativeQuoteQty": "50",
                    "status": "PARTIALLY_FILLED",
                }],
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    orders = await adapter.list_open_orders()
    assert len(orders) == 1
    assert adapter._open_order_details["existing-open-buy"] == (
        pair,
        "BUY",
        Decimal("1.5"),
    )
    assert sum(
        (
            remaining
            for item, side, remaining in adapter._open_order_details.values()
            if item.base_asset == "BTC" and side == "BUY"
        ),
        start=Decimal("0"),
    ) == Decimal("1.5")
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_exchange_info_filters_preserve_market_notional_flags() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [
                        {
                            "status": "TRADING",
                            "isSpotTradingAllowed": True,
                            "filters": [
                                {
                                    "filterType": "PRICE_FILTER",
                                    "minPrice": "0.01",
                                    "maxPrice": "100000",
                                    "tickSize": "0.01",
                                },
                                {
                                    "filterType": "LOT_SIZE",
                                    "minQty": "0.001",
                                    "maxQty": "100",
                                    "stepSize": "0.001",
                                },
                                {
                                    "filterType": "MARKET_LOT_SIZE",
                                    "minQty": "0",
                                    "maxQty": "0",
                                    "stepSize": "0",
                                },
                                {
                                    "filterType": "NOTIONAL",
                                    "minNotional": "10",
                                    "maxNotional": "100000",
                                    "applyMinToMarket": False,
                                    "applyMaxToMarket": False,
                                    "avgPriceMins": 5,
                                },
                            ],
                        }
                    ],
                    "rateLimits": [
                        {
                            "rateLimitType": "REQUEST_WEIGHT",
                            "interval": "MINUTE",
                            "intervalNum": 1,
                            "limit": 6000,
                        }
                    ],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    rules = await adapter.get_symbol_rules(pair)
    assert rules.minimum_price == Decimal("0.01")
    assert rules.maximum_price == Decimal("100000")
    assert rules.market_quantity_step is None
    assert rules.market_minimum_quantity is None
    assert rules.market_lot_size_present
    assert rules.minimum_notional == Decimal("10")
    assert not rules.minimum_notional_applies_to_market
    assert not rules.maximum_notional_applies_to_market
    market_order = OrderRequest(
        instrument=pair,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("0.0105"),
        client_order_id="market-filter-example",
        created_at=clock.now_utc(),
    )
    # The production MARKET preflight has no notional reference when both
    # NOTIONAL applicability flags are false. The filter must not require one.
    assert rules.validate_order(
        market_order,
        reference_price=None,
    ) == ()
    limit_order = OrderRequest(
        instrument=pair,
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        quantity=Decimal("0.01"),
        limit_price=Decimal("100"),
        client_order_id="limit-filter-example",
        created_at=clock.now_utc(),
    )
    assert "minimum_notional_not_met" in rules.validate_order(
        limit_order,
        reference_price=Decimal("100"),
    )
    rate_limits = await adapter.get_rate_limits()
    assert rate_limits[0].capacity == 6000
    await adapter.close()


@pytest.mark.parametrize(
    ("minimum_applies", "maximum_applies"),
    [(True, False), (False, True)],
)
def test_market_order_requires_reference_when_any_notional_bound_applies(
    minimum_applies: bool,
    maximum_applies: bool,
) -> None:
    clock = FakeClock()
    pair = instrument()
    rules = SymbolRules(
        instrument=pair,
        price_tick=None,
        quantity_step=None,
        minimum_quantity=None,
        maximum_quantity=None,
        minimum_notional=Decimal("10"),
        maximum_notional=Decimal("100"),
        minimum_notional_applies_to_market=minimum_applies,
        maximum_notional_applies_to_market=maximum_applies,
    )
    market_order = OrderRequest(
        instrument=pair,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("1"),
        client_order_id="market-notional-reference-required",
        created_at=clock.now_utc(),
    )

    assert rules.validate_order(market_order, reference_price=None) == (
        "notional_reference_price_unavailable",
    )


def test_limit_order_notional_bounds_apply_when_market_flags_are_false() -> None:
    clock = FakeClock()
    pair = instrument()
    rules = SymbolRules(
        instrument=pair,
        price_tick=None,
        quantity_step=None,
        minimum_quantity=None,
        maximum_quantity=None,
        minimum_notional=Decimal("10"),
        maximum_notional=Decimal("100"),
        minimum_notional_applies_to_market=False,
        maximum_notional_applies_to_market=False,
    )
    limit_order = OrderRequest(
        instrument=pair,
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        quantity=Decimal("1"),
        limit_price=Decimal("5"),
        client_order_id="limit-notional-bounds-still-apply",
        created_at=clock.now_utc(),
    )

    assert rules.validate_order(limit_order, reference_price=None) == (
        "minimum_notional_not_met",
    )


@pytest.mark.asyncio
async def test_binance_new_orders_fail_closed_without_startup_reconciliation(tmp_path) -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append((request.method, request.url.path))
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/api/v3/account":
            return httpx.Response(
                200,
                json={
                    "canTrade": True,
                    "permissions": ["SPOT"],
                    "balances": [{"asset": "USDT", "free": "1000", "locked": "0"}],
                },
            )
        if request.url.path == "/api/v3/openOrders":
            return httpx.Response(200, json=[])
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=str(tmp_path / "order-journal.sqlite3"),
    )
    with pytest.raises(ExchangeAdapterError) as blocked:
        await adapter.submit_order(order(clock, pair))

    assert blocked.value.code is ExchangeErrorCode.EXCHANGE_HALTED
    assert ("POST", "/api/v3/order") not in requests
    assert adapter._reconciled is False
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_submit_rejects_insufficient_available_balances_before_journaling(
    tmp_path,
    monkeypatch,
) -> None:
    clock = FakeClock()
    pair = instrument()
    local = FakeLocalState(
        ExchangeAccountSnapshot(
            balances=(
                ExchangeBalance("BTC", Decimal("0.5")),
                ExchangeBalance("USDT", Decimal("10")),
            ),
            positions=(
                ExchangePosition(
                    instrument=pair,
                    quantity=Decimal("0.5"),
                    observed_at=clock.now_utc(),
                    average_entry_price=Decimal("80"),
                    mark_price=Decimal("100"),
                ),
            ),
            open_orders=(),
            observed_at=clock.now_utc(),
        )
    )
    adapter = make_adapter(
        httpx.MockTransport(
            lambda request: pytest.fail(
                f"Unexpected HTTP request before balance rejection: {request.method} {request.url}"
            )
        ),
        clock,
        pair,
        allow_trading=True,
        journal_path=str(tmp_path / "balance-check.sqlite3"),
        local_state=local,
    )
    adapter._reconciled = True
    preflight_events: list[str] = []
    ticker = MarketTicker(
        instrument=pair,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    fees = FeeSchedule(
        instrument=pair,
        maker_fraction=Decimal("0.001"),
        taker_fraction=Decimal("0.001"),
        observed_at=clock.now_utc(),
        source="mock",
    )
    rules = SymbolRules(
        instrument=pair,
        price_tick=None,
        quantity_step=None,
        minimum_quantity=None,
        maximum_quantity=None,
        minimum_notional=None,
    )

    async def account():
        preflight_events.append("account")
        return {"canTrade": True, "permissions": ["SPOT"]}

    async def no_open_orders():
        preflight_events.append("open_orders")
        return ()

    async def no_algo_orders():
        preflight_events.append("algo_orders")
        return ()

    async def balances():
        preflight_events.append("balances")
        return (
            ExchangeBalance("BTC", Decimal("0.05"), Decimal("0.45")),
            ExchangeBalance("USDT", Decimal("10")),
        )

    async def account_filters(_instrument):
        preflight_events.append("account_filters")
        return (), None, ()

    async def symbol_rules(_instrument, *, account_symbol_filters=()):
        preflight_events.append("symbol_rules")
        return rules

    async def ticker_for(_instrument):
        preflight_events.append("ticker")
        return ticker

    async def no_percent_price_reference(*_args, **_kwargs):
        preflight_events.append("percent_price_reference")
        return None

    async def fee_schedule(_instrument):
        preflight_events.append("fee_schedule")
        return fees

    monkeypatch.setattr(adapter, "_account", account)
    monkeypatch.setattr(adapter, "list_open_orders", no_open_orders)
    monkeypatch.setattr(adapter, "_get_open_spot_algo_orders", no_algo_orders)
    monkeypatch.setattr(adapter, "get_balances", balances)
    monkeypatch.setattr(adapter, "_get_account_filters", account_filters)
    monkeypatch.setattr(adapter, "get_symbol_rules", symbol_rules)
    monkeypatch.setattr(adapter, "get_ticker", ticker_for)
    monkeypatch.setattr(adapter, "_get_percent_price_reference", no_percent_price_reference)
    monkeypatch.setattr(adapter, "get_fee_schedule", fee_schedule)
    validate_available_balance = adapter._validate_available_balance

    def validate_balance(
        candidate: OrderRequest,
        available_balances: dict[str, ExchangeBalance],
        reference_price: Decimal,
        schedule: FeeSchedule,
    ) -> None:
        preflight_events.append("available_balance")
        validate_available_balance(
            candidate, available_balances, reference_price, schedule
        )

    monkeypatch.setattr(adapter, "_validate_available_balance", validate_balance)

    sell = OrderRequest(
        instrument=pair,
        side=OrderSide.SELL,
        order_type=OrderType.LIMIT,
        quantity=Decimal("0.1"),
        client_order_id="insufficient-free-base",
        created_at=clock.now_utc(),
        limit_price=Decimal("100"),
        reduce_only=True,
    )

    try:
        for candidate in (order(clock, pair), sell):
            with pytest.raises(ExchangeAdapterError) as blocked:
                await adapter.submit_order(candidate)
            assert blocked.value.code is ExchangeErrorCode.INSUFFICIENT_BALANCE
            assert adapter._journal_get(candidate.client_order_id) is None

        expected_preflight = [
            "account",
            "ticker",
            "open_orders",
            "algo_orders",
            "balances",
            "account_filters",
            "symbol_rules",
            "percent_price_reference",
            "fee_schedule",
            "available_balance",
        ]
        assert preflight_events == expected_preflight * 2
    finally:
        await adapter.close()


@pytest.mark.asyncio
async def test_binance_market_buy_without_ask_fails_closed_and_limit_buy_uses_limit_price(
    tmp_path,
    monkeypatch,
) -> None:
    clock = FakeClock()
    pair = instrument()
    local = FakeLocalState(
        ExchangeAccountSnapshot(
            balances=(
                ExchangeBalance("BTC", Decimal("0")),
                ExchangeBalance("USDT", Decimal("1000")),
            ),
            positions=(),
            open_orders=(),
            observed_at=clock.now_utc(),
        )
    )
    adapter = make_adapter(
        httpx.MockTransport(
            lambda request: pytest.fail(
                f"Unexpected HTTP request during synthetic preflight: {request.method} {request.url}"
            )
        ),
        clock,
        pair,
        allow_trading=True,
        journal_path=str(tmp_path / "missing-ask-buy.sqlite3"),
        local_state=local,
    )
    adapter._reconciled = True
    events: list[str] = []
    ticker = MarketTicker(
        instrument=pair,
        observed_at=clock.now_utc(),
        last_price=Decimal("80"),
        bid_price=Decimal("79"),
        ask_price=None,
    )

    async def account():
        events.append("account")
        return {"canTrade": True, "permissions": ["SPOT"]}

    async def ticker_for(_instrument):
        events.append("ticker")
        return ticker

    monkeypatch.setattr(adapter, "_account", account)
    monkeypatch.setattr(adapter, "get_ticker", ticker_for)

    market_buy = OrderRequest(
        instrument=pair,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("0.1"),
        client_order_id="market-buy-without-ask",
        created_at=clock.now_utc(),
    )
    try:
        with pytest.raises(ExchangeAdapterError) as blocked:
            await adapter.submit_order(market_buy)
        assert blocked.value.code is ExchangeErrorCode.UNAVAILABLE
        assert events == ["account", "ticker"]
        assert adapter._journal_get(market_buy.client_order_id) is None

        events.clear()
        fees = FeeSchedule(
            instrument=pair,
            maker_fraction=Decimal("0.001"),
            taker_fraction=Decimal("0.001"),
            observed_at=clock.now_utc(),
            source="synthetic",
        )
        rules = SymbolRules(
            instrument=pair,
            price_tick=None,
            quantity_step=None,
            minimum_quantity=None,
            maximum_quantity=None,
            minimum_notional=None,
        )

        async def no_open_orders(*_args, **_kwargs):
            events.append("open_orders")
            return ()

        async def no_algo_orders():
            events.append("algo_orders")
            return ()

        async def balances():
            events.append("balances")
            return (
                ExchangeBalance("BTC", Decimal("0")),
                ExchangeBalance("USDT", Decimal("1000")),
            )

        async def account_filters(_instrument):
            events.append("account_filters")
            return (), None, ()

        async def symbol_rules(_instrument, *, account_symbol_filters=()):
            events.append("symbol_rules")
            return rules

        async def no_percent_reference(*_args, **_kwargs):
            events.append("percent_price_reference")
            return None

        async def fee_schedule(_instrument):
            events.append("fee_schedule")
            return fees

        monkeypatch.setattr(adapter, "list_open_orders", no_open_orders)
        monkeypatch.setattr(adapter, "_get_open_spot_algo_orders", no_algo_orders)
        monkeypatch.setattr(adapter, "get_balances", balances)
        monkeypatch.setattr(adapter, "_get_account_filters", account_filters)
        monkeypatch.setattr(adapter, "get_symbol_rules", symbol_rules)
        monkeypatch.setattr(adapter, "_get_percent_price_reference", no_percent_reference)
        monkeypatch.setattr(adapter, "get_fee_schedule", fee_schedule)

        limit_buy = order(clock, pair)
        validate_available_balance = adapter._validate_available_balance

        def assert_submitted_limit_price(candidate, available, reference_price, schedule):
            assert candidate == limit_buy
            assert reference_price == Decimal("100")
            validate_available_balance(candidate, available, reference_price, schedule)

        monkeypatch.setattr(adapter, "_validate_available_balance", assert_submitted_limit_price)
        await adapter._validate_order_submission_preflight(limit_buy)
        assert events == [
            "ticker",
            "open_orders",
            "algo_orders",
            "balances",
            "account_filters",
            "symbol_rules",
            "percent_price_reference",
            "fee_schedule",
        ]
        assert adapter._journal_get(limit_buy.client_order_id) is None
    finally:
        await adapter.close()


@pytest.mark.asyncio
async def test_binance_spot_reduce_only_sell_uses_local_inventory_without_venue_flag(
    tmp_path,
) -> None:
    clock = FakeClock()
    pair = instrument()
    order_id = "spot-reduce-only-sell"
    requests: list[httpx.Request] = []
    now_ms = int(clock.now_utc().timestamp() * 1000)

    local = FakeLocalState(
        ExchangeAccountSnapshot(
            balances=(
                ExchangeBalance("BTC", Decimal("0.5")),
                ExchangeBalance("USDT", Decimal("1000")),
            ),
            positions=(
                ExchangePosition(
                    instrument=pair,
                    quantity=Decimal("0.5"),
                    observed_at=clock.now_utc(),
                    average_entry_price=Decimal("80"),
                    mark_price=Decimal("100"),
                ),
            ),
            open_orders=(),
            observed_at=clock.now_utc(),
        )
    )

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        path = request.url.path
        if path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": now_ms})
        if path == "/api/v3/account":
            return httpx.Response(
                200,
                json={
                    "canTrade": True,
                    "permissions": ["SPOT"],
                    "balances": [
                        {"asset": "BTC", "free": "0.5", "locked": "0"},
                        {"asset": "USDT", "free": "1000", "locked": "0"},
                    ],
                },
            )
        if path == "/api/v3/openOrders":
            return httpx.Response(200, json=[])
        if path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [
                        {
                            "status": "TRADING",
                            "isSpotTradingAllowed": True,
                            "filters": [
                                {
                                    "filterType": "PRICE_FILTER",
                                    "minPrice": "0.01",
                                    "maxPrice": "100000",
                                    "tickSize": "0.01",
                                },
                                {
                                    "filterType": "LOT_SIZE",
                                    "minQty": "0.001",
                                    "maxQty": "100",
                                    "stepSize": "0.001",
                                },
                                {
                                    "filterType": "MIN_NOTIONAL",
                                    "minNotional": "10",
                                    "applyToMarket": True,
                                    "avgPriceMins": 5,
                                },
                            ],
                        }
                    ]
                },
            )
        if path == "/sapi/v1/algo/spot/openOrders":
            return httpx.Response(200, json={"total": 0, "orders": []})
        if path == "/api/v3/myFilters":
            return httpx.Response(
                200,
                json={
                    "exchangeFilters": [],
                    "symbolFilters": [],
                    "assetFilters": [],
                    "rateLimits": [],
                },
            )
        if path == "/api/v3/account/commission":
            return httpx.Response(
                200,
                json={
                    "standardCommission": {"maker": "0.001", "taker": "0.001"},
                    "taxCommission": {"maker": "0", "taker": "0"},
                    "specialCommission": {"maker": "0", "taker": "0"},
                },
            )
        if path == "/api/v3/order" and request.method == "POST":
            params = request.url.params
            assert params["side"] == "SELL"
            assert params["quantity"] == "0.1"
            assert "reduceOnly" not in params
            return httpx.Response(
                200,
                json={
                    "symbol": "BTCUSDT",
                    "orderId": 123,
                    "clientOrderId": order_id,
                    "transactTime": now_ms,
                    "price": "100",
                    "origQty": "0.1",
                    "executedQty": "0.1",
                    "cummulativeQuoteQty": "10",
                    "status": "FILLED",
                    "timeInForce": "GTC",
                    "type": "LIMIT",
                    "side": "SELL",
                    "fills": [
                        {
                            "price": "100",
                            "qty": "0.1",
                            "commission": "0.0001",
                            "commissionAsset": "BTC",
                        }
                    ],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=str(tmp_path / "order-journal.sqlite3"),
        local_state=local,
    )
    sell = OrderRequest(
        instrument=pair,
        side=OrderSide.SELL,
        order_type=OrderType.LIMIT,
        quantity=Decimal("0.1"),
        client_order_id=order_id,
        created_at=clock.now_utc(),
        limit_price=Decimal("100"),
        reduce_only=True,
    )

    result = await adapter.submit_order(sell)

    assert result.status.value == "filled"
    assert adapter._reconciled is True
    assert local.read_count >= 2
    submitted = next(r for r in requests if r.method == "POST" and r.url.path == "/api/v3/order")
    assert submitted.url.params["side"] == "SELL"
    assert "reduceOnly" not in submitted.url.params
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_spot_reduce_only_sell_cannot_exceed_local_position(tmp_path) -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[tuple[str, str]] = []
    now_ms = int(clock.now_utc().timestamp() * 1000)
    local = FakeLocalState(
        ExchangeAccountSnapshot(
            balances=(
                ExchangeBalance("BTC", Decimal("0.5")),
                ExchangeBalance("USDT", Decimal("1000")),
            ),
            positions=(
                ExchangePosition(
                    instrument=pair,
                    quantity=Decimal("0.5"),
                    observed_at=clock.now_utc(),
                    average_entry_price=Decimal("80"),
                    mark_price=Decimal("100"),
                ),
            ),
            open_orders=(),
            observed_at=clock.now_utc(),
        )
    )

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append((request.method, request.url.path))
        path = request.url.path
        if path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": now_ms})
        if path == "/api/v3/account":
            return httpx.Response(
                200,
                json={
                    "canTrade": True,
                    "permissions": ["SPOT"],
                    "balances": [
                        {"asset": "BTC", "free": "0.5", "locked": "0"},
                        {"asset": "USDT", "free": "1000", "locked": "0"},
                    ],
                },
            )
        if path == "/api/v3/openOrders":
            return httpx.Response(200, json=[])
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=str(tmp_path / "order-journal.sqlite3"),
        local_state=local,
    )
    sell_too_much = OrderRequest(
        instrument=pair,
        side=OrderSide.SELL,
        order_type=OrderType.LIMIT,
        quantity=Decimal("0.6"),
        client_order_id="spot-reduce-only-too-large",
        created_at=clock.now_utc(),
        limit_price=Decimal("100"),
        reduce_only=True,
    )

    with pytest.raises(ExchangeAdapterError) as blocked:
        await adapter.submit_order(sell_too_much)

    assert blocked.value.code is ExchangeErrorCode.INVALID_ORDER
    assert ("POST", "/api/v3/order") not in requests
    await adapter.close()

@pytest.mark.asyncio
async def test_binance_order_journal_update_persists_status(tmp_path) -> None:
    clock = FakeClock()
    pair = instrument()
    adapter = make_adapter(
        httpx.MockTransport(lambda request: httpx.Response(200, json={})),
        clock,
        pair,
        journal_path=str(tmp_path / "order-journal.sqlite3"),
    )
    request = order(clock, pair)
    fingerprint = BinanceSpotAdapter._fingerprint(request)
    adapter._journal_put(request, "BTCUSDT", fingerprint, "SUBMITTING", None)

    adapter._journal_update(request.client_order_id, "FILLED", None)

    journal_record = adapter._journal_get(request.client_order_id)
    assert journal_record is not None
    assert journal_record[2] == "FILLED"
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_persistent_kill_switch_blocks_orders_after_restart(tmp_path) -> None:
    clock = FakeClock()
    pair = instrument()
    journal = str(tmp_path / "halt-journal.sqlite3")
    calls: list[str] = []

    def first_handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/api/v3/openOrders":
            return httpx.Response(200, json=[])
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(
        httpx.MockTransport(first_handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=journal,
    )
    assert await adapter.halt() == ()
    assert "/api/v3/openOrders" in calls
    await adapter.close()

    restart_calls: list[str] = []

    def restarted_handler(request: httpx.Request) -> httpx.Response:
        restart_calls.append(request.url.path)
        raise AssertionError("A persisted halt must block before any network request.")

    restarted = make_adapter(
        httpx.MockTransport(restarted_handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=journal,
    )
    with pytest.raises(ExchangeAdapterError) as halted:
        await restarted.submit_order(order(clock, pair))
    assert halted.value.code is ExchangeErrorCode.EXCHANGE_HALTED
    with pytest.raises(ExchangeAdapterError) as resume_denied:
        await restarted.resume()
    assert resume_denied.value.code is ExchangeErrorCode.EXCHANGE_HALTED
    assert restart_calls == []
    await restarted.close()


@pytest.mark.parametrize("post_failure", ("timeout", "server_error"))
@pytest.mark.asyncio
async def test_ambiguous_order_timeout_is_resolved_by_query_after_restart(
    tmp_path,
    post_failure: str,
) -> None:
    clock = FakeClock()
    pair = instrument()
    post_calls = 0
    query_calls = 0
    trade_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal post_calls, query_calls, trade_calls
        path = request.url.path
        if path == "/api/v3/time":
            return httpx.Response(
                200,
                json={"serverTime": int(clock.now_utc().timestamp() * 1000)},
            )
        if path == "/api/v3/account":
            return httpx.Response(
                200,
                json={
                    "canTrade": True,
                    "permissions": ["SPOT"],
                    "balances": [{"asset": "USDT", "free": "1000", "locked": "0"}],
                },
            )
        if path == "/api/v3/openOrders":
            return httpx.Response(200, json=[])
        if path == "/api/v3/myFilters":
            return httpx.Response(
                200,
                json={
                    "exchangeFilters": [],
                    "symbolFilters": [],
                    "assetFilters": [],
                    "rateLimits": [],
                },
            )
        if path == "/sapi/v1/algo/spot/openOrders":
            return httpx.Response(200, json={"total": 0, "orders": []})
        if path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [
                        {
                            "status": "TRADING",
                            "isSpotTradingAllowed": True,
                            "filters": [
                                {
                                    "filterType": "PRICE_FILTER",
                                    "minPrice": "0.01",
                                    "maxPrice": "100000",
                                    "tickSize": "0.01",
                                },
                                {
                                    "filterType": "LOT_SIZE",
                                    "minQty": "0.001",
                                    "maxQty": "100",
                                    "stepSize": "0.001",
                                },
                                {
                                    "filterType": "MARKET_LOT_SIZE",
                                    "minQty": "0.001",
                                    "maxQty": "100",
                                    "stepSize": "0.001",
                                },
                                {
                                    "filterType": "MIN_NOTIONAL",
                                    "minNotional": "10",
                                    "applyToMarket": True,
                                    "avgPriceMins": 5,
                                },
                            ],
                        }
                    ]
                },
            )
        if path == "/api/v3/account/commission":
            return httpx.Response(
                200,
                json={
                    "standardCommission": {"maker": "0.001", "taker": "0.001"},
                    "taxCommission": {"maker": "0", "taker": "0"},
                    "specialCommission": {"maker": "0", "taker": "0"},
                },
            )
        if path == "/api/v3/order" and request.method == "POST":
            post_calls += 1
            if post_failure == "timeout":
                raise httpx.ReadTimeout("simulated timeout", request=request)
            return httpx.Response(
                503,
                json={"code": -1003, "msg": "simulated ambiguous server response"},
            )
        if path == "/api/v3/order" and request.method == "GET":
            query_calls += 1
            if request.url.params.get("origClientOrderId") == "unit-test-order-2":
                return httpx.Response(
                    400,
                    json={"code": -2013, "msg": "Order does not exist."},
                )
            duplicate_fills = [
                {
                    "tradeId": 7,
                    "price": "100",
                    "qty": "0.1",
                    "commission": "0.01",
                    "commissionAsset": "USDT",
                },
                {
                    "tradeId": 7,
                    "price": "100",
                    "qty": "0.1",
                    "commission": "0.01",
                    "commissionAsset": "USDT",
                },
            ]
            return httpx.Response(
                200,
                json={
                    "orderId": 4242,
                    "clientOrderId": "unit-test-order-1",
                    "status": "FILLED",
                    "executedQty": "0.1",
                    "cummulativeQuoteQty": "10",
                    "updateTime": int(clock.now_utc().timestamp() * 1000),
                    "fills": duplicate_fills,
                },
            )
        if path == "/api/v3/myTrades":
            trade_calls += 1
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 7,
                        "orderId": 4242,
                        "price": "100",
                        "qty": "0.1",
                        "commission": "0.01",
                        "commissionAsset": "USDT",
                    },
                    {
                        "id": 7,
                        "orderId": 4242,
                        "price": "100",
                        "qty": "0.1",
                        "commission": "0.01",
                        "commissionAsset": "USDT",
                    },
                ],
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    journal = str(tmp_path / "binance-journal.sqlite3")
    local = FakeLocalState(
        ExchangeAccountSnapshot(
            balances=(ExchangeBalance("USDT", Decimal("1000")),),
            positions=(),
            open_orders=(),
            observed_at=clock.now_utc(),
        )
    )
    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=journal,
        local_state=local,
    )
    with pytest.raises(ExchangeAdapterError) as first:
        await adapter.submit_order(order(clock, pair))
    assert first.value.code is ExchangeErrorCode.TIMEOUT_UNKNOWN
    assert first.value.outcome_unknown
    assert post_calls == 1
    await adapter.close()

    # After restart, querying the exchange resolves the journalled intent.
    # Duplicate trade rows must not inflate the reconstructed commission.
    restarted = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=journal,
        local_state=local,
    )
    resolved = await restarted.submit_order(order(clock, pair))

    assert resolved.status is OrderStatus.FILLED
    assert resolved.filled_quantity == Decimal("0.1")
    assert resolved.average_fill_price == Decimal("100")
    assert resolved.fee_amount == Decimal("0.01")
    assert resolved.fee_currency == "USDT"
    assert post_calls == 1
    assert query_calls == 1
    assert trade_calls == 1

    # An absent query result remains ambiguous. Even after another restart,
    # the journalled client ID must never be posted a second time.
    second_order = replace(
        order(clock, pair),
        client_order_id="unit-test-order-2",
    )
    with pytest.raises(ExchangeAdapterError) as second_timeout:
        await restarted.submit_order(second_order)
    assert second_timeout.value.code is ExchangeErrorCode.TIMEOUT_UNKNOWN
    assert second_timeout.value.outcome_unknown
    assert post_calls == 2
    await restarted.close()

    restarted_again = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=journal,
        local_state=local,
    )
    with pytest.raises(ExchangeAdapterError) as unresolved:
        await restarted_again.submit_order(second_order)
    assert unresolved.value.code is ExchangeErrorCode.TIMEOUT_UNKNOWN
    assert unresolved.value.outcome_unknown
    assert post_calls == 2
    assert query_calls == 2
    assert trade_calls == 1
    await restarted_again.close()


@pytest.mark.asyncio
async def test_binance_fee_schedule_includes_side_components_and_keeps_discount_conservative(
) -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.path)
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/api/v3/account/commission":
            return httpx.Response(
                200,
                json={
                    "standardCommission": {
                        "maker": "0.001",
                        "taker": "0.0012",
                        "buyer": "0.0003",
                        "seller": "0.0004",
                    },
                    "taxCommission": {
                        "maker": "0.00001",
                        "taker": "0.00002",
                        "buyer": "0.00003",
                        "seller": "0.00004",
                    },
                    "specialCommission": {
                        "maker": "0.0001",
                        "taker": "0.0002",
                        "buyer": "0.0003",
                        "seller": "0.0004",
                    },
                    "discount": {
                        "enabledForAccount": True,
                        "enabledForSymbol": True,
                        "discountAsset": "BNB",
                        "discount": "0.25",
                    },
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    fees = await adapter.get_fee_schedule(pair)

    assert fees.maker_fraction == Decimal("0.00111")
    assert fees.taker_fraction == Decimal("0.00142")
    assert fees.buyer_fraction == Decimal("0.00063")
    assert fees.seller_fraction == Decimal("0.00084")
    assert fees.discount_asset == "BNB"
    assert fees.discount_enabled_for_account
    assert fees.discount_enabled_for_symbol
    assert fees.standard_discount_multiplier == Decimal("0.25")
    # Gross remains the default even when the account and symbol are eligible.
    assert fees.maker_fraction_for(OrderSide.BUY) == Decimal("0.00174")
    assert fees.maker_fraction_for(OrderSide.SELL) == Decimal("0.00195")
    assert fees.taker_fraction_for(OrderSide.BUY) == Decimal("0.00205")
    assert fees.taker_fraction_for(OrderSide.SELL) == Decimal("0.00226")
    # The explicit estimate discounts standard rates only; tax/special remain.
    assert fees.maker_fraction_for(
        OrderSide.BUY, apply_bnb_discount=True
    ) == Decimal("0.000765")
    assert fees.maker_fraction_for(
        OrderSide.SELL, apply_bnb_discount=True
    ) == Decimal("0.00090")
    assert fees.taker_fraction_for(
        OrderSide.BUY, apply_bnb_discount=True
    ) == Decimal("0.000925")
    assert fees.taker_fraction_for(
        OrderSide.SELL, apply_bnb_discount=True
    ) == Decimal("0.00106")
    assert replace(
        fees,
        discount_enabled_for_account=False,
    ).taker_fraction_for(OrderSide.BUY, apply_bnb_discount=True) == Decimal("0.00205")
    assert replace(
        fees,
        discount_enabled_for_symbol=False,
    ).taker_fraction_for(OrderSide.BUY, apply_bnb_discount=True) == Decimal("0.00205")
    assert requests == ["/api/v3/time", "/api/v3/account/commission"]
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_order_fee_attribution_groups_assets_and_clears_single_asset_summary(
) -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[httpx.Request] = []
    trades = [
        {"id": 1, "commission": "0.004", "commissionAsset": "USDT"},
        # Duplicate trade IDs are ignored even if a replay reports another asset.
        {"id": 1, "commission": "9", "commissionAsset": "BNB"},
        {"id": 2, "commission": "0.002", "commissionAsset": "BNB"},
        {"id": 3, "commission": "0.003", "commissionAsset": "USDT"},
        {"id": 4, "commission": "0", "commissionAsset": ""},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/api/v3/myTrades":
            assert request.url.params["symbol"] == "BTCUSDT"
            assert request.url.params["orderId"] == "123"
            assert request.url.params["fromId"] == "0"
            assert request.url.params["limit"] == "1000"
            return httpx.Response(200, json=trades)
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    attribution = await adapter.get_order_fee_attribution(pair, "123")

    assert attribution.exchange_order_id == "123"
    assert attribution.trade_count == 4
    assert [(item.asset, item.amount) for item in attribution.commissions] == [
        ("BNB", Decimal("0.002")),
        ("USDT", Decimal("0.007")),
    ]
    assert attribution.quote_equivalent_amount is None

    # The legacy OrderResult only supports one fee asset. Do not leave a partial
    # single-asset summary when the complete trade history shows multiple assets.
    original = OrderResult(
        client_order_id="client-123",
        status=OrderStatus.FILLED,
        updated_at=clock.now_utc(),
        exchange_order_id="123",
        filled_quantity=Decimal("0.5"),
        average_fill_price=Decimal("100"),
        fee_amount=Decimal("0.004"),
        fee_currency="USDT",
    )
    enriched = await adapter._enrich_order_commission(pair, original)
    assert enriched.fee_amount is None
    assert enriched.fee_currency is None
    assert [request.url.path for request in requests] == [
        "/api/v3/time",
        "/api/v3/myTrades",
        "/api/v3/myTrades",
    ]
    await adapter.close()


@pytest.mark.parametrize(
    ("commission_asset", "expected_quote_equivalent"),
    (
        ("USDT", Decimal("0.007")),
        ("BTC", None),
        ("BNB", None),
    ),
)
@pytest.mark.asyncio
async def test_binance_quote_equivalent_fee_requires_quote_asset_commission(
    commission_asset: str,
    expected_quote_equivalent: Decimal | None,
) -> None:
    clock = FakeClock()
    pair = instrument()
    trade = {
        "id": 51,
        "commission": "0.007",
        "commissionAsset": commission_asset,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/time":
            return httpx.Response(
                200,
                json={"serverTime": int(clock.now_utc().timestamp() * 1000)},
            )
        if request.url.path == "/api/v3/myTrades":
            return httpx.Response(200, json=[trade])
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    attribution = await adapter.get_order_fee_attribution(pair, "123")

    assert attribution.quote_equivalent_amount == expected_quote_equivalent
    original = OrderResult(
        client_order_id="fee-asset-order",
        status=OrderStatus.FILLED,
        updated_at=clock.now_utc(),
        exchange_order_id="123",
        filled_quantity=Decimal("0.1"),
        average_fill_price=Decimal("100"),
        fee_amount=Decimal("0.007"),
        fee_currency="USDT",
    )
    enriched = await adapter._enrich_order_commission(pair, original)
    assert enriched.fee_amount == Decimal("0.007")
    assert enriched.fee_currency == commission_asset
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_missing_trade_commission_amount_is_unknown_not_zero() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/time":
            return httpx.Response(
                200,
                json={"serverTime": int(clock.now_utc().timestamp() * 1000)},
            )
        if request.url.path == "/api/v3/myTrades":
            return httpx.Response(200, json=[{"id": 52, "commissionAsset": "USDT"}])
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    with pytest.raises(ExchangeAdapterError) as error:
        await adapter.get_order_fee_attribution(pair, "123")

    assert error.value.code is ExchangeErrorCode.UNKNOWN
    assert "missing its commission amount" in str(error.value)
    await adapter.close()


@pytest.mark.parametrize(
    "fills",
    (
        (
            {"tradeId": 1, "commission": "0.01", "commissionAsset": "USDT"},
            {"tradeId": 2, "commissionAsset": "USDT"},
        ),
        (
            {"tradeId": 1, "commission": "0.01", "commissionAsset": "USDT"},
            {"tradeId": 2, "commission": "0.02"},
        ),
    ),
)
@pytest.mark.asyncio
async def test_binance_order_payload_does_not_publish_partial_or_unlabelled_fee(
    fills: tuple[dict[str, str], ...],
) -> None:
    clock = FakeClock()
    pair = instrument()
    adapter = make_adapter(httpx.MockTransport(lambda _request: httpx.Response(500)), clock, pair)
    result = adapter._result_from_payload(
        {
            "status": "FILLED",
            "orderId": 124,
            "clientOrderId": "partial-commission-payload",
            "executedQty": "0.2",
            "cummulativeQuoteQty": "20",
            "fills": list(fills),
        }
    )

    assert result.fee_amount is None
    assert result.fee_currency is None
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_empty_trade_result_has_unknown_quote_equivalent_not_zero() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/time":
            return httpx.Response(
                200,
                json={"serverTime": int(clock.now_utc().timestamp() * 1000)},
            )
        if request.url.path == "/api/v3/myTrades":
            return httpx.Response(200, json=[])
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    attribution = await adapter.get_order_fee_attribution(pair, "123")

    assert attribution.trade_count == 0
    assert attribution.commissions == ()
    assert attribution.quote_equivalent_amount is None
    original = OrderResult(
        client_order_id="empty-trade-order",
        status=OrderStatus.FILLED,
        updated_at=clock.now_utc(),
        exchange_order_id="123",
        filled_quantity=Decimal("0.1"),
        average_fill_price=Decimal("100"),
        fee_amount=Decimal("0.01"),
        fee_currency="USDT",
    )
    enriched = await adapter._enrich_order_commission(pair, original)
    assert enriched.fee_amount is None
    assert enriched.fee_currency is None
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_observed_zero_commission_is_distinct_from_missing_trades() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/time":
            return httpx.Response(
                200,
                json={"serverTime": int(clock.now_utc().timestamp() * 1000)},
            )
        if request.url.path == "/api/v3/myTrades":
            return httpx.Response(
                200,
                json=[{"id": 53, "commission": "0", "commissionAsset": ""}],
            )
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    original = OrderResult(
        client_order_id="zero-fee-order",
        status=OrderStatus.FILLED,
        updated_at=clock.now_utc(),
        exchange_order_id="123",
        filled_quantity=Decimal("0.1"),
        average_fill_price=Decimal("100"),
        fee_amount=Decimal("0.01"),
        fee_currency="USDT",
    )
    enriched = await adapter._enrich_order_commission(pair, original)

    assert enriched.fee_amount == Decimal("0")
    assert enriched.fee_currency == pair.quote_asset
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_order_fee_attribution_paginates_from_earliest_trade(
    monkeypatch,
) -> None:
    clock = FakeClock()
    pair = instrument()
    pages = {
        "0": [
            {"id": 10, "commission": "0.001", "commissionAsset": "USDT"},
            {"id": 11, "commission": "0.002", "commissionAsset": "BNB"},
        ],
        "12": [
            {"id": 12, "commission": "0.003", "commissionAsset": "BNB"},
        ],
    }
    request_pages: list[str] = []
    monkeypatch.setattr(
        "crypto_trader.exchanges.binance.spot._MY_TRADES_PAGE_SIZE",
        2,
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if request.url.path == "/api/v3/myTrades":
            assert request.url.params["orderId"] == "123"
            assert request.url.params["limit"] == "2"
            from_id = request.url.params["fromId"]
            request_pages.append(from_id)
            return httpx.Response(200, json=pages.get(from_id, []))
        raise AssertionError(f"Unexpected mocked route: {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    attribution = await adapter.get_order_fee_attribution(pair, "123")

    assert request_pages == ["0", "12"]
    assert attribution.trade_count == 3
    assert [(item.asset, item.amount) for item in attribution.commissions] == [
        ("BNB", Decimal("0.005")),
        ("USDT", Decimal("0.001")),
    ]
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_read_rate_limit_uses_retry_after_backoff(monkeypatch) -> None:
    clock = FakeClock()
    pair = instrument()
    calls = 0
    delays: list[float] = []

    async def capture_sleep(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr("crypto_trader.exchanges.binance.spot.asyncio.sleep", capture_sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        assert request.method == "GET"
        assert request.url.path == "/api/v3/exchangeInfo"
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": "0.25"})
        return httpx.Response(
            200,
            json={
                "rateLimits": [
                    {
                        "rateLimitType": "REQUEST_WEIGHT",
                        "interval": "MINUTE",
                        "intervalNum": 1,
                        "limit": 6000,
                    }
                ]
            },
        )

    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        max_read_retries=1,
    )
    limits = await adapter.get_rate_limits()

    assert calls == 2
    assert delays == [0.25]
    assert len(limits) == 1
    assert limits[0].limit_type == "REQUEST_WEIGHT"
    assert limits[0].capacity == 6000
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_order_result_retains_venue_update_time_under_local_clock_skew() -> None:
    clock = FakeClock()
    pair = instrument()
    adapter = make_adapter(
        httpx.MockTransport(
            lambda request: pytest.fail(
                f"Unexpected HTTP request while parsing an order result: {request.url}"
            )
        ),
        clock,
        pair,
    )
    local_received_at = clock.now_utc()
    venue_update_ms = int(local_received_at.timestamp() * 1000) + 30_000
    venue_update_at = datetime.fromtimestamp(venue_update_ms / 1000, tz=UTC)

    result = adapter._result_from_payload(
        {
            "orderId": 4242,
            "clientOrderId": "venue-time-provenance",
            "status": "FILLED",
            "executedQty": "1",
            "cummulativeQuoteQty": "100",
            "updateTime": venue_update_ms,
        }
    )

    assert result.updated_at == venue_update_at
    assert result.updated_at != local_received_at
    assert clock.now_utc() == local_received_at
    await adapter.close()


@pytest.mark.parametrize("read_failure", ("timeout", "server_error"))
@pytest.mark.asyncio
async def test_binance_transient_read_errors_retry_with_bounded_backoff(
    monkeypatch,
    read_failure: str,
) -> None:
    clock = FakeClock()
    pair = instrument()
    calls = 0
    delays: list[float] = []

    async def capture_sleep(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr(
        "crypto_trader.exchanges.binance.spot.asyncio.sleep",
        capture_sleep,
    )

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        assert request.method == "GET"
        assert request.url.path == "/api/v3/exchangeInfo"
        calls += 1
        if calls == 1:
            if read_failure == "timeout":
                raise httpx.ReadTimeout("simulated read timeout", request=request)
            return httpx.Response(
                503,
                json={"code": -1003, "msg": "temporarily unavailable"},
            )
        return httpx.Response(
            200,
            json={
                "rateLimits": [
                    {
                        "rateLimitType": "REQUEST_WEIGHT",
                        "interval": "MINUTE",
                        "intervalNum": 1,
                        "limit": 6000,
                    }
                ]
            },
        )

    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        max_read_retries=2,
    )
    limits = await adapter.get_rate_limits()

    assert calls == 2
    assert delays == [0.5]
    assert len(limits) == 1
    assert limits[0].capacity == 6000
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_mutation_rate_limit_is_not_retried() -> None:
    clock = FakeClock()
    pair = instrument()
    mutation_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal mutation_calls
        if request.url.path == "/api/v3/time":
            return httpx.Response(
                200,
                json={"serverTime": int(clock.now_utc().timestamp() * 1000)},
            )
        if request.url.path == "/api/v3/order" and request.method == "POST":
            mutation_calls += 1
            return httpx.Response(429, headers={"Retry-After": "0.5"})
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        max_read_retries=3,
    )
    with pytest.raises(ExchangeAdapterError) as limited:
        await adapter._signed_request(
            "POST",
            "/api/v3/order",
            {"symbol": "BTCUSDT"},
            mutation=True,
        )

    assert limited.value.code is ExchangeErrorCode.RATE_LIMIT
    assert limited.value.retry_after == pytest.approx(0.5)
    assert mutation_calls == 1
    await adapter.close()


@pytest.mark.asyncio
async def test_repeated_exchange_read_errors_trip_halt_before_order_submission(tmp_path) -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append((request.method, request.url.path))
        return httpx.Response(503, json={"code": -1003, "msg": "temporarily unavailable"})

    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=str(tmp_path / "order-journal.sqlite3"),
        error_halt_threshold=2,
    )

    for _ in range(2):
        with pytest.raises(ExchangeAdapterError) as failed:
            await adapter.get_rate_limits()
        assert failed.value.code is ExchangeErrorCode.UNAVAILABLE

    with pytest.raises(ExchangeAdapterError) as halted:
        await adapter.submit_order(order(clock, pair))

    assert halted.value.code is ExchangeErrorCode.EXCHANGE_HALTED
    assert requests == [
        ("GET", "/api/v3/exchangeInfo"),
        ("GET", "/api/v3/exchangeInfo"),
    ]
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_account_symbol_filter_partial_override_preserves_exchange_fields() -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": [{
                            "filterType": "PRICE_FILTER",
                            "minPrice": "1",
                            "maxPrice": "10000",
                            "tickSize": "0.01",
                        }],
                    }],
                },
            )
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    rules = await adapter.get_symbol_rules(
        pair,
        account_symbol_filters=(
            {"filterType": "PRICE_FILTER", "tickSize": "0.05"},
        ),
    )

    assert rules.price_tick == Decimal("0.05")
    assert rules.minimum_price == Decimal("1")
    assert rules.maximum_price == Decimal("10000")
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_signed_request_copies_params_before_adding_signature() -> None:
    clock = FakeClock()
    pair = instrument()
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v3/time":
            return httpx.Response(
                200,
                json={"serverTime": int(clock.now_utc().timestamp() * 1000)},
            )
        if request.url.path == "/api/v3/account":
            return httpx.Response(200, json={"canTrade": True, "permissions": ["SPOT"]})
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    params = {"symbol": "BTCUSDT"}
    payload = await adapter._request_json(
        "GET",
        "/api/v3/account",
        params,
        signed=True,
    )

    assert payload["canTrade"] is True
    assert params == {"symbol": "BTCUSDT"}
    signed = next(item for item in requests if item.url.path == "/api/v3/account")
    assert signed.headers["X-MBX-APIKEY"] == TEST_KEY
    signed_params = dict(signed.url.params)
    signature = signed_params.pop("signature")
    expected = hmac.new(
        TEST_SECRET.encode(),
        urlencode(signed_params).encode(),
        hashlib.sha256,
    ).hexdigest()
    assert signature == expected
    assert signed_params["symbol"] == "BTCUSDT"
    assert signed_params["recvWindow"] == "5000"
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_http_418_ban_is_not_retried_even_with_read_retry_budget(
    monkeypatch,
) -> None:
    clock = FakeClock()
    pair = instrument()
    calls = 0
    delays: list[float] = []

    async def capture_sleep(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr(
        "crypto_trader.exchanges.binance.spot.asyncio.sleep",
        capture_sleep,
    )

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        assert request.method == "GET"
        assert request.url.path == "/api/v3/exchangeInfo"
        calls += 1
        return httpx.Response(418, headers={"Retry-After": "2"})

    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        max_read_retries=3,
    )
    with pytest.raises(ExchangeAdapterError) as banned:
        await adapter.get_rate_limits()

    assert banned.value.code is ExchangeErrorCode.RATE_LIMIT
    assert banned.value.venue_code == "418"
    assert banned.value.retry_after == pytest.approx(2.0)
    assert banned.value.retryable is False
    assert calls == 1
    assert delays == []
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_mutation_timestamp_skew_is_not_replayed() -> None:
    clock = FakeClock()
    pair = instrument()
    local_time_ms = int(clock.now_utc().timestamp() * 1000)
    time_calls = 0
    mutation_timestamps: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal time_calls
        if request.url.path == "/api/v3/time":
            time_calls += 1
            return httpx.Response(200, json={"serverTime": local_time_ms})
        if request.url.path == "/api/v3/order" and request.method == "POST":
            mutation_timestamps.append(int(request.url.params["timestamp"]))
            return httpx.Response(
                400,
                json={"code": -1021, "msg": "Timestamp outside recvWindow."},
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    with pytest.raises(ExchangeAdapterError) as skew:
        await adapter._signed_request(
            "POST",
            "/api/v3/order",
            {"symbol": "BTCUSDT", "newClientOrderId": "clock-skew-mutation"},
            mutation=True,
        )

    assert skew.value.venue_code == "-1021"
    assert skew.value.outcome_unknown is False
    assert time_calls == 1
    assert mutation_timestamps == [local_time_ms]
    await adapter.close()


def _complete_public_symbol_filters(
    *,
    minimum_notional: str = "10",
    maximum_notional: str = "20",
    apply_min_to_market: bool = False,
    apply_max_to_market: bool = False,
    avg_price_minutes: int = 5,
) -> list[dict[str, object]]:
    return [
        {
            "filterType": "PRICE_FILTER",
            "minPrice": "90",
            "maxPrice": "110",
            "tickSize": "0.01",
        },
        {
            "filterType": "LOT_SIZE",
            "minQty": "0.001",
            "maxQty": "100",
            "stepSize": "0.001",
        },
        {
            "filterType": "MARKET_LOT_SIZE",
            "minQty": "0.01",
            "maxQty": "10",
            "stepSize": "0.01",
        },
        {
            "filterType": "NOTIONAL",
            "minNotional": minimum_notional,
            "maxNotional": maximum_notional,
            "applyMinToMarket": apply_min_to_market,
            "applyMaxToMarket": apply_max_to_market,
            "avgPriceMins": avg_price_minutes,
        },
    ]


@pytest.mark.asyncio
async def test_binance_public_filter_snapshot_hashes_payload_and_keeps_unknowns() -> None:
    clock = FakeClock()
    pair = instrument()
    filters = _complete_public_symbol_filters()
    filters.append({"filterType": "FUTURE_VENUE_FILTER", "value": "opaque"})

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": filters,
                    }],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    snapshot = await adapter.get_symbol_filter_snapshot(pair)

    expected_raw = json.dumps(
        filters,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    assert snapshot.raw_filters_json == expected_raw
    assert snapshot.raw_filter_sha256 == hashlib.sha256(
        expected_raw.encode("utf-8")
    ).hexdigest()
    assert snapshot.instrument == pair
    assert snapshot.venue_symbol == "BTCUSDT"
    assert snapshot.source == "binance_spot_rest:/api/v3/exchangeInfo"
    assert snapshot.observed_at == clock.now_utc()
    assert snapshot.parser_schema_version == "binance-spot-symbol-filters-v1"
    assert "FUTURE_VENUE_FILTER" in snapshot.unknown_filter_types
    assert snapshot.completeness_state == "unknown"
    assert snapshot.rules is not None
    assert snapshot.rules.minimum_notional == Decimal("10")
    assert snapshot.rules.maximum_notional == Decimal("20")
    assert snapshot.rules.market_quantity_step == Decimal("0.01")
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_filter_evidence_checks_notional_and_market_lot_size() -> None:
    clock = FakeClock()
    pair = instrument()
    filters = _complete_public_symbol_filters()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": filters,
                    }],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    ticker = MarketTicker(
        instrument=pair,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99.9"),
        ask_price=Decimal("100.1"),
    )

    def limit_order(client_id: str, quantity: str, price: str) -> OrderRequest:
        return OrderRequest(
            instrument=pair,
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal(quantity),
            client_order_id=client_id,
            created_at=clock.now_utc(),
            limit_price=Decimal(price),
        )

    exact_minimum = await adapter.get_order_filter_evidence(
        limit_order("limit-exact-min", "0.1", "100"),
        ticker,
    )
    below_minimum = await adapter.get_order_filter_evidence(
        limit_order("limit-below-min", "0.1", "99.99"),
        ticker,
    )
    exact_maximum = await adapter.get_order_filter_evidence(
        limit_order("limit-exact-max", "0.2", "100"),
        ticker,
    )
    above_maximum = await adapter.get_order_filter_evidence(
        limit_order("limit-above-max", "0.201", "100"),
        ticker,
    )
    assert exact_minimum.fidelity_state == "complete"
    assert exact_minimum.symbol_filter_result == "pass"
    assert below_minimum.symbol_filter_result == "fail"
    assert "minimum_notional_not_met" in below_minimum.reason_codes
    assert exact_maximum.symbol_filter_result == "pass"
    assert above_maximum.symbol_filter_result == "fail"
    assert "maximum_notional_exceeded" in above_maximum.reason_codes

    def market_order(client_id: str, quantity: str) -> OrderRequest:
        return OrderRequest(
            instrument=pair,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=Decimal(quantity),
            client_order_id=client_id,
            created_at=clock.now_utc(),
        )

    min_price_fail = await adapter.get_order_filter_evidence(
        limit_order("limit-below-min-price", "0.1", "89.99"),
        ticker,
    )
    max_price_fail = await adapter.get_order_filter_evidence(
        limit_order("limit-above-max-price", "0.1", "110.01"),
        ticker,
    )
    tick_fail = await adapter.get_order_filter_evidence(
        limit_order("limit-price-tick-mismatch", "0.1", "100.005"),
        ticker,
    )
    assert "minimum_price_not_met" in min_price_fail.reason_codes
    assert "maximum_price_exceeded" in max_price_fail.reason_codes
    assert "price_tick_mismatch" in tick_fail.reason_codes

    market_step_mismatch = await adapter.get_order_filter_evidence(
        market_order("market-market-lot-step", "0.015"),
        ticker,
    )
    market_step_pass = await adapter.get_order_filter_evidence(
        market_order("market-market-lot-pass", "0.02"),
        ticker,
    )
    assert market_step_mismatch.symbol_filter_result == "fail"
    assert "quantity_step_mismatch" in market_step_mismatch.reason_codes
    assert market_step_pass.symbol_filter_result == "pass"
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_market_notional_evidence_uses_reference_and_flags() -> None:
    clock = FakeClock()
    pair = instrument()
    filters = _complete_public_symbol_filters(
        minimum_notional="10",
        maximum_notional="15",
        apply_min_to_market=True,
        apply_max_to_market=True,
        avg_price_minutes=5,
    )
    now_ms = int(clock.now_utc().timestamp() * 1000)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": filters,
                    }],
                },
            )
        if request.url.path == "/api/v3/referencePrice":
            return httpx.Response(
                200,
                json={
                    "symbol": "BTCUSDT",
                    "referencePrice": "100",
                    "timestamp": now_ms,
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    ticker = MarketTicker(
        instrument=pair,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )

    def market_order(client_id: str, quantity: str) -> OrderRequest:
        return OrderRequest(
            instrument=pair,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=Decimal(quantity),
            client_order_id=client_id,
            created_at=clock.now_utc(),
        )

    exact_min = await adapter.get_order_filter_evidence(
        market_order("market-ref-exact-min", "0.1"),
        ticker,
    )
    over_max = await adapter.get_order_filter_evidence(
        market_order("market-ref-over-max", "0.2"),
        ticker,
    )
    assert exact_min.fidelity_state == "complete"
    assert exact_min.symbol_filter_result == "pass"
    assert exact_min.market_notional_reference is not None
    assert exact_min.market_notional_reference.basis == "symbol_reference"
    assert exact_min.market_notional_reference.price == Decimal("100")
    assert over_max.symbol_filter_result == "fail"
    assert "maximum_notional_exceeded" in over_max.reason_codes
    await adapter.close()


@pytest.mark.parametrize(
    ("scenario", "expected_reason"),
    (
        ("stale", "dynamic_reference_unavailable"),
        ("future", "dynamic_reference_unavailable"),
        ("wrong-symbol", "symbol_filter_identity_mismatch"),
    ),
)
@pytest.mark.asyncio
async def test_binance_filter_evidence_marks_stale_future_or_wrong_symbol_unknown(
    scenario: str,
    expected_reason: str,
) -> None:
    clock = FakeClock()
    pair = instrument()
    filters = _complete_public_symbol_filters(
        apply_min_to_market=True,
        avg_price_minutes=5,
    )
    now_ms = int(clock.now_utc().timestamp() * 1000)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            symbol = "ETHUSDT" if scenario == "wrong-symbol" else "BTCUSDT"
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "symbol": symbol,
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": filters,
                    }],
                },
            )
        if request.url.path == "/api/v3/referencePrice":
            return httpx.Response(
                200,
                json={
                    "symbol": "BTCUSDT",
                    "referencePrice": None,
                    "timestamp": now_ms,
                },
            )
        if request.url.path == "/api/v3/avgPrice":
            close_time = (
                now_ms - 30_000 if scenario == "stale"
                else now_ms + 30_000
            )
            return httpx.Response(
                200,
                json={"mins": 5, "price": "100", "closeTime": close_time},
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    ticker = MarketTicker(
        instrument=pair,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    market_order = OrderRequest(
        instrument=pair,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("0.1"),
        client_order_id=f"market-unknown-{scenario}",
        created_at=clock.now_utc(),
    )

    evidence = await adapter.get_order_filter_evidence(market_order, ticker)

    assert evidence.fidelity_state == "unknown"
    assert evidence.symbol_filter_result == "unknown"
    assert any(reason.startswith(expected_reason) for reason in evidence.reason_codes)
    await adapter.close()


@pytest.mark.parametrize(
    "filters",
    (
        [],
        [
            {"filterType": "PRICE_FILTER", "minPrice": "0", "maxPrice": "0", "tickSize": "0.01"},
        ],
        _complete_public_symbol_filters() + [
            {"filterType": "LOT_SIZE", "minQty": "0.001", "maxQty": "100", "stepSize": "0.001"},
        ],
    ),
    ids=("missing-all-filters", "missing-lot-size", "duplicate-lot-size"),
)
@pytest.mark.asyncio
async def test_binance_incomplete_or_duplicate_filter_inventory_is_unknown(filters) -> None:
    clock = FakeClock()
    pair = instrument()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": filters,
                    }],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    snapshot = await adapter.get_symbol_filter_snapshot(pair)
    assert snapshot.completeness_state == "unknown"
    assert snapshot.rules is None or snapshot.rules.instrument == pair
    assert snapshot.completeness_reasons
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_market_notional_min_and_max_market_flags_are_independent() -> None:
    clock = FakeClock()
    pair = instrument()
    filters = _complete_public_symbol_filters(
        minimum_notional="10",
        maximum_notional="15",
        apply_min_to_market=False,
        apply_max_to_market=True,
        avg_price_minutes=5,
    )
    now_ms = int(clock.now_utc().timestamp() * 1000)
    reference_requests = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal reference_requests
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": filters,
                    }],
                },
            )
        if request.url.path == "/api/v3/referencePrice":
            reference_requests += 1
            return httpx.Response(
                200,
                json={
                    "symbol": "BTCUSDT",
                    "referencePrice": "100",
                    "timestamp": now_ms,
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    ticker = MarketTicker(
        instrument=pair,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )

    def market_order(client_id: str, quantity: str) -> OrderRequest:
        return OrderRequest(
            instrument=pair,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=Decimal(quantity),
            client_order_id=client_id,
            created_at=clock.now_utc(),
        )

    below_minimum = await adapter.get_order_filter_evidence(
        market_order("market-min-not-applied", "0.05"),
        ticker,
    )
    above_maximum = await adapter.get_order_filter_evidence(
        market_order("market-max-applied", "0.2"),
        ticker,
    )
    assert below_minimum.symbol_filter_result == "pass"
    assert below_minimum.market_notional_reference is not None
    assert above_maximum.symbol_filter_result == "fail"
    assert "maximum_notional_exceeded" in above_maximum.reason_codes
    assert reference_requests == 2
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_market_notional_with_both_flags_false_does_not_request_reference() -> None:
    clock = FakeClock()
    pair = instrument()
    filters = _complete_public_symbol_filters(
        minimum_notional="10",
        maximum_notional="15",
        apply_min_to_market=False,
        apply_max_to_market=False,
        avg_price_minutes=5,
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": filters,
                    }],
                },
            )
        raise AssertionError(f"Unexpected reference request: {request.url.path}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    ticker = MarketTicker(
        instrument=pair,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    order_value = OrderRequest(
        instrument=pair,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("0.02"),
        client_order_id="market-no-notional-applicability",
        created_at=clock.now_utc(),
    )
    evidence = await adapter.get_order_filter_evidence(order_value, ticker)
    assert evidence.fidelity_state == "complete"
    assert evidence.symbol_filter_result == "pass"
    assert evidence.market_notional_reference is None
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_unsupported_dynamic_reference_window_is_unknown_not_approximated() -> None:
    clock = FakeClock()
    pair = instrument()
    filters = _complete_public_symbol_filters(
        apply_min_to_market=True,
        avg_price_minutes=1,
    )
    now_ms = int(clock.now_utc().timestamp() * 1000)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": filters,
                    }],
                },
            )
        if request.url.path == "/api/v3/referencePrice":
            return httpx.Response(
                200,
                json={
                    "symbol": "BTCUSDT",
                    "referencePrice": None,
                    "timestamp": now_ms,
                },
            )
        raise AssertionError(
            f"Unsupported avgPrice window must not be approximated: {request.url.path}"
        )

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    ticker = MarketTicker(
        instrument=pair,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    order_value = OrderRequest(
        instrument=pair,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("0.1"),
        client_order_id="market-unsupported-reference-window",
        created_at=clock.now_utc(),
    )
    evidence = await adapter.get_order_filter_evidence(order_value, ticker)
    assert evidence.fidelity_state == "unknown"
    assert evidence.symbol_filter_result == "unknown"
    assert any(
        reason.startswith("dynamic_reference_unavailable")
        for reason in evidence.reason_codes
    )
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_min_notional_uses_avg_price_fallback_when_reference_is_null() -> None:
    clock = FakeClock()
    pair = instrument()
    filters = [
        {
            "filterType": "PRICE_FILTER",
            "minPrice": "0",
            "maxPrice": "0",
            "tickSize": "0.01",
        },
        {
            "filterType": "LOT_SIZE",
            "minQty": "0.001",
            "maxQty": "100",
            "stepSize": "0.001",
        },
        {
            "filterType": "MARKET_LOT_SIZE",
            "minQty": "0.01",
            "maxQty": "10",
            "stepSize": "0.01",
        },
        {
            "filterType": "MIN_NOTIONAL",
            "minNotional": "10",
            "applyToMarket": True,
            "avgPriceMins": 5,
        },
    ]
    now_ms = int(clock.now_utc().timestamp() * 1000)
    average_requests = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal average_requests
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": filters,
                    }],
                },
            )
        if request.url.path == "/api/v3/referencePrice":
            return httpx.Response(
                200,
                json={
                    "symbol": "BTCUSDT",
                    "referencePrice": None,
                    "timestamp": now_ms,
                },
            )
        if request.url.path == "/api/v3/avgPrice":
            average_requests += 1
            return httpx.Response(
                200,
                json={
                    "mins": 5,
                    "price": "100",
                    "closeTime": now_ms - 1000,
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    ticker = MarketTicker(
        instrument=pair,
        observed_at=clock.now_utc(),
        last_price=Decimal("99"),
        bid_price=Decimal("98"),
        ask_price=Decimal("101"),
    )

    def market_order(client_id: str, quantity: str) -> OrderRequest:
        return OrderRequest(
            instrument=pair,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=Decimal(quantity),
            client_order_id=client_id,
            created_at=clock.now_utc(),
        )

    exact_minimum = await adapter.get_order_filter_evidence(
        market_order("min-notional-vwap-exact", "0.1"),
        ticker,
    )
    below_minimum = await adapter.get_order_filter_evidence(
        market_order("min-notional-vwap-below", "0.09"),
        ticker,
    )
    assert exact_minimum.fidelity_state == "complete"
    assert exact_minimum.symbol_filter_result == "pass"
    assert exact_minimum.market_notional_reference is not None
    assert exact_minimum.market_notional_reference.basis == "vwap"
    assert exact_minimum.market_notional_reference.avg_price_minutes == 5
    assert exact_minimum.market_notional_reference.price == Decimal("100")
    assert below_minimum.symbol_filter_result == "fail"
    assert "minimum_notional_not_met" in below_minimum.reason_codes
    assert average_requests == 2
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_limit_percent_price_band_uses_side_specific_reference() -> None:
    clock = FakeClock()
    pair = instrument()
    filters = [
        {
            "filterType": "PRICE_FILTER",
            "minPrice": "0",
            "maxPrice": "0",
            "tickSize": "0.01",
        },
        {
            "filterType": "LOT_SIZE",
            "minQty": "0.001",
            "maxQty": "100",
            "stepSize": "0.001",
        },
        {
            "filterType": "PERCENT_PRICE_BY_SIDE",
            "bidMultiplierUp": "1.2",
            "bidMultiplierDown": "0.8",
            "askMultiplierUp": "1.1",
            "askMultiplierDown": "0.9",
            "avgPriceMins": 5,
        },
    ]
    now_ms = int(clock.now_utc().timestamp() * 1000)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": filters,
                    }],
                },
            )
        if request.url.path == "/api/v3/referencePrice":
            return httpx.Response(
                200,
                json={
                    "symbol": "BTCUSDT",
                    "referencePrice": "100",
                    "timestamp": now_ms,
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    ticker = MarketTicker(
        instrument=pair,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )

    def limit_order(client_id: str, side: OrderSide, price: str) -> OrderRequest:
        return OrderRequest(
            instrument=pair,
            side=side,
            order_type=OrderType.LIMIT,
            quantity=Decimal("0.1"),
            client_order_id=client_id,
            created_at=clock.now_utc(),
            limit_price=Decimal(price),
        )

    buy_at_upper = await adapter.get_order_filter_evidence(
        limit_order("percent-by-side-buy-upper", OrderSide.BUY, "120"),
        ticker,
    )
    buy_above_upper = await adapter.get_order_filter_evidence(
        limit_order("percent-by-side-buy-above", OrderSide.BUY, "120.01"),
        ticker,
    )
    sell_at_upper = await adapter.get_order_filter_evidence(
        limit_order("percent-by-side-sell-upper", OrderSide.SELL, "110"),
        ticker,
    )
    sell_above_upper = await adapter.get_order_filter_evidence(
        limit_order("percent-by-side-sell-above", OrderSide.SELL, "110.01"),
        ticker,
    )
    assert buy_at_upper.symbol_filter_result == "pass"
    assert buy_above_upper.symbol_filter_result == "fail"
    assert "percent_price_by_side_above_upper_bound" in buy_above_upper.reason_codes
    assert sell_at_upper.symbol_filter_result == "pass"
    assert sell_above_upper.symbol_filter_result == "fail"
    assert "percent_price_by_side_above_upper_bound" in sell_above_upper.reason_codes
    await adapter.close()


@pytest.mark.asyncio
async def test_conflicting_min_notional_and_notional_filter_definitions_are_unknown() -> None:
    clock = FakeClock()
    pair = instrument()
    filters = _complete_public_symbol_filters()
    filters.append({
        "filterType": "MIN_NOTIONAL",
        "minNotional": "10",
        "applyToMarket": True,
        "avgPriceMins": 5,
    })

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(
                200,
                json={
                    "symbols": [{
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "isSpotTradingAllowed": True,
                        "filters": filters,
                    }],
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(httpx.MockTransport(handler), clock, pair)
    snapshot = await adapter.get_symbol_filter_snapshot(pair)
    assert snapshot.completeness_state == "unknown"
    assert "conflicting_notional_filter_definitions" in snapshot.completeness_reasons
    await adapter.close()


@pytest.mark.asyncio
async def test_binance_order_preflight_rejects_quote_stale_after_read_retry_delay(
    tmp_path,
    monkeypatch,
) -> None:
    clock = FakeClock()
    pair = instrument()
    post_calls = 0
    read_calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal post_calls
        read_calls.append((request.method, request.url.path))
        if request.url.path == "/api/v3/time":
            return httpx.Response(
                200,
                json={"serverTime": int(clock.now_utc().timestamp() * 1000)},
            )
        if request.url.path == "/api/v3/order" and request.method == "POST":
            post_calls += 1
            return httpx.Response(
                200,
                json={
                    "orderId": 99,
                    "clientOrderId": "preflight-stale-after-retry",
                    "status": "NEW",
                    "executedQty": "0",
                    "cummulativeQuoteQty": "0",
                    "updateTime": int(clock.now_utc().timestamp() * 1000),
                },
            )
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=str(tmp_path / "preflight-stale-after-retry.sqlite3"),
    )
    adapter._reconciled = True
    ticker = MarketTicker(
        instrument=pair,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("100"),
    )

    async def account_eligible(_order) -> None:
        return None

    async def ticker_for(_instrument) -> MarketTicker:
        return ticker

    async def no_open_orders(*_args, **_kwargs):
        return ()

    async def no_algo_orders():
        return ()

    async def balances():
        return (
            ExchangeBalance("BTC", Decimal("0")),
            ExchangeBalance("USDT", Decimal("1000")),
        )

    async def account_filters(_instrument):
        return (), None, ()

    async def symbol_rules(_instrument, *, account_symbol_filters=()):
        return SymbolRules(
            instrument=pair,
            price_tick=None,
            quantity_step=None,
            minimum_quantity=None,
            maximum_quantity=None,
            minimum_notional=None,
        )

    async def fee_schedule(_instrument):
        # Simulate the elapsed time after a bounded transient read retry.
        clock.current += timedelta(seconds=6)
        return FeeSchedule(
            instrument=pair,
            maker_fraction=Decimal("0.001"),
            taker_fraction=Decimal("0.001"),
            observed_at=clock.now_utc(),
            source="synthetic",
        )

    monkeypatch.setattr(adapter, "_validate_account_order_eligibility", account_eligible)
    monkeypatch.setattr(adapter, "get_ticker", ticker_for)
    monkeypatch.setattr(adapter, "list_open_orders", no_open_orders)
    monkeypatch.setattr(adapter, "_get_open_spot_algo_orders", no_algo_orders)
    monkeypatch.setattr(adapter, "get_balances", balances)
    monkeypatch.setattr(adapter, "_get_account_filters", account_filters)
    monkeypatch.setattr(adapter, "get_symbol_rules", symbol_rules)
    monkeypatch.setattr(adapter, "get_fee_schedule", fee_schedule)

    market_buy = OrderRequest(
        instrument=pair,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("0.1"),
        client_order_id="preflight-stale-after-retry",
        created_at=clock.now_utc(),
        maximum_entry_unit_cost=Decimal("105"),
    )

    try:
        with pytest.raises(ExchangeAdapterError) as stale:
            await adapter.submit_order(market_buy)
        assert stale.value.code is ExchangeErrorCode.UNAVAILABLE
        assert post_calls == 0
        assert not any(method == "POST" for method, _path in read_calls)
        assert adapter._journal_get(market_buy.client_order_id) is None
    finally:
        await adapter.close()

