"""Train-only Decimal scaling for isolated Q_t v1 and v2 research rows.

This module is preprocessing-only. It is disconnected from production
prediction, training, calibration, dashboard, decision and execution paths.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Context, Decimal, DecimalException, ROUND_HALF_EVEN, localcontext

from .q_t_features import (
    QT_CONTINUOUS_FEATURE_NAMES,
    QT_FEATURE_SCHEMA_VERSION,
    QT_MISSINGNESS_FEATURE_NAMES,
    QT_VECTOR_FEATURE_NAMES,
    QTFeatureRow,
)
from .q_t_features_v2 import (
    QT_FEATURE_V2_CANDIDATE_SCHEMA_ID,
    QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION,
    QT_V2_CONTINUOUS_FEATURE_NAMES,
    QT_V2_MISSINGNESS_FEATURE_NAMES,
    QT_V2_VECTOR_FEATURE_NAMES,
    QTFeatureV2CandidateBundle,
)

QT_FEATURE_V1_SCHEMA_ID = "q_t_feature_v1"
QT_SCALER_DECIMAL_PRECISION = 28

_ZERO = Decimal("0")
_ONE = Decimal("1")
_DECIMAL_CONTEXT = Context(prec=QT_SCALER_DECIMAL_PRECISION, rounding=ROUND_HALF_EVEN)


class QTScalingValidationError(ValueError):
    """Raised when a scaling row, training set or fitted schema is invalid."""

    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code
        super().__init__(reason_code)


@dataclass(frozen=True, slots=True)
class QTScalingRow:
    """Versioned raw continuous values and separate missingness bits."""

    schema_id: str
    schema_version: int
    feature_names: tuple[str, ...]
    continuous_feature_names: tuple[str, ...]
    missingness_feature_names: tuple[str, ...]
    feature_row_id: str
    instrument_identity: tuple[str, str, str, str]
    raw_values: tuple[Decimal | None, ...]
    missingness_bits: tuple[bool, ...]


@dataclass(frozen=True, slots=True)
class QTTrainingRows:
    """Explicit fit-only container; validation/test rows have no fit API."""

    rows: tuple[QTScalingRow, ...]
    dataset_partition: str = "train"

    def __post_init__(self) -> None:
        if self.dataset_partition != "train":
            raise QTScalingValidationError("fit_requires_training_rows")
        if not isinstance(self.rows, tuple) or not self.rows:
            raise QTScalingValidationError("training_rows_must_be_non_empty_tuple")


@dataclass(frozen=True, slots=True)
class QTScaledFeatureRow:
    """Immutable standardised vector with original, unscaled missingness bits."""

    schema_id: str
    schema_version: int
    feature_names: tuple[str, ...]
    feature_row_id: str
    instrument_identity: tuple[str, str, str, str]
    values: tuple[Decimal, ...]


@dataclass(frozen=True, slots=True)
class QTFeatureScaler:
    """Immutable train-only means and population-standard-deviation scales."""

    schema_id: str
    schema_version: int
    feature_names: tuple[str, ...]
    continuous_feature_names: tuple[str, ...]
    missingness_feature_names: tuple[str, ...]
    means: tuple[Decimal, ...]
    scales: tuple[Decimal, ...]
    non_missing_counts: tuple[int, ...]
    training_row_count: int
    decimal_precision: int = QT_SCALER_DECIMAL_PRECISION

    def transform(self, row: QTScalingRow) -> QTScaledFeatureRow:
        """Transform one row without updating or mutating fitted statistics."""
        return transform_qt_feature_row(self, row)


def to_qt_scaling_row(
    feature_row: QTFeatureRow | QTFeatureV2CandidateBundle,
) -> QTScalingRow:
    """Adapt one frozen Q_t source row to the scaler's explicit schema DTO."""
    if type(feature_row) is QTFeatureRow:
        schema_id = QT_FEATURE_V1_SCHEMA_ID
        schema_version = QT_FEATURE_SCHEMA_VERSION
        continuous_names = QT_CONTINUOUS_FEATURE_NAMES
        missingness_names = QT_MISSINGNESS_FEATURE_NAMES
        feature_names = QT_VECTOR_FEATURE_NAMES
    elif type(feature_row) is QTFeatureV2CandidateBundle:
        schema_id = QT_FEATURE_V2_CANDIDATE_SCHEMA_ID
        schema_version = QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION
        continuous_names = QT_V2_CONTINUOUS_FEATURE_NAMES
        missingness_names = QT_V2_MISSINGNESS_FEATURE_NAMES
        feature_names = QT_V2_VECTOR_FEATURE_NAMES
    else:
        raise QTScalingValidationError("unsupported_qt_feature_row_type")

    scaling_row = QTScalingRow(
        schema_id=schema_id,
        schema_version=schema_version,
        feature_names=feature_names,
        continuous_feature_names=continuous_names,
        missingness_feature_names=missingness_names,
        feature_row_id=feature_row.feature_row_id,
        instrument_identity=feature_row.instrument_identity,
        raw_values=feature_row.raw_values,
        missingness_bits=feature_row.missingness_bits,
    )
    _validate_scaling_row(scaling_row)
    return scaling_row


