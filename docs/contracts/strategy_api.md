# Strategy API contract

Status: Worker 1 design contract. The execution-plan API described below is implemented on the Worker 1 PR #294 branch and is not yet part of `main` as of this document's creation. This contract deliberately separates operator-selected strategy inputs from model signals and venue execution.

## Scope

The long-term product objective is to accumulate long-only crypto Spot exposure in bounded tranches and exit into strength. This file defines the boundary between a future strategy/orchestrator and the order/risk/exchange layers. It does not claim that a profitable cycle-low detector or a validated entry signal exists.

A strategy may propose an action, but it cannot bypass:

- independent risk approval;
- current instrument tick/lot/minimum validation;
- current exchange/account filter preflight;
- the configured execution mode and kill switch;
- idempotent order state and durable ledger accounting.

## Dependency direction

The intended direction is:

```text
MarketDataSource / model signal (read-only inputs)
                 |
                 v
      Strategy / plan construction
                 |
                 v
        OrderRequest (normalized)
                 |
                 v
     Independent RiskGate.evaluate
                 |
                 v
        OrderExecutor / adapter
                 |
                 v
        Durable order + position ledger
```

Strategy code must not import Binance clients, signed REST helpers, venue error codes or secret material. It may consume the platform-neutral `Instrument`, normalized ticker/features, and a frozen execution plan. It submits normalized `OrderRequest` objects through an `OrderExecutor` (or the paper plan convenience methods below, which still use that executor path).

## Current paper Spot plan surface (PR #294)

### Accumulation input

- `AccumulationTranche(limit_price, budget_fraction)`: one predeclared limit BUY level.
- `SpotAccumulationPlan(plan_id, instrument, quote_budget, fee_reserve_fraction, tranches)`: an operator-frozen overall quote budget and descending tranche schedule.
- Instrument must be active crypto Spot and long-capable. Product identity defines Spot scope; legacy `supports_short` metadata is retained for old rows but does not authorize short execution. Entries are BUY orders; exits are reduce-only SELL orders.
- Prices and fractions are caller-specified. Tranche fractions are positive and sum to at most one. Any unallocated quote budget remains cash; a failed/unfilled tranche does not increase the budget of another tranche.
- Quote budget, fee reserve and price/quantity values use Decimal. Fee reserve is a quote-notional fraction.

For each entry tranche:

```text
tranche_quote_budget = plan.quote_budget * tranche.budget_fraction
quantity = floor_to_lot(
    tranche_quote_budget / (rounded_limit_price * (1 + plan.fee_reserve_fraction))
)
```

The limit price rounds down to the supplied price tick and quantity rounds down to the supplied lot increment. Collapsed levels, zero-sized amounts, minimum quantity/notional violations and missing current increments reject the plan; the planner does not silently reallocate.

### Profit-taking input

- `ProfitTakingTranche(limit_price, position_fraction)`: one predeclared reduce-only limit SELL tranche.
- `SpotProfitTakingPlan(plan_id, instrument, position_quantity, entry_fee_fraction, exit_fee_fraction, tranches, stop_loss_price?, trailing_activation_price?, trailing_distance_fraction?)`: an operator-frozen exit ladder plus protection for the unsold remainder.
- Target fractions are applied to the original planned position quantity and sum to at most one. The unused fraction remains protected; it is not recalculated as a percentage of the shrinking position.
- A static stop or a complete trailing configuration is mandatory. Trailing activation and distance must be supplied together.
- The fee-adjusted break-even floor is:

```text
average_entry_price * (1 + entry_fee_fraction) / (1 - exit_fee_fraction)
```

Each SELL limit is rounded up to the current price tick and must be strictly above that floor. Entry and exit fee assumptions must not understate the configured paper fee.

### Operator-facing execution methods

On the PR #294 paper implementation:

- `TradingExecutionModule.submit_accumulation_plan(plan)` returns the normalized order results for the stable per-plan tranche IDs.
- `TradingExecutionModule.submit_profit_taking_plan(plan)` installs persisted protection and submits reduce-only limit SELL tranches.
- `TradingExecutionModule.submit_regime_change_exit(plan_id, instrument, quantity=None)` cancels other instrument orders then submits an idempotent reduce-only market SELL. The caller supplies the regime-invalidation decision; this method does not classify regimes.
- Every method uses the paper executor's ordinary stale-data, fee, risk, hard-limit, halt and ledger paths. Replaying the same plan is idempotent; reusing a plan ID for changed order/protection settings is rejected.

These convenience methods currently belong to `TradingExecutionModule`, not the generic `ExchangeAdapter` Protocol. A future live/runtime integration must preserve the strategy/execution separation and must not pretend that paper-specific methods are available on every adapter.

## Exit protection and partial fills

A profit-taking ladder and its protective plan form one managed position lifecycle:

1. Cancel resting entry orders before attaching an exit plan.
2. Keep the protective stop/trailing/horizon monitor active while target SELL limits are resting.
3. On a protective trigger, cancel all remaining orders for the instrument.
4. Re-read the current position after cancellation and size the reduce-only exit from the residual quantity, not the original entry amount.
5. If a fresh executable quote is unavailable, defer the already-triggered exit without inventing a price or borrowing another instrument's quote.
6. Continue reconciling partial fills and deferred exits until the residual is flat or explicitly handed to the operator.

A resting reduce-only target must never suppress stop, trailing or horizon evaluation. A partially filled target reduces the residual position; protection must exit only that residual. The paper regression on PR #294 exercises a 0.2 fill from a 0.4 target, then closes the remaining 0.8 position with bounded partial protective fills.

## Regime invalidation

The strategy caller owns the decision that a regime has invalidated. The execution hook owns only safe mechanics: stable identity, cancel outstanding orders, confirm/re-read current position, and submit reduce-only exit. The hook must not infer regime from a symbol name, a model confidence threshold or a future candle.

## Compatibility and future strategy signals

- Model signals are optional read-only inputs to a future policy layer; they are not encoded into the plan sizing formulas.
- No RSI, drawdown, volume, sentiment, cycle-low, market-regime or forecast threshold is prescribed by this contract.
- A strategy change that affects decisions requires independently frozen inputs and time-based/unseen-instrument evaluation with realistic fees, spread and slippage before being described as an effective strategy.
- Do not tune thresholds against an already examined held-out set.
- No multi-cycle after-cost profitability, maximum drawdown or time-underwater result is claimed by the current plan API.

## Safety state

- Spot only; no borrowing, margin, futures, leverage or short selling.
- Default to paper execution.
- Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false` and credentials blank.
- A live-mode design, runtime wiring and review are separate tasks and require explicit owner authorization; this document does not authorize live trading.
