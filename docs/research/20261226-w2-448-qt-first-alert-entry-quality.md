# W2 #448 — Q-episode first-alert entry quality and after-cost replay

## Scope and reuse

This is a research-only join over the existing `SurgeQEpisode`, `SurgeCohortRow`,
`evaluate_surge_event_episodes()` and `simulate_surge_execution_path()` contracts.
It does not create another episode builder, labeler, order simulator, fee model,
or threshold. Quote inputs are synthetic timestamped top-of-book events keyed
by the exact instrument identity. The evaluator emits one event record for
each existing `(q_episode_id, H, tau_id)` result, and invokes at most one
execution replay for that result.

The selected model row is the earliest valid `forecast_available_at` warning
already selected by the Q-episode scorer. If an episode has a threshold alert
but no valid early warning, it is retained as an `alert_only` replay; this
does not count as early detection. A missing research availability DTO is
never reconstructed from `ModelForecast.generated_at`. Adjacent alerting rows
remain source-row provenance inside one event, not separate trades.

Each record retains the complete `source_row_ids`, selected source/feature row
identity and feature time, Q episode and event IDs, H/tau, first warning and
first alert availability,
selected replay-signal availability, target-time upper bound, warning lead,
base low and time, event peak, fitted/unseen cohort, false-alert class and
deterministic replay identity. For an early event, the target-time upper bound is the existing
Q-episode scorer's earliest tau-qualified target time; for an alerted
non-early event it is the earliest available target touch across that H's
episode rows, where one exists. The event peak is the maximum high in the
selected source row's completed forward H-candle window. If no alert exists, the first source row anchors the event
window and event peak; no execution is fabricated.

## Execution and metric definitions

The existing replay controls timing and fills. Entry submission is no earlier
than both the selected forecast's actual availability and the first future
candle open. BUY consumes the ask, SELL consumes the bid, and existing Decimal
slippage, tick/lot rounding, fee, expiry, and frozen maximum-entry-unit-cost
rules remain authoritative. No quote is assumed when the quote sequence is
empty or depth is insufficient.

For an event with fully filled BUY quantity, let `L` be that selected Q row's
base low, `H` be the maximum high over its forward H window, `P0` the raw
first future candle open, and `E` the replay's quantity-weighted
`entry_order.average_unit_value`. `E` is the actual rounded BUY execution
price after slippage, including the single BUY-side fee. For a fully filled
SELL, `X` is `exit_order.average_unit_value`, i.e. its rounded bid-side
proceeds after slippage and the single SELL-side fee.

- Entry quality: `EQ = (E - L) / (H - L)`.
- Capture ratio: `CR = (X - E) / (H - E)`.
- Exit giveback: `GB = (H - X) / (H - L)`.
- Maximum adverse excursion: `MAE = max(0, (E - min(forward_H_lows)) / E)`.
  This deliberately matches the existing row-level forward-window measure;
  it is not redefined as a post-fill-only drawdown.
- Entry cost fraction of the move: `(E - P0) / (H - L)`.
- After-cost return: `(X / E) - 1`.

As in the existing row-level evaluator, ratios whose denominators are not
strictly positive are unavailable; values are not clipped. `EQ` is reported
only for eligible early-target events with a complete BUY fill. `CR` and `GB`
are reported only for eligible early-target events with complete BUY and SELL
fills. `MAE` and entry-cost fraction require a complete BUY fill and a valid
forward H path. A false alert has no successful-event EQ/CR/GB; those fields
remain `None`, not zero. If entry or exit quantity is partial, missing, or
rejected, or if matching quantity/cost inputs are incomplete, after-cost
return remains `None`. Partial entry cannot support EQ or MAE; partial exit
does not erase an otherwise valid BUY-only EQ/MAE, but makes CR, GB and net
return unavailable. Fill coverage is separately reported against rounded
requested quantity. An unavailable metric is not interpreted as a loss or a
profitable fill.

The event metrics include episode recall (only a strict pre-target warning
counts), alert/replay counts, false-alert episodes per complete eligible UTC
scan day, lead-time and EQ distributions, cost-complete fill coverage,
after-cost return distributions, entry/exit fill coverage, order status and
exit-trigger diagnostics. Slices stay separate for every H/tau, fitted versus
unseen instruments, and `late_target_only`, `stop_first` and `no_event` false
alert classes. Overall rates use days complete across the full declared
instrument cohort. Fitted/unseen slices independently require 288 complete
five-minute candles for every instrument in that slice. False-alert numerators
include only alerts whose UTC date is in the applicable complete-day set;
incomplete days do not contribute to either numerator or denominator. Event
counts are episode counts, not forecast-row or candle counts.

## Naive-breakout comparison

The existing naive rule is reused on the same eligible Q rows: the first row
whose feature close is above the preceding 12-bar base high is one naive
episode alert. Its event recall requires that row to precede the target and
that the target fall within the row's tau window. Its false-alert count is
episode-based and uses the same complete eligible UTC-day denominator. This
is a count/timing comparison only. No separate naive execution is invented:
the naive feature-close rule has no independent measured
`forecast_available_at` lifecycle to pass to the existing replay without
creating an artificial timestamp.

## Validation boundary

Synthetic fixtures cover one replay for adjacent alert rows, availability
ordering and delayed/after-target signals, false-alert classes, partial and
missing quote depth, the frozen late-entry refusal and exact entry-cap
boundary, fitted/unseen slices, cohort-specific complete-day denominators,
and hand-computed execution metrics. These are contract
correctness tests only. No live market data, historical capture, training,
calibration fitting, threshold selection, held-out/OOS or economic evaluation,
promotion, testnet, live execution, owner runtime or owner data is used.
