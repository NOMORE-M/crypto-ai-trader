from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINT = REPO_ROOT / "scripts" / "runtime" / "run_application.py"
APPLICATION_MODULE = REPO_ROOT / "src" / "crypto_trader" / "learning_application.py"


def test_application_module_is_importable_without_module_execution_block() -> None:
    source = APPLICATION_MODULE.read_text(encoding="utf-8")
    assert 'if __name__ == "__main__":' not in source
    assert "def main() -> None:" in source


def test_runtime_command_entrypoint_imports_main_without_invoking_it() -> None:
    assert ENTRYPOINT.is_file()
    spec = importlib.util.spec_from_file_location("_run_application_cli", ENTRYPOINT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert callable(module.main)
