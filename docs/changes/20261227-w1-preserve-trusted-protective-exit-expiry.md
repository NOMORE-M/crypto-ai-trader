# W1 #499
- Preserve trusted persisted reduce-only MARKET SELL exits beyond generic paper-order age expiry while their protective plan and LONG inventory remain linked.
- Fail closed with a persistent paper halt when the trusted order, active exit instruction, remaining plan tranche, or positive LONG position is missing or inconsistent.
- Retain the order and prior fills for reconciliation; do not turn invalid linkage into silent expiry or cancellation.
- Keep generic TTL behavior unchanged for BUYs and untrusted/manual SELLs, including spoofed `protect-` client IDs.
- Add synthetic fake-clock, restart, stale-quote, partial-fill, spoofed-prefix, and obligation-linkage regressions.
- No schema, TTL setting, TIF, fee, fill-accounting, W2 contract, or live behavior changes.
- Paper-only and synthetic-only; owner VMware exact-SHA gate remains mandatory.
