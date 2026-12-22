"""Durable local account projection used by authenticated exchange reconciliation.

This module stores only normalized account/order state. It never stores API
credentials and never initializes an expected account from a remote exchange
response. An operator/application must explicitly persist the locally expected
snapshot before the Binance adapter can reconcile successfully.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import cast

from ..foundation import Instrument, OrderResult, OrderStatus
from .base import (
    ExchangeAccountSnapshot,
    ExchangeBalance,
    ExchangePosition,
)


class LocalExchangeStateError(RuntimeError):
    """Base error for unavailable or invalid durable local exchange state."""


class LocalExchangeStateUnavailableError(LocalExchangeStateError):
    """Raised when the local account projection has not been initialized."""


class LocalExchangeStateCorruptError(LocalExchangeStateError):
    """Raised when persisted state cannot be decoded or validated."""


class LocalExchangeStateConflictError(LocalExchangeStateError):
    """Raised when a snapshot update is stale or its revision has changed."""


class SQLiteLocalExchangeState:
    """SQLite-backed, atomically replaceable account snapshot for Binance Spot.

    The snapshot is an expected local ledger projection, not a cache of the
    exchange's latest account response. Callers must update it from their own
    durable ledger after acknowledging local transactions. The first snapshot
    must be supplied explicitly; an absent snapshot fails closed.
    """

    _SCHEMA_VERSION = 1

    def __init__(self, database_path: str | Path) -> None:
        raw_path = str(database_path)
        connection_path = (
            raw_path if raw_path == ":memory:" else str(Path(raw_path).expanduser())
        )
        self.database_path = connection_path
        if connection_path != ":memory:":
            Path(connection_path).parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(
            connection_path,
            check_same_thread=False,
            timeout=10.0,
        )
        self._connection.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._closed = False
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA busy_timeout = 10000")
        if connection_path != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS local_exchange_snapshot (
                singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
                schema_version INTEGER NOT NULL,
                revision INTEGER NOT NULL CHECK (revision >= 1),
                observed_at TEXT NOT NULL,
                snapshot_json TEXT NOT NULL
            )
            """
        )
        self._connection.commit()

    async def snapshot(self) -> ExchangeAccountSnapshot:
        """Return the last atomically persisted local account snapshot.

        Missing, malformed and unsupported-version state never degrades to an
        empty account: each condition raises so the exchange adapter's startup
        reconciliation gate remains closed.
        """
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                """
                SELECT schema_version, snapshot_json
                FROM local_exchange_snapshot WHERE singleton_id = 1
                """
            ).fetchone()
        if row is None:
            raise LocalExchangeStateUnavailableError(
                "Local exchange state has not been initialized from the local ledger."
            )
        if row["schema_version"] != self._SCHEMA_VERSION:
            raise LocalExchangeStateCorruptError(
                "Local exchange state uses an unsupported schema version."
            )
        try:
            payload = _expect_mapping(json.loads(str(row["snapshot_json"])), "snapshot")
            if (
                isinstance(payload.get("version"), bool)
                or payload.get("version") != self._SCHEMA_VERSION
            ):
                raise LocalExchangeStateCorruptError(
                    "Local exchange snapshot payload version is unsupported."
                )
            data = _expect_mapping(payload.get("account"), "account")
            restored = _snapshot_from_payload(data)
            _validate_unique_snapshot_rows(restored)
            return restored
        except LocalExchangeStateError:
            raise
        except (ValueError, TypeError, KeyError, InvalidOperation, OverflowError) as exc:
            raise LocalExchangeStateCorruptError(
                "Persisted local exchange state is malformed."
            ) from exc

    def replace_snapshot(
        self,
        value: ExchangeAccountSnapshot,
        *,
        expected_revision: int | None = None,
    ) -> int:
        """Atomically replace expected state using optimistic concurrency control.

        The first snapshot is inserted only when ``expected_revision`` is None.
        Every replacement of initialized state must provide the revision read
        with the source ledger snapshot. This compare-and-swap prevents delayed
        writers from replacing a newer projection. Snapshot timestamps are also
        required to be monotonic. The method has no exchange client and cannot
        bootstrap local state from remote balances.
        """
        if not isinstance(value, ExchangeAccountSnapshot):
            raise TypeError("value must be an ExchangeAccountSnapshot.")
        if expected_revision is not None and (
            not isinstance(expected_revision, int)
            or isinstance(expected_revision, bool)
            or expected_revision < 1
        ):
            raise ValueError("expected_revision must be a positive integer or None.")
        _validate_unique_snapshot_rows(value)
        encoded = json.dumps(
            {
                "version": self._SCHEMA_VERSION,
                "account": _snapshot_to_payload(value),
            },
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        with self._lock:
            self._ensure_open()
            try:
                self._connection.execute("BEGIN IMMEDIATE")
                row = self._connection.execute(
                    """
                    SELECT schema_version, revision, observed_at
                    FROM local_exchange_snapshot WHERE singleton_id = 1
                    """
                ).fetchone()
                if row is None:
                    if expected_revision is not None:
                        raise LocalExchangeStateConflictError(
                            "Local exchange state is uninitialized; expected_revision must be None."
                        )
                    revision = 1
                else:
                    stored_schema = int(row["schema_version"])
                    if stored_schema != self._SCHEMA_VERSION:
                        raise LocalExchangeStateCorruptError(
                            "Local exchange state uses an unsupported schema version."
                        )
                    current_revision = int(row["revision"])
                    if expected_revision is None or expected_revision != current_revision:
                        raise LocalExchangeStateConflictError(
                            "Local exchange state revision changed; "
                            "refresh the ledger before retrying."
                        )
                    stored_observed_at = _datetime(row["observed_at"], "observed_at")
                    if value.observed_at < stored_observed_at:
                        raise LocalExchangeStateConflictError(
                            "Stale local exchange snapshot cannot replace a newer snapshot."
                        )
                    revision = current_revision + 1
                self._connection.execute(
                    """
                    INSERT INTO local_exchange_snapshot (
                        singleton_id, schema_version, revision, observed_at, snapshot_json
                    ) VALUES (1, ?, ?, ?, ?)
                    ON CONFLICT(singleton_id) DO UPDATE SET
                        schema_version = excluded.schema_version,
                        revision = excluded.revision,
                        observed_at = excluded.observed_at,
                        snapshot_json = excluded.snapshot_json
                    """,
                    (
                        self._SCHEMA_VERSION,
                        revision,
                        value.observed_at.isoformat(),
                        encoded,
                    ),
                )
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise
        return revision

    def revision(self) -> int | None:
        """Return the current persisted revision, or None before initialization."""
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                "SELECT revision FROM local_exchange_snapshot WHERE singleton_id = 1"
            ).fetchone()
        return None if row is None else int(row["revision"])

    def close(self) -> None:
        """Close the local-state database."""
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True

    def _ensure_open(self) -> None:
        if self._closed:
            raise LocalExchangeStateError("Local exchange state store is closed.")


