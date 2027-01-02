#!/usr/bin/env python3
"""Read-only fixed-window coverage report for a SHA-256-pinned Stage A manifest.

Manifest v1 is an operator-frozen JSON file. The report never creates or edits
that file. Its externally recorded SHA-256 is required on every invocation.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import re
import sqlite3
import sys
from array import array
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from urllib.parse import quote

CADENCE_MS = 300_000
PILOT_WINDOW_MS = 7 * 24 * 60 * 60 * 1_000
MINIMUM_COVERAGE = Decimal("0.95")
SOURCE_ID = "binance-spot"
DATASET = "spot_quote_snapshot_5m"
TIMEFRAME = "5m"
SCHEMA_VERSION = 1
MAX_INSTRUMENTS = 1_000
MAX_MANIFEST_BYTES = 1_048_576
IDENTITY_FIELDS = (
    "exchange_id",
    "market_type",
    "product_type",
    "symbol",
    "base_asset",
    "quote_asset",
)
MANIFEST_FIELDS = {
    "manifest_version",
    "pilot_id",
    "frozen_at_utc",
    "capture_commit",
    "source_id",
    "dataset",
    "schema_version",
    "timeframe",
    "cadence_ms",
    "window_start_utc",
    "window_end_utc",
    "exchange_id",
    "market_type",
    "product_type",
    "quote_asset",
    "instrument_count",
    "instruments",
}
INSTRUMENT_FIELDS = set(IDENTITY_FIELDS)
COUNTER_NAMES = (
    "invalid_identity_rows",
    "identity_mismatch_rows",
    "invalid_bucket_key_rows",
    "unaligned_bucket_rows",
    "out_of_window_bucket_rows",
    "malformed_payload_rows",
    "invalid_quote_rows",
    "non_finite_quote_rows",
    "invalid_spread_rows",
    "invalid_quantity_rows",
    "payload_receive_time_mismatch_rows",
    "receive_time_bucket_mismatch_rows",
    "invalid_observed_time_rows",
)
ROW_REASON_COUNTERS = {
    "malformed_payload": "malformed_payload_rows",
    "non_finite_quote": "non_finite_quote_rows",
    "invalid_spread": "invalid_spread_rows",
    "invalid_quantity": "invalid_quantity_rows",
    "payload_receive_time_mismatch": "payload_receive_time_mismatch_rows",
    "receive_time_bucket_mismatch": "receive_time_bucket_mismatch_rows",
    "invalid_observed_time": "invalid_observed_time_rows",
}
QUOTE_INVALID_REASONS = {
    "malformed_payload",
    "non_finite_quote",
    "invalid_spread",
    "invalid_quantity",
}


class QuotePilotReportError(RuntimeError):
    """Raised when a manifest or read-only quote report cannot be trusted."""


@dataclass(frozen=True)
class InstrumentIdentity:
    exchange_id: str
    market_type: str
    product_type: str
    symbol: str
    base_asset: str
    quote_asset: str

    def key(self) -> tuple[str, ...]:
        return tuple(getattr(self, name) for name in IDENTITY_FIELDS)

    def as_dict(self) -> dict[str, str]:
        return {name: getattr(self, name) for name in IDENTITY_FIELDS}


@dataclass(frozen=True)
class PilotManifest:
    pilot_id: str
    frozen_at_utc: str
    capture_commit: str
    source_id: str
    dataset: str
    schema_version: int
    window_start_utc: str
    window_end_utc: str
    window_start_ms: int
    window_end_ms: int
    instruments: tuple[InstrumentIdentity, ...]


@dataclass
class InstrumentAccumulator:
    identity: InstrumentIdentity
    expected_buckets: int
    bucket_rows: array = field(init=False)
    bucket_valid: bytearray = field(init=False)
    stored_observations: int = 0
    counters: dict[str, int] = field(default_factory=dict)
    duplicate_rows: int = 0

    def __post_init__(self) -> None:
        self.bucket_rows = array("I", [0]) * self.expected_buckets
        self.bucket_valid = bytearray(self.expected_buckets)
        self.counters = {name: 0 for name in COUNTER_NAMES}


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise QuotePilotReportError("JSON object contains a duplicate key.")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    raise QuotePilotReportError(f"JSON contains a non-standard numeric constant: {value}.")


def _json_object(value: object, label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise QuotePilotReportError(f"{label} must be a JSON object.")
    return value


def _required_text(value: object, label: str, maximum: int = 256) -> str:
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or len(value) > maximum
    ):
        raise QuotePilotReportError(f"{label} must be a non-empty trimmed string.")
    return value


def _required_int(value: object, label: str) -> int:
    if type(value) is not int:
        raise QuotePilotReportError(f"{label} must be an integer.")
    return value


def _utc_milliseconds(value: object, label: str) -> int:
    text = _required_text(value, label, 64)
    try:
        parsed = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        if parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != text:
            raise ValueError("timestamp is not canonical UTC text")
    except ValueError as exc:
        raise QuotePilotReportError(
            f"{label} must use the exact UTC format YYYY-MM-DDTHH:MM:SSZ."
        ) from exc
    delta = parsed - datetime(1970, 1, 1, tzinfo=UTC)
    return (
        delta.days * 86_400_000
        + delta.seconds * 1_000
        + delta.microseconds // 1_000
    )


def _validate_manifest(value: object) -> PilotManifest:
    document = _json_object(value, "Manifest")
    if set(document) != MANIFEST_FIELDS:
        missing = sorted(MANIFEST_FIELDS - set(document))
        unexpected = sorted(set(document) - MANIFEST_FIELDS)
        raise QuotePilotReportError(
            f"Manifest fields are incomplete or unsupported "
            f"(missing={missing}, unexpected={unexpected})."
        )

    if _required_int(document["manifest_version"], "manifest_version") != 1:
        raise QuotePilotReportError("Only manifest_version 1 is supported.")
    pilot_id = _required_text(document["pilot_id"], "pilot_id", 128)
    frozen_at = _required_text(document["frozen_at_utc"], "frozen_at_utc", 64)
    frozen_at_ms = _utc_milliseconds(frozen_at, "frozen_at_utc")
    capture_commit = _required_text(document["capture_commit"], "capture_commit", 40)
    if re.fullmatch(r"[0-9a-fA-F]{40}", capture_commit) is None:
        raise QuotePilotReportError("capture_commit must be a full 40-character Git SHA.")

    fixed_scope = {
        "source_id": SOURCE_ID,
        "dataset": DATASET,
        "schema_version": SCHEMA_VERSION,
        "timeframe": TIMEFRAME,
        "cadence_ms": CADENCE_MS,
        "exchange_id": "binance",
        "market_type": "crypto",
        "product_type": "spot",
        "quote_asset": "USDT",
    }
    for key, expected in fixed_scope.items():
        if document[key] != expected or type(document[key]) is not type(expected):
            raise QuotePilotReportError(f"Manifest {key} must be {expected!r}.")

    start_text = _required_text(document["window_start_utc"], "window_start_utc", 64)
    end_text = _required_text(document["window_end_utc"], "window_end_utc", 64)
    start_ms = _utc_milliseconds(start_text, "window_start_utc")
    end_ms = _utc_milliseconds(end_text, "window_end_utc")
    if start_ms % CADENCE_MS != 0 or end_ms % CADENCE_MS != 0:
        raise QuotePilotReportError("Pilot window boundaries must align to 5-minute buckets.")
    if end_ms - start_ms != PILOT_WINDOW_MS:
        raise QuotePilotReportError("Stage A manifest window must be exactly seven days.")
    if frozen_at_ms > start_ms:
        raise QuotePilotReportError("Manifest must be frozen no later than the pilot window start.")

    raw_instruments = document["instruments"]
    if not isinstance(raw_instruments, list) or not raw_instruments:
        raise QuotePilotReportError("Manifest instruments must be a non-empty array.")
    if len(raw_instruments) > MAX_INSTRUMENTS:
        raise QuotePilotReportError("Manifest exceeds the Stage A 1,000-instrument cap.")
    instrument_count = _required_int(document["instrument_count"], "instrument_count")
    if instrument_count != len(raw_instruments):
        raise QuotePilotReportError("instrument_count does not match the instrument array.")

    instruments: list[InstrumentIdentity] = []
    seen: set[tuple[str, ...]] = set()
    for index, raw_instrument in enumerate(raw_instruments):
        item = _json_object(raw_instrument, f"instruments[{index}]")
        if set(item) != INSTRUMENT_FIELDS:
            raise QuotePilotReportError(
                f"instruments[{index}] must contain exactly the six identity fields."
            )
        values = {
            name: _required_text(item[name], f"instruments[{index}].{name}", 128)
            for name in IDENTITY_FIELDS
        }
        identity = InstrumentIdentity(**values)
        if (
            identity.exchange_id != "binance"
            or identity.market_type != "crypto"
            or identity.product_type != "spot"
            or identity.quote_asset != "USDT"
            or identity.symbol != f"{identity.base_asset}/{identity.quote_asset}"
        ):
            raise QuotePilotReportError(
                f"instruments[{index}] is outside the exact Binance crypto Spot USDT scope."
            )
        if identity.key() in seen:
            raise QuotePilotReportError("Manifest contains duplicate instrument identities.")
        seen.add(identity.key())
        instruments.append(identity)

    return PilotManifest(
        pilot_id=pilot_id,
        frozen_at_utc=frozen_at,
        capture_commit=capture_commit.lower(),
        source_id=SOURCE_ID,
        dataset=DATASET,
        schema_version=SCHEMA_VERSION,
        window_start_utc=start_text,
        window_end_utc=end_text,
        window_start_ms=start_ms,
        window_end_ms=end_ms,
        instruments=tuple(sorted(instruments, key=lambda item: item.key())),
    )


def load_verified_manifest(
    path: Path | None,
    expected_sha256: str | None,
) -> tuple[PilotManifest, str]:
    """Load once, verify the externally recorded digest, then validate strict v1 schema."""

    if path is None:
        raise QuotePilotReportError("A pilot manifest is required; no baseline is inferred.")
    if (
        not isinstance(expected_sha256, str)
        or re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256) is None
    ):
        raise QuotePilotReportError("An external 64-character --manifest-sha256 is required.")
    if path.is_symlink() or not path.is_file():
        raise QuotePilotReportError("Manifest must be an existing regular, non-symlink file.")
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise QuotePilotReportError("Could not read the pilot manifest.") from exc

    if len(raw) > MAX_MANIFEST_BYTES:
        raise QuotePilotReportError("Manifest exceeds the 1 MiB size limit.")
    digest = hashlib.sha256(raw).hexdigest()
    if not hmac.compare_digest(digest, expected_sha256.lower()):
        raise QuotePilotReportError("Manifest SHA-256 does not match the frozen digest.")
    try:
        decoded = raw.decode("utf-8")
        parsed = json.loads(
            decoded,
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise QuotePilotReportError("Manifest is not valid UTF-8 JSON.") from exc
    return _validate_manifest(parsed), digest


def _decimal_field(payload: dict[str, Any], name: str) -> Decimal | None:
    raw = payload.get(name)
    if raw is None or isinstance(raw, bool):
        return None
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return value


def _payload_reasons(
    payload: dict[str, Any],
    bucket_start_ms: int,
    observed_at_ms: object,
) -> set[str]:
    reasons: set[str] = set()
    if payload.get("timeframe") != TIMEFRAME:
        reasons.add("malformed_payload")
    if type(observed_at_ms) is not int:
        reasons.add("invalid_observed_time")
        reasons.add("receive_time_bucket_mismatch")
    elif not bucket_start_ms <= observed_at_ms < bucket_start_ms + CADENCE_MS:
        reasons.add("receive_time_bucket_mismatch")
    payload_time = payload.get("quote_observed_at_ms")
    if type(payload_time) is not int or payload_time != observed_at_ms:
        reasons.add("payload_receive_time_mismatch")

    names = ("best_bid", "best_ask", "bid_quantity", "ask_quantity")
    decimals = {name: _decimal_field(payload, name) for name in names}
    if any(value is None for value in decimals.values()):
        reasons.add("malformed_payload")
    elif any(value is not None and not value.is_finite() for value in decimals.values()):
        reasons.add("non_finite_quote")
    else:
        bid = decimals["best_bid"]
        ask = decimals["best_ask"]
        bid_quantity = decimals["bid_quantity"]
        ask_quantity = decimals["ask_quantity"]
        if bid is not None and ask is not None and (bid <= 0 or ask <= bid):
            reasons.add("invalid_spread")
        if (
            (bid_quantity is not None and bid_quantity < 0)
            or (ask_quantity is not None and ask_quantity < 0)
        ):
            reasons.add("invalid_quantity")
    return reasons


def _record_reasons(accumulator: InstrumentAccumulator, reasons: set[str]) -> None:
    for reason, counter_name in ROW_REASON_COUNTERS.items():
        if reason in reasons:
            accumulator.counters[counter_name] += 1
    if reasons & QUOTE_INVALID_REASONS:
        accumulator.counters["invalid_quote_rows"] += 1


def _instrument_from_json(value: object) -> dict[str, Any] | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = json.loads(value, object_pairs_hook=_unique_json_object)
    except (json.JSONDecodeError, QuotePilotReportError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _payload_from_json(value: object) -> dict[str, Any] | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = json.loads(value, object_pairs_hook=_unique_json_object)
    except (json.JSONDecodeError, QuotePilotReportError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _read_only_database(directory: Path) -> tuple[sqlite3.Connection, Path]:
    root = directory.expanduser().resolve()
    if not root.is_dir():
        raise QuotePilotReportError(f"Database directory does not exist: {root}.")
    database = root / "market_data.sqlite3"
    if not database.is_file():
        raise QuotePilotReportError("market_data.sqlite3 is missing.")
    uri = f"file:{quote(database.as_posix(), safe='/:')}?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=10.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only = ON")
        table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' "
            "AND name = 'market_observations'"
        ).fetchone()
        if table is None:
            connection.close()
            raise QuotePilotReportError("market_observations table is missing.")
        columns = {
            str(row["name"])
            for row in connection.execute("PRAGMA table_info(market_observations)")
        }
        required = {
            "source_id",
            "dataset",
            "schema_version",
            "exchange_id",
            "symbol",
            "instrument_json",
            "observed_at_ms",
            "payload_json",
        }
        if not required.issubset(columns):
            connection.close()
            raise QuotePilotReportError("market_observations schema is incomplete.")
        return connection, database
    except sqlite3.Error as exc:
        raise QuotePilotReportError("Could not open market data in SQLite read-only mode.") from exc


def _instrument_report(
    accumulator: InstrumentAccumulator,
    manifest: PilotManifest,
) -> dict[str, object]:
    valid_buckets = 0
    missing_buckets = 0
    invalid_buckets = 0
    duplicate_buckets = 0
    for row_count, valid in zip(
        accumulator.bucket_rows,
        accumulator.bucket_valid,
        strict=True,
    ):
        if row_count == 0:
            missing_buckets += 1
        elif row_count > 1:
            duplicate_buckets += 1
        elif valid == 1:
            valid_buckets += 1
        else:
            invalid_buckets += 1

    expected = accumulator.expected_buckets
    rate = Decimal(valid_buckets) / Decimal(expected)
    return {
        "instrument": accumulator.identity.as_dict(),
        "stored_observations": accumulator.stored_observations,
        "expected_buckets": expected,
        "valid_buckets": valid_buckets,
        "missing_bucket_count": missing_buckets,
        "invalid_bucket_count": invalid_buckets,
        "duplicate_bucket_count": duplicate_buckets,
        "duplicate_rows": accumulator.duplicate_rows,
        "uncovered_bucket_count": expected - valid_buckets,
        "coverage_rate": round(float(rate), 6),
        "meets_95_percent_target": rate >= MINIMUM_COVERAGE,
        **accumulator.counters,
    }


def _accumulate_observations(
    connection: sqlite3.Connection,
    manifest: PilotManifest,
    accumulators: dict[str, InstrumentAccumulator],
) -> tuple[int, int]:
    """Count source rows and account for exact-identity quote buckets."""

    total_rows = 0
    out_of_cohort_rows = 0
    try:
        cursor = connection.execute(
            """
            SELECT exchange_id, symbol, instrument_json, observed_at_ms, payload_json
            FROM market_observations
            WHERE source_id = ?
              AND dataset = ?
              AND schema_version = ?
              AND observed_at_ms >= ?
              AND observed_at_ms < ?
            ORDER BY symbol, observed_at_ms, rowid
            """,
            (
                manifest.source_id,
                manifest.dataset,
                manifest.schema_version,
                manifest.window_start_ms,
                manifest.window_end_ms,
            ),
        )
        for row in cursor:
            total_rows += 1
            symbol = row["symbol"]
            accumulator = accumulators.get(str(symbol)) if symbol is not None else None
            if accumulator is None:
                out_of_cohort_rows += 1
                continue
            accumulator.stored_observations += 1

            stored_identity = _instrument_from_json(row["instrument_json"])
            if stored_identity is None:
                accumulator.counters["invalid_identity_rows"] += 1
                continue
            if (
                row["exchange_id"] != accumulator.identity.exchange_id
                or row["symbol"] != accumulator.identity.symbol
                or any(
                    stored_identity.get(field_name) != getattr(accumulator.identity, field_name)
                    for field_name in IDENTITY_FIELDS
                )
            ):
                accumulator.counters["identity_mismatch_rows"] += 1
                continue

            payload = _payload_from_json(row["payload_json"])
            if payload is None:
                accumulator.counters["malformed_payload_rows"] += 1
                accumulator.counters["invalid_quote_rows"] += 1
                accumulator.counters["invalid_bucket_key_rows"] += 1
                continue
            bucket = payload.get("bucket_start_ms")
            if type(bucket) is not int:
                accumulator.counters["invalid_bucket_key_rows"] += 1
                continue
            if bucket % CADENCE_MS != 0:
                accumulator.counters["unaligned_bucket_rows"] += 1
                continue
            if not manifest.window_start_ms <= bucket < manifest.window_end_ms:
                accumulator.counters["out_of_window_bucket_rows"] += 1
                continue

            reasons = _payload_reasons(payload, bucket, row["observed_at_ms"])
            _record_reasons(accumulator, reasons)
            bucket_index = (bucket - manifest.window_start_ms) // CADENCE_MS
            previous_rows = accumulator.bucket_rows[bucket_index]
            if previous_rows == 0:
                accumulator.bucket_rows[bucket_index] = 1
                accumulator.bucket_valid[bucket_index] = 0 if reasons else 1
            else:
                accumulator.bucket_rows[bucket_index] = previous_rows + 1
                accumulator.bucket_valid[bucket_index] = 0
                accumulator.duplicate_rows += 1
    except sqlite3.Error as exc:
        raise QuotePilotReportError("Read-only quote observation query failed.") from exc
    return total_rows, out_of_cohort_rows


def quote_pilot_coverage(
    directory: Path,
    manifest_path: Path | None,
    expected_manifest_sha256: str | None,
) -> dict[str, object]:
    """Calculate the Stage A 5m denominator from a frozen manifest, never DB inventory."""

    manifest, manifest_sha256 = load_verified_manifest(
        manifest_path,
        expected_manifest_sha256,
    )
    expected_buckets = (manifest.window_end_ms - manifest.window_start_ms) // CADENCE_MS
    accumulators = {
        identity.symbol: InstrumentAccumulator(identity, expected_buckets)
        for identity in manifest.instruments
    }
    connection, database_path = _read_only_database(directory)
    try:
        total_rows, out_of_cohort_rows = _accumulate_observations(
            connection,
            manifest,
            accumulators,
        )
    finally:
        connection.close()

    instrument_reports = [
        _instrument_report(accumulators[item.symbol], manifest)
        for item in manifest.instruments
    ]
    total_expected = expected_buckets * len(instrument_reports)
    total_valid = sum(int(item["valid_buckets"]) for item in instrument_reports)
    all_met = all(bool(item["meets_95_percent_target"]) for item in instrument_reports)
    weighted_rate = Decimal(total_valid) / Decimal(total_expected)
    return {
        "report_version": 1,
        "read_only": True,
        "manifest_verified": True,
        "manifest_sha256": manifest_sha256,
        "pilot_id": manifest.pilot_id,
        "capture_commit": manifest.capture_commit,
        "source_id": manifest.source_id,
        "dataset": manifest.dataset,
        "schema_version": manifest.schema_version,
        "timeframe": TIMEFRAME,
        "cadence_ms": CADENCE_MS,
        "window_semantics": "[window_start_utc, window_end_utc)",
        "window_start_utc": manifest.window_start_utc,
        "window_end_utc": manifest.window_end_utc,
        "instrument_count": len(instrument_reports),
        "expected_buckets_per_instrument": expected_buckets,
        "total_expected_buckets": total_expected,
        "total_valid_buckets": total_valid,
        "weighted_coverage_rate": round(float(weighted_rate), 6),
        "minimum_per_instrument_coverage_rate": float(MINIMUM_COVERAGE),
        "pilot_target_met": all_met,
        "target_status": "PILOT_TARGET_MET" if all_met else "PILOT_TARGET_NOT_MET",
        "stored_rows_in_manifest_window": total_rows,
        "out_of_cohort_observation_rows": out_of_cohort_rows,
        "instruments": instrument_reports,
        "attempt_failure_observability": {
            "available": False,
            "status": "UNOBSERVABLE",
            "detail": (
                "The observation store contains successful quote rows, not durable "
                "per-symbol attempt/failure/retry records. Missing slots cannot be "
                "attributed to no attempt, request failure, omitted symbol, process "
                "interruption or another capture-side reason."
            ),
        },
        "scope_note": (
            "The denominator comes only from the SHA-256-verified manifest and includes "
            "every 5-minute slot for every listed instrument, including zero-row symbols "
            "and both window edges. A slot counts only for exactly one exact-identity row "
            "whose bucket key, receive-time envelope and quote payload are valid. "
            "Duplicate, invalid and missing slots do not increase the numerator. "
            "The report does not write to the database or manifest."
        ),
        "database": database_path.name,
    }
def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Read-only fixed-window Stage A quote coverage. Requires an externally "
            "SHA-256-pinned, frozen pilot manifest; no universe is inferred."
        )
    )
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    arguments = parser.parse_args(argv)
    try:
        report = quote_pilot_coverage(
            arguments.data_dir,
            arguments.manifest,
            arguments.manifest_sha256,
        )
    except QuotePilotReportError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
