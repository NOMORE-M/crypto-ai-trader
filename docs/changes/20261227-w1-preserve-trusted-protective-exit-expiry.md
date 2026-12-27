# W1 #499 — preserve trusted protective exits from generic age expiry
- What/why: Keep persisted internal protective MARKET SELL residuals open beyond generic TTL while their exact plan and LONG inventory remain linked.
- Fail closed: missing, mismatched or malformed plan/position linkage persists paper halt; reconciliation surfaces the reason; `resume()` refuses until repaired.
- TTL: ordinary BUYs and manual reduce-only SELLs remain subject to generic expiry; spoofed `protect-` IDs gain no exception.
- Files: `src/crypto_trader/trading_execution.py`, `tests/test_trading_execution.py`, W1 note and coordination.
- Tests: fake-clock TTL/restart/stale-quote/partial residual; spoofed prefix; missing/mismatched/malformed plan and inventory.
- Validation: hosted Ruff failed; mypy/pytest skipped; history check conflicts with `AGENTS.md`; no local run claimed.
- VM: pending exact-current-main/final-head `bash scripts/vm_test.sh --no-merge main w1/preserve-trusted-protective-exit-expiry-20261227` PASS.
- Scope: paper-only/synthetic-only; no schema, TIF, TTL setting, W2 or live behavior changes.