def _validate_unique_snapshot_rows(value: ExchangeAccountSnapshot) -> None:
    balance_assets = [item.asset for item in value.balances]
    if len(balance_assets) != len(set(balance_assets)):
        raise ValueError("Local exchange snapshot contains duplicate balance assets.")
    position_instruments = [
        (
            item.instrument.exchange_id,
            item.instrument.market_type,
            item.instrument.product_type,
            item.instrument.symbol,
        )
        for item in value.positions
    ]
    if len(position_instruments) != len(set(position_instruments)):
        raise ValueError("Local exchange snapshot contains duplicate positions.")
    order_ids = [item.client_order_id for item in value.open_orders]
    if len(order_ids) != len(set(order_ids)):
        raise ValueError("Local exchange snapshot contains duplicate open-order IDs.")


def _snapshot_to_payload(value: ExchangeAccountSnapshot) -> dict[str, object]:
    return {
        "observed_at": value.observed_at.isoformat(),
        "balances": [
            {"asset": item.asset, "free": str(item.free), "locked": str(item.locked)}
            for item in value.balances
        ],
        "positions": [
            {
                "instrument": _instrument_to_payload(item.instrument),
                "quantity": str(item.quantity),
                "observed_at": item.observed_at.isoformat(),
                "average_entry_price": (
                    None if item.average_entry_price is None else str(item.average_entry_price)
                ),
                "mark_price": None if item.mark_price is None else str(item.mark_price),
            }
            for item in value.positions
        ],
        "open_orders": [
            {
                "client_order_id": item.client_order_id,
                "status": item.status.value,
                "updated_at": item.updated_at.isoformat(),
                "exchange_order_id": item.exchange_order_id,
                "filled_quantity": str(item.filled_quantity),
                "average_fill_price": (
                    None if item.average_fill_price is None else str(item.average_fill_price)
                ),
                "fee_amount": None if item.fee_amount is None else str(item.fee_amount),
                "fee_currency": item.fee_currency,
            }
            for item in value.open_orders
        ],
    }


