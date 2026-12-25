#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ -n "${REPO_ROOT:-}" ]]; then
    REPO_ROOT="$(cd -- "$REPO_ROOT" && pwd)"
else
    REPO_ROOT="$(git -C "$SCRIPT_DIR/.." rev-parse --show-toplevel)"
fi
cd "$REPO_ROOT"

if [[ -f "$REPO_ROOT/.venv/bin/activate" ]]; then
    # Use the owner's existing project environment without installing or
    # changing dependencies during validation.
    source "$REPO_ROOT/.venv/bin/activate"
fi

for command_name in python ruff mypy pytest; do
    if ! command -v "$command_name" >/dev/null 2>&1; then
        printf 'ERROR: required command is unavailable: %s\n' "$command_name" >&2
        exit 127
    fi
done

printf 'Repository: %s\n' "$REPO_ROOT"
printf 'Commit: %s\n' "$(git rev-parse HEAD)"
python --version

ruff check src tests scripts/quote_pilot_report.py scripts/test_quote_pilot_report.py &&
mypy &&
pytest --cov=crypto_trader --cov-report=term-missing &&
pytest scripts/test_quote_pilot_report.py
