"""Regression tests for durable, fail-closed exchange account state."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from crypto_trader.exchanges.base import (
    ExchangeAccountSnapshot,
    ExchangeBalance,
    ExchangePosition,
    LocalExchangeStateProvider,
)
from crypto_trader.exchanges.binance.spot import LocalExchangeState
from crypto_trader.exchanges.state import (
    LocalExchangeStateConflictError,
    LocalExchangeStateCorruptError,
    LocalExchangeStateError,
    LocalExchangeStateUnavailableError,
    SQLiteLocalExchangeState,
)
from crypto_trader.foundation import Instrument, OrderResult, OrderStatus

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)


def instrument(*, legacy_supports_short: bool = False) -> Instrument:
    return Instrument(
        exchange_id="binance",
        symbol="BTC/USDT",
        base_asset="BTC",
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=legacy_supports_short,
        is_active=True,
        min_quantity=Decimal("0.001"),
        min_notional=Decimal("10"),
        price_increment=Decimal("0.01"),
        quantity_increment=Decimal("0.001"),
    )


def snapshot(
    *,
    observed_at: datetime = NOW,
    quantity: str = "0.5",
    legacy_supports_short: bool = False,
) -> ExchangeAccountSnapshot:
    pair = instrument(legacy_supports_short=legacy_supports_short)
    return ExchangeAccountSnapshot(
        balances=(
            ExchangeBalance("BTC", Decimal(quantity), Decimal("0")),
            ExchangeBalance("USDT", Decimal("1000"), Decimal("25")),
        ),
        positions=(
            ExchangePosition(
                instrument=pair,
                quantity=Decimal(quantity),
                observed_at=observed_at,
                average_entry_price=Decimal("80.25"),
                mark_price=Decimal("101.50"),
            ),
        ),
        open_orders=(
            OrderResult(
                client_order_id="local-limit-001",
                status=OrderStatus.PARTIALLY_FILLED,
                updated_at=observed_at,
                exchange_order_id="exchange-17",
                filled_quantity=Decimal("0.25"),
                average_fill_price=Decimal("100"),
                fee_amount=Decimal("0.025"),
                fee_currency="USDT",
            ),
        ),
        observed_at=observed_at,
    )


@pytest.mark.asyncio
async def test_uninitialized_state_fails_closed_instead_of_appearing_empty(tmp_path) -> None:
    store = SQLiteLocalExchangeState(tmp_path / "local-state.sqlite3")

    with pytest.raises(LocalExchangeStateUnavailableError, match="not been initialized"):
        await store.snapshot()

    assert store.revision() is None
    store.close()


@pytest.mark.asyncio
async def test_snapshot_round_trip_survives_close_and_reopen(tmp_path) -> None:
    database = tmp_path / "local-state.sqlite3"
    expected = snapshot()
    store = SQLiteLocalExchangeState(database)

    assert store.replace_snapshot(expected) == 1
    assert store.revision() == 1
    store.close()

    reopened = SQLiteLocalExchangeState(database)
    actual = await reopened.snapshot()

    assert actual == expected
    assert actual.positions[0].instrument == instrument()
    assert actual.positions[0].average_entry_price == Decimal("80.25")
    assert actual.open_orders[0].status is OrderStatus.PARTIALLY_FILLED
    assert actual.open_orders[0].fee_currency == "USDT"
    assert reopened.revision() == 1
    reopened.close()


@pytest.mark.asyncio
async def test_legacy_supports_short_field_survives_state_snapshot_round_trip(tmp_path) -> None:
    database = tmp_path / "legacy-local-state.sqlite3"
    legacy = snapshot(legacy_supports_short=True)
    store = SQLiteLocalExchangeState(database)
    assert store.replace_snapshot(legacy) == 1
    store.close()

    reopened = SQLiteLocalExchangeState(database)
    actual = await reopened.snapshot()

    assert actual.positions[0].instrument.supports_short is True
    assert actual == legacy
    reopened.close()


@pytest.mark.asyncio
async def test_replacement_is_atomic_and_advances_revision(tmp_path) -> None:
    database = tmp_path / "local-state.sqlite3"
    store = SQLiteLocalExchangeState(database)
    initial = snapshot()

    assert store.replace_snapshot(initial) == 1
    changed = snapshot(
        observed_at=NOW + timedelta(minutes=1),
        quantity="0.4",
    )
    assert store.replace_snapshot(changed, expected_revision=1) == 2
    assert await store.snapshot() == changed
    assert store.revision() == 2
    store.close()


def test_duplicate_rows_are_rejected_before_replacing_state(tmp_path) -> None:
    store = SQLiteLocalExchangeState(tmp_path / "local-state.sqlite3")
    valid = snapshot()
    store.replace_snapshot(valid)
    duplicate = ExchangeAccountSnapshot(
        balances=valid.balances + (valid.balances[0],),
        positions=valid.positions,
        open_orders=valid.open_orders,
        observed_at=valid.observed_at,
    )

    with pytest.raises(ValueError, match="duplicate balance assets"):
        store.replace_snapshot(duplicate)

    assert store.revision() == 1
    store.close()


@pytest.mark.asyncio
async def test_corrupt_persisted_payload_fails_closed(tmp_path) -> None:
    database = tmp_path / "local-state.sqlite3"
    store = SQLiteLocalExchangeState(database)
    store.replace_snapshot(snapshot())
    with sqlite3.connect(database) as connection:
        connection.execute(
            "UPDATE local_exchange_snapshot SET snapshot_json = ? WHERE singleton_id = 1",
            ("{broken-json",),
        )
    with pytest.raises(LocalExchangeStateCorruptError, match="malformed"):
        await store.snapshot()
    store.close()


@pytest.mark.asyncio
async def test_closed_state_store_rejects_snapshot_access(tmp_path) -> None:
    store = SQLiteLocalExchangeState(tmp_path / "local-state.sqlite3")
    store.close()

    with pytest.raises(LocalExchangeStateError, match="closed"):
        await store.snapshot()



def test_sqlite_provider_satisfies_shared_and_compatibility_protocols(tmp_path) -> None:
    store = SQLiteLocalExchangeState(tmp_path / "local-state.sqlite3")
    local_state: LocalExchangeStateProvider = store
    legacy_local_state: LocalExchangeState = store

    assert local_state is store
    assert legacy_local_state is store
    store.close()


@pytest.mark.asyncio
async def test_unsupported_schema_version_fails_closed(tmp_path) -> None:
    database = tmp_path / "local-state.sqlite3"
    store = SQLiteLocalExchangeState(database)
    store.replace_snapshot(snapshot())
    with sqlite3.connect(database) as connection:
        connection.execute(
            "UPDATE local_exchange_snapshot SET schema_version = 99 WHERE singleton_id = 1"
        )

    with pytest.raises(LocalExchangeStateCorruptError, match="unsupported schema version"):
        await store.snapshot()

    store.close()


@pytest.mark.asyncio
async def test_unsupported_schema_cannot_be_overwritten_by_replacement(tmp_path) -> None:
    database = tmp_path / "local-state.sqlite3"
    store = SQLiteLocalExchangeState(database)
    initial = snapshot()
    assert store.replace_snapshot(initial) == 1
    with sqlite3.connect(database) as connection:
        connection.execute(
            "UPDATE local_exchange_snapshot SET schema_version = 99 WHERE singleton_id = 1"
        )
        before = connection.execute(
            "SELECT schema_version, revision, observed_at, snapshot_json "
            "FROM local_exchange_snapshot WHERE singleton_id = 1"
        ).fetchone()

    with pytest.raises(LocalExchangeStateCorruptError, match="unsupported schema version"):
        store.replace_snapshot(
            snapshot(observed_at=NOW + timedelta(minutes=1), quantity="0.4"),
            expected_revision=1,
        )

    with sqlite3.connect(database) as connection:
        after = connection.execute(
            "SELECT schema_version, revision, observed_at, snapshot_json "
            "FROM local_exchange_snapshot WHERE singleton_id = 1"
        ).fetchone()
    assert after == before
    store.close()


@pytest.mark.asyncio
async def test_stale_snapshot_cannot_regress_newer_account_state(tmp_path) -> None:
    database = tmp_path / "local-state.sqlite3"
    store = SQLiteLocalExchangeState(database)
    assert store.replace_snapshot(snapshot()) == 1
    newer = snapshot(observed_at=NOW + timedelta(minutes=2), quantity="0.4")
    assert store.replace_snapshot(newer, expected_revision=1) == 2
    stale = snapshot(observed_at=NOW + timedelta(minutes=1), quantity="0.3")

    with pytest.raises(LocalExchangeStateConflictError, match="Stale local exchange snapshot"):
        store.replace_snapshot(stale, expected_revision=2)

    assert await store.snapshot() == newer
    assert store.revision() == 2
    store.close()


@pytest.mark.asyncio
async def test_stale_revision_cannot_overwrite_after_another_writer_commits(tmp_path) -> None:
    database = tmp_path / "local-state.sqlite3"
    first_writer = SQLiteLocalExchangeState(database)
    delayed_writer = SQLiteLocalExchangeState(database)
    assert first_writer.replace_snapshot(snapshot()) == 1
    newer = snapshot(observed_at=NOW + timedelta(minutes=1), quantity="0.4")
    assert first_writer.replace_snapshot(newer, expected_revision=1) == 2

    with pytest.raises(LocalExchangeStateConflictError, match="revision changed"):
        delayed_writer.replace_snapshot(
            snapshot(observed_at=NOW + timedelta(minutes=1), quantity="0.3"),
            expected_revision=1,
        )

    assert await first_writer.snapshot() == newer
    assert first_writer.revision() == 2
    delayed_writer.close()
    first_writer.close()



def test_database_path_expands_home_directory(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    store = SQLiteLocalExchangeState("~/private/state.sqlite3")

    assert store.database_path == str(tmp_path / "private" / "state.sqlite3")
    store.close()
    assert (tmp_path / "private" / "state.sqlite3").is_file()
