"""Local, persistent dashboard overrides for every non-secret .env.example setting.

The dashboard settings API never displays, persists, or edits credentials.
Overrides are kept in a private local JSON file, separate from .env and ignored
by Git.
"""
# ruff: noqa: E501
from __future__ import annotations

import json
import os
import tempfile
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class DashboardSettingsError(ValueError):
    """Raised when a dashboard settings request is invalid or unsafe."""


@dataclass(frozen=True, slots=True)
class SettingDefinition:
    key: str
    group: str
    label: str
    description: str
    kind: str
    default: str
    editable: bool = True
    options: tuple[str, ...] = ()


def _s(
    key: str,
    group: str,
    label: str,
    description: str,
    kind: str,
    default: str,
    *,
    editable: bool = True,
    options: tuple[str, ...] = (),
) -> SettingDefinition:
    return SettingDefinition(
        key, group, label, description, kind, default, editable, options
    )


SETTING_DEFINITIONS: tuple[SettingDefinition, ...] = (
    _s("APP_ENV", "General", "Application environment", "Runtime environment label.", "choice", "development", options=("development", "test", "production")),
    _s("LOG_LEVEL", "General", "Log level", "Python application logging verbosity.", "choice", "INFO", options=("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")),
    _s("EXCHANGE_DEFAULT", "General", "Default exchange", "Default exchange identifier. Binance is the shipped production adapter.", "text", "binance"),
    _s("DEFAULT_QUOTE_CURRENCY", "General", "Default quote currency", "Default quote currency used by shared application settings.", "text", "USDT"),
    _s("TRADING_MODE", "Safety", "Trading mode", "Fixed by the application safety boundary. The app remains paper-only.", "locked", "paper", editable=False),
    _s("LIVE_TRADING_ENABLED", "Safety", "Live trading", "Permanently locked off. A settings change cannot enable live order execution.", "locked", "false", editable=False),

    _s("PAPER_TRADING_DATABASE_PATH", "Paper trading", "Paper ledger database path", "SQLite database for the simulated order, fill and position ledger. Changing it opens a separate ledger; no data is moved.", "path", "data/paper_trading.sqlite3"),
    _s("PAPER_TRADING_QUOTE_ASSET", "Paper trading", "Paper account quote asset", "Quote currency used by the simulated account.", "text", "USDT"),
    _s("PAPER_TRADING_STARTING_CASH", "Paper trading", "Starting paper cash", "Initial paper-account cash. Does not reset an existing ledger.", "decimal", "10000"),
    _s("PAPER_TRADING_FEE_RATE", "Paper trading", "Fee per fill", "Fee fraction per executed fill; 0.001 is 0.1%.", "decimal", "0.001"),
    _s("PAPER_TRADING_SLIPPAGE_BPS", "Paper trading", "Slippage assumption (bps)", "Deterministic paper-execution slippage in basis points.", "decimal", "5"),
    _s("PAPER_TRADING_MAX_TICKER_AGE_SECONDS", "Paper trading", "Maximum paper ticker age (seconds)", "Rejects paper execution when the persisted ticker is too old.", "number", "5"),
    _s("PAPER_TRADING_ORDER_EXPIRY_SECONDS", "Paper trading", "Paper order expiry (seconds)", "Expiry applied to simulated orders.", "integer", "86400"),
    _s("PAPER_TRADING_MAX_ORDER_NOTIONAL", "Paper trading risk", "Maximum order notional", "Hard quote-asset notional limit for each new order.", "decimal", "1000"),
    _s("PAPER_TRADING_MAX_INSTRUMENT_EXPOSURE_FRACTION", "Paper trading risk", "Maximum position as fraction of equity", "Hard cap on any one instrument's marked exposure divided by portfolio equity.", "decimal", "0.25"),
    _s("PAPER_TRADING_MAX_PORTFOLIO_EXPOSURE_FRACTION", "Paper trading risk", "Maximum total exposure fraction", "Hard cap on combined marked instrument exposure divided by portfolio equity.", "decimal", "0.60"),
    _s("PAPER_TRADING_MAX_DAILY_LOSS_FRACTION", "Paper trading risk", "Maximum daily equity loss fraction", "Blocks new exposure when equity falls this fraction below UTC-day starting equity.", "decimal", "0.05"),
    _s("PAPER_TRADING_MAX_DRAWDOWN_FRACTION", "Paper trading risk", "Maximum peak-to-current drawdown fraction", "Blocks new exposure at or beyond this drawdown from peak equity.", "decimal", "0.15"),
    _s("PAPER_TRADING_MAX_OPEN_POSITIONS", "Paper trading", "Maximum open paper positions", "Hard cap on distinct open paper positions.", "integer", "5"),
    _s("PAPER_TRADING_MAX_FILL_QUANTITY_PER_TICK", "Paper trading", "Maximum fill quantity per tick", "Optional paper fill cap; leave blank for immediate full fills.", "optional_decimal", ""),

    _s("MARKET_DATA_DATABASE_PATH", "Market data", "Market data database path", "SQLite database containing historical candles and observations. Changing it opens a separate store; no data is moved.", "path", "data/market_data.sqlite3"),
    _s("BINANCE_REST_BASE_URL", "Market data", "Binance REST base URL", "Public REST endpoint used for market data.", "url_http", "https://api.binance.com"),
    _s("BINANCE_WS_BASE_URL", "Market data", "Binance WebSocket base URL", "Public WebSocket endpoint used for live market data.", "url_ws", "wss://stream.binance.com:9443"),
    _s("MARKET_DATA_TIMEOUT_SECONDS", "Market data", "Request timeout (seconds)", "Timeout for a public market-data request.", "number", "12"),
    _s("MARKET_DATA_MAX_RETRIES", "Market data", "Maximum request retries", "Retry count for retriable public market-data failures.", "integer", "3"),
    _s("MARKET_DATA_RETRY_BACKOFF_SECONDS", "Market data", "Retry backoff (seconds)", "Base delay between retriable requests.", "number", "0.5"),
    _s("MARKET_DATA_MAX_CONCURRENCY", "Market data", "Maximum concurrent requests", "Maximum simultaneous market-data request workers.", "integer", "5"),
    _s("MARKET_DATA_REQUESTS_PER_SECOND", "Market data", "Requests per second", "Local request pacer limit.", "number", "5"),
    _s("MARKET_DATA_WS_RECONNECT_SECONDS", "Market data", "WebSocket reconnect delay (seconds)", "Delay before reconnecting a disconnected WebSocket stream.", "number", "1"),
    _s("MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_ENABLED", "Market data", "Spot microstructure capture", "Enable optional aggTrade and best-bid/ask capture for the explicit watchlist.", "boolean", "false"),
    _s("MARKET_DATA_SPOT_MICROSTRUCTURE_CAPTURE_SYMBOLS", "Market data", "Microstructure symbol watchlist", "Comma-separated BASE/QUOTE Spot symbols; maximum ten.", "text", "BTC/USDT,ETH/USDT"),
    _s("MARKET_DATA_SPOT_MICROSTRUCTURE_BATCH_SIZE", "Market data", "Microstructure batch size", "Batch size used by the optional watchlist collector.", "integer", "250"),
    _s("MARKET_DATA_SPOT_DEPTH_CAPTURE_ENABLED", "Market data", "Spot depth capture", "Enable optional sequence-validated level-2 depth collection for the same explicit watchlist.", "boolean", "false"),
    _s("MARKET_DATA_SPOT_DEPTH_SNAPSHOT_LIMIT", "Market data", "Depth snapshot levels", "REST snapshot depth used to initialise and resynchronise local books (5–1000).", "integer", "1000"),
    _s("MARKET_DATA_SPOT_QUOTE_SNAPSHOT_CAPTURE_ENABLED", "Market data", "Broad quote snapshot capture", "Enable broad all-symbol best-bid/ask snapshots.", "boolean", "false"),
    _s("MARKET_DATA_SPOT_QUOTE_SNAPSHOT_MAX_INSTRUMENTS", "Market data", "Maximum quote snapshot instruments", "Hard cap for the broad quote snapshot universe.", "integer", "1000"),

    _s("APP_QUOTE_ASSET", "Application runtime", "Application quote asset", "Primary quote asset for discovery, prediction and paper cycles.", "text", "USDT"),
    _s("APP_EXCHANGE_ID", "Application runtime", "Application exchange override", "Optional exchange adapter override; blank uses the configured default.", "optional_text", "binance"),
    _s("APP_MARKET_QUOTE_ASSETS", "Application runtime", "Market quote asset filter", "Comma-separated quote assets, or * to collect every discovered quote asset.", "text", "USDT"),
    _s("APP_MARKET_TYPE", "Application runtime", "Market type", "Market category used during discovery (for example crypto).", "text", "crypto"),
    _s("APP_TIMEFRAME", "Application runtime", "Base candle timeframe", "Base candle interval used by feature generation and cycle processing.", "text", "5m"),
    _s("APP_PREDICTION_HORIZONS", "Application runtime", "Prediction horizons", "Comma-separated independent prediction horizons, such as 15m,30m,1h,4h,8h,12h,18h,24h.", "text", "15m,30m,1h,4h,8h,12h,18h,24h"),
    _s("APP_CANDLE_HISTORY_LIMIT", "Application runtime", "Live candle history limit", "Maximum recent candles supplied to live inference.", "integer", "1000"),
    _s("APP_MINIMUM_HISTORY_CANDLES", "Application runtime", "Minimum candle history", "Minimum number of candles required before analysis.", "integer", "21"),
    _s("APP_HISTORY_BOOTSTRAP_ENABLED", "Application runtime", "Historical bootstrap enabled", "Run the resumable historical candle bootstrap worker.", "boolean", "true"),
    _s("APP_HISTORY_BOOTSTRAP_CANDLES", "Application runtime", "Historical bootstrap target", "Closed candles requested per instrument by the bootstrap worker.", "integer", "60000"),
    _s("APP_HISTORY_BOOTSTRAP_WORKERS", "Application runtime", "Historical bootstrap workers", "Concurrent instrument workers for resumable history bootstrap.", "integer", "6"),
    _s("APP_MAX_INSTRUMENTS_PER_CYCLE", "Application runtime", "Instruments per cycle", "Rotating maximum number of instruments processed in one application cycle.", "integer", "50"),
    _s("APP_MAX_ORDERS_PER_CYCLE", "Application runtime", "Maximum orders per cycle", "Hard cap on paper orders submitted in a single cycle.", "integer", "5"),
    _s("APP_PAPER_ORDER_NOTIONAL", "Application runtime", "Paper order notional", "Quote-currency value per new paper entry. Set to 0 to disable new paper entries.", "decimal", "50"),
    _s("APP_CYCLE_INTERVAL_SECONDS", "Application runtime", "Cycle interval (seconds)", "Delay between completed market decision cycles.", "number", "60"),
    _s("APP_MAX_TICKER_AGE_SECONDS", "Application runtime", "Maximum decision ticker age (seconds)", "Rejects decision inputs whose ticker is older than this limit.", "number", "5"),
    _s("APP_PROTECTIVE_EXIT_CHECK_INTERVAL_SECONDS", "Application runtime", "Protective-exit check interval (seconds)", "Recheck open paper protective plans; bounded to 1–60 seconds.", "number", "5"),
    _s("APP_STOP_LOSS_FRACTION", "Application runtime", "Initial stop-loss fraction", "Protective initial stop fraction; blank disables this individual stop.", "optional_decimal", "0.06"),
    _s("APP_TAKE_PROFIT_FRACTION", "Application runtime", "Take-profit fraction", "Optional fixed take-profit fraction; blank disables it.", "optional_decimal", ""),
    _s("APP_TRAILING_ACTIVATION_FRACTION", "Application runtime", "Trailing-stop activation fraction", "Profit fraction required before a trailing stop activates; blank disables trailing.", "optional_decimal", "0.05"),
    _s("APP_TRAILING_DISTANCE_FRACTION", "Application runtime", "Trailing-stop distance fraction", "Distance below the best observed price after activation; configure together with activation.", "optional_decimal", "0.02"),
    _s("APP_DATABASE_PATH", "Application runtime", "Application audit database path", "SQLite database for application cycles, decisions and audit history. Changing it opens a separate store; no data is moved.", "path", "data/application.sqlite3"),
    _s("APP_MODEL_REGISTRY_DATABASE_PATH", "Application runtime", "Model registry database path", "SQLite database for trained model artifacts and registry records. Changing it opens a separate registry; no artifacts are moved.", "path", "data/model_registry.sqlite3"),
    _s("APP_CORPORATE_ACTION_CATALOGUE_PATH", "Application runtime", "Corporate-action catalogue path", "Local point-in-time corporate-action event and completeness catalogue; missing or incomplete coverage fails closed.", "path", "data/corporate_action_catalogue.json"),

    _s("APP_MODEL_TRAINING_ENABLED", "Model training", "Scheduled training enabled", "Enable automatic baseline training from completed local candles.", "boolean", "true"),
    _s("APP_MODEL_TRAINING_INTERVAL_SECONDS", "Model training", "Training interval (seconds)", "Scheduled retraining interval.", "number", "86400"),
    _s("APP_MODEL_TRAINING_RETRY_SECONDS", "Model training", "Training retry interval (seconds)", "Retry delay after an unsuccessful scheduled training attempt.", "number", "3600"),
    _s("APP_MODEL_TRAINING_HISTORY_CANDLE_LIMIT", "Model training", "Training candle history limit", "Maximum closed candles loaded per instrument for training.", "integer", "60000"),
    _s("APP_MODEL_TRAINING_MAX_INSTRUMENTS", "Model training", "Maximum training instruments", "0 means all eligible discovered instruments; positive values impose a rotating cap.", "integer", "0"),
    _s("APP_MODEL_TRAINING_WORKERS", "Model training", "Concurrent training workers", "Per-symbol history and feature-preparation workers (1–8).", "integer", "4"),
    _s("APP_MODEL_TRAINING_MAX_EXAMPLES", "Model training", "Maximum examples per horizon", "Upper bound on training examples per prediction horizon.", "integer", "30000"),
    _s("APP_MODEL_TRAINING_SNAPSHOT_MULTIPLIER", "Model training", "Historical snapshot multiplier", "Densifies the pre-split historical snapshot grid (1–4); does not raise the final fit-row cap.", "integer", "1"),
    _s("APP_MODEL_FEATURE_ABLATION_ENABLED", "Model training", "Feature ablation research", "Research-only feature-family ablations; adds substantial CPU work and never promotes research models.", "boolean", "false"),
    _s("APP_MODEL_FEATURE_ABLATION_MAX_HORIZONS", "Model training", "Maximum ablation horizons", "Maximum horizons included in the optional feature ablation.", "integer", "1"),
    _s("APP_MODEL_DIRECTIONAL_BARRIER_WALK_FORWARD_ENABLED", "Model training", "Directional barrier walk-forward research", "Research-only repeated first-passage validation; requires feature ablation and adds substantial training work.", "boolean", "false"),
    _s("APP_MODEL_DIRECTIONAL_BARRIER_TIME_FOLDS", "Model training", "Directional barrier time folds", "Number of chronological folds used by optional barrier research.", "integer", "3"),
    _s("APP_MODEL_DIRECTIONAL_BARRIER_INSTRUMENT_GROUPS", "Model training", "Directional barrier instrument groups", "Number of unseen-instrument groups used by optional barrier research.", "integer", "3"),
    _s("APP_MODEL_DIRECTIONAL_BARRIER_MAX_TRAINING_EXAMPLES", "Model training", "Directional barrier training cap", "Per-fold cap on research training examples.", "integer", "4000"),
    _s("APP_MODEL_DIRECTIONAL_BARRIER_COMPARE_TERMINAL_DIRECTION", "Model training", "Compare terminal direction", "Optional research comparison; requires directional barrier walk-forward research.", "boolean", "false"),
    _s("APP_MODEL_TRAINING_MAX_OBSERVATIONS", "Model training", "Maximum observations per instrument", "Per-instrument observation cap across enabled market-data feeds.", "integer", "5000"),
    _s("APP_MODEL_TRAINING_MIN_LABELLED", "Model training", "Minimum labelled examples", "Minimum labelled example count required before training can proceed.", "integer", "1000"),
    _s("APP_MODEL_INSTRUMENT_HOLDOUT_FRACTION", "Model training", "Unseen-instrument holdout fraction", "Fraction of instruments held out from fitting and calibration.", "number", "0.20"),
    _s("APP_MODEL_TRAINING_MINIMUM_HISTORY", "Model training", "Minimum feature history", "Minimum historical bars required for feature warm-up.", "integer", "21"),
    _s("APP_MODEL_TRAINING_MAXIMUM_LOOKBACK", "Model training", "Maximum feature lookback", "Maximum completed-bar lookback used by training features.", "integer", "480"),
    _s("APP_MODEL_TRAINING_FRACTION", "Model training", "Training partition fraction", "Chronological fraction reserved for fitting.", "number", "0.70"),
    _s("APP_MODEL_VALIDATION_FRACTION", "Model training", "Validation partition fraction", "Chronological fraction reserved for calibration and validation.", "number", "0.15"),
    _s("APP_MODEL_TRAINING_EMBARGO_SECONDS", "Model training", "Training embargo (seconds)", "Optional embargo between temporal partitions.", "number", "0"),
    _s("APP_MODEL_TRAINING_EPOCHS", "Model training", "Training epochs", "Maximum optimisation epochs for the configured learner.", "integer", "100"),
    _s("APP_MODEL_MINIMUM_TRAINING_SAMPLES", "Model training", "Minimum training samples", "Minimum samples required for fitting.", "integer", "60"),
    _s("APP_MODEL_MINIMUM_CALIBRATION_SAMPLES", "Model training", "Minimum calibration samples", "Minimum samples required for calibration.", "integer", "20"),
    _s("APP_MODEL_MINIMUM_CALIBRATION_CLASS_SAMPLES", "Model training", "Minimum samples per calibration class", "Promotion requirement for positive and negative calibration examples.", "integer", "5"),
    _s("APP_MODEL_MAXIMUM_CALIBRATION_ECE", "Model training", "Maximum calibration ECE", "Upper bound on expected calibration error allowed by the promotion policy. Changing this changes a promotion gate.", "decimal", "0.20"),

    _s("APP_DASHBOARD_HOST", "Dashboard", "Dashboard bind address", "Loopback addresses only; the dashboard must never be exposed to the network.", "choice", "127.0.0.1", options=("127.0.0.1", "::1")),
    _s("APP_DASHBOARD_PORT", "Dashboard", "Dashboard port", "Local HTTP dashboard port; 0 asks the operating system to choose a free port.", "integer", "8765"),
)

