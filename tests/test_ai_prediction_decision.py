from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from crypto_trader.ai_prediction_decision import (
    AIPredictionDecisionModule,
    IndependentRiskManager,
    ModelForecast,
    ModelForecastError,
    PortfolioRiskSnapshot,
    PredictionConfig,
    PredictionFeatures,
    PredictionHorizon,
    PredictionInputError,
    RiskLimits,
    TradeDecision,
)
from crypto_trader.exchanges.base import HARD_MAXIMUM_ORDER_QUANTITY
from crypto_trader.foundation import (
    Instrument,
    MarketTicker,
    OrderRequest,
    OrderSide,
    OrderType,
    RiskDecisionStatus,
    TradeDirection,
)
from crypto_trader.market_intelligence import (
    DataQualityReport,
    MarketAnalysis,
    MarketContext,
    MarketFeatureSet,
    TrendRegime,
    VolatilityRegime,
)

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
HORIZON = PredictionHorizon("1h", timedelta(hours=1))


class FixedClock:
    def __init__(self, now: datetime = NOW) -> None:
        self.now = now

    def now_utc(self) -> datetime:
        return self.now


def make_instrument(
    *,
    product_type: str = "spot",
    supports_short: bool = False,
    quote_asset: str = "USDT",
) -> Instrument:
    return Instrument(
        exchange_id="binance",
        symbol=f"BTC/{quote_asset}",
        base_asset="BTC",
        quote_asset=quote_asset,
        product_type=product_type,
        supports_long=True,
        supports_short=supports_short,
    )


def make_analysis(
    *,
    instrument: Instrument | None = None,
    as_of: datetime = NOW,
    quality_score: Decimal = Decimal("100"),
    is_valid: bool = True,
    timeframe: str = "1m",
    latest_close: Decimal = Decimal("100"),
    quiet_base_low_12_bars: Decimal | None = None,
) -> MarketAnalysis:
    selected = instrument or make_instrument()
    additional_features: dict[str, Decimal | None] = {}
    if quiet_base_low_12_bars is not None:
        additional_features["surge.quiet_base_low_12_bars"] = quiet_base_low_12_bars
    features = MarketFeatureSet(
        instrument=selected,
        timeframe=timeframe,
        as_of=as_of,
        latest_close=latest_close,
        return_1=Decimal("0.002"),
        return_3=Decimal("0.004"),
        sma_5=Decimal("99.8"),
        sma_20=Decimal("99.2"),
        rsi_14=Decimal("58"),
        atr_14=Decimal("0.8"),
        realised_volatility_20=Decimal("0.01"),
        volume_ratio_20=Decimal("1.4"),
        latest_spread_percent=Decimal("0.001"),
        order_book_imbalance=Decimal("0.12"),
        additional_features=additional_features,
    )
    context = MarketContext(
        instrument=selected,
        timeframe=timeframe,
        as_of=as_of,
        trend_regime=TrendRegime.BULLISH,
        volatility_regime=VolatilityRegime.NORMAL,
        trend_strength=Decimal("0.006"),
        confidence=Decimal("0.9"),
    )
    quality = DataQualityReport(
        instrument=selected,
        timeframe=timeframe,
        record_count=100,
        missing_intervals=0,
        duplicate_timestamps=0,
        out_of_order_records=0,
        score=quality_score,
        is_valid=is_valid,
        issues=(),
    )
    return MarketAnalysis(
        instrument=selected,
        timeframe=timeframe,
        quality=quality,
        features=features,
        context=context,
    )


def make_forecast(
    *,
    horizon: PredictionHorizon = HORIZON,
    surge_probability: Decimal = Decimal("0.85"),
    expected_return: Decimal = Decimal("0.03"),
    calibrated: bool = True,
    training_cutoff: datetime = NOW - timedelta(days=1),
    generated_at: datetime = NOW,
    forecast_schema_version: int = 2,
) -> ModelForecast:
    return ModelForecast(
        horizon=horizon,
        generated_at=generated_at,
        training_data_cutoff=training_cutoff,
        surge_probability=surge_probability,
        expected_return=expected_return,
        lower_return_bound=expected_return - Decimal("0.02"),
        upper_return_bound=expected_return + Decimal("0.02"),
        model_id="test-model",
        model_version="1",
        calibrated=calibrated,
        forecast_schema_version=forecast_schema_version,
    )


class FixedModel:
    def __init__(self, forecast: ModelForecast) -> None:
        self.forecast = forecast

    def predict(self, features: PredictionFeatures, horizon: PredictionHorizon) -> ModelForecast:
        return self.forecast


class AdvancingClockModel:
    """Advance the injected wall clock while keeping generated_at on event time."""

    def __init__(self, clock: FixedClock, inference_duration: timedelta) -> None:
        self.clock = clock
        self.inference_duration = inference_duration

    def predict(self, features: PredictionFeatures, horizon: PredictionHorizon) -> ModelForecast:
        self.clock.now += self.inference_duration
        return make_forecast(horizon=horizon, generated_at=features.as_of)


def make_order(
    instrument: Instrument | None = None,
    *,
    side: OrderSide = OrderSide.BUY,
    quantity: Decimal = Decimal("1"),
    limit_price: Decimal | None = None,
    reduce_only: bool = False,
) -> OrderRequest:
    return OrderRequest(
        instrument=instrument or make_instrument(),
        side=side,
        order_type=OrderType.LIMIT if limit_price is not None else OrderType.MARKET,
        quantity=quantity,
        client_order_id="test-order-1",
        created_at=NOW,
        limit_price=limit_price,
        reduce_only=reduce_only,
    )


