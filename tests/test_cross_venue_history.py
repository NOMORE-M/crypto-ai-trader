"""Tests for read-only, point-in-time cross-venue Spot history retrieval."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest

from crypto_trader.asset_identity import (
    AssetIdentityRegistry,
    AssetInstrumentAlias,
    CanonicalAsset,
)
from crypto_trader.cross_venue_history import (
    BybitSpotHistoryAdapter,
    CrossVenueHistoryClient,
    VenueHistorySlice,
)
from crypto_trader.foundation import DomainValidationError, Instrument
from crypto_trader.market_intelligence import (
    Candle,
    ExchangeAdapterError,
    ExchangeRateLimitError,
    MarketDataNormalizationError,
)


def ts(value: str) -> datetime:
    return datetime.fromisoformat(value).replace(tzinfo=UTC)


def make_instrument(
    exchange_id: str = "bybit",
    symbol: str = "TON/USDT",
    base_asset: str = "TON",
    quote_asset: str = "USDT",
    product_type: str = "spot",
) -> Instrument:
    return Instrument(
        exchange_id=exchange_id,
        symbol=symbol,
        base_asset=base_asset,
        quote_asset=quote_asset,
        product_type=product_type,
        supports_long=True,
        supports_short=False,
    )


def make_asset() -> CanonicalAsset:
    return CanonicalAsset(
        asset_id="asset:toncoin",
        display_name="Toncoin",
        identity_reference="native:toncoin",
        identity_method="native_asset",
        verified_at=ts("2026-12-14T00:00:00"),
        evidence_url="https://example.org/toncoin",
    )


def make_alias(
    instrument: Instrument,
    valid_from: datetime,
    valid_until: datetime | None = None,
) -> AssetInstrumentAlias:
    return AssetInstrumentAlias(
        canonical_asset_id="asset:toncoin",
        instrument=instrument,
        valid_from=valid_from,
        valid_until=valid_until,
        evidence_url="https://example.org/exchange/announcement",
        identity_method="official_rebrand",
        verified_at=ts("2026-12-14T00:00:00"),
    )


def bybit_response(rows: list[list[str]], code: int = 0) -> dict[str, object]:
    return {
        "retCode": code,
        "retMsg": "OK" if code == 0 else "rate limit",
        "result": {"category": "spot", "symbol": "TONUSDT", "list": rows},
    }


def row(open_time: datetime, close: str = "102") -> list[str]:
    timestamp = str(int(open_time.timestamp() * 1000))
    return [timestamp, "100", "105", "95", close, "12.5", "1250"]


@pytest.mark.asyncio
async def test_bybit_spot_reader_parses_decimal_ohlcv_and_is_read_only() -> None:
    opened = ts("2026-01-01T00:00:00")
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json=bybit_response([row(opened)]))

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="https://api.bybit.com",
    )
    adapter = BybitSpotHistoryAdapter(client, requests_per_second=1000)
    candles = await adapter.get_ohlcv(
        make_instrument(),
        "5m",
        opened,
        opened + timedelta(minutes=5),
    )

    assert len(candles) == 1
    candle = candles[0]
    assert candle.open == Decimal("100")
    assert candle.high == Decimal("105")
    assert candle.low == Decimal("95")
    assert candle.close == Decimal("102")
    assert candle.base_volume == Decimal("12.5")
    assert candle.quote_volume == Decimal("1250")
    assert candle.trade_count is None
    assert candle.taker_buy_base_volume is None
    assert calls[0].url.path == "/v5/market/kline"
    assert calls[0].url.params["category"] == "spot"
    assert calls[0].url.params["symbol"] == "TONUSDT"
    assert calls[0].url.params["interval"] == "5"
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_bybit_history_paginates_backwards_and_returns_stable_order() -> None:
    first = ts("2026-01-01T00:00:00")
    second = first + timedelta(minutes=5)
    end = second + timedelta(minutes=5)
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        cursor = int(request.url.params["end"])
        if cursor >= int(second.timestamp() * 1000):
            return httpx.Response(200, json=bybit_response([row(second)]))
        return httpx.Response(200, json=bybit_response([row(first)]))

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="https://api.bybit.com",
    )
    adapter = BybitSpotHistoryAdapter(
        client,
        requests_per_second=1000,
        page_limit=1,
    )
    candles = await adapter.get_ohlcv(make_instrument(), "5m", first, end)

    assert [item.open_time for item in candles] == [first, second]
    assert len(calls) == 2
    assert int(calls[1].url.params["end"]) < int(calls[0].url.params["end"])
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_bybit_rejects_derivatives_before_making_a_request() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=bybit_response([]))

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="https://api.bybit.com",
    )
    adapter = BybitSpotHistoryAdapter(client, requests_per_second=1000)
    linear = make_instrument(product_type="linear")

    with pytest.raises(ExchangeAdapterError, match="Spot instruments only"):
        await adapter.get_ohlcv(
            linear,
            "5m",
            ts("2026-01-01T00:00:00"),
            ts("2026-01-01T01:00:00"),
        )
    assert calls == 0
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_bybit_rejects_ticker_that_conflicts_with_base_quote() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=bybit_response([]))
        ),
        base_url="https://api.bybit.com",
    )
    adapter = BybitSpotHistoryAdapter(client, requests_per_second=1000)

    with pytest.raises(ExchangeAdapterError, match="does not match"):
        await adapter.get_ohlcv(
            make_instrument(symbol="OTHER/USDT"),
            "5m",
            ts("2026-01-01T00:00:00"),
            ts("2026-01-01T01:00:00"),
        )
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_bybit_nonzero_api_code_fails_closed() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=bybit_response([], code=10006))
        ),
        base_url="https://api.bybit.com",
    )
    adapter = BybitSpotHistoryAdapter(
        client,
        requests_per_second=1000,
        max_retries=0,
    )

    with pytest.raises(ExchangeRateLimitError):
        await adapter.get_ohlcv(
            make_instrument(),
            "5m",
            ts("2026-01-01T00:00:00"),
            ts("2026-01-01T01:00:00"),
        )
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_bybit_malformed_rows_are_rejected() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json=bybit_response([["1767225600000", "1"]]),
            )
        ),
        base_url="https://api.bybit.com",
    )
    adapter = BybitSpotHistoryAdapter(client, requests_per_second=1000)

    with pytest.raises(MarketDataNormalizationError, match="malformed"):
        await adapter.get_ohlcv(
            make_instrument(),
            "5m",
            ts("2026-01-01T00:00:00"),
            ts("2026-01-01T01:00:00"),
        )
    await adapter.close()
    await client.aclose()


class RecordingAdapter:
    exchange_id = "bybit"

    def __init__(self) -> None:
        self.calls: list[tuple[Instrument, datetime, datetime]] = []
        self.closed = False

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime,
        end_time: datetime,
    ) -> tuple[Candle, ...]:
        self.calls.append((instrument, start_time, end_time))
        return ()

    async def close(self) -> None:
        self.closed = True


@pytest.mark.asyncio
async def test_client_splits_alias_history_and_preserves_rebrand_suspension() -> None:
    old_symbol = make_instrument(symbol="TON/USDT", base_asset="TON")
    new_symbol = make_instrument(symbol="GRAM/USDT", base_asset="GRAM")
    linear_symbol = make_instrument(
        symbol="GRAM/USDT",
        base_asset="GRAM",
        product_type="linear",
    )
    kucoin_symbol = make_instrument(
        exchange_id="kucoin",
        symbol="GRAM-USDT",
        base_asset="GRAM",
    )
    start = ts("2026-06-15T00:00:00")
    delisted = ts("2026-06-16T08:00:00")
    relisted = ts("2026-06-22T08:00:00")
    end = ts("2026-06-23T00:00:00")
    registry = AssetIdentityRegistry(
        assets=(make_asset(),),
        aliases=(
            make_alias(old_symbol, ts("2025-01-01T00:00:00"), delisted),
            make_alias(new_symbol, relisted),
            make_alias(linear_symbol, relisted),
            make_alias(kucoin_symbol, ts("2026-01-01T00:00:00")),
        ),
    )
    adapter = RecordingAdapter()
    client = CrossVenueHistoryClient(registry, (adapter,))

    slices = await client.fetch_asset_history(
        "asset:toncoin",
        start,
        end,
        timeframe="5m",
    )

    assert len(slices) == 2
    assert all(not item.candles for item in slices)
    assert len(adapter.calls) == 2
    assert adapter.calls[0] == (old_symbol, start, delisted)
    assert adapter.calls[1] == (new_symbol, relisted, end)
    assert adapter.calls[0][2] < adapter.calls[1][1]
    await client.close()
    assert adapter.closed is True


@pytest.mark.asyncio
async def test_client_rejects_unknown_asset_and_invalid_quote_scope() -> None:
    adapter = RecordingAdapter()
    registry = AssetIdentityRegistry(assets=(make_asset(),), aliases=())
    client = CrossVenueHistoryClient(registry, (adapter,))

    with pytest.raises(DomainValidationError, match="Unknown canonical asset"):
        await client.fetch_asset_history(
            "asset:missing",
            ts("2026-01-01T00:00:00"),
            ts("2026-01-02T00:00:00"),
        )
    with pytest.raises(DomainValidationError, match="quote asset"):
        CrossVenueHistoryClient(registry, (adapter,), quote_assets=())
    await client.close()


def test_venue_history_slice_rejects_candles_outside_identity_interval() -> None:
    instrument = make_instrument()
    valid_from = ts("2026-01-01T00:00:00")
    valid_until = ts("2026-01-02T00:00:00")
    alias = make_alias(instrument, valid_from, valid_until)
    open_time = ts("2026-01-02T00:00:00")
    candle = Candle(
        instrument=instrument,
        timeframe="5m",
        open_time=open_time,
        close_time=open_time + timedelta(minutes=5) - timedelta(milliseconds=1),
        open=Decimal("100"),
        high=Decimal("101"),
        low=Decimal("99"),
        close=Decimal("100"),
        base_volume=Decimal("1"),
    )

    with pytest.raises(DomainValidationError, match="verified identity interval"):
        VenueHistorySlice(
            canonical_asset_id="asset:toncoin",
            alias=alias,
            requested_start=valid_from,
            requested_end=ts("2026-01-03T00:00:00"),
            retrieved_at=ts("2026-01-04T00:00:00"),
            candles=(candle,),
        )



@pytest.mark.asyncio
async def test_bybit_empty_history_is_not_filled_with_synthetic_candles() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=bybit_response([]))
        ),
        base_url="https://api.bybit.com",
    )
    adapter = BybitSpotHistoryAdapter(client, requests_per_second=1000)

    candles = await adapter.get_ohlcv(
        make_instrument(),
        "5m",
        ts("2026-01-01T00:00:00"),
        ts("2026-01-01T01:00:00"),
    )

    assert candles == ()
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_bybit_rejects_invalid_json() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, content=b"not-json")
        ),
        base_url="https://api.bybit.com",
    )
    adapter = BybitSpotHistoryAdapter(client, requests_per_second=1000)

    with pytest.raises(MarketDataNormalizationError, match="invalid JSON"):
        await adapter.get_ohlcv(
            make_instrument(),
            "5m",
            ts("2026-01-01T00:00:00"),
            ts("2026-01-01T01:00:00"),
        )
    await adapter.close()
    await client.aclose()


def test_venue_history_slice_rejects_candle_closing_after_as_of_time() -> None:
    instrument = make_instrument()
    valid_from = ts("2026-01-01T00:00:00")
    alias = make_alias(instrument, valid_from)
    open_time = ts("2026-01-01T00:00:00")
    candle = Candle(
        instrument=instrument,
        timeframe="5m",
        open_time=open_time,
        close_time=open_time + timedelta(minutes=5) - timedelta(milliseconds=1),
        open=Decimal("100"),
        high=Decimal("101"),
        low=Decimal("99"),
        close=Decimal("100"),
        base_volume=Decimal("1"),
    )

    with pytest.raises(DomainValidationError, match="as-of boundary"):
        VenueHistorySlice(
            canonical_asset_id="asset:toncoin",
            alias=alias,
            requested_start=valid_from,
            requested_end=ts("2026-01-01T00:04:00"),
            retrieved_at=ts("2026-01-02T00:00:00"),
            candles=(candle,),
        )



def test_venue_history_slice_rejects_duplicate_or_unsorted_candles() -> None:
    instrument = make_instrument()
    opened = ts("2026-01-01T00:00:00")
    alias = make_alias(instrument, opened)
    candle = Candle(
        instrument=instrument,
        timeframe="5m",
        open_time=opened,
        close_time=opened + timedelta(minutes=5) - timedelta(milliseconds=1),
        open=Decimal("100"),
        high=Decimal("101"),
        low=Decimal("99"),
        close=Decimal("100"),
        base_volume=Decimal("1"),
    )

    with pytest.raises(DomainValidationError, match="unique and chronological"):
        VenueHistorySlice(
            canonical_asset_id="asset:toncoin",
            alias=alias,
            requested_start=opened,
            requested_end=ts("2026-01-01T01:00:00"),
            retrieved_at=ts("2026-01-02T00:00:00"),
            candles=(candle, candle),
        )



@pytest.mark.asyncio
async def test_bybit_rejects_response_for_different_symbol() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "retCode": 0,
                    "retMsg": "OK",
                    "result": {
                        "category": "spot",
                        "symbol": "OTHERUSDT",
                        "list": [],
                    },
                },
            )
        ),
        base_url="https://api.bybit.com",
    )
    adapter = BybitSpotHistoryAdapter(client, requests_per_second=1000)

    with pytest.raises(MarketDataNormalizationError, match="identity does not match"):
        await adapter.get_ohlcv(
            make_instrument(),
            "5m",
            ts("2026-01-01T00:00:00"),
            ts("2026-01-01T01:00:00"),
        )
    await adapter.close()
    await client.aclose()


@pytest.mark.asyncio
async def test_bybit_rejects_off_interval_candle_timestamps() -> None:
    opened = ts("2026-01-01T00:01:00")
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=bybit_response([row(opened)]))
        ),
        base_url="https://api.bybit.com",
    )
    adapter = BybitSpotHistoryAdapter(client, requests_per_second=1000)

    with pytest.raises(MarketDataNormalizationError, match="off-interval"):
        await adapter.get_ohlcv(
            make_instrument(),
            "5m",
            ts("2026-01-01T00:00:00"),
            ts("2026-01-01T01:00:00"),
        )
    await adapter.close()
    await client.aclose()



@pytest.mark.asyncio
async def test_bybit_omits_partial_candle_at_requested_end_boundary() -> None:
    opened = ts("2026-01-01T00:00:00")
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=bybit_response([row(opened)]))
        ),
        base_url="https://api.bybit.com",
    )
    adapter = BybitSpotHistoryAdapter(client, requests_per_second=1000)

    candles = await adapter.get_ohlcv(
        make_instrument(),
        "5m",
        opened,
        opened + timedelta(minutes=4),
    )

    assert candles == ()
    await adapter.close()
    await client.aclose()
