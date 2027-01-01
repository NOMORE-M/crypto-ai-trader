"""Tests for the paper-only TRADING & EXECUTION module."""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from crypto_trader.ai_prediction_decision import RiskLimits
from crypto_trader.exchanges.base import HARD_MAXIMUM_ORDER_QUANTITY
from crypto_trader.foundation import (
    DomainValidationError,
    Instrument,
    MarketTicker,
    OrderRequest,
    OrderSide,
    OrderStatus,
    OrderType,
    TradeDirection,
)
from crypto_trader.trading_execution import (
    DuplicateClientOrderIdError,
    PaperExecutionConfig,
    PaperFill,
    PaperOrderNotFoundError,
    PaperPortfolioError,
    PaperVenueFilterEvidenceProvider,
    SQLitePaperTradingStore,
    TradingExecutionError,
    TradingExecutionModule,
    build_paper_order_execution_diagnostics,
)


class FakeClock:
    def __init__(self) -> None:
        self.current = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)

    def now_utc(self) -> datetime:
        return self.current

    def advance(self, delta: timedelta) -> None:
        self.current += delta


class FakeVenueFilterEvidenceProvider:
    """Synthetic provider returning immutable, time-stamped symbol-filter evidence."""

    def __init__(
        self,
        clock: FakeClock,
        instrument: Instrument,
        *,
        fidelity_state: str = "complete",
        symbol_filter_result: str = "pass",
        reason_codes: tuple[str, ...] = (),
    ) -> None:
        self.clock = clock
        self.instrument = instrument
        self.fidelity_state = fidelity_state
        self.symbol_filter_result = symbol_filter_result
        self.reason_codes = reason_codes
        self.calls = 0

    async def get_order_filter_evidence(
        self,
        order: OrderRequest,
        ticker: MarketTicker,
    ) -> object:
        self.calls += 1
        now = self.clock.now_utc()
        raw_filters = '[{"filterType":"PRICE_FILTER"},{"filterType":"LOT_SIZE"}]'
        raw_hash = hashlib.sha256(raw_filters.encode("utf-8")).hexdigest()
        snapshot = SimpleNamespace(
            instrument=self.instrument,
            venue_symbol=f"{self.instrument.base_asset}{self.instrument.quote_asset}",
            source="fixture:exchangeInfo",
            observed_at=now,
            parser_schema_version="fixture-v1",
            raw_filters_json=raw_filters,
            raw_filter_sha256=raw_hash,
            filter_types=("LOT_SIZE", "PRICE_FILTER"),
            unknown_filter_types=(),
            duplicate_filter_types=(),
            completeness_state=self.fidelity_state,
            completeness_reasons=(),
        )
        return SimpleNamespace(
            snapshot=snapshot,
            evaluated_at=now,
            percent_price_reference=None,
            market_notional_reference=None,
            fidelity_state=self.fidelity_state,
            symbol_filter_result=self.symbol_filter_result,
            reason_codes=self.reason_codes,
        )


class FakeMarketDataSource:
    exchange_id = "fixture"

    def __init__(self, clock: FakeClock) -> None:
        self.clock = clock
        self.tickers: dict[str, MarketTicker] = {}
        self.ticker_sequence: list[MarketTicker] = []
        self.ticker_request_count = 0

    async def list_instruments(
        self,
        market_type: str | None = None,
    ) -> tuple[Instrument, ...]:
        return tuple(ticker.instrument for ticker in self.tickers.values())

    async def get_ticker(self, instrument: Instrument) -> MarketTicker:
        self.ticker_request_count += 1
        if self.ticker_sequence:
            return self.ticker_sequence.pop(0)
        return self.tickers[instrument.symbol]

    def queue_tickers(self, *tickers: MarketTicker) -> None:
        self.ticker_sequence.extend(tickers)

    def set_quote(
        self,
        instrument: Instrument,
        *,
        last: str = "100",
        bid: str | None = "99",
        ask: str | None = "101",
        observed_at: datetime | None = None,
    ) -> None:
        self.tickers[instrument.symbol] = MarketTicker(
            instrument=instrument,
            observed_at=observed_at or self.clock.now_utc(),
            last_price=Decimal(last),
            bid_price=Decimal(bid) if bid is not None else None,
            ask_price=Decimal(ask) if ask is not None else None,
        )


def make_instrument(
    *,
    legacy_supports_short: bool = False,
    min_notional: Decimal | None = None,
    price_increment: Decimal | None = None,
) -> Instrument:
    return Instrument(
        exchange_id="fixture",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=legacy_supports_short,
        min_notional=min_notional,
        price_increment=price_increment,
    )


def make_limits(
    *,
    maximum_order_notional: Decimal = Decimal("5000"),
    maximum_instrument_exposure_fraction: Decimal = Decimal("0.9"),
    maximum_portfolio_exposure_fraction: Decimal = Decimal("0.9"),
) -> RiskLimits:
    return RiskLimits(
        maximum_order_notional=maximum_order_notional,
        maximum_instrument_exposure_fraction=maximum_instrument_exposure_fraction,
        maximum_portfolio_exposure_fraction=maximum_portfolio_exposure_fraction,
        maximum_daily_loss_fraction=Decimal("0.5"),
        maximum_drawdown_fraction=Decimal("0.75"),
        maximum_open_positions=10,
        maximum_market_price_age_seconds=10,
    )


def make_module(
    instrument: Instrument,
    clock: FakeClock,
    *,
    database_path: str = ":memory:",
    fee_rate: Decimal = Decimal("0"),
    slippage_basis_points: Decimal = Decimal("0"),
    maximum_fill_quantity_per_tick: Decimal | None = None,
    maximum_order_quantity: Decimal = HARD_MAXIMUM_ORDER_QUANTITY,
    order_expiry_seconds: int = 3600,
    starting_cash: Decimal = Decimal("10000"),
    risk_limits: RiskLimits | None = None,
    venue_filter_evidence_provider: PaperVenueFilterEvidenceProvider | None = None,
    require_venue_filter_fidelity: bool = False,
) -> tuple[TradingExecutionModule, FakeMarketDataSource]:
    source = FakeMarketDataSource(clock)
    source.set_quote(instrument)
    config = PaperExecutionConfig(
        database_path=database_path,
        quote_asset=instrument.quote_asset,
        starting_cash=starting_cash,
        fee_rate=fee_rate,
        slippage_basis_points=slippage_basis_points,
        maximum_fill_quantity_per_tick=maximum_fill_quantity_per_tick,
        maximum_order_quantity=maximum_order_quantity,
        maximum_ticker_age_seconds=10,
        order_expiry_seconds=order_expiry_seconds,
        require_venue_filter_fidelity=require_venue_filter_fidelity,
    )
    module = TradingExecutionModule(
        market_data_source=source,
        risk_limits=risk_limits or make_limits(),
        config=config,
        clock=clock,
        venue_filter_evidence_provider=venue_filter_evidence_provider,
    )
    return module, source


def make_order(
    instrument: Instrument,
    clock: FakeClock,
    client_order_id: str,
    *,
    side: OrderSide = OrderSide.BUY,
    quantity: str = "1",
    order_type: OrderType = OrderType.MARKET,
    limit_price: str | None = None,
    reduce_only: bool = False,
    model_id: str | None = None,
    model_version: str | None = None,
    model_registry_status: str | None = None,
    maximum_entry_unit_cost: Decimal | None = None,
) -> OrderRequest:
    return OrderRequest(
        instrument=instrument,
        side=side,
        order_type=order_type,
        quantity=Decimal(quantity),
        client_order_id=client_order_id,
        created_at=clock.now_utc(),
        limit_price=Decimal(limit_price) if limit_price is not None else None,
        reduce_only=reduce_only,
        model_id=model_id,
        model_version=model_version,
        model_registry_status=model_registry_status,
        maximum_entry_unit_cost=maximum_entry_unit_cost,
    )



def _paper_money_snapshot(
    module: TradingExecutionModule,
) -> tuple[tuple[tuple[object, ...], ...], ...]:
    connection = module.store._connection
    queries = (
        "SELECT * FROM paper_account ORDER BY quote_asset",
        "SELECT * FROM paper_positions ORDER BY instrument_key",
        "SELECT * FROM paper_fills ORDER BY fill_id",
        "SELECT * FROM paper_daily_pnl ORDER BY quote_asset, utc_date",
        "SELECT * FROM paper_ledger ORDER BY entry_id",
    )
    return tuple(
        tuple(tuple(row) for row in connection.execute(query))
        for query in queries
    )


@pytest.mark.parametrize(
    ("order_type", "limit_price"),
    (
        (OrderType.MARKET, None),
        (OrderType.LIMIT, "90"),
    ),
)
@pytest.mark.asyncio
async def test_reduce_only_sell_without_bid_does_not_fall_back_or_mutate_financial_state(
    order_type: OrderType,
    limit_price: str | None,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "missing-bid-open")
    )
    assert opened.status is OrderStatus.FILLED
    before = _paper_money_snapshot(module)

    source.tickers[instrument.symbol] = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("95"),
        bid_price=None,
        ask_price=Decimal("96"),
    )
    sell = make_order(
        instrument,
        clock,
        f"missing-bid-sell-{order_type.value}",
        side=OrderSide.SELL,
        order_type=order_type,
        limit_price=limit_price,
        reduce_only=True,
    )

    result = await module.submit_order(sell)

    assert result.status is OrderStatus.OPEN
    assert result.filled_quantity == Decimal("0")
    assert result.fee_amount == Decimal("0")
    assert _paper_money_snapshot(module) == before
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    assert position.mark_price == Decimal("100")
    await module.close()


@pytest.mark.asyncio
async def test_protective_exit_with_zero_bid_defers_with_unavailable_price_basis() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "protect-zero-bid-open")
    )
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(
        instrument,
        stop_loss_price=Decimal("96"),
    )
    before = _paper_money_snapshot(module)
    valid_trigger_quote = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("95"),
        bid_price=Decimal("94"),
        ask_price=Decimal("96"),
    )
    zero_bid_revalidation = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("95"),
        bid_price=Decimal("94"),
        ask_price=Decimal("96"),
    )
    object.__setattr__(zero_bid_revalidation, "bid_price", Decimal("0"))
    source.queue_tickers(valid_trigger_quote, zero_bid_revalidation)

    results = await module.process_protective_exits()

    assert results == tuple()
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.deferred_reason == "protective_exit_executable_price_unavailable"
    assert plan.deferred_trigger == "stop-loss"
    assert plan.deferred_price_basis == "executable_quote_unavailable"
    assert plan.deferred_executable_price is None
    assert _paper_money_snapshot(module) == before
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    assert position.mark_price == Decimal("100")
    await module.close()


@pytest.mark.asyncio
async def test_protective_exit_without_bid_defers_without_financial_mutation() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "protect-missing-bid-open")
    )
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(
        instrument,
        stop_loss_price=Decimal("96"),
    )
    before = _paper_money_snapshot(module)
    source.tickers[instrument.symbol] = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("95"),
        bid_price=None,
        ask_price=Decimal("96"),
    )

    results = await module.process_protective_exits()

    assert results == tuple()
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.deferred_reason == "protective_exit_executable_price_unavailable"
    assert plan.deferred_trigger == "stop-loss"
    assert plan.deferred_side is OrderSide.SELL
    assert plan.deferred_price_basis == "executable_quote_unavailable"
    assert plan.deferred_executable_price is None
    assert _paper_money_snapshot(module) == before
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    assert position.mark_price == Decimal("100")
    await module.close()


@pytest.mark.parametrize(
    "invalid_quote",
    ("stale", "future", "instrument_mismatch", "zero_bid", "nonfinite_bid", "crossed"),
)
@pytest.mark.asyncio
async def test_reduce_only_sell_rejects_invalid_quote_without_financial_mutation(
    invalid_quote: str,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, f"invalid-{invalid_quote}-open")
    )
    assert opened.status is OrderStatus.FILLED
    before = _paper_money_snapshot(module)

    ticker_instrument = instrument
    if invalid_quote == "instrument_mismatch":
        ticker_instrument = Instrument(
            exchange_id="other-fixture",
            symbol=instrument.symbol,
            base_asset=instrument.base_asset,
            quote_asset=instrument.quote_asset,
            market_type=instrument.market_type,
            product_type=instrument.product_type,
            supports_long=True,
            supports_short=False,
        )
    observed_at = clock.now_utc()
    if invalid_quote == "stale":
        observed_at -= timedelta(seconds=60)
    elif invalid_quote == "future":
        observed_at += timedelta(seconds=10)
    ticker = MarketTicker(
        instrument=ticker_instrument,
        observed_at=observed_at,
        last_price=Decimal("95"),
        bid_price=Decimal("94"),
        ask_price=Decimal("96"),
    )
    if invalid_quote == "zero_bid":
        object.__setattr__(ticker, "bid_price", Decimal("0"))
    elif invalid_quote == "nonfinite_bid":
        object.__setattr__(ticker, "bid_price", Decimal("NaN"))
    elif invalid_quote == "crossed":
        object.__setattr__(ticker, "bid_price", Decimal("97"))
    source.tickers[instrument.symbol] = ticker

    result = await module.submit_order(
        make_order(
            instrument,
            clock,
            f"invalid-{invalid_quote}-sell",
            side=OrderSide.SELL,
            reduce_only=True,
        )
    )

    assert result.status is OrderStatus.REJECTED
    assert result.filled_quantity == Decimal("0")
    assert _paper_money_snapshot(module) == before
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    assert position.mark_price == Decimal("100")
    await module.close()


@pytest.mark.asyncio
async def test_partial_protective_sell_defers_remainder_when_bid_disappears() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("10"),
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "partial-bid-open", quantity="1")
    )
    assert opened.status is OrderStatus.PARTIALLY_FILLED
    completed_entry = (await module.process_open_orders())[0]
    assert completed_entry.status is OrderStatus.FILLED
    await module.set_exit_plan(
        instrument,
        stop_loss_price=Decimal("96"),
    )

    source.set_quote(instrument, last="95", bid="94", ask="96")
    first_exit = (await module.process_protective_exits())[0]
    assert first_exit.status is OrderStatus.PARTIALLY_FILLED
    assert first_exit.filled_quantity == Decimal("0.5")
    assert first_exit.average_fill_price == Decimal("93.906")
    assert first_exit.fee_amount == Decimal("0.046953")
    assert (await module.get_position(instrument)).quantity == Decimal("0.5")
    before_missing_bid = _paper_money_snapshot(module)

    source.tickers[instrument.symbol] = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("95"),
        bid_price=None,
        ask_price=Decimal("96"),
    )
    await module.process_protective_exits()

    assert _paper_money_snapshot(module) == before_missing_bid
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("0.5")
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.quantity == Decimal("0.5")
    assert plan.deferred_reason == "protective_exit_executable_price_unavailable"
    await module.close()


@pytest.mark.asyncio
async def test_partial_protective_exit_survives_stale_quote_and_resumes_after_rebound(
    tmp_path,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = str(tmp_path / "protective-exit-provenance.sqlite3")
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "stale-resume-protective-open", quantity="1")
    )
    assert opened.status is OrderStatus.PARTIALLY_FILLED
    opened = (await module.process_open_orders())[0]
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))

    source.set_quote(instrument, last="95", bid="94", ask="96")
    first_exit = (await module.process_protective_exits())[0]
    assert first_exit.status is OrderStatus.PARTIALLY_FILLED
    assert first_exit.filled_quantity == Decimal("0.5")
    protective_order_id = first_exit.client_order_id
    assert protective_order_id.startswith("protect-")
    initial_details = await module.get_order_details(protective_order_id)
    assert initial_details is not None
    assert initial_details.is_protective_exit is True
    await module.close()

    # The trusted marker must be durable; a process restart cannot downgrade
    # an already-triggered protective residual into an ordinary SELL order.
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    restored_details = await module.get_order_details(protective_order_id)
    assert restored_details is not None
    assert restored_details.is_protective_exit is True

    stale_quote = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc() - timedelta(seconds=60),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    rebound_quote = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    # process_open_orders sees the stale quote first; the protective monitor
    # then sees a valid rebound above the stop. The already-triggered residual
    # must stay active rather than being cancelled and forgotten.
    source.queue_tickers(stale_quote, rebound_quote)
    still_open = (await module.process_protective_exits())[0]

    assert still_open.client_order_id == protective_order_id
    assert still_open.status is OrderStatus.PARTIALLY_FILLED
    details = await module.get_order_details(protective_order_id)
    assert details is not None
    assert details.rejection_reasons == ()
    assert len(details.fills) == 1
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("0.5")
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.quantity == Decimal("0.5")

    # A later fresh bid resumes the same residual MARKET SELL even though the
    # last trade has rebounded above the original stop trigger.
    source.set_quote(instrument, last="100", bid="99", ask="101")
    resumed = (await module.process_protective_exits())[0]
    assert resumed.client_order_id == protective_order_id
    assert resumed.status is OrderStatus.FILLED
    assert resumed.filled_quantity == Decimal("1")
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    assert await module.get_exit_plan(instrument) is None
    reconciliation = module.reconciliation_report()
    assert reconciliation.consistent
    assert reconciliation.issues == ()
    await module.close()


@pytest.mark.asyncio
async def test_caller_supplied_protect_prefix_does_not_mark_order_protective() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "caller-prefix-position-open", quantity="1")
    )
    assert opened.status is OrderStatus.PARTIALLY_FILLED
    opened = (await module.process_open_orders())[0]
    assert opened.status is OrderStatus.FILLED

    ordinary_sell = await module.submit_order(
        make_order(
            instrument,
            clock,
            "protect-caller-supplied-prefix",
            side=OrderSide.SELL,
            quantity="1",
            reduce_only=True,
        )
    )
    assert ordinary_sell.status is OrderStatus.PARTIALLY_FILLED
    details = await module.get_order_details(ordinary_sell.client_order_id)
    assert details is not None
    assert details.is_protective_exit is False

    stale_quote = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc() - timedelta(seconds=60),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    source.queue_tickers(stale_quote)
    cancelled = (await module.process_open_orders())[0]

    assert cancelled.status is OrderStatus.CANCELLED
    restored = await module.get_order_details(ordinary_sell.client_order_id)
    assert restored is not None
    assert restored.is_protective_exit is False
    assert restored.rejection_reasons == ("market_ticker_unavailable:PaperPortfolioError",)
    assert (await module.get_position(instrument)).quantity == Decimal("0.5")
    await module.close()


@pytest.mark.asyncio
async def test_caller_supplied_protect_prefix_does_not_consume_protective_plan_tranche() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "caller-plan-prefix-open", quantity="2")
    )
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(
        instrument,
        quantity=Decimal("1"),
        stop_loss_price=Decimal("96"),
    )

    ordinary_sell = await module.submit_order(
        make_order(
            instrument,
            clock,
            "protect-caller-plan-prefix",
            side=OrderSide.SELL,
            quantity="0.5",
            reduce_only=True,
        )
    )
    assert ordinary_sell.status is OrderStatus.FILLED
    details = await module.get_order_details(ordinary_sell.client_order_id)
    assert details is not None
    assert details.is_protective_exit is False
    assert (await module.get_position(instrument)).quantity == Decimal("1.5")
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.quantity == Decimal("1")
    await module.close()


@pytest.mark.asyncio
async def test_valid_bid_sell_preserves_lot_rounding_minimum_slippage_and_fee() -> None:
    instrument = Instrument(
        exchange_id="fixture",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
        min_quantity=Decimal("0.1"),
        min_notional=Decimal("10"),
        price_increment=Decimal("0.05"),
        quantity_increment=Decimal("0.1"),
    )
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("10"),
        maximum_fill_quantity_per_tick=Decimal("0.35"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "lot-rounding-open", quantity="0.5")
    )
    assert opened.status is OrderStatus.PARTIALLY_FILLED
    assert opened.filled_quantity == Decimal("0.3")
    completed_open = (await module.process_open_orders())[0]
    assert completed_open.status is OrderStatus.FILLED
    assert completed_open.filled_quantity == Decimal("0.5")

    source.set_quote(instrument, last="110", bid="109", ask="111")
    sold = await module.submit_order(
        make_order(
            instrument,
            clock,
            "lot-rounding-sell",
            side=OrderSide.SELL,
            quantity="0.5",
            reduce_only=True,
        )
    )

    assert sold.status is OrderStatus.PARTIALLY_FILLED
    assert sold.filled_quantity == Decimal("0.3")
    assert sold.average_fill_price == Decimal("108.85")
    assert sold.fee_amount == Decimal("0.032655")
    assert (await module.get_position(instrument)).quantity == Decimal("0.2")

    completed_sell = (await module.process_open_orders())[0]
    assert completed_sell.status is OrderStatus.FILLED
    assert completed_sell.filled_quantity == Decimal("0.5")
    assert completed_sell.average_fill_price == Decimal("108.85")
    assert completed_sell.fee_amount == Decimal("0.054425")
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    sell_details = await module.get_order_details("lot-rounding-sell")
    assert sell_details is not None
    assert [
        (fill.quantity, fill.price, fill.fee_amount, fill.fee_currency, fill.realised_pnl)
        for fill in sell_details.fills
    ] == [
        (
            Decimal("0.3"),
            Decimal("108.85"),
            Decimal("0.032655"),
            instrument.quote_asset,
            Decimal("2.277345"),
        ),
        (
            Decimal("0.2"),
            Decimal("108.85"),
            Decimal("0.021770"),
            instrument.quote_asset,
            Decimal("1.518230"),
        ),
    ]
    dashboard = module.get_dashboard_snapshot()
    assert dashboard.cash_balance == Decimal("10003.745")
    assert dashboard.fees_paid == Decimal("0.105")
    assert dashboard.realised_pnl == Decimal("3.745")
    assert len(dashboard.closed_positions) == 1
    assert dashboard.closed_positions[0].realised_pnl == Decimal("3.745")
    reconciliation = module.reconciliation_report()
    assert reconciliation.consistent
    assert reconciliation.issues == ()
    await module.close()


@pytest.mark.asyncio
async def test_partial_market_sell_fees_and_ledger_resume_once_across_restart(
    tmp_path,
) -> None:
    instrument = make_instrument(price_increment=Decimal("0.05"))
    clock = FakeClock()
    database_path = str(tmp_path / "partial-sell-restart.sqlite3")
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("10"),
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "partial-sell-restart-entry", quantity="1")
    )
    assert opened.status is OrderStatus.PARTIALLY_FILLED
    completed_entry = (await module.process_open_orders())[0]
    assert completed_entry.status is OrderStatus.FILLED
    assert completed_entry.average_fill_price == Decimal("101.15")
    assert completed_entry.fee_amount == Decimal("0.10115")

    source.set_quote(instrument, last="110", bid="109", ask="111")
    sell_order = make_order(
        instrument,
        clock,
        "partial-sell-restart-exit",
        side=OrderSide.SELL,
        quantity="1",
        reduce_only=True,
    )
    first_sell = await module.submit_order(sell_order)
    assert first_sell.status is OrderStatus.PARTIALLY_FILLED
    assert first_sell.filled_quantity == Decimal("0.5")
    assert first_sell.average_fill_price == Decimal("108.85")
    assert first_sell.fee_amount == Decimal("0.054425")
    partial_details = await module.get_order_details(sell_order.client_order_id)
    assert partial_details is not None
    assert len(partial_details.fills) == 1
    await module.close()

    restarted, restarted_source = make_module(
        instrument,
        clock,
        database_path=database_path,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("10"),
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    retry = await restarted.submit_order(sell_order)
    assert retry == first_sell
    retried_details = await restarted.get_order_details(sell_order.client_order_id)
    assert retried_details is not None
    assert len(retried_details.fills) == 1
    assert retried_details.result.fee_amount == Decimal("0.054425")

    restarted_source.set_quote(instrument, last="110", bid="109", ask="111")
    resumed = (await restarted.process_open_orders())[0]
    assert resumed.status is OrderStatus.FILLED
    assert resumed.filled_quantity == Decimal("1")
    assert resumed.average_fill_price == Decimal("108.85")
    assert resumed.fee_amount == Decimal("0.108850")
    final_details = await restarted.get_order_details(sell_order.client_order_id)
    assert final_details is not None
    assert len(final_details.fills) == 2
    assert all(fill.fee_currency == instrument.quote_asset for fill in final_details.fills)
    assert [
        (fill.quantity, fill.price, fill.fee_amount)
        for fill in final_details.fills
    ] == [
        (Decimal("0.5"), Decimal("108.85"), Decimal("0.054425")),
        (Decimal("0.5"), Decimal("108.85"), Decimal("0.054425")),
    ]
    position = await restarted.get_position(instrument)
    assert position.quantity == Decimal("0")
    dashboard = restarted.get_dashboard_snapshot()
    assert dashboard.cash_balance == Decimal("10007.49")
    assert dashboard.fees_paid == Decimal("0.21000")
    assert dashboard.realised_pnl == Decimal("7.49000")
    assert len(dashboard.closed_positions) == 1
    assert dashboard.closed_positions[0].fees_paid == Decimal("0.21000")
    assert dashboard.closed_positions[0].realised_pnl == Decimal("7.49000")
    reconciliation = restarted.reconciliation_report()
    assert reconciliation.consistent
    assert reconciliation.issues == ()
    await restarted.close()


@pytest.mark.asyncio
async def test_market_sell_keeps_valid_bid_slippage_and_single_fee() -> None:
    instrument = make_instrument(price_increment=Decimal("0.05"))
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("10"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "valid-bid-open")
    )
    assert opened.status is OrderStatus.FILLED

    source.set_quote(instrument, last="110", bid="109", ask="111")
    result = await module.submit_order(
        make_order(
            instrument,
            clock,
            "valid-bid-sell",
            side=OrderSide.SELL,
            reduce_only=True,
        )
    )

    assert result.status is OrderStatus.FILLED
    assert result.average_fill_price == Decimal("108.85")
    assert result.fee_amount == Decimal("0.10885")
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    await module.close()


