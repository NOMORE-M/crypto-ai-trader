"""Isolated synthetic-testable Q_t v2 candidate feature calculations.

This candidate bundle is separate from the frozen Q_t v1 transformer. It is
research-only and must not be imported by production prediction, training,
calibration, dashboard, decision or execution paths. No fitting or promotion
is performed here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from .foundation import Instrument
from .market_intelligence import Candle
from .q_t_features import (
    QTFeatureContext,
    QTFeatureRow,
    build_qt_feature_row,
)

QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION = 2
QT_FEATURE_V2_CANDIDATE_SCHEMA_ID = "q_t_feature_v2_candidates_v1"
QT_V2_TIMEFRAME = "5m"

QT_V2_CONTINUOUS_FEATURE_NAMES: tuple[str, ...] = (
    "taker_buy_quote_imbalance",
    "feature_close_location",
    "qt_base_range_to_typical_true_range",
)
QT_V2_MISSINGNESS_FEATURE_NAMES: tuple[str, ...] = tuple(
    f"{name}.is_missing" for name in QT_V2_CONTINUOUS_FEATURE_NAMES
)
QT_V2_VECTOR_FEATURE_NAMES: tuple[str, ...] = (
    *QT_V2_CONTINUOUS_FEATURE_NAMES,
    *QT_V2_MISSINGNESS_FEATURE_NAMES,
)

_ZERO = Decimal("0")
_ONE = Decimal("1")


@dataclass(frozen=True, slots=True)
class QTMicrostructureObservation:
    """Optional same-candle kline fields with explicit receipt/availability time."""

    instrument: Instrument
    timeframe: str
    candle_open_time: datetime
    received_at: datetime
    available_at: datetime
    quote_volume: Decimal | None = None
    taker_buy_quote_volume: Decimal | None = None
    trade_count: int | None = None


@dataclass(frozen=True, slots=True)
class QTMicrostructureMetadata:
    """Source provenance and missingness reasons kept outside the feature vector."""

    observation_present: bool
    instrument_identity: tuple[str, str, str, str] | None
    timeframe: str | None
    candle_open_time: datetime | None
    received_at: datetime | None
    available_at: datetime | None
    quote_volume: Decimal | None
    taker_buy_quote_volume: Decimal | None
    trade_count: int | None
    exclusion_reason: str | None
    quote_imbalance_missing_reason: str | None
    trade_count_missing_reason: str | None


@dataclass(frozen=True, slots=True)
class QTFeatureV2CandidateBundle:
    """Three raw Q_t v2 candidates, flags and provenance; no scaled values."""

    feature_row_id: str
    instrument_identity: tuple[str, str, str, str]
    timeframe: str
    feature_candle_open_time: datetime
    feature_as_of: datetime
    available_at: datetime
    raw_values: tuple[Decimal | None, ...]
    missingness_bits: tuple[bool, ...]
    missing_reasons: tuple[str | None, ...]
    q_t_context: QTFeatureContext
    microstructure: QTMicrostructureMetadata

    @property
    def ordered_vector(self) -> tuple[Decimal | None, ...]:
        """Return candidates followed by their unscaled 0/1 missingness bits."""
        return (
            *self.raw_values,
            *(_ONE if missing else _ZERO for missing in self.missingness_bits),
        )

    @property
    def schema_id(self) -> str:
        """Return the stable identity for this candidate-only feature schema."""
        return QT_FEATURE_V2_CANDIDATE_SCHEMA_ID

    @property
    def schema_version(self) -> int:
        """Return the candidate schema's major Q_t feature version."""
        return QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION

    @property
    def feature_names(self) -> tuple[str, ...]:
        """Return the versioned six-column candidate schema."""
        return QT_V2_VECTOR_FEATURE_NAMES


