"""Initial smoke tests for the five-module repository contract."""

from crypto_trader import (
    ai_prediction_decision,
    foundation,
    learning_application,
    market_intelligence,
    trading_execution,
)


def test_five_primary_modules_have_stable_ids() -> None:
    modules = (
        foundation,
        market_intelligence,
        ai_prediction_decision,
        trading_execution,
        learning_application,
    )
    assert [module.MODULE_ID for module in modules] == ["01", "02", "03", "04", "05"]


def test_each_primary_module_exposes_its_entry_class() -> None:
    assert foundation.FoundationModule
    assert market_intelligence.MarketIntelligenceModule
    assert ai_prediction_decision.AIPredictionDecisionModule
    assert trading_execution.TradingExecutionModule
    assert learning_application.LearningApplicationModule


def test_live_trading_is_documented_as_locked_by_default() -> None:
    from pathlib import Path

    env_example = Path(__file__).parents[1] / ".env.example"
    assert "TRADING_MODE=paper" in env_example.read_text(encoding="utf-8")
    assert "LIVE_TRADING_ENABLED=false" in env_example.read_text(encoding="utf-8")
