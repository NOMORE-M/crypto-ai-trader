from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256

import pytest

from crypto_trader.foundation import Instrument
from crypto_trader.market_intelligence import Candle
from crypto_trader.q_t_features import QTFeatureRow, build_qt_feature_row
from crypto_trader.q_t_labels import (
    DEFAULT_QT_HORIZONS,
    QT_FOUR_STATE_LABEL_CONTRACT_ID,
    QT_FOUR_STATE_LABEL_CONTRACT_VERSION,
    QTLabelBuildResult,
    QTLabelStatus,
    QTLabelValidationError,
    QTOutcomeLabel,
    QTOutcomeState,
    _classify_outcome_state,
    build_qt_outcome_labels,
    default_qt_tau_variants,
)

BASE = datetime(2026, 1, 1, tzinfo=UTC)
FIVE_MINUTES = timedelta(minutes=5)
ONE_MILLISECOND = timedelta(milliseconds=1)
ENTRY = Decimal("100")
TARGET = ENTRY * Decimal("1.05")
STOP = ENTRY * Decimal("0.94")


def make_instrument(symbol: str = "TEST/USDT") -> Instrument:
    return Instrument(
        exchange_id="binance",
        symbol=symbol,
        base_asset=symbol.split("/", maxsplit=1)[0],
        quote_asset="USDT",
        market_type="crypto",
        product_type="spot",
        supports_long=True,
        supports_short=False,
    )


def make_feature_row(feature_index: int = 20) -> QTFeatureRow:
    instrument = make_instrument()
    candles = tuple(
        Candle(
            instrument=instrument,
            timeframe="5m",
            open_time=BASE + FIVE_MINUTES * index,
            close_time=BASE + FIVE_MINUTES * index + FIVE_MINUTES - ONE_MILLISECOND,
            open=Decimal("100.5"),
            high=Decimal("101"),
            low=Decimal("100"),
            close=Decimal("100.5"),
            base_volume=Decimal("100"),
        )
        for index in range(feature_index - 20, feature_index + 1)
    )
    feature_as_of = candles[-1].close_time
    return build_qt_feature_row(
        candles,
        feature_as_of=feature_as_of,
        available_at=feature_as_of,
    )


def make_future(
    feature_row: QTFeatureRow,
    count: int,
    *,
    target_indices: tuple[int, ...] = (),
    stop_indices: tuple[int, ...] = (),
    entry: Decimal = ENTRY,
) -> tuple[Candle, ...]:
    anchor = feature_row.feature_as_of + ONE_MILLISECOND
    instrument = make_instrument()
    result: list[Candle] = []
    target = entry * Decimal("1.05")
    stop = entry * Decimal("0.94")
    for index in range(count):
        opened = anchor + FIVE_MINUTES * index
        high = target if index in target_indices else entry + Decimal("4")
        low = stop if index in stop_indices else entry - Decimal("1")
        result.append(
            Candle(
                instrument=instrument,
                timeframe="5m",
                open_time=opened,
                close_time=opened + FIVE_MINUTES - ONE_MILLISECOND,
                open=entry,
                high=high,
                low=low,
                close=entry,
                base_volume=Decimal("10"),
            )
        )
    return tuple(result)


def make_q_episode_id(
    feature_row: QTFeatureRow,
    episode_start_feature_as_of: datetime,
) -> str:
    """Simulate the full-grid evaluator's stable physical episode identifier."""
    payload = "\x1f".join(
        (
            *feature_row.instrument_identity,
            "5m",
            episode_start_feature_as_of.astimezone(UTC).isoformat(),
        )
    )
    return sha256(payload.encode("utf-8")).hexdigest()