@pytest.mark.asyncio
async def test_paper_hard_maximum_order_quantity_rejects_new_and_resting_orders() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_order_quantity=Decimal("0.5"),
    )

    rejected = await module.submit_order(
        make_order(instrument, clock, "paper-maximum-quantity", quantity="0.6")
    )
    assert rejected.status is OrderStatus.REJECTED
    rejected_details = await module.get_order_details("paper-maximum-quantity")
    assert rejected_details is not None
    assert "maximum_order_quantity_exceeded" in rejected_details.rejection_reasons
    assert source.ticker_request_count == 0

    resting = make_order(
        instrument, clock, "paper-maximum-resting-order", quantity="0.6"
    )
    assert module.store.create_order(resting, clock.now_utc())
    advanced = await module.process_open_orders()
    assert len(advanced) == 1
    assert advanced[0].status is OrderStatus.CANCELLED
    resting_details = await module.get_order_details("paper-maximum-resting-order")
    assert resting_details is not None
    assert "maximum_order_quantity_exceeded" in resting_details.rejection_reasons
    assert source.ticker_request_count == 0
    await module.close()


@pytest.mark.asyncio
async def test_market_buy_uses_ask_slippage_fee_and_updates_portfolio() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("10"),
    )
    order = make_order(instrument, clock, "buy-1")

    result = await module.submit_order(order)

    expected_price = Decimal("101") * Decimal("1.001")
    expected_fee = expected_price * Decimal("0.001")
    assert result.status is OrderStatus.FILLED
    assert result.filled_quantity == Decimal("1")
    assert result.average_fill_price == expected_price
    assert result.fee_amount == expected_fee

    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    assert position.average_entry_price == expected_price
    assert position.mark_price == Decimal("100")

    portfolio = await module.get_portfolio_snapshot()
    assert portfolio.cash_balance == Decimal("10000") - expected_price - expected_fee
    assert portfolio.available_cash == portfolio.cash_balance
    assert portfolio.daily_realised_pnl == -expected_fee
    assert portfolio.open_positions_count == 1
    assert not portfolio.halted
    await module.close()


@pytest.mark.asyncio
async def test_market_order_risk_notional_includes_configured_slippage_reserve() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _source = make_module(
        instrument,
        clock,
        slippage_basis_points=Decimal("100"),
        risk_limits=make_limits(maximum_order_notional=Decimal("101.5")),
    )

    result = await module.submit_order(
        make_order(instrument, clock, "risk-slippage-reserve")
    )

    assert result.status is OrderStatus.REJECTED
    details = await module.get_order_details("risk-slippage-reserve")
    assert details is not None
    assert "maximum_order_notional_exceeded" in details.rejection_reasons
    assert result.filled_quantity == Decimal("0")
    await module.close()


@pytest.mark.asyncio
async def test_market_order_rechecks_risk_with_the_exact_quote_used_for_fill() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        risk_limits=make_limits(maximum_order_notional=Decimal("400")),
    )
    fill_quote = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("199"),
        bid_price=Decimal("199"),
        ask_price=Decimal("200"),
    )
    source.queue_tickers(fill_quote)

    result = await module.submit_order(
        make_order(instrument, clock, "risk-fill-quote-consistency", quantity="3")
    )

    assert result.status is OrderStatus.REJECTED
    assert result.filled_quantity == Decimal("0")
    details = await module.get_order_details("risk-fill-quote-consistency")
    assert details is not None
    assert "maximum_order_notional_exceeded" in details.rejection_reasons
    assert source.ticker_request_count == 1
    await module.close()


@pytest.mark.asyncio
async def test_market_buy_minimum_notional_uses_executable_fill_price() -> None:
    instrument = make_instrument(min_notional=Decimal("100"))
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    source.set_quote(instrument, last="99", bid="99.8", ask="100.1")

    result = await module.submit_order(
        make_order(instrument, clock, "buy-min-notional-executable")
    )

    assert result.status is OrderStatus.FILLED
    assert result.average_fill_price == Decimal("100.1")
    await module.close()


@pytest.mark.asyncio
async def test_market_sell_minimum_notional_uses_executable_fill_price() -> None:
    instrument = make_instrument(min_notional=Decimal("100"))
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    source.set_quote(instrument, last="101", bid="99.9", ask="101.2")
    opened = await module.submit_order(
        make_order(instrument, clock, "open-before-sell-min-notional")
    )
    assert opened.status is OrderStatus.FILLED

    result = await module.submit_order(
        make_order(
            instrument,
            clock,
            "sell-min-notional-executable",
            side=OrderSide.SELL,
            reduce_only=True,
        )
    )

    assert result.status is OrderStatus.REJECTED
    details = await module.get_order_details("sell-min-notional-executable")
    assert details is not None
    assert "minimum_order_notional_not_met" in details.rejection_reasons
    assert result.filled_quantity == Decimal("0")
    assert (await module.get_position(instrument)).quantity == Decimal("1")
    await module.close()


@pytest.mark.asyncio
async def test_sell_below_minimum_after_tick_rounding_leaves_financial_state_unchanged() -> None:
    instrument = make_instrument(
        min_notional=Decimal("100.075"),
        price_increment=Decimal("0.05"),
    )
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("10"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "open-before-rounded-minimum")
    )
    assert opened.status is OrderStatus.FILLED
    before = _paper_money_snapshot(module)

    # Raw post-slippage proceeds are 100.0998, but the adverse SELL tick
    # rounding reduces the executable fill price to 100.05 (< 100.075).
    source.set_quote(instrument, last="100.5", bid="100.2", ask="101")
    rejected = await module.submit_order(
        make_order(
            instrument,
            clock,
            "sell-below-rounded-minimum",
            side=OrderSide.SELL,
            reduce_only=True,
        )
    )

    details = await module.get_order_details("sell-below-rounded-minimum")
    assert rejected.status is OrderStatus.REJECTED
    assert rejected.filled_quantity == Decimal("0")
    assert rejected.fee_amount == Decimal("0")
    assert details is not None
    assert details.rejection_reasons == ("minimum_order_notional_not_met",)
    assert details.fills == ()
    assert _paper_money_snapshot(module) == before
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    # The mark remains the prior ticker last_price; 101.15 was the BUY fill.
    assert position.mark_price == Decimal("100")
    reconciliation = module.reconciliation_report()
    assert reconciliation.consistent
    assert reconciliation.issues == ()
    await module.close()


@pytest.mark.asyncio
async def test_marketable_limit_buy_uses_submitted_notional_and_ask_fill_price() -> None:
    instrument = make_instrument(
        min_notional=Decimal("100.075"),
        price_increment=Decimal("0.05"),
    )
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "open-before-limit-buy-minimum")
    )
    assert opened.status is OrderStatus.FILLED
    before = _paper_money_snapshot(module)

    # The submitted LIMIT notional is 101, which clears min-notional. The
    # marketable ask rounds up to 100.05, below min-notional, but remains
    # within the submitted BUY limit and must not replace the filter price.
    source.set_quote(instrument, last="110", bid="99", ask="100.02")
    filled = await module.submit_order(
        make_order(
            instrument,
            clock,
            "limit-buy-submitted-price-minimum",
            quantity="1",
            order_type=OrderType.LIMIT,
            limit_price="101",
        )
    )

    details = await module.get_order_details("limit-buy-submitted-price-minimum")
    assert filled.status is OrderStatus.FILLED
    assert filled.filled_quantity == Decimal("1")
    assert filled.average_fill_price == Decimal("100.05")
    assert filled.fee_amount == Decimal("0")
    assert details is not None
    assert details.rejection_reasons == ()
    assert len(details.fills) == 1
    assert details.fills[0].price == Decimal("100.05")
    assert _paper_money_snapshot(module) != before
    reconciliation = module.reconciliation_report()
    assert reconciliation.consistent
    assert reconciliation.issues == ()
    await module.close()


@pytest.mark.asyncio
async def test_marketable_limit_sell_rejects_below_submitted_minimum_before_mutation() -> None:
    instrument = make_instrument(
        min_notional=Decimal("100.075"),
        price_increment=Decimal("0.05"),
    )
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        slippage_basis_points=Decimal("10"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "open-before-limit-sell-minimum")
    )
    assert opened.status is OrderStatus.FILLED
    before = _paper_money_snapshot(module)
    before_position = await module.get_position(instrument)
    assert before_position is not None
    assert before_position.mark_price == Decimal("100")

    # The submitted SELL limit (100) is below min-notional. The current bid
    # would execute at 100.10 after 10 bp adverse slippage and 0.05 tick
    # rounding, but executable proceeds must not rescue an invalid LIMIT.
    source.set_quote(instrument, last="100.5", bid="100.23", ask="101")
    rejected = await module.submit_order(
        make_order(
            instrument,
            clock,
            "limit-sell-below-submitted-minimum",
            side=OrderSide.SELL,
            reduce_only=True,
            quantity="1",
            order_type=OrderType.LIMIT,
            limit_price="100",
        )
    )

    details = await module.get_order_details("limit-sell-below-submitted-minimum")
    assert rejected.status is OrderStatus.REJECTED
    assert rejected.filled_quantity == Decimal("0")
    assert rejected.fee_amount == Decimal("0")
    assert details is not None
    assert details.rejection_reasons == ("minimum_order_notional_not_met",)
    assert details.fills == ()
    assert _paper_money_snapshot(module) == before
    after_position = await module.get_position(instrument)
    assert after_position is not None
    assert after_position.mark_price == before_position.mark_price
    assert after_position.quantity == before_position.quantity
    reconciliation = module.reconciliation_report()
    assert reconciliation.consistent
    assert reconciliation.issues == ()
    await module.close()


@pytest.mark.asyncio
async def test_marketable_limit_partial_fill_keeps_order_valid_below_slice_minimum() -> None:
    minimum_notional = Decimal("100.075")
    instrument = make_instrument(
        min_notional=minimum_notional,
        price_increment=Decimal("0.05"),
    )
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )

    # The original LIMIT order passes at 51 * 2 = 102 while it is resting.
    # When it later becomes marketable, executable notional is only 50 * 2 =
    # 100, and each 0.5 slice plus the 1.5 residual are below min-notional.
    source.set_quote(instrument, last="60", bid="59", ask="60")
    resting = await module.submit_order(
        make_order(
            instrument,
            clock,
            "limit-buy-partial-below-slice-minimum",
            quantity="2",
            order_type=OrderType.LIMIT,
            limit_price="51",
        )
    )
    assert resting.status is OrderStatus.OPEN
    assert resting.filled_quantity == Decimal("0")

    # Resume the persisted LIMIT against a quote whose executable notional is
    # below the minimum; the submitted order price remains the filter basis.
    source.set_quote(instrument, last="50", bid="49.95", ask="49.98")
    first = (await module.process_open_orders(instruments={instrument}))[0]
    assert first.status is OrderStatus.PARTIALLY_FILLED
    assert first.filled_quantity == Decimal("0.5")
    assert first.average_fill_price == Decimal("50.00")
    details = await module.get_order_details("limit-buy-partial-below-slice-minimum")
    assert details is not None
    assert len(details.fills) == 1
    assert details.fills[0].quantity * details.fills[0].price < minimum_notional

    # A persisted partially-filled LIMIT must keep matching even though its
    # residual notional (1.5 * 50) is below the order-level minimum.
    second = (await module.process_open_orders(instruments={instrument}))[0]
    assert second.status is OrderStatus.PARTIALLY_FILLED
    assert second.filled_quantity == Decimal("1.0")
    third = (await module.process_open_orders(instruments={instrument}))[0]
    assert third.status is OrderStatus.PARTIALLY_FILLED
    assert third.filled_quantity == Decimal("1.5")
    completed = (await module.process_open_orders(instruments={instrument}))[0]
    assert completed.status is OrderStatus.FILLED
    assert completed.filled_quantity == Decimal("2")
    final_details = await module.get_order_details("limit-buy-partial-below-slice-minimum")
    assert final_details is not None
    assert len(final_details.fills) == 4
    assert all(
        fill.quantity * fill.price < minimum_notional
        for fill in final_details.fills
    )
    position = await module.get_position(instrument)
    assert position is not None
    assert position.quantity == Decimal("2")
    reconciliation = module.reconciliation_report()
    assert reconciliation.consistent
    assert reconciliation.issues == ()
    await module.close()


@pytest.mark.parametrize(
    ("later_bid", "expected_status"),
    (
        ("99", OrderStatus.REJECTED),
        ("102", OrderStatus.FILLED),
    ),
)
@pytest.mark.asyncio
async def test_no_bid_market_sell_defers_minimum_notional_until_later_executable_bid(
    later_bid: str,
    expected_status: OrderStatus,
) -> None:
    instrument = make_instrument(min_notional=Decimal("100"))
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        slippage_basis_points=Decimal("100"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "open-no-bid-min-notional")
    )
    assert opened.status is OrderStatus.FILLED
    before = _paper_money_snapshot(module)

    source.tickers[instrument.symbol] = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("95"),
        bid_price=None,
        ask_price=Decimal("96"),
    )
    deferred = await module.submit_order(
        make_order(
            instrument,
            clock,
            "deferred-min-notional-market-sell",
            side=OrderSide.SELL,
            reduce_only=True,
        )
    )

    assert deferred.status is OrderStatus.OPEN
    assert deferred.filled_quantity == Decimal("0")
    assert deferred.fee_amount == Decimal("0")
    assert _paper_money_snapshot(module) == before
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    assert position.mark_price == Decimal("100")

    source.set_quote(
        instrument,
        last=later_bid,
        bid=later_bid,
        ask=str(Decimal(later_bid) + Decimal("1")),
    )
    results = await module.process_open_orders(
        instruments={instrument},
        reduce_only_only=True,
    )

    assert len(results) == 1
    result = results[0]
    assert result.status is expected_status
    if expected_status is OrderStatus.REJECTED:
        details = await module.get_order_details("deferred-min-notional-market-sell")
        assert details is not None
        assert "minimum_order_notional_not_met" in details.rejection_reasons
        assert result.filled_quantity == Decimal("0")
        assert _paper_money_snapshot(module) == before
        position = await module.get_position(instrument)
        assert position.quantity == Decimal("1")
        assert position.mark_price == Decimal("100")
    else:
        assert result.filled_quantity == Decimal("1")
        assert result.average_fill_price == Decimal("100.98")
        assert _paper_money_snapshot(module) != before
        assert (await module.get_position(instrument)).quantity == Decimal("0")
    await module.close()


@pytest.mark.asyncio
async def test_dashboard_snapshot_reports_fee_aware_open_and_closed_position_pnl() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
    )

    opened = await module.submit_order(make_order(instrument, clock, "dashboard-open"))
    assert opened.status is OrderStatus.FILLED

    open_snapshot = module.get_dashboard_snapshot()
    assert len(open_snapshot.open_positions) == 1
    assert open_snapshot.closed_positions == ()
    assert open_snapshot.unrealised_pnl == Decimal("-1.101")
    assert open_snapshot.total_pnl == Decimal("-1.101")
    assert open_snapshot.fees_paid == Decimal("0.101")

    clock.advance(timedelta(minutes=1))
    source.set_quote(instrument, last="110", bid="109", ask="111")
    closed = await module.close_position(instrument, "dashboard-close")
    assert closed.status is OrderStatus.FILLED

    closed_snapshot = module.get_dashboard_snapshot()
    assert closed_snapshot.open_positions == ()
    assert len(closed_snapshot.closed_positions) == 1
    trade = closed_snapshot.closed_positions[0]
    assert trade.instrument.symbol == "BTC/USDT"
    assert trade.side == "LONG"
    assert trade.quantity == Decimal("1")
    assert trade.average_entry_price == Decimal("101")
    assert trade.average_exit_price == Decimal("109")
    assert trade.realised_pnl == Decimal("7.790")
    assert closed_snapshot.realised_pnl == Decimal("7.790")
    assert closed_snapshot.total_pnl == Decimal("7.790")
    assert closed_snapshot.fees_paid == Decimal("0.210")
    await module.close()


@pytest.mark.asyncio
async def test_dashboard_snapshot_paginates_closed_position_history() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)

    for index in range(51):
        opened = await module.submit_order(
            make_order(instrument, clock, f"history-entry-{index}")
        )
        assert opened.status is OrderStatus.FILLED
        clock.advance(timedelta(minutes=1))
        source.set_quote(instrument, last="100", bid="99", ask="101")
        closed = await module.close_position(instrument, f"history-exit-{index}")
        assert closed.status is OrderStatus.FILLED
        clock.advance(timedelta(minutes=1))
        source.set_quote(instrument, last="100", bid="99", ask="101")

    first_page = module.get_dashboard_snapshot()
    assert len(first_page.closed_positions) == 50
    assert first_page.closed_positions_total_count == 51
    assert first_page.closed_positions_offset == 0
    assert first_page.closed_positions_limit == 50

    second_page = module.get_dashboard_snapshot(
        closed_positions_offset=50,
        closed_positions_limit=50,
    )
    assert len(second_page.closed_positions) == 1
    assert second_page.closed_positions_total_count == 51
    assert second_page.closed_positions[0].closed_at < first_page.closed_positions[-1].closed_at
    assert second_page.realised_pnl == first_page.realised_pnl

    with pytest.raises(ValueError, match="page size"):
        module.get_dashboard_snapshot(closed_positions_limit=201)
    await module.close()


@pytest.mark.asyncio
async def test_client_order_id_is_idempotent_and_payload_conflicts_reject() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(instrument, clock)
    order = make_order(instrument, clock, "same-id")

    first = await module.submit_order(order)
    retry = await module.submit_order(order)

    assert retry == first
    details = await module.get_order_details("same-id")
    assert details is not None
    assert len(details.fills) == 1
    with pytest.raises(DuplicateClientOrderIdError):
        await module.submit_order(
            make_order(instrument, clock, "same-id", quantity="2")
        )
    await module.close()



@pytest.mark.asyncio
async def test_capped_buy_uses_ask_slippage_tick_rounding_and_one_quote_fee() -> None:
    instrument = make_instrument(price_increment=Decimal("0.05"))
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("50"),
    )
    source.set_quote(instrument, last="100", bid="99.9", ask="100.01")
    order = make_order(
        instrument,
        clock,
        "entry-cap-exact-boundary",
        maximum_entry_unit_cost=Decimal("100.65055"),
    )

    result = await module.submit_order(order)

    assert result.status is OrderStatus.FILLED
    assert result.average_fill_price == Decimal("100.55")
    assert result.fee_amount == Decimal("0.10055")
    details = await module.get_order_details(order.client_order_id)
    assert details is not None
    assert details.request.maximum_entry_unit_cost == Decimal("100.65055")
    await module.close()


@pytest.mark.asyncio
async def test_capped_buy_over_cap_rejects_before_any_paper_ledger_mutation() -> None:
    instrument = make_instrument(price_increment=Decimal("0.05"))
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("50"),
    )
    source.set_quote(instrument, last="100", bid="99.9", ask="100.01")
    before = _paper_money_snapshot(module)

    result = await module.submit_order(
        make_order(
            instrument,
            clock,
            "entry-cap-over-boundary",
            maximum_entry_unit_cost=Decimal("100.65054"),
        )
    )

    details = await module.get_order_details("entry-cap-over-boundary")
    assert result.status is OrderStatus.REJECTED
    assert result.filled_quantity == Decimal("0")
    assert details is not None
    assert details.rejection_reasons == ("maximum_entry_unit_cost_exceeded",)
    assert details.result.fee_amount == Decimal("0")
    assert details.fills == ()
    assert _paper_money_snapshot(module) == before
    await module.close()


@pytest.mark.asyncio
async def test_capped_buy_requires_ask_and_never_falls_back_to_last_price() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    source.set_quote(instrument, last="100", bid="99", ask=None)
    before = _paper_money_snapshot(module)

    result = await module.submit_order(
        make_order(
            instrument,
            clock,
            "entry-cap-no-ask",
            maximum_entry_unit_cost=Decimal("110"),
        )
    )

    details = await module.get_order_details("entry-cap-no-ask")
    assert result.status is OrderStatus.REJECTED
    assert details is not None
    assert details.rejection_reasons == ("paper_buy_ask_unavailable",)
    assert details.result.filled_quantity == Decimal("0")
    assert details.result.fee_amount == Decimal("0")
    assert details.fills == ()
    assert _paper_money_snapshot(module) == before
    with pytest.raises(DomainValidationError, match="ask_price"):
        MarketTicker(
            instrument=instrument,
            observed_at=clock.now_utc(),
            last_price=Decimal("100"),
            bid_price=Decimal("99"),
            ask_price=Decimal("0"),
        )
    await module.close()



@pytest.mark.asyncio
async def test_uncapped_legacy_buy_waits_for_ask_without_financial_mutation() -> None:
    instrument = make_instrument(price_increment=Decimal("0.05"))
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("10"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "legacy-buy-no-ask-position")
    )
    assert opened.status is OrderStatus.FILLED
    before_missing_ask = _paper_money_snapshot(module)

    source.set_quote(instrument, last="90", bid="89", ask=None)
    deferred = await module.submit_order(
        make_order(
            instrument,
            clock,
            "legacy-buy-without-ask",
            quantity="0.5",
        )
    )

    assert deferred.status is OrderStatus.OPEN
    assert deferred.filled_quantity == Decimal("0")
    assert deferred.fee_amount == Decimal("0")
    assert _paper_money_snapshot(module) == before_missing_ask
    details = await module.get_order_details("legacy-buy-without-ask")
    assert details is not None
    assert details.fills == ()
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    assert position.mark_price == Decimal("100")

    still_deferred = (await module.process_open_orders())[0]
    assert still_deferred.status is OrderStatus.OPEN
    assert _paper_money_snapshot(module) == before_missing_ask
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    assert position.mark_price == Decimal("100")

    source.set_quote(instrument, last="90", bid="90", ask="90.11")
    resumed = (await module.process_open_orders())[0]
    assert resumed.status is OrderStatus.FILLED
    assert resumed.filled_quantity == Decimal("0.5")
    assert resumed.average_fill_price == Decimal("90.25")
    assert resumed.fee_amount == Decimal("0.045125")
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1.5")
    await module.close()



@pytest.mark.asyncio
async def test_below_minimum_limit_buy_rejects_before_missing_ask_deferral() -> None:
    instrument = make_instrument(
        min_notional=Decimal("100.075"),
        price_increment=Decimal("0.05"),
    )
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "open-before-invalid-no-ask-limit")
    )
    assert opened.status is OrderStatus.FILLED
    before = _paper_money_snapshot(module)
    before_position = await module.get_position(instrument)
    assert before_position is not None
    assert before_position.mark_price == Decimal("100")

    source.set_quote(instrument, last="100", bid="99", ask=None)
    rejected = await module.submit_order(
        make_order(
            instrument,
            clock,
            "invalid-limit-buy-without-ask",
            quantity="1",
            order_type=OrderType.LIMIT,
            limit_price="90",
        )
    )

    details = await module.get_order_details("invalid-limit-buy-without-ask")
    assert rejected.status is OrderStatus.REJECTED
    assert rejected.filled_quantity == Decimal("0")
    assert details is not None
    assert details.rejection_reasons == ("minimum_order_notional_not_met",)
    assert details.fills == ()
    assert _paper_money_snapshot(module) == before
    after_position = await module.get_position(instrument)
    assert after_position is not None
    assert after_position.quantity == before_position.quantity
    assert after_position.mark_price == before_position.mark_price
    reconciliation = module.reconciliation_report()
    assert reconciliation.consistent
    assert reconciliation.issues == ()
    await module.close()


@pytest.mark.asyncio
async def test_valid_limit_buy_waits_for_ask_then_fills() -> None:
    instrument = make_instrument(
        min_notional=Decimal("100.075"),
        price_increment=Decimal("0.05"),
    )
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "open-before-valid-no-ask-limit")
    )
    assert opened.status is OrderStatus.FILLED
    before_missing_ask = _paper_money_snapshot(module)
    before_position = await module.get_position(instrument)
    assert before_position is not None

    source.set_quote(instrument, last="100", bid="99", ask=None)
    deferred = await module.submit_order(
        make_order(
            instrument,
            clock,
            "valid-limit-buy-without-ask",
            quantity="1",
            order_type=OrderType.LIMIT,
            limit_price="101",
        )
    )

    assert deferred.status is OrderStatus.OPEN
    assert deferred.filled_quantity == Decimal("0")
    assert _paper_money_snapshot(module) == before_missing_ask
    still_deferred = (await module.process_open_orders())[0]
    assert still_deferred.status is OrderStatus.OPEN
    assert _paper_money_snapshot(module) == before_missing_ask

    source.set_quote(instrument, last="100", bid="99", ask="100.02")
    resumed = (await module.process_open_orders())[0]
    assert resumed.status is OrderStatus.FILLED
    assert resumed.filled_quantity == Decimal("1")
    assert resumed.average_fill_price == Decimal("100.05")
    details = await module.get_order_details("valid-limit-buy-without-ask")
    assert details is not None
    assert details.rejection_reasons == ()
    assert len(details.fills) == 1
    position = await module.get_position(instrument)
    assert position is not None
    assert position.quantity == before_position.quantity + Decimal("1")
    reconciliation = module.reconciliation_report()
    assert reconciliation.consistent
    assert reconciliation.issues == ()
    await module.close()


