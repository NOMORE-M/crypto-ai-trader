# Spot accumulation and scaled-exit execution contract — 22 December 2026

## Status

This is an execution contract for **operator-defined, paper-only Spot plans**. It does not define or promote a cycle-low detector, sentiment model, forecast threshold or profitability claim. Prices, budget fractions, profit levels and protective settings must be selected and frozen outside this planner. No historical or forward performance result is supplied by this implementation.

The implementation is in `src/crypto_trader/trading_execution.py`:

- `SpotAccumulationPlan` and `AccumulationTranche` describe an overall quote budget and a descending sequence of limit-buy prices with per-tranche budget fractions.
- `TradingExecutionModule.submit_accumulation_plan` creates stable client order IDs and sends each limit BUY through the existing paper order validation, fee, stale-quote and independent risk path. Orders that are not marketable remain open; the existing order processor can fill them later.
- `SpotProfitTakingPlan` and `ProfitTakingTranche` describe ascending limit-sell prices and position fractions. The sum of fractions may be below one; that unallocated remainder stays under the persisted stop/trailing protection.
- `TradingExecutionModule.submit_profit_taking_plan` cancels resting entry orders, attaches the protective stop/trailing plan, then places reduce-only limit SELL tranches.
- `TradingExecutionModule.submit_regime_change_exit` is an idempotent reduce-only market exit hook. The caller must supply the regime-invalidation decision. The method cancels outstanding orders for that instrument before it submits the exit.

## Entry sizing

For tranche i, the planner computes:

```text
tranche_quote_budget = plan_quote_budget * budget_fraction
quantity = floor_to_lot(
    tranche_quote_budget / (rounded_limit_price * (1 + fee_reserve_fraction))
)
```

The plan quote budget is multiplied by that tranche's budget fraction. Limit price is rounded **down** to the current price tick, and fee reserve is a quote-notional fraction. The fractions must be positive and sum to at most one. A limit price below one tick, a tranche that rounds to zero, an instrument minimum violation or a duplicate level after tick rounding rejects the plan rather than silently reallocating the tranche.

The sum of configured tranches may be less than one; unused quote budget remains cash. This is not a martingale and does not increase a later tranche after an earlier one fails to fill.

## Profit-taking sizing and fee floor

For tranche j, quantity is rounded **down** to the lot increment:

```text
sell_quantity = floor_to_lot(original_plan_position_quantity * position_fraction)
```

The fraction is applied to the original planned position quantity, not the shrinking remainder at each fill. The fractions sum to at most one. Each target is rounded **up** to the price tick and must exceed the fee-adjusted break-even price:

```text
fee_adjusted_break_even =
    average_entry_price * (1 + entry_fee_fraction) / (1 - exit_fee_fraction)
```

The caller's entry/exit fee assumptions must be at least the configured paper fee rate. The remaining unallocated quantity stays under the protective stop/trailing plan, and that protection is evaluated even while take-profit limits remain resting. When a stop/trailing/horizon trigger fires, remaining open orders for the instrument (including unfilled take-profit limits) are cancelled before a reduce-only exit is sized from the then-current position. The engine still applies its independent risk checks and the paper ledger's actual configured fees to every fill.

## Safety properties

- Spot only: active crypto Spot instruments. Product identity defines Spot scope; the legacy `supports_short` field is not used as an execution permission gate. New Spot entries are BUYs and exits are reduce-only SELLs.
- Requires current price and quantity increments for limit ladders; validates minimum quantity and minimum notional after rounding.
- Uses Decimal arithmetic and stable hashed client IDs. Replaying the same plan returns existing paper orders; reusing an ID for different order details is rejected by the paper ledger.
- Entry orders are limit BUYs. Profit orders are limit SELLs with `reduce_only=True`. Regime exits are market SELLs with `reduce_only=True`.
- Every submission continues through the paper engine's ordinary stale-market-data checks, per-order/per-instrument/portfolio hard limits, halt switch and ledger accounting. The planner itself does not submit directly to a venue.
- Activating a new take-profit plan cancels prior open reduce-only orders for that instrument that belong to other plan IDs. Replaying the same plan preserves its own stable order IDs and compares both the order payload and stop/trailing settings before changing state.
- The application order processor retains responsibility for advancing open/partial orders. A never-marketable limit remains resting until it fills, is cancelled, hits its configured expiry or the global paper halt cancels it.
- Resting reduce-only take-profit limits never suppress static stop, trailing-stop or horizon-exit evaluation. If a protective trigger fires, the remaining ladder is cancelled and the exit quantity is recalculated from the current position before submission, preventing the old ladder and protective market exit from selling the same units.

## Assumptions and limits

- Fee reserves and break-even fee assumptions are fractions of quote notional, matching the current paper engine's quote-denominated fee model. They do not model Binance BNB discount eligibility or multi-asset commissions.
- Limit price/quantity increments and minimums are taken from the supplied `Instrument`; the caller must refresh symbol rules before planning. This is not a substitute for live adapter preflight.
- The execution hook does not decide when a market regime changed. It receives that decision from a separately reviewed strategy/model caller.
- The planner does not calculate entry levels from drawdown, RSI, volume, sentiment or multi-timeframe signals. Those thresholds are not justified by the current research or available out-of-sample results.
- No futures, margin, leverage, funding, borrowing or short selling is supported.
- No multi-cycle backtest, after-cost profitability, max-drawdown or time-underwater result is claimed. Worker 2's independent evaluation is still required; issue #94's spread/corporate-action owner-data gates remain open.
- This does not enable live trading or wire an authenticated exchange account. Keep `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false` and credentials blank.

## Tests

`tests/test_spot_accumulation.py` adds unit and paper-integration coverage for tick/lot rounding, fee budget reserve, fee-adjusted break-even, resting and idempotent DCA tranches, scaled limit exits, residual trailing protection, a stop-loss firing while multiple take-profit orders remain open, and a partial take-profit fill followed by cancellation of the remaining ladder and protective exit of the residual position. Regime-exit cancellation/idempotency is also covered. No test result is claimed until the exact PR head passes the README's full VMware suite.