def make_limits(
    *,
    maximum_order_quantity: Decimal = HARD_MAXIMUM_ORDER_QUANTITY,
) -> RiskLimits:
    return RiskLimits(
        maximum_order_notional=Decimal("500"),
        maximum_instrument_exposure_fraction=Decimal("0.30"),
        maximum_portfolio_exposure_fraction=Decimal("0.80"),
        maximum_daily_loss_fraction=Decimal("0.05"),
        maximum_drawdown_fraction=Decimal("0.20"),
        maximum_open_positions=5,
        maximum_order_quantity=maximum_order_quantity,
        maximum_market_price_age_seconds=5,
    )


def make_snapshot(
    *,
    quote_asset: str = "USDT",
    equity: Decimal = Decimal("10000"),
    peak_equity: Decimal = Decimal("10500"),
    total_exposure: Decimal = Decimal("1000"),
    instrument_exposure: Decimal = Decimal("100"),
    daily_realised_pnl: Decimal = Decimal("-50"),
    daily_starting_equity: Decimal = Decimal("10000"),
    open_positions_count: int = 2,
    instrument_position_quantity: Decimal = Decimal("0"),
) -> PortfolioRiskSnapshot:
    return PortfolioRiskSnapshot(
        quote_asset=quote_asset,
        equity=equity,
        peak_equity=peak_equity,
        total_exposure=total_exposure,
        instrument_exposure=instrument_exposure,
        daily_realised_pnl=daily_realised_pnl,
        daily_starting_equity=daily_starting_equity,
        open_positions_count=open_positions_count,
        instrument_position_quantity=instrument_position_quantity,
    )


class FixedRiskProvider:
    def __init__(self, snapshot: PortfolioRiskSnapshot | None = None) -> None:
        self.snapshot = snapshot or make_snapshot()
        self.request_count = 0

    async def get_snapshot(self, instrument: Instrument) -> PortfolioRiskSnapshot:
        self.request_count += 1
        return self.snapshot


class FixedMarketDataSource:
    exchange_id = "binance"

    def __init__(
        self,
        ticker: MarketTicker | None = None,
        *,
        error: Exception | None = None,
    ) -> None:
        self.ticker = ticker
        self.error = error
        self.request_count = 0

    async def list_instruments(self, market_type: str | None = None) -> tuple[Instrument, ...]:
        return ()

    async def get_ticker(self, instrument: Instrument) -> MarketTicker:
        self.request_count += 1
        if self.error is not None:
            raise self.error
        if self.ticker is None:
            raise RuntimeError("No ticker configured.")
        return self.ticker


def make_ticker(
    instrument: Instrument | None = None,
    *,
    observed_at: datetime = NOW,
    last_price: Decimal = Decimal("100"),
    bid_price: Decimal | None = None,
    ask_price: Decimal | None = None,
) -> MarketTicker:
    selected = instrument or make_instrument()
    return MarketTicker(
        instrument=selected,
        observed_at=observed_at,
        last_price=last_price,
        bid_price=bid_price,
        ask_price=ask_price,
    )


def make_risk_manager(
    *,
    snapshot: PortfolioRiskSnapshot | None = None,
    ticker: MarketTicker | None = None,
    limits: RiskLimits | None = None,
    provider_error: Exception | None = None,
    market_error: Exception | None = None,
) -> IndependentRiskManager:
    class Provider(FixedRiskProvider):
        async def get_snapshot(self, instrument: Instrument) -> PortfolioRiskSnapshot:
            if provider_error is not None:
                raise provider_error
            return await super().get_snapshot(instrument)

    return IndependentRiskManager(
        limits=limits or make_limits(),
        portfolio_provider=Provider(snapshot),
        market_data_source=FixedMarketDataSource(ticker, error=market_error),
        clock=FixedClock(),
    )


def test_prediction_module_returns_long_when_calibrated_and_after_cost_edge_is_met() -> None:
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast()),
        clock=FixedClock(),
    )
    assessment = module.predict(
        make_analysis(
            timeframe="5m",
            quiet_base_low_12_bars=Decimal("99"),
        ),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.005"),
    )
    assert assessment.decision.direction is TradeDirection.LONG
    assert assessment.decision.is_surge is True
    assert assessment.decision.requires_risk_approval is True
    assert assessment.decision.confidence == Decimal("0.85")


def test_missing_cost_estimate_fails_closed_to_no_trade() -> None:
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast()),
        clock=FixedClock(),
    )
    result = module.predict(make_analysis(), HORIZON, estimated_round_trip_cost=None)
    assert result.decision.direction is TradeDirection.NO_TRADE
    assert "round_trip_cost_estimate_unavailable" in result.decision.reasons


def test_uncalibrated_model_cannot_produce_trade_decision() -> None:
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast(calibrated=False)),
        clock=FixedClock(),
    )
    result = module.predict(
        make_analysis(),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.001"),
    )
    assert result.decision.direction is TradeDirection.NO_TRADE
    assert "model_not_calibrated" in result.decision.reasons


def test_low_surge_probability_never_produces_short_on_short_capable_instrument() -> None:
    instrument = make_instrument(product_type="perpetual", supports_short=True)
    forecast = make_forecast(
        surge_probability=Decimal("0.10"),
        expected_return=Decimal("-0.03"),
    )
    module = AIPredictionDecisionModule(FixedModel(forecast), clock=FixedClock())
    result = module.predict(
        make_analysis(instrument=instrument),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.005"),
    )
    assert result.decision.direction is TradeDirection.NO_TRADE
    assert result.decision.confidence == Decimal("0.10")
    assert "upward_surge_probability_below_threshold" in result.decision.reasons