@pytest.mark.parametrize("quote_state", ["stale", "future", "mismatched"])
@pytest.mark.asyncio
async def test_capped_buy_rejects_stale_future_and_mismatched_quotes(
    quote_state: str,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    quote_instrument = instrument
    observed_at = clock.now_utc()
    if quote_state == "stale":
        observed_at -= timedelta(seconds=60)
    elif quote_state == "future":
        observed_at += timedelta(seconds=60)
    else:
        quote_instrument = Instrument(
            exchange_id="other",
            symbol=instrument.symbol,
            base_asset=instrument.base_asset,
            quote_asset=instrument.quote_asset,
            market_type=instrument.market_type,
            product_type=instrument.product_type,
        )
    source.queue_tickers(
        MarketTicker(
            instrument=quote_instrument,
            observed_at=observed_at,
            last_price=Decimal("100"),
            bid_price=Decimal("99"),
            ask_price=Decimal("101"),
        )
    )
    before = _paper_money_snapshot(module)

    result = await module.submit_order(
        make_order(
            instrument,
            clock,
            f"entry-cap-{quote_state}-quote",
            maximum_entry_unit_cost=Decimal("110"),
        )
    )

    details = await module.get_order_details(f"entry-cap-{quote_state}-quote")
    assert result.status is OrderStatus.REJECTED
    assert details is not None
    assert details.rejection_reasons[0].startswith("market_ticker_unavailable:")
    assert result.filled_quantity == Decimal("0")
    assert _paper_money_snapshot(module) == before
    await module.close()


@pytest.mark.parametrize("quote_state", ["stale", "future"])
@pytest.mark.asyncio
async def test_capped_buy_rejects_stale_or_future_internal_quote_override(
    quote_state: str,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _source = make_module(instrument, clock)
    observed_at = clock.now_utc()
    if quote_state == "stale":
        observed_at -= timedelta(seconds=60)
    else:
        observed_at += timedelta(seconds=60)
    override = MarketTicker(
        instrument=instrument,
        observed_at=observed_at,
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    before = _paper_money_snapshot(module)

    result = await module.submit_order(
        make_order(
            instrument,
            clock,
            f"entry-cap-{quote_state}-override",
            maximum_entry_unit_cost=Decimal("110"),
        ),
        _ticker_override=override,
    )

    details = await module.get_order_details(f"entry-cap-{quote_state}-override")
    assert result.status is OrderStatus.REJECTED
    assert details is not None
    assert details.rejection_reasons == (
        "market_ticker_unavailable:future_quote"
        if quote_state == "future"
        else "market_ticker_unavailable:stale_quote",
    )
    assert _paper_money_snapshot(module) == before
    await module.close()


@pytest.mark.asyncio
async def test_partial_capped_buy_cancels_later_over_cap_slice_without_chasing() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    source.set_quote(instrument, last="100", bid="99", ask="100.5")
    order = make_order(
        instrument,
        clock,
        "entry-cap-partial-then-gap",
        maximum_entry_unit_cost=Decimal("101"),
    )

    first = await module.submit_order(order)
    assert first.status is OrderStatus.PARTIALLY_FILLED
    assert first.filled_quantity == Decimal("0.5")
    after_first = _paper_money_snapshot(module)

    source.set_quote(instrument, last="101.2", bid="101", ask="101.1")
    later = (await module.process_open_orders())[0]

    details = await module.get_order_details(order.client_order_id)
    assert later.status is OrderStatus.CANCELLED
    assert later.filled_quantity == Decimal("0.5")
    assert details is not None
    assert details.rejection_reasons == ("maximum_entry_unit_cost_exceeded",)
    assert len(details.fills) == 1
    assert _paper_money_snapshot(module) == after_first
    await module.close()


@pytest.mark.asyncio
async def test_capped_buy_order_persists_through_restart_and_idempotent_retry(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = str(tmp_path / "entry-cap-restart.sqlite3")
    first_module, _ = make_module(
        instrument,
        clock,
        database_path=database_path,
        maximum_fill_quantity_per_tick=Decimal("0.4"),
    )
    order = make_order(
        instrument,
        clock,
        "entry-cap-restart",
        maximum_entry_unit_cost=Decimal("110"),
    )

    first = await first_module.submit_order(order)
    assert first.status is OrderStatus.PARTIALLY_FILLED
    assert first.filled_quantity == Decimal("0.4")
    await first_module.close()

    restarted, restarted_source = make_module(
        instrument,
        clock,
        database_path=database_path,
        maximum_fill_quantity_per_tick=Decimal("0.4"),
    )
    details = await restarted.get_order_details(order.client_order_id)
    assert details is not None
    assert details.request.maximum_entry_unit_cost == Decimal("110")
    assert details.result.filled_quantity == Decimal("0.4")

    retry = await restarted.submit_order(order)
    assert retry == details.result
    after_retry = await restarted.get_order_details(order.client_order_id)
    assert after_retry is not None
    assert len(after_retry.fills) == 1
    with pytest.raises(DuplicateClientOrderIdError):
        await restarted.submit_order(
            make_order(
                instrument,
                clock,
                "entry-cap-restart",
                maximum_entry_unit_cost=Decimal("111"),
            )
        )

    restarted_source.set_quote(instrument, last="111", bid="110", ask="111")
    resumed = (await restarted.process_open_orders())[0]
    resumed_details = await restarted.get_order_details(order.client_order_id)
    assert resumed.status is OrderStatus.CANCELLED
    assert resumed.filled_quantity == Decimal("0.4")
    assert resumed_details is not None
    assert resumed_details.request.maximum_entry_unit_cost == Decimal("110")
    assert len(resumed_details.fills) == 1
    await restarted.close()


@pytest.mark.asyncio
async def test_capped_buy_partial_snapshots_reconcile_after_restart(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = str(tmp_path / "capped-buy-partial-snapshots.sqlite3")
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
        fee_rate=Decimal("0.002"),
        slippage_basis_points=Decimal("12"),
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    source.set_quote(instrument, last="100", bid="100", ask="101")
    order = make_order(
        instrument,
        clock,
        "capped-buy-partial-snapshots",
        quantity="1",
        maximum_entry_unit_cost=Decimal("102"),
    )

    first = await module.submit_order(order)
    assert first.status is OrderStatus.PARTIALLY_FILLED
    first_details = await module.get_order_details(order.client_order_id)
    assert first_details is not None
    first_fill = first_details.fills[0]
    assert first_fill.reference_price == Decimal("101")
    assert first_fill.price == Decimal("101.1212")
    assert first_fill.fee_rate == Decimal("0.002")
    assert first_fill.slippage_basis_points == Decimal("12")
    assert first_fill.price * (Decimal("1") + first_fill.fee_rate) <= Decimal("102")

    clock.advance(timedelta(seconds=1))
    source.set_quote(instrument, last="101.2", bid="101", ask="101.5")
    second = (await module.process_open_orders())[0]
    assert second.status is OrderStatus.FILLED
    details = await module.get_order_details(order.client_order_id)
    assert details is not None
    assert details.request.maximum_entry_unit_cost == Decimal("102")
    assert [fill.reference_price for fill in details.fills] == [
        Decimal("101"),
        Decimal("101.5"),
    ]
    assert [fill.price for fill in details.fills] == [
        Decimal("101.1212"),
        Decimal("101.6218"),
    ]
    assert all(
        fill.price * (Decimal("1") + fill.fee_rate) <= Decimal("102")
        for fill in details.fills
    )
    assert (await module.reconcile()).consistent
    await module.close()

    reopened, _ = make_module(
        instrument,
        clock,
        database_path=database_path,
        fee_rate=Decimal("0.009"),
        slippage_basis_points=Decimal("90"),
    )
    restored = await reopened.get_order_details(order.client_order_id)
    assert restored is not None
    assert restored.request.maximum_entry_unit_cost == Decimal("102")
    assert [fill.reference_price for fill in restored.fills] == [
        Decimal("101"),
        Decimal("101.5"),
    ]
    assert (await reopened.reconcile()).consistent
    await reopened.close()


@pytest.mark.asyncio
async def test_fill_timestamp_uses_persisted_parent_order_submission_time() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _source = make_module(instrument, clock)
    persisted_order = make_order(
        instrument,
        clock,
        "persisted-order-time-boundary",
    )
    assert module.store.create_order(persisted_order, clock.now_utc())
    stale_observed_at = clock.now_utc() - timedelta(seconds=1)
    caller_order = OrderRequest(
        instrument=instrument,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("1"),
        client_order_id=persisted_order.client_order_id,
        created_at=stale_observed_at,
    )
    stale_ticker = MarketTicker(
        instrument,
        stale_observed_at,
        Decimal("100"),
        Decimal("99"),
        Decimal("100"),
    )
    before = _paper_money_snapshot(module)

    with pytest.raises(
        PaperPortfolioError,
        match="outside order submission/fill time",
    ):
        module.store.apply_fill(
            caller_order,
            quantity=Decimal("1"),
            price=Decimal("100"),
            fee=Decimal("0"),
            mark_price=Decimal("100"),
            filled_at=clock.now_utc(),
            ticker=stale_ticker,
            fee_rate=Decimal("0"),
            slippage_basis_points=Decimal("0"),
        )

    assert _paper_money_snapshot(module) == before
    details = await module.get_order_details(persisted_order.client_order_id)
    assert details is not None
    assert details.result.status is OrderStatus.PENDING
    assert details.fills == ()
    await module.close()


@pytest.mark.asyncio
async def test_capped_buy_is_enforced_at_atomic_store_fill_boundary_before_mutation() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("0"),
    )
    persisted_order = make_order(
        instrument,
        clock,
        "capped-buy-store-boundary",
        maximum_entry_unit_cost=Decimal("100.099"),
    )
    assert module.store.create_order(persisted_order, clock.now_utc())
    # Simulate a fill caller that omits the cap from its in-memory request.
    # The SQLite parent order remains the source of truth.
    fill_order = make_order(instrument, clock, "capped-buy-store-boundary")
    ticker = MarketTicker(
        instrument,
        clock.now_utc(),
        Decimal("100"),
        Decimal("99"),
        Decimal("100"),
    )
    before = _paper_money_snapshot(module)

    with pytest.raises(PaperPortfolioError, match="maximum_entry_unit_cost_exceeded"):
        module.store.apply_fill(
            fill_order,
            quantity=Decimal("1"),
            price=Decimal("100"),
            fee=Decimal("0.1"),
            mark_price=Decimal("100"),
            filled_at=clock.now_utc(),
            ticker=ticker,
            fee_rate=Decimal("0.001"),
            slippage_basis_points=Decimal("0"),
        )

    assert _paper_money_snapshot(module) == before
    details = await module.get_order_details(persisted_order.client_order_id)
    assert details is not None
    assert details.result.status is OrderStatus.PENDING
    assert details.fills == ()
    await module.close()


@pytest.mark.asyncio
async def test_reconciliation_rejects_capped_buy_fill_above_persisted_parent_cap() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("0"),
    )
    source.set_quote(instrument, last="100", bid="99", ask="100")
    client_order_id = "capped-buy-reconciliation-cap-tamper"
    result = await module.submit_order(
        make_order(
            instrument,
            clock,
            client_order_id,
            maximum_entry_unit_cost=Decimal("100.2"),
        )
    )
    assert result.status is OrderStatus.FILLED
    details = await module.get_order_details(client_order_id)
    assert details is not None and len(details.fills) == 1
    fill_id = details.fills[0].fill_id

    module.store._connection.execute(
        "UPDATE paper_orders SET maximum_entry_unit_cost = ? WHERE client_order_id = ?",
        ("100.05", client_order_id),
    )

    report = await module.reconcile()

    assert not report.consistent
    assert f"maximum_entry_unit_cost_exceeded:{fill_id}" in report.issues
    await module.close()


@pytest.mark.asyncio
async def test_reconciliation_requires_quote_provenance_for_capped_buy_fills() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    source.set_quote(instrument, last="100", bid="99", ask="100")
    client_order_id = "capped-buy-reconciliation-missing-provenance"
    result = await module.submit_order(
        make_order(
            instrument,
            clock,
            client_order_id,
            maximum_entry_unit_cost=Decimal("101"),
        )
    )
    assert result.status is OrderStatus.FILLED
    details = await module.get_order_details(client_order_id)
    assert details is not None and len(details.fills) == 1
    fill_id = details.fills[0].fill_id

    module.store._connection.execute(
        """
        UPDATE paper_fills
        SET quote_observed_at = NULL, quote_bid_price = NULL,
            quote_ask_price = NULL, quote_last_price = NULL,
            reference_price = NULL, fee_rate = NULL,
            slippage_basis_points = NULL
        WHERE fill_id = ?
        """,
        (fill_id,),
    )

    report = await module.reconcile()

    assert not report.consistent
    assert f"fill_quote_provenance_missing_for_capped_order:{fill_id}" in report.issues
    await module.close()


@pytest.mark.asyncio
async def test_reduce_only_sell_is_not_subject_to_entry_unit_cost_cap() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)

    opened = await module.submit_order(make_order(instrument, clock, "cap-exempt-open"))
    assert opened.status is OrderStatus.FILLED

    source.set_quote(instrument, last="101", bid="100", ask="102")
    closed = await module.submit_order(
        make_order(
            instrument,
            clock,
            "cap-exempt-close",
            side=OrderSide.SELL,
            reduce_only=True,
        )
    )

    assert closed.status is OrderStatus.FILLED
    details = await module.get_order_details("cap-exempt-close")
    assert details is not None
    assert details.request.maximum_entry_unit_cost is None
    await module.close()


@pytest.mark.asyncio
async def test_limit_order_waits_until_crossed_then_fills_at_bounded_price() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        slippage_basis_points=Decimal("50"),
    )
    order = make_order(
        instrument,
        clock,
        "limit-buy",
        order_type=OrderType.LIMIT,
        limit_price="100",
    )

    pending = await module.submit_order(order)
    assert pending.status is OrderStatus.OPEN
    assert pending.filled_quantity == Decimal("0")

    source.set_quote(instrument, last="99", bid="98", ask="99")
    processed = await module.process_open_orders()

    assert len(processed) == 1
    assert processed[0].status is OrderStatus.FILLED
    assert processed[0].average_fill_price == Decimal("99.495")
    await module.close()


@pytest.mark.asyncio
async def test_apply_fill_preserves_partial_fill_accounting_and_ledger_records(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = str(tmp_path / "paper-fill-accounting.sqlite3")
    module, _ = make_module(
        instrument,
        clock,
        database_path=database_path,
        starting_cash=Decimal("10000"),
    )
    order = make_order(instrument, clock, "fill-accounting-characterization", quantity="2")
    assert module.store.create_order(order, clock.now_utc())

    quote_one = MarketTicker(
        instrument, clock.now_utc(), Decimal("100"), Decimal("99"), Decimal("100")
    )
    first = module.store.apply_fill(
        order,
        quantity=Decimal("0.5"),
        price=Decimal("100"),
        fee=Decimal("0.05"),
        mark_price=Decimal("100"),
        filled_at=clock.now_utc(),
        ticker=quote_one,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("0"),
    )
    assert first.result.status is OrderStatus.PARTIALLY_FILLED
    quote_two = MarketTicker(
        instrument, clock.now_utc(), Decimal("110"), Decimal("109"), Decimal("110")
    )
    second = module.store.apply_fill(
        order,
        quantity=Decimal("0.5"),
        price=Decimal("110"),
        fee=Decimal("0.055"),
        mark_price=Decimal("110"),
        filled_at=clock.now_utc(),
        ticker=quote_two,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("0"),
    )
    assert second.result.status is OrderStatus.PARTIALLY_FILLED
    await module.close()

    with sqlite3.connect(database_path) as connection:
        connection.row_factory = sqlite3.Row
        order_row = connection.execute(
            """
            SELECT status, filled_quantity, average_fill_price, fee_amount
            FROM paper_orders WHERE client_order_id = ?
            """,
            (order.client_order_id,),
        ).fetchone()
        position_row = connection.execute(
            """
            SELECT quantity, average_entry_price, realised_pnl, mark_price
            FROM paper_positions WHERE symbol = ?
            """,
            (instrument.symbol,),
        ).fetchone()
        account_row = connection.execute(
            "SELECT cash_balance FROM paper_account WHERE quote_asset = ?",
            (instrument.quote_asset,),
        ).fetchone()
        daily_row = connection.execute(
            "SELECT realised_pnl FROM paper_daily_pnl WHERE quote_asset = ?",
            (instrument.quote_asset,),
        ).fetchone()
        fill_rows = connection.execute(
            """
            SELECT quantity, price, fee_amount
            FROM paper_fills WHERE client_order_id = ? ORDER BY fill_id
            """,
            (order.client_order_id,),
        ).fetchall()
        ledger_rows = connection.execute(
            """
            SELECT asset, amount, entry_type
            FROM paper_ledger WHERE client_order_id = ? ORDER BY rowid
            """,
            (order.client_order_id,),
        ).fetchall()

    assert order_row is not None
    assert order_row["status"] == OrderStatus.PARTIALLY_FILLED.value
    assert Decimal(order_row["filled_quantity"]) == Decimal("1")
    assert Decimal(order_row["average_fill_price"]) == Decimal("105")
    assert Decimal(order_row["fee_amount"]) == Decimal("0.105")
    assert position_row is not None
    assert Decimal(position_row["quantity"]) == Decimal("1")
    assert Decimal(position_row["average_entry_price"]) == Decimal("105")
    assert Decimal(position_row["realised_pnl"]) == Decimal("0")
    assert Decimal(position_row["mark_price"]) == Decimal("110")
    assert account_row is not None
    assert Decimal(account_row["cash_balance"]) == Decimal("9894.895")
    assert daily_row is not None
    assert Decimal(daily_row["realised_pnl"]) == Decimal("-0.105")
    assert [
        (Decimal(row["quantity"]), Decimal(row["price"]), Decimal(row["fee_amount"]))
        for row in fill_rows
    ] == [
        (Decimal("0.5"), Decimal("100"), Decimal("0.05")),
        (Decimal("0.5"), Decimal("110"), Decimal("0.055")),
    ]
    assert [
        (row["asset"], Decimal(row["amount"]), row["entry_type"])
        for row in ledger_rows
    ] == [
        (instrument.quote_asset, Decimal("-50.05"), "quote_cash_flow"),
        (instrument.base_asset, Decimal("0.5"), "base_position_flow"),
        (instrument.quote_asset, Decimal("-55.055"), "quote_cash_flow"),
        (instrument.base_asset, Decimal("0.5"), "base_position_flow"),
    ]


@pytest.mark.asyncio
async def test_partial_market_fills_resume_until_order_is_complete() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.4"),
    )
    order = make_order(instrument, clock, "partial-buy", quantity="1")

    first = await module.submit_order(order)
    assert first.status is OrderStatus.PARTIALLY_FILLED
    assert first.filled_quantity == Decimal("0.4")

    second = (await module.process_open_orders())[0]
    assert second.status is OrderStatus.PARTIALLY_FILLED
    assert second.filled_quantity == Decimal("0.8")

    third = (await module.process_open_orders())[0]
    assert third.status is OrderStatus.FILLED
    assert third.filled_quantity == Decimal("1")
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    await module.close()


@pytest.mark.asyncio
async def test_paper_fill_persists_side_specific_quote_and_cost_assumptions(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    path = str(tmp_path / "fill-quote-provenance.sqlite3")
    module, source = make_module(
        instrument,
        clock,
        database_path=path,
        fee_rate=Decimal("0.002"),
        slippage_basis_points=Decimal("12"),
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    source.set_quote(instrument, last="100", bid="99", ask="101")
    first = await module.submit_order(
        make_order(instrument, clock, "quote-provenance-buy", quantity="1")
    )
    assert first.status is OrderStatus.PARTIALLY_FILLED
    first_fill = (await module.get_order_details("quote-provenance-buy")).fills[0]
    assert first_fill.quote_observed_at == clock.now_utc()
    assert first_fill.quote_bid_price == Decimal("99")
    assert first_fill.quote_ask_price == Decimal("101")
    assert first_fill.quote_last_price == Decimal("100")
    assert first_fill.reference_price == Decimal("101")
    assert first_fill.fee_rate == Decimal("0.002")
    assert first_fill.slippage_basis_points == Decimal("12")

    clock.advance(timedelta(seconds=1))
    source.set_quote(instrument, last="105", bid="104", ask="106")
    second = (await module.process_open_orders())[0]
    assert second.status is OrderStatus.FILLED
    details = await module.get_order_details("quote-provenance-buy")
    assert details is not None
    assert [fill.reference_price for fill in details.fills] == [Decimal("101"), Decimal("106")]
    assert [fill.quote_last_price for fill in details.fills] == [Decimal("100"), Decimal("105")]
    await module.close()

    reopened, _ = make_module(
        instrument,
        clock,
        database_path=path,
        fee_rate=Decimal("0.009"),
        slippage_basis_points=Decimal("90"),
    )
    restored = await reopened.get_order_details("quote-provenance-buy")
    assert restored is not None
    assert restored.fills == details.fills
    assert restored.fills[0].fee_rate == Decimal("0.002")
    assert restored.fills[0].slippage_basis_points == Decimal("12")
    listed_fills = reopened.store.list_fills("USDT")
    assert [fill.reference_price for fill in listed_fills] == [
        Decimal("101"),
        Decimal("106"),
    ]
    await reopened.close()


@pytest.mark.asyncio
async def test_buy_partial_fill_vwap_and_fees_use_each_actual_ask_not_last_price() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("100"),
        maximum_fill_quantity_per_tick=Decimal("0.4"),
    )
    source.set_quote(instrument, last="80", bid="79", ask="101")
    first = await module.submit_order(
        make_order(instrument, clock, "buy-per-fill-ask-cost", quantity="1")
    )
    assert first.status is OrderStatus.PARTIALLY_FILLED
    assert first.filled_quantity == Decimal("0.4")

    clock.advance(timedelta(seconds=1))
    source.set_quote(instrument, last="90", bid="89", ask="106")
    second = (await module.process_open_orders())[0]
    assert second.status is OrderStatus.PARTIALLY_FILLED
    assert second.filled_quantity == Decimal("0.8")

    clock.advance(timedelta(seconds=1))
    source.set_quote(instrument, last="95", bid="94", ask="111")
    third = (await module.process_open_orders())[0]
    assert third.status is OrderStatus.FILLED
    assert third.filled_quantity == Decimal("1")

    details = await module.get_order_details("buy-per-fill-ask-cost")
    assert details is not None
    assert [fill.quantity for fill in details.fills] == [
        Decimal("0.4"),
        Decimal("0.4"),
        Decimal("0.2"),
    ]
    assert [fill.reference_price for fill in details.fills] == [
        Decimal("101"),
        Decimal("106"),
        Decimal("111"),
    ]
    assert [fill.quote_last_price for fill in details.fills] == [
        Decimal("80"),
        Decimal("90"),
        Decimal("95"),
    ]
    assert [fill.price for fill in details.fills] == [
        Decimal("102.01"),
        Decimal("107.06"),
        Decimal("112.11"),
    ]
    assert [fill.fee_amount for fill in details.fills] == [
        Decimal("0.040804"),
        Decimal("0.042824"),
        Decimal("0.022422"),
    ]
    assert all(fill.quote_observed_at == fill.filled_at for fill in details.fills)
    assert details.result.average_fill_price == Decimal("106.05")
    assert details.result.fee_amount == Decimal("0.10605")
    total_quote_debit = sum(
        (fill.quantity * fill.price + fill.fee_amount for fill in details.fills),
        start=Decimal("0"),
    )
    assert total_quote_debit == Decimal("106.15605")
    assert (await module.reconcile()).consistent
    await module.close()


@pytest.mark.asyncio
async def test_reduce_only_sell_fill_persists_bid_reference_and_nullable_ask() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "quote-sell-open")
    )
    assert opened.status is OrderStatus.FILLED
    sell_quote = MarketTicker(instrument, clock.now_utc(), Decimal("100"), Decimal("99"), None)
    source.tickers[instrument.symbol] = sell_quote
    result = await module.submit_order(
        make_order(
            instrument,
            clock,
            "quote-sell-close",
            side=OrderSide.SELL,
            reduce_only=True,
        )
    )
    assert result.status is OrderStatus.FILLED
    fill = (await module.get_order_details("quote-sell-close")).fills[0]
    assert fill.quote_bid_price == Decimal("99")
    assert fill.quote_ask_price is None
    assert fill.reference_price == Decimal("99")
    await module.close()


@pytest.mark.asyncio
async def test_reconciliation_reconstructs_buy_and_sell_tick_rounded_fill_prices() -> None:
    instrument = make_instrument(price_increment=Decimal("0.1"))
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("5"),
    )
    source.set_quote(instrument, last="100", bid="99.9", ask="100.2")
    opened = await module.submit_order(
        make_order(instrument, clock, "quote-price-audit-open")
    )
    assert opened.status is OrderStatus.FILLED
    entry_fill = (await module.get_order_details("quote-price-audit-open")).fills[0]
    assert entry_fill.reference_price == Decimal("100.2")
    assert entry_fill.price == Decimal("100.3")

    source.set_quote(instrument, last="101", bid="100.2", ask="100.4")
    closed = await module.submit_order(
        make_order(
            instrument,
            clock,
            "quote-price-audit-close",
            side=OrderSide.SELL,
            reduce_only=True,
        )
    )
    assert closed.status is OrderStatus.FILLED
    exit_fill = (await module.get_order_details("quote-price-audit-close")).fills[0]
    assert exit_fill.reference_price == Decimal("100.2")
    assert exit_fill.price == Decimal("100.1")
    assert (await module.reconcile()).consistent
    await module.close()


