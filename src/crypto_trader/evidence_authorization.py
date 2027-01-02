"""Fail-closed offline trust verification for the TOWNS evidence runner.

The owner provisions the authority files. This module only reads trust, STOP,
and signed statements; the only writable authority object is the separately
protected append-only nonce ledger.
"""
from __future__ import annotations

import array
import base64
import binascii
import fcntl
import grp
import hashlib
import json
import os
import re
import stat
import subprocess
import threading
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

REPOSITORY = "NOMORE-M/crypto-ai-trader"
AUTHORITY_DIRECTORY = Path("/var/lib/crypto-ai-trader/evidence-authority")
OUT_OF_BAND_PIN = Path("/etc/crypto-ai-trader/evidence-root.pin")

ROOT_ENVELOPE = "root.dsse.json"
READINESS_ENVELOPE = "data-readiness.dsse.json"
TASK_ENVELOPE = "task-authorization.dsse.json"
STOP_LATCH = "STOP"
NONCE_LEDGER = "nonce-ledger.jsonl"

ROOT_PAYLOAD_TYPE = "application/vnd.crypto-ai-trader.evidence-root.v1+json"
READINESS_PAYLOAD_TYPE = "application/vnd.crypto-ai-trader.data-readiness.v1+json"
TASK_PAYLOAD_TYPE = "application/vnd.crypto-ai-trader.task-authorization.v1+json"
AUDIENCE = "crypto-ai-trader/towns-evidence-runner"
PERMITTED_OPERATION = "read_public_spot_klines_and_evaluate"

AUTHORITY_DIRECTORY_MODE = 0o750
TRUST_FILE_MODE = 0o440
NONCE_LEDGER_MODE = 0o660
AUTHORITY_OWNER_UID = 0
AUTHORITY_GROUP_NAME = "crypto-ai-trader"

MAX_TRUST_FILE_BYTES = 128 * 1024
MAX_NONCE_LEDGER_BYTES = 16 * 1024 * 1024
MAX_ROOT_LIFETIME = timedelta(days=366)
MAX_READINESS_LIFETIME = timedelta(days=30)
MAX_TASK_LIFETIME = timedelta(minutes=15)
CLOCK_SKEW = timedelta(seconds=30)
ZERO_HASH = "0" * 64
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
GIT_SHA_RE = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")

# Linux FS_IOC_GETFLAGS and FS_APPEND_FL. Unsupported filesystems fail closed.
FS_IOC_GETFLAGS = 0x80086601
FS_APPEND_FL = 0x00000020

_CONTEXT_MARKER = object()
_PERMIT_MARKER = object()
_BOUND_AUTHORIZATIONS: set[str] = set()
_BOUND_AUTHORIZATIONS_LOCK = threading.Lock()


class EvidenceAuthorizationError(RuntimeError):
    """Authorization state is missing, invalid, expired, or unsafe."""


@dataclass(frozen=True)
class AuthorizationContext:
    """Verified signed statements before their manifest digests are checked."""

    _marker: object
    root_key_id: str
    trust_epoch: int
    nonce: str
    cohort_manifest_sha256: str
    forecast_manifest_sha256: str
    start_utc: datetime
    end_utc: datetime
    max_symbols: int
    repo_root: Path
    expires_at_utc: datetime
    expected_nonce_ledger_head_sha256: str
    authorization_sha256: str


