"""Point-in-time corporate-action catalogue and fail-closed window checks.

The catalogue is a versioned, explicitly covered set of exchange/instrument
corporate-action records. An empty event list is not proof that no action
occurred: a window is eligible only when a fresh, complete coverage record
explicitly spans that exact instrument and time interval.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import cast
from urllib.parse import urlparse

from .foundation import Instrument

_SCHEMA_VERSION = 1
_ACTION_TYPE_PATTERN = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")


class CorporateActionCatalogueError(ValueError):
    """Raised when a corporate-action catalogue is malformed or unsupported."""

    def __init__(self, message: str, *, reason: str = "invalid_catalogue") -> None:
        super().__init__(message)
        self.reason = reason


def instrument_identity(instrument: Instrument) -> str:
    """Return the stable exchange/market/product/symbol identity for an instrument."""
    return "|".join((
        instrument.exchange_id.strip().lower(),
        instrument.market_type.strip().lower(),
        instrument.product_type.strip().lower(),
        instrument.symbol.strip().upper(),
    ))


def _aware_utc(value: datetime, name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise CorporateActionCatalogueError(f"{name} must be timezone-aware.")
    return value.astimezone(UTC)


def _parse_datetime(value: object, name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise CorporateActionCatalogueError(f"{name} must be a non-empty ISO-8601 string.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise CorporateActionCatalogueError(f"{name} is not a valid ISO-8601 timestamp.") from exc
    return _aware_utc(parsed, name)


def _parse_decimal(value: object, name: str) -> Decimal:
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise CorporateActionCatalogueError(f"{name} must be a valid decimal.") from exc
    if not parsed.is_finite() or parsed <= 0:
        raise CorporateActionCatalogueError(f"{name} must be finite and positive.")
    return parsed


def _required_text(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CorporateActionCatalogueError(f"{name} must be a non-empty string.")
    return value.strip()


def _official_source_url(
    value: object,
    name: str = "source_url",
    *,
    exchange_id: str | None = None,
) -> str:
    url = _required_text(value, name)
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not hostname:
        raise CorporateActionCatalogueError(f"{name} must be an absolute HTTPS URL.")
    if exchange_id is not None and exchange_id.strip().lower() == "binance":
        official_hosts = ("binance.com", "binance.info")
        if not any(
            hostname == domain or hostname.endswith(f".{domain}")
            for domain in official_hosts
        ):
            raise CorporateActionCatalogueError(
                f"{name} for Binance instruments must use an official Binance domain."
            )
    return url


def _mapping(value: object, name: str) -> Mapping[str, object]:
    if not isinstance(value, dict):
        raise CorporateActionCatalogueError(f"{name} must be a JSON object.")
    return cast(Mapping[str, object], value)


def _sequence(value: object, name: str) -> list[object]:
    if not isinstance(value, list):
        raise CorporateActionCatalogueError(f"{name} must be a JSON array.")
    return cast(list[object], value)


@dataclass(frozen=True, slots=True)
class CorporateActionEvent:
    """One verified action boundary; announcement and effective times are separate."""

    event_id: str
    exchange_id: str
    market_type: str
    product_type: str
    symbol: str
    action_type: str
    effective_at: datetime
    retrieved_at: datetime
    verified_at: datetime
    source_url: str
    announced_at: datetime | None = None
    price_adjustment_factor: Decimal | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "event_id", _required_text(self.event_id, "event_id"))
        object.__setattr__(self, "exchange_id", _required_text(
            self.exchange_id, "event.exchange_id"
        ).lower())
        object.__setattr__(self, "market_type", _required_text(
            self.market_type, "event.market_type"
        ).lower())
        object.__setattr__(self, "product_type", _required_text(
            self.product_type, "event.product_type"
        ).lower())
        object.__setattr__(self, "symbol", _required_text(
            self.symbol, "event.symbol"
        ).upper())
        action_type = _required_text(self.action_type, "action_type").lower()
        if _ACTION_TYPE_PATTERN.fullmatch(action_type) is None:
            raise CorporateActionCatalogueError("action_type has an invalid identifier.")
        object.__setattr__(self, "action_type", action_type)
        object.__setattr__(self, "effective_at", _aware_utc(self.effective_at, "effective_at"))
        object.__setattr__(self, "retrieved_at", _aware_utc(self.retrieved_at, "retrieved_at"))
        object.__setattr__(self, "verified_at", _aware_utc(self.verified_at, "verified_at"))
        if self.retrieved_at > self.verified_at:
            raise CorporateActionCatalogueError(
                "event retrieved_at cannot be later than verified_at."
            )
        if self.announced_at is not None:
            object.__setattr__(
                self, "announced_at", _aware_utc(self.announced_at, "announced_at")
            )
        if self.price_adjustment_factor is not None:
            factor = _parse_decimal(
                self.price_adjustment_factor, "price_adjustment_factor"
            )
            object.__setattr__(self, "price_adjustment_factor", factor)
        elif action_type in {"stock_split", "reverse_split"}:
            raise CorporateActionCatalogueError(
                "Stock split events require a verified price_adjustment_factor."
            )
        object.__setattr__(self, "source_url", _official_source_url(
            self.source_url, exchange_id=self.exchange_id
        ))

    @property
    def instrument_key(self) -> str:
        return "|".join((
            self.exchange_id,
            self.market_type,
            self.product_type,
            self.symbol,
        ))


@dataclass(frozen=True, slots=True)
class CorporateActionCoverage:
    """An explicit complete/incomplete source assertion for one instrument/time range."""

    exchange_id: str
    market_type: str
    product_type: str
    symbol: str
    coverage_start: datetime
    coverage_end: datetime
    complete: bool
    retrieved_at: datetime
    verified_at: datetime
    valid_until: datetime
    source_url: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "exchange_id", _required_text(
            self.exchange_id, "coverage.exchange_id"
        ).lower())
        object.__setattr__(self, "market_type", _required_text(
            self.market_type, "coverage.market_type"
        ).lower())
        object.__setattr__(self, "product_type", _required_text(
            self.product_type, "coverage.product_type"
        ).lower())
        object.__setattr__(self, "symbol", _required_text(
            self.symbol, "coverage.symbol"
        ).upper())
        for name in (
            "coverage_start",
            "coverage_end",
            "retrieved_at",
            "verified_at",
            "valid_until",
        ):
            object.__setattr__(self, name, _aware_utc(getattr(self, name), name))
        if self.coverage_end <= self.coverage_start:
            raise CorporateActionCatalogueError("coverage_end must be later than coverage_start.")
        if not isinstance(self.complete, bool):
            raise CorporateActionCatalogueError("coverage.complete must be boolean.")
        if self.retrieved_at > self.verified_at:
            raise CorporateActionCatalogueError(
                "coverage retrieved_at cannot be later than verified_at."
            )
        if self.valid_until <= self.verified_at:
            raise CorporateActionCatalogueError("coverage valid_until must follow verified_at.")
        object.__setattr__(self, "source_url", _official_source_url(
            self.source_url, exchange_id=self.exchange_id
        ))

    @property
    def instrument_key(self) -> str:
        return "|".join((
            self.exchange_id,
            self.market_type,
            self.product_type,
            self.symbol,
        ))

    def covers(self, start: datetime, end: datetime) -> bool:
        return self.coverage_start <= start and self.coverage_end >= end


@dataclass(frozen=True, slots=True)
class CorporateActionWindowAssessment:
    """Eligibility result for one feature-lookback or forward-outcome interval."""

    instrument_key: str
    start: datetime
    end: datetime
    eligible: bool
    reason: str | None = None
    event_id: str | None = None
    source_url: str | None = None


class CorporateActionWindowRejected(RuntimeError):
    """Raised when a window lacks verified coverage or crosses an action boundary."""

    def __init__(self, assessment: CorporateActionWindowAssessment) -> None:
        self.assessment = assessment
        super().__init__(
            "Corporate-action window rejected: "
            f"{assessment.reason or 'unknown'} for {assessment.instrument_key} "
            f"from {assessment.start.isoformat()} to {assessment.end.isoformat()}."
        )


@dataclass(frozen=True, slots=True)
class CorporateActionExclusionCount:
    stage: str
    instrument_key: str
    horizon: str
    reason: str
    count: int


class CorporateActionDiagnostics:
    """Thread-safe exclusion counters keyed by stage, identity, horizon and reason."""

    def __init__(self) -> None:
        self._counts: Counter[tuple[str, str, str, str]] = Counter()
        self._lock = threading.Lock()

    def record(
        self,
        *,
        stage: str,
        instrument_key: str,
        horizon: str,
        reason: str,
    ) -> None:
        key = (
            _required_text(stage, "diagnostic stage"),
            _required_text(instrument_key, "diagnostic instrument identity"),
            horizon.strip() or "unspecified",
            _required_text(reason, "diagnostic reason"),
        )
        with self._lock:
            self._counts[key] += 1

    def snapshot(self) -> tuple[CorporateActionExclusionCount, ...]:
        with self._lock:
            items = tuple(self._counts.items())
        return tuple(
            CorporateActionExclusionCount(
                stage=key[0],
                instrument_key=key[1],
                horizon=key[2],
                reason=key[3],
                count=count,
            )
            for key, count in sorted(items)
        )

    def reset(self) -> None:
        with self._lock:
            self._counts.clear()

    def to_payload(self) -> dict[str, object]:
        """Return JSON-safe counts grouped by stage, instrument, horizon and reason."""
        exclusions = self.snapshot()
        totals_by_reason: Counter[str] = Counter()
        totals_by_stage: Counter[str] = Counter()
        for item in exclusions:
            totals_by_reason[item.reason] += item.count
            totals_by_stage[item.stage] += item.count
        return {
            "total_exclusions": sum(item.count for item in exclusions),
            "totals_by_stage": dict(sorted(totals_by_stage.items())),
            "totals_by_reason": dict(sorted(totals_by_reason.items())),
            "exclusions": [
                {
                    "stage": item.stage,
                    "instrument": item.instrument_key,
                    "horizon": item.horizon,
                    "reason": item.reason,
                    "count": item.count,
                }
                for item in exclusions
            ],
        }


@dataclass(frozen=True, slots=True)
class CorporateActionCatalogue:
    """Versioned source catalogue. Missing coverage never means 'no actions'."""

    version: str
    generated_at: datetime
    events: tuple[CorporateActionEvent, ...] = ()
    coverage: tuple[CorporateActionCoverage, ...] = ()
    schema_version: int = _SCHEMA_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "version", _required_text(self.version, "catalogue.version"))
        object.__setattr__(self, "generated_at", _aware_utc(
            self.generated_at, "catalogue.generated_at"
        ))
        if type(self.schema_version) is not int or self.schema_version != _SCHEMA_VERSION:
            raise CorporateActionCatalogueError(
                f"Unsupported corporate-action schema version: {self.schema_version}."
            )
        event_ids = [event.event_id for event in self.events]
        if len(event_ids) != len(set(event_ids)):
            raise CorporateActionCatalogueError("Corporate-action event_id values must be unique.")
        if any(event.verified_at > self.generated_at for event in self.events):
            raise CorporateActionCatalogueError(
                "catalogue.generated_at cannot precede an event's verified_at."
            )
        if any(item.verified_at > self.generated_at for item in self.coverage):
            raise CorporateActionCatalogueError(
                "catalogue.generated_at cannot precede coverage verified_at."
            )
        object.__setattr__(
            self, "events", tuple(sorted(
                self.events,
                key=lambda item: (
                    item.instrument_key,
                    item.effective_at,
                    item.event_id,
                ),
            ))
        )
        object.__setattr__(
            self, "coverage", tuple(sorted(
                self.coverage,
                key=lambda item: (item.instrument_key, item.coverage_start, item.coverage_end),
            ))
        )

    @classmethod
    def unconfigured(cls, *, generated_at: datetime | None = None) -> CorporateActionCatalogue:
        """Return an empty catalogue with no coverage; all production windows fail closed."""
        return cls(
            version="unconfigured-no-verified-coverage",
            generated_at=generated_at or datetime.now(UTC),
        )

    @classmethod
    def load(cls, path: str | Path) -> CorporateActionCatalogue:
        """Load a local JSON catalogue; a missing file becomes an unconfigured catalogue."""
        catalogue_path = Path(path)
        try:
            payload = catalogue_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return cls.unconfigured()
        except OSError as exc:
            raise CorporateActionCatalogueError(
                f"Could not read corporate-action catalogue: {catalogue_path}."
            ) from exc
        return cls.from_json(payload)

    @classmethod
    def from_json(cls, payload_json: str) -> CorporateActionCatalogue:
        try:
            payload_object = json.loads(payload_json)
        except json.JSONDecodeError as exc:
            raise CorporateActionCatalogueError(
                "Corporate-action catalogue is not valid JSON.",
                reason="invalid_catalogue_json",
            ) from exc
        payload = _mapping(payload_object, "catalogue")
        schema_version_value = payload.get("schema_version", _SCHEMA_VERSION)
        if type(schema_version_value) is not int:
            raise CorporateActionCatalogueError("schema_version must be an integer.")
        events: list[CorporateActionEvent] = []
        for index, raw_event in enumerate(_sequence(payload.get("events", []), "events")):
            try:
                event = _mapping(raw_event, f"events[{index}]")
                announced = event.get("announced_at")
                factor = event.get("price_adjustment_factor")
                events.append(CorporateActionEvent(
                    event_id=_required_text(event.get("event_id"), "event_id"),
                    exchange_id=_required_text(event.get("exchange_id"), "exchange_id"),
                    market_type=_required_text(event.get("market_type"), "market_type"),
                    product_type=_required_text(event.get("product_type"), "product_type"),
                    symbol=_required_text(event.get("symbol"), "symbol"),
                    action_type=_required_text(event.get("action_type"), "action_type"),
                    effective_at=_parse_datetime(event.get("effective_at"), "effective_at"),
                    retrieved_at=_parse_datetime(
                        event.get("retrieved_at"), "event.retrieved_at"
                    ),
                    verified_at=_parse_datetime(
                        event.get("verified_at"), "event.verified_at"
                    ),
                    source_url=_official_source_url(
                        event.get("source_url"),
                        exchange_id=_required_text(event.get("exchange_id"), "exchange_id"),
                    ),
                    announced_at=(
                        _parse_datetime(announced, "announced_at")
                        if announced is not None else None
                    ),
                    price_adjustment_factor=(
                        _parse_decimal(factor, "price_adjustment_factor")
                        if factor is not None else None
                    ),
                ))
            except CorporateActionCatalogueError as exc:
                raise CorporateActionCatalogueError(
                    f"Invalid event record at events[{index}]: {exc}",
                    reason="invalid_event_record",
                ) from exc

        coverage_items: list[CorporateActionCoverage] = []
        for index, raw_coverage in enumerate(
            _sequence(payload.get("coverage", []), "coverage")
        ):
            try:
                item = _mapping(raw_coverage, f"coverage[{index}]")
                complete_value = item.get("complete")
                if not isinstance(complete_value, bool):
                    raise CorporateActionCatalogueError(
                        "coverage.complete must be boolean."
                    )
                coverage_items.append(CorporateActionCoverage(
                    exchange_id=_required_text(
                        item.get("exchange_id"), "coverage.exchange_id"
                    ),
                    market_type=_required_text(
                        item.get("market_type"), "coverage.market_type"
                    ),
                    product_type=_required_text(
                        item.get("product_type"), "coverage.product_type"
                    ),
                    symbol=_required_text(item.get("symbol"), "coverage.symbol"),
                    coverage_start=_parse_datetime(
                        item.get("coverage_start"), "coverage_start"
                    ),
                    coverage_end=_parse_datetime(
                        item.get("coverage_end"), "coverage_end"
                    ),
                    complete=complete_value,
                    retrieved_at=_parse_datetime(
                        item.get("retrieved_at"), "coverage.retrieved_at"
                    ),
                    verified_at=_parse_datetime(
                        item.get("verified_at"), "coverage.verified_at"
                    ),
                    valid_until=_parse_datetime(
                        item.get("valid_until"), "coverage.valid_until"
                    ),
                    source_url=_official_source_url(
                        item.get("source_url"),
                        "coverage.source_url",
                        exchange_id=_required_text(
                            item.get("exchange_id"), "coverage.exchange_id"
                        ),
                    ),
                ))
            except CorporateActionCatalogueError as exc:
                raise CorporateActionCatalogueError(
                    f"Invalid coverage record at coverage[{index}]: {exc}",
                    reason="invalid_coverage_record",
                ) from exc
        return cls(
            version=_required_text(payload.get("version"), "catalogue.version"),
            generated_at=_parse_datetime(payload.get("generated_at"), "generated_at"),
            events=tuple(events),
            coverage=tuple(coverage_items),
            schema_version=schema_version_value,
        )

    @property
    def fingerprint(self) -> str:
        """Stable SHA-256 of semantic catalogue content used for model compatibility.

        Polling and verifying an unchanged catalogue updates freshness provenance,
        not the meaning of the labelled event history. The version is a content
        revision and must change when coverage or event facts change.
        """
        payload = {
            "schema_version": self.schema_version,
            "version": self.version,
            "events": [
                {
                    "event_id": event.event_id,
                    "instrument_key": event.instrument_key,
                    "action_type": event.action_type,
                    "effective_at": event.effective_at.isoformat(),
                    "announced_at": (
                        event.announced_at.isoformat() if event.announced_at else None
                    ),
                    "source_url": event.source_url,
                    "price_adjustment_factor": (
                        str(event.price_adjustment_factor)
                        if event.price_adjustment_factor is not None else None
                    ),
                }
                for event in self.events
            ],
            "coverage": [
                {
                    "instrument_key": item.instrument_key,
                    "coverage_start": item.coverage_start.isoformat(),
                    "coverage_end": item.coverage_end.isoformat(),
                    "complete": item.complete,
                    "source_url": item.source_url,
                }
                for item in self.coverage
            ],
        }
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def provenance_payload(self) -> dict[str, object]:
        """Return the exact source and verification provenance used for this run."""
        return {
            "schema_version": self.schema_version,
            "version": self.version,
            "generated_at": self.generated_at.isoformat(),
            "fingerprint": self.fingerprint,
            "event_count": len(self.events),
            "coverage_record_count": len(self.coverage),
            "events": [
                {
                    "event_id": event.event_id,
                    "instrument": event.instrument_key,
                    "action_type": event.action_type,
                    "effective_at": event.effective_at.isoformat(),
                    "announced_at": (
                        event.announced_at.isoformat() if event.announced_at else None
                    ),
                    "retrieved_at": event.retrieved_at.isoformat(),
                    "verified_at": event.verified_at.isoformat(),
                    "source_url": event.source_url,
                    "price_adjustment_factor": (
                        str(event.price_adjustment_factor)
                        if event.price_adjustment_factor is not None else None
                    ),
                }
                for event in self.events
            ],
            "coverage": [
                {
                    "instrument": item.instrument_key,
                    "start": item.coverage_start.isoformat(),
                    "end": item.coverage_end.isoformat(),
                    "complete": item.complete,
                    "retrieved_at": item.retrieved_at.isoformat(),
                    "verified_at": item.verified_at.isoformat(),
                    "valid_until": item.valid_until.isoformat(),
                    "source_url": item.source_url,
                }
                for item in self.coverage
            ],
        }

    def assess_window(
        self,
        instrument: Instrument,
        start: datetime,
        end: datetime,
        *,
        checked_at: datetime | None = None,
    ) -> CorporateActionWindowAssessment:
        """Assess an interval using exact identity, explicit coverage and event boundaries.

        An event crosses the interval when start < effective_at <= end. Announcement
        and retrieval timestamps are provenance only; they are never substituted for
        the effective market boundary.
        """
        window_start = _aware_utc(start, "window.start")
        window_end = _aware_utc(end, "window.end")
        if window_end <= window_start:
            raise ValueError("Corporate-action window end must be later than start.")
        check_time = _aware_utc(checked_at or datetime.now(UTC), "checked_at")
        key = instrument_identity(instrument)
        events = tuple(
            event for event in self.events
            if event.instrument_key == key
            and window_start < event.effective_at <= window_end
        )
        if events:
            event = events[0]
            if event.retrieved_at > check_time or event.verified_at > check_time:
                return CorporateActionWindowAssessment(
                    instrument_key=key,
                    start=window_start,
                    end=window_end,
                    eligible=False,
                    reason="event_not_yet_verified",
                    event_id=event.event_id,
                    source_url=event.source_url,
                )
            return CorporateActionWindowAssessment(
                instrument_key=key,
                start=window_start,
                end=window_end,
                eligible=False,
                reason="corporate_action_boundary",
                event_id=event.event_id,
                source_url=event.source_url,
            )
        if self.generated_at > check_time:
            return CorporateActionWindowAssessment(
                instrument_key=key,
                start=window_start,
                end=window_end,
                eligible=False,
                reason="catalogue_not_yet_generated",
            )

        matching = tuple(item for item in self.coverage if item.instrument_key == key)
        if not matching:
            reason = "coverage_missing"
        else:
            overlapping = tuple(
                item for item in matching
                if item.coverage_end >= window_start and item.coverage_start <= window_end
            )
            if not overlapping:
                reason = "coverage_range_missing"
            elif any(not item.complete for item in overlapping):
                # An incomplete assertion cannot be shadowed by an older
                # complete assertion for an overlapping part of the same window.
                reason = "coverage_incomplete"
            else:
                covering = tuple(
                    item for item in overlapping
                    if item.covers(window_start, window_end)
                )
                valid_complete = tuple(
                    item for item in covering
                    if item.retrieved_at <= check_time
                    and item.verified_at <= check_time
                    and check_time < item.valid_until
                )
                if valid_complete:
                    selected = max(valid_complete, key=lambda item: item.verified_at)
                    return CorporateActionWindowAssessment(
                        instrument_key=key,
                        start=window_start,
                        end=window_end,
                        eligible=True,
                        source_url=selected.source_url,
                    )
                if any(
                    item.complete and check_time >= item.valid_until
                    for item in overlapping
                ):
                    reason = "coverage_stale"
                elif any(
                    item.complete
                    and (
                        item.retrieved_at > check_time
                        or item.verified_at > check_time
                    )
                    for item in overlapping
                ):
                    reason = "coverage_not_yet_verified"
                elif any(item.complete for item in overlapping):
                    reason = "coverage_range_incomplete"
                else:
                    reason = "coverage_incomplete"
        return CorporateActionWindowAssessment(
            instrument_key=key,
            start=window_start,
            end=window_end,
            eligible=False,
            reason=reason,
        )

    def require_clear_window(
        self,
        instrument: Instrument,
        start: datetime,
        end: datetime,
        *,
        checked_at: datetime | None = None,
    ) -> None:
        assessment = self.assess_window(
            instrument, start, end, checked_at=checked_at
        )
        if not assessment.eligible:
            raise CorporateActionWindowRejected(assessment)


def catalogue_template_json() -> str:
    """Return a clearly incomplete template; empty coverage must fail closed."""
    payload = {
        "schema_version": _SCHEMA_VERSION,
        "version": "unverified-template-v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "events": [],
        "coverage": [],
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"