def make_qt_training_rows(
    feature_rows: Sequence[QTFeatureRow | QTFeatureV2CandidateBundle],
) -> QTTrainingRows:
    """Wrap caller-selected training-only feature rows for the fit API.

    The caller must provide training-partition rows only. Validation, test and
    unseen-instrument rows are passed later to QTFeatureScaler.transform.
    """
    if not isinstance(feature_rows, Sequence) or not feature_rows:
        raise QTScalingValidationError("training_rows_must_be_non_empty_sequence")
    return QTTrainingRows(
        rows=tuple(to_qt_scaling_row(feature_row) for feature_row in feature_rows),
    )


def fit_qt_feature_scaler(training_rows: QTTrainingRows) -> QTFeatureScaler:
    """Fit means and population standard deviations on non-missing train values.

    The fit surface accepts only the explicit QTTrainingRows container; there
    is no partial-fit or transform-time statistics update operation.
    """
    if type(training_rows) is not QTTrainingRows:
        raise QTScalingValidationError("fit_requires_qt_training_rows")
    if training_rows.dataset_partition != "train":
        raise QTScalingValidationError("fit_requires_training_rows")
    if not isinstance(training_rows.rows, tuple) or not training_rows.rows:
        raise QTScalingValidationError("training_rows_must_be_non_empty_tuple")

    validated_rows = tuple(_validate_scaling_row(row) for row in training_rows.rows)
    first = validated_rows[0]
    for row in validated_rows[1:]:
        if (
            row.schema_id != first.schema_id
            or row.schema_version != first.schema_version
            or row.feature_names != first.feature_names
            or row.continuous_feature_names != first.continuous_feature_names
            or row.missingness_feature_names != first.missingness_feature_names
        ):
            raise QTScalingValidationError("training_schema_mismatch")

    means: list[Decimal] = []
    scales: list[Decimal] = []
    non_missing_counts: list[int] = []
    try:
        with localcontext(_DECIMAL_CONTEXT):
            for column_index, feature_name in enumerate(first.continuous_feature_names):
                numeric_values: list[Decimal] = []
                for row in validated_rows:
                    if row.missingness_bits[column_index]:
                        continue
                    value = row.raw_values[column_index]
                    if value is None:
                        raise QTScalingValidationError(
                            f"training_value_missing_without_flag:{feature_name}"
                        )
                    numeric_values.append(value)
                if not numeric_values:
                    raise QTScalingValidationError(
                        f"training_column_all_missing:{feature_name}"
                    )
                count = len(numeric_values)
                mean = sum(numeric_values, start=_ZERO) / Decimal(count)
                variance = sum(
                    ((value - mean) ** 2 for value in numeric_values),
                    start=_ZERO,
                ) / Decimal(count)
                population_std = variance.sqrt()
                scale = _ONE if population_std == _ZERO else population_std
                if not mean.is_finite() or not scale.is_finite() or scale <= _ZERO:
                    raise QTScalingValidationError(
                        f"training_statistics_invalid:{feature_name}"
                    )
                means.append(mean)
                scales.append(scale)
                non_missing_counts.append(count)
    except DecimalException as exc:
        raise QTScalingValidationError("training_decimal_calculation_failed") from exc

    return QTFeatureScaler(
        schema_id=first.schema_id,
        schema_version=first.schema_version,
        feature_names=first.feature_names,
        continuous_feature_names=first.continuous_feature_names,
        missingness_feature_names=first.missingness_feature_names,
        means=tuple(means),
        scales=tuple(scales),
        non_missing_counts=tuple(non_missing_counts),
        training_row_count=len(validated_rows),
    )