def build_qt_v2_candidate_bundle(
    candles: Sequence[Candle],
    *,
    feature_as_of: datetime,
    available_at: datetime,
    microstructure_observation: QTMicrostructureObservation | None = None,
) -> QTFeatureV2CandidateBundle:
    """Build the isolated three-candidate bundle for one eligible Q_t row.

    The Q_t v1 builder remains the authority for the frozen 21-candle suffix
    and 12-candle eligibility base. The optional microstructure observation
    must identify the exact feature candle and be available no later than the
    feature-row availability timestamp. Future candle rows are ignored.
    """
    v1_row: QTFeatureRow = build_qt_feature_row(
        candles,
        feature_as_of=feature_as_of,
        available_at=available_at,
    )
    cutoff = _normalise_timestamp(feature_as_of, "feature_as_of")
    at_or_before_cutoff = tuple(
        candle
        for candle in candles
        if _normalise_timestamp(candle.close_time, "candle.close_time") <= cutoff
    )
    selected = at_or_before_cutoff[-21:]
    feature_candle = selected[-1]
    base_candles = selected[-13:-1]

    quote_imbalance, microstructure = _build_taker_buy_quote_imbalance(
        microstructure_observation,
        expected_identity=v1_row.instrument_identity,
        feature_candle=feature_candle,
        feature_as_of=v1_row.feature_as_of,
        row_available_at=v1_row.available_at,
    )

    candle_range = feature_candle.high - feature_candle.low
    if candle_range == _ZERO:
        close_location: Decimal | None = None
        close_location_missing_reason: str | None = "flat_feature_candle"
    else:
        close_location = (feature_candle.close - feature_candle.low) / candle_range
        close_location_missing_reason = None

    base_range_ratio, base_range_missing_reason = _qt_base_range_ratio(
        base_candles,
        v1_row.q_t_context,
    )

    raw_values = (quote_imbalance, close_location, base_range_ratio)
    missing_reasons = (
        microstructure.quote_imbalance_missing_reason,
        close_location_missing_reason,
        base_range_missing_reason,
    )
    return QTFeatureV2CandidateBundle(
        feature_row_id=v1_row.feature_row_id,
        instrument_identity=v1_row.instrument_identity,
        timeframe=v1_row.timeframe,
        feature_candle_open_time=feature_candle.open_time,
        feature_as_of=v1_row.feature_as_of,
        available_at=v1_row.available_at,
        raw_values=raw_values,
        missingness_bits=tuple(value is None for value in raw_values),
        missing_reasons=missing_reasons,
        q_t_context=v1_row.q_t_context,
        microstructure=microstructure,
    )


def _build_taker_buy_quote_imbalance(
    observation: QTMicrostructureObservation | None,
    *,
    expected_identity: tuple[str, str, str, str],
    feature_candle: Candle,
    feature_as_of: datetime,
    row_available_at: datetime,
) -> tuple[Decimal | None, QTMicrostructureMetadata]:
    if observation is None:
        metadata = QTMicrostructureMetadata(
            observation_present=False,
            instrument_identity=None,
            timeframe=None,
            candle_open_time=None,
            received_at=None,
            available_at=None,
            quote_volume=None,
            taker_buy_quote_volume=None,
            trade_count=None,
            exclusion_reason="microstructure_observation_missing",
            quote_imbalance_missing_reason="microstructure_observation_missing",
            trade_count_missing_reason="microstructure_observation_missing",
        )
        return None, metadata

    identity = (
        _instrument_identity(observation.instrument)
        if isinstance(observation.instrument, Instrument)
        else None
    )
    candle_open_time, candle_open_error = _optional_timestamp(
        observation.candle_open_time,
        "microstructure_candle_open_time",
    )
    received_at, received_error = _optional_timestamp(
        observation.received_at,
        "microstructure_received_at",
    )
    available_at, available_error = _optional_timestamp(
        observation.available_at,
        "microstructure_available_at",
    )

    exclusion_reason: str | None = None
    if identity is None:
        exclusion_reason = "microstructure_instrument_identity_invalid"
    elif identity != expected_identity:
        exclusion_reason = "microstructure_instrument_identity_mismatch"
    elif observation.timeframe != QT_V2_TIMEFRAME:
        exclusion_reason = "microstructure_timeframe_mismatch"
    elif candle_open_error is not None:
        exclusion_reason = candle_open_error
    elif candle_open_time != feature_candle.open_time:
        exclusion_reason = "microstructure_candle_open_time_mismatch"
    elif received_error is not None:
        exclusion_reason = received_error
    elif available_error is not None:
        exclusion_reason = available_error
    elif received_at is not None and received_at < feature_as_of:
        exclusion_reason = "microstructure_received_before_feature_close"
    elif available_at is not None and received_at is not None and available_at < received_at:
        exclusion_reason = "microstructure_available_before_receive"
    elif available_at is not None and available_at < feature_as_of:
        exclusion_reason = "microstructure_available_before_feature_close"
    elif received_at is not None and received_at > row_available_at:
        exclusion_reason = "microstructure_future_receive_time"
    elif available_at is not None and available_at > row_available_at:
        exclusion_reason = "microstructure_future_availability_time"

    metadata_candle_open = (
        candle_open_time if candle_open_time is not None else observation.candle_open_time
    )
    metadata_received = received_at if received_at is not None else observation.received_at
    metadata_available = available_at if available_at is not None else observation.available_at

    if exclusion_reason is not None:
        metadata = QTMicrostructureMetadata(
            observation_present=True,
            instrument_identity=identity,
            timeframe=observation.timeframe,
            candle_open_time=metadata_candle_open,
            received_at=metadata_received,
            available_at=metadata_available,
            quote_volume=observation.quote_volume,
            taker_buy_quote_volume=observation.taker_buy_quote_volume,
            trade_count=observation.trade_count,
            exclusion_reason=exclusion_reason,
            quote_imbalance_missing_reason=exclusion_reason,
            trade_count_missing_reason=exclusion_reason,
        )
        return None, metadata

    trade_count_missing_reason: str | None = None
    if observation.trade_count is None:
        trade_count_missing_reason = "trade_count_missing"
    elif (
        isinstance(observation.trade_count, bool)
        or not isinstance(observation.trade_count, int)
        or observation.trade_count < 0
    ):
        trade_count_missing_reason = "trade_count_invalid"

    quote_imbalance_missing_reason: str | None = None
    quote_volume = observation.quote_volume
    taker_buy_quote_volume = observation.taker_buy_quote_volume
    if quote_volume is None:
        quote_imbalance_missing_reason = "quote_volume_missing"
    elif not _is_finite_decimal(quote_volume):
        quote_imbalance_missing_reason = "quote_volume_invalid"
    elif quote_volume <= _ZERO:
        quote_imbalance_missing_reason = "quote_volume_not_positive"
    elif taker_buy_quote_volume is None:
        quote_imbalance_missing_reason = "taker_buy_quote_volume_missing"
    elif not _is_finite_decimal(taker_buy_quote_volume):
        quote_imbalance_missing_reason = "taker_buy_quote_volume_invalid"
    elif taker_buy_quote_volume < _ZERO or taker_buy_quote_volume > quote_volume:
        quote_imbalance_missing_reason = "taker_buy_quote_volume_out_of_range"

    quote_imbalance: Decimal | None = None
    if quote_imbalance_missing_reason is None:
        if quote_volume is None or taker_buy_quote_volume is None:
            quote_imbalance_missing_reason = "quote_volume_fields_missing"
        else:
            quote_imbalance = (
                Decimal("2") * taker_buy_quote_volume / quote_volume - _ONE
            )

    metadata = QTMicrostructureMetadata(
        observation_present=True,
        instrument_identity=identity,
        timeframe=observation.timeframe,
        candle_open_time=metadata_candle_open,
        received_at=metadata_received,
        available_at=metadata_available,
        quote_volume=observation.quote_volume,
        taker_buy_quote_volume=observation.taker_buy_quote_volume,
        trade_count=observation.trade_count,
        exclusion_reason=None,
        quote_imbalance_missing_reason=quote_imbalance_missing_reason,
        trade_count_missing_reason=trade_count_missing_reason,
    )
    return quote_imbalance, metadata


