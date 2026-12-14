"""Effective-dated identity mappings for cross-venue market research.

This module deliberately does not merge candles or observations. It provides
an explicit, evidence-backed mapping from exchange instruments to stable
canonical assets so later research code can join venue data without relying
on ticker equality.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Literal
from urllib.parse import urlsplit

from .foundation import DomainValidationError, Instrument

CanonicalIdentityMethod = Literal[
    "native_asset",
    "contract_address",
    "issuer_reference",
]

InstrumentIdentityMethod = Literal[
    "contract_address",
    "official_rebrand",
    "official_contract_migration",
    "issuer_mapping",
    "official_listing",
]

_ASSET_ID_PATTERN = re.compile(
    r"[a-z][a-z0-9+.-]*:[a-z0-9][a-z0-9:._/-]{0,127}"
)
_CANONICAL_IDENTITY_METHODS = frozenset({
    "native_asset",
    "contract_address",
    "issuer_reference",
})
_INSTRUMENT_IDENTITY_METHODS = frozenset({
    "contract_address",
    "official_rebrand",
    "official_contract_migration",
    "issuer_mapping",
    "official_listing",
})

_InstrumentKey = tuple[str, str, str, str, str, str]


def _normalise_utc(value: datetime, field_name: str) -> datetime:
    if not isinstance(value, datetime):
        raise DomainValidationError(f"{field_name} must be a datetime.")
    if value.tzinfo is None or value.utcoffset() is None:
        raise DomainValidationError(f"{field_name} must be timezone-aware.")
    return value.astimezone(UTC)


def _non_empty_text(value: str, field_name: str) -> str:
    if not isinstance(value, str):
        raise DomainValidationError(f"{field_name} must be a string.")
    normalised = value.strip()
    if not normalised:
        raise DomainValidationError(f"{field_name} must not be empty.")
    return normalised


def _https_url(value: str, field_name: str) -> str:
    normalised = _non_empty_text(value, field_name)
    parsed = urlsplit(normalised)
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise DomainValidationError(f"{field_name} must be an absolute HTTPS URL.")
    return normalised


def _normalise_asset_id(value: str) -> str:
    normalised = _non_empty_text(value, "canonical_asset_id").lower()
    if not _ASSET_ID_PATTERN.fullmatch(normalised):
        raise DomainValidationError(
            "canonical_asset_id must be a namespaced stable identifier, not a ticker."
        )
    return normalised


def _instrument_key(instrument: Instrument) -> _InstrumentKey:
    """Use the complete exchange/product/pair identity, never the ticker alone."""
    return (
        instrument.exchange_id.strip().lower(),
        instrument.market_type.strip().lower(),
        instrument.product_type.strip().lower(),
        instrument.symbol.strip().upper(),
        instrument.base_asset.strip().upper(),
        instrument.quote_asset.strip().upper(),
    )


@dataclass(frozen=True, slots=True)
class CanonicalAsset:
    """Stable identity independent of exchange ticker and listing product."""

    asset_id: str
    display_name: str
    identity_reference: str
    identity_method: CanonicalIdentityMethod
    verified_at: datetime
    evidence_url: str

    def __post_init__(self) -> None:
        asset_id = _normalise_asset_id(self.asset_id)
        display_name = _non_empty_text(self.display_name, "display_name")
        identity_reference = _non_empty_text(
            self.identity_reference,
            "identity_reference",
        )
        if self.identity_method not in _CANONICAL_IDENTITY_METHODS:
            raise DomainValidationError("Unsupported canonical identity method.")
        verified_at = _normalise_utc(self.verified_at, "verified_at")
        evidence_url = _https_url(self.evidence_url, "evidence_url")

        object.__setattr__(self, "asset_id", asset_id)
        object.__setattr__(self, "display_name", display_name)
        object.__setattr__(self, "identity_reference", identity_reference)
        object.__setattr__(self, "verified_at", verified_at)
        object.__setattr__(self, "evidence_url", evidence_url)


@dataclass(frozen=True, slots=True)
class AssetInstrumentAlias:
    """An evidence-backed, half-open validity interval for one venue instrument."""

    canonical_asset_id: str
    instrument: Instrument
    valid_from: datetime
    evidence_url: str
    identity_method: InstrumentIdentityMethod
    verified_at: datetime
    valid_until: datetime | None = None
    contract_address: str | None = None

    def __post_init__(self) -> None:
        asset_id = _normalise_asset_id(self.canonical_asset_id)
        if not isinstance(self.instrument, Instrument):
            raise DomainValidationError("instrument must be an Instrument.")
        valid_from = _normalise_utc(self.valid_from, "valid_from")
        valid_until = (
            _normalise_utc(self.valid_until, "valid_until")
            if self.valid_until is not None
            else None
        )
        if valid_until is not None and valid_until <= valid_from:
            raise DomainValidationError("valid_until must be later than valid_from.")
        if self.identity_method not in _INSTRUMENT_IDENTITY_METHODS:
            raise DomainValidationError("Unsupported instrument identity method.")

        contract_address = self.contract_address
        if contract_address is not None:
            contract_address = _non_empty_text(contract_address, "contract_address")
        if (
            self.identity_method in {"contract_address", "official_contract_migration"}
            and contract_address is None
        ):
            raise DomainValidationError(
                "Contract-based identity mappings require contract_address."
            )

        object.__setattr__(self, "canonical_asset_id", asset_id)
        object.__setattr__(self, "valid_from", valid_from)
        object.__setattr__(self, "valid_until", valid_until)
        object.__setattr__(
            self,
            "evidence_url",
            _https_url(self.evidence_url, "evidence_url"),
        )
        object.__setattr__(
            self,
            "verified_at",
            _normalise_utc(self.verified_at, "verified_at"),
        )
        object.__setattr__(self, "contract_address", contract_address)

    def is_valid_at(self, timestamp: datetime) -> bool:
        """Return whether timestamp is in [valid_from, valid_until)."""
        point = _normalise_utc(timestamp, "timestamp")
        return self.valid_from <= point and (
            self.valid_until is None or point < self.valid_until
        )


class AssetIdentityRegistry:
    """Immutable registry resolving exact venue instruments at a market time.

    Every alias is half-open: valid_from <= timestamp < valid_until. A missing
    mapping is intentionally returned as None; callers must not fall back to
    matching symbols or base_asset strings.
    """

    def __init__(
        self,
        assets: Sequence[CanonicalAsset],
        aliases: Sequence[AssetInstrumentAlias],
    ) -> None:
        asset_map: dict[str, CanonicalAsset] = {}
        for asset in assets:
            if asset.asset_id in asset_map:
                raise DomainValidationError(
                    f"Duplicate canonical asset identity: {asset.asset_id}."
                )
            asset_map[asset.asset_id] = asset

        aliases_by_instrument: dict[
            _InstrumentKey,
            list[AssetInstrumentAlias],
        ] = defaultdict(list)
        aliases_by_asset: dict[str, list[AssetInstrumentAlias]] = defaultdict(list)

        for alias in aliases:
            if alias.canonical_asset_id not in asset_map:
                raise DomainValidationError(
                    "Instrument alias references an unknown canonical asset: "
                    f"{alias.canonical_asset_id}."
                )
            aliases_by_instrument[_instrument_key(alias.instrument)].append(alias)
            aliases_by_asset[alias.canonical_asset_id].append(alias)

        frozen_by_instrument: dict[
            _InstrumentKey,
            tuple[AssetInstrumentAlias, ...],
        ] = {}
        for key, items in aliases_by_instrument.items():
            ordered = tuple(sorted(items, key=lambda item: item.valid_from))
            for previous, current in zip(ordered, ordered[1:], strict=False):
                if (
                    previous.valid_until is None
                    or current.valid_from < previous.valid_until
                ):
                    raise DomainValidationError(
                        "Overlapping identity intervals exist for the same "
                        "exchange instrument."
                    )
            frozen_by_instrument[key] = ordered

        frozen_by_asset = {
            asset_id: tuple(sorted(
                items,
                key=lambda item: (
                    item.valid_from,
                    _instrument_key(item.instrument),
                ),
            ))
            for asset_id, items in aliases_by_asset.items()
        }

        self._assets: Mapping[str, CanonicalAsset] = MappingProxyType(asset_map)
        self._aliases_by_instrument: Mapping[
            _InstrumentKey,
            tuple[AssetInstrumentAlias, ...],
        ] = MappingProxyType(frozen_by_instrument)
        self._aliases_by_asset: Mapping[
            str,
            tuple[AssetInstrumentAlias, ...],
        ] = MappingProxyType(frozen_by_asset)

    @property
    def assets(self) -> tuple[CanonicalAsset, ...]:
        """Return canonical assets in stable identifier order."""
        return tuple(self._assets[key] for key in sorted(self._assets))

    def alias_for(
        self,
        instrument: Instrument,
        at_time: datetime,
    ) -> AssetInstrumentAlias | None:
        """Resolve the active evidence-backed alias for an exact instrument."""
        point = _normalise_utc(at_time, "at_time")
        for alias in self._aliases_by_instrument.get(_instrument_key(instrument), ()):
            if alias.is_valid_at(point):
                return alias
        return None

    def resolve(
        self,
        instrument: Instrument,
        at_time: datetime,
    ) -> CanonicalAsset | None:
        """Resolve an exact instrument to its canonical asset at market time."""
        alias = self.alias_for(instrument, at_time)
        if alias is None:
            return None
        return self._assets[alias.canonical_asset_id]

    def aliases_for(
        self,
        canonical_asset_id: str,
    ) -> tuple[AssetInstrumentAlias, ...]:
        """Return every explicitly verified effective interval for an asset."""
        asset_id = _normalise_asset_id(canonical_asset_id)
        if asset_id not in self._assets:
            raise DomainValidationError(
                f"Unknown canonical asset identity: {asset_id}."
            )
        return self._aliases_by_asset.get(asset_id, ())

    def instruments_for(
        self,
        canonical_asset_id: str,
        at_time: datetime,
    ) -> tuple[Instrument, ...]:
        """Return all explicitly mapped venue instruments valid at market time."""
        asset_id = _normalise_asset_id(canonical_asset_id)
        if asset_id not in self._assets:
            raise DomainValidationError(
                f"Unknown canonical asset identity: {asset_id}."
            )
        point = _normalise_utc(at_time, "at_time")
        matching: dict[_InstrumentKey, Instrument] = {}
        for alias in self._aliases_by_asset.get(asset_id, ()):
            if alias.is_valid_at(point):
                matching[_instrument_key(alias.instrument)] = alias.instrument
        return tuple(matching[key] for key in sorted(matching))
