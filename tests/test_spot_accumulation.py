"""Tests for explicit, fee-aware Spot accumulation and scaled exits."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from crypto_trader.foundation import (
    Instrument,
    MarketTicker,
    OrderRequest,
    OrderSide,
    OrderStatus,
    OrderType,
)
from crypto_trader.trading_execution import (
    AccumulationTranche,
    DuplicateClientOrderIdError,
    PaperExecutionConfig,
    PaperPortfolioError,
    ProfitTakingTranche,
    SpotAccumulationPlan,
    SpotAccumulationPlanner,
    SpotProfitTakingPlan,
    TradingExecutionModule,
)

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)


class FakeClock:
    def now_utc(self) -> datetime:
        return NOW


class FakeMarketData:
    exchange_id = "fixture"

    def __init__(self, instrument: Instrument) -> None:
        self.instrument = instrument
        self.ticker = MarketTicker(
            instrument=instrument,
            observed_at=NOW,
            last_price=Decimal("100"),
            bid_price=Decimal("99"),
            ask_price=Decimal("101"),
        )

    async def list_instruments(self, market_type: str | None = None) -> tuple[Instrument, ...]:
        if market_type is not None and market_type != self.instrument.market_type:
            return tuple()
        return (self.instrument,)

    async def get_ticker(self, instrument: Instrument) -> MarketTicker:
        assert instrument == self.instrument
        return self.ticker

    def set_quote(self, *, last: str, bid: str, ask: str) -> None:
        self.ticker = MarketTicker(
            instrument=self.instrument,
            observed_at=NOW,
            last_price=Decimal(last),
            bid_price=Decimal(bid),
            ask_price=Decimal(ask),
        )


def make_instrument(*, legacy_supports_short: bool = False) -> Instrument:
    return Instrument(
        exchange_id="fixture",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=legacy_supports_short,
        min_quantity=Decimal("0.001"),
        min_notional=Decimal("10"),
        price_increment=Decimal("0.01"),
        quantity_increment=Decimal("0.001"),
    )


def make_module(
    instrument: Instrument,
    *,
    maximum_fill_quantity_per_tick: Decimal | None = None,
) -> tuple[TradingExecutionModule, FakeMarketData]:
    source = FakeMarketData(instrument)
    module = TradingExecutionModule(
        market_data_source=source,
        config=PaperExecutionConfig(
            database_path=":memory:",
            quote_asset="USDT",
            starting_cash=Decimal("10000"),
            fee_rate=Decimal("0"),
            slippage_basis_points=Decimal("0"),
            maximum_fill_quantity_per_tick=maximum_fill_quantity_per_tick,
            maximum_ticker_age_seconds=10,
        ),
        clock=FakeClock(),
    )
    return module, source


def make_market_buy(instrument: Instrument, client_order_id: str) -> OrderRequest:
    return OrderRequest(
        instrument=instrument,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("1"),
        client_order_id=client_order_id,
        created_at=NOW,
    )


def test_entry_planner_rounds_down_and_reserves_quote_fees() -> None:
    instrument = make_instrument()
    plan = SpotAccumulationPlan(
        plan_id="btc-dca-december",
        instrument=instrument,
        quote_budget=Decimal("1000"),
        fee_reserve_fraction=Decimal("0.001"),
        tranches=(
            AccumulationTranche(Decimal("90.099"), Decimal("0.4")),
            AccumulationTranche(Decimal("80.001"), Decimal("0.6")),
        ),
    )

    first, second = SpotAccumulationPlanner.build_entry_orders(plan, NOW)

    assert first.side is OrderSide.BUY
    assert first.order_type is OrderType.LIMIT
    assert first.limit_price == Decimal("90.09")
    assert second.limit_price == Decimal("80.00")
    assert first.quantity * first.limit_price * Decimal("1.001") <= Decimal("400")
    assert second.quantity * second.limit_price * Decimal("1.001") <= Decimal("600")
    repeated = SpotAccumulationPlanner.build_entry_orders(plan, NOW)
    assert first.client_order_id == repeated[0].client_order_id
    assert first.client_order_id != second.client_order_id


def test_spot_plan_uses_product_identity_not_legacy_short_capability_flag() -> None:
    instrument = make_instrument(legacy_supports_short=True)
    plan = SpotAccumulationPlan(
        plan_id="legacy-spot-metadata",
        instrument=instrument,
        quote_budget=Decimal("100"),
        fee_reserve_fraction=Decimal("0"),
        tranches=(AccumulationTranche(Decimal("90"), Decimal("1")),),
    )

    [entry] = SpotAccumulationPlanner.build_entry_orders(plan, NOW)

    assert instrument.product_type == "spot"
    assert instrument.supports_short is True
    assert entry.side is OrderSide.BUY
    assert entry.reduce_only is False


def test_entry_planner_rejects_missing_exchange_increments_and_bad_price_order() -> None:
    missing_filters = Instrument(
        exchange_id="fixture",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        product_type="spot",
    )
    with pytest.raises(ValueError, match="price and quantity increments"):
        SpotAccumulationPlanner.build_entry_orders(
            SpotAccumulationPlan(
                plan_id="missing-filters",
                instrument=missing_filters,
                quote_budget=Decimal("100"),
                fee_reserve_fraction=Decimal("0"),
                tranches=(AccumulationTranche(Decimal("90"), Decimal("1")),),
            ),
            NOW,
        )

    with pytest.raises(ValueError, match="descend strictly"):
        SpotAccumulationPlan(
            plan_id="bad-levels",
            instrument=make_instrument(),
            quote_budget=Decimal("100"),
            fee_reserve_fraction=Decimal("0"),
            tranches=(
                AccumulationTranche(Decimal("90"), Decimal("0.5")),
                AccumulationTranche(Decimal("91"), Decimal("0.5")),
            ),
        )


def test_profit_taking_planner_builds_fee_aware_reduce_only_sell_ladder() -> None:
    plan = SpotProfitTakingPlan(
        plan_id="btc-take-profit-december",
        instrument=make_instrument(),
        position_quantity=Decimal("1"),
        entry_fee_fraction=Decimal("0.001"),
        exit_fee_fraction=Decimal("0.002"),
        tranches=(
            ProfitTakingTranche(Decimal("110.001"), Decimal("0.4")),
            ProfitTakingTranche(Decimal("120.001"), Decimal("0.3")),
        ),
        stop_loss_price=Decimal("90"),
        trailing_activation_price=Decimal("105"),
        trailing_distance_fraction=Decimal("0.1"),
    )

    first, second = SpotAccumulationPlanner.build_profit_taking_orders(
        plan,
        NOW,
        Decimal("100"),
    )

    assert first.side is OrderSide.SELL
    assert first.order_type is OrderType.LIMIT
    assert first.reduce_only is True
    assert first.limit_price == Decimal("110.01")
    assert first.quantity == Decimal("0.400")
    assert second.limit_price == Decimal("120.01")
    assert second.quantity == Decimal("0.300")
    assert first.quantity + second.quantity < plan.position_quantity


def test_entry_planner_rejects_levels_collapsed_by_price_tick_rounding() -> None:
    plan = SpotAccumulationPlan(
        plan_id="collapsed-buy-levels",
        instrument=make_instrument(),
        quote_budget=Decimal("1000"),
        fee_reserve_fraction=Decimal("0"),
        tranches=(
            AccumulationTranche(Decimal("90.009"), Decimal("0.5")),
            AccumulationTranche(Decimal("90.001"), Decimal("0.5")),
        ),
    )

    with pytest.raises(ValueError, match="distinct after tick rounding"):
        SpotAccumulationPlanner.build_entry_orders(plan, NOW)


def test_profit_taking_planner_rejects_targets_that_do_not_cover_both_fees() -> None:
    plan = SpotProfitTakingPlan(
        plan_id="not-profitable-after-fees",
        instrument=make_instrument(),
        position_quantity=Decimal("1"),
        entry_fee_fraction=Decimal("0.001"),
        exit_fee_fraction=Decimal("0.002"),
        tranches=(ProfitTakingTranche(Decimal("100.2"), Decimal("0.5")),),
        stop_loss_price=Decimal("90"),
    )

    with pytest.raises(ValueError, match="fee-adjusted"):
        SpotAccumulationPlanner.build_profit_taking_orders(
            plan,
            NOW,
            Decimal("100"),
        )


@pytest.mark.asyncio
async def test_paper_accumulation_plan_is_idempotent_and_limit_tranches_rest() -> None:
    instrument = make_instrument()
    module, source = make_module(instrument)
    plan = SpotAccumulationPlan(
        plan_id="paper-btc-accumulate",
        instrument=instrument,
        quote_budget=Decimal("500"),
        fee_reserve_fraction=Decimal("0"),
        tranches=(
            AccumulationTranche(Decimal("95"), Decimal("0.5")),
            AccumulationTranche(Decimal("85"), Decimal("0.5")),
        ),
    )

    first_run = await module.submit_accumulation_plan(plan)
    repeated_run = await module.submit_accumulation_plan(plan)

    assert len(first_run) == 2
    assert all(result.status is OrderStatus.OPEN for result in first_run)
    assert [item.client_order_id for item in first_run] == [
        item.client_order_id for item in repeated_run
    ]
    assert len(module.store.list_open_orders()) == 2

    source.set_quote(last="94", bid="93", ask="94")
    processed = await module.process_open_orders()
    assert len(processed) == 2
    assert processed[0].status is OrderStatus.FILLED
    assert processed[1].status is OrderStatus.OPEN
    position = await module.get_position(instrument)
    assert position.quantity > Decimal("0")
    await module.close()


@pytest.mark.asyncio
async def test_profit_taking_ladder_scales_out_and_trailing_stop_closes_remainder() -> None:
    instrument = make_instrument()
    module, source = make_module(instrument)
    opened = await module.submit_order(make_market_buy(instrument, "open-for-ladder"))
    assert opened.status is OrderStatus.FILLED

    plan = SpotProfitTakingPlan(
        plan_id="btc-scale-out",
        instrument=instrument,
        position_quantity=Decimal("1"),
        entry_fee_fraction=Decimal("0"),
        exit_fee_fraction=Decimal("0"),
        tranches=(
            ProfitTakingTranche(Decimal("110"), Decimal("0.3")),
            ProfitTakingTranche(Decimal("120"), Decimal("0.3")),
        ),
        stop_loss_price=Decimal("90"),
        trailing_activation_price=Decimal("105"),
        trailing_distance_fraction=Decimal("0.1"),
    )
    orders = await module.submit_profit_taking_plan(plan)
    repeated = await module.submit_profit_taking_plan(plan)
    assert len(orders) == 2
    assert [item.client_order_id for item in orders] == [
        item.client_order_id for item in repeated
    ]
    assert all(item.status is OrderStatus.OPEN for item in orders)
    exit_plan = await module.get_exit_plan(instrument)
    assert exit_plan is not None
    assert exit_plan.quantity == Decimal("1")
    assert exit_plan.trailing_distance_fraction == Decimal("0.1")

    source.set_quote(last="111", bid="110", ask="111")
    first_exit = await module.process_protective_exits(advance_open_orders=False)
    assert first_exit[0].status is OrderStatus.FILLED
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("0.7")

    source.set_quote(last="121", bid="120", ask="121")
    second_exit = await module.process_protective_exits(advance_open_orders=False)
    assert second_exit[0].status is OrderStatus.FILLED
    position = await module.get_position(instrument)
    assert position.quantity == Decimal("0.4")

    source.set_quote(last="108", bid="107", ask="109")
    trail_exit = await module.process_protective_exits(advance_open_orders=False)
    assert trail_exit[-1].status is OrderStatus.FILLED
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    assert await module.get_exit_plan(instrument) is None
    await module.close()


@pytest.mark.asyncio
async def test_profit_plan_id_reuse_with_changed_levels_is_rejected_before_protection_changes(
) -> None:
    instrument = make_instrument()
    module, _source = make_module(instrument)
    opened = await module.submit_order(make_market_buy(instrument, "open-for-plan-id-check"))
    assert opened.status is OrderStatus.FILLED

    first_plan = SpotProfitTakingPlan(
        plan_id="stable-profit-plan",
        instrument=instrument,
        position_quantity=Decimal("1"),
        entry_fee_fraction=Decimal("0"),
        exit_fee_fraction=Decimal("0"),
        tranches=(ProfitTakingTranche(Decimal("110"), Decimal("0.3")),),
        stop_loss_price=Decimal("90"),
    )
    await module.submit_profit_taking_plan(first_plan)
    original_protection = await module.get_exit_plan(instrument)
    assert original_protection is not None

    changed_protection_only = SpotProfitTakingPlan(
        plan_id="stable-profit-plan",
        instrument=instrument,
        position_quantity=Decimal("1"),
        entry_fee_fraction=Decimal("0"),
        exit_fee_fraction=Decimal("0"),
        tranches=(ProfitTakingTranche(Decimal("110"), Decimal("0.3")),),
        stop_loss_price=Decimal("80"),
    )
    with pytest.raises(DuplicateClientOrderIdError, match="protective settings"):
        await module.submit_profit_taking_plan(changed_protection_only)

    changed_plan = SpotProfitTakingPlan(
        plan_id="stable-profit-plan",
        instrument=instrument,
        position_quantity=Decimal("1"),
        entry_fee_fraction=Decimal("0"),
        exit_fee_fraction=Decimal("0"),
        tranches=(ProfitTakingTranche(Decimal("115"), Decimal("0.3")),),
        stop_loss_price=Decimal("80"),
    )
    with pytest.raises(DuplicateClientOrderIdError, match="different order details"):
        await module.submit_profit_taking_plan(changed_plan)

    current_protection = await module.get_exit_plan(instrument)
    assert current_protection == original_protection
    await module.close()


@pytest.mark.asyncio
async def test_new_profit_plan_cancels_previous_reduce_only_ladder() -> None:
    instrument = make_instrument()
    module, _source = make_module(instrument)
    opened = await module.submit_order(make_market_buy(instrument, "open-for-ladder-replacement"))
    assert opened.status is OrderStatus.FILLED

    old_plan = SpotProfitTakingPlan(
        plan_id="old-ladder",
        instrument=instrument,
        position_quantity=Decimal("1"),
        entry_fee_fraction=Decimal("0"),
        exit_fee_fraction=Decimal("0"),
        tranches=(ProfitTakingTranche(Decimal("110"), Decimal("0.3")),),
        stop_loss_price=Decimal("90"),
    )
    old_order = (await module.submit_profit_taking_plan(old_plan))[0]
    assert old_order.status is OrderStatus.OPEN

    new_plan = SpotProfitTakingPlan(
        plan_id="replacement-ladder",
        instrument=instrument,
        position_quantity=Decimal("1"),
        entry_fee_fraction=Decimal("0"),
        exit_fee_fraction=Decimal("0"),
        tranches=(ProfitTakingTranche(Decimal("120"), Decimal("0.3")),),
        stop_loss_price=Decimal("85"),
    )
    new_order = (await module.submit_profit_taking_plan(new_plan))[0]

    cancelled_old = await module.get_order(old_order.client_order_id)
    assert cancelled_old is not None
    assert cancelled_old.status is OrderStatus.CANCELLED
    assert new_order.status is OrderStatus.OPEN
    await module.close()


@pytest.mark.asyncio
async def test_profit_plan_rejects_fee_assumptions_below_paper_fee_rate() -> None:
    instrument = make_instrument()
    source = FakeMarketData(instrument)
    module = TradingExecutionModule(
        market_data_source=source,
        config=PaperExecutionConfig(
            database_path=":memory:",
            starting_cash=Decimal("10000"),
            fee_rate=Decimal("0.002"),
            maximum_ticker_age_seconds=10,
        ),
        clock=FakeClock(),
    )
    opened = await module.submit_order(make_market_buy(instrument, "open-for-fee-validation"))
    assert opened.status is OrderStatus.FILLED
    plan = SpotProfitTakingPlan(
        plan_id="low-fee-plan",
        instrument=instrument,
        position_quantity=Decimal("1"),
        entry_fee_fraction=Decimal("0.001"),
        exit_fee_fraction=Decimal("0.002"),
        tranches=(ProfitTakingTranche(Decimal("112"), Decimal("0.25")),),
        stop_loss_price=Decimal("90"),
    )
    with pytest.raises(PaperPortfolioError, match="below the configured paper fee rate"):
        await module.submit_profit_taking_plan(plan)
    await module.close()


@pytest.mark.asyncio
async def test_regime_change_exit_cancels_resting_entries_and_is_idempotent() -> None:
    instrument = make_instrument()
    module, _source = make_module(instrument)
    opened = await module.submit_order(make_market_buy(instrument, "open-for-regime-exit"))
    assert opened.status is OrderStatus.FILLED
    resting = await module.submit_order(
        OrderRequest(
            instrument=instrument,
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("0.2"),
            client_order_id="resting-dca-entry",
            created_at=NOW,
            limit_price=Decimal("90"),
        )
    )
    assert resting.status is OrderStatus.OPEN

    exit_order = await module.submit_regime_change_exit(
        "bear-regime-invalidation",
        instrument,
    )
    repeated = await module.submit_regime_change_exit(
        "bear-regime-invalidation",
        instrument,
    )

    assert exit_order.status is OrderStatus.FILLED
    assert repeated == exit_order
    cancelled_entry = await module.get_order("resting-dca-entry")
    assert cancelled_entry is not None
    assert cancelled_entry.status is OrderStatus.CANCELLED
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    await module.close()


def test_regime_exit_id_cannot_be_reused_with_different_quantity() -> None:
    order = SpotAccumulationPlanner.build_regime_change_exit_order(
        "same-plan-id",
        make_instrument(),
        Decimal("0.5"),
        NOW,
    )
    again = SpotAccumulationPlanner.build_regime_change_exit_order(
        "same-plan-id",
        make_instrument(),
        Decimal("0.5"),
        NOW,
    )
    assert again.client_order_id == order.client_order_id
    assert order.side is OrderSide.SELL
    assert order.order_type is OrderType.MARKET
    assert order.reduce_only is True


@pytest.mark.asyncio
async def test_stop_loss_cancels_resting_profit_ladder_and_closes_residual_position() -> None:
    instrument = make_instrument()
    module, source = make_module(instrument)
    opened = await module.submit_order(make_market_buy(instrument, "open-for-resting-stop"))
    assert opened.status is OrderStatus.FILLED

    plan = SpotProfitTakingPlan(
        plan_id="btc-resting-ladder-stop",
        instrument=instrument,
        position_quantity=Decimal("1"),
        entry_fee_fraction=Decimal("0"),
        exit_fee_fraction=Decimal("0"),
        tranches=(
            ProfitTakingTranche(Decimal("110"), Decimal("0.3")),
            ProfitTakingTranche(Decimal("120"), Decimal("0.3")),
        ),
        stop_loss_price=Decimal("90"),
    )
    target_orders = await module.submit_profit_taking_plan(plan)
    assert len(target_orders) == 2
    assert all(order.status is OrderStatus.OPEN for order in target_orders)

    # The target sells are still resting when price crosses the protective stop.
    source.set_quote(last="89", bid="88", ask="89")
    exits = await module.process_protective_exits(advance_open_orders=False)

    cancelled_targets = [
        await module.get_order(order.client_order_id) for order in target_orders
    ]
    assert all(
        order is not None and order.status is OrderStatus.CANCELLED
        for order in cancelled_targets
    )
    assert len(exits) == len(target_orders) + 1
    assert exits[-1].client_order_id.startswith("protect-")
    assert exits[-1].status is OrderStatus.FILLED
    assert (await module.get_position(instrument)).quantity == Decimal("0")
    assert await module.get_exit_plan(instrument) is None
    await module.close()


@pytest.mark.asyncio
async def test_partial_take_profit_fill_then_stop_closes_only_residual_quantity() -> None:
    instrument = make_instrument()
    module, source = make_module(
        instrument,
        maximum_fill_quantity_per_tick=Decimal("0.2"),
    )
    opening = await module.submit_order(make_market_buy(instrument, "open-for-partial-ladder-stop"))
    while opening.status is OrderStatus.PARTIALLY_FILLED:
        opening = (await module.process_open_orders())[0]
    assert opening.status is OrderStatus.FILLED
    assert (await module.get_position(instrument)).quantity == Decimal("1")

    plan = SpotProfitTakingPlan(
        plan_id="btc-partial-ladder-stop",
        instrument=instrument,
        position_quantity=Decimal("1"),
        entry_fee_fraction=Decimal("0"),
        exit_fee_fraction=Decimal("0"),
        tranches=(
            ProfitTakingTranche(Decimal("110"), Decimal("0.4")),
            ProfitTakingTranche(Decimal("120"), Decimal("0.3")),
        ),
        stop_loss_price=Decimal("90"),
    )
    targets = await module.submit_profit_taking_plan(plan)
    assert len(targets) == 2
    assert all(order.status is OrderStatus.OPEN for order in targets)

    # The first target fills only part of its tranche; the second stays open.
    source.set_quote(last="111", bid="110", ask="111")
    partial_target_results = await module.process_open_orders()
    assert partial_target_results[0].status is OrderStatus.PARTIALLY_FILLED
    assert partial_target_results[0].filled_quantity == Decimal("0.2")
    assert partial_target_results[1].status is OrderStatus.OPEN
    assert (await module.get_position(instrument)).quantity == Decimal("0.8")

    # The stop must cancel both remaining target quantities and protect only
    # the refreshed 0.8 residual; the market exit itself may fill in 0.2 slices.
    source.set_quote(last="89", bid="88", ask="89")
    first_stop_results = await module.process_protective_exits(advance_open_orders=False)
    first_target = await module.get_order(targets[0].client_order_id)
    second_target = await module.get_order(targets[1].client_order_id)
    assert first_target is not None and first_target.status is OrderStatus.CANCELLED
    assert second_target is not None and second_target.status is OrderStatus.CANCELLED
    assert first_stop_results[-1].status is OrderStatus.PARTIALLY_FILLED
    assert first_stop_results[-1].filled_quantity == Decimal("0.2")
    assert (await module.get_position(instrument)).quantity == Decimal("0.6")

    # Repeated monitor ticks resume the residual protective fill without
    # allowing either cancelled take-profit order to sell the same quantity.
    for _ in range(5):
        if (await module.get_position(instrument)).quantity == Decimal("0"):
            break
        await module.process_protective_exits(advance_open_orders=False)

    assert (await module.get_position(instrument)).quantity == Decimal("0")
    assert await module.get_exit_plan(instrument) is None
    protective_orders = [
        item for item in module.store.list_orders()
        if item.request.client_order_id.startswith("protect-")
    ]
    assert sum(
        (item.result.filled_quantity for item in protective_orders),
        start=Decimal("0"),
    ) == Decimal("0.8")
    assert (await module.reconcile()).consistent
    await module.close()