def build_labels(
    feature_row: QTFeatureRow,
    candles: tuple[Candle, ...],
    *,
    available_at: datetime | None = None,
    horizons: tuple[tuple[str, timedelta], ...] = (("15m", timedelta(minutes=15)),),
    episode_start_feature_as_of: datetime | None = None,
    q_episode_id: str | None = None,
) -> QTLabelBuildResult:
    # This helper stands in for the evaluator in these synthetic tests. The
    # production labeler itself requires the evaluator-supplied ID explicitly.
    episode_start = (
        episode_start_feature_as_of
        if episode_start_feature_as_of is not None
        else feature_row.feature_as_of
    )
    supplied_episode_id = (
        q_episode_id
        if q_episode_id is not None
        else make_q_episode_id(feature_row, episode_start)
    )
    return build_qt_outcome_labels(
        feature_row,
        candles,
        q_episode_id=supplied_episode_id,
        available_at=(available_at if available_at is not None else candles[-1].close_time),
        episode_start_feature_as_of=episode_start,
        horizons=horizons,
    )


def only_label(result: QTLabelBuildResult) -> QTOutcomeLabel:
    assert len(result.labels) == 1
    return result.labels[0]



def test_interval_censored_four_state_label_contract_is_versioned() -> None:
    assert QT_FOUR_STATE_LABEL_CONTRACT_ID == "q_t_four_state_label_contract_v2"
    assert QT_FOUR_STATE_LABEL_CONTRACT_VERSION == 2

def test_target_before_stop_within_primary_tau_is_early_target() -> None:
    row = make_feature_row()
    future = make_future(row, 3, target_indices=(0,))
    label = only_label(build_labels(row, future))

    assert label.status is QTLabelStatus.LABELLED
    assert label.outcome_state is QTOutcomeState.EARLY_TARGET
    assert label.entry_anchor_at == future[0].open_time
    assert label.entry_anchor_at == row.feature_as_of + ONE_MILLISECOND
    assert label.entry_price == ENTRY
    assert label.target_price == TARGET
    assert label.stop_price == STOP
    assert label.target_touch_at == future[0].close_time
    assert label.target_touch_lower_bound_at == future[0].open_time
    assert label.target_touch_upper_bound_at == future[0].close_time
    assert label.stop_touch_at is None
    assert label.outcome_finalized_at == future[0].close_time
    assert label.observed_through == future[-1].close_time


def test_target_interval_overlapping_tau_boundary_is_excluded_not_forced_late() -> None:
    row = make_feature_row()
    future = make_future(row, 3, target_indices=(1,))
    label = only_label(build_labels(row, future))

    assert label.status is QTLabelStatus.EXCLUDED
    assert label.outcome_state is None
    assert label.exclusion_reason == "target_touch_time_overlaps_tau_boundary"
    assert label.target_touch_lower_bound_at == future[1].open_time
    assert label.target_touch_upper_bound_at == future[1].close_time
    assert label.target_touch_at == future[1].close_time


def test_target_interval_wholly_after_tau_is_late_target() -> None:
    row = make_feature_row()
    future = make_future(row, 3, target_indices=(2,))
    label = only_label(build_labels(row, future))

    assert label.status is QTLabelStatus.LABELLED
    assert label.outcome_state is QTOutcomeState.LATE_TARGET
    assert label.target_touch_lower_bound_at == future[2].open_time
    assert label.target_touch_upper_bound_at == future[2].close_time


def test_stop_only_path_is_stop_first() -> None:
    row = make_feature_row()
    future = make_future(row, 3, stop_indices=(0,))
    label = only_label(build_labels(row, future))

    assert label.outcome_state is QTOutcomeState.STOP_FIRST
    assert label.target_touch_at is None
    assert label.target_touch_lower_bound_at is None
    assert label.target_touch_upper_bound_at is None
    assert label.stop_touch_at == future[0].close_time
    assert label.outcome_finalized_at == future[0].close_time


def test_same_candle_target_stop_collision_remains_stop_first() -> None:
    row = make_feature_row()
    future = make_future(row, 3, target_indices=(0,), stop_indices=(0,))
    label = only_label(build_labels(row, future))

    assert label.outcome_state is QTOutcomeState.STOP_FIRST
    assert label.target_touch_lower_bound_at == future[0].open_time
    assert label.target_touch_upper_bound_at == future[0].close_time
    assert label.stop_touch_at == future[0].close_time