def test_surge_probability_does_not_force_a_trade() -> None:
    forecast = make_forecast(

        surge_probability=Decimal("0.95"),
        expected_return=Decimal("0.001"),
    )
    module = AIPredictionDecisionModule(FixedModel(forecast), clock=FixedClock())
    result = module.predict(
        make_analysis(),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.002"),
    )
    assert result.decision.is_surge is True
    assert result.decision.direction is TradeDirection.NO_TRADE


def test_calibrated_upward_surge_produces_long() -> None:
    forecast = make_forecast(

        surge_probability=Decimal("0.95"),
        expected_return=Decimal("0.03"),
    )
    module = AIPredictionDecisionModule(
        FixedModel(forecast),
        clock=FixedClock(),
    )
    result = module.predict(
        make_analysis(
            timeframe="5m",
            quiet_base_low_12_bars=Decimal("99"),
        ),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.005"),
    )
    assert result.decision.is_surge is True
    assert result.decision.direction is TradeDirection.LONG
    assert result.decision.confidence == Decimal("0.95")
    assert "calibrated_upward_surge_and_after_cost_edge_met" in result.decision.reasons


def test_surge_policy_fails_closed_without_a_quiet_base_low() -> None:
    module = AIPredictionDecisionModule(FixedModel(make_forecast()), clock=FixedClock())
    result = module.predict(
        make_analysis(timeframe="5m"),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.005"),
    )

    assert result.decision.direction is TradeDirection.NO_TRADE
    assert "quiet_base_low_12_bars_unavailable" in result.decision.reasons


def test_surge_policy_rejects_feature_close_beyond_frozen_lower_third_limit() -> None:
    module = AIPredictionDecisionModule(FixedModel(make_forecast()), clock=FixedClock())
    result = module.predict(
        make_analysis(
            timeframe="5m",
            latest_close=Decimal("102"),
            quiet_base_low_12_bars=Decimal("100"),
        ),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.005"),
    )

    assert result.decision.direction is TradeDirection.NO_TRADE
    assert "late_entry_guard_exceeded" in result.decision.reasons


def test_surge_policy_allows_exact_lower_third_boundary_and_versions_decision() -> None:
    limit = Decimal("100") * (Decimal("1") + Decimal("0.05") / Decimal("3"))
    module = AIPredictionDecisionModule(FixedModel(make_forecast()), clock=FixedClock())
    result = module.predict(
        make_analysis(
            timeframe="5m",
            latest_close=limit,
            quiet_base_low_12_bars=Decimal("100"),
        ),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.005"),
    )

    assert result.decision.direction is TradeDirection.LONG
    assert result.decision.decision_policy_version == 3
    assert result.decision.maximum_entry_unit_cost == limit


def test_surge_policy_rejects_decimal_just_above_the_entry_unit_cap() -> None:
    low = Decimal("100")
    cap = low * (Decimal("1") + Decimal("0.05") / Decimal("3"))
    just_above = cap + Decimal("0.000000000000000000000001")
    module = AIPredictionDecisionModule(FixedModel(make_forecast()), clock=FixedClock())
    result = module.predict(
        make_analysis(
            timeframe="5m",
            latest_close=just_above,
            quiet_base_low_12_bars=low,
        ),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.005"),
    )

    assert result.decision.direction is TradeDirection.NO_TRADE
    assert result.decision.maximum_entry_unit_cost is None
    assert "late_entry_guard_exceeded" in result.decision.reasons


def test_v3_long_trade_decisions_require_a_positive_entry_unit_cost() -> None:
    decision = TradeDecision(
        instrument=make_instrument(),
        horizon=HORIZON,
        direction=TradeDirection.LONG,
        confidence=Decimal("0.8"),
        expected_return=Decimal("0.03"),
        surge_probability=Decimal("0.8"),
        is_surge=True,
        estimated_round_trip_cost=Decimal("0.005"),
        assessed_at=NOW,
        model_id="test-model",
        model_version="1",
        reasons=("eligible_surge",),
        decision_policy_version=3,
        maximum_entry_unit_cost=Decimal("101.6666666666666666666666667"),
    )

    assert decision.maximum_entry_unit_cost == Decimal(
        "101.6666666666666666666666667"
    )
    legacy_decision = replace(
        decision,
        decision_policy_version=1,
        maximum_entry_unit_cost=None,
    )
    assert legacy_decision.decision_policy_version == 1
    assert legacy_decision.maximum_entry_unit_cost is None
    with pytest.raises(ValueError, match="(?i)maximum entry unit cost"):
        replace(decision, maximum_entry_unit_cost=None)
    with pytest.raises(ValueError, match="(?i)maximum entry unit cost"):
        replace(decision, maximum_entry_unit_cost=Decimal("0"))


def test_legacy_manual_order_request_without_entry_cost_remains_readable() -> None:
    order = OrderRequest(
        instrument=make_instrument(),
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("1"),
        client_order_id="legacy-manual-buy",
        created_at=NOW,
    )

    assert order.maximum_entry_unit_cost is None

    reduce_only_sell = OrderRequest(
        instrument=make_instrument(),
        side=OrderSide.SELL,
        order_type=OrderType.MARKET,
        quantity=Decimal("1"),
        client_order_id="legacy-reduce-only-sell",
        created_at=NOW,
        reduce_only=True,
    )
    assert reduce_only_sell.maximum_entry_unit_cost is None

    capped_order = replace(order, maximum_entry_unit_cost=Decimal("100.5"))
    assert capped_order.maximum_entry_unit_cost == Decimal("100.5")
    with pytest.raises(ValueError, match="maximum_entry_unit_cost"):
        replace(capped_order, maximum_entry_unit_cost=Decimal("0"))
    with pytest.raises(ValueError, match="only applies to non-reduce-only BUY"):
        replace(capped_order, side=OrderSide.SELL)


