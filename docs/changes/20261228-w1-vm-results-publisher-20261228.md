# Change — W1 VMware result publisher (2026-12-28)
- #513 adds a Git-backed publisher for separate append-only W1 and W2 reports.
- A single run appends shared main plus strictly worker-routed branch results.
- Records contain UTC run metadata, exact SHAs, stage outcomes, exits and selected diagnostics.
- Test result and report-publication result remain separate statuses.
- Normal non-force push uses bounded remote-head retry and preserves local reports/log on failure.
- AGENTS makes each worker read only its own report and updates the tmux-safe owner command.
- Regression harness covers green/fail, routing, push rejection, race retry and status capture.
- Local bash syntax and synthetic Git integration harness PASS; owner VMware validation pending.
- No repository-wide quality PASS, W2 source edit, owner-data access or live activity is claimed.
