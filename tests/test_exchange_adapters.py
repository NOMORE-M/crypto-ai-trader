"""Tests for the portable exchange contract and local adapters."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from crypto_trader.ai_prediction_decision import RiskLimits
from crypto_trader.exchanges.base import (
    AssetLimit,
    ExchangeAdapter,
    ExchangeAdapterError,
    ExchangeBalance,
    ExchangeErrorCode,
    ExchangePosition,
    FeeSchedule,
    RateLimit,
    SpotProtectionAdapter,
    SpotProtectiveOcoRequest,
    SpotProtectiveOrderLeg,
    SpotProtectiveOrderListStatus,
    SymbolRules,
)
from crypto_trader.exchanges.mock import MockExchangeAdapter
from crypto_trader.exchanges.paper import PaperExchangeAdapter
from crypto_trader.foundation import (
    Instrument,
    MarketTicker,
    OrderRequest,
    OrderSide,
    OrderStatus,
    OrderType,
)
from crypto_trader.market_intelligence import (
    Candle,
    ExchangeCapabilities,
    OrderBookLevel,
    OrderBookSnapshot,
)
from crypto_trader.trading_execution import PaperExecutionConfig, TradingExecutionModule

_ZERO = Decimal("0")


class FakeClock:
    def __init__(self) -> None:
        self.current = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)

    def now_utc(self) -> datetime:
        return self.current


class FakeMarketData:
    exchange_id = "mock"

    def __init__(self, instrument: Instrument, clock: FakeClock) -> None:
        self.instrument = instrument
        self.clock = clock
        self.ticker = MarketTicker(
            instrument=instrument,
            observed_at=clock.now_utc(),
            last_price=Decimal("100"),
            bid_price=Decimal("99"),
            ask_price=Decimal("101"),
        )
        self._closed = False

    @property
    def capabilities(self) -> ExchangeCapabilities:
        return ExchangeCapabilities(
            exchange_id=self.exchange_id,
            market_types=("crypto",),
            product_types=("spot",),
            public_tickers=True,
            historical_ohlcv=True,
            order_book=True,
            websocket_tickers=False,
            authenticated_data=False,
        )

    async def list_instruments(self, market_type: str | None = None) -> Sequence[Instrument]:
        if market_type is not None and market_type != self.instrument.market_type:
            return ()
        return (self.instrument,)

    async def get_ticker(self, instrument: Instrument) -> MarketTicker:
        assert instrument == self.instrument
        return self.ticker

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        return ()

    async def has_aggregate_trades(
        self,
        instrument: Instrument,
        start_time: datetime,
        end_time: datetime,
    ) -> bool:
        return False

    async def get_order_book(
        self,
        instrument: Instrument,
        limit: int = 20,
    ) -> OrderBookSnapshot:
        return OrderBookSnapshot(
            instrument=instrument,
            observed_at=self.clock.now_utc(),
            bids=(OrderBookLevel(price=Decimal("99"), quantity=Decimal("2")),),
            asks=(OrderBookLevel(price=Decimal("101"), quantity=Decimal("3")),),
        )

    async def close(self) -> None:
        self._closed = True


def make_instrument() -> Instrument:
    return Instrument(
        exchange_id="mock",
        symbol="BTCUSDT",
        base_asset="BTC",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
        min_quantity=Decimal("0.01"),
        min_notional=Decimal("10"),
        price_increment=Decimal("0.01"),
        quantity_increment=Decimal("0.01"),
    )


def make_order(
    instrument: Instrument,
    clock: FakeClock,
    client_order_id: str,
    *,
    quantity: str = "2",
    side: OrderSide = OrderSide.BUY,
    order_type: OrderType = OrderType.MARKET,
    limit_price: str | None = None,
) -> OrderRequest:
    return OrderRequest(
        instrument=instrument,
        side=side,
        order_type=order_type,
        quantity=Decimal(quantity),
        client_order_id=client_order_id,
        created_at=clock.now_utc(),
        limit_price=Decimal(limit_price) if limit_price is not None else None,
    )


def make_rules(instrument: Instrument) -> SymbolRules:
    return SymbolRules(
        instrument=instrument,
        price_tick=Decimal("0.01"),
        quantity_step=Decimal("0.01"),
        minimum_quantity=Decimal("0.01"),
        maximum_quantity=Decimal("100"),
        minimum_notional=Decimal("10"),
        maximum_notional=Decimal("100000"),
        market_quantity_step=Decimal("0.01"),
    )


def make_mock() -> tuple[MockExchangeAdapter, Instrument, FakeClock]:
    clock = FakeClock()
    instrument = make_instrument()
    market = FakeMarketData(instrument, clock)
    adapter = MockExchangeAdapter(
        market,
        clock,
        balances=(ExchangeBalance("USDT", Decimal("10000")),),
        symbol_rules=(make_rules(instrument),),
        fee_schedules=(
            FeeSchedule(
                instrument=instrument,
                maker_fraction=Decimal("0.001"),
                taker_fraction=Decimal("0.001"),
                observed_at=clock.now_utc(),
                source="test",
            ),
        ),
        rate_limits=(RateLimit("orders", "MINUTE", 1, 100, 2),),
        server_clock_offset=timedelta(milliseconds=250),
    )
    return adapter, instrument, clock


def make_paper_adapter(
    instrument: Instrument,
    clock: FakeClock,
    database_path: str,
    *,
    maximum_fill_quantity_per_tick: Decimal | None = None,
) -> tuple[PaperExchangeAdapter, TradingExecutionModule]:
    market = FakeMarketData(instrument, clock)
    limits = RiskLimits(
        maximum_order_notional=Decimal("5000"),
        maximum_instrument_exposure_fraction=Decimal("0.9"),
        maximum_portfolio_exposure_fraction=Decimal("0.9"),
        maximum_daily_loss_fraction=Decimal("0.5"),
        maximum_drawdown_fraction=Decimal("0.75"),
        maximum_open_positions=10,
        maximum_market_price_age_seconds=10,
    )
    execution = TradingExecutionModule(
        market_data_source=market,
        risk_limits=limits,
        config=PaperExecutionConfig(
            database_path=database_path,
            quote_asset="USDT",
            fee_rate=Decimal("0.001"),
            maximum_fill_quantity_per_tick=maximum_fill_quantity_per_tick,
        ),
        clock=clock,
    )
    return PaperExchangeAdapter(market, execution, clock), execution


def require_exchange_contract(adapter: ExchangeAdapter) -> ExchangeAdapter:
    """Static structural check: both adapters satisfy the complete protocol."""
    return adapter


@pytest.mark.asyncio
async def test_mock_adapter_satisfies_contract_and_exposes_metadata() -> None:
    adapter, instrument, clock = make_mock()
    exchange: ExchangeAdapter = require_exchange_contract(adapter)

    assert exchange.exchange_id == "mock"
    assert exchange.capabilities.product_types == ("spot",)
    assert (await exchange.get_balances())[0].total == Decimal("10000")
    assert await exchange.get_symbol_rules(instrument) == make_rules(instrument)
    assert (await exchange.get_fee_schedule(instrument)).taker_fraction == Decimal("0.001")
    assert (await exchange.get_rate_limits())[0].used == 2
    assert await exchange.synchronize_clock() == timedelta(milliseconds=250)
    snapshot = await exchange.get_account_snapshot()
    assert snapshot.observed_at == clock.now_utc()
    assert snapshot.balances[0].asset == "USDT"
    assert (await exchange.reconcile()).consistent
    await exchange.close()


@pytest.mark.asyncio
async def test_mock_adapter_idempotency_partial_fill_and_cancel() -> None:
    adapter, instrument, _clock = make_mock()
    order = make_order(instrument, _clock, "stable-order-id")

    first = await adapter.submit_order(order)
    retried = await adapter.submit_order(order)
    assert first.exchange_order_id == retried.exchange_order_id
    assert first.status is OrderStatus.OPEN

    with pytest.raises(ExchangeAdapterError) as duplicate:
        await adapter.submit_order(
            make_order(instrument, _clock, "stable-order-id", quantity="3")
        )
    assert duplicate.value.code is ExchangeErrorCode.DUPLICATE_ORDER_ID

    partial = await adapter.apply_fill(
        "stable-order-id",
        Decimal("0.5"),
        Decimal("101"),
        fee_amount=Decimal("0.05"),
        fee_currency="USDT",
    )
    assert partial.status is OrderStatus.PARTIALLY_FILLED
    assert partial.filled_quantity == Decimal("0.5")
    assert partial.average_fill_price == Decimal("101")
    balances = {item.asset: item for item in await adapter.get_balances()}
    assert balances["BTC"].free == Decimal("0.5")
    assert balances["USDT"].free == Decimal("9949.45")
    positions = await adapter.get_positions()
    assert len(positions) == 1
    assert positions[0].quantity == Decimal("0.5")

    cancelled = await adapter.cancel_order("stable-order-id")
    assert cancelled.status is OrderStatus.CANCELLED
    assert cancelled.filled_quantity == Decimal("0.5")
    assert await adapter.list_open_orders() == ()
    await adapter.close()


@pytest.mark.asyncio
async def test_mock_adapter_validates_filters_and_kill_switch() -> None:
    adapter, instrument, clock = make_mock()
    bad_order = make_order(
        instrument,
        clock,
        "bad-filter",
        quantity="0.015",
        order_type=OrderType.LIMIT,
        limit_price="100.005",
    )
    rejected = await adapter.submit_order(bad_order)
    assert rejected.status is OrderStatus.REJECTED

    pending = await adapter.submit_order(
        make_order(
            instrument,
            clock,
            "pending-for-halt",
            order_type=OrderType.LIMIT,
            limit_price="90",
        )
    )
    assert pending.status is OrderStatus.OPEN
    cancelled = await adapter.halt()
    assert len(cancelled) == 1
    assert cancelled[0].client_order_id == "pending-for-halt"
    assert cancelled[0].status is OrderStatus.CANCELLED

    with pytest.raises(ExchangeAdapterError) as halted:
        await adapter.submit_order(make_order(instrument, clock, "after-halt"))
    assert halted.value.code is ExchangeErrorCode.EXCHANGE_HALTED
    await adapter.close()


@pytest.mark.asyncio
async def test_paper_adapter_restores_partial_order_after_process_restart(tmp_path) -> None:
    clock = FakeClock()
    instrument = make_instrument()
    database = str(tmp_path / "paper-restart.sqlite3")
    request = make_order(instrument, clock, "restart-mid-order", quantity="2")
    adapter, execution = make_paper_adapter(
        instrument,
        clock,
        database,
        maximum_fill_quantity_per_tick=Decimal("1"),
    )

    first = await adapter.submit_order(request)
    assert first.status is OrderStatus.PARTIALLY_FILLED
    assert first.filled_quantity == Decimal("1")
    initial_details = await execution.get_order_details(request.client_order_id)
    assert initial_details is not None
    assert len(initial_details.fills) == 1
    await adapter.close()
    await execution.close()

    restarted, restarted_execution = make_paper_adapter(
        instrument,
        clock,
        database,
        maximum_fill_quantity_per_tick=Decimal("1"),
    )
    restored = await restarted.get_order(request.client_order_id)
    assert restored is not None
    assert restored.status is OrderStatus.PARTIALLY_FILLED
    assert restored.filled_quantity == Decimal("1")
    open_orders = await restarted.list_open_orders()
    assert [item.client_order_id for item in open_orders] == [request.client_order_id]

    # Replaying the submit request returns the stored partial state. Matching
    # the remaining quantity afterwards creates only the second fill.
    retry = await restarted.submit_order(request)
    assert retry == restored
    still_one_fill = await restarted_execution.get_order_details(request.client_order_id)
    assert still_one_fill is not None
    assert len(still_one_fill.fills) == 1

    progressed = await restarted_execution.process_open_orders()
    assert len(progressed) == 1
    assert progressed[0].status is OrderStatus.FILLED
    assert progressed[0].filled_quantity == Decimal("2")
    final_details = await restarted_execution.get_order_details(request.client_order_id)
    assert final_details is not None
    assert len(final_details.fills) == 2
    position = await restarted_execution.get_position(instrument)
    assert position.quantity == Decimal("2")
    await restarted.close()
    await restarted_execution.close()


@pytest.mark.asyncio
async def test_paper_adapter_duplicate_submit_does_not_duplicate_fill() -> None:
    clock = FakeClock()
    instrument = make_instrument()
    adapter, execution = make_paper_adapter(instrument, clock, ":memory:")
    request = make_order(instrument, clock, "duplicate-paper-submit", quantity="2")

    first = await adapter.submit_order(request)
    cash_after_first = (await execution.get_portfolio_snapshot()).available_cash
    retry = await adapter.submit_order(request)
    cash_after_retry = (await execution.get_portfolio_snapshot()).available_cash
    details = await execution.get_order_details(request.client_order_id)
    position = await execution.get_position(instrument)

    assert first.status is OrderStatus.FILLED
    assert retry == first
    assert details is not None
    assert len(details.fills) == 1
    assert details.result.filled_quantity == Decimal("2")
    assert position.quantity == Decimal("2")
    assert cash_after_retry == cash_after_first
    await adapter.close()
    await execution.close()


@pytest.mark.asyncio
async def test_paper_adapter_maps_account_and_preserves_paper_halt() -> None:
    clock = FakeClock()
    instrument = make_instrument()
    market = FakeMarketData(instrument, clock)
    limits = RiskLimits(
        maximum_order_notional=Decimal("5000"),
        maximum_instrument_exposure_fraction=Decimal("0.9"),
        maximum_portfolio_exposure_fraction=Decimal("0.9"),
        maximum_daily_loss_fraction=Decimal("0.5"),
        maximum_drawdown_fraction=Decimal("0.75"),
        maximum_open_positions=10,
        maximum_market_price_age_seconds=10,
    )
    execution = TradingExecutionModule(
        market_data_source=market,
        risk_limits=limits,
        config=PaperExecutionConfig(
            database_path=":memory:",
            quote_asset="USDT",
            fee_rate=Decimal("0.001"),
        ),
        clock=clock,
    )
    adapter = PaperExchangeAdapter(market, execution, clock)
    exchange: ExchangeAdapter = require_exchange_contract(adapter)

    filled = await exchange.submit_order(make_order(instrument, clock, "paper-fill", quantity="1"))
    assert filled.status is OrderStatus.FILLED

    snapshot = await exchange.get_account_snapshot()
    balances = {item.asset: item for item in snapshot.balances}
    assert balances["BTC"].free == Decimal("1")
    assert balances["USDT"].free > _ZERO
    assert snapshot.positions[0].quantity == Decimal("1")
    assert snapshot.positions[0].average_entry_price is not None
    assert await exchange.reconcile()

    resting = await exchange.submit_order(
        make_order(
            instrument,
            clock,
            "paper-resting",
            order_type=OrderType.LIMIT,
            limit_price="90",
        )
    )
    assert resting.status is OrderStatus.OPEN
    halted = await adapter.halt()
    assert len(halted) == 1
    assert halted[0].status is OrderStatus.CANCELLED
    await adapter.close()
    await execution.close()


def make_protection_mock(
    *,
    position_quantity: str = "2",
    free_base: str = "2",
) -> tuple[MockExchangeAdapter, Instrument, FakeClock]:
    clock = FakeClock()
    instrument = make_instrument()
    market = FakeMarketData(instrument, clock)
    positions = (
        ExchangePosition(
            instrument,
            Decimal(position_quantity),
            clock.now_utc(),
            average_entry_price=Decimal("90"),
            mark_price=Decimal("100"),
        ),
    ) if Decimal(position_quantity) > _ZERO else ()
    adapter = MockExchangeAdapter(
        market,
        clock,
        balances=(
            ExchangeBalance("USDT", Decimal("10000")),
            ExchangeBalance("BTC", Decimal(free_base)),
        ),
        positions=positions,
        symbol_rules=(make_rules(instrument),),
    )
    return adapter, instrument, clock


def make_protection_request(
    instrument: Instrument,
    clock: FakeClock,
    list_id: str = "protect-001",
    *,
    quantity: str = "1",
    take_profit: str = "110",
    stop_trigger: str = "95",
    stop_limit: str = "94",
) -> SpotProtectiveOcoRequest:
    return SpotProtectiveOcoRequest(
        instrument=instrument,
        quantity=Decimal(quantity),
        client_order_list_id=list_id,
        take_profit_price=Decimal(take_profit),
        stop_loss_trigger_price=Decimal(stop_trigger),
        stop_loss_limit_price=Decimal(stop_limit),
        created_at=clock.now_utc(),
    )


@pytest.mark.asyncio
async def test_mock_spot_protective_oco_reserves_inventory_and_cancels_sibling_on_fill() -> None:
    adapter, instrument, clock = make_protection_mock()
    protection: SpotProtectionAdapter = adapter
    request = make_protection_request(instrument, clock)

    placed = await protection.place_spot_protective_oco(request)
    assert placed.status is SpotProtectiveOrderListStatus.OPEN
    assert placed.take_profit_order.status is OrderStatus.OPEN
    assert placed.stop_loss_order.status is OrderStatus.OPEN
    balances = {item.asset: item for item in await adapter.get_balances()}
    assert balances["BTC"].free == Decimal("1")
    assert balances["BTC"].locked == Decimal("1")
    assert await adapter.get_order(placed.take_profit_order.client_order_id) == (
        placed.take_profit_order
    )
    assert {
        item.client_order_id for item in await adapter.list_open_orders(instrument)
    } == {
        placed.take_profit_order.client_order_id,
        placed.stop_loss_order.client_order_id,
    }
    assert await adapter.get_spot_protective_oco(request.client_order_list_id) == placed

    completed = await adapter.simulate_spot_protective_fill(
        request.client_order_list_id,
        SpotProtectiveOrderLeg.TAKE_PROFIT,
        Decimal("111"),
        fee_amount=Decimal("0.11"),
    )
    assert completed.status is SpotProtectiveOrderListStatus.FILLED
    assert completed.take_profit_order.status is OrderStatus.FILLED
    assert completed.stop_loss_order.status is OrderStatus.CANCELLED
    assert completed.take_profit_order.filled_quantity == Decimal("1")
    assert completed.take_profit_order.fee_currency == "USDT"
    final_balances = {item.asset: item for item in await adapter.get_balances()}
    assert final_balances["BTC"].free == Decimal("1")
    assert final_balances["BTC"].locked == Decimal("0")
    assert final_balances["USDT"].free == Decimal("10110.89")
    positions = await adapter.get_positions()
    assert len(positions) == 1
    assert positions[0].quantity == Decimal("1")
    assert await adapter.list_open_orders(instrument) == ()
    await adapter.close()


@pytest.mark.asyncio
async def test_mock_stop_limit_gap_does_not_claim_a_fill_or_release_inventory() -> None:
    adapter, instrument, clock = make_protection_mock()
    request = make_protection_request(instrument, clock, "protect-gap")
    _placed = await adapter.place_spot_protective_oco(request)

    assert not await adapter.activate_spot_protective_stop(
        request.client_order_list_id, Decimal("96")
    )
    with pytest.raises(ExchangeAdapterError) as not_triggered:
        await adapter.simulate_spot_protective_fill(
            request.client_order_list_id,
            SpotProtectiveOrderLeg.STOP_LOSS,
            Decimal("95"),
        )
    assert not_triggered.value.code is ExchangeErrorCode.INVALID_ORDER
    assert await adapter.activate_spot_protective_stop(
        request.client_order_list_id, Decimal("94")
    )
    activated = await adapter.get_spot_protective_oco(request.client_order_list_id)
    assert activated is not None
    assert activated.take_profit_order.status is OrderStatus.CANCELLED
    assert activated.stop_loss_order.status is OrderStatus.OPEN

    gapped = await adapter.simulate_spot_protective_fill(
        request.client_order_list_id,
        SpotProtectiveOrderLeg.STOP_LOSS,
        Decimal("93"),
    )
    assert gapped.status is SpotProtectiveOrderListStatus.OPEN
    assert gapped.stop_loss_order.status is OrderStatus.OPEN
    balances = {item.asset: item for item in await adapter.get_balances()}
    assert balances["BTC"].free == Decimal("1")
    assert balances["BTC"].locked == Decimal("1")

    recovered = await adapter.simulate_spot_protective_fill(
        request.client_order_list_id,
        SpotProtectiveOrderLeg.STOP_LOSS,
        Decimal("94.50"),
    )
    assert recovered.status is SpotProtectiveOrderListStatus.FILLED
    assert recovered.stop_loss_order.status is OrderStatus.FILLED
    assert recovered.take_profit_order.status is OrderStatus.CANCELLED
    assert recovered.stop_loss_order.average_fill_price == Decimal("94.50")
    assert await adapter.get_positions() == (
        ExchangePosition(
            instrument,
            Decimal("1"),
            clock.now_utc(),
            average_entry_price=Decimal("90"),
            mark_price=Decimal("94.50"),
        ),
    )
    await adapter.close()


@pytest.mark.asyncio
async def test_mock_protective_oco_duplicate_id_is_idempotent_and_conflicts_fail() -> None:
    adapter, instrument, clock = make_protection_mock()
    request = make_protection_request(instrument, clock)
    first = await adapter.place_spot_protective_oco(request)
    retry = await adapter.place_spot_protective_oco(request)
    assert retry == first

    changed = make_protection_request(
        instrument,
        clock,
        request.client_order_list_id,
        take_profit="112",
    )
    with pytest.raises(ExchangeAdapterError) as duplicate:
        await adapter.place_spot_protective_oco(changed)
    assert duplicate.value.code is ExchangeErrorCode.DUPLICATE_ORDER_ID
    balances = {item.asset: item for item in await adapter.get_balances()}
    assert balances["BTC"].free == Decimal("1")
    assert balances["BTC"].locked == Decimal("1")
    await adapter.close()


@pytest.mark.asyncio
async def test_mock_protective_oco_rejects_bad_prices_and_missing_long_position() -> None:
    adapter, instrument, clock = make_protection_mock()
    invalid_prices = make_protection_request(
        instrument, clock, "protect-invalid", take_profit="99"
    )
    with pytest.raises(ExchangeAdapterError) as invalid:
        await adapter.place_spot_protective_oco(invalid_prices)
    assert invalid.value.code is ExchangeErrorCode.INVALID_ORDER

    no_position, no_position_instrument, no_position_clock = make_protection_mock(
        position_quantity="0"
    )
    request = make_protection_request(
        no_position_instrument, no_position_clock, "protect-no-position"
    )
    with pytest.raises(ExchangeAdapterError) as absent:
        await no_position.place_spot_protective_oco(request)
    assert absent.value.code is ExchangeErrorCode.INVALID_ORDER
    balances = {item.asset: item for item in await no_position.get_balances()}
    assert balances["BTC"].free == Decimal("2")
    assert balances["BTC"].locked == Decimal("0")
    await adapter.close()
    await no_position.close()


@pytest.mark.asyncio
async def test_mock_cancel_of_either_protective_leg_cancels_list_and_releases_inventory() -> None:
    adapter, instrument, clock = make_protection_mock()
    request = make_protection_request(instrument, clock, "protect-cancel")
    placed = await adapter.place_spot_protective_oco(request)

    cancelled_leg = await adapter.cancel_order(placed.stop_loss_order.client_order_id)
    assert cancelled_leg.status is OrderStatus.CANCELLED
    protective = await adapter.get_spot_protective_oco(request.client_order_list_id)
    assert protective is not None
    assert protective.status is SpotProtectiveOrderListStatus.CANCELLED
    assert protective.take_profit_order.status is OrderStatus.CANCELLED
    assert protective.stop_loss_order.status is OrderStatus.CANCELLED
    repeated = await adapter.cancel_spot_protective_oco(request.client_order_list_id)
    assert repeated == protective
    balances = {item.asset: item for item in await adapter.get_balances()}
    assert balances["BTC"].free == Decimal("2")
    assert balances["BTC"].locked == Decimal("0")
    assert await adapter.list_open_orders(instrument) == ()
    await adapter.close()


@pytest.mark.asyncio
async def test_mock_halt_cancels_protective_lists_and_blocks_new_protection() -> None:
    adapter, instrument, clock = make_protection_mock()
    request = make_protection_request(instrument, clock, "protect-halt")
    await adapter.place_spot_protective_oco(request)

    cancelled = await adapter.halt()
    assert len(cancelled) == 2
    assert all(item.status is OrderStatus.CANCELLED for item in cancelled)
    balances = {item.asset: item for item in await adapter.get_balances()}
    assert balances["BTC"].free == Decimal("2")
    assert balances["BTC"].locked == Decimal("0")
    with pytest.raises(ExchangeAdapterError) as halted:
        await adapter.place_spot_protective_oco(
            make_protection_request(instrument, clock, "protect-after-halt")
        )
    assert halted.value.code is ExchangeErrorCode.EXCHANGE_HALTED
    await adapter.close()


@pytest.mark.asyncio
async def test_mock_protective_oco_requires_unreserved_free_base_inventory() -> None:
    adapter, instrument, clock = make_protection_mock(free_base="0.5")
    request = make_protection_request(instrument, clock, "protect-insufficient")
    with pytest.raises(ExchangeAdapterError) as insufficient:
        await adapter.place_spot_protective_oco(request)
    assert insufficient.value.code is ExchangeErrorCode.INSUFFICIENT_BALANCE
    balances = {item.asset: item for item in await adapter.get_balances()}
    assert balances["BTC"].free == Decimal("0.5")
    assert balances["BTC"].locked == Decimal("0")
    assert await adapter.get_spot_protective_oco(request.client_order_list_id) is None
    await adapter.close()


def test_symbol_rules_validate_order_preserves_complete_violation_order() -> None:
    clock = FakeClock()
    instrument = make_instrument()
    rules = SymbolRules(
        instrument=instrument,
        price_tick=Decimal("0.05"),
        quantity_step=Decimal("0.1"),
        minimum_quantity=Decimal("1"),
        maximum_quantity=Decimal("2"),
        minimum_notional=Decimal("200"),
        maximum_notional=Decimal("300"),
        minimum_price=Decimal("90"),
        maximum_price=Decimal("110"),
        percent_price_multiplier_up=Decimal("1.1"),
        percent_price_multiplier_down=Decimal("0.9"),
        percent_price_bid_multiplier_up=Decimal("1.05"),
        percent_price_bid_multiplier_down=Decimal("0.95"),
        percent_price_ask_multiplier_up=Decimal("1.05"),
        percent_price_ask_multiplier_down=Decimal("0.95"),
        maximum_open_orders=1,
        maximum_exchange_open_orders=2,
        maximum_position=Decimal("2"),
        asset_limits=(
            AssetLimit("BTC", Decimal("0.5")),
            AssetLimit("USDT", Decimal("50")),
        ),
    )
    candidate = make_order(
        instrument,
        clock,
        "all-rule-violations",
        quantity="0.6",
        order_type=OrderType.LIMIT,
        limit_price="120.03",
    )

    assert rules.validate_order(
        candidate,
        reference_price=Decimal("100"),
        percent_price_reference=Decimal("100"),
        open_order_count=1,
        base_position_quantity=Decimal("2"),
        exchange_open_order_count=2,
    ) == (
        "minimum_quantity_not_met",
        "price_tick_mismatch",
        "maximum_price_exceeded",
        "minimum_notional_not_met",
        "max_asset_exceeded:BTC",
        "max_asset_exceeded:USDT",
        "percent_price_above_upper_bound",
        "percent_price_by_side_above_upper_bound",
        "maximum_open_orders_exceeded",
        "exchange_maximum_open_orders_exceeded",
        "maximum_position_exceeded",
    )



@pytest.mark.asyncio
async def test_paper_adapter_delegates_market_reads_and_does_not_own_dependencies() -> None:
    clock = FakeClock()
    instrument = make_instrument()
    adapter, execution = make_paper_adapter(instrument, clock, ":memory:")
    market = execution.market_data_source
    start = clock.now_utc() - timedelta(minutes=5)
    end = clock.now_utc()

    assert adapter.exchange_id == market.exchange_id
    assert adapter.capabilities == market.capabilities
    assert await adapter.list_instruments("crypto") == (instrument,)
    assert await adapter.list_instruments("equity") == ()
    assert await adapter.get_ticker(instrument) == market.ticker
    assert await adapter.get_ohlcv(
        instrument,
        "5m",
        start_time=start,
        end_time=end,
        limit=17,
    ) == ()
    assert await adapter.has_aggregate_trades(instrument, start, end) is False

    book = await adapter.get_order_book(instrument, limit=7)
    assert book.instrument == instrument
    assert book.bids[0].price == Decimal("99")
    assert book.asks[0].price == Decimal("101")

    rules = await adapter.get_symbol_rules(instrument)
    assert rules.quantity_step == Decimal("0.01")
    fees = await adapter.get_fee_schedule(instrument)
    assert fees.taker_fraction == Decimal("0.001")
    assert await adapter.get_rate_limits() == ()
    assert await adapter.synchronize_clock() == timedelta(0)

    # Closing this thin adapter must not close either injected dependency.
    await adapter.close()
    assert market._closed is False
    assert execution.store._closed is False
    await execution.close()
    await market.close()


@pytest.mark.asyncio
async def test_paper_adapter_rejects_mismatched_market_data_exchange() -> None:
    clock = FakeClock()
    instrument = make_instrument()
    adapter, execution = make_paper_adapter(instrument, clock, ":memory:")
    mismatched_market = FakeMarketData(instrument, clock)
    mismatched_market.exchange_id = "other"

    with pytest.raises(
        ValueError,
        match="market-data and execution exchanges must match",
    ):
        PaperExchangeAdapter(mismatched_market, execution, clock)

    assert execution.store._closed is False
    await execution.close()
    await mismatched_market.close()