def _instrument_to_payload(value: Instrument) -> dict[str, object]:
    return {
        "exchange_id": value.exchange_id,
        "symbol": value.symbol,
        "base_asset": value.base_asset,
        "quote_asset": value.quote_asset,
        "market_type": value.market_type,
        "product_type": value.product_type,
        "supports_long": value.supports_long,
        "supports_short": value.supports_short,
        "is_active": value.is_active,
        "min_quantity": None if value.min_quantity is None else str(value.min_quantity),
        "min_notional": None if value.min_notional is None else str(value.min_notional),
        "price_increment": None if value.price_increment is None else str(value.price_increment),
        "quantity_increment": (
            None if value.quantity_increment is None else str(value.quantity_increment)
        ),
    }


def _snapshot_from_payload(value: dict[str, object]) -> ExchangeAccountSnapshot:
    raw_balances = _expect_list(value.get("balances"), "balances")
    raw_positions = _expect_list(value.get("positions"), "positions")
    raw_orders = _expect_list(value.get("open_orders"), "open_orders")
    balances = tuple(
        ExchangeBalance(
            asset=_expect_string(_expect_mapping(raw, "balance").get("asset"), "balance.asset"),
            free=_decimal(_expect_mapping(raw, "balance").get("free"), "balance.free"),
            locked=_decimal(_expect_mapping(raw, "balance").get("locked"), "balance.locked"),
        )
        for raw in raw_balances
    )
    positions = tuple(_position_from_payload(raw) for raw in raw_positions)
    orders = tuple(_order_from_payload(raw) for raw in raw_orders)
    return ExchangeAccountSnapshot(
        balances=balances,
        positions=positions,
        open_orders=orders,
        observed_at=_datetime(value.get("observed_at"), "observed_at"),
    )


def _position_from_payload(raw: object) -> ExchangePosition:
    value = _expect_mapping(raw, "position")
    average = value.get("average_entry_price")
    mark = value.get("mark_price")
    return ExchangePosition(
        instrument=_instrument_from_payload(value.get("instrument")),
        quantity=_decimal(value.get("quantity"), "position.quantity"),
        observed_at=_datetime(value.get("observed_at"), "position.observed_at"),
        average_entry_price=(
            None if average is None else _decimal(average, "position.average_entry_price")
        ),
        mark_price=None if mark is None else _decimal(mark, "position.mark_price"),
    )


