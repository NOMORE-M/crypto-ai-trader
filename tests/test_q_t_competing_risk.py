from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from crypto_trader.q_t_competing_risk import (
    QTCompetingRiskError,
    QTHazardInterval,
    evaluate_qt_competing_risk_hazards,
)

ORIGIN = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)
FIVE_MINUTES = timedelta(minutes=5)
ONE_MILLISECOND = timedelta(milliseconds=1)


def interval(
    index: int,
    *,
    target: str = "0",
    stop: str = "0",
    origin: datetime = ORIGIN,
) -> QTHazardInterval:
    start = origin + FIVE_MINUTES * (index - 1)
    return QTHazardInterval(
        interval_index=index,
        interval_start_at=start,
        interval_end_at=start + FIVE_MINUTES - ONE_MILLISECOND,
        target_hazard=Decimal(target),
        stop_hazard=Decimal(stop),
    )


def evaluate(
    intervals: tuple[QTHazardInterval, ...],
    *,
    anchor: datetime = ORIGIN,
    available: datetime | None = None,
    horizon: timedelta = timedelta(minutes=15),
    tau: timedelta = FIVE_MINUTES,
):
    return evaluate_qt_competing_risk_hazards(
        intervals,
        episode_origin_at=ORIGIN,
        forecast_anchor_at=anchor,
        forecast_available_at=(
            available if available is not None else anchor - ONE_MILLISECOND
        ),
        horizon_duration=horizon,
        tau_duration=tau,
    )


def test_target_only_and_stop_only_paths_conserve_probability_mass() -> None:
    target_result = evaluate(
        (
            interval(1, target="0.2"),
            interval(2, target="0.25"),
            interval(3, target="0.5"),
        )
    )
    assert target_result.horizon.target_cif == Decimal("0.7")
    assert target_result.horizon.stop_cif == Decimal("0")
    assert target_result.horizon.survival == Decimal("0.3")
    assert (
        target_result.horizon.target_cif
        + target_result.horizon.stop_cif
        + target_result.horizon.survival
        == Decimal("1")
    )

    stop_result = evaluate(
        (
            interval(1, stop="0.2"),
            interval(2, stop="0.25"),
            interval(3, stop="0.5"),
        )
    )
    assert stop_result.horizon.target_cif == Decimal("0")
    assert stop_result.horizon.stop_cif == Decimal("0.7")
    assert stop_result.horizon.survival == Decimal("0.3")


def test_later_hazard_is_weighted_by_event_free_survival() -> None:
    result = evaluate(
        (
            interval(1, target="0.1", stop="0.1"),
            interval(2, target="0.25", stop="0.125"),
            interval(3),
        ),
        horizon=timedelta(minutes=15),
        tau=timedelta(minutes=10),
    )
    # First interval leaves 0.8 event-free survival. The second interval adds
    # 0.8*0.25 target mass and 0.8*0.125 stop mass.
    assert result.tau.target_cif == Decimal("0.3")
    assert result.tau.stop_cif == Decimal("0.2")
    assert result.tau.survival == Decimal("0.5")


def test_tau_score_excludes_a_bar_whose_time_interval_straddles_tau() -> None:
    result = evaluate(
        (
            interval(1, target="0.2", stop="0.1"),
            interval(2, target="0.3", stop="0.1"),
        ),
        horizon=timedelta(minutes=15),
        tau=timedelta(minutes=7),
    )
    assert result.tau.target_cif == Decimal("0.2")
    assert result.tau.stop_cif == Decimal("0.1")
    assert result.tau.survival == Decimal("0.7")
    assert result.tau_boundary_excluded is True
    assert result.tau_boundary_target_hazard == Decimal("0.3")
    assert result.tau_score_evaluable is False
    assert result.horizon_path_complete is False


def test_four_state_aggregate_matches_tau_and_full_horizon_cif() -> None:
    result = evaluate(
        (
            interval(1, target="0.2"),
            interval(2, target="0.1"),
            interval(3),
            interval(4, target="0.2", stop="0.2"),
        ),
        horizon=timedelta(minutes=20),
        tau=timedelta(minutes=10),
    )
    four_state = result.as_four_state_probabilities()
    assert four_state.early_target == Decimal("0.28")
    assert four_state.late_target == Decimal("0.144")
    assert four_state.stop_first == Decimal("0.144")
    assert four_state.no_event == Decimal("0.432")
    assert sum(
        (
            four_state.early_target,
            four_state.late_target,
            four_state.stop_first,
            four_state.no_event,
        ),
        Decimal("0"),
    ) == Decimal("1")


def test_aggregate_four_state_does_not_identify_interval_timing() -> None:
    early_concentrated = evaluate(
        (
            interval(1, target="0.2"),
            interval(2, target="0.1"),
            interval(3),
            interval(4, target="0.2", stop="0.2"),
        ),
        horizon=timedelta(minutes=20),
        tau=timedelta(minutes=10),
    )
    spread_across_early = evaluate(
        (
            interval(1, target="0.1"),
            interval(2, target="0.2"),
            interval(3),
            interval(4, target="0.2", stop="0.2"),
        ),
        horizon=timedelta(minutes=20),
        tau=timedelta(minutes=10),
    )
    assert (
        early_concentrated.as_four_state_probabilities()
        == spread_across_early.as_four_state_probabilities()
    )
    assert early_concentrated.steps[0].target_cif == Decimal("0.2")
    assert spread_across_early.steps[0].target_cif == Decimal("0.1")