def test_prediction_features_keep_quiet_base_context_out_of_model_features() -> None:
    analysis = make_analysis(
        timeframe="5m",
        quiet_base_low_12_bars=Decimal("99"),
    )
    features = PredictionFeatures.from_analysis(analysis)

    assert not hasattr(features, "quiet_base_low_12_bars")
    assert not hasattr(features, "maximum_entry_unit_cost")
    assert "surge.quiet_base_low_12_bars" not in features.additional_features


def test_prediction_features_reject_quiet_base_context_for_unsupported_timeframe() -> None:
    analysis = make_analysis(
        timeframe="1m",
        quiet_base_low_12_bars=Decimal("99"),
    )

    with pytest.raises(
        PredictionInputError,
        match="(?i)quiet base low decision context requires a 5m feature timeframe",
    ):
        PredictionFeatures.from_analysis(analysis)


def test_prediction_features_reject_non_positive_quiet_base_low() -> None:
    analysis = make_analysis(timeframe="5m")
    enriched = replace(
        analysis,
        features=replace(
            analysis.features,
            additional_features={"surge.quiet_base_low_12_bars": Decimal("0")},
        ),
    )

    with pytest.raises(PredictionInputError, match="(?i)quiet base low must be positive"):
        PredictionFeatures.from_analysis(enriched)

def test_upward_surge_without_after_cost_edge_abstains() -> None:
    forecast = make_forecast(

        surge_probability=Decimal("0.95"),
        expected_return=Decimal("-0.03"),
    )
    module = AIPredictionDecisionModule(
        FixedModel(forecast),
        clock=FixedClock(),
    )
    result = module.predict(
        make_analysis(
            timeframe="5m",
            quiet_base_low_12_bars=Decimal("99"),
        ),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.001"),
    )
    assert result.decision.direction is TradeDirection.NO_TRADE
    assert "upward_surge_expected_return_does_not_cover_costs" in result.decision.reasons


def test_forecast_return_has_no_fixed_upper_ceiling() -> None:
    forecast = make_forecast(
        expected_return=Decimal("2.50"),
        surge_probability=Decimal("1"),
    )
    assert forecast.expected_return == Decimal("2.50")


def test_invalid_quality_report_is_rejected_before_model_inference() -> None:
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast()),
        clock=FixedClock(),
    )
    with pytest.raises(PredictionInputError, match="quality report is invalid"):
        module.predict(
            make_analysis(is_valid=False),
            HORIZON,
            estimated_round_trip_cost=Decimal("0.001"),
        )


def test_low_quality_analysis_is_rejected() -> None:
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast()),
        config=PredictionConfig(minimum_data_quality_score=Decimal("0.95")),
        clock=FixedClock(),
    )
    with pytest.raises(PredictionInputError, match="below the configured threshold"):
        module.predict(
            make_analysis(quality_score=Decimal("90")),
            HORIZON,
            estimated_round_trip_cost=Decimal("0.001"),
        )

def test_market_quality_score_is_normalised_from_zero_to_one_hundred() -> None:
    features = PredictionFeatures.from_analysis(make_analysis(quality_score=Decimal("100")))
    assert features.data_quality_score == Decimal("1")


def test_market_quality_score_above_one_hundred_is_rejected() -> None:
    with pytest.raises(PredictionInputError, match="between zero and one hundred"):
        PredictionFeatures.from_analysis(make_analysis(quality_score=Decimal("101")))


def test_stale_features_are_rejected() -> None:
    old_time = NOW - timedelta(minutes=5)
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast(generated_at=NOW)),
        clock=FixedClock(),
    )
    with pytest.raises(PredictionInputError, match="too old"):
        module.predict(
            make_analysis(as_of=old_time),
            HORIZON,
            estimated_round_trip_cost=Decimal("0.001"),
        )


def test_mismatched_analysis_instrument_is_rejected() -> None:
    selected = make_instrument()
    other = make_instrument(quote_asset="BTC")
    analysis = make_analysis(instrument=selected)
    bad_features = replace(analysis.features, instrument=other)
    bad_analysis = replace(analysis, features=bad_features)
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast()),
        clock=FixedClock(),
    )
    with pytest.raises(PredictionInputError, match="Feature set does not match"):
        module.predict(
            bad_analysis,
            HORIZON,
            estimated_round_trip_cost=Decimal("0.001"),
        )


def test_forecast_generated_after_current_clock_is_rejected() -> None:
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast(generated_at=NOW + timedelta(seconds=4))),
        clock=FixedClock(NOW),
    )

    with pytest.raises(ModelForecastError, match="later than the current clock"):
        module.predict(
            make_analysis(as_of=NOW),
            HORIZON,
            estimated_round_trip_cost=Decimal("0.001"),
        )


def test_forecast_generated_at_current_clock_is_allowed() -> None:
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast(generated_at=NOW)),
        clock=FixedClock(NOW),
    )

    assessment = module.predict(
        make_analysis(as_of=NOW),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.001"),
    )

    assert assessment.forecast.generated_at == NOW
    assert assessment.decision.assessed_at == NOW
    assert assessment.inference_completed_at == NOW


def test_inference_completion_at_configured_delay_boundary_is_allowed() -> None:
    clock = FixedClock(NOW)
    delay = timedelta(seconds=5)
    module = AIPredictionDecisionModule(
        AdvancingClockModel(clock, delay),
        config=PredictionConfig(maximum_inference_delay=delay),
        clock=clock,
    )

    assessment = module.predict(
        make_analysis(as_of=NOW),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.001"),
    )

    assert assessment.forecast.generated_at == NOW
    assert assessment.forecast.forecast_schema_version == 2
    assert assessment.inference_completed_at == NOW + delay
    assert assessment.decision.assessed_at == assessment.inference_completed_at


