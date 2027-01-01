"""Three-way, synthetic-only Q_t probability calibration split.

This module fits one positive scalar temperature on an explicitly earlier
probability_calibration_fit partition. The frozen temperature is then applied
to a disjoint threshold_fit partition and a later one-shot validation_audit.
It never trains model weights, reads a market source, or opens a production
model artifact.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, localcontext
from hashlib import sha256
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal

from .early_warning_threshold import DEFAULT_EARLY_THRESHOLD_GRID, EarlyWarningScoreRow
from .q_t_alert_family import DEFAULT_ENABLED_CELLS
from .surge_evaluation import DEFAULT_SURGE_HORIZONS, FourStateSurgeProbabilities

if TYPE_CHECKING:
    from .q_t_alert_family import QTEarlyAlertFamilySelection

QT_PROBABILITY_CALIBRATION_ID = "q_t_probability_temperature_split_v1"
QT_PROBABILITY_CALIBRATION_VERSION = 1
PARTITIONS = (
    "probability_calibration_fit",
    "threshold_fit",
    "validation_audit",
    "temporal_test",
    "unseen_instrument_test",
)
CLASSES = ("early_target", "late_target", "stop_first", "no_event")
_ZERO = Decimal("0")
_ONE = Decimal("1")
_BETA_MIN = Decimal("1e-12")
_BETA_MAX = Decimal("1e12")
_BISECTION_STEPS = 160
_PRECISION = 50
_HORIZONS = dict(DEFAULT_SURGE_HORIZONS)
_FROZEN_TAU_BY_CELL = {
    (horizon, tau_id): tau for horizon, tau_id, tau in DEFAULT_ENABLED_CELLS
}


@dataclass(frozen=True, slots=True)
class QTProbabilityCalibrationObservation:
    """Raw, uncalibrated model logits and optional downstream availability."""

    row: EarlyWarningScoreRow
    logits: tuple[Decimal, Decimal, Decimal, Decimal]
    forecast_available_at: datetime | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.row, EarlyWarningScoreRow):
            raise ValueError("row must be an EarlyWarningScoreRow.")
        if self.row.probabilities is not None or self.row.forecast_available_at is not None:
            raise ValueError("Raw calibration observations cannot already contain probabilities.")
        if not isinstance(self.logits, tuple) or len(self.logits) != 4 or any(
            not isinstance(value, Decimal) or not value.is_finite()
            for value in self.logits
        ):
            raise ValueError("Four finite Decimal logits are required in frozen class order.")
        if self.forecast_available_at is not None:
            value = self.forecast_available_at
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("forecast_available_at must be timezone-aware.")
            value = value.astimezone(UTC)
            if value < self.row.feature_available_at:
                raise ValueError("Forecast availability cannot precede feature availability.")
            object.__setattr__(self, "forecast_available_at", value)


@dataclass(frozen=True, slots=True)
class QTProbabilityCalibrationSplitManifest:
    """Caller-attested identities and support floors frozen before outcomes."""

    model_artifact_id: str
    model_version: str
    model_output_attestation_id: str
    training_data_cutoff: datetime
    label_config_fingerprint: str
    horizon: str
    tau_id: str
    partition_manifest_ids: Mapping[str, str]
    scan_ledger_manifest_id: str
    calibration_support_policy_id: str
    minimum_episodes_per_class: Mapping[str, int]

    def __post_init__(self) -> None:
        for name in (
            "model_artifact_id",
            "model_version",
            "model_output_attestation_id",
            "label_config_fingerprint",
            "horizon",
            "tau_id",
            "scan_ledger_manifest_id",
            "calibration_support_policy_id",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty caller-attested identifier.")
        cutoff = self.training_data_cutoff
        if (
            not isinstance(cutoff, datetime)
            or cutoff.tzinfo is None
            or cutoff.utcoffset() is None
        ):
            raise ValueError("training_data_cutoff must be timezone-aware.")
        object.__setattr__(self, "training_data_cutoff", cutoff.astimezone(UTC))
        if self.horizon not in _HORIZONS:
            raise ValueError("horizon must be one of the frozen Q_t horizons.")
        if (self.horizon, self.tau_id) not in _FROZEN_TAU_BY_CELL:
            raise ValueError("horizon/tau_id must be one of the frozen Q_t cells.")
        manifests = dict(self.partition_manifest_ids)
        if set(manifests) != set(PARTITIONS):
            raise ValueError("Exactly one manifest ID is required for every split partition.")
        if any(not isinstance(v, str) or not v.strip() for v in manifests.values()):
            raise ValueError("Every partition manifest ID must be non-empty.")
        if len(set(manifests.values())) != len(manifests):
            raise ValueError("Partition manifest IDs must be distinct.")
        support = dict(self.minimum_episodes_per_class)
        if set(support) != set(CLASSES):
            raise ValueError("A predeclared support floor is required for all four classes.")
        for label, count in support.items():
            if isinstance(count, bool) or not isinstance(count, int) or count < 1:
                raise ValueError(f"Support floor for {label} must be a positive integer.")
        object.__setattr__(self, "partition_manifest_ids", MappingProxyType(manifests))
        object.__setattr__(self, "minimum_episodes_per_class", MappingProxyType(support))


@dataclass(frozen=True, slots=True)
class QTReliabilityBin:
    """One class-specific one-vs-rest reliability bin; empty bins are explicit."""

    class_name: str
    bin_index: int
    observation_count: int
    episode_count: int
    mean_probability: Decimal | None
    observed_frequency: Decimal | None


@dataclass(frozen=True, slots=True)
class QTProbabilityCalibrationDiagnostics:
    """Validation-only calibration diagnostics; never used for selection."""

    multiclass_log_loss: Decimal | None
    multiclass_brier: Decimal | None
    class_episode_support: Mapping[str, int]
    reliability_bins: tuple[QTReliabilityBin, ...]
    early_target_reliability_bins: tuple[QTReliabilityBin, ...]
    excluded_tau_boundary_episode_count: int
    excluded_unavailable_or_late_episode_count: int


@dataclass(frozen=True, slots=True)
class QTProbabilityCalibrationResult:
    """Frozen temperature and calibrated threshold/audit rows."""

    status: Literal["CALIBRATED", "NOT_EVALUABLE"]
    temperature: Decimal | None
    calibration_attestation_id: str | None
    model_artifact_id: str
    model_version: str
    training_data_cutoff: datetime
    label_config_fingerprint: str
    calibration_support_policy_id: str
    partition_manifest_ids: Mapping[str, str]
    combined_partition_manifest_id: str
    scan_ledger_manifest_id: str
    horizon: str
    tau_id: str
    probability_calibration_row_ids: tuple[str, ...]
    probability_calibration_episode_ids: tuple[str, ...]
    labelled_probability_calibration_episode_ids: tuple[str, ...]
    threshold_fit_row_ids: tuple[str, ...]
    threshold_fit_episode_ids: tuple[str, ...]
    validation_audit_row_ids: tuple[str, ...]
    validation_audit_episode_ids: tuple[str, ...]
    probability_calibration_week_ids: tuple[tuple[int, int], ...]
    threshold_fit_week_ids: tuple[tuple[int, int], ...]
    validation_audit_week_ids: tuple[tuple[int, int], ...]
    temporal_test_week_ids: tuple[tuple[int, int], ...]
    unseen_instrument_test_week_ids: tuple[tuple[int, int], ...]
    threshold_fit_rows: tuple[EarlyWarningScoreRow, ...]
    validation_audit_rows: tuple[EarlyWarningScoreRow, ...]
    complete_probability_calibration_days: tuple[date, ...]
    complete_threshold_fit_days: tuple[date, ...]
    complete_validation_audit_days: tuple[date, ...]
    complete_temporal_test_days: tuple[date, ...]
    complete_unseen_instrument_test_days: tuple[date, ...]
    class_episode_support: Mapping[str, int]
    purged_probability_calibration_episode_ids: tuple[str, ...]
    purged_threshold_fit_episode_ids: tuple[str, ...]
    purged_validation_audit_episode_ids: tuple[str, ...]
    not_evaluable_reasons: tuple[str, ...]
    provenance: Literal["CALLER_ATTESTED"] = "CALLER_ATTESTED"


def _week(day: date) -> tuple[int, int]:
    iso = day.isocalendar()
    return (iso.year, iso.week)


def _week_ids(days: Sequence[date]) -> tuple[tuple[int, int], ...]:
    return tuple(sorted({_week(day) for day in days}))


def _partition_boundary(
    rows: Sequence[QTProbabilityCalibrationObservation],
    days: Sequence[date],
) -> datetime | None:
    candidates = [item.row.feature_as_of for item in rows]
    if days:
        candidates.append(datetime.combine(min(days), time.min, tzinfo=UTC))
    return min(candidates) if candidates else None


def _partition_rows(
    observations: Mapping[str, Sequence[QTProbabilityCalibrationObservation]],
    partition: str,
    manifest: QTProbabilityCalibrationSplitManifest,
    *,
    allow_empty: bool,
) -> tuple[QTProbabilityCalibrationObservation, ...]:
    rows = tuple(observations.get(partition, ()))
    if not rows and not allow_empty:
        raise ValueError(f"{partition} observations are required.")
    seen: set[str] = set()
    for item in rows:
        if not isinstance(item, QTProbabilityCalibrationObservation):
            raise ValueError("All split inputs must be QTProbabilityCalibrationObservation values.")
        row = item.row
        if row.partition != partition:
            raise ValueError(f"Expected only {partition} rows.")
        if row.row_id in seen:
            raise ValueError(
                f"Duplicate row_id within {partition}; row IDs must be globally unique."
            )
        seen.add(row.row_id)
        if row.partition_manifest_id != manifest.partition_manifest_ids[partition]:
            raise ValueError(f"{partition} row has a mismatched partition manifest.")
        if row.calibration_attestation_id != manifest.model_output_attestation_id:
            raise ValueError("raw logits do not match the frozen model-output attestation.")
        if (
            row.horizon != manifest.horizon
            or row.tau_id != manifest.tau_id
            or row.tau != _FROZEN_TAU_BY_CELL[(manifest.horizon, manifest.tau_id)]
        ):
            raise ValueError("A calibration split must match one frozen (H, tau_id, tau) cell.")
        if row.feature_as_of <= manifest.training_data_cutoff:
            raise ValueError("Every calibration feature must follow the model training cutoff.")
        if row.outcome_state not in (*CLASSES, None):
            raise ValueError("Unsupported four-state outcome.")
        if partition == "probability_calibration_fit":
            if item.forecast_available_at is not None:
                raise ValueError("Probability-calibration rows do not use alert availability.")
            if row.outcome_state is None:
                if row.outcome_exclusion_reason != "target_touch_time_overlaps_tau_boundary":
                    raise ValueError(
                        "Unlabelled calibration rows need the #473 tau-boundary reason."
                    )
        elif item.forecast_available_at is None:
            raise ValueError(f"{partition} rows require actual forecast_available_at.")
    return tuple(sorted(rows, key=lambda x: (x.row.feature_as_of, x.row.row_id)))


def _validate_day_manifests(
    observations: Mapping[str, Sequence[QTProbabilityCalibrationObservation]],
    complete_days: Mapping[str, Sequence[date]],
) -> dict[str, tuple[date, ...]]:
    frozen: dict[str, tuple[date, ...]] = {}
    for partition in PARTITIONS:
        complete_partition_days = tuple(sorted(complete_days.get(partition, ())))
        if (
            any(type(day) is not date for day in complete_partition_days)
            or len(set(complete_partition_days)) != len(complete_partition_days)
        ):
            raise ValueError(
                f"{partition} complete-day manifest must contain unique UTC dates."
            )
        rows = observations.get(partition, ())
        row_days = {item.row.feature_as_of.date() for item in rows}
        if not row_days.issubset(set(complete_partition_days)):
            raise ValueError(
                f"Every {partition} row must belong to its complete-day manifest."
            )
        if partition in PARTITIONS[:3] and not complete_partition_days:
            raise ValueError(f"{partition} requires at least one complete UTC day.")
        frozen[partition] = complete_partition_days
    for index, partition in enumerate(PARTITIONS):
        partition_days = set(frozen[partition])
        partition_weeks = {_week(day) for day in partition_days}
        for later in PARTITIONS[index + 1:]:
            later_days = set(frozen[later])
            later_weeks = {_week(day) for day in later_days}
            if partition_days & later_days:
                raise ValueError("Complete UTC days must be disjoint across every partition.")
            if partition_weeks & later_weeks:
                raise ValueError("A UTC Monday-Sunday week cannot be shared across partitions.")
            if partition_days and later_days and max(partition_days) >= min(later_days):
                raise ValueError(
                    "The probability-calibration blocks must be strictly chronological."
                )
    return frozen


def _purge_overlapping_outcomes(
    rows: Sequence[QTProbabilityCalibrationObservation],
    boundary: datetime | None,
    horizon: timedelta,
) -> tuple[tuple[QTProbabilityCalibrationObservation, ...], tuple[str, ...]]:
    if boundary is None:
        return tuple(rows), ()
    purged = {
        item.row.q_episode_id
        for item in rows
        if item.row.outcome_start_at + horizon >= boundary
    }
    retained = tuple(item for item in rows if item.row.q_episode_id not in purged)
    return retained, tuple(sorted(purged))


def _check_episode_identity(
    partitions: Sequence[Sequence[QTProbabilityCalibrationObservation]],
) -> None:
    all_row_ids: set[str] = set()
    owners: dict[str, str] = {}
    for rows in partitions:
        for item in rows:
            row_id = item.row.row_id
            if row_id in all_row_ids:
                raise ValueError("Row IDs must be globally unique across every split.")
            all_row_ids.add(row_id)
            previous = owners.get(item.row.q_episode_id)
            if previous is not None and previous != item.row.partition:
                raise ValueError(
                    "A physical Q episode cannot cross calibration/threshold/audit/test splits."
                )
            owners[item.row.q_episode_id] = item.row.partition


def _label_groups(
    rows: Sequence[QTProbabilityCalibrationObservation],
) -> tuple[dict[str, list[QTProbabilityCalibrationObservation]], dict[str, str]]:
    grouped: dict[str, list[QTProbabilityCalibrationObservation]] = {}
    labels: dict[str, str] = {}
    for item in rows:
        label = item.row.outcome_state
        if label is None:
            continue
        previous = labels.get(item.row.q_episode_id)
        if previous is not None and previous != label:
            raise ValueError("One physical Q episode has conflicting four-state labels.")
        labels[item.row.q_episode_id] = label
        grouped.setdefault(item.row.q_episode_id, []).append(item)
    return grouped, labels


def _softmax(logits: Sequence[Decimal], beta: Decimal) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    with localcontext() as context:
        context.prec = _PRECISION
        scaled = tuple(value * beta for value in logits)
        peak = max(scaled)
        weights = tuple((value - peak).exp() for value in scaled)
        total = sum(weights, _ZERO)
        probabilities = [value / total for value in weights]
        largest = max(range(4), key=lambda index: probabilities[index])
        probabilities[largest] += _ONE - sum(probabilities, _ZERO)
        return tuple(+value for value in probabilities)  # type: ignore[return-value]


def _temperature_gradient(
    grouped: Mapping[str, Sequence[QTProbabilityCalibrationObservation]],
    labels: Mapping[str, str],
    beta: Decimal,
) -> Decimal:
    per_episode: list[Decimal] = []
    with localcontext() as context:
        context.prec = _PRECISION
        for episode_id, rows in grouped.items():
            state_index = CLASSES.index(labels[episode_id])
            gradients: list[Decimal] = []
            for item in rows:
                true_logit = item.logits[state_index]
                probs = _softmax(item.logits, beta)
                gradients.append(
                    sum(
                        (
                            probability * (logit - true_logit)
                            for probability, logit in zip(probs, item.logits, strict=True)
                        ),
                        _ZERO,
                    )
                )
            per_episode.append(sum(gradients, _ZERO) / Decimal(len(gradients)))
        return +(sum(per_episode, _ZERO) / Decimal(len(per_episode)))


def _fit_temperature(
    grouped: Mapping[str, Sequence[QTProbabilityCalibrationObservation]],
    labels: Mapping[str, str],
) -> Decimal | None:
    if not grouped:
        return None
    with localcontext() as context:
        context.prec = _PRECISION
        at_zero = _temperature_gradient(grouped, labels, _ZERO)
        if at_zero >= _ZERO:
            return None
        low = _ZERO
        high = _ONE
        gradient = _temperature_gradient(grouped, labels, high)
        while gradient <= _ZERO and high < _BETA_MAX:
            low = high
            high *= Decimal("2")
            gradient = _temperature_gradient(grouped, labels, high)
        if gradient <= _ZERO or high > _BETA_MAX:
            return None
        for _ in range(_BISECTION_STEPS):
            middle = (low + high) / Decimal("2")
            gradient = _temperature_gradient(grouped, labels, middle)
            if gradient < _ZERO:
                low = middle
            else:
                high = middle
        beta = (low + high) / Decimal("2")
        if beta <= _BETA_MIN or beta >= _BETA_MAX:
            return None
        temperature = _ONE / beta
        if not temperature.is_finite() or temperature <= _ZERO:
            return None
        return +temperature

def _materialize_calibrated_rows(
    observations: Sequence[QTProbabilityCalibrationObservation],
    temperature: Decimal,
    partition_manifest_id: str,
    calibration_attestation_id: str,
) -> tuple[EarlyWarningScoreRow, ...]:
    beta = _ONE / temperature
    result: list[EarlyWarningScoreRow] = []
    for item in observations:
        if item.forecast_available_at is None:
            raise ValueError("A selected/audit observation is missing forecast availability.")
        probabilities = _softmax(item.logits, beta)
        distribution = FourStateSurgeProbabilities(*probabilities)
        result.append(
            replace(
                item.row,
                partition_manifest_id=partition_manifest_id,
                calibration_attestation_id=calibration_attestation_id,
                forecast_available_at=item.forecast_available_at,
                probabilities=distribution,
            )
        )
    return tuple(result)


def _not_evaluable_result(
    manifest: QTProbabilityCalibrationSplitManifest,
    days: Mapping[str, tuple[date, ...]],
    rows: Mapping[str, Sequence[QTProbabilityCalibrationObservation]],
    support: Mapping[str, int],
    combined_manifest: str,
    purged_calibration: tuple[str, ...],
    purged_threshold: tuple[str, ...],
    purged_validation: tuple[str, ...],
    reasons: tuple[str, ...],
    grouped_episode_ids: Sequence[str],
) -> QTProbabilityCalibrationResult:
    return QTProbabilityCalibrationResult(
        status="NOT_EVALUABLE",
        temperature=None,
        calibration_attestation_id=None,
        model_artifact_id=manifest.model_artifact_id,
        model_version=manifest.model_version,
        training_data_cutoff=manifest.training_data_cutoff,
        label_config_fingerprint=manifest.label_config_fingerprint,
        calibration_support_policy_id=manifest.calibration_support_policy_id,
        partition_manifest_ids=MappingProxyType(dict(manifest.partition_manifest_ids)),
        combined_partition_manifest_id=combined_manifest,
        scan_ledger_manifest_id=manifest.scan_ledger_manifest_id,
        horizon=manifest.horizon,
        tau_id=manifest.tau_id,
        probability_calibration_row_ids=tuple(
            item.row.row_id for item in rows["probability_calibration_fit"]
        ),
        probability_calibration_episode_ids=tuple(sorted({
            item.row.q_episode_id for item in rows["probability_calibration_fit"]
        })),
        labelled_probability_calibration_episode_ids=tuple(sorted(grouped_episode_ids)),
        threshold_fit_row_ids=tuple(
            item.row.row_id for item in rows["threshold_fit"]
        ),
        threshold_fit_episode_ids=tuple(sorted({
            item.row.q_episode_id for item in rows["threshold_fit"]
        })),
        validation_audit_row_ids=tuple(
            item.row.row_id for item in rows["validation_audit"]
        ),
        validation_audit_episode_ids=tuple(sorted({
            item.row.q_episode_id for item in rows["validation_audit"]
        })),
        probability_calibration_week_ids=_week_ids(days[PARTITIONS[0]]),
        threshold_fit_week_ids=_week_ids(days[PARTITIONS[1]]),
        validation_audit_week_ids=_week_ids(days[PARTITIONS[2]]),
        temporal_test_week_ids=_week_ids(days[PARTITIONS[3]]),
        unseen_instrument_test_week_ids=_week_ids(days[PARTITIONS[4]]),
        threshold_fit_rows=(),
        validation_audit_rows=(),
        complete_probability_calibration_days=days[PARTITIONS[0]],
        complete_threshold_fit_days=days[PARTITIONS[1]],
        complete_validation_audit_days=days[PARTITIONS[2]],
        complete_temporal_test_days=days[PARTITIONS[3]],
        complete_unseen_instrument_test_days=days[PARTITIONS[4]],
        class_episode_support=MappingProxyType(dict(support)),
        purged_probability_calibration_episode_ids=purged_calibration,
        purged_threshold_fit_episode_ids=purged_threshold,
        purged_validation_audit_episode_ids=purged_validation,
        not_evaluable_reasons=reasons,
    )


def _combined_manifest_fingerprint(
    manifest: QTProbabilityCalibrationSplitManifest,
    rows: Mapping[str, Sequence[QTProbabilityCalibrationObservation]],
    complete_days: Mapping[str, tuple[date, ...]],
) -> str:
    values = (
        QT_PROBABILITY_CALIBRATION_ID,
        manifest.model_artifact_id,
        manifest.model_version,
        manifest.model_output_attestation_id,
        manifest.training_data_cutoff.isoformat(),
        manifest.label_config_fingerprint,
        manifest.horizon,
        manifest.tau_id,
        manifest.scan_ledger_manifest_id,
        manifest.calibration_support_policy_id,
        *(manifest.partition_manifest_ids[name] for name in PARTITIONS),
        *(
            f"{name}:{day.isoformat()}"
            for name in PARTITIONS
            for day in complete_days[name]
        ),
        *(
            f"{name}:{item!r}"
            for name in PARTITIONS
            for item in rows[name]
        ),
    )
    return sha256("|".join(values).encode("utf-8")).hexdigest()


def prepare_qt_probability_calibration(
    observations: Mapping[str, Sequence[QTProbabilityCalibrationObservation]],
    complete_days: Mapping[str, Sequence[date]],
    manifest: QTProbabilityCalibrationSplitManifest,
) -> QTProbabilityCalibrationResult:
    """Fit T on probability_calibration_fit, then freeze rows for threshold/audit.

    Full-H windows reaching the next block are purged by whole Q episode.
    Cross-partition episode reuse, UTC-day/week sharing and future-to-past
    blocks are rejected. Insufficient class support is typed NOT_EVALUABLE.
    """
    rows = {
        partition: _partition_rows(
            observations, partition, manifest,
            allow_empty=partition in PARTITIONS[3:],
        )
        for partition in PARTITIONS
    }
    _check_episode_identity(tuple(rows.values()))
    days = _validate_day_manifests(observations, complete_days)
    horizon = _HORIZONS[manifest.horizon]
    boundaries = {
        partition: _partition_boundary(rows[partition], days[partition])
        for partition in PARTITIONS[1:]
    }
    rows["probability_calibration_fit"], purged_cal = _purge_overlapping_outcomes(
        rows["probability_calibration_fit"], boundaries["threshold_fit"], horizon
    )
    rows["threshold_fit"], purged_threshold = _purge_overlapping_outcomes(
        rows["threshold_fit"], boundaries["validation_audit"], horizon
    )
    rows["validation_audit"], purged_validation = _purge_overlapping_outcomes(
        rows["validation_audit"], boundaries["temporal_test"], horizon
    )
    rows["temporal_test"], _ = _purge_overlapping_outcomes(
        rows["temporal_test"], boundaries["unseen_instrument_test"], horizon
    )
    combined_manifest = _combined_manifest_fingerprint(manifest, rows, days)
    grouped, labels = _label_groups(rows["probability_calibration_fit"])
    support = {name: sum(1 for label in labels.values() if label == name) for name in CLASSES}
    if not rows["probability_calibration_fit"]:
        return _not_evaluable_result(
            manifest, days, rows, support, combined_manifest,
            purged_cal, purged_threshold, purged_validation,
            ("no_probability_calibration_rows_after_full_H_purge",), (),
        )
    missing_blocks = tuple(
        f"no_{partition}_rows_after_full_H_purge"
        for partition in ("threshold_fit", "validation_audit")
        if not rows[partition]
    )
    if missing_blocks:
        return _not_evaluable_result(
            manifest, days, rows, support, combined_manifest,
            purged_cal, purged_threshold, purged_validation, missing_blocks,
            tuple(grouped),
        )
    reasons = tuple(
        f"insufficient_{name}_episode_support"
        for name in CLASSES
        if support[name] < manifest.minimum_episodes_per_class[name]
    )
    if reasons:
        return _not_evaluable_result(
            manifest, days, rows, support, combined_manifest,
            purged_cal, purged_threshold, purged_validation, reasons, tuple(grouped),
        )
    temperature = _fit_temperature(grouped, labels)
    if temperature is None:
        return _not_evaluable_result(
            manifest, days, rows, support, combined_manifest,
            purged_cal, purged_threshold, purged_validation,
            ("no_finite_positive_temperature_minimiser",), tuple(grouped),
        )
    calibration_attestation = sha256(
        "|".join(
            (
                QT_PROBABILITY_CALIBRATION_ID,
                manifest.model_artifact_id,
                manifest.model_version,
                manifest.model_output_attestation_id,
                manifest.training_data_cutoff.isoformat(),
                manifest.label_config_fingerprint,
                manifest.horizon,
                manifest.tau_id,
                str(temperature),
                manifest.calibration_support_policy_id,
                *(
                    f"required:{key}:{value}"
                    for key, value in sorted(
                        manifest.minimum_episodes_per_class.items()
                    )
                ),
                manifest.partition_manifest_ids["probability_calibration_fit"],
                *(f"{key}:{value}" for key, value in sorted(support.items())),
                *(f"{year}-W{week:02d}" for year, week in _week_ids(days[PARTITIONS[0]])),
                *(repr(item) for item in rows["probability_calibration_fit"]),
            )
        ).encode("utf-8")
    ).hexdigest()
    threshold_rows = _materialize_calibrated_rows(
        rows["threshold_fit"], temperature, combined_manifest, calibration_attestation
    )
    audit_rows = _materialize_calibrated_rows(
        rows["validation_audit"], temperature, combined_manifest, calibration_attestation
    )
    return QTProbabilityCalibrationResult(
        status="CALIBRATED",
        temperature=temperature,
        calibration_attestation_id=calibration_attestation,
        model_artifact_id=manifest.model_artifact_id,
        model_version=manifest.model_version,
        training_data_cutoff=manifest.training_data_cutoff,
        label_config_fingerprint=manifest.label_config_fingerprint,
        calibration_support_policy_id=manifest.calibration_support_policy_id,
        partition_manifest_ids=MappingProxyType(dict(manifest.partition_manifest_ids)),
        combined_partition_manifest_id=combined_manifest,
        scan_ledger_manifest_id=manifest.scan_ledger_manifest_id,
        horizon=manifest.horizon, tau_id=manifest.tau_id,
        probability_calibration_row_ids=tuple(
            item.row.row_id for item in rows["probability_calibration_fit"]
        ),
        probability_calibration_episode_ids=tuple(sorted({
            item.row.q_episode_id for item in rows["probability_calibration_fit"]
        })),
        labelled_probability_calibration_episode_ids=tuple(sorted(grouped)),
        threshold_fit_row_ids=tuple(row.row_id for row in threshold_rows),
        threshold_fit_episode_ids=tuple(sorted({
            row.q_episode_id for row in threshold_rows
        })),
        validation_audit_row_ids=tuple(row.row_id for row in audit_rows),
        validation_audit_episode_ids=tuple(sorted({
            row.q_episode_id for row in audit_rows
        })),
        probability_calibration_week_ids=_week_ids(days[PARTITIONS[0]]),
        threshold_fit_week_ids=_week_ids(days[PARTITIONS[1]]),
        validation_audit_week_ids=_week_ids(days[PARTITIONS[2]]),
        temporal_test_week_ids=_week_ids(days[PARTITIONS[3]]),
        unseen_instrument_test_week_ids=_week_ids(days[PARTITIONS[4]]),
        threshold_fit_rows=threshold_rows,
        validation_audit_rows=audit_rows,
        complete_probability_calibration_days=days[PARTITIONS[0]],
        complete_threshold_fit_days=days[PARTITIONS[1]],
        complete_validation_audit_days=days[PARTITIONS[2]],
        complete_temporal_test_days=days[PARTITIONS[3]],
        complete_unseen_instrument_test_days=days[PARTITIONS[4]],
        class_episode_support=MappingProxyType(support),
        purged_probability_calibration_episode_ids=purged_cal,
        purged_threshold_fit_episode_ids=purged_threshold,
        purged_validation_audit_episode_ids=purged_validation,
        not_evaluable_reasons=(),
    )


def _eligible_validation_rows(
    rows: Sequence[EarlyWarningScoreRow],
) -> tuple[EarlyWarningScoreRow, ...]:
    eligible: list[EarlyWarningScoreRow] = []
    for row in rows:
        if row.forecast_available_at is None or row.probabilities is None:
            continue
        if row.outcome_state is None:
            continue
        deadline = row.outcome_start_at + row.tau
        if row.forecast_available_at > deadline:
            continue
        if row.outcome_state == "early_target":
            lower = row.target_touch_lower_bound_at
            if lower is None or row.forecast_available_at >= lower:
                continue
        eligible.append(row)
    return tuple(eligible)


def qt_probability_calibration_diagnostics(
    validation_rows: Sequence[EarlyWarningScoreRow],
    *,
    reliability_bin_count: int = 10,
) -> QTProbabilityCalibrationDiagnostics:
    """Calculate event-weighted validation-only diagnostics after T is frozen."""
    if any(row.partition != "validation_audit" for row in validation_rows):
        raise ValueError("Calibration diagnostics accept validation_audit rows only.")
    if (
        isinstance(reliability_bin_count, bool)
        or not isinstance(reliability_bin_count, int)
        or reliability_bin_count < 2
    ):
        raise ValueError("reliability_bin_count must be an integer of at least two.")
    eligible = _eligible_validation_rows(validation_rows)
    episode_labels: dict[str, str] = {}
    episode_rows: dict[str, list[EarlyWarningScoreRow]] = {}
    for row in eligible:
        if row.outcome_state is None:
            continue
        previous = episode_labels.get(row.q_episode_id)
        if previous is not None and previous != row.outcome_state:
            raise ValueError("Validation Q episode has conflicting four-state outcomes.")
        episode_labels[row.q_episode_id] = row.outcome_state
        episode_rows.setdefault(row.q_episode_id, []).append(row)
    supports = {name: 0 for name in CLASSES}
    for label in episode_labels.values():
        supports[label] += 1
    per_episode_losses: dict[str, list[Decimal]] = {}
    per_episode_briers: dict[str, list[Decimal]] = {}
    for episode_id, rows in episode_rows.items():
        label = episode_labels[episode_id]
        true_index = CLASSES.index(label)
        losses: list[Decimal] = []
        briers: list[Decimal] = []
        for row in rows:
            if row.probabilities is None:
                continue
            values = tuple(getattr(row.probabilities, name) for name in CLASSES)
            with localcontext() as context:
                context.prec = _PRECISION
                probability = values[true_index]
                losses.append(
                    -probability.ln() if probability > _ZERO else Decimal("Infinity")
                )
                briers.append(
                    sum(
                        (
                            (
                                value
                                - (_ONE if index == true_index else _ZERO)
                            ) ** 2
                            for index, value in enumerate(values)
                        ),
                        _ZERO,
                    )
                )
        if losses:
            per_episode_losses[episode_id] = losses
            per_episode_briers[episode_id] = briers
    loss_values = [
        sum(values, _ZERO) / Decimal(len(values))
        for values in per_episode_losses.values()
    ]
    brier_values = [
        sum(values, _ZERO) / Decimal(len(values))
        for values in per_episode_briers.values()
    ]
    log_loss = (
        sum(loss_values, _ZERO) / Decimal(len(loss_values)) if loss_values else None
    )
    brier = (
        sum(brier_values, _ZERO) / Decimal(len(brier_values)) if brier_values else None
    )
    bins: list[QTReliabilityBin] = []
    for class_name in CLASSES:
        per_episode_scores: dict[str, list[Decimal]] = {}
        for episode_id, rows in episode_rows.items():
            for row in rows:
                if row.probabilities is not None:
                    per_episode_scores.setdefault(episode_id, []).append(
                        getattr(row.probabilities, class_name)
                    )
        bucketed: list[list[tuple[Decimal, bool, str, int]]] = [
            [] for _ in range(reliability_bin_count)
        ]
        for episode_id, scores in per_episode_scores.items():
            mean_score = sum(scores, _ZERO) / Decimal(len(scores))
            index = min(
                int(mean_score * Decimal(reliability_bin_count)),
                reliability_bin_count - 1,
            )
            bucketed[index].append(
                (
                    mean_score,
                    episode_labels[episode_id] == class_name,
                    episode_id,
                    len(scores),
                )
            )
        for index, bucket in enumerate(bucketed):
            if bucket:
                bins.append(
                    QTReliabilityBin(
                        class_name=class_name,
                        bin_index=index,
                        observation_count=sum(item[3] for item in bucket),
                        episode_count=len(bucket),
                        mean_probability=(
                            sum((item[0] for item in bucket), _ZERO) / Decimal(len(bucket))
                        ),
                        observed_frequency=(
                            sum(
                                (_ONE if item[1] else _ZERO for item in bucket), _ZERO
                            ) / Decimal(len(bucket))
                        ),
                    )
                )
            else:
                bins.append(
                    QTReliabilityBin(
                        class_name=class_name,
                        bin_index=index,
                        observation_count=0,
                        episode_count=0,
                        mean_probability=None,
                        observed_frequency=None,
                    )
                )
    return QTProbabilityCalibrationDiagnostics(
        multiclass_log_loss=log_loss,
        multiclass_brier=brier,
        class_episode_support=MappingProxyType(supports),
        reliability_bins=tuple(bins),
        early_target_reliability_bins=tuple(
            item for item in bins if item.class_name == "early_target"
        ),
        excluded_tau_boundary_episode_count=len({
            row.q_episode_id for row in validation_rows
            if row.outcome_exclusion_reason == "target_touch_time_overlaps_tau_boundary"
        }),
        excluded_unavailable_or_late_episode_count=len({
            row.q_episode_id for row in validation_rows
            if row.forecast_available_at is None
            or (
                row.forecast_available_at is not None
                and row.forecast_available_at > row.outcome_start_at + row.tau
            )
            or (
                row.outcome_state == "early_target"
                and row.target_touch_lower_bound_at is not None
                and row.forecast_available_at is not None
                and row.forecast_available_at >= row.target_touch_lower_bound_at
            )
        }),
    )


def select_q_t_alert_family_policy_after_calibration(
    result: QTProbabilityCalibrationResult,
    *,
    candidate_thresholds: Sequence[Decimal] = DEFAULT_EARLY_THRESHOLD_GRID,
) -> QTEarlyAlertFamilySelection:
    """Run the unchanged family selector on the frozen, later threshold_fit block."""
    if (
        result.status != "CALIBRATED"
        or result.temperature is None
        or result.calibration_attestation_id is None
    ):
        raise ValueError(
            "Probability calibration is NOT_EVALUABLE; threshold selection is blocked."
        )
    from .q_t_alert_family import select_q_t_alert_family_policy

    return select_q_t_alert_family_policy(
        result.threshold_fit_rows,
        result.validation_audit_rows,
        result.complete_threshold_fit_days,
        complete_validation_days=result.complete_validation_audit_days,
        complete_temporal_test_days=result.complete_temporal_test_days,
        complete_unseen_instrument_test_days=result.complete_unseen_instrument_test_days,
        partition_manifest_id=result.combined_partition_manifest_id,
        scan_ledger_manifest_id=result.scan_ledger_manifest_id,
        calibration_attestation_id=result.calibration_attestation_id,
        candidate_thresholds=candidate_thresholds,
        fit_partition="threshold_fit",
    )