def test_target_hazard_in_tau_boundary_bar_is_not_forced_early_or_late() -> None:
    result = evaluate(
        (
            interval(1, target="0.2"),
            interval(2),
            interval(3, target="0.1"),
            interval(4, target="0.2"),
        ),
        horizon=timedelta(minutes=20),
        tau=timedelta(minutes=10),
    )
    assert result.tau_boundary_excluded is True
    assert result.tau_boundary_target_hazard == Decimal("0.1")
    assert result.tau.target_cif == Decimal("0.2")
    assert result.tau_score_evaluable is False
    with pytest.raises(QTCompetingRiskError, match="tau_boundary_not_identifiable"):
        result.as_four_state_probabilities()


def test_same_candle_target_stop_collision_is_encoded_stop_first_upstream() -> None:
    # The Q_t labeler resolves a same-candle target/stop collision as stop_first.
    # Therefore this interval has stop hazard only, never both cause hazards.
    result = evaluate(
        (
            interval(1, stop="0.3"),
            interval(2),
            interval(3),
        )
    )
    assert result.horizon.target_cif == Decimal("0")
    assert result.horizon.stop_cif == Decimal("0.3")
    assert result.horizon.survival == Decimal("0.7")


def test_incomplete_horizon_is_right_censored_not_no_event() -> None:
    result = evaluate(
        (
            interval(1, target="0.1"),
            interval(2),
        ),
        horizon=timedelta(minutes=15),
        tau=FIVE_MINUTES,
    )
    assert result.horizon_path_complete is False
    assert result.horizon.target_cif == Decimal("0.1")
    assert result.horizon.survival == Decimal("0.9")
    with pytest.raises(QTCompetingRiskError, match="complete_paths"):
        result.as_four_state_probabilities()


def test_later_q_row_uses_absolute_episode_interval_index() -> None:
    anchor = ORIGIN + FIVE_MINUTES
    result = evaluate(
        (
            interval(2, target="0.25", origin=ORIGIN),
            interval(3, origin=ORIGIN),
            interval(4, origin=ORIGIN),
        ),
        anchor=anchor,
        available=anchor - ONE_MILLISECOND,
        horizon=timedelta(minutes=15),
        tau=FIVE_MINUTES,
    )
    assert result.steps[0].interval_index == 2
    assert result.tau.target_cif == Decimal("0.25")
    assert result.tau.survival == Decimal("0.75")


def test_later_q_row_cannot_reset_interval_index_to_one() -> None:
    anchor = ORIGIN + FIVE_MINUTES
    with pytest.raises(QTCompetingRiskError, match="index_gap_or_reset"):
        evaluate(
            (
                interval(1, target="0.25", origin=ORIGIN),
                interval(2, origin=ORIGIN),
                interval(3, origin=ORIGIN),
            ),
            anchor=anchor,
            available=anchor - ONE_MILLISECOND,
        )


def test_future_hazard_append_does_not_change_earlier_tau_score() -> None:
    prefix = (
        interval(1, target="0.2"),
        interval(2),
    )
    with_future = prefix + (interval(3, target="0.8"),)
    short = evaluate(
        prefix,
        horizon=timedelta(minutes=15),
        tau=FIVE_MINUTES,
    )
    extended = evaluate(
        with_future,
        horizon=timedelta(minutes=15),
        tau=FIVE_MINUTES,
    )
    assert short.tau == extended.tau
    assert short.horizon.target_cif != extended.horizon.target_cif


def test_hazard_bounds_reject_invalid_probability_and_joint_mass() -> None:
    with pytest.raises(QTCompetingRiskError, match="finite_probability"):
        interval(1, target="-0.01")
    with pytest.raises(QTCompetingRiskError, match="sum_exceeds_one"):
        interval(1, target="0.7", stop="0.4")


def test_interval_timestamps_and_horizon_grid_are_validated() -> None:
    with pytest.raises(QTCompetingRiskError, match="complete_5m_candle"):
        QTHazardInterval(
            interval_index=1,
            interval_start_at=ORIGIN,
            interval_end_at=ORIGIN + FIVE_MINUTES,
            target_hazard=Decimal("0.1"),
            stop_hazard=Decimal("0"),
        )
    with pytest.raises(QTCompetingRiskError, match="index_gap_or_reset"):
        evaluate((interval(1), interval(3), interval(4)))
    with pytest.raises(QTCompetingRiskError, match="tau_must_be_positive"):
        evaluate((interval(1), interval(2), interval(3)), tau=timedelta(0))
    with pytest.raises(QTCompetingRiskError, match="forecast_available_after"):
        evaluate(
            (interval(1), interval(2), interval(3)),
            available=ORIGIN + timedelta(seconds=1),
        )



def test_decimal_probability_mass_tolerates_long_horizon_rounding() -> None:
    target_hazard = "0.1234567890123456789012345678"
    stop_hazard = "0.2345678912345678912345678912"
    intervals = tuple(
        interval(index, target=target_hazard, stop=stop_hazard)
        for index in range(1, 289)
    )
    result = evaluate(
        intervals,
        horizon=timedelta(hours=24),
        tau=FIVE_MINUTES,
    )
    mass = (
        result.horizon.target_cif
        + result.horizon.stop_cif
        + result.horizon.survival
    )
    assert abs(mass - Decimal("1")) <= Decimal("1e-24")
