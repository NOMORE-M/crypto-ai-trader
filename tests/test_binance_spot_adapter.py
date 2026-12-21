"""Mock-HTTP contract tests for the Binance Spot adapter.

All requests use httpx.MockTransport. No DNS/network calls, real credentials,
account, testnet or exchange orders are used.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime
from decimal import Decimal
from urllib.parse import urlencode

import httpx
import pytest

from crypto_trader.exchanges.base import (
    ExchangeAdapter,
    ExchangeAdapterError,
    ExchangeErrorCode,
)
from crypto_trader.exchanges.binance import BinanceSpotAdapter
from crypto_trader.foundation import (
    Instrument,
    MarketTicker,
    OrderRequest,
    OrderSide,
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
        tracked_instruments=(instrument_value,),
        allow_trading=allow_trading,
        max_read_retries=0,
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
async def test_binance_order_requires_explicit_spot_permission() -> None:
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
    )
    with pytest.raises(ExchangeAdapterError) as denied:
        await adapter.submit_order(order(clock, pair))
    assert denied.value.code is ExchangeErrorCode.PERMISSION
    assert "/api/v3/order" not in requests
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
    assert rules.validate_order(
        market_order,
        reference_price=Decimal("100"),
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


@pytest.mark.asyncio
async def test_ambiguous_order_timeout_is_journalled_and_never_resent(tmp_path) -> None:
    clock = FakeClock()
    pair = instrument()
    post_calls = 0
    query_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal post_calls, query_calls
        path = request.url.path
        if path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": int(clock.now_utc().timestamp() * 1000)})
        if path == "/api/v3/account":
            return httpx.Response(
                200,
                json={
                    "canTrade": True,
                    "permissions": ["SPOT"],
                    "balances": [{"asset": "USDT", "free": "1000", "locked": "0"}],
                },
            )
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
            raise httpx.ReadTimeout("simulated timeout", request=request)
        if path == "/api/v3/order" and request.method == "GET":
            query_calls += 1
            return httpx.Response(400, json={"code": -2013, "msg": "Order does not exist."})
        raise AssertionError(f"Unexpected mocked route: {request.method} {request.url}")

    journal = str(tmp_path / "binance-journal.sqlite3")
    adapter = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=journal,
    )
    with pytest.raises(ExchangeAdapterError) as first:
        await adapter.submit_order(order(clock, pair))
    assert first.value.code is ExchangeErrorCode.TIMEOUT_UNKNOWN
    assert first.value.outcome_unknown
    assert post_calls == 1
    await adapter.close()

    # The same journal is reopened after a process-style restart. An absent
    # query result does not trigger a second POST because matching-engine state
    # can still be ambiguous.
    restarted = make_adapter(
        httpx.MockTransport(handler),
        clock,
        pair,
        allow_trading=True,
        journal_path=journal,
    )
    with pytest.raises(ExchangeAdapterError) as second:
        await restarted.submit_order(order(clock, pair))
    assert second.value.outcome_unknown
    assert post_calls == 1
    assert query_calls == 1
    await restarted.close()