def test_inference_completion_beyond_configured_delay_is_rejected() -> None:
    clock = FixedClock(NOW)
    delay = timedelta(seconds=5, milliseconds=1)
    module = AIPredictionDecisionModule(
        AdvancingClockModel(clock, delay),
        config=PredictionConfig(maximum_inference_delay=timedelta(seconds=5)),
        clock=clock,
    )

    with pytest.raises(ModelForecastError, match="maximum inference delay"):
        module.predict(
            make_analysis(as_of=NOW),
            HORIZON,
            estimated_round_trip_cost=Decimal("0.001"),
        )


def test_prediction_config_rejects_negative_inference_delay() -> None:
    with pytest.raises(ValueError, match="cannot be negative"):
        PredictionConfig(maximum_inference_delay=timedelta(seconds=-1))


def test_inference_with_clock_moving_backwards_is_rejected() -> None:
    clock = FixedClock(NOW)
    module = AIPredictionDecisionModule(
        AdvancingClockModel(clock, timedelta(seconds=-1)),
        clock=clock,
    )

    with pytest.raises(ModelForecastError, match="precedes inference start"):
        module.predict(
            make_analysis(as_of=NOW),
            HORIZON,
            estimated_round_trip_cost=Decimal("0.001"),
        )


def test_event_time_offset_can_exceed_inference_delay_when_call_is_fast() -> None:
    features_as_of = NOW - timedelta(seconds=10)
    generated_at = NOW - timedelta(seconds=4)
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast(generated_at=generated_at)),
        clock=FixedClock(NOW),
    )

    assessment = module.predict(
        make_analysis(as_of=features_as_of),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.001"),
    )

    assert generated_at - features_as_of > module.config.maximum_inference_delay
    assert (NOW - features_as_of).total_seconds() <= module.config.maximum_feature_age_seconds
    assert assessment.forecast.generated_at == generated_at
    assert assessment.inference_completed_at == NOW
    assert assessment.decision.assessed_at == NOW


def test_forecast_horizon_must_match_request() -> None:
    other_horizon = PredictionHorizon("4h", timedelta(hours=4))
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast(horizon=other_horizon)),
        clock=FixedClock(),
    )
    with pytest.raises(ModelForecastError, match="horizon does not match"):
        module.predict(
            make_analysis(),
            HORIZON,
            estimated_round_trip_cost=Decimal("0.001"),
        )


def test_training_cutoff_must_precede_prediction_input() -> None:
    module = AIPredictionDecisionModule(
        FixedModel(make_forecast(training_cutoff=NOW)),
        clock=FixedClock(),
    )
    with pytest.raises(ModelForecastError, match="strictly before"):
        module.predict(
            make_analysis(),
            HORIZON,
            estimated_round_trip_cost=Decimal("0.001"),
        )


def test_forecast_rejects_unsupported_schema_version() -> None:
    with pytest.raises(ValueError, match="Forecast schema version is unsupported"):
        make_forecast(forecast_schema_version=1)


@pytest.mark.asyncio

@pytest.mark.asyncio
async def test_independent_risk_manager_enforces_open_position_limit_for_new_instruments() -> None:
    at_limit = make_snapshot(
        total_exposure=Decimal("0"),
        instrument_exposure=Decimal("0"),
        open_positions_count=5,
    )
    manager = make_risk_manager(
        snapshot=at_limit,
        ticker=make_ticker(),
        limits=replace(make_limits(), maximum_open_positions=5),
    )
    result = await manager.evaluate(make_order())
    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("maximum_open_positions_reached",)

    # The count limit applies to a new instrument, not an increase to an
    # already-open instrument; the independent exposure limits still apply.
    existing_instrument = make_snapshot(
        total_exposure=Decimal("100"),
        instrument_exposure=Decimal("100"),
        open_positions_count=5,
    )
    same_instrument_manager = make_risk_manager(
        snapshot=existing_instrument,
        ticker=make_ticker(),
        limits=replace(make_limits(), maximum_open_positions=5),
    )
    same_instrument_result = await same_instrument_manager.evaluate(make_order())
    assert same_instrument_result.status is RiskDecisionStatus.APPROVED


@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_opening_short_on_spot() -> None:
    order = make_order(side=OrderSide.SELL)
    decision = await make_risk_manager().evaluate(order)

    assert decision.status is RiskDecisionStatus.REJECTED
    assert decision.reasons == ("short_orders_not_supported_by_strategy",)


@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_opening_long_when_unsupported() -> None:
    selected = replace(make_instrument(), supports_long=False)
    order = make_order(instrument=selected)
    decision = await make_risk_manager().evaluate(order)

    assert decision.status is RiskDecisionStatus.REJECTED
    assert decision.reasons == ("long_orders_not_supported_by_instrument",)


@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_inactive_instrument_orders() -> None:
    selected = replace(make_instrument(), is_active=False)
    order = make_order(instrument=selected)
    decision = await make_risk_manager().evaluate(order)

    assert decision.status is RiskDecisionStatus.REJECTED
    assert decision.reasons == ("instrument_inactive",)