DEFINITIONS_BY_KEY = {item.key: item for item in SETTING_DEFINITIONS}


def _normalise_value(definition: SettingDefinition, value: Any) -> str:
    """Convert a JSON control value into a canonical environment string."""
    if definition.kind == "locked":
        raise DashboardSettingsError(f"{definition.key} is locked by the paper-only safety policy.")

    if definition.kind == "boolean":
        if isinstance(value, bool):
            return "true" if value else "false"
        normalised = str(value).strip().lower()
        if normalised in {"true", "1", "yes", "on"}:
            return "true"
        if normalised in {"false", "0", "no", "off"}:
            return "false"
        raise DashboardSettingsError(f"{definition.label} must be true or false.")

    text = str(value).strip()
    if definition.kind == "optional_text" and not text:
        return ""
    if definition.kind == "optional_decimal" and not text:
        return ""
    if definition.kind in {"text", "path", "url_http", "url_ws", "choice"} and not text:
        raise DashboardSettingsError(f"{definition.label} cannot be blank.")

    if definition.kind == "integer":
        try:
            if any(char in text.lower() for char in (".", "e")):
                raise ValueError
            parsed = int(text)
        except (TypeError, ValueError) as exc:
            raise DashboardSettingsError(f"{definition.label} must be a whole number.") from exc
        return str(parsed)

    if definition.kind in {"number", "decimal", "optional_decimal"}:
        try:
            from decimal import Decimal, InvalidOperation

            parsed_decimal = Decimal(text)
        except (InvalidOperation, ValueError) as exc:
            raise DashboardSettingsError(f"{definition.label} must be numeric.") from exc
        if not parsed_decimal.is_finite():
            raise DashboardSettingsError(f"{definition.label} must be finite.")
        return str(parsed_decimal)

    if definition.kind == "choice" and text not in definition.options:
        raise DashboardSettingsError(
            f"{definition.label} must be one of: {', '.join(definition.options)}."
        )
    if definition.kind == "url_http" and not text.startswith(("https://", "http://")):
        raise DashboardSettingsError(f"{definition.label} must use HTTP or HTTPS.")
    if definition.kind == "url_ws" and not text.startswith(("wss://", "ws://")):
        raise DashboardSettingsError(f"{definition.label} must use WS or WSS.")
    if definition.kind in {"text", "optional_text", "path", "url_http", "url_ws", "choice"}:
        if "\x00" in text:
            raise DashboardSettingsError(f"{definition.label} contains an invalid character.")
        return text
    raise DashboardSettingsError(f"{definition.key} has an unsupported setting type.")