def test_complete_path_with_neither_barrier_is_no_event() -> None:
    row = make_feature_row()
    future = make_future(row, 3)
    label = only_label(build_labels(row, future))

    assert label.outcome_state is QTOutcomeState.NO_EVENT
    assert label.target_touch_at is None
    assert label.stop_touch_at is None
    assert label.outcome_finalized_at == future[-1].close_time
    assert label.horizon_end_at == future[-1].close_time + ONE_MILLISECOND


def test_exact_tau_boundary_is_inclusive() -> None:
    anchor = BASE
    tau = FIVE_MINUTES
    assert _classify_outcome_state(
        anchor=anchor,
        tau=tau,
        target_touch_lower_bound_at=anchor + tau,
        target_touch_upper_bound_at=anchor + tau,
        stop_touch_at=None,
    ) is QTOutcomeState.EARLY_TARGET
    assert _classify_outcome_state(
        anchor=anchor,
        tau=tau,
        target_touch_lower_bound_at=anchor + tau + ONE_MILLISECOND,
        target_touch_upper_bound_at=anchor + tau + ONE_MILLISECOND,
        stop_touch_at=None,
    ) is QTOutcomeState.LATE_TARGET
    assert _classify_outcome_state(
        anchor=anchor,
        tau=tau,
        target_touch_lower_bound_at=anchor + tau - ONE_MILLISECOND,
        target_touch_upper_bound_at=anchor + tau + ONE_MILLISECOND,
        stop_touch_at=None,
    ) is None


def test_target_on_last_candle_before_horizon_end_is_included() -> None:
    row = make_feature_row()
    future = make_future(row, 3, target_indices=(2,))
    label = only_label(build_labels(row, future))

    assert label.outcome_state is QTOutcomeState.LATE_TARGET
    assert label.target_touch_at == label.horizon_end_at - ONE_MILLISECOND
    assert label.target_touch_lower_bound_at == future[2].open_time


def test_target_on_candle_opening_at_horizon_endpoint_is_excluded_from_path() -> None:
    row = make_feature_row()
    future = make_future(row, 4, target_indices=(3,))
    label = only_label(build_labels(row, future))

    assert label.outcome_state is QTOutcomeState.NO_EVENT
    assert label.target_touch_at is None
    assert label.observed_through == future[2].close_time


def test_same_candle_target_and_stop_collision_is_always_stop_first() -> None:
    row = make_feature_row()
    future = make_future(row, 3, target_indices=(0,), stop_indices=(0,))
    label = only_label(build_labels(row, future))

    assert label.outcome_state is QTOutcomeState.STOP_FIRST
    assert label.target_touch_at == future[0].close_time
    assert label.stop_touch_at == future[0].close_time
    assert label.outcome_finalized_at == future[0].close_time


def test_target_after_an_earlier_stop_does_not_reverse_stop_first() -> None:
    row = make_feature_row()
    future = make_future(row, 3, target_indices=(1,), stop_indices=(0,))
    label = only_label(build_labels(row, future))

    assert label.outcome_state is QTOutcomeState.STOP_FIRST
    assert label.stop_touch_at == future[0].close_time
    assert label.target_touch_at == future[1].close_time
    assert label.outcome_finalized_at == future[0].close_time


def test_incomplete_horizon_is_censored_even_when_a_barrier_was_touched() -> None:
    row = make_feature_row()
    partial = make_future(row, 1, target_indices=(0,))
    label = only_label(
        build_labels(
            row,
            partial,
            available_at=partial[-1].close_time,
        )
    )

    assert label.status is QTLabelStatus.EXCLUDED
    assert label.outcome_state is None
    assert label.exclusion_reason == "incomplete_forward_horizon"
    assert label.outcome_finalized_at is None