def _qt_base_range_ratio(
    base_candles: Sequence[Candle],
    context: QTFeatureContext,
) -> tuple[Decimal | None, str | None]:
    if len(base_candles) != 12:
        raise ValueError("qt_base_must_contain_exactly_12_candles")

    normalised_true_ranges: list[Decimal] = []
    for previous, current in zip(base_candles[:-1], base_candles[1:], strict=True):
        true_range = max(
            current.high - current.low,
            abs(current.high - previous.close),
            abs(current.low - previous.close),
        )
        normalised_true_ranges.append(true_range / previous.close)

    median_true_range = sorted(normalised_true_ranges)[len(normalised_true_ranges) // 2]
    if median_true_range == _ZERO:
        return None, "zero_median_within_base_true_range"
    return context.base_width / median_true_range, None


def _normalise_timestamp(value: datetime, name: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name}_must_be_timezone_aware")
    return value.astimezone(UTC)


def _optional_timestamp(
    value: datetime,
    name: str,
) -> tuple[datetime | None, str | None]:
    try:
        return _normalise_timestamp(value, name), None
    except (AttributeError, TypeError, ValueError):
        return None, f"{name}_must_be_timezone_aware"


def _is_finite_decimal(value: object) -> bool:
    return isinstance(value, Decimal) and value.is_finite()


def _instrument_identity(instrument: Instrument) -> tuple[str, str, str, str]:
    return (
        instrument.exchange_id,
        instrument.market_type,
        instrument.product_type,
        instrument.symbol,
    )


__all__ = [
    "QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION",
    "QT_FEATURE_V2_CANDIDATE_SCHEMA_ID",
    "QT_V2_CONTINUOUS_FEATURE_NAMES",
    "QT_V2_MISSINGNESS_FEATURE_NAMES",
    "QT_V2_VECTOR_FEATURE_NAMES",
    "QTMicrostructureObservation",
    "QTMicrostructureMetadata",
    "QTFeatureV2CandidateBundle",
    "build_qt_v2_candidate_bundle",
]
