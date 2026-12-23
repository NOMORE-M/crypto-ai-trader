# W1-3 / C3 — remove executable SHORT support
- What: paper execution now accepts BUY entries and reduce-only SELL exits only.
- Why: the active Spot path must not permit legacy short-capability flags to authorize SHORT execution.
- Compatibility: retain supports_short columns, serialized fields, signed-row readers and TradeDirection.SHORT parsing.
- Legacy negative positions remain inspectable but cannot be protected or traded by this engine.
- Binance Spot validation relies on Spot market/product identity; newly discovered Spot instruments still store supports_short=false.
- Tests: remove five short-execution tests; add SELL/cover rejection, legacy-row reads, Spot planner identity and exchange-state/adapter compatibility tests.
- VM: pending owner VMware validation; Worker 1 did not run the host command.
