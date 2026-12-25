from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import NoReturn

import importlib.util
import sys

import pytest

from crypto_trader.ai_prediction_decision import (
from crypto_trader.ai_prediction_decision import (
    ModelForecast,
    PredictionFeatures,
    PredictionHorizon,
)

def _load_evidence_run_module():
    module_path = Path(__file__).resolve().parents[1] / "scripts" / "evidence_run.py"
    spec = importlib.util.spec_from_file_location("_repo_evidence_run", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load evidence runner module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


evidence_run = _load_evidence_run_module()
from crypto_trader.foundation import Instrument
from crypto_trader.market_intelligence import Candle, TrendRegime, VolatilityRegime
from crypto_trader.surge_evaluation import (
    SurgeForecastObservation,
    SurgeSymbolSeries,
    evaluate_surge_universe,
)


def _unexpected_path_access(
    path: Path, *_args: object, **_kwargs: object
) -> NoReturn:
    pytest.fail(f"authorization guard accessed {path!s} before rejecting the run")


def _block_path_side_effects(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("resolve", "read_bytes", "mkdir", "write_text", "open"):
        monkeypatch.setattr(Path, name, _unexpected_path_access)


@pytest.mark.parametrize(
    "claims",
    [
        {"EVIDENCE": "ON", "ISSUE_94_ACCEPTED": "ON"},
        {
            "EVIDENCE": "ON",
            "ISSUE_94_ACCEPTED": "ON",
            "issue_94_status": "ACCEPTED",
            "approval_status": "APPROVED",
            "approved_by": "claimed-reviewer",
            "approval_reference": "claimed-reference",
        },
    ],
)
def test_authorization_is_hard_locked_despite_legacy_flags_and_manifest_claims(
    claims: dict[str, str],
) -> None:
    with pytest.raises(evidence_run.EvidenceRunError, match="hard-locked"):
        evidence_run.require_evidence_authorization(claims)


def test_main_blocks_before_argument_parsing_or_path_side_effects(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    parsed: list[object] = []
    monkeypatch.setattr(
        evidence_run,
        "parse_arguments",
        lambda argv: parsed.append(argv),
    )
    _block_path_side_effects(monkeypatch)

    result = evidence_run.main(
        [
            "towns-case",
            "--start-utc",
            "2026-01-01T00:04:59.999Z",
            "--end-utc",
            "2026-01-01T01:04:59.999Z",
            "--cohort-manifest",
            str(tmp_path / "accepted-cohort.json"),
            "--forecast-manifest",
            str(tmp_path / "approved-forecasts.json"),
        ]
    )

    captured = capsys.readouterr()
    assert result == 2
    assert "hard-locked" in captured.err
    assert parsed == []


@pytest.mark.asyncio
async def test_run_towns_case_blocks_before_path_access_adapter_or_public_fetch(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    adapter_calls: list[str] = []
    monkeypatch.setattr(
        evidence_run,
        "BinanceSpotAdapter",
        lambda *_args, **_kwargs: adapter_calls.append("constructed"),
    )
    monkeypatch.setattr(
        evidence_run,
        "MarketIntelligenceConfig",
        lambda *_args, **_kwargs: adapter_calls.append("configured"),
    )
    _block_path_side_effects(monkeypatch)

    with pytest.raises(evidence_run.EvidenceRunError, match="hard-locked"):
        await evidence_run.run_towns_case(
            start_utc=datetime(2026, 1, 1, 0, 4, 59, 999000, tzinfo=UTC),
            end_utc=datetime(2026, 1, 1, 1, 4, 59, 999000, tzinfo=UTC),
            cohort_manifest_path=tmp_path / "forged-accepted-cohort.json",
            forecast_manifest_path=tmp_path / "forged-approved-forecasts.json",
            repo_root=tmp_path / "repo",
            environ={"EVIDENCE": "ON", "ISSUE_94_ACCEPTED": "ON"},
        )

    assert adapter_calls == []


def test_load_json_blocks_before_reading_the_supplied_path(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _block_path_side_effects(monkeypatch)
    path = tmp_path / "claimed-approved-manifest.json"

    with pytest.raises(evidence_run.EvidenceRunError, match="hard-locked"):
        evidence_run.load_json(path, "cohort_manifest")


@pytest.mark.asyncio
async def test_fetch_public_candles_blocks_before_adapter_construction_or_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter_calls: list[str] = []
    monkeypatch.setattr(
        evidence_run,
        "BinanceSpotAdapter",
        lambda *_args, **_kwargs: adapter_calls.append("constructed"),
    )
    monkeypatch.setattr(
        evidence_run,
        "MarketIntelligenceConfig",
        lambda *_args, **_kwargs: adapter_calls.append("configured"),
    )

    with pytest.raises(evidence_run.EvidenceRunError, match="hard-locked"):
        await evidence_run.fetch_public_candles(
            (),
            fetch_start=datetime(2026, 1, 1, tzinfo=UTC),
            fetch_end=datetime(2026, 1, 2, tzinfo=UTC),
        )

    assert adapter_calls == []


def test_create_output_directory_blocks_before_any_directory_operation(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _block_path_side_effects(monkeypatch)
    repo_root = tmp_path / "not-created"

    with pytest.raises(evidence_run.EvidenceRunError, match="hard-locked"):
        evidence_run.create_output_directory(
            repo_root,
            start_utc=datetime(2026, 1, 1, tzinfo=UTC),
            end_utc=datetime(2026, 1, 1, 1, tzinfo=UTC),
            digest="a" * 64,
        )


def _evaluation_series(
    symbol: str,
    *,
    spread: Decimal | None,
    increments_available: bool,
) -> SurgeSymbolSeries:
    instrument = Instrument(
        exchange_id="binance",
        symbol=symbol,
        base_asset=symbol.split("/", maxsplit=1)[0],
        quote_asset="USDT",
        product_type="spot",
        supports_long=True,
        supports_short=False,
        min_notional=Decimal("1"),
        price_increment=Decimal("0.1") if increments_available else None,
        quantity_increment=Decimal("0.01") if increments_available else None,
    )
    base = datetime(2026, 1, 1, tzinfo=UTC)
    candle_values = [
        ("100", "100.4", "99.6", "100.2")
        for _ in range(12)
    ]
    candle_values.extend(
        [
            ("100.2", "100.7", "100.0", "100.5"),
            ("100.5", "106", "100", "104"),
            ("104", "110", "103.9", "109"),
            ("109", "112", "108", "111"),
        ]
    )
    candles = tuple(
        Candle(
            instrument=instrument,
            timeframe="5m",
            open_time=base + timedelta(minutes=5 * index),
            close_time=base
            + timedelta(minutes=5 * (index + 1))
            - timedelta(milliseconds=1),
            open=Decimal(values[0]),
            high=Decimal(values[1]),
            low=Decimal(values[2]),
            close=Decimal(values[3]),
            base_volume=Decimal("100"),
        )
        for index, values in enumerate(candle_values)
    )
    feature_candle = candles[12]
    features = PredictionFeatures(
        instrument=instrument,
        timeframe="5m",
        as_of=feature_candle.close_time,
        latest_close=feature_candle.close,
        return_1=None,
        return_3=None,
        sma_5=None,
        sma_20=None,
        rsi_14=None,
        atr_14=None,
        realised_volatility_20=None,
        volume_ratio_20=None,
        spread_percent=spread,
        order_book_imbalance=None,
        trend_regime=TrendRegime.SIDEWAYS,
        volatility_regime=VolatilityRegime.NORMAL,
        trend_strength=None,
        context_confidence=Decimal("1"),
        data_quality_score=Decimal("1"),
        additional_features={},
    )
    forecast = ModelForecast(
        horizon=PredictionHorizon("15m", timedelta(minutes=15)),
        generated_at=feature_candle.close_time,
        training_data_cutoff=feature_candle.close_time - timedelta(days=1),
        surge_probability=Decimal("0.90"),
        expected_return=Decimal("0.05"),
        lower_return_bound=Decimal("-0.02"),
        upper_return_bound=Decimal("0.10"),
        model_id="offline-test",
        model_version="1",
        calibrated=True,
    )
    return SurgeSymbolSeries(
        instrument=instrument,
        timeframe="5m",
        candles=candles,
        forecasts=(SurgeForecastObservation(features=features, forecast=forecast),),
        unseen_instrument=True,
    )


@pytest.mark.parametrize(
    ("spread", "increments_available", "expected_reason"),
    [
        (None, True, "positive_feature_time_spread_unavailable"),
        (Decimal("0.20"), False, "price_or_quantity_increment_unavailable"),
    ],
)
def test_selected_signal_with_incomplete_execution_evidence_stays_unpriced(
    spread: Decimal | None,
    increments_available: bool,
    expected_reason: str,
) -> None:
    report = evaluate_surge_universe(
        (
            _evaluation_series(
                "TOWNS/USDT",
                spread=spread,
                increments_available=increments_available,
            ),
        )
    )

    assert len(report.observations) == 1
    selected = report.observations[0]
    assert selected.model_signal is True
    assert selected.net_return is None
    assert selected.execution_unavailable_reason == expected_reason
    assert report.overall.after_cost_expectancy_per_signal is None
