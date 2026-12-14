"""Read-only historical Spot candles from verified cross-venue identities.

This module fetches exchange candles into transient, provenance-tagged slices.
It intentionally does not write to market storage or combine venue OHLCV with
the primary exchange candle series.
"""

from __future__ import annotations

import asyncio
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Protocol

import httpx

from .asset_identity import AssetIdentityRegistry, AssetInstrumentAlias
from .foundation import DomainValidationError, Instrument
from .market_intelligence import (
    AsyncRequestPacer,
    Candle,
    ExchangeAdapterError,
    ExchangeRateLimitError,
    MarketDataNormalizationError,
)

_BYBIT_INTERVALS: Mapping[str, tuple[str, timedelta]] = {
    "1m": ("1", timedelta(minutes=1)),
    "3m": ("3", timedelta(minutes=3)),
    "5m": ("5", timedelta(minutes=5)),
    "15m": ("15", timedelta(minutes=15)),
    "30m": ("30", timedelta(minutes=30)),
    "1h": ("60", timedelta(hours=1)),
    "2h": ("120", timedelta(hours=2)),
    "4h": ("240", timedelta(hours=4)),
    "6h": ("360", timedelta(hours=6)),
    "12h": ("720", timedelta(hours=12)),
    "1d": ("D", timedelta(days=1)),
    "1w": ("W", timedelta(days=7)),
}
_RETRYABLE_HTTP_STATUSES = frozenset({500, 502, 503, 504})
_MAX_PAGE_SIZE = 1000


def _aware_utc(value: datetime, field_name: str) -> datetime:
    if not isinstance(value, datetime):
        raise DomainValidationError(f"{field_name} must be a datetime.")
    if value.tzinfo is None or value.utcoffset() is None:
        raise DomainValidationError(f"{field_name} must be timezone-aware.")
    return value.astimezone(UTC)


def _to_milliseconds(value: datetime, field_name: str) -> int:
    timestamp = _aware_utc(value, field_name).timestamp()
    return int(timestamp * 1000)


def _parse_decimal(value: object, field_name: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise MarketDataNormalizationError(
            f"Bybit returned an invalid decimal for {field_name}."
        ) from exc
    if not result.is_finite():
        raise MarketDataNormalizationError(
            f"Bybit returned a non-finite decimal for {field_name}."
        )
    return result


def _bybit_symbol(instrument: Instrument) -> str:
    if instrument.exchange_id != "bybit":
        raise ExchangeAdapterError("Bybit history adapter received a different exchange.")
    if instrument.market_type != "crypto" or instrument.product_type != "spot":
        raise ExchangeAdapterError("Bybit history adapter supports Spot instruments only.")

    normalised_symbol = (
        instrument.symbol.strip().upper()
        .replace("/", "")
        .replace("-", "")
        .replace("_", "")
    )
    expected_symbol = instrument.base_asset + instrument.quote_asset
    if normalised_symbol != expected_symbol:
        raise ExchangeAdapterError(
            "Bybit instrument symbol does not match its base and quote assets."
        )
    return normalised_symbol


def _is_bybit_candle_open_aligned(
    open_time: datetime,
    timeframe: str,
    duration: timedelta,
) -> bool:
    if open_time.microsecond != 0:
        return False
    if timeframe == "1w":
        return (
            open_time.weekday() == 0
            and open_time.hour == 0
            and open_time.minute == 0
            and open_time.second == 0
        )
    interval_seconds = int(duration.total_seconds())
    return int(open_time.timestamp()) % interval_seconds == 0


def _parse_bybit_row(
    row: object,
    instrument: Instrument,
    timeframe: str,
    duration: timedelta,
) -> Candle:
    if not isinstance(row, list) or len(row) < 7:
        raise MarketDataNormalizationError("Bybit returned a malformed Spot kline row.")
    try:
        open_time_ms = int(str(row[0]))
        if open_time_ms < 0:
            raise ValueError("negative candle timestamp")
        open_time = datetime.fromtimestamp(open_time_ms / 1000, tz=UTC)
    except (TypeError, ValueError, OverflowError, OSError) as exc:
        raise MarketDataNormalizationError(
            "Bybit returned an invalid Spot kline timestamp."
        ) from exc
    if not _is_bybit_candle_open_aligned(open_time, timeframe, duration):
        raise MarketDataNormalizationError(
            "Bybit returned a Spot candle with an off-interval open time."
        )

    open_price = _parse_decimal(row[1], "open")
    high_price = _parse_decimal(row[2], "high")
    low_price = _parse_decimal(row[3], "low")
    close_price = _parse_decimal(row[4], "close")
    base_volume = _parse_decimal(row[5], "base volume")
    quote_volume = _parse_decimal(row[6], "quote turnover")
    if base_volume < 0 or quote_volume < 0:
        raise MarketDataNormalizationError(
            "Bybit returned negative Spot candle volume."
        )

    return Candle(
        instrument=instrument,
        timeframe=timeframe,
        open_time=open_time,
        close_time=open_time + duration - timedelta(milliseconds=1),
        open=open_price,
        high=high_price,
        low=low_price,
        close=close_price,
        base_volume=base_volume,
        quote_volume=quote_volume,
    )


class CrossVenueHistoryAdapter(Protocol):
    """Read-only port returning one venue's independently identified candles."""

    @property
    def exchange_id(self) -> str: ...

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime,
        end_time: datetime,
    ) -> tuple[Candle, ...]: ...

    async def close(self) -> None: ...


