"""Isolated synthetic-only Q_t four-state outcome labels.

This module is a research contract helper. It does not import production
prediction, training, calibration, decision, dashboard or execution code.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from types import MappingProxyType

from .market_intelligence import Candle
from .q_t_features import QTFeatureRow

_ZERO = Decimal("0")
_ONE = Decimal("1")
_TARGET_FRACTION = Decimal("0.05")
_STOP_FRACTION = Decimal("0.06")
_FIVE_MINUTES = timedelta(minutes=5)
_ONE_MILLISECOND = timedelta(milliseconds=1)
_CANDLE_CLOSE_OFFSET = _ONE_MILLISECOND
_DEFAULT_TAU_CAP = timedelta(minutes=15)
QT_FOUR_STATE_LABEL_CONTRACT_ID = "q_t_four_state_label_contract_v2"
QT_FOUR_STATE_LABEL_CONTRACT_VERSION = 2
_FIXED_TAU_CANDIDATES = (
    ("fixed_5m", timedelta(minutes=5)),
    ("fixed_15m", timedelta(minutes=15)),
    ("fixed_30m", timedelta(minutes=30)),
)


class QTLabelValidationError(ValueError):
    """Raised when the feature-row or label configuration is invalid."""


class QTOutcomeState(StrEnum):
    """The four mutually exclusive Q_t outcome states."""

    EARLY_TARGET = "early_target"
    LATE_TARGET = "late_target"
    STOP_FIRST = "stop_first"
    NO_EVENT = "no_event"


class QTLabelStatus(StrEnum):
    """Whether a horizon/window has a complete label or is censored."""

    LABELLED = "labelled"
    EXCLUDED = "excluded"


DEFAULT_QT_HORIZONS: tuple[tuple[str, timedelta], ...] = (
    ("15m", timedelta(minutes=15)),
    ("30m", timedelta(minutes=30)),
    ("1h", timedelta(hours=1)),
    ("4h", timedelta(hours=4)),
    ("8h", timedelta(hours=8)),
    ("12h", timedelta(hours=12)),
    ("18h", timedelta(hours=18)),
    ("24h", timedelta(hours=24)),
)


@dataclass(frozen=True, slots=True)
class QTOutcomeLabel:
    """One feature-row / Q-episode / horizon / tau label or explicit exclusion."""

    label_id: str
    feature_row_id: str
    q_episode_id: str
    event_evaluation_id: str
    instrument_identity: tuple[str, str, str, str]
    timeframe: str
    feature_as_of: datetime
    episode_start_feature_as_of: datetime
    available_at: datetime
    horizon_name: str
    horizon: timedelta
    tau_id: str
    tau_duration: timedelta
    status: QTLabelStatus
    outcome_state: QTOutcomeState | None
    entry_anchor_at: datetime
    entry_price: Decimal | None
    target_price: Decimal | None
    stop_price: Decimal | None
    horizon_end_at: datetime
    target_touch_at: datetime | None
    target_touch_lower_bound_at: datetime | None
    target_touch_upper_bound_at: datetime | None
    stop_touch_at: datetime | None
    outcome_finalized_at: datetime | None
    observed_through: datetime | None
    exclusion_reason: str | None

    def __post_init__(self) -> None:
        if self.status is QTLabelStatus.LABELLED:
            if self.outcome_state is None or self.exclusion_reason is not None:
                raise QTLabelValidationError("labelled_record_state_invalid")
            if self.outcome_finalized_at is None or self.observed_through is None:
                raise QTLabelValidationError("labelled_record_finalisation_missing")
        elif self.status is QTLabelStatus.EXCLUDED:
            if self.outcome_state is not None or not self.exclusion_reason:
                raise QTLabelValidationError("excluded_record_metadata_invalid")
        else:
            raise QTLabelValidationError("unknown_label_status")
        if (
            self.target_touch_lower_bound_at is None
        ) != (
            self.target_touch_upper_bound_at is None
        ):
            raise QTLabelValidationError("target_touch_interval_bounds_incomplete")
        lower_value = self.target_touch_lower_bound_at
        upper_value = self.target_touch_upper_bound_at
        if lower_value is None:
            if self.target_touch_at is not None:
                raise QTLabelValidationError("target_touch_alias_without_interval")
        else:
            if upper_value is None:
                raise QTLabelValidationError("target_touch_interval_bounds_incomplete")
            lower = _aware_utc(lower_value, "target_touch_lower_bound_at")
            upper = _aware_utc(upper_value, "target_touch_upper_bound_at")
            if lower > upper or self.target_touch_at != upper:
                raise QTLabelValidationError("target_touch_interval_invalid")
            object.__setattr__(self, "target_touch_lower_bound_at", lower)
            object.__setattr__(self, "target_touch_upper_bound_at", upper)


@dataclass(frozen=True, slots=True)
class QTLabelBuildResult:
    """All horizon/tau variants for one eligible Q_t feature observation."""

    labels: tuple[QTOutcomeLabel, ...]
    exclusions: Mapping[str, int]


def default_qt_tau_variants(
    horizons: Sequence[tuple[str, timedelta]] = DEFAULT_QT_HORIZONS,
) -> Mapping[str, tuple[tuple[str, timedelta], ...]]:
    """Return primary and challenger tau variants, deduplicated by duration."""
    selected_horizons = _validate_horizons(horizons)
    variants: dict[str, tuple[tuple[str, timedelta], ...]] = {}
    for horizon_name, horizon in selected_horizons:
        if not horizon_name or horizon <= timedelta(0):
            raise QTLabelValidationError("invalid_horizon_configuration")
        candidates = (
            ("primary_min_h3_15m", min(horizon / 3, _DEFAULT_TAU_CAP)),
            ("horizon_third", horizon / 3),
            *_FIXED_TAU_CANDIDATES,
        )
        selected: list[tuple[str, timedelta]] = []
        seen_durations: set[timedelta] = set()
        for tau_id, tau in candidates:
            if tau <= timedelta(0) or tau >= horizon or tau in seen_durations:
                continue
            selected.append((tau_id, tau))
            seen_durations.add(tau)
        variants[horizon_name] = tuple(selected)
    return MappingProxyType(variants)


def build_qt_outcome_labels(
    feature_row: QTFeatureRow,
    future_candles: Sequence[Candle],
    *,
    q_episode_id: str,
    available_at: datetime,
    episode_start_feature_as_of: datetime,
    horizons: Sequence[tuple[str, timedelta]] = DEFAULT_QT_HORIZONS,
) -> QTLabelBuildResult:
    """Build interval-censored labels using evaluator-supplied episode identity.

    The full-grid Q-episode assembler owns the physical episode boundary and
    must supply its exact q_episode_id and episode-start feature timestamp.
    This row-level labeler never reconstructs a physical episode ID.

    The first future candle opens exactly one millisecond after the inclusive
    feature-candle close timestamp. The feature candle is never in the forward
    path. Every horizon must have a complete, contiguous, valid 5m path before
    any of its tau variants receives a state; incomplete evidence is excluded.
    """
    _validate_feature_row(feature_row)
    q_episode_id = _validate_q_episode_id(q_episode_id)
    feature_as_of = _aware_utc(feature_row.feature_as_of, "feature_as_of")
    received_at = _aware_utc(available_at, "available_at")
    if received_at < feature_as_of:
        raise QTLabelValidationError("available_at_precedes_feature_as_of")
    feature_available_at = _aware_utc(
        feature_row.available_at,
        "feature_row_available_at",
    )
    if received_at < feature_available_at:
        raise QTLabelValidationError("available_at_precedes_feature_row_availability")

    episode_start = _aware_utc(
        episode_start_feature_as_of,
        "episode_start_feature_as_of",
    )
    if episode_start > feature_as_of:
        raise QTLabelValidationError("episode_start_after_feature_as_of")
    if not _is_five_minute_open(episode_start + _ONE_MILLISECOND):
        raise QTLabelValidationError("episode_start_not_5m_aligned")

    selected_horizons = _validate_horizons(horizons)
    tau_variants = default_qt_tau_variants(selected_horizons)
    if not isinstance(future_candles, Sequence):
        raise QTLabelValidationError("future_candles_must_be_a_sequence")

    identity = feature_row.instrument_identity
    anchor = feature_as_of + _ONE_MILLISECOND
    if not _is_five_minute_open(anchor):
        raise QTLabelValidationError("feature_as_of_not_5m_aligned")
    records: list[QTOutcomeLabel] = []
    exclusions: Counter[str] = Counter()

    for horizon_name, horizon in selected_horizons:
        horizon_records, horizon_exclusions = _build_horizon_tau_labels(
            feature_row=feature_row,
            q_episode_id=q_episode_id,
            episode_start=episode_start,
            available_at=received_at,
            identity=identity,
            anchor=anchor,
            horizon_name=horizon_name,
            horizon=horizon,
            tau_variants=tau_variants[horizon_name],
            future_candles=future_candles,
        )
        records.extend(horizon_records)
        exclusions.update(horizon_exclusions)

    return QTLabelBuildResult(
        labels=tuple(records),
        exclusions=MappingProxyType(dict(exclusions)),
    )


def _build_horizon_tau_labels(
    *,
    feature_row: QTFeatureRow,
    q_episode_id: str,
    episode_start: datetime,
    available_at: datetime,
    identity: tuple[str, str, str, str],
    anchor: datetime,
    horizon_name: str,
    horizon: timedelta,
    tau_variants: Sequence[tuple[str, timedelta]],
    future_candles: Sequence[Candle],
) -> tuple[list[QTOutcomeLabel], Counter[str]]:
    """Build all tau labels for one fully validated horizon path."""
    horizon_end = anchor + horizon
    path, reason = _complete_horizon_path(
        future_candles,
        identity=identity,
        anchor=anchor,
        horizon=horizon,
        available_at=available_at,
    )
    if reason is not None:
        excluded = [
            _make_excluded_record(
                feature_row=feature_row,
                q_episode_id=q_episode_id,
                episode_start=episode_start,
                available_at=available_at,
                horizon_name=horizon_name,
                horizon=horizon,
                tau_id=tau_id,
                tau=tau,
                anchor=anchor,
                horizon_end=horizon_end,
                reason=reason,
            )
            for tau_id, tau in tau_variants
        ]
        return excluded, Counter({reason: len(excluded)})

    if not path:
        raise QTLabelValidationError("validated_forward_path_empty")
    entry_price = path[0].open
    target_price = entry_price * (_ONE + _TARGET_FRACTION)
    stop_price = entry_price * (_ONE - _STOP_FRACTION)
    target_lower, target_upper, stop_touch_at, finalised_at = _outcome_details(
        path,
        target_price=target_price,
        stop_price=stop_price,
        horizon_expiry=path[-1].close_time,
    )
    observed_through = _aware_utc(path[-1].close_time, "observed_through")
    records: list[QTOutcomeLabel] = []
    exclusions: Counter[str] = Counter()
    for tau_id, tau in tau_variants:
        state = _classify_outcome_state(
            anchor=anchor,
            tau=tau,
            target_touch_lower_bound_at=target_lower,
            target_touch_upper_bound_at=target_upper,
            stop_touch_at=stop_touch_at,
        )
        label_id = f"{feature_row.feature_row_id}|{horizon_name}|{tau_id}"
        event_evaluation_id = f"{q_episode_id}|{horizon_name}|{tau_id}"
        if state is None:
            reason = "target_touch_time_overlaps_tau_boundary"
            records.append(
                _make_excluded_record(
                    feature_row=feature_row,
                    q_episode_id=q_episode_id,
                    episode_start=episode_start,
                    available_at=available_at,
                    horizon_name=horizon_name,
                    horizon=horizon,
                    tau_id=tau_id,
                    tau=tau,
                    anchor=anchor,
                    horizon_end=horizon_end,
                    reason=reason,
                    target_touch_lower_bound_at=target_lower,
                    target_touch_upper_bound_at=target_upper,
                    stop_touch_at=stop_touch_at,
                    outcome_finalized_at=finalised_at,
                    observed_through=observed_through,
                )
            )
            exclusions[reason] += 1
            continue
        records.append(
            QTOutcomeLabel(
                label_id=label_id,
                feature_row_id=feature_row.feature_row_id,
                q_episode_id=q_episode_id,
                event_evaluation_id=event_evaluation_id,
                instrument_identity=identity,
                timeframe="5m",
                feature_as_of=_aware_utc(feature_row.feature_as_of, "feature_as_of"),
                episode_start_feature_as_of=episode_start,
                available_at=available_at,
                horizon_name=horizon_name,
                horizon=horizon,
                tau_id=tau_id,
                tau_duration=tau,
                status=QTLabelStatus.LABELLED,
                outcome_state=state,
                entry_anchor_at=anchor,
                entry_price=entry_price,
                target_price=target_price,
                stop_price=stop_price,
                horizon_end_at=horizon_end,
                target_touch_at=target_upper,
                target_touch_lower_bound_at=target_lower,
                target_touch_upper_bound_at=target_upper,
                stop_touch_at=stop_touch_at,
                outcome_finalized_at=finalised_at,
                observed_through=observed_through,
                exclusion_reason=None,
            )
        )
    return records, exclusions

def _validate_feature_row(feature_row: QTFeatureRow) -> None:
    if not isinstance(feature_row, QTFeatureRow):
        raise QTLabelValidationError("invalid_qt_feature_row")
    if feature_row.timeframe != "5m":
        raise QTLabelValidationError("feature_timeframe_mismatch")
    if feature_row.q_t_context.eligible is not True:
        raise QTLabelValidationError("feature_row_not_qt_eligible")
    if (
        len(feature_row.instrument_identity) != 4
        or feature_row.instrument_identity[:3] != ("binance", "crypto", "spot")
    ):
        raise QTLabelValidationError("unsupported_instrument_identity")
    if not feature_row.feature_row_id:
        raise QTLabelValidationError("feature_row_id_missing")


def _validate_horizons(
    horizons: Sequence[tuple[str, timedelta]],
) -> tuple[tuple[str, timedelta], ...]:
    if not isinstance(horizons, Sequence) or not horizons:
        raise QTLabelValidationError("horizons_must_be_a_non_empty_sequence")
    selected: list[tuple[str, timedelta]] = []
    names: set[str] = set()
    for item in horizons:
        if not isinstance(item, tuple) or len(item) != 2:
            raise QTLabelValidationError("invalid_horizon_configuration")
        name, duration = item
        if (
            not isinstance(name, str)
            or not name.strip()
            or not isinstance(duration, timedelta)
            or duration <= timedelta(0)
            or name in names
        ):
            raise QTLabelValidationError("invalid_horizon_configuration")
        names.add(name)
        selected.append((name, duration))
    return tuple(selected)


def _make_excluded_record(
    *,
    feature_row: QTFeatureRow,
    q_episode_id: str,
    episode_start: datetime,
    available_at: datetime,
    horizon_name: str,
    horizon: timedelta,
    tau_id: str,
    tau: timedelta,
    anchor: datetime,
    horizon_end: datetime,
    reason: str,
    target_touch_lower_bound_at: datetime | None = None,
    target_touch_upper_bound_at: datetime | None = None,
    stop_touch_at: datetime | None = None,
    outcome_finalized_at: datetime | None = None,
    observed_through: datetime | None = None,
) -> QTOutcomeLabel:
    label_id = f"{feature_row.feature_row_id}|{horizon_name}|{tau_id}"
    event_evaluation_id = f"{q_episode_id}|{horizon_name}|{tau_id}"
    return QTOutcomeLabel(
        label_id=label_id,
        feature_row_id=feature_row.feature_row_id,
        q_episode_id=q_episode_id,
        event_evaluation_id=event_evaluation_id,
        instrument_identity=feature_row.instrument_identity,
        timeframe="5m",
        feature_as_of=_aware_utc(feature_row.feature_as_of, "feature_as_of"),
        episode_start_feature_as_of=episode_start,
        available_at=available_at,
        horizon_name=horizon_name,
        horizon=horizon,
        tau_id=tau_id,
        tau_duration=tau,
        status=QTLabelStatus.EXCLUDED,
        outcome_state=None,
        entry_anchor_at=anchor,
        entry_price=None,
        target_price=None,
        stop_price=None,
        horizon_end_at=horizon_end,
        target_touch_at=target_touch_upper_bound_at,
        target_touch_lower_bound_at=target_touch_lower_bound_at,
        target_touch_upper_bound_at=target_touch_upper_bound_at,
        stop_touch_at=stop_touch_at,
        outcome_finalized_at=outcome_finalized_at,
        observed_through=observed_through,
        exclusion_reason=reason,
    )


def _complete_horizon_path(
    candles: Sequence[Candle],
    *,
    identity: tuple[str, str, str, str],
    anchor: datetime,
    horizon: timedelta,
    available_at: datetime,
) -> tuple[tuple[Candle, ...], str | None]:
    """Validate the entire H path; return no partial labels on any defect."""
    if horizon % _FIVE_MINUTES != timedelta(0):
        return (), "horizon_not_5m_aligned"
    if available_at < anchor:
        return (), "next_candle_anchor_not_available"

    horizon_end = anchor + horizon
    candidates: list[Candle] = []
    for candle in candles:
        if not isinstance(candle, Candle):
            return (), "invalid_candle_type"
        try:
            open_time = _aware_utc(candle.open_time, "candle_open_time")
            close_time = _aware_utc(candle.close_time, "candle_close_time")
        except QTLabelValidationError:
            return (), "invalid_candle_timestamp"
        if open_time < anchor:
            if close_time >= anchor:
                return (), "candle_overlaps_entry_anchor"
            continue
        if open_time >= horizon_end:
            continue
        candidates.append(candle)

    if not candidates:
        return (), "next_candle_anchor_missing"
    if _aware_utc(candidates[0].open_time, "candle_open_time") != anchor:
        return (), "next_candle_anchor_missing"

    open_times = tuple(
        _aware_utc(candle.open_time, "candle_open_time") for candle in candidates
    )
    for previous, current in zip(open_times, open_times[1:], strict=False):
        if current == previous:
            return (), "duplicate_candle"
        if current < previous:
            return (), "candle_order_invalid"

    previous_open: datetime | None = None
    for candle, open_time in zip(candidates, open_times, strict=True):
        if _instrument_identity(candle) != identity:
            return (), "instrument_identity_mismatch"
        if candle.timeframe != "5m":
            return (), "timeframe_mismatch"
        if not _is_five_minute_open(open_time):
            return (), "candle_open_not_5m_aligned"
        close_time = _aware_utc(candle.close_time, "candle_close_time")
        if close_time != open_time + _FIVE_MINUTES - _CANDLE_CLOSE_OFFSET:
            return (), "candle_close_boundary_invalid"
        if previous_open is not None and open_time != previous_open + _FIVE_MINUTES:
            return (), "candle_gap"
        reason = _price_validation_reason(candle)
        if reason is not None:
            return (), reason
        if close_time > available_at:
            return (), "incomplete_forward_horizon"
        previous_open = open_time

    expected_count = int(horizon // _FIVE_MINUTES)
    if len(candidates) < expected_count:
        expected_last_close = horizon_end - _CANDLE_CLOSE_OFFSET
        reason = (
            "incomplete_forward_horizon"
            if available_at < expected_last_close
            else "missing_forward_candles"
        )
        return (), reason
    if len(candidates) > expected_count:
        return (), "extra_forward_candles"

    expected_last_close = horizon_end - _CANDLE_CLOSE_OFFSET
    if _aware_utc(candidates[-1].close_time, "candle_close_time") != expected_last_close:
        return (), "invalid_horizon_endpoint"
    if available_at < expected_last_close:
        return (), "incomplete_forward_horizon"
    return tuple(candidates), None


def _price_validation_reason(candle: Candle) -> str | None:
    prices = (candle.open, candle.high, candle.low, candle.close)
    if any(
        not isinstance(value, Decimal) or not value.is_finite() or value <= _ZERO
        for value in prices
    ):
        return "invalid_or_non_positive_price"
    if candle.high < max(candle.open, candle.close, candle.low):
        return "inconsistent_candle_high"
    if candle.low > min(candle.open, candle.close, candle.high):
        return "inconsistent_candle_low"
    return None


def _outcome_details(
    candles: Sequence[Candle],
    *,
    target_price: Decimal,
    stop_price: Decimal,
    horizon_expiry: datetime,
) -> tuple[datetime | None, datetime | None, datetime | None, datetime]:
    """Return the first target-touch interval, stop upper bound and finalisation."""
    target_lower: datetime | None = None
    target_upper: datetime | None = None
    stop_touch_at: datetime | None = None
    finalised_at: datetime | None = None
    for candle in candles:
        open_time = _aware_utc(candle.open_time, "candle_open_time")
        close_time = _aware_utc(candle.close_time, "candle_close_time")
        if target_lower is None and candle.high >= target_price:
            target_lower = open_time
            target_upper = open_time if candle.open >= target_price else close_time
            if finalised_at is None:
                finalised_at = close_time
        if stop_touch_at is None and (
            candle.open <= stop_price or candle.low <= stop_price
        ):
            stop_touch_at = close_time
            if finalised_at is None:
                finalised_at = close_time
    return (
        target_lower,
        target_upper,
        stop_touch_at,
        finalised_at or _aware_utc(horizon_expiry, "horizon_expiry"),
    )


def _classify_outcome_state(
    *,
    anchor: datetime,
    tau: timedelta,
    target_touch_lower_bound_at: datetime | None,
    target_touch_upper_bound_at: datetime | None,
    stop_touch_at: datetime | None,
) -> QTOutcomeState | None:
    """Keep stop-first collisions; censor target intervals crossing the tau deadline."""
    same_target_candle_stop = (
        target_touch_lower_bound_at is not None
        and stop_touch_at is not None
        and target_touch_lower_bound_at
        <= stop_touch_at
        <= target_touch_lower_bound_at + _FIVE_MINUTES - _ONE_MILLISECOND
    )
    if stop_touch_at is not None and (
        target_touch_lower_bound_at is None
        or same_target_candle_stop
        or (
            target_touch_upper_bound_at is not None
            and stop_touch_at <= target_touch_upper_bound_at
        )
    ):
        return QTOutcomeState.STOP_FIRST
    if target_touch_lower_bound_at is None or target_touch_upper_bound_at is None:
        return QTOutcomeState.NO_EVENT
    deadline = _aware_utc(anchor, "entry_anchor_at") + tau
    lower = _aware_utc(target_touch_lower_bound_at, "target_touch_lower_bound_at")
    upper = _aware_utc(target_touch_upper_bound_at, "target_touch_upper_bound_at")
    if upper <= deadline:
        return QTOutcomeState.EARLY_TARGET
    if lower > deadline:
        return QTOutcomeState.LATE_TARGET
    return None


def _validate_q_episode_id(q_episode_id: str) -> str:
    """Require the lowercase SHA-256 ID supplied by the full-grid assembler."""
    if (
        not isinstance(q_episode_id, str)
        or len(q_episode_id) != 64
        or any(character not in "0123456789abcdef" for character in q_episode_id)
    ):
        raise QTLabelValidationError("q_episode_id_invalid")
    return q_episode_id


def _instrument_identity(candle: Candle) -> tuple[str, str, str, str]:
    instrument = candle.instrument
    return (
        instrument.exchange_id,
        instrument.market_type,
        instrument.product_type,
        instrument.symbol,
    )


def _is_five_minute_open(value: datetime) -> bool:
    utc_value = _aware_utc(value, "candle_open_time")
    return (
        utc_value.minute % 5 == 0
        and utc_value.second == 0
        and utc_value.microsecond == 0
    )


def _aware_utc(value: datetime, name: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise QTLabelValidationError(f"{name}_must_be_timezone_aware")
    return value.astimezone(UTC)
