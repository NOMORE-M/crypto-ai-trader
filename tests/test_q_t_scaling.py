from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from crypto_trader.q_t_features import (
    QT_CONTINUOUS_FEATURE_NAMES,
    QT_FEATURE_SCHEMA_VERSION,
    QT_MISSINGNESS_FEATURE_NAMES,
    QT_VECTOR_FEATURE_NAMES,
    QTFeatureContext,
    QTFeatureRow,
)
from crypto_trader.q_t_features_v2 import (
    QT_FEATURE_V2_CANDIDATE_SCHEMA_ID,
    QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION,
    QT_V2_CONTINUOUS_FEATURE_NAMES,
    QT_V2_MISSINGNESS_FEATURE_NAMES,
    QT_V2_VECTOR_FEATURE_NAMES,
    QTFeatureV2CandidateBundle,
    QTMicrostructureMetadata,
)
from crypto_trader.q_t_scaling import (
    QT_FEATURE_V1_SCHEMA_ID,
    QTFeatureScaler,
    QTScalingValidationError,
    QTTrainingRows,
    fit_qt_feature_scaler,
    make_qt_training_rows,
    to_qt_scaling_row,
)

BASE = datetime(2026, 1, 1, tzinfo=UTC)
IDENTITY = ("binance", "crypto", "spot", "TEST/USDT")
CONTEXT = QTFeatureContext(
    eligible=True,
    base_low=Decimal("100"),
    base_high=Decimal("100.5"),
    base_width=Decimal("0.005"),
    base_start=BASE,
    base_end=BASE + timedelta(minutes=60),
    base_low_candle_open_time=BASE,
    feature_close_limit=Decimal("100.1"),
)
EMPTY_MICROSTRUCTURE = QTMicrostructureMetadata(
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


def make_v1_row(
    row_number: int,
    values: tuple[Decimal | None, ...],
    missing: tuple[bool, ...],
    *,
    symbol: str = "TEST/USDT",
) -> QTFeatureRow:
    return QTFeatureRow(
        feature_row_id=f"v1-row-{row_number}",
        instrument_identity=("binance", "crypto", "spot", symbol),
        timeframe="5m",
        feature_as_of=BASE + timedelta(minutes=5 * row_number),
        available_at=BASE + timedelta(minutes=5 * row_number, seconds=1),
        raw_values=values,
        missingness_bits=missing,
        q_t_context=CONTEXT,
    )


def make_v2_row(
    row_number: int,
    values: tuple[Decimal | None, ...],
    missing: tuple[bool, ...],
    *,
    symbol: str = "TEST/USDT",
) -> QTFeatureV2CandidateBundle:
    return QTFeatureV2CandidateBundle(
        feature_row_id=f"v2-row-{row_number}",
        instrument_identity=("binance", "crypto", "spot", symbol),
        timeframe="5m",
        feature_candle_open_time=BASE + timedelta(minutes=5 * row_number),
        feature_as_of=BASE + timedelta(minutes=5 * row_number + 5) - timedelta(milliseconds=1),
        available_at=BASE + timedelta(minutes=5 * row_number + 5),
        raw_values=values,
        missingness_bits=missing,
        missing_reasons=tuple("synthetic_missing" if bit else None for bit in missing),
        q_t_context=CONTEXT,
        microstructure=EMPTY_MICROSTRUCTURE,
    )


def make_v1_values(
    first: Decimal,
    *,
    last: Decimal | None = Decimal("4"),
    last_missing: bool = False,
) -> tuple[tuple[Decimal | None, ...], tuple[bool, ...]]:
    return (
        (
            first,
            Decimal("2"),
            Decimal("4"),
            Decimal("5"),
            Decimal("6"),
            Decimal("0"),
            last,
        ),
        (False, False, False, False, False, False, last_missing),
    )


def test_v1_schema_adapter_and_fixed_14_column_identity() -> None:
    values, bits = make_v1_values(Decimal("1"))
    row = to_qt_scaling_row(make_v1_row(1, values, bits))

    assert row.schema_id == QT_FEATURE_V1_SCHEMA_ID == "q_t_feature_v1"
    assert row.schema_version == QT_FEATURE_SCHEMA_VERSION == 1
    assert row.continuous_feature_names == QT_CONTINUOUS_FEATURE_NAMES
    assert row.missingness_feature_names == QT_MISSINGNESS_FEATURE_NAMES
    assert row.feature_names == QT_VECTOR_FEATURE_NAMES
    assert len(row.feature_names) == 14
    assert row.raw_values == values
    assert row.missingness_bits == bits


def test_v2_schema_adapter_and_fixed_six_column_identity() -> None:
    row = to_qt_scaling_row(
        make_v2_row(
            1,
            (Decimal("0.5"), Decimal("0.75"), None),
            (False, False, True),
        )
    )

    assert row.schema_id == QT_FEATURE_V2_CANDIDATE_SCHEMA_ID
    assert row.schema_version == QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION == 2
    assert row.continuous_feature_names == QT_V2_CONTINUOUS_FEATURE_NAMES
    assert row.missingness_feature_names == QT_V2_MISSINGNESS_FEATURE_NAMES
    assert row.feature_names == QT_V2_VECTOR_FEATURE_NAMES
    assert len(row.feature_names) == 6
    assert row.raw_values == (Decimal("0.5"), Decimal("0.75"), None)
    assert row.missingness_bits == (False, False, True)


def test_population_standard_deviation_uses_only_non_missing_training_values() -> None:
    rows = [
        make_v1_row(
            index,
            (
                value,
                Decimal("2"),
                Decimal("4"),
                Decimal("5"),
                Decimal("6"),
                Decimal("0"),
                Decimal("4"),
            ),
            (False, False, False, False, False, False, False),
        )
        for index, value in enumerate((Decimal("1"), Decimal("2"), Decimal("3")), start=1)
    ]

    scaler = fit_qt_feature_scaler(make_qt_training_rows(rows))

    assert scaler.means[0] == Decimal("2")
    assert scaler.non_missing_counts[0] == 3
    assert scaler.scales[0] == Decimal("0.8164965809277260327324280249")
    assert scaler.scales[0] != Decimal("1")


def test_missing_training_value_is_excluded_from_mean_and_imputed_with_train_mean() -> None:
    values_one, bits_one = make_v1_values(Decimal("1"), last=None, last_missing=True)
    values_two, bits_two = make_v1_values(Decimal("3"), last=Decimal("8"))
    values_three, bits_three = make_v1_values(Decimal("5"), last=Decimal("12"))
    training = make_qt_training_rows(
        [
            make_v1_row(1, values_one, bits_one),
            make_v1_row(2, values_two, bits_two),
            make_v1_row(3, values_three, bits_three),
        ]
    )

    scaler = fit_qt_feature_scaler(training)
    transformed_missing = scaler.transform(training.rows[0])

    assert scaler.means[0] == Decimal("3")
    assert scaler.non_missing_counts[0] == 3
    assert scaler.means[6] == Decimal("10")
    assert scaler.non_missing_counts[6] == 2
    assert transformed_missing.values[0] == (
        Decimal("1") - scaler.means[0]
    ) / scaler.scales[0]
    assert transformed_missing.values[6] == Decimal("0")
    assert transformed_missing.values[13] == Decimal("1")


def test_missingness_bits_remain_unscaled_for_present_and_missing_values() -> None:
    values_one, bits_one = make_v1_values(Decimal("1"), last=None, last_missing=True)
    values_two, bits_two = make_v1_values(Decimal("3"), last=Decimal("8"))
    training = make_qt_training_rows(
        [make_v1_row(1, values_one, bits_one), make_v1_row(2, values_two, bits_two)]
    )
    scaler = fit_qt_feature_scaler(training)

    present = scaler.transform(training.rows[1])
    missing = scaler.transform(training.rows[0])

    assert present.values[7:] == (Decimal("0"),) * 7
    assert missing.values[7:] == (Decimal("0"),) * 6 + (Decimal("1"),)


def test_v2_bundle_scales_three_continuous_values_and_preserves_three_bits() -> None:
    train = make_qt_training_rows(
        [
            make_v2_row(
                1,
                (Decimal("0"), Decimal("0.25"), None),
                (False, False, True),
            ),
            make_v2_row(
                2,
                (Decimal("1"), Decimal("0.75"), Decimal("2")),
                (False, False, False),
            ),
        ]
    )

    scaler = fit_qt_feature_scaler(train)
    result = scaler.transform(train.rows[0])

    assert scaler.schema_id == QT_FEATURE_V2_CANDIDATE_SCHEMA_ID
    assert scaler.means == (Decimal("0.5"), Decimal("0.5"), Decimal("2"))
    assert scaler.scales == (Decimal("0.5"), Decimal("0.25"), Decimal("1"))
    assert result.values == (
        Decimal("-1"),
        Decimal("-1"),
        Decimal("0"),
        Decimal("0"),
        Decimal("0"),
        Decimal("1"),
    )
    assert result.feature_names == QT_V2_VECTOR_FEATURE_NAMES


def test_zero_dispersion_uses_scale_one_and_transform_does_not_clip() -> None:
    rows = [
        make_v1_row(
            index,
            (
                Decimal("5"),
                Decimal("2"),
                Decimal("4"),
                Decimal("5"),
                Decimal("6"),
                Decimal("0"),
                Decimal("4"),
            ),
            (False, False, False, False, False, False, False),
        )
        for index in (1, 2)
    ]
    scaler = fit_qt_feature_scaler(make_qt_training_rows(rows))
    unseen_values, unseen_bits = make_v1_values(Decimal("100"))
    unseen = to_qt_scaling_row(make_v1_row(3, unseen_values, unseen_bits))

    result = scaler.transform(unseen)

    assert scaler.means[0] == Decimal("5")
    assert scaler.scales[0] == Decimal("1")
    assert result.values[0] == Decimal("95")
    assert result.values[0] > Decimal("1")


def test_transform_of_validation_test_or_unseen_instrument_never_updates_fit_state() -> None:
    first_values, first_bits = make_v1_values(Decimal("0"))
    second_values, second_bits = make_v1_values(Decimal("2"))
    training = make_qt_training_rows(
        [
            make_v1_row(1, first_values, first_bits),
            make_v1_row(2, second_values, second_bits),
        ]
    )
    scaler = fit_qt_feature_scaler(training)
    fitted_means = scaler.means
    fitted_scales = scaler.scales
    fitted_counts = scaler.non_missing_counts

    held_out_values, held_out_bits = make_v1_values(Decimal("1000000"))
    held_out = to_qt_scaling_row(
        make_v1_row(3, held_out_values, held_out_bits, symbol="UNSEEN/USDT")
    )
    transformed = scaler.transform(held_out)

    assert transformed.values[0] == Decimal("999999")
    assert scaler.means == fitted_means
    assert scaler.scales == fitted_scales
    assert scaler.non_missing_counts == fitted_counts
    assert scaler.training_row_count == 2


def test_fit_api_requires_explicit_training_rows_container() -> None:
    values, bits = make_v1_values(Decimal("1"))
    row = to_qt_scaling_row(make_v1_row(1, values, bits))

    with pytest.raises(QTScalingValidationError, match="fit_requires_qt_training_rows"):
        fit_qt_feature_scaler((row,))  # type: ignore[arg-type]


def test_training_container_rejects_validation_or_test_partition() -> None:
    values, bits = make_v1_values(Decimal("1"))
    row = to_qt_scaling_row(make_v1_row(1, values, bits))

    with pytest.raises(QTScalingValidationError, match="fit_requires_training_rows"):
        QTTrainingRows(rows=(row,), dataset_partition="validation")


def test_all_missing_training_column_fails_instead_of_inventing_a_mean() -> None:
    values, bits = make_v1_values(Decimal("1"), last=None, last_missing=True)
    rows = make_qt_training_rows(
        [make_v1_row(1, values, bits), make_v1_row(2, values, bits)]
    )

    with pytest.raises(
        QTScalingValidationError,
        match="training_column_all_missing:log_volume_ratio_20",
    ):
        fit_qt_feature_scaler(rows)


@pytest.mark.parametrize(
    ("field", "replacement", "reason"),
    [
        ("schema_version", 9, "feature_schema_version_mismatch"),
        ("schema_version", True, "feature_schema_version_invalid"),
        (
            "feature_names",
            tuple(reversed(QT_VECTOR_FEATURE_NAMES)),
            "feature_schema_order_mismatch",
        ),
        (
            "continuous_feature_names",
            tuple(reversed(QT_CONTINUOUS_FEATURE_NAMES)),
            "feature_schema_order_mismatch",
        ),
        ("raw_values", (Decimal("1"),), "continuous_feature_width_mismatch"),
        ("missingness_bits", (False,), "missingness_width_mismatch"),
    ],
)
def test_fit_rejects_wrong_schema_version_order_or_width(
    field: str,
    replacement: object,
    reason: str,
) -> None:
    values, bits = make_v1_values(Decimal("1"))
    good = to_qt_scaling_row(make_v1_row(1, values, bits))
    bad = replace(good, **{field: replacement})

    with pytest.raises(QTScalingValidationError, match=reason):
        fit_qt_feature_scaler(QTTrainingRows(rows=(bad,)))


def test_transform_rejects_wrong_schema_identity_and_feature_order() -> None:
    values, bits = make_v1_values(Decimal("1"))
    train_row = to_qt_scaling_row(make_v1_row(1, values, bits))
    scaler = fit_qt_feature_scaler(QTTrainingRows(rows=(train_row,)))
    wrong_id = replace(train_row, schema_id="unknown_qt_schema")
    wrong_order = replace(
        train_row,
        feature_names=tuple(reversed(QT_VECTOR_FEATURE_NAMES)),
    )

    with pytest.raises(QTScalingValidationError, match="unsupported_feature_schema"):
        scaler.transform(wrong_id)
    with pytest.raises(QTScalingValidationError, match="feature_schema_order_mismatch"):
        scaler.transform(wrong_order)


@pytest.mark.parametrize(
    ("value", "missing", "reason"),
    [
        (Decimal("NaN"), False, "continuous_value_invalid"),
        (Decimal("Infinity"), False, "continuous_value_invalid"),
        (Decimal("1"), True, "missingness_value_mismatch"),
        (None, False, "continuous_value_invalid"),
    ],
)
def test_invalid_non_finite_or_malformed_continuous_values_fail_closed(
    value: Decimal | None,
    missing: bool,
    reason: str,
) -> None:
    values, bits = make_v1_values(Decimal("1"))
    good = to_qt_scaling_row(make_v1_row(1, values, bits))
    malformed_values = (value, *good.raw_values[1:])
    malformed_bits = (missing, *good.missingness_bits[1:])
    row = replace(
        good,
        raw_values=malformed_values,
        missingness_bits=malformed_bits,
    )

    with pytest.raises(QTScalingValidationError, match=reason):
        fit_qt_feature_scaler(QTTrainingRows(rows=(row,)))


def test_invalid_non_boolean_missingness_flag_is_rejected() -> None:
    values, bits = make_v1_values(Decimal("1"))
    row = to_qt_scaling_row(make_v1_row(1, values, bits))
    malformed = replace(row, missingness_bits=(1, *bits[1:]))

    with pytest.raises(QTScalingValidationError, match="missingness_bit_invalid"):
        fit_qt_feature_scaler(QTTrainingRows(rows=(malformed,)))


def test_training_rows_cannot_mix_v1_and_v2_schemas() -> None:
    v1_values, v1_bits = make_v1_values(Decimal("1"))
    v2_row = make_v2_row(
        2,
        (Decimal("0.5"), Decimal("0.75"), Decimal("1")),
        (False, False, False),
    )
    rows = (
        to_qt_scaling_row(make_v1_row(1, v1_values, v1_bits)),
        to_qt_scaling_row(v2_row),
    )

    with pytest.raises(QTScalingValidationError, match="training_schema_mismatch"):
        fit_qt_feature_scaler(QTTrainingRows(rows=rows))


def test_transform_rejects_malformed_fitted_statistics() -> None:
    values, bits = make_v1_values(Decimal("1"))
    row = to_qt_scaling_row(make_v1_row(1, values, bits))
    scaler = fit_qt_feature_scaler(QTTrainingRows(rows=(row,)))
    malformed = replace(scaler, scales=("not-a-decimal", *scaler.scales[1:]))

    with pytest.raises(QTScalingValidationError, match="fitted_scaler_state_invalid"):
        malformed.transform(row)


def test_fitted_scaler_and_output_rows_are_immutable() -> None:
    values_one, bits_one = make_v1_values(Decimal("1"))
    values_two, bits_two = make_v1_values(Decimal("3"))
    rows = make_qt_training_rows(
        [make_v1_row(1, values_one, bits_one), make_v1_row(2, values_two, bits_two)]
    )
    scaler = fit_qt_feature_scaler(rows)
    before = (scaler.means, scaler.scales, scaler.non_missing_counts)
    result = scaler.transform(rows.rows[0])

    with pytest.raises(FrozenInstanceError):
        scaler.means = (Decimal("0"),)  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        result.values = (Decimal("0"),)  # type: ignore[misc]

    assert (scaler.means, scaler.scales, scaler.non_missing_counts) == before
    assert QTFeatureScaler is type(scaler)