def _order_from_payload(raw: object) -> OrderResult:
    value = _expect_mapping(raw, "open order")
    average = value.get("average_fill_price")
    fee = value.get("fee_amount")
    exchange_order_id = value.get("exchange_order_id")
    fee_currency = value.get("fee_currency")
    return OrderResult(
        client_order_id=_expect_string(value.get("client_order_id"), "order.client_order_id"),
        status=OrderStatus(_expect_string(value.get("status"), "order.status")),
        updated_at=_datetime(value.get("updated_at"), "order.updated_at"),
        exchange_order_id=(
            None if exchange_order_id is None
            else _expect_string(exchange_order_id, "order.exchange_order_id")
        ),
        filled_quantity=_decimal(value.get("filled_quantity"), "order.filled_quantity"),
        average_fill_price=(
            None if average is None else _decimal(average, "order.average_fill_price")
        ),
        fee_amount=None if fee is None else _decimal(fee, "order.fee_amount"),
        fee_currency=(
            None if fee_currency is None else _expect_string(fee_currency, "order.fee_currency")
        ),
    )


def _instrument_from_payload(raw: object) -> Instrument:
    value = _expect_mapping(raw, "instrument")
    return Instrument(
        exchange_id=_expect_string(value.get("exchange_id"), "instrument.exchange_id"),
        symbol=_expect_string(value.get("symbol"), "instrument.symbol"),
        base_asset=_expect_string(value.get("base_asset"), "instrument.base_asset"),
        quote_asset=_expect_string(value.get("quote_asset"), "instrument.quote_asset"),
        market_type=_expect_string(value.get("market_type"), "instrument.market_type"),
        product_type=_expect_string(value.get("product_type"), "instrument.product_type"),
        supports_long=_expect_bool(value.get("supports_long"), "instrument.supports_long"),
        supports_short=_expect_bool(value.get("supports_short"), "instrument.supports_short"),
        is_active=_expect_bool(value.get("is_active"), "instrument.is_active"),
        min_quantity=_optional_decimal(value.get("min_quantity"), "instrument.min_quantity"),
        min_notional=_optional_decimal(value.get("min_notional"), "instrument.min_notional"),
        price_increment=_optional_decimal(
            value.get("price_increment"), "instrument.price_increment"
        ),
        quantity_increment=_optional_decimal(
            value.get("quantity_increment"), "instrument.quantity_increment"
        ),
    )


def _optional_decimal(value: object, label: str) -> Decimal | None:
    return None if value is None else _decimal(value, label)


def _decimal(value: object, label: str) -> Decimal:
    if not isinstance(value, str):
        raise LocalExchangeStateCorruptError(f"Persisted {label} is not a decimal string.")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise LocalExchangeStateCorruptError(f"Persisted {label} is not a decimal.") from exc
    if not result.is_finite():
        raise LocalExchangeStateCorruptError(f"Persisted {label} is not finite.")
    return result


def _datetime(value: object, label: str) -> datetime:
    if not isinstance(value, str):
        raise LocalExchangeStateCorruptError(f"Persisted {label} is not a timestamp string.")
    result = datetime.fromisoformat(value)
    if result.tzinfo is None or result.utcoffset() is None:
        raise LocalExchangeStateCorruptError(f"Persisted {label} is not timezone-aware.")
    return result


def _expect_mapping(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise LocalExchangeStateCorruptError(f"Persisted {label} is not an object.")
    return cast(dict[str, object], value)


def _expect_list(value: object, label: str) -> list[object]:
    if not isinstance(value, list):
        raise LocalExchangeStateCorruptError(f"Persisted {label} is not a list.")
    return value


def _expect_string(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise LocalExchangeStateCorruptError(f"Persisted {label} is not a non-empty string.")
    return value


def _expect_bool(value: object, label: str) -> bool:
    if not isinstance(value, bool):
        raise LocalExchangeStateCorruptError(f"Persisted {label} is not a boolean.")
    return value


__all__ = [
    "LocalExchangeStateConflictError",
    "LocalExchangeStateCorruptError",
    "LocalExchangeStateError",
    "LocalExchangeStateUnavailableError",
    "SQLiteLocalExchangeState",
]
