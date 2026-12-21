"""Deterministic in-memory exchange adapter for unit tests and simulations."""
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Sequence

from ..foundation import Clock, Instrument, MarketTicker, OrderRequest, OrderResult, OrderStatus
from ..market_intelligence import Candle, ExchangeCapabilities, MarketExchangeAdapter, OrderBookSnapshot
from .base import (
    ExchangeAccountSnapshot,
    ExchangeAdapterError,
    ExchangeBalance,
    ExchangeErrorCode,
    ExchangePosition,
    ExchangeReconciliationReport,
    FeeSchedule,
    RateLimit,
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
        return self._orders.get(client_order_id)

    async def cancel_order(self, client_order_id: str) -> OrderResult:
        self._ensure_open()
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

    def _adjust_balance(self, asset: str, delta: Decimal) -> None:
        current = self._balances.get(asset)
        free = (current.free if current else _ZERO) + delta
        locked = current.locked if current else _ZERO
        if free < _ZERO:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INSUFFICIENT_BALANCE,
                "Mock fill would make an asset balance negative.",
            )
        self._balances[asset] = ExchangeBalance(asset, free, locked)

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
        return tuple(
            result
            for key, result in self._orders.items()
            if result.status in _OPEN_STATUSES
            and (instrument is None or self._requests[key].instrument == instrument)
        )

    async def cancel_all_orders(
        self,
        instrument: Instrument | None = None,
    ) -> Sequence[OrderResult]:
        self._ensure_open()
        cancelled: list[OrderResult] = []
        for result in await self.list_open_orders(instrument):
            cancelled.append(await self.cancel_order(result.client_order_id))
        return tuple(cancelled)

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
