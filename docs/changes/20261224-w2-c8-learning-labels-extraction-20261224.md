# W2 C8: extract historical outcome labelling
- Commit a frozen label/exit characterization test before moving implementation.
- Move label records, validation, diagnostics and LONG exit simulation to `learning_labels.py`.
- Re-export legacy symbols from `learning_application.py` to preserve imports.
- Preserve surge fingerprint, next-open entry, adverse-first stops and excursions.
- Add compatibility coverage for module-level public and legacy symbols.
- Keep this as one behaviour-preserving extraction; no label or feature changes.
- Files: learning application, label module, label tests, this fragment.
- Exact-head VMware validation: pending.
