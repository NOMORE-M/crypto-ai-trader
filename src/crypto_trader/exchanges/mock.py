"""Deterministic in-memory exchange adapter for unit tests and simulations."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal

from ..foundation import (
    Clock,
    Instrument,
    MarketTicker,
    OrderRequest,
    OrderResult,
    OrderSide,
    OrderStatus,
    OrderType,
)
from ..market_intelligence import (
    Candle,
    ExchangeCapabilities,
    MarketExchangeAdapter,
    OrderBookSnapshot,
)
from .base import (
    HARD_MAXIMUM_ORDER_QUANTITY,
    ExchangeAccountSnapshot,
    ExchangeAdapterError,
    ExchangeBalance,
    ExchangeErrorCode,
    ExchangePosition,
    ExchangeReconciliationReport,
    FeeSchedule,
    RateLimit,
    SpotProtectiveOcoRequest,
    SpotProtectiveOcoResult,
    SpotProtectiveOrderLeg,
    SpotProtectiveOrderListStatus,
    SymbolRules,
)

_ZERO = Decimal("0")
_OPEN_STATUSES = {
    OrderStatus.PENDING,
    OrderStatus.OPEN,
    OrderStatus.PARTIALLY_FILLED,
}


class MockExchangeAdapter:
    """Mock adapter with deterministic order identity and explicit fill injection.

    The injected market source is used only for public market data. Orders and
    account state are kept in memory and never leave the process.
    """

    def __init__(
        self,
        market_data: MarketExchangeAdapter,
        clock: Clock,
        *,
        balances: Sequence[ExchangeBalance] = (),
        positions: Sequence[ExchangePosition] = (),
        symbol_rules: Sequence[SymbolRules] = (),
        fee_schedules: Sequence[FeeSchedule] = (),
        rate_limits: Sequence[RateLimit] = (),
        server_clock_offset: timedelta = timedelta(0),
    ) -> None:
        self._market_data = market_data
        self._clock = clock
        self._balances = {item.asset: item for item in balances}
        self._positions = {item.instrument: item for item in positions}
        self._rules = {item.instrument: item for item in symbol_rules}
        self._fees = {item.instrument: item for item in fee_schedules}
        self._rate_limits = tuple(rate_limits)
        self._server_clock_offset = server_clock_offset
        self._requests: dict[str, OrderRequest] = {}
        self._orders: dict[str, OrderResult] = {}
        self._protective_oco_requests: dict[str, SpotProtectiveOcoRequest] = {}
        self._protective_oco_results: dict[str, SpotProtectiveOcoResult] = {}
        self._protective_child_to_list: dict[str, str] = {}
        self._activated_protective_stops: set[str] = set()
        self._sequence = 0
        self._halted = False
        self._closed = False

    @property
    def exchange_id(self) -> str:
        return self._market_data.exchange_id

    @property
    def capabilities(self) -> ExchangeCapabilities:
        return self._market_data.capabilities

    async def list_instruments(self, market_type: str | None = None) -> Sequence[Instrument]:
        self._ensure_open()
        return await self._market_data.list_instruments(market_type)

    async def get_ticker(self, instrument: Instrument) -> MarketTicker:
        self._ensure_open()
        return await self._market_data.get_ticker(instrument)

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        self._ensure_open()
        return await self._market_data.get_ohlcv(
            instrument,
            timeframe,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
        )

    async def has_aggregate_trades(
        self,
        instrument: Instrument,
        start_time: datetime,
        end_time: datetime,
    ) -> bool:
        self._ensure_open()
        return await self._market_data.has_aggregate_trades(instrument, start_time, end_time)

    async def get_order_book(
        self,
        instrument: Instrument,
        limit: int = 20,
    ) -> OrderBookSnapshot:
        self._ensure_open()
        return await self._market_data.get_order_book(instrument, limit)

    async def submit_order(self, order: OrderRequest) -> OrderResult:
        self._ensure_open()
        existing = self._requests.get(order.client_order_id)
        if existing is not None:
            if existing != order:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.DUPLICATE_ORDER_ID,
                    "Client order ID was reused for a different order.",
                )
            return self._orders[order.client_order_id]
        if self._halted:
            raise ExchangeAdapterError(
                ExchangeErrorCode.EXCHANGE_HALTED,
                "Mock exchange is halted; new orders are disabled.",
            )
        if order.instrument.exchange_id != self.exchange_id:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Order instrument belongs to another exchange.",
            )
        rules = self._rules.get(order.instrument)
        if rules is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Mock exchange has no symbol rules for this instrument.",
            )
        ticker = await self._market_data.get_ticker(order.instrument)
        reference_price = (
            ticker.ask_price or ticker.last_price
            if order.side.value == "buy"
            else ticker.bid_price or ticker.last_price
        )
        violations = rules.validate_order(order, reference_price=reference_price)
        self._sequence += 1
        status = OrderStatus.REJECTED if violations else OrderStatus.OPEN
        result = OrderResult(
            client_order_id=order.client_order_id,
            status=status,
            updated_at=self._clock.now_utc(),
            exchange_order_id=f"mock-{self._sequence:08d}",
        )
        self._requests[order.client_order_id] = order
        self._orders[order.client_order_id] = result
        return result

    async def get_order(self, client_order_id: str) -> OrderResult | None:
        self._ensure_open()
        result = self._orders.get(client_order_id)
        if result is not None:
            return result
        list_id = self._protective_child_to_list.get(client_order_id)
        if list_id is None:
            return None
        return self._protective_leg_result(
            self._protective_oco_results[list_id], client_order_id
        )

    async def cancel_order(self, client_order_id: str) -> OrderResult:
        self._ensure_open()
        list_id = self._protective_child_to_list.get(client_order_id)
        if list_id is not None:
            protective = await self.cancel_spot_protective_oco(list_id)
            return self._protective_leg_result(protective, client_order_id)
        result = self._orders.get(client_order_id)
        if result is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Mock order was not found.",
            )
        if result.status in _OPEN_STATUSES:
            result = OrderResult(
                client_order_id=result.client_order_id,
                status=OrderStatus.CANCELLED,
                updated_at=self._clock.now_utc(),
                exchange_order_id=result.exchange_order_id,
                filled_quantity=result.filled_quantity,
                average_fill_price=result.average_fill_price,
                fee_amount=result.fee_amount,
                fee_currency=result.fee_currency,
            )
            self._orders[client_order_id] = result
        return result

    async def apply_fill(
        self,
        client_order_id: str,
        quantity: Decimal,
        price: Decimal,
        *,
        fee_amount: Decimal = _ZERO,
        fee_currency: str | None = None,
    ) -> OrderResult:
        """Inject a fill for tests; supports partial then completed fills."""
        self._ensure_open()
        current = self._orders.get(client_order_id)
        request = self._requests.get(client_order_id)
        if current is None or request is None:
            raise ExchangeAdapterError(ExchangeErrorCode.UNAVAILABLE, "Mock order was not found.")
        if current.status not in _OPEN_STATUSES:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "A terminal mock order cannot receive another fill.",
            )
        if (
            not quantity.is_finite()
            or quantity <= _ZERO
            or not price.is_finite()
            or price <= _ZERO
            or not fee_amount.is_finite()
            or fee_amount < _ZERO
        ):
            raise ValueError("Fill quantity/price and fee must be finite and valid.")
        total_filled = current.filled_quantity + quantity
        if total_filled > request.quantity:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Mock fill quantity exceeds the original order quantity.",
            )
        previous_value = (
            current.average_fill_price * current.filled_quantity
            if current.average_fill_price is not None
            else _ZERO
        )
        average_price = (previous_value + price * quantity) / total_filled
        total_fee = (current.fee_amount or _ZERO) + fee_amount
        result = OrderResult(
            client_order_id=client_order_id,
            status=(
                OrderStatus.FILLED
                if total_filled == request.quantity
                else OrderStatus.PARTIALLY_FILLED
            ),
            updated_at=self._clock.now_utc(),
            exchange_order_id=current.exchange_order_id,
            filled_quantity=total_filled,
            average_fill_price=average_price,
            fee_amount=total_fee,
            fee_currency=fee_currency or current.fee_currency or request.instrument.quote_asset,
        )
        quote_value = quantity * price
        fee_asset = fee_currency or request.instrument.quote_asset
        previous_position = self._positions.get(request.instrument)
        previous_balance = self._balances.get(request.instrument.base_asset)
        previous_quantity = (
            previous_position.quantity
            if previous_position is not None
            else previous_balance.total if previous_balance is not None else _ZERO
        )
        deltas: dict[str, Decimal] = {}
        if request.side.value == "buy":
            deltas[request.instrument.quote_asset] = -quote_value
            deltas[request.instrument.base_asset] = quantity
        else:
            deltas[request.instrument.base_asset] = -quantity
            deltas[request.instrument.quote_asset] = quote_value
        if fee_amount > _ZERO:
            deltas[fee_asset] = deltas.get(fee_asset, _ZERO) - fee_amount
        new_balances: dict[str, ExchangeBalance] = {}
        for asset, delta in deltas.items():
            current_balance = self._balances.get(asset)
            free = (current_balance.free if current_balance else _ZERO) + delta
            locked = current_balance.locked if current_balance else _ZERO
            if free < _ZERO:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.INSUFFICIENT_BALANCE,
                    "Mock fill would make an asset balance negative.",
                )
            new_balances[asset] = ExchangeBalance(asset, free, locked)
        self._balances.update(new_balances)

        updated_base_balance = self._balances.get(request.instrument.base_asset)
        new_quantity = updated_base_balance.total if updated_base_balance is not None else _ZERO
        average_entry = previous_position.average_entry_price if previous_position else None
        if request.side.value == "buy":
            if previous_quantity == _ZERO:
                average_entry = price
            elif average_entry is not None and previous_quantity > _ZERO:
                previous_cost = average_entry * previous_quantity
                average_entry = (previous_cost + price * quantity) / new_quantity
            else:
                average_entry = None
        if new_quantity == _ZERO:
            self._positions.pop(request.instrument, None)
        else:
            self._positions[request.instrument] = ExchangePosition(
                instrument=request.instrument,
                quantity=new_quantity,
                observed_at=self._clock.now_utc(),
                average_entry_price=average_entry,
                mark_price=price,
            )
        self._orders[client_order_id] = result
        return result

    async def list_open_orders(
        self,
        instrument: Instrument | None = None,
    ) -> Sequence[OrderResult]:
        self._ensure_open()
        ordinary = [
            result
            for key, result in self._orders.items()
            if result.status in _OPEN_STATUSES
            and (instrument is None or self._requests[key].instrument == instrument)
        ]
        protected = [
            leg
            for result in self._protective_oco_results.values()
            if result.status is SpotProtectiveOrderListStatus.OPEN
            and (instrument is None or result.instrument == instrument)
            for leg in (result.take_profit_order, result.stop_loss_order)
            if leg.status in _OPEN_STATUSES
        ]
        return tuple((*ordinary, *protected))

    async def cancel_all_orders(
        self,
        instrument: Instrument | None = None,
    ) -> Sequence[OrderResult]:
        self._ensure_open()
        cancelled: list[OrderResult] = []
        for result in await self.list_open_orders(instrument):
            cancelled.append(await self.cancel_order(result.client_order_id))
        return tuple(cancelled)

    async def place_spot_protective_oco(
        self,
        request: SpotProtectiveOcoRequest,
    ) -> SpotProtectiveOcoResult:
        """Reserve a long holding once for two mutually exclusive SELL limits."""
        self._ensure_open()
        list_id = request.client_order_list_id
        existing = self._protective_oco_requests.get(list_id)
        if existing is not None:
            if existing != request:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.DUPLICATE_ORDER_ID,
                    "Protective list ID was reused with different order details.",
                )
            return self._protective_oco_results[list_id]
        take_profit_id = f"{list_id}.tp"
        stop_loss_id = f"{list_id}.sl"
        if request.quantity > HARD_MAXIMUM_ORDER_QUANTITY:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Protective OCO quantity exceeds the hard maximum order quantity.",
            )
        if any(
            child_id in self._requests or child_id in self._protective_child_to_list
            for child_id in (take_profit_id, stop_loss_id)
        ) or list_id in self._requests or list_id in self._protective_child_to_list:
            raise ExchangeAdapterError(
                ExchangeErrorCode.DUPLICATE_ORDER_ID,
                "Protective list or child ID conflicts with an existing order ID.",
            )
        if self._halted:
            raise ExchangeAdapterError(
                ExchangeErrorCode.EXCHANGE_HALTED,
                "Mock exchange is halted; protective orders are disabled.",
            )
        instrument = request.instrument
        take_profit, stop_loss, base_balance = await self._prepare_spot_protective_oco(
            request
        )
        self._sequence += 1
        now = self._clock.now_utc()
        result = SpotProtectiveOcoResult(
            client_order_list_id=list_id,
            instrument=instrument,
            quantity=request.quantity,
            status=SpotProtectiveOrderListStatus.OPEN,
            take_profit_order=OrderResult(
                client_order_id=take_profit.client_order_id,
                status=OrderStatus.OPEN,
                updated_at=now,
                exchange_order_id=f"mock-oco-{self._sequence:08d}-tp",
            ),
            stop_loss_order=OrderResult(
                client_order_id=stop_loss.client_order_id,
                status=OrderStatus.OPEN,
                updated_at=now,
                exchange_order_id=f"mock-oco-{self._sequence:08d}-sl",
            ),
            updated_at=now,
        )
        self._balances[instrument.base_asset] = ExchangeBalance(
            instrument.base_asset,
            base_balance.free - request.quantity,
            base_balance.locked + request.quantity,
        )
        self._protective_oco_requests[list_id] = request
        self._protective_oco_results[list_id] = result
        self._protective_child_to_list[take_profit.client_order_id] = list_id
        self._protective_child_to_list[stop_loss.client_order_id] = list_id
        return result

    async def _prepare_spot_protective_oco(
        self,
        request: SpotProtectiveOcoRequest,
    ) -> tuple[OrderRequest, OrderRequest, ExchangeBalance]:
        list_id = request.client_order_list_id
        take_profit_id = f"{list_id}.tp"
        stop_loss_id = f"{list_id}.sl"
        instrument = request.instrument
        if (
            instrument.exchange_id != self.exchange_id
            or instrument.market_type != "crypto"
            or instrument.product_type != "spot"
            or not instrument.supports_long
            or not instrument.is_active
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Protective OCO requires an active long Spot instrument on this exchange.",
            )
        position = self._positions.get(instrument)
        if position is None or position.quantity < request.quantity:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Protective OCO quantity exceeds the tracked long position.",
            )
        base_balance = self._balances.get(instrument.base_asset)
        if base_balance is None or base_balance.free < request.quantity:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INSUFFICIENT_BALANCE,
                "Protective OCO requires enough free base inventory to reserve both legs.",
            )
        rules = self._rules.get(instrument)
        if rules is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Mock exchange has no symbol rules for this instrument.",
            )
        ticker = await self._market_data.get_ticker(instrument)
        last_price = ticker.last_price
        if not (request.take_profit_price > last_price > request.stop_loss_trigger_price):
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "SELL OCO requires take-profit above and stop trigger below last traded price.",
            )
        self._validate_protective_stop_prices(rules, request)
        take_profit = OrderRequest(
            instrument=instrument,
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            quantity=request.quantity,
            client_order_id=take_profit_id,
            created_at=request.created_at,
            limit_price=request.take_profit_price,
            reduce_only=True,
        )
        stop_loss = OrderRequest(
            instrument=instrument,
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            quantity=request.quantity,
            client_order_id=stop_loss_id,
            created_at=request.created_at,
            limit_price=request.stop_loss_limit_price,
            reduce_only=True,
        )
        open_orders = await self.list_open_orders()
        open_count = sum(
            1 for result in open_orders
            if result.status in _OPEN_STATUSES and self._order_instrument(result) == instrument
        )
        exchange_open_count = sum(1 for result in open_orders if result.status in _OPEN_STATUSES)
        if rules.maximum_open_orders is not None and open_count + 2 > rules.maximum_open_orders:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Protective OCO exceeds the symbol open-order limit.",
            )
        if (
            rules.maximum_exchange_open_orders is not None
            and exchange_open_count + 2 > rules.maximum_exchange_open_orders
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Protective OCO exceeds the exchange open-order limit.",
            )
        violations = (
            *rules.validate_order(
                take_profit,
                reference_price=last_price,
                open_order_count=open_count,
                exchange_open_order_count=exchange_open_count,
            ),
            *rules.validate_order(
                stop_loss,
                reference_price=last_price,
                open_order_count=open_count,
                exchange_open_order_count=exchange_open_count,
            ),
        )
        if violations:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Protective OCO failed symbol filters: " + ", ".join(violations),
            )
        return take_profit, stop_loss, base_balance

    async def get_spot_protective_oco(
        self,
        client_order_list_id: str,
    ) -> SpotProtectiveOcoResult | None:
        self._ensure_open()
        return self._protective_oco_results.get(client_order_list_id)

    async def cancel_spot_protective_oco(
        self,
        client_order_list_id: str,
    ) -> SpotProtectiveOcoResult:
        """Cancel both legs together and release the single inventory reserve."""
        self._ensure_open()
        result = self._protective_oco_results.get(client_order_list_id)
        request = self._protective_oco_requests.get(client_order_list_id)
        if result is None or request is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Protective OCO list was not found.",
            )
        if result.status is not SpotProtectiveOrderListStatus.OPEN:
            return result
        balance = self._balances.get(request.instrument.base_asset)
        if balance is None or balance.locked < request.quantity:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Protective OCO inventory reservation is inconsistent; cancellation failed closed.",
            )
        now = self._clock.now_utc()
        cancelled = SpotProtectiveOcoResult(
            client_order_list_id=client_order_list_id,
            instrument=request.instrument,
            quantity=request.quantity,
            status=SpotProtectiveOrderListStatus.CANCELLED,
            take_profit_order=self._terminal_protective_leg(
                result.take_profit_order, OrderStatus.CANCELLED, now
            ),
            stop_loss_order=self._terminal_protective_leg(
                result.stop_loss_order, OrderStatus.CANCELLED, now
            ),
            updated_at=now,
        )
        self._balances[request.instrument.base_asset] = ExchangeBalance(
            request.instrument.base_asset,
            balance.free + request.quantity,
            balance.locked - request.quantity,
        )
        self._protective_oco_results[client_order_list_id] = cancelled
        self._activated_protective_stops.discard(client_order_list_id)
        return cancelled

    async def activate_spot_protective_stop(
        self,
        client_order_list_id: str,
        observed_price: Decimal,
    ) -> bool:
        """Test hook: activate the stop-limit after price reaches its trigger."""
        self._ensure_open()
        result = self._protective_oco_results.get(client_order_list_id)
        request = self._protective_oco_requests.get(client_order_list_id)
        if result is None or request is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Protective OCO list was not found.",
            )
        if result.status is not SpotProtectiveOrderListStatus.OPEN:
            return False
        if (
            not isinstance(observed_price, Decimal)
            or not observed_price.is_finite()
            or observed_price <= _ZERO
        ):
            raise ValueError("Observed stop price must be a positive finite Decimal.")
        if observed_price > request.stop_loss_trigger_price:
            return False
        self._activated_protective_stops.add(client_order_list_id)
        if result.take_profit_order.status in _OPEN_STATUSES:
            now = self._clock.now_utc()
            activated = SpotProtectiveOcoResult(
                client_order_list_id=client_order_list_id,
                instrument=request.instrument,
                quantity=request.quantity,
                status=SpotProtectiveOrderListStatus.OPEN,
                take_profit_order=self._terminal_protective_leg(
                    result.take_profit_order, OrderStatus.CANCELLED, now
                ),
                stop_loss_order=result.stop_loss_order,
                updated_at=now,
            )
            self._protective_oco_results[client_order_list_id] = activated
        return True

    async def simulate_spot_protective_fill(
        self,
        client_order_list_id: str,
        leg: SpotProtectiveOrderLeg,
        execution_price: Decimal,
        *,
        fee_amount: Decimal = _ZERO,
    ) -> SpotProtectiveOcoResult:
        """Test hook: simulate one full fill; a gapped stop-limit remains open."""
        self._ensure_open()
        result = self._protective_oco_results.get(client_order_list_id)
        request = self._protective_oco_requests.get(client_order_list_id)
        if result is None or request is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Protective OCO list was not found.",
            )
        if result.status is not SpotProtectiveOrderListStatus.OPEN:
            return result
        if (
            not isinstance(execution_price, Decimal)
            or not execution_price.is_finite()
            or execution_price <= _ZERO
            or not isinstance(fee_amount, Decimal)
            or not fee_amount.is_finite()
            or fee_amount < _ZERO
        ):
            raise ValueError("Execution price and fee must be finite valid Decimals.")
        if leg is SpotProtectiveOrderLeg.TAKE_PROFIT:
            if result.take_profit_order.status not in _OPEN_STATUSES:
                return result
            if execution_price < request.take_profit_price:
                return result
            filled_order, sibling_order = result.take_profit_order, result.stop_loss_order
        elif leg is SpotProtectiveOrderLeg.STOP_LOSS:
            if result.stop_loss_order.status not in _OPEN_STATUSES:
                return result
            if client_order_list_id not in self._activated_protective_stops:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.INVALID_ORDER,
                    "Stop-limit leg has not reached its stop trigger.",
                )
            if execution_price < request.stop_loss_limit_price:
                return result
            filled_order, sibling_order = result.stop_loss_order, result.take_profit_order
        else:
            raise ValueError("Unknown protective OCO leg.")
        gross_proceeds = request.quantity * execution_price
        if fee_amount > gross_proceeds:
            raise ValueError("Quote-asset fee cannot exceed protective fill proceeds.")
        instrument = request.instrument
        base_balance = self._balances.get(instrument.base_asset)
        position = self._positions.get(instrument)
        if (
            base_balance is None
            or base_balance.locked < request.quantity
            or position is None
            or position.quantity < request.quantity
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Protective fill inventory is inconsistent; fill rejected.",
            )
        quote_balance = self._balances.get(instrument.quote_asset)
        quote_free = quote_balance.free if quote_balance is not None else _ZERO
        quote_locked = quote_balance.locked if quote_balance is not None else _ZERO
        self._balances[instrument.base_asset] = ExchangeBalance(
            instrument.base_asset,
            base_balance.free,
            base_balance.locked - request.quantity,
        )
        self._balances[instrument.quote_asset] = ExchangeBalance(
            instrument.quote_asset,
            quote_free + gross_proceeds - fee_amount,
            quote_locked,
        )
        remaining_position = position.quantity - request.quantity
        if remaining_position == _ZERO:
            self._positions.pop(instrument, None)
        else:
            self._positions[instrument] = ExchangePosition(
                instrument=instrument,
                quantity=remaining_position,
                observed_at=self._clock.now_utc(),
                average_entry_price=position.average_entry_price,
                mark_price=execution_price,
            )
        now = self._clock.now_utc()
        filled = self._terminal_protective_leg(
            filled_order,
            OrderStatus.FILLED,
            now,
            filled_quantity=request.quantity,
            average_fill_price=execution_price,
            fee_amount=fee_amount,
            fee_currency=instrument.quote_asset,
        )
        cancelled = self._terminal_protective_leg(
            sibling_order, OrderStatus.CANCELLED, now
        )
        completed = SpotProtectiveOcoResult(
            client_order_list_id=client_order_list_id,
            instrument=instrument,
            quantity=request.quantity,
            status=SpotProtectiveOrderListStatus.FILLED,
            take_profit_order=(
                filled if leg is SpotProtectiveOrderLeg.TAKE_PROFIT else cancelled
            ),
            stop_loss_order=(
                filled if leg is SpotProtectiveOrderLeg.STOP_LOSS else cancelled
            ),
            updated_at=now,
        )
        self._protective_oco_results[client_order_list_id] = completed
        self._activated_protective_stops.discard(client_order_list_id)
        return completed

    @staticmethod
    def _protective_leg_result(
        result: SpotProtectiveOcoResult,
        client_order_id: str,
    ) -> OrderResult:
        for leg in (result.take_profit_order, result.stop_loss_order):
            if leg.client_order_id == client_order_id:
                return leg
        raise ExchangeAdapterError(
            ExchangeErrorCode.UNAVAILABLE,
            "Protective OCO child order was not found.",
        )

    @staticmethod
    def _terminal_protective_leg(
        current: OrderResult,
        status: OrderStatus,
        updated_at: datetime,
        *,
        filled_quantity: Decimal = _ZERO,
        average_fill_price: Decimal | None = None,
        fee_amount: Decimal | None = None,
        fee_currency: str | None = None,
    ) -> OrderResult:
        return OrderResult(
            client_order_id=current.client_order_id,
            status=status,
            updated_at=updated_at,
            exchange_order_id=current.exchange_order_id,
            filled_quantity=filled_quantity,
            average_fill_price=average_fill_price,
            fee_amount=fee_amount,
            fee_currency=fee_currency,
        )

    @staticmethod
    def _validate_protective_stop_prices(
        rules: SymbolRules,
        request: SpotProtectiveOcoRequest,
    ) -> None:
        trigger = request.stop_loss_trigger_price
        if rules.price_tick is not None and trigger % rules.price_tick != _ZERO:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Protective stop trigger does not match the price tick.",
            )
        if rules.minimum_price is not None and trigger < rules.minimum_price:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Protective stop trigger is below the minimum price.",
            )
        if rules.maximum_price is not None and trigger > rules.maximum_price:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Protective stop trigger exceeds the maximum price.",
            )

    def _order_instrument(self, result: OrderResult) -> Instrument | None:
        request = self._requests.get(result.client_order_id)
        if request is not None:
            return request.instrument
        list_id = self._protective_child_to_list.get(result.client_order_id)
        protective_request = self._protective_oco_requests.get(list_id or "")
        return protective_request.instrument if protective_request is not None else None

    async def get_balances(self) -> Sequence[ExchangeBalance]:
        self._ensure_open()
        return tuple(self._balances[key] for key in sorted(self._balances))

    async def get_positions(self) -> Sequence[ExchangePosition]:
        self._ensure_open()
        return tuple(self._positions[key] for key in sorted(
            self._positions,
            key=lambda instrument: (
                instrument.exchange_id,
                instrument.market_type,
                instrument.product_type,
                instrument.symbol,
            ),
        ))

    async def get_account_snapshot(self) -> ExchangeAccountSnapshot:
        self._ensure_open()
        return ExchangeAccountSnapshot(
            balances=tuple(await self.get_balances()),
            positions=tuple(await self.get_positions()),
            open_orders=tuple(await self.list_open_orders()),
            observed_at=self._clock.now_utc(),
        )

    async def get_symbol_rules(self, instrument: Instrument) -> SymbolRules:
        self._ensure_open()
        rules = self._rules.get(instrument)
        if rules is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Mock exchange has no symbol rules for this instrument.",
            )
        return rules

    async def get_fee_schedule(self, instrument: Instrument) -> FeeSchedule:
        self._ensure_open()
        fee = self._fees.get(instrument)
        if fee is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Mock exchange has no fee schedule for this instrument.",
            )
        return fee

    async def get_rate_limits(self) -> Sequence[RateLimit]:
        self._ensure_open()
        return self._rate_limits

    async def synchronize_clock(self) -> timedelta:
        self._ensure_open()
        return self._server_clock_offset

    async def reconcile(self) -> ExchangeReconciliationReport:
        self._ensure_open()
        issues: list[str] = []
        for client_order_id, result in self._orders.items():
            request = self._requests.get(client_order_id)
            if request is None or request.client_order_id != result.client_order_id:
                issues.append(f"order_identity_mismatch:{client_order_id}")
            elif result.filled_quantity > request.quantity:
                issues.append(f"order_overfilled:{client_order_id}")
        return ExchangeReconciliationReport(
            consistent=not issues,
            issues=tuple(issues),
            checked_at=self._clock.now_utc(),
        )

    async def halt(self) -> tuple[OrderResult, ...]:
        self._ensure_open()
        self._halted = True
        return tuple(await self.cancel_all_orders())

    async def resume(self) -> None:
        self._ensure_open()
        self._halted = False

    async def close(self) -> None:
        """Close only this in-memory adapter; injected market data remains caller-owned."""
        self._closed = True

    def _ensure_open(self) -> None:
        if self._closed:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Mock exchange adapter is closed.",
            )


__all__ = ["MockExchangeAdapter"]
