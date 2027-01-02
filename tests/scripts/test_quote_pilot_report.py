from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

def _load_quote_pilot_report_module():
    module_path = (
        Path(__file__).resolve().parents[2]
        / "scripts"
        / "research"
        / "quote_pilot_report.py"
    )
    spec = importlib.util.spec_from_file_location("_quote_pilot_report", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load quote-pilot report module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_quote_report = _load_quote_pilot_report_module()
\nCADENCE_MS, = _quote_report.CADENCE_MS,\nPILOT_WINDOW_MS, = _quote_report.PILOT_WINDOW_MS,\nQuotePilotReportError, = _quote_report.QuotePilotReportError,\nload_verified_manifest, = _quote_report.load_verified_manifest,\nquote_pilot_coverage, = _quote_report.quote_pilot_coverage,

START_MS = 1_700_000_100_000
END_MS = START_MS + PILOT_WINDOW_MS
CAPTURE_COMMIT = "a" * 40


def _utc_text(timestamp_ms: int) -> str:
    return datetime.fromtimestamp(timestamp_ms / 1000, tz=UTC).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _instrument(symbol: str) -> dict[str, str]:
    base_asset, quote_asset = symbol.split("/")
    return {
        "exchange_id": "binance",
        "market_type": "crypto",
        "product_type": "spot",
        "symbol": symbol,
        "base_asset": base_asset,
        "quote_asset": quote_asset,
    }


def _manifest_document(
    instruments: list[dict[str, str]] | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    selected = (
        instruments
        if instruments is not None
        else [_instrument("BTC/USDT"), _instrument("ETH/USDT")]
    )
    document: dict[str, Any] = {
        "manifest_version": 1,
        "pilot_id": "synthetic-stage-a",
        "frozen_at_utc": _utc_text(START_MS - 60_000),
        "capture_commit": CAPTURE_COMMIT,
        "source_id": "binance-spot",
        "dataset": "spot_quote_snapshot_5m",
        "schema_version": 1,
        "timeframe": "5m",
        "cadence_ms": CADENCE_MS,
        "window_start_utc": _utc_text(START_MS),
        "window_end_utc": _utc_text(END_MS),
        "exchange_id": "binance",
        "market_type": "crypto",
        "product_type": "spot",
        "quote_asset": "USDT",
        "instrument_count": len(selected),
        "instruments": selected,
    }
    document.update(overrides)
    return document


def _write_manifest(
    directory: Path,
    document: dict[str, Any] | None = None,
) -> tuple[Path, str]:
    path = directory / "pilot-manifest.json"
    raw = json.dumps(
        document or _manifest_document(),
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    path.write_bytes(raw)
    return path, hashlib.sha256(raw).hexdigest()


def _create_database(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    database = directory / "market_data.sqlite3"
    connection = sqlite3.connect(database)
    try:
        connection.execute(
            """
            CREATE TABLE market_observations (
                observation_id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                dataset TEXT NOT NULL,
                schema_version INTEGER NOT NULL,
                exchange_id TEXT,
                symbol TEXT,
                instrument_json TEXT,
                observed_at_ms INTEGER NOT NULL,
                external_id TEXT,
                payload_json TEXT NOT NULL
            )
            """
        )
        connection.commit()
    finally:
        connection.close()
    return database


def _payload(
    bucket_ms: int,
    observed_at_ms: int,
    **overrides: Any,
) -> dict[str, Any]:
    value: dict[str, Any] = {
        "bucket_start_ms": bucket_ms,
        "timeframe": "5m",
        "quote_observed_at_ms": observed_at_ms,
        "best_bid": "99.5",
        "best_ask": "100.5",
        "bid_quantity": "2",
        "ask_quantity": "3",
    }
    value.update(overrides)
    return value


def _insert_observation(
    database: Path,
    symbol: str,
    bucket_ms: int,
    *,
    observed_at_ms: int | None = None,
    payload: dict[str, Any] | str | None = None,
    instrument: dict[str, str] | None = None,
    exchange_id: str = "binance",
    observation_id: str = "observation",
) -> None:
    receive_time = observed_at_ms if observed_at_ms is not None else bucket_ms + 1_000
    payload_value = (
        _payload(bucket_ms, receive_time)
        if payload is None
        else payload
    )
    payload_json = (
        payload_value
        if isinstance(payload_value, str)
        else json.dumps(payload_value, separators=(",", ":"))
    )
    identity = instrument or _instrument(symbol)
    connection = sqlite3.connect(database)
    try:
        connection.execute(
            """
            INSERT INTO market_observations (
                observation_id, source_id, dataset, schema_version, exchange_id,
                symbol, instrument_json, observed_at_ms, external_id, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                observation_id,
                "binance-spot",
                "spot_quote_snapshot_5m",
                1,
                exchange_id,
                symbol,
                json.dumps(identity, separators=(",", ":"), sort_keys=True),
                receive_time,
                f"{symbol.replace('/', '')}:5m:{bucket_ms}:{observation_id}",
                payload_json,
            ),
        )
        connection.commit()
    finally:
        connection.close()


def _insert_valid_buckets(
    database: Path,
    symbol: str,
    bucket_indices: range,
) -> None:
    identity_json = json.dumps(
        _instrument(symbol),
        separators=(",", ":"),
        sort_keys=True,
    )
    rows = []
    for index in bucket_indices:
        bucket_ms = START_MS + index * CADENCE_MS
        observed_at_ms = bucket_ms + 1_000
        payload_json = json.dumps(
            _payload(bucket_ms, observed_at_ms),
            separators=(",", ":"),
        )
        rows.append(
            (
                f"{symbol.replace('/', '')}-{index}",
                "binance-spot",
                "spot_quote_snapshot_5m",
                1,
                "binance",
                symbol,
                identity_json,
                observed_at_ms,
                f"{symbol.replace('/', '')}:5m:{bucket_ms}",
                payload_json,
            )
        )
    connection = sqlite3.connect(database)
    try:
        connection.executemany(
            """
            INSERT INTO market_observations (
                observation_id, source_id, dataset, schema_version, exchange_id,
                symbol, instrument_json, observed_at_ms, external_id, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        connection.commit()
    finally:
        connection.close()


def _report(
    data_dir: Path,
    manifest_path: Path,
    manifest_sha256: str,
) -> dict[str, Any]:
    return quote_pilot_coverage(data_dir, manifest_path, manifest_sha256)


def test_manifest_is_required_and_sha256_must_be_external_and_exact(
    tmp_path: Path,
) -> None:
    with pytest.raises(QuotePilotReportError, match="manifest is required"):
        load_verified_manifest(None, "0" * 64)

    manifest_path, digest = _write_manifest(tmp_path)
    with pytest.raises(QuotePilotReportError, match="external 64-character"):
        load_verified_manifest(manifest_path, None)
    with pytest.raises(QuotePilotReportError, match="does not match"):
        load_verified_manifest(manifest_path, "0" * 64)

    manifest_path.write_bytes(manifest_path.read_bytes() + b" ")
    with pytest.raises(QuotePilotReportError, match="does not match"):
        load_verified_manifest(manifest_path, digest)


@pytest.mark.parametrize(
    ("override", "match"),
    [
        ({"timeframe": "1m"}, "timeframe"),
        ({"schema_version": True}, "schema_version"),
        ({"source_id": "different-source"}, "source_id"),
        ({"capture_commit": "not-a-commit"}, "capture_commit"),
        ({"window_end_utc": _utc_text(END_MS - CADENCE_MS)}, "exactly seven days"),
        ({"window_start_utc": _utc_text(START_MS + 1_000)}, "align"),
        ({"window_start_utc": _utc_text(START_MS).replace("Z", "+00:00")}, "exact UTC format"),
        ({"frozen_at_utc": _utc_text(START_MS + 1_000)}, "frozen no later"),
        ({"instrument_count": 99}, "does not match"),
    ],
)
def test_manifest_rejects_incomplete_or_out_of_scope_metadata(
    tmp_path: Path,
    override: dict[str, Any],
    match: str,
) -> None:
    document = _manifest_document()
    document.update(override)
    path, digest = _write_manifest(tmp_path, document)

    with pytest.raises(QuotePilotReportError, match=match):
        load_verified_manifest(path, digest)


def test_manifest_rejects_missing_fields_duplicate_and_wrong_identity(
    tmp_path: Path,
) -> None:
    missing = _manifest_document()
    del missing["instruments"]
    path, digest = _write_manifest(tmp_path, missing)
    with pytest.raises(QuotePilotReportError, match="incomplete"):
        load_verified_manifest(path, digest)

    duplicate = _manifest_document(
        instruments=[_instrument("BTC/USDT"), _instrument("BTC/USDT")]
    )
    path, digest = _write_manifest(tmp_path, duplicate)
    with pytest.raises(QuotePilotReportError, match="duplicate"):
        load_verified_manifest(path, digest)

    wrong_market = _instrument("BTC/USDT")
    wrong_market["product_type"] = "perpetual"
    wrong_scope = _manifest_document(instruments=[wrong_market])
    path, digest = _write_manifest(tmp_path, wrong_scope)
    with pytest.raises(QuotePilotReportError, match="outside"):
        load_verified_manifest(path, digest)


def test_manifest_rejects_oversized_input(tmp_path: Path) -> None:
    path = tmp_path / "oversized.json"
    path.write_bytes(b" " * (1_048_577))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(QuotePilotReportError, match="1 MiB"):
        load_verified_manifest(path, digest)


def test_manifest_rejects_duplicate_json_keys_and_symlink(
    tmp_path: Path,
) -> None:
    path = tmp_path / "manifest.json"
    path.write_text('{"manifest_version":1,"manifest_version":1}', encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(QuotePilotReportError, match="duplicate key"):
        load_verified_manifest(path, digest)

    target, target_digest = _write_manifest(tmp_path)
    link = tmp_path / "manifest-link.json"
    link.symlink_to(target)
    with pytest.raises(QuotePilotReportError, match="non-symlink"):
        load_verified_manifest(link, target_digest)


def test_report_counts_full_window_edges_and_zero_row_instruments_read_only(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    database = _create_database(data_dir)
    manifest_path, digest = _write_manifest(tmp_path)
    last_bucket = END_MS - CADENCE_MS

    _insert_observation(database, "BTC/USDT", START_MS, observation_id="first")
    _insert_observation(database, "BTC/USDT", last_bucket, observation_id="last")

    before = (database.stat().st_size, database.stat().st_mtime_ns, database.read_bytes())
    report = _report(data_dir, manifest_path, digest)
    after = (database.stat().st_size, database.stat().st_mtime_ns, database.read_bytes())

    assert before == after
    assert report["read_only"] is True
    assert report["manifest_verified"] is True
    assert report["window_semantics"] == "[window_start_utc, window_end_utc)"
    assert report["expected_buckets_per_instrument"] == 2_016
    assert report["total_expected_buckets"] == 4_032
    assert report["total_valid_buckets"] == 2
    assert report["pilot_target_met"] is False

    btc = next(item for item in report["instruments"] if item["instrument"]["symbol"] == "BTC/USDT")
    eth = next(item for item in report["instruments"] if item["instrument"]["symbol"] == "ETH/USDT")
    assert btc["expected_buckets"] == 2_016
    assert btc["valid_buckets"] == 2
    assert btc["missing_bucket_count"] == 2_014
    assert btc["coverage_rate"] == pytest.approx(round(2 / 2_016, 6))
    assert eth["stored_observations"] == 0
    assert eth["valid_buckets"] == 0
    assert eth["missing_bucket_count"] == 2_016
    assert eth["coverage_rate"] == 0.0
    assert report["attempt_failure_observability"]["status"] == "UNOBSERVABLE"


def test_target_is_per_instrument_not_weighted_across_the_cohort(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    database = _create_database(data_dir)
    symbols = [f"COIN{index}/USDT" for index in range(10)]
    manifest_path, digest = _write_manifest(
        tmp_path,
        _manifest_document(instruments=[_instrument(symbol) for symbol in symbols]),
    )
    for symbol in symbols[:-1]:
        _insert_valid_buckets(database, symbol, range(2_016))
    _insert_valid_buckets(database, symbols[-1], range(1_915))

    report = _report(data_dir, manifest_path, digest)
    instruments = {
        item["instrument"]["symbol"]: item for item in report["instruments"]
    }

    assert instruments[symbols[0]]["coverage_rate"] == 1.0
    assert instruments[symbols[0]]["meets_95_percent_target"] is True
    assert instruments[symbols[-1]]["valid_buckets"] == 1_915
    assert instruments[symbols[-1]]["meets_95_percent_target"] is False
    assert report["weighted_coverage_rate"] > 0.99
    assert report["pilot_target_met"] is False
    assert report["target_status"] == "PILOT_TARGET_NOT_MET"
def test_duplicate_bucket_never_increases_valid_numerator(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    database = _create_database(data_dir)
    manifest_path, digest = _write_manifest(
        tmp_path,
        _manifest_document(instruments=[_instrument("BTC/USDT")]),
    )
    bucket = START_MS + CADENCE_MS
    _insert_observation(database, "BTC/USDT", bucket, observation_id="duplicate-a")
    _insert_observation(database, "BTC/USDT", bucket, observation_id="duplicate-b")

    report = _report(data_dir, manifest_path, digest)
    btc = report["instruments"][0]
    assert btc["valid_buckets"] == 0
    assert btc["duplicate_bucket_count"] == 1
    assert btc["duplicate_rows"] == 1
    assert btc["missing_bucket_count"] == 2_015
    assert report["total_valid_buckets"] == 0


def test_report_separates_bad_payload_identity_and_bucket_cases(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    database = _create_database(data_dir)
    manifest_path, digest = _write_manifest(
        tmp_path,
        _manifest_document(instruments=[_instrument("BTC/USDT")]),
    )

    _insert_observation(
        database,
        "BTC/USDT",
        START_MS,
        payload=_payload(START_MS, START_MS + 1_000, best_bid="101", best_ask="100"),
        observation_id="crossed",
    )
    _insert_observation(
        database,
        "BTC/USDT",
        START_MS + CADENCE_MS,
        payload="{not-json",
        observation_id="malformed-json",
    )
    _insert_observation(
        database,
        "BTC/USDT",
        START_MS + 2 * CADENCE_MS,
        payload=_payload(
            START_MS + 2 * CADENCE_MS,
            START_MS + 2 * CADENCE_MS + 1_000,
            best_bid="NaN",
        ),
        observation_id="non-finite",
    )
    _insert_observation(
        database,
        "BTC/USDT",
        START_MS + 3 * CADENCE_MS,
        payload=_payload(
            START_MS + 3 * CADENCE_MS,
            START_MS + 3 * CADENCE_MS + 1_000,
            bid_quantity="-1",
        ),
        observation_id="negative-quantity",
    )
    _insert_observation(
        database,
        "BTC/USDT",
        START_MS + 4 * CADENCE_MS,
        payload=_payload(
            START_MS + 4 * CADENCE_MS,
            START_MS + 4 * CADENCE_MS + 1_000,
            quote_observed_at_ms=START_MS + 4 * CADENCE_MS + 2_000,
        ),
        observation_id="payload-time-mismatch",
    )
    _insert_observation(
        database,
        "BTC/USDT",
        START_MS + 5 * CADENCE_MS,
        observed_at_ms=START_MS + 6 * CADENCE_MS + 1_000,
        payload=_payload(
            START_MS + 5 * CADENCE_MS,
            START_MS + 6 * CADENCE_MS + 1_000,
        ),
        observation_id="receive-time-outside-bucket",
    )
    _insert_observation(
        database,
        "BTC/USDT",
        START_MS + 7 * CADENCE_MS,
        payload=_payload(
            START_MS + 7 * CADENCE_MS,
            START_MS + 7 * CADENCE_MS + 1_000,
            bucket_start_ms="not-an-integer",
        ),
        observation_id="invalid-bucket",
    )
    _insert_observation(
        database,
        "BTC/USDT",
        START_MS + 8 * CADENCE_MS,
        payload=_payload(
            START_MS + 8 * CADENCE_MS + 1,
            START_MS + 8 * CADENCE_MS + 1_000,
        ),
        observation_id="unaligned-bucket",
    )
    _insert_observation(
        database,
        "BTC/USDT",
        END_MS,
        observed_at_ms=END_MS - 1_000,
        payload=_payload(END_MS, END_MS - 1_000),
        observation_id="out-of-window-bucket",
    )
    mismatched_identity = _instrument("BTC/USDT")
    mismatched_identity["base_asset"] = "NOTBTC"
    _insert_observation(
        database,
        "BTC/USDT",
        START_MS + 9 * CADENCE_MS,
        instrument=mismatched_identity,
        observation_id="identity-mismatch",
    )
    _insert_observation(
        database,
        "BTC/USDT",
        START_MS + 10 * CADENCE_MS,
        payload=_payload(
            START_MS + 10 * CADENCE_MS,
            START_MS + 10 * CADENCE_MS + 1_000,
            ask_quantity="Infinity",
        ),
        observation_id="non-finite-quantity",
    )

    _insert_observation(
        database,
        "BTC/USDT",
        START_MS + 11 * CADENCE_MS,
        exchange_id="other-exchange",
        observation_id="row-envelope-identity-mismatch",
    )

    report = _report(data_dir, manifest_path, digest)
    btc = report["instruments"][0]
    assert btc["valid_buckets"] == 0
    assert btc["invalid_spread_rows"] == 1
    assert btc["malformed_payload_rows"] == 1
    assert btc["non_finite_quote_rows"] == 2
    assert btc["invalid_quantity_rows"] == 1
    assert btc["payload_receive_time_mismatch_rows"] == 1
    assert btc["receive_time_bucket_mismatch_rows"] == 1
    assert btc["invalid_bucket_key_rows"] == 2
    assert btc["unaligned_bucket_rows"] == 1
    assert btc["out_of_window_bucket_rows"] == 1
    assert btc["identity_mismatch_rows"] == 2
    assert btc["invalid_quote_rows"] >= 4
    assert btc["invalid_bucket_count"] == 6
    assert report["pilot_target_met"] is False


def test_missing_database_or_observation_table_fails_closed(tmp_path: Path) -> None:
    manifest_path, digest = _write_manifest(tmp_path)
    missing_dir = tmp_path / "missing"
    with pytest.raises(QuotePilotReportError, match="does not exist"):
        _report(missing_dir, manifest_path, digest)

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    with pytest.raises(QuotePilotReportError, match="missing"):
        _report(data_dir, manifest_path, digest)


def test_sqlite_database_opened_read_only_and_schema_must_match(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    database = _create_database(data_dir)
    manifest_path, digest = _write_manifest(tmp_path)
    connection = sqlite3.connect(database)
    try:
        connection.execute("ALTER TABLE market_observations RENAME TO wrong_table")
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(QuotePilotReportError, match="market_observations table is missing"):
        _report(data_dir, manifest_path, digest)
