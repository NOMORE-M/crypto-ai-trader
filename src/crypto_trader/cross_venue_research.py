"""Research-only early-surge ablation for point-in-time cross-venue features.

This module enriches an already-purged split with externally supplied,
provenance-tagged venue histories and compares baseline and cross-venue-only
early-surge research heads on the exact same rows. It performs no network I/O,
persistence, model registration, production feature registration or trading.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from .asset_identity import AssetIdentityRegistry
from .cross_venue_features import (
    CrossVenueFeatureConfig,
    CrossVenuePointInTimeFeatureCalculator,
)
from .cross_venue_history import VenueHistorySlice
from .foundation import DomainValidationError, Instrument
from .learning_application import (
    LabelledTrainingExample,
    LinearModelTrainer,
    WalkForwardSplit,
)

_ZERO = Decimal("0")
_DEFAULT_PROBABILITY_THRESHOLD = Decimal("0.70")
_CROSS_VENUE_FEATURE_NAMES: tuple[str, ...] = (
    "cross_venue.configured_venue_count",
    "cross_venue.fresh_venue_count",
    "cross_venue.synchronous_venue_count",
    "cross_venue.coverage_ratio",
    "cross_venue.median_price_return_short",
    "cross_venue.median_price_return_long",
    "cross_venue.price_return_short_range",
    "cross_venue.price_return_long_range",
    "cross_venue.median_quote_volume_ratio",
    "cross_venue.price_dispersion_bps",
    "cross_venue.mean_source_age_seconds",
)


class CrossVenueHistoryResolver(Protocol):
    """Supply preloaded history slices for one primary sample timestamp."""

    def __call__(
        self,
        instrument: Instrument,
        as_of: datetime,
    ) -> Sequence[VenueHistorySlice]:
        """Return only verified, provenance-tagged history slices."""


class EarlySurgeResearchTrainer(Protocol):
    """Metrics-only early-surge trainer interface used by this ablation."""

    def train_early_surge_research(
        self,
        split: WalkForwardSplit,
        *,
        included_feature_families: Sequence[str] | None = (),
        probability_threshold: Decimal = _DEFAULT_PROBABILITY_THRESHOLD,
    ) -> dict[str, object]:
        """Fit and evaluate a non-deployable research classifier."""


class CrossVenueEarlySurgeAblation:
    """Compare baseline and cross-venue early-surge heads on one fixed split.

    The caller owns history acquisition and must provide slices that were
    obtained separately from the primary exchange data. For every feature row,
    the point-in-time calculator applies alias validity, candle publication lag,
    freshness and cross-venue synchrony checks at that row's own as_of time.

    The training, validation and test row identities and outcomes are preserved.
    Only PredictionFeatures.additional_features is enriched. The baseline
    trainer receives the untouched input split; the augmented trainer receives
    the same partitions with only cross_venue.* features added.
    """

    def __init__(
        self,
        registry: AssetIdentityRegistry,
        *,
        trainer: EarlySurgeResearchTrainer | None = None,
        feature_config: CrossVenueFeatureConfig | None = None,
    ) -> None:
        self._calculator = CrossVenuePointInTimeFeatureCalculator(
            registry,
            feature_config,
        )
        self._trainer = trainer if trainer is not None else LinearModelTrainer()

    def run(
        self,
        split: WalkForwardSplit,
        history_resolver: CrossVenueHistoryResolver,
        *,
        probability_threshold: Decimal = _DEFAULT_PROBABILITY_THRESHOLD,
    ) -> dict[str, object]:
        """Run baseline and cross-venue-only experiments on identical partitions.

        The augmented experiment is skipped when no training row has at least
        one fresh external Spot venue. Held-out-only availability is never
        treated as training coverage.
        """
        augmented_split, coverage, training_fresh_samples = self._augment_split(
            split,
            history_resolver,
        )
        baseline_result = self._trainer.train_early_surge_research(
            split,
            included_feature_families=(),
            probability_threshold=probability_threshold,
        )
        if training_fresh_samples == 0:
            cross_venue_result: dict[str, object] = {
                "experiment": "cross_venue_early_surge",
                "status": "skipped_no_training_coverage",
                "reason": (
                    "No training sample has a fresh, verified external Spot venue; "
                    "held-out coverage alone is insufficient."
                ),
            }
            status = "skipped_no_training_coverage"
        else:
            cross_venue_result = self._trainer.train_early_surge_research(
                augmented_split,
                included_feature_families=("cross_venue",),
                probability_threshold=probability_threshold,
            )
            raw_status = cross_venue_result.get("status")
            status = raw_status if isinstance(raw_status, str) else "completed"

        return {
            "experiment": "cross_venue_early_surge_ablation",
            "status": status,
            "research_only": True,
            "same_partitions": True,
            "feature_family": "cross_venue",
            "feature_names": list(_CROSS_VENUE_FEATURE_NAMES),
            "partition_sample_counts": {
                "training": len(split.training),
                "validation": len(split.validation),
                "test": len(split.test),
            },
            "coverage": coverage,
            "baseline": baseline_result,
            "cross_venue": cross_venue_result,
            "production_integration": False,
            "model_registration": False,
            "trading_effect": False,
        }

    def _augment_split(
        self,
        split: WalkForwardSplit,
        history_resolver: CrossVenueHistoryResolver,
    ) -> tuple[WalkForwardSplit, dict[str, dict[str, object]], int]:
        coverage: dict[str, dict[str, object]] = {}
        enriched_partitions: dict[str, tuple[LabelledTrainingExample, ...]] = {}
        training_fresh_samples = 0
        partitions = (
            ("training", split.training),
            ("validation", split.validation),
            ("test", split.test),
        )
        for partition_name, examples in partitions:
            enriched, feature_rows = self._augment_examples(
                examples,
                history_resolver,
            )
            enriched_partitions[partition_name] = enriched
            summary, fresh_samples = self._summarise_partition(feature_rows)
            coverage[partition_name] = summary
            if partition_name == "training":
                training_fresh_samples = fresh_samples

        augmented = replace(
            split,
            training=enriched_partitions["training"],
            validation=enriched_partitions["validation"],
            test=enriched_partitions["test"],
        )
        return augmented, coverage, training_fresh_samples

    def _augment_examples(
        self,
        examples: Sequence[LabelledTrainingExample],
        history_resolver: CrossVenueHistoryResolver,
    ) -> tuple[
        tuple[LabelledTrainingExample, ...],
        tuple[Mapping[str, Decimal | None], ...],
    ]:
        enriched_examples: list[LabelledTrainingExample] = []
        feature_rows: list[Mapping[str, Decimal | None]] = []
        for example in examples:
            existing = example.features.additional_features
            derived = self._calculator.calculate(
                example.features.instrument,
                example.features.as_of,
                tuple(history_resolver(
                    example.features.instrument,
                    example.features.as_of,
                )),
            )
            collisions = sorted(
                name for name in existing
                if name.partition(".")[0] == "cross_venue"
            )
            if collisions:
                raise DomainValidationError(
                    "Cross-venue ablation cannot overwrite existing feature values: "
                    + ", ".join(collisions[:8])
                )
            combined: dict[str, Decimal | None] = dict(existing)
            combined.update(derived)
            enriched_features = replace(
                example.features,
                additional_features=combined,
            )
            enriched_examples.append(
                replace(example, features=enriched_features)
            )
            feature_rows.append(derived)
        return tuple(enriched_examples), tuple(feature_rows)

    @staticmethod
    def _summarise_partition(
        feature_rows: Sequence[Mapping[str, Decimal | None]],
    ) -> tuple[dict[str, object], int]:
        def value(
            row: Mapping[str, Decimal | None],
            name: str,
        ) -> Decimal:
            selected = row.get(name)
            return selected if selected is not None else _ZERO

        configured_counts = tuple(
            value(row, "cross_venue.configured_venue_count")
            for row in feature_rows
        )
        fresh_counts = tuple(
            value(row, "cross_venue.fresh_venue_count")
            for row in feature_rows
        )
        coverage_values = tuple(
            selected
            for selected in (
                row.get("cross_venue.coverage_ratio")
                for row in feature_rows
            )
            if selected is not None
        )
        configured_samples = sum(count > _ZERO for count in configured_counts)
        fresh_samples = sum(count > _ZERO for count in fresh_counts)
        fresh_observations = sum(fresh_counts, start=_ZERO)
        feature_availability = {
            name: sum(row.get(name) is not None for row in feature_rows)
            for name in _CROSS_VENUE_FEATURE_NAMES
        }
        sample_count = len(feature_rows)
        summary: dict[str, object] = {
            "sample_count": sample_count,
            "samples_with_configured_external_venue": configured_samples,
            "samples_with_fresh_external_venue": fresh_samples,
            "fresh_external_venue_observations": int(fresh_observations),
            "mean_configured_venue_count": (
                str(sum(configured_counts, start=_ZERO) / Decimal(sample_count))
                if sample_count else None
            ),
            "mean_fresh_venue_count": (
                str(fresh_observations / Decimal(sample_count))
                if sample_count else None
            ),
            "mean_coverage_ratio": (
                str(sum(coverage_values, start=_ZERO) / Decimal(len(coverage_values)))
                if coverage_values else None
            ),
            "feature_available_sample_counts": feature_availability,
        }
        return summary, fresh_samples