@pytest.mark.parametrize(
    ("mutation", "reason"),
    [
        ("gap", "candle_gap"),
        ("duplicate", "duplicate_candle"),
        ("out_of_order", "candle_order_invalid"),
        ("identity", "instrument_identity_mismatch"),
        ("timeframe", "timeframe_mismatch"),
        ("short_close", "candle_close_boundary_invalid"),
        ("no_anchor", "next_candle_anchor_missing"),
    ],
)
def test_invalid_forward_paths_are_excluded_with_explicit_reasons(
    mutation: str,
    reason: str,
) -> None:
    row = make_feature_row()
    future = list(make_future(row, 3))
    if mutation == "gap":
        future = [future[0], future[2]]
    elif mutation == "duplicate":
        future.insert(1, future[0])
    elif mutation == "out_of_order":
        future[1], future[2] = future[2], future[1]
    elif mutation == "identity":
        future[1] = replace(future[1], instrument=make_instrument("OTHER/USDT"))
    elif mutation == "timeframe":
        future[1] = replace(future[1], timeframe="1m")
    elif mutation == "short_close":
        future[1] = replace(
            future[1],
            close_time=future[1].close_time - ONE_MILLISECOND,
        )
    elif mutation == "no_anchor":
        future = list(make_future(row, 3))[1:]

    result = build_labels(
        row,
        tuple(future),
        available_at=BASE + timedelta(days=2),
    )
    label = only_label(result)
    assert label.status is QTLabelStatus.EXCLUDED
    assert label.outcome_state is None
    assert label.exclusion_reason == reason
    assert result.exclusions[reason] == 1


def test_next_candle_anchor_not_yet_available_is_excluded() -> None:
    row = make_feature_row()
    future = make_future(row, 3)
    label = only_label(
        build_labels(
            row,
            future,
            available_at=row.feature_as_of,
        )
    )

    assert label.status is QTLabelStatus.EXCLUDED
    assert label.outcome_state is None
    assert label.exclusion_reason == "next_candle_anchor_not_available"



def test_label_availability_cannot_precede_feature_row_availability() -> None:
    row = make_feature_row()
    future = make_future(row, 3)
    delayed_feature_row = replace(
        row,
        available_at=row.feature_as_of + timedelta(minutes=1),
    )

    with pytest.raises(
        ValueError,
        match="available_at_precedes_feature_row_availability",
    ):
        build_labels(
            delayed_feature_row,
            future,
            available_at=delayed_feature_row.available_at - timedelta(milliseconds=1),
        )


def test_feature_cutoff_must_preserve_the_next_5m_open_boundary() -> None:
    row = make_feature_row()
    misaligned_row = replace(
        row,
        feature_as_of=row.feature_as_of + timedelta(seconds=1),
    )

    with pytest.raises(ValueError, match="feature_as_of_not_5m_aligned"):
        build_labels(
            misaligned_row,
            make_future(row, 3),
            available_at=make_future(row, 3)[-1].close_time,
        )


def test_non_aligned_horizon_endpoint_is_excluded_not_labelled() -> None:
    row = make_feature_row()
    future = make_future(row, 3)
    result = build_labels(
        row,
        future,
        horizons=(("7m", timedelta(minutes=7)),),
    )

    assert result.labels
    assert all(label.status is QTLabelStatus.EXCLUDED for label in result.labels)
    assert all(label.outcome_state is None for label in result.labels)
    assert {label.exclusion_reason for label in result.labels} == {
        "horizon_not_5m_aligned"
    }


def test_invalid_or_zero_forward_price_is_excluded() -> None:
    row = make_feature_row()
    future = list(make_future(row, 3))
    object.__setattr__(future[1], "low", Decimal("0"))
    label = only_label(build_labels(row, tuple(future)))

    assert label.status is QTLabelStatus.EXCLUDED
    assert label.outcome_state is None
    assert label.exclusion_reason == "invalid_or_non_positive_price"


