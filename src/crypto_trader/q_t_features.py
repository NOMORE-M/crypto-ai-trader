"""Isolated, synthetic-testable Q_t v1 candle feature construction.

This module is research-only. Production prediction, training, dashboard and
execution modules must not import it. A structurally eligible row is not proof
that its instrument belongs to the currently admitted historical cohort.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256

from .foundation import Instrument
from .market_intelligence import Candle

QT_FEATURE_SCHEMA_VERSION = 1
QT_TIMEFRAME = "5m"
QT_CANDLE_COUNT = 21
QT_BASE_CANDLE_COUNT = 12

QT_CONTINUOUS_FEATURE_NAMES: tuple[str, ...] = (
    "return_1",
    "return_3",
    "trend_strength",
    "rsi_fraction",
    "atr_fraction",
    "realised_volatility_20",
    "log_volume_ratio_20",
)
QT_MISSINGNESS_FEATURE_NAMES: tuple[str, ...] = tuple(
    f"{name}.is_missing" for name in QT_CONTINUOUS_FEATURE_NAMES
)
QT_VECTOR_FEATURE_NAMES: tuple[str, ...] = (
    *QT_CONTINUOUS_FEATURE_NAMES,
    *QT_MISSINGNESS_FEATURE_NAMES,
)

_ZERO = Decimal("0")
_ONE = Decimal("1")
_FIVE_MINUTES = timedelta(minutes=5)
_CANDLE_CLOSE_OFFSET = timedelta(milliseconds=1)
_MAXIMUM_QT_BASE_WIDTH = Decimal("0.01")
_MAXIMUM_FEATURE_RISE = Decimal("0.05") / Decimal("3")


class QTFeatureValidationError(ValueError):
    """Raised when the cutoff suffix cannot produce a valid Q_t feature row."""

    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code
        super().__init__(reason_code)


@dataclass(frozen=True, slots=True)
class QTFeatureContext:
    """Q_t eligibility context kept outside the 14 learned-vector columns."""

    eligible: bool
    base_low: Decimal
    base_high: Decimal
    base_width: Decimal
    base_start: datetime
    base_end: datetime
    base_low_candle_open_time: datetime
    feature_close_limit: Decimal


@dataclass(frozen=True, slots=True)
class QTFeatureRow:
    """Raw Q_t v1 feature values plus exact row identity and separate metadata."""

    feature_row_id: str
    instrument_identity: tuple[str, str, str, str]
    timeframe: str
    feature_as_of: datetime
    available_at: datetime
    raw_values: tuple[Decimal | None, ...]
    missingness_bits: tuple[bool, ...]
    q_t_context: QTFeatureContext

    @property
    def ordered_vector(self) -> tuple[Decimal | None, ...]:
        """Return seven raw values followed by seven unscaled 0/1 missing bits."""
        return (
            *self.raw_values,
            *(Decimal("1") if missing else _ZERO for missing in self.missingness_bits),
        )

    @property
    def feature_names(self) -> tuple[str, ...]:
        """Return the fixed v1 vector names; metadata is intentionally excluded."""
        return QT_VECTOR_FEATURE_NAMES


def build_qt_feature_row(
    candles: Sequence[Candle],
    *,
    feature_as_of: datetime,
    available_at: datetime,
) -> QTFeatureRow:
    """Build one eligible row using only the exact 21-candle suffix at a cutoff.

    Candles strictly after the feature cutoff are ignored, so appending future
    rows cannot change a historical feature row. available_at is the caller-
    supplied UTC time at which the completed feature candle was available; it
    must not precede the event-time cutoff.
    """
    cutoff = _normalise_timestamp(feature_as_of, "feature_as_of")
    received_at = _normalise_timestamp(available_at, "available_at")
    if received_at < cutoff:
        raise QTFeatureValidationError("feature_candle_not_yet_available")

    if not isinstance(candles, Sequence):
        raise QTFeatureValidationError("candles_must_be_a_sequence")
    if any(not isinstance(candle, Candle) for candle in candles):
        raise QTFeatureValidationError("invalid_candle_type")

    at_or_before_cutoff = tuple(
        candle
        for candle in candles
        if _normalise_timestamp(candle.close_time, "candle.close_time") <= cutoff
    )
    if not at_or_before_cutoff:
        raise QTFeatureValidationError("feature_candle_not_found_at_cutoff")
    if at_or_before_cutoff[-1].close_time != cutoff:
        raise QTFeatureValidationError("feature_candle_not_found_at_cutoff")
    if len(at_or_before_cutoff) < QT_CANDLE_COUNT:
        raise QTFeatureValidationError("insufficient_history")

    selected = at_or_before_cutoff[-QT_CANDLE_COUNT:]
    identity = _instrument_identity(selected[-1].instrument)
    _validate_supported_identity(selected[-1].instrument)
    _validate_candle_suffix(selected, identity, received_at, cutoff)

    feature_candle = selected[-1]
    feature_time = _normalise_timestamp(feature_candle.close_time, "feature_as_of")
    base = selected[-(QT_BASE_CANDLE_COUNT + 1) : -1]
    context = _build_qt_context(base, feature_candle)

    closes = tuple(candle.close for candle in selected)
    raw_values = _build_raw_values(selected, closes)
    missingness = tuple(value is None for value in raw_values)
    if len(raw_values) != len(QT_CONTINUOUS_FEATURE_NAMES):
        raise QTFeatureValidationError("invalid_feature_vector_width")
    if any(value is None for value in raw_values[:-1]):
        raise QTFeatureValidationError("required_feature_missing")

    payload = "\x1f".join((*identity, QT_TIMEFRAME, feature_time.isoformat()))
    feature_row_id = sha256(payload.encode("utf-8")).hexdigest()

    return QTFeatureRow(
        feature_row_id=feature_row_id,
        instrument_identity=identity,
        timeframe=QT_TIMEFRAME,
        feature_as_of=feature_time,
        available_at=received_at,
        raw_values=raw_values,
        missingness_bits=missingness,
        q_t_context=context,
    )


def _normalise_timestamp(value: datetime, name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise QTFeatureValidationError(f"{name}_must_be_timezone_aware")
    return value.astimezone(UTC)


def _instrument_identity(instrument: Instrument) -> tuple[str, str, str, str]:
    return (
        instrument.exchange_id,
        instrument.market_type,
        instrument.product_type,
        instrument.symbol,
    )


def _validate_supported_identity(instrument: Instrument) -> None:
    if (
        instrument.exchange_id != "binance"
        or instrument.market_type != "crypto"
        or instrument.product_type != "spot"
    ):
        raise QTFeatureValidationError("unsupported_instrument_identity")


def _validate_candle_suffix(
    candles: Sequence[Candle],
    expected_identity: tuple[str, str, str, str],
    available_at: datetime,
    feature_as_of: datetime,
) -> None:
    previous_open: datetime | None = None
    for candle in candles:
        if _instrument_identity(candle.instrument) != expected_identity:
            raise QTFeatureValidationError("instrument_identity_mismatch")
        if candle.timeframe != QT_TIMEFRAME:
            raise QTFeatureValidationError("timeframe_mismatch")

        open_time = _normalise_timestamp(candle.open_time, "candle.open_time")
        close_time = _normalise_timestamp(candle.close_time, "candle.close_time")
        if (
            open_time.minute % 5 != 0
            or open_time.second != 0
            or open_time.microsecond != 0
        ):
            raise QTFeatureValidationError("candle_open_not_utc_aligned")
        expected_close = open_time + _FIVE_MINUTES - _CANDLE_CLOSE_OFFSET
        if close_time != expected_close:
            raise QTFeatureValidationError("candle_close_boundary_invalid")
        if close_time > available_at or close_time > feature_as_of:
            raise QTFeatureValidationError("unfinished_or_future_candle")

        if previous_open is not None:
            expected_open = previous_open + _FIVE_MINUTES
            if open_time == previous_open:
                raise QTFeatureValidationError("duplicate_candle")
            if open_time < previous_open:
                raise QTFeatureValidationError("candle_order_invalid")
            if open_time != expected_open:
                raise QTFeatureValidationError("candle_gap")
        previous_open = open_time

        for name in ("open", "high", "low", "close"):
            value = getattr(candle, name)
            if not isinstance(value, Decimal) or not value.is_finite() or value <= _ZERO:
                raise QTFeatureValidationError(f"invalid_{name}")
        if candle.high < max(candle.open, candle.close, candle.low):
            raise QTFeatureValidationError("inconsistent_candle_high")
        if candle.low > min(candle.open, candle.close, candle.high):
            raise QTFeatureValidationError("inconsistent_candle_low")
        if (
            not isinstance(candle.base_volume, Decimal)
            or not candle.base_volume.is_finite()
            or candle.base_volume < _ZERO
        ):
            raise QTFeatureValidationError("invalid_base_volume")


def _build_qt_context(
    base: Sequence[Candle],
    feature_candle: Candle,
) -> QTFeatureContext:
    if len(base) != QT_BASE_CANDLE_COUNT:
        raise QTFeatureValidationError("invalid_qt_base_length")
    base_low = min(candle.low for candle in base)
    base_high = max(candle.high for candle in base)
    if base_low <= _ZERO:
        raise QTFeatureValidationError("invalid_qt_base_low")
    base_width = (base_high - base_low) / base_low
    if base_width > _MAXIMUM_QT_BASE_WIDTH:
        raise QTFeatureValidationError("qt_base_too_wide")

    feature_close_limit = base_low * (_ONE + _MAXIMUM_FEATURE_RISE)
    if feature_candle.close > feature_close_limit:
        raise QTFeatureValidationError("feature_close_above_qt_limit")
    low_candle = min(base, key=lambda candle: candle.low)
    return QTFeatureContext(
        eligible=True,
        base_low=base_low,
        base_high=base_high,
        base_width=base_width,
        base_start=_normalise_timestamp(base[0].open_time, "base_start"),
        base_end=_normalise_timestamp(base[-1].close_time, "base_end"),
        base_low_candle_open_time=_normalise_timestamp(
            low_candle.open_time,
            "base_low_candle_open_time",
        ),
        feature_close_limit=feature_close_limit,
    )


def _build_raw_values(
    candles: Sequence[Candle],
    closes: Sequence[Decimal],
) -> tuple[Decimal | None, ...]:
    return_1 = closes[-1] / closes[-2] - _ONE
    return_3 = closes[-1] / closes[-4] - _ONE

    sma_5 = _mean(closes[-5:])
    sma_20 = _mean(closes[-20:])
    if sma_20 <= _ZERO:
        raise QTFeatureValidationError("invalid_trend_denominator")
    trend_strength = sma_5 / sma_20 - _ONE

    rsi_fraction = _rsi_fraction(closes[-15:])
    atr_fraction = _atr_fraction(candles[-15:], closes[-1])
    realised_volatility = _realised_volatility_20(closes[-21:])
    volume_baseline = _mean(tuple(candle.base_volume for candle in candles[-21:-1]))
    if volume_baseline == _ZERO:
        log_volume_ratio: Decimal | None = None
    else:
        volume_ratio = candles[-1].base_volume / volume_baseline
        log_volume_ratio = (_ONE + volume_ratio).ln()

    values: tuple[Decimal | None, ...] = (
        return_1,
        return_3,
        trend_strength,
        rsi_fraction,
        atr_fraction,
        realised_volatility,
        log_volume_ratio,
    )
    for index, value in enumerate(values):
        if value is not None and not value.is_finite():
            raise QTFeatureValidationError(
                f"non_finite_feature_{QT_CONTINUOUS_FEATURE_NAMES[index]}"
            )
    return values


def _mean(values: Sequence[Decimal]) -> Decimal:
    if not values:
        raise QTFeatureValidationError("empty_feature_window")
    return sum(values, start=_ZERO) / Decimal(len(values))


def _rsi_fraction(closes: Sequence[Decimal]) -> Decimal:
    if len(closes) != 15:
        raise QTFeatureValidationError("rsi_window_must_be_15_closes")
    changes = tuple(closes[index] - closes[index - 1] for index in range(1, 15))
    gains = tuple(change if change > _ZERO else _ZERO for change in changes)
    losses = tuple(-change if change < _ZERO else _ZERO for change in changes)
    divisor = Decimal("14")
    average_gain = sum(gains, start=_ZERO) / divisor
    average_loss = sum(losses, start=_ZERO) / divisor
    if average_loss == _ZERO:
        return _ONE if average_gain > _ZERO else Decimal("0.5")
    relative_strength = average_gain / average_loss
    return _ONE - (_ONE / (_ONE + relative_strength))


def _atr_fraction(candles: Sequence[Candle], final_close: Decimal) -> Decimal:
    if len(candles) != 15:
        raise QTFeatureValidationError("atr_window_must_be_15_candles")
    true_ranges = tuple(
        max(
            candle.high - candle.low,
            abs(candle.high - previous.close),
            abs(candle.low - previous.close),
        )
        for previous, candle in zip(candles[:-1], candles[1:], strict=True)
    )
    average_true_range = sum(true_ranges, start=_ZERO) / Decimal("14")
    return average_true_range / final_close


def _realised_volatility_20(closes: Sequence[Decimal]) -> Decimal:
    if len(closes) != 21:
        raise QTFeatureValidationError("volatility_window_must_be_21_closes")
    returns = tuple(
        closes[index] / closes[index - 1] - _ONE
        for index in range(1, 21)
    )
    mean_return = _mean(returns)
    variance = sum(
        ((value - mean_return) ** 2 for value in returns),
        start=_ZERO,
    ) / Decimal("20")
    return variance.sqrt()
