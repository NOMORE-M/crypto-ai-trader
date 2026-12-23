# W1-3 / C3 — remove executable SHORT support
- What: paper execution now accepts BUY entries and reduce-only SELL exits only.
- Why: the active Spot path must not permit legacy short-capability flags to authorize SHORT execution.
- Compatibility: retain supports_short columns, serialized fields, signed-row readers and TradeDirection.SHORT parsing.
- Legacy negative positions remain inspectable but cannot be protected or traded by this engine.
- Binance Spot validation relies on Spot market/product identity; newly discovered Spot instruments still store supports_short=false.
- Tests: remove five short-execution tests; add SELL/cover rejection, legacy-row reads, Spot planner identity and exchange-state/adapter compatibility tests.
- VM: owner `--no-merge` run passed W1 C3 at `c5b9f9ddb5cf99e085d0753f1693537bed4deddc` (23 Dec 2026); rerun required after W2 C2 advanced main. Worker 1 did not run the host command.