@pytest.mark.parametrize(
    ("market_type", "product_type"),
    (("crypto", "perpetual"), ("equity", "spot")),
)
@pytest.mark.parametrize(
    ("side", "reduce_only"),
    ((OrderSide.BUY, False), (OrderSide.SELL, True)),
)
@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_non_spot_before_snapshot_or_quote_access(
    market_type: str,
    product_type: str,
    side: OrderSide,
    reduce_only: bool,
) -> None:
    selected = replace(
        make_instrument(product_type=product_type),
        market_type=market_type,
    )
    snapshot = make_snapshot(
        instrument_exposure=Decimal("250"),
        instrument_position_quantity=Decimal("2.5"),
    )
    provider = FixedRiskProvider(snapshot)
    market_data = FixedMarketDataSource(
        make_ticker(
            instrument=selected,
            observed_at=NOW,
            last_price=Decimal("100"),
            bid_price=Decimal("99"),
            ask_price=Decimal("101"),
        )
    )
    manager = IndependentRiskManager(
        limits=make_limits(),
        portfolio_provider=provider,
        market_data_source=market_data,
        clock=FixedClock(),
    )

    result = await manager.evaluate(
        make_order(
            instrument=selected,
            side=side,
            reduce_only=reduce_only,
        )
    )

    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("instrument_not_crypto_spot",)
    assert provider.request_count == 0
    assert market_data.request_count == 0


@pytest.mark.asyncio
async def test_inactive_reduce_only_rejected_before_snapshot_access() -> None:
    selected = replace(make_instrument(), is_active=False)
    provider = FixedRiskProvider(
        make_snapshot(
            instrument_exposure=Decimal("250"),
            instrument_position_quantity=Decimal("2.5"),
        )
    )
    market_data = FixedMarketDataSource(make_ticker(instrument=selected))
    manager = IndependentRiskManager(
        limits=make_limits(),
        portfolio_provider=provider,
        market_data_source=market_data,
        clock=FixedClock(),
    )

    result = await manager.evaluate(
        make_order(
            instrument=selected,
            side=OrderSide.SELL,
            reduce_only=True,
        )
    )

    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("instrument_inactive",)
    assert provider.request_count == 0
    assert market_data.request_count == 0


async def test_independent_risk_manager_approves_order_within_limits() -> None:
    manager = make_risk_manager(ticker=make_ticker())
    result = await manager.evaluate(make_order())
    assert result.status is RiskDecisionStatus.APPROVED


@pytest.mark.asyncio
async def test_default_quantity_ceiling_rejects_oversized_order() -> None:
    manager = make_risk_manager()

    result = await manager.evaluate(
        make_order(quantity=HARD_MAXIMUM_ORDER_QUANTITY + Decimal("1"))
    )

    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("maximum_order_quantity_exceeded",)


@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_buy_above_maximum_order_quantity() -> None:
    manager = make_risk_manager(
        limits=make_limits(maximum_order_quantity=Decimal("1")),
    )

    result = await manager.evaluate(make_order(quantity=Decimal("1.01")))

    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("maximum_order_quantity_exceeded",)


@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_oversized_reduce_only_sell() -> None:
    snapshot = make_snapshot(
        instrument_exposure=Decimal("250"),
        instrument_position_quantity=Decimal("2.5"),
    )
    manager = make_risk_manager(
        snapshot=snapshot,
        limits=make_limits(maximum_order_quantity=Decimal("1")),
    )

    result = await manager.evaluate(
        make_order(side=OrderSide.SELL, quantity=Decimal("1.01"), reduce_only=True)
    )

    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("maximum_order_quantity_exceeded",)


@pytest.mark.asyncio
async def test_independent_risk_manager_approves_in_limit_buy_and_reduce_only_sell() -> None:
    limits = make_limits(maximum_order_quantity=Decimal("2"))
    buy_manager = make_risk_manager(ticker=make_ticker(), limits=limits)
    buy_result = await buy_manager.evaluate(make_order(quantity=Decimal("2")))
    assert buy_result.status is RiskDecisionStatus.APPROVED

    snapshot = make_snapshot(
        instrument_exposure=Decimal("250"),
        instrument_position_quantity=Decimal("2.5"),
    )
    sell_manager = make_risk_manager(
        snapshot=snapshot,
        ticker=make_ticker(),
        limits=limits,
    )
    sell_result = await sell_manager.evaluate(
        make_order(side=OrderSide.SELL, quantity=Decimal("2"), reduce_only=True)
    )
    assert sell_result.status is RiskDecisionStatus.APPROVED


@pytest.mark.asyncio
async def test_market_buy_risk_uses_ask_not_last_trade_price() -> None:
    ticker = make_ticker(
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("200"),
    )
    manager = make_risk_manager(
        ticker=ticker,
        limits=replace(make_limits(), maximum_order_notional=Decimal("150")),
    )

    result = await manager.evaluate(make_order(quantity=Decimal("1")))

    assert result.status is RiskDecisionStatus.REJECTED
    assert "maximum_order_notional_exceeded" in result.reasons


@pytest.mark.asyncio
async def test_market_sell_is_rejected_even_when_instrument_supports_short() -> None:
    selected = replace(make_instrument(), supports_short=True)
    ticker = make_ticker(
        instrument=selected,
        last_price=Decimal("100"),
        bid_price=Decimal("200"),
        ask_price=Decimal("201"),
    )
    manager = make_risk_manager(
        ticker=ticker,
        limits=replace(make_limits(), maximum_order_notional=Decimal("150")),
    )

    result = await manager.evaluate(
        make_order(instrument=selected, side=OrderSide.SELL, quantity=Decimal("1"))
    )

    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("short_orders_not_supported_by_strategy",)


@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_order_above_notional_limit() -> None:
    manager = make_risk_manager(ticker=make_ticker())
    result = await manager.evaluate(make_order(quantity=Decimal("6")))
    assert result.status is RiskDecisionStatus.REJECTED
    assert "maximum_order_notional_exceeded" in result.reasons


@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_stale_market_price() -> None:
    old_ticker = make_ticker(observed_at=NOW - timedelta(seconds=10))
    manager = make_risk_manager(ticker=old_ticker)
    result = await manager.evaluate(make_order())
    assert result.status is RiskDecisionStatus.REJECTED
    assert "market_price_is_stale" in result.reasons