class BybitSpotHistoryAdapter:
    """Read-only Bybit V5 Spot kline reader with bounded reverse pagination."""

    exchange_id = "bybit"

    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        *,
        base_url: str = "https://api.bybit.com",
        requests_per_second: float = 5.0,
        max_concurrent_requests: int = 1,
        max_retries: int = 3,
        page_limit: int = _MAX_PAGE_SIZE,
        max_pages: int = 250,
    ) -> None:
        if not math.isfinite(requests_per_second) or requests_per_second <= 0:
            raise DomainValidationError("requests_per_second must be finite and positive.")
        if not 0 <= max_retries <= 8:
            raise DomainValidationError("max_retries must be between 0 and 8.")
        if not 1 <= page_limit <= _MAX_PAGE_SIZE:
            raise DomainValidationError("Bybit page_limit must be between 1 and 1000.")
        if not 1 <= max_pages <= 1000:
            raise DomainValidationError("max_pages must be between 1 and 1000.")
        if not base_url.startswith("https://"):
            raise DomainValidationError("Bybit base_url must use HTTPS.")

        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=httpx.Timeout(20.0),
            headers={"User-Agent": "crypto-ai-trader/0.1"},
        )
        self._pacer = AsyncRequestPacer(
            max_concurrent_requests,
            requests_per_second,
        )
        self._max_retries = max_retries
        self._page_limit = page_limit
        self._max_pages = max_pages
        self._closed = False

    async def __aenter__(self) -> BybitSpotHistoryAdapter:
        return self

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> None:
        await self.close()

    async def close(self) -> None:
        if not self._closed and self._owns_client:
            await self._client.aclose()
        self._closed = True

    async def _request_page(
        self,
        symbol: str,
        interval: str,
        start_ms: int,
        end_ms: int,
    ) -> list[object]:
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                async with self._pacer.request_slot():
                    response = await self._client.get(
                        "/v5/market/kline",
                        params={
                            "category": "spot",
                            "symbol": symbol,
                            "interval": interval,
                            "start": start_ms,
                            "end": end_ms,
                            "limit": self._page_limit,
                        },
                    )

                if response.status_code in {418, 429}:
                    raw_retry_after = response.headers.get("Retry-After", "")
                    try:
                        retry_after = float(raw_retry_after)
                        if not math.isfinite(retry_after) or retry_after < 0:
                            raise ValueError("invalid Retry-After")
                        retry_after = min(retry_after, 60.0)
                    except ValueError:
                        retry_after = min(2.0 ** attempt, 15.0)
                    await self._pacer.defer_for(retry_after)
                    last_error = ExchangeRateLimitError(
                        "Bybit rate-limited the public Spot history request."
                    )
                    if attempt >= self._max_retries:
                        raise last_error
                    await asyncio.sleep(retry_after)
                    continue

                if response.status_code in _RETRYABLE_HTTP_STATUSES:
                    last_error = ExchangeAdapterError(
                        f"Bybit returned transient HTTP status {response.status_code}."
                    )
                    if attempt >= self._max_retries:
                        raise last_error
                    await asyncio.sleep(min(2.0 ** attempt, 10.0))
                    continue

                response.raise_for_status()
                try:
                    payload = response.json()
                except ValueError as exc:
                    raise MarketDataNormalizationError(
                        "Bybit returned invalid JSON for its Spot kline response."
                    ) from exc
                if not isinstance(payload, dict):
                    raise MarketDataNormalizationError(
                        "Bybit returned a malformed Spot kline response."
                    )
                raw_code = payload.get("retCode")
                try:
                    return_code = int(str(raw_code))
                except (TypeError, ValueError) as exc:
                    raise MarketDataNormalizationError(
                        "Bybit Spot kline response omitted a valid return code."
                    ) from exc

                if return_code == 10006:
                    last_error = ExchangeRateLimitError(
                        "Bybit rate-limited the public Spot history request."
                    )
                    if attempt >= self._max_retries:
                        raise last_error
                    delay = min(2.0 ** attempt, 15.0)
                    await self._pacer.defer_for(delay)
                    await asyncio.sleep(delay)
                    continue
                if return_code != 0:
                    message = str(payload.get("retMsg", "unknown API error"))
                    raise ExchangeAdapterError(
                        f"Bybit Spot kline request failed with code {return_code}: "
                        f"{message}."
                    )

                result = payload.get("result")
                if not isinstance(result, dict):
                    raise MarketDataNormalizationError(
                        "Bybit Spot kline response omitted its result object."
                    )
                if (
                    str(result.get("category", "")).lower() != "spot"
                    or str(result.get("symbol", "")).upper() != symbol
                ):
                    raise MarketDataNormalizationError(
                        "Bybit Spot kline response identity does not match the request."
                    )
                rows = result.get("list")
                if not isinstance(rows, list):
                    raise MarketDataNormalizationError(
                        "Bybit Spot kline response omitted its candle list."
                    )
                return rows
            except httpx.TimeoutException as exc:
                last_error = ExchangeAdapterError(
                    "Bybit public Spot history request timed out."
                )
                if attempt >= self._max_retries:
                    raise last_error from exc
                await asyncio.sleep(min(2.0 ** attempt, 10.0))
            except httpx.HTTPStatusError as exc:
                raise ExchangeAdapterError(
                    f"Bybit public Spot history request returned HTTP "
                    f"{exc.response.status_code}."
                ) from exc
            except httpx.RequestError as exc:
                last_error = ExchangeAdapterError(
                    "Bybit public Spot history request failed."
                )
                if attempt >= self._max_retries:
                    raise last_error from exc
                await asyncio.sleep(min(2.0 ** attempt, 10.0))

        if last_error is not None:
            raise last_error
        raise ExchangeAdapterError("Bybit public Spot history request failed.")

    async def get_ohlcv(
        self,
        instrument: Instrument,
        timeframe: str,
        start_time: datetime,
        end_time: datetime,
    ) -> tuple[Candle, ...]:
        """Return completed candles with opens in [start_time, end_time).

        Bybit returns rows newest-first, with at most 1000 per page. Pagination
        moves the end cursor strictly backwards. Missing/no-trade intervals are
        left absent; no synthetic candles are created.
        """
        if self._closed:
            raise ExchangeAdapterError("Bybit history adapter is closed.")
        symbol = _bybit_symbol(instrument)
        interval_details = _BYBIT_INTERVALS.get(timeframe)
        if interval_details is None:
            raise DomainValidationError(
                f"Bybit history timeframe {timeframe!r} is not supported."
            )
        interval, duration = interval_details
        start = _aware_utc(start_time, "start_time")
        end = _aware_utc(end_time, "end_time")
        start_ms = _to_milliseconds(start, "start_time")
        end_ms = _to_milliseconds(end, "end_time")
        if start_ms >= end_ms:
            raise DomainValidationError("History end_time must follow start_time.")

        page_end_ms = end_ms - 1
        candles_by_open: dict[datetime, Candle] = {}
        now = datetime.now(UTC)

        for _ in range(self._max_pages):
            rows = await self._request_page(
                symbol,
                interval,
                start_ms,
                page_end_ms,
            )
            if not rows:
                break

            page_timestamps: list[int] = []
            for row in rows:
                candle = _parse_bybit_row(row, instrument, timeframe, duration)
                page_timestamps.append(_to_milliseconds(candle.open_time, "candle open_time"))
                if not start <= candle.open_time < end:
                    continue
                # A candle must be fully inside the request window and closed
                # by both the requested as-of bound and current wall-clock time.
                # Partial boundary candles are omitted, never clipped.
                if candle.close_time >= end or candle.close_time >= now:
                    continue
                previous = candles_by_open.get(candle.open_time)
                if previous is not None and previous != candle:
                    raise MarketDataNormalizationError(
                        "Bybit returned conflicting candles across history pages."
                    )
                candles_by_open[candle.open_time] = candle

            if not page_timestamps:
                break
            oldest_open_ms = min(page_timestamps)
            if oldest_open_ms <= start_ms:
                break
            if oldest_open_ms >= page_end_ms:
                raise MarketDataNormalizationError(
                    "Bybit Spot history pagination did not move backwards."
                )
            page_end_ms = oldest_open_ms - 1
        else:
            raise ExchangeAdapterError(
                "Bybit history exceeded the configured maximum page count."
            )

        return tuple(
            candles_by_open[key]
            for key in sorted(candles_by_open)
        )


