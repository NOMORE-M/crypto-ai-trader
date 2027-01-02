from __future__ import annotations

import base64
import hashlib
import json
import os
import stat
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from crypto_trader import evidence_authorization as auth


REPOSITORY = auth.REPOSITORY
RUNNER_COMMIT = "a" * 40
START = datetime(2026, 1, 1, 0, 4, 59, 999000, tzinfo=UTC)
END = datetime(2026, 1, 1, 1, 4, 59, 999000, tzinfo=UTC)
COHORT_DIGEST = "b" * 64
FORECAST_DIGEST = "c" * 64
EVIDENCE_DIGEST = "d" * 64


def _utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _envelope(
    payload_type: str,
    payload: dict[str, object],
    key: Ed25519PrivateKey,
) -> bytes:
    payload_bytes = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode()
    public_bytes = key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key_id = f"sha256:{hashlib.sha256(public_bytes).hexdigest()}"
    signature = key.sign(auth._dsse_pae(payload_type, payload_bytes))
    return json.dumps(
        {
            "payloadType": payload_type,
            "payload": base64.b64encode(payload_bytes).decode(),
            "signatures": [{
                "keyid": key_id,
                "sig": base64.b64encode(signature).decode(),
            }],
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


def _write(path: Path, data: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.chmod(0o600)
    path.write_bytes(data)
    path.chmod(mode)


def _fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    readiness_overrides: dict[str, object] | None = None,
    task_overrides: dict[str, object] | None = None,
    root_epoch: int = 1,
    pin_epoch: int | None = None,
    root_version: int = 1,
    pin_version: int | None = None,
    key: Ed25519PrivateKey | None = None,
    signed_by: Ed25519PrivateKey | None = None,
    tamper_task: bool = False,
    ledger_bytes: bytes = b"",
) -> tuple[Path, Ed25519PrivateKey, dict[str, object], dict[str, object]]:
    private_key = key or Ed25519PrivateKey.generate()
    signing_key = signed_by or private_key
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    fingerprint = hashlib.sha256(public_bytes).hexdigest()
    key_id = f"sha256:{fingerprint}"
    group_gid = os.getegid()
    monkeypatch.setattr(auth, "AUTHORITY_OWNER_UID", os.geteuid())
    monkeypatch.setattr(auth, "_expected_group_gid", lambda: group_gid)
    monkeypatch.setattr(auth, "_has_append_only_flag", lambda _fd: True)

    authority = tmp_path / "var" / "lib" / "crypto-ai-trader" / "evidence-authority"
    authority.parent.mkdir(parents=True)
    authority.parent.chmod(auth.AUTHORITY_DIRECTORY_MODE)
    authority.mkdir(parents=True)
    authority.chmod(auth.AUTHORITY_DIRECTORY_MODE)
    pin_path = tmp_path / "etc" / "crypto-ai-trader" / "evidence-root.pin"
    pin_path.parent.mkdir(parents=True)
    pin_path.parent.chmod(auth.AUTHORITY_DIRECTORY_MODE)

    now = datetime.now(UTC)
    root_payload: dict[str, object] = {
        "schema_version": 1,
        "repository": REPOSITORY,
        "issuer": "owner",
        "key_id": key_id,
        "public_key_b64": base64.b64encode(public_bytes).decode(),
        "trust_epoch": root_epoch,
        "version": root_version,
        "revoked_key_ids": [],
        "issued_at_utc": _utc(now - timedelta(minutes=1)),
        "expires_at_utc": _utc(now + timedelta(days=180)),
    }
    root_envelope = _envelope(auth.ROOT_PAYLOAD_TYPE, root_payload, signing_key)
    _write(authority / auth.ROOT_ENVELOPE, root_envelope, auth.TRUST_FILE_MODE)

    pin_payload = {
        "schema_version": 1,
        "repository": REPOSITORY,
        "root_fingerprint_sha256": fingerprint,
        "pinned_trust_epoch": pin_epoch if pin_epoch is not None else root_epoch,
        "pinned_metadata_version": pin_version if pin_version is not None else root_version,
    }
    _write(
        pin_path,
        json.dumps(pin_payload, sort_keys=True).encode(),
        auth.TRUST_FILE_MODE,
    )
    monkeypatch.setattr(auth, "AUTHORITY_DIRECTORY", authority)
    monkeypatch.setattr(auth, "OUT_OF_BAND_PIN", pin_path)
    monkeypatch.setattr(auth, "_current_runner_commit", lambda _root: RUNNER_COMMIT)

    readiness: dict[str, object] = {
        "schema_version": 1,
        "statement_type": "data-readiness",
        "issuer": key_id,
        "trust_epoch": root_epoch,
        "repository": REPOSITORY,
        "issue_94": {
            "number": 94,
            "status": "ACCEPTED",
            "decision_reference": (
                "https://github.com/NOMORE-M/crypto-ai-trader/issues/94#issuecomment/accepted"
            ),
        },
        "cohort_decision": {
            "issue_number": 94,
            "status": "APPROVED",
            "reference": (
                "https://github.com/NOMORE-M/crypto-ai-trader/issues/94#issuecomment/cohort"
            ),
            "population_id": "approved-cohort-v1",
        },
        "interval": {"start_utc": _utc(START), "end_utc": _utc(END)},
        "cohort_manifest_sha256": COHORT_DIGEST,
        "evidence_sha256": EVIDENCE_DIGEST,
        "issued_at_utc": _utc(now - timedelta(minutes=2)),
        "expires_at_utc": _utc(now + timedelta(days=7)),
    }
    if readiness_overrides:
        readiness.update(readiness_overrides)
    readiness_envelope = _envelope(auth.READINESS_PAYLOAD_TYPE, readiness, signing_key)
    _write(authority / auth.READINESS_ENVELOPE, readiness_envelope, auth.TRUST_FILE_MODE)

    task: dict[str, object] = {
        "schema_version": 1,
        "statement_type": "task-authorization",
        "issuer": key_id,
        "trust_epoch": root_epoch,
        "repository": REPOSITORY,
        "issue_number": 376,
        "case_id": "towns-case",
        "runner_commit_sha": RUNNER_COMMIT,
        "cohort_manifest_sha256": COHORT_DIGEST,
        "forecast_manifest_sha256": FORECAST_DIGEST,
        "start_utc": _utc(START),
        "end_utc": _utc(END),
        "max_symbols": 100,
        "audience": auth.AUDIENCE,
        "permitted_operation": auth.PERMITTED_OPERATION,
        "nonce_ledger_head_sha256": auth.ZERO_HASH,
        "nonce": str(uuid.uuid4()),
        "issued_at_utc": _utc(now - timedelta(seconds=20)),
        "expires_at_utc": _utc(now + timedelta(minutes=5)),
    }
    if task_overrides:
        task.update(task_overrides)
    task_envelope = _envelope(auth.TASK_PAYLOAD_TYPE, task, signing_key)
    if tamper_task:
        envelope_object = json.loads(task_envelope)
        signature = bytearray(base64.b64decode(envelope_object["signatures"][0]["sig"]))
        signature[0] ^= 0x01
        envelope_object["signatures"][0]["sig"] = base64.b64encode(signature).decode()
        task_envelope = json.dumps(envelope_object).encode()
    _write(authority / auth.TASK_ENVELOPE, task_envelope, auth.TRUST_FILE_MODE)
    _write(authority / auth.NONCE_LEDGER, ledger_bytes, auth.NONCE_LEDGER_MODE)
    return authority, private_key, readiness, task


def _begin(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    **kwargs: object,
) -> tuple[auth.AuthorizationContext, Path, dict[str, object]]:
    authority, _key, _readiness, task = _fixture(tmp_path, monkeypatch, **kwargs)
    context = auth.begin_evidence_authorization(
        repo_root=tmp_path,
        case_id="towns-case",
        start_utc=START,
        end_utc=END,
        max_symbols=100,
    )
    return context, authority, task


def _nonce_record(
    nonce: str,
    *,
    epoch: int,
    claimed_at: datetime,
    previous_sha256: str,
) -> tuple[bytes, str]:
    unsigned: dict[str, object] = {
        "schema_version": 1,
        "nonce": nonce,
        "authorization_sha256": "a" * 64,
        "trust_epoch": epoch,
        "claimed_at_utc": _utc(claimed_at),
        "previous_sha256": previous_sha256,
    }
    digest = hashlib.sha256(auth._canonical_json(unsigned)).hexdigest()
    return auth._canonical_json({**unsigned, "record_sha256": digest}), digest


def test_nonce_ledger_rejects_decreasing_trust_epoch() -> None:
    now = datetime.now(UTC)
    first, first_hash = _nonce_record(
        str(uuid.uuid4()), epoch=2, claimed_at=now, previous_sha256=auth.ZERO_HASH,
    )
    second, _ = _nonce_record(
        str(uuid.uuid4()), epoch=1, claimed_at=now + timedelta(seconds=1),
        previous_sha256=first_hash,
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match="trust epoch moved backwards"):
        auth._parse_nonce_ledger(first + b"\\n" + second + b"\\n", trust_epoch=2)


def test_nonce_ledger_rejects_decreasing_claim_timestamp() -> None:
    now = datetime.now(UTC)
    first, first_hash = _nonce_record(
        str(uuid.uuid4()), epoch=1, claimed_at=now, previous_sha256=auth.ZERO_HASH,
    )
    second, _ = _nonce_record(
        str(uuid.uuid4()), epoch=1, claimed_at=now - timedelta(seconds=1),
        previous_sha256=first_hash,
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match="claim timestamps moved backwards"):
        auth._parse_nonce_ledger(first + b"\\n" + second + b"\\n", trust_epoch=1)


def test_nonce_ledger_rejects_future_claim_timestamp() -> None:
    future = datetime.now(UTC) + timedelta(hours=1)
    record, _ = _nonce_record(
        str(uuid.uuid4()), epoch=1, claimed_at=future, previous_sha256=auth.ZERO_HASH,
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match="timestamp is in the future"):
        auth._parse_nonce_ledger(record + b"\\n", trust_epoch=1)


def test_valid_dsse_signatures_and_scope_create_one_durable_permit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, authority, task = _begin(tmp_path, monkeypatch)
    permit = auth.finalize_evidence_authorization(
        context,
        cohort_manifest_sha256=COHORT_DIGEST,
        forecast_manifest_sha256=FORECAST_DIGEST,
    )

    keys = ("binance|crypto|spot|TOWNS/USDT",)
    fetch_start = START - timedelta(minutes=65)
    fetch_end = END + timedelta(hours=24, minutes=5)
    permit = auth.bind_authorized_run_scope(
        permit,
        instrument_keys=keys,
        fetch_start_utc=fetch_start,
        fetch_end_utc=fetch_end,
    )
    auth.require_run_permit(
        permit,
        instrument_keys=keys,
        fetch_start_utc=fetch_start,
        fetch_end_utc=fetch_end,
    )
    lines = (authority / auth.NONCE_LEDGER).read_text().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["nonce"] == task["nonce"]
    assert record["trust_epoch"] == 1
    assert record["record_sha256"] == hashlib.sha256(
        auth._canonical_json(
            {key: value for key, value in record.items() if key != "record_sha256"}
        )
    ).hexdigest()



def test_unbound_or_mismatched_permit_scope_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, _authority, _task = _begin(tmp_path, monkeypatch)
    unbound = auth.finalize_evidence_authorization(
        context,
        cohort_manifest_sha256=COHORT_DIGEST,
        forecast_manifest_sha256=FORECAST_DIGEST,
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match="not bound"):
        auth.require_run_permit(unbound)

    keys = ("binance|crypto|spot|TOWNS/USDT",)
    fetch_start = START - timedelta(minutes=65)
    fetch_end = END + timedelta(hours=24, minutes=5)
    bound = auth.bind_authorized_run_scope(
        unbound, instrument_keys=keys,
        fetch_start_utc=fetch_start, fetch_end_utc=fetch_end,
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match="identities differ"):
        auth.require_run_permit(
            bound,
            instrument_keys=("binance|crypto|spot|OTHER/USDT",),
            fetch_start_utc=fetch_start,
            fetch_end_utc=fetch_end,
        )
    with pytest.raises(auth.EvidenceAuthorizationError, match="fetch end differs"):
        auth.require_run_permit(
            bound,
            instrument_keys=keys,
            fetch_start_utc=fetch_start,
            fetch_end_utc=fetch_end + timedelta(minutes=5),
        )
    with pytest.raises(auth.EvidenceAuthorizationError, match="already bound"):
        auth.bind_authorized_run_scope(
            unbound, instrument_keys=keys,
            fetch_start_utc=fetch_start, fetch_end_utc=fetch_end,
        )


def test_manifest_read_requires_path_under_authorized_research_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, _authority, _task = _begin(tmp_path, monkeypatch)
    research = tmp_path / "data" / "research"
    research.mkdir(parents=True)
    manifest = research / "cohort.json"
    manifest.write_text("{}")
    auth.require_manifest_read_authorization(context, manifest)

    private_path = tmp_path / "owner-private.json"
    private_path.write_text("{}")
    with pytest.raises(auth.EvidenceAuthorizationError, match="under data/research"):
        auth.require_manifest_read_authorization(context, private_path)


def test_nonce_replay_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    context, _authority, _task = _begin(tmp_path, monkeypatch)
    auth.finalize_evidence_authorization(
        context,
        cohort_manifest_sha256=COHORT_DIGEST,
        forecast_manifest_sha256=FORECAST_DIGEST,
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match="already used"):
        auth.finalize_evidence_authorization(
            context,
            cohort_manifest_sha256=COHORT_DIGEST,
            forecast_manifest_sha256=FORECAST_DIGEST,
        )


def test_wrong_manifest_digest_fails_before_nonce_consumption(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, authority, _task = _begin(tmp_path, monkeypatch)
    with pytest.raises(auth.EvidenceAuthorizationError, match="Forecast manifest digest"):
        auth.finalize_evidence_authorization(
            context,
            cohort_manifest_sha256=COHORT_DIGEST,
            forecast_manifest_sha256="e" * 64,
        )
    assert (authority / auth.NONCE_LEDGER).read_bytes() == b""


def test_concurrent_nonce_claim_allows_at_most_one_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, authority, _task = _begin(tmp_path, monkeypatch)

    def claim() -> bool:
        try:
            auth.finalize_evidence_authorization(
                context,
                cohort_manifest_sha256=COHORT_DIGEST,
                forecast_manifest_sha256=FORECAST_DIGEST,
            )
            return True
        except auth.EvidenceAuthorizationError:
            return False

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(lambda _index: claim(), range(2)))
    assert sorted(outcomes) == [False, True]
    assert len((authority / auth.NONCE_LEDGER).read_text().splitlines()) == 1


def test_active_or_malformed_stop_latch_overrides_valid_signed_authorization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, authority, _task = _begin(tmp_path, monkeypatch)
    permit = auth.finalize_evidence_authorization(
        context,
        cohort_manifest_sha256=COHORT_DIGEST,
        forecast_manifest_sha256=FORECAST_DIGEST,
    )
    (authority / auth.STOP_LATCH).write_text("{malformed stop state")
    (authority / auth.STOP_LATCH).chmod(auth.TRUST_FILE_MODE)

    with pytest.raises(auth.EvidenceAuthorizationError, match="STOP"):
        auth.require_run_permit(permit)


def test_stop_latch_persists_across_fresh_verifier_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority, *_ = _fixture(tmp_path, monkeypatch)
    latch = authority / auth.STOP_LATCH
    latch.write_bytes(b"STOP")
    with pytest.raises(auth.EvidenceAuthorizationError, match="STOP"):
        auth.check_emergency_stop()
    with pytest.raises(auth.EvidenceAuthorizationError, match="STOP"):
        auth.check_emergency_stop()


def test_malformed_stop_path_is_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority, *_ = _fixture(tmp_path, monkeypatch)
    (authority / auth.STOP_LATCH).mkdir()
    with pytest.raises(auth.EvidenceAuthorizationError, match="STOP"):
        auth.check_emergency_stop()


def test_missing_authority_directory_is_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(auth, "AUTHORITY_DIRECTORY", tmp_path / "missing-authority")
    with pytest.raises(auth.EvidenceAuthorizationError, match="hard-locked"):
        auth.check_emergency_stop()


@pytest.mark.parametrize(
    "missing",
    [auth.ROOT_ENVELOPE, auth.READINESS_ENVELOPE, auth.TASK_ENVELOPE, auth.NONCE_LEDGER],
)
def test_missing_authority_material_is_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, missing: str,
) -> None:
    authority, *_ = _fixture(tmp_path, monkeypatch)
    (authority / missing).unlink()
    if missing == auth.NONCE_LEDGER:
        context = auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )
        with pytest.raises(auth.EvidenceAuthorizationError, match="[Nn]once ledger"):
            auth.finalize_evidence_authorization(
                context, cohort_manifest_sha256=COHORT_DIGEST,
                forecast_manifest_sha256=FORECAST_DIGEST,
            )
    else:
        with pytest.raises(auth.EvidenceAuthorizationError):
            auth.begin_evidence_authorization(
                repo_root=tmp_path, case_id="towns-case", start_utc=START,
                end_utc=END, max_symbols=100,
            )


