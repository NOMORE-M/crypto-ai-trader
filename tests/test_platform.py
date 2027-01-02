"""Automated tests for the five-module contract and FOUNDATION boundaries."""

import logging
import sqlite3
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from crypto_trader import (
    ai_prediction_decision,
    foundation,
    learning_application,
    market_intelligence,
    trading_execution,
)
from crypto_trader.dashboard_settings import (
    SETTING_DEFINITIONS,
    DashboardSettingsError,
    DashboardSettingsStore,
)
from crypto_trader.foundation import (
    AppEnvironment,
    AppSettings,
    ConfigurationError,
    DomainValidationError,
    FoundationModule,
    Instrument,
    LiveTradingNotApprovedError,
    MarketTicker,
    OrderRequest,
    OrderResult,
    OrderSide,
    OrderStatus,
    OrderType,
    RiskDecision,
    RiskDecisionStatus,
    SecretValue,
    SQLiteIntegrityError,
    SystemClock,
    TradeDirection,
    TradingMode,
    backup_sqlite_database,
    configure_logging,
    verify_sqlite_connection,
)


def _instrument(**overrides: object) -> Instrument:
    values: dict[str, object] = {
        "exchange_id": "BINANCE",
        "symbol": "BTC/USDT",
        "base_asset": "btc",
        "quote_asset": "usdt",
    }
    values.update(overrides)
    return Instrument(**values)  # type: ignore[arg-type]


def test_trade_direction_contract_has_explicit_no_trade_option() -> None:
    assert {direction.value for direction in TradeDirection} == {
        "long",
        "short",
        "no_trade",
    }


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


def test_settings_use_safe_defaults() -> None:
    settings = AppSettings.from_env({})

    assert settings.environment is AppEnvironment.DEVELOPMENT
    assert settings.default_exchange == "binance"
    assert settings.default_quote_currency == "USDT"
    assert settings.trading_mode is TradingMode.PAPER
    assert settings.live_trading_enabled is False
    assert settings.binance_api_key is None
    assert settings.binance_api_secret is None


def test_settings_normalise_values() -> None:
    settings = AppSettings.from_env(
        {
            "APP_ENV": "TEST",
            "LOG_LEVEL": "debug",
            "EXCHANGE_DEFAULT": "Binance",
            "DEFAULT_QUOTE_CURRENCY": "usdt",
            "TRADING_MODE": "paper",
            "LIVE_TRADING_ENABLED": "false",
        }
    )

    assert settings.environment is AppEnvironment.TEST
    assert settings.log_level == "DEBUG"
    assert settings.default_exchange == "binance"
    assert settings.default_quote_currency == "USDT"


@pytest.mark.parametrize("value", ["true", "TRUE", "1", "yes", "on"])
def test_live_trading_cannot_be_enabled_by_environment(value: str) -> None:
    with pytest.raises(LiveTradingNotApprovedError):
        AppSettings.from_env({"LIVE_TRADING_ENABLED": value})


def test_live_trading_mode_is_rejected() -> None:
    with pytest.raises(LiveTradingNotApprovedError):
        AppSettings.from_env({"TRADING_MODE": "live"})


@pytest.mark.parametrize("value", ["maybe", "enabled", "2", ""])
def test_invalid_boolean_configuration_is_rejected(value: str) -> None:
    with pytest.raises(ConfigurationError):
        AppSettings.from_env({"LIVE_TRADING_ENABLED": value})


def test_invalid_environment_is_rejected() -> None:
    with pytest.raises(ConfigurationError):
        AppSettings.from_env({"APP_ENV": "staging"})


def test_invalid_exchange_identifier_is_rejected() -> None:
    with pytest.raises(ConfigurationError):
        AppSettings.from_env({"EXCHANGE_DEFAULT": "Binance Futures!"})


def test_invalid_quote_currency_is_rejected() -> None:
    with pytest.raises(ConfigurationError):
        AppSettings.from_env({"DEFAULT_QUOTE_CURRENCY": "USDT/USDC"})


def test_binance_credentials_must_be_supplied_as_a_pair() -> None:
    with pytest.raises(ConfigurationError):
        AppSettings.from_env({"BINANCE_API_KEY": "example-key"})


