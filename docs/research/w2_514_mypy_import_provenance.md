# W2 #514 — read-only mypy import provenance and ownership closure

**Updated:** 30 December 2026  
**Task:** #514 / PR #519  
**Status:** static dependency audit complete; supplemental silent-import command is proposed only

## Exact owner evidence and code boundary

W2 consumed only `vm-results:VM Result 2.txt`. Latest run `20261229T170213Z-1823028` at `2026-12-29T17:02:13Z` tested branch `w2/qt-evaluator-post-collection-fixes-20261228` at exact `EXPECTED_SHA=ACTUAL_SHA=fc35aa77778c0347c009d92de4bd750593b234de`, with invocation main `3de94755c0a3a64038a2a8a507d84f04809083a4`. The W2 branch has since received documentation-only handoffs/status updates; no source/test paths changed after this tested code SHA.

- W2 scoped Ruff: PASS across the nine scoped source/test paths.
- Focused W2 tests: alert family 20/20; onset observability 26/26; probability calibration 21/21; surge evaluation 103/103 (170/170).
- Same-run W2 failure-name baseline: 21 existing / 0 new, PASS.
- Original normal five-root scoped mypy: exit 1, four diagnostics. Publisher inventory: total 4, W2-owned 0, SHARED 0, UNKNOWN 0, OTHER_WORKER 4. Result 2 intentionally withholds foreign diagnostic paths and messages.
- Repository Ruff 18 findings, global mypy 31 errors, full pytest 1,181 collected / 1,127 passed / 53 failed / 1 skipped: all remain FAIL.
- The prior Result 2 run `20261229T140808Z-1780349` tested older W2 code SHA `73f49ba6e1c20229715ce48628cdb3749d17e9c4`; the 17:02 run supersedes it for current code-stage evidence.

The W2 branch incorporated main `3de94755c0a3a64038a2a8a507d84f04809083a4` in documentation-only merge `af082b0337b61ccfec92b404deed737bf0e5c7ae`; the earlier documentation-only sync merge `e747a22aa1d6cb5bc3d70a7a120571bb46e98459` incorporated main `b983fd6d910f807a2597c0ccebe420fd0c6d393f`. Neither merge changed project source/test code.

## Original five-root command — retain as a required normal-mode result

```bash
mypy src/crypto_trader/q_t_alert_family.py src/crypto_trader/q_t_onset_observability.py src/crypto_trader/q_t_probability_calibration.py src/crypto_trader/q_t_scaling.py src/crypto_trader/surge_evaluation.py
```

The repository's `[tool.mypy]` config uses `strict = true`, `mypy_path = "src"`, and has no explicit `follow_imports`. Default `normal` behavior follows and type-checks imported modules not passed as command-line roots. A scoped invocation can therefore report errors from a transitively imported module.

## Ownership-corrected local import closure

The explicit five roots comprise four W2-owned modules and one SHARED module. Seven additional local modules in their static transitive closure are W2-owned. The resulting closure is **11 W2-owned modules + 1 SHARED module = 12 explicit roots**.

| Ownership | Module | Why it is in the closure |
|---|---|---|
| W2 | `q_t_alert_family.py` | Explicit root |
| SHARED | `q_t_onset_observability.py` | Explicit root; shared onset/evidence contract |
| W2 | `q_t_probability_calibration.py` | Explicit root |
| W2 | `q_t_scaling.py` | Explicit root |
| W2 | `surge_evaluation.py` | Explicit root |
| W2 | `q_t_labels.py` | Imported by the shared onset module |
| W2 | `q_t_features.py` | Imported by labeler/scaling/features |
| W2 | `q_t_features_v2.py` | Imported by Q_t v2 scaling |
| W2 | `ai_prediction_decision.py` | Imported by surge evaluation |
| W2 | `foundation.py` | Transitive local dependency |
| W2 | `market_intelligence.py` | Transitive local dependency |
| W2 | `corporate_actions.py` | Transitive local dependency |

Two W1-owned imported boundaries are separate from this explicit closure:

- `early_warning_threshold.py`, reached from alert-family and probability-calibration.
- `exchanges/base.py`, reached through `surge_evaluation.py → ai_prediction_decision.py`.

This is a static dependency graph, **not** an error-to-file map. The 14:08 Result 2 classifier says all four diagnostics are OTHER_WORKER, but does not reveal whether they are in `early_warning_threshold.py`, `exchanges/base.py`, or split between them. No exact per-error distribution is inferred.

## Supplemental diagnostic proposal

**PROPOSED / NOT EXECUTED / NOT AN ACCEPTANCE SUBSTITUTE.**

```bash
mypy --follow-imports=silent \
  src/crypto_trader/q_t_alert_family.py \
  src/crypto_trader/q_t_onset_observability.py \
  src/crypto_trader/q_t_probability_calibration.py \
  src/crypto_trader/q_t_scaling.py \
  src/crypto_trader/surge_evaluation.py \
  src/crypto_trader/q_t_labels.py \
  src/crypto_trader/q_t_features.py \
  src/crypto_trader/q_t_features_v2.py \
  src/crypto_trader/ai_prediction_decision.py \
  src/crypto_trader/foundation.py \
  src/crypto_trader/market_intelligence.py \
  src/crypto_trader/corporate_actions.py
```

With `silent`, mypy still follows and type-checks unlisted imports but suppresses their diagnostic messages. The 12 W2/SHARED roots are explicit, so diagnostics in those explicitly listed modules remain visible; diagnostics in W1-owned unlisted imports are suppressed. This may provide a supplementary ownership-local view, but it is not a replacement for the original normal five-root command or global mypy.

This command has **not** been executed, is not an acceptance substitute, and is not authorised as a new gate merely by being documented. Any runner stage or regression harness belongs to W1 (`scripts/**`); W2 makes no runner/config edits. Preserve the existing original scoped mypy FAIL and the global mypy FAIL in every status summary.

## Runtime limitations

This workspace supports GitHub source read-back but has no mounted project checkout or executable mypy environment. No direct mypy, Ruff, or pytest command was run here. All measured results above come from the W2-only owner Result 2 report.
