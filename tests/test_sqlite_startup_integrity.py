"""Fail-closed startup checks for each independent SQLite store."""

import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest
from crypto_trader.foundation import SQLiteIntegrityError
from crypto_trader.learning_application import (
    ApplicationRunStore,
    LearningApplicationError,
    SQLiteModelRegistry,
)
from crypto_trader.market_intelligence import MarketDataStoreError, SQLiteMarketDataStore
from crypto_trader.trading_execution import SQLitePaperTradingStore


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
