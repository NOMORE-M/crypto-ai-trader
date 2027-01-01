"""Authenticated Binance Spot adapter.

This adapter is intentionally trade-locked by default. It uses an injected
read-only public market adapter and an SQLite intent journal. No credentials
are loaded from files; callers must inject redacted SecretValue objects from
the process environment.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import math
import re
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, TypeAlias, cast
from urllib.parse import urlencode

import httpx

from ...foundation import (
    Clock,
    Instrument,
    MarketTicker,
    OrderRequest,
    OrderResult,
    OrderSide,
    OrderStatus,
    OrderType,
    SecretValue,
    SystemClock,
)
from ...market_intelligence import (
    Candle,
    ExchangeCapabilities,
    MarketExchangeAdapter,
    OrderBookSnapshot,
)
from ..base import (
    HARD_MAXIMUM_ORDER_QUANTITY,
    AssetLimit,
    ExchangeAccountSnapshot,
    ExchangeAdapterError,
    ExchangeBalance,
    ExchangeErrorCode,
    ExchangePosition,
    ExchangeReconciliationReport,
    FeeSchedule,
    LocalExchangeStateProvider,
    RateLimit,
    SymbolRules,
)

_ZERO = Decimal("0")
_MY_TRADES_PAGE_SIZE = 1000
_OPEN = {OrderStatus.PENDING, OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED}
_STATUS = {
    "NEW": OrderStatus.OPEN,
    "PARTIALLY_FILLED": OrderStatus.PARTIALLY_FILLED,
    "FILLED": OrderStatus.FILLED,
    "CANCELED": OrderStatus.CANCELLED,
    "CANCELLED": OrderStatus.CANCELLED,
    "REJECTED": OrderStatus.REJECTED,
    "EXPIRED": OrderStatus.EXPIRED,
}


def _validated_live_journal_path(value: str | Path) -> str:
    """Require a persistent absolute SQLite file before enabling order placement."""
    if not isinstance(value, (str, Path)):
        raise ValueError("Live trading requires an absolute journal_path.")
    path_text = str(value).strip()
    if not path_text or path_text == ":memory:":
        raise ValueError("Live trading requires a persistent journal_path file.")
    try:
        path = Path(path_text).expanduser()
        if not path.is_absolute():
            raise ValueError("Live trading requires an absolute journal_path.")
        path = path.resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise ValueError("Live trading journal_path cannot be resolved safely.") from exc
    if path.exists() and not path.is_file():
        raise ValueError("Live trading journal_path must name a regular file.")
    if path.parent.exists() and not path.parent.is_dir():
        raise ValueError("Live trading journal_path parent must be a directory.")
    return str(path)


# Backward-compatible import path; the canonical protocol lives in exchanges.base.
LocalExchangeState: TypeAlias = LocalExchangeStateProvider


@dataclass(frozen=True, slots=True)
class BinanceAssetCommission:
    """One asset-specific commission total reconstructed from unique fills."""

    asset: str
    amount: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.asset, str) or not self.asset.strip():
            raise ValueError("Commission asset must be a non-empty string.")
        if (
            not isinstance(self.amount, Decimal)
            or not self.amount.is_finite()
            or self.amount <= _ZERO
        ):
            raise ValueError("Commission amount must be a positive finite Decimal.")
        object.__setattr__(self, "asset", self.asset.strip().upper())


@dataclass(frozen=True, slots=True)
class BinanceOrderFeeAttribution:
    """Actual order commissions grouped by asset, never added across currencies.

    The quote-equivalent amount is available only when every positive fee is
    already denominated in the instrument's quote asset. No conversion is
    inferred for base-asset or third-asset commissions.
    """

    instrument: Instrument
    exchange_order_id: str
    commissions: tuple[BinanceAssetCommission, ...]
    trade_count: int
    observed_at: datetime

    @property
    def quote_equivalent_amount(self) -> Decimal | None:
        """Return a proven quote-asset total, or None when evidence is incomplete.

        A non-quote commission requires a separate, same-time conversion basis;
        aggregated order attribution does not carry that evidence. An empty
        trade result is unknown, while an observed all-zero fee history is zero.
        """
        if self.trade_count == 0 or any(
            item.asset != self.instrument.quote_asset for item in self.commissions
        ):
            return None
        return sum((item.amount for item in self.commissions), start=_ZERO)

    def __post_init__(self) -> None:
        if (
            not self.exchange_order_id.isascii()
            or not self.exchange_order_id.isdigit()
            or int(self.exchange_order_id) <= 0
        ):
            raise ValueError("Exchange order ID must contain a positive numeric ID.")
        if (
            isinstance(self.trade_count, bool)
            or not isinstance(self.trade_count, int)
            or self.trade_count < 0
        ):
            raise ValueError("trade_count must be a non-negative integer.")
        assets = [item.asset for item in self.commissions]
        if len(assets) != len(set(assets)):
            raise ValueError("Commission attribution cannot repeat an asset.")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("Commission attribution timestamp must be timezone-aware.")
        object.__setattr__(self, "observed_at", self.observed_at.astimezone(UTC))


@dataclass(frozen=True, slots=True)
class BinanceSpotFilterSnapshot:
    """Immutable public Binance Spot symbol-filter payload and parsed projection."""

    instrument: Instrument
    venue_symbol: str
    source: str
    observed_at: datetime
    parser_schema_version: str
    raw_filters_json: str
    raw_filter_sha256: str
    filter_types: tuple[str, ...]
    unknown_filter_types: tuple[str, ...]
    duplicate_filter_types: tuple[str, ...]
    completeness_state: str
    completeness_reasons: tuple[str, ...]
    rules: SymbolRules | None

    def __post_init__(self) -> None:
        if self.instrument.exchange_id != "binance" or (
            self.instrument.market_type,
            self.instrument.product_type,
        ) != ("crypto", "spot"):
            raise ValueError("Binance filter snapshot requires a Binance crypto Spot instrument.")
        if not self.venue_symbol or not self.source or not self.parser_schema_version:
            raise ValueError("Binance filter snapshot identity and source must be populated.")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("Binance filter snapshot observed_at must be timezone-aware.")
        if len(self.raw_filter_sha256) != 64 or any(
            character not in "0123456789abcdef" for character in self.raw_filter_sha256
        ):
            raise ValueError("Binance filter snapshot hash must be lowercase SHA-256 hex.")
        actual_hash = hashlib.sha256(self.raw_filters_json.encode("utf-8")).hexdigest()
        if actual_hash != self.raw_filter_sha256:
            raise ValueError("Binance filter snapshot payload hash does not match its content.")
        if self.completeness_state not in {"complete", "unknown"}:
            raise ValueError("Binance filter snapshot completeness state is invalid.")
        if self.completeness_state == "complete" and (
            self.unknown_filter_types or self.duplicate_filter_types or self.completeness_reasons
        ):
            raise ValueError("A complete Binance filter snapshot cannot contain unknown metadata.")
        if self.rules is not None and self.rules.instrument != self.instrument:
            raise ValueError("Binance filter snapshot rules have a different instrument.")
        object.__setattr__(self, "observed_at", self.observed_at.astimezone(UTC))


@dataclass(frozen=True, slots=True)
class BinanceSpotReferencePriceEvidence:
    """One point-in-time Binance filter reference, separate from simulated fill price."""

    price: Decimal
    basis: str
    source: str
    observed_at: datetime
    source_as_of: datetime | None = None
    avg_price_minutes: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.price, Decimal) or not self.price.is_finite() or self.price <= _ZERO:
            raise ValueError("Binance reference evidence price must be a positive finite Decimal.")
        if self.basis not in {"symbol_reference", "last_trade", "vwap"}:
            raise ValueError("Binance reference evidence basis is invalid.")
        if not self.source:
            raise ValueError("Binance reference evidence source is required.")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("Binance reference evidence observed_at must be timezone-aware.")
        if self.source_as_of is not None and (
            self.source_as_of.tzinfo is None or self.source_as_of.utcoffset() is None
        ):
            raise ValueError("Binance reference source_as_of must be timezone-aware.")
        if self.avg_price_minutes is not None and (
            isinstance(self.avg_price_minutes, bool)
            or not isinstance(self.avg_price_minutes, int)
            or self.avg_price_minutes < 0
        ):
            raise ValueError("Binance reference avg_price_minutes must be non-negative.")
        object.__setattr__(self, "observed_at", self.observed_at.astimezone(UTC))
        if self.source_as_of is not None:
            object.__setattr__(self, "source_as_of", self.source_as_of.astimezone(UTC))


@dataclass(frozen=True, slots=True)
class BinanceSpotOrderFilterEvidence:
    """Separate symbol-filter feasibility result for one ordinary Spot order evaluation."""

    snapshot: BinanceSpotFilterSnapshot
    evaluated_at: datetime
    percent_price_reference: BinanceSpotReferencePriceEvidence | None
    market_notional_reference: BinanceSpotReferencePriceEvidence | None
    fidelity_state: str
    symbol_filter_result: str
    reason_codes: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.evaluated_at.tzinfo is None or self.evaluated_at.utcoffset() is None:
            raise ValueError("Binance filter evaluation time must be timezone-aware.")
        if self.fidelity_state not in {"complete", "unknown"}:
            raise ValueError("Binance filter fidelity state is invalid.")
        if self.symbol_filter_result not in {"pass", "fail", "unknown"}:
            raise ValueError("Binance symbol-filter result is invalid.")
        if self.fidelity_state == "unknown" and self.symbol_filter_result != "unknown":
            raise ValueError("Unknown filter fidelity cannot claim a pass or fail.")
        object.__setattr__(self, "evaluated_at", self.evaluated_at.astimezone(UTC))


class BinanceSpotAdapter:
    """Binance Spot adapter with HMAC signing, filters and retry-safe order IDs.

    Real order placement requires both injected secrets, allow_trading=True,
    and an absolute persistent journal_path.
    The default is read-only. Never construct this adapter with real credentials
    in tests. The SQLite intent is persisted before POST /api/v3/order; an
    ambiguous outcome is queried and never automatically re-posted.
    """

    exchange_id = "binance"

    def __init__(
        self,
        public_market_data: MarketExchangeAdapter,
        *,
        api_key: SecretValue | None = None,
        api_secret: SecretValue | None = None,
        client: httpx.AsyncClient | None = None,
        clock: Clock | None = None,
        journal_path: str | Path = "data/binance_spot_order_journal.sqlite3",
        tracked_instruments: Sequence[Instrument] = (),
        local_state: LocalExchangeStateProvider | None = None,
        allow_trading: bool = False,
        recv_window_ms: int = 5000,
        max_read_retries: int = 3,
        max_market_data_age_seconds: float = 5.0,
        error_halt_threshold: int = 5,
        maximum_order_quantity: Decimal = HARD_MAXIMUM_ORDER_QUANTITY,
        logger: logging.Logger | None = None,
    ) -> None:
        if public_market_data.exchange_id != "binance":
            raise ValueError("Binance Spot adapter requires Binance public market data.")
        if (api_key is None) != (api_secret is None):
            raise ValueError("Binance API key and secret must be supplied together.")
        if not 1 <= recv_window_ms <= 60000:
            raise ValueError("recv_window_ms must be in [1, 60000].")
        if max_read_retries < 0:
            raise ValueError("max_read_retries cannot be negative.")
        if not math.isfinite(max_market_data_age_seconds) or max_market_data_age_seconds <= 0:
            raise ValueError("max_market_data_age_seconds must be positive.")
        if error_halt_threshold < 1:
            raise ValueError("error_halt_threshold must be positive.")
        if (
            not isinstance(maximum_order_quantity, Decimal)
            or not maximum_order_quantity.is_finite()
            or maximum_order_quantity <= _ZERO
            or maximum_order_quantity > HARD_MAXIMUM_ORDER_QUANTITY
        ):
            raise ValueError(
                "maximum_order_quantity must be positive and at most the hard maximum."
            )
        if allow_trading and (api_key is None or api_secret is None):
            raise ValueError("Trading requires API credentials.")
        tracked = tuple(tracked_instruments)
        if any(
            item.exchange_id != "binance"
            or item.market_type != "crypto"
            or item.product_type != "spot"
            for item in tracked
        ):
            raise ValueError("Binance adapter accepts Spot-only long instruments.")
        bases = [item.base_asset for item in tracked]
        if len(bases) != len(set(bases)):
            raise ValueError("Tracked Spot instruments must have unique base assets.")
        self._public = public_market_data
        self._api_key = api_key
        self._api_secret = api_secret
        self._clock = clock or SystemClock()
        self._journal_path = (
            _validated_live_journal_path(journal_path)
            if allow_trading
            else str(journal_path)
        )
        self._maximum_order_quantity = maximum_order_quantity
        self._tracked = tracked
        self._local_state = local_state
        # A new process must reconcile its local ledger against the account before
        # its first new order; this flag is deliberately never persisted as true.
        self._reconciled = False
        self._allow_trading = allow_trading
        self._recv_window_ms = recv_window_ms
        self._max_read_retries = max_read_retries
        self._max_market_data_age_seconds = max_market_data_age_seconds
        self._error_halt_threshold = error_halt_threshold
        self._consecutive_errors = 0
        self._logger = logger or logging.getLogger("crypto_trader.exchange.binance")
        self._client = client or httpx.AsyncClient(
            base_url="https://api.binance.com",
            timeout=httpx.Timeout(10.0),
            headers={"User-Agent": "crypto-ai-trader/0.1"},
        )
        self._owns_client = client is None
        self._clock_offset_ms = 0
        self._clock_synchronised = False
        self._last_clock_sync: datetime | None = None
        self._halted = False
        self._closed = False
        self._known_orders: dict[str, Instrument] = {}
        # MAX_POSITION adds outstanding BUY quantities to free + locked base.
        self._open_order_details: dict[str, tuple[Instrument, str, Decimal]] = {}
        self._symbol_metadata: dict[str, dict[str, Any]] = {}
        self._symbol_metadata_loaded_at: datetime | None = None
        self._order_lock = asyncio.Lock()
        self._init_journal()
        self._halted = self._read_halt_state()

    @property
    def capabilities(self) -> ExchangeCapabilities:
        return ExchangeCapabilities(
            exchange_id=self.exchange_id,
            market_types=("crypto",),
            product_types=("spot",),
            public_tickers=True,
            historical_ohlcv=True,
            order_book=True,
            websocket_tickers=True,
            authenticated_data=self._api_key is not None,
        )

    async def list_instruments(self, market_type: str | None = None) -> Sequence[Instrument]:
        self._ensure_open()
        return await self._public.list_instruments(market_type)

    async def get_ticker(self, instrument: Instrument) -> MarketTicker:
        self._ensure_open()
        self._validate_instrument(instrument)
        ticker = await self._public.get_ticker(instrument)
        age = (self._clock.now_utc() - ticker.observed_at).total_seconds()
        if age < -2.0 or age > self._max_market_data_age_seconds:
            self._record_failure()
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance Spot ticker is stale or future-dated; trading data gate is closed.",
            )
        self._consecutive_errors = 0
        return ticker

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 500,
    ) -> Sequence[Candle]:
        self._ensure_open()
        self._validate_instrument(instrument)
        return await self._public.get_ohlcv(
            instrument, timeframe, start_time=start_time, end_time=end_time, limit=limit
        )

    async def has_aggregate_trades(
        self,
        instrument: Instrument,
        start_time: datetime,
        end_time: datetime,
    ) -> bool:
        self._ensure_open()
        self._validate_instrument(instrument)
        return await self._public.has_aggregate_trades(instrument, start_time, end_time)

    async def get_order_book(
        self, instrument: Instrument, limit: int = 20
    ) -> OrderBookSnapshot:
        self._ensure_open()
        self._validate_instrument(instrument)
        book = await self._public.get_order_book(instrument, limit)
        age = (self._clock.now_utc() - book.observed_at).total_seconds()
        if age < -2.0 or age > self._max_market_data_age_seconds:
            self._record_failure()
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance Spot order book is stale or future-dated; trading data gate is closed.",
            )
        self._consecutive_errors = 0
        return book

    async def get_balances(self) -> Sequence[ExchangeBalance]:
        account = await self._account()
        return tuple(
            ExchangeBalance(
                asset=str(item["asset"]),
                free=Decimal(str(item["free"])),
                locked=Decimal(str(item["locked"])),
            )
            for item in account.get("balances", [])
            if Decimal(str(item.get("free", "0"))) != _ZERO
            or Decimal(str(item.get("locked", "0"))) != _ZERO
        )

    async def get_positions(self) -> Sequence[ExchangePosition]:
        if not self._tracked:
            return ()
        balances = {item.asset: item for item in await self.get_balances()}
        positions: list[ExchangePosition] = []
        for instrument in self._tracked:
            balance = balances.get(instrument.base_asset)
            quantity = balance.total if balance else _ZERO
            if quantity <= _ZERO:
                continue
            ticker = await self.get_ticker(instrument)
            positions.append(
                ExchangePosition(
                    instrument=instrument,
                    quantity=quantity,
                    observed_at=ticker.observed_at,
                    average_entry_price=None,
                    mark_price=ticker.last_price,
                )
            )
        return tuple(positions)

    async def get_account_snapshot(self) -> ExchangeAccountSnapshot:
        balances = tuple(await self.get_balances())
        open_orders = tuple(await self.list_open_orders())
        positions: list[ExchangePosition] = []
        if self._tracked:
            balance_map = {item.asset: item for item in balances}
            for instrument in self._tracked:
                balance = balance_map.get(instrument.base_asset)
                quantity = balance.total if balance else _ZERO
                if quantity <= _ZERO:
                    continue
                ticker = await self.get_ticker(instrument)
                positions.append(
                    ExchangePosition(
                        instrument=instrument,
                        quantity=quantity,
                        observed_at=ticker.observed_at,
                        average_entry_price=None,
                        mark_price=ticker.last_price,
                    )
                )
        return ExchangeAccountSnapshot(
            balances=balances,
            positions=tuple(positions),
            open_orders=open_orders,
            observed_at=self._clock.now_utc(),
        )

    @staticmethod
    def _build_symbol_filter_map(
        raw_filters: object,
        account_symbol_filters: Sequence[Mapping[str, Any]] | None,
    ) -> dict[str, dict[str, Any]]:
        if not isinstance(raw_filters, list) or any(
            not isinstance(item, dict) for item in raw_filters
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Binance symbol filter metadata is malformed.",
            )
        filters: dict[str, dict[str, Any]] = {}
        for filter_item in raw_filters:
            filter_type = filter_item.get("filterType")
            if not isinstance(filter_type, str) or not filter_type:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.INVALID_SYMBOL,
                    "Binance symbol filter row had no filter type.",
                )
            filters[filter_type] = filter_item
        if account_symbol_filters is not None:
            for item in account_symbol_filters:
                filter_type = item.get("filterType")
                if not isinstance(filter_type, str) or not filter_type:
                    raise ExchangeAdapterError(
                        ExchangeErrorCode.UNKNOWN,
                        "Binance account symbol-filter row had no filter type.",
                    )
                filters[filter_type] = {**filters.get(filter_type, {}), **item}
        return filters

    async def get_symbol_rules(
        self,
        instrument: Instrument,
        *,
        account_symbol_filters: Sequence[Mapping[str, Any]] | None = None,
    ) -> SymbolRules:
        self._validate_instrument(instrument)
        payload = await self._public_signed_host_get(
            "/api/v3/exchangeInfo",
            {"symbol": self._symbol(instrument)},
        )
        symbols = payload.get("symbols", []) if isinstance(payload, dict) else []
        if len(symbols) != 1:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Binance symbol metadata was not found.",
            )
        symbol = symbols[0]
        if symbol.get("status") != "TRADING" or symbol.get("isSpotTradingAllowed") is False:
            raise ExchangeAdapterError(
                ExchangeErrorCode.PERMISSION,
                "Binance Spot symbol is not enabled for trading.",
            )
        raw_filters = symbol.get("filters", [])
        filters = self._build_symbol_filter_map(
            raw_filters,
            account_symbol_filters,
        )
        return self._symbol_rules_from_filter_map(instrument, filters)

    def _symbol_rules_from_filter_map(
        self,
        instrument: Instrument,
        filters: Mapping[str, Mapping[str, Any]],
    ) -> SymbolRules:
        price = filters.get("PRICE_FILTER", {})
        lot = filters.get("LOT_SIZE", {})
        market_lot = filters.get("MARKET_LOT_SIZE", {})
        notional = filters.get("NOTIONAL")
        min_notional = filters.get("MIN_NOTIONAL")
        percent_price = filters.get("PERCENT_PRICE")
        percent_price_by_side = filters.get("PERCENT_PRICE_BY_SIDE")
        max_num_orders = filters.get("MAX_NUM_ORDERS")
        exchange_max_num_orders = filters.get("EXCHANGE_MAX_NUM_ORDERS")
        max_position = filters.get("MAX_POSITION")
        minimum_notional_filter = notional if notional is not None else min_notional
        return SymbolRules(
            instrument=instrument,
            price_tick=self._positive_or_none(price.get("tickSize")),
            minimum_price=self._positive_or_none(price.get("minPrice")),
            maximum_price=self._positive_or_none(price.get("maxPrice")),
            quantity_step=self._positive_or_none(lot.get("stepSize")),
            minimum_quantity=self._positive_or_none(lot.get("minQty")),
            maximum_quantity=self._positive_or_none(lot.get("maxQty")),
            minimum_notional=(
                self._positive_or_none(notional.get("minNotional"))
                if notional is not None
                else self._positive_or_none(min_notional.get("minNotional"))
                if min_notional is not None
                else None
            ),
            maximum_notional=(
                self._positive_or_none(notional.get("maxNotional"))
                if notional is not None
                else None
            ),
            minimum_notional_applies_to_market=(
                bool(notional.get("applyMinToMarket", False))
                if notional is not None
                else bool(min_notional.get("applyToMarket", False))
                if min_notional is not None
                else True
            ),
            maximum_notional_applies_to_market=(
                bool(notional.get("applyMaxToMarket", False))
                if notional is not None
                else True
            ),
            market_quantity_step=self._positive_or_none(market_lot.get("stepSize")),
            market_lot_size_present="MARKET_LOT_SIZE" in filters,
            market_minimum_quantity=self._positive_or_none(market_lot.get("minQty")),
            market_maximum_quantity=self._positive_or_none(market_lot.get("maxQty")),
            percent_price_multiplier_up=(
                self._required_positive_filter_value(percent_price, "multiplierUp")
                if percent_price is not None else None
            ),
            percent_price_multiplier_down=(
                self._required_positive_filter_value(percent_price, "multiplierDown")
                if percent_price is not None else None
            ),
            percent_price_avg_minutes=(
                self._required_nonnegative_integer_filter_value(percent_price, "avgPriceMins")
                if percent_price is not None else None
            ),
            percent_price_bid_multiplier_up=(
                self._required_positive_filter_value(percent_price_by_side, "bidMultiplierUp")
                if percent_price_by_side is not None else None
            ),
            percent_price_bid_multiplier_down=(
                self._required_positive_filter_value(percent_price_by_side, "bidMultiplierDown")
                if percent_price_by_side is not None else None
            ),
            percent_price_ask_multiplier_up=(
                self._required_positive_filter_value(percent_price_by_side, "askMultiplierUp")
                if percent_price_by_side is not None else None
            ),
            percent_price_ask_multiplier_down=(
                self._required_positive_filter_value(percent_price_by_side, "askMultiplierDown")
                if percent_price_by_side is not None else None
            ),
            percent_price_by_side_avg_minutes=(
                self._required_nonnegative_integer_filter_value(
                    percent_price_by_side, "avgPriceMins"
                )
                if percent_price_by_side is not None else None
            ),
            minimum_notional_avg_minutes=(
                self._required_nonnegative_integer_filter_value(
                    minimum_notional_filter, "avgPriceMins"
                )
                if minimum_notional_filter is not None else None
            ),
            maximum_notional_avg_minutes=(
                self._required_nonnegative_integer_filter_value(notional, "avgPriceMins")
                if (
                    notional is not None
                    and self._positive_or_none(notional.get("maxNotional")) is not None
                )
                else None
            ),
            maximum_open_orders=(
                self._required_positive_integer_filter_value(max_num_orders, "maxNumOrders")
                if max_num_orders is not None else None
            ),
            maximum_exchange_open_orders=(
                self._required_positive_integer_filter_value(
                    exchange_max_num_orders, "maxNumOrders"
                )
                if exchange_max_num_orders is not None else None
            ),
            maximum_position=(
                self._required_positive_filter_value(max_position, "maxPosition")
                if max_position is not None else None
            ),
        )

    @staticmethod
    def _filter_payload_completeness(
        raw_filters: object,
    ) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
        """Inventory recognised, duplicate and unknown filter metadata without guessing."""
        if not isinstance(raw_filters, list):
            return (), (), (), ("filters_field_missing_or_malformed",)
        required_types = {"PRICE_FILTER", "LOT_SIZE"}
        required_fields: dict[str, tuple[str, ...]] = {
            "PRICE_FILTER": ("minPrice", "maxPrice", "tickSize"),
            "LOT_SIZE": ("minQty", "maxQty", "stepSize"),
            "MARKET_LOT_SIZE": ("minQty", "maxQty", "stepSize"),
            "MIN_NOTIONAL": ("minNotional", "applyToMarket", "avgPriceMins"),
            "NOTIONAL": (
                "minNotional", "maxNotional", "applyMinToMarket",
                "applyMaxToMarket", "avgPriceMins",
            ),
            "PERCENT_PRICE": ("multiplierUp", "multiplierDown", "avgPriceMins"),
            "PERCENT_PRICE_BY_SIDE": (
                "bidMultiplierUp", "bidMultiplierDown", "askMultiplierUp",
                "askMultiplierDown", "avgPriceMins",
            ),
            "MAX_NUM_ORDERS": ("maxNumOrders",),
            "EXCHANGE_MAX_NUM_ORDERS": ("maxNumOrders",),
            "MAX_POSITION": ("maxPosition",),
        }
        boolean_fields = {
            "MIN_NOTIONAL": ("applyToMarket",),
            "NOTIONAL": ("applyMinToMarket", "applyMaxToMarket"),
        }
        decimal_fields = {
            "PRICE_FILTER": ("minPrice", "maxPrice", "tickSize"),
            "LOT_SIZE": ("minQty", "maxQty", "stepSize"),
            "MARKET_LOT_SIZE": ("minQty", "maxQty", "stepSize"),
            "MIN_NOTIONAL": ("minNotional",),
            "NOTIONAL": ("minNotional", "maxNotional"),
            "PERCENT_PRICE": ("multiplierUp", "multiplierDown"),
            "PERCENT_PRICE_BY_SIDE": (
                "bidMultiplierUp", "bidMultiplierDown", "askMultiplierUp",
                "askMultiplierDown",
            ),
            "MAX_POSITION": ("maxPosition",),
        }
        strictly_positive_fields = {
            "LOT_SIZE": ("stepSize",),
            "MARKET_LOT_SIZE": ("stepSize",),
            "MIN_NOTIONAL": ("minNotional",),
            "NOTIONAL": ("minNotional", "maxNotional"),
            "PERCENT_PRICE": ("multiplierUp", "multiplierDown"),
            "PERCENT_PRICE_BY_SIDE": (
                "bidMultiplierUp", "bidMultiplierDown", "askMultiplierUp",
                "askMultiplierDown",
            ),
            "MAX_POSITION": ("maxPosition",),
        }
        known_non_applicable = {
            "ICEBERG_PARTS",
            "MAX_NUM_ALGO_ORDERS",
            "MAX_NUM_ICEBERG_ORDERS",
            "TRAILING_DELTA",
        }
        filter_types: list[str] = []
        unknown: set[str] = set()
        seen: set[str] = set()
        duplicates: set[str] = set()
        reasons: list[str] = []
        for index, item in enumerate(raw_filters):
            if not isinstance(item, dict):
                reasons.append(f"filter_row_malformed:{index}")
                continue
            filter_type = item.get("filterType")
            if not isinstance(filter_type, str) or not filter_type.strip():
                reasons.append(f"filter_type_missing:{index}")
                continue
            filter_type = filter_type.strip()
            filter_types.append(filter_type)
            if filter_type in seen:
                duplicates.add(filter_type)
            seen.add(filter_type)
            if filter_type in required_fields:
                missing = tuple(
                    name for name in required_fields[filter_type] if name not in item
                )
                if missing:
                    reasons.append(
                        f"filter_fields_missing:{filter_type}:{','.join(missing)}"
                    )
                for field in boolean_fields.get(filter_type, ()):
                    if field in item and type(item[field]) is not bool:
                        reasons.append(f"filter_field_invalid:{filter_type}:{field}")
                for field in decimal_fields.get(filter_type, ()):
                    if field in item:
                        try:
                            parsed = Decimal(str(item[field]))
                        except (InvalidOperation, TypeError, ValueError):
                            reasons.append(f"filter_field_invalid:{filter_type}:{field}")
                        else:
                            if (
                                not parsed.is_finite()
                                or parsed < _ZERO
                                or (
                                    field in strictly_positive_fields.get(filter_type, ())
                                    and parsed <= _ZERO
                                )
                            ):
                                reasons.append(f"filter_field_invalid:{filter_type}:{field}")
            elif filter_type not in known_non_applicable:
                unknown.add(filter_type)
        for required_type in sorted(required_types - seen):
            reasons.append(f"required_filter_missing:{required_type}")
        if duplicates:
            reasons.append("duplicate_filter_types")
        if {"MIN_NOTIONAL", "NOTIONAL"}.issubset(seen):
            reasons.append("conflicting_notional_filter_definitions")
        if unknown:
            reasons.append("unrecognised_filter_types")
        return (
            tuple(sorted(seen)),
            tuple(sorted(unknown)),
            tuple(sorted(duplicates)),
            tuple(reasons),
        )

    async def get_symbol_filter_snapshot(
        self,
        instrument: Instrument,
    ) -> BinanceSpotFilterSnapshot:
        """Capture the public exchangeInfo filter set without account-filter merging."""
        self._validate_instrument(instrument)
        payload = await self._public_signed_host_get(
            "/api/v3/exchangeInfo",
            {"symbol": self._symbol(instrument)},
        )
        observed_at = self._clock.now_utc()
        symbols = payload.get("symbols", []) if isinstance(payload, dict) else []
        if len(symbols) != 1 or not isinstance(symbols[0], dict):
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Binance symbol metadata was not found.",
            )
        symbol = symbols[0]
        raw_filters = symbol.get("filters") if "filters" in symbol else None
        try:
            canonical_filters = json.dumps(
                raw_filters,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=True,
            )
        except (TypeError, ValueError) as exc:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Binance symbol filter payload could not be canonicalised.",
            ) from exc
        payload_hash = hashlib.sha256(canonical_filters.encode("utf-8")).hexdigest()
        filter_types, unknown_types, duplicate_types, completeness_reasons = (
            self._filter_payload_completeness(raw_filters)
        )
        reasons = list(completeness_reasons)
        venue_symbol = symbol.get("symbol")
        expected_symbol = self._symbol(instrument)
        if not isinstance(venue_symbol, str) or venue_symbol != expected_symbol:
            reasons.append("symbol_identity_mismatch")
            venue_symbol = str(venue_symbol) if venue_symbol is not None else ""
        if symbol.get("status") != "TRADING":
            reasons.append("symbol_not_trading")
        spot_allowed = symbol.get("isSpotTradingAllowed")
        if type(spot_allowed) is not bool:
            reasons.append("spot_trading_status_missing_or_invalid")
        elif not spot_allowed:
            reasons.append("spot_trading_not_allowed")
        rules: SymbolRules | None = None
        if isinstance(raw_filters, list):
            try:
                public_filters = self._build_symbol_filter_map(raw_filters, None)
                rules = self._symbol_rules_from_filter_map(instrument, public_filters)
            except (ExchangeAdapterError, InvalidOperation, ValueError, TypeError):
                reasons.append("recognised_filter_parse_failed")
        return BinanceSpotFilterSnapshot(
            instrument=instrument,
            venue_symbol=venue_symbol,
            source="binance_spot_rest:/api/v3/exchangeInfo",
            observed_at=observed_at,
            parser_schema_version="binance-spot-symbol-filters-v1",
            raw_filters_json=canonical_filters,
            raw_filter_sha256=payload_hash,
            filter_types=filter_types,
            unknown_filter_types=unknown_types,
            duplicate_filter_types=duplicate_types,
            completeness_state="complete" if not reasons else "unknown",
            completeness_reasons=tuple(dict.fromkeys(reasons)),
            rules=rules,
        )

    @staticmethod
    def _filter_reference_windows(
        rules: SymbolRules,
        *,
        for_market_notional: bool,
        for_limit_price: bool,
    ) -> tuple[int, ...]:
        windows = {
            value
            for value in (
                rules.percent_price_avg_minutes if for_limit_price else None,
                rules.percent_price_by_side_avg_minutes if for_limit_price else None,
                (
                    rules.minimum_notional_avg_minutes
                    if for_market_notional
                    and rules.minimum_notional is not None
                    and rules.minimum_notional_applies_to_market
                    else None
                ),
                (
                    rules.maximum_notional_avg_minutes
                    if for_market_notional
                    and rules.maximum_notional is not None
                    and rules.maximum_notional_applies_to_market
                    else None
                ),
            )
            if value is not None
        }
        return tuple(sorted(windows))

    def _validate_filter_reference_ticker(
        self,
        instrument: Instrument,
        ticker: MarketTicker,
    ) -> datetime:
        if ticker.instrument != instrument:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance filter reference ticker belongs to a different instrument.",
            )
        now = self._clock.now_utc()
        ticker_age = (now - ticker.observed_at).total_seconds()
        if ticker_age < 0 or ticker_age > self._max_market_data_age_seconds:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance filter fallback ticker is stale or future-dated.",
            )
        return now

    async def _get_symbol_reference_evidence(
        self,
        instrument: Instrument,
    ) -> BinanceSpotReferencePriceEvidence | None:
        try:
            payload = await self._public_signed_host_get(
                "/api/v3/referencePrice",
                {"symbol": self._symbol(instrument)},
            )
        except ExchangeAdapterError as exc:
            if exc.venue_code == "-2043":
                return None
            raise
        received_at = self._clock.now_utc()
        if not isinstance(payload, dict):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance reference-price response was malformed.",
            )
        if payload.get("symbol") != self._symbol(instrument):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance reference-price symbol did not match the requested instrument.",
            )
        raw_reference = payload.get("referencePrice")
        if raw_reference is None:
            return None
        reference = self._positive_or_none(raw_reference)
        timestamp = payload.get("timestamp")
        if (
            reference is None
            or isinstance(timestamp, bool)
            or not isinstance(timestamp, int)
            or timestamp <= 0
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance reference-price response was incomplete.",
            )
        source_as_of = datetime.fromtimestamp(timestamp / 1000, tz=UTC)
        age = (received_at - source_as_of).total_seconds()
        if age < 0 or age > self._max_market_data_age_seconds:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance reference price is stale or future-dated.",
            )
        return BinanceSpotReferencePriceEvidence(
            price=reference,
            basis="symbol_reference",
            source="binance_spot_rest:/api/v3/referencePrice",
            observed_at=received_at,
            source_as_of=source_as_of,
        )

    async def _get_five_minute_vwap_evidence(
        self,
        instrument: Instrument,
    ) -> BinanceSpotReferencePriceEvidence:
        payload = await self._public_signed_host_get(
            "/api/v3/avgPrice",
            {"symbol": self._symbol(instrument)},
        )
        received_at = self._clock.now_utc()
        if (
            not isinstance(payload, dict)
            or (
                payload.get("symbol") is not None
                and payload.get("symbol") != self._symbol(instrument)
            )
            or payload.get("mins") != 5
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance average-price response does not match symbol and filter window.",
            )
        average = self._positive_or_none(payload.get("price"))
        close_time = payload.get("closeTime")
        if (
            average is None
            or isinstance(close_time, bool)
            or not isinstance(close_time, int)
            or close_time <= 0
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance average-price response was incomplete.",
            )
        source_as_of = datetime.fromtimestamp(close_time / 1000, tz=UTC)
        age = (received_at - source_as_of).total_seconds()
        if age < 0 or age > self._max_market_data_age_seconds:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance average price is stale or future-dated.",
            )
        return BinanceSpotReferencePriceEvidence(
            price=average,
            basis="vwap",
            source="binance_spot_rest:/api/v3/avgPrice",
            observed_at=received_at,
            source_as_of=source_as_of,
            avg_price_minutes=5,
        )

    async def _get_percent_price_reference_evidence(
        self,
        instrument: Instrument,
        rules: SymbolRules,
        ticker: MarketTicker,
        *,
        for_market_notional: bool = False,
        for_limit_price: bool = True,
    ) -> BinanceSpotReferencePriceEvidence | None:
        """Return a time-stamped venue reference, never a simulated fill price."""
        windows = self._filter_reference_windows(
            rules,
            for_market_notional=for_market_notional,
            for_limit_price=for_limit_price,
        )
        if not windows:
            return None
        self._validate_filter_reference_ticker(instrument, ticker)
        symbol_reference = await self._get_symbol_reference_evidence(instrument)
        if symbol_reference is not None:
            return symbol_reference
        if len(windows) != 1:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Binance filters require incompatible fallback reference windows.",
            )
        minutes = windows[0]
        if minutes == 0:
            observed_at = self._validate_filter_reference_ticker(instrument, ticker)
            return BinanceSpotReferencePriceEvidence(
                price=ticker.last_price,
                basis="last_trade",
                source="binance_public_ticker:last_price",
                observed_at=observed_at,
                source_as_of=ticker.observed_at,
                avg_price_minutes=0,
            )
        if minutes != 5:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Binance average-price window is unsupported by the public avgPrice endpoint.",
            )
        return await self._get_five_minute_vwap_evidence(instrument)

    async def _get_percent_price_reference(
        self,
        instrument: Instrument,
        rules: SymbolRules,
        ticker: MarketTicker,
        *,
        for_market_notional: bool = False,
        for_limit_price: bool = True,
    ) -> Decimal | None:
        """Compatibility accessor for callers that need only the Decimal value."""
        evidence = await self._get_percent_price_reference_evidence(
            instrument,
            rules,
            ticker,
            for_market_notional=for_market_notional,
            for_limit_price=for_limit_price,
        )
        return None if evidence is None else evidence.price

    async def get_order_filter_evidence(
        self,
        order: OrderRequest,
        ticker: MarketTicker,
    ) -> BinanceSpotOrderFilterEvidence:
        """Evaluate symbol filters separately from paper fill economics."""
        snapshot = await self.get_symbol_filter_snapshot(order.instrument)
        evaluated_at = self._clock.now_utc()
        reasons = list(snapshot.completeness_reasons)
        if snapshot.completeness_state != "complete" and not reasons:
            reasons.append("symbol_filter_snapshot_incomplete")
        snapshot_age = (evaluated_at - snapshot.observed_at).total_seconds()
        if (
            snapshot.instrument != order.instrument
            or snapshot.venue_symbol != self._symbol(order.instrument)
        ):
            reasons.append("symbol_filter_identity_mismatch")
        if snapshot_age < 0 or snapshot_age > self._max_market_data_age_seconds:
            reasons.append("symbol_filter_snapshot_stale_or_future")
        if ticker.instrument != order.instrument:
            reasons.append("filter_ticker_instrument_mismatch")
        ticker_age = (evaluated_at - ticker.observed_at).total_seconds()
        if ticker_age < 0 or ticker_age > self._max_market_data_age_seconds:
            reasons.append("filter_ticker_stale_or_future")
        if reasons:
            return BinanceSpotOrderFilterEvidence(
                snapshot=snapshot,
                evaluated_at=evaluated_at,
                percent_price_reference=None,
                market_notional_reference=None,
                fidelity_state="unknown",
                symbol_filter_result="unknown",
                reason_codes=tuple(dict.fromkeys(reasons)),
            )

        rules = snapshot.rules
        if rules is None:
            return BinanceSpotOrderFilterEvidence(
                snapshot=snapshot,
                evaluated_at=evaluated_at,
                percent_price_reference=None,
                market_notional_reference=None,
                fidelity_state="unknown",
                symbol_filter_result="unknown",
                reason_codes=("symbol_filter_rules_unavailable",),
            )
        account_dependent_filters = tuple(
            name
            for name, value in (
                ("MAX_NUM_ORDERS", rules.maximum_open_orders),
                ("EXCHANGE_MAX_NUM_ORDERS", rules.maximum_exchange_open_orders),
                ("MAX_POSITION", rules.maximum_position),
            )
            if value is not None
        )
        if account_dependent_filters:
            return BinanceSpotOrderFilterEvidence(
                snapshot=snapshot,
                evaluated_at=evaluated_at,
                percent_price_reference=None,
                market_notional_reference=None,
                fidelity_state="unknown",
                symbol_filter_result="unknown",
                reason_codes=(
                    "account_state_required_for:" + ",".join(account_dependent_filters),
                ),
            )
        percent_reference: BinanceSpotReferencePriceEvidence | None = None
        market_reference: BinanceSpotReferencePriceEvidence | None = None
        has_percent_filters = (
            rules.percent_price_multiplier_up is not None
            or rules.percent_price_bid_multiplier_up is not None
        )
        has_market_notional = (
            rules.minimum_notional is not None
            and rules.minimum_notional_applies_to_market
        ) or (
            rules.maximum_notional is not None
            and rules.maximum_notional_applies_to_market
        )
        try:
            if order.order_type is OrderType.LIMIT and has_percent_filters:
                percent_reference = await self._get_percent_price_reference_evidence(
                    order.instrument,
                    rules,
                    ticker,
                    for_market_notional=False,
                    for_limit_price=True,
                )
            if order.order_type is OrderType.MARKET and has_market_notional:
                market_reference = await self._get_percent_price_reference_evidence(
                    order.instrument,
                    rules,
                    ticker,
                    for_market_notional=True,
                    for_limit_price=False,
                )
        except ExchangeAdapterError as exc:
            return BinanceSpotOrderFilterEvidence(
                snapshot=snapshot,
                evaluated_at=self._clock.now_utc(),
                percent_price_reference=percent_reference,
                market_notional_reference=market_reference,
                fidelity_state="unknown",
                symbol_filter_result="unknown",
                reason_codes=(f"dynamic_reference_unavailable:{exc.code.value}",),
            )
        except (InvalidOperation, TypeError, ValueError) as exc:
            return BinanceSpotOrderFilterEvidence(
                snapshot=snapshot,
                evaluated_at=self._clock.now_utc(),
                percent_price_reference=percent_reference,
                market_notional_reference=market_reference,
                fidelity_state="unknown",
                symbol_filter_result="unknown",
                reason_codes=(f"dynamic_reference_invalid:{type(exc).__name__}",),
            )

        evaluated_at = self._clock.now_utc()
        final_snapshot_age = (evaluated_at - snapshot.observed_at).total_seconds()
        final_ticker_age = (evaluated_at - ticker.observed_at).total_seconds()
        late_reasons = []
        if final_snapshot_age < 0 or final_snapshot_age > self._max_market_data_age_seconds:
            late_reasons.append("symbol_filter_snapshot_stale_after_reference_fetch")
        if final_ticker_age < 0 or final_ticker_age > self._max_market_data_age_seconds:
            late_reasons.append("filter_ticker_stale_after_reference_fetch")
        if late_reasons:
            return BinanceSpotOrderFilterEvidence(
                snapshot=snapshot,
                evaluated_at=evaluated_at,
                percent_price_reference=percent_reference,
                market_notional_reference=market_reference,
                fidelity_state="unknown",
                symbol_filter_result="unknown",
                reason_codes=tuple(late_reasons),
            )

        violations = rules.validate_order(
            order,
            reference_price=(
                market_reference.price
                if order.order_type is OrderType.MARKET and market_reference is not None
                else None
            ),
            percent_price_reference=(
                percent_reference.price if percent_reference is not None else None
            ),
        )
        return BinanceSpotOrderFilterEvidence(
            snapshot=snapshot,
            evaluated_at=evaluated_at,
            percent_price_reference=percent_reference,
            market_notional_reference=market_reference,
            fidelity_state="complete",
            symbol_filter_result="fail" if violations else "pass",
            reason_codes=violations,
        )

    async def _get_open_spot_algo_orders(
        self,
    ) -> tuple[tuple[str, str, Decimal], ...]:
        """Return open Spot TWAP/VP order symbol, side and remaining base quantity."""
        payload = await self._signed_request(
            "GET",
            "/sapi/v1/algo/spot/openOrders",
            {},
        )
        if not isinstance(payload, dict):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance Spot algo open-orders response was malformed.",
            )
        total = payload.get("total")
        raw_orders = payload.get("orders")
        if raw_orders is None and total == 0:
            raw_orders = []
        if not isinstance(raw_orders, list):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance Spot algo open-orders response was malformed.",
            )
        if total is not None and (
            isinstance(total, bool)
            or not isinstance(total, int)
            or total < 0
            or total != len(raw_orders)
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance Spot algo open-orders count did not match its rows.",
            )
        orders: list[tuple[str, str, Decimal]] = []
        for item in raw_orders:
            if not isinstance(item, dict):
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance Spot algo open-order row was malformed.",
                )
            symbol = item.get("symbol")
            side = str(item.get("side", "")).upper()
            try:
                total_quantity = Decimal(str(item.get("totalQty", "")))
                executed_quantity = Decimal(str(item.get("executedQty", "")))
            except Exception as exc:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance Spot algo open-order quantities were malformed.",
                ) from exc
            if (
                not isinstance(symbol, str)
                or not symbol
                or side not in {"BUY", "SELL"}
                or not total_quantity.is_finite()
                or not executed_quantity.is_finite()
                or total_quantity <= _ZERO
                or executed_quantity < _ZERO
                or executed_quantity > total_quantity
            ):
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance Spot algo open-order fields were outside valid bounds.",
                )
            remaining = total_quantity - executed_quantity
            if remaining > _ZERO:
                orders.append((symbol, side, remaining))
        return tuple(orders)

    async def _get_account_filters(
        self,
        instrument: Instrument,
    ) -> tuple[tuple[AssetLimit, ...], int | None, tuple[Mapping[str, Any], ...]]:
        payload = await self._signed_request(
            "GET",
            "/api/v3/myFilters",
            {"symbol": self._symbol(instrument)},
        )
        if (
            not isinstance(payload, dict)
            or not isinstance(payload.get("assetFilters"), list)
            or not isinstance(payload.get("exchangeFilters"), list)
            or not isinstance(payload.get("symbolFilters"), list)
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance account-specific filters response was malformed.",
            )
        symbol_filters = payload["symbolFilters"]
        if any(
            not isinstance(item, dict)
            or not isinstance(item.get("filterType"), str)
            or not item.get("filterType")
            for item in symbol_filters
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance account symbol-filter row was malformed.",
            )
        limits: list[AssetLimit] = []
        maximum_exchange_orders: int | None = None
        for item in payload["exchangeFilters"]:
            if not isinstance(item, dict):
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance exchange filter row was malformed.",
                )
            if item.get("filterType") == "EXCHANGE_MAX_NUM_ORDERS":
                maximum_exchange_orders = self._required_positive_integer_filter_value(
                    item, "maxNumOrders"
                )
        for item in payload["assetFilters"]:
            if not isinstance(item, dict):
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance account asset-filter row was malformed.",
                )
            if item.get("filterType") != "MAX_ASSET":
                continue
            asset = item.get("asset")
            limit = self._positive_or_none(item.get("limit"))
            if not isinstance(asset, str) or not asset.strip() or limit is None:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance MAX_ASSET filter was malformed.",
                )
            limits.append(AssetLimit(asset=asset, limit=limit))
        return tuple(limits), maximum_exchange_orders, tuple(symbol_filters)

    @staticmethod
    def _required_positive_filter_value(
        payload: Mapping[str, Any],
        field: str,
    ) -> Decimal:
        value = BinanceSpotAdapter._positive_or_none(payload.get(field))
        if value is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                f"Binance filter field {field} must be a positive number.",
            )
        return value

    @staticmethod
    def _required_nonnegative_integer_filter_value(
        payload: Mapping[str, Any],
        field: str,
    ) -> int:
        value = payload.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                f"Binance filter field {field} must be a non-negative integer.",
            )
        return value

    @staticmethod
    def _required_positive_integer_filter_value(
        payload: Mapping[str, Any],
        field: str,
    ) -> int:
        value = BinanceSpotAdapter._required_nonnegative_integer_filter_value(payload, field)
        if value < 1:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                f"Binance filter field {field} must be a positive integer.",
            )
        return value

    async def get_fee_schedule(self, instrument: Instrument) -> FeeSchedule:
        """Read gross commission groups and the symbol's optional BNB metadata."""
        self._ensure_open()
        self._validate_instrument(instrument)
        payload = await self._signed_request(
            "GET", "/api/v3/account/commission", {"symbol": self._symbol(instrument)}
        )
        standard = payload.get("standardCommission")
        if not isinstance(standard, dict) or "maker" not in standard or "taker" not in standard:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance did not return a complete account commission schedule.",
            )
        discount = payload.get("discount")
        if discount is None:
            discount = {}
        if not isinstance(discount, dict):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance returned an invalid commission discount object.",
            )
        enabled_for_account = discount.get("enabledForAccount", False)
        enabled_for_symbol = discount.get("enabledForSymbol", False)
        if not isinstance(enabled_for_account, bool) or not isinstance(enabled_for_symbol, bool):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance returned invalid commission discount flags.",
            )
        raw_discount_asset = discount.get("discountAsset")
        if raw_discount_asset is not None and not isinstance(raw_discount_asset, str):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance returned an invalid commission discount asset.",
            )
        raw_multiplier = discount.get("discount")
        try:
            multiplier = None if raw_multiplier is None else Decimal(str(raw_multiplier))
            standard_maker = Decimal(str(standard.get("maker", "0")))
            standard_taker = Decimal(str(standard.get("taker", "0")))
            standard_buyer = (
                Decimal(str(standard["buyer"])) if "buyer" in standard else None
            )
            standard_seller = (
                Decimal(str(standard["seller"])) if "seller" in standard else None
            )
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance returned an invalid commission rate.",
            ) from exc
        maker = self._sum_commission_components(payload, "maker")
        taker = self._sum_commission_components(payload, "taker")
        buyer = self._sum_commission_components(payload, "buyer")
        seller = self._sum_commission_components(payload, "seller")
        return FeeSchedule(
            instrument=instrument,
            maker_fraction=maker,
            taker_fraction=taker,
            buyer_fraction=buyer,
            seller_fraction=seller,
            standard_maker_fraction=standard_maker,
            standard_taker_fraction=standard_taker,
            standard_buyer_fraction=standard_buyer,
            standard_seller_fraction=standard_seller,
            discount_asset=raw_discount_asset,
            discount_enabled_for_account=enabled_for_account,
            discount_enabled_for_symbol=enabled_for_symbol,
            standard_discount_multiplier=multiplier,
            observed_at=self._clock.now_utc(),
            source="binance_account_commission",
        )

    async def get_order_fee_attribution(
        self,
        instrument: Instrument,
        exchange_order_id: str | int,
    ) -> BinanceOrderFeeAttribution:
        """Return deduplicated fill commissions grouped independently by asset."""
        self._ensure_open()
        self._validate_instrument(instrument)
        if isinstance(exchange_order_id, bool):
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Exchange order ID must be a positive numeric identifier.",
            )
        order_id = str(exchange_order_id).strip()
        if not order_id.isascii() or not order_id.isdigit() or int(order_id) <= 0:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Exchange order ID must be a positive numeric identifier.",
            )
        params: dict[str, str | int] = {
            "symbol": self._symbol(instrument),
            "orderId": int(order_id),
            "fromId": 0,
            "limit": _MY_TRADES_PAGE_SIZE,
        }
        collected_trades: list[Mapping[str, Any]] = []
        while True:
            trades = await self._signed_request("GET", "/api/v3/myTrades", params)
            if not isinstance(trades, list) or any(
                not isinstance(item, Mapping) for item in trades
            ):
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance returned an invalid order trade list for fee attribution.",
                )
            page_trades = self._unique_trade_rows(trades)
            collected_trades.extend(page_trades)
            if len(trades) < _MY_TRADES_PAGE_SIZE:
                break
            try:
                trade_ids = [
                    int(str(item["id"]))
                    for item in page_trades
                    if item.get("id") is not None
                ]
            except (KeyError, ValueError, TypeError) as exc:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance returned an invalid trade ID for fee attribution pagination.",
                ) from exc
            if len(trade_ids) != len(page_trades) or not trade_ids:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance trade page cannot be safely paginated without unique trade IDs.",
                )
            next_from_id = max(trade_ids) + 1
            if next_from_id <= int(params["fromId"]):
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance trade pagination did not advance.",
                )
            params["fromId"] = next_from_id
        unique_trades = self._unique_trade_rows(collected_trades)
        totals: dict[str, Decimal] = {}
        for trade in unique_trades:
            if "commission" not in trade or trade["commission"] is None:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance trade is missing its commission amount.",
                )
            try:
                amount = Decimal(str(trade["commission"]))
            except (InvalidOperation, ValueError, TypeError) as exc:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance returned an invalid trade commission amount.",
                ) from exc
            if not amount.is_finite() or amount < _ZERO:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance returned a non-finite or negative trade commission.",
                )
            if amount == _ZERO:
                continue
            raw_asset = trade.get("commissionAsset")
            if not isinstance(raw_asset, str) or not raw_asset.strip():
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance returned a positive commission without an asset.",
                )
            asset = raw_asset.strip().upper()
            totals[asset] = totals.get(asset, _ZERO) + amount
        commissions = tuple(
            BinanceAssetCommission(asset=asset, amount=amount)
            for asset, amount in sorted(totals.items())
        )
        return BinanceOrderFeeAttribution(
            instrument=instrument,
            exchange_order_id=order_id,
            commissions=commissions,
            trade_count=len(unique_trades),
            observed_at=self._clock.now_utc(),
        )


    async def get_rate_limits(self) -> Sequence[RateLimit]:
        payload = await self._public_signed_host_get("/api/v3/exchangeInfo", {})
        return tuple(
            RateLimit(
                limit_type=str(row["rateLimitType"]),
                interval=str(row["interval"]),
                interval_count=int(row["intervalNum"]),
                capacity=int(row["limit"]),
            )
            for row in payload.get("rateLimits", [])
            if isinstance(row, dict)
        )

    async def synchronize_clock(self) -> timedelta:
        self._ensure_open()
        before = self._clock.now_utc()
        payload = await self._request_json("GET", "/api/v3/time", signed=False)
        after = self._clock.now_utc()
        server = int(payload["serverTime"])
        midpoint_ms = int((before.timestamp() + after.timestamp()) * 500)
        self._clock_offset_ms = server - midpoint_ms
        self._clock_synchronised = True
        self._last_clock_sync = after
        return timedelta(milliseconds=self._clock_offset_ms)

    async def list_open_orders(
        self, instrument: Instrument | None = None
    ) -> Sequence[OrderResult]:
        params = {"symbol": self._symbol(instrument)} if instrument is not None else {}
        payload = await self._signed_request("GET", "/api/v3/openOrders", params)
        if not isinstance(payload, list):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance open-orders response was malformed.",
            )
        if instrument is None:
            self._open_order_details.clear()
        else:
            self._open_order_details = {
                client_id: details
                for client_id, details in self._open_order_details.items()
                if details[0] != instrument
            }
        results: list[OrderResult] = []
        for item in payload:
            if not isinstance(item, dict):
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance open-order row was malformed.",
                )
            client_id = str(item.get("clientOrderId", ""))
            symbol = str(item.get("symbol", ""))
            if not client_id or not symbol:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance open-order identity fields were missing.",
                )
            resolved = instrument or await self._resolve_instrument(symbol, client_id)
            if resolved is None:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.INVALID_SYMBOL,
                    "Cannot resolve a Binance open order to a normalized Spot instrument.",
                )
            if client_id:
                self._known_orders[client_id] = resolved
                try:
                    original = Decimal(str(item.get("origQty", "0")))
                    executed = Decimal(str(item.get("executedQty", "0")))
                except Exception as exc:
                    raise ExchangeAdapterError(
                        ExchangeErrorCode.UNKNOWN,
                        "Binance open-order quantities were malformed.",
                    ) from exc
                if (
                    not original.is_finite()
                    or not executed.is_finite()
                    or original <= _ZERO
                    or executed < _ZERO
                    or executed > original
                ):
                    raise ExchangeAdapterError(
                        ExchangeErrorCode.UNKNOWN,
                        "Binance open-order quantities were outside valid bounds.",
                    )
                side = str(item.get("side", "")).upper()
                if side not in {"BUY", "SELL"}:
                    raise ExchangeAdapterError(
                        ExchangeErrorCode.UNKNOWN,
                        "Binance open-order side was invalid.",
                    )
                self._open_order_details[client_id] = (
                    resolved,
                    side,
                    original - executed,
                )
            results.append(self._result_from_payload(item))
        return tuple(results)

    async def _get_symbol_metadata(self) -> dict[str, dict[str, Any]]:
        """Return a short-lived all-symbol map used to normalize existing open orders.

        One exchangeInfo request covers all open-order rows. Per-symbol lookup in
        this path would multiply request weight by the number of unrelated orders.
        """
        now = self._clock.now_utc()
        if (
            self._symbol_metadata
            and self._symbol_metadata_loaded_at is not None
            and (now - self._symbol_metadata_loaded_at).total_seconds() <= 60
        ):
            return self._symbol_metadata

        payload = await self._public_signed_host_get("/api/v3/exchangeInfo", {})
        if not isinstance(payload, dict) or not isinstance(payload.get("symbols"), list):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance all-symbol metadata response was malformed.",
            )
        metadata: dict[str, dict[str, Any]] = {}
        for item in payload["symbols"]:
            if not isinstance(item, dict):
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNAVAILABLE,
                    "Binance all-symbol metadata contains a malformed row.",
                )
            symbol = item.get("symbol")
            base_asset = item.get("baseAsset")
            quote_asset = item.get("quoteAsset")
            if (
                not isinstance(symbol, str)
                or not symbol
                or not isinstance(base_asset, str)
                or not base_asset
                or not isinstance(quote_asset, str)
                or not quote_asset
            ):
                # Rows without a usable trading identity cannot be used to
                # reconcile an open order and are omitted from this map.
                continue
            metadata[symbol] = item
        self._symbol_metadata = metadata
        self._symbol_metadata_loaded_at = now
        return metadata

    async def _resolve_instrument(
        self,
        symbol: str,
        client_order_id: str | None = None,
    ) -> Instrument | None:
        for tracked_instrument in self._tracked:
            if self._symbol(tracked_instrument) == symbol:
                return tracked_instrument
        if client_order_id:
            journal_instrument = self._journal_instrument(client_order_id)
            if journal_instrument is not None and self._symbol(journal_instrument) == symbol:
                return journal_instrument
        symbol_metadata = (await self._get_symbol_metadata()).get(symbol)
        if symbol_metadata is None:
            return None
        # Existing orders still need to be queryable/cancellable when the pair is
        # HALT/BREAK/CANCEL_ONLY or no longer accepts new Spot entries.
        return Instrument(
            exchange_id="binance",
            symbol=f"{symbol_metadata['baseAsset']}/{symbol_metadata['quoteAsset']}",
            base_asset=str(symbol_metadata["baseAsset"]),
            quote_asset=str(symbol_metadata["quoteAsset"]),
            market_type="crypto",
            product_type="spot",
            supports_long=True,
            supports_short=False,
            is_active=(
                symbol_metadata.get("status") == "TRADING"
                and symbol_metadata.get("isSpotTradingAllowed") is not False
            ),
        )

    async def get_order(self, client_order_id: str) -> OrderResult | None:
        self._ensure_credentials()
        instrument = (
            self._known_orders.get(client_order_id)
            or self._journal_instrument(client_order_id)
        )
        if instrument is None:
            for candidate in self._tracked:
                result = await self._query_order(candidate, client_order_id)
                if result is not None:
                    self._known_orders[client_order_id] = candidate
                    return result
            return None
        return await self._query_order(instrument, client_order_id)

    async def submit_order(self, order: OrderRequest) -> OrderResult:
        async with self._order_lock:
            return await self._submit_order_locked(order)

    @staticmethod
    def _validate_available_balance(
        order: OrderRequest,
        balances: Mapping[str, ExchangeBalance],
        price: Decimal,
        fees: FeeSchedule,
    ) -> None:
        if order.side is OrderSide.BUY:
            available = balances.get(
                order.instrument.quote_asset,
                ExchangeBalance(order.instrument.quote_asset, _ZERO),
            ).free
            required = order.quantity * price * (
                Decimal("1") + fees.taker_fraction_for(order.side)
            )
            if required > available:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.INSUFFICIENT_BALANCE,
                    "Insufficient free quote balance for order and estimated fee.",
                )
        else:
            available = balances.get(
                order.instrument.base_asset,
                ExchangeBalance(order.instrument.base_asset, _ZERO),
            ).free
            if order.quantity > available:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.INSUFFICIENT_BALANCE,
                    "Insufficient free base balance for Spot sell.",
                )

    async def _recover_existing_order(
        self,
        order: OrderRequest,
        symbol: str,
        fingerprint: str,
    ) -> OrderResult | None:
        existing = self._journal_get(order.client_order_id)
        if existing is None:
            return None
        old_symbol, old_fingerprint, old_status = existing
        if old_symbol != symbol or old_fingerprint != fingerprint:
            raise ExchangeAdapterError(
                ExchangeErrorCode.DUPLICATE_ORDER_ID,
                "Client order ID reused with different order details.",
            )
        result = await self._query_order(order.instrument, order.client_order_id)
        if result is not None:
            return result
        recorded = self._journal_result(order.client_order_id)
        if recorded is not None and old_status in {
            "REJECTED", "FILLED", "CANCELLED", "EXPIRED"
        }:
            return recorded
        raise ExchangeAdapterError(
            ExchangeErrorCode.TIMEOUT_UNKNOWN,
            (
                "Existing client order ID cannot be safely resubmitted; "
                "reconcile order state first."
            ),
            outcome_unknown=True,
        )

    async def _validate_account_order_eligibility(
        self,
        order: OrderRequest,
    ) -> None:
        """Require Spot permission, a reconciled account and valid local inventory."""
        account = await self._account()
        permissions = account.get("permissions")
        if (
            account.get("canTrade") is not True
            or not isinstance(permissions, list)
            or "SPOT" not in permissions
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.PERMISSION,
                "Binance account does not report Spot trading permission.",
            )

        # Reconcile once per adapter process before the first new order. Read-only
        # account endpoints remain available, but a missing or inconsistent local
        # ledger must never permit a new mutation.
        if not self._reconciled:
            report = await self.reconcile()
            if not report.consistent:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.EXCHANGE_HALTED,
                    "Binance Spot startup reconciliation is missing or inconsistent; "
                    "new orders are blocked.",
                )

        if order.reduce_only:
            if self._local_state is None:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.EXCHANGE_HALTED,
                    "A durable local position ledger is required for Spot reduce-only sells.",
                )
            local_snapshot = await self._local_state.snapshot()
            local_position = next(
                (
                    item for item in local_snapshot.positions
                    if item.instrument == order.instrument
                ),
                None,
            )
            if local_position is None or local_position.quantity <= _ZERO:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.INVALID_ORDER,
                    "Spot reduce-only sell requires a positive locally tracked position.",
                )
            if order.quantity > local_position.quantity:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.INVALID_ORDER,
                    "Spot reduce-only sell exceeds the locally tracked position quantity.",
                )


    async def _validate_order_submission_preflight(self, order: OrderRequest) -> None:
        """Validate live market constraints and available funds before journaling."""
        ticker = await self.get_ticker(order.instrument)
        if (
            order.side is OrderSide.BUY
            and order.order_type is OrderType.MARKET
            and ticker.ask_price is None
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance Spot MARKET BUY preflight requires an executable ask quote.",
            )
        price = order.limit_price or (
            ticker.ask_price or ticker.last_price
            if order.side is OrderSide.BUY
            else ticker.bid_price or ticker.last_price
        )
        open_orders = await self.list_open_orders()
        open_order_count = sum(
            1 for item in open_orders
            if self._known_orders.get(item.client_order_id) == order.instrument
        )
        spot_algo_orders = await self._get_open_spot_algo_orders()
        resolved_algo_orders: list[tuple[Instrument, str, Decimal]] = []
        for algo_symbol, algo_side, remaining in spot_algo_orders:
            algo_instrument = await self._resolve_instrument(algo_symbol)
            if algo_instrument is None:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.INVALID_SYMBOL,
                    "Cannot resolve a Binance Spot algo order to a normalized instrument.",
                )
            resolved_algo_orders.append((algo_instrument, algo_side, remaining))
        open_order_count += sum(
            1 for algo_instrument, _, _ in resolved_algo_orders
            if algo_instrument == order.instrument
        )
        exchange_open_order_count = len(open_orders) + len(resolved_algo_orders)
        balances = {item.asset: item for item in await self.get_balances()}
        base_balance = balances.get(
            order.instrument.base_asset,
            ExchangeBalance(order.instrument.base_asset, _ZERO),
        ).total
        open_buy_quantity = sum(
            (
                remaining
                for instrument, side, remaining in self._open_order_details.values()
                if instrument.base_asset == order.instrument.base_asset and side == "BUY"
            ),
            start=_ZERO,
        ) + sum(
            (
                remaining
                for instrument, side, remaining in resolved_algo_orders
                if instrument.base_asset == order.instrument.base_asset and side == "BUY"
            ),
            start=_ZERO,
        )
        account_asset_limits, account_exchange_order_limit, account_symbol_filters = (
            await self._get_account_filters(order.instrument)
        )
        rules = await self.get_symbol_rules(
            order.instrument,
            account_symbol_filters=account_symbol_filters,
        )
        percent_price_reference = await self._get_percent_price_reference(
            order.instrument, rules, ticker
        ) if order.order_type is OrderType.LIMIT else None
        market_notional_reference = await self._get_percent_price_reference(
            order.instrument,
            rules,
            ticker,
            for_market_notional=True,
            for_limit_price=False,
        ) if (
            order.order_type is OrderType.MARKET
            and (
                rules.minimum_notional is not None
                and rules.minimum_notional_applies_to_market
                or rules.maximum_notional is not None
                and rules.maximum_notional_applies_to_market
            )
        ) else None
        exchange_order_limits = [
            value for value in (
                rules.maximum_exchange_open_orders,
                account_exchange_order_limit,
            ) if value is not None
        ]
        rules = replace(
            rules,
            asset_limits=account_asset_limits,
            maximum_exchange_open_orders=(
                min(exchange_order_limits) if exchange_order_limits else None
            ),
        )
        validation_price = (
            market_notional_reference
            if order.order_type is OrderType.MARKET
            else price
        )
        violations = rules.validate_order(
            order,
            reference_price=validation_price,
            percent_price_reference=percent_price_reference,
            open_order_count=open_order_count,
            base_position_quantity=base_balance + open_buy_quantity,
            exchange_open_order_count=exchange_open_order_count,
        )
        if violations:
            raise ExchangeAdapterError(ExchangeErrorCode.INVALID_ORDER, ",".join(violations))
        fees = await self.get_fee_schedule(order.instrument)
        self._validate_available_balance(order, balances, price, fees)

        # Order preflight can make several read requests after the ticker fetch.
        # Do not submit using a quote that became stale during those reads/retries.
        ticker_age = (self._clock.now_utc() - ticker.observed_at).total_seconds()
        if ticker_age < -2.0 or ticker_age > self._max_market_data_age_seconds:
            self._record_failure()
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Binance Spot ticker became stale or future-dated during order preflight.",
                retryable=True,
            )


    async def _submit_order_locked(self, order: OrderRequest) -> OrderResult:
        self._ensure_open()
        self._ensure_credentials()
        if not self._allow_trading:
            raise ExchangeAdapterError(
                ExchangeErrorCode.PERMISSION,
                "Binance order placement is locked.",
            )
        if self._halted or self._read_halt_state():
            self._halted = True
            raise ExchangeAdapterError(
                ExchangeErrorCode.EXCHANGE_HALTED,
                "Binance adapter kill switch is active.",
            )
        self._validate_instrument(order.instrument)
        if order.quantity > self._maximum_order_quantity:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Binance Spot order quantity exceeds the configured hard maximum.",
            )
        if not re.fullmatch(r"[A-Za-z0-9._:/-]{1,36}", order.client_order_id):
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Client order ID must be 1-36 safe ASCII characters.",
            )
        # Spot has no venue-level reduceOnly parameter. Preserve the shared
        # order contract by validating local long inventory and free base balance,
        # then submit a normal SELL with no unsupported Binance parameter.
        if order.side is OrderSide.SELL and not order.reduce_only:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Binance Spot sells must be marked reduce_only.",
            )
        if order.reduce_only and order.side is not OrderSide.SELL:
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_ORDER,
                "Binance Spot reduce_only orders must sell an existing long position.",
            )
        symbol = self._symbol(order.instrument)
        fingerprint = self._fingerprint(order)
        recovered = await self._recover_existing_order(order, symbol, fingerprint)
        if recovered is not None:
            return recovered

        await self._validate_account_order_eligibility(order)

        await self._validate_order_submission_preflight(order)

        self._journal_put(order, symbol, fingerprint, "SUBMITTING", None)
        params: dict[str, str | int] = {
            "symbol": symbol,
            "side": order.side.value.upper(),
            "type": order.order_type.value.upper(),
            "quantity": format(order.quantity, "f"),
            "newClientOrderId": order.client_order_id,
            "newOrderRespType": "FULL",
        }
        if order.order_type is OrderType.LIMIT:
            params["timeInForce"] = "GTC"
            params["price"] = format(order.limit_price or _ZERO, "f")
        try:
            payload = await self._signed_request("POST", "/api/v3/order", params, mutation=True)
        except ExchangeAdapterError as exc:
            if not exc.outcome_unknown:
                rejected = OrderResult(
                    client_order_id=order.client_order_id,
                    status=OrderStatus.REJECTED,
                    updated_at=self._clock.now_utc(),
                )
                self._journal_update(
                    order.client_order_id,
                    "REJECTED",
                    self._result_json(rejected),
                )
            raise
        result = self._result_from_payload(payload)
        self._known_orders[order.client_order_id] = order.instrument
        self._journal_update(
            order.client_order_id,
            result.status.value.upper(),
            self._result_json(result),
        )
        return result

    async def cancel_order(self, client_order_id: str) -> OrderResult:
        self._ensure_credentials()
        result = await self.get_order(client_order_id)
        if result is None:
            raise ExchangeAdapterError(ExchangeErrorCode.UNAVAILABLE, "Binance order not found.")
        if result.status not in _OPEN:
            return result
        instrument = (
            self._known_orders.get(client_order_id)
            or self._journal_instrument(client_order_id)
        )
        if instrument is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNAVAILABLE,
                "Order symbol is not present in local journal.",
            )
        params = {"symbol": self._symbol(instrument), "origClientOrderId": client_order_id}
        try:
            payload = await self._signed_request("DELETE", "/api/v3/order", params, mutation=True)
        except ExchangeAdapterError as exc:
            if exc.outcome_unknown:
                refreshed = await self._query_order(instrument, client_order_id)
                if refreshed is not None and refreshed.status not in _OPEN:
                    return refreshed
                raise ExchangeAdapterError(
                    ExchangeErrorCode.TIMEOUT_UNKNOWN,
                    "Cancel outcome remains open or unknown; reconcile before retrying.",
                    outcome_unknown=True,
                ) from exc
            raise
        result = self._result_from_payload(payload)
        result = await self._enrich_order_commission(instrument, result)
        self._journal_update(
            client_order_id,
            result.status.value.upper(),
            self._result_json(result),
        )
        return result

    async def cancel_all_orders(
        self, instrument: Instrument | None = None
    ) -> Sequence[OrderResult]:
        async with self._order_lock:
            return await self._cancel_all_orders_locked(instrument)

    async def _cancel_all_orders_locked(
        self,
        instrument: Instrument | None = None,
    ) -> tuple[OrderResult, ...]:
        cancelled: list[OrderResult] = []
        failures = 0
        for order in await self.list_open_orders(instrument):
            try:
                cancelled.append(await self.cancel_order(order.client_order_id))
            except ExchangeAdapterError:
                failures += 1
        if failures:
            raise ExchangeAdapterError(
                ExchangeErrorCode.TIMEOUT_UNKNOWN,
                f"{failures} Binance open order cancellation(s) remain unresolved.",
                outcome_unknown=True,
            )
        return tuple(cancelled)

    async def halt(self) -> Sequence[OrderResult]:
        async with self._order_lock:
            self._halted = True
            self._write_halt_state(True)
            return await self._cancel_all_orders_locked()

    async def resume(self) -> None:
        async with self._order_lock:
            self._ensure_open()
            self._ensure_credentials()
            if self._local_state is None:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.EXCHANGE_HALTED,
                    "Cannot clear the Binance halt without durable local-state reconciliation.",
                )
            report = await self.reconcile()
            if not report.consistent:
                raise ExchangeAdapterError(
                    ExchangeErrorCode.EXCHANGE_HALTED,
                    "Cannot clear the Binance halt while account reconciliation is inconsistent.",
                )
            if await self.list_open_orders():
                raise ExchangeAdapterError(
                    ExchangeErrorCode.EXCHANGE_HALTED,
                    "Cannot clear the Binance halt while exchange open orders remain.",
                )
            self._halted = False
            self._consecutive_errors = 0
            self._write_halt_state(False)

    async def reconcile(self) -> ExchangeReconciliationReport:
        self._ensure_open()
        self._ensure_credentials()
        self._reconciled = False
        remote = await self.get_account_snapshot()
        if self._local_state is None:
            return ExchangeReconciliationReport(
                consistent=False,
                issues=("durable_local_state_provider_not_configured",),
                checked_at=self._clock.now_utc(),
            )
        local = await self._local_state.snapshot()
        issues: list[str] = []
        local_balances = {item.asset: item.total for item in local.balances}
        remote_balances = {item.asset: item.total for item in remote.balances}
        for asset in sorted(set(local_balances) | set(remote_balances)):
            if local_balances.get(asset, _ZERO) != remote_balances.get(asset, _ZERO):
                issues.append(f"balance_mismatch:{asset}")
        local_positions = {item.instrument: item.quantity for item in local.positions}
        remote_positions = {item.instrument: item.quantity for item in remote.positions}
        for instrument in sorted(
            set(local_positions) | set(remote_positions),
            key=lambda item: (item.exchange_id, item.market_type, item.product_type, item.symbol),
        ):
            if local_positions.get(instrument, _ZERO) != remote_positions.get(instrument, _ZERO):
                issues.append(f"position_mismatch:{instrument.symbol}")
        local_orders = {item.client_order_id: item for item in local.open_orders}
        remote_orders = {item.client_order_id: item for item in remote.open_orders}
        for client_id in sorted(set(local_orders) - set(remote_orders)):
            issues.append(f"local_open_order_missing_remote:{client_id}")
        for client_id in sorted(set(remote_orders) - set(local_orders)):
            issues.append(f"remote_open_order_missing_local:{client_id}")
        for client_id in sorted(set(local_orders) & set(remote_orders)):
            local_order = local_orders[client_id]
            remote_order = remote_orders[client_id]
            if local_order.status is not remote_order.status:
                issues.append(f"open_order_status_mismatch:{client_id}")
            if local_order.filled_quantity != remote_order.filled_quantity:
                issues.append(f"open_order_fill_mismatch:{client_id}")
        report = ExchangeReconciliationReport(
            consistent=not issues,
            issues=tuple(issues),
            checked_at=self._clock.now_utc(),
        )
        self._reconciled = report.consistent
        return report

    async def close(self) -> None:
        if not self._closed:
            if self._owns_client:
                await self._client.aclose()
            self._journal.close()
        self._closed = True

    async def _account(self) -> dict[str, Any]:
        payload = await self._signed_request("GET", "/api/v3/account", {})
        if not isinstance(payload, dict):
            raise ExchangeAdapterError(
                ExchangeErrorCode.UNKNOWN,
                "Binance account response was not a JSON object.",
            )
        account = cast(dict[str, Any], payload)
        if account.get("canTrade") is False:
            # Account data can still be read, but this adapter will not infer order permission.
            self._logger.warning(
                "Binance account reports canTrade=false; "
                "order permission is not available."
            )
        return account

    async def _query_order(
        self,
        instrument: Instrument,
        client_order_id: str,
    ) -> OrderResult | None:
        try:
            payload = await self._signed_request(
                "GET",
                "/api/v3/order",
                {"symbol": self._symbol(instrument), "origClientOrderId": client_order_id},
            )
        except ExchangeAdapterError as exc:
            if exc.venue_code == "-2013":
                return None
            raise
        self._known_orders[client_order_id] = instrument
        result = self._result_from_payload(payload)
        result = await self._enrich_order_commission(instrument, result)
        self._journal_update(
            client_order_id,
            result.status.value.upper(),
            self._result_json(result),
        )
        return result

    async def _enrich_order_commission(
        self,
        instrument: Instrument,
        result: OrderResult,
    ) -> OrderResult:
        if result.exchange_order_id is None or result.filled_quantity <= _ZERO:
            return result
        attribution = await self.get_order_fee_attribution(
            instrument,
            result.exchange_order_id,
        )
        if not attribution.commissions:
            if attribution.trade_count == 0:
                # Missing trade rows do not prove zero cost; clear any partial
                # order-response summary rather than retaining stale fee data.
                return replace(result, fee_amount=None, fee_currency=None)
            # Trade rows were observed and every validated commission was zero.
            return replace(
                result,
                fee_amount=_ZERO,
                fee_currency=instrument.quote_asset,
            )
        if len(attribution.commissions) != 1:
            # OrderResult has one fee amount/currency pair. Never collapse or
            # misrepresent fees paid in more than one asset: None means the
            # complete fee is not representable here, never a zero fee.
            return replace(result, fee_amount=None, fee_currency=None)
        commission = attribution.commissions[0]
        return replace(
            result,
            fee_amount=commission.amount,
            fee_currency=commission.asset,
        )

    async def _signed_request(
        self,
        method: str,
        path: str,
        params: Mapping[str, str | int],
        *,
        mutation: bool = False,
    ) -> Any:
        self._ensure_credentials()
        return await self._request_json(method, path, params, signed=True, mutation=mutation)

    async def _public_signed_host_get(
        self,
        path: str,
        params: Mapping[str, str | int],
    ) -> Any:
        return await self._request_json("GET", path, params, signed=False)

    async def _prepare_signed_request(
        self,
        values: dict[str, str | int],
    ) -> SecretValue:
        self._ensure_credentials()
        api_key = self._api_key
        api_secret = self._api_secret
        if api_key is None or api_secret is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.AUTHENTICATION,
                "Binance credentials are not configured.",
            )
        now = self._clock.now_utc()
        sync_age = (
            (now - self._last_clock_sync).total_seconds()
            if self._last_clock_sync is not None else float("inf")
        )
        if not self._clock_synchronised or sync_age > 60:
            await self.synchronize_clock()
        values["timestamp"] = (
            int(self._clock.now_utc().timestamp() * 1000)
            + self._clock_offset_ms
        )
        values["recvWindow"] = self._recv_window_ms
        payload = urlencode(values)
        secret = api_secret.reveal()
        values["signature"] = hmac.new(
            secret.encode(),
            payload.encode(),
            hashlib.sha256,
        ).hexdigest()
        return api_key

    async def _request_json(
        self,
        method: str,
        path: str,
        params: Mapping[str, str | int] | None = None,
        *,
        signed: bool,
        mutation: bool = False,
        _clock_skew_retried: bool = False,
    ) -> Any:
        self._ensure_open()
        values = dict(params or {})
        api_key = await self._prepare_signed_request(values) if signed else None
        attempts = 1 if mutation else self._max_read_retries + 1
        for attempt in range(attempts):
            try:
                if mutation and method.upper() == "POST" and (
                    self._halted or self._read_halt_state()
                ):
                    self._halted = True
                    raise ExchangeAdapterError(
                        ExchangeErrorCode.EXCHANGE_HALTED,
                        "Binance kill switch became active before order submission.",
                    )
                response = await self._client.request(
                    method,
                    path,
                    params=values,
                    headers=(
                        {"X-MBX-APIKEY": api_key.reveal()}
                        if api_key is not None
                        else None
                    ),
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                self._record_failure()
                if mutation:
                    raise ExchangeAdapterError(
                        ExchangeErrorCode.TIMEOUT_UNKNOWN,
                        (
                            "Binance mutation request outcome is unknown; "
                            "query the order before retrying."
                        ),
                        outcome_unknown=True,
                    ) from exc
                if attempt + 1 >= attempts:
                    raise ExchangeAdapterError(
                        ExchangeErrorCode.NETWORK,
                        "Binance request transport failed.",
                        retryable=True,
                    ) from exc
                await asyncio.sleep(min(0.5 * (2**attempt), 5.0))
                continue
            if response.status_code in (418, 429):
                self._record_failure()
                retry_after = self._retry_after(response)
                if response.status_code == 418 or attempt + 1 >= attempts:
                    raise ExchangeAdapterError(
                        ExchangeErrorCode.RATE_LIMIT,
                        "Binance rate limit response; request halted.",
                        retryable=False,
                        retry_after=retry_after,
                        venue_code=str(response.status_code),
                    )
                delay = (
                    retry_after
                    if retry_after is not None
                    else min(0.5 * (2**attempt), 5.0)
                )
                await asyncio.sleep(delay)
                continue
            if response.status_code >= 500:
                self._record_failure()
                if not mutation and attempt + 1 < attempts:
                    await asyncio.sleep(min(0.5 * (2**attempt), 5.0))
                    continue
                raise ExchangeAdapterError(
                    (
                        ExchangeErrorCode.TIMEOUT_UNKNOWN
                        if mutation
                        else ExchangeErrorCode.UNAVAILABLE
                    ),
                    "Binance server error; request outcome must be reconciled.",
                    retryable=not mutation,
                    outcome_unknown=mutation,
                    venue_code=str(response.status_code),
                )
            try:
                data = response.json()
            except ValueError as exc:
                self._record_failure()
                raise ExchangeAdapterError(
                    ExchangeErrorCode.UNKNOWN,
                    "Binance returned invalid JSON.",
                ) from exc
            if response.is_error or (
                isinstance(data, dict)
                and "code" in data
                and int(data["code"]) < 0
            ):
                code = (
                    str(data.get("code", response.status_code))
                    if isinstance(data, dict)
                    else str(response.status_code)
                )
                if (
                    signed
                    and method.upper() == "GET"
                    and not mutation
                    and code == "-1021"
                    and not _clock_skew_retried
                ):
                    # A timestamp rejection is definitive and a signed GET is
                    # safe to replay after refreshing the exchange clock offset.
                    await self.synchronize_clock()
                    return await self._request_json(
                        method,
                        path,
                        params,
                        signed=True,
                        mutation=False,
                        _clock_skew_retried=True,
                    )
                self._record_failure()
                category = self._error_category(response.status_code, code)
                raise ExchangeAdapterError(
                    category,
                    "Binance rejected the API request.",
                    retryable=False,
                    venue_code=code,
                    outcome_unknown=mutation and code in {"-1007", "-1006"},
                )
            self._consecutive_errors = 0
            return data
        self._record_failure()
        raise ExchangeAdapterError(
            ExchangeErrorCode.UNAVAILABLE,
            "Binance request retry budget exhausted.",
        )

    def _record_failure(self) -> None:
        self._consecutive_errors += 1
        if self._consecutive_errors >= self._error_halt_threshold and hasattr(self, "_journal"):
            self._halted = True
            self._write_halt_state(True)

    def _init_journal(self) -> None:
        if self._journal_path != ":memory:":
            Path(self._journal_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self._journal = sqlite3.connect(self._journal_path, check_same_thread=False)
        self._journal.row_factory = sqlite3.Row
        self._journal.execute("PRAGMA journal_mode=WAL")
        self._journal.execute(
            """
            CREATE TABLE IF NOT EXISTS binance_order_intents (
                client_order_id TEXT PRIMARY KEY,
                symbol TEXT NOT NULL,
                fingerprint TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT,
                instrument_key TEXT NOT NULL,
                instrument_json TEXT NOT NULL
            )
            """
        )
        self._journal.execute(
            """
            CREATE TABLE IF NOT EXISTS binance_adapter_state (
                state_key TEXT PRIMARY KEY,
                state_value TEXT NOT NULL
            )
            """
        )
        self._journal.commit()

    def _journal_get(self, client_order_id: str) -> tuple[str, str, str] | None:
        row = self._journal.execute(
            "SELECT symbol, fingerprint, status FROM binance_order_intents WHERE client_order_id=?",
            (client_order_id,),
        ).fetchone()
        if row is None:
            return None
        return (
            str(row["symbol"]),
            str(row["fingerprint"]),
            str(row["status"]),
        )

    def _journal_put(
        self,
        order: OrderRequest,
        symbol: str,
        fingerprint: str,
        status: str,
        result: str | None,
    ) -> None:
        self._journal.execute(
            """
            INSERT INTO binance_order_intents (
                client_order_id, symbol, fingerprint, status, result_json,
                instrument_key, instrument_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order.client_order_id,
                symbol,
                fingerprint,
                status,
                result,
                self._instrument_key(order.instrument),
                json.dumps({
                    "exchange_id": order.instrument.exchange_id,
                    "symbol": order.instrument.symbol,
                    "base_asset": order.instrument.base_asset,
                    "quote_asset": order.instrument.quote_asset,
                    "market_type": order.instrument.market_type,
                    "product_type": order.instrument.product_type,
                    "supports_long": order.instrument.supports_long,
                    "supports_short": order.instrument.supports_short,
                    "is_active": order.instrument.is_active,
                }),
            ),
        )
        self._journal.commit()

    def _journal_result(self, client_order_id: str) -> OrderResult | None:
        row = self._journal.execute(
            "SELECT result_json FROM binance_order_intents WHERE client_order_id=?",
            (client_order_id,),
        ).fetchone()
        if row is None or row["result_json"] is None:
            return None
        payload = json.loads(str(row["result_json"]))
        return OrderResult(
            client_order_id=str(payload["client_order_id"]),
            status=OrderStatus(str(payload["status"])),
            updated_at=datetime.fromisoformat(str(payload["updated_at"])),
            exchange_order_id=payload.get("exchange_order_id"),
            filled_quantity=Decimal(str(payload["filled_quantity"])),
            average_fill_price=(
                Decimal(str(payload["average_fill_price"]))
                if payload.get("average_fill_price") is not None else None
            ),
            fee_amount=(
                Decimal(str(payload["fee_amount"]))
                if payload.get("fee_amount") is not None else None
            ),
            fee_currency=payload.get("fee_currency"),
        )

    def _journal_update(self, client_order_id: str, status: str, result: str | None) -> None:
        self._journal.execute(
            """
            UPDATE binance_order_intents
            SET status=?, result_json=COALESCE(?, result_json)
            WHERE client_order_id=?
            """,
            (status, result, client_order_id),
        )
        self._journal.commit()

    def _journal_instrument(self, client_order_id: str) -> Instrument | None:
        row = self._journal.execute(
            "SELECT instrument_key FROM binance_order_intents WHERE client_order_id=?",
            (client_order_id,),
        ).fetchone()
        if row is None:
            return None
        key = str(row["instrument_key"])
        tracked = next((item for item in self._tracked if self._instrument_key(item) == key), None)
        if tracked is not None:
            return tracked
        raw = self._journal.execute(
            "SELECT instrument_json FROM binance_order_intents WHERE client_order_id=?",
            (client_order_id,),
        ).fetchone()
        if raw is None:
            return None
        item = json.loads(str(raw["instrument_json"]))
        return Instrument(
            exchange_id=item["exchange_id"],
            symbol=item["symbol"],
            base_asset=item["base_asset"],
            quote_asset=item["quote_asset"],
            market_type=item["market_type"],
            product_type=item["product_type"],
            supports_long=bool(item["supports_long"]),
            supports_short=bool(item["supports_short"]),
            is_active=bool(item["is_active"]),
        )

    @staticmethod
    def _instrument_key(instrument: Instrument) -> str:
        return "|".join(
            (
                instrument.exchange_id,
                instrument.market_type,
                instrument.product_type,
                instrument.symbol,
            )
        )

    @staticmethod
    def _fingerprint(order: OrderRequest) -> str:
        values = (
            BinanceSpotAdapter._instrument_key(order.instrument),
            order.side.value,
            order.order_type.value,
            format(order.quantity, "f"),
            format(order.limit_price, "f") if order.limit_price is not None else "",
            str(order.reduce_only),
        )
        return hashlib.sha256("|".join(values).encode()).hexdigest()

    def _write_halt_state(self, halted: bool) -> None:
        self._journal.execute(
            """
            INSERT INTO binance_adapter_state (state_key, state_value)
            VALUES ('halted', ?)
            ON CONFLICT(state_key)
            DO UPDATE SET state_value=excluded.state_value
            """,
            ("true" if halted else "false",),
        )
        self._journal.commit()

    @staticmethod
    def _result_json(result: OrderResult) -> str:
        return json.dumps({
            "client_order_id": result.client_order_id,
            "status": result.status.value,
            "updated_at": result.updated_at.isoformat(),
            "exchange_order_id": result.exchange_order_id,
            "filled_quantity": str(result.filled_quantity),
            "average_fill_price": (
                str(result.average_fill_price)
                if result.average_fill_price is not None
                else None
            ),
            "fee_amount": str(result.fee_amount) if result.fee_amount is not None else None,
            "fee_currency": result.fee_currency,
        })

    @staticmethod
    def _unique_trade_rows(
        rows: Sequence[Mapping[str, Any]],
    ) -> tuple[Mapping[str, Any], ...]:
        """Ignore repeated exchange trade IDs while preserving ID-less rows."""
        seen_trade_ids: set[str] = set()
        unique_rows: list[Mapping[str, Any]] = []
        for row in rows:
            raw_trade_id = row.get("id")
            if raw_trade_id is None:
                raw_trade_id = row.get("tradeId")
            if raw_trade_id is not None:
                trade_id = str(raw_trade_id).strip()
                if trade_id and trade_id in seen_trade_ids:
                    continue
                if trade_id:
                    seen_trade_ids.add(trade_id)
            unique_rows.append(row)
        return tuple(unique_rows)

    @staticmethod
    def _single_asset_commission_summary(
        fills: Sequence[Mapping[str, Any]],
    ) -> tuple[Decimal | None, str | None]:
        """Return a complete single-asset summary; incomplete/mixed data is unknown."""
        totals: dict[str, Decimal] = {}
        for item in fills:
            if "commission" not in item or item["commission"] is None:
                return None, None
            try:
                amount = Decimal(str(item["commission"]))
            except (InvalidOperation, ValueError, TypeError):
                return None, None
            if not amount.is_finite() or amount < _ZERO:
                return None, None
            if amount == _ZERO:
                continue
            raw_asset = item.get("commissionAsset")
            if not isinstance(raw_asset, str) or not raw_asset.strip():
                return None, None
            asset = raw_asset.strip().upper()
            totals[asset] = totals.get(asset, _ZERO) + amount
        if len(totals) != 1:
            return None, None
        asset, amount = next(iter(totals.items()))
        return amount, asset

    def _result_from_payload(self, payload: dict[str, Any]) -> OrderResult:
        status_text = str(payload.get("status", "UNKNOWN"))
        status = _STATUS.get(status_text, OrderStatus.UNKNOWN)
        filled = Decimal(str(payload.get("executedQty", "0")))
        quote_filled = Decimal(str(payload.get("cummulativeQuoteQty", "0")))
        average = quote_filled / filled if filled > _ZERO else None
        fills = self._unique_trade_rows(payload.get("fills", []))
        fee, fee_currency = self._single_asset_commission_summary(fills)
        updated_ms = int(
            payload.get(
                "updateTime",
                payload.get(
                    "transactTime",
                    int(self._clock.now_utc().timestamp() * 1000),
                ),
            )
        )
        return OrderResult(
            client_order_id=str(payload.get("clientOrderId", payload.get("origClientOrderId", ""))),
            status=status,
            updated_at=datetime.fromtimestamp(updated_ms / 1000, tz=UTC),
            exchange_order_id=(
                str(payload.get("orderId"))
                if payload.get("orderId") is not None
                else None
            ),
            filled_quantity=filled,
            average_fill_price=average,
            fee_amount=fee,
            fee_currency=fee_currency,
        )

    @staticmethod
    def _positive_or_none(value: object) -> Decimal | None:
        if value is None:
            return None
        parsed = Decimal(str(value))
        return parsed if parsed > _ZERO else None

    @staticmethod
    def _sum_commission_components(payload: dict[str, Any], side: str) -> Decimal:
        total = _ZERO
        for group in ("standardCommission", "taxCommission", "specialCommission"):
            values = payload.get(group, {})
            if isinstance(values, dict) and side in values:
                total += Decimal(str(values[side]))
        return total


    @staticmethod
    def _retry_after(response: httpx.Response) -> float | None:
        value = response.headers.get("Retry-After")
        if value is None:
            return None
        try:
            parsed = float(value)
        except ValueError:
            return None
        return parsed if math.isfinite(parsed) and parsed >= 0 else None

    @staticmethod
    def _error_category(status: int, code: str) -> ExchangeErrorCode:
        if code in {"-2013", "-1121"}:
            return (
                ExchangeErrorCode.INVALID_SYMBOL
                if code == "-1121"
                else ExchangeErrorCode.UNAVAILABLE
            )
        if code in {"-2014", "-2015", "-1022", "-1021"} or status == 401:
            return ExchangeErrorCode.AUTHENTICATION
        if status == 403:
            return ExchangeErrorCode.IP_RESTRICTION
        if status in {418, 429}:
            return ExchangeErrorCode.RATE_LIMIT
        if code in {"-2010", "-2018", "-2019"}:
            return ExchangeErrorCode.INSUFFICIENT_BALANCE
        if code in {"-1013", "-1100", "-1102", "-1111", "-1116", "-1117"}:
            return ExchangeErrorCode.INVALID_ORDER
        return ExchangeErrorCode.UNKNOWN

    def _validate_instrument(self, instrument: Instrument) -> None:
        if (
            instrument.exchange_id != self.exchange_id
            or instrument.market_type != "crypto"
            or instrument.product_type != "spot"
            or not instrument.supports_long
            or not instrument.is_active
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Binance adapter only supports Spot instruments.",
            )

    @staticmethod
    def _symbol(instrument: Instrument) -> str:
        BinanceSpotAdapter._validate_static_instrument(instrument)
        return f"{instrument.base_asset}{instrument.quote_asset}"

    @staticmethod
    def _validate_static_instrument(instrument: Instrument) -> None:
        if (
            instrument.exchange_id != "binance"
            or instrument.market_type != "crypto"
            or instrument.product_type != "spot"
            or not instrument.supports_long
            or not instrument.is_active
        ):
            raise ExchangeAdapterError(
                ExchangeErrorCode.INVALID_SYMBOL,
                "Instrument is not Binance Spot.",
            )

    def _ensure_credentials(self) -> None:
        if self._api_key is None or self._api_secret is None:
            raise ExchangeAdapterError(
                ExchangeErrorCode.AUTHENTICATION,
                "Binance credentials are not configured.",
            )

    def _ensure_open(self) -> None:
        if self._closed:
            raise ExchangeAdapterError(ExchangeErrorCode.UNAVAILABLE, "Binance adapter is closed.")

    def _read_halt_state(self) -> bool:
        if not hasattr(self, "_journal"):
            return False
        row = self._journal.execute(
            "SELECT state_value FROM binance_adapter_state WHERE state_key='halted'"
        ).fetchone()
        return row is not None and str(row["state_value"]) == "true"


__all__ = [
    "BinanceAssetCommission",
    "BinanceOrderFeeAttribution",
    "BinanceSpotAdapter",
    "LocalExchangeState",
]