def transform_qt_feature_row(
    scaler: QTFeatureScaler,
    row: QTScalingRow,
) -> QTScaledFeatureRow:
    """Impute missing values with train means, scale continuous values, keep flags."""
    if type(scaler) is not QTFeatureScaler:
        raise QTScalingValidationError("invalid_scaler_type")
    _validate_fitted_scaler(scaler)
    validated = _validate_scaling_row(row)
    if (
        validated.schema_id != scaler.schema_id
        or validated.schema_version != scaler.schema_version
        or validated.feature_names != scaler.feature_names
        or validated.continuous_feature_names != scaler.continuous_feature_names
        or validated.missingness_feature_names != scaler.missingness_feature_names
    ):
        raise QTScalingValidationError("transform_schema_mismatch")
    continuous_width = len(scaler.continuous_feature_names)
    if (
        len(scaler.means) != continuous_width
        or len(scaler.scales) != continuous_width
        or len(scaler.non_missing_counts) != continuous_width
    ):
        raise QTScalingValidationError("fitted_scaler_state_invalid")

    scaled_values: list[Decimal] = []
    try:
        with localcontext(_DECIMAL_CONTEXT):
            for index, missing in enumerate(validated.missingness_bits):
                raw_value = validated.raw_values[index]
                imputed = scaler.means[index] if missing else raw_value
                if imputed is None:
                    raise QTScalingValidationError("missing_value_not_imputed")
                scaled = (imputed - scaler.means[index]) / scaler.scales[index]
                if not scaled.is_finite():
                    raise QTScalingValidationError(
                        f"scaled_value_non_finite:{scaler.continuous_feature_names[index]}"
                    )
                scaled_values.append(scaled)
            missingness_values = tuple(
                _ONE if missing else _ZERO for missing in validated.missingness_bits
            )
    except DecimalException as exc:
        raise QTScalingValidationError("transform_decimal_calculation_failed") from exc

    return QTScaledFeatureRow(
        schema_id=scaler.schema_id,
        schema_version=scaler.schema_version,
        feature_names=scaler.feature_names,
        feature_row_id=validated.feature_row_id,
        instrument_identity=validated.instrument_identity,
        values=(*scaled_values, *missingness_values),
    )


def _validate_fitted_scaler(scaler: QTFeatureScaler) -> None:
    if type(scaler.schema_version) is not int:
        raise QTScalingValidationError("fitted_scaler_schema_version_invalid")
    if type(scaler.training_row_count) is not int or scaler.training_row_count <= 0:
        raise QTScalingValidationError("fitted_scaler_training_row_count_invalid")
    if (
        type(scaler.decimal_precision) is not int
        or scaler.decimal_precision != QT_SCALER_DECIMAL_PRECISION
    ):
        raise QTScalingValidationError("fitted_scaler_decimal_precision_invalid")

    if scaler.schema_id == QT_FEATURE_V1_SCHEMA_ID:
        expected = (
            QT_FEATURE_SCHEMA_VERSION,
            QT_CONTINUOUS_FEATURE_NAMES,
            QT_MISSINGNESS_FEATURE_NAMES,
            QT_VECTOR_FEATURE_NAMES,
        )
    elif scaler.schema_id == QT_FEATURE_V2_CANDIDATE_SCHEMA_ID:
        expected = (
            QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION,
            QT_V2_CONTINUOUS_FEATURE_NAMES,
            QT_V2_MISSINGNESS_FEATURE_NAMES,
            QT_V2_VECTOR_FEATURE_NAMES,
        )
    else:
        raise QTScalingValidationError("fitted_scaler_schema_invalid")

    version, continuous_names, missingness_names, feature_names = expected
    if (
        scaler.schema_version != version
        or scaler.continuous_feature_names != continuous_names
        or scaler.missingness_feature_names != missingness_names
        or scaler.feature_names != feature_names
    ):
        raise QTScalingValidationError("fitted_scaler_schema_invalid")
    width = len(continuous_names)
    if (
        not isinstance(scaler.means, tuple)
        or not isinstance(scaler.scales, tuple)
        or not isinstance(scaler.non_missing_counts, tuple)
        or len(scaler.means) != width
        or len(scaler.scales) != width
        or len(scaler.non_missing_counts) != width
    ):
        raise QTScalingValidationError("fitted_scaler_state_invalid")
    for mean, scale, count in zip(
        scaler.means,
        scaler.scales,
        scaler.non_missing_counts,
        strict=True,
    ):
        if (
            not isinstance(mean, Decimal)
            or not mean.is_finite()
            or not isinstance(scale, Decimal)
            or not scale.is_finite()
            or scale <= _ZERO
            or type(count) is not int
            or count <= 0
            or count > scaler.training_row_count
        ):
            raise QTScalingValidationError("fitted_scaler_state_invalid")


