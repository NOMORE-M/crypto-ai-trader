
## PR #491 — fix(execution): preserve protective pre-submit quote diagnostics
- Merged (UTC): pending
- Merge commit: pending
- Pull request: [#491](https://github.com/NOMORE-M/crypto-ai-trader/pull/491).
- Summary: Corrected read-only paper fill diagnostics for internally marked protective reduce-only MARKET SELLs that legitimately use a quote observed before persisted order submission. Preserves the original quote timestamp and price decomposition, reports submission-to-quote as not applicable, retains ordinary-order chronology rejection, and adds an end-to-end synthetic protective-stop regression for the `_ticker_override` path.
- Validation: synchronized with current main `14ae7e4a71a13a66ecdb87adfc384a53d0aaa8ce`; exact owner VMware no-merge validation of the final head is pending. The earlier PASS pair predates this synchronization and is not acceptance evidence for the current head.