def test_decimal_barriers_use_the_exact_entry_open_without_float_conversion() -> None:
    row = make_feature_row()
    entry = Decimal("123.45")
    future = make_future(row, 3, entry=entry, target_indices=(0,))
    label = only_label(build_labels(row, future))

    assert label.entry_price == entry
    assert label.target_price == entry * Decimal("1.05")
    assert label.stop_price == entry * Decimal("0.94")
    assert label.target_price == Decimal("129.6225")
    assert label.stop_price == Decimal("116.0430")


def test_feature_candle_is_not_part_of_the_forward_barrier_path() -> None:
    row = make_feature_row()
    future = make_future(row, 3)
    feature_candle = Candle(
        instrument=make_instrument(),
        timeframe="5m",
        open_time=row.feature_as_of - FIVE_MINUTES + ONE_MILLISECOND,
        close_time=row.feature_as_of,
        open=ENTRY,
        high=Decimal("200"),
        low=Decimal("1"),
        close=ENTRY,
        base_volume=Decimal("10"),
    )
    label = only_label(build_labels(row, (feature_candle, *future)))

    assert row.feature_as_of < label.entry_anchor_at
    assert label.target_touch_at is None
    assert label.stop_touch_at is None
    assert label.outcome_state is QTOutcomeState.NO_EVENT


def test_labeler_requires_evaluator_supplied_episode_id_and_episode_start() -> None:
    row = make_feature_row()
    future = make_future(row, 3)
    available_at = future[-1].close_time
    episode_start = row.feature_as_of
    supplied_id = make_q_episode_id(row, episode_start)

    with pytest.raises(TypeError, match="q_episode_id"):
        build_qt_outcome_labels(
            row,
            future,
            available_at=available_at,
            episode_start_feature_as_of=episode_start,
        )

    with pytest.raises(TypeError, match="episode_start_feature_as_of"):
        build_qt_outcome_labels(
            row,
            future,
            q_episode_id=supplied_id,
            available_at=available_at,
        )


def test_labeler_rejects_malformed_evaluator_episode_id() -> None:
    row = make_feature_row()
    future = make_future(row, 3)

    with pytest.raises(QTLabelValidationError, match="q_episode_id_invalid"):
        build_labels(
            row,
            future,
            q_episode_id="not-a-sha256-id",
            episode_start_feature_as_of=row.feature_as_of,
        )


def test_adjacent_rows_reuse_evaluator_episode_id_and_rearmed_episode_differs() -> None:
    first_row = make_feature_row()
    adjacent_row = make_feature_row(feature_index=21)
    episode_start = first_row.feature_as_of
    supplied_episode_id = make_q_episode_id(first_row, episode_start)

    first_result = build_labels(
        first_row,
        make_future(first_row, 3, target_indices=(0,)),
        q_episode_id=supplied_episode_id,
        episode_start_feature_as_of=episode_start,
    )
    adjacent_result = build_labels(
        adjacent_row,
        make_future(adjacent_row, 3, target_indices=(0,)),
        q_episode_id=supplied_episode_id,
        episode_start_feature_as_of=episode_start,
    )

    first_label = only_label(first_result)
    adjacent_label = only_label(adjacent_result)
    assert first_row.feature_row_id != adjacent_row.feature_row_id
    assert first_label.q_episode_id == supplied_episode_id
    assert adjacent_label.q_episode_id == supplied_episode_id
    assert first_label.event_evaluation_id == adjacent_label.event_evaluation_id
    assert first_label.label_id != adjacent_label.label_id
    assert first_label.feature_row_id != adjacent_label.feature_row_id

    # A later eligible row after the evaluator's reset/re-arm boundary starts
    # a new physical episode and is supplied a distinct episode ID.
    rearmed_row = make_feature_row(feature_index=35)
    rearmed_episode_start = rearmed_row.feature_as_of
    rearmed_episode_id = make_q_episode_id(rearmed_row, rearmed_episode_start)
    rearmed_label = only_label(
        build_labels(
            rearmed_row,
            make_future(rearmed_row, 3, target_indices=(0,)),
            q_episode_id=rearmed_episode_id,
            episode_start_feature_as_of=rearmed_episode_start,
        )
    )
    assert rearmed_episode_id != supplied_episode_id
    assert rearmed_label.q_episode_id == rearmed_episode_id
    assert rearmed_label.event_evaluation_id != first_label.event_evaluation_id


