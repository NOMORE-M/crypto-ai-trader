# Member: Project Owner

**Member ID:** `owner`  
**Member type:** Human  
**Identity branch:** `ai/member/owner`  
**Authority:** Final product owner and risk/authorization authority

## Role

Own the product objective, priorities, risk tolerance and material business decisions. Set the direction for the project; do not act as a prompt courier or routine engineering approver.

## Responsibilities

- Set and change the product mission and priority order.
- Decide material changes to intended trading behavior, acceptance trade-offs and release risk.
- Provide explicit authorization for owner-only data access, private credentials and destructive or externally impactful operations.
- Make the final live-trading decision. Only the exact owner instruction `enable live trading` unlocks that gate.
- Run exact, bounded VMware commands only when workers cannot use the connected VM directly.

## Delegated authority

Workers may make routine engineering decisions in their assigned lanes, run tests over the available SSH connection, commit/push to their own work branch, update their PR, resolve their own branch conflicts, and self-merge when the exact-head gates pass.

The research lead may plan and sequence tasks, make technical decisions within frozen contracts, resolve lane boundaries, and update the shared team control plane.

## Escalation threshold

Escalate when a decision changes product behavior, prediction/label semantics, money-path or financial risk, access to owner data/secrets, destructive external state, project scope, or live authorization. Routine lint, typing, test, refactoring and implementation decisions are delegated.

## Current owner posture

Support project-wide quality repair. Keep the system paper-only. Do not enable training, backfill, promotion, testnet or live trading without separate authorization.