def test_secrets_are_redacted_from_string_repr_and_safe_summary() -> None:
    settings = AppSettings.from_env(
        {
            "DATABASE_URL": "postgresql://private-user:private-password@localhost/db",
            "BINANCE_API_KEY": "private-api-key",
            "BINANCE_API_SECRET": "private-api-secret",
        }
    )

    assert isinstance(settings.database_url, SecretValue)
    assert str(settings.binance_api_key) == "[REDACTED]"
    assert "private-api-key" not in repr(settings)
    assert "private-api-secret" not in repr(settings)
    assert "private-password" not in repr(settings)
    assert settings.safe_summary()["binance_credentials_configured"] is True
    assert "private-api-key" not in repr(settings.safe_summary())


def test_market_and_product_types_are_extensible_strings() -> None:
    instrument = _instrument(market_type="tokenised_equity", product_type="synthetic_spot")

    assert instrument.market_type == "tokenised_equity"
    assert instrument.product_type == "synthetic_spot"


def test_instrument_normalises_exchange_and_asset_codes() -> None:
    instrument = _instrument()

    assert instrument.exchange_id == "binance"
    assert instrument.base_asset == "BTC"
    assert instrument.quote_asset == "USDT"


def test_instrument_rejects_invalid_increment() -> None:
    with pytest.raises(DomainValidationError):
        _instrument(price_increment=Decimal("0"))


def test_market_ticker_normalises_timestamp_to_utc() -> None:
    local_time = datetime(2026, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=10)))
    ticker = MarketTicker(
        instrument=_instrument(),
        observed_at=local_time,
        last_price=Decimal("100"),
        bid_price=Decimal("99"),
        ask_price=Decimal("101"),
    )

    assert ticker.observed_at.tzinfo is UTC
    assert ticker.observed_at.hour == 2


def test_market_ticker_rejects_naive_timestamp() -> None:
    with pytest.raises(DomainValidationError):
        MarketTicker(
            instrument=_instrument(),
            observed_at=datetime(2026, 1, 1, 12, 0),
            last_price=Decimal("100"),
        )


def test_market_ticker_rejects_inverted_bid_ask() -> None:
    with pytest.raises(DomainValidationError):
        MarketTicker(
            instrument=_instrument(),
            observed_at=datetime.now(UTC),
            last_price=Decimal("100"),
            bid_price=Decimal("102"),
            ask_price=Decimal("101"),
        )


def test_order_request_requires_limit_price_for_limit_orders() -> None:
    with pytest.raises(DomainValidationError):
        OrderRequest(
            instrument=_instrument(),
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("0.01"),
            client_order_id="test-order-1",
            created_at=datetime.now(UTC),
        )


def test_order_request_rejects_limit_price_for_market_orders() -> None:
    with pytest.raises(DomainValidationError):
        OrderRequest(
            instrument=_instrument(),
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=Decimal("0.01"),
            client_order_id="test-order-2",
            created_at=datetime.now(UTC),
            limit_price=Decimal("100"),
        )


def test_order_request_accepts_valid_limit_order() -> None:
    request = OrderRequest(
        instrument=_instrument(),
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        quantity=Decimal("0.01"),
        client_order_id="unique-client-order-id",
        created_at=datetime.now(UTC),
        limit_price=Decimal("65000"),
    )

    assert request.client_order_id == "unique-client-order-id"
    assert request.limit_price == Decimal("65000")


def test_order_result_normalises_update_timestamp() -> None:
    result = OrderResult(
        client_order_id="paper-123",
        status=OrderStatus.FILLED,
        updated_at=datetime.now(timezone(timedelta(hours=-5))),
        filled_quantity=Decimal("0.01"),
        average_fill_price=Decimal("65000"),
    )

    assert result.updated_at.utcoffset() == timedelta(0)


def test_rejected_risk_decision_requires_a_reason() -> None:
    with pytest.raises(DomainValidationError):
        RiskDecision(
            status=RiskDecisionStatus.REJECTED,
            assessed_at=datetime.now(UTC),
        )


def test_rejected_risk_decision_records_reasons() -> None:
    result = RiskDecision(
        status=RiskDecisionStatus.REJECTED,
        assessed_at=datetime.now(UTC),
        reasons=("Maximum portfolio exposure would be exceeded.",),
    )

    assert result.status is RiskDecisionStatus.REJECTED
    assert len(result.reasons) == 1


