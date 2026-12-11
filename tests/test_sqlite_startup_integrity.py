"""Fail-closed startup checks for each independent SQLite store."""

import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest

from crypto_trader.foundation import (
    SQLiteIntegrityError,
    verify_sqlite_connection,
    verify_sqlite_startup_connection,
)
from crypto_trader.learning_application import (
    ApplicationRunStore,
    LearningApplicationError,
    SQLiteModelRegistry,
)
from crypto_trader.market_intelligence import MarketDataStoreError, SQLiteMarketDataStore
from crypto_trader.trading_execution import SQLitePaperTradingStore



def test_startup_verification_does_not_run_full_database_scans(
    tmp_path: Path,
) -> None:
    database = tmp_path / "startup.sqlite3"
    connection = sqlite3.connect(database)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            "CREATE TABLE parent (id INTEGER PRIMARY KEY)"
        )
        connection.execute(
            "CREATE TABLE child (parent_id INTEGER REFERENCES parent(id))"
        )
        connection.commit()

        def deny_database_wide_checks(
            action: int,
            argument_one: str | None,
            argument_two: str | None,
            database_name: str | None,
            trigger_name: str | None,
        ) -> int:
            del argument_two, database_name, trigger_name
            if action == sqlite3.SQLITE_PRAGMA and argument_one in {
                "quick_check",
                "foreign_key_check",
            }:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        connection.set_authorizer(deny_database_wide_checks)
        verify_sqlite_startup_connection(connection, "startup test")
        connection.set_authorizer(None)
        # The separate maintenance verifier remains exhaustive and usable.
        verify_sqlite_connection(connection, "maintenance test")
    finally:
        connection.close()


@pytest.mark.parametrize(
    "store_kind",
    ("market_data", "paper_ledger", "application_audit", "model_registry"),
)
def test_corrupt_database_prevents_store_startup(
    tmp_path: Path,
    store_kind: str,
) -> None:
    corrupt_database = tmp_path / f"{store_kind}.sqlite3"
    corrupt_database.write_bytes(b"not a valid SQLite database")

    if store_kind == "market_data":
        with pytest.raises(MarketDataStoreError, match="Could not initialise"):
            SQLiteMarketDataStore(corrupt_database)
    elif store_kind == "paper_ledger":
        with pytest.raises(SQLiteIntegrityError, match="integrity verification"):
            SQLitePaperTradingStore(
                corrupt_database,
                quote_asset="USDT",
                starting_cash=Decimal("1000"),
            )
    elif store_kind == "application_audit":
        with pytest.raises(LearningApplicationError, match="Could not initialise"):
            ApplicationRunStore(str(corrupt_database))
    else:
        with pytest.raises(SQLiteIntegrityError, match="integrity verification"):
            SQLiteModelRegistry(str(corrupt_database))


def test_corrupt_backup_source_is_not_replaced_by_a_fresh_empty_store(
    tmp_path: Path,
) -> None:
    corrupt_database = tmp_path / "paper_trading.sqlite3"
    corrupt_database.write_bytes(b"not a valid SQLite database")

    with pytest.raises(SQLiteIntegrityError, match="integrity verification"):
        SQLitePaperTradingStore(
            corrupt_database,
            quote_asset="USDT",
            starting_cash=Decimal("1000"),
        )

    assert corrupt_database.read_bytes() == b"not a valid SQLite database"
