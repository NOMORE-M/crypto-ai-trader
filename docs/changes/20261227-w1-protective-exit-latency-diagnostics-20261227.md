# W1 protective-exit pre-submit quote diagnostics
- Fix W2 post-merge review finding from PR #488 against merged W1 PR #485.
- Use persisted internal protective-exit provenance to allow only supported pre-submit quote selection.
- Preserve quote timestamp and price decomposition; mark submission-to-quote as not applicable.
- Keep ordinary order quote-before-submit rejection and all execution/accounting behavior unchanged.
- Add synthetic protective-stop end-to-end regression for _ticker_override.
- Owner VMware exact-current-main/final-head validation pending; tests not run in connector.
