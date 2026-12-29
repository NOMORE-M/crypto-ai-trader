# W2 #514 — read-only mypy import provenance map

**Date:** 29 December 2026  
**Task:** #514 / PR #519  
**Owner:** Worker 2  
**Status:** diagnosis complete; no type-check command was executed in this workspace

## Exact evidence boundary

The latest W2-only owner report is Result 2 run `20261229T081108Z-1697102` at `2026-12-29T08:11:08Z`. It tested the W2 branch at exact `EXPECTED_SHA=ACTUAL_SHA=06a34827db7cc3b71599158d3f39f63b1444d307` against invocation main `fb37eff0c017508676502c1c6c44d3c25cef3bbf`.

The existing scoped command is:

```bash
mypy src/crypto_trader/q_t_alert_family.py src/crypto_trader/q_t_onset_observability.py src/crypto_trader/q_t_probability_calibration.py src/crypto_trader/q_t_scaling.py src/crypto_trader/surge_evaluation.py
```

Result 2 records exit 1 and four diagnostics. The corrected publisher inventory reports **TOTAL=4, W2_OWNED=0, SHARED=0, UNKNOWN=0, OTHER_WORKER=4**. It intentionally publishes no foreign path rows or message text to Result 2. This proves the current owner/path classifier found no W2, shared or unknown diagnostic in that run, but it does not reveal the exact distribution of the four messages among W1-owned files. No per-error file/line attribution is inferred here.

The other W2 gates in the same run passed: nine-path scoped Ruff; focused modules 20/20, 26/26, 21/21 and 103/103 (170 total); and the same-run W2 baseline comparison (21 baseline failure names / 0 new). The global repository stages remain failed and are not reclassified.

## Current mypy configuration

At the tested tree, `pyproject.toml` contains:

- `[tool.mypy]`
- `python_version = "3.11"`
- `mypy_path = "src"`
- `strict = true`
- `files = ["src/crypto_trader"]`