class DashboardSettingsStore:
    """Atomic local JSON overrides; never modifies .env or any tracked file."""

    def __init__(self, path: str | Path = "data/application_settings.json") -> None:
        self.path = Path(path).expanduser()
        self._lock = threading.RLock()

    def load_overrides(self) -> dict[str, str]:
        with self._lock:
            if not self.path.exists():
                return {}
            try:
                payload = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                raise DashboardSettingsError(
                    "The local settings file cannot be read; no settings were changed."
                ) from exc
            if not isinstance(payload, dict) or payload.get("version") != 1:
                raise DashboardSettingsError("The local settings file has an unsupported format.")
            values = payload.get("overrides")
            if not isinstance(values, dict):
                raise DashboardSettingsError("The local settings file has invalid overrides.")
            result: dict[str, str] = {}
            for key, raw_value in values.items():
                definition = DEFINITIONS_BY_KEY.get(key)
                if definition is None or not definition.editable:
                    raise DashboardSettingsError(
                        "The local settings file contains an unknown or locked setting."
                    )
                result[key] = _normalise_value(definition, raw_value)
            return result

    def merge(self, base_environment: Mapping[str, str]) -> dict[str, str]:
        result = dict(base_environment)
        result.update(self.load_overrides())
        return result

    def describe(
        self,
        base_environment: Mapping[str, str],
        active_environment: Mapping[str, str],
    ) -> dict[str, object]:
        overrides = self.load_overrides()
        effective = dict(base_environment)
        effective.update(overrides)
        groups: dict[str, list[dict[str, object]]] = {}
        restart_required = False
        for definition in SETTING_DEFINITIONS:
            base_value = str(base_environment.get(definition.key, definition.default))
            value = str(effective.get(definition.key, definition.default))
            active_value = str(active_environment.get(definition.key, definition.default))
            pending = value != active_value
            restart_required = restart_required or pending
            groups.setdefault(definition.group, []).append(
                {
                    "key": definition.key,
                    "label": definition.label,
                    "description": definition.description,
                    "kind": definition.kind,
                    "value": value,
                    "base_value": base_value,
                    "active_value": active_value,
                    "editable": definition.editable,
                    "locked_reason": (
                        "Paper-only safety policy; this value is not editable."
                        if not definition.editable else ""
                    ),
                    "options": list(definition.options),
                    "overridden": definition.key in overrides,
                    "restart_required": pending,
                }
            )
        return {
            "groups": [
                {"name": group, "settings": settings}
                for group, settings in groups.items()
            ],
            "settings_path": str(self.path),
            "override_count": len(overrides),
            "restart_required": restart_required,
            "apply_mode": "restart_required",
            "secrets_editable": False,
        }

    def save_changes(
        self,
        changes: Mapping[str, Any],
        base_environment: Mapping[str, str],
        validator: Callable[[Mapping[str, str]], None],
    ) -> dict[str, str]:
        """Validate a complete candidate configuration before atomically saving it.

        A null value removes the local override and falls back to .env or the
        documented default. Existing saved values remain untouched on failure.
        """
        if not isinstance(changes, Mapping) or not changes:
            raise DashboardSettingsError("Provide at least one setting to save.")
        with self._lock:
            overrides = self.load_overrides()
            for key, value in changes.items():
                definition = DEFINITIONS_BY_KEY.get(str(key))
                if definition is None:
                    raise DashboardSettingsError("The request contains an unknown setting.")
                if not definition.editable:
                    raise DashboardSettingsError(
                        f"{definition.key} is locked by the paper-only safety policy."
                    )
                if value is None:
                    overrides.pop(definition.key, None)
                else:
                    overrides[definition.key] = _normalise_value(definition, value)

            candidate = dict(base_environment)
            candidate.update(overrides)
            validator(candidate)
            self._write_overrides(overrides)
            return overrides

    def _write_overrides(self, overrides: Mapping[str, str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {"version": 1, "overrides": dict(sorted(overrides.items()))},
            indent=2,
            sort_keys=True,
        ) + "\n"
        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{self.path.name}.",
            suffix=".tmp",
            dir=str(self.path.parent),
        )
        temporary = Path(temporary_name)
        try:
            try:
                os.fchmod(file_descriptor, 0o600)
            except (AttributeError, OSError):
                pass
            with os.fdopen(file_descriptor, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            try:
                self.path.chmod(0o600)
            except OSError:
                pass
        except OSError:
            temporary.unlink(missing_ok=True)
            raise


__all__ = [
    "DashboardSettingsError",
    "DashboardSettingsStore",
    "SETTING_DEFINITIONS",
]