@dataclass(frozen=True)
class AuthorizationPermit:
    """A one-run permit created only after the nonce is durably consumed."""

    _marker: object
    context: AuthorizationContext
    consumed_at_utc: datetime
    allowed_instrument_keys: frozenset[str] | None = None
    fetch_start_utc: datetime | None = None
    fetch_end_utc: datetime | None = None


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _format_utc(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise EvidenceAuthorizationError("Authorization timestamps must be timezone-aware.")
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _parse_utc(value: object, field_name: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise EvidenceAuthorizationError(f"{field_name} must be an ISO-8601 UTC timestamp.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise EvidenceAuthorizationError(f"{field_name} is invalid.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise EvidenceAuthorizationError(f"{field_name} must be explicitly UTC.")
    return parsed.astimezone(UTC)


def _canonical_json(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceAuthorizationError(f"Duplicate JSON key: {key}.")
        result[key] = value
    return result


def _json_object(raw: bytes, field_name: str) -> dict[str, object]:
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EvidenceAuthorizationError(f"{field_name} is not valid UTF-8 JSON.") from exc
    if not isinstance(value, dict):
        raise EvidenceAuthorizationError(f"{field_name} must be a JSON object.")
    return value


def _expected_group_gid() -> int:
    try:
        return grp.getgrnam(AUTHORITY_GROUP_NAME).gr_gid
    except KeyError as exc:
        raise EvidenceAuthorizationError(
            f"Required OS group {AUTHORITY_GROUP_NAME!r} is missing."
        ) from exc


def _reject_symlink_components(path: Path) -> None:
    absolute = path if path.is_absolute() else Path.cwd() / path
    cursor = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        cursor = cursor / part
        try:
            metadata = os.lstat(cursor)
        except OSError as exc:
            raise EvidenceAuthorizationError(
                f"Authority path component is unavailable: {cursor}."
            ) from exc
        if stat.S_ISLNK(metadata.st_mode):
            raise EvidenceAuthorizationError(
                f"Symlinks are forbidden in authority paths: {cursor}."
            )


def _validate_stat(
    metadata: os.stat_result, *, mode: int, field_name: str, group_gid: int
) -> None:
    if not stat.S_ISREG(metadata.st_mode) and field_name != "authority directory":
        raise EvidenceAuthorizationError(f"{field_name} must be a regular file.")
    if (
        field_name != "authority directory"
        and stat.S_ISREG(metadata.st_mode)
        and metadata.st_nlink != 1
    ):
        raise EvidenceAuthorizationError(f"{field_name} must not have hard-link aliases.")
    if field_name == "authority directory" and not stat.S_ISDIR(metadata.st_mode):
        raise EvidenceAuthorizationError("Authority path must be a directory.")
    if metadata.st_uid != AUTHORITY_OWNER_UID or metadata.st_gid != group_gid:
        raise EvidenceAuthorizationError(
            f"{field_name} must be owned by root:{AUTHORITY_GROUP_NAME}."
        )
    if stat.S_IMODE(metadata.st_mode) != mode:
        raise EvidenceAuthorizationError(
            f"{field_name} must have mode {mode:04o}."
        )


def _validate_control_directory(path: Path, field_name: str) -> None:
    _reject_symlink_components(path)
    try:
        metadata = os.lstat(path)
    except OSError as exc:
        raise EvidenceAuthorizationError(f"{field_name} is unavailable.") from exc
    _validate_stat(
        metadata,
        mode=AUTHORITY_DIRECTORY_MODE,
        field_name="authority directory",
        group_gid=_expected_group_gid(),
    )


def _open_authority_directory() -> int:
    _validate_control_directory(AUTHORITY_DIRECTORY.parent, "Authority parent directory")
    _validate_control_directory(AUTHORITY_DIRECTORY, "Authority directory")
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    descriptor = -1
    try:
        descriptor = os.open(AUTHORITY_DIRECTORY, flags)
        metadata = os.fstat(descriptor)
        _validate_stat(
            metadata, mode=AUTHORITY_DIRECTORY_MODE,
            field_name="authority directory", group_gid=_expected_group_gid(),
        )
        return descriptor
    except EvidenceAuthorizationError:
        if descriptor >= 0:
            try:
                os.close(descriptor)
            except OSError:
                pass
        raise
    except OSError as exc:
        if descriptor >= 0:
            try:
                os.close(descriptor)
            except OSError:
                pass
        raise EvidenceAuthorizationError(
            "The protected authority directory is missing or unreadable; "
            "real-data execution remains hard-locked."
        ) from exc


def _read_secure_file(
    path: Path, *, field_name: str, max_bytes: int, mode: int = TRUST_FILE_MODE
) -> bytes:
    _reject_symlink_components(path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    descriptor = -1
    try:
        descriptor = os.open(path, flags)
        metadata = os.fstat(descriptor)
        _validate_stat(
            metadata, mode=mode, field_name=field_name,
            group_gid=_expected_group_gid(),
        )
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(descriptor, min(64 * 1024, max_bytes + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > max_bytes:
                raise EvidenceAuthorizationError(f"{field_name} exceeds its size limit.")
        return b"".join(chunks)
    except EvidenceAuthorizationError:
        raise
    except OSError as exc:
        raise EvidenceAuthorizationError(
            f"{field_name} is missing, unreadable, or not a regular no-follow file."
        ) from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def check_emergency_stop() -> None:
    """STOP is checked before every sensitive checkpoint; any present latch denies."""
    directory_fd = _open_authority_directory()
    os.close(directory_fd)
    latch = AUTHORITY_DIRECTORY / STOP_LATCH
    try:
        os.lstat(latch)
    except FileNotFoundError:
        return
    except OSError as exc:
        raise EvidenceAuthorizationError(
            "Emergency STOP state is unreadable or ambiguous; execution is denied."
        ) from exc
    raise EvidenceAuthorizationError(
        "Emergency STOP is asserted; all TOWNS runner activity is denied."
    )


def _decode_base64(value: object, field_name: str) -> bytes:
    if not isinstance(value, str) or not value:
        raise EvidenceAuthorizationError(f"{field_name} must be base64 text.")
    try:
        return base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise EvidenceAuthorizationError(f"{field_name} is malformed base64.") from exc


def _dsse_pae(payload_type: str, payload: bytes) -> bytes:
    payload_type_bytes = payload_type.encode("utf-8")
    return (
        b"DSSEv1 "
        + str(len(payload_type_bytes)).encode("ascii")
        + b" "
        + payload_type_bytes
        + b" "
        + str(len(payload)).encode("ascii")
        + b" "
        + payload
    )


def _decode_envelope(
    raw: bytes, *, field_name: str
) -> tuple[str, bytes, str, bytes, dict[str, object]]:
    envelope = _json_object(raw, field_name)
    if set(envelope) != {"payloadType", "payload", "signatures"}:
        raise EvidenceAuthorizationError(f"{field_name} has unexpected DSSE fields.")
    payload_type = envelope.get("payloadType")
    signatures = envelope.get("signatures")
    if not isinstance(payload_type, str) or not payload_type:
        raise EvidenceAuthorizationError(f"{field_name}.payloadType is missing.")
    if not isinstance(signatures, list) or len(signatures) != 1:
        raise EvidenceAuthorizationError(
            f"{field_name} must contain exactly one root signature."
        )
    signature_item = signatures[0]
    if not isinstance(signature_item, dict) or set(signature_item) != {"keyid", "sig"}:
        raise EvidenceAuthorizationError(f"{field_name} signature is malformed.")
    key_id = signature_item.get("keyid")
    if not isinstance(key_id, str) or not key_id:
        raise EvidenceAuthorizationError(f"{field_name} signature keyid is missing.")
    payload = _decode_base64(envelope.get("payload"), f"{field_name}.payload")
    signature = _decode_base64(signature_item.get("sig"), f"{field_name}.signature")
    payload_object = _json_object(payload, f"{field_name} payload")
    return payload_type, payload, key_id, signature, payload_object


def _verify_envelope(
    raw: bytes,
    *,
    field_name: str,
    expected_type: str,
    public_key: Ed25519PublicKey,
    expected_key_id: str,
) -> tuple[bytes, dict[str, object]]:
    payload_type, payload, key_id, signature, payload_object = _decode_envelope(
        raw, field_name=field_name,
    )
    if payload_type != expected_type:
        raise EvidenceAuthorizationError(f"{field_name} has the wrong DSSE payload type.")
    if key_id != expected_key_id:
        raise EvidenceAuthorizationError(f"{field_name} was signed by an untrusted key.")
    try:
        public_key.verify(signature, _dsse_pae(payload_type, payload))
    except InvalidSignature as exc:
        raise EvidenceAuthorizationError(f"{field_name} signature verification failed.") from exc
    return payload, payload_object


def _parse_pin() -> dict[str, object]:
    # The pin is deliberately outside the authority directory and checkout.
    _validate_control_directory(OUT_OF_BAND_PIN.parent, "Out-of-band pin directory")
    pin = _json_object(
        _read_secure_file(OUT_OF_BAND_PIN, field_name="out-of-band root pin",
                          max_bytes=16 * 1024),
        "out-of-band root pin",
    )
    if set(pin) != {
        "schema_version", "repository", "root_fingerprint_sha256",
        "pinned_trust_epoch", "pinned_metadata_version",
    }:
        raise EvidenceAuthorizationError("Out-of-band root pin has unexpected fields.")
    pin_schema_version = pin.get("schema_version")
    if (
        isinstance(pin_schema_version, bool)
        or not isinstance(pin_schema_version, int)
        or pin_schema_version != 1
        or pin.get("repository") != REPOSITORY
    ):
        raise EvidenceAuthorizationError("Out-of-band root pin has the wrong schema or repository.")
    fingerprint = pin.get("root_fingerprint_sha256")
    if not isinstance(fingerprint, str) or SHA256_RE.fullmatch(fingerprint) is None:
        raise EvidenceAuthorizationError("Pinned root fingerprint is malformed.")
    epoch = pin.get("pinned_trust_epoch")
    version = pin.get("pinned_metadata_version")
    if isinstance(epoch, bool) or not isinstance(epoch, int) or epoch < 1:
        raise EvidenceAuthorizationError("Pinned minimum trust epoch must be a positive integer.")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise EvidenceAuthorizationError(
            "Pinned minimum metadata version must be a positive integer."
        )
    return pin


def _validate_time_window(
    payload: dict[str, object], *, now: datetime, label: str, max_lifetime: timedelta
) -> datetime:
    issued = _parse_utc(payload.get("issued_at_utc"), f"{label}.issued_at_utc")
    expires = _parse_utc(payload.get("expires_at_utc"), f"{label}.expires_at_utc")
    if issued > now + CLOCK_SKEW:
        raise EvidenceAuthorizationError(f"{label} was issued in the future.")
    if expires <= now or expires <= issued or expires - issued > max_lifetime:
        raise EvidenceAuthorizationError(f"{label} is expired or has an excessive lifetime.")
    return expires


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise EvidenceAuthorizationError(f"{field_name} must be a lowercase SHA-256 digest.")
    return value


def _current_runner_commit(repo_root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD^{commit}"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise EvidenceAuthorizationError(
            "Cannot establish the exact checked-out runner commit."
        ) from exc
    commit = result.stdout.strip().lower()
    if GIT_SHA_RE.fullmatch(commit) is None:
        raise EvidenceAuthorizationError("The checked-out runner commit SHA is malformed.")
    return commit


def _validate_common_statement(
    payload: dict[str, object], *, field_name: str, key_id: str, trust_epoch: int,
    statement_type: str,
) -> None:
    schema_version = payload.get("schema_version")
    if (
        isinstance(schema_version, bool)
        or not isinstance(schema_version, int)
        or schema_version != 1
    ):
        raise EvidenceAuthorizationError(f"{field_name} schema_version is unsupported.")
    statement_epoch = payload.get("trust_epoch")
    if isinstance(statement_epoch, bool) or not isinstance(statement_epoch, int):
        raise EvidenceAuthorizationError(f"{field_name} trust_epoch must be an integer.")
    if payload.get("statement_type") != statement_type:
        raise EvidenceAuthorizationError(f"{field_name} statement_type is invalid.")
    if payload.get("issuer") != key_id or statement_epoch != trust_epoch:
        raise EvidenceAuthorizationError(f"{field_name} issuer or trust epoch is invalid.")
    if payload.get("repository") != REPOSITORY:
        raise EvidenceAuthorizationError(f"{field_name} repository scope is invalid.")


def _load_verified_authority(
) -> tuple[Ed25519PublicKey, str, int, dict[str, object], datetime]:
    check_emergency_stop()
    pin = _parse_pin()
    root_raw = _read_secure_file(
        AUTHORITY_DIRECTORY / ROOT_ENVELOPE,
        field_name="root metadata envelope", max_bytes=MAX_TRUST_FILE_BYTES,
    )
    root_type, root_payload_bytes, root_signature_key_id, root_signature, root_payload = (
        _decode_envelope(root_raw, field_name="root metadata envelope")
    )
    if root_type != ROOT_PAYLOAD_TYPE:
        raise EvidenceAuthorizationError("Root metadata has the wrong DSSE payload type.")
    public_key_bytes = _decode_base64(
        root_payload.get("public_key_b64"), "root.public_key_b64",
    )
    if len(public_key_bytes) != 32:
        raise EvidenceAuthorizationError("The Ed25519 root public key must be 32 bytes.")
    fingerprint = hashlib.sha256(public_key_bytes).hexdigest()
    if fingerprint != pin["root_fingerprint_sha256"]:
        raise EvidenceAuthorizationError("The root key does not match the out-of-band pin.")
    key_id = f"sha256:{fingerprint}"
    if root_signature_key_id != key_id:
        raise EvidenceAuthorizationError("Root metadata signature keyid is not pinned.")
    public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
    try:
        public_key.verify(root_signature, _dsse_pae(root_type, root_payload_bytes))
    except InvalidSignature as exc:
        raise EvidenceAuthorizationError("Root metadata signature verification failed.") from exc

    if set(root_payload) != {
        "schema_version", "repository", "issuer", "key_id", "public_key_b64",
        "trust_epoch", "version", "revoked_key_ids", "issued_at_utc", "expires_at_utc",
    }:
        raise EvidenceAuthorizationError("Root metadata has unexpected fields.")
    root_schema_version = root_payload.get("schema_version")
    if (
        isinstance(root_schema_version, bool)
        or not isinstance(root_schema_version, int)
        or root_schema_version != 1
        or root_payload.get("repository") != REPOSITORY
        or root_payload.get("issuer") != "owner"
        or root_payload.get("key_id") != key_id
    ):
        raise EvidenceAuthorizationError("Root metadata identity is invalid.")
    trust_epoch = root_payload.get("trust_epoch")
    version = root_payload.get("version")
    if (
        isinstance(trust_epoch, bool) or not isinstance(trust_epoch, int)
        or trust_epoch < 1 or trust_epoch != pin["pinned_trust_epoch"]
    ):
        raise EvidenceAuthorizationError("Trust epoch is missing, stale, or not pinned.")
    if (
        isinstance(version, bool) or not isinstance(version, int)
        or version < 1 or version != pin["pinned_metadata_version"]
    ):
        raise EvidenceAuthorizationError("Root metadata version is stale or not pinned.")
    revoked = root_payload.get("revoked_key_ids")
    if (
        not isinstance(revoked, list)
        or any(
            not isinstance(value, str)
            or not value.startswith("sha256:")
            or SHA256_RE.fullmatch(value.removeprefix("sha256:")) is None
            for value in revoked
        )
        or len(set(revoked)) != len(revoked)
        or key_id in revoked
    ):
        raise EvidenceAuthorizationError(
            "Root signer is revoked or revocation metadata is invalid."
        )
    now = _utc_now()
    root_expiry = _validate_time_window(
        root_payload, now=now, label="root metadata", max_lifetime=MAX_ROOT_LIFETIME,
    )
    check_emergency_stop()
    return public_key, key_id, trust_epoch, root_payload, root_expiry


def _verify_readiness_statement(
    readiness: dict[str, object],
    *,
    key_id: str,
    trust_epoch: int,
    now: datetime,
    start: datetime,
    end: datetime,
) -> tuple[str, datetime]:
    """Validate exact signed #94 and cohort readiness scope."""
    expected_fields = {
        "schema_version", "statement_type", "issuer", "trust_epoch", "repository",
        "issue_94", "cohort_decision", "interval", "cohort_manifest_sha256",
        "evidence_sha256", "issued_at_utc", "expires_at_utc",
    }
    if set(readiness) != expected_fields:
        raise EvidenceAuthorizationError("Data-readiness attestation has unexpected fields.")
    _validate_common_statement(
        readiness,
        field_name="data-readiness attestation",
        key_id=key_id,
        trust_epoch=trust_epoch,
        statement_type="data-readiness",
    )
    expires = _validate_time_window(
        readiness,
        now=now,
        label="data-readiness attestation",
        max_lifetime=MAX_READINESS_LIFETIME,
    )
    issue = readiness.get("issue_94")
    decision = readiness.get("cohort_decision")
    interval = readiness.get("interval")
    if isinstance(issue, dict) and set(issue) != {
        "number", "status", "decision_reference",
    }:
        raise EvidenceAuthorizationError("Signed issue #94 decision has unexpected fields.")
    if isinstance(decision, dict) and set(decision) != {
        "issue_number", "status", "reference", "population_id",
    }:
        raise EvidenceAuthorizationError("Signed cohort decision has unexpected fields.")
    if isinstance(interval, dict) and set(interval) != {"start_utc", "end_utc"}:
        raise EvidenceAuthorizationError("Signed data-readiness interval has unexpected fields.")

    issue_number = issue.get("number") if isinstance(issue, dict) else None
    if (
        not isinstance(issue, dict)
        or isinstance(issue_number, bool)
        or not isinstance(issue_number, int)
        or issue_number != 94
        or issue.get("status") != "ACCEPTED"
        or not isinstance(issue.get("decision_reference"), str)
        or not issue["decision_reference"].strip()
    ):
        raise EvidenceAuthorizationError(
            "Signed data-readiness statement does not accept issue #94."
        )
    decision_issue = decision.get("issue_number") if isinstance(decision, dict) else None
    if (
        not isinstance(decision, dict)
        or isinstance(decision_issue, bool)
        or not isinstance(decision_issue, int)
        or decision_issue != 94
        or decision.get("status") != "APPROVED"
        or not isinstance(decision.get("reference"), str)
        or not decision["reference"].strip()
        or not isinstance(decision.get("population_id"), str)
        or not decision["population_id"].strip()
    ):
        raise EvidenceAuthorizationError("Signed cohort decision is missing or unapproved.")
    if not isinstance(interval, dict):
        raise EvidenceAuthorizationError("Signed data-readiness interval is missing.")
    readiness_start = _parse_utc(
        interval.get("start_utc"), "readiness.interval.start_utc",
    )
    readiness_end = _parse_utc(
        interval.get("end_utc"), "readiness.interval.end_utc",
    )
    if readiness_start != start or readiness_end != end:
        raise EvidenceAuthorizationError("Data-readiness interval does not match this run.")
    cohort_digest = _require_sha256(
        readiness.get("cohort_manifest_sha256"),
        "data-readiness.cohort_manifest_sha256",
    )
    _require_sha256(
        readiness.get("evidence_sha256"),
        "data-readiness.evidence_sha256",
    )
    return cohort_digest, expires


def _verify_task_statement(
    task: dict[str, object],
    task_bytes: bytes,
    *,
    key_id: str,
    trust_epoch: int,
    now: datetime,
    case_id: str,
    runner_commit: str,
    start: datetime,
    end: datetime,
    max_symbols: int,
    cohort_digest: str,
) -> tuple[str, str, datetime, str, str]:
    """Validate a one-run statement bound to exact runner and manifest scope."""
    expected_fields = {
        "schema_version", "statement_type", "issuer", "trust_epoch", "repository",
        "issue_number", "case_id", "runner_commit_sha", "cohort_manifest_sha256",
        "forecast_manifest_sha256", "start_utc", "end_utc", "max_symbols",
        "audience", "permitted_operation", "nonce_ledger_head_sha256", "nonce",
        "issued_at_utc", "expires_at_utc",
    }
    if set(task) != expected_fields:
        raise EvidenceAuthorizationError("Task authorization attestation has unexpected fields.")
    _validate_common_statement(
        task,
        field_name="task authorization attestation",
        key_id=key_id,
        trust_epoch=trust_epoch,
        statement_type="task-authorization",
    )
    expires = _validate_time_window(
        task,
        now=now,
        label="task authorization attestation",
        max_lifetime=MAX_TASK_LIFETIME,
    )
    task_issue = task.get("issue_number")
    task_max_symbols = task.get("max_symbols")
    if (
        isinstance(task_issue, bool)
        or not isinstance(task_issue, int)
        or task_issue != 376
        or isinstance(task_max_symbols, bool)
        or not isinstance(task_max_symbols, int)
        or task_max_symbols != max_symbols
        or task.get("case_id") != case_id
        or task.get("runner_commit_sha") != runner_commit
        or task.get("audience") != AUDIENCE
        or task.get("permitted_operation") != PERMITTED_OPERATION
        or task.get("start_utc") != _format_utc(start)
        or task.get("end_utc") != _format_utc(end)
    ):
        raise EvidenceAuthorizationError("Task authorization is bound to a different run scope.")
    task_cohort_digest = _require_sha256(
        task.get("cohort_manifest_sha256"),
        "task.cohort_manifest_sha256",
    )
    forecast_digest = _require_sha256(
        task.get("forecast_manifest_sha256"),
        "task.forecast_manifest_sha256",
    )
    if task_cohort_digest != cohort_digest:
        raise EvidenceAuthorizationError(
            "Data-readiness and task authorization name different cohort manifests."
        )
    nonce = task.get("nonce")
    if not isinstance(nonce, str):
        raise EvidenceAuthorizationError("Task authorization nonce is missing.")
    try:
        parsed_nonce = uuid.UUID(nonce)
    except ValueError as exc:
        raise EvidenceAuthorizationError("Task authorization nonce is not a UUID.") from exc
    if parsed_nonce.version != 4 or str(parsed_nonce) != nonce:
        raise EvidenceAuthorizationError("Task authorization nonce must be a canonical UUIDv4.")
    ledger_head = _require_sha256(
        task.get("nonce_ledger_head_sha256"),
        "task.nonce_ledger_head_sha256",
    )
    task_sha = hashlib.sha256(task_bytes).hexdigest()
    return forecast_digest, nonce, expires, ledger_head, task_sha


def begin_evidence_authorization(
    *,
    repo_root: Path,
    case_id: str,
    start_utc: datetime,
    end_utc: datetime,
    max_symbols: int,
) -> AuthorizationContext:
    """Verify STOP, pinned root and both signatures before any manifest is read."""
    check_emergency_stop()
    start = _parse_utc(_format_utc(start_utc), "requested start_utc")
    end = _parse_utc(_format_utc(end_utc), "requested end_utc")
    if start >= end:
        raise EvidenceAuthorizationError("Requested authorization interval is invalid.")
    if not isinstance(case_id, str) or not case_id:
        raise EvidenceAuthorizationError("Requested case identifier is missing.")
    if (
        isinstance(max_symbols, bool)
        or not isinstance(max_symbols, int)
        or not 1 <= max_symbols <= 250
    ):
        raise EvidenceAuthorizationError("Requested max_symbols is outside the supported range.")

    public_key, key_id, trust_epoch, _root, root_expiry = _load_verified_authority()
    readiness_raw = _read_secure_file(
        AUTHORITY_DIRECTORY / READINESS_ENVELOPE,
        field_name="data-readiness attestation",
        max_bytes=MAX_TRUST_FILE_BYTES,
    )
    task_raw = _read_secure_file(
        AUTHORITY_DIRECTORY / TASK_ENVELOPE,
        field_name="task authorization attestation",
        max_bytes=MAX_TRUST_FILE_BYTES,
    )
    _readiness_bytes, readiness = _verify_envelope(
        readiness_raw,
        field_name="data-readiness attestation",
        expected_type=READINESS_PAYLOAD_TYPE,
        public_key=public_key,
        expected_key_id=key_id,
    )
    task_bytes, task = _verify_envelope(
        task_raw,
        field_name="task authorization attestation",
        expected_type=TASK_PAYLOAD_TYPE,
        public_key=public_key,
        expected_key_id=key_id,
    )
    now = _utc_now()
    cohort_digest, readiness_expiry = _verify_readiness_statement(
        readiness,
        key_id=key_id,
        trust_epoch=trust_epoch,
        now=now,
        start=start,
        end=end,
    )
    runner_commit = _current_runner_commit(repo_root)
    (
        forecast_digest,
        nonce,
        task_expiry,
        ledger_head,
        task_sha,
    ) = _verify_task_statement(
        task,
        task_bytes,
        key_id=key_id,
        trust_epoch=trust_epoch,
        now=now,
        case_id=case_id,
        runner_commit=runner_commit,
        start=start,
        end=end,
        max_symbols=max_symbols,
        cohort_digest=cohort_digest,
    )
    check_emergency_stop()
    return AuthorizationContext(
        _marker=_CONTEXT_MARKER,
        root_key_id=key_id,
        trust_epoch=trust_epoch,
        nonce=nonce,
        cohort_manifest_sha256=cohort_digest,
        forecast_manifest_sha256=forecast_digest,
        start_utc=start,
        end_utc=end,
        max_symbols=max_symbols,
        repo_root=repo_root.resolve(),
        expires_at_utc=min(task_expiry, readiness_expiry, root_expiry),
        expected_nonce_ledger_head_sha256=ledger_head,
        authorization_sha256=task_sha,
    )


def _require_context(context: AuthorizationContext | None) -> AuthorizationContext:
    if not isinstance(context, AuthorizationContext) or context._marker is not _CONTEXT_MARKER:
        raise EvidenceAuthorizationError(
            "A verified signed authorization context is required; "
            "real-data execution remains hard-locked."
        )
    check_emergency_stop()
    if context.expires_at_utc <= _utc_now():
        raise EvidenceAuthorizationError(
            "Signed authorization expired before manifest verification."
        )
    return context


def require_manifest_read_authorization(
    context: AuthorizationContext | None,
    path: Path,
) -> None:
    """Require a verified permit and a real manifest path under data/research."""
    verified = _require_context(context)
    candidate = path if path.is_absolute() else verified.repo_root / path
    _reject_symlink_components(candidate)
    research_root = verified.repo_root / "data" / "research"
    _reject_symlink_components(research_root)
    try:
        resolved_root = research_root.resolve(strict=True)
        resolved_path = candidate.resolve(strict=True)
        resolved_path.relative_to(resolved_root)
        metadata = os.lstat(candidate)
    except (OSError, ValueError) as exc:
        raise EvidenceAuthorizationError(
            "Authorized manifests must be existing files under data/research."
        ) from exc
    if not stat.S_ISREG(metadata.st_mode):
        raise EvidenceAuthorizationError("Authorized manifest must be a regular file.")


def _has_append_only_flag(descriptor: int) -> bool:
    if not sys_platform_linux():
        return False
    flags = array.array("l", [0])
    try:
        fcntl.ioctl(descriptor, FS_IOC_GETFLAGS, flags, True)
    except OSError:
        return False
    return bool(flags[0] & FS_APPEND_FL)


def sys_platform_linux() -> bool:
    return os.name == "posix" and Path("/proc/sys/kernel/ostype").exists()


def _parse_nonce_ledger(raw: bytes, *, trust_epoch: int) -> tuple[set[str], str]:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise EvidenceAuthorizationError("Nonce ledger is not valid UTF-8.") from exc
    consumed: set[str] = set()
    previous = ZERO_HASH
    previous_epoch = 0
    previous_claimed_at: datetime | None = None
    now = _utc_now()
    for index, line in enumerate(text.splitlines()):
        if not line:
            raise EvidenceAuthorizationError("Nonce ledger contains an empty record.")
        record = _json_object(line.encode("utf-8"), f"nonce ledger record {index}")
        expected_fields = {
            "schema_version", "nonce", "authorization_sha256", "trust_epoch",
            "claimed_at_utc", "previous_sha256", "record_sha256",
        }
        record_schema_version = record.get("schema_version")
        if (
            set(record) != expected_fields
            or isinstance(record_schema_version, bool)
            or not isinstance(record_schema_version, int)
            or record_schema_version != 1
        ):
            raise EvidenceAuthorizationError("Nonce ledger contains an unknown record schema.")
        nonce = record.get("nonce")
        if not isinstance(nonce, str):
            raise EvidenceAuthorizationError("Nonce ledger contains an invalid nonce.")
        try:
            parsed_nonce = uuid.UUID(nonce)
        except ValueError as exc:
            raise EvidenceAuthorizationError("Nonce ledger contains a malformed nonce.") from exc
        if parsed_nonce.version != 4 or str(parsed_nonce) != nonce or nonce in consumed:
            raise EvidenceAuthorizationError("Nonce ledger contains a duplicate or invalid nonce.")
        _require_sha256(record.get("authorization_sha256"), "nonce.authorization_sha256")
        if record.get("previous_sha256") != previous:
            raise EvidenceAuthorizationError("Nonce ledger hash chain is broken or rolled back.")
        epoch = record.get("trust_epoch")
        if isinstance(epoch, bool) or not isinstance(epoch, int) or not 1 <= epoch <= trust_epoch:
            raise EvidenceAuthorizationError(
                "Nonce ledger trust epoch is invalid or from the future."
            )
        if epoch < previous_epoch:
            raise EvidenceAuthorizationError("Nonce ledger trust epoch moved backwards.")
        previous_epoch = epoch

        claimed_at = _parse_utc(record.get("claimed_at_utc"), "nonce.claimed_at_utc")
        if claimed_at > now + CLOCK_SKEW:
            raise EvidenceAuthorizationError("Nonce ledger claim timestamp is in the future.")
        if previous_claimed_at is not None and claimed_at < previous_claimed_at:
            raise EvidenceAuthorizationError("Nonce ledger claim timestamps moved backwards.")
        previous_claimed_at = claimed_at
        claimed_hash = _require_sha256(record.get("record_sha256"), "nonce.record_sha256")
        unsigned = {key: value for key, value in record.items() if key != "record_sha256"}
        actual_hash = hashlib.sha256(_canonical_json(unsigned)).hexdigest()
        if claimed_hash != actual_hash:
            raise EvidenceAuthorizationError("Nonce ledger record digest is invalid.")
        consumed.add(nonce)
        previous = claimed_hash
    return consumed, previous


def _claim_nonce(context: AuthorizationContext) -> None:
    check_emergency_stop()
    group_gid = _expected_group_gid()
    ledger_path = AUTHORITY_DIRECTORY / NONCE_LEDGER
    _reject_symlink_components(ledger_path)
    flags = os.O_RDWR | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    descriptor = -1
    try:
        descriptor = os.open(ledger_path, flags)
        metadata = os.fstat(descriptor)
        _validate_stat(
            metadata, mode=NONCE_LEDGER_MODE, field_name="nonce ledger",
            group_gid=group_gid,
        )
        if not _has_append_only_flag(descriptor):
            raise EvidenceAuthorizationError(
                "Nonce ledger lacks the required filesystem append-only protection."
            )
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        os.lseek(descriptor, 0, os.SEEK_SET)
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(descriptor, min(64 * 1024, MAX_NONCE_LEDGER_BYTES + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > MAX_NONCE_LEDGER_BYTES:
                raise EvidenceAuthorizationError("Nonce ledger exceeds its size limit.")
        consumed, previous_hash = _parse_nonce_ledger(
            b"".join(chunks), trust_epoch=context.trust_epoch,
        )
        if previous_hash != context.expected_nonce_ledger_head_sha256:
            raise EvidenceAuthorizationError(
                "Nonce ledger checkpoint differs from the signed task authorization; "
                "rollback or stale ledger state is possible."
            )
        if context.nonce in consumed:
            raise EvidenceAuthorizationError(
                "This one-shot task authorization nonce was already used."
            )
        unsigned: dict[str, object] = {
            "schema_version": 1,
            "nonce": context.nonce,
            "authorization_sha256": context.authorization_sha256,
            "trust_epoch": context.trust_epoch,
            "claimed_at_utc": _format_utc(_utc_now()),
            "previous_sha256": previous_hash,
        }
        record = dict(unsigned)
        record["record_sha256"] = hashlib.sha256(_canonical_json(unsigned)).hexdigest()
        payload = _canonical_json(record) + b"\n"
        written = 0
        while written < len(payload):
            count = os.write(descriptor, payload[written:])
            if count <= 0:
                raise EvidenceAuthorizationError("Nonce ledger append did not complete.")
            written += count
        os.fsync(descriptor)
    except EvidenceAuthorizationError:
        raise
    except OSError as exc:
        raise EvidenceAuthorizationError(
            "Nonce ledger is absent, corrupt, unreadable, or not durably writable."
        ) from exc
    finally:
        if descriptor >= 0:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
            except OSError:
                pass
            os.close(descriptor)
    check_emergency_stop()


def finalize_evidence_authorization(
    context: AuthorizationContext,
    *,
    cohort_manifest_sha256: str,
    forecast_manifest_sha256: str,
) -> AuthorizationPermit:
    """Compare both manifest digests, consume the nonce, then issue a run permit."""
    verified = _require_context(context)
    if cohort_manifest_sha256 != verified.cohort_manifest_sha256:
        raise EvidenceAuthorizationError("Cohort manifest digest differs from signed readiness.")
    if forecast_manifest_sha256 != verified.forecast_manifest_sha256:
        raise EvidenceAuthorizationError(
            "Forecast manifest digest differs from task authorization."
        )
    _claim_nonce(verified)
    check_emergency_stop()
    return AuthorizationPermit(
        _marker=_PERMIT_MARKER,
        context=verified,
        consumed_at_utc=_utc_now(),
    )


def bind_authorized_run_scope(
    permit: AuthorizationPermit,
    *,
    instrument_keys: Sequence[str],
    fetch_start_utc: datetime,
    fetch_end_utc: datetime,
) -> AuthorizationPermit:
    """Narrow a consumed permit to one validated cohort and fetch window."""
    if not isinstance(permit, AuthorizationPermit) or permit._marker is not _PERMIT_MARKER:
        raise EvidenceAuthorizationError("A consumed one-shot authorization is required.")
    context = _require_context(permit.context)
    if (
        not instrument_keys
        or any(not isinstance(key, str) or not key.strip() for key in instrument_keys)
    ):
        raise EvidenceAuthorizationError("Validated cohort identities are malformed or empty.")
    keys = frozenset(instrument_keys)
    if len(keys) != len(instrument_keys) or len(keys) > context.max_symbols:
        raise EvidenceAuthorizationError(
            "Validated cohort identities are duplicate or over the signed symbol limit."
        )
    fetch_start = _parse_utc(_format_utc(fetch_start_utc), "fetch_start_utc")
    fetch_end = _parse_utc(_format_utc(fetch_end_utc), "fetch_end_utc")
    if (
        fetch_start >= fetch_end
        or fetch_start > context.start_utc
        or fetch_end < context.end_utc
    ):
        raise EvidenceAuthorizationError(
            "Derived public-candle fetch interval does not contain the signed feature interval."
        )
    with _BOUND_AUTHORIZATIONS_LOCK:
        if permit.context.authorization_sha256 in _BOUND_AUTHORIZATIONS:
            raise EvidenceAuthorizationError(
                "This consumed permit is already bound to a run scope."
            )
        _BOUND_AUTHORIZATIONS.add(permit.context.authorization_sha256)
    return AuthorizationPermit(
        _marker=_PERMIT_MARKER,
        context=context,
        consumed_at_utc=permit.consumed_at_utc,
        allowed_instrument_keys=keys,
        fetch_start_utc=fetch_start,
        fetch_end_utc=fetch_end,
    )


def require_run_permit(
    permit: AuthorizationPermit | None,
    *,
    instrument_keys: Sequence[str] | None = None,
    fetch_start_utc: datetime | None = None,
    fetch_end_utc: datetime | None = None,
) -> None:
    """Recheck STOP, expiry and the exact bound cohort/fetch scope."""
    if not isinstance(permit, AuthorizationPermit) or permit._marker is not _PERMIT_MARKER:
        raise EvidenceAuthorizationError(
            "A consumed one-shot authorization is required; "
            "real-data execution remains hard-locked."
        )
    context = _require_context(permit.context)
    if (
        permit.allowed_instrument_keys is None
        or permit.fetch_start_utc is None
        or permit.fetch_end_utc is None
    ):
        raise EvidenceAuthorizationError(
            "The consumed permit is not bound to a validated cohort and fetch interval."
        )
    if instrument_keys is not None:
        if (
            any(not isinstance(key, str) or not key.strip() for key in instrument_keys)
            or len(instrument_keys) != len(set(instrument_keys))
            or frozenset(instrument_keys) != permit.allowed_instrument_keys
        ):
            raise EvidenceAuthorizationError(
                "Candle fetch identities differ from the signed cohort scope."
            )
    if fetch_start_utc is not None and _parse_utc(
        _format_utc(fetch_start_utc), "fetch_start_utc"
    ) != permit.fetch_start_utc:
        raise EvidenceAuthorizationError("Candle fetch start differs from the signed run scope.")
    if fetch_end_utc is not None and _parse_utc(
        _format_utc(fetch_end_utc), "fetch_end_utc"
    ) != permit.fetch_end_utc:
        raise EvidenceAuthorizationError("Candle fetch end differs from the signed run scope.")
    if context.expires_at_utc <= _utc_now():
        raise EvidenceAuthorizationError("The one-shot authorization expired during the run.")
    check_emergency_stop()