@pytest.mark.asyncio
async def test_independent_risk_manager_applies_freshness_limit_to_supplied_quote() -> None:
    stale_ticker = make_ticker(observed_at=NOW - timedelta(seconds=2))
    manager = make_risk_manager(
        ticker=make_ticker(),
        limits=replace(make_limits(), maximum_market_price_age_seconds=1),
    )

    result = await manager.evaluate(
        make_order(),
        ticker_override=stale_ticker,
    )

    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("market_price_is_stale",)


@pytest.mark.asyncio
async def test_independent_risk_manager_fails_closed_when_price_is_unavailable() -> None:
    manager = make_risk_manager(market_error=RuntimeError("connection unavailable"))
    result = await manager.evaluate(make_order())
    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("market_price_unavailable",)


@pytest.mark.asyncio
async def test_independent_risk_manager_fails_closed_when_portfolio_state_is_unavailable() -> None:
    manager = make_risk_manager(provider_error=RuntimeError("portfolio unavailable"))
    result = await manager.evaluate(make_order())
    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("portfolio_risk_snapshot_unavailable",)


@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_daily_loss_limit() -> None:
    snapshot = make_snapshot(
        equity=Decimal("9500"),
        daily_realised_pnl=Decimal("-500"),
    )
    manager = make_risk_manager(snapshot=snapshot, ticker=make_ticker())
    result = await manager.evaluate(make_order())
    assert result.status is RiskDecisionStatus.REJECTED
    assert "maximum_daily_loss_reached" in result.reasons


@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_unrealised_daily_loss() -> None:
    snapshot = make_snapshot(
        equity=Decimal("9400"),
        peak_equity=Decimal("10500"),
        daily_realised_pnl=Decimal("0"),
    )
    manager = make_risk_manager(snapshot=snapshot, ticker=make_ticker())
    result = await manager.evaluate(make_order())

    assert result.status is RiskDecisionStatus.REJECTED
    assert "maximum_daily_loss_reached" in result.reasons


@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_drawdown_limit() -> None:
    snapshot = make_snapshot(equity=Decimal("8000"), peak_equity=Decimal("11000"))
    manager = make_risk_manager(snapshot=snapshot, ticker=make_ticker())
    result = await manager.evaluate(make_order())
    assert result.status is RiskDecisionStatus.REJECTED
    assert "maximum_drawdown_reached" in result.reasons


@pytest.mark.asyncio
async def test_independent_risk_manager_rejects_quote_asset_mismatch() -> None:
    snapshot = make_snapshot(quote_asset="AUD")
    manager = make_risk_manager(snapshot=snapshot, ticker=make_ticker())
    result = await manager.evaluate(make_order())
    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("portfolio_quote_asset_mismatch",)


@pytest.mark.asyncio
async def test_independent_risk_manager_approves_long_reduce_only_sell_after_loss_limit() -> None:
    snapshot = make_snapshot(
        equity=Decimal("9000"),
        daily_realised_pnl=Decimal("-900"),
        daily_starting_equity=Decimal("10000"),
        instrument_exposure=Decimal("250"),
        instrument_position_quantity=Decimal("2.5"),
    )
    manager = make_risk_manager(snapshot=snapshot, ticker=make_ticker())
    result = await manager.evaluate(
        make_order(side=OrderSide.SELL, quantity=Decimal("2"), reduce_only=True)
    )
    assert result.status is RiskDecisionStatus.APPROVED
    assert result.reasons == ("reduce_only_order_within_existing_position",)


@pytest.mark.asyncio
async def test_reduce_only_order_rejects_buy_against_existing_long_position() -> None:
    snapshot = make_snapshot(
        instrument_exposure=Decimal("250"),
        instrument_position_quantity=Decimal("2.5"),
    )
    manager = make_risk_manager(snapshot=snapshot, ticker=make_ticker())
    result = await manager.evaluate(make_order(quantity=Decimal("1"), reduce_only=True))
    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("reduce_only_order_does_not_reduce_position",)


@pytest.mark.asyncio
async def test_reduce_only_order_fails_closed_without_signed_position_quantity() -> None:
    snapshot = make_snapshot(instrument_exposure=Decimal("250"))
    manager = make_risk_manager(snapshot=snapshot, ticker=make_ticker())
    result = await manager.evaluate(
        make_order(side=OrderSide.SELL, quantity=Decimal("1"), reduce_only=True)
    )
    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("reduce_only_order_without_existing_position",)


@pytest.mark.asyncio
async def test_reduce_only_order_cannot_exceed_existing_position_quantity() -> None:
    snapshot = make_snapshot(
        instrument_exposure=Decimal("250"),
        instrument_position_quantity=Decimal("0.5"),
    )
    manager = make_risk_manager(snapshot=snapshot, ticker=make_ticker())
    result = await manager.evaluate(
        make_order(side=OrderSide.SELL, quantity=Decimal("1"), reduce_only=True)
    )
    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("reduce_only_order_exceeds_existing_position_quantity",)


@pytest.mark.asyncio
async def test_reduce_only_order_requires_positive_existing_instrument_exposure() -> None:
    snapshot = make_snapshot(
        instrument_exposure=Decimal("0"),
        instrument_position_quantity=Decimal("2"),
    )
    manager = make_risk_manager(snapshot=snapshot, ticker=make_ticker())
    result = await manager.evaluate(
        make_order(side=OrderSide.SELL, quantity=Decimal("1"), reduce_only=True)
    )
    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("reduce_only_order_without_existing_position",)