def _validate_scaling_row(row: QTScalingRow) -> QTScalingRow:
    if type(row) is not QTScalingRow:
        raise QTScalingValidationError("invalid_scaling_row_type")
    if type(row.schema_version) is not int:
        raise QTScalingValidationError("feature_schema_version_invalid")

    if row.schema_id == QT_FEATURE_V1_SCHEMA_ID:
        expected = (
            QT_FEATURE_SCHEMA_VERSION,
            QT_CONTINUOUS_FEATURE_NAMES,
            QT_MISSINGNESS_FEATURE_NAMES,
            QT_VECTOR_FEATURE_NAMES,
        )
    elif row.schema_id == QT_FEATURE_V2_CANDIDATE_SCHEMA_ID:
        expected = (
            QT_FEATURE_V2_CANDIDATE_SCHEMA_VERSION,
            QT_V2_CONTINUOUS_FEATURE_NAMES,
            QT_V2_MISSINGNESS_FEATURE_NAMES,
            QT_V2_VECTOR_FEATURE_NAMES,
        )
    else:
        raise QTScalingValidationError("unsupported_feature_schema")

    expected_version, continuous_names, missingness_names, feature_names = expected
    if row.schema_version != expected_version:
        raise QTScalingValidationError("feature_schema_version_mismatch")
    if (
        row.continuous_feature_names != continuous_names
        or row.missingness_feature_names != missingness_names
        or row.feature_names != feature_names
        or row.feature_names != (*row.continuous_feature_names, *row.missingness_feature_names)
    ):
        raise QTScalingValidationError("feature_schema_order_mismatch")
    if not isinstance(row.raw_values, tuple) or not isinstance(row.missingness_bits, tuple):
        raise QTScalingValidationError("feature_values_must_be_tuples")
    if len(row.raw_values) != len(continuous_names):
        raise QTScalingValidationError("continuous_feature_width_mismatch")
    if len(row.missingness_bits) != len(continuous_names):
        raise QTScalingValidationError("missingness_width_mismatch")
    if type(row.feature_row_id) is not str or not row.feature_row_id:
        raise QTScalingValidationError("feature_row_id_invalid")
    if (
        not isinstance(row.instrument_identity, tuple)
        or len(row.instrument_identity) != 4
        or any(type(part) is not str or not part for part in row.instrument_identity)
    ):
        raise QTScalingValidationError("instrument_identity_invalid")

    for index, (value, missing) in enumerate(
        zip(row.raw_values, row.missingness_bits, strict=True)
    ):
        if type(missing) is not bool:
            raise QTScalingValidationError("missingness_bit_invalid")
        if missing:
            if value is not None:
                raise QTScalingValidationError(
                    f"missingness_value_mismatch:{continuous_names[index]}"
                )
        elif not isinstance(value, Decimal) or not value.is_finite():
            raise QTScalingValidationError(
                f"continuous_value_invalid:{continuous_names[index]}"
            )
    return row


__all__ = [
    "QT_FEATURE_V1_SCHEMA_ID",
    "QT_SCALER_DECIMAL_PRECISION",
    "QTScalingValidationError",
    "QTScalingRow",
    "QTTrainingRows",
    "QTScaledFeatureRow",
    "QTFeatureScaler",
    "to_qt_scaling_row",
    "make_qt_training_rows",
    "fit_qt_feature_scaler",
    "transform_qt_feature_row",
]
