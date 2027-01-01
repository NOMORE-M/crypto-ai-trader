#!/usr/bin/env python3
"""Synthetic-only buy-pressure / price-response formula diagnostic.

This research helper consumes one completed candle and its exact prior close.
It is not imported by production inference, feature construction or trading.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, DecimalException
from enum import StrEnum


class BuyPressureStatus(StrEnum):
    EVALUABLE = "EVALUABLE"
    NOT_EVALUABLE = "NOT_EVALUABLE"


@dataclass(frozen=True, slots=True)
class BuyPressureResponseEvidence:
    instrument_id: str
    feature_row_id: str
    previous_close_row_id: str
    previous_close_instrument_id: str
    candle_open_at: datetime | None
    candle_close_at: datetime | None
    previous_close_candle_close_at: datetime | None
    previous_close_available_at: datetime | None
    feature_available_at: datetime | None
    feature_row_as_of: datetime | None
    open_price: Decimal | None
    high_price: Decimal | None
    low_price: Decimal | None
    close_price: Decimal | None
    previous_close: Decimal | None
    quote_volume: Decimal | None
    taker_buy_quote_volume: Decimal | None


@dataclass(frozen=True, slots=True)
class BuyPressureResponseResult:
    status: BuyPressureStatus
    reason: str | None
    signed_buy_imbalance: Decimal | None
    close_to_close_return: Decimal | None
    normalized_true_range: Decimal | None
    response_fraction: Decimal | None
    accepted_component: Decimal | None
    unrewarded_component: Decimal | None


def calculate_buy_pressure_response(
    evidence: BuyPressureResponseEvidence,
) -> BuyPressureResponseResult:
    """Calculate the complementary accepted / unrewarded positive-flow split."""

    def not_evaluable(reason: str) -> BuyPressureResponseResult:
        return BuyPressureResponseResult(
            BuyPressureStatus.NOT_EVALUABLE,
            reason,
            None,
            None,
            None,
            None,
            None,
            None,
        )

    identities = (
        evidence.instrument_id,
        evidence.feature_row_id,
        evidence.previous_close_row_id,
        evidence.previous_close_instrument_id,
    )
    if any(not isinstance(value, str) or not value.strip() for value in identities):
        return not_evaluable("row_or_instrument_identity_missing")
    if (
        evidence.previous_close_instrument_id != evidence.instrument_id
        or evidence.previous_close_row_id == evidence.feature_row_id
    ):
        return not_evaluable("previous_close_row_identity_mismatch")

    candle_open = evidence.candle_open_at
    candle_close = evidence.candle_close_at
    previous_candle_close = evidence.previous_close_candle_close_at
    previous_available = evidence.previous_close_available_at
    feature_available = evidence.feature_available_at
    row_as_of = evidence.feature_row_as_of
    if (
        not isinstance(candle_open, datetime)
        or not isinstance(candle_close, datetime)
        or not isinstance(previous_candle_close, datetime)
        or not isinstance(previous_available, datetime)
        or not isinstance(feature_available, datetime)
        or not isinstance(row_as_of, datetime)
    ):
        return not_evaluable("point_in_time_availability_missing_or_naive")
    if (
        candle_open.tzinfo is None
        or candle_open.utcoffset() is None
        or candle_close.tzinfo is None
        or candle_close.utcoffset() is None
        or previous_candle_close.tzinfo is None
        or previous_candle_close.utcoffset() is None
        or previous_available.tzinfo is None
        or previous_available.utcoffset() is None
        or feature_available.tzinfo is None
        or feature_available.utcoffset() is None
        or row_as_of.tzinfo is None
        or row_as_of.utcoffset() is None
    ):
        return not_evaluable("point_in_time_availability_missing_or_naive")
    if not (
        previous_candle_close <= previous_available
        and previous_available <= candle_open
        and candle_open < candle_close
        and candle_close <= feature_available
        and feature_available <= row_as_of
    ):
        return not_evaluable("point_in_time_availability_order_invalid")

    open_price = evidence.open_price
    high = evidence.high_price
    low = evidence.low_price
    close = evidence.close_price
    previous_close = evidence.previous_close
    if (
        not isinstance(open_price, Decimal)
        or not isinstance(high, Decimal)
        or not isinstance(low, Decimal)
        or not isinstance(close, Decimal)
        or not isinstance(previous_close, Decimal)
    ):
        return not_evaluable("ohlc_or_previous_close_missing_or_non_finite")
    price_values = (open_price, high, low, close, previous_close)
    if any(not value.is_finite() for value in price_values):
        return not_evaluable("ohlc_or_previous_close_missing_or_non_finite")
    if any(value <= 0 for value in price_values):
        return not_evaluable("ohlc_or_previous_close_must_be_positive")
    if high < low or high < max(open_price, close) or low > min(open_price, close):
        return not_evaluable("ohlc_geometry_invalid")

    quote_volume = evidence.quote_volume
    taker_buy_quote_volume = evidence.taker_buy_quote_volume
    if (
        not isinstance(quote_volume, Decimal)
        or not isinstance(taker_buy_quote_volume, Decimal)
    ):
        return not_evaluable("quote_volume_evidence_missing_or_non_finite")
    if not quote_volume.is_finite() or not taker_buy_quote_volume.is_finite():
        return not_evaluable("quote_volume_evidence_missing_or_non_finite")
    if quote_volume <= 0 or taker_buy_quote_volume < 0:
        return not_evaluable("quote_volume_domain_invalid")
    if taker_buy_quote_volume > quote_volume:
        return not_evaluable("taker_buy_quote_volume_exceeds_quote_volume")

    true_range = max(
        high - low,
        abs(high - previous_close),
        abs(low - previous_close),
    )
    if true_range <= 0:
        return not_evaluable("zero_true_range")
    normalized_true_range = true_range / previous_close

    try:
        signed_imbalance = (
            Decimal(2) * taker_buy_quote_volume / quote_volume
        ) - Decimal(1)
        close_return = (close / previous_close).ln()
        response_fraction = min(
            max(close_return / normalized_true_range, Decimal(0)),
            Decimal(1),
        )
    except DecimalException:
        return not_evaluable("decimal_calculation_invalid")

    positive_imbalance = max(signed_imbalance, Decimal(0))
    accepted = positive_imbalance * response_fraction
    unrewarded = positive_imbalance - accepted
    return BuyPressureResponseResult(
        BuyPressureStatus.EVALUABLE,
        None,
        signed_imbalance,
        close_return,
        normalized_true_range,
        response_fraction,
        accepted,
        unrewarded,
    )