@pytest.mark.asyncio
async def test_reconciliation_reconstructs_limit_caps_with_nullable_opposite_quotes() -> None:
    instrument = make_instrument(price_increment=Decimal("0.1"))
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("5"),
    )
    source.tickers[instrument.symbol] = MarketTicker(
        instrument,
        clock.now_utc(),
        Decimal("100"),
        None,
        Decimal("100.2"),
    )
    opened = await module.submit_order(
        make_order(
            instrument,
            clock,
            "quote-limit-audit-open",
            order_type=OrderType.LIMIT,
            limit_price="100.2",
        )
    )
    assert opened.status is OrderStatus.FILLED
    entry_fill = (await module.get_order_details("quote-limit-audit-open")).fills[0]
    assert entry_fill.quote_bid_price is None
    assert entry_fill.reference_price == Decimal("100.2")
    assert entry_fill.price == Decimal("100.2")

    source.tickers[instrument.symbol] = MarketTicker(
        instrument,
        clock.now_utc(),
        Decimal("100.5"),
        Decimal("100.2"),
        None,
    )
    closed = await module.submit_order(
        make_order(
            instrument,
            clock,
            "quote-limit-audit-close",
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            limit_price="100.2",
            reduce_only=True,
        )
    )
    assert closed.status is OrderStatus.FILLED
    exit_fill = (await module.get_order_details("quote-limit-audit-close")).fills[0]
    assert exit_fill.quote_ask_price is None
    assert exit_fill.reference_price == Decimal("100.2")
    assert exit_fill.price == Decimal("100.2")
    assert (await module.reconcile()).consistent
    await module.close()


@pytest.mark.parametrize("quote_offset_seconds", (-1, 1))
@pytest.mark.asyncio
async def test_fill_rejects_quote_outside_submission_to_fill_window_without_mutation(
    quote_offset_seconds: int,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(instrument, clock)
    order = make_order(instrument, clock, f"impossible-fill-quote-{quote_offset_seconds}")
    assert module.store.create_order(order, clock.now_utc())
    before = _paper_money_snapshot(module)
    invalid_quote = MarketTicker(
        instrument,
        clock.now_utc() + timedelta(seconds=quote_offset_seconds),
        Decimal("100"),
        Decimal("99"),
        Decimal("101"),
    )
    with pytest.raises(PaperPortfolioError, match="outside order submission/fill time"):
        module.store.apply_fill(
            order,
            Decimal("1"),
            Decimal("101"),
            Decimal("0"),
            Decimal("100"),
            clock.now_utc(),
            invalid_quote,
            Decimal("0"),
            Decimal("0"),
        )
    assert _paper_money_snapshot(module) == before
    await module.close()


@pytest.mark.asyncio
async def test_legacy_fill_quote_columns_migrate_as_null_and_remain_readable(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    path = str(tmp_path / "legacy-fill-quote.sqlite3")
    module, _ = make_module(instrument, clock, database_path=path)
    opened = await module.submit_order(
        make_order(instrument, clock, "legacy-quote-fill")
    )
    assert opened.status is OrderStatus.FILLED
    await module.close()
    with sqlite3.connect(path) as connection:
        for column in (
            "quote_observed_at",
            "quote_bid_price",
            "quote_ask_price",
            "quote_last_price",
            "reference_price",
            "fee_rate",
            "slippage_basis_points",
        ):
            connection.execute(f"ALTER TABLE paper_fills DROP COLUMN {column}")
    reopened, _ = make_module(instrument, clock, database_path=path)
    fill = (await reopened.get_order_details("legacy-quote-fill")).fills[0]
    assert fill.quote_observed_at is None
    assert fill.quote_bid_price is None and fill.quote_ask_price is None
    assert fill.quote_last_price is None and fill.reference_price is None
    assert fill.fee_rate is None and fill.slippage_basis_points is None
    assert (await reopened.reconcile()).consistent
    await reopened.close()


@pytest.mark.parametrize(
    ("column", "value"),
    (
        ("reference_price", "123"),
        ("fee_rate", "0.002"),
        ("price", "123"),
    ),
)
@pytest.mark.asyncio
async def test_reconciliation_rejects_inconsistent_fill_quote_provenance(
    column: str,
    value: str,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, f"tampered-quote-fill-{column}")
    )
    assert opened.status is OrderStatus.FILLED
    module.store._connection.execute(
        f"UPDATE paper_fills SET {column} = ? WHERE client_order_id = ?",
        (value, f"tampered-quote-fill-{column}"),
    )
    report = await module.reconcile()
    assert not report.consistent
    assert any(issue.startswith("fill_quote_provenance_invalid:") for issue in report.issues)
    await module.close()


@pytest.mark.parametrize("legacy_provenance", (False, True), ids=("new-fill", "legacy-fill"))
@pytest.mark.asyncio
async def test_reconciliation_rejects_fill_side_mismatch_even_with_zero_spread(
    legacy_provenance: bool,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("0"),
    )
    source.set_quote(instrument, last="100", bid="100", ask="100")
    client_order_id = f"zero-spread-side-audit-{legacy_provenance}"
    opened = await module.submit_order(
        make_order(instrument, clock, client_order_id, side=OrderSide.BUY)
    )
    assert opened.status is OrderStatus.FILLED
    fill_row = module.store._connection.execute(
        "SELECT fill_id FROM paper_fills WHERE client_order_id = ?",
        (client_order_id,),
    ).fetchone()
    assert fill_row is not None
    fill_id = int(fill_row["fill_id"])

    if legacy_provenance:
        module.store._connection.execute(
            """
            UPDATE paper_fills
            SET side = ?, quote_observed_at = NULL, quote_bid_price = NULL,
                quote_ask_price = NULL, quote_last_price = NULL,
                reference_price = NULL, fee_rate = NULL,
                slippage_basis_points = NULL
            WHERE fill_id = ?
            """,
            (OrderSide.SELL.value, fill_id),
        )
    else:
        module.store._connection.execute(
            "UPDATE paper_fills SET side = ? WHERE fill_id = ?",
            (OrderSide.SELL.value, fill_id),
        )

    report = await module.reconcile()

    assert not report.consistent
    assert f"fill_side_order_side_mismatch:{fill_id}" in report.issues
    if legacy_provenance:
        assert not any(
            issue.startswith("fill_quote_provenance_") for issue in report.issues
        )
    await module.close()

@pytest.mark.asyncio
async def test_partial_market_order_rechecks_remaining_risk_at_the_fill_quote() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        risk_limits=make_limits(maximum_order_notional=Decimal("100")),
    )
    order = make_order(instrument, clock, "partial-risk-fill-quote", quantity="1")
    assert module.store.create_order(order, clock.now_utc())
    module.store.apply_fill(
        order,
        quantity=Decimal("0.4"),
        price=Decimal("100"),
        fee=Decimal("0"),
        mark_price=Decimal("100"),
        filled_at=clock.now_utc(),
        ticker=MarketTicker(
            instrument,
            clock.now_utc(),
            Decimal("100"),
            Decimal("99"),
            Decimal("100"),
        ),
        fee_rate=Decimal("0"),
        slippage_basis_points=Decimal("0"),
    )
    fill_quote = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("199"),
        bid_price=Decimal("199"),
        ask_price=Decimal("200"),
    )
    snapshot_quote = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("100"),
    )
    source.queue_tickers(fill_quote, snapshot_quote)

    results = await module.process_open_orders()

    assert len(results) == 1
    assert results[0].status is OrderStatus.CANCELLED
    assert results[0].filled_quantity == Decimal("0.4")
    details = await module.get_order_details(order.client_order_id)
    assert details is not None
    assert "maximum_order_notional_exceeded" in details.rejection_reasons
    assert source.ticker_request_count == 2
    await module.close()


@pytest.mark.asyncio
async def test_reduce_only_close_realises_pnl_and_cannot_reverse_position() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "open-long", quantity="2")
    )
    assert opened.status is OrderStatus.FILLED

    source.set_quote(instrument, last="110", bid="109", ask="111")
    closed = await module.close_position(instrument, "close-long")

    assert closed.status is OrderStatus.FILLED
    assert closed.filled_quantity == Decimal("2")
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("0")
    assert position.average_entry_price == Decimal("0")
    assert position.realised_pnl == Decimal("16")

    too_much = await module.submit_order(
        make_order(
            instrument,
            clock,
            "oversized-reduce",
            side=OrderSide.SELL,
            quantity="1",
            reduce_only=True,
        )
    )
    assert too_much.status is OrderStatus.REJECTED
    details = await module.get_order_details("oversized-reduce")
    assert details is not None
    assert "reduce_only_order_without_existing_position" in details.rejection_reasons
    await module.close()


@pytest.mark.asyncio
async def test_paper_execution_rejects_sell_entries_even_with_legacy_short_flag() -> None:
    instrument = make_instrument(legacy_supports_short=True)
    clock = FakeClock()
    module, _ = make_module(instrument, clock)

    result = await module.submit_order(
        make_order(instrument, clock, "unsupported-short", side=OrderSide.SELL)
    )

    assert result.status is OrderStatus.REJECTED
    details = await module.get_order_details("unsupported-short")
    assert details is not None
    assert details.rejection_reasons == ("paper_short_entries_not_supported",)

    cover_attempt = await module.submit_order(
        make_order(
            instrument,
            clock,
            "unsupported-short-cover",
            side=OrderSide.BUY,
            reduce_only=True,
        )
    )
    assert cover_attempt.status is OrderStatus.REJECTED
    cover_details = await module.get_order_details("unsupported-short-cover")
    assert cover_details is not None
    assert cover_details.rejection_reasons == ("paper_short_covers_not_supported",)
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    # The enum remains parseable for legacy records, but this execution path
    # cannot create a SHORT direction or a negative paper position.
    assert TradeDirection("short") is TradeDirection.SHORT
    await module.close()


@pytest.mark.asyncio
async def test_legacy_negative_position_rows_remain_readable_but_not_tradeable(tmp_path) -> None:
    database_path = str(tmp_path / "legacy-paper.sqlite3")
    instrument = make_instrument(legacy_supports_short=True)
    clock = FakeClock()
    module, _ = make_module(instrument, clock, database_path=database_path)
    opened = await module.submit_order(
        make_order(instrument, clock, "legacy-row-seed")
    )
    assert opened.status is OrderStatus.FILLED
    await module.close()

    # Model an existing database row written by the pre-C3 signed-position
    # schema. The column and row are preserved; only new trading is disabled.
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "UPDATE paper_positions SET quantity = '-1', reserved_margin = '101', "
            "supports_short = 1 WHERE symbol = ?",
            (instrument.symbol,),
        )
        connection.execute(
            "UPDATE paper_account SET reserved_margin = '101' WHERE quote_asset = 'USDT'"
        )

    reopened, _ = make_module(instrument, clock, database_path=database_path)
    legacy_position = await reopened.get_position(instrument)
    assert legacy_position.quantity == Decimal("-1")
    assert legacy_position.instrument.supports_short is True
    assert reopened.store.list_positions("USDT")[0].quantity == Decimal("-1")
    legacy_order = reopened.store.get_order_details("legacy-row-seed")
    assert legacy_order is not None
    assert legacy_order.request.instrument.supports_short is True

    with pytest.raises(PaperPortfolioError, match="long Spot position"):
        await reopened.set_exit_plan(
            instrument,
            stop_loss_price=Decimal("95"),
        )
    with pytest.raises(PaperPortfolioError, match="read-only"):
        await reopened.close_position(instrument, "legacy-short-close")
    assert len(reopened.store.list_orders()) == 1
    await reopened.close()


@pytest.mark.asyncio
async def test_process_open_orders_cancels_legacy_non_reduce_only_sell_entries() -> None:
    instrument = make_instrument(legacy_supports_short=True)
    clock = FakeClock()
    module, _ = make_module(instrument, clock)
    legacy_order = make_order(
        instrument,
        clock,
        "legacy-resting-short",
        side=OrderSide.SELL,
        order_type=OrderType.LIMIT,
        limit_price="105",
    )
    legacy_cover = make_order(
        instrument,
        clock,
        "legacy-resting-short-cover",
        side=OrderSide.BUY,
        reduce_only=True,
    )
    assert module.store.create_order(legacy_order, clock.now_utc()) is True
    assert module.store.create_order(legacy_cover, clock.now_utc()) is True

    results = await module.process_open_orders()
    by_id = {result.client_order_id: result for result in results}

    assert set(by_id) == {"legacy-resting-short", "legacy-resting-short-cover"}
    assert by_id["legacy-resting-short"].status is OrderStatus.CANCELLED
    assert by_id["legacy-resting-short-cover"].status is OrderStatus.CANCELLED
    details = await module.get_order_details("legacy-resting-short")
    assert details is not None
    assert details.rejection_reasons == ("paper_short_entries_not_supported",)
    cover_details = await module.get_order_details("legacy-resting-short-cover")
    assert cover_details is not None
    assert cover_details.rejection_reasons == ("paper_short_covers_not_supported",)
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    await module.close()


@pytest.mark.asyncio
async def test_cancel_limit_order_and_reject_unknown_order() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(instrument, clock)

    opened = await module.submit_order(
        make_order(
            instrument,
            clock,
            "cancel-me",
            order_type=OrderType.LIMIT,
            limit_price="90",
        )
    )
    assert opened.status is OrderStatus.OPEN
    cancelled = await module.cancel_order("cancel-me")
    assert cancelled.status is OrderStatus.CANCELLED

    with pytest.raises(PaperOrderNotFoundError):
        await module.cancel_order("missing")
    await module.close()


@pytest.mark.asyncio
async def test_emergency_halt_cancels_open_orders_and_persists_until_resumed() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(instrument, clock)
    pending = await module.submit_order(
        make_order(
            instrument,
            clock,
            "halt-pending",
            order_type=OrderType.LIMIT,
            limit_price="90",
        )
    )
    assert pending.status is OrderStatus.OPEN

    cancelled = await module.halt()
    assert len(cancelled) == 1
    assert cancelled[0].status is OrderStatus.CANCELLED
    rejected = await module.submit_order(
        make_order(instrument, clock, "while-halted")
    )
    assert rejected.status is OrderStatus.REJECTED

    await module.resume()
    accepted = await module.submit_order(
        make_order(instrument, clock, "after-resume")
    )
    assert accepted.status is OrderStatus.FILLED
    await module.close()