def test_foundation_builds_context_with_injectable_clock() -> None:
    settings = AppSettings.from_env({})
    foundation_module = FoundationModule(settings=settings, clock=SystemClock())
    context = foundation_module.create_context()

    assert context.settings is settings
    assert context.clock.now_utc().tzinfo is UTC
    assert context.logger.name == "crypto_trader"


def test_configure_logging_suppresses_successful_http_requests_but_keeps_errors(
    caplog: pytest.LogCaptureFixture,
) -> None:
    application_logger = configure_logging("INFO")
    httpx_logger = logging.getLogger("httpx")

    assert application_logger.getEffectiveLevel() == logging.INFO
    assert httpx_logger.getEffectiveLevel() == logging.WARNING
    assert logging.getLogger("httpcore").getEffectiveLevel() == logging.WARNING

    with caplog.at_level(logging.INFO):
        httpx_logger.info(
            "HTTP Request: GET https://api.binance.com/api/v3/klines HTTP/1.1 200 OK"
        )
        httpx_logger.error("HTTP transport failed")

    assert "HTTP Request: GET" not in caplog.text
    assert "HTTP transport failed" in caplog.text


def test_initial_live_trading_defaults_remain_locked() -> None:
    settings = AppSettings.from_env({})
    assert settings.trading_mode is TradingMode.PAPER
    assert settings.live_trading_enabled is False

def test_sqlite_integrity_check_accepts_valid_store_and_rejects_fk_orphans() -> None:
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.execute("CREATE TABLE parent (id INTEGER PRIMARY KEY)")
        connection.execute(
            "CREATE TABLE child (parent_id INTEGER REFERENCES parent(id))"
        )
        connection.execute("INSERT INTO child (parent_id) VALUES (999)")
        with pytest.raises(SQLiteIntegrityError, match="foreign-key verification"):
            verify_sqlite_connection(connection, "test ledger")

        connection.execute("DELETE FROM child")
        verify_sqlite_connection(connection, "test ledger")
    finally:
        connection.close()


