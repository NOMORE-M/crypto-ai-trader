"""Tests for effective-dated cross-venue asset identity mappings."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from crypto_trader.asset_identity import (
    AssetIdentityRegistry,
    AssetInstrumentAlias,
    CanonicalAsset,
)
from crypto_trader.foundation import DomainValidationError, Instrument


def timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value).replace(tzinfo=UTC)


def make_asset(asset_id: str = "asset:toncoin") -> CanonicalAsset:
    return CanonicalAsset(
        asset_id=asset_id,
        display_name="Toncoin",
        identity_reference="native:toncoin",
        identity_method="native_asset",
        verified_at=timestamp("2026-12-14T00:00:00"),
        evidence_url="https://example.org/assets/toncoin",
    )


def make_instrument(
    symbol: str,
    base_asset: str,
    *,
    exchange_id: str = "bybit",
    product_type: str = "spot",
) -> Instrument:
    return Instrument(
        exchange_id=exchange_id,
        symbol=symbol,
        base_asset=base_asset,
        quote_asset="USDT",
        market_type="crypto",
        product_type=product_type,
    )


def make_alias(
    instrument: Instrument,
    *,
    valid_from: str = "2026-01-01T00:00:00",
    valid_until: str | None = None,
    canonical_asset_id: str = "asset:toncoin",
    identity_method: str = "official_rebrand",
    contract_address: str | None = None,
) -> AssetInstrumentAlias:
    return AssetInstrumentAlias(
        canonical_asset_id=canonical_asset_id,
        instrument=instrument,
        valid_from=timestamp(valid_from),
        valid_until=timestamp(valid_until) if valid_until else None,
        evidence_url="https://example.org/exchange/identity-announcement",
        identity_method=identity_method,  # type: ignore[arg-type]
        verified_at=timestamp("2026-12-14T00:00:00"),
        contract_address=contract_address,
    )


def test_rebrand_aliases_preserve_the_non_trading_gap() -> None:
    old_instrument = make_instrument("TON/USDT", "TON")
    new_instrument = make_instrument("GRAM/USDT", "GRAM")
    registry = AssetIdentityRegistry(
        assets=(make_asset(),),
        aliases=(
            make_alias(
                old_instrument,
                valid_from="2025-01-01T00:00:00",
                valid_until="2026-06-16T08:00:00",
            ),
            make_alias(
                new_instrument,
                valid_from="2026-06-22T08:00:00",
            ),
        ),
    )

    assert registry.resolve(
        old_instrument,
        timestamp("2026-06-16T07:55:00"),
    ) == make_asset()
    assert registry.resolve(
        old_instrument,
        timestamp("2026-06-16T08:00:00"),
    ) is None
    assert registry.resolve(
        new_instrument,
        timestamp("2026-06-22T07:55:00"),
    ) is None
    assert registry.resolve(
        new_instrument,
        timestamp("2026-06-22T08:00:00"),
    ) == make_asset()

    assert registry.instruments_for(
        "asset:toncoin",
        timestamp("2026-06-20T00:00:00"),
    ) == ()


def test_exact_instrument_scope_keeps_spot_separate_from_linear() -> None:
    spot = make_instrument("OPG/USDT", "OPG", product_type="spot")
    linear = make_instrument("OPG/USDT", "OPG", product_type="linear")
    registry = AssetIdentityRegistry(
        assets=(make_asset("asset:opg"),),
        aliases=(
            make_alias(
                spot,
                canonical_asset_id="asset:opg",
                identity_method="official_listing",
            ),
        ),
    )

    assert registry.resolve(spot, timestamp("2026-12-01T00:00:00")) is not None
    assert registry.resolve(linear, timestamp("2026-12-01T00:00:00")) is None


def test_contract_migration_can_change_address_without_changing_asset() -> None:
    instrument = make_instrument("AERO/USDT", "AERO")
    first = make_alias(
        instrument,
        valid_from="2026-01-01T00:00:00",
        valid_until="2026-11-01T00:00:00",
        canonical_asset_id="asset:aerodrome",
        identity_method="official_contract_migration",
        contract_address="0xold",
    )
    second = make_alias(
        instrument,
        valid_from="2026-11-01T00:00:00",
        canonical_asset_id="asset:aerodrome",
        identity_method="official_contract_migration",
        contract_address="0xnew",
    )
    registry = AssetIdentityRegistry(
        assets=(make_asset("asset:aerodrome"),),
        aliases=(first, second),
    )

    old_alias = registry.alias_for(
        instrument,
        timestamp("2026-10-31T23:59:59"),
    )
    new_alias = registry.alias_for(
        instrument,
        timestamp("2026-11-01T00:00:00"),
    )
    assert old_alias is not None
    assert new_alias is not None
    assert old_alias.contract_address == "0xold"
    assert new_alias.contract_address == "0xnew"


def test_overlapping_alias_windows_for_one_instrument_are_rejected() -> None:
    instrument = make_instrument("TON/USDT", "TON")
    with pytest.raises(DomainValidationError, match="Overlapping identity intervals"):
        AssetIdentityRegistry(
            assets=(make_asset(),),
            aliases=(
                make_alias(instrument, valid_from="2026-01-01T00:00:00"),
                make_alias(instrument, valid_from="2026-06-01T00:00:00"),
            ),
        )


def test_alias_must_reference_a_known_asset_and_have_evidence() -> None:
    with pytest.raises(DomainValidationError, match="unknown canonical asset"):
        AssetIdentityRegistry(
            assets=(),
            aliases=(make_alias(make_instrument("TON/USDT", "TON")),),
        )

    with pytest.raises(DomainValidationError, match="HTTPS URL"):
        AssetInstrumentAlias(
            canonical_asset_id="asset:toncoin",
            instrument=make_instrument("TON/USDT", "TON"),
            valid_from=timestamp("2026-01-01T00:00:00"),
            evidence_url="http://example.org/evidence",
            identity_method="official_rebrand",
            verified_at=timestamp("2026-12-14T00:00:00"),
        )


def test_contract_based_alias_requires_a_contract_address() -> None:
    with pytest.raises(DomainValidationError, match="require contract_address"):
        make_alias(
            make_instrument("AERO/USDT", "AERO"),
            identity_method="official_contract_migration",
        )


def test_naive_effective_timestamps_are_rejected() -> None:
    with pytest.raises(DomainValidationError, match="timezone-aware"):
        AssetInstrumentAlias(
            canonical_asset_id="asset:toncoin",
            instrument=make_instrument("TON/USDT", "TON"),
            valid_from=datetime(2026, 1, 1),
            evidence_url="https://example.org/evidence",
            identity_method="official_rebrand",
            verified_at=timestamp("2026-12-14T00:00:00"),
        )



def test_instruments_for_returns_only_explicitly_mapped_venues() -> None:
    bybit = make_instrument("TON/USDT", "TON", exchange_id="bybit")
    kucoin = make_instrument("TON-USDT", "TON", exchange_id="kucoin")
    unmapped = make_instrument("TON/USDT", "TON", exchange_id="okx")
    registry = AssetIdentityRegistry(
        assets=(make_asset(),),
        aliases=(
            make_alias(bybit),
            make_alias(kucoin),
        ),
    )

    resolved = registry.instruments_for(
        "asset:toncoin",
        timestamp("2026-12-01T00:00:00"),
    )
    assert resolved == (bybit, kucoin)
    assert registry.resolve(unmapped, timestamp("2026-12-01T00:00:00")) is None


def test_canonical_asset_ids_must_be_namespaced_not_tickers() -> None:
    with pytest.raises(DomainValidationError, match="namespaced stable identifier"):
        make_asset("TON")



def test_registry_returns_all_verified_alias_intervals_for_asset() -> None:
    old = make_instrument("TON/USDT", "TON")
    new = make_instrument("GRAM/USDT", "GRAM")
    registry = AssetIdentityRegistry(
        assets=(make_asset(),),
        aliases=(
            make_alias(
                old,
                valid_from="2025-01-01T00:00:00",
                valid_until="2026-06-16T08:00:00",
            ),
            make_alias(
                new,
                valid_from="2026-06-22T08:00:00",
            ),
        ),
    )

    assert registry.aliases_for("asset:toncoin") == tuple(
        sorted(
            registry.aliases_for("asset:toncoin"),
            key=lambda item: item.valid_from,
        )
    )
    assert len(registry.aliases_for("asset:toncoin")) == 2
