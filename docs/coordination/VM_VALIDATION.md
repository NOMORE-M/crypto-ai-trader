# VMware Validation and Report Publication

This document contains the full owner-run validation/publishing protocol formerly embedded in `AGENTS.md` Section 5. The short permanent rules remain in `AGENTS.md`; read this longer procedure only when an owner-run test invocation or result publication is required.

## 5. THE OWNER'S TEST COMMAND

Give the owner exactly one fenced block. Its first line is `clear`. Run it
at the existing interactive prompt inside the owner's current tmux pane.
Do not use `set -e`, `exit`, `exec`, `logout` or a status-propagating
pipeline. Capture test and publication exit codes separately; a successful
publisher must never relabel failed tests as green.

PR #518 has merged the report publisher onto `main`. PR #521 is the
single active implementation task. The wrapper below validates `main` and
the exact remote head of the current worker branch with `--no-merge`,
runs the shell/publisher prechecks, and publishes the report to `vm-results`.
It captures test and publication status independently; publication success
never changes a failed test into a pass.

```
clear
bash scripts/owner_quality_validation.sh
```

There is one implementation worker. Each run appends `main` plus the selected
task-branch records to `VM Results W1.txt` only. The legacy
`VM Results W2.txt` remains present and byte-for-byte unchanged; both files
remain available as historical evidence. The `vm-results` branch is an
orphaned report-only branch whose tree contains exactly those two files.
Each publisher commit stages and pushes only `VM Results W1.txt`; full VM
logs stay under `/tmp` and are never pushed.
The publisher fetches only the `vm-results` ref, safely accepts its one-time
root rewrite, and uses a normal non-force push with bounded retry on a race.
Test status and publication status remain independent:
- `ALL_BRANCHES=FAIL` with `RESULTS_PUBLISH=PASS` means the failure was
  successfully recorded; it is not a test PASS.
- `RESULTS_PUBLISH=FAIL_LOCAL_REPORT_RETAINED` means publication failed.
  The publisher prints the local report directory and full log path.
- A moved report ref is handled by bounded fetch/rebuild retry. Prior records
  are preserved; no report is overwritten.
- `/tmp/vm_test.log` and `/tmp/vm_test.raw.log` are retained, and the
  publisher copies local report outputs into a unique
  `/tmp/crypto-ai-trader-vm-results/<run-id>/` directory.

Workers fetch `origin/vm-results` and consume only their own named report.
Reject missing, stale, wrong-branch or wrong-SHA results. Accept a branch
record only when EXPECTED_SHA equals ACTUAL_SHA and the current remote branch
head, FINAL_BRANCH_RESULT=PASS, and ALL_STAGES=PASS.

A fully green test run still requires exact `PASS:` lines and
`ALL_BRANCHES=PASS`. This transport cleanup does not authorize data capture,
training, promotion, testnet, live activity or weakening the fail-closed test
gates.