There is no explicit `follow_imports` setting. Mypy documents the default as `normal`: it follows and type-checks imported modules not supplied as command-line targets. `silent` still follows/types those imports but suppresses their error messages; `skip` instead replaces imported modules with `Any`. This map therefore treats the four errors as potential diagnostics from the transitive import graph, not necessarily from the five explicitly named roots. See the [mypy import-following documentation](https://mypy.readthedocs.io/en/stable/running_mypy.html#following-imports).

## Static import graph and ownership

The following edges were read from the current W2 branch source. This is a source-level graph, not an error-to-file attribution.

| Explicit root | Direct local imports observed | Ownership boundary |
|---|---|---|
| `q_t_alert_family.py` | `early_warning_threshold.py`; `surge_evaluation.py` | W1; W2 |
| `q_t_probability_calibration.py` | `early_warning_threshold.py`; `q_t_alert_family.py`; `surge_evaluation.py` | W1; W2; W2 |
| `q_t_onset_observability.py` | `q_t_labels.py` | shared root; W2 |
| `q_t_scaling.py` | `q_t_features.py`; `q_t_features_v2.py` | W2; W2 |
| `surge_evaluation.py` | `ai_prediction_decision.py`; `foundation.py`; `market_intelligence.py` | W2; W2; W2 |

Further local transitive edges:

- `q_t_labels.py` → `market_intelligence.py`, `q_t_features.py`.
- `q_t_features.py` → `foundation.py`, `market_intelligence.py`.
- `q_t_features_v2.py` → `foundation.py`, `market_intelligence.py`, `q_t_features.py`.
- `ai_prediction_decision.py` → `exchanges/base.py`, `foundation.py`, `market_intelligence.py`.
- `market_intelligence.py` → `corporate_actions.py`, `foundation.py`.
- `corporate_actions.py` → `foundation.py`.
- `early_warning_threshold.py` → `surge_evaluation.py`.
- `exchanges/base.py` → `foundation.py`, `market_intelligence.py`.

Under the current worker/path ownership map, the W1-owned transitive boundaries visible in this graph are `early_warning_threshold.py` and `exchanges/base.py`. The other listed local modules are W2-owned, except `q_t_onset_observability.py), which is treated as SHARED. The W2 owner inventory for the latest report has zero diagnostics in both W2 and SHARED buckets. The four OTHER_WORKER diagnostics are therefore consistent with errors emitted from the W1-owned imported portion of this graph; because Result 2 withholds their paths, this report does **not** claim whether they are in `early_warning_threshold.py`, `exchanges/base.py`, or split between them.

### Shared onset constant already present in #519

The W2 branch's `src/crypto_trader/q_t_onset_observability.py` blob is `e45049e6125f5a4fd01ea909696c4c63b41e8414` and defines `_ONE = Decimal("1")`. Main's corresponding blob `b5adae71946a86743da8d7e970fa4b4c86df0282` lacks that constant. The W2 #519 change already carries the shared fraction-validator repair and the focused onset tests. The publisher classifies this path as SHARED; the latest scoped-mypy inventory reports SHARED=0. No further independent edit is proposed.

## Assessment of `--follow-imports=silent`

A five-root command with `--follow-imports=silent` would still follow imported modules and preserve their imported types, but it would suppress diagnostic messages from **all** imported modules not explicitly listed on the command line. That includes W2 transitive dependencies as well as W1 dependencies. It is therefore not appropriate to replace the current five-root `normal` command with a five-root `silent` command and call the result a complete W2 dependency check.

A more bounded *supplemental* W2-owned closure check could make the current W2-owned local dependency set explicit on the command line, then use `--follow-imports=silent` only for remaining unlisted imports. The static closure currently contains 12 W2-owned files:

1. The five existing roots: `q_t_alert_family.py`, `q_t_onset_observability.py`, `q_t_probability_calibration.py`, `q_t_scaling.py`, `surge_evaluation.py`.
2. Their additional W2-owned local dependencies: `q_t_labels.py`, `q_t_features.py`, `q_t_features_v2.py`, `ai_prediction_decision.py`, `foundation.py`, `market_intelligence.py`, `corporate_actions.py`.

Candidate supplemental command (not executed):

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

This command is only a proposal for a separate W2-ownership diagnostic. It must not replace or relabel the existing five-root `normal` result, the global `mypy` stage, or the four-error OTHER_WORKER inventory. W1 owns `scripts/**); any runner stage and regression harness for this supplemental command must be added and tested by W1. It must also be explicit in reports that `silent` suppresses unlisted imported diagnostics.

## Validation availability and next gate

This workspace has GitHub source read-back but no mounted repository checkout and no available mypy executable. No direct five-root or `--follow-imports=silent` execution, syntax check, Ruff or pytest run is claimed here.

W1's current publisher candidate adds a Result-1-only `CROSS_LANE_W2_SCOPED_MYPY_W1_OWNED` hand-off. It is the correct channel for exact W1-owned diagnostic paths/messages; Result 2 remains W2-only and should continue to omit them. The new publisher/harness code is not owner-validated yet. The next owner batch should use the active W1 branch's Section 5, run its candidate publisher/fail-closed/W2-runner prechecks, and then publish Result 1 and Result 2 independently. W1 should read only Result 1; W2 should read only Result 2.

After that batch, W2 will use the exact owner report to confirm the W1 hand-off counts and rerun the original nine-path Ruff, five-root normal mypy, four focused modules and same-run baseline at the exact W2 code head. The supplemental closure check requires explicit W1/lead agreement and candidate-runner harness coverage before it can be used as an acceptance gate.

PR #519 remains OPEN/DRAFT and #514 remains NOT ACCEPTED while the existing scoped-mypy stage exits 1. No source change, mainline merge, downstream task, market-data access, fitting, training, threshold selection, testnet or live activity is authorized by this diagnosis.


## Cross-worker handoff

The formal W1 action and Result-1-only routing request are recorded in [H-W2-to-W1-025](../coordination/handoffs/H-W2-to-W1-025-mypy-import-provenance.md).


## Subsequent owner-batch blocker

The next combined attempt, Result 2 run `20261229T091858Z-1713324`, stopped before VMware because the W1 candidate publisher regression harness exited 1. This is separate from the mypy import diagnosis. No current W2 test or type-check result was produced by that attempt. Formal W1 follow-up is H-W2-to-W1-026.