@pytest.mark.asyncio
async def test_paper_ledger_and_positions_survive_module_restart(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    path = str(tmp_path / "paper.sqlite3")
    first, _ = make_module(instrument, clock, database_path=path)
    result = await first.submit_order(make_order(instrument, clock, "persisted"))
    assert result.status is OrderStatus.FILLED
    before = await first.get_portfolio_snapshot()
    await first.close()

    second, _ = make_module(instrument, clock, database_path=path)
    position = await second.get_position(instrument)
    after = await second.get_portfolio_snapshot()
    restored_order = await second.get_order("persisted")

    assert restored_order is not None
    assert restored_order.status is OrderStatus.FILLED
    assert position.quantity == Decimal("1")
    assert after.cash_balance == before.cash_balance
    assert after.equity == before.equity
    await second.close()


@pytest.mark.asyncio
async def test_open_order_expires_after_configured_ttl() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(
        instrument,
        clock,
        order_expiry_seconds=30,
    )
    opened = await module.submit_order(
        make_order(
            instrument,
            clock,
            "expires",
            order_type=OrderType.LIMIT,
            limit_price="90",
        )
    )
    assert opened.status is OrderStatus.OPEN

    clock.advance(timedelta(seconds=31))
    expired = (await module.process_open_orders())[0]
    assert expired.status is OrderStatus.EXPIRED
    await module.close()


@pytest.mark.asyncio
async def test_stale_ticker_rejects_submission_before_risk_approval() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    source.set_quote(
        instrument,
        observed_at=clock.now_utc() - timedelta(seconds=60),
    )

    result = await module.submit_order(make_order(instrument, clock, "stale-price"))

    assert result.status is OrderStatus.REJECTED
    details = await module.get_order_details("stale-price")
    assert details is not None
    assert details.rejection_reasons[0].startswith("market_ticker_unavailable")
    await module.close()


@pytest.mark.asyncio
async def test_quote_asset_mismatch_is_fail_closed() -> None:
    instrument = make_instrument()
    other = Instrument(
        exchange_id="fixture",
        symbol="BTC/USD",
        base_asset="BTC",
        quote_asset="USD",
        market_type="crypto",
        product_type="spot",
    )
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    source.set_quote(other)

    result = await module.submit_order(make_order(other, clock, "wrong-quote"))

    assert result.status is OrderStatus.REJECTED
    details = await module.get_order_details("wrong-quote")
    assert details is not None
    assert details.rejection_reasons == ("paper_quote_asset_not_supported",)
    await module.close()


def test_paper_execution_config_rejects_invalid_fees_and_slippage() -> None:
    with pytest.raises(ValueError, match="maximum_order_quantity"):
        PaperExecutionConfig(maximum_order_quantity=Decimal("0"))
    with pytest.raises(ValueError, match="maximum_order_quantity"):
        PaperExecutionConfig(maximum_order_quantity=HARD_MAXIMUM_ORDER_QUANTITY + Decimal("1"))
    with pytest.raises(ValueError, match="fee_rate"):
        PaperExecutionConfig(fee_rate=Decimal("0.1"))
    with pytest.raises(ValueError, match="slippage"):
        PaperExecutionConfig(slippage_basis_points=Decimal("10000"))


@pytest.mark.asyncio
async def test_model_attribution_columns_migrate_existing_paper_ledger_additively(
    tmp_path,
) -> None:
    path = str(tmp_path / "legacy-paper-ledger.sqlite3")
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE paper_orders (
                client_order_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE paper_positions (
                instrument_key TEXT PRIMARY KEY,
                quantity TEXT NOT NULL
            );
            """
        )
        connection.execute(
            "INSERT INTO paper_orders (client_order_id, status, created_at) "
            "VALUES (?, ?, ?)",
            ("legacy-capless-order", "PENDING", "2026-12-10T12:00:00+00:00"),
        )

    module, _ = make_module(make_instrument(), FakeClock(), database_path=path)
    try:
        order_columns = {
            row["name"] for row in module.store._connection.execute(
                "PRAGMA table_info(paper_orders)"
            )
        }
        position_columns = {
            row["name"] for row in module.store._connection.execute(
                "PRAGMA table_info(paper_positions)"
            )
        }
        expected_order_columns = {
            "model_id",
            "model_version",
            "model_registry_status",
            "maximum_entry_unit_cost",
            "is_protective_exit",
        }
        expected_position_columns = {
            "model_id",
            "model_version",
            "model_registry_status",
        }
        assert expected_order_columns.issubset(order_columns)
        assert expected_position_columns.issubset(position_columns)
        legacy_cap = module.store._connection.execute(
            "SELECT maximum_entry_unit_cost FROM paper_orders "
            "WHERE client_order_id = ?",
            ("legacy-capless-order",),
        ).fetchone()
        assert legacy_cap is not None
        assert legacy_cap["maximum_entry_unit_cost"] is None
        legacy_provenance = module.store._connection.execute(
            "SELECT is_protective_exit FROM paper_orders "
            "WHERE client_order_id = ?",
            ("legacy-capless-order",),
        ).fetchone()
        assert legacy_provenance is not None
        assert legacy_provenance["is_protective_exit"] == 0
    finally:
        await module.close()


@pytest.mark.asyncio
async def test_paper_store_account_order_schema_contract_is_preserved() -> None:
    module, _ = make_module(make_instrument(), FakeClock())
    try:
        connection = module.store._connection

        def columns(table: str) -> tuple[str, ...]:
            return tuple(
                str(row["name"])
                for row in connection.execute(f"PRAGMA table_info({table})")
            )

        assert columns("paper_account") == (
            "quote_asset",
            "cash_balance",
            "reserved_margin",
            "peak_equity",
            "created_at",
            "updated_at",
        )
        assert columns("paper_account_baseline") == (
            "quote_asset",
            "initial_cash",
        )
        assert columns("paper_orders") == (
            "client_order_id",
            "instrument_key",
            "exchange_id",
            "market_type",
            "product_type",
            "symbol",
            "base_asset",
            "quote_asset",
            "supports_long",
            "supports_short",
            "is_active",
            "min_quantity",
            "min_notional",
            "price_increment",
            "quantity_increment",
            "side",
            "order_type",
            "quantity",
            "limit_price",
            "reduce_only",
            "status",
            "filled_quantity",
            "average_fill_price",
            "fee_amount",
            "fee_currency",
            "rejection_reasons",
            "created_at",
            "updated_at",
            "model_id",
            "model_version",
            "model_registry_status",
            "maximum_entry_unit_cost",
            "is_protective_exit",
        )
        order_indexes = {
            str(row["name"])
            for row in connection.execute("PRAGMA index_list(paper_orders)")
        }
        assert "idx_paper_orders_status" in order_indexes
    finally:
        await module.close()


@pytest.mark.asyncio
async def test_model_identity_persists_from_entry_order_to_open_and_closed_position(
    tmp_path,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    path = str(tmp_path / "paper-model-attribution.sqlite3")
    module, _ = make_module(instrument, clock, database_path=path)
    opening = make_order(
        instrument,
        clock,
        "model-attributed-entry",
        model_id="surge-model-8h",
        model_version="20261215T144648077819Z",
        model_registry_status="candidate",
    )

    opened = await module.submit_order(opening)
    assert opened.status is OrderStatus.FILLED
    details = await module.get_order_details("model-attributed-entry")
    assert details is not None
    assert details.request.model_id == "surge-model-8h"
    assert details.request.model_version == "20261215T144648077819Z"
    assert details.request.model_registry_status == "candidate"
    assert details.fills[0].model_id == "surge-model-8h"
    assert details.fills[0].model_registry_status == "candidate"

    position = await module.get_position(instrument)
    assert position.model_id == "surge-model-8h"
    assert position.model_version == "20261215T144648077819Z"
    assert position.model_registry_status == "candidate"
    open_snapshot = module.get_dashboard_snapshot()
    assert open_snapshot.open_positions[0].model_id == "surge-model-8h"

    # The store is restarted between entry and exit to exercise SQLite persistence.
    await module.close()
    module, _ = make_module(instrument, clock, database_path=path)
    persisted = await module.get_position(instrument)
    assert persisted.model_id == "surge-model-8h"
    assert persisted.model_version == "20261215T144648077819Z"
    assert persisted.model_registry_status == "candidate"

    closed = await module.close_position(instrument, "model-attributed-exit")
    assert closed.status is OrderStatus.FILLED
    close_snapshot = module.get_dashboard_snapshot()
    assert close_snapshot.open_positions == ()
    assert close_snapshot.closed_positions[0].model_id == "surge-model-8h"
    assert close_snapshot.closed_positions[0].model_version == "20261215T144648077819Z"
    assert close_snapshot.closed_positions[0].model_registry_status == "candidate"
    assert await module.get_order_details("model-attributed-exit") is not None
    await module.close()


def test_order_request_rejects_incomplete_model_attribution() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    with pytest.raises(ValueError, match="model_version"):
        make_order(
            instrument,
            clock,
            "incomplete-model-attribution",
            model_id="some-model",
        )




@pytest.mark.asyncio
async def test_stale_protective_quote_at_trigger_is_deferred_and_counted(
    monkeypatch,
    caplog,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(make_order(instrument, clock, "stale-trigger-open"))
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))
    source.set_quote(instrument, last="95", bid="94", ask="96")

    original_get_ticker = source.get_ticker
    calls = 0

    async def return_stale_executable_quote(requested: Instrument) -> MarketTicker:
        nonlocal calls
        calls += 1
        if calls == 2:
            return MarketTicker(
                instrument=requested,
                observed_at=clock.now_utc() - timedelta(seconds=11),
                last_price=Decimal("95"),
                bid_price=Decimal("94"),
                ask_price=Decimal("96"),
            )
        return await original_get_ticker(requested)

    monkeypatch.setattr(source, "get_ticker", return_stale_executable_quote)
    caplog.set_level("WARNING", logger="crypto_trader.trading_execution")

    assert await module.process_protective_exits(advance_open_orders=False) == tuple()

    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.deferred_reason == "protective_exit_executable_price_unavailable"
    assert plan.deferred_trigger == "stop-loss"
    assert plan.consecutive_quote_unavailable_count == 1
    assert (await module.get_position(instrument)).quantity == Decimal("1")
    assert any("consecutive failures=1" in record.message for record in caplog.records)
    await module.close()


@pytest.mark.asyncio
async def test_missing_bid_at_protective_trigger_persists_failure_streak_and_bounds_logs(
    tmp_path,
    caplog,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = str(tmp_path / "missing-bid-protective-monitor.sqlite3")
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "missing-trigger-bid-open")
    )
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))
    before = _paper_money_snapshot(module)
    caplog.set_level("INFO", logger="crypto_trader.trading_execution")

    source.set_quote(instrument, last="95", bid=None, ask="96")
    assert await module.process_protective_exits() == tuple()
    first_plan = await module.get_exit_plan(instrument)
    assert first_plan is not None
    assert first_plan.consecutive_quote_unavailable_count == 1
    assert first_plan.deferred_trigger == "stop-loss"
    assert first_plan.deferred_price_basis == "executable_quote_unavailable"
    assert _paper_money_snapshot(module) == before
    assert (await module.get_position(instrument)).mark_price == Decimal("100")
    await module.close()

    # The failure streak and latched protective trigger survive process restart.
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
    )
    restored = await module.get_exit_plan(instrument)
    assert restored is not None
    assert restored.consecutive_quote_unavailable_count == 1
    assert restored.deferred_trigger == "stop-loss"

    for expected_count in (2, 3, 4):
        clock.advance(timedelta(seconds=1))
        source.set_quote(instrument, last="95", bid=None, ask="96")
        assert await module.process_protective_exits() == tuple()
        plan = await module.get_exit_plan(instrument)
        assert plan is not None
        assert plan.consecutive_quote_unavailable_count == expected_count
        assert plan.deferred_trigger == "stop-loss"
        assert _paper_money_snapshot(module) == before
        assert (await module.get_position(instrument)).mark_price == Decimal("100")

    assert module.store.protective_monitor_entries_halted(3)
    rejected = await module.submit_order(
        make_order(instrument, clock, "entry-blocked-by-missing-protective-bid")
    )
    assert rejected.status is OrderStatus.REJECTED
    rejection = await module.get_order_details(
        "entry-blocked-by-missing-protective-bid"
    )
    assert rejection is not None
    assert "protective_monitor_quote_unavailable_halt" in rejection.rejection_reasons

    assert sum(
        "Protective quote outage started" in record.message
        for record in caplog.records
    ) == 1
    assert sum(
        "new risk-increasing entries are halted" in record.message
        for record in caplog.records
    ) == 1

    # A new valid executable bid clears the streak and services the latched exit.
    clock.advance(timedelta(seconds=1))
    source.set_quote(instrument, last="95", bid="94", ask="96")
    exits = await module.process_protective_exits()
    assert len(exits) == 1
    assert exits[0].status is OrderStatus.FILLED
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    assert await module.get_exit_plan(instrument) is None
    assert not module.store.protective_monitor_entries_halted(3)
    assert sum("Protective quote recovered" in record.message for record in caplog.records) == 1
    assert module.reconciliation_report().consistent
    await module.close()


@pytest.mark.asyncio
async def test_three_quote_failures_halt_new_entries_until_recovery(caplog) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(make_order(instrument, clock, "quote-halt-open"))
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))
    other_instrument = Instrument(
        exchange_id="fixture",
        symbol="ETH/USDT",
        base_asset="ETH",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
    )
    source.set_quote(other_instrument)
    resting = await module.submit_order(
        make_order(
            other_instrument,
            clock,
            "unprotected-resting-entry",
            order_type=OrderType.LIMIT,
            limit_price="90",
        )
    )
    assert resting.status is OrderStatus.OPEN
    caplog.set_level("WARNING", logger="crypto_trader.trading_execution")

    stale_at = clock.now_utc() - timedelta(seconds=11)
    for expected_count in (1, 2, 3):
        source.set_quote(
            instrument,
            last="100",
            bid="99",
            ask="101",
            observed_at=stale_at,
        )
        assert await module.process_protective_exits(advance_open_orders=False) == tuple()
        plan = await module.get_exit_plan(instrument)
        assert plan is not None
        assert plan.consecutive_quote_unavailable_count == expected_count
        assert (await module.get_position(instrument)).quantity == Decimal("1")

    assert module.store.protective_monitor_entries_halted(3)
    rejected = await module.submit_order(
        make_order(instrument, clock, "entry-blocked-by-protective-monitor")
    )
    assert rejected.status is OrderStatus.REJECTED
    details = await module.get_order_details("entry-blocked-by-protective-monitor")
    assert details is not None
    assert "protective_monitor_quote_unavailable_halt" in details.rejection_reasons
    assert sum(
        "Protective quote outage started" in record.message
        for record in caplog.records
    ) == 1
    assert sum(
        "new risk-increasing entries are halted" in record.message
        for record in caplog.records
    ) == 1
    cancelled_entry = await module.get_order_details("unprotected-resting-entry")
    assert cancelled_entry is not None
    assert cancelled_entry.result.status is OrderStatus.CANCELLED
    assert (
        "protective_monitor_quote_unavailable_halt"
        in cancelled_entry.rejection_reasons
    )

    # A fresh, valid quote resets the streak; the protected position is not
    # triggered at this price, so new entries can safely resume.
    source.set_quote(instrument, last="100", bid="99", ask="101")
    assert await module.process_protective_exits(advance_open_orders=False) == tuple()
    recovered = await module.get_exit_plan(instrument)
    assert recovered is not None
    assert recovered.consecutive_quote_unavailable_count == 0
    assert not module.store.protective_monitor_entries_halted(3)
    resumed_entry = await module.submit_order(
        make_order(instrument, clock, "entry-after-protective-monitor-recovery")
    )
    assert resumed_entry.status is OrderStatus.FILLED
    await module.close()




@pytest.mark.asyncio
async def test_monitor_entry_halt_does_not_block_reduce_only_exits() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(make_order(instrument, clock, "halt-reduce-open"))
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))

    stale_at = clock.now_utc() - timedelta(seconds=11)
    for _ in range(3):
        source.set_quote(instrument, last="100", bid="99", ask="101", observed_at=stale_at)
        assert await module.process_protective_exits(advance_open_orders=False) == tuple()

    assert module.store.protective_monitor_entries_halted(3)
    exit_order = make_order(
        instrument,
        clock,
        "reduce-only-during-monitor-halt",
        side=OrderSide.SELL,
        quantity="0.5",
        reduce_only=True,
    )
    # Refresh the underlying source for the independent portfolio-risk snapshot.
    # Do not run the monitor: its persisted failure streak must remain at threshold.
    source.set_quote(instrument, last="100", bid="99", ask="101")
    assert module.store.protective_monitor_entries_halted(3)

    result = await module.submit_order(exit_order)

    assert result.status is OrderStatus.FILLED
    assert (await module.get_position(instrument)).quantity == Decimal("0.5")
    remaining_plan = await module.get_exit_plan(instrument)
    assert remaining_plan is not None
    assert remaining_plan.quantity == Decimal("0.5")
    assert module.store.protective_monitor_entries_halted(3)
    await module.close()


@pytest.mark.asyncio
async def test_limit_execution_price_rejects_missing_limit_without_assertion() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    order = make_order(
        instrument,
        clock,
        "missing-limit-price",
        order_type=OrderType.LIMIT,
        limit_price="100",
    )
    # Simulate corrupted in-memory state that the domain constructor normally rejects.
    object.__setattr__(order, "limit_price", None)

    with pytest.raises(PaperPortfolioError, match="requires a limit price"):
        module._execution_price(order, source.tickers[instrument.symbol])

    await module.close()


@pytest.mark.asyncio
async def test_long_stop_loss_triggers_reduce_only_market_exit() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(make_order(instrument, clock, "stop-open"))
    assert opened.status is OrderStatus.FILLED

    plan = await module.set_exit_plan(
        instrument,
        stop_loss_price=Decimal("96"),
    )
    assert plan.quantity == Decimal("1")

    source.set_quote(instrument, last="95", bid="94", ask="96")
    results = await module.process_protective_exits()

    assert len(results) == 1
    assert results[0].status is OrderStatus.FILLED
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("0")
    assert position.realised_pnl == Decimal("-7")
    assert await module.get_exit_plan(instrument) is None
    await module.close()


@pytest.mark.asyncio
async def test_long_take_profit_triggers_reduce_only_market_exit() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    await module.submit_order(make_order(instrument, clock, "target-open"))
    await module.set_exit_plan(
        instrument,
        take_profit_price=Decimal("105"),
    )

    source.set_quote(instrument, last="110", bid="109", ask="111")
    results = await module.process_protective_exits()

    assert len(results) == 1
    assert results[0].status is OrderStatus.FILLED
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("0")
    assert position.realised_pnl == Decimal("8")
    await module.close()


@pytest.mark.asyncio
async def test_protective_exit_waits_for_trigger_and_validates_direction() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    await module.submit_order(make_order(instrument, clock, "plan-open"))

    with pytest.raises(ValueError, match="below average entry"):
        await module.set_exit_plan(
            instrument,
            stop_loss_price=Decimal("110"),
        )

    await module.set_exit_plan(
        instrument,
        stop_loss_price=Decimal("96"),
    )
    source.set_quote(instrument, last="100", bid="99", ask="101")
    assert await module.process_protective_exits() == tuple()
    assert await module.get_exit_plan(instrument) is not None
    await module.close()


@pytest.mark.asyncio
async def test_deferred_exit_does_not_reuse_another_instruments_quote_basis(monkeypatch) -> None:
    btc = make_instrument()
    eth = Instrument(
        exchange_id="fixture",
        symbol="ETH/USDT",
        base_asset="ETH",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
    )
    clock = FakeClock()
    module, source = make_module(btc, clock)
    source.set_quote(eth, last="100", bid="99", ask="101")

    btc_open = await module.submit_order(make_order(btc, clock, "basis-btc-open"))
    assert btc_open.status is OrderStatus.FILLED
    eth_open = await module.submit_order(make_order(eth, clock, "basis-eth-open"))
    assert eth_open.status is OrderStatus.FILLED
    await module.set_exit_plan(btc, stop_loss_price=Decimal("96"))
    await module.set_exit_plan(eth, stop_loss_price=Decimal("96"))

    # Plans are visited in instrument_key order. The first (BTC) fresh quote
    # will fail on the post-cancellation read. The last (ETH) initial quote has
    # no bid, so stale variable reuse would mislabel BTC as last-trade based.
    plans = module.store.list_exit_plans()
    assert len(plans) == 2
    failing_instrument = plans[0].instrument
    stale_instrument = plans[-1].instrument
    source.set_quote(
        failing_instrument,
        last="95",
        bid="94",
        ask="96",
    )
    source.tickers[stale_instrument.symbol] = MarketTicker(
        instrument=stale_instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("95"),
        bid_price=None,
        ask_price=Decimal("96"),
    )

    original_get_ticker = source.get_ticker
    calls: dict[str, int] = {}
    fresh_quote_failed = False

    async def fail_second_read_for_first_plan(instrument: Instrument) -> MarketTicker:
        nonlocal fresh_quote_failed
        count = calls.get(instrument.symbol, 0) + 1
        calls[instrument.symbol] = count
        if instrument == failing_instrument and count == 2:
            fresh_quote_failed = True
            raise RuntimeError("fresh quote unavailable")
        return await original_get_ticker(instrument)

    monkeypatch.setattr(source, "get_ticker", fail_second_read_for_first_plan)

    # This case isolates protective-plan evaluation from the unrelated open-order
    # advancement pass; the targeted second quote request must fail.
    results = await module.process_protective_exits(advance_open_orders=False)

    assert all(result.client_order_id != "basis-btc-open" for result in results)
    deferred = await module.get_exit_plan(failing_instrument)
    assert deferred is not None
    assert deferred.deferred_reason == "protective_exit_executable_price_unavailable"
    assert deferred.deferred_trigger == "stop-loss"
    assert deferred.deferred_side is OrderSide.SELL
    assert deferred.deferred_price_basis == "executable_quote_unavailable"
    assert deferred.deferred_executable_price is None
    assert deferred.consecutive_quote_unavailable_count == 1
    assert fresh_quote_failed
    assert calls[failing_instrument.symbol] >= 2
    assert (await module.get_position(failing_instrument)).quantity == Decimal("1")
    await module.close()


@pytest.mark.asyncio
async def test_protective_exit_below_minimum_is_deferred_persisted_and_resumed(
    tmp_path,
) -> None:
    instrument = make_instrument(min_notional=Decimal("95"))
    clock = FakeClock()
    database_path = tmp_path / "deferred-protective-exit.sqlite3"
    module, source = make_module(
        instrument,
        clock,
        database_path=str(database_path),
        slippage_basis_points=Decimal("200"),
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "deferred-long-open", quantity="2")
    )
    while opened.status is OrderStatus.PARTIALLY_FILLED:
        opened = (await module.process_open_orders())[0]
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(
        instrument,
        quantity=Decimal("1"),
        stop_loss_price=Decimal("100"),
    )

    # The BUY-side entry was valid at its entry price. When the long stop
    # triggers, the bid after 200 bps adverse slippage is below min_notional.
    source.set_quote(instrument, last="99", bid="95", ask="99.5")
    assert await module.process_protective_exits() == tuple()
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.quantity == Decimal("1")
    assert plan.deferred_reason == "minimum_order_notional_not_met"
    assert plan.deferred_trigger == "stop-loss"
    assert plan.deferred_side is OrderSide.SELL
    assert plan.deferred_price_basis == "best_bid_after_slippage"
    assert plan.deferred_executable_price == Decimal("93.10")
    assert plan.deferred_min_notional == Decimal("95")
    assert plan.deferred_checked_at == clock.now_utc()
    assert len(module.store.list_orders()) == 1
    assert (await module.get_position(instrument)).quantity == Decimal("2")

    # Repeated monitor polls while still below minimum must not create orders.
    clock.advance(timedelta(seconds=5))
    assert await module.process_protective_exits() == tuple()
    assert len(module.store.list_orders()) == 1
    assert (await module.reconcile()).consistent

    # The deferred trigger and evidence survive a store/module restart.
    await module.close()
    module, source = make_module(
        instrument,
        clock,
        database_path=str(database_path),
        slippage_basis_points=Decimal("200"),
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    persisted = await module.get_exit_plan(instrument)
    assert persisted is not None
    assert persisted.deferred_trigger == "stop-loss"
    assert persisted.deferred_executable_price == Decimal("93.10")
    assert persisted.quantity == Decimal("1")

    source.set_quote(instrument, last="99", bid="95", ask="99.5")
    assert await module.process_protective_exits() == tuple()
    assert len(module.store.list_orders()) == 1

    source.set_quote(instrument, last="102", bid="97", ask="103")
    resumed = await module.process_protective_exits()
    assert len(resumed) == 1
    assert resumed[0].status is OrderStatus.PARTIALLY_FILLED
    assert resumed[0].average_fill_price == Decimal("95.06")
    assert (await module.get_position(instrument)).quantity == Decimal("1.5")
    remaining_plan = await module.get_exit_plan(instrument)
    assert remaining_plan is not None
    assert remaining_plan.quantity == Decimal("0.5")

    # The next partial fill consumes only the remaining protected tranche and
    # removes the plan, leaving the unprotected unit untouched.
    clock.advance(timedelta(seconds=1))
    source.set_quote(instrument, last="102", bid="97", ask="103")
    completed = await module.process_protective_exits()
    assert len(completed) == 1
    assert completed[0].status is OrderStatus.FILLED
    assert completed[0].average_fill_price == Decimal("95.06")
    assert (await module.get_position(instrument)).quantity == Decimal("1")
    assert await module.get_exit_plan(instrument) is None
    assert len(module.store.list_orders()) == 2
    assert (await module.reconcile()).consistent
    await module.close()


@pytest.mark.asyncio
async def test_deferred_exit_columns_are_added_to_existing_paper_store(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = tmp_path / "legacy-exit-plan-schema.sqlite3"
    module, _source = make_module(
        instrument,
        clock,
        database_path=str(database_path),
    )
    deferred_columns = (
        "consecutive_quote_unavailable_count",
        "deferred_reason",
        "deferred_trigger",
        "deferred_side",
        "deferred_price_basis",
        "deferred_executable_price",
        "deferred_min_notional",
        "deferred_checked_at",
    )
    for name in deferred_columns:
        module.store._connection.execute(
            f"ALTER TABLE paper_exit_plans DROP COLUMN {name}"
        )
    module.store._connection.commit()
    await module.close()

    reopened, _source = make_module(
        instrument,
        clock,
        database_path=str(database_path),
    )
    columns = {
        str(row["name"])
        for row in reopened.store._connection.execute(
            "PRAGMA table_info(paper_exit_plans)"
        )
    }
    assert set(deferred_columns).issubset(columns)
    await reopened.close()


@pytest.mark.asyncio
async def test_partial_protective_exit_resumes_until_position_is_closed() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "partial-exit-open", quantity="1")
    )
    assert opened.status is OrderStatus.PARTIALLY_FILLED
    opened = (await module.process_open_orders())[0]
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(
        instrument,
        stop_loss_price=Decimal("96"),
    )

    source.set_quote(instrument, last="95", bid="94", ask="96")
    first = (await module.process_protective_exits())[0]
    assert first.status is OrderStatus.PARTIALLY_FILLED
    assert (await module.get_position(instrument)).quantity == Decimal("0.5")
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.quantity == Decimal("0.5")

    clock.advance(timedelta(seconds=1))
    second = (await module.process_protective_exits())[0]
    assert second.status is OrderStatus.FILLED
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    assert await module.get_exit_plan(instrument) is None
    await module.close()


@pytest.mark.asyncio
async def test_aged_trusted_protective_exit_survives_ttl_after_restart(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = str(tmp_path / "aged-protective-exit.sqlite3")
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
        order_expiry_seconds=30,
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "aged-protective-entry", quantity="1")
    )
    assert opened.status is OrderStatus.PARTIALLY_FILLED
    opened = (await module.process_open_orders())[0]
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))

    source.set_quote(instrument, last="95", bid="94", ask="96")
    first_exit = (await module.process_protective_exits())[0]
    assert first_exit.status is OrderStatus.PARTIALLY_FILLED
    protective_order_id = first_exit.client_order_id
    initial = await module.get_order_details(protective_order_id)
    assert initial is not None
    assert initial.is_protective_exit is True
    assert len(initial.fills) == 1
    await module.close()

    # The same durable protective order is now older than the generic 30s TTL.
    clock.advance(timedelta(seconds=31))
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
        order_expiry_seconds=30,
    )
    stale_quote = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc() - timedelta(seconds=60),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    source.set_quote(
        instrument,
        last="100",
        bid="99",
        ask="101",
        observed_at=stale_quote.observed_at,
    )
    preserved = (await module.process_open_orders())[0]

    assert preserved.client_order_id == protective_order_id
    assert preserved.status is OrderStatus.PARTIALLY_FILLED
    details = await module.get_order_details(protective_order_id)
    assert details is not None
    assert details.is_protective_exit is True
    assert details.rejection_reasons == ()
    assert len(details.fills) == 1
    assert (await module.get_position(instrument)).quantity == Decimal("0.5")
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.quantity == Decimal("0.5")

    # A later valid bid completes only the prior residual on the same order ID.
    source.set_quote(instrument, last="100", bid="99", ask="101")
    completed = (await module.process_open_orders())[0]
    assert completed.client_order_id == protective_order_id
    assert completed.status is OrderStatus.FILLED
    assert completed.filled_quantity == Decimal("1")
    final_details = await module.get_order_details(protective_order_id)
    assert final_details is not None
    assert len(final_details.fills) == 2
    assert await module.process_open_orders() == ()
    rechecked_details = await module.get_order_details(protective_order_id)
    assert rechecked_details is not None
    assert rechecked_details.fills == final_details.fills
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    assert await module.get_exit_plan(instrument) is None
    assert module.reconciliation_report().consistent
    await module.close()


@pytest.mark.parametrize(
    "client_order_id",
    ("ordinary-manual-reduce-only-sell", "protect-spoofed-reduce-only-sell"),
)
@pytest.mark.asyncio
async def test_untrusted_reduce_only_sell_still_expires_after_generic_ttl(
    client_order_id: str,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
        order_expiry_seconds=30,
    )
    opened = await module.submit_order(
        make_order(instrument, clock, f"position-{client_order_id}", quantity="1")
    )
    assert opened.status is OrderStatus.PARTIALLY_FILLED
    opened = (await module.process_open_orders())[0]
    assert opened.status is OrderStatus.FILLED

    manual_sell = await module.submit_order(
        make_order(
            instrument,
            clock,
            client_order_id,
            side=OrderSide.SELL,
            quantity="1",
            reduce_only=True,
        )
    )
    assert manual_sell.status is OrderStatus.PARTIALLY_FILLED
    details = await module.get_order_details(client_order_id)
    assert details is not None
    assert details.is_protective_exit is False

    clock.advance(timedelta(seconds=31))
    expired = (await module.process_open_orders())[0]
    assert expired.status is OrderStatus.EXPIRED
    assert expired.client_order_id == client_order_id
    assert (await module.get_position(instrument)).quantity == Decimal("0.5")
    await module.close()


@pytest.mark.parametrize(
    ("corruption", "expected_reason"),
    (
        ("missing_plan", "exit_plan_missing"),
        ("plan_remaining_mismatch", "plan_remaining_quantity_mismatch"),
        ("missing_position", "position_missing"),
        ("no_exit_instruction", "exit_plan_without_exit_instruction"),
        ("plan_instrument_mismatch", "exit_plan_instrument_mismatch"),
        ("position_instrument_mismatch", "position_instrument_mismatch"),
        ("plan_instrument_invalid", "exit_plan_instrument_invalid"),
        ("position_instrument_invalid", "position_instrument_invalid"),
    ),
)
@pytest.mark.asyncio
async def test_trusted_protective_exit_linkage_failure_halts_before_fill_or_expiry(
    corruption: str,
    expected_reason: str,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
        order_expiry_seconds=30,
    )
    opened = await module.submit_order(
        make_order(instrument, clock, f"linkage-entry-{corruption}", quantity="1")
    )
    assert opened.status is OrderStatus.PARTIALLY_FILLED
    opened = (await module.process_open_orders())[0]
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))

    source.set_quote(instrument, last="95", bid="94", ask="96")
    protective = (await module.process_protective_exits())[0]
    assert protective.status is OrderStatus.PARTIALLY_FILLED
    protective_order_id = protective.client_order_id
    details = await module.get_order_details(protective_order_id)
    assert details is not None
    assert details.is_protective_exit is True
    assert details.result.filled_quantity == Decimal("0.5")

    row = module.store._connection.execute(
        "SELECT instrument_key FROM paper_orders WHERE client_order_id = ?",
        (protective_order_id,),
    ).fetchone()
    assert row is not None
    instrument_key = str(row["instrument_key"])
    if corruption == "missing_plan":
        module.store._connection.execute(
            "DELETE FROM paper_exit_plans WHERE instrument_key = ?",
            (instrument_key,),
        )
    elif corruption == "plan_remaining_mismatch":
        module.store._connection.execute(
            "UPDATE paper_exit_plans SET quantity = '0.25' WHERE instrument_key = ?",
            (instrument_key,),
        )
    elif corruption == "no_exit_instruction":
        module.store._connection.execute(
            """
            UPDATE paper_exit_plans
            SET stop_loss_price = NULL, take_profit_price = NULL,
                trailing_activation_price = NULL, trailing_stop_price = NULL,
                horizon_exit_at = NULL, deferred_trigger = 'stop-loss'
            WHERE instrument_key = ?
            """,
            (instrument_key,),
        )
    elif corruption == "plan_instrument_mismatch":
        module.store._connection.execute(
            "UPDATE paper_exit_plans SET symbol = 'ETH/USDT' WHERE instrument_key = ?",
            (instrument_key,),
        )
    elif corruption == "position_instrument_mismatch":
        module.store._connection.execute(
            "UPDATE paper_positions SET symbol = 'ETH/USDT' WHERE instrument_key = ?",
            (instrument_key,),
        )
    elif corruption == "plan_instrument_invalid":
        module.store._connection.execute(
            "UPDATE paper_exit_plans SET symbol = '' WHERE instrument_key = ?",
            (instrument_key,),
        )
    elif corruption == "position_instrument_invalid":
        module.store._connection.execute(
            "UPDATE paper_positions SET symbol = '' WHERE instrument_key = ?",
            (instrument_key,),
        )
    else:
        module.store._connection.execute(
            "DELETE FROM paper_positions WHERE instrument_key = ?",
            (instrument_key,),
        )
    module.store._connection.commit()
    clock.advance(timedelta(seconds=31))
    before = _paper_money_snapshot(module)

    # An inconsistent trusted obligation must be retained and halted, never
    # filled or silently expired as a generic aged order.
    refreshed = await module.process_open_orders()

    assert refreshed == ()
    assert module.store.is_halted()
    assert _paper_money_snapshot(module) == before
    retained = await module.get_order_details(protective_order_id)
    assert retained is not None
    assert retained.result.status is OrderStatus.PARTIALLY_FILLED
    assert retained.result.filled_quantity == Decimal("0.5")
    report = module.reconciliation_report()
    assert not report.consistent
    assert (
        f"protective_exit_order_obligation_invalid:{protective_order_id}:"
        f"{expected_reason}"
    ) in report.issues
    assert "halted_account_has_open_orders" in report.issues
    with pytest.raises(PaperPortfolioError, match="invalid obligation linkage"):
        await module.resume()
    assert module.store.is_halted()
    await module.close()


@pytest.mark.asyncio
async def test_daily_equity_loss_baseline_rolls_over_and_survives_restart(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = str(tmp_path / "daily-equity-risk.sqlite3")
    limits = RiskLimits(
        maximum_order_notional=Decimal("5000"),
        maximum_instrument_exposure_fraction=Decimal("0.9"),
        maximum_portfolio_exposure_fraction=Decimal("0.9"),
        maximum_daily_loss_fraction=Decimal("0.02"),
        maximum_drawdown_fraction=Decimal("0.75"),
        maximum_open_positions=10,
        maximum_market_price_age_seconds=10,
    )
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
        risk_limits=limits,
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "daily-equity-open", quantity="10")
    )
    assert opened.status is OrderStatus.FILLED

    # The new UTC day must capture the previous persisted mark before the
    # current quote is written, so the overnight mark loss is included.
    clock.advance(timedelta(hours=12))
    source.set_quote(
        instrument,
        last="70",
        bid="69",
        ask="71",
        observed_at=clock.now_utc(),
    )
    first_snapshot = await module.get_snapshot(instrument)
    assert first_snapshot.daily_starting_equity == Decimal("9990")
    assert first_snapshot.equity == Decimal("9690")
    assert first_snapshot.equity - first_snapshot.daily_starting_equity == Decimal("-300")
    await module.close()

    # Restarting on the same UTC day must not reset the loss baseline.
    restarted, restarted_source = make_module(
        instrument,
        clock,
        database_path=database_path,
        risk_limits=limits,
    )
    restarted_source.set_quote(
        instrument,
        last="70",
        bid="69",
        ask="71",
        observed_at=clock.now_utc(),
    )
    recovered_snapshot = await restarted.get_snapshot(instrument)
    assert recovered_snapshot.daily_starting_equity == Decimal("9990")
    assert recovered_snapshot.equity == Decimal("9690")

    blocked = await restarted.submit_order(
        make_order(instrument, clock, "daily-equity-blocked", quantity="1")
    )
    assert blocked.status is OrderStatus.REJECTED
    details = restarted.store.get_order_details("daily-equity-blocked")
    assert details is not None
    assert "maximum_daily_loss_reached" in details.rejection_reasons
    await restarted.close()


def test_paper_execution_config_loads_explicit_environment_values() -> None:
    config = PaperExecutionConfig.from_env(
        {
            "PAPER_TRADING_DATABASE_PATH": ":memory:",
            "PAPER_TRADING_QUOTE_ASSET": "usdc",
            "PAPER_TRADING_STARTING_CASH": "2500",
            "PAPER_TRADING_FEE_RATE": "0.002",
            "PAPER_TRADING_SLIPPAGE_BPS": "7.5",
            "PAPER_TRADING_MAX_FILL_QUANTITY_PER_TICK": "0.25",
            "PAPER_TRADING_MAX_ORDER_QUANTITY": "250000",
            "PAPER_TRADING_MAX_TICKER_AGE_SECONDS": "4.5",
            "PAPER_TRADING_ORDER_EXPIRY_SECONDS": "120",
            "PAPER_TRADING_MAX_OPEN_POSITIONS": "20",
            "PAPER_TRADING_MAX_ORDER_NOTIONAL": "450",
            "PAPER_TRADING_MAX_INSTRUMENT_EXPOSURE_FRACTION": "0.30",
            "PAPER_TRADING_MAX_PORTFOLIO_EXPOSURE_FRACTION": "0.65",
            "PAPER_TRADING_MAX_DAILY_LOSS_FRACTION": "0.04",
            "PAPER_TRADING_MAX_DRAWDOWN_FRACTION": "0.12",
        }
    )

    assert config.database_path == ":memory:"
    assert config.quote_asset == "USDC"
    assert config.starting_cash == Decimal("2500")
    assert config.fee_rate == Decimal("0.002")
    assert config.slippage_basis_points == Decimal("7.5")
    assert config.maximum_fill_quantity_per_tick == Decimal("0.25")
    assert config.maximum_order_quantity == Decimal("250000")
    assert config.maximum_ticker_age_seconds == 4.5
    assert config.order_expiry_seconds == 120
    assert config.maximum_open_positions == 20
    assert config.maximum_order_notional == Decimal("450")
    assert config.maximum_instrument_exposure_fraction == Decimal("0.30")
    assert config.maximum_portfolio_exposure_fraction == Decimal("0.65")
    assert config.maximum_daily_loss_fraction == Decimal("0.04")
    assert config.maximum_drawdown_fraction == Decimal("0.12")


def test_paper_execution_config_defaults_and_validates_open_position_limit() -> None:
    defaults = PaperExecutionConfig()
    assert defaults.maximum_open_positions == 5
    assert defaults.maximum_order_notional == Decimal("1000")
    assert defaults.maximum_order_quantity == HARD_MAXIMUM_ORDER_QUANTITY
    assert defaults.maximum_instrument_exposure_fraction == Decimal("0.25")
    assert defaults.maximum_portfolio_exposure_fraction == Decimal("0.60")
    assert defaults.maximum_daily_loss_fraction == Decimal("0.05")
    assert defaults.maximum_drawdown_fraction == Decimal("0.15")
    default_env_config = PaperExecutionConfig.from_env(
        {"PAPER_TRADING_DATABASE_PATH": ":memory:"}
    )
    assert default_env_config.fee_rate == Decimal("0.001")
    with pytest.raises(ValueError, match="maximum_open_positions"):
        PaperExecutionConfig(maximum_open_positions=0)
    with pytest.raises(ValueError, match="maximum_open_positions"):
        PaperExecutionConfig(maximum_open_positions=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="maximum_ticker_age_seconds"):
        PaperExecutionConfig(maximum_ticker_age_seconds=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="order_expiry_seconds"):
        PaperExecutionConfig(order_expiry_seconds=True)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_trading_module_uses_configured_risk_limits_by_default() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    source = FakeMarketDataSource(clock)
    source.set_quote(instrument)
    config = PaperExecutionConfig(
        database_path=":memory:",
        maximum_open_positions=20,
        maximum_order_notional=Decimal("600"),
        maximum_instrument_exposure_fraction=Decimal("0.35"),
        maximum_portfolio_exposure_fraction=Decimal("0.70"),
        maximum_daily_loss_fraction=Decimal("0.03"),
        maximum_drawdown_fraction=Decimal("0.10"),
    )
    module = TradingExecutionModule(
        market_data_source=source,
        config=config,
        clock=clock,
    )

    assert module.risk_manager.limits.maximum_open_positions == 20
    assert module.risk_manager.limits.maximum_order_notional == Decimal("600")
    assert module.risk_manager.limits.maximum_instrument_exposure_fraction == Decimal("0.35")
    assert module.risk_manager.limits.maximum_portfolio_exposure_fraction == Decimal("0.70")
    assert module.risk_manager.limits.maximum_daily_loss_fraction == Decimal("0.03")
    assert module.risk_manager.limits.maximum_drawdown_fraction == Decimal("0.10")
    await module.close()


def test_paper_execution_config_rejects_invalid_environment_numbers() -> None:
    with pytest.raises(ValueError, match="invalid numeric setting"):
        PaperExecutionConfig.from_env(
            {"PAPER_TRADING_STARTING_CASH": "not-a-number"}
        )
    with pytest.raises(ValueError, match="maximum_ticker_age_seconds"):
        PaperExecutionConfig.from_env(
            {"PAPER_TRADING_MAX_TICKER_AGE_SECONDS": "nan"}
        )
    with pytest.raises(ValueError, match="invalid numeric setting"):
        PaperExecutionConfig.from_env(
            {"PAPER_TRADING_MAX_OPEN_POSITIONS": "many"}
        )
    with pytest.raises(ValueError, match="maximum_open_positions"):
        PaperExecutionConfig.from_env(
            {"PAPER_TRADING_MAX_OPEN_POSITIONS": "0"}
        )
    with pytest.raises(ValueError, match="Maximum order notional"):
        PaperExecutionConfig.from_env(
            {"PAPER_TRADING_MAX_ORDER_NOTIONAL": "0"}
        )
    with pytest.raises(ValueError, match="maximum_order_quantity"):
        PaperExecutionConfig.from_env(
            {"PAPER_TRADING_MAX_ORDER_QUANTITY": "0"}
        )
    with pytest.raises(ValueError, match="maximum_order_quantity"):
        PaperExecutionConfig.from_env(
            {"PAPER_TRADING_MAX_ORDER_QUANTITY": "1000001"}
        )
    with pytest.raises(ValueError, match="Maximum instrument exposure fraction"):
        PaperExecutionConfig.from_env(
            {"PAPER_TRADING_MAX_INSTRUMENT_EXPOSURE_FRACTION": "1.01"}
        )
    with pytest.raises(ValueError, match="Maximum daily loss fraction"):
        PaperExecutionConfig.from_env(
            {"PAPER_TRADING_MAX_DAILY_LOSS_FRACTION": "0"}
        )


@pytest.mark.asyncio
async def test_paper_ledger_reconciliation_detects_position_mismatch() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(instrument, clock)
    result = await module.submit_order(make_order(instrument, clock, "audit-buy"))
    assert result.status is OrderStatus.FILLED

    clean = await module.reconcile()
    assert clean.consistent
    assert clean.issues == tuple()
    assert clean.orders_audited == 1
    assert clean.fills_audited == 1
    assert clean.ledger_entries_audited >= 2

    with module.store._transaction() as connection:
        connection.execute(
            "UPDATE paper_positions SET quantity = '2' WHERE symbol = ?",
            (instrument.symbol,),
        )

    corrupted = await module.reconcile()
    assert not corrupted.consistent
    assert any(
        issue.startswith("position_quantity_ledger_mismatch:")
        for issue in corrupted.issues
    )
    await module.close()


def test_paper_execution_config_loads_and_validates_environment() -> None:
    config = PaperExecutionConfig.from_env(
        {
            "PAPER_TRADING_DATABASE_PATH": "data/test-paper.sqlite3",
            "PAPER_TRADING_QUOTE_ASSET": "usdt",
            "PAPER_TRADING_STARTING_CASH": "25000",
            "PAPER_TRADING_FEE_RATE": "0.0008",
            "PAPER_TRADING_SLIPPAGE_BPS": "7.5",
            "PAPER_TRADING_MAX_FILL_QUANTITY_PER_TICK": "0.25",
            "PAPER_TRADING_MAX_TICKER_AGE_SECONDS": "3.5",
            "PAPER_TRADING_ORDER_EXPIRY_SECONDS": "7200",
        }
    )

    assert config.database_path == "data/test-paper.sqlite3"
    assert config.quote_asset == "USDT"
    assert config.starting_cash == Decimal("25000")
    assert config.fee_rate == Decimal("0.0008")
    assert config.slippage_basis_points == Decimal("7.5")
    assert config.maximum_fill_quantity_per_tick == Decimal("0.25")
    assert config.maximum_ticker_age_seconds == 3.5
    assert config.order_expiry_seconds == 7200

    with pytest.raises(ValueError, match="invalid numeric setting"):
        PaperExecutionConfig.from_env({"PAPER_TRADING_FEE_RATE": "not-a-fee"})


@pytest.mark.asyncio
async def test_horizon_exit_timestamp_survives_paper_store_restart(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    path = str(tmp_path / "paper-horizon-expiry.sqlite3")
    module, _ = make_module(instrument, clock, database_path=path)
    opened = await module.submit_order(
        make_order(instrument, clock, "horizon-persist-open")
    )
    assert opened.status is OrderStatus.FILLED
    expected_expiry = clock.now_utc() + timedelta(minutes=30)
    await module.set_exit_plan(
        instrument,
        stop_loss_price=Decimal("90"),
        horizon_exit_at=expected_expiry,
    )
    await module.close()

    reopened, _ = make_module(instrument, clock, database_path=path)
    plan = await reopened.get_exit_plan(instrument)
    assert plan is not None
    assert plan.horizon_exit_at == expected_expiry
    assert plan.stop_loss_price == Decimal("90")
    await reopened.close()


@pytest.mark.asyncio
async def test_expired_horizon_closes_position_through_reduce_only_path() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "horizon-expiry-open")
    )
    assert opened.status is OrderStatus.FILLED
    expiry = clock.now_utc() + timedelta(minutes=1)
    await module.set_exit_plan(
        instrument,
        horizon_exit_at=expiry,
    )

    clock.advance(timedelta(minutes=1, seconds=1))
    source.set_quote(instrument, last="100", bid="99", ask="101")
    results = await module.process_protective_exits()

    assert len(results) == 1
    assert results[0].status is OrderStatus.FILLED
    assert "horizon-expiry" in results[0].client_order_id
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    assert await module.get_exit_plan(instrument) is None
    report = await module.reconcile()
    assert report.consistent
    await module.close()


@pytest.mark.asyncio
async def test_horizon_expiry_partial_reduce_only_order_resumes_in_monitor_mode() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    opening = await module.submit_order(
        make_order(instrument, clock, "horizon-partial-open")
    )
    assert opening.status is OrderStatus.PARTIALLY_FILLED
    opening = (await module.process_open_orders())[0]
    assert opening.status is OrderStatus.FILLED
    expiry = clock.now_utc() + timedelta(seconds=1)
    await module.set_exit_plan(
        instrument,
        stop_loss_price=Decimal("90"),
        horizon_exit_at=expiry,
    )

    clock.advance(timedelta(seconds=2))
    source.set_quote(instrument, last="100", bid="99", ask="101")
    first = await module.process_protective_exits(advance_open_orders=False)
    assert len(first) == 1
    assert first[0].status is OrderStatus.PARTIALLY_FILLED
    remaining_plan = await module.get_exit_plan(instrument)
    assert remaining_plan is not None
    assert remaining_plan.quantity == Decimal("0.5")

    second = await module.process_protective_exits(advance_open_orders=False)
    assert len(second) == 1
    assert second[0].status is OrderStatus.FILLED
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    assert await module.get_exit_plan(instrument) is None
    await module.close()


@pytest.mark.asyncio
async def test_read_only_ledger_reconciliation_passes_after_long_round_trip() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("5"),
    )
    opened = await module.submit_order(make_order(instrument, clock, "audit-long-open"))
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(
        instrument,
        stop_loss_price=Decimal("95"),
    )

    source.set_quote(instrument, last="110", bid="109", ask="111")
    closed = await module.close_position(instrument, "audit-long-close")
    assert closed.status is OrderStatus.FILLED

    report = await module.reconcile()
    assert report.consistent
    assert report.issues == ()
    assert report.orders_audited == 2
    assert report.fills_audited == 2
    assert report.protective_plans_audited == 0
    assert report.ledger_entries_audited >= 4
    await module.close()


@pytest.mark.asyncio
async def test_cached_quote_snapshot_can_support_multiple_partial_fill_refreshes() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    cached_snapshot = source.tickers[instrument.symbol]

    first = await module.submit_order(
        make_order(instrument, clock, "same-snapshot-two-fill-slices", quantity="1")
    )
    assert first.status is OrderStatus.PARTIALLY_FILLED
    assert first.filled_quantity == Decimal("0.5")
    assert source.ticker_request_count == 1

    # The fake provider deliberately returns the exact same immutable ticker,
    # including its receive timestamp, on the next refresh.
    assert source.tickers[instrument.symbol] is cached_snapshot
    second = (await module.process_open_orders(instruments={instrument}))[0]
    assert source.ticker_request_count == 2
    assert source.tickers[instrument.symbol] is cached_snapshot
    assert second.status is OrderStatus.FILLED
    assert second.filled_quantity == Decimal("1")

    report = await module.reconcile()
    assert report.consistent
    assert report.issues == ()
    await module.close()


@pytest.mark.asyncio
async def test_protective_partial_fill_can_resume_without_clock_advance() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    first = await module.submit_order(
        make_order(instrument, clock, "same-time-partial-open")
    )
    assert first.status is OrderStatus.PARTIALLY_FILLED
    first = (await module.process_open_orders())[0]
    assert first.status is OrderStatus.FILLED
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))

    source.set_quote(instrument, last="95", bid="94", ask="96")
    first_exit = (await module.process_protective_exits())[0]
    assert first_exit.status is OrderStatus.PARTIALLY_FILLED
    second_exit = (await module.process_protective_exits())[0]
    assert second_exit.status is OrderStatus.FILLED
    assert (await module.get_position(instrument)).quantity == Decimal("0")

    report = await module.reconcile()
    assert report.consistent
    assert report.issues == ()
    await module.close()


@pytest.mark.asyncio
async def test_partial_manual_close_keeps_protective_plan_within_remaining_position() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    order = await module.submit_order(
        make_order(instrument, clock, "partial-manual-open", quantity="1")
    )
    assert order.status is OrderStatus.PARTIALLY_FILLED
    order = (await module.process_open_orders())[0]
    assert order.status is OrderStatus.FILLED
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))

    closed = await module.close_position(instrument, "partial-manual-close")
    assert closed.status is OrderStatus.PARTIALLY_FILLED
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.quantity == Decimal("0.5")

    report = await module.reconcile()
    assert report.consistent
    assert report.issues == ()
    await module.close()


@pytest.mark.asyncio
async def test_partial_manual_close_does_not_expand_a_smaller_protective_plan() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "bounded-plan-open", quantity="2")
    )
    while opened.status is OrderStatus.PARTIALLY_FILLED:
        opened = (await module.process_open_orders())[0]
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(
        instrument,
        quantity=Decimal("1"),
        stop_loss_price=Decimal("96"),
    )

    closed = await module.close_position(instrument, "bounded-plan-close")
    assert closed.status is OrderStatus.PARTIALLY_FILLED
    position = await module.get_position(instrument)
    plan = await module.get_exit_plan(instrument)

    assert position.quantity == Decimal("1.5")
    assert plan is not None
    assert plan.quantity == Decimal("1")
    report = await module.reconcile()
    assert report.consistent
    await module.close()


@pytest.mark.asyncio
async def test_ledger_reconciliation_detects_average_fill_price_mismatch() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(instrument, clock)
    result = await module.submit_order(make_order(instrument, clock, "audit-average"))
    assert result.status is OrderStatus.FILLED

    with module.store._transaction() as connection:
        connection.execute(
            """
            UPDATE paper_orders
            SET average_fill_price = '999'
            WHERE client_order_id = ?
            """,
            ("audit-average",),
        )

    report = await module.reconcile()
    assert not report.consistent
    assert any(
        issue.startswith("average_fill_price_mismatch:")
        for issue in report.issues
    )
    await module.close()


@pytest.mark.asyncio
async def test_paper_reconciliation_preserves_protective_plan_issue_order() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "audit-protective-plan")
    )
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("95"))

    with module.store._transaction() as connection:
        plan_row = connection.execute(
            "SELECT instrument_key FROM paper_exit_plans"
        ).fetchone()
        assert plan_row is not None
        instrument_key = str(plan_row["instrument_key"])
        connection.execute(
            """
            UPDATE paper_exit_plans
            SET quantity = '1.1',
                deferred_reason = 'minimum_order_notional_not_met',
                deferred_trigger = 'invalid-trigger',
                deferred_side = 'BUY',
                deferred_price_basis = 'invalid-basis',
                deferred_executable_price = '0',
                deferred_min_notional = '5',
                deferred_checked_at = '2026-01-01T00:00:00+00:00'
            WHERE instrument_key = ?
            """,
            (instrument_key,),
        )

    report = await module.reconcile()

    assert report.issues == (
        f"protective_plan_exceeds_position:{instrument_key}",
        f"protective_plan_deferred_side_mismatch:{instrument_key}",
        f"protective_plan_deferred_trigger_invalid:{instrument_key}",
        f"protective_plan_deferred_price_basis_invalid:{instrument_key}",
        f"protective_plan_deferred_notional_invalid:{instrument_key}",
    )
    assert report.protective_plans_audited == 1
    await module.close()


@pytest.mark.asyncio
async def test_paper_ledger_reconciliation_preserves_order_fill_issue_order() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(instrument, clock)
    order_id = "audit-order-fill-details"
    result = await module.submit_order(make_order(instrument, clock, order_id))
    assert result.status is OrderStatus.FILLED

    with module.store._transaction() as connection:
        connection.execute(
            """
            UPDATE paper_orders
            SET filled_quantity = '0.09', fee_amount = '0.5'
            WHERE client_order_id = ?
            """,
            (order_id,),
        )

    report = await module.reconcile()

    assert report.issues == (
        f"fill_quantity_mismatch:{order_id}",
        f"fill_fee_mismatch:{order_id}",
        f"filled_status_quantity_mismatch:{order_id}",
        f"average_fill_price_mismatch:{order_id}",
    )
    assert report.orders_audited == 1
    assert report.fills_audited == 1
    await module.close()


@pytest.mark.asyncio
async def test_paper_ledger_refuses_a_second_quote_currency(tmp_path) -> None:
    clock = FakeClock()
    first_instrument = make_instrument()
    path = str(tmp_path / "single-quote-paper.sqlite3")
    first, _ = make_module(
        first_instrument,
        clock,
        database_path=path,
    )
    await first.close()

    second_instrument = Instrument(
        exchange_id="fixture",
        symbol="BTC/USDC",
        base_asset="BTC",
        quote_asset="USDC",
        market_type="crypto",
        product_type="spot",
    )
    with pytest.raises(PaperPortfolioError, match="only one configured quote asset"):
        make_module(
            second_instrument,
            clock,
            database_path=path,
        )


@pytest.mark.asyncio
async def test_unmarketable_partial_limit_order_keeps_partial_status() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    order = make_order(
        instrument,
        clock,
        "partial-limit-resting",
        order_type=OrderType.LIMIT,
        limit_price="102",
    )
    first = await module.submit_order(order)
    assert first.status is OrderStatus.PARTIALLY_FILLED
    assert first.filled_quantity == Decimal("0.5")

    source.set_quote(instrument, last="103", bid="102", ask="103")
    resting = (await module.process_open_orders())[0]
    assert resting.status is OrderStatus.PARTIALLY_FILLED
    assert resting.filled_quantity == Decimal("0.5")

    source.set_quote(instrument, last="100", bid="99", ask="100")
    completed = (await module.process_open_orders())[0]
    assert completed.status is OrderStatus.FILLED
    assert completed.filled_quantity == Decimal("1")
    await module.close()


@pytest.mark.asyncio
async def test_manual_close_cancels_resting_entry_orders_before_exit() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    await module.submit_order(make_order(instrument, clock, "close-cancel-open"))
    resting = await module.submit_order(
        make_order(
            instrument,
            clock,
            "close-cancel-entry",
            order_type=OrderType.LIMIT,
            limit_price="90",
        )
    )
    assert resting.status is OrderStatus.OPEN

    closed = await module.close_position(instrument, "close-cancel-position")
    assert closed.status is OrderStatus.FILLED
    cancelled = await module.get_order("close-cancel-entry")
    assert cancelled is not None
    assert cancelled.status is OrderStatus.CANCELLED

    source.set_quote(instrument, last="88", bid="87", ask="89")
    assert await module.process_open_orders() == tuple()
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    await module.close()


@pytest.mark.asyncio
async def test_protective_stop_cancels_resting_take_profit_before_exit() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(
        make_order(instrument, clock, "stop-tp-cancel-open")
    )
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(
        instrument,
        stop_loss_price=Decimal("96"),
        take_profit_price=Decimal("110"),
    )
    resting_take_profit = await module.submit_order(
        make_order(
            instrument,
            clock,
            "stop-tp-cancel-target",
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            limit_price="110",
            reduce_only=True,
        )
    )
    assert resting_take_profit.status is OrderStatus.OPEN

    source.set_quote(instrument, last="95", bid="94", ask="96")
    exits = await module.process_protective_exits()

    cancelled = await module.get_order("stop-tp-cancel-target")
    assert cancelled is not None
    assert cancelled.status is OrderStatus.CANCELLED
    # The monitor returns the pre-trigger open-order advancement result as
    # well as the final protective fill; the protective result is last.
    assert exits[-1].status is OrderStatus.FILLED
    assert "stop-loss" in exits[-1].client_order_id
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    assert await module.get_exit_plan(instrument) is None
    report = await module.reconcile()
    assert report.consistent
    await module.close()


@pytest.mark.asyncio
async def test_protective_exit_cancels_resting_entry_orders_before_closing() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    await module.submit_order(make_order(instrument, clock, "stop-cancel-open"))
    await module.submit_order(
        make_order(
            instrument,
            clock,
            "stop-cancel-entry",
            order_type=OrderType.LIMIT,
            limit_price="90",
        )
    )
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))

    source.set_quote(instrument, last="95", bid="94", ask="96")
    exits = await module.process_protective_exits()

    assert exits[-1].status is OrderStatus.FILLED
    cancelled = await module.get_order("stop-cancel-entry")
    assert cancelled is not None
    assert cancelled.status is OrderStatus.CANCELLED
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    report = await module.reconcile()
    assert report.consistent
    await module.close()


@pytest.mark.asyncio
async def test_protective_scheduler_cancels_marketable_entry_before_advancing_orders() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock, fee_rate=Decimal("0"))

    await module.submit_order(
        make_order(instrument, clock, "scheduler-protected-position")
    )
    resting = await module.submit_order(
        make_order(
            instrument,
            clock,
            "scheduler-resting-entry",
            order_type=OrderType.LIMIT,
            limit_price="97",
        )
    )
    assert resting.status is OrderStatus.OPEN
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))

    # The falling quote makes the resting BUY limit marketable at the same
    # time as the long stop-loss is breached. The entry must be cancelled
    # before process_open_orders() can increase the protected exposure.
    source.set_quote(instrument, last="95", bid="94", ask="96")
    results = await module.process_protective_exits()

    entry = await module.get_order("scheduler-resting-entry")
    assert entry is not None
    assert entry.status is OrderStatus.CANCELLED
    assert results[-1].status is OrderStatus.FILLED
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    report = await module.reconcile()
    assert report.consistent
    await module.close()


def test_paper_ledger_path_cannot_equal_market_history_database_path() -> None:
    with pytest.raises(ValueError, match="must be separate"):
        PaperExecutionConfig.from_env(
            {
                "PAPER_TRADING_DATABASE_PATH": "data/market_data.sqlite3",
                "MARKET_DATA_DATABASE_PATH": "data/market_data.sqlite3",
            }
        )


@pytest.mark.asyncio
async def test_ledger_reconciliation_detects_cash_balance_mismatch() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _ = make_module(instrument, clock, fee_rate=Decimal("0"))
    result = await module.submit_order(make_order(instrument, clock, "audit-cash"))
    assert result.status is OrderStatus.FILLED
    assert (await module.reconcile()).consistent

    with module.store._transaction() as connection:
        account = connection.execute(
            "SELECT cash_balance FROM paper_account WHERE quote_asset = ?",
            ("USDT",),
        ).fetchone()
        corrupted_cash = Decimal(account["cash_balance"]) + Decimal("1")
        connection.execute(
            "UPDATE paper_account SET cash_balance = ? WHERE quote_asset = ?",
            (str(corrupted_cash), "USDT"),
        )

    report = await module.reconcile()
    assert not report.consistent
    assert "cash_balance_ledger_mismatch" in report.issues
    await module.close()


@pytest.mark.asyncio
async def test_ledger_reconciliation_detects_position_realised_pnl_mismatch() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock, fee_rate=Decimal("0"))
    await module.submit_order(make_order(instrument, clock, "audit-pnl-open"))
    source.set_quote(instrument, last="110", bid="109", ask="111")
    await module.close_position(instrument, "audit-pnl-close")
    assert (await module.reconcile()).consistent

    with module.store._transaction() as connection:
        connection.execute(
            """
            UPDATE paper_positions
            SET realised_pnl = '0'
            WHERE symbol = ?
            """,
            (instrument.symbol,),
        )

    report = await module.reconcile()
    assert not report.consistent
    assert any(
        issue.startswith("position_realised_pnl_fill_mismatch:")
        for issue in report.issues
    )
    await module.close()

def test_paper_ledger_rolls_back_when_sqlite_commit_fails(tmp_path) -> None:
    store = SQLitePaperTradingStore(
        tmp_path / "commit-failure.sqlite3",
        quote_asset="USDT",
        starting_cash=Decimal("1000"),
    )

    def deny_commit(action, first, second, database, source):
        del second, database, source
        if action == sqlite3.SQLITE_TRANSACTION and first == "COMMIT":
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    store._connection.set_authorizer(deny_commit)
    with pytest.raises(sqlite3.DatabaseError, match="not authorized"):
        with store._transaction() as connection:
            connection.execute(
                "INSERT INTO paper_state (state_key, state_value) VALUES (?, ?)",
                ("commit-failure-probe", "must-not-persist"),
            )

    assert store._connection.in_transaction is False
    store._connection.set_authorizer(None)
    assert store._connection.execute(
        "SELECT state_value FROM paper_state WHERE state_key = ?",
        ("commit-failure-probe",),
    ).fetchone() is None
    store.close()


@pytest.mark.asyncio
async def test_protective_monitor_mode_does_not_advance_open_orders(monkeypatch) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    await module.submit_order(make_order(instrument, clock, "monitor-open"))
    await module.set_exit_plan(
        instrument,
        stop_loss_price=Decimal("94"),
    )
    source.set_quote(instrument, last="100", bid="99", ask="101")

    observed_filters: list[tuple[set[Instrument] | None, bool]] = []

    async def record_order_filter(
        *,
        instruments: set[Instrument] | None = None,
        reduce_only_only: bool = False,
    ):
        observed_filters.append((instruments, reduce_only_only))
        return tuple()

    monkeypatch.setattr(module, "process_open_orders", record_order_filter)
    assert await module.process_protective_exits(advance_open_orders=False) == tuple()
    assert observed_filters == [({instrument}, True)]
    assert await module.get_exit_plan(instrument) is not None
    await module.close()


@pytest.mark.asyncio
async def test_long_trailing_stop_ratchets_up_and_closes_position_in_profit() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    opened = await module.submit_order(make_order(instrument, clock, "trail-open"))
    assert opened.status is OrderStatus.FILLED
    entry = (await module.get_position(instrument)).average_entry_price

    await module.set_exit_plan(
        instrument,
        trailing_activation_price=entry * Decimal("1.05"),
        trailing_distance_fraction=Decimal("0.02"),
    )
    first_high = entry * Decimal("1.07")
    source.set_quote(instrument, last=str(first_high), bid=str(first_high), ask=str(first_high))
    assert await module.process_protective_exits() == tuple()
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.trailing_extreme_price == first_high
    assert plan.trailing_stop_price == first_high * Decimal("0.98")

    horizon_exit_at = clock.now_utc() + timedelta(minutes=5)
    await module.set_exit_plan(
        instrument,
        trailing_activation_price=entry * Decimal("1.05"),
        trailing_distance_fraction=Decimal("0.02"),
        horizon_exit_at=horizon_exit_at,
    )
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.trailing_extreme_price == first_high
    assert plan.trailing_stop_price == first_high * Decimal("0.98")
    assert plan.horizon_exit_at == horizon_exit_at

    new_high = entry * Decimal("1.10")
    source.set_quote(instrument, last=str(new_high), bid=str(new_high), ask=str(new_high))
    assert await module.process_protective_exits() == tuple()
    plan = await module.get_exit_plan(instrument)
    assert plan is not None
    assert plan.trailing_extreme_price == new_high
    tightened_stop = new_high * Decimal("0.98")
    assert plan.trailing_stop_price == tightened_stop

    exit_price = tightened_stop - Decimal("0.01")
    source.set_quote(
        instrument,
        last=str(exit_price),
        bid=str(exit_price),
        ask=str(tightened_stop),
    )
    results = await module.process_protective_exits()
    assert len(results) == 1
    assert results[0].status is OrderStatus.FILLED
    closed = await module.get_position(instrument)
    assert closed.quantity == Decimal("0")
    assert closed.realised_pnl > Decimal("0")
    assert await module.get_exit_plan(instrument) is None
    await module.close()


@pytest.mark.asyncio
async def test_paper_quote_fee_currency_tampering_is_rejected() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
    )
    buy = make_order(instrument, clock, "quote-only-fee-buy")
    bought = await module.submit_order(buy)
    assert bought.status is OrderStatus.FILLED
    buy_details = await module.get_order_details(buy.client_order_id)
    assert buy_details is not None and len(buy_details.fills) == 1
    assert buy_details.fills[0].fee_amount == (
        buy_details.fills[0].quantity
        * buy_details.fills[0].price
        * Decimal("0.001")
    )
    assert buy_details.fills[0].fee_currency == instrument.quote_asset

    sell = make_order(
        instrument,
        clock,
        "quote-only-fee-sell",
        side=OrderSide.SELL,
        quantity="1",
        reduce_only=True,
    )
    sold = await module.submit_order(sell)
    assert sold.status is OrderStatus.FILLED
    sell_details = await module.get_order_details(sell.client_order_id)
    assert sell_details is not None and len(sell_details.fills) == 1
    assert sell_details.fills[0].fee_currency == instrument.quote_asset
    assert module.reconciliation_report().consistent

    buy_fill_id = buy_details.fills[0].fill_id
    sell_fill_id = sell_details.fills[0].fill_id
    module.store._connection.execute(
        "UPDATE paper_fills SET fee_currency = ? WHERE fill_id = ?",
        (instrument.base_asset, buy_fill_id),
    )
    module.store._connection.execute(
        "UPDATE paper_fills SET fee_currency = ? WHERE fill_id = ?",
        ("BNB", sell_fill_id),
    )

    report = module.reconciliation_report()

    assert not report.consistent
    assert f"fill_fee_currency_not_quote_asset:{buy_fill_id}" in report.issues
    assert f"fill_fee_currency_not_quote_asset:{sell_fill_id}" in report.issues
    assert module.store._connection.execute(
        "SELECT fee_currency FROM paper_fills WHERE fill_id = ?",
        (buy_fill_id,),
    ).fetchone()["fee_currency"] == instrument.base_asset
    with pytest.raises(PaperPortfolioError, match="paper_fill_fee_currency_not_quote_asset"):
        module.get_dashboard_snapshot()
    await module.close()


def test_closed_position_history_characterizes_partial_closes_and_fee_allocation() -> None:
    instrument = make_instrument()
    opened_at = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
    first_close_at = opened_at + timedelta(minutes=5)
    closed_at = opened_at + timedelta(minutes=10)
    fills = (
        PaperFill(
            fill_id=1,
            client_order_id="history-entry",
            instrument=instrument,
            side=OrderSide.BUY,
            quantity=Decimal("2"),
            price=Decimal("100"),
            fee_amount=Decimal("1"),
            fee_currency="USDT",
            realised_pnl=Decimal("0"),
            filled_at=opened_at,
            model_id="model-a",
            model_version="v1",
            model_registry_status="active",
        ),
        PaperFill(
            fill_id=2,
            client_order_id="history-close-partial",
            instrument=instrument,
            side=OrderSide.SELL,
            quantity=Decimal("1"),
            price=Decimal("110"),
            fee_amount=Decimal("1"),
            fee_currency="USDT",
            realised_pnl=Decimal("9"),
            filled_at=first_close_at,
        ),
        PaperFill(
            fill_id=3,
            client_order_id="history-close-final",
            instrument=instrument,
            side=OrderSide.SELL,
            quantity=Decimal("1"),
            price=Decimal("120"),
            fee_amount=Decimal("1"),
            fee_currency="USDT",
            realised_pnl=Decimal("19"),
            filled_at=closed_at,
        ),
    )

    completed, realised_total, open_entry_fees = (
        SQLitePaperTradingStore._closed_position_history(fills)
    )

    assert len(completed) == 1
    position = completed[0]
    assert position.instrument == instrument
    assert position.side == "LONG"
    assert position.quantity == Decimal("2")
    assert position.average_entry_price == Decimal("100")
    assert position.average_exit_price == Decimal("115")
    assert position.realised_pnl == Decimal("27")
    assert position.return_fraction == Decimal("0.135")
    assert position.fees_paid == Decimal("3")
    assert position.opened_at == opened_at
    assert position.closed_at == closed_at
    assert position.model_id == "model-a"
    assert position.model_version == "v1"
    assert position.model_registry_status == "active"
    assert realised_total == Decimal("27")
    assert open_entry_fees == Decimal("0")


@pytest.mark.asyncio
async def test_protective_partial_fill_consumes_only_the_filled_exit_plan_tranche() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    opened = await module.submit_order(
        make_order(instrument, clock, "protect-plan-tranche-open", quantity="2")
    )
    while opened.status is OrderStatus.PARTIALLY_FILLED:
        opened = (await module.process_open_orders())[0]
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(
        instrument,
        quantity=Decimal("1"),
        stop_loss_price=Decimal("96"),
    )

    source.set_quote(instrument, last="95", bid="94", ask="96")
    first_exit = (await module.process_protective_exits())[0]

    assert first_exit.status is OrderStatus.PARTIALLY_FILLED
    position = await module.get_position(instrument)
    plan = await module.get_exit_plan(instrument)
    assert position.quantity == Decimal("1.5")
    assert plan is not None
    assert plan.quantity == Decimal("0.5")
    report = await module.reconcile()
    assert report.consistent
    assert report.issues == ()
    await module.close()


@pytest.mark.parametrize(
    ("side", "reduce_only"),
    (
        (OrderSide.BUY, False),
        (OrderSide.SELL, True),
    ),
)
@pytest.mark.asyncio
async def test_non_spot_paper_orders_fail_closed_and_keep_legacy_position_readable(
    side: OrderSide,
    reduce_only: bool,
) -> None:
    instrument = Instrument(
        exchange_id="fixture",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        market_type="crypto",
        product_type="perpetual",
        supports_long=True,
        supports_short=False,
    )
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    instrument_key = "\x1f".join(
        (
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol,
        )
    )
    timestamp = clock.now_utc().isoformat()
    with module.store._transaction() as connection:
        connection.execute(
            """
            INSERT INTO paper_positions (
                instrument_key, exchange_id, market_type, product_type, symbol,
                base_asset, quote_asset, supports_long, supports_short, is_active,
                min_quantity, min_notional, price_increment, quantity_increment,
                quantity, average_entry_price, reserved_margin, mark_price,
                mark_observed_at, realised_pnl, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                instrument_key,
                instrument.exchange_id,
                instrument.market_type,
                instrument.product_type,
                instrument.symbol,
                instrument.base_asset,
                instrument.quote_asset,
                1,
                0,
                1,
                None,
                None,
                None,
                None,
                "1",
                "100",
                "0",
                "100",
                timestamp,
                "0",
                timestamp,
            ),
        )

    before = _paper_money_snapshot(module)
    seeded_position = await module.get_position(instrument)
    assert seeded_position.quantity == Decimal("1")
    assert source.ticker_request_count == 0

    order_id = f"non-spot-{side.value}"
    result = await module.submit_order(
        make_order(
            instrument,
            clock,
            order_id,
            side=side,
            reduce_only=reduce_only,
        )
    )

    details = await module.get_order_details(order_id)
    assert result.status is OrderStatus.REJECTED
    assert details is not None
    assert details.rejection_reasons == ("instrument_not_crypto_spot",)
    assert result.filled_quantity == Decimal("0")
    assert source.ticker_request_count == 0
    assert _paper_money_snapshot(module) == before
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    await module.close()


@pytest.mark.parametrize(
    ("market_type", "product_type", "is_active", "expected_reason"),
    (
        ("crypto", "perpetual", True, "instrument_not_crypto_spot"),
        ("crypto", "spot", False, "instrument_inactive"),
    ),
)
@pytest.mark.parametrize(
    ("side", "reduce_only"),
    (
        (OrderSide.BUY, False),
        (OrderSide.SELL, True),
    ),
)
@pytest.mark.asyncio
async def test_process_open_orders_revalidates_persisted_order_before_quote_access(
    market_type: str,
    product_type: str,
    is_active: bool,
    expected_reason: str,
    side: OrderSide,
    reduce_only: bool,
) -> None:
    instrument = Instrument(
        exchange_id="fixture",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        market_type=market_type,
        product_type=product_type,
        supports_long=True,
        supports_short=False,
        is_active=is_active,
    )
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    instrument_key = "\x1f".join(
        (
            instrument.exchange_id,
            instrument.market_type,
            instrument.product_type,
            instrument.symbol,
        )
    )
    timestamp = clock.now_utc().isoformat()
    with module.store._transaction() as connection:
        connection.execute(
            """
            INSERT INTO paper_positions (
                instrument_key, exchange_id, market_type, product_type, symbol,
                base_asset, quote_asset, supports_long, supports_short, is_active,
                min_quantity, min_notional, price_increment, quantity_increment,
                quantity, average_entry_price, reserved_margin, mark_price,
                mark_observed_at, realised_pnl, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                instrument_key,
                instrument.exchange_id,
                instrument.market_type,
                instrument.product_type,
                instrument.symbol,
                instrument.base_asset,
                instrument.quote_asset,
                1,
                0,
                int(is_active),
                None,
                None,
                None,
                None,
                "1",
                "100",
                "0",
                "100",
                timestamp,
                "0",
                timestamp,
            ),
        )

    source.tickers[instrument.symbol] = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=None if side is OrderSide.SELL else Decimal("99"),
        ask_price=Decimal("101"),
    )
    before = _paper_money_snapshot(module)
    order_id = f"resume-contract-{market_type}-{product_type}-{side.value}-{is_active}"
    order = make_order(
        instrument,
        clock,
        order_id,
        side=side,
        reduce_only=reduce_only,
    )
    assert module.store.create_order(order, clock.now_utc())

    results = await module.process_open_orders()

    assert len(results) == 1
    assert results[0].status is OrderStatus.CANCELLED
    details = await module.get_order_details(order_id)
    assert details is not None
    assert details.rejection_reasons == (expected_reason,)
    assert source.ticker_request_count == 0
    assert _paper_money_snapshot(module) == before
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("1")
    assert position.mark_price == Decimal("100")
    await module.close()




@pytest.mark.asyncio
async def test_generic_fill_records_unknown_venue_fidelity_across_restart(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = str(tmp_path / "generic-paper-filter-unknown.sqlite3")
    module, _source = make_module(
        instrument,
        clock,
        database_path=database_path,
    )
    order = make_order(instrument, clock, "generic-paper-filter-unknown")
    result = await module.submit_order(order)

    assert result.status is OrderStatus.FILLED
    details = await module.get_order_details(order.client_order_id)
    assert details is not None and len(details.fills) == 1
    evaluation_id = details.fills[0].venue_filter_evaluation_id
    assert evaluation_id is not None
    evaluation = module.store._connection.execute(
        "SELECT * FROM paper_order_filter_evaluations WHERE evaluation_id = ?",
        (evaluation_id,),
    ).fetchone()
    assert evaluation is not None
    assert evaluation["paper_constraint_mode"] == "generic_minimum_only"
    assert evaluation["fidelity_state"] == "unknown"
    assert evaluation["symbol_filter_result"] == "unknown"
    assert evaluation["snapshot_id"] is None
    assert "venue_filter_evidence_provider_unavailable" in evaluation["reason_codes_json"]
    assert module.store.reconcile("USDT").consistent
    await module.close()

    reopened, _ = make_module(
        instrument,
        clock,
        database_path=database_path,
    )
    restored = await reopened.get_order_details(order.client_order_id)
    assert restored is not None
    assert restored.fills[0].venue_filter_evaluation_id == evaluation_id
    assert reopened.store.reconcile("USDT").consistent
    await reopened.close()


@pytest.mark.parametrize(
    ("fidelity_state", "symbol_filter_result"),
    (("unknown", "unknown"), ("complete", "fail")),
)
@pytest.mark.asyncio
async def test_opt_in_venue_filter_gate_rejects_unknown_or_fail_without_financial_mutation(
    fidelity_state: str,
    symbol_filter_result: str,
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    provider = FakeVenueFilterEvidenceProvider(
        clock,
        instrument,
        fidelity_state=fidelity_state,
        symbol_filter_result=symbol_filter_result,
        reason_codes=("fixture_filter_unavailable",)
        if fidelity_state == "unknown"
        else ("maximum_notional_not_met",),
    )
    module, _source = make_module(
        instrument,
        clock,
        venue_filter_evidence_provider=provider,
        require_venue_filter_fidelity=True,
    )
    before = _paper_money_snapshot(module)
    order = make_order(
        instrument,
        clock,
        f"strict-filter-{fidelity_state}-{symbol_filter_result}",
    )

    result = await module.submit_order(order)

    assert result.status is OrderStatus.REJECTED
    assert result.filled_quantity == Decimal("0")
    details = await module.get_order_details(order.client_order_id)
    assert details is not None and details.fills == ()
    assert "venue_" in details.rejection_reasons[0]
    assert _paper_money_snapshot(module) == before
    assert provider.calls == 1
    assert module.store.reconcile("USDT").consistent
    await module.close()


@pytest.mark.asyncio
async def test_non_strict_venue_filter_failure_is_annotation_not_generic_paper_rejection() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    provider = FakeVenueFilterEvidenceProvider(
        clock,
        instrument,
        fidelity_state="complete",
        symbol_filter_result="fail",
        reason_codes=("maximum_notional_not_met",),
    )
    module, _source = make_module(
        instrument,
        clock,
        venue_filter_evidence_provider=provider,
        require_venue_filter_fidelity=False,
    )
    order = make_order(instrument, clock, "generic-fill-with-venue-filter-fail")

    result = await module.submit_order(order)

    assert result.status is OrderStatus.FILLED
    details = await module.get_order_details(order.client_order_id)
    assert details is not None and len(details.fills) == 1
    evaluation_id = details.fills[0].venue_filter_evaluation_id
    assert evaluation_id is not None
    evaluation = module.store._connection.execute(
        "SELECT fidelity_state, symbol_filter_result, reason_codes_json "
        "FROM paper_order_filter_evaluations WHERE evaluation_id = ?",
        (evaluation_id,),
    ).fetchone()
    assert evaluation is not None
    assert evaluation["fidelity_state"] == "complete"
    assert evaluation["symbol_filter_result"] == "fail"
    assert "maximum_notional_not_met" in evaluation["reason_codes_json"]
    assert module.store.reconcile("USDT").consistent
    await module.close()


@pytest.mark.asyncio
async def test_partial_fills_link_distinct_filter_evaluations_across_restart(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = str(tmp_path / "partial-filter-evaluations.sqlite3")
    provider = FakeVenueFilterEvidenceProvider(
        clock,
        instrument,
        fidelity_state="complete",
        symbol_filter_result="pass",
    )
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
        venue_filter_evidence_provider=provider,
    )
    order = make_order(
        instrument,
        clock,
        "partial-filter-evaluation-restart",
        quantity="1",
    )

    first = await module.submit_order(order)
    assert first.status is OrderStatus.PARTIALLY_FILLED
    first_details = await module.get_order_details(order.client_order_id)
    assert first_details is not None and len(first_details.fills) == 1
    first_evaluation_id = first_details.fills[0].venue_filter_evaluation_id
    assert first_evaluation_id is not None

    clock.advance(timedelta(seconds=1))
    source.set_quote(instrument, last="102", bid="101", ask="103")
    second = (await module.process_open_orders())[0]
    assert second.status is OrderStatus.FILLED
    details = await module.get_order_details(order.client_order_id)
    assert details is not None and len(details.fills) == 2
    evaluation_ids = tuple(fill.venue_filter_evaluation_id for fill in details.fills)
    assert evaluation_ids[0] == first_evaluation_id
    assert evaluation_ids[1] is not None
    assert evaluation_ids[1] != evaluation_ids[0]
    assert provider.calls == 2
    assert module.store.reconcile("USDT").consistent
    await module.close()

    reopened, _ = make_module(
        instrument,
        clock,
        database_path=database_path,
        venue_filter_evidence_provider=provider,
    )
    restored = await reopened.get_order_details(order.client_order_id)
    assert restored is not None
    assert tuple(fill.venue_filter_evaluation_id for fill in restored.fills) == evaluation_ids
    assert reopened.store.reconcile("USDT").consistent
    await reopened.close()


@pytest.mark.asyncio
async def test_fill_rejects_venue_filter_evaluation_older_than_its_quote() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    provider = FakeVenueFilterEvidenceProvider(clock, instrument)
    module, _source = make_module(
        instrument,
        clock,
        venue_filter_evidence_provider=provider,
    )
    order = make_order(instrument, clock, "filter-evaluation-before-quote")
    assert module.store.create_order(order, clock.now_utc())
    original_quote = MarketTicker(
        instrument,
        clock.now_utc(),
        Decimal("100"),
        Decimal("99"),
        Decimal("101"),
    )
    evidence = await provider.get_order_filter_evidence(order, original_quote)
    evaluation_id, _, _, _ = module.store.record_venue_filter_evaluation(
        order,
        evaluated_at=clock.now_utc(),
        evidence=evidence,
    )
    clock.advance(timedelta(seconds=1))
    later_quote = MarketTicker(
        instrument,
        clock.now_utc(),
        Decimal("101"),
        Decimal("100"),
        Decimal("102"),
    )
    before = _paper_money_snapshot(module)

    with pytest.raises(
        PaperPortfolioError,
        match="Fill venue-filter evaluation is missing, mismatched or future-dated",
    ):
        module.store.apply_fill(
            order,
            quantity=Decimal("1"),
            price=Decimal("102"),
            fee=Decimal("0"),
            mark_price=Decimal("101"),
            filled_at=clock.now_utc(),
            ticker=later_quote,
            fee_rate=Decimal("0"),
            slippage_basis_points=Decimal("0"),
            venue_filter_evaluation_id=evaluation_id,
        )

    assert _paper_money_snapshot(module) == before
    details = await module.get_order_details(order.client_order_id)
    assert details is not None and details.fills == ()
    assert module.store.reconcile("USDT").consistent
    await module.close()


@pytest.mark.asyncio
async def test_reconciliation_rejects_tampered_persisted_venue_filter_snapshot() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    provider = FakeVenueFilterEvidenceProvider(clock, instrument)
    module, _source = make_module(
        instrument,
        clock,
        venue_filter_evidence_provider=provider,
    )
    order = make_order(instrument, clock, "tampered-filter-snapshot")
    result = await module.submit_order(order)
    assert result.status is OrderStatus.FILLED
    details = await module.get_order_details(order.client_order_id)
    assert details is not None and len(details.fills) == 1
    evaluation_id = details.fills[0].venue_filter_evaluation_id
    assert evaluation_id is not None
    snapshot = module.store._connection.execute(
        "SELECT snapshot_id FROM paper_order_filter_evaluations WHERE evaluation_id = ?",
        (evaluation_id,),
    ).fetchone()
    assert snapshot is not None and snapshot["snapshot_id"] is not None
    snapshot_id = int(snapshot["snapshot_id"])

    module.store._connection.execute(
        "UPDATE paper_filter_snapshots SET raw_filters_json = ? WHERE snapshot_id = ?",
        ('[{"filterType":"PRICE_FILTER","tickSize":"999"}]', snapshot_id),
    )

    report = module.store.reconcile("USDT")

    assert not report.consistent
    assert f"venue_filter_snapshot_invalid:{snapshot_id}" in report.issues
    await module.close()


@pytest.mark.asyncio
async def test_reconciliation_rejects_fill_linked_to_another_orders_filter_evaluation() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    provider = FakeVenueFilterEvidenceProvider(clock, instrument)
    module, _source = make_module(
        instrument,
        clock,
        venue_filter_evidence_provider=provider,
    )
    first_order = make_order(instrument, clock, "filter-eval-order-one")
    first_result = await module.submit_order(first_order)
    assert first_result.status is OrderStatus.FILLED
    first_details = await module.get_order_details(first_order.client_order_id)
    assert first_details is not None and len(first_details.fills) == 1
    fill_id = first_details.fills[0].fill_id

    second_order = make_order(instrument, clock, "filter-eval-order-two")
    assert module.store.create_order(second_order, clock.now_utc())
    ticker = MarketTicker(
        instrument,
        clock.now_utc(),
        Decimal("100"),
        Decimal("99"),
        Decimal("101"),
    )
    evidence = await provider.get_order_filter_evidence(second_order, ticker)
    second_evaluation_id, _, _, _ = module.store.record_venue_filter_evaluation(
        second_order,
        evaluated_at=clock.now_utc(),
        evidence=evidence,
    )
    module.store._connection.execute(
        "UPDATE paper_fills SET venue_filter_evaluation_id = ? WHERE fill_id = ?",
        (second_evaluation_id, fill_id),
    )

    report = module.store.reconcile("USDT")

    assert not report.consistent
    assert f"fill_venue_filter_evaluation_order_mismatch:{fill_id}" in report.issues
    await module.close()


def test_venue_filter_fidelity_environment_setting_is_explicit_and_validated() -> None:
    enabled = PaperExecutionConfig.from_env({
        "PAPER_TRADING_REQUIRE_VENUE_FILTER_FIDELITY": "true",
    })
    assert enabled.require_venue_filter_fidelity is True
    disabled = PaperExecutionConfig.from_env({
        "PAPER_TRADING_REQUIRE_VENUE_FILTER_FIDELITY": "false",
    })
    assert disabled.require_venue_filter_fidelity is False
    with pytest.raises(ValueError, match="PAPER_TRADING_REQUIRE_VENUE_FILTER_FIDELITY"):
        PaperExecutionConfig.from_env({
            "PAPER_TRADING_REQUIRE_VENUE_FILTER_FIDELITY": "sometimes",
        })


@pytest.mark.asyncio
async def test_strict_venue_filter_failure_on_refresh_cancels_only_unfilled_remainder() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    provider = FakeVenueFilterEvidenceProvider(
        clock,
        instrument,
        fidelity_state="complete",
        symbol_filter_result="pass",
    )
    module, _source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
        venue_filter_evidence_provider=provider,
        require_venue_filter_fidelity=True,
    )
    order = make_order(
        instrument,
        clock,
        "strict-filter-refresh-failure",
        quantity="1",
    )

    first = await module.submit_order(order)
    assert first.status is OrderStatus.PARTIALLY_FILLED
    assert first.filled_quantity == Decimal("0.5")
    after_first_fill = _paper_money_snapshot(module)
    first_details = await module.get_order_details(order.client_order_id)
    assert first_details is not None
    assert len(first_details.fills) == 1
    first_evaluation_id = first_details.fills[0].venue_filter_evaluation_id
    assert first_evaluation_id is not None

    provider.symbol_filter_result = "fail"
    provider.reason_codes = ("maximum_notional_not_met",)
    clock.advance(timedelta(seconds=1))
    refreshed = (await module.process_open_orders())[0]

    assert refreshed.status is OrderStatus.CANCELLED
    assert refreshed.filled_quantity == Decimal("0.5")
    assert _paper_money_snapshot(module) == after_first_fill
    final_details = await module.get_order_details(order.client_order_id)
    assert final_details is not None
    assert len(final_details.fills) == 1
    assert final_details.fills[0].venue_filter_evaluation_id == first_evaluation_id
    assert provider.calls == 2
    assert module.store.reconcile("USDT").consistent
    await module.close()


@pytest.mark.asyncio
async def test_legacy_fill_without_venue_filter_evaluation_remains_reconcilable(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = str(tmp_path / "legacy-no-filter-evaluation.sqlite3")
    module, _source = make_module(
        instrument,
        clock,
        database_path=database_path,
    )
    order = make_order(instrument, clock, "legacy-no-filter-evaluation")
    result = await module.submit_order(order)
    assert result.status is OrderStatus.FILLED
    details = await module.get_order_details(order.client_order_id)
    assert details is not None and len(details.fills) == 1
    assert details.fills[0].venue_filter_evaluation_id is not None

    module.store._connection.execute(
        "UPDATE paper_fills SET venue_filter_evaluation_id = NULL WHERE client_order_id = ?",
        (order.client_order_id,),
    )
    module.store._connection.commit()
    legacy_details = await module.get_order_details(order.client_order_id)
    assert legacy_details is not None
    assert legacy_details.fills[0].venue_filter_evaluation_id is None
    assert module.store.reconcile("USDT").consistent
    await module.close()

    reopened, _ = make_module(
        instrument,
        clock,
        database_path=database_path,
    )
    restored = await reopened.get_order_details(order.client_order_id)
    assert restored is not None
    assert restored.fills[0].venue_filter_evaluation_id is None
    assert reopened.store.reconcile("USDT").consistent
    await reopened.close()


@pytest.mark.asyncio
async def test_open_buy_without_ask_resumes_once_after_restart(tmp_path) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    database_path = str(tmp_path / "open-buy-restart.sqlite3")
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
        fee_rate=Decimal("0.001"),
    )
    order = make_order(instrument, clock, "open-buy-restart")
    source.set_quote(instrument, last="100", bid="99", ask=None)

    waiting = await module.submit_order(order)

    assert waiting.status is OrderStatus.OPEN
    assert waiting.filled_quantity == Decimal("0")
    pending = await module.get_order_details(order.client_order_id)
    assert pending is not None
    assert pending.fills == ()
    await module.close()

    clock.advance(timedelta(seconds=1))
    restarted, restarted_source = make_module(
        instrument,
        clock,
        database_path=database_path,
        fee_rate=Decimal("0.001"),
    )
    restored = await restarted.get_order_details(order.client_order_id)
    assert restored is not None
    assert restored.result.status is OrderStatus.OPEN
    assert restored.fills == ()

    # Replaying the same client order identity returns the persisted OPEN state;
    # it does not place an additional order or fill before the matcher cycle.
    retry = await restarted.submit_order(order)
    assert retry == restored.result
    retry_details = await restarted.get_order_details(order.client_order_id)
    assert retry_details is not None
    assert retry_details.fills == ()

    restarted_source.set_quote(
        instrument,
        last="101",
        bid="100",
        ask="102",
        observed_at=clock.now_utc(),
    )
    resumed = (await restarted.process_open_orders())[0]

    assert resumed.status is OrderStatus.FILLED
    assert resumed.filled_quantity == Decimal("1")
    details = await restarted.get_order_details(order.client_order_id)
    assert details is not None
    assert len(details.fills) == 1
    assert details.fills[0].quote_observed_at == clock.now_utc()
    assert details.fills[0].reference_price == Decimal("102")
    assert details.fills[0].fee_amount == Decimal("0.102")
    assert (await restarted.get_position(instrument)).quantity == Decimal("1")
    assert restarted.store._connection.execute(
        "SELECT COUNT(*) FROM paper_orders WHERE client_order_id = ?",
        (order.client_order_id,),
    ).fetchone()[0] == 1
    assert restarted.reconciliation_report().consistent
    await restarted.close()


@pytest.mark.asyncio
async def test_completed_paper_fill_replay_is_rejected_and_reconcile_is_read_only() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
    )
    order = make_order(instrument, clock, "completed-fill-replay")
    assert module.store.create_order(order, clock.now_utc())
    ticker = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc(),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )

    first = module.store.apply_fill(
        order,
        quantity=Decimal("1"),
        price=Decimal("101"),
        fee=Decimal("0.101"),
        mark_price=Decimal("100"),
        filled_at=clock.now_utc(),
        ticker=ticker,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("0"),
    )
    assert first.result.status is OrderStatus.FILLED
    before_replay = _paper_money_snapshot(module)
    order_changes_before_replay = module.store._connection.total_changes

    with pytest.raises(TradingExecutionError, match="Only an open paper order can receive a fill"):
        module.store.apply_fill(
            order,
            quantity=Decimal("1"),
            price=Decimal("101"),
            fee=Decimal("0.101"),
            mark_price=Decimal("100"),
            filled_at=clock.now_utc(),
            ticker=ticker,
            fee_rate=Decimal("0.001"),
            slippage_basis_points=Decimal("0"),
        )

    assert _paper_money_snapshot(module) == before_replay
    assert module.store._connection.total_changes == order_changes_before_replay
    retry = await module.submit_order(order)
    assert retry == first.result
    details = await module.get_order_details(order.client_order_id)
    assert details is not None
    assert len(details.fills) == 1

    changes_before_audit = module.store._connection.total_changes
    first_report = module.reconciliation_report()
    second_report = module.reconciliation_report()
    assert first_report.consistent
    assert second_report.consistent
    assert second_report.audited_at >= first_report.audited_at
    assert replace(second_report, audited_at=first_report.audited_at) == first_report
    assert module.store._connection.total_changes == changes_before_audit
    assert _paper_money_snapshot(module) == before_replay
    await module.close()


@pytest.mark.asyncio
async def test_fill_accepts_inclusive_submission_and_fill_timestamp_boundaries() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _source = make_module(instrument, clock)
    submitted_at = clock.now_utc()
    order = make_order(instrument, clock, "inclusive-fill-time-boundary")
    assert module.store.create_order(order, submitted_at)
    ticker = MarketTicker(
        instrument=instrument,
        observed_at=submitted_at,
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )

    details = module.store.apply_fill(
        order,
        quantity=Decimal("1"),
        price=Decimal("101"),
        fee=Decimal("0"),
        mark_price=Decimal("100"),
        filled_at=submitted_at,
        ticker=ticker,
        fee_rate=Decimal("0"),
        slippage_basis_points=Decimal("0"),
    )

    assert details.result.status is OrderStatus.FILLED
    assert len(details.fills) == 1
    assert details.fills[0].quote_observed_at == submitted_at
    assert details.fills[0].filled_at == submitted_at
    assert module.reconciliation_report().consistent
    await module.close()


@pytest.mark.asyncio
async def test_ticker_freshness_boundary_is_inclusive_and_just_over_is_stale() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, _source = make_module(instrument, clock)
    boundary_quote = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc() - timedelta(seconds=10),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    module._validate_market_ticker(instrument, boundary_quote)

    just_stale_quote = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc() - timedelta(seconds=10, microseconds=1),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    with pytest.raises(PaperPortfolioError, match="Market ticker is stale"):
        module._validate_market_ticker(instrument, just_stale_quote)

    future_tolerance_boundary = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc() + timedelta(seconds=5),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    module._validate_market_ticker(instrument, future_tolerance_boundary)

    beyond_future_tolerance = MarketTicker(
        instrument=instrument,
        observed_at=clock.now_utc() + timedelta(seconds=5, microseconds=1),
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )
    with pytest.raises(PaperPortfolioError, match="Market ticker is dated in the future"):
        module._validate_market_ticker(instrument, beyond_future_tolerance)
    await module.close()




@pytest.mark.asyncio
async def test_execution_diagnostics_decompose_partial_buy_latency_and_survive_restart(
    tmp_path,
) -> None:
    instrument = make_instrument(price_increment=Decimal("0.1"))
    clock = FakeClock()
    database_path = str(tmp_path / "execution-diagnostics.sqlite3")
    module, source = make_module(
        instrument,
        clock,
        database_path=database_path,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("10"),
        maximum_fill_quantity_per_tick=Decimal("0.5"),
    )
    source.set_quote(instrument, last="100", bid="99", ask=None)
    pending = await module.submit_order(
        make_order(instrument, clock, "diagnostic-partial-buy", quantity="1")
    )
    assert pending.status is OrderStatus.OPEN

    clock.advance(timedelta(seconds=2))
    source.set_quote(
        instrument,
        last="100",
        bid="99",
        ask="101",
        observed_at=clock.now_utc() - timedelta(seconds=1),
    )
    first_result = (await module.process_open_orders())[0]
    assert first_result.status is OrderStatus.PARTIALLY_FILLED

    clock.advance(timedelta(seconds=2))
    source.set_quote(
        instrument,
        last="110",
        bid="109",
        ask="111",
        observed_at=clock.now_utc() - timedelta(seconds=1),
    )
    second_result = (await module.process_open_orders())[0]
    assert second_result.status is OrderStatus.FILLED

    diagnostics = await module.get_order_execution_diagnostics(
        "diagnostic-partial-buy"
    )
    assert diagnostics is not None
    assert diagnostics.fill_count == 2
    assert diagnostics.total_filled_quantity == Decimal("1")
    assert diagnostics.first_fill == diagnostics.fill_slices[0]
    assert [
        (
            item.submission_to_quote_ms,
            item.quote_to_fill_ms,
            item.submission_to_fill_ms,
        )
        for item in diagnostics.fill_slices
    ] == [(1000, 1000, 2000), (3000, 1000, 4000)]
    assert diagnostics.submission_to_quote.weighted_mean_ms == Decimal("2000")
    assert diagnostics.quote_to_fill.weighted_mean_ms == Decimal("1000")
    assert diagnostics.submission_to_fill.weighted_mean_ms == Decimal("3000")
    assert diagnostics.submission_to_fill.covered_fill_count == 2
    assert diagnostics.submission_to_fill.unknown_fill_count == 0
    assert diagnostics.submission_to_fill.covered_quantity == Decimal("1")
    assert diagnostics.submission_to_fill.unknown_quantity == Decimal("0")

    first_fill = diagnostics.fill_slices[0]
    assert first_fill.midquote_price == Decimal("100")
    assert first_fill.spread_crossing_cost == Decimal("1")
    assert first_fill.execution_residual == Decimal("0.2")
    assert first_fill.all_in_unit_debit == Decimal("101.3012")
    assert first_fill.all_in_unit_proceeds is None

    await module.close()
    reopened, _ = make_module(
        instrument,
        clock,
        database_path=database_path,
        fee_rate=Decimal("0.009"),
        slippage_basis_points=Decimal("90"),
    )
    restored = await reopened.get_order_execution_diagnostics(
        "diagnostic-partial-buy"
    )
    assert restored == diagnostics
    await reopened.close()


@pytest.mark.asyncio
async def test_execution_diagnostics_use_sell_bid_and_leave_missing_midquote_unknown() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        fee_rate=Decimal("0.001"),
        slippage_basis_points=Decimal("0"),
    )
    source.set_quote(instrument, last="100", bid="99", ask="101")
    opened = await module.submit_order(
        make_order(instrument, clock, "diagnostic-sell-open")
    )
    assert opened.status is OrderStatus.FILLED

    source.set_quote(instrument, last="101", bid="100", ask=None)
    closed = await module.submit_order(
        make_order(
            instrument,
            clock,
            "diagnostic-sell-close",
            side=OrderSide.SELL,
            reduce_only=True,
        )
    )
    assert closed.status is OrderStatus.FILLED
    diagnostics = await module.get_order_execution_diagnostics(
        "diagnostic-sell-close"
    )
    assert diagnostics is not None
    assert diagnostics.side is OrderSide.SELL
    sell_fill = diagnostics.first_fill
    assert sell_fill is not None
    assert sell_fill.midquote_price is None
    assert sell_fill.spread_crossing_cost is None
    assert sell_fill.execution_residual == Decimal("0")
    assert sell_fill.all_in_unit_debit is None
    assert sell_fill.all_in_unit_proceeds == Decimal("99.9")
    await module.close()


@pytest.mark.asyncio
async def test_execution_diagnostics_keep_missing_timestamps_unknown_and_unfilled_orders_empty(
) -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    source.set_quote(instrument, last="100", bid="99", ask=None)
    pending = await module.submit_order(
        make_order(instrument, clock, "diagnostic-unfilled")
    )
    assert pending.status is OrderStatus.OPEN
    pending_diagnostics = await module.get_order_execution_diagnostics(
        "diagnostic-unfilled"
    )
    assert pending_diagnostics is not None
    assert pending_diagnostics.fill_count == 0
    assert pending_diagnostics.first_fill is None
    assert pending_diagnostics.submission_to_fill.weighted_mean_ms is None
    assert pending_diagnostics.submission_to_fill.unknown_fill_count == 0

    source.set_quote(instrument, last="100", bid="99", ask="101")
    filled = await module.submit_order(
        make_order(instrument, clock, "diagnostic-missing-time")
    )
    assert filled.status is OrderStatus.FILLED
    details = module.store.get_order_details("diagnostic-missing-time")
    assert details is not None
    assert details.persisted_submitted_at is not None
    original = await module.get_order_execution_diagnostics(
        "diagnostic-missing-time"
    )
    assert original is not None and original.first_fill is not None

    without_parent_time = replace(details, persisted_submitted_at=None)
    no_parent_diagnostics = build_paper_order_execution_diagnostics(without_parent_time)
    assert no_parent_diagnostics.submission_to_quote.weighted_mean_ms is None
    assert no_parent_diagnostics.submission_to_fill.weighted_mean_ms is None
    assert no_parent_diagnostics.quote_to_fill.weighted_mean_ms == Decimal("0")
    assert no_parent_diagnostics.submission_to_quote.unknown_quantity == Decimal("1")

    missing_quote_time_fill = replace(
        details.fills[0],
        quote_observed_at=None,
    )
    missing_quote_time = build_paper_order_execution_diagnostics(
        replace(details, fills=(missing_quote_time_fill,))
    )
    assert missing_quote_time.submission_to_quote.weighted_mean_ms is None
    assert missing_quote_time.quote_to_fill.weighted_mean_ms is None
    assert missing_quote_time.submission_to_fill.weighted_mean_ms == Decimal("0")
    assert missing_quote_time.fill_slices[0].midquote_price == Decimal("100")

    legacy_fill = replace(
        details.fills[0],
        quote_observed_at=None,
        quote_bid_price=None,
        quote_ask_price=None,
        quote_last_price=None,
        reference_price=None,
        fee_rate=None,
        slippage_basis_points=None,
    )
    legacy_details = replace(details, fills=(legacy_fill,))
    legacy_diagnostics = build_paper_order_execution_diagnostics(legacy_details)
    assert legacy_diagnostics.submission_to_quote.weighted_mean_ms is None
    assert legacy_diagnostics.quote_to_fill.weighted_mean_ms is None
    assert legacy_diagnostics.submission_to_fill.weighted_mean_ms == Decimal("0")
    assert legacy_diagnostics.fill_slices[0].execution_residual is None

    missing_fill_time = replace(details.fills[0], filled_at=None)
    missing_fill_details = replace(details, fills=(missing_fill_time,))
    missing_fill_diagnostics = build_paper_order_execution_diagnostics(
        missing_fill_details
    )
    assert missing_fill_diagnostics.submission_to_quote.weighted_mean_ms == Decimal("0")
    assert missing_fill_diagnostics.quote_to_fill.weighted_mean_ms is None
    assert missing_fill_diagnostics.submission_to_fill.weighted_mean_ms is None
    await module.close()


@pytest.mark.asyncio
async def test_execution_diagnostics_reject_inconsistent_time_and_order_provenance() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    source.set_quote(instrument, last="100", bid="99", ask="101")
    result = await module.submit_order(
        make_order(instrument, clock, "diagnostic-tamper")
    )
    assert result.status is OrderStatus.FILLED
    details = module.store.get_order_details("diagnostic-tamper")
    assert details is not None and details.persisted_submitted_at is not None
    fill = details.fills[0]
    assert fill.filled_at is not None and fill.quote_observed_at is not None

    before_submission = replace(
        fill,
        quote_observed_at=details.persisted_submitted_at - timedelta(milliseconds=1),
    )
    with pytest.raises(PaperPortfolioError, match="quote_before_submission"):
        build_paper_order_execution_diagnostics(
            replace(details, fills=(before_submission,))
        )

    after_fill = replace(
        fill,
        quote_observed_at=fill.filled_at + timedelta(milliseconds=1),
    )
    with pytest.raises(PaperPortfolioError, match="quote_after_fill"):
        build_paper_order_execution_diagnostics(replace(details, fills=(after_fill,)))

    wrong_order = replace(fill, client_order_id="different-order")
    with pytest.raises(PaperPortfolioError, match="parent_order_identity_mismatch"):
        build_paper_order_execution_diagnostics(replace(details, fills=(wrong_order,)))

    wrong_side = replace(fill, side=OrderSide.SELL)
    with pytest.raises(PaperPortfolioError, match="side_mismatch"):
        build_paper_order_execution_diagnostics(replace(details, fills=(wrong_side,)))

    future_fill = replace(
        fill,
        filled_at=details.result.updated_at + timedelta(milliseconds=1),
    )
    with pytest.raises(PaperPortfolioError, match="after_order_update"):
        build_paper_order_execution_diagnostics(replace(details, fills=(future_fill,)))

    wrong_fee = replace(fill, fee_rate=Decimal("0.01"))
    with pytest.raises(PaperPortfolioError, match="fee_or_amount_invalid"):
        build_paper_order_execution_diagnostics(replace(details, fills=(wrong_fee,)))

    capped_order = replace(
        details.request,
        maximum_entry_unit_cost=Decimal("100.5"),
    )
    with pytest.raises(PaperPortfolioError, match="entry_cap_invalid"):
        build_paper_order_execution_diagnostics(
            replace(details, request=capped_order)
        )
    legacy_fill = replace(
        fill,
        quote_observed_at=None,
        quote_bid_price=None,
        quote_ask_price=None,
        quote_last_price=None,
        reference_price=None,
        fee_rate=None,
        slippage_basis_points=None,
    )
    capped_legacy_order = replace(
        details.request,
        maximum_entry_unit_cost=Decimal("200"),
    )
    with pytest.raises(PaperPortfolioError, match="capped_buy_provenance_missing"):
        build_paper_order_execution_diagnostics(
            replace(
                details,
                request=capped_legacy_order,
                fills=(legacy_fill,),
            )
        )
    await module.close()


@pytest.mark.asyncio
async def test_protective_exit_diagnostics_preserve_pre_submission_quote() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        slippage_basis_points=Decimal("0"),
    )
    source.set_quote(instrument, last="100", bid="99", ask="101")
    opened = await module.submit_order(
        make_order(instrument, clock, "diagnostic-protective-prefetch-open")
    )
    assert opened.status is OrderStatus.FILLED
    await module.set_exit_plan(instrument, stop_loss_price=Decimal("96"))

    quote_observed_at = clock.now_utc() - timedelta(seconds=1)
    trigger_quote = MarketTicker(
        instrument=instrument,
        observed_at=quote_observed_at,
        last_price=Decimal("95"),
        bid_price=Decimal("94"),
        ask_price=Decimal("96"),
    )
    selected_quote = MarketTicker(
        instrument=instrument,
        observed_at=quote_observed_at,
        last_price=Decimal("95"),
        bid_price=Decimal("94"),
        ask_price=Decimal("96"),
    )
    source.queue_tickers(trigger_quote, selected_quote)

    exits = await module.process_protective_exits(advance_open_orders=False)

    assert len(exits) == 1
    details = await module.get_order_details(exits[0].client_order_id)
    assert exits[0].status is OrderStatus.FILLED, (
        details.rejection_reasons if details is not None else "protective exit details missing"
    )
    assert details is not None
    assert details.is_protective_exit is True
    assert details.persisted_submitted_at == clock.now_utc()
    assert len(details.fills) == 1
    assert details.fills[0].quote_observed_at == quote_observed_at

    diagnostics = await module.get_order_execution_diagnostics(
        exits[0].client_order_id
    )
    assert diagnostics is not None
    assert diagnostics.first_fill is not None
    fill = diagnostics.first_fill
    assert fill.quote_observed_at == quote_observed_at
    assert fill.quote_selected_before_submission is True
    assert fill.submission_to_quote_ms is None
    assert fill.quote_to_fill_ms == 1000
    assert fill.submission_to_fill_ms == 0
    assert diagnostics.submission_to_quote.weighted_mean_ms is None
    assert diagnostics.submission_to_quote.covered_fill_count == 0
    assert diagnostics.submission_to_quote.unknown_fill_count == 1
    assert diagnostics.submission_to_quote.unknown_quantity == Decimal("1")
    assert fill.midquote_price == Decimal("95")
    assert fill.spread_crossing_cost == Decimal("1")
    assert fill.execution_residual == Decimal("0")
    assert fill.all_in_unit_proceeds is not None
    await module.close()


@pytest.mark.asyncio
async def test_execution_diagnostics_normalise_offset_timestamps_to_utc() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    source.set_quote(instrument, last="100", bid="99", ask="101")
    result = await module.submit_order(
        make_order(instrument, clock, "diagnostic-timezone")
    )
    assert result.status is OrderStatus.FILLED
    details = module.store.get_order_details("diagnostic-timezone")
    assert details is not None
    original = await module.get_order_execution_diagnostics("diagnostic-timezone")
    assert original is not None
    assert details.persisted_submitted_at is not None
    fill = details.fills[0]
    assert fill.quote_observed_at is not None and fill.filled_at is not None
    offset = timezone(timedelta(hours=5))
    offset_details = replace(
        details,
        persisted_submitted_at=details.persisted_submitted_at.astimezone(offset),
        fills=(
            replace(
                fill,
                quote_observed_at=fill.quote_observed_at.astimezone(offset),
                filled_at=fill.filled_at.astimezone(offset),
            ),
        ),
    )
    assert build_paper_order_execution_diagnostics(offset_details) == original
    await module.close()



@pytest.mark.asyncio
async def test_execution_diagnostics_report_zero_spread_without_inventing_cost() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(instrument, clock)
    source.set_quote(instrument, last="100", bid="100", ask="100")
    result = await module.submit_order(
        make_order(instrument, clock, "diagnostic-zero-spread")
    )
    assert result.status is OrderStatus.FILLED
    diagnostics = await module.get_order_execution_diagnostics(
        "diagnostic-zero-spread"
    )
    assert diagnostics is not None and diagnostics.first_fill is not None
    assert diagnostics.first_fill.midquote_price == Decimal("100")
    assert diagnostics.first_fill.spread_crossing_cost == Decimal("0")
    assert diagnostics.first_fill.execution_residual == Decimal("0")
    await module.close()


@pytest.mark.asyncio
async def test_partial_buy_residual_fills_after_unrepresented_deadline() -> None:
    instrument = make_instrument()
    clock = FakeClock()
    module, source = make_module(
        instrument,
        clock,
        maximum_fill_quantity_per_tick=Decimal("0.5"),
        order_expiry_seconds=3600,
    )
    # Synthetic opportunity boundary only: the current OrderRequest has no
    # field for this deadline, so it is deliberately not passed to execution.
    synthetic_intent_expires_at = clock.now_utc() + timedelta(seconds=5)
    order = make_order(
        instrument,
        clock,
        "late-partial-intent",
        order_type=OrderType.LIMIT,
        limit_price="90",
    )
    opened = await module.submit_order(order)
    assert opened.status is OrderStatus.OPEN

    clock.advance(timedelta(seconds=2))
    source.set_quote(instrument, last="90", bid="89", ask="90")
    first_slice = (await module.process_open_orders())[0]
    assert first_slice.status is OrderStatus.PARTIALLY_FILLED
    assert first_slice.filled_quantity == Decimal("0.5")

    clock.advance(timedelta(seconds=4))
    assert clock.now_utc() >= synthetic_intent_expires_at
    source.set_quote(instrument, last="90", bid="89", ask="90")
    resumed = (await module.process_open_orders())[0]

    assert resumed.status is OrderStatus.FILLED
    assert resumed.filled_quantity == Decimal("1")
    details = module.store.get_order_details(order.client_order_id)
    assert details is not None
    assert len(details.fills) == 2
    assert details.fills[0].filled_at < synthetic_intent_expires_at
    assert details.fills[1].filled_at >= synthetic_intent_expires_at
    await module.close()