def test_corrupt_nonce_ledger_is_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, authority, _task = _begin(tmp_path, monkeypatch)
    ledger = authority / auth.NONCE_LEDGER
    ledger.write_bytes(b'{"schema_version":1,"nonce":"truncated"}\n')
    with pytest.raises(auth.EvidenceAuthorizationError, match="nonce ledger"):
        auth.finalize_evidence_authorization(
            context,
            cohort_manifest_sha256=COHORT_DIGEST,
            forecast_manifest_sha256=FORECAST_DIGEST,
        )


@pytest.mark.parametrize(
    ("readiness_overrides", "task_overrides", "message"),
    [
        (
            {"issue_94": {"number": 94, "status": "OPEN", "decision_reference": "x"}},
            None,
            "issue #94",
        ),
        (
            {"cohort_decision": {"status": "PENDING", "reference": "x", "population_id": "p"}},
            None,
            "unapproved",
        ),
        (None, {"audience": "other-runner"}, "scope"),
        (None, {"permitted_operation": "execute-orders"}, "scope"),
        (None, {"runner_commit_sha": "f" * 40}, "scope"),
        (None, {"case_id": "other-case"}, "scope"),
        (None, {"start_utc": _utc(START + timedelta(minutes=5))}, "scope"),
        (None, {"max_symbols": 99}, "scope"),
        (None, {"max_symbols": 100.0}, "scope"),
        (None, {"issue_number": 376.0}, "scope"),
        (None, {"trust_epoch": True}, "trust_epoch"),
        (None, {"schema_version": 1.0}, "schema_version"),
        (
            {"issue_94": {"number": True, "status": "ACCEPTED", "decision_reference": "x"}},
            None,
            "issue #94",
        ),
        (
            {"cohort_decision": {
                "issue_number": 94.0, "status": "APPROVED",
                "reference": "x", "population_id": "p",
            }},
            None,
            "unapproved",
        ),
        (None, {"issuer": "untrusted-issuer"}, "issuer"),
        (None, {"trust_epoch": 2}, "trust epoch"),
        (None, {"expires_at_utc": _utc(datetime.now(UTC) - timedelta(minutes=1))}, "expired"),
    ],
)
def test_wrong_issuer_scope_and_expiry_are_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    readiness_overrides: dict[str, object] | None,
    task_overrides: dict[str, object] | None,
    message: str,
) -> None:
    _fixture(
        tmp_path,
        monkeypatch,
        readiness_overrides=readiness_overrides,
        task_overrides=task_overrides,
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match=message):
        auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )


def test_tampered_task_signature_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fixture(tmp_path, monkeypatch, tamper_task=True)
    with pytest.raises(auth.EvidenceAuthorizationError, match="signature"):
        auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )


@pytest.mark.parametrize(("root_epoch", "pin_epoch", "root_version", "pin_version"), [
    (1, 2, 1, 1),
    (1, 1, 1, 2),
])
def test_stale_trust_epoch_or_metadata_version_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    root_epoch: int, pin_epoch: int, root_version: int, pin_version: int,
) -> None:
    _fixture(
        tmp_path, monkeypatch,
        root_epoch=root_epoch, pin_epoch=pin_epoch,
        root_version=root_version, pin_version=pin_version,
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match="stale|not pinned"):
        auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )


def test_key_rotation_invalidates_previous_attestations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority, _old_key, _readiness, _task = _fixture(tmp_path, monkeypatch)
    new_key = Ed25519PrivateKey.generate()
    public_bytes = new_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    new_fingerprint = hashlib.sha256(public_bytes).hexdigest()
    new_key_id = f"sha256:{new_fingerprint}"
    now = datetime.now(UTC)
    root = {
        "schema_version": 1,
        "repository": REPOSITORY,
        "issuer": "owner",
        "key_id": new_key_id,
        "public_key_b64": base64.b64encode(public_bytes).decode(),
        "trust_epoch": 2,
        "version": 2,
        "revoked_key_ids": [],
        "issued_at_utc": _utc(now - timedelta(minutes=1)),
        "expires_at_utc": _utc(now + timedelta(days=180)),
    }
    _write(
        authority / auth.ROOT_ENVELOPE,
        _envelope(auth.ROOT_PAYLOAD_TYPE, root, new_key),
        auth.TRUST_FILE_MODE,
    )
    pin_path = auth.OUT_OF_BAND_PIN
    pin = json.loads(pin_path.read_text())
    pin["root_fingerprint_sha256"] = new_fingerprint
    pin["pinned_trust_epoch"] = 2
    pin["pinned_metadata_version"] = 2
    _write(pin_path, json.dumps(pin).encode(), auth.TRUST_FILE_MODE)

    with pytest.raises(auth.EvidenceAuthorizationError, match="untrusted key|signature"):
        auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )




