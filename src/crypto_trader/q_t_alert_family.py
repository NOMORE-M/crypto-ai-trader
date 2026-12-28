"""Research-only deterministic family policy for Q_t early-warning alerts.

The helper consumes caller-attested, already-calibrated per-cell score rows.
It is isolated from production inference and decision paths.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from statistics import median
from types import MappingProxyType
from typing import Literal

from .early_warning_threshold import (
    ACTIONABLE_ENTRY_EQ_LIMIT,
    DEFAULT_EARLY_THRESHOLD_GRID,
    FALSE_ALERT_BUDGET,
    MIN_COMPLETE_CALENDAR_WEEKS,
    MIN_COMPLETE_UTC_DAYS,
    MIN_EARLY_EVENT_EPISODES,
    MIN_EARLY_EVENT_WEEKS,
    EarlyWarningScoreRow,
    _WeekCluster,
    _bootstrap_intervals,
    _poisson_upper_rate,
)
from .surge_evaluation import DEFAULT_SURGE_HORIZONS, default_surge_early_windows

QT_ALERT_FAMILY_POLICY_ID = "q_t_alert_family_policy_v1"
QT_ALERT_FAMILY_POLICY_VERSION = 1
QT_ALERT_FAMILY_BUDGET = FALSE_ALERT_BUDGET
_ZERO = Decimal("0")
_ONE = Decimal("1")

CellKey = tuple[str, str]
PolicyMode = Literal["canonical", "union"]
SelectionStatus = Literal["SELECTED", "NOT_EVALUABLE", "NO_FEASIBLE_THRESHOLD"]
TimingCertainty = Literal["EARLY", "AMBIGUOUS", "LATE", "MISSING"]

DEFAULT_ENABLED_CELLS: tuple[tuple[str, str, timedelta], ...] = tuple(
    (horizon, tau_id, tau)
    for horizon, _duration in DEFAULT_SURGE_HORIZONS
    for tau_id, tau in default_surge_early_windows()[horizon]
)
DEFAULT_CELL_PRIORITY: tuple[CellKey, ...] = tuple(
    (horizon, tau_id) for horizon, tau_id, _tau in DEFAULT_ENABLED_CELLS
)
CANONICAL_CELL: CellKey = ("15m", "primary_min_h3_15m")
if len(DEFAULT_ENABLED_CELLS) != 28 or CANONICAL_CELL not in DEFAULT_CELL_PRIORITY:
    raise RuntimeError("The frozen Q_t alert family must contain the canonical 28 cells.")


@dataclass(frozen=True, slots=True)
class FamilyCellMetrics:
    """Per-cell diagnostics; these never replace the family-union denominator."""

    horizon: str
    tau_id: str
    row_count: int
    forecast_row_count: int
    missing_forecast_row_count: int
    q_episode_count: int
    forecast_covered_episode_count: int
    first_alert_episode_count: int
    early_event_episode_count: int
    detected_early_event_count: int
    false_alert_episode_count: int
    false_alerts_per_complete_utc_day: Decimal | None
    availability: Literal["AVAILABLE", "UNAVAILABLE"]


@dataclass(frozen=True, slots=True)
class FamilyAlertEpisodeResult:
    """One operational first alert, or one eligible physical episode without one."""

    q_episode_id: str
    start_day: date
    is_early_event: bool
    is_censored: bool
    is_tau_boundary_censored: bool
    missing_enabled_cell_count: int
    detected_early: bool
    false_alert: bool
    false_alert_class: Literal["late_target_only", "stop_first", "no_event"] | None
    winner_cell: CellKey | None
    winner_row_id: str | None
    forecast_available_at: datetime | None
    winning_early_probability: Decimal | None
    winning_threshold: Decimal | None
    target_lower_bound_at: datetime | None
    target_upper_bound_at: datetime | None
    warning_timing_certainty: TimingCertainty
    conservative_lead_seconds: Decimal | None
    duplicate_alerts_suppressed: int
    cross_cell_disagreement: bool
    entry_low_quality: Decimal | None
    actionable_entry: bool


@dataclass(frozen=True, slots=True)
class FamilyThresholdMetrics:
    """Family-level operating-point metrics plus transparent per-cell diagnostics."""

    mode: PolicyMode
    threshold: Decimal
    status: Literal["EVALUABLE", "NOT_EVALUABLE"]
    uncertainty_status: Literal["PROVISIONAL", "NOT_EVALUABLE"]
    not_evaluable_reasons: tuple[str, ...]
    eligible_early_episode_count: int
    detected_early_episode_count: int
    missed_early_episode_count: int
    event_recall: Decimal | None
    event_recall_ci_95: tuple[Decimal, Decimal] | None
    unique_false_alert_episode_count: int
    false_alert_episodes_per_complete_utc_day: Decimal | None
    false_alert_rate_upper_95: Decimal | None
    false_alert_budget: Decimal
    meets_false_alert_budget: bool | None
    complete_eligible_utc_day_count: int
    complete_calendar_week_cluster_count: int
    early_event_week_cluster_count: int
    late_target_only_false_alerts: int
    stop_first_false_alerts: int
    no_event_false_alerts: int
    physical_q_episode_count: int
    operational_first_alert_episode_count: int
    duplicate_alerts_suppressed: int
    cross_cell_disagreement_episode_count: int
    tau_boundary_censored_episode_count: int
    missing_cell_episode_count: int
    missing_forecast_observation_count: int
    actionable_entry_count: int
    actionable_entry_recall: Decimal | None
    median_entry_low_quality: Decimal | None
    median_conservative_lead_seconds: Decimal | None
    median_after_cost_net_return: Decimal | None
    cost_complete_detection_count: int
    winning_cell_counts: Mapping[CellKey, int]
    per_cell: tuple[FamilyCellMetrics, ...]


@dataclass(frozen=True, slots=True)
class FamilyModeSelection:
    """One operating policy selected using calibration_fit only."""

    mode: PolicyMode
    status: SelectionStatus
    selected_threshold: Decimal | None
    candidate_metrics: tuple[FamilyThresholdMetrics, ...]


@dataclass(frozen=True, slots=True)
class QTEarlyAlertFamilySelection:
    """Frozen two-policy comparison and exact validation-audit input fingerprint."""

    policy_id: str
    policy_version: int
    status: SelectionStatus
    selected_mode: PolicyMode | None
    selected_threshold: Decimal | None
    canonical_cell: CellKey
    enabled_cells: tuple[tuple[str, str, timedelta], ...]
    cell_priority: tuple[CellKey, ...]
    canonical_selection: FamilyModeSelection
    union_selection: FamilyModeSelection
    partition_manifest_id: str
    scan_ledger_manifest_id: str
    calibration_attestation_id: str
    complete_calibration_days: tuple[date, ...]
    complete_validation_days: tuple[date, ...]
    complete_temporal_test_days: tuple[date, ...]
    complete_unseen_instrument_test_days: tuple[date, ...]
    validation_row_keys: frozenset[tuple[str, str, str]]
    validation_rows_fingerprint: str
    excluded_cross_partition_q_episode_ids: frozenset[str]
    duplicate_calibration_row_count: int
    duplicate_validation_row_count: int
    fit_partition: Literal["calibration_fit", "threshold_fit"] = "calibration_fit"

    @property
    def complete_threshold_fit_days(self) -> tuple[date, ...]:
        """The fit-day manifest when this selection uses the new three-way split."""
        return self.complete_calibration_days if self.fit_partition == "threshold_fit" else ()


@dataclass(frozen=True, slots=True)
class QTEarlyAlertFamilyAudit:
    """One-shot validation audit; it cannot alter the frozen policy or cutoff."""

    policy_id: str
    mode: PolicyMode
    threshold: Decimal
    metrics: FamilyThresholdMetrics
    episodes: tuple[FamilyAlertEpisodeResult, ...]
    duplicate_validation_row_count: int
    excluded_validation_q_episode_ids: frozenset[str]


@dataclass(frozen=True, slots=True)
class _CellEpisode:
    cell: CellKey
    rows: tuple[EarlyWarningScoreRow, ...]
    early_event: bool
    censored: bool
    target_lower: datetime | None
    target_upper: datetime | None
    first_alert: EarlyWarningScoreRow | None


@dataclass(frozen=True, slots=True)
class _WeekSupport:
    clusters: tuple[_WeekCluster, ...]
    event_weeks: int
    reasons: tuple[str, ...]
    recall: Decimal | None
    recall_ci: tuple[Decimal, Decimal] | None
    point_false_rate: Decimal | None
    upper_false_rate: Decimal | None


def _cell_key(row: EarlyWarningScoreRow) -> CellKey:
    return (row.horizon, row.tau_id)


def _cell_tau_map() -> Mapping[CellKey, timedelta]:
    return MappingProxyType(
        {(horizon, tau_id): tau for horizon, tau_id, tau in DEFAULT_ENABLED_CELLS}
    )


def _validate_family_definition() -> None:
    if len(DEFAULT_ENABLED_CELLS) != 28 or len(set(DEFAULT_CELL_PRIORITY)) != 28:
        raise RuntimeError("The Q_t family definition must remain 28 distinct cells.")
    if set(DEFAULT_CELL_PRIORITY) != set(_cell_tau_map()):
        raise RuntimeError("The Q_t priority order must cover every enabled cell exactly once.")
    if CANONICAL_CELL != DEFAULT_CELL_PRIORITY[0]:
        raise RuntimeError("The canonical cell must remain the predeclared first-priority cell.")


def _normalise_partition_rows(
    rows: Sequence[EarlyWarningScoreRow],
    expected_partition: str,
    *,
    allow_empty: bool,
) -> tuple[tuple[EarlyWarningScoreRow, ...], int]:
    if not rows and not allow_empty:
        raise ValueError(f"{expected_partition} rows are required.")
    unique: dict[tuple[str, str, str], EarlyWarningScoreRow] = {}
    duplicate_count = 0
    tau_map = _cell_tau_map()
    for row in rows:
        if not isinstance(row, EarlyWarningScoreRow):
            raise ValueError("Family inputs must be EarlyWarningScoreRow values.")
        if row.partition != expected_partition:
            raise ValueError(f"Expected only {expected_partition} rows.")
        key = (row.horizon, row.tau_id, row.row_id)
        expected_tau = tau_map.get((row.horizon, row.tau_id))
        if expected_tau is None or row.tau != expected_tau:
            raise ValueError("Every row must belong to one of the frozen 28 H/tau cells.")
        previous = unique.get(key)
        if previous is not None:
            if previous != row:
                raise ValueError("Conflicting duplicate row IDs exist within one H/tau cell.")
            duplicate_count += 1
            continue
        unique[key] = row
    ordered = tuple(
        sorted(
            unique.values(),
            key=lambda row: (
                DEFAULT_CELL_PRIORITY.index(_cell_key(row)),
                row.q_episode_id,
                row.feature_as_of,
                row.row_id,
            ),
        )
    )
    return ordered, duplicate_count


def _validate_manifest_rows(
    partitions: Sequence[Sequence[EarlyWarningScoreRow]],
    partition_manifest_id: str,
    calibration_attestation_id: str,
) -> None:
    row_keys: set[tuple[str, str, str]] = set()
    global_row_ids: set[str] = set()
    for rows in partitions:
        for row in rows:
            if row.partition_manifest_id != partition_manifest_id:
                raise ValueError("Every row must match the frozen partition manifest.")
            if row.calibration_attestation_id != calibration_attestation_id:
                raise ValueError("Every forecast must match the frozen calibration attestation.")
            key = (row.horizon, row.tau_id, row.row_id)
            if key in row_keys or row.row_id in global_row_ids:
                raise ValueError("Feature row IDs must be globally unique across all partitions.")
            row_keys.add(key)
            global_row_ids.add(row.row_id)


def _validate_days(days: Sequence[date], name: str) -> tuple[date, ...]:
    if any(type(day) is not date for day in days):
        raise ValueError(f"{name} must contain UTC date values.")
    if len(set(days)) != len(days):
        raise ValueError(f"{name} must not contain duplicate dates.")
    return tuple(sorted(days))


def _validate_partition_dates(
    partitions: Sequence[Sequence[EarlyWarningScoreRow]],
    day_manifests: Sequence[Sequence[date]],
) -> None:
    row_days = [
        {row.feature_as_of.date() for row in rows}
        for rows in partitions
    ]
    manifest_days = [set(days) for days in day_manifests]
    for index, days in enumerate(row_days):
        if any(days & other for other in row_days[index + 1:]):
            raise ValueError("A UTC cohort day cannot contain rows from multiple partitions.")
    for index, days in enumerate(manifest_days):
        if any(days & other for other in manifest_days[index + 1:]):
            raise ValueError("Complete UTC day manifests must be disjoint across partitions.")
    for manifest_index, days in enumerate(manifest_days):
        for row_index, partition_rows in enumerate(row_days):
            if manifest_index != row_index and days & partition_rows:
                raise ValueError(
                    "A complete-day manifest cannot overlap another partition's rows."
                )
    if (
        day_manifests[0]
        and day_manifests[1]
        and max(day_manifests[0]) >= min(day_manifests[1])
    ):
        raise ValueError("Validation-audit complete days must follow calibration-fit days.")
    if (
        day_manifests[1]
        and day_manifests[2]
        and max(day_manifests[1]) >= min(day_manifests[2])
    ):
        raise ValueError("Temporal-test complete days must follow validation-audit days.")


def _cross_partition_episode_ids(
    fit_rows: Sequence[EarlyWarningScoreRow],
    audit_rows: Sequence[EarlyWarningScoreRow],
    test_rows: Sequence[EarlyWarningScoreRow],
) -> frozenset[str]:
    fit_ids = {row.q_episode_id for row in fit_rows}
    audit_ids = {row.q_episode_id for row in audit_rows}
    test_ids = {row.q_episode_id for row in test_rows}
    return frozenset(
        (fit_ids & audit_ids) | (fit_ids & test_ids) | (audit_ids & test_ids)
    )


def _rows_fingerprint(rows: Sequence[EarlyWarningScoreRow]) -> str:
    records = [
        repr(row)
        for row in sorted(
            rows,
            key=lambda item: (
                item.horizon, item.tau_id, item.q_episode_id,
                item.feature_as_of, item.row_id,
            ),
        )
    ]
    return sha256("\n".join(records).encode("utf-8")).hexdigest()


def _episode_cell_groups(
    rows: Sequence[EarlyWarningScoreRow],
) -> Mapping[str, Mapping[CellKey, tuple[EarlyWarningScoreRow, ...]]]:
    grouped: dict[str, dict[CellKey, list[EarlyWarningScoreRow]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for row in rows:
        grouped[row.q_episode_id][_cell_key(row)].append(row)
    return MappingProxyType(
        {
            episode_id: MappingProxyType(
                {
                    cell: tuple(sorted(items, key=lambda item: (item.feature_as_of, item.row_id)))
                    for cell, items in cells.items()
                }
            )
            for episode_id, cells in grouped.items()
        }
    )


def _first_cell_alert(
    rows: Sequence[EarlyWarningScoreRow],
    threshold: Decimal,
) -> EarlyWarningScoreRow | None:
    candidates = [
        row
        for row in rows
        if row.forecast_available_at is not None
        and row.probabilities is not None
        and row.probabilities.early_probability >= threshold
        and row.forecast_available_at <= row.outcome_start_at + row.tau
    ]
    if not candidates:
        return None
    def alert_order(
        row: EarlyWarningScoreRow,
    ) -> tuple[datetime, Decimal, datetime, str]:
        if row.forecast_available_at is None or row.probabilities is None:
            raise ValueError("A cell alert candidate requires an available forecast and score.")
        return (
            row.forecast_available_at,
            -row.probabilities.early_probability,
            row.feature_as_of,
            row.row_id,
        )

    return min(candidates, key=alert_order)


def _cell_episode(
    cell: CellKey,
    rows: Sequence[EarlyWarningScoreRow],
    threshold: Decimal,
) -> _CellEpisode:
    definite = [
        row for row in rows
        if row.outcome_state == "early_target"
        and row.target_touch_lower_bound_at is not None
        and row.target_touch_upper_bound_at is not None
        and row.target_touch_upper_bound_at <= row.outcome_start_at + row.tau
    ]
    boundary = [
        row for row in rows
        if row.outcome_state is None
        or row.outcome_exclusion_reason == "target_touch_time_overlaps_tau_boundary"
    ]
    early = bool(definite)
    censored = not early and bool(boundary)
    target_candidates = definite or [
        row for row in boundary
        if row.target_touch_lower_bound_at is not None
        and row.target_touch_upper_bound_at is not None
    ]
    selected_target = (
        min(
            target_candidates,
            key=lambda row: (
                row.target_touch_lower_bound_at or datetime.max.replace(tzinfo=UTC),
                row.target_touch_upper_bound_at or datetime.max.replace(tzinfo=UTC),
                row.row_id,
            ),
        )
        if target_candidates else None
    )
    return _CellEpisode(
        cell=cell,
        rows=tuple(rows),
        early_event=early,
        censored=censored,
        target_lower=(
            selected_target.target_touch_lower_bound_at if selected_target is not None else None
        ),
        target_upper=(
            selected_target.target_touch_upper_bound_at if selected_target is not None else None
        ),
        first_alert=_first_cell_alert(rows, threshold),
    )


def _priority_for_alert(
    alert: EarlyWarningScoreRow,
    priority: Mapping[CellKey, int],
) -> tuple[datetime, Decimal, int, datetime, str]:
    if alert.forecast_available_at is None or alert.probabilities is None:
        raise ValueError("A family alert candidate requires an available forecast and score.")
    return (
        alert.forecast_available_at,
        -alert.probabilities.early_probability,
        priority[_cell_key(alert)],
        alert.feature_as_of,
        alert.row_id,
    )


def _family_first_alert(
    cell_episodes: Mapping[CellKey, _CellEpisode],
    mode: PolicyMode,
) -> tuple[CellKey, EarlyWarningScoreRow] | None:
    allowed = (CANONICAL_CELL,) if mode == "canonical" else DEFAULT_CELL_PRIORITY
    priority = {cell: index for index, cell in enumerate(DEFAULT_CELL_PRIORITY)}
    candidates: list[tuple[CellKey, EarlyWarningScoreRow]] = []
    for cell, data in cell_episodes.items():
        if cell in allowed and data.first_alert is not None:
            candidates.append((cell, data.first_alert))
    if not candidates:
        return None
    return min(candidates, key=lambda item: _priority_for_alert(item[1], priority))


def _timing_certainty(
    winner: EarlyWarningScoreRow | None,
    target_lower: datetime | None,
    target_upper: datetime | None,
) -> TimingCertainty:
    if winner is None or winner.forecast_available_at is None:
        return "MISSING"
    available = winner.forecast_available_at
    if target_lower is None or target_upper is None:
        return "MISSING"
    if available < target_lower:
        return "EARLY"
    if available < target_upper:
        return "AMBIGUOUS"
    return "LATE"


def _false_class(
    cell_episodes: Mapping[CellKey, _CellEpisode],
) -> Literal["late_target_only", "stop_first", "no_event"]:
    states = {
        row.outcome_state
        for item in cell_episodes.values()
        for row in item.rows
        if row.outcome_state is not None
    }
    if "late_target" in states:
        return "late_target_only"
    if "stop_first" in states:
        return "stop_first"
    return "no_event"


def _episode_result(
    q_episode_id: str,
    start_day: date,
    cell_episodes: Mapping[CellKey, _CellEpisode],
    mode: PolicyMode,
    threshold: Decimal,
) -> FamilyAlertEpisodeResult:
    early_cells = [item for item in cell_episodes.values() if item.early_event]
    boundary_cells = [item for item in cell_episodes.values() if item.censored]
    is_early = bool(early_cells)
    active_cells = (
        (CANONICAL_CELL,) if mode == "canonical" else DEFAULT_CELL_PRIORITY
    )
    missing_enabled_cells = sum(
        cell not in cell_episodes for cell in active_cells
    )
    is_tau_boundary_censored = not is_early and bool(boundary_cells)
    is_censored = not is_early and (
        is_tau_boundary_censored or missing_enabled_cells > 0
    )
    target_candidates = early_cells if early_cells else boundary_cells
    target_cell = (
        min(
            target_candidates,
            key=lambda item: (
                item.target_lower or datetime.max.replace(tzinfo=UTC),
                item.target_upper or datetime.max.replace(tzinfo=UTC),
                DEFAULT_CELL_PRIORITY.index(item.cell),
            ),
        )
        if target_candidates else None
    )
    target_lower = target_cell.target_lower if target_cell is not None else None
    target_upper = target_cell.target_upper if target_cell is not None else None
    winner_pair = _family_first_alert(cell_episodes, mode)
    winner_cell, winner = winner_pair if winner_pair is not None else (None, None)
    winner_cell_data = cell_episodes.get(winner_cell) if winner_cell is not None else None
    availability = winner.forecast_available_at if winner is not None else None
    own_early = bool(
        winner_cell_data is not None
        and winner_cell_data.early_event
        and winner_cell_data.target_lower is not None
        and availability is not None
        and availability < winner_cell_data.target_lower
    )
    detected = bool(
        is_early
        and own_early
        and availability is not None
        and target_lower is not None
        and availability < target_lower
    )
    false_alert = bool(winner is not None and not is_early and not is_censored)
    false_class = _false_class(cell_episodes) if false_alert else None
    alerts = [
        item.first_alert
        for item in cell_episodes.values()
        if item.first_alert is not None
    ]
    duplicate_count = max(0, len(alerts) - 1) if mode == "union" else 0
    available_cell_alerts = [
        item.first_alert is not None
        for item in cell_episodes.values()
        if any(row.forecast_available_at is not None for row in item.rows)
    ]
    disagreement = bool(
        len(available_cell_alerts) >= 2
        and any(available_cell_alerts)
        and not all(available_cell_alerts)
    )
    timing = (
        "MISSING"
        if winner is None
        else (
            "AMBIGUOUS"
            if is_tau_boundary_censored and not is_early
            else _timing_certainty(winner, target_lower, target_upper)
        )
    )
    lead: Decimal | None = None
    entry_eq: Decimal | None = None
    actionable = False
    if detected and winner is not None and availability is not None and target_lower is not None:
        delta = target_lower - availability
        lead = (
            Decimal(delta.days * 86400 + delta.seconds)
            + Decimal(delta.microseconds) / Decimal("1000000")
        )
        evidence = winner.entry_quality_evidence
        if (
            evidence is not None
            and evidence.entry_fill_available_at < target_lower
            and evidence.entry_unit_value <= evidence.maximum_entry_unit_cost
        ):
            entry_eq = evidence.entry_low_quality
            actionable = entry_eq < ACTIONABLE_ENTRY_EQ_LIMIT
    return FamilyAlertEpisodeResult(
        q_episode_id=q_episode_id,
        start_day=start_day,
        is_early_event=is_early,
        is_censored=is_censored,
        is_tau_boundary_censored=is_tau_boundary_censored,
        missing_enabled_cell_count=missing_enabled_cells,
        detected_early=detected,
        false_alert=false_alert,
        false_alert_class=false_class,
        winner_cell=winner_cell,
        winner_row_id=winner.row_id if winner is not None else None,
        forecast_available_at=availability,
        winning_early_probability=(
            winner.probabilities.early_probability
            if winner is not None and winner.probabilities is not None else None
        ),
        winning_threshold=threshold if winner is not None else None,
        target_lower_bound_at=target_lower,
        target_upper_bound_at=target_upper,
        warning_timing_certainty=timing,
        conservative_lead_seconds=lead,
        duplicate_alerts_suppressed=duplicate_count,
        cross_cell_disagreement=disagreement,
        entry_low_quality=entry_eq,
        actionable_entry=actionable,
    )


def _eligible_family_episodes(
    rows: Sequence[EarlyWarningScoreRow],
    threshold: Decimal,
    mode: PolicyMode,
    complete_days: tuple[date, ...],
) -> tuple[tuple[FamilyAlertEpisodeResult, ...], Mapping[str, Mapping[CellKey, _CellEpisode]]]:
    day_set = frozenset(complete_days)
    all_groups = _episode_cell_groups(rows)
    results: list[FamilyAlertEpisodeResult] = []
    cell_maps: dict[str, Mapping[CellKey, _CellEpisode]] = {}
    for q_episode_id, all_cells in all_groups.items():
        all_rows = [row for cell_rows in all_cells.values() for row in cell_rows]
        start_day = min(row.feature_as_of.date() for row in all_rows)
        if start_day not in day_set:
            continue
        complete_rows = [
            row for row in all_rows if row.feature_as_of.date() in day_set
        ]
        if not complete_rows:
            continue
        complete_groups = _episode_cell_groups(complete_rows)[q_episode_id]
        cell_data = MappingProxyType(
            {
                cell: _cell_episode(cell, cell_rows, threshold)
                for cell, cell_rows in complete_groups.items()
            }
        )
        results.append(
            _episode_result(q_episode_id, start_day, cell_data, mode, threshold)
        )
        cell_maps[q_episode_id] = cell_data
    return (
        tuple(sorted(results, key=lambda item: (item.start_day, item.q_episode_id))),
        MappingProxyType(cell_maps),
    )


def _cell_metrics(
    rows: Sequence[EarlyWarningScoreRow],
    cell_maps: Mapping[str, Mapping[CellKey, _CellEpisode]],
    complete_day_count: int,
) -> tuple[FamilyCellMetrics, ...]:
    metrics: list[FamilyCellMetrics] = []
    for cell in DEFAULT_CELL_PRIORITY:
        cell_rows = [row for row in rows if _cell_key(row) == cell]
        cell_episodes = [
            cells[cell] for cells in cell_maps.values() if cell in cells
        ]
        alert_count = sum(item.first_alert is not None for item in cell_episodes)
        early_count = sum(item.early_event for item in cell_episodes)
        detected_count = sum(
            item.early_event
            and item.first_alert is not None
            and item.target_lower is not None
            and item.first_alert.forecast_available_at is not None
            and item.first_alert.forecast_available_at < item.target_lower
            for item in cell_episodes
        )
        false_count = sum(
            item.first_alert is not None and not item.early_event and not item.censored
            for item in cell_episodes
        )
        forecast_count = sum(
            row.forecast_available_at is not None and row.probabilities is not None
            for row in cell_rows
        )
        metrics.append(
            FamilyCellMetrics(
                horizon=cell[0],
                tau_id=cell[1],
                row_count=len(cell_rows),
                forecast_row_count=forecast_count,
                missing_forecast_row_count=len(cell_rows) - forecast_count,
                q_episode_count=len(cell_episodes),
                forecast_covered_episode_count=sum(
                    any(
                        row.forecast_available_at is not None and row.probabilities is not None
                        for row in item.rows
                    )
                    for item in cell_episodes
                ),
                first_alert_episode_count=alert_count,
                early_event_episode_count=early_count,
                detected_early_event_count=detected_count,
                false_alert_episode_count=false_count,
                false_alerts_per_complete_utc_day=(
                    Decimal(false_count) / Decimal(complete_day_count)
                    if complete_day_count else None
                ),
                availability="AVAILABLE" if forecast_count else "UNAVAILABLE",
            )
        )
    return tuple(metrics)


def _family_week_support(
    complete_days: tuple[date, ...],
    episodes: Sequence[FamilyAlertEpisodeResult],
) -> _WeekSupport:
    days_by_week: dict[date, set[date]] = defaultdict(set)
    for day in complete_days:
        monday = day - timedelta(days=day.weekday())
        days_by_week[monday].add(day)
    full_weeks = {
        monday for monday, days in days_by_week.items()
        if len(days) == 7
        and all(monday + timedelta(days=offset) in days for offset in range(7))
    }
    counts = {monday: [0, 0, 0] for monday in full_weeks}
    for event in episodes:
        monday = event.start_day - timedelta(days=event.start_day.weekday())
        if monday not in full_weeks:
            continue
        if event.is_early_event:
            counts[monday][0] += 1
            if event.detected_early:
                counts[monday][1] += 1
        if event.false_alert:
            counts[monday][2] += 1
    clusters = tuple(
        _WeekCluster(monday, *counts[monday]) for monday in sorted(full_weeks)
    )
    event_weeks = sum(cluster.eligible_early_events > 0 for cluster in clusters)
    clustered_early_count = sum(cluster.eligible_early_events for cluster in clusters)
    clustered_false_count = sum(cluster.false_alerts for cluster in clusters)
    early_count = sum(event.is_early_event for event in episodes)
    detected_count = sum(event.detected_early for event in episodes)
    reasons: list[str] = []
    if len(complete_days) < MIN_COMPLETE_UTC_DAYS:
        reasons.append("insufficient_complete_utc_days")
    if len(clusters) < MIN_COMPLETE_CALENDAR_WEEKS:
        reasons.append("insufficient_complete_calendar_week_clusters")
    if clustered_early_count < MIN_EARLY_EVENT_EPISODES:
        reasons.append("insufficient_distinct_early_event_episodes")
    if event_weeks < MIN_EARLY_EVENT_WEEKS:
        reasons.append("insufficient_early_event_week_clusters")
    recall = Decimal(detected_count) / Decimal(early_count) if early_count else None
    point_rate = (
        Decimal(sum(event.false_alert for event in episodes)) / Decimal(len(complete_days))
        if complete_days else None
    )
    recall_ci: tuple[Decimal, Decimal] | None = None
    upper_rate: Decimal | None = None
    if not reasons:
        recall_ci, bootstrap_upper = _bootstrap_intervals(clusters)
        upper_count = clustered_false_count
        effective_days = 7 * len(clusters)
        poisson_upper = _poisson_upper_rate(upper_count, effective_days, clusters)
        upper_rate = max(bootstrap_upper, poisson_upper, point_rate or _ZERO)
    return _WeekSupport(
        clusters=clusters,
        event_weeks=event_weeks,
        reasons=tuple(reasons),
        recall=recall,
        recall_ci=recall_ci,
        point_false_rate=point_rate,
        upper_false_rate=upper_rate,
    )


def _family_metric_for_threshold(
    rows: Sequence[EarlyWarningScoreRow],
    threshold: Decimal,
    mode: PolicyMode,
    complete_days: tuple[date, ...],
) -> FamilyThresholdMetrics:
    episodes, cell_maps = _eligible_family_episodes(
        rows, threshold, mode, complete_days
    )
    early = [event for event in episodes if event.is_early_event]
    detected = [event for event in early if event.detected_early]
    false_alerts = [event for event in episodes if event.false_alert]
    support = _family_week_support(complete_days, episodes)
    eligible_episode_ids = frozenset(cell_maps)
    complete_day_set = frozenset(complete_days)
    metric_rows = tuple(
        row for row in rows
        if row.q_episode_id in eligible_episode_ids
        and row.feature_as_of.date() in complete_day_set
    )
    per_cell = _cell_metrics(metric_rows, cell_maps, len(complete_days))
    active_cells = (CANONICAL_CELL,) if mode == "canonical" else DEFAULT_CELL_PRIORITY
    unavailable = [
        f"enabled_cell_unavailable:{cell[0]}:{cell[1]}"
        for cell in active_cells
        if not any(
            item.horizon == cell[0]
            and item.tau_id == cell[1]
            and item.availability == "AVAILABLE"
            for item in per_cell
        )
    ]
    reasons = (*support.reasons, *unavailable)
    status: Literal["EVALUABLE", "NOT_EVALUABLE"] = (
        "NOT_EVALUABLE" if reasons else "EVALUABLE"
    )
    upper = support.upper_false_rate if not reasons else None
    meets = upper <= QT_ALERT_FAMILY_BUDGET if upper is not None else None
    eq_values = [event.entry_low_quality for event in detected]
    complete_eq = (
        [value for value in eq_values if value is not None]
        if detected and all(value is not None for value in eq_values) else []
    )
    leads = [event.conservative_lead_seconds for event in detected]
    complete_leads = (
        [value for value in leads if value is not None]
        if detected and all(value is not None for value in leads) else []
    )
    return_values: list[Decimal] = []
    cost_complete_count = 0
    for event in detected:
        if event.winner_cell is None or event.winner_row_id is None:
            continue
        winner_rows = [
            row for row in rows
            if _cell_key(row) == event.winner_cell
            and row.q_episode_id == event.q_episode_id
            and row.row_id == event.winner_row_id
        ]
        winner_row = winner_rows[0] if winner_rows else None
        if winner_row is not None and winner_row.cost_complete:
            cost_complete_count += 1
            if winner_row.after_cost_net_return is not None:
                return_values.append(winner_row.after_cost_net_return)
    all_costs_complete = bool(detected) and cost_complete_count == len(detected)
    complete_returns = (
        return_values
        if all_costs_complete and len(return_values) == len(detected)
        else []
    )
    false_classes = {
        name: sum(event.false_alert_class == name for event in false_alerts)
        for name in ("late_target_only", "stop_first", "no_event")
    }
    winner_counts: dict[CellKey, int] = defaultdict(int)
    for event in episodes:
        if event.winner_cell is not None:
            winner_counts[event.winner_cell] += 1
    return FamilyThresholdMetrics(
        mode=mode,
        threshold=threshold,
        status=status,
        uncertainty_status="PROVISIONAL" if status == "EVALUABLE" else "NOT_EVALUABLE",
        not_evaluable_reasons=tuple(reasons),
        eligible_early_episode_count=len(early),
        detected_early_episode_count=len(detected),
        missed_early_episode_count=len(early) - len(detected),
        event_recall=support.recall if not reasons else None,
        event_recall_ci_95=support.recall_ci if not reasons else None,
        unique_false_alert_episode_count=len(false_alerts),
        false_alert_episodes_per_complete_utc_day=(
            support.point_false_rate if complete_days else None
        ),
        false_alert_rate_upper_95=upper,
        false_alert_budget=QT_ALERT_FAMILY_BUDGET,
        meets_false_alert_budget=meets,
        complete_eligible_utc_day_count=len(complete_days),
        complete_calendar_week_cluster_count=len(support.clusters),
        early_event_week_cluster_count=support.event_weeks,
        late_target_only_false_alerts=false_classes["late_target_only"],
        stop_first_false_alerts=false_classes["stop_first"],
        no_event_false_alerts=false_classes["no_event"],
        physical_q_episode_count=len(episodes),
        operational_first_alert_episode_count=sum(
            event.winner_cell is not None for event in episodes
        ),
        duplicate_alerts_suppressed=sum(event.duplicate_alerts_suppressed for event in episodes),
        cross_cell_disagreement_episode_count=sum(
            event.cross_cell_disagreement for event in episodes
        ),
        tau_boundary_censored_episode_count=sum(
            event.is_tau_boundary_censored for event in episodes
        ),
        missing_cell_episode_count=sum(
            event.missing_enabled_cell_count > 0 for event in episodes
        ),
        missing_forecast_observation_count=sum(
            row.forecast_available_at is None or row.probabilities is None
            for row in metric_rows
        ),
        actionable_entry_count=sum(event.actionable_entry for event in detected),
        actionable_entry_recall=(
            Decimal(sum(event.actionable_entry for event in detected)) / Decimal(len(early))
            if early else None
        ),
        median_entry_low_quality=Decimal(str(median(complete_eq))) if complete_eq else None,
        median_conservative_lead_seconds=(
            Decimal(str(median(complete_leads))) if complete_leads else None
        ),
        median_after_cost_net_return=(
            Decimal(str(median(complete_returns))) if complete_returns else None
        ),
        cost_complete_detection_count=cost_complete_count,
        winning_cell_counts=MappingProxyType(dict(winner_counts)),
        per_cell=per_cell,
    )


def _validate_thresholds(thresholds: Sequence[Decimal]) -> tuple[Decimal, ...]:
    if not thresholds:
        raise ValueError("At least one family early-probability threshold is required.")
    values: list[Decimal] = []
    for value in thresholds:
        if (
            not isinstance(value, Decimal)
            or not value.is_finite()
            or value <= _ZERO
            or value > _ONE
            or value == Decimal("0.70")
            or value not in DEFAULT_EARLY_THRESHOLD_GRID
        ):
            raise ValueError("Thresholds must use the frozen hundredth grid excluding 0.70.")
        if value in values:
            raise ValueError("Family threshold candidates must be unique.")
        values.append(value)
    return tuple(sorted(values))


def _select_threshold_metrics(
    candidates: Sequence[FamilyThresholdMetrics],
) -> FamilyThresholdMetrics:
    tied = list(candidates)
    best_recall = max(item.event_recall or _ZERO for item in tied)
    tied = [item for item in tied if item.event_recall == best_recall]
    if len(tied) == 1:
        return tied[0]
    if all(item.actionable_entry_recall is not None for item in tied):
        best_actionable = max(
            item.actionable_entry_recall
            for item in tied
            if item.actionable_entry_recall is not None
        )
        tied = [item for item in tied if item.actionable_entry_recall == best_actionable]
    if len(tied) == 1:
        return tied[0]
    if all(item.median_entry_low_quality is not None for item in tied):
        best_eq = min(
            item.median_entry_low_quality
            for item in tied
            if item.median_entry_low_quality is not None
        )
        tied = [item for item in tied if item.median_entry_low_quality == best_eq]
    if len(tied) == 1:
        return tied[0]
    if all(item.median_conservative_lead_seconds is not None for item in tied):
        best_lead = max(
            item.median_conservative_lead_seconds
            for item in tied
            if item.median_conservative_lead_seconds is not None
        )
        tied = [item for item in tied if item.median_conservative_lead_seconds == best_lead]
    if len(tied) == 1:
        return tied[0]
    if all(item.median_after_cost_net_return is not None for item in tied):
        best_return = max(
            item.median_after_cost_net_return
            for item in tied
            if item.median_after_cost_net_return is not None
        )
        tied = [item for item in tied if item.median_after_cost_net_return == best_return]
    if len(tied) == 1:
        return tied[0]
    best_rate = min(item.false_alert_episodes_per_complete_utc_day or _ZERO for item in tied)
    tied = [
        item for item in tied
        if (item.false_alert_episodes_per_complete_utc_day or _ZERO) == best_rate
    ]
    return max(tied, key=lambda item: item.threshold)


def _select_mode(
    mode: PolicyMode,
    metrics: tuple[FamilyThresholdMetrics, ...],
) -> FamilyModeSelection:
    evaluable = [item for item in metrics if item.status == "EVALUABLE"]
    feasible = [item for item in evaluable if item.meets_false_alert_budget is True]
    if feasible:
        winner = _select_threshold_metrics(feasible)
        return FamilyModeSelection(mode, "SELECTED", winner.threshold, metrics)
    if not evaluable:
        return FamilyModeSelection(mode, "NOT_EVALUABLE", None, metrics)
    return FamilyModeSelection(mode, "NO_FEASIBLE_THRESHOLD", None, metrics)


def _policy_mode_winner(
    canonical: FamilyModeSelection,
    union: FamilyModeSelection,
) -> tuple[PolicyMode | None, Decimal | None, SelectionStatus]:
    choices: list[FamilyThresholdMetrics] = []
    if canonical.status == "SELECTED" and canonical.selected_threshold is not None:
        choices.extend(
            item for item in canonical.candidate_metrics
            if item.threshold == canonical.selected_threshold and item.status == "EVALUABLE"
        )
    if union.status == "SELECTED" and union.selected_threshold is not None:
        choices.extend(
            item for item in union.candidate_metrics
            if item.threshold == union.selected_threshold and item.status == "EVALUABLE"
        )
    if not choices:
        if canonical.status == "NOT_EVALUABLE" and union.status == "NOT_EVALUABLE":
            return None, None, "NOT_EVALUABLE"
        return None, None, "NO_FEASIBLE_THRESHOLD"
    winner = _select_threshold_metrics(choices)
    # Exact policy-metric ties prefer the simpler, predeclared canonical channel.
    # Choices are appended canonical-first, so exact metric ties prefer the
    # simpler predeclared single-cell policy.
    return winner.mode, winner.threshold, "SELECTED"


def select_q_t_alert_family_policy(
    calibration_fit_rows: Sequence[EarlyWarningScoreRow],
    validation_audit_rows: Sequence[EarlyWarningScoreRow],
    complete_calibration_days: Sequence[date],
    *,
    complete_validation_days: Sequence[date],
    complete_temporal_test_days: Sequence[date],
    complete_unseen_instrument_test_days: Sequence[date],
    partition_manifest_id: str,
    scan_ledger_manifest_id: str,
    calibration_attestation_id: str,
    candidate_thresholds: Sequence[Decimal] = DEFAULT_EARLY_THRESHOLD_GRID,
    fit_partition: Literal["calibration_fit", "threshold_fit"] = "calibration_fit",
    temporal_test_rows: Sequence[EarlyWarningScoreRow] = (),
    unseen_instrument_test_rows: Sequence[EarlyWarningScoreRow] = (),
) -> QTEarlyAlertFamilySelection:
    """Select canonical-vs-union policy on the declared fit partition only.

    The default calibration_fit preserves the legacy protocol. The three-way
    temperature-calibration protocol passes fit_partition="threshold_fit".
    Validation/test scores and outcomes are used only for split checks and the
    exact one-shot validation-audit input fingerprint.
    """
    _validate_family_definition()
    for name, value in (
        ("partition_manifest_id", partition_manifest_id),
        ("scan_ledger_manifest_id", scan_ledger_manifest_id),
        ("calibration_attestation_id", calibration_attestation_id),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty caller-attestation identifier.")
    fit_rows, fit_duplicates = _normalise_partition_rows(
        calibration_fit_rows, fit_partition, allow_empty=False
    )
    audit_rows, audit_duplicates = _normalise_partition_rows(
        validation_audit_rows, "validation_audit", allow_empty=False
    )
    test_rows, _ = _normalise_partition_rows(
        temporal_test_rows, "temporal_test", allow_empty=True
    )
    unseen_rows, _ = _normalise_partition_rows(
        unseen_instrument_test_rows, "unseen_instrument_test", allow_empty=True
    )
    partitions = (fit_rows, audit_rows, test_rows, unseen_rows)
    _validate_manifest_rows(partitions, partition_manifest_id, calibration_attestation_id)
    fit_days = _validate_days(complete_calibration_days, "complete_calibration_days")
    audit_days = _validate_days(complete_validation_days, "complete_validation_days")
    test_days = _validate_days(complete_temporal_test_days, "complete_temporal_test_days")
    unseen_days = _validate_days(
        complete_unseen_instrument_test_days, "complete_unseen_instrument_test_days"
    )
    _validate_partition_dates(partitions, (fit_days, audit_days, test_days, unseen_days))
    thresholds = _validate_thresholds(candidate_thresholds)
    excluded = _cross_partition_episode_ids(
        fit_rows, audit_rows, (*test_rows, *unseen_rows)
    )
    filtered_fit = tuple(row for row in fit_rows if row.q_episode_id not in excluded)
    canonical_metrics = tuple(
        _family_metric_for_threshold(
            filtered_fit, threshold, "canonical", fit_days,
        )
        for threshold in thresholds
    )
    union_metrics = tuple(
        _family_metric_for_threshold(
            filtered_fit, threshold, "union", fit_days,
        )
        for threshold in thresholds
    )
    canonical_selection = _select_mode("canonical", canonical_metrics)
    union_selection = _select_mode("union", union_metrics)
    selected_mode, selected_threshold, status = _policy_mode_winner(
        canonical_selection, union_selection
    )
    return QTEarlyAlertFamilySelection(
        policy_id=QT_ALERT_FAMILY_POLICY_ID,
        policy_version=QT_ALERT_FAMILY_POLICY_VERSION,
        status=status,
        selected_mode=selected_mode,
        selected_threshold=selected_threshold,
        canonical_cell=CANONICAL_CELL,
        enabled_cells=DEFAULT_ENABLED_CELLS,
        cell_priority=DEFAULT_CELL_PRIORITY,
        canonical_selection=canonical_selection,
        union_selection=union_selection,
        partition_manifest_id=partition_manifest_id,
        scan_ledger_manifest_id=scan_ledger_manifest_id,
        calibration_attestation_id=calibration_attestation_id,
        complete_calibration_days=fit_days,
        complete_validation_days=audit_days,
        complete_temporal_test_days=test_days,
        complete_unseen_instrument_test_days=unseen_days,
        validation_row_keys=frozenset(
            (row.horizon, row.tau_id, row.row_id) for row in audit_rows
        ),
        validation_rows_fingerprint=_rows_fingerprint(audit_rows),
        excluded_cross_partition_q_episode_ids=excluded,
        duplicate_calibration_row_count=fit_duplicates,
        duplicate_validation_row_count=audit_duplicates,
        fit_partition=fit_partition,
    )


def audit_q_t_alert_family_policy(
    selection: QTEarlyAlertFamilySelection,
    validation_audit_rows: Sequence[EarlyWarningScoreRow],
    complete_validation_days: Sequence[date],
    *,
    partition_manifest_id: str,
    scan_ledger_manifest_id: str,
    calibration_attestation_id: str,
) -> QTEarlyAlertFamilyAudit:
    """Apply the selected family policy once to validation_audit; never retune."""
    if not isinstance(selection, QTEarlyAlertFamilySelection):
        raise ValueError("A frozen Q_t family selection is required.")
    for name, value, expected in (
        ("partition_manifest_id", partition_manifest_id, selection.partition_manifest_id),
        ("scan_ledger_manifest_id", scan_ledger_manifest_id, selection.scan_ledger_manifest_id),
        (
            "calibration_attestation_id",
            calibration_attestation_id,
            selection.calibration_attestation_id,
        ),
    ):
        if not isinstance(value, str) or value != expected:
            raise ValueError(f"{name} differs from the frozen selection manifest.")
    if (
        selection.status != "SELECTED"
        or selection.selected_mode is None
        or selection.selected_threshold is None
    ):
        raise ValueError("Only a SELECTED calibration-fit policy can be audited.")
    if (
        selection.policy_id != QT_ALERT_FAMILY_POLICY_ID
        or selection.policy_version != QT_ALERT_FAMILY_POLICY_VERSION
    ):
        raise ValueError("Unsupported Q_t family policy version.")
    rows, duplicates = _normalise_partition_rows(
        validation_audit_rows, "validation_audit", allow_empty=False
    )
    keys = frozenset((row.horizon, row.tau_id, row.row_id) for row in rows)
    if keys != selection.validation_row_keys:
        raise ValueError("Validation-audit row identities changed after policy selection.")
    if _rows_fingerprint(rows) != selection.validation_rows_fingerprint:
        raise ValueError("Validation-audit rows changed after policy selection.")
    if any(row.partition_manifest_id != selection.partition_manifest_id for row in rows):
        raise ValueError("Validation rows no longer match the frozen partition manifest.")
    if any(row.calibration_attestation_id != selection.calibration_attestation_id for row in rows):
        raise ValueError("Validation rows no longer match the frozen calibration attestation.")
    days = _validate_days(complete_validation_days, "complete_validation_days")
    if days != selection.complete_validation_days:
        raise ValueError("Validation complete-day manifest changed after policy selection.")
    if duplicates != selection.duplicate_validation_row_count:
        raise ValueError("Validation duplicate-row count changed after policy selection.")
    excluded_validation_ids = frozenset(
        row.q_episode_id
        for row in rows
        if row.q_episode_id in selection.excluded_cross_partition_q_episode_ids
    )
    eligible_rows = tuple(
        row for row in rows
        if row.q_episode_id not in selection.excluded_cross_partition_q_episode_ids
    )
    metrics = _family_metric_for_threshold(
        eligible_rows, selection.selected_threshold, selection.selected_mode, days,
    )
    episodes, _cell_maps = _eligible_family_episodes(
        eligible_rows, selection.selected_threshold, selection.selected_mode, days
    )
    return QTEarlyAlertFamilyAudit(
        policy_id=selection.policy_id,
        mode=selection.selected_mode,
        threshold=selection.selected_threshold,
        metrics=metrics,
        episodes=episodes,
        duplicate_validation_row_count=duplicates,
        excluded_validation_q_episode_ids=excluded_validation_ids,
    )