def test_q_episode_identity_is_horizon_neutral_and_event_ids_are_horizon_tau_specific() -> None:
    row = make_feature_row()
    episode_start = row.feature_as_of - FIVE_MINUTES
    future = make_future(row, 6, target_indices=(0,))
    result = build_labels(
        row,
        future,
        available_at=future[-1].close_time,
        horizons=(
            ("15m", timedelta(minutes=15)),
            ("30m", timedelta(minutes=30)),
        ),
        episode_start_feature_as_of=episode_start,
    )

    assert len({label.q_episode_id for label in result.labels}) == 1
    assert len({label.event_evaluation_id for label in result.labels}) == len(result.labels)
    expected_payload = "\x1f".join(
        (*row.instrument_identity, "5m", episode_start.isoformat())
    )
    expected_episode_id = sha256(expected_payload.encode("utf-8")).hexdigest()
    assert {label.q_episode_id for label in result.labels} == {expected_episode_id}
    assert all(
        label.event_evaluation_id.startswith(expected_episode_id + "|")
        for label in result.labels
    )
    assert all(label.feature_row_id == row.feature_row_id for label in result.labels)


def test_default_horizons_match_the_eight_frozen_5m_base_durations() -> None:
    assert tuple(name for name, _duration in DEFAULT_QT_HORIZONS) == (
        "15m",
        "30m",
        "1h",
        "4h",
        "8h",
        "12h",
        "18h",
        "24h",
    )
    assert all(
        duration.total_seconds() % FIVE_MINUTES.total_seconds() == 0
        for _name, duration in DEFAULT_QT_HORIZONS
    )


def test_tau_candidate_variants_are_deduplicated_but_remain_distinct() -> None:
    variants = default_qt_tau_variants(
        (
            ("15m", timedelta(minutes=15)),
            ("30m", timedelta(minutes=30)),
            ("1h", timedelta(hours=1)),
        )
    )

    assert variants["15m"] == (
        ("primary_min_h3_15m", timedelta(minutes=5)),
    )
    assert variants["30m"] == (
        ("primary_min_h3_15m", timedelta(minutes=10)),
        ("fixed_5m", timedelta(minutes=5)),
        ("fixed_15m", timedelta(minutes=15)),
    )
    assert variants["1h"] == (
        ("primary_min_h3_15m", timedelta(minutes=15)),
        ("horizon_third", timedelta(minutes=20)),
        ("fixed_5m", timedelta(minutes=5)),
        ("fixed_30m", timedelta(minutes=30)),
    )


def test_same_q_episode_gets_separate_labels_for_each_horizon_and_tau() -> None:
    row = make_feature_row()
    future = make_future(row, 6, target_indices=(0,))
    result = build_labels(
        row,
        future,
        available_at=future[-1].close_time,
        horizons=(
            ("15m", timedelta(minutes=15)),
            ("30m", timedelta(minutes=30)),
        ),
    )

    fifteen = [item for item in result.labels if item.horizon_name == "15m"]
    thirty = [item for item in result.labels if item.horizon_name == "30m"]
    assert len(fifteen) == 1
    assert len(thirty) == 3
    assert {item.q_episode_id for item in result.labels} == {fifteen[0].q_episode_id}
    assert len({item.event_evaluation_id for item in result.labels}) == 4
    assert all(item.outcome_state is QTOutcomeState.EARLY_TARGET for item in result.labels)