def test_out_of_band_pin_directory_mode_is_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fixture(tmp_path, monkeypatch)
    auth.OUT_OF_BAND_PIN.parent.chmod(0o770)
    with pytest.raises(auth.EvidenceAuthorizationError, match="mode 0750"):
        auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )


def test_out_of_band_pin_fingerprint_tampering_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fixture(tmp_path, monkeypatch)
    pin_path = auth.OUT_OF_BAND_PIN
    pin = json.loads(pin_path.read_text())
    pin["root_fingerprint_sha256"] = "f" * 64
    _write(pin_path, json.dumps(pin).encode(), auth.TRUST_FILE_MODE)
    with pytest.raises(auth.EvidenceAuthorizationError, match="does not match the out-of-band pin"):
        auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )


def test_revoked_root_key_is_denied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority, private_key, _readiness, _task = _fixture(tmp_path, monkeypatch)
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key_id = f"sha256:{hashlib.sha256(public_bytes).hexdigest()}"
    root = {
        "schema_version": 1,
        "repository": REPOSITORY,
        "issuer": "owner",
        "key_id": key_id,
        "public_key_b64": base64.b64encode(public_bytes).decode(),
        "trust_epoch": 1,
        "version": 1,
        "revoked_key_ids": [key_id],
        "issued_at_utc": _utc(datetime.now(UTC) - timedelta(minutes=1)),
        "expires_at_utc": _utc(datetime.now(UTC) + timedelta(days=180)),
    }
    _write(
        authority / auth.ROOT_ENVELOPE,
        _envelope(auth.ROOT_PAYLOAD_TYPE, root, private_key),
        auth.TRUST_FILE_MODE,
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match="revoked"):
        auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )


def test_unexpected_attestation_field_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fixture(
        tmp_path,
        monkeypatch,
        task_overrides={"allow_live": True},
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match="unexpected fields"):
        auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )



def test_hard_linked_trust_file_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority, *_ = _fixture(tmp_path, monkeypatch)
    source = authority / auth.ROOT_ENVELOPE
    alias = tmp_path / "root-alias.dsse.json"
    os.link(source, alias)
    with pytest.raises(auth.EvidenceAuthorizationError, match="hard-link aliases"):
        auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )


def test_nonce_claim_fails_closed_without_append_only_filesystem_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, authority, _task = _begin(tmp_path, monkeypatch)
    monkeypatch.setattr(auth, "_has_append_only_flag", lambda _fd: False)
    with pytest.raises(auth.EvidenceAuthorizationError, match="append-only"):
        auth.finalize_evidence_authorization(
            context,
            cohort_manifest_sha256=COHORT_DIGEST,
            forecast_manifest_sha256=FORECAST_DIGEST,
        )
    assert (authority / auth.NONCE_LEDGER).read_bytes() == b""


def test_unexpected_nested_readiness_claim_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fixture(
        tmp_path,
        monkeypatch,
        readiness_overrides={
            "issue_94": {
                "number": 94,
                "status": "ACCEPTED",
                "decision_reference": "approved",
                "self_authorized": True,
            }
        },
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match="unexpected fields"):
        auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )


def test_stale_signed_nonce_ledger_checkpoint_is_rejected_as_possible_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, authority, _task = _begin(
        tmp_path,
        monkeypatch,
        task_overrides={"nonce_ledger_head_sha256": "e" * 64},
    )
    with pytest.raises(auth.EvidenceAuthorizationError, match="checkpoint"):
        auth.finalize_evidence_authorization(
            context,
            cohort_manifest_sha256=COHORT_DIGEST,
            forecast_manifest_sha256=FORECAST_DIGEST,
        )
    assert (authority / auth.NONCE_LEDGER).read_bytes() == b""


def test_authority_parent_directory_mode_is_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority, *_ = _fixture(tmp_path, monkeypatch)
    authority.parent.chmod(0o770)
    with pytest.raises(auth.EvidenceAuthorizationError, match="mode 0750"):
        auth.check_emergency_stop()



@pytest.mark.parametrize(
    "timestamp",
    [
        "2026-01-01T00:00:00",
        "2026-01-01T11:00:00+11:00",
        "2026-01-01T00:00:00-05:00",
    ],
)
def test_signed_timestamps_must_be_explicit_utc(
    timestamp: str,
) -> None:
    with pytest.raises(auth.EvidenceAuthorizationError, match="explicitly UTC"):
        auth._parse_utc(timestamp, "signed_timestamp")


def test_trust_files_with_writable_modes_are_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority, *_ = _fixture(tmp_path, monkeypatch)
    root = authority / auth.ROOT_ENVELOPE
    root.chmod(0o640)
    with pytest.raises(auth.EvidenceAuthorizationError, match="mode 0440"):
        auth.begin_evidence_authorization(
            repo_root=tmp_path, case_id="towns-case", start_utc=START,
            end_utc=END, max_symbols=100,
        )


def test_owner_protected_files_have_read_only_modes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority, *_ = _fixture(tmp_path, monkeypatch)
    for name in (auth.ROOT_ENVELOPE, auth.READINESS_ENVELOPE, auth.TASK_ENVELOPE):
        assert stat.S_IMODE((authority / name).stat().st_mode) == auth.TRUST_FILE_MODE
    assert stat.S_IMODE(authority.stat().st_mode) == auth.AUTHORITY_DIRECTORY_MODE
