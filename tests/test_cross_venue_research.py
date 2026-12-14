"""Tests for research-only cross-venue early-surge ablation."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from crypto_trader.ai_prediction_decision import PredictionFeatures, PredictionHorizon
from crypto_trader.asset_identity import (
    AssetIdentityRegistry,
    AssetInstrumentAlias,
    CanonicalAsset,
)
from crypto_trader.cross_venue_features import CrossVenueFeatureConfig
from crypto_trader.cross_venue_history import VenueHistorySlice
from crypto_trader.cross_venue_research import CrossVenueEarlySurgeAblation
from crypto_trader.foundation import DomainValidationError, Instrument, TradeDirection
from crypto_trader.learning_application import (
    LabelledTrainingExample,
    OutcomeLabel,
    WalkForwardSplit,
)
from crypto_trader.market_intelligence import Candle, TrendRegime, VolatilityRegime

_HORIZON = PredictionHorizon("30m", timedelta(minutes=30))


def ts(value: str) -> datetime:
    return datetime.fromisoformat(value).replace(tzinfo=UTC)


def make_instrument(exchange: str, symbol: str, base: str) -> Instrument:
    return Instrument(
        exchange_id=exchange,
        symbol=symbol,
        base_asset=base,
        quote_asset="USDT",
        product_type="spot",
        supports_long=True,
        supports_short=False,
    )


def make_example(index: int) -> LabelledTrainingExample:
    instrument = make_instrument("binance", "BTC/USDT", "BTC")
    as_of = ts("2026-01-01T01:40:00") + timedelta(minutes=5 * index)
    features = PredictionFeatures(
        instrument=instrument,
        timeframe="5m",
        as_of=as_of,
        latest_close=Decimal("100"),
        return_1=Decimal("0.001"),
        return_3=Decimal("0.002"),
        sma_5=Decimal("99"),
        sma_20=Decimal("98"),
        rsi_14=Decimal("55"),
        atr_14=Decimal("1"),
        realised_volatility_20=Decimal("0.01"),
        volume_ratio_20=Decimal("1.1"),
        spread_percent=None,
        order_book_imbalance=None,
        trend_regime=TrendRegime.UNKNOWN,
        volatility_regime=VolatilityRegime.UNKNOWN,
        trend_strength=None,
        context_confidence=Decimal("0.5"),
        data_quality_score=Decimal("1"),
    )
    outcome = OutcomeLabel(
        instrument=instrument,
        timeframe="5m",
        horizon=_HORIZON,
        feature_as_of=as_of,
        outcome_end_time=as_of + _HORIZON.duration,
        entry_price=Decimal("100"),
        exit_price=Decimal("101"),
        realised_return=Decimal("0.01"),
        maximum_favourable_return=Decimal("0.02"),
        maximum_adverse_return=Decimal("-0.01"),
        direction=TradeDirection.LONG,
        is_surge=index % 2 == 0,
    )
    return LabelledTrainingExample(features=features, outcome=outcome)


def make_split() -> WalkForwardSplit:
    examples = tuple(make_example(index) for index in range(3))
    return WalkForwardSplit(
        training=(examples[0],),
        validation=(examples[1],),
        test=(examples[2],),
        purged_training_count=0,
        purged_validation_count=0,
        validation_start=examples[1].features.as_of,
        test_start=examples[2].features.as_of,
    )


def make_registry_and_history() -> tuple[AssetIdentityRegistry, VenueHistorySlice]:
    primary = make_instrument("binance", "BTC/USDT", "BTC")
    source = make_instrument("bybit", "BTCUSDT", "BTC")
    verified = ts("2025-01-01T00:00:00")
    asset = CanonicalAsset(
        asset_id="asset:bitcoin",
        display_name="Bitcoin",
        identity_reference="native:bitcoin",
        identity_method="native_asset",
        verified_at=verified,
        evidence_url="https://example.org/bitcoin",
    )
    primary_alias = AssetInstrumentAlias(
        canonical_asset_id=asset.asset_id,
        instrument=primary,
        valid_from=verified,
        valid_until=None,
        evidence_url="https://example.org/binance/spot",
        identity_method="official_listing",
        verified_at=verified,
    )
    source_alias = AssetInstrumentAlias(
        canonical_asset_id=asset.asset_id,
        instrument=source,
        valid_from=verified,
        valid_until=None,
        evidence_url="https://example.org/bybit/spot",
        identity_method="official_listing",
        verified_at=verified,
    )
    registry = AssetIdentityRegistry(
        assets=(asset,),
        aliases=(primary_alias, source_alias),
    )

    candles: list[Candle] = []
    start = ts("2026-01-01T00:00:00")
    for index in range(24):
        opened = start + timedelta(minutes=5 * index)
        close = Decimal("100") + Decimal(index) / Decimal("10")
        candles.append(
            Candle(
                instrument=source,
                timeframe="5m",
                open_time=opened,
                close_time=opened + timedelta(minutes=5) - timedelta(milliseconds=1),
                open=close,
                high=close + Decimal("1"),
                low=close - Decimal("1"),
                close=close,
                base_volume=Decimal("10"),
                quote_volume=Decimal("1000") + Decimal(index * 10),
            )
        )
    history = VenueHistorySlice(
        canonical_asset_id=asset.asset_id,
        alias=source_alias,
        requested_start=candles[0].open_time,
        requested_end=candles[-1].close_time + timedelta(milliseconds=1),
        retrieved_at=ts("2026-01-01T03:00:00"),
        candles=tuple(candles),
    )
    return registry, history


class RecordingTrainer:
    def __init__(self) -> None:
        self.calls: list[tuple[WalkForwardSplit, tuple[str, ...]]] = []

    def train_early_surge_research(
        self,
        split: WalkForwardSplit,
        *,
        included_feature_families: Sequence[str] | None = (),
        probability_threshold: Decimal = Decimal("0.70"),
    ) -> dict[str, object]:
        families = tuple(included_feature_families or ())
        self.calls.append((split, families))
        return {
            "experiment": "early_surge_research_head",
            "status": "completed",
            "probability_threshold": str(probability_threshold),
            "training_sample_count": len(split.training),
            "validation_sample_count": len(split.validation),
            "test_sample_count": len(split.test),
            "included_feature_families": list(families),
        }


def test_ablation_uses_identical_partitions_and_cross_venue_only_features() -> None:
    split = make_split()
    registry, history = make_registry_and_history()
    trainer = RecordingTrainer()
    ablation = CrossVenueEarlySurgeAblation(
        registry,
        trainer=trainer,
        feature_config=CrossVenueFeatureConfig(
            maximum_source_age=timedelta(minutes=15),
        ),
    )

    result = ablation.run(split, lambda instrument, as_of: (history,))

    assert result["status"] == "completed"
    assert result["same_partitions"] is True
    assert result["production_integration"] is False
    assert result["model_registration"] is False
    assert result["trading_effect"] is False
    assert [call[1] for call in trainer.calls] == [(), ("cross_venue",)]
    baseline_split = trainer.calls[0][0]
    augmented_split = trainer.calls[1][0]
    assert baseline_split is split
    assert len(augmented_split.training) == len(split.training)
    assert len(augmented_split.validation) == len(split.validation)
    assert len(augmented_split.test) == len(split.test)
    original = split.training[0]
    augmented = augmented_split.training[0]
    assert augmented.outcome is original.outcome
    assert augmented.features.as_of == original.features.as_of
    assert "cross_venue.fresh_venue_count" not in original.features.additional_features
    assert augmented.features.additional_features["cross_venue.fresh_venue_count"] == Decimal("1")
    assert set(result["feature_names"]) == set(augmented.features.additional_features)
    coverage = result["coverage"]
    assert isinstance(coverage, dict)
    training_coverage = coverage["training"]
    assert isinstance(training_coverage, dict)
    assert training_coverage["samples_with_fresh_external_venue"] == 1


def test_held_out_only_coverage_does_not_train_cross_venue_head() -> None:
    split = make_split()
    registry, history = make_registry_and_history()
    trainer = RecordingTrainer()
    ablation = CrossVenueEarlySurgeAblation(registry, trainer=trainer)
    validation_start = split.validation_start

    def resolver(instrument: Instrument, as_of: datetime) -> tuple[VenueHistorySlice, ...]:
        del instrument
        return (history,) if as_of >= validation_start else ()

    result = ablation.run(split, resolver)

    assert result["status"] == "skipped_no_training_coverage"
    assert [call[1] for call in trainer.calls] == [()]
    cross_result = result["cross_venue"]
    assert isinstance(cross_result, dict)
    assert cross_result["status"] == "skipped_no_training_coverage"
    coverage = result["coverage"]
    assert isinstance(coverage, dict)
    training_coverage = coverage["training"]
    validation_coverage = coverage["validation"]
    assert isinstance(training_coverage, dict)
    assert isinstance(validation_coverage, dict)
    assert training_coverage["samples_with_fresh_external_venue"] == 0
    assert validation_coverage["samples_with_fresh_external_venue"] == 1


def test_ablation_refuses_to_overwrite_existing_cross_venue_features() -> None:
    split = make_split()
    registry, history = make_registry_and_history()
    first = split.training[0]
    features = replace(
        first.features,
        additional_features={"cross_venue.manual": Decimal("1")},
    )
    conflicting = replace(first, features=features)
    invalid_split = replace(split, training=(conflicting,))
    trainer = RecordingTrainer()
    ablation = CrossVenueEarlySurgeAblation(registry, trainer=trainer)

    with pytest.raises(DomainValidationError, match="cannot overwrite"):
        ablation.run(invalid_split, lambda instrument, as_of: (history,))

    assert trainer.calls == []
