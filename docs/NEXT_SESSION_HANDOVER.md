# Next-session handover — Crypto AI Trader

## Current authoritative checkpoint — 25 December 2026 (after PR #348)

- **Current main:** `2320bb5e3ce79a6ea560bb8241e04da1db9ac572` (PR #348 squash merge).
- **Latest completed W2 implementation:** PR [#343](https://github.com/NOMORE-M/crypto-ai-trader/pull/343), issue [#333](https://github.com/NOMORE-M/crypto-ai-trader/issues/333). Exact tested branch head: `6b1077e743cde183d8bd38ee8ffe33eb09047f87`; tested main: `28bddfb6a02a23c300209e69c38936de1e63dc41`; owner output was `ALL_BRANCHES=PASS`. No suite totals were supplied.
- **Latest completed W2 task:** D1 documentation consolidation in [PR #348](https://github.com/NOMORE-M/crypto-ai-trader/pull/348), merged as `2320bb5e3ce79a6ea560bb8241e04da1db9ac572`. Owner VMware passed exact main `1493cac69ae310f0281ab86850142f929501b6e7` and exact D1 branch head `119cc4babe1b789a56604f4be7ddf0f7cfdef864`; `ALL_BRANCHES=PASS`. No suite totals supplied.
- **C7:** blocked because Vulture was unavailable in the permitted sandbox and package/source retrieval was blocked by DNS. No scan or dead-code deletion is claimed.
- **C8:** PR #335 remains parked/open pending explicit research-lead reprioritisation. Do not sync, resume or merge it without that disposition.
- **Issue #94:** OPEN / NOT ACCEPTED. No owner-data diagnostics, quote capture, archive scans, backfill, training, real-data replay, held-out economic evaluation or model promotion. No market/OOS evidence has been produced by PR #343.
- **Safety:** preserve `APP_MODEL_TRAINING_ENABLED=false`, `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`, and blank private credentials. Do not access or modify owner-local databases, WAL/SHM, model artifacts, paper ledger, settings or personal backups.

## Authoritative records

- [Repository instructions](../AGENTS.md)
- [Worker 1 coordination](coordination/W1.md)
- [Worker 2 coordination](coordination/W2.md)
- [Change history](CHANGE_HISTORY.md)
- [Model signal contract](contracts/model_signal.md)
- [Backtest API contract](contracts/backtest_api.md)

The previous long handover is preserved as [archived handover history](archive/NEXT_SESSION_HANDOVER-20261225.md). The retired task-board document is preserved as [archived coordination history](archive/COORDINATION-20261225.md).