@dataclass(frozen=True, slots=True)
class VenueHistorySlice:
    """Transient candles from one exact venue instrument and identity interval."""

    canonical_asset_id: str
    alias: AssetInstrumentAlias
    requested_start: datetime
    requested_end: datetime
    retrieved_at: datetime
    candles: tuple[Candle, ...]

    def __post_init__(self) -> None:
        start = _aware_utc(self.requested_start, "requested_start")
        end = _aware_utc(self.requested_end, "requested_end")
        retrieved = _aware_utc(self.retrieved_at, "retrieved_at")
        if start < self.alias.valid_from or (
            self.alias.valid_until is not None and end > self.alias.valid_until
        ):
            raise DomainValidationError(
                "Venue history slice exceeds its verified identity interval."
            )
        if start >= end:
            raise DomainValidationError("Venue history slice end must follow start.")
        if self.canonical_asset_id != self.alias.canonical_asset_id:
            raise DomainValidationError("Venue history slice identity does not match alias.")
        previous_open_time: datetime | None = None
        for candle in self.candles:
            if (
                previous_open_time is not None
                and candle.open_time <= previous_open_time
            ):
                raise DomainValidationError(
                    "Venue history candles must be unique and chronological."
                )
            previous_open_time = candle.open_time
            if candle.instrument != self.alias.instrument:
                raise DomainValidationError(
                    "Venue history slice contains a different instrument."
                )
            if not start <= candle.open_time < end:
                raise DomainValidationError(
                    "Venue history candle falls outside its requested interval."
                )
            if not self.alias.is_valid_at(candle.open_time):
                raise DomainValidationError(
                    "Venue history candle falls outside its verified identity interval."
                )
            if candle.close_time >= end:
                raise DomainValidationError(
                    "Venue history candle closes outside its requested as-of boundary."
                )
            if candle.close_time >= retrieved:
                raise DomainValidationError(
                    "Venue history slice contains an unfinished candle."
                )
        object.__setattr__(self, "requested_start", start)
        object.__setattr__(self, "requested_end", end)
        object.__setattr__(self, "retrieved_at", retrieved)


