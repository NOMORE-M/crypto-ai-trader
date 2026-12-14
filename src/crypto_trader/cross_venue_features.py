"""Point-in-time research features from independently stored venue histories.

This module is deliberately separate from the production MarketFeatureEngine.
It calculates research metrics from already-fetched, provenance-tagged history
slices and never reads from or writes to the market-data repository.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from statistics import median
from types import MappingProxyType

from .asset_identity import AssetIdentityRegistry, AssetInstrumentAlias
from .cross_venue_history import VenueHistorySlice
from .foundation import DomainValidationError, Instrument
from .market_intelligence import Candle, _timeframe_duration

_ZERO = Decimal("0")
_ONE = Decimal("1")
_TEN_THOUSAND = Decimal("10000")


def _utc(value: datetime, name: str) -> datetime:
    if not isinstance(value, datetime):
        raise DomainValidationError(f"{name} must be a datetime.")
    if value.tzinfo is None or value.utcoffset() is None:
        raise DomainValidationError(f"{name} must be timezone-aware.")
    return value.astimezone(UTC)


def _median(values: Sequence[Decimal]) -> Decimal | None:
    if not values:
        return None
    return Decimal(str(median(values)))


@dataclass(frozen=True, slots=True)
class CrossVenueFeatureConfig:
    """Point-in-time availability, freshness and lookback controls."""

    timeframe: str = "5m"
    publication_lag: timedelta = timedelta(minutes=1)
    maximum_source_age: timedelta = timedelta(minutes=15)
    short_return_bars: int = 3
    long_return_bars: int = 12
    volume_lookback_bars: int = 12
    maximum_cross_venue_skew: timedelta = timedelta(0)

    def __post_init__(self) -> None:
        _timeframe_duration(self.timeframe)
        if not isinstance(self.publication_lag, timedelta):
            raise DomainValidationError("publication_lag must be a timedelta.")
        if not isinstance(self.maximum_source_age, timedelta):
            raise DomainValidationError("maximum_source_age must be a timedelta.")
        if not isinstance(self.maximum_cross_venue_skew, timedelta):
            raise DomainValidationError("maximum_cross_venue_skew must be a timedelta.")
        if self.maximum_cross_venue_skew < timedelta(0):
            raise DomainValidationError("maximum_cross_venue_skew cannot be negative.")
        if self.publication_lag < timedelta(0):
            raise DomainValidationError("publication_lag cannot be negative.")
        if self.maximum_source_age <= timedelta(0):
            raise DomainValidationError("maximum_source_age must be positive.")
        for name in (
            "short_return_bars",
            "long_return_bars",
            "volume_lookback_bars",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise DomainValidationError(f"{name} must be a positive integer.")
        if self.long_return_bars <= self.short_return_bars:
            raise DomainValidationError(
                "long_return_bars must be greater than short_return_bars."
            )


@dataclass(frozen=True, slots=True)
class _FreshVenue:
    history: VenueHistorySlice
    latest_index: int
    age: timedelta


class CrossVenuePointInTimeFeatureCalculator:
    """Calculate conservative, research-only multi-venue context metrics.

    A primary instrument must resolve to a verified canonical identity at the
    supplied feature timestamp. External history is included only when its
    exact Spot alias is also valid at that timestamp and uses the same quote
    asset. The calculator excludes the primary exchange, future/unpublished
    candles, stale data, and any return / volume window with missing bars.

    The returned values are not execution spread estimates. The class does not
    implement MarketFeatureProvider and is not registered with the production
    MarketFeatureEngine.
    """

    def __init__(
        self,
        registry: AssetIdentityRegistry,
        config: CrossVenueFeatureConfig | None = None,
    ) -> None:
        self._registry = registry
        self._config = config or CrossVenueFeatureConfig()
        self._duration = _timeframe_duration(self._config.timeframe)

    @property
    def config(self) -> CrossVenueFeatureConfig:
        return self._config

    def calculate(
        self,
        primary_instrument: Instrument,
        as_of: datetime,
        histories: Sequence[VenueHistorySlice],
    ) -> Mapping[str, Decimal | None]:
        """Return numeric features strictly available at the supplied as-of time."""
        point = _utc(as_of, "as_of")
        resolved_primary = self._registry.resolve(primary_instrument, point)

        output: dict[str, Decimal | None] = {
            "cross_venue.configured_venue_count": _ZERO,
            "cross_venue.fresh_venue_count": _ZERO,
            "cross_venue.synchronous_venue_count": _ZERO,
            "cross_venue.coverage_ratio": None,
            "cross_venue.median_price_return_short": None,
            "cross_venue.median_price_return_long": None,
            "cross_venue.price_return_short_range": None,
            "cross_venue.price_return_long_range": None,
            "cross_venue.median_quote_volume_ratio": None,
            "cross_venue.price_dispersion_bps": None,
            "cross_venue.mean_source_age_seconds": None,
        }
        if resolved_primary is None:
            return MappingProxyType(output)

        active_aliases: dict[str, AssetInstrumentAlias] = {}
        for active_alias in self._registry.aliases_for(resolved_primary.asset_id):
            instrument = active_alias.instrument
            if instrument.exchange_id == primary_instrument.exchange_id:
                continue
            if instrument.product_type != "spot":
                continue
            if instrument.quote_asset != primary_instrument.quote_asset:
                continue
            if not active_alias.is_valid_at(point):
                continue
            exchange_id = instrument.exchange_id
            previous_alias = active_aliases.get(exchange_id)
            if previous_alias is not None:
                raise DomainValidationError(
                    "Multiple active Spot instruments for one source venue and "
                    "canonical asset/quote scope are ambiguous."
                )
            active_aliases[exchange_id] = active_alias

        histories_by_exchange: dict[str, VenueHistorySlice] = {}
        for supplied_history in histories:
            instrument = supplied_history.alias.instrument
            if supplied_history.canonical_asset_id != resolved_primary.asset_id:
                continue
            configured_alias = active_aliases.get(instrument.exchange_id)
            if configured_alias is None or configured_alias != supplied_history.alias:
                continue
            if instrument.exchange_id in histories_by_exchange:
                raise DomainValidationError(
                    "Duplicate venue history slices were supplied for one instrument."
                )
            histories_by_exchange[instrument.exchange_id] = supplied_history

        output["cross_venue.configured_venue_count"] = Decimal(len(active_aliases))
        fresh: list[_FreshVenue] = []
        for exchange_id in sorted(active_aliases):
            selected_history = histories_by_exchange.get(exchange_id)
            if selected_history is None:
                continue
            candles = selected_history.candles
            if any(candle.timeframe != self._config.timeframe for candle in candles):
                raise DomainValidationError(
                    "Venue history timeframe does not match the feature configuration."
                )
            eligible_indices = [
                index
                for index, candle in enumerate(candles)
                if candle.close_time + self._config.publication_lag <= point
            ]
            if not eligible_indices:
                continue
            latest_index = eligible_indices[-1]
            latest = candles[latest_index]
            available_at = latest.close_time + self._config.publication_lag
            age = point - available_at
            if age < timedelta(0) or age > self._config.maximum_source_age:
                continue
            fresh.append(
                _FreshVenue(
                    history=selected_history,
                    latest_index=latest_index,
                    age=age,
                )
            )

        output["cross_venue.fresh_venue_count"] = Decimal(len(fresh))
        if active_aliases:
            output["cross_venue.coverage_ratio"] = (
                Decimal(len(fresh)) / Decimal(len(active_aliases))
            )
        if not fresh:
            return MappingProxyType(output)

        newest_available_at = max(
            item.history.candles[item.latest_index].close_time
            + self._config.publication_lag
            for item in fresh
        )
        synchronous = [
            item
            for item in fresh
            if newest_available_at
            - (
                item.history.candles[item.latest_index].close_time
                + self._config.publication_lag
            )
            <= self._config.maximum_cross_venue_skew
        ]
        output["cross_venue.synchronous_venue_count"] = Decimal(len(synchronous))

        short_returns: list[Decimal] = []
        long_returns: list[Decimal] = []
        volume_ratios: list[Decimal] = []
        latest_prices: list[Decimal] = []
        source_ages = [Decimal(str(item.age.total_seconds())) for item in fresh]

        for item in synchronous:
            candles = item.history.candles
            latest = candles[item.latest_index]
            latest_prices.append(latest.close)

            short_return = self._continuous_return(
                candles,
                item.latest_index,
                self._config.short_return_bars,
                point,
            )
            if short_return is not None:
                short_returns.append(short_return)

            long_return = self._continuous_return(
                candles,
                item.latest_index,
                self._config.long_return_bars,
                point,
            )
            if long_return is not None:
                long_returns.append(long_return)

            volume_ratio = self._continuous_quote_volume_ratio(
                candles,
                item.latest_index,
                self._config.volume_lookback_bars,
                point,
            )
            if volume_ratio is not None:
                volume_ratios.append(volume_ratio)

        output["cross_venue.median_price_return_short"] = _median(short_returns)
        output["cross_venue.median_price_return_long"] = _median(long_returns)
        output["cross_venue.price_return_short_range"] = self._range(short_returns)
        output["cross_venue.price_return_long_range"] = self._range(long_returns)
        output["cross_venue.median_quote_volume_ratio"] = _median(volume_ratios)
        output["cross_venue.price_dispersion_bps"] = self._price_dispersion_bps(latest_prices)
        output["cross_venue.mean_source_age_seconds"] = (
            sum(source_ages, start=_ZERO) / Decimal(len(source_ages))
        )
        return MappingProxyType(output)

    def _continuous_return(
        self,
        candles: Sequence[Candle],
        latest_index: int,
        lookback_bars: int,
        as_of: datetime,
    ) -> Decimal | None:
        """Calculate a return only when every expected bar in its window exists."""
        first_index = latest_index - lookback_bars
        if first_index < 0:
            return None
        selected = candles[first_index : latest_index + 1]
        if len(selected) != lookback_bars + 1:
            return None
        if any(
            candle.close_time + self._config.publication_lag > as_of
            for candle in selected
        ):
            return None
        for previous, current in zip(selected, selected[1:], strict=False):
            if current.open_time - previous.open_time != self._duration:
                return None
        starting_price = selected[0].close
        if starting_price <= _ZERO:
            return None
        return selected[-1].close / starting_price - _ONE

    def _continuous_quote_volume_ratio(
        self,
        candles: Sequence[Candle],
        latest_index: int,
        lookback_bars: int,
        as_of: datetime,
    ) -> Decimal | None:
        """Compare latest quote volume with the prior contiguous-window mean."""
        first_index = latest_index - lookback_bars
        if first_index < 0:
            return None
        selected = candles[first_index : latest_index + 1]
        if len(selected) != lookback_bars + 1:
            return None
        if any(
            candle.close_time + self._config.publication_lag > as_of
            for candle in selected
        ):
            return None
        for previous, current in zip(selected, selected[1:], strict=False):
            if current.open_time - previous.open_time != self._duration:
                return None

        latest_volume = selected[-1].quote_volume
        prior_volumes = [item.quote_volume for item in selected[:-1]]
        if latest_volume is None or any(item is None for item in prior_volumes):
            return None
        typed_prior = [item for item in prior_volumes if item is not None]
        mean_volume = sum(typed_prior, start=_ZERO) / Decimal(len(typed_prior))
        if mean_volume <= _ZERO:
            return None
        return latest_volume / mean_volume

    @staticmethod
    def _range(values: Sequence[Decimal]) -> Decimal | None:
        if len(values) < 2:
            return None
        return max(values) - min(values)

    @staticmethod
    def _price_dispersion_bps(values: Sequence[Decimal]) -> Decimal | None:
        if len(values) < 2:
            return None
        centre = _median(values)
        if centre is None or centre <= _ZERO:
            return None
        return (max(values) - min(values)) / centre * _TEN_THOUSAND