@pytest.mark.asyncio
async def test_short_reduce_only_buy_is_rejected_even_when_instrument_supports_short() -> None:
    selected = make_instrument(supports_short=True)
    snapshot = make_snapshot(
        instrument_exposure=Decimal("110"),
        instrument_position_quantity=Decimal("-1"),
    )
    ticker = make_ticker(
        instrument=selected,
        last_price=Decimal("110"),
        bid_price=Decimal("109"),
        ask_price=Decimal("111"),
    )
    manager = make_risk_manager(snapshot=snapshot, ticker=ticker)

    result = await manager.evaluate(
        make_order(instrument=selected, quantity=Decimal("1"), reduce_only=True)
    )

    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("short_positions_not_supported_by_strategy",)


@pytest.mark.asyncio
async def test_legacy_short_position_is_rejected_regardless_of_metadata() -> None:
    selected = make_instrument(supports_short=True)
    snapshot = make_snapshot(
        instrument_exposure=Decimal("250"),
        instrument_position_quantity=Decimal("-2.5"),
    )
    manager = make_risk_manager(snapshot=snapshot, ticker=make_ticker(selected))
    result = await manager.evaluate(
        make_order(selected, side=OrderSide.BUY, quantity=Decimal("1"), reduce_only=True)
    )
    assert result.status is RiskDecisionStatus.REJECTED
    assert result.reasons == ("short_positions_not_supported_by_strategy",)


def test_risk_limits_default_to_shared_hard_maximum_and_allow_stricter_limit() -> None:
    assert make_limits().maximum_order_quantity == HARD_MAXIMUM_ORDER_QUANTITY
    assert (
        make_limits(maximum_order_quantity=Decimal("5")).maximum_order_quantity
        == Decimal("5")
    )
    legacy_positional = RiskLimits(
        Decimal("500"),
        Decimal("0.3"),
        Decimal("0.8"),
        Decimal("0.05"),
        Decimal("0.2"),
        5,
        7.0,
    )
    assert legacy_positional.maximum_market_price_age_seconds == 7.0
    assert legacy_positional.maximum_order_quantity == HARD_MAXIMUM_ORDER_QUANTITY


@pytest.mark.parametrize(
    "maximum_order_quantity",
    (
        Decimal("0"),
        Decimal("-1"),
        Decimal("NaN"),
        HARD_MAXIMUM_ORDER_QUANTITY + Decimal("1"),
    ),
)
def test_risk_limits_reject_invalid_maximum_order_quantity(
    maximum_order_quantity: Decimal,
) -> None:
    with pytest.raises(ValueError):
        make_limits(maximum_order_quantity=maximum_order_quantity)


def test_risk_limits_reject_unbounded_exposure_fractions() -> None:
    with pytest.raises(ValueError, match=r"\(0, 1\]"):
        RiskLimits(
            maximum_order_notional=Decimal("500"),
            maximum_instrument_exposure_fraction=Decimal("1.2"),
            maximum_portfolio_exposure_fraction=Decimal("0.8"),
            maximum_daily_loss_fraction=Decimal("0.05"),
            maximum_drawdown_fraction=Decimal("0.2"),
            maximum_open_positions=5,
        )

def test_risk_limits_reject_boolean_integer_and_age_values() -> None:
    def make_limits(
        *,
        maximum_open_positions: int = 5,
        maximum_market_price_age_seconds: float = 5.0,
    ) -> RiskLimits:
        return RiskLimits(
            maximum_order_notional=Decimal("500"),
            maximum_instrument_exposure_fraction=Decimal("0.8"),
            maximum_portfolio_exposure_fraction=Decimal("0.8"),
            maximum_daily_loss_fraction=Decimal("0.05"),
            maximum_drawdown_fraction=Decimal("0.2"),
            maximum_open_positions=maximum_open_positions,
            maximum_market_price_age_seconds=maximum_market_price_age_seconds,
        )

    with pytest.raises(ValueError, match="Maximum open positions"):
        make_limits(maximum_open_positions=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Maximum market-price age"):
        make_limits(maximum_market_price_age_seconds=True)  # type: ignore[arg-type]


def test_legacy_trade_decision_without_policy_version_defaults_to_version_one() -> None:
    decision = TradeDecision(
        instrument=make_instrument(),
        horizon=HORIZON,
        direction=TradeDirection.NO_TRADE,
        confidence=Decimal("0"),
        expected_return=Decimal("0"),

        surge_probability=Decimal("0"),
        is_surge=False,
        estimated_round_trip_cost=None,
        assessed_at=NOW,
        model_id="legacy-model",
        model_version="legacy",
        reasons=("legacy_decision",),
    )

    assert decision.decision_policy_version == 1

def test_prediction_features_preserve_namespaced_market_features() -> None:
    analysis = make_analysis()
    enriched = replace(
        analysis,
        features=replace(
            analysis.features,
            additional_features={
                "onchain.active_addresses": Decimal("1234"),
                "derivatives.funding_rate": Decimal("0.0002"),
            },
        ),
    )
    prediction_features = PredictionFeatures.from_analysis(enriched)
    assert prediction_features.additional_features["onchain.active_addresses"] == Decimal("1234")
    assert prediction_features.additional_features["derivatives.funding_rate"] == Decimal("0.0002")

def test_surge_decision_contract_has_no_directional_forecast_fields() -> None:
    forecast = make_forecast(

        surge_probability=Decimal("0.95"),
        expected_return=Decimal("0.03"),
    )
    module = AIPredictionDecisionModule(
        FixedModel(forecast),
        clock=FixedClock(),
    )
    result = module.predict(
        make_analysis(
            timeframe="5m",
            quiet_base_low_12_bars=Decimal("99"),
        ),
        HORIZON,
        estimated_round_trip_cost=Decimal("0.005"),
    )
    assert result.decision.direction is TradeDirection.LONG
    assert not hasattr(result.forecast, "probability_up")
    assert not hasattr(result.forecast, "probability_down")
    assert not hasattr(result.forecast, "direction_calibrated")
