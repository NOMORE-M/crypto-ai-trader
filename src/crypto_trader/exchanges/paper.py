"""Paper execution adapter exposing the common exchange contract."""
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from collections.abc import Sequence

from ..foundation import Clock, Instrument, MarketTicker, OrderRequest, OrderResult
from ..market_intelligence import (
    Candle,
    ExchangeCapabilities,
    MarketExchangeAdapter,
    OrderBookSnapshot,
)
from ..trading_execution import TradingExecutionModule
from .base import (
    ExchangeAccountSnapshot,
    ExchangeBalance,
    ExchangePosition,
    ExchangeReconciliationReport,
    FeeSchedule,
    RateLimit,
    SymbolRules,
)

_ZERO = Decimal("0")


class PaperExchangeAdapter:
    """Adapt the existing persistent paper ledger to the portable exchange port.

    This adapter never calls private endpoints. It does not own the injected
    market-data source or execution module; callers close those dependencies.
    """

    def __init__(
        self,
        market_data: MarketExchangeAdapter,
        execution: TradingExecutionModule,
        clock: Clock,
    ) -> None:
        if market_data.exchange_id != execution.market_data_source.exchange_id:
            raise ValueError("Paper adapter market-data and execution exchanges must match.")
        self._market_data = market_data
        self._execution = execution
        self._clock = clock

    @property
    def exchange_id(self) -> str:
        return self._market_data.exchange_id

    @property
    def capabilities(self) -> ExchangeCapabilities:
        return self._market_data.capabilities

    async def list_instruments(self, market_type: str | None = None) -> Sequence[Instrument]:
        return await self._market_data.list_instruments(market_type)

    async def get_ticker(self, instrument: Instrument) -> MarketTicker:
        return await self._market_data.get_ticker(instrument)

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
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
        return await self._market_data.has_aggregate_trades(instrument, start_time, end_time)

    async def get_order_book(self, instrument: Instrument, limit: int = 20) -> OrderBookSnapshot:
        return await self._market_data.get_order_book(instrument, limit)

    async def submit_order(self, order: OrderRequest) -> OrderResult:
        return await self._execution.submit_order(order)

    async def get_order(self, client_order_id: str) -> OrderResult | None:
        details = await self._execution.get_order_details(client_order_id)
        return None if details is None else details.result

    async def cancel_order(self, client_order_id: str) -> OrderResult:
        return await self._execution.cancel_order(client_order_id)

    async def list_open_orders(
        self,
        instrument: Instrument | None = None,
    ) -> Sequence[OrderResult]:
        details = self._execution.store.list_open_orders()
        return tuple(
            item.result
            for item in details
            if instrument is None or item.request.instrument == instrument
        )

    async def cancel_all_orders(
        self,
        instrument: Instrument | None = None,
    ) -> Sequence[OrderResult]:
        cancelled: list[OrderResult] = []
        for details in self._execution.store.list_open_orders():
            if instrument is None or details.request.instrument == instrument:
                cancelled.append(await self._execution.cancel_order(
                    details.request.client_order_id
                ))
        return tuple(cancelled)

    async def get_balances(self) -> Sequence[ExchangeBalance]:
        portfolio = await self._execution.get_portfolio_snapshot()
        balances: dict[str, ExchangeBalance] = {
            portfolio.quote_asset: ExchangeBalance(
                asset=portfolio.quote_asset,
                free=portfolio.available_cash,
                locked=portfolio.reserved_margin,
            )
        }
        for position in portfolio.positions:
            if position.quantity <= _ZERO:
                continue
            current = balances.get(position.instrument.base_asset)
            free = position.quantity + (current.free if current else _ZERO)
            balances[position.instrument.base_asset] = ExchangeBalance(
                asset=position.instrument.base_asset,
                free=free,
                locked=current.locked if current else _ZERO,
            )
        return tuple(balances[key] for key in sorted(balances))

    async def get_positions(self) -> Sequence[ExchangePosition]:
        portfolio = await self._execution.get_portfolio_snapshot()
        return tuple(
            ExchangePosition(
                instrument=position.instrument,
                quantity=position.quantity,
                observed_at=position.mark_observed_at or self._clock.now_utc(),
                average_entry_price=(
                    position.average_entry_price
                    if position.average_entry_price > _ZERO
                    else None
                ),
                mark_price=position.mark_price if position.mark_price > _ZERO else None,
            )
            for position in portfolio.positions
        )

    async def get_account_snapshot(self) -> ExchangeAccountSnapshot:
        portfolio = await self._execution.get_portfolio_snapshot()
        balances: dict[str, ExchangeBalance] = {
            portfolio.quote_asset: ExchangeBalance(
                asset=portfolio.quote_asset,
                free=portfolio.available_cash,
                locked=portfolio.reserved_margin,
            )
        }
        positions = tuple(
            ExchangePosition(
                instrument=position.instrument,
                quantity=position.quantity,
                observed_at=position.mark_observed_at or self._clock.now_utc(),
                average_entry_price=(
                    position.average_entry_price
                    if position.average_entry_price > _ZERO
                    else None
                ),
                mark_price=position.mark_price if position.mark_price > _ZERO else None,
            )
            for position in portfolio.positions
        )
        for position in positions:
            if position.quantity <= _ZERO:
                continue
            asset = position.instrument.base_asset
            previous = balances.get(asset)
            balances[asset] = ExchangeBalance(
                asset=asset,
                free=position.quantity + (previous.free if previous else _ZERO),
                locked=previous.locked if previous else _ZERO,
            )
        open_orders = await self.list_open_orders()
        return ExchangeAccountSnapshot(
            balances=tuple(balances[key] for key in sorted(balances)),
            positions=positions,
            open_orders=tuple(open_orders),
            observed_at=self._clock.now_utc(),
        )

    async def get_symbol_rules(self, instrument: Instrument) -> SymbolRules:
        if instrument.exchange_id != self.exchange_id:
            raise ValueError("Instrument exchange does not match paper market-data source.")
        return SymbolRules(
            instrument=instrument,
            price_tick=instrument.price_increment,
            quantity_step=instrument.quantity_increment,
            minimum_quantity=instrument.min_quantity,
            maximum_quantity=None,
            minimum_notional=instrument.min_notional,
        )

    async def get_fee_schedule(self, instrument: Instrument) -> FeeSchedule:
        if instrument.exchange_id != self.exchange_id:
            raise ValueError("Instrument exchange does not match paper market-data source.")
        rate = self._execution.config.fee_rate
        return FeeSchedule(
            instrument=instrument,
            maker_fraction=rate,
            taker_fraction=rate,
            observed_at=self._clock.now_utc(),
            source="paper_execution_config",
        )

    async def get_rate_limits(self) -> Sequence[RateLimit]:
        # Local simulation has no exchange request-weight or order-count quota.
        return ()

    async def synchronize_clock(self) -> timedelta:
        return timedelta(0)

    async def reconcile(self) -> ExchangeReconciliationReport:
        report = await self._execution.reconcile()
        return ExchangeReconciliationReport(
            consistent=report.consistent,
            issues=report.issues,
            checked_at=report.audited_at,
        )

    async def halt(self) -> tuple[OrderResult, ...]:
        """Persist the paper kill switch and cancel outstanding paper orders."""
        return await self._execution.halt()

    async def resume(self) -> None:
        """Clear the persistent paper halt; live mode remains locked."""
        await self._execution.resume()

    async def close(self) -> None:
        """Leave injected dependencies open; their owner controls their lifecycle."""
        return None


__all__ = ["PaperExchangeAdapter"]