def test_sqlite_backup_api_creates_verified_snapshot_and_never_overwrites(
    tmp_path,
) -> None:
    source = tmp_path / "source.sqlite3"
    destination = tmp_path / "backup" / "source.sqlite3"
    connection = sqlite3.connect(source)
    try:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("CREATE TABLE ledger (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("INSERT INTO ledger (value) VALUES ('committed in WAL')")
        connection.commit()

        saved = backup_sqlite_database(str(source), str(destination))
        assert saved == str(destination)

        restored = sqlite3.connect(destination)
        try:
            assert restored.execute("PRAGMA quick_check").fetchone()[0] == "ok"
            assert restored.execute(
                "SELECT value FROM ledger"
            ).fetchone()[0] == "committed in WAL"
        finally:
            restored.close()

        with pytest.raises(FileExistsError):
            backup_sqlite_database(str(source), str(destination))
    finally:
        connection.close()


def test_dashboard_settings_catalog_covers_every_non_secret_env_example_setting() -> None:
    example = Path(__file__).resolve().parents[1] / ".env.example"
    expected_values: dict[str, str] = {}
    for line in example.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        expected_values[key.strip()] = value.strip()

    expected_values = {
        key: value
        for key, value in expected_values.items()
        if key not in {"DATABASE_URL", "BINANCE_API_KEY", "BINANCE_API_SECRET"}
    }
    definitions = {setting.key: setting for setting in SETTING_DEFINITIONS}
    actual = set(definitions)

    assert actual == set(expected_values)
    assert {
        key: definition.default for key, definition in definitions.items()
    } == expected_values
    assert len(actual) == len(SETTING_DEFINITIONS)
    assert {"TRADING_MODE", "LIVE_TRADING_ENABLED"} <= actual
    assert not {"DATABASE_URL", "BINANCE_API_KEY", "BINANCE_API_SECRET"} & actual


def test_dashboard_settings_store_saves_local_overrides_and_can_revert_to_env(
    tmp_path: Path,
) -> None:
    store = DashboardSettingsStore(tmp_path / "application_settings.json")
    base = {"APP_PAPER_ORDER_NOTIONAL": "50"}

    def validate(candidate) -> None:
        assert candidate["APP_PAPER_ORDER_NOTIONAL"] == "0"

    overrides = store.save_changes(
        {"APP_PAPER_ORDER_NOTIONAL": "0"},
        base,
        validate,
    )
    assert overrides == {"APP_PAPER_ORDER_NOTIONAL": "0"}
    assert store.merge(base)["APP_PAPER_ORDER_NOTIONAL"] == "0"
    descriptor = store.describe(base, base)
    setting = next(
        item
        for group in descriptor["groups"]
        for item in group["settings"]
        if item["key"] == "APP_PAPER_ORDER_NOTIONAL"
    )
    assert setting["overridden"] is True
    assert setting["restart_required"] is True

    saved_text = (tmp_path / "application_settings.json").read_text(encoding="utf-8")
    assert "APP_PAPER_ORDER_NOTIONAL" in saved_text
    assert '"0"' in saved_text

    reverted = store.save_changes(
        {"APP_PAPER_ORDER_NOTIONAL": None},
        base,
        lambda candidate: None,
    )
    assert reverted == {}
    assert store.merge(base)["APP_PAPER_ORDER_NOTIONAL"] == "50"


def test_dashboard_settings_store_rejects_unknown_and_locked_values(
    tmp_path: Path,
) -> None:
    store = DashboardSettingsStore(tmp_path / "application_settings.json")
    with pytest.raises(DashboardSettingsError, match="unknown setting"):
        store.save_changes({"NOT_A_REAL_SETTING": "1"}, {}, lambda candidate: None)
    with pytest.raises(DashboardSettingsError, match="locked"):
        store.save_changes({"TRADING_MODE": "live"}, {}, lambda candidate: None)
    assert not (tmp_path / "application_settings.json").exists()


def test_dashboard_settings_store_validates_before_persisting(
    tmp_path: Path,
) -> None:
    store = DashboardSettingsStore(tmp_path / "application_settings.json")
    path = tmp_path / "application_settings.json"
    store.save_changes(
        {"APP_PAPER_ORDER_NOTIONAL": "25"},
        {},
        lambda candidate: None,
    )
    before = path.read_text(encoding="utf-8")

    def reject(candidate) -> None:
        raise ValueError("invalid combined configuration")

    with pytest.raises(ValueError, match="invalid combined configuration"):
        store.save_changes(
            {"APP_CYCLE_INTERVAL_SECONDS": "0"},
            {},
            reject,
        )
    assert path.read_text(encoding="utf-8") == before


def test_dashboard_settings_validator_keeps_live_trading_locked() -> None:
    learning_application._validate_dashboard_settings_environment({})
    with pytest.raises(LiveTradingNotApprovedError):
        learning_application._validate_dashboard_settings_environment(
            {"LIVE_TRADING_ENABLED": "true"}
        )


def test_dashboard_settings_store_accepts_optional_text_values_and_blank_reset(
    tmp_path: Path,
) -> None:
    store = DashboardSettingsStore(tmp_path / "application_settings.json")
    overrides = store.save_changes(
        {"APP_EXCHANGE_ID": "binance"},
        {},
        lambda candidate: None,
    )
    assert overrides["APP_EXCHANGE_ID"] == "binance"

    overrides = store.save_changes(
        {"APP_EXCHANGE_ID": ""},
        {},
        lambda candidate: None,
    )
    assert overrides["APP_EXCHANGE_ID"] == ""


def test_dashboard_settings_keeps_explicit_training_and_bootstrap_overrides(
    tmp_path: Path,
) -> None:
    store = DashboardSettingsStore(tmp_path / "application_settings.json")

    overrides = store.save_changes(
        {
            "APP_MODEL_TRAINING_ENABLED": "true",
            "APP_HISTORY_BOOTSTRAP_ENABLED": "true",
        },
        {},
        lambda candidate: None,
    )

    assert overrides == {
        "APP_MODEL_TRAINING_ENABLED": "true",
        "APP_HISTORY_BOOTSTRAP_ENABLED": "true",
    }
    effective = store.merge({})
    assert effective["APP_MODEL_TRAINING_ENABLED"] == "true"
    assert effective["APP_HISTORY_BOOTSTRAP_ENABLED"] == "true"

