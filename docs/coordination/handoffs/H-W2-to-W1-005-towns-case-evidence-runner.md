# H-W2-to-W1-005 — TOWNS reference-case evidence runner

**Date:** 23 December 2026  
**From:** Worker 2  
**To:** Worker 1  
**Related work:** W2-2 surge evaluation harness in `src/crypto_trader/surge_evaluation.py`; frozen rules in `docs/contracts/model_signal.md`.

## Ownership and reason

The W2-2 acceptance case requires a reproducible `scripts/evidence_run.sh towns-case` command. The repository lane table assigns all `scripts/**` files to Worker 1. Worker 2 therefore does not add or edit a script under that directory.

## Requested script contract

- Accept only the documented `towns-case` identifier; fail closed for unknown IDs.
- Use public, unauthenticated Binance Spot data only (no API keys, private endpoints, testnet, external accounts or credentials).
- Download TOWNS/USDT and a contemporaneous broad-symbol sample at the frozen 5m timeframe and evaluation windows. Do not hard-code owner-observed prices, timestamps or target values.
- Write all downloads, intermediate rows and outputs into a dedicated ignored research directory; never read, create, modify or delete owner SQLite stores/WAL/SHM, `.env`, backups, catalogue, registry, model artefacts or paper ledger.
- Keep TOWNS/USDT out of any fitting or threshold selection; apply the frozen 15m/30m/1h/4h/8h/12h/18h/24h protocol, the same late-entry guard, no-lookahead next-open entry, spread/fee/slippage/filter assumptions and naive-breakout/buy-and-hold comparators.
- Preserve exact instrument identity, candle continuity and source timestamps. Refuse any real-data metric when the exact-instrument corporate-action/quote gates or selected-signal spread/filter requirements are not accepted; never infer no-action history from OHLC.
- Emit a compact, machine-readable and human-readable summary with sample period, instruments, excluded rows/reasons, complete-scan counts, EQ/CR/GB/MAE/lead time, alert budget, calibration, after-cost expectancy, drawdown and baselines. Mark unavailable metrics explicitly.
- No model training, backfill, candidate promotion, registry access, application startup or OOS claims unless issue #94 is formally accepted and a later task explicitly authorises the evidence run.

## Execution gate

Do not run this command in the current task. The evidence command may be included in an owner test block only when the task prompt explicitly contains `EVIDENCE: ON`. Until then, real-data/OOS results remain **none produced**.