@pytest.mark.parametrize(
    (
        "target_lower_offset",
        "target_upper_offset",
        "stop_offset",
        "expected_five_minute",
        "expected_ten_minute",
    ),
    (
        (
            timedelta(minutes=4), timedelta(minutes=4), None,
            QTOutcomeState.EARLY_TARGET, QTOutcomeState.EARLY_TARGET,
        ),
        (
            timedelta(minutes=9), timedelta(minutes=9), None,
            QTOutcomeState.LATE_TARGET, QTOutcomeState.EARLY_TARGET,
        ),
        (timedelta(minutes=4), timedelta(minutes=6), None, None, QTOutcomeState.EARLY_TARGET),
        (None, None, timedelta(minutes=2), QTOutcomeState.STOP_FIRST, QTOutcomeState.STOP_FIRST),
        (None, None, None, QTOutcomeState.NO_EVENT, QTOutcomeState.NO_EVENT),
    ),
)
def test_fixed_horizon_nested_tau_classification_never_demotes_definite_early(
    target_lower_offset: timedelta | None,
    target_upper_offset: timedelta | None,
    stop_offset: timedelta | None,
    expected_five_minute: QTOutcomeState | None,
    expected_ten_minute: QTOutcomeState | None,
) -> None:
    lower = BASE + target_lower_offset if target_lower_offset is not None else None
    upper = BASE + target_upper_offset if target_upper_offset is not None else None
    stop = BASE + stop_offset if stop_offset is not None else None
    five_minute = _classify_outcome_state(
        anchor=BASE, tau=FIVE_MINUTES,
        target_touch_lower_bound_at=lower,
        target_touch_upper_bound_at=upper,
        stop_touch_at=stop,
    )
    ten_minute = _classify_outcome_state(
        anchor=BASE, tau=timedelta(minutes=10),
        target_touch_lower_bound_at=lower,
        target_touch_upper_bound_at=upper,
        stop_touch_at=stop,
    )
    assert five_minute is expected_five_minute
    assert ten_minute is expected_ten_minute
    if five_minute is QTOutcomeState.EARLY_TARGET:
        assert ten_minute is QTOutcomeState.EARLY_TARGET


def test_nested_horizon_no_event_can_become_late_target_on_same_episode() -> None:
    row = make_feature_row()
    future = make_future(row, 6, target_indices=(4,))
    result = build_labels(
        row, future, available_at=future[-1].close_time,
        horizons=(("15m", timedelta(minutes=15)), ("30m", timedelta(minutes=30))),
    )
    fifteen = [item for item in result.labels if item.horizon_name == "15m"]
    thirty = [item for item in result.labels if item.horizon_name == "30m"]
    assert len(fifteen) == 1
    assert len(thirty) == 3
    assert fifteen[0].outcome_state is QTOutcomeState.NO_EVENT
    assert all(item.outcome_state is QTOutcomeState.LATE_TARGET for item in thirty)
    assert {item.q_episode_id for item in result.labels} == {fifteen[0].q_episode_id}
    assert len({item.event_evaluation_id for item in result.labels}) == 4


def test_nested_horizon_preserves_first_stop_before_later_target() -> None:
    row = make_feature_row()
    future = make_future(row, 6, target_indices=(4,), stop_indices=(1,))
    result = build_labels(
        row, future, available_at=future[-1].close_time,
        horizons=(("15m", timedelta(minutes=15)), ("30m", timedelta(minutes=30))),
    )
    assert result.labels
    assert all(item.status is QTLabelStatus.LABELLED for item in result.labels)
    assert all(item.outcome_state is QTOutcomeState.STOP_FIRST for item in result.labels)
    assert len({item.q_episode_id for item in result.labels}) == 1

def test_missing_tail_candles_with_elapsed_horizon_are_excluded_not_negative() -> None:
    row = make_feature_row()
    partial = make_future(row, 2)
    available_after_expiry = partial[-1].close_time + FIVE_MINUTES
    label = only_label(
        build_labels(
            row,
            partial,
            available_at=available_after_expiry,
        )
    )

    assert label.status is QTLabelStatus.EXCLUDED
    assert label.outcome_state is None
    assert label.exclusion_reason == "missing_forward_candles"
    assert label.outcome_finalized_at is None
