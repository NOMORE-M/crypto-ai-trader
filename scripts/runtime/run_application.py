#!/usr/bin/env python3
"""Canonical command-line entrypoint for the local paper application.

This wrapper preserves the application's public `main()` API while keeping
executable command dispatch outside the importable `src/crypto_trader` package.
"""

from __future__ import annotations

from crypto_trader.learning_application import main


if __name__ == "__main__":
    main()