class CrossVenueHistoryClient:
    """Fetch separately identified histories only for explicitly verified aliases.

    This client is intentionally read-only. It does not persist results, convert
    quote currencies, splice candles from different exchanges, or guess identity
    from a symbol. The caller receives one VenueHistorySlice per alias interval.
    """

    def __init__(
        self,
        registry: AssetIdentityRegistry,
        adapters: Sequence[CrossVenueHistoryAdapter],
        *,
        quote_assets: Sequence[str] = ("USDT",),
    ) -> None:
        if not quote_assets:
            raise DomainValidationError("At least one quote asset must be configured.")
        selected_quotes = frozenset(
            item.strip().upper() for item in quote_assets if item.strip()
        )
        if not selected_quotes:
            raise DomainValidationError("Quote asset scope cannot be empty.")

        adapter_map: dict[str, CrossVenueHistoryAdapter] = {}
        for adapter in adapters:
            exchange_id = adapter.exchange_id.strip().lower()
            if not exchange_id:
                raise DomainValidationError("History adapter exchange_id cannot be empty.")
            if exchange_id in adapter_map:
                raise DomainValidationError(
                    f"Duplicate cross-venue history adapter: {exchange_id}."
                )
            adapter_map[exchange_id] = adapter

        self._registry = registry
        self._adapters = adapter_map
        self._quote_assets = selected_quotes

    async def fetch_asset_history(
        self,
        canonical_asset_id: str,
        start_time: datetime,
        end_time: datetime,
        timeframe: str = "5m",
    ) -> tuple[VenueHistorySlice, ...]:
        """Fetch overlapping verified Spot aliases as separate venue slices."""
        start = _aware_utc(start_time, "start_time")
        end = _aware_utc(end_time, "end_time")
        if start >= end:
            raise DomainValidationError("History end_time must follow start_time.")

        slices: list[VenueHistorySlice] = []
        for alias in self._registry.aliases_for(canonical_asset_id):
            instrument = alias.instrument
            if instrument.product_type != "spot":
                continue
            if instrument.quote_asset not in self._quote_assets:
                continue
            adapter = self._adapters.get(instrument.exchange_id)
            if adapter is None:
                continue

            segment_start = max(start, alias.valid_from)
            segment_end = min(end, alias.valid_until) if alias.valid_until else end
            if segment_start >= segment_end:
                continue

            candles = await adapter.get_ohlcv(
                instrument,
                timeframe,
                segment_start,
                segment_end,
            )
            retrieved_at = datetime.now(UTC)
            slices.append(
                VenueHistorySlice(
                    canonical_asset_id=alias.canonical_asset_id,
                    alias=alias,
                    requested_start=segment_start,
                    requested_end=segment_end,
                    retrieved_at=retrieved_at,
                    candles=tuple(candles),
                )
            )

        return tuple(sorted(
            slices,
            key=lambda item: (
                item.alias.instrument.exchange_id,
                item.requested_start,
                item.alias.instrument.symbol,
            ),
        ))

    async def close(self) -> None:
        """Close every configured adapter."""
        await asyncio.gather(*(adapter.close() for adapter in self._adapters.values()))
