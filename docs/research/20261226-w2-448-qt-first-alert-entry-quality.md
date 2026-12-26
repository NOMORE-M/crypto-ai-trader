# W2 #448 — Q-episode first-alert entry quality and after-cost replay

## Scope and reuse

This is a research-only join over the existing \x60SurgeQEpisode\x60, \x60SurgeCohortRow\x60,
\x60evaluate_surge_event_episodes()\x60 and \x60simulate_surge_execution_path()\x60 contracts.
It does not create another episode builder, labeler, order simulator, fee model,
or threshold. Quote inputs are synthetic timestamped top-of-book events keyed
by the exact instrument identity. The evaluator emits one event record for
each existing \x60(q_episode_id, H, tau_id)\x60 result, and invokes at most one
execution replay for that result.

The selected model row is the earliest valid \x60forecast_available_at\x60 warning
already selected by the Q-episode scorer. If an episode has a threshold alert
but no valid early warning, it is retained as an \x60alert_only\x60 replay; this
does not count as early detection. A missing research availability DTO is
never reconstructed from \x60ModelForecast.generated_at\x60. Adjacent alerting rows
remain source-row provenance inside one event, not separate trades.

Each record retains the complete \x60source_row_ids\x60, selected source/feature row,
Q episode and event IDs, H/tau, first warning and first alert availability,
selected replay-signal availability, target-time upper bound, warning lead,
base low and time, event peak, fitted/unseen cohort, false-alert class and
deterministic replay identity. The target-time upper bound is the earliest
available target-touch upper bound among the Q-episode rows for that H. The
event peak is the maximum high in the selected source row's completed forward
H-candle window. If no alert exists, the first source row anchors the event
window and event peak; no execution is fabricated.

## Execution and metric definitions

The existing replay controls timing and fills. Entry submission is no earlier
than both the selected forecast's actual availability and the first future
candle open. BUY consumes the ask, SELL consumes the bid, and existing Decimal
slippage, tick/lot rounding, fee, expiry, and frozen maximum-entry-unit-cost
rules remain authoritative. No quote is assumed when the quote sequence is
empty or depth is insufficient.

For an event with fully filled BUY quantity, let \x60L\x60 be that selected Q row's
base low, \x60H\x60 be the maximum high over its forward H window, \x60P0\x60 the raw
first future candle open, and \x60E\x60 the replay's quantity-weighted
\x60entry_order.average_unit_value\x60. \x60E\x60 is the actual rounded BUY execution
price after slippage, including the single BUY-side fee. For a fully filled
SELL, \x60X\x60 is \x60exit_order.average_unit_value\x60, i.e. its rounded bid-side
proceeds after slippage and the single SELL-side fee.

- Entry quality: \x60EQ = (E - L) / (H - L)\x60.
- Capture ratio: \x60CR = (X - E) / (H - E)\x60.
- Exit giveback: \x60GB = (H - X) / (H - L)\x60.
- Maximum adverse excursion: \x60MAE = max(0, (E - min(forward_H_lows)) / E)\x60.
  This deliberately matches the existing row-level forward-window measure;
  it is not redefined as a post-fill-only drawdown.
- Entry cost fraction of the move: \x60(E - P0) / (H - L)\x60.
- After-cost return: \x60(X / E) - 1\x60.

As in the existing row-level evaluator, ratios whose denominators are not
strictly positive are unavailable; values are not clipped. \x60EQ\x60 is reported
only for eligible early-target events with a complete BUY fill. \x60CR\x60 and \x60GB\x60
are reported only for eligible early-target events with complete BUY and SELL
fills. \x60MAE\x60 and entry-cost fraction require a complete BUY fill and a valid
forward H path. A false alert has no successful-event EQ/CR/GB; those fields
remain \x60None\x60, not zero. If entry or exit quantity is partial, missing, or
rejected, or if matching quantity/cost inputs are incomplete, after-cost
return remains \x60None\x60. Partial entry cannot support EQ or MAE; partial exit
does not erase an otherwise valid BUY-only EQ/MAE, but makes CR, GB and net
return unavailable. Fill coverage is separately reported against rounded
requested quantity. An unavailable metric is not interpreted as a loss or a
profitable fill.

The event metrics include episode recall (only a strict pre-target warning
counts), alert/replay counts, false-alert episodes per complete eligible UTC
scan day, lead-time and EQ distributions, cost-complete fill coverage,
after-cost return distributions, entry/exit fill coverage, order status and
exit-trigger diagnostics. Slices stay separate for every H/tau, fitted versus
unseen instruments, and \x60late_target_only\x60, \x60stop_first\x60 and \x60no_event\x60 false
alert classes. The false-alert day rate includes only alerts whose UTC date is
in the complete eligible-day set; incomplete days do not contribute to its
denominator or numerator. Event counts are episode counts, not forecast-row
or candle counts.

## Naive-breakout comparison

The existing naive rule is reused on the same eligible Q rows: the first row
whose feature close is above the preceding 12-bar base high is one naive
episode alert. Its event recall requires that row to precede the target and
that the target fall within the row's tau window. Its false-alert count is
episode-based and uses the same complete eligible UTC-day denominator. This
is a count/timing comparison only. No separate naive execution is invented:
the naive feature-close rule has no independent measured
\x60forecast_available_at\x60 lifecycle to pass to the existing replay without
creating an artificial timestamp.

## Validation boundary

Synthetic fixtures cover one replay for adjacent alert rows, availability
ordering and delayed/after-target signals, false-alert classes, partial and
missing quote depth, the entry cap, fitted/unseen slices, the complete-day
denominator, and hand-computed execution metrics. These are contract
correctness tests only. No live market data, historical capture, training,
calibration fitting, threshold selection, held-out/OOS or economic evaluation,
promotion, testnet, live execution, owner runtime or owner data is used.